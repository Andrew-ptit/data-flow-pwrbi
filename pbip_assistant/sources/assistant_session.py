"""Locked, local Assistant v2 WL1/WL2 state; approval authority is added in wave E.

This store does not yet hold approval capabilities. Root paths and raw rows stay
private; every public method holds the reentrant lock and returns owned copies.
"""

from __future__ import annotations

from copy import deepcopy
from functools import wraps
import base64
import hashlib
import json
from pathlib import Path
import random
import stat
from threading import RLock
from time import perf_counter
import secrets

from pbip_assistant.errors import InputError
from . import assistant_ingest as ingest_engine
from .assistant_ingest import canonical_hash, MODE_COMPUTE, MODE_DISCOVER
from .assistant_profile import build_snapshot, snapshot_hash
from .assistant_understand import build_understand, _bind_raw, _HASH_BASIS, understand_hash
from .assistant_keys import has_finance_schema, key_report
from .assistant_roles import assumption_ledger, warning_classification
from .assistant_model_view import build_model_view, grain_kind
from .assistant_data_profile import build_data_profile, data_profile_hash
from .assistant_quality_repair_session import AssistantQualityRepairSession
from .assistant_data_model import build_data_model, check_grain, data_model_hash, measure_pair
from .assistant_date_binding import date_conversion_violations
from .assistant_decision_cards import build_cards
from .assistant_decision_ledger import missing_decisions, scope_decisions
from .assistant_decision_check import decision_check, freeze_blocker
from .assistant_decision_binding import kept_column_violations
from .assistant_problem_scope import (apply_answer, build_problem_scope, confirmed_joins,
                                      required_fixes, scope_payload)
from .assistant_join_usage import plan_join_usage, plan_join_usage_scoped
from .assistant_fix_usage import plan_fix_usage
from .assistant_plan_usage import build_plan_usage
from .assistant_powerbi_handoff import build_powerbi_handoff
from pbip_assistant.powerquery.typed_local import execute_plan
from .assistant_reconcile_v2 import (ENGINE, build_preview, reconcile_v2, build_ab_delta,
                                     bind_ab_identity, ab_identity_passed)
from .assistant_freeze import (build_frozen_spec, validate_frozen_spec, assert_freezable,
                               timestamp, workbook_identity, result_marker)
from .assistant_approval import issue_approval_v2, validate_approval_v2, consume_approval, approval_state
from .assistant_apply import verify_values_only, _package, _metadata, MAX_PACKAGE_BYTES
from .assistant_record_v2 import (build_v2_record, compute_v2_delta, record_node,
                                  detect_stale_v2, record_hash_v2)


_STAGES = ("new", "ingested", "understood", "planning", "branched", "frozen", "approved", "handoff", "partial", "applied", "recorded")
_MODES = (MODE_DISCOVER, MODE_COMPUTE)
_CACHE_MAX_BYTES = 64 * 1024 * 1024
# The non-changing option of every card, used when the user picks "other" (BD-T05).
_CARD_NEUTRAL = {"card_missing_link": "keep_blank", "card_negative": "include",
                 "card_zero": "keep", "card_formula": "reject",
                 "card_blank_number": "ignore"}
_PREVIEW_MAX_BYTES = 1024 * 1024
# The single place that recognises bounded WL2 limit errors (task 403 item 5).
_WL2_LIMIT_MARKERS = ("exceeds the bounded",)


def _capture_apply_error_authority(*, may_prove_preconsume):
    """Bind rejection evidence before reset/another request can change the store.

    This flag describes the rejected attempt only; it does not grant a retry or
    replace any of the existing approval checks.
    """
    def decorate(operation):
        @wraps(operation)
        def guarded(self, *args, **kwargs):
            with self._lock:
                try:
                    return operation(self, *args, **kwargs)
                except (InputError, ValueError) as exc:
                    consumed = (self._write_attempted
                                or (self._approval is not None and self._approval.get("consumed") is True))
                    if consumed or may_prove_preconsume:
                        exc.assistant_approval_consumed = consumed
                    # A receipt refers to an earlier handoff. An empty/reset
                    # store cannot establish that earlier attempt's outcome.
                    raise
        return guarded
    return decorate


def _table_content_hash(raw: dict) -> str:
    return canonical_hash({key: raw[key] for key in ("header", "rows", "mode", "totalRows", "sampleOrdinals")})


def _profile_signature(snapshot: dict) -> tuple:
    """`[(name, header, total row count)]` sorted by name (contract §6)."""
    return tuple(sorted(
        (table["name"], tuple(column["name"] for column in table["columns"]),
         table.get("totalRows", table["rowCount"]))
        for table in snapshot["tables"]))


def _questions(snapshot: dict, understand: dict, grain_proposals: dict | None = None) -> list[dict]:
    """Produce deterministic review questions from measured, non-AI evidence.

    `grain_proposals` maps tableId → (grainKind, grainEvidence) per spec 004 §6;
    when provided, snapshot tables get a `grain` confirmation question (contract §5).
    """
    result = []

    def add(topic, question, evidence, options=None):
        content = {"topic": topic, "question": question,
                   "whyItMatters": "Lựa chọn này ảnh hưởng cách hiểu và kế hoạch xử lý dữ liệu.",
                   "kind": "single_choice" if options else "text",
                   "options": options or [], "evidence": deepcopy(evidence), "source": "data"}
        result.append({"id": "q_" + canonical_hash(content)[7:19], **content})

    for warning in understand["warnings"]:
        add("warning", "Cần xác nhận cảnh báo: " + str(warning.get("message", warning.get("detail", warning.get("code", "")))),
            [{"kind": "warning", "value": deepcopy(warning)}])
    for link in understand["relationships"]:
        if link.get("status") == "needs_confirm" or link.get("fanOutRisk") == "high":
            add("relationship", "Xác nhận nối " + link["fromTable"] + " với " + link["toTable"] + " theo khóa đã đề xuất?"
                + (" Nguy cơ nhân dòng cao." if link.get("fanOutRisk") == "high" else ""),
                [{"kind": "relationship", "ref": link["id"], "value": deepcopy(link)}],
                ["Xác nhận", "Không nối", "Cần làm rõ"])
    for role in understand["roles"]:
        if role.get("confidence", 0) < 0.75:
            add("role", "Vai trò đề xuất của bảng/cột này đã đúng chưa?",
                [{"kind": "role", "value": deepcopy(role)}], ["Đúng", "Cần sửa"])
    if not understand["roles"]:
        add("role", "Chưa đủ bằng chứng cấu trúc; các bảng này đóng vai trò gì trong báo cáo?",
            [{"kind": "stats", "value": {"tableCount": len(snapshot["tables"]),
               "rowCount": sum(t["rowCount"] for t in snapshot["tables"])}}])
    for table in snapshot["tables"]:
        for column in table["columns"]:
            if column["nullRate"] > 0.2:
                add("nulls", "Cột " + table["name"] + "." + column["name"] + " có nhiều ô trống; xử lý thế nào?",
                    [{"kind": "stats", "ref": table["id"], "value": "nullRate=" + str(column["nullRate"])}],
                    ["Giữ trống", "Bỏ dòng", "Coi là 0", "Cần làm rõ"])
    for assumption in understand["assumptions"]:
        add("assumption", "Xác nhận giả định: " + assumption["statement"],
            [{"kind": "assumption", "value": deepcopy(assumption)}], ["Đúng", "Không đúng", "Chưa rõ"])
    if grain_proposals:
        roles_by_table = {role["tableId"]: role for role in understand["roles"]}
        for table in snapshot["tables"]:
            kind, evidence = grain_proposals.get(table["id"], ("unknown", None))
            if kind != "snapshot":
                continue
            role = roles_by_table.get(table["id"])
            structural = role["structural"] if role else "unclassified"
            if structural in ("dim", "lookup"):
                continue
            add("grain", f"Bảng {table['name']} là ảnh chụp theo ngày (không cộng dồn số liệu qua các ngày)?",
                [{"kind": "grain", "ref": table["id"], "value": evidence}],
                ["Đúng, là ảnh chụp", "Không, là sự kiện", "Chưa rõ"])
    return sorted(result, key=lambda item: item["id"])


