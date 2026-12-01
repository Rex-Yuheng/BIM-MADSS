"""Finite Ed25519 raw-statement codec; SOURCE_PROPOSED, never permission.

The actual independently provisioned policy must select this candidate before
protected use. Public observations, valid signatures, file hashes and module
names do not create P0/Actor/Store/cleanup/scientific/cold qualification.
No key is generated, no secret is emitted, and there is no algorithm fallback.
"""
import abc
import base64
import hashlib
import importlib.machinery
import json
import sys
import types

PROTOCOL_ID = "mas-local-ed25519-raw-statement/0.1-source-proposed"
PROTOCOL_SCHEMA = "mas-local-protocol-codec/0.1-source-proposed"
ISSUER_SCHEMA = "mas-local-issuer-binding/0.1-source-proposed"
POLICY_SCHEMA = "mas-local-protected-policy/0.1-source-proposed"
PROOF_SCHEMA = "mas-local-ed25519-proof/0.1-source-proposed"
ED25519_MODULE = "cryptography.hazmat.primitives.asymmetric.ed25519"
ROLES = frozenset(("installation", "actor", "cleanup", "scientific", "cold_recovery"))
BOUND_REFS = frozenset(("protocol_ref", "policy_ref", "issuer_binding_ref",
    "source_closure_ref", "trust_lineage_ref", "validity_policy_ref", "continuity_ref"))
GRANTS = frozenset(("installation", "actor", "cleanup", "scientific",
    "cold_recovery", "current", "release", "manuscript_claim"))
_STATEMENT_FIELDS = frozenset(("schema_version", "record_kind", "statement_id",
    "installation_id", "role", "policy_ref", "source_closure_ref",
    "verifier_source_ref", "issuer_binding_ref", "trust_lineage_ref",
    "validity_policy_ref", "continuity_ref", "payload", "schema_validation_grants"))
_ENVELOPE_FIELDS = frozenset(("schema_version", "record_kind", "statement_ref",
    "protocol_ref", "issuer_binding_ref", "proof_ref", "schema_validation_grants"))
__all__ = ("ProposedProtocolRefusal", "ProposedProtocolUnavailable",
    "inspect_proposed_protocol_data", "inspect_proposed_issuer_binding_data",
    "inspect_proposed_policy_data", "inspect_proposed_proof_data",
    "inspect_original_statement_proof_join",
    "verify_ed25519_message_mechanism_fixture",
    "verify_original_statement_signature_source_proposed")

class ProposedProtocolRefusal(ValueError):
    def __init__(self, code):
        self.code = code
        super().__init__(code)

class ProposedProtocolUnavailable(RuntimeError):
    def __init__(self, code):
        self.code = code
        self.actual_qualification = None
        super().__init__(code)

def _need(ok, code):
    if not ok:
        raise ProposedProtocolRefusal(code)

def _missing(ok, code):
    if not ok:
        raise ProposedProtocolUnavailable(code)

def _pairs(rows):
    result = {}
    for name, value in rows:
        _need(name not in result, "P0_PROPOSED_DUPLICATE_JSON_KEY")
        result[name] = value
    return result

def _number(token):
    raise ProposedProtocolRefusal("P0_PROPOSED_NONFINITE_OR_FLOAT_TOKEN")

def _object(raw):
    _need(type(raw) is bytes and bool(raw) and not raw.startswith(b"\xef\xbb\xbf"),
        "P0_PROPOSED_ORIGINAL_UTF8_BYTES")
    value = json.loads(raw.decode("utf-8", "strict"), object_pairs_hook=_pairs,
        parse_float=_number, parse_constant=_number)
    _need(type(value) is dict, "P0_PROPOSED_OBJECT")
    return value

def _closed(value, names, code):
    _need(type(value) is dict and set(value) == frozenset(names), code)

def _id(value):
    _need(type(value) is str and bool(value), "P0_PROPOSED_LITERAL_ID")
    return value

def _ref(value):
    _closed(value, ("member_id", "bytes", "sha256"), "P0_PROPOSED_RAW_REF_FIELDS")
    _id(value["member_id"])
    _need(type(value["bytes"]) is int and value["bytes"] > 0 and
        type(value["sha256"]) is str and len(value["sha256"]) == 64 and
        all(c in "0123456789abcdef" for c in value["sha256"]),
        "P0_PROPOSED_RAW_REF_PIN")
    return value

def _pin(raw):
    _need(type(raw) is bytes and bool(raw), "P0_PROPOSED_NONEMPTY_RAW")
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}

def _join(ref, raw):
    _ref(ref)
    _need({k: ref[k] for k in ("bytes", "sha256")} == _pin(raw),
        "P0_PROPOSED_ORIGINAL_RAW_PIN")
    return raw

