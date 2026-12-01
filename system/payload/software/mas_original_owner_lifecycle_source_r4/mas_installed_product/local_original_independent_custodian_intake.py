"""Source candidate for MAS owner integration, never an accepted origin by itself.

The independently qualified producer authenticates its actual Root originals before
the private association is created. Exact Source/table/class/frame correspondence
only protects that association; it does not supply independent authority. No key
is read, generated, serialized, discovered, signed or published in this module.
"""
import sys
import types
from . import installed_package_closure as catalog
from . import local_offline_protocol_codec_source_proposed as codec

INTAKE_MODULE = "mas_installed_product.local_original_independent_custodian_intake"
PRODUCER_MODULE = "mas_installed_product.local_original_independent_custodian_input_producer"
PRODUCER_PATH = "mas_installed_product/local_original_independent_custodian_input_producer.py"
CUSTODIAN_MODULE = "mas_installed_product.local_original_credential_custodian"
CUSTODIAN_PATH = "mas_installed_product/local_original_credential_custodian.py"
SNAPSHOT_FIELDS = (
    "contract_id", "installation_id", "actor_id", "anchor_refs", "anchor_raws",
    "role_bindings", "store_directory", "store_policy", "policy_module",
    "policy_member_id", "namespace_module", "namespace_member_id",
    "persistent_store", "scope", "pre_store_actor_ref", "pre_store_actor_raw")
PRODUCER_METHODS = (
    "_assert_original_accepted_input_v1", "_assert_original_selection_v1",
    "_assert_original_snapshot_v1", "_original_key_epoch_v1",
    "_assert_original_intent_v1", "_replay_original_inputs_v1",
    "_assert_original_pre_anchor_inputs_v1")
PRE_ANCHOR_FIELDS = ("contract_id", "installation_id", "actor_id", "scope",
    "persistent_store", "subject_ref", "subject_raw")
LOCAL_MUTABLE_STATE_NAMES = ("_INPUTS", "_INTAKE_FAILURES")
_INPUTS = {}
_INTAKE_FAILURES = {}
_SEAL = object()


def _need(ok, code):
    if not ok:
        raise codec.ProposedProtocolRefusal(code)


def _missing(ok, code):
    if not ok:
        raise codec.ProposedProtocolUnavailable(code)


def _record(first, secondary):
    old = _INTAKE_FAILURES.get(id(first))
    retained = list(old[1]) if old is not None and old[0] is first else []
    for error in secondary:
        if error is not first and all(error is not prior for prior in retained):
            retained.append(error)
    _INTAKE_FAILURES[id(first)] = (first, tuple(retained))


def original_independent_intake_failure_custody(original_error):
    item = _INTAKE_FAILURES.get(id(original_error))
    if item is None or item[0] is not original_error:
        return None
    return {"first": item[0], "secondary": item[1]}


def _installed(custody, name, path):
    _need(type(custody) is vars(catalog).get("LocalClosureCustody"),
          "NI_ORIGINAL_CLOSURE_CUSTODY_REQUIRED")
    module = sys.modules.get(name)
    _missing(type(module) is types.ModuleType, "NI_FIXED_SOURCE_NOT_DELIVERED")
    rows = tuple(row for row in custody.parsed.data["members"]
                 if row["classification"] == "installed_source"
                 and row["relative_path"] == path)
    _need(len(rows) == 1, "NI_UNIQUE_FIXED_SOURCE_MEMBER")
    exports = dict(catalog.assert_installed_source_exports(
        custody=custody, member_id=rows[0]["member_id"], module=module))
    return module, rows[0]["member_id"], exports


def _frame(frame, fn, code):
    _need(type(frame) is types.FrameType and type(fn) is types.FunctionType
          and frame.f_code is fn.__code__ and frame.f_globals is fn.__globals__, code)


