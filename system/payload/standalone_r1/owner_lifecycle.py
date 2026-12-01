"""Monotonic constructor evidence and original-owner normal-close handoff.

This file never imports/constructs a Store or opens a SQLite connection. A
Root-authenticated deployment and PersistenceAdmission are verified separately.
"""
from __future__ import annotations

import hashlib
import os
from pathlib import Path
import re
import threading
import uuid

from standalone_core import backed_write, canonical, digest, document, need, no_reparse, Refused


LIFECYCLE_SCHEMA = "mas-standalone-original-owner-lifecycle/1.0"
HANDOFF_SCHEMA = "mas-standalone-original-owner-normal-close-handoff/1.0"


def file_pin(path, *, prefix_bytes=None):
    path = no_reparse(path)
    with path.open("rb") as stream:
        before = os.fstat(stream.fileno())
        need(before.st_nlink == 1, "OWNER_LIFECYCLE_SINGLE_LINK_REQUIRED")
        if prefix_bytes is None:
            raw = stream.read()
        else:
            hasher, total, prefix = hashlib.sha256(), 0, bytearray()
            while chunk := stream.read(1024 * 1024):
                hasher.update(chunk)
                total += len(chunk)
                if len(prefix) < prefix_bytes:
                    prefix.extend(chunk[:prefix_bytes - len(prefix)])
            raw, streamed_digest = bytes(prefix), hasher.hexdigest()
        after = os.fstat(stream.fileno())
    signature = lambda s: (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_nlink)
    need(signature(before) == signature(after) == signature(path.stat()), "OWNER_LIFECYCLE_FILE_CHANGED")
    return {"path": str(path), "bytes": len(raw) if prefix_bytes is None else total,
            "sha256": digest(raw) if prefix_bytes is None else streamed_digest}, raw


def events(raw):
    rows = []
    for line in raw.splitlines():
        if line.lstrip().startswith(b"{"):
            rows.append(document(line))
    return rows


def normal_close(rows):
    close = next((r for r in reversed(rows) if r.get("operation") == "existing_original_owner_close"), None)
    need(close is not None and close.get("owner_close_returned") is True
         and close.get("owner_close_unknown") is False and close.get("input_descriptors_closed") is True
         and close.get("close_error") is None and close.get("effects", {}).get("original_owner_active") is False,
         "ORIGINAL_OWNER_NORMAL_CLOSE_EVIDENCE_REQUIRED")
    return close


def observed_constructor(rows, expected_prior):
    reports = [r for r in rows if "Store_constructor_calls_this_process" in r]
    need(bool(reports), "OWNER_CONSTRUCTOR_COUNT_UNOBSERVED_NO_GUESS_OR_RETRY")
    calls = reports[-1]["Store_constructor_calls_this_process"]
    need(type(calls) is int and calls in (0, 1), "EXACT_ZERO_OR_ONE_OWNER_CONSTRUCTOR_REQUIRED")
    ready = next((r for r in rows if r.get("operation") == "registered_current_use_original_owner_started"), None)
    if ready is not None:
        need(calls == 1 and ready.get("Store_constructor_calls_this_process") == 1
             and ready.get("prior_observed_Store_constructors") == expected_prior
             and ready.get("observed_Store_constructors_including_this_process") == expected_prior + calls,
             "OWNER_CONSTRUCTOR_MONOTONIC_TOTAL_MISMATCH")
    return calls


def _failed_before_handoff(rows):
    return (any(row.get('operation') == 'registered_current_use_owner_unavailable' for row in rows)
            and not any(row.get('operation') in ('existing_original_owner_start',
                                                'original_owner_business_handoff') for row in rows)
            and any(row.get('operation') == 'existing_original_owner_close'
                    and row.get('owner_close_returned') is True for row in rows))


