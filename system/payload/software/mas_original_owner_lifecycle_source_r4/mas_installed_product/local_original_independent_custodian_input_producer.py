"""Protected accepted-input producer Source candidate, not an acceptance.

The Root-owned supplier establishes actual independent authority and protected
key/intent custody in its own private context. This module only retains that
association through the externally selected Source/caller/closure boundary.
No DATA flag, hash, class, callback or signature creates it. No credential is
discovered, generated, serialized, signed or published here.
"""
import sys
import types
import hashlib
import ntpath
from . import installed_package_closure as catalog
from . import local_offline_protocol_codec_source_proposed as codec

PRODUCER_MODULE = "mas_installed_product.local_original_independent_custodian_input_producer"
PRODUCER_PATH = "mas_installed_product/local_original_independent_custodian_input_producer.py"
RECEIVER_MODULE = "mas_installed_product.local_original_independent_custodian_intake"
RECEIVER_PATH = "mas_installed_product/local_original_independent_custodian_intake.py"
ROOT_SUPPLIER_PATH = "docs/framework/control_state/root_offline_custodian_intake.py"
ROOT_FACTORY = "retain_root_original_offline_custodian_intake_v1"
ROOT_EXPORTS = (
    "assert_original_offline_custodian_context_v1",
    "verify_original_offline_custodian_module_v1",
    "assert_original_offline_selection_v1",
    "assert_original_offline_snapshot_v1",
    "assert_original_offline_pre_anchor_inputs_v1",
    "original_offline_key_epoch_v1",
    "assert_original_offline_intent_v1",
    "replay_original_offline_custodian_inputs_v1",
)
LOCAL_MUTABLE_STATE_NAMES = ("_ACCEPTED", "_PRODUCER_FAILURES")
_ACCEPTED = {}
_PRODUCER_FAILURES = {}
_SEAL = object()


def _need(ok, code):
    if not ok:
        raise codec.ProposedProtocolRefusal(code)


def _missing(ok, code):
    if not ok:
        raise codec.ProposedProtocolUnavailable(code)


def _record(first, secondary):
    prior = _PRODUCER_FAILURES.get(id(first))
    kept = list(prior[1]) if prior is not None and prior[0] is first else []
    for error in secondary:
        if error is not first and all(error is not old for old in kept):
            kept.append(error)
    _PRODUCER_FAILURES[id(first)] = (first, tuple(kept))


def original_accepted_input_producer_failure_custody(original_error):
    row = _PRODUCER_FAILURES.get(id(original_error))
    if row is None or row[0] is not original_error:
        return None
    return {"first": row[0], "secondary": row[1]}


def _installed(custody, name, path):
    _need(type(custody) is vars(catalog).get("LocalClosureCustody"),
          "NI_PRODUCER_ORIGINAL_MAS_CUSTODY")
    module = sys.modules.get(name)
    _missing(type(module) is types.ModuleType, "NI_FIXED_SOURCE_NOT_DELIVERED")
    rows = tuple(member for member in custody.parsed.data["members"]
                 if member["classification"] == "installed_source"
                 and member["relative_path"] == path)
    _need(len(rows) == 1, "NI_PRODUCER_UNIQUE_INSTALLED_SOURCE")
    exports = dict(catalog.assert_installed_source_exports(
        custody=custody, member_id=rows[0]["member_id"], module=module))
    return module, rows[0]["member_id"], exports


def _code_tree(code):
    yield code
    for item in code.co_consts:
        if type(item) is types.CodeType:
            yield from _code_tree(item)


def _function_seal(fn):
    _need(type(fn) is types.FunctionType, "NI_PRODUCER_FIXED_FUNCTION")
    return (fn, fn.__code__, fn.__globals__, fn.__defaults__, fn.__kwdefaults__)


def _same_function(fn, seal, module):
    _need(type(fn) is types.FunctionType and fn.__globals__ is vars(module)
          and all(now is old for now, old in zip(_function_seal(fn), seal)),
          "NI_PRODUCER_FIXED_EXPORT_DRIFT")


