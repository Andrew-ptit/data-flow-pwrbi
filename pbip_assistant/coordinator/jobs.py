"""Session-pinned local background work, cancellation and bounded diagnostics."""
from __future__ import annotations

from copy import deepcopy
from dataclasses import dataclass, field
import secrets
from threading import Event, RLock, Thread, current_thread
from typing import Callable, Any

from pbip_assistant.errors import InputError
from pbip_assistant.coordinator.runtime import SessionManager, SessionJob

_KINDS = frozenset({"scan", "evidence", "dryrun", "pbi", "keys"})
_ERROR_CODES = frozenset({"LD_SOURCE_OUTSIDE", "LD_SOURCE_UNSUPPORTED", "LD_SOURCE_LIMIT",
                         "LD_SOURCE_UNREADABLE", "LD_SOURCE_CHANGED", "LD_DECODE_FAILED"})
_COUNTERS = ("fileIndex", "fileCount", "rowsRead", "bytesRead", "bytesTotal")


def _error(code: str) -> InputError:
    return InputError(code, "job", {"LD_SCAN_BUSY": "A local source job is still active",
                                   "LD_JOB_UNKNOWN": "Unknown job for this session",
                                   "LD_JOB_NOT_DONE": "The job has no completed result"}[code])


def _file_name(value) -> str | None:
    if not isinstance(value, str) or not value or len(value) > 255:
        return None
    if any(char in value for char in "/\\:") or any(ord(char) < 32 for char in value):
        return None
    return value


class JobCancelled(Exception):
    """Control flow only; never exposed as a source error."""


@dataclass
class _Job:
    job_id: str
    kind: str
    lease: SessionJob
    state: str = "queued"
    progress: dict = field(default_factory=lambda: {"currentFile": None, "fileIndex": 0,
                          "fileCount": 0, "rowsRead": 0, "bytesRead": 0, "bytesTotal": 0})
    cancel_event: Event = field(default_factory=Event)
    finished: Event = field(default_factory=Event)
    result: Any = None
    error: dict | None = None
    thread: Thread | None = None


class JobContext:
    """Worker interface: publish counters and check cancellation at checkpoints."""

    def __init__(self, registry: JobRegistry, job: _Job):
        self._registry, self._job = registry, job

    def check_cancelled(self) -> None:
        if self._job.cancel_event.is_set():
            raise JobCancelled()

    @property
    def cancelled(self) -> bool:
        return self._job.cancel_event.is_set()

    def update(self, **progress) -> None:
        self.check_cancelled()
        if set(progress) - {"currentFile", *_COUNTERS}:
            raise ValueError("Unsupported job progress field")
        if "currentFile" in progress and progress["currentFile"] is not None and _file_name(progress["currentFile"]) is None:
            raise ValueError("Job progress requires a file name only")
        if any(type(value) is not int or value < 0 for key, value in progress.items() if key in _COUNTERS):
            raise ValueError("Job progress counters must be nonnegative integers")
        with self._registry._lock:
            self.check_cancelled()
            for key in _COUNTERS:
                if key in progress and progress[key] < self._job.progress[key]:
                    raise ValueError("Job progress must not decrease")
            self._job.progress.update(progress)


