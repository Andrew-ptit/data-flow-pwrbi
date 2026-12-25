"""Pure builders for the fixed M queries, the Calendar DAX table and the
reconcile DAX queries of the step-9 contract.  No I/O: every function
returns a string or raises ``LD_PBI_CLEAN_INVALID`` when a name carries a
control character.  The check harness rebuilds the same strings
independently and compares byte for byte.
"""
import unicodedata

from .mcp_client import LiveError

_M_TYPES = {"text": "type text", "number": "type number",
            "date": "type date"}

CALENDAR_COLUMNS = [{"name": "Date", "type": "date"},
                    {"name": "Year", "type": "number"},
                    {"name": "Quarter", "type": "text"},
                    {"name": "Month", "type": "number"},
                    {"name": "MonthName", "type": "text"},
                    {"name": "Day", "type": "number"}]


def _check(name) -> str:
    if not isinstance(name, str) or any(
            unicodedata.category(ch)[0] == "C" for ch in name):
        raise LiveError("LD_PBI_CLEAN_INVALID", "control character in name")
    return name


def quoted(text: str) -> str:
    """M/DAX string literal for ``text`` (inner quotes doubled)."""
    return '"' + _check(text).replace('"', '""') + '"'


def dax_table(name: str) -> str:
    """``'name'`` reference (inner single quotes doubled)."""
    return "'" + _check(name).replace("'", "''") + "'"


def dax_column(name: str) -> str:
    """``[name]`` reference (inner ``]`` doubled)."""
    return "[" + _check(name).replace("]", "]]") + "]"


def m_table(file_name: str, columns: list) -> str:
    """The fixed per-table M query: one ``*_sach.csv`` via CleanDataFolder."""
    typed = ", ".join(
        "{" + quoted(c["name"]) + ", " + _M_TYPES[c["type"]] + "}"
        for c in columns)
    return (
        "let\n"
        "  Source = Csv.Document(File.Contents(CleanDataFolder & "
        + quoted("\\" + _check(file_name))
        + "), [Delimiter=\",\", Columns=" + str(len(columns))
        + ", Encoding=65001, QuoteStyle=QuoteStyle.Csv]),\n"
        "  Promoted = Table.PromoteHeaders(Source, "
        "[PromoteAllScalars=true]),\n"
        "  Typed = Table.TransformColumnTypes(Promoted, {" + typed
        + "}, \"en-US\")\n"
        "in\n"
        "  Typed")


def calendar_dax(year_from: int, year_to: int) -> str:
    """The single fixed Calendar expression (owner decision B9)."""
    return ("ADDCOLUMNS(CALENDAR(DATE(" + str(year_from) + ",1,1), DATE("
            + str(year_to) + ",12,31)), \"Year\", YEAR([Date]), "
            "\"Quarter\", \"Q\" & ROUNDUP(MONTH([Date])/3,0), \"Month\", "
            "MONTH([Date]), \"MonthName\", FORMAT([Date],\"MMMM\"), "
            "\"Day\", DAY([Date]))")


def reconcile_dax(table: str, totals_columns: list) -> str:
    """``EVALUATE ROW("rows", COUNTROWS('<t>'), "<c>", SUM('<t>'[<c>]), …)``."""
    parts = ['"rows"', "COUNTROWS(" + dax_table(table) + ")"]
    for column in totals_columns:
        parts += [quoted(column),
                  "SUM(" + dax_table(table) + dax_column(column) + ")"]
    return "EVALUATE ROW(" + ", ".join(parts) + ")"


def measure_test_dax(table: str, name: str, expression: str,
                     group_by=None) -> list:
    """The run-test queries of the step-10 contract, verbatim:
    ``DEFINE MEASURE '<t>'[<n>] = <expr> EVALUATE ROW("value", [<n>])``
    plus a ``TOPN(20, SUMMARIZECOLUMNS(…))`` probe when ``group_by`` is
    ``{"table", "column"}``."""
    queries = ["DEFINE MEASURE " + dax_table(table) + dax_column(name)
               + " = " + _check(expression)
               + " EVALUATE ROW(\"value\", " + dax_column(name) + ")"]
    if group_by:
        queries.append(
            "EVALUATE TOPN(20, SUMMARIZECOLUMNS("
            + dax_table(group_by["table"]) + dax_column(group_by["column"])
            + ", \"value\", " + dax_column(name) + "))")
    return queries
