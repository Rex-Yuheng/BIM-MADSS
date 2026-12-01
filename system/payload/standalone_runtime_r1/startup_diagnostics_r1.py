"""Finite operation spans on existing stderr; never an authority or sampler.

Only the calling process's pseudo-handle is queried, at existing call boundaries.
No target process, file, socket, Store, cache, timer or background thread is used.
"""
from __future__ import annotations

from contextlib import contextmanager
import ctypes
from ctypes import wintypes
import functools
import json
import os
import sys
import threading
import traceback
import time

_LOCAL = threading.local()
_OUTPUT = threading.Lock()
_DETAILED = os.environ.get("MAS_OPERATION_PHASE_DETAILS") == "1"
_RETAINED_PHASES = frozenset({
    "assessment.complete_task", "assessment.input_preparation", "assessment.domain_execution",
    "assessment.domain_store_commit", "assessment.saved_publication", "assessment.reference_analysis",
})
_COUNTERS = ("cpu_user_100ns", "cpu_kernel_100ns", "read_operations", "read_bytes",
             "write_operations", "write_bytes", "other_operations", "other_bytes", "thread_cpu_ns")


# Process-local counters also observe worker threads with no diagnostic_scope.
# They count only these explicit call sites, never infer work from EOF or IO.
_WORK_LOCK = threading.Lock()
_WORK_PID = os.getpid()
_WORK_HEALTHY = True
_WORK_KINDS = ("source_read", "verified_memory_read", "hash", "representation_hash",
               "parse", "validation", "validation_execution", "validation_reuse", "selector_read", "child_constructor")
_WORK = {kind: {"calls": 0, "returns": 0, "failures": 0} for kind in _WORK_KINDS}
for _kind in ("hash", "representation_hash", "parse"):
    _WORK[_kind].update(known_input_bytes=0, input_bytes_unknown_calls=0)
for _kind in ("source_read", "verified_memory_read"):
    _WORK[_kind].update(known_returned_bytes=0, returned_bytes_unknown_calls=0)


def _work_note(kind, event, *, input_bytes=None, result=None, result_bytes=False):
    global _WORK_HEALTHY
    try:
        with _WORK_LOCK:
            row = _WORK[kind]
            row[event] += 1
            if event == "calls" and kind in ("hash", "representation_hash", "parse"):
                if type(input_bytes) is int and input_bytes >= 0:
                    row["known_input_bytes"] += input_bytes
                else:
                    row["input_bytes_unknown_calls"] += 1
            if event == "returns" and result_bytes:
                if type(result) is bytes:
                    row["known_returned_bytes"] += len(result)
                else:
                    row["returned_bytes_unknown_calls"] += 1
    except Exception:
        _WORK_HEALTHY = False  # Never let unavailable telemetry change the call.


def work_call(kind, function, *args, work_input_bytes=None, work_result_bytes=False, **kwargs):
    """Invoke the existing function once; count at its actual execution site.

    Input lengths come from the bytes already being processed. No file read,
    hash, parse, validator, process query or scope propagation is added here.
    """
    if not _DETAILED:
        return function(*args, **kwargs)
    if work_input_bytes is None and kind in ("hash", "representation_hash", "parse") and args and type(args[0]) is bytes:
        work_input_bytes = len(args[0])
    _work_note(kind, "calls", input_bytes=work_input_bytes)
    try:
        result = function(*args, **kwargs)
    except BaseException:
        _work_note(kind, "failures")
        raise
    _work_note(kind, "returns", result=result, result_bytes=work_result_bytes)
    return result


