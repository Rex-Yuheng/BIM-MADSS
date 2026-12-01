"""Explicit normal-entry Source-I/O lease scope; never an authority shortcut."""
from __future__ import annotations

from contextlib import contextmanager, ExitStack
import hashlib
import importlib
import json
from pathlib import Path
import re
import ast
import sys
import types
import threading
from startup_diagnostics_r1 import call, event, measured, work_call

from explicit_source_pool_r1 import (ExplicitSourcePool, SourceScope, InstallationSourceScope, SelectedRuntimeBuildView, authority_held_files_adapter,
                                     logical_source_path, native_io_path, same_source_path, require)

RUNTIME_RELATIVE = ".bounded/mas_product_integrated_closure_r1/product_runtime_r1"
SELECTOR = "mas/project_demo_context_r1/root_binding/current_context_expected_binding.json"
STORE_SUCCESSOR_METADATA = r"standalone_r1/store_successor_continuity/[0-9a-f]{32}\.json"
ORIGINAL_SOURCE_PINS = {'eco_service_intake_candidate.file_custody': (8596, 'f4ede95b9632e2d1336e575ce5f8e0b7d97f4b66a37e62c319405fd59f5c451b'), 'eco_service_owner_r7.authority': (27723, '490f80212eed2b9bfe4afeda4eb87e762435b974585a1567e868aaf305acd46c')}
SCOPED_CALLER_SOURCE_PINS = {
    "new_model_execution_candidate_r1.admission": (15976, "a5f9974a9dcb7246bb0b6b379de3f337bb5ea5d1dd245e2afaac788521ce4299"),
    "new_model_execution_candidate_r1.policy": (19007, "0d85e9e032cb27bdd6977d53988eaebec9074e85d0855d8a05ced106bc6d4865"),
    "new_model_multiwall_r1.admission": (26231, "0170603c18aeebf463d965ce17b0f8e0d0fa0e8407b60f3f8079f1e6bd9a99ee"),
    "new_model_eco_execution_r1.admission": (12587, "ecc72c509ee8c0586e0174f3425deb48a4d678d6accbd334fcb1851503dc6eb9"),
    "eco_cost_execution_r7.adapter": (33701, "ec4e7b55775c513c9ac30efc579c2e09c973400735992419d55c8beb50f2c4f8"),
}
# The old byte pins remain compatibility provenance only. These finite caller
# names now get their current Code expectations from the selected build view.
SCOPED_CALLER_MODULES = tuple(SCOPED_CALLER_SOURCE_PINS)
DEPENDENCY_MODULE = "runtime_dependency_closure_r1"
_ACTIVE = None
_ACTIVE_ROOT_MEMBERS = None
_ACTIVE_INSTALLATION = None
_ACTIVE_SOURCE_INPUTS = None
_ACTIVE_ACQUISITION = None
RECOVERY_MODULE = "unexpected_termination_recovery_r1"
NORMAL_HISTORY_MODULE = "normal_history_prefix_reader_r1"
MAS_ACCEPTING_THREAD = "01a1231f-1198-7da1-8706-848a8a19423c"
ROOT_DELIVERY_ISSUER = {"owner": "structure_control_plane", "role": "Root",
                        "thread_id": "01a1231f-0068-7a00-b17e-4a00e7dd78ff"}
ORDINARY_QUALIFICATION_ISSUER = {'owner': 'structure_control_plane', 'role': 'Root', 'thread_id': '01a1c276-670d-78a1-a1cd-d2dbc5490221'}
GENERIC_RESTART_HISTORY_PIN = (11985, "4887feaa77e0de9a509c062069aea717aa2b2560b0546fd2e0697bb78aa0534b")
GENERIC_RESTART_HISTORICAL_IMPLEMENTATION = {"relative_path": RUNTIME_RELATIVE + "/standalone_runtime_r1/normal_history_prefix_reader_r1.py",
    "bytes": 56951, "sha256": "099f6b918b9cf07ab2aa0e491a967d515987affdcbba46d71fe780710ae8731d"}
# Original fixed MAS publications and Root deliveries. They are issued outside
# the Root Git projection; their byte refs come from the original six-key
# acceptance, never from a current-directory search or caller-selected file.
RUNTIME_COMMIT_PUBLICATIONS = (
    ("mas/observation_proxy_extension_r2/root_binding/ACCEPTED_OBSERVATION_PROXY_BINDING_R2.json",
     "mas-observation-proxy-accepted-binding/1.0",
     "mas/observation_proxy_extension_r2/root_binding/ROOT_OBSERVATION_PROXY_DELIVERY_R2.json",
     "root-observation-proxy-delivery/1.0"),
    ("mas/web_context_assets_extension_r1/root_binding/ACCEPTED_WEB_CONTEXT_ASSETS_BINDING_R1.json",
     "mas-web-context-assets-accepted-binding/1.0",
     "mas/web_context_assets_extension_r1/root_binding/ROOT_WEB_CONTEXT_ASSETS_DELIVERY_R1.json",
     "root-web-context-assets-delivery/1.0"),
)


def selected_runtime_build_view():
    require(_ACTIVE is not None, "SOURCE_POOL_CURRENT_BUILD_CUSTODY_REQUIRED")
    return _ACTIVE.selected_runtime_build()


def installation_instance_and_profile():
    """Reuse the exact installed binding held by this original Source lifetime."""
    require(_ACTIVE is not None and _ACTIVE_INSTALLATION is not None,
            "INSTALLED_ARTIFACT_CURRENT_SOURCE_CUSTODY_REQUIRED")
    _ACTIVE._check_scope()
    return _ACTIVE_INSTALLATION


def installed_software_path(reference):
    """Resolve a declared software dependency under this installed lifetime.

    The owning loader still retains and validates its complete package. This
    mapping supplies no business input route and has no development fallback.
    """
    require(_ACTIVE is not None and _ACTIVE.artifact_layout is not None,
            "INSTALLED_SOFTWARE_ACTIVE_ARTIFACT_REQUIRED")
    _ACTIVE._check_scope()
    local = _ACTIVE.artifact_layout.local_ref(reference["relative_path"])
    require(all(local[key] == reference[key] for key in ("bytes", "sha256")),
            "INSTALLED_SOFTWARE_DEPENDENCY_PIN_CHANGED")
    return _ACTIVE.artifact_layout.physical_path(_ACTIVE.runtime_root, reference["relative_path"])


def borrow_retained_source_files(root, references):
    """Use the active original holder; unselected compatibility stays original."""
    pool = _ACTIVE
    if pool is None or pool.artifact_layout is None:
        return None
    pool._check_scope()
    require(same_source_path(root, pool.root), "RETAINED_SOURCE_ACTIVE_ROOT_MISMATCH")
    paths = []
    for reference in references:
        exact = {key: reference[key] for key in ("relative_path", "bytes", "sha256")}
        # Unselected business/history inputs remain with their original reader.
        # A selected software ref must never fall back after mapping failure.
        if exact["relative_path"] not in pool.refs and exact["relative_path"] not in pool.artifact_layout.local_refs:
            continue
        installed_software_path(exact)
        paths.append(exact["relative_path"])
    if not paths:
        return None
    adapter = authority_held_files_adapter(pool=pool, original_class=pool.custody.HeldFiles)
    return adapter(pool.io_root, tuple(dict.fromkeys(paths)))


def _runtime_commit_document(raw):
    # Original production_owner_bridge.core.document closed JSON semantics.
    def pairs(items):
        value = {}
        for key, item in items:
            require(key not in value, "OWNER_BRIDGE_DUPLICATE_JSON_KEY")
            value[key] = item
        return value
    value = json.loads(raw.decode("utf-8"), object_pairs_hook=pairs,
        parse_constant=lambda _: require(False, "OWNER_BRIDGE_FINITE_JSON_REQUIRED"))
    require(type(value) is dict, "OWNER_BRIDGE_JSON_OBJECT_REQUIRED")
    return value


def _installation_source_barrier(pool, view, record, retained):
    """Verify the independently installed shipped-Code qualification, no project facts."""
    require(record["schema_version"] in ("mas-installation-instance/1.2", "mas-installation-instance/1.3")
            and record["installation_id"] == pool.scope.installation_id
            and record["source_origin"] == dict(view.source_identity), "INSTALLATION_SOURCE_SCOPE_CHANGED")
    ref = record["configuration_refs"]["lifecycle_profile"]
    holder = retained.enter_context(pool.custody.HeldFiles(native_io_path(pool.runtime_root), [ref["relative_path"]]))
    raw = holder.raw[ref["relative_path"]]
    require(len(raw) == ref["bytes"] and hashlib.sha256(raw).hexdigest() == ref["sha256"], "INSTALLED_LIFECYCLE_QUALIFICATION_PIN_CHANGED")
    profile = _runtime_commit_document(raw)
    require(profile.get("schema_version") == "mas-qualified-installation-lifecycle/1.0"
            and profile.get("fixture_only") is False
            and profile.get("decision") == "accepted_parameterized_original_installation_lifecycle"
            and profile.get("owner") == "multi_agent_system"
            and (set(profile.get("actions", [])) == {"initialize_new_installation", "initialize_library_pool",
                "create_new_project", "recover_existing", "select_existing_project"}
                if record["schema_version"] == "mas-installation-instance/1.3" else set(profile.get("actions", [])) in (
                {"initialize_new_installation", "create_new_project", "recover_existing"},
                {"initialize_new_installation", "create_new_project", "recover_existing", "select_existing_project"})),
            "INSTALLED_QUALIFIED_SOFTWARE_LIFECYCLE_REQUIRED")
    if 'closed_store_backup' in profile:
        capability = profile['closed_store_backup']
        require(type(capability) is dict and set(capability) == {
            'schema_version', 'action', 'source_mode', 'activation_allowed', 'selected_plan_ref'}
            and {key: capability[key] for key in capability if key != 'selected_plan_ref'} == {
            'schema_version': 'mas-closed-store-backup-capability/1.0',
            'action': 'closed_store_backup', 'source_mode': 'normal_closed_read_only',
            'activation_allowed': False} and capability.get('activation_allowed') is False,
            'INSTALLATION_CLOSED_STORE_BACKUP_CAPABILITY_REQUIRED')
        reference = capability['selected_plan_ref']
        require(type(reference) is dict and set(reference) == {'path', 'bytes', 'sha256'}
            and type(reference['path']) is str and bool(reference['path'])
            and type(reference['bytes']) is int and 0 < reference['bytes'] <= 65536
            and type(reference['sha256']) is str and len(reference['sha256']) == 64
            and all(char in '0123456789abcdef' for char in reference['sha256']),
            'INSTALLATION_CLOSED_STORE_BACKUP_CAPABILITY_REQUIRED')
    refs = profile.get("qualified_code_refs")
    require(type(refs) is list and refs and len({item.get("relative_path") for item in refs}) == len(refs),
            "INSTALLED_LIFECYCLE_EXACT_QUALIFIED_CODE_REQUIRED")
    holders, code = [holder], {}
    for original_ref in refs:
        require(type(original_ref) is dict and set(original_ref) == {"relative_path", "bytes", "sha256"},
                "INSTALLED_LIFECYCLE_EXACT_CODE_REFERENCE_REQUIRED")
        local = pool.artifact_layout.local_ref(original_ref["relative_path"])
        require(all(original_ref[key] == local[key] for key in ("bytes", "sha256")), "INSTALLED_LIFECYCLE_QUALIFIED_CODE_SELECTION_CHANGED")
        held, held_key = _retain_installed_software(pool, retained, original_ref)
        content = held.raw[held_key]
        require(len(content) == original_ref["bytes"] and hashlib.sha256(content).hexdigest() == original_ref["sha256"],
                "INSTALLED_LIFECYCLE_QUALIFIED_CODE_BYTES_CHANGED")
        holders.append(held)
        code[original_ref["relative_path"]] = (dict(original_ref), held, held_key)
    pool.installation_qualification = (dict(ref), raw, holder, tuple(holders))
    pool.installation_qualified_code = code
    pool.installation_retained_stack = retained


