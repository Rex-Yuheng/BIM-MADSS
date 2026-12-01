"""MAS local original input association; SOURCE_PROPOSED, no owner grant.

The installed entry supplies one actual Scope/lease and original tuple objects.
Their bytes must be the identical objects borrowed from local physical custody.
This module opens/closes no file, Store, provider or lease and calls no Root.
The fixed local owning verifier must be independently delivered and accepted.
"""
from dataclasses import dataclass
import hashlib
import json
from decimal import Decimal
import sys
import types
import weakref
from .installed_package_closure import assert_installed_source_exports
from . import local_application_authentication_r2 as local_application_authentication

ASSOCIATION_SCHEMA = "mas-local-original-phase-input-association/0.2-source-proposed"
QUANTITY_BINDINGS_SCHEMA = "mas-local-original-quantity-bindings/0.1-source-proposed"
_QUANTITY_BINDING_SCHEMA = "mas-root-r3-quantity-preparation-bindings/0.1-source-proposed"
_QUANTITY_BINDING_FIELDS = frozenset(("schema_version", "slot_instance_id",
    "expected_quantity_schema_version", "converted_quantity_unit",
    "source_quantity_binding", "reference_flow_binding", "parameter_bindings"))
PHASES = ("FIRST_ANCHOR", "PREPARE", "EXPLICIT_START", "READ_ONLY_RESULT")
_SOURCE_NAMES = ("local_application_authentication_r2", "local_original_phase_inputs",
                 "local_original_phase_boundary", "local_entry", "local_owning_acceptance_verifier")
_QUALIFIER_EXPORTS = ("validate_local_application_scope_v1",
                     "validate_local_application_cleanup_v1",
                     "validate_local_scientific_eligibility_v1")
_ASSOCIATIONS = weakref.WeakKeyDictionary()  # Actual borrowed Scope identities.
_ASSOCIATION_HISTORY = weakref.WeakKeyDictionary()  # Original tuples remain retained.
NO_GRANTS = types.MappingProxyType({
    "scientific_ready": False, "release_admitted": False,
    "current_activation": False, "qualified_reader_created": False,
    "new_machine_input_allowed": False, "production_eligibility_created": False,
})

class LocalOriginalInputRefusal(ValueError):
    def __init__(self, code):
        self.code = code
        super().__init__(code)

def _need(value, code):
    if not value:
        raise LocalOriginalInputRefusal(code)

def _sha(raw):
    _need(type(raw) is bytes, "LOCAL_ORIGINAL_BYTES_REQUIRED")
    return hashlib.sha256(raw).hexdigest()

def _pairs(rows):
    value = {}
    for key, item in rows:
        _need(key not in value, "LOCAL_DUPLICATE_JSON_KEY")
        value[key] = item
    return value

def _constant(value):
    raise LocalOriginalInputRefusal("LOCAL_NONFINITE_JSON_TOKEN")

def _object(raw):
    _need(type(raw) is bytes and bool(raw), "LOCAL_ORIGINAL_NONEMPTY_BYTES_REQUIRED")
    value = json.loads(raw.decode("utf-8", "strict"),
                       object_pairs_hook=_pairs, parse_constant=_constant,
                       parse_float=Decimal)
    _need(type(value) is dict, "LOCAL_JSON_OBJECT_REQUIRED")
    return value

def _items(value, *, empty_allowed, sorted_required):
    _need(type(value) is tuple and (empty_allowed or bool(value)),
          "LOCAL_ORIGINAL_IMMUTABLE_ITEMS_REQUIRED")
    _need(all(type(row) is tuple and len(row) == 2 and type(row[0]) is str and
              row[0] and type(row[1]) is bytes and row[1] for row in value),
          "LOCAL_ORIGINAL_ITEM_TYPES")
    names = tuple(key for key, raw in value)
    _need(len(set(names)) == len(names) and
          (not sorted_required or names == tuple(sorted(names))),
          "LOCAL_ORIGINAL_ITEM_SET_AND_ORDER")

def inspect_local_input_association_source_data(*, business_tuple,
        scientific_tuple=None, selection_tuple=None, phase):
    """Pure DATA only: preserves every input reference, creates no Scope/lease."""
    _need(type(phase) is str and phase in PHASES, "LOCAL_PHASE_LITERAL_REQUIRED")
    _need(type(business_tuple) is tuple and len(business_tuple) == 3 and
          type(business_tuple[0]) is bytes and business_tuple[0] and
          type(business_tuple[2]) is bytes and business_tuple[2],
          "LOCAL_BUSINESS_ORIGINAL_THREE_TUPLE")
    _items(business_tuple[1], empty_allowed=True, sorted_required=True)
    if phase == "READ_ONLY_RESULT":
        _need(business_tuple[1] == () and scientific_tuple is None and
              selection_tuple is None, "LOCAL_READ_ONLY_NO_NEW_SCI_INPUT")
    if scientific_tuple is not None:
        _need(phase in ("PREPARE", "EXPLICIT_START") and
              type(scientific_tuple) is tuple and len(scientific_tuple) == 2 and
              type(scientific_tuple[0]) is bytes and scientific_tuple[0],
              "LOCAL_SCIENCE_ORIGINAL_TWO_TUPLE")
        _items(scientific_tuple[1], empty_allowed=False, sorted_required=False)
    if selection_tuple is not None:
        _need(phase in ("PREPARE", "EXPLICIT_START") and
              type(selection_tuple) is tuple and len(selection_tuple) == 2 and
              all(type(raw) is bytes and raw for raw in selection_tuple),
              "LOCAL_SELECTION_ORIGINAL_TWO_TUPLE")
    return LocalInputDataObservation(business_tuple, scientific_tuple,
                                    selection_tuple, phase)