def _root_code(loader, module, role):
    # These checks authenticate mechanical Source correspondence only. The
    # fixed Root supplier's private-context verifier below owns qualification.
    kernel = sys.modules.get("fixed_verified_byte_loader")
    _missing(type(kernel) is types.ModuleType, "NI_ROOT_KERNEL_NOT_DELIVERED")
    cls = vars(kernel).get("FixedVerifiedByteLoader")
    _need(type(cls) is type and type(loader) is cls,
          "NI_ORIGINAL_ROOT_LOADER_REQUIRED")
    _need(not any(name in vars(loader) for name in (
        "verify_and_hold_closure", "replay_held_closure", "load_exact_role",
        "_require_runtime", "_verify_git_graph", "_verify_preload_origins",
        "_read_same_stream", "_checked_path", "_stream_info")),
        "NI_ROOT_LOADER_INSTANCE_CALLBACK_FORBIDDEN")
    cls.replay_held_closure(loader)
    _need(type(module) is types.ModuleType and type(role) is str,
          "NI_FIXED_ROOT_SUPPLIER")
    name = module.__name__
    _need(loader._spec["roles"].get(role) == name
          and loader._modules.get(name) is module and sys.modules.get(name) is module
          and module.__loader__ is loader and name in loader._sources,
          "NI_ROOT_SAME_LOADER_SUPPLIER_ROLE")
    source = loader._sources[name]
    _need(source["repository_path"] == ROOT_SUPPLIER_PATH,
          "NI_FIXED_ROOT_SUPPLIER_SOURCE_PATH")
    member = loader._members[source["member"]]
    raw = loader._raw[source["member"]]
    _need(type(raw) is bytes and len(raw) == member["bytes"]
          and hashlib.sha256(raw).hexdigest() == member["sha256"]
          and member["git_kind"] == "blob"
          and module.__file__ == loader._physical_paths[source["member"]],
          "NI_ROOT_SUPPLIER_ORIGINAL_HELD_BYTES")
    code = loader._code.get(name)
    _need(type(code) is types.CodeType
          and code.co_filename == "verified-c-source:" + ROOT_SUPPLIER_PATH
              + "@" + member["sha256"], "NI_ROOT_SUPPLIER_COMPILED_ORIGIN")
    codes = tuple(_code_tree(code))
    result = {}
    for key in (ROOT_FACTORY,) + ROOT_EXPORTS:
        fn = vars(module).get(key)
        _need(type(fn) is types.FunctionType and fn.__globals__ is vars(module)
              and any(fn.__code__ is owned for owned in codes),
              "NI_ROOT_SUPPLIER_FIXED_CODE_EXPORT")
        result[key] = _function_seal(fn)
    return result


def _frame(frame, fn, code):
    _need(type(frame) is types.FrameType and type(fn) is types.FunctionType
          and frame.f_code is fn.__code__ and frame.f_globals is fn.__globals__, code)


def _owner_row(row):
    _need(type(row) is dict, "NI_PRODUCER_PRIVATE_ROW")
    owner = row.get("owner")
    item = _ACCEPTED.get(id(owner))
    _need(type(owner) is _OriginalAcceptedProducerInput
          and type(item) is tuple and len(item) == 2
          and item[0] is owner and item[1] is row,
          "NI_PRODUCER_PRIVATE_OWNER_ROW")
    return owner


def _factory_route(row, frame):
    _frame(frame, produce_original_accepted_credential_custodian_input_v1,
           "NI_PRODUCER_FACTORY_CHAIN")
    _need(frame.f_locals.get("row") is row
          and frame.f_locals.get("original_custody") is row["custody"]
          and frame.f_locals.get("original_root_offline_context") is row["root_context"]
          and frame.f_locals.get("original_fixed_source_loader") is row["root_loader"]
          and frame.f_locals.get("original_root_supplier_module") is row["root_supplier"]
          and frame.f_locals.get("root_supplier_loader_role") == row["root_role"],
          "NI_PRODUCER_FACTORY_ORIGINAL_ROW")
    _frame(frame.f_back, row["root_exports"][ROOT_FACTORY][0],
           "NI_PRODUCER_DIRECT_ORIGINAL_ROOT_FACTORY")
    if row.get("owner") is not None:
        _owner_row(row)


