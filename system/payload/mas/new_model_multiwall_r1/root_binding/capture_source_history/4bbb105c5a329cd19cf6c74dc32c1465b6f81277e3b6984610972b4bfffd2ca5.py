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
API = "http://127.0.0.1:54919/api/current-design"


class CommonReadBridge:
    def __init__(self, root, script_pin, source_guard, output_directory):
        self.guard, self.closed = source_guard, False
        self.root, self.catalog = Path(root), None
        self.guard()
        executable = self.root / RUNTIME / "python_runtime/Scripts/python.exe"
        need(executable.is_file(), "CLIENT_FIXED_LOCAL_PYTHON_313_MISSING")
        self.stderr_path = Path(output_directory) / ("bridge-" + uuid.uuid4().hex + ".log")
        self.stderr_stream = self.stderr_path.open("xb")
        self.process = subprocess.Popen([str(executable), "-B", "-X", "utf8",
            str(self.root / script_pin["relative_path"]), "--stdio", "--source-sha", script_pin["sha256"]],
            cwd=str(self.root), stdin=subprocess.PIPE, stdout=subprocess.PIPE,
            stderr=self.stderr_stream, text=True, encoding="utf-8", bufsize=1,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        self.lines = queue.Queue()
        def receive():
            try:
                for line in self.process.stdout:
                    self.lines.put(line)
            finally:
                self.lines.put(None)
        self.reader_thread = threading.Thread(target=receive, daemon=True)
        self.reader_thread.start()

    def request(self, operation, **fields):
        need(not self.closed and self.process.poll() is None, "CLIENT_READ_BRIDGE_NOT_RUNNING")
        self.guard()
        request_id = uuid.uuid4().hex
        value = {"schema_version": BRIDGE, "operation": operation, "request_id": request_id, **fields}
        self.process.stdin.write(canonical(value).decode("utf-8") + "\n")
        self.process.stdin.flush()
        try:
            line = self.lines.get(timeout=45)
        except queue.Empty as error:
            raise ValueError("CLIENT_READ_BRIDGE_RESPONSE_TIMEOUT_PROCESS_NOT_KILLED") from error
        need(line is not None, "CLIENT_READ_BRIDGE_EXITED_SEE_LOCAL_LOG:" + str(self.stderr_path))
        result = strict(line.encode("utf-8"))
        need(result.get("schema_version") == BRIDGE and result.get("request_id") == request_id,
             "CLIENT_STDIO_RESPONSE_IDENTITY_MISMATCH")
        self.guard()
        need(result.get("status") == "available", result.get("reason", "CLIENT_READ_UNAVAILABLE"))
        return result["value"]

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
        if self.closed:
            return {"normal_read_session_closed": self.process.poll() == 0}
        failure = None
        try:
            if self.process.poll() is None:
                try:
                    self.request("close")
                except Exception as error:
                    failure = error
                finally:
                    # EOF is also a normal shutdown path if the close reply
                    # itself failed. Never strand the reader on an open pipe.
                    self.process.stdin.close()
            self.process.wait(timeout=10)
            need(self.process.returncode == 0, "CLIENT_READ_BRIDGE_NORMAL_EXIT_FAILED")
        except Exception as error:
            failure = failure or error  # no kill/terminate; report incomplete close
        finally:
            self.closed = True
            if self.process.poll() is not None:
                receiver = getattr(self, "reader_thread", None)
                if receiver is not None:
                    receiver.join(timeout=1)
                if self.process.stdout is not None:
                    self.process.stdout.close()
            self.stderr_stream.close()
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
