"""Current Root R3 protected intake over the original local installed Scope.

This Source does not grant installation, actor, Reader, scientific method or
producer qualification. The same original scientific acceptance is consumed;
pure Reader/intake observations retain their Source-only false flags. No new
admission signature, Root contract, Store, lease, callback or online getter.
"""
from __future__ import annotations

import hashlib
import sys
import types

from ..local_entry import LocalInstallationScope, LocalOwnerLease
from .first_wall_original_binding import _OriginalFirstWallBinding

_SOURCE_MODULES = {
    "consumer": "mas_installed_product.backend.first_wall_scientific_packet_consumer",
    "reader": "mas_installed_product.backend.material_scientific_reader",
    "intake": "mas_installed_product.backend.scientific_intake",
    "mapper": "mas_installed_product.backend.scientific_path_token_mapper",
    "binding": "mas_installed_product.backend.first_wall_original_binding",
}
LOCAL_MUTABLE_STATE_NAMES = ("_FAILURES",)
_FAILURES = {}

class CurrentR3ScientificIntakeRefusal(ValueError):
    def __init__(self, code):
        self.code = code
        super().__init__(code)

class CurrentR3ScientificIntakeUnavailable(RuntimeError):
    def __init__(self, code):
        self.code = code
        super().__init__(code)

def _need(value, code):
    if not value:
        raise CurrentR3ScientificIntakeRefusal(code)

def _missing(value, code):
    if not value:
        raise CurrentR3ScientificIntakeUnavailable(code)

def _keep(first, secondary):
    previous = _FAILURES.get(id(first))
    retained = () if previous is None or previous[0] is not first else previous[1]
    for error in secondary:
        if error is not first and not any(error is item for item in retained):
            retained += (error,)
    _FAILURES[id(first)] = (first, retained)

def scientific_intake_failure_custody(original_error):
    previous = _FAILURES.get(id(original_error))
    return None if previous is None or previous[0] is not original_error else {
        "first": original_error, "secondary": previous[1]}

def _entry_call(scope, name, **arguments):
    entry = sys.modules.get("mas_installed_product.local_entry")
    _need(type(entry) is types.ModuleType and
          vars(entry).get("LocalInstallationScope") is LocalInstallationScope and
          type(scope) is LocalInstallationScope,
          "CURRENT_R3_GENUINE_INSTALLED_SCOPE_CLASS")
    # _same verifies the actual retained core Source/class and resource graph.
    LocalInstallationScope._same(scope)
    function = vars(LocalInstallationScope).get(name)
    _missing(type(function) is types.FunctionType and
             function.__globals__ is vars(entry),
             "CURRENT_R3_FIXED_SCOPE_EXPORT_NOT_DELIVERED:" + name)
    return function(scope, **arguments)

def _held(scope, alias, name):
    _need(alias in _SOURCE_MODULES, "CURRENT_R3_FINITE_SOURCE_ALIAS")
    modules = vars(scope).get("original_business_modules")
    _missing(type(modules) is types.MappingProxyType and alias in modules,
             "CURRENT_R3_FIXED_SOURCE_NOT_DELIVERED:" + alias)
    module, member_id, function = LocalInstallationScope.require_original_business_export_v1(
        scope, alias, name)
    _need(type(module) is types.ModuleType and module is modules[alias] and
          module is sys.modules.get(_SOURCE_MODULES[alias]) and
          vars(module).get("__name__") == _SOURCE_MODULES[alias] and
          type(member_id) is str and bool(member_id) and
          type(function) is types.FunctionType and function.__globals__ is vars(module),
          "CURRENT_R3_ORIGINAL_HELD_SOURCE_EXPORT:" + alias + "." + name)
    return module, function

def _original_context(caller):
    binding_module = sys.modules.get(_SOURCE_MODULES["binding"])
    original_function = vars(_OriginalFirstWallBinding).get(
        "consume_original_scientific_packet")
    _need(type(binding_module) is types.ModuleType and
          vars(binding_module).get("_OriginalFirstWallBinding") is _OriginalFirstWallBinding and
          type(original_function) is types.FunctionType and
          original_function.__globals__ is vars(binding_module) and
          caller.f_code is original_function.__code__ and
          caller.f_globals is vars(binding_module),
          "CURRENT_R3_ORIGINAL_BINDING_CALLER_REQUIRED")
    binding = caller.f_locals.get("self")
    _need(type(binding) is _OriginalFirstWallBinding,
          "CURRENT_R3_GENUINE_REGISTERED_BINDING_REQUIRED")
    # Direct original class call rejects a shadowed instance callable. The
    # original binding owns construction registration and the actual Scope.
    scope = _OriginalFirstWallBinding._same_scope(binding)
    _need(type(scope) is LocalInstallationScope,
          "CURRENT_R3_SAME_ORIGINAL_SCOPE_REQUIRED")
    joined_binding_module, member_id, binding_same = LocalInstallationScope.require_original_business_export_v1(
        scope, "binding", "_same_scope", container=_OriginalFirstWallBinding)
    _need(joined_binding_module is binding_module and type(member_id) is str and
          binding_same is vars(_OriginalFirstWallBinding).get("_same_scope"),
          "CURRENT_R3_ORIGINAL_BINDING_SOURCE_REQUIRED")
    _, own = _held(scope, "consumer", "consume_first_wall_scientific_packet")
    _need(own is consume_first_wall_scientific_packet,
          "CURRENT_R3_CURRENT_CONSUMER_SOURCE_REQUIRED")
    lease = _entry_call(scope, "current_original_first_wall_lease")
    _need(type(lease) is LocalOwnerLease and
          lease.phase in ("PREPARE", "EXPLICIT_START"),
          "CURRENT_R3_OWNING_SCIENTIFIC_PHASE_REQUIRED")
    LocalOwnerLease._active(lease)
    return scope, lease