@dataclass(frozen=True)
class LocalInputDataObservation:
    business_tuple: tuple
    scientific_tuple: object
    selection_tuple: object
    phase: str

    def to_data(self):
        return {"schema_version": ASSOCIATION_SCHEMA,
                "status": "UNQUALIFIED_ORIGINAL_DATA_OBSERVATION",
                "phase": self.phase,
                "business": [{"bytes": len(self.business_tuple[0]),
                              "sha256": _sha(self.business_tuple[0])},
                             [{"key": key, "bytes": len(raw), "sha256": _sha(raw)}
                              for key, raw in self.business_tuple[1]],
                             {"bytes": len(self.business_tuple[2]),
                              "sha256": _sha(self.business_tuple[2])}],
                "scientific_tuple_supplied": self.scientific_tuple is not None,
                "selection_tuple_supplied": self.selection_tuple is not None,
                "actual_scope_lease_association": "NOT_OBSERVED",
                "Source_origin_qualified": False, **NO_GRANTS}

def _fixed_scope_identity(scope, custody=None):
    # Use only the fixed module and identity iteration before scope attributes
    # or weak-key lookup. The held Entry Source then authenticates the class.
    entry = sys.modules.get("mas_installed_product.local_entry")
    _need(type(entry) is types.ModuleType,
          "LOCAL_FIXED_SCOPE_ENTRY_MODULE_REQUIRED")
    values = vars(entry)
    _need(type(values.get("__name__")) is str and
          values["__name__"] == "mas_installed_product.local_entry",
          "LOCAL_FIXED_SCOPE_ENTRY_MODULE_REQUIRED")
    cls = values.get("LocalInstallationScope")
    _need(type(cls) is type and type(scope) is cls,
          "LOCAL_FIXED_ORIGINAL_SCOPE_CLASS_REQUIRED")
    registry = values.get("_SCOPES")
    _need(type(registry) is weakref.WeakKeyDictionary,
          "LOCAL_FIXED_ORIGINAL_SCOPE_REGISTRY_REQUIRED")
    matches = tuple(row for original, row in tuple(weakref.WeakKeyDictionary.items(registry))
                    if original is scope)
    _need(len(matches) == 1 and type(matches[0]) is dict and
          all(type(key) is str for key in matches[0]),
          "LOCAL_ORIGINAL_SCOPE_IDENTITY_NOT_REGISTERED")
    row = matches[0]
    _need(row.get("scope") is scope and row.get("entry_module") is entry,
          "LOCAL_ORIGINAL_SCOPE_ENTRY_ASSOCIATION")
    original_custody, members = row.get("custody"), row.get("members")
    _need((custody is None or original_custody is custody) and
          type(members) is types.MappingProxyType and
          all(type(key) is str for key in members) and
          set(members) == set(_SOURCE_NAMES) and
          type(members["local_entry"]) is str,
          "LOCAL_ORIGINAL_SCOPE_CUSTODY_SOURCE_MEMBERS")
    exports = assert_installed_source_exports(custody=original_custody,
        member_id=members["local_entry"], module=entry)
    selected = tuple(value for name, value in exports
                     if name == "LocalInstallationScope")
    _need(len(selected) == 1 and selected[0] is cls and
          values.get("LocalInstallationScope") is cls,
          "LOCAL_FIXED_ORIGINAL_SCOPE_CLASS_SOURCE_DRIFT")
    original_custody.replay()
    return row

def _fixed_local_export(scope, custody, module, name):
    # Original registry identity and held class Source precede vars(scope).
    _fixed_scope_identity(scope, custody)
    members = vars(scope).get("local_product_source_members")
    _need(type(members) is types.MappingProxyType and
          all(type(key) is str for key in members) and
          set(members) == set(_SOURCE_NAMES), "LOCAL_FIXED_SOURCE_MEMBER_ASSOCIATION_MISSING")
    _need(type(module) is types.ModuleType, "LOCAL_GENUINE_FIXED_MODULE_REQUIRED")
    module_name = vars(module).get("__name__")
    _need(type(module_name) is str, "LOCAL_GENUINE_FIXED_MODULE_REQUIRED")
    basename = module_name.rsplit(".", 1)[-1]
    _need(basename in _SOURCE_NAMES and module_name ==
          "mas_installed_product." + basename and
          sys.modules.get(module_name) is module, "LOCAL_GENUINE_FIXED_MODULE_REQUIRED")
    exports = assert_installed_source_exports(
        custody=custody, member_id=members[basename], module=module)
    matches = tuple(value for export_name, value in exports if export_name == name)
    _need(len(matches) == 1 and type(matches[0]) is types.FunctionType and
          matches[0].__globals__ is vars(module) and
          vars(module).get(name) is matches[0],
          "LOCAL_FIXED_ORIGINAL_EXPORT_MISSING_OR_DRIFT")
    return matches[0]

