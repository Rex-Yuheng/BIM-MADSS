"""Thin local first-wall caller over one genuine installed owner.

Source successor only. Offline owning gates qualify installation, actor and
each scientific effect. Creates no Store, lease, provider, clock or Root birth.
No runtime Root or Control is contacted.
"""

from hashlib import sha256
import sys
from types import FunctionType, ModuleType
from ..local_entry import LocalInstallationScope, get_current_local_installation_scope_v1


_SOURCE_ROLES = ("request", "binding", "body")
_OPERATION_NAMES = ("prepare_first_wall", "start_first_wall", "read_first_wall_result")


class FirstWallApplicationUnavailable(RuntimeError):
    """Missing owning objects, Source binding, or a consumed/unknown lifecycle."""

    def __init__(self, code):
        self.code = code
        super().__init__(code)


class FirstWallLocalInputRefusal(ValueError):
    """Local request/input DATA failed its explicit pin; no authority is created."""

    def __init__(self, code):
        self.code = code
        super().__init__(code)


def _need(value, code):
    if not value:
        raise FirstWallApplicationUnavailable(code)


def _pin(raw, expected, label):
    if (type(raw) is not bytes or type(expected) is not str or
            len(expected) != 64 or any(c not in "0123456789abcdef" for c in expected)):
        raise FirstWallLocalInputRefusal("EXACT_LOCAL_BYTES_AND_SHA_REQUIRED:" + label)
    if sha256(raw).hexdigest() != expected:
        raise FirstWallLocalInputRefusal("LOCAL_INPUT_SHA_MISMATCH:" + label)


def _release_snapshot(raws, pins):
    if (type(raws) is not dict or type(pins) is not dict or
            any(type(key) is not str or not key for key in raws) or
            any(type(key) is not str or not key for key in pins) or
            set(raws) != set(pins)):
        raise FirstWallLocalInputRefusal("EXACT_RELEASE_INPUT_PIN_SET_REQUIRED")
    snapshot = dict(raws)
    pin_snapshot = dict(pins)
    for name, raw in snapshot.items():
        _pin(raw, pin_snapshot[name], "release:" + name)
    return snapshot


def _installed_scope():
    entry = sys.modules.get("mas_installed_product.local_entry")
    _need(type(entry) is ModuleType and
          entry.__dict__.get("LocalInstallationScope") is LocalInstallationScope and
          entry.__dict__.get("get_current_local_installation_scope_v1") is
              get_current_local_installation_scope_v1,
          "LOCAL_FIXED_ENTRY_NOT_ALREADY_INSTALLED")
    scope = get_current_local_installation_scope_v1()
    _need(type(scope) is LocalInstallationScope, "LOCAL_SCOPE_NOT_ALREADY_INSTALLED")
    scope.require_original_owner(scope.owner, scope.namespace)
    module, member_id, function = scope.require_original_business_export_v1(
        "c12", "bootstrap_original_first_wall_application")
    _need(module is sys.modules.get(__name__) and type(member_id) is str and
          function is bootstrap_original_first_wall_application,
          "LOCAL_GENUINE_INSTALLED_C12_SOURCE_REQUIRED")
    return entry, scope


def _held_export(scope, alias, name, *, container=None):
    _need(alias in _SOURCE_ROLES, "LOCAL_FINITE_C12_SOURCE_ROLE_REQUIRED")
    module, member_id, function = scope.require_original_business_export_v1(
        alias, name, container=container)
    _need(type(module) is ModuleType and type(member_id) is str and member_id and
          type(function) is FunctionType and function.__globals__ is vars(module),
          "LOCAL_ORIGINAL_HELD_SOURCE_EXPORT:" + name)
    return module, member_id, function


def _replay_export(scope, retained, alias, name, *, container=None):
    module, member_id, function = retained
    current = _held_export(scope, alias, name, container=container)
    _need(current[0] is module and current[1] == member_id and current[2] is function,
          "LOCAL_ORIGINAL_RETAINED_EXPORT_REPLACED:" + name)
    return function


