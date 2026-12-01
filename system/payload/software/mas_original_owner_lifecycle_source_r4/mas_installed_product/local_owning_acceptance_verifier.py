"""Fixed local acceptance mechanism against the exact Root offline ABI.

SOURCE_PROPOSED: parsing, raw/source/caller/subject joins create no qualification.
The protected installer selects the actual independently accepted authentication,
issuer, trust and validity protocol. Those actual inputs are not delivered here.
No default algorithm/key, self-signing, Store, Root runtime or Clock is created.
"""
import hashlib
import json
import sys
import types
import weakref
from .installed_package_closure import assert_installed_source_exports

BOOTSTRAP_CONTRACT = "mas-local-independent-installation-trust-anchor/0.1-source-proposed"
SCHEMA_PIN = (16477, "f021c5c91e0054216f386744e6ea770bf7468a307d3b3628a92c1eeaa976055a")
ABI_PIN = (10920, "1ab99c975a31fc3c936d5e715bb1db678eddb2d8c2ff45c1468655c6e7ba873e")
CONTRACT_PIN = (12697, "623e82a7be2c60046caa8d81d903e3363b2a5a0c2e456c1c286d50eff18185b2")
_BOOT_MODULE = "mas_installed_product.local_entry"
_BOOT_FACTORY = "create_local_installed_store_scope_v1"
_OWN_NAME = "local_owning_acceptance_verifier"
_CORE_NAMES = frozenset(("local_application_authentication_r2",
    "local_original_phase_inputs", "local_original_phase_boundary", "local_entry", _OWN_NAME))
_SCOPE_FIELDS = frozenset(("case_id", "mode_session_id", "component_id", "mode_id", "path_id"))
_AUTH_ROLES = frozenset(("installation", "actor", "cleanup", "scientific"))
_TRUST_ROLES = frozenset(("installation", "actor", "cleanup", "scientific", "cold_recovery"))
_BOUND_REFS = frozenset(("protocol_ref", "policy_ref", "issuer_binding_ref",
    "source_closure_ref", "trust_lineage_ref", "validity_policy_ref", "continuity_ref"))
_ANCHOR_METHODS = ("assert_independently_accepted_originals_v1",
    "authenticate_original_offline_statement_v1", "assert_original_role_validity_v1",
    "assert_original_operation_v1")
_LOWER = types.MappingProxyType({
    "installation": ("verify_local_installation_actor_binding_v1", "validate_local_application_scope_v1"),
    "cleanup": ("verify_local_cleanup_binding_v1", "validate_local_application_cleanup_v1"),
    "scientific": ("verify_local_scientific_binding_v1", "validate_local_scientific_eligibility_v1"),
    "cold_recovery": ("verify_local_cold_recovery_binding_v1", "validate_local_cold_recovery_v1"),
    "scientific_read": ("read_local_scientific_method_producer_binding_v1",
                        "read_local_scientific_method_producer_acceptance_v1"),
})
LOCAL_MUTABLE_STATE_NAMES = ("_TRUSTS", "_PRE_STORE", "_SCOPE_BINDINGS", "_FAILURES", "_EXISTING")
_TRUSTS = weakref.WeakKeyDictionary()
_PRE_STORE = weakref.WeakKeyDictionary()
_SCOPE_BINDINGS = weakref.WeakKeyDictionary()
_FAILURES = {}
_EXISTING = {}

class LocalAcceptanceRefusal(ValueError):
    def __init__(self, code):
        self.code = code
        super().__init__(code)

class LocalAcceptanceUnavailable(RuntimeError):
    def __init__(self, code):
        self.code = code
        self.actual_qualification = None
        super().__init__(code)

def _need(value, code):
    if not value:
        raise LocalAcceptanceRefusal(code)

def _missing(value, code):
    if not value:
        raise LocalAcceptanceUnavailable(code)

def _sha(raw):
    _need(type(raw) is bytes, "LOCAL_ACCEPTANCE_ORIGINAL_BYTES")
    return hashlib.sha256(raw).hexdigest()

def _pairs(rows):
    value = {}
    for key, item in rows:
        _need(key not in value, "LOCAL_ACCEPTANCE_DUPLICATE_JSON_KEY")
        value[key] = item
    return value

def _number(text):
    raise LocalAcceptanceRefusal("LOCAL_ACCEPTANCE_NONFINITE_OR_FLOAT_TOKEN")

def _object(raw):
    _need(type(raw) is bytes and bool(raw), "LOCAL_ACCEPTANCE_NONEMPTY_BYTES")
    value = json.loads(raw.decode("utf-8", "strict"), object_pairs_hook=_pairs,
                       parse_float=_number, parse_constant=_number)
    _need(type(value) is dict, "LOCAL_ACCEPTANCE_OBJECT")
    return value

def _pin(raw):
    return {"bytes": len(raw), "sha256": _sha(raw)}

def _raw_member(custody, ref):
    _need(type(ref) in (dict, types.MappingProxyType) and
          set(ref) == {"member_id", "bytes", "sha256"} and
          type(ref["member_id"]) is str and bool(ref["member_id"]) and
          type(ref["bytes"]) is int and ref["bytes"] > 0 and
          type(ref["sha256"]) is str and len(ref["sha256"]) == 64 and
          all(c in "0123456789abcdef" for c in ref["sha256"]),
          "LOCAL_ACCEPTANCE_MEMBER_REF")
    raw = custody.member_raw(ref["member_id"])
    _need(_pin(raw) == {"bytes": ref["bytes"], "sha256": ref["sha256"]},
          "LOCAL_ACCEPTANCE_ORIGINAL_RAW_PIN")
    return raw

def _original(custody, ref, raw):
    _need(raw is _raw_member(custody, ref), "LOCAL_ACCEPTANCE_ORIGINAL_RAW_IDENTITY")

def _matches_raw(custody, ref, raw):
    _need(_raw_member(custody, ref) is raw, "LOCAL_ACCEPTANCE_SAME_ORIGINAL_RAW")

def _exports(custody, member_id, module):
    _need(type(module) is types.ModuleType and sys.modules.get(module.__name__) is module,
          "LOCAL_ACCEPTANCE_GENUINE_MODULE")
    return dict(assert_installed_source_exports(custody=custody,
        member_id=member_id, module=module))

def _function(custody, member_id, module, name):
    value = _exports(custody, member_id, module).get(name)
    _need(type(value) is types.FunctionType and value is vars(module).get(name) and
          value.__globals__ is vars(module), "LOCAL_ACCEPTANCE_FIXED_FUNCTION")
    return value


def _original_migration_factory_hook_v1(state, name):
    _need(type(name) is str and name in (
        "assert_original_closed_store_migration_source_v1",
        "close_original_closed_store_migration_native_source_v1"),
        "LOCAL_MIGRATION_FIXED_PRIVATE_ENTRY_HOOK")
    module = state["factory_module"]
    # Source5 verifies every Function/Class declaration in this original Module.
    _exports(state["custody"], state["factory_member"], module)
    fn = vars(module).get(name)
    _need(type(fn) is types.FunctionType and fn.__globals__ is vars(module),
          "LOCAL_MIGRATION_ORIGINAL_PRIVATE_ENTRY_FUNCTION")
    return fn

def _token(value):
    # Immutable DATA snapshots retain identity as well as every nested value.
    if type(value) is types.MappingProxyType:
        return (id(value), tuple((key, _token(item)) for key, item in value.items()))
    if type(value) is tuple:
        return (id(value), tuple(_token(item) for item in value))
    if type(value) in (str, bytes, int, bool, type(None)):
        return (type(value), value)
    return (type(value), id(value))

def _cause(first, secondary):
    old = _FAILURES.get(id(first))
    if old is None or old[0] is not first:
        old = (first, ())
    rows = old[1]
    for error in secondary:
        if error is not first and not any(error is item for item in rows):
            rows += (error,)
    _FAILURES[id(first)] = (first, rows)

def qualification_failure_custody(original_error):
    old = _FAILURES.get(id(original_error))
    if old is None or old[0] is not original_error:
        return None
    return {"first": old[0], "secondary": old[1],
            "physical_resource_return": "NOT_OBSERVED_BY_VERIFIER"}

def _schema_validate(value, rule, defs):
    # Only the exact pinned local Root grammar is interpreted, never a remote
    # schema or a caller-selected extension. No format/signature is inferred.
    if "$ref" in rule:
        reference = rule["$ref"]
        _need(type(reference) is str and reference.startswith("#/$defs/") and
              reference[8:] in defs, "LOCAL_ACCEPTANCE_SCHEMA_LOCAL_REF")
        _schema_validate(value, defs[reference[8:]], defs)
    if "type" in rule:
        kinds = {"object": dict, "string": str, "integer": int,
                 "null": type(None), "boolean": bool}
        _need(rule["type"] in kinds and type(value) is kinds[rule["type"]],
              "LOCAL_ACCEPTANCE_SCHEMA_TYPE")
    if "const" in rule:
        _need(type(value) is type(rule["const"]) and value == rule["const"],
              "LOCAL_ACCEPTANCE_SCHEMA_CONST")
    if "enum" in rule:
        _need(any(type(value) is type(item) and value == item for item in rule["enum"]),
              "LOCAL_ACCEPTANCE_SCHEMA_ENUM")
    if type(value) is dict:
        required = rule.get("required", ())
        _need(all(key in value for key in required), "LOCAL_ACCEPTANCE_SCHEMA_REQUIRED")
        properties = rule.get("properties", {})
        if rule.get("additionalProperties") is False:
            _need(set(value) <= set(properties), "LOCAL_ACCEPTANCE_SCHEMA_CLOSED")
        for key in value.keys() & properties.keys():
            _schema_validate(value[key], properties[key], defs)
    if type(value) is str:
        _need(len(value) >= rule.get("minLength", 0) and
              len(value) <= rule.get("maxLength", len(value)), "LOCAL_ACCEPTANCE_SCHEMA_LENGTH")
        if "pattern" in rule:
            _need(rule["pattern"] == "^[0-9a-f]{64}$" and len(value) == 64 and
                  all(c in "0123456789abcdef" for c in value),
                  "LOCAL_ACCEPTANCE_SCHEMA_SHA")
    if type(value) is int:
        _need(value >= rule.get("minimum", value), "LOCAL_ACCEPTANCE_SCHEMA_MINIMUM")
    if "oneOf" in rule:
        count = 0
        for option in rule["oneOf"]:
            try:
                _schema_validate(value, option, defs)
            except LocalAcceptanceRefusal:
                continue
            count += 1
        _need(count == 1, "LOCAL_ACCEPTANCE_SCHEMA_ONEOF")
    for part in rule.get("allOf", ()):
        if "if" in part:
            try:
                _schema_validate(value, part["if"], defs)
            except LocalAcceptanceRefusal:
                selected = part.get("else")
            else:
                selected = part.get("then")
            if selected is not None:
                _schema_validate(value, selected, defs)
        else:
            _schema_validate(value, part, defs)

def _grammar(state, raw, kind):
    schema = _object(state["snapshot"]["anchor_raws"]["schema"])
    value = _object(raw)
    _schema_validate(value, schema["$defs"][kind], schema["$defs"])
    return value

def _replay_refs(custody, value):
    if type(value) is dict:
        if set(value) == {"member_id", "bytes", "sha256"}:
            _raw_member(custody, value)
        else:
            for child in value.values():
                _replay_refs(custody, child)
    elif type(value) is list:
        for child in value:
            _replay_refs(custody, child)

class LocalOfflineTrustBinding:
    __slots__ = ("__weakref__",)
    def __init__(self):
        _need(sys._getframe(1).f_code is bind_local_offline_trust_from_bootstrap_v1.__code__,
              "LOCAL_ACCEPTANCE_FIXED_TRUST_FACTORY")

def _anchor_snapshot(anchor):
    fields = ("contract_id", "installation_id", "actor_id", "anchor_refs", "anchor_raws",
        "role_bindings", "store_directory", "store_policy", "policy_module", "policy_member_id",
        "namespace_module", "namespace_member_id", "persistent_store", "scope",
        "pre_store_actor_ref", "pre_store_actor_raw")
    _missing(all(name in vars(anchor) for name in fields),
             "LOCAL_INDEPENDENT_ANCHOR_INPUT_CONTRACT_NOT_DELIVERED")
    row = {key: vars(anchor)[key] for key in fields}
    _missing(row["contract_id"] == BOOTSTRAP_CONTRACT,
             "LOCAL_INDEPENDENT_ANCHOR_CONTRACT_NOT_DELIVERED")
    _need(all(type(row[name]) is str and row[name] for name in
          ("installation_id", "actor_id", "policy_member_id", "namespace_member_id")),
          "LOCAL_ACCEPTANCE_ANCHOR_LITERAL_IDENTITIES")
    for name in ("anchor_refs", "anchor_raws", "role_bindings", "persistent_store", "scope"):
        _need(type(row[name]) is types.MappingProxyType, "LOCAL_ACCEPTANCE_IMMUTABLE_ANCHOR")
    _need(set(row["scope"]) == _SCOPE_FIELDS and
          all(type(value) is str and value for value in row["scope"].values()) and
          row["scope"]["mode_id"] == "material_mode" and row["scope"]["path_id"] == "Path_A",
          "LOCAL_ACCEPTANCE_ANCHOR_SCOPE_FIVE")
    _need(set(row["persistent_store"]) == {"store_id", "namespace_id", "identity_binding_ref"} and
          all(type(row["persistent_store"][key]) is str and row["persistent_store"][key]
              for key in ("store_id", "namespace_id")), "LOCAL_ACCEPTANCE_ANCHOR_STORE")
    _need(set(row["anchor_refs"]) == set(row["anchor_raws"]) and
          {"schema", "abi", "contract", "independent_anchor_acceptance"} <= set(row["anchor_refs"]) and
          all(type(ref) is types.MappingProxyType for ref in row["anchor_refs"].values()) and
          set(row["role_bindings"]) <= _TRUST_ROLES,
          "LOCAL_ACCEPTANCE_ORIGINAL_ANCHOR_EVIDENCE")
    for binding in row["role_bindings"].values():
        _need(type(binding) is types.MappingProxyType and set(binding) == _BOUND_REFS and
              all(type(ref) is types.MappingProxyType for ref in binding.values()),
              "LOCAL_ACCEPTANCE_PROTECTED_ROLE_BINDING")
    _need(type(row["persistent_store"]["identity_binding_ref"]) is types.MappingProxyType and
          type(row["pre_store_actor_ref"]) is types.MappingProxyType,
          "LOCAL_ACCEPTANCE_IMMUTABLE_PROTECTED_REFS")
    return row

def _anchor_call(state, name, **kwargs):
    method, code = state["methods"][name]
    _need(vars(state["anchor_class"]).get(name) is method and method.__code__ is code,
          "LOCAL_ACCEPTANCE_PROTECTED_METHOD_DRIFT")
    result = method(state["anchor"], original_custody=state["custody"], **kwargs)
    _need(result is None, "LOCAL_ACCEPTANCE_PROTECTED_NONE_OR_ORIGINAL_RAISE")

