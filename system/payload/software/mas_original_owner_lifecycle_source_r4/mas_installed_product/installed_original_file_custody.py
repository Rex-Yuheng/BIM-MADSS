"""MAS-owned Source proposal: finite original-file custody, without installation grants.

This module does not issue an actor, a lease, admission, a clock anchor, or runtime
qualification. A qualified installed bootstrap must authenticate this Source and
its native runtime before allowing effects. All native observations are actual.
"""
from __future__ import annotations

import ctypes as ct
import ctypes.wintypes as wt
import hashlib
import json
import ntpath
import re
import sys
from types import MappingProxyType, CodeType, FunctionType

_PIN_KEYS = frozenset(("id", "path", "final_path", "volume_serial", "file_id",
                       "attributes", "bytes", "sha256", "ancestor_ids"))
_REF_KEYS = frozenset(("path", "bytes", "sha256"))
_ROW_KEYS = frozenset(("member_id", "classification", "root_id",
                       "relative_path", "physical_pin"))
_CLASSES = frozenset(("installed_source", "installed_runtime_data", "static_evidence"))
# Source precedence uses this finite owning MAS installation matrix. A
# standard-library package initializer elsewhere is runtime DATA, not MAS Source.
_SOURCE_RELATIVE_PATHS = frozenset((
    "mas_installed_product/__init__.py",
    "mas_installed_product/backend/__init__.py",
    "mas_installed_product/core/__init__.py",
    "mas_installed_product/installed_original_file_custody.py",
    "mas_installed_product/installed_package_closure.py",
    "mas_installed_product/local_application_authentication_r2.py",
    "mas_installed_product/local_original_phase_inputs.py",
    "mas_installed_product/local_original_phase_boundary.py",
    "mas_installed_product/local_entry.py",
    "mas_installed_product/local_owning_acceptance_verifier.py",
    "mas_installed_product/backend/application.py",
    "mas_installed_product/backend/reviewed_material_store.py",
    "mas_installed_product/backend/first_wall_producer.py",
    "mas_installed_product/backend/selected_env_calculation.py",
    "mas_installed_product/backend/mode_release_custody.py",
    "mas_installed_product/backend/first_wall_request_candidate.py",
    "mas_installed_product/backend/first_wall_scientific_packet_consumer.py",
    "mas_installed_product/backend/first_wall_application.py",
    "mas_installed_product/backend/first_wall_original_binding.py",
    "mas_installed_product/backend/first_wall_owner_branch_body.py",
    "mas_installed_product/backend/path_a.py",
    "mas_installed_product/backend/assessment_receipt_chain.py",
    "mas_installed_product/backend/candidate_semantics.py",
    "mas_installed_product/backend/path_a_assessment_store.py",
    "mas_installed_product/backend/production_custody.py",
    "mas_installed_product/core/area_fixed_spec.py",
    "mas_installed_product/backend/seven_v1_3/store.py",
    "mas_installed_product/backend/seven_v1_3/preimage.py",
    "mas_installed_product/backend/first_wall_scientific_input_candidate.py",
    "mas_installed_product/backend/col_adopted_report.py",
    "mas_installed_product/core/path_b_event_allocation.py",
    "mas_installed_product/backend/candidate_semantics_core.py",
    "mas_installed_product/core/foundation_flooring_successor.py",
    "mas_installed_product/backend/path_a_assessment.py",
    "mas_installed_product/backend/seven_v1_3/__init__.py",
    "mas_installed_product/backend/material_scientific_reader.py",
    "mas_installed_product/backend/scientific_intake.py",
    "mas_installed_product/backend/scientific_path_token_mapper.py",
    "mas_installed_product/backend/env_r3_quantity_adapter.py",
    "mas_installed_product/local_offline_protocol_codec_source_proposed.py",
    "mas_installed_product/local_offline_trust_provisioner_source_proposed.py",
    "mas_installed_product/local_original_credential_custodian.py",
    "mas_installed_product/local_original_independent_custodian_intake.py",
    "mas_installed_product/local_original_independent_custodian_input_producer.py",
    "mas_installed_product/installed_source_loader.py",
    "mas_installed_product/local_original_store_continuity.py",
    "mas_installed_product/first_wall_method_producer_inner_validator.py",
    "mas_source_c_static_consumer/__init__.py",
    "mas_source_c_static_consumer/source_c_static_material_source_profile_selection.py",
    "mas_source_c_static_consumer/source_c_static_material_release_adapter.py",
    "mas_source_c_static_consumer/root_source_family_copy_r1/docs/framework/verify_formal_static_material_release.py",
    "mas_source_c_static_consumer/root_source_family_copy_r1/docs/framework/control_state/canonical.py",
    "mas_source_c_static_consumer/root_source_family_copy_r1/docs/framework/control_state/__init__.py",
))
_HEX64 = re.compile(r"^[0-9a-f]{64}$")
_HEX32 = re.compile(r"^[0-9a-f]{32}$")
_HEX16 = re.compile(r"^[0-9a-f]{16}$")
_COMPONENT = re.compile(r"^[A-Za-z0-9_][A-Za-z0-9_.-]{0,127}$")
LOCAL_MUTABLE_STATE_NAMES = ("_FAILURES", "_NATIVE_BINDINGS_V1")
_FAILURES = {}
_NATIVE_BINDINGS_V1 = {}
_NATIVE_FIXED_METHOD_NAMES_V1 = (
    "_keep", "_error", "_load_native", "_inspect", "_read", "open_once", "replay", "close",
    "_store_native_caller_v1", "_store_winpath_v1",
    "_store_observe_handle_v1", "_store_open_handle_v1", "_store_full_raw_v1",
    "_store_absent_sidecars_v1", "acquire_original_store_native_resources_v1",
    "assert_original_store_native_resources_v1", "close_original_store_native_resources_v1")


class InstalledCustodyRefusal(ValueError):
    def __init__(self, code):
        self.code = code
        super().__init__(code)

def _require(condition, code):
    if not condition:
        raise InstalledCustodyRefusal(code)

def _absolute(path):
    _require(type(path) is str and path and "\x00" not in path,
             "LOCAL_PHYSICAL_PATH_REQUIRED")
    drive, tail = ntpath.splitdrive(path)
    _require(len(drive) == 2 and drive[1] == ":" and tail.startswith("\\"),
             "LOCAL_PHYSICAL_DOS_PATH_REQUIRED")
    _require(not path.startswith("\\\\?\\") and
             ntpath.normpath(path) == path.replace("/", "\\"),
             "LOCAL_PHYSICAL_PATH_NOT_CANONICAL")
    return ntpath.normcase(ntpath.normpath(path))

def safe_relative_path(value):
    _require(type(value) is str and value and "\\" not in value and
             not value.startswith("/") and "\x00" not in value,
             "LOCAL_RELATIVE_PATH_REQUIRED")
    parts = value.split("/")
    reserved = {"CON", "PRN", "AUX", "NUL"} | {
        prefix + str(index) for prefix in ("COM", "LPT") for index in range(1, 10)}
    for part in parts:
        _require(_COMPONENT.fullmatch(part) is not None and
                 part not in (".", "..") and not part.endswith(".") and
                 part.split(".")[0].upper() not in reserved,
                 "LOCAL_RELATIVE_COMPONENT_REFUSED")
    return tuple(parts)

def _inside(path, root):
    p, r = _absolute(path), _absolute(root)
    return p == r or p.startswith(r.rstrip("\\") + "\\")

def _reference(raw):
    _require(type(raw) is dict and set(raw) == _REF_KEYS,
             "LOCAL_RAW_REFERENCE_CLOSED_FIELDS")
    _absolute(raw["path"])
    _require(type(raw["bytes"]) is int and raw["bytes"] >= 0 and
             type(raw["sha256"]) is str and _HEX64.fullmatch(raw["sha256"]),
             "LOCAL_RAW_REFERENCE_PIN_REQUIRED")
    return MappingProxyType(dict(raw))

def _pin(raw, directory):
    _require(type(raw) is dict and set(raw) == _PIN_KEYS,
             "LOCAL_PHYSICAL_PIN_CLOSED_FIELDS")
    _require(type(raw["id"]) is str and raw["id"], "LOCAL_PHYSICAL_ID_REQUIRED")
    _absolute(raw["path"])
    _require(type(raw["final_path"]) is str and
             raw["final_path"].startswith("\\\\?\\") and
             _absolute(raw["final_path"][4:]) == _absolute(raw["path"]),
             "LOCAL_FINAL_PATH_PIN_REQUIRED")
    _require(type(raw["volume_serial"]) is str and
             _HEX16.fullmatch(raw["volume_serial"]) and
             type(raw["file_id"]) is str and _HEX32.fullmatch(raw["file_id"]),
             "LOCAL_PHYSICAL_ID128_REQUIRED")
    a = raw["attributes"]
    _require(type(a) is int and a >= 0 and not (a & 0x400) and
             bool(a & 0x10) is directory, "LOCAL_PHYSICAL_ATTRIBUTES_REQUIRED")
    if directory:
        _require(raw["bytes"] is None and raw["sha256"] is None,
                 "LOCAL_DIRECTORY_CONTENT_PIN_REFUSED")
    else:
        _require(type(raw["bytes"]) is int and raw["bytes"] >= 0 and
                 type(raw["sha256"]) is str and _HEX64.fullmatch(raw["sha256"]),
                 "LOCAL_FILE_CONTENT_PIN_REQUIRED")
    _require(type(raw["ancestor_ids"]) in (list, tuple) and
             all(type(v) is str and v for v in raw["ancestor_ids"]) and
             len(set(raw["ancestor_ids"])) == len(raw["ancestor_ids"]),
             "LOCAL_ANCESTOR_IDS_REQUIRED")
    out = dict(raw)
    out["ancestor_ids"] = tuple(out["ancestor_ids"])
    return MappingProxyType(out)

def _exception_data(error):
    if error is None:
        return None
    return {"type": type(error).__name__, "code": getattr(error, "code", None),
            "message": str(error), "original_exception_recreated": False}

def failure_custody(original_exception):
    """Retrieve the actual original failure sidecar; never reconstruct a cause."""
    item = _FAILURES.get(id(original_exception))
    _require(item is not None and item[0] is original_exception,
             "LOCAL_FAILURE_CUSTODY_NOT_OBSERVED")
    return item[1]

class FixedLocalRoots:
    """Immutable observed selections, not credentials or authorization."""
    __slots__ = ("_installation", "_inbox", "_kernel")
    def __init__(self, installation_pin, inbox_pin, *, kernel32_pin):
        installation, inbox = _pin(installation_pin, True), _pin(inbox_pin, True)
        _require(installation["id"] != inbox["id"] and
                 not _inside(installation["path"], inbox["path"]) and
                 not _inside(inbox["path"], installation["path"]),
                 "LOCAL_ROOTS_MUST_BE_SEPARATE")
        kernel = _reference(kernel32_pin)
        _require(ntpath.basename(kernel["path"]).lower() == "kernel32.dll",
                 "LOCAL_FIXED_KERNEL32_REFERENCE_REQUIRED")
        object.__setattr__(self, "_installation", installation)
        object.__setattr__(self, "_inbox", inbox)
        object.__setattr__(self, "_kernel", kernel)
    def __setattr__(self, name, value):
        raise InstalledCustodyRefusal("LOCAL_ROOT_SELECTION_IMMUTABLE")
    @property
    def installation_pin(self):
        return self._installation
    @property
    def inbox_pin(self):
        return self._inbox
    @property
    def kernel32_pin(self):
        return self._kernel
    def root_pin(self, root_id):
        _require(root_id in ("installation", "inbox"), "LOCAL_ROOT_ID_REQUIRED")
        return self._installation if root_id == "installation" else self._inbox

def _runtime_mapping(raw, fields, code):
    # An opaque metadata key must not run hash/equality before primitive sealing.
    _require(type(raw) is dict and all(type(key) is str for key in raw), code)
    _require(set(raw) == fields, code)

_EXTERNAL_ROW_KEYS = frozenset(("member_id", "classification", "physical_pin"))
_RUNTIME_EVIDENCE_KEYS = frozenset(("baseline_ref", "baseline_raw", "origin_ref",
                                    "origin_raw", "graph_ref", "graph_raw"))