def closed_attempt_evidence(attempt, *, installation_id, rows=None, certify_failed_start=False):
    """Original lifecycle evidence, not a fresh verification of archived log bytes."""
    binding = {key: value for key, value in attempt.items() if key != 'close_evidence'}
    proof = attempt.get('close_evidence')
    if proof is not None:
        need(type(proof) is dict, 'OWNER_COMPACT_CLOSE_EVIDENCE_CHANGED')
        value = {key: item for key, item in proof.items() if key != 'evidence_sha256'}
        version = proof.get('schema_version')
        failure = proof.get('failed_before_handoff')
        need((version == 'mas-owner-close-evidence/1.0' and 'failed_before_handoff' not in proof
              or version == 'mas-owner-close-evidence/1.1' and type(failure) is bool)
             and proof.get('installation_id') == installation_id
             and proof.get('attempt_sha256') == digest(canonical(binding))
             and proof.get('evidence_sha256') == digest(canonical(value))
             and type(proof.get('events')) is list and all(type(row) is dict for row in proof['events'])
             and (failure is not True or _failed_before_handoff(proof['events'])),
             'OWNER_COMPACT_CLOSE_EVIDENCE_CHANGED')
        need(observed_constructor(proof['events'], attempt['prior_observed']) == attempt['actual_constructor_calls'],
             'OWNED_OWNER_CONSTRUCTOR_RECORD_CHANGED')
        if attempt['actual_constructor_calls']:
            normal_close(proof['events'])
        if not certify_failed_start or version == 'mas-owner-close-evidence/1.1':
            return proof
    if rows is None:
        need(attempt.get('stdout_diagnostics_only') is not True, 'OWNER_COMPACT_CLOSE_EVIDENCE_REQUIRED')
        reference = attempt.get('stdout_pin')
        need(type(reference) is dict and reference.get('path') == attempt.get('stdout_path'),
             'OWNED_OWNER_CLOSED_STDOUT_EVIDENCE_REQUIRED')
        try:
            pin, raw = file_pin(reference['path'])
        except FileNotFoundError as error:
            raise Refused('OWNED_OWNER_CLOSED_STDOUT_EVIDENCE_REQUIRED') from error
        need(pin == reference, 'OWNED_OWNER_CLOSED_STDOUT_CHANGED')
        rows = events(raw)
    need(observed_constructor(rows, attempt['prior_observed']) == attempt['actual_constructor_calls'],
         'OWNED_OWNER_CONSTRUCTOR_RECORD_CHANGED')
    if attempt['actual_constructor_calls']:
        normal_close(rows)
    failure = _failed_before_handoff(rows)
    selected = {max(index for index, row in enumerate(rows) if 'Store_constructor_calls_this_process' in row)}
    operations = [('registered_current_use_original_owner_started', False), ('existing_original_owner_close', True)]
    if failure:
        operations.append(('registered_current_use_owner_unavailable', True))
        selected.add(max(index for index, row in enumerate(rows)
                         if row.get('operation') == 'existing_original_owner_close'
                         and row.get('owner_close_returned') is True))
    for operation, last in operations:
        matches = [index for index, row in enumerate(rows) if row.get('operation') == operation]
        if matches:
            selected.add(matches[-1] if last else matches[0])
    value = {'schema_version': 'mas-owner-close-evidence/1.1', 'installation_id': installation_id,
             'attempt_sha256': digest(canonical(binding)), 'events': [rows[index] for index in sorted(selected)],
             'failed_before_handoff': failure}
    proof = {**value, 'evidence_sha256': digest(canonical(value))}
    attempt['close_evidence'] = proof
    return proof


def physical_snapshot(workspace, store):
    path = no_reparse(Path(workspace) / store["relative_path"])
    stat = path.stat()
    need((stat.st_dev, stat.st_ino, stat.st_nlink) == (store["device"], store["inode"], 1),
         "ORIGINAL_STORE_PHYSICAL_IDENTITY_MISMATCH")
    pinned, raw = file_pin(path, prefix_bytes=16)
    need(raw.startswith(b"SQLite format 3\0"), "ORIGINAL_SQLITE_HEADER_REQUIRED")
    sidecars = {}
    for suffix in ("-journal", "-wal", "-shm"):
        member = no_reparse(path.with_name(path.name + suffix))
        if not member.exists():
            sidecars[suffix] = {"present": False}
            continue
        pin, content = file_pin(member, prefix_bytes=8)
        # A hot journal/WAL is not a normal-close persistence handoff.
        need(not content or suffix == "-journal" and content[:8] == b"\0" * 8,
             "NORMAL_CLOSE_STORE_SIDECAR_NOT_QUIESCENT:" + suffix)
        sidecars[suffix] = {"present": True, **pin}
    return {"store": pinned, "device": stat.st_dev, "inode": stat.st_ino,
            "sidecars": sidecars, "SQLite_connected": False, "Store_constructed": False}


def verify_closed_store_open_identity(workspace, store, expected):
    """Check native custody and SQLite entry state before the original writer opens."""
    from explicit_source_pool_r1 import _open_read_locked_source

    path = no_reparse(Path(workspace) / store['relative_path'])
    with _open_read_locked_source(path) as stream:
        stat = os.fstat(stream.fileno())
        named = path.stat()
        need((stat.st_dev, stat.st_ino, stat.st_nlink, stat.st_size)
             == (named.st_dev, named.st_ino, named.st_nlink, named.st_size)
             == (store['device'], store['inode'], 1, expected['store']['bytes'])
             and (stat.st_dev, stat.st_ino) == (expected['device'], expected['inode'])
             and Path(expected['store']['path']) == path
             and stream.read(16) == b'SQLite format 3\0', 'ORIGINAL_STORE_CHANGED_AFTER_NORMAL_CLOSE')
        for suffix in ('-journal', '-wal', '-shm'):
            sidecar = no_reparse(path.with_name(path.name + suffix))
            if not sidecar.exists():
                continue
            with _open_read_locked_source(sidecar) as journal:
                native = os.fstat(journal.fileno())
                head = journal.read(8)
                need(native.st_nlink == 1 and (not head or suffix == '-journal' and head == b'\0' * 8),
                     'NORMAL_CLOSE_STORE_SIDECAR_NOT_QUIESCENT:' + suffix)


