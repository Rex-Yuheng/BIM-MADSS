"""Local process supervision. No Store imports, SQL or PID adoption.

Only retained Popen objects and their owned stdin are eligible for normal stop.
An OS observation failure is unknown, never evidence that a listener has died.
"""
from __future__ import annotations

from contextlib import ExitStack, contextmanager, redirect_stderr, redirect_stdout
import ctypes
import hashlib
import io
import json
import os
from pathlib import Path
import queue
import re
import secrets
import shutil
import socket
import stat
import subprocess
import threading
import time
import uuid
from dataclasses import dataclass, replace
from datetime import datetime, timedelta, timezone
from http.client import HTTPException
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.error import HTTPError
from urllib.request import (HTTPDefaultErrorHandler, HTTPErrorProcessor, HTTPHandler,
                            HTTPRedirectHandler, OpenerDirector, ProxyHandler, Request)

if __package__:
    from . import project_clients
    from .process_identity import (classify_runtime_process, inspect_process_conflicts,
        launch_entry, missing_identity_fields, parse_command_line)
else:
    import project_clients
    from process_identity import (classify_runtime_process, inspect_process_conflicts,
        launch_entry, missing_identity_fields, parse_command_line)


SCHEMA = "mas-local-standalone-supervisor/1.0"
def pwsh_executable():
    configured = os.environ.get("MAS_PWSH_EXE") or shutil.which("pwsh.exe")
    path = Path(configured or "C:/Program Files/PowerShell/7/pwsh.exe")
    if not path.is_absolute() or path.name.lower() != "pwsh.exe" or not path.is_file():
        raise ValueError("STABLE_POWERSHELL_7_EXECUTABLE_REQUIRED")
    return str(path)
MAX_RESPONSE = 5 * 1024 * 1024
DIAGNOSTIC_FILE_BYTES = 32 * 1024 * 1024
DIAGNOSTIC_TOTAL_BYTES = 512 * 1024 * 1024
DIAGNOSTIC_AGE_SECONDS = 14 * 24 * 60 * 60
DIAGNOSTIC_LAUNCH_ENV = "MAS_ORIGINAL_SUPERVISOR_DIAGNOSTIC_ID"
STARTUP_OBSERVATION_ENV = "MAS_ORIGINAL_SUPERVISOR_STARTUP_OBSERVATION"
STARTUP_ATTEMPT = "mas-original-supervisor-startup-attempt/1.0"
_DIAGNOSTIC_NAME = re.compile(r"(?:owner|api|web|supervisor)\.[a-f0-9]{32}\.(?:stdout|stderr)\.[0-9]{6}\.log")
_DIAGNOSTIC_CHUNK = 64 * 1024
_supervisor_diagnostic_files = None


class Refused(RuntimeError):
    pass


def need(condition, reason):
    if not condition:
        raise Refused(reason)


def canonical(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False,
                      allow_nan=False, separators=(",", ":")).encode("utf-8")


def document(raw):
    def pairs(items):
        value = {}
        for key, item in items:
            need(key not in value, "DUPLICATE_JSON_KEY")
            value[key] = item
        return value
    return json.loads(raw, object_pairs_hook=pairs,
                      parse_constant=lambda _: (_ for _ in ()).throw(Refused("FINITE_JSON_REQUIRED")))


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def hidden_flags():
    return subprocess.CREATE_NO_WINDOW | subprocess.CREATE_NEW_PROCESS_GROUP if os.name == "nt" else 0


def _birth_from_handle(handle):
    """Read birth from the original live handle, without reopening a PID."""
    from ctypes import wintypes
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.GetProcessTimes.argtypes = (wintypes.HANDLE, *([ctypes.POINTER(wintypes.FILETIME)] * 4))
    kernel.GetProcessTimes.restype = wintypes.BOOL
    values = [wintypes.FILETIME() for _ in range(4)]
    if not kernel.GetProcessTimes(handle, *(ctypes.byref(value) for value in values)):
        raise OSError(ctypes.get_last_error(), "ORIGINAL_PROCESS_HANDLE_BIRTH_UNOBSERVED")
    ticks = (values[0].dwHighDateTime << 32) | values[0].dwLowDateTime
    seconds, fraction = divmod(ticks, 10_000_000)
    instant = datetime(1601, 1, 1, tzinfo=timezone.utc) + timedelta(seconds=seconds)
    return instant.strftime("%Y-%m-%dT%H:%M:%S") + f".{fraction:07d}+00:00"


def _image_from_handle(handle):
    """Observe the executable through the same original Windows handle."""
    from ctypes import wintypes
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.QueryFullProcessImageNameW.argtypes = (wintypes.HANDLE, wintypes.DWORD, wintypes.LPWSTR, ctypes.POINTER(wintypes.DWORD))
    kernel.QueryFullProcessImageNameW.restype = wintypes.BOOL
    size = wintypes.DWORD(32768)
    value = ctypes.create_unicode_buffer(size.value)
    if not kernel.QueryFullProcessImageNameW(handle, 0, value, ctypes.byref(size)):
        raise OSError(ctypes.get_last_error(), "ORIGINAL_PROCESS_HANDLE_IMAGE_UNOBSERVED")
    return value.value


def _web_transport_deadline_ms(environment):
    value = environment.get("MAS_WEB_TRANSPORT_CLOSE_TIMEOUT_MS", "15000")
    need(type(value) is str and len(value) <= 10 and value.isascii() and value.isdecimal()
         and value[0:1] != "0" and 0 < int(value) <= 2147483647,
         "WEB_TRANSPORT_CLOSE_TIMEOUT_POSITIVE_INTEGER_MS_REQUIRED")
    return int(value)


def spawn_retained(command, *, cwd, stdin, stdout, stderr, env=None, purpose,
                   operation_id, selected_build=None, outputs=None, creator_context=None):
    """One creation boundary; its caller retains the same Popen and streams."""
    need(isinstance(command, (tuple, list)) and bool(command)
         and all(isinstance(value, (str, os.PathLike)) for value in command), "EXPLICIT_PROCESS_ARGUMENT_VECTOR_REQUIRED")
    arguments = tuple(map(os.fspath, command))
    record = {"schema_version": "mas-retained-process-creation/1.0", "purpose": purpose,
        "operation_id": operation_id, "creator_pid": os.getpid(), "creator_parent_pid": os.getppid(),
        "creator_context": dict(creator_context or {}), "command": list(arguments), "cwd": str(cwd),
        "actual_entry": launch_entry(arguments), "selected_build": dict(selected_build) if selected_build is not None else None,
        "outputs": dict(outputs or {}), "native_birth": None, "native_birth_error": None,
        "ownership": "original_creator_retained_Popen_and_streams", "forced": False}
    process = subprocess.Popen(arguments, cwd=cwd, env=env, stdin=stdin, stdout=stdout, stderr=stderr,
        creationflags=hidden_flags(), close_fds=True)
    # Attach before any observation: an observation failure cannot discard custody.
    process.mas_creation_record = record
    record["pid"] = process.pid
    record["parent_chain"] = [{"pid": process.pid, "parent_pid": os.getpid()},
        {"pid": os.getpid(), "parent_pid": os.getppid()}]
    record["parent_chain_scope"] = "created_process_and_direct_creator_links_only"
    if os.name == "nt":
        try:
            record["native_birth"] = _birth_from_handle(process._handle)
        except Exception as error:
            record["native_birth_error"] = str(error)
    record["missing_fields"] = [key for key in ("purpose", "operation_id", "selected_build", "native_birth")
        if not record.get(key)]
    return process


class RetainedCommand:
    """One ordinary CLI/observation process, retained across observation timeouts."""
    def __init__(self, command, *, cwd, purpose, operation_id, selected_build=None,
                 creator_context=None, input_bytes=None, env=None):
        need(input_bytes is None or isinstance(input_bytes, bytes), "ORIGINAL_COMMAND_BYTES_REQUIRED")
        self.process = spawn_retained(command, cwd=cwd, env=env,
            stdin=subprocess.DEVNULL if input_bytes is None else subprocess.PIPE,
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, purpose=purpose,
            operation_id=operation_id, selected_build=selected_build, creator_context=creator_context,
            outputs={"stdout": "same_retained_command_stdout_pipe", "stderr": "same_retained_command_stderr_pipe"})
        self.finished = threading.Event()
        self.stdout = self.stderr = None
        self.error = None
        self.reader = threading.Thread(target=self._complete, args=(input_bytes,), daemon=True)
        self.reader.start()

    def _complete(self, input_bytes):
        try:
            self.stdout, self.stderr = self.process.communicate(input=input_bytes)
        except Exception as error:
            self.error = str(error)
            # Keep the same live handle even when reading its output failed.
            self.process.wait()
        finally:
            self.finished.set()

    def observe(self, timeout=0):
        completed = self.finished.wait(timeout)
        return {"state": "completed" if completed else "pending", "process_creation": self.process.mas_creation_record,
            "returncode": self.process.returncode if completed else None,
            "stdout": self.stdout if completed else None, "stderr": self.stderr if completed else None,
            "output_error": self.error, "stdout_eof": completed and self.error is None,
            "same_retained_Popen": True, "forced": False}


def run_retained_command(command, **options):
    return RetainedCommand(command, **options)


def normal_path(path):
    return os.path.normcase(os.path.abspath(path))


def no_reparse(path):
    path = Path(os.path.abspath(path))
    # BIM-MAS speed-up: each existing path is walked once per process, then remembered.
    spelling = str(path)
    if spelling in _NO_REPARSE_VERIFIED:
        return path
    need(not any(p.is_symlink() or getattr(p, "is_junction", lambda: False)()
                 for p in (path, *path.parents)), "REPARSE_PATH_REFUSED:" + str(path))
    if path.exists():
        _NO_REPARSE_VERIFIED.add(spelling)
    return path


_NO_REPARSE_VERIFIED = set()


def backed_write(path, raw):
    """Recoverable configuration/state updates; every replacement has a preimage."""
    path = no_reparse(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        need(path.is_file() and path.stat().st_nlink == 1, "BACKED_STATE_SINGLE_LINK_FILE_REQUIRED")
        previous = path.read_bytes()
        if previous == raw:
            return
        backup = path.with_name(path.name + ".preimage." + uuid.uuid4().hex)
        with backup.open("xb") as stream:
            stream.write(previous)
    staged = path.with_name(path.name + ".stage." + uuid.uuid4().hex)
    with staged.open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    os.replace(staged, path)


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *_args, **_kwargs):
        raise Refused("LOOPBACK_REDIRECT_REFUSED")


