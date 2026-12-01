"""Exact current Root permission for mechanical portable preparation only.

This is an original-Owner port, never an authority provider or a Store.  Root
documents are read through the existing admitted Root projection.  The source
receiver and the finite output namespace have separate, explicit custody.
"""
from contextlib import contextmanager
import copy
import hashlib
import importlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import stat
import sys
import threading

from material_pipeline_r1.contracts import FileRef, document

RUNTIME = ".bounded/mas_product_integrated_closure_r1/product_runtime_r1"
ROW_KEY = "accepted_portable_preparations"
ROW_FIELDS = frozenset(("schema_version", "preparation_id", "owner_scope", "component_instance_id", "current_binding",
                        "selection_ref", "allowed_actions", "purpose", "fixture_only", "scientific_execution"))
SELECTION_FIELDS = frozenset(("schema_version", "preparation_id", "manifest_ref", "catalogue_ref", "catalogue_route_ref",
    "core_ref", "code_closure_ref", "receiver_custody_ref", "owned_namespace_ref", "exact_origin_permissions_ref",
    "limits", "fixture_only", "scientific_execution"))
LIMIT_FIELDS = frozenset(("manifest_bytes", "member_bytes", "total_bytes", "member_count", "retained_spool_bytes",
                         "maximum_origin_borrows", "raw_reservation_bytes"))
CORE_PATH = RUNTIME + "/mas/material_portable_adapter_r1/shared_core/portable_package.py"
CORE_PIN = {"bytes": 28506, "sha256": "6c4d7dc4bd47af5f9c582a755150df36204cd75a43b3f6f12348f8cda1b7afce"}
CODE_PATHS = tuple(RUNTIME + "/" + p for p in (
    "mas/material_portable_adapter_r1/__init__.py", "mas/material_portable_adapter_r1/__main__.py",
    "mas/material_portable_adapter_r1/adapter.py", "mas/material_portable_adapter_r1/shared_core/__init__.py",
    "mas/material_portable_adapter_r1/shared_core/portable_package.py",
    "mas/material_pipeline_integration_r1/portable_owner_binding_r1.py",
    "mas/material_pipeline_integration_r1/portable_preparation_bridge_r1.py",
    "mas/material_pipeline_integration_r1/portable_io_guard_r1.py",
    "mas/material_pipeline_integration_r1/compose.py", "mas/material_pipeline_integration_r1/service.py",
    "mas/material_pipeline_integration_r1/transport.py", "mas/material_pipeline_integration_r1/api.py",
    "mas/material_pipeline_integration_r1/runner.py", "mas/material_pipeline_integration_r1/grain_io_guard_r1.py",
    "consumer_assets_r1/business-http-adapter.mjs", "mas/material_pipeline_r1/contracts.py",
    "mas/material_pipeline_r1/resources.py", "mas/material_pipeline_r1/cache.py", "mas/material_pipeline_r1/custody.py"))
EXECUTED_MODULES = {
    "material_pipeline_integration_r1.portable_owner_binding_r1": "material_pipeline_integration_r1/portable_owner_binding_r1.py",
    "material_pipeline_integration_r1.portable_preparation_bridge_r1": "material_pipeline_integration_r1/portable_preparation_bridge_r1.py",
    "material_pipeline_integration_r1.portable_io_guard_r1": "material_pipeline_integration_r1/portable_io_guard_r1.py",
    "material_portable_adapter_r1": "material_portable_adapter_r1/__init__.py",
    "material_portable_adapter_r1.adapter": "material_portable_adapter_r1/adapter.py",
    "material_portable_adapter_r1.shared_core": "material_portable_adapter_r1/shared_core/__init__.py",
    "material_portable_adapter_r1.shared_core.portable_package": "material_portable_adapter_r1/shared_core/portable_package.py",
    **{"material_pipeline_r1." + name: "material_pipeline_r1/" + name + ".py"
       for name in ("contracts", "resources", "cache", "custody")},
}
_KEY = object()


def need(ok, reason):
    if not ok:
        raise ValueError(reason)


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False).encode("utf-8")