def bind_local_offline_trust_from_bootstrap_v1(*, original_custody,
        bootstrap_module, bootstrap_member_id, original_authenticated_anchor):
    _missing(type(bootstrap_module) is types.ModuleType and bootstrap_module.__name__ == _BOOT_MODULE,
             "LOCAL_INDEPENDENT_INSTALLATION_BOOTSTRAP_NOT_DELIVERED")
    exports = _exports(original_custody, bootstrap_member_id, bootstrap_module)
    factory, anchor_class = exports.get(_BOOT_FACTORY), exports.get("IndependentLocalInstallationTrustAnchor")
    frame = sys._getframe(1)
    _need(type(factory) is types.FunctionType and frame.f_code is factory.__code__ and
          frame.f_globals is vars(bootstrap_module) and type(anchor_class) is type and
          type(original_authenticated_anchor) is anchor_class,
          "LOCAL_ACCEPTANCE_ACTUAL_BOOTSTRAP_FRAME_ANCHOR")
    methods = {}
    for name in _ANCHOR_METHODS:
        method = vars(anchor_class).get(name)
        _missing(type(method) is types.FunctionType,
                 "LOCAL_PROTECTED_OFFLINE_PROTOCOL_SOURCE_NOT_DELIVERED:" + name)
        methods[name] = (method, method.__code__)
    state = {"custody": original_custody, "bootstrap": bootstrap_module,
        "member": bootstrap_member_id, "factory": factory, "factory_code": factory.__code__,
        "anchor": original_authenticated_anchor, "anchor_class": anchor_class, "methods": methods}
    # The fixed independent provisioning check is before public field use.
    _anchor_call(state, "assert_independently_accepted_originals_v1")
    state["snapshot"] = _anchor_snapshot(original_authenticated_anchor)
    state["snapshot_values"] = tuple(_token(value) for value in state["snapshot"].values())
    for name, ref in state["snapshot"]["anchor_refs"].items():
        _original(original_custody, ref, state["snapshot"]["anchor_raws"][name])
    for role, pin in (("schema", SCHEMA_PIN), ("abi", ABI_PIN), ("contract", CONTRACT_PIN)):
        raw = state["snapshot"]["anchor_raws"][role]
        _need((len(raw), _sha(raw)) == pin, "LOCAL_ACCEPTANCE_EXACT_ROOT_CONTRACT_PIN")
    _original(original_custody, state["snapshot"]["pre_store_actor_ref"],
              state["snapshot"]["pre_store_actor_raw"])
    _replay_refs(original_custody, dict(state["snapshot"]["persistent_store"]))
    original_custody.replay()
    binding = LocalOfflineTrustBinding()
    _TRUSTS[binding] = state
    return binding

def _trust(binding, custody):
    _missing(type(binding) is LocalOfflineTrustBinding and binding in _TRUSTS,
             "LOCAL_INDEPENDENT_INSTALLATION_TRUST_BINDING_NOT_DELIVERED")
    state = _TRUSTS[binding]
    _need(state["custody"] is custody, "LOCAL_ACCEPTANCE_SAME_CUSTODY")
    exports = _exports(custody, state["member"], state["bootstrap"])
    _need(exports.get(_BOOT_FACTORY) is state["factory"] and
          state["factory"].__code__ is state["factory_code"] and
          exports.get("IndependentLocalInstallationTrustAnchor") is state["anchor_class"],
          "LOCAL_ACCEPTANCE_BOOTSTRAP_SOURCE_DRIFT")
    _anchor_call(state, "assert_independently_accepted_originals_v1")
    current = _anchor_snapshot(state["anchor"])
    _need(tuple(_token(value) for value in current.values()) == state["snapshot_values"],
          "LOCAL_ACCEPTANCE_ANCHOR_OBJECT_OR_NESTED_DRIFT")
    for name, ref in current["anchor_refs"].items():
        _original(custody, ref, current["anchor_raws"][name])
    _original(custody, current["pre_store_actor_ref"], current["pre_store_actor_raw"])
    for refs in current["role_bindings"].values():
        for ref in refs.values():
            _raw_member(custody, ref)
    custody.replay()
    return state

def _sources(custody, members):
    _need(type(members) is types.MappingProxyType and set(members) == _CORE_NAMES,
          "LOCAL_ACCEPTANCE_CORE_SOURCE_MAP_FIVE")
    for name in members:
        module = sys.modules.get("mas_installed_product." + name)
        _missing(module is not None, "LOCAL_ACCEPTANCE_FIXED_CORE_SOURCE_NOT_DELIVERED")
        _exports(custody, members[name], module)
    return tuple((name, members[name], custody.member_raw(members[name])) for name in members)

def _inputs(custody, auth_inputs, roles):
    _need(type(auth_inputs) is types.MappingProxyType and set(auth_inputs) == _AUTH_ROLES,
          "LOCAL_ACCEPTANCE_ORIGINAL_FOUR_ROLE_MAP")
    result = {}
    for role in roles:
        ref = auth_inputs[role]
        _missing(ref is not None, "LOCAL_ACCEPTANCE_" + role.upper() + "_RAW_NOT_DELIVERED")
        result[role] = (ref, _raw_member(custody, ref))
    return types.MappingProxyType(result)

def _accept(state, role, pair):
    custody, snapshot = state["custody"], state["snapshot"]
    envelope_ref, envelope_raw = pair
    _original(custody, envelope_ref, envelope_raw)
    env = _grammar(state, envelope_raw, "envelope")
    statement_ref = env["statement_ref"]
    statement_raw = _raw_member(custody, statement_ref)
    statement = _grammar(state, statement_raw, "statement")
    _need(statement["role"] == role and statement["installation_id"] == snapshot["installation_id"],
          "LOCAL_ACCEPTANCE_EXACT_ROLE_INSTALLATION")
    _missing(role in snapshot["role_bindings"], "LOCAL_ACCEPTANCE_ROLE_PROTOCOL_NOT_DELIVERED")
    expected = snapshot["role_bindings"][role]
    _need(all(statement[key] == dict(expected[key]) for key in _BOUND_REFS - {"protocol_ref"}) and
          env["protocol_ref"] == dict(expected["protocol_ref"]) and
          env["issuer_binding_ref"] == statement["issuer_binding_ref"],
          "LOCAL_ACCEPTANCE_ISSUER_PROTOCOL_POLICY_TRUST_SOURCE_JOIN")
    verifier_raw = custody.member_raw(state["core_members"][_OWN_NAME])
    _matches_raw(custody, statement["verifier_source_ref"], verifier_raw)
    _replay_refs(custody, env)
    _replay_refs(custody, statement)
    proof_ref, proof_raw = env["proof_ref"], _raw_member(custody, env["proof_ref"])
    _need(proof_ref["member_id"] not in (statement_ref["member_id"], envelope_ref["member_id"]) and
          proof_raw is not statement_raw and proof_raw is not envelope_raw,
          "LOCAL_ACCEPTANCE_PROOF_NOT_SELF_REFERENTIAL")
    # Actual authentication and bounded nonrevocation/validity are owned by
    # independently provisioned fixed Source, not by this shape/hash parser.
    _anchor_call(state, "authenticate_original_offline_statement_v1", role=role,
        statement_ref=statement_ref, statement_raw=statement_raw,
        envelope_ref=envelope_ref, envelope_raw=envelope_raw,
        proof_ref=proof_ref, proof_raw=proof_raw, protocol_ref=env["protocol_ref"],
        issuer_binding_ref=statement["issuer_binding_ref"])
    _anchor_call(state, "assert_original_role_validity_v1",
                 role=role, statement_raw=statement_raw)
    return statement, statement_ref, statement_raw

def _persistent(state, payload):
    _need(payload["persistent_store"] == dict(state["snapshot"]["persistent_store"]),
          "LOCAL_ACCEPTANCE_EXACT_PERSISTENT_STORE")

def _actor(state, pair, installation_ref, stage):
    actor, ref, raw = _accept(state, "actor", pair)
    payload = actor["payload"]
    _need(payload["installation_acceptance_ref"] == installation_ref and payload["stage"] == stage,
          "LOCAL_ACCEPTANCE_ACTOR_STAGE_INSTALLATION")
    _persistent(state, payload)
    return actor, ref, raw

def _installation_actor(state, raws, *, stage, operation=None):
    installation, installation_ref, installation_raw = _accept(state, "installation", raws["installation"])
    actor, actor_ref, actor_raw = _actor(state, raws["actor"], installation_ref, stage)
    if operation is not None:
        _need(type(operation) is str and bool(operation), "LOCAL_ACCEPTANCE_ACTUAL_OPERATION_LITERAL")
        _anchor_call(state, "assert_original_operation_v1", operation=operation,
            installation_statement_raw=installation_raw, actor_statement_raw=actor_raw)
    return installation, actor, installation_ref, actor_ref
