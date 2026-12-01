"""MAS owning local Scope/lease mechanics; SOURCE_PROPOSED.

Owns no new Store, Root birth, provider, Clock sample or scientific grant.
Every effect uses the already retained original Store/namespace/db/mutex.
Fixed backend exports authenticate Source/caller/raw correspondence and call
the genuine held local owning verifier. Independent installation/actor/trust
and affected operation records remain required. Source identity, a profile
or successful pure DATA checks never confer an installation grant.
"""
import hashlib
import json
import sys
import threading
import types
import weakref
from .installed_package_closure import assert_installed_source_exports
from . import local_application_authentication_r2 as authentication
from . import local_original_phase_inputs as phase_inputs
from . import local_original_phase_boundary as phase_boundary

PHASES = ("FIRST_ANCHOR", "PREPARE", "EXPLICIT_START", "READ_ONLY_RESULT")
HEAD_SCHEMA = "mas-local-original-custody-head/0.1-source-proposed"
PROFILE_SCHEMA = "mas-local-original-phase-profile/0.1-source-proposed"
EVIDENCE_SCHEMA = "mas-local-original-effect-evidence/0.1-source-proposed"
_SOURCE_KEYS = frozenset(("local_application_authentication_r2",
    "local_original_phase_inputs", "local_original_phase_boundary", "local_entry",
    "local_owning_acceptance_verifier"))
_BUSINESS_MODULE_NAMES = types.MappingProxyType({
    "application": "mas_installed_product.backend.application",
    "reviewed_material_store": "mas_installed_product.backend.reviewed_material_store",
    "producer": "mas_installed_product.backend.first_wall_producer",
    "kernel": "mas_installed_product.backend.selected_env_calculation",
    "reader": "mas_installed_product.backend.material_scientific_reader",
    "intake": "mas_installed_product.backend.scientific_intake",
    "mapper": "mas_installed_product.backend.scientific_path_token_mapper",
    "quantity_adapter": "mas_installed_product.backend.env_r3_quantity_adapter",
    "transport": "mas_installed_product.backend.mode_release_custody",
    "request": "mas_installed_product.backend.first_wall_request_candidate",
    "consumer": "mas_installed_product.backend.first_wall_scientific_packet_consumer",
    "c12": "mas_installed_product.backend.first_wall_application",
    "binding": "mas_installed_product.backend.first_wall_original_binding",
    "body": "mas_installed_product.backend.first_wall_owner_branch_body"})
_BUSINESS_FUNCTION_NAMES = types.MappingProxyType({
    "application": ("acquire_original_first_wall_store_bridge",),
    "reviewed_material_store": ("namespace",),
    "producer": ("produce_baseline_source_mechanism", "produce_baseline_qualified"),
    "kernel": ("reconcile_quantity", "calculate_indicator_impact",
        "calculate_native_volume_intensity_impact"),
    "reader": ("inspect_material_scientific_projection_source_proposed",),
    "intake": ("inspect_first_wall_scientific_intake_source_proposed",
        "inspect_first_wall_reference_area_use_source_proposed"),
    "mapper": ("map_scientific_path_token_source_proposed",
        "map_scientific_scope_source_proposed"),
    "quantity_adapter": ("adapt_r3_quantity_reconciliation_source_proposed",),
    "transport": ("validate_transport_envelope",),
    "request": ("parse_raw", "canonical", "validate_scope_source",
        "validate_first_wall_owner_request_source",
        "validate_first_wall_result_read_request_source",
        "validate_first_wall_persisted_result_read_packet_source"),
    "consumer": ("consume_first_wall_scientific_packet", "replay_first_wall_scientific_packet_source"),
    "c12": ("bootstrap_original_first_wall_application",),
    "binding": ("_construct_original_first_wall_binding",),
    "body": ("_construct_first_wall_body_after_held_prelaunch",)})
_BUSINESS_CLASS_METHOD_NAMES = types.MappingProxyType({
    "application": types.MappingProxyType({"Store": ("__init__", "close"),
        "_FirstWallOperation": ("__init__",), "_FirstWallStoreBridge": ("__init__",)}),
    "reviewed_material_store": types.MappingProxyType({"ReviewedMaterialStore":
        ("__init__", "prepare_original_raw", "preparation_original_raw")}),
    "c12": types.MappingProxyType({"OriginalFirstWallApplicationCandidate":
        ("prepare_first_wall", "start_first_wall", "read_first_wall_result", "normal_close")}),
    "binding": types.MappingProxyType({"_OriginalFirstWallBinding": ("__init__",)}),
    "body": types.MappingProxyType({"_FirstWallOwnerBranchBody":
        ("prepare_first_wall", "start_first_wall", "read_first_wall_result")})})
HEAD_TABLE = "first_wall_custody_heads"
JOURNAL_TABLE = "first_wall_custody_journal"
HEAD_DDL = "CREATE TABLE first_wall_custody_heads(scope_key TEXT PRIMARY KEY,raw BLOB NOT NULL,sha TEXT NOT NULL)"
JOURNAL_DDL = "CREATE TABLE first_wall_custody_journal(event_id TEXT PRIMARY KEY,scope_key TEXT NOT NULL,kind TEXT NOT NULL,sequence INTEGER,raw BLOB NOT NULL,sha TEXT NOT NULL,UNIQUE(scope_key,kind,sequence))"
LAYOUT = ((HEAD_TABLE, HEAD_DDL), (JOURNAL_TABLE, JOURNAL_DDL))
_AUTH_ROLES = frozenset(("installation", "actor", "cleanup", "scientific"))
_BINDING_KEYS = frozenset(("store_id", "namespace_id", "installation_id", "actor_id",
    "once_id", "case_id", "mode_session_id", "component_id", "mode_id", "path_id"))
_SCOPE_KEYS = frozenset(("case_id", "mode_session_id", "component_id", "mode_id", "path_id"))
_COUNTER_KEYS = frozenset(("acquire", "settle", "prepare", "claim", "seal", "terminal"))
_NO_GRANTS = types.MappingProxyType({"scientific_ready": False, "release_admitted": False,
    "current_activation": False, "new_machine_input_allowed": False,
    "installation_qualified_by_this_Source": False, "actor_qualified_by_this_Source": False})
LOCAL_MUTABLE_STATE_NAMES = ("_SCOPES", "_LEASES", "_FAILURES", "_BOOTSTRAPS", "_INSTALLED", "_P0_ANCHORS")
_SCOPES = weakref.WeakKeyDictionary()
_LEASES = weakref.WeakKeyDictionary()
_FAILURES = {}
_BOOTSTRAPS = {}
_INSTALLED = {"attempted": False, "scope": None, "first_cause": None,
    "secondary_causes": [], "failed_context": None}
# Pending original DATA delegation only. No accepted Anchor is published here.
_P0_ANCHORS = {}
_P0_MODULE_NAMES = types.MappingProxyType({
    "codec": "mas_installed_product.local_offline_protocol_codec_source_proposed",
    "provisioner": "mas_installed_product.local_offline_trust_provisioner_source_proposed"})
_P0_SOURCE_PINS = types.MappingProxyType({
    "codec": (16811, "7321f60d3f5de8adb0e17958dd25d3f080ce22e3f3a8a1bb2468e1067270daec"),
    "provisioner": (55302, "2a050ddd8d6beec0365c8e3be4664012d6c9b423b2bf4d0387acef0e44a63834")})
_P0_SNAPSHOT_FIELDS = ("contract_id", "installation_id", "actor_id",
    "anchor_refs", "anchor_raws", "role_bindings", "store_directory",
    "store_policy", "policy_module", "policy_member_id", "namespace_module",
    "namespace_member_id", "persistent_store", "scope", "pre_store_actor_ref",
    "pre_store_actor_raw")
_P0_DELEGATE_NAMES = ("prepare_original_offline_trust_candidate_v1",
    "replay_original_offline_trust_candidate_v1", "inspect_original_role_policy_v1",
    "inspect_original_operation_policy_v1", "authenticate_original_statement_candidate_v1",
    "candidate_interface_status_v1", "assert_original_anchor_custody_v1",
    "assert_original_protected_statement_v1", "assert_original_protected_validity_v1",
    "assert_original_protected_operation_v1", "protected_custody_failure")

class LocalInstallationRefusal(ValueError):
    def __init__(self, code):
        self.code = code
        super().__init__(code)

class LocalInstallationQualificationUnavailable(RuntimeError):
    def __init__(self, code, *, original_scope=None, original_lease=None):
        self.code = code
        self.original_scope = original_scope
        self.original_lease = original_lease
        self.actual_qualification = None
        super().__init__(code)

def _need(value, code):
    if not value:
        raise LocalInstallationRefusal(code)

def _sha(raw):
    _need(type(raw) is bytes, "LOCAL_ORIGINAL_BYTES_REQUIRED")
    return hashlib.sha256(raw).hexdigest()

def _pairs(rows):
    result = {}
    for key, value in rows:
        _need(key not in result, "LOCAL_DUPLICATE_JSON_KEY")
        result[key] = value
    return result

def _nonfinite(value):
    raise LocalInstallationRefusal("LOCAL_NONFINITE_JSON_TOKEN")

def _object(raw):
    _need(type(raw) is bytes and bool(raw), "LOCAL_NONEMPTY_ORIGINAL_BYTES")
    value = json.loads(raw.decode("utf-8", "strict"),
        object_pairs_hook=_pairs, parse_constant=_nonfinite)
    _need(type(value) is dict, "LOCAL_JSON_OBJECT_REQUIRED")
    return value

def _raw(value):
    return json.dumps(value, ensure_ascii=True, sort_keys=True,
        separators=(",", ":"), allow_nan=False).encode("utf-8")

def _frozen(value):
    if type(value) is dict:
        return types.MappingProxyType({key: _frozen(item) for key, item in value.items()})
    if type(value) in (list, tuple):
        return tuple(_frozen(item) for item in value)
    return value

def _plain(value):
    if type(value) is types.MappingProxyType:
        return {key: _plain(item) for key, item in value.items()}
    if type(value) is tuple:
        return [_plain(item) for item in value]
    return value

def _cause(first, errors):
    for error in errors:
        _need(isinstance(error, BaseException), "LOCAL_ORIGINAL_CAUSE_TYPE")
        if first[0] is None:
            first[0] = error
        elif error is not first[0] and not any(error is old for old in first[1]):
            first[1].append(error)
    return None

def _failure_record(error, secondary):
    if error is None:
        return
    old = _FAILURES.get(id(error))
    causes = [] if old is None or old[0] is not error else list(old[1])
    for item in secondary:
        if item is not error and not any(item is previous for previous in causes):
            causes.append(item)
    _FAILURES[id(error)] = (error, tuple(causes))

def local_failure_custody(original_error):
    record = _FAILURES.get(id(original_error))
    result = {"first_original_cause": original_error,
        "secondary_original_causes": () if record is None or
        record[0] is not original_error else record[1], **_NO_GRANTS}
    context = _INSTALLED["failed_context"]
    if _INSTALLED["first_cause"] is original_error and context is not None:
        partial = context["partial"]
        rows = None if partial is None else vars(partial).get("_owned_resource_closes")
        # Detached diagnostics never expose a mutable trusted bootstrap table.
        result["bootstrap_failure"] = {
            "partial_owner_observed": partial is not None,
            "partial_owner_object_id": None if partial is None else id(partial),
            "partial_retain_consumed": context["retain_consumed"],
            "namespace_retain_consumed": context["namespace_consumed"],
            "namespace_retain_returned": context["namespace_returned"],
            "original_resource_closes": None if type(rows) is not list else tuple(
                {"resource_object_id": None if row.get("resource") is None else id(row["resource"]),
                    "enter_consumed": row.get("enter_consumed"),
                    "returned": row.get("returned"), "unknown": row.get("unknown"),
                    "original_error": row.get("error")} for row in rows),
            "original_close_consumed": None if partial is None else
                vars(partial).get("_close_consumed"),
            "original_close_returned": None if partial is None else
                vars(partial).get("_close_returned"),
            "original_close_unknown": None if partial is None else
                vars(partial).get("_close_unknown"),
            "physical_custody_closed_by_factory": False,
            "successful_scope_published": False}
    return result

def _module(name):
    _need(name in _SOURCE_KEYS or name in _BUSINESS_MODULE_NAMES,
        "LOCAL_FIXED_MODULE_ALIAS_REQUIRED")
    logical_name = _BUSINESS_MODULE_NAMES.get(name, "mas_installed_product." + name)
    value = sys.modules.get(logical_name)
    _need(type(value) is types.ModuleType and value.__name__ == logical_name,
        "LOCAL_GENUINE_FIXED_MODULE_NOT_DELIVERED:" + name)
    return value

def _exports(custody, member_id, module):
    _need(type(module) is types.ModuleType and sys.modules.get(module.__name__) is module,
        "LOCAL_ORIGINAL_MODULE_REFERENCE")
    return assert_installed_source_exports(
        custody=custody, member_id=member_id, module=module)

def _export(custody, member_id, module, name):
    exports = _exports(custody, member_id, module)
    selected = tuple(value for symbol, value in exports if symbol == name)
    _need(len(selected) == 1 and module.__dict__.get(name) is selected[0],
        "LOCAL_FIXED_EXPORT_REQUIRED:" + name)
    return selected[0]

def _own(scope):
    state = _SCOPES.get(scope)
    _need(type(scope) is LocalInstallationScope and state is not None and state["scope"] is scope,
        "LOCAL_ACTUAL_INSTALLED_SCOPE_REQUIRED")
    module = _module("local_entry")
    _need(_export(state["custody"], state["members"]["local_entry"], module,
        "LocalInstallationScope") is LocalInstallationScope and
        _export(state["custody"], state["members"]["local_entry"], module,
        "LocalOwnerLease") is LocalOwnerLease,
        "LOCAL_ACTUAL_SCOPE_LEASE_CLASS_SOURCE_DRIFT")
    state["custody"].replay()
    return state

def _fixed_auth(scope, lease, name, **extra):
    state = _own(scope)
    module = _module("local_application_authentication_r2")
    function = _export(state["custody"],
        state["members"]["local_application_authentication_r2"], module, name)
    _need(type(function) is types.FunctionType and function.__globals__ is vars(module),
        "LOCAL_FIXED_AUTHENTICATION_FUNCTION_REQUIRED")
    try:
        result = function(original_scope=scope, original_lease=lease,
            original_custody=state["custody"], **extra)
    except BaseException as original_error:
        secondaries = []
        try:
            getter = _export(state["custody"],
                state["members"]["local_application_authentication_r2"],
                module, "qualification_failure_custody")
            observation = getter(original_error)
            _need(type(observation) is dict and
                observation.get("first_original_cause") is original_error and
                type(observation.get("secondary_original_causes")) is tuple,
                "LOCAL_AUTHENTICATION_ORIGINAL_FAILURE_CUSTODY")
            secondaries.extend(observation["secondary_original_causes"])
        except BaseException as diagnostic_error:
            secondaries.append(diagnostic_error)
        _failure_record(original_error, secondaries)
        scope.retain_failure(original_error)
        for error in secondaries:
            scope.retain_failure(error)
        raise
    _need(result is None, "LOCAL_AUTHENTICATION_NONE_OR_ORIGINAL_RAISE")
    return None

def _original_member(custody, reference):
    _need(type(reference) is dict and set(reference) == {"member_id", "bytes", "sha256"} and
        type(reference["member_id"]) is str and bool(reference["member_id"]) and
        type(reference["bytes"]) is int and reference["bytes"] > 0 and
        type(reference["sha256"]) is str, "LOCAL_CLOSED_ORIGINAL_MEMBER_REFERENCE")
    value = custody.member_raw(reference["member_id"])
    _need(type(value) is bytes and len(value) == reference["bytes"] and
        _sha(value) == reference["sha256"], "LOCAL_ORIGINAL_MEMBER_RAW_PIN")
    return value

def _backend_call(*, original_scope, original_lease, original_custody,
        qualification_raws, caller_module, caller_function, caller_frame,
        requesting_frame, roles, expected_name, backend_frame):
    state = _own(original_scope)
    original_scope._same(allow_closed=expected_name == "validate_local_application_cleanup_v1")
    _need(original_custody is state["custody"] and
        caller_module is _module("local_application_authentication_r2") and
        caller_function is _export(original_custody,
            state["members"]["local_application_authentication_r2"],
            caller_module, expected_name) and
        type(caller_function) is types.FunctionType and
        type(caller_frame) is types.FrameType and
        caller_frame.f_code is caller_function.__code__ and
        caller_frame.f_globals is vars(caller_module) and
        requesting_frame is caller_frame.f_back and
        type(requesting_frame) is types.FrameType,
        "LOCAL_ORIGINAL_VERIFIER_CALLER_FRAME_SOURCE")
    invoke = vars(caller_module).get("_invoke")
    _need(type(invoke) is types.FunctionType and
        backend_frame.f_back.f_code is invoke.__code__ and
        backend_frame.f_back.f_globals is vars(caller_module),
        "LOCAL_FIXED_AUTH_ADAPTER_DIRECT_CALL_REQUIRED")
    _need(type(qualification_raws) is types.MappingProxyType and
        set(qualification_raws) == set(roles), "LOCAL_ORIGINAL_QUALIFICATION_ROLE_SET")
    for role in roles:
        original_ref = state["auth_inputs"][role]
        pair = qualification_raws[role]
        _need(type(pair) is tuple and len(pair) == 2 and
            pair[0] is original_ref and original_ref is not None and
            pair[1] is original_custody.member_raw(original_ref["member_id"]) and
            type(pair[1]) is bytes and len(pair[1]) == original_ref["bytes"] and
            _sha(pair[1]) == original_ref["sha256"],
            "LOCAL_VERIFIER_SAME_ORIGINAL_QUALIFICATION_RAW_REF")
    if original_lease is not None:
        _need(type(original_lease) is LocalOwnerLease and
            _LEASES.get(original_lease) is not None and
            original_lease.installation_scope is original_scope,
            "LOCAL_VERIFIER_ORIGINAL_LEASE_CLASS_REFERENCE")
    original_custody.replay()
    return None

def _delegate_owning_verifier(scope, name, **arguments):
    state = _own(scope)
    module = _module("local_owning_acceptance_verifier")
    function = _export(state["custody"],
        state["members"]["local_owning_acceptance_verifier"], module, name)
    _need(type(function) is types.FunctionType and function.__globals__ is vars(module),
        "LOCAL_FIXED_OWNING_VERIFIER_SOURCE_REQUIRED")
    first, secondary = None, []
    try:
        returned = function(**arguments)
        _need(returned is None, "LOCAL_OWNING_VERIFIER_NONE_OR_ORIGINAL_RAISE")
    except BaseException as error:
        first = error
        try:
            getter = _export(state["custody"],
                state["members"]["local_owning_acceptance_verifier"],
                module, "qualification_failure_custody")
            observation = getter(error)
            _need(observation is None or type(observation) is dict and
                observation.get("first") is error and
                type(observation.get("secondary")) is tuple,
                "LOCAL_OWNING_VERIFIER_ORIGINAL_CAUSE_CUSTODY")
            if observation is not None:
                secondary.extend(observation["secondary"])
        except BaseException as diagnostic:
            secondary.append(diagnostic)
    finally:
        try:
            _need(_export(state["custody"],
                state["members"]["local_owning_acceptance_verifier"], module, name)
                is function, "LOCAL_OWNING_VERIFIER_AFTER_CALL_SOURCE_DRIFT")
            state["custody"].replay()
        except BaseException as error:
            if first is None:
                first = error
            elif error is not first:
                secondary.append(error)
    if first is not None:
        _failure_record(first, secondary)
        scope.retain_failure(first)
        for error in secondary:
            scope.retain_failure(error)
        raise first
    return None

def _fixed_auth_return(scope, lease, name, **extra):
    _need(type(scope) is LocalInstallationScope,
        "LOCAL_ACTUAL_INSTALLED_SCOPE_REQUIRED")
    state = _own(scope)
    module = _module("local_application_authentication_r2")
    function = _export(state["custody"],
        state["members"]["local_application_authentication_r2"], module, name)
    _need(type(function) is types.FunctionType and function.__globals__ is vars(module),
        "LOCAL_FIXED_AUTHENTICATION_FUNCTION_REQUIRED")
    try:
        result = function(original_scope=scope, original_lease=lease,
            original_custody=state["custody"], **extra)
    except BaseException as original_error:
        secondaries = []
        try:
            getter = _export(state["custody"],
                state["members"]["local_application_authentication_r2"],
                module, "qualification_failure_custody")
            observation = getter(original_error)
            _need(type(observation) is dict and
                observation.get("first_original_cause") is original_error and
                type(observation.get("secondary_original_causes")) is tuple,
                "LOCAL_AUTHENTICATION_ORIGINAL_FAILURE_CUSTODY")
            secondaries.extend(observation["secondary_original_causes"])
        except BaseException as diagnostic_error:
            secondaries.append(diagnostic_error)
        _failure_record(original_error, secondaries)
        LocalInstallationScope.retain_failure(scope, original_error)
        for error in secondaries:
            LocalInstallationScope.retain_failure(scope, error)
        raise
    _need(type(result) is tuple and len(result) == 3,
        "LOCAL_PROTECTED_SCIENTIFIC_RETURN_TRIPLE")
    return result