def _retain_installed_software(pool, retained, reference):
    """Join exact selected Code to the original locked Source lease mechanism.

    Installer metadata outside the selected Code set keeps original custody.
    No validation fact, result or mutable project data is cached here.
    """
    name = reference['relative_path']
    selected = pool.refs.get(name)
    local = (pool.artifact_layout.local_ref(name) if selected is not None
             else pool.artifact_layout.installed_ref(name))
    require(all(local[key] == reference[key] for key in ('bytes', 'sha256')),
            'INSTALLED_LIFECYCLE_QUALIFIED_CODE_SELECTION_CHANGED')
    if selected is not None:
        require(selected == reference, 'INSTALLED_LIFECYCLE_SELECTED_SOURCE_CHANGED')
        adapter = authority_held_files_adapter(pool=pool, original_class=pool.custody.HeldFiles)
        return retained.enter_context(adapter(pool.io_root, (name,))), name
    key = local['relative_path']
    return retained.enter_context(pool.custody.HeldFiles(
        native_io_path(pool.runtime_root), (key,))), key


def replay_installation_source():
    require(_ACTIVE is not None and type(_ACTIVE.scope) is InstallationSourceScope,
            "INSTALLED_SOFTWARE_SOURCE_LIFETIME_REQUIRED")
    _ACTIVE._check_scope()
    for holder in _ACTIVE.installation_qualification[3]:
        holder.replay()


def read_installed_lifecycle_profile(reference):
    require(_ACTIVE is not None and type(_ACTIVE.scope) is InstallationSourceScope,
            "INSTALLED_SOFTWARE_SOURCE_LIFETIME_REQUIRED")
    selected, raw, holder, _holders = _ACTIVE.installation_qualification
    require(reference == selected, "INDEPENDENT_INSTALLED_LIFECYCLE_PROFILE_REQUIRED")
    _ACTIVE._check_scope()
    holder.replay()
    return raw


def installed_lifecycle_ports():
    """Each child binds its own original held Source; no parent object transfer."""
    replay_installation_source()
    record, profile = installation_instance_and_profile()
    instances = sys.modules["installation_instance"]
    locations = instances.resolve_installation_layout(record, profile, _ACTIVE.runtime_root)
    name = RUNTIME_RELATIVE + "/standalone_r1/installation_initializer.py"
    require(name in _ACTIVE.installation_qualified_code, "ORIGINAL_INITIALIZER_NOT_IN_QUALIFIED_CODE")
    reference, holder, local = _ACTIVE.installation_qualified_code[name]
    holder.replay()
    package_root = str(_ACTIVE.runtime_root)
    if package_root not in sys.path:
        sys.path.insert(0, package_root)
    module = importlib.import_module("standalone_r1.installation_initializer")
    expected = _ACTIVE.artifact_layout.physical_path(_ACTIVE.runtime_root, name)
    require(same_source_path(module.__file__, expected), "ORIGINAL_INITIALIZER_INSTALLED_ORIGIN_CHANGED")
    _verify_loaded_source(module, holder.raw[local], str(expected))
    return {"module": module, "installation_record": record, "profile": profile, "layout": locations,
            "read_exact": read_installed_lifecycle_profile, "source_check": replay_installation_source,
            "read_builtin_reference_data": read_builtin_reference_data}


def selected_builtin_reference_data_ref(name="builtin_scaffold_catalogue"):
    """Installed immutable DATA selection only; never opens ZIP/pool/Store."""
    require(name in {"builtin_scaffold_catalogue", "builtin_service_package"},
            "BUILTIN_REFERENCE_DATA_CLOSED_SELECTION_REQUIRED")
    replay_installation_source()
    record, _profile = installation_instance_and_profile()
    reference = record["configuration_refs"].get(name)
    if reference is None:
        require(record["schema_version"] == "mas-installation-instance/1.3" or name == "builtin_service_package",
                "BUILTIN_SCAFFOLD_DATA_SELECTION_REQUIRED")
        return None
    local = _ACTIVE.artifact_layout.installed_ref(reference["relative_path"])
    require(local == reference, "BUILTIN_REFERENCE_DATA_INSTALLER_SELECTION_CHANGED")
    return dict(reference)


def read_builtin_reference_data(name="builtin_scaffold_catalogue"):
    """Selected held DATA bytes for explicit bootstrap, never a calculation read."""
    reference = selected_builtin_reference_data_ref(name)
    if reference is None:
        return None
    pool = _ACTIVE
    cached = getattr(pool, "builtin_reference_data", None)
    if cached is None:
        cached = pool.builtin_reference_data = {}
    if name not in cached:
        local = pool.artifact_layout.installed_ref(reference["relative_path"])
        holder = pool.installation_retained_stack.enter_context(pool.custody.HeldFiles(
            native_io_path(pool.runtime_root), [local["relative_path"]]))
        raw = holder.raw[local["relative_path"]]
        require(len(raw) == reference["bytes"] and hashlib.sha256(raw).hexdigest() == reference["sha256"],
                "BUILTIN_REFERENCE_DATA_HELD_BYTES_CHANGED")
        cached[name] = (dict(reference), raw, holder)
    selected = cached[name]
    require(selected[0] == reference, "BUILTIN_REFERENCE_DATA_LIFETIME_SELECTION_CHANGED")
    selected[2].replay()
    return {"data_ref": dict(reference), "raw": selected[1], "data_kind": name}


def load_installed_runtime_helper():
    replay_installation_source()
    name = RUNTIME_RELATIVE + "/mas/material_pipeline_integration_r1/installation_runtime.py"
    require(name in _ACTIVE.installation_qualified_code, "ORIGINAL_RUNTIME_HELPER_NOT_IN_QUALIFIED_CODE")
    reference, holder, local = _ACTIVE.installation_qualified_code[name]
    holder.replay()
    module = importlib.import_module("material_pipeline_integration_r1.installation_runtime")
    expected = _ACTIVE.artifact_layout.physical_path(_ACTIVE.runtime_root, name)
    require(same_source_path(module.__file__, expected), "ORIGINAL_RUNTIME_HELPER_INSTALLED_ORIGIN_CHANGED")
    _verify_loaded_source(module, holder.raw[local], str(expected))
    return module


def load_installed_lifecycle_helper():
    replay_installation_source()
    name = RUNTIME_RELATIVE + "/standalone_r1/installation_lifecycle.py"
    require(name in _ACTIVE.installation_qualified_code, "ORIGINAL_LIFECYCLE_HELPER_NOT_IN_QUALIFIED_CODE")
    reference, holder, local = _ACTIVE.installation_qualified_code[name]
    holder.replay()
    module = importlib.import_module("standalone_r1.installation_lifecycle")
    expected = _ACTIVE.artifact_layout.physical_path(_ACTIVE.runtime_root, name)
    require(same_source_path(module.__file__, expected), "ORIGINAL_LIFECYCLE_HELPER_INSTALLED_ORIGIN_CHANGED")
    _verify_loaded_source(module, holder.raw[local], str(expected))
    return module


def load_installed_recovery_helper():
    replay_installation_source()
    name = RUNTIME_RELATIVE + "/standalone_runtime_r1/unexpected_termination_recovery_r1.py"
    require(name in _ACTIVE.installation_qualified_code, "ORIGINAL_RECOVERY_HELPER_NOT_IN_QUALIFIED_CODE")
    _reference, holder, local = _ACTIVE.installation_qualified_code[name]
    holder.replay()
    module = importlib.import_module("unexpected_termination_recovery_r1")
    expected = _ACTIVE.artifact_layout.physical_path(_ACTIVE.runtime_root, name)
    require(same_source_path(module.__file__, expected), "ORIGINAL_RECOVERY_HELPER_INSTALLED_ORIGIN_CHANGED")
    _verify_loaded_source(module, holder.raw[local], str(expected))
    return module


