"""Finite custodian mechanics. No independently accepted input is manufactured.

The fixed independent receiving Source is a separate, explicitly selected
origin; delivered Source alone is not independently accepted input. Its genuine accepted input, not a dict/status/hash, authorizes each
action. This module borrows its original key; it never reads or generates keys.
"""
import abc
import hashlib
import ntpath
import sys
import types
from . import installed_package_closure as catalog
from . import local_offline_protocol_codec_source_proposed as codec

INTAKE_MODULE = "mas_installed_product.local_original_independent_custodian_intake"
INTAKE_CLASS = "OriginalAcceptedCredentialCustodianInput"
SELECTION_REQUIREMENTS = (
    "actual_authority_evidence_ref", "actual_original_Root_role_qualification_binding_ref",
    "accepted_protocol_ref", "accepted_issuer_binding_ref", "accepted_policy_ref",
    "accepted_verifier_Source_closure_ref", "accepted_bootstrap_Source_ref",
    "accepted_crypto_runtime_native_closure_ref", "accepted_use_scope_ref",
    "accepted_validity_original_ref", "accepted_continuity_original_ref")
INTAKE_METHODS = ("assert_original_selection_v1", "assert_original_snapshot_v1",
    "original_key_epoch_v1", "assert_original_intent_v1", "replay_original_inputs_v1",
    "assert_original_pre_anchor_inputs_v1")
LOCAL_MUTABLE_STATE_NAMES = ("_CUSTODIANS", "_CUSTODIAN_FAILURES")
_CUSTODIANS = {}
_CUSTODIAN_FAILURES = {}
_SEAL = object()

def _need(value, code):
    if not value:
        raise codec.ProposedProtocolRefusal(code)

def _missing(value, code):
    if not value:
        raise codec.ProposedProtocolUnavailable(code)

def _pair(custody, reference, raw):
    codec._join(codec._plain(reference), raw)
    _need(custody.member_raw(reference["member_id"]) is raw,
        "P0_CUSTODIAN_ORIGINAL_RAW_IDENTITY")
    return (reference["member_id"], reference["bytes"], reference["sha256"])

def _source(row):
    module = sys.modules.get(INTAKE_MODULE)
    _missing(type(module) is types.ModuleType, "P0_INDEPENDENT_RECEIVING_SOURCE_NOT_DELIVERED")
    _need(module is row["module"], "P0_INDEPENDENT_RECEIVING_MODULE_DRIFT")
    exports = dict(catalog.assert_installed_source_exports(
        custody=row["custody"], member_id=row["member"], module=module))
    cls = exports.get(INTAKE_CLASS)
    _need(type(cls) is type and cls is row["class"] and type(row["input"]) is cls,
        "P0_GENUINE_INDEPENDENT_ACCEPTED_INPUT_REQUIRED")
    for name in INTAKE_METHODS:
        fn = vars(cls).get(name)
        _need(type(fn) is types.FunctionType and fn.__globals__ is vars(module) and
            fn is row["functions"][name][0] and fn.__code__ is row["functions"][name][1],
            "P0_INDEPENDENT_RECEIVING_CODE_DRIFT")
    row["custody"].replay()

def _record(first, secondary, partial=()):
    prior = _CUSTODIAN_FAILURES.get(id(first))
    errors = list(prior[1]) if prior is not None and prior[0] is first else []
    for error in secondary:
        if error is not first and all(error is not old for old in errors):
            errors.append(error)
    outputs = prior[2] if prior is not None and prior[0] is first else ()
    _CUSTODIAN_FAILURES[id(first)] = (first, tuple(errors), outputs + tuple(partial))

def original_custodian_failure_custody(original_error):
    row = _CUSTODIAN_FAILURES.get(id(original_error))
    if row is None or row[0] is not original_error:
        return None
    return {"first": row[0], "secondary": row[1], "partial_outputs": row[2]}

def _invoke(row, name, **kwargs):
    _source(row)
    first, secondary, result = None, [], None
    try:
        result = row["functions"][name][0](row["input"],
            original_custody=row["custody"], **kwargs)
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
    _need(_invoke(row, name, **kwargs) is None, "P0_INDEPENDENT_RECEIVER_NONE_OR_RAISE")

