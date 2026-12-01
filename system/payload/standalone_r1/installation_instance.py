"""Read the installer's persisted deployment identity; never create or repair it.

This record selects local release bytes. It is not project, Store, execution or
scientific authority. The original installer is its only generation boundary.
"""
from __future__ import annotations

import ctypes
from ctypes import wintypes
from datetime import datetime
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import stat
import uuid

SCHEMA = "mas-installation-instance/1.2"
PROJECTLESS_SCHEMA = "mas-installation-instance/1.3"
PORTABLE_SCHEMAS = (SCHEMA, PROJECTLESS_SCHEMA)
STORE_READER_FIELD = "minimum_store_reader"
LEGACY_APPEND_READER = "mas-agent-run-owner-legacy-append-request-ref/1.0"
ARCHIVE_ALIAS_READER = "mas-original-archive-alias/1.0"
ROLE_PUBLICATION_TAIL = "mas-agent-run-publication-tail/1.0"
COMPACT_COMPONENT_CAPTURE = "mas-canonical-component-native-capture/1.2"
CURRENT_MODEL_OBJECT_READER = "canonical-current-model-object-refs/1.0"
RETIRED_ROLE_PUBLICATION_READER = "mas-retired-canonical-role-publication/1.0"
SIX_AGENT_DECISION_SUPPORT_READER = "mas-six-agent-decision-support/1.0"
ACTUAL_FIRST_MODEL_READER = "mas-actual-first-model-analysis/1.0"
RUNTIME_STATE_READER = "mas-sqlite-runtime-state/1.0"
LCC_SCOPED_INPUTS_READER = "mas-lcc-scoped-service-and-facade-inputs/1.0"
COMPONENT_FIXED_SLOTS_READER = "mas-component-search-fixed-slots/1.0"
EXTENDED_TERMINAL_SCOPE_READER = "mas-lcc-external-insulation-render-terminal-scope/1.0"
NATIVE_SCOPE_READER = "mas-native-selection-origin/1.0"
REVIEWED_REMOVAL_READER = "mas-project-lifecycle-event-scope/1.1"
PACKAGE_ENV_DECLARATION_READER = "mas-package-declared-terminal-operands/1.0"
EXPLICIT_SCAFFOLD_EVENTS_READER = "mas-explicit-replacement-scaffold-events/1.0"
STORE_READER_CAPABILITIES = frozenset((
    EXPLICIT_SCAFFOLD_EVENTS_READER,
    PACKAGE_ENV_DECLARATION_READER,
    REVIEWED_REMOVAL_READER,
    NATIVE_SCOPE_READER,
    EXTENDED_TERMINAL_SCOPE_READER,
    COMPONENT_FIXED_SLOTS_READER,
    LCC_SCOPED_INPUTS_READER,
    RUNTIME_STATE_READER,
    ACTUAL_FIRST_MODEL_READER,
    SIX_AGENT_DECISION_SUPPORT_READER,
    CURRENT_MODEL_OBJECT_READER, RETIRED_ROLE_PUBLICATION_READER,
    "mas-reviewed-legacy-result-view-refs/1.0", 'mas-reviewed-lcc-operands-ref/1.0', 'mas-reviewed-eco-preparation-parent-ref/1.0', 'mas-original-optimization-archive-alias/1.0', 'mas-original-historical-head-archive-alias/1.0',
    "canonical-reviewed-scaffold-result-facts/1.0", "mas-agent-diagnostic/1.1",
    "mas-optimization-append-references/1.0", "mas-optimization-checkpoint-content-refs/1.0", "mas-original-analysis-generation/1.0",
    "mas-saved-candidate-observation/1.1",
    "mas-reviewed-range-source-evidence-refs/1.0", "mas-reviewed-range-input-collections/1.0",
    "mas-reviewed-range-input-collections/1.1",
    "canonical-assessment-head-deltas/2.0", "canonical-model-head-deltas/2.0",
    "canonical-reviewed-model-summary/1.0", "canonical-reviewed-result-domain-refs/1.0",
    "canonical-reviewed-result-facts/1.0", "canonical-reviewed-optimization-result-facts/1.0",
    "mas-agent-run-owner-append-request-ref/1.0",
    "mas-agent-run-owner-binding/1.1", "mas-agent-run-owner-revision-delta/1.0",
    LEGACY_APPEND_READER, ARCHIVE_ALIAS_READER, ROLE_PUBLICATION_TAIL, COMPACT_COMPONENT_CAPTURE,
))
PROJECTLESS_CONFIGURATION = frozenset(("deployment", "lifecycle_profile", "runtime_profile", "runtime_qualification"))
PROJECTLESS_ACTIONS = frozenset(("initialize_new_installation", "initialize_library_pool", "create_new_project",
                                 "recover_existing", "select_existing_project"))
PREVIOUS_SCHEMA = "mas-installation-instance/1.1"
LEGACY_SCHEMA = "mas-installation-instance/1.0"
RECORD_RELATIVE = "standalone_r1/installation_instance.json"
DEPLOYMENT_RELATIVE = "standalone_r1/deployment.json"
MANIFEST_RELATIVE = "standalone_r1/release_artifact_manifest.json"
NATIVE_KEYS = ("volume_serial", "file_index", "nlink", "attributes")
FIELDS = {"schema_version", "installation_id", "created_utc", "created_by_operation_id",
          "selected_utc", "selected_by_operation_id", "deployment_root", "source_origin", "release_artifact",
          "configuration_refs"}


