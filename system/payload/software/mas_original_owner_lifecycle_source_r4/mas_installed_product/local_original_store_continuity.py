"""Borrowed original Store continuity mechanics; SOURCE_PROPOSED, NOT installed.

Retains actual objects; never invokes Store.__init__, opens a connection, creates
DDL, changes a None production policy, reconstructs a class, or grants authority.
Preparation is a read-only mechanical observation, not owner acquisition.
Adoption requires the fixed MAS owning verifier plus a genuine owning Source
export that independently accepts actual live acquisition and unique closer.
That existing-owner export/grammar and original privateUUID selection are not
currently delivered. Neither a borrow nor Source pins can replace them.
"""
import hashlib
import sys
import types
from . import installed_package_closure as catalog
from . import local_owning_acceptance_verifier as owning_verifier
from . import local_entry as entry

__all__ = ("OriginalStoreContinuityRefusal", "OriginalStoreContinuityUnavailable",
    "OriginalStoreContinuityBorrow", "prepare_original_store_continuity_v1",
    "adopt_original_store_continuity_v1", "original_store_continuity_failure_v1")
LOCAL_MUTABLE_STATE_NAMES = ("_BORROWS", "_FAILURES")
_BORROWS = {}
_FAILURES = {}
_MODULE_NAMES = types.MappingProxyType({
    "continuity": "mas_installed_product.local_original_store_continuity",
    "entry": "mas_installed_product.local_entry",
    "verifier": "mas_installed_product.local_owning_acceptance_verifier",
    "application": "mas_installed_product.backend.application",
    "namespace": "mas_installed_product.backend.reviewed_material_store"})
_SCOPE5 = frozenset(("case_id", "mode_session_id", "component_id", "mode_id", "path_id"))
_RESOURCE_FIELDS = ("owner", "namespace", "db", "mutex", "owner_lock",
    "path", "close_ledger", "production_policy")
_VERIFICATION_NAME = "OriginalExistingStoreContinuityVerification"
_VERIFY_NAME = "verify_original_existing_store_continuity_v1"
_FACTORY_NAME = "create_local_installed_store_scope_v1"
_NO_GRANTS = types.MappingProxyType({"installation_qualified": False,
    "actor_qualified": False, "scientific_ready": False, "release_admitted": False,
    "current_activated": False, "new_Store_created": False,
    "owner_acquisition_proven_by_preparation": False})

class OriginalStoreContinuityRefusal(ValueError):
    def __init__(self, code):
        self.code = code
        super().__init__(code)

class OriginalStoreContinuityUnavailable(RuntimeError):
    def __init__(self, code):
        self.code = code
        super().__init__(code)

def _need(condition, code):
    if not condition:
        raise OriginalStoreContinuityRefusal(code)

def _missing(condition, code):
    if not condition:
        raise OriginalStoreContinuityUnavailable(code)

def _closed(value, fields, code):
    _need(type(value) is types.MappingProxyType and
        all(type(key) is str for key in value) and set(value) == set(fields), code)
    return value

def _scope(value):
    _closed(value, _SCOPE5, "CONTINUITY_ORIGINAL_SCOPE5_REQUIRED")
    _need(all(type(item) is str and item for item in value.values()) and
        value["mode_id"] == "material_mode" and value["path_id"] == "Path_A",
        "CONTINUITY_SCOPE5_LITERAL_REQUIRED")
    return value

def _ref(ref):
    _closed(ref, ("member_id", "bytes", "sha256"), "CONTINUITY_ORIGINAL_MEMBER_REF")
    _need(type(ref["member_id"]) is str and ref["member_id"] and
        type(ref["bytes"]) is int and ref["bytes"] > 0 and
        type(ref["sha256"]) is str and len(ref["sha256"]) == 64 and
        all(char in "0123456789abcdef" for char in ref["sha256"]),
        "CONTINUITY_ORIGINAL_MEMBER_REF_PRIMITIVES")
    return (ref["member_id"], ref["bytes"], ref["sha256"])