_RUNTIME_EVIDENCE_PINS = (
    ("baseline", 70195, "c9f25d42a102d434a0ef237a692544367c2062fb78969a39db291edb4f39304f"),
    ("origin", 1938, "0efc494cf9ead722f4f5299c1384d089e22d6d7919ecaae4819c1f5a32cb5abe"),
    ("graph", 292882, "0844f466fa75ef663b9ca4b604895495483154bce1961f0433a92aa5bc548bd0"),
)
_RUNTIME_NO_GRANTS = frozenset(("scientific_ready", "release_admitted", "current_activation",
    "continuity_credential", "store_recovery_qualified", "identity_reconstructed",
    "namespace_reconstructed", "accepted_sql_checkpoint", "new_store_genesis"))

def _runtime_reference(raw):
    _runtime_mapping(raw, _REF_KEYS, "LOCAL_RUNTIME_ORIGINAL_REFERENCE_REQUIRED")
    _require(type(raw["path"]) is str, "LOCAL_RUNTIME_ORIGINAL_REFERENCE_REQUIRED")
    # Compare canonical DOS paths while keeping the exact original DATA bytes.
    normalized = dict(raw)
    normalized["path"] = raw["path"].replace("/", "\\")
    return _reference(normalized)

def _runtime_pairs(pairs):
    result = {}
    for key, value in pairs:
        _require(type(key) is str and key not in result,
                 "LOCAL_RUNTIME_DATA_DUPLICATE_KEY")
        result[key] = value
    return result

def _runtime_constant(value):
    raise InstalledCustodyRefusal("LOCAL_RUNTIME_DATA_NONFINITE_CONSTANT")

def _runtime_json(raw):
    _require(type(raw) is bytes, "LOCAL_RUNTIME_ORIGINAL_BYTES_REQUIRED")
    value = json.loads(raw.decode("utf-8", "strict"), object_pairs_hook=_runtime_pairs,
                       parse_constant=_runtime_constant)
    _require(type(value) is dict, "LOCAL_RUNTIME_DATA_OBJECT_REQUIRED")
    return value

def _runtime_grants(value):
    _runtime_mapping(value, _RUNTIME_NO_GRANTS, "LOCAL_RUNTIME_OBSERVATION_CREATES_NO_GRANTS")
    _require(all(item is False for item in value.values()),
             "LOCAL_RUNTIME_OBSERVATION_CREATES_NO_GRANTS")

def _runtime_parent_paths(path):
    result, parent = [], ntpath.dirname(path)
    while True:
        result.append(_absolute(parent))
        previous = ntpath.dirname(parent)
        if _absolute(previous) == _absolute(parent):
            return tuple(result)
        parent = previous

def _runtime_originals(evidence):
    """Fixed actual raw inventory, not a resolver, import permission or qualification."""
    _runtime_mapping(evidence, _RUNTIME_EVIDENCE_KEYS, "LOCAL_RUNTIME_EVIDENCE_CLOSED_FIELDS")
    refs, raw_by_id, data = {}, {}, {}
    for name, size, digest in _RUNTIME_EVIDENCE_PINS:
        ref, raw = _runtime_reference(evidence[name + "_ref"]), evidence[name + "_raw"]
        _require(type(raw) is bytes and len(raw) == size and
                 hashlib.sha256(raw).hexdigest() == digest and
                 ref["bytes"] == size and ref["sha256"] == digest,
                 "LOCAL_RUNTIME_FIXED_ORIGINAL_DATA_RAW_PIN")
        refs[name], raw_by_id["@runtime-" + name], data[name] = ref, raw, _runtime_json(raw)
    baseline, origin, graph = data["baseline"], data["origin"], data["graph"]
    _require(baseline["schema"] == "mas-readonly-sql-facts-runtime-candidate-reuse/1.0" and
             baseline["runtime_file_count"] == 250 and
             type(baseline["runtime_files"]) is list and len(baseline["runtime_files"]) == 250 and
             baseline["current_runtime_qualification"] is False and
             baseline["actual_SQLite_open_count"] == 0,
             "LOCAL_RUNTIME_FIXED_BASELINE_DATA_REQUIRED")
    _require(origin["schema"] == "mas-readonly-sql-facts-actual-runtime-origin/1.0-source-proposed" and
             origin["status"] == "ACTUAL_AFFECTED_RUNTIME_ORIGINS_OBSERVED_UNQUALIFIED" and
             type(origin["module_refs"]) is dict and
             set(origin["module_refs"]) == {"sqlite3", "sqlite3.dbapi2", "_sqlite3"} and
             type(origin["native_dependency_files"]) is list and
             len(origin["native_dependency_files"]) == 1,
             "LOCAL_RUNTIME_FIXED_ACTUAL_ORIGIN_DATA_REQUIRED")
    _require(dict(_runtime_reference(origin["baseline_ref"])) == dict(refs["baseline"]) and
             dict(_runtime_reference(origin["native_dependency_graph_ref"])) == dict(refs["graph"]) and
             _absolute(refs["origin"]["path"]) == _absolute(ntpath.join(
                 ntpath.dirname(refs["baseline"]["path"]),
                 "SQLITE_READONLY_FACTS_ACTUAL_RUNTIME_ORIGIN_R1.json")),
             "LOCAL_RUNTIME_DESCRIPTOR_ORIGINAL_ORIGIN_JOIN")
    interpreter = _runtime_reference(baseline["interpreter_ref"])
    _require(dict(_runtime_reference(origin["interpreter_ref"])) == dict(interpreter),
             "LOCAL_RUNTIME_ORIGINAL_INTERPRETER_JOIN")
    _runtime_grants(origin["no_grants"])
    _runtime_grants(graph["no_grants"])
    _require(graph["schema"] == "mas-readonly-sql-facts-actual-native-origin-graph/1.0-source-proposed" and
             graph["status"] == "ACTUAL_NATIVE_ORIGINS_OBSERVED_UNQUALIFIED" and
             graph["actual_SQLite_connect_calls"] == 0 and graph["actual_SQL_queries"] == 0 and
             graph["actual_Store_calls"] == 0 and graph["actual_error"] is None and
             dict(_runtime_reference(graph["root_extension_ref"])) ==
                 dict(_runtime_reference(origin["module_refs"]["_sqlite3"])) and
             type(graph["actual_dependency_files"]) is list and
             len(graph["actual_dependency_files"]) == 1 and
             dict(_runtime_reference(graph["actual_dependency_files"][0])) ==
                 dict(_runtime_reference(origin["native_dependency_files"][0])),
             "LOCAL_RUNTIME_FIXED_ACTUAL_NATIVE_DATA_JOIN")
    scope = graph["fixed_DLL_search_scope"]
    _require(type(scope) is dict and
             set(scope) == {"path", "add_called", "handle_returned", "normal_close_returned",
                            "PATH_altered", "retry_count"} and
             _absolute(scope["path"]) == _absolute(ntpath.join(
                 ntpath.dirname(interpreter["path"]), "Library", "bin")) and
             scope["add_called"] is True and scope["handle_returned"] is True and
             scope["normal_close_returned"] is True and scope["PATH_altered"] is False and
             scope["retry_count"] == 0, "LOCAL_RUNTIME_ORIGINAL_OBSERVED_DLL_SCOPE_JOIN")
    runtime = {}
    original_refs = baseline["runtime_files"] + [baseline["interpreter_ref"]] + [
        origin["module_refs"][name] for name in ("sqlite3", "sqlite3.dbapi2", "_sqlite3")
    ] + origin["native_dependency_files"]
    for original in original_refs:
        ref = _runtime_reference(original)
        path = _absolute(ref["path"])
        if path in runtime:
            _require(dict(runtime[path]) == dict(ref), "LOCAL_RUNTIME_ORIGINAL_PIN_CONFLICT")
        else:
            runtime[path] = ref
    _require(len(runtime) == 255, "LOCAL_RUNTIME_EXACT_255_ORIGINALS_REQUIRED")
    expected = {}
    for index, path in enumerate(sorted(runtime)):
        ref = runtime[path]
        expected["@original-runtime-" + str(index)] = ("installed_runtime_data", ref)
    # The original codec/candidate/provisioner declare this one stdlib dependency.
    # Derive only its actual observed path from the already joined interpreter;
    # it remains positive-link runtime DATA, never an installed Source or grant.
    base64_ref = _runtime_reference({
        "path": ntpath.join(ntpath.dirname(interpreter["path"]), "Lib", "base64.py"),
        "bytes": 21630,
        "sha256": "274592a15ae8fbe6c7136537b649e129898036ee19fa84efac83803a42de22c4"})
    _require(_absolute(base64_ref["path"]) not in runtime,
             "LOCAL_RUNTIME_FIXED_BASE64_ORIGINAL_COLLISION")
    expected["@original-runtime-base64"] = ("installed_runtime_data", base64_ref)
    _require(len(expected) == 256, "LOCAL_RUNTIME_EXACT_256_ORIGINALS_REQUIRED")
    for name, _, _ in _RUNTIME_EVIDENCE_PINS:
        expected["@runtime-" + name] = ("original_runtime_descriptor_data", refs[name])
    _require(len({_absolute(ref["path"]) for _, ref in expected.values()}) == len(expected),
             "LOCAL_RUNTIME_DESCRIPTOR_FILE_COLLISION")
    return expected, MappingProxyType(raw_by_id)

def _runtime_physical(evidence, external_rows, external_ancestors, old_dirs, old_files):
    """Validate finite DATA selections before any handle or native resource exists."""
    _require(type(external_rows) in (list, tuple) and
             type(external_ancestors) in (list, tuple),
             "LOCAL_RUNTIME_FINITE_PHYSICAL_ROWS_REQUIRED")
    if evidence is None:
        _require(not external_rows and not external_ancestors,
                 "LOCAL_RUNTIME_MISSING_ORIGINAL_DATA_EVIDENCE")
        return old_dirs, (), MappingProxyType({})
    expected, descriptor_raw = _runtime_originals(evidence)
    _require(len(external_rows) == len(expected), "LOCAL_RUNTIME_EXACT_PHYSICAL_SET_REQUIRED")
    files, by_id = [], {}
    for row in external_rows:
        _runtime_mapping(row, _EXTERNAL_ROW_KEYS, "LOCAL_RUNTIME_PHYSICAL_ROW_CLOSED_FIELDS")
        _require(
                 type(row["member_id"]) is str and row["member_id"] in expected and
                 row["member_id"] not in by_id and type(row["classification"]) is str and
                 type(row["physical_pin"]) is dict,
                 "LOCAL_RUNTIME_PHYSICAL_ROW_CLOSED_FIELDS")
        member_id = row["member_id"]
        kind, ref = expected[member_id]
        _runtime_mapping(row["physical_pin"], _PIN_KEYS, "LOCAL_RUNTIME_FILE_PIN_CLOSED_FIELDS")
        pin = _pin(row["physical_pin"], False)
        _require(row["classification"] == kind and pin["id"] == member_id and
                 _absolute(pin["path"]) == _absolute(ref["path"]) and
                 pin["bytes"] == ref["bytes"] and pin["sha256"] == ref["sha256"],
                 "LOCAL_RUNTIME_ORIGINAL_PHYSICAL_PIN_JOIN")
        by_id[member_id] = MappingProxyType({
            "member_id": member_id, "classification": kind, "physical_pin": pin})
    _require(set(by_id) == set(expected), "LOCAL_RUNTIME_EXACT_PHYSICAL_SET_REQUIRED")
    files = tuple(by_id[key] for key in expected)
    old_ids = {row["id"] for row in old_dirs} | {row["member_id"] for row in old_files}
    old_paths = {_absolute(row["physical_pin"]["path"]) for row in old_files}
    _require(not (set(by_id) & old_ids) and
             not ({_absolute(row["physical_pin"]["path"]) for row in files} & old_paths),
             "LOCAL_RUNTIME_SOURCE_MANIFEST_ORIGINAL_COLLISION")
    needed_dirs = set()
    for row in files:
        needed_dirs.update(_runtime_parent_paths(row["physical_pin"]["path"]))
    for row in external_ancestors:
        _runtime_mapping(row, _PIN_KEYS, "LOCAL_RUNTIME_ANCESTOR_PLAIN_PIN_REQUIRED")
    dirs = tuple(_pin(row, True) for row in external_ancestors)
    _require(len(dirs) == len(needed_dirs) and
             {_absolute(row["path"]) for row in dirs} == needed_dirs and
             len({row["id"] for row in dirs}) == len(dirs),
             "LOCAL_RUNTIME_EXACT_NONREPARSE_ANCESTOR_SET_REQUIRED")
    by_path = {_absolute(row["path"]): row for row in old_dirs}
    by_directory_id = {row["id"]: row for row in old_dirs}
    combined = list(old_dirs)
    for directory in sorted(dirs, key=lambda item: _absolute(item["path"])):
        path, directory_id = _absolute(directory["path"]), directory["id"]
        _require(directory_id not in set(by_id) and
                 directory_id not in {row["member_id"] for row in old_files},
                 "LOCAL_RUNTIME_DIRECTORY_FILE_ID_COLLISION")
        if path in by_path:
            _require(dict(by_path[path]) == dict(directory),
                     "LOCAL_RUNTIME_SHARED_ORIGINAL_ANCESTOR_PIN_JOIN")
        else:
            _require(directory_id not in by_directory_id,
                     "LOCAL_RUNTIME_DIRECTORY_ID_COLLISION")
            combined.append(directory)
            by_path[path], by_directory_id[directory_id] = directory, directory
    for row in files:
        pin = row["physical_pin"]
        _require(all(key in by_directory_id for key in pin["ancestor_ids"]),
                 "LOCAL_RUNTIME_ORIGINAL_ANCESTOR_ID_NOT_SELECTED")
        paths = {_absolute(by_directory_id[key]["path"]) for key in pin["ancestor_ids"]}
        _require(paths == set(_runtime_parent_paths(pin["path"])),
                 "LOCAL_RUNTIME_COMPLETE_ORIGINAL_ANCESTOR_CHAIN")
    return tuple(combined), files, descriptor_raw