def need(condition, reason):
    if not condition:
        raise ValueError(reason)


def _source_identity(value):
    need(type(value) is dict and set(value) == {"commit", "tree", "members_sha256"}
         and all(type(value[key]) is str and re.fullmatch(pattern, value[key]) for key, pattern in
                 (("commit", r"[0-9a-f]{40}"), ("tree", r"[0-9a-f]{40}"), ("members_sha256", r"[0-9a-f]{64}"))),
         "INSTALLATION_INSTANCE_SOURCE_ORIGIN_REQUIRED")


def _relative(value):
    need(type(value) is str and value and "\\" not in value and ":" not in value
         and not value.startswith("/") and all(part not in ("", ".", "..") for part in value.split("/")),
         "INSTALLATION_INSTANCE_LOCAL_MANIFEST_REQUIRED")
    return PurePosixPath(value)


def _pin(value):
    need(type(value) is dict and set(value) == {"bytes", "sha256"}
         and type(value["bytes"]) is int and value["bytes"] >= 0
         and type(value["sha256"]) is str and re.fullmatch(r"[0-9a-f]{64}", value["sha256"]),
         "INSTALLATION_INSTANCE_EXACT_PIN_REQUIRED")


def validate_store_reader_floor(value):
    need(type(value) is list and bool(value) and all(type(item) is str for item in value)
         and value == sorted(set(value)) and set(value) <= STORE_READER_CAPABILITIES,
         "INSTALLATION_UNSUPPORTED_MINIMUM_STORE_READER")
    return value


def selected_store_reader_floor(runtime, before=None):
    """Only the selected ordinary policy may advance the committed reader floor."""
    need(type(runtime) is dict, "INSTALLATION_EXACT_STORE_READER_POLICY_REQUIRED")
    policy = runtime.get("policy", {})
    need(type(policy) is dict, "INSTALLATION_EXACT_STORE_READER_POLICY_REQUIRED")
    selected = policy.get(STORE_READER_FIELD)
    if STORE_READER_FIELD in policy:
        validate_store_reader_floor(selected)
    prior = () if before is None or STORE_READER_FIELD not in before else validate_store_reader_floor(before[STORE_READER_FIELD])
    need(set(prior) <= set(selected or ()), "INSTALLATION_MINIMUM_STORE_READER_DOWNGRADE_REFUSED")
    required = set()
    if "mas-optimization-checkpoint-content-refs/1.0" in (selected or ()):
        required.add("mas-optimization-append-references/1.0")
    if "mas-reviewed-range-input-collections/1.1" in (selected or ()):
        required.update(("mas-reviewed-range-input-collections/1.0", "mas-reviewed-range-source-evidence-refs/1.0"))
    selected_formats = set(selected or ())
    if selected_formats.intersection(("mas-reviewed-range-input-collections/1.0", "mas-reviewed-range-input-collections/1.1")):
        required.add("mas-reviewed-range-source-evidence-refs/1.0")
    if selected_formats.intersection(("canonical-reviewed-optimization-result-facts/1.0", "mas-saved-candidate-observation/1.1",
                                      "mas-reviewed-range-input-collections/1.0", "mas-reviewed-range-input-collections/1.1")):
        need("reviewed_result_storage" in policy, "INSTALLATION_SELECTED_REVIEWED_STORE_PROFILE_REQUIRED")
    if "legacy_append_request_reader" in policy:
        required.add(LEGACY_APPEND_READER)
    for name in ("model_head_storage", "model_snapshot_storage", "assessment_head_storage", "reviewed_result_storage",
                 "reviewed_lcc_operands_storage", "reviewed_eco_parent_storage"):
        if name in policy:
            choice = policy[name]
            need(type(choice) is dict and type(choice.get("format")) is str,
                 "INSTALLATION_EXACT_STORE_READER_POLICY_REQUIRED")
            required.add(choice["format"])
            if choice["format"] == "canonical-reviewed-result-domain-refs/1.0":
                required.add("canonical-reviewed-result-facts/1.0")
            if "model_summary_source_ref" in choice:
                required.add("canonical-reviewed-model-summary/1.0")
    if "model_snapshot_storage" in policy:
        need(policy["model_snapshot_storage"]["format"] == CURRENT_MODEL_OBJECT_READER
             and (policy.get("model_head_storage") or {}).get("format") == "canonical-model-head-deltas/2.0",
             "INSTALLATION_CURRENT_MODEL_STORAGE_REQUIRES_MODEL_HEAD")
    if RETIRED_ROLE_PUBLICATION_READER in (selected or ()):
        required.add(ARCHIVE_ALIAS_READER)
    need(required <= set(selected or ()), "INSTALLATION_SELECTED_STORE_FORMAT_REQUIRES_READER_FLOOR")
    return {} if selected is None else {STORE_READER_FIELD: list(selected)}