def _backend_call_return(*, original_scope, original_lease, original_custody,
        qualification_raws, caller_module, caller_function, caller_frame,
        requesting_frame, roles, expected_name, backend_frame):
    _need(type(original_scope) is LocalInstallationScope,
        "LOCAL_ACTUAL_INSTALLED_SCOPE_REQUIRED")
    _need(expected_name == "read_local_scientific_method_producer_acceptance_v1",
        "LOCAL_FIXED_SCIENTIFIC_RETURN_UPPER_REQUIRED")
    state = _own(original_scope)
    LocalInstallationScope._same(original_scope)
    _need(original_custody is state["custody"] and
        caller_module is _module("local_application_authentication_r2") and
        caller_function is _export(original_custody,
            state["members"]["local_application_authentication_r2"],
            caller_module, expected_name) and
        type(caller_function) is types.FunctionType and
        type(caller_frame) is types.FrameType and
        caller_frame.f_code is caller_function.__code__ and
        caller_frame.f_globals is vars(caller_module) and
        requesting_frame is caller_frame.f_back and
        type(requesting_frame) is types.FrameType,
        "LOCAL_ORIGINAL_VERIFIER_CALLER_FRAME_SOURCE")
    invoke = vars(caller_module).get("_invoke_return")
    _need(type(invoke) is types.FunctionType and
        backend_frame.f_back.f_code is invoke.__code__ and
        backend_frame.f_back.f_globals is vars(caller_module),
        "LOCAL_FIXED_AUTH_ADAPTER_DIRECT_CALL_REQUIRED")
    _need(type(qualification_raws) is types.MappingProxyType and
        set(qualification_raws) == set(roles), "LOCAL_ORIGINAL_QUALIFICATION_ROLE_SET")
    for role in roles:
        original_ref = state["auth_inputs"][role]
        pair = qualification_raws[role]
        _need(type(pair) is tuple and len(pair) == 2 and
            pair[0] is original_ref and original_ref is not None and
            pair[1] is original_custody.member_raw(original_ref["member_id"]) and
            type(pair[1]) is bytes and len(pair[1]) == original_ref["bytes"] and
            _sha(pair[1]) == original_ref["sha256"],
            "LOCAL_VERIFIER_SAME_ORIGINAL_QUALIFICATION_RAW_REF")
    if original_lease is not None:
        _need(type(original_lease) is LocalOwnerLease and
            _LEASES.get(original_lease) is not None and
            original_lease.installation_scope is original_scope,
            "LOCAL_VERIFIER_ORIGINAL_LEASE_CLASS_REFERENCE")
    original_custody.replay()
    return None

def _delegate_owning_verifier_return(scope, name, **arguments):
    _need(type(scope) is LocalInstallationScope,
        "LOCAL_ACTUAL_INSTALLED_SCOPE_REQUIRED")
    _need(name == "read_local_scientific_method_producer_acceptance_v1",
        "LOCAL_FIXED_SCIENTIFIC_RETURN_VERIFIER_REQUIRED")
    state = _own(scope)
    module = _module("local_owning_acceptance_verifier")
    function = _export(state["custody"],
        state["members"]["local_owning_acceptance_verifier"], module, name)
    _need(type(function) is types.FunctionType and function.__globals__ is vars(module),
        "LOCAL_FIXED_OWNING_VERIFIER_SOURCE_REQUIRED")
    first, secondary, returned = None, [], None
    try:
        returned = function(**arguments)
        _need(type(returned) is tuple and len(returned) == 3,
            "LOCAL_PROTECTED_SCIENTIFIC_RETURN_TRIPLE")
    except BaseException as error:
        first = error
        try:
            getter = _export(state["custody"],
                state["members"]["local_owning_acceptance_verifier"],
                module, "qualification_failure_custody")
            observation = getter(error)
            _need(observation is None or type(observation) is dict and
                observation.get("first") is error and
                type(observation.get("secondary")) is tuple,
                "LOCAL_OWNING_VERIFIER_ORIGINAL_CAUSE_CUSTODY")
            if observation is not None:
                secondary.extend(observation["secondary"])
        except BaseException as diagnostic:
            secondary.append(diagnostic)
    finally:
        try:
            _need(_export(state["custody"],
                state["members"]["local_owning_acceptance_verifier"], module, name)
                is function, "LOCAL_OWNING_VERIFIER_AFTER_CALL_SOURCE_DRIFT")
            state["custody"].replay()
        except BaseException as error:
            if first is None:
                first = error
            elif error is not first:
                secondary.append(error)
    if first is not None:
        _failure_record(first, secondary)
        LocalInstallationScope.retain_failure(scope, first)
        for error in secondary:
            LocalInstallationScope.retain_failure(scope, error)
        raise first
    return returned

def read_local_scientific_method_producer_binding_v1(*, original_scope, original_lease,
        original_custody, qualification_raws, caller_module, caller_function,
        caller_frame, requesting_frame, original_input_association,
        required_assessment_purpose=None):
    _backend_call_return(original_scope=original_scope, original_lease=original_lease,
        original_custody=original_custody, qualification_raws=qualification_raws,
        caller_module=caller_module, caller_function=caller_function,
        caller_frame=caller_frame, requesting_frame=requesting_frame,
        roles=("installation", "actor", "scientific"),
        expected_name="read_local_scientific_method_producer_acceptance_v1", backend_frame=sys._getframe())
    _need(original_input_association is phase_inputs._ASSOCIATIONS.get(original_scope),
        "LOCAL_SAME_SCIENTIFIC_INPUT_ASSOCIATION")
    if required_assessment_purpose is not None:
        _need(type(required_assessment_purpose) is str and
            required_assessment_purpose == "slot_candidate_ranges_component_known_slot_sum",
            "LOCAL_EXPLICIT_SCOPED_ASSESSMENT_PURPOSE")
        state = _own(original_scope)
        module = _module("local_owning_acceptance_verifier")
        function = _export(original_custody,
            state["members"]["local_owning_acceptance_verifier"], module,
            "read_local_scientific_method_producer_acceptance_v1")
        code = function.__code__
        if "required_assessment_purpose" not in code.co_varnames[
                code.co_argcount:code.co_argcount + code.co_kwonlyargcount]:
            raise LocalInstallationQualificationUnavailable(
                "LOCAL_SCOPED_PURPOSE_OWNING_READER_ABI_NOT_SELECTED",
                original_scope=original_scope, original_lease=original_lease)
        return _delegate_owning_verifier_return(original_scope,
            "read_local_scientific_method_producer_acceptance_v1", original_scope=original_scope,
            original_lease=original_lease, original_custody=original_custody,
            qualification_raws=qualification_raws, caller_module=caller_module,
            caller_function=caller_function, caller_frame=caller_frame,
            requesting_frame=requesting_frame,
            original_input_association=original_input_association,
            required_assessment_purpose=required_assessment_purpose)
    return _delegate_owning_verifier_return(original_scope,
        "read_local_scientific_method_producer_acceptance_v1", original_scope=original_scope,
        original_lease=original_lease, original_custody=original_custody,
        qualification_raws=qualification_raws, caller_module=caller_module,
        caller_function=caller_function, caller_frame=caller_frame,
        requesting_frame=requesting_frame,
        original_input_association=original_input_association)

def verify_local_installation_actor_binding_v1(*, original_scope, original_lease,
        original_custody, qualification_raws, caller_module, caller_function,
        caller_frame, requesting_frame, operation):
    _need(type(operation) is str and operation, "LOCAL_ACTUAL_OPERATION_LITERAL")
    _backend_call(original_scope=original_scope, original_lease=original_lease,
        original_custody=original_custody, qualification_raws=qualification_raws,
        caller_module=caller_module, caller_function=caller_function,
        caller_frame=caller_frame, requesting_frame=requesting_frame,
        roles=("installation", "actor"), expected_name="validate_local_application_scope_v1",
        backend_frame=sys._getframe())
    return _delegate_owning_verifier(original_scope,
        "verify_local_installation_actor_acceptance_v1", original_scope=original_scope,
        original_lease=original_lease, original_custody=original_custody,
        qualification_raws=qualification_raws, caller_module=caller_module,
        caller_function=caller_function, caller_frame=caller_frame,
        requesting_frame=requesting_frame,
        operation=operation)

def verify_local_cleanup_binding_v1(*, original_scope, original_lease,
        original_custody, qualification_raws, caller_module, caller_function,
        caller_frame, requesting_frame, original_first_cause):
    _need(original_first_cause is None or isinstance(original_first_cause, BaseException),
        "LOCAL_ORIGINAL_CLEANUP_CAUSE_REQUIRED")
    _backend_call(original_scope=original_scope, original_lease=original_lease,
        original_custody=original_custody, qualification_raws=qualification_raws,
        caller_module=caller_module, caller_function=caller_function,
        caller_frame=caller_frame, requesting_frame=requesting_frame,
        roles=("installation", "actor", "cleanup"),
        expected_name="validate_local_application_cleanup_v1", backend_frame=sys._getframe())
    return _delegate_owning_verifier(original_scope,
        "verify_local_cleanup_acceptance_v1", original_scope=original_scope,
        original_lease=original_lease, original_custody=original_custody,
        qualification_raws=qualification_raws, caller_module=caller_module,
        caller_function=caller_function, caller_frame=caller_frame,
        requesting_frame=requesting_frame,
        original_first_cause=original_first_cause)

def verify_local_scientific_binding_v1(*, original_scope, original_lease,
        original_custody, qualification_raws, caller_module, caller_function,
        caller_frame, requesting_frame, original_input_association):
    _backend_call(original_scope=original_scope, original_lease=original_lease,
        original_custody=original_custody, qualification_raws=qualification_raws,
        caller_module=caller_module, caller_function=caller_function,
        caller_frame=caller_frame, requesting_frame=requesting_frame,
        roles=("installation", "actor", "scientific"),
        expected_name="validate_local_scientific_eligibility_v1", backend_frame=sys._getframe())
    _need(original_input_association is phase_inputs._ASSOCIATIONS.get(original_scope),
        "LOCAL_SAME_SCIENTIFIC_INPUT_ASSOCIATION")
    return _delegate_owning_verifier(original_scope,
        "verify_local_scientific_acceptance_v1", original_scope=original_scope,
        original_lease=original_lease, original_custody=original_custody,
        qualification_raws=qualification_raws, caller_module=caller_module,
        caller_function=caller_function, caller_frame=caller_frame,
        requesting_frame=requesting_frame,
        original_input_association=original_input_association)

def verify_local_cold_recovery_binding_v1(*, original_scope, original_lease,
        original_custody, qualification_raws, caller_module, caller_function,
        caller_frame, requesting_frame, original_recovery_association):
    _backend_call(original_scope=original_scope, original_lease=original_lease,
        original_custody=original_custody, qualification_raws=qualification_raws,
        caller_module=caller_module, caller_function=caller_function,
        caller_frame=caller_frame, requesting_frame=requesting_frame,
        roles=("installation", "actor"),
        expected_name="validate_local_cold_recovery_v1", backend_frame=sys._getframe())
    state = _SCOPES[original_scope]
    proposal = state["cold_proposal"]
    observation_class = _export(original_custody,
        state["members"]["local_original_phase_inputs"],
        _module("local_original_phase_inputs"), "LocalColdRecoveryDataObservation")
    _need(proposal is not None and original_lease is original_scope.lease and
        original_lease.phase == "READ_ONLY_RESULT" and
        original_scope.original_lease_history == [original_lease] and
        type(original_recovery_association) is observation_class and
        original_recovery_association.business_tuple is proposal["business_tuple"] and
        original_recovery_association.recovery_raw is proposal["recovery_raw"] and
        original_recovery_association.original_evidence_tuple is proposal["evidence_tuple"] and
        dict(original_recovery_association.expected_scope) == dict(original_scope.expected_c12_scope),
        "LOCAL_COLD_FIXED_ORIGINAL_ASSOCIATION_REFERENCE")
    return _delegate_owning_verifier(original_scope,
        "verify_local_cold_recovery_acceptance_v1", original_scope=original_scope,
        original_lease=original_lease, original_custody=original_custody,
        qualification_raws=qualification_raws, caller_module=caller_module,
        caller_function=caller_function, caller_frame=caller_frame,
        requesting_frame=requesting_frame,
        original_recovery_association=original_recovery_association)

class LocalPhaseState:
    """Pure, resource-free head planning; DATA neither actor nor execution grant."""
    def __init__(self, *, phase, binding, previous_head_raw, original_clock_lineage_ref):
        _need(type(phase) is str and phase in PHASES and type(binding) is dict and
            set(binding) == _BINDING_KEYS and
            all(type(value) is str and value for value in binding.values()),
            "LOCAL_PHASE_BINDING_DATA")
        _need(binding["mode_id"] == "material_mode" and binding["path_id"] == "Path_A",
            "LOCAL_PHASE_MODE_PATH_LITERAL")
        _need(previous_head_raw is None or type(previous_head_raw) is bytes,
            "LOCAL_HEAD_ORIGINAL_BYTES_OR_NULL")
        _need(original_clock_lineage_ref is None or type(original_clock_lineage_ref) is dict and
            set(original_clock_lineage_ref) == {"member_id", "bytes", "sha256"},
            "LOCAL_CLOCK_LINEAGE_EXPLICIT_RAW_REF_OR_NULL")
        self.phase = phase
        self.binding = _frozen(binding)
        self.clock_lineage_ref = _frozen(original_clock_lineage_ref)
        self.scope_key = "LOCAL_ORIGINAL_CUSTODY_" + _sha(_raw(binding))
        self.head = previous_head_raw
        self.sequence = 0
        self.counters = {key: 0 for key in _COUNTER_KEYS}
        self.phase_counts = {key: 0 for key in _COUNTER_KEYS}
        self._pending = None
        if previous_head_raw is None:
            _need(phase == "FIRST_ANCHOR", "LOCAL_FIRST_PHASE_REQUIRED_FOR_EMPTY_HEAD")
        else:
            old = self._head(previous_head_raw, current_phase=False)
            _need(old["phase"] in PHASES and PHASES.index(phase) == PHASES.index(old["phase"]) + 1 and
                old["counters"]["settle"] > 0, "LOCAL_HEAD_PHASE_PREDECESSOR")
            self.sequence = old["sequence"]
            self.counters = dict(old["counters"])

    def _head(self, raw, *, current_phase=True):
        value = _object(raw)
        _need(set(value) == {"schema_version", "binding", "phase", "sequence",
            "previous_sha256", "event", "scope_key", "counters", "phase_counts", "clock_lineage_ref"} and
            value["schema_version"] == HEAD_SCHEMA and value["binding"] == _plain(self.binding) and
            value["scope_key"] == self.scope_key and value["clock_lineage_ref"] ==
            _plain(self.clock_lineage_ref) and type(value["sequence"]) is int and
            value["sequence"] > 0 and type(value["event"]) is str and value["event"] and
            type(value["counters"]) is dict and set(value["counters"]) == _COUNTER_KEYS and
            all(type(count) is int and count >= 0 for count in value["counters"].values()) and
            type(value["phase_counts"]) is dict and set(value["phase_counts"]) == _COUNTER_KEYS and
            all(type(count) is int and 0 <= count <= 1 for count in value["phase_counts"].values()) and
            (not current_phase or value["phase"] == self.phase), "LOCAL_HEAD_EXACT_DATA")
        previous = value["previous_sha256"]
        _need(previous is None and value["sequence"] == 1 or
            type(previous) is str and len(previous) == 64 and
            all(char in "0123456789abcdef" for char in previous),
            "LOCAL_HEAD_PREDECESSOR_SHA256")
        return value

    def issue(self, event, *, consume=None):
        _need(self._pending is None and type(event) is str and event,
            "LOCAL_HEAD_CAS_ONE_PENDING")
        counts = dict(self.counters)
        phase_counts = dict(self.phase_counts)
        if consume is not None:
            _need(consume in _COUNTER_KEYS and phase_counts[consume] == 0,
                "LOCAL_HEAD_PHASE_CONSUME_ONCE")
            counts[consume] += 1
            phase_counts[consume] = 1
        raw = _raw({"schema_version": HEAD_SCHEMA, "binding": _plain(self.binding),
            "phase": self.phase, "sequence": self.sequence + 1,
            "previous_sha256": None if self.head is None else _sha(self.head),
            "event": event, "scope_key": self.scope_key, "counters": counts,
            "phase_counts": phase_counts,
            "clock_lineage_ref": _plain(self.clock_lineage_ref)})
        _need(len(raw) <= 32768, "LOCAL_ORIGINAL_BRIDGE_HEAD_STORAGE_BOUND")
        self._head(raw)
        frame = (self.scope_key, self.binding["once_id"] + ":" +
            str(self.sequence + 1) + ":" + event, self.sequence + 1, self.head, raw)
        self._pending = frame
        return frame

    def acknowledge_data(self, frame, *, observed_head, observed_row):
        _need(frame is self._pending and type(frame) is tuple and len(frame) == 5 and
            frame[3] is self.head and frame[2] == self.sequence + 1 and
            observed_head == (frame[4], _sha(frame[4])) and
            observed_row == (frame[0], "HEAD", frame[2], frame[4], _sha(frame[4])),
            "LOCAL_EXACT_CAS_READBACK_DATA")
        value = self._head(frame[4])
        self.head, self.sequence = frame[4], frame[2]
        self.counters = dict(value["counters"])
        self.phase_counts = dict(value["phase_counts"])
        self._pending = None
        return None

    def to_data(self):
        return {"phase": self.phase, "sequence": self.sequence, "scope_key": self.scope_key,
            "head_sha256": None if self.head is None else _sha(self.head),
            "counters": dict(self.counters), "phase_counts": dict(self.phase_counts),
            "pending": self._pending is not None,
            "state_is_resource_free_DATA": True, **_NO_GRANTS}

def plan_local_cold_read_head_data(*, binding, original_head_raw,
        original_clock_lineage_ref):
    """Pure retained-head DATA planning, never prior closure/actor qualification."""
    _need(type(original_head_raw) is bytes and original_head_raw,
        "LOCAL_COLD_RETAINED_HEAD_DATA_REQUIRED")
    state = LocalPhaseState(phase="FIRST_ANCHOR", binding=binding,
        previous_head_raw=None, original_clock_lineage_ref=original_clock_lineage_ref)
    state.phase = "READ_ONLY_RESULT"
    value = state._head(original_head_raw, current_phase=False)
    _need(value["phase"] in ("EXPLICIT_START", "READ_ONLY_RESULT") and
        value["phase_counts"]["acquire"] == 1 and value["phase_counts"]["settle"] == 1,
        "LOCAL_COLD_RETAINED_HEAD_SETTLED_DATA_REQUIRED")
    state.head, state.sequence = original_head_raw, value["sequence"]
    state.counters = dict(value["counters"])
    # This new READ observation has not acquired/settled anything yet; cumulative
    # lineage remains intact. DATA shape is not an old RAM lease or owner proof.
    state.phase_counts = {key: 0 for key in _COUNTER_KEYS}
    return state

