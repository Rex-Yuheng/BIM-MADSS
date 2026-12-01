"""MAS local first-wall effect boundary; SOURCE_PROPOSED.

A genuine installed entry owns the original lease, its acquire/CAS/settlement
methods and the local authentication Source. This boundary constructs no Store,
provider, lease, head, grant or quantity. It never acquires a second lease or
settles a phase twice. Missing accepted local qualification remains an explicit typed refusal.
"""
import sys
import types
import weakref
from dataclasses import dataclass
from . import local_application_authentication_r2 as local_application_authentication
from . import local_original_phase_inputs as inputs

_BOUNDARIES = weakref.WeakKeyDictionary()
BUSINESS_PHASES = ("PREPARE", "EXPLICIT_START", "READ_ONLY_RESULT")

@dataclass
class _BoundaryState:
    scope: object
    lease: object
    association: object
    owner: object
    namespace: object
    db: object
    mutex: object
    custody: object
    acquire_function: object
    acquire_code: object
    settle_function: object
    settle_code: object
    enter_consumed: bool = False
    exit_consumed: bool = False
    acquire_entered: bool = False
    acquire_returned: bool = False
    settlement_entered: bool = False
    settlement_returned: bool = False
    ingress_entered: bool = False
    ingress_returned: bool = False
    first: object = None
    secondary: tuple = ()

def _retain(state, error):
    if error is None:
        return
    inputs._need(isinstance(error, BaseException), "LOCAL_ORIGINAL_EXCEPTION_REQUIRED")
    if state.first is None:
        state.first = error
    elif error is not state.first and not any(error is old for old in state.secondary):
        state.secondary += (error,)

def _lease_method(lease, name):
    # Actual class and its held Source are authenticated by the fixed local
    # qualifier, never by a public setter, callback or method-name observation.
    function = vars(type(lease)).get(name)
    inputs._need(type(function) is types.FunctionType and
                 function.__closure__ is None and
                 sys.modules.get(function.__module__) is not None and
                 function.__globals__ is vars(sys.modules[function.__module__]),
                 "LOCAL_ORIGINAL_LEASE_SOURCE_METHOD_REQUIRED:" + name)
    return function, function.__code__

def _same(state):
    inputs._same_resources(state.scope, state.lease, state.owner, state.namespace,
                           state.db, state.mutex)
    for name, function, code in (
            ("acquire_once", state.acquire_function, state.acquire_code),
            ("settle_original_action_once", state.settle_function, state.settle_code)):
        inputs._need(vars(type(state.lease)).get(name) is function and
                     function.__code__ is code,
                     "LOCAL_RETAINED_LEASE_METHOD_CODE_DRIFT:" + name)
    inputs._need(state.association is inputs._ASSOCIATIONS.get(state.scope) and
                 state.association.lease is state.lease,
                 "LOCAL_BOUNDARY_SAME_ORIGINAL_INPUT_ASSOCIATION")
    state.custody.replay()

def _authenticate_cleanup(state):
    function = inputs._fixed_local_export(
        state.scope, state.custody, local_application_authentication,
        "validate_local_application_cleanup_v1")
    result = function(original_scope=state.scope, original_lease=state.lease,
                      original_first_cause=state.first, original_custody=state.custody)
    inputs._need(result is None, "LOCAL_CLEANUP_AUTHENTICATION_NONE_OR_ORIGINAL_RAISE")
    return None

def _record_scope_error(state, error):
    # The actual installed Scope implementation owns this method. Qualification
    # above includes its exact class/Source and all resource identities.
    try:
        result = state.scope.retain_failure(error)
        inputs._need(result is None, "LOCAL_SCOPE_RETAIN_FAILURE_NONE_OR_RAISE")
    except BaseException as recording_error:
        _retain(state, recording_error)

def _enter_ingress(state):
    values = vars(state.scope)
    inputs._need(values.get("local_ingress_state") == "RUNNING",
                 "LOCAL_BUSINESS_INGRESS_PAUSED_DRAINED_OR_NOT_DELIVERED")
    count = values.get("business_ingress_inflight")
    inputs._need(type(count) is int and count >= 0,
                 "LOCAL_ORIGINAL_INGRESS_COUNTER_UNOBSERVED")
    state.scope.business_ingress_inflight = count + 1
    state.ingress_entered = True

def _return_ingress(state):
    if not state.ingress_entered or state.ingress_returned:
        return
    count = vars(state.scope).get("business_ingress_inflight")
    inputs._need(type(count) is int and count > 0,
                 "LOCAL_ORIGINAL_INGRESS_COUNTER_DRIFT")
    state.scope.business_ingress_inflight = count - 1
    state.ingress_returned = True
    # Returning an ingress counter is not proof of native/lease settlement.
    # The same owner must still inspect actual lock/hold/operations resources.

def _settle_once(state):
    inputs._need(not state.settlement_entered, "LOCAL_BOUNDARY_SETTLEMENT_ONCE")
    _authenticate_cleanup(state)
    _same(state)
    state.settlement_entered = True
    result = state.settle_function(state.lease, first_cause=state.first)
    inputs._need(result is None, "LOCAL_ORIGINAL_SETTLEMENT_NONE_OR_ORIGINAL_RAISE")
    state.settlement_returned = True
    return None