def _state(owner, custody):
    _need(type(owner) is OriginalLocalCredentialCustodian,
        "P0_ORIGINAL_CUSTODIAN_CLASS_REQUIRED")
    item = _CUSTODIANS.get(id(owner))
    _need(type(item) is tuple and item[0] is owner,
        "P0_PRIVATE_ORIGINAL_CUSTODIAN_REQUIRED")
    row = item[1]
    _need(row["custody"] is custody, "P0_CUSTODIAN_SAME_CUSTODY")
    _source(row)
    return row

def _public_key_witness(row):
    # The receiving Source owns actual independent origin and current epoch.
    witness = _invoke(row, "original_key_epoch_v1")
    _need(type(witness) is tuple and len(witness) == 3 and
        type(witness[1]) is bytes and len(witness[1]) == 32 and
        type(witness[2]) is int and witness[2] >= 0,
        "P0_ORIGINAL_OPAQUE_KEY_PUBLIC_EPOCH_WITNESS")
    key, public, epoch = witness
    module = sys.modules.get("cryptography.hazmat.primitives.asymmetric.ed25519")
    _missing(type(module) is types.ModuleType, "P0_ACTUAL_SIGNING_RUNTIME_NOT_DELIVERED")
    expected = vars(module).get("Ed25519PrivateKey")
    # Source/runtime/native closure is authenticated by the fixed receiver;
    # key's abstract class or public hash alone does not confer that authority.
    _need(type(expected) is abc.ABCMeta,
        "P0_EXACT_ED25519_PRIVATE_CLASS_REQUIRED")
    _need(isinstance(key, expected), "P0_ORIGINAL_ED25519_KEY_REQUIRED")
    # Public-only derivation joins the actual borrowed key before any signing.
    # The fixed receiver authenticates this exact crypto/native implementation.
    actual_public = key.public_key().public_bytes_raw()
    _need(type(actual_public) is bytes and len(actual_public) == 32 and
        actual_public == public, "P0_ORIGINAL_PRIVATE_PUBLIC_KEY_JOIN")
    _none(row, "replay_original_inputs_v1")
    return key, public, epoch

def _fixed_emission_caller(row, owner, name):
    custody = row["custody"]
    module_name = "mas_installed_product.local_offline_trust_provisioner_source_proposed"
    module = sys.modules.get(module_name)
    _need(type(module) is types.ModuleType, "P0_GENUINE_FIXED_EMITTER_MODULE")
    selected = tuple(member for member in custody.parsed.data["members"]
        if member["classification"] == "installed_source" and
        member["relative_path"] ==
            "mas_installed_product/local_offline_trust_provisioner_source_proposed.py")
    _need(len(selected) == 1, "P0_FIXED_EMITTER_SOURCE_MEMBER")
    exports = dict(catalog.assert_installed_source_exports(custody=custody,
        member_id=selected[0]["member_id"], module=module))
    emitter = exports.get("emit_original_offline_acceptance_v1")
    call = vars(module).get("_custodian_call")
    frame = sys._getframe(2)
    _need(type(call) is types.FunctionType and call.__globals__ is vars(module) and
        frame.f_code is call.__code__ and frame.f_globals is vars(module) and
        frame.f_locals.get("name") == name and type(frame.f_locals.get("row")) is dict and
        frame.f_locals["row"]["original"] is owner and
        frame.f_locals["row"]["custody"] is custody and
        type(emitter) is types.FunctionType and emitter.__globals__ is vars(module) and
        type(frame.f_back) is types.FrameType and
        frame.f_back.f_code is emitter.__code__ and frame.f_back.f_globals is vars(module),
        "P0_FIXED_ORIGINAL_EMISSION_EFFECT_CALLER")
    return None


