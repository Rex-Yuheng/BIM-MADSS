"""Normal existing-only lifecycle for the one explicitly selected MAS project.

This calls the installed Store constructor and LocalProjectBaselineEntry. Startup
may recover persisted RUNNING jobs; report reads never start a calculation.
"""
from __future__ import annotations

from contextlib import ExitStack
import json
import os
from pathlib import Path
import sys

from . import fixed_runtime as runtime

ORIGINAL_DATABASE = runtime.WORKSPACE / (
    ".bounded/production_entry_store_clients_20261005_r1/fixtures/"
    "product_successor/ordinary_actual_host_r2_01/application.sqlite3")
SCOPE_SOURCE = runtime.WORKSPACE / ".bounded/fw_input_join_r1/ACTUAL_ORIGINAL_STORE_LOCAL_PROJECT_SCOPE_R1.json"
SCOPE_BYTES = 3407
SCOPE_SHA256 = "0bbeeb783c8557b15ed947572ab739e2a0018145e59ee42a32b58d259d6d01a2"
WEB_SOURCE = runtime.PRODUCT / "web/package/lifecycle-candidate-flow-r3"
REPORT_PINS = WEB_SOURCE / "owner-read-bundle-pins.json"
REPORT_PINS_SHA256 = "721666726f65cc1b37ce29b6fec6e48983ecd774b620a09624a3cc1e82ab83c1"
REPORT_OUTPUT_ROOT = Path(__file__).resolve().parent / "actual_readbacks_r2"


class RetainedInputs:
    """Keep original input descriptors until the normal owner has closed."""

    def __init__(self):
        self.stack = ExitStack()
        self.rows = []

    def read(self, path, *, digest, size=None):
        path = Path(os.path.abspath(path))
        runtime.need(not any(p.is_symlink() or p.is_junction() for p in (path, *path.parents)),
                     "EXISTING_PROJECT_INPUT_REPARSE")
        stream = self.stack.enter_context(path.open("rb"))
        stat = os.fstat(stream.fileno())
        runtime.need(stat.st_nlink == 1, "EXISTING_PROJECT_INPUT_SINGLE_LINK_REQUIRED")
        raw = stream.read()
        runtime.need(stream.read() == b"" and (size is None or len(raw) == size)
                     and runtime.sha256(raw) == digest, "EXISTING_PROJECT_INPUT_PIN_MISMATCH:" + path.name)
        self.rows.append((path, stream, stat, raw))
        self.replay()
        return raw

    def replay(self):
        for path, stream, original, raw in self.rows:
            current, held = path.stat(), os.fstat(stream.fileno())
            signature = lambda s: (s.st_dev, s.st_ino, s.st_nlink, s.st_size, s.st_mtime_ns)
            runtime.need(signature(current) == signature(held) == signature(original),
                         "EXISTING_PROJECT_RETAINED_INPUT_CHANGED:" + path.name)
            stream.seek(0)
            runtime.need(stream.read() == raw and stream.read() == b"",
                         "EXISTING_PROJECT_RETAINED_INPUT_REPLAY_MISMATCH:" + path.name)

    def close(self):
        self.stack.close()


def document(raw):
    runtime.strict_json(raw)  # Reject duplicate keys/nonfinite tokens before normal integer parsing.
    return json.loads(raw)


