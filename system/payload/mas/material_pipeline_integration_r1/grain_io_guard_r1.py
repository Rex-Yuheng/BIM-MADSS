"""Purpose-specific successor of the unchanged current-design audit guard.

The original archive state and permits remain the same objects. Grain permits
cover one selected exclusive file create or one validated stage promotion;
they never authorize a directory subtree or native SQLite writes.
"""
from contextlib import contextmanager
import os
from pathlib import Path, PurePosixPath
import re
import stat
import sys
import threading
import uuid

from new_model_multiwall_r1 import guard as original
from new_model_multiwall_r1.archive import DATA_PREFIXES
from new_model_multiwall_r1.inputs import WORKSPACE, need
from eco_service_intake_candidate.file_custody import no_reparse

_IO = None
_CHECKPOINT_IO = threading.local()
_GENERATOR_PATHS = tuple(sorted(
    ".bounded/mas_product_integrated_closure_r1/product_runtime_r1/mas/" + name
    for name in ("material_pipeline_r1/adapter_v3.py", "material_pipeline_r1/contracts.py",
                 "material_pipeline_r1/intake_contracts_v3.py",
                 "material_pipeline_integration_r1/grain_io_guard_r1.py")))


def expected_io_scope(selection, operation_identity, generation_source_refs):
    """Pure closed target declaration. No proof is claimed to exist yet."""
    from material_pipeline_r1.contracts import FileRef
    from material_pipeline_r1.intake_contracts_v3 import PROOF_PATH, PROOF_SCHEMA, PROOF_KIND
    need(type(generation_source_refs) in (list, tuple)
         and all(type(row) is dict and set(row) == {"path", "bytes", "sha256"}
                 for row in generation_source_refs), "GRAIN_IO_EXACT_GENERATOR_REFS_REQUIRED")
    refs = [FileRef(**row).record() for row in generation_source_refs]
    need([row["path"] for row in refs] == list(_GENERATOR_PATHS),
         "GRAIN_IO_FIXED_GENERATOR_SOURCE_SET_REQUIRED")
    files = tuple(selection.payload_copy_grants)
    need((selection.fixture_only or len(files) == 13)
         and len({item.target_ref.path for item in files}) == len(files)
         and all(PurePosixPath(item.target_ref.path).suffix.lower() == ".json" for item in files),
         "GRAIN_IO_CLOSED_JSON_PAYLOAD_SET_REQUIRED")
    target = PurePosixPath(selection.collection_prefix)
    stage = target.parent / (".stage-" + operation_identity["request_id"] + "-"
                              + operation_identity["command_sha256"][:16])
    payloads = [{"namespace": item.namespace, "source_ref": item.source_ref.record(),
                 "target_ref": item.target_ref.record(), "stage_path": str(stage / item.target_ref.path),
                 "mode": "xb"} for item in files]
    directories = set()
    for folder in (stage, *(PurePosixPath(row["stage_path"]).parent for row in payloads)):
        directories.update(str(value) for value in (folder, *folder.parents)
                           if value == stage or value.is_relative_to(stage))
    return {"schema_version": "mas-grain-static-io-scope/1.0",
            "purpose": "same_original_copying0_continuation", "identity": operation_identity,
            "relative_stage": str(stage), "relative_target": str(target), "payload_files": payloads,
            "proof": {"stage_path": str(stage / PROOF_PATH), "mode": "xb",
                      "schema_version": PROOF_SCHEMA, "record_kind": PROOF_KIND,
                      "generator_source_refs": refs, "hash_observation": "generated_then_verified_after_write"},
            "required_directories": sorted(directories),
            "rename": {"source": str(stage), "target": str(target), "maximum_promotions": 1,
                       "target_must_be_absent": True}, "overwrite_append_delete_allowed": False}