def _fixed_pre_anchor_caller(row, owner):
    """Only held original provisioner factory/replay may ask for phase1 proof."""
    custody = row["custody"]
    module = sys.modules.get(
        "mas_installed_product.local_offline_trust_provisioner_source_proposed")
    _need(type(module) is types.ModuleType, "P0_GENUINE_PRE_ANCHOR_PROVISIONER_MODULE")
    selected = tuple(member for member in custody.parsed.data["members"]
        if member["classification"] == "installed_source" and
        member["relative_path"] ==
            "mas_installed_product/local_offline_trust_provisioner_source_proposed.py")
    _need(len(selected) == 1, "P0_PRE_ANCHOR_PROVISIONER_SOURCE_MEMBER")
    exports = dict(catalog.assert_installed_source_exports(custody=custody,
        member_id=selected[0]["member_id"], module=module))
    factory = exports.get("borrow_original_pre_anchor_credential_custody_v1")
    call = vars(module).get("_custodian_call")
    replay = vars(module).get("_selection_replay")
    frame = sys._getframe(2)
    _need(type(factory) is types.FunctionType and factory.__globals__ is vars(module) and
        type(call) is types.FunctionType and call.__globals__ is vars(module) and
        type(replay) is types.FunctionType and replay.__globals__ is vars(module) and
        frame.f_code is call.__code__ and frame.f_globals is vars(module) and
        type(frame.f_locals.get("name")) is str and
        frame.f_locals["name"] == "assert_original_pre_anchor_inputs_v1" and
        type(frame.f_locals.get("row")) is dict and
        frame.f_locals["row"].get("original") is owner and
        frame.f_locals["row"].get("custody") is custody and
        type(frame.f_back) is types.FrameType and
        frame.f_back.f_globals is vars(module) and
        (frame.f_back.f_code is factory.__code__ or
         frame.f_back.f_code is replay.__code__),
        "P0_FIXED_PRE_ANCHOR_FACTORY_OR_REPLAY_CALLER")
    return None

def _invoke_pre_anchor_receiver(row, *, independent_selection_ref,
        independent_selection_raw, original_pre_anchor_inputs):
    """Fixed proposed Root ABI; missing actual Source never becomes None."""
    _source(row)
    function = vars(row["class"]).get("assert_original_pre_anchor_inputs_v1")
    _missing(type(function) is types.FunctionType,
        "P0_ROOT_FIXED_PRE_ANCHOR_RECEIVER_ABI_NOT_DELIVERED")
    _need(function.__globals__ is vars(row["module"]),
        "P0_ORIGINAL_PRE_ANCHOR_RECEIVER_GLOBALS")
    original_code = function.__code__
    first, secondary, result = None, [], None
    try:
        result = function(row["input"], original_mas_custody=row["custody"],
            independent_selection_ref=independent_selection_ref,
            independent_selection_raw=independent_selection_raw,
            original_pre_anchor_inputs=original_pre_anchor_inputs)
    except BaseException as error:
        first = error
    finally:
        try:
            _source(row)
            _need(vars(row["class"]).get("assert_original_pre_anchor_inputs_v1")
                is function and function.__code__ is original_code,
                "P0_ORIGINAL_PRE_ANCHOR_RECEIVER_CODE_DRIFT")
        except BaseException as error:
            if first is None:
                first = error
            elif error is not first:
                secondary.append(error)
    if first is not None:
        _record(first, secondary)
        raise first
    _need(result is None, "P0_PRE_ANCHOR_RECEIVER_NONE_OR_ORIGINAL_RAISE")
    return None

