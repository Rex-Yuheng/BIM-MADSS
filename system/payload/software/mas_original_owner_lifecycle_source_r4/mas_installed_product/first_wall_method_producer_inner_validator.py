"""NEW_ROOT_OWNED_SOURCE_CONTRACT: pure first-wall inner DATA validation.

This is a new proposed grammar, not an existing Root authentication protocol.
A successful return is a shape/reference observation only. It never authenticates
Root/issuer/Role/caller/Source/native custody or permits numerical production.
The owning MAS verifier must call this exact held export after its original
signature, Root-role, Source closure, validity and same-association guards.
No callback, flags or object attributes are accepted as authentication here.
"""
from __future__ import annotations
import hashlib
import json
from types import MappingProxyType
from jsonschema import Draft202012Validator

INNER_SCHEMA_PIN = (15106, "19d1b96911bcb3c02699b425fb169a701e9f0652a6ba6eabd0f726fdac750add")
KERNEL_PIN = (16917, "b5ad6c575411c335ab370c4241ea772dc399987d0b38e4a79ce4918c1ffc2e59")
METHOD_KIND = "independent_root_method_decision_for_exact_limited_use"
PRODUCER_KIND = "independent_root_ENV_producer_decision_for_exact_limited_use"
METHOD_VERSION = "structure-first-wall-fixed-method-acceptance-inner/1.1"
PRODUCER_VERSION = "structure-first-wall-fixed-env-producer-acceptance-inner/1.1"
EXPECTED_KEYS = frozenset((
    "scope", "use", "prior_code_runtime_source_witness_ref",
    "material_bindings", "limits", "root_method_decision_ref",
    "root_producer_decision_ref", "kernel_source", "producer_source",
    "producer_dependency_source_refs",
))
COMMON_KEYS = (
    "scope", "use", "prior_code_runtime_source_witness_ref",
    "material_bindings", "limits",
)
SUBJECTS = (
    ("M-EW-CORE-001", "external_wall_core_structure"),
    ("M-EW-EXTF-001", "external_wall_exterior_finish"),
    ("M-EW-INSL-001", "external_wall_insulation"),
    ("M-EW-INTF-001", "external_wall_interior_finish"),
)


class FirstWallInnerDataRefusal(ValueError):
    pass


class FirstWallInnerDataUnavailable(FirstWallInnerDataRefusal):
    pass


def _need(condition, reason):
    if not condition:
        raise FirstWallInnerDataRefusal(reason)


def _present(value, reason):
    if value is None:
        raise FirstWallInnerDataUnavailable(reason)
    return value


def _pairs(items):
    result = {}
    for key, value in items:
        _need(key not in result, "DUPLICATE_JSON_KEY")
        result[key] = value
    return result


def _json(raw, name):
    _present(raw, name + "_NOT_DELIVERED")
    _need(type(raw) is bytes and bool(raw), name + "_BUILTIN_NONEMPTY_BYTES")
    try:
        return json.loads(raw.decode("utf-8"), object_pairs_hook=_pairs,
            parse_constant=lambda value: (_ for _ in ()).throw(
                FirstWallInnerDataRefusal("NONFINITE_JSON")))
    except (UnicodeError, json.JSONDecodeError) as original:
        raise FirstWallInnerDataRefusal(name + "_STRICT_UTF8_JSON") from original


def _raw_ref(ref):
    _present(ref, "ORIGINAL_RAW_REF_NOT_DELIVERED")
    _need(type(ref) is dict and set(ref) == {"member_id", "bytes", "sha256"},
          "CLOSED_RAW_REF_THREE")
    _need(type(ref["member_id"]) is str and bool(ref["member_id"]) and
          type(ref["bytes"]) is int and ref["bytes"] > 0 and
          type(ref["sha256"]) is str and len(ref["sha256"]) == 64 and
          all(c in "0123456789abcdef" for c in ref["sha256"]),
          "EXACT_RAW_REF_TYPES")
    return ref


def _match_raw(ref, raw):
    _raw_ref(ref)
    _present(raw, "ORIGINAL_MEMBER_RAW_NOT_DELIVERED")
    _need(type(raw) is bytes and
          len(raw) == ref["bytes"] and
          hashlib.sha256(raw).hexdigest() == ref["sha256"],
          "FULL_ORIGINAL_MEMBER_RAW_DRIFT")


def _refs(value):
    if type(value) is dict:
        if set(value) == {"member_id", "bytes", "sha256"}:
            yield _raw_ref(value)
        else:
            for item in value.values():
                yield from _refs(item)
    elif type(value) is list:
        for item in value:
            yield from _refs(item)


