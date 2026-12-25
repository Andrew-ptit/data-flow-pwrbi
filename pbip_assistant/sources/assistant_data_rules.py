"""Cross-column rule probe for the derived `dataProfile` (feature 006A2, T611).

Pure module: no I/O, no AI, no network. It never mutates its inputs and never
takes part in `understandHash`, `snapshotHash` or any planning hash. The
contract is `specs/006-data-quality-profile/contracts/data-profile-a2.md` §2.
"""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal

from .assistant_cells import DATETIME_RE, DATE_RE, NUMBER_RE, example
from .assistant_ingest import canonical_hash


DEFAULT_RULE_BUDGET = 2_000_000
MAX_RULE_COLUMNS = 8
HEAD_ROWS = 200
MIN_HEAD_ROWS = 5
MIN_CORRECT_NUMERATOR = 19
MIN_CORRECT_DENOMINATOR = 20
EQUAL_TOLERANCE = Decimal("0.01")
MAX_EXAMPLES = 3
RULE_SEVERITY = "medium"


class RuleBudget:
    """Evaluation budget shared by every table of one `dataProfile`."""

    def __init__(self, limit: int = DEFAULT_RULE_BUDGET) -> None:
        self.limit = max(0, int(limit))
        self.spent = 0
        self.truncated = False

    @property
    def remaining(self) -> int:
        return max(0, self.limit - self.spent)

    def take(self, units: int = 1) -> bool:
        """Reserve `units` row evaluations; mark truncation when short."""
        if self.truncated:
            return False
        if units > self.remaining:
            self.truncated = True
            return False
        self.spent += units
        return True


class _BudgetExhausted(Exception):
    pass


def _spend(budget: RuleBudget) -> None:
    if not budget.take():
        raise _BudgetExhausted


def _at_least_ninety_five(correct: int, total: int) -> bool:
    return total > 0 and correct * MIN_CORRECT_DENOMINATOR >= total * MIN_CORRECT_NUMERATOR


def _date_value(value: str, kind: str) -> date | datetime | None:
    if kind == "date":
        if not DATE_RE.fullmatch(value):
            return None
        try:
            return date.fromisoformat(value)
        except ValueError:
            return None
    if not DATETIME_RE.fullmatch(value):
        return None
    try:
        return datetime.fromisoformat(value.replace(" ", "T", 1))
    except ValueError:
        return None


def _number_value(value: str) -> Decimal | None:
    return Decimal(value) if NUMBER_RE.fullmatch(value) else None


def _finding(code: str, table: dict, column: str, columns: list[str], count: int, total: int,
             sentence: str, examples: list[dict]) -> dict:
    return {
        "id": "dq_" + canonical_hash([code, table["id"], column])[7:31],
        "code": code, "severity": RULE_SEVERITY, "tableId": table["id"], "tableName": table["name"],
        "column": column, "columns": columns, "count": count, "total": total,
        "sentence": sentence, "examples": examples,
    }


def _date_rule_findings(table: dict, columns_profile: list[dict], budget: RuleBudget,
                        used_sets: set[frozenset[int]]) -> list[dict]:
    rows = table["rows"]
    head = rows[:HEAD_ROWS]
    date_columns = [(index, column["name"], column["kind"])
                    for index, column in enumerate(columns_profile)
                    if column["kind"] in ("date", "datetime")][:MAX_RULE_COLUMNS]
    findings = []
    for position, (left_index, left_name, left_kind) in enumerate(date_columns):
        for right_index, right_name, right_kind in date_columns[position + 1:]:
            if right_kind != left_kind:
                continue
            equal = sufficient = 0
            for row in head:
                _spend(budget)
                left = _date_value(row[left_index], left_kind)
                right = _date_value(row[right_index], right_kind)
                if left is None or right is None:
                    continue
                sufficient += 1
                if left == right:
                    equal += 1
            if sufficient == 0 or _at_least_ninety_five(equal, sufficient):
                continue
            for first_index, second_index, first_name, second_name in (
                    (left_index, right_index, left_name, right_name),
                    (right_index, left_index, right_name, left_name)):
                head_correct = head_sufficient = 0
                for row in head:
                    _spend(budget)
                    first = _date_value(row[first_index], left_kind)
                    second = _date_value(row[second_index], right_kind)
                    if first is None or second is None:
                        continue
                    head_sufficient += 1
                    if first <= second:
                        head_correct += 1
                if head_sufficient < MIN_HEAD_ROWS or not _at_least_ninety_five(head_correct,
                                                                                head_sufficient):
                    continue
                correct = total = 0
                violations = []
                for index, row in enumerate(rows):
                    _spend(budget)
                    first = _date_value(row[first_index], left_kind)
                    second = _date_value(row[second_index], right_kind)
                    if first is None or second is None:
                        continue
                    total += 1
                    if first <= second:
                        correct += 1
                    else:
                        violations.append((index, row[first_index]))
                if _at_least_ninety_five(correct, total) and violations:
                    used = frozenset((first_index, second_index))
                    if used not in used_sets:
                        used_sets.add(used)
                        findings.append(_finding(
                            "DQ_RULE_DATE_ORDER", table, f"{first_name} \u2264 {second_name}",
                            [first_name, second_name], len(violations), total,
                            f"{table['name']}: {len(violations)} dòng có {first_name} sau {second_name}",
                            [example(index, value) for index, value in violations[:MAX_EXAMPLES]]))
                break
    return findings