def _work_snapshot():
    try:
        with _WORK_LOCK:
            if not _WORK_HEALTHY or os.getpid() != _WORK_PID:
                raise RuntimeError("WORK_COUNTER_UNAVAILABLE_OR_PROCESS_CHANGED")
            counts = {kind: dict(row) for kind, row in _WORK.items()}
        for row in counts.values():
            for direction in ("input", "returned"):
                if "known_" + direction + "_bytes" in row:
                    row[direction + "_bytes"] = (row["known_" + direction + "_bytes"]
                        if row[direction + "_bytes_unknown_calls"] == 0 else None)
        return {"status": "observed_explicit_seams_only", "pid": _WORK_PID,
            "counts": counts,
            "validation_effective_reuses": counts["validation_reuse"]["returns"],
            "validation_grain": "adapter replay requests and actual original HeldFiles.replay executions; reuse returns count exact fact branches inside one protected synchronous admission replay, whose normal-exit/invalidation counters are separate; no qualification inferred",
            "coverage": "partial; process cumulative since helper import, all threads including workers without diagnostic_scope",
            "source_read_scope": "fixed-module read_bytes and pool stream.read calls, including actual EOF reads; returned bytes only, not physical disk or complete bootstrap IO",
            "memory_scope": "validated bootstrap raw handoffs and locked SourceLease slices; repeated/empty handoffs count, no additional source read",
            "hash_parse_scope": "direct pool/bridge hashlib.sha256 and json.loads sites; generated member-vector hashing is separate representation_hash",
            "unobserved": "frozen original module hash/parse internals, unpooled bootstrap stream IO, other modules, pre-import work and actual Popen internals",
            "whole_process_totals": {kind: None for kind in _WORK_KINDS},
            "Popen_calls": None}
    except Exception:
        return {"status": "unavailable", "counts": None, "validation_effective_reuses": None,
                "whole_process_totals": {kind: None for kind in _WORK_KINDS}, "Popen_calls": None,
                "reason": "WORK_COUNTER_UNAVAILABLE_OR_PROCESS_CHANGED"}


def _work_delta(before, after):
    if before.get("counts") is None or after.get("counts") is None or before.get("pid") != after.get("pid"):
        return None
    return {kind: {key: after["counts"][kind][key] - value
                    if type(value) is int and type(after["counts"][kind][key]) is int else None
                  for key, value in row.items()} for kind, row in before["counts"].items()}


class _IO(ctypes.Structure):
    _fields_ = [(name, ctypes.c_ulonglong) for name in
        ("read_operations", "write_operations", "other_operations", "read_bytes", "write_bytes", "other_bytes")]


class _Memory(ctypes.Structure):
    _fields_ = [("cb", wintypes.DWORD), ("page_faults", wintypes.DWORD)] + [(name, ctypes.c_size_t) for name in
        ("peak_working_set_bytes", "working_set_bytes", "peak_paged_pool", "paged_pool", "peak_nonpaged_pool",
         "nonpaged_pool", "private_commit_bytes", "peak_private_commit_bytes")]


@functools.cache
def _process_api():
    api = ctypes.WinDLL("kernel32", use_last_error=True)
    api.GetCurrentProcess.restype = wintypes.HANDLE
    api.GetProcessTimes.argtypes = [wintypes.HANDLE] + [ctypes.POINTER(wintypes.FILETIME)] * 4
    api.GetProcessTimes.restype = wintypes.BOOL
    api.GetProcessIoCounters.argtypes = [wintypes.HANDLE, ctypes.POINTER(_IO)]
    api.GetProcessIoCounters.restype = wintypes.BOOL
    return api


@functools.cache
def _process_memory_api():
    read = ctypes.WinDLL("psapi", use_last_error=True).GetProcessMemoryInfo
    read.argtypes = [wintypes.HANDLE, ctypes.POINTER(_Memory), wintypes.DWORD]
    read.restype = wintypes.BOOL
    return read


def _sample_self():
    result = {"pid": os.getpid(), "native_creation_filetime_100ns": None,
              "monotonic_ns": time.perf_counter_ns(), "thread_cpu_ns": time.thread_time_ns(),
              "wall_time_UTC_unix_ns": time.time_ns(),
              "native_status": "unavailable", "counter_errors": []}
    if os.name != "nt":
        result["counter_errors"].append("WINDOWS_SELF_COUNTERS_NOT_AVAILABLE")
        return result
    try:
        api = _process_api()
        handle = api.GetCurrentProcess()  # Pseudo-handle: never OpenProcess(target).
        created, exited, kernel, user = (wintypes.FILETIME() for _ in range(4))
        if not api.GetProcessTimes(handle, ctypes.byref(created), ctypes.byref(exited), ctypes.byref(kernel), ctypes.byref(user)):
            raise ctypes.WinError(ctypes.get_last_error())
        integer = lambda value: (value.dwHighDateTime << 32) | value.dwLowDateTime
        result.update(native_creation_filetime_100ns=integer(created), cpu_user_100ns=integer(user), cpu_kernel_100ns=integer(kernel))
        io = _IO()
        if not api.GetProcessIoCounters(handle, ctypes.byref(io)):
            raise ctypes.WinError(ctypes.get_last_error())
        result.update({name: getattr(io, name) for name, _ in _IO._fields_})
        result["native_status"] = "current_process_only"
        try:
            read = _process_memory_api()
            memory = _Memory(); memory.cb = ctypes.sizeof(memory)
            if not read(handle, ctypes.byref(memory), memory.cb):
                raise ctypes.WinError(ctypes.get_last_error())
            result["memory"] = {name: getattr(memory, name) for name in
                ("working_set_bytes", "peak_working_set_bytes", "private_commit_bytes", "peak_private_commit_bytes")}
        except (OSError, AttributeError) as error:
            result["counter_errors"].append(type(error).__name__ + ":self_memory")
    except (OSError, AttributeError) as error:
        result["counter_errors"].append(type(error).__name__ + ":self_native_counters")
    return result