def installed_ordinary_runtime_ports():
    """Original Root proof and held authority, separate from creator3."""
    replay_installation_source()
    pool = _ACTIVE
    cached = getattr(pool, "installation_ordinary", None)
    if cached is not None:
        return cached["ports"]
    record, profile = installation_instance_and_profile()
    policy_ref = record["configuration_refs"]["runtime_profile"]
    require(profile["owner_cold_start_binding"]["ordinary_runtime_profile_ref"] == policy_ref,
            "INDEPENDENT_ORDINARY_RUNTIME_POLICY_SELECTION_CHANGED")
    holders, raw_cache, held_cache = [], {}, {}
    deferred = set()
    # One inverse over the actually selected Source members. The artifact also
    # contains private runtimes and generated metadata; these do not become
    # ordinary Code through delivery.
    selected_by_local = {}
    for name, selected_ref in pool.refs.items():
        local = pool.artifact_layout.local_ref(name)
        require(all(local[key] == selected_ref[key] for key in ("bytes", "sha256")),
                "ORDINARY_RUNTIME_SELECTED_SOURCE_PIN_CHANGED")
        require(local["relative_path"] not in selected_by_local, "ORDINARY_RUNTIME_SELECTED_SOURCE_ALIAS")
        selected_by_local[local["relative_path"]] = (name, dict(local))
    metadata_by_local = {}
    for name in ("runtime_profile", "runtime_qualification"):
        reference = record["configuration_refs"][name]
        local = pool.artifact_layout.installed_ref(reference["relative_path"])
        require(local == reference, "ORDINARY_RUNTIME_SELECTED_METADATA_PIN_CHANGED")
        metadata_by_local[local["relative_path"]] = local

    def local_reference(reference, original_logical=False):
        if original_logical:
            return pool.artifact_layout.local_ref(reference["relative_path"])
        selected = selected_by_local.get(reference["relative_path"])
        local = selected[1] if selected is not None else metadata_by_local.get(reference["relative_path"])
        require(local is not None, "ORDINARY_RUNTIME_UNSELECTED_RESOURCE_REFUSED")
        return local

    def read_held(reference, *, original_logical=False):
        require(type(reference) is dict and set(reference) == {"relative_path", "bytes", "sha256"},
                "ORDINARY_RUNTIME_EXACT_FILE_REFERENCE_REQUIRED")
        local = local_reference(reference, original_logical)
        require(all(reference[key] == local[key] for key in ("bytes", "sha256")), "ORDINARY_RUNTIME_SELECTED_MEMBER_PIN_CHANGED")
        key = (local["relative_path"], local["bytes"], local["sha256"])
        if key not in raw_cache:
            selected = selected_by_local.get(local["relative_path"])
            source = pool.refs[selected[0]] if selected is not None else local
            held, held_key = _retain_installed_software(pool, pool.installation_retained_stack, source)
            content = held.raw[held_key]
            require(len(content) == local["bytes"] and hashlib.sha256(content).hexdigest() == local["sha256"],
                    "ORDINARY_RUNTIME_HELD_BYTES_CHANGED")
            holders.append(held)
            held_cache[key] = held
            raw_cache[key] = content
        return raw_cache[key]

    selection_ref = record["configuration_refs"]["runtime_qualification"]
    selection = _runtime_commit_document(read_held(selection_ref))
    require(set(selection) == {"runtime_qualification_ref", "root_source"}, "ORDINARY_RUNTIME_CLOSED_EXTERNAL_SELECTION_REQUIRED")
    # Reuse the original projection grammar; authority is the independently
    # installed selection, never this detached metadata view or policy bytes.
    root = SelectedRuntimeBuildView._from_projection(selection["root_source"], runtime_relative=RUNTIME_RELATIVE,
                                                    context={"scope_kind": "ordinary_root_qualification"})
    qualification_ref = selection["runtime_qualification_ref"]
    require(root.member_ref(qualification_ref["relative_path"]) == qualification_ref,
            "ORDINARY_RUNTIME_QUALIFICATION_NOT_IN_ORIGINAL_ROOT_SOURCE")
    qualification_raw = read_held(qualification_ref, original_logical=True)
    members = [row for row in root.root_members if row["installed_relative_to_workspace"] == qualification_ref["relative_path"]]
    require(len(members) == 1 and hashlib.sha1(b"blob " + str(len(qualification_raw)).encode("ascii") + b"\0" + qualification_raw).hexdigest() == members[0]["git_blob"],
            "ORDINARY_RUNTIME_ORIGINAL_ROOT_GIT_BLOB_CHANGED")
    qualification = _runtime_commit_document(qualification_raw)
    policy_raw = read_held(policy_ref)
    sealed_policy = _runtime_commit_document(policy_raw)
    allowed = {ref["relative_path"]: ref for ref in sealed_policy.get("source_files", [])}
    legacy_reader = sealed_policy.get("policy", {}).get("legacy_append_request_reader")
    continuity_names = {name for name in allowed if re.fullmatch(STORE_SUCCESSOR_METADATA, name)}
    if legacy_reader is not None:
        continuity = legacy_reader["continuity_ref"]
        name = continuity["relative_path"]
        require(continuity_names == {name} and allowed[name] == continuity
                and name not in selected_by_local and pool.artifact_layout.installed_ref(name) == continuity,
                "ORDINARY_RUNTIME_UNSELECTED_STORE_SUCCESSOR_METADATA")
        metadata_by_local[name] = continuity
    else:
        require(not continuity_names, "ORDINARY_RUNTIME_UNEXPECTED_STORE_SUCCESSOR_METADATA")

    def check(selected, policy):
        replay_installation_source()
        require(selected == policy_ref and policy == sealed_policy, "ORDINARY_RUNTIME_SELECTED_POLICY_CHANGED")
        require(set(qualification) == {"schema_version", "issuer", "decision", "owner", "fixture_only", "policy_ref",
                "qualified_code_refs", "ordinary_runtime_ports", "scientific_admission", "production_solver_authorized"}
            and qualification["schema_version"] == 'structure-qualified-installed-ordinary-runtime/1.1'
            and qualification["issuer"] == ORDINARY_QUALIFICATION_ISSUER and qualification["fixture_only"] is False
            and qualification["owner"] == "multi_agent_system"
            and qualification["decision"] == "qualified_exact_parameterized_original_ordinary_runtime"
            and qualification["policy_ref"] == policy_ref
            and qualification["scientific_admission"] == "original_independent_scientific_and_candidate_gates"
            and qualification["production_solver_authorized"] is False, "ORIGINAL_ROOT_ORDINARY_RUNTIME_QUALIFICATION_REQUIRED")
        refs, operations = policy.get("qualified_code_refs"), policy.get("ordinary_runtime_ports")
        require(type(refs) is list and refs and len({ref["relative_path"] for ref in refs}) == len(refs)
            and qualification["qualified_code_refs"] == refs and qualification["ordinary_runtime_ports"] == operations
            and type(operations) is list and operations and len(set(operations)) == len(operations)
            and all(type(operation) is str and re.fullmatch(r"[^\s*?]+", operation) for operation in operations),
            "ORDINARY_RUNTIME_EXACT_QUALIFIED_CODE_AND_PORTS_REQUIRED")
        for ref in refs:
            require(allowed.get(ref["relative_path"]) == ref, "ORDINARY_RUNTIME_CODE_NOT_IN_SELECTED_SOURCE_FILES")
            original = selected_by_local.get(ref["relative_path"])
            require(original is not None and original[1] == ref and
                    all(pool.refs[original[0]][key] == ref[key] for key in ("bytes", "sha256")),
                    "ORDINARY_RUNTIME_CODE_NOT_IN_SEALED_SELECTED_SOURCE")
            read_held(ref)
        for holder in holders:
            holder.replay()

    check(policy_ref, sealed_policy)

    def read_exact(reference):
        require(_ACTIVE is pool, "ORDINARY_RUNTIME_ORIGINAL_SOURCE_LIFETIME_CHANGED")
        pool._check_scope()
        require(type(reference) is dict and set(reference) == {"relative_path", "bytes", "sha256"} and
                (reference == policy_ref or allowed.get(reference["relative_path"]) == reference),
                "ORDINARY_RUNTIME_UNSELECTED_RESOURCE_REFUSED")
        require(reference["relative_path"] not in deferred,
                "ORDINARY_RUNTIME_HISTORICAL_READ_SCOPE_REQUIRED")
        content = read_held(reference)
        local = local_reference(reference)
        held_cache[(local["relative_path"], local["bytes"], local["sha256"])].replay()
        return content

    ports = {"ordinary_policy_ref": dict(policy_ref), "read_exact": read_exact, "ordinary_source_check": check}
    template = sealed_policy["policy"]
    storage = "canonical_role_publication_predecessor_storage"
    if storage in template:
        require(template[storage] == "mas-historical-predecessor-read-scope/1.0",
                "ORDINARY_RUNTIME_HISTORICAL_STORAGE_UNSUPPORTED")
        package = "material_pipeline_integration_r1"
        modules = {}
        for leaf in ("installed_runtime_admission", "historical_role_publication"):
            path = "mas/" + package + "/" + leaf + ".py"
            require(path in {ref["relative_path"] for ref in sealed_policy["qualified_code_refs"]},
                    "ORDINARY_RUNTIME_HISTORICAL_READER_CODE_NOT_QUALIFIED")
            raw = read_exact(allowed[path])
            module = importlib.import_module(package + "." + leaf)
            expected = pool.runtime_root / path
            require(same_source_path(module.__file__, expected), "ORDINARY_RUNTIME_HISTORICAL_CODE_ORIGIN_CHANGED")
            _verify_loaded_source(module, raw, str(expected))
            modules[leaf] = module
        grammar = modules["historical_role_publication"]
        bundles = modules["installed_runtime_admission"].predecessor_bundle_roster(
            template, sealed_policy["source_files"], sealed_policy["qualified_code_refs"], read_exact)
        selectors = {ref["relative_path"]: ref for ref in template["canonical_role_publication_predecessors"]}
        for ref in (ref for bundle in bundles.values() for ref in bundle):
            name = ref["relative_path"]
            require(name in selected_by_local and selected_by_local[name][1] == ref,
                    "ORDINARY_RUNTIME_HISTORICAL_MEMBER_NOT_IN_ARTIFACT")
            deferred.add(name)

        @contextmanager
        def historical_predecessor_read_scope(selector_ref):
            require(type(selector_ref) is dict and type(selector_ref.get("relative_path")) is str,
                    "ORDINARY_RUNTIME_HISTORICAL_SELECTOR_NOT_SELECTED")
            name = selector_ref["relative_path"]
            require(selectors.get(name) == selector_ref, "ORDINARY_RUNTIME_HISTORICAL_SELECTOR_NOT_SELECTED")
            selector = _runtime_commit_document(read_exact(selector_ref))
            member_refs = [selector_ref, selector["ordinary_policy"]["retained_ref"],
                           *(selector[key] for key in grammar.FIELDS - {"schema_version", "ordinary_policy"})]
            members = {ref["relative_path"]: ref for ref in member_refs}
            thread = threading.get_ident()
            active = True
            with ExitStack() as retained:
                local_raw = {}

                def check_scope():
                    require(active and threading.get_ident() == thread and _ACTIVE is pool,
                            "ORDINARY_RUNTIME_HISTORICAL_READ_SCOPE_CLOSED_OR_CHANGED")
                    pool._check_scope()

                def read_member(reference):
                    check_scope()
                    require(type(reference) is dict and type(reference.get("relative_path")) is str,
                            "ORDINARY_RUNTIME_HISTORICAL_MEMBER_OUTSIDE_BUNDLE")
                    name = reference["relative_path"]
                    require(members.get(name) == reference, "ORDINARY_RUNTIME_HISTORICAL_MEMBER_OUTSIDE_BUNDLE")
                    if name not in deferred:
                        return read_exact(reference)
                    if name not in local_raw:
                        held = retained.enter_context(pool.custody.HeldFiles(native_io_path(pool.runtime_root), (name,)))
                        raw = held.raw[name]
                        require((len(raw), hashlib.sha256(raw).hexdigest()) == (reference["bytes"], reference["sha256"]),
                                "ORDINARY_RUNTIME_HISTORICAL_HELD_BYTES_CHANGED")
                        local_raw[name] = raw
                    return local_raw[name]

                try:
                    yield read_member
                    check_scope()
                    read_exact(selector_ref)
                finally:
                    active = False
                    local_raw.clear()

        ports["historical_predecessor_read_scope"] = historical_predecessor_read_scope
    pool.installation_ordinary = {"ports": ports, "root": root}
    return ports


def bind_installed_project_runtime():
    ports = installed_lifecycle_ports()
    return ports["module"].bind_runtime_profile(ports["profile"], installation_record=ports["installation_record"],
        layout=ports["layout"], read_exact=ports["read_exact"], source_check=ports["source_check"])


def selected_installation_catalogue_ref():
    """Use the shipped qualified21 catalogue; never a caller supplied ID/default."""
    replay_installation_source()
    view = _ACTIVE.selected_runtime_build()
    names = ("mas/unified_assessment_r1/catalogue/selected_catalogue.json",
             "mas/unified_assessment_r1/catalogue/canonical_identity.py")
    refs = tuple(view.runtime_ref(name) for name in names)
    adapter = authority_held_files_adapter(pool=_ACTIVE, original_class=_ACTIVE.custody.HeldFiles)
    with adapter(_ACTIVE.io_root, tuple(ref["relative_path"] for ref in refs)) as held:
        catalogue = _runtime_commit_document(held.raw[refs[0]["relative_path"]])
        module = _selected_runtime_module("unified_assessment_r1.catalogue.canonical_identity", names[1],
                                         _ACTIVE.runtime_root, view, held)
        module.validate_catalogue(catalogue)
        require(type(catalogue.get("selected_ref")) is dict, "INSTALLED_CATALOGUE_FORMAL_REFERENCE_REQUIRED")
        held.replay()
        return dict(catalogue["selected_ref"])


