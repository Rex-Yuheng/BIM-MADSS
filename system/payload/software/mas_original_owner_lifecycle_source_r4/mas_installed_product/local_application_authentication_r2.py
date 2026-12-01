"""Fixed MAS local qualification verifier adapters; SOURCE_PROPOSED.

These adapters perform original Source/raw/object/caller binding and call only
the independently selected local_entry verifier exports. They do not issue an
installation, actor, cleanup, Reader or scientific grant. No development Root,
public callback, boolean, JSON marker or receipt shape is an authenticator.
A missing owning verifier or missing accepted original input is typed unavailable.
"""
import hashlib
import sys
import types
from .installed_package_closure import assert_installed_source_exports

_ENTRY_MODULE = "mas_installed_product.local_entry"
_ENTRY_EXPORTS = (
    "verify_local_installation_actor_binding_v1",
    "verify_local_cleanup_binding_v1",
    "verify_local_scientific_binding_v1",
    "verify_local_cold_recovery_binding_v1",
)
_OWN_MEMBER_KEY = "local_application_authentication_r2"
_SOURCE_MEMBER_KEYS = frozenset((
    _OWN_MEMBER_KEY, "local_original_phase_inputs",
    "local_original_phase_boundary", "local_entry", "local_owning_acceptance_verifier",
))
_OPERATIONS = frozenset((
    "LOCAL_INSTALLATION_BOOTSTRAP", "LOCAL_LEASE_REPLAY",
    "BIND_LOCAL_PHASE_INPUTS", "READ_LOCAL_BUSINESS_INPUTS",
    "READ_LOCAL_SCIENTIFIC_EVIDENCE", "READ_LOCAL_PROFILE_SCHEMA_SELECTION",
    "CONSTRUCT_LOCAL_BOUNDARY", "ENTER_LOCAL_FIRST_WALL_BOUNDARY",
    "REPLAY_LOCAL_BOUNDARY_INPUTS", "LOCAL_CAS_TRANSITION",
    "LOCAL_FIRST_ANCHOR", "LOCAL_PHASE_CONTINUATION", "LOCAL_NORMAL_CLOSE",
))
_FAILURES = {}

class LocalApplicationQualificationUnavailable(RuntimeError):
    def __init__(self, code, *, original_scope=None, original_lease=None):
        self.code = code
        self.original_scope = original_scope
        self.original_lease = original_lease
        self.actual_qualification = None
        super().__init__(code)

def _unavailable(code, scope, lease):
    raise LocalApplicationQualificationUnavailable(
        code, original_scope=scope, original_lease=lease)

def _need(value, code, scope, lease):
    if not value:
        _unavailable(code, scope, lease)

def _source_exports(scope, lease, custody, module, member_key):
    members = vars(scope).get("local_product_source_members")
    _need(type(members) is types.MappingProxyType and
          set(members) == _SOURCE_MEMBER_KEYS and
          all(type(value) is str and value for value in members.values()),
          "LOCAL_FIXED_SOURCE_BINDING_NOT_DELIVERED", scope, lease)
    _need(type(module) is types.ModuleType and
          sys.modules.get(module.__name__) is module,
          "LOCAL_GENUINE_SOURCE_MODULE_NOT_DELIVERED", scope, lease)
    return assert_installed_source_exports(
        custody=custody, member_id=members[member_key], module=module)

def _export(scope, lease, custody, module, member_key, export_name):
    exports = _source_exports(scope, lease, custody, module, member_key)
    values = tuple(value for name, value in exports if name == export_name)
    _need(len(values) == 1 and type(values[0]) is types.FunctionType and
          values[0].__globals__ is vars(module) and
          module.__dict__.get(export_name) is values[0] and
          values[0].__closure__ is None,
          "LOCAL_FIXED_VERIFIER_EXPORT_NOT_DELIVERED_OR_DRIFT", scope, lease)
    return values[0]

def _own_origin(scope, lease, custody, caller_function):
    module = sys.modules.get(__name__)
    _need(type(module) is types.ModuleType and
          module.__name__ == "mas_installed_product." + _OWN_MEMBER_KEY,
          "LOCAL_AUTHENTICATION_OWN_MODULE_ORIGIN_NOT_DELIVERED", scope, lease)
    held = _export(scope, lease, custody, module, _OWN_MEMBER_KEY,
                   caller_function.__name__)
    _need(held is caller_function,
          "LOCAL_AUTHENTICATION_ACTUAL_CALLER_FUNCTION_DRIFT", scope, lease)
    return module

