"""Local hidden stdio read bridge and normal HTTP transport; no new server."""
import hashlib
from pathlib import Path
import queue
import subprocess
import threading
import urllib.error
import urllib.parse
import urllib.request
import uuid

from .contracts import BRIDGE, canonical, need, strict

RUNTIME = ".bounded/mas_product_integrated_closure_r1/product_runtime_r1"
API = "http://127.0.0.1:44919/api/current-design"


PRODUCT_ENVIRONMENT_PIN = {'relative_path': '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/standalone_runtime_r1/runtime_environment.py', 'bytes': 23914, 'sha256': "9f97f04119ad5f84a40ff733a8c30a61235ef5f8c7d0722ea7fdd7ab1d3629c2"}


class _ProductEnvironment:
    """Retain the qualified product environment Source for this child lifetime."""
    def __init__(self, root, source_guard):
        import ast
        import os
        import stat
        self.guard, self.stream, self.closed = source_guard, None, False
        self.path = Path(root) / PRODUCT_ENVIRONMENT_PIN["relative_path"]
        self.here = self.path.parent
        try:
            for member in (self.path, *self.path.parents):
                info = member.lstat()
                need(not member.is_symlink() and not getattr(info, "st_file_attributes", 0) & 0x400,
                     "CLIENT_PRODUCT_ENVIRONMENT_REPARSE_REFUSED")
            before = self.path.lstat()
            need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1,
                 "CLIENT_PRODUCT_ENVIRONMENT_SINGLE_HARDLINK_REQUIRED")
            self.stream = self.path.open("rb")
            self.raw = self.stream.read()
            self.signature = lambda item: (item.st_dev, item.st_ino, item.st_nlink, item.st_size, item.st_mtime_ns)
            self.before = self.signature(before)
            need(len(self.raw) == PRODUCT_ENVIRONMENT_PIN["bytes"] and
                 hashlib.sha256(self.raw).hexdigest() == PRODUCT_ENVIRONMENT_PIN["sha256"],
                 "CLIENT_PRODUCT_ENVIRONMENT_EXACT_SOURCE_REQUIRED")
            syntax = ast.parse(self.raw, filename=str(self.path))
            names = ("need", "forbidden_origin", "process_environment")
            declarations = [node for node in syntax.body if isinstance(node, ast.FunctionDef) and node.name in names]
            need(tuple(node.name for node in declarations) == names,
                 "CLIENT_PRODUCT_ENVIRONMENT_PURE_API_REQUIRED")
            self.namespace = {"os": os, "Path": Path, "HERE": self.here,
                "NODE": self.here / "node-v24.16.0-win-x64/node.exe",
                "GIT": self.here / "mingit-2.54.0-64-bit/cmd/git.exe"}
            exec(compile(ast.Module(body=declarations, type_ignores=[]), str(self.path), "exec",
                         dont_inherit=True), self.namespace)
            self.functions = {name: self.namespace[name] for name in names}
            self.codes = {name: function.__code__ for name, function in self.functions.items()}
            self.constants = {name: self.namespace[name] for name in ("os", "Path", "HERE", "NODE", "GIT")}
            self.replay()
        except BaseException:
            self.close()
            raise

    def replay(self):
        import os
        need(not self.closed, "CLIENT_PRODUCT_ENVIRONMENT_CLOSED")
        self.guard()
        need(self.before == self.signature(os.fstat(self.stream.fileno())) == self.signature(self.path.lstat()),
             "CLIENT_PRODUCT_ENVIRONMENT_RETAINED_SOURCE_CHANGED")
        self.stream.seek(0)
        need(self.stream.read() == self.raw, "CLIENT_PRODUCT_ENVIRONMENT_ORIGINAL_BYTES_CHANGED")
        need(all(self.namespace[name] is function and function.__code__ is self.codes[name]
                 for name, function in self.functions.items()) and
             all(self.namespace[name] == value for name, value in self.constants.items()),
             "CLIENT_PRODUCT_ENVIRONMENT_LOADED_API_CHANGED")

    def process_environment(self):
        self.replay()
        result, removed = self.functions["process_environment"]()
        need(not self.functions["forbidden_origin"](result["PATH"]),
             "CLIENT_PRODUCT_ENVIRONMENT_EXTERNAL_PATH_REFUSED")
        return result, removed

    def close(self):
        if self.stream is not None:
            self.stream.close()
            self.stream = None
        self.closed = True