class OriginalLocalCredentialCustodian:
    __slots__ = ("__weakref__",)
    def __init__(self, marker):
        frame = sys._getframe(1)
        _need(marker is _SEAL and
            frame.f_code is retain_original_credential_custodian_v1.__code__ and
            frame.f_globals is globals(), "P0_FIXED_CUSTODIAN_FACTORY_REQUIRED")

    def assert_independent_selection_originals_v1(self, *, original_custody,
            independent_selection_ref, independent_selection_raw):
        row = _state(self, original_custody)
        value = _pair(original_custody, independent_selection_ref, independent_selection_raw)
        _need(value == row["selection_value"] and
            independent_selection_ref is row["selection_ref"] and
            independent_selection_raw is row["selection_raw"], "P0_SELECTION_ORIGINAL_IDENTITY")
        _none(row, "assert_original_selection_v1",
            independent_selection_ref=independent_selection_ref,
            independent_selection_raw=independent_selection_raw)
        return None

    def assert_original_anchor_inputs_v1(self, *, original_custody, original_anchor_inputs):
        row = _state(self, original_custody)
        _need(type(original_anchor_inputs) is types.MappingProxyType,
            "P0_ORIGINAL_ANCHOR_SNAPSHOT_REQUIRED")
        _none(row, "assert_original_snapshot_v1", original_anchor_inputs=original_anchor_inputs)
        return None


    def assert_original_pre_anchor_inputs_v1(self, *, original_custody,
            independent_selection_ref, independent_selection_raw,
            original_pre_anchor_inputs):
        row = _state(self, original_custody)
        _fixed_pre_anchor_caller(row, self)
        _need(type(original_pre_anchor_inputs) is types.MappingProxyType,
            "P0_ORIGINAL_PRE_ANCHOR_SEVEN_REQUIRED")
        value = _pair(original_custody, independent_selection_ref, independent_selection_raw)
        _need(value == row["selection_value"] and
            independent_selection_ref is row["selection_ref"] and
            independent_selection_raw is row["selection_raw"],
            "P0_PRE_ANCHOR_SELECTION_ORIGINAL_IDENTITY")
        return _invoke_pre_anchor_receiver(row,
            independent_selection_ref=independent_selection_ref,
            independent_selection_raw=independent_selection_raw,
            original_pre_anchor_inputs=original_pre_anchor_inputs)

    def original_public_issuer_epoch_v1(self, *, original_custody):
        row = _state(self, original_custody)
        key, public, epoch = _public_key_witness(row)
        # No private key escapes into public diagnostics or Anchor vars.
        return (public, epoch)

    def assert_original_statement_intent_v1(self, *, original_custody,
            independent_statement_intent_ref, independent_statement_intent_raw,
            statement_ref, statement_raw, proof_member_id, envelope_member_id):
        row = _state(self, original_custody)
        _pair(original_custody, independent_statement_intent_ref, independent_statement_intent_raw)
        _pair(original_custody, statement_ref, statement_raw)
        result = _invoke(row, "assert_original_intent_v1",
            independent_statement_intent_ref=independent_statement_intent_ref,
            independent_statement_intent_raw=independent_statement_intent_raw,
            statement_ref=statement_ref, statement_raw=statement_raw,
            proof_member_id=proof_member_id, envelope_member_id=envelope_member_id)
        # Exact original receiving result: two pre-authorized CreateNew DOS paths.
        _need(type(result) is tuple and len(result) == 2 and
            all(type(path) is str and ntpath.isabs(path) and
                ntpath.normpath(path) == path and "/" not in path and
                not path.startswith("\\\\") for path in result) and result[0] != result[1],
            "P0_ORIGINAL_PUBLICATION_DOS_PATHS")
        token = _pair(original_custody, independent_statement_intent_ref,
            independent_statement_intent_raw)
        old = row["intents"].get(token)
        value = (independent_statement_intent_ref, independent_statement_intent_raw,
            statement_ref, statement_raw, proof_member_id, envelope_member_id, result)
        if old is not None:
            _need(all(a is b for a, b in zip(old[:4], value[:4])) and old[4:] == value[4:],
                "P0_ORIGINAL_INTENT_CONFLICT")
        else:
            row["intents"][token] = value
        return None

    def sign_original_statement_once_v1(self, *, original_custody,
            independent_statement_intent_ref, independent_statement_intent_raw,
            statement_ref, statement_raw):
        row = _state(self, original_custody)
        _fixed_emission_caller(row, self, "sign_original_statement_once_v1")
        token = _pair(original_custody, independent_statement_intent_ref,
            independent_statement_intent_raw)
        intent = row["intents"].get(token)
        _need(intent is not None and all(a is b for a, b in zip(intent[:4], (
            independent_statement_intent_ref, independent_statement_intent_raw,
            statement_ref, statement_raw))), "P0_ACCEPTED_ORIGINAL_INTENT_BEFORE_SIGN")
        self.assert_original_statement_intent_v1(original_custody=original_custody,
            independent_statement_intent_ref=independent_statement_intent_ref,
            independent_statement_intent_raw=independent_statement_intent_raw,
            statement_ref=statement_ref, statement_raw=statement_raw,
            proof_member_id=intent[4], envelope_member_id=intent[5])
        prior = row["signatures"].get(token)
        if prior is not None:
            if prior[1] is not None:
                raise prior[1]
            _missing(prior[0] is not None, "P0_SIGN_ONCE_ORIGINAL_DISPOSITION_UNKNOWN")
            return prior[0]
        key, public, epoch = _public_key_witness(row)
        row["signatures"][token] = (None, None)
        first, secondary, signature = None, [], None
        try:
            # Exact actual key operation, no callback, no generation or serialization.
            signature = key.sign(statement_raw)
            _need(type(signature) is bytes and len(signature) == 64,
                "P0_ACTUAL_SIGNATURE_SIXTYFOUR")
            codec._verify_message(public, signature, statement_raw)
        except BaseException as error:
            first = error
        finally:
            try:
                _none(row, "replay_original_inputs_v1")
            except BaseException as error:
                if first is None:
                    first = error
                elif error is not first:
                    secondary.append(error)
        row["signatures"][token] = (signature, first)
        if first is not None:
            _record(first, secondary)
            raise first
        return signature

    def publish_original_public_members_once_v1(self, *, original_custody,
            independent_statement_intent_ref, independent_statement_intent_raw,
            original_public_members):
        row = _state(self, original_custody)
        _fixed_emission_caller(row, self, "publish_original_public_members_once_v1")
        token = _pair(original_custody, independent_statement_intent_ref,
            independent_statement_intent_raw)
        intent = row["intents"].get(token)
        _need(intent is not None and type(original_public_members) is tuple and
            len(original_public_members) == 2, "P0_ORIGINAL_INTENT_PUBLICATION_REQUIRED")
        for index, pair in enumerate(original_public_members):
            _need(type(pair) is tuple and len(pair) == 2, "P0_PUBLICATION_ORIGINAL_PAIR")
            codec._join(codec._plain(pair[0]), pair[1])
            _need(pair[0]["member_id"] == intent[4 + index], "P0_PUBLICATION_ACCEPTED_MEMBER_ID")
        signature = row["signatures"].get(token)
        _need(signature is not None and signature[0] is not None and signature[1] is None,
            "P0_SUCCESSFUL_ORIGINAL_SIGN_BEFORE_PUBLICATION")
        self.assert_original_statement_intent_v1(original_custody=original_custody,
            independent_statement_intent_ref=independent_statement_intent_ref,
            independent_statement_intent_raw=independent_statement_intent_raw,
            statement_ref=intent[2], statement_raw=intent[3],
            proof_member_id=intent[4], envelope_member_id=intent[5])
        proof = codec._object(original_public_members[0][1])
        _need(codec._base64(proof["signature_base64"], 64) == signature[0],
            "P0_ORIGINAL_SIGNED_PROOF_PUBLICATION")
        old = row["publications"].get(token)
        if old is not None:
            _need(all(expected[0] is actual[0] and expected[1] is actual[1]
                for expected, actual in zip(old["pairs"], original_public_members)),
                "P0_IMMUTABLE_PUBLICATION_CONFLICT")
            if old["first"] is not None:
                raise old["first"]
            _missing(old["returned"], "P0_PUBLICATION_ORIGINAL_DISPOSITION_UNKNOWN")
            return old["pairs"]
        attempt = {"pairs": original_public_members, "first": None,
            "returned": False, "partial": []}
        row["publications"][token] = attempt
        first, secondary = None, []
        try:
            for (reference, raw), path in zip(original_public_members, intent[6]):
                stream = None
                created = {"expected_ref": reference, "path": path,
                    "file_create_returned": False, "written_bytes": None,
                    "full_write_returned": None, "flush_returned": None,
                    "write_close_attempted": False, "write_close_returned": None,
                    "readback_full_EOF_and_raw_match": None,
                    "readback_close_attempted": False, "readback_close_returned": None,
                    "completion": "UNKNOWN_NOT_OBSERVED",
                    "physical_output_qualification": "NOT_OBSERVED_HERE"}
                try:
                    stream = open(path, "xb")
                    created["file_create_returned"] = True
                    # Retain the actual created path before the first write.
                    # Expected ref is not a measured completed file pin.
                    attempt["partial"].append(types.MappingProxyType(created))
                    written = stream.write(raw)
                    created["written_bytes"] = written if type(written) is int else None
                    _need(written == len(raw), "P0_PUBLICATION_FULL_WRITE")
                    created["full_write_returned"] = True
                    stream.flush()
                    created["flush_returned"] = True
                except BaseException as error:
                    first = error
                finally:
                    if stream is not None:
                        created["write_close_attempted"] = True
                        try:
                            stream.close()
                            created["write_close_returned"] = True
                        except BaseException as error:
                            if first is None:
                                first = error
                            elif error is not first:
                                secondary.append(error)
                if first is not None:
                    break
                readback = None
                try:
                    readback = open(path, "rb")
                    actual = readback.read()
                    _need(readback.read(1) == b"" and actual == raw,
                        "P0_ACTUAL_PUBLICATION_READBACK_EOF")
                    created["readback_full_EOF_and_raw_match"] = True
                except BaseException as error:
                    first = error
                finally:
                    if readback is not None:
                        created["readback_close_attempted"] = True
                        try:
                            readback.close()
                            created["readback_close_returned"] = True
                        except BaseException as error:
                            if first is None:
                                first = error
                            elif error is not first:
                                secondary.append(error)
                if first is not None:
                    break
                created["completion"] = "FULL_RAW_READBACK_AND_NORMAL_CLOSE_OBSERVED"
            if first is not None:
                raise first
            attempt["returned"] = True
        except BaseException as error:
            if first is None:
                first = error
            elif error is not first:
                secondary.append(error)
        finally:
            try:
                _none(row, "replay_original_inputs_v1")
            except BaseException as error:
                if first is None:
                    first = error
                elif error is not first:
                    secondary.append(error)
        attempt["first"] = first
        if first is not None:
            _record(first, secondary, attempt["partial"])
            raise first
        return original_public_members

    def replay_original_credentials_v1(self, *, original_custody):
        row = _state(self, original_custody)
        _none(row, "replay_original_inputs_v1")
        return None