class LocalPreStoreVerification:
    __slots__ = ("__weakref__",)
    def __init__(self):
        _need(sys._getframe(1).f_code is verify_pre_store_installation_actor_v1.__code__,
              "LOCAL_PRESTORE_FIXED_FACTORY")

    def original_store_construction_inputs_v1(self):
        state = _pre(self)
        _need(not state["partial_consumed"], "LOCAL_PRESTORE_CONSTRUCTION_ALREADY_CONSUMED")
        return state["directory"], state["policy"], state["store_class"]


    def assert_original_closed_store_migration_action_v1(self, *, original_store,
            stage, original_observation=None):
        """Opt-in preimage action, separate from the postimage checkpoint gate."""
        state = _pre(self)
        hook = _original_migration_factory_hook_v1(state,
                         "assert_original_closed_store_migration_source_v1")
        frame = sys._getframe(1)
        _need(frame.f_code is hook.__code__ and frame.f_globals is vars(state["factory_module"])
              and state["partial_consumed"] and original_store is state["partial_owner"]
              and type(original_store) is state["store_class"] and type(stage) is str
              and stage in ("before_resources", "before_write", "backup_created", "identity_created", "after_commit"),
              "LOCAL_MIGRATION_ORIGINAL_PRESTORE_HOOK")
        values = vars(original_store)
        if stage == "before_resources":
            _need(values.get("_db") is None and values.get("_lock") is None
                  and state.get("migration_action") is None,
                  "LOCAL_MIGRATION_BEFORE_RESOURCES_ONCE")
            trust = _trust(state["trust"], state["custody"])
            installation_pair = _inputs(state["custody"], state["auth_inputs"],
                                          ("installation",))["installation"]
            pre_actor_pair = (trust["snapshot"]["pre_store_actor_ref"],
                              trust["snapshot"]["pre_store_actor_raw"])
            installation, actor, _, _ = _installation_actor(trust,
                {"installation": installation_pair, "actor": pre_actor_pair},
                stage="pre_store", operation="LOCAL_EXISTING_STORE_RECOVERY")
            action_ref = installation["continuity_ref"]
            _need(actor["continuity_ref"] == action_ref,
                  "LOCAL_MIGRATION_AUTHENTICATED_ACTION_JOIN")
            action_raw = _raw_member(state["custody"], action_ref)
            parser_module = sys.modules.get("mas_installed_product.local_original_store_checkpoint")
            if type(parser_module) is not types.ModuleType:
                raise LocalAcceptanceUnavailable("LOCAL_MIGRATION_ACTION_PARSER_NOT_SELECTED")
            declaration = _object(action_raw)
            _need(type(declaration) is dict and type(declaration.get("source_refs")) is dict,
                  "LOCAL_MIGRATION_ACTION_SOURCE_REFS")
            parser_ref = declaration["source_refs"]["checkpoint_parser"]
            dependency = _function(state["custody"], parser_ref["member_id"], parser_module,
                                  "original_store_migration_dependency_refs_source_v1")
            parse = _function(state["custody"], parser_ref["member_id"], parser_module,
                              "parse_original_store_migration_action_source_v1")
            originals, visited, queued = [], set(), list(dependency(action_raw))
            while queued:
                ref = queued.pop(0)
                _need(type(ref) in (dict, types.MappingProxyType)
                      and all(type(key) is str for key in ref)
                      and set(ref) == {"member_id", "bytes", "sha256"}
                      and type(ref["member_id"]) is str and type(ref["bytes"]) is int
                      and type(ref["sha256"]) is str, "LOCAL_MIGRATION_ORIGINAL_MEMBER_REF")
                raw = state["custody"].member_raw(ref["member_id"])
                _need(type(raw) is bytes and len(raw) == ref["bytes"]
                      and _sha(raw) == ref["sha256"], "LOCAL_MIGRATION_ORIGINAL_MEMBER_PIN")
                if ref["member_id"] in visited:
                    continue
                visited.add(ref["member_id"])
                originals.append((ref["member_id"], raw))
                try:
                    document = _object(raw)
                except (UnicodeDecodeError, ValueError):
                    continue
                pending = [document]
                while pending:
                    item = pending.pop()
                    if type(item) is dict:
                        if set(item) == {"member_id", "bytes", "sha256"}:
                            queued.append(item)
                        else:
                            pending.extend(item.values())
                    elif type(item) is list:
                        pending.extend(item)
            face = parse(original_action_raw=action_raw,
                         original_evidence_items=tuple(originals))
            action = face["action"]
            _need(dict(action["scope5"]) == dict(state["scope_data"])
                  and dict(action["persistent_store"]) == dict(state["subject"])
                  and action["root"] == state["directory"].as_posix(),
                  "LOCAL_MIGRATION_ORIGINAL_SCOPE_SUBJECT_ROOT")
            for alias, member in (("entry", state["factory_member"]),
                    ("application", state["store_member"]),
                    ("verifier", state["members"][_OWN_NAME]),
                    ("production_custody", trust["snapshot"]["policy_member_id"])):
                _need(action["source_refs"][alias]["member_id"] == member,
                      "LOCAL_MIGRATION_EXACT_OWNER_SELECTED_SOURCE")
                _matches_raw(state["custody"], action["source_refs"][alias],
                             state["custody"].member_raw(member))
            policy_class = _exports(state["custody"], trust["snapshot"]["policy_member_id"],
                                     trust["snapshot"]["policy_module"]).get("ProductionCustodyPolicy")
            _need(type(policy_class) is type and type(state["policy"]) is policy_class,
                  "LOCAL_MIGRATION_ORIGINAL_POLICY_CLASS")
            policy = state["policy"].document()
            _need(policy["initialization"] == "existing_only"
                  and policy["root"] == action["root"]
                  and policy_class.identity_raw(policy) == face["original_identity_raw"]
                  and dict(action["persistent_store"]["identity_binding_ref"]) ==
                      dict(action["identity_ref"]),
                  "LOCAL_MIGRATION_NEW_ORIGIN_POLICY_IDENTITY_JOIN")
            state["migration_action"] = {"face": face, "action_ref": action_ref,
                "action_raw": action_raw, "parser": parse, "parser_code": parse.__code__,
                "parser_globals": parse.__globals__, "parser_module": parser_module,
                "parser_member": parser_ref["member_id"],
                "installation_pair": installation_pair, "pre_actor_pair": pre_actor_pair}
            values["_closed_existing_migration_face"] = face
            state["custody"].replay()
            native_ref = action["native_owner_contract_ref"]
            native_raw = _raw_member(state["custody"], native_ref)
            native_contract = _object(native_raw)
            _need(native_contract.get("root") == action["root"]
                  and native_contract.get("backup_directory") == action["backup_directory"]
                  and native_contract.get("scope5") == dict(action["scope5"])
                  and native_contract.get("persistent_store") == dict(action["persistent_store"])
                  and native_contract.get("verifier_ref") == dict(action["source_refs"]["verifier"])
                  and native_contract.get("runtime_qualification_ref") == dict(action["runtime_qualification_ref"])
                  and native_contract.get("actual_write_permission_ref") == dict(action["actual_write_permission_ref"]),
                  "LOCAL_MIGRATION_NATIVE_CONTRACT_ACTUAL_ACTION_JOIN")
            native_source_ref = native_contract.get("source4_ref")
            _need(type(native_source_ref) is dict, "LOCAL_MIGRATION_NATIVE_SOURCE_REF")
            _matches_raw(state["custody"], native_source_ref,
                         state["custody"].member_raw(native_source_ref["member_id"]))
            native_module = sys.modules.get("mas_installed_product.installed_original_file_custody")
            native_class = _exports(state["custody"], native_source_ref["member_id"],
                                    native_module).get("InstalledFileCustody")
            physical = state["custody"].physical
            _need(type(native_class) is type and type(physical) is native_class,
                  "LOCAL_MIGRATION_ORIGINAL_NATIVE_CUSTODY_CLASS")
            methods = {}
            for name in ("acquire_original_store_native_resources_v1",
                         "assert_original_store_native_resources_v1",
                         "close_original_store_native_resources_v1"):
                fn = vars(native_class).get(name)
                _need(type(fn) is types.FunctionType and fn.__globals__ is vars(native_module),
                      "LOCAL_MIGRATION_FIXED_NATIVE_FUNCTION_CODE_GLOBALS")
                methods[name] = (fn, fn.__code__, fn.__globals__)
            retained = state["migration_action"]
            retained["native"] = {"raw": native_raw, "ref": native_ref,
                "source_ref": native_source_ref, "module": native_module,
                "class": native_class, "physical": physical, "methods": methods,
                "contract": native_contract}
            # Original Role/operation authentication above is an independent gate.
            # Native observations belong to MAS; no Root native callback is invented.
            physical_method = methods["acquire_original_store_native_resources_v1"][0]
            _need(physical_method(physical, original_custody=state["custody"],
                original_verification=self, original_store=original_store,
                verifier_ref=action["source_refs"]["verifier"], native_contract=native_contract,
                original_preimage_files=face["original_preimage_files"]) is None,
                "LOCAL_MIGRATION_ACTUAL_NATIVE_ACQUISITION_NONE_OR_RAISE")
            return None
        retained = state.get("migration_action")
        _missing(type(retained) is dict, "LOCAL_MIGRATION_ORIGINAL_ACTION_NOT_RETAINED")
        _need(values.get("_closed_existing_migration_face") is retained["face"],
              "LOCAL_MIGRATION_ACTION_OBJECT_DRIFT")
        _need(_function(state["custody"], retained["parser_member"], retained["parser_module"],
                        "parse_original_store_migration_action_source_v1") is retained["parser"]
              and retained["parser"].__code__ is retained["parser_code"]
              and retained["parser"].__globals__ is retained["parser_globals"],
              "LOCAL_MIGRATION_ORIGINAL_PARSER_SOURCE_DRIFT")
        native = self._migration_native_exports_v1(state)
        action = retained["face"]["action"]
        if stage == "before_write":
            # Current Role/operation gate before new writes. Cleanup does not repeat it.
            trust = _trust(state["trust"], state["custody"])
            _installation_actor(trust, {"installation": retained["installation_pair"],
                "actor": retained["pre_actor_pair"]},
                stage="pre_store", operation="LOCAL_EXISTING_STORE_RECOVERY")
        fn = native["methods"]["assert_original_store_native_resources_v1"][0]
        result = fn(native["physical"], original_custody=state["custody"],
            original_verification=self, original_store=original_store,
            verifier_ref=action["source_refs"]["verifier"], phase=stage,
            original_observation=original_observation)
        if stage == "after_commit":
            _need(type(result) is dict and result["original_partial"] is original_store
                  and result["original_lock"] is values.get("_lock")
                  and result["original_connection"] is values.get("_db")
                  and result["independent_checkpoint_acceptance"] is None,
                  "LOCAL_MIGRATION_ACTUAL_POSTIMAGE_NATIVE_DATA_NOT_ACCEPTANCE")
            values["_closed_existing_migration_outcome"]["postimage_file_custody"] = result
        else:
            _need(result is None, "LOCAL_MIGRATION_NATIVE_ASSERT_NONE_OR_RAISE")
        return None

    def _migration_native_exports_v1(self, state):
        retained = state.get("migration_action")
        native = retained.get("native") if type(retained) is dict else None
        _missing(type(native) is dict, "LOCAL_MIGRATION_NATIVE_ORIGINAL_BINDING_NOT_DELIVERED")
        _matches_raw(state["custody"], native["ref"], native["raw"])
        cls = _exports(state["custody"], native["source_ref"]["member_id"],
                       native["module"]).get("InstalledFileCustody")
        _need(cls is native["class"] and state["custody"].physical is native["physical"]
              and type(native["physical"]) is cls,
              "LOCAL_MIGRATION_RETAINED_ORIGINAL_NATIVE_MODULE_CLASS")
        for name, (fn, code, original_globals) in native["methods"].items():
            _need(vars(cls).get(name) is fn and fn.__code__ is code
                  and fn.__globals__ is original_globals
                  and original_globals is vars(native["module"]),
                  "LOCAL_MIGRATION_RETAINED_NATIVE_FUNCTION_CODE_GLOBALS")
        return native

    def close_original_closed_store_migration_native_resources_v1(self, *, original_store):
        state = _pre(self)
        hook = _original_migration_factory_hook_v1(state,
                        "close_original_closed_store_migration_native_source_v1")
        frame = sys._getframe(1)
        _need(frame.f_code is hook.__code__ and frame.f_globals is vars(state["factory_module"])
              and original_store is state["partial_owner"] and state["partial_consumed"],
              "LOCAL_MIGRATION_FIXED_PARTIAL_NATIVE_CLEANUP_HOOK")
        retained = state.get("migration_action")
        if type(retained) is not dict or retained.get("native") is None:
            return ()
        # Source/raw/object replay only. No fresh Role/business actor on cleanup.
        native = self._migration_native_exports_v1(state)
        fn = native["methods"]["close_original_store_native_resources_v1"][0]
        result = fn(native["physical"], original_custody=state["custody"],
            original_verification=self, original_store=original_store,
            verifier_ref=retained["face"]["action"]["source_refs"]["verifier"])
        _need(type(result) is tuple and all(isinstance(error, BaseException) for error in result),
              "LOCAL_MIGRATION_ORIGINAL_NATIVE_CLEANUP_ERRORS")
        return result

    def assert_original_closed_existing_checkpoint_v1(self, *, original_store,
            stage, original_observation=None):
        """Original PRE_STORE chain; DATA shape never supplies acceptance."""
        state = _pre(self)
        hook = _function(state["custody"], state["factory_member"], state["factory_module"],
                         "assert_original_closed_existing_store_checkpoint_v1")
        caller = sys._getframe(1)
        _need(caller.f_code is hook.__code__ and caller.f_globals is vars(state["factory_module"])
              and state["partial_consumed"] and original_store is state["partial_owner"]
              and type(original_store) is state["store_class"]
              and type(stage) is str and stage in ("before_resources", "after_readback"),
              "LOCAL_EXISTING_CHECKPOINT_ORIGINAL_PRESTORE_HOOK")
        values = vars(original_store)
        retained = state.get("closed_existing_checkpoint")
        if stage == "before_resources":
            _need(retained is None and values.get("_db") is None and values.get("_lock") is None,
                  "LOCAL_EXISTING_CHECKPOINT_BEFORE_RESOURCES_ONCE")
            trust = _trust(state["trust"], state["custody"])
            installation_pair = _inputs(state["custody"], state["auth_inputs"], ("installation",))["installation"]
            pre_actor_pair = (trust["snapshot"]["pre_store_actor_ref"], trust["snapshot"]["pre_store_actor_raw"])
            installation, actor, _, _ = _installation_actor(trust,
                {"installation": installation_pair, "actor": pre_actor_pair},
                stage="pre_store", operation="LOCAL_EXISTING_STORE_RECOVERY")
            continuity_ref = installation["continuity_ref"]
            _need(actor["continuity_ref"] == continuity_ref,
                  "LOCAL_EXISTING_CHECKPOINT_INDEPENDENT_ROLE_CONTINUITY_JOIN")
            continuity_raw = _raw_member(state["custody"], continuity_ref)
            declaration = _object(continuity_raw)
            _missing(type(declaration) is dict and
                declaration.get("schema_version") in (
                    "mas-original-existing-store-continuity/0.1-source-proposed",
                    "mas-original-existing-store-continuity/0.2-new-binding-origin-source-proposed")
                and type(declaration.get("source_refs")) is dict,
                "LOCAL_EXISTING_ORIGINAL_CONTINUITY_BODY_NOT_DELIVERED")
            parser_module = sys.modules.get("mas_installed_product.local_original_store_checkpoint")
            inventory_module = sys.modules.get("mas_installed_product.local_original_store_readonly_inventory")
            _missing(type(parser_module) is types.ModuleType and type(inventory_module) is types.ModuleType,
                     "LOCAL_EXISTING_CHECKPOINT_PARSER_INVENTORY_SOURCE_NOT_SELECTED")
            parser_ref = declaration["source_refs"]["checkpoint_parser"]
            inventory_ref = declaration["source_refs"]["readonly_inventory"]
            _matches_raw(state["custody"], parser_ref, state["custody"].member_raw(parser_ref["member_id"]))
            new_origin = declaration["schema_version"] == "mas-original-existing-store-continuity/0.2-new-binding-origin-source-proposed"
            dependency_name = ("original_store_checkpoint_dependency_refs_new_binding_origin_source_v1"
                if new_origin else "original_store_checkpoint_dependency_refs_source_v1")
            parse_name = ("parse_original_store_checkpoint_continuity_new_binding_origin_source_v1"
                if new_origin else "parse_original_store_checkpoint_continuity_source_v1")
            dependency = _function(state["custody"], parser_ref["member_id"], parser_module,
                                  dependency_name)
            parse = _function(state["custody"], parser_ref["member_id"], parser_module,
                              parse_name)
            read = _function(state["custody"], inventory_ref["member_id"], inventory_module,
                             "read_original_existing_store_full_inventory_source_v1")
            refs = dependency(continuity_raw)
            _need(type(refs) is tuple, "LOCAL_EXISTING_CHECKPOINT_DEPENDENCY_TUPLE")
            def held_evidence(ref):
                # Empty owner-lock is an original member, not an empty auth message.
                _need(type(ref) in (dict, types.MappingProxyType) and
                    all(type(key) is str for key in ref) and
                    set(ref) == {"member_id", "bytes", "sha256"} and
                    type(ref["member_id"]) is str and bool(ref["member_id"]) and
                    type(ref["bytes"]) is int and ref["bytes"] >= 0 and
                    type(ref["sha256"]) is str and len(ref["sha256"]) == 64 and
                    all(char in "0123456789abcdef" for char in ref["sha256"]),
                    "LOCAL_EXISTING_ORIGINAL_EVIDENCE_REF")
                raw = state["custody"].member_raw(ref["member_id"])
                _need(type(raw) is bytes and len(raw) == ref["bytes"] and
                    _sha(raw) == ref["sha256"], "LOCAL_EXISTING_ORIGINAL_EVIDENCE_PIN")
                return raw
            # Walk only original immutable member refs, never modules/registries.
            originals, queued, visited = [], list(refs), set()
            while queued:
                ref = queued.pop(0)
                raw = held_evidence(ref)
                identifier = ref["member_id"]
                if identifier in visited:
                    continue
                visited.add(identifier)
                originals.append((identifier, raw))
                try:
                    document = _object(raw)
                except (UnicodeDecodeError, ValueError):
                    continue
                pending = [document]
                while pending:
                    value = pending.pop()
                    if type(value) is dict:
                        if set(value) == {"member_id", "bytes", "sha256"}:
                            queued.append(value)
                        else:
                            pending.extend(value.values())
                    elif type(value) is list:
                        pending.extend(value)
            face = parse(original_continuity_raw=continuity_raw, original_evidence_items=tuple(originals))
            _need(type(face) is types.MappingProxyType and face["original_continuity_raw"] is continuity_raw,
                  "LOCAL_EXISTING_ORIGINAL_PARSED_FACE")
            continuum, checkpoint = face["continuity"], face["checkpoint"]
            _need("LOCAL_EXISTING_STORE_RECOVERY" in continuum["permitted_operations"] and
                  dict(continuum["scope5"]) == dict(state["scope_data"]) and
                  dict(continuum["persistent_store"]) == dict(state["subject"]),
                  "LOCAL_EXISTING_AUTHENTICATED_SCOPE_STORE_OPERATION")
            for name, member in (("entry", state["factory_member"]), ("application", state["store_member"]),
                                ("verifier", state["members"][_OWN_NAME]),
                                ("production_custody", trust["snapshot"]["policy_member_id"]),
                                ("reviewed_material_store", trust["snapshot"]["namespace_member_id"])):
                _need(continuum["source_refs"][name]["member_id"] == member,
                      "LOCAL_EXISTING_EXACT_SELECTED_SOURCE_MEMBER")
                _matches_raw(state["custody"], continuum["source_refs"][name], state["custody"].member_raw(member))
            policy = state["policy"]
            policy_document = policy.document()
            _need(policy_document["initialization"] == "existing_only"
                  and policy_document["existing_store_binding"]["continuity_kind"] == "independently_accepted_checkpoint"
                  and policy_document["existing_store_binding"]["genesis_authorization_id"] is None
                  and policy_document["existing_store_binding"]["expected_checkpoint_sha256"] ==
                      _sha(face["original_checkpoint_raw"])
                  and policy_document["independent_continuity_receipt_sha256"] == _sha(continuity_raw)
                  and type(policy).identity_raw(policy_document) == face["original_identity_raw"],
                  "LOCAL_EXISTING_ROLE_ACCEPTED_POLICY_IDENTITY_CHECKPOINT")
            for name, ref in (("application.sqlite3", checkpoint["database_ref"]),
                              ("application.sqlite3.owner", checkpoint["owner_lock_ref"]),
                              ("store_identity.json", continuum["identity_ref"])):
                _need(policy_document["existing_store_binding"]["files"][name] ==
                    {"bytes": ref["bytes"], "sha256": ref["sha256"]},
                    "LOCAL_EXISTING_POLICY_ORIGINAL_DATABASE_LOCK_IDENTITY_PIN")
            retained = {"face": face, "continuity_ref": continuity_ref, "continuity_raw": continuity_raw,
                "parser_module": parser_module, "parser_member": parser_ref["member_id"],
                "parser": parse, "parser_code": parse.__code__, "parser_globals": parse.__globals__,
                "parser_name": parse_name,
                "inventory_module": inventory_module, "inventory_member": inventory_ref["member_id"],
                "inventory": read, "inventory_code": read.__code__, "inventory_globals": read.__globals__,
                "after_returned": False, "observation": None}
            state["closed_existing_checkpoint"] = retained
            values["_closed_existing_checkpoint_verification"] = self
            values["_closed_existing_checkpoint_inventory"] = (read, read.__code__, read.__globals__)
        else:
            _missing(type(retained) is dict, "LOCAL_EXISTING_BEFORE_RESOURCE_CHECK_NOT_RETURNED")
            _need(retained["after_returned"] is False and type(original_observation) is tuple
                  and len(original_observation) == 5, "LOCAL_EXISTING_AFTER_READBACK_ONCE")
            face = retained["face"]
            parsed = retained["parser"]
            _need(_function(state["custody"], retained["parser_member"], retained["parser_module"],
                           retained["parser_name"]) is parsed
                  and parsed.__code__ is retained["parser_code"] and parsed.__globals__ is retained["parser_globals"],
                  "LOCAL_EXISTING_PARSER_SOURCE_DRIFT")
            reparsed = parsed(original_continuity_raw=retained["continuity_raw"],
                              original_evidence_items=face["original_evidence_items"])
            _need(reparsed["original_checkpoint_raw"] is face["original_checkpoint_raw"],
                  "LOCAL_EXISTING_CHECKPOINT_ORIGINAL_RAW_REPLAY")
            full = original_observation[4]
            _need(type(full) is tuple and len(full) == 3, "LOCAL_EXISTING_FULL_READONLY_INVENTORY")
            schema_rows, table_rows, snapshot = full
            expected_schema = tuple((row["type"], row["name"], row["tbl_name"], row["sql_raw_sha256"])
                                    for row in face["inventory"]["schema_objects"])
            actual_schema = tuple((kind, name, table, None if sql is None else
                                   hashlib.sha256(sql.encode("utf-8")).hexdigest())
                                  for kind, name, table, sql in schema_rows)
            _need(actual_schema == expected_schema and snapshot[0] is True and snapshot[1] is True
                  and snapshot[2] == snapshot[3], "LOCAL_EXISTING_ACTUAL_SCHEMA_SNAPSHOT_JOIN")
            expected_tables = face["inventory"]["table_inventory"]
            _need(len(table_rows) == len(expected_tables), "LOCAL_EXISTING_ALL_TABLES_REPLAY")
            for (table, columns, rows), expected in zip(table_rows, expected_tables):
                document = _object(_raw_member(state["custody"], expected["rows_raw_ref"]))
                typed_rows = tuple(tuple((cell[0], bytes.fromhex(cell[1])) for cell in row)
                                   for row in document["rows"])
                _need(table == expected["table"] and tuple(column[1] for column in columns) ==
                      expected["columns"] and len(rows) == expected["row_count"] and rows == typed_rows,
                      "LOCAL_EXISTING_FULL_ORIGINAL_RAW_ROWS_JOIN")
            _need(values.get("_db") is not None and values.get("_lock") is not None,
                  "LOCAL_EXISTING_ACTUAL_OWNER_ACQUISITION")
            retained["observation"] = original_observation
            retained["after_returned"] = True
        state["custody"].replay()
        return None

    def assert_original_existing_store_live_binding_v1(self, **arguments):
        state = _pre(self, require_factory=False)
        hook = _function(state["custody"], state["factory_member"], state["factory_module"],
                         "assert_original_existing_store_live_binding_v1")
        caller = sys._getframe(1)
        _need(caller.f_code is hook.__code__ and caller.f_globals is vars(state["factory_module"]),
              "LOCAL_EXISTING_LIVE_BINDING_ORIGINAL_ENTRY_HOOK")
        _need(set(arguments) == {"original_owner_resources", "original_custody", "original_scope5",
            "original_owner_acquisition_ref", "original_owner_acquisition_raw",
            "original_accepted_continuity_ref", "original_accepted_continuity_raw"},
            "LOCAL_EXISTING_LIVE_BINDING_CLOSED_ARGUMENTS")
        retained = state.get("closed_existing_checkpoint")
        _missing(type(retained) is dict and retained["after_returned"] is True
                 and state["completed"] and state["scope_bound"],
                 "LOCAL_EXISTING_ORIGINAL_COMPLETE_ACQUISITION_NOT_RETURNED")
        resources = arguments["original_owner_resources"]
        _need(type(resources) is tuple and len(resources) == 8 and
              arguments["original_custody"] is state["custody"] and
              arguments["original_scope5"] is state["scope_data"] and
              arguments["original_accepted_continuity_raw"] is retained["continuity_raw"] and
              dict(arguments["original_accepted_continuity_ref"]) == dict(retained["continuity_ref"]),
              "LOCAL_EXISTING_SAME_PRESTORE_CONTINUITY_ARGUMENTS")
        owner, namespace, db, mutex, lock, path, ledger, policy = resources
        values = vars(state["partial_owner"])
        _need(owner is state["partial_owner"] and namespace is state["namespace"]
              and db is state["db"] and mutex is state["mutex"] and lock is values.get("_lock")
              and path is values.get("path") and ledger is values.get("_owned_resource_closes")
              and policy is values.get("_production_custody"),
              "LOCAL_EXISTING_SAME_ORIGINAL_DB_LOCK_NAMESPACE_CLOSER")
        association = retained.get("owned_association")
        _missing(type(association) is tuple and len(association) == 5,
                 "LOCAL_EXISTING_INDEPENDENT_OWNED_ASSOCIATION_NOT_RETURNED")
        acquisition_ref, acquisition_raw, installation_pair, actor_pair, actual_scope = association
        _original(state["custody"], arguments["original_owner_acquisition_ref"],
                  arguments["original_owner_acquisition_raw"])
        _need(dict(arguments["original_owner_acquisition_ref"]) == dict(acquisition_ref) and
              arguments["original_owner_acquisition_raw"] is acquisition_raw and
              state["scope"] is actual_scope,
              "LOCAL_EXISTING_ORIGINAL_ACCEPTED_ACQUISITION_IDENTITY")
        # Recheck retained originals during cleanup, not business validity/operation.
        _original(state["custody"], acquisition_ref, acquisition_raw)
        for ref, raw in (installation_pair, actor_pair):
            _original(state["custody"], ref, raw)
        state["custody"].replay()
        return None
    def original_closed_existing_inventory_function_v1(self, *, original_store):
        state = _pre(self)
        hook = _function(state["custody"], state["factory_member"], state["factory_module"],
                        "original_closed_existing_store_inventory_function_v1")
        frame = sys._getframe(1)
        _need(frame.f_code is hook.__code__ and frame.f_globals is vars(state["factory_module"])
              and original_store is state["partial_owner"],
              "LOCAL_EXISTING_INVENTORY_ORIGINAL_ENTRY_HOOK")
        retained = state.get("closed_existing_checkpoint")
        _missing(type(retained) is dict and retained["after_returned"] is False,
                 "LOCAL_EXISTING_BEFORE_INVENTORY_NOT_RETURNED")
        read = retained["inventory"]
        _need(_function(state["custody"], retained["inventory_member"], retained["inventory_module"],
                        "read_original_existing_store_full_inventory_source_v1") is read
              and read.__code__ is retained["inventory_code"] and
              read.__globals__ is retained["inventory_globals"],
              "LOCAL_EXISTING_ORIGINAL_HELD_INVENTORY_SOURCE_DRIFT")
        state["custody"].replay()
        return read

    def retain_original_partial_store_v1(self, *, original_store,
            original_caller_module, original_caller_function, original_caller_frame):
        state = _pre(self)
        _need(not state["partial_consumed"] and type(original_store) is state["store_class"] and
              original_caller_module is state["store_module"] and
              original_caller_function is vars(state["store_class"]).get("__init__") and
              original_caller_function.__code__ is state["constructor_code"] and
              original_caller_frame.f_code is state["constructor_code"] and
              original_caller_frame.f_globals is vars(state["store_module"]) and
              original_caller_frame.f_locals.get("self") is original_store,
              "LOCAL_PRESTORE_ORIGINAL_CONSTRUCTOR_PARTIAL_ONCE")
        _hook(state, "retain_local_partial_store_before_resources_v1", original_store,
              original_caller_frame)
        state["partial_consumed"] = True
        state["partial_owner"] = original_store
        return None

    def complete_original_store_namespace_v1(self, *, original_store, original_namespace):
        state = _pre(self)
        hook_frame = sys._getframe(1)
        frame = hook_frame.f_back
        _need(state["partial_consumed"] and not state["completed"] and
              original_store is state["partial_owner"] and type(original_store) is state["store_class"] and
              type(original_namespace) is state["namespace_class"] and
              vars(original_namespace).get("owner") is original_store and
              vars(original_store).get("_reviewed_material_namespace") is original_namespace and
              vars(original_store).get("_db") is not None and vars(original_store).get("_mutex") is not None and
              frame.f_code is state["constructor_code"] and
              frame.f_globals is vars(state["store_module"]) and
              frame.f_locals.get("self") is original_store,
              "LOCAL_PRESTORE_SAME_COMPLETED_OWNER_NAMESPACE")
        _hook(state, "retain_local_completed_store_namespace_v1", original_store, frame)
        state["completed"] = True
        state["namespace"] = original_namespace
        state["db"], state["mutex"] = original_store._db, original_store._mutex
        return None

    def bind_original_scope_v1(self, *, original_scope):
        state = _pre(self)
        scope_class = _exports(state["custody"], state["factory_member"],
                               state["factory_module"]).get("LocalInstallationScope")
        _need(type(scope_class) is type and type(original_scope) is scope_class and
              state["completed"] and not state["scope_bound"] and
              vars(original_scope).get("owner") is state["partial_owner"] and
              vars(original_scope).get("original_store") is state["partial_owner"] and
              vars(original_scope).get("namespace") is state["namespace"] and
              vars(original_scope).get("original_store_namespace") is state["namespace"] and
              vars(original_scope).get("custody") is state["custody"] and
              vars(original_scope).get("local_product_source_members") is state["members"] and
              vars(original_scope).get("local_authentication_inputs") is state["auth_inputs"] and
              vars(original_scope).get("original_trust_binding") is state["trust"] and
              vars(original_scope).get("pre_store_verification") is self and
              dict(original_scope.expected_c12_scope) == dict(state["scope_data"]),
              "LOCAL_PRESTORE_SAME_ORIGINAL_SCOPE_ONCE")
        # Owned actor authentication follows real acquisition and precedes publish.
        raw_pairs = _inputs(state["custody"], state["auth_inputs"], ("installation", "actor"))
        installation, actor, _, _ = _installation_actor(
            _trust(state["trust"], state["custody"]), raw_pairs, stage="owned_store")
        retained = state.get("closed_existing_checkpoint")
        if retained is not None:
            _need(type(retained) is dict and retained["after_returned"] is True and
                  installation["continuity_ref"] == actor["continuity_ref"] ==
                  dict(retained["continuity_ref"]),
                  "LOCAL_EXISTING_ORIGINAL_OWNED_ROLE_CONTINUITY_JOIN")
            acquisition_ref = actor["payload"].get("owner_acquisition_ref")
            _missing(acquisition_ref is not None,
                     "LOCAL_EXISTING_INDEPENDENT_OWNER_ACQUISITION_NOT_DELIVERED")
            acquisition_raw = _raw_member(state["custody"], acquisition_ref)
            retained["owned_association"] = (types.MappingProxyType(acquisition_ref),
                acquisition_raw, raw_pairs["installation"], raw_pairs["actor"], original_scope)
        state["scope_bound"] = True
        state["scope"] = original_scope
        _SCOPE_BINDINGS[original_scope] = self
        return None