class OriginalFirstWallApplicationCandidate:
    """Retains one original owner/namespace/BODY; not a qualification API."""

    def __init__(self):
        raise FirstWallApplicationUnavailable("USE_ORIGINAL_OWNED_BOOTSTRAP")

    def _same(self):
        _need(not self._close_requested, "ORIGINAL_APPLICATION_CLOSE_ALREADY_REQUESTED")
        if self._first_cause is not None:
            raise FirstWallApplicationUnavailable("ORIGINAL_APPLICATION_UNKNOWN_NO_RETRY") from self._first_cause
        _need(type(self._scope) is LocalInstallationScope and
              sys.modules.get("mas_installed_product.local_entry") is self._entry and
              self._scope.owner is self._owner and self._scope.namespace is self._namespace and
              self._scope.custody is self._custody and
              self._scope.original_business_source_members is self._members and
              self._scope.original_business_modules is self._modules and
              self._binding._scope is self._scope and self._binding._owner is self._owner and
              self._binding._namespace is self._namespace and
              self._body._original_binding is self._binding and
              type(self._body) is self._body_class,
              "LOCAL_ORIGINAL_APPLICATION_OBJECT_IDENTITY")
        self._scope.require_original_owner(self._owner, self._namespace)
        self._custody.replay()
        for name in _OPERATION_NAMES:
            _replay_export(self._scope, self._body_methods[name], "body", name,
                           container=self._body_class)

    def _request(self, raw, digest, *, read):
        _pin(raw, digest, "request")
        name = ("validate_first_wall_result_read_request_source" if read else
                "validate_first_wall_owner_request_source")
        validator = _replay_export(self._scope, self._validators[name], "request", name)
        value = validator(raw)
        canonical = _replay_export(self._scope, self._canonical_export, "request", "canonical")
        if canonical(value["scope"]) != self._expected_scope_raw:
            raise FirstWallLocalInputRefusal("EXACT_LOCAL_REQUEST_SCOPE_REQUIRED")

    def _invoke(self, name, request_raw, request_sha256, release_raws=None,
                release_pins=None):
        self._same()
        self._request(request_raw, request_sha256,
                      read=name == "read_first_wall_result")
        inputs = (None if name == "read_first_wall_result" else
                  _release_snapshot(release_raws, release_pins))
        function = self._body_methods[name][2]
        try:
            if inputs is None:
                return function(self._body, request_raw)
            return function(self._body, request_raw, exact_release_inputs=inputs)
        except BaseException as error:
            # Preserve the original exception. Unknown owning outcomes are never
            # refunded, retried or converted to a successful synthetic result.
            if self._first_cause is None:
                self._first_cause = error
            raise

    def prepare_first_wall(self, request_raw, *, request_sha256,
                           exact_release_inputs, release_input_sha256):
        return self._invoke("prepare_first_wall", request_raw, request_sha256,
                            exact_release_inputs, release_input_sha256)

    def start_first_wall(self, request_raw, *, request_sha256,
                         exact_release_inputs, release_input_sha256):
        return self._invoke("start_first_wall", request_raw, request_sha256,
                            exact_release_inputs, release_input_sha256)

    def read_first_wall_result(self, request_raw, *, request_sha256):
        # Fresh bootstrap + exact original READ lease is the restart seam.
        # No old BODY RAM, release inputs, ENV execution or SDK run is required.
        return self._invoke("read_first_wall_result", request_raw, request_sha256)

    def normal_close(self, *, original_first_cause=None):
        _need(not self._close_requested, "ORIGINAL_APPLICATION_CLOSE_ALREADY_REQUESTED")
        _need(original_first_cause is None or isinstance(original_first_cause, BaseException),
              "ORIGINAL_CLOSE_CAUSE_REQUIRED")
        _need(type(self._scope) is LocalInstallationScope and
              sys.modules.get("mas_installed_product.local_entry") is self._entry and
              vars(LocalInstallationScope).get("close_original_store_once") is
                  self._close_function and
              self._close_function.__globals__ is vars(self._entry),
              "LOCAL_ORIGINAL_CLOSE_SCOPE_SOURCE_REPLACED")
        self._scope._same(allow_closed=True)
        if self._first_cause is None:
            self._first_cause = original_first_cause
        elif original_first_cause is not None and original_first_cause is not self._first_cause:
            self._secondary_causes.append(original_first_cause)
        self._close_requested = True
        returned = self._close_function(self._scope, original_first_cause=self._first_cause)
        _need(returned is None, "LOCAL_ORIGINAL_CLOSE_NONE_OR_RAISE_REQUIRED")
        return None


    def read_first_wall_result_with_original_parent_member_v1(self, request_raw, *, request_sha256):
        """Opt-in original raw retention; no second READ or default-route change."""
        from types import MappingProxyType
        _need(type(self) is OriginalFirstWallApplicationCandidate,
              "LOCAL_ORIGINAL_APPLICATION_CLASS_REQUIRED")
        scope = vars(self).get("_scope")
        _need(type(scope) is LocalInstallationScope, "LOCAL_SCOPE_NOT_ALREADY_INSTALLED")
        module, member_id, function = scope.require_original_business_export_v1(
            "c12", "read_first_wall_result_with_original_parent_member_v1",
            container=OriginalFirstWallApplicationCandidate)
        _need(type(module) is ModuleType and module is sys.modules.get(__name__) and
              type(member_id) is str and member_id and type(function) is FunctionType and
              function is vars(OriginalFirstWallApplicationCandidate).get(
                  "read_first_wall_result_with_original_parent_member_v1") and
              function.__globals__ is vars(module),
              "LOCAL_GENUINE_INSTALLED_C12_ORIGINAL_PARENT_READ_REQUIRED")
        self._same()
        self._request(request_raw, request_sha256, read=True)
        retained = _held_export(scope, "body", "read_first_wall_result_with_original_parent_member_v1",
                                container=self._body_class)
        original_body_function = _replay_export(
            scope, retained, "body", "read_first_wall_result_with_original_parent_member_v1",
            container=self._body_class)
        try:
            returned = original_body_function(self._body, request_raw)
            _need(type(returned) is tuple and len(returned) == 3 and
                  type(returned[0]) is dict and type(returned[1]) is bytes and
                  type(returned[2]) is MappingProxyType,
                  "LOCAL_ORIGINAL_PARENT_READ_TUPLE_THREE_REQUIRED")
            return returned  # Preserve all three original object identities.
        except BaseException as error:
            if self._first_cause is None:
                self._first_cause = error
            raise
