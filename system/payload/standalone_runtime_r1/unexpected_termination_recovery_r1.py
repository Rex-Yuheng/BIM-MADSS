"""One Root-selected abnormal handoff; never manufacture normal-close evidence.

This module is executed only by the qualified normal-entry retained Source loader.
It neither imports a Store nor opens its data/sidecars. The original SDK remains
responsible for existing-only construction and its hot-journal/WAL refusals.
"""
from __future__ import annotations
from application_endpoints_r1 import current_application_ports

from contextlib import contextmanager
from dataclasses import replace
import ctypes
import datetime as _native_datetime
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import threading


SCHEMA = "mas-original-owner-unexpected-termination-disposition/1.0"
CLAIM_SCHEMA = "mas-original-owner-unexpected-termination-claim/1.0"
KEYS = {"schema_version", "fixture_only", "disposition_id", "action", "current_binding",
        "mode_id", "owner_scope", "original_store", "scope_ref", "original_attempt",
        "observed_total", "prior_session_id", "original_stdout_ref", "original_processes",
        "monitored_ports", "normal_close_proven", "original_Popen_exit_code",
        "implementation_ref", "native_evidence_ref"}
ROLES = {"supervisor", "supervisor_launcher", "owner_launcher", "owner_native",
         "api_launcher", "api_native", "web_native"}
IDENTITY_KEYS = {"role", "pid", "parent_pid", "executable", "command_line", "created_utc"}
PORTS = [43808, 44909, 44919, 44929, 44939, 54949]
PARTIAL_NATIVE_IDENTITY_POLICY = "all_declared_pids_absent_with_partial_historical_identity"
ORIGINAL_MODULES = {
    "standalone_core": "standalone_r1/standalone_core.py",
    "owner_lifecycle": "standalone_r1/owner_lifecycle.py",
    "mas_with_normal_web": "standalone_web_close_r2/mas_with_normal_web.py",
    "mas_standalone": "standalone_r1/mas_standalone.py",
}


RETIRED_FAILURE_STAGE = "retired_failed_start_with_unknown_constructor_history/1.0"
RETIRED_ROLES = {"supervisor", "supervisor_launcher", "owner_launcher", "owner_native"}
RETIRED_KEYS = KEYS | {"failure_stage", "constructor_history", "original_stderr_ref",
    "original_ledger_ref", "original_state_ref", "retirement_ref", "failure_ref",
    "unresolved_import_edge_ref", "process_lifetime_settled", "original_Store_SDK_close_proven",
    "established_historical_constructor_calls"}
HISTORY_KEYS = {"known_observed_constructor_total", "history_completeness", "exact_constructor_total",
    "unresolved_constructor_call_number", "unresolved_historical_attempt_count", "unresolved_historical_attempt_ids"}

GENERIC_CONTRACT_SCHEMA = "structure-generic-same-owner-ordinary-restart-recovery-contract/1.0"
GENERIC_REQUEST_SCHEMA = "mas-original-owner-ordinary-restart-request/1.0"
GENERIC_REQUEST_KEYS = {"schema_version", "fixture_only", "request_id", "generic_restart_contract_ref",
    "current_binding", "mode_id", "owner_scope", "original_store", "source_identity", "root_profile_sha256",
    "prior_ledger_ref", "prior_state_ref", "original_processes"}
GENERIC_CONTRACT_REF = {"relative_path": ".bounded/mas_product_integrated_closure_r1/product_runtime_r1/mas/production_owner_bridge_r1/root_binding/generic_restart_r1/generic_restart_contract_r1.json",
    "bytes": 13322, "sha256": "2e95e5a9dee879a1de222dfddeb5f599dacdaa4224f7c9b0168a014052adef3f"}


def validate_generic_restart_selector(reference, need):
    need(type(reference) is dict and reference == GENERIC_CONTRACT_REF,
        "GENERIC_RESTART_EXACT_ISSUED_SELECTOR_REQUIRED")


def business_handoff_binding(config):
    from standalone_r1.store_continuity import business_store
    store = business_store(config)
    return {'project_id': store['project_id'], 'scope': store['scope'], 'original_store': store}


def preserve_opaque_business_handoff(observation_ref, *, core, lifecycle_module, lifecycle, embedded_inputs=None):
    """Create one original-supervision migration input; never amend old attempts."""
    def read(reference):
        if embedded_inputs is None:
            pinned, raw = lifecycle_module.file_pin(reference['path'])
            core.need(pinned == reference, 'BUSINESS_HANDOFF_OBSERVATION_PIN_CHANGED')
            return raw
        matches = [row for row in embedded_inputs if row['reference'] == reference]
        core.need(len(matches) == 1, 'BUSINESS_HANDOFF_EXACT_EMBEDDED_ORIGINAL_REQUIRED')
        raw = matches[0]['raw_utf8'].encode('utf-8')
        core.need(len(raw) == reference['bytes'] and core.digest(raw) == reference['sha256'],
            'BUSINESS_HANDOFF_EMBEDDED_ORIGINAL_CHANGED')
        return raw
    raw = read(observation_ref)
    observation = core.document(raw)
    core.need(observation.get('schema_version') == 'mas-pre-close-business-handoff-observation/1.0'
        and observation.get('machine_close_is_not_business_completion') is True
        and observation.get('new_calculations_or_Store_writes') == 0,
        'BUSINESS_HANDOFF_ORIGINAL_OBSERVATION_REQUIRED')
    references = observation['preserved_originals']
    prior = {}
    for name in ('state.json', 'owner-lifecycle.json', 'idle_observation'):
        reference = references[name]['preserved_ref']
        value = read(reference)
        prior[name] = core.document(value)
    state, ledger, idle = prior['state.json'], prior['owner-lifecycle.json'], prior['idle_observation']
    current = core.document(lifecycle_module.file_pin(lifecycle.path)[1])
    attempt = current['attempts'][-1]
    previous = ledger['attempts'][-1]
    identity = state['managed_children']['owner']['listener_process']
    core.need(state['session_id'] == observation['supervisor_session_id']
        and attempt.get('closed_verified') is True
        and attempt['attempt_id'] == previous['attempt_id'] == observation['owner_attempt_id']
        and current['observed_total'] == ledger['observed_total'] == observation['observed_constructor_total']
        and identity['pid'] == idle['owner_pid'] == observation['owner_pid']
        and idle['transport_instance_id'] == idle['owner_session_id'] == observation['transport_instance_id']
        and _native_datetime.datetime.fromisoformat(identity['created_utc'].replace('Z', '+00:00'))
            == _native_datetime.datetime.fromisoformat(observation['owner_birth_utc'].replace('Z', '+00:00')),
        'BUSINESS_HANDOFF_PREVIOUS_OWNER_IDENTITY_CHANGED')
    group = observation['opaque_unknown_group']
    core.need(group['request_ids'] is None
        and type(group['unknown_writes']) is int and group['unknown_writes'] >= 0
        and type(group['unresolved_operations']) is int and group['unresolved_operations'] >= 0
        and group['unknown_writes'] == idle['unknown_writes']
        and group['unresolved_operations'] == idle['unresolved_operations'],
        'BUSINESS_HANDOFF_OPAQUE_AGGREGATE_CHANGED')
    binding = business_handoff_binding(lifecycle.config)
    origin = {key: observation[key] for key in ('supervisor_session_id', 'owner_attempt_id',
        'owner_pid', 'owner_birth_utc', 'transport_instance_id')}
    handoff = {'schema_version': 'mas-original-owner-business-handoff/1.0', 'binding': binding,
        'publisher': {'owner_pid': observation['owner_pid'], 'transport_instance_id': observation['transport_instance_id']},
        'operations': [], 'opaque_unknown_groups': [{'binding': binding, 'origin': origin,
            'unknown_writes': group['unknown_writes'], 'unresolved_operations': group['unresolved_operations'],
            'request_ids': None, 'disposition': 'unknown', 'observation_ref': observation_ref}],
        'read_replay_authorized': False, 'business_completion_inferred': False}
    value = {'schema_version': 'mas-original-owner-business-handoff-migration/1.0',
        'previous_attempt_id': attempt['attempt_id'], 'previous_supervisor_session_id': state['session_id'],
        'binding': binding, 'business_handoff': handoff, 'observation_ref': observation_ref}
    path = core.no_reparse(lifecycle.root / ('business-handoff.migration.' + attempt['attempt_id'] + '.json'))
    with path.open('xb') as stream:
        stream.write(core.canonical(value))
        stream.flush()
        os.fsync(stream.fileno())
    return lifecycle_module.file_pin(path)[0]


def consume_business_handoff_input(ledger, *, core, lifecycle_module, lifecycle):
    """The admitted original before_spawn owns this legacy metadata transition."""
    attempt = ledger['attempts'][-1]
    destination = lifecycle.root / ('business-handoff.migration.' + attempt['attempt_id'] + '.json')
    path = core.no_reparse(lifecycle.root / ('business-handoff.migration-input.' + attempt['attempt_id'] + '.json'))
    if destination.exists() or not path.exists():
        return
    value = core.document(lifecycle_module.file_pin(path)[1])
    core.need(type(value) is dict and set(value) == {'schema_version', 'previous_attempt_id', 'observation_ref', 'embedded_inputs'}
        and value['schema_version'] == 'mas-original-owner-business-handoff-migration-input/1.0'
        and value['previous_attempt_id'] == attempt['attempt_id'] and type(value['embedded_inputs']) is list,
        'BUSINESS_HANDOFF_MIGRATION_INPUT_BINDING_REQUIRED')
    preserve_opaque_business_handoff(value['observation_ref'], core=core, lifecycle_module=lifecycle_module,
        lifecycle=lifecycle, embedded_inputs=value['embedded_inputs'])


def previous_business_handoff(ledger, *, core, lifecycle_module, lifecycle):
    """Read owned supervision only; the original SDK alone reads Store records."""
    attempt = ledger['attempts'][-1]
    binding = business_handoff_binding(lifecycle.config)
    restart = attempt.get('ordinary_restart')
    if restart is not None:
        checkpoint = core.no_reparse(lifecycle.root / ('business-handoff.current.' + restart['startup_operation_id'] + '.json'))
        if checkpoint.exists():
            value = core.document(lifecycle_module.file_pin(checkpoint)[1])
            handoff = value['business_handoff']
            core.need(value.get('schema_version') == 'mas-original-owner-business-checkpoint/1.0'
                and Path(value.get('path', '')) == checkpoint
                and value.get('startup_operation_id') == restart['startup_operation_id']
                and value.get('supervisor_session_id') == restart['supervisor_session_id']
                and handoff.get('binding') == binding
                and core.digest(core.canonical(handoff)) == value.get('business_handoff_sha256'),
                'BUSINESS_HANDOFF_CURRENT_CHECKPOINT_BINDING_CHANGED')
            if attempt.get('process_ids'):
                core.need(handoff['publisher']['owner_pid'] in attempt['process_ids'],
                    'BUSINESS_HANDOFF_PREVIOUS_NATIVE_OWNER_CHANGED')
            return handoff
    raw = b''
    if Path(attempt['stdout_path']).exists() or attempt.get('closed_verified') is True:
        pin, raw = lifecycle_module.file_pin(attempt['stdout_path'])
        if attempt.get('closed_verified') is True:
            core.need(pin == attempt['stdout_pin'], 'BUSINESS_HANDOFF_CLOSED_OWNER_STDOUT_CHANGED')
    # A torn final stream line is retained by its pin, never promoted to a command.
    events = lifecycle_module.events(b''.join(line for line in raw.splitlines(keepends=True)
        if line.endswith(b'\n')))
    latest = next((event for event in reversed(events)
        if event.get('operation') == 'original_owner_business_handoff'), None)
    if latest is not None:
        handoff = latest['business_handoff']
        core.need(core.digest(core.canonical(handoff)) == latest['business_handoff_sha256']
            and handoff['binding'] == binding, 'BUSINESS_HANDOFF_OWNED_PUBLICATION_CHANGED')
        if attempt.get('process_ids'):
            core.need(handoff['publisher']['owner_pid'] in attempt['process_ids'],
                'BUSINESS_HANDOFF_PREVIOUS_NATIVE_OWNER_CHANGED')
        return handoff
    if restart is not None:
        pinned, raw = lifecycle_module.file_pin(restart['snapshot_ref']['path'])
        core.need(pinned == restart['snapshot_ref'], 'BUSINESS_HANDOFF_PREVIOUS_SNAPSHOT_CHANGED')
        prior = core.document(raw).get('business_handoff')
        if prior is not None:
            core.need(prior['binding'] == binding, 'BUSINESS_HANDOFF_PREVIOUS_SCOPE_CHANGED')
            return prior
    path = core.no_reparse(lifecycle.root / ('business-handoff.migration.' + attempt['attempt_id'] + '.json'))
    if not path.exists():
        return {'schema_version': 'mas-original-owner-business-handoff/1.0', 'binding': binding,
            'publisher': {'owner_pid': None, 'transport_instance_id': None, 'identity_status': 'unavailable'},
            'operations': [], 'opaque_unknown_groups': [{'binding': binding,
                'origin': {'owner_attempt_id': attempt['attempt_id'], 'identity_status': 'unavailable'},
                'unknown_writes': None, 'unresolved_operations': None, 'request_ids': None,
                'disposition': 'unknown', 'reason': 'PREVIOUS_BUSINESS_PUBLICATION_UNAVAILABLE'}],
            'read_replay_authorized': False, 'business_completion_inferred': False}
    value = core.document(lifecycle_module.file_pin(path)[1])
    core.need(value.get('schema_version') == 'mas-original-owner-business-handoff-migration/1.0'
        and value.get('previous_attempt_id') == attempt['attempt_id'] and value.get('binding') == binding,
        'BUSINESS_HANDOFF_MIGRATION_PREVIOUS_SCOPE_CHANGED')
    return value['business_handoff']