def inspect_original_independent_custodian_intake_source_data_v1(*,
        independent_selection_requirements, original_members):
    """Lossless unqualified shape observation, never an acceptance parser."""
    _need(type(independent_selection_requirements) is types.MappingProxyType and
        all(type(key) is str for key in independent_selection_requirements) and
        set(independent_selection_requirements) == set(SELECTION_REQUIREMENTS),
        "P0_FINITE_INDEPENDENT_REQUIREMENTS_ELEVEN")
    _need(type(original_members) is tuple and len(original_members) == 11,
        "P0_REQUIREMENTS_ORIGINAL_ELEVEN_ROWS")
    ids = []
    for index, name in enumerate(SELECTION_REQUIREMENTS):
        reference = independent_selection_requirements[name]
        pair = original_members[index]
        _need(type(pair) is tuple and len(pair) == 2 and pair[0] is reference,
            "P0_REQUIREMENTS_ORIGINAL_REF_OBJECT")
        codec._join(codec._plain(reference), pair[1])
        ids.append(reference["member_id"])
    _need(len(set(ids)) == 11, "P0_REQUIREMENTS_NONCYCLIC_DISTINCT_ORIGINALS")
    return types.MappingProxyType({
        "requirements": independent_selection_requirements, "original_members": original_members,
        "independent_acceptance": "NOT_ESTABLISHED_BY_SHAPE",
        "schema_validation_grants": codec._freeze({name: False for name in codec.GRANTS})})