def bootstrap_original_first_wall_application(*, expected_scope_raw, expected_scope_sha256):
    """Get a thin caller over already installed and independently accepted owners.

    Explicit five-field scope DATA is bound to the genuine installed LocalScope.
    Creates no policy/grant, Store, lease or scientific consumer. Independently
    accepted local bootstrap and owning verifiers qualify effects separately.
    """
    _pin(expected_scope_raw, expected_scope_sha256, "expected_scope")
    entry, scope = _installed_scope()
    scope.custody.replay()
    _, _, parse = _held_export(scope, "request", "parse_raw")
    canonical_export = _held_export(scope, "request", "canonical")
    canonical = canonical_export[2]
    _, _, validate_scope = _held_export(scope, "request", "validate_scope_source")
    value = validate_scope(parse(expected_scope_raw))
    if canonical(value) != expected_scope_raw or value != dict(scope.expected_c12_scope):
        raise FirstWallLocalInputRefusal("CANONICAL_LOCAL_SCOPE_BYTES_REQUIRED")
    binding_export = _held_export(scope, "binding", "_construct_original_first_wall_binding")
    binding = binding_export[2](scope)  # Same installed genuine LocalScope.
    body_export = _held_export(scope, "body", "_construct_first_wall_body_after_held_prelaunch")
    body = body_export[2](binding)
    body_class = body_export[0].__dict__.get("_FirstWallOwnerBranchBody")
    _need(type(body_class) is type and type(body) is body_class,
          "ORIGINAL_BODY_CONSTRUCTOR_RESULT")
    application = object.__new__(OriginalFirstWallApplicationCandidate)
    application._entry, application._scope = entry, scope
    application._owner, application._namespace = scope.owner, scope.namespace
    application._custody = scope.custody
    application._members, application._modules = (scope.original_business_source_members,
                                                 scope.original_business_modules)
    application._binding, application._body, application._body_class = binding, body, body_class
    application._body_methods = {name: _held_export(scope, "body", name, container=body_class)
                                 for name in _OPERATION_NAMES}
    application._validators = {name: _held_export(scope, "request", name)
                               for name in ("validate_first_wall_owner_request_source",
                                            "validate_first_wall_result_read_request_source")}
    application._close_function = LocalInstallationScope.close_original_store_once
    _need(type(application._close_function) is FunctionType and
          application._close_function.__globals__ is vars(entry),
          "LOCAL_GENUINE_SCOPE_CLOSE_FUNCTION")
    application._canonical_export = canonical_export
    application._expected_scope_raw = expected_scope_raw
    application._first_cause, application._secondary_causes = None, []
    application._close_requested = False
    application._same()
    return application