class AssistantSessionStore(AssistantQualityRepairSession):
    def __init__(self) -> None:
        self._lock = RLock()
        self.reset()

    def reset(self) -> dict:
        with self._lock:
            if hasattr(self, "_session"):
                ingest_engine.close(self._session)
            self._session = {}
            self._root = None
            self._workbook_only = False
            self._ingested = None
            self._raw_tables = []
            self._snapshot = None
            self._understand = None
            self._model_view = None
            self._data_profile = None
            self._data_model = None
            self._user_grains = {}
            self._problem_scope = None
            self._join_answers = {}
            self._planned_scopes = {}
            self._decisions = {}
            self._cards_cache = None
            self._assumption_reviews = {}
            self._pending_measurements = None
            self._value_access = "none"
            self._quality_advice = None
            self._repair_attempt = None
            self._repair_generation = secrets.token_urlsafe(18)
            self._questions = []
            self._planning = None
            self._branch_results = {}
            self._execution_cache = {}
            self._cache_bytes = 0
            self._delta = None
            self._stage = "new"
            self._mode = None
            self._ingest_requests = []
            self._clear_write_state()
            return self.state()

    def _clear_write_state(self):
        self._frozen_spec = None
        self._chosen_branch = None
        self._approval = None
        self._handoff = None
        self._apply_receipt = None
        self._write_attempted = False
        self._record = None
        self._record_node = None

    def close(self) -> None:
        with self._lock:
            self.reset()
            ingest_engine.close(self._session)

    def bind_workbook(self) -> dict:
        """Start local workbook-only analysis without granting filesystem access."""
        with self._lock:
            self.reset()
            self._workbook_only = True
            return self.state()

    def _bind_fresh(self, fresh):
        if self._workbook_only:
            fresh.bind_workbook()
        else:
            fresh.bind_root(str(self._root))

    def bind_root(self, root) -> dict:
        with self._lock:
            try:
                if not isinstance(root, str) or not root or not Path(root).is_absolute():
                    raise ValueError("Absolute root required")
                requested = Path(root)
                if ".." in requested.parts:
                    raise ValueError("Traversal is unsupported")
                for component in (requested, *requested.parents):
                    attributes = component.lstat()
                    if component.is_symlink() or getattr(attributes, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT:
                        raise ValueError("Reparse roots are unsupported")
                resolved = requested.resolve(strict=True)
                if not resolved.is_dir():
                    raise ValueError("Root must be a directory")
            except (OSError, ValueError, TypeError):
                raise InputError("ASSISTANT_ROOT_INVALID", "root", "Chọn thư mục tuyệt đối đang tồn tại, không qua reparse point.") from None
            self.reset()
            self._root = resolved
            self._session["root"] = resolved
            return {**self.state(), "limits": {"maxFileBytes": ingest_engine.MAX_BYTES_PER_FILE,
                    "maxSessionBytes": ingest_engine.MAX_BYTES_PER_SESSION, "sampleRows": 20,
                    "maxRows": 100_000, "maxColumns": 256}}

    def ingest(self, requests, expected_planning_hash=None) -> dict:
        with self._lock:
            if self._root is None and not self._workbook_only:
                raise InputError("AF_STAGE_INVALID", "stage", "Chọn thư mục phiên trước khi nạp nguồn.")
            if not isinstance(requests, list) or not requests or any(not isinstance(r, dict) for r in requests):
                raise InputError("INVALID_REQUEST", "requests", "Cần danh sách nguồn được chọn.")
            if self._workbook_only and any(request.get("kind") != "workbook" for request in requests):
                raise InputError("ASSISTANT_WORKBOOK_REQUIRED", "requests", "Phiên này chỉ đọc dữ liệu trong workbook đang mở.")
            modes = [request.get("mode") for request in requests]
            if any(mode not in _MODES for mode in modes) or len(set(modes)) != 1:
                raise InputError("INVALID_REQUEST", "mode", "Mọi nguồn phải cùng chế độ discover hoặc compute.")
            mode = modes[0]
            prior_planning = None
            prior_scopes = None
            prior_answers = None
            if expected_planning_hash is not None:
                if not isinstance(expected_planning_hash, str):
                    raise InputError("INVALID_REQUEST", "expectedPlanningHash", "Expected planning binding must be text")
                if (mode != MODE_COMPUTE or self._stage not in ("planning", "branched") or self._planning is None
                        or expected_planning_hash != self._planning["planningHash"]):
                    raise InputError("AF_SPEC_STALE", "expectedPlanningHash", "Kế hoạch đã đổi; hãy tạo lại trước khi đọc toàn bộ.")
                prior_planning = deepcopy(self._planning)
                # A plan that survives the full-data read keeps its planned
                # scopes and their measured answers for the session handoff;
                # a plain reload drops them.
                prior_scopes = deepcopy(self._planned_scopes)
                prior_answers = deepcopy(self._join_answers)
            result = self._collect_ingest_parts(requests, mode)
            self._session["_assistant_ingest"] = ingest_engine.copy_ingest(result)
            self._ingested = result
            self._raw_tables = [ingest_engine.copy_table(table) for table in result["tables"]]
            self._snapshot = self._understand = self._model_view = None
            self._data_profile = None
            self._data_model = None
            self._user_grains = {}
            self._problem_scope = None
            self._join_answers = {}
            self._planned_scopes = {}
            self._decisions = {}
            self._cards_cache = None
            self._assumption_reviews = {}
            # A new source or workbook never inherits value access (contract b §1).
            self._value_access = "none"
            self._quality_advice = None
            self._repair_attempt = None
            self._repair_generation = secrets.token_urlsafe(18)
            if mode == MODE_COMPUTE:
                # DQ06: only a sample reload may reuse measurements taken
                # before a bounded key search; a new full load drops them.
                self._pending_measurements = None
            self._questions = []
            self._planning = None
            self._branch_results = {}
            self._execution_cache = {}
            self._cache_bytes = 0
            self._delta = None
            self._mode = mode
            self._ingest_requests = deepcopy(requests)
            self._clear_write_state()
            blocked = bool(result["errors"] or result["requiresRename"] or not result["tables"]
                           or any(item.get("needsClarification") for item in result["csvOptions"]))
            self._stage = "new" if blocked else "ingested"
            if not blocked:
                self._snapshot = build_snapshot(result)
                self._snapshot["snapshot"]["mode"] = mode
                by_name = {raw["name"]: raw for raw in self._raw_tables}
                for table in self._snapshot["tables"]:
                    raw = by_name[table["name"]]
                    table.update({key: deepcopy(raw[key]) for key in ("mode", "sampleOrdinals", "totalRows")})
                    table["contentHash"] = _table_content_hash(raw)
                self._snapshot["snapshotHash"] = snapshot_hash(self._snapshot)
                if prior_planning is not None:
                    # A discover plan survives the explicit full-data read only
                    # when its complete source schema still matches. Actual
                    # numbers remain absent until wave D executes the plans.
                    from pbip_assistant.adapters.codex.assistant_plan import assistant_source_catalog, validate_branch_response, planning_hash
                    sources = assistant_source_catalog(self._snapshot)
                    old_sources = prior_planning["branches"][0]["plan"]["sources"]
                    signature = lambda catalog: [(source["sourceId"], [(column["name"], column["inferredType"]) for column in source["columns"]]) for source in catalog]
                    if signature(sources) == signature(old_sources):
                        response = {key: deepcopy(prior_planning[key]) for key in ("summary", "questions", "assumptions")}
                        response["branches"] = [{**{key: deepcopy(branch[key]) for key in ("id", "label", "rationale", "controlTotal", "maxFanOut")},
                                                  "plan": deepcopy(branch["draft"])} for branch in prior_planning["branches"]]
                        self.understand()
                        if not self._date_binding_violations(prior_planning):
                            self._planning = validate_branch_response(response, sources)
                            self._planning["requestHash"] = prior_planning["requestHash"]
                            self._planning["draftInputs"] = deepcopy(prior_planning["draftInputs"])
                            self._planning["planningHash"] = planning_hash(self._planning)
                            self._planned_scopes = prior_scopes
                            self._join_answers = prior_answers
                            self._stage = "planning"
            return {**self.state(), "stage": "ingest_blocked" if blocked else self._stage,
                    "snapshot": deepcopy(self._snapshot), "sources": deepcopy(result["sources"]),
                    "tables": deepcopy(self._snapshot["tables"]) if self._snapshot else [],
                    **{key: deepcopy(result[key]) for key in ("errors", "requiresRename", "csvOptions", "warnings")}}

    def _collect_ingest_parts(self, requests: list[dict], mode: str) -> dict:
        """Resolve every selected source, enforce the byte limit and merge identities."""
        result = ingest_engine._empty()
        for request_index, request in enumerate(requests):
            if request.get("kind") == "workbook":
                payload = request.get("payload")
                if request.get("sampleMarker") is not None:
                    raise InputError("AF_SAMPLE_SOURCE", "workbook",
                                     ingest_engine.SAMPLE_SOURCE_DETAIL)
                if isinstance(payload, dict):
                    payload = {**payload, "mode": mode}
                part = ingest_engine.add_workbook_selection(payload)
                if request.get("name") is not None and part["tables"]:
                    part["tables"][0]["name"] = str(request["name"])
            else:
                part = ingest_engine.resolve({"root": self._root}, [request])
                if part["csvOptions"]:
                    selected = Path(request["path"])
                    if not selected.is_absolute():
                        selected = self._root / selected
                    # resolve has already confined this selection to root;
                    # even ambiguous CSVs need a public locator for retry.
                    origin = selected.resolve(strict=True).relative_to(self._root).as_posix()
                    for option in part["csvOptions"]:
                        option.update(origin=origin, requestIndex=request_index)
                for raw in part["tables"]:
                    total = len(raw["rows"])
                    if total == 0:
                        ingest_engine._fail(part, raw["name"], "Empty selections are unsupported")
                        raw.update(mode=mode, totalRows=0, sampleOrdinals=[])
                        continue
                    header_json = json.dumps(raw["header"], ensure_ascii=False, separators=(",", ":"))
                    seed_content = "|".join((header_json, str(total), str(len(raw["header"])),
                                             canonical_hash(raw["rows"][0]), canonical_hash(raw["rows"][-1])))
                    seed = hashlib.sha256(seed_content.encode("utf-8")).hexdigest()
                    ordinals = (list(range(total)) if total <= 20 else
                                sorted([0, total - 1, *random.Random(seed).sample(range(1, total - 1), 18)]))
                    raw.update(mode=mode, totalRows=total, sampleOrdinals=ordinals)
                    if mode == MODE_DISCOVER:
                        raw["rows"] = [raw["rows"][n] for n in ordinals]
            if result["sessionBytes"] + part["sessionBytes"] > ingest_engine.MAX_BYTES_PER_SESSION:
                ingest_engine._fail(result, "sources", "Session byte limit exceeded")
                break
            for key in ("sources", "tables", "csvOptions", "errors", "warnings"):
                result[key].extend(part[key])
            result["sessionBytes"] += part["sessionBytes"]
        if result["sessionBytes"] > ingest_engine.MAX_BYTES_PER_SESSION:
            ingest_engine._fail(result, "sources", "Session byte limit exceeded")
        result["sources"].sort(key=lambda item: (item["name"], item["id"]))
        result["tables"].sort(key=lambda item: (item["name"], item["sourceId"]))
        result["requiresRename"] = ingest_engine._rename_entries(result["tables"])
        # Multiple selections of one workbook/file share source identity.
        unique_sources, source_hashes = {}, {}
        for source in result["sources"]:
            unique_sources.setdefault(source["id"], deepcopy(source))
            source_hashes.setdefault(source["id"], set()).add(source["hash"])
        for source_id, hashes in source_hashes.items():
            if len(hashes) > 1:
                unique_sources[source_id]["hash"] = canonical_hash(sorted(hashes))
        result["sources"] = list(unique_sources.values())
        return result

    def understand(self) -> dict:
        with self._lock:
            if self._stage not in ("ingested", "understood") or self._snapshot is None:
                raise InputError("AF_STAGE_INVALID", "stage", "Nạp nguồn không có blocker trước khi hiểu dữ liệu.")
            try:
                self._verify_source_binding()
                bound = _bind_raw(self._raw_tables, self._snapshot)
            except ValueError as exc:
                if any(marker in str(exc) for marker in _WL2_LIMIT_MARKERS):
                    raise InputError("AF_UNDERSTAND_LIMIT", "understand",
                                     "Dữ liệu vượt giới hạn đo cấu trúc trên toàn bộ dòng.") from None
                raise InputError("AF_UNDERSTAND_INVALID", "understand", "Nguồn không khớp snapshot hoặc cấu trúc chưa hợp lệ.") from None
            # DQ06: measure the column profile before the bounded key search so a
            # limit still keeps full-row counts for the next sample reload.
            bound_by_name = {raw["name"]: raw for raw in bound}
            signature = _profile_signature(self._snapshot)
            try:
                measured_profile = build_data_profile(
                    [{"id": table["id"], "name": table["name"],
                      "header": bound_by_name[table["name"]]["header"],
                      "rows": bound_by_name[table["name"]]["rows"],
                      "qualityNative": bound_by_name[table["name"]].get("qualityNative")}
                     for table in self._snapshot["tables"]],
                    snapshot_hash=self._snapshot["snapshotHash"],
                    scope_override="sample"
                    if self._snapshot["snapshot"].get("mode") == MODE_DISCOVER else None)
            except ValueError:
                raise InputError("AF_UNDERSTAND_INVALID", "understand", "Nguồn không khớp snapshot hoặc cấu trúc chưa hợp lệ.") from None
            try:
                measured_model = (None if measured_profile["scope"] == "sample" else
                                  build_data_model(bound, measured_profile,
                                                   snapshot_hash=self._snapshot["snapshotHash"],
                                                   user_grains=self._user_grains))
            except ValueError:
                raise InputError("AF_UNDERSTAND_INVALID", "understand", "Nguồn không khớp snapshot hoặc cấu trúc chưa hợp lệ.") from None
            # One key report serves WL2, the modelView and the grain questions.
            report = None
            try:
                report = key_report(bound)
                model = build_understand(self._raw_tables, self._snapshot, report=deepcopy(report))
            except ValueError as exc:
                if any(marker in str(exc) for marker in _WL2_LIMIT_MARKERS):
                    self._keep_pending_measurements(measured_profile, measured_model, bound, signature)
                    raise InputError("AF_UNDERSTAND_LIMIT", "understand",
                                     "Dữ liệu vượt giới hạn đo cấu trúc trên toàn bộ dòng.") from None
                if str(exc) != "No largest table has repeated foreign keys and at least two targets":
                    raise InputError("AF_UNDERSTAND_INVALID", "understand", "Nguồn không khớp snapshot hoặc cấu trúc chưa hợp lệ.") from None
                # v2 treats the absence of a fact/lookup graph as uncertainty,
                # retaining the exact WL1 binding and WL2 evidence helpers.
                try:
                    finance = has_finance_schema(bound)
                    pack = {"id": "fin-pl-v1" if finance else "generic", "version": "1.0",
                            "genericMode": not finance,
                            "notice": None if finance else "Chưa có vai trò nghiệp vụ được xác nhận."}
                    report = key_report(bound) if report is None else report
                    context = {**deepcopy(self._snapshot), "pack": pack}
                    model = {"schemaVersion": "1.0", "snapshotHash": self._snapshot["snapshotHash"],
                             "pack": pack, "roles": [], "relationships": report["relationships"],
                             "assumptions": assumption_ledger(context, report),
                             "warnings": warning_classification(context, bound),
                             "variantOf": None, "variantReason": None, "hashBasis": list(_HASH_BASIS)}
                    model["understandHash"] = understand_hash(model)
                except ValueError as exc:
                    if any(marker in str(exc) for marker in _WL2_LIMIT_MARKERS):
                        self._keep_pending_measurements(measured_profile, measured_model, bound, signature)
                        raise InputError("AF_UNDERSTAND_LIMIT", "understand",
                                         "Dữ liệu vượt giới hạn đo cấu trúc trên toàn bộ dòng.") from None
                    raise InputError("AF_UNDERSTAND_INVALID", "understand", "Nguồn không khớp snapshot hoặc cấu trúc chưa hợp lệ.") from None
            # Derived modelView and grain questions, built under the same lock;
            # nothing is stored until every piece succeeded (no half state).
            try:
                grain_proposals = {}
                for table in self._snapshot["tables"]:
                    raw = bound_by_name[table["name"]]
                    keys = [key for key in report["keys"] if key["tableId"] == table["id"]]
                    grain_proposals[table["id"]] = grain_kind(raw, keys)
                questions = _questions(self._snapshot, model, grain_proposals)
                model_view = build_model_view(self._raw_tables, self._snapshot, model, questions,
                                              report=deepcopy(report))
                data_profile, data_model = self._resolve_measurements(
                    measured_profile, measured_model, signature)
            except ValueError as exc:
                if any(marker in str(exc) for marker in _WL2_LIMIT_MARKERS):
                    self._keep_pending_measurements(measured_profile, measured_model, bound, signature)
                    raise InputError("AF_UNDERSTAND_LIMIT", "understand",
                                     "Dữ liệu vượt giới hạn đo cấu trúc trên toàn bộ dòng.") from None
                raise InputError("AF_UNDERSTAND_INVALID", "understand", "Nguồn không khớp snapshot hoặc cấu trúc chưa hợp lệ.") from None
            self._understand = model
            self._model_view = model_view
            self._data_profile = data_profile
            self._data_model = data_model
            if (self._quality_advice is not None
                    and self._quality_advice.get("profileHash") != data_profile["profileHash"]):
                # Advice is bound to one profile hash (contract b §4).
                self._quality_advice = None
            self._questions = questions
            self._prune_decisions()
            self._stage = "understood"
            return {**self.state(), "snapshot": deepcopy(self._snapshot),
                    "understand": deepcopy(model), "questions": deepcopy(self._questions)}

    def _keep_pending_measurements(self, profile: dict, data_model: dict | None,
                                   tables: list[dict], signature: tuple) -> None:
        """Hold full/head measurements across a bounded key-search limit (DQ06, UD04)."""
        if profile["scope"] in ("full", "head") and data_model is not None:
            self._pending_measurements = {
                "profile": deepcopy(profile), "data_model": deepcopy(data_model),
                "tables": [ingest_engine.copy_table(table) for table in tables], "signature": signature,
                "tableIds": tuple(sorted(table["id"] for table in self._snapshot["tables"])),
            }

    def _pending_matches(self, signature: tuple) -> bool:
        pending = self._pending_measurements
        return (pending is not None and pending["signature"] == signature
                and pending["tableIds"] == tuple(sorted(table["id"] for table in self._snapshot["tables"])))

    def _resolve_measurements(self, measured_profile: dict, measured_model: dict | None,
                              signature: tuple) -> tuple[dict, dict | None]:
        """Reuse held full/head measurements for a matching sample reload (DQ06, UD04)."""
        pending = self._pending_measurements
        if pending is None:
            return measured_profile, measured_model
        if not self._pending_matches(signature):
            self._pending_measurements = None
            return measured_profile, measured_model
        if self._snapshot["snapshot"].get("mode") != MODE_DISCOVER:
            return measured_profile, measured_model
        profile = deepcopy(pending["profile"])
        profile["snapshotHash"] = self._snapshot["snapshotHash"]
        profile["profileHash"] = data_profile_hash(profile)
        data_model = deepcopy(pending["data_model"])
        data_model["snapshotHash"] = self._snapshot["snapshotHash"]
        data_model["dataModelHash"] = data_model_hash(data_model)
        pending["profile"], pending["data_model"] = deepcopy(profile), deepcopy(data_model)
        return profile, data_model

    def _measurement_inputs(self) -> tuple[list[dict], dict]:
        """Full/head tables and profile that back the current `dataModel`."""
        if self._pending_matches(_profile_signature(self._snapshot)):
            return ([ingest_engine.copy_table(table) for table in self._pending_measurements["tables"]],
                    deepcopy(self._pending_measurements["profile"]))
        return _bind_raw(self._raw_tables, self._snapshot), deepcopy(self._data_profile)

    def grain(self, table_id, columns) -> dict:
        """Confirm one 1–3 column grain over every measured row; cancels the plan."""
        with self._lock:
            if self._stage not in ("understood", "planning", "branched") or self._data_model is None:
                raise InputError("AF_STAGE_INVALID", "stage",
                                 "Chỉ sửa grain sau khi hiểu dữ liệu và trước khi chốt.")
            if not isinstance(table_id, str) or not table_id:
                raise InputError("INVALID_REQUEST", "tableId", "Chọn bảng cần sửa grain.")
            if (not isinstance(columns, list) or not 1 <= len(columns) <= 3
                    or any(not isinstance(column, str) or not column for column in columns)
                    or len(set(columns)) != len(columns)):
                raise InputError("INVALID_REQUEST", "columns", "Chọn từ một đến ba cột khác nhau.")
            try:
                tables, profile = self._measurement_inputs()
            except ValueError:
                raise InputError("AF_STAGE_INVALID", "stage",
                                 "Nguồn không khớp snapshot hoặc cấu trúc chưa hợp lệ.") from None
            table = next((item for item in tables if item["id"] == table_id), None)
            if table is None or any(column not in table["header"] for column in columns):
                raise InputError("INVALID_REQUEST", "tableId", "Bảng hoặc cột không thuộc dữ liệu đã đo.")
            check = check_grain(table, columns)
            if not check["unique"]:
                error = InputError(
                    "AF_GRAIN_NOT_UNIQUE", "columns",
                    f"Tổ hợp này chưa duy nhất: {check['duplicates']} dòng trùng, "
                    f"{check['blanks']} dòng trống. Chọn tổ hợp khác.")
                error.duplicates, error.blanks = check["duplicates"], check["blanks"]
                raise error
            self._user_grains[table_id] = list(columns)
            data_model = build_data_model(tables, profile,
                                          snapshot_hash=self._snapshot["snapshotHash"],
                                          user_grains=self._user_grains)
            self._data_model = data_model
            if self._pending_matches(_profile_signature(self._snapshot)):
                self._pending_measurements["data_model"] = deepcopy(data_model)
            self._problem_scope = None
            self._join_answers = {}
            self._planned_scopes = {}
            self._planning = None
            self._branch_results = {}
            self._delta = None
            self._stage = "understood"
            return self.state()

    def problem_scope(self, prompt, runner=None) -> dict:
        """Ask the first AI call for the tables and columns the statement uses.

        Only the structure payload leaves the store (contract §5); the response
        is filtered against the measured `dataModel`, never trusted as an
        instruction. A successful call cancels the current plan.
        """
        with self._lock:
            self._guard_quality_repair_refresh()
            if self._stage not in ("understood", "planning", "branched") or self._data_model is None:
                raise InputError("AF_STAGE_INVALID", "stage",
                                 "Chỉ xác định phạm vi bài toán sau khi hiểu dữ liệu trên toàn bộ dòng.")
            if not isinstance(prompt, str) or not prompt.strip():
                raise InputError("INVALID_REQUEST", "prompt", "Đề bài không được để trống.")
            if runner is None:
                raise InputError("AF_ADAPTER_INVALID", "problem-scope",
                                 "Chưa cấu hình adapter xác định phạm vi bài toán.")
            payload = scope_payload(prompt, self._data_model)
            response = runner(payload)
            scope = build_problem_scope(prompt, response, self._data_model, self._join_answers)
            self._problem_scope = scope
            self._planning = None
            self._branch_results = {}
            self._delta = None
            self._stage = "understood"
            return self.state()

    def _decision_check_inputs(self) -> tuple[list[dict], list[dict]]:
        """Decided cards plus measured tables, each with its measured mode."""
        cards = [item for item in self._current_decisions()
                 if item["kind"].startswith("card_")]
        if self._data_model is None:
            return cards, []
        try:
            measured_tables, _ = self._measurement_inputs()
        except ValueError:
            return cards, []
        modes = {table["tableId"]: table["measuredOn"]["mode"]
                 for table in self._data_model["tables"]}
        return cards, [{**table, "measuredOn": {"mode": modes.get(table["id"], "full")}}
                       for table in measured_tables]

    def _recorded_decisions(self) -> list[dict]:
        """The closed decided-card list with its affected row count (BD-T07)."""
        result = []
        for item in self._current_decisions():
            neutral = _CARD_NEUTRAL.get(item["kind"])
            if neutral is None or item["choice"] is None:
                continue
            choice = neutral if item["choice"] == "other" else item["choice"]
            result.append({"type": item["kind"].removeprefix("card_"),
                           "table": item["tableName"], "column": item["column"],
                           "choice": choice, "rows": item["rows"]})
        return result

    def _business_decisions(self) -> list[dict]:
        """The closed decision list sent to the planner (BD-FR06)."""
        return [{key: value for key, value in item.items() if key != "rows"}
                for item in self._recorded_decisions()]

    def _assumption_reviews_now(self) -> dict[int, str]:
        if self._planning is None:
            return {}
        return dict(self._assumption_reviews.get(self._planning["planningHash"], {}))

    def assumption_review(self, planning_hash, index, verdict) -> dict:
        """Record one accepted/rejected plan assumption; never accepts on its own."""
        with self._lock:
            if self._planning is None or planning_hash != self._planning["planningHash"]:
                raise InputError("INVALID_REQUEST", "planningHash",
                                 "Kế hoạch đã đổi; rà soát lại giả định của kế hoạch hiện tại.")
            if type(index) is not int or not 0 <= index < len(self._planning["assumptions"]):
                raise InputError("INVALID_REQUEST", "index",
                                 "Chọn một giả định của kế hoạch hiện tại.")
            if verdict not in ("accepted", "rejected"):
                raise InputError("INVALID_REQUEST", "verdict", "Chỉ nhận accepted hoặc rejected.")
            reviews = self._assumption_reviews.setdefault(self._planning["planningHash"], {})
            reviews[index] = verdict
            return self.state()

    def _scope_cards(self) -> list[dict]:
        """Decision cards of the current scope, measured once per scope/model."""
        if self._problem_scope is None or self._data_model is None:
            return []
        key = (self._problem_scope.get("scopeHash"), self._data_model.get("dataModelHash"))
        if self._cards_cache is not None and self._cards_cache[0] == key:
            return deepcopy(self._cards_cache[1])
        try:
            tables, _ = self._measurement_inputs()
        except ValueError:
            return []
        cards = build_cards(self._problem_scope, self._data_model, tables,
                            self._problem_scope.get("cardHints") or [])
        self._cards_cache = (key, deepcopy(cards))
        return cards

    def _current_decisions(self) -> list[dict]:
        if self._problem_scope is None or self._data_model is None or self._data_profile is None:
            return []
        return scope_decisions(self._problem_scope, self._data_model,
                               self._data_profile, self._decisions, self._scope_cards())

    def _prune_decisions(self) -> None:
        current = {item["key"]: item["signature"] for item in self._current_decisions()}
        self._decisions = {key: entry for key, entry in self._decisions.items()
                           if current.get(key) == entry["signature"]}

    def decision(self, key, choice, note=None) -> dict:
        """Record or clear one session-only decision; any change cancels the plan."""
        with self._lock:
            if self._stage not in ("understood", "planning", "branched"):
                raise InputError("AF_STAGE_INVALID", "stage", "Chỉ quyết lỗi ở bước Đề bài.")
            if self._problem_scope is None or self._data_model is None:
                raise InputError("AF_STAGE_INVALID", "stage",
                                 "Xác định phạm vi bài toán trước khi quyết lỗi.")
            items = self._current_decisions()
            item = next((entry for entry in items if entry["key"] == key), None)
            if item is None:
                raise InputError("INVALID_REQUEST", "key",
                                 "Chọn một lỗi mức 1 thuộc phạm vi bài toán.")
            if choice is not None and choice not in item["choices"]:
                raise InputError("INVALID_REQUEST", "choice",
                                 "Lựa chọn không thuộc danh mục của lỗi này.")
            if note is not None:
                if choice != "other" or not isinstance(note, str):
                    raise InputError("INVALID_REQUEST", "note",
                                     "Ghi chú chỉ dùng với lựa chọn Khác.")
                note = note.strip()
                if len(note) > 300:
                    raise InputError("INVALID_REQUEST", "note", "Ghi chú tối đa 300 ký tự.")
            previous = self._decisions.get(key)
            if choice is None:
                self._decisions.pop(key, None)
            else:
                self._decisions[key] = {"signature": item["signature"],
                                        "choice": choice, "note": note}
            if ((previous or {}).get("choice"), (previous or {}).get("note")) != (choice, note):
                if self._planning is not None:
                    self._planning = None
                    self._branch_results = {}
                    self._delta = None
                    self._stage = "understood"
            return self.state()

    def problem_scope_manual(self, prompt, uses) -> dict:
        """Build a scope from the user's own table/column choice; no AI call."""
        with self._lock:
            self._guard_quality_repair_refresh()
            if self._stage not in ("understood", "planning", "branched") or self._data_model is None:
                raise InputError("AF_STAGE_INVALID", "stage",
                                 "Chỉ xác định phạm vi bài toán sau khi hiểu dữ liệu trên toàn bộ dòng.")
            if not isinstance(prompt, str) or not prompt.strip():
                raise InputError("INVALID_REQUEST", "prompt", "Đề bài không được để trống.")
            if not isinstance(uses, list) or not 1 <= len(uses) <= 40:
                raise InputError("REQUEST_LIMIT", "uses", "Chọn từ 1 đến 40 cột.")
            tables = {table["name"]: table for table in self._data_model["tables"]}
            cleaned = []
            for item in uses:
                if not isinstance(item, dict) or set(item) != {"table", "column"}:
                    raise InputError("INVALID_REQUEST", "uses", "Mục bảng và cột không hợp lệ.")
                table = tables.get(item["table"])
                if table is None or item["column"] not in [c["name"] for c in table["columns"]]:
                    raise InputError("INVALID_REQUEST", "uses", "Bảng hoặc cột không tồn tại.")
                cleaned.append({"table": item["table"], "column": item["column"]})
            scope = build_problem_scope(prompt, {"metric": prompt.strip()[:120], "uses": cleaned},
                                        self._data_model, self._join_answers, origin="manual")
            self._problem_scope = scope
            self._planning = None
            self._branch_results = {}
            self._delta = None
            self._stage = "understood"
            return self.state()

    def relationship_measure(self, from_table, from_column, to_table, to_column) -> dict:
        """Measure one manual column pair over every measured row (contract §6)."""
        with self._lock:
            if self._stage not in ("understood", "planning", "branched") or self._data_model is None:
                raise InputError("AF_STAGE_INVALID", "stage",
                                 "Chỉ đo cặp cột sau khi hiểu dữ liệu trên toàn bộ dòng.")
            if not isinstance(from_table, str) or not isinstance(to_table, str) or from_table == to_table:
                raise InputError("INVALID_REQUEST", "fromTable", "Chọn hai bảng khác nhau để đo cặp cột.")
            from_raw, to_raw = self._pair_tables(from_table, to_table)
            if not isinstance(from_column, str) or from_column not in from_raw["header"]:
                raise InputError("INVALID_REQUEST", "fromColumn", "Cột nguồn không thuộc bảng đã đo.")
            if not isinstance(to_column, str) or to_column not in to_raw["header"]:
                raise InputError("INVALID_REQUEST", "toColumn", "Cột đích không thuộc bảng đã đo.")
            measured = measure_pair(from_raw, from_column, to_raw, to_column)
            return {"fromTable": from_table, "fromColumn": from_column,
                    "toTable": to_table, "toColumn": to_column, **measured}

    def relationship_answer(self, key, answer) -> dict:
        """Store one user answer to a `JoinLookup`; any answer cancels the plan."""
        with self._lock:
            if self._stage not in ("understood", "planning", "branched"):
                raise InputError("AF_STAGE_INVALID", "stage", "Chỉ trả lời quan hệ ở bước Đề bài.")
            if self._problem_scope is None or self._data_model is None:
                raise InputError("AF_STAGE_INVALID", "stage",
                                 "Xác định phạm vi bài toán trước khi trả lời quan hệ.")
            if not isinstance(key, str) or not key:
                raise InputError("INVALID_REQUEST", "key", "Chọn cặp bảng cần trả lời.")
            lookup = next((entry for entry in self._problem_scope["joins"] if entry["key"] == key), None)
            if lookup is None:
                raise InputError("INVALID_REQUEST", "key",
                                 "Không tìm thấy cặp bảng cần nối trong phạm vi này.")
            measured = None
            if isinstance(answer, dict) and answer.get("kind") == "manual":
                measured = self._measure_manual(lookup, answer)
            try:
                scope = apply_answer(self._problem_scope, self._data_model, key, answer, measured)
            except InputError as exc:
                if exc.code == "AF_RELATIONSHIP_REJECTED":
                    raise self._relationship_rejection(lookup, answer, exc.detail) from None
                raise
            saved = next(entry for entry in scope["joins"] if entry["key"] == key)["answer"]
            self._join_answers[key] = {
                "answer": deepcopy(saved),
                # A path chosen between several paths belongs to this statement
                # only; other answers hold for the table pair (contract §6).
                "scopeHash": self._problem_scope["scopeHash"]
                if lookup["state"] == "choose" and saved.get("kind") == "path" else None,
                # The scope answer keeps only column names; the handoff needs
                # the rate measured when a manual pair was accepted.
                "measured": deepcopy(measured),
            }
            # The current statement's plan is cancelled by this answer, so its
            # handoff entry no longer describes a planned statement. Another
            # statement's manual answer on the same pair loses its measured
            # rate with this answer, so that entry cannot be reported either.
            self._planned_scopes.pop(self._problem_scope["scopeHash"], None)
            self._drop_stale_manual_scopes(key)
            self._problem_scope = scope
            self._planning = None
            self._branch_results = {}
            self._delta = None
            self._stage = "understood"
            return self.state()

    def _drop_stale_manual_scopes(self, key: str) -> None:
        """Forget planned statements whose manual answer used the same pair."""
        for scope_hash, record in list(self._planned_scopes.items()):
            if any(lookup.get("key") == key
                   and isinstance(lookup.get("answer"), dict)
                   and lookup["answer"].get("kind") == "manual"
                   for lookup in record["scope"].get("joins", [])):
                del self._planned_scopes[scope_hash]

    def _pair_tables(self, from_table, to_table) -> tuple[dict, dict]:
        """Raw tables behind two measured table ids, over full/head rows."""
        try:
            tables, _ = self._measurement_inputs()
        except ValueError:
            raise InputError("AF_STAGE_INVALID", "stage",
                             "Nguồn không khớp snapshot hoặc cấu trúc chưa hợp lệ.") from None
        by_id = {table["id"]: table for table in tables}
        from_raw, to_raw = by_id.get(from_table), by_id.get(to_table)
        if from_raw is None or to_raw is None:
            raise InputError("INVALID_REQUEST", "fromTable", "Bảng không thuộc dữ liệu đã đo.")
        return from_raw, to_raw

    def _measure_manual(self, lookup, answer) -> dict | None:
        from_column, to_column = answer.get("fromColumn"), answer.get("toColumn")
        if not isinstance(from_column, str) or not isinstance(to_column, str):
            return None
        try:
            from_raw, to_raw = self._pair_tables(lookup["fromTable"], lookup["toTable"])
        except InputError:
            return None
        if from_column not in from_raw["header"] or to_column not in to_raw["header"]:
            return None
        return measure_pair(from_raw, from_column, to_raw, to_column)

    def _relationship_rejection(self, lookup, answer, reason) -> InputError:
        """Carry the contract's refusal reason and its exact Vietnamese sentence."""
        names = {table["tableId"]: table["name"] for table in self._data_model["tables"]}
        messages = {
            "target_not_unique": f"{names.get(lookup['toTable'], '')}.{answer.get('toColumn', '')} "
                                 "không phải khóa duy nhất, nối sẽ nhân dòng.",
            "no_overlap": "Khớp 0%, không có giá trị chung.",
            "unmeasured": "Chưa đo được cặp cột này trong giới hạn tính toán.",
        }
        error = InputError("AF_RELATIONSHIP_REJECTED", lookup["key"],
                           messages.get(reason, "Không nối được cặp cột này."))
        error.reason = reason
        return error

    def _verify_source_binding(self) -> None:
        """Check full v2 row content, including tails beyond the WL1 profile sample.

        Later planning/execution phases must call this before using stored rows.
        The reentrant lock also permits callers already owning the store lock.
        """
        with self._lock:
            self._guard_quality_repair_refresh()
            if self._snapshot is None:
                raise ValueError("A bound snapshot is required")
            bound = _bind_raw(self._raw_tables, self._snapshot)
            by_name = {raw["name"]: raw for raw in self._raw_tables}
            if len(bound) != len(by_name) or any(
                    table.get("contentHash") != _table_content_hash(by_name[table["name"]])
                    for table in self._snapshot["tables"]):
                raise ValueError("Stored source content differs from its snapshot")

    def value_access(self, granted) -> dict:
        """Grant or revoke value access for this session and workbook only."""
        with self._lock:
            if type(granted) is not bool:
                raise InputError("INVALID_REQUEST", "granted", "Quyền đọc giá trị phải là true hoặc false.")
            if granted and self._data_profile is None:
                raise InputError("AF_STAGE_INVALID", "stage", "Hiểu dữ liệu trước khi cấp quyền đọc giá trị.")
            access = "granted" if granted else "none"
            if access != self._value_access:
                self._repair_generation = secrets.token_urlsafe(18)
            self._value_access = access
            if not granted:
                self._quality_advice = None
            return self.state()

    def quality_advice(self, runner=None) -> dict:
        """Ask the injected adapter to explain current findings; advice is never authority."""
        with self._lock:
            self._guard_quality_repair_refresh()
            if self._value_access != "granted":
                raise InputError("AF_VALUE_ACCESS_REQUIRED", "valueAccess",
                                 "Cần quyền đọc giá trị trong phiên này trước khi nhờ AI giải thích.")
            if self._data_profile is None:
                raise InputError("AF_STAGE_INVALID", "stage", "Hiểu dữ liệu trước khi nhờ AI giải thích phát hiện.")
            if runner is None:
                raise InputError("AF_ADAPTER_INVALID", "quality-advice",
                                 "Chưa cấu hình adapter diễn giải chất lượng dữ liệu.")
            # The payload engine expects the same bound table shape as
            # `build_data_profile`: the snapshot supplies table IDs, the raw
            # tables supply the current header and full rows.
            try:
                bound_by_name = {raw["name"]: raw for raw in _bind_raw(self._raw_tables, self._snapshot)}
            except ValueError:
                raise InputError("AF_STAGE_INVALID", "stage",
                                 "Nguồn không khớp snapshot hoặc cấu trúc chưa hợp lệ.") from None
            tables = [{"id": table["id"], "name": table["name"],
                       "header": bound_by_name[table["name"]]["header"],
                       "rows": bound_by_name[table["name"]]["rows"]}
                      for table in self._snapshot["tables"]]
            advice = runner(tables=[ingest_engine.copy_table(table) for table in tables],
                            data_profile=deepcopy(self._data_profile))
            if advice is None:
                # No surviving item and an empty summary mean no advice at all.
                self._quality_advice = None
                return self.state()
            if not isinstance(advice, dict):
                raise InputError("AF_ADAPTER_INVALID", "quality-advice",
                                 "Adapter diễn giải chất lượng dữ liệu trả kết quả không hợp lệ.")
            self._quality_advice = deepcopy(advice)
            return self.state()

    def plan_draft(self, prompt, answers, acknowledged, runner=None) -> dict:
        """Draft once after explicit disclosure; keep raw plans private."""
        with self._lock:
            if self._stage not in ("understood", "planning", "branched") or self._understand is None:
                raise InputError("AF_STAGE_INVALID", "stage", "Hiểu dữ liệu trước khi yêu cầu hai kế hoạch.")
            try:
                self._verify_source_binding()
                if (self._understand["snapshotHash"] != self._snapshot["snapshotHash"]
                        or understand_hash(self._understand) != self._understand["understandHash"]):
                    raise ValueError("Understanding differs from its snapshot")
            except ValueError:
                raise InputError("AF_PLAN_INVALID", "snapshot", "Nguồn hoặc cách hiểu đã thay đổi; hãy nạp lại.") from None
            if self._data_model is not None and answers:
                raise InputError("INVALID_REQUEST", "answers",
                                 "Bước Đề bài không còn câu hỏi dạng chữ; quyết định bằng thẻ.")
            if self._data_model is not None:
                if self._problem_scope is None:
                    raise InputError("AF_SCOPE_REQUIRED", "problemScope",
                                     "Phân tích đề bài hoặc tự chọn bảng và cột trước khi lập kế hoạch.")
                missing = missing_decisions(self._current_decisions())
                if missing:
                    raise InputError("AF_DECISION_REQUIRED", "decisions",
                                     f"Còn {len(missing)} lỗi cần quyết trước khi lập kế hoạch.")
            from pbip_assistant.adapters.codex.assistant_plan import draft_branch_plans
            planning_snapshot = deepcopy(self._snapshot)
            planning_snapshot["_planningSamples"] = {}
            for raw in self._raw_tables:
                if raw["mode"] == MODE_DISCOVER:
                    ordinals, rows = raw["sampleOrdinals"], raw["rows"]
                else:
                    ordinals = raw["sampleOrdinals"]
                    if len(ordinals) > 20:
                        ordinals = [ordinals[index * (len(ordinals) - 1) // 19] for index in range(20)]
                    rows = [raw["rows"][ordinal] for ordinal in ordinals]
                planning_snapshot["_planningSamples"][raw["name"]] = {"rows": deepcopy(rows), "ordinals": list(ordinals)}
            scope_context = None
            if self._problem_scope is not None and self._data_model is not None:
                scope_context = {"dataModel": deepcopy(self._data_model),
                                 "joins": confirmed_joins(self._problem_scope),
                                 "requiredFixes": self._planner_fixes(self._required_fixes()),
                                 "businessDecisions": self._business_decisions()}
            drafted = draft_branch_plans(prompt, planning_snapshot, self._understand, answers, acknowledged, runner,
                                         questions=self._questions, scope_context=scope_context)
            violations = self._date_binding_violations(drafted)
            if violations:
                first = violations[0]
                raise InputError(
                    "AF_PLAN_INVALID", "dateConversion",
                    f"Kế hoạch đổi {first['table']}.{first['column']} sang ngày khi thứ tự ngày/tháng "
                    "chưa được chứng minh hoặc không khớp. Hãy sửa cột ở bước Hiểu dữ liệu.")
            kept = self._kept_columns()
            for branch in drafted.get("branches") or []:
                violations = kept_column_violations(branch.get("plan"), kept)
                if violations:
                    first = violations[0]
                    raise InputError(
                        "AF_PLAN_INVALID", "keptColumn",
                        f"Kế hoạch đổi kiểu {first['table']}.{first['column']} trong khi cột này "
                        "đang được để nguyên.")
            cards = self._public_planning(drafted)
            self._planning = drafted
            self._assumption_reviews = {}
            if self._problem_scope is not None:
                # Keep the statement that this plan belongs to; the session
                # handoff reports one KPI per planned statement (contract §8).
                self._planned_scopes[self._problem_scope["scopeHash"]] = {
                    "scope": deepcopy(self._problem_scope),
                    "planningHash": drafted["planningHash"],
                }
            self._branch_results = {}
            self._delta = None
            self._stage = "planning"
            return {"stage": self._stage, **cards}

    def _required_fixes(self) -> list[dict]:
        """→ automatic fixes of the scope warnings, each with its warning count."""
        if self._problem_scope is None or self._data_model is None:
            return []
        decisions = {(item["tableName"], item["column"]): item
                     for item in self._current_decisions()
                     if item["kind"] == "card_missing_link"}
        result = []
        for fix in self._fixes_with_counts(required_fixes(self._problem_scope, self._data_model)):
            if fix["fixKind"] == "drop_blank_key":
                item = decisions.get((fix["table"], fix["column"]))
                if not item or item["choice"] != "drop":
                    continue
            result.append(fix)
        return result

    def _date_binding_violations(self, planning) -> list[dict]:
        """NQ-FR11: date conversions must follow the measured order and culture."""
        if self._data_model is None or not isinstance(planning, dict):
            return []
        violations = []
        branches = planning.get("branches")
        for branch in branches if isinstance(branches, list) else []:
            plan = branch.get("plan") if isinstance(branch, dict) else None
            if isinstance(plan, dict):
                violations.extend(date_conversion_violations(plan, self._data_model))
        return violations

    @staticmethod
    def _planner_fixes(fixes: list[dict]) -> list[dict]:
        """The closed `{table, column, fixKind, culture?}` shape sent to the planner."""
        result = []
        for fix in fixes:
            item = {key: fix[key] for key in ("table", "column", "fixKind")}
            if fix["fixKind"] == "to_date" and "culture" in fix:
                item["culture"] = fix["culture"]
            result.append(item)
        return result

    def _fixes_with_counts(self, fixes: list[dict]) -> list[dict]:
        counts = {}
        if self._data_model is not None:
            counts = {(warning["tableName"], warning["column"], warning["fixKind"]): warning["count"]
                      for warning in self._data_model["warnings"]}
        return [{**fix, "count": counts.get((fix["table"], fix["column"], fix["fixKind"]))}
                for fix in fixes]

    def _frozen_scope_branches(self) -> dict:
        """scopeHash → frozen branch id for the plan that was actually frozen."""
        if self._chosen_branch is None or self._planning is None:
            return {}
        planning_hash_value = self._planning["planningHash"]
        return {record["scope"]["scopeHash"]: self._chosen_branch
                for record in self._planned_scopes.values()
                if record["planningHash"] == planning_hash_value}

    def _powerbi_handoff(self) -> dict | None:
        """Derived session handoff; never stored in `_planning` or the Record."""
        if self._snapshot is None:
            return None
        return build_powerbi_handoff(
            self._snapshot["snapshotHash"], self._data_model,
            [record["scope"] for record in self._planned_scopes.values()],
            self._join_answers, self._frozen_scope_branches(),
            self._handoff_decisions(), self._handoff_controls())

    def _handoff_decisions(self) -> list[dict]:
        """Decisions that can be written as a 1.1 node; freeze refuses the rest."""
        return [item for item in self._business_decisions()
                if len(item["table"]) <= 128
                and (item["column"] is None or len(item["column"]) <= 128)
                and len(item["choice"]) <= 128]

    def _handoff_controls(self) -> dict:
        """Control column of the frozen scope, resolved to one measured table."""
        if self._frozen_spec is None or self._problem_scope is None:
            return {}
        control = (self._frozen_spec.get("controlPolicy") or {}).get("controlTotal") or {}
        column = control.get("sourceColumn")
        if not isinstance(column, str) or not column:
            return {}
        _, tables = self._decision_check_inputs()
        names = {table["name"] for table in tables if column in table["header"]}
        if len(names) != 1:
            return {}
        return {self._problem_scope["scopeHash"]: {"table": names.pop(), "column": column}}

    def _scope_binding(self, planning) -> tuple[dict, list[dict]] | None:
        """→ (confirmedJoins, requiredFixes) of a plan drafted with a scope, or None.

        The plan carries its scope binding in `draftInputs`, so a compute reload
        keeps the scoped projections even though it clears `_problem_scope`.
        """
        draft_inputs = planning.get("draftInputs") if isinstance(planning, dict) else None
        if isinstance(draft_inputs, dict) and isinstance(draft_inputs.get("confirmedJoins"), dict):
            fixes = draft_inputs.get("requiredFixes")
            return draft_inputs["confirmedJoins"], fixes if isinstance(fixes, list) else []
        if self._problem_scope is not None:
            return confirmed_joins(self._problem_scope), self._planner_fixes(self._required_fixes())
        return None

    def _branch_join_usage(self, plan, planning) -> list[dict]:
        """Derived `joinUsage` for one public branch card; never stored."""
        binding = self._scope_binding(planning)
        if binding is not None and self._data_model is not None:
            return plan_join_usage_scoped(plan, self._data_model, binding[0])
        if self._model_view is None or not isinstance(planning, dict):
            return []
        answers = planning.get("draftInputs", {}).get("answers", [])
        return plan_join_usage(plan, self._model_view, self._questions, answers)

    def _branch_fix_usage(self, plan, planning) -> list[dict]:
        """Derived `fixUsage` for one public branch card; never stored."""
        binding = self._scope_binding(planning)
        if binding is None:
            return []
        return plan_fix_usage(plan, self._fixes_with_counts(binding[1]))

    def _kept_columns(self) -> set[tuple[str, str]]:
        kinds = ("date_proven", "date_unproven", "number_proven",
                 "number_unproven", "mixed_other")
        return {(item["tableName"], item["column"]) for item in self._current_decisions()
                if item["kind"] in kinds and item["choice"] in ("keep", "other")}

    def _branch_kept_columns(self, plan) -> list[dict]:
        from .assistant_join_usage import _resolved_columns
        from .assistant_fix_usage import _strings
        kept = self._kept_columns()
        resolved = _resolved_columns(plan) if isinstance(plan, dict) else {}
        found, seen = [], set()
        for step in (plan.get("steps") or []) if isinstance(plan, dict) else []:
            operation = step.get("operation") if isinstance(step, dict) else None
            parameters = operation.get("parameters") if isinstance(operation, dict) else None
            for value in _strings(parameters):
                source = resolved.get(value)
                if source is None:
                    continue
                pair = (source[0].get("sheetName"), source[1].get("name"))
                if pair in kept and pair not in seen:
                    seen.add(pair)
                    found.append({"table": pair[0], "column": pair[1]})
        return found

    def _branch_plan_usage(self, plan) -> dict | None:
        """Derived `planUsage` for one public branch card; never stored."""
        return build_plan_usage(plan, self._data_profile)

    def _public_planning(self, planning=None) -> dict:
        planning = self._planning if planning is None else planning
        if planning is None:
            return {"branches": [], "planningHash": None, "draftInputs": None}
        result = {key: deepcopy(planning[key]) for key in ("summary", "questions", "assumptions")}
        result["planningHash"] = planning["planningHash"]
        result["draftInputs"] = deepcopy(planning["draftInputs"])
        result["branches"] = [{**{key: deepcopy(branch[key]) for key in ("id", "label", "rationale", "controlTotal", "maxFanOut", "planHash")},
                               **self._public_algorithm(branch),
                               "joinUsage": self._branch_join_usage(branch["plan"], planning),
                               "fixUsage": self._branch_fix_usage(branch["plan"], planning),
                               "keptColumns": self._branch_kept_columns(branch["plan"]),
                               "planUsage": self._branch_plan_usage(branch["plan"])}
                              for branch in planning["branches"]]
        # Raw drafts and source samples are never part of the endpoint response.
        if len(json.dumps(result, ensure_ascii=False).encode("utf-8")) > 64 * 1024:
            raise InputError("AF_PLAN_INVALID", "branches", "Plan cards exceed the 64 KiB response limit")
        return result

    @staticmethod
    def _public_algorithm(branch):
        """Expose the actual normalized algorithm, never the source catalog.

        Retain the existing compact card steps for older clients. The complete
        parameters/inputs let a reviewer distinguish algorithms with identical
        operation names before granting write authority. Derived contracts are
        repeated across wide pipelines; expose the final contract once while
        the frozen Spec and Record retain every full normalized step.
        """
        return {"steps": [{"id": step["stepId"], "operationType": step["operation"]["type"],
                           "label": step["actionDescription"]} for step in branch["plan"]["steps"]],
                "normalizedSteps": [{key: deepcopy(value) for key, value in step.items()
                                     if key != "outputContract"} for step in branch["plan"]["steps"]],
                "finalOutputStepId": branch["plan"]["finalOutputStepId"],
                "finalOutputContract": deepcopy(next(step["outputContract"] for step in branch["plan"]["steps"]
                    if step["stepId"] == branch["plan"]["finalOutputStepId"]))}

    @staticmethod
    def _public_execution_warnings(branch):
        """Project only known engine warnings and bound lineage, not cell text."""
        messages = {"AF_EXECUTOR_DATE_NULL": "Giá trị ngày không hợp lệ đã chuyển thành null; kiểm tra nguồn và kiểu ngày trước khi duyệt."}
        paths = {step["stepId"] + "." + column["columnId"]
                 for step in branch["plan"]["steps"] for column in step["outputContract"]["columns"]}
        paths.update("source." + column["columnId"]
                     for source in branch["plan"]["sources"] for column in source["columns"])
        result, seen = [], set()
        for warning in branch["result"].get("warnings", []):
            if not isinstance(warning, dict):
                continue
            code, path = warning.get("code"), warning.get("path")
            if not isinstance(code, str) or not isinstance(path, str) or code not in messages or path not in paths or (code, path) in seen:
                continue
            seen.add((code, path))
            result.append({"code": code, "path": path, "message": messages[code]})
        return result

    def run_branches(self, expected_planning_hash=None) -> dict:
        """Execute both plans against one verified compute snapshot, then reconcile.

        The bounded cache stores only execution results, never reconciliation or
        approval authority. Every invocation rechecks the current branch policy.
        """
        with self._lock:
            if self._stage not in ("planning", "branched") or self._planning is None:
                raise InputError("AF_STAGE_INVALID", "stage", "Tạo hai kế hoạch trước khi tính A/B.")
            if self._mode != MODE_COMPUTE:
                raise InputError("AF_SAMPLE_ONLY", "mode", "Chọn Đọc toàn bộ để tính; mẫu chưa đủ để đối soát.")
            if expected_planning_hash is not None and expected_planning_hash != self._planning["planningHash"]:
                raise InputError("AF_SPEC_STALE", "expectedPlanningHash", "Kế hoạch đã thay đổi.")
            try:
                self._verify_source_binding()
            except ValueError:
                raise InputError("AF_SPEC_STALE", "snapshot", "Nguồn lưu trong phiên không còn khớp snapshot.") from None
            from pbip_assistant.adapters.codex.assistant_plan import assistant_source_catalog, validate_branch_response, planning_hash
            if planning_hash(self._planning) != self._planning["planningHash"]:
                raise InputError("AF_SPEC_STALE", "planningHash", "Policy hoặc kế hoạch đã thay đổi ngoài revision được tạo.")
            response = {key: deepcopy(self._planning[key]) for key in ("summary", "questions", "assumptions")}
            response["branches"] = [{**{key: deepcopy(branch[key]) for key in ("id", "label", "rationale", "controlTotal", "maxFanOut")},
                                     "plan": deepcopy(branch["draft"])} for branch in self._planning["branches"]]
            validated = validate_branch_response(response, assistant_source_catalog(self._snapshot))
            for stored, current in zip(self._planning["branches"], validated["branches"]):
                if stored["planHash"] != current["planHash"] or canonical_hash(stored["plan"]) != canonical_hash(current["plan"]):
                    raise InputError("AF_PLAN_INVALID", "branches", "Kế hoạch không còn khớp catalog thật của snapshot compute.")
            snapshot_hash_value = self._snapshot["snapshotHash"]
            branches = {}
            for branch in self._planning["branches"]:
                key = (snapshot_hash_value, branch["planHash"])
                cached = key in self._execution_cache
                error = None
                size = None
                start = perf_counter()
                try:
                    if cached:
                        result = deepcopy(self._execution_cache[key]["result"])
                    else:
                        result = execute_plan(branch["plan"], self._raw_tables)
                        size = len(json.dumps(result, ensure_ascii=False, separators=(",", ":")).encode("utf-8"))
                except InputError as exc:
                    error = {"code": exc.code, "path": exc.path, "detail": exc.detail}
                    result = {"columns": [], "rows": [], "rowCount": 0, "fanOut": None}
                elapsed = max(0, int((perf_counter() - start) * 1000))
                try:
                    self._verify_source_binding()
                except ValueError:
                    raise InputError("AF_SOURCE_LOST", "snapshot", "Nguồn đã đổi trong lúc tính; không công bố kết quả.") from None
                if size is not None and size <= _CACHE_MAX_BYTES:
                    while self._execution_cache and (len(self._execution_cache) >= 2 or self._cache_bytes + size > _CACHE_MAX_BYTES):
                        removed = self._execution_cache.pop(next(iter(self._execution_cache)))
                        self._cache_bytes -= removed["bytes"]
                    self._execution_cache[key] = {"result": deepcopy(result), "bytes": size}
                    self._cache_bytes += size
                preview = build_preview(snapshot_hash_value, branch, result)
                reconciliation = reconcile_v2(preview, branch, self._raw_tables, result)
                branches[branch["id"]] = {**deepcopy(branch), "result": deepcopy(result), "preview": preview,
                    "reconciliation": reconciliation, "elapsedMs": elapsed, "cached": cached, "executionError": error}
            cards, measured_tables = self._decision_check_inputs()
            for branch in branches.values():
                branch["decisionCheck"] = decision_check(branch, cards, measured_tables)
            delta = build_ab_delta(branches["A"], branches["B"])
            for branch in branches.values():
                branch["reconciliation"] = bind_ab_identity(branch["reconciliation"], delta)
            self._branch_results, self._delta, self._stage = branches, delta, "branched"
            return {"stage": self._stage, "snapshotHash": snapshot_hash_value,
                    "planningHash": self._planning["planningHash"], "branches": self._public_branches(),
                    "delta": deepcopy(delta), "abIdentityPassed": ab_identity_passed(delta), "engine": deepcopy(ENGINE),
                    "allBlocked": not any(branch["reconciliation"]["selectable"] for branch in branches.values())}

    def _public_branches(self):
        result = []
        for identifier in ("A", "B"):
            branch = self._branch_results[identifier]
            full, reconciliation = branch["result"], branch["reconciliation"]
            rows, size = [], len(json.dumps(full["columns"], ensure_ascii=False).encode("utf-8"))
            for row in full["rows"][:200]:
                row_size = len(json.dumps(row, ensure_ascii=False).encode("utf-8"))
                if size + row_size > _PREVIEW_MAX_BYTES:
                    break
                rows.append(deepcopy(row))
                size += row_size
            error = branch["executionError"] or (deepcopy(reconciliation["blockers"][0]) if reconciliation["blockers"] else None)
            warnings = self._public_execution_warnings(branch)
            result.append({**{key: deepcopy(branch[key]) for key in ("id", "label", "rationale", "controlTotal", "maxFanOut", "planHash", "elapsedMs", "cached")},
                **self._public_algorithm(branch), "warnings": warnings, "warningCount": len(warnings),
                "joinUsage": self._branch_join_usage(branch["plan"], self._planning),
                "fixUsage": self._branch_fix_usage(branch["plan"], self._planning),
                "planUsage": self._branch_plan_usage(branch["plan"]),
                "snapshotHash": branch["preview"]["snapshotHash"], "previewHash": branch["preview"]["previewHash"],
                "resultDigest": branch["preview"]["resultDigest"], "columns": deepcopy(full["columns"]), "rows": rows,
                "totalRows": len(full["rows"]), "truncated": len(rows) < len(full["rows"]),
                "counts": {"before": {"rows": reconciliation["rowsIn"], "cols": reconciliation["colsIn"]},
                           "after": {"rows": reconciliation["rowsOut"], "cols": reconciliation["colsOut"]}},
                "reconciliation": deepcopy(reconciliation), "selectable": reconciliation["selectable"],
                "decisionCheck": deepcopy(branch.get("decisionCheck")),
                "error": error, "engine": deepcopy(ENGINE), "previewLimit": {"maxRows": 200, "maxBytes": _PREVIEW_MAX_BYTES}})
        return result

    def _verify_fresh_sources(self, workbook_sources):
        """Re-read file/folder sources and compare freshly submitted full workbook selections.

        Workbook selections come from the add-in's independent Office.js read;
        they are not represented as values decoded from the exported package.
        No client-supplied source hash is trusted here.
        """
        if not isinstance(workbook_sources, list) or any(not isinstance(item, dict) or item.get("kind") != "workbook"
                or set(item) - {"kind", "mode", "payload", "name"} or not isinstance(item.get("payload"), dict)
                or any(not isinstance(item["payload"].get(key), str) for key in ("origin", "name", "sheet"))
                or type(item["payload"].get("table")) is not bool for item in workbook_sources):
            raise InputError("INVALID_REQUEST", "workbookSources", "Cần các lựa chọn workbook đầy đủ vừa đọc lại.")
        originals = [request for request in self._ingest_requests if request["kind"] == "workbook"]
        if len(originals) != len(workbook_sources):
            raise InputError("AF_SPEC_STALE", "workbookSources", "Danh sách nguồn workbook đã đổi.")
        def identity(request):
            payload = request.get("payload", {})
            return tuple(payload.get(key) for key in ("origin", "name", "sheet", "table"))
        fresh_by_id = {identity(request): request for request in workbook_sources}
        if len(fresh_by_id) != len(workbook_sources) or set(fresh_by_id) != {identity(request) for request in originals}:
            raise InputError("AF_SPEC_STALE", "workbookSources", "Bảng hoặc vùng nguồn workbook đã đổi.")
        requests = []
        for request in self._ingest_requests:
            current = deepcopy(fresh_by_id[identity(request)] if request["kind"] == "workbook" else request)
            current["mode"] = "compute"
            requests.append(current)
        fresh = AssistantSessionStore()
        try:
            self._bind_fresh(fresh)
            fresh.ingest(requests)
            if fresh._snapshot is None or fresh._snapshot["snapshotHash"] != self._snapshot["snapshotHash"]:
                raise InputError("AF_SPEC_STALE", "snapshot", "Nguồn hiện tại đã đổi; hãy nạp, tính và duyệt lại.")
        except (OSError, ValueError):
            raise InputError("AF_SOURCE_LOST", "sources", "Không đọc lại được nguồn hiện tại.") from None
        finally:
            fresh.close()

    def _frozen_branch(self):
        if self._frozen_spec is None or self._chosen_branch not in self._branch_results:
            raise InputError("AF_STAGE_INVALID", "stage", "Chốt nhánh trước khi duyệt hoặc ghi.")
        branch = self._branch_results[self._chosen_branch]
        try:
            self._verify_source_binding()
        except ValueError:
            raise InputError("AF_SPEC_STALE", "snapshot", "Nguồn lưu trong phiên đã đổi.") from None
        from pbip_assistant.adapters.codex.assistant_plan import planning_hash
        spec = self._frozen_spec
        self._verify_branch_reconciliation(branch)
        validate_frozen_spec(spec, branch["preview"])
        if (self._snapshot["snapshotHash"] != spec["snapshotHash"] or self._understand["understandHash"] != spec["understandHash"]
                or planning_hash(self._planning) != spec["planningHash"]
                or branch["reconciliation"]["reconcileHash"] != spec["reconcileHash"]
                or canonical_hash(branch["plan"]["steps"]) != canonical_hash(spec["steps"])
                or canonical_hash({"columns": branch["result"]["columns"], "rows": branch["result"]["rows"]}) != spec["resultDigest"]):
            raise InputError("AF_SPEC_STALE", "spec", "Spec hoặc kết quả đã đổi sau khi chốt.")
        assert_freezable(branch, spec["decisions"]["acknowledgeMissingControl"])
        return branch

    def _verify_branch_reconciliation(self, branch):
        fresh_preview = build_preview(self._snapshot["snapshotHash"], branch, branch["result"])
        fresh = bind_ab_identity(reconcile_v2(fresh_preview, branch, self._raw_tables, branch["result"]), self._delta)
        if branch.get("executionError") or fresh_preview != branch["preview"] or fresh != branch["reconciliation"]:
            raise InputError("AF_RECONCILE_FAILED", "reconciliation", "Đối soát không còn khớp số engine tính; không cấp quyền ghi.")

    def freeze(self, branch_id, created_at, workbook, acknowledge_missing_control=False, *,
               expected_planning_hash, expected_preview_hash, expected_result_digest,
               acknowledge_unverified_decisions=False):
        with self._lock:
            if not isinstance(branch_id, str) or branch_id not in ("A", "B") or type(acknowledge_missing_control) is not bool:
                raise InputError("INVALID_REQUEST", "branchId", "Chọn nhánh A hoặc B và acknowledgement boolean.")
            if self._write_attempted:
                raise InputError("AF_SPEC_STALE", "approval", "Quyền ghi đã dùng; không chốt lại để tự thử lại cùng lần ghi.")
            if self._mode != "compute":
                raise InputError("AF_SAMPLE_ONLY", "mode", "Đọc toàn bộ nguồn trước khi chốt nhánh.")
            if self._stage not in ("branched", "frozen", "approved") or branch_id not in self._branch_results:
                raise InputError("AF_STAGE_INVALID", "branchId", "Tính hai nhánh rồi chọn nhánh cần chốt.")
            preview = self._branch_results[branch_id]["preview"]
            if (expected_planning_hash != self._planning["planningHash"] or expected_preview_hash != preview["previewHash"]
                    or expected_result_digest != preview["resultDigest"]):
                raise InputError("AF_SPEC_STALE", "expectedPreviewHash", "Nhánh đang hiển thị đã đổi; rà soát lại trước khi chốt.")
            check = self._branch_results[branch_id].get("decisionCheck") or {}
            blocker = freeze_blocker(check, acknowledge_unverified_decisions)
            if blocker is not None:
                code, path = blocker
                detail = ("Kế hoạch lệch số đối chứng theo quyết định; không có đường xác nhận để vượt qua."
                          if code == "AF_DECISION_MISMATCH"
                          else "Kế hoạch chưa đối chứng được theo quyết định; xác nhận rõ để chốt.")
                raise InputError(code, path, detail)
            assumptions = (self._planning or {}).get("assumptions") or []
            reviews = self._assumption_reviews_now()
            if any(reviews.get(index) != "accepted" for index in range(len(assumptions))):
                raise InputError("AF_ASSUMPTION_REVIEW_REQUIRED", "assumptions",
                                 "Còn giả định của kế hoạch chưa được chấp nhận; rà soát từng giả định trước khi chốt.")
            self._verify_source_binding()
            self._verify_branch_reconciliation(self._branch_results[branch_id])
            spec = build_frozen_spec(self._snapshot, self._understand, self._branch_results[branch_id],
                planning_hash=self._planning["planningHash"], created_at=created_at, workbook=workbook,
                acknowledge_missing_control=acknowledge_missing_control, assumptions=self._planning["assumptions"],
                business_decisions=self._recorded_decisions(),
                decision_check={"verdict": check.get("verdict", "none"),
                                "acknowledged": check.get("verdict") == "unverifiable"
                                and acknowledge_unverified_decisions is True})
            self._frozen_spec, self._chosen_branch = spec, branch_id
            self._approval = None
            self._stage = "frozen"
            return {"stage": self._stage, "spec": deepcopy(spec), "chosenBranch": branch_id}

    def approve(self, approved_at, acknowledged, workbook, workbook_sources, *,
                expected_spec_fingerprint, expected_preview_hash, expected_result_digest):
        with self._lock:
            timestamp(approved_at)
            if self._write_attempted:
                raise InputError("AF_SPEC_STALE", "approval", "Quyền ghi đã dùng; không phát hành lại để thử lại.")
            if self._stage not in ("frozen", "approved") or acknowledged is not True:
                raise InputError("AF_APPROVAL_MISSING", "acknowledged", "Rà soát Spec và xác nhận duyệt tường minh.")
            branch = self._frozen_branch()
            self._check_reviewed_spec(expected_spec_fingerprint, expected_preview_hash, expected_result_digest)
            if workbook_identity(workbook) != self._frozen_spec["workbookIdentity"]:
                raise InputError("AF_SPEC_STALE", "workbookIdentity", "Workbook đã đổi.")
            self._verify_fresh_sources(workbook_sources)
            if self._approval is None:
                self._approval = issue_approval_v2(self._frozen_spec, branch["preview"], approved_at=approved_at)
            else:
                validate_approval_v2(self._approval, self._frozen_spec, branch["preview"])
            self._stage = "approved"
            return {"stage": self._stage, "approval": deepcopy(dict(self._approval)), "spec": deepcopy(self._frozen_spec)}

    def _check_reviewed_spec(self, fingerprint, preview_hash, digest):
        if (fingerprint != self._frozen_spec["fingerprint"] or preview_hash != self._frozen_spec["previewHash"]
                or digest != self._frozen_spec["resultDigest"]):
            raise InputError("AF_SPEC_STALE", "expectedSpecFingerprint", "Spec được rà soát không còn là revision hiện tại.")

    @_capture_apply_error_authority(may_prove_preconsume=True)
    def apply(self, workbook_base64, applied_at, workbook, workbook_sources, *,
              expected_spec_fingerprint, expected_preview_hash, expected_result_digest):
        with self._lock:
            self._guard_quality_repair_refresh()
            if self._write_attempted:
                raise InputError("AF_WRITE_PARTIAL", "apply", "Quyền ghi đã tiêu thụ; lần ghi trước ở trạng thái chưa biết hoặc đã ghi, không tự thử lại.")
            if self._stage != "approved" or self._approval is None:
                raise InputError("AF_APPROVAL_MISSING", "approval", "Duyệt Spec trước khi ghi.")
            timestamp(applied_at)
            branch = self._frozen_branch()
            self._check_reviewed_spec(expected_spec_fingerprint, expected_preview_hash, expected_result_digest)
            spec = self._frozen_spec
            if workbook_identity(workbook) != spec["workbookIdentity"]:
                raise InputError("AF_SPEC_STALE", "workbookIdentity", "Workbook đang mở đã đổi.")
            self._verify_fresh_sources(workbook_sources)
            validate_approval_v2(self._approval, spec, branch["preview"])
            try:
                if not isinstance(workbook_base64, str) or len(workbook_base64) > (MAX_PACKAGE_BYTES * 4 // 3 + 8):
                    raise ValueError()
                package = base64.b64decode(workbook_base64, validate=True)
                verify_values_only(package)
                _, parts = _package(package)
                sheets, _ = _metadata(parts)
                if any(sheet["name"].casefold() == spec["target"]["sheet"].casefold() for sheet in sheets):
                    raise InputError("AF_WRITE_PARTIAL", "target.sheet", "Sheet đích đã tồn tại; chưa tiêu thụ quyền ghi.")
            except (ValueError, TypeError):
                raise InputError("AF_WRITE_PARTIAL", "workbookBase64", "Package workbook không hợp lệ; chưa tiêu thụ quyền ghi.") from None
            # Construct all potentially failing response material before burning the capability.
            result = deepcopy(branch["result"])
            if (len(result["rows"]) + 1) * len(result["columns"]) > 400000:
                raise InputError("AF_WRITE_PARTIAL", "result", "Kết quả vượt giới hạn 400.000 ô ghi; chưa tiêu thụ quyền ghi.")
            marker = result_marker(spec)
            receipt = {"handoffId": "handoff_" + secrets.token_hex(16), "specFingerprint": spec["fingerprint"],
                "previewHash": spec["previewHash"], "resultDigest": spec["resultDigest"], "sheet": spec["target"]["sheet"],
                "marker": marker, "rowCount": len(result["rows"]), "columnCount": len(result["columns"])}
            consumed = consume_approval(self._approval)
            self._write_attempted, self._stage = True, "handoff"
            self._handoff = {"receiptBinding": receipt, "appliedAt": applied_at, "approval": consumed}
            return {"stage": self._stage, "result": {"columns": result["columns"], "rows": result["rows"],
                    "totalRows": len(result["rows"]), "truncated": False}, "marker": marker, "labels": deepcopy(spec["labels"]),
                "resultDigest": spec["resultDigest"], "receiptBinding": deepcopy(receipt),
                "apply": {"target": deepcopy(spec["target"]), "written": {"rowCount": 0, "columnCount": 0},
                    "approval": consumed, "workbookSaved": False, "status": "handoff-unverified"}}

    @_capture_apply_error_authority(may_prove_preconsume=False)
    def complete_apply(self, receipt, applied_at):
        with self._lock:
            if not self._write_attempted or self._handoff is None or self._stage != "handoff":
                raise InputError("AF_SPEC_STALE", "receipt", "Không có bàn giao đang chờ đọc lại.")
            timestamp(applied_at)
            expected = self._handoff["receiptBinding"]
            if not isinstance(receipt, dict) or set(receipt) != {*expected, "verified"} or receipt.get("verified") is not True or any(type(receipt.get(key)) is not type(value) or receipt.get(key) != value for key, value in expected.items()):
                self._stage = "partial"
                raise InputError("AF_WRITE_PARTIAL", "receipt", "Read-back không khớp; workbook có thể đã ghi một phần, không tự thử lại.")
            self._apply_receipt = {**deepcopy(receipt), "appliedAt": applied_at, "workbookSaved": False}
            self._stage = "applied"
            return {"stage": self._stage, "apply": {"target": deepcopy(self._frozen_spec["target"]),
                    "written": {"rowCount": expected["rowCount"], "columnCount": expected["columnCount"]},
                    "workbookSaved": False, "status": "readback-verified", "approval": deepcopy(self._handoff["approval"])}}

    def approval_consumed(self):
        with self._lock:
            return self._write_attempted

    def _verified_apply_receipt(self):
        if not self._write_attempted or self._apply_receipt is None or self._handoff is None or self._approval is None:
            return False
        expected = self._handoff["receiptBinding"]
        receipt = self._apply_receipt
        return (set(receipt) == {*expected, "verified", "appliedAt", "workbookSaved"}
                and receipt.get("verified") is True and receipt.get("workbookSaved") is False
                and all(type(receipt.get(key)) is type(value) and receipt.get(key) == value for key, value in expected.items())
                and approval_state(self._approval)["consumed"] is True)

    def _record_freshness(self):
        # Workbook rows cannot be checked by a server-side body{} request.
        if any(request["kind"] == "workbook" for request in self._ingest_requests):
            return detect_stale_v2(self._record)
        fresh = AssistantSessionStore()
        try:
            self._bind_fresh(fresh)
            fresh.ingest([{**deepcopy(request), "mode": "compute"} for request in self._ingest_requests])
            if fresh._snapshot is None:
                return detect_stale_v2(self._record, source_unavailable=True)
            return detect_stale_v2(self._record, current_snapshot_hash=fresh._snapshot["snapshotHash"])
        except (InputError, OSError, ValueError):
            return detect_stale_v2(self._record, source_unavailable=True)
        finally:
            fresh.close()

    def record(self):
        with self._lock:
            if self._stage not in ("applied", "recorded") or not self._verified_apply_receipt():
                raise InputError("AF_STAGE_INVALID", "stage", "Chỉ tạo Record sau ghi và đọc lại đầy đủ bằng đúng quyền đã dùng.")
            if self._record is None:
                branch = self._frozen_branch()
                delta = compute_v2_delta(branch["plan"], self._raw_tables, branch["result"])
                self._record = build_v2_record(self._snapshot, branch["plan"], branch, self._frozen_spec,
                    branch["reconciliation"], delta, self._apply_receipt["appliedAt"],
                    source_evidence={"prompt": self._planning["draftInputs"]["prompt"]})
                self._record_node = record_node(self._record, self._chosen_branch)
            elif record_hash_v2(self._record) != self._record["hash"]:
                raise InputError("AF_RECORD_INVALID", "record", "Record lưu trong phiên đã đổi.")
            self._stage = "recorded"
            return {"stage": self._stage, "recordId": self._record["id"], "recordHash": self._record["hash"],
                "node": deepcopy(self._record_node), "record": deepcopy(self._record),
                "staleCheck": self._record_freshness(), "workbookSaved": False}

    def state(self) -> dict:
        with self._lock:
            return {"stage": self._stage, "mode": self._mode,
                    "rootLabel": "Workbook" if self._workbook_only else self._root.name if self._root else None,
                    "snapshotHash": self._snapshot["snapshotHash"] if self._snapshot else None,
                    "understandHash": self._understand["understandHash"] if self._understand else None,
                    "modelView": deepcopy(self._model_view) if self._model_view else None,
                    "dataProfile": deepcopy(self._data_profile) if self._data_profile else None,
                    "dataModel": deepcopy(self._data_model) if self._data_model else None,
                    "problemScope": deepcopy(self._problem_scope),
                    "decisions": [{**item, "note": self._decisions.get(item["key"], {}).get("note")}
                                  for item in self._current_decisions()],
                    "powerBiHandoff": self._powerbi_handoff(),
                    "valueAccess": self._value_access,
                    "qualityAdvice": deepcopy(self._quality_advice),
                    "chosenBranch": self._chosen_branch, "recordHash": self._record["hash"] if self._record else None,
                    "recordId": self._record["id"] if self._record else None,
                    "record": deepcopy(self._record), "node": deepcopy(self._record_node),
                    "staleCheck": detect_stale_v2(self._record) if self._record else None,
                    "spec": deepcopy(self._frozen_spec),
                    "approval": deepcopy(dict(self._approval)) if self._approval is not None else None,
                    "approvalConsumed": self._write_attempted,
                    "handoffStatus": "readback-verified" if self._stage in ("applied", "recorded") and self._verified_apply_receipt() else "partial-unknown" if self._write_attempted else None,
                    "allBlocked": bool(self._branch_results) and not any(branch["reconciliation"]["selectable"] for branch in self._branch_results.values()),
                    "workbookSourceSelections": [{**{key: deepcopy(request["payload"].get(key)) for key in ("sheet", "name", "origin", "table")},
                        **({"alias": request["name"]} if request.get("name") is not None else {})}
                        for request in self._ingest_requests if request["kind"] == "workbook"],
                    "snapshot": deepcopy(self._snapshot),
                    "understand": deepcopy(self._understand), "questions": deepcopy(self._questions),
                    "sources": deepcopy(self._ingested["sources"]) if self._ingested else [],
                    "tables": deepcopy(self._snapshot["tables"]) if self._snapshot else [],
                    **{key: deepcopy(self._ingested[key]) if self._ingested else []
                       for key in ("csvOptions", "errors", "requiresRename", "warnings")},
                    "sampleInfo": [{"name": raw["name"], "mode": raw["mode"],
                                    "totalRows": raw["totalRows"], "rowCount": len(raw["rows"]),
                                    "sampleOrdinals": list(raw["sampleOrdinals"])} for raw in self._raw_tables],
                    "branches": self._public_branches() if self._branch_results else self._public_planning()["branches"],
                    "planningHash": self._planning["planningHash"] if self._planning else None,
                    "draftInputs": deepcopy(self._planning["draftInputs"]) if self._planning else None,
                    "planSummary": self._planning["summary"] if self._planning else None,
                    "planQuestions": deepcopy(self._planning["questions"]) if self._planning else [],
                    "planAssumptions": deepcopy(self._planning["assumptions"]) if self._planning else [],
                    "assumptionReviews": {str(index): verdict for index, verdict
                                          in sorted(self._assumption_reviews_now().items())},
                    "delta": deepcopy(self._delta),
                    "abIdentityPassed": ab_identity_passed(self._delta) if self._delta else None,
                    "engine": deepcopy(ENGINE) if self._branch_results else None}
