"""Independent native Table evidence for a reviewed CSV import.

The client reports the Table it read back; the server derives the expected
header hash from its own verified after-image and only accepts one Table that
starts at A1 with the reviewed shape.
"""

from pbip_assistant.sources.assistant_ingest import canonical_hash


def expected_tables(packages):
    return [{"targetName": sheet["targetName"], "rowCount": sheet["table"]["rowCount"],
             "columnCount": sheet["table"]["columnCount"], "headerHash": sheet["table"]["headerHash"]}
            for package in packages if package.get("kind") == "csv"
            for sheet in package.get("sheets", []) if "table" in sheet]


def tables_verified(expected, after_image, receipt_tables):
    if not expected:
        return True
    if not isinstance(receipt_tables, list):
        return False
    sheets = after_image.get("sheets") if isinstance(after_image, dict) else None
    if not isinstance(sheets, list):
        return False
    by_name = {sheet.get("name"): sheet for sheet in sheets if isinstance(sheet, dict)}
    for wanted in expected:
        sheet = by_name.get(wanted["targetName"])
        if not sheet or not sheet.get("values") or not sheet["values"][0]:
            return False
        matches = [entry for entry in receipt_tables
                   if isinstance(entry, dict) and entry.get("sheetId") == sheet.get("sheetId")]
        if len(matches) != 1:
            return False
        entry = matches[0]
        if (entry.get("rowIndex") != 0 or entry.get("columnIndex") != 0
                or entry.get("rowCount") != wanted["rowCount"]
                or entry.get("columnCount") != wanted["columnCount"]
                or entry.get("showHeaders") is not True or entry.get("showTotals") is not False
                or not isinstance(entry.get("tableId"), str) or not entry["tableId"]
                or not isinstance(entry.get("name"), str) or not entry["name"].startswith("tbl_")):
            return False
        if canonical_hash(sheet["values"][0]) != wanted["headerHash"]:
            return False
    return True
