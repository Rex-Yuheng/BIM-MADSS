"""Original-installer pre-Owner pool bootstrap; same importer writer/native APIs.

No application, service or project Store is constructed. Creation, exact import
and read-only recovery are distinct explicit actions. A partial result remains
owned/recoverable; no deletion, automatic retry or scientific admission occurs.
"""
from contextlib import ExitStack
from pathlib import Path
from types import SimpleNamespace
import os
import msvcrt

from .batch_contract import canonical, document, need, sha, from_legacy
from .shared_pool import PoolReader, PoolWriter
from .owner_lifetime import SharedPoolLifetime, _object
from .original_custody import _ref, _key, _pin, ROOT_SELECTION_PIN

SCHEMA = "mas-original-installer-shared-evidence-bootstrap/1.0"


def _exact(read_original, ref):
    need(type(ref) is dict and set(ref) == {"path", "bytes", "sha256"}
         and Path(ref["path"]).is_absolute() and '..' not in Path(ref["path"]).parts,
         "POOL_BOOTSTRAP_EXACT_ORIGINAL_INPUT_REF_REQUIRED")
    raw = read_original(ref)
    need(type(raw) is bytes and len(raw) == ref["bytes"] and sha(raw) == ref["sha256"], "POOL_BOOTSTRAP_INPUT_BYTES_CHANGED")
    return raw


def _selected(effect, read_original):
    need(type(effect) is dict and set(effect) == {"schema_version", "operation_id", "config", "selection_ref", "vector_ref",
         "finite_members", "commands", "owner_policy_ref", "parent_native_object", "native_source_ref"}
         and effect["schema_version"] == SCHEMA, "POOL_BOOTSTRAP_EXACT_SELECTED_EFFECT_REQUIRED")
    selection_raw = _exact(read_original, effect["selection_ref"])
    need((len(selection_raw), sha(selection_raw)) == ROOT_SELECTION_PIN, "POOL_BOOTSTRAP_ORIGINAL_ROOT_SELECTION_REQUIRED")
    selection = document(selection_raw)["selected_custody_contract"]
    vector_raw = _exact(read_original, effect["vector_ref"])
    required_vector = selection["original_logical_byte_vector_ref"]
    need(len(vector_raw) == required_vector["bytes"] and sha(vector_raw) == required_vector["sha256"], "POOL_BOOTSTRAP_ORIGINAL_VECTOR_CHANGED")
    vector = document(vector_raw)
    expected = {_key(_ref(row["logical_ref"])): row for row in vector["rows"]}
    need(len(expected) == vector["count"] and type(effect["finite_members"]) is dict
         and set(effect["finite_members"]) == set(selection["allowed_gate_kinds"]), "POOL_BOOTSTRAP_FINITE_SCOPES_REQUIRED")
    actual = {}
    for kind, rows in effect["finite_members"].items():
        for row in rows:
            need(type(row) is dict and set(row) == {"logical_ref", "kind", "locator"}, "POOL_BOOTSTRAP_CLOSED_LOCATOR_REQUIRED")
            key = _key(_ref(row["logical_ref"]))
            need(key in expected and key not in actual and expected[key]["scope"] == kind, "POOL_BOOTSTRAP_FINITE_VECTOR_CHANGED")
            wanted = "package_control" if expected[key]["kind"] == "package_control" else "record_member"
            keys = ({"producer_domain", "package_id", "package_version", "member_sha256"} if wanted == "package_control" else
                    {"producer_domain", "source_schema_version", "permanent_id", "record_version", "member_sha256"})
            need(row["kind"] == wanted and set(row["locator"]) == keys and row["locator"]["member_sha256"] == key[2],
                 "POOL_BOOTSTRAP_MEMBER_OR_CONTROL_LOCATOR_CHANGED")
            actual[key] = row
    need(set(actual) == set(expected), "POOL_BOOTSTRAP_FINITE_VECTOR_INCOMPLETE")
    need(type(effect["commands"]) is list and effect["commands"]
         and len({row["request_id"] for row in effect["commands"]}) == len(effect["commands"]), "POOL_BOOTSTRAP_STABLE_REQUESTS_REQUIRED")
    root = Path(effect["config"]["data_root"])
    need(root.is_absolute() and '..' not in root.parts and root != root.parent, "POOL_BOOTSTRAP_EXPLICIT_INSTALLER_ROOT_REQUIRED")
    return actual