def _hook(state, name, store, constructor_frame):
    function = _function(state["custody"], state["factory_member"], state["factory_module"], name)
    frame = sys._getframe(2)
    _need(frame.f_code is function.__code__ and frame.f_globals is vars(state["factory_module"]) and
          frame.f_back is constructor_frame and constructor_frame.f_code is state["constructor_code"] and
          constructor_frame.f_globals is vars(state["store_module"]) and
          constructor_frame.f_locals.get("self") is store,
          "LOCAL_PRESTORE_ACTUAL_SOURCE_HOOK_CONSTRUCTOR_CHAIN")

def _same_source_rows(before, after):
    return len(before) == len(after) and all(a[0] == b[0] and a[1] == b[1] and a[2] is b[2]
                                          for a, b in zip(before, after))

def _pre(value, *, require_factory=True):
    if type(value) is OriginalExistingStoreContinuityVerification:
        return _existing(value, require_factory=require_factory)
    _missing(type(value) is LocalPreStoreVerification and value in _PRE_STORE,
             "LOCAL_PRESTORE_VERIFICATION_NOT_DELIVERED")
    state = _PRE_STORE[value]
    trust = _trust(state["trust"], state["custody"])
    _need(_same_source_rows(state["source_rows"], _sources(state["custody"], state["members"])),
          "LOCAL_PRESTORE_SOURCE_DRIFT")
    factory = _function(state["custody"], state["factory_member"], state["factory_module"], _BOOT_FACTORY)
    _need(factory is state["factory"] and factory.__code__ is state["factory_code"],
          "LOCAL_PRESTORE_FIXED_FACTORY_DRIFT")
    if require_factory:
        frame = sys._getframe(1)
        while frame is not None and frame.f_code is not state["factory_code"]:
            frame = frame.f_back
        _need(frame is not None and frame.f_globals is vars(state["factory_module"]),
              "LOCAL_PRESTORE_ACTUAL_FACTORY_FRAME")
    _need(trust["core_members"] is state["members"], "LOCAL_PRESTORE_SOURCE_MEMBERS_IDENTITY")
    return state

def verify_pre_store_installation_actor_v1(*, original_custody, original_trust_binding,
        local_product_source_members, local_authentication_inputs, expected_c12_scope,
        requested_store_subject, original_store_module, original_store_member_id,
        original_factory_module, original_factory_member_id, original_factory_function):
    state = _trust(original_trust_binding, original_custody)
    _need(original_factory_module.__name__ == _BOOT_MODULE and
          original_factory_function is _function(original_custody,
              original_factory_member_id, original_factory_module, _BOOT_FACTORY) and
          sys._getframe(1).f_code is original_factory_function.__code__ and
          sys._getframe(1).f_globals is vars(original_factory_module),
          "LOCAL_PRESTORE_GENUINE_FACTORY_INVOCATION")
    _need(type(expected_c12_scope) is types.MappingProxyType and set(expected_c12_scope) == _SCOPE_FIELDS and
          dict(expected_c12_scope) == dict(state["snapshot"]["scope"]),
          "LOCAL_PRESTORE_ORIGINAL_SCOPE_FIVE")
    source_rows = _sources(original_custody, local_product_source_members)
    _need("core_members" not in state or state["core_members"] is local_product_source_members,
          "LOCAL_PRESTORE_TRUST_SOURCE_MEMBER_IDENTITY")
    state["core_members"] = local_product_source_members
    subject = state["snapshot"]["persistent_store"]
    _need(type(requested_store_subject) is types.MappingProxyType and
          dict(requested_store_subject) == dict(subject), "LOCAL_PRESTORE_ACTUAL_REQUESTED_STORE_SUBJECT")
    # Four roles remain unchanged; the independent pre-store actor is separate.
    installation_pair = _inputs(original_custody, local_authentication_inputs, ("installation",))["installation"]
    pre_actor_pair = (state["snapshot"]["pre_store_actor_ref"], state["snapshot"]["pre_store_actor_raw"])
    _installation_actor(state, {"installation": installation_pair, "actor": pre_actor_pair},
                        stage="pre_store", operation="LOCAL_INSTALLATION_BOOTSTRAP")
    # A separately valid resource-return acceptance is required before acquisition.
    cleanup_pairs = _inputs(original_custody, local_authentication_inputs, ("cleanup",))
    cleanup, _, _ = _accept(state, "cleanup", cleanup_pairs["cleanup"])
    installation, installation_ref, _ = _accept(state, "installation", installation_pair)
    _need(cleanup["payload"]["installation_acceptance_ref"] == installation_ref,
          "LOCAL_PRESTORE_RESOURCE_CLEANUP_INSTALLATION_JOIN")
    snapshot = state["snapshot"]
    policy_class = _exports(original_custody, snapshot["policy_member_id"],
                            snapshot["policy_module"]).get("ProductionCustodyPolicy")
    store_class = _exports(original_custody, original_store_member_id,
                           original_store_module).get("Store")
    namespace_class = _exports(original_custody, snapshot["namespace_member_id"],
                              snapshot["namespace_module"]).get("ReviewedMaterialStore")
    _need(type(policy_class) is type and type(snapshot["store_policy"]) is policy_class and
          type(store_class) is type and type(namespace_class) is type,
          "LOCAL_PRESTORE_ORIGINAL_POLICY_OWNER_NAMESPACE_CLASSES")
    constructor = vars(store_class).get("__init__")
    _need(type(constructor) is types.FunctionType and constructor.__globals__ is vars(original_store_module),
          "LOCAL_PRESTORE_STORE_CONSTRUCTOR")
    # The protected installer retains actual directory/policy objects; the
    # statement never supplies a free caller-selected filesystem root.
    value = LocalPreStoreVerification()
    _PRE_STORE[value] = {"trust": original_trust_binding, "custody": original_custody,
        "members": local_product_source_members, "auth_inputs": local_authentication_inputs,
        "scope_data": expected_c12_scope, "source_rows": source_rows, "subject": subject,
        "directory": snapshot["store_directory"], "policy": snapshot["store_policy"],
        "store_class": store_class, "store_module": original_store_module,
        "store_member": original_store_member_id, "constructor_code": constructor.__code__,
        "namespace_class": namespace_class, "factory": original_factory_function,
        "factory_code": original_factory_function.__code__, "factory_module": original_factory_module,
        "factory_member": original_factory_member_id, "partial_consumed": False,
        "partial_owner": None, "completed": False, "namespace": None, "scope_bound": False}
    original_custody.replay()
    return value