class JobRegistry:
    def __init__(self, sessions: SessionManager):
        self._sessions = sessions
        self._lock = RLock()
        self._jobs: dict[str, dict[str, _Job]] = {}
        self._closing_sessions: set[str] = set()
        self._closed = False

    def start(self, token: str, worker: Callable[[JobContext], Any], *, kind: str = "scan") -> str:
        return self._start(token, worker, kind).job_id

    def start_and_wait(self, token: str, worker: Callable[[JobContext], Any], *,
                       kind: str, poll_seconds: float = 1.0) -> dict:
        """Start a job and wait for it on the job object created here.

        Unlike ``start`` followed by ``wait``, no registry lookup separates
        the two, so a later job of the same kind replacing this one (possible
        as soon as it has finished) cannot turn its outcome into
        ``LD_JOB_UNKNOWN``.  Same exclusivity and errors as ``start``."""
        job = self._start(token, worker, kind)
        return self._await(token, job, poll_seconds)

    def _start(self, token: str, worker, kind: str) -> _Job:
        if kind not in _KINDS:
            raise ValueError("Unsupported job kind")
        lease = self._sessions.begin_job(token)
        try:
            with self._lock:
                if self._closed or lease.session_id in self._closing_sessions:
                    raise _error("LD_JOB_UNKNOWN")
                jobs = self._jobs.setdefault(lease.session_id, {})
                if any(not job.finished.is_set() for job in jobs.values()):
                    raise _error("LD_SCAN_BUSY")
                for job_id, previous in list(jobs.items()):
                    if previous.kind == kind:
                        del jobs[job_id]
                job = _Job("job_" + secrets.token_hex(16), kind, lease)
                jobs[job.job_id] = job
                job.thread = Thread(target=self._run, args=(job, worker), name="large-source-job", daemon=True)
                try:
                    job.thread.start()
                except BaseException:
                    del jobs[job.job_id]
                    raise
                return job
        except BaseException:
            lease.release()
            raise

    def _run(self, job: _Job, worker) -> None:
        try:
            with self._lock:
                if job.cancel_event.is_set():
                    raise JobCancelled()
                job.state = "running"
            result = worker(JobContext(self, job))
            with self._lock:
                if job.cancel_event.is_set():
                    raise JobCancelled()
                job.result = result
                job.state = "done"
        except JobCancelled:
            with self._lock:
                job.state, job.result, job.error = "cancelled", None, None
        except BaseException as exc:
            with self._lock:
                job.result = None
                if job.cancel_event.is_set():
                    job.state, job.error = "cancelled", None
                else:
                    code = getattr(exc, "code", None)
                    row = getattr(exc, "row_number", None)
                    job.state = "failed"
                    job.error = {"code": code if code in _ERROR_CODES else "LD_SOURCE_UNREADABLE",
                                 "fileName": _file_name(getattr(exc, "file_name", None)),
                                 "rowNumber": row if type(row) is int and row >= 0 else None}
        finally:
            # Releasing can synchronously call app session invalidation. Never
            # hold the registry lock or join this worker in that callback.
            try:
                job.lease.release()
            finally:
                job.finished.set()
                with self._lock:
                    session_id = job.lease.session_id
                    if session_id in self._closing_sessions:
                        self._jobs.pop(session_id, None)

    def _owned(self, session_id: str, job_id: str) -> _Job:
        job = self._jobs.get(session_id, {}).get(job_id)
        if job is None or session_id in self._closing_sessions:
            raise _error("LD_JOB_UNKNOWN")
        return job

    def status(self, token: str, job_id: str) -> dict:
        # Authentication can invoke app cleanup; do it outside the registry lock.
        session_id = self._sessions.authenticate(token, touch=False).session_id
        with self._lock:
            job = self._owned(session_id, job_id)
            result = {"jobId": job.job_id, "kind": job.kind, "state": job.state, **job.progress}
            if job.error is not None:
                result["error"] = dict(job.error)
            return result

    def wait(self, token: str, job_id: str, *, poll_seconds: float = 1.0) -> dict:
        """Block until the job has finished and its lease is released; return
        its final status with ``result`` (a copy) when done.

        Ownership is checked once; the job object found then is held for the
        whole wait and never looked up again, so a later job of the same kind
        replacing it in the registry cannot turn its outcome into
        ``LD_JOB_UNKNOWN``."""
        session_id = self._sessions.authenticate(token, touch=False).session_id
        with self._lock:
            job = self._owned(session_id, job_id)
        return self._await(token, job, poll_seconds)

    def _await(self, token: str, job: _Job, poll_seconds: float) -> dict:
        """Wait on a held job.  Every ``poll_seconds`` the session is
        re-authenticated (expiry/close end the wait) and the closing
        tombstone is checked; the registry lock is never held while blocking.
        A closed session never receives the outcome."""
        owner = job.lease.session_id
        while True:
            session_id = self._sessions.authenticate(token, touch=False).session_id
            with self._lock:
                if session_id != owner or self._closed or owner in self._closing_sessions:
                    raise _error("LD_JOB_UNKNOWN")
            if not job.finished.wait(poll_seconds):
                continue
            with self._lock:
                if self._closed or owner in self._closing_sessions:
                    raise _error("LD_JOB_UNKNOWN")
                status = {"jobId": job.job_id, "kind": job.kind,
                          "state": job.state, **job.progress}
                if job.error is not None:
                    status["error"] = dict(job.error)
                if job.state == "done":
                    status["result"] = deepcopy(job.result)
                return status

    def result(self, token: str, job_id: str):
        session_id = self._sessions.authenticate(token, touch=False).session_id
        with self._lock:
            job = self._owned(session_id, job_id)
            if job.state != "done":
                raise _error("LD_JOB_NOT_DONE")
            return deepcopy(job.result)

    def cancel(self, token: str, job_id: str) -> dict:
        session_id = self._sessions.authenticate(token, touch=False).session_id
        with self._lock:
            job = self._owned(session_id, job_id)
            if job.state in {"queued", "running"}:
                job.cancel_event.set()
                job.state, job.result, job.error = "cancelled", None, None
            return {"state": job.state}

    def closing(self, session_id: str) -> bool:
        """True once ``close_session`` ran for this session (durable tombstone)."""
        with self._lock:
            return self._closed or session_id in self._closing_sessions

    def close_session(self, session_id: str) -> None:
        with self._lock:
            jobs = self._jobs.get(session_id, {})
            # Keep a durable tombstone even if a start has acquired its lease
            # but has not registered yet. Session IDs are never reused.
            self._closing_sessions.add(session_id)
            for job in jobs.values():
                job.cancel_event.set()
                job.result = None
            if all(job.finished.is_set() for job in jobs.values()):
                self._jobs.pop(session_id, None)

    def close(self) -> None:
        with self._lock:
            self._closed = True
            jobs = [job for session in self._jobs.values() for job in session.values()]
            for session_id in list(self._jobs):
                self.close_session(session_id)
        # Cooperative workers remain pinned until they exit. Do not pretend an
        # uncooperative worker stopped, or release its SessionJob prematurely.
        for job in jobs:
            if job.thread is not None and job.thread is not current_thread():
                job.thread.join(timeout=1)