class InstalledFileCustody:
    """One finite owner, one original handle per row, complete raw EOF replay."""
    def __init__(self, roots, *, manifest_ref, member_rows, ancestor_rows,
                 external_runtime_evidence=None, external_runtime_rows=(),
                 external_runtime_ancestor_rows=()):
        _require(type(roots) is FixedLocalRoots, "LOCAL_FIXED_ROOT_OBJECT_REQUIRED")
        self.roots = roots
        self.manifest_ref = _reference(manifest_ref)
        _require(type(member_rows) in (list, tuple) and member_rows,
                 "LOCAL_FINITE_MEMBERS_REQUIRED")
        _require(type(ancestor_rows) in (list, tuple) and ancestor_rows,
                 "LOCAL_FINITE_ANCESTORS_REQUIRED")
        dirs = tuple(_pin(dict(row), True) for row in ancestor_rows)
        _require(len({row["id"] for row in dirs}) == len(dirs) and
                 len({_absolute(row["path"]) for row in dirs}) == len(dirs),
                 "LOCAL_DIRECTORY_DUPLICATE")
        for directory in dirs:
            _require(any(_inside(directory["path"], root["path"]) or
                         _inside(root["path"], directory["path"])
                         for root in (roots.installation_pin, roots.inbox_pin)),
                     "LOCAL_UNRELATED_ANCESTOR_REFUSED")
        by_dir = {row["id"]: row for row in dirs}
        for root in (roots.installation_pin, roots.inbox_pin):
            _require(root["id"] in by_dir and dict(by_dir[root["id"]]) == dict(root),
                     "LOCAL_ROOT_PHYSICAL_SELECTION_JOIN")
        files = []
        for row in member_rows:
            _require(type(row) is dict and set(row) == _ROW_KEYS,
                     "LOCAL_MEMBER_PHYSICAL_CLOSED_FIELDS")
            member_id, kind = row["member_id"], row["classification"]
            _require(type(member_id) is str and member_id and kind in _CLASSES,
                     "LOCAL_MEMBER_ID_CLASS_REQUIRED")
            parts = safe_relative_path(row["relative_path"])
            root = roots.root_pin(row["root_id"])
            pin = _pin(dict(row["physical_pin"]), False)
            wanted = ntpath.join(root["path"], *parts)
            _require(pin["id"] == member_id and
                     _absolute(pin["path"]) == _absolute(wanted),
                     "LOCAL_MEMBER_ROOT_RELATIVE_JOIN")
            if kind == "static_evidence":
                _require(row["root_id"] == "inbox" and
                         len(parts) >= 4 and
                         parts[0] in ("material_mode", "component_mode"),
                         "LOCAL_STATIC_MODE_NAMESPACE_REQUIRED")
            else:
                _require(row["root_id"] == "installation",
                         "LOCAL_INSTALLED_MEMBER_ROOT_REQUIRED")
            if (row["root_id"] == "installation" and
                    row["relative_path"] in _SOURCE_RELATIVE_PATHS):
                _require(kind == "installed_source",
                         "LOCAL_SOURCE_CLASSIFICATION_PRECEDENCE")
            _require(pin["ancestor_ids"], "LOCAL_FILE_ANCESTOR_CHAIN_REQUIRED")
            selected = []
            for ancestor_id in pin["ancestor_ids"]:
                _require(ancestor_id in by_dir, "LOCAL_ANCESTOR_NOT_SELECTED")
                ancestor = by_dir[ancestor_id]
                _require(_inside(pin["path"], ancestor["path"]) and
                         _absolute(pin["path"]) != _absolute(ancestor["path"]),
                         "LOCAL_ANCESTOR_PATH_JOIN")
                selected.append(ancestor)
            _require(any(v["id"] == root["id"] for v in selected),
                     "LOCAL_ROOT_ANCESTOR_REQUIRED")
            # Every lexical parent below the selected root must have its own
            # actual nonreparse directory handle. No scanning or prefix grant.
            parent = ntpath.dirname(pin["path"])
            selected_paths = {_absolute(v["path"]) for v in selected}
            while _inside(parent, root["path"]):
                _require(_absolute(parent) in selected_paths,
                         "LOCAL_INTERMEDIATE_ANCESTOR_NOT_SELECTED")
                if _absolute(parent) == _absolute(root["path"]):
                    break
                parent = ntpath.dirname(parent)
            files.append(MappingProxyType({
                "member_id": member_id, "classification": kind,
                "root_id": row["root_id"], "relative_path": row["relative_path"],
                "physical_pin": pin}))
        _require(len({row["member_id"] for row in files}) == len(files) and
                 len({_absolute(row["physical_pin"]["path"]) for row in files}) == len(files),
                 "LOCAL_FILE_DUPLICATE")
        manifest = [row for row in files if row["member_id"] == "@manifest"]
        _require(len(manifest) == 1, "LOCAL_MANIFEST_PHYSICAL_MEMBER_REQUIRED")
        p = manifest[0]["physical_pin"]
        _require(all(p[k] == self.manifest_ref[k] for k in _REF_KEYS),
                 "LOCAL_MANIFEST_REFERENCE_JOIN")
        original_dirs, external_files, descriptor_raw = _runtime_physical(
            external_runtime_evidence, external_runtime_rows,
            external_runtime_ancestor_rows, dirs, tuple(files))
        self._directories, self._files = original_dirs, tuple(files) + external_files
        self._external_runtime_files = external_files
        self._runtime_descriptor_raw = descriptor_raw
        self._states, self._raw, self._replays = [], {}, []
        self._store_native_owner = None
        self._native = None
        self._native_origin = None
        self._native_load_entered = False
        self._native_load_returned = False
        self._native_load_error = None
        self._native_dispose_consumed = False
        self._native_disposed = None
        self._open_consumed = False
        self._close_consumed = False
        self._closed_receipt = None
        self._finish_replay_rows = []
        self._first = None
        self._secondary = []

    def _keep(self, error):
        if self._first is None:
            self._first = error
        elif error is not self._first and all(error is not e for e in self._secondary):
            self._secondary.append(error)

    def _error(self):
        return ct.WinError(ct.get_last_error())

    def _load_native(self):
        _require(self._native is None, "LOCAL_NATIVE_OWNER_ONCE")
        # Retain this original frame's native acquired prefix before WinDLL.
        # The lexical expected objects below issue no qualification or grant.
        original_cache = _NATIVE_BINDINGS_V1
        original_owner, original_class, original_module = self, InstalledFileCustody, globals()
        load_function = vars(original_class).get("_load_native")
        load_frame = sys._getframe()
        _require(type(original_cache) is dict and id(self) not in original_cache
                 and type(self) is original_class and type(load_function) is FunctionType
                 and load_function.__globals__ is original_module
                 and load_frame.f_code is load_function.__code__
                 and load_frame.f_globals is original_module
                 and load_frame.f_locals.get("self") is self,
                 "LOCAL_NATIVE_BINDING_ORIGINAL_LOAD_FRAME_ONCE")
        _require(not any(name in vars(self) for name in _NATIVE_FIXED_METHOD_NAMES_V1),
                 "STORE_NATIVE_INSTANCE_HELPER_SHADOW")
        methods = {}
        for name in _NATIVE_FIXED_METHOD_NAMES_V1:
            slot = vars(original_class).get(name)
            function = slot.__func__ if type(slot) is staticmethod else slot
            _require(type(function) is FunctionType and type(function.__code__) is CodeType
                     and function.__globals__ is original_module,
                     "LOCAL_NATIVE_ORIGINAL_HELPER_FUNCTION")
            keywords = function.__kwdefaults__
            _require(keywords is None or (type(keywords) is dict and
                     all(type(key) is str for key in keywords)),
                     "LOCAL_NATIVE_ORIGINAL_HELPER_DEFAULTS")
            methods[name] = (slot, function, function.__code__, function.__globals__,
                function.__defaults__, keywords,
                None if keywords is None else tuple(keywords.items()),
                function.__closure__)
        methods = MappingProxyType(methods)
        original_ct, original_wt, original_cast = ct, wt, ct.cast
        _require(type(original_cast) is FunctionType and type(original_cast.__code__) is CodeType,
                 "LOCAL_NATIVE_ORIGINAL_CT_CAST")
        cast_state = (original_cast.__code__, original_cast.__globals__,
                      original_cast.__defaults__, original_cast.__kwdefaults__,
                      original_cast.__closure__)
        ct_names = ("cast", "c_void_p", "byref", "sizeof", "create_unicode_buffer",
                    "create_string_buffer", "c_longlong", "WinError", "get_last_error", "WinDLL")
        ct_exports = tuple((name, vars(ct)[name]) for name in ct_names)
        wt_exports = tuple((name, vars(wt)[name]) for name in ("DWORD",))
        original_api, apis, function_classes = {}, {}, {}
        self._api = original_api
        original_dll, original_dll_handle, original_origin = None, None, None
        structures, complete, binding = (), False, None
        def _assert_native_binding_v1(*, original_cleanup=False):
            _require(type(original_cleanup) is bool, "STORE_NATIVE_FIXED_CLEANUP_KIND")
            if original_cleanup:
                frame = sys._getframe(1)
                close_function = methods["close"][1]
                _require(frame.f_code is close_function.__code__ and
                         frame.f_globals is original_module and
                         frame.f_locals.get("self") is original_owner,
                         "STORE_NATIVE_ORIGINAL_PHYSICAL_CLOSE_FRAME")
            else:
                _require(complete, "STORE_NATIVE_ORIGINAL_LOAD_NOT_COMPLETED")
            # Expected identities are the lexical originals above. A replaced
            # global/instance/API dictionary never supplies new expected values.
            _require(_NATIVE_BINDINGS_V1 is original_cache and
                     original_cache.get(id(original_owner)) is binding,
                     "STORE_NATIVE_ORIGINAL_BINDING_CACHE_REPLACED")
            _require(type(original_owner) is original_class and
                     InstalledFileCustody is original_class,
                     "STORE_NATIVE_ORIGINAL_CLASS_REPLACED")
            fields = vars(original_owner)
            _require(not any(name in fields for name in _NATIVE_FIXED_METHOD_NAMES_V1),
                     "STORE_NATIVE_INSTANCE_HELPER_SHADOW")
            for name, saved in methods.items():
                slot, function, code, namespace, defaults, keywords, items, closure = saved
                _require(vars(original_class).get(name) is slot and
                         function.__code__ is code and function.__globals__ is namespace
                         and namespace is original_module and
                         function.__defaults__ is defaults and
                         function.__kwdefaults__ is keywords and
                         function.__closure__ is closure,
                         "STORE_NATIVE_ORIGINAL_HELPER_CODE_DEFAULTS_DRIFT")
                if keywords is not None:
                    _require(type(keywords) is dict and len(keywords) == len(items) and
                             all(type(key) is str for key in keywords) and
                             set(keywords) == {key for key, unused in items} and
                             all(keywords[key] is value for key, value in items),
                             "STORE_NATIVE_ORIGINAL_HELPER_KEYWORD_DEFAULT_DRIFT")
            _require(fields.get("_native") is original_dll and
                     fields.get("_api") is original_api and
                     fields.get("_native_origin") is original_origin and
                     (original_dll is None or
                      (type(vars(original_dll).get("_handle")) is int and
                       vars(original_dll)["_handle"] == original_dll_handle)),
                     "STORE_NATIVE_ORIGINAL_DLL_OR_API_DICTIONARY_REPLACED")
            _require(ct is original_ct and wt is original_wt and
                     all(vars(ct).get(name) is value for name, value in ct_exports) and
                     all(vars(wt).get(name) is value for name, value in wt_exports),
                     "STORE_NATIVE_ORIGINAL_CT_RUNTIME_SLOT_DRIFT")
            _require(original_cast.__code__ is cast_state[0] and
                     original_cast.__globals__ is cast_state[1] and
                     original_cast.__defaults__ is cast_state[2] and
                     original_cast.__kwdefaults__ is cast_state[3] and
                     original_cast.__closure__ is cast_state[4],
                     "STORE_NATIVE_ORIGINAL_CAST_CODE_DRIFT")
            _require(type(original_api) is dict and all(type(key) is str for key in original_api)
                     and set(original_api) == set(apis),
                     "STORE_NATIVE_ORIGINAL_API_SLOT_SET_DRIFT")
            for function_class, items in function_classes.items():
                current = vars(function_class)
                _require(set(current) == {key for key, unused in items} and
                         all(current[key] is value for key, value in items),
                         "STORE_NATIVE_ORIGINAL_API_FUNCTION_CLASS_DRIFT")
            for name, saved in apis.items():
                function, function_class, arguments, returned, address, flags, checker = saved
                _require(original_api[name] is function and type(function) is function_class
                         and vars(original_dll).get(name) is function and
                         function.argtypes is arguments and function.restype is returned
                         and type(function._flags_) is int and function._flags_ == flags
                         and getattr(function, "errcheck", None) is checker,
                         "STORE_NATIVE_ORIGINAL_API_OBJECT_OR_ABI_DRIFT")
                actual_address = original_cast(function, original_ct.c_void_p).value
                _require(type(actual_address) is int and actual_address == address,
                         "STORE_NATIVE_ORIGINAL_API_ADDRESS_DRIFT")
            _require(not structures or
                     (fields.get("_FileIdInfo") is structures[0][0] and
                      fields.get("_HandleInfo") is structures[1][0]),
                     "STORE_NATIVE_ORIGINAL_STRUCTURE_REPLACED")
            for structure, items, layout, original_fields in structures:
                current = vars(structure)
                _require(set(current) == {key for key, unused in items} and
                         all(current[key] is value for key, value in items) and
                         vars(structure).get("_fields_") is layout and
                         type(layout) is list and len(layout) == len(original_fields) and
                         all(field is saved for field, saved in zip(layout, original_fields)),
                         "STORE_NATIVE_ORIGINAL_STRUCTURE_LAYOUT_DRIFT")
            return binding
        binding = MappingProxyType({"owner": self, "class": original_class,
            "guard": _assert_native_binding_v1, "guard_code": _assert_native_binding_v1.__code__,
            "guard_closure": _assert_native_binding_v1.__closure__,
            "methods": methods, "apis": MappingProxyType(apis)})
        original_cache[id(self)] = binding
        # Fixed OS-system lookup. The manifest cannot select a caller DLL.
        self._native_load_entered = True
        try:
            dll = ct.WinDLL("kernel32.dll", use_last_error=True, winmode=0x00000800)
        except BaseException as error:
            self._native_load_error = error
            raise
        self._native_load_returned = True
        self._native = dll
        original_dll = dll
        original_dll_handle = vars(dll)["_handle"]
        _require(type(original_dll_handle) is int and original_dll_handle > 0,
                 "LOCAL_NATIVE_ORIGINAL_DLL_HANDLE")
        class FileId128(ct.Structure):
            _fields_ = [("Identifier", ct.c_ubyte * 16)]
        class FileIdInfo(ct.Structure):
            _fields_ = [("VolumeSerialNumber", ct.c_ulonglong), ("FileId", FileId128)]
        class HandleInfo(ct.Structure):
            _fields_ = [("dwFileAttributes", wt.DWORD),
                        ("ftCreationTime", wt.FILETIME),
                        ("ftLastAccessTime", wt.FILETIME),
                        ("ftLastWriteTime", wt.FILETIME),
                        ("dwVolumeSerialNumber", wt.DWORD),
                        ("nFileSizeHigh", wt.DWORD), ("nFileSizeLow", wt.DWORD),
                        ("nNumberOfLinks", wt.DWORD),
                        ("nFileIndexHigh", wt.DWORD), ("nFileIndexLow", wt.DWORD)]
        self._FileIdInfo, self._HandleInfo = FileIdInfo, HandleInfo
        structure_rows = []
        for structure in (FileIdInfo, HandleInfo):
            fields = vars(structure)["_fields_"]
            structure_rows.append((structure, tuple(vars(structure).items()),
                                   fields, tuple(fields)))
        structures = tuple(structure_rows)
        table = (
            ("CreateFileW", (wt.LPCWSTR, wt.DWORD, wt.DWORD, wt.LPVOID,
                             wt.DWORD, wt.DWORD, wt.HANDLE), wt.HANDLE),
            ("GetFileInformationByHandle", (wt.HANDLE, ct.POINTER(HandleInfo)), wt.BOOL),
            ("GetFileInformationByHandleEx", (wt.HANDLE, ct.c_int, wt.LPVOID, wt.DWORD), wt.BOOL),
            ("GetFinalPathNameByHandleW", (wt.HANDLE, wt.LPWSTR, wt.DWORD, wt.DWORD), wt.DWORD),
            ("GetFileAttributesW", (wt.LPCWSTR,), wt.DWORD),
            ("GetFileType", (wt.HANDLE,), wt.DWORD),
            ("SetFilePointerEx", (wt.HANDLE, ct.c_longlong,
                                  ct.POINTER(ct.c_longlong), wt.DWORD), wt.BOOL),
            ("ReadFile", (wt.HANDLE, wt.LPVOID, wt.DWORD,
                           ct.POINTER(wt.DWORD), wt.LPVOID), wt.BOOL),
            ("CloseHandle", (wt.HANDLE,), wt.BOOL),
            ("GetModuleFileNameW", (wt.HMODULE, wt.LPWSTR, wt.DWORD), wt.DWORD),
            ("FreeLibrary", (wt.HMODULE,), wt.BOOL))
        for name, arguments, returned in table:
            function = getattr(dll, name)
            function.argtypes, function.restype = arguments, returned
            self._api[name] = function
            _require(isinstance(function, ct._CFuncPtr) and
                     vars(original_dll).get(name) is function and
                     function.argtypes is arguments and function.restype is returned,
                     "LOCAL_NATIVE_ORIGINAL_API_ABI")
            address = original_cast(function, ct.c_void_p).value
            _require(type(address) is int and address > 0,
                     "LOCAL_NATIVE_ORIGINAL_API_ADDRESS")
            apis[name] = (function, type(function), arguments, returned, address,
                          function._flags_, getattr(function, "errcheck", None))
            function_classes[type(function)] = tuple(vars(type(function)).items())
        buffer = ct.create_unicode_buffer(32768)
        count = apis["GetModuleFileNameW"][0](original_dll_handle, buffer, len(buffer))
        if count == 0:
            raise methods["_error"][1](self)
        _require(count < len(buffer), "LOCAL_NATIVE_ORIGIN_TRUNCATED")
        self._native_origin = buffer.value
        original_origin = self._native_origin
        _require(_absolute(buffer.value) == _absolute(self.roots.kernel32_pin["path"]),
                 "LOCAL_NATIVE_ORIGIN_SELECTION_JOIN")
        # N/SHA and runtime qualification are independently held by the
        # installed bootstrap. This metadata observation issues no qualification.
        complete = True
        _assert_native_binding_v1()

    def _inspect(self, state):
        _require(type(_NATIVE_BINDINGS_V1) is dict and type(self) is InstalledFileCustody,
                 "STORE_NATIVE_ORIGINAL_BINDING_OWNER")
        binding = _NATIVE_BINDINGS_V1.get(id(self))
        _require(type(binding) is MappingProxyType and binding.get("owner") is self
                 and binding.get("class") is InstalledFileCustody,
                 "STORE_NATIVE_ORIGINAL_LOAD_BINDING_NOT_RETAINED")
        guard = binding.get("guard")
        load = vars(InstalledFileCustody).get("_load_native")
        _require(type(guard) is FunctionType and type(load) is FunctionType and
                 guard.__globals__ is globals() and guard.__code__ is binding["guard_code"]
                 and guard.__closure__ is binding["guard_closure"] and
                 any(type(code) is CodeType and code is guard.__code__
                     for code in load.__code__.co_consts),
                 "STORE_NATIVE_ORIGINAL_LOAD_GUARD_CODE")
        binding = guard()
        _require(state["acquired"] is True and state["unknown"] is False and
                 state["disposed"] is False and state["handle"] is state["raw_open_result"],
                 "LOCAL_ORIGINAL_HANDLE_REQUIRED")
        pin, handle = state["pin"], state["handle"]
        info, identity = self._HandleInfo(), self._FileIdInfo()
        if not binding["apis"]["GetFileInformationByHandle"][0](handle, ct.byref(info)):
            raise binding["methods"]["_error"][1](self)
        if not binding["apis"]["GetFileInformationByHandleEx"][0](handle, 18, ct.byref(identity),
                                                        ct.sizeof(identity)):
            raise binding["methods"]["_error"][1](self)
        _require(binding["apis"]["GetFileType"][0](handle) == 1, "LOCAL_DISK_HANDLE_REQUIRED")
        needed = binding["apis"]["GetFinalPathNameByHandleW"][0](handle, None, 0, 0)
        if needed == 0:
            raise binding["methods"]["_error"][1](self)
        buffer = ct.create_unicode_buffer(needed + 1)
        got = binding["apis"]["GetFinalPathNameByHandleW"][0](handle, buffer, len(buffer), 0)
        if got == 0:
            raise binding["methods"]["_error"][1](self)
        _require(got < len(buffer), "LOCAL_FINAL_PATH_TRUNCATED")
        volume = format(identity.VolumeSerialNumber, "016x")
        file_id = bytes(identity.FileId.Identifier).hex()
        size = (info.nFileSizeHigh << 32) | info.nFileSizeLow
        attributes = int(info.dwFileAttributes)
        _require(buffer.value == pin["final_path"] and volume == pin["volume_serial"] and
                 file_id == pin["file_id"] and attributes == pin["attributes"] and
                 not (attributes & 0x400) and
                 bool(attributes & 0x10) is state["directory"],
                 "LOCAL_PHYSICAL_OBSERVATION_PIN_JOIN")
        if not state["directory"]:
            _require(size == pin["bytes"], "LOCAL_PHYSICAL_SIZE_JOIN")
            if state["classification"] != "installed_runtime_data" or pin["id"] == "@manifest":
                _require(info.nNumberOfLinks == 1, "LOCAL_SOURCE_OR_EVIDENCE_SINGLELINK")
            else:
                _require(info.nNumberOfLinks > 0, "LOCAL_RUNTIME_POSITIVE_LINKS_REQUIRED")
        stable = (volume, file_id, int(info.dwVolumeSerialNumber),
                  int(info.nFileIndexHigh), int(info.nFileIndexLow), attributes,
                  int(info.nNumberOfLinks), size,
                  (int(info.ftCreationTime.dwHighDateTime), int(info.ftCreationTime.dwLowDateTime)),
                  (int(info.ftLastWriteTime.dwHighDateTime), int(info.ftLastWriteTime.dwLowDateTime)),
                  buffer.value)
        # FILETIME creation/write facts only. No os.stat st_ctime/ChangeTime
        # equivalence and no invented birth time or wall-clock inference.
        state["last_observation"] = stable
        return stable

    def _read(self, state):
        _require(type(_NATIVE_BINDINGS_V1) is dict and type(self) is InstalledFileCustody,
                 "STORE_NATIVE_ORIGINAL_BINDING_OWNER")
        binding = _NATIVE_BINDINGS_V1.get(id(self))
        _require(type(binding) is MappingProxyType and binding.get("owner") is self
                 and binding.get("class") is InstalledFileCustody,
                 "STORE_NATIVE_ORIGINAL_LOAD_BINDING_NOT_RETAINED")
        guard = binding.get("guard")
        load = vars(InstalledFileCustody).get("_load_native")
        _require(type(guard) is FunctionType and type(load) is FunctionType and
                 guard.__globals__ is globals() and guard.__code__ is binding["guard_code"]
                 and guard.__closure__ is binding["guard_closure"] and
                 any(type(code) is CodeType and code is guard.__code__
                     for code in load.__code__.co_consts),
                 "STORE_NATIVE_ORIGINAL_LOAD_GUARD_CODE")
        binding = guard()
        before = binding["methods"]["_inspect"][1](self, state)
        original = state["reader_held"]
        _require(original is False, "LOCAL_READER_ALREADY_HELD")
        state["reader_held"] = True
        state["read_entered"] += 1
        chunks, digest = [], hashlib.sha256()
        state["partial_bytes"], state["partial_sha256"] = 0, None
        state["last_read_original_error"] = None
        try:
            offset = ct.c_longlong()
            if not binding["apis"]["SetFilePointerEx"][0](state["handle"], 0, ct.byref(offset), 0):
                raise binding["methods"]["_error"][1](self)
            _require(offset.value == 0, "LOCAL_ORIGINAL_HANDLE_REWIND")
            remaining = state["pin"]["bytes"]
            while remaining:
                requested = min(65536, remaining)
                buffer, count = ct.create_string_buffer(requested), wt.DWORD()
                state["actual_read_calls"] += 1
                if not binding["apis"]["ReadFile"][0](state["handle"], buffer, requested,
                                             ct.byref(count), None):
                    raise binding["methods"]["_error"][1](self)
                _require(0 < count.value <= requested, "LOCAL_RAW_PREMATURE_EOF")
                chunk = buffer.raw[:count.value]
                chunks.append(chunk)
                digest.update(chunk)
                remaining -= count.value
                state["partial_bytes"] += count.value
                state["partial_sha256"] = digest.hexdigest()
                state["partial_chunks"] = tuple(chunks)
            extra, count = ct.create_string_buffer(1), wt.DWORD()
            state["actual_read_calls"] += 1
            if not binding["apis"]["ReadFile"][0](state["handle"], extra, 1, ct.byref(count), None):
                raise binding["methods"]["_error"][1](self)
            _require(count.value == 0, "LOCAL_RAW_TRUE_EOF_REQUIRED")
            raw = b"".join(chunks)
            _require(len(raw) == state["pin"]["bytes"] and
                     hashlib.sha256(raw).hexdigest() == state["pin"]["sha256"],
                     "LOCAL_ORIGINAL_RAW_PIN_JOIN")
            after = binding["methods"]["_inspect"][1](self, state)
            _require(before == after, "LOCAL_PHYSICAL_DURING_READ_DRIFT")
            if state["first_observation"] is None:
                state["first_observation"] = before
            _require(after == state["first_observation"], "LOCAL_RETAINED_PHYSICAL_DRIFT")
            state["true_eof_count"] += 1
            state["read_returned"] += 1
            state["partial_chunks"] = ()
            return raw
        except BaseException as error:
            state["last_read_original_error"] = error
            raise
        finally:
            state["reader_held"] = False

    def open_once(self):
        _require(not self._open_consumed and not self._close_consumed,
                 "LOCAL_OPEN_ONCE_REQUIRED")
        self._open_consumed = True
        try:
            InstalledFileCustody._load_native(self)
            _require(type(_NATIVE_BINDINGS_V1) is dict and type(self) is InstalledFileCustody,
                     "STORE_NATIVE_ORIGINAL_BINDING_OWNER")
            binding = _NATIVE_BINDINGS_V1.get(id(self))
            _require(type(binding) is MappingProxyType and binding.get("owner") is self
                     and binding.get("class") is InstalledFileCustody,
                     "STORE_NATIVE_ORIGINAL_LOAD_BINDING_NOT_RETAINED")
            guard = binding.get("guard")
            load = vars(InstalledFileCustody).get("_load_native")
            _require(type(guard) is FunctionType and type(load) is FunctionType and
                     guard.__globals__ is globals() and guard.__code__ is binding["guard_code"]
                     and guard.__closure__ is binding["guard_closure"] and
                     any(type(code) is CodeType and code is guard.__code__
                         for code in load.__code__.co_consts),
                     "STORE_NATIVE_ORIGINAL_LOAD_GUARD_CODE")
            binding = guard()
            ordered = [(row, True, None) for row in self._directories] + [
                (row["physical_pin"], False, row["classification"]) for row in self._files]
            for pin, directory, kind in ordered:
                state = {"pin": pin, "directory": directory, "classification": kind,
                         "open_entered": False, "open_returned": False,
                         "raw_open_result": None, "handle": None, "outcome": "NOT_ENTERED",
                         "acquired": False, "unknown": None, "disposed": False,
                         "close_entered": False, "close_returned": None,
                         "raw_close_result": None,
                         "dispose_consumed": False, "reader_held": False,
                         "first_observation": None, "last_observation": None,
                         "read_entered": 0, "read_returned": 0,
                         "actual_read_calls": 0, "true_eof_count": 0,
                         "partial_bytes": None, "partial_sha256": None,
                         "partial_chunks": (), "last_read_original_error": None,
                         "original_error": None}
                self._states.append(state)
                state["open_entered"] = True
                state["outcome"] = "ENTERED_UNKNOWN"
                state["unknown"] = True
                try:
                    flags = 0x00200000 | (0x02000000 if directory else 0)
                    returned = binding["apis"]["CreateFileW"][0](pin["path"], 0x80000000, 1,
                                                         None, 3, flags, None)
                    state["open_returned"], state["raw_open_result"] = True, returned
                    if returned is None or returned == ct.c_void_p(-1).value:
                        state["outcome"], state["unknown"] = "KNOWN_NO_HANDLE", False
                        raise binding["methods"]["_error"][1](self)
                    state["handle"] = returned
                    state["acquired"], state["unknown"] = True, False
                    state["outcome"] = "KNOWN_HANDLE"
                    observed = binding["methods"]["_inspect"][1](self, state)
                    state["first_observation"] = observed
                except BaseException as error:
                    state["original_error"] = error
                    raise
            self.replay()
            return self
        except BaseException as error:
            InstalledFileCustody._keep(self, error)
            # The caller retrieves this actual owner and calls close once.
            _FAILURES[id(error)] = (error, {
                "owner": self, "first_cause": self._first,
                "secondary_causes": tuple(self._secondary), "custody": self.observations()})
            raise

    def replay(self):
        _require(type(_NATIVE_BINDINGS_V1) is dict and type(self) is InstalledFileCustody,
                 "STORE_NATIVE_ORIGINAL_BINDING_OWNER")
        binding = _NATIVE_BINDINGS_V1.get(id(self))
        _require(type(binding) is MappingProxyType and binding.get("owner") is self
                 and binding.get("class") is InstalledFileCustody,
                 "STORE_NATIVE_ORIGINAL_LOAD_BINDING_NOT_RETAINED")
        guard = binding.get("guard")
        load = vars(InstalledFileCustody).get("_load_native")
        _require(type(guard) is FunctionType and type(load) is FunctionType and
                 guard.__globals__ is globals() and guard.__code__ is binding["guard_code"]
                 and guard.__closure__ is binding["guard_closure"] and
                 any(type(code) is CodeType and code is guard.__code__
                     for code in load.__code__.co_consts),
                 "STORE_NATIVE_ORIGINAL_LOAD_GUARD_CODE")
        binding = guard()
        _require(self._open_consumed and not self._close_consumed and self._native is not None,
                 "LOCAL_ACTIVE_CUSTODY_REQUIRED")
        expected = tuple(row["id"] for row in self._directories) + tuple(
            row["physical_pin"]["id"] for row in self._files)
        _require(tuple(s["pin"]["id"] for s in self._states) == expected,
                 "LOCAL_FINITE_PHYSICAL_CLOSURE_REQUIRED")
        replay_rows = []
        try:
            for state in self._states:
                if state["directory"]:
                    observed = binding["methods"]["_inspect"][1](self, state)
                    _require(observed == state["first_observation"],
                             "LOCAL_RETAINED_DIRECTORY_DRIFT")
                else:
                    raw = binding["methods"]["_read"][1](self, state)
                    member_id = state["pin"]["id"]
                    if member_id in self._runtime_descriptor_raw:
                        _require(raw == self._runtime_descriptor_raw[member_id],
                                 "LOCAL_RUNTIME_ORIGINAL_DESCRIPTOR_RETAINED_RAW_JOIN")
                    if member_id in self._raw:
                        _require(raw == self._raw[member_id], "LOCAL_RETAINED_RAW_DRIFT")
                    else:
                        self._raw[member_id] = raw
                replay_rows.append({"member_id": state["pin"]["id"],
                                    "read_returned": state["read_returned"],
                                    "true_eof_count": state["true_eof_count"]})
            self._replays.append(tuple(replay_rows))
            return tuple(replay_rows)
        except BaseException as error:
            InstalledFileCustody._keep(self, error)
            self._replays.append(tuple(replay_rows))
            _FAILURES[id(error)] = (error, {
                "owner": self, "first_cause": self._first,
                "secondary_causes": tuple(self._secondary), "custody": self.observations()})
            raise

    def member_raw(self, member_id):
        _require(not self._close_consumed and member_id in self._raw,
                 "LOCAL_RAW_MEMBER_NOT_HELD")
        return self._raw[member_id]

    def member_selection(self, member_id):
        rows = [row for row in self._files if row["member_id"] == member_id]
        _require(len(rows) == 1, "LOCAL_PHYSICAL_MEMBER_NOT_SELECTED")
        return rows[0]

    def original_runtime_selections_v1(self):
        """Borrow exact original selections; DATA custody creates no qualification."""
        _require(type(self) is InstalledFileCustody, "LOCAL_RUNTIME_GENUINE_PHYSICAL_OWNER_REQUIRED")
        _require(self._open_consumed and not self._close_consumed and
                 all(row["member_id"] in self._raw for row in self._external_runtime_files),
                 "LOCAL_RUNTIME_ORIGINAL_CUSTODY_NOT_HELD")
        return self._external_runtime_files

    def original_runtime_raw_v1(self, member_id):
        _require(type(self) is InstalledFileCustody, "LOCAL_RUNTIME_GENUINE_PHYSICAL_OWNER_REQUIRED")
        _require(type(member_id) is str and
                 any(row["member_id"] == member_id for row in self._external_runtime_files),
                 "LOCAL_RUNTIME_ORIGINAL_MEMBER_NOT_SELECTED")
        return InstalledFileCustody.member_raw(self, member_id)

    def observations(self):
        # A representation of observations; not an authorization token.
        return tuple({
            "member_id": state["pin"]["id"], "classification": state["classification"],
            "directory": state["directory"], "attempted_pin": dict(state["pin"]),
            "open_entered": state["open_entered"], "open_returned": state["open_returned"],
            "outcome": state["outcome"], "acquired": state["acquired"],
            "unknown": state["unknown"], "actual_original_handle": state["handle"],
            "raw_open_result": state["raw_open_result"],
            "original_handle_same_object": state["handle"] is state["raw_open_result"]
                if state["acquired"] else None,
            "first_observation": state["first_observation"],
            "last_observation": state["last_observation"],
            "read_entered": state["read_entered"], "read_returned": state["read_returned"],
            "actual_read_calls": state["actual_read_calls"],
            "true_eof_count": state["true_eof_count"],
            "partial_bytes": state["partial_bytes"], "partial_sha256": state["partial_sha256"],
            "partial_chunks": state["partial_chunks"],
            "last_read_original_error": state["last_read_original_error"],
            "original_error": state["original_error"],
            "reader_held": state["reader_held"], "dispose_consumed": state["dispose_consumed"],
            "close_entered": state["close_entered"], "close_returned": state["close_returned"],
            "raw_close_result": state["raw_close_result"],
            "disposed": state["disposed"]} for state in self._states)


    def _store_native_caller_v1(self, original_custody, original_verification,
                                original_store, verifier_ref, method_name):
        _require(type(_NATIVE_BINDINGS_V1) is dict and type(self) is InstalledFileCustody,
                 "STORE_NATIVE_ORIGINAL_BINDING_OWNER")
        binding = _NATIVE_BINDINGS_V1.get(id(self))
        _require(type(binding) is MappingProxyType and binding.get("owner") is self
                 and binding.get("class") is InstalledFileCustody,
                 "STORE_NATIVE_ORIGINAL_LOAD_BINDING_NOT_RETAINED")
        guard = binding.get("guard")
        load = vars(InstalledFileCustody).get("_load_native")
        _require(type(guard) is FunctionType and type(load) is FunctionType and
                 guard.__globals__ is globals() and guard.__code__ is binding["guard_code"]
                 and guard.__closure__ is binding["guard_closure"] and
                 any(type(code) is CodeType and code is guard.__code__
                     for code in load.__code__.co_consts),
                 "STORE_NATIVE_ORIGINAL_LOAD_GUARD_CODE")
        binding = guard()
        import sys
        import types
        from .installed_package_closure import assert_installed_source_exports
        _require(type(self) is InstalledFileCustody and original_custody.physical is self,
                 "STORE_NATIVE_ORIGINAL_PHYSICAL_OWNER")
        module = sys.modules.get("mas_installed_product.local_owning_acceptance_verifier")
        _require(type(module) is types.ModuleType, "STORE_NATIVE_VERIFIER_MODULE")
        exports = dict(assert_installed_source_exports(custody=original_custody,
            member_id=verifier_ref["member_id"], module=module))
        cls = exports.get("LocalPreStoreVerification")
        fn = vars(cls).get(method_name) if type(cls) is type else None
        frame = sys._getframe(2)
        _require(type(fn) is types.FunctionType and fn.__globals__ is vars(module)
                 and frame.f_code is fn.__code__ and frame.f_globals is vars(module)
                 and frame.f_locals.get("self") is original_verification
                 and type(original_verification) is cls, "STORE_NATIVE_FIXED_VERIFIER_CALLER")
        registry = vars(module).get("_PRE_STORE")
        state = registry.get(original_verification)
        _require(type(state) is dict and state["custody"] is original_custody
                 and state["partial_owner"] is original_store and state["partial_consumed"]
                 and type(original_store) is state["store_class"],
                 "STORE_NATIVE_SAME_GENUINE_PRESTORE_PARTIAL")
        _require(self._native_load_returned is True and self._native is not None
                 and not self._native_dispose_consumed and not self._close_consumed,
                 "STORE_NATIVE_RETAINED_ORIGINAL_DLL")
        return state

    @staticmethod
    def _store_winpath_v1(path):
        _require(type(path) is str and ntpath.isabs(path), "STORE_NATIVE_EXACT_ABSOLUTE_PATH")
        path = ntpath.normpath(path)
        if path.startswith("\\\\?\\"):
            return path
        return "\\\\?\\UNC\\" + path[2:] if path.startswith("\\\\") else "\\\\?\\" + path

    def _store_observe_handle_v1(self, record):
        _require(type(_NATIVE_BINDINGS_V1) is dict and type(self) is InstalledFileCustody,
                 "STORE_NATIVE_ORIGINAL_BINDING_OWNER")
        binding = _NATIVE_BINDINGS_V1.get(id(self))
        _require(type(binding) is MappingProxyType and binding.get("owner") is self
                 and binding.get("class") is InstalledFileCustody,
                 "STORE_NATIVE_ORIGINAL_LOAD_BINDING_NOT_RETAINED")
        guard = binding.get("guard")
        load = vars(InstalledFileCustody).get("_load_native")
        _require(type(guard) is FunctionType and type(load) is FunctionType and
                 guard.__globals__ is globals() and guard.__code__ is binding["guard_code"]
                 and guard.__closure__ is binding["guard_closure"] and
                 any(type(code) is CodeType and code is guard.__code__
                     for code in load.__code__.co_consts),
                 "STORE_NATIVE_ORIGINAL_LOAD_GUARD_CODE")
        binding = guard()
        _require(record["acquired"] and not record["disposed"] and not record["unknown"]
                 and record["handle"] is record["raw_open_result"],
                 "STORE_NATIVE_RETAINED_HANDLE")
        info, identity = self._HandleInfo(), self._FileIdInfo()
        handle = record["handle"]
        if not binding["apis"]["GetFileInformationByHandle"][0](handle, ct.byref(info)):
            raise binding["methods"]["_error"][1](self)
        if not binding["apis"]["GetFileInformationByHandleEx"][0](handle, 18, ct.byref(identity),
                                                       ct.sizeof(identity)):
            raise binding["methods"]["_error"][1](self)
        _require(binding["apis"]["GetFileType"][0](handle) == 1, "STORE_NATIVE_DISK_HANDLE")
        needed = binding["apis"]["GetFinalPathNameByHandleW"][0](handle, None, 0, 0)
        if not needed:
            raise binding["methods"]["_error"][1](self)
        buffer = ct.create_unicode_buffer(needed + 1)
        got = binding["apis"]["GetFinalPathNameByHandleW"][0](handle, buffer, len(buffer), 0)
        if not got:
            raise binding["methods"]["_error"][1](self)
        _require(got < len(buffer), "STORE_NATIVE_FINAL_PATH_TRUNCATED")
        attributes = int(info.dwFileAttributes)
        result = (format(identity.VolumeSerialNumber, "016x"),
            bytes(identity.FileId.Identifier).hex(), buffer.value, attributes,
            int(info.nNumberOfLinks), (int(info.nFileSizeHigh) << 32) | int(info.nFileSizeLow),
            int(info.ftCreationTime.dwHighDateTime), int(info.ftCreationTime.dwLowDateTime),
            int(info.ftLastWriteTime.dwHighDateTime), int(info.ftLastWriteTime.dwLowDateTime))
        _require(not attributes & 0x400 and bool(attributes & 0x10) is record["directory"]
                 and (record["directory"] or result[4] == 1),
                 "STORE_NATIVE_NONREPARSE_SINGLELINK")
        pin = record.get("pin")
        if pin is not None:
            _require(result[:3] == (pin["volume_serial"], pin["file_id"], pin["final_path"])
                     and (record.get("postimage") is True or result[3] == pin["attributes"]),
                     "STORE_NATIVE_PHYSICAL_PIN")
        original = record.get("first_observation")
        if original is None:
            record["first_observation"] = result
        else:
            _require(result[:3] == original[:3] and result[4] == original[4]
                     and (record.get("postimage") is True or result[3] == original[3]),
                     "STORE_NATIVE_PERMANENT_IDENTITY_DRIFT")
        record["last_observation"] = result
        return result

    def _store_open_handle_v1(self, owned, path, directory, *, pin=None, name=None):
        _require(type(_NATIVE_BINDINGS_V1) is dict and type(self) is InstalledFileCustody,
                 "STORE_NATIVE_ORIGINAL_BINDING_OWNER")
        binding = _NATIVE_BINDINGS_V1.get(id(self))
        _require(type(binding) is MappingProxyType and binding.get("owner") is self
                 and binding.get("class") is InstalledFileCustody,
                 "STORE_NATIVE_ORIGINAL_LOAD_BINDING_NOT_RETAINED")
        guard = binding.get("guard")
        load = vars(InstalledFileCustody).get("_load_native")
        _require(type(guard) is FunctionType and type(load) is FunctionType and
                 guard.__globals__ is globals() and guard.__code__ is binding["guard_code"]
                 and guard.__closure__ is binding["guard_closure"] and
                 any(type(code) is CodeType and code is guard.__code__
                     for code in load.__code__.co_consts),
                 "STORE_NATIVE_ORIGINAL_LOAD_GUARD_CODE")
        binding = guard()
        record = {"path": path, "name": name, "directory": directory, "pin": pin,
            "open_entered": True, "open_returned": False, "raw_open_result": None,
            "handle": None, "acquired": False, "unknown": True, "disposed": False,
            "close_entered": False, "close_returned": False, "first_observation": None,
            "last_observation": None, "reads": []}
        owned["handles"].append(record)
        # Mutable DB/journal files need READ|WRITE sharing. DELETE sharing stays off.
        returned = binding["apis"]["CreateFileW"][0](binding["methods"]["_store_winpath_v1"][1](path), 0x80000000, 3,
            None, 3, 0x00200000 | (0x02000000 if directory else 0), None)
        record["open_returned"], record["raw_open_result"] = True, returned
        if returned is None or returned == ct.c_void_p(-1).value:
            record["unknown"] = False
            raise binding["methods"]["_error"][1](self)
        record["handle"], record["acquired"], record["unknown"] = returned, True, False
        binding["methods"]["_store_observe_handle_v1"][1](self, record)
        return record

    def _store_full_raw_v1(self, record, *, expected=None):
        _require(type(_NATIVE_BINDINGS_V1) is dict and type(self) is InstalledFileCustody,
                 "STORE_NATIVE_ORIGINAL_BINDING_OWNER")
        binding = _NATIVE_BINDINGS_V1.get(id(self))
        _require(type(binding) is MappingProxyType and binding.get("owner") is self
                 and binding.get("class") is InstalledFileCustody,
                 "STORE_NATIVE_ORIGINAL_LOAD_BINDING_NOT_RETAINED")
        guard = binding.get("guard")
        load = vars(InstalledFileCustody).get("_load_native")
        _require(type(guard) is FunctionType and type(load) is FunctionType and
                 guard.__globals__ is globals() and guard.__code__ is binding["guard_code"]
                 and guard.__closure__ is binding["guard_closure"] and
                 any(type(code) is CodeType and code is guard.__code__
                     for code in load.__code__.co_consts),
                 "STORE_NATIVE_ORIGINAL_LOAD_GUARD_CODE")
        binding = guard()
        before = binding["methods"]["_store_observe_handle_v1"][1](self, record)
        size, chunks = before[5], []
        event = {"entered": True, "returned": False, "EOF_count": 0,
                 "raw": None, "replayed_raw": None}
        record["reads"].append(event)
        for pass_index in range(2):
            offset = ct.c_longlong()
            if not binding["apis"]["SetFilePointerEx"][0](record["handle"], 0, ct.byref(offset), 0):
                raise binding["methods"]["_error"][1](self)
            _require(offset.value == 0, "STORE_NATIVE_REWIND")
            chunks, remaining = [], size
            while remaining:
                requested = min(65536, remaining)
                buffer, count = ct.create_string_buffer(requested), wt.DWORD()
                if not binding["apis"]["ReadFile"][0](record["handle"], buffer, requested,
                                             ct.byref(count), None):
                    raise binding["methods"]["_error"][1](self)
                _require(0 < count.value <= requested, "STORE_NATIVE_PREMATURE_EOF")
                chunks.append(buffer.raw[:count.value])
                remaining -= count.value
            for unused in range(2):
                buffer, count = ct.create_string_buffer(1), wt.DWORD()
                if not binding["apis"]["ReadFile"][0](record["handle"], buffer, 1, ct.byref(count), None):
                    raise binding["methods"]["_error"][1](self)
                _require(count.value == 0, "STORE_NATIVE_EOF2")
                event["EOF_count"] += 1
            raw = b"".join(chunks)
            _require(len(raw) == size, "STORE_NATIVE_FULL_LENGTH")
            if pass_index == 0:
                event["raw"] = raw
            else:
                event["replayed_raw"] = raw
                _require(raw == event["raw"], "STORE_NATIVE_ORIGINAL_RAW_REPLAY")
        _require(binding["methods"]["_store_observe_handle_v1"][1](self, record) == before,
                 "STORE_NATIVE_METADATA_DURING_FULL_REPLAY")
        if expected is not None:
            _require(type(expected) is bytes and event["raw"] == expected,
                     "STORE_NATIVE_EXACT_ORIGINAL_PREIMAGE_RAW")
        event["returned"] = True
        return event["raw"]

    def _store_absent_sidecars_v1(self, owned, *, identity_absent):
        _require(type(_NATIVE_BINDINGS_V1) is dict and type(self) is InstalledFileCustody,
                 "STORE_NATIVE_ORIGINAL_BINDING_OWNER")
        binding = _NATIVE_BINDINGS_V1.get(id(self))
        _require(type(binding) is MappingProxyType and binding.get("owner") is self
                 and binding.get("class") is InstalledFileCustody,
                 "STORE_NATIVE_ORIGINAL_LOAD_BINDING_NOT_RETAINED")
        guard = binding.get("guard")
        load = vars(InstalledFileCustody).get("_load_native")
        _require(type(guard) is FunctionType and type(load) is FunctionType and
                 guard.__globals__ is globals() and guard.__code__ is binding["guard_code"]
                 and guard.__closure__ is binding["guard_closure"] and
                 any(type(code) is CodeType and code is guard.__code__
                     for code in load.__code__.co_consts),
                 "STORE_NATIVE_ORIGINAL_LOAD_GUARD_CODE")
        binding = guard()
        names = ("application.sqlite3-wal", "application.sqlite3-shm")
        if identity_absent:
            names += ("store_identity.json",)
        for name in names:
            path = ntpath.join(owned["contract"]["root"], name)
            result = binding["apis"]["GetFileAttributesW"][0](binding["methods"]["_store_winpath_v1"][1](path))
            _require(result == 0xFFFFFFFF and ct.get_last_error() in (2, 3),
                     "STORE_NATIVE_EXACT_ABSENT_SIDECAR")

    def acquire_original_store_native_resources_v1(self, *, original_custody,
            original_verification, original_store, verifier_ref, native_contract,
            original_preimage_files):
        _require(type(_NATIVE_BINDINGS_V1) is dict and type(self) is InstalledFileCustody,
                 "STORE_NATIVE_ORIGINAL_BINDING_OWNER")
        binding = _NATIVE_BINDINGS_V1.get(id(self))
        _require(type(binding) is MappingProxyType and binding.get("owner") is self
                 and binding.get("class") is InstalledFileCustody,
                 "STORE_NATIVE_ORIGINAL_LOAD_BINDING_NOT_RETAINED")
        guard = binding.get("guard")
        load = vars(InstalledFileCustody).get("_load_native")
        _require(type(guard) is FunctionType and type(load) is FunctionType and
                 guard.__globals__ is globals() and guard.__code__ is binding["guard_code"]
                 and guard.__closure__ is binding["guard_closure"] and
                 any(type(code) is CodeType and code is guard.__code__
                     for code in load.__code__.co_consts),
                 "STORE_NATIVE_ORIGINAL_LOAD_GUARD_CODE")
        binding = guard()
        binding["methods"]["_store_native_caller_v1"][1](self, original_custody, original_verification,
            original_store, verifier_ref, "assert_original_closed_store_migration_action_v1")
        _require(self._store_native_owner is None, "STORE_NATIVE_ACQUIRE_ONCE")
        _require(type(native_contract) is dict and set(native_contract) == {
            "schema_version", "source4_ref", "verifier_ref", "root", "backup_directory",
            "scope5", "persistent_store", "directories", "files",
            "runtime_qualification_ref", "actual_write_permission_ref"},
            "STORE_NATIVE_CLOSED_CONTRACT")
        _require(native_contract["schema_version"] ==
                 "mas-original-existing-store-native-resource-contract/0.1-source-proposed"
                 and native_contract["verifier_ref"] == verifier_ref,
                 "STORE_NATIVE_CONTRACT_VERSION_SOURCE")
        root, backup = native_contract["root"], native_contract["backup_directory"]
        _require(type(root) is str and type(backup) is str and ntpath.isabs(root)
                 and ntpath.isabs(backup) and _absolute(root) != _absolute(backup)
                 and not _inside(backup, root), "STORE_NATIVE_OWNER_ROOTS")
        dirs = tuple(_pin(row, True) for row in native_contract["directories"])
        files = tuple(_pin(row, False) for row in native_contract["files"])
        expected = dict(original_preimage_files)
        _require(tuple(expected) == ("application.sqlite3", "application.sqlite3.owner",
                                    "application.sqlite3-journal")
                 and len(files) == 3 and len({_absolute(row["path"]) for row in dirs}) == len(dirs),
                 "STORE_NATIVE_EXACT_THREE_ORIGINALS")
        names = {ntpath.basename(row["path"]): row for row in files}
        _require(set(names) == set(expected) and all(_absolute(row["path"]) ==
                 _absolute(ntpath.join(root, name)) and row["bytes"] == len(expected[name])
                 and row["sha256"] == hashlib.sha256(expected[name]).hexdigest()
                 for name, row in names.items()), "STORE_NATIVE_EXACT_DB3_PATH_PINS")
        by_path = {_absolute(row["path"]): row for row in dirs}
        needed = set()
        for base in (root, backup):
            current = ntpath.normpath(base)
            while True:
                needed.add(_absolute(current))
                parent = ntpath.dirname(current)
                if _absolute(parent) == _absolute(current):
                    break
                current = parent
        _require(set(by_path) == needed, "STORE_NATIVE_ALL_AND_ONLY_ROOT_BACKUP_ANCESTORS")
        target_paths = {_absolute(row["path"]) for row in files}
        _require(not any(not row["directory"] and row["acquired"] and not row["disposed"]
                         and _absolute(row["pin"]["path"]) in target_paths
                         for row in self._states),
                 "STORE_NATIVE_MUTABLE_TARGET_OVERLAPS_IMMUTABLE_MEMBER")
        owned = {"owner": original_store, "verification": original_verification,
            "custody": original_custody, "contract": native_contract, "handles": [],
            "files": {}, "backups": {}, "lock": None, "lock_fd": None, "lock_handle": None,
            "db": None, "identity": None, "lock_record": None, "first_error": None, "errors": [], "close_consumed": False,
            "close_returned": False, "unknown": False, "postimage": None}
        # Retain the real acquired-prefix owner before the first native effect.
        self._store_native_owner = owned
        vars(original_store)["_original_store_native_owner"] = owned
        try:
            for path in sorted(by_path, key=lambda value: (len(value), value)):
                pin = by_path[path]
                binding["methods"]["_store_open_handle_v1"][1](self, owned, pin["path"], True, pin=pin)
            binding["methods"]["_store_absent_sidecars_v1"][1](self, owned, identity_absent=True)
            for name in expected:
                record = binding["methods"]["_store_open_handle_v1"][1](self, owned, names[name]["path"], False,
                                                    pin=names[name], name=name)
                owned["files"][name] = record
                binding["methods"]["_store_full_raw_v1"][1](self, record, expected=expected[name])
            _require(expected["application.sqlite3-journal"][:8] == b"\0" * 8,
                     "STORE_NATIVE_JOURNAL_HOT_OR_UNSUPPORTED")
            return None
        except BaseException as error:
            owned["first_error"] = error
            raise

    def assert_original_store_native_resources_v1(self, *, original_custody,
            original_verification, original_store, verifier_ref, phase,
            original_observation=None):
        _require(type(_NATIVE_BINDINGS_V1) is dict and type(self) is InstalledFileCustody,
                 "STORE_NATIVE_ORIGINAL_BINDING_OWNER")
        binding = _NATIVE_BINDINGS_V1.get(id(self))
        _require(type(binding) is MappingProxyType and binding.get("owner") is self
                 and binding.get("class") is InstalledFileCustody,
                 "STORE_NATIVE_ORIGINAL_LOAD_BINDING_NOT_RETAINED")
        guard = binding.get("guard")
        load = vars(InstalledFileCustody).get("_load_native")
        _require(type(guard) is FunctionType and type(load) is FunctionType and
                 guard.__globals__ is globals() and guard.__code__ is binding["guard_code"]
                 and guard.__closure__ is binding["guard_closure"] and
                 any(type(code) is CodeType and code is guard.__code__
                     for code in load.__code__.co_consts),
                 "STORE_NATIVE_ORIGINAL_LOAD_GUARD_CODE")
        binding = guard()
        binding["methods"]["_store_native_caller_v1"][1](self, original_custody, original_verification,
            original_store, verifier_ref, "assert_original_closed_store_migration_action_v1")
        import io
        import msvcrt
        import sqlite3
        owned = self._store_native_owner
        _require(type(owned) is dict and owned["owner"] is original_store
                 and owned["verification"] is original_verification
                 and owned["custody"] is original_custody and not owned["close_consumed"]
                 and vars(original_store).get("_original_store_native_owner") is owned,
                 "STORE_NATIVE_SAME_RETAINED_PARTIAL_OWNER")
        values = vars(original_store)
        if phase in ("identity_created", "after_commit"):
            _require(values["_closed_existing_migration_outcome"]["commit_returned"] is True,
                     "STORE_NATIVE_POSTIMAGE_ONLY_AFTER_ACTUAL_COMMIT_RETURN")
            for name in ("application.sqlite3", "application.sqlite3-journal"):
                owned["files"][name]["postimage"] = True
        for record in owned["handles"]:
            binding["methods"]["_store_observe_handle_v1"][1](self, record)
        lock = values.get("_lock")
        _require(type(lock) is io.BufferedRandom and values.get("_migration_lock_returned") is True
                 and values["_owned_resource_closes"][1]["resource"] is lock
                 and not values["_owned_resource_closes"][1]["enter_consumed"],
                 "STORE_NATIVE_ACTUAL_ORIGINAL_LOCK_OBJECT_LEDGER")
        fd = lock.fileno()
        handle = msvcrt.get_osfhandle(fd)
        borrowed = {"handle": handle, "raw_open_result": handle, "acquired": True,
            "disposed": False, "unknown": False, "directory": False,
            "pin": owned["files"]["application.sqlite3.owner"]["pin"],
            "first_observation": owned["files"]["application.sqlite3.owner"]["first_observation"],
            "reads": []}
        binding["methods"]["_store_observe_handle_v1"][1](self, borrowed)
        if owned["lock"] is None:
            owned["lock"], owned["lock_fd"], owned["lock_handle"] = lock, fd, handle
            owned["lock_record"] = borrowed
        _require(owned["lock"] is lock and fd == owned["lock_fd"]
                 and handle == owned["lock_handle"], "STORE_NATIVE_RETAINED_LOCK_DESCRIPTOR")
        if phase in ("backup_created", "identity_created"):
            _require(type(original_observation) is tuple and len(original_observation) == 2,
                     "STORE_NATIVE_ORIGINAL_BACKUP_CREATOR_PAIR")
            name, writer = original_observation
            _require(type(name) is str and type(writer) is io.BufferedWriter,
                     "STORE_NATIVE_FIXED_CREATE_NEW_WRITER")
            if phase == "backup_created":
                _require(name in owned["files"] and name not in owned["backups"],
                         "STORE_NATIVE_EXACT_NEW_BACKUP_ONCE")
                path = ntpath.join(owned["contract"]["backup_directory"], name)
                original_raw = owned["files"][name]["reads"][0]["raw"]
            else:
                _require(name == "store_identity.json" and owned["identity"] is None
                         and values["_closed_existing_migration_outcome"]["commit_returned"],
                         "STORE_NATIVE_NEW_IDENTITY_ONCE_AFTER_COMMIT")
                path = ntpath.join(owned["contract"]["root"], name)
                original_raw = values["_closed_existing_migration_face"]["original_identity_raw"]
            handle = msvcrt.get_osfhandle(writer.fileno())
            creator = {"handle": handle, "raw_open_result": handle, "acquired": True,
                "disposed": False, "unknown": False, "directory": False,
                "pin": None, "first_observation": None}
            observed = binding["methods"]["_store_observe_handle_v1"][1](self, creator)
            _require(observed[2] == binding["methods"]["_store_winpath_v1"][1](path),
                     "STORE_NATIVE_CREATE_NEW_WRITER_FINAL_PATH")
            record = binding["methods"]["_store_open_handle_v1"][1](self, owned, path, False, name=name)
            _require(record["first_observation"][:5] == observed[:5],
                     "STORE_NATIVE_SAME_CREATE_NEW_BACKUP_FILE_ID")
            binding["methods"]["_store_full_raw_v1"][1](self, record, expected=original_raw)
            if phase == "backup_created":
                owned["backups"][name] = record
            else:
                owned["identity"] = record
            return None
        _require(type(phase) is str and phase in ("before_write", "after_commit"),
                 "STORE_NATIVE_EXACT_ASSERTION_PHASE")
        db = values.get("_db")
        if db is not None:
            # Association is the fixed owning connect + held nonreplaceable path.
            # Python Connection does not expose its internal native descriptor.
            _require(type(db) is sqlite3.Connection and values.get("_migration_connect_returned") is True
                     and values.get("_migration_original_connection") is db
                     and values["_owned_resource_closes"][0]["resource"] is db
                     and not values["_owned_resource_closes"][0]["enter_consumed"],
                     "STORE_NATIVE_ORIGINAL_CONNECTION_LEDGER")
            if owned["db"] is None:
                owned["db"] = db
            _require(owned["db"] is db, "STORE_NATIVE_SAME_ORIGINAL_CONNECTION")
        if phase == "before_write":
            binding["methods"]["_store_absent_sidecars_v1"][1](self, owned, identity_absent=True)
            if db is not None:
                _require(set(owned["backups"]) == set(owned["files"]),
                         "STORE_NATIVE_THREE_BACKUPS_BEFORE_DB_WRITE")
            for name, record in owned["files"].items():
                original_raw = record["reads"][0]["raw"]
                current = owned["lock_record"] if name == "application.sqlite3.owner" else record
                binding["methods"]["_store_full_raw_v1"][1](self, current, expected=original_raw)
            for name, record in owned["backups"].items():
                binding["methods"]["_store_full_raw_v1"][1](self, record, expected=owned["files"][name]["reads"][0]["raw"])
            return None
        _require(db is not None and values["_closed_existing_migration_outcome"]["commit_returned"]
                 and original_observation is values["_closed_existing_migration_outcome"]["postimage_api"],
                 "STORE_NATIVE_ACTUAL_POSTCOMMIT_ORIGINAL_API_OBJECT")
        binding["methods"]["_store_absent_sidecars_v1"][1](self, owned, identity_absent=False)
        rows = []
        for name, record in owned["files"].items():
            current = owned["lock_record"] if name == "application.sqlite3.owner" else record
            raw = binding["methods"]["_store_full_raw_v1"][1](self, current)
            if name == "application.sqlite3.owner":
                _require(raw == b"", "STORE_NATIVE_ORIGINAL_EMPTY_OWNER_UNCHANGED")
            if name == "application.sqlite3-journal":
                _require(raw[:8] == b"\0" * 8, "STORE_NATIVE_POSTCOMMIT_COLD_PERSIST_JOURNAL")
            rows.append({"name": name, "raw": raw, "bytes": len(raw),
                         "sha256": hashlib.sha256(raw).hexdigest(),
                         "physical_observation": current["last_observation"]})
        for name, record in owned["backups"].items():
            raw = binding["methods"]["_store_full_raw_v1"][1](self, record, expected=owned["files"][name]["reads"][0]["raw"])
            rows.append({"name": "backup/" + name, "raw": raw, "bytes": len(raw),
                         "sha256": hashlib.sha256(raw).hexdigest(),
                         "physical_observation": record["last_observation"]})
        identity = owned["identity"]
        _require(type(identity) is dict, "STORE_NATIVE_RETAINED_ORIGINAL_IDENTITY_CREATOR_FILE")
        raw = binding["methods"]["_store_full_raw_v1"][1](self, identity, expected=
            values["_closed_existing_migration_face"]["original_identity_raw"])
        rows.append({"name": "store_identity.json", "raw": raw, "bytes": len(raw),
                     "sha256": hashlib.sha256(raw).hexdigest(),
                     "physical_observation": identity["last_observation"]})
        result = {"files": tuple(rows), "original_partial": original_store,
            "original_lock": lock, "original_connection": db,
            "connection_internal_descriptor_observed": False,
            "independent_checkpoint_acceptance": None}
        owned["postimage"] = result
        return result

    def close_original_store_native_resources_v1(self, *, original_custody,
            original_verification, original_store, verifier_ref):
        _require(type(_NATIVE_BINDINGS_V1) is dict and type(self) is InstalledFileCustody,
                 "STORE_NATIVE_ORIGINAL_BINDING_OWNER")
        binding = _NATIVE_BINDINGS_V1.get(id(self))
        _require(type(binding) is MappingProxyType and binding.get("owner") is self
                 and binding.get("class") is InstalledFileCustody,
                 "STORE_NATIVE_ORIGINAL_LOAD_BINDING_NOT_RETAINED")
        guard = binding.get("guard")
        load = vars(InstalledFileCustody).get("_load_native")
        _require(type(guard) is FunctionType and type(load) is FunctionType and
                 guard.__globals__ is globals() and guard.__code__ is binding["guard_code"]
                 and guard.__closure__ is binding["guard_closure"] and
                 any(type(code) is CodeType and code is guard.__code__
                     for code in load.__code__.co_consts),
                 "STORE_NATIVE_ORIGINAL_LOAD_GUARD_CODE")
        binding = guard()
        binding["methods"]["_store_native_caller_v1"][1](self, original_custody, original_verification,
            original_store, verifier_ref, "close_original_closed_store_migration_native_resources_v1")
        owned = self._store_native_owner
        if owned is None:
            return ()
        _require(owned["owner"] is original_store and owned["verification"] is original_verification,
                 "STORE_NATIVE_CLOSE_SAME_RETAINED_OWNER")
        if owned["close_consumed"]:
            return tuple(owned["errors"])
        owned["close_consumed"] = True
        for record in reversed(owned["handles"]):
            if not record["acquired"]:
                if record["unknown"]:
                    owned["unknown"] = True
                    owned["errors"].append(InstalledCustodyRefusal("STORE_NATIVE_ENTERED_HANDLE_UNKNOWN"))
                continue
            if record["close_entered"]:
                continue
            record["close_entered"] = True
            try:
                returned = binding["apis"]["CloseHandle"][0](record["handle"])
                record["close_returned"] = bool(returned)
                if not returned:
                    raise binding["methods"]["_error"][1](self)
                record["disposed"] = True
            except BaseException as error:
                record["unknown"] = owned["unknown"] = True
                owned["errors"].append(error)
        owned["close_returned"] = not owned["unknown"]
        return tuple(owned["errors"])

    def close(self, original_first_cause=None):
        mutable = self._store_native_owner
        _require(mutable is None or (mutable["close_consumed"] and mutable["close_returned"] and not mutable["unknown"]),
                 "LOCAL_MUTABLE_STORE_NATIVE_OWNER_NOT_SETTLED")
        if self._closed_receipt is not None:
            return self._closed_receipt
        _require(not self._close_consumed, "LOCAL_CLOSE_OWNER_PENDING")
        if original_first_cause is not None:
            # Caller chronology precedes cleanup even if this owner observed
            # its own later error before the caller passed the earlier cause.
            if self._first is not original_first_cause:
                previous = (() if self._first is None else (self._first,)) + tuple(self._secondary)
                self._first, self._secondary = original_first_cause, []
                for error in previous:
                    if self._first is None:
                        self._first = error
                    elif error is not self._first and all(error is not e for e in self._secondary):
                        self._secondary.append(error)
        self._close_consumed = True
        if self._native is not None:
            binding = None
            try:
                _require(type(_NATIVE_BINDINGS_V1) is dict and type(self) is InstalledFileCustody,
                         "STORE_NATIVE_ORIGINAL_BINDING_OWNER")
                binding = _NATIVE_BINDINGS_V1.get(id(self))
                _require(type(binding) is MappingProxyType and binding.get("owner") is self
                         and binding.get("class") is InstalledFileCustody,
                         "STORE_NATIVE_ORIGINAL_LOAD_BINDING_NOT_RETAINED")
                guard = binding.get("guard")
                load = vars(InstalledFileCustody).get("_load_native")
                _require(type(guard) is FunctionType and type(load) is FunctionType and
                         guard.__globals__ is globals() and guard.__code__ is binding["guard_code"]
                         and guard.__closure__ is binding["guard_closure"] and
                         any(type(code) is CodeType and code is guard.__code__
                             for code in load.__code__.co_consts),
                         "STORE_NATIVE_ORIGINAL_LOAD_GUARD_CODE")
                binding = guard(original_cleanup=True)
            except BaseException as error:
                binding = None
                # Guard refusal cannot dispatch a helper whose slot/Code may have drifted.
                if self._first is None:
                    self._first = error
                elif error is not self._first and all(error is not e for e in self._secondary):
                    self._secondary.append(error)
                self._native_disposed = False
                for state in self._states:
                    if state["acquired"]:
                        state["unknown"], state["original_error"] = True, error
            if binding is not None:
                # Final same-handle raw/metadata replay before actual close. A failed
                # partial open records only real acquired-prefix observations.
                for state in self._states:
                    if state["acquired"] is not True or state["unknown"] is not False:
                        continue
                    try:
                        if state["directory"]:
                            actual = binding["methods"]["_inspect"][1](self, state)
                            _require(actual == state["first_observation"],
                                     "LOCAL_FINAL_DIRECTORY_DRIFT")
                        else:
                            raw = binding["methods"]["_read"][1](self, state)
                            member_id = state["pin"]["id"]
                            if member_id in self._raw:
                                _require(raw == self._raw[member_id],
                                         "LOCAL_FINAL_ORIGINAL_RAW_DRIFT")
                            else:
                                self._raw[member_id] = raw
                        self._finish_replay_rows.append({
                            "member_id": state["pin"]["id"], "returned": True,
                            "actual_true_eof_count": state["true_eof_count"],
                            "original_error": None})
                    except BaseException as error:
                        binding["methods"]["_keep"][1](self, error)
                        self._finish_replay_rows.append({
                            "member_id": state["pin"]["id"], "returned": False,
                            "actual_true_eof_count": state["true_eof_count"],
                            "original_error": error})
                for state in reversed(self._states):
                    if not state["acquired"]:
                        continue
                    try:
                        _require(state["unknown"] is False and not state["reader_held"] and
                                 not state["dispose_consumed"] and
                                 state["handle"] is state["raw_open_result"],
                                 "LOCAL_CLOSE_KNOWN_ORIGINAL_OWNER_REQUIRED")
                        state["dispose_consumed"], state["close_entered"] = True, True
                        result = binding["apis"]["CloseHandle"][0](state["handle"])
                        state["raw_close_result"] = result
                        state["close_returned"] = bool(result)
                        if not result:
                            raise binding["methods"]["_error"][1](self)
                        state["disposed"] = True
                    except BaseException as error:
                        state["unknown"], state["original_error"] = True, error
                        binding["methods"]["_keep"][1](self, error)
                returned = all(s["unknown"] is False and (
                    s["outcome"] == "KNOWN_NO_HANDLE" or
                    s["acquired"] is True and s["disposed"] is True) for s in self._states)
                if returned and not self._native_dispose_consumed:
                    self._native_dispose_consumed = True
                    try:
                        _require("FreeLibrary" in self._api, "LOCAL_NATIVE_CLOSE_API_NOT_OBSERVED")
                        result = binding["apis"]["FreeLibrary"][0](self._native._handle)
                        self._native_disposed = bool(result)
                        if not result:
                            raise binding["methods"]["_error"][1](self)
                    except BaseException as error:
                        binding["methods"]["_keep"][1](self, error)
                elif not returned:
                    binding["methods"]["_keep"][1](self, InstalledCustodyRefusal("LOCAL_UNKNOWN_OWNER_RETAINED_NOT_DISPOSED"))
        elif self._open_consumed:
            # A failed DLL constructor is not evidence that a DLL was acquired.
            self._native_disposed = None
        all_files_returned = all(s["unknown"] is False and (
            s["outcome"] == "KNOWN_NO_HANDLE" or s["acquired"] and s["disposed"])
            for s in self._states)
        self._closed_receipt = {
            "custody": InstalledFileCustody.observations(self), "replays": tuple(self._replays),
            "finish_replay_rows": tuple(self._finish_replay_rows),
            "native_module_origin": self._native_origin,
            "native_load_entered": self._native_load_entered,
            "native_load_returned": self._native_load_returned,
            "native_load_original_error": self._native_load_error,
            "native_selection_pin": dict(self.roots.kernel32_pin),
            "native_selection_pin_independently_verified_here": False,
            "native_dispose_consumed": self._native_dispose_consumed,
            "native_disposed": self._native_disposed,
            "all_owned_returned": all_files_returned and self._native_disposed is True,
            "first_cause": self._first, "secondary_causes": tuple(self._secondary),
            "installation_qualification_created": False,
            "runtime_qualification_created": False, "reader_qualification_created": False,
            "scientific_ready": False, "release_admitted": False,
            "new_machine_input_allowed": False}
        for error in (() if self._first is None else (self._first,)) + tuple(self._secondary):
            _FAILURES[id(error)] = (error, self._closed_receipt)
        return self._closed_receipt