class LocalInstallationScope:
    def __init__(self, *, original_store, original_store_namespace, original_custody,
            local_product_source_members, local_authentication_inputs,
            original_store_member_id, original_namespace_member_id, expected_c12_scope,
            original_business_source_members, original_business_modules,
            original_trust_binding=None, pre_store_verification=None,
            original_continuity_borrow=None, original_continuity_member_id=None):
        _need(sys._getframe(1).f_code is create_local_installation_scope_v1.__code__ and
            sys._getframe(1).f_globals is globals(), "LOCAL_FIXED_ENTRY_CONSTRUCTION_REQUIRED")
        _need(type(local_product_source_members) is types.MappingProxyType and
            set(local_product_source_members) == _SOURCE_KEYS and
            all(type(item) is str and item for item in local_product_source_members.values()),
            "LOCAL_FIXED_SOURCE_MEMBER_MAP")
        _need(type(local_authentication_inputs) is types.MappingProxyType and
            set(local_authentication_inputs) == _AUTH_ROLES and
            all(ref is None or type(ref) is types.MappingProxyType and
                set(ref) == {"member_id", "bytes", "sha256"} for ref in
                local_authentication_inputs.values()), "LOCAL_ORIGINAL_AUTHENTICATION_REF_MAP")
        _need(type(expected_c12_scope) is types.MappingProxyType and
            set(expected_c12_scope) == _SCOPE_KEYS and
            all(type(item) is str and item for item in expected_c12_scope.values()) and
            expected_c12_scope["mode_id"] == "material_mode" and
            expected_c12_scope["path_id"] == "Path_A", "LOCAL_ORIGINAL_C12_SCOPE_FIVE")
        _need(type(original_business_source_members) is types.MappingProxyType and
            type(original_business_modules) is types.MappingProxyType and
            set(original_business_source_members) == set(_BUSINESS_MODULE_NAMES) and
            set(original_business_modules) == set(_BUSINESS_MODULE_NAMES) and
            all(type(value) is str and value for value in original_business_source_members.values()),
            "LOCAL_FIXED_BUSINESS_SOURCE_MODULE_MAP_FOURTEEN")
        for alias in _BUSINESS_MODULE_NAMES:
            _need(original_business_modules[alias] is _module(alias),
                "LOCAL_ORIGINAL_BUSINESS_MODULE_REFERENCE:" + alias)
            _exports(original_custody, original_business_source_members[alias],
                original_business_modules[alias])
        _need(original_store_member_id == original_business_source_members["application"] and
            original_namespace_member_id == original_business_source_members["reviewed_material_store"],
            "LOCAL_STORE_NAMESPACE_BUSINESS_SOURCE_MEMBER_JOIN")
        application = original_business_modules["application"]
        namespace_module = original_business_modules["reviewed_material_store"]
        store_class = _export(original_custody, original_store_member_id, application, "Store")
        namespace_class = _export(original_custody, original_namespace_member_id,
            namespace_module, "ReviewedMaterialStore")
        _need(type(original_store) is store_class and
            type(original_store_namespace) is namespace_class and
            original_store_namespace.owner is original_store and
            vars(original_store).get("_reviewed_material_namespace") is original_store_namespace and
            vars(original_store).get("_db") is not None and
            vars(original_store).get("_mutex") is not None and
            vars(original_store).get("_close_consumed") is False,
            "LOCAL_SAME_EXISTING_ORIGINAL_STORE_NAMESPACE")
        self.owner = self.original_store = original_store
        self.namespace = self.original_store_namespace = original_store_namespace
        self.db, self.mutex = original_store._db, original_store._mutex
        self.custody = original_custody
        self.local_product_source_members = local_product_source_members
        self.local_authentication_inputs = local_authentication_inputs
        self.original_business_source_members = original_business_source_members
        self.original_business_modules = original_business_modules
        self.original_trust_binding = original_trust_binding
        self.pre_store_verification = pre_store_verification
        _need(original_continuity_borrow is None or pre_store_verification is None,
            "LOCAL_DISTINCT_NEW_STORE_OR_EXISTING_OWNER_BRANCH")
        self.original_continuity_borrow = original_continuity_borrow
        self.original_continuity_member_id = original_continuity_member_id
        if original_continuity_borrow is not None:
            method = _continuity_method(original_custody, original_continuity_member_id,
                original_continuity_borrow, "assert_original_adopted_binding_v1")
            _need(method(original_continuity_borrow) is None,
                "LOCAL_EXISTING_ADOPTION_NONE_OR_ORIGINAL_RAISE")
        else:
            _need(original_continuity_member_id is None,
                "LOCAL_NO_UNASSOCIATED_CONTINUITY_SOURCE_MEMBER")
        self.expected_c12_scope = expected_c12_scope
        self.lease = None
        self.original_lease_history = []
        self.local_ingress_state = "PAUSED"
        self.business_ingress_inflight = 0
        self.close_request_consumed = False
        self.store_close_call_consumed = False
        self.store_close_call_returned = False
        self.store_close_state = "OPEN_OBSERVED"
        self.first_cause, self.secondary_causes = None, []
        close_rows = vars(original_store).get("_owned_resource_closes")
        _need(type(close_rows) is list and len(close_rows) == 2 and
            all(type(row) is dict and set(row) == {
                "resource", "enter_consumed", "returned", "unknown", "error"} and
                row["enter_consumed"] is False and row["unknown"] is False
                for row in close_rows), "LOCAL_ORIGINAL_OPEN_RESOURCE_LEDGER")
        _SCOPES[self] = {"scope": self, "owner": original_store,
            "namespace": original_store_namespace, "db": self.db, "mutex": self.mutex,
            "custody": original_custody, "members": local_product_source_members,
            "auth_inputs": local_authentication_inputs, "scope_data": expected_c12_scope,
            "business_members": original_business_source_members,
            "business_modules": original_business_modules,
            "trust_binding": original_trust_binding, "pre_store_verification": pre_store_verification,
            "continuity_borrow": original_continuity_borrow,
            "continuity_member": original_continuity_member_id, "continuity_bound": False,
            "ports": None, "source_class_functions": {},
            "store_member": original_store_member_id, "namespace_member": original_namespace_member_id,
            "store_class": store_class, "namespace_class": namespace_class,
            "close_function": vars(store_class).get("close"),
            "history": self.original_lease_history, "close_result": None,
            "cold_proposal": None,
            "store_rows": close_rows, "store_resources": tuple(row["resource"] for row in close_rows),
            "physical_custody_close_entered": False, "physical_custody_close_result": None,
            "scope_close_method": LocalInstallationScope.close_original_store_once,
            "scope_close_code": LocalInstallationScope.close_original_store_once.__code__,
            "entry_module": _module("local_entry")}
        _own(self)
        self._same()

    def _same(self, *, allow_closed=False):
        state = _own(self)
        _need(self.owner is self.original_store is state["owner"] and
            self.namespace is self.original_store_namespace is state["namespace"] and
            self.db is state["db"] and self.mutex is state["mutex"] and
            self.custody is state["custody"] and
            self.local_product_source_members is state["members"] and
            self.local_authentication_inputs is state["auth_inputs"] and
            self.original_business_source_members is state["business_members"] and
            self.original_business_modules is state["business_modules"] and
            self.original_trust_binding is state["trust_binding"] and
            self.pre_store_verification is state["pre_store_verification"] and
            self.original_continuity_borrow is state["continuity_borrow"] and
            self.original_continuity_member_id is state["continuity_member"] and
            self.expected_c12_scope is state["scope_data"] and
            self.original_lease_history is state["history"] and
            self.namespace.owner is self.owner and
            vars(self.owner).get("_reviewed_material_namespace") is self.namespace and
            self.owner._mutex is self.mutex and
            (self.owner._db is self.db or allow_closed and self.owner._db is None),
            "LOCAL_ORIGINAL_RESOURCE_GRAPH_DRIFT")
        _need(self.lease is None and not self.original_lease_history or
            self.original_lease_history and self.original_lease_history[-1] is self.lease and
            all(type(item) is LocalOwnerLease and _LEASES.get(item) is not None and
                item.installation_scope is self for item in self.original_lease_history),
            "LOCAL_ORIGINAL_LEASE_HISTORY_IDENTITY")
        for alias in _BUSINESS_MODULE_NAMES:
            _need(self.original_business_modules[alias] is _module(alias),
                "LOCAL_ORIGINAL_BUSINESS_MODULE_DRIFT:" + alias)
            _exports(self.custody, self.original_business_source_members[alias],
                self.original_business_modules[alias])
        application = self.original_business_modules["application"]
        namespace_module = self.original_business_modules["reviewed_material_store"]
        _need(_export(self.custody, state["store_member"], application, "Store") is
            state["store_class"] and vars(state["store_class"]).get("close") is
            state["close_function"] and
            _export(self.custody, state["namespace_member"], namespace_module,
                "ReviewedMaterialStore") is state["namespace_class"],
            "LOCAL_RETAINED_STORE_SOURCE_METHOD_DRIFT")
        if state["continuity_borrow"] is not None:
            replay = _continuity_method(self.custody, state["continuity_member"],
                state["continuity_borrow"], "replay_original_v1")
            _need(replay(state["continuity_borrow"]) is None,
                "LOCAL_EXISTING_OWNER_REPLAY_NONE_OR_ORIGINAL_RAISE")
        _need(type(self.business_ingress_inflight) is int and self.business_ingress_inflight >= 0 and
            self.local_ingress_state in ("PAUSED", "RUNNING", "DRAINED", "CLOSED"),
            "LOCAL_INGRESS_MECHANICAL_STATE")
        return None

    def require_original_owner(self, owner, namespace):
        self._same()
        _need(owner is self.owner and namespace is self.namespace and
            namespace.owner is owner and vars(owner).get("_db") is self.db and
            vars(owner).get("_mutex") is self.mutex and
            vars(owner).get("_reviewed_material_namespace") is namespace,
            "LOCAL_REQUIRED_SAME_ORIGINAL_OWNER_NAMESPACE")
        return None

    def require_original_business_export_v1(self, alias, name, *, container=None):
        self._same()
        _need(alias in _BUSINESS_MODULE_NAMES and type(name) is str,
            "LOCAL_FIXED_BUSINESS_EXPORT_ALIAS")
        state = _SCOPES[self]
        module, member = self.original_business_modules[alias], self.original_business_source_members[alias]
        if container is None:
            _need(name in _BUSINESS_FUNCTION_NAMES.get(alias, ()),
                "LOCAL_FIXED_BUSINESS_FUNCTION_NOT_LISTED")
            function = _export(self.custody, member, module, name)
        else:
            _need(type(container) is type and container.__module__ == module.__name__,
                "LOCAL_ORIGINAL_BUSINESS_CLASS_REQUIRED")
            class_name = container.__name__
            _need(name in _BUSINESS_CLASS_METHOD_NAMES.get(alias, {}).get(class_name, ()) and
                _export(self.custody, member, module, class_name) is container,
                "LOCAL_FIXED_BUSINESS_CLASS_METHOD_NOT_LISTED")
            function = vars(container).get(name)
        _need(type(function) is types.FunctionType and function.__globals__ is vars(module),
            "LOCAL_ACTUAL_HELD_SOURCE_FUNCTION_REQUIRED")
        # The fixed Source guard authenticates every complete original class
        # descriptor/code/default/global before any method is selected.
        key = (alias, name, container)
        retained = state["source_class_functions"].get(key)
        current = (module, member, function, function.__code__,
            function.__defaults__, function.__kwdefaults__)
        if retained is None:
            state["source_class_functions"][key] = current
        else:
            _need(retained[0] is module and retained[1] == member and
                all(old is new for old, new in zip(retained[2:], current[2:])),
                "LOCAL_ORIGINAL_RETAINED_BUSINESS_FUNCTION_DRIFT")
        self.custody.replay()
        return module, member, function

    def original_first_wall_phase_ports(self):
        lease = self.current_original_first_wall_lease()
        lease._active()
        for alias, names in (("kernel", ("reconcile_quantity", "calculate_indicator_impact")),
                ("producer", ("produce_baseline_qualified",)),
                ("transport", ("validate_transport_envelope",))):
            for name in names:
                self.require_original_business_export_v1(alias, name)
        ports = (self.namespace, self.original_business_modules["kernel"],
            self.original_business_modules["producer"], self.original_business_modules["transport"])
        state = _SCOPES[self]
        if state["ports"] is None:
            state["ports"] = ports
        _need(all(actual is original for actual, original in zip(ports, state["ports"])),
            "LOCAL_ORIGINAL_FIRST_WALL_PORTS_IDENTITY_DRIFT")
        return state["ports"]

    def retain_failure(self, error):
        _need(isinstance(error, BaseException), "LOCAL_RETAIN_ORIGINAL_ERROR")
        values = [self.first_cause, self.secondary_causes]
        _cause(values, (error,))
        self.first_cause = values[0]
        _failure_record(self.first_cause, self.secondary_causes)
        return None

    def current_original_first_wall_lease(self):
        self._same()
        _need(self.lease is not None, "LOCAL_ORIGINAL_LEASE_NOT_DELIVERED")
        _fixed_auth(self, self.lease, "validate_local_application_scope_v1",
            operation="LOCAL_LEASE_REPLAY")
        return self.lease

    def original_first_wall_phase_inputs(self):
        lease = self.current_original_first_wall_lease()
        return phase_inputs.local_get_first_wall_business_tuple_v1(
            original_scope=self, phase=lease.phase)

    def original_first_wall_scientific_evidence(self):
        lease = self.current_original_first_wall_lease()
        return phase_inputs.local_get_first_wall_scientific_evidence_v1(
            original_scope=self, phase=lease.phase)

    def original_first_wall_scientific_selection(self):
        lease = self.current_original_first_wall_lease()
        return phase_inputs.local_get_first_wall_scientific_selection_v1(
            original_scope=self, phase=lease.phase)

    def original_first_wall_quantity_bindings(self):
        """Borrow the authenticated association's immutable same-input ref/raw."""
        # Authenticate the actual original class before any supplied self attribute.
        _need(type(self) is LocalInstallationScope, "LOCAL_ACTUAL_INSTALLED_SCOPE_REQUIRED")
        LocalInstallationScope._same(self)
        lease = LocalInstallationScope.current_original_first_wall_lease(self)
        LocalOwnerLease._active(lease)
        state = _SCOPES[self]
        module = _module("local_original_phase_inputs")
        name = "local_get_first_wall_original_quantity_bindings_v1"
        function = _export(self.custody, state["members"]["local_original_phase_inputs"],
            module, name)
        _need(type(function) is types.FunctionType and function.__globals__ is vars(module),
            "LOCAL_FIXED_ORIGINAL_QUANTITY_BINDING_GETTER")
        first, secondary, returned = None, [], None
        try:
            returned = function(original_scope=self, phase=lease.phase)
            _need(type(returned) is tuple and len(returned) == 2 and
                type(returned[0]) is types.MappingProxyType and
                set(returned[0]) == {"member_id", "bytes", "sha256"} and
                type(returned[1]) is bytes and returned[1] is self.custody.member_raw(
                    returned[0]["member_id"]) and len(returned[1]) == returned[0]["bytes"] and
                _sha(returned[1]) == returned[0]["sha256"],
                "LOCAL_SAME_ORIGINAL_QUANTITY_BINDING_REF_RAW")
        except BaseException as original_error:
            first = original_error
        try:
            LocalInstallationScope._same(self)
            LocalOwnerLease._active(lease)
            _need(self.lease is lease and _export(self.custody,
                state["members"]["local_original_phase_inputs"], module, name) is function,
                "LOCAL_QUANTITY_BINDING_GETTER_SOURCE_RETURN_DRIFT")
            self.custody.replay()
        except BaseException as original_replay:
            if first is None:
                first = original_replay
            elif original_replay is not first:
                secondary.append(original_replay)
        if first is not None:
            _failure_record(first, secondary)
            raise first
        return returned

    def validate_original_first_wall_scientific_acceptance_v1(self, *, required_assessment_purpose=None):
        """Consume the same registered association through fixed owning science auth."""
        self._same()
        lease = self.current_original_first_wall_lease()
        lease._active()
        _need(lease.phase in ("PREPARE", "EXPLICIT_START"),
            "LOCAL_CURRENT_SCIENTIFIC_PHASE_REQUIRED")
        module = _module("local_original_phase_inputs")
        state = _SCOPES[self]
        _exports(self.custody, state["members"]["local_original_phase_inputs"], module)
        business = self.original_first_wall_phase_inputs()
        science = self.original_first_wall_scientific_evidence()
        selection = self.original_first_wall_scientific_selection()
        association = vars(module)["_ASSOCIATIONS"].get(self)
        _need(type(association) is vars(module).get("_LocalAssociation") and
            association.scope is self and association.lease is lease and
            association.owner is self.owner and association.namespace is self.namespace and
            association.db is self.db and association.mutex is self.mutex and
            association.custody is self.custody and association.phase == lease.phase and
            association.business is business and association.science is science and
            association.selection is selection and association.association_raw is
                self.custody.member_raw(association.association_member_id),
            "LOCAL_SAME_REGISTERED_SCIENTIFIC_ASSOCIATION")
        first, secondary = None, []
        try:
            if required_assessment_purpose is not None:
                _need(type(required_assessment_purpose) is str and
                    required_assessment_purpose == "slot_candidate_ranges_component_known_slot_sum",
                    "LOCAL_EXPLICIT_SCOPED_ASSESSMENT_PURPOSE")
                LocalInstallationScope.original_first_wall_scientific_method_producer_acceptance(
                    self, required_assessment_purpose=required_assessment_purpose)
            _fixed_auth(self, lease, "validate_local_scientific_eligibility_v1",
                original_input_association=association)
        except BaseException as original_error:
            first = original_error
        try:
            self._same()
            lease._active()
            _exports(self.custody, state["members"]["local_original_phase_inputs"], module)
            _need(self.lease is lease and vars(module)["_ASSOCIATIONS"].get(self) is association and
                self.original_first_wall_phase_inputs() is business and
                self.original_first_wall_scientific_evidence() is science and
                self.original_first_wall_scientific_selection() is selection and
                association.association_raw is self.custody.member_raw(
                    association.association_member_id),
                "LOCAL_SCIENTIFIC_ACCEPTANCE_ORIGINAL_RETURN_REPLAY")
            self.custody.replay()
        except BaseException as replay_error:
            if first is None:
                first = replay_error
            elif replay_error is not first:
                secondary.append(replay_error)
        if first is not None:
            _failure_record(first, secondary)
            self.retain_failure(first)
            for error in secondary:
                self.retain_failure(error)
            raise first
        return None if required_assessment_purpose is None else science

    def original_first_wall_scientific_method_producer_acceptance(self, *, required_assessment_purpose=None):
        """Protected original signed17/M/E transport; never derive context from inner."""
        _need(type(self) is LocalInstallationScope,
            "LOCAL_ACTUAL_INSTALLED_SCOPE_REQUIRED")
        LocalInstallationScope._same(self)
        lease = LocalInstallationScope.current_original_first_wall_lease(self)
        LocalOwnerLease._active(lease)
        _need(lease.phase in ("PREPARE", "EXPLICIT_START"),
            "LOCAL_CURRENT_SCIENTIFIC_PHASE_REQUIRED")
        module = _module("local_original_phase_inputs")
        state = _SCOPES[self]
        _exports(self.custody, state["members"]["local_original_phase_inputs"], module)
        business = LocalInstallationScope.original_first_wall_phase_inputs(self)
        science = LocalInstallationScope.original_first_wall_scientific_evidence(self)
        selection = LocalInstallationScope.original_first_wall_scientific_selection(self)
        association = vars(module)["_ASSOCIATIONS"].get(self)
        _need(type(association) is vars(module).get("_LocalAssociation") and
            association.scope is self and association.lease is lease and
            association.owner is self.owner and association.namespace is self.namespace and
            association.db is self.db and association.mutex is self.mutex and
            association.custody is self.custody and association.phase == lease.phase and
            association.business is business and association.science is science and
            association.selection is selection and association.association_raw is
                self.custody.member_raw(association.association_member_id),
            "LOCAL_SAME_REGISTERED_SCIENTIFIC_ASSOCIATION")
        first, secondary, returned = None, [], None
        try:
            if required_assessment_purpose is None:
                returned = _fixed_auth_return(self, lease,
                    "read_local_scientific_method_producer_acceptance_v1",
                    original_input_association=association)
            else:
                _need(type(required_assessment_purpose) is str and
                    required_assessment_purpose == "slot_candidate_ranges_component_known_slot_sum",
                    "LOCAL_EXPLICIT_SCOPED_ASSESSMENT_PURPOSE")
                auth_module = _module("local_application_authentication_r2")
                auth_function = _export(self.custody,
                    state["members"]["local_application_authentication_r2"],
                    auth_module, "read_local_scientific_method_producer_acceptance_v1")
                code = auth_function.__code__
                if "required_assessment_purpose" not in code.co_varnames[
                        code.co_argcount:code.co_argcount + code.co_kwonlyargcount]:
                    raise LocalInstallationQualificationUnavailable(
                        "LOCAL_SCOPED_PURPOSE_AUTH_READER_ABI_NOT_SELECTED",
                        original_scope=self, original_lease=lease)
                returned = _fixed_auth_return(self, lease,
                    "read_local_scientific_method_producer_acceptance_v1",
                    original_input_association=association,
                    required_assessment_purpose=required_assessment_purpose)
            _exports(self.custody, state["members"]["local_application_authentication_r2"],
                authentication)
            authentication._original_acceptance_return(self, lease, self.custody, returned)
            previous = state.get("scientific_method_producer_return")
            if previous is not None and previous[0] is association:
                original = previous[1]
                authentication._original_acceptance_return(self, lease, self.custody, original)
                _need(all(dict(old[0]) == dict(new[0]) and old[1] is new[1]
                    for old, new in zip(original, returned)),
                    "LOCAL_SCIENTIFIC_SAME_ACCEPTED_RETURN_PAIR")
                returned = original
        except BaseException as original_error:
            first = original_error
        try:
            LocalInstallationScope._same(self)
            LocalOwnerLease._active(lease)
            _exports(self.custody, state["members"]["local_original_phase_inputs"], module)
            _need(self.lease is lease and vars(module)["_ASSOCIATIONS"].get(self) is association and
                LocalInstallationScope.original_first_wall_phase_inputs(self) is business and
                LocalInstallationScope.original_first_wall_scientific_evidence(self) is science and
                LocalInstallationScope.original_first_wall_scientific_selection(self) is selection and
                association.association_raw is self.custody.member_raw(
                    association.association_member_id),
                "LOCAL_SCIENTIFIC_ACCEPTANCE_ORIGINAL_RETURN_REPLAY")
            self.custody.replay()
        except BaseException as replay_error:
            if first is None:
                first = replay_error
            elif replay_error is not first:
                secondary.append(replay_error)
        if first is not None:
            _failure_record(first, secondary)
            LocalInstallationScope.retain_failure(self, first)
            for error in secondary:
                LocalInstallationScope.retain_failure(self, error)
            raise first
        state["scientific_method_producer_return"] = (association, returned)
        return returned

    def _require_retained_lease_physically_finished(self, lease):
        _need(type(lease) is LocalOwnerLease and _LEASES.get(lease) is not None and
            any(lease is item for item in self.original_lease_history) and
            lease.installation_scope is self and lease.owner is self.owner and
            lease.db is self.db and lease.mutex is self.mutex and
            lease.settle_consumed and lease.settlement_returned and not lease.lock_owned and
            not lease.ownership_unknown and
            (not lease.lock_acquire_returned or lease.release_consumed and lease.release_returned),
            "LOCAL_PREVIOUS_LEASE_PHYSICAL_SETTLEMENT_NOT_OBSERVED")
        for operation in lease.operations:
            _need(not operation.enter_consumed or operation.commit_returned or
                operation.rollback_returned, "LOCAL_ORIGINAL_TRANSACTION_RETURN_UNKNOWN")
        _need(lease._business_cas_pending is None,
            "LOCAL_ORIGINAL_BUSINESS_CAS_OUTCOME_UNKNOWN")
        self.custody.replay()
        return None

    def install_local_phase_v1(self, *, phase, phase_profile_member_id,
            expected_previous_head_raw, original_clock_lineage_member_id):
        self._same()
        _need(not self.close_request_consumed and self.business_ingress_inflight == 0,
            "LOCAL_PHASE_INSTALL_NO_INFLIGHT_OR_CLOSE")
        count = len(self.original_lease_history)
        _need(count < len(PHASES) and phase == PHASES[count], "LOCAL_EXACT_PHASE_PREFIX")
        previous = self.lease
        if previous is None:
            _need(expected_previous_head_raw is None, "LOCAL_INITIAL_HEAD_PREIMAGE_NULL")
        else:
            self._require_retained_lease_physically_finished(previous)
            _need(previous.first_cause is None and
                expected_previous_head_raw is previous.head and
                all(op.commit_returned and op.committed_readback and not op.unknown
                    for op in previous.operations), "LOCAL_PHASE_CONTINUATION_EXACT_COMPLETE_PREDECESSOR")
        _fixed_auth(self, previous, "validate_local_application_scope_v1",
            operation="LOCAL_FIRST_ANCHOR" if phase == "FIRST_ANCHOR" else "LOCAL_PHASE_CONTINUATION")
        profile_raw = self.custody.member_raw(phase_profile_member_id)
        profile = _object(profile_raw)
        _need(set(profile) == {"schema_version", "phase", "binding",
            "expected_previous_head_ref", "original_clock_lineage_ref"} and
            profile["schema_version"] == PROFILE_SCHEMA and profile["phase"] == phase,
            "LOCAL_EXACT_PHASE_PROFILE_DATA")
        binding = profile["binding"]
        _need(type(binding) is dict and set(binding) == _BINDING_KEYS and
            all(binding[key] == value for key, value in self.expected_c12_scope.items()),
            "LOCAL_PROFILE_ORIGINAL_C12_SCOPE")
        if previous is not None:
            _need(profile["expected_previous_head_ref"] is not None and
                _original_member(self.custody, profile["expected_previous_head_ref"]) == previous.head,
                "LOCAL_PHASE_PROFILE_SAME_PREVIOUS_RAW")
        else:
            _need(profile["expected_previous_head_ref"] is None,
                "LOCAL_INITIAL_PROFILE_PREIMAGE_NULL")
        _need(type(original_clock_lineage_member_id) is str and original_clock_lineage_member_id and
            profile["original_clock_lineage_ref"] is not None and
            profile["original_clock_lineage_ref"]["member_id"] == original_clock_lineage_member_id,
            "LOCAL_ORIGINAL_CLOCK_LINEAGE_NOT_DELIVERED")
        clock_raw = _original_member(self.custody, profile["original_clock_lineage_ref"])
        # Custody of a Clock lineage is not its qualification; the fixed owning
        # verifier must cover this exact original ref before any dependent effect.
        lease = LocalOwnerLease(self, profile_raw, profile,
            expected_previous_head_raw, previous, clock_raw)
        self.original_lease_history.append(lease)
        self.lease = lease
        self.local_ingress_state = "PAUSED"
        return lease

    def recover_local_read_only_phase_v1(self, *, phase_profile_member_id,
            recovery_member_id, original_business_tuple, original_evidence_tuple):
        """One current READ lease; original owner recovery qualification precedes effects."""
        self._same()
        state = _SCOPES[self]
        _need(not self.close_request_consumed and self.business_ingress_inflight == 0 and
            self.lease is None and self.original_lease_history == [] and
            state["cold_proposal"] is None, "LOCAL_COLD_FRESH_CURRENT_SCOPE_REQUIRED")
        _fixed_auth(self, None, "validate_local_application_scope_v1",
            operation="LOCAL_PHASE_CONTINUATION")
        profile_raw = self.custody.member_raw(phase_profile_member_id)
        profile = _object(profile_raw)
        _need(set(profile) == {"schema_version", "phase", "binding",
            "expected_previous_head_ref", "original_clock_lineage_ref"} and
            profile["schema_version"] == PROFILE_SCHEMA and
            profile["phase"] == "READ_ONLY_RESULT" and
            type(profile["binding"]) is dict and
            set(profile["binding"]) == _BINDING_KEYS and
            all(profile["binding"][key] == value for key, value in self.expected_c12_scope.items()),
            "LOCAL_COLD_EXACT_READ_PROFILE_SCOPE")
        expected_head = _original_member(self.custody, profile["expected_previous_head_ref"])
        clock_raw = _original_member(self.custody, profile["original_clock_lineage_ref"])
        recovery_raw = self.custody.member_raw(recovery_member_id)
        inspector = _export(self.custody, state["members"]["local_original_phase_inputs"],
            _module("local_original_phase_inputs"), "inspect_local_cold_recovery_source_data")
        observed = inspector(business_tuple=original_business_tuple, recovery_raw=recovery_raw,
            original_evidence_tuple=original_evidence_tuple,
            expected_scope=dict(self.expected_c12_scope))
        document = _object(recovery_raw)
        _need(document["store_id"] == profile["binding"]["store_id"] and
            document["namespace_id"] == profile["binding"]["namespace_id"] and
            _original_member(self.custody, document["expected_head_ref"]) is expected_head and
            _original_member(self.custody, document["clock_lineage_ref"]) is clock_raw,
            "LOCAL_COLD_PROFILE_RECOVERY_ORIGINAL_HEAD_CLOCK")
        request, items, packet = observed.business_tuple
        _need(request is _original_member(self.custody, document["request_ref"]) and
            packet is _original_member(self.custody, document["packet_ref"]),
            "LOCAL_COLD_ORIGINAL_REQUEST_PACKET_REFERENCE")
        for (role, raw), key in zip(observed.original_evidence_tuple,
            ("prior_settlement_ref", "clock_lineage_ref", "recovery_acceptance_ref")):
            _need(raw is _original_member(self.custody, document[key]),
                "LOCAL_COLD_ORIGINAL_EVIDENCE_REFERENCE")
        state["cold_proposal"] = {"business_tuple": original_business_tuple,
            "evidence_tuple": original_evidence_tuple, "recovery_raw": recovery_raw,
            "recovery_member": recovery_member_id, "observed": observed,
            "expected_head": expected_head}
        lease = LocalOwnerLease(self, profile_raw, profile, expected_head, None, clock_raw)
        self.original_lease_history.append(lease)
        self.lease = lease
        self.local_ingress_state = "PAUSED"
        try:
            _fixed_auth(self, lease, "validate_local_cold_recovery_v1",
                original_recovery_association=observed)
            binder = _export(self.custody, state["members"]["local_original_phase_inputs"],
                _module("local_original_phase_inputs"), "local_bind_read_only_cold_recovery_v1")
            returned = binder(original_scope=self, original_held_lease=lease,
                original_custody=self.custody, recovery_member_id=recovery_member_id,
                original_business_tuple=original_business_tuple,
                original_evidence_tuple=original_evidence_tuple)
            _need(returned is None, "LOCAL_COLD_BINDER_NONE_OR_ORIGINAL_RAISE")
            self._same()
            self.local_ingress_state = "RUNNING"
            return lease
        except BaseException as original_error:
            self.retain_failure(original_error)
            raise

    def bind_local_phase_inputs_v1(self, *, association_member_id, original_business_tuple,
            original_scientific_tuple=None, original_selection_tuple=None):
        lease = self.current_original_first_wall_lease()
        previous = None if len(self.original_lease_history) == 1 else self.original_lease_history[-2]
        result = phase_inputs.local_bind_first_wall_input_association_v1(
            original_scope=self, original_held_lease=lease, original_previous_lease=previous,
            original_custody=self.custody, association_member_id=association_member_id,
            original_business_tuple=original_business_tuple,
            original_scientific_tuple=original_scientific_tuple,
            original_selection_tuple=original_selection_tuple)
        _need(result is None, "LOCAL_FIXED_ASSOCIATION_NONE_OR_ORIGINAL_RAISE")
        self.local_ingress_state = "RUNNING"
        return None

    def enter_original_boundary(self, request_raw, *, exact_release_inputs, phase):
        self._same()
        return phase_boundary.hold_local_first_wall_effect_boundary_v1(request_raw,
            original_scope=self, exact_release_inputs=exact_release_inputs, phase=phase)

    def pause_original_ingress(self):
        self._same()
        self.local_ingress_state = "PAUSED"
        return None

    def drain_original_ingress(self):
        self._same()
        self.local_ingress_state = "PAUSED"
        _need(self.business_ingress_inflight == 0, "LOCAL_ORIGINAL_INGRESS_STILL_INFLIGHT")
        for lease in self.original_lease_history:
            self._require_retained_lease_physically_finished(lease)
        self.local_ingress_state = "DRAINED"
        return None

    def _store_close_observation(self):
        state = _SCOPES[self]
        rows = vars(self.owner).get("_owned_resource_closes")
        _need(type(rows) is list and len(rows) == 2 and
            all(type(row) is dict and set(row) == {
                "resource", "enter_consumed", "returned", "unknown", "error"} for row in rows),
            "LOCAL_ORIGINAL_STORE_RESOURCE_LEDGER")
        if "store_rows" not in state:
            state["store_rows"] = rows
            state["store_resources"] = tuple(row["resource"] for row in rows)
        _need(rows is state["store_rows"] and
            all(row["resource"] is resource for row, resource in zip(rows, state["store_resources"])),
            "LOCAL_ORIGINAL_STORE_RESOURCE_IDENTITY")
        closed = (vars(self.owner).get("_close_consumed") is True and
            vars(self.owner).get("_close_returned") is True and
            vars(self.owner).get("_close_unknown") is False and
            all(resource is None or row["enter_consumed"] is True and
                row["returned"] is True and row["unknown"] is False
                for row, resource in zip(rows, state["store_resources"])) and
            vars(self.owner).get("_db") is None and vars(self.owner).get("_lock") is None)
        return closed

    def close_original_store_once(self, *, original_first_cause=None):
        state = _SCOPES.get(self)
        _need(type(self) is LocalInstallationScope and state is not None and
            state["scope"] is self and _module("local_entry") is state["entry_module"] and
            LocalInstallationScope.close_original_store_once is state["scope_close_method"] and
            LocalInstallationScope.close_original_store_once.__code__ is state["scope_close_code"],
            "LOCAL_REOBSERVE_SAME_NORMAL_CLOSE_SOURCE_OBJECT")
        if original_first_cause is not None:
            self.retain_failure(original_first_cause)
        if self.close_request_consumed:
            if self.first_cause is not None:
                raise self.first_cause
            _need(self.store_close_state == "CLOSED" and
                state["physical_custody_close_result"] is not None,
                "LOCAL_NORMAL_CLOSE_ORIGINAL_OUTCOME_UNKNOWN")
            return None
        _own(self)
        self.close_request_consumed = True
        self.store_close_state = "UNKNOWN"
        try:
            self._same()
            _fixed_auth(self, self.lease, "validate_local_application_cleanup_v1",
                original_first_cause=self.first_cause)
            self.drain_original_ingress()
            self._store_close_observation()
            _need(vars(self.owner).get("_close_consumed") is False,
                "LOCAL_ORIGINAL_STORE_CLOSE_ALREADY_CONSUMED")
            try:
                if state["continuity_borrow"] is not None:
                    closer = _continuity_method(self.custody, state["continuity_member"],
                        state["continuity_borrow"], "close_original_owner_once_v1")
                    returned = closer(state["continuity_borrow"],
                        original_first_cause=self.first_cause)
                else:
                    self.store_close_call_consumed = True
                    returned = state["close_function"](self.owner)
                _need(returned is None, "LOCAL_ORIGINAL_STORE_CLOSE_NONE_OR_ORIGINAL_RAISE")
                self.store_close_call_returned = True
            except BaseException as error:
                self.retain_failure(error)
                if state["continuity_borrow"] is not None:
                    observed_secondary = []
                    _preserve_original_continuity_failure(self.custody,
                        state["continuity_member"], error, observed_secondary)
                    for item in observed_secondary:
                        self.retain_failure(item)
            finally:
                if state["continuity_borrow"] is not None:
                    # The borrow can refuse before Store.close; do not label
                    # that as an actual close call merely because we entered it.
                    self.store_close_call_consumed = (
                        vars(self.owner).get("_close_consumed") is True)
            first = vars(self.owner).get("_close_first_error")
            secondary = vars(self.owner).get("_close_secondary_errors")
            if first is not None:
                self.retain_failure(first)
            _need(type(secondary) is list, "LOCAL_ORIGINAL_STORE_SECONDARY_LEDGER")
            for error in secondary:
                self.retain_failure(error)
            _need(self._store_close_observation(), "LOCAL_ORIGINAL_STORE_ALL_RESOURCES_RETURN_UNKNOWN")
            self.store_close_state = "CLOSED"
            self.local_ingress_state = "CLOSED"
        except BaseException as error:
            self.retain_failure(error)
        # No forced closure/kill/refund. Borrowed Source custody stays retained
        # until real owner Store settlement. Its exact close receipt ABI is joined
        # by the selected physical-holder Source; no caller-supplied cleanup hook.
        if self.store_close_state == "CLOSED" and not state["physical_custody_close_entered"]:
            state["physical_custody_close_entered"] = True
            try:
                observation = self.custody.close(original_first_cause=self.first_cause)
                _need(type(observation) is dict and
                    type(observation.get("secondary_causes")) is tuple,
                    "LOCAL_PHYSICAL_CLOSE_ORIGINAL_DATA_REQUIRED")
                state["physical_custody_close_result"] = _frozen(observation)
                cause = observation.get("first_cause")
                if cause is not None:
                    self.retain_failure(cause)
                for error in observation["secondary_causes"]:
                    self.retain_failure(error)
                _need(observation.get("all_owned_returned") is True and
                    observation.get("native_disposed") is True,
                    "LOCAL_PHYSICAL_CUSTODY_EOF_DISPOSE_UNKNOWN")
            except BaseException as error:
                self.retain_failure(error)
        if self.first_cause is not None:
            _failure_record(self.first_cause, self.secondary_causes)
            raise self.first_cause
        _need(self.store_close_state == "CLOSED" and
            state["physical_custody_close_result"] is not None,
            "LOCAL_ORIGINAL_NORMAL_CLOSE_COMPLETION_UNPROVED")
        return None

    def to_data(self):
        state = _SCOPES[self]
        return {"ingress": self.local_ingress_state, "inflight": self.business_ingress_inflight,
            "phase_prefix": tuple(item.phase for item in self.original_lease_history),
            "normal_close_requested": self.close_request_consumed,
            "original_store_close_called": self.store_close_call_consumed,
            "original_store_close_returned": self.store_close_call_returned,
            "store_close_state": self.store_close_state,
            "physical_custody_close_entered": state["physical_custody_close_entered"],
            "physical_custody_close_original_result": _plain(state["physical_custody_close_result"]),
            "first_original_cause": self.first_cause,
            "secondary_original_causes": tuple(self.secondary_causes), **_NO_GRANTS}