def retain_original_credential_custodian_v1(*, original_custody,
        independent_receiving_member_id, original_independent_input,
        independent_selection_ref, independent_selection_raw):
    _need(type(original_custody) is vars(catalog).get("LocalClosureCustody"),
        "P0_GENUINE_ORIGINAL_CLOSURE_CUSTODY_REQUIRED")
    module = sys.modules.get(INTAKE_MODULE)
    _missing(type(module) is types.ModuleType, "P0_INDEPENDENT_RECEIVING_SOURCE_NOT_DELIVERED")
    exports = dict(catalog.assert_installed_source_exports(custody=original_custody,
        member_id=independent_receiving_member_id, module=module))
    cls = exports.get(INTAKE_CLASS)
    _need(type(cls) is type and type(original_independent_input) is cls,
        "P0_GENUINE_INDEPENDENT_ACCEPTED_INPUT_REQUIRED")
    functions = {}
    for name in INTAKE_METHODS:
        fn = vars(cls).get(name)
        _need(type(fn) is types.FunctionType and fn.__globals__ is vars(module),
            "P0_FIXED_INDEPENDENT_RECEIVING_METHOD")
        functions[name] = (fn, fn.__code__)
    row = {"custody": original_custody, "module": module,
        "member": independent_receiving_member_id, "class": cls,
        "input": original_independent_input, "functions": functions,
        "selection_ref": independent_selection_ref, "selection_raw": independent_selection_raw,
        "selection_value": _pair(original_custody, independent_selection_ref,
            independent_selection_raw), "intents": {}, "signatures": {}, "publications": {}}
    _none(row, "assert_original_selection_v1",
        independent_selection_ref=independent_selection_ref,
        independent_selection_raw=independent_selection_raw)
    _none(row, "replay_original_inputs_v1")
    result = OriginalLocalCredentialCustodian(_SEAL)
    _CUSTODIANS[id(result)] = (result, row)
    return result

__all__ = ["OriginalLocalCredentialCustodian", "retain_original_credential_custodian_v1",
    "original_custodian_failure_custody",
    "inspect_original_independent_custodian_intake_source_data_v1"]