def closed(value, keys, reason):
    need(type(value) is dict and set(value) == set(keys), reason)
    return value


def reference(value):
    closed(value, ("path", "bytes", "sha256"), "PORTABLE_EXACT_FILE_REF_REQUIRED")
    return FileRef(**value).record()


def relative(value):
    need(type(value) is str and value and ":" not in value and "\\" not in value and not value.startswith("/")
         and all(p not in ("", ".", "..") for p in value.split("/")), "PORTABLE_CLOSED_RELATIVE_PATH_REQUIRED")
    need(not any(p.lower().endswith((".sqlite", ".sqlite3", ".db", "-wal", "-shm", "-journal"))
                 for p in value.split("/")), "PORTABLE_DATABASE_PATH_REFUSED")
    return value


def native(path):
    value = os.path.abspath(path)
    if os.name == "nt" and not value.startswith("\\\\?\\"):
        value = "\\\\?\\UNC\\" + value[2:] if value.startswith("\\\\") else "\\\\?\\" + value
    return Path(value)


def guarded(path, *, missing=False):
    path = native(path)
    for parent in (*reversed(path.parents), path):
        try:
            info = parent.lstat()
        except FileNotFoundError:
            need(missing, "PORTABLE_SELECTED_PATH_MISSING")
            continue
        need(not stat.S_ISLNK(info.st_mode) and not getattr(info, "st_file_attributes", 0) & 0x400,
             "PORTABLE_REPARSE_REFUSED")
    return path


def fingerprint(info):
    return info.st_dev, info.st_ino, info.st_nlink, info.st_size, info.st_mtime_ns


def identity(value, size=None, *, directory=False):
    need(type(value) is list and len(value) == (3 if directory else 5)
         and all(type(n) is int for n in value) and value[0] > 0 and value[1] > 0,
         "PORTABLE_EXACT_NATIVE_IDENTITY_REQUIRED")
    if not directory:
        need(value[2] == 1 and value[3] == size, "PORTABLE_SINGLE_LINK_NATIVE_PIN_REQUIRED")
    return tuple(value)


class PortableMechanicalPermit:
    """One captured finite I/O window; worker performs no Owner/Store call."""
    def __init__(self, binding, *, outputs, renames, directories, receiver_checks=(), spool_path=None, _key=None):
        need(_key is _KEY, "PORTABLE_ORIGINAL_OWNER_PERMIT_REQUIRED")
        self._binding = binding
        self._outputs, self._renames = outputs, renames
        self._directories, self._receiver_checks = frozenset(directories), tuple(receiver_checks)
        self.spool_path = spool_path
        self._entered, self._active = False, False
        self._opened, self._renamed = set(), set()

    def _mechanical_replay(self):
        binding = self._binding
        need(not binding._closed and binding.shared_broker._closed is False, "PORTABLE_CAPTURED_SCOPE_RELEASED")
        need(threading.get_ident() == binding._thread or threading.current_thread() in binding.shared_broker._threads,
             "PORTABLE_SAME_OWNER_OR_SHARED_WORKER_REQUIRED")
        from new_model_multiwall_r1 import guard
        need(binding._archive_state is not None and guard._STATE is binding._archive_state,
             "PORTABLE_ORIGINAL_GUARD_STATE_CHANGED")
        binding._namespace_replay()

    def _receiver_replay(self):
        if not self._receiver_checks:
            return
        binding = self._binding
        need(fingerprint(guarded(binding.input_root).stat()) == tuple(binding.receiver["receiver_native_identity"]),
             "PORTABLE_RECEIVER_ROOT_IDENTITY_CHANGED")
        for path, expected in self._receiver_checks:
            current = guarded(path).stat()
            need(stat.S_ISREG(current.st_mode) and fingerprint(current) == expected,
                 "PORTABLE_ROOT_RECEIVER_NATIVE_IDENTITY_CHANGED")

    @contextmanager
    def worker_window(self):
        from .portable_io_guard_r1 import owned_window
        need(not self._entered, "PORTABLE_MECHANICAL_PERMIT_ALREADY_CONSUMED")
        self._mechanical_replay()
        self._receiver_replay()
        self._entered = self._active = True
        try:
            with owned_window(self):
                yield
            self._mechanical_replay()
            self._receiver_replay()
        finally:
            self._active = False