def validate_generic_restart_contract(value, *, core, source_scope, config):
    core.need(type(value) is dict and value.get("schema_version") == GENERIC_CONTRACT_SCHEMA
        and value.get("status") == "ISSUED_GENERIC_OWNING_RESTART_BOUNDARY_NOT_ACTUAL_CODE_NATIVE_STORE_RECOVERY_OR_START_ACCEPTANCE"
        and value.get("issuer", {}).get("role") == "structure_control"
        and value.get("same_scope_authorization_continues") is True
        and value.get("new_direct_human_confirmation_for_ordinary_restart") is False,
        "GENERIC_RESTART_ADOPTED_OWNING_CONTRACT_REQUIRED")
    scope = value["applies_to"]
    core.need(source_scope.mode_id == "material_mode"
        and value["source_state_id"] == core.document(source_scope.current_binding)["state_id"]
        and _equal(core, scope["owner_scope"], core.document(source_scope.owner_scope))
        and _equal(core, scope["original_store"], config["original_store"]),
        "GENERIC_RESTART_CURRENT_MODE_SCOPE_OR_STORE_CHANGED")
    return value


def generic_restart_metadata(ledger_raw, state_raw, *, core):
    """Current owned metadata, with constructor quality kept diagnostic."""
    ledger, state = core.document(ledger_raw), core.document(state_raw)
    core.need(type(ledger) is dict and ledger.get("schema_version") == "mas-standalone-original-owner-lifecycle/1.0"
        and ledger.get("fixture_only") is False and type(ledger.get("attempts")) is list
        and type(ledger.get("observed_total")) is int and ledger["observed_total"] >= 0
        and type(state) is dict and state.get("schema_version") == "mas-local-standalone-supervisor/1.0"
        and state.get("fixture_only") is False, "GENERIC_RESTART_ORIGINAL_METADATA_REQUIRED")
    unresolved = [row["attempt_id"] for row in ledger["attempts"] if row.get("actual_constructor_calls") is None]
    quality = {"known_observed_constructor_total": ledger["observed_total"],
        "history_completeness": "partial" if unresolved else "complete",
        "exact_constructor_total": None if unresolved else ledger["observed_total"],
        "unresolved_constructor_call_number": None if unresolved else 0,
        "unresolved_historical_attempt_count": len(unresolved), "unresolved_historical_attempt_ids": unresolved}
    identities = {}
    def add(role, record):
        if type(record) is not dict or type(record.get("pid")) is not int or record["pid"] <= 0:
            return
        value = {key: record.get(key) for key in IDENTITY_KEYS}
        value["role"] = role
        old = identities.get(value["pid"])
        if old is None or sum(item is not None for item in value.values()) > sum(item is not None for item in old["identity"].values()):
            identities[value["pid"]] = {"role": role, "identity": value}
    add("supervisor", {"pid": state.get("supervisor_pid")})
    for name, child in state.get("managed_children", {}).items():
        if name not in {"owner", "api", "web"} or type(child) is not dict:
            continue
        creation = child.get("process_creation") or {}
        command = creation.get("command")
        launcher = {"pid": child.get("launcher_pid", child.get("pid")), "parent_pid": creation.get("creator_pid"),
            "executable": command[0] if type(command) is list and command else None,
            "command_line": subprocess.list2cmdline(command) if type(command) is list and command else None,
            "created_utc": creation.get("native_birth")}
        add(name + "_native" if name == "web" else name + "_launcher", launcher)
        add(name + "_native", child.get("listener_process"))
        add("supervisor", {"pid": creation.get("creator_pid"), "parent_pid": creation.get("creator_parent_pid")})
        add("supervisor_launcher", {"pid": creation.get("creator_parent_pid")})
    if ledger["attempts"]:
        restart = ledger["attempts"][-1].get("ordinary_restart", {})
        add("supervisor", restart.get("supervisor_identity"))
        add("owner_launcher", {"pid": ledger["attempts"][-1].get("launcher_pid")})
    return {"schema_version": "mas-original-owner-ordinary-restart-metadata/1.0",
        "prior_session_id": state.get("session_id"), "constructor_history": quality,
        "original_processes": list(identities.values()),
        "prior_ledger_pin": {"bytes": len(ledger_raw), "sha256": core.digest(ledger_raw)},
        "prior_state_pin": {"bytes": len(state_raw), "sha256": core.digest(state_raw)}}


def _validate_generic_request(value, *, core, source_scope, config, contract):
    validate_generic_restart_contract(contract, core=core, source_scope=source_scope, config=config)
    core.need(type(value) is dict and set(value) == GENERIC_REQUEST_KEYS
        and value["schema_version"] == GENERIC_REQUEST_SCHEMA and value["fixture_only"] is False
        and type(value["request_id"]) is str and re.fullmatch("[a-f0-9]{32}", value["request_id"]),
        "GENERIC_RESTART_EXACT_LOCAL_REQUEST_REQUIRED")
    core.need(value["mode_id"] == source_scope.mode_id
        and _equal(core, value["current_binding"], core.document(source_scope.current_binding))
        and _equal(core, value["owner_scope"], core.document(source_scope.owner_scope))
        and _equal(core, value["original_store"], config["original_store"])
        and _equal(core, value["source_identity"], core.document(source_scope.source_identity))
        and value["root_profile_sha256"] == config["_root_profile_sha256"],
        "GENERIC_RESTART_CURRENT_SOURCE_CONFIG_SCOPE_OR_STORE_CHANGED")
    validate_generic_restart_selector(value["generic_restart_contract_ref"], core.need)
    for name in ("prior_ledger_ref", "prior_state_ref"):
        _retired_ref(value[name], core.need)
    return value


def fresh_generic_restart_absence(core, runtime, original_processes, *, _serve_control=None, _lifetime=None):
    return _fresh_partial_absence(core, runtime, original_processes, _serve_control=_serve_control,
        _lifetime=_lifetime, _generic_restart=True)


def is_retired_unobserved(value):
    return type(value) is dict and value.get("failure_stage") == RETIRED_FAILURE_STAGE


def retired_constructor_history(value, need, known_observed=None):
    history = value.get("constructor_history")
    need(is_retired_unobserved(value) and type(history) is dict and set(history) == HISTORY_KEYS
         and type(history["known_observed_constructor_total"]) is int
         and history["known_observed_constructor_total"] == value["observed_total"]
         and history["history_completeness"] == "partial" and history["exact_constructor_total"] is None
         and history["unresolved_constructor_call_number"] is None
         and type(history["unresolved_historical_attempt_count"]) is int
         and history["unresolved_historical_attempt_count"] == 1
         and history["unresolved_historical_attempt_ids"] == [value["original_attempt"]["attempt_id"]],
         "RETIRED_UNKNOWN_HISTORY_QUALITY_REQUIRED")
    observed = history["known_observed_constructor_total"] if known_observed is None else known_observed
    need(type(observed) is int and observed >= history["known_observed_constructor_total"],
         "RETIRED_UNKNOWN_KNOWN_OBSERVATIONS_REQUIRED")
    return {**history, "known_observed_constructor_total": observed,
        "unresolved_historical_attempt_ids": list(history["unresolved_historical_attempt_ids"])}


def _retired_ref(reference, need, *, empty=False):
    need(type(reference) is dict and set(reference) == {"path", "bytes", "sha256"}
         and type(reference["path"]) is str and bool(reference["path"]) and "\x00" not in reference["path"]
         and type(reference["bytes"]) is int and (reference["bytes"] == 0 if empty else reference["bytes"] > 0)
         and type(reference["sha256"]) is str and re.fullmatch("[a-f0-9]{64}", reference["sha256"]),
         "RETIRED_UNKNOWN_EXACT_RAW_REFERENCE_REQUIRED")


def _retired_selected_ref(reference, need):
    if type(reference) is dict and set(reference) == {"path", "bytes", "sha256"}:
        return _retired_ref(reference, need)
    need(type(reference) is dict and set(reference) == {"relative_path", "bytes", "sha256"}
         and type(reference["relative_path"]) is str
         and re.fullmatch(r"[^\\\x00:]+", reference["relative_path"])
         and all(part not in ("", ".", "..") for part in reference["relative_path"].split("/"))
         and type(reference["bytes"]) is int and reference["bytes"] > 0
         and type(reference["sha256"]) is str and re.fullmatch("[a-f0-9]{64}", reference["sha256"]),
         "RETIRED_UNKNOWN_EXACT_SELECTED_REFERENCE_REQUIRED")


def _validate_retired_facts(value, *, core, scope, native):
    need = core.need
    need(type(value) is dict and set(value) == RETIRED_KEYS and value["schema_version"] == SCHEMA
         and value["fixture_only"] is False and value["action"] == "one_original_sdk_existing_store_recovery"
         and value["failure_stage"] == RETIRED_FAILURE_STAGE, "RETIRED_UNKNOWN_EXACT_DISPOSITION_REQUIRED")
    need(type(value["disposition_id"]) is str and re.fullmatch(r"[A-Za-z0-9_-]{1,128}", value["disposition_id"]),
         "RECOVERY_DISPOSITION_ID_REQUIRED")
    for name in ("scope_ref", "implementation_ref", "native_evidence_ref"):
        _retired_selected_ref(value[name], need)
    need(type(value["scope_ref"]) is dict
         and value["scope_ref"].get("bytes") == 16165
         and value["scope_ref"].get("sha256") == "c076d99c6756d34aa6dce49db2195abdb6d9b1987d0ad1e2e5481249839d1b81"
         and type(scope) is dict
         and scope.get("schema_version") == "structure-exact-retired-owner-unknown-count-continuation-interface/1.0"
         and scope.get("status") == "ISSUED_EXACT_UNKNOWN_HISTORY_RECOVERY_INTERPRETATION_NOT_ACTUAL_RECOVERY_ACCEPTANCE"
         and scope.get("owning_decision", {}).get("explicit_selected_branch") == RETIRED_FAILURE_STAGE,
         "RETIRED_UNKNOWN_EXACT_R2_SCOPE_REQUIRED")
    subject = scope["exact_failed_subject"]
    attempt = value["original_attempt"]
    need(type(attempt) is dict and set(attempt) == {"attempt_id", "actual_constructor_calls", "closed_verified",
         "launcher_pid", "prior_observed", "root_profile_sha256", "stdout_path"}
         and attempt["actual_constructor_calls"] is None and attempt["closed_verified"] is False
         and attempt["attempt_id"] == subject["attempt_id"] and value["prior_session_id"] == subject["session_id"]
         and type(attempt["prior_observed"]) is int and attempt["prior_observed"] == subject["prior_observed"]
         and value["observed_total"] == subject["recorded_observed_total"] == attempt["prior_observed"]
         and type(value["observed_total"]) is int and attempt["launcher_pid"] == subject["owner_launcher_pid_historical"]
         and type(attempt["root_profile_sha256"]) is str and re.fullmatch("[a-f0-9]{64}", attempt["root_profile_sha256"])
         and value["original_Popen_exit_code"] == subject["owner_exit_code"] == 1
         and value["normal_close_proven"] is False and value["process_lifetime_settled"] is True
         and value["original_Store_SDK_close_proven"] is False
         and value["established_historical_constructor_calls"] is None,
         "RETIRED_UNKNOWN_ORIGINAL_NULL_ATTEMPT_REQUIRED")
    history = retired_constructor_history(value, need)
    need(_equal(core, history, scope["exact_history_and_count_semantics"]["quality_view_required"]),
         "RETIRED_UNKNOWN_EXACT_ROOT_HISTORY_REQUIRED")
    for name in ("original_ledger_ref", "original_state_ref", "original_stderr_ref", "retirement_ref", "failure_ref", "unresolved_import_edge_ref"):
        _retired_ref(value[name], need)
    _retired_ref(value["original_stdout_ref"], need, empty=True)
    need(value["original_stdout_ref"]["path"] == attempt["stdout_path"]
         and value["original_stdout_ref"]["sha256"] == hashlib.sha256(b"").hexdigest(),
         "RETIRED_UNKNOWN_ORIGINAL_EMPTY_STDOUT_REQUIRED")
    for name, owner_key in (("retirement_ref", "retirement"), ("failure_ref", "failure"),
                             ("unresolved_import_edge_ref", "unresolved_import_edge")):
        need(all(value[name][key] == scope["actual_immutable_input_refs"][owner_key][key] for key in ("bytes", "sha256")),
             "RETIRED_UNKNOWN_OWNER_EVIDENCE_PIN_CHANGED:" + name)
    expected_pids = {"supervisor": subject["supervisor_pid_historical"],
        "supervisor_launcher": subject["supervisor_launcher_pid_historical"],
        "owner_launcher": subject["owner_launcher_pid_historical"],
        "owner_native": subject["owner_native_pid_from_diagnostic_historical"]}
    processes = value["original_processes"]
    need(type(processes) is list and len(processes) == len(RETIRED_ROLES)
         and {row.get("role") for row in processes if type(row) is dict} == RETIRED_ROLES
         and all(type(row) is dict and set(row) == {"role", "identity"}
             and type(row["identity"]) is dict and set(row["identity"]) == IDENTITY_KEYS
             and row["identity"]["role"] == row["role"]
             and row["identity"]["pid"] == expected_pids[row["role"]] for row in processes),
         "RETIRED_UNKNOWN_FOUR_ACTUALLY_CREATED_IDENTITIES_REQUIRED")
    need(type(native) is dict and native.get("status") == "VERIFIED_RETIRED_FAILED_START_WITH_UNKNOWN_CONSTRUCTOR_HISTORY"
         and native.get("proof_variant") == native.get("failure_stage") == RETIRED_FAILURE_STAGE
         and native.get("process_lifetime_settled") is True and native.get("normal_close_proven") is False
         and native.get("original_Store_SDK_close_proven") is False
         and native.get("established_historical_constructor_calls") is None
         and native.get("historical_Store_open_or_write_status") == "unknown" and native.get("Store_recovery_proven") is False
         and _equal(core, native.get("constructor_history"), history)
         and _equal(core, native.get("original_attempt_preserved"), attempt)
         and _equal(core, native.get("expected"), {"observed_total": value["observed_total"],
             "attempt_id": attempt["attempt_id"], "session_id": value["prior_session_id"]})
         and native.get("related_product_processes") == [] and native.get("unclassified_python_node_processes") == []
         and native.get("monitored_listeners") == [] and type(native.get("native_processes")) is list
         and native.get("native_queries") == {"CIM_completed": True, "listeners_completed": True, "errors": []},
         "RETIRED_UNKNOWN_REAL_RETIRED_NATIVE_PROOF_REQUIRED")
    known = native.get("known_original_processes")
    absent = native.get("known_pid_absence")
    need(type(known) is list and len(known) == len(expected_pids)
         and {row.get("role"): row.get("pid") for row in known if type(row) is dict} == expected_pids
         and type(absent) is list and len(absent) == len(expected_pids)
         and {row.get("role"): row.get("pid") for row in absent if type(row) is dict} == expected_pids
         and all(row.get("observed") is None for row in absent), "RETIRED_UNKNOWN_FOUR_NATIVE_ABSENCES_REQUIRED")
    need(all(type(row) is dict and type(row.get("pid")) is int and row["pid"] >= 0
             and row["pid"] not in expected_pids.values() for row in native["native_processes"]),
         "RETIRED_UNKNOWN_NATIVE_CENSUS_CONTRADICTS_ABSENCE")
    lock = native.get("original_lifetime_lock", {})
    need(type(lock) is dict and lock.get("byte_range") == [0, 1]
         and type(lock.get("path")) is str
         and Path(lock["path"]) == Path(attempt["stdout_path"]).parent / "supervisor.lock"
         and lock.get("held_during_native_census_and_worker") is True
         and lock.get("same_identity_before_after") is True and lock.get("normal_closed") is True,
         "RETIRED_UNKNOWN_ORIGINAL_LOCK_PROOF_REQUIRED")
    for name, proof_name in (("original_ledger_ref", "ledger_ref"), ("original_state_ref", "state_ref"),
        ("original_stdout_ref", "original_owner_stdout_ref"), ("original_stderr_ref", "original_owner_stderr_ref"),
        ("retirement_ref", "retirement_ref"), ("failure_ref", "failure_ref"),
        ("unresolved_import_edge_ref", "unresolved_import_edge_ref"), ("scope_ref", "retired_unknown_scope_ref")):
        need(type(native.get(proof_name)) is dict and all(native[proof_name].get(key) == value[name][key]
            for key in ("bytes", "sha256")), "RETIRED_UNKNOWN_NATIVE_INPUT_PIN_CHANGED:" + name)
    return value


def _validate_retired_disposition(value, *, core, source_scope, config, scope, native):
    _validate_retired_facts(value, core=core, scope=scope, native=native)
    core.need(value["mode_id"] == source_scope.mode_id == "material_mode"
        and _equal(core, value["current_binding"], core.document(source_scope.current_binding))
        and _equal(core, value["owner_scope"], core.document(source_scope.owner_scope))
        and _equal(core, value["original_store"], config["original_store"])
        and value["current_binding"]["state_id"] == scope["source_state_id"]
        and _equal(core, value["monitored_ports"], PORTS), "RETIRED_UNKNOWN_CURRENT_MODE_SCOPE_OR_STORE_CHANGED")
    return value


def _validate_retired_metadata(ledger_raw, state_raw, *, core, value, scope, native):
    _validate_retired_facts(value, core=core, scope=scope, native=native)
    ledger, state = core.document(ledger_raw), core.document(state_raw)
    core.need(ledger.get("schema_version") == "mas-standalone-original-owner-lifecycle/1.0"
        and ledger.get("fixture_only") is False and ledger.get("observed_total") == value["observed_total"]
        and type(ledger.get("attempts")) is list and bool(ledger["attempts"])
        and _equal(core, ledger["attempts"][-1], value["original_attempt"])
        and sum(row.get("attempt_id") == value["original_attempt"]["attempt_id"] for row in ledger["attempts"]) == 1
        and state.get("schema_version") == "mas-local-standalone-supervisor/1.0"
        and state.get("fixture_only") is False
        and state.get("session_id") == value["prior_session_id"] and state.get("operation") == "normal_close_blocked"
        and state.get("managed_children", {}).get("owner", {}).get("exit_code") == 1
        and _equal(core, state["managed_children"]["owner"]["process_creation"]["selected_build"],
            scope["exact_failed_subject"]["selected_build"]), "RETIRED_UNKNOWN_ORIGINAL_METADATA_CHANGED")
    for data, name in ((ledger_raw, "original_ledger_ref"), (state_raw, "original_state_ref")):
        core.need(len(data) == value[name]["bytes"] and hashlib.sha256(data).hexdigest() == value[name]["sha256"],
                  "RETIRED_UNKNOWN_ORIGINAL_METADATA_PIN_CHANGED:" + name)
    return True


def _equal(core, left, right):
    return core.canonical(left) == core.canonical(right)


def _original_owner_command(original, observed_total):
    # Nonrecursive exact argv from the qualified services_seven_owner_r1 caller.
    # Calling its dynamic command here would reenter lifecycle.next_prior().
    return (str(original.PYTHON), "-B", "-X", "utf8", "-m", "material_pipeline_integration_r1.runner",
            "--run", "--watch", "--interval", "30", "--prior-owner-constructors", str(observed_total))


def _supervisor_start_refusal(core, value, scope, native):
    """Join a Root-selected failed supervisor to the unchanged original Owner."""
    if "supervisor_start_refusal" not in scope:
        return None
    need = core.need
    relation = scope["supervisor_start_refusal"]
    need(scope.get("schema_version") == "structure-original-owner-unexpected-termination-scope/1.0"
         and scope.get("native_identity_policy") == PARTIAL_NATIVE_IDENTITY_POLICY
         and type(relation) is dict and set(relation) == {"schema_version", "owner_identity",
             "supervisor_session_id", "supervisor_pid", "ledger_ref", "state_ref",
             "native_evidence_ref", "refusal_reason"}
         and relation["schema_version"] == "structure-original-owner-supervisor-start-refusal/1.0"
         and _equal(core, relation["owner_identity"], scope.get("expected"))
         and _equal(core, relation["owner_identity"], {"observed_total": value["observed_total"],
             "attempt_id": value["original_attempt"]["attempt_id"], "session_id": value["prior_session_id"]})
         and type(relation["supervisor_session_id"]) is str
         and re.fullmatch(r"[a-f0-9]{32}", relation["supervisor_session_id"])
         and relation["supervisor_session_id"] != value["prior_session_id"]
         and type(relation["supervisor_pid"]) is int and relation["supervisor_pid"] > 0
         and relation["supervisor_pid"] not in {row["identity"]["pid"] for row in value["original_processes"]}
         and type(relation["refusal_reason"]) is str and bool(relation["refusal_reason"])
         and "\x00" not in relation["refusal_reason"], "RECOVERY_EXACT_SUPERVISOR_START_REFUSAL_REQUIRED")
    for name in ("ledger_ref", "state_ref", "native_evidence_ref"):
        reference = relation[name]
        need(type(reference) is dict and set(reference) == {"path", "bytes", "sha256"}
             and type(reference["path"]) is str and bool(reference["path"]) and "\x00" not in reference["path"]
             and type(reference["bytes"]) is int and reference["bytes"] > 0
             and type(reference["sha256"]) is str and re.fullmatch(r"[a-f0-9]{64}", reference["sha256"]),
             "RECOVERY_SUPERVISOR_REFUSAL_EXACT_SOURCE_PIN_REQUIRED:" + name)
    need(all(relation["ledger_ref"][key] == scope.get("original_ledger_snapshot_ref", {}).get(key)
             for key in ("bytes", "sha256")), "RECOVERY_SUPERVISOR_REFUSAL_ORIGINAL_LEDGER_CHANGED")
    if native.get("schema_version") == "structure-original-owner-native-supervisor-start-refusal/1.0":
        need(set(native) == {"schema_version", "fixture_only", "expected", "refused_supervisor",
                 "ledger_ref", "state_ref", "source_native_ref", "status"}
             and native["fixture_only"] is False
             and native["status"] == "ROOT_TYPED_RELATION_ONLY_NOT_FRESH_NATIVE_ABSENCE_OR_NORMAL_CLOSE"
             and _equal(core, native["expected"], relation["owner_identity"])
             and _equal(core, native["refused_supervisor"], {"session_id": relation["supervisor_session_id"],
                 "supervisor_pid": relation["supervisor_pid"]})
             and all(_equal(core, native[name], relation[role]) for name, role in (
                 ("ledger_ref", "ledger_ref"), ("state_ref", "state_ref"),
                 ("source_native_ref", "native_evidence_ref"))),
             "RECOVERY_EXACT_SUPERVISOR_REFUSAL_NATIVE_RELATION_REQUIRED")
    return relation


def validate_current_metadata(ledger_raw, state_raw, *, core, value, scope, native):
    """Pure metadata join shared by installer, Gate and Start; no recovery write."""
    if value.get("schema_version") == GENERIC_REQUEST_SCHEMA:
        context = generic_restart_metadata(ledger_raw, state_raw, core=core)
        core.need(all(context["prior_" + name + "_pin"] == {key: value["prior_" + name + "_ref"][key]
                      for key in ("bytes", "sha256")} for name in ("ledger", "state"))
            and _equal(core, context["original_processes"], value["original_processes"]),
            "GENERIC_RESTART_PRIOR_METADATA_OR_IDENTITIES_CHANGED")
        return True
    if is_retired_unobserved(value):
        return _validate_retired_metadata(ledger_raw, state_raw, core=core, value=value, scope=scope, native=native)
    need = core.need
    ledger, state = core.document(ledger_raw), core.document(state_raw)
    relation = _supervisor_start_refusal(core, value, scope, native)
    need(type(ledger) is dict and ledger.get("schema_version") == "mas-standalone-original-owner-lifecycle/1.0"
         and ledger.get("fixture_only") is False and type(ledger.get("observed_total")) is int
         and ledger["observed_total"] == value["observed_total"]
         and type(ledger.get("attempts")) is list and bool(ledger["attempts"])
         and _equal(core, ledger["attempts"][-1], value["original_attempt"])
         and ledger["attempts"][-1]["closed_verified"] is False
         and ledger["attempts"][-1]["actual_constructor_calls"] == 1
         and type(state) is dict and state.get("schema_version") == "mas-local-standalone-supervisor/1.0",
         "RECOVERY_ORIGINAL_LIFETIME_METADATA_CHANGED")
    if relation is None:
        need(state.get("session_id") == value["prior_session_id"],
             "RECOVERY_ORIGINAL_OWNER_SESSION_REQUIRED")
    else:
        need(state.get("fixture_only") is False and state.get("operation") == "start_refused"
             and state.get("managed_children") == {} and type(state.get("managed_children")) is dict
             and state.get("session_id") == relation["supervisor_session_id"]
             and type(state.get("supervisor_pid")) is int and state["supervisor_pid"] == relation["supervisor_pid"]
             and state.get("last_error") == relation["refusal_reason"],
             "RECOVERY_EXACT_CURRENT_SUPERVISOR_START_REFUSAL_REQUIRED")
    for raw, key in ((ledger_raw, "ledger_ref"), (state_raw, "state_ref")):
        references = [native.get(key)]
        if relation is not None:
            references.append(relation[key])
        elif scope.get("native_identity_policy") == PARTIAL_NATIVE_IDENTITY_POLICY:
            references.append(scope.get("original_ledger_snapshot_ref" if key == "ledger_ref"
                                        else "original_state_snapshot_ref"))
        for reference in references:
            need(type(reference) is dict and len(raw) == reference.get("bytes")
                 and hashlib.sha256(raw).hexdigest() == reference.get("sha256"),
                 "RECOVERY_EXACT_CURRENT_METADATA_PIN_CHANGED:" + key)
    return True