def require_current_store_reader(record):
    """Check the ordinary runtime's writable record formats before opening the Store."""
    role = {"mas-agent-run-owner-append-request-ref/1.0", "mas-agent-run-owner-binding/1.1",
            "mas-agent-run-owner-revision-delta/1.0", ROLE_PUBLICATION_TAIL, SIX_AGENT_DECISION_SUPPORT_READER,
            ACTUAL_FIRST_MODEL_READER, LCC_SCOPED_INPUTS_READER, COMPONENT_FIXED_SLOTS_READER,
            EXTENDED_TERMINAL_SCOPE_READER, NATIVE_SCOPE_READER, REVIEWED_REMOVAL_READER, PACKAGE_ENV_DECLARATION_READER,
            EXPLICIT_SCAFFOLD_EVENTS_READER}
    need(STORE_READER_FIELD in record and role <= set(validate_store_reader_floor(record[STORE_READER_FIELD])),
         "INSTALLATION_NORMAL_RUNTIME_STORE_READER_FLOOR_REQUIRED")


def validate_store_successor_profiles(lifecycle, runtime):
    policy = runtime.get("policy", {})
    choice = policy.get("legacy_append_request_reader")
    continuity = lifecycle.get("store_successor_ref")
    required = LEGACY_APPEND_READER in policy.get(STORE_READER_FIELD, ())
    need(required == (choice is not None) == (continuity is not None),
         "INSTALLATION_STORE_SUCCESSOR_PROFILES_REQUIRED")
    if required:
        reader = choice["continuity_ref"]
        _pin({key: continuity[key] for key in ("bytes", "sha256")})
        _pin({key: reader[key] for key in ("bytes", "sha256")})
        need(all(continuity[key] == reader[key] for key in ("bytes", "sha256")),
             "INSTALLATION_STORE_SUCCESSOR_PROFILE_JOIN_CHANGED")
    need(ARCHIVE_ALIAS_READER not in policy.get(STORE_READER_FIELD, ()) or required,
         "INSTALLATION_ARCHIVE_ALIAS_REQUIRES_STORE_SUCCESSOR")


def validate_instance(value, runtime_root, expected_source_identity=None):
    """Validate already-read immutable facts; this function performs no I/O."""
    need(type(value) is dict and value.get("schema_version") in (LEGACY_SCHEMA, PREVIOUS_SCHEMA, *PORTABLE_SCHEMAS)
         and set(value) - {STORE_READER_FIELD} == FIELDS | ({"root_layout"} if value["schema_version"] in PORTABLE_SCHEMAS else set()),
         "INSTALLATION_INSTANCE_RECORD_REQUIRED")
    if STORE_READER_FIELD in value:
        need(value["schema_version"] == PROJECTLESS_SCHEMA, "INSTALLATION_STORE_READER_REQUIRES_PROJECTLESS_INSTANCE")
        validate_store_reader_floor(value[STORE_READER_FIELD])
    identifier = value["installation_id"]
    need(type(identifier) is str, "INSTALLATION_INSTANCE_UUID_REQUIRED")
    try:
        parsed = uuid.UUID(identifier)
    except (ValueError, AttributeError) as error:
        raise ValueError("INSTALLATION_INSTANCE_UUID_REQUIRED") from error
    need(parsed.version == 4 and str(parsed) == identifier, "INSTALLATION_INSTANCE_UUID_REQUIRED")
    for key in ("created_utc", "selected_utc"):
        try:
            when = datetime.fromisoformat(value[key].replace("Z", "+00:00"))
        except (ValueError, TypeError, AttributeError) as error:
            raise ValueError("INSTALLATION_INSTANCE_UTC_REQUIRED") from error
        need(when.utcoffset() is not None and when.utcoffset().total_seconds() == 0,
             "INSTALLATION_INSTANCE_UTC_REQUIRED")
    for key in ("created_by_operation_id", "selected_by_operation_id"):
        need(type(value[key]) is str and 0 < len(value[key]) <= 300 and "\x00" not in value[key],
             "INSTALLATION_INSTANCE_INSTALL_OPERATION_REQUIRED")
    root = value["deployment_root"]
    need(type(root) is dict and set(root) == {"path", "native_identity"}
         and type(root["path"]) is str and Path(root["path"]).is_absolute()
         and os.path.normcase(os.path.abspath(root["path"])) == os.path.normcase(os.path.abspath(runtime_root))
         and ".." not in Path(root["path"]).parts,
         "INSTALLATION_INSTANCE_DEPLOYMENT_ROOT_MISMATCH")
    native = root["native_identity"]
    need(type(native) is dict and set(native) == set(NATIVE_KEYS)
         and all(type(native[key]) is int and native[key] >= 0 for key in NATIVE_KEYS)
         and native["attributes"] & 0x10 and not native["attributes"] & 0x400,
         "INSTALLATION_INSTANCE_NATIVE_DIRECTORY_REQUIRED")
    _source_identity(value["source_origin"])
    if expected_source_identity is not None:
        _source_identity(expected_source_identity)
        need(value["source_origin"] == expected_source_identity,
             "INSTALLATION_INSTANCE_SELECTED_SOURCE_MISMATCH")
    artifact = value["release_artifact"]
    need(type(artifact) is dict and set(artifact) == {"artifact_id", "manifest"}
         and type(artifact["artifact_id"]) is str and re.fullmatch(r"[A-Za-z0-9_.:-]{1,200}", artifact["artifact_id"]),
         "INSTALLATION_INSTANCE_SELECTED_RELEASE_REQUIRED")
    manifest = artifact["manifest"]
    need(type(manifest) is dict and set(manifest) == {"relative_path", "bytes", "sha256"},
         "INSTALLATION_INSTANCE_LOCAL_MANIFEST_REQUIRED")
    _relative(manifest["relative_path"])
    need(manifest["relative_path"] == MANIFEST_RELATIVE, "INSTALLATION_INSTANCE_FIXED_RELEASE_MANIFEST_REQUIRED")
    _pin({key: manifest[key] for key in ("bytes", "sha256")})
    config = value["configuration_refs"]
    need(type(config) is dict and "deployment" in config and set(config) <= {"deployment", "shared_evidence_pool_bootstrap", "lifecycle_profile", "runtime_profile", "runtime_qualification", "builtin_scaffold_catalogue", "builtin_service_package"}
         and type(config["deployment"]) is dict
         and set(config["deployment"]) == {"relative_path", "bytes", "sha256"}
         and config["deployment"]["relative_path"] == DEPLOYMENT_RELATIVE,
         "INSTALLATION_INSTANCE_EXACT_DEPLOYMENT_PROFILE_REQUIRED")
    _pin({key: config["deployment"][key] for key in ("bytes", "sha256")})
    if "shared_evidence_pool_bootstrap" in config:
        need(value["schema_version"] in (PREVIOUS_SCHEMA, SCHEMA), "INSTALLATION_INSTANCE_POOL_RECEIPT_REQUIRES_1_1")
        receipt = config["shared_evidence_pool_bootstrap"]
        need(type(receipt) is dict and set(receipt) == {"workspace_relative_path", "bytes", "sha256"},
             "INSTALLATION_INSTANCE_EXACT_POOL_RECEIPT_REQUIRED")
        _relative(receipt["workspace_relative_path"])
        _pin({key: receipt[key] for key in ("bytes", "sha256")})
    if value["schema_version"] in PORTABLE_SCHEMAS:
        required = PROJECTLESS_CONFIGURATION - {"deployment"}
        if value["schema_version"] == PROJECTLESS_SCHEMA:
            need(set(config) == PROJECTLESS_CONFIGURATION, "INSTALLATION_EXACT_PROJECTLESS_CONFIGURATION_REQUIRED")
        else:
            required |= {"builtin_scaffold_catalogue"}
        for name in sorted(required):
            ref = config.get(name)
            need(type(ref) is dict and set(ref) == {"relative_path", "bytes", "sha256"},
                 "INSTALLATION_INDEPENDENT_QUALIFIED_PROFILE_REQUIRED:" + name)
            _relative(ref["relative_path"])
            _pin({key: ref[key] for key in ("bytes", "sha256")})
        if "builtin_service_package" in config:
            ref = config["builtin_service_package"]
            need(type(ref) is dict and set(ref) == {"relative_path", "bytes", "sha256"},
                 "INSTALLATION_EXACT_BUILTIN_SERVICE_DATA_REQUIRED")
            _relative(ref["relative_path"])
            _pin({key: ref[key] for key in ("bytes", "sha256")})
        validate_root_layout(value["root_layout"], value["deployment_root"])
    else:
        need(not {"lifecycle_profile", "runtime_profile", "runtime_qualification", "builtin_scaffold_catalogue", "builtin_service_package"}.intersection(config), "LEGACY_INSTALLATION_LIFECYCLE_PROFILE_UNSELECTED")
    return value