def _export_route(row, frame, allowed):
    _need(type(frame) is types.FrameType and frame.f_code.co_name in allowed,
          "NI_PRODUCER_FIXED_EXPORT_CHAIN")
    name = frame.f_code.co_name
    _frame(frame, globals().get(name), "NI_PRODUCER_FIXED_EXPORT_CODE")
    owner = _owner_row(row)
    _need(frame.f_locals.get("original_accepted_input") is owner
          and frame.f_locals.get("original_custody") is row["custody"],
          "NI_PRODUCER_FIXED_EXPORT_OWNER_CUSTODY")
    module, _, exports = _installed(row["custody"], RECEIVER_MODULE, RECEIVER_PATH)
    receiver = frame.f_back
    helper = "_source" if name == "_assert_original_accepted_input_v1" else "_invoke"
    _frame(receiver, exports.get(helper), "NI_PRODUCER_FIXED_RECEIVER_HELPER_CHAIN")
    state = receiver.f_locals.get("row")
    _need(type(state) is dict and state.get("original") is owner
          and state.get("custody") is row["custody"],
          "NI_PRODUCER_FIXED_RECEIVER_PRIVATE_ROW")
    # The receiver helper verifies its own complete caller route on entry;
    # _state additionally calls its fixed Source route verifier before forwarding.


def _none_route(row, name, frame):
    mapping = {"assert_original_offline_selection_v1": "_assert_original_selection_v1",
        "assert_original_offline_snapshot_v1": "_assert_original_snapshot_v1",
        "assert_original_offline_pre_anchor_inputs_v1": "_assert_original_pre_anchor_inputs_v1",
        "replay_original_offline_custodian_inputs_v1": "_replay_original_inputs_v1"}
    _need(name in mapping, "NI_PRODUCER_NONE_OPERATION")
    if type(frame) is types.FrameType and frame.f_code is produce_original_accepted_credential_custodian_input_v1.__code__:
        _need(name == "replay_original_offline_custodian_inputs_v1",
              "NI_PRODUCER_FACTORY_REPLAY_ONLY")
        _factory_route(row, frame)
    else:
        _export_route(row, frame, (mapping[name],))


def _invoke_route(row, name, frame):
    if type(frame) is types.FrameType and frame.f_code is _none.__code__:
        _frame(frame, _none, "NI_PRODUCER_PRIVATE_NONE_CHAIN")
        _need(frame.f_locals.get("row") is row and frame.f_locals.get("name") == name,
              "NI_PRODUCER_PRIVATE_NONE_ROW")
        _none_route(row, name, frame.f_back)
    else:
        mapping = {"original_offline_key_epoch_v1": "_original_key_epoch_v1",
                   "assert_original_offline_intent_v1": "_assert_original_intent_v1"}
        _need(name in mapping, "NI_PRODUCER_DIRECT_ROOT_OPERATION")
        _export_route(row, frame, (mapping[name],))


def _source_route(row, frame):
    if type(frame) is types.FrameType and frame.f_code is produce_original_accepted_credential_custodian_input_v1.__code__:
        _factory_route(row, frame)
    elif type(frame) is types.FrameType and frame.f_code is _state.__code__:
        _frame(frame, _state, "NI_PRODUCER_PRIVATE_STATE_CHAIN")
        _need(frame.f_locals.get("row") is row
              and frame.f_locals.get("original") is _owner_row(row)
              and frame.f_locals.get("custody") is row["custody"],
              "NI_PRODUCER_PRIVATE_STATE_ROW")
        _export_route(row, frame.f_back, PRODUCER_METHODS)
    else:
        _frame(frame, _invoke_root, "NI_PRODUCER_PRIVATE_ROOT_INVOKE_CHAIN")
        _need(frame.f_locals.get("row") is row, "NI_PRODUCER_PRIVATE_ROOT_INVOKE_ROW")
        _invoke_route(row, frame.f_locals.get("name"), frame.f_back)

