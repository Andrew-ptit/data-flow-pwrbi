"""Single-use authority for the current workbook quality repair."""

from copy import deepcopy
import secrets
from time import monotonic

from pbip_assistant.errors import InputError
from .assistant_ingest import canonical_hash


class QualityRepairAttempt:
    """Owned by the Assistant session lock. The browser performs native I/O."""

    def __init__(self, revision, before, plan, result):
        self.id = secrets.token_urlsafe(24)
        self.revision = revision
        self.before = canonical_hash(before)
        self.plan = deepcopy(plan)
        self.result = deepcopy(result)
        self.proposal_hash = canonical_hash({"attempt": self.id, "before": self.before, "plan": plan})
        self.expected = deepcopy(before)
        if plan["action"] == "delete":
            removed = set(plan["deleteRows"])
            for field in ("values", "numberFormats", "formulas", "valueTypes", "formulaCells"):
                if field in self.expected:
                    self.expected[field] = [row for index, row in enumerate(self.expected[field])
                                            if index not in removed]
            if "rowCount" in self.expected:
                self.expected["rowCount"] -= len(removed)
        else:
            column = plan["columnIndex"]
            for change in plan["changes"]:
                row = change["row"]
                if plan["action"] == "normalize-variants":
                    self.expected["values"][row][column] = change["value"]
                    continue
                number = change["value"]
                self.expected["values"][row][column] = int(number) if float(number).is_integer() else number
                self.expected["numberFormats"][row][column] = change["numberFormat"]
                if "valueTypes" in self.expected:
                    self.expected["valueTypes"][row][column] = "Number"
        self.expected = canonical_hash(self.expected)
        self.expires = monotonic() + 180
        self.phase = "ready"
        self.finished = None

    def begin(self, revision, observed, proposal_hash):
        if (self.phase != "ready" or self.expires <= monotonic() or revision != self.revision
                or canonical_hash(observed) != self.before):
            raise InputError("AF_SPEC_STALE", "repair", "Dữ liệu hoặc lượt xử lý đã thay đổi. Hãy đo lại.")
        if self.plan["action"] == "delete" and proposal_hash != self.proposal_hash:
            raise InputError("AF_APPROVAL_MISSING", "repair", "Cần duyệt đúng danh sách dòng sẽ xóa.")
        self.phase = "writing"
        return {"permitted": True}

    def complete(self, observed, *, recover=False):
        if self.finished is not None:
            return deepcopy(self.finished)
        if self.phase != "writing":
            return {"status": "failed", "refreshRequired": True}
        digest = canonical_hash(observed) if observed is not None else None
        if not recover and digest != self.expected and self.plan["action"] == "normalize":
            digest = self._date_readback_digest(observed, digest)
        if digest == self.expected and not recover:
            self.finished = {"status": "verified", **self.result, "refreshRequired": True}
        elif recover and digest is not None:
            changed = digest != self.before
            self.finished = {"status": "failed", "refreshRequired": True, "observedChanged": changed,
                             "message": ("Sheet đã thay đổi nhưng chưa xác minh được toàn bộ lượt ghi."
                                         if changed else "Lần kiểm tra lại chưa thấy vùng đích thay đổi.")}
        else:
            return {"status": "write_unknown"}
        self.phase = "finished"
        return deepcopy(self.finished)

    def _date_readback_digest(self, observed, digest):
        if not isinstance(observed, dict) or not isinstance(observed.get("values"), list):
            return digest
        comparison = deepcopy(observed)
        column = self.plan["columnIndex"]
        for change in self.plan["changes"]:
            row, value = change["row"], change["value"]
            if row >= len(comparison["values"]) or not isinstance(comparison["values"][row], list):
                return digest
            cells = comparison["values"][row]
            if column >= len(cells):
                return digest
            actual = cells[column]
            if type(actual) in (int, float) and actual == float(format(value, ".15g")):
                cells[column] = int(value) if float(value).is_integer() else value
        return canonical_hash(comparison)