def create_local_installation_scope_v1(*, original_store, original_store_namespace,
        original_custody, local_product_source_members, local_authentication_inputs,
        original_store_member_id, original_namespace_member_id, expected_c12_scope,
        original_business_source_members, original_business_modules,
        original_trust_binding=None, pre_store_verification=None,
        original_continuity_borrow=None, original_continuity_member_id=None):
    """Borrow one original already-created owner; never creates/opens a Store."""
    if original_continuity_borrow is not None:
        caller = sys._getframe(1)
        _need(caller.f_code is create_local_installed_store_scope_v1.__code__ and
            caller.f_globals is globals(), "LOCAL_EXISTING_FIXED_INSTALLATION_FACTORY_ONLY")
    scope = LocalInstallationScope(original_store=original_store,
        original_store_namespace=original_store_namespace, original_custody=original_custody,
        local_product_source_members=local_product_source_members,
        local_authentication_inputs=local_authentication_inputs,
        original_store_member_id=original_store_member_id,
        original_namespace_member_id=original_namespace_member_id,
        expected_c12_scope=expected_c12_scope,
        original_business_source_members=original_business_source_members,
        original_business_modules=original_business_modules,
        original_trust_binding=original_trust_binding,
        pre_store_verification=pre_store_verification,
        original_continuity_borrow=original_continuity_borrow,
        original_continuity_member_id=original_continuity_member_id)
    try:
        if pre_store_verification is not None:
            binder = _opaque_method(original_custody, local_product_source_members,
                pre_store_verification, "LocalPreStoreVerification", "bind_original_scope_v1")
            _need(binder(pre_store_verification, original_scope=scope) is None,
                "LOCAL_POST_STORE_SCOPE_BIND_NONE_OR_ORIGINAL_RAISE")
            _SCOPES[scope]["pre_store_bound"] = True
        if original_continuity_borrow is None:
            _fixed_auth(scope, None, "validate_local_application_scope_v1",
                operation="LOCAL_INSTALLATION_BOOTSTRAP")
        # The existing branch is bound directly by the main factory below;
        # no constructor-derived pre_store completed/scope_bound flags are set.
    except BaseException as error:
        scope.retain_failure(error)
        raise
    return scope

def _p0_fixed_module(alias):
    _need(type(alias) is str and alias in _P0_MODULE_NAMES,
        "LOCAL_P0_FIXED_MODULE_ALIAS_REQUIRED")
    module = sys.modules.get(_P0_MODULE_NAMES[alias])
    _need(type(module) is types.ModuleType and
        vars(module).get("__name__") == _P0_MODULE_NAMES[alias] and
        sys.modules.get(_P0_MODULE_NAMES[alias]) is module,
        "LOCAL_P0_ORIGINAL_MODULE_NOT_DELIVERED:" + alias)
    return module

def _p0_ref(ref):
    _need(type(ref) in (dict, types.MappingProxyType) and
        all(type(key) is str for key in ref) and
        set(ref) == {"member_id", "bytes", "sha256"} and
        type(ref["member_id"]) is str and bool(ref["member_id"]) and
        type(ref["bytes"]) is int and ref["bytes"] > 0 and
        type(ref["sha256"]) is str and len(ref["sha256"]) == 64 and
        all(character in "0123456789abcdef" for character in ref["sha256"]),
        "LOCAL_P0_ORIGINAL_MEMBER_REF_REQUIRED")
    return (ref["member_id"], ref["bytes"], ref["sha256"])

def _p0_raw(custody, ref, raw):
    identity = _p0_ref(ref)
    _need(type(raw) is bytes and len(raw) == identity[1] and
        _sha(raw) == identity[2] and
        custody.member_raw(identity[0]) is raw,
        "LOCAL_P0_ORIGINAL_CUSTODY_RAW_IDENTITY")
    return identity

def _p0_sources(state):
    custody = state["custody"]
    entry = _module("local_entry")
    _need(entry is state["entry"] and
        _export(custody, state["entry_member"], entry,
            "IndependentLocalInstallationTrustAnchor") is
            IndependentLocalInstallationTrustAnchor and
        _export(custody, state["entry_member"], entry,
            "inspect_local_p0_delegation_source_data_v1") is
            inspect_local_p0_delegation_source_data_v1,
        "LOCAL_P0_ORIGINAL_ENTRY_CLASS_FUNCTION_DRIFT")
    verifier = _module("local_owning_acceptance_verifier")
    _need(verifier is state["verifier"] and
        _export(custody, state["verifier_member"], verifier,
            "bind_local_offline_trust_from_bootstrap_v1") is
            state["verifier_bind"],
        "LOCAL_P0_ORIGINAL_OWNING_VERIFIER_DRIFT")
    for alias in ("codec", "provisioner"):
        module = _p0_fixed_module(alias)
        _need(module is state["modules"][alias],
            "LOCAL_P0_ORIGINAL_SOURCE_MODULE_DRIFT")
        _exports(custody, state["source_members"][alias], module)
        raw = custody.member_raw(state["source_members"][alias])
        _need(type(raw) is bytes and
            (len(raw), _sha(raw)) == _P0_SOURCE_PINS[alias] and
            raw is state["source_raws"][alias],
            "LOCAL_P0_ORIGINAL_SOURCE_RAW_DRIFT")
    _need(vars(state["modules"]["provisioner"]).get("codec") is
        state["modules"]["codec"],
        "LOCAL_P0_FIXED_ORIGINAL_RELATIVE_CODEC")
    custody.replay()

def _p0_function(state, name):
    _need(type(name) is str and name in _P0_DELEGATE_NAMES,
        "LOCAL_P0_FIXED_DELEGATE_NAME")
    module = state["modules"]["provisioner"]
    function = _export(state["custody"], state["source_members"]["provisioner"],
        module, name)
    _need(type(function) is types.FunctionType and
        function.__globals__ is vars(module) and
        function is state["functions"][name] and
        function.__code__ is state["codes"][name],
        "LOCAL_P0_FIXED_ORIGINAL_DELEGATE_DRIFT")
    return function