def _module(alias, module):
    _need(type(alias) is str and alias in _MODULE_NAMES, "CONTINUITY_FIXED_ALIAS")
    _missing(type(module) is types.ModuleType, "CONTINUITY_ORIGINAL_MODULE_NOT_DELIVERED:" + alias)
    name = vars(module).get("__name__")
    _need(type(name) is str and name == _MODULE_NAMES[alias] and
        sys.modules.get(name) is module, "CONTINUITY_GENUINE_FIXED_MODULE:" + alias)
    return module

def _source_exports(custody, member_id, module):
    # The genuine fixed loader retains/authenticates this catalog/physical Source
    # delegate window before entering this leaf. A first observation is not that
    # authentication. No alternate registry/Source loader is created here.
    _need(type(member_id) is str and member_id, "CONTINUITY_FIXED_SOURCE_MEMBER")
    guard = vars(catalog).get("assert_installed_source_exports")
    _need(type(guard) is types.FunctionType and guard.__globals__ is vars(catalog),
        "CONTINUITY_ORIGINAL_CATALOG_GUARD_REQUIRED")
    rows = guard(custody=custody, member_id=member_id, module=module)
    _need(type(rows) is tuple and all(type(row) is tuple and len(row) == 2 and
        type(row[0]) is str for row in rows), "CONTINUITY_ORIGINAL_EXPORT_TUPLE")
    return dict(rows)

def _sources(state):
    modules, members, custody = state["modules"], state["members"], state["custody"]
    for alias in _MODULE_NAMES:
        module = _module(alias, modules[alias])
        exports = _source_exports(custody, members[alias], module)
        if alias == "continuity":
            _need(exports.get("OriginalStoreContinuityBorrow") is OriginalStoreContinuityBorrow and
                exports.get("prepare_original_store_continuity_v1") is prepare_original_store_continuity_v1 and
                exports.get("adopt_original_store_continuity_v1") is adopt_original_store_continuity_v1,
                "CONTINUITY_SAME_ORIGINAL_LEAF_EXPORTS")
        if alias in ("application", "namespace"):
            class_name = "Store" if alias == "application" else "ReviewedMaterialStore"
            cls = exports.get(class_name)
            _need(type(cls) is type, "CONTINUITY_GENUINE_FIXED_CLASS")
            retained = state["classes"].get(alias)
            if retained is None:
                state["classes"][alias] = cls
            else:
                _need(cls is retained, "CONTINUITY_CLASS_ORIGIN_DRIFT")
    _need(modules["entry"] is entry and modules["verifier"] is owning_verifier,
        "CONTINUITY_ORIGINAL_IMPORTED_SOURCE_OBJECTS")
    _module("continuity", sys.modules.get(__name__))
    return None

def _original_pair(state, ref, raw):
    member_id, count, sha = _ref(ref)
    _missing(type(raw) is bytes and bool(raw), "CONTINUITY_ORIGINAL_RAW_NOT_DELIVERED")
    _need(len(raw) == count and hashlib.sha256(raw).hexdigest() == sha and
        state["custody"].member_raw(member_id) is raw, "CONTINUITY_ORIGINAL_RAW_IDENTITY")
    return None

def _original_exception(error):
    # Actual type MRO, without supplied __class__, hash, eq or getters.
    return any(base is BaseException for base in
        type.__getattribute__(type(error), "__mro__"))

def _retained_error(state, error):
    _need(_original_exception(error), "CONTINUITY_ORIGINAL_EXCEPTION_REQUIRED")
    if state["first"] is None:
        state["first"] = error
    elif error is not state["first"]:
        state["secondary"].append(error)

def _failure(state):
    if state["first"] is not None:
        _FAILURES[id(state["first"])] = (state["first"],
            tuple(state["secondary"]))
    return state["first"]