def _product_candidates(number_columns: list[tuple[int, str]], result_index: int):
    for position, (first_index, first_name) in enumerate(number_columns):
        for second_index, second_name in number_columns[position + 1:]:
            if result_index in (first_index, second_index):
                continue
            yield (first_index, first_name), (second_index, second_name), None
    for position, (first_index, first_name) in enumerate(number_columns):
        for second_index, second_name in number_columns[position + 1:]:
            if result_index in (first_index, second_index):
                continue
            for third_index, third_name in number_columns:
                if third_index in (first_index, second_index, result_index):
                    continue
                yield (first_index, first_name), (second_index, second_name), (third_index, third_name)


def _product_values(row: list[str], indexes: list[int]) -> list[Decimal] | None:
    values = []
    for index in indexes:
        value = _number_value(row[index])
        if value is None:
            return None
        values.append(value)
    return values


def _product_holds(values: list[Decimal]) -> bool:
    target = values[1] * values[2]
    if len(values) == 4:
        target -= values[3]
    return abs(values[0] - target) <= EQUAL_TOLERANCE


def _product_rule_findings(table: dict, columns_profile: list[dict], budget: RuleBudget,
                           used_sets: set[frozenset[int]]) -> list[dict]:
    rows = table["rows"]
    head = rows[:HEAD_ROWS]
    number_columns = [(index, column["name"]) for index, column in enumerate(columns_profile)
                      if column["kind"] == "number"][:MAX_RULE_COLUMNS]
    findings = []
    for result_index, result_name in reversed(number_columns):
        for first, second, third in _product_candidates(number_columns, result_index):
            indexes = [result_index, first[0], second[0]] + ([third[0]] if third else [])
            head_correct = head_sufficient = 0
            head_values = set()
            for row in head:
                _spend(budget)
                values = _product_values(row, indexes)
                if values is None:
                    continue
                head_sufficient += 1
                head_values.add(values[0])
                if _product_holds(values):
                    head_correct += 1
            if len(head_values) < 3:
                continue
            if head_sufficient < MIN_HEAD_ROWS or not _at_least_ninety_five(head_correct,
                                                                            head_sufficient):
                continue
            correct = total = 0
            violations = []
            for index, row in enumerate(rows):
                _spend(budget)
                values = _product_values(row, indexes)
                if values is None:
                    continue
                total += 1
                if _product_holds(values):
                    correct += 1
                else:
                    violations.append((index, row[result_index]))
            if _at_least_ninety_five(correct, total) and violations:
                used = frozenset(indexes)
                if used not in used_sets:
                    used_sets.add(used)
                    names = [result_name, first[1], second[1]] + ([third[1]] if third else [])
                    expression = f"{result_name} = {first[1]} \u00d7 {second[1]}"
                    sentence = (f"{table['name']}: {len(violations)} dòng có {result_name} khác "
                                f"{first[1]} \u00d7 {second[1]}")
                    if third is not None:
                        expression += f" \u2212 {third[1]}"
                        sentence += f" \u2212 {third[1]}"
                    findings.append(_finding(
                        "DQ_RULE_PRODUCT", table, expression, names, len(violations), total, sentence,
                        [example(index, value) for index, value in violations[:MAX_EXAMPLES]]))
            break
    return findings


def find_rule_findings(table: dict, columns_profile: list[dict], *,
                       budget: RuleBudget | int) -> tuple[list[dict], bool]:
    """Rule findings for one measured table (contract a2 §2).

    `table` holds the measured rows only (`{"id","name","header","rows"}`) and
    `columns_profile` follows the header order. `budget` is the evaluation
    budget shared by every table of the profile; an integer is accepted as a
    one-off limit. Returns `(findings, truncated)` and never raises on an
    exhausted budget.
    """
    if isinstance(budget, int):
        budget = RuleBudget(budget)
    findings: list[dict] = []
    used_sets: set[frozenset[int]] = set()
    try:
        findings.extend(_date_rule_findings(table, columns_profile, budget, used_sets))
        findings.extend(_product_rule_findings(table, columns_profile, budget, used_sets))
    except _BudgetExhausted:
        pass
    return findings, budget.truncated