def _root_none(row, name, **kw):
    caller = sys._getframe(1)
    _frame(caller, _source, "NI_PRODUCER_ROOT_NONE_SOURCE_CHAIN")
    _need(caller.f_locals.get("row") is row and name in (
        "assert_original_offline_custodian_context_v1",
        "verify_original_offline_custodian_module_v1"),
        "NI_PRODUCER_ROOT_NONE_SOURCE_OPERATION")
    _source_route(row, caller.f_back)
    fn = row["root_exports"][name][0]
    result = fn(original_context=row["root_context"], **kw)
    _need(result is None, "NI_ROOT_PROTECTED_NONE_OR_RAISE")


def _source(row):
    _source_route(row, sys._getframe(1))
    if row["first_error"] is not None:
        raise row["first_error"]
    module, member, exports = _installed(
        row["custody"], PRODUCER_MODULE, PRODUCER_PATH)
    _need(module is row["producer_module"] and member == row["producer_member"],
          "NI_PRODUCER_ORIGINAL_INSTALLED_SOURCE_DRIFT")
    for name, seal in row["producer_exports"].items():
        _same_function(exports.get(name), seal, module)
    now = _root_code(row["root_loader"], row["root_supplier"], row["root_role"])
    _need(set(now) == set(row["root_exports"]), "NI_ROOT_EXPORT_INVENTORY_DRIFT")
    for name, seal in row["root_exports"].items():
        _same_function(now[name][0], seal, row["root_supplier"])
    _root_none(row, "assert_original_offline_custodian_context_v1",
        original_fixed_source_loader=row["root_loader"],
        original_mas_custody=row["custody"])
    _root_none(row, "verify_original_offline_custodian_module_v1",
        original_fixed_source_loader=row["root_loader"],
        module=row["root_supplier"], loader_role=row["root_role"])
    row["custody"].replay()


def _invoke_root(row, name, **kw):
    _invoke_route(row, name, sys._getframe(1))
    first, secondary, result = None, [], None
    try:
        _source(row)
        result = row["root_exports"][name][0](
            original_context=row["root_context"],
            original_mas_custody=row["custody"], **kw)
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
        if row["first_error"] is None:
            row["first_error"] = first
        _record(first, secondary)
        raise first
    return result


def _none(row, name, **kw):
    _none_route(row, name, sys._getframe(1))
    _need(_invoke_root(row, name, **kw) is None, "NI_ROOT_PROTECTED_NONE_OR_RAISE")


def _receiver_call(row, owner):
    module, _, exports = _installed(row["custody"], RECEIVER_MODULE, RECEIVER_PATH)
    frame = sys._getframe(3)
    name = frame.f_code.co_name
    _need(name in ("_source", "_invoke"), "NI_FIXED_RECEIVER_CALLER")
    fn = exports.get(name)
    # The selected catalog must declare these internal Source helpers for the
    # fixed producer interface. No duck-typed receiver is invoked.
    _need(type(fn) is types.FunctionType and fn.__globals__ is vars(module)
          and frame.f_globals is vars(module) and frame.f_code is fn.__code__,
          "NI_FIXED_RECEIVER_FRAME_CODE")
    state = frame.f_locals.get("row")
    _need(type(state) is dict and state.get("original") is owner
          and state.get("custody") is row["custody"],
          "NI_SAME_ORIGINAL_RECEIVER_ASSOCIATION")
    guard = exports.get("_assert_supported_receiver_helper_route_v2")
    _need(type(guard) is types.FunctionType and guard.__globals__ is vars(module),
          "NI_FIXED_RECEIVER_ROUTE_VERIFIER_SOURCE")
    _need(guard(original_row=state, helper_frame=frame) is None,
          "NI_FIXED_RECEIVER_ROUTE_VERIFIER_NONE_OR_RAISE")