# Existing owner association is distinct from constructor-derived _PRE_STORE.
# The real owner export below is deliberately a narrow Source dependency. Its
# accepted acquisition/continuity grammar has not been delivered; no JSON parser,
# callback or late observer is substituted for that original acceptance.
def _existing_borrow(value):
    # Identity lookup precedes any supplied object's hash/equality/attributes.
    module = sys.modules.get("mas_installed_product.local_original_store_continuity")
    _missing(type(module) is types.ModuleType,
        "LOCAL_EXISTING_CONTINUITY_SOURCE_NOT_DELIVERED")
    table = vars(module).get("_BORROWS")
    _missing(type(table) is dict, "LOCAL_EXISTING_ORIGINAL_BORROW_NOT_DELIVERED")
    row = table.get(id(value))
    _missing(type(row) is tuple and len(row) == 2 and row[0] is value and
        type(row[1]) is dict, "LOCAL_EXISTING_ORIGINAL_BORROW_NOT_DELIVERED")
    original = row[1]
    _need(original["modules"]["continuity"] is module,
        "LOCAL_EXISTING_SAME_ORIGINAL_BORROW_MODULE")
    exports = _exports(original["custody"], original["members"]["continuity"], module)
    cls = exports.get("OriginalStoreContinuityBorrow")
    _need(type(cls) is type and type(value) is cls,
        "LOCAL_EXISTING_GENUINE_ORIGINAL_BORROW_CLASS")
    return module, cls, original

def _existing_borrow_call(state, name):
    _need(name in ("replay_original_v1", "assert_original_live_owner_binding_v1"),
        "LOCAL_EXISTING_FIXED_BORROW_METHOD_NAME")
    module, cls, original = _existing_borrow(state["borrow"])
    _need(original["resources"] is state["resources"] and
        original["scope5"] is state["scope_data"] and
        original["custody"] is state["custody"] and
        original["original_rows"] is state["original_rows"],
        "LOCAL_EXISTING_SAME_ORIGINAL_BORROW_ASSOCIATION")
    function = vars(cls).get(name)
    _need(type(function) is types.FunctionType and
        function.__globals__ is vars(module), "LOCAL_EXISTING_FIXED_BORROW_METHOD")
    returned = function(state["borrow"])
    _need(returned is None, "LOCAL_EXISTING_BORROW_NONE_OR_ORIGINAL_RAISE")

def _existing_raws(state):
    for ref, raw in state["original_rows"]:
        _original(state["custody"], ref, raw)
    _existing_borrow_call(state, "replay_original_v1")
    _need(_same_source_rows(state["source_rows"],
        _sources(state["custody"], state["members"])),
        "LOCAL_EXISTING_ORIGINAL_CORE_SOURCE_DRIFT")
    state["custody"].replay()

def _existing_after(state, first):
    secondary = []
    try:
        _existing_raws(state)
    except BaseException as error:
        if first is None:
            first = error
        elif error is not first:
            secondary.append(error)
    if first is not None:
        _cause(first, secondary)
        raise first
    return None

def _existing_actor(state):
    trust = _trust(state["trust"], state["custody"])
    pairs = _inputs(state["custody"], state["auth_inputs"], ("installation", "actor"))
    installation, actor, installation_ref, actor_ref = _installation_actor(
        trust, pairs, stage="owned_store", operation="LOCAL_INSTALLATION_BOOTSTRAP")
    acquisition, continuity = state["original_rows"]
    _need(actor["payload"]["owner_acquisition_ref"] == dict(acquisition[0]) and
        actor["continuity_ref"] == dict(continuity[0]) and
        installation["continuity_ref"] == dict(continuity[0]),
        "LOCAL_EXISTING_SIGNED_ACQUISITION_CONTINUITY_REFS")
    # Root3 actor has no payload.scope field. Scope is joined through the
    # independently accepted snapshot and original pre-anchor subject.
    _existing_borrow_call(state, "assert_original_live_owner_binding_v1")
    return trust

def _existing(value, *, require_factory=True):
    _missing(type(value) is OriginalExistingStoreContinuityVerification,
        "LOCAL_EXISTING_ORIGINAL_VERIFICATION_NOT_DELIVERED")
    row = _EXISTING.get(id(value))
    _missing(type(row) is tuple and len(row) == 2 and row[0] is value,
        "LOCAL_EXISTING_ORIGINAL_VERIFICATION_NOT_DELIVERED")
    state = row[1]
    _existing_raws(state)
    factory = _function(state["custody"], state["factory_member"],
        state["factory_module"], _BOOT_FACTORY)
    _need(factory is state["factory"] and factory.__code__ is state["factory_code"],
        "LOCAL_EXISTING_FIXED_FACTORY_DRIFT")
    _trust(state["trust"], state["custody"])
    if require_factory:
        frame = sys._getframe(1)
        while frame is not None and frame.f_code is not state["factory_code"]:
            frame = frame.f_back
        _need(frame is not None and frame.f_globals is vars(state["factory_module"]),
            "LOCAL_EXISTING_ACTUAL_FIXED_FACTORY_FRAME")
    return state

def _existing_common(state, arguments):
    expected = {"original_borrow": state["borrow"],
        "original_owner_resources": state["resources"],
        "original_scope5": state["scope_data"], "original_custody": state["custody"],
        "original_owner_acquisition_ref": state["original_rows"][0][0],
        "original_owner_acquisition_raw": state["original_rows"][0][1],
        "original_accepted_continuity_ref": state["original_rows"][1][0],
        "original_accepted_continuity_raw": state["original_rows"][1][1]}
    _need(type(arguments) is dict and set(arguments) == set(expected),
        "LOCAL_EXISTING_CLOSED_ORIGINAL_ARGUMENTS")
    _need(all(arguments[name] is value for name, value in expected.items()),
        "LOCAL_EXISTING_ORIGINAL_ARGUMENT_IDENTITY")
    return None

class OriginalExistingStoreContinuityVerification:
    __slots__ = ("__weakref__",)
    def __init__(self):
        caller = sys._getframe(1)
        _need(caller.f_code is verify_original_existing_store_continuity_v1.__code__ and
            caller.f_globals is globals(), "LOCAL_EXISTING_FIXED_VERIFICATION_FACTORY")

    def assert_original_binding_v1(self, **arguments):
        state = _existing(self, require_factory=False)
        _existing_common(state, arguments)
        first = None
        try:
            # Retained association does not reauthenticate an expired business
            # actor during cleanup. Business operations retain their own gate.
            _existing_borrow_call(state, "assert_original_live_owner_binding_v1")
        except BaseException as error:
            first = error
        return _existing_after(state, first)

    def bind_original_scope_v1(self, *, original_scope, **arguments):
        state = _existing(self)
        _existing_common(state, arguments)
        first = None
        try:
            cls = _exports(state["custody"], state["factory_member"],
                state["factory_module"]).get("LocalInstallationScope")
            _need(type(cls) is type and type(original_scope) is cls,
                "LOCAL_EXISTING_GENUINE_SCOPE_CLASS")
            values = vars(original_scope)
            _need(state["scope"] is None and
                values.get("original_continuity_borrow") is state["borrow"] and
                values.get("pre_store_verification") is None and
                values.get("owner") is state["resources"][0] and
                values.get("original_store") is state["resources"][0] and
                values.get("namespace") is state["resources"][1] and
                values.get("original_store_namespace") is state["resources"][1] and
                values.get("db") is state["resources"][2] and
                values.get("mutex") is state["resources"][3] and
                values.get("custody") is state["custody"] and
                values.get("expected_c12_scope") is state["scope_data"] and
                values.get("local_product_source_members") is state["members"] and
                values.get("local_authentication_inputs") is state["auth_inputs"] and
                values.get("original_trust_binding") is state["trust"],
                "LOCAL_EXISTING_DISTINCT_SCOPE_ORIGINAL_RESOURCES")
            _existing_actor(state)
            _existing_after(state, None)
            state["scope"] = original_scope
            _SCOPE_BINDINGS[original_scope] = self
        except BaseException as error:
            first = error
        return _existing_after(state, first)

    def assert_original_cleanup_v1(self, *, original_scope,
            original_first_cause, **arguments):
        state = _existing(self, require_factory=False)
        _existing_common(state, arguments)
        first = None
        try:
            cls = _exports(state["custody"], state["factory_member"],
                state["factory_module"]).get("LocalInstallationScope")
            _need(type(cls) is type and type(original_scope) is cls and
                original_scope is state["scope"] and
                vars(original_scope).get("local_ingress_state") == "DRAINED" and
                vars(original_scope).get("business_ingress_inflight") == 0,
                "LOCAL_EXISTING_ORIGINAL_INGRESS_NOT_DRAINED")
            _need(original_first_cause is None or any(base is BaseException for base in
                type.__getattribute__(type(original_first_cause), "__mro__")),
                "LOCAL_EXISTING_ORIGINAL_FIRST_CAUSE")
            trust = _trust(state["trust"], state["custody"])
            pairs = _inputs(state["custody"], state["auth_inputs"], ("installation", "cleanup"))
            installation = _grammar(trust, pairs["installation"][1], "envelope")
            cleanup, _, _ = _accept(trust, "cleanup", pairs["cleanup"])
            _need(cleanup["payload"]["installation_acceptance_ref"] ==
                installation["statement_ref"] and cleanup["continuity_ref"] ==
                dict(state["original_rows"][1][0]),
                "LOCAL_EXISTING_INDEPENDENT_CLEANUP_CONTINUITY_JOIN")
            _existing_borrow_call(state, "assert_original_live_owner_binding_v1")
        except BaseException as error:
            first = error
        return _existing_after(state, first)

def verify_original_existing_store_continuity_v1(*, original_custody,
        original_trust_binding, original_authentication_inputs,
        original_pre_anchor_inputs, original_borrow, original_owner_resources,
        original_scope5, original_owner_acquisition_ref, original_owner_acquisition_raw,
        original_accepted_continuity_ref, original_accepted_continuity_raw,
        original_factory_module, original_factory_function):
    module, cls, original = _existing_borrow(original_borrow)
    _need(original["custody"] is original_custody and
        original["resources"] is original_owner_resources and
        original["scope5"] is original_scope5 and
        original["original_rows"][0][0] is original_owner_acquisition_ref and
        original["original_rows"][0][1] is original_owner_acquisition_raw and
        original["original_rows"][1][0] is original_accepted_continuity_ref and
        original["original_rows"][1][1] is original_accepted_continuity_raw,
        "LOCAL_EXISTING_ORIGINAL_FACTORY_ARGUMENTS")
    trust = _trust(original_trust_binding, original_custody)
    caller, factory_frame = sys._getframe(1), sys._getframe(1).f_back
    _need(original_factory_module is trust["bootstrap"] and
        original_factory_function is trust["factory"] and
        caller.f_code is vars(module)["adopt_original_store_continuity_v1"].__code__ and
        caller.f_globals is vars(module) and factory_frame is not None and
        factory_frame.f_code is trust["factory_code"] and
        factory_frame.f_globals is vars(original_factory_module),
        "LOCAL_EXISTING_GENUINE_CONTINUITY_ADOPTION_CALLER")
    members = factory_frame.f_locals.get("local_product_source_members")
    _need(type(members) is types.MappingProxyType and set(members) == _CORE_NAMES and
        (trust.get("core_members") is None or trust["core_members"] is members),
        "LOCAL_EXISTING_ACTUAL_FACTORY_CORE_SOURCE_MAP")
    source_rows = _sources(original_custody, members)
    trust["core_members"] = members
    # The new Python wrapper seam is inert before any equality/raw-ref join.
    # These are the already declared seven/scope-five/store-three fields.
    _need(type(original_pre_anchor_inputs) is types.MappingProxyType and
        all(type(key) is str for key in original_pre_anchor_inputs) and
        set(original_pre_anchor_inputs) == {"contract_id", "installation_id", "actor_id",
            "scope", "persistent_store", "subject_ref", "subject_raw"},
        "LOCAL_EXISTING_PRE_ANCHOR_CLOSED_SEVEN")
    snapshot = trust["snapshot"]
    _need(all(type(original_pre_anchor_inputs[name]) is str and
            bool(original_pre_anchor_inputs[name]) for name in
            ("contract_id", "installation_id", "actor_id")) and
        all(type(snapshot[name]) is str and bool(snapshot[name]) for name in
            ("installation_id", "actor_id")),
        "LOCAL_EXISTING_PRE_ANCHOR_LITERAL_IDENTITIES")
    for scope_data in (original_scope5, snapshot["scope"]):
        _need(type(scope_data) is types.MappingProxyType and
            all(type(key) is str for key in scope_data) and
            set(scope_data) == _SCOPE_FIELDS and
            all(type(value) is str and bool(value) for value in scope_data.values()) and
            scope_data["mode_id"] == "material_mode" and scope_data["path_id"] == "Path_A",
            "LOCAL_EXISTING_PRE_ANCHOR_INERT_SCOPE_FIVE")
    for persistent in (original_pre_anchor_inputs["persistent_store"],
            snapshot["persistent_store"]):
        _need(type(persistent) is types.MappingProxyType and
            all(type(key) is str for key in persistent) and
            set(persistent) == {"store_id", "namespace_id", "identity_binding_ref"} and
            all(type(persistent[name]) is str and bool(persistent[name])
                for name in ("store_id", "namespace_id")),
            "LOCAL_EXISTING_PRE_ANCHOR_INERT_PERSISTENT_STORE")
        ref = persistent["identity_binding_ref"]
        _need(type(ref) is types.MappingProxyType and
            all(type(key) is str for key in ref) and
            set(ref) == {"member_id", "bytes", "sha256"} and
            type(ref["member_id"]) is str and bool(ref["member_id"]) and
            type(ref["bytes"]) is int and ref["bytes"] > 0 and
            type(ref["sha256"]) is str and len(ref["sha256"]) == 64 and
            all(char in "0123456789abcdef" for char in ref["sha256"]),
            "LOCAL_EXISTING_PRE_ANCHOR_INERT_IDENTITY_REF")
        _raw_member(original_custody, ref)
    subject_ref = original_pre_anchor_inputs["subject_ref"]
    _need(type(subject_ref) is types.MappingProxyType and
        all(type(key) is str for key in subject_ref) and
        set(subject_ref) == {"member_id", "bytes", "sha256"} and
        type(subject_ref["member_id"]) is str and bool(subject_ref["member_id"]) and
        type(subject_ref["bytes"]) is int and subject_ref["bytes"] > 0 and
        type(subject_ref["sha256"]) is str and len(subject_ref["sha256"]) == 64 and
        all(char in "0123456789abcdef" for char in subject_ref["sha256"]) and
        type(original_pre_anchor_inputs["subject_raw"]) is bytes and
        bool(original_pre_anchor_inputs["subject_raw"]),
        "LOCAL_EXISTING_PRE_ANCHOR_INERT_ORIGINAL_SUBJECT_REF_RAW")
    _need(original_pre_anchor_inputs["contract_id"] ==
            "mas-local-original-pre-anchor-subject/0.1-source-proposed" and
        original_pre_anchor_inputs["scope"] is original_scope5 and
        original_pre_anchor_inputs["installation_id"] == snapshot["installation_id"] and
        original_pre_anchor_inputs["actor_id"] == snapshot["actor_id"] and
        dict(original_pre_anchor_inputs["persistent_store"]) ==
            dict(snapshot["persistent_store"]) and
        dict(original_scope5) == dict(snapshot["scope"]),
        "LOCAL_EXISTING_PRE_ANCHOR_ORIGINAL_JOIN")
    _original(original_custody, original_pre_anchor_inputs["subject_ref"],
        original_pre_anchor_inputs["subject_raw"])
    subject = _object(original_pre_anchor_inputs["subject_raw"])
    _need(set(subject) == {"schema_version", "installation_id", "actor_id", "scope",
            "persistent_store", "store_intent", "construction_source_refs",
            "accepted_use_scope_ref", "accepted_continuity_ref"} and
        subject["schema_version"] == "mas-local-original-pre-anchor-store-subject/0.1-source-proposed" and
        subject["installation_id"] == trust["snapshot"]["installation_id"] and
        subject["actor_id"] == trust["snapshot"]["actor_id"] and
        subject["scope"] == dict(original_scope5) and
        subject["persistent_store"] == dict(trust["snapshot"]["persistent_store"]) and
        subject["accepted_continuity_ref"] == dict(original_accepted_continuity_ref),
        "LOCAL_EXISTING_ORIGINAL_SUBJECT_IDENTITY_CONTINUITY_JOIN")
    intent = subject["store_intent"]
    _need(type(intent) is dict and set(intent) == {"kind", "original_store_identity_ref",
            "permitted_operation"} and intent["kind"] == "ADOPT_EXISTING_ORIGINAL_STORE" and
        intent["original_store_identity_ref"] ==
            dict(trust["snapshot"]["persistent_store"]["identity_binding_ref"]) and
        intent["permitted_operation"] == "LOCAL_INSTALLATION_BOOTSTRAP",
        "LOCAL_EXISTING_SUBJECT_ADOPTION_NOT_NEW_STORE_OR_RECOVERY")
    refs = subject["construction_source_refs"]
    _need(type(refs) is dict and set(refs) ==
        {"entry", "application", "production_custody", "reviewed_material_store"},
        "LOCAL_EXISTING_SUBJECT_FOUR_SOURCE_REFS")
    for alias, member in (("entry", trust["member"]),
            ("application", original["members"]["application"]),
            ("reviewed_material_store", original["members"]["namespace"]),
            ("production_custody", trust["snapshot"]["policy_member_id"])):
        _matches_raw(original_custody, refs[alias], original_custody.member_raw(member))
    _raw_member(original_custody, subject["accepted_use_scope_ref"])
    state = {"kind": "EXISTING_OWNER", "borrow": original_borrow,
        "resources": original_owner_resources, "original_rows": original["original_rows"],
        "custody": original_custody, "trust": original_trust_binding,
        "members": members, "auth_inputs": original_authentication_inputs,
        "scope_data": original_scope5, "source_rows": source_rows,
        "factory_module": original_factory_module, "factory_member": trust["member"],
        "factory": original_factory_function, "factory_code": original_factory_function.__code__,
        "scope": None, "partial_owner": original_owner_resources[0],
        "namespace": original_owner_resources[1], "db": original_owner_resources[2],
        "mutex": original_owner_resources[3]}
    first, value = None, None
    try:
        _existing_actor(state)
        value = OriginalExistingStoreContinuityVerification()
    except BaseException as error:
        first = error
    _existing_after(state, first)
    _EXISTING[id(value)] = (value, state)
    return value

