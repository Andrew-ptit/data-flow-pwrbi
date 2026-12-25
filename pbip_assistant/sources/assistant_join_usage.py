"""Derived, deterministic `joinUsage` for public Assistant branch cards (005).

Pure module: no I/O, no AI, no network. It reads a normalized plan, the
`modelView` 1.1, the measured questions and the answers used for planning, and
returns one item per `table.mergeTables` step (contracts/relationship-evidence.md
§6–§7). It never mutates its inputs and never changes `planHash`,
`planningHash`, the frozen Spec, the Record or the Codex request.

Malformed merge data degrades to an `unresolved` item instead of raising; such
input can only come from a caller that bypassed plan normalization.
"""

from __future__ import annotations

from pbip_assistant.powerquery.typed.model import JOIN_KINDS
from .assistant_model_view import TIER_CANDIDATE, TIER_REFERENCE


VERDICT_CONFIRMED = "confirmed"
VERDICT_UNCONFIRMED = "unconfirmed"
VERDICT_REJECTED = "rejected"
VERDICT_WEAK = "weak"
VERDICT_UNMEASURED = "unmeasured"
VERDICT_UNRESOLVED = "unresolved"

ANSWER_CONFIRM = "Xác nhận"
ANSWER_REJECT = "Không nối"
MERGE_OPERATION = "table.mergeTables"


def _resolved_columns(plan: dict) -> dict:
    """columnId → (source, column) when it names exactly one source column."""
    sources = plan.get("sources")
    if not isinstance(sources, list):
        return {}
    found: dict[str, list[tuple[dict, dict]]] = {}
    for source in sources:
        if not isinstance(source, dict):
            continue
        columns = source.get("columns")
        if not isinstance(columns, list):
            continue
        for column in columns:
            if not isinstance(column, dict):
                continue
            column_id, name = column.get("columnId"), column.get("name")
            if isinstance(column_id, str) and isinstance(name, str):
                found.setdefault(column_id, []).append((source, column))
    return {column_id: entries[0] for column_id, entries in found.items() if len(entries) == 1}


def _model_tables(model_view: dict) -> dict:
    """table name → table when the name is unique in the view."""
    tables = model_view.get("tables") if isinstance(model_view, dict) else None
    if not isinstance(tables, list):
        return {}
    found: dict[str, list[dict]] = {}
    for table in tables:
        if not isinstance(table, dict):
            continue
        name, table_id = table.get("name"), table.get("tableId")
        if isinstance(name, str) and isinstance(table_id, str):
            found.setdefault(name, []).append(table)
    return {name: entries[0] for name, entries in found.items() if len(entries) == 1}


def _key_pairs(parameters) -> list[tuple[str, str]] | None:
    pairs = parameters.get("keyPairs") if isinstance(parameters, dict) else None
    if not isinstance(pairs, list) or not pairs:
        return None
    result = []
    for pair in pairs:
        if not isinstance(pair, dict):
            return None
        left, right = pair.get("leftColumnId"), pair.get("rightColumnId")
        if not isinstance(left, str) or not isinstance(right, str):
            return None
        result.append((left, right))
    return result


def _side(column_ids: list[str], index: dict):
    """→ (source, [column names]) when every id resolves into one source."""
    resolved = []
    for column_id in column_ids:
        entry = index.get(column_id)
        if entry is None:
            return None
        resolved.append(entry)
    sources = {id(source) for source, _ in resolved}
    if len(sources) != 1:
        return None
    return resolved[0][0], [column["name"] for _, column in resolved]


def _pair_set(relationship: dict):
    from_columns, to_columns = relationship.get("fromColumns"), relationship.get("toColumns")
    if not isinstance(from_columns, list) or not isinstance(to_columns, list) \
            or len(from_columns) != len(to_columns) \
            or not all(isinstance(column, str) for column in (*from_columns, *to_columns)):
        return None
    return frozenset(zip(from_columns, to_columns, strict=True))


def _match(relationships: list, left_table: dict, right_table: dict, pairs: list[tuple[str, str]]):
    """→ (relationship, "forward" | "reverse") per §7.2, or None."""
    wanted = frozenset(pairs)
    reversed_pairs = frozenset((right, left) for left, right in pairs)
    matches = []
    for relationship in relationships:
        if not isinstance(relationship, dict):
            continue
        relationship_pairs = _pair_set(relationship)
        if relationship_pairs is None:
            continue
        if (relationship.get("fromTable") == left_table["tableId"]
                and relationship.get("toTable") == right_table["tableId"]
                and relationship_pairs == wanted):
            matches.append((relationship, "forward"))
        elif (relationship.get("fromTable") == right_table["tableId"]
                and relationship.get("toTable") == left_table["tableId"]
                and relationship_pairs == reversed_pairs):
            matches.append((relationship, "reverse"))
    if not matches:
        return None
    return min(matches, key=lambda entry: (entry[0].get("tier") != TIER_REFERENCE,
                                           entry[1] != "forward",
                                           str(entry[0].get("id", ""))))