def _owner_row(row):
    _need(type(row) is dict, "NI_RECEIVER_PRIVATE_ROW")
    owner = row.get("owner")
    item = _INPUTS.get(id(owner))
    _need(type(owner) is OriginalAcceptedCredentialCustodianInput
          and type(item) is tuple and len(item) == 2
          and item[0] is owner and item[1] is row,
          "NI_RECEIVER_PRIVATE_OWNER_ROW")
    return owner


def _emission_frame(row, state, owner, method, frame):
    module, _, exports = _installed(row["custody"],
        "mas_installed_product.local_offline_trust_provisioner_source_proposed",
        "mas_installed_product/local_offline_trust_provisioner_source_proposed.py")
    call = vars(module).get("_custodian_call")
    emitter = exports.get("emit_original_offline_acceptance_v1")
    _frame(frame, call, "NI_ORIGINAL_EMISSION_HELPER_CHAIN")
    _frame(frame.f_back, emitter, "NI_ORIGINAL_EMISSION_FACTORY_CHAIN")
    source = frame.f_locals.get("row")
    _need(type(source) is dict and source.get("original") is owner
          and source.get("custody") is row["custody"]
          and frame.f_locals.get("name") == method,
          "NI_ORIGINAL_EMISSION_OWNER_ROW")


def _custodian_public(row, module, state, frame, allowed):
    cls = vars(module).get("OriginalLocalCredentialCustodian")
    _need(type(cls) is type and type(frame) is types.FrameType,
          "NI_ORIGINAL_CUSTODIAN_PUBLIC_CHAIN")
    name = frame.f_code.co_name
    _need(name in allowed, "NI_ORIGINAL_CUSTODIAN_OPERATION_CHAIN")
    _frame(frame, vars(cls).get(name), "NI_ORIGINAL_CUSTODIAN_METHOD_CODE")
    owner = frame.f_locals.get("self")
    cache = vars(module).get("_CUSTODIANS")
    item = cache.get(id(owner)) if type(cache) is dict else None
    _need(type(owner) is cls and type(item) is tuple and len(item) == 2
          and item[0] is owner and item[1] is state
          and frame.f_locals.get("row") is state
          and frame.f_locals.get("original_custody") is row["custody"],
          "NI_ORIGINAL_CUSTODIAN_PRIVATE_OWNER_ROW")
    if name in ("sign_original_statement_once_v1",
                "publish_original_public_members_once_v1"):
        _emission_frame(row, state, owner, name, frame.f_back)


def _custodian_factory(row, module, state, frame, method):
    _need(method in ("assert_original_selection_v1", "replay_original_inputs_v1"),
          "NI_CUSTODIAN_FACTORY_SETUP_ONLY")
    _frame(frame, vars(module).get("retain_original_credential_custodian_v1"),
           "NI_ORIGINAL_CUSTODIAN_FACTORY_CHAIN")
    _need(frame.f_locals.get("row") is state
          and frame.f_locals.get("original_independent_input") is row["owner"]
          and frame.f_locals.get("original_custody") is row["custody"],
          "NI_ORIGINAL_CUSTODIAN_FACTORY_ROW")