def _state(original, custody):
    _need(type(original) is _OriginalAcceptedProducerInput,
          "NI_PRIVATE_ORIGINAL_PRODUCER_INPUT")
    item = _ACCEPTED.get(id(original))
    _need(type(item) is tuple and item[0] is original,
          "NI_PRODUCER_PRIVATE_ASSOCIATION_REQUIRED")
    row = item[1]
    _export_route(row, sys._getframe(1), PRODUCER_METHODS)
    _need(row["custody"] is custody, "NI_PRODUCER_SAME_ORIGINAL_CUSTODY")
    _receiver_call(row, original)
    _source(row)
    return row


class _OriginalAcceptedProducerInput:
    __slots__ = ()

    def __init__(self, marker):
        frame = sys._getframe(1)
        _need(marker is _SEAL
              and frame.f_code is produce_original_accepted_credential_custodian_input_v1.__code__
              and frame.f_globals is globals(), "NI_PRODUCER_PRIVATE_FACTORY_ONLY")


def _assert_original_accepted_input_v1(*, original_custody, original_accepted_input):
    _state(original_accepted_input, original_custody)
    return None


def _assert_original_selection_v1(*, original_custody, original_accepted_input,
        independent_selection_ref, independent_selection_raw):
    row = _state(original_accepted_input, original_custody)
    _none(row, "assert_original_offline_selection_v1",
        independent_selection_ref=independent_selection_ref,
        independent_selection_raw=independent_selection_raw)
    return None


def _assert_original_snapshot_v1(*, original_custody, original_accepted_input,
        original_anchor_inputs):
    row = _state(original_accepted_input, original_custody)
    _none(row, "assert_original_offline_snapshot_v1",
        original_anchor_inputs=original_anchor_inputs)
    return None


def _assert_original_pre_anchor_inputs_v1(*, original_custody, original_accepted_input,
        independent_selection_ref, independent_selection_raw, original_pre_anchor_inputs):
    row = _state(original_accepted_input, original_custody)
    _none(row, "assert_original_offline_pre_anchor_inputs_v1",
        independent_selection_ref=independent_selection_ref,
        independent_selection_raw=independent_selection_raw,
        original_pre_anchor_inputs=original_pre_anchor_inputs)
    return None


def _original_key_epoch_v1(*, original_custody, original_accepted_input):
    row = _state(original_accepted_input, original_custody)
    witness = _invoke_root(row, "original_offline_key_epoch_v1")
    _need(type(witness) is tuple and len(witness) == 3
          and type(witness[1]) is bytes and len(witness[1]) == 32
          and type(witness[2]) is int and witness[2] >= 0,
          "NI_ORIGINAL_OPAQUE_BORROWED_KEY_PUBLIC_EPOCH")
    # The Root supplier authenticates key origin, accepted public witness and
    # actual crypto/native/use-scope first. MAS custodian derives public-only
    # witness independently before its effect. No public DATA receives key.
    return witness


def _dos_path(value):
    _need(type(value) is str and value and "/" not in value
          and not value.startswith(("\\\\", "\\?", "\\.")),
          "NI_ORIGINAL_CANONICAL_DOS_PATH")
    drive, tail = ntpath.splitdrive(value)
    _need(len(drive) == 2 and drive[1] == ":" and "A" <= drive[0].upper() <= "Z"
          and tail.startswith("\\") and ntpath.normpath(value) == value,
          "NI_ORIGINAL_CANONICAL_DOS_PATH")
    parts = tail[1:].split("\\")
    _need(bool(parts) and all(part and part not in (".", "..")
          and not part.endswith((".", " "))
          and not any(c in part for c in '<>:"|?*')
          and all(ord(c) >= 32 for c in part) for part in parts),
          "NI_ORIGINAL_CANONICAL_DOS_PATH")
    reserved = {"CON", "PRN", "AUX", "NUL"} | {
        prefix + str(n) for prefix in ("COM", "LPT") for n in range(1, 10)}
    _need(all(part.split(".")[0].upper() not in reserved for part in parts),
          "NI_ORIGINAL_CANONICAL_DOS_PATH")
    return value