def validate_first_wall_method_producer_inner_source_v2(*,
        method_raw, producer_raw, selected_inner_schema_raw,
        method_ref, producer_ref, expected_context, held_raws):
    """Observe exact closed DATA joins; no authentication or numeric effect.

    expected_context is private semantic DATA constructed by the owning
    protected verifier only after original signed17 authentication and exact
    profile/schema/packet/input and same-association checks. Those later raw refs
    are not fields of either inner record: profile may reference the inner pair,
    never the reverse. prior_code_runtime_source_witness_ref denotes separately
    accepted prior Code/runtime-only evidence; it must not inventory this pair
    or later profile/packet/input/association/envelope/acceptance DATA. Root
    decisions likewise precede issuance and cannot bind future inner hashes.
    The protected owning chain proves those facts; this pure validator cannot.
    Direct calls with perfectly matching DATA have no qualification effect.
    Fixed Module/Code/globals/frame and original custody replay remain required.
    """
    _present(expected_context, "INDEPENDENT_EXPECTED_CONTEXT_NOT_DELIVERED")
    _need(type(expected_context) is dict and set(expected_context) == EXPECTED_KEYS,
          "CLOSED_INDEPENDENT_EXPECTED_CONTEXT")
    for key in EXPECTED_KEYS:
        _present(expected_context[key], "EXPECTED_" + key.upper() + "_NOT_DELIVERED")
    _need(type(held_raws) is dict, "HELD_RAW_DATA_MAP_REQUIRED")
    schema = _json(selected_inner_schema_raw, "INNER_SCHEMA")
    _need((len(selected_inner_schema_raw),
          hashlib.sha256(selected_inner_schema_raw).hexdigest()) == INNER_SCHEMA_PIN,
          "FIXED_INNER_SCHEMA_SOURCE_DRIFT")
    method, producer = _json(method_raw, "METHOD"), _json(producer_raw, "PRODUCER")
    validator = Draft202012Validator(schema)
    try:
        validator.validate(method)
        validator.validate(producer)
    except Exception as original:
        # Preserve the actual validator first cause; do not manufacture success.
        raise FirstWallInnerDataRefusal("CLOSED_INNER_RECORD_GRAMMAR") from original
    _need(method["record_kind"] == METHOD_KIND and method["schema_version"] == METHOD_VERSION
          and producer["record_kind"] == PRODUCER_KIND and
          producer["schema_version"] == PRODUCER_VERSION,
          "METHOD_PRODUCER_KIND_NOT_INTERCHANGEABLE")
    _match_raw(method_ref, method_raw)
    _match_raw(producer_ref, producer_raw)
    _need(method_ref["member_id"] != producer_ref["member_id"],
          "METHOD_PRODUCER_DISTINCT_ORIGINAL_MEMBERS")
    _need(producer["method_acceptance_ref"] == method_ref,
          "PRODUCER_EXACT_METHOD_ACCEPTANCE_JOIN")
    _need(method["root_decision_ref"] == expected_context["root_method_decision_ref"]
          and producer["root_decision_ref"] == expected_context["root_producer_decision_ref"],
          "INDEPENDENT_ROOT_DECISION_JOIN")
    own_ids = {method_ref["member_id"], producer_ref["member_id"]}
    _need(all(record["root_decision_ref"]["member_id"] not in own_ids
              for record in (method, producer)),
          "ROOT_DECISION_NOT_SELF_OR_MUTUAL_ACCEPTANCE")
    _need(all(ref["member_id"] not in own_ids for ref in _refs(method)) and
          all(ref["member_id"] not in own_ids for ref in _refs({
              key: value for key, value in producer.items()
              if key != "method_acceptance_ref"})),
          "DIRECTED_PRIOR_REFERENCES_AND_PRODUCER_TO_METHOD_ONLY")
    for key in COMMON_KEYS:
        _need(method[key] == producer[key] == expected_context[key],
              "EXACT_ORIGINAL_ASSOCIATION_" + key.upper())
    _need(method["kernel_source"] == expected_context["kernel_source"] and
          producer["producer_source"] == expected_context["producer_source"] and
          producer["producer_dependency_source_refs"] ==
              expected_context["producer_dependency_source_refs"],
          "EXACT_SELECTED_CLEAN_SOURCE_CONTEXT")
    kernel = method["kernel_source"]
    _need((kernel["bytes"], kernel["sha256"]) == KERNEL_PIN,
          "FIXED_NATIVE_INTENSITY_KERNEL_SOURCE")
    for source in (kernel, producer["producer_source"]):
        _need(source["raw_ref"]["bytes"] == source["bytes"] and
              source["raw_ref"]["sha256"] == source["sha256"],
              "SOURCE_RAW_REF_PREIMAGE_JOIN")
    rows = method["material_bindings"]
    _need(tuple((r["object_identity"]["permanent_object_id"], r["canonical_slot_id"])
                for r in rows) == SUBJECTS,
          "EXACT_FOUR_SOURCE_BASIS_ORDER_SCOPE")
    _need(len({r["slot_instance_id"] for r in rows}) == 4 and
          len({r["native_material_unique_id"] for r in rows}) == 4,
          "ORIGINAL_MATERIAL_QUANTITY_MAPPING_NO_DUPLICATE")
    refs = list(_refs(method)) + list(_refs(producer)) + [method_ref, producer_ref]
    by_id = {}
    for ref in refs:
        previous = by_id.get(ref["member_id"])
        _need(previous is None or previous == ref, "CONFLICTING_MEMBER_REFERENCE")
        by_id[ref["member_id"]] = ref
    _need(set(held_raws) == set(by_id), "EXACT_CLOSED_HELD_INNER_RAW_SET")
    for member_id, ref in by_id.items():
        _match_raw(ref, held_raws.get(member_id))
    _need(held_raws[method_ref["member_id"]] is method_raw and
          held_raws[producer_ref["member_id"]] is producer_raw,
          "SAME_ORIGINAL_INNER_RAW_OBJECTS")
    return MappingProxyType({
        "observation": "CLOSED_INNER_DATA_JOINS_OBSERVED_ONLY",
        "method_raw": method_raw, "producer_raw": producer_raw,
        "method_ref": method_ref, "producer_ref": producer_ref,
        "schema_raw": selected_inner_schema_raw,
        "authentication_performed": False,
        "Root_decision_issued": False,
        "method_or_ENV_producer_qualified_by_this_return": False,
        "numeric_effect": False,
    })