def _prepared(effect, read_original, replay_original):
    from material_pipeline_integration_r1.user_data_packages_r1 import parse_command, parse_package
    policy = document(_exact(read_original, effect["owner_policy_ref"]))
    # Reuse the original static validation function before any DB/Owner exists.
    # Its source/provenance scope remains transport-only/incomplete.
    context = SimpleNamespace(authority=SimpleNamespace(policy=policy), binding={"allowed_batch_sources": []},
                              replay=lambda *args: replay_original(), custody=SimpleNamespace(replay=replay_original))
    def validate(manifest, records, reviews, *, read_attachment):
        return SharedPoolLifetime.validate_static(context, manifest, records, reviews, read_attachment=read_attachment)
    result = []
    for row in effect["commands"]:
        replay_original()
        raw = _exact(read_original, row["command_ref"])
        command = parse_command(raw)
        need(command["request_id"] == row["request_id"] and command["mode_id"] == "material_mode", "POOL_BOOTSTRAP_REQUEST_MODE_CHANGED")
        parsed = parse_package(command)
        package = from_legacy(parsed, validate_static=validate)
        result.append((row["request_id"], sha(canonical(command)), package))
    return result


class _InstallerNative:
    def __init__(self, *, effect, native, lock_type, broker, replay_original, create):
        self.effect, self.native, self.broker, self.replay_original = effect, native, broker, replay_original
        self.root = Path(effect["config"]["data_root"])
        self.resources, self.handle, self.closed = ExitStack(), None, False
        try:
            self.resources.enter_context(broker.file_lease())
            self.parent = native.HeldDirectory(self.root.parent)
            self.resources.callback(self.parent.close)
            need(_object(self.parent.native_identity) == effect["parent_native_object"], "POOL_BOOTSTRAP_PARENT_NATIVE_CHANGED")
            replay_original()
            self.resources.enter_context(broker.file_lease())
            self.directory = (native.make_directory_new(self.root, [self.parent]) if create else native.HeldDirectory(self.root))
            self.resources.callback(self.directory.close)
            self.lock_ref = {"relative_path": "supervisor.lock", "bytes": 1, "sha256": sha(b"0")}
            lock_path = self.root / "supervisor.lock"
            if create:
                # Seal this newly created artifact through the same retained FD.
                with ExitStack() as opened:
                    opened.enter_context(broker.file_lease())
                    held = native.HeldFile(lock_path, {"bytes": 1, "sha256": sha(b"0")}, create=True)
                    opened.callback(held.close)
                    need(os.write(held.fd, b"0") == 1, "POOL_BOOTSTRAP_LOCK_WRITE_INCOMPLETE")
                    os.fsync(held.fd)
                    held.identity = native.original_stat(os.fstat(held.fd))
                    held.native_identity = native._information(msvcrt.get_osfhandle(held.fd))
                    held.sealed = True
                    held.replay()
            else:
                with ExitStack() as opened:
                    opened.enter_context(broker.file_lease())
                    held = native.HeldFile(lock_path, {"bytes": 1, "sha256": sha(b"0")}, create=False)
                    opened.callback(held.close)
                    held.replay()
            self.resources.enter_context(broker.file_lease())
            self.lock = lock_type(self.root)
            need(self.lock.acquire(), "POOL_BOOTSTRAP_ORIGINAL_IMPORTER_LOCK_BUSY")
            self.resources.callback(self.lock.close)
            self.lock_object = _object(native._information(msvcrt.get_osfhandle(self.lock.stream.fileno())))
            self.replay()
        except BaseException:
            self.resources.close()
            raise

    def replay(self):
        need(not self.closed, "POOL_BOOTSTRAP_NATIVE_CLOSED")
        self.replay_original()
        self.parent.replay();self.directory.replay()
        stream = self.lock.stream
        need(stream is not None and not stream.closed, "POOL_BOOTSTRAP_ORIGINAL_LOCK_CLOSED")
        actual = _object(self.native._information(msvcrt.get_osfhandle(stream.fileno())))
        need(actual == self.lock_object and actual["nlink"] == 1 and
             _object(self.native._named_information(self.lock.path)) == actual, "POOL_BOOTSTRAP_LOCK_NATIVE_CHANGED")
        stream.seek(0)
        need(stream.read(2) == b"0", "POOL_BOOTSTRAP_NONEMPTY_LOCK_BYTES_CHANGED")
        if self.handle is not None:
            need(_object(self.native._information(self.handle)) == self.database_object and
                 _object(self.native._named_information(self.database)) == self.database_object,
                 "POOL_BOOTSTRAP_DATABASE_NATIVE_CHANGED")

    def bind_database(self, *, create=False):
        self.database = self.root / self.effect["config"]["database_name"]
        self.resources.enter_context(self.broker.file_lease())
        self.handle = self.native._open_handle(self.database, share=3, create=create)
        self.resources.callback(self.native._close_handle, self.handle)
        self.database_object = _object(self.native._information(self.handle))
        self.database_created = create
        need(self.database_object["nlink"] == 1, "POOL_BOOTSTRAP_SINGLE_DATABASE_LINK_REQUIRED")
        self.replay()

    def binding(self):
        return {"directory_object": _object(self.directory.native_identity), "database_object": self.database_object,
                "importer_lock_object": self.lock_object, "importer_lock_ref": self.lock_ref}

    def close(self):
        try:
            try: self.replay()
            finally: self.resources.close()
        finally:
            self.closed = True


