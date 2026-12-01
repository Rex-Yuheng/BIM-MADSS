"""Deny-first successor of the original single-Store audit guard.

Only the owner-held archive can arm one exact file/raw pin on its main thread.
The Python audit hook observes Python file opens, not native SQLite VFS writes;
the original installed Store still owns its native recovery/transaction rules.
"""
from contextlib import contextmanager
import os
from pathlib import Path
import sys
import threading

from eco_service_intake_candidate.file_custody import no_reparse
from .archive import DATA_PREFIXES
from .inputs import WORKSPACE, pin, need

_STATE = None


class _GuardState:
    def __init__(self, *, admission):
        self.admission, self.thread = admission, threading.get_ident()
        self.permits = {}

    def check(self, path, mode, flags):
        path = no_reparse(path)
        value = self.permits.get(path)
        need(threading.get_ident() == self.thread and value is not None, "CURRENT_DESIGN_UNREGISTERED_OUTPUT_WRITE")
        name = path.relative_to(WORKSPACE).as_posix()
        expected = value
        need(name.startswith(tuple(DATA_PREFIXES.values())) and path.parent == WORKSPACE / DATA_PREFIXES["objects"]
             and mode == "x" and flags & (os.O_CREAT | os.O_EXCL) == (os.O_CREAT | os.O_EXCL)
             and not flags & (os.O_TRUNC | os.O_APPEND | os.O_RDWR | getattr(os, "O_TEMPORARY", 0)),
             "CURRENT_DESIGN_EXCLUSIVE_ARCHIVE_OPERATION_REQUIRED")
        need(path.name == expected["sha256"] + ".json", "CURRENT_DESIGN_CONTENT_ADDRESSED_OUTPUT_REQUIRED")


@contextmanager
def permit_archive_output(path, raw):
    need(_STATE is not None and threading.get_ident() == _STATE.thread, "CURRENT_DESIGN_REGISTERED_GUARD_NOT_INSTALLED")
    _STATE.admission.replay()
    path = no_reparse(Path(path))
    need(path not in _STATE.permits and path.is_relative_to(WORKSPACE), "CURRENT_DESIGN_OUTPUT_PERMIT_CONFLICT")
    _STATE.permits[path] = pin(raw)
    try:
        yield
    finally:
        _STATE.permits.pop(path, None)


def install_current_design_guard(*, admission, report_output_pins=None):
    """Installed by the new runner before the sole original Store constructor."""
    global _STATE
    from .admission import NewModelAdmission
    from env_candidate_owner_runner_r2.existing_project import ORIGINAL_DATABASE, REPORT_OUTPUT_ROOT, runtime
    need(type(admission) is NewModelAdmission and _STATE is None, "CURRENT_DESIGN_EXACT_GUARD_OWNER_REQUIRED")
    admission.replay()
    need(admission.policy["archive_prefixes"] == DATA_PREFIXES,
         "CURRENT_DESIGN_EXACT_ARCHIVE_PREFIX_ADMISSION_REQUIRED")
    report_output_pins = {} if report_output_pins is None else report_output_pins
    need(type(report_output_pins) is dict and not report_output_pins, "EXISTING_PROJECT_REPORT_OUTPUT_PINS_START_EMPTY")
    _STATE = _GuardState(admission=admission)
    from regional_owner_reference_r1 import install_regional_reference_bridge
    regional_reference = install_regional_reference_bridge(admission=admission)
    counters = {key: 0 for key in ("sqlite_connect_attempts", "sqlite_connect_handle_events",
        "original_store_connect_attempts", "original_store_connect_handle_events",
        "regional_reference_connect_attempts", "regional_reference_connect_handle_events",
        "traced_recovery_updates_after_startup", "traced_other_dml_after_startup", "traced_ddl_after_startup",
        "current_design_archive_write_opens")}
    expected_uri = ORIGINAL_DATABASE.as_uri() + "?mode=rw"
    denied = {"subprocess.Popen", "os.system", "os.exec", "os.posix_spawn", "os.startfile", "os.remove", "os.rmdir", "os.rename"}

    def trace(statement):
        sql = " ".join(statement.upper().split())
        if sql == "UPDATE REVIEWED_MATERIAL_JOBS SET STATE='INTERRUPTED' WHERE STATE='RUNNING'":
            counters["traced_recovery_updates_after_startup"] += 1
        elif sql.startswith(("INSERT ", "UPDATE ", "DELETE ", "REPLACE ")):
            counters["traced_other_dml_after_startup"] += 1
        elif sql.startswith(("CREATE ", "ALTER ", "DROP ", "VACUUM ", "REINDEX ")):
            counters["traced_ddl_after_startup"] += 1

    def guard(event, args):
        if event in denied:
            raise runtime.ToolUnavailable("EXISTING_PROJECT_CLI_EFFECT_REFUSED:" + event)
        if event == "sqlite3.connect":
            counters["sqlite_connect_attempts"] += 1
            if regional_reference.allows_event(event, args):
                counters["regional_reference_connect_attempts"] += 1
            else:
                counters["original_store_connect_attempts"] += 1
                need(args == (expected_uri,) and counters["original_store_connect_attempts"] == 1,
                     "EXISTING_PROJECT_SINGLE_ORIGINAL_RW_CONNECTION_REQUIRED")
        elif event == "sqlite3.connect/handle":
            counters["sqlite_connect_handle_events"] += 1
            if regional_reference.allows_event(event, args):
                counters["regional_reference_connect_handle_events"] += 1
            else:
                counters["original_store_connect_handle_events"] += 1
        elif event == "open" and args and isinstance(args[0], (str, bytes, os.PathLike)):
            path = Path(os.path.abspath(os.fsdecode(args[0])))
            mode, flags = args[1], args[2] if len(args) > 2 and isinstance(args[2], int) else 0
            write = (isinstance(mode, str) and any(c in mode for c in "wax+")) or flags & (os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND)
            if write:
                if path == ORIGINAL_DATABASE.with_name("application.sqlite3.owner"):
                    need(not flags & (os.O_CREAT | os.O_TRUNC | os.O_APPEND), "EXISTING_PROJECT_CLI_UNRELATED_FILE_WRITE_REFUSED")
                elif path in _STATE.permits:
                    _STATE.check(path, mode, flags)
                    counters["current_design_archive_write_opens"] += 1
                else:
                    ref = report_output_pins.get(path)
                    need(type(ref) is tuple and len(ref) == 2 and type(ref[0]) is int and ref[0] > 0
                         and runtime.hash_string(ref[1]) and path.parent == REPORT_OUTPUT_ROOT
                         and path.name == ref[1] + ".json" and mode == "x"
                         and flags & (os.O_CREAT | os.O_EXCL) == (os.O_CREAT | os.O_EXCL)
                         and not flags & (os.O_RDWR | os.O_TRUNC | os.O_APPEND | getattr(os, "O_TEMPORARY", 0)),
                         "EXISTING_PROJECT_CLI_UNRELATED_FILE_WRITE_REFUSED")
                    no_reparse(path)
            if path.suffix.lower() in (".sqlite", ".sqlite3", ".db") or path.name.endswith(("-journal", "-wal", "-shm")):
                need(path in (ORIGINAL_DATABASE, *(ORIGINAL_DATABASE.with_name(ORIGINAL_DATABASE.name + suffix)
                     for suffix in ("-journal", "-wal", "-shm")))
                     or regional_reference.allows_event(event, args), "EXISTING_PROJECT_CLI_UNRELATED_DATABASE_OPEN_REFUSED")
    sys.addaudithook(guard)
    return counters, trace