class OwnerLifecycle:
    def __init__(self, *, root, workspace, config, process_absent):
        self.root, self.workspace, self.config = Path(root), Path(workspace), config
        self.path = self.root / "owner-lifecycle.json"
        self.handoff_path = self.root / "owner-normal-close-handoff.json"
        self.started_path = self.root / "owner-lifecycle-started.json"
        self.process_absent = process_absent
        self.lock = threading.RLock()
        self.original_lifetime = None
        self.runtime_root = None

    def bind_original_lifetime(self, lifetime_lock, *, runtime_root):
        import standalone_core as core
        need(type(lifetime_lock) is core.LifetimeLock and lifetime_lock.path == self.root / "supervisor.lock"
             and lifetime_lock.stream is not None and not lifetime_lock.stream.closed,
             "INSTALLED_RECOVERY_SAME_HELD_ORIGINAL_LIFETIME_REQUIRED")
        self.original_lifetime, self.runtime_root = lifetime_lock, Path(runtime_root)

    def ensure_restart_safe(self, *, lifetime_lock, runtime_root, verify_store=True, before_spawn=False):
        """Retire only proven absent lifetimes; original SDK still owns recovery."""
        self.bind_original_lifetime(lifetime_lock, runtime_root=runtime_root)
        with self.lock:
            if before_spawn and self._portable():
                state = self._portable_state(persist_close_evidence=True, verify_store=False)
                operation = state.get('project_operation') or {}
                latest = state['attempts'][-1] if state['attempts'] else None
                if operation.get('status') == 'PENDING':
                    self._closed_store_snapshot(state)
                elif latest is None or latest.get('closed_verified') is True:
                    expected = self._closed_store_snapshot(state)
                    if expected is not None:
                        verify_closed_store_open_identity(self.workspace, self.config['original_store'], expected)
            else:
                state = (self._load(persist_close_evidence=True) if verify_store else
                         self._portable_state(persist_close_evidence=True, verify_store=False))
            pending = [attempt for attempt in state["attempts"] if not attempt.get("closed_verified")
                       and not attempt.get("original_processes_absence_verified")]
            if not pending:
                return state
            from normal_entry_pool_bridge_r1 import load_installed_recovery_helper
            import standalone_core as core
            recovery = load_installed_recovery_helper()
            processes = []
            for attempt in pending:
                known = attempt.get("original_processes", [])
                if not known and attempt.get("launcher_pid"):
                    known = [{"role": "owner_launcher", "identity": {"role": "owner_launcher", "pid": attempt["launcher_pid"],
                        "parent_pid": None, "executable": None, "command_line": None, "created_utc": None}}]
                processes.extend(known)
            need(len({row["identity"]["pid"] for row in processes}) == len(processes), "INSTALLED_RECOVERY_DECLARED_PROCESS_OVERLAP")
            proof = recovery.fresh_generic_restart_absence(core, self.runtime_root, processes, _lifetime=lifetime_lock)
            for attempt in pending:
                attempt["original_processes_absence_verified"] = True
                attempt["retirement_evidence"] = proof
                attempt["retirement_status"] = "original_processes_absent_original_Store_recovery_required"
                # closed_verified/unknown constructor counts and business work
                # stay unchanged. Absence is never normal SDK close or outcome.
            backed_write(self.path, canonical(state))
            return state

    def _portable(self):
        return self.config.get("schema_version") == "mas-standalone-fixed-deployment/1.2"

    def _project_receipt(self, command, reference):
        need(type(reference) is dict and set(reference) == {'path', 'bytes', 'sha256'}
             and Path(reference['path']).is_relative_to(self.workspace), 'PROJECT_OPERATION_EXACT_RECEIPT_REQUIRED')
        actual, raw = file_pin(reference['path'])
        need(all(actual[key] == reference[key] for key in ('bytes', 'sha256')),
             'PROJECT_OPERATION_RECEIPT_CHANGED')
        receipt = document(raw)
        project = receipt.get('local_project_scope', {})
        if command['action'] == 'select_existing_project':
            need(self.config.get('_sqlite_state') and project.get('project_id') == command['project_id'],
                 'PROJECT_OPERATION_SELECTED_PROJECT_CHANGED')
            expected_creation = command['project_creation_request_id']
        else:
            need(receipt.get('project_name') == command['project_name']
                 and project.get('scope', {}).get('catalogue_ref') == command['catalogue_ref'],
                 'PROJECT_OPERATION_RECEIPT_BINDING_CHANGED')
            expected_creation = command['request_id']
        need(receipt.get('schema_version') == 'mas-project-creation-receipt/1.0'
             and receipt.get('request_id') == expected_creation
             and receipt.get('installation_id') == self.config['_installation_id']
             and Path(reference['path']) == self.workspace / 'projects' / project.get('project_id', '') / 'creation.json',
             'PROJECT_OPERATION_RECEIPT_BINDING_CHANGED')
        store = project.get('store', {})
        expected = self.config['original_store']
        continuity = self.config.get('_store_continuity')
        from standalone_r1.store_continuity import historical_project_stores
        if continuity and historical_project_stores(continuity, store):
            need(continuity['projects'].get(project['project_id']) == reference,
                 'PROJECT_OPERATION_HISTORICAL_RECEIPT_NOT_SELECTED')
            store = continuity['after']
        need(Path(store.get('database_path', '')) == self.workspace / expected['relative_path']
             and (store.get('device'), store.get('inode')) == (expected['device'], expected['inode']),
             'PROJECT_OPERATION_STORE_IDENTITY_CHANGED')
        return receipt

    def begin_project_operation(self, command):
        """Declare the original writer before it changes the quiescent Store."""
        actions = ('create_new_project', 'select_existing_project') if self.config.get('_sqlite_state') else ('create_new_project',)
        need(type(command) is dict and command.get('action') in actions
             and command.get('schema_version') == 'mas-installation-lifecycle-command/1.0',
             'PROJECT_OPERATION_COMMAND_REQUIRED')
        need(self._portable() and self.original_lifetime is not None,
             'PROJECT_OPERATION_HELD_LIFETIME_REQUIRED')
        self.bind_original_lifetime(self.original_lifetime, runtime_root=self.runtime_root)
        with self.lock:
            state = self._load()
            need(not state['attempts'] or state['attempts'][-1].get('closed_verified') is True,
                 'PROJECT_OPERATION_REQUIRES_SETTLED_RUNTIME')
            previous = state.get('project_operation')
            if self.config.get('_sqlite_state') and previous is not None and previous['status'] == 'PENDING':
                need(previous['command'] == command, 'PROJECT_OPERATION_ORIGINAL_COMMAND_REQUIRED')
                return
            state['project_operation'] = {
                'command': dict(command), 'status': 'PENDING',
                'base_attempt_id': state['attempts'][-1]['attempt_id'] if state['attempts'] else None,
                'before_store_snapshot': physical_snapshot(self.workspace, self.config['original_store'])}
            backed_write(self.path, canonical(state))

    def complete_project_operation(self, command, receipt_ref):
        """Called only after the original writer returned and closed normally."""
        need(self.original_lifetime is not None, 'PROJECT_OPERATION_HELD_LIFETIME_REQUIRED')
        self.bind_original_lifetime(self.original_lifetime, runtime_root=self.runtime_root)
        with self.lock:
            state = document(self.path.read_bytes())
            operation = state.get('project_operation', {})
            need(operation.get('status') == 'PENDING' and operation.get('command') == command
                 and operation.get('base_attempt_id') ==
                     (state['attempts'][-1]['attempt_id'] if state['attempts'] else None),
                 'PROJECT_OPERATION_ORIGINAL_COMMAND_REQUIRED')
            self._project_receipt(command, receipt_ref)
            operation.update(status='COMPLETED', receipt_ref=dict(receipt_ref),
                store_snapshot=physical_snapshot(self.workspace, self.config['original_store']))
            # Runtime close proofs remain immutable; this is the later writer's handoff.
            backed_write(self.path, canonical(state))

    def _closed_store_snapshot(self, state):
        attempt = state['attempts'][-1] if state['attempts'] else None
        expected = attempt['store_snapshot'] if attempt else None
        operation = state.get('project_operation')
        if operation is not None and operation.get('base_attempt_id') == (attempt['attempt_id'] if attempt else None):
            if operation.get('status') == 'PENDING' and physical_snapshot(self.workspace, self.config['original_store']) == operation.get('before_store_snapshot'):
                # No Store change occurred; retain the original command without locking clean data.
                return operation['before_store_snapshot']
            need(operation.get('status') == 'COMPLETED', 'PROJECT_OPERATION_CLOSE_PENDING')
            self._project_receipt(operation['command'], operation['receipt_ref'])
            expected = operation['store_snapshot']
            continuity = self.config.get('_store_continuity')
            if continuity and (expected['device'], expected['inode']) == (
                    continuity['after']['device'], continuity['after']['inode']):
                return expected
        from standalone_r1.store_continuity import closed_snapshot
        return closed_snapshot(self.config.get('_store_continuity'), attempt, expected)

    def _verify_completed_project_recovery(self, state, command, receipt_ref):
        need(self.original_lifetime is not None, 'PROJECT_OPERATION_HELD_LIFETIME_REQUIRED')
        self.bind_original_lifetime(self.original_lifetime, runtime_root=self.runtime_root)
        from standalone_r1.installation_initializer import read_pending_lifecycle, read_project_selection
        sqlite_state = self.config.get('_sqlite_state', False)
        continuity = self.config.get('_store_continuity')
        pending = read_pending_lifecycle(self.workspace, continuity=continuity, sqlite_state=sqlite_state)
        need(pending is not None and pending.get('status') == 'COMPLETED' and pending.get('command') == command
             and pending.get('terminal_receipt_ref') == receipt_ref,
             'PROJECT_OPERATION_COMPLETED_RECEIPT_REQUIRED')
        receipt = self._project_receipt(command, receipt_ref)
        selector, _, _, _ = read_project_selection(self.workspace, continuity=continuity, sqlite_state=sqlite_state)
        need(selector.get('installation_id') == self.config['_installation_id']
             and selector.get('project_creation_receipt_ref') == receipt_ref,
             'PROJECT_OPERATION_SELECTED_RECEIPT_REQUIRED')
        attempt = state['attempts'][-1] if state['attempts'] else None
        need(attempt is None or attempt.get('closed_verified') is True,
             'PROJECT_OPERATION_REQUIRES_SETTLED_RUNTIME')
        operation = state.get('project_operation')
        if operation is not None and operation.get('base_attempt_id') == (attempt['attempt_id'] if attempt else None):
            need(operation.get('command') == command and operation.get('status') == 'PENDING',
                 'PROJECT_OPERATION_ORIGINAL_COMMAND_REQUIRED')
        else:
            # Migrate only the old release's observed post-close project writer.
            previous_project = (attempt or {}).get('project_binding', {}).get('project_id')
            need(not sqlite_state and command.get('action') == 'create_new_project'
                 and previous_project and previous_project != receipt['local_project_scope']['project_id'],
                 'PROJECT_OPERATION_LEGACY_TRANSITION_NOT_PROVEN')

    def prepare_completed_project_recovery(self, command, receipt_ref):
        """Authorize only readback of an already committed project, never replay."""
        with self.lock:
            state = self._portable_state(project_recovery=(command, receipt_ref))
            operation = state.get('project_operation')
            if operation is None or operation.get('command') != command:
                state['project_operation'] = {'command': dict(command), 'status': 'PENDING',
                    'base_attempt_id': state['attempts'][-1]['attempt_id'],
                    'before_store_snapshot': state['attempts'][-1]['store_snapshot'],
                    'legacy_committed_project_readback': True}
                backed_write(self.path, canonical(state))
            return state

    def initialize_runtime_genesis(self, *, installation_id, project_receipt_ref, lifecycle_profile_ref, source_check):
        """Explicit original initializer port; never called by normal recovery."""
        source_check()
        need(self._portable(), "RUNTIME_GENESIS_REQUIRES_INSTALLED_LIFECYCLE_1_2")
        need(self.root == self.workspace / "work/runtime" and self.workspace.is_absolute()
             and self.config.get("_installation_id") == installation_id
             and self.config["owner_cold_start_binding"]["lifecycle_profile_ref"] == lifecycle_profile_ref,
             "RUNTIME_GENESIS_CHECKED_INSTALLATION_ROOTS_REQUIRED")
        from installation_instance import _relative, _pin
        need(type(project_receipt_ref) is dict and set(project_receipt_ref) == {"path", "bytes", "sha256"}
             and Path(project_receipt_ref["path"]).is_absolute()
             and Path(project_receipt_ref["path"]).is_relative_to(self.workspace), "RUNTIME_GENESIS_EXACT_ORIGINAL_REFERENCE_REQUIRED")
        need(type(lifecycle_profile_ref) is dict and set(lifecycle_profile_ref) == {"relative_path", "bytes", "sha256"},
             "RUNTIME_GENESIS_EXACT_ORIGINAL_REFERENCE_REQUIRED")
        _relative(lifecycle_profile_ref["relative_path"])
        for reference in (project_receipt_ref, lifecycle_profile_ref):
            _pin({key: reference[key] for key in ("bytes", "sha256")})
        actual, content = file_pin(no_reparse(project_receipt_ref["path"]))
        need(all(actual[key] == project_receipt_ref[key] for key in ("bytes", "sha256")), "RUNTIME_GENESIS_PROJECT_RECEIPT_CHANGED")
        project = document(content)
        need(project.get("schema_version") == "mas-project-creation-receipt/1.0"
             and project.get("installation_id") == installation_id, "RUNTIME_GENESIS_ORIGINAL_INSTALLATION_PROJECT_JOIN_REQUIRED")
        genesis = {"schema_version": "mas-runtime-lifecycle-genesis/1.0", "installation_id": installation_id,
            "project_receipt_ref": dict(project_receipt_ref), "lifecycle_profile_ref": dict(lifecycle_profile_ref),
            "counter_scope": "runtime_owner_store_constructors_for_this_installation",
            "initial_runtime_owner_constructor_count": 0, "runtime_started_by_genesis": False}
        genesis_path = self.root / "owner-lifecycle-genesis.json"
        with self.lock:
            if genesis_path.exists():
                need(document(genesis_path.read_bytes()) == genesis, "IMMUTABLE_RUNTIME_GENESIS_CONFLICT")
            else:
                need(not self.path.exists() and not self.started_path.exists()
                     and not (self.workspace / "installation/initialized.json").exists(), "RUNTIME_GENESIS_REQUIRES_ORIGINAL_UNUSED_NAMESPACE")
                backed_write(genesis_path, canonical(genesis))
            actual, _ = file_pin(genesis_path)
            reference = {"path": str(genesis_path),
                         **{key: actual[key] for key in ("bytes", "sha256")}}
            if not self.path.exists():
                need(not self.started_path.exists() and not (self.workspace / "installation/initialized.json").exists(),
                     "RUNTIME_LIFECYCLE_MISSING_NO_GENESIS_RESET")
                backed_write(self.path, canonical({"schema_version": LIFECYCLE_SCHEMA, "fixture_only": False,
                    "baseline_total": 0, "observed_total": 0, "attempts": [], "installation_id": installation_id,
                    "genesis_ref": reference, "counter_scope": genesis["counter_scope"]}))
            else:
                state = document(self.path.read_bytes())
                need(state.get("installation_id") == installation_id and state.get("genesis_ref") == reference
                     and state.get("baseline_total") == 0 and type(state.get("attempts")) is list, "RUNTIME_GENESIS_EXISTING_LEDGER_CONFLICT")
            source_check()
            return {"schema_version": "mas-runtime-lifecycle-genesis-receipt/1.0", "installation_id": installation_id,
                    "genesis_ref": reference, "counter_scope": genesis["counter_scope"],
                    "initial_runtime_owner_constructor_count": 0, "runtime_started_by_genesis": False}

    def _portable_state(self, *, persist_close_evidence=False, project_recovery=None, verify_store=True):
        need(self.path.is_file(), "INSTALLED_RUNTIME_LIFECYCLE_MISSING_NO_COUNTER_RESET")
        state = document(self.path.read_bytes())
        need(state.get("schema_version") == LIFECYCLE_SCHEMA and state.get("fixture_only") is False
             and state.get("baseline_total") == 0 and type(state.get("attempts")) is list
             and state.get("installation_id") == self.config.get("_installation_id"), "INSTALLED_RUNTIME_LIFECYCLE_INSTALLATION_CHANGED")
        reference = state.get("genesis_ref")
        need(type(reference) is dict and reference.get("path") == str(self.root / "owner-lifecycle-genesis.json"), "INSTALLED_RUNTIME_GENESIS_REFERENCE_CHANGED")
        actual, content = file_pin(reference["path"])
        need(all(actual[key] == reference.get(key) for key in ("bytes", "sha256")), "INSTALLED_RUNTIME_GENESIS_BYTES_CHANGED")
        genesis = document(content)
        # Genesis retains the original profile provenance; current software is admitted independently.
        need(genesis.get("installation_id") == state["installation_id"]
             and genesis.get("initial_runtime_owner_constructor_count") == 0
             and state.get("counter_scope") == genesis.get("counter_scope") == "runtime_owner_store_constructors_for_this_installation",
             "INSTALLED_RUNTIME_GENESIS_SCOPE_CHANGED")
        if not state["attempts"]:
            need(state.get("observed_total") == 0 and not self.started_path.exists(), "INSTALLED_RUNTIME_EMPTY_LEDGER_NOT_UNUSED")
            if project_recovery is not None:
                self._verify_completed_project_recovery(state, *project_recovery)
                return state
            expected = self._closed_store_snapshot(state) if verify_store else None
            if expected is not None:
                need(physical_snapshot(self.workspace, self.config['original_store']) == expected,
                     'ORIGINAL_STORE_CHANGED_AFTER_NORMAL_CLOSE')
            return state
        anchor = document(self.started_path.read_bytes())
        need(anchor.get("initial_prior") == 0 and anchor.get("first_attempt_id") == state["attempts"][0]["attempt_id"]
             and anchor.get("installation_id") == state["installation_id"], "INSTALLED_RUNTIME_FIRST_ATTEMPT_CHANGED")
        total, compact_added = 0, False
        latest = state["attempts"][-1]
        for attempt in state["attempts"]:
            need(attempt["prior_observed"] == total, "INSTALLED_OWNER_KNOWN_OBSERVATION_HISTORY_CHANGED")
            calls = attempt["actual_constructor_calls"]
            need(calls is None or type(calls) is int and calls in (0, 1), "INSTALLED_OWNER_KNOWN_OR_UNKNOWN_COUNT_REQUIRED")
            if attempt.get("closed_verified") is True:
                previous = attempt.get('close_evidence')
                # An older claim does not prove or prevent the current Store transfer.
                if (attempt is latest or previous is not None
                        or persist_close_evidence and Path(attempt['stdout_path']).is_file()):
                    proof = closed_attempt_evidence(attempt, installation_id=state['installation_id'])
                    startup = (attempt.get('creator_context') or {}).get('operation_id')
                    if (persist_close_evidence and proof['schema_version'] == 'mas-owner-close-evidence/1.0'
                            and type(startup) is str and re.fullmatch('[a-f0-9]{32}', startup)
                            and not (self.root / ('business-handoff.current.' + startup + '.json')).exists()
                            and Path(attempt['stdout_path']).is_file()):
                        proof = closed_attempt_evidence(attempt, installation_id=state['installation_id'],
                                                        certify_failed_start=True)
                    compact_added = compact_added or proof is not previous
            total += calls if calls is not None else 0
        need(state["observed_total"] == total, "OWNER_LIFECYCLE_MONOTONIC_TOTAL_MISMATCH")
        if project_recovery is not None:
            self._verify_completed_project_recovery(state, *project_recovery)
            return state
        if verify_store and state["attempts"][-1].get("closed_verified") is True:
            need(physical_snapshot(self.workspace, self.config["original_store"]) == self._closed_store_snapshot(state),
                 "ORIGINAL_STORE_CHANGED_AFTER_NORMAL_CLOSE")
        if persist_close_evidence and compact_added:
            # Only the held-lifetime recovery writer migrates verified history.
            backed_write(self.path, canonical(state))
        return state

    def initial_handoff(self, *, write=False):
        history = self.config["constructor_history"]
        log = no_reparse(self.workspace / history["original_stdout_prefix"]["relative_path"])
        pin, raw = file_pin(log)
        prefix = history["original_stdout_prefix"]
        need(digest(raw[:prefix["bytes"]]) == prefix["sha256"], "ORIGINAL_OWNER_STDOUT_PREFIX_MISMATCH")
        rows = events(raw)
        calls = observed_constructor(rows, history["prior_observed"])
        need(calls == 1 and history["prior_observed"] + calls == history["observed_total"] == 9,
             "ORIGINAL_OWNER_BASELINE_NINE_REQUIRED")
        ready = next(r for r in rows if r.get("operation") == "registered_current_use_original_owner_started")
        close = normal_close(rows)
        need(self.process_absent(ready["pid"]), "ORIGINAL_OWNER_STILL_PRESENT_OR_ABSENCE_UNKNOWN")
        result = {"schema_version": HANDOFF_SCHEMA, "fixture_only": False, "prior_owner_pid": ready["pid"],
            "original_stdout_pin": pin, "normal_close": close, "observed_constructor_total": 9,
            "store_snapshot": physical_snapshot(self.workspace, self.config["original_store"]),
            "freeze": self.config["freeze"], "root_profile_sha256": self.config["_root_profile_sha256"],
            "new_owner_started": False, "Store_constructed": False}
        if write:
            if self.handoff_path.exists():
                need(self.handoff_path.read_bytes() == canonical(result), "IMMUTABLE_INITIAL_OWNER_HANDOFF_CONFLICT")
            else:
                backed_write(self.handoff_path, canonical(result))
        else:
            need(document(self.handoff_path.read_bytes()) == result, "EXACT_NORMAL_CLOSE_HANDOFF_REQUIRED")
        return result

    def _load(self, *, persist_close_evidence=False):
        if self._portable():
            return self._portable_state(persist_close_evidence=persist_close_evidence)
        if not self.path.exists():
            need(not self.started_path.exists(), "OWNER_LIFECYCLE_STATE_MISSING_NO_COUNTER_RESET")
            self.initial_handoff()
            return {"schema_version": LIFECYCLE_SCHEMA, "fixture_only": False,
                    "baseline_total": 9, "observed_total": 9, "attempts": []}
        state = document(self.path.read_bytes())
        need(state.get("schema_version") == LIFECYCLE_SCHEMA and state.get("fixture_only") is False
             and state.get("baseline_total") == 9, "ORIGINAL_OWNER_LIFECYCLE_SCHEMA_REQUIRED")
        anchor = document(self.started_path.read_bytes())
        need(bool(state["attempts"]) and anchor.get("schema_version") == LIFECYCLE_SCHEMA
             and anchor.get("initial_prior") == 9
             and anchor.get("first_attempt_id") == state["attempts"][0]["attempt_id"],
             "OWNER_LIFECYCLE_FIRST_ATTEMPT_MISSING_NO_COUNTER_RESET")
        total = 9
        for attempt in state["attempts"]:
            need(attempt["prior_observed"] == total, "OWNER_LIFECYCLE_HISTORY_RESET_OR_GAP")
            need(attempt.get("closed_verified") is True, "PRIOR_OWNER_CLOSE_UNCONFIRMED_NO_RESTART")
            pin, raw = file_pin(attempt["stdout_pin"]["path"])
            need(pin == attempt["stdout_pin"], "OWNED_OWNER_CLOSED_STDOUT_CHANGED")
            rows = events(raw)
            calls = observed_constructor(rows, total)
            need(calls == attempt["actual_constructor_calls"], "OWNED_OWNER_CONSTRUCTOR_RECORD_CHANGED")
            if calls:
                normal_close(rows)
            # after_stop runs only after the retained Popen has exited. Its
            # historical PID can later be reused; it is never a process lease.
            total += calls
        need(state["observed_total"] == total, "OWNER_LIFECYCLE_MONOTONIC_TOTAL_MISMATCH")
        if state["attempts"]:
            need(physical_snapshot(self.workspace, self.config["original_store"]) == state["attempts"][-1]["store_snapshot"],
                 "ORIGINAL_STORE_CHANGED_AFTER_NORMAL_CLOSE")
        return state

    def next_prior(self):
        with self.lock:
            return self._load()["observed_total"]

    def read_constructor_count(self):
        """Counter observation is not Store admission; before_spawn still verifies bytes."""
        need(self._portable(), "INSTALLED_PORTABLE_COUNTER_READER_REQUIRED")
        with self.lock:
            if self.original_lifetime is None:
                return self.next_prior()
            self.bind_original_lifetime(self.original_lifetime, runtime_root=self.runtime_root)
            return self._portable_state(verify_store=False)["observed_total"]

    def before_spawn(self, child, command):
        with self.lock:
            if self._portable() and self.original_lifetime is not None and self.runtime_root is not None:
                state = self.ensure_restart_safe(lifetime_lock=self.original_lifetime, runtime_root=self.runtime_root,
                                                 before_spawn=True)
            else:
                state = self._load()
                need(not self._portable() or all(attempt.get("closed_verified") for attempt in state["attempts"]),
                     "INSTALLED_RECOVERY_HELD_LIFETIME_REQUIRED_BEFORE_NEW_OWNER")
            prior = state["observed_total"]
            need(command[-2:] == ("--prior-owner-constructors", str(prior)), "DYNAMIC_OWNER_CONSTRUCTOR_ARGUMENT_REQUIRED")
            attempt = {"attempt_id": uuid.uuid4().hex, "prior_observed": prior,
                "actual_constructor_calls": None, "closed_verified": False,
                "stdout_path": str(child.stdout_path), "root_profile_sha256": self.config["_root_profile_sha256"]}
            if self._portable():
                attempt["creator_context"] = dict(getattr(child, "creator_context", {}))
                if getattr(child, 'diagnostics', None) is not None:
                    attempt['stdout_diagnostics_only'] = True
                    child.owner_close_events = {}
                    child.owner_event_order = 0
                if self.config.get("original_store") is not None:
                    store = self.config["original_store"]
                    from standalone_r1.store_continuity import business_store
                    attempt["project_binding"] = {"project_id": store["project_id"], "scope": store["scope"],
                                                  "original_store": business_store(self.config)}
            if hasattr(child, "ordinary_restart"):
                attempt["ordinary_restart"] = child.ordinary_restart
            child.owner_attempt_id = attempt["attempt_id"]
            state["attempts"].append(attempt)
            if not self.started_path.exists():
                anchor = {"schema_version": LIFECYCLE_SCHEMA,
                    "initial_prior": 0 if self._portable() else 9, "first_attempt_id": attempt["attempt_id"],
                    "root_profile_sha256": self.config["_root_profile_sha256"]}
                if self._portable():
                    anchor["installation_id"] = state["installation_id"]
                backed_write(self.started_path, canonical(anchor))
            backed_write(self.path, canonical(state))

    def on_spawn(self, child):
        with self.lock:
            state = document(self.path.read_bytes())
            attempt = state["attempts"][-1]
            need(attempt["attempt_id"] == child.owner_attempt_id, "OWNER_START_ATTEMPT_MISMATCH")
            attempt["launcher_pid"] = child.process.pid
            if self._portable():
                created = getattr(child.process, "mas_creation_record", {})
                attempt["original_processes"] = [{"role": "owner_launcher", "identity": {
                    "role": "owner_launcher", "pid": child.process.pid, "parent_pid": created.get("creator_pid"),
                    "executable": (created.get("command") or [None])[0], "command_line": None,
                    "created_utc": created.get("native_birth")}}]
            backed_write(self.path, canonical(state))

    def on_line(self, child, value):
        if hasattr(child, 'owner_close_events'):
            # Keep only the facts consumed by the original compact close validator.
            operation = value.get('operation')
            child.owner_event_order += 1
            observed = (child.owner_event_order, value)
            selected = child.owner_close_events
            if 'Store_constructor_calls_this_process' in value:
                selected['constructor'] = observed
            if operation == 'registered_current_use_original_owner_started':
                selected.setdefault(operation, observed)
            if operation in ('existing_original_owner_close', 'registered_current_use_owner_unavailable'):
                selected[operation] = observed
            if operation == 'existing_original_owner_close' and value.get('owner_close_returned') is True:
                selected['returned_close'] = observed
            if operation in ('existing_original_owner_start', 'original_owner_business_handoff'):
                selected.setdefault(operation, observed if 'Store_constructor_calls_this_process' in value
                                    else (observed[0], {'operation': operation}))
        if "Store_constructor_calls_this_process" not in value:
            return
        with self.lock:
            state = document(self.path.read_bytes())
            attempt = state["attempts"][-1]
            if self._portable() and child.listener_process is not None:
                row = child.listener_process
                if row["pid"] != child.process.pid:
                    listener = {"role": "owner_native", "identity": {"role": "owner_native", **{key: row.get(key)
                        for key in ("pid", "parent_pid", "executable", "command_line", "created_utc")}}}
                    attempt["original_processes"] = [item for item in attempt.get("original_processes", [])
                        if item["role"] != "owner_native"] + [listener]
            need(attempt["attempt_id"] == child.owner_attempt_id, "OWNER_COUNTER_ATTEMPT_MISMATCH")
            calls = observed_constructor([value], attempt["prior_observed"])
            previous = attempt["actual_constructor_calls"]
            need(previous is None or previous == calls, "OWNER_ACTUAL_CONSTRUCTOR_COUNT_CHANGED")
            attempt["actual_constructor_calls"] = calls
            attempt["counter_event_sha256"] = digest(canonical(value))
            state["observed_total"] = attempt["prior_observed"] + calls
            backed_write(self.path, canonical(state))

    def after_stop(self, child):
        with self.lock:
            state = document(self.path.read_bytes())
            attempt = state["attempts"][-1]
            need(attempt["attempt_id"] == child.owner_attempt_id, "OWNER_CLOSE_ATTEMPT_MISMATCH")
            if attempt.get('stdout_diagnostics_only') is True:
                need(self._portable() and child._pipe_done['stdout'].is_set() and child._pipe_error is None
                     and child.lifecycle_error is None, 'OWNER_FORMAL_OUTPUT_OBSERVATION_UNCONFIRMED')
                # One event may have qualified more than one observation role.
                rows = [value for _, value in sorted(dict(child.owner_close_events.values()).items())]
            else:
                pin, raw = file_pin(child.stdout_path)
                attempt['stdout_pin'] = pin
                rows = events(raw)
            calls = observed_constructor(rows, attempt["prior_observed"])
            need(calls == attempt["actual_constructor_calls"], "ACTUAL_OWNER_CONSTRUCTOR_EVIDENCE_REQUIRED")
            if calls:
                normal_close(rows)
            attempt.update(closed_verified=True,
                process_ids=sorted({child.process.pid, *([child.listener_process["pid"]] if child.listener_process else [])}),
                store_snapshot=physical_snapshot(self.workspace, self.config["original_store"]))
            if self._portable():
                closed_attempt_evidence(attempt, installation_id=state['installation_id'], rows=rows)
            state["observed_total"] = attempt["prior_observed"] + calls
            backed_write(self.path, canonical(state))