def verify_io_scope(selection, operation_identity, manifest, scope, generation_source_refs):
    from material_pipeline_r1.intake_contracts_v3 import expected_custody_proof
    from material_pipeline_r1.contracts import encoded
    expected_custody_proof(selection, operation_identity, manifest)
    need(manifest["files"] == [item.record() for item in selection.payload_copy_grants],
         "GRAIN_IO_ORIGINAL_MANIFEST_COPY_GRANTS_CHANGED")
    expected = expected_io_scope(selection, operation_identity, generation_source_refs)
    need(type(scope) is dict and encoded(scope) == encoded(expected), "GRAIN_IO_EXACT_CLOSED_SCOPE_REQUIRED")
    return expected


def _key(path):
    from material_pipeline_r1.custody import native_path
    return native_path(Path(os.path.abspath(os.fsdecode(path))))


def bind_restart_checkpoint(descriptor, binding, publisher):
    """Register the factory's already-qualified exact startup metadata target."""
    need(_IO is not None and original._STATE is _IO.archive_state
         and threading.get_ident() == _IO.archive_state.thread and _IO.checkpoint is None,
         'RESTART_CHECKPOINT_ORIGINAL_GUARD_BINDING_REQUIRED')
    _IO.archive_state.admission.replay()
    path = _key(descriptor['path'])
    need(path.name == 'business-handoff.current.' + descriptor['startup_operation_id'] + '.json'
         and re.fullmatch('[a-f0-9]{32}', descriptor['startup_operation_id'])
         and re.fullmatch('[a-f0-9]{32}', descriptor['supervisor_session_id'])
         and publisher['owner_pid'] == os.getpid(), 'RESTART_CHECKPOINT_EXACT_STARTUP_TARGET_REQUIRED')
    parent = no_reparse(path.parent)
    info = parent.stat()
    _IO.checkpoint = {'descriptor': dict(descriptor), 'path': path, 'binding': binding,
        'publisher': publisher, 'parent_identity': (info.st_dev, info.st_ino)}


def _checkpoint_file(path):
    path = no_reparse(path)
    try:
        with path.open('rb') as stream:
            info = os.fstat(stream.fileno())
            need(stat.S_ISREG(info.st_mode) and info.st_nlink == 1,
                 'RESTART_CHECKPOINT_SINGLE_LINK_FILE_REQUIRED')
            return stream.read(), (info.st_dev, info.st_ino)
    except FileNotFoundError:
        return None, None


@contextmanager
def restart_checkpoint_io(checkpoint, raw, *, retain_preimage=True):
    """One exact stage and replacement, with a preimage on the legacy route."""
    need(_IO is not None and original._STATE is _IO.archive_state and _IO.checkpoint is not None
         and getattr(_CHECKPOINT_IO, 'window', None) is None, 'RESTART_CHECKPOINT_REGISTERED_WINDOW_REQUIRED')
    selected = _IO.checkpoint
    need({key: checkpoint[key] for key in selected['descriptor']} == selected['descriptor']
         and checkpoint['business_handoff']['binding'] == selected['binding']
         and checkpoint['business_handoff']['publisher'] == selected['publisher'],
         'RESTART_CHECKPOINT_BOUND_METADATA_CHANGED')
    path = no_reparse(selected['path'])
    info = no_reparse(path.parent).stat()
    need((info.st_dev, info.st_ino) == selected['parent_identity'], 'RESTART_CHECKPOINT_PARENT_CHANGED')
    if retain_preimage:
        previous, previous_identity = (path.read_bytes() if path.exists() else None), None
    else:
        previous, previous_identity = _checkpoint_file(path)
    window = {'selected': selected, 'raw': raw, 'previous': previous, 'previous_identity': previous_identity,
              'retain_preimage': retain_preimage, 'stage': None, 'backup': None, 'renamed': False,
              'expected_stage': path.with_name(path.name + '.stage.' + uuid.uuid4().hex)}
    _CHECKPOINT_IO.window = window
    try:
        yield
        need(window['renamed'] or previous == raw, 'RESTART_CHECKPOINT_REPLACEMENT_NOT_OBSERVED')
        need(path.read_bytes() == raw, 'RESTART_CHECKPOINT_READBACK_CHANGED')
    finally:
        _CHECKPOINT_IO.window = None


