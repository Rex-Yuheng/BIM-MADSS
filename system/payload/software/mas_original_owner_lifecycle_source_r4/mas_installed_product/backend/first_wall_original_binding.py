"""Fixed local first-wall binding over one genuine installed LocalScope.

Source successor only. Does not create a Store, lease, evidence or result.
Installation, actor and affected scientific qualification remain owning gates.
"""
import sys
import types
import weakref
from ..local_entry import LocalInstallationScope, _need

LOCAL_MUTABLE_STATE_NAMES = ("_BINDINGS",)
_BINDINGS = weakref.WeakKeyDictionary()


class _OriginalFirstWallBinding:
    def __init__(self, scope):
        caller = sys._getframe(1)
        _need(caller.f_code is _construct_original_first_wall_binding.__code__ and
              caller.f_globals is globals(),
              "LOCAL_FIXED_BINDING_CONSTRUCTION_REQUIRED")
        _need(type(scope) is LocalInstallationScope, "LOCAL_ORIGINAL_PHASE_SCOPE_SHAPE")
        scope.require_original_owner(scope.owner, scope.namespace)
        self._scope = scope
        self._owner, self._namespace = scope.owner, scope.namespace
        self._custody = scope.custody
        self._members = scope.original_business_source_members
        self._modules = scope.original_business_modules
        _BINDINGS[self] = (scope, self._owner, self._namespace, self._custody,
                           self._members, self._modules)

    def _same_scope(self):
        _need(type(self) is _OriginalFirstWallBinding,
              "LOCAL_GENUINE_BINDING_CLASS_REQUIRED")
        original = _BINDINGS.get(self)
        _need(original is not None and original[0] is self._scope and
              original[1] is self._owner and original[2] is self._namespace and
              original[3] is self._custody and original[4] is self._members and
              original[5] is self._modules, "LOCAL_GENUINE_BINDING_CONSTRUCTOR_INSTANCE")
        scope = self._scope
        _need(type(scope) is LocalInstallationScope and
              scope.custody is self._custody and
              scope.original_business_source_members is self._members and
              scope.original_business_modules is self._modules,
              "LOCAL_ORIGINAL_PHASE_SCOPE_REPLACED")
        scope.require_original_owner(self._owner, self._namespace)
        self._custody.replay()
        return scope

    def enter_first_wall_original_boundary(self, request_raw, *, exact_release_inputs, phase):
        _need(type(request_raw) is bytes and type(exact_release_inputs) is dict and
              all(type(key) is str and key and type(raw) is bytes
                  for key, raw in exact_release_inputs.items()) and
              type(phase) is str and phase in
                  ("PREPARE", "EXPLICIT_START", "READ_ONLY_RESULT"),
              "LOCAL_ORIGINAL_PHASE_BOUNDARY_DATA")
        # The real local boundary enters/settles the same installed lease.
        # No extra lease, Root getter or second settlement is introduced.
        return self._same_scope().enter_original_boundary(
            request_raw, exact_release_inputs=exact_release_inputs, phase=phase)

    def current_original_phase_lease(self):
        return self._same_scope().current_original_first_wall_lease()

    def resolve_original_first_wall_ports(self, request_raw, *, exact_release_inputs):
        scope = self._same_scope()
        lease = scope.current_original_first_wall_lease()
        held_request, held_items, packet = lease._original_business_inputs()
        _need(type(request_raw) is bytes and request_raw == held_request and
              type(packet) is bytes, "LOCAL_ORIGINAL_REQUEST_PACKET_RAW_JOIN")
        _need(type(exact_release_inputs) is dict and
              set(exact_release_inputs) == {key for key, raw in held_items} and
              all(type(exact_release_inputs[key]) is bytes and
                  exact_release_inputs[key] == raw for key, raw in held_items),
              "LOCAL_ORIGINAL_RELEASE_DATA_JOIN")
        return scope.original_first_wall_phase_ports(), packet

    def _fixed_source_export(self, alias, name):
        module, member_id, function = self._same_scope().require_original_business_export_v1(
            alias, name)
        _need(type(module) is types.ModuleType and type(member_id) is str and
              member_id and type(function) is types.FunctionType and
              function.__globals__ is vars(module),
              "LOCAL_ORIGINAL_FIXED_BUSINESS_EXPORT")
        return function

    def consume_original_scientific_packet(self, request_raw, *, exact_release_inputs):
        scope = self._same_scope()
        lease = scope.current_original_first_wall_lease()
        _need(lease.phase in ("PREPARE", "EXPLICIT_START"),
              "LOCAL_SCIENTIFIC_INPUT_PHASE_REQUIRED")
        held_request, held_items, packet_raw = lease._original_business_inputs()
        _need(type(request_raw) is bytes and request_raw == held_request and
              type(packet_raw) is bytes and type(exact_release_inputs) is dict and
              set(exact_release_inputs) == {key for key, raw in held_items} and
              all(type(exact_release_inputs[key]) is bytes and
                  exact_release_inputs[key] == raw for key, raw in held_items),
              "LOCAL_EXACT_ORIGINAL_SCIENTIFIC_INPUT_TUPLE")
        consume = self._fixed_source_export(
            "consumer", "consume_first_wall_scientific_packet")
        # This is the production export. Its missing scientific integration
        # remains typed unavailable; a Source DATA replay cannot substitute.
        return consume(packet_raw, request_raw=held_request, release_input_items=held_items)

    def validate_original_request_scope(self, scope_data):
        scope = self._same_scope()
        lease = scope.current_original_first_wall_lease()
        expected = scope.expected_c12_scope
        keys = ("case_id", "mode_session_id", "component_id", "mode_id", "path_id")
        _need(type(scope_data) is dict and set(scope_data) == set(keys) and
              scope_data == dict(expected) and
              all(scope_data[key] == lease.profile["binding"][key] for key in keys),
              "LOCAL_ORIGINAL_REQUEST_SCOPE_FIVE_JOIN")
        return None

    def validate_original_read_packet(self, request_raw):
        scope = self._same_scope()
        lease = scope.current_original_first_wall_lease()
        _need(lease.phase == "READ_ONLY_RESULT", "LOCAL_ORIGINAL_READ_PHASE_REQUIRED")
        held_request, held_items, packet_raw = lease._original_business_inputs()
        _need(type(request_raw) is bytes and type(packet_raw) is bytes and
              held_request == request_raw and held_items == (),
              "LOCAL_READ_PACKET_WITHOUT_CAPTURE_OR_RELEASE")
        validate = self._fixed_source_export(
            "request", "validate_first_wall_persisted_result_read_packet_source")
        binding = lease.profile["binding"]
        value = validate(packet_raw, request_raw=held_request,
            expected_store_id=binding["store_id"],
            expected_namespace_id=binding["namespace_id"])
        self.validate_original_request_scope(value["scope"])
        return value


def _construct_original_first_wall_binding(scope):
    _need(type(scope) is LocalInstallationScope, "LOCAL_ORIGINAL_BINDING_SCOPE_REQUIRED")
    module, member_id, caller_function = scope.require_original_business_export_v1(
        "c12", "bootstrap_original_first_wall_application")
    caller = sys._getframe(1)
    _need(type(module) is types.ModuleType and type(member_id) is str and
          type(caller_function) is types.FunctionType and
          caller.f_code is caller_function.__code__ and caller.f_globals is vars(module) and
          caller.f_locals.get("scope") is scope, "LOCAL_FIXED_C12_BINDING_CALLER_REQUIRED")
    scope.require_original_owner(scope.owner, scope.namespace)
    return _OriginalFirstWallBinding(scope)