def _authorize(scope, lease, custody, operation):
    function = _fixed_local_export(scope, custody, local_application_authentication,
                                  "validate_local_application_scope_v1")
    returned = function(original_scope=scope, original_lease=lease,
                        operation=operation, original_custody=custody)
    _need(returned is None, "LOCAL_SCOPE_AUTHENTICATION_NONE_OR_ORIGINAL_RAISE")
    # A source/hash/None return cannot itself qualify the actor. The fixed local
    # owning verifier independently authenticates the actual actor and interval.
    return None

def _same_resources(scope, lease, owner, namespace, db, mutex):
    value = vars(scope)
    _need(value.get("owner") is owner and value.get("namespace") is namespace and
          value.get("lease") is lease and owner is not None and namespace is not None and
          db is not None and mutex is not None and
          vars(owner).get("_db") is db and vars(owner).get("_mutex") is mutex and
          vars(namespace).get("owner") is owner and
          vars(owner).get("_reviewed_material_namespace") is namespace,
          "LOCAL_SAME_ORIGINAL_SCOPE_STORE_NAMESPACE_DB_MUTEX")
    _need(vars(lease).get("installation_scope") is scope and
          vars(lease).get("owner") is owner and
          vars(lease).get("_original_store_namespace") is namespace and
          vars(lease).get("db") is db and vars(lease).get("mutex") is mutex,
          "LOCAL_SAME_ORIGINAL_LEASE_RESOURCES")

def _raw_member(custody, reference):
    _need(type(reference) is dict and set(reference) ==
          {"member_id", "bytes", "sha256"} and
          type(reference["member_id"]) is str and reference["member_id"] and
          type(reference["bytes"]) is int and reference["bytes"] > 0 and
          type(reference["sha256"]) is str,
          "LOCAL_EXPLICIT_IMMUTABLE_MEMBER_REF")
    raw = custody.member_raw(reference["member_id"])
    _need(type(raw) is bytes and len(raw) == reference["bytes"] and
          _sha(raw) == reference["sha256"], "LOCAL_MEMBER_ORIGINAL_RAW_PIN_JOIN")
    return raw

def _join_items(custody, original_items, declared):
    _need(type(declared) is list and len(declared) == len(original_items),
          "LOCAL_COMPLETE_DECLARED_ITEM_SET")
    for (key, raw), item in zip(original_items, declared):
        _need(type(item) is dict and set(item) == {"key", "raw_ref"} and
              item["key"] == key and raw is _raw_member(custody, item["raw_ref"]),
              "LOCAL_ORIGINAL_ITEM_REFERENCE_IDENTITY")

def inspect_local_original_quantity_binding_source_data(*,
        original_quantity_bindings_raw, original_scientific_input_raw):
    """Closed same-input binding DATA; no Scope, owner acceptance or arithmetic.

    Parsing returns fresh primitive dictionaries, never a cached authority map.
    The original raw bytes remain the scientific association's protected input.
    """
    document = _object(original_quantity_bindings_raw)
    _need(set(document) == {"schema_version", "scientific_input_sha256", "bindings"} and
          document["schema_version"] == QUANTITY_BINDINGS_SCHEMA and
          type(document["scientific_input_sha256"]) is str and
          document["scientific_input_sha256"] == _sha(original_scientific_input_raw),
          "LOCAL_QUANTITY_BINDINGS_ORIGINAL_INPUT_HASH")
    scientific = _object(original_scientific_input_raw)
    instances = scientific.get("instances")
    _need(type(instances) is list and all(type(item) is dict and
          type(item.get("slot_instance_id")) is str and item["slot_instance_id"]
          for item in instances), "LOCAL_QUANTITY_BINDINGS_EXACT_INPUT_INSTANCES")
    instance_ids = tuple(item["slot_instance_id"] for item in instances)
    _need(len(set(instance_ids)) == len(instance_ids),
          "LOCAL_QUANTITY_BINDINGS_DUPLICATE_INPUT_INSTANCE")
    declared = document["bindings"]
    _need(type(declared) is list, "LOCAL_QUANTITY_BINDINGS_ARRAY_REQUIRED")
    rows, ids = [], []
    for item in declared:
        _need(type(item) is dict and set(item) == _QUANTITY_BINDING_FIELDS and
              item["schema_version"] == _QUANTITY_BINDING_SCHEMA and
              type(item["slot_instance_id"]) is str and item["slot_instance_id"] and
              type(item["expected_quantity_schema_version"]) is str and
              bool(item["expected_quantity_schema_version"]) and
              type(item["converted_quantity_unit"]) is str and
              item["converted_quantity_unit"] in ("m3", "kg"),
              "LOCAL_QUANTITY_BINDING_CLOSED_FIELDS")
        for name, fields in (("source_quantity_binding",
                {"value_pointer", "machine_unit_pointer", "occurrence_id_pointer"}),
                ("reference_flow_binding", {"value_pointer", "machine_unit_pointer"})):
            value = item[name]
            _need(type(value) is dict and set(value) == fields and
                  all(type(pointer) is str and pointer.startswith("/")
                      for pointer in value.values()),
                  "LOCAL_QUANTITY_BINDING_EXPLICIT_POINTERS")
        _need(type(item["parameter_bindings"]) is list and
              all(type(parameter) is dict for parameter in item["parameter_bindings"]),
              "LOCAL_QUANTITY_BINDING_PARAMETER_ARRAY")
        # Route-specific parameter/ref/unit/grain validation remains the fixed
        # actual quantity adapter; no value is inferred or normalized here.
        row = dict(item)
        row["parameter_bindings"] = tuple(item["parameter_bindings"])
        rows.append(row)
        ids.append(item["slot_instance_id"])
    _need(len(set(ids)) == len(ids) and set(ids) == set(instance_ids),
          "LOCAL_QUANTITY_BINDINGS_EXACT_INSTANCE_SET")
    return {"status": "UNQUALIFIED_ORIGINAL_QUANTITY_BINDING_DATA",
        "original_quantity_bindings_raw": original_quantity_bindings_raw,
        "original_scientific_input_raw": original_scientific_input_raw,
        "scientific_input_sha256": _sha(original_scientific_input_raw),
        "bindings": tuple(rows), **NO_GRANTS}