def _runtime_commit_barrier(pool, view, retained, *, installation=None):
    """Retain original commit publications before any normal Owner entry.

    This is the original six-field acceptance/delivery join, not a replacement
    for the owning admissions or scientific gates. Incomplete/unknown commits
    never publish _ACTIVE. No whole Root vector is rederived or rehashed here.
    """
    if type(pool.scope) is InstallationSourceScope:
        record, _profile = (installation or _ACTIVE_INSTALLATION) if (installation or _ACTIVE_INSTALLATION) is not None else (None, None)
        require(record is not None, "INSTALLATION_SOURCE_COMMIT_RECORD_REQUIRED")
        return _installation_source_barrier(pool, view, record, retained)
    def read(name):
        adapter = authority_held_files_adapter(pool=pool, original_class=pool.custody.HeldFiles)
        held = adapter(pool.io_root, [name])
        try:
            retained.enter_context(held)
        except BaseException:
            held.__exit__(*sys.exc_info())
            raise
        return held.raw[name]
    scope = pool.scope
    pool._check_scope(scope)
    for acceptance, accepted_schema, delivery_name, delivery_schema in RUNTIME_COMMIT_PUBLICATIONS:
        accepted_raw = read(RUNTIME_RELATIVE + "/" + acceptance)
        accepted = work_call("parse", _runtime_commit_document, accepted_raw, work_input_bytes=len(accepted_raw))
        require(type(accepted) is dict and set(accepted) == {
                "schema_version", "status", "accepted_by_thread_id", "root_commit", "root_tree", "delivery_ref"} and
                accepted["schema_version"] == accepted_schema and
                accepted["status"] == "accepted_independent_root_readback" and
                accepted["accepted_by_thread_id"] == MAS_ACCEPTING_THREAD and
                accepted["root_commit"] == view.source_identity["commit"] and
                accepted["root_tree"] == view.source_identity["tree"],
                "SOURCE_POOL_ORIGINAL_MAS_CURRENT_COMMIT_REQUIRED")
        ref = accepted["delivery_ref"]
        name = RUNTIME_RELATIVE + "/" + delivery_name
        require(type(ref) is dict and set(ref) == {"relative_path", "bytes", "sha256"} and
                ref["relative_path"] == name and type(ref["bytes"]) is int and ref["bytes"] > 0 and
                type(ref["sha256"]) is str and re.fullmatch("[a-f0-9]{64}", ref["sha256"]),
                "SOURCE_POOL_ORIGINAL_FIXED_ROOT_DELIVERY_REF_REQUIRED")
        raw = read(name)
        require(len(raw) == ref["bytes"] and
                work_call("hash", hashlib.sha256, raw, work_input_bytes=len(raw)).hexdigest() == ref["sha256"],
                "SOURCE_POOL_CURRENT_ROOT_DELIVERY_BYTE_PIN_CHANGED")
        delivery = work_call("parse", _runtime_commit_document, raw, work_input_bytes=len(raw))
        require(type(delivery) is dict and set(delivery) == {
                "schema_version", "issuer", "current_binding", "root_source", "policy_ref", "nonrevocation_ref"} and
                delivery["schema_version"] == delivery_schema and delivery["issuer"] == ROOT_DELIVERY_ISSUER and
                type(delivery["root_source"]) is dict and
                delivery["root_source"].get("commit") == view.source_identity["commit"] and
                delivery["root_source"].get("tree") == view.source_identity["tree"] and
                json.dumps(delivery["current_binding"], ensure_ascii=True, sort_keys=True,
                           separators=(",", ":")) == view.context_identity["current_binding"],
                "SOURCE_POOL_CURRENT_ACCEPTED_ROOT_DELIVERY_CHANGED")
        view.require_ref(delivery["policy_ref"])
        view.require_ref(delivery["nonrevocation_ref"])
    pool._check_scope(scope)


def _selected_recovery_refs(view):
    # The qualified dependency contract owns installation identities. Source
    # provenance may move during composition and never selects a runtime role.
    contract = sys.modules.get(DEPENDENCY_MODULE)
    require(contract is not None, "RECOVERY_CURRENT_DEPENDENCY_CONTRACT_REQUIRED")
    require(contract.CONTRACT_RELATIVE_PATHS["current_data"] == contract.CURRENT_DATA,
            "RECOVERY_CURRENT_DEPENDENCY_CONTRACT_MAPPING_CHANGED")
    def selected(name):
        return view.member_ref(name) if name in view.refs else None
    return selected(contract.CURRENT_DATA), selected(contract.RETIRED_CONTROL_TARGET)


def selected_unexpected_termination_member():
    """Only the one explicitly selected current Root member; no scan/fallback."""
    require(_ACTIVE is not None and _ACTIVE_ROOT_MEMBERS is not None,
            "RECOVERY_CURRENT_SOURCE_CUSTODY_REQUIRED")
    view = selected_runtime_build_view()
    historical, row = _selected_recovery_refs(view)
    require(not (historical and row), "NORMAL_HISTORY_AND_ACTIVE_RECOVERY_MUTUALLY_EXCLUSIVE")
    if row is None:
        return None
    return _ACTIVE, row


class _SelectedUnexpectedTermination:
    def __init__(self, pool, member_ref):
        self.pool, self.member_ref = pool, member_ref
        self.scope, self.held = pool.scope, {}
        self.stack = ExitStack()
        self.adapter = authority_held_files_adapter(pool=pool, original_class=pool.custody.HeldFiles)

    def read_ref(self, ref):
        if type(ref) is types.MappingProxyType:
            view = self.pool.selected_runtime_build()
            require(set(ref) == {"relative_path", "bytes", "sha256"} and
                    type(ref.get("relative_path")) is str and
                    view.refs.get(ref["relative_path"]) is ref,
                    "RECOVERY_EXACT_SELECTED_BUILD_REF_IDENTITY_REQUIRED")
            ref = view.member_ref(ref["relative_path"])
        require(type(ref) is dict and set(ref) == {"relative_path", "bytes", "sha256"},
                "RECOVERY_EXACT_CURRENT_ROOT_REF_REQUIRED")
        name = ref["relative_path"]
        self.pool.selected_runtime_build().require_ref(ref)
        self.pool._check_scope(self.scope)
        if name not in self.held:
            self.held[name] = self.stack.enter_context(self.adapter(native_io_path(self.pool.root), [name]))
        held = self.held[name]
        held.replay()
        raw = held.raw[name]
        require(len(raw) == ref["bytes"] and work_call("hash", hashlib.sha256, raw, work_input_bytes=len(raw)).hexdigest() == ref["sha256"],
                "RECOVERY_CURRENT_ROOT_BYTE_PIN_CHANGED")
        return raw

    def replay(self):
        self.pool._check_scope(self.scope)
        for held in self.held.values():
            held.replay()

    def close(self):
        self.stack.close()


class _SelectedNormalHistory(_SelectedUnexpectedTermination):
    """Same retained Source lease; distinct exact production selection type."""


def _fixed_normal_history_module(selection):
    selected_raw = selection.read_ref(selection.member_ref)
    value = work_call("parse", json.loads, selected_raw, work_input_bytes=len(selected_raw))
    expected = RUNTIME_RELATIVE + "/standalone_runtime_r1/" + NORMAL_HISTORY_MODULE + ".py"
    implementation = value.get("implementation_ref") if type(value) is dict else None
    require(type(implementation) is dict and implementation.get("relative_path") == expected,
            "NORMAL_HISTORY_FIXED_IMPLEMENTATION_REF_REQUIRED")
    if "generic_restart_contract_ref" in value:
        require((len(selected_raw), hashlib.sha256(selected_raw).hexdigest()) == GENERIC_RESTART_HISTORY_PIN
                and implementation == GENERIC_RESTART_HISTORICAL_IMPLEMENTATION,
                "GENERIC_RESTART_EXACT_ISSUED_HISTORY_BYTES_REQUIRED")
        implementation = selection.pool.selected_runtime_build().runtime_ref("standalone_runtime_r1/normal_history_prefix_reader_r1.py")
    raw = selection.read_ref(implementation)
    path = selection.pool.root / expected
    require(NORMAL_HISTORY_MODULE not in sys.modules, "NORMAL_HISTORY_IMPLEMENTATION_ALREADY_IMPORTED_UNQUALIFIED")
    module = types.ModuleType(NORMAL_HISTORY_MODULE)
    module.__file__, module.__package__ = str(path), ""
    sys.modules[NORMAL_HISTORY_MODULE] = module
    try:
        exec(compile(raw, str(path), "exec"), module.__dict__)
        return module
    except BaseException:
        if sys.modules.get(NORMAL_HISTORY_MODULE) is module:
            sys.modules.pop(NORMAL_HISTORY_MODULE)
        raise


def _fixed_recovery_module(selection, implementation):
    expected = RUNTIME_RELATIVE + "/standalone_runtime_r1/" + RECOVERY_MODULE + ".py"
    require(type(implementation) is dict and implementation.get("relative_path") == expected,
            "RECOVERY_FIXED_IMPLEMENTATION_REF_REQUIRED")
    raw = selection.read_ref(implementation)  # Same retained native custody before exec.
    path = selection.pool.root / expected
    require(RECOVERY_MODULE not in sys.modules, "RECOVERY_IMPLEMENTATION_ALREADY_IMPORTED_UNQUALIFIED")
    module = types.ModuleType(RECOVERY_MODULE)
    module.__file__, module.__package__ = str(path), ""
    sys.modules[RECOVERY_MODULE] = module
    try:
        exec(compile(raw, str(path), "exec"), module.__dict__)
        return module
    except BaseException:
        if sys.modules.get(RECOVERY_MODULE) is module:
            sys.modules.pop(RECOVERY_MODULE)
        raise


def bind_selected_unexpected_termination_recovery(original, supervisor):
    # Keep the original factory API; selection, not the legacy name, chooses one branch.
    view = selected_runtime_build_view()
    ref, retired = _selected_recovery_refs(view)
    require(ref is not None and retired is None, "CURRENT_NORMAL_HISTORY_SELECTION_REQUIRED")
    selection = _SelectedNormalHistory(_ACTIVE, ref)
    try:
        module = _fixed_normal_history_module(selection)
        return module.bind_normal_history_reader(original, supervisor, selection=selection, held=selection)
    except BaseException:
        selection.close()
        raise


def selected_original_metadata_module(selection, name, relative):
    require((name, relative) in (("standalone_core", "standalone_r1/standalone_core.py"),
            ("owner_lifecycle", "standalone_r1/owner_lifecycle.py")),
            "GENERIC_RESTART_ORIGINAL_METADATA_MODULE_REQUIRED")
    expected = Path(__file__).parent.parent / relative
    raw = selection.read_ref(selection.pool.selected_runtime_build().runtime_ref(relative))
    module = sys.modules.get(name)
    if module is not None:
        require(Path(module.__file__).resolve() == expected.resolve(), "GENERIC_RESTART_METADATA_MODULE_ORIGIN_CHANGED")
        _verify_loaded_source(module, raw, str(expected))
        return module
    module = types.ModuleType(name)
    module.__file__, module.__package__ = str(expected), ""
    sys.modules[name] = module
    try:
        exec(compile(raw, str(expected), "exec"), module.__dict__)
        return module
    except BaseException:
        if sys.modules.get(name) is module:
            sys.modules.pop(name)
        raise


@measured("source.fixed_original_module_origin_and_pin")
def _fixed_module(name, runtime, source_pins=None):
    expected = runtime / "mas" / (name.replace(".", "/") + ".py")
    raw = work_call("source_read", native_io_path(expected).read_bytes, work_result_bytes=True)
    pins = ORIGINAL_SOURCE_PINS if source_pins is None else source_pins
    require((len(raw), work_call("hash", hashlib.sha256, raw, work_input_bytes=len(raw)).hexdigest()) == pins[name], "SOURCE_POOL_FROZEN_ORIGINAL_CODE_CHANGED")
    module = importlib.import_module(name)
    require(same_source_path(native_io_path(module.__file__).resolve(), native_io_path(expected).resolve()), "SOURCE_POOL_FIXED_ORIGINAL_MODULE_ORIGIN_REQUIRED")
    return module


def _selected_runtime_module(name, relative, runtime, view, held):
    """Import only a finite caller whose exact current Code is already held."""
    ref = view.runtime_ref(relative)
    require(ref["relative_path"] in held.raw, "SOURCE_POOL_SELECTED_MODULE_CUSTODY_REQUIRED")
    module = importlib.import_module(name)
    expected = runtime / relative
    require(same_source_path(native_io_path(module.__file__).resolve(), native_io_path(expected).resolve()),
            "SOURCE_POOL_SELECTED_MODULE_ORIGIN_REQUIRED")
    _verify_loaded_source(module, held.raw[ref["relative_path"]], str(expected))
    return module


