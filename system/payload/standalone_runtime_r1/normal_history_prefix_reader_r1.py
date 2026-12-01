"""Root-selected exact consumed61 history in the original normal lifecycle.

No abnormal controller/claim creation; original ledger, counters and Store rules stand.
"""
from __future__ import annotations
from application_endpoints_r1 import current_application_ports
from dataclasses import replace
import datetime as _native_datetime
import os
from pathlib import Path
import re
import subprocess
import sys
import threading

ORIGINAL_MODULES = {
    'standalone_core': 'standalone_r1/standalone_core.py',
    'owner_lifecycle': 'standalone_r1/owner_lifecycle.py',
    'mas_with_normal_web': 'standalone_web_close_r2/mas_with_normal_web.py',
    'mas_standalone': 'standalone_r1/mas_standalone.py',
}

class _CurrentServeControl:
    """Transient binding to this original serve lock/session; no authority grant."""
    def __init__(self, controller, supervisor, port):
        controller.core.need(supervisor is controller.supervisor and port == 44939,
                             "RECOVERY_EXACT_CURRENT_SERVE_CONTROL_REQUIRED")
        self.controller, self.supervisor = controller, supervisor
        self.session, self.pid, self.port = supervisor.session, os.getpid(), port

    def snapshot(self, core, runtime, original_processes):
        controller = self.controller
        core.need(type(controller) is _NormalHistoryReader and controller.core is core
                  and controller.serve_control is self and not controller.closed
                  and controller.supervisor is self.supervisor
                  and self.session == self.supervisor.session
                  and type(self.session) is str and re.fullmatch(r"[a-f0-9]{32}", self.session)
                  and self.pid == os.getpid() and self.port == 44939
                  and Path(runtime) == controller.runtime
                  and _equal(core, original_processes, _recovery_processes(controller))
                  and controller.thread_id == threading.get_ident()
                  and controller.selection.scope == controller.selection.pool.scope,
                  "RECOVERY_CURRENT_SERVE_SESSION_SCOPE_OR_THREAD_CHANGED")
        lock, stream = controller.lock_object, controller.lock_stream
        core.need(lock is not None and type(lock) is core.LifetimeLock
                  and stream is not None and lock.stream is stream and not stream.closed
                  and lock.path == controller.lifecycle.root / "supervisor.lock",
                  "RECOVERY_CURRENT_SERVE_REAL_LIFETIME_LOCK_REQUIRED")
        held, named = os.fstat(stream.fileno()), core.no_reparse(lock.path).stat()
        core.need((held.st_dev, held.st_ino, held.st_nlink) == controller.lock_identity
                  == (named.st_dev, named.st_ino, named.st_nlink) and held.st_nlink == 1,
                  "RECOVERY_CURRENT_SERVE_LIFETIME_IDENTITY_CHANGED")
        return {"address": "127.0.0.1", "pid": self.pid, "port": self.port}

def _native_utc_identity(need, text):
    need(type(text) is str, "RECOVERY_NATIVE_CREATION_UNKNOWN")
    match = re.fullmatch(r"(\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2})(?:\.(\d{1,7}))?(?:Z|\+00:00)", text)
    need(match is not None, "RECOVERY_NATIVE_CREATION_UNKNOWN")
    try:
        _native_datetime.datetime.fromisoformat(match.group(1))
    except ValueError:
        need(False, "RECOVERY_NATIVE_CREATION_UNKNOWN")
    # Preserve Windows' 100ns precision; lexical UTC variants do not mean reuse.
    return match.group(1), (match.group(2) or "").ljust(7, "0")

def _native_absolute_identity_path(need, value):
    need(type(value) is str and bool(value) and "\x00" not in value,
         "RECOVERY_NATIVE_EXECUTABLE_UNKNOWN")
    value = value.replace("\\", "/")
    if value.startswith(("//?/", "/??/")):
        value = value[4:]
    need(re.fullmatch(r"[A-Za-z]:/[^\x00]+", value) is not None
         and all(part not in ("", ".", "..") for part in value.split("/")[1:]),
         "RECOVERY_NATIVE_EXECUTABLE_UNKNOWN")
    return value.casefold()

def _native_complete_identity(need, value):
    fields = {"pid", "parent_pid", "executable", "command_line", "created_utc"}
    need(type(value) is dict and fields <= set(value)
         and type(value["pid"]) is int and value["pid"] > 0
         and type(value["parent_pid"]) is int and value["parent_pid"] >= 0
         and type(value["command_line"]) is str and bool(value["command_line"])
         and "\x00" not in value["command_line"], "RECOVERY_COMPLETE_NATIVE_IDENTITY_UNKNOWN")
    return (value["pid"], value["parent_pid"],
            _native_absolute_identity_path(need, value["executable"]), value["command_line"],
            _native_utc_identity(need, value["created_utc"]))

def _native_unrelated_pid_reuse(need, runtime, expected, observed):
    before = _native_complete_identity(need, expected)
    after = _native_complete_identity(need, observed)
    need(before[0] == after[0], "RECOVERY_NATIVE_PID_IDENTITY_JOIN_CHANGED")
    need(before != after and before[4] != after[4],
         "RECOVERY_ORIGINAL_NATIVE_PROCESS_STILL_PRESENT_OR_IDENTITY_UNKNOWN")
    root = _native_absolute_identity_path(need, str(runtime).rstrip("/\\"))
    command = observed["command_line"].replace("\\", "/").casefold()
    executable = after[2]
    runtime_process = executable == root or executable.startswith(root + "/") or root in command
    residual_owner = ("material_pipeline_integration_r1.runner" in command
                      and re.search(r"(?:^|\s)--run(?:\s|$)", command) is not None
                      and re.search(r"(?:^|\s)--watch(?:\s|$)", command) is not None)
    need(not runtime_process and not residual_owner,
         "RECOVERY_REUSED_PID_IS_RUNTIME_OR_RESIDUAL_OWNER_OR_UNCLASSIFIED")
    return True

