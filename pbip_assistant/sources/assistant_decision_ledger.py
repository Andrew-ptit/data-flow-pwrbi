"""Pure decision ledger for level-1 findings in the problem scope (feature 010).

No I/O, no AI, no mutation. A decision is keyed by the finding identity and
bound to a signature of its measured evidence, so a remeasure that changes the
counts or evidence asks again.
"""

from __future__ import annotations

from copy import deepcopy

from .assistant_ingest import canonical_hash


_DATE_CODES = ("DQ_DATE_AS_TEXT", "DQ_MIXED_TYPE")
_NUMBER_CODE = "DQ_NUMBER_AS_TEXT"
_DUPLICATE_CODES = ("DQ_DUPLICATE_KEY", "DQ_DUPLICATE_ROW")
_MISSING_CODE = "DQ_MISSING_VALUE"
_SNAPSHOT_CODE = "DW_SNAPSHOT_SUM"
_WRITABLE_KINDS = ("date_proven", "date_unproven", "number_proven",
                   "number_unproven", "duplicate")
# Closed card choices (HANDOFF §2). T4 carries no numeric option, so its choices
# cannot be derived from `options`.
_CARD_CHOICES = {
    "card_missing_link": ["drop", "na", "keep_blank", "other"],
    "card_negative": ["include", "exclude", "split", "other"],
    "card_zero": ["keep", "exclude", "other"],
    "card_formula": ["confirm", "reject", "other"],
    "card_blank_number": ["ignore", "zero", "drop", "other"],
}


def decision_key(item: dict) -> str:
    """Stable identity of one warning or scope warning."""
    return "dk_" + canonical_hash([item["code"], item.get("tableId"),
                                   item.get("column") or ""])[7:19]


def decision_signature(item: dict, finding: dict | None) -> str:
    """Evidence signature; any change asks the user again (PG-D08)."""
    evidence = finding or {}
    return canonical_hash([item["code"], item.get("tableId"), item.get("column"),
                           item.get("count"), item.get("total"),
                           item.get("dateEvidence"), evidence.get("numberEvidence")])


def _kind(item: dict, finding: dict | None) -> str:
    code = item["code"]
    if code == _SNAPSHOT_CODE:
        return "snapshot"
    if code == _NUMBER_CODE:
        style = (finding or {}).get("numberEvidence", {}).get("style")
        return "number_proven" if style in ("A", "B") else "number_unproven"
    if code in _DATE_CODES:
        shapes = (item.get("dateEvidence") or {}).get("shapes") or []
        if shapes:
            orders = {shape.get("order") for shape in shapes}
            if orders <= {"DMY", "MDY"}:
                return "date_proven"
            if orders & {"conflict", "unknown"}:
                return "date_unproven"
        return "mixed_other"
    if code in _DUPLICATE_CODES:
        return "duplicate"
    if code == _MISSING_CODE:
        return "missing_key"
    return "mixed_other"


def _choices(kind: str) -> list[str]:
    if kind == "missing_key":
        return ["drop_rows", "keep_rows", "other"]
    if kind == "snapshot":
        return ["snapshot_yes", "snapshot_no", "other"]
    return ["keep", "other"]


def _writable(kind: str, item: dict, data_model: dict) -> bool:
    if kind not in _WRITABLE_KINDS:
        return False
    table = next((table for table in data_model["tables"]
                  if table["tableId"] == item.get("tableId")), None)
    return bool(table and table["measuredOn"]["mode"] == "full")


def card_key(card: dict) -> str:
    """Stable identity of one decision card (BD-T03)."""
    return "dk_" + canonical_hash([card["kind"], card["tableId"],
                                   card["column"] or ""])[7:19]


def card_signature(card: dict) -> str:
    """Evidence signature of a card; a hint flag never changes it."""
    return canonical_hash({key: value for key, value in card.items() if key != "hinted"})


def _card_item(card: dict, ledger: dict) -> dict:
    key = card_key(card)
    signature = card_signature(card)
    saved = ledger.get(key) if isinstance(ledger, dict) else None
    choice = (saved or {}).get("choice") if (saved or {}).get("signature") == signature else None
    return {**deepcopy(card), "key": key, "signature": signature,
            "code": card["kind"], "level": 1, "warningId": None,
            "choices": list(_CARD_CHOICES[card["kind"]]),
            "writable": False, "choice": choice, "note": (saved or {}).get("note")}


def scope_decisions(scope: dict, data_model: dict, data_profile: dict,
                    ledger: dict, cards: list[dict] | None = None) -> list[dict]:
    """→ every level-1 scope item and decision card with its saved decision.

    The 010 missing-key frame is gone: `card_missing_link` (BD-T03) asks the
    same question with measured evidence and a `N/A` option.
    """
    findings = {finding["id"]: finding for finding in data_profile.get("findings", [])}
    warnings = {warning["id"]: warning for warning in data_model.get("warnings", [])}
    items = []
    for warning_id in scope.get("warnings") or []:
        warning = warnings.get(warning_id)
        if warning is None or warning["level"] != 1:
            continue
        items.append((warning, findings.get(warning.get("sourceFindingId"))))
    for extra in scope.get("extraWarnings") or []:
        if extra.get("code") == _SNAPSHOT_CODE and extra.get("level") == 1:
            items.append((extra, None))
    result = []
    for item, finding in items:
        key = decision_key(item)
        signature = decision_signature(item, finding)
        kind = _kind(item, finding)
        if kind == "missing_key":
            continue
        saved = ledger.get(key) if isinstance(ledger, dict) else None
        choice = (saved or {}).get("choice") if (saved or {}).get("signature") == signature else None
        result.append({
            "key": key, "signature": signature, "kind": kind, "code": item["code"],
            "warningId": item.get("id"),
            "level": item["level"], "tableId": item.get("tableId"),
            "tableName": item.get("tableName"), "column": item.get("column"),
            "count": item.get("count"), "total": item.get("total"),
            "choices": _choices(kind),
            "writable": _writable(kind, item, data_model),
            "choice": choice,
        })
    result.extend(_card_item(card, ledger) for card in cards or [])
    return sorted(result, key=lambda item: (item["level"], item["tableId"] or "",
                                            item["column"] or "", item["code"]))


def missing_decisions(items: list[dict]) -> list[dict]:
    return [item for item in items if item["choice"] is None]