def _installed_artifact_binding(runtime, view, read):
    """Join local delivery and instance without resolving any development path.

    `read` retains the original HeldFiles descriptors through the caller's whole
    Source lifetime. Original instance native identity, selected Code pins and
    selector membership remain independent checks with no runtime generation.
    """
    refs = tuple(view.runtime_ref(relative) for relative in (
        "standalone_runtime_r1/installed_release_artifact.py", "standalone_r1/installation_instance.py"))
    raw_by_name = {}
    for ref in refs:
        raw = read(ref["relative_path"])
        require(len(raw) == ref["bytes"] and hashlib.sha256(raw).hexdigest() == ref["sha256"],
                "INSTALLED_ARTIFACT_BOOTSTRAP_CODE_PIN_CHANGED")
        raw_by_name[ref["relative_path"]] = raw
    control = str(runtime / "standalone_r1")
    if control not in sys.path:
        sys.path.insert(0, control)
    held_code = types.SimpleNamespace(raw=raw_by_name)
    artifact = _selected_runtime_module("installed_release_artifact",
        "standalone_runtime_r1/installed_release_artifact.py", runtime, view, held_code)
    instances = _selected_runtime_module("installation_instance",
        "standalone_r1/installation_instance.py", runtime, view, held_code)
    record_raw = read(RUNTIME_RELATIVE + "/" + artifact.INSTANCE_PATH)
    record = artifact.document(record_raw)
    instances.validate_instance(record, runtime, dict(view.source_identity))
    manifest_ref = record["release_artifact"]["manifest"]
    profile_ref = record["configuration_refs"]["deployment"]
    def read_exact(ref):
        return read(RUNTIME_RELATIVE + "/" + ref["relative_path"])
    manifest = artifact.document(artifact.read_pinned(manifest_ref, read_exact))
    profile = artifact.document(artifact.read_pinned(profile_ref, read_exact))
    layout = artifact.validate_release_artifact(manifest, runtime_relative=RUNTIME_RELATIVE,
        selected_view=view, read_exact=read_exact)
    require(layout.artifact_id == record["release_artifact"]["artifact_id"],
            "INSTALLED_ARTIFACT_SELECTED_RELEASE_CHANGED")
    # This public reader verifies the record's retained installer directory ID.
    # Its small metadata readback must match the original descriptors above.
    native_record, native_profile = instances.read_instance_and_profile(runtime, dict(view.source_identity))
    instances.require_current_store_reader(native_record)
    require(native_record == record and native_profile == profile,
            "INSTALLED_ARTIFACT_INSTANCE_OR_PROFILE_READBACK_CHANGED")
    return layout, (record, profile)


def _loaded_code_shape(code):
    """Compare executable code, excluding filenames and debug line positions."""
    def constant(value):
        if isinstance(value, types.CodeType):
            return ('code', _loaded_code_shape(value))
        if type(value) is tuple:
            return ('tuple', tuple(constant(item) for item in value))
        if type(value) is frozenset:
            return ('frozenset', frozenset(constant(item) for item in value))
        return type(value).__name__, value
    return (code.co_argcount, code.co_posonlyargcount, code.co_kwonlyargcount,
            code.co_nlocals, code.co_stacksize, code.co_flags, code.co_code,
            code.co_names, code.co_varnames, code.co_freevars, code.co_cellvars,
            tuple(constant(value) for value in code.co_consts), getattr(code, 'co_exceptiontable', b''))


def _source_literal(node, values):
    """Evaluate only finite declaration syntax, never arbitrary Python code."""
    if isinstance(node, ast.Constant):
        return node.value
    if isinstance(node, ast.Name) and node.id in values:
        return values[node.id]
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
        return _source_literal(node.left, values) + _source_literal(node.right, values)
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub):
        return -_source_literal(node.operand, values)
    if isinstance(node, (ast.List, ast.Tuple, ast.Set)):
        result = [_source_literal(item, values) for item in node.elts]
        return tuple(result) if isinstance(node, ast.Tuple) else set(result) if isinstance(node, ast.Set) else result
    if isinstance(node, ast.Dict):
        result = {}
        for key, value in zip(node.keys, node.values):
            if key is None:
                result.update(_source_literal(value, values))
            else:
                result[_source_literal(key, values)] = _source_literal(value, values)
        return result
    if isinstance(node, (ast.GeneratorExp, ast.ListComp, ast.SetComp, ast.DictComp)):
        if len(node.generators) != 1 or node.generators[0].ifs or node.generators[0].is_async:
            raise ValueError('Nonliteral comprehension')
        iterator = node.generators[0]; result = []
        for item in _source_literal(iterator.iter, values):
            local = dict(values)
            if isinstance(iterator.target, ast.Name):
                local[iterator.target.id] = item
            elif isinstance(iterator.target, ast.Tuple) and all(isinstance(part, ast.Name) for part in iterator.target.elts):
                if len(item) != len(iterator.target.elts):
                    raise ValueError('Literal tuple shape')
                local.update(zip((part.id for part in iterator.target.elts), item))
            else:
                raise ValueError('Nonliteral comprehension target')
            result.append((_source_literal(node.key, local), _source_literal(node.value, local))
                          if isinstance(node, ast.DictComp) else _source_literal(node.elt, local))
        return dict(result) if isinstance(node, ast.DictComp) else set(result) if isinstance(node, ast.SetComp) else result
    if isinstance(node, ast.Call) and not node.keywords:
        if isinstance(node.func, ast.Name) and node.func.id in ('tuple', 'frozenset', 'set', 'list', 'dict', 'MappingProxyType') and len(node.args) == 1:
            value = _source_literal(node.args[0], values)
            return {'tuple': tuple, 'frozenset': frozenset, 'set': set, 'list': list, 'dict': dict,
                    'MappingProxyType': dict}[node.func.id](value)
        if isinstance(node.func, ast.Attribute) and node.func.attr == 'items' and not node.args:
            value = _source_literal(node.func.value, values)
            if type(value) is dict:
                return tuple(value.items())
        if isinstance(node.func, ast.Attribute) and isinstance(node.func.value, ast.Name) and node.func.value.id == 're' and node.func.attr == 'compile' and len(node.args) in (1, 2):
            return re.compile(*(_source_literal(item, values) for item in node.args))
    raise ValueError('Not a static Source declaration')


def _verify_loaded_source(module, raw, filename, *, selected_definitions=None, verify_constants=True,
                          verified_rebindings=None):
    """Check actual cached definitions against the already retained Source.

    Importing a module whose file has since changed does not update its Python
    objects.  Compare definitions and static public constants without executing
    the module again, reloading it, or creating another owning service.
    Finite rebindings come only from the selected-entry verification below;
    every other definition and static constant still uses this original Source.
    """
    syntax = ast.parse(raw, filename=filename)
    compiled = compile(syntax, filename, 'exec', dont_inherit=True)
    checked = []
    rebindings = {} if verified_rebindings is None else verified_rebindings
    require(type(rebindings) is dict and all(type(name) is str and isinstance(value, types.FunctionType)
            for name, value in rebindings.items()) and set(rebindings).issubset({
                node.name for node in syntax.body if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))}),
            'SOURCE_POOL_FINITE_VERIFIED_REBINDINGS_REQUIRED')

    def definitions(nodes, expected_code, owner, inherited):
        codes = {value.co_name: value for value in expected_code.co_consts
                 if isinstance(value, types.CodeType)}
        declarations = dict(inherited)
        for node in nodes:
            if verify_constants and isinstance(node, ast.Assign):
                try:
                    expected = _source_literal(node.value, declarations)
                except (ValueError, TypeError, KeyError, AttributeError):
                    continue
                for target in node.targets:
                    if isinstance(target, ast.Name):
                        declarations[target.id] = expected
                        if target.id.lstrip('_').isupper():
                            require(target.id in vars(owner) and vars(owner)[target.id] == expected,
                                    'SOURCE_POOL_LOADED_CONSTANT_CHANGED:' + module.__name__ + '.' + target.id)
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                value = getattr(owner, node.name, None)
                if owner is module and node.name in rebindings:
                    require(value is rebindings[node.name],
                            'SOURCE_POOL_VERIFIED_REBINDING_CHANGED:' + module.__name__ + '.' + node.name)
                    checked.append(node.name)
                    continue
                if isinstance(value, property):
                    value = value.fget
                if isinstance(value, types.MethodType):
                    value = value.__func__
                seen = set()
                while isinstance(value, types.FunctionType) and hasattr(value, '__wrapped__'):
                    require(id(value) not in seen, 'SOURCE_POOL_LOADED_WRAPPER_CYCLE')
                    seen.add(id(value)); value = value.__wrapped__
                require(isinstance(value, types.FunctionType) and node.name in codes
                        and _loaded_code_shape(value.__code__) == _loaded_code_shape(codes[node.name]),
                        'SOURCE_POOL_LOADED_CODE_IDENTITY_CHANGED:' + module.__name__ + '.' + node.name)
                require(value.__globals__ is vars(module),
                        'SOURCE_POOL_LOADED_FUNCTION_GLOBALS_CHANGED:' + module.__name__ + '.' + node.name)
                try:
                    defaults = tuple(ast.literal_eval(item) for item in node.args.defaults)
                    keyword = {arg.arg: ast.literal_eval(item) for arg, item
                               in zip(node.args.kwonlyargs, node.args.kw_defaults) if item is not None}
                except (ValueError, TypeError):
                    pass
                else:
                    require((value.__defaults__ or ()) == defaults and (value.__kwdefaults__ or {}) == keyword,
                            'SOURCE_POOL_LOADED_DEFAULTS_CHANGED:' + module.__name__ + '.' + node.name)
                checked.append(node.name)
            elif isinstance(node, ast.ClassDef):
                value = getattr(owner, node.name, None)
                require(isinstance(value, type) and node.name in codes,
                        'SOURCE_POOL_LOADED_CLASS_IDENTITY_CHANGED:' + module.__name__ + '.' + node.name)
                definitions(node.body, codes[node.name], value, declarations)
    selected = syntax.body
    if selected_definitions is not None:
        require(type(selected_definitions) in (tuple, frozenset, set) and bool(selected_definitions),
                'SOURCE_POOL_FINITE_LOADED_DEFINITIONS_REQUIRED')
        selected = [node for node in selected if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))
                    and node.name in selected_definitions]
        require({node.name for node in selected} == set(selected_definitions),
                'SOURCE_POOL_LOADED_DEFINITION_SELECTION_CHANGED')
    definitions(selected, compiled, module, {})
    return {'status': 'LOADED_DEFINITIONS_MATCH_RETAINED_SOURCE',
            'Source_sha256': hashlib.sha256(raw).hexdigest(), 'definitions_checked': len(checked)}