def _pre_anchor_custodian_chain(row, owner, frame):
    """Exact MAS phase1 method/helper/provisioner chain; no callback authority."""
    custody = row["custody"]
    module, _, _ = _installed(custody, "mas_installed_product.local_original_credential_custodian", "mas_installed_product/local_original_credential_custodian.py")
    _frame(frame, vars(module).get("_invoke_pre_anchor_receiver"), "NI_PRE_ANCHOR_RECEIVER_INVOKE_CODE")
    state = frame.f_locals.get("row")
    _need(type(state) is dict and state.get("input") is owner and
          state.get("custody") is custody, "NI_PRE_ANCHOR_CUSTODIAN_RECEIVER_ROW")
    public_frame = frame.f_back
    cls = vars(module).get("OriginalLocalCredentialCustodian")
    _need(type(cls) is type, "NI_PRE_ANCHOR_CUSTODIAN_CLASS")
    function = vars(cls).get("assert_original_pre_anchor_inputs_v1")
    _need(type(function) is types.FunctionType and function.__globals__ is vars(module) and
          type(public_frame) is types.FrameType and
          public_frame.f_code is function.__code__ and public_frame.f_globals is vars(module),
          "NI_PRE_ANCHOR_CUSTODIAN_PUBLIC_CODE")
    custodian = public_frame.f_locals.get("self")
    cache = vars(module).get("_CUSTODIANS")
    item = cache.get(id(custodian)) if type(cache) is dict else None
    _need(type(custodian) is cls and type(item) is tuple and len(item) == 2 and
          item[0] is custodian and item[1] is state and
          public_frame.f_locals.get("row") is state and
          public_frame.f_locals.get("original_custody") is custody,
          "NI_PRE_ANCHOR_CUSTODIAN_PRIVATE_ASSOCIATION")
    provisioner, _, _ = _installed(custody, "mas_installed_product.local_offline_trust_provisioner_source_proposed", "mas_installed_product/local_offline_trust_provisioner_source_proposed.py")
    call_frame = public_frame.f_back
    _frame(call_frame, vars(provisioner).get("_custodian_call"), "NI_PRE_ANCHOR_PROVISIONER_CALL_CODE")
    protected = call_frame.f_locals.get("row")
    kwargs = call_frame.f_locals.get("kwargs")
    _need(type(protected) is dict and protected.get("original") is custodian and
          protected.get("custody") is custody and
          call_frame.f_locals.get("name") == "assert_original_pre_anchor_inputs_v1" and
          type(kwargs) is dict and
          kwargs.get("independent_selection_ref") is protected.get("selection_ref") and
          kwargs.get("independent_selection_raw") is protected.get("selection_raw") and
          kwargs.get("original_pre_anchor_inputs") is protected.get("pre_anchor_inputs") and
          all(frame.f_locals.get(k) is kwargs.get(k) and
              public_frame.f_locals.get(k) is kwargs.get(k) for k in
              ("independent_selection_ref", "independent_selection_raw", "original_pre_anchor_inputs")),
          "NI_PRE_ANCHOR_PROVISIONER_EXACT_ORIGINAL_INPUTS")
    parent = call_frame.f_back
    _need(type(parent) is types.FrameType and parent.f_globals is vars(provisioner),
          "NI_PRE_ANCHOR_PROVISIONER_PARENT")
    parent_name = parent.f_code.co_name
    _need(parent_name in ("_selection_replay", "borrow_original_pre_anchor_credential_custody_v1"),
          "NI_PRE_ANCHOR_FACTORY_OR_REPLAY_ONLY")
    parent_function = vars(provisioner).get(parent_name)
    _need(type(parent_function) is types.FunctionType and
          parent_function.__globals__ is vars(provisioner) and
          parent.f_code is parent_function.__code__, "NI_PRE_ANCHOR_FACTORY_OR_REPLAY_CODE")
    capsule = protected.get("capsule")
    if capsule is None:
        _need(parent_name == "_selection_replay" and parent.f_locals.get("row") is protected,
              "NI_PRE_ANCHOR_INITIAL_REPLAY_ROW")
        borrow_frame = parent.f_back
        _frame(borrow_frame, vars(provisioner).get("_borrow_original_credential_custody_v1"), "NI_PRE_ANCHOR_PRIVATE_BORROW_CODE")
        _need(borrow_frame.f_locals.get("row") is protected and
              borrow_frame.f_locals.get("original_custody") is custody and
              borrow_frame.f_locals.get("original_credential_custody") is custodian and
              all(borrow_frame.f_locals.get(k) is kwargs[k] for k in
                  ("independent_selection_ref", "independent_selection_raw", "original_pre_anchor_inputs")),
              "NI_PRE_ANCHOR_INITIAL_BORROW_ORIGINALS")
        factory_frame = borrow_frame.f_back
        _frame(factory_frame, vars(provisioner).get("borrow_original_pre_anchor_credential_custody_v1"), "NI_PRE_ANCHOR_PUBLIC_BORROW_CODE")
        _need(factory_frame.f_locals.get("original_custody") is custody and
              factory_frame.f_locals.get("original_credential_custody") is custodian and
              all(factory_frame.f_locals.get(k) is kwargs[k] for k in
                  ("independent_selection_ref", "independent_selection_raw", "original_pre_anchor_inputs")),
              "NI_PRE_ANCHOR_INITIAL_FACTORY_ORIGINALS")
    else:
        capsule_class = vars(provisioner).get("OriginalProtectedCredentialCustody")
        cache = vars(provisioner).get("_PROTECTED")
        item = cache.get(id(capsule)) if type(cache) is dict else None
        _need(type(capsule_class) is type and type(capsule) is capsule_class and
              type(item) is tuple and len(item) == 2 and
              item[0] is capsule and item[1] is protected,
              "NI_PRE_ANCHOR_REGISTERED_CAPSULE_ROW")
        if parent_name == "_selection_replay":
            _need(parent.f_locals.get("row") is protected, "NI_PRE_ANCHOR_REGISTERED_REPLAY_ROW")
        else:
            _need(parent.f_locals.get("row") is protected and
                  parent.f_locals.get("original_custody") is custody and
                  parent.f_locals.get("original_credential_custody") is custodian,
                  "NI_PRE_ANCHOR_REGISTERED_FACTORY_ROW")
    return None