def _p0_replay(state):
    _p0_sources(state)
    for (ref, raw), expected in zip(state["rows"], state["ref_values"]):
        _need(_p0_raw(state["custody"], ref, raw) == expected,
            "LOCAL_P0_ORIGINAL_MEMBER_REF_DRIFT")
    for (name, ref, raw), expected in zip(state["root_rows"], state["root_values"]):
        _need((name, _p0_raw(state["custody"], ref, raw)) == expected,
            "LOCAL_P0_ORIGINAL_ROOT_CONTRACT_REF_DRIFT")
    candidate = state["candidate"]
    if candidate is not None:
        replay = _p0_function(state, "replay_original_offline_trust_candidate_v1")
        observation = replay(candidate)
        _need(type(observation) is types.MappingProxyType,
            "LOCAL_P0_ORIGINAL_REPLAY_DATA_REQUIRED")
    if state.get("protected_custody") is not None:
        snapshot = state["public_snapshot"]
        _need(_p0_snapshot_token(snapshot) == state["public_token"] and
            set(vars(state["anchor"])) == set(_P0_SNAPSHOT_FIELDS) and
            all(vars(state["anchor"])[name] is snapshot[name] for name in _P0_SNAPSHOT_FIELDS),
            "LOCAL_P0_ORIGINAL_PUBLIC_SNAPSHOT_DRIFT")
    _p0_sources(state)

def _p0_mechanism(state, name, **kwargs):
    # Original mechanism error precedes any later Source/custody replay error.
    first, secondary, result = None, [], None
    try:
        _p0_replay(state)
        function = _p0_function(state, name)
        if name == "prepare_original_offline_trust_candidate_v1":
            result = function(**kwargs)
            module = state["modules"]["provisioner"]
            candidate_class = _export(state["custody"],
                state["source_members"]["provisioner"], module,
                "OriginalOfflineTrustCandidate")
            _need(type(candidate_class) is type and type(result) is candidate_class,
                "LOCAL_P0_ORIGINAL_CANDIDATE_FACTORY_RETURN")
            state["candidate"] = result
        else:
            result = function(state["candidate"], **kwargs)
            _need(type(result) is types.MappingProxyType,
                "LOCAL_P0_ORIGINAL_MECHANISM_DATA_RETURN")
            state["observations"][name] = result
    except BaseException as original_error:
        first = original_error
    finally:
        try:
            _p0_replay(state)
        except BaseException as original_replay_error:
            if first is None:
                first = original_replay_error
            elif original_replay_error is not first:
                secondary.append(original_replay_error)
    if first is not None:
        _failure_record(first, secondary)
        raise first
    return result

def _p0_state(anchor, custody):
    _need(type(anchor) is IndependentLocalInstallationTrustAnchor,
        "LOCAL_P0_ACTUAL_ANCHOR_CLASS_REQUIRED")
    row = _P0_ANCHORS.get(id(anchor))
    _need(type(row) is tuple and len(row) == 2 and row[0] is anchor and
        type(row[1]) is dict and row[1]["anchor"] is anchor,
        "LOCAL_P0_ORIGINAL_CONSTRUCTOR_ASSOCIATION_REQUIRED")
    state = row[1]
    _need(custody is state["custody"],
        "LOCAL_P0_ORIGINAL_CUSTODY_ASSOCIATION")
    _p0_replay(state)
    return state

def _p0_protected_caller(state, frame, *, allow_entry_factory):
    # Compare the real current frame/code/globals; no caller callback is invoked.
    entry = state["entry"]
    factory = _export(state["custody"], state["entry_member"], entry,
        "create_local_installed_store_scope_v1")
    entry_call = (allow_entry_factory and type(factory) is types.FunctionType and
        factory is create_local_installed_store_scope_v1 and
        frame.f_code is factory.__code__ and frame.f_globals is vars(entry))
    verifier = state["verifier"]
    _exports(state["custody"], state["verifier_member"], verifier)
    delegate = vars(verifier).get("_anchor_call")
    verifier_call = (type(delegate) is types.FunctionType and
        delegate.__globals__ is vars(verifier) and
        frame.f_code is delegate.__code__ and frame.f_globals is vars(verifier))
    _need(entry_call or verifier_call,
        "LOCAL_P0_ORIGINAL_PROTECTED_CALLER_FRAME_REQUIRED")

def _p0_original_argument(state, ref, raw):
    identity = _p0_raw(state["custody"], ref, raw)
    selected = tuple((original_ref, original_raw) for original_ref, original_raw
        in state["rows"] if original_ref["member_id"] == identity[0])
    _need(len(selected) == 1 and selected[0][1] is raw and
        _p0_ref(selected[0][0]) == identity,
        "LOCAL_P0_PROTECTED_ARGUMENT_ORIGINAL_ASSOCIATION")
    # The codec accepts exact dict refs. This is a detached carrier of the same
    # validated original identity; the original raw bytes are never serialized.
    return {key: ref[key] for key in ("member_id", "bytes", "sha256")}

def _p0_original_raw_argument(state, raw):
    _need(type(raw) is bytes, "LOCAL_P0_ORIGINAL_STATEMENT_BYTES_REQUIRED")
    selected = tuple(ref for ref, original in state["rows"] if original is raw)
    _need(len(selected) == 1,
        "LOCAL_P0_ORIGINAL_STATEMENT_CUSTODY_ASSOCIATION")
    _p0_raw(state["custody"], selected[0], raw)
    return selected[0]

def _p0_unavailable(state, code):
    error = LocalInstallationQualificationUnavailable(code)
    state["last_unavailable"] = error
    _failure_record(error, ())
    raise error

def _p0_snapshot_token(value, active=None):
    # Semantic snapshot without opaque object hash/eq/getters.
    if active is None:
        active = set()
    if type(value) in (dict, types.MappingProxyType):
        _need(all(type(key) is str for key in value), "LOCAL_P0_SNAPSHOT_STR_KEYS")
        _need(id(value) not in active, "LOCAL_P0_SNAPSHOT_CYCLE")
        active.add(id(value))
        result = ("mapping", id(value), tuple((key,
            _p0_snapshot_token(value[key], active)) for key in sorted(value)))
        active.remove(id(value))
        return result
    if type(value) is tuple:
        _need(id(value) not in active, "LOCAL_P0_SNAPSHOT_CYCLE")
        active.add(id(value))
        result = ("tuple", id(value), tuple(_p0_snapshot_token(item, active) for item in value))
        active.remove(id(value))
        return result
    if type(value) in (str, int, bool, bytes) or value is None:
        return (type(value).__name__, value)
    return ("opaque", id(type(value)), id(value))

def _p0_protected_invoke(state, name, **kwargs):
    _need(state.get("protected_custody") is not None,
        "LOCAL_P0_ORIGINAL_PROTECTED_CUSTODY_REQUIRED")
    first, secondary = None, []
    try:
        _p0_replay(state)
        fn = _p0_function(state, name)
        result = fn(state["protected_custody"], original_custody=state["custody"], **kwargs)
        _need(result is None, "LOCAL_P0_PROTECTED_NONE_OR_ORIGINAL_RAISE")
    except BaseException as original_error:
        first = original_error
        try:
            observation = _p0_function(state, "protected_custody_failure")(original_error)
            if observation is not None:
                _need(type(observation) is dict and observation.get("first") is original_error and
                    type(observation.get("secondary")) is tuple,
                    "LOCAL_P0_ORIGINAL_PROTECTED_FAILURE_SHAPE")
                secondary.extend(observation["secondary"])
        except BaseException as diagnostic_error:
            secondary.append(diagnostic_error)
    finally:
        try:
            _p0_replay(state)
        except BaseException as original_replay_error:
            if first is None:
                first = original_replay_error
            elif original_replay_error is not first:
                secondary.append(original_replay_error)
    if first is not None:
        _failure_record(first, secondary)
        raise first
    return None

def _provision_original_p0_anchor_from_custody_v1(**kwargs):
    # Fixed genuine provisioner frame, never a supplied callback.
    custody = kwargs.get("original_custody")
    members = kwargs.get("original_p0_source_members")
    _need(type(members) is types.MappingProxyType, "LOCAL_P0_FIXED_PROVISIONER_SOURCE_MAP")
    module = _p0_fixed_module("provisioner")
    function = _export(custody, members["provisioner"], module,
        "provision_original_local_anchor_v1")
    frame = sys._getframe(1)
    _need(type(function) is types.FunctionType and function.__globals__ is vars(module) and
        frame.f_code is function.__code__ and frame.f_globals is vars(module),
        "LOCAL_P0_GENUINE_PROVISIONER_FACTORY_FRAME_REQUIRED")
    result = IndependentLocalInstallationTrustAnchor(**kwargs)
    _p0_replay(_P0_ANCHORS[id(result)][1])
    return result

class IndependentLocalInstallationTrustAnchor:
    """Restricted factory borrows authenticated original custody/public16.

    Pure candidate construction remains unqualified. Missing independent
    receiving Source or originals remains precise typed unavailable.
    """
    def __init__(self, *, original_custody=None, original_entry_member_id=None,
            original_verifier_member_id=None, original_p0_source_members=None,
            original_members=None, original_root_contract_members=None,
            protocol_member_id=None, issuer_member_id=None, policy_member_id=None,
            validity_member_id=None, declared_epoch=None,
            original_protected_custody=None, original_anchor_inputs=None):
        if original_custody is None:
            raise LocalInstallationQualificationUnavailable(
                "LOCAL_INDEPENDENT_PROTECTED_TRUST_PROVISIONER_NOT_DELIVERED")
        _need(type(self) is IndependentLocalInstallationTrustAnchor and
            id(self) not in _P0_ANCHORS,
            "LOCAL_P0_ORIGINAL_ANCHOR_CONSTRUCTION_ONCE")
        _need(type(original_entry_member_id) is str and
            type(original_verifier_member_id) is str and
            type(original_p0_source_members) is types.MappingProxyType and
            all(type(key) is str for key in original_p0_source_members) and
            set(original_p0_source_members) == {"codec", "provisioner"} and
            all(type(value) is str and value for value in
                original_p0_source_members.values()),
            "LOCAL_P0_EXPLICIT_ORIGINAL_SOURCE_ASSOCIATION")
        if original_protected_custody is not None:
            frame = sys._getframe(1)
            _need(frame.f_code is _provision_original_p0_anchor_from_custody_v1.__code__ and
                frame.f_globals is globals(), "LOCAL_P0_RESTRICTED_ANCHOR_FACTORY_REQUIRED")
        entry = _module("local_entry")
        _need(_export(original_custody, original_entry_member_id, entry,
            "IndependentLocalInstallationTrustAnchor") is
            IndependentLocalInstallationTrustAnchor,
            "LOCAL_P0_ORIGINAL_CONSTRUCTOR_SOURCE")
        verifier = _module("local_owning_acceptance_verifier")
        verifier_bind = _export(original_custody, original_verifier_member_id,
            verifier, "bind_local_offline_trust_from_bootstrap_v1")
        _need(type(verifier_bind) is types.FunctionType and
            verifier_bind.__globals__ is vars(verifier),
            "LOCAL_P0_ORIGINAL_VERIFIER_BIND_FUNCTION")
        _need(type(original_members) is tuple and bool(original_members) and
            type(original_root_contract_members) is tuple and
            len(original_root_contract_members) == 3 and
            type(declared_epoch) is int and declared_epoch >= 0,
            "LOCAL_P0_ORIGINAL_ROWS_DECLARED_EPOCH_REQUIRED")
        values, roots = [], []
        for row in original_members:
            _need(type(row) is tuple and len(row) == 2 and type(row[0]) is dict,
                "LOCAL_P0_ORIGINAL_MEMBER_ROW")
            values.append(_p0_raw(original_custody, row[0], row[1]))
        _need(len({value[0] for value in values}) == len(values),
            "LOCAL_P0_ORIGINAL_MEMBER_IDS_UNIQUE")
        for row in original_root_contract_members:
            _need(type(row) is tuple and len(row) == 3 and
                type(row[0]) is str and row[0] in ("schema", "abi", "contract") and
                type(row[1]) is dict, "LOCAL_P0_ORIGINAL_ROOT_CONTRACT_ROW")
            roots.append((row[0], _p0_raw(original_custody, row[1], row[2])))
        _need({row[0] for row in roots} == {"schema", "abi", "contract"},
            "LOCAL_P0_THREE_ORIGINAL_ROOT_CONTRACTS")
        modules, source_raws, functions, codes = {}, {}, {}, {}
        for alias in ("codec", "provisioner"):
            module = _p0_fixed_module(alias)
            member_id = original_p0_source_members[alias]
            _exports(original_custody, member_id, module)
            raw = original_custody.member_raw(member_id)
            _need(type(raw) is bytes and
                (len(raw), _sha(raw)) == _P0_SOURCE_PINS[alias],
                "LOCAL_P0_EXACT_PROPOSED_SOURCE_PIN")
            modules[alias], source_raws[alias] = module, raw
        _need(vars(modules["provisioner"]).get("codec") is modules["codec"],
            "LOCAL_P0_FIXED_ORIGINAL_RELATIVE_CODEC")
        for name in _P0_DELEGATE_NAMES:
            function = _export(original_custody,
                original_p0_source_members["provisioner"], modules["provisioner"], name)
            _need(type(function) is types.FunctionType and
                function.__globals__ is vars(modules["provisioner"]),
                "LOCAL_P0_ORIGINAL_DELEGATE_FUNCTION")
            functions[name], codes[name] = function, function.__code__
        state = {"anchor": self, "custody": original_custody, "entry": entry,
            "entry_member": original_entry_member_id, "verifier": verifier,
            "verifier_member": original_verifier_member_id,
            "verifier_bind": verifier_bind,
            "source_members": types.MappingProxyType(dict(original_p0_source_members)),
            "source_raws": types.MappingProxyType(source_raws),
            "modules": types.MappingProxyType(modules),
            "functions": types.MappingProxyType(functions),
            "codes": types.MappingProxyType(codes), "rows": original_members,
            "ref_values": tuple(values), "root_rows": original_root_contract_members,
            "root_values": tuple(roots), "candidate": None,
            "ids": (protocol_member_id, issuer_member_id, policy_member_id,
                validity_member_id), "declared_epoch": declared_epoch,
            "observations": {}, "last_unavailable": None,
            "protected_custody": None, "public_snapshot": None, "public_token": None}
        _p0_mechanism(state, "prepare_original_offline_trust_candidate_v1",
            original_members=original_members, protocol_member_id=protocol_member_id,
            issuer_member_id=issuer_member_id, policy_member_id=policy_member_id,
            validity_member_id=validity_member_id,
            original_root_contract_members=original_root_contract_members)
        _p0_replay(state)
        if original_protected_custody is not None:
            fn = _p0_function(state, "assert_original_anchor_custody_v1")
            result = fn(original_protected_custody, original_custody=original_custody,
                original_anchor_inputs=original_anchor_inputs)
            _need(result is None and type(original_anchor_inputs) is types.MappingProxyType and
                all(type(key) is str for key in original_anchor_inputs) and
                set(original_anchor_inputs) == set(_P0_SNAPSHOT_FIELDS),
                "LOCAL_P0_AUTHENTICATED_ORIGINAL_SIXTEEN_SNAPSHOT")
            for name in _P0_SNAPSHOT_FIELDS:
                object.__setattr__(self, name, original_anchor_inputs[name])
            state["protected_custody"] = original_protected_custody
            state["public_snapshot"] = original_anchor_inputs
            state["public_token"] = _p0_snapshot_token(original_anchor_inputs)
        _P0_ANCHORS[id(self)] = (self, state)
        _p0_replay(state)

    def __setattr__(self, name, value):
        item = _P0_ANCHORS.get(id(self))
        _need(item is None or item[0] is not self or
            item[1].get("protected_custody") is None,
            "LOCAL_P0_IMMUTABLE_ORIGINAL_PUBLIC_SNAPSHOT")
        object.__setattr__(self, name, value)

    def assert_independently_accepted_originals_v1(self, *, original_custody):
        state = _p0_state(self, original_custody)
        _p0_protected_caller(state, sys._getframe(1), allow_entry_factory=True)
        if state["protected_custody"] is not None:
            return _p0_protected_invoke(state, "assert_original_anchor_custody_v1",
                original_anchor_inputs=state["public_snapshot"])
        _p0_mechanism(state, "candidate_interface_status_v1")
        _p0_unavailable(state,
            "LOCAL_INDEPENDENT_PROTECTED_TRUST_PROVISIONER_NOT_DELIVERED")

    def authenticate_original_offline_statement_v1(self, *, original_custody,
            role, statement_ref, statement_raw, envelope_ref, envelope_raw,
            proof_ref, proof_raw, protocol_ref, issuer_binding_ref):
        state = _p0_state(self, original_custody)
        _p0_protected_caller(state, sys._getframe(1), allow_entry_factory=False)
        protocol = tuple(row for row in state["rows"]
            if row[0]["member_id"] == state["ids"][0])
        issuer = tuple(row for row in state["rows"]
            if row[0]["member_id"] == state["ids"][1])
        _need(len(protocol) == len(issuer) == 1 and
            _p0_ref(protocol_ref) == _p0_ref(protocol[0][0]) and
            _p0_ref(issuer_binding_ref) == _p0_ref(issuer[0][0]),
            "LOCAL_P0_PROTECTED_PROTOCOL_ISSUER_ORIGINAL_JOIN")
        statement = _p0_original_argument(state, statement_ref, statement_raw)
        envelope = _p0_original_argument(state, envelope_ref, envelope_raw)
        proof = _p0_original_argument(state, proof_ref, proof_raw)
        if state["protected_custody"] is not None:
            return _p0_protected_invoke(state, "assert_original_protected_statement_v1",
                role=role, statement_ref=statement_ref, statement_raw=statement_raw,
                envelope_ref=envelope_ref, envelope_raw=envelope_raw,
                proof_ref=proof_ref, proof_raw=proof_raw)
        _p0_mechanism(state, "authenticate_original_statement_candidate_v1",
            role=role, statement_ref=statement, statement_raw=statement_raw,
            envelope_ref=envelope, envelope_raw=envelope_raw,
            proof_ref=proof, proof_raw=proof_raw,
            declared_epoch=state["declared_epoch"])
        _p0_unavailable(state,
            "LOCAL_PROTECTED_OFFLINE_PROTOCOL_ISSUER_CREDENTIALS_NOT_DELIVERED")

    def assert_original_role_validity_v1(self, *, original_custody, role, statement_raw):
        state = _p0_state(self, original_custody)
        _p0_protected_caller(state, sys._getframe(1), allow_entry_factory=False)
        _p0_original_raw_argument(state, statement_raw)
        document = _object(statement_raw)
        _need(type(role) is str and document.get("role") == role,
            "LOCAL_P0_ORIGINAL_STATEMENT_ROLE_JOIN")
        if state["protected_custody"] is not None:
            return _p0_protected_invoke(state, "assert_original_protected_validity_v1",
                role=role, statement_raw=statement_raw)
        _p0_mechanism(state, "inspect_original_role_policy_v1",
            role=role, declared_epoch=state["declared_epoch"])
        _p0_unavailable(state,
            "LOCAL_INDEPENDENT_ORIGINAL_ROLE_VALIDITY_EVIDENCE_NOT_DELIVERED")

    def assert_original_operation_v1(self, *, original_custody, operation,
            installation_statement_raw, actor_statement_raw):
        state = _p0_state(self, original_custody)
        _p0_protected_caller(state, sys._getframe(1), allow_entry_factory=False)
        _p0_original_raw_argument(state, installation_statement_raw)
        _p0_original_raw_argument(state, actor_statement_raw)
        if state["protected_custody"] is not None:
            return _p0_protected_invoke(state, "assert_original_protected_operation_v1",
                operation=operation, installation_statement_raw=installation_statement_raw,
                actor_statement_raw=actor_statement_raw)
        _p0_mechanism(state, "inspect_original_operation_policy_v1",
            operation=operation, installation_statement_raw=installation_statement_raw,
            actor_statement_raw=actor_statement_raw)
        _p0_unavailable(state,
            "LOCAL_INDEPENDENT_ORIGINAL_OPERATION_ACCEPTANCE_NOT_DELIVERED")

def inspect_local_p0_delegation_source_data_v1(anchor, *, original_custody):
    """Detached original mechanism observations; not a protected success ABI."""
    state = _p0_state(anchor, original_custody)
    return {"schema_version": "mas-local-p0-entry-delegation-observation/0.1-source-proposed",
        "status": "SOURCE_PROPOSED_PENDING_ORIGINAL_DATA_ASSOCIATION",
        "original_entry_member_id": state["entry_member"],
        "original_verifier_member_id": state["verifier_member"],
        "original_p0_source_members": dict(state["source_members"]),
        "original_member_refs": tuple(dict(ref) for ref, raw in state["rows"]),
        "original_root_contract_refs": tuple((name, dict(ref))
            for name, ref, raw in state["root_rows"]),
        "declared_epoch": state["declared_epoch"],
        "epoch_origin": "ORIGINAL_PROTECTED_CUSTODIAN_EPOCH" if
            state["protected_custody"] is not None else "CALLER_DECLARED_DATA_NOT_QUALIFIED_CLOCK",
        "original_mechanism_observations": {
            name: _plain(observation) for name, observation in
            state["observations"].items()},
        "accepted_snapshot_fields_required_by_original_verifier": _P0_SNAPSHOT_FIELDS,
        "accepted_snapshot_fields_created": state["protected_custody"] is not None,
        "independently_accepted_bootstrap_state":
            "ORIGINAL_PROTECTED_CUSTODY_BOUND" if state["protected_custody"] is not None
            else "SOURCE_INTERFACE_NOT_DELIVERED",
        "last_original_unavailable": state["last_unavailable"],
        "protected_none_success_created": False,  # Observer does not execute a protected method.
        **_NO_GRANTS}