def write_installed_current_checkpoint(checkpoint, raw):
    """Publish the derived installed handoff through the original exact target guard."""
    with restart_checkpoint_io(checkpoint, raw, retain_preimage=False):
        window = _CHECKPOINT_IO.window
        if window['previous'] == raw:
            return False
        target = window['selected']['path']
        import errno
        import shutil
        if shutil.disk_usage(target.parent).free < len(raw) + 65536:
            raise OSError(errno.ENOSPC, 'RESTART_CHECKPOINT_VOLUME_CAPACITY_INSUFFICIENT')
        # A failed exclusive stage remains evidence; a new attempt has its own exact permit.
        stage = window['expected_stage']
        with stage.open('xb') as stream:
            need(stream.write(raw) == len(raw), 'RESTART_CHECKPOINT_INCOMPLETE_STAGE_WRITE')
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(stage, target)
    return True


def _checkpoint_allows_event(event, args):
    window = getattr(_CHECKPOINT_IO, 'window', None)
    if window is None or event not in ('open', 'os.mkdir', 'os.rename'):
        return False
    selected, target = window['selected'], window['selected']['path']
    info = no_reparse(target.parent).stat()
    need((info.st_dev, info.st_ino) == selected['parent_identity'], 'RESTART_CHECKPOINT_PARENT_CHANGED')
    if event == 'os.mkdir':
        return _key(args[0]) == target.parent and target.parent.is_dir()
    if event == 'os.rename':
        if window['stage'] is None or (_key(args[0]), _key(args[1])) != (window['stage'], target):
            return False
        need(not window['renamed'] and all(fd in (None, -1) for fd in args[2:]),
             'RESTART_CHECKPOINT_EXACT_STAGE_OR_PREIMAGE_CHANGED')
        if window['retain_preimage']:
            exact = (no_reparse(window['stage']).read_bytes() == window['raw']
                     and (no_reparse(target).read_bytes() if target.exists() else None) == window['previous']
                     and (window['previous'] is None or window['backup'] is not None
                          and no_reparse(window['backup']).read_bytes() == window['previous']))
        else:
            stage_bytes, _ = _checkpoint_file(window['stage'])
            exact = stage_bytes == window['raw'] and _checkpoint_file(target) == (
                window['previous'], window['previous_identity'])
        need(exact, 'RESTART_CHECKPOINT_EXACT_STAGE_OR_PREIMAGE_CHANGED')
        window['renamed'] = True
        return True
    if not args or not isinstance(args[0], (str, bytes, os.PathLike)):
        return False
    mode, flags = args[1], args[2] if len(args) > 2 and type(args[2]) is int else 0
    if not flags & (os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND):
        return False
    path = _key(args[0])
    if path.parent != target.parent:
        return False
    kind = next((kind for kind, label in (('stage', '.stage.'), ('backup', '.preimage.'))
                 if re.fullmatch(re.escape(target.name + label) + '[a-f0-9]{32}', path.name)), None)
    if kind is None:
        return False
    if window['retain_preimage']:
        permitted_kind = kind != 'backup' or window['previous'] is not None
    else:
        permitted_kind = kind == 'stage' and path == window['expected_stage']
    need(permitted_kind and window[kind] is None and mode == 'x' and not path.exists()
         and flags & (os.O_CREAT | os.O_EXCL) == os.O_CREAT | os.O_EXCL
         and not flags & (os.O_RDWR | os.O_TRUNC | os.O_APPEND | getattr(os, 'O_TEMPORARY', 0)),
         'RESTART_CHECKPOINT_EXCLUSIVE_MECHANICAL_CREATE_REQUIRED')
    no_reparse(path)
    window[kind] = path
    return True