def _assert_original_intent_v1(*, original_custody, original_accepted_input,
        independent_statement_intent_ref, independent_statement_intent_raw,
        statement_ref, statement_raw, proof_member_id, envelope_member_id):
    row = _state(original_accepted_input, original_custody)
    paths = _invoke_root(row, "assert_original_offline_intent_v1",
        independent_statement_intent_ref=independent_statement_intent_ref,
        independent_statement_intent_raw=independent_statement_intent_raw,
        statement_ref=statement_ref, statement_raw=statement_raw,
        proof_member_id=proof_member_id, envelope_member_id=envelope_member_id)
    _need(type(paths) is tuple and len(paths) == 2, "NI_TWO_ORIGINAL_INTENT_PATHS")
    _need(ntpath.normcase(_dos_path(paths[0])) != ntpath.normcase(_dos_path(paths[1])),
          "NI_DISTINCT_ORIGINAL_INTENT_PATHS")
    return paths


def _replay_original_inputs_v1(*, original_custody, original_accepted_input):
    row = _state(original_accepted_input, original_custody)
    _none(row, "replay_original_offline_custodian_inputs_v1")
    return None


PRODUCER_METHODS = (
    "_assert_original_accepted_input_v1", "_assert_original_selection_v1",
    "_assert_original_snapshot_v1", "_original_key_epoch_v1",
    "_assert_original_intent_v1", "_replay_original_inputs_v1",
    "_assert_original_pre_anchor_inputs_v1")


def produce_original_accepted_credential_custodian_input_v1(*, original_custody,
        original_root_offline_context, original_fixed_source_loader,
        original_root_supplier_module, root_supplier_loader_role):
    """Only the fixed Root supplier's genuine retained factory reaches success."""
    module, member, exports = _installed(
        original_custody, PRODUCER_MODULE, PRODUCER_PATH)
    _need(module is sys.modules.get(__name__) and vars(module) is globals(),
          "NI_SAME_ACTUAL_PRODUCER_MODULE")
    root_exports = _root_code(original_fixed_source_loader,
        original_root_supplier_module, root_supplier_loader_role)
    frame = sys._getframe(1)
    factory = root_exports[ROOT_FACTORY][0]
    _need(frame.f_globals is vars(original_root_supplier_module)
          and frame.f_code is factory.__code__, "NI_FIXED_ROOT_PRODUCER_FACTORY_FRAME")
    functions = {}
    for name in ("produce_original_accepted_credential_custodian_input_v1",) + PRODUCER_METHODS:
        fn = exports.get(name)
        _need(type(fn) is types.FunctionType and fn.__globals__ is globals(),
              "NI_FIXED_INSTALLED_PRODUCER_EXPORT")
        functions[name] = _function_seal(fn)
    row = {"custody": original_custody, "producer_module": module,
           "producer_member": member, "producer_exports": functions,
           "root_context": original_root_offline_context,
           "root_loader": original_fixed_source_loader,
           "root_supplier": original_root_supplier_module,
           "root_role": root_supplier_loader_role, "root_exports": root_exports,
           "first_error": None, "owner": None}
    # Before retaining a context, the fixed actual Root Source must authenticate
    # its private context, full original Role/authority/issuer/action closure.
    _source(row)
    _none(row, "replay_original_offline_custodian_inputs_v1")
    receiver, _, receiver_exports = _installed(
        original_custody, RECEIVER_MODULE, RECEIVER_PATH)
    accept = receiver_exports.get("_accept_from_original_producer_v1")
    _need(type(accept) is types.FunctionType and accept.__globals__ is vars(receiver),
          "NI_FIXED_RECEIVER_FACTORY")
    original = _OriginalAcceptedProducerInput(_SEAL)
    row["owner"] = original
    _ACCEPTED[id(original)] = (original, row)
    try:
        result = accept(original_custody=original_custody,
                        original_accepted_input=original)
    except BaseException as error:
        row["first_error"] = error
        _record(error, ())
        raise
    _source(row)
    return result


__all__ = [
    "produce_original_accepted_credential_custodian_input_v1",
    "original_accepted_input_producer_failure_custody",
] + list(PRODUCER_METHODS)
