"""Bounded detection and forward-only CSV/XLSX rows for feature 012.

iter_rows yields the header first, followed by data rows. Its iterator exposes
bytes_read (physical input bytes consumed, monotonic), row_number (logical CSV
record or XLSX worksheet row), and close(). Early-stopping callers must close it.
detect_reading returns reading options; ambiguous CSV delimiters are returned
as candidates with delimiter=None, and multiple worksheets require a choice.
"""
from __future__ import annotations

import codecs
from collections import deque
import csv
import io
import os
from pathlib import Path
import re
import stat
from xml.etree import ElementTree as ET
from zipfile import ZipFile, BadZipFile

from pbip_assistant.errors import InputError
from pbip_assistant.sources.csv_source import (
    DELIMITER_CANDIDATES, _delimiter_shape, _select_encoding,
)
from pbip_assistant.sources.xlsx import (
    MAIN, REL, PKG_REL, _cell_value, _column_index, _read_styles, _safe_member, _text,
)

MAX_BYTES_PER_FILE = 512 * 1024 * 1024
MAX_BYTES_PER_SET = 1024 * 1024 * 1024
MAX_ROWS = 5_000_000
MAX_COLUMNS = 512
MAX_CELL_CHARS = 10_000
DETECTION_BYTES = 1024 * 1024
# T006: 48,000,077 expanded bytes / 500,000 strings measured at 92,254,208
# peak working-set bytes. Bound the expanded SST, not its compressed ZIP size.
MAX_SHARED_STRINGS_BYTES = 48 * 1024 * 1024
MAX_METADATA_BYTES = 16 * 1024 * 1024
CSV_BLOCK_BYTES = 65536
# One physical CSV line: "\r" alone ends a line only once the next character
# is known not to be "\n"; other Unicode line breaks stay inside the cell.
_PHYSICAL_LINE = re.compile(r"[^\r\n]*(?:\r\n|\n|\r(?=[^\n]))")
_LINE_LIMIT = (MAX_CELL_CHARS + 3) * MAX_COLUMNS


class StreamError(InputError):
    def __init__(self, code: str, path: Path, row: int, reason: str):
        self.file_name = path.name
        self.row_number = row
        super().__init__(code, path.name, f"Row {row}: {reason}")


def _path(path) -> Path:
    path = Path(path)
    try:
        # Reject links/reparse points without following them, including parents.
        absolute = path.absolute()
        for part in (absolute, *absolute.parents):
            meta = part.lstat()
            if stat.S_ISLNK(meta.st_mode) or getattr(meta, "st_file_attributes", 0) & 0x400:
                raise StreamError("LD_SOURCE_OUTSIDE", path, 0, "Reparse points are not supported")
        meta = absolute.stat()
        if not stat.S_ISREG(meta.st_mode):
            raise StreamError("LD_SOURCE_UNREADABLE", path, 0, "Source is not a regular file")
        if path.suffix.lower() not in {".csv", ".xlsx"}:
            raise StreamError("LD_SOURCE_UNSUPPORTED", path, 0, "Only CSV and XLSX are supported")
        if meta.st_size > MAX_BYTES_PER_FILE:
            raise StreamError("LD_SOURCE_LIMIT", path, 0, "File exceeds 512 MiB")
        return absolute
    except OSError as exc:
        raise StreamError("LD_SOURCE_UNREADABLE", path, 0, "Cannot read source") from exc


class _Counter(io.RawIOBase):
    def __init__(self, source, owner):
        self.source, self.owner = source, owner

    def readable(self):
        return True

    def seekable(self):
        return self.source.seekable()

    def seek(self, *args):
        return self.source.seek(*args)

    def tell(self):
        return self.source.tell()

    def read(self, size=-1):
        data = self.source.read(size)
        self.owner.bytes_read += len(data)
        return data

    def readinto(self, buffer):
        count = self.source.readinto(buffer)
        self.owner.bytes_read += count or 0
        return count


def _xml(archive, member, path):
    if archive.getinfo(member).file_size > MAX_METADATA_BYTES:
        raise StreamError("LD_SOURCE_LIMIT", path, 0, "Workbook metadata exceeds 16 MiB")
    return ET.fromstring(archive.read(member))