def _verify_current_entry_rebindings(selection):
    """Verify the finite current entry adaptation before original-module replay."""
    original, normal = sys.modules['mas_standalone'], sys.modules['mas_with_normal_web']
    factory = original.production_supervisor
    # An untouched engineering caller still undergoes the complete original
    # checks below. Only the current fixed entry may supply adapted definitions.
    if isinstance(factory, types.FunctionType) and factory.__globals__ is vars(original):
        return {}
    require(isinstance(factory, types.FunctionType), 'RECOVERY_CURRENT_ENTRY_FACTORY_REQUIRED')
    entry = sys.modules.get(factory.__module__)
    services = sys.modules.get('services_web_context_assets_r1')
    runtime = Path(__file__).parent.parent
    view = selection.pool.selected_runtime_build()

    def selected(module, relative):
        require(module is not None and Path(module.__file__).resolve() == (runtime / relative).resolve(),
                'RECOVERY_CURRENT_ENTRY_MODULE_ORIGIN_CHANGED')
        raw = selection.read_ref(view.runtime_ref(relative))
        _verify_loaded_source(module, raw, str(runtime / relative))
        return raw

    entry_raw = selected(entry, 'standalone_runtime_r1/mas_independent_web_context_assets_r1.py')
    entry_code = compile(entry_raw, str(entry.__file__), 'exec', dont_inherit=True)
    selected(services, 'standalone_runtime_r1/services_web_context_assets_r1.py')
    bind_code = next(value for value in entry_code.co_consts
                     if isinstance(value, types.CodeType) and value.co_name == 'bind_normal_entry')
    nested = {value.co_name: value for value in bind_code.co_consts if isinstance(value, types.CodeType)}
    bind_node = next(node for node in ast.parse(entry_raw).body
                     if isinstance(node, ast.FunctionDef) and node.name == 'bind_normal_entry')
    declarations = {node.name: node for node in bind_node.body if isinstance(node, ast.FunctionDef)}

    def function(value, expected, module, declaration):
        defaults = tuple(ast.literal_eval(item) for item in declaration.args.defaults)
        keyword = {arg.arg: ast.literal_eval(item) for arg, item in
                   zip(declaration.args.kwonlyargs, declaration.args.kw_defaults) if item is not None}
        require(isinstance(value, types.FunctionType) and value.__globals__ is vars(module)
                and _loaded_code_shape(value.__code__) == _loaded_code_shape(expected)
                and (value.__defaults__ or ()) == defaults and (value.__kwdefaults__ or {}) == keyword,
                'RECOVERY_CURRENT_ENTRY_FUNCTION_CHANGED:' + expected.co_name)
        return dict(zip(value.__code__.co_freevars, (cell.cell_contents for cell in (value.__closure__ or ()))))

    captured = function(factory, nested['factory'], entry, declarations['factory'])
    require(captured.get('normal') is normal and captured.get('services') is services,
            'RECOVERY_CURRENT_ENTRY_FACTORY_BINDING_CHANGED')
    original_raw = selection.read_ref(view.runtime_ref('standalone_r1/mas_standalone.py'))
    original_code = compile(original_raw, str(runtime / 'standalone_r1/mas_standalone.py'), 'exec', dont_inherit=True)
    original_factory = next(value for value in original_code.co_consts
                            if isinstance(value, types.CodeType) and value.co_name == 'production_supervisor')
    original_declaration = next(node for node in ast.parse(original_raw).body
                               if isinstance(node, ast.FunctionDef) and node.name == 'production_supervisor')
    function(captured.get('inherited_factory'), original_factory, original, original_declaration)
    launch = function(normal.launch, nested['launch_product'], entry, declarations['launch_product'])
    require(launch.get('normal') is normal and launch.get('services') is services
            and launch.get('inherited_launch') is sys.modules['standalone_core'].launch
            and launch.get('expected_entry') == runtime / 'standalone_web_close_r2/mas_with_normal_web.py'
            and normal.with_normal_web is services.selected_services
            and normal.running is services.current_services_observed,
            'RECOVERY_CURRENT_ENTRY_SERVICE_BINDING_CHANGED')
    return {'mas_with_normal_web': {'with_normal_web': services.selected_services,
                                  'running': services.current_services_observed},
            'mas_standalone': {'production_supervisor': factory}}


CLIENT_BUILD_API_EXPORTS = (
    '_loaded_code_shape', '_source_literal', '_verify_loaded_source', '_client_pin_raw',
    'selected_client_build_from_selector', 'verify_client_module_sources',
)


def _client_pin_raw(ref, read_exact):
    """Keep the original exact reader responsible for native Source protection."""
    from pathlib import PurePosixPath
    require(type(ref) is dict and set(ref) == {'relative_path', 'bytes', 'sha256'},
            'CLIENT_BUILD_STRICT_SOURCE_REF_REQUIRED')
    name = ref['relative_path']
    require(type(name) is str and bool(name) and '\\' not in name and ':' not in name
            and '\0' not in name and PurePosixPath(name).as_posix() == name and not name.startswith('/')
            and all(part not in ('', '.', '..') and part.rstrip(' .') == part for part in name.split('/')),
            'CLIENT_BUILD_CANONICAL_SOURCE_PATH_REQUIRED')
    require(type(ref['bytes']) is int and ref['bytes'] > 0 and type(ref['sha256']) is str
            and re.fullmatch('[0-9a-f]{64}', ref['sha256']) is not None,
            'CLIENT_BUILD_EXACT_SOURCE_PIN_REQUIRED')
    raw = read_exact(ref)
    require(type(raw) is bytes and (len(raw), hashlib.sha256(raw).hexdigest()) == (ref['bytes'], ref['sha256']),
            'CLIENT_BUILD_SOURCE_PIN_CHANGED:' + name)
    return raw


def selected_client_build_from_selector(selector_raw, read_exact, *, installation=None):
    """Reuse the selected pool's pure view grammar without entering its runtime.

    The client retains only the original fixed current-context selector using
    its existing native custody primitive.  This function reads the exact
    pure view Source through that same reader. Current installed selection
    joins the retained instance/manifest context; only legacy replay reads the
    historical policy. Neither path creates a pool, service, Store or authority.
    """
    import os
    import uuid
    from dataclasses import dataclass
    from pathlib import PurePosixPath
    from types import MappingProxyType
    require(type(selector_raw) is bytes and callable(read_exact), 'CLIENT_BUILD_RETAINED_SELECTOR_REQUIRED')
    def unique(pairs):
        value = {}
        for key, item in pairs:
            require(key not in value, 'CLIENT_BUILD_DUPLICATE_JSON_KEY')
            value[key] = item
        return value
    def document(raw):
        return json.loads(raw, object_pairs_hook=unique,
                          parse_constant=lambda value: require(False, 'CLIENT_BUILD_NONFINITE_JSON'))
    selector = document(selector_raw)
    require(type(selector) is dict and set(selector) == {'schema_version', 'status', 'policy_ref', 'root_source'}
            and selector['schema_version'] == 'mas-demo-context-expected-binding/1.0'
            and selector['status'] == 'active', 'CLIENT_BUILD_CURRENT_CONTEXT_SELECTION_REQUIRED')
    projection = selector['root_source']
    require(type(projection) is dict and set(projection) == {'commit', 'tree', 'members'}
            and type(projection['members']) is list, 'CLIENT_BUILD_EXACT_PROJECTION_REQUIRED')
    pool_name = RUNTIME_RELATIVE + '/standalone_runtime_r1/explicit_source_pool_r1.py'
    pool_rows = [row for row in projection['members'] if type(row) is dict
                 and row.get('installed_relative_to_workspace') == pool_name]
    require(len(pool_rows) == 1, 'CLIENT_BUILD_SELECTED_VIEW_SOURCE_REQUIRED')
    pool_ref = {'relative_path': pool_name, **{key: pool_rows[0][key] for key in ('bytes', 'sha256')}}
    pool_raw = _client_pin_raw(pool_ref, read_exact)
    names = {'SourcePoolRefusal', 'require', 'encoded', '_build_relative', 'SelectedRuntimeBuildView'}
    if installation is not None:
        names.add('InstallationSourceScope')
    nodes = [node for node in ast.parse(pool_raw).body
             if ((isinstance(node, ast.ImportFrom) and node.module == '__future__') or
                 (isinstance(node, (ast.FunctionDef, ast.ClassDef)) and node.name in names))]
    require({node.name for node in nodes if isinstance(node, (ast.FunctionDef, ast.ClassDef))} == names,
            'CLIENT_BUILD_ORIGINAL_PURE_VIEW_DEFINITIONS_REQUIRED')
    namespace = {'__name__': __name__, 'dataclass': dataclass, 'MappingProxyType': MappingProxyType,
        'PurePosixPath': PurePosixPath, 're': re, 'json': json, 'hashlib': hashlib, 'os': os, 'uuid': uuid,
        'work_call': lambda phase, function, *args, **kwargs: function(*args)}
    exec(compile(ast.Module(body=nodes, type_ignores=[]), pool_name, 'exec', dont_inherit=True), namespace)
    policy_ref = selector['policy_ref']
    if installation is not None:
        require(type(installation) is dict and set(installation) == {
                'installation_id', 'source_origin', 'policy_ref', 'delivered_refs'}
                and policy_ref == installation['policy_ref'], 'CLIENT_BUILD_INSTALLED_POLICY_SELECTION_CHANGED')
        view = namespace['SelectedRuntimeBuildView'].from_installation_projection(projection,
            runtime_relative=RUNTIME_RELATIVE, installation_id=installation['installation_id'],
            delivered_refs=installation['delivered_refs'])
        require(dict(view.source_identity) == installation['source_origin'], 'CLIENT_BUILD_INSTALLED_SOURCE_CHANGED')
    else:
        policy = document(_client_pin_raw(policy_ref, read_exact))
        require(type(policy) is dict and policy.get('schema_version') == 'structure-mas-demo-context-original-owner-use/1.0'
                and policy.get('fixture_only') is False, 'CLIENT_BUILD_CURRENT_CONTEXT_POLICY_REQUIRED')
        view = namespace['SelectedRuntimeBuildView'].from_projection(projection,
            runtime_relative=RUNTIME_RELATIVE, mode_id=policy['mode_id'],
            current_binding=policy['current_binding'], owner_scope=policy['owner_scope'])
        view.require_ref(policy_ref)
    view.require_ref(pool_ref)
    return {'build_identity': dict(view.source_identity), 'context_identity': dict(view.context_identity),
            'refs': {name: dict(ref) for name, ref in view.refs.items()}, 'projection': projection}


def verify_client_module_sources(modules, witnesses, build_identity, *, selected_refs=None):
    """Check actual client objects and globals without sharing module namespaces."""
    require(type(build_identity) is dict and set(build_identity) == {'commit', 'tree', 'members_sha256'}
            and all(type(build_identity[key]) is str and re.fullmatch('[0-9a-f]{40}', build_identity[key])
                    for key in ('commit', 'tree'))
            and type(build_identity['members_sha256']) is str and re.fullmatch('[0-9a-f]{64}', build_identity['members_sha256']),
            'CLIENT_BUILD_EXACT_IDENTITY_REQUIRED')
    require(type(modules) is dict and type(witnesses) is dict and bool(modules)
            and set(modules) == set(witnesses), 'CLIENT_BUILD_MODULE_WITNESS_SET_CHANGED')
    require(selected_refs is None or hasattr(selected_refs, 'items'), 'CLIENT_BUILD_SELECTED_REFS_REQUIRED')
    for name, module in modules.items():
        witness = witnesses[name]
        require(type(witness) is dict and set(witness) == {'module', 'source_ref', 'raw', 'build_identity'}
                and module is witness['module'] and isinstance(module, types.ModuleType)
                and witness['build_identity'] == build_identity,
                'CLIENT_BUILD_LOADED_MODULE_OR_BUILD_CHANGED:' + name)
        raw = _client_pin_raw(witness['source_ref'], lambda ref: witness['raw'])
        if selected_refs is not None and witness['source_ref']['relative_path'] in selected_refs:
            require(witness['source_ref'] == dict(selected_refs[witness['source_ref']['relative_path']]),
                    'CLIENT_BUILD_SELECTED_MODULE_PIN_CHANGED:' + name)
        partial = witness['source_ref']['relative_path'] == (
            RUNTIME_RELATIVE + '/standalone_runtime_r1/normal_entry_pool_bridge_r1.py')
        _verify_loaded_source(module, raw, getattr(module, '__file__', '<retained client Source>'),
            selected_definitions=CLIENT_BUILD_API_EXPORTS if partial else None,
            verify_constants=not partial)
    return {'status': 'CLIENT_LOADED_MODULES_MATCH_EXACT_SELECTED_BUILD',
            'build_identity': dict(build_identity), 'modules_checked': len(modules),
            'Store_HTTP_Host_or_scientific_calls': 0}