def original_store_continuity_failure_v1(original_error):
    _need(_original_exception(original_error), "CONTINUITY_ORIGINAL_EXCEPTION_REQUIRED")
    row = _FAILURES.get(id(original_error))
    if row is None or row[0] is not original_error:
        return None
    return {"first": row[0], "secondary": row[1]}

def _state(value):
    # Exact class before lookup; id()/is avoid caller __hash__ and __eq__.
    _need(type(value) is OriginalStoreContinuityBorrow, "CONTINUITY_GENUINE_BORROW_CLASS")
    row = _BORROWS.get(id(value))
    _need(type(row) is tuple and len(row) == 2 and row[0] is value,
        "CONTINUITY_ORIGINAL_FACTORY_ASSOCIATION")
    return row[1]

def _resources(state, *, allow_closed=False):
    _sources(state)
    resources = state["resources"]
    owner, namespace, db, mutex, lock, path, ledger, policy = resources
    _missing(type(owner) is state["classes"]["application"] and
        type(namespace) is state["classes"]["namespace"],
        "CONTINUITY_ORIGINAL_OWNER_CLASS_NOT_SELECTED")
    owner_values, namespace_values = vars(owner), vars(namespace)
    _need(namespace_values.get("owner") is owner and
        owner_values.get("_reviewed_material_namespace") is namespace and
        owner_values.get("_mutex") is mutex and owner_values.get("path") is path and
        owner_values.get("_production_custody") is policy and
        owner_values.get("_owned_resource_closes") is ledger,
        "CONTINUITY_ORIGINAL_OWNER_RESOURCE_GRAPH_DRIFT")
    _need(type(ledger) is list and len(ledger) == 2 and
        all(type(row) is dict and all(type(key) is str for key in row) and
            set(row) == {"resource", "enter_consumed", "returned", "unknown", "error"}
            for row in ledger), "CONTINUITY_ORIGINAL_CLOSE_LEDGER_SHAPE")
    _need(ledger[0] is state["ledger_rows"][0] and ledger[1] is state["ledger_rows"][1] and
        ledger[0]["resource"] is db and ledger[1]["resource"] is lock,
        "CONTINUITY_ORIGINAL_DB_LOCK_CLOSE_ROWS")
    if allow_closed:
        _need((owner_values.get("_db") is db and owner_values.get("_lock") is lock) or
            (owner_values.get("_db") is None and owner_values.get("_lock") is None),
            "CONTINUITY_ORIGINAL_RESOURCE_REPLACEMENT")
    else:
        _need(owner_values.get("_db") is db and owner_values.get("_lock") is lock and
            owner_values.get("_close_consumed") is False and
            owner_values.get("_close_returned") is False and
            owner_values.get("_close_unknown") is False and
            all(row["enter_consumed"] is False and row["returned"] is False and
                row["unknown"] is False and row["error"] is None for row in ledger),
            "CONTINUITY_ORIGINAL_RESOURCES_NOT_OPEN")
    _missing(db is not None and mutex is not None and lock is not None and path is not None,
        "CONTINUITY_ACTUAL_OWNER_RESOURCES_NOT_DELIVERED")
    for ref, raw in state["original_rows"]:
        _original_pair(state, ref, raw)
    state["custody"].replay()
    return None

def _fixed_function(state, alias, name):
    _sources(state)
    exports = _source_exports(state["custody"], state["members"][alias], state["modules"][alias])
    fn = exports.get(name)
    _missing(type(fn) is types.FunctionType,
        "CONTINUITY_OWNING_VERIFIER_SOURCE_EXPORT_NOT_IMPLEMENTED:" + name)
    _need(fn.__globals__ is vars(state["modules"][alias]) and
        type(fn.__name__) is str and fn.__name__ == name,
        "CONTINUITY_FIXED_OWNING_FUNCTION_SOURCE")
    return fn

