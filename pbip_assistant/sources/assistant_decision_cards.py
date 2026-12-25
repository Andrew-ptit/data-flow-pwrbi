"""Pure decision-card engine for the problem scope (feature 011, BD-T02).

No I/O, no AI, no mutation. A card carries the evidence measured at the machine
(all measured rows of the table) and the numeric consequence of every option.
Card identity, choice and signature belong to the 010 ledger (BD-T03).

Every money total uses `Decimal`; a number cell is a cell that matches
`NUMBER_RE` after trimming, and any other cell never joins a total.

HANDOFF §12 #1: the owner chose (b) at 2026-12-07 10:28 (Devin cloud session) —
the literal T3 rule stays and BD-AC01 has five cards. The (a) answer written at
07:25 was recorded by the implementer, not the owner, and is removed in BD-K3.
"""

from __future__ import annotations

from decimal import Decimal

from .assistant_cells import NUMBER_RE, is_code_name
from .assistant_data_rules import _product_candidates, _product_holds


KIND_ORDER = ("card_missing_link", "card_negative", "card_zero",
              "card_blank_number", "card_formula")
MAX_MEASURED_COLUMNS = 3
MAX_FORMULA_COLUMNS = 8
ZERO_RATE_NUMERATOR = 5
ZERO_RATE_DENOMINATOR = 100
MIN_FORMULA_ROWS = 5
MIN_FORMULA_VALUES = 3
RATE_LOW, RATE_HIGH = Decimal(0), Decimal(100)


def _number(value: str) -> Decimal | None:
    text = value.strip()
    return Decimal(text) if NUMBER_RE.fullmatch(text) else None


def _total_text(value: Decimal) -> str:
    return str(value) if value else "0"


def _is_blank(row: list[str], index: int) -> bool:
    return not row[index].strip()


def _row_is_blank(row: list[str]) -> bool:
    return not any(cell.strip() for cell in row)


def _blank_rows(rows: list[list[str]], index: int) -> set[int]:
    return {position for position, row in enumerate(rows)
            if _is_blank(row, index) and not _row_is_blank(row)}


def _number_cells(rows: list[list[str]], index: int) -> list[tuple[int, Decimal]]:
    cells = []
    for position, row in enumerate(rows):
        value = _number(row[index])
        if value is not None:
            cells.append((position, value))
    return cells


def _negative_rows(rows: list[list[str]], index: int) -> set[int]:
    return {position for position, value in _number_cells(rows, index) if value < 0}


def _zero_rows(rows: list[list[str]], index: int) -> set[int]:
    return {position for position, value in _number_cells(rows, index) if value == 0}


def _totals(table: dict, columns: list[str], selected: set[int]) -> list[dict]:
    rows = table["rows"]
    index_of = {name: position for position, name in enumerate(table["header"])}
    totals = []
    for column in columns:
        index = index_of[column]
        total = sum((_number(rows[position][index]) or Decimal(0)
                     for position in sorted(selected)), Decimal(0))
        totals.append({"column": column, "total": _total_text(total)})
    return totals


def _non_null(table: dict, column: str, selected: set[int]) -> int:
    index = table["header"].index(column)
    return sum(1 for position in selected if _number(table["rows"][position][index]) is not None)


def _option(option_id: str, table: dict, columns: list[str], rows: set[int]) -> dict:
    return {"id": option_id, "rows": len(rows), "measures": _totals(table, columns, rows)}


def _join_columns(scope: dict, data_model: dict) -> set[tuple[str, str]]:
    relationships = {relationship["id"]: relationship
                     for relationship in data_model.get("relationships") or []}
    columns: set[tuple[str, str]] = set()
    for join in scope.get("joins") or []:
        for path in join.get("paths") or []:
            for hop in path.get("hops") or []:
                relationship = relationships.get(hop)
                if relationship is None:
                    continue
                columns.update((relationship["fromTable"], name)
                               for name in relationship["fromColumns"])
                columns.update((relationship["toTable"], name)
                               for name in relationship["toColumns"])
    return columns


def _hinted(hints: set[tuple[str, str, str | None]], kind: str, table: str,
            column: str | None) -> bool:
    return any(entry == (kind, table, column) for entry in hints)


def _hint_types(hints: set[tuple[str, str, str | None]], kind: str, table: str) -> bool:
    return any(entry[0] == kind and entry[1] == table for entry in hints)


def _measured_columns(used: list[str], model_table: dict) -> list[str]:
    kinds = {column["name"]: column["kind"] for column in model_table["columns"]}
    return [column for column in used if kinds.get(column) == "number"][:MAX_MEASURED_COLUMNS]


def _numeric_used(used: list[str], model_table: dict) -> list[str]:
    kinds = {column["name"]: column["kind"] for column in model_table["columns"]}
    return [column for column in used if kinds.get(column) == "number"]