@dataclass(frozen=True)
class _LocalAssociation:
    scope: object
    lease: object
    previous: object
    owner: object
    namespace: object
    db: object
    mutex: object
    custody: object
    association_raw: bytes
    association_member_id: str
    business: tuple
    science: object
    selection: object
    phase: str
    quantity_binding_pair: object

def local_bind_first_wall_input_association_v1(*, original_scope,
        original_held_lease, original_previous_lease, original_custody,
        association_member_id, original_business_tuple,
        original_scientific_tuple=None, original_selection_tuple=None):
    """Bind once after real local actor/install qualification, never from flags."""
    scope, lease, custody = original_scope, original_held_lease, original_custody
    _authorize(scope, lease, custody, "BIND_LOCAL_PHASE_INPUTS")
    original = _ASSOCIATIONS.get(scope)
    retained_history = _ASSOCIATION_HISTORY.get(scope, ())
    _need(type(retained_history) is tuple and
          (not retained_history or retained_history[-1] is original),
          "LOCAL_PRIVATE_ASSOCIATION_HISTORY_DRIFT")
    _need(original is None or original.lease is not lease, "LOCAL_INPUT_ASSOCIATION_BIND_ONCE")
    owner, namespace = scope.owner, scope.namespace
    db, mutex = vars(owner).get("_db"), vars(owner).get("_mutex")
    _same_resources(scope, lease, owner, namespace, db, mutex)
    phase = lease.phase
    _need(type(phase) is str and phase in PHASES[1:],
          "LOCAL_BUSINESS_PHASE_REQUIRED")
    observation = inspect_local_input_association_source_data(
        business_tuple=original_business_tuple,
        scientific_tuple=original_scientific_tuple,
        selection_tuple=original_selection_tuple, phase=phase)
    history = scope.original_lease_history
    _need(type(history) is list and history and history[-1] is lease and
          len(history) <= len(PHASES) and
          tuple(item.phase for item in history) == PHASES[:len(history)],
          "LOCAL_FINITE_ORIGINAL_LEASE_HISTORY")
    _need(len(history) >= 2 and original_previous_lease is history[-2],
          "LOCAL_ORIGINAL_PREVIOUS_LEASE_REFERENCE")
    for previous in history[:-1]:
        # Actual FIRST_ANCHOR settlement is required, but capture has no business
        # tuple getter. No invented anchor tuple is a prerequisite for BASELINE.
        scope._require_retained_lease_physically_finished(previous)
    if phase == "PREPARE":
        _need(original is None and retained_history == () and
              original_previous_lease.phase == "FIRST_ANCHOR",
              "LOCAL_FIRST_BUSINESS_ASSOCIATION_AFTER_SETTLED_ANCHOR")
    else:
        _need(original is not None and len(retained_history) == len(history) - 2,
              "LOCAL_PREVIOUS_ASSOCIATION_NOT_DELIVERED")
        _need(original.lease is original_previous_lease and
              original.scope is scope and original.owner is owner and
              original.namespace is namespace and original.db is db and
              original.mutex is mutex, "LOCAL_INPUT_HISTORY_RESOURCE_DRIFT")
    raw = custody.member_raw(association_member_id)
    document = _object(raw)
    fields = {"schema_version", "phase", "scope", "store_id", "namespace_id",
              "request_ref", "release_items", "packet_ref", "scientific_input_ref",
              "scientific_evidence_items", "selected_profile_ref", "selected_schema_ref",
              "predecessor_snapshot_id", "predecessor_result_id", "delta",
              "expected_previous_head_ref", "original_quantity_bindings_ref"}
    _need(set(document) == fields and document["schema_version"] == ASSOCIATION_SCHEMA and
          document["phase"] == phase, "LOCAL_CLOSED_ASSOCIATION_DOCUMENT")
    request, items, packet = observation.business_tuple
    _need(request is _raw_member(custody, document["request_ref"]) and
          packet is _raw_member(custody, document["packet_ref"]),
          "LOCAL_BUSINESS_SAME_NATIVE_HELD_RAW")
    _join_items(custody, items, document["release_items"])
    binding = lease.profile["binding"]
    _need(document["store_id"] == binding["store_id"] and
          document["namespace_id"] == binding["namespace_id"],
          "LOCAL_ASSOCIATION_STORE_NAMESPACE_JOIN")
    request_document = _object(request)
    scope_data = document["scope"]
    _need(type(scope_data) is dict and set(scope_data) ==
          {"case_id", "mode_session_id", "component_id", "mode_id", "path_id"} and
          all(type(value) is str and value for value in scope_data.values()),
          "LOCAL_EXACT_C12_SCOPE_FIVE_REQUIRED")
    _need(type(scope.expected_c12_scope) is types.MappingProxyType and
          set(scope.expected_c12_scope) == set(scope_data) and
          scope_data == dict(scope.expected_c12_scope) and
          all(scope_data[key] == binding[key] for key in scope_data) and
          request_document.get("scope") == scope_data and
          scope_data["mode_id"] == "material_mode" and
          scope_data["path_id"] == "Path_A",
          "LOCAL_ASSOCIATION_EXACT_REQUEST_SCOPE")
    if original_previous_lease is None:
        _need(document["expected_previous_head_ref"] is None,
              "LOCAL_FIRST_ANCHOR_PREVIOUS_HEAD_NULL")
    else:
        # The Store-owned CAS head is the same original object on both leases.
        # Its separately held immutable file representation is value/pin-bound;
        # a FileStream read must not be falsely claimed to be the SQL/CAS object.
        _need(type(original_previous_lease.head) is bytes and
              original_previous_lease.head ==
              _raw_member(custody, document["expected_previous_head_ref"]) and
              lease.head is original_previous_lease.head,
              "LOCAL_ACTUAL_PREVIOUS_HEAD_REFERENCE")
    if phase == "PREPARE":
        _need(document["predecessor_snapshot_id"] is None and
              document["predecessor_result_id"] is None and document["delta"] is None,
              "LOCAL_FIRST_BASELINE_PREDECESSOR_NULL")
    if observation.scientific_tuple is None:
        _need(document["scientific_input_ref"] is None and
              document["scientific_evidence_items"] is None,
              "LOCAL_SCIENCE_ABSENT_NOT_FABRICATED")
    else:
        scientific_raw, evidence_items = observation.scientific_tuple
        _need(scientific_raw is _raw_member(custody, document["scientific_input_ref"]),
              "LOCAL_SCIENCE_SAME_NATIVE_HELD_RAW")
        _join_items(custody, evidence_items, document["scientific_evidence_items"])
        input_document = _object(scientific_raw)
        _need(input_document.get("request_sha256") == _sha(request) and
              input_document.get("scientific_packet_sha256") == _sha(packet) and
              all(input_document.get(key) == value for key, value in scope_data.items()),
              "LOCAL_SCIENCE_ORIGINAL_REQUEST_PACKET_SCOPE_HASH_JOIN")
        if phase == "PREPARE":
            _need(input_document.get("result_kind") == "BASELINE" and
                  all(key in input_document and input_document[key] is None for key in
                      ("predecessor_snapshot_id", "predecessor_result_id",
                       "predecessor_result_sha256", "delta")) and
                  input_document.get("delta_reason") == "no_accepted_predecessor",
                  "LOCAL_FIRST_BASELINE_INPUT_PREDECESSOR_NULL")
    if observation.selection_tuple is None:
        _need(document["selected_profile_ref"] is None and
              document["selected_schema_ref"] is None, "LOCAL_SELECTION_ABSENT_NOT_DEFAULTED")
    else:
        profile_raw, schema_raw = observation.selection_tuple
        _need(profile_raw is _raw_member(custody, document["selected_profile_ref"]) and
              schema_raw is _raw_member(custody, document["selected_schema_ref"]),
              "LOCAL_SELECTION_SAME_NATIVE_HELD_RAW")
        packet_document = _object(packet)
        _need(packet_document.get("profile_selection_sha256") == _sha(profile_raw) and
              packet_document.get("schema_selection_sha256") == _sha(schema_raw),
              "LOCAL_EXPLICIT_PACKET_SELECTION_HASH_JOIN")
    quantity_binding_pair = None
    reference = document["original_quantity_bindings_ref"]
    if reference is not None:
        _need(phase in ("PREPARE", "EXPLICIT_START") and
              observation.scientific_tuple is not None,
              "LOCAL_QUANTITY_BINDINGS_REQUIRE_ORIGINAL_SCIENTIFIC_INPUT")
        quantity_raw = _raw_member(custody, reference)
        inspect_local_original_quantity_binding_source_data(
            original_quantity_bindings_raw=quantity_raw,
            original_scientific_input_raw=observation.scientific_tuple[0])
        quantity_binding_pair = (types.MappingProxyType(dict(reference)), quantity_raw)
        if phase == "EXPLICIT_START" and original.quantity_binding_pair is not None:
            _need(quantity_raw is original.quantity_binding_pair[1] and
                  dict(quantity_binding_pair[0]) == dict(original.quantity_binding_pair[0]),
                  "LOCAL_PREPARED_ORIGINAL_QUANTITY_BINDINGS_DRIFT")
    elif phase == "EXPLICIT_START":
        _need(original.quantity_binding_pair is None,
              "LOCAL_PREPARED_ORIGINAL_QUANTITY_BINDINGS_NOT_RETAINED")
    _authorize(scope, lease, custody, "BIND_LOCAL_PHASE_INPUTS")
    _same_resources(scope, lease, owner, namespace, db, mutex)
    value = _LocalAssociation(scope, lease, original_previous_lease, owner, namespace,
                             db, mutex, custody, raw, association_member_id,
                             observation.business_tuple, observation.scientific_tuple,
                             observation.selection_tuple, phase, quantity_binding_pair)
    _ASSOCIATION_HISTORY[scope] = retained_history + (value,)
    _ASSOCIATIONS[scope] = value
    return None