def validate_disposition(value, *, core, source_scope, config, scope, native):
    """Pure wire/current-metadata joins; absence is still reobserved under lock."""
    if value.get("schema_version") == GENERIC_REQUEST_SCHEMA:
        return _validate_generic_request(value, core=core, source_scope=source_scope, config=config, contract=scope)
    if is_retired_unobserved(value):
        return _validate_retired_disposition(value, core=core, source_scope=source_scope, config=config, scope=scope, native=native)
    need = core.need
    need(type(value) is dict and set(value) == KEYS and value["schema_version"] == SCHEMA
         and value["fixture_only"] is False and value["action"] == "one_original_sdk_existing_store_recovery",
         "RECOVERY_EXACT_DISPOSITION_REQUIRED")
    need(type(value["disposition_id"]) is str and re.fullmatch(r"[A-Za-z0-9_-]{1,128}", value["disposition_id"]),
         "RECOVERY_DISPOSITION_ID_REQUIRED")
    need(value["mode_id"] == source_scope.mode_id
         and _equal(core, value["current_binding"], core.document(source_scope.current_binding))
         and _equal(core, value["owner_scope"], core.document(source_scope.owner_scope))
         and _equal(core, value["original_store"], config["original_store"]),
         "RECOVERY_CURRENT_MODE_OWNER_BINDING_OR_STORE_CHANGED")
    need(type(value["observed_total"]) is int and value["observed_total"] > 0
         and value["normal_close_proven"] is False and value["original_Popen_exit_code"] == "unknown"
         and _equal(core, value["monitored_ports"], PORTS), "RECOVERY_ABNORMAL_ORIGINAL61_ONLY")
    need(type(value["original_attempt"]) is dict, "RECOVERY_COMPLETE_UNCHANGED_ORIGINAL61_ATTEMPT_REQUIRED")
    legacy_scope = type(scope) is dict and scope.get("schema_version") == "structure-original61-unexpected-termination-scope/1.0"
    need(type(scope) is dict and (legacy_scope or scope.get("schema_version") == "structure-original-owner-unexpected-termination-scope/1.0")
         and scope.get("normal_close_proven") is False
         and scope.get("original_Popen_exit_code") == "unknown_unrecoverable_by_absence_only"
         and _equal(core, scope.get("original61_attempt_preserved" if legacy_scope else "original_attempt_preserved"), value["original_attempt"])
         and _equal(core, scope.get("expected"), {"observed_total": value["observed_total"],
              "attempt_id": value["original_attempt"].get("attempt_id"), "session_id": value["prior_session_id"]}),
         "RECOVERY_EXACT_ROOT_ORIGINAL61_SCOPE_REQUIRED")
    native_policy = scope.get("native_identity_policy")
    need(native_policy is None or (not legacy_scope and native_policy == PARTIAL_NATIVE_IDENTITY_POLICY),
         "RECOVERY_NATIVE_IDENTITY_POLICY_UNKNOWN")
    attempt = value["original_attempt"]
    need(type(attempt) is dict and set(attempt) == {"attempt_id", "actual_constructor_calls", "closed_verified",
         "counter_event_sha256", "launcher_pid", "prior_observed", "root_profile_sha256", "stdout_path"}
         and type(attempt["prior_observed"]) is int and attempt["prior_observed"] + 1 == value["observed_total"]
         and type(attempt["actual_constructor_calls"]) is int and attempt["actual_constructor_calls"] == 1
         and attempt["closed_verified"] is False and type(attempt["launcher_pid"]) is int
         and attempt["launcher_pid"] > 0
         and all(type(attempt[key]) is str and re.fullmatch(r"[a-f0-9]{64}", attempt[key])
                 for key in ("counter_event_sha256", "root_profile_sha256"))
         and type(attempt["attempt_id"]) is str and re.fullmatch(r"[a-f0-9]{32}", attempt["attempt_id"]),
         "RECOVERY_COMPLETE_UNCHANGED_ORIGINAL61_ATTEMPT_REQUIRED")
    stdout = value["original_stdout_ref"]
    need(type(stdout) is dict and set(stdout) == {"path", "bytes", "sha256"}
         and stdout["path"] == attempt["stdout_path"] and type(stdout["bytes"]) is int and stdout["bytes"] > 0
         and type(stdout["sha256"]) is str and re.fullmatch(r"[a-f0-9]{64}", stdout["sha256"]),
         "RECOVERY_COMPLETE_ORIGINAL_STDOUT_PIN_REQUIRED")
    original_native = scope.get("native_original61_ref" if legacy_scope else "native_evidence_ref", {})
    legacy_native = type(native) is dict and native.get("status") == "ALL_SEVEN_ORIGINAL_PROCESSES_AND_PRODUCT_LISTENERS_ABSENT_NORMAL_CLOSE_NOT_PROVEN"
    capture_absence = (not legacy_scope and type(native) is dict
         and native.get("schema_version") == "mas-parameterized-original-lifecycle-native-observation/1.0"
         and native.get("status") == "PRECONDITION_NOT_CONFIRMED_NO_LIFECYCLE_PERMISSION_INFERRED"
         and native.get("phase") == "CaptureIdentity"
         and native.get("failure", {}).get("reason") == "REQUESTED_PID_NOT_OBSERVED:supervisor"
         and native.get("preparation_is_lifecycle_authorization") is False
         and native.get("captured_process_identities") is None
         and native.get("old_process_identity_observations") is None
         and native.get("original_Store_Host_HTTP_or_lifecycle_actions") == 0
         and native.get("Store_open_copy_hash_or_constructor_calls") == 0)
    need(type(native) is dict, "RECOVERY_ORIGINAL_NATIVE_BASELINE_REQUIRED")
    refusal = _supervisor_start_refusal(core, value, scope, native)
    refusal_native = (refusal is not None
         and native.get("schema_version") == "structure-original-owner-native-supervisor-start-refusal/1.0")
    need(refusal_native or ((legacy_native or capture_absence)
         and _equal(core, native.get("expected"), scope["expected"])
         and (capture_absence or (native.get("normal_exit_proven") is False
              and native.get("exit_codes_not_inferred_from_absence") is True))
         and native.get("related_product_processes") == [] and native.get("monitored_listeners") == []
         and native.get("unclassified_python_node_processes") == []
         and (capture_absence or _equal(core, native.get("monitored_ports"), PORTS))
         and native.get("native_queries", {}).get("CIM_completed") is True
         and native.get("native_queries", {}).get("listeners_completed") is True
         and native.get("native_queries", {}).get("errors") == []), "RECOVERY_ORIGINAL_NATIVE_BASELINE_REQUIRED")
    received = value["native_evidence_ref"]
    need(type(received) is dict and received.get("bytes") == original_native.get("bytes")
         and received.get("sha256") == original_native.get("sha256"), "RECOVERY_EXPLICIT_NATIVE_COPY_PIN_CHANGED")
    if native_policy == PARTIAL_NATIVE_IDENTITY_POLICY:
        need(all(_equal(core, scope.get(key), value[key]) for key in
                 ("current_binding", "mode_id", "owner_scope", "original_store"))
             and scope.get("normal_start_prior") == value["observed_total"],
             "RECOVERY_PARTIAL_SCOPE_CURRENT_BINDING_CHANGED")
        for native_key, scope_key in (("ledger_ref", "original_ledger_snapshot_ref"),
                                      ("state_ref", "original_state_snapshot_ref")):
            before = refusal["state_ref"] if refusal is not None and native_key == "state_ref" else scope.get(scope_key)
            captured = native.get(native_key)
            need(type(before) is dict and type(captured) is dict
                 and all(before.get(key) == captured.get(key) for key in ("bytes", "sha256"))
                 and type(before.get("bytes")) is int and before["bytes"] > 0
                 and type(before.get("sha256")) is str and re.fullmatch(r"[a-f0-9]{64}", before["sha256"]),
                 "RECOVERY_PARTIAL_NATIVE_LEDGER_OR_STATE_PIN_CHANGED")
        before = scope.get("original_stdout_snapshot_ref", {})
        need(all(before.get(key) == stdout[key] for key in ("bytes", "sha256")),
             "RECOVERY_PARTIAL_ORIGINAL_STDOUT_PIN_CHANGED")
    if legacy_native:
        rows = native.get("old_process_identity_observations")
        need(type(rows) is list and len(rows) == 7
             and all(type(row) is dict and row.get("observed") is None and row.get("same_original_process") is False
                     and row.get("pid_reused_with_different_identity") is False
                     for row in rows), "RECOVERY_SEVEN_ORIGINAL_IDENTITIES_REQUIRED")
        identities = [{"role": row["role"], "identity": row["expected"]} for row in rows]
    else:
        # These are Root-held prior identities, never newly observed identities.
        # The real failed CaptureIdentity report stays unchanged; fresh absence
        # under the original lifetime lock still validates this exact vector.
        identities = value["original_processes"]
    need(type(identities) is list and len(identities) == 7
         and all(type(row) is dict and set(row) == {"role", "identity"}
                 and type(row["identity"]) is dict and set(row["identity"]) == IDENTITY_KEYS
                 for row in identities), "RECOVERY_SEVEN_ORIGINAL_IDENTITIES_REQUIRED")
    partial = native_policy == PARTIAL_NATIVE_IDENTITY_POLICY
    need(_equal(core, value["original_processes"], identities)
         and {row["role"] for row in identities} == ROLES
         and len({row["identity"]["pid"] for row in identities}) == 7
         and all(set(row["identity"]) == IDENTITY_KEYS
                 and row["identity"]["role"] == row["role"]
                 and type(row["identity"]["pid"]) is int and row["identity"]["pid"] > 0
                 and (type(row["identity"]["parent_pid"]) is int
                      or (partial and row["identity"]["parent_pid"] is None))
                 and all((type(row["identity"][key]) is str and bool(row["identity"][key])
                          and "\x00" not in row["identity"][key])
                         or (partial and row["identity"][key] is None)
                         for key in ("executable", "command_line", "created_utc")) for row in identities)
         and next(row["identity"]["pid"] for row in identities if row["role"] == "owner_launcher")
             == attempt["launcher_pid"], "RECOVERY_ORIGINAL_PROCESS_IDENTITY_CHANGED")
    return value