def _complete_index_preflight(dependency, view, pool, adapter, code_stack, code, contracts):
    """Use the same selected index and original retained reader during entry."""
    cached = {**code.raw, **contracts.raw}
    def read_exact(ref):
        name = ref['relative_path']
        if name not in cached:
            held = code_stack.enter_context(adapter(pool.io_root, (name,)))
            held.replay()
            cached[name] = held.raw[name]
        return cached[name]
    documents = dependency.current_runtime_dependency_documents(view.refs, read_exact)
    fixed = dependency.declared_external_dependency_refs(view.refs, documents)
    return dependency.validate_complete_runtime_dependency_index(view, read_exact, fixed)


class _ProcessSourceInputs:
    """Source leases only; no Authority, current gate, context or result survives."""
    def __init__(self, pool, view):
        self.pool, self.view = pool, view
        self.stack, self.lock = ExitStack(), threading.Lock()
        self.held, self.closed = None, False

    def _same_scope(self, pool, view):
        require(not self.closed and self.pool is pool and self.view is view
                and _ACTIVE is pool and pool.selected_runtime_build() is view
                and _ACTIVE_ROOT_MEMBERS is view.root_members and pool.refs is view.refs,
                "SOURCE_POOL_PROCESS_INPUT_LIFETIME_CHANGED")

    def retain(self, pool, view, *, staged=None):
        with self.lock:
            self._same_scope(pool, view)
            if self.held is not None:
                return
            pending = ExitStack() if staged is None else staged[0]
            try:
                names = _acquisition_input_names(pool, view)
                if staged is None:
                    adapter = authority_held_files_adapter(pool=pool, original_class=pool.custody.HeldFiles)
                    held = pending.enter_context(adapter(pool.io_root, names))
                else:
                    require(type(pending) is ExitStack and len(staged) == 3 and staged[2] == names,
                            "SOURCE_POOL_PROCESS_STAGED_INPUTS_CHANGED")
                    held = staged[1]
                    require(isinstance(held, pool.custody.HeldFiles),
                            "SOURCE_POOL_PROCESS_ORIGINAL_HOLDER_REQUIRED")
                    held.replay()
                require(set(held.raw) == set(names), "SOURCE_POOL_PROCESS_COMPLETE_INPUT_SET_REQUIRED")
                self._same_scope(pool, view)
                if _ACTIVE_ACQUISITION is not None:
                    require(_acquisition_input_names(pool, view) == names,
                            "SOURCE_POOL_ACQUISITION_CHANGED_DURING_RETAIN")
            except BaseException as primary:
                try:
                    pending.__exit__(*sys.exc_info())
                except BaseException as cleanup:
                    raise primary from cleanup
                raise
            self.stack, self.held = pending.pop_all(), held

    def close(self, *exc):
        with self.lock:
            if not self.closed:
                self.closed = True
                return self.stack.__exit__(*exc)


def _acquisition_input_names(pool, view):
    if type(pool.scope) is InstallationSourceScope:
        return tuple(view.refs)
    selection = _ACTIVE_ACQUISITION
    if selection is None:
        return tuple(row["installed_relative_to_workspace"] for row in view.root_members)
    require(_ACTIVE is pool and pool.selected_runtime_build() is view
            and _ACTIVE_ROOT_MEMBERS is view.root_members and pool.refs is view.refs,
            "SOURCE_POOL_ACQUISITION_SELECTED_SCOPE_CHANGED")
    owner_pool, owner_view, names, reference, bindings = selection
    require(owner_pool is pool and owner_view is view and _ACTIVE_INSTALLATION is not None
            and _ACTIVE_INSTALLATION[1].get("source_acquisition_partition_ref") == reference,
            "SOURCE_POOL_ACQUISITION_BOUND_CONFIGURATION_CHANGED")
    for held, original in bindings:
        held.replay()
        require(all(held.raw.get(name) is raw for name, raw in original),
                "SOURCE_POOL_ACQUISITION_RETAINED_BYTES_CHANGED")
    return names


def _bound_acquisition_inputs(runtime, view, layout, installation, read, bootstrap_holders, protected_targets):
    # Absence keeps the complete original acquisition; a named plan must verify.
    if installation is None or "source_acquisition_partition_ref" not in installation[1]:
        return None
    require(view.context_identity.get("scope_kind") != "installation_software",
            "INSTALLATION_SOFTWARE_SCOPE_REFUSES_LEGACY_BUSINESS_ACQUISITION_PLAN")
    record, profile = installation
    reference = profile["source_acquisition_partition_ref"]
    expected = RUNTIME_RELATIVE + "/standalone_r1/source_acquisition_partition.json"
    require(type(reference) is dict and set(reference) == {"relative_path", "bytes", "sha256"}
            and reference.get("relative_path") == expected and layout is not None,
            "SOURCE_POOL_ACQUISITION_FIXED_BOUND_PLAN_REQUIRED")
    physical = layout.local_ref(expected)
    require(physical["relative_path"] == "standalone_r1/source_acquisition_partition.json"
            and all(physical[key] == reference[key] for key in ("bytes", "sha256")),
            "SOURCE_POOL_ACQUISITION_ARTIFACT_PLAN_PIN_CHANGED")
    implementation = "standalone_runtime_r1/dependency_acquisition.py"
    helper_ref = view.runtime_ref(implementation)
    helper_raw, plan_raw = read(helper_ref["relative_path"]), read(expected)
    require(len(helper_raw) == helper_ref["bytes"] and hashlib.sha256(helper_raw).hexdigest() == helper_ref["sha256"]
            and len(plan_raw) == reference["bytes"] and hashlib.sha256(plan_raw).hexdigest() == reference["sha256"],
            "SOURCE_POOL_ACQUISITION_BOUND_INPUT_PIN_CHANGED")
    helper = _selected_runtime_module("dependency_acquisition", implementation, runtime, view,
        types.SimpleNamespace(raw={helper_ref["relative_path"]: helper_raw}))
    result = helper.runtime_dependency_acquisition_partition(view.root_members,
        _runtime_commit_document(plan_raw), mode_id=view.context_identity["mode_id"],
        current_binding=json.loads(view.context_identity["current_binding"]),
        owner_scope=json.loads(view.context_identity["owner_scope"]),
        selected_source_identity=dict(view.source_identity),
        protected_targets=set(protected_targets) | {helper_ref["relative_path"]})
    binding_names = (expected, helper_ref["relative_path"],
        RUNTIME_RELATIVE + "/standalone_r1/installation_instance.json",
        RUNTIME_RELATIVE + "/" + record["configuration_refs"]["deployment"]["relative_path"],
        RUNTIME_RELATIVE + "/" + record["release_artifact"]["manifest"]["relative_path"])
    bindings = tuple((bootstrap_holders[name], tuple(bootstrap_holders[name].raw.items())) for name in binding_names)
    return tuple(result["active_targets"]), dict(reference), bindings


def load_authority_with_selected_source_inputs(authority_factory):
    """Retain the selected finite Source set before original Authority validation.

    The complete Source holder belongs to its original lifetime, not domain
    replay. Original read acquires each actual input; grants are never reused.
    """
    pool = _ACTIVE
    if pool is None:
        return authority_factory().load()
    fixed = sys.modules.get("eco_service_owner_r7.authority")
    require(fixed is not None and authority_factory is getattr(fixed, "Authority", None),
            "SOURCE_POOL_ORIGINAL_AUTHORITY_FACTORY_REQUIRED")
    view = pool.selected_runtime_build()
    require(_ACTIVE is pool and _ACTIVE_ROOT_MEMBERS is view.root_members and pool.refs is view.refs,
            "SOURCE_POOL_AUTHORITY_SELECTED_INPUT_SCOPE_CHANGED")
    authority = authority_factory()
    pending = ExitStack()
    try:
        require(type(authority) is authority_factory and type(authority.stack) is ExitStack
                and not authority.stack._exit_callbacks and type(authority.held) is list
                and not authority.held and type(authority.raw_by_name) is dict
                and not authority.raw_by_name and not authority.copy_by_source
                and not authority.source_by_installed and authority.registration is None
                and authority.closed is False,
                "SOURCE_POOL_FRESH_ORIGINAL_AUTHORITY_REQUIRED")
        names = _acquisition_input_names(pool, view)
        source_inputs = _ACTIVE_SOURCE_INPUTS
        retained = False
        if source_inputs is not None:
            with source_inputs.lock:
                source_inputs._same_scope(pool, view)
                retained = source_inputs.held is not None
        held = None
        if not retained:
            adapter = authority_held_files_adapter(pool=pool, original_class=pool.custody.HeldFiles)
            owner = authority.stack if source_inputs is None else pending
            held = owner.enter_context(adapter(pool.io_root, names))
            require(set(held.raw) == set(names), "SOURCE_POOL_AUTHORITY_COMPLETE_INPUT_SET_REQUIRED")
        loaded = authority.load()
        require(loaded is authority, "SOURCE_POOL_ORIGINAL_AUTHORITY_LOAD_RETURN_CHANGED")
        if _ACTIVE_ACQUISITION is not None:
            require(_acquisition_input_names(pool, view) == names,
                    "SOURCE_POOL_ACQUISITION_CHANGED_DURING_AUTHORITY_LOAD")
        pool._check_scope()
        require(_ACTIVE is pool and pool.selected_runtime_build() is view
                and _ACTIVE_ROOT_MEMBERS is view.root_members and pool.refs is view.refs,
                "SOURCE_POOL_AUTHORITY_SELECTED_INPUT_SCOPE_CHANGED")
        require(_ACTIVE_SOURCE_INPUTS is source_inputs, "SOURCE_POOL_PROCESS_INPUT_OWNER_CHANGED")
        if source_inputs is not None:
            source_inputs.retain(pool, view, staged=None if held is None else (pending, held, names))
        pending.close()
        return loaded
    except BaseException as error:
        try:
            try:
                authority.close()
            finally:
                pending.close()
        except BaseException as cleanup_error:
            raise error from cleanup_error
        raise


@contextmanager
def protected_admission_replay():
    """Existing explicit pool only; a caller without it keeps full replay."""
    pool = _ACTIVE
    if pool is None:
        yield
    else:
        with pool.admission_replay_window():
            yield



@contextmanager
def _preserve_first_scope_failure():
    """Cleanup never replaces the original failure; its exception stays chained."""
    primary = sys.exc_info()
    try:
        yield
    except BaseException as cleanup:
        if primary[1] is not None and cleanup is not primary[1]:
            raise primary[1].with_traceback(primary[2]) from cleanup
        raise