def _grants(value):
    _closed(value, GRANTS, "P0_PROPOSED_NO_GRANTS_FIELDS")
    _need(all(value[name] is False for name in GRANTS), "P0_PROPOSED_GRANT_FORBIDDEN")

def _freeze(value):
    if type(value) is dict:
        return types.MappingProxyType({key: _freeze(item) for key, item in value.items()})
    if type(value) in (list, tuple):
        return tuple(_freeze(item) for item in value)
    return value

def _plain(value):
    if type(value) is types.MappingProxyType:
        return {key: _plain(item) for key, item in value.items()}
    if type(value) is tuple:
        return [_plain(item) for item in value]
    return value

def _base64(value, size):
    _need(type(value) is str, "P0_PROPOSED_BASE64_STRING")
    try:
        raw = base64.b64decode(value.encode("ascii"), validate=True)
    except (ValueError, UnicodeError) as original:
        raise ProposedProtocolRefusal("P0_PROPOSED_BASE64_REFUSAL") from original
    _need(len(raw) == size and base64.b64encode(raw).decode("ascii") == value,
        "P0_PROPOSED_BASE64_CANONICAL_SIZE")
    return raw

def inspect_proposed_protocol_data(raw):
    """Parse only this explicit candidate; never select it as current policy."""
    value = _object(raw)
    _closed(value, ("schema_version", "protocol_id", "algorithm", "message_format",
        "implementation_module", "schema_validation_grants"), "P0_PROPOSED_PROTOCOL_FIELDS")
    _need(value["schema_version"] == PROTOCOL_SCHEMA and
        value["protocol_id"] == PROTOCOL_ID and value["algorithm"] == "Ed25519" and
        value["message_format"] == "exact_original_statement_bytes" and
        value["implementation_module"] == ED25519_MODULE,
        "P0_PROPOSED_FIXED_PROTOCOL_REQUIRED")
    _grants(value["schema_validation_grants"])
    return _freeze(value)

def inspect_proposed_issuer_binding_data(raw):
    value = _object(raw)
    _closed(value, ("schema_version", "issuer_id", "public_key_base64",
        "public_key_sha256", "protocol_ref", "installation_id",
        "roles", "epoch", "schema_validation_grants"), "P0_PROPOSED_ISSUER_FIELDS")
    _need(value["schema_version"] == ISSUER_SCHEMA, "P0_PROPOSED_ISSUER_VERSION")
    for name in ("issuer_id", "installation_id"):
        _id(value[name])
    _ref(value["protocol_ref"])
    key = _base64(value["public_key_base64"], 32)
    _need(value["public_key_sha256"] == hashlib.sha256(key).hexdigest(),
        "P0_PROPOSED_PUBLIC_KEY_PIN")
    _need(type(value["roles"]) is list and bool(value["roles"]) and
        all(type(role) is str and role in ROLES for role in value["roles"]) and
        len(set(value["roles"])) == len(value["roles"]) and
        type(value["epoch"]) is int and value["epoch"] >= 0, "P0_PROPOSED_ISSUER_ROLE_EPOCH")
    _grants(value["schema_validation_grants"])
    return _freeze(value)

def inspect_proposed_policy_data(raw):
    value = _object(raw)
    _closed(value, ("schema_version", "policy_id", "installation_id",
        "protocol_ref", "issuer_binding_ref", "root_credential_ref", "role_bindings",
        "permitted_operations", "epoch", "schema_validation_grants"),
        "P0_PROPOSED_POLICY_FIELDS")
    _need(value["schema_version"] == POLICY_SCHEMA, "P0_PROPOSED_POLICY_VERSION")
    for name in ("policy_id", "installation_id"):
        _id(value[name])
    for name in ("protocol_ref", "issuer_binding_ref", "root_credential_ref"):
        _ref(value[name])
    _need(type(value["role_bindings"]) is dict and bool(value["role_bindings"]) and
        all(type(role) is str and role in ROLES for role in value["role_bindings"]),
        "P0_PROPOSED_POLICY_ROLE_BINDINGS")
    for role, row in value["role_bindings"].items():
        _closed(row, BOUND_REFS - {"policy_ref"}, "P0_PROPOSED_POLICY_BOUND_REFS")
        for ref in row.values():
            _ref(ref)
        _need(row["protocol_ref"] == value["protocol_ref"] and
            row["issuer_binding_ref"] == value["issuer_binding_ref"],
            "P0_PROPOSED_ROLE_PROTOCOL_ISSUER_JOIN")
    _need(type(value["permitted_operations"]) is list and
        all(type(operation) is str and operation for operation in value["permitted_operations"]) and
        len(set(value["permitted_operations"])) == len(value["permitted_operations"]) and
        type(value["epoch"]) is int and value["epoch"] >= 0, "P0_PROPOSED_OPERATION_EPOCH")
    _grants(value["schema_validation_grants"])
    return _freeze(value)