class _GrainState:
    def __init__(self, archive_state, fixture_roots=()):
        self.archive_state = archive_state
        self.fixture_roots = tuple(_key(root) for root in fixture_roots)
        self.outputs, self.rename, self.window = {}, None, None
        self.checkpoint = None

    def serial(self):
        need(original._STATE is self.archive_state
             and threading.current_thread() is threading.main_thread()
             and threading.get_ident() == self.archive_state.thread,
             "GRAIN_IO_ORIGINAL_GUARD_THREAD_OR_STATE_CHANGED")
        self.archive_state.admission.replay()

    def owner(self, owner, identity):
        from material_pipeline_r1.transaction_owner_v3 import MaterialGrainIntakeOwner
        self.serial()
        need(type(owner) is MaterialGrainIntakeOwner, "GRAIN_IO_EXACT_OWNER_REQUIRED")
        owner.assert_current()
        need(type(identity) is dict and identity.get("mode_id") == "material_mode"
             and identity.get("request_id") == owner.selection.operation_request_id
             and identity.get("collection_id") == owner.selection.collection_id,
             "GRAIN_IO_EXACT_OPERATION_IDENTITY_REQUIRED")
        if owner.fixture_only:
            need(_key(owner.repository_root) in self.fixture_roots,
                 "GRAIN_IO_EXPLICIT_EXTERNAL_FIXTURE_REQUIRED")
        else:
            from .grain_intake_ports_v3 import RootGrainIntakeAuthority
            authority = owner.authority_port
            need(not self.fixture_roots and type(authority) is RootGrainIntakeAuthority
                 and authority.fixture_only is False, "GRAIN_IO_GENUINE_CURRENT_AUTHORITY_REQUIRED")
            authority.assert_current(owner.selection)
            authority._context.journal._authorize("commit_material_intake_operation")
            need(authority._context.identity == identity,
                 "GRAIN_IO_QUALIFIED_COMMAND_IDENTITY_CHANGED")
        from material_pipeline_r1.custody import fingerprint
        window = getattr(owner, "_continuation_window", None)
        need(type(window) is dict and window.get("identity") == identity
             and window.get("selection_fingerprint") == owner.selection.fingerprint()
             and type(window.get("intent_id")) is str and bool(window["intent_id"]),
             "GRAIN_IO_CONSUMED_CONTINUATION_WRITER_WINDOW_REQUIRED")
        stage, target = _locations(owner, identity)
        need(fingerprint(no_reparse(stage).stat())[:3] == tuple(window["stage_native_identity"])
             and fingerprint(no_reparse(stage.parent).stat())[:3] == tuple(window["parent_native_identity"]),
             "GRAIN_IO_NATIVE_STAGE_OR_PARENT_CHANGED")
        no_reparse(target)


def _state(owner, identity):
    need(_IO is not None, "GRAIN_IO_QUALIFIED_GUARD_SUCCESSOR_NOT_SELECTED")
    _IO.owner(owner, identity)
    return _IO


def _locations(owner, identity):
    from material_pipeline_r1.adapter import _namespace
    target = _namespace(owner, owner.repository_root / owner.selection.collection_prefix)
    stage = _namespace(owner, target.parent / (".stage-" + identity["request_id"] + "-"
                                              + identity["command_sha256"][:16]))
    return _key(stage), _key(target)


def fixture_guard_selected(owner):
    """Only old explicitly synthetic fixtures may omit this new production seam."""
    return (_IO is not None and owner.fixture_only is True
            and _key(owner.repository_root) in _IO.fixture_roots)


@contextmanager
def permit_io_window(owner, identity):
    state = _state(owner, identity)
    need(state.window is None, "GRAIN_IO_WRITER_WINDOW_ALREADY_ACTIVE")
    stage, target = _locations(owner, identity)
    directories = set()
    for folder in (stage,
                   *((stage / item.target_ref.path).parent for item in owner.selection.payload_copy_grants)):
        directories.update(path for path in (folder, *folder.parents)
                           if path == stage or path.is_relative_to(stage))
    state.window = {"owner": owner, "identity": identity, "directories": directories}
    try:
        yield
    finally:
        state.window = None


@contextmanager
def permit_output(owner, identity, path, ref):
    from material_pipeline_r1.contracts import FileRef, encoded
    from material_pipeline_r1.intake_contracts_v3 import PROOF_PATH, expected_custody_proof
    from material_pipeline_r1.adapter import _namespace
    state = _state(owner, identity)
    need(state.window is not None and state.window["owner"] is owner
         and state.window["identity"] == identity, "GRAIN_IO_SELECTED_WRITER_WINDOW_REQUIRED")
    stage, target = _locations(owner, identity)
    need(type(ref) is FileRef, "GRAIN_IO_EXACT_FILE_PIN_REQUIRED")
    files = tuple(item.target_ref for item in owner.selection.payload_copy_grants)
    proof = FileRef.from_bytes(PROOF_PATH, encoded(expected_custody_proof(owner.selection, identity, owner.manifest)))
    need((owner.fixture_only or len(files) == 13) and PurePosixPath(ref.path).suffix.lower() == ".json"
         and (ref in files or ref == proof), "GRAIN_IO_MANIFEST_PAYLOAD_OR_EXACT_PROOF_ONLY")
    path = _key(_namespace(owner, path))
    need(path == _key(stage / ref.path) and not target.exists()
         and path not in state.outputs, "GRAIN_IO_EXACT_STAGE_FILE_REQUIRED")
    # Only these exact parents may be created while this file permit is armed.
    parents = tuple(p for p in (path.parent, *path.parent.parents) if p == stage or p.is_relative_to(stage))
    token = {"owner": owner, "identity": identity, "ref": ref, "parents": parents, "used": False}
    state.outputs[path] = token
    try:
        yield
    finally:
        state.outputs.pop(path, None)


@contextmanager
def permit_promotion(owner, identity, stage, target):
    from material_pipeline_r1.custody import fingerprint
    state = _state(owner, identity)
    need(state.window is not None and state.window["owner"] is owner
         and state.window["identity"] == identity, "GRAIN_IO_SELECTED_WRITER_WINDOW_REQUIRED")
    stage, target = _key(stage), _key(target)
    expected_stage, expected_target = _locations(owner, identity)
    need((stage, target) == (expected_stage, expected_target) and stage.parent == target.parent
         and stage.is_dir() and not target.exists() and state.rename is None,
         "GRAIN_IO_EXACT_SINGLE_PROMOTION_REQUIRED")
    operation = owner.original_operations.read(identity["request_id"])
    need(type(operation) is dict and operation.get("identity") == identity
         and operation.get("stage") == str(stage) and operation.get("state") == "promoting"
         and operation.get("completed_count") == len(owner.selection.payload_copy_grants)
         and operation.get("promotions") == 0, "GRAIN_IO_VALIDATED_ORIGINAL_PROMOTION_REQUIRED")
    token = {"owner": owner, "identity": identity, "stage": stage, "target": target,
             "native_stage": fingerprint(no_reparse(stage).stat())[:3], "used": False}
    state.rename = token
    try:
        yield
    finally:
        state.rename = None


def _check_output(state, path, mode, flags):
    token = state.outputs[path]
    state.owner(token["owner"], token["identity"])
    need(not token["used"] and mode == "x"
         and flags & (os.O_CREAT | os.O_EXCL) == (os.O_CREAT | os.O_EXCL)
         and not flags & (os.O_RDWR | os.O_TRUNC | os.O_APPEND | getattr(os, "O_TEMPORARY", 0))
         and not path.exists(), "GRAIN_IO_EXCLUSIVE_SINGLE_CREATE_REQUIRED")
    no_reparse(path)
    token["used"] = True