def fresh_recovery_absence(core, runtime, original_processes, *, _serve_control=None):
    """One bounded successful native query, at execution only; no SDK/DB query."""
    core.need(os.name == "nt", "RECOVERY_WINDOWS_NATIVE_ABSENCE_REQUIRED")
    core.need(type(original_processes) is list and len(original_processes) == 7
              and {row["role"] for row in original_processes} == ROLES
              and all(type(row["identity"]["pid"]) is int and row["identity"]["pid"] > 0
                      for row in original_processes), "RECOVERY_SEVEN_ORIGINAL_IDENTITIES_REQUIRED")
    pids = [row["identity"]["pid"] for row in original_processes]
    core.need(len(set(pids)) == 7, "RECOVERY_SEVEN_ORIGINAL_IDENTITIES_REQUIRED")
    current_control = None
    if _serve_control is not None:
        core.need(type(_serve_control) is _CurrentServeControl, "RECOVERY_CURRENT_SERVE_CONTROL_TYPE_REQUIRED")
        current_control = _serve_control.snapshot(core, runtime, original_processes)
    script = r"""
$ErrorActionPreference='Stop'
if ($PSVersionTable.PSEdition -ne 'Core' -or $PSVersionTable.PSVersion.Major -ne 7 -or $PSVersionTable.PSVersion.PreReleaseLabel) { throw 'STABLE_POWERSHELL_7_REQUIRED' }
$masOldPids=@(PID_VECTOR)
$masPorts=@(PORT_VECTOR)
$masRuntime='RUNTIME_LITERAL'
$masProcesses=@(Get-CimInstance Win32_Process -ErrorAction Stop | Where-Object { $_.ProcessId -in $masOldPids -or (($_.ExecutablePath -and $_.ExecutablePath.StartsWith($masRuntime,[StringComparison]::OrdinalIgnoreCase)) -and $_.CommandLine -match '(?:^|\s)--run(?:\s|$)' -and $_.CommandLine -match '(?:^|\s)--watch(?:\s|$)') } | ForEach-Object { [ordered]@{pid=[int]$_.ProcessId;executable=$_.ExecutablePath;command_line=$_.CommandLine;created_utc=$_.CreationDate.ToUniversalTime().ToString('o');parent_pid=[int]$_.ParentProcessId} })
$masListeners=@(Get-NetTCPConnection -State Listen -ErrorAction Stop | Where-Object {$_.LocalPort -in $masPorts} | ForEach-Object { [ordered]@{address=$_.LocalAddress;port=[int]$_.LocalPort;pid=[int]$_.OwningProcess} })
[ordered]@{processes=$masProcesses;listeners=$masListeners}|ConvertTo-Json -Depth 5 -Compress
""".replace("PID_VECTOR", ",".join(map(str, pids))).replace("PORT_VECTOR", ",".join(map(str, current_application_ports())))
    script = script.replace("RUNTIME_LITERAL", str(runtime).replace("'", "''"))
    result = subprocess.run([core.pwsh_executable(), "-NoLogo", "-NoProfile", "-NonInteractive", "-Command", script],
            capture_output=True, timeout=20, creationflags=core.hidden_flags())
    core.need(result.returncode == 0, "RECOVERY_FRESH_NATIVE_ABSENCE_UNKNOWN")
    observed = core.document(result.stdout.decode("utf-8-sig"))
    core.need(type(observed) is dict and set(observed) == {"processes", "listeners"}
              and type(observed["processes"]) is list and type(observed["listeners"]) is list,
              "RECOVERY_FRESH_NATIVE_CLASSIFICATION_UNKNOWN")
    expected = {row["identity"]["pid"]: row["identity"] for row in original_processes}
    seen = set()
    for process in observed["processes"]:
        core.need(type(process) is dict and type(process.get("pid")) is int
                  and process["pid"] in expected and process["pid"] not in seen,
                  "RECOVERY_ORIGINAL_PROCESS_PORT_OR_RESIDUAL_OWNER_PRESENT")
        seen.add(process["pid"])
        _native_unrelated_pid_reuse(core.need, runtime, expected[process["pid"]], process)
    if _serve_control is None:
        core.need(observed["listeners"] == [],
                  "RECOVERY_ORIGINAL_PROCESS_PORT_OR_RESIDUAL_OWNER_PRESENT")
    else:
        core.need(_serve_control.snapshot(core, runtime, original_processes) == current_control
                  and observed["listeners"] == [current_control],
                  "RECOVERY_ONLY_THIS_LOCKED_CURRENT_SERVE_LOOPBACK_CONTROL_ALLOWED")


SCHEMA = "mas-original-owner-exact-normal-history-prefix/1.0"
PURPOSE = "validate_exact_consumed61_prefix_for_original_normal_reader"
KEYS = {"schema_version", "fixture_only", "purpose", "current_binding", "mode_id", "owner_scope",
        "original_store", "implementation_ref", "historical_ledger_ref", "historical_prefix_sha256",
        "historical_disposition_ref", "original_disposition_ref", "consumed_claim_copy_ref",
        "consumed_claim_ref", "historical_source_identity", "successor", "normal_start_prior"}
CLAIM_KEYS = {"schema_version", "fixture_only", "disposition_ref", "disposition_id", "original_attempt",
              "prior_observed", "source_identity", "current_binding", "mode_id", "owner_scope",
              "root_profile_sha256", "command", "stdout_path"}
PORTS = [43808, 44909, 44919, 44929, 44939, 54949]
ROLES = {"supervisor", "supervisor_launcher", "owner_launcher", "owner_native", "api_launcher", "api_native", "web_native"}


def _equal(core, left, right):
    return core.canonical(left) == core.canonical(right)


def consumed_tail_refs(value, need):
    rows = value.get('consumed_unexpected_tail_refs', [])
    need(type(rows) is list and ('consumed_unexpected_tail_refs' not in value or
         bool(rows) and 'unexpected_tail_recovery_ref' in value),
         'NORMAL_HISTORY_EXACT_CONSUMED_TAIL_LIST_REQUIRED')
    paths, claims = set(), set()
    for row in rows:
        need(type(row) is dict and set(row) == {'disposition_ref', 'consumed_claim_ref'},
             'NORMAL_HISTORY_EXACT_CONSUMED_TAIL_ENTRY_REQUIRED')
        disposition, claim = row['disposition_ref'], row['consumed_claim_ref']
        need(type(disposition) is dict and set(disposition) == {'relative_path', 'bytes', 'sha256'}
             and type(disposition['relative_path']) is str
             and not Path(disposition['relative_path']).is_absolute()
             and '\\' not in disposition['relative_path'] and ':' not in disposition['relative_path']
             and all(part not in ('', '.', '..') for part in disposition['relative_path'].split('/'))
             and type(claim) is dict and set(claim) == {'path', 'bytes', 'sha256'}
             and type(claim['path']) is str and Path(claim['path']).is_absolute(),
             'NORMAL_HISTORY_EXACT_CONSUMED_TAIL_REFS_REQUIRED')
        for ref in (disposition, claim):
            need(type(ref['bytes']) is int and ref['bytes'] > 0
                 and type(ref['sha256']) is str and re.fullmatch('[a-f0-9]{64}', ref['sha256']),
                 'NORMAL_HISTORY_EXACT_CONSUMED_TAIL_PIN_REQUIRED')
        need(disposition['relative_path'] not in paths and claim['path'] not in claims
             and disposition != value['unexpected_tail_recovery_ref'],
             'NORMAL_HISTORY_DUPLICATE_OR_ACTIVE_CONSUMED_TAIL_REFUSED')
        paths.add(disposition['relative_path'])
        claims.add(claim['path'])
    return rows


