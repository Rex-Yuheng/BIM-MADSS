"""Read-only native process classification shared by lifecycle entry points.

Only an executable or an actual launch entry establishes a product relation.
Argument data, inline code and shell command text are never searched for paths.
Classification grants no adoption, termination or execution authority.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
import ntpath
import os
import re


SCHEMA = "mas-runtime-process-classification/1.0"
KNOWN_PID_NORMAL_CLOSE = "known_pid_absence_with_verified_original_sdk_and_retained_popen_normal_close"
ORIGINAL_IDENTITY_NORMAL_CLOSE = 'original_identity_absence_with_verified_original_sdk_and_retained_popen_normal_close'
FAILED_START_CLOSED = "failed_start_closed"
NORMAL_CLOSE_ROLES = frozenset({"supervisor", "supervisor_launcher", "owner_launcher",
    "owner_native", "api_launcher", "api_native", "web_native"})
IDENTITY_FIELDS = ("pid", "parent_pid", "executable", "command_line", "created_utc")
FAMILIES = {"python.exe", "pythonw.exe", "python", "python3", "node.exe", "node"}
OWNER_MODULES = frozenset({
    "material_pipeline_integration_r1.runner", "eight_agent_runtime_r1.runner",
    "project_demo_context_r1.runner", "new_model_multiwall_r1.runner",
    "new_model_execution_candidate_r1.runner", "path_b_start_freeze_r1.runner",
    "path_b_start_freeze_r1.runner_persistence_r1",
})


def parse_command_line(command_line):
    """Parse Windows argv quoting without executing or expanding any token."""
    if not isinstance(command_line, str) or not command_line or "\0" in command_line:
        raise ValueError("NATIVE_COMMAND_LINE_REQUIRED")
    arguments, index, size = [], 0, len(command_line)
    while index < size:
        while index < size and command_line[index] in " \t":
            index += 1
        if index == size:
            break
        value, quoted = [], False
        while index < size and (quoted or command_line[index] not in " \t"):
            slashes = 0
            while index < size and command_line[index] == "\\":
                slashes += 1
                index += 1
            if index < size and command_line[index] == '"':
                value.extend("\\" * (slashes // 2))
                if slashes % 2:
                    value.append('"')
                    index += 1
                elif quoted and index + 1 < size and command_line[index + 1] == '"':
                    value.append('"')
                    index += 2
                else:
                    quoted = not quoted
                    index += 1
            else:
                value.extend("\\" * slashes)
                if index < size and (quoted or command_line[index] not in " \t"):
                    value.append(command_line[index])
                    index += 1
        if quoted:
            raise ValueError("NATIVE_COMMAND_LINE_QUOTING_UNKNOWN")
        arguments.append("".join(value))
    if not arguments:
        raise ValueError("NATIVE_COMMAND_LINE_REQUIRED")
    return tuple(arguments)


def _path(value):
    if not isinstance(value, (str, os.PathLike)):
        return None
    value = os.fspath(value)
    if not value or "\0" in value:
        return None
    if re.match(r"^[A-Za-z]:[/\\]", value) or value.startswith("\\\\"):
        return ntpath.normcase(ntpath.normpath(value)).replace("\\", "/")
    if value.startswith("/"):
        return os.path.normcase(os.path.normpath(value)).replace("\\", "/")
    return None


def _inside(value, root):
    value = _path(value)
    return value is not None and (value == root or value.startswith(root.rstrip("/") + "/"))


def _utc(value):
    if not isinstance(value, str):
        return None
    try:
        instant = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    if instant.utcoffset() is None or instant.utcoffset().total_seconds() != 0:
        return None
    fraction = re.search(r"[T ]\d{2}:\d{2}:\d{2}[.,](\d+)", value)
    # Preserve the observed precision, including Windows' seventh fractional digit.
    return instant.replace(microsecond=0), fraction.group(1).rstrip("0") if fraction else ""


def _filetime(value):
    """Compare original FILETIME ticks without a float or precision reduction."""
    if type(value) is not int or value <= 0:
        return None
    seconds, fraction = divmod(value, 10_000_000)
    try:
        instant = datetime(1601, 1, 1, tzinfo=timezone.utc) + timedelta(seconds=seconds)
    except OverflowError:
        return None
    return instant, f"{fraction:07d}".rstrip("0")


def _birth(process):
    utc = _utc(process.get("created_utc"))
    ticks = _filetime(process.get("created_filetime_100ns"))
    if process.get("created_utc") is not None and utc is None:
        return None
    if process.get("created_filetime_100ns") is not None and ticks is None:
        return None
    if utc is not None and ticks is not None and utc != ticks:
        return None
    return ticks if ticks is not None else utc


def _birth_missing_fields(process):
    if _birth(process) is not None:
        return []
    result = []
    if process.get("created_utc") is not None:
        result.append("created_utc")
    if process.get("created_filetime_100ns") is not None:
        result.append("created_filetime_100ns")
    return result or ["created_utc"]


def missing_identity_fields(process):
    if not isinstance(process, dict):
        return list(IDENTITY_FIELDS)
    missing = []
    if type(process.get("pid")) is not int or process["pid"] <= 0:
        missing.append("pid")
    if type(process.get("parent_pid")) is not int or process["parent_pid"] < 0:
        missing.append("parent_pid")
    if _path(process.get("executable")) is None:
        missing.append("executable")
    try:
        parse_command_line(process.get("command_line"))
    except ValueError:
        missing.append("command_line")
    missing.extend(_birth_missing_fields(process))
    return missing


def same_native_identity(before, after):
    """PID alone, a process name or a parent PID never establishes identity."""
    return (not missing_identity_fields(before) and not missing_identity_fields(after)
        and all(before[key] == after[key] for key in ("pid", "parent_pid", "command_line"))
        and _path(before["executable"]) == _path(after["executable"])
        and _birth(before) == _birth(after))


def launch_entry(arguments, executable=None):
    """Return the actual interpreter entry, excluding program argument data."""
    if not arguments:
        return {"kind": "unknown", "value": None}
    name = str(executable or arguments[0]).replace("\\", "/").rsplit("/", 1)[-1].casefold()
    if name in {"python.exe", "pythonw.exe", "python", "python3"}:
        index = 1
        while index < len(arguments):
            value = arguments[index]
            if value in ("-c", "-m"):
                return {"kind": "inline" if value == "-c" else "module",
                    "value": None if value == "-c" else (arguments[index + 1] if index + 1 < len(arguments) else None)}
            if value in ("-X", "-W", "--check-hash-based-pycs"):
                index += 2
                continue
            if value == "--":
                index += 1
                break
            if value == "-":
                return {"kind": "stdin", "value": None}
            if not value.startswith("-"):
                break
            index += 1
        return {"kind": "script" if index < len(arguments) else "interactive",
            "value": arguments[index] if index < len(arguments) else None}
    if name in {"node.exe", "node"}:
        index = 1
        while index < len(arguments):
            value = arguments[index]
            if value in ("-e", "--eval", "-p", "--print") or value.startswith(("--eval=", "--print=")):
                return {"kind": "inline", "value": None}
            if value in ("-r", "--require", "--import", "--loader", "--experimental-loader"):
                index += 2
                continue
            if value == "--":
                index += 1
                break
            if value == "-":
                return {"kind": "stdin", "value": None}
            if not value.startswith("-"):
                break
            index += 1
        return {"kind": "script" if index < len(arguments) else "interactive",
            "value": arguments[index] if index < len(arguments) else None}
    if name in {"pwsh.exe", "pwsh"}:
        for index, value in enumerate(arguments[1:], 1):
            if value.casefold() in ("-command", "-c", "-encodedcommand", "-enc"):
                return {"kind": "inline", "value": None}
            if value.casefold() in ("-file", "-f"):
                return {"kind": "script", "value": arguments[index + 1] if index + 1 < len(arguments) else None}
        return {"kind": "interactive", "value": None}
    return {"kind": "executable", "value": executable or arguments[0]}


def classify_runtime_process(process, runtime_root, *, expected_identities=(), listeners=()):
    root = _path(runtime_root)
    if root is None:
        raise ValueError("EXACT_ABSOLUTE_RUNTIME_ROOT_REQUIRED")
    row = dict(process) if isinstance(process, dict) else {}
    missing = missing_identity_fields(row)
    try:
        arguments = parse_command_line(row.get("command_line"))
    except ValueError:
        arguments = ()
    entry = launch_entry(arguments, row.get("executable"))
    executable_relation = _inside(row.get("executable"), root)
    entry_relation = entry["kind"] in ("script", "executable") and _inside(entry["value"], root)
    names = [str(value).replace("\\", "/").rsplit("/", 1)[-1].casefold()
        for value in (row.get("name"), row.get("executable")) if value]
    family = any(name in FAMILIES for name in names)
    name_disagrees = len(names) == 2 and names[0] != names[1]
    bound_ports = [dict(item) for item in listeners if item.get("pid") == row.get("pid")]
    expected = [item.get("identity", item) for item in expected_identities if isinstance(item, dict)]
    same_pid = [item for item in expected if item.get("pid") == row.get("pid")]
    original = any(same_native_identity(item, row) for item in same_pid)
    reused = bool(same_pid) and not original and not missing and all(
        _birth(item) is not None and _birth(item) != _birth(row)
        for item in same_pid)
    residual_module = entry["kind"] == "module" and entry["value"] in OWNER_MODULES
    if name_disagrees:
        kind, related, reason = "unknown_conflict", None, "NATIVE_PROCESS_NAME_EXECUTABLE_DISAGREE"
    elif original:
        kind, related, reason = "original_process", True, "EXACT_ORIGINAL_NATIVE_IDENTITY_PRESENT"
    elif executable_relation or entry_relation:
        kind, related, reason = ("product_entry" if entry_relation else "product_runtime"), True, "ACTUAL_PRODUCT_ENTRY_OR_EXECUTABLE_PRESENT"
    elif residual_module:
        kind, related, reason = "unknown_conflict", None, "OWNER_MODULE_HAS_NO_OBSERVED_INSTALLATION_BINDING"
    elif bound_ports:
        kind, related, reason = "unknown_conflict", None, "MONITORED_PORT_OCCUPIED"
    elif same_pid and not reused:
        kind, related, reason = "unknown_conflict", None, "ORIGINAL_PID_BIRTH_OR_IDENTITY_UNRESOLVED"
    elif (family or not row.get("name") and not row.get("executable")) and missing:
        kind, related, reason = "unknown_conflict", None, "NATIVE_PROCESS_IDENTITY_INCOMPLETE"
    else:
        kind, related, reason = "unrelated", False, "NO_PRODUCT_EXECUTABLE_OR_ACTUAL_ENTRY"
    if missing and related is True:
        reason = "PRODUCT_PROCESS_NATIVE_IDENTITY_INCOMPLETE"
    return {"schema_version": SCHEMA, "classification": kind, "related_to_runtime": related,
        "conflict": related is not False, "reason": reason, "missing_fields": missing,
        "observation": row, "launch_entry": entry, "arguments": list(arguments),
        "listeners": bound_ports, "original_pid_reused_with_different_birth": reused}


def inspect_process_conflicts(processes, runtime_root, *, seam, expected_identities=(), listeners=(), allowed_identities=()):
    """The same decision and concrete observation at install/Gate/start/recovery."""
    if seam not in {"install", "gate", "start", "recovery"}:
        raise ValueError("EXACT_PROCESS_CLASSIFICATION_SEAM_REQUIRED")
    classifications, conflicts = [], []
    pids = set()
    for process in processes:
        item = classify_runtime_process(process, runtime_root,
            expected_identities=expected_identities, listeners=listeners)
        pid = item["observation"].get("pid")
        duplicate = pid in pids
        if duplicate:
            item.update(classification="unknown_conflict", conflict=True, reason="DUPLICATE_NATIVE_PID_OBSERVATION")
        pids.add(pid)
        if not duplicate and any(same_native_identity(allowed, item["observation"]) for allowed in allowed_identities):
            item.update(classification="exact_current_actor", conflict=False,
                reason="EXACT_CONTINUOUS_ACTOR_IDENTITY_ALLOWED")
        classifications.append(item)
        if item["conflict"]:
            conflicts.append(item)
    for listener in listeners:
        if listener.get("pid") not in pids:
            conflicts.append({"schema_version": SCHEMA, "classification": "unknown_conflict", "conflict": True,
                "reason": "MONITORED_LISTENER_PROCESS_UNOBSERVED", "observation": None,
                "missing_fields": list(IDENTITY_FIELDS), "listeners": [dict(listener)]})
    return {"schema_version": "mas-runtime-process-conflict-observation/1.0", "seam": seam,
        "safe_to_proceed": not conflicts, "conflicts": conflicts, "classifications": classifications,
        "processes_adopted": 0, "processes_stopped": 0}


def inspect_native_report(report, runtime_root, *, seam):
    """Classify reported rows while the owning SDK/receipt checks retain scope.

    This does not invent an unrecorded complete census, SDK close or permission.
    In particular, an empty reported candidate list is not a new native query.
    """
    if not isinstance(report, dict):
        raise ValueError("EXACT_NATIVE_PROCESS_REPORT_REQUIRED")
    if report.get("proof_variant") in (KNOWN_PID_NORMAL_CLOSE, FAILED_START_CLOSED, ORIGINAL_IDENTITY_NORMAL_CLOSE):
        rows = report.get("native_processes")
        if not isinstance(rows, list) or not rows:
            return {"schema_version": "mas-runtime-process-conflict-observation/1.0", "seam": seam,
                "safe_to_proceed": False, "conflicts": [{"reason": "FULL_NATIVE_CENSUS_REQUIRED",
                    "observation": rows, "missing_fields": ["native_processes"]}], "classifications": [],
                "processes_adopted": 0, "processes_stopped": 0}
        return inspect_process_conflicts(rows, runtime_root, seam=seam,
            listeners=report.get("monitored_listeners", ()))
    rows = []
    for field in ("related_product_processes", "unclassified_python_node_processes"):
        items = report.get(field)
        if not isinstance(items, list) or any(not isinstance(row, dict) for row in items):
            raise ValueError("NATIVE_PROCESS_REPORT_ROWS_UNKNOWN:" + field)
        rows.extend(items)
    listeners = report.get("monitored_listeners")
    if not isinstance(listeners, list) or any(not isinstance(row, dict) for row in listeners):
        raise ValueError("NATIVE_PROCESS_REPORT_ROWS_UNKNOWN:monitored_listeners")
    # The same process may occur in both owning report lists. Deduplicate only
    # identical full observations; never merge missing fields or different births.
    unique = []
    for row in rows:
        if row not in unique:
            unique.append(row)
    result = inspect_process_conflicts(unique, runtime_root, seam=seam, listeners=listeners)
    result["scope"] = "owning_native_report_candidate_rows_only_no_new_census_or_SDK_close"
    return result


def inspect_original_process_absence(processes, original_processes, *, seam):
    """Distinguish occupied numeric slots only with two exact recorded births.

    Missing historical fields remain missing. A numeric PID absent from a
    complete owning census needs no invented historical birth. When present,
    the exact original and current births must both exist and differ.
    """
    if seam not in {"install", "gate", "start", "recovery"}:
        raise ValueError("EXACT_PROCESS_CLASSIFICATION_SEAM_REQUIRED")
    issues, observations = [], []
    valid = (isinstance(original_processes, list) and len(original_processes) == 7
        and all(isinstance(row, dict) and isinstance(row.get("identity"), dict) for row in original_processes)
        and {row.get("role") for row in original_processes} == NORMAL_CLOSE_ROLES
        and all(type(row["identity"].get("pid")) is int and row["identity"]["pid"] > 0 for row in original_processes)
        and len({row["identity"]["pid"] for row in original_processes}) == 7)
    if not valid:
        issues.append({"reason": "EXACT_SEVEN_RECORDED_ORIGINAL_PROCESS_IDENTITIES_REQUIRED", "observation": original_processes})
    if not isinstance(processes, list) or not processes or any(not isinstance(row, dict) for row in processes):
        issues.append({"reason": "COMPLETE_OWNING_NATIVE_CENSUS_REQUIRED", "observation": processes})
    if not issues:
        for old in original_processes:
            identity = old["identity"]
            matches = [row for row in processes if row.get("pid") == identity["pid"]]
            current = matches[0] if len(matches) == 1 else None
            before_birth, current_birth = _birth(identity), _birth(current) if current is not None else None
            absent = not matches or (len(matches) == 1 and before_birth is not None
                and current_birth is not None and before_birth != current_birth)
            comparison = ("numeric_pid_absent" if not matches else "exact_birth_different" if absent
                else "duplicate_numeric_pid" if len(matches) > 1 else "original_birth_unavailable" if before_birth is None
                else "current_birth_unavailable" if current_birth is None else "same_original_birth")
            observation = {"role": old["role"], "expected": dict(identity), "observed": current,
                "original_process_absent": absent, "pid_present": bool(matches), "birth_comparison": comparison}
            observations.append(observation)
            if not absent:
                issues.append({"reason": "ORIGINAL_PROCESS_IDENTITY_PRESENT_OR_BIRTH_UNPROVEN", "observation": observation,
                    "matching_native_rows": matches})
    return {"schema_version": "mas-original-process-identity-absence/1.0", "seam": seam,
        "safe_to_proceed": not issues, "issues": issues, "observations": observations,
        "numeric_pid_absence_inferred": False, "unproven_PID_reuse_allowed": False}


def _inspect_known_pid_closed_lifetime(report, runtime_root, *, seam, expected, failed_start=False, identity_absence=False):
    """A narrower normal-close proof, independent of absent historical births.

    Every known original PID must be absent, even if a present process appears
    to have another birth. Historical completeness remains a separate fact.
    """
    native = inspect_native_report(report, runtime_root, seam=seam)
    issues = []
    def check(condition, reason, observation=None):
        if not condition:
            issues.append({"reason": reason, "observation": observation})
    variant = ORIGINAL_IDENTITY_NORMAL_CLOSE if identity_absence else FAILED_START_CLOSED if failed_start else KNOWN_PID_NORMAL_CLOSE
    status = 'VERIFIED_ORIGINAL_IDENTITY_ABSENCE_AND_ORIGINAL_NORMAL_CLOSE' if identity_absence else "VERIFIED_KNOWN_PID_ABSENCE_AND_FAILED_START_CLOSED" if failed_start else "VERIFIED_KNOWN_PID_ABSENCE_AND_ORIGINAL_NORMAL_CLOSE"
    check(report.get("proof_variant") == variant and report.get("status") == status
        and report.get("phase") == "VerifyClosed" and report.get("expected") == expected,
        "EXACT_KNOWN_PID_NORMAL_CLOSE_VARIANT_REQUIRED")
    queries = report.get("native_queries")
    check(queries == {"CIM_completed": True, "listeners_completed": True, "errors": []},
        "COMPLETE_CURRENT_NATIVE_QUERIES_REQUIRED", queries)
    check(report.get("checks", {}).get("exact_original_attempt_total_session") is True,
        "EXACT_ORIGINAL_ATTEMPT_TOTAL_SESSION_REQUIRED")
    known = report.get("known_original_processes")
    valid = (isinstance(known, list) and len(known) == 7
        and all(isinstance(row, dict) for row in known)
        and {row.get("role") for row in known} == NORMAL_CLOSE_ROLES
        and all(type(row.get("pid")) is int and row["pid"] > 0 for row in known)
        and len({row["pid"] for row in known}) == 7)
    check(valid, "EXACT_SEVEN_ORIGINAL_KNOWN_PIDS_REQUIRED", known)
    if valid:
        if not identity_absence:
            live = report.get("native_processes") if isinstance(report.get("native_processes"), list) else ()
            present = [row for row in live if isinstance(row, dict) and row.get("pid") in {old["pid"] for old in known}]
            check(not present, "KNOWN_ORIGINAL_PID_PRESENT_NO_BIRTH_REUSE_EXEMPTION", present)
            absence = report.get("known_pid_absence")
            check(isinstance(absence, list) and len(absence) == 7
                and all(isinstance(row, dict) and row.get("observed") is None for row in absence)
                and {(row.get("role"), row.get("pid")) for row in absence} == {(row["role"], row["pid"]) for row in known},
                "SEVEN_CURRENT_KNOWN_PID_ABSENCE_ROWS_REQUIRED", absence)
        history = report.get("historical_identity_completeness")
        valid_history = (isinstance(history, list) and len(history) == 7
            and all(isinstance(row, dict) and isinstance(row.get("identity"), dict) for row in history)
            and {(row.get("role"), row["identity"].get("pid")) for row in history} == {(row["role"], row["pid"]) for row in known})
        check(valid_history, "TRUTHFUL_SEVEN_ROLE_HISTORICAL_COMPLETENESS_REQUIRED", history)
        if valid_history:
            check(all(row.get("missing_fields") == missing_identity_fields(row["identity"]) for row in history)
                and report.get("seven_full_historical_native_identities_available") is all(not row["missing_fields"] for row in history)
                and report.get("CaptureIdentity_inferred") is False,
                "HISTORICAL_BIRTH_COMPLETENESS_OR_CAPTURE_CLAIM_CHANGED", history)
        if identity_absence and valid_history:
            originals = [{"role": row["role"], "identity": row["identity"]} for row in history]
            absence = inspect_original_process_absence(report.get("native_processes"), originals, seam=seam)
            check(absence["safe_to_proceed"], "EXACT_ORIGINAL_PROCESS_IDENTITY_ABSENCE_REQUIRED", absence)
            check(report.get("original_identity_absence") == absence["observations"]
                and "known_pid_absence" not in report,
                "TRUTHFUL_ORIGINAL_IDENTITY_ABSENCE_ROWS_REQUIRED", report.get("original_identity_absence"))
        stops = report.get("retained_Popen_stop_observations")
        valid_stops = (isinstance(stops, list) and len(stops) == 3
            and {row.get("service") for row in stops if isinstance(row, dict)} == {"web", "api", "owner"}
            and all(isinstance(row, dict) and row.get("forced") is False and row.get("lifecycle_error") is None
                and row.get("ownership") == "supervisor_spawned_retained_Popen"
                and row.get("launcher_pid") == next(old['pid'] for old in known
                    if old['role'] == ('web_native' if row.get('service') == 'web' else row.get('service', '') + '_launcher'))
                for row in stops))
        if failed_start and valid_stops:
            valid_stops = all((row.get('status') == 'closed_with_error' and type(row.get('exit_code')) is int
                and row['exit_code'] != 0 and row.get('stop_requested') is False and row.get('listener_process') is None)
                if row['service'] == 'web' else (row.get('status') == 'closed' and row.get('exit_code') == 0
                    and row.get('stop_requested') is True) for row in stops)
        elif valid_stops:
            valid_stops = all(row.get('status') == 'closed' and row.get('exit_code') == 0
                and row.get('stop_requested') is True for row in stops)
        check(valid_stops, "THREE_ORIGINAL_RETAINED_POPEN_NORMAL_CLOSES_REQUIRED", stops)
    sdk = report.get("original_owner_sdk_close", {})
    check(isinstance(sdk, dict) and sdk.get("operation") == "existing_original_owner_close"
        and sdk.get("owner_close_returned") is True and sdk.get("owner_close_unknown") is False
        and sdk.get("input_descriptors_closed") is True and sdk.get("close_error") is None,
        "UNIQUE_ORIGINAL_SDK_CLOSE_AND_SOURCE_RELEASE_REQUIRED", sdk)
    if failed_start:
        failure = report.get('startup_failure', {})
        check(report.get('closure_kind') == FAILED_START_CLOSED and report.get('startup_succeeded') is False
            and report.get('stop_evidence_kind') == 'original_controller_state_and_retained_children'
            and report.get('original_stop_stdout_captured') is False
            and failure.get('last_error') == 'CHILD_EXITED_DURING_START:web' and failure.get('service') == 'web'
            and type(failure.get('exit_code')) is int and failure['exit_code'] != 0
            and failure.get('status') == 'closed_with_error' and failure.get('stop_requested') is False
            and valid_stops and failure['exit_code'] == next(row['exit_code'] for row in stops if row['service'] == 'web')
            and report.get('checks', {}).get('original_controller_stop_settled') is True
            and report.get('checks', {}).get('original_owner_and_api_normally_closed') is True
            and report.get('checks', {}).get('failed_web_exit_preserved') is True,
            'EXPLICIT_FAILED_START_OWNER_CLOSE_AND_WEB_FAILURE_REQUIRED')
    else:
        kind = report.get('stop_evidence_kind', 'original_stop_cli')
        if kind == 'original_controller_http_stop':
            reference = report.get('original_controller_stop_response_ref', {})
            check(report.get('checks', {}).get('original_stop_CLI_settled') is False
                and report.get('checks', {}).get('original_controller_stop_settled') is True
                and report.get('original_stop_CLI_settled') is False
                and report.get('original_controller_stop_settled') is True
                and report.get('original_stop_stdout_captured') is False
                and report.get('startup_readiness_inferred') is False
                and isinstance(reference, dict) and isinstance(reference.get('path'), str)
                and type(reference.get('bytes')) is int and reference['bytes'] > 0
                and isinstance(reference.get('sha256'), str) and re.fullmatch('[0-9a-f]{64}', reference['sha256'])
                and 'close_cli_receipt_ref' not in report and 'close_cli_stdout_ref' not in report,
                'ORIGINAL_CONTROLLER_STOP_FACTS_REQUIRED')
        elif kind == 'original_supervisor_state_close':
            pending_reference = report.get('original_close_pending_state_ref')
            pending_observation = report.get('original_supervisor_close_initial_observation')
            pending_valid = (pending_reference is None and pending_observation is None) or (isinstance(pending_reference, dict) and isinstance(pending_observation, dict) and pending_observation.get('operation') in ('normal_close_blocked', 'stopped', 'last_project_client_idle_closed', 'late_original_stop_completed'))
            references = [report.get(key, {}) for key in ('original_closed_state_ref', 'normal_close_metadata_selection_ref', 'supervisor_creation_ref')]
            if pending_reference is not None:
                references.append(pending_reference)
            check(report.get('checks', {}).get('original_stop_CLI_settled') is False
                and report.get('checks', {}).get('original_controller_stop_settled') is False
                and report.get('checks', {}).get('original_supervisor_state_close_settled') is True
                and report.get('original_stop_CLI_settled') is False
                and report.get('original_controller_stop_settled') is False
                and report.get('original_supervisor_state_close_settled') is True
                and report.get('original_stop_stdout_captured') is False
                and report.get('startup_readiness_inferred') is False
                and report.get('trigger_type') == 'not_independently_persisted'
                and pending_valid
                and report.get('final_controller_operation') in ('stopped', 'last_project_client_idle_closed', 'late_original_stop_completed')
                and report.get('late_original_stop_settled') is (report.get('final_controller_operation') == 'late_original_stop_completed')
                and all(isinstance(reference, dict) and isinstance(reference.get('path'), str)
                    and type(reference.get('bytes')) is int and reference['bytes'] > 0
                    and isinstance(reference.get('sha256'), str) and re.fullmatch('[0-9a-f]{64}', reference['sha256']) for reference in references)
                and not any(key in report for key in ('close_cli_receipt_ref', 'close_cli_stdout_ref', 'original_controller_stop_response_ref')),
                'ORIGINAL_SUPERVISOR_STATE_CLOSE_FACTS_REQUIRED')
        else:
            check(kind == 'original_stop_cli' and report.get('checks', {}).get('original_stop_CLI_settled') is True,
                  'ORIGINAL_NORMAL_STOP_FACTS_REQUIRED')
        check(report.get('checks', {}).get('three_original_retained_Popen_normally_closed') is True,
              'ORIGINAL_NORMAL_STOP_FACTS_REQUIRED')
    lock = report.get("original_lifetime_lock", {})
    check(isinstance(lock, dict) and _path(lock.get("path")) == _path(str(runtime_root).rstrip("/\\") + "/standalone_r1/runtime/supervisor.lock")
        and lock.get("byte_range") == [0, 1] and lock.get("held_during_native_census_and_worker") is True
        and lock.get("same_identity_before_after") is True and lock.get("normal_closed") is True,
        "SAME_INSTALLATION_ORIGINAL_LIFETIME_LOCK_REQUIRED", lock)
    check(report.get("observer_retained_inputs_normally_closed") is True, "OBSERVER_ORIGINAL_SOURCE_INPUTS_NOT_CLOSED")
    return {"schema_version": "mas-known-pid-normal-close-proof-check/1.0", "seam": seam,
        "safe_to_proceed": native["safe_to_proceed"] and not issues,
        "issues": issues, "native_classification": native, "historical_complete_births_required": False,
        "known_pid_reuse_exemptions": False}


def inspect_known_pid_normal_close(report, runtime_root, *, seam, expected):
    return _inspect_known_pid_closed_lifetime(report, runtime_root, seam=seam, expected=expected)


def inspect_failed_start_closed(report, runtime_root, *, seam, expected):
    return _inspect_known_pid_closed_lifetime(report, runtime_root, seam=seam, expected=expected, failed_start=True)


def inspect_original_identity_normal_close(report, runtime_root, *, seam, expected):
    """Same original normal closure, with exact birth-based identity absence."""
    return _inspect_known_pid_closed_lifetime(report, runtime_root, seam=seam,
        expected=expected, identity_absence=True)