def _call(scope, lease, custody, qualification_raws, caller_module, caller_function,
          caller_frame, requesting_frame, purpose):
    # Unknown caller objects must not run __hash__/__eq__ before Source checks.
    matches = tuple((retained_scope, retained_pre) for retained_scope, retained_pre
                    in _SCOPE_BINDINGS.items() if retained_scope is scope)
    _missing(len(matches) == 1, "LOCAL_ACCEPTANCE_PRESTORE_SCOPE_BINDING_NOT_DELIVERED")
    original_pre = matches[0][1]
    pre = _pre(original_pre, require_factory=False)
    _need(type(scope) is vars(pre["factory_module"]).get("LocalInstallationScope"),
          "LOCAL_ACCEPTANCE_ORIGINAL_SCOPE_CLASS_REQUIRED")
    _need(pre["scope"] is scope and pre["custody"] is custody and
          vars(scope).get("original_trust_binding") is pre["trust"] and
          (vars(scope).get("original_continuity_borrow") is pre["borrow"]
              if pre.get("kind") == "EXISTING_OWNER" else
              vars(scope).get("pre_store_verification") is original_pre) and
          scope.owner is pre["partial_owner"] and scope.namespace is pre["namespace"] and
          vars(scope.owner).get("_db") is pre["db"] and vars(scope.owner).get("_mutex") is pre["mutex"],
          "LOCAL_ACCEPTANCE_SAME_ORIGINAL_OWNER_RESOURCES")
    lower_name, upper_name = _LOWER[purpose]
    entry_module = sys.modules.get(_BOOT_MODULE)
    entry_lower = _function(custody, pre["members"]["local_entry"], entry_module, lower_name)
    actual_delegate = sys._getframe(1).f_back
    delegate = vars(entry_module).get("_delegate_owning_verifier_return"
        if purpose == "scientific_read" else "_delegate_owning_verifier")
    _need(type(delegate) is types.FunctionType and delegate.__globals__ is vars(entry_module) and
          actual_delegate.f_code is delegate.__code__ and actual_delegate.f_globals is vars(entry_module),
          "LOCAL_ACCEPTANCE_ACTUAL_PRIVATE_DELEGATE_FRAME")
    actual_lower = actual_delegate.f_back
    _need(actual_lower.f_code is entry_lower.__code__ and actual_lower.f_globals is vars(entry_module),
          "LOCAL_ACCEPTANCE_ACTUAL_LOWER_FRAME")
    upper = _function(custody, pre["members"]["local_application_authentication_r2"], caller_module, upper_name)
    # _invoke is private, so validate its entire held module rather than inventing
    # a public export. The original function/globals/code/frame still must match.
    invoke = vars(caller_module).get("_invoke_return"
        if purpose == "scientific_read" else "_invoke")
    _need(type(invoke) is types.FunctionType and invoke.__globals__ is vars(caller_module) and
          caller_module.__name__ == "mas_installed_product.local_application_authentication_r2" and
          caller_function is upper and caller_frame.f_code is upper.__code__ and
          caller_frame.f_globals is vars(caller_module) and
          actual_lower.f_back.f_code is invoke.__code__ and actual_lower.f_back.f_back is caller_frame and
          caller_frame.f_back is requesting_frame, "LOCAL_ACCEPTANCE_ACTUAL_CALL_CHAIN")
    state = _trust(pre["trust"], custody)
    if lease is not None:
        _need(scope.lease is lease and lease.installation_scope is scope and
              lease.owner is pre["partial_owner"] and lease._original_store_namespace is pre["namespace"] and
              lease.db is pre["db"] and lease.mutex is pre["mutex"] and
              all(lease.profile["binding"][key] == state["snapshot"]["persistent_store"][key]
                  for key in ("store_id", "namespace_id")) and
              lease.profile["binding"]["installation_id"] == state["snapshot"]["installation_id"] and
              lease.profile["binding"]["actor_id"] == state["snapshot"]["actor_id"] and
              all(lease.profile["binding"][key] == pre["scope_data"][key] for key in _SCOPE_FIELDS),
              "LOCAL_ACCEPTANCE_ORIGINAL_LEASE_SUBJECT")
    _need(type(qualification_raws) is types.MappingProxyType, "LOCAL_ACCEPTANCE_ORIGINAL_RAW_MAP")
    for role, pair in qualification_raws.items():
        _need(role in pre["auth_inputs"] and type(pair) is tuple and len(pair) == 2 and
              pair[0] is pre["auth_inputs"][role] and pair[1] is _raw_member(custody, pair[0]),
              "LOCAL_ACCEPTANCE_ORIGINAL_AUTH_RAW_REFERENCE")
    return pre, state

def _finish(pre, state, scope, lease, head):
    _need(scope is pre["scope"] and scope.owner is pre["partial_owner"] and
          scope.namespace is pre["namespace"] and scope.custody is pre["custody"] and
          vars(scope.owner).get("_db") is pre["db"] and
          vars(scope.owner).get("_mutex") is pre["mutex"] and
          (lease is None or (scope.lease is lease and lease.owner is pre["partial_owner"] and
             lease.db is pre["db"] and lease.mutex is pre["mutex"] and lease.head is head)),
          "LOCAL_ACCEPTANCE_AFTER_SAME_SCOPE_LEASE_RESOURCE_HEAD")
    _need(_trust(pre["trust"], pre["custody"]) is state and
          _same_source_rows(pre["source_rows"], _sources(pre["custody"], pre["members"])),
          "LOCAL_ACCEPTANCE_AFTER_SOURCE_TRUST_REPLAY")
    pre["custody"].replay()

def _guarded(pre, state, action, scope, lease):
    head = None if lease is None else lease.head
    # Only private fixed effects are passed internally; no public callback API.
    first, secondary = None, []
    try:
        action()
    except BaseException as error:
        first = error
    finally:
        try:
            _finish(pre, state, scope, lease, head)
        except BaseException as cleanup:
            if first is None:
                first = cleanup
            elif cleanup is not first:
                secondary.append(cleanup)
    if first is not None:
        _cause(first, secondary)
        raise first
    return None

def verify_local_installation_actor_acceptance_v1(*, original_scope, original_lease,
        original_custody, qualification_raws, caller_module, caller_function,
        caller_frame, requesting_frame, operation):
    pre, state = _call(original_scope, original_lease, original_custody, qualification_raws,
        caller_module, caller_function, caller_frame, requesting_frame, "installation")
    def effect():
        _installation_actor(state, qualification_raws, stage="owned_store", operation=operation)
    return _guarded(pre, state, effect, original_scope, original_lease)

def verify_local_cleanup_acceptance_v1(*, original_scope, original_lease,
        original_custody, qualification_raws, caller_module, caller_function,
        caller_frame, requesting_frame, original_first_cause):
    pre, state = _call(original_scope, original_lease, original_custody, qualification_raws,
        caller_module, caller_function, caller_frame, requesting_frame, "cleanup")
    def effect():
        _need(original_first_cause is None or isinstance(original_first_cause, BaseException),
              "LOCAL_CLEANUP_ORIGINAL_FIRST_CAUSE")
        # Installation association stays exact. Do not re-authenticate expired
        # business actor permission just to return already-owned resources.
        env = _grammar(state, qualification_raws["installation"][1], "envelope")
        cleanup, _, _ = _accept(state, "cleanup", qualification_raws["cleanup"])
        _need(cleanup["payload"]["installation_acceptance_ref"] == env["statement_ref"],
              "LOCAL_CLEANUP_ORIGINAL_INSTALLATION_JOIN")
    return _guarded(pre, state, effect, original_scope, original_lease)
def _association(state, pre, scope, lease, value):
    module = sys.modules.get("mas_installed_product.local_original_phase_inputs")
    _exports(pre["custody"], pre["members"]["local_original_phase_inputs"], module)
    _need(value is vars(module)["_ASSOCIATIONS"].get(scope) and value.scope is scope and
          value.lease is lease and value.owner is pre["partial_owner"] and
          value.namespace is pre["namespace"] and value.db is pre["db"] and value.mutex is pre["mutex"] and
          value.custody is pre["custody"] and value.phase == lease.phase,
          "LOCAL_SCIENTIFIC_SAME_ORIGINAL_INPUT_ASSOCIATION")
    _need(value.association_raw is pre["custody"].member_raw(value.association_member_id),
          "LOCAL_SCIENTIFIC_ORIGINAL_ASSOCIATION_RAW")
    return _object(value.association_raw)

def verify_local_scientific_acceptance_v1(*, original_scope, original_lease,
        original_custody, qualification_raws, caller_module, caller_function,
        caller_frame, requesting_frame, original_input_association):
    pre, state = _call(original_scope, original_lease, original_custody, qualification_raws,
        caller_module, caller_function, caller_frame, requesting_frame, "scientific")
    def effect():
        _installation_actor(state, qualification_raws, stage="owned_store")
        value = original_input_association
        association = _association(state, pre, original_scope, original_lease, value)
        _missing(value.science is not None and value.selection is not None,
                 "LOCAL_SCIENTIFIC_ORIGINAL_INPUT_SELECTION_NOT_DELIVERED")
        _need(original_lease.phase in ("PREPARE", "EXPLICIT_START"),
              "LOCAL_SCIENTIFIC_OWNING_PHASE")
        record, _, _ = _accept(state, "scientific", qualification_raws["scientific"])
        payload = record["payload"]
        _persistent(state, payload)
        _need(payload["scope"] == dict(pre["scope_data"]), "LOCAL_SCIENTIFIC_EXACT_SCOPE_FIVE")
        for field, raw in (("request_ref", value.business[0]), ("packet_ref", value.business[2]),
                           ("input_association_ref", value.association_raw),
                           ("profile_ref", value.selection[0]), ("schema_ref", value.selection[1])):
            _matches_raw(original_custody, payload[field], raw)
        release_raw = _raw_member(original_custody, payload["release_manifest_ref"])
        _need(any(raw is release_raw for _, raw in value.business[1]),
              "LOCAL_SCIENTIFIC_RELEASE_IN_ORIGINAL_VARIABLE_ITEMS")
        # Complete scientific input and evidence tuples stay original; no
        # quantity/unit/factor is synthesized from accepted labels or pins.
        _matches_raw(original_custody, association["scientific_input_ref"], value.science[0])
        _need(type(value.science[1]) is tuple and
              len(value.science[1]) == len(association["scientific_evidence_items"]),
              "LOCAL_SCIENTIFIC_ORIGINAL_EVIDENCE_SET")
        for (key, raw), ref in zip(value.science[1], association["scientific_evidence_items"]):
            _need(type(ref) is dict and set(ref) == {"key", "raw_ref"} and ref["key"] == key,
                  "LOCAL_SCIENTIFIC_EVIDENCE_ORDER_IDENTITY")
            _matches_raw(original_custody, ref["raw_ref"], raw)
        baseline = association["predecessor_snapshot_id"] is None and association["predecessor_result_id"] is None
        _need(payload["assessment_kind"] == ("BASELINE" if baseline else "FOLLOW_UP"),
              "LOCAL_SCIENTIFIC_ASSESSMENT_KIND_PREDECESSOR")
        if baseline:
            _need(payload["accepted_predecessor_ref"] is None, "LOCAL_SCIENTIFIC_BASELINE_PREDECESSOR_NULL")
        # FOLLOW_UP acceptance is authenticated by the independent protocol's
        # exact original predecessor/continuity reference; no current head is
        # substituted for that accepted scientific predecessor.
    return _guarded(pre, state, effect, original_scope, original_lease)

def _transport_ref_view(reference, raw):
    _need(type(reference) in (dict, types.MappingProxyType) and
          all(type(key) is str for key in reference) and
          set(reference) == {"member_id", "bytes", "sha256"},
          "LOCAL_SCIENTIFIC_TRANSPORT_CLOSED_REF")
    _need(type(reference["member_id"]) is str and bool(reference["member_id"]) and
          type(reference["bytes"]) is int and reference["bytes"] > 0 and
          type(reference["sha256"]) is str and len(reference["sha256"]) == 64 and
          all(c in "0123456789abcdef" for c in reference["sha256"]) and
          type(raw) is bytes and len(raw) == reference["bytes"] and
          _sha(raw) == reference["sha256"],
          "LOCAL_SCIENTIFIC_TRANSPORT_ORIGINAL_RAW_PIN")
    return types.MappingProxyType(dict(reference)), raw