def validate_acceptance(value, *, core, source_scope, config, prefix, disposition, claim):
    """Current exact Root DATA, with historical authority kept historical."""
    need = core.need
    need(type(value) is dict and set(value) - {'generic_restart_contract_ref', 'consumed_unexpected_tail_refs', 'retired_unobserved_disposition_ref', 'normal_partial_history_continuation_ref'} in
         (KEYS, KEYS | {"unexpected_tail_recovery_ref"},
          KEYS | {"unexpected_tail_recovery_ref", "consumed_tail_claim_ref"}) and value["schema_version"] == SCHEMA
         and value["fixture_only"] is False and value["purpose"] == PURPOSE,
         "NORMAL_HISTORY_EXACT_CURRENT_ROOT_DATA_REQUIRED")
    consumed_tail_refs(value, need)
    if 'consumed_tail_claim_ref' in value:
        consumed = value['consumed_tail_claim_ref']
        need(type(consumed) is dict and set(consumed) == {'path', 'bytes', 'sha256'}
             and type(consumed['path']) is str and Path(consumed['path']).is_absolute()
             and type(consumed['bytes']) is int and consumed['bytes'] > 0
             and type(consumed['sha256']) is str and re.fullmatch(r'[a-f0-9]{64}', consumed['sha256']),
             'NORMAL_HISTORY_EXACT_CONSUMED_TAIL_CLAIM_REF_REQUIRED')
    need(value["mode_id"] == source_scope.mode_id == "material_mode"
         and _equal(core, value["current_binding"], core.document(source_scope.current_binding))
         and _equal(core, value["owner_scope"], core.document(source_scope.owner_scope))
         and _equal(core, value["original_store"], config["original_store"]),
         "NORMAL_HISTORY_CURRENT_MODE_SCOPE_OR_STORE_CHANGED")
    need(type(prefix) is dict and set(prefix) == {"schema_version", "fixture_only", "baseline_total", "observed_total", "attempts"}
         and prefix["schema_version"] == "mas-standalone-original-owner-lifecycle/1.0"
         and prefix["fixture_only"] is False and prefix["baseline_total"] == 9 and type(prefix["observed_total"]) is int
         and type(prefix["attempts"]) is list and bool(prefix["attempts"])
         and core.digest(core.canonical(prefix)) == value["historical_prefix_sha256"],
         "NORMAL_HISTORY_EXACT_ACCEPTED_PREFIX_REQUIRED")
    need(type(disposition) is dict and disposition.get("schema_version") == "mas-original-owner-unexpected-termination-disposition/1.0"
         and disposition.get("fixture_only") is False and disposition.get("observed_total") == prefix["observed_total"]
         and disposition.get("normal_close_proven") is False and disposition.get("original_Popen_exit_code") == "unknown"
         and _equal(core, prefix["attempts"][-1], disposition.get("original_attempt"))
         and disposition["original_attempt"].get("closed_verified") is False
         and type(disposition["original_attempt"].get("prior_observed")) is int
         and disposition["original_attempt"].get("prior_observed") + 1 == prefix["observed_total"]
         and disposition["original_attempt"].get("actual_constructor_calls") == 1
         and disposition["mode_id"] == value["mode_id"]
         and _equal(core, disposition["owner_scope"], value["owner_scope"])
         and _equal(core, disposition["original_store"], value["original_store"]),
         "NORMAL_HISTORY_ORIGINAL61_IDENTITY_OR_SCOPE_CHANGED")
    need(type(claim) is dict and set(claim) == CLAIM_KEYS
         and claim["schema_version"] == "mas-original-owner-unexpected-termination-claim/1.0"
         and claim["fixture_only"] is False and claim["prior_observed"] == prefix["observed_total"]
         and _equal(core, claim["disposition_ref"], value["original_disposition_ref"])
         and claim["disposition_id"] == disposition["disposition_id"]
         and _equal(core, claim["original_attempt"], disposition["original_attempt"])
         and _equal(core, claim["source_identity"], value["historical_source_identity"])
         and _equal(core, claim["current_binding"], disposition["current_binding"])
         and claim["mode_id"] == value["mode_id"]
         and _equal(core, claim["owner_scope"], value["owner_scope"]),
         "NORMAL_HISTORY_EXACT_CONSUMED_CLAIM_REQUIRED")
    need(all(value["historical_disposition_ref"][key] == value["original_disposition_ref"][key] for key in ("bytes", "sha256"))
         and all(value["consumed_claim_copy_ref"][key] == value["consumed_claim_ref"][key] for key in ("bytes", "sha256")),
         "NORMAL_HISTORY_ORIGINAL_AND_RETAINED_COPY_PINS_CHANGED")
    successor = value["successor"]
    need(type(successor) is dict and set(successor) == {"observed_total", "attempt_id", "session_id", "stdout_path", "root_profile_sha256", "original_processes"}
         and successor["observed_total"] == prefix["observed_total"] + 1
         and type(value["normal_start_prior"]) is int
         and value["normal_start_prior"] >= successor["observed_total"]
         and all(type(successor[key]) is str and re.fullmatch(r"[a-f0-9]{32}", successor[key]) for key in ("attempt_id", "session_id"))
         and successor["stdout_path"] == claim["stdout_path"]
         and successor["root_profile_sha256"] == claim["root_profile_sha256"]
         and type(successor["original_processes"]) is list and len(successor["original_processes"]) == 7
         and {row["role"] for row in successor["original_processes"]} == ROLES
         and len({row["identity"]["pid"] for row in successor["original_processes"]}) == 7,
         "NORMAL_HISTORY_EXACT_CONSUMED_SUCCESSOR62_REQUIRED")
    for row in successor["original_processes"]:
        need(type(row) is dict and set(row) == {"role", "identity"}
             and type(row["identity"]) is dict
             and set(row["identity"]) == {"role", "pid", "parent_pid", "executable", "command_line", "created_utc"}
             and row["identity"]["role"] == row["role"], "NORMAL_HISTORY_COMPLETE_SUCCESSOR_IDENTITIES_REQUIRED")
        _native_complete_identity(need, row["identity"])
    return value


PARTIAL_HISTORY_SCHEMA = "mas-original-owner-normal-partial-history-continuation/1.0"


def read_normal_partial_history(selection, current, retired, *, need, document):
    """Decode only explicitly selected, retained normal-continuation history."""
    reference = current.get("normal_partial_history_continuation_ref")
    if reference is None:
        return None
    value = document(selection.read_ref(reference))
    fields = {"schema_version", "fixture_only", "owning_interface_ref", "closed_ledger_ref",
              "closed_state_ref", "normal_close_native_ref", "consumed_claim_copy_ref", "consumed_claim_ref"}
    need(type(value) is dict and set(value) == fields and value["schema_version"] == PARTIAL_HISTORY_SCHEMA
         and value["fixture_only"] is False and "retired_unobserved_disposition_ref" in current,
         "NORMAL_PARTIAL_EXACT_SELECTED_DATA_REQUIRED")
    documents, raw = {}, {}
    for key in ("owning_interface_ref", "closed_ledger_ref", "closed_state_ref",
                "normal_close_native_ref", "consumed_claim_copy_ref"):
        ref = value[key]
        need(type(ref) is dict and set(ref) == {"relative_path", "bytes", "sha256"},
             "NORMAL_PARTIAL_SELECTED_REFERENCE_REQUIRED")
        raw[key] = selection.read_ref(ref)
        documents[key] = document(raw[key])
    root, archive, stopped, native, claim = (documents[key] for key in (
        "owning_interface_ref", "closed_ledger_ref", "closed_state_ref", "normal_close_native_ref", "consumed_claim_copy_ref"))
    need(root.get("schema_version") == "structure-g2-normal-close-partial-history-continuation-interface/1.0"
         and root.get("status") == "ISSUED_SCOPED_NORMAL_CONTINUATION_SEMANTICS_ACTUAL_NEXT_SOURCE_AND_INSTALLATION_NOT_YET_PROVIDED"
         and root.get("issuer", {}).get("role") == "structure_control",
         "NORMAL_PARTIAL_OWNING_INTERFACE_REQUIRED")
    facts, refs = root["actual_verified_facts"], root["actual_verified_closure_refs"]
    for local, original in (("closed_ledger_ref", refs["archived_closed_metadata"]["owner-lifecycle.json"]),
                            ("closed_state_ref", refs["archived_closed_metadata"]["state.json"]),
                            ("normal_close_native_ref", refs["native_final"])):
        need(all(value[local][key] == original[key] for key in ("bytes", "sha256")),
             "NORMAL_PARTIAL_OWNING_RAW_EVIDENCE_PIN_CHANGED")
    quality = root["history_and_counter_data_contract"]["required_carried_quality"]
    recovery = sys.modules.get("unexpected_termination_recovery_r1")
    need(recovery is not None and recovery.is_retired_unobserved(retired),
         "NORMAL_PARTIAL_EXACT_RETIRED_HISTORY_REQUIRED")
    need(type(archive) is dict and archive.get("schema_version") == "mas-standalone-original-owner-lifecycle/1.0"
         and archive.get("fixture_only") is False and archive.get("baseline_total") == 9
         and type(archive.get("attempts")) is list and len(archive["attempts"]) >= 2
         and type(archive.get("observed_total")) is int
         and quality == facts["constructor_history"]
         == recovery.retired_constructor_history(retired, need, archive["observed_total"]),
         "NORMAL_PARTIAL_ARCHIVE_OR_QUALITY_CHANGED")
    first, last = archive["attempts"][-2:]
    need(first == retired["original_attempt"] and first["actual_constructor_calls"] is None
         and first["closed_verified"] is False
         and sum(row.get("attempt_id") == first["attempt_id"] for row in archive["attempts"]) == 1
         and last["attempt_id"] == facts["closed_attempt_id"]
         and last["actual_constructor_calls"] == facts["current_attempt_actual_constructor_calls"] == 1
         and type(last["actual_constructor_calls"]) is int and last["closed_verified"] is True
         and last["prior_observed"] == retired["observed_total"]
         and last["prior_observed"] + 1 == archive["observed_total"]
         and stopped.get("session_id") == facts["closed_session_id"]
         and stopped.get("operation") == facts["supervisor_operation"] == "late_original_stop_completed",
         "NORMAL_PARTIAL_EXACT_NORMAL_CLOSED_PREDECESSOR_REQUIRED")
    need(native.get("status") == facts["native_status"] == "VERIFIED_KNOWN_PID_ABSENCE_AND_ORIGINAL_NORMAL_CLOSE"
         and native.get("original_attempt_id") == last["attempt_id"]
         and native.get("original_session_id") == stopped["session_id"]
         and native.get("constructor_history") == quality
         and native.get("new_lifetime_actual_constructor_calls") == 1
         and native.get("original_owner_sdk_close", {}).get("owner_close_returned") is True
         and native["original_owner_sdk_close"].get("owner_close_unknown") is False
         and native["original_owner_sdk_close"].get("close_error") is None,
         "NORMAL_PARTIAL_ORIGINAL_NORMAL_CLOSE_PROOF_REQUIRED")
    known, absent = native.get("known_original_processes"), native.get("known_pid_absence")
    need(type(known) is list and len(known) == 7 and {row.get("role") for row in known} == ROLES
         and all(type(row) is dict and set(row) == {"role", "pid"}
                 and type(row["pid"]) is int and row["pid"] > 0 for row in known)
         and len({row["pid"] for row in known}) == 7
         and absent == [{**row, "observed": None} for row in known],
         "NORMAL_PARTIAL_SEVEN_KNOWN_PID_ABSENCE_REQUIRED")
    original_ref = value["consumed_claim_ref"]
    need(type(original_ref) is dict and set(original_ref) == {"path", "bytes", "sha256"}
         and type(original_ref["path"]) is str and Path(original_ref["path"]).is_absolute()
         and all(original_ref[key] == value["consumed_claim_copy_ref"][key] for key in ("bytes", "sha256"))
         and type(claim) is dict and set(claim) == CLAIM_KEYS | {"failure_stage", "constructor_history"}
         and claim["schema_version"] == "mas-original-owner-unexpected-termination-claim/1.0"
         and claim["fixture_only"] is False and claim["failure_stage"] == recovery.RETIRED_FAILURE_STAGE
         and claim["disposition_ref"] == current["retired_unobserved_disposition_ref"]
         and claim["disposition_id"] == retired["disposition_id"]
         and claim["original_attempt"] == retired["original_attempt"]
         and claim["prior_observed"] == retired["observed_total"]
         and claim["source_identity"] == facts["selected_closed_build"]
         and claim["root_profile_sha256"] == facts["historical_root_profile_sha256"]
         == last["root_profile_sha256"]
         and claim["stdout_path"] == last["stdout_path"]
         and claim["constructor_history"] == recovery.retired_constructor_history(retired, need)
         and all(claim[key] == retired[key] for key in ("current_binding", "mode_id", "owner_scope")),
         "NORMAL_PARTIAL_CONSUMED_HISTORICAL_CLAIM_CHANGED")
    processes = [{"role": row["role"], "identity": {"role": row["role"], "pid": row["pid"],
                  "parent_pid": None, "executable": None, "command_line": None, "created_utc": None}}
                 for row in known]
    return {"value": value, "ledger": archive, "quality": quality, "claim": claim,
            "claim_raw": raw["consumed_claim_copy_ref"], "original_processes": processes}