class RootPortablePackageOwnerBinding:
    fixture_only = False

    def __init__(self, *, original_owner, pipeline_service, selection_ref, _key=None):
        need(_key is _KEY, "PORTABLE_GENUINE_FACTORY_REQUIRED")
        from eight_agent_runtime_r1.service import AgentRunOwnerService
        from .service import MaterialPipelineOwnerService
        from .admission import MaterialPipelineAdmission
        from material_pipeline_r1.resources import SharedResourceBroker
        need(type(original_owner) is AgentRunOwnerService and type(pipeline_service) is MaterialPipelineOwnerService
             and pipeline_service.fixture_only is False and pipeline_service.original is original_owner
             and type(pipeline_service.pipeline_authority) is MaterialPipelineAdmission
             and pipeline_service.pipeline_authority.fixture_only is False
             and pipeline_service.pipeline_authority.original is original_owner.authority
             and type(pipeline_service.shared_broker) is SharedResourceBroker,
             "PORTABLE_GENUINE_EXISTING_OWNER_SERVICE_ADMISSION_BROKER_REQUIRED")
        self.original_owner, self.pipeline_service = original_owner, pipeline_service
        self.authority, self.shared_broker = pipeline_service.pipeline_authority, pipeline_service.shared_broker
        self.selection_ref = reference(selection_ref)
        self._thread, self._closed, self._sequence = threading.get_ident(), False, 0
        self._prepared_authorized = False
        self.root = guarded(self.authority.root)
        self._root_identity = fingerprint(self.root.stat())[:3]
        self.row = self._selected_row()
        self.preparation_id = self.row["preparation_id"]
        self.selected = self._root_document(self.selection_ref)
        closed(self.selected, SELECTION_FIELDS, "PORTABLE_CLOSED_SELECTION_REQUIRED")
        need(self.selected["schema_version"] == "mas-portable-package-selected-preparation/1.0"
             and self.selected["preparation_id"] == self.preparation_id
             and self.selected["fixture_only"] is False and self.selected["scientific_execution"] is False,
             "PORTABLE_SELECTED_TRANSPORT_ONLY_REQUIRED")
        limits = closed(self.selected["limits"], LIMIT_FIELDS, "PORTABLE_CLOSED_LIMITS_REQUIRED")
        need(all(type(n) is int and n > 0 for n in limits.values())
             and limits["raw_reservation_bytes"] <= min(64 * 1024**2, self.shared_broker.limits.raw_cache_bytes)
             and self.shared_broker.limits.workers <= 2 and self.shared_broker.limits.queue <= 4
             and self.shared_broker.limits.writers == 1, "PORTABLE_SHARED_RESOURCE_LIMITS_REQUIRED")
        self.receiver = self._root_document(self.selected["receiver_custody_ref"])
        self.namespace = self._root_document(self.selected["owned_namespace_ref"])
        self.permissions = self._root_document(self.selected["exact_origin_permissions_ref"])
        self._validate_namespaces()
        from new_model_multiwall_r1 import guard
        self._archive_state = guard._STATE
        need(self._archive_state is not None, "PORTABLE_ORIGINAL_GUARD_REQUIRED")
        self.assert_current()

    def _root_document(self, ref):
        return copy.deepcopy(self.authority._grain_root_document(reference(ref)))

    def _selected_row(self):
        self.pipeline_service._serial()
        self.original_owner._serial()
        rows = self.authority.policy.get(ROW_KEY)
        need(type(rows) is list, "PORTABLE_CURRENT_ROOT_ROW_UNBOUND")
        selected = [row for row in rows if type(row) is dict and row.get("selection_ref") == self.selection_ref]
        need(len(selected) == 1, "PORTABLE_CURRENT_ROOT_ROW_UNBOUND_OR_AMBIGUOUS")
        row = closed(selected[0], ROW_FIELDS, "PORTABLE_EXACT_OWNER_ROW_REQUIRED")
        need(row["schema_version"] == "mas-original-portable-preparation-owner-binding/1.0"
             and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,127}", row["preparation_id"])
             and row["purpose"] == "mechanical_immutable_transport_preparation"
             and row["fixture_only"] is False and row["scientific_execution"] is False
             and row["allowed_actions"] == ["prepare", "verify_origin", "release"]
             and row["current_binding"] == self.authority.policy["current_binding"], "PORTABLE_CURRENT_TRANSPORT_PERMISSION_REQUIRED")
        need(type(row["owner_scope"]) is dict and row["owner_scope"].get("mode_id") == "material_mode",
             "PORTABLE_EXACT_MODE_SCOPE_REQUIRED")
        state = self.original_owner._wall_owner._walls.get(row["component_instance_id"])
        need(state is not None and state._entry.project["scope"] == row["owner_scope"], "PORTABLE_EXISTING_ENTRY_SCOPE_REQUIRED")
        state._entry._same_original_store()
        need(not hasattr(self, "_entry") or self._entry is state._entry, "PORTABLE_ORIGINAL_ENTRY_OBJECT_CHANGED")
        self._entry = state._entry
        return copy.deepcopy(row)

    def _source(self, ref):
        ref = reference(ref)
        rows = [r for r in self.authority.policy["source_files"] if r["relative_path"] == ref["path"]]
        need(len(rows) == 1 and all(rows[0][k] == ref[k] for k in ("bytes", "sha256")), "PORTABLE_SOURCE_NOT_RETAINED")
        value = self.authority.sources.raw.get(ref["path"])
        need(type(value) is bytes and (len(value), hashlib.sha256(value).hexdigest()) == (ref["bytes"], ref["sha256"]),
             "PORTABLE_ORIGINAL_SOURCE_BYTES_CHANGED")
        return value

    def _code_closure(self):
        closure = self._root_document(self.selected["code_closure_ref"])
        closed(closure, ("source_qualification_ref", "qualified_MAS_source", "files"), "PORTABLE_CLOSED_CODE_CLOSURE_REQUIRED")
        current_ref = self.authority.policy.get("source_qualification_ref")
        need(type(current_ref) is dict and set(current_ref) == {"relative_path", "bytes", "sha256"}
             and closure["source_qualification_ref"] == {"path": current_ref["relative_path"],
                 "bytes": current_ref["bytes"], "sha256": current_ref["sha256"]},
             "PORTABLE_CURRENT_SOURCE_QUALIFICATION_REF_CHANGED")
        qualification = self._root_document(closure["source_qualification_ref"])
        source = closure["qualified_MAS_source"]
        need(qualification["qualified_MAS_source"] == source and source["clean"] is True and source["remote_count"] == 0,
             "PORTABLE_QUALIFIED_IMPLEMENTATION_REQUIRED")
        refs = [reference(r) for r in closure["files"]]
        need(len(refs) == len({r["path"] for r in refs}) and set(CODE_PATHS) <= {r["path"] for r in refs},
             "PORTABLE_COMPLETE_EXECUTION_CLOSURE_REQUIRED")
        for ref in refs:
            self._source(ref)
        core = reference(self.selected["core_ref"])
        need(core["path"] == CORE_PATH and {k: core[k] for k in CORE_PIN} == CORE_PIN and core in refs,
             "PORTABLE_EXACT_SHARED_CORE_SOURCE_REQUIRED")
        for name, path in EXECUTED_MODULES.items():
            # Only fixed implementation imports, never package-provided code.
            module = importlib.import_module(name)
            expected = RUNTIME + "/mas/" + path
            need(native(module.__file__) == native(self.root / expected),
                 "PORTABLE_EXECUTING_MODULE_NATIVE_ORIGIN_CHANGED:" + name)

    def _validate_namespaces(self):
        mode = self.row["owner_scope"]["mode_id"]
        receiver = closed(self.receiver, ("schema_version", "preparation_id", "mode_id", "receiver_relative_to_MAS",
            "receiver_native_identity", "members", "fixture_only"), "PORTABLE_CLOSED_RECEIVER_CUSTODY_REQUIRED")
        ns = closed(self.namespace, ("schema_version", "preparation_id", "mode_id", "freeze_relative_to_MAS",
            "spool_relative_to_MAS", "parent_native_identities", "maximum_preparations", "overwrite_append_delete_allowed",
            "fixture_only"), "PORTABLE_CLOSED_OWNED_NAMESPACE_REQUIRED")
        for value, schema in ((receiver, "mas-portable-local-receiver-custody/1.0"), (ns, "mas-portable-owned-freeze-spool/1.0")):
            need(value["schema_version"] == schema and value["preparation_id"] == self.preparation_id
                 and value["mode_id"] == mode and value["fixture_only"] is False, "PORTABLE_NAMESPACE_SCOPE_CHANGED")
        need(type(ns["maximum_preparations"]) is int and ns["maximum_preparations"] == 1
             and ns["overwrite_append_delete_allowed"] is False, "PORTABLE_CREATE_ONLY_NAMESPACE_REQUIRED")
        self.input_root = self.root / relative(receiver["receiver_relative_to_MAS"])
        self.frozen_root = self.root / relative(ns["freeze_relative_to_MAS"])
        self.spool_root = self.root / relative(ns["spool_relative_to_MAS"])
        need(all(path.is_relative_to(self.root) and path != self.root for path in (self.input_root, self.frozen_root, self.spool_root))
             and not any(a.is_relative_to(b) for a, b in ((self.input_root, self.frozen_root), (self.frozen_root, self.input_root),
                 (self.spool_root, self.input_root), (self.input_root, self.spool_root), (self.spool_root, self.frozen_root),
                 (self.frozen_root, self.spool_root))), "PORTABLE_THREE_DISJOINT_LOCAL_NAMESPACES_REQUIRED")
        # These are mechanical quarantine namespaces, never admitted releases or mutable business inputs.
        need(all(not str(path.relative_to(self.root)).replace("\\", "/").startswith((
                 "authority/construction_release_projections/", "authority/construction_release_admissions/"))
                 for path in (self.frozen_root, self.spool_root)), "PORTABLE_PREPARATION_IS_NOT_RELEASE_PROMOTION")
        self._parents = []
        for row in ns["parent_native_identities"]:
            closed(row, ("relative_path", "native_identity"), "PORTABLE_EXACT_NAMESPACE_PARENT_REQUIRED")
            self._parents.append((self.root / relative(row["relative_path"]), identity(row["native_identity"], directory=True)))
        need(len({p for p, _ in self._parents}) == len(self._parents)
             and all(root.parent in {p for p, _ in self._parents} for root in (self.frozen_root, self.spool_root)),
             "PORTABLE_EXPLICIT_EXISTING_OUTPUT_PARENTS_REQUIRED")
        self._receiver_checks = []
        for row in receiver["members"]:
            closed(row, ("relative_path", "bytes", "sha256", "native_identity"), "PORTABLE_CLOSED_RECEIVER_MEMBER_REQUIRED")
            pin = reference({"path": relative(row["relative_path"]), "bytes": row["bytes"], "sha256": row["sha256"]})
            self._receiver_checks.append((self.input_root / pin["path"], identity(row["native_identity"], pin["bytes"])))
        need(len(self._receiver_checks) == len({p for p, _ in self._receiver_checks}), "PORTABLE_DUPLICATE_RECEIVER_MEMBER")
        self._namespace_replay()
        need(fingerprint(guarded(self.input_root).stat()) == identity(receiver["receiver_native_identity"],
             receiver["receiver_native_identity"][3]), "PORTABLE_RECEIVER_ROOT_IDENTITY_CHANGED")
        perms = closed(self.permissions, ("schema_version", "preparation_id", "manifest_ref", "allowed_origins", "purpose",
            "fixture_only", "scientific_execution"), "PORTABLE_CLOSED_ORIGIN_PERMISSION_REQUIRED")
        need(perms["schema_version"] == "mas-portable-exact-origin-permissions/1.0"
             and perms["preparation_id"] == self.preparation_id and perms["manifest_ref"] == self.selected["manifest_ref"]
             and perms["purpose"] == "mechanical_transport_metadata_only" and perms["fixture_only"] is False
             and perms["scientific_execution"] is False and type(perms["allowed_origins"]) is list
             and len(perms["allowed_origins"]) == len({canonical(r) for r in perms["allowed_origins"]}),
             "PORTABLE_INDEPENDENT_ORIGIN_SCOPE_REQUIRED")

    def _namespace_replay(self):
        need(fingerprint(guarded(self.root).stat())[:3] == self._root_identity, "PORTABLE_CANONICAL_ROOT_IDENTITY_CHANGED")
        for path, expected in self._parents:
            need(guarded(path).is_dir() and fingerprint(path.stat())[:3] == expected,
                 "PORTABLE_OWNED_PARENT_IDENTITY_CHANGED")

    def assert_current(self):
        need(not self._closed and threading.current_thread() is threading.main_thread()
             and threading.get_ident() == self._thread, "PORTABLE_ORIGINAL_OWNER_SERIAL_THREAD_REQUIRED")
        need(self.pipeline_service.original is self.original_owner and self.pipeline_service.shared_broker is self.shared_broker
             and self.pipeline_service.pipeline_authority is self.authority
             and self.original_owner.authority is self.authority.original
             and self.shared_broker._closed is False and self._selected_row() == self.row,
             "PORTABLE_CURRENT_OWNER_BROKER_OR_ROW_CHANGED")
        self.authority.replay()
        need(self._root_document(self.selection_ref) == self.selected, "PORTABLE_SELECTED_ROOT_DOCUMENT_CHANGED")
        for name, value in (("receiver_custody_ref", self.receiver), ("owned_namespace_ref", self.namespace),
                            ("exact_origin_permissions_ref", self.permissions)):
            need(self._root_document(self.selected[name]) == value, "PORTABLE_ROOT_CUSTODY_PERMISSION_CHANGED")
        self._namespace_replay()
        self._source(self.selected["catalogue_ref"])
        self._source(self.selected["catalogue_route_ref"])
        self._code_closure()

    def exact_package_selection(self):
        from material_portable_adapter_r1.adapter import ExactPackageSelection
        value, limits = self.selected, self.selected["limits"]
        return ExactPackageSelection(hashlib.sha256(canonical(self.row)).hexdigest(),
            value["manifest_ref"]["bytes"], value["manifest_ref"]["sha256"], value["catalogue_ref"]["bytes"],
            value["catalogue_ref"]["sha256"], limits["manifest_bytes"], limits["member_bytes"], limits["total_bytes"],
            limits["member_count"], limits["retained_spool_bytes"], False)

    def authorize_prepare(self, *, selection, input_root, frozen_root, raw_reservation_bytes, selected_core_pin):
        self.assert_current()
        need(selection == self.exact_package_selection() and selection.fixture_only is False
             and native(input_root) == native(self.input_root) and native(frozen_root) == native(self.frozen_root)
             and raw_reservation_bytes == self.selected["limits"]["raw_reservation_bytes"]
             and selected_core_pin == CORE_PIN, "PORTABLE_EXACT_CAPTURED_PREPARATION_REQUIRED")
        need(not self._prepared_authorized and not os.path.lexists(self.frozen_root) and not os.path.lexists(self.spool_root),
             "PORTABLE_EXISTING_NAMESPACE_UNKNOWN_NO_RETRY")
        ref = reference(self.selected["manifest_ref"])
        need(ref["path"] == "package.json" and ref["bytes"] <= raw_reservation_bytes, "PORTABLE_EXACT_MANIFEST_REQUIRED")
        manifest_rows = [r for r in self.receiver["members"] if r["relative_path"] == "package.json"]
        need(len(manifest_rows) == 1 and all(manifest_rows[0][k] == ref[k] for k in ("bytes", "sha256"))
             and fingerprint(guarded(self.input_root / "package.json").stat()) == tuple(manifest_rows[0]["native_identity"]),
             "PORTABLE_ORIGINAL_RECEIVER_MANIFEST_NATIVE_IDENTITY_CHANGED")
        from material_pipeline_r1.custody import NativeOrigin, NativeReadLease
        # The selected reservation is an upper bound, not a claim on the whole
        # shared cache. NativeReadLease.read may hold chunks and their joined
        # bytes together; keep both charged until JSON decoding has returned.
        manifest_raw_bytes = 2 * ref["bytes"]
        need(manifest_raw_bytes <= raw_reservation_bytes, "PORTABLE_MANIFEST_EXCEEDS_RESERVED_RAW_WINDOW")
        with self.shared_broker.raw_bytes(manifest_raw_bytes):
            with NativeReadLease(NativeOrigin("Root-portable-local-manifest", FileRef(**ref), self.input_root / ref["path"]),
                                 self.shared_broker, {"opens": 0, "closes": 0, "bytes": 0, "verified_reads": 0}) as lease:
                manifest = document(lease.read())
        need(manifest.get("fixture_only") is False and manifest.get("mode_id") == self.row["owner_scope"]["mode_id"],
             "PORTABLE_PRODUCTION_CANNOT_CONSUME_FIXTURE_OR_OTHER_MODE")
        expected = {"package.json": (ref["bytes"], ref["sha256"])}
        outputs, renames = {}, {}
        for member in manifest["members"]:
            path = relative(member["path"])
            need(path not in expected and type(member["bytes"]) is int and member["bytes"] >= 0
                 and type(member["sha256"]) is str and re.fullmatch(r"[0-9a-f]{64}", member["sha256"]),
                 "PORTABLE_CLOSED_MEMBER_PLAN_REQUIRED")
            expected[path] = (member["bytes"], member["sha256"])
            partial = self.frozen_root / "objects" / (member["sha256"] + ".partial")
            target = self.frozen_root / "objects" / (member["sha256"] + ".raw")
            outputs[partial] = False
            renames[partial] = (target, member["bytes"], member["sha256"])
        actual = {r["relative_path"]: (r["bytes"], r["sha256"]) for r in self.receiver["members"]}
        need(actual == expected, "PORTABLE_ROOT_RECEIVER_CLOSED_MEMBERS_MISMATCH")
        self._prepared_authorized = True
        return PortableMechanicalPermit(self, outputs=outputs, renames=renames,
            directories=(self.frozen_root, self.frozen_root / "objects"), receiver_checks=self._receiver_checks, _key=_KEY)

    def authorize_origin(self, *, prepared, exact_origin, verified_spool_root):
        self.assert_current()
        need(getattr(prepared, "_owner_binding", None) is self and prepared.fixture_only is False
             and prepared.shared_broker is self.shared_broker and native(verified_spool_root) == native(self.spool_root),
             "PORTABLE_SAME_PREPARED_OWNER_AND_SPOOL_REQUIRED")
        closed(exact_origin, ("namespace", "record_identity", "original_ref"), "PORTABLE_CLOSED_EXACT_ORIGIN_REQUIRED")
        need(exact_origin in self.permissions["allowed_origins"], "PORTABLE_ORIGIN_OUTSIDE_ROOT_PERMISSION")
        origin = reference(exact_origin["original_ref"])
        need(self._sequence < self.selected["limits"]["maximum_origin_borrows"], "PORTABLE_ORIGIN_BORROW_QUOTA_EXHAUSTED")
        self._sequence += 1
        spool = self.spool_root / ("origin-%06d-%s.spool" % (self._sequence, origin["sha256"]))
        need(not os.path.lexists(spool), "PORTABLE_SPOOL_ALREADY_EXISTS_NO_RETRY")
        return PortableMechanicalPermit(self, outputs={spool: True}, renames={}, directories=(self.spool_root,),
                                        spool_path=spool, _key=_KEY)

    def close(self):
        need(threading.get_ident() == self._thread, "PORTABLE_ORIGINAL_OWNER_CLOSE_THREAD_REQUIRED")
        self._closed = True


def create_root_portable_owner_binding(*, original_owner, pipeline_service, selection_ref):
    return RootPortablePackageOwnerBinding(original_owner=original_owner, pipeline_service=pipeline_service,
                                          selection_ref=selection_ref, _key=_KEY)