def _fixed_opaque_method(state, name):
    _sources(state)
    opaque = state["verification"]
    exports = _source_exports(state["custody"], state["members"]["verifier"],
        state["modules"]["verifier"])
    cls = exports.get(_VERIFICATION_NAME)
    _missing(type(cls) is type, "CONTINUITY_OWNING_OPAQUE_SOURCE_NOT_IMPLEMENTED")
    _missing(type(opaque) is cls, "CONTINUITY_ACCEPTED_ORIGINAL_VERIFICATION_NOT_DELIVERED")
    fn = vars(cls).get(name)
    _missing(type(fn) is types.FunctionType,
        "CONTINUITY_OWNING_VERIFICATION_METHOD_NOT_IMPLEMENTED:" + name)
    _need(fn.__globals__ is vars(state["modules"]["verifier"]) and
        type(fn.__name__) is str and fn.__name__ == name,
        "CONTINUITY_GENUINE_OWNING_METHOD_SOURCE")
    return fn

def _consume_original_verifier_failure(state, original_error):
    # This is observation of the same failing hop, not another effect/replay.
    # Source lookup failure occurs after the original error and remains secondary.
    if state["first"] is None or (original_error is not state["first"] and
            not any(original_error is item for item in state["secondary"])):
        _retained_error(state, original_error)
    try:
        getter = _fixed_function(state, "verifier", "qualification_failure_custody")
        observed = getter(original_error)
        _need(observed is None or type(observed) is dict and
            observed.get("first") is original_error and
            type(observed.get("secondary")) is tuple and
            all(_original_exception(error) for error in observed["secondary"]),
            "CONTINUITY_SAME_ORIGINAL_VERIFIER_FAILURE")
        if observed is not None:
            for error in observed["secondary"]:
                if error is not state["first"] and not any(
                        error is item for item in state["secondary"]):
                    _retained_error(state, error)
    except BaseException as diagnostic:
        if diagnostic is not state["first"] and not any(
                diagnostic is item for item in state["secondary"]):
            _retained_error(state, diagnostic)
    _failure(state)
    return None

def _qualification(state, name, **extra):
    method = _fixed_opaque_method(state, name)
    try:
        returned = method(state["verification"], original_borrow=state["borrow"],
            original_owner_resources=state["resources"], original_scope5=state["scope5"],
            original_custody=state["custody"], original_owner_acquisition_ref=state["original_rows"][0][0],
            original_owner_acquisition_raw=state["original_rows"][0][1],
            original_accepted_continuity_ref=state["original_rows"][1][0],
            original_accepted_continuity_raw=state["original_rows"][1][1], **extra)
        _need(returned is None, "CONTINUITY_OWNING_NONE_OR_ORIGINAL_RAISE")
    except BaseException as original_error:
        _consume_original_verifier_failure(state, original_error)
        raise
    return None

def _factory_frame(state):
    fn = _fixed_function(state, "entry", _FACTORY_NAME)
    frame = sys._getframe(2)
    _need(type(frame) is types.FrameType and frame.f_code is fn.__code__ and
        frame.f_globals is vars(state["modules"]["entry"]),
        "CONTINUITY_ACTUAL_FIXED_ENTRY_FACTORY_FRAME")
    return None