def selected_partial_constructor_history(partial, retired, need, known_observed):
    """The original callback verifies this command prior against current history."""
    need(type(known_observed) is int and known_observed >= partial["ledger"]["observed_total"],
         "NORMAL_PARTIAL_KNOWN_OBSERVED_PRIOR_ROLLBACK")
    return sys.modules["unexpected_termination_recovery_r1"].retired_constructor_history(retired, need, known_observed)


def _recovery_processes(controller):
    if getattr(controller, "generic_contract", None) is not None:
        return controller.generic_context["original_processes"]
    partial = getattr(controller, "normal_partial_history", None)
    if partial is not None:
        return partial["original_processes"]
    retired = getattr(controller, "retired_unobserved_recovery", None)
    if retired is not None:
        return retired.value["original_processes"]
    tail = getattr(controller, "tail_recovery", None)
    return (tail.value["original_processes"] if tail is not None
            else controller.value["successor"]["original_processes"])


def _fresh_absence(controller):
    if getattr(controller, "generic_contract", None) is not None:
        result = sys.modules["unexpected_termination_recovery_r1"].fresh_generic_restart_absence(
            controller.core, controller.runtime, _recovery_processes(controller),
            _serve_control=controller.serve_control, _lifetime=controller.lock_object)
        controller.generic_native = result
        return result
    if getattr(controller, "normal_partial_history", None) is not None:
        recovery = sys.modules["unexpected_termination_recovery_r1"]
        return recovery.fresh_recovery_absence(controller.core, controller.runtime,
            _recovery_processes(controller), _serve_control=controller.serve_control,
            native_identity_policy=recovery.PARTIAL_NATIVE_IDENTITY_POLICY, _lifetime=controller.lock_object)
    retired = getattr(controller, "retired_unobserved_recovery", None)
    if retired is not None:
        return retired.fresh_absence()
    tail = getattr(controller, "tail_recovery", None)
    if tail is not None:
        return tail.fresh_absence()
    return fresh_recovery_absence(controller.core, controller.runtime,
        _recovery_processes(controller), _serve_control=controller.serve_control)