def _association(scope, phase, operation, *, require_active=True):
    _need(type(phase) is str and phase in PHASES, "LOCAL_PHASE_LITERAL_REQUIRED")
    _fixed_scope_identity(scope)
    value = _ASSOCIATIONS.get(scope)
    if value is None:
        raise LocalOriginalInputRefusal("LOCAL_CURRENT_SCOPE_LEASE_ASSOCIATION_NOT_DELIVERED")
    _authorize(scope, value.lease, value.custody, operation)
    _need(value.phase == phase and value.lease.phase == phase,
          "LOCAL_CURRENT_PHASE_REFERENCE")
    _same_resources(scope, value.lease, value.owner, value.namespace, value.db, value.mutex)
    _need(value.association_raw is value.custody.member_raw(value.association_member_id),
          "LOCAL_ASSOCIATION_ORIGINAL_HELD_RAW_DRIFT")
    # Mechanical original ownership is replayed locally; no development Root
    # current/thread or old _active() authentication is consulted here.
    if require_active:
        import threading
        state = vars(value.lease)
        _need(state.get("lock_owned") is True and
              state.get("owner_thread") == threading.get_ident() and
              state.get("settle_consumed") is False and
              state.get("ownership_unknown") is False,
              "LOCAL_ACTUAL_ORIGINAL_EFFECT_HOLD_NOT_ACTIVE")
    value.custody.replay()
    _authorize(scope, value.lease, value.custody, operation)
    _same_resources(scope, value.lease, value.owner, value.namespace, value.db, value.mutex)
    return value