class CommonReadBridge:
    def __init__(self, root, script_pin, source_guard, output_directory):
        self.guard, self.closed = source_guard, False
        self.root, self.catalog = Path(root), None
        self.guard()
        self.product_environment = _ProductEnvironment(self.root, self.guard)
        try:
            executable = self.product_environment.here / "venv/Scripts/python.exe"
            need(executable.is_file(), "CLIENT_FIXED_PRODUCT_PRIVATE_PYTHON_313_MISSING")
            child_environment, self.removed_environment_variables = self.product_environment.process_environment()
            self.stderr_path = Path(output_directory) / ("bridge-" + uuid.uuid4().hex + ".log")
            self.stderr_stream = self.stderr_path.open("xb")
            self.process = subprocess.Popen([str(executable), "-I", "-B", "-X", "utf8",
                str(self.root / script_pin["relative_path"]), "--stdio", "--source-sha", script_pin["sha256"]],
                cwd=str(self.root), stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                stderr=self.stderr_stream, text=True, encoding="utf-8", bufsize=1, env=child_environment,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        except BaseException:
            if getattr(self, "stderr_stream", None) is not None:
                self.stderr_stream.close()
            self.product_environment.close()
            raise
        self._request_lock = threading.RLock()
        self._pending_request, self._stdin_closed = None, False
        self._supervised_process = self.process
        self.lines = queue.Queue()
        def receive():
            try:
                for line in self.process.stdout:
                    self.lines.put(line)
            finally:
                self.lines.put(None)
        self.reader_thread = threading.Thread(target=receive, daemon=True)
        self.reader_thread.start()

    def pending_request(self):
        """Read only this original supervisor; not a restart/durable query."""
        with self._request_lock:
            need(self.process is self._supervised_process,
                 "CLIENT_ORIGINAL_READ_BRIDGE_SUPERVISOR_CHANGED")
            pending = self._pending_request
            if pending is None:
                return None
            return {"request_id": pending["request_id"], "operation": pending["operation"],
                "status": "response_protocol_rejected" if pending.get("protocol_failure") else
                    ("original_response_received" if pending.get("response") is not None else "waiting_for_original_response"),
                "original_child_pid": self.process.pid, "observed_exit_code": self.process.poll(),
                "stdin_EOF_sent": self._stdin_closed, "client_resources_closed": self.closed,
                "stderr_path": str(self.stderr_path), "new_request_sent": False}

    def _wait_pending(self):
        pending = self._pending_request
        need(pending is not None, "CLIENT_READ_BRIDGE_NO_PENDING_REQUEST")
        need(not pending.get("protocol_failure"), pending.get("protocol_failure"))
        result = pending.get("response")
        if result is None:
            try:
                line = self.lines.get(timeout=45)
            except queue.Empty as error:
                raise ValueError("CLIENT_READ_BRIDGE_RESPONSE_TIMEOUT_PROCESS_NOT_KILLED"
                    + ":request_id=" + pending["request_id"] + ":operation=" + pending["operation"]) from error
            try:
                need(line is not None, "CLIENT_READ_BRIDGE_EXITED_SEE_LOCAL_LOG:" + str(self.stderr_path))
                result = strict(line.encode("utf-8"))
                need(result.get("schema_version") == BRIDGE and result.get("request_id") == pending["request_id"],
                     "CLIENT_STDIO_RESPONSE_IDENTITY_MISMATCH")
            except Exception as error:
                pending["protocol_failure"] = str(error)
                raise
            pending["response"] = result
        self.guard()
        self.product_environment.replay()
        self._pending_request = None
        need(result.get("status") == "available", result.get("reason", "CLIENT_READ_UNAVAILABLE"))
        return result["value"]

    def wait_pending(self, request_id):
        """One finite wait for the same original ID; never send a new request."""
        with self._request_lock:
            need(not self.closed and self.process is self._supervised_process,
                 "CLIENT_ORIGINAL_READ_BRIDGE_SUPERVISOR_CHANGED")
            need(self._pending_request is not None and self._pending_request["request_id"] == request_id,
                 "CLIENT_READ_BRIDGE_EXACT_PENDING_REQUEST_ID_REQUIRED")
            self.guard()
            self.product_environment.replay()
            return self._wait_pending()

    def request(self, operation, **fields):
        with self._request_lock:
            need(not self.closed, "CLIENT_READ_BRIDGE_NOT_RUNNING")
            need(self.process is self._supervised_process,
                 "CLIENT_ORIGINAL_READ_BRIDGE_SUPERVISOR_CHANGED")
            self.guard()
            self.product_environment.replay()
            request_key = canonical({"schema_version": BRIDGE, "operation": operation, **fields})
            if self._pending_request is not None:
                need(self._pending_request["request_key"] == request_key,
                     "CLIENT_READ_BRIDGE_DIFFERENT_REQUEST_WHILE_PENDING:" + self._pending_request["request_id"])
            else:
                need(not self._stdin_closed and self.process.poll() is None, "CLIENT_READ_BRIDGE_NOT_RUNNING")
                request_id = uuid.uuid4().hex
                value = {"schema_version": BRIDGE, "operation": operation, **fields, "request_id": request_id}
                # Record before the write: even a partial write is never resent.
                self._pending_request = {"request_id": request_id, "operation": operation,
                    "request_key": request_key, "response": None}
                self.process.stdin.write(canonical(value).decode("utf-8") + "\n")
                self.process.stdin.flush()
            return self._wait_pending()

    def describe(self):
        return self.request("describe")

    def open(self, descriptor):
        self.catalog = self.request("open", package_id=descriptor["base_binding"]["package_id"],
            expected_base_sha256=descriptor["base_identity_sha256"])
        return self.catalog

    def replay(self):
        need(self.catalog is not None, "CLIENT_SELECT_EXPLICIT_ADMITTED_PACKAGE_FIRST")
        return self.request("replay", expected_catalog_sha256=self.catalog["catalog_sha256"])

    def close(self):
        with self._request_lock:
            need(self.process is self._supervised_process,
                 "CLIENT_ORIGINAL_READ_BRIDGE_SUPERVISOR_CHANGED")
            if self.closed:
                return {"normal_read_session_closed": self.process.poll() == 0}
            failure = None
            try:
                if self._pending_request is not None:
                    try:
                        self.wait_pending(self._pending_request["request_id"])
                    except Exception as error:
                        failure = error
                if self._pending_request is None and not self._stdin_closed and self.process.poll() is None:
                    try:
                        self.request("close")
                    except Exception as error:
                        failure = failure or error
                # A pending original reply must never be followed by a second
                # request. EOF still selects the original server's finally path.
                if not self._stdin_closed:
                    try:
                        self.process.stdin.close()
                    finally:
                        self._stdin_closed = True
                self.process.wait(timeout=10)
                need(self.process.returncode == 0, "CLIENT_READ_BRIDGE_NORMAL_EXIT_FAILED")
            except Exception as error:
                failure = failure or error  # no kill/terminate; keep unknown
            finally:
                if self.process.poll() is not None:
                    receiver = getattr(self, "reader_thread", None)
                    if receiver is not None:
                        receiver.join(timeout=1)
                    if receiver is not None and receiver.is_alive():
                        failure = failure or ValueError("CLIENT_READ_BRIDGE_READER_CLOSE_INCOMPLETE")
                    else:
                        release_failed = False
                        for resource in (self.process.stdout, self.stderr_stream, self.product_environment):
                            if resource is not None:
                                try:
                                    resource.close()
                                except Exception as error:
                                    release_failed = True
                                    failure = failure or error
                        self.closed = not release_failed
                # If the original process is still running, its reader, stderr
                # and retained environment stay owned by this same instance.
            if failure is not None:
                raise failure
            return {"normal_read_session_closed": True}


def _http(method, suffix="", *, raw=None, value=None):
    need(not (raw is not None and value is not None), "CLIENT_HTTP_SINGLE_BODY_ONLY")
    if value is not None:
        raw = canonical(value)
    request = urllib.request.Request(API + suffix, data=raw, method=method,
        headers={"Content-Type": "application/json", "Accept": "application/json"})
    try:
        with urllib.request.urlopen(request, timeout=50) as response:
            payload = response.read()
    except urllib.error.HTTPError as error:
        payload = error.read()
        try:
            detail = strict(payload)
        except Exception:
            raise ValueError("CLIENT_NORMAL_API_HTTP_" + str(error.code)) from error
        raise ValueError("CLIENT_NORMAL_API_HTTP_" + str(error.code) + ":" + str(detail)) from error
    except urllib.error.URLError as error:
        raise ValueError("CLIENT_NORMAL_API_UNAVAILABLE:" + str(error.reason)) from error
    return strict(payload)


def prepare_and_execute(capture_raw, wall_uid, *, request_id):
    # A real native capture is posted unchanged. Source/package/qualification
    # are selected and checked by the normal owner, never passed as UI flags.
    prepared = _http("POST", "/capture", raw=capture_raw)
    preparation = prepared.get("preparation")
    need(type(preparation) is dict and preparation.get("preparation_sha256"),
         prepared.get("reason", "CLIENT_OWNER_PREPARATION_UNAVAILABLE"))
    observed = strict(prepared["capture_raw_utf8"].encode("utf-8"))
    need(observed["observation"]["wall"]["unique_id"] == wall_uid and
         prepared["capture_pin"] == {"bytes": len(capture_raw), "sha256": hashlib.sha256(capture_raw).hexdigest()},
         "CLIENT_NORMAL_PREPARATION_CAPTURE_OR_WALL_MISMATCH")
    result = _http("POST", "/execute", value={"request_id": request_id, "wall_unique_id": wall_uid,
        "expected_preparation_sha256": preparation["preparation_sha256"]})
    return result


def read_wall(wall_uid):
    return _http("GET", "?" + urllib.parse.urlencode({"wall_unique_id": wall_uid}))


def read_collection():
    return _http("GET", "/collection")


def freeze_result(wall_uid, expected_result_sha256, *, request_id):
    return _http("POST", "/freeze", value={"request_id": request_id, "wall_unique_id": wall_uid,
        "expected_current_design_result_sha256": expected_result_sha256})