def _custodian_chain(row, owner, method, frame):
    if method == "assert_original_pre_anchor_inputs_v1":
        return _pre_anchor_custodian_chain(row, owner, frame)
    module, _, _ = _installed(row["custody"], CUSTODIAN_MODULE, CUSTODIAN_PATH)
    _frame(frame, vars(module).get("_invoke"), "NI_ORIGINAL_CUSTODIAN_INVOKE_CHAIN")
    state = frame.f_locals.get("row")
    _need(type(state) is dict and state.get("input") is owner
          and state.get("custody") is row["custody"]
          and frame.f_locals.get("name") == method,
          "NI_ORIGINAL_CUSTODIAN_INVOKE_ROW")
    caller = frame.f_back
    name = caller.f_code.co_name if type(caller) is types.FrameType else None
    if name == "_none":
        _frame(caller, vars(module).get("_none"), "NI_ORIGINAL_CUSTODIAN_NONE_CHAIN")
        _need(caller.f_locals.get("row") is state
              and caller.f_locals.get("name") == method,
              "NI_ORIGINAL_CUSTODIAN_NONE_ROW")
        caller = caller.f_back
        name = caller.f_code.co_name if type(caller) is types.FrameType else None
        if name == "retain_original_credential_custodian_v1":
            _custodian_factory(row, module, state, caller, method)
            return
        if name == "_public_key_witness":
            _need(method == "replay_original_inputs_v1", "NI_CUSTODIAN_WITNESS_REPLAY_ONLY")
            _frame(caller, vars(module).get("_public_key_witness"),
                   "NI_ORIGINAL_CUSTODIAN_WITNESS_CHAIN")
            _need(caller.f_locals.get("row") is state, "NI_ORIGINAL_CUSTODIAN_WITNESS_ROW")
            _custodian_public(row, module, state, caller.f_back,
                ("original_public_issuer_epoch_v1", "sign_original_statement_once_v1"))
            return
        allowed = {
            "assert_original_selection_v1": ("assert_independent_selection_originals_v1",),
            "assert_original_snapshot_v1": ("assert_original_anchor_inputs_v1",),
            "replay_original_inputs_v1": ("replay_original_credentials_v1",
                "sign_original_statement_once_v1", "publish_original_public_members_once_v1",
                "assert_original_pre_anchor_inputs_v1"),
        }
        _need(method in allowed, "NI_ORIGINAL_CUSTODIAN_NONE_OPERATION")
        _custodian_public(row, module, state, caller, allowed[method])
        return
    if method == "original_key_epoch_v1":
        _frame(caller, vars(module).get("_public_key_witness"),
               "NI_ORIGINAL_CUSTODIAN_KEY_WITNESS_CHAIN")
        _need(caller.f_locals.get("row") is state, "NI_ORIGINAL_CUSTODIAN_KEY_WITNESS_ROW")
        _custodian_public(row, module, state, caller.f_back,
            ("original_public_issuer_epoch_v1", "sign_original_statement_once_v1"))
        return
    _need(method == "assert_original_intent_v1", "NI_ORIGINAL_CUSTODIAN_DIRECT_OPERATION")
    _custodian_public(row, module, state, caller, ("assert_original_statement_intent_v1",))