def _original_raws(scope, lease, custody, needed):
    records = vars(scope).get("local_authentication_inputs")
    _need(type(records) is types.MappingProxyType and
          set(records) == {"installation", "actor", "cleanup", "scientific"},
          "LOCAL_ACCEPTED_QUALIFICATION_INPUT_BINDING_NOT_DELIVERED", scope, lease)
    values = {}
    for role in needed:
        ref = records[role]
        if ref is None:
            _unavailable("LOCAL_ACCEPTED_" + role.upper() + "_INPUT_NOT_DELIVERED", scope, lease)
        _need(type(ref) is types.MappingProxyType and set(ref) ==
              {"member_id", "bytes", "sha256"} and
              type(ref["member_id"]) is str and bool(ref["member_id"]) and
              type(ref["bytes"]) is int and ref["bytes"] > 0 and
              type(ref["sha256"]) is str,
              "LOCAL_QUALIFICATION_ORIGINAL_MEMBER_REF", scope, lease)
        raw = custody.member_raw(ref["member_id"])
        _need(type(raw) is bytes and len(raw) == ref["bytes"] and
              hashlib.sha256(raw).hexdigest() == ref["sha256"],
              "LOCAL_QUALIFICATION_ORIGINAL_RAW_PIN_JOIN", scope, lease)
        values[role] = (ref, raw)  # Exact original ref and retained byte object.
    return types.MappingProxyType(values)

def _resources(scope, lease):
    values = vars(scope)
    owner, namespace = values.get("owner"), values.get("namespace")
    # Independent backend authenticates the genuine Scope/lease classes and
    # accepted bootstrap/cleanup interval. This snapshot grants nothing.
    return (scope, lease, owner, namespace,
            None if owner is None else vars(owner).get("_db"),
            None if owner is None else vars(owner).get("_mutex"),
            values.get("lease"))

def _retain_failure(first, secondary):
    record = _FAILURES.get(id(first))
    if record is None or record[0] is not first:
        record = (first, ())
    causes = record[1]
    for error in secondary:
        if error is not first and not any(error is old for old in causes):
            causes += (error,)
    _FAILURES[id(first)] = (first, causes)

def _invoke(scope, lease, custody, caller_function, caller_frame,
            export_name, roles, extra):
    _need(scope is not None and custody is not None,
          "LOCAL_ORIGINAL_SCOPE_CUSTODY_NOT_DELIVERED", scope, lease)
    own_module = _own_origin(scope, lease, custody, caller_function)
    _need(caller_frame.f_code is caller_function.__code__ and
          caller_frame.f_globals is vars(own_module),
          "LOCAL_ACTUAL_QUALIFICATION_CALLER_FRAME_DRIFT", scope, lease)
    module = sys.modules.get(_ENTRY_MODULE)
    if module is None:
        _unavailable("LOCAL_FIXED_OWNING_VERIFIER_SOURCE_NOT_DELIVERED", scope, lease)
    _need(type(module) is types.ModuleType and module.__name__ == _ENTRY_MODULE,
          "LOCAL_FIXED_OWNING_VERIFIER_MODULE_DRIFT", scope, lease)
    backend = _export(scope, lease, custody, module, "local_entry", export_name)
    code = backend.__code__
    before = _resources(scope, lease)
    raw_inputs = _original_raws(scope, lease, custody, roles)
    first, secondary, result = None, [], None
    try:
        custody.replay()
        result = backend(original_scope=scope, original_lease=lease,
                         original_custody=custody,
                         qualification_raws=raw_inputs,
                         caller_module=own_module,
                         caller_function=caller_function,
                         caller_frame=caller_frame,
                         requesting_frame=caller_frame.f_back, **extra)
        _need(result is None, "LOCAL_OWNING_VERIFIER_NONE_OR_ORIGINAL_RAISE", scope, lease)
    except BaseException as original_error:
        first = original_error
    finally:
        try:
            _need(_export(scope, lease, custody, module, "local_entry", export_name) is backend and
                  backend.__code__ is code and
                  all(left is right for left, right in zip(_resources(scope, lease), before)),
                  "LOCAL_QUALIFICATION_SOURCE_OBJECT_RESOURCE_DRIFT", scope, lease)
            _own_origin(scope, lease, custody, caller_function)
            again = _original_raws(scope, lease, custody, roles)
            _need(all(again[role][0] is raw_inputs[role][0] and
                      again[role][1] is raw_inputs[role][1] for role in roles),
                  "LOCAL_QUALIFICATION_ORIGINAL_RAW_REFERENCE_DRIFT", scope, lease)
            custody.replay()
        except BaseException as cleanup_error:
            if first is None:
                first = cleanup_error
            else:
                secondary.append(cleanup_error)
    if first is not None:
        _retain_failure(first, secondary)
        raise first
    return None