class _NormalHistoryReader:
    def __init__(self, original, supervisor, selection, value, prefix, disposition, claim_raw):
        self.original, self.supervisor, self.selection, self.value = original, supervisor, selection, value
        self.core, self.lifecycle_module = sys.modules["standalone_core"], sys.modules["owner_lifecycle"]
        self.lifecycle, self.runtime = supervisor.lifecycle, Path(__file__).parent.parent
        self.prefix, self.disposition, self.claim_raw = prefix, disposition, claim_raw
        self.old_load, self.old_serve = self.lifecycle._load, original.serve
        self.normal_caller = sys.modules["mas_with_normal_web"]
        self.old_captured_serve, self.old_lock_type = self.normal_caller.serve, self.core.LifetimeLock
        self.old_admission_close = supervisor.admission.close
        self.old_preflight = supervisor.preflight
        self.owner = next(row for row in supervisor.services if row.name == "owner")
        self.lock_object = self.lock_stream = self.lock_identity = self.thread_id = None
        self.closed, self.serve_control = False, None
        self.tail_recovery = None
        self.retired_unobserved_recovery = None
        self.normal_partial_history = None
        self.consumed_tail_recoveries = {}
        self.generic_contract = self.generic_context = self.generic_native = None

    def constructor_history(self, state=None):
        if self.generic_contract is not None:
            state = self.load() if state is None else state
            return sys.modules["unexpected_termination_recovery_r1"].generic_restart_metadata(
                self.core.canonical(state), self.generic_prior_state_raw, core=self.core)["constructor_history"]
        retired = self.retired_unobserved_recovery
        if retired is None:
            return None
        state = self.load() if state is None else state
        return retired.constructor_history(state["observed_total"])

    def _checked_consumed_tail(self, tail, reference, state, index):
        core, module = self.core, self.lifecycle_module
        expected_path = self.lifecycle.root / ('unexpected-termination-' + tail.value['disposition_id'] + '.claim.json')
        core.need(Path(reference['path']) == expected_path, 'NORMAL_HISTORY_CONSUMED_TAIL_CLAIM_PATH_CHANGED')
        pinned, raw = module.file_pin(expected_path)
        core.need(pinned == reference, 'NORMAL_HISTORY_CONSUMED_TAIL_CLAIM_BYTES_CHANGED')
        claim = core.document(raw)
        base = tail._claim_base()
        # These three claim fields retain the exact historical issuance, as in
        # the existing consumed-tail controller; they never become this build.
        historical_fields = {'source_identity', 'disposition_ref', 'root_profile_sha256'}
        core.need(raw == core.canonical(claim) and type(claim) is dict and set(claim) == CLAIM_KEYS
                  and all(_equal(core, claim[key], item) for key, item in base.items()
                          if key not in historical_fields), 'NORMAL_HISTORY_CONSUMED_TAIL_CLAIM_CHANGED')
        source, disposition = claim['source_identity'], claim['disposition_ref']
        core.need(type(source) is dict and set(source) == {'commit', 'tree', 'members_sha256'}
                  and all(type(source[key]) is str and re.fullmatch('[a-f0-9]{40}', source[key])
                          for key in ('commit', 'tree'))
                  and type(source['members_sha256']) is str and re.fullmatch('[a-f0-9]{64}', source['members_sha256'])
                  and type(disposition) is dict and set(disposition) == {'relative_path', 'bytes', 'sha256'}
                  and disposition['relative_path'] == tail.disposition_ref['relative_path']
                  and type(disposition['bytes']) is int and disposition['bytes'] > 0
                  and type(disposition['sha256']) is str and re.fullmatch('[a-f0-9]{64}', disposition['sha256'])
                  and type(claim['root_profile_sha256']) is str and re.fullmatch('[a-f0-9]{64}', claim['root_profile_sha256']),
                  'NORMAL_HISTORY_CONSUMED_TAIL_ISSUANCE_CHANGED')
        successors = state['attempts'][index + 1:]
        expected_command = [str(self.original.PYTHON), '-B', '-X', 'utf8', '-m',
                            'material_pipeline_integration_r1.runner', '--run', '--watch', '--interval', '30',
                            '--prior-owner-constructors', str(tail.value['observed_total'])]
        core.need(bool(successors) and _equal(core, claim['command'], expected_command)
                  and successors[0]['stdout_path'] == claim['stdout_path']
                  and successors[0]['root_profile_sha256'] == claim['root_profile_sha256']
                  and successors[0]['prior_observed'] == tail.value['observed_total']
                  and successors[0]['actual_constructor_calls'] == 1 and successors[0]['closed_verified'] is True
                  and sum(row.get('stdout_path') == claim['stdout_path'] for row in state['attempts']) == 1,
                  'NORMAL_HISTORY_CONSUMED_TAIL_NORMAL_SUCCESSOR_REQUIRED')

    def _checked_consumed_retired(self, state, index):
        partial, core = self.normal_partial_history, self.core
        archive = partial["ledger"]
        core.need(state["attempts"][:len(archive["attempts"])] == archive["attempts"]
                  and index == len(archive["attempts"]) - 2
                  and state["observed_total"] >= archive["observed_total"],
                  "NORMAL_PARTIAL_IMMUTABLE_CLOSED_PREFIX_CHANGED")
        controller = self.retired_unobserved_recovery
        reference = partial["value"]["consumed_claim_ref"]
        core.need(Path(reference["path"]) == controller.claim_path,
                  "NORMAL_PARTIAL_CONSUMED_CLAIM_PATH_CHANGED")
        pin, data = self.lifecycle_module.file_pin(controller.claim_path)
        core.need(pin == reference and data == partial["claim_raw"]
                  and data == core.canonical(partial["claim"])
                  and partial["claim"]["command"] == list(sys.modules["unexpected_termination_recovery_r1"]._original_owner_command(
                      self.original, controller.value["observed_total"])),
                  "NORMAL_PARTIAL_CONSUMED_CLAIM_BYTES_OR_COMMAND_CHANGED")

    def _current(self, *, fresh):
        core = self.core
        core.need(not self.closed and self.thread_id == threading.get_ident()
                  and self.lock_object is not None and self.lock_stream is not None
                  and self.lock_object.stream is self.lock_stream and not self.lock_stream.closed,
                  "NORMAL_HISTORY_ORIGINAL_LIFETIME_LOCK_NOT_HELD")
        stream = os.fstat(self.lock_stream.fileno())
        named = core.no_reparse(self.lock_object.path).stat()
        core.need((stream.st_dev, stream.st_ino, stream.st_nlink) == self.lock_identity
                  == (named.st_dev, named.st_ino, named.st_nlink) and stream.st_nlink == 1,
                  "NORMAL_HISTORY_ORIGINAL_LIFETIME_LOCK_IDENTITY_CHANGED")
        self.selection.replay()
        core.need(self.selection.scope == self.selection.pool.scope, "NORMAL_HISTORY_SOURCE_SCOPE_CHANGED")
        self.supervisor.admission.replay()
        core.need(_equal(core, self.value["current_binding"], core.document(self.selection.scope.current_binding))
                  and self.value["mode_id"] == self.selection.scope.mode_id
                  and _equal(core, self.value["owner_scope"], core.document(self.selection.scope.owner_scope))
                  and _equal(core, self.value["original_store"], self.lifecycle.config["original_store"]),
                  "NORMAL_HISTORY_CURRENT_SCOPE_OR_STORE_CHANGED")
        self.original.check_store_physical(self.lifecycle.config, read_header=False)
        if fresh:
            if self.generic_contract is not None:
                self.generic_context = sys.modules["unexpected_termination_recovery_r1"].generic_restart_metadata(
                    self.lifecycle.path.read_bytes(), (self.lifecycle.root / "state.json").read_bytes(), core=core)
            _fresh_absence(self)

    def _load_checked(self, state):
        core, module = self.core, self.lifecycle_module
        self._current(fresh=True)
        if self.generic_contract is not None:
            archive = self.normal_partial_history["ledger"]
            core.need(type(state) is dict and state.get("schema_version") == module.LIFECYCLE_SCHEMA
                and state.get("fixture_only") is False and state.get("baseline_total") == archive["baseline_total"]
                and type(state.get("attempts")) is list
                and state["attempts"][:len(archive["attempts"])] == archive["attempts"],
                "GENERIC_RESTART_ACCEPTED_HISTORICAL_PREFIX_CHANGED")
            sys.modules["unexpected_termination_recovery_r1"].generic_restart_metadata(
                core.canonical(state), self.generic_prior_state_raw, core=core)
            self._current(fresh=True)
            return state
        core.need(state.get("schema_version") == module.LIFECYCLE_SCHEMA and state.get("fixture_only") is False
                  and type(state.get("baseline_total")) is int and state["baseline_total"] == 9,
                  "ORIGINAL_OWNER_LIFECYCLE_SCHEMA_REQUIRED")
        anchor = core.document(self.lifecycle.started_path.read_bytes())
        core.need(bool(state["attempts"]) and anchor.get("schema_version") == module.LIFECYCLE_SCHEMA
                  and anchor.get("initial_prior") == 9 and anchor.get("first_attempt_id") == state["attempts"][0]["attempt_id"],
                  "OWNER_LIFECYCLE_FIRST_ATTEMPT_MISSING_NO_COUNTER_RESET")
        count = len(self.prefix["attempts"])
        prefix = {key: state[key] for key in ("schema_version", "fixture_only", "baseline_total")}
        prefix.update(observed_total=self.prefix["observed_total"], attempts=state["attempts"][:count])
        core.need(_equal(core, prefix, self.prefix)
                  and core.digest(core.canonical(prefix)) == self.value["historical_prefix_sha256"],
                  "NORMAL_HISTORY_ACCEPTED_PREFIX_CHANGED")
        total, tail_index, retired_index = 9, None, None
        retired = self.retired_unobserved_recovery
        tail = getattr(self, "tail_recovery", None)
        consumed = self.consumed_tail_recoveries
        consumed_seen = set()
        for index, attempt in enumerate(state["attempts"]):
            core.need(type(attempt["prior_observed"]) is int and attempt["prior_observed"] == total,
                      "OWNER_LIFECYCLE_HISTORY_RESET_OR_GAP")
            if index == count - 1:
                core.need(_equal(core, attempt, self.disposition["original_attempt"]), "NORMAL_HISTORY_ORIGINAL61_ATTEMPT_CHANGED")
                pin, raw = module.file_pin(attempt["stdout_path"])
                core.need(_equal(core, pin, self.disposition["original_stdout_ref"]), "NORMAL_HISTORY_ORIGINAL61_STDOUT_CHANGED")
                rows = module.events(raw)
                calls = module.observed_constructor(rows, total)
                reports = [row for row in rows if "Store_constructor_calls_this_process" in row]
                core.need(calls == 1 and core.digest(core.canonical(reports[-1])) == attempt["counter_event_sha256"],
                          "NORMAL_HISTORY_ORIGINAL61_CONSTRUCTOR_EVENT_CHANGED")
            elif retired is not None and attempt.get("attempt_id") == retired.value["original_attempt"]["attempt_id"]:
                core.need(retired_index is None and index >= count, "RETIRED_UNKNOWN_EXACT_HISTORY_POSITION_REQUIRED")
                retired_index = index
                retired._checked_retired_row(attempt, total)
                continue  # Preserve unknown history without manufacturing a zero count.
            elif attempt.get('attempt_id') in consumed:
                identity = attempt['attempt_id']
                historical_tail, claim_ref = consumed[identity]
                core.need(identity not in consumed_seen and index >= count,
                          'NORMAL_HISTORY_CONSUMED_TAIL_POSITION_CHANGED')
                consumed_seen.add(identity)
                calls = historical_tail._disposed_constructor(attempt, total)
                core.need(total + calls == historical_tail.value['observed_total'],
                          'NORMAL_HISTORY_CONSUMED_TAIL_TOTAL_CHANGED')
                self._checked_consumed_tail(historical_tail, claim_ref, state, index)
            elif tail is not None and attempt.get("attempt_id") == tail.value["original_attempt"]["attempt_id"]:
                core.need(tail_index is None and index >= count, "NORMAL_HISTORY_DECLARED_TAIL_POSITION_CHANGED")
                tail_index = index
                calls = tail._disposed_constructor(attempt, total)
            else:
                # Original normal row algorithm, including every row before/after61.
                core.need(attempt.get("closed_verified") is True, "PRIOR_OWNER_CLOSE_UNCONFIRMED_NO_RESTART")
                pin, raw = module.file_pin(attempt["stdout_pin"]["path"])
                core.need(pin == attempt["stdout_pin"], "OWNED_OWNER_CLOSED_STDOUT_CHANGED")
                rows = module.events(raw)
                calls = module.observed_constructor(rows, total)
                core.need(calls == attempt["actual_constructor_calls"], "OWNED_OWNER_CONSTRUCTOR_RECORD_CHANGED")
                if calls:
                    module.normal_close(rows)
            total += calls
        core.need(consumed_seen == set(consumed), 'NORMAL_HISTORY_CONSUMED_TAIL_MISSING')
        core.need(retired is None or retired_index is not None, 'RETIRED_UNKNOWN_DECLARED_ATTEMPT_MISSING')
        core.need(type(state.get("observed_total")) is int and state["observed_total"] == total,
                  "OWNER_LIFECYCLE_MONOTONIC_TOTAL_MISMATCH")
        successors = state["attempts"][count:]
        accepted = self.value["successor"]
        core.need(bool(successors) and successors[0]["prior_observed"] == self.prefix["observed_total"]
                  and successors[0]["attempt_id"] == accepted["attempt_id"]
                  and successors[0]["stdout_path"] == accepted["stdout_path"]
                  and successors[0]["root_profile_sha256"] == accepted["root_profile_sha256"]
                  and successors[0]["actual_constructor_calls"] == 1
                  and successors[0]["closed_verified"] is True, "NORMAL_HISTORY_EXACT_SUCCESSOR62_NOT_NORMAL_CLOSED")
        if state["observed_total"] == accepted["observed_total"]:
            stopped = core.document((self.lifecycle.root / "state.json").read_bytes())
            core.need(stopped.get("operation") == "stopped" and stopped.get("session_id") == accepted["session_id"],
                      "NORMAL_HISTORY_EXACT_SUCCESSOR62_STOPPED_SESSION_REQUIRED")
        claim_path = self.lifecycle.root / ("unexpected-termination-" + self.disposition["disposition_id"] + ".claim.json")
        original_ref = self.value["consumed_claim_ref"]
        core.need(Path(original_ref["path"]) == claim_path, "NORMAL_HISTORY_ORIGINAL_CLAIM_PATH_CHANGED")
        pin, claim_raw = module.file_pin(claim_path)
        core.need(pin == original_ref and claim_raw == self.claim_raw
                  and claim_raw == core.canonical(core.document(claim_raw)), "NORMAL_HISTORY_CONSUMED_CLAIM_BYTES_CHANGED")
        if tail is None and (retired is None or not _equal(core, state["attempts"][-1], retired.value["original_attempt"])):
            core.need(module.physical_snapshot(self.lifecycle.workspace, self.lifecycle.config["original_store"])
                      == state["attempts"][-1]["store_snapshot"], "ORIGINAL_STORE_CHANGED_AFTER_NORMAL_CLOSE")
        elif tail is not None:
            core.need(tail_index is not None and total >= tail.value["observed_total"], "NORMAL_HISTORY_DECLARED_TAIL_MISSING")
            tail._checked_successors(state, tail_index)
        if retired is not None:
            if self.normal_partial_history is None:
                retired._checked_successors(state, retired_index)
            else:
                self._checked_consumed_retired(state, retired_index)
        self._current(fresh=True)
        return state

    def load(self):
        from normal_entry_pool_bridge_r1 import protected_admission_replay
        with self.lifecycle.lock, protected_admission_replay():
            self.core.need(self.lifecycle.path.exists(), "NORMAL_HISTORY_MISSING_LEDGER_NO_RESET")
            return self._load_checked(self.core.document(self.lifecycle.path.read_bytes()))

    def _preparation_call(self, action, *arguments):
        from contextlib import ExitStack
        from normal_entry_pool_bridge_r1 import protected_admission_replay, _preserve_first_scope_failure
        with self.lifecycle.lock, ExitStack() as pending:
            pending.enter_context(protected_admission_replay())
            try:
                return action(*arguments)
            except BaseException:
                with _preserve_first_scope_failure():
                    pending.__exit__(*sys.exc_info())
                raise

    def preflight(self, observations):
        return self._preparation_call(self.old_preflight, observations)

    def owner_command(self):
        return self._preparation_call(self.owner.command)

    def _before_generic_spawn(self, child, command, state):
        core, module = self.core, self.lifecycle_module
        recovery = sys.modules["unexpected_termination_recovery_r1"]
        core.need(type(command) is tuple and command == recovery._original_owner_command(self.original, state["observed_total"]),
            "GENERIC_RESTART_ORIGINAL_OWNER_COMMAND_REQUIRED")
        operation = self.supervisor.start_operation_id
        core.need(type(operation) is str and re.fullmatch("[a-f0-9]{32}", operation),
            "GENERIC_RESTART_ORIGINAL_START_OPERATION_REQUIRED")
        ledger_pin, ledger_raw = module.file_pin(self.lifecycle.path)
        state_pin, state_raw = module.file_pin(self.lifecycle.root / "state.json")
        core.need(core.document(ledger_raw) == state, "GENERIC_RESTART_CURRENT_LEDGER_CHANGED_BEFORE_INTENT")
        context = recovery.generic_restart_metadata(ledger_raw, state_raw, core=core)
        self._current(fresh=True)
        recovery.consume_business_handoff_input(state, core=core, lifecycle_module=module, lifecycle=self.lifecycle)
        actors = self.generic_native["current_actor_identities"]
        actor = next(row for row in actors if row["pid"] == os.getpid())
        snapshot = {"schema_version": "mas-original-owner-ordinary-restart-snapshot/1.0", "fixture_only": False,
            "startup_operation_id": operation, "supervisor_session_id": self.supervisor.session,
            "source_identity": core.document(self.selection.scope.source_identity),
            "root_profile_sha256": self.lifecycle.config["_root_profile_sha256"],
            "generic_restart_contract_ref": self.value["generic_restart_contract_ref"],
            "current_binding": self.value["current_binding"], "mode_id": self.value["mode_id"],
            "owner_scope": self.value["owner_scope"], "original_store": self.value["original_store"],
            "prior_ledger_ref": ledger_pin, "prior_state_ref": state_pin,
            "prior_ledger_utf8": ledger_raw.decode("utf-8"), "prior_state_utf8": state_raw.decode("utf-8"),
            "constructor_history": context["constructor_history"], "fresh_native_observation": self.generic_native,
            "business_handoff": recovery.previous_business_handoff(state, core=core,
                lifecycle_module=module, lifecycle=self.lifecycle),
            "old_normal_close_inferred": False, "Store_recovery_status": "pending_original_SDK"}
        path = core.no_reparse(self.lifecycle.root / ("restart." + operation + ".prior.json"))
        with path.open("xb") as stream:
            raw = core.canonical(snapshot)
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
        child.ordinary_restart = {"snapshot_ref": {"path": str(path), "bytes": len(raw), "sha256": core.digest(raw)},
            "startup_operation_id": operation, "supervisor_session_id": self.supervisor.session,
            "constructor_history": context["constructor_history"], "supervisor_identity": actor}
        result = self.owner.before_spawn(child, command)
        self.selection.replay()
        return result

    def before_spawn(self, child, command):
        from normal_entry_pool_bridge_r1 import protected_admission_replay
        with self.lifecycle.lock, protected_admission_replay():
            state = self.load()
            if self.generic_contract is not None:
                return self._before_generic_spawn(child, command, state)
            tail = getattr(self, "tail_recovery", None)
            spent = tail is not None and state['attempts'][-1]['attempt_id'] != tail.value['original_attempt']['attempt_id']
            self.core.need(type(self.value["normal_start_prior"]) is int
                           and (state['observed_total'] >= self.value['normal_start_prior'] if spent
                                else state['observed_total'] == self.value['normal_start_prior']),
                           "NORMAL_HISTORY_EXACT_ROOT_BOUND_CURRENT_PRIOR_BEFORE_SPAWN_REQUIRED")
            if self.normal_partial_history is not None:
                last = state["attempts"][-1]
                self.core.need(last["closed_verified"] is True and type(last["actual_constructor_calls"]) is int
                               and last["actual_constructor_calls"] == 1,
                               "NORMAL_PARTIAL_NEW_ABNORMAL_PREDECESSOR_REFUSED")
                self._current(fresh=True)
                result = self.owner.before_spawn(child, command)
                self.selection.replay()
                return result
            if self.retired_unobserved_recovery is not None:
                return self.retired_unobserved_recovery.before_spawn(child, command)
            if tail is not None:
                return tail.before_spawn(child, command)
            self._current(fresh=True)
            result = self.owner.before_spawn(child, command)
            self.selection.replay()
            return result

    def serve(self, supervisor, port):
        core, controller, original_lock = self.core, self, self.old_lock_type
        core.need(supervisor is self.supervisor and core.LifetimeLock is original_lock
                  and not self.closed, "RECOVERY_EXACT_ORIGINAL_SERVE_REQUIRED")

        class TrackedLifetimeLock(original_lock):
            def acquire(lock):
                acquired = super().acquire()
                if acquired:
                    try:
                        core.need(controller.lock_object is None and lock.path == controller.lifecycle.root / "supervisor.lock",
                                  "RECOVERY_EXACT_ORIGINAL_LIFETIME_LOCK_REQUIRED")
                        stat = os.fstat(lock.stream.fileno())
                        controller.lock_object, controller.lock_stream = lock, lock.stream
                        controller.lock_identity = (stat.st_dev, stat.st_ino, stat.st_nlink)
                        controller.thread_id = threading.get_ident()
                    except BaseException:
                        super().close()
                        raise
                return acquired

            def close(lock):
                try:
                    return super().close()
                finally:
                    if controller.lock_object is lock:
                        controller.lock_object = controller.lock_stream = controller.lock_identity = None
                        controller.thread_id = None

        core.need(self.serve_control is None and port == 44939,
                  "RECOVERY_EXACT_SINGLE_CURRENT_SERVE_CONTROL_REQUIRED")
        self.serve_control = _CurrentServeControl(self, supervisor, port)
        core.LifetimeLock = TrackedLifetimeLock
        try:
            return self.old_serve(supervisor, port)
        finally:
            self.serve_control = None
            owned = core.LifetimeLock is TrackedLifetimeLock
            if owned:
                core.LifetimeLock = original_lock
            core.need(owned, "RECOVERY_LIFETIME_LOCK_FACTORY_OWNERSHIP_CHANGED")

    def close(self):
        self.core.need(self.lock_object is None, "NORMAL_HISTORY_LIFETIME_STILL_ACTIVE")
        try:
            return self.old_admission_close()
        finally:
            try:
                self.selection.close()
            finally:
                self.closed = True
                if getattr(self.supervisor, "preflight", None) is getattr(self, "preflight_wrapper", None):
                    self.supervisor.preflight = self.old_preflight
                command = getattr(self, "owner_command_wrapper", None)
                if command is not None:
                    self.supervisor.services = tuple(replace(row, command=self.owner.command)
                        if row.name == "owner" and row.command is command else row for row in self.supervisor.services)
                if self.lifecycle._load is self.load_wrapper:
                    self.lifecycle._load = self.old_load
                if self.original.serve is self.serve_wrapper:
                    self.original.serve = self.old_serve
                if self.normal_caller.serve is self.serve_wrapper:
                    self.normal_caller.serve = self.old_captured_serve