def local_get_first_wall_business_tuple_v1(*, original_scope, phase):
    value = _association(original_scope, phase, "READ_LOCAL_BUSINESS_INPUTS")
    return value.business

def local_get_first_wall_scientific_evidence_v1(*, original_scope, phase):
    value = _association(original_scope, phase, "READ_LOCAL_SCIENTIFIC_EVIDENCE")
    _need(phase in ("PREPARE", "EXPLICIT_START") and value.science is not None,
          "LOCAL_SCIENTIFIC_EVIDENCE_NOT_DELIVERED")
    return value.science

def local_get_first_wall_scientific_selection_v1(*, original_scope, phase):
    value = _association(original_scope, phase, "READ_LOCAL_PROFILE_SCHEMA_SELECTION")
    _need(phase in ("PREPARE", "EXPLICIT_START") and value.selection is not None,
          "LOCAL_PROFILE_SCHEMA_SELECTION_NOT_DELIVERED")
    # An authenticated raw pair is not Reader/method/producer/review admission.
    return value.selection


def local_get_first_wall_original_quantity_bindings_v1(*, original_scope, phase):
    # Reject unknown public arguments before a WeakKeyDictionary lookup.
    entry = sys.modules.get("mas_installed_product.local_entry")
    _need(type(entry) is types.ModuleType and
          type(vars(entry).get("LocalInstallationScope")) is type and
          type(original_scope) is vars(entry)["LocalInstallationScope"],
          "LOCAL_ORIGINAL_QUANTITY_BINDING_SCOPE_CLASS_REQUIRED")
    # Same existing science-read operation, not a new actor/admission protocol.
    value = _association(original_scope, phase, "READ_LOCAL_SCIENTIFIC_EVIDENCE")
    _need(phase in ("PREPARE", "EXPLICIT_START") and value.science is not None and
          value.quantity_binding_pair is not None,
          "LOCAL_ORIGINAL_QUANTITY_BINDINGS_NOT_DELIVERED")
    pair = value.quantity_binding_pair
    _need(type(pair) is tuple and len(pair) == 2 and
          type(pair[0]) is types.MappingProxyType and type(pair[1]) is bytes,
          "LOCAL_ORIGINAL_QUANTITY_BINDING_PAIR_TYPE")
    declared = _object(value.association_raw)["original_quantity_bindings_ref"]
    _need(dict(pair[0]) == declared and
          pair[1] is _raw_member(value.custody, declared),
          "LOCAL_ORIGINAL_QUANTITY_BINDING_RAW_REF_DRIFT")
    inspect_local_original_quantity_binding_source_data(
        original_quantity_bindings_raw=pair[1],
        original_scientific_input_raw=value.science[0])
    value.custody.replay()
    _authorize(value.scope, value.lease, value.custody, "READ_LOCAL_SCIENTIFIC_EVIDENCE")
    _same_resources(value.scope, value.lease, value.owner, value.namespace, value.db, value.mutex)
    _need(_ASSOCIATIONS.get(original_scope) is value and
          value.quantity_binding_pair is pair and
          pair[1] is value.custody.member_raw(pair[0]["member_id"]),
          "LOCAL_ORIGINAL_QUANTITY_BINDING_RETURN_DRIFT")
    return pair