def _formula(table: dict, model_table: dict) -> dict | None:
    index_of = {name: position for position, name in enumerate(table["header"])}
    numbers = [(index_of[column["name"]], column["name"])
               for column in model_table["columns"]
               if column["kind"] == "number" and column["name"] in index_of][:MAX_FORMULA_COLUMNS]
    for result_index, result_name in reversed(numbers):
        for first, second, third in _product_candidates(numbers, result_index):
            indexes = [result_index, first[0], second[0]] + ([third[0]] if third else [])
            sufficient = correct = 0
            values: set[Decimal] = set()
            for row in table["rows"]:
                cells = [_number(row[index]) for index in indexes]
                if any(cell is None for cell in cells):
                    continue
                sufficient += 1
                values.add(cells[0])
                if _product_holds(cells):
                    correct += 1
            if (sufficient < MIN_FORMULA_ROWS or correct != sufficient
                    or len(values) < MIN_FORMULA_VALUES):
                continue
            rate = _rate_column(table, model_table, set(indexes))
            if rate is None:
                continue
            rate_index, rate_name = rate
            return {
                "result": result_name,
                "factors": [first[1], second[1]],
                "minus": third[1] if third else None,
                "holds": correct,
                "of": sufficient,
                "rateColumn": rate_name,
                "rateNonZero": sum(1 for _, value in _number_cells(table["rows"], rate_index)
                                   if value != 0),
            }
    return None


def _rate_column(table: dict, model_table: dict,
                 excluded: set[int]) -> tuple[int, str] | None:
    index_of = {name: position for position, name in enumerate(table["header"])}
    for column in model_table["columns"]:
        name = column["name"]
        if column["kind"] != "number" or name not in index_of or index_of[name] in excluded:
            continue
        values = [value for _, value in _number_cells(table["rows"], index_of[name])]
        if not values or any(value < RATE_LOW or value > RATE_HIGH for value in values):
            continue
        if not any(value != 0 for value in values):
            continue
        return index_of[name], name
    return None


def _card(kind: str, model_table: dict, column: str | None, columns: list[str],
          origin: str, hinted: bool, rows: int, measures: list[dict],
          options: list[dict], formula: dict | None = None) -> dict:
    return {
        "kind": kind, "tableId": model_table["tableId"], "tableName": model_table["name"],
        "column": column, "columns": columns, "origin": origin, "hinted": hinted,
        "measuredOn": "full" if model_table["measuredOn"]["mode"] == "full" else "head",
        "rows": rows, "measures": measures, "overlaps": [], "options": options,
        "formula": formula,
    }


def _missing_link_cards(table: dict, model_table: dict, used: list[str], measured: list[str],
                        join_columns: set[tuple[str, str]], hints) -> list[dict]:
    cards = []
    for column in used:
        if column not in table["header"]:
            continue
        missing = _blank_rows(table["rows"], table["header"].index(column))
        if not missing:
            continue
        measured_ok = is_code_name(column) or (model_table["tableId"], column) in join_columns
        hinted = _hinted(hints, "missing_link", model_table["name"], column)
        if not measured_ok and not hinted:
            continue
        every = set(range(len(table["rows"])))
        cards.append(_card(
            "card_missing_link", model_table, column, [column],
            "measured" if measured_ok else "ai", hinted, len(missing),
            _totals(table, measured, missing),
            [_option("drop", table, measured, every - missing),
             _option("na", table, measured, every),
             _option("keep_blank", table, measured, every)]))
    return cards


def _negative_card(table: dict, model_table: dict, numeric: list[str], measured: list[str],
                   hints) -> list[dict]:
    measured_columns = []
    hinted_columns = []
    for column in numeric:
        if column not in table["header"]:
            continue
        index = table["header"].index(column)
        negatives = _negative_rows(table["rows"], index)
        if not negatives:
            continue
        hinted_columns.append(column)
        if len(negatives) * 2 < len(_number_cells(table["rows"], index)):
            measured_columns.append(column)
    columns = measured_columns or (hinted_columns
                                   if _hint_types(hints, "negative", model_table["name"]) else [])
    if not columns:
        return []
    negative_rows: set[int] = set()
    for column in columns:
        negative_rows |= _negative_rows(table["rows"], table["header"].index(column))
    every = set(range(len(table["rows"])))
    split = _option("split", table, measured, every)
    split["parts"] = []
    for column in measured:
        index = table["header"].index(column)
        values = [value for _, value in _number_cells(table["rows"], index)]
        split["parts"].append({"column": column, "label": "nonNegative",
                               "total": _total_text(sum((value for value in values
                                                         if value >= 0), Decimal(0)))})
        split["parts"].append({"column": column, "label": "negative",
                               "total": _total_text(sum((value for value in values
                                                         if value < 0), Decimal(0)))})
    return [_card(
        "card_negative", model_table, None, columns,
        "measured" if measured_columns else "ai",
        _hint_types(hints, "negative", model_table["name"]), len(negative_rows),
        _totals(table, measured, negative_rows),
        [_option("include", table, measured, every),
         _option("exclude", table, measured, every - negative_rows),
         split])]