def loopback_http_opener(redirect_handler):
    """A fresh transport for callers' already validated fixed HTTP loopback routes."""
    # Default HTTPS setup rereads Windows trust although these routes never use TLS.
    opener = OpenerDirector()
    for handler in (ProxyHandler({}), HTTPHandler(), HTTPDefaultErrorHandler(), redirect_handler, HTTPErrorProcessor()):
        opener.add_handler(handler)
    return opener


def loopback_json(port, route, *, method="GET", body=None, token=None, timeout=30):
    need(type(port) is int and 1 <= port <= 65535 and route.startswith("/")
         and not route.startswith("//"), "FIXED_LOOPBACK_ROUTE_REQUIRED")
    headers = {"Accept": "application/json"}
    if token is not None:
        headers["X-MAS-Supervisor-Token"] = token
    raw = None if body is None else canonical(body)
    if raw is not None:
        headers["Content-Type"] = "application/json"
    request = Request(f"http://127.0.0.1:{port}{route}", data=raw,
                      headers=headers, method=method)
    with loopback_http_opener(NoRedirect()).open(request, timeout=timeout) as response:
        need(response.headers.get_content_type() == "application/json", "JSON_RESPONSE_REQUIRED")
        raw = response.read(MAX_RESPONSE + 1)
        need(len(raw) <= MAX_RESPONSE, "LOOPBACK_RESPONSE_TOO_LARGE")
    return document(raw)