def _check_records(reader, members):
    for key, row in members.items():
        if row["kind"] == "package_control":
            raw = reader.get_package_attachment(**row["locator"])
        else:
            ref = reader.source_record_ref(**row["locator"])
            need(reader.get_validity(ref)["status"] == "active", "POOL_BOOTSTRAP_REVOKED_ORIGINAL_RECORD")
            raw = reader.get_member(ref, row["locator"]["member_sha256"])
        _pin(raw, row["logical_ref"])


def bootstrap_qualified_original_pool(effect, *, read_original, replay_original, native, lock_type, broker, action):
    """Owning actor port: create_new, recover_read_only or explicit resume.

    Production uses bootstrap_from_original_installer below. Injected ports here
    support qualified original actor composition and retained isolated fixtures.
    """
    need(action in ("create_new", "recover_read_only", "resume"), "POOL_BOOTSTRAP_EXPLICIT_ACTION_REQUIRED")
    replay_original()
    members = _selected(effect, read_original)
    effect_hash, config_hash = sha(canonical(effect)), sha(canonical(effect["config"]))
    prepared = _prepared(effect, read_original, replay_original) if action == "create_new" else None
    if prepared is not None:
        supplied = {(document(meta)["bytes"], document(meta)["sha256"]) for _, _, package in prepared for meta, _ in package.members}
        need(supplied == {(key[1], key[2]) for key in members}, "POOL_BOOTSTRAP_ARCHIVE_CLOSURE_DIFFERS_FROM_ISSUED_VECTOR")
    with ExitStack() as resources:
        custody = _InstallerNative(effect=effect, native=native, lock_type=lock_type, broker=broker,
                                   replay_original=replay_original, create=action == "create_new")
        resources.callback(custody.close)
        def authorize(operation, pool_id):
            need(pool_id == effect["config"]["pool_id"], "POOL_BOOTSTRAP_POOL_ID_CHANGED")
            custody.replay()
            if operation == "initialize_original_native_created_empty_schema":
                need(custody.database_created and os.stat(custody.database).st_size == 0,
                     "POOL_BOOTSTRAP_ORIGINAL_NATIVE_EMPTY_DATABASE_REQUIRED")
        if action == "create_new":
            custody.bind_database(create=True)
            writer = broker.writer_call(PoolWriter, effect["config"], shared_broker=broker, authorize=authorize,
                                        create=True, native_created_empty=True)
            resources.callback(broker.writer_call, writer.close)
            creator = broker.writer_call(writer.record_installer_bootstrap, operation_id=effect["operation_id"],
                effect_sha256=effect_hash, config_sha256=config_hash, native_binding=custody.binding())
        else:
            custody.bind_database()
            reader = PoolReader(effect["config"], mode_id="material_mode")
            resources.callback(reader.close)
            creator = reader.recover_installer_bootstrap(effect["operation_id"])
            need(creator is not None and creator["effect_sha256"] == effect_hash and creator["config_sha256"] == config_hash
                 and creator["native"] == custody.binding(), "POOL_BOOTSTRAP_CREATOR_OR_NATIVE_PROVENANCE_UNAVAILABLE")
            receipts = [reader.recover_import(row["request_id"]) for row in effect["commands"]]
            if action == "recover_read_only":
                complete = all(receipt is not None for receipt in receipts)
                if complete: _check_records(reader, members)
                custody.replay()
                return {"status": "complete" if complete else "created_imports_partial", "creator": creator,
                        "import_receipts": receipts, "config": effect["config"], "native": custody.binding(),
                        "read_only_recovery": True, "project_Store_opened": False, "scientific_admission_created": False}
            prepared = _prepared(effect, read_original, replay_original)
            writer = broker.writer_call(PoolWriter, effect["config"], shared_broker=broker, authorize=authorize, create=False)
            resources.callback(broker.writer_call, writer.close)
        receipts = [broker.writer_call(writer.import_package, request_id, package, original_request_sha256=request_hash)
                    for request_id, request_hash, package in prepared]
        reader = PoolReader(effect["config"], mode_id="material_mode")
        resources.callback(reader.close)
        _check_records(reader, members)
        custody.replay()
        return {"status": "complete", "creator": creator, "import_receipts": receipts,
                "config": effect["config"], "native": custody.binding(), "read_only_recovery": False,
                "project_Store_opened": False, "scientific_admission_created": False}