class OriginalStoreContinuityBorrow:
    __slots__ = ("__weakref__",)
    def __new__(cls):
        _need(cls is OriginalStoreContinuityBorrow and
            sys._getframe(1).f_code is prepare_original_store_continuity_v1.__code__ and
            sys._getframe(1).f_globals is globals(), "CONTINUITY_FIXED_PREPARATION_FACTORY")
        return object.__new__(cls)

    def replay_original_v1(self):
        state = _state(self)
        _resources(state, allow_closed=state["close_returned"])
        return None

    def assert_original_adopted_binding_v1(self):
        state = _state(self)
        _missing(state["adopted"], "CONTINUITY_ACTUAL_FIXED_VERIFICATION_NOT_RETURNED")
        _resources(state)
        _qualification(state, "assert_original_binding_v1")
        return None

    def assert_original_live_owner_binding_v1(self):
        state = _state(self)
        _resources(state)
        # Proposed exact owner export: still NI on the current/legacy Store.
        # It must independently bind actual acquisition and exclusive closer;
        # raw shape, this borrow and a caller flag are never that acceptance.
        function = _fixed_function(state, "application",
            "assert_original_live_store_continuity_binding_v1")
        first, secondary = None, []
        try:
            returned = function(original_owner_resources=state["resources"],
                original_custody=state["custody"], original_scope5=state["scope5"],
                original_owner_acquisition_ref=state["original_rows"][0][0],
                original_owner_acquisition_raw=state["original_rows"][0][1],
                original_accepted_continuity_ref=state["original_rows"][1][0],
                original_accepted_continuity_raw=state["original_rows"][1][1])
            _need(returned is None, "CONTINUITY_LIVE_OWNER_BINDING_NONE_OR_ORIGINAL_RAISE")
        except BaseException as error:
            first = error
        finally:
            try:
                _resources(state)
            except BaseException as error:
                if first is None:
                    first = error
                elif error is not first:
                    secondary.append(error)
        if first is not None:
            _retained_error(state, first)
            for error in secondary:
                _retained_error(state, error)
            _failure(state)
            raise first
        return None

    def original_resources_source_data_v1(self):
        state = _state(self)
        _resources(state)
        # Same tuple and all original objects; no mutable parsed qualification.
        return state["resources"]

    def bind_original_scope_v1(self, *, original_scope):
        state = _state(self)
        _factory_frame(state)
        self.assert_original_adopted_binding_v1()
        _resources(state)
        scope_cls = _source_exports(state["custody"], state["members"]["entry"],
            state["modules"]["entry"]).get("LocalInstallationScope")
        _need(type(scope_cls) is type and type(original_scope) is scope_cls,
            "CONTINUITY_GENUINE_ORIGINAL_SCOPE_CLASS")
        _need(state["scope"] is None, "CONTINUITY_SCOPE_BIND_ONCE")
        values = vars(original_scope)
        _need(values.get("original_store") is state["resources"][0] and
            values.get("original_store_namespace") is state["resources"][1] and
            values.get("db") is state["resources"][2] and
            values.get("mutex") is state["resources"][3] and
            values.get("custody") is state["custody"] and
            values.get("expected_c12_scope") is state["scope5"],
            "CONTINUITY_SAME_SCOPE_RESOURCE_GRAPH")
        _qualification(state, "bind_original_scope_v1", original_scope=original_scope)
        state["scope"] = original_scope
        return None

    def close_original_owner_once_v1(self, *, original_first_cause=None):
        state = _state(self)
        if original_first_cause is not None:
            _retained_error(state, original_first_cause)
        if state["close_consumed"]:
            first = _failure(state)
            if first is not None:
                raise first
            _need(state["close_returned"] and state["resources_all_returned"],
                "CONTINUITY_ORIGINAL_CLOSE_UNKNOWN")
            return None
        try:
            self.assert_original_adopted_binding_v1()
            _resources(state)
            scope = state["scope"]
            scope_cls = _source_exports(state["custody"], state["members"]["entry"],
                state["modules"]["entry"]).get("LocalInstallationScope")
            _missing(type(scope_cls) is type and type(scope) is scope_cls,
                "CONTINUITY_BOUND_ORIGINAL_SCOPE_NOT_DELIVERED")
            closer = vars(scope_cls).get("close_original_store_once")
            frame = sys._getframe(1)
            _need(type(closer) is types.FunctionType and
                closer.__globals__ is vars(state["modules"]["entry"]) and
                frame.f_code is closer.__code__ and frame.f_globals is vars(state["modules"]["entry"]) and
                frame.f_locals.get("self") is scope, "CONTINUITY_UNIQUE_SCOPE_CLOSE_OWNER_FRAME")
            # Existing Scope owns pause/drain and earlier-lease physical settlement.
            # The new branch must call those original methods before this delegate.
            _qualification(state, "assert_original_cleanup_v1",
                original_scope=scope, original_first_cause=state["first"])
            owner = state["resources"][0]
            fn = vars(state["classes"]["application"]).get("close")
            _need(type(fn) is types.FunctionType and
                fn.__globals__ is vars(state["modules"]["application"]),
                "CONTINUITY_ORIGINAL_STORE_CLOSE_FUNCTION")
            state["close_consumed"] = True
            try:
                returned = fn(owner)
                _need(returned is None, "CONTINUITY_ORIGINAL_STORE_CLOSE_NONE_OR_RAISE")
                state["close_returned"] = True
            except BaseException as error:
                _retained_error(state, error)
            values = vars(owner)
            first = values.get("_close_first_error")
            if first is not None:
                _retained_error(state, first)
            secondary = values.get("_close_secondary_errors")
            _need(type(secondary) is list and
                all(_original_exception(error) for error in secondary),
                "CONTINUITY_ORIGINAL_SECONDARY_CLOSE_LEDGER")
            for error in secondary:
                _retained_error(state, error)
            _resources(state, allow_closed=True)
            state["resources_all_returned"] = (values.get("_close_consumed") is True and
                values.get("_close_returned") is True and values.get("_close_unknown") is False and
                values.get("_db") is None and values.get("_lock") is None and
                all(row["enter_consumed"] is True and row["returned"] is True and
                    row["unknown"] is False and row["error"] is None
                    for row in state["resources"][6]))
            _need(state["resources_all_returned"], "CONTINUITY_ALL_ORIGINAL_RESOURCE_RETURNS_UNKNOWN")
        except BaseException as error:
            _retained_error(state, error)
        finally:
            try:
                _sources(state)
                state["custody"].replay()
            except BaseException as error:
                _retained_error(state, error)
        first = _failure(state)
        if first is not None:
            raise first
        return None

    def to_source_data_v1(self):
        state = _state(self)
        _resources(state, allow_closed=state["close_returned"])
        return types.MappingProxyType({
            "schema_version": "mas-original-store-continuity-source-observation/0.1-source-proposed",
            "state": "ADOPTED_SOURCE_MECHANISM_PENDING_PRODUCT_QUALIFICATION" if
                state["adopted"] else "BORROW_PREPARED_NOT_ADOPTED",
            "same_resource_tuple_retained": True,
            "resource_fields": _RESOURCE_FIELDS,
            "original_policy_is_none": state["resources"][7] is None,
            "scope_bound": state["scope"] is not None,
            "close_entered": state["close_consumed"],
            "close_returned": state["close_returned"],
            "all_resources_returned": state["resources_all_returned"],
            "first_original_cause": state["first"],
            "secondary_original_causes": tuple(state["secondary"]),
            **_NO_GRANTS})