def _sheets(archive, path):
    members = archive.infolist()
    names = {item.filename for item in members}
    if len(names) != len(members) or len(names) > 10000 or any(i.flag_bits & 1 for i in members):
        raise StreamError("LD_SOURCE_UNREADABLE", path, 0, "Invalid or encrypted ZIP package")
    workbook = _xml(archive, "xl/workbook.xml", path)
    relations = _xml(archive, "xl/_rels/workbook.xml.rels", path)
    targets = {item.get("Id"): item for item in relations.findall(f"{{{PKG_REL}}}Relationship")}
    sheets = {}
    for node in workbook.findall(f"{{{MAIN}}}sheets/{{{MAIN}}}sheet"):
        relation = targets.get(node.get(f"{{{REL}}}id"))
        if relation is None or relation.get("TargetMode") == "External":
            raise StreamError("LD_SOURCE_UNREADABLE", path, 0, "Invalid worksheet relationship")
        if relation.get("Type") != REL + "/worksheet":
            continue
        name = node.get("name")
        if not name or name in sheets:
            raise StreamError("LD_SOURCE_UNREADABLE", path, 0, "Invalid worksheet name")
        sheets[name] = _safe_member("xl/workbook.xml", relation.get("Target", ""), names, label="worksheet")
    props = workbook.find(f"{{{MAIN}}}workbookPr")
    date_1904 = props is not None and props.get("date1904", "0").lower() in {"1", "true"}
    return sheets, date_1904, names


class _RowTarget:
    """Check SAX data callbacks before TreeBuilder retains their contents."""

    def __init__(self, path):
        self.path = path
        self.depth = self.row_number = self.quiet_bytes = 0
        self.in_data = self.seen_data = False
        self.builder = None
        self.cell_depth = self.cells = self.cell_chars = self.cell_nodes = 0
        self.rows = deque()

    def limit(self, reason):
        raise StreamError("LD_SOURCE_LIMIT", self.path, self.row_number, reason)

    def start(self, tag, attrs):
        self.quiet_bytes = 0
        self.depth += 1
        if self.depth > 64:
            self.limit("XML nesting exceeds parser bound")
        if sum(len(k) + len(v) for k, v in attrs.items()) > 65536:
            self.limit("XML attributes exceed parser bound")
        if self.depth == 2 and tag == f"{{{MAIN}}}sheetData" and not self.seen_data:
            self.in_data = self.seen_data = True
        if self.depth == 3 and self.in_data and tag == f"{{{MAIN}}}row":
            self.row_number = int(attrs.get("r", str(self.row_number + 1)))
            self.builder = ET.TreeBuilder()
            self.cells = 0
        if self.builder is not None:
            if self.depth == 4 and tag == f"{{{MAIN}}}c":
                self.cells += 1
                if self.cells > MAX_COLUMNS:
                    self.limit("More than 512 cells in a row")
                ref = attrs.get("r")
                if ref and _column_index(ref) >= MAX_COLUMNS:
                    self.limit("More than 512 columns")
                self.cell_depth = self.depth
                self.cell_chars = self.cell_nodes = 0
            if self.cell_depth:
                self.cell_nodes += 1
                if self.cell_nodes > 4 * MAX_CELL_CHARS:
                    self.limit("Cell markup exceeds parser bound")
            # Only retain direct cells and their content, not arbitrary row extensions.
            if self.depth == 3 or self.cell_depth:
                self.builder.start(tag, attrs)

    def data(self, text):
        self.quiet_bytes = 0
        if self.builder is not None and self.cell_depth:
            self.cell_chars += len(text)
            if self.cell_chars > MAX_CELL_CHARS:
                self.limit("Cell text exceeds 10000 characters during parsing")
            self.builder.data(text)

    def end(self, tag):
        self.quiet_bytes = 0
        if self.builder is not None and (self.depth == 3 or self.cell_depth):
            self.builder.end(tag)
            if self.depth == self.cell_depth:
                self.cell_depth = 0
            if self.depth == 3:
                self.rows.append(self.builder.close())
                self.builder = None
        if self.depth == 2 and tag == f"{{{MAIN}}}sheetData":
            self.in_data = False
        self.depth -= 1

    def doctype(self, *args):
        self.limit("DTD declarations are not supported")

    def comment(self, text):
        self.quiet_bytes = 0

    def pi(self, *args):
        self.quiet_bytes = 0

    def close(self):
        return None