class ExistingProjectReports:
    """One normal owner, one genuine entry, six explicit existing report reads."""

    def __init__(self, jsonschema_version=None, *, trace_sql=None, source_selection="four-candidate-owner-successor", use_historical_reports=True):
        self.jsonschema_version = jsonschema_version
        self.source_selection = source_selection
        self.use_historical_reports = use_historical_reports
        self.inputs = RetainedInputs()
        self.loader = None
        self.owner = self.entry = None
        self.references = []
        self.startup_changes = None
        self.last_changes = None
        self.constructor_calls = 0
        self.reason = None
        self.exception_type = None
        self.close_error = None
        self.inputs_closed = False
        self.scope_raw = None
        self.open_attempted = False
        self.trace_sql = trace_sql

    def open(self):
        """Return a typed local failure without retrying or replacing this owner."""
        runtime.need(not self.open_attempted, "EXISTING_PROJECT_OWNER_ALREADY_ATTEMPTED")
        self.open_attempted = True
        try:
            loader, entry_class, version = runtime.select_backend(self.jsonschema_version,
                source_selection=self.source_selection)
            self.loader = loader
            self.jsonschema_version = version
            store_class = loader.load_public_export("mas_installed_product.backend.application", "Store")
            inspect_scope = loader.load_public_export(runtime.ENTRY_MODULE, "inspect_local_project_scope_v1")
            source_raw = self.inputs.read(SCOPE_SOURCE, digest=SCOPE_SHA256, size=SCOPE_BYTES)
            project = document(source_raw)["local_project_scope"]
            # Exactly the original normal runner's compact administrative encoding.
            # No scope, grant, scientific field or original result is reconstructed.
            self.scope_raw = json.dumps(project, ensure_ascii=False, allow_nan=False,
                                        separators=(",", ":")).encode("utf-8")
            parsed = inspect_scope(self.scope_raw)
            runtime.need(Path(parsed["store"]["database_path"]) == ORIGINAL_DATABASE,
                         "EXISTING_PROJECT_ORIGINAL_DATABASE_ORIGIN_REQUIRED")
            if self.use_historical_reports:
                pins = document(self.inputs.read(REPORT_PINS, digest=REPORT_PINS_SHA256))
                runtime.need(pins.get("fixture_only") is False, "EXISTING_PROJECT_REPORT_PINS_FIXTURE_REFUSED")
                for row in pins["slots"]:
                    if row["status"] != "pinned_owner_report":
                        continue
                    members = row["members"]
                    def read_member(name):
                        pin = members[name]
                        path = Path(os.path.abspath(WEB_SOURCE / pin["source_relative_to_web"]))
                        runtime.need(path.is_relative_to(runtime.WORKSPACE), "EXISTING_PROJECT_LOCAL_INPUT_REQUIRED")
                        return self.inputs.read(path, digest=pin["sha256"], size=pin["bytes"])
                    reference = document(read_member("reference"))
                    runtime.need(type(reference) is dict and set(reference) == runtime.REFERENCE_FIELDS
                                 and reference == row["expected_reference"], "EXISTING_PROJECT_EXACT_REFERENCE_JOIN")
                    original_result = read_member("result")
                    runtime.need(runtime.sha256(original_result) == reference["result_sha256"],
                                 "EXISTING_PROJECT_ORIGINAL_RESULT_REFERENCE_JOIN")
                    self.references.append((row["role"], reference, original_result))
                runtime.need([row[0] for row in self.references] == ["CORE", "INSL", "INTF"],
                             "EXISTING_PROJECT_ORIGINAL_THREE_REPORTS_REQUIRED")
            self.inputs.replay()
            self.constructor_calls += 1
            self.owner = store_class(ORIGINAL_DATABASE.parent, local_project_scope_raw=self.scope_raw)
            self.startup_changes = self.owner._db.total_changes
            if self.trace_sql is not None:
                self.owner._db.set_trace_callback(self.trace_sql)
            self.entry = entry_class(original_store=self.owner, project_scope_raw=self.scope_raw)
            self.inputs.replay()
        except Exception as error:
            self.reason, self.exception_type = str(error), type(error).__name__
            if self.owner is not None:
                try:
                    self.last_changes = self.owner._db.total_changes if self.owner._db is not None else None
                    self.owner.close()
                except Exception as secondary:
                    self.close_error = {"reason": str(secondary), "exception_type": type(secondary).__name__}
        return self

    def effects(self):
        current_changes = self.last_changes if self.owner is None or self.owner._db is None else self.owner._db.total_changes
        return {"Store_constructor_calls": self.constructor_calls,
                "original_owner_active": self.entry is not None and self.owner._db is not None,
                "startup_recovery_row_changes": self.startup_changes,
                "row_changes_after_startup": None if current_changes is None or self.startup_changes is None
                    else current_changes - self.startup_changes,
                "whole_process_read_only": False,
                "startup_profile": "normal_existing_only_PERSIST_no_DDL",
                "startup_SQL_traced": False,
                "ENV_called": False, "Start_B_started": False, "Host_called": False}

    def read(self):
        runtime.need(self.reason is None and self.entry is not None,
                     self.reason or "EXISTING_ORIGINAL_ENTRY_NOT_SUPPLIED")
        rows = []
        for role, reference, original_result in self.references:
            for consuming_path in ("path_a", "path_b"):
                try:
                    self.inputs.replay()
                    report = runtime.read_original_report(existing_original_entry=self.entry,
                        reference=reference, consuming_path=consuming_path,
                        jsonschema_version=self.jsonschema_version, source_selection=self.source_selection)
                    raw = report["original_result_raw"]
                    runtime.need(type(raw) is bytes and raw == original_result,
                                 "EXISTING_PROJECT_ORIGINAL_RESULT_BYTES_DIVERGED")
                    original = runtime.strict_json(raw)
                    obj = original["facts"]["ENV_result"]["objects"][0]
                    metric = obj["cumulative_excluding_D"]
                    runtime.need(metric["status"] == "available" and isinstance(metric["value"], runtime.JSONNumber),
                                 "EXISTING_PROJECT_ORIGINAL_AVAILABLE_NUMERIC_METRIC_REQUIRED")
                    rows.append({"role": role, "consuming_path": consuming_path, "status": "ok",
                        "reference": report["reference"], "result_bytes": len(raw),
                        "result_sha256": runtime.sha256(raw), "original_result_bytes_equal": True,
                        "value_lexeme": str(metric["value"]), "unit": metric["unit"],
                        "original_readback_ledger": report["original_readback_ledger"],
                        "read_admission": report["read_admission"],
                        **{flag: report[flag] for flag in runtime.READ_FALSE_FLAGS}})
                except Exception as error:
                    rows.append({"role": role, "consuming_path": consuming_path, "status": "unavailable",
                                 "reason": str(error), "exception_type": type(error).__name__})
        return {"operation": "existing_original_project_reports", "reports": rows,
                "owner_class": type(self.owner).__module__ + "." + type(self.owner).__name__,
                "entry_class": type(self.entry).__module__ + "." + type(self.entry).__name__,
                "scope_source_sha256": SCOPE_SHA256, "project_scope_raw_sha256": runtime.sha256(self.scope_raw),
                "scope_encoding": "original_normal_runner_compact_JSON", "effects": self.effects(),
                "source_selection": self.source_selection,
                "scientific_execution_qualification_created": False}

    def close(self):
        try:
            if self.owner is not None:
                self.last_changes = self.owner._db.total_changes if self.owner._db is not None else self.last_changes
                self.owner.close()
        except Exception as error:
            self.close_error = {"reason": str(error), "exception_type": type(error).__name__}
        # Unknown normal close retains every source descriptor for supervision.
        # Releasing custody here would make the runner's supervision ineffective.
        safe_to_release = self.owner is None or (self.close_error is None
            and self.owner._close_returned is True and self.owner._close_unknown is False)
        if safe_to_release:
            try:
                self.inputs.close()
                self.inputs_closed = True
            except Exception as error:
                self.close_error = self.close_error or {"reason": str(error), "exception_type": type(error).__name__}
        sidecars = {}
        for suffix in (("-journal", "-wal", "-shm") if self.owner is not None else ()):
            path = ORIGINAL_DATABASE.with_name(ORIGINAL_DATABASE.name + suffix)
            try:
                present = path.exists()
                row = {"present": present, "bytes": path.stat().st_size if present else None}
                if present and suffix == "-journal":
                    with path.open("rb") as stream:
                        row["first_eight_bytes_hex"] = stream.read(8).hex()
                sidecars[suffix] = row
            except Exception as error:
                sidecars[suffix] = {"status": "unavailable", "reason": str(error)}
        return {"operation": "existing_original_owner_close", "effects": self.effects(),
                "owner_close_returned": None if self.owner is None else self.owner._close_returned,
                "owner_close_unknown": None if self.owner is None else self.owner._close_unknown,
                "input_descriptors_closed": self.inputs_closed, "close_error": self.close_error,
                "sidecars_after_normal_close": sidecars}