def _safe_sample():
    try:
        value = _sample_self()
        if (type(value) is not dict or not {"pid", "native_creation_filetime_100ns", "monotonic_ns", "native_status"}.issubset(value)
                or any(value[key] is not None and type(value[key]) is not int for key in ("pid", "native_creation_filetime_100ns", "monotonic_ns"))):
            raise TypeError("SELF_COUNTER_SNAPSHOT_NOT_A_DICT")
        return value
    except Exception as error:
        # Telemetry failure is unavailable data, not a business refusal/exit.
        return {"pid": None, "native_creation_filetime_100ns": None, "monotonic_ns": None,
                "thread_cpu_ns": None, "wall_time_UTC_unix_ns": None, "native_status": "unavailable",
                "counter_errors": [type(error).__name__ + ":self_snapshot"]}


def _pool_counts(pool):
    if pool is None:
        bridge = sys.modules.get("normal_entry_pool_bridge_r1")
        pool = getattr(bridge, "_ACTIVE", None)
    if pool is None:
        return None
    try:
        value = pool.snapshot()  # Existing in-memory counters; no extra replay/read.
        return {key: item for key, item in value.items() if type(item) in (int, bool) or item in ("active", "closing", "closed")}
    except Exception:
        return None  # Diagnostic unavailability never substitutes a gate result.


def _emit(value):
    try:
        with _OUTPUT:
            sys.stderr.write(json.dumps(value, ensure_ascii=True, separators=(",", ":")) + "\n")
            sys.stderr.flush()
    except Exception:
        pass  # An unavailable diagnostic sink cannot alter original control flow.


@contextmanager
def diagnostic_scope(role):
    previous = getattr(_LOCAL, "scope", None)
    if previous is not None:
        yield
        return
    _LOCAL.scope = {"role": role, "sequence": 0, "stack": [], "operation_started_monotonic_ns": time.perf_counter_ns()}
    try:
        yield
    finally:
        _LOCAL.scope = None


def _base(scope, name, event, snapshot):
    scope["sequence"] += 1
    work = _work_snapshot()
    counts = work["counts"]
    return {"schema_version": "mas-operation-phase-diagnostic/1.0", "diagnostic_only": True,
        "role": scope["role"], "phase": name, "event": event, "sequence": scope["sequence"],
        "operation_started_monotonic_ns": scope["operation_started_monotonic_ns"],
        "thread_id": threading.get_ident(), "process_self": snapshot,
        "hash_calls": counts["hash"]["calls"] + counts["representation_hash"]["calls"] if counts is not None else None,
        "parse_calls": counts["parse"]["calls"] if counts is not None else None,
        "source_work": work, "unobserved_counter_reason": "PARTIAL_EXPLICIT_SEAMS_ONLY" if counts is not None else work["reason"],
        "scope_note": "Current-process IO/CPU includes concurrent threads and diagnostic stderr writes; not physical disk, SQLite or function attribution."}