def _rows_xml(archive, member, path=None):
    """Bounded feed and callbacks prevent retaining oversized cell text."""
    target = _RowTarget(Path(path) if path is not None else Path(member))
    parser = ET.XMLParser(target=target)
    with archive.open(member) as source:
        while chunk := source.read(4096):
            target.quiet_bytes += len(chunk)
            # Bound unfinished XML tokens (e.g. huge attributes/comments), for
            # which the parser cannot invoke a target callback yet.
            if target.quiet_bytes > 65536:
                target.limit("XML token exceeds parser bound")
            parser.feed(chunk)
            while target.rows:
                yield target.rows.popleft()
        parser.close()
        while target.rows:
            yield target.rows.popleft()


class WorkbookCache:
    """Parsed metadata of the last workbook read, for its next sheet in one pass.

    One slot only (never several workbooks), owned by one pass and cleared by
    it on every exit.  The key is the opened file's identity and stamp
    (absolute path, size, mtime, device, inode), so a changed or different
    file never hits.  Holds the sheet map, date system, member names, shared
    strings, styles and the bytes the metadata read consumed.
    """

    __slots__ = ("key", "meta", "path")

    def __init__(self) -> None:
        self.key = self.meta = self.path = None

    def get(self, key):
        return self.meta if key is not None and key == self.key else None

    def put(self, key, meta) -> None:
        self.key, self.meta, self.path = key, meta, key[0]

    def keep_only(self, path) -> None:
        """Drop the slot unless it belongs to `path` (called before each file)."""
        if self.path is not None and self.path != str(Path(path).absolute()):
            self.clear()

    def clear(self) -> None:
        self.key = self.meta = self.path = None


def detect_reading(path) -> dict:
    path = _path(path)
    try:
        if path.suffix.lower() == ".csv":
            with path.open("rb") as source:
                sample = source.read(DETECTION_BYTES)
                eof = path.stat().st_size <= len(sample)
            encoding = _select_encoding(sample, None, path)
            text = codecs.getincrementaldecoder(encoding)(errors="strict").decode(sample, final=eof)
            # Ignore the truncated last physical line at the detection boundary.
            if not eof:
                text = text[:max(text.rfind("\n"), text.rfind("\r")) + 1]
            shapes = {d: shape for d in DELIMITER_CANDIDATES
                      if (shape := _delimiter_shape(text, d, 1)) is not None and shape[0] > 1}
            candidates = [d for d, (_, consistent) in shapes.items() if consistent] or list(shapes)
            return {"encoding": encoding, "delimiter": candidates[0] if len(candidates) == 1 else None,
                    "headerRow": 1, "candidates": candidates}
        with ZipFile(path) as archive:
            sheets, _, _ = _sheets(archive, path)
            populated = []
            for name, member in sheets.items():
                rows = _rows_xml(archive, member, path)
                try:
                    if any(row.find(f"{{{MAIN}}}c") is not None for row in rows):
                        populated.append(name)
                finally:
                    rows.close()
            return {"sheets": populated, "sheet": populated[0] if len(populated) == 1 else None, "headerRow": 1}
    except StreamError:
        raise
    except UnicodeError as exc:
        raise StreamError("LD_DECODE_FAILED", path, 1, "Cannot decode CSV prefix") from exc
    except (OSError, ValueError, KeyError, RuntimeError, BadZipFile, ET.ParseError, InputError) as exc:
        raise StreamError("LD_SOURCE_UNREADABLE", path, 0, "Invalid source structure") from exc