COLD_RECOVERY_SCHEMA = "mas-local-readonly-original-input-recovery/0.1-source-proposed"
_COLD_ROLES = ("prior_settlement", "clock_lineage", "independent_recovery_acceptance")

@dataclass(frozen=True)
class LocalColdRecoveryDataObservation:
    business_tuple: tuple
    recovery_raw: bytes
    original_evidence_tuple: tuple
    expected_scope: object

    def to_data(self):
        return {"schema_version": COLD_RECOVERY_SCHEMA,
                "status": "UNQUALIFIED_ORIGINAL_COLD_RECOVERY_DATA",
                "prior_physical_settlement": "NOT_AUTHENTICATED_BY_DATA_PARSER",
                "current_actor_recovery": "NOT_AUTHENTICATED_BY_DATA_PARSER",
                "clock_lineage_qualification": "NOT_AUTHENTICATED_BY_DATA_PARSER",
                "old_RAM_or_PID_absence_used": False,
                "original_release_items_empty": self.business_tuple[1] == (),
                "recovery_bytes": len(self.recovery_raw),
                "recovery_sha256": _sha(self.recovery_raw), **NO_GRANTS}

def _data_raw_ref(ref, raw):
    _need(type(ref) is dict and set(ref) == {"member_id", "bytes", "sha256"} and
          type(ref["member_id"]) is str and ref["member_id"] and
          type(ref["bytes"]) is int and ref["bytes"] > 0 and
          type(ref["sha256"]) is str and type(raw) is bytes and
          len(raw) == ref["bytes"] and _sha(raw) == ref["sha256"],
          "LOCAL_COLD_ORIGINAL_DATA_REFERENCE_PIN_JOIN")

def inspect_local_cold_recovery_source_data(*, business_tuple, recovery_raw,
                                           original_evidence_tuple, expected_scope):
    observation = inspect_local_input_association_source_data(
        business_tuple=business_tuple, phase="READ_ONLY_RESULT")
    _need(type(expected_scope) is dict and
          all(type(key) is str for key in expected_scope) and set(expected_scope) ==
          {"case_id", "mode_session_id", "component_id", "mode_id", "path_id"} and
          all(type(value) is str and value for value in expected_scope.values()) and
          expected_scope["mode_id"] == "material_mode" and
          expected_scope["path_id"] == "Path_A", "LOCAL_COLD_EXACT_SCOPE_FIVE")
    document = _object(recovery_raw)
    fields = {"schema_version", "scope", "store_id", "namespace_id",
              "request_ref", "packet_ref", "expected_head_ref",
              "prior_settlement_ref", "clock_lineage_ref", "recovery_acceptance_ref"}
    _need(set(document) == fields and document["schema_version"] == COLD_RECOVERY_SCHEMA and
          document["scope"] == expected_scope and
          type(document["store_id"]) is str and document["store_id"] and
          type(document["namespace_id"]) is str and document["namespace_id"],
          "LOCAL_COLD_CLOSED_RECOVERY_DATA_BINDING")
    ref = document["expected_head_ref"]
    _need(type(ref) is dict and set(ref) == {"member_id", "bytes", "sha256"} and
          type(ref["member_id"]) is str and ref["member_id"] and
          type(ref["bytes"]) is int and ref["bytes"] > 0 and
          type(ref["sha256"]) is str and len(ref["sha256"]) == 64 and
          all(char in "0123456789abcdef" for char in ref["sha256"]),
          "LOCAL_COLD_EXPECTED_HEAD_REFERENCE_SHAPE")
    request, items, packet = observation.business_tuple
    _data_raw_ref(document["request_ref"], request)
    _data_raw_ref(document["packet_ref"], packet)
    request_data, packet_data = _object(request), _object(packet)
    _need(request_data.get("scope") == expected_scope and
          packet_data.get("scope") == expected_scope and
          packet_data.get("request_sha256") == _sha(request) and
          packet_data.get("store_id") == document["store_id"] and
          packet_data.get("namespace_id") == document["namespace_id"],
          "LOCAL_COLD_ORIGINAL_READ_REQUEST_PACKET_SCOPE_STORE")
    _items(original_evidence_tuple, empty_allowed=False, sorted_required=False)
    _need(tuple(role for role, raw in original_evidence_tuple) == _COLD_ROLES,
          "LOCAL_COLD_COMPLETE_DECLARED_ORIGINAL_EVIDENCE")
    for (role, raw), key in zip(original_evidence_tuple,
        ("prior_settlement_ref", "clock_lineage_ref", "recovery_acceptance_ref")):
        _data_raw_ref(document[key], raw)
    return LocalColdRecoveryDataObservation(
        business_tuple, recovery_raw, original_evidence_tuple,
        types.MappingProxyType(dict(expected_scope)))