@contextmanager
def phase(name, *, pool=None):
    scope = getattr(_LOCAL, "scope", None)
    if scope is None:
        yield
        return
    if not _DETAILED:
        started = time.perf_counter_ns()
        report = not scope["stack"] or name in _RETAINED_PHASES
        scope["stack"].append(name)
        failure = None
        try:
            yield
        except BaseException as error:
            failure = error
            raise
        finally:
            scope["stack"].pop()
            if report or failure is not None:
                scope["sequence"] += 1
                _emit({"schema_version": "mas-operation-phase-diagnostic/1.0",
                    "diagnostic_only": True, "detail_level": "phase_elapsed", "role": scope["role"],
                    "phase": name, "event": "end", "sequence": scope["sequence"],
                    "operation_started_monotonic_ns": scope["operation_started_monotonic_ns"],
                    "inclusive_elapsed_ns": time.perf_counter_ns() - started,
                    "thread_id": threading.get_ident(), "returned": failure is None,
                    "exception_type": type(failure).__name__ if failure is not None else None,
                    "exception_details": _exception_details(failure) if failure is not None else None})
        return
    before = _safe_sample()
    work_before = _work_snapshot()
    frame = {"children_ns": 0, "unknown_child_elapsed": False,
             "children_counters": {key: 0 for key in _COUNTERS}, "unknown_children": set()}
    scope["stack"].append(frame)
    _emit({**_base(scope, name, "begin", before), "source_pool": _pool_counts(pool)})
    failure = None
    failure_details = None
    try:
        yield
    except BaseException as error:
        failure = type(error).__name__
        failure_details = _exception_details(error)
        raise
    finally:
        after = _safe_sample()
        work_after = _work_snapshot()
        elapsed = (after["monotonic_ns"] - before["monotonic_ns"]
            if type(after.get("monotonic_ns")) is int and type(before.get("monotonic_ns")) is int else None)
        known_identity = all(value.get("native_status") == "current_process_only" and
            type(value.get("native_creation_filetime_100ns")) is int for value in (before, after))
        same_identity = ((before["pid"], before["native_creation_filetime_100ns"]) ==
            (after["pid"], after["native_creation_filetime_100ns"])) if known_identity else None
        inclusive = {key: after[key] - before[key] if same_identity and type(after.get(key)) is int and type(before.get(key)) is int else None for key in _COUNTERS}
        exclusive = {key: value - frame["children_counters"][key] if value is not None and key not in frame["unknown_children"] else None for key, value in inclusive.items()}
        scope["stack"].pop()
        if scope["stack"]:
            parent = scope["stack"][-1]
            if elapsed is None:
                parent["unknown_child_elapsed"] = True
            else:
                parent["children_ns"] += elapsed
            for key, value in inclusive.items():
                if value is None:
                    parent["unknown_children"].add(key)
                else:
                    parent["children_counters"][key] += value
        _emit({**_base(scope, name, "end", after), "returned": failure is None, "exception_type": failure, "exception_details": failure_details,
            "same_native_process_identity": same_identity, "inclusive_elapsed_ns": elapsed,
            "nested_exclusive_elapsed_ns": elapsed - frame["children_ns"] if elapsed is not None and not frame["unknown_child_elapsed"] else None,
            "inclusive_counters": inclusive,
            "nested_exclusive_counter_arithmetic": exclusive,
            "exclusive_note": "Only subtracts measured same-thread child spans. Process counters can include concurrent work; memory snapshots and peaks are not subtracted.",
            "source_pool": _pool_counts(pool),
            "source_work_inclusive_delta": _work_delta(work_before, work_after),
            "work_delta_note": "Observed process-call deltas include concurrent threads; nested deltas overlap and are not summed."})


def call(name, function, *args, **kwargs):
    with phase(name):
        if name == "source.current_selector.read":
            return work_call("selector_read", function, *args, **kwargs)
        if name == "supervisor.original_owner_Child_constructor":
            return work_call("child_constructor", function, *args, **kwargs)
        return function(*args, **kwargs)


def _exception_details(error):
    try:
        return {"message": str(error), "traceback": "".join(traceback.format_exception(error))}
    except Exception:
        return {"diagnostic_unavailable": True}


def measured(name, *, role=None):
    def decorate(function):
        @functools.wraps(function)
        def wrapped(*args, **kwargs):
            if role is None:
                return call(name, function, *args, **kwargs)
            with diagnostic_scope(role):
                return call(name, function, *args, **kwargs)
        return wrapped
    return decorate


def event(name, *, observation=None):
    scope = getattr(_LOCAL, "scope", None)
    if scope is not None:
        if _DETAILED:
            value = {**_base(scope, name, "observed", _safe_sample()), "source_pool": _pool_counts(None)}
        else:
            scope["sequence"] += 1
            value = {"schema_version": "mas-operation-phase-diagnostic/1.0", "diagnostic_only": True,
                     "detail_level": "phase_elapsed", "role": scope["role"], "phase": name, "event": "observed",
                     "sequence": scope["sequence"], "thread_id": threading.get_ident()}
        if observation is not None:
            value["observation"] = observation
        _emit(value)