def install_existing_project_guard(*, report_output_pins=None):
    """Observe the genuine single connection and permit only its fixed owner files.

    Python audit does not intercept native SQLite VFS writes. The pinned normal
    constructor owns their existing-only/PERSIST/recovery behavior.

    The normal read CLI supplies no report-output pins. Only the explicit owner
    runner fills its initially empty map after genuine current A/B reports; the
    map permits fixed hash-named exclusive output creates, never an overwrite.
    """
    report_output_pins = {} if report_output_pins is None else report_output_pins
    runtime.need(type(report_output_pins) is dict and not report_output_pins,
                 "EXISTING_PROJECT_REPORT_OUTPUT_PINS_START_EMPTY")
    counters = {"sqlite_connect_attempts": 0, "sqlite_connect_handle_events": 0,
                "traced_recovery_updates_after_startup": 0, "traced_other_dml_after_startup": 0,
                "traced_ddl_after_startup": 0}
    expected_uri = ORIGINAL_DATABASE.as_uri() + "?mode=rw"
    denied = {"subprocess.Popen", "os.system", "os.exec", "os.posix_spawn", "os.startfile",
              "os.remove", "os.rmdir", "os.rename"}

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
            runtime.need(args == (expected_uri,) and counters["sqlite_connect_attempts"] == 1,
                         "EXISTING_PROJECT_SINGLE_ORIGINAL_RW_CONNECTION_REQUIRED")
        elif event == "sqlite3.connect/handle":
            counters["sqlite_connect_handle_events"] += 1
        elif event == "open" and args and isinstance(args[0], (str, bytes, os.PathLike)):
            path = Path(os.path.abspath(os.fsdecode(args[0])))
            mode = args[1]
            flags = args[2] if len(args) > 2 and isinstance(args[2], int) else 0
            write = (isinstance(mode, str) and any(c in mode for c in "wax+")) or flags & (
                os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND)
            if write:
                if path == ORIGINAL_DATABASE.with_name("application.sqlite3.owner"):
                    runtime.need(not flags & (os.O_CREAT | os.O_TRUNC | os.O_APPEND),
                                 "EXISTING_PROJECT_CLI_UNRELATED_FILE_WRITE_REFUSED")
                else:
                    pin = report_output_pins.get(path)
                    runtime.need(type(pin) is tuple and len(pin) == 2 and type(pin[0]) is int and pin[0] > 0
                                 and runtime.hash_string(pin[1]) and path.parent == REPORT_OUTPUT_ROOT
                                 and path.name == pin[1] + ".json" and mode == "x"
                                 and flags & (os.O_CREAT | os.O_EXCL) == (os.O_CREAT | os.O_EXCL)
                                 and not flags & (os.O_RDWR | os.O_TRUNC | os.O_APPEND | getattr(os, "O_TEMPORARY", 0))
                                 and not any(p.is_symlink() or p.is_junction() for p in (path, *path.parents)),
                                 "EXISTING_PROJECT_CLI_UNRELATED_FILE_WRITE_REFUSED")
            if path.suffix.lower() in (".sqlite", ".sqlite3", ".db") or path.name.endswith(("-journal", "-wal", "-shm")):
                runtime.need(path in (ORIGINAL_DATABASE,
                    *(ORIGINAL_DATABASE.with_name(ORIGINAL_DATABASE.name + suffix) for suffix in ("-journal", "-wal", "-shm"))),
                    "EXISTING_PROJECT_CLI_UNRELATED_DATABASE_OPEN_REFUSED")

    sys.addaudithook(guard)
    return counters, trace