def inspect_proposed_proof_data(raw):
    value = _object(raw)
    _closed(value, ("schema_version", "protocol_id", "statement_ref",
        "issuer_binding_ref", "signature_base64", "schema_validation_grants"),
        "P0_PROPOSED_PROOF_FIELDS")
    _need(value["schema_version"] == PROOF_SCHEMA and value["protocol_id"] == PROTOCOL_ID,
        "P0_PROPOSED_PROOF_VERSION_PROTOCOL")
    _ref(value["statement_ref"]); _ref(value["issuer_binding_ref"])
    _base64(value["signature_base64"], 64)
    _grants(value["schema_validation_grants"])
    return _freeze(value)

def inspect_original_statement_proof_join(*, protocol_ref, protocol_raw,
        issuer_binding_ref, issuer_raw, policy_ref, policy_raw,
        statement_ref, statement_raw, envelope_ref, envelope_raw, proof_ref, proof_raw):
    """Pure original-byte joins; Root payload grammar remains owning Verifier's job."""
    for ref, raw in ((protocol_ref, protocol_raw), (issuer_binding_ref, issuer_raw),
            (policy_ref, policy_raw), (statement_ref, statement_raw),
            (envelope_ref, envelope_raw), (proof_ref, proof_raw)):
        _join(ref, raw)
    protocol = inspect_proposed_protocol_data(protocol_raw)
    issuer = inspect_proposed_issuer_binding_data(issuer_raw)
    policy = inspect_proposed_policy_data(policy_raw)
    proof = inspect_proposed_proof_data(proof_raw)
    statement, envelope = _object(statement_raw), _object(envelope_raw)
    _closed(statement, _STATEMENT_FIELDS, "P0_ORIGINAL_STATEMENT_TOP_FIELDS")
    _closed(envelope, _ENVELOPE_FIELDS, "P0_ORIGINAL_ENVELOPE_FIELDS")
    _need(statement["schema_version"] == "mas-local-acceptance-statement/0.1-source-proposed" and
        statement["record_kind"] == "offline_acceptance_statement" and
        envelope["schema_version"] == "mas-local-acceptance-envelope/0.1-source-proposed" and
        envelope["record_kind"] == "offline_authentication_envelope",
        "P0_ORIGINAL_ROOT_RECORD_VERSION")
    _grants(statement["schema_validation_grants"]); _grants(envelope["schema_validation_grants"])
    _need(type(statement["role"]) is str and statement["role"] in ROLES and
        type(statement["payload"]) is dict, "P0_ORIGINAL_ROLE_PAYLOAD")
    for name in _STATEMENT_FIELDS:
        if name.endswith("_ref"):
            _ref(statement[name])
    _need(envelope["statement_ref"] == statement_ref and envelope["proof_ref"] == proof_ref and
        envelope["protocol_ref"] == protocol_ref and envelope["issuer_binding_ref"] == issuer_binding_ref and
        proof["statement_ref"] == statement_ref and proof["issuer_binding_ref"] == issuer_binding_ref and
        issuer["protocol_ref"] == protocol_ref and
        policy["protocol_ref"] == protocol_ref and policy["issuer_binding_ref"] == issuer_binding_ref and
        issuer["installation_id"] == policy["installation_id"] == statement["installation_id"] and
        issuer["epoch"] == policy["epoch"] and statement["role"] in issuer["roles"],
        "P0_ORIGINAL_PROTOCOL_ISSUER_POLICY_SUBJECT_JOIN")
    _id(statement["statement_id"]); _id(statement["installation_id"])
    role = statement["role"]
    _need(role in policy["role_bindings"], "P0_PROPOSED_ROLE_POLICY_MISSING")
    expected = _plain(policy["role_bindings"][role])
    _need(statement["policy_ref"] == policy_ref and
        all(statement[name] == expected[name] for name in BOUND_REFS - {"protocol_ref", "policy_ref"}),
        "P0_ORIGINAL_ROLE_BOUND_REFS_JOIN")
    _need(proof_ref["member_id"] not in (statement_ref["member_id"], envelope_ref["member_id"]) and
        proof_raw is not statement_raw and proof_raw is not envelope_raw,
        "P0_ORIGINAL_NON_SELF_REFERENTIAL_PROOF")
    original_rows = ((protocol_ref, protocol_raw), (issuer_binding_ref, issuer_raw),
        (policy_ref, policy_raw), (statement_ref, statement_raw),
        (envelope_ref, envelope_raw), (proof_ref, proof_raw))
    _need(len({ref["member_id"] for ref, raw in original_rows}) == 6,
        "P0_ORIGINAL_DISTINCT_WIRE_MEMBERS")
    return _freeze({"original_rows": original_rows,
        "protocol": _plain(protocol), "issuer": _plain(issuer),
        "policy": _plain(policy), "proof": _plain(proof), "statement": statement,
        "statement_ref": statement_ref, "envelope_ref": envelope_ref,
        "proof_ref": proof_ref, "statement_raw": statement_raw,
        "schema_validation_grants": {name: False for name in GRANTS},
        "independent_protocol_selection": "NOT_DELIVERED",
        "root_payload_schema_validation": "NOT_PERFORMED_BY_THIS_CODEC",
        "protected_source_runtime_origin": "NOT_QUALIFIED_BY_THIS_CODEC"})

def _ed25519_class():
    # Never import/depend on an arbitrary module, path, provider or callback.
    # The ordinary mechanism parent must preload the fixed real implementation
    # under its complete original runtime custody. That is still not P0 trust.
    module = sys.modules.get(ED25519_MODULE)
    _missing(type(module) is types.ModuleType, "P0_FIXED_CRYPTO_IMPLEMENTATION_NOT_LOADED")
    namespace = vars(module)
    spec = namespace.get("__spec__")
    _need(type(spec) is importlib.machinery.ModuleSpec and
        type(spec.loader) is importlib.machinery.SourceFileLoader and
        spec.origin == namespace.get("__file__") and spec.name == ED25519_MODULE and
        sys.modules.get(spec.name) is module and type(namespace.get("__file__")) is str,
        "P0_FIXED_CRYPTO_GENUINE_MODULE_REQUIRED")
    cls = namespace.get("Ed25519PublicKey")
    _need(type(cls) in (type, abc.ABCMeta), "P0_FIXED_ED25519_CLASS_REQUIRED")
    # This engineering primitive explicitly grants no origin/authentication.
    # Protected use must retain actual implementation Source/native code via
    # the independently accepted bootstrap, not trust this name/type check.
    return cls

def _verify_message(public_key, signature, message):
    _need(type(public_key) is bytes and len(public_key) == 32 and
        type(signature) is bytes and len(signature) == 64 and type(message) is bytes,
        "P0_EXACT_ED25519_INPUT_BYTES")
    cls = _ed25519_class()
    key = cls.from_public_bytes(public_key)
    result = key.verify(signature, message)
    _need(result is None, "P0_ED25519_NONE_OR_ORIGINAL_RAISE")
    return _freeze({"signature_verified_by_loaded_implementation": True,
        "independent_acceptance": "NOT_ESTABLISHED",
        "protected_implementation_origin": "NOT_ESTABLISHED",
        "schema_validation_grants": {name: False for name in GRANTS}})

def verify_ed25519_message_mechanism_fixture(*, public_key, signature, message):
    """Public pure crypto fixture; existing test vectors only, no credentials."""
    return _verify_message(public_key, signature, message)

def verify_original_statement_signature_source_proposed(joined):
    """Verify exact raw statement, not parsed/canonicalized JSON or an envelope."""
    _need(type(joined) is types.MappingProxyType and
        joined.get("independent_protocol_selection") == "NOT_DELIVERED" and
        type(joined.get("statement_raw")) is bytes, "P0_PROPOSED_JOIN_OBSERVATION")
    rows = joined.get("original_rows")
    _need(type(rows) is tuple and len(rows) == 6 and
        all(type(row) is tuple and len(row) == 2 for row in rows),
        "P0_ORIGINAL_SIGNATURE_RAW_ROWS")
    args = {}
    for (ref, raw), (ref_name, raw_name) in zip(rows, (
            ("protocol_ref", "protocol_raw"), ("issuer_binding_ref", "issuer_raw"),
            ("policy_ref", "policy_raw"), ("statement_ref", "statement_raw"),
            ("envelope_ref", "envelope_raw"), ("proof_ref", "proof_raw"))):
        args[ref_name], args[raw_name] = _plain(ref), raw
    replayed = inspect_original_statement_proof_join(**args)
    _need(replayed["statement_raw"] is joined["statement_raw"] and
        _plain(replayed["statement_ref"]) == _plain(joined["statement_ref"]),
        "P0_ORIGINAL_SIGNATURE_JOIN_REPLAY")
    proof, issuer = replayed["proof"], replayed["issuer"]
    result = _verify_message(_base64(issuer["public_key_base64"], 32),
        _base64(proof["signature_base64"], 64), joined["statement_raw"])
    return _freeze({**_plain(result), "statement_ref": _plain(joined["statement_ref"]),
        "issuer_binding_ref": _plain(proof["issuer_binding_ref"]),
        "message_format": "exact_original_statement_bytes"})