def bind_normal_history_reader(original, supervisor, *, selection, held):
    from normal_entry_pool_bridge_r1 import (_SelectedNormalHistory, _verify_loaded_source,
                                           _verify_current_entry_rebindings)
    core, lifecycle_module = sys.modules["standalone_core"], sys.modules["owner_lifecycle"]
    normal_caller = sys.modules.get("mas_with_normal_web")
    core.need(type(selection) is _SelectedNormalHistory and held is selection
              and type(supervisor.lifecycle) is lifecycle_module.OwnerLifecycle
              and original.serve is core.serve and normal_caller is not None and normal_caller.serve is core.serve,
              "NORMAL_HISTORY_GENUINE_ORIGINAL_FACTORY_REQUIRED")
    runtime = Path(__file__).parent.parent
    view = selection.pool.selected_runtime_build()
    rebindings = _verify_current_entry_rebindings(selection)
    for name, relative in ORIGINAL_MODULES.items():
        module = sys.modules[name]
        expected = runtime / relative
        core.need(Path(module.__file__).resolve() == expected.resolve(), "NORMAL_HISTORY_ORIGINAL_MODULE_ORIGIN_CHANGED")
        ref = view.runtime_ref(relative)
        raw = selection.read_ref(ref)
        _verify_loaded_source(module, raw, str(expected), verified_rebindings=rebindings.get(name))
    core.need(getattr(supervisor.lifecycle._load, "__self__", None) is supervisor.lifecycle
              and getattr(supervisor.lifecycle._load, "__func__", None) is lifecycle_module.OwnerLifecycle._load,
              "NORMAL_HISTORY_ORIGINAL_LOAD_METHOD_REQUIRED")
    owner = next(row for row in supervisor.services if row.name == "owner")
    core.need(getattr(owner.before_spawn, "__self__", None) is supervisor.lifecycle
              and getattr(owner.before_spawn, "__func__", None) is lifecycle_module.OwnerLifecycle.before_spawn,
              "NORMAL_HISTORY_ORIGINAL_BEFORE_SPAWN_CALLBACK_REQUIRED")
    value = core.document(selection.read_ref(selection.member_ref))
    prefix = core.document(selection.read_ref(value["historical_ledger_ref"]))
    disposition = core.document(selection.read_ref(value["historical_disposition_ref"]))
    claim_raw = selection.read_ref(value["consumed_claim_copy_ref"])
    claim = core.document(claim_raw)
    core.need(claim_raw == core.canonical(claim), "NORMAL_HISTORY_CONSUMED_CLAIM_CANONICAL_BYTES_CHANGED")
    validate_acceptance(value, core=core, source_scope=selection.scope, config=supervisor.config,
                        prefix=prefix, disposition=disposition, claim=claim)
    original_command = [str(original.PYTHON), "-B", "-X", "utf8", "-m", "material_pipeline_integration_r1.runner",
                        "--run", "--watch", "--interval", "30", "--prior-owner-constructors", str(prefix["observed_total"])]
    core.need(_equal(core, claim["command"], original_command), "NORMAL_HISTORY_ORIGINAL_CONSUMED_COMMAND_CHANGED")
    reader = _NormalHistoryReader(original, supervisor, selection, value, prefix, disposition, claim_raw)
    generic_ref = value.get("generic_restart_contract_ref")
    if "generic_restart_contract_ref" in value:
        from normal_entry_pool_bridge_r1 import _fixed_recovery_module
        implementation = view.runtime_ref("standalone_runtime_r1/unexpected_termination_recovery_r1.py")
        recovery = _fixed_recovery_module(selection, implementation)
        recovery.validate_generic_restart_selector(generic_ref, core.need)
        contract = core.document(selection.read_ref(generic_ref))
        recovery.validate_generic_restart_contract(contract, core=core, source_scope=selection.scope, config=supervisor.config)
        core.need("normal_partial_history_continuation_ref" in value and "retired_unobserved_disposition_ref" in value,
            "GENERIC_RESTART_EXACT_ACCEPTED_HISTORY_SEED_REQUIRED")
        retired_value = core.document(selection.read_ref(value["retired_unobserved_disposition_ref"]))
        reader.normal_partial_history = read_normal_partial_history(selection, value, retired_value, need=core.need, document=core.document)
        reader.generic_contract = contract
        ledger_raw, reader.generic_prior_state_raw = (reader.lifecycle.path.read_bytes(),
            (reader.lifecycle.root / "state.json").read_bytes())
        reader.generic_context = recovery.generic_restart_metadata(ledger_raw, reader.generic_prior_state_raw, core=core)
    tail_ref = value.get("unexpected_tail_recovery_ref")
    if "unexpected_tail_recovery_ref" in value and reader.generic_contract is None:
        from normal_entry_pool_bridge_r1 import _fixed_recovery_module
        core.need(type(tail_ref) is dict and set(tail_ref) == {"relative_path", "bytes", "sha256"},
                  "NORMAL_HISTORY_EXACT_DECLARED_TAIL_REF_REQUIRED")
        tail_value = core.document(selection.read_ref(tail_ref))
        recovery = _fixed_recovery_module(selection, tail_value["implementation_ref"])
        tail_scope = core.document(selection.read_ref(tail_value["scope_ref"]))
        tail_native = core.document(selection.read_ref(tail_value["native_evidence_ref"]))
        recovery.validate_disposition(tail_value, core=core, source_scope=selection.scope,
            config=supervisor.config, scope=tail_scope, native=tail_native)
        core.need(tail_value["observed_total"] == value["normal_start_prior"]
                  and tail_value["observed_total"] > value["successor"]["observed_total"],
                  "NORMAL_HISTORY_DECLARED_TAIL_CURRENT_PRIOR_REQUIRED")
        reader.tail_recovery = recovery._RecoveryController(original, supervisor, selection, tail_value,
            normal_history=reader, disposition_ref=tail_ref,
            native_identity_policy=tail_scope.get("native_identity_policy"))
        previous_total = value['successor']['observed_total']
        for entry in consumed_tail_refs(value, core.need):
            historical_ref = entry['disposition_ref']
            historical_value = core.document(selection.read_ref(historical_ref))
            historical_scope = core.document(selection.read_ref(historical_value['scope_ref']))
            historical_native = core.document(selection.read_ref(historical_value['native_evidence_ref']))
            recovery.validate_disposition(historical_value, core=core, source_scope=selection.scope,
                config=supervisor.config, scope=historical_scope, native=historical_native)
            identity = historical_value['original_attempt']['attempt_id']
            core.need(previous_total < historical_value['observed_total'] < tail_value['observed_total']
                      and identity not in reader.consumed_tail_recoveries
                      and identity != tail_value['original_attempt']['attempt_id'],
                      'NORMAL_HISTORY_CONSUMED_TAIL_ORDER_OR_IDENTITY_CHANGED')
            reader.consumed_tail_recoveries[identity] = (
                recovery._RecoveryController(original, supervisor, selection, historical_value,
                    normal_history=reader, disposition_ref=historical_ref,
                    native_identity_policy=historical_scope.get('native_identity_policy')),
                entry['consumed_claim_ref'])
            previous_total = historical_value['observed_total']
    if "retired_unobserved_disposition_ref" in value and reader.generic_contract is None:
        from normal_entry_pool_bridge_r1 import _fixed_recovery_module
        retired_ref = value["retired_unobserved_disposition_ref"]
        core.need(type(retired_ref) is dict and set(retired_ref) == {"relative_path", "bytes", "sha256"},
                  "RETIRED_UNKNOWN_EXACT_SELECTED_REFERENCE_REQUIRED")
        retired_value = core.document(selection.read_ref(retired_ref))
        recovery = sys.modules.get("unexpected_termination_recovery_r1")
        if recovery is None:
            recovery = _fixed_recovery_module(selection, retired_value["implementation_ref"])
        else:
            raw = selection.read_ref(retired_value["implementation_ref"])
            _verify_loaded_source(recovery, raw, recovery.__file__)
        retired_scope = core.document(selection.read_ref(retired_value["scope_ref"]))
        retired_native = core.document(selection.read_ref(retired_value["native_evidence_ref"]))
        recovery.validate_disposition(retired_value, core=core, source_scope=selection.scope,
            config=supervisor.config, scope=retired_scope, native=retired_native)
        core.need(recovery.is_retired_unobserved(retired_value)
                  and retired_value["observed_total"] >= value["normal_start_prior"],
                  "RETIRED_UNKNOWN_EXACT_KNOWN_PRIOR_REQUIRED")
        reader.retired_unobserved_recovery = recovery._RecoveryController(original, supervisor, selection, retired_value,
            normal_history=reader, disposition_ref=retired_ref, native_identity_policy=recovery.RETIRED_FAILURE_STAGE)
    if "normal_partial_history_continuation_ref" in value and reader.generic_contract is None:
        core.need(reader.retired_unobserved_recovery is not None and reader.tail_recovery is not None,
                  "NORMAL_PARTIAL_EXACT_HISTORICAL_READERS_REQUIRED")
        reader.normal_partial_history = read_normal_partial_history(selection, value,
            reader.retired_unobserved_recovery.value, need=core.need, document=core.document)
    reader.load_wrapper, reader.serve_wrapper, reader.close_wrapper = reader.load, reader.serve, reader.close
    original.serve = reader.serve_wrapper
    normal_caller.serve = reader.serve_wrapper
    supervisor.lifecycle._load = reader.load_wrapper
    if reader.normal_partial_history is not None:
        reader.preflight_wrapper, reader.owner_command_wrapper = reader.preflight, reader.owner_command
        supervisor.preflight = reader.preflight_wrapper
    supervisor.services = tuple(replace(row, before_spawn=reader.before_spawn,
        command=reader.owner_command_wrapper if reader.normal_partial_history is not None else row.command)
        if row.name == "owner" else row for row in supervisor.services)
    supervisor.admission.close = reader.close_wrapper
    supervisor.normal_history_reader = reader
    return supervisor