def prepare_original_store_continuity_v1(*, original_custody,
        original_source_members, original_modules, original_owner_resources,
        original_scope5, original_owner_acquisition_ref, original_owner_acquisition_raw,
        original_accepted_continuity_ref, original_accepted_continuity_raw):
    """Read-only mechanical borrow. Caller tuple/raws never grant adoption."""
    _closed(original_source_members, _MODULE_NAMES, "CONTINUITY_FIXED_SOURCE_MAP")
    _closed(original_modules, _MODULE_NAMES, "CONTINUITY_FIXED_MODULE_MAP")
    _need(all(type(value) is str and value for value in original_source_members.values()),
        "CONTINUITY_EXACT_SOURCE_MEMBER_IDS")
    _scope(original_scope5)
    _need(type(original_owner_resources) is tuple and len(original_owner_resources) == 8,
        "CONTINUITY_ORIGINAL_RESOURCE_TUPLE8")
    state = {"borrow": None, "custody": original_custody,
        "members": original_source_members, "modules": original_modules,
        "classes": {}, "resources": original_owner_resources,
        "scope5": original_scope5, "ledger_rows": (),
        "original_rows": ((original_owner_acquisition_ref, original_owner_acquisition_raw),
            (original_accepted_continuity_ref, original_accepted_continuity_raw)),
        "verification": None, "adopted": False, "scope": None, "close_consumed": False,
        "close_returned": False, "resources_all_returned": False,
        "first": None, "secondary": []}
    _sources(state)
    owner, namespace = original_owner_resources[:2]
    # Reject unknown objects before vars()/attribute access; no supplied traps.
    _missing(type(owner) is state["classes"]["application"] and
        type(namespace) is state["classes"]["namespace"],
        "CONTINUITY_ORIGINAL_OWNER_CLASS_NOT_SELECTED")
    ledger = original_owner_resources[6]
    _need(type(ledger) is list and len(ledger) == 2, "CONTINUITY_ORIGINAL_CLOSE_ROWS")
    state["ledger_rows"] = (ledger[0], ledger[1])
    _resources(state)
    value = OriginalStoreContinuityBorrow()
    state["borrow"] = value
    _BORROWS[id(value)] = (value, state)
    return value