class _CurrentServeControl:
    """Transient binding to this original serve lock/session; no authority grant."""
    def __init__(self, controller, supervisor, port):
        controller.core.need(supervisor is controller.supervisor and port == 44939,
                             "RECOVERY_EXACT_CURRENT_SERVE_CONTROL_REQUIRED")
        self.controller, self.supervisor = controller, supervisor
        self.session, self.pid, self.port = supervisor.session, os.getpid(), port

    def snapshot(self, core, runtime, original_processes):
        controller = self.controller
        core.need(type(controller) is _RecoveryController and controller.core is core
                  and controller.serve_control is self and not controller.closed
                  and controller.supervisor is self.supervisor
                  and self.session == self.supervisor.session
                  and type(self.session) is str and re.fullmatch(r"[a-f0-9]{32}", self.session)
                  and self.pid == os.getpid() and self.port == 44939
                  and Path(runtime) == controller.runtime
                  and _equal(core, original_processes, controller.value["original_processes"])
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


def _native_unrelated_pid_reuse(need, runtime, expected, observed, *, classify=None):
    before = _native_complete_identity(need, expected)
    after = _native_complete_identity(need, observed)
    need(before[0] == after[0], "RECOVERY_NATIVE_PID_IDENTITY_JOIN_CHANGED")
    need(before != after and before[4] != after[4],
         "RECOVERY_ORIGINAL_NATIVE_PROCESS_STILL_PRESENT_OR_IDENTITY_UNKNOWN")
    # Core owns the selected classifier; the exact Source loaders can provide
    # the same API without importing an unqualified module by search path.
    if classify is None:
        from process_identity import classify_runtime_process as classify
    classified = classify(observed, runtime)
    need(classified["conflict"] is False,
         "RECOVERY_REUSED_PID_IS_RUNTIME_OR_RESIDUAL_OWNER_OR_UNCLASSIFIED:" +
         json.dumps(classified, sort_keys=True, ensure_ascii=False, separators=(",", ":")))
    return True


def _partial_lifetime_snapshot(core, runtime, lifetime):
    expected = Path(runtime) / "standalone_r1" / "runtime" / "supervisor.lock"
    if type(lifetime) is core.LifetimeLock and lifetime.path != expected:
        from installation_instance import read_instance_and_profile, resolve_installation_layout
        record, profile = read_instance_and_profile(runtime)
        core.need(record["schema_version"] in ("mas-installation-instance/1.2", "mas-installation-instance/1.3"), "RECOVERY_SELECTED_PORTABLE_INSTALLATION_REQUIRED")
        expected = resolve_installation_layout(record, profile, runtime)["state_root"] / "supervisor.lock"
    core.need(type(lifetime) is core.LifetimeLock and lifetime.stream is not None
              and not lifetime.stream.closed
              and lifetime.path == expected,
              "RECOVERY_PARTIAL_SAME_ORIGINAL_LIFETIME_REQUIRED")
    held, named = os.fstat(lifetime.stream.fileno()), core.no_reparse(lifetime.path).stat()
    identity = (held.st_dev, held.st_ino, held.st_nlink)
    core.need(identity == (named.st_dev, named.st_ino, named.st_nlink) and held.st_nlink == 1,
              "RECOVERY_ORIGINAL_LIFETIME_LOCK_IDENTITY_CHANGED")
    return lifetime.stream, identity


def _native_current_command_line():
    command = ctypes.windll.kernel32.GetCommandLineW
    command.restype = ctypes.c_wchar_p
    return command()


def _partial_declared_identity_absence(core, processes, original_processes):
    """A present numeric slot needs the original and current recorded births."""
    declared = {row["identity"]["pid"] for row in original_processes}
    matching = [row for row in processes if row.get("pid") in declared]
    if not matching:
        return set()
    from process_identity import inspect_original_process_absence as inspect
    core.need(callable(inspect), "SHARED_ORIGINAL_PROCESS_IDENTITY_ABSENCE_VERIFIER_REQUIRED")
    proof = inspect(matching, original_processes, seam="recovery")
    # A query fragment proves only its matching rows, not absence of other PIDs.
    observations = [row for row in proof["observations"] if row["pid_present"]]
    core.need(proof["safe_to_proceed"] and len(observations) == len(matching)
              and all(row["birth_comparison"] == "exact_birth_different" for row in observations),
              "RECOVERY_DECLARED_PROCESS_IDENTITY_PRESENT_OR_BIRTH_UNKNOWN:" +
              core.canonical({"matching_original_identity_observations": observations,
                              "issues": proof["issues"]}).decode("utf-8"))
    return {row["observed"]["pid"] for row in observations}


def _partial_actor_pids(core, processes, original_pids, *, original_processes=None, runtime=None):
    """Admit this actor, its venv launcher and its exact current desktop parent."""
    if original_processes is not None:
        original_pids = set(original_pids) - _partial_declared_identity_absence(core, processes, original_processes)
    core.need(os.getpid() not in original_pids, "RECOVERY_DECLARED_PID_STILL_PRESENT")
    actors = [row for row in processes if row.get("pid") == os.getpid()]
    core.need(len(actors) == 1, "RECOVERY_CURRENT_ACTOR_NATIVE_IDENTITY_UNKNOWN")
    actor = actors[0]
    identity = _native_complete_identity(core.need, actor)
    executable = _native_absolute_identity_path(core.need, sys.executable)
    base = _native_absolute_identity_path(core.need, getattr(sys, "_base_executable", sys.executable))
    core.need(identity[1] == os.getppid() and identity[2] in {executable, base}
              and actor["command_line"] == _native_current_command_line(),
              "RECOVERY_CURRENT_ACTOR_NATIVE_IDENTITY_CHANGED")
    permitted = {actor["pid"]}
    launcher = identity
    if executable != base and identity[2] == base:
        parents = [row for row in processes if row.get("pid") == identity[1]]
        core.need(len(parents) == 1, "RECOVERY_CURRENT_VENV_LAUNCHER_UNKNOWN")
        parent = parents[0]
        before = _native_complete_identity(core.need, parent)
        core.need(before[0] not in original_pids and before[2] == executable
                  and parent["command_line"] == actor["command_line"]
                  and before[4] <= identity[4], "RECOVERY_CURRENT_VENV_LAUNCHER_CHANGED")
        permitted.add(before[0])
        launcher = before
    if runtime is not None:
        path = lambda value: _native_absolute_identity_path(core.need, str(value))
        argv = core.parse_command_line(actor['command_line'])
        # Only the installed desktop-session command can retain its GUI ancestor.
        desktop_session = (len(argv) == 7 and tuple(argv[1:5]) == ('-I', '-B', '-X', 'utf8')
            and tuple(argv[6:]) == ('desktop-session',)
            and path(argv[0]) == path(Path(runtime) / 'standalone_runtime_r1/venv/Scripts/python.exe')
            and path(argv[5]) == path(Path(runtime) / 'standalone_r1/public_entry.py'))
        if desktop_session:
            parents = [row for row in processes if row.get('pid') == launcher[1]]
            if len(parents) == 1:
                desktop = _native_complete_identity(core.need, parents[0])
                if desktop[2] == path(Path(runtime) / 'desktop/MAS.exe'):
                    core.need(desktop[0] not in original_pids and desktop[4] <= launcher[4],
                              'RECOVERY_CURRENT_DESKTOP_ANCESTOR_CHANGED')
                    command = core.parse_command_line(desktop[3])
                    core.need(path(command[0]) == desktop[2], 'RECOVERY_CURRENT_DESKTOP_COMMAND_CHANGED')
                    permitted.add(desktop[0])
    return permitted


def _fresh_partial_absence(core, runtime, original_processes, *, _serve_control, _lifetime, _retired_unknown=False, _generic_restart=False):
    core.need(os.name == "nt", "RECOVERY_WINDOWS_NATIVE_ABSENCE_REQUIRED")
    required_roles = RETIRED_ROLES if _retired_unknown else ROLES
    core.need(type(original_processes) is list and (_generic_restart or len(original_processes) == len(required_roles))
              and all(type(row) is dict and set(row) == {"role", "identity"}
                      and type(row["identity"]) is dict and set(row["identity"]) == IDENTITY_KEYS
                      and type(row["identity"]["pid"]) is int and row["identity"]["pid"] > 0
                      and row["identity"]["role"] == row["role"] for row in original_processes)
              and ({row["role"] for row in original_processes} <= ROLES if _generic_restart else
                   {row["role"] for row in original_processes} == required_roles),
              "RECOVERY_EXACT_DECLARED_PIDS_REQUIRED")
    pids = {row["identity"]["pid"] for row in original_processes}
    core.need(len(pids) == (len(original_processes) if _generic_restart else len(required_roles)), "RECOVERY_EXACT_DECLARED_PIDS_REQUIRED")
    control = None
    if _serve_control is not None:
        normal = sys.modules.get("normal_history_prefix_reader_r1")
        direct = type(_serve_control) is _CurrentServeControl
        history = (normal is not None and type(_serve_control) is normal._CurrentServeControl
                   and (type(_serve_control.controller.tail_recovery) is _RecoveryController
                        or (_generic_restart and _serve_control.controller.generic_contract is not None)))
        core.need(direct or history, "RECOVERY_CURRENT_SERVE_CONTROL_TYPE_REQUIRED")
        control = _serve_control.snapshot(core, runtime, original_processes)
        lifetime = _serve_control.controller.lock_object
        core.need(_lifetime is None or _lifetime is lifetime,
                  "RECOVERY_PARTIAL_SAME_ORIGINAL_LIFETIME_REQUIRED")
    else:
        lifetime = _lifetime
    held = _partial_lifetime_snapshot(core, runtime, lifetime)
    # Runtime stays in this actor; it never occurs in the probe command line.
    # No Python family or arbitrary parent is exempt.
    script = r"""
$ErrorActionPreference='Stop'
[Console]::OutputEncoding=[Text.UTF8Encoding]::new($false)
if ($PSVersionTable.PSEdition -ne 'Core' -or $PSVersionTable.PSVersion.Major -ne 7 -or $PSVersionTable.PSVersion.PreReleaseLabel) { throw 'STABLE_POWERSHELL_7_REQUIRED' }
$masInput=[Console]::In.ReadToEnd()|ConvertFrom-Json
$masMapRow={
    [ordered]@{pid=[int]$_.ProcessId;parent_pid=[int]$_.ParentProcessId;name=$_.Name;
      executable=$_.ExecutablePath;command_line=$_.CommandLine;
      created_utc=$(if($null -ne $_.CreationDate){$_.CreationDate.ToUniversalTime().ToString('o')}else{$null})}
}
$masProcesses=@(Get-CimInstance Win32_Process -ErrorAction Stop | ForEach-Object $masMapRow)
if($masProcesses.Count -eq 0){throw 'EMPTY_SYSTEM_CIM_SNAPSHOT_NOT_ACCEPTED'}
$masBudget=2000
$masRuntime=([string]$masInput.runtime).Replace('\','/').TrimEnd('/').ToLowerInvariant()
$masObserveIncomplete={
param($masRows)
$masIdentityRequeries=@()
$masClock=[Diagnostics.Stopwatch]::StartNew()
$masWaited=$false
foreach($masRow in $masRows){
    $masExeName=if($masRow.executable){([string]$masRow.executable).Replace('\','/').Split('/')[-1]}else{''}
    $masFamily=([string]$masRow.name).ToLowerInvariant() -in @('python.exe','pythonw.exe','node.exe') -or $masExeName.ToLowerInvariant() -in @('python.exe','pythonw.exe','node.exe')
    if($masFamily -and (-not $masRow.name -or -not $masRow.created_utc -or -not $masRow.executable -or -not $masRow.command_line -or $masRow.pid -le 0 -or $masRow.parent_pid -le 0)){
        $masCheck=[ordered]@{pid=$masRow.pid;CIM_completed=$false;processes=@();error=$null;observations=@();wait_budget_ms=$masBudget}
        while($true){
            $masCheck.CIM_completed=$false;$masCheck.processes=@();$masCheck.error=$null
            try{
                if($masRow.pid -le 0){throw 'POSITIVE_EXACT_PID_REQUIRED'}
                $masCheck.processes=@(Get-CimInstance Win32_Process -Filter ('ProcessId=' + [int]$masRow.pid) -ErrorAction Stop | ForEach-Object $masMapRow)
                $masCheck.CIM_completed=$true
            }catch{$masCheck.error=$_.Exception.Message}
            $masCheck.observations+=,[ordered]@{elapsed_ms=[long]$masClock.ElapsedMilliseconds;CIM_completed=$masCheck.CIM_completed;processes=@($masCheck.processes);error=$masCheck.error}
            if(-not $masCheck.CIM_completed -or $null -ne $masCheck.error -or $masCheck.processes.Count -ne 1){break}
            $masCurrent=$masCheck.processes[0]
            if($masCurrent.name -and $masCurrent.created_utc -and $masCurrent.executable -and $masCurrent.command_line -and $masCurrent.pid -gt 0 -and $masCurrent.parent_pid -gt 0){break}
            if(-not $masRow.created_utc -or $masRow.pid -in $masInput.original_pids -or $masCurrent.pid -ne $masRow.pid){break}
            $masConflict=$false
            foreach($masField in @('created_utc','parent_pid','executable','command_line','name')){
                if($masRow[$masField] -and $masCurrent[$masField] -and $masRow[$masField] -cne $masCurrent[$masField]){$masConflict=$true}
            }
            $masRelated=$false
            foreach($masSeen in @($masRow,$masCurrent)){
                if($masSeen.executable){$masExe=([string]$masSeen.executable).Replace('\','/').ToLowerInvariant();if($masExe -eq $masRuntime -or $masExe.StartsWith($masRuntime+'/')){$masRelated=$true}}
            }
            if($masConflict -or $masRelated -or $masClock.ElapsedMilliseconds -ge $masBudget){break}
            $masRemaining=$masBudget-$masClock.ElapsedMilliseconds
            if($masRemaining -le 0){break}
            Start-Sleep -Milliseconds ([Math]::Min(100,$masRemaining))
            $masWaited=$true
        }
        $masIdentityRequeries+=,$masCheck
    }
}
[ordered]@{queries=$masIdentityRequeries;waited=$masWaited}
}
$masFirst=& $masObserveIncomplete $masProcesses
$masIdentityRequeries=$masFirst.queries
$masFinalProcesses=$null
$masFinalIdentityRequeries=@()
if($masFirst.waited){
    $masFinalProcesses=@(Get-CimInstance Win32_Process -ErrorAction Stop | ForEach-Object $masMapRow)
    $masFinal=& $masObserveIncomplete $masFinalProcesses
    $masFinalIdentityRequeries=$masFinal.queries
}
$masListeners=@(Get-NetTCPConnection -State Listen -ErrorAction Stop | Where-Object {$_.LocalPort -in $masInput.ports} | ForEach-Object {
    [ordered]@{address=$_.LocalAddress;port=[int]$_.LocalPort;pid=[int]$_.OwningProcess}
})
[ordered]@{native_queries=[ordered]@{CIM_completed=$true;listeners_completed=$true;errors=@()};processes=$masProcesses;listeners=$masListeners;identity_requeries=$masIdentityRequeries;final_processes=$masFinalProcesses;final_identity_requeries=$masFinalIdentityRequeries}|ConvertTo-Json -Depth 10 -Compress
"""
    result = subprocess.run([core.pwsh_executable(), "-NoLogo", "-NoProfile", "-NonInteractive", "-Command", script],
        input=core.canonical({"ports": current_application_ports(), "original_pids": sorted(pids), "runtime": str(runtime)}),
        capture_output=True, timeout=20, creationflags=core.hidden_flags())
    core.need(result.returncode == 0, "RECOVERY_FRESH_NATIVE_ABSENCE_UNKNOWN")
    observed = core.document(result.stdout.decode("utf-8-sig"))
    core.need(type(observed) is dict and set(observed) == {"native_queries", "processes", "listeners", "identity_requeries", "final_processes", "final_identity_requeries"}
              and observed["native_queries"] == {"CIM_completed": True, "listeners_completed": True, "errors": []}
              and type(observed["processes"]) is list and bool(observed["processes"])
              and all(type(row) is dict for row in observed["processes"])
              and type(observed["listeners"]) is list and type(observed["identity_requeries"]) is list
              and type(observed["final_identity_requeries"]) is list
              and (observed["final_processes"] is not None or observed["final_identity_requeries"] == [])
              and (observed["final_processes"] is None or (type(observed["final_processes"]) is list
                   and bool(observed["final_processes"]) and all(type(row) is dict for row in observed["final_processes"]))),
              "RECOVERY_FRESH_NATIVE_CLASSIFICATION_UNKNOWN")
    processes = observed["processes"]
    _partial_declared_identity_absence(core, processes, original_processes)

    def gaps(row):
        missing = [key for key in ("name", "created_utc", "executable", "command_line") if not row.get(key)]
        if type(row.get("pid")) is not int or row["pid"] <= 0:
            missing.append("pid")
        if type(row.get("parent_pid")) is not int or row["parent_pid"] <= 0:
            missing.append("parent_pid")
        return missing

    def same_known(before_row, after_row, encoded):
        core.need(after_row.get("pid") == before_row.get("pid"),
                  "RECOVERY_EXACT_PID_IDENTITY_CHANGED:" + encoded)
        for key in ("created_utc", "parent_pid", "executable", "command_line", "name"):
            before, after = before_row.get(key), after_row.get(key)
            if not before or not after:
                continue
            if key == "created_utc":
                before, after = _native_utc_identity(core.need, before), _native_utc_identity(core.need, after)
            elif key == "executable":
                before, after = _native_absolute_identity_path(core.need, before), _native_absolute_identity_path(core.need, after)
            elif key == "name":
                before, after = str(before).casefold(), str(after).casefold()
            core.need(before == after, "RECOVERY_EXACT_PID_IDENTITY_CHANGED:" + encoded)

    seen_rows, known_rows = [], {}

    def classify(rows, items, phase):
        """Both census lists use the same exact-PID history and identity rules."""
        seen_rows.extend(rows)
        queries = {}
        for item in items:
            core.need(type(item) is dict and set(item) == {"pid", "CIM_completed", "processes", "error", "observations", "wait_budget_ms"}
                      and type(item["pid"]) is int and item["pid"] > 0 and item["pid"] not in queries
                      and type(item["CIM_completed"]) is bool and type(item["processes"]) is list
                      and all(type(row) is dict for row in item["processes"])
                      and type(item["observations"]) is list and bool(item["observations"])
                      and item["wait_budget_ms"] == 2000,
                      "RECOVERY_EXACT_PID_QUERY_RESULT_UNKNOWN")
            _partial_declared_identity_absence(core, item["processes"], original_processes)
            queries[item["pid"]] = item

        effective, queried = [], set()
        for row in rows:
            executable = row.get("executable")
            family = (str(row.get("name", "")).casefold() in {"python.exe", "pythonw.exe", "node.exe"}
                      or (type(executable) is str and executable.replace("\\", "/").rsplit("/", 1)[-1].casefold()
                          in {"python.exe", "pythonw.exe", "node.exe"}))
            missing = gaps(row) if family else []
            pid = row.get("pid")
            item = queries.get(pid) if type(pid) is int else None
            diagnostic = {"schema_version": "mas-native-incomplete-family-row-diagnostic/1.0",
                "diagnostic_only": True, "phase": phase, "pid": pid, "missing_fields": missing,
                "initial_row": row, "exact_pid_query": item}
            encoded = core.canonical(diagnostic).decode("utf-8")
            _partial_declared_identity_absence(core, [row], original_processes)
            if pid in known_rows:
                same_known(known_rows[pid], row, encoded)
            if missing:
                # Preserve the original row and every exact-PID observation before
                # interpreting disappearance, completion or the bounded deadline.
                print(encoded, file=sys.stderr, flush=True)
                core.need(item is not None and item["CIM_completed"] is True and item["error"] is None
                          and len(item["processes"]) <= 1,
                          "RECOVERY_UNCLASSIFIED_PYTHON_NODE_PRESENT:" + encoded)
                queried.add(pid)
                known, elapsed = dict(known_rows.get(pid, {})), -1
                known.update({key: val for key, val in row.items() if val})
                for index, sample in enumerate(item["observations"]):
                    core.need(type(sample) is dict and set(sample) == {"elapsed_ms", "CIM_completed", "processes", "error"}
                              and type(sample["elapsed_ms"]) is int and sample["elapsed_ms"] >= elapsed
                              and sample["CIM_completed"] is True and sample["error"] is None
                              and type(sample["processes"]) is list and len(sample["processes"]) <= 1
                              and all(type(found) is dict for found in sample["processes"]),
                              "RECOVERY_UNCLASSIFIED_PYTHON_NODE_PRESENT:" + encoded)
                    elapsed = sample["elapsed_ms"]
                    core.need(index == 0 or (bool(row.get("created_utc"))
                              and item["observations"][index-1]["elapsed_ms"] < item["wait_budget_ms"]),
                              "RECOVERY_EXACT_PID_WAIT_BOUNDARY_CHANGED:" + encoded)
                    seen_rows.extend(sample["processes"])
                    _partial_declared_identity_absence(core, sample["processes"], original_processes)
                    if not sample["processes"]:
                        core.need(index == len(item["observations"])-1,
                                  "RECOVERY_EXACT_PID_IDENTITY_CHANGED:" + encoded)
                        continue
                    current = sample["processes"][0]
                    same_known(known, current, encoded)
                    known.update({key: val for key, val in current.items() if val})
                core.need(all(item[key] == item["observations"][-1][key]
                              for key in ("CIM_completed", "processes", "error")),
                              "RECOVERY_EXACT_PID_QUERY_RESULT_UNKNOWN")
                known_rows[pid] = known
                if not item["processes"]:
                    continue
                current = item["processes"][0]
                core.need(not gaps(current), "RECOVERY_UNCLASSIFIED_PYTHON_NODE_PRESENT:" + encoded)
                row = current
            effective.append(row)
        core.need(set(queries) == queried, "RECOVERY_UNEXPECTED_EXACT_PID_QUERY_RESULT")
        return effective

    effective = classify(processes, observed["identity_requeries"], "initial_census")
    if observed["final_processes"] is not None:
        effective = classify(observed["final_processes"], observed["final_identity_requeries"], "post_wait_census")
    permitted = _partial_actor_pids(core, effective, pids, original_processes=original_processes, runtime=runtime)
    # An already-seen product process is never erased by a later absence query.
    historical = [row for row in seen_rows
                  if core.classify_runtime_process(row, runtime)["related_to_runtime"] is True]
    # Repeated observations are validated above; classify each exact observation
    # separately rather than merging different births under one PID.
    allowed = [row for row in effective if row.get("pid") in permitted]
    for row in [*historical, *effective]:
        diagnostic = core.inspect_process_conflicts([row], runtime, seam="recovery", allowed_identities=allowed)
        core.need(diagnostic["safe_to_proceed"],
                  "RECOVERY_PRODUCT_NAMESPACE_PROCESS_PRESENT:" + core.canonical(diagnostic).decode("utf-8"))
    core.need(_partial_lifetime_snapshot(core, runtime, lifetime) == held,
              "RECOVERY_ORIGINAL_LIFETIME_LOCK_IDENTITY_CHANGED")
    if _serve_control is None:
        core.need(observed["listeners"] == [], "RECOVERY_ORIGINAL_PROCESS_PORT_OR_RESIDUAL_OWNER_PRESENT")
    else:
        core.need(_serve_control.snapshot(core, runtime, original_processes) == control
                  and observed["listeners"] == [control],
                  "RECOVERY_ONLY_THIS_LOCKED_CURRENT_SERVE_LOOPBACK_CONTROL_ALLOWED")
    return {"schema_version": "mas-original-owner-fresh-native-restart-observation/1.0",
        "declared_original_processes": original_processes, "current_actor_identities": allowed,
        "listeners": observed["listeners"], "same_original_lifetime_held": True,
        "current_namespace_safe": True, "normal_close_inferred": False}


def _requery_incomplete_native_rows(core, runtime, processes, *, strict_original_pids=()):
    """Resolve a disappearing CIM row by its exact PID, never by process family."""
    effective, queries, seen = [], [], set()
    for row in processes:
        pid = row.get("pid") if type(row) is dict else None
        core.need(type(pid) is int and pid >= 0 and pid not in seen,
                  "RECOVERY_FRESH_NATIVE_CLASSIFICATION_UNKNOWN")
        seen.add(pid)
        classified = core.classify_runtime_process(row, runtime)
        if pid in strict_original_pids or classified["reason"] != "NATIVE_PROCESS_IDENTITY_INCOMPLETE":
            effective.append(row)
            continue
        core.need(pid > 0, "RECOVERY_EXACT_PID_QUERY_RESULT_UNKNOWN")
        script = r"""
$ErrorActionPreference='Stop'
[Console]::OutputEncoding=[Text.UTF8Encoding]::new($false)
if ($PSVersionTable.PSEdition -ne 'Core' -or $PSVersionTable.PSVersion.Major -ne 7 -or $PSVersionTable.PSVersion.PreReleaseLabel) { throw 'STABLE_POWERSHELL_7_REQUIRED' }
$masProcesses=@(Get-CimInstance Win32_Process -Filter 'ProcessId=EXACT_PID' -ErrorAction Stop | ForEach-Object {
    [ordered]@{pid=[int]$_.ProcessId;name=$_.Name;executable=$_.ExecutablePath;command_line=$_.CommandLine;
      created_utc=$(if($null -ne $_.CreationDate){$_.CreationDate.ToUniversalTime().ToString('o')}else{$null});parent_pid=[int]$_.ParentProcessId}
})
[ordered]@{processes=$masProcesses}|ConvertTo-Json -Depth 5 -Compress
""".replace("EXACT_PID", str(pid))
        result = subprocess.run([core.pwsh_executable(), "-NoLogo", "-NoProfile", "-NonInteractive", "-Command", script],
            capture_output=True, timeout=20, creationflags=core.hidden_flags())
        core.need(result.returncode == 0, "RECOVERY_EXACT_PID_QUERY_UNKNOWN:" + str(pid))
        observed = core.document(result.stdout.decode("utf-8-sig"))
        core.need(type(observed) is dict and set(observed) == {"processes"}
                  and type(observed["processes"]) is list and len(observed["processes"]) <= 1,
                  "RECOVERY_EXACT_PID_QUERY_RESULT_UNKNOWN:" + str(pid))
        query = {"pid": pid, "CIM_completed": True, "initial_row": dict(row),
                 "processes": observed["processes"], "birth_changed": None}
        queries.append(query)
        if observed["processes"]:
            current = observed["processes"][0]
            core.need(type(current) is dict and current.get("pid") == pid,
                      "RECOVERY_EXACT_PID_IDENTITY_CHANGED:" + str(pid))
            _native_complete_identity(core.need, current)
            if row.get("created_utc"):
                query["birth_changed"] = (_native_utc_identity(core.need, row["created_utc"]) !=
                                          _native_utc_identity(core.need, current["created_utc"]))
            if query["birth_changed"] is not True:
                for key in ("parent_pid", "executable", "command_line", "name"):
                    before, after = row.get(key), current.get(key)
                    if before and after:
                        if key == "executable":
                            before, after = (_native_absolute_identity_path(core.need, before),
                                             _native_absolute_identity_path(core.need, after))
                        elif key == "name":
                            before, after = str(before).casefold(), str(after).casefold()
                        core.need(before == after, "RECOVERY_EXACT_PID_IDENTITY_CHANGED:" + str(pid))
            # A replacement birth is classified independently; no fields from
            # the previous process are filled into its native observation.
            effective.append(current)
        print(core.canonical({"native_identity_requery": query}).decode("utf-8"), file=sys.stderr, flush=True)
    return effective, queries


def fresh_recovery_absence(core, runtime, original_processes, *, _serve_control=None,
                           native_identity_policy=None, _lifetime=None, failed_owner_start=False):
    """Fresh census plus exact incomplete-PID queries; no SDK/DB query."""
    if native_identity_policy == RETIRED_FAILURE_STAGE:
        return _fresh_partial_absence(core, runtime, original_processes, _serve_control=_serve_control,
                                      _lifetime=_lifetime, _retired_unknown=True)
    if native_identity_policy == PARTIAL_NATIVE_IDENTITY_POLICY:
        return _fresh_partial_absence(core, runtime, original_processes,
                                      _serve_control=_serve_control, _lifetime=_lifetime)
    known_pid_normal_close = native_identity_policy == "known-pid-absence-and-verified-normal-close/1.0"
    original_identity_normal_close = native_identity_policy == "original-identity-absence-and-verified-normal-close/1.0"
    core.need(native_identity_policy is None or known_pid_normal_close or original_identity_normal_close, "RECOVERY_NATIVE_IDENTITY_POLICY_UNKNOWN")
    if known_pid_normal_close or original_identity_normal_close:
        core.need(_lifetime is not None and _serve_control is None,
                  "KNOWN_PID_NORMAL_CLOSE_REQUIRES_SAME_ORIGINAL_LIFETIME_LOCK")
    core.need(type(failed_owner_start) is bool and (not failed_owner_start or known_pid_normal_close
        and _lifetime is not None and _serve_control is None), "EXPLICIT_FAILED_OWNER_START_LOCKED_ABSENCE_REQUIRED")
    created_roles = {"supervisor", "supervisor_launcher", "owner_launcher", "owner_native"} if failed_owner_start else ROLES
    core.need(os.name == "nt", "RECOVERY_WINDOWS_NATIVE_ABSENCE_REQUIRED")
    core.need(type(original_processes) is list and len(original_processes) == len(created_roles)
              and {row["role"] for row in original_processes} == created_roles
              and all(type(row["identity"]["pid"]) is int and row["identity"]["pid"] > 0
                      for row in original_processes), "RECOVERY_SEVEN_ORIGINAL_IDENTITIES_REQUIRED")
    pids = [row["identity"]["pid"] for row in original_processes]
    core.need(len(set(pids)) == len(created_roles), "RECOVERY_SEVEN_ORIGINAL_IDENTITIES_REQUIRED")
    held_lifetime = _partial_lifetime_snapshot(core, runtime, _lifetime) if _lifetime is not None else None
    current_control = None
    if _serve_control is not None:
        core.need(type(_serve_control) is _CurrentServeControl, "RECOVERY_CURRENT_SERVE_CONTROL_TYPE_REQUIRED")
        current_control = _serve_control.snapshot(core, runtime, original_processes)
    script = r"""
$ErrorActionPreference='Stop'
[Console]::OutputEncoding=[Text.UTF8Encoding]::new($false)
if ($PSVersionTable.PSEdition -ne 'Core' -or $PSVersionTable.PSVersion.Major -ne 7 -or $PSVersionTable.PSVersion.PreReleaseLabel) { throw 'STABLE_POWERSHELL_7_REQUIRED' }
$masOldPids=@(PID_VECTOR)
$masPorts=@(PORT_VECTOR)
$masProcesses=@(Get-CimInstance Win32_Process -ErrorAction Stop | ForEach-Object { [ordered]@{pid=[int]$_.ProcessId;name=$_.Name;executable=$_.ExecutablePath;command_line=$_.CommandLine;created_utc=$(if($null -ne $_.CreationDate){$_.CreationDate.ToUniversalTime().ToString('o')}else{$null});parent_pid=[int]$_.ParentProcessId} })
$masListeners=@(Get-NetTCPConnection -State Listen -ErrorAction Stop | Where-Object {$_.LocalPort -in $masPorts} | ForEach-Object { [ordered]@{address=$_.LocalAddress;port=[int]$_.LocalPort;pid=[int]$_.OwningProcess} })
[ordered]@{processes=$masProcesses;listeners=$masListeners}|ConvertTo-Json -Depth 5 -Compress
""".replace("PID_VECTOR", ",".join(map(str, pids))).replace("PORT_VECTOR", ",".join(map(str, current_application_ports())))
    result = subprocess.run([core.pwsh_executable(), "-NoLogo", "-NoProfile", "-NonInteractive", "-Command", script],
            capture_output=True, timeout=20, creationflags=core.hidden_flags())
    core.need(result.returncode == 0, "RECOVERY_FRESH_NATIVE_ABSENCE_UNKNOWN")
    observed = core.document(result.stdout.decode("utf-8-sig"))
    core.need(type(observed) is dict and set(observed) == {"processes", "listeners"}
              and type(observed["processes"]) is list and type(observed["listeners"]) is list,
              "RECOVERY_FRESH_NATIVE_CLASSIFICATION_UNKNOWN")
    observed["processes"], identity_requeries = _requery_incomplete_native_rows(core, runtime,
        observed["processes"], strict_original_pids=pids if known_pid_normal_close else ())
    identity_absence = None
    if original_identity_normal_close:
        inspect = getattr(core, "inspect_original_process_absence", None)
        core.need(callable(inspect), "SHARED_ORIGINAL_PROCESS_IDENTITY_ABSENCE_VERIFIER_REQUIRED")
        identity_absence = inspect(observed["processes"], original_processes, seam="recovery")
        core.need(identity_absence["safe_to_proceed"], "ORIGINAL_PROCESS_IDENTITY_ABSENCE_REFUSED:" + core.canonical(identity_absence).decode("utf-8"))
    expected = {row["identity"]["pid"]: row["identity"] for row in original_processes}
    seen = set()
    for process in ([] if original_identity_normal_close else observed["processes"]):
        if type(process) is dict and process.get("pid") not in expected:
            continue
        core.need(type(process) is dict and type(process.get("pid")) is int
                  and process["pid"] in expected and process["pid"] not in seen,
                  "RECOVERY_ORIGINAL_PROCESS_PORT_OR_RESIDUAL_OWNER_PRESENT")
        seen.add(process["pid"])
        core.need(not known_pid_normal_close,
                  "KNOWN_ORIGINAL_PID_PRESENT_NO_BIRTH_REUSE_EXEMPTION:" + core.canonical(process).decode("utf-8"))
        _native_unrelated_pid_reuse(core.need, runtime, expected[process["pid"]], process,
                                   classify=core.classify_runtime_process)
    actors = _partial_actor_pids(core, observed["processes"], set() if original_identity_normal_close else set(pids), runtime=runtime)
    allowed = [row for row in observed["processes"] if row.get("pid") in actors]
    diagnostic = core.inspect_process_conflicts(observed["processes"], runtime, seam="recovery", allowed_identities=allowed)
    core.need(diagnostic["safe_to_proceed"],
              "RECOVERY_ORIGINAL_PROCESS_PORT_OR_RESIDUAL_OWNER_PRESENT:" + core.canonical(diagnostic).decode("utf-8"))
    if held_lifetime is not None:
        core.need(_partial_lifetime_snapshot(core, runtime, _lifetime) == held_lifetime,
                  "RECOVERY_ORIGINAL_LIFETIME_LOCK_IDENTITY_CHANGED")
    if _serve_control is None:
        core.need(observed["listeners"] == [],
                  "RECOVERY_ORIGINAL_PROCESS_PORT_OR_RESIDUAL_OWNER_PRESENT")
    else:
        core.need(_serve_control.snapshot(core, runtime, original_processes) == current_control
                  and observed["listeners"] == [current_control],
                  "RECOVERY_ONLY_THIS_LOCKED_CURRENT_SERVE_LOOPBACK_CONTROL_ALLOWED")
    if original_identity_normal_close:
        return {"proof_variant": "original_identity_absence_with_verified_original_sdk_and_retained_popen_normal_close", "same_original_lifetime_lock_held": True,
                "original_identity_absence": identity_absence["observations"],
                "native_classification": diagnostic, "listeners": observed["listeners"],
                "native_identity_requeries": identity_requeries}
    if known_pid_normal_close:
        return {"proof_variant": "known_pid_absence_with_verified_original_sdk_and_retained_popen_normal_close", "same_original_lifetime_lock_held": True,
                "known_original_pids_absent": sorted(pids), "known_pid_reuse_exemptions": False,
                "native_classification": diagnostic, "listeners": observed["listeners"],
                "native_identity_requeries": identity_requeries}


def _fresh_absence(controller):
    return fresh_recovery_absence(controller.core, controller.runtime, controller.value["original_processes"],
                                  _serve_control=controller.serve_control,
                                  native_identity_policy=getattr(controller, "native_identity_policy", None))


@contextmanager
def original_recovery_lifetime(core, root):
    """Mechanical install scope, after caller's Root qualification/authorization.

    Yield the same real original object whose acquire succeeded, not a receipt or
    released probe. No Owner/Store construction and no change to its lock method.
    """
    constructor = core.LifetimeLock
    core.need(constructor.__module__ == core.__name__, "RECOVERY_ORIGINAL_LIFETIME_LOCK_CLASS_REQUIRED")
    lifetime = constructor(root)
    core.need(lifetime.acquire(), "SUPERVISOR_ALREADY_ACTIVE_OR_LOCKED")
    try:
        core.need(lifetime.stream is not None and not lifetime.stream.closed,
                  "RECOVERY_ORIGINAL_LIFETIME_LOCK_NOT_HELD")
        stat = os.fstat(lifetime.stream.fileno())
        named = core.no_reparse(lifetime.path).stat()
        core.need((stat.st_dev, stat.st_ino, stat.st_nlink) ==
                  (named.st_dev, named.st_ino, named.st_nlink) and stat.st_nlink == 1,
                  "RECOVERY_ORIGINAL_LIFETIME_LOCK_IDENTITY_CHANGED")
        yield lifetime
    finally:
        lifetime.close()


class _RecoveryController:
    def __init__(self, original, supervisor, selection, value, *, normal_history=None, disposition_ref=None,
                 native_identity_policy=None):
        self.original, self.supervisor, self.selection, self.value = original, supervisor, selection, value
        self.core, self.lifecycle_module = sys.modules["standalone_core"], sys.modules["owner_lifecycle"]
        if normal_history is not None:
            module = sys.modules.get("normal_history_prefix_reader_r1")
            self.core.need(module is not None and type(normal_history) is module._NormalHistoryReader
                and normal_history.selection is selection and normal_history.supervisor is supervisor
                and normal_history.lifecycle is supervisor.lifecycle,
                "RECOVERY_SAME_ORIGINAL_NORMAL_HISTORY_REQUIRED")
        self.lifecycle, self.runtime = supervisor.lifecycle, Path(__file__).parent.parent
        self.old_load, self.old_serve = self.lifecycle._load, original.serve
        self.normal_caller = sys.modules["mas_with_normal_web"]
        self.old_captured_serve = self.normal_caller.serve
        self.old_lock_type = self.core.LifetimeLock
        self.old_admission_close = supervisor.admission.close
        self.owner = next(row for row in supervisor.services if row.name == "owner")
        self.lock_object = self.lock_stream = self.lock_identity = None
        self.thread_id = self.active_child = None
        self.closed = False
        self.serve_control = None
        self.normal_history = normal_history
        self.native_identity_policy = native_identity_policy
        self.disposition_ref = selection.member_ref if disposition_ref is None else disposition_ref
        self.claim_path = self.lifecycle.root / ("unexpected-termination-" + value["disposition_id"] + ".claim.json")

    def _current(self, *, fresh):
        if getattr(self, "normal_history", None) is not None:
            return self.normal_history._current(fresh=fresh)
        core = self.core
        core.need(not self.closed and self.thread_id == threading.get_ident()
                  and self.lock_object is not None and self.lock_stream is not None
                  and self.lock_object.stream is self.lock_stream and not self.lock_stream.closed,
                  "RECOVERY_ORIGINAL_LIFETIME_LOCK_NOT_HELD")
        stream = os.fstat(self.lock_stream.fileno())
        named = core.no_reparse(self.lock_object.path).stat()
        core.need((stream.st_dev, stream.st_ino, stream.st_nlink) == self.lock_identity
                  == (named.st_dev, named.st_ino, named.st_nlink) and stream.st_nlink == 1,
                  "RECOVERY_ORIGINAL_LIFETIME_LOCK_IDENTITY_CHANGED")
        self.selection.replay()
        core.need(self.selection.scope == self.selection.pool.scope, "RECOVERY_SOURCE_SCOPE_CHANGED")
        self.supervisor.admission.replay()
        core.need(_equal(core, self.value["current_binding"], core.document(self.selection.scope.current_binding))
                  and self.value["mode_id"] == self.selection.scope.mode_id
                  and _equal(core, self.value["owner_scope"], core.document(self.selection.scope.owner_scope))
                  and _equal(core, self.value["original_store"], self.lifecycle.config["original_store"]),
                  "RECOVERY_CURRENT_SCOPE_OR_STORE_CHANGED")
        # Original same-file/native identity check only; do not pre-read data/sidecars.
        self.original.check_store_physical(self.lifecycle.config, read_header=False)
        if fresh:
            _fresh_absence(self)

    def fresh_absence(self):
        history = getattr(self, "normal_history", None)
        return fresh_recovery_absence(self.core, self.runtime, self.value["original_processes"],
            _serve_control=history.serve_control if history is not None else self.serve_control,
            native_identity_policy=self.native_identity_policy)

    def _claim(self):
        history = getattr(self, 'normal_history', None)
        reference = None if history is None or is_retired_unobserved(self.value) else history.value.get('consumed_tail_claim_ref')
        if reference is not None:
            self.core.need(type(reference) is dict and set(reference) == {'path', 'bytes', 'sha256'}
                           and Path(reference['path']) == self.claim_path,
                           'RECOVERY_CONSUMED_CLAIM_PATH_CHANGED')
        if not self.claim_path.exists():
            self.core.need(reference is None, 'RECOVERY_CONSUMED_CLAIM_MISSING_NO_RETRY')
            return None
        pin, raw = self.lifecycle_module.file_pin(self.claim_path)
        self.core.need(reference is None or pin == reference, 'RECOVERY_CONSUMED_CLAIM_BYTES_CHANGED')
        value = self.core.document(raw)
        self.core.need(raw == self.core.canonical(value), "RECOVERY_CLAIM_CANONICAL_BYTES_CHANGED")
        return value

    def _claim_base(self):
        result = {"schema_version": CLAIM_SCHEMA, "fixture_only": False,
                "disposition_ref": getattr(self, "disposition_ref", self.selection.member_ref), "disposition_id": self.value["disposition_id"],
                "original_attempt": self.value["original_attempt"], "prior_observed": self.value["observed_total"],
                "source_identity": self.core.document(self.selection.scope.source_identity),
                "current_binding": self.value["current_binding"], "mode_id": self.value["mode_id"],
                "owner_scope": self.value["owner_scope"], "root_profile_sha256": self.lifecycle.config["_root_profile_sha256"]}
        if is_retired_unobserved(self.value):
            result.update(failure_stage=RETIRED_FAILURE_STAGE, constructor_history=self.constructor_history())
        return result

    def constructor_history(self, known_observed=None):
        return retired_constructor_history(self.value, self.core.need, known_observed)

    def _checked_retired_row(self, attempt, known_total):
        self.core.need(is_retired_unobserved(self.value) and _equal(self.core, attempt, self.value["original_attempt"])
            and type(known_total) is int and known_total == self.value["observed_total"],
            "RETIRED_UNKNOWN_ORIGINAL_ROW_OR_KNOWN_TOTAL_CHANGED")
        pin, data = self.lifecycle_module.file_pin(attempt["stdout_path"])
        self.core.need(_equal(self.core, pin, self.value["original_stdout_ref"]) and data == b"",
            "RETIRED_UNKNOWN_ORIGINAL_EMPTY_STDOUT_CHANGED")
        self.constructor_history()

    def _disposed_constructor(self, attempt, total):
        core, module, value = self.core, self.lifecycle_module, self.value
        core.need(_equal(core, attempt, value["original_attempt"]), "RECOVERY_ORIGINAL_ATTEMPT_CHANGED")
        pin, raw = module.file_pin(attempt["stdout_path"])
        core.need(_equal(core, pin, value["original_stdout_ref"]), "RECOVERY_ORIGINAL_STDOUT_CHANGED")
        rows = module.events(raw)
        calls = module.observed_constructor(rows, total)
        reports = [row for row in rows if "Store_constructor_calls_this_process" in row]
        core.need(calls == 1 and core.digest(core.canonical(reports[-1])) == attempt["counter_event_sha256"],
                  "RECOVERY_ORIGINAL_CONSTRUCTOR_EVENT_CHANGED")
        return calls

    def _checked_successors(self, state, target_index):
        core, module = self.core, self.lifecycle_module
        successors = state["attempts"][target_index + 1:]
        claim = self._claim()
        if successors:
            base = self._claim_base()
            history = getattr(self, 'normal_history', None)
            consumed = history is not None and not is_retired_unobserved(self.value) and 'consumed_tail_claim_ref' in history.value
            # Current Root DATA pins the original spent claim as history. Its
            # old build/disposition/profile identities never become this build.
            current_only = {'source_identity', 'disposition_ref', 'root_profile_sha256'} if consumed else set()
            core.need(type(claim) is dict and set(claim) == set(base) | {"command", "stdout_path"}
                      and all(_equal(core, claim[key], item) for key, item in base.items() if key not in current_only)
                      and _equal(core, claim["command"], list(_original_owner_command(self.original, self.value["observed_total"])))
                      and successors[0]["stdout_path"] == claim["stdout_path"]
                      and successors[0]["root_profile_sha256"] == claim["root_profile_sha256"]
                      and successors[0]["prior_observed"] == self.value["observed_total"],
                      "RECOVERY_SUCCESSOR_NOT_BOUND_TO_CREATE_ONLY_CLAIM")
            if consumed:
                source, disposition = claim['source_identity'], claim['disposition_ref']
                core.need(type(source) is dict and set(source) == {'commit', 'tree', 'members_sha256'}
                          and all(type(source[key]) is str and re.fullmatch(r'[a-f0-9]{40}', source[key])
                                  for key in ('commit', 'tree'))
                          and type(source['members_sha256']) is str and re.fullmatch(r'[a-f0-9]{64}', source['members_sha256'])
                          and type(disposition) is dict and set(disposition) == {'relative_path', 'bytes', 'sha256'}
                          and disposition['relative_path'] == self.disposition_ref['relative_path']
                          and type(disposition['bytes']) is int and disposition['bytes'] > 0
                          and type(disposition['sha256']) is str and re.fullmatch(r'[a-f0-9]{64}', disposition['sha256'])
                          and successors[0]['actual_constructor_calls'] == 1 and successors[0]['closed_verified'] is True
                          and sum(row.get('stdout_path') == claim['stdout_path'] for row in state['attempts']) == 1,
                          'RECOVERY_EXACT_CONSUMED_NORMAL_SUCCESSOR_REQUIRED')
            retired = getattr(history, "retired_unobserved_recovery", None)
            last_is_retired = retired is not None and _equal(core, state["attempts"][-1], retired.value["original_attempt"])
            if not last_is_retired and not (is_retired_unobserved(self.value) and history is not None):
                core.need(module.physical_snapshot(self.lifecycle.workspace, self.lifecycle.config["original_store"])
                          == state["attempts"][-1]["store_snapshot"], "ORIGINAL_STORE_CHANGED_AFTER_NORMAL_CLOSE")
            if is_retired_unobserved(self.value):
                first = successors[0]
                core.need(type(first["actual_constructor_calls"]) is int and first["actual_constructor_calls"] in (0, 1)
                          and first["closed_verified"] is True, "RETIRED_UNKNOWN_NEW_LIFETIME_ACTUAL_COUNT_REQUIRED")
        elif claim is not None:
            expected = self.active_child
            core.need(expected is not None and _equal(core, claim, expected[1]),
                      "RECOVERY_CLAIM_SPENT_NO_SUCCESSOR_NO_RETRY")

    def _load_disposed(self, state):
        core, module, value = self.core, self.lifecycle_module, self.value
        self._current(fresh=True)
        core.need(state.get("schema_version") == module.LIFECYCLE_SCHEMA and state.get("fixture_only") is False
                  and type(state.get("baseline_total")) is int and state["baseline_total"] == 9,
                  "ORIGINAL_OWNER_LIFECYCLE_SCHEMA_REQUIRED")
        anchor = core.document(self.lifecycle.started_path.read_bytes())
        core.need(bool(state["attempts"]) and anchor.get("schema_version") == module.LIFECYCLE_SCHEMA
                  and anchor.get("initial_prior") == 9
                  and anchor.get("first_attempt_id") == state["attempts"][0]["attempt_id"],
                  "OWNER_LIFECYCLE_FIRST_ATTEMPT_MISSING_NO_COUNTER_RESET")
        total, target_index = 9, None
        for index, attempt in enumerate(state["attempts"]):
            core.need(type(attempt["prior_observed"]) is int and attempt["prior_observed"] == total,
                      "OWNER_LIFECYCLE_HISTORY_RESET_OR_GAP")
            if attempt.get("attempt_id") == value["original_attempt"]["attempt_id"]:
                core.need(target_index is None,
                          "RECOVERY_ORIGINAL61_ATTEMPT_CHANGED")
                target_index = index
                if is_retired_unobserved(value):
                    self._checked_retired_row(attempt, total)
                    continue  # Unknown contributes no invented observation; exact total stays unknown.
                calls = self._disposed_constructor(attempt, total)
            else:
                # Original normal history algorithm, once; never call a second full _load.
                core.need(attempt.get("closed_verified") is True, "PRIOR_OWNER_CLOSE_UNCONFIRMED_NO_RESTART")
                pin, raw = module.file_pin(attempt["stdout_pin"]["path"])
                core.need(pin == attempt["stdout_pin"], "OWNED_OWNER_CLOSED_STDOUT_CHANGED")
                rows = module.events(raw)
                calls = module.observed_constructor(rows, total)
                core.need(calls == attempt["actual_constructor_calls"], "OWNED_OWNER_CONSTRUCTOR_RECORD_CHANGED")
                if calls:
                    module.normal_close(rows)
            total += calls
        core.need(target_index is not None and type(state["observed_total"]) is int
                  and state["observed_total"] == total, "OWNER_LIFECYCLE_MONOTONIC_TOTAL_MISMATCH")
        self._checked_successors(state, target_index)
        self._current(fresh=True)
        return state

    def load(self):
        if getattr(self, "normal_history", None) is not None:
            return self.normal_history.load()
        with self.lifecycle.lock:
            # Shape-only routing avoids rereading the complete normal prefix twice.
            # Selecting this exact61 disposition cannot revive a missing/older
            # ledger through the original baseline-nine initialization route.
            self.core.need(self.lifecycle.path.exists(), "RECOVERY_ORIGINAL61_ATTEMPT_MISSING_NO_COUNTER_RESET")
            state = self.core.document(self.lifecycle.path.read_bytes())
            rows = state.get("attempts") if type(state) is dict else None
            self.core.need(type(rows) is list and sum(type(row) is dict and row.get("attempt_id") ==
                           self.value["original_attempt"]["attempt_id"] for row in rows) == 1,
                           "RECOVERY_ORIGINAL61_ATTEMPT_MISSING_NO_COUNTER_RESET")
            return self._load_disposed(state)

    def before_spawn(self, child, command):
        with self.lifecycle.lock:
            self.core.need(self.active_child is None, "RECOVERY_CALLBACK_ALREADY_ACTIVE")
            state = self.load()
            if state["attempts"][-1]["attempt_id"] != self.value["original_attempt"]["attempt_id"]:
                self.core.need(not is_retired_unobserved(self.value), "RETIRED_UNKNOWN_CONTINUATION_CLAIM_SPENT_NO_RETRY")
                return self.owner.before_spawn(child, command)
            self._current(fresh=True)
            self.core.need(type(command) is tuple and command == _original_owner_command(self.original, self.value["observed_total"]),
                           "RECOVERY_EXACT_ORIGINAL_OWNER_COMMAND_REQUIRED")
            self.core.need(Path(child.stdout_path).parent == self.lifecycle.root
                           and re.fullmatch(r"owner\.[a-f0-9]{32}\.stdout\.jsonl", Path(child.stdout_path).name),
                           "RECOVERY_ORIGINAL_CHILD_STDOUT_PATH_REQUIRED")
            claim = {**self._claim_base(), "command": list(command), "stdout_path": str(child.stdout_path)}
            self.core.no_reparse(self.claim_path)
            with self.claim_path.open("xb") as stream:
                raw = self.core.canonical(claim)
                stream.write(raw)
                stream.flush()
                os.fsync(stream.fileno())
            # Only this original callback's reentrant _load can observe its new claim.
            self.active_child = (child, claim)
            try:
                return self.owner.before_spawn(child, command)
            finally:
                self.active_child = None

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
        self.core.need(self.lock_object is None, "RECOVERY_LIFETIME_STILL_ACTIVE")
        try:
            return self.old_admission_close()
        finally:
            try:
                self.selection.close()
            finally:
                self.closed = True
                if self.original.serve is self.serve_wrapper:
                    self.original.serve = self.old_serve
                if self.normal_caller.serve is self.serve_wrapper:
                    self.normal_caller.serve = self.old_captured_serve


def bind_unexpected_termination_recovery(original, supervisor, *, selection, held):
    from normal_entry_pool_bridge_r1 import (_SelectedUnexpectedTermination, _verify_loaded_source,
                                           _verify_current_entry_rebindings)
    core, lifecycle_module = sys.modules["standalone_core"], sys.modules["owner_lifecycle"]
    normal_caller = sys.modules.get("mas_with_normal_web")
    core.need(type(selection) is _SelectedUnexpectedTermination and held is selection
              and type(supervisor.lifecycle) is lifecycle_module.OwnerLifecycle
              and original.serve is core.serve and normal_caller is not None
              and normal_caller.serve is core.serve, "RECOVERY_GENUINE_ORIGINAL_FACTORY_REQUIRED")
    runtime = Path(__file__).parent.parent
    view = selection.pool.selected_runtime_build()
    rebindings = _verify_current_entry_rebindings(selection)
    for name, relative in ORIGINAL_MODULES.items():
        module = sys.modules[name]
        expected = runtime / relative
        core.need(Path(module.__file__).resolve() == expected.resolve(), "RECOVERY_ORIGINAL_MODULE_ORIGIN_CHANGED")
        ref = view.runtime_ref(relative)
        raw = selection.read_ref(ref)
        _verify_loaded_source(module, raw, str(expected), verified_rebindings=rebindings.get(name))
    value = core.document(selection.read_ref(selection.member_ref))
    scope = core.document(selection.read_ref(value["scope_ref"]))
    native = core.document(selection.read_ref(value["native_evidence_ref"]))
    validate_disposition(value, core=core, source_scope=selection.scope,
                         config=supervisor.config, scope=scope, native=native)
    controller = _RecoveryController(original, supervisor, selection, value,
                                    native_identity_policy=RETIRED_FAILURE_STAGE if is_retired_unobserved(value) else scope.get("native_identity_policy"))
    controller.serve_wrapper, controller.close_wrapper = controller.serve, controller.close
    original.serve = controller.serve_wrapper
    normal_caller.serve = controller.serve_wrapper  # Actual public _serve uses this from-import alias.
    supervisor.lifecycle._load = controller.load
    supervisor.services = tuple(replace(row, before_spawn=controller.before_spawn) if row.name == "owner" else row
                                for row in supervisor.services)
    supervisor.admission.close = controller.close_wrapper
    supervisor.unexpected_termination_recovery = controller
    return supervisor