@contextmanager
def normal_source_custody(runtime_root, *, source_qualification=False, retain_authority_source_inputs=False):
    """One entry/process/lifetime; install and restore exact selected aliases.

    Call R5 only AFTER verify_runtime(), before any admission load. Other normal
    entries wrap their main lifetime. Each separate -I Web/OBS process must call
    this itself. Selector/policy bytes are Source configuration, not a new grant;
    every untouched consumer still authenticates its own current owning gates.
    """
    global _ACTIVE, _ACTIVE_ROOT_MEMBERS, _ACTIVE_INSTALLATION, _ACTIVE_SOURCE_INPUTS, _ACTIVE_ACQUISITION
    require(type(source_qualification) is bool, "EXPLICIT_SOURCE_QUALIFICATION_PURPOSE_REQUIRED")
    require(type(retain_authority_source_inputs) is bool, "EXPLICIT_PROCESS_SOURCE_RETENTION_REQUIRED")
    require(_ACTIVE is None, "SOURCE_POOL_SCOPE_ALREADY_ACTIVE")
    runtime = logical_source_path(native_io_path(runtime_root).resolve(strict=True))

    require(same_source_path(native_io_path(__file__).resolve().parent, runtime / "standalone_runtime_r1"), "SOURCE_POOL_FIXED_HELPER_ORIGIN_REQUIRED")
    pool_module = sys.modules[ExplicitSourcePool.__module__]
    require(same_source_path(native_io_path(pool_module.__file__).resolve(), runtime / "standalone_runtime_r1/explicit_source_pool_r1.py"), "SOURCE_POOL_FIXED_POOL_ORIGIN_REQUIRED")
    mas = str(runtime / "mas")
    if mas not in sys.path:
        sys.path.insert(0, mas)
    custody = _fixed_module("eco_service_intake_candidate.file_custody", runtime)
    authority = _fixed_module("eco_service_owner_r7.authority", runtime)
    original = custody.HeldFiles
    require(authority.HeldFiles is original, "SOURCE_POOL_ORIGINAL_AUTHORITY_ALIAS_REQUIRED")
    with ExitStack() as bootstrap:
        bootstrap_raw, bootstrap_holders = {}, {}
        def read(name):
            if name not in bootstrap_raw:
                # Bootstrap Code, selector and configuration are fixed local
                # product members. Provenance paths never open a developer root.
                prefix = RUNTIME_RELATIVE + "/"
                require(name.startswith(prefix), "INSTALLED_ARTIFACT_LOCAL_BOOTSTRAP_REQUIRED")
                local = name[len(prefix):]
                held = bootstrap.enter_context(original(native_io_path(runtime), [local]))
                bootstrap_holders[name] = held
                bootstrap_raw[name] = held.raw[local]
            return work_call("verified_memory_read", lambda: bootstrap_raw[name], work_result_bytes=True)
        selector_raw = call("source.current_selector.read", read, RUNTIME_RELATIVE + "/" + SELECTOR)
        selector = work_call("parse", json.loads, selector_raw, work_input_bytes=len(selector_raw))
        require(set(selector) == {"schema_version", "status", "policy_ref", "root_source"} and
                selector["schema_version"] == "mas-demo-context-expected-binding/1.0" and selector["status"] == "active", "SOURCE_POOL_CURRENT_CONTEXT_SELECTION_REQUIRED")
        projection = selector["root_source"]
        require(type(projection) is dict and set(projection) == {"commit", "tree", "members"} and
                all(type(projection[key]) is str and re.fullmatch("[a-f0-9]{40}", projection[key]) for key in ("commit", "tree")), "SOURCE_POOL_EXACT_CURRENT_SOURCE_SELECTION_REQUIRED")
        preliminary = None if source_qualification else _runtime_commit_document(read(RUNTIME_RELATIVE + "/standalone_r1/installation_instance.json"))
        portable = preliminary is not None and preliminary.get("schema_version") in ("mas-installation-instance/1.2", "mas-installation-instance/1.3")
        if portable:
            manifest_ref = preliminary["release_artifact"]["manifest"]
            manifest_raw = read(RUNTIME_RELATIVE + "/" + manifest_ref["relative_path"])
            require(len(manifest_raw) == manifest_ref["bytes"] and hashlib.sha256(manifest_raw).hexdigest() == manifest_ref["sha256"],
                    "INSTALLATION_SOFTWARE_MANIFEST_PIN_CHANGED")
            manifest = _runtime_commit_document(manifest_raw)
            delivered = [{"relative_path": row["logical_relative_path"], "bytes": row["bytes"], "sha256": row["sha256"]}
                         for row in manifest["members"]]
            view = SelectedRuntimeBuildView.from_installation_projection(projection, runtime_relative=RUNTIME_RELATIVE,
                installation_id=preliminary["installation_id"], delivered_refs=delivered)
            scope = InstallationSourceScope.create(installation_id=preliminary["installation_id"], source_identity=dict(view.source_identity))
        else:
            policy_ref = selector["policy_ref"]
            require(type(policy_ref) is dict and set(policy_ref) == {"relative_path", "bytes", "sha256"} and
                    any(type(member) is dict and
                        {"relative_path": member.get("installed_relative_to_workspace"), "bytes": member.get("bytes"),
                         "sha256": member.get("sha256")} == policy_ref for member in projection["members"]),
                    "SOURCE_POOL_CONTEXT_POLICY_NOT_IN_CURRENT_ROOT_SOURCE")
            raw = call("source.current_context_policy.read", read, policy_ref["relative_path"])
            require(len(raw) == policy_ref["bytes"] and work_call("hash", hashlib.sha256, raw, work_input_bytes=len(raw)).hexdigest() == policy_ref["sha256"], "SOURCE_POOL_CONTEXT_POLICY_BYTE_PIN_CHANGED")
            policy = work_call("parse", json.loads, raw, work_input_bytes=len(raw))
            view = SelectedRuntimeBuildView.from_projection(projection, runtime_relative=RUNTIME_RELATIVE,
                    mode_id=policy["mode_id"], current_binding=policy["current_binding"], owner_scope=policy["owner_scope"])
            view.require_ref(policy_ref)
            scope = SourceScope.create(mode_id=policy["mode_id"], current_binding=policy["current_binding"],
                                       owner_scope=policy["owner_scope"], source_identity=dict(view.source_identity))
        layout, installation = (None, None) if source_qualification else _installed_artifact_binding(runtime, view, read)
        if source_qualification:
            # Historical Source-only qualification is not a portable runtime entry.
            workspace = runtime.parents[2]
            require(workspace / RUNTIME_RELATIVE == runtime, "SOURCE_POOL_FIXED_PRODUCT_RUNTIME_REQUIRED")
        else:
            locations = sys.modules["installation_instance"].resolve_installation_layout(
                installation[0], installation[1], runtime)
            workspace = locations["data_root"]
        pool = call("source.exact_pool.create", ExplicitSourcePool, root=workspace, scope=scope,
                    selected_build=view, custody=custody, artifact_layout=layout,
                    runtime_root=runtime if layout is not None else None)
        adapter = authority_held_files_adapter(pool=pool, original_class=original)
        code_stack, callers = ExitStack(), ()
        source_inputs = _ProcessSourceInputs(pool, view) if retain_authority_source_inputs else None
        try:
            # Installed qualification now joins pool leases. Release those leases
            # with caller Code, before pool.close(), while outer native bootstrap
            # custody still protects the installation. Frozen non-installation
            # scopes retain their original lifetime policy.
            _runtime_commit_barrier(pool, view,
                code_stack if type(scope) is InstallationSourceScope else bootstrap,
                installation=installation)
            caller_paths = tuple("mas/" + name.replace(".", "/") + ".py" for name in SCOPED_CALLER_MODULES)
            code_paths = (*caller_paths, "standalone_runtime_r1/runtime_environment.py",
                          "standalone_runtime_r1/" + DEPENDENCY_MODULE + ".py")
            code_refs = tuple(view.runtime_ref(name) for name in code_paths)
            code = code_stack.enter_context(adapter(pool.io_root, tuple(ref["relative_path"] for ref in code_refs)))
            dependency = _selected_runtime_module(DEPENDENCY_MODULE,
                    "standalone_runtime_r1/" + DEPENDENCY_MODULE + ".py", runtime, view, code)
            environment = _selected_runtime_module("runtime_environment",
                    "standalone_runtime_r1/runtime_environment.py", runtime, view, code)
            contracts = None
            if type(scope) is InstallationSourceScope:
                dependency.validate_installed_software_dependency_closure(view, environment.control_declarations(view))
            else:
                paths = dependency.CONTRACT_RELATIVE_PATHS
                require(type(paths) is dict and set(paths) == {"dependencies", "manifest", "current_data"},
                        "SOURCE_POOL_DEPENDENCY_CONTRACT_PATHS_REQUIRED")
                contract_refs = tuple(view.member_ref(paths[name]) for name in paths)
                contracts = code_stack.enter_context(adapter(pool.io_root, tuple(ref["relative_path"] for ref in contract_refs)))
                pool._check_scope(scope)
                code.replay()
                contracts.replay()
                dependency.validate_runtime_dependency_closure(view,
                    environment.control_declarations(view),
                    {"dependencies_bytes": contracts.raw[paths["dependencies"]],
                     "manifest_bytes": contracts.raw[paths["manifest"]],
                     "current_data_bytes": contracts.raw[paths["current_data"]],
                     "retired_target": dependency.RETIRED_CONTROL_TARGET})
                _complete_index_preflight(dependency, view, pool, adapter, code_stack, code, contracts)
            acquisition = _bound_acquisition_inputs(runtime, view, layout, installation, read,
                bootstrap_holders, tuple(set(pool.entries) | set(bootstrap_holders)))
            if contracts is not None:
                contracts.replay()
            code.replay()
            pool._check_scope(scope)
            # A from-import owns an independent alias. Retain then import this
            # selected finite family, preserving the original protected export.
            selected_callers = (authority, *(_selected_runtime_module(name, relative, runtime, view, code)
                                    for name, relative in zip(SCOPED_CALLER_MODULES, caller_paths)))
            code.replay()
            require(all(module.HeldFiles is original for module in selected_callers),
                    "SOURCE_POOL_ORIGINAL_CALLER_ALIAS_REQUIRED")
            callers = selected_callers
            for module in callers:
                module.HeldFiles = adapter
            _ACTIVE = pool
            _ACTIVE_ROOT_MEMBERS = view.root_members
            _ACTIVE_INSTALLATION = installation
            _ACTIVE_SOURCE_INPUTS = source_inputs
            _ACTIVE_ACQUISITION = None if acquisition is None else (pool, view, *acquisition)
            event("source.exact_pool.entered")
            yield pool
        finally:
            with _preserve_first_scope_failure():
                try:
                    changed = []
                    for module in reversed(callers):
                        if module.HeldFiles is adapter:
                            module.HeldFiles = original
                        else:
                            changed.append(module.__name__)
                    require(not changed, "SOURCE_POOL_ALIAS_OWNERSHIP_CHANGED")
                finally:
                    try:
                        try:
                            try:
                                if source_inputs is not None:
                                    # Last-lease EOF/SHA now belongs to API Source shutdown;
                                    # request Authorities still close their own fresh leases.
                                    call("source.process_inputs.retained_release", source_inputs.close, *sys.exc_info())
                            finally:
                                # Caller Code/contracts outlive the optional Source-only keeper.
                                call("source.selected_build.retained_release", code_stack.__exit__, *sys.exc_info())
                        finally:
                            call("source.exact_pool.normal_close", pool.close)  # Active leases still reject CLOSED.
                    finally:
                        # A failed close retains the scope guard and its live leases.
                        # A later entry cannot silently create a replacement pool.
                        if pool.state == "closed":
                            _ACTIVE = None
                            _ACTIVE_ROOT_MEMBERS = None
                            _ACTIVE_INSTALLATION = None
                            _ACTIVE_SOURCE_INPUTS = None
                            _ACTIVE_ACQUISITION = None