def _original_acceptance_return(scope, lease, custody, value):
    # Representation check only; authentication is the fixed lower verifier.
    _need(type(value) is tuple and len(value) == 3,
          "LOCAL_SCIENTIFIC_ORIGINAL_ACCEPTANCE_TRIPLE", scope, lease)
    for pair in value:
        _need(type(pair) is tuple and len(pair) == 2 and
              type(pair[0]) is types.MappingProxyType,
              "LOCAL_SCIENTIFIC_ORIGINAL_ACCEPTANCE_PAIR", scope, lease)
        ref, raw = pair
        _need(all(type(key) is str for key in ref) and
              set(ref) == {"member_id", "bytes", "sha256"} and
              type(ref["member_id"]) is str and bool(ref["member_id"]) and
              type(ref["bytes"]) is int and ref["bytes"] > 0 and
              type(ref["sha256"]) is str and len(ref["sha256"]) == 64 and
              all(c in "0123456789abcdef" for c in ref["sha256"]) and
              type(raw) is bytes and len(raw) == ref["bytes"] and
              hashlib.sha256(raw).hexdigest() == ref["sha256"] and
              custody.member_raw(ref["member_id"]) is raw,
              "LOCAL_SCIENTIFIC_RETURN_SAME_ORIGINAL_RAW", scope, lease)
    _need(len({pair[0]["member_id"] for pair in value}) == 3,
          "LOCAL_SCIENTIFIC_RETURN_DISTINCT_ORIGINAL_MEMBERS", scope, lease)
    return value

def _invoke_return(scope, lease, custody, caller_function, caller_frame,
            export_name, roles, extra):
    module = sys.modules.get(_ENTRY_MODULE)
    _need(type(module) is types.ModuleType and
          type(scope) is vars(module).get("LocalInstallationScope") and
          scope is not None and custody is not None,
          "LOCAL_ORIGINAL_SCOPE_CUSTODY_NOT_DELIVERED", scope, lease)
    own_candidate = sys.modules.get(__name__)
    _need(type(own_candidate) is types.ModuleType and
          type(vars(own_candidate).get("__name__")) is str and
          vars(own_candidate)["__name__"] ==
              "mas_installed_product.local_application_authentication_r2" and
          type(vars(module).get("__name__")) is str and
          vars(module)["__name__"] == _ENTRY_MODULE,
          "LOCAL_SCIENTIFIC_RETURN_GENUINE_MODULE_NAMES", scope, lease)
    own_module = _own_origin(scope, lease, custody, caller_function)
    _need(caller_frame.f_code is caller_function.__code__ and
          caller_frame.f_globals is vars(own_module),
          "LOCAL_ACTUAL_QUALIFICATION_CALLER_FRAME_DRIFT", scope, lease)
    module = sys.modules.get(_ENTRY_MODULE)
    if module is None:
        _unavailable("LOCAL_FIXED_OWNING_VERIFIER_SOURCE_NOT_DELIVERED", scope, lease)
    _need(type(module) is types.ModuleType and module.__name__ == _ENTRY_MODULE,
          "LOCAL_FIXED_OWNING_VERIFIER_MODULE_DRIFT", scope, lease)
    backend = _export(scope, lease, custody, module, "local_entry", export_name)
    code = backend.__code__
    before = _resources(scope, lease)
    raw_inputs = _original_raws(scope, lease, custody, roles)
    first, secondary, result = None, [], None
    try:
        custody.replay()
        result = backend(original_scope=scope, original_lease=lease,
                         original_custody=custody,
                         qualification_raws=raw_inputs,
                         caller_module=own_module,
                         caller_function=caller_function,
                         caller_frame=caller_frame,
                         requesting_frame=caller_frame.f_back, **extra)
        _original_acceptance_return(scope, lease, custody, result)
    except BaseException as original_error:
        first = original_error
        try:
            getter = _export(scope, lease, custody, module, "local_entry", "local_failure_custody")
            sidecar = getter(original_error)
            _need(type(sidecar) is dict and
                  sidecar.get("first_original_cause") is original_error and
                  type(sidecar.get("secondary_original_causes")) is tuple,
                  "LOCAL_SCIENTIFIC_LOWER_ORIGINAL_FAILURE_CUSTODY", scope, lease)
            secondary.extend(sidecar["secondary_original_causes"])
        except BaseException as sidecar_error:
            secondary.append(sidecar_error)
    finally:
        try:
            _need(_export(scope, lease, custody, module, "local_entry", export_name) is backend and
                  backend.__code__ is code and
                  all(left is right for left, right in zip(_resources(scope, lease), before)),
                  "LOCAL_QUALIFICATION_SOURCE_OBJECT_RESOURCE_DRIFT", scope, lease)
            _own_origin(scope, lease, custody, caller_function)
            again = _original_raws(scope, lease, custody, roles)
            _need(all(again[role][0] is raw_inputs[role][0] and
                      again[role][1] is raw_inputs[role][1] for role in roles),
                  "LOCAL_QUALIFICATION_ORIGINAL_RAW_REFERENCE_DRIFT", scope, lease)
            custody.replay()
        except BaseException as cleanup_error:
            if first is None:
                first = cleanup_error
            else:
                secondary.append(cleanup_error)
    if first is not None:
        _retain_failure(first, secondary)
        raise first
    return result