class LifetimeLock:
    """Advisory local lifetime lock, retained even if the control route is unavailable."""
    def __init__(self, root):
        self.path = no_reparse(Path(root) / "supervisor.lock")
        self.stream = None
        self.start_coordination = False

    def acquire(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        stream = self.path.open("a+b")
        try:
            if not self.start_coordination and stream.seek(0, 2) == 0:
                stream.write(b"0")
                stream.flush()
            stream.seek(1 if self.start_coordination else 0)
            if os.name == "nt":
                import msvcrt
                msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK, 1)
            elif self.start_coordination:
                import fcntl
                fcntl.lockf(stream.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB, 1, 1)
            else:
                import fcntl
                fcntl.flock(stream.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            stream.close()
            return False
        self.stream = stream
        return True

    def close(self):
        if self.stream is not None:
            self.stream.close()
            self.stream = None


class WindowsInventory:
    """Successful native listener + process identity query, or typed unknown.

    BIM-MAS speed-up: the same facts PowerShell's Get-NetTCPConnection and
    Get-CimInstance Win32_Process returned are read directly through the Windows
    API (GetExtendedTcpTable, Toolhelp32, QueryFullProcessImageName,
    NtQueryInformationProcess, GetProcessTimes). A PowerShell start took about
    1.6 s per observation; the native query takes a few milliseconds. The JSON
    shape, field formats (including the CIM 'o' creation time) are unchanged.
    Command lines are treated as data. Nothing from a query is executed.
    """
    _TCP_STATES = {1: "Closed", 2: "Listen", 3: "SynSent", 4: "SynReceived", 5: "Established", 6: "FinWait1",
                   7: "FinWait2", 8: "CloseWait", 9: "Closing", 10: "LastAck", 11: "TimeWait", 12: "DeleteTCB", 100: "Bound"}

    @staticmethod
    def _tcp_rows():
        from ctypes import wintypes
        import ipaddress

        class Row4(ctypes.Structure):
            _fields_ = [("state", wintypes.DWORD), ("local_addr", wintypes.DWORD), ("local_port", wintypes.DWORD),
                        ("remote_addr", wintypes.DWORD), ("remote_port", wintypes.DWORD), ("pid", wintypes.DWORD)]

        class Row6(ctypes.Structure):
            _fields_ = [("local_addr", ctypes.c_ubyte * 16), ("local_scope", wintypes.DWORD), ("local_port", wintypes.DWORD),
                        ("remote_addr", ctypes.c_ubyte * 16), ("remote_scope", wintypes.DWORD), ("remote_port", wintypes.DWORD),
                        ("state", wintypes.DWORD), ("pid", wintypes.DWORD)]

        port = lambda value: ((value & 0xFF) << 8) | ((value >> 8) & 0xFF)
        ipv4 = lambda value: ".".join(str((value >> shift) & 0xFF) for shift in (0, 8, 16, 24))
        ipv6 = lambda raw: str(ipaddress.IPv6Address(bytes(raw)))
        api = ctypes.WinDLL("iphlpapi")
        rows = []
        for family, row_type, address in ((2, Row4, ipv4), (23, Row6, ipv6)):
            for _attempt in range(4):
                size = wintypes.DWORD(0)
                api.GetExtendedTcpTable(None, ctypes.byref(size), False, family, 5, 0)
                buffer = ctypes.create_string_buffer(size.value + 4096)
                size = wintypes.DWORD(len(buffer))
                result = api.GetExtendedTcpTable(buffer, ctypes.byref(size), False, family, 5, 0)
                if result == 0:
                    break
            need(result == 0, "PROCESS_LISTENER_OBSERVATION_UNKNOWN:GetExtendedTcpTable=" + str(result))
            count = ctypes.cast(buffer, ctypes.POINTER(wintypes.DWORD))[0]
            table = ctypes.cast(ctypes.addressof(buffer) + ctypes.sizeof(wintypes.DWORD), ctypes.POINTER(row_type))
            for index in range(count):
                row = table[index]
                state = int(row.state)
                rows.append({"port": port(row.local_port), "address": address(row.local_addr), "pid": int(row.pid),
                             "state": WindowsInventory._TCP_STATES.get(state, str(state)), "state_code": state,
                             "remote_address": address(row.remote_addr), "remote_port": port(row.remote_port)})
        return rows

    @staticmethod
    def _process_rows(process_ids):
        from ctypes import wintypes

        class Entry(ctypes.Structure):
            _fields_ = [("dwSize", wintypes.DWORD), ("cntUsage", wintypes.DWORD), ("th32ProcessID", wintypes.DWORD),
                        ("th32DefaultHeapID", ctypes.c_size_t), ("th32ModuleID", wintypes.DWORD), ("cntThreads", wintypes.DWORD),
                        ("th32ParentProcessID", wintypes.DWORD), ("pcPriClassBase", ctypes.c_long), ("dwFlags", wintypes.DWORD),
                        ("szExeFile", ctypes.c_wchar * 260)]

        class UnicodeString(ctypes.Structure):
            _fields_ = [("Length", wintypes.USHORT), ("MaximumLength", wintypes.USHORT), ("Buffer", ctypes.c_void_p)]

        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        ntdll = ctypes.WinDLL("ntdll")
        kernel32.CreateToolhelp32Snapshot.restype = wintypes.HANDLE
        kernel32.OpenProcess.restype = wintypes.HANDLE
        snapshot = kernel32.CreateToolhelp32Snapshot(0x2, 0)
        need(snapshot not in (None, wintypes.HANDLE(-1).value), "PROCESS_LISTENER_OBSERVATION_UNKNOWN:Toolhelp32")
        listed = {}
        try:
            entry = Entry()
            entry.dwSize = ctypes.sizeof(entry)
            ok = kernel32.Process32FirstW(snapshot, ctypes.byref(entry))
            while ok:
                listed[int(entry.th32ProcessID)] = (entry.szExeFile, int(entry.th32ParentProcessID))
                ok = kernel32.Process32NextW(snapshot, ctypes.byref(entry))
        finally:
            kernel32.CloseHandle(snapshot)
        rows = []
        for process_id in process_ids:
            if process_id not in listed:
                continue  # exited between the TCP read and this read, as Get-CimInstance returned $null
            name, parent = listed[process_id]
            if process_id == 0:
                # CIM reports the idle process as created at system boot.
                name = "System Idle Process"
                info = (ctypes.c_longlong * 6)()
                if ntdll.NtQuerySystemInformation(3, info, ctypes.sizeof(info), None) == 0:
                    moment = datetime(1601, 1, 1, tzinfo=timezone.utc) + timedelta(microseconds=info[0] // 10)
                    rows.append({"pid": 0, "name": name, "executable": None, "command_line": None,
                                 "created_utc": moment.strftime("%Y-%m-%dT%H:%M:%S.") + "%06d0Z" % moment.microsecond,
                                 "parent_pid": parent})
                    continue
            executable = command = created = None
            handle = kernel32.OpenProcess(0x1000, False, process_id) if process_id else None
            if handle:
                try:
                    size = wintypes.DWORD(32768)
                    buffer = ctypes.create_unicode_buffer(size.value)
                    if kernel32.QueryFullProcessImageNameW(handle, 0, buffer, ctypes.byref(size)):
                        executable = buffer.value
                    times = [wintypes.FILETIME() for _ in range(4)]
                    if kernel32.GetProcessTimes(handle, *[ctypes.byref(item) for item in times]):
                        ticks = (times[0].dwHighDateTime << 32) | times[0].dwLowDateTime
                        moment = datetime(1601, 1, 1, tzinfo=timezone.utc) + timedelta(microseconds=ticks // 10)
                        created = moment.strftime("%Y-%m-%dT%H:%M:%S.") + "%06d0Z" % moment.microsecond
                    length = wintypes.ULONG(0)
                    ntdll.NtQueryInformationProcess(handle, 60, None, 0, ctypes.byref(length))
                    if length.value:
                        raw = ctypes.create_string_buffer(length.value)
                        if ntdll.NtQueryInformationProcess(handle, 60, raw, length, ctypes.byref(length)) == 0:
                            text = UnicodeString.from_buffer(raw)
                            command = ctypes.wstring_at(text.Buffer, text.Length // 2) if text.Buffer else ""
                finally:
                    kernel32.CloseHandle(handle)
            rows.append({"pid": process_id, "name": name, "executable": executable, "command_line": command,
                         "created_utc": created, "parent_pid": parent})
        return rows

    def observe(self, ports):
        need(os.name == "nt", "WINDOWS_PROCESS_IDENTITY_QUERY_REQUIRED")
        ports = sorted(set(ports))
        need(all(type(p) is int and 1 <= p <= 65535 for p in ports), "VALID_PORTS_REQUIRED")
        try:
            connections = [row for row in self._tcp_rows() if row["port"] in ports]
            listeners = [{"port": row["port"], "address": row["address"], "pid": row["pid"]}
                         for row in connections if row["state"] == "Listen"]
            processes = self._process_rows(sorted({row["pid"] for row in connections}))
        except OSError as error:
            raise ValueError("PROCESS_LISTENER_OBSERVATION_UNKNOWN:" + str(error)) from error
        return {"listeners": listeners, "processes": processes, "tcp_connections": connections}

    def process_absent(self, process_id):
        need(type(process_id) is int and process_id > 0, "EXACT_PROCESS_ID_REQUIRED")
        try:
            return not self._process_rows([process_id])
        except OSError as error:
            raise ValueError("PRIOR_OWNER_PROCESS_ABSENCE_UNKNOWN") from error

def _diagnostic_files(folder):
    rows = []
    for path in folder.iterdir():
        if _DIAGNOSTIC_NAME.fullmatch(path.name):
            info = no_reparse(path).stat()
            need(stat.S_ISREG(info.st_mode) and info.st_nlink == 1, "DIAGNOSTIC_EXACT_REGULAR_FILE_REQUIRED")
            rows.append((path, info))
    return rows


class DiagnosticFiles:
    """Disposable file budget for one original supervisor, separate from evidence."""
    def __init__(self, root):
        self.folder = Path(root) / "diagnostics-v1"
        self.lock = threading.Lock()
        self.total = None
        self.lease = None

    def paths(self, service, stamp):
        return {name: self.folder / (f"{service}.{stamp}.{name}.000000.log") for name in ("stdout", "stderr")}

    def close(self):
        if self.lease is not None:
            self.lease.close()
            self.lease = None

    def write(self, path, state, raw):
        # The log worker alone enters this lock. Pipe and lifecycle readers do not.
        with self.lock:
            if self.total is None:
                no_reparse(self.folder).mkdir(exist_ok=True)
                if self.lease is None:
                    lease = LifetimeLock(self.folder)
                    need(lease.acquire(), "DIAGNOSTIC_NAMESPACE_WRITER_ACTIVE")
                    self.lease = lease
                self.total = sum(info.st_size for _, info in _diagnostic_files(self.folder))
            if self.total + len(raw) > DIAGNOSTIC_TOTAL_BYTES:
                raise Refused("DIAGNOSTIC_TOTAL_BUDGET_REACHED")
            while raw:
                if state[0] is None or state[2] == DIAGNOSTIC_FILE_BYTES:
                    if state[0] is not None:
                        state[0].close()
                        state[1] += 1
                    path = path.with_name(path.name[:-10] + f"{state[1]:06d}.log")
                    need(path.parent == self.folder and _DIAGNOSTIC_NAME.fullmatch(path.name),
                         "DIAGNOSTIC_EXACT_SEGMENT_REQUIRED")
                    state[0], state[2] = no_reparse(path).open("xb", buffering=0), 0
                part = raw[:DIAGNOSTIC_FILE_BYTES - state[2]]
                try:
                    written = state[0].write(part)
                except OSError:
                    self.total = None  # Recount after an uncertain physical write.
                    raise
                state[2] += written
                self.total += written
                need(written == len(part), "DIAGNOSTIC_SHORT_WRITE")
                raw = raw[written:]


def retire_diagnostic_files(root, recycle, *, now=None, inventory=None):
    """Explicit maintenance under the original lifetime lock and a supplied recycler."""
    root = no_reparse(root)
    lock = LifetimeLock(root)
    need(lock.acquire(), "DIAGNOSTIC_RETIREMENT_REQUIRES_INACTIVE_SUPERVISOR")
    diagnostic_lock = None
    try:
        folder = no_reparse(root / "diagnostics-v1")
        if folder.exists():
            diagnostic_lock = LifetimeLock(folder)
            need(diagnostic_lock.acquire(), "DIAGNOSTIC_RETIREMENT_REQUIRES_INACTIVE_WRITER")
            rows = _diagnostic_files(folder)
        else:
            rows = []
        total = sum(info.st_size for _, info in rows)
        protected_bytes = 0
        if rows:
            record = document(no_reparse(root / "control.json").read_bytes())
            need(record.get("schema_version") == SCHEMA and type(record.get("pid")) is int
                 and record["pid"] > 0 and (inventory or WindowsInventory()).process_absent(record["pid"]) is True,
                 "DIAGNOSTIC_RETIREMENT_REQUIRES_ORIGINAL_SUPERVISOR_ABSENCE")
            from owner_lifecycle import LIFECYCLE_SCHEMA
            ledger = document(no_reparse(root / "owner-lifecycle.json").read_bytes())
            need(ledger.get("schema_version") == LIFECYCLE_SCHEMA and type(ledger.get("attempts")) is list,
                 "DIAGNOSTIC_RETIREMENT_ORIGINAL_LIFECYCLE_REQUIRED")
            protected = {normal_path(attempt["stdout_path"]) for attempt in ledger["attempts"]
                         if attempt.get("stdout_diagnostics_only") is not True}
            protected.update(normal_path(attempt["stdout_pin"]["path"]) for attempt in ledger["attempts"]
                             if attempt.get("stdout_pin") is not None)
            rows = [(path, info) for path, info in rows if normal_path(path) not in protected]
            protected_bytes = total - sum(info.st_size for _, info in rows)
        cutoff = (time.time() if now is None else now) - DIAGNOSTIC_AGE_SECONDS
        # Leave a full segment for the next supervisor and its child writers.
        target = max(0, DIAGNOSTIC_TOTAL_BYTES - DIAGNOSTIC_FILE_BYTES)
        retired = []
        for path, info in sorted(rows, key=lambda row: (row[1].st_mtime_ns, row[0].name)):
            if info.st_mtime >= cutoff and total <= target:
                break
            signature = lambda value: (value.st_dev, value.st_ino, value.st_size, value.st_mtime_ns, value.st_nlink)
            need(signature(no_reparse(path).stat()) == signature(info), "DIAGNOSTIC_RETIREMENT_FILE_CHANGED")
            recycle(path)
            need(not path.exists(), "DIAGNOSTIC_RECYCLER_DID_NOT_RETIRE_FILE")
            total -= info.st_size
            retired.append({"path": str(path), "bytes": info.st_size})
        return {"retired": retired, "retained_diagnostic_bytes": total,
                "protected_diagnostic_bytes": protected_bytes,
                "available_diagnostic_bytes": max(0, DIAGNOSTIC_TOTAL_BYTES - total),
                "target_reached": total <= target}
    finally:
        if diagnostic_lock is not None:
            diagnostic_lock.close()
        lock.close()


class _DiagnosticOutput:
    def __init__(self, diagnostics, paths):
        self.diagnostics, self.paths = diagnostics, paths
        self.pending = queue.Queue(maxsize=128)
        self.done = {name: threading.Event() for name in paths}
        self.dropped = {name: 0 for name in paths}
        self.error = None
        self.unwritten = 0
        self.writer = threading.Thread(target=self._write, daemon=True)
        self.available = True
        try:
            self.writer.start()
        except RuntimeError as error:
            self.available, self.error = False, str(error)

    def submit(self, name, raw):
        if not self.available:
            self.dropped[name] += len(raw)
            return
        for offset in range(0, len(raw), _DIAGNOSTIC_CHUNK):
            try:
                self.pending.put_nowait((name, raw[offset:offset + _DIAGNOSTIC_CHUNK]))
            except queue.Full:
                self.dropped[name] += len(raw) - offset
                break

    def view(self):
        return {"error": self.error, "queue_dropped_bytes": sum(self.dropped.values()),
                "bytes_skipped_after_error": self.unwritten, "writer_running": self.writer.is_alive()}

    def _write(self):
        files = {name: [None, 0, 0] for name in self.paths}
        try:
            while not all(done.is_set() for done in self.done.values()) or not self.pending.empty():
                try:
                    name, raw = self.pending.get(timeout=0.1)
                except queue.Empty:
                    continue
                if self.error is None:
                    try:
                        self.diagnostics.write(self.paths[name], files[name], raw)
                    except (OSError, Refused) as error:
                        self.error = str(error)
                else:
                    self.unwritten += len(raw)
        finally:
            for stream, _, _ in files.values():
                if stream is not None:
                    try:
                        stream.close()
                    except OSError as error:
                        if self.error is None:
                            self.error = str(error)


class _DiagnosticText(io.TextIOBase):
    encoding = "utf-8"

    def __init__(self, output, name):
        self.output, self.name = output, name

    def write(self, value):
        self.output.submit(self.name, value.encode("utf-8"))
        return len(value)


def installed_diagnostic_files(root):
    if _supervisor_diagnostic_files is not None and _supervisor_diagnostic_files.folder.parent == Path(root):
        return _supervisor_diagnostic_files
    return DiagnosticFiles(root)


@contextmanager
def original_supervisor_diagnostics(root, stamp):
    global _supervisor_diagnostic_files
    need(_supervisor_diagnostic_files is None and re.fullmatch(r"[a-f0-9]{32}", stamp),
         "DIAGNOSTIC_EXACT_ORIGINAL_LAUNCH_ID_REQUIRED")
    diagnostics = DiagnosticFiles(root)
    _supervisor_diagnostic_files = diagnostics
    output = _DiagnosticOutput(diagnostics, diagnostics.paths("supervisor", stamp))
    try:
        with redirect_stdout(_DiagnosticText(output, "stdout")), redirect_stderr(_DiagnosticText(output, "stderr")):
            yield
    finally:
        for done in output.done.values():
            done.set()
        if output.writer.is_alive():
            output.writer.join(timeout=0.1)
        _supervisor_diagnostic_files = None


@dataclass(frozen=True)
class Service:
    name: str
    ports: tuple[int, ...]
    command: tuple[str, ...] | None
    cwd: Path
    stop_command: str
    identity: object
    health: object
    before_spawn: object = None
    on_spawn: object = None
    on_line: object = None
    after_stop: object = None
    purpose: str | None = None
    operation_id: str | None = None
    selected_build: object = None
    runtime_root: Path | None = None
    diagnostics: DiagnosticFiles | None = None


class Child:
    def __init__(self, service, root, on_line=None, *, creator_context=None):
        self.service = service
        self.root = root
        self.on_line = on_line or service.on_line
        self.creator_context = dict(creator_context or {})
        self.stop_requested = False
        self.stop_result = None
        self.web_forced = False
        self.web_recovery = None
        self.listener_process = None
        self.lifecycle_error = None
        self.lines = []
        stamp = uuid.uuid4().hex
        self.diagnostics = service.diagnostics
        if self.diagnostics is None:
            self.stdout_path = root / (service.name + "." + stamp + ".stdout.jsonl")
            self.stderr_path = root / (service.name + "." + stamp + ".stderr.log")
        else:
            paths = self.diagnostics.paths(service.name, stamp)
            self.stdout_path, self.stderr_path = paths["stdout"], paths["stderr"]
            self._pipe_error = None
        # No shell, no signal-based kill, no detached child's PID reconstruction.
        env = dict(os.environ)
        self.web_transport_deadline_ms = _web_transport_deadline_ms(env) if service.name == "web" else None
        if self.web_transport_deadline_ms is not None:
            env["MAS_WEB_TRANSPORT_CLOSE_TIMEOUT_MS"] = str(self.web_transport_deadline_ms)
        env["PYTHONDONTWRITEBYTECODE"] = "1"
        env["PYTHONUTF8"] = "1"
        if self.creator_context.get("supervisor_session_id") is not None:
            env["MAS_ORIGINAL_SUPERVISOR_SESSION_ID"] = self.creator_context["supervisor_session_id"]
            env["MAS_ORIGINAL_STARTUP_OPERATION_ID"] = self.creator_context["operation_id"]
        self.stderr = self.stderr_path.open("xb") if self.diagnostics is None else None
        try:
            command = service.command() if callable(service.command) else service.command
            if service.before_spawn is not None:
                service.before_spawn(self, command)
            selected_build = service.selected_build() if callable(service.selected_build) else service.selected_build
            self.process = spawn_retained(command, cwd=service.cwd, env=env,
                stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=self.stderr if self.stderr is not None else subprocess.PIPE,
                purpose=service.purpose or service.name, operation_id=service.operation_id or
                    (creator_context or {}).get("operation_id") or stamp,
                selected_build=selected_build, creator_context=creator_context,
                outputs={"stdout": str(self.stdout_path), "stderr": str(self.stderr_path)})
            self._retained_process = self.process
            self._creation_snapshot = canonical(self.process.mas_creation_record)
            if service.on_spawn is not None:
                try:
                    service.on_spawn(self)
                except Exception as error:
                    # The process already exists: retain its Popen/stdin even
                    # if recording its lifecycle failed, so normal stop remains.
                    self.lifecycle_error = str(error)
        except BaseException:
            if self.stderr is not None:
                self.stderr.close()
            raise
        if self.diagnostics is not None:
            self.stderr = self.process.stderr
            self._diagnostic_output = _DiagnosticOutput(self.diagnostics, paths)
            self._pipe_done = self._diagnostic_output.done
            self.diagnostic_writer = self._diagnostic_output.writer
            self.stderr_reader = threading.Thread(target=self._read_diagnostic_pipe, args=("stderr",), daemon=True)
            self.stderr_reader.start()
        self.reader = threading.Thread(target=self._read if self.diagnostics is None else self._read_diagnostic_pipe,
                                       daemon=True)
        self.reader.start()

    def _read(self):
        with self.stdout_path.open("xb") as output:
            for line in iter(self.process.stdout.readline, b""):
                output.write(line)
                output.flush()
                self.lines.append(line)
                if len(self.lines) > 80:
                    self.lines.pop(0)
                if self.on_line is not None:
                    try:
                        self.on_line(self, document(line))
                    except Exception as error:
                        self.lifecycle_error = str(error)
        self.process.stdout.close()

    def _read_diagnostic_pipe(self, name="stdout"):
        pipe = getattr(self.process, name)
        read = pipe.readline if name == "stdout" else lambda: pipe.read1(_DIAGNOSTIC_CHUNK)
        try:
            for raw in iter(read, b""):
                if name == "stdout":
                    self.lines.append(raw[-1024:])
                    if len(self.lines) > 80:
                        self.lines.pop(0)
                    if self.on_line is not None and raw.lstrip().startswith(b"{"):
                        try:
                            self.on_line(self, document(raw))
                        except Exception as error:
                            if self.lifecycle_error is None:
                                self.lifecycle_error = str(error)
                self._diagnostic_output.submit(name, raw)
        except OSError as error:
            if self._pipe_error is None:
                self._pipe_error = str(error)
        finally:
            try:
                pipe.close()
            except OSError as error:
                if self._pipe_error is None:
                    self._pipe_error = str(error)
            finally:
                self._pipe_done[name].set()

    def summary(self):
        return {"pid": self.process.pid, "ownership": "supervisor_spawned_retained_Popen",
                "launcher_pid": self.process.pid, "listener_process": self.listener_process,
                "lifecycle_error": self.lifecycle_error,
                "process_creation": getattr(self.process, "mas_creation_record", None),
                "exit_code": self.process.poll(), "stop_requested": self.stop_requested,
                "stdout": str(self.stdout_path), "stderr": str(self.stderr_path),
                **({"diagnostics": self._diagnostic_output.view()}
                   if self.diagnostics is not None else {}),
                **({"web_transport_shutdown": self.web_recovery} if self.web_recovery is not None else {})}

    def owns_listener(self, proc):
        # Windows venv python.exe is a redirector: its direct Python child owns
        # the listener. The still-live retained launcher handle prevents parent
        # PID reuse. We retain only this exact command-validated direct child;
        # normal stop still uses the original Popen stdin, never a PID signal.
        if self.process.poll() is not None:
            return False
        matched = proc["pid"] == self.process.pid or proc.get("parent_pid") == self.process.pid
        if matched:
            if self.listener_process is not None and self.listener_process != proc:
                return False
            self.listener_process = dict(proc)
        return matched

    def normal_stop(self, timeout):
        if self.process is not self._retained_process:
            return {**self.summary(), "status": "close_unconfirmed", "reason": "EXACT_RETAINED_CHILD_PROCESS_REQUIRED", "forced": False}
        if self.stop_result is not None:
            return self.stop_result
        if self.process.poll() is None:
            if not self.stop_requested:
                self.stop_requested = True
                try:
                    self.process.stdin.write((self.service.stop_command + "\n").encode("utf-8"))
                    self.process.stdin.flush()
                except (OSError, ValueError):
                    pass  # A broken pipe alone never authorizes recovery.
            try:
                self.process.wait(timeout=timeout)
            except subprocess.TimeoutExpired:
                return {**self.summary(), "status": "close_unconfirmed", "forced": self.web_forced}
        self.reader.join(timeout=2)
        if self.diagnostics is not None:
            self.stderr_reader.join(timeout=2)
        if (self.reader.is_alive() or self.diagnostics is not None
                and (self.stderr_reader.is_alive() or self._pipe_error is not None)):
            return {**self.summary(), "status": "close_unconfirmed", "reason": "SERVICE_OUTPUT_DRAIN_UNCONFIRMED", "forced": self.web_forced}
        self.process.stdin.close()
        self.stderr.close()
        if self.service.after_stop is not None:
            try:
                self.service.after_stop(self)
            except (OSError, ValueError, Refused) as error:
                self.stop_result = {**self.summary(), "status": "close_unconfirmed", "reason": str(error), "forced": self.web_forced}
                return self.stop_result
        self.stop_result = {**self.summary(), "status": "closed" if self.process.returncode == 0 else "closed_with_error",
                           "forced": self.web_forced}
        return self.stop_result


class Supervisor:
    def __init__(self, *, root, services, preflight, inventory=None, fixture_only=False,
                 stop_timeout=20, start_timeout=180):
        self.root = no_reparse(root)
        self.root.mkdir(parents=True, exist_ok=True)
        self.services = tuple(services)
        self.preflight = preflight
        self.inventory = inventory or WindowsInventory()
        self.fixture_only = fixture_only
        self.stop_timeout, self.start_timeout = stop_timeout, start_timeout
        self.owned = {}
        self.retired_children = []
        self.attached = {}
        self.lock = threading.RLock()
        self.operation = "prepared"
        self.last_error = None
        self.last_error_observation = None
        self.start_operation_id = None
        self.stop_observations = []
        self.preflight_result = None
        self.session = uuid.uuid4().hex
        self.latest_observations = {s.name: {"state": "unknown", "reason": "not_observed"} for s in self.services}
        self.last_scan_at = 0

    def scan(self):
        try:
            native = self.inventory.observe([p for s in self.services for p in s.ports])
        except (OSError, ValueError, Refused, subprocess.SubprocessError) as error:
            self.latest_observations = {s.name: {"state": "unknown", "reason": str(error)} for s in self.services}
            self.last_scan_at = time.monotonic()
            return self.latest_observations
        result = {}
        by_pid = {row["pid"]: row for row in native["processes"]}
        for service in self.services:
            listeners = [row for row in native["listeners"] if row["port"] in service.ports]
            if not listeners:
                result[service.name] = {"state": "missing", "absence_observed_by_native_query": True}
                continue
            pids = {row["pid"] for row in listeners}
            row = {"state": "conflict", "listeners": listeners, "missing_fields": []}
            identity_confirmed = False
            try:
                need(len(pids) == 1, "ALL_SERVICE_PORTS_MUST_HAVE_ONE_PROCESS")
                need(all(r["address"] == "127.0.0.1" for r in listeners), "EXCLUSIVE_LOOPBACK_LISTENERS_REQUIRED")
                proc = by_pid.get(next(iter(pids)), {})
                row["process"] = proc
                row["missing_fields"] = missing_identity_fields(proc)
                row["identity_classification"] = classify_runtime_process(proc,
                    service.runtime_root or service.cwd, listeners=listeners)
                need(not row["missing_fields"], "LISTENER_NATIVE_PROCESS_IDENTITY_INCOMPLETE")
                need(service.identity(proc), "LISTENER_PROCESS_COMMAND_IDENTITY_MISMATCH")
                if set(service.ports) != {r["port"] for r in listeners}:
                    child = self.owned.get(service.name)
                    # A retained child can open its listeners sequentially; only
                    # the original startup may wait, never attach or report ready.
                    need(self.operation in ("starting_" + service.name, "starting_" + service.name + "_pending")
                         and child is not None and child.process is child._retained_process
                         and child.service.name == service.name and child.service.ports == service.ports
                         and child.creator_context == {"supervisor_session_id": self.session,
                             "operation_id": self.start_operation_id, "creator": "original_supervisor"}
                         and not child.stop_requested and child.lifecycle_error is None
                         and child.owns_listener(proc), "ALL_SERVICE_PORTS_MUST_HAVE_ONE_PROCESS")
                    row.update(state="initializing", ownership="supervisor_spawned_retained_Popen",
                               reason="OWNED_SERVICE_PARTIAL_LISTENERS_PENDING")
                    result[service.name] = row
                    continue
                identity_confirmed = True
                need(service.health(), "SERVICE_HEALTH_IDENTITY_MISMATCH")
                # Owned identity also supports the Windows venv redirector while
                # retaining the original Popen handle and exact child birth data.
                row.update(state="healthy", ownership="supervisor_spawned_retained_Popen"
                           if service.name in self.owned and self.owned[service.name].owns_listener(proc)
                           else "external_attach_only")
            except (OSError, ValueError, Refused, KeyError, StopIteration) as error:
                row["reason"] = str(error)
                row["conflict_observation"] = {"service": service.name, "listeners": listeners,
                    "process": row.get("process"), "missing_fields": row["missing_fields"]}
                if identity_confirmed:
                    row["state"] = "unavailable"
            result[service.name] = row
        self.latest_observations = result
        self.last_scan_at = time.monotonic()
        return result

    def status(self, *, refresh=True):
        # Progress is observable while start/stop holds the mutation lock.
        # Do not queue timed-out HTTP threads behind a slow native query.
        # Identity-only reads retain the native observation and its age.
        acquired = self.lock.acquire(blocking=False)
        try:
            if refresh and acquired and time.monotonic() - self.last_scan_at > 1:
                self.scan()
            return {"schema_version": SCHEMA, "fixture_only": self.fixture_only,
                "session_id": self.session, "supervisor_pid": os.getpid(),
                "operation": self.operation, "last_error": self.last_error,
                "last_error_observation": self.last_error_observation,
                "services": self.latest_observations, "native_observation_in_progress": not acquired,
                "native_observation_age_seconds": round(time.monotonic() - self.last_scan_at, 3) if self.last_scan_at else None,
                "managed_children": {k: v.summary() for k, v in list(self.owned.items())},
                "retired_children": self.retired_children,
                "attached": self.attached, "preflight": self.preflight_result,
                "stop_observations": self.stop_observations,
                "effects": {"original_owner_start_requested_this_supervisor_session": "owner" in self.owned,
                            "Store_opened_by_supervisor": False, "processes_force_killed": 0,
                            "external_processes_stopped": 0, "ENV_called": False,
                            "Host_called": False, "LLM_called": False}}
        finally:
            if acquired:
                self.lock.release()

    def save(self):
        backed_write(self.root / "state.json", canonical({
            "schema_version": SCHEMA, "fixture_only": self.fixture_only, "session_id": self.session,
            "supervisor_pid": os.getpid(), "operation": self.operation, "last_error": self.last_error,
            "last_error_observation": self.last_error_observation,
            "managed_children": {k: v.summary() for k, v in self.owned.items()},
            "retired_children": self.retired_children,
            "attached": self.attached, "preflight": self.preflight_result,
            "stop_observations": self.stop_observations}))

    def start(self):
        with self.lock:
            if self.operation == "normal_close_blocked":
                self.last_error = "NORMAL_CLOSE_UNCONFIRMED_START_REFUSED"
                self.save()
                return False
            created = []
            try:
                self.start_operation_id = uuid.uuid4().hex
                self.last_error_observation = None
                observations = self.scan()
                self.preflight_result = self.preflight(observations)
                need(self.preflight_result.get("ready") is True, "START_PREFLIGHT_REQUIRED")
                # Validate every occupied port and dependency before starting any child.
                for service in self.services:
                    state = observations[service.name]["state"]
                    if state not in ("healthy", "missing"):
                        self.last_error_observation = {"service": service.name, **observations[service.name]}
                        raise Refused("SERVICE_NOT_SAFE_TO_START:" + service.name + ":" + state)
                    if state == "missing":
                        need(service.command is not None, "SERVICE_START_NOT_BOUND:" + service.name)
                        command = service.command() if callable(service.command) else service.command
                        need(Path(command[0]).is_file(), "SERVICE_EXECUTABLE_MISSING:" + service.name)
                        need(service.name not in self.owned or self.owned[service.name].process.poll() is not None,
                             "OWNED_PROCESS_ALIVE_WITHOUT_LISTENER_NO_DUPLICATE:" + service.name)
                    elif observations[service.name].get("ownership") == "external_attach_only":
                        self.attached[service.name] = observations[service.name]
                for service in self.services:
                    if observations[service.name]["state"] == "healthy":
                        continue
                    # Another program could have bound a previously free port during preflight.
                    need(self.scan()[service.name]["state"] == "missing", "PORT_CHANGED_BEFORE_SPAWN:" + service.name)
                    if service.name in self.owned:
                        prior = self.owned[service.name]
                        prior.normal_stop(self.stop_timeout)
                        self.retired_children.append({"service": service.name, **prior.summary()})
                    self.owned[service.name] = Child(service, self.root, creator_context={
                        "supervisor_session_id": self.session, "operation_id": self.start_operation_id,
                        "creator": "original_supervisor"})
                    created.append(service.name)
                    need(self.owned[service.name].lifecycle_error is None,
                         "OWNER_LIFECYCLE_RECORD_UNCONFIRMED:" + str(self.owned[service.name].lifecycle_error))
                    self.attached.pop(service.name, None)
                    self.operation = "starting_" + service.name
                    self.save()
                    deadline = time.monotonic() + self.start_timeout
                    while time.monotonic() < deadline:
                        child = self.owned[service.name]
                        need(child.lifecycle_error is None, "OWNER_LIFECYCLE_RECORD_UNCONFIRMED:" + str(child.lifecycle_error))
                        need(child.process.poll() is None, "CHILD_EXITED_DURING_START:" + service.name)
                        observation = self.scan()[service.name]
                        if observation["state"] == "healthy":
                            need(child.owns_listener(observation.get("process", {})),
                                 "SPAWNED_SERVICE_PORT_BELONGS_TO_ANOTHER_PROCESS")
                            break
                        time.sleep(.15)
                    else:
                        raise Refused("CHILD_START_UNCONFIRMED:" + service.name)
                self.operation = "running"
                self.last_error = None
                self.save()
                return True
            except (OSError, ValueError, Refused, subprocess.SubprocessError) as error:
                self.last_error = str(error)
                self.operation = "start_refused"
                # Only children from this attempt receive their own normal stdin command.
                self._stop_selected(created, final_operation="start_refused")
                return False

    def stop(self, *, final_operation="stopped"):
        return self._stop_selected([s.name for s in self.services], final_operation=final_operation)

    def failed_controller_exit_permitted(self):
        """Release only this controller after retained children definitively exit.

        This is not normal Owner close, Store recovery or business settlement.
        No PID is stopped/adopted and unknown lifecycle evidence stays unknown.
        """
        with self.lock:
            if (self.operation != "normal_close_blocked" or not self.owned or self.attached
                    or self.retired_children or getattr(self, "_owner_start_active", False)):
                return False
            services = {service.name: service for service in self.services}
            if len(services) != len(self.services):
                return False
            try:
                for name, child in self.owned.items():
                    service = services.get(name)
                    if type(child) is not Child or type(service) is not Service:
                        return False
                    context = child.creator_context
                    if (type(context) is not dict or set(context) != {"supervisor_session_id", "operation_id", "creator"}
                            or context["supervisor_session_id"] != self.session or context["creator"] != "original_supervisor"
                            or type(context["operation_id"]) is not str or not context["operation_id"]):
                        return False
                    process = child.process
                    creation = getattr(process, "mas_creation_record", None)
                    if (process is not child._retained_process or type(creation) is not dict
                            or canonical(creation) != child._creation_snapshot
                            or creation.get("schema_version") != "mas-retained-process-creation/1.0"
                            or creation.get("ownership") != "original_creator_retained_Popen_and_streams"
                            or creation.get("pid") != process.pid or creation.get("creator_pid") != os.getpid()
                            or creation.get("creator_context") != context
                            or creation.get("operation_id") != (service.operation_id or context["operation_id"])):
                        return False
                    if child.service is not service:
                        # The startup wrapper freezes the callable Owner command once in a Service copy.
                        if (name != "owner" or not callable(service.command) or type(child.service) is not Service
                                or type(child.service.command) is not tuple
                                or child.service != replace(service, command=child.service.command)
                                or creation.get("command") != list(child.service.command)
                                or tuple(process.args) != child.service.command):
                            return False
                    code = process.poll()  # The retained handle, never a saved numeric PID.
                    if (type(code) is not int or child.reader.is_alive()
                            or process.stdin.closed is not True or process.stdout.closed is not True
                            or child.stderr.closed is not True):
                        return False
                    listener = child.listener_process
                    if listener is not None:
                        pid = listener.get("pid") if type(listener) is dict else None
                        if type(pid) is not int or pid <= 0 or self.inventory.process_absent(pid) is not True:
                            return False
                    if process.poll() != code:
                        return False
            except (AttributeError, OSError, ValueError, Refused, subprocess.SubprocessError):
                return False
            return True

    def _recover_owned_web(self, service, child, observed):
        """Bounded transport recovery, never reconstruction or adoption of a PID."""
        try:
            need(service.name == "web" and type(child) is Child and child.service is service
                 and self.owned.get("web") is child and child.process is child._retained_process
                 and service.purpose == "project_readonly_web" and not callable(service.command)
                 and child.stop_requested and not child.web_forced and child.web_recovery is None,
                 "WEB_RECOVERY_EXACT_RETAINED_CHILD_REQUIRED")
            process = child.process
            creation = process.mas_creation_record
            need(canonical(creation) == child._creation_snapshot and creation.get("pid") == process.pid
                 and creation.get("creator_pid") == os.getpid()
                 and creation.get("ownership") == "original_creator_retained_Popen_and_streams"
                 and creation.get("creator_context") == child.creator_context
                 and child.creator_context == {"supervisor_session_id": self.session,
                     "operation_id": self.start_operation_id, "creator": "original_supervisor"}
                 and creation.get("operation_id") == self.start_operation_id
                 and creation.get("purpose") == "project_readonly_web" and creation.get("selected_build")
                 and tuple(creation.get("command", ())) == tuple(service.command) == tuple(process.args),
                 "WEB_RECOVERY_ORIGINAL_COMMAND_SESSION_REQUIRED")
            need(os.name == "nt" and creation.get("native_birth") is not None
                 and _birth_from_handle(process._handle) == creation["native_birth"]
                 and normal_path(_image_from_handle(process._handle)) == normal_path(service.command[0]),
                 "WEB_RECOVERY_EXACT_NATIVE_HANDLE_IDENTITY_REQUIRED")
            if process.poll() is not None:
                return child.normal_stop(0)
            child.web_recovery = {"schema_version": "mas-owned-web-shutdown-recovery/1.0",
                "reason": "WEB_TRANSPORT_SHUTDOWN_DEADLINE_EXCEEDED",
                "deadline_ms": child.web_transport_deadline_ms, "output_margin_ms": 2000,
                "retained_handle_birth": creation["native_birth"], "command": creation["command"],
                "diagnostic_stdout_tail_hex": [line[-1024:].hex() for line in child.lines[-5:]],
                "termination_requested": False, "Owner_commands_cancelled": 0, "commands_replayed": 0}
            self.stop_observations = [{"service": "web", **observed, "web_transport_shutdown": child.web_recovery}]
            self.save()  # Persist the exact diagnostic decision before requesting termination.
            process.terminate()  # Windows Popen uses this retained native handle, never a PID lookup.
            child.web_forced = True
            child.web_recovery["termination_requested"] = True
            return child.normal_stop(2)
        except (AttributeError, OSError, ValueError, Refused, subprocess.SubprocessError) as error:
            return {**child.summary(), "status": "close_unconfirmed", "reason": str(error), "forced": child.web_forced}

    def _stop_selected(self, names, *, final_operation):
        with self.lock:
            observations = []
            for service in reversed(self.services):
                if service.name not in names:
                    continue
                child = self.owned.get(service.name)
                if child is None:
                    continue
                timeout = child.web_transport_deadline_ms / 1000 + 2 if service.name == "web" else self.stop_timeout
                observed = child.normal_stop(timeout)
                if (service.name == "web" and observed["status"] == "close_unconfirmed"
                        and "reason" not in observed and child.process.poll() is None):
                    observed = self._recover_owned_web(service, child, observed)
                observations.append({"service": service.name, **observed})
                if observed["status"] == "close_unconfirmed":
                    # Keep upstream dependencies, input custody and the controller alive.
                    self.stop_observations = observations
                    self.operation = "normal_close_blocked"
                    self.save()
                    return False
            self.stop_observations = observations
            self.operation = final_operation
            self.scan()
            self.save()
            return True


def _finalize_exited_stop_once(supervisor):
    """One existing-supervisor settlement after all retained children exit.

    Called only from the existing supervisor loop. Under the same mutation
    lock, normal_stop sees non-running retained Popen objects, so it sends no
    second child command. A failure remains blocked and is never auto-retried.
    """
    with supervisor.lock:
        if supervisor.operation != "normal_close_blocked" or not supervisor.owned:
            return False, False
        unresolved = [row for row in supervisor.stop_observations
                      if row.get("status") == "close_unconfirmed"]
        # The original timeout returns no reason and has not tried after_stop.
        # An after_stop failure carries reason; never retry that callback or its
        # possibly completed write merely because the Popen has now exited.
        if (len(unresolved) != 1 or "reason" in unresolved[0]
                or unresolved[0].get("exit_code") is not None
                or unresolved[0].get("stop_requested") is not True
                or unresolved[0].get("forced") is not False):
            return False, False
        if any(child.process.poll() is None for child in supervisor.owned.values()):
            return False, False
        return True, supervisor.stop(final_operation="late_original_stop_completed")


def serve(supervisor, port):
    startup_nonce = os.environ.pop(STARTUP_OBSERVATION_ENV, None)
    need(startup_nonce is None or re.fullmatch(r"[a-f0-9]{64}", startup_nonce),
         "EXACT_ORIGINAL_STARTUP_OBSERVATION_REQUIRED")
    startup_proof = {} if startup_nonce is None else {"startup_observation_sha256": digest(startup_nonce.encode("ascii"))}
    lifetime = LifetimeLock(supervisor.root)
    need(lifetime.acquire(), "SUPERVISOR_ALREADY_ACTIVE_OR_LOCKED")
    secret = secrets.token_hex(32)
    server = None
    finished = threading.Event()
    clients = getattr(supervisor, "project_clients", None)

    def observed_status(*, refresh=True):
        value = supervisor.status() if refresh else supervisor.status(refresh=False)
        value.update(startup_proof)
        if clients is not None:
            value["project_clients"] = clients.view()
        return value

    try:
        bind_lifetime = getattr(supervisor, "bind_original_lifetime", None)
        if bind_lifetime is not None:
            bind_lifetime(lifetime)
        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *_):
                pass

            def respond(self):
                status, result = 200, None
                expected = f"127.0.0.1:{server.server_port}"
                if (self.headers.get("Host") != expected or self.headers.get("Origin") is not None
                        or not secrets.compare_digest(self.headers.get("X-MAS-Supervisor-Token", ""), secret)):
                    status, result = 403, {"reason": "EXACT_LOCAL_CONTROL_TOKEN_REQUIRED"}
                elif self.path.startswith("/project-clients/"):
                    if clients is None:
                        status, result = 503, {"reason": "PROJECT_CLIENT_EXACT_PROJECT_AND_BUILD_BINDING_REQUIRED"}
                    elif self.command == "GET" and self.path == "/project-clients/binding":
                        result = clients.binding_view()
                    elif self.command == "GET" and self.path.startswith("/project-clients/observe?"):
                        return self.observe_client()
                    elif self.command == "GET" and self.path.split("?",1)[0] == "/project-clients/native-action":
                        from urllib.parse import parse_qsl, urlsplit
                        try:
                            pairs = parse_qsl(urlsplit(self.path).query, strict_parsing=True)
                            need(len(pairs) in (0,2) and len(pairs) == len(dict(pairs)), "NATIVE_ACTION_EXACT_QUERY_REQUIRED")
                            result = clients.native_action(dict(pairs))
                        except (ValueError, Refused) as error:
                            status, result = 409, {"reason": str(error)}
                    elif self.command == "POST" and self.path in ("/project-clients/attach", "/project-clients/detach", "/project-clients/host-update", "/project-clients/native-action", "/project-clients/native-outcome"):
                        command = None
                        try:
                            size = self.headers.get("Content-Length", "")
                            need(size.isdecimal() and 0 < int(size) <= (524288 if self.path == "/project-clients/native-outcome" else 65536 if self.path == "/project-clients/native-action" else 4096), "PROJECT_CLIENT_BOUNDED_JSON_COMMAND_REQUIRED")
                            need(self.headers.get_content_type() == "application/json", "PROJECT_CLIENT_JSON_REQUIRED")
                            command = document(self.rfile.read(int(size)))
                            action = {"/project-clients/attach": clients.attach, "/project-clients/detach": clients.detach,
                                      "/project-clients/host-update": clients.update_host, "/project-clients/native-action": clients.native_action,
                                      "/project-clients/native-outcome": clients.native_action_update}[self.path]
                            result = action(command)
                        except (OSError, ValueError, Refused) as error:
                            status, result = 409, {"reason": str(error)}
                            if (self.path == "/project-clients/native-action" and type(command) is dict
                                    and str(error) != "NATIVE_ACTION_COMMAND_ID_CONFLICT"):
                                result.update(status="refused",phase="before_dispatch",
                                    connection_id=command.get("connection_id"),command_id=command.get("command_id"))
                    else:
                        status, result = 405, {"reason": "PROJECT_CLIENT_METHOD_OR_ROUTE_REFUSED"}
                elif self.command == "GET" and self.path in ("/status", "/status/observation"):
                    result = observed_status(refresh=self.path == "/status")
                elif self.command == "POST" and self.path == "/stop" and self.headers.get("Content-Length") == "2":
                    need(self.rfile.read(2) == b"{}", "EMPTY_STOP_COMMAND_REQUIRED")
                    with supervisor.lock:
                        if supervisor.operation in ("normal_close_in_progress", "normal_close_blocked", "stopped",
                                "last_project_client_idle_closed", "late_original_stop_completed"):
                            closed = supervisor.operation in ("stopped", "last_project_client_idle_closed",
                                                               "late_original_stop_completed")
                        else:
                            supervisor.operation = "normal_close_in_progress"
                            supervisor.save()
                            if clients is not None:
                                clients.begin_normal_close()
                            closed = supervisor.stop()
                            if clients is not None:
                                clients.stop_result(closed)
                    result = observed_status()
                    result["stop_completed"] = closed
                    exit_permitted = closed or supervisor.failed_controller_exit_permitted()
                    result["controller_exit_permitted"] = exit_permitted
                    if not closed and exit_permitted:
                        result["controller_exit_scope"] = "retained_children_exited_owner_outcomes_unresolved"
                    if exit_permitted:
                        finished.set()
                elif self.command == "POST" and self.path == "/start" and self.headers.get("Content-Length") == "2":
                    need(self.rfile.read(2) == b"{}", "EMPTY_START_COMMAND_REQUIRED")
                    started = supervisor.start()
                    result = observed_status()
                    result["start_completed"] = started
                else:
                    status, result = 405, {"reason": "CONTROL_METHOD_OR_ROUTE_REFUSED"}
                raw = canonical(result)
                self.send_response(status)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(raw)))
                self.send_header("Cache-Control", "no-store")
                self.send_header("Connection", "close")
                self.end_headers()
                try:
                    self.wfile.write(raw)
                except OSError:
                    # The client may have timed out; custody and children remain.
                    pass
                self.close_connection = True

            def observe_client(self):
                from select import select
                from urllib.parse import parse_qsl, urlsplit
                command, observation = None, None
                try:
                    pairs = parse_qsl(urlsplit(self.path).query, strict_parsing=True, keep_blank_values=True)
                    need(len(pairs) == len(dict(pairs)),
                         "PROJECT_CLIENT_EXACT_OBSERVATION_QUERY_REQUIRED")
                    command, (progress_revision, notice_revision) = project_clients.checked_observation(dict(pairs))
                    observation = clients.observe(command)
                    self.send_response(200)
                    self.send_header("Content-Type", "text/event-stream")
                    self.send_header("Cache-Control", "no-store")
                    self.send_header("Connection", "close")
                    self.end_headers()
                    event = {"schema_version": "mas-project-client-lifecycle/1.0", "status": "observing",
                        **command, "fixture_only": supervisor.fixture_only}
                    self.wfile.write(b"data: " + canonical(event) + b"\n\n")
                    self.wfile.flush()
                    # A real connection is observed independently of browser
                    # unload scripts. Heartbeats carry no Store or task reads.
                    history_revision = None
                    while not finished.is_set() and clients.current(command, observation):
                        if callable(clients.read_history_revision):
                            current = clients.read_history_revision()
                            if current is not None and current != history_revision:
                                notice = {'binding': clients.binding, 'supervisor_session_id': clients.session_id,
                                          'revision': current}
                                self.wfile.write(b'event: display_history\ndata: ' + canonical(notice) + b'\n\n')
                                self.wfile.flush()
                                history_revision = current
                        action = clients.native_action_event(command, observation)
                        if action is not None:
                            self.wfile.write(b"event: native_action\ndata: " + canonical(action) + b"\n\n")
                            self.wfile.flush()
                        notice = clients.model_change_event(command, observation, notice_revision)
                        if notice is not None:
                            self.wfile.write(b"event: model_changed\ndata: " + canonical(notice) + b"\n\n")
                            self.wfile.flush()
                            notice_revision = notice['notification_revision']
                        progress = clients.progress_event(command, observation, progress_revision)
                        if progress is not None:
                            self.wfile.write(b'event: progress\ndata: ' + canonical(progress) + b'\n\n')
                            self.wfile.flush()
                            progress_revision = progress['notification_revision']
                        # Read readiness on this already established GET means
                        # peer EOF (or invalid extra input). Detect it directly;
                        # a successful buffered heartbeat write is not liveness.
                        if select([self.connection], [], [], 2)[0]:
                            break
                        if not clients.current(command, observation):
                            break
                        self.wfile.write(b": project-client-observation\n\n")
                        self.wfile.flush()
                    if finished.is_set() or not clients.current(command, observation):
                        self.wfile.write(b'event: shutdown\ndata: {"status":"original_session_ended"}\n\n')
                        self.wfile.flush()
                except (OSError, ValueError, Refused) as error:
                    if observation is None:
                        raw = canonical({"reason": "PROJECT_CLIENT_CONNECTION_UNAVAILABLE"})
                        self.send_response(409)
                        self.send_header("Content-Type", "application/json")
                        self.send_header("Content-Length", str(len(raw)))
                        self.end_headers()
                        try:
                            self.wfile.write(raw)
                        except OSError:
                            pass
                    elif not isinstance(error, OSError):
                        try:
                            self.wfile.write(b'event: refused\ndata: {"status":"original_observation_refused"}\n\n')
                            self.wfile.flush()
                        except OSError:
                            pass
                finally:
                    if observation is not None:
                        clients.observation_closed(command, observation)
                    self.close_connection = True

            do_GET = do_POST = do_PUT = do_DELETE = respond

        server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
        server.daemon_threads = True
        backed_write(supervisor.root / "control.json", canonical({"schema_version": SCHEMA,
            "session_id": supervisor.session, "pid": os.getpid(), "port": server.server_port,
            "token": secret, "fixture_only": supervisor.fixture_only, **startup_proof}))
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        started = supervisor.start()
        if not started and supervisor.operation != "normal_close_blocked":
            finished.set()
        late_close_attempted = False
        while not finished.wait(.25):
            if (clients is not None and (supervisor.operation == "running" or supervisor.operation.startswith("degraded"))
                    and clients.tick()):
                closed = supervisor.stop(final_operation="last_project_client_idle_closed")
                clients.stop_result(closed)
                if closed:
                    finished.set()
            if not late_close_attempted and supervisor.operation == "normal_close_blocked":
                late_close_attempted, late_closed = _finalize_exited_stop_once(supervisor)
                if late_closed:
                    finished.set()
            # A dead child is reported; never automatically construct another owner.
            if supervisor.operation == "running" and any(c.process.poll() is not None for c in supervisor.owned.values()):
                supervisor.operation = "degraded_child_exited_no_automatic_restart"
                supervisor.save()
        return 0 if started else 2
    finally:
        if clients is not None:
            clients.begin_normal_close()
        if server is not None:
            server.shutdown()
            server.server_close()
        lifetime.close()


def control(root, *, stop=False, start=False, observe_only=False, timeout=180):
    need(not (stop and start) and not (observe_only and (stop or start)), "ONE_CONTROL_ACTION_REQUIRED")
    record = document((Path(root) / "control.json").read_bytes())
    return _control_record(record, stop=stop, start=start, observe_only=observe_only, timeout=timeout)


def _control_record(record, *, stop=False, start=False, observe_only=False, timeout=180):
    need(record["schema_version"] == SCHEMA and type(record["port"]) is int, "EXACT_CONTROL_RECORD_REQUIRED")
    action = "/stop" if stop else "/start" if start else "/status/observation" if observe_only else "/status"
    result = loopback_json(record["port"], action,
        method="POST" if stop or start else "GET", body={} if stop or start else None,
        token=record["token"], timeout=timeout)
    need(result.get("session_id") == record["session_id"] and result.get("supervisor_pid") == record["pid"],
         "CONTROL_SESSION_OR_PROCESS_IDENTITY_MISMATCH")
    if "startup_observation_sha256" in record:
        need(result.get("startup_observation_sha256") == record["startup_observation_sha256"],
             "CONTROL_ORIGINAL_STARTUP_OBSERVATION_MISMATCH")
    return result


def _startup_control_bytes(path):
    try:
        return path.read_bytes()
    except FileNotFoundError:
        return None


class RetainedStartPending(Refused):
    def __init__(self, root, process, previous_control, startup_sha, coordination=None, attempt=None):
        super().__init__("SUPERVISOR_START_UNCONFIRMED_CONTROL_RETAINED_NO_FORCE_KILL")
        self._retained = (root, process, previous_control, startup_sha)
        self._coordination = coordination
        self._attempt = attempt

    def observe(self):
        try:
            outcome = _observe_retained_start(*self._retained)
            self._settle(outcome=outcome)
            return outcome
        except (OSError, ValueError, Refused) as error:
            self._settle(reason=str(error))
            raise
        finally:
            if self._coordination is not None:
                self._coordination.close()

    def _settle(self, *, outcome=None, reason=None):
        if self._attempt is not None:
            current = outcome or {}
            terminal = {key: current[key] for key in ('operation','session_id','supervisor_pid','last_error') if key in current}
            if reason is not None:
                terminal['reason'] = reason
            backed_write(self._retained[0]/'startup-attempt.json', canonical({**self._attempt,'terminal':terminal}))


def _observe_retained_start(root, process, previous_control, startup_sha):
    """Observe one retained launch past its soft startup window."""
    path = root / "control.json"
    bound_raw = record = None
    while True:
        raw = _startup_control_bytes(path)
        if raw is not None and raw != previous_control:
            if bound_raw is None:
                candidate = document(raw)
                need(type(candidate) is dict and candidate.get("schema_version") == SCHEMA
                     and candidate.get("startup_observation_sha256") == startup_sha
                     and type(candidate.get("session_id")) is str and re.fullmatch(r"[a-f0-9]{32}", candidate["session_id"])
                     and type(candidate.get("pid")) is int and candidate["pid"] > 0,
                     "SUPERVISOR_CONTROL_NOT_FROM_RETAINED_START")
                bound_raw, record = raw, candidate
            need(raw == bound_raw, "SUPERVISOR_RETAINED_START_CONTROL_CHANGED")
        elif bound_raw is not None:
            raise Refused("SUPERVISOR_RETAINED_START_CONTROL_CHANGED")
        if record is not None:
            try:
                current = _control_record(record, observe_only=True, timeout=5)
            except HTTPError as error:
                raise Refused("SUPERVISOR_RETAINED_START_CONTROL_REFUSED:" + str(error.code)) from error
            except (OSError, HTTPException):
                pass  # The original listener may be binding or closing.
            else:
                need(_startup_control_bytes(path) == bound_raw, "SUPERVISOR_RETAINED_START_CONTROL_CHANGED")
                operation = current.get("operation")
                need(type(operation) is str, "SUPERVISOR_RETAINED_START_OPERATION_REQUIRED")
                if operation != "prepared" and not operation.startswith("starting_"):
                    return current
        exit_code = process.poll()
        if exit_code is not None:
            if record is not None and _startup_control_bytes(path) == bound_raw:
                outcome = _retained_terminal_state(root,record)
                if outcome is not None:
                    return outcome
            raise Refused("SUPERVISOR_RETAINED_START_EXITED:" + str(exit_code))
        time.sleep(.5)


def _same_build_control(current, selected_build):
    clients = current.get('project_clients') or {}
    binding = clients.get('binding') or {}
    need(current.get('fixture_only') is True or binding.get('source_origin') == selected_build,
         'SUPERVISOR_ORIGINAL_START_SOURCE_CHANGED')
    return current


def _observe_existing_start(root, selected_build, *, expected_raw=None, startup_sha=None, previous_control_sha=None,
                            retained_receipt=None):
    """Follow an existing original lifetime, including its pre-listener stage."""
    path = root/'control.json'
    observed = expected_raw
    retained_control = None
    while True:
        raw = _startup_control_bytes(path)
        need(observed is None or raw == observed, 'SUPERVISOR_EXISTING_START_CONTROL_CHANGED')
        if raw is not None:
            record = document(raw)
            if startup_sha is not None and record.get('startup_observation_sha256') != startup_sha:
                need(digest(raw) == previous_control_sha, 'SUPERVISOR_COORDINATED_START_CONTROL_CHANGED')
                record = None  # The retained predecessor can still occupy the filename.
            if record is not None and retained_receipt is not None:
                retained_control = record
        else:
            record = None
        if record is not None:
            try:
                current = _control_record(record, observe_only=True, timeout=5)
            except HTTPError as error:
                raise Refused('SUPERVISOR_EXISTING_START_CONTROL_REFUSED:'+str(error.code)) from error
            except (OSError, HTTPException):
                pass
            else:
                need(_startup_control_bytes(path) == raw and (observed is None or observed == raw),
                     'SUPERVISOR_EXISTING_START_CONTROL_CHANGED')
                observed = raw
                current = _same_build_control(current, selected_build)
                operation = current['operation']
                if operation != 'prepared' and not operation.startswith('starting_'):
                    return current
        lifetime = LifetimeLock(root)
        if lifetime.acquire():
            lifetime.close()
            if retained_receipt is None or not _retained_process_alive(retained_receipt):
                if retained_control is not None and (outcome := _retained_terminal_state(root,retained_control)) is not None:
                    return outcome
                raise Refused('SUPERVISOR_EXISTING_START_ENDED_WITHOUT_CURRENT_CONTROL')
        time.sleep(.5)


def _retained_process_alive(receipt):
    """Check the same launcher birth after its original CLI has gone away."""
    need(os.name == 'nt' and type(receipt.get('pid')) is int and receipt['pid'] > 0
         and type(receipt.get('native_birth')) is str, 'SUPERVISOR_ORIGINAL_START_PROCESS_IDENTITY_REQUIRED')
    from ctypes import wintypes
    kernel = ctypes.WinDLL('kernel32', use_last_error=True)
    kernel.OpenProcess.argtypes = (wintypes.DWORD,wintypes.BOOL,wintypes.DWORD)
    kernel.OpenProcess.restype = wintypes.HANDLE
    kernel.CloseHandle.argtypes = (wintypes.HANDLE,)
    kernel.CloseHandle.restype = wintypes.BOOL
    kernel.WaitForSingleObject.argtypes = (wintypes.HANDLE,wintypes.DWORD)
    kernel.WaitForSingleObject.restype = wintypes.DWORD
    handle = kernel.OpenProcess(0x101000,False,receipt['pid'])  # query limited information, synchronize
    if not handle:
        if ctypes.get_last_error() == 87:  # ERROR_INVALID_PARAMETER, no such process
            return False
        raise Refused('SUPERVISOR_ORIGINAL_START_PROCESS_OBSERVATION_UNAVAILABLE')
    try:
        if _birth_from_handle(handle) != receipt['native_birth']:
            return False
        observed = kernel.WaitForSingleObject(handle,0)
        need(observed in (0,258),'SUPERVISOR_ORIGINAL_START_PROCESS_OBSERVATION_UNAVAILABLE')
        return observed == 258  # WAIT_TIMEOUT, exact launcher remains live
    finally:
        kernel.CloseHandle(handle)


def _retained_terminal_state(root, record):
    raw = _startup_control_bytes(root/'state.json')
    state = document(raw) if raw is not None else None
    if (type(state) is dict and state.get('schema_version') == SCHEMA and state.get('session_id') == record['session_id']
            and state.get('supervisor_pid') == record['pid']
            and state.get('operation') in ('start_refused','normal_close_blocked','stopped',
                'last_project_client_idle_closed','late_original_stop_completed')):
        return state
    return None


def _follow_retained_attempt(root, attempt, selected_build, command):
    need(type(attempt) is dict and attempt.get('schema_version') == STARTUP_ATTEMPT
         and attempt.get('selected_build') == selected_build and attempt.get('command') == list(map(os.fspath,command))
         and type(attempt.get('operation_id')) is str and re.fullmatch('[a-f0-9]{32}',attempt['operation_id']),
         'SUPERVISOR_COORDINATED_START_IDENTITY_CHANGED')
    terminal = attempt.get('terminal')
    if terminal is not None and terminal.get('operation') != 'running':
        return {'status':'unavailable','operation':'start_refused',**terminal}
    raw = _startup_control_bytes(root/('supervisor.'+attempt['operation_id']+'.process.json'))
    need(raw is not None,'SUPERVISOR_COORDINATED_START_PROCESS_UNCONFIRMED')
    receipt = document(raw)
    need(receipt.get('operation_id') == attempt['operation_id'] and receipt.get('selected_build') == selected_build
         and receipt.get('command') == attempt['command'] and receipt.get('purpose') == 'original_supervisor',
         'SUPERVISOR_COORDINATED_START_PROCESS_CHANGED')
    current = _observe_existing_start(root,selected_build,startup_sha=attempt['startup_observation_sha256'],
        previous_control_sha=attempt['previous_control_sha256'],retained_receipt=receipt)
    if terminal is not None:
        need(all(current.get(key)==terminal[key] for key in ('session_id','supervisor_pid')),
             'SUPERVISOR_COORDINATED_START_CONTROL_CHANGED')
    else:
        terminal = {key:current[key] for key in ('operation','session_id','supervisor_pid','last_error') if key in current}
        backed_write(root/'startup-attempt.json',canonical({**attempt,'terminal':terminal}))
    return current


def _join_coordinated_start(root, command, selected_build):
    """Serialize callers on the original lock's startup byte without owning its lifetime byte."""
    path = root/'startup-attempt.json'
    control_path = root/'control.json'
    previous_attempt = _startup_control_bytes(path)
    coordination = LifetimeLock(root)
    coordination.start_coordination = True
    waited = False
    while not coordination.acquire():
        waited = True
        time.sleep(.25)
    transfer = False
    try:
        raw = _startup_control_bytes(path)
        attempt = document(raw) if raw is not None else None
        if attempt is not None and (raw != previous_attempt or attempt.get('terminal') is None):
            try:
                return _follow_retained_attempt(root,attempt,selected_build,command)
            except Refused as error:
                if str(error) == 'SUPERVISOR_EXISTING_START_ENDED_WITHOUT_CURRENT_CONTROL':
                    backed_write(path,canonical({**attempt,'terminal':{'reason':str(error)}}))
                raise
        if waited:
            # The concurrent caller saw an already running lifetime or exited before
            # retaining a process. Follow a proved control; do not issue another start.
            return _observe_existing_start(root, selected_build)
        previous_control = _startup_control_bytes(control_path)
        if previous_control is not None:
            try:
                current = _control_record(document(previous_control), observe_only=True, timeout=5)
            except HTTPError as error:
                raise Refused('SUPERVISOR_EXISTING_START_CONTROL_REFUSED:'+str(error.code)) from error
            except (OSError, HTTPException):
                pass
            else:
                need(_startup_control_bytes(control_path) == previous_control, 'SUPERVISOR_EXISTING_START_CONTROL_CHANGED')
                current = _same_build_control(current, selected_build)
                if current['operation'] == 'prepared' or current['operation'].startswith('starting_'):
                    return _observe_existing_start(root, selected_build, expected_raw=previous_control)
                if current['operation'].startswith('degraded'):
                    try:
                        return _control_record(document(previous_control),start=True,timeout=180)
                    except HTTPError:
                        raise
                    except (OSError,HTTPException):
                        observed = _observe_existing_start(root,selected_build,expected_raw=previous_control)
                        if observed['operation'].startswith('degraded'):
                            return {'status':'unknown','operation':'unknown','retry_authorized':False,
                                'reason':'SUPERVISOR_ORIGINAL_START_POST_OUTCOME_UNCONFIRMED',
                                'session_id':current['session_id'],'supervisor_pid':current['supervisor_pid'],
                                'controller_observation':observed}
                        return observed
                return current
        probe = LifetimeLock(root)
        if not probe.acquire():
            return _observe_existing_start(root, selected_build)
        probe.close()
        stamp, nonce = uuid.uuid4().hex, secrets.token_hex(32)
        startup_sha = digest(nonce.encode('ascii'))
        attempt = {'schema_version':STARTUP_ATTEMPT, 'operation_id':stamp, 'command':list(map(os.fspath, command)),
            'selected_build':dict(selected_build), 'startup_observation_sha256':startup_sha,
            'previous_control_sha256':digest(previous_control) if previous_control is not None else None, 'terminal':None}
        backed_write(path, canonical(attempt))
        outputs = {name:str(path) for name,path in DiagnosticFiles(root).paths('supervisor',stamp).items()}
        environment = {**os.environ, DIAGNOSTIC_LAUNCH_ENV:stamp, STARTUP_OBSERVATION_ENV:nonce}
        try:
            process = spawn_retained(command,cwd=root,stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,
                env=environment,purpose='original_supervisor',operation_id=stamp,selected_build=selected_build,
                outputs=outputs,creator_context={'creator':'original_launch_entry'})
        except (OSError, ValueError, Refused) as error:
            backed_write(path,canonical({**attempt,'terminal':{'reason':str(error)}}))
            raise
        threading.Thread(target=process.wait,daemon=True).start()
        backed_write(root/('supervisor.'+stamp+'.process.json'),canonical(process.mas_creation_record))
        transfer = True
        raise RetainedStartPending(root,process,previous_control,startup_sha,coordination,attempt)
    finally:
        if not transfer:
            coordination.close()


def launch(root, command, *, timeout=300, selected_build=None):
    """Idempotent CLI launch, with no authority to stop an unresponsive PID."""
    root = no_reparse(root)
    root.mkdir(parents=True, exist_ok=True)
    if selected_build is not None:
        return _join_coordinated_start(root, command, selected_build)
    current = None
    try:
        current = control(root, timeout=60)
    except (OSError, ValueError, Refused):
        pass
    if current is not None:
        if current["operation"] == "normal_close_blocked":
            return current
        if current["operation"] == "prepared" or current["operation"].startswith("starting_"):
            return wait_running(root, timeout=timeout)
        if any(row["state"] != "healthy" for row in current["services"].values()):
            return control(root, start=True, timeout=timeout)
        return current
    probe = LifetimeLock(root)
    if not probe.acquire():
        # A slow startup might still acquire its control listener; do not spawn a duplicate.
        return wait_running(root, timeout=timeout, locked=True)
    probe.close()
    stamp = uuid.uuid4().hex
    with ExitStack() as logs:
        out = logs.enter_context((root / ("supervisor." + stamp + ".stdout.log")).open("xb"))
        err = logs.enter_context((root / ("supervisor." + stamp + ".stderr.log")).open("xb"))
        outputs = {"stdout": out.name, "stderr": err.name}
        process = spawn_retained(command, cwd=root, stdin=subprocess.DEVNULL, stdout=out, stderr=err,
            purpose="original_supervisor", operation_id=stamp, selected_build=selected_build,
            outputs=outputs,
            creator_context={"creator": "original_launch_entry"})
        # Retain before writing a receipt: a filesystem failure cannot orphan custody.
        threading.Thread(target=process.wait, daemon=True).start()
        backed_write(root / ("supervisor." + stamp + ".process.json"), canonical(process.mas_creation_record))
    # Retain the launcher in a normal reaper thread until it exits. This has no
    # authority to terminate the detached supervisor when the CLI finishes.
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            current = control(root, timeout=60)
            if current["operation"] in ("running", "normal_close_blocked") or current["operation"].startswith("degraded"):
                return current
        except (OSError, ValueError, Refused, HTTPException):
            pass
        if process.poll() is not None:
            # Concurrent callers may spawn two controllers; exactly one wins
            # the lifetime lock. A losing launcher must wait for the winner,
            # rather than misreporting the winner's in-progress state as dead.
            check = LifetimeLock(root)
            if check.acquire():
                check.close()
                state = root / "state.json"
                raise Refused("SUPERVISOR_START_REFUSED:" + (state.read_text(encoding="utf-8") if state.exists()
                    else "see supervisor stderr log; no process was killed"))
        time.sleep(.2)
    raise Refused("SUPERVISOR_START_UNCONFIRMED_CONTROL_RETAINED_NO_FORCE_KILL")


def wait_running(root, *, timeout, locked=False):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            current = control(root, timeout=60)
            if current["operation"] not in ("prepared",) and not current["operation"].startswith("starting_"):
                return current
        except (OSError, ValueError, Refused, HTTPException):
            pass
        time.sleep(.2)
    raise Refused("SUPERVISOR_LOCKED_CONTROL_UNKNOWN_NO_PID_TAKEOVER" if locked
                  else "SUPERVISOR_START_UNCONFIRMED_CONTROL_RETAINED_NO_FORCE_KILL")