def inspect_original_scientific_method_producer_transport_source_data(*,
        statement_ref, statement_raw, method_ref, method_raw, producer_ref, producer_raw):
    """Pure representation, not signed17 grammar or Root authentication."""
    pairs = tuple(_transport_ref_view(ref, raw) for ref, raw in
        ((statement_ref, statement_raw), (method_ref, method_raw), (producer_ref, producer_raw)))
    _need(len({ref["member_id"] for ref, _ in pairs}) == 3,
          "LOCAL_SCIENTIFIC_TRANSPORT_DISTINCT_MEMBERS")
    record = _object(statement_raw)
    _need(type(record.get("role")) is str and record["role"] == "scientific" and
          type(record.get("payload")) is dict,
          "LOCAL_SCIENTIFIC_TRANSPORT_STATEMENT_PAYLOAD")
    payload = record["payload"]
    # This join does not substitute for the preceding authenticated Root grammar.
    for name, expected in (("method_acceptance_ref", pairs[1][0]),
                           ("producer_acceptance_ref", pairs[2][0])):
        value = payload.get(name)
        _need(type(value) is dict and all(type(key) is str for key in value) and
              set(value) == {"member_id", "bytes", "sha256"} and
              type(value["member_id"]) is str and type(value["bytes"]) is int and
              type(value["sha256"]) is str and value == dict(expected),
              "LOCAL_SCIENTIFIC_TRANSPORT_SIGNED_REFERENCE_JOIN")
    return types.MappingProxyType({"candidate_original_pairs": pairs,
        "authentication_performed": False, "Root_decision_issued": False,
        "method_or_ENV_producer_qualified_by_this_return": False,
        "numeric_effect": False})

_ROOT_INNER_SCHEMA_PIN = (15106, "19d1b96911bcb3c02699b425fb169a701e9f0652a6ba6eabd0f726fdac750add")
_ROOT_INNER_VALIDATOR_PIN = (9801, "f1d261948354162ff5f683fd3526cebb80256ab7c300288cc242ba0b56c4a764")
_ROOT_INNER_VALIDATOR_MODULE = "mas_installed_product.first_wall_method_producer_inner_validator"
_ROOT_INNER_VALIDATOR_MEMBER = "Source47"
_ROOT_INNER_SCHEMA_MEMBER = "root_first_wall_fixed_method_producer_acceptance_inner_schema_r3"
_ROOT_EXPECTED_KEYS = frozenset(("scope", "use", "prior_code_runtime_source_witness_ref",
    "material_bindings", "limits", "root_method_decision_ref", "root_producer_decision_ref",
    "kernel_source", "producer_source", "producer_dependency_source_refs"))

_ROOT_EXPECTED10_SUPPLIER_PATH = "docs/framework/control_state/root_offline_custodian_intake.py"
_ROOT_EXPECTED10_SUPPLIER_PIN = (
    99075, "ef04d6a53230a8a20cdb95096429b791ff0491308f9b1d4f0ee51fc7f9671c8c")
_ROOT_EXPECTED10_EXPORT = "extract_original_first_wall_independent_expected_context_v1"

def _protected_root_expected_context(pre, state, association, accepted_pairs):
    """Direct protected Root return, not a reconstructed or caller context.

    Source correspondence below reuses the genuine accepted-input producer's
    original Root loader. Only the Root getter authenticates its unique full
    context, independent decisions/witness and actual signed17 ancestry.
    """
    effect = sys._getframe(1)
    getter = read_local_scientific_method_producer_acceptance_v1
    _need(type(pre) is dict and type(state) is dict and
          any(original is pre for original in _SCOPE_BINDINGS.values()) and
          any(original is state for original in _TRUSTS.values()) and
          pre["custody"] is state["custody"] and type(effect) is types.FrameType and
          effect.f_globals is globals() and type(getter) is types.FunctionType and
          any(type(code) is types.CodeType and code.co_name == "effect" and
              effect.f_code is code for code in getter.__code__.co_consts) and
          effect.f_locals.get("pre") is pre and effect.f_locals.get("state") is state and
          effect.f_locals.get("value") is association and
          effect.f_locals.get("accepted_pairs") is accepted_pairs,
          "LOCAL_EXPECTED10_FIXED_AFTER_SIGNED17_EFFECT")
    custody = state["custody"]
    _exports(custody, state["core_members"][_OWN_NAME], sys.modules.get(__name__))

    # Locate only original objects already retained by the fixed receiver and
    # producer. No module name, registry status or object class grants science.
    originals = {}
    for alias, relative in (
            ("receiver", "local_original_independent_custodian_intake"),
            ("producer", "local_original_independent_custodian_input_producer")):
        name = "mas_installed_product." + relative
        module = sys.modules.get(name)
        _missing(type(module) is types.ModuleType,
                 "LOCAL_EXPECTED10_ORIGINAL_ACCEPTED_INPUT_SOURCE_NOT_SELECTED")
        _need(type(vars(module).get("__name__")) is str and
              vars(module).get("__name__") == name,
              "LOCAL_EXPECTED10_ORIGINAL_ACCEPTED_INPUT_MODULE")
        rows = tuple(row for row in custody.parsed.data["members"]
            if row["classification"] == "installed_source" and
            row["relative_path"] == "mas_installed_product/" + relative + ".py")
        _need(len(rows) == 1, "LOCAL_EXPECTED10_UNIQUE_ORIGINAL_ACCEPTED_INPUT_SOURCE")
        member_id = rows[0]["member_id"]
        exports = _exports(custody, member_id, module)
        originals[alias] = (module, member_id, exports)
    receiver, receiver_member, receiver_exports = originals["receiver"]
    producer, producer_member, producer_exports = originals["producer"]
    receiver_class = receiver_exports.get("OriginalAcceptedCredentialCustodianInput")
    producer_class = vars(producer).get("_OriginalAcceptedProducerInput")
    receivers = vars(receiver).get("_INPUTS")
    producers = vars(producer).get("_ACCEPTED")
    _need(type(receiver_class) is type and type(producer_class) is type and
          type(receivers) is dict and type(producers) is dict and
          all(type(key) is int for key in producers),
          "LOCAL_EXPECTED10_FIXED_ORIGINAL_ACCEPTED_INPUT_REGISTRIES")
    candidates = []
    for identity, item in receivers.items():
        if type(identity) is not int or type(item) is not tuple or len(item) != 2:
            continue
        owner, receiver_row = item
        if (type(owner) is not receiver_class or identity != id(owner) or
                type(receiver_row) is not dict or
                not all(type(key) is str for key in receiver_row) or
                receiver_row.get("owner") is not owner or
                receiver_row.get("custody") is not custody or
                receiver_row.get("producer_module") is not producer):
            continue
        accepted = receiver_row.get("original")
        if type(accepted) is not producer_class:
            continue
        retained = producers.get(id(accepted))
        if (type(retained) is not tuple or len(retained) != 2 or
                retained[0] is not accepted or type(retained[1]) is not dict or
                not all(type(key) is str for key in retained[1])):
            continue
        row = retained[1]
        if (row.get("owner") is not accepted or row.get("custody") is not custody or
                row.get("producer_module") is not producer):
            continue
        supplier, loader, role = row.get("root_supplier"), row.get("root_loader"), row.get("root_role")
        _need(type(supplier) is types.ModuleType and type(role) is str and bool(role),
              "LOCAL_EXPECTED10_RETAINED_ORIGINAL_ROOT_BINDING")
        # Multiple original receiver objects may share the same actual supplier
        # binding. Root alone selects a unique non-pre-anchor context by custody.
        if not any(old[0] is supplier and old[1] is loader and old[2] == role
                   for old in candidates):
            candidates.append((supplier, loader, role))
    _missing(len(candidates) != 0,
             "LOCAL_EXPECTED10_GENUINE_ORIGINAL_ROOT_SUPPLIER_NOT_DELIVERED")
    _need(len(candidates) == 1, "LOCAL_EXPECTED10_AMBIGUOUS_ORIGINAL_ROOT_SUPPLIER")
    supplier, loader, role = candidates[0]

    def source():
        _exports(custody, receiver_member, receiver)
        root_code = _function(custody, producer_member, producer, "_root_code")
        _need(type(vars(supplier).get("__name__")) is str and
              type(vars(supplier).get("__file__")) is str,
              "LOCAL_EXPECTED10_ROOT_MODULE_LITERAL_NAME_AND_FILE")
        # The original helper has no external caller-frame exemption or bypass:
        # it verifies the actual loader/role/module/held raw/Code specification.
        root_code(loader, supplier, role)
        name = vars(supplier)["__name__"]
        selected = loader._sources[name]
        raw = loader._raw[selected["member"]]
        code = loader._code[name]
        _need(type(raw) is bytes and (len(raw), _sha(raw)) ==
              _ROOT_EXPECTED10_SUPPLIER_PIN and
              selected["repository_path"] == _ROOT_EXPECTED10_SUPPLIER_PATH,
              "LOCAL_EXPECTED10_EXACT_ROOT_SUPPLIER_SOURCE")
        # The same held compiled Source owns every top-level helper which the
        # new getter can reach before its original boundary replay.
        class_names = ("OriginalRootOfflineIntakeRefusal",
            "OriginalRootOfflineIntakeUnavailable", "OriginalRootOfflineCustodianContext")
        declared = {child.co_name: child for child in code.co_consts
                    if type(child) is types.CodeType}
        for key, original_code in declared.items():
            if key in class_names:
                cls = vars(supplier).get(key)
                _need(type(cls) is type and
                      type(vars(cls).get("__module__")) is str and
                      vars(cls).get("__module__") == name,
                      "LOCAL_EXPECTED10_ROOT_SOURCE_CLASS")
                for method_code in original_code.co_consts:
                    if type(method_code) is types.CodeType:
                        method = vars(cls).get(method_code.co_name)
                        _need(type(method) is types.FunctionType and
                              method.__code__ is method_code and
                              method.__globals__ is vars(supplier) and
                              method.__defaults__ is None and method.__kwdefaults__ is None and
                              method.__closure__ is None,
                              "LOCAL_EXPECTED10_ROOT_SOURCE_CLASS_METHOD")
                continue
            function = vars(supplier).get(key)
            _need(type(function) is types.FunctionType and
                  function.__code__ is original_code and
                  function.__globals__ is vars(supplier) and function.__closure__ is None,
                  "LOCAL_EXPECTED10_ROOT_WHOLE_SOURCE_FUNCTION_CODE")
            defaults = function.__defaults__
            _need((type(defaults) is tuple and len(defaults) == 2 and
                   all(value is None for value in defaults)) if key == "_record"
                  else defaults is None, "LOCAL_EXPECTED10_ROOT_SOURCE_FUNCTION_DEFAULTS")
            keywords = function.__kwdefaults__
            expected_key = ("original_pre_anchor_inputs"
                if key == "open_root_original_offline_custodian_context_v1"
                else "loader_role" if key == "verify_original_offline_custodian_module_v1"
                else None)
            _need((type(keywords) is dict and
                   all(type(item) is str for item in keywords) and
                   set(keywords) == {expected_key} and keywords[expected_key] is None)
                  if expected_key is not None else keywords is None,
                  "LOCAL_EXPECTED10_ROOT_SOURCE_FUNCTION_KEYWORD_DEFAULTS")
        extractor = vars(supplier).get(_ROOT_EXPECTED10_EXPORT)
        failure = vars(supplier).get("original_root_offline_custodian_failure_custody_v1")
        _need(type(extractor) is types.FunctionType and type(failure) is types.FunctionType and
              extractor.__code__ is declared.get(_ROOT_EXPECTED10_EXPORT) and
              failure.__code__ is declared.get("original_root_offline_custodian_failure_custody_v1"),
              "LOCAL_EXPECTED10_FIXED_ROOT_GETTER_AND_FAILURE_EXPORT")
        return extractor, failure, raw, code

    function, failure, root_raw, root_code = source()
    first, secondary, result = None, [], None
    try:
        # Keep this call directly in the original protected helper frame. The
        # Root Source verifies its actual caller and every signed17 ancestor.
        result = function(original_mas_custody=state["custody"],
            original_scope=pre["scope"], original_lease=association.lease,
            original_input_association=association,
            original_scientific_statement_ref=accepted_pairs[0][0],
            original_scientific_statement_raw=accepted_pairs[0][1])
        _inert_expected_context_data(result)
        _need(type(result) is dict and all(type(key) is str for key in result) and
              set(result) == _ROOT_EXPECTED_KEYS and
              all(result[key] is not None for key in _ROOT_EXPECTED_KEYS),
              "LOCAL_EXPECTED10_CLOSED_ORIGINAL_ROOT_RETURN")
    except BaseException as original:
        first = original
        try:
            # Authenticate the original fixed getter before consuming its
            # original first/secondary sidecar; a lookup error stays secondary.
            current = source()
            _need(current[1] is failure, "LOCAL_EXPECTED10_FIXED_ROOT_FAILURE_GETTER")
            observed = failure(original)
            _need(observed is None or type(observed) is dict and
                  observed.get("first") is original and
                  type(observed.get("secondary")) is tuple and
                  all(any(base is BaseException for base in
                      type.__getattribute__(type(error), "__mro__"))
                      for error in observed["secondary"]),
                  "LOCAL_EXPECTED10_ROOT_ORIGINAL_FAILURE_SIDECAR")
            if observed is not None:
                for error in observed["secondary"]:
                    if error is not first and not any(error is old for old in secondary):
                        secondary.append(error)
        except BaseException as lookup:
            if lookup is not first and not any(lookup is old for old in secondary):
                secondary.append(lookup)
    finally:
        try:
            current = source()
            _need(current[0] is function and current[1] is failure and
                  current[2] is root_raw and current[3] is root_code,
                  "LOCAL_EXPECTED10_ORIGINAL_ROOT_RETURN_SOURCE_REPLAY")
            custody.replay()
        except BaseException as replay:
            if first is None:
                first = replay
            elif replay is not first and not any(replay is old for old in secondary):
                secondary.append(replay)
    if first is not None:
        _cause(first, secondary)
        raise first
    return result

def _inner_reference_rows(value, rows):
    if type(value) is dict:
        if set(value) == {"member_id", "bytes", "sha256"}:
            previous = rows.get(value["member_id"])
            _need(previous is None or previous == value,
                  "LOCAL_SCIENTIFIC_CONFLICTING_INNER_MEMBER_REF")
            rows[value["member_id"]] = value
        else:
            for child in value.values():
                _inner_reference_rows(child, rows)
    elif type(value) is list:
        for child in value:
            _inner_reference_rows(child, rows)

def _inert_expected_context_data(value):
    # Reject unknown Python equality/getter/iteration before Root DATA compare.
    if value is None or type(value) in (str, int, bool):
        return None
    if type(value) is dict:
        _need(all(type(key) is str for key in value),
              "LOCAL_INDEPENDENT_CONTEXT_EXACT_STRING_KEYS")
        for child in value.values():
            _inert_expected_context_data(child)
        return None
    if type(value) is list:
        for child in value:
            _inert_expected_context_data(child)
        return None
    _need(False, "LOCAL_INDEPENDENT_CONTEXT_INERT_JSON_DATA_REQUIRED")