def local_bind_read_only_cold_recovery_v1(*, original_scope, original_held_lease,
        original_custody, recovery_member_id, original_business_tuple,
        original_evidence_tuple):
    """Associate a genuine new-process READ lease; never synthesize old leases.

    A fixed independent owning verifier must authenticate the original prior
    physical settlement and current recovery at this exact Source/raw/Store seam.
    The DATA parser and actual persisted head are necessary bindings, not grants.
    """
    scope, lease, custody = original_scope, original_held_lease, original_custody
    _authorize(scope, lease, custody, "CONSTRUCT_LOCAL_BOUNDARY")
    _need(_ASSOCIATIONS.get(scope) is None and
          _ASSOCIATION_HISTORY.get(scope, ()) == (),
          "LOCAL_COLD_ASSOCIATION_BIND_ONCE")
    owner, namespace = scope.owner, scope.namespace
    db, mutex = vars(owner).get("_db"), vars(owner).get("_mutex")
    _same_resources(scope, lease, owner, namespace, db, mutex)
    _need(lease.phase == "READ_ONLY_RESULT" and
          type(scope.original_lease_history) is list and
          len(scope.original_lease_history) == 1 and
          scope.original_lease_history[0] is lease,
          "LOCAL_COLD_CURRENT_READ_LEASE_NO_FAKE_OLD_RAM")
    raw = custody.member_raw(recovery_member_id)
    document = _object(raw)
    observed = inspect_local_cold_recovery_source_data(
        business_tuple=original_business_tuple, recovery_raw=raw,
        original_evidence_tuple=original_evidence_tuple,
        expected_scope=document.get("scope"))
    request, items, packet = observed.business_tuple
    _need(request is _raw_member(custody, document["request_ref"]) and
          packet is _raw_member(custody, document["packet_ref"]),
          "LOCAL_COLD_BUSINESS_ORIGINAL_NATIVE_RAW_IDENTITY")
    for (role, item_raw), key in zip(observed.original_evidence_tuple,
        ("prior_settlement_ref", "clock_lineage_ref", "recovery_acceptance_ref")):
        _need(item_raw is _raw_member(custody, document[key]),
              "LOCAL_COLD_EVIDENCE_ORIGINAL_NATIVE_RAW_IDENTITY")
    binding = lease.profile["binding"]
    _need(document["store_id"] == binding["store_id"] and
          document["namespace_id"] == binding["namespace_id"] and
          document["scope"]["mode_session_id"] == binding["mode_session_id"] and
          document["scope"]["mode_id"] == binding["mode_id"],
          "LOCAL_COLD_SAME_ORIGINAL_STORE_NAMESPACE_MODE_SESSION")
    expected_head = _raw_member(custody, document["expected_head_ref"])
    original_head = lease.head
    _need(type(original_head) is bytes and original_head == expected_head,
          "LOCAL_COLD_ACTUAL_PERSISTED_HEAD_PIN_JOIN")
    function = _fixed_local_export(
        scope, custody, local_application_authentication,
        "validate_local_cold_recovery_v1")
    result = function(original_scope=scope, original_lease=lease,
                      original_recovery_association=observed,
                      original_custody=custody)
    _need(result is None, "LOCAL_COLD_FIXED_VERIFIER_NONE_OR_ORIGINAL_RAISE")
    _same_resources(scope, lease, owner, namespace, db, mutex)
    _need(raw is custody.member_raw(recovery_member_id) and
          lease.head is original_head and lease.head == expected_head,
          "LOCAL_COLD_ORIGINAL_RECOVERY_RAW_HEAD_DRIFT")
    custody.replay()
    value = _LocalAssociation(scope, lease, None, owner, namespace, db, mutex,
                             custody, raw, recovery_member_id,
                             original_business_tuple, None, None, "READ_ONLY_RESULT", None)
    _ASSOCIATION_HISTORY[scope] = (value,)
    _ASSOCIATIONS[scope] = value
    return None

__all__ = ["LocalOriginalInputRefusal", "LocalInputDataObservation",
           "inspect_local_input_association_source_data",
           "local_bind_first_wall_input_association_v1",
           "local_get_first_wall_business_tuple_v1",
           "local_get_first_wall_scientific_evidence_v1",
           "local_get_first_wall_scientific_selection_v1",
           "inspect_local_original_quantity_binding_source_data",
           "local_get_first_wall_original_quantity_bindings_v1",
           "LocalColdRecoveryDataObservation",
           "inspect_local_cold_recovery_source_data",
           "local_bind_read_only_cold_recovery_v1"]