def _answers(answers) -> dict:
    if not isinstance(answers, list):
        return {}
    result = {}
    for answer in answers:
        if not isinstance(answer, dict):
            continue
        question_id, value = answer.get("questionId"), answer.get("answer")
        if isinstance(question_id, str) and isinstance(value, str) and value:
            result[question_id] = value
    return result


def _unresolved_item(step: dict) -> dict:
    step_id = step.get("stepId")
    operation = step.get("operation")
    parameters = operation.get("parameters") if isinstance(operation, dict) else None
    join_kind = parameters.get("joinKind") if isinstance(parameters, dict) else None
    return {"stepId": step_id if isinstance(step_id, str) and step_id else None,
            "joinKind": join_kind if isinstance(join_kind, str) and join_kind in JOIN_KINDS else None,
            "resolved": False, "leftTable": None, "rightTable": None, "pairs": [],
            "relationshipId": None, "direction": None, "tier": None, "tierReason": None,
            "wireState": None, "questionId": None, "answer": None,
            "verdict": VERDICT_UNRESOLVED}


def _join_item(step: dict, index: dict, tables: dict, relationships: list, answers: dict) -> dict:
    item = _unresolved_item(step)
    parameters = step["operation"]["parameters"] if isinstance(step.get("operation"), dict) else None
    pairs = _key_pairs(parameters)
    if pairs is None:
        return item
    left = _side([pair[0] for pair in pairs], index)
    right = _side([pair[1] for pair in pairs], index)
    if left is None or right is None:
        return item
    left_table = tables.get(left[0].get("sheetName"))
    right_table = tables.get(right[0].get("sheetName"))
    if left_table is None or right_table is None:
        return item
    name_pairs = list(zip(left[1], right[1], strict=True))
    item.update({"resolved": True, "leftTable": left_table["name"], "rightTable": right_table["name"],
                 "pairs": [{"left": left_name, "right": right_name}
                           for left_name, right_name in name_pairs]})
    matched = _match(relationships, left_table, right_table, name_pairs)
    if matched is None:
        item["verdict"] = VERDICT_UNMEASURED
        return item
    relationship, direction = matched
    item.update({"relationshipId": relationship.get("id"), "direction": direction,
                 "tier": relationship.get("tier"), "tierReason": relationship.get("tierReason"),
                 "wireState": relationship.get("wireState"),
                 "questionId": relationship.get("questionId")})
    question_id = item["questionId"]
    answer = answers.get(question_id) if isinstance(question_id, str) else None
    item["answer"] = answer
    if answer == ANSWER_REJECT:
        item["verdict"] = VERDICT_REJECTED
    elif answer == ANSWER_CONFIRM:
        item["verdict"] = VERDICT_CONFIRMED
    elif item["tier"] == TIER_CANDIDATE:
        item["verdict"] = VERDICT_WEAK
    elif question_id is None:
        item["verdict"] = VERDICT_CONFIRMED
    else:
        item["verdict"] = VERDICT_UNCONFIRMED
    return item


def plan_join_usage(plan: dict, model_view: dict, questions: list[dict], answers: list[dict]) -> list[dict]:
    """plan đã chuẩn hoá + modelView 1.1 + câu hỏi + answers → joinUsage theo contract §6–§7. Thuần."""
    if not isinstance(plan, dict):
        return []
    steps = plan.get("steps")
    if not isinstance(steps, list):
        return []
    merges = [step for step in steps
              if isinstance(step, dict) and isinstance(step.get("operation"), dict)
              and step["operation"].get("type") == MERGE_OPERATION]
    if not merges:
        return []
    index = _resolved_columns(plan)
    tables = _model_tables(model_view)
    relationships = model_view.get("relationships") if isinstance(model_view, dict) else None
    if not isinstance(relationships, list):
        relationships = []
    answer_map = _answers(answers)
    return [_join_item(step, index, tables, relationships, answer_map) for step in merges]


def _hop_parts(hop) -> tuple[str, str, str | None, str | None] | None:
    """→ (fromTable, toTable, fromColumn | None, toColumn | None) of one confirmed hop."""
    if not isinstance(hop, dict):
        return None
    from_ref, to_ref = hop.get("from"), hop.get("to")
    if not isinstance(from_ref, str) or not isinstance(to_ref, str):
        return None
    if hop.get("by") == "manual":
        from_table, _, from_column = from_ref.partition(".")
        to_table, _, to_column = to_ref.partition(".")
        if not all((from_table, from_column, to_table, to_column)):
            return None
        return from_table, to_table, from_column, to_column
    return from_ref, to_ref, None, None