def _public_route(row, frame, operation):
    owner = _owner_row(row)
    mapping = {
        "_assert_original_selection_v1": "assert_original_selection_v1",
        "_assert_original_snapshot_v1": "assert_original_snapshot_v1",
        "_assert_original_pre_anchor_inputs_v1": "assert_original_pre_anchor_inputs_v1",
        "_original_key_epoch_v1": "original_key_epoch_v1",
        "_assert_original_intent_v1": "assert_original_intent_v1",
        "_replay_original_inputs_v1": "replay_original_inputs_v1",
    }
    _need(operation in mapping, "NI_RECEIVER_FIXED_OPERATION")
    method = mapping[operation]
    _frame(frame, vars(OriginalAcceptedCredentialCustodianInput).get(method),
           "NI_RECEIVER_PUBLIC_METHOD_CHAIN")
    _need(frame.f_locals.get("self") is owner
          and frame.f_locals.get("original_custody") is row["custody"],
          "NI_RECEIVER_PUBLIC_OWNER_CUSTODY")
    _custodian_chain(row, owner, method, frame.f_back)


def _factory_route(row, frame):
    _frame(frame, _accept_from_original_producer_v1, "NI_RECEIVER_FACTORY_CHAIN")
    _need(frame.f_locals.get("row") is row
          and frame.f_locals.get("original_custody") is row["custody"]
          and frame.f_locals.get("original_accepted_input") is row["original"],
          "NI_RECEIVER_FACTORY_ROW")
    module, _, exports = _installed(row["custody"], PRODUCER_MODULE, PRODUCER_PATH)
    parent = frame.f_back
    _frame(parent, exports.get("produce_original_accepted_credential_custodian_input_v1"),
           "NI_RECEIVER_ORIGINAL_PRODUCER_FACTORY_CHAIN")
    cache = vars(module).get("_ACCEPTED")
    item = cache.get(id(row["original"])) if type(cache) is dict else None
    state = parent.f_locals.get("row")
    _need(type(item) is tuple and len(item) == 2 and item[0] is row["original"]
          and item[1] is state and type(state) is dict
          and state.get("owner") is row["original"]
          and state.get("custody") is row["custody"]
          and parent.f_locals.get("original") is row["original"]
          and parent.f_locals.get("original_custody") is row["custody"],
          "NI_RECEIVER_ORIGINAL_PRODUCER_PRIVATE_ROW")
    root = state["root_exports"]["retain_root_original_offline_custodian_intake_v1"][0]
    _frame(parent.f_back, root, "NI_RECEIVER_ROOT_FACTORY_CHAIN")


def _none_route(row, name, frame):
    _need(name in ("_assert_original_selection_v1", "_assert_original_snapshot_v1",
                   "_replay_original_inputs_v1", "_assert_original_pre_anchor_inputs_v1"),
          "NI_RECEIVER_NONE_OPERATION")
    if type(frame) is types.FrameType and frame.f_code is _accept_from_original_producer_v1.__code__:
        _need(name == "_replay_original_inputs_v1", "NI_RECEIVER_FACTORY_REPLAY_ONLY")
        _factory_route(row, frame)
    else:
        _public_route(row, frame, name)