def _opaque_method(custody, members, opaque, class_name, method_name):
    module = _module("local_owning_acceptance_verifier")
    cls = _export(custody, members["local_owning_acceptance_verifier"], module, class_name)
    _need(type(cls) is type and type(opaque) is cls,
        "LOCAL_GENUINE_FIXED_PRE_STORE_OPAQUE_CLASS")
    method = vars(cls).get(method_name)
    _need(type(method) is types.FunctionType and method.__globals__ is vars(module),
        "LOCAL_FIXED_PRE_STORE_SOURCE_METHOD")
    return method

def _bootstrap_context(original_store):
    context = _BOOTSTRAPS.get(threading.get_ident())
    _need(type(context) is dict and context["thread"] == threading.get_ident() and
        (context["partial"] is None or context["partial"] is original_store) and
        type(original_store) is context["store_class"],
        "LOCAL_ACTUAL_SINGLE_STORE_BOOTSTRAP_CONTEXT_REQUIRED")
    caller = sys._getframe(2)
    _need(type(caller) is types.FrameType and
        caller.f_code is context["constructor"].__code__ and
        caller.f_globals is vars(context["store_module"]) and
        caller.f_locals.get("self") is original_store and
        type(caller.f_back) is types.FrameType and
        caller.f_back.f_code is create_local_installed_store_scope_v1.__code__ and
        caller.f_back.f_globals is globals(),
        "LOCAL_ORIGINAL_CONSTRUCTOR_FACTORY_FRAME_REQUIRED")
    _need(_export(context["custody"], context["members"]["local_entry"],
        _module("local_entry"), "create_local_installed_store_scope_v1")
        is create_local_installed_store_scope_v1,
        "LOCAL_GENUINE_BOOTSTRAP_FACTORY_SOURCE_DRIFT")
    _need(_export(context["custody"], context["business_members"]["application"],
        context["store_module"], "Store") is context["store_class"] and
        vars(context["store_class"]).get("__init__") is context["constructor"],
        "LOCAL_ORIGINAL_STORE_CONSTRUCTOR_SOURCE_DRIFT")
    context["custody"].replay()
    return context, caller

def assert_original_closed_existing_store_checkpoint_v1(original_store, *,
        stage, original_observation=None):
    """Protected same original constructor hop, not an arbitrary checkpoint callback."""
    context = _BOOTSTRAPS.get(threading.get_ident())
    _missing = LocalInstallationQualificationUnavailable
    if type(context) is not dict:
        raise _missing("LOCAL_EXISTING_ORIGINAL_BOOTSTRAP_CONTEXT_NOT_DELIVERED")
    _need(type(original_store) is context["store_class"] and
          context["partial"] is original_store and context["retain_consumed"],
          "LOCAL_EXISTING_ORIGINAL_RETAINED_PARTIAL_OWNER")
    store_module = context["store_module"]
    _need(_export(context["custody"], context["business_members"]["application"],
                  store_module, "Store") is context["store_class"],
          "LOCAL_EXISTING_ORIGINAL_STORE_CLASS_SOURCE")
    gate = vars(context["store_class"]).get("_closed_existing_owner_source_gate")
    opening = vars(context["store_class"]).get("_open_closed_existing_no_ddl")
    caller = sys._getframe(1)
    _need(type(gate) is types.FunctionType and type(opening) is types.FunctionType
          and gate.__globals__ is vars(store_module) and opening.__globals__ is vars(store_module)
          and caller.f_code is gate.__code__ and caller.f_globals is vars(store_module)
          and caller.f_locals.get("self") is original_store
          and caller.f_back is not None and caller.f_back.f_code is opening.__code__
          and caller.f_back.f_globals is vars(store_module)
          and caller.f_back.f_back is not None
          and caller.f_back.f_back.f_code is context["constructor"].__code__
          and caller.f_back.f_back.f_globals is vars(store_module),
          "LOCAL_EXISTING_FIXED_GATE_OPEN_CONSTRUCTOR_CHAIN")
    method = _opaque_method(context["custody"], context["members"], context["verification"],
        "LocalPreStoreVerification", "assert_original_closed_existing_checkpoint_v1")
    _need(method(context["verification"], original_store=original_store,
        stage=stage, original_observation=original_observation) is None,
        "LOCAL_EXISTING_ORIGINAL_CHECKPOINT_NONE_OR_RAISE")
    return None

def original_closed_existing_store_inventory_function_v1(original_store):
    context = _BOOTSTRAPS.get(threading.get_ident())
    if type(context) is not dict:
        raise LocalInstallationQualificationUnavailable(
            "LOCAL_EXISTING_INVENTORY_BOOTSTRAP_CONTEXT_NOT_DELIVERED")
    application = context["store_module"]
    cls = _export(context["custody"], context["business_members"]["application"], application, "Store")
    frame = sys._getframe(1)
    read = vars(cls).get("_closed_existing_read_layout_and_checkpoint")
    opening = vars(cls).get("_open_closed_existing_no_ddl")
    _need(cls is context["store_class"] and type(original_store) is cls and
          original_store is context["partial"] and context["retain_consumed"] and
          type(read) is types.FunctionType and read.__globals__ is vars(application) and
          type(opening) is types.FunctionType and opening.__globals__ is vars(application) and
          frame.f_code is read.__code__ and frame.f_globals is vars(application) and
          frame.f_locals.get("self") is original_store and frame.f_back is not None and
          frame.f_back.f_code is opening.__code__ and frame.f_back.f_globals is vars(application) and
          frame.f_back.f_back is not None and
          frame.f_back.f_back.f_code is context["constructor"].__code__ and
          frame.f_back.f_back.f_globals is vars(application),
          "LOCAL_EXISTING_INVENTORY_ORIGINAL_READ_OPEN_CONSTRUCTOR_CHAIN")
    method = _opaque_method(context["custody"], context["members"], context["verification"],
        "LocalPreStoreVerification", "original_closed_existing_inventory_function_v1")
    return method(context["verification"], original_store=original_store)

def assert_original_existing_store_live_binding_v1(**arguments):
    """Use the retained original PRE_STORE association; never retro-certify a legacy owner."""
    resources = arguments.get("original_owner_resources")
    _need(type(resources) is tuple and len(resources) == 8, "LOCAL_EXISTING_RESOURCE_TUPLE8")
    owner = resources[0]
    application = _module("application")
    cls = vars(application).get("Store")
    _need(type(cls) is type and type(owner) is cls, "LOCAL_EXISTING_ORIGINAL_OWNER_CLASS")
    verification = vars(owner).get("_closed_existing_checkpoint_verification")
    if verification is None:
        raise LocalInstallationQualificationUnavailable(
            "LOCAL_EXISTING_ORIGINAL_PRESTORE_ACQUISITION_NOT_DELIVERED")
    custody = arguments.get("original_custody")
    # Members are the same sealed original Scope core map, not caller flags.
    candidates = tuple(state for retained_scope, state in _SCOPES.items()
        if state.get("pre_store_verification") is verification and
           vars(retained_scope).get("owner") is owner)
    if len(candidates) != 1:
        raise LocalInstallationQualificationUnavailable(
            "LOCAL_EXISTING_ORIGINAL_SCOPE_ACQUISITION_ASSOCIATION_NOT_DELIVERED")
    state = candidates[0]
    _need(state["custody"] is custody and _export(custody, state["store_member"], application,
        "Store") is cls, "LOCAL_EXISTING_SAME_ORIGINAL_SCOPE_CUSTODY")
    original_caller = _export(custody, state["store_member"], application,
                             "assert_original_live_store_continuity_binding_v1")
    frame = sys._getframe(1)
    _need(type(original_caller) is types.FunctionType and
          frame.f_code is original_caller.__code__ and frame.f_globals is vars(application),
          "LOCAL_EXISTING_LIVE_BINDING_ORIGINAL_APPLICATION_CALLER")
    method = _opaque_method(custody, state["members"], verification,
        "LocalPreStoreVerification", "assert_original_existing_store_live_binding_v1")
    _need(method(verification, **arguments) is None, "LOCAL_EXISTING_LIVE_BINDING_NONE_OR_RAISE")
    return None
def retain_local_partial_store_before_resources_v1(original_store):
    context, caller = _bootstrap_context(original_store)
    _need(context["partial"] is None and not context["retain_consumed"],
        "LOCAL_PARTIAL_STORE_RETAIN_ONCE")
    # Preserve the actual returned constructor object even if retention raises.
    context["partial"], context["retain_consumed"] = original_store, True
    method = _opaque_method(context["custody"], context["members"],
        context["verification"], "LocalPreStoreVerification",
        "retain_original_partial_store_v1")
    returned = method(context["verification"], original_store=original_store,
        original_caller_module=context["store_module"],
        original_caller_function=context["constructor"], original_caller_frame=caller)
    _need(returned is None, "LOCAL_ORIGINAL_PARTIAL_STORE_RETAIN_NONE_OR_RAISE")
    context["custody"].replay()
    return None

def retain_local_completed_store_namespace_v1(original_store):
    context, caller = _bootstrap_context(original_store)
    _need(context["partial"] is original_store and context["retain_consumed"] and
        not context["namespace_consumed"], "LOCAL_SAME_COMPLETED_STORE_NAMESPACE_ONCE")
    namespace = vars(original_store).get("_reviewed_material_namespace")
    namespace_class = _export(context["custody"],
        context["business_members"]["reviewed_material_store"],
        context["business_modules"]["reviewed_material_store"], "ReviewedMaterialStore")
    _need(type(namespace) is namespace_class and vars(namespace).get("owner") is original_store,
        "LOCAL_ACTUAL_ORIGINAL_NAMESPACE_REQUIRED")
    context["namespace_consumed"] = True
    method = _opaque_method(context["custody"], context["members"],
        context["verification"], "LocalPreStoreVerification",
        "complete_original_store_namespace_v1")
    returned = method(context["verification"],
        original_store=original_store, original_namespace=namespace)
    _need(returned is None, "LOCAL_NAMESPACE_VERIFICATION_NONE_OR_RAISE")
    context["namespace"], context["namespace_returned"] = namespace, True
    context["custody"].replay()
    return None

def _preserve_verifier_failure(custody, members, error, secondary):
    try:
        module = _module("local_owning_acceptance_verifier")
        getter = _export(custody, members["local_owning_acceptance_verifier"],
            module, "qualification_failure_custody")
        observation = getter(error)
        _need(observation is None or type(observation) is dict and
            observation.get("first") is error and
            type(observation.get("secondary")) is tuple,
            "LOCAL_BOOTSTRAP_ORIGINAL_VERIFIER_FAILURE_CUSTODY")
        if observation is not None:
            secondary.extend(observation["secondary"])
    except BaseException as diagnostic:
        secondary.append(diagnostic)
    return None

def _initialize_original_custody_layout_v1(scope):
    scope._same()
    _fixed_auth(scope, None, "validate_local_application_scope_v1",
        operation="LOCAL_CUSTODY_LAYOUT_INITIALIZATION")
    # Only this accepted operation may create the two original exact tables.
    # Partial/wrong layouts cannot be replaced, rebased or silently migrated.
    with scope.owner._transaction():
        rows = scope.db.execute(
            "SELECT name,sql FROM sqlite_master WHERE type='table' AND name IN (?,?)",
            (HEAD_TABLE, JOURNAL_TABLE)).fetchall()
        _need(type(rows) is list, "LOCAL_ORIGINAL_LAYOUT_QUERY_ROWS")
        if rows == []:
            scope.db.execute(HEAD_DDL)
            scope.db.execute(JOURNAL_DDL)
        else:
            _need(len(rows) == 2 and all(type(row) is tuple and len(row) == 2 for row in rows)
                and len({row[0] for row in rows}) == 2 and dict(rows) == dict(LAYOUT),
                "LOCAL_ORIGINAL_LAYOUT_CONFLICT_NO_REBASE")
    observed = scope.db.execute(
        "SELECT name,sql FROM sqlite_master WHERE type='table' AND name IN (?,?)",
        (HEAD_TABLE, JOURNAL_TABLE)).fetchall()
    _need(type(observed) is list and len(observed) == 2 and
        len({row[0] for row in observed}) == 2 and dict(observed) == dict(LAYOUT),
        "LOCAL_ORIGINAL_LAYOUT_ACTUAL_READBACK")
    scope.custody.replay()
    return None

def _continuity_exports(custody, member_id):
    _need(type(member_id) is str and bool(member_id),
        "LOCAL_EXISTING_CONTINUITY_SOURCE_MEMBER_REQUIRED")
    module = sys.modules.get("mas_installed_product.local_original_store_continuity")
    _need(type(module) is types.ModuleType and
        type(vars(module).get("__name__")) is str and
        vars(module).get("__name__") == "mas_installed_product.local_original_store_continuity" and
        sys.modules.get("mas_installed_product.local_original_store_continuity") is module,
        "LOCAL_EXISTING_GENUINE_CONTINUITY_MODULE_NOT_DELIVERED")
    return module, dict(_exports(custody, member_id, module))

def _continuity_method(custody, member_id, value, name):
    _need(name in ("assert_original_adopted_binding_v1", "replay_original_v1",
        "original_resources_source_data_v1", "bind_original_scope_v1",
        "close_original_owner_once_v1"), "LOCAL_EXISTING_FIXED_CONTINUITY_METHOD_NAME")
    module, exports = _continuity_exports(custody, member_id)
    cls = exports.get("OriginalStoreContinuityBorrow")
    _need(type(cls) is type and type(value) is cls,
        "LOCAL_EXISTING_GENUINE_CONTINUITY_BORROW_CLASS")
    function = vars(cls).get(name)
    _need(type(function) is types.FunctionType and
        function.__globals__ is vars(module), "LOCAL_EXISTING_HELD_CONTINUITY_METHOD")
    return function

def _preserve_original_continuity_failure(custody, member_id, error, secondary):
    try:
        module, exports = _continuity_exports(custody, member_id)
        getter = exports.get("original_store_continuity_failure_v1")
        _need(type(getter) is types.FunctionType and getter.__globals__ is vars(module),
            "LOCAL_FIXED_CONTINUITY_FAILURE_GETTER")
        observed = getter(error)
        _need(observed is None or type(observed) is dict and
            observed.get("first") is error and type(observed.get("secondary")) is tuple and
            all(any(base is BaseException for base in
                type.__getattribute__(type(item), "__mro__")) for item in observed["secondary"]),
            "LOCAL_SAME_ORIGINAL_CONTINUITY_FAILURE")
        if observed is not None:
            for item in observed["secondary"]:
                if item is not error and not any(item is old for old in secondary):
                    secondary.append(item)
    except BaseException as diagnostic:
        if diagnostic is not error and not any(diagnostic is old for old in secondary):
            secondary.append(diagnostic)
    return None

def _verify_original_existing_layout_v1(scope):
    scope._same()
    _fixed_auth(scope, None, "validate_local_application_scope_v1",
        operation="LOCAL_INSTALLATION_BOOTSTRAP")
    # Existing-owner adoption cannot create, update or migrate any table.
    observed = scope.db.execute(
        "SELECT name,sql FROM sqlite_master WHERE type='table' AND name IN (?,?)",
        (HEAD_TABLE, JOURNAL_TABLE)).fetchall()
    _need(type(observed) is list and len(observed) == 2 and
        all(type(row) is tuple and len(row) == 2 and
            type(row[0]) is str and type(row[1]) is str for row in observed) and
        len({row[0] for row in observed}) == 2 and dict(observed) == dict(LAYOUT),
        "LOCAL_EXISTING_LAYOUT_MISSING_OR_CONFLICT_NO_DDL")
    scope.custody.replay()
    return None