def _hop_direction(hop, left_table: dict, right_table: dict,
                   pairs: list[tuple[str, str]]) -> str | None:
    parts = _hop_parts(hop)
    if parts is None:
        return None
    from_table, to_table, from_column, to_column = parts
    if from_table == left_table["tableId"] and to_table == right_table["tableId"]:
        if from_column is None or pairs == [(from_column, to_column)]:
            return "forward"
    if from_table == right_table["tableId"] and to_table == left_table["tableId"]:
        if from_column is None or pairs == [(to_column, from_column)]:
            return "reverse"
    return None


def _declined(joins: dict, left_table: dict, right_table: dict) -> bool:
    declined = joins.get("none")
    if not isinstance(declined, list):
        return False
    wanted = {left_table["tableId"], right_table["tableId"]}
    return any(isinstance(pair, (list, tuple)) and len(pair) == 2
               and set(pair) == wanted for pair in declined)


def _relationship_id(relationships: list, left_table: dict, right_table: dict,
                     pairs: list[tuple[str, str]]) -> str | None:
    matched = _match(relationships, left_table, right_table, pairs)
    if matched is not None:
        return matched[0].get("id")
    candidates = [relationship for relationship in relationships
                  if isinstance(relationship, dict)
                  and {relationship.get("fromTable"), relationship.get("toTable")}
                  == {left_table["tableId"], right_table["tableId"]}]
    if not candidates:
        return None
    return min(candidates, key=lambda relationship: str(relationship.get("id", ""))).get("id")


def _scoped_item(step: dict, index: dict, tables: dict, relationships: list, joins: dict) -> dict:
    item = _unresolved_item(step)
    parameters = step["operation"]["parameters"] if isinstance(step.get("operation"), dict) else None
    pairs = _key_pairs(parameters)
    if pairs is None:
        return item
    left = _side([pair[0] for pair in pairs], index)
    right = _side([pair[1] for pair in pairs], index)
    if left is None or right is None:
        return item
    left_table = tables.get(left[0].get("sheetName"))
    right_table = tables.get(right[0].get("sheetName"))
    if left_table is None or right_table is None:
        return item
    name_pairs = list(zip(left[1], right[1], strict=True))
    item.update({"resolved": True, "leftTable": left_table["name"], "rightTable": right_table["name"],
                 "pairs": [{"left": left_name, "right": right_name}
                           for left_name, right_name in name_pairs]})
    confirmed, direction = None, None
    hops = joins.get("joins") if isinstance(joins.get("joins"), list) else []
    for hop in hops:
        direction = _hop_direction(hop, left_table, right_table, name_pairs)
        if direction is not None:
            confirmed = hop
            break
    if confirmed is not None:
        item.update({"relationshipId": None if confirmed.get("by") == "manual"
                     else _relationship_id(relationships, left_table, right_table, name_pairs),
                     "direction": direction, "tier": TIER_REFERENCE, "tierReason": None,
                     "wireState": "safe", "questionId": None,
                     "answer": None if confirmed.get("by") == "auto" else ANSWER_CONFIRM,
                     "verdict": VERDICT_CONFIRMED})
        return item
    matched = _match(relationships, left_table, right_table, name_pairs)
    item.update({"tier": TIER_REFERENCE, "tierReason": None, "wireState": "safe", "questionId": None})
    if _declined(joins, left_table, right_table):
        item.update({"relationshipId": matched[0].get("id") if matched is not None else None,
                     "direction": matched[1] if matched is not None else None,
                     "answer": ANSWER_REJECT, "verdict": VERDICT_REJECTED})
        return item
    if matched is None:
        item["verdict"] = VERDICT_UNMEASURED
        return item
    item.update({"relationshipId": matched[0].get("id"), "direction": matched[1],
                 "verdict": VERDICT_UNCONFIRMED})
    return item


def plan_join_usage_scoped(plan: dict, data_model: dict, joins: dict) -> list[dict]:
    """Scoped plan + `dataModel` + confirmed joins → `joinUsage` (feature 007, T724). Pure."""
    if not isinstance(plan, dict):
        return []
    steps = plan.get("steps")
    if not isinstance(steps, list):
        return []
    merges = [step for step in steps
              if isinstance(step, dict) and isinstance(step.get("operation"), dict)
              and step["operation"].get("type") == MERGE_OPERATION]
    if not merges:
        return []
    index = _resolved_columns(plan)
    tables = _model_tables(data_model)
    relationships = data_model.get("relationships") if isinstance(data_model, dict) else None
    if not isinstance(relationships, list):
        relationships = []
    context = joins if isinstance(joins, dict) else {}
    return [_scoped_item(step, index, tables, relationships, context) for step in merges]