def _logical_root(value):
    path = Path(value)
    need(os.name == "nt" and path.is_absolute() and path.drive.endswith(":")
         and ".." not in path.parts and not str(path).startswith(("\\\\?\\", "\\\\.\\")),
         "INSTALLATION_INSTANCE_LOCAL_WINDOWS_ROOT_REQUIRED")
    return Path(os.path.abspath(path))


def _native(path):
    return "\\\\?\\" + str(path)


def _no_reparse(path):
    for part in reversed((path, *path.parents)):
        need(not getattr(os.lstat(_native(part)), "st_file_attributes", 0) & 0x400,
             "INSTALLATION_INSTANCE_REPARSE_REFUSED")


def _directory_identity(path, *, receipt_identity=False):
    # The same native identity fields as the original installer custody code.
    class FileTime(ctypes.Structure):
        _fields_ = [("low", wintypes.DWORD), ("high", wintypes.DWORD)]
    class Information(ctypes.Structure):
        _fields_ = [("attributes", wintypes.DWORD), ("created", FileTime), ("accessed", FileTime),
                    ("written", FileTime), ("volume", wintypes.DWORD), ("size_high", wintypes.DWORD),
                    ("size_low", wintypes.DWORD), ("links", wintypes.DWORD),
                    ("index_high", wintypes.DWORD), ("index_low", wintypes.DWORD)]
    api = ctypes.WinDLL("kernel32", use_last_error=True)
    api.CreateFileW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, wintypes.LPVOID,
                               wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE]
    api.CreateFileW.restype = wintypes.HANDLE
    api.GetFileInformationByHandle.argtypes = [wintypes.HANDLE, ctypes.POINTER(Information)]
    api.GetFileInformationByHandle.restype = wintypes.BOOL
    api.CloseHandle.argtypes = [wintypes.HANDLE]
    api.CloseHandle.restype = wintypes.BOOL
    handle = api.CreateFileW(_native(path), 0x80, 3, None, 3, 0x02200000, None)
    if handle == ctypes.c_void_p(-1).value:
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        info = Information()
        if not api.GetFileInformationByHandle(handle, ctypes.byref(info)):
            raise ctypes.WinError(ctypes.get_last_error())
        if receipt_identity:
            # The immutable initializer receipt uses Windows' full file ID.
            # CPython before 3.12 exposes only a 32-bit st_dev on Windows.
            class FileIdInformation(ctypes.Structure):
                _fields_ = [("volume_serial", ctypes.c_ulonglong), ("file_id", ctypes.c_ubyte * 16)]
            api.GetFileInformationByHandleEx.argtypes = [wintypes.HANDLE, ctypes.c_int,
                                                        wintypes.LPVOID, wintypes.DWORD]
            api.GetFileInformationByHandleEx.restype = wintypes.BOOL
            full = FileIdInformation()
            if not api.GetFileInformationByHandleEx(handle, 18, ctypes.byref(full), ctypes.sizeof(full)):
                raise ctypes.WinError(ctypes.get_last_error())
            return {"path": path.as_posix(), "device": int(full.volume_serial),
                    "inode": int.from_bytes(bytes(full.file_id), "little")}
        return dict(zip(NATIVE_KEYS, (int(info.volume), int(info.index_high) << 32 | int(info.index_low),
                                      int(info.links), int(info.attributes))))
    finally:
        if not api.CloseHandle(handle):
            raise ctypes.WinError(ctypes.get_last_error())