def create_local_installed_store_scope_v1(*, original_custody,
        original_authenticated_anchor, local_product_source_members,
        local_authentication_inputs, original_business_source_members,
        original_business_modules, expected_c12_scope, requested_store_subject,
        original_continuity_borrow=None, original_continuity_member_id=None,
        original_pre_anchor_inputs=None, original_existing_store_migration_inputs=None):
    """New constructor or actual live-owner adoption, never a fixture recovery.

    Independent trust provisioning remains missing in the supplied evidence.
    No Scope is published on failure; partial original resources and causes are
    retained for original cleanup. Source/raw identity is not an effect grant.
    """
    if original_existing_store_migration_inputs is not None:
        _need(type(original_existing_store_migration_inputs) is types.MappingProxyType
              and all(type(key) is str for key in original_existing_store_migration_inputs)
              and set(original_existing_store_migration_inputs) == {"mode"}
              and type(original_existing_store_migration_inputs["mode"]) is str
              and original_existing_store_migration_inputs["mode"] == "two_custody_tables_only"
              and original_continuity_borrow is None,
              "LOCAL_EXPLICIT_MIGRATION_ONLY_OPT_IN_NOT_A_GRANT")
    _need(not _INSTALLED["attempted"] and _INSTALLED["scope"] is None,
        "LOCAL_INSTALLATION_BOOTSTRAP_ATTEMPT_ONCE")
    _INSTALLED["attempted"] = True
    first, secondary, context = None, [], None
    try:
        _need(type(local_product_source_members) is types.MappingProxyType and
            set(local_product_source_members) == _SOURCE_KEYS,
            "LOCAL_PRE_STORE_CORE_SOURCE_MAP_FIVE")
        entry = _module("local_entry")
        _need(_export(original_custody, local_product_source_members["local_entry"],
            entry, "create_local_installed_store_scope_v1")
            is create_local_installed_store_scope_v1 and
            _export(original_custody, local_product_source_members["local_entry"],
                entry, "IndependentLocalInstallationTrustAnchor")
            is IndependentLocalInstallationTrustAnchor and
            type(original_authenticated_anchor) is IndependentLocalInstallationTrustAnchor,
            "LOCAL_GENUINE_PROTECTED_ANCHOR_CLASS_REQUIRED")
        # The exact Source method cannot accept caller-owned status/JSON/None.
        accepted = IndependentLocalInstallationTrustAnchor.assert_independently_accepted_originals_v1(
            original_authenticated_anchor, original_custody=original_custody)
        _need(accepted is None, "LOCAL_INDEPENDENT_ANCHOR_NONE_OR_ORIGINAL_RAISE")
        _need(type(original_business_source_members) is types.MappingProxyType and
            type(original_business_modules) is types.MappingProxyType and
            set(original_business_source_members) == set(_BUSINESS_MODULE_NAMES) and
            set(original_business_modules) == set(_BUSINESS_MODULE_NAMES),
            "LOCAL_PRE_STORE_BUSINESS_MAP_TEN")
        for alias in _BUSINESS_MODULE_NAMES:
            _need(original_business_modules[alias] is _module(alias),
                "LOCAL_PRE_STORE_ORIGINAL_MODULE_REFERENCE:" + alias)
            _exports(original_custody, original_business_source_members[alias],
                original_business_modules[alias])
        module = _module("local_owning_acceptance_verifier")
        binder = _export(original_custody,
            local_product_source_members["local_owning_acceptance_verifier"],
            module, "bind_local_offline_trust_from_bootstrap_v1")
        trust = binder(original_custody=original_custody,
            bootstrap_module=entry,
            bootstrap_member_id=local_product_source_members["local_entry"],
            original_authenticated_anchor=original_authenticated_anchor)
        trust_class = _export(original_custody,
            local_product_source_members["local_owning_acceptance_verifier"],
            module, "LocalOfflineTrustBinding")
        _need(type(trust) is trust_class, "LOCAL_ACTUAL_OFFLINE_TRUST_BINDING_REQUIRED")
        if original_continuity_borrow is not None:
            continuity_module, continuity_exports = _continuity_exports(
                original_custody, original_continuity_member_id)
            adopt = continuity_exports.get("adopt_original_store_continuity_v1")
            _need(type(adopt) is types.FunctionType and
                adopt.__globals__ is vars(continuity_module),
                "LOCAL_EXISTING_FIXED_ADOPTION_FUNCTION")
            _need(adopt(original_borrow=original_continuity_borrow,
                original_trust_binding=trust,
                original_authentication_inputs=local_authentication_inputs,
                original_pre_anchor_inputs=original_pre_anchor_inputs) is original_continuity_borrow,
                "LOCAL_EXISTING_ADOPTION_SAME_ORIGINAL_BORROW")
            resource_method = _continuity_method(original_custody,
                original_continuity_member_id, original_continuity_borrow,
                "original_resources_source_data_v1")
            resources = resource_method(original_continuity_borrow)
            _need(type(resources) is tuple and len(resources) == 8,
                "LOCAL_EXISTING_ACTUAL_ORIGINAL_RESOURCE_TUPLE8")
            scope = create_local_installation_scope_v1(original_store=resources[0],
                original_store_namespace=resources[1], original_custody=original_custody,
                local_product_source_members=local_product_source_members,
                local_authentication_inputs=local_authentication_inputs,
                original_store_member_id=original_business_source_members["application"],
                original_namespace_member_id=original_business_source_members["reviewed_material_store"],
                expected_c12_scope=expected_c12_scope,
                original_business_source_members=original_business_source_members,
                original_business_modules=original_business_modules,
                original_trust_binding=trust, pre_store_verification=None,
                original_continuity_borrow=original_continuity_borrow,
                original_continuity_member_id=original_continuity_member_id)
            bind_scope = _continuity_method(original_custody,
                original_continuity_member_id, original_continuity_borrow,
                "bind_original_scope_v1")
            _need(bind_scope(original_continuity_borrow, original_scope=scope) is None,
                "LOCAL_EXISTING_SCOPE_BIND_NONE_OR_ORIGINAL_RAISE")
            _SCOPES[scope]["continuity_bound"] = True
            _fixed_auth(scope, None, "validate_local_application_scope_v1",
                operation="LOCAL_INSTALLATION_BOOTSTRAP")
            _verify_original_existing_layout_v1(scope)
            _fixed_auth(scope, None, "validate_local_application_scope_v1",
                operation="LOCAL_INSTALLATION_BOOTSTRAP")
            original_custody.replay()
            _INSTALLED["scope"] = scope
            return scope
        _need(original_continuity_member_id is None and original_pre_anchor_inputs is None,
            "LOCAL_NO_UNASSOCIATED_EXISTING_OWNER_INPUTS")
        verifier = _export(original_custody,
            local_product_source_members["local_owning_acceptance_verifier"],
            module, "verify_pre_store_installation_actor_v1")
        verification = verifier(original_custody=original_custody,
            original_trust_binding=trust,
            local_product_source_members=local_product_source_members,
            local_authentication_inputs=local_authentication_inputs,
            expected_c12_scope=expected_c12_scope,
            requested_store_subject=requested_store_subject,
            original_store_module=original_business_modules["application"],
            original_store_member_id=original_business_source_members["application"],
            original_factory_module=entry,
            original_factory_member_id=local_product_source_members["local_entry"],
            original_factory_function=create_local_installed_store_scope_v1)
        inputs = _opaque_method(original_custody, local_product_source_members,
            verification, "LocalPreStoreVerification", "original_store_construction_inputs_v1")(
                verification)
        _need(type(inputs) is tuple and len(inputs) == 3,
            "LOCAL_ACTUAL_PROTECTED_CONSTRUCTOR_INPUTS")
        directory, policy, store_class = inputs
        store_module = original_business_modules["application"]
        _need(store_class is _export(original_custody,
            original_business_source_members["application"], store_module, "Store"),
            "LOCAL_ORIGINAL_CONSTRUCTION_STORE_CLASS_SOURCE")
        constructor = vars(store_class).get("__init__")
        _need(type(constructor) is types.FunctionType and constructor.__globals__ is vars(store_module),
            "LOCAL_ORIGINAL_CONSTRUCTOR_SOURCE_FUNCTION")
        thread = threading.get_ident()
        _need(thread not in _BOOTSTRAPS, "LOCAL_NO_NESTED_OR_SECOND_STORE_CONSTRUCTION")
        context = {"thread": thread, "custody": original_custody,
            "members": local_product_source_members,
            "business_members": original_business_source_members,
            "business_modules": original_business_modules,
            "verification": verification, "trust": trust, "store_class": store_class,
            "store_module": store_module, "constructor": constructor,
            "partial_close": vars(store_class).get("_close_owned_resources"),
            "partial_close_code": vars(store_class)["_close_owned_resources"].__code__,
            "partial": None, "retain_consumed": False, "namespace_consumed": False,
            "namespace_returned": False, "namespace": None,
            "migration_inputs": original_existing_store_migration_inputs}
        _BOOTSTRAPS[thread] = context
        original_custody.replay()
        # Policy and directory are actual same objects from protected verification.
        # No requested subject path, live getter or fixture factory supplies them.
        if original_existing_store_migration_inputs is not None:
            owner = store_class(directory, production_custody=policy,
                original_existing_store_migration_inputs=original_existing_store_migration_inputs)
            _need(owner is context["partial"] and context["namespace"] is None
                  and vars(owner).get("_close_consumed") is True
                  and vars(owner).get("_close_returned") is True
                  and vars(owner).get("_close_unknown") is False
                  and vars(owner).get("_db") is None and vars(owner).get("_lock") is None,
                  "LOCAL_MIGRATION_ORIGINAL_PARTIAL_CLOSED_NO_SCOPE")
            outcome = vars(owner).get("_closed_existing_migration_outcome")
            _need(type(outcome) is dict, "LOCAL_MIGRATION_ACTUAL_OUTCOME_RETAINED")
            _INSTALLED["migration_outcome"] = outcome
            return outcome
        owner = store_class(directory, production_custody=policy)
        _need(owner is context["partial"] and context["namespace_returned"] and
            vars(owner).get("_reviewed_material_namespace") is context["namespace"],
            "LOCAL_CONSTRUCTOR_ORIGINAL_NAMESPACE_RETENTION")
        # Use the fixed genuine post-Store factory; never manufacture a Scope by
        # patching a legacy W17 class/module. The constructor checks its frame.
        scope = create_local_installation_scope_v1(original_store=owner,
            original_store_namespace=context["namespace"], original_custody=original_custody,
            local_product_source_members=local_product_source_members,
            local_authentication_inputs=local_authentication_inputs,
            original_store_member_id=original_business_source_members["application"],
            original_namespace_member_id=original_business_source_members["reviewed_material_store"],
            expected_c12_scope=expected_c12_scope,
            original_business_source_members=original_business_source_members,
            original_business_modules=original_business_modules,
            original_trust_binding=trust, pre_store_verification=verification)
        # The opaque verifier consumes the distinct original owned_store actor,
        # not the immutable pre_store actor used before construction.
        _need(_SCOPES[scope].get("pre_store_bound") is True,
            "LOCAL_OWNED_STORE_POST_VERIFICATION_NOT_RETURNED")
        if (scope.owner._production_custody is not None and
                scope.owner._production_custody["initialization"] == "existing_only"):
            _verify_original_existing_layout_v1(scope)
        else:
            _initialize_original_custody_layout_v1(scope)
        _fixed_auth(scope, None, "validate_local_application_scope_v1",
            operation="LOCAL_INSTALLATION_PUBLISH")
        original_custody.replay()
        _INSTALLED["scope"] = scope
        return scope
    except BaseException as error:
        first = error
        if original_continuity_borrow is None:
            _preserve_verifier_failure(original_custody, local_product_source_members,
                first, secondary)
        else:
            _preserve_original_continuity_failure(original_custody,
                original_continuity_member_id, first, secondary)
        # Original ctor already closes returned resources on its own exception.
        # A post-ctor failure closes that same retained partial owner once.
        if context is not None and context["partial"] is not None:
            partial = context["partial"]
            rows = vars(partial).get("_owned_resource_closes")
            if type(rows) is list and vars(partial).get("_close_consumed") is False:
                try:
                    _need(_export(original_custody, original_business_source_members["application"],
                        context["store_module"], "Store") is context["store_class"],
                        "LOCAL_PARTIAL_CLOSE_RETAINED_STORE_SOURCE")
                    close = context["partial_close"]
                    _need(type(close) is types.FunctionType and
                        vars(context["store_class"]).get("_close_owned_resources") is close and
                        close.__code__ is context["partial_close_code"] and
                        close.__globals__ is vars(context["store_module"]),
                        "LOCAL_ORIGINAL_PARTIAL_CLOSE_SOURCE")
                    close(partial, original_first_cause=first)
                except BaseException as cleanup:
                    if cleanup is not first:
                        secondary.append(cleanup)
            actual_first = vars(partial).get("_close_first_error")
            if actual_first is not None and actual_first is not first:
                secondary.append(actual_first)
            actual_secondaries = vars(partial).get("_close_secondary_errors")
            if type(actual_secondaries) is list:
                secondary.extend(actual_secondaries)
        _INSTALLED["first_cause"] = first
        _INSTALLED["failed_context"] = (context if original_continuity_borrow is None else
            {"kind": "EXISTING_OWNER_ADOPTION_FAILURE",
                "original_borrow": original_continuity_borrow,
                "original_member_id": original_continuity_member_id,
                "owner_close_entered_by_this_factory": False})
        # An existing owner is not a partial constructor owned by this factory.
        # Failure never authorizes an unqualified forced close/handoff.
        _INSTALLED["secondary_causes"].extend(secondary)
        _failure_record(first, secondary)
        raise first
    finally:
        if context is not None and _BOOTSTRAPS.get(context["thread"]) is context:
            # Remove only this RAM construction window, never a file/resource.
            _BOOTSTRAPS.pop(context["thread"])

def get_current_local_installation_scope_v1():
    scope = _INSTALLED["scope"]
    if scope is None:
        if _INSTALLED["first_cause"] is not None:
            raise _INSTALLED["first_cause"]
        raise LocalInstallationQualificationUnavailable("LOCAL_INSTALLATION_BOOTSTRAP_NOT_RETURNED")
    _need(type(scope) is LocalInstallationScope and _SCOPES.get(scope) is not None and
        (_SCOPES[scope].get("pre_store_bound") is True or
            _SCOPES[scope].get("continuity_bound") is True),
        "LOCAL_SUCCESSFUL_ORIGINAL_SINGLETON_NOT_INSTALLED")
    scope._same(allow_closed=True)
    return scope

def acquire_local_first_wall_store_bridge_v1(*, original_scope, expected_custody_head_raw, phase):
    """Returns the same acquired lease to the fixed original Store wrapper."""
    _need(type(original_scope) is LocalInstallationScope,
        "LOCAL_GENUINE_BRIDGE_INSTALLATION_SCOPE_REQUIRED")
    original_scope.require_original_owner(original_scope.owner, original_scope.namespace)
    lease = original_scope.current_original_first_wall_lease()
    _need(lease.phase == phase and expected_custody_head_raw is lease.head,
        "LOCAL_EXACT_ORIGINAL_BRIDGE_PHASE_PREIMAGE")
    lease.acquire_once()
    return lease

class LocalOwnerLease:
    def __init__(self, scope, profile_raw, profile, previous_raw, previous, clock_raw):
        caller = sys._getframe(1)
        cold = caller.f_code is LocalInstallationScope.recover_local_read_only_phase_v1.__code__
        _need(caller.f_code in (LocalInstallationScope.install_local_phase_v1.__code__,
                LocalInstallationScope.recover_local_read_only_phase_v1.__code__) and
            caller.f_globals is globals() and caller.f_locals.get("self") is scope and
            (not cold or _SCOPES[scope]["cold_proposal"] is not None and
                previous is None and profile["phase"] == "READ_ONLY_RESULT"),
            "LOCAL_OWNING_ENTRY_LEASE_CONSTRUCTION_REQUIRED")
        self.installation_scope = scope
        self.owner, self._original_store_namespace = scope.owner, scope.namespace
        self.db, self.mutex = scope.db, scope.mutex
        self.profile, self.profile_raw = _frozen(profile), profile_raw
        self.phase = profile["phase"]
        self.previous = previous
        self.original_clock_lineage_raw = clock_raw
        self.head = previous_raw
        self.sequence = 0
        self.operations = []
        self.enter_consumed = self.settle_consumed = False
        self.lock_owned = self.lock_acquire_returned = False
        self.release_consumed = self.release_returned = False
        self.settlement_returned = self.ownership_unknown = False
        self.owner_thread = None
        self.first_cause, self.secondary_causes = None, []
        self._business_inputs = self._business_cas_pending = None
        self._business_request_sha256 = self._business_release_refs = None
        state = (plan_local_cold_read_head_data(binding=profile["binding"],
            original_head_raw=previous_raw,
            original_clock_lineage_ref=profile["original_clock_lineage_ref"]) if cold else
            LocalPhaseState(phase=self.phase, binding=profile["binding"],
                previous_head_raw=previous_raw,
                original_clock_lineage_ref=profile["original_clock_lineage_ref"]))
        self.head, self.sequence, self.scope_key = state.head, state.sequence, state.scope_key
        application = _module("application")
        scope_state = _SCOPES[scope]
        bridge_class = _export(scope.custody, scope_state["store_member"],
            application, "_FirstWallStoreBridge")
        self.bridge = bridge_class(scope.namespace, self, self.phase)
        _LEASES[self] = {"lease": self, "scope": scope, "phase_state": state,
            "bridge": self.bridge, "profile_raw": profile_raw,
            "profile": self.profile, "clock_raw": clock_raw,
            "previous": previous, "operations": self.operations,
            "cold_proposal": _SCOPES[scope]["cold_proposal"] if cold else None,
            "cold_head_readback": None}

    def _fail(self, error):
        values = [self.first_cause, self.secondary_causes]
        _cause(values, (error,))
        self.first_cause = values[0]
        self.installation_scope.retain_failure(error)
        _failure_record(self.first_cause, self.secondary_causes)
        return None

    def _same(self, *, settling=False):
        state = _LEASES.get(self)
        _need(type(self) is LocalOwnerLease and state is not None and state["lease"] is self and
            self.installation_scope is state["scope"] and self.bridge is state["bridge"] and
            self.profile_raw is state["profile_raw"] and self.profile is state["profile"] and
            self.original_clock_lineage_raw is state["clock_raw"] and
            self.previous is state["previous"] and self.operations is state["operations"],
            "LOCAL_RETAINED_ORIGINAL_LEASE_GRAPH")
        self.installation_scope._same()
        _need(self.owner is self.installation_scope.owner and
            self._original_store_namespace is self.installation_scope.namespace and
            self.db is self.installation_scope.db and self.mutex is self.installation_scope.mutex and
            self.bridge.owner is self.owner and self.bridge.namespace is self._original_store_namespace and
            self.bridge.lease is self and self.bridge.db is self.db and self.bridge.mutex is self.mutex and
            (settling or not self.settle_consumed), "LOCAL_SAME_ORIGINAL_LEASE_OWNER")
        _need(self.head is state["phase_state"].head and
            self.sequence == state["phase_state"].sequence and
            self.scope_key == state["phase_state"].scope_key,
            "LOCAL_ACTUAL_HEAD_MEMORY_DRIFT")
        return None

    def _active(self):
        self._same()
        _need(self.lock_owned and self.lock_acquire_returned and
            self.owner_thread == threading.get_ident() and not self.ownership_unknown,
            "LOCAL_ORIGINAL_EFFECT_HOLD_NOT_ACTIVE")
        _fixed_auth(self.installation_scope, self, "validate_local_application_scope_v1",
            operation="LOCAL_LEASE_REPLAY")
        self.installation_scope.custody.replay()
        return None

    def _ack_head(self, frame, readback):
        state = _LEASES[self]["phase_state"]
        state.acknowledge_data(frame, observed_head=readback[0], observed_row=readback[1])
        self.head, self.sequence = state.head, state.sequence
        return None

    def _transition(self, event, consume=None):
        from .backend.application import _FirstWallOperation
        self._active()
        _fixed_auth(self.installation_scope, self, "validate_local_application_scope_v1",
            operation="LOCAL_CAS_TRANSITION")
        frame = _LEASES[self]["phase_state"].issue(event, consume=consume)
        operation = _FirstWallOperation(self.owner, self.phase)
        self.operations.append(operation)
        try:
            with self.mutex:
                self._active()
                with self.owner._transaction(first_wall_operation=operation):
                    expected = self.bridge._cas(frame)
                    self._active()
                _need(operation.commit_returned, "LOCAL_ORIGINAL_TRANSACTION_COMMIT_REQUIRED")
                readback = self.bridge._cas_readback(expected)
                operation.custody_readback, operation.committed_readback = readback, True
                self._ack_head(frame, readback)
            return frame[4]
        except BaseException as error:
            operation.fail(error)
            self._fail(operation.first_error)
            for item in operation.secondary_errors:
                self._fail(item)
            raise

    def _replay_original_cold_recovery(self):
        proposal = _LEASES[self]["cold_proposal"]
        if proposal is not None:
            _need(self.phase == "READ_ONLY_RESULT" and self.previous is None and
                self.installation_scope.original_lease_history == [self],
                "LOCAL_COLD_ONLY_CURRENT_READ_LEASE")
            _fixed_auth(self.installation_scope, self, "validate_local_cold_recovery_v1",
                original_recovery_association=proposal["observed"])
        return None

    def _read_original_cold_head(self):
        """Read actual same-DB head/journal under the actual already-held mutex."""
        self._active()
        proposal = _LEASES[self]["cold_proposal"]
        _need(proposal is not None and self.lock_owned and
            _LEASES[self]["cold_head_readback"] is None,
            "LOCAL_COLD_ORIGINAL_HEAD_READ_ONCE")
        original_file_raw = proposal["expected_head"]
        value = _LEASES[self]["phase_state"]._head(original_file_raw, current_phase=False)
        event_id = self.profile["binding"]["once_id"] + ":" + str(value["sequence"]) + ":" + value["event"]
        expected = (self.scope_key, event_id, value["sequence"],
            original_file_raw, _sha(original_file_raw))
        # The original bridge verifies the actual head, exact journal row, every
        # ordered sequence/raw hash and final lineage. No new Store or SQL writer.
        readback = self.bridge._cas_readback(expected)
        actual_head_raw = readback[0][0]
        _need(type(actual_head_raw) is bytes and actual_head_raw == original_file_raw and
            _sha(actual_head_raw) == _sha(original_file_raw),
            "LOCAL_COLD_ACTUAL_DB_HEAD_ORIGINAL_FILE_PIN_JOIN")
        phase_state = _LEASES[self]["phase_state"]
        phase_state.head = actual_head_raw
        self.head = actual_head_raw
        _LEASES[self]["cold_head_readback"] = readback
        self._same()
        self._replay_original_cold_recovery()
        return None

    def acquire_once(self):
        _need(not self.enter_consumed and not self.settle_consumed, "LOCAL_LEASE_ACQUIRE_ONCE")
        self.enter_consumed = True
        try:
            self._same()
            _fixed_auth(self.installation_scope, self, "validate_local_application_scope_v1",
                operation="LOCAL_LEASE_REPLAY")
            if self.previous is not None:
                self.installation_scope._require_retained_lease_physically_finished(self.previous)
                _need(self.head is self.previous.head, "LOCAL_ACTUAL_PREVIOUS_HEAD_IDENTITY")
            self._replay_original_cold_recovery()
            self.mutex.acquire()
            self.lock_owned = self.lock_acquire_returned = True
            self.owner_thread = threading.get_ident()
            self.bridge._layout()
            if _LEASES[self]["cold_proposal"] is not None:
                self._read_original_cold_head()
            self._transition("LOCAL_LEASE_ACQUIRE_INTENT", "acquire")
            self._active()
            return self
        except BaseException as error:
            self._fail(error)
            raise

    def _original_business_inputs(self):
        self._active()
        _need(self.phase in PHASES[1:], "LOCAL_BUSINESS_PHASE_REQUIRED")
        original = self.installation_scope.original_first_wall_phase_inputs()
        _need(type(original) is tuple and len(original) == 3, "LOCAL_ORIGINAL_BUSINESS_TUPLE")
        signature = tuple((key, len(raw), _sha(raw)) for key, raw in original[1])
        if self._business_inputs is None:
            self._business_inputs = original
            self._business_request_sha256 = _sha(original[0])
            self._business_release_refs = signature
        else:
            _need(original is self._business_inputs and
                _sha(original[0]) == self._business_request_sha256 and
                signature == self._business_release_refs, "LOCAL_ORIGINAL_BUSINESS_REFERENCE_DRIFT")
        return original

    def original_business_evidence(self):
        self._original_business_inputs()
        raw = _raw({"schema_version": EVIDENCE_SCHEMA, "phase": self.phase,
            "scope_key": self.scope_key, "profile_sha256": _sha(self.profile_raw),
            "request_sha256": self._business_request_sha256,
            "release_input_refs": self._business_release_refs,
            "clock_lineage_sha256": _sha(self.original_clock_lineage_raw)})
        return raw, self._business_request_sha256, self._business_release_refs

    def replay_first_wall_custody(self, *, phase, original_evidence_raw,
            request_sha256, release_input_refs):
        self._active()
        expected = self.original_business_evidence()
        _need(phase == self.phase and type(original_evidence_raw) is bytes and
            original_evidence_raw == expected[0] and request_sha256 == expected[1] and
            type(release_input_refs) is tuple and release_input_refs == expected[2],
            "LOCAL_EXACT_EFFECT_EVIDENCE_DATA_JOIN")
        return None

    def _issue_original_business_cas(self, operation):
        self._original_business_inputs()
        allowed = {"PREPARE": ("prepare", "prepare_original_raw"),
            "EXPLICIT_START": ("claim", "seal", "terminal"), "READ_ONLY_RESULT": ()}
        _need(operation in allowed[self.phase] and self._business_cas_pending is None,
            "LOCAL_ORIGINAL_BUSINESS_CAS_ONCE")
        consume = "prepare" if operation == "prepare_original_raw" else operation
        frame = _LEASES[self]["phase_state"].issue("BUSINESS_" + operation.upper(), consume=consume)
        self._business_cas_pending = (operation, frame)
        return frame

    def require_original_business_cas(self, *, operation, frame, bridge):
        self._active()
        pending = self._business_cas_pending
        _need(bridge is self.bridge and type(pending) is tuple and pending[0] == operation and
            frame is pending[1] and frame[3] is self.head and frame[2] == self.sequence + 1,
            "LOCAL_ORIGINAL_ISSUED_CAS_FRAME")
        return None

    def acknowledge_original_business_cas(self, *, operation, frame, bridge, owned_operation):
        from .backend.application import _FirstWallOperation
        self.require_original_business_cas(operation=operation, frame=frame, bridge=bridge)
        _need(type(owned_operation) is _FirstWallOperation and
            any(owned_operation is item for item in bridge.operations) and
            owned_operation.owner is self.owner and owned_operation.db is self.db and
            owned_operation.mutex is self.mutex and owned_operation.phase == self.phase and
            owned_operation.business == operation and owned_operation.enter_consumed and
            owned_operation.commit_returned and owned_operation.committed_readback and
            owned_operation.first_error is None and not owned_operation.unknown and
            owned_operation.business_readback is not None,
            "LOCAL_ORIGINAL_COMMITTED_BUSINESS_READBACK")
        self._ack_head(frame, owned_operation.custody_readback)
        self.operations.append(owned_operation)
        self._business_cas_pending = None
        return None

    def commit_original_business(self, *, operation, arguments):
        try:
            _need(type(arguments) is tuple and len(arguments) == 4, "LOCAL_ORIGINAL_BUSINESS_ARGUMENTS")
            evidence, request_sha, refs = self.original_business_evidence()
            frame = self._issue_original_business_cas(operation)
            value, owned_operation = self.bridge.commit_owned_business(operation=operation,
                arguments=arguments, owned_cas_frame=frame, original_evidence_raw=evidence,
                request_sha256=request_sha, release_input_refs=refs)
            _need(self._business_cas_pending is None and
                any(owned_operation is item for item in self.operations),
                "LOCAL_ORIGINAL_BUSINESS_ACK_NOT_RETURNED")
            return value, owned_operation
        except BaseException as error:
            self._fail(error)
            raise

    def read_original_business_result(self, result_id, expected_sha, scope):
        try:
            evidence, request_sha, refs = self.original_business_evidence()
            return self.bridge.read_original_result(result_id, expected_sha, scope,
                original_evidence_raw=evidence, request_sha256=request_sha, release_input_refs=refs)
        except BaseException as error:
            self._fail(error)
            raise



    def read_original_business_result_with_original_parent_member_v1(self,

            result_id, expected_sha, scope):

        """Retain the original Source6 tuple through the same qualified lease."""

        try:

            evidence, request_sha, refs = self.original_business_evidence()

            installation = self.installation_scope

            state = _SCOPES[installation]

            application = installation.original_business_modules["application"]

            bridge_class = _export(installation.custody, state["store_member"],

                application, "_FirstWallStoreBridge")

            function = vars(bridge_class).get(

                "read_original_result_with_original_parent_member_v1")

            if type(function) is not types.FunctionType:

                raise LocalInstallationQualificationUnavailable(

                    "LOCAL_ORIGINAL_PARENT_MEMBER_READ_BRIDGE_NOT_SELECTED",

                    original_scope=installation, original_lease=self)

            _need(type(self.bridge) is bridge_class and

                function.__globals__ is vars(application) and

                type(function.__code__) is types.CodeType,

                "LOCAL_ORIGINAL_PARENT_MEMBER_READ_BRIDGE_SOURCE")

            return function(self.bridge, result_id, expected_sha, scope,

                original_evidence_raw=evidence, request_sha256=request_sha,

                release_input_refs=refs)

        except BaseException as error:

            self._fail(error)

            raise



    def settle_first_wall_custody(self, *, phase, outcome, original_first_cause):
        _need(not self.settle_consumed, "LOCAL_ORIGINAL_SETTLEMENT_ONCE")
        _need(phase == self.phase and outcome in (
            "REFUSED_BEFORE_BUSINESS_EFFECT", "BUSINESS_FAILED", "BUSINESS_RETURNED"),
            "LOCAL_SETTLEMENT_ARGUMENTS")
        if original_first_cause is not None:
            self._fail(original_first_cause)
        try:
            self._same(settling=True)
            _fixed_auth(self.installation_scope, self, "validate_local_application_cleanup_v1",
                original_first_cause=self.first_cause)
            if outcome == "BUSINESS_RETURNED" and self.phase in PHASES[1:]:
                complete = ((self.phase == "PREPARE" and any(
                    op.business in ("prepare", "prepare_original_raw")
                    for op in self.bridge.operations)) or
                    (self.phase == "EXPLICIT_START" and any(
                    op.business == "seal" for op in self.bridge.operations)) or
                    (self.phase == "READ_ONLY_RESULT" and self.bridge.read_returned))
                _need(complete and self.first_cause is None and
                    self._business_cas_pending is None and all(
                    op.commit_returned and op.committed_readback and not op.unknown
                    for op in self.operations), "LOCAL_BUSINESS_PHASE_COMPLETION_UNPROVED")
            if self.first_cause is None and self.lock_owned:
                self._transition("LOCAL_SETTLEMENT_INTENT", "settle")
        except BaseException as error:
            self._fail(error)
        self.settle_consumed = True
        # Release precisely the mutex this instance actually acquired, even after
        # an owner failure; no synthetic refund or shutdown of another owner.
        if self.lock_owned:
            try:
                _need(not self.release_consumed and self.owner_thread == threading.get_ident(),
                    "LOCAL_RELEASE_ORIGINAL_OWNER_THREAD")
                self.release_consumed = True
                self.mutex.release()
                self.release_returned = True
                self.lock_owned = False
            except BaseException as error:
                self.ownership_unknown = True
                self._fail(error)
        try:
            self.installation_scope.custody.replay()
            _need(not self.lock_owned and not self.ownership_unknown and
                all(not op.enter_consumed or op.commit_returned or op.rollback_returned
                    for op in self.operations), "LOCAL_ORIGINAL_PHYSICAL_SETTLEMENT_UNKNOWN")
            self.settlement_returned = True
        except BaseException as error:
            self._fail(error)
        if self.first_cause is not None:
            _failure_record(self.first_cause, self.secondary_causes)
            raise self.first_cause
        return None

    def settle_original_action_once(self, *, first_cause):
        return self.settle_first_wall_custody(phase=self.phase,
            outcome="BUSINESS_RETURNED" if first_cause is None else "BUSINESS_FAILED",
            original_first_cause=first_cause)

    def to_data(self):
        return {"phase": self.phase, "sequence": self.sequence,
            "head_sha256": None if self.head is None else _sha(self.head),
            "enter_consumed": self.enter_consumed, "lock_acquire_returned": self.lock_acquire_returned,
            "lock_owned": self.lock_owned, "release_consumed": self.release_consumed,
            "release_returned": self.release_returned, "settle_consumed": self.settle_consumed,
            "settlement_returned": self.settlement_returned,
            "ownership_unknown": self.ownership_unknown,
            "first_original_cause": self.first_cause,
            "secondary_original_causes": tuple(self.secondary_causes),
            "borrowed_Source_custody_closed_by_lease": False, **_NO_GRANTS}