def read_local_scientific_method_producer_acceptance_v1(*, original_scope,
        original_lease, original_input_association, original_custody,
        required_assessment_purpose=None):
    """Return original signed17/M/E pairs after fixed protected authentication."""
    if required_assessment_purpose is None:
        return _invoke_return(original_scope, original_lease, original_custody,
            read_local_scientific_method_producer_acceptance_v1, sys._getframe(),
            "read_local_scientific_method_producer_binding_v1",
            ("installation", "actor", "scientific"),
            {"original_input_association": original_input_association})
    _need(type(required_assessment_purpose) is str and
        required_assessment_purpose == "slot_candidate_ranges_component_known_slot_sum",
        "LOCAL_EXPLICIT_SCOPED_ASSESSMENT_PURPOSE", original_scope, original_lease)
    return _invoke_return(original_scope, original_lease, original_custody,
        read_local_scientific_method_producer_acceptance_v1, sys._getframe(),
        "read_local_scientific_method_producer_binding_v1",
        ("installation", "actor", "scientific"),
        {"original_input_association": original_input_association,
         "required_assessment_purpose": required_assessment_purpose})

def validate_local_application_scope_v1(*, original_scope, original_lease,
                                        operation, original_custody):
    _need(type(operation) is str and operation in _OPERATIONS,
          "LOCAL_FIXED_APPLICATION_OPERATION_REQUIRED", original_scope, original_lease)
    return _invoke(original_scope, original_lease, original_custody,
                   validate_local_application_scope_v1, sys._getframe(),
                   _ENTRY_EXPORTS[0], ("installation", "actor"), {"operation": operation})

def validate_local_application_cleanup_v1(*, original_scope, original_lease,
                                          original_first_cause, original_custody):
    _need(original_first_cause is None or isinstance(original_first_cause, BaseException),
          "LOCAL_ORIGINAL_CLEANUP_FIRST_CAUSE_REQUIRED", original_scope, original_lease)
    return _invoke(original_scope, original_lease, original_custody,
                   validate_local_application_cleanup_v1, sys._getframe(),
                   _ENTRY_EXPORTS[1], ("installation", "actor", "cleanup"),
                   {"original_first_cause": original_first_cause})

def validate_local_scientific_eligibility_v1(*, original_scope, original_lease,
                                           original_input_association,
                                           original_custody):
    return _invoke(original_scope, original_lease, original_custody,
                   validate_local_scientific_eligibility_v1, sys._getframe(),
                   _ENTRY_EXPORTS[2], ("installation", "actor", "scientific"),
                   {"original_input_association": original_input_association})

def validate_local_cold_recovery_v1(*, original_scope, original_lease,
                                   original_recovery_association,
                                   original_custody):
    # The fixed owning verifier must independently authenticate the actual prior
    # physical settlement and current same-Store recovery/clock lineage. Raw
    # status fields, a persisted head or absence of an old PID prove none of it.
    return _invoke(original_scope, original_lease, original_custody,
                   validate_local_cold_recovery_v1, sys._getframe(),
                   _ENTRY_EXPORTS[3], ("installation", "actor"),
                   {"original_recovery_association": original_recovery_association})

def qualification_failure_custody(original_error):
    record = _FAILURES.get(id(original_error))
    return {"first_original_cause": original_error,
            "secondary_original_causes":
                () if record is None or record[0] is not original_error else record[1],
            "qualification_created_by_this_view": False}

__all__ = ["LocalApplicationQualificationUnavailable",
           "validate_local_application_scope_v1",
           "validate_local_application_cleanup_v1",
           "validate_local_scientific_eligibility_v1",
           "validate_local_cold_recovery_v1",
           "qualification_failure_custody",
           "read_local_scientific_method_producer_acceptance_v1"]