class RowStream:
    def __init__(self, path, reading, workbook: WorkbookCache | None = None):
        self.path = _path(path)
        self.reading = dict(reading)
        self.bytes_read = self.row_number = 0
        self.shared_strings_bytes = 0
        self._workbook = workbook
        self._identity = None
        self._iterator = self._run()

    def __iter__(self):
        return self

    def __next__(self):
        return next(self._iterator)

    def close(self):
        self._iterator.close()

    def _run(self):
        try:
            with self.path.open("rb") as raw:
                if self._workbook is not None:
                    meta = os.fstat(raw.fileno())
                    self._identity = (str(self.path), meta.st_size, meta.st_mtime_ns,
                                      meta.st_dev, meta.st_ino)
                counted = _Counter(raw, self)
                if self.path.suffix.lower() == ".csv":
                    yield from self._csv(counted)
                else:
                    yield from self._xlsx(counted)
        except StreamError:
            raise
        except UnicodeError as exc:
            raise StreamError("LD_DECODE_FAILED", self.path, self.row_number + 1, "CSV decoding failed") from exc
        except (OSError, ValueError, KeyError, RuntimeError, BadZipFile, ET.ParseError, InputError, csv.Error) as exc:
            raise StreamError("LD_SOURCE_UNREADABLE", self.path, self.row_number, "Invalid source structure") from exc

    def _validate(self, row):
        if len(row) > MAX_COLUMNS or any(isinstance(v, str) and len(v) > MAX_CELL_CHARS for v in row):
            raise StreamError("LD_SOURCE_LIMIT", self.path, self.row_number, "Column or cell size limit exceeded")

    def _validate_text(self, row):
        # CSV cells are always str: the same check as _validate, without the type test.
        if len(row) > MAX_COLUMNS or (row and max(map(len, row)) > MAX_CELL_CHARS):
            raise StreamError("LD_SOURCE_LIMIT", self.path, self.row_number, "Column or cell size limit exceeded")

    def _csv(self, source):
        options = self.reading
        delimiter = options.get("delimiter")
        header_row = options.get("headerRow", 1)
        if delimiter not in DELIMITER_CANDIDATES or type(header_row) is not int or header_row < 1:
            raise StreamError("LD_SOURCE_UNREADABLE", self.path, 0, "CSV reading choice required")
        encoding = _select_encoding(b"", options.get("encoding", "utf-8"), self.path)
        width = None
        # Incremental decoder over blocks keeps the exact logical record of the
        # first error: a block that fails to decode is replayed byte by byte.
        decoder = codecs.getincrementaldecoder(encoding)(errors="strict")

        def lines():
            pending = ""
            while True:
                block = source.read(CSV_BLOCK_BYTES)
                if not block:
                    pending += decoder.decode(b"", final=True)
                    if pending:
                        yield pending
                    return
                state = decoder.getstate()
                try:
                    text = decoder.decode(block, final=False)
                except UnicodeDecodeError:
                    decoder.setstate(state)
                    pending = yield from self._bytewise(decoder, block, pending)
                    continue
                if not text:
                    continue
                if "\n" not in text and "\r" not in text and not pending.endswith("\r"):
                    # Nothing ends here: extend the open line without rescanning it.
                    pending += text
                else:
                    text = pending + text if pending else text
                    position = 0
                    while (match := _PHYSICAL_LINE.match(text, position)) is not None:
                        line = match.group()
                        # A "\n" closes the line before the length check runs.
                        if len(line) - (line[-1] == "\n") > _LINE_LIMIT:
                            self._line_limit()
                        yield line
                        position = match.end()
                    pending = text[position:]
                if len(pending) > _LINE_LIMIT:
                    self._line_limit()

        feed = lines()
        try:
            for number, row in enumerate(csv.reader(feed, delimiter=delimiter, strict=True), 1):
                self.row_number = number
                self._validate_text(row)
                if number < header_row:
                    continue
                if number > header_row + MAX_ROWS:
                    raise StreamError("LD_SOURCE_LIMIT", self.path, number, "More than 5000000 data rows")
                if width is None:
                    width = len(row)
                elif len(row) != width:
                    raise StreamError("LD_SOURCE_UNREADABLE", self.path, number, "CSV row width differs from header")
                yield row
        finally:
            feed.close()

    def _line_limit(self):
        raise StreamError("LD_SOURCE_LIMIT", self.path, self.row_number + 1, "Physical line limit exceeded")

    def _bytewise(self, decoder, block, pending):
        """Byte-at-a-time splitting of one block, the reference behaviour."""
        for byte in block:
            character = decoder.decode(bytes((byte,)), final=False)
            if character and pending.endswith("\r") and character != "\n":
                yield pending
                pending = ""
            pending += character
            if pending.endswith("\n"):
                yield pending
                pending = ""
            if len(pending) > _LINE_LIMIT:
                self._line_limit()
        return pending

    def _xlsx(self, source):
        with ZipFile(source) as archive:
            opened = self.bytes_read
            cached = self._workbook.get(self._identity) if self._workbook is not None else None
            if cached is not None and cached[2] != {item.filename for item in archive.infolist()}:
                cached = None
            if cached is not None:
                sheets, date_1904, names, strings, styles, self.shared_strings_bytes, metadata_bytes = cached
                sheet = self.reading.get("sheet")
                if sheet not in sheets:
                    raise StreamError("LD_SOURCE_UNREADABLE", self.path, 0, "Worksheet choice required")
                # Keep bytes_read (progress) as if the metadata had been read again.
                self.bytes_read += metadata_bytes
            else:
                sheets, date_1904, names, strings, styles = self._xlsx_metadata(archive)
                if self._workbook is not None:
                    self._workbook.put(self._identity, (sheets, date_1904, names, strings, styles,
                                                        self.shared_strings_bytes,
                                                        self.bytes_read - opened))
            yield from self._xlsx_rows(archive, sheets[self.reading.get("sheet")], strings,
                                       styles, date_1904)

    def _xlsx_metadata(self, archive):
        sheets, date_1904, names = _sheets(archive, self.path)
        sheet = self.reading.get("sheet")
        if sheet not in sheets:
            raise StreamError("LD_SOURCE_UNREADABLE", self.path, 0, "Worksheet choice required")
        strings = []
        if "xl/sharedStrings.xml" in names:
            self.shared_strings_bytes = archive.getinfo("xl/sharedStrings.xml").file_size
            if self.shared_strings_bytes > MAX_SHARED_STRINGS_BYTES:
                raise StreamError("LD_SOURCE_LIMIT", self.path, 0, "Shared strings exceed memory bound")
            with archive.open("xl/sharedStrings.xml") as shared:
                root = None
                for event, node in ET.iterparse(shared, events=("start", "end")):
                    if root is None:
                        root = node
                    if event == "end" and node.tag == f"{{{MAIN}}}si":
                        value = _text(node)
                        if len(value) > MAX_CELL_CHARS:
                            raise StreamError("LD_SOURCE_LIMIT", self.path, 0, "Shared string exceeds cell size limit")
                        strings.append(value)
                        root.remove(node)
                        node.clear()
        if "xl/styles.xml" in names:
            _xml(archive, "xl/styles.xml", self.path)
        styles = _read_styles(archive, names)
        return sheets, date_1904, names, strings, styles

    def _xlsx_rows(self, archive, member, strings, styles, date_1904):
        previous = count = 0
        width = None
        for node in _rows_xml(archive, member, self.path):
            number = int(node.get("r", str(previous + 1)))
            if number <= previous:
                raise StreamError("LD_SOURCE_UNREADABLE", self.path, number, "Worksheet rows are not ordered")
            previous = self.row_number = number
            count += 1
            if count > MAX_ROWS + 1:
                raise StreamError("LD_SOURCE_LIMIT", self.path, number, "More than 5000000 data rows")
            row, occupied = [], set()
            for cell in node.findall(f"{{{MAIN}}}c"):
                ref = cell.get("r")
                if ref and not re.fullmatch(r"[A-Z]+[1-9][0-9]*", ref):
                    raise ValueError("invalid cell reference")
                index = _column_index(ref) if ref else len(row)
                if index >= MAX_COLUMNS:
                    raise StreamError("LD_SOURCE_LIMIT", self.path, number, "More than 512 columns")
                if index in occupied:
                    raise ValueError("duplicate cell reference")
                occupied.add(index)
                value = _cell_value(cell, strings, styles, date_1904)
                if value.missing_formula_cache:
                    raise StreamError("LD_SOURCE_UNREADABLE", self.path, number, "Formula has no cached value")
                row.extend([None] * max(0, index + 1 - len(row)))
                row[index] = value.value
            self._validate(row)
            if width is None:
                width = len(row)
            if len(row) > width:
                raise StreamError("LD_SOURCE_UNREADABLE", self.path, number, "Worksheet data exceeds header width")
            row.extend([None] * (width - len(row)))
            yield row


def iter_rows(path, reading, workbook: WorkbookCache | None = None) -> RowStream:
    return RowStream(path, reading, workbook)
