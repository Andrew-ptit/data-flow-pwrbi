"""JSON-RPC 2.0 client over the stdio of an MCP server subprocess.

One message per line on both directions.  A reader thread parses stdout
lines and matches responses by ``id``; a second thread drains stderr so a
chatty server cannot block.  Every call has a timeout
(``LD_PBI_MCP_TIMEOUT``); a server that cannot be started raises
``LD_PBI_MCP_MISSING``.  The child is closed on every exit path: stdin is
closed, the process gets a short grace period, then ``terminate``, then
``kill``.  Usable as a context manager.
"""
import json
import subprocess
import threading


class LiveError(Exception):
    """Live-integration failure carrying a stable ``code``."""

    def __init__(self, code: str, detail: str = "") -> None:
        super().__init__(detail or code)
        self.code = code
        self.detail = detail


class McpClient:
    def __init__(self, argv, timeout: float = 30.0) -> None:
        try:
            self.process = subprocess.Popen(
                list(argv), stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                stderr=subprocess.PIPE)
        except OSError as exc:
            raise LiveError("LD_PBI_MCP_MISSING",
                            f"cannot start MCP command: {type(exc).__name__}")
        self.timeout = timeout
        self._next_id = 0
        self._responses: dict = {}
        self._dead = False
        self._cond = threading.Condition()
        self._reader = threading.Thread(target=self._read_stdout,
                                        name="mcp-stdout", daemon=True)
        self._reader.start()
        self._drain = threading.Thread(target=self._read_stderr,
                                       name="mcp-stderr", daemon=True)
        self._drain.start()

    # -- plumbing -------------------------------------------------------------

    def _read_stdout(self) -> None:
        try:
            for raw in self.process.stdout:
                try:
                    message = json.loads(raw.decode("utf-8"))
                except (UnicodeDecodeError, ValueError):
                    continue
                if "id" in message:
                    with self._cond:
                        self._responses[message["id"]] = message
                        self._cond.notify_all()
        finally:
            with self._cond:
                self._dead = True
                self._cond.notify_all()

    def _read_stderr(self) -> None:
        for _raw in self.process.stderr:
            pass

    # -- requests -------------------------------------------------------------

    def request(self, method: str, params: dict | None = None,
                timeout: float | None = None) -> dict:
        """Send one JSON-RPC request; return the whole response object."""
        if self._dead or self.process.poll() is not None:
            raise LiveError("LD_PBI_MCP_TIMEOUT", "MCP process is gone")
        with self._cond:
            self._next_id += 1
            req_id = self._next_id
        line = json.dumps({"jsonrpc": "2.0", "id": req_id, "method": method,
                           "params": params or {}}, ensure_ascii=False)
        try:
            self.process.stdin.write(line.encode("utf-8") + b"\n")
            self.process.stdin.flush()
        except OSError:
            raise LiveError("LD_PBI_MCP_TIMEOUT", "MCP stdin is closed")
        deadline = self.timeout if timeout is None else timeout
        with self._cond:
            got = self._cond.wait_for(
                lambda: req_id in self._responses or self._dead, deadline)
        if not got or req_id not in self._responses:
            raise LiveError("LD_PBI_MCP_TIMEOUT",
                            f"no MCP reply within {deadline}s")
        with self._cond:
            return self._responses.pop(req_id)

    def call_result(self, method: str, params: dict | None = None,
                    timeout: float | None = None) -> dict:
        """Like :meth:`request` but returns ``result`` or raises the error."""
        response = self.request(method, params, timeout)
        if "error" in response:
            raise LiveError("LD_PBI_MCP_ERROR",
                            json.dumps(response["error"])[:200])
        return response.get("result") or {}

    # -- lifecycle ------------------------------------------------------------

    def close(self) -> None:
        proc = self.process
        try:
            if proc.stdin is not None:
                proc.stdin.close()
        except OSError:
            pass
        try:
            proc.wait(timeout=2)
        except subprocess.TimeoutExpired:
            proc.terminate()
            try:
                proc.wait(timeout=1)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait(timeout=2)

    def __enter__(self):
        return self

    def __exit__(self, *_exc) -> None:
        self.close()