def _zero_cards(table: dict, model_table: dict, numeric: list[str], measured: list[str],
                hints) -> list[dict]:
    cards = []
    for column in numeric:
        if column not in table["header"]:
            continue
        index = table["header"].index(column)
        cells = _number_cells(table["rows"], index)
        zeros = _zero_rows(table["rows"], index)
        if not zeros or len(zeros) == len(cells):
            continue
        measured_ok = len(zeros) * ZERO_RATE_DENOMINATOR <= len(cells) * ZERO_RATE_NUMERATOR
        hinted = _hinted(hints, "zero", model_table["name"], column)
        if not measured_ok and not hinted:
            continue
        every = set(range(len(table["rows"])))
        cards.append(_card(
            "card_zero", model_table, column, [column],
            "measured" if measured_ok else "ai", hinted, len(zeros),
            _totals(table, measured, zeros),
            [_option("keep", table, measured, every),
             _option("exclude", table, measured, every - zeros)]))
    return cards


def _blank_number_cards(table: dict, model_table: dict, numeric: list[str],
                        measured: list[str], hints) -> list[dict]:
    cards = []
    for column in numeric:
        if column not in table["header"] or is_code_name(column):
            continue
        index = table["header"].index(column)
        blanks = _blank_rows(table["rows"], index)
        if not blanks:
            continue
        every = set(range(len(table["rows"])))
        options = [_option("ignore", table, measured, every),
                   _option("zero", table, measured, every),
                   _option("drop", table, measured, every - blanks)]
        options[0]["nonNull"] = _non_null(table, column, every)
        options[1]["nonNull"] = len(every)
        options[2]["nonNull"] = _non_null(table, column, every - blanks)
        cards.append(_card(
            "card_blank_number", model_table, column, [column],
            "measured", _hinted(hints, "blank_number", model_table["name"], column),
            len(blanks), _totals(table, measured, blanks), options))
    return cards


def _formula_card(model_table: dict, numeric: list[str], hints,
                  formula: dict | None) -> list[dict]:
    if formula is None:
        return []
    if formula["result"] not in numeric and formula["rateColumn"] not in numeric:
        return []
    return [_card(
        "card_formula", model_table, formula["result"], [formula["result"]],
        "measured", _hinted(hints, "formula", model_table["name"], formula["result"]),
        0, [], [], formula)]


def _overlaps(cards: list[dict], row_sets: dict[int, set[int]]) -> None:
    for position, card in enumerate(cards):
        rows = row_sets[position]
        for other_position, other in enumerate(cards):
            if other_position == position or other["tableId"] != card["tableId"]:
                continue
            shared = len(rows & row_sets[other_position])
            if shared:
                card["overlaps"].append({"kind": other["kind"], "column": other["column"],
                                         "rows": shared})


def build_cards(scope: dict, data_model: dict, tables: list[dict],
                hints: list[dict] | None = None) -> list[dict]:
    """→ every card of the scope, measured at the machine, in the closed order.

    `hints` are already filtered by `build_problem_scope` (BD-T04); a hint can
    only relax a card condition, never create a card without measured evidence.
    """
    hint_set = {(hint["type"], hint["table"], hint.get("column"))
                for hint in hints or []}
    measured_tables = {table["id"]: table for table in tables}
    used: dict[str, list[str]] = {}
    for use in scope.get("uses") or []:
        used.setdefault(use["tableId"], [])
        if use["column"] not in used[use["tableId"]]:
            used[use["tableId"]].append(use["column"])
    join_columns = _join_columns(scope, data_model)
    cards: list[dict] = []
    rows_by_card: dict[int, set[int]] = {}
    for model_table in data_model.get("tables") or []:
        table = measured_tables.get(model_table["tableId"])
        columns = used.get(model_table["tableId"]) or []
        if table is None or not columns:
            continue
        numeric = _numeric_used(columns, model_table)
        measured = _measured_columns(columns, model_table)
        formula = _formula(table, model_table)
        table_cards = (
            _missing_link_cards(table, model_table, columns, measured, join_columns, hint_set)
            + _negative_card(table, model_table, numeric, measured, hint_set)
            + _zero_cards(table, model_table, numeric, measured, hint_set)
            + _blank_number_cards(table, model_table, numeric, measured, hint_set)
            + _formula_card(model_table, numeric, hint_set, formula))
        for card in table_cards:
            cards.append(card)
            rows_by_card[id(card)] = _affected_rows(table, card)
    order = {kind: position for position, kind in enumerate(KIND_ORDER)}
    cards.sort(key=lambda card: (card["tableId"], order[card["kind"]],
                                 card["column"] or ""))
    _overlaps(cards, {position: rows_by_card[id(card)] for position, card in enumerate(cards)})
    return cards


def _affected_rows(table: dict, card: dict) -> set[int]:
    rows = table["rows"]
    if card["kind"] == "card_missing_link":
        return _blank_rows(rows, table["header"].index(card["column"]))
    if card["kind"] == "card_negative":
        affected: set[int] = set()
        for column in card["columns"]:
            affected |= _negative_rows(rows, table["header"].index(column))
        return affected
    if card["kind"] == "card_zero":
        return _zero_rows(rows, table["header"].index(card["column"]))
    if card["kind"] == "card_blank_number":
        return _blank_rows(rows, table["header"].index(card["column"]))
    return set()