def _read_exact(path, expected=None, *, maximum=None):
    _no_reparse(path)
    before = os.lstat(_native(path))
    need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1,
         "INSTALLATION_INSTANCE_ORDINARY_SINGLE_LINK_REQUIRED")
    with open(_native(path), "rb") as stream:
        held = os.fstat(stream.fileno())
        same = lambda info: (info.st_dev, info.st_ino, info.st_nlink)
        need(same(before) == same(held), "INSTALLATION_INSTANCE_PATH_FD_MISMATCH")
        raw = stream.read() if maximum is None else stream.read(maximum + 1)
        after = os.lstat(_native(path))
        need(same(before) == same(after) == same(os.fstat(stream.fileno()))
             and before.st_size == after.st_size == len(raw)
             and before.st_mtime_ns == after.st_mtime_ns,
             "INSTALLATION_INSTANCE_READ_DRIFT")
    if maximum is not None:
        need(len(raw) <= maximum, "INSTALLATION_INSTANCE_RECORD_TOO_LARGE")
    if expected is not None:
        need({"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()} == expected,
             "INSTALLATION_INSTANCE_MANIFEST_PIN_MISMATCH")
    return raw


def _document(raw):
    def pairs(items):
        result = {}
        for key, value in items:
            need(key not in result, "INSTALLATION_INSTANCE_DUPLICATE_JSON_KEY")
            result[key] = value
        return result
    return json.loads(raw.decode("utf-8"), object_pairs_hook=pairs,
                      parse_constant=lambda value: need(False, "INSTALLATION_INSTANCE_NONFINITE_JSON"))


def selected_portable_schema(configuration_refs, lifecycle, runtime):
    """Select the compatible projectless record only from the exact qualified profiles."""
    need(type(configuration_refs) is dict, "INSTALLATION_CONFIGURATION_OBJECT_REQUIRED")
    if set(configuration_refs) != PROJECTLESS_CONFIGURATION:
        historical = PROJECTLESS_CONFIGURATION | {"builtin_scaffold_catalogue"}
        need(set(configuration_refs) in (historical, historical | {"builtin_service_package"}),
             "INSTALLATION_EXACT_PORTABLE_CONFIGURATION_REQUIRED")
        return SCHEMA
    need(type(lifecycle) is dict and lifecycle.get("schema_version") == "mas-qualified-installation-lifecycle/1.0"
         and lifecycle.get("decision") == "accepted_parameterized_original_installation_lifecycle"
         and lifecycle.get("owner") == "multi_agent_system" and lifecycle.get("fixture_only") is False
         and type(lifecycle.get("actions")) is list and len(lifecycle["actions"]) == len(PROJECTLESS_ACTIONS)
         and set(lifecycle["actions"]) == PROJECTLESS_ACTIONS
         and type(runtime) is dict and runtime.get("owner") == "multi_agent_system"
         and runtime.get("fixture_only") is False
         and runtime.get("lifecycle_profile_ref") == configuration_refs["lifecycle_profile"],
         "INSTALLATION_QUALIFIED_PROJECTLESS_LIFECYCLE_REQUIRED")
    pool = (runtime.get("policy") or {}).get("shared_evidence_pool") or {}
    need("uploaded_service_package" in pool.get("record_collections", ()),
         "INSTALLATION_QUALIFIED_UPLOADED_SERVICE_COLLECTION_REQUIRED")
    return PROJECTLESS_SCHEMA


def read_instance_and_profile(runtime_root, expected_source_identity=None):
    """Return the instance and the same exact profile bytes parsed once."""
    root = _logical_root(runtime_root)
    _no_reparse(root)
    value = validate_instance(_document(_read_exact(root / RECORD_RELATIVE, maximum=16384)),
                              root, expected_source_identity)
    need(_directory_identity(root) == value["deployment_root"]["native_identity"],
         "INSTALLATION_INSTANCE_NATIVE_ROOT_CHANGED")
    manifest = value["release_artifact"]["manifest"]
    _read_exact(root / manifest["relative_path"], {key: manifest[key] for key in ("bytes", "sha256")})
    deployment = value["configuration_refs"]["deployment"]
    profile = _document(_read_exact(root / deployment["relative_path"],
                                  {key: deployment[key] for key in ("bytes", "sha256")}))
    need(type(profile) is dict, "INSTALLATION_INSTANCE_DEPLOYMENT_OBJECT_REQUIRED")
    if value["schema_version"] in PORTABLE_SCHEMAS:
        configuration = value["configuration_refs"]
        checked = {}
        for name in ("lifecycle_profile", "runtime_profile", "runtime_qualification", "builtin_scaffold_catalogue"):
            selected_profile = configuration.get(name)
            if selected_profile is not None:
                checked[name] = _read_exact(root / selected_profile["relative_path"],
                    {key: selected_profile[key] for key in ("bytes", "sha256")})
        if value["schema_version"] == PROJECTLESS_SCHEMA:
            selected_runtime = _document(checked["runtime_profile"])
            selected_lifecycle = _document(checked["lifecycle_profile"])
            need(selected_portable_schema(configuration, selected_lifecycle,
                selected_runtime) == PROJECTLESS_SCHEMA,
                "INSTALLATION_PROJECTLESS_PROFILE_SCHEMA_MISMATCH")
            need(selected_store_reader_floor(selected_runtime).get(STORE_READER_FIELD) == value.get(STORE_READER_FIELD),
                 "INSTALLATION_STORE_READER_PROFILE_JOIN_CHANGED")
            validate_store_successor_profiles(selected_lifecycle, selected_runtime)
        need(profile.get("schema_version") == "mas-standalone-fixed-deployment/1.2", "INSTALLATION_LAYOUT_DEPLOYMENT_VERSION_REQUIRED")
        data_root = _logical_root(value["root_layout"]["shared_data_root"]["path"])
        _no_reparse(data_root)
        need(_directory_identity(data_root) == value["root_layout"]["shared_data_root"]["native_identity"],
             "INSTALLATION_INSTANCE_NATIVE_DATA_ROOT_CHANGED")
    return value, profile


def read_instance(runtime_root, expected_source_identity=None):
    """Read exact local installation facts; no generation, repair or fallback."""
    return read_instance_and_profile(runtime_root, expected_source_identity)[0]


LAYOUT_SCHEMA = "mas-installation-root-layout/1.0"
DERIVED_PATHS = {"work": "work", "resources": "resources", "projects": "projects", "reference_pool": "reference_pool"}
PUBLIC_ENTRIES = {"graph": "dynamo/MAS Assessment.dyn", "logical_graph": "dynamo/unified21_identity_r1/graph.dyn",
                  "web_assets": "mas/new_model_display_r5", "web_path": "/model"}


def validate_root_layout(layout, deployment_root):
    """Validate original-installer facts; a layout supplies no Source authority."""
    need(type(layout) is dict and set(layout) == {"schema_version", "app_root", "shared_data_root", "derived", "entries"}
         and layout["schema_version"] == LAYOUT_SCHEMA, "INSTALLATION_EXPLICIT_ROOT_LAYOUT_REQUIRED")
    for role in ("app_root", "shared_data_root"):
        root = layout[role]
        need(type(root) is dict and set(root) == {"path", "native_identity"}
             and type(root["path"]) is str and Path(root["path"]).is_absolute()
             and ".." not in Path(root["path"]).parts, "INSTALLATION_EXPLICIT_ROOT_REQUIRED:" + role)
        identity = root["native_identity"]
        need(type(identity) is dict and set(identity) == set(NATIVE_KEYS)
             and all(type(identity[key]) is int and identity[key] >= 0 for key in NATIVE_KEYS)
             and identity["attributes"] & 0x10 and not identity["attributes"] & 0x400,
             "INSTALLATION_NATIVE_ROOT_IDENTITY_REQUIRED:" + role)
    need(layout["app_root"] == deployment_root, "INSTALLATION_LAYOUT_APP_ROOT_MISMATCH")
    need(Path(layout["app_root"]["path"]) != Path(layout["shared_data_root"]["path"]),
         "INSTALLATION_APP_AND_SHARED_DATA_ROOTS_MUST_DIFFER")
    need(not Path(layout["shared_data_root"]["path"]).is_relative_to(Path(layout["app_root"]["path"])),
         "INSTALLATION_SHARED_DATA_MUST_BE_OUTSIDE_APP_ROOT")
    need(layout["derived"] == DERIVED_PATHS and layout["entries"] == PUBLIC_ENTRIES,
         "INSTALLATION_DERIVED_ROOT_OR_PUBLIC_ENTRY_CHANGED")
    return layout


def prepare_root_layout(*, app_root, shared_data_root, app_identity, shared_data_identity):
    """Original installer supplies freshly held native identities, never dev records.

    This pure configuration generator does not observe identities, create roots,
    initialize a pool/Store, issue authority or activate a deployment.
    """
    from copy import deepcopy
    layout = {"schema_version": LAYOUT_SCHEMA,
        "app_root": {"path": str(_logical_root(app_root)), "native_identity": deepcopy(app_identity)},
        "shared_data_root": {"path": str(_logical_root(shared_data_root)), "native_identity": deepcopy(shared_data_identity)},
        "derived": dict(DERIVED_PATHS), "entries": dict(PUBLIC_ENTRIES)}
    return validate_root_layout(layout, layout["app_root"])


def resolve_installation_layout(record, profile, runtime_root):
    """Resolve paths after the original reader has checked pins and native roots."""
    validate_instance(record, runtime_root)
    if record["schema_version"] in PORTABLE_SCHEMAS:
        need(profile.get("schema_version") == "mas-standalone-fixed-deployment/1.2",
             "INSTALLATION_LAYOUT_DEPLOYMENT_VERSION_REQUIRED")
        layout = validate_root_layout(record["root_layout"], record["deployment_root"])
        app, data = Path(layout["app_root"]["path"]), Path(layout["shared_data_root"]["path"])
        return {"schema_version": LAYOUT_SCHEMA, "app_root": app, "data_root": data,
            "work_root": data / layout["derived"]["work"], "resource_root": data / layout["derived"]["resources"],
            "project_root": data / layout["derived"]["projects"], "pool_root": data / layout["derived"]["reference_pool"],
            "state_root": data / layout["derived"]["work"] / "runtime",
            "graph": app / layout["entries"]["graph"], "web_assets": app / layout["entries"]["web_assets"],
            "web_path": layout["entries"]["web_path"], "legacy_existing_recovery": False}
    # Exact historical installation recovery only; never a new-install default.
    runtime = Path(runtime_root)
    workspace = runtime.parents[2]
    need(workspace / ".bounded/mas_product_integrated_closure_r1/product_runtime_r1" == runtime,
         "LEGACY_EXISTING_INSTALLATION_LAYOUT_MISMATCH")
    return {"schema_version": "mas-existing-installation-layout/1.0", "app_root": runtime,
        "data_root": workspace, "work_root": runtime / "standalone_r1/runtime",
        "resource_root": None, "project_root": None, "pool_root": None, "state_root": runtime / "standalone_r1/runtime",
        "graph": runtime / "dynamo/unified21_identity_r1/graph.dyn",
        "web_assets": runtime / "mas/new_model_display_r5", "web_path": "/model",
        "legacy_existing_recovery": True}


def read_initialized_project_scope(record, profile, runtime_root, *, store_continuity=None, runtime_state=None):
    """Read the expected project through the selected original metadata format.

    The native loader supplies the verified reader modules. This call creates
    no Store writer and supplies no lifecycle or scientific admission.
    """
    need(record.get("schema_version") in PORTABLE_SCHEMAS, "CURRENT_INSTALLED_PROJECT_METADATA_REQUIRED")
    layout = resolve_installation_layout(record, profile, runtime_root)
    data = layout["data_root"]
    _no_reparse(data)
    need(_directory_identity(data) == record["root_layout"]["shared_data_root"]["native_identity"],
         "INSTALLATION_INSTANCE_NATIVE_DATA_ROOT_CHANGED")
    binding = profile["owner_cold_start_binding"]
    need(binding["initialization_receipt_locator"] == "installation/initialized.json"
         and binding["active_project_locator"] == "installation/active-project.json",
         "INSTALLATION_FIXED_STATE_LOCATORS_REQUIRED")
    initialized_path, selector_path = (data / binding[key] for key in
        ("initialization_receipt_locator", "active_project_locator"))
    initialized_raw = _read_exact(initialized_path)
    initialized = _document(initialized_raw)
    need(initialized["data_root_identity"] == _directory_identity(data, receipt_identity=True),
         "INSTALLATION_RUNTIME_DATA_ROOT_CHANGED")
    if store_continuity is None:
        from standalone_r1 import store_continuity
    selected_lifecycle = record["configuration_refs"].get("lifecycle_profile")
    lifecycle = (_document(_read_exact(Path(runtime_root) / selected_lifecycle["relative_path"],
        {key: selected_lifecycle[key] for key in ("bytes", "sha256")})) if selected_lifecycle else {})
    continuity = store_continuity.select(data, record, lifecycle.get(store_continuity.SELECTION))
    sqlite_selected = RUNTIME_STATE_READER in record.get(STORE_READER_FIELD, ())
    if sqlite_selected:
        if runtime_state is None:
            from standalone_r1 import runtime_state
        with store_continuity.read_project_store(data, initialized, continuity) as db:
            _, _, project = runtime_state.selection(db, initialized["original_store"])
        selected_installation_id = initialized["original_store"]["installation_id"]
    else:
        selector_raw = _read_exact(selector_path)
        selector = _document(selector_raw)
        ref = selector["project_creation_receipt_ref"]
        need(type(ref) is dict and set(ref) == {"path", "bytes", "sha256"}, "INSTALLATION_EXACT_PROJECT_RECEIPT_REQUIRED")
        _pin({key: ref[key] for key in ("bytes", "sha256")})
        path = _logical_root(ref["path"])
        need(path.is_relative_to(data), "INSTALLATION_RECEIPT_OUTSIDE_DATA_ROOT_OR_LINKED")
        project = _document(_read_exact(path, {key: ref[key] for key in ("bytes", "sha256")}))
        selected_installation_id = selector["installation_id"]
    scope = store_continuity.project_scope(project, initialized, continuity)
    need(initialized["installation_id"] == selected_installation_id == project["installation_id"] == record["installation_id"],
         "INSTALLATION_PROJECT_RECEIPT_JOIN")
    need(project["store_id"] == initialized["original_store"]["store_id"]
         and scope["schema_version"] == "mas-local-project-scope/1.1"
         and scope["project_id"] == scope["scope"]["project_id"]
         and set(scope["scope"]) == {"project_id", "assessment_session_id", "catalogue_ref"},
         "INSTALLATION_PROJECT_STORE_SCOPE_JOIN")
    need(_read_exact(initialized_path) == initialized_raw
         and (sqlite_selected or _read_exact(selector_path) == selector_raw),
         "INSTALLATION_OR_PROJECT_SELECTION_CHANGED")
    return scope


def installed_evidence_reader(original_reader_class, record, profile, runtime_root, manifest):
    """Locate original refs through installed bytes; retain the original reader.

    The manifest is a locator, not authority. Each caller's full original ref must
    match its selected member. The original verifier still owns Source admission.
    """
    layout = resolve_installation_layout(record, profile, runtime_root)
    need(not layout["legacy_existing_recovery"], "PORTABLE_INSTALLED_LAYOUT_REQUIRED")
    need(type(manifest) is dict and manifest.get("source_origin") == record["source_origin"]
         and type(manifest.get("members")) is list, "INSTALLED_SOURCE_LAYOUT_BINDING_REQUIRED")
    members = {}
    for row in manifest["members"]:
        name = row.get("logical_relative_path")
        need(type(name) is str and name not in members, "INSTALLED_LOGICAL_MEMBER_AMBIGUOUS")
        _relative(row.get("relative_path"))
        _pin({key: row[key] for key in ("bytes", "sha256")})
        members[name] = row
    prefix = ".bounded/mas_product_integrated_closure_r1/product_runtime_r1/"
    physical_aliases = {}
    for row in members.values():
        alias = prefix + row["relative_path"]
        prior = physical_aliases.get(alias)
        need(prior is None or all(prior[key] == row[key] for key in ("bytes", "sha256")),
             "INSTALLED_PHYSICAL_MEMBER_PIN_CONFLICT")
        physical_aliases[alias] = row

    class InstalledEvidenceReader:
        def __init__(self):
            self.root = layout["data_root"]
            self.app_reader = original_reader_class(layout["app_root"])
            self.work_reader = original_reader_class(layout["data_root"])
            self.original_refs = {}

        def resolve_path(self, reference):
            name = reference if isinstance(reference, str) else reference["relative_path"]
            if name in members or name in physical_aliases:
                row = members.get(name, physical_aliases.get(name))
                if not isinstance(reference, str):
                    need(set(reference) == {"relative_path", "bytes", "sha256"} and
                         all(reference[key] == row[key] for key in ("bytes", "sha256")),
                         "INSTALLED_ORIGINAL_REFERENCE_CHANGED")
                return layout["app_root"] / row["relative_path"]
            # The current selector is mutable installer configuration and is
            # authenticated by the original selected-build verifier after read.
            for selected in (record["release_artifact"]["manifest"], record["configuration_refs"]["deployment"]):
                if name == prefix + selected["relative_path"]:
                    if not isinstance(reference, str):
                        need(all(reference[key] == selected[key] for key in ("bytes", "sha256")),
                             "INSTALLED_METADATA_REFERENCE_CHANGED")
                    return layout["app_root"] / selected["relative_path"]
            if name == prefix + "mas/project_demo_context_r1/root_binding/current_context_expected_binding.json":
                return layout["app_root"] / "mas/project_demo_context_r1/root_binding/current_context_expected_binding.json"
            _relative(name)
            work_prefix = (layout["work_root"] / "native/outputs").relative_to(layout["data_root"]).as_posix() + "/"
            need(name.startswith(work_prefix) and "/" not in name[len(work_prefix):]
                 and name.endswith(".json"), "INSTALLED_LOGICAL_MEMBER_NOT_SELECTED")
            return layout["data_root"] / name

        def read(self, reference):
            path = self.resolve_path(reference)
            if path.is_relative_to(layout["app_root"]):
                reader, base = self.app_reader, layout["app_root"]
            else:
                reader, base = self.work_reader, layout["data_root"]
            translated = {**reference, "relative_path": path.relative_to(base).as_posix()}
            value = reader.read(translated)
            self.original_refs[reference["relative_path"]] = dict(reference)
            return value

        @property
        def held(self):
            result = {}
            for name, reference in self.original_refs.items():
                path = self.resolve_path(reference)
                base = layout["app_root"] if path.is_relative_to(layout["app_root"]) else layout["data_root"]
                reader = self.app_reader if base == layout["app_root"] else self.work_reader
                physical = path.relative_to(base).as_posix()
                if physical in reader.held:
                    row = reader.held[physical]
                    result[name] = (dict(reference), *row[1:])
            return result

        def replay(self):
            for role in ("app_root", "shared_data_root"):
                selected = record["root_layout"][role]
                need(_directory_identity(Path(selected["path"])) == selected["native_identity"],
                     "INSTALLED_NATIVE_ROOT_CHANGED:" + role)
            self.app_reader.replay()
            self.work_reader.replay()

        def close(self):
            failures = []
            for reader in (self.app_reader, self.work_reader):
                try:
                    reader.close()
                except BaseException as error:
                    failures.append(error)
            if failures:
                raise BaseExceptionGroup("Original installed evidence reader close failed", failures)

    return InstalledEvidenceReader()