def _tuples(scope, lease):
    business = _entry_call(scope, "original_first_wall_phase_inputs")
    science = _entry_call(scope, "original_first_wall_scientific_evidence")
    selection = _entry_call(scope, "original_first_wall_scientific_selection")
    _need(type(business) is tuple and len(business) == 3 and
          type(business[0]) is bytes and type(business[1]) is tuple and
          type(business[2]) is bytes and
          type(science) is tuple and len(science) == 2 and
          type(science[0]) is bytes and type(science[1]) is tuple and
          type(selection) is tuple and len(selection) == 2 and
          all(type(raw) is bytes for raw in selection),
          "CURRENT_R3_ORIGINAL_PROTECTED_THREE_TWO_TWO")
    _need(scope.lease is lease and lease.installation_scope is scope and
          lease.owner is scope.owner and lease.db is scope.db and lease.mutex is scope.mutex,
          "CURRENT_R3_SAME_ORIGINAL_SCOPE_LEASE_STORE")
    return business, science, selection

def _replay(scope, lease, tuples):
    _, own = _held(scope, "consumer", "consume_first_wall_scientific_packet")
    _need(own is consume_first_wall_scientific_packet,
          "CURRENT_R3_CONSUMER_AFTER_SOURCE_DRIFT")
    LocalOwnerLease._active(lease)
    actual = _tuples(scope, lease)
    _need(all(before is after for before, after in zip(tuples, actual)),
          "CURRENT_R3_ORIGINAL_PROTECTED_TUPLE_DRIFT")
    _entry_call(scope, "validate_original_first_wall_scientific_acceptance_v1")
    scope.custody.replay()

def consume_first_wall_scientific_packet(packet_raw, *, request_raw, release_input_items):
    """Consume only the original protected three-argument production route.

    Successful owner authentication accepts this exact input use. It does not
    qualify a numeric producer or change the pure observation flags. Cold old
    results use their read-only route and cannot become a new scientific input.
    """
    scope, lease = _original_context(sys._getframe(1))
    tuples = _tuples(scope, lease)
    business, science, selection = tuples
    _need(packet_raw is business[2] and request_raw is business[0] and
          release_input_items is business[1],
          "CURRENT_R3_ORIGINAL_BUSINESS_RAW_TUPLE_IDENTITY")
    first, secondary, returned = None, [], None
    try:
        _entry_call(scope, "validate_original_first_wall_scientific_acceptance_v1")
        _held(scope, "reader", "inspect_material_scientific_projection_source_proposed")
        _held(scope, "mapper", "map_scientific_path_token_source_proposed")
        intake_module, inspect = _held(
            scope, "intake", "inspect_first_wall_scientific_intake_source_proposed")
        observation = inspect(packet_raw, request_raw=request_raw,
            release_input_items=release_input_items,
            selected_profile_raw=selection[0], selected_schema_raw=selection[1],
            scientific_input_raw=science[0])
        observation_type = vars(intake_module).get("ScientificIntakeObservation")
        _need(type(observation_type) is type and type(observation) is observation_type and
              observation.packet_raw is packet_raw and observation.request_raw is request_raw and
              observation.original_release_input_items is release_input_items and
              observation.scientific_input_raw is science[0],
              "CURRENT_R3_ORIGINAL_READER_INTAKE_RAW_IDENTITY")
        returned = {
            "schema_version": "mas-current-r3-protected-scientific-intake-return/0.1-source-proposed",
            "status": "SCIENTIFIC_INTAKE_ACCEPTED", "scientific_admission": "ACCEPTED",
            "production_consumption_allowed": True,
            "original_project_input_raw": science[0],
            "original_project_input_bytes": len(science[0]),
            "original_project_input_sha256": hashlib.sha256(science[0]).hexdigest(),
            "request_sha256": hashlib.sha256(request_raw).hexdigest(),
            "packet_sha256": hashlib.sha256(packet_raw).hexdigest(),
            "original_release_input_items": release_input_items,
            "original_scientific_evidence": science,
            "original_profile_schema_selection": selection,
            "reader_intake_observation": observation,
            "numeric_producer_qualified_by_this_return": False,
            "ENV_called": False, "Store_called": False,
            "new_admission_signature_created": False,
        }
    except BaseException as original:
        first = original
    finally:
        try:
            _replay(scope, lease, tuples)
        except BaseException as original_replay:
            if first is None:
                first = original_replay
            elif original_replay is not first:
                secondary.append(original_replay)
    if first is not None:
        _keep(first, secondary)
        raise first
    return returned

def replay_first_wall_scientific_packet_source(packet_raw, *, request_raw,
        release_input_items, selected_profile_raw, selected_schema_raw,
        scientific_input_raw=None):
    """Explicit nonproduction Source DATA replay, not a protected intake alias."""
    from .scientific_intake import inspect_first_wall_scientific_intake_source_proposed
    return inspect_first_wall_scientific_intake_source_proposed(
        packet_raw, request_raw=request_raw, release_input_items=release_input_items,
        selected_profile_raw=selected_profile_raw, selected_schema_raw=selected_schema_raw,
        scientific_input_raw=scientific_input_raw)

__all__ = ["CurrentR3ScientificIntakeRefusal", "CurrentR3ScientificIntakeUnavailable",
           "consume_first_wall_scientific_packet", "replay_first_wall_scientific_packet_source",
           "scientific_intake_failure_custody"]