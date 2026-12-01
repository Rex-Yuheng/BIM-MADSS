"""Immutable P0 candidate observations, not a provisioned trust anchor.

Pure DATA APIs retain original bytes/ref objects and enforce finite declared
policy/subject/role/epoch joins. They never create Entry's accepted Anchor,
a Store, an Actor, a validity clock or a new authentication role map.
The protected installation/issuer bootstrap and its Entry delegation remain
separate Source integration. Missing evidence does not prevent these parsers.
"""
import hashlib
import types
from . import local_offline_protocol_codec_source_proposed as codec

ROOT_CONTRACT_PINS = types.MappingProxyType({
    "schema": (16477, "f021c5c91e0054216f386744e6ea770bf7468a307d3b3628a92c1eeaa976055a"),
    "abi": (10920, "1ab99c975a31fc3c936d5e715bb1db678eddb2d8c2ff45c1468655c6e7ba873e"),
    "contract": (12697, "623e82a7be2c60046caa8d81d903e3363b2a5a0c2e456c1c286d50eff18185b2"),
})
VALIDITY_SCHEMA = "mas-local-proposed-validity-policy/0.1-source-proposed"
ANCHOR_SNAPSHOT_FIELDS = ("contract_id", "installation_id", "actor_id",
    "anchor_refs", "anchor_raws", "role_bindings", "store_directory",
    "store_policy", "policy_module", "policy_member_id", "namespace_module",
    "namespace_member_id", "persistent_store", "scope", "pre_store_actor_ref",
    "pre_store_actor_raw")
AUTHENTICATION_MAP_ROLES = ("installation", "actor", "cleanup", "scientific")
__all__ = ("OriginalOfflineTrustCandidate", "prepare_original_offline_trust_candidate_v1",
    "replay_original_offline_trust_candidate_v1", "inspect_original_role_policy_v1",
    "inspect_original_operation_policy_v1", "authenticate_original_statement_candidate_v1",
    "candidate_interface_status_v1", "OriginalProtectedCredentialCustody",
    "provision_original_local_anchor_v1", "assert_original_anchor_custody_v1",
    "assert_original_protected_statement_v1", "assert_original_protected_validity_v1",
    "assert_original_protected_operation_v1", "emit_original_offline_acceptance_v1",
    "form_original_statement_proof_envelope_source_data_v1", "protected_custody_failure",
    "borrow_original_pre_anchor_credential_custody_v1", "assert_original_pre_anchor_custody_v1")
_CONSTRUCT = object()

def _need(ok, code):
    if not ok:
        raise codec.ProposedProtocolRefusal(code)

def _missing(ok, code):
    if not ok:
        raise codec.ProposedProtocolUnavailable(code)

def _grant_free(**fields):
    return codec._freeze({**fields, "qualification": "SOURCE_PROPOSED",
        "schema_validation_grants": {name: False for name in codec.GRANTS}})

def _root_rows(rows):
    _need(type(rows) is tuple and len(rows) == 3, "P0_ROOT_THREE_ORIGINALS_REQUIRED")
    result = {}
    for row in rows:
        _need(type(row) is tuple and len(row) == 3, "P0_ROOT_ORIGINAL_ROW")
        name, ref, raw = row
        _need(type(name) is str and name in ROOT_CONTRACT_PINS and name not in result,
            "P0_ROOT_EXACT_CONTRACT_MEMBER")
        codec._join(ref, raw)
        _need((len(raw), hashlib.sha256(raw).hexdigest()) == ROOT_CONTRACT_PINS[name],
            "P0_ROOT_CONTRACT_ORIGINAL_PIN")
        result[name] = row
    _need(set(result) == set(ROOT_CONTRACT_PINS), "P0_ROOT_ORIGINALS_COMPLETE")
    return tuple(result[name] for name in ("schema", "abi", "contract"))

def _members(rows):
    _need(type(rows) is tuple and bool(rows), "P0_ORIGINAL_MEMBER_TUPLE")
    result = {}
    for row in rows:
        _need(type(row) is tuple and len(row) == 2, "P0_ORIGINAL_REF_RAW_ROW")
        ref, raw = row
        codec._join(ref, raw)
        member_id = ref["member_id"]
        _need(member_id not in result, "P0_ORIGINAL_DUPLICATE_MEMBER")
        result[member_id] = row
    return result

def _validity(raw):
    value = codec._object(raw)
    codec._closed(value, ("schema_version", "installation_id", "issuer_id",
        "issuer_binding_ref", "protocol_ref", "role_epochs",
        "revoked_issuer_ids", "schema_validation_grants"), "P0_DECLARED_VALIDITY_FIELDS")
    _need(value["schema_version"] == VALIDITY_SCHEMA, "P0_DECLARED_VALIDITY_VERSION")
    codec._id(value["installation_id"]); codec._id(value["issuer_id"])
    for name in ("issuer_binding_ref", "protocol_ref"):
        codec._ref(value[name])
    _need(type(value["role_epochs"]) is dict and bool(value["role_epochs"]) and
        all(type(role) is str and role in codec.ROLES for role in value["role_epochs"]),
        "P0_DECLARED_VALIDITY_ROLES")
    for row in value["role_epochs"].values():
        codec._closed(row, ("first_epoch", "last_epoch"), "P0_DECLARED_EPOCH_FIELDS")
        _need(type(row["first_epoch"]) is int and type(row["last_epoch"]) is int and
            0 <= row["first_epoch"] <= row["last_epoch"], "P0_DECLARED_EPOCH_RANGE")
    revoked = value["revoked_issuer_ids"]
    _need(type(revoked) is list and all(type(item) is str and item for item in revoked)
        and len(set(revoked)) == len(revoked), "P0_DECLARED_REVOCATION_IDS")
    codec._grants(value["schema_validation_grants"])
    return codec._freeze(value)

class OriginalOfflineTrustCandidate:
    """Source-owned immutable DATA carrier; construction is never acceptance."""
    __slots__ = ("_rows", "_root_rows", "_snapshots", "_root_snapshots",
        "_ids", "_protocol", "_issuer", "_policy", "_validity")

    def __init__(self, marker, *, rows, root_rows, ids, documents):
        _need(marker is _CONSTRUCT, "P0_USE_ORIGINAL_CANDIDATE_FACTORY")
        object.__setattr__(self, "_rows", rows)
        object.__setattr__(self, "_root_rows", root_rows)
        object.__setattr__(self, "_snapshots", tuple(codec._freeze(ref) for ref, raw in rows))
        object.__setattr__(self, "_root_snapshots",
            tuple(codec._freeze(ref) for name, ref, raw in root_rows))
        object.__setattr__(self, "_ids", ids)
        for name, value in documents.items():
            object.__setattr__(self, "_" + name, value)

    def __setattr__(self, name, value):
        raise codec.ProposedProtocolRefusal("P0_CANDIDATE_FIELDS_IMMUTABLE")

    def original_member_v1(self, member_id):
        replay_original_offline_trust_candidate_v1(self)
        _need(type(member_id) is str, "P0_EXACT_ORIGINAL_MEMBER_ID")
        for ref, raw in self._rows:
            if ref["member_id"] == member_id:
                return ref, raw
        raise codec.ProposedProtocolUnavailable("P0_ORIGINAL_MEMBER_NOT_DELIVERED")

def prepare_original_offline_trust_candidate_v1(*, original_members,
        protocol_member_id, issuer_member_id, policy_member_id, validity_member_id,
        original_root_contract_members):
    """Explicit borrowed immutable DATA only; caller raw is not a trust anchor."""
    members = _members(original_members)
    roots = _root_rows(original_root_contract_members)
    ids = (protocol_member_id, issuer_member_id, policy_member_id, validity_member_id)
    _need(all(type(name) is str and name in members for name in ids) and
        len(set(ids)) == 4, "P0_FOUR_EXPLICIT_CANDIDATE_MEMBER_IDS")
    protocol_ref, protocol_raw = members[protocol_member_id]
    issuer_ref, issuer_raw = members[issuer_member_id]
    policy_ref, policy_raw = members[policy_member_id]
    validity_ref, validity_raw = members[validity_member_id]
    protocol = codec.inspect_proposed_protocol_data(protocol_raw)
    issuer = codec.inspect_proposed_issuer_binding_data(issuer_raw)
    policy = codec.inspect_proposed_policy_data(policy_raw)
    validity = _validity(validity_raw)
    _need(issuer["protocol_ref"] == protocol_ref and
        policy["protocol_ref"] == protocol_ref and policy["issuer_binding_ref"] == issuer_ref and
        validity["protocol_ref"] == protocol_ref and
        validity["issuer_binding_ref"] == issuer_ref and
        issuer["installation_id"] == policy["installation_id"] == validity["installation_id"] and
        issuer["issuer_id"] == validity["issuer_id"] and issuer["epoch"] == policy["epoch"],
        "P0_CANDIDATE_ORIGINAL_SUBJECT_POLICY_JOIN")
    credential = policy["root_credential_ref"]
    _need(credential["member_id"] in members and codec._plain(credential) ==
        members[credential["member_id"]][0], "P0_DECLARED_ROOT_CREDENTIAL_RAW_NOT_DELIVERED")
    for role, refs in policy["role_bindings"].items():
        _need(role in issuer["roles"] and role in validity["role_epochs"] and
            refs["validity_policy_ref"] == validity_ref, "P0_CANDIDATE_ROLE_VALIDITY_REF")
        for name, ref in refs.items():
            _need(ref["member_id"] in members and
                codec._plain(ref) == members[ref["member_id"]][0], "P0_ROLE_BOUND_MEMBER_NOT_DELIVERED")
    candidate = OriginalOfflineTrustCandidate(_CONSTRUCT, rows=original_members,
        root_rows=roots, ids=ids, documents={"protocol": protocol, "issuer": issuer,
            "policy": policy, "validity": validity})
    replay_original_offline_trust_candidate_v1(candidate)
    return candidate

def replay_original_offline_trust_candidate_v1(candidate):
    _need(type(candidate) is OriginalOfflineTrustCandidate, "P0_ORIGINAL_CANDIDATE_TYPE")
    members = _members(candidate._rows)
    _root_rows(candidate._root_rows)
    _need(len(candidate._snapshots) == len(candidate._rows) and
        all(codec._plain(snapshot) == ref for snapshot, (ref, raw)
            in zip(candidate._snapshots, candidate._rows)), "P0_ORIGINAL_MEMBER_REF_DRIFT")
    _need(all(codec._plain(snapshot) == ref for snapshot, (name, ref, raw)
        in zip(candidate._root_snapshots, candidate._root_rows)), "P0_ROOT_ORIGINAL_REF_DRIFT")
    # Reparse the original bytes; there is no accepted mutable policy cache.
    parsers = (codec.inspect_proposed_protocol_data, codec.inspect_proposed_issuer_binding_data,
        codec.inspect_proposed_policy_data, _validity)
    names = ("protocol", "issuer", "policy", "validity")
    for member_id, name, parser in zip(candidate._ids, names, parsers):
        _need(codec._plain(parser(members[member_id][1])) ==
            codec._plain(object.__getattribute__(candidate, "_" + name)),
            "P0_CANDIDATE_DOCUMENT_DRIFT")
    return _grant_free(status="ORIGINAL_DATA_REPLAY_MATCHED",
        original_member_count=len(candidate._rows), original_root_contract_count=3,
        physical_custody="NOT_ESTABLISHED_BY_THIS_DATA_API",
        independent_trust="NOT_ESTABLISHED", current_validity="NOT_OBSERVED")

def inspect_original_role_policy_v1(candidate, *, role, declared_epoch):
    """A declared epoch comparison, never a current qualified clock."""
    replay_original_offline_trust_candidate_v1(candidate)
    _need(type(role) is str and role in codec.ROLES, "P0_EXACT_ROLE")
    _need(type(declared_epoch) is int and declared_epoch >= 0, "P0_EXPLICIT_DECLARED_EPOCH")
    _missing(role in candidate._policy["role_bindings"], "P0_ROLE_POLICY_NOT_DELIVERED")
    window = candidate._validity["role_epochs"][role]
    _need(window["first_epoch"] <= declared_epoch <= window["last_epoch"] and
        declared_epoch == candidate._issuer["epoch"] == candidate._policy["epoch"],
        "P0_DECLARED_ROLE_EPOCH_OUT_OF_SCOPE")
    _need(candidate._issuer["issuer_id"] not in candidate._validity["revoked_issuer_ids"],
        "P0_DECLARED_ISSUER_REVOKED")
    return _grant_free(status="DECLARED_ROLE_POLICY_MATCHED", role=role,
        declared_epoch=declared_epoch, role_refs=codec._plain(candidate._policy["role_bindings"][role]),
        epoch_origin="CALLER_DECLARED_DATA_NOT_QUALIFIED_CLOCK",
        nonrevocation_ceiling="ONLY_THIS_DECLARED_IMMUTABLE_POLICY_WINDOW",
        independent_acceptance="NOT_ESTABLISHED")

def inspect_original_operation_policy_v1(candidate, *, operation,
        installation_statement_raw, actor_statement_raw):
    replay_original_offline_trust_candidate_v1(candidate)
    _need(type(operation) is str and bool(operation), "P0_EXACT_OPERATION_LITERAL")
    _need(operation in candidate._policy["permitted_operations"],
        "P0_DECLARED_OPERATION_NOT_PERMITTED")
    installation = codec._object(installation_statement_raw)
    actor = codec._object(actor_statement_raw)
    for document, role in ((installation, "installation"), (actor, "actor")):
        codec._closed(document, codec._STATEMENT_FIELDS, "P0_OPERATION_ORIGINAL_STATEMENT_FIELDS")
        _need(document["role"] == role and
            document["installation_id"] == candidate._policy["installation_id"] and
            document["policy_ref"] == candidate.original_member_v1(candidate._ids[2])[0],
            "P0_OPERATION_ROLE_INSTALLATION_JOIN")
        codec._grants(document["schema_validation_grants"])
    return _grant_free(status="DECLARED_OPERATION_POLICY_MATCHED", operation=operation,
        authenticated_statement_signatures="NOT_CHECKED_BY_OPERATION_INSPECTOR",
        original_actor_acquisition="NOT_OBSERVED", installation_acceptance="NOT_ESTABLISHED")

def authenticate_original_statement_candidate_v1(candidate, *, role,
        statement_ref, statement_raw, envelope_ref, envelope_raw, proof_ref, proof_raw,
        declared_epoch):
    """Complete codec/declared policy and exact-message signature mechanism.

    A positive mathematical signature observation is NOT independently
    authenticated issuer/anchor/policy admission. Entry must not treat this
    Source-proposed DATA return as its None-success protected Anchor ABI.
    """
    replay_original_offline_trust_candidate_v1(candidate)
    role_observation = inspect_original_role_policy_v1(candidate,
        role=role, declared_epoch=declared_epoch)
    protocol_ref, protocol_raw = candidate.original_member_v1(candidate._ids[0])
    issuer_ref, issuer_raw = candidate.original_member_v1(candidate._ids[1])
    policy_ref, policy_raw = candidate.original_member_v1(candidate._ids[2])
    joined = codec.inspect_original_statement_proof_join(protocol_ref=protocol_ref,
        protocol_raw=protocol_raw, issuer_binding_ref=issuer_ref, issuer_raw=issuer_raw,
        policy_ref=policy_ref, policy_raw=policy_raw, statement_ref=statement_ref,
        statement_raw=statement_raw, envelope_ref=envelope_ref, envelope_raw=envelope_raw,
        proof_ref=proof_ref, proof_raw=proof_raw)
    _need(joined["statement"]["role"] == role, "P0_REQUESTED_ROLE_EXACT_JOIN")
    signature = codec.verify_original_statement_signature_source_proposed(joined)
    replay_original_offline_trust_candidate_v1(candidate)
    return _grant_free(status="SOURCE_PROPOSED_ORIGINAL_SIGNATURE_MECHANISM_MATCHED",
        role_policy=codec._plain(role_observation), signature=codec._plain(signature),
        root_payload_validation="OWNING_VERIFIER_STILL_REQUIRED",
        protected_independent_issuer_anchor_acceptance="NOT_ESTABLISHED")

def candidate_interface_status_v1(candidate):
    replay_original_offline_trust_candidate_v1(candidate)
    return _grant_free(status="SOURCE_PROPOSED_MECHANISM_ONLY",
        actual_anchor_snapshot_fields=ANCHOR_SNAPSHOT_FIELDS,
        actual_original_authentication_map_roles=AUTHENTICATION_MAP_ROLES,
        cold_recovery="ORIGINAL_COLD_REFS_ONLY_NO_FIFTH_MAP",
        caller_mapping_creates_anchor=False,
        protected_product_integration={
            "Entry_anchor_constructor_and_four_methods": "FIXED_PROTECTED_CUSTODY_BRANCH_AUTHORED_UNRUN",
            "independent_protected_bootstrap_provisioner": "FIXED_FACTORY_MECHANICS_AUTHORED_UNRUN",
            "independent_acceptance_receiving_Source": "NOT_DELIVERED",
            "protected_issuer_policy_credentials": "ACTUAL_INPUTS_NOT_DELIVERED",
            "accepted_crypto_source_runtime_native_closure": "ACTUAL_INPUTS_NOT_DELIVERED",
            "qualified_current_validity_protocol_bridge": "SOURCE_MECHANICS_AUTHORED_ACTUAL_INPUTS_NOT_DELIVERED"},
        Store_calls=0, Actor_effects=0, Clock_calls=0, Root_calls=0)


# Owned finite bridge. The credential-holder Source is an explicit input dependency,
# not a callback, class-name attestation, accepted JSON flag or generated key.
import base64
import importlib.machinery
import json
import sys
from . import installed_package_closure as _installed_catalog

_CUSTODIAN_MODULE = "mas_installed_product.local_original_credential_custodian"
_CUSTODIAN_CLASS = "OriginalLocalCredentialCustodian"
_CUSTODIAN_SOURCE_PIN = (27875, "bdc1a25a90ea580552bbf20173251cffb7878db645ba6ec4900ddf308c34cb16")
_CUSTODIAN_METHODS = (
    "assert_independent_selection_originals_v1",
    "assert_original_anchor_inputs_v1",
    "original_public_issuer_epoch_v1",
    "assert_original_statement_intent_v1",
    "sign_original_statement_once_v1",
    "publish_original_public_members_once_v1",
    "replay_original_credentials_v1", "assert_original_pre_anchor_inputs_v1")
_PRE_ANCHOR_FIELDS = ("contract_id", "installation_id", "actor_id", "scope",
    "persistent_store", "subject_ref", "subject_raw")
_PRE_ANCHOR_SUBJECT_FIELDS = ("schema_version", "installation_id", "actor_id", "scope",
    "persistent_store", "store_intent", "construction_source_refs",
    "accepted_use_scope_ref", "accepted_continuity_ref")
_PRE_ANCHOR_SCOPE_FIELDS = ("case_id", "mode_session_id", "component_id", "mode_id", "path_id")
_PRE_ANCHOR_STORE_FIELDS = ("store_id", "namespace_id", "identity_binding_ref")
_PRE_ANCHOR_CONSTRUCTION_SOURCE_PATHS = types.MappingProxyType({
    "entry": "mas_installed_product/local_entry.py",
    "application": "mas_installed_product/backend/application.py",
    "production_custody": "mas_installed_product/backend/production_custody.py",
    "reviewed_material_store": "mas_installed_product/backend/reviewed_material_store.py",
})
_SNAPSHOT_FIELDS = ANCHOR_SNAPSHOT_FIELDS
LOCAL_MUTABLE_STATE_NAMES = ("_PROTECTED", "_CUSTODY_FAILURES")
_PROTECTED = {}
_CUSTODY_FAILURES = {}
_PROTECTED_SEAL = object()

class OriginalProtectedCredentialCustody:
    """Opaque borrowed custody; neither the key nor mutable state is public."""
    __slots__ = ("__weakref__",)
    def __init__(self, marker):
        frame = sys._getframe(1)
        _need(marker is _PROTECTED_SEAL and
            frame.f_code is _borrow_original_credential_custody_v1.__code__ and
            frame.f_globals is globals(), "P0_FIXED_PROTECTED_CUSTODY_FACTORY_REQUIRED")

def protected_custody_failure(original_error):
    _need(isinstance(original_error, BaseException), "P0_ORIGINAL_FAILURE_REQUIRED")
    row = _CUSTODY_FAILURES.get(id(original_error))
    if row is None or row[0] is not original_error:
        return None
    return {"first": row[0], "secondary": tuple(row[1]), "partial_outputs": row[2]}

def _protect_failure(first, secondary, partial):
    prior = _CUSTODY_FAILURES.get(id(first))
    retained = list(prior[1]) if prior is not None and prior[0] is first else []
    for error in secondary:
        if error is not first and all(error is not old for old in retained):
            retained.append(error)
    prior_outputs = prior[2] if prior is not None and prior[0] is first else ()
    _CUSTODY_FAILURES[id(first)] = (first, tuple(retained),
        tuple(prior_outputs) + tuple(item for item in partial
            if all(item is not old for old in prior_outputs)))

def _physical_original(custody, ref, raw):
    codec._join(codec._plain(ref), raw)
    _need(custody.member_raw(ref["member_id"]) is raw,
        "P0_PROTECTED_ORIGINAL_HELD_RAW_IDENTITY")
    return (ref["member_id"], ref["bytes"], ref["sha256"])

def _custodian_sources(row):
    custody = row["custody"]
    _need(type(custody) is vars(_installed_catalog).get("LocalClosureCustody"),
        "P0_GENUINE_ORIGINAL_CLOSURE_CUSTODY_REQUIRED")
    module = sys.modules.get(_CUSTODIAN_MODULE)
    _missing(type(module) is types.ModuleType, "P0_ACTUAL_CUSTODIAN_SOURCE_NOT_DELIVERED")
    _need(module is row["module"], "P0_ORIGINAL_CUSTODIAN_MODULE_DRIFT")
    exports = dict(_installed_catalog.assert_installed_source_exports(
        custody=custody, member_id=row["member"], module=module))
    raw = custody.member_raw(row["member"])
    _need(type(raw) is bytes and (len(raw), hashlib.sha256(raw).hexdigest()) ==
        _CUSTODIAN_SOURCE_PIN, "P0_EXACT_ORIGINAL_CUSTODIAN_SOURCE_PIN")
    cls = exports.get(_CUSTODIAN_CLASS)
    _need(type(cls) is type and cls is row["class"] and type(row["original"]) is cls,
        "P0_ACTUAL_ORIGINAL_CUSTODIAN_CLASS_REQUIRED")
    # Whole held Source correspondence precedes instance reads or method calls.
    for name in _CUSTODIAN_METHODS:
        function = vars(cls).get(name)
        _need(type(function) is types.FunctionType and
            function.__globals__ is vars(module) and
            function is row["methods"][name][0] and
            function.__code__ is row["methods"][name][1],
            "P0_ORIGINAL_CUSTODIAN_METHOD_CODE_DRIFT")
    custody.replay()

def _custodian_call(row, name, **kwargs):
    _need(name in _CUSTODIAN_METHODS, "P0_FIXED_CUSTODIAN_OPERATION_REQUIRED")
    _custodian_sources(row)
    first, secondary, result = None, [], None
    try:
        result = row["methods"][name][0](row["original"],
            original_custody=row["custody"], **kwargs)
    except BaseException as original_error:
        first = original_error
        try:
            getter = vars(row["module"]).get("original_custodian_failure_custody")
            exports = dict(_installed_catalog.assert_installed_source_exports(
                custody=row["custody"], member_id=row["member"], module=row["module"]))
            _need(exports.get("original_custodian_failure_custody") is getter and
                type(getter) is types.FunctionType, "P0_FIXED_CUSTODIAN_FAILURE_GETTER")
            observation = getter(original_error)
            if observation is not None:
                _need(type(observation) is dict and observation.get("first") is original_error and
                    type(observation.get("secondary")) is tuple and
                    type(observation.get("partial_outputs")) is tuple,
                    "P0_ORIGINAL_CUSTODIAN_FAILURE_CUSTODY")
                secondary.extend(observation["secondary"])
                row["partial"].extend(observation["partial_outputs"])
        except BaseException as diagnostic_error:
            secondary.append(diagnostic_error)
    finally:
        try:
            _custodian_sources(row)
        except BaseException as original_replay_error:
            if first is None:
                first = original_replay_error
            elif original_replay_error is not first:
                secondary.append(original_replay_error)
    if first is not None:
        _protect_failure(first, secondary, row["partial"])
        raise first
    return result

def _custodian_none(row, name, **kwargs):
    result = _custodian_call(row, name, **kwargs)
    _need(result is None, "P0_PROTECTED_NONE_OR_ORIGINAL_RAISE")
    return None

def _selection_replay(row):
    _custodian_sources(row)
    _need(_physical_original(row["custody"], row["selection_ref"],
        row["selection_raw"]) == row["selection_value"],
        "P0_INDEPENDENT_SELECTION_ORIGINAL_REF_DRIFT")
    _custodian_none(row, "assert_independent_selection_originals_v1",
        independent_selection_ref=row["selection_ref"],
        independent_selection_raw=row["selection_raw"])
    _custodian_none(row, "replay_original_credentials_v1")
    if row["candidate"] is not None:
        replay_original_offline_trust_candidate_v1(row["candidate"])
    if "pre_anchor_inputs" in row:
        _pre_anchor_original_inputs(row["custody"], row["pre_anchor_inputs"], row["candidate"])
        _need(_custodian_call(row, "assert_original_pre_anchor_inputs_v1",
            independent_selection_ref=row["selection_ref"],
            independent_selection_raw=row["selection_raw"],
            original_pre_anchor_inputs=row["pre_anchor_inputs"]) is None,
            "P0_ORIGINAL_PRE_ANCHOR_CUSTODIAN_NONE_OR_RAISE")
    row["custody"].replay()
    return None

def _protected_state(capsule, custody):
    _need(type(capsule) is OriginalProtectedCredentialCustody,
        "P0_GENUINE_PRIVATE_CUSTODY_CAPSULE_REQUIRED")
    entry = _PROTECTED.get(id(capsule))
    _need(type(entry) is tuple and entry[0] is capsule and
        type(entry[1]) is dict and entry[1]["capsule"] is capsule,
        "P0_ORIGINAL_PRIVATE_CUSTODY_ASSOCIATION_REQUIRED")
    row = entry[1]
    _need(row["custody"] is custody, "P0_SAME_ORIGINAL_CUSTODY_REQUIRED")
    _selection_replay(row)
    return row


def _fixed_capsule_borrow_caller(custody, original_pre_anchor_inputs):
    module = sys.modules.get("mas_installed_product.local_offline_trust_provisioner_source_proposed")
    _need(type(module) is types.ModuleType and vars(module) is globals(),
        "P0_GENUINE_CAPSULE_PROVISIONER_MODULE")
    selected = tuple(member for member in custody.parsed.data["members"]
        if member["classification"] == "installed_source" and member["relative_path"] ==
            "mas_installed_product/local_offline_trust_provisioner_source_proposed.py")
    _need(len(selected) == 1, "P0_CAPSULE_PROVISIONER_SOURCE_MEMBER")
    exports = dict(_installed_catalog.assert_installed_source_exports(custody=custody,
        member_id=selected[0]["member_id"], module=module))
    frame = sys._getframe(2)
    name = ("provision_original_local_anchor_v1" if original_pre_anchor_inputs is None
        else "borrow_original_pre_anchor_credential_custody_v1")
    function = exports.get(name)
    _missing(type(function) is types.FunctionType,
        "P0_FIXED_CAPSULE_FACTORY_SOURCE_EXPORT_NOT_DELIVERED")
    _need(function.__globals__ is globals() and frame.f_globals is globals() and
        frame.f_code is function.__code__, "P0_FIXED_CAPSULE_BORROW_FACTORY_CALLER")
    custody.replay()
    return None

def _pre_anchor_ref(reference):
    _need(type(reference) is types.MappingProxyType and
        all(type(key) is str for key in reference) and
        set(reference) == {"member_id", "bytes", "sha256"},
        "P0_PRE_ANCHOR_EXACT_ORIGINAL_REF")
    _need(type(reference["member_id"]) is str and bool(reference["member_id"]) and
        type(reference["bytes"]) is int and reference["bytes"] > 0 and
        type(reference["sha256"]) is str and len(reference["sha256"]) == 64 and
        all(c in "0123456789abcdef" for c in reference["sha256"]),
        "P0_PRE_ANCHOR_ORIGINAL_REF_PRIMITIVES")
    return reference

def _pre_anchor_original_inputs(custody, original_pre_anchor_inputs, candidate):
    """Finite subject association only; independent acceptance is receiver-owned."""
    value = original_pre_anchor_inputs
    _need(type(value) is types.MappingProxyType and
        all(type(key) is str for key in value) and set(value) == set(_PRE_ANCHOR_FIELDS),
        "P0_ORIGINAL_PRE_ANCHOR_EXACT_SEVEN")
    for name in ("contract_id", "installation_id", "actor_id"):
        _need(type(value[name]) is str and bool(value[name]), "P0_PRE_ANCHOR_EXACT_SUBJECT_TEXT")
    _need(value["contract_id"] == "mas-local-original-pre-anchor-subject/0.1-source-proposed",
        "P0_PRE_ANCHOR_CONTRACT_ID")
    scope = value["scope"]
    _need(type(scope) is types.MappingProxyType and all(type(key) is str for key in scope) and
        set(scope) == set(_PRE_ANCHOR_SCOPE_FIELDS) and
        all(type(item) is str and bool(item) for item in scope.values()),
        "P0_PRE_ANCHOR_EXACT_SCOPE_FIVE")
    _need(scope["mode_id"] == "material_mode" and scope["path_id"] == "Path_A",
        "P0_PRE_ANCHOR_MODE_PATH")
    store = value["persistent_store"]
    _need(type(store) is types.MappingProxyType and all(type(key) is str for key in store) and
        set(store) == set(_PRE_ANCHOR_STORE_FIELDS) and
        type(store["store_id"]) is str and bool(store["store_id"]) and
        type(store["namespace_id"]) is str and bool(store["namespace_id"]),
        "P0_PRE_ANCHOR_ORIGINAL_STORE_IDENTITY")
    identity_ref = _pre_anchor_ref(store["identity_binding_ref"])
    _physical_original(custody, identity_ref, custody.member_raw(identity_ref["member_id"]))
    subject_ref = _pre_anchor_ref(value["subject_ref"])
    _physical_original(custody, subject_ref, value["subject_raw"])
    subject = codec._object(value["subject_raw"])
    codec._closed(subject, _PRE_ANCHOR_SUBJECT_FIELDS, "P0_PRE_ANCHOR_SUBJECT_CLOSED_NINE")
    _need(type(subject["schema_version"]) is str and subject["schema_version"] ==
        "mas-local-original-pre-anchor-store-subject/0.1-source-proposed",
        "P0_PRE_ANCHOR_SUBJECT_SCHEMA")
    _need(type(subject["installation_id"]) is str and type(subject["actor_id"]) is str and
        subject["installation_id"] == value["installation_id"] and
        subject["actor_id"] == value["actor_id"] and
        type(subject["scope"]) is dict and subject["scope"] == codec._plain(scope) and
        type(subject["persistent_store"]) is dict and
        subject["persistent_store"] == codec._plain(store),
        "P0_PRE_ANCHOR_ORIGINAL_SEVEN_SUBJECT_JOIN")
    intent = subject["store_intent"]
    codec._closed(intent, ("kind", "original_store_identity_ref", "permitted_operation"),
        "P0_PRE_ANCHOR_STORE_INTENT_FIELDS")
    _need(type(intent["kind"]) is str and intent["kind"] == "ADOPT_EXISTING_ORIGINAL_STORE" and
        type(intent["permitted_operation"]) is str and
        intent["permitted_operation"] == "LOCAL_INSTALLATION_BOOTSTRAP" and
        type(intent["original_store_identity_ref"]) is dict and
        intent["original_store_identity_ref"] == codec._plain(identity_ref),
        "P0_PRE_ANCHOR_EXISTING_STORE_INTENT")
    sources = subject["construction_source_refs"]
    codec._closed(sources, tuple(_PRE_ANCHOR_CONSTRUCTION_SOURCE_PATHS),
        "P0_PRE_ANCHOR_CONSTRUCTION_SOURCE_FOUR")
    for name, relative in _PRE_ANCHOR_CONSTRUCTION_SOURCE_PATHS.items():
        reference = _pre_anchor_ref(codec._freeze(sources[name]))
        members = tuple(member for member in custody.parsed.data["members"]
            if member["member_id"] == reference["member_id"] and
            member["classification"] == "installed_source" and member["relative_path"] == relative)
        _need(len(members) == 1, "P0_PRE_ANCHOR_EXACT_CONSTRUCTION_SOURCE_MEMBER")
        _physical_original(custody, reference, custody.member_raw(reference["member_id"]))
    for name in ("accepted_use_scope_ref", "accepted_continuity_ref"):
        reference = _pre_anchor_ref(codec._freeze(subject[name]))
        _physical_original(custody, reference, custody.member_raw(reference["member_id"]))
    replay_original_offline_trust_candidate_v1(candidate)
    _need(value["installation_id"] == candidate._issuer["installation_id"],
        "P0_PRE_ANCHOR_ORIGINAL_ISSUER_INSTALLATION_JOIN")
    for reference, raw in candidate._rows:
        _physical_original(custody, reference, raw)
    for name, reference, raw in candidate._root_rows:
        _physical_original(custody, reference, raw)
    custody.replay()
    return value

def borrow_original_pre_anchor_credential_custody_v1(*, original_custody,
        original_pre_anchor_inputs, independent_selection_ref, independent_selection_raw,
        original_credential_custody, custodian_member_id, candidate, original_verifier_member_id):
    """Phase1 custody, never Anchor16/Entry/Store/actor/scientific capability.

    The genuine Root receiver must authenticate its actual phase1 context and
    accepted originals. This factory does not infer them from DATA or Source.
    """
    _need(type(original_custody) is vars(_installed_catalog).get("LocalClosureCustody"),
        "P0_GENUINE_ORIGINAL_CLOSURE_CUSTODY_REQUIRED")
    _need(type(original_pre_anchor_inputs) is types.MappingProxyType,
        "P0_ORIGINAL_PRE_ANCHOR_SEVEN_REQUIRED")
    _pre_anchor_ref(independent_selection_ref)
    capsule = _borrow_original_credential_custody_v1(original_custody=original_custody,
        independent_selection_ref=independent_selection_ref,
        independent_selection_raw=independent_selection_raw,
        original_credential_custody=original_credential_custody,
        custodian_member_id=custodian_member_id, candidate=candidate,
        original_verifier_member_id=original_verifier_member_id,
        original_pre_anchor_inputs=original_pre_anchor_inputs)
    row = _protected_state(capsule, original_custody)
    first, secondary = None, []
    try:
        _issuer_epoch(row)
    except BaseException as error:
        first = error
    finally:
        try:
            _selection_replay(row)
        except BaseException as error:
            if first is None:
                first = error
            elif error is not first:
                secondary.append(error)
    if first is not None:
        _protect_failure(first, secondary, row["partial"])
        raise first
    return capsule

def assert_original_pre_anchor_custody_v1(capsule, *, original_custody,
        original_pre_anchor_inputs):
    row = _protected_state(capsule, original_custody)
    _missing("pre_anchor_inputs" in row, "P0_ORIGINAL_PRE_ANCHOR_CUSTODY_NOT_BORROWED")
    _need(original_pre_anchor_inputs is row["pre_anchor_inputs"],
        "P0_ORIGINAL_PRE_ANCHOR_INPUTS_IDENTITY")
    _pre_anchor_original_inputs(original_custody, original_pre_anchor_inputs, row["candidate"])
    _issuer_epoch(row)
    _selection_replay(row)
    return None

def _borrow_original_credential_custody_v1(*, original_custody,
        independent_selection_ref, independent_selection_raw,
        original_credential_custody, custodian_member_id, candidate, original_verifier_member_id,
        original_pre_anchor_inputs=None):
    _need(type(original_custody) is vars(_installed_catalog).get("LocalClosureCustody"),
        "P0_GENUINE_ORIGINAL_CLOSURE_CUSTODY_REQUIRED")
    _fixed_capsule_borrow_caller(original_custody, original_pre_anchor_inputs)
    _missing(original_credential_custody is not None,
        "P0_ACTUAL_PROTECTED_CREDENTIAL_CUSTODY_NOT_DELIVERED")
    module = sys.modules.get(_CUSTODIAN_MODULE)
    _missing(type(module) is types.ModuleType,
        "P0_ACTUAL_CUSTODIAN_SOURCE_NOT_DELIVERED")
    _need(type(custodian_member_id) is str and bool(custodian_member_id),
        "P0_EXACT_CUSTODIAN_SOURCE_MEMBER_REQUIRED")
    exports = dict(_installed_catalog.assert_installed_source_exports(
        custody=original_custody, member_id=custodian_member_id, module=module))
    cls = exports.get(_CUSTODIAN_CLASS)
    _need(type(cls) is type and type(original_credential_custody) is cls,
        "P0_ACTUAL_ORIGINAL_CUSTODIAN_CLASS_REQUIRED")
    methods = {}
    for name in _CUSTODIAN_METHODS:
        method = vars(cls).get(name)
        _need(type(method) is types.FunctionType and method.__globals__ is vars(module),
            "P0_FIXED_ORIGINAL_CUSTODIAN_METHOD_REQUIRED")
        methods[name] = (method, method.__code__)
    row = {"capsule": None, "custody": original_custody, "module": module,
        "member": custodian_member_id, "class": cls, "original": original_credential_custody,
        "methods": methods, "selection_ref": independent_selection_ref,
        "selection_raw": independent_selection_raw,
        "selection_value": _physical_original(original_custody,
            independent_selection_ref, independent_selection_raw),
        "candidate": candidate, "verifier_member": original_verifier_member_id,
        "partial": [], "emissions": {}}
    if original_pre_anchor_inputs is not None:
        _need(type(candidate) is OriginalOfflineTrustCandidate,
            "P0_ORIGINAL_PRE_ANCHOR_CANDIDATE_REQUIRED")
        # Retain the original inert mapping without candidate field reads.
        # _selection_replay authenticates the actual private custodian and its
        # independent selection/credentials before parsing candidate/seven.
        row["pre_anchor_inputs"] = original_pre_anchor_inputs
    # This is actual external protected authentication. It is not inferred from
    # the receipt's fields, the Source hash, or a mathematical issuer signature.
    _selection_replay(row)
    capsule = OriginalProtectedCredentialCustody(_PROTECTED_SEAL)
    row["capsule"] = capsule
    _PROTECTED[id(capsule)] = (capsule, row)
    return capsule



def _pre_anchor_statement_limit(row, document):
    if "pre_anchor_inputs" not in row:
        return None
    _need(type(document) is dict and type(document.get("role")) is str,
        "P0_PRE_ANCHOR_STATEMENT_ROLE_TEXT")
    _missing(document["role"] in ("installation", "actor", "cleanup"),
        "P0_PRE_ANCHOR_STATEMENT_ROLE_NOT_PERMITTED")
    if document["role"] == "actor":
        payload = document.get("payload")
        _need(type(payload) is dict and type(payload.get("stage")) is str and
            payload["stage"] == "pre_store" and
            "owner_acquisition_ref" in payload and payload["owner_acquisition_ref"] is None,
            "P0_PRE_ANCHOR_ACTOR_MUST_BE_PRE_STORE")
    return None

def _root_statement_grammar(row, statement_raw):
    if "pre_anchor_inputs" in row:
        _pre_anchor_statement_limit(row, codec._object(statement_raw))
    module = sys.modules.get("mas_installed_product.local_owning_acceptance_verifier")
    _missing(type(module) is types.ModuleType, "P0_OWNING_ROOT_GRAMMAR_SOURCE_NOT_DELIVERED")
    _installed_catalog.assert_installed_source_exports(custody=row["custody"],
        member_id=row["verifier_member"], module=module)
    function = vars(module).get("_schema_validate")
    _need(type(function) is types.FunctionType and function.__globals__ is vars(module),
        "P0_FIXED_OWNING_ROOT_GRAMMAR_FUNCTION")
    code = function.__code__
    roots = tuple((ref, raw) for name, ref, raw in row["candidate"]._root_rows
        if name == "schema")
    _need(len(roots) == 1, "P0_ORIGINAL_ROOT_SCHEMA_REQUIRED")
    _physical_original(row["custody"], roots[0][0], roots[0][1])
    _need((len(roots[0][1]), hashlib.sha256(roots[0][1]).hexdigest()) ==
        ROOT_CONTRACT_PINS["schema"], "P0_EXACT_ORIGINAL_ROOT_SCHEMA_PIN")
    schema = codec._object(roots[0][1])
    document = codec._object(statement_raw)
    result = function(document, schema["$defs"]["statement"], schema["$defs"])
    _need(result is None and vars(module).get("_schema_validate") is function and
        function.__code__ is code, "P0_ROOT_GRAMMAR_NONE_OR_ORIGINAL_RAISE")
    _installed_catalog.assert_installed_source_exports(custody=row["custody"],
        member_id=row["verifier_member"], module=module)
    return document

def _issuer_epoch(row):
    witness = _custodian_call(row, "original_public_issuer_epoch_v1")
    _need(type(witness) is tuple and len(witness) == 2 and
        type(witness[0]) is bytes and len(witness[0]) == 32 and
        type(witness[1]) is int and witness[1] >= 0,
        "P0_PROTECTED_ORIGINAL_PUBLIC_WITNESS_REQUIRED")
    candidate = row["candidate"]
    issuer = candidate._issuer
    _need(witness[0] == codec._base64(issuer["public_key_base64"], 32) and
        hashlib.sha256(witness[0]).hexdigest() == issuer["public_key_sha256"],
        "P0_ACTUAL_CUSTODIAN_PUBLIC_ISSUER_JOIN")
    return witness

def _original_anchor_snapshot(row, original_anchor_inputs):
    _missing("pre_anchor_inputs" not in row, "P0_PRE_ANCHOR_CAPSULE_HAS_NO_FULL_SNAPSHOT")
    _need(type(original_anchor_inputs) is types.MappingProxyType and
        all(type(key) is str for key in original_anchor_inputs) and
        set(original_anchor_inputs) == set(_SNAPSHOT_FIELDS),
        "P0_EXACT_ORIGINAL_PUBLIC_SIXTEEN_REQUIRED")
    _custodian_none(row, "assert_original_anchor_inputs_v1",
        original_anchor_inputs=original_anchor_inputs)
    _need(original_anchor_inputs["contract_id"] ==
        "mas-local-independent-installation-trust-anchor/0.1-source-proposed",
        "P0_ORIGINAL_ANCHOR_CONTRACT_REQUIRED")
    for name in ("anchor_refs", "anchor_raws", "role_bindings", "persistent_store", "scope"):
        _need(type(original_anchor_inputs[name]) is types.MappingProxyType,
            "P0_ORIGINAL_IMMUTABLE_SNAPSHOT_REQUIRED")
    _need(set(original_anchor_inputs["anchor_refs"]) ==
        set(original_anchor_inputs["anchor_raws"]) and
        {"schema", "abi", "contract", "independent_anchor_acceptance"} <=
            set(original_anchor_inputs["anchor_refs"]),
        "P0_ORIGINAL_ANCHOR_EVIDENCE_REQUIRED")
    for name, reference in original_anchor_inputs["anchor_refs"].items():
        _physical_original(row["custody"], reference,
            original_anchor_inputs["anchor_raws"][name])
    for name, pin in ROOT_CONTRACT_PINS.items():
        raw = original_anchor_inputs["anchor_raws"][name]
        _need((len(raw), hashlib.sha256(raw).hexdigest()) == pin,
            "P0_EXACT_ORIGINAL_ROOT_CONTRACT_REQUIRED")
    _need(original_anchor_inputs["installation_id"] == row["candidate"]._issuer["installation_id"],
        "P0_ORIGINAL_ANCHOR_INSTALLATION_JOIN")
    _physical_original(row["custody"], original_anchor_inputs["pre_store_actor_ref"],
        original_anchor_inputs["pre_store_actor_raw"])
    _selection_replay(row)
    return original_anchor_inputs

def provision_original_local_anchor_v1(*, original_custody,
        original_entry_module, entry_member_id, independent_selection_ref,
        independent_selection_raw, original_credential_custody, custodian_member_id,
        public_original_members, original_root_contract_members, original_anchor_inputs,
        original_verifier_member_id, original_p0_source_members,
        protocol_member_id, issuer_member_id, policy_member_id, validity_member_id):
    _need(type(original_custody) is vars(_installed_catalog).get("LocalClosureCustody"),
        "P0_GENUINE_ORIGINAL_CLOSURE_CUSTODY_REQUIRED")
    _need(type(original_entry_module) is types.ModuleType and
        sys.modules.get("mas_installed_product.local_entry") is original_entry_module,
        "P0_GENUINE_ORIGINAL_ENTRY_MODULE_REQUIRED")
    exports = dict(_installed_catalog.assert_installed_source_exports(
        custody=original_custody, member_id=entry_member_id, module=original_entry_module))
    factory = exports.get("_provision_original_p0_anchor_from_custody_v1")
    _need(type(factory) is types.FunctionType and factory.__globals__ is vars(original_entry_module),
        "P0_FIXED_ORIGINAL_ENTRY_PROVISION_FACTORY_REQUIRED")
    capsule = _borrow_original_credential_custody_v1(original_custody=original_custody,
        independent_selection_ref=independent_selection_ref,
        independent_selection_raw=independent_selection_raw,
        original_credential_custody=original_credential_custody,
        custodian_member_id=custodian_member_id, candidate=None,
        original_verifier_member_id=original_verifier_member_id)
    row = _protected_state(capsule, original_custody)
    candidate = prepare_original_offline_trust_candidate_v1(
        original_members=public_original_members,
        original_root_contract_members=original_root_contract_members,
        protocol_member_id=protocol_member_id, issuer_member_id=issuer_member_id,
        policy_member_id=policy_member_id, validity_member_id=validity_member_id)
    row["candidate"] = candidate
    _selection_replay(row)
    snapshot = _original_anchor_snapshot(row, original_anchor_inputs)
    public_key, actual_epoch = _issuer_epoch(row)
    result = factory(original_custody=original_custody,
        original_entry_member_id=entry_member_id,
        original_verifier_member_id=original_verifier_member_id,
        original_p0_source_members=original_p0_source_members,
        original_members=public_original_members,
        original_root_contract_members=original_root_contract_members,
        protocol_member_id=protocol_member_id, issuer_member_id=issuer_member_id,
        policy_member_id=policy_member_id, validity_member_id=validity_member_id,
        declared_epoch=actual_epoch, original_protected_custody=capsule,
        original_anchor_inputs=snapshot)
    _selection_replay(row)
    return result

def assert_original_anchor_custody_v1(capsule, *, original_custody,
        original_anchor_inputs):
    row = _protected_state(capsule, original_custody)
    _original_anchor_snapshot(row, original_anchor_inputs)
    _issuer_epoch(row)
    return None

def assert_original_protected_statement_v1(capsule, *, original_custody,
        role, statement_ref, statement_raw, envelope_ref, envelope_raw,
        proof_ref, proof_raw):
    row = _protected_state(capsule, original_custody)
    for ref, raw in ((statement_ref, statement_raw), (envelope_ref, envelope_raw),
            (proof_ref, proof_raw)):
        _physical_original(original_custody, ref, raw)
    _root_statement_grammar(row, statement_raw)
    public_key, actual_epoch = _issuer_epoch(row)
    authenticate_original_statement_candidate_v1(row["candidate"], role=role,
        statement_ref=codec._plain(statement_ref), statement_raw=statement_raw,
        envelope_ref=codec._plain(envelope_ref), envelope_raw=envelope_raw,
        proof_ref=codec._plain(proof_ref), proof_raw=proof_raw, declared_epoch=actual_epoch)
    _selection_replay(row)
    return None

def assert_original_protected_validity_v1(capsule, *, original_custody,
        role, statement_raw):
    row = _protected_state(capsule, original_custody)
    document = codec._object(statement_raw)
    _pre_anchor_statement_limit(row, document)
    _need(document["role"] == role and
        document["installation_id"] == row["candidate"]._issuer["installation_id"],
        "P0_ORIGINAL_PROTECTED_STATEMENT_ROLE_SUBJECT")
    selected = tuple(ref for ref, raw in row["candidate"]._rows if raw is statement_raw)
    _need(len(selected) == 1, "P0_ORIGINAL_PROTECTED_STATEMENT_ASSOCIATION")
    _physical_original(original_custody, selected[0], statement_raw)
    public_key, actual_epoch = _issuer_epoch(row)
    inspect_original_role_policy_v1(row["candidate"], role=role, declared_epoch=actual_epoch)
    _selection_replay(row)
    return None

def assert_original_protected_operation_v1(capsule, *, original_custody,
        operation, installation_statement_raw, actor_statement_raw):
    row = _protected_state(capsule, original_custody)
    _missing("pre_anchor_inputs" not in row, "P0_PRE_ANCHOR_HAS_NO_INSTALLED_OPERATION")
    _root_statement_grammar(row, installation_statement_raw)
    _root_statement_grammar(row, actor_statement_raw)
    public_key, actual_epoch = _issuer_epoch(row)
    inspect_original_role_policy_v1(row["candidate"], role="installation", declared_epoch=actual_epoch)
    inspect_original_role_policy_v1(row["candidate"], role="actor", declared_epoch=actual_epoch)
    inspect_original_operation_policy_v1(row["candidate"], operation=operation,
        installation_statement_raw=installation_statement_raw,
        actor_statement_raw=actor_statement_raw)
    _selection_replay(row)
    return None

def form_original_statement_proof_envelope_source_data_v1(*,
        candidate, statement_ref, statement_raw, signature,
        proof_member_id, envelope_member_id):
    """Form new public DATA; never serialize the original signed statement."""
    replay_original_offline_trust_candidate_v1(candidate)
    codec._join(codec._plain(statement_ref), statement_raw)
    _need(type(signature) is bytes and len(signature) == 64,
        "P0_ORIGINAL_SIGNATURE_SIXTYFOUR_REQUIRED")
    _need(type(proof_member_id) is str and bool(proof_member_id) and
        type(envelope_member_id) is str and bool(envelope_member_id) and
        len({statement_ref["member_id"], proof_member_id, envelope_member_id}) == 3 and
        all(ref["member_id"] not in (proof_member_id, envelope_member_id)
            for ref, raw in candidate._rows),
        "P0_CREATE_NEW_PUBLIC_MEMBER_IDS_REQUIRED")
    protocol_ref, protocol_raw = candidate.original_member_v1(candidate._ids[0])
    issuer_ref, issuer_raw = candidate.original_member_v1(candidate._ids[1])
    policy_ref, policy_raw = candidate.original_member_v1(candidate._ids[2])
    proof_value = {"schema_version": codec.PROOF_SCHEMA, "protocol_id": codec.PROTOCOL_ID,
        "statement_ref": codec._plain(statement_ref),
        "issuer_binding_ref": codec._plain(issuer_ref),
        "signature_base64": base64.b64encode(signature).decode("ascii"),
        "schema_validation_grants": {name: False for name in codec.GRANTS}}
    proof_raw = json.dumps(proof_value, ensure_ascii=True, sort_keys=True,
        separators=(",", ":"), allow_nan=False).encode("utf-8")
    proof_ref = {"member_id": proof_member_id, **codec._pin(proof_raw)}
    envelope_value = {"schema_version": "mas-local-acceptance-envelope/0.1-source-proposed",
        "record_kind": "offline_authentication_envelope",
        "statement_ref": codec._plain(statement_ref), "protocol_ref": codec._plain(protocol_ref),
        "issuer_binding_ref": codec._plain(issuer_ref), "proof_ref": proof_ref,
        "schema_validation_grants": {name: False for name in codec.GRANTS}}
    envelope_raw = json.dumps(envelope_value, ensure_ascii=True, sort_keys=True,
        separators=(",", ":"), allow_nan=False).encode("utf-8")
    envelope_ref = {"member_id": envelope_member_id, **codec._pin(envelope_raw)}
    joined = codec.inspect_original_statement_proof_join(protocol_ref=protocol_ref,
        protocol_raw=protocol_raw, issuer_binding_ref=issuer_ref, issuer_raw=issuer_raw,
        policy_ref=policy_ref, policy_raw=policy_raw,
        statement_ref=codec._plain(statement_ref), statement_raw=statement_raw,
        envelope_ref=envelope_ref, envelope_raw=envelope_raw,
        proof_ref=proof_ref, proof_raw=proof_raw)
    return types.MappingProxyType({"statement_ref": statement_ref, "statement_raw": statement_raw,
        "proof_ref": codec._freeze(proof_ref), "proof_raw": proof_raw,
        "envelope_ref": codec._freeze(envelope_ref), "envelope_raw": envelope_raw,
        "schema_validation_grants": codec._freeze({name: False for name in codec.GRANTS}),
        "published": False, "signature_independently_accepted": False})

def emit_original_offline_acceptance_v1(*, original_credential_custody,
        original_custody, independent_statement_intent_ref, independent_statement_intent_raw,
        statement_ref, statement_raw, proof_member_id, envelope_member_id):
    row = _protected_state(original_credential_custody, original_custody)
    intent_value = _physical_original(original_custody,
        independent_statement_intent_ref, independent_statement_intent_raw)
    _physical_original(original_custody, statement_ref, statement_raw)
    _custodian_none(row, "assert_original_statement_intent_v1",
        independent_statement_intent_ref=independent_statement_intent_ref,
        independent_statement_intent_raw=independent_statement_intent_raw,
        statement_ref=statement_ref, statement_raw=statement_raw,
        proof_member_id=proof_member_id, envelope_member_id=envelope_member_id)
    attempt = row["emissions"].get(intent_value)
    if attempt is not None:
        _need(attempt["statement_raw"] is statement_raw and
            attempt["statement_ref"] is statement_ref and
            attempt["intent_ref"] is independent_statement_intent_ref and
            attempt["intent_raw"] is independent_statement_intent_raw and
            attempt["ids"] == (proof_member_id, envelope_member_id),
            "P0_ORIGINAL_EMISSION_INTENT_CONFLICT")
        if attempt["first"] is not None:
            raise attempt["first"]
        _missing(attempt["result"] is not None, "P0_ORIGINAL_EMISSION_DISPOSITION_UNKNOWN")
        return attempt["result"]
    _need(all(proof_member_id not in old["ids"] and envelope_member_id not in old["ids"]
        for old in row["emissions"].values()), "P0_DUPLICATE_PUBLIC_EMISSION_MEMBER_ID")
    attempt = {"statement_ref": statement_ref, "statement_raw": statement_raw,
        "intent_ref": independent_statement_intent_ref,
        "intent_raw": independent_statement_intent_raw,
        "ids": (proof_member_id, envelope_member_id),
        "first": None, "result": None, "sign_consumed": False, "partial": []}
    row["emissions"][intent_value] = attempt
    first, secondary = None, []
    try:
        _custodian_none(row, "assert_original_statement_intent_v1",
            independent_statement_intent_ref=independent_statement_intent_ref,
            independent_statement_intent_raw=independent_statement_intent_raw,
            statement_ref=statement_ref, statement_raw=statement_raw,
            proof_member_id=proof_member_id, envelope_member_id=envelope_member_id)
        _root_statement_grammar(row, statement_raw)
        _issuer_epoch(row)
        attempt["sign_consumed"] = True
        signature = _custodian_call(row, "sign_original_statement_once_v1",
            independent_statement_intent_ref=independent_statement_intent_ref,
            independent_statement_intent_raw=independent_statement_intent_raw,
            statement_ref=statement_ref, statement_raw=statement_raw)
        formed = form_original_statement_proof_envelope_source_data_v1(
            candidate=row["candidate"], statement_ref=statement_ref, statement_raw=statement_raw,
            signature=signature, proof_member_id=proof_member_id, envelope_member_id=envelope_member_id)
        attempt["partial"].append(formed)
        protocol_ref, protocol_raw = row["candidate"].original_member_v1(row["candidate"]._ids[0])
        issuer_ref, issuer_raw = row["candidate"].original_member_v1(row["candidate"]._ids[1])
        policy_ref, policy_raw = row["candidate"].original_member_v1(row["candidate"]._ids[2])
        joined = codec.inspect_original_statement_proof_join(protocol_ref=protocol_ref,
            protocol_raw=protocol_raw, issuer_binding_ref=issuer_ref, issuer_raw=issuer_raw,
            policy_ref=policy_ref, policy_raw=policy_raw, statement_ref=codec._plain(statement_ref),
            statement_raw=statement_raw, envelope_ref=codec._plain(formed["envelope_ref"]),
            envelope_raw=formed["envelope_raw"], proof_ref=codec._plain(formed["proof_ref"]),
            proof_raw=formed["proof_raw"])
        codec.verify_original_statement_signature_source_proposed(joined)
        _selection_replay(row)
        publication = _custodian_call(row, "publish_original_public_members_once_v1",
            independent_statement_intent_ref=independent_statement_intent_ref,
            independent_statement_intent_raw=independent_statement_intent_raw,
            original_public_members=((formed["proof_ref"], formed["proof_raw"]),
                (formed["envelope_ref"], formed["envelope_raw"])))
        _need(type(publication) is tuple and len(publication) == 2 and
            all(type(item) is tuple and len(item) == 2 and
                codec._plain(item[0]) == codec._plain(expected[0]) and item[1] is expected[1]
                for item, expected in zip(publication, (
                    (formed["proof_ref"], formed["proof_raw"]),
                    (formed["envelope_ref"], formed["envelope_raw"])))),
            "P0_ORIGINAL_IMMUTABLE_PUBLICATION_READBACK_REQUIRED")
        attempt["result"] = (statement_ref, statement_raw, publication)
    except BaseException as original_error:
        first = original_error
    finally:
        try:
            _selection_replay(row)
        except BaseException as original_replay_error:
            if first is None:
                first = original_replay_error
            elif original_replay_error is not first:
                secondary.append(original_replay_error)
    if first is not None:
        attempt["first"] = first
        _protect_failure(first, secondary, attempt["partial"])
        raise first
    return attempt["result"]