class _LocalEffectBoundary:
    __slots__ = ("__weakref__",)

    def __enter__(self):
        state = _BOUNDARIES[self]
        inputs._need(not state.enter_consumed and not state.exit_consumed,
                     "LOCAL_BOUNDARY_ENTER_ONCE")
        state.enter_consumed = True
        try:
            inputs._authorize(state.scope, state.lease, state.custody,
                              "ENTER_LOCAL_FIRST_WALL_BOUNDARY")
            _same(state)
            _enter_ingress(state)
            # The same installed lease owns all original intent/CAS and native
            # resources. It must not already have entered an earlier boundary.
            values = vars(state.lease)
            inputs._need(values.get("enter_consumed") is False and
                         values.get("settle_consumed") is False and
                         values.get("lock_owned") is False,
                         "LOCAL_BOUNDARY_ORIGINAL_LEASE_ACQUIRE_ONCE")
            state.acquire_entered = True
            returned = state.acquire_function(state.lease)
            inputs._need(returned is state.lease, "LOCAL_ORIGINAL_ACQUIRE_SAME_LEASE_OR_ORIGINAL_RAISE")
            state.acquire_returned = True
            inputs._association(state.scope, state.association.phase,
                                "REPLAY_LOCAL_BOUNDARY_INPUTS")
            _same(state)
            return None  # Original Binding02 boundary ABI.
        except BaseException as original_error:
            _retain(state, original_error)
            _record_scope_error(state, original_error)
            if state.acquire_entered:
                try:
                    _settle_once(state)
                except BaseException as cleanup_error:
                    _retain(state, cleanup_error)
            try:
                _return_ingress(state)
            except BaseException as cleanup_error:
                _retain(state, cleanup_error)
            raise state.first

    def __exit__(self, kind, error, traceback):
        state = _BOUNDARIES[self]
        inputs._need(state.enter_consumed and state.acquire_returned and
                     not state.exit_consumed, "LOCAL_BOUNDARY_EXIT_ONCE")
        state.exit_consumed = True
        if error is not None:
            _retain(state, error)
            _record_scope_error(state, error)
        try:
            _settle_once(state)
        except BaseException as cleanup_error:
            _retain(state, cleanup_error)
            _record_scope_error(state, cleanup_error)
        finally:
            try:
                _return_ingress(state)
            except BaseException as cleanup_error:
                _retain(state, cleanup_error)
        if state.first is not None:
            raise state.first
        return False

    def failure_custody(self):
        state = _BOUNDARIES[self]
        # Detached observations only; original exception objects retain identity.
        # No mutable lease/Scope/Store/resource controls escape through this view.
        return {"first_original_cause": state.first,
                "secondary_original_causes": state.secondary,
                "enter_consumed": state.enter_consumed,
                "exit_consumed": state.exit_consumed,
                "acquire_entered": state.acquire_entered,
                "acquire_returned": state.acquire_returned,
                "settlement_entered": state.settlement_entered,
                "settlement_returned": state.settlement_returned,
                "ingress_entered": state.ingress_entered,
                "ingress_returned": state.ingress_returned,
                "physical_resources_returned": "NOT_OBSERVED_BY_THIS_VIEW",
                "Store_closed_by_this_boundary": False,
                "scientific_ready": False, "release_admitted": False,
                "current_activation": False, "new_machine_input_allowed": False}

def hold_local_first_wall_effect_boundary_v1(request_raw, *, original_scope,
                                             exact_release_inputs, phase):
    inputs._need(type(phase) is str and phase in BUSINESS_PHASES,
                 "LOCAL_BUSINESS_PHASE_REQUIRED")
    value = inputs._association(original_scope, phase, "CONSTRUCT_LOCAL_BOUNDARY",
                                require_active=False)
    inputs._fixed_local_export(original_scope, value.custody,
                              sys.modules[__name__],
                              "hold_local_first_wall_effect_boundary_v1")
    held_request, held_items, packet_raw = value.business
    inputs._need(type(request_raw) is bytes and request_raw is held_request and
                 type(exact_release_inputs) is dict and
                 set(exact_release_inputs) == {key for key, raw in held_items} and
                 all(exact_release_inputs[key] is raw for key, raw in held_items),
                 "LOCAL_BOUNDARY_ORIGINAL_REQUEST_AND_ITEMS_IDENTITY")
    acquire, acquire_code = _lease_method(value.lease, "acquire_once")
    settle, settle_code = _lease_method(value.lease, "settle_original_action_once")
    boundary = _LocalEffectBoundary()
    _BOUNDARIES[boundary] = _BoundaryState(
        original_scope, value.lease, value, value.owner, value.namespace,
        value.db, value.mutex, value.custody, acquire, acquire_code, settle, settle_code)
    return boundary

__all__ = ["hold_local_first_wall_effect_boundary_v1"]