def _check_rename(state, args):
    from material_pipeline_r1.custody import fingerprint
    token = state.rename
    state.owner(token["owner"], token["identity"])
    need(len(args) >= 2 and all(fd in (None, -1) for fd in args[2:])
         and (_key(args[0]), _key(args[1])) == (token["stage"], token["target"])
         and not token["used"] and not token["target"].exists()
         and fingerprint(no_reparse(token["stage"]).stat())[:3] == token["native_stage"],
         "GRAIN_IO_EXACT_SINGLE_RENAME_REQUIRED")
    no_reparse(token["target"])
    token["used"] = True


def install_current_design_guard(*, admission, report_output_pins=None):
    """Qualified runner selects this before the sole original constructor."""
    return _install(admission=admission, report_output_pins=report_output_pins)


def install_installed_project_guard(*, admission, report_output_pins=None):
    """Select the same guarded IO family for the actual1.2 project Store."""
    return _install(admission=admission, report_output_pins=report_output_pins, installed=True)


class _FixtureAdmission:
    fixture_only = True
    policy = {"archive_prefixes": DATA_PREFIXES}

    def replay(self):
        pass


class _FixtureRegional:
    def allows_event(self, event, args):
        return False


class _FixtureRuntime:
    ToolUnavailable = RuntimeError

    @staticmethod
    def hash_string(value):
        return type(value) is str and re.fullmatch("[0-9a-f]{64}", value) is not None


def install_external_fixture_guard(*, fixture_roots, canonical_repository_root):
    """Actual audit hook in a retained external fixture process; no real grants."""
    canonical = _key(canonical_repository_root)
    roots = tuple(_key(root) for root in fixture_roots)
    need(roots and len(set(roots)) == len(roots), "GRAIN_IO_FINITE_EXTERNAL_FIXTURE_ROOTS_REQUIRED")
    for root in roots:
        need(re.fullmatch(r"mas_material_pipeline_fixture_[a-f0-9]{32}", root.name)
             and root.is_dir() and not root.is_relative_to(canonical)
             and not canonical.is_relative_to(root) and not root.is_relative_to(_key(WORKSPACE)),
             "GRAIN_IO_REPOSITORY_EXTERNAL_FIXTURE_ONLY")
        no_reparse(root)
    return _install(admission=_FixtureAdmission(), fixture_roots=roots)