def adopt_original_store_continuity_v1(*, original_borrow,
        original_trust_binding, original_authentication_inputs,
        original_pre_anchor_inputs):
    """Actual fixed owning verification must precede use by product Scope."""
    state = _state(original_borrow)
    _factory_frame(state)
    _resources(state)
    _missing(original_trust_binding is not None,
        "CONTINUITY_INDEPENDENT_ORIGINAL_TRUST_NOT_DELIVERED")
    _closed(original_authentication_inputs,
        ("installation", "actor", "cleanup", "scientific"),
        "CONTINUITY_ORIGINAL_FOUR_ROLES")
    _closed(original_pre_anchor_inputs,
        ("contract_id", "installation_id", "actor_id", "scope",
            "persistent_store", "subject_ref", "subject_raw"),
        "CONTINUITY_ORIGINAL_ROOT_PRE_ANCHOR7")
    _need(original_pre_anchor_inputs["scope"] is state["scope5"],
        "CONTINUITY_SAME_ORIGINAL_PRE_ANCHOR_SCOPE")
    _need(state["verification"] is None, "CONTINUITY_ADOPTION_ONCE")
    # Fixed MAS successor implements this extension; Source selection still
    # must include it. Current actual closed history provides no live borrow.
    fn = _fixed_function(state, "verifier", _VERIFY_NAME)
    first, secondary, value = None, [], None
    try:
        value = fn(original_custody=state["custody"],
            original_trust_binding=original_trust_binding,
            original_authentication_inputs=original_authentication_inputs,
            original_pre_anchor_inputs=original_pre_anchor_inputs,
            original_borrow=original_borrow,
            original_owner_resources=state["resources"],
            original_scope5=state["scope5"],
            original_owner_acquisition_ref=state["original_rows"][0][0],
            original_owner_acquisition_raw=state["original_rows"][0][1],
            original_accepted_continuity_ref=state["original_rows"][1][0],
            original_accepted_continuity_raw=state["original_rows"][1][1],
            original_factory_module=state["modules"]["entry"],
            original_factory_function=vars(state["modules"]["entry"])[_FACTORY_NAME])
        state["verification"] = value
        _qualification(state, "assert_original_binding_v1")
        _resources(state)
    except BaseException as error:
        first = error
        _consume_original_verifier_failure(state, error)
    finally:
        try:
            _resources(state)
        except BaseException as error:
            if first is None:
                first = error
            elif error is not first:
                secondary.append(error)
    if first is not None:
        state["verification"] = None
        _retained_error(state, first)
        for error in secondary:
            _retained_error(state, error)
        _failure(state)
        raise first
    state["adopted"] = True
    return original_borrow