def _invoke_route(row, name, frame):
    if type(frame) is types.FrameType and frame.f_code is _none.__code__:
        _frame(frame, _none, "NI_RECEIVER_PRIVATE_NONE_CHAIN")
        _need(frame.f_locals.get("row") is row and frame.f_locals.get("name") == name,
              "NI_RECEIVER_PRIVATE_NONE_ROW")
        _none_route(row, name, frame.f_back)
    else:
        _need(name in ("_original_key_epoch_v1", "_assert_original_intent_v1"),
              "NI_RECEIVER_DIRECT_INVOKE_OPERATION")
        _public_route(row, frame, name)


def _source_route(row, frame):
    if type(frame) is types.FrameType and frame.f_code is _state.__code__:
        _frame(frame, _state, "NI_RECEIVER_PRIVATE_STATE_CHAIN")
        _need(frame.f_locals.get("row") is row
              and frame.f_locals.get("owner") is _owner_row(row)
              and frame.f_locals.get("custody") is row["custody"],
              "NI_RECEIVER_PRIVATE_STATE_ROW")
        method = frame.f_locals.get("method")
        operation = {"assert_original_selection_v1": "_assert_original_selection_v1",
            "assert_original_snapshot_v1": "_assert_original_snapshot_v1",
            "assert_original_pre_anchor_inputs_v1": "_assert_original_pre_anchor_inputs_v1",
            "original_key_epoch_v1": "_original_key_epoch_v1",
            "assert_original_intent_v1": "_assert_original_intent_v1",
            "replay_original_inputs_v1": "_replay_original_inputs_v1"}.get(method)
        _public_route(row, frame.f_back, operation)
    elif type(frame) is types.FrameType and frame.f_code is _invoke.__code__:
        _frame(frame, _invoke, "NI_RECEIVER_PRIVATE_INVOKE_CHAIN")
        _need(frame.f_locals.get("row") is row, "NI_RECEIVER_PRIVATE_INVOKE_ROW")
        _invoke_route(row, frame.f_locals.get("name"), frame.f_back)
    else:
        _factory_route(row, frame)


def _assert_supported_receiver_helper_route_v2(*, original_row, helper_frame):
    # Fixed Source-only caller correspondence; never creates independent authority.
    module, _, _ = _installed(original_row["custody"], PRODUCER_MODULE, PRODUCER_PATH)
    caller = sys._getframe(1)
    _frame(caller, vars(module).get("_receiver_call"), "NI_FIXED_PRODUCER_ROUTE_VERIFIER_CALLER")
    _need(helper_frame is sys._getframe(4)
          and helper_frame.f_locals.get("row") is original_row,
          "NI_ORIGINAL_RECEIVER_ACTIVE_HELPER_FRAME")
    if helper_frame.f_code is _source.__code__:
        _frame(helper_frame, _source, "NI_ORIGINAL_RECEIVER_SOURCE_HELPER")
        _source_route(original_row, helper_frame.f_back)
    else:
        _frame(helper_frame, _invoke, "NI_ORIGINAL_RECEIVER_INVOKE_HELPER")
        _invoke_route(original_row, helper_frame.f_locals.get("name"), helper_frame.f_back)
    return None