def _install(*, admission, report_output_pins=None, fixture_roots=(), installed=False, _audit_hook=None):
    global _IO
    from new_model_multiwall_r1.admission import NewModelAdmission
    if installed:
        from normal_entry_pool_bridge_r1 import installed_lifecycle_ports
        ports = installed_lifecycle_ports()
        need(not fixture_roots and type(admission) is ports["module"].InstallationRuntimeAdmission,
             "INSTALLATION_GENUINE_RUNTIME_ADMISSION_REQUIRED")
        ORIGINAL_DATABASE = admission.database_path
        REPORT_OUTPUT_ROOT = ORIGINAL_DATABASE.parent / "reports"
        from env_candidate_owner_runner_r2.existing_project import runtime
    elif fixture_roots:
        # Explicit test constants only: no production backend/Entry is imported.
        ORIGINAL_DATABASE = _key(fixture_roots[0]) / "unopened_fixture_store.sqlite3"
        REPORT_OUTPUT_ROOT = _key(fixture_roots[0]) / "old_report_outputs"
        runtime = _FixtureRuntime
    else:
        from env_candidate_owner_runner_r2.existing_project import ORIGINAL_DATABASE, REPORT_OUTPUT_ROOT, runtime
    need((installed or (type(admission) is NewModelAdmission if not fixture_roots else type(admission) is _FixtureAdmission))
         and original._STATE is None and _IO is None, "CURRENT_DESIGN_EXACT_GUARD_OWNER_REQUIRED")
    admission.replay()
    need(installed or admission.policy["archive_prefixes"] == DATA_PREFIXES,
         "CURRENT_DESIGN_EXACT_ARCHIVE_PREFIX_ADMISSION_REQUIRED")
    report_output_pins = {} if report_output_pins is None else report_output_pins
    need(type(report_output_pins) is dict and not report_output_pins, "EXISTING_PROJECT_REPORT_OUTPUT_PINS_START_EMPTY")
    original._STATE = original._GuardState(admission=admission)
    state = original._STATE
    _IO = _GrainState(state, fixture_roots)
    if fixture_roots or installed:
        regional_reference = _FixtureRegional()
    else:
        from regional_owner_reference_r1 import install_regional_reference_bridge
        regional_reference = install_regional_reference_bridge(admission=admission)
    counters = {key: 0 for key in ("sqlite_connect_attempts", "sqlite_connect_handle_events",
        "original_store_connect_attempts", "original_store_connect_handle_events",
        "shared_evidence_pool_connect_attempts", "shared_evidence_pool_connect_handle_events", "shared_evidence_pool_lock_write_opens",
        "regional_reference_connect_attempts", "regional_reference_connect_handle_events",
        "traced_recovery_updates_after_startup", "traced_other_dml_after_startup", "traced_ddl_after_startup",
        "current_design_archive_write_opens", "grain_payload_proof_write_opens", "grain_single_promotions")}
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

    from .portable_io_guard_r1 import allows_event as portable_allows_event
    from shared_evidence_pool_r1.owner_lifetime import pool_allows_event

    # Every branch below (and the checkpoint, pool and portable permits) acts only on these
    # events; any other audit event passes unchanged, so return before the permit lookups.
    relevant = frozenset({"open", "os.mkdir", "os.rename", "sqlite3.connect", "sqlite3.connect/handle"}) | denied

    def guard(event, args):
        if event not in relevant:
            return
        if _checkpoint_allows_event(event, args):
            return
        pool_event = pool_allows_event(event, args)
        if pool_event:
            if event == "sqlite3.connect":
                counters["sqlite_connect_attempts"] += 1
                counters["shared_evidence_pool_connect_attempts"] += 1
            elif event == "sqlite3.connect/handle":
                counters["sqlite_connect_handle_events"] += 1
                counters["shared_evidence_pool_connect_handle_events"] += 1
            elif pool_event == "lock":
                counters["shared_evidence_pool_lock_write_opens"] += 1
            return
        if portable_allows_event(event, args):
            return
        if event == "os.rename" and _IO.rename is not None:
            _check_rename(_IO, args)
            counters["grain_single_promotions"] += 1
            return
        if event in denied:
            raise runtime.ToolUnavailable("EXISTING_PROJECT_CLI_EFFECT_REFUSED:" + event)
        if event == "os.mkdir" and _IO.window is not None:
            _IO.owner(_IO.window["owner"], _IO.window["identity"])
            path = _key(args[0])
            need(path in _IO.window["directories"],
                 "GRAIN_IO_UNRELATED_DIRECTORY_REFUSED")
            no_reparse(path)
        if event == "sqlite3.connect":
            counters["sqlite_connect_attempts"] += 1
            if regional_reference.allows_event(event, args):
                counters["regional_reference_connect_attempts"] += 1
            else:
                if installed:
                    admission.replay()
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
                elif not installed and path in state.permits:
                    state.check(path, mode, flags)
                    counters["current_design_archive_write_opens"] += 1
                elif _key(path) in _IO.outputs:
                    _check_output(_IO, _key(path), mode, flags)
                    counters["grain_payload_proof_write_opens"] += 1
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
    (sys.addaudithook if _audit_hook is None else _audit_hook)(guard)
    return counters, trace