__all__ = ["LocalInstallationRefusal", "LocalInstallationQualificationUnavailable",
    "LocalPhaseState", "LocalInstallationScope", "LocalOwnerLease",
    "create_local_installation_scope_v1",
    "verify_local_installation_actor_binding_v1", "verify_local_cleanup_binding_v1",
    "verify_local_scientific_binding_v1",
    "read_local_scientific_method_producer_binding_v1", "verify_local_cold_recovery_binding_v1",
    "plan_local_cold_read_head_data", "local_failure_custody",
    "IndependentLocalInstallationTrustAnchor", "create_local_installed_store_scope_v1",
    "get_current_local_installation_scope_v1",
    "retain_local_partial_store_before_resources_v1",
    "retain_local_completed_store_namespace_v1", "acquire_local_first_wall_store_bridge_v1",
    "inspect_local_p0_delegation_source_data_v1", "_provision_original_p0_anchor_from_custody_v1"]


def assert_original_closed_store_migration_source_v1(original_store, *,
        stage, original_observation=None):
    """Migration-only original constructor hop; never the old checkpoint gate."""
    context = _BOOTSTRAPS.get(threading.get_ident())
    if type(context) is not dict or context.get("migration_inputs") is None:
        raise LocalInstallationQualificationUnavailable(
            "LOCAL_ORIGINAL_MIGRATION_FACTORY_CONTEXT_NOT_DELIVERED")
    _need(type(original_store) is context["store_class"]
          and context["partial"] is original_store and context["retain_consumed"],
          "LOCAL_ORIGINAL_MIGRATION_RETAINED_PARTIAL")
    application = context["store_module"]
    _need(_export(context["custody"], context["business_members"]["application"],
                  application, "Store") is context["store_class"],
          "LOCAL_ORIGINAL_MIGRATION_OWNER_SOURCE")
    gate = vars(context["store_class"]).get("_closed_existing_migration_source_gate")
    migrate = vars(context["store_class"]).get("_migrate_closed_existing_custody_only")
    frame = sys._getframe(1)
    _need(type(gate) is types.FunctionType and type(migrate) is types.FunctionType
          and gate.__globals__ is vars(application) and migrate.__globals__ is vars(application)
          and frame.f_code is gate.__code__ and frame.f_globals is vars(application)
          and frame.f_locals.get("self") is original_store
          and frame.f_back is not None and frame.f_back.f_code is migrate.__code__
          and frame.f_back.f_globals is vars(application)
          and frame.f_back.f_back is not None
          and frame.f_back.f_back.f_code is context["constructor"].__code__
          and frame.f_back.f_back.f_globals is vars(application),
          "LOCAL_ORIGINAL_MIGRATION_FIXED_GATE_CONSTRUCTOR_CHAIN")
    method = _opaque_method(context["custody"], context["members"],
        context["verification"], "LocalPreStoreVerification",
        "assert_original_closed_store_migration_action_v1")
    _need(method(context["verification"], original_store=original_store,
        stage=stage, original_observation=original_observation) is None,
        "LOCAL_ORIGINAL_MIGRATION_NONE_OR_RAISE")
    return None

def close_original_closed_store_migration_native_source_v1(original_store):
    """Fixed partial closer hop, retained originals; no fresh business actor."""
    context = _BOOTSTRAPS.get(threading.get_ident())
    _need(type(context) is dict and context.get("migration_inputs") is not None
          and context.get("partial") is original_store and context["retain_consumed"]
          and type(original_store) is context["store_class"],
          "LOCAL_MIGRATION_NATIVE_CLEANUP_ORIGINAL_CONTEXT")
    application = context["store_module"]
    cls = _export(context["custody"], context["business_members"]["application"],
                  application, "Store")
    fn = vars(cls).get("_close_owned_resources")
    frame = sys._getframe(1)
    _need(cls is context["store_class"] and fn is context["partial_close"]
          and fn.__code__ is context["partial_close_code"]
          and fn.__globals__ is vars(application) and frame.f_code is fn.__code__
          and frame.f_globals is vars(application) and frame.f_locals.get("self") is original_store,
          "LOCAL_MIGRATION_FIXED_ACTUAL_PARTIAL_CLOSER")
    method = _opaque_method(context["custody"], context["members"], context["verification"],
        "LocalPreStoreVerification", "close_original_closed_store_migration_native_resources_v1")
    result = method(context["verification"], original_store=original_store)
    _need(type(result) is tuple, "LOCAL_MIGRATION_NATIVE_CLOSE_ORIGINAL_ERROR_TUPLE")
    return result


# Ordinary local project profile. The retained production/remote-continuity
# profile above is unchanged; this profile does not construct its private anchor.
def inspect_local_project_scope_v1(project_scope_raw):
    """Parse explicit JSON project/Store identity expectations; no grant or IO."""
    from pathlib import Path

    def pairs(items):
        value = {}
        for key, item in items:
            if key in value:
                raise ValueError('LOCAL_PROJECT_DUPLICATE_JSON_KEY')
            value[key] = item
        return value

    def reject_number(token):
        raise ValueError('LOCAL_PROJECT_NONFINITE_JSON')

    if type(project_scope_raw) is not bytes or not project_scope_raw:
        raise ValueError('LOCAL_PROJECT_SCOPE_ORIGINAL_BYTES')
    value = json.loads(project_scope_raw, object_pairs_hook=pairs, parse_constant=reject_number)
    if (type(value) is not dict or set(value) != {'schema_version', 'project_id', 'scope', 'store'} or
            value['schema_version'] not in ('mas-local-project-baseline-scope/1.0', 'mas-local-project-scope/1.1') or
            type(value['project_id']) is not str or not value['project_id']):
        raise ValueError('LOCAL_PROJECT_SCOPE_CLOSED_SCHEMA')
    scope = value['scope']
    if value['schema_version'] == 'mas-local-project-scope/1.1':
        if (type(scope) is not dict or set(scope) != {'project_id', 'assessment_session_id', 'catalogue_ref'} or
                scope['project_id'] != value['project_id'] or
                type(scope['assessment_session_id']) is not str or not scope['assessment_session_id'] or
                type(scope['catalogue_ref']) is not dict or not scope['catalogue_ref']):
            raise ValueError('LOCAL_PROJECT_CURRENT_SCOPE_REQUIRED')
    else:
        if (type(scope) is not dict or set(scope) !=
                {'case_id', 'mode_session_id', 'component_id', 'mode_id', 'path_id'} or
                any(type(item) is not str or not item for item in scope.values()) or
                scope['mode_id'] != 'material_mode' or scope['path_id'] != 'Path_A'):
            raise ValueError('LOCAL_PROJECT_MATERIAL_PATH_A_SCOPE')
    store = value['store']
    if (type(store) is not dict or set(store) != {'database_path', 'device', 'inode'} or
            type(store['database_path']) is not str or
            not Path(store['database_path']).is_absolute() or
            '..' in Path(store['database_path']).parts or
            Path(store['database_path']).name != 'application.sqlite3' or
            any(type(store[key]) is not int or store[key] < 0 for key in ('device', 'inode'))):
        raise ValueError('LOCAL_PROJECT_ORIGINAL_STORE_IDENTITY')
    return value


class LocalProjectBaselineEntry:
    """Once-only local BASELINE on the already-open original Store writer.

    JSON scope names expectations, not authority. The fixed scientific producer
    owns actual release/method/unit/revocation checks. No Clock, Root refresh,
    private bootstrap anchor, new SQLite connection or second writer is created.
    """

    def __init__(self, *, original_store, project_scope_raw):
        from .backend.application import Store
        from .backend.reviewed_material_store import ReviewedMaterialStore
        if type(original_store) is not Store:
            raise ValueError('LOCAL_PROJECT_ORIGINAL_STORE_CLASS')
        self.project_scope_raw = project_scope_raw
        self.project = inspect_local_project_scope_v1(project_scope_raw)
        self.owner = original_store
        self.db = original_store._db
        self.mutex = original_store._mutex
        self.lock = original_store._lock
        self.namespace = vars(original_store).get('_reviewed_material_namespace')
        if type(self.namespace) is not ReviewedMaterialStore or self.namespace.owner is not original_store:
            raise ValueError('LOCAL_PROJECT_EXISTING_REVIEWED_NAMESPACE')
        self.last_failure = None
        self.secondary_failures = []
        with self.mutex:
            self._same_original_store()

    def _same_original_store(self):
        from pathlib import Path
        import os
        import sqlite3
        expected = inspect_local_project_scope_v1(self.project_scope_raw)
        if expected != self.project:
            raise ValueError('LOCAL_PROJECT_SCOPE_CHANGED')
        if (self.owner._db is not self.db or type(self.db) is not sqlite3.Connection or
                self.owner._mutex is not self.mutex or self.owner._lock is not self.lock or
                self.lock is None or self.lock.closed or
                self.owner._reviewed_material_namespace is not self.namespace or
                self.namespace.owner is not self.owner or self.owner._close_consumed):
            raise ValueError('LOCAL_PROJECT_ORIGINAL_WRITER_CLOSED_OR_CHANGED')
        closes = self.owner._owned_resource_closes
        if (closes[0]['resource'] is not self.db or closes[1]['resource'] is not self.lock or
                any(row['enter_consumed'] or row['unknown'] for row in closes)):
            raise ValueError('LOCAL_PROJECT_ORIGINAL_RESOURCE_CLOSE_STATE')
        path = Path(expected['store']['database_path'])
        if self.owner.path != path:
            raise ValueError('LOCAL_PROJECT_OTHER_STORE_PATH')
        if any(item.is_symlink() or item.is_junction() for item in (path, *path.parents)):
            raise ValueError('LOCAL_PROJECT_STORE_REPARSE')
        observed = path.stat()
        if (observed.st_nlink != 1 or observed.st_dev != expected['store']['device'] or
                observed.st_ino != expected['store']['inode']):
            raise ValueError('LOCAL_PROJECT_STORE_PHYSICAL_IDENTITY')
        lock_stat = os.fstat(self.lock.fileno())
        if lock_stat.st_nlink != 1:
            raise ValueError('LOCAL_PROJECT_OWNER_LOCK_HARDLINK')
        main = [row for row in self.db.execute('PRAGMA database_list').fetchall() if row[1] == 'main']
        if len(main) != 1 or Path(main[0][2]) != path:
            raise ValueError('LOCAL_PROJECT_ORIGINAL_CONNECTION_DATABASE')
        if self.db.in_transaction:
            raise ValueError('LOCAL_PROJECT_EXISTING_TRANSACTION_ACTIVE')

    def read_result(self, *, result_id, result_sha256):
        """Read persisted result only; never calls the scientific producer."""
        with self.mutex:
            self._same_original_store()
            readback = self.namespace.read_result(result_id, result_sha256, self.project['scope'])
            if readback['result']['local_project_binding'] != self.project:
                raise ValueError('LOCAL_PROJECT_RESULT_PROJECT_OR_STORE_MISMATCH')
            self._same_original_store()
            return readback

    def read_baseline_status(self, *, request_raw):
        """Recover historical operation status from the exact submitted request.

        No prepare, claim, retry, calculation or current acceptance check occurs.
        A completed status carries the original sealed reference; current use
        still requires open_analysis_report. Missing/conflicting preparations
        or operations preserve the namespace's original refusal unchanged.
        """
        from .backend.assessment_receipt_chain import decode
        from .backend.unified_env_request_candidate import operation_ids
        if type(request_raw) is not bytes or not request_raw:
            raise ValueError('LOCAL_PROJECT_STATUS_EXACT_REQUEST_BYTES')
        request = decode(request_raw)
        if (type(request) is not dict or
                request.get('schema_version') != 'mas-unified-env-request/1.1-source-candidate' or
                request.get('scope') != self.project['scope']):
            raise ValueError('LOCAL_PROJECT_STATUS_REQUEST_SCOPE_OR_SCHEMA')
        preparation_id, operation_id = operation_ids(request_raw)
        input_sha = hashlib.sha256(request_raw).hexdigest()
        with self.mutex:
            self._same_original_store()
            persisted = self.namespace.preparation_original_raw(
                preparation_id, self.project['scope'], input_sha)
            if persisted != request_raw:
                raise ValueError('LOCAL_PROJECT_STATUS_ORIGINAL_REQUEST_MISMATCH')
            status = self.namespace.resolve_start(
                preparation_id, operation_id, self.project['scope'], input_sha)
            if status['preparation_id'] != preparation_id:
                raise ValueError('LOCAL_PROJECT_STATUS_OPERATION_PREPARATION_MISMATCH')
            if (status['state'] == 'COMPLETED' and
                    status['sealed_result']['result']['local_project_binding'] != self.project):
                raise ValueError('LOCAL_PROJECT_RESULT_PROJECT_OR_STORE_MISMATCH')
            self._same_original_store()
            return status

    def start_baseline(self, *, scientific_inputs):
        """Shared ENV selected-C default through original Store coordination."""
        from .backend.unified_env_store_coordinator_candidate import start_unified_env_on_original_entry_candidate
        return start_unified_env_on_original_entry_candidate(self, scientific_inputs=scientific_inputs)

    def open_analysis_report(self, *, reference, consuming_path):
        """Read one existing sealed ENV reference; never start an ENV run."""
        from .backend.unified_env_store_coordinator_candidate import open_analysis_report_on_original_entry_candidate
        return open_analysis_report_on_original_entry_candidate(self, reference=reference, consuming_path=consuming_path)

    def read_result_original_raw(self, *, result_id, result_sha256):
        """Return the original persisted BLOB and its same-Store readback.

        Display clients consume these bytes, not a reserialization of the
        parsed result. The original namespace validates hash, preparation,
        scope and immutable fact parity; this entry binds the same project.
        """
        with self.mutex:
            self._same_original_store()
            carrier, original_raw, ledger = self.namespace.read_result_with_original_parent_member_v1(
                result_id, result_sha256, self.project['scope'])
            if carrier['result']['local_project_binding'] != self.project:
                raise ValueError('LOCAL_PROJECT_RESULT_PROJECT_OR_STORE_MISMATCH')
            self._same_original_store()
            return carrier, original_raw, ledger

    def _require_accepted_project_binding(self, inspection, input_sha):
        """Join the backend-selected acceptance to this actual original Store."""
        if (type(inspection) is not dict or
                inspection.get('status') != 'LOCAL_BASELINE_INPUTS_PREVALIDATED' or
                inspection.get('input_sha256') != input_sha or
                type(inspection.get('facts')) is not dict):
            raise ValueError('LOCAL_PROJECT_SCIENTIFIC_PREVALIDATION_REQUIRED')
        acceptance = inspection['facts'].get('local_project_acceptance')
        if (type(acceptance) is not dict or acceptance.get('status') != 'accepted' or
                acceptance.get('original_store') != self.project):
            raise ValueError('LOCAL_PROJECT_ACCEPTANCE_ORIGINAL_STORE_BINDING')