def _source(row):
    _source_route(row, sys._getframe(1))
    custody = row["custody"]
    module, member, exports = _installed(custody, PRODUCER_MODULE, PRODUCER_PATH)
    _need(module is row["producer_module"] and member == row["producer_member"],
          "NI_PRODUCER_ORIGINAL_SOURCE_DRIFT")
    for name in PRODUCER_METHODS:
        fn = exports.get(name)
        _need(type(fn) is types.FunctionType and fn.__globals__ is vars(module)
              and fn is row["functions"][name][0]
              and fn.__code__ is row["functions"][name][1],
              "NI_FIXED_PRODUCER_CODE_DRIFT")
    # Private producer association must exist; this None verifier is a fixed
    # protected Source implementation, not an arbitrary caller callback.
    result = row["functions"]["_assert_original_accepted_input_v1"][0](
        original_custody=custody, original_accepted_input=row["original"])
    _need(result is None, "NI_PRODUCER_NONE_OR_RAISE")
    custody.replay()


def _invoke(row, name, **kwargs):
    _invoke_route(row, name, sys._getframe(1))
    _source(row)
    first, secondary, result = None, [], None
    try:
        result = row["functions"][name][0](
            original_custody=row["custody"],
            original_accepted_input=row["original"], **kwargs)
    except BaseException as error:
        first = error
    finally:
        try:
            _source(row)
        except BaseException as error:
            if first is None:
                first = error
            elif error is not first:
                secondary.append(error)
    if first is not None:
        _record(first, secondary)
        raise first
    return result


def _none(row, name, **kwargs):
    _none_route(row, name, sys._getframe(1))
    _need(_invoke(row, name, **kwargs) is None, "NI_NONE_OR_RAISE")


def _fixed_custodian_call(row, owner, method):
    module, _, _ = _installed(row["custody"], CUSTODIAN_MODULE, CUSTODIAN_PATH)
    call = vars(module).get("_invoke")
    frame = sys._getframe(3)
    if method == "assert_original_pre_anchor_inputs_v1":
        return _pre_anchor_custodian_chain(row, owner, frame)
    _need(type(call) is types.FunctionType and call.__globals__ is vars(module)
          and frame.f_code is call.__code__ and frame.f_globals is vars(module)
          and frame.f_locals.get("name") == method,
          "NI_FIXED_ORIGINAL_CUSTODIAN_FRAME")
    state = frame.f_locals.get("row")
    _need(type(state) is dict and state.get("input") is owner
          and state.get("custody") is row["custody"],
          "NI_SAME_ORIGINAL_CUSTODIAN_INPUT")


def _state(owner, custody, method):
    _need(type(owner) is OriginalAcceptedCredentialCustodianInput,
          "NI_FIXED_RECEIVER_CLASS")
    item = _INPUTS.get(id(owner))
    _need(type(item) is tuple and item[0] is owner,
          "NI_PRIVATE_ACCEPTED_INPUT_REQUIRED")
    row = item[1]
    _need(row["custody"] is custody, "NI_SAME_ORIGINAL_CUSTODY")
    _source(row)
    _fixed_custodian_call(row, owner, method)
    return row