def _validate_original_inner_data(state, accepted_pairs, expected_context):
    """Fixed Root pure DATA delegate; this function issues no permission."""
    frame = sys._getframe(1)
    _need(any(original_state is state for original_state in _TRUSTS.values()),
          "LOCAL_ROOT_INNER_ORIGINAL_TRUST_STATE_REQUIRED")
    _exports(state["custody"], state["core_members"][_OWN_NAME],
             sys.modules.get(__name__))
    outer = read_local_scientific_method_producer_acceptance_v1
    _need(type(outer) is types.FunctionType and
          type(frame) is types.FrameType and frame.f_globals is globals() and
          any(type(code) is types.CodeType and code.co_name == "effect" and
              frame.f_code is code for code in outer.__code__.co_consts),
          "LOCAL_ROOT_INNER_FIXED_PROTECTED_EFFECT_CALLER")
    _inert_expected_context_data(expected_context)
    _need(type(expected_context) is dict and
          all(type(key) is str for key in expected_context) and
          set(expected_context) == _ROOT_EXPECTED_KEYS and
          all(expected_context[key] is not None for key in _ROOT_EXPECTED_KEYS),
          "LOCAL_CLOSED_INDEPENDENT_ROOT_EXPECTED_CONTEXT")
    custody = state["custody"]
    schema_raw = custody.member_raw(_ROOT_INNER_SCHEMA_MEMBER)
    validator_raw = custody.member_raw(_ROOT_INNER_VALIDATOR_MEMBER)
    _need(type(schema_raw) is bytes and (len(schema_raw), _sha(schema_raw)) ==
          _ROOT_INNER_SCHEMA_PIN and type(validator_raw) is bytes and
          (len(validator_raw), _sha(validator_raw)) == _ROOT_INNER_VALIDATOR_PIN,
          "LOCAL_FIXED_ROOT_INNER_SCHEMA_SOURCE_PIN")
    module = sys.modules.get(_ROOT_INNER_VALIDATOR_MODULE)
    _missing(type(module) is types.ModuleType,
             "LOCAL_FIXED_ROOT_INNER_VALIDATOR_SOURCE_NOT_SELECTED")
    function = _function(custody, _ROOT_INNER_VALIDATOR_MEMBER, module,
                         "validate_first_wall_method_producer_inner_source_v2")
    original_code = function.__code__
    method_ref, method_raw = accepted_pairs[1]
    producer_ref, producer_raw = accepted_pairs[2]
    rows = {}
    _inner_reference_rows(_object(method_raw), rows)
    _inner_reference_rows(_object(producer_raw), rows)
    for ref in (dict(method_ref), dict(producer_ref)):
        _inner_reference_rows(ref, rows)
    held = {member_id: _raw_member(custody, ref) for member_id, ref in rows.items()}
    first, secondary, result = None, [], None
    try:
        result = function(method_raw=method_raw, producer_raw=producer_raw,
            selected_inner_schema_raw=schema_raw, method_ref=dict(method_ref),
            producer_ref=dict(producer_ref), expected_context=expected_context,
            held_raws=held)
        _need(type(result) is types.MappingProxyType and
              result.get("authentication_performed") is False and
              result.get("Root_decision_issued") is False and
              result.get("method_or_ENV_producer_qualified_by_this_return") is False and
              result.get("numeric_effect") is False and
              result.get("method_raw") is method_raw and result.get("producer_raw") is producer_raw and
              result.get("schema_raw") is schema_raw,
              "LOCAL_ROOT_PURE_INNER_OBSERVATION_ONLY")
    except BaseException as original:
        first = original
    finally:
        try:
            _need(_function(custody, _ROOT_INNER_VALIDATOR_MEMBER, module,
                  "validate_first_wall_method_producer_inner_source_v2") is function and
                  function.__code__ is original_code and
                  custody.member_raw(_ROOT_INNER_SCHEMA_MEMBER) is schema_raw and
                  custody.member_raw(_ROOT_INNER_VALIDATOR_MEMBER) is validator_raw and
                  all(_raw_member(custody, rows[key]) is raw for key, raw in held.items()),
                  "LOCAL_ROOT_INNER_SOURCE_RAW_RETURN_REPLAY")
            custody.replay()
        except BaseException as replay:
            if first is None:
                first = replay
            elif replay is not first:
                secondary.append(replay)
    if first is not None:
        _cause(first, secondary)
        raise first
    return None

def _guarded_return(pre, state, action, scope, lease):
    outer = read_local_scientific_method_producer_acceptance_v1
    caller = sys._getframe(1)
    _need(type(outer) is types.FunctionType and outer.__globals__ is globals() and
          caller.f_code is outer.__code__ and caller.f_globals is globals() and
          type(action) is types.FunctionType and action.__globals__ is globals() and
          any(type(code) is types.CodeType and code.co_name == "effect" and
              action.__code__ is code for code in outer.__code__.co_consts),
          "LOCAL_SCIENTIFIC_FIXED_PRIVATE_RETURN_EFFECT")
    _exports(pre["custody"], pre["members"][_OWN_NAME], sys.modules.get(__name__))
    head = None if lease is None else lease.head
    # Only private fixed effects are passed internally; no public callback API.
    first, secondary, returned = None, [], None
    try:
        returned = action()
    except BaseException as error:
        first = error
    finally:
        try:
            _finish(pre, state, scope, lease, head)
        except BaseException as cleanup:
            if first is None:
                first = cleanup
            elif cleanup is not first:
                secondary.append(cleanup)
    if first is not None:
        _cause(first, secondary)
        raise first
    return returned

def read_local_scientific_method_producer_acceptance_v1(*, original_scope, original_lease,
        original_custody, qualification_raws, caller_module, caller_function,
        caller_frame, requesting_frame, original_input_association,
        required_assessment_purpose=None):
    pre, state = _call(original_scope, original_lease, original_custody, qualification_raws,
        caller_module, caller_function, caller_frame, requesting_frame, "scientific_read")
    def effect():
        _installation_actor(state, qualification_raws, stage="owned_store")
        value = original_input_association
        association = _association(state, pre, original_scope, original_lease, value)
        _missing(value.science is not None and value.selection is not None,
                 "LOCAL_SCIENTIFIC_ORIGINAL_INPUT_SELECTION_NOT_DELIVERED")
        _need(original_lease.phase in ("PREPARE", "EXPLICIT_START"),
              "LOCAL_SCIENTIFIC_OWNING_PHASE")
        record, statement_ref, statement_raw = _accept(state, "scientific", qualification_raws["scientific"])
        payload = record["payload"]
        _persistent(state, payload)
        _need(payload["scope"] == dict(pre["scope_data"]), "LOCAL_SCIENTIFIC_EXACT_SCOPE_FIVE")
        for field, raw in (("request_ref", value.business[0]), ("packet_ref", value.business[2]),
                           ("input_association_ref", value.association_raw),
                           ("profile_ref", value.selection[0]), ("schema_ref", value.selection[1])):
            _matches_raw(original_custody, payload[field], raw)
        release_raw = _raw_member(original_custody, payload["release_manifest_ref"])
        _need(any(raw is release_raw for _, raw in value.business[1]),
              "LOCAL_SCIENTIFIC_RELEASE_IN_ORIGINAL_VARIABLE_ITEMS")
        # Complete scientific input and evidence tuples stay original; no
        # quantity/unit/factor is synthesized from accepted labels or pins.
        _matches_raw(original_custody, association["scientific_input_ref"], value.science[0])
        _need(type(value.science[1]) is tuple and
              len(value.science[1]) == len(association["scientific_evidence_items"]),
              "LOCAL_SCIENTIFIC_ORIGINAL_EVIDENCE_SET")
        for (key, raw), ref in zip(value.science[1], association["scientific_evidence_items"]):
            _need(type(ref) is dict and set(ref) == {"key", "raw_ref"} and ref["key"] == key,
                  "LOCAL_SCIENTIFIC_EVIDENCE_ORDER_IDENTITY")
            _matches_raw(original_custody, ref["raw_ref"], raw)
        baseline = association["predecessor_snapshot_id"] is None and association["predecessor_result_id"] is None
        _need(payload["assessment_kind"] == ("BASELINE" if baseline else "FOLLOW_UP"),
              "LOCAL_SCIENTIFIC_ASSESSMENT_KIND_PREDECESSOR")
        if baseline:
            _need(payload["accepted_predecessor_ref"] is None, "LOCAL_SCIENTIFIC_BASELINE_PREDECESSOR_NULL")
        # FOLLOW_UP acceptance is authenticated by the independent protocol's
        # exact original predecessor/continuity reference; no current head is
        # substituted for that accepted scientific predecessor.
        method_ref = payload["method_acceptance_ref"]
        producer_ref = payload["producer_acceptance_ref"]
        observed = inspect_original_scientific_method_producer_transport_source_data(
            statement_ref=statement_ref, statement_raw=statement_raw,
            method_ref=method_ref, method_raw=_raw_member(original_custody, method_ref),
            producer_ref=producer_ref, producer_raw=_raw_member(original_custody, producer_ref))
        accepted_pairs = observed["candidate_original_pairs"]
        expected_context = _protected_root_expected_context(
            pre, state, value, accepted_pairs)
        if required_assessment_purpose is not None:
            _need(type(required_assessment_purpose) is str and
                  required_assessment_purpose == "slot_candidate_ranges_component_known_slot_sum",
                  "LOCAL_SCIENTIFIC_EXPLICIT_SCOPED_ASSESSMENT_PURPOSE")
            _missing(type(expected_context) is dict and
                     type(expected_context.get("use")) is dict and
                     type(expected_context["use"].get("assessment_purpose")) is str and
                     expected_context["use"]["assessment_purpose"] == required_assessment_purpose,
                     "LOCAL_SCOPED_ASSESSMENT_PURPOSE_NOT_IN_INDEPENDENTLY_ACCEPTED_USE")
        _validate_original_inner_data(state, accepted_pairs, expected_context)
        return accepted_pairs
    return _guarded_return(pre, state, effect, original_scope, original_lease)

def verify_local_cold_recovery_acceptance_v1(*, original_scope, original_lease,
        original_custody, qualification_raws, caller_module, caller_function,
        caller_frame, requesting_frame, original_recovery_association):
    pre, state = _call(original_scope, original_lease, original_custody, qualification_raws,
        caller_module, caller_function, caller_frame, requesting_frame, "cold_recovery")
    def effect():
        _, _, _, actor_ref = _installation_actor(state, qualification_raws, stage="owned_store")
        module = sys.modules.get("mas_installed_product.local_original_phase_inputs")
        exports = _exports(original_custody, pre["members"]["local_original_phase_inputs"], module)
        cls = exports.get("LocalColdRecoveryDataObservation")
        value = original_recovery_association
        _need(type(cls) is type and type(value) is cls and original_lease.phase == "READ_ONLY_RESULT" and
              original_scope.original_lease_history == [original_lease] and
              value.business_tuple[1] == () and dict(value.expected_scope) == dict(pre["scope_data"]),
              "LOCAL_COLD_GENUINE_OBSERVATION_NO_OLD_RAM_OR_NEW_INPUT")
        # This is the owning binder's original observation BEFORE publishing
        # _ASSOCIATIONS. Requiring the latter here would create a circular gate.
        document = _object(value.recovery_raw)
        _need(document["scope"] == dict(pre["scope_data"]) and
              document["store_id"] == state["snapshot"]["persistent_store"]["store_id"] and
              document["namespace_id"] == state["snapshot"]["persistent_store"]["namespace_id"],
              "LOCAL_COLD_ORIGINAL_RECOVERY_SUBJECT")
        roles = ("prior_settlement", "clock_lineage", "independent_recovery_acceptance")
        _need(type(value.original_evidence_tuple) is tuple and
              tuple(key for key, raw in value.original_evidence_tuple) == roles,
              "LOCAL_COLD_ORIGINAL_EVIDENCE_ROLES")
        prior, clock, recovery = tuple(raw for _, raw in value.original_evidence_tuple)
        for field, raw in (("request_ref", value.business_tuple[0]),
                           ("packet_ref", value.business_tuple[2]),
                           ("prior_settlement_ref", prior), ("clock_lineage_ref", clock),
                           ("recovery_acceptance_ref", recovery)):
            _matches_raw(original_custody, document[field], raw)
        _need(original_lease.head == _raw_member(original_custody, document["expected_head_ref"]),
              "LOCAL_COLD_ORIGINAL_SQL_HEAD_EQUALS_HELD_REPRESENTATION")
        record, statement_ref, statement_raw = _accept(state, "cold_recovery",
                                                (document["recovery_acceptance_ref"], recovery))
        payload = record["payload"]
        _persistent(state, payload)
        _need(payload["scope"] == dict(pre["scope_data"]) and
              payload["new_instance_actor_acceptance_ref"] == actor_ref,
              "LOCAL_COLD_NEW_ACTOR_SAME_SCOPE")
        for field, raw in (("request_ref", value.business_tuple[0]),
                           ("packet_ref", value.business_tuple[2]),
                           ("prior_settlement_ref", prior), ("clock_lineage_ref", clock)):
            _matches_raw(original_custody, payload[field], raw)
        _need(original_lease.head == _raw_member(original_custody, payload["expected_checkpoint_ref"]),
              "LOCAL_COLD_EXACT_EXPECTED_SQL_CHECKPOINT_VALUE")
        prior_acceptance = _raw_member(original_custody, payload["independent_recovery_acceptance_ref"])
        envelope = _grammar(state, recovery, "envelope")
        proof = _raw_member(original_custody, envelope["proof_ref"])
        _need(all(_pin(prior_acceptance) != _pin(raw) for raw in (recovery, statement_raw, proof)),
              "LOCAL_COLD_INDEPENDENT_PRIOR_ACCEPTANCE_NOT_SELF")
        _need(payload["permitted_first_phase"] == "READ_ONLY_RESULT" and
              payload["current_admission_created"] is False,
              "LOCAL_COLD_HISTORICAL_READ_NO_CURRENT_ADMISSION")
        # Prior physical settlement, original clock continuation, custodian and
        # crash-recovery evidence are authenticated under the fixed protected
        # protocol above. PID absence/DB head/JSON completion is never that proof.
    return _guarded(pre, state, effect, original_scope, original_lease)

def inspect_local_offline_acceptance_source_data(*, schema_raw, envelope_raw, statement_raw):
    """Pure original-byte grammar observation, never an installer credential."""
    _need((len(schema_raw), _sha(schema_raw)) == SCHEMA_PIN, "LOCAL_ACCEPTANCE_EXACT_ROOT_SCHEMA_PIN")
    schema = _object(schema_raw)
    envelope, statement = _object(envelope_raw), _object(statement_raw)
    _schema_validate(envelope, schema["$defs"]["envelope"], schema["$defs"])
    _schema_validate(statement, schema["$defs"]["statement"], schema["$defs"])
    _need(_pin(statement_raw) == {"bytes": envelope["statement_ref"]["bytes"],
                                 "sha256": envelope["statement_ref"]["sha256"]} and
          envelope["issuer_binding_ref"] == statement["issuer_binding_ref"],
          "LOCAL_ACCEPTANCE_PURE_ORIGINAL_STATEMENT_ISSUER_JOIN")
    return {"schema_version": "mas-local-offline-acceptance-observation/0.1-source-proposed",
        "status": "UNAUTHENTICATED_GRAMMAR_AND_RAW_JOIN_ONLY", "role": statement["role"],
        "statement_raw_bytes": len(statement_raw), "statement_raw_sha256": _sha(statement_raw),
        "signature_protocol": "NOT_AUTHENTICATED", "issuer": "NOT_AUTHENTICATED",
        "validity": "NOT_AUTHENTICATED", "original_member_custody": "NOT_OBSERVED_BY_PURE_PARSER",
        "scientific_ready": False, "release_admitted": False, "current_activation": False,
        "installation_qualified": False, "actor_qualified": False, "cleanup_qualified": False,
        "cold_recovery_qualified": False, "new_machine_input_allowed": False}

__all__ = ["LocalAcceptanceRefusal", "LocalAcceptanceUnavailable",
    "LocalOfflineTrustBinding", "LocalPreStoreVerification",
    "OriginalExistingStoreContinuityVerification", "verify_original_existing_store_continuity_v1",
    "bind_local_offline_trust_from_bootstrap_v1", "verify_pre_store_installation_actor_v1",
    "verify_local_installation_actor_acceptance_v1", "verify_local_cleanup_acceptance_v1",
    "verify_local_scientific_acceptance_v1", "verify_local_cold_recovery_acceptance_v1",
    "qualification_failure_custody", "inspect_local_offline_acceptance_source_data",
    "read_local_scientific_method_producer_acceptance_v1",
    "inspect_original_scientific_method_producer_transport_source_data"]