def bootstrap_from_original_installer(engine, *, effect_ref, broker, action):
    """Call inside the existing qualified original installer lifetime/descriptor.

    The original write-profile explicitly selects this finite bootstrap effect.
    No boolean, standalone schema or caller-selected path supplies permission.
    """
    engine._stable_require_original_lock()
    selected = engine._STABLE["documents"]["write_profile"].get("shared_evidence_pool_bootstrap_ref")
    need(selected == effect_ref, "POOL_BOOTSTRAP_NOT_SELECTED_BY_ORIGINAL_INSTALLER")
    def read(ref):
        return engine.exact(Path(ref["path"]), ref["bytes"], ref["sha256"])
    raw = _exact(read, effect_ref)
    effect = document(raw)
    need(effect["operation_id"] == engine._STABLE["descriptor"]["operation_id"], "POOL_BOOTSTRAP_ORIGINAL_OPERATION_CHANGED")
    native_raw = _exact(read, effect["native_source_ref"])
    native = engine._whole_module(native_raw, effect["native_source_ref"]["path"], '_original_installer_pool_native')
    with ExitStack() as retained:
        snapshots = {}
        def held_read(ref):
            key = (ref["path"], ref["bytes"], ref["sha256"])
            if key not in snapshots:
                held = native.HeldFile(Path(ref["path"]), {"bytes": ref["bytes"], "sha256": ref["sha256"]}, create=False)
                retained.callback(held.close)
                snapshots[key] = (held, held.read_metadata(ref["bytes"]))
            snapshots[key][0].replay(hash_bytes=False)
            return snapshots[key][1]
        need(held_read(effect_ref) == raw and held_read(effect["native_source_ref"]) == native_raw,
             "POOL_BOOTSTRAP_RETAINED_SOURCE_CHANGED")
        return bootstrap_qualified_original_pool(effect, read_original=held_read, replay_original=engine._stable_require_original_lock,
            native=native, lock_type=engine._whole_lifetime_lock, broker=broker, action=action)


def execute_bootstrap_only(engine, binding, *, effect_ref, action):
    """Executable original-installer entry before final product Source admission.

    A dedicated qualified operation/descriptor selects the bootstrap effect in
    its write profile. Existing validation, safe-point proof and Supervisor lock
    are reused. The normal product execute_once/commit path is never called.
    """
    from material_pipeline_r1.resources import SharedResourceBroker
    engine.validate_ready(binding)
    engine._WHOLE = engine._whole_begin(binding)
    lock = engine._whole_lifetime_lock(Path(binding["workspace_root"]) / engine.RUNTIME / "standalone_r1/runtime")
    need(lock.acquire(), "POOL_BOOTSTRAP_ORIGINAL_SUPERVISOR_LOCK_BUSY")
    engine._STABLE_LIFETIME_LOCK = lock
    engine._WHOLE["original_lifetime_lock_acquired"] = True
    error, result = None, None
    try:
        engine._stable_require_original_lock()
        engine._stable_adapter._nc72_preinstall_values(engine._STABLE)
        with ExitStack() as resources:
            broker = SharedResourceBroker()
            resources.callback(broker.close)
            result = bootstrap_from_original_installer(engine, effect_ref=effect_ref, broker=broker, action=action)
        engine._WHOLE["state"] = "POOL_BOOTSTRAP_ONLY_NO_PRODUCT_WRITES"
    except BaseException as caught:
        error = caught
    finally:
        try:
            lock.close()
            engine._WHOLE["original_lifetime_lock_normal_closed"] = True
        except BaseException as caught:
            engine._WHOLE["lifetime_lock_release_outcome"] = "UNKNOWN_CLOSE_RAISED"
            if error is None:
                error = caught
        engine._STABLE_LIFETIME_LOCK = None
    if error is not None:
        raise error
    return {**result, "original_supervisor_lock_normal_closed": True, "product_installation_committed": False,
            "product_writes": 0, "Owner_Store_Host_service_actions": 0}