class OriginalAcceptedCredentialCustodianInput:
    __slots__ = ("__weakref__",)

    def __init__(self, marker):
        frame = sys._getframe(1)
        _need(marker is _SEAL
              and frame.f_code is _accept_from_original_producer_v1.__code__
              and frame.f_globals is globals(), "NI_FIXED_PRIVATE_FACTORY")

    def assert_original_selection_v1(self, *, original_custody,
            independent_selection_ref, independent_selection_raw):
        row = _state(self, original_custody, "assert_original_selection_v1")
        _none(row, "_assert_original_selection_v1",
              independent_selection_ref=independent_selection_ref,
              independent_selection_raw=independent_selection_raw)
        return None

    def assert_original_snapshot_v1(self, *, original_custody,
            original_anchor_inputs):
        row = _state(self, original_custody, "assert_original_snapshot_v1")
        _need(type(original_anchor_inputs) is types.MappingProxyType
              and set(original_anchor_inputs) == set(SNAPSHOT_FIELDS),
              "NI_EXACT_ORIGINAL_PUBLIC16")
        _none(row, "_assert_original_snapshot_v1",
              original_anchor_inputs=original_anchor_inputs)
        return None

    def assert_original_pre_anchor_inputs_v1(self, *, original_mas_custody,
            independent_selection_ref, independent_selection_raw, original_pre_anchor_inputs):
        original_custody = original_mas_custody
        row = _state(self, original_custody, "assert_original_pre_anchor_inputs_v1")
        _need(type(original_pre_anchor_inputs) is types.MappingProxyType and
              set(original_pre_anchor_inputs) == set(PRE_ANCHOR_FIELDS),
              "NI_EXACT_ORIGINAL_PRE_ANCHOR_SEVEN")
        _none(row, "_assert_original_pre_anchor_inputs_v1",
              independent_selection_ref=independent_selection_ref,
              independent_selection_raw=independent_selection_raw,
              original_pre_anchor_inputs=original_pre_anchor_inputs)
        return None

    def original_key_epoch_v1(self, *, original_custody):
        row = _state(self, original_custody, "original_key_epoch_v1")
        # Only the genuine custodian's fixed private invocation receives this
        # tuple; no public Anchor/DATA/diagnostic receives its opaque key.
        witness = _invoke(row, "_original_key_epoch_v1")
        _need(type(witness) is tuple and len(witness) == 3
              and type(witness[1]) is bytes and len(witness[1]) == 32
              and type(witness[2]) is int and witness[2] >= 0,
              "NI_ORIGINAL_KEY_PUBLIC_EPOCH_WITNESS")
        return witness

    def assert_original_intent_v1(self, *, original_custody,
            independent_statement_intent_ref, independent_statement_intent_raw,
            statement_ref, statement_raw, proof_member_id, envelope_member_id):
        row = _state(self, original_custody, "assert_original_intent_v1")
        # Actual MAS custodian R4 requires two original canonical DOS paths.
        # It consumes that tuple privately and returns None to its provisioner.
        return _invoke(row, "_assert_original_intent_v1",
            independent_statement_intent_ref=independent_statement_intent_ref,
            independent_statement_intent_raw=independent_statement_intent_raw,
            statement_ref=statement_ref, statement_raw=statement_raw,
            proof_member_id=proof_member_id, envelope_member_id=envelope_member_id)

    def replay_original_inputs_v1(self, *, original_custody):
        row = _state(self, original_custody, "replay_original_inputs_v1")
        _none(row, "_replay_original_inputs_v1")
        return None


def _accept_from_original_producer_v1(*, original_custody,
        original_accepted_input):
    module, member, exports = _installed(
        original_custody, PRODUCER_MODULE, PRODUCER_PATH)
    producer = exports.get("produce_original_accepted_credential_custodian_input_v1")
    frame = sys._getframe(1)
    _need(type(producer) is types.FunctionType
          and producer.__globals__ is vars(module)
          and frame.f_code is producer.__code__ and frame.f_globals is vars(module),
          "NI_FIXED_ORIGINAL_PRODUCER_FACTORY_FRAME")
    functions = {}
    for name in PRODUCER_METHODS:
        fn = exports.get(name)
        _need(type(fn) is types.FunctionType and fn.__globals__ is vars(module),
              "NI_FIXED_PRODUCER_EXPORT")
        functions[name] = (fn, fn.__code__)
    row = {"custody": original_custody, "producer_module": module,
           "producer_member": member, "functions": functions,
           "original": original_accepted_input, "owner": None}
    # Authentication must already be privately associated by the producer.
    # Receiver cannot create or infer it from class, Source, signature or DATA.
    _source(row)
    _none(row, "_replay_original_inputs_v1")
    result = OriginalAcceptedCredentialCustodianInput(_SEAL)
    row["owner"] = result
    _INPUTS[id(result)] = (result, row)
    return result


__all__ = [
    "OriginalAcceptedCredentialCustodianInput",
    "_accept_from_original_producer_v1",
    "original_independent_intake_failure_custody",
    "_source", "_invoke", "_assert_supported_receiver_helper_route_v2",
]
