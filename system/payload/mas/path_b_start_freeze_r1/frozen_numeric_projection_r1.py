"""Pure MAS numeric display projection over an unchanged saved Path B freeze.

This is a proposed MAS adapter shape, NOT an existing owner/Structure contract
or an authority resolver. The caller supplies normal owner-read views and
immutable, owner-authenticated qualification projections. Their provenance is
retained and their bytes/bindings are checked here; a hash alone authenticates no
owner. The caller's owning seam must authenticate the cited source decisions.

``record`` means {reference: {record_id, bytes, sha256}, raw: bytes}. A
qualification record contains the fields used by ``_qualification`` below.
``use_scope`` is a resolved projection of the ACTUAL accepted scope, including
its exact source reference/pointer, original scope, and excluded_uses. It is not
a request for another approval. An unresolved restriction is never an empty
list. In particular the unchanged G28 no-sum/range/comparison scope cannot be
expanded by this module. No current_component_display_sum owner key is needed.

The additive record is a MAS-owned declaration of the exact four contribution
ledgers, not a new sealed ENV result or generic comparability approval. Source
LCIA methods and actual C subsets remain individual facts; only the accepted
computational kernel, actual native inputs and 50-year project scenario must
join. D remains separately reported. A partial pool produces no endpoints or
component sum. Numeric position makes no ranking, compliance, recommendation,
functional comparability, common-LCIA-equivalence or feasible-optimum claim.

No I/O, Store construction, owner invocation, ENV calculation, freeze write,
Host action or R7 inventory lookup occurs. This file is Source; integrating it
and authenticating real owner records at the normal seam are separate work.
"""
from __future__ import annotations

import copy
from decimal import Decimal, InvalidOperation
from fractions import Fraction
import hashlib
import json
import re

from .scientific_input_reuse import compare_scalar_consumption

SCHEMA = "mas-frozen-numeric-display-projection/1.0-source"
QUALIFICATION_SCHEMA = "mas-frozen-numeric-qualification-projection/1.0-source"
ADDITIVE_SCHEMA = "mas-frozen-numeric-additive-declaration/1.0-source"
ROLES = ("CORE", "EXTF", "INSL", "INTF")
COMPONENTS = ("foundation", "external_wall", "internal_wall", "floor", "roof", "window")
PALETTE = ("#8fbd51", "#f2e529", "#c95750")
GREY = "#8a8a8a"
METHOD_FIELDS = ("method_id", "method_version", "method_sha256", "acceptance_record_sha256")
SCOPE_FIELDS = ("mode_id", "case_id", "component_id", "mode_session_id", "path_id")
REFERENCE_FIELDS = frozenset(("mode_id", "preparation_id", "input_sha256", "result_id",
                              "result_sha256", "ENV_result_sha256"))
EFFECTS = {"Store_called": False, "Store_written": False, "ENV_called": False,
           "ECO_called": False, "Host_called": False, "Start_B_started": False,
           "LLM_called": False, "scientific_admission_created": False,
           "formal_search_enabled": False, "source_projection_only": True}
_HASH = re.compile(r"[a-f0-9]{64}\Z")
_NUMBER = re.compile(r"-?(?:0|[1-9][0-9]*)(?:\.[0-9]+)?(?:[eE][+-]?[0-9]+)?\Z")


class _Number(str):
    """Original JSON number token, used only for original ENV byte hashing."""


def _need(value, reason):
    if not value:
        raise ValueError(reason)


def _text(value):
    return type(value) is str and bool(value)


def _hash(value):
    return _text(value) and bool(_HASH.fullmatch(value))


def _sha(raw):
    return hashlib.sha256(raw).hexdigest()


def _canonical(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False,
                      separators=(",", ":"), allow_nan=False).encode("utf-8")


def _original_json(value):
    if isinstance(value, _Number):
        return str(value)
    if type(value) is list:
        return "[" + ",".join(_original_json(x) for x in value) + "]"
    if type(value) is dict:
        return "{" + ",".join(_original_json(k) + ":" + _original_json(value[k])
                               for k in sorted(value)) + "}"
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"), allow_nan=False)


def _document(raw, *, original=False):
    def pairs(items):
        result = {}
        for key, value in items:
            _need(key not in result, "DUPLICATE_JSON_KEY:" + key)
            result[key] = value
        return result
    def invalid(_):
        raise ValueError("NONFINITE_JSON_TOKEN")
    return json.loads(raw, object_pairs_hook=pairs, parse_constant=invalid,
                      **({"parse_int": _Number, "parse_float": _Number} if original else {}))


def _same_original(original, plain):
    return _original_json(original).encode("utf-8") == _canonical(plain)


def _fixture_marker(value):
    if type(value) is dict:
        return value.get("fixture_only") is True or value.get("owner_qualification") == "VERIFY_SYNTHETIC_ONLY" or any(
            _fixture_marker(v) for v in value.values())
    return type(value) is list and any(_fixture_marker(v) for v in value)


def _decimal(value):
    _need(type(value) in (str, _Number) and len(value) <= 1024 and
          _NUMBER.fullmatch(value), "EXACT_NUMERIC_LEXEME_REQUIRED")
    try:
        result = Decimal(value)
    except InvalidOperation as failure:
        raise ValueError("EXACT_NUMERIC_LEXEME_REQUIRED") from failure
    _need(result.is_finite() and abs(result.as_tuple().exponent) <= 2048,
          "FINITE_BOUNDED_NUMERIC_LEXEME_REQUIRED")
    return result


def _exact_sum(values, *, halve=False):
    """Integer-scaled display arithmetic, independent of Decimal context."""
    parts = [_decimal(x).as_tuple() for x in values]
    exponent = min(x.exponent for x in parts)
    total = sum((-1 if x.sign else 1) * int("".join(map(str, x.digits))) *
                10 ** (x.exponent - exponent) for x in parts)
    if halve:
        if total % 2:
            total *= 10
            exponent -= 1
        total //= 2
    sign = "-" if total < 0 else ""
    digits = str(abs(total))
    if exponent >= 0:
        answer = sign + digits + "0" * exponent
    else:
        digits = digits.zfill(-exponent + 1)
        answer = sign + digits[:exponent] + "." + digits[exponent:]
        answer = answer.rstrip("0").rstrip(".")
    return "0" if total == 0 else answer


def _map(value, low, high, count=None):
    v, l, h = map(_decimal, (value, low, high))
    _need(l <= h, "RANGE_REVERSED")
    result = {"value_lexeme": value, "low_lexeme": low,
              "midpoint_lexeme": _exact_sum((low, high), halve=True),
              "high_lexeme": high, "unit": "kgCO2eq", "palette": list(PALETTE),
              "rounded_before_mapping": False, "clamped": False,
              "color": GREY, "position": None, "position_ratio": None,
              "outside": None, "difference_claim": False}
    if l == h:
        result.update(status="single_candidate" if count == 1 else "equal_range",
                      outside="outside_equal_range" if v != l else None,
                      layout_anchor="degenerate_point_center")
        return result
    ratio = (Fraction(v) - Fraction(l)) / (Fraction(h) - Fraction(l))
    result.update(position=float(ratio), position_ratio={"numerator": str(ratio.numerator),
                  "denominator": str(ratio.denominator)})
    if ratio < 0 or ratio > 1:
        result.update(status="out_of_range", outside="below" if ratio < 0 else "above")
        return result
    first = ratio <= Fraction(1, 2)
    offset = ratio * 2 if first else ratio * 2 - 1
    start, end = (PALETTE[0], PALETTE[1]) if first else (PALETTE[1], PALETTE[2])
    channels = []
    for index in (1, 3, 5):
        a, b = int(start[index:index + 2], 16), int(end[index:index + 2], 16)
        exact = Fraction(a) + (b - a) * offset
        rounded = (2 * exact.numerator + exact.denominator) // (2 * exact.denominator)
        channels.append(f"{rounded:02x}")
    result.update(status="mapped", color="#" + "".join(channels))
    return result


def _pin(value):
    _need(type(value) is dict and set(value) == {"record_id", "bytes", "sha256"} and
          _text(value["record_id"]) and type(value["bytes"]) is int and
          value["bytes"] > 0 and _hash(value["sha256"]), "IMMUTABLE_RECORD_PIN_REQUIRED")
    return value


def _record(value):
    _need(type(value) is dict and set(value) == {"reference", "raw"} and
          type(value["raw"]) is bytes, "IMMUTABLE_RECORD_BYTES_REQUIRED")
    pin = _pin(value["reference"])
    _need(len(value["raw"]) == pin["bytes"] and _sha(value["raw"]) == pin["sha256"],
          "IMMUTABLE_RECORD_RAW_HASH_MISMATCH")
    parsed = _document(value["raw"])
    _need(type(parsed) is dict, "IMMUTABLE_RECORD_OBJECT_REQUIRED")
    return parsed, copy.deepcopy(pin)


def _reference(value):
    _need(type(value) is dict and set(value) == REFERENCE_FIELDS and
          value["mode_id"] == "material_mode" and _text(value["result_id"]) and
          all(_hash(value[k]) for k in ("input_sha256", "result_sha256", "ENV_result_sha256")) and
          value["preparation_id"] == "ENV_PREPARATION_" + value["input_sha256"],
          "EXACT_OWNER_RESULT_REFERENCE_REQUIRED")
    return _canonical(value).decode("utf-8")


def _scope(inputs):
    return {key: inputs[key] for key in SCOPE_FIELDS}


def freeze_binding(frozen_read_packet):
    """Three immutable join keys; this helper neither reads nor saves Store."""
    return {key: frozen_read_packet[key] for key in
            ("freeze_id", "input_sha256", "saved_record_sha256")}


def actual_input_binding(inputs, slot):
    """Unchanged native/project vector; candidate source parameters stay separate."""
    return {**_scope(inputs), "snapshot": copy.deepcopy(inputs["snapshot"]),
            "role": slot["role"], "slot_instance_id": slot["slot_instance_id"],
            "canonical_slot_id": slot["canonical_slot_id"],
            "material_identity": copy.deepcopy(slot["material_identity"]),
            "source_quantity": copy.deepcopy(slot["source_quantity"]),
            "effective_parameters": copy.deepcopy(slot["effective_parameters"]),
            "user_project": copy.deepcopy(inputs["user_project"]),
            "scenario": copy.deepcopy(inputs["scenario"]),
            "project_use": copy.deepcopy(slot["project_use"])}


def _proof_member(proof_record, packet, role, member_record_id, reference):
    proof, pin = _record(proof_record)
    _need(proof.get("schema_version") == "mas-path-b-scientific-input-reuse-inspection/1.0" and
          proof.get("input_sha256") == packet["input_sha256"], "EXACT_FROZEN_SCIENTIFIC_PROOF_REQUIRED")
    members = proof.get("members", [])
    hits = [(index, member) for index, member in enumerate(members) if member.get("role") == role and
            member.get("member_record_id") == member_record_id and member.get("original_result_reference") == reference]
    _need(len(hits) == 1, "EXACT_SCIENTIFIC_PROOF_MEMBER_AND_RESULT_REQUIRED")
    index, member = hits[0]
    _need(member.get("input_sha256") == packet["input_sha256"] and
          member.get("scientific_status") == "kernel_operands_and_event_rules_equal" and
          member.get("scientific_differences") == [], "SCIENTIFIC_MEMBER_OPERANDS_OR_RULES_DIFFER")
    return member, pin, "/members/" + str(index)


def reuse_binding_subject(frozen_read_packet, *, scientific_proof, role,
                          member_record_id, original_result_raw):
    """Shape evidence bindings for an owning qualification; issue no decision.

    The original administrative fields are read from the supplied original
    bytes. The entire per-member comparison is bound by its immutable proof
    pointer, including BOTH consumed operand vectors. No ID equality, caller
    boolean or changed old result substitutes for this explicit bridge.
    """
    original = _document(original_result_raw)
    facts = original["facts"]
    env, context = facts["ENV_result"], facts["ENV_result"]["objects"][0]["input_context"]
    reference = {"mode_id": original["scope"]["mode_id"],
        "preparation_id": "ENV_PREPARATION_" + original["input_sha256"],
        "input_sha256": original["input_sha256"], "result_id": original["result_id"],
        "result_sha256": _sha(original_result_raw), "ENV_result_sha256": facts["ENV_result_sha256"]}
    member, pin, pointer = _proof_member(scientific_proof, frozen_read_packet, role, member_record_id, reference)
    actual = frozen_read_packet["actual_inputs"]
    slot = next(s for s in actual["slots"] if s["role"] == role)
    return {"proof_reference": pin, "member_json_pointer": pointer,
        "quantity_consumption": copy.deepcopy(member["quantity_consumption"]),
        "factor_consumption": copy.deepcopy(member["factor_consumption"]),
        "scientific_vector": copy.deepcopy(member["scientific_vector"]),
        "original_administrative": {"calculation_scope": copy.deepcopy(original["scope"]),
            "snapshot_pin": copy.deepcopy(facts.get("snapshot_binding", {}).get("original_bim_ref")),
            "snapshot_id": context.get("snapshot_id"), "project_context_id": context.get("project_context_id"),
            "scenario_id": context.get("scenario_id"),
            "selected_slot_instance_ids": copy.deepcopy(facts.get("original_instance_selection", {}).get("selected_slot_instance_ids")),
            "human_context_ref": copy.deepcopy(context.get("retained_lifecycle_context_ref", context.get("project_context_ref")))},
        "current_administrative": {"consuming_scope": _scope(actual), "snapshot_pin": copy.deepcopy(actual["snapshot"]["pin"]),
            "snapshot_id": "sha256:" + actual["snapshot"]["pin"]["sha256"],
            "project_context_id": actual["user_project"]["context_id"], "scenario_id": actual["scenario"]["scenario_id"],
            "selected_slot_instance_ids": [slot["slot_instance_id"]],
            "human_context_pin": copy.deepcopy(actual["scenario"]["human_context_pin"])}}


def _freeze(packet, fixture):
    _need(type(packet) is dict and packet.get("schema_version") ==
          "mas-path-b-actual-input-freeze-read/1.0", "SAVED_FREEZE_READ_REQUIRED")
    owner = packet.get("owner_acceptance", {})
    _need(packet.get("fixture_only") is fixture and owner.get("fixture_only") is fixture and
          owner.get("accepted_saved_by_original_owner") is True,
          "ORIGINAL_SAVED_OWNER_ACCEPTANCE_REQUIRED_OR_FIXTURE_MISMATCH")
    inputs = packet.get("actual_inputs")
    _need(type(inputs) is dict and inputs.get("schema_version") == "mas-path-b-actual-inputs/1.0" and
          inputs.get("mode_id") == "material_mode" and inputs.get("path_id") == "Path_B" and
          inputs.get("formal_search_runtime_enabled") is False, "CLOSED_ACTUAL_INPUT_MODE_REQUIRED")
    binding = freeze_binding(packet)
    _need(all(_hash(v) for v in binding.values()) and binding["freeze_id"] == binding["input_sha256"] ==
          _sha(_canonical(inputs)), "FROZEN_INPUT_HASH_MISMATCH")
    raw = packet.get("original_saved_raw_utf8")
    _need(_text(raw) and _sha(raw.encode("utf-8")) == binding["saved_record_sha256"] and
          _document(raw).get("actual_inputs") == inputs, "ORIGINAL_SAVED_RECORD_HASH_OR_INPUT_MISMATCH")
    slots = inputs.get("slots")
    _need(type(slots) is list and len(slots) == 4 and {s.get("role") for s in slots} == set(ROLES) and
          len({s.get("slot_instance_id") for s in slots}) == 4, "FOUR_DISTINCT_FROZEN_SLOTS_REQUIRED")
    _need(str(inputs["scenario"]["study_period_years"]) == "50", "FROZEN_50_YEAR_SCENARIO_REQUIRED")
    effects = packet.get("effects", {})
    _need(type(effects) is dict and all(type(effects.get(k, v)) is type(v) and effects.get(k, v) == v for k, v in EFFECTS.items()
          if k != "source_projection_only"), "READ_ONLY_FREEZE_PACKET_REQUIRED")
    _need(fixture or not _fixture_marker(inputs), "FIXTURE_FROZEN_INPUTS_CANNOT_BE_PROMOTED")
    for slot in slots:
        _decimal(slot["source_quantity"]["value_lexeme"])
        _need(_text(slot["source_quantity"]["unit"]), "FROZEN_NATIVE_QUANTITY_UNIT_REQUIRED")
    return inputs


def _qualification(record, packet, slots, proof_record, fixture):
    value, pin = _record(record)
    _need(value.get("schema_version") == QUALIFICATION_SCHEMA and value.get("fixture_only") is fixture and
          value.get("status") == ("fixture_qualified" if fixture else "qualified"),
          "CURRENT_INPUT_QUALIFICATION_PROJECTION_REQUIRED")
    _need(value.get("freeze_binding") == freeze_binding(packet), "QUALIFICATION_FREEZE_TRIPLE_MISMATCH")
    role = value.get("role")
    _need(role in slots, "QUALIFICATION_UNKNOWN_FROZEN_SLOT")
    slot = slots[role]
    _need(value.get("slot_instance_id") == slot["slot_instance_id"] and
          value.get("scope") == _scope(packet["actual_inputs"]) and
          value.get("actual_input_binding") == actual_input_binding(packet["actual_inputs"], slot),
          "QUALIFICATION_EXACT_FROZEN_NATIVE_PROJECT_BINDING_MISMATCH")
    _need(value.get("method_binding") == {k: slot["method_binding"][k] for k in METHOD_FIELDS},
          "QUALIFICATION_EXACT_KERNEL_BINDING_MISMATCH")
    purposes = value.get("purposes")
    _need(type(purposes) is list and purposes and len(purposes) == len(set(purposes)) and
          set(purposes) <= {"current", "candidate", "previous"}, "EXPLICIT_RESULT_PURPOSE_REQUIRED")
    source = value.get("source_binding")
    _need(type(source) is dict and source.get("member_record_id") == value.get("member_record_id"),
          "QUALIFICATION_EXACT_MEMBER_SOURCE_REQUIRED")
    if "current" in purposes:
        _need(source == slot["source_binding"], "CURRENT_SOURCE_NOT_FROZEN_CURRENT_SOURCE")
    if "candidate" in purposes:
        members = slot["selected_package"]["members"]
        hits = [m for m in members if m["member_record_id"] == value["member_record_id"]]
        _need(len(hits) == 1 and source == hits[0]["source_binding"],
              "CANDIDATE_OUTSIDE_EXPLICIT_FROZEN_PACKAGE_OR_SOURCE_MISMATCH")
    use = value.get("use_scope")
    _need(type(use) is dict and use.get("status") == "resolved" and
          type(use.get("excluded_uses")) is list and all(_text(x) for x in use["excluded_uses"]) and
          "original_scope" in use and use["original_scope"] is not None and
          _text(use.get("source_json_pointer")) and use["source_json_pointer"].startswith("/"),
          "ACTUAL_OWNER_USE_SCOPE_AND_RESTRICTIONS_REQUIRED")
    _pin(use.get("source_reference"))
    key = _reference(value.get("reference"))
    member, proof_pin, pointer = _proof_member(proof_record, packet, role, value["member_record_id"], value["reference"])
    _need(member.get("fixture_only") is fixture and member["scientific_vector"]["source_binding"] == source and
          member.get("contract_evidence", {}).get("method_binding") == value["method_binding"],
          "SCIENTIFIC_PROOF_SOURCE_KERNEL_OR_FIXTURE_MISMATCH")
    reuse = value.get("scientific_reuse")
    _need(type(reuse) is dict and reuse.get("proof_reference") == proof_pin and
          reuse.get("member_json_pointer") == pointer and
          reuse.get("quantity_consumption") == member["quantity_consumption"] and
          reuse.get("factor_consumption") == member["factor_consumption"] and
          reuse.get("scientific_vector") == member["scientific_vector"],
          "QUALIFICATION_FULL_SCIENTIFIC_MEMBER_CONSUMPTION_BINDING_REQUIRED")
    value["qualification_reference"] = pin
    value["scientific_proof_member"] = member
    return key, value


def _module(value, label):
    _need(type(value) is dict and value.get("unit") == "kgCO2eq", label + "_UNIT_REQUIRED")
    status, number = value.get("status"), value.get("value")
    if status == "available":
        _need(isinstance(number, _Number), label + "_ORIGINAL_NUMBER_TOKEN_REQUIRED")
        _decimal(number)
        return {"status": status, "value_lexeme": str(number), "unit": "kgCO2eq"}
    _need(status in ("unknown", "not_declared", "not_assessed", "unavailable", "not_selected_source_resolved")
          and number is None, label + "_TYPED_ABSENCE_REQUIRED")
    return {"status": status, "value_lexeme": None, "unit": "kgCO2eq"}


def _native_owner_view(value, original, raw, reference, fixture):
    """Project the genuine Source80 original report, retaining its read ledger.

    This distinct protocol is the normal Python entry's carrier/raw/ledger/
    read_admission return. It has no invented current_display_allowed boolean;
    its normal owner admission supplies that fact. It is not an alternate
    identity alias and does not discover or call an owner.
    """
    _need(value.get("reference") == reference and value.get("consuming_path") == "path_b" and
          value.get("original_result_raw") == raw.decode("utf-8") and all(value.get(k) is False for k in
          ("ENV_called", "preparation_created", "job_created", "result_sealed")),
          "NATIVE_ORIGINAL_OWNER_REPORT_BYTES_PATH_OR_EFFECT_MISMATCH")
    scope = original["scope"]
    ledger, admission = value.get("original_readback_ledger", {}), value.get("read_admission", {})
    pin = ledger.get("original_parent_raw_pin", {})
    _need(ledger.get("result_id") == reference["result_id"] and ledger.get("input_sha256") == reference["input_sha256"] and
          ledger.get("scope5") == scope and pin.get("bytes") == len(raw) and pin.get("sha256") == reference["result_sha256"],
          "NATIVE_ORIGINAL_OWNER_READBACK_LEDGER_MISMATCH")
    _need(admission.get("reference") == reference and admission.get("scope") == scope and
          admission.get("status") in ("current_accepted", "history_only") and
          (fixture or admission.get("schema_version") in ("mas-env-read-admission/1.0-source-candidate",
                                                         "mas-env-read-admission/1.3-source-candidate")),
          "NATIVE_ORIGINAL_OWNER_ADMISSION_SCOPE_REQUIRED")
    carrier = value.get("carrier", {}).get("result", {})
    _need(carrier.get("result_id") == reference["result_id"] and carrier.get("input_sha256") == reference["input_sha256"] and
          carrier.get("scope") == scope, "NATIVE_ORIGINAL_OWNER_CARRIER_REFERENCE_MISMATCH")
    objects = original["facts"]["ENV_result"]["objects"]
    rows = [{"object_id": obj["object_id"], "identity": _document(raw)["facts"]["ENV_result"]["objects"][index]["identity"],
             "value_lexeme": str(obj["cumulative_excluding_D"]["value"]), "unit": obj["cumulative_excluding_D"]["unit"],
             "selected_C_modules": obj["selected_C_modules"], "module_scope": obj["included_modules"],
             "computational_method_binding": admission["owner_execution"]["method_binding"],
             "source_method_id": obj["input_context"]["method_id"]} for index, obj in enumerate(objects)]
    return {"fixture_only": fixture, "status": "FIXTURE_HISTORY_READ_ONLY" if fixture else "OWNER_RESULT_REFERENCE_VIEW",
            "reference": reference, "scope": scope, "original_result_sha256": reference["result_sha256"],
            "owner_execution": admission["owner_execution"], "read_admission": admission,
            "current_display_allowed": admission["status"] == "current_accepted", "rows": rows,
            "native_original_readback_ledger": copy.deepcopy(ledger)}


def _report(report, qual, packet, proof_record, fixture, *, previous=False):
    """Join an already normal-read owner view with its original result bytes."""
    _need(type(report) is dict and set(report) == {"reference", "original_result_raw", "owner_read"},
          "NORMAL_OWNER_READ_AND_ORIGINAL_RESULT_REQUIRED")
    ref = report["reference"]
    _need(ref == qual["reference"], "OWNER_REPORT_QUALIFICATION_REFERENCE_MISMATCH")
    raw = report["original_result_raw"]
    _need(type(raw) is bytes and _sha(raw) == ref["result_sha256"], "ORIGINAL_RESULT_BYTE_HASH_MISMATCH")
    original = _document(raw, original=True)
    _need(fixture or not _fixture_marker(original), "FIXTURE_ORIGINAL_RESULT_CANNOT_BE_PROMOTED")
    view, read_pin = _record(report["owner_read"])
    if "carrier" in view and "original_readback_ledger" in view:
        view = _native_owner_view(view, original, raw, ref, fixture)
    reuse = reuse_binding_subject(packet, scientific_proof=proof_record, role=qual["role"],
        member_record_id=qual["member_record_id"], original_result_raw=raw)
    _need(qual["scientific_reuse"] == reuse, "QUALIFICATION_ORIGINAL_CURRENT_ADMINISTRATIVE_MAPPING_MISMATCH")
    original_scope = reuse["original_administrative"]["calculation_scope"]
    _need(all(original_scope.get(k) == qual["scope"].get(k) for k in SCOPE_FIELDS if k != "path_id") and
          original_scope.get("path_id") in ("Path_A", "Path_B") and qual["scope"].get("path_id") == "Path_B",
          "EXACT_CALCULATION_AND_CONSUMING_SCOPE_BRIDGE_REQUIRED")
    _need(view.get("fixture_only") is fixture and view.get("status") ==
          ("FIXTURE_HISTORY_READ_ONLY" if fixture else "OWNER_RESULT_REFERENCE_VIEW") and
          view.get("reference") == ref and view.get("scope") == original_scope and
          view.get("original_result_sha256") == ref["result_sha256"], "NORMAL_OWNER_READ_EXACT_REFERENCE_REQUIRED")
    if not fixture and not previous:
        _need(view.get("current_display_allowed") is True and
              view.get("read_admission", {}).get("status") == "current_accepted",
              "NORMAL_CURRENT_OWNER_READ_REQUIRED")
    facts = original.get("facts", {})
    env = facts.get("ENV_result")
    _need(original.get("sealed") is True and original.get("result_id") == ref["result_id"] and
          original.get("input_sha256") == ref["input_sha256"] and original.get("scope") == original_scope and
          type(env) is dict and _sha(_original_json(env).encode("utf-8")) == ref["ENV_result_sha256"] ==
          facts.get("ENV_result_sha256"), "ORIGINAL_SEALED_RESULT_OR_ENV_HASH_MISMATCH")
    _need(_same_original(facts.get("owner_execution"), view.get("owner_execution")), "NORMAL_READ_ORIGINAL_EXECUTION_MISMATCH")
    execution = view["owner_execution"]
    _need(execution.get("method_binding") == qual["method_binding"] and
          execution.get("scope") == original_scope and execution.get("result_id") == ref["result_id"] and
          execution.get("input_sha256") == ref["input_sha256"] and
          execution.get("ENV_result_sha256") == ref["ENV_result_sha256"], "ORIGINAL_OWNER_KERNEL_SCOPE_MISMATCH")
    objects, rows = env.get("objects"), view.get("rows")
    _need(type(objects) is list and len(objects) == 1 and type(rows) is list and len(rows) == 1,
          "ONE_ORIGINAL_WALL_MATERIAL_RESULT_REQUIRED")
    obj, row = objects[0], rows[0]
    slot = next(s for s in packet["actual_inputs"]["slots"] if s["role"] == qual["role"])
    identity, qsource = obj.get("identity", {}), slot["source_quantity"]
    _need(all(identity.get(k) == slot["material_identity"][k] for k in
              ("document_id", "element_id", "material_id", "record_grain")), "ORIGINAL_NATIVE_SLOT_IDENTITY_MISMATCH")
    input_obj, context = obj.get("input_object", {}), obj.get("input_context", {})
    quantity = input_obj.get("quantity_reconciliation", {}).get("source_quantity", {})
    consumption = compare_scalar_consumption(str(quantity.get("value")), qsource["value_lexeme"], positive=True)
    member = qual["scientific_proof_member"]
    _need(quantity.get("unit") == qsource["unit"] and consumption["binary64_consumption_equal"] is True and
          consumption == member["quantity_consumption"], "EXACT_KERNEL_QUANTITY_CONSUMPTION_MISMATCH")
    vector = member["scientific_vector"]
    reconciliation = input_obj["quantity_reconciliation"]
    _need(reconciliation.get("conversion_route") == vector["conversion_route"] == "identity" and
          _same_original(reconciliation.get("parameters"), vector["effective_conversion_parameters"]) and
          reconciliation.get("converted_quantity", {}).get("unit") == "m3" and
          reconciliation.get("declared_reference_flow", {}).get("unit") == "m3" and
          compare_scalar_consumption(str(reconciliation["converted_quantity"]["value"]),
              qsource["value_lexeme"], positive=True)["binary64_consumption_equal"] and
          compare_scalar_consumption(str(reconciliation["declared_reference_flow"]["value"]), "1", positive=True)[
              "binary64_consumption_equal"], "EXACT_NATIVE_QUANTITY_CONVERSION_VECTOR_MISMATCH")
    scenario = packet["actual_inputs"]["scenario"]
    _need(str(context.get("study_period_years")) == str(vector["study_period_years"]) == "50" and
          vector["study_period_years"] == scenario["study_period_years"] and
          vector["initial_year"] == scenario["material_in_service_start_year"] == 0 and
          scenario["construction_scenario"] == "prospective_new_build" and
          context.get("initial_state") == "new_build_entering_service_at_year_0" and
          context.get("end_of_study_scenario") == vector["original_terminal_rule"],
          "ORIGINAL_CONSUMED_50_YEAR_INITIAL_OR_TERMINAL_SCENARIO_MISMATCH")
    _need(all(context.get(k) == v for k, v in vector["event_rules"].items()), "EXACT_CONSUMED_EVENT_RULES_MISMATCH")
    life = input_obj.get("replacement_schedule", {}).get("service_life", {})
    _need(all(_same_original(life.get(k), vector["service_life"].get(k)) for k in
              ("value_kind", "exact_years", "minimum_years")) and
          _same_original([event["year"] for event in input_obj.get("replacement_schedule", {}).get("events", [])],
                         vector["replacement_event_years"]), "EXACT_CONSUMED_LIFE_OR_EVENT_YEARS_MISMATCH")
    source = qual["source_binding"]
    factors = input_obj.get("factors", {})
    a13 = factors.get("A1-A3", {})
    _need(a13.get("source_ref") == {k: source[k] for k in
          ("release_id", "member_record_id", "member_sha256")}, "ORIGINAL_RELEASE_MEMBER_BINDING_MISMATCH")
    profile = a13.get("native_source_binding", {}).get("profile_ref", {})
    _need(profile.get("sha256") == source["source_profile_pin"]["sha256"] and
          str(profile.get("bytes")) == str(source["source_profile_pin"]["bytes"]),
          "ORIGINAL_SOURCE_PROFILE_BINDING_MISMATCH")
    selected = source["selected_C_modules"]
    _need(selected in (["C3"], ["C4"], ["C3", "C4"]) and obj.get("selected_C_modules") == selected ==
          input_obj.get("selected_C_modules") and obj.get("included_modules") == ["A1-A3", "B4", *selected],
          "ORIGINAL_ACTUAL_SELECTED_C_SUBSET_MISMATCH")
    _need(context.get("method_id") == vector["source_method_marker"], "ORIGINAL_SOURCE_METHOD_MARKER_MISMATCH")
    for module in ("A1-A3", *selected):
        factor = factors.get(module, {})
        proof_factor = member["factor_consumption"].get(module, {})
        computed = compare_scalar_consumption(str(factor.get("value")),
            proof_factor.get("current", {}).get("value_lexeme"))
        _need(computed["binary64_consumption_equal"] is True and computed == proof_factor and
              factor.get("status") == "available" and factor.get("indicator") == "GWP-total" and
              factor.get("unit") == "kgCO2eq" and factor.get("raw_unit") == "kgCO2eq/m3" and
              factor.get("source_module") == module, "EXACT_CONSUMED_SOURCE_FACTOR_VECTOR_MISMATCH")
        module_native = factor.get("native_source_binding", {})
        module_profile = module_native.get("profile_ref", {})
        _need(factor.get("source_ref") == {k: source[k] for k in
              ("release_id", "member_record_id", "member_sha256")} and
              module_profile.get("sha256") == source["source_profile_pin"]["sha256"] and
              str(module_profile.get("bytes")) == str(source["source_profile_pin"]["bytes"]),
              "EXACT_SELECTED_MODULE_SOURCE_AND_PROFILE_MISMATCH")
    for declaration in source["source_scenario_refs"]:
        module = declaration["module"]
        if module in ("A1-A3", *selected):
            found = factors.get(module, {}).get("native_source_binding", {}).get(
                "validated_native_factor", {}).get("source_ref", {}).get("scenario")
            _need(_same_original(found, declaration["scenario"]), "ORIGINAL_SOURCE_MODULE_SCENARIO_MISMATCH")
    cumulative = _module(obj.get("cumulative_excluding_D"), "CUMULATIVE")
    _need(cumulative["status"] == "available", "ACCEPTED_CUMULATIVE_UNAVAILABLE")
    modules = {name: _module(obj.get("module_totals", {}).get(name), name) for name in
               ("A1-A3", "B4", "C3", "C4")}
    _need(all(modules[x]["status"] == "available" for x in obj["included_modules"]) and
          all(modules[x]["value_lexeme"] is None for x in ("C3", "C4") if x not in selected),
          "ORIGINAL_MODULE_COVERAGE_MISSING_OR_UNSELECTED_C_NOT_NULL")
    d = _module(obj.get("module_D"), "D")
    _need(obj["module_D"].get("included_in_cumulative") is False, "MODULE_D_MUST_REMAIN_SEPARATE")
    _need(row.get("object_id") == obj.get("object_id") and _same_original(identity, row.get("identity")) and
          row.get("value_lexeme") == cumulative["value_lexeme"] and row.get("unit") == "kgCO2eq" and
          row.get("selected_C_modules") == selected and row.get("module_scope") == obj["included_modules"] and
          row.get("computational_method_binding") == qual["method_binding"] and
          row.get("source_method_id") == context.get("method_id"), "NORMAL_READ_EXACT_VALUE_OR_SCOPE_MISMATCH")
    return {"role": qual["role"], "slot_instance_id": qual["slot_instance_id"],
            "member_record_id": qual["member_record_id"], "reference": copy.deepcopy(ref),
            "object_id": obj["object_id"], "value_lexeme": cumulative["value_lexeme"],
            "unit": "kgCO2eq", "study_period_years": "50", "selected_C_modules": copy.deepcopy(selected),
            "module_scope": copy.deepcopy(obj["included_modules"]), "module_values": modules,
            "module_D": {**d, "included_in_cumulative": False},
            "source_method_id": context.get("method_id"),
            "source_method_binding": copy.deepcopy(source.get("source_method_binding")),
            "source_binding": copy.deepcopy(source), "method_binding": copy.deepcopy(qual["method_binding"]),
            "source_parameters": copy.deepcopy(input_obj.get("parameters")),
            "terminal_coverage": copy.deepcopy(obj.get("terminal_coverage")),
            "use_scope": copy.deepcopy(qual["use_scope"]),
            "original_owner_claim_scope": copy.deepcopy(execution.get("claim_scope")),
            "original_project_use_conditions": copy.deepcopy(_document(raw)["facts"]["ENV_result"]["objects"][0][
                "input_context"].get("project_use_conditions")),
            "scientific_reuse": copy.deepcopy(qual["scientific_reuse"]),
            "qualification_reference": copy.deepcopy(qual["qualification_reference"]),
            "owner_read_reference": read_pin, "fixture_only": fixture}


def _null(reasons, fixture):
    return {"status": "unavailable", "V": None, "L": None, "H": None,
            "value_lexeme": None, "range": None, "color": GREY, "marker": None,
            "previous": None, "result_references": None, "additive_scope": None,
            "unit": "kgCO2eq", "study_period_years": "50", "fixture_only": fixture,
            "reasons": list(dict.fromkeys(reasons))}


def additive_subject(packet, slots):
    """MAS exact additive ledger. No arithmetic or owning decision is created."""
    return {"freeze_binding": freeze_binding(packet), "scope": _scope(packet["actual_inputs"]),
            "unit": "kgCO2eq", "study_period_years": "50", "Module_D_netted": False,
            "slots": [{"role": s["role"], "slot_instance_id": s["slot_instance_id"],
                       "current_reference": s["reference"], "current_value_lexeme": s["V"],
                       "current_qualification_reference": s["current"]["qualification_reference"],
                       "pool_identity": s["pool_identity"], "L": s["L"], "H": s["H"],
                       "lower_references": s["result_references"]["lower"],
                       "upper_references": s["result_references"]["upper"],
                       "pool_members": [{"member_record_id": m["member_record_id"],
                                         "reference": m["reference"], "value_lexeme": m["value_lexeme"],
                                         "qualification_reference": m["qualification_reference"],
                                         "selected_C_modules": m["selected_C_modules"],
                                         "source_method_binding": m["source_method_binding"]}
                                        for m in s["pool_members"]]} for s in slots]}


def _component(packet, slots, declaration, fixture):
    reasons = []
    complete = "fixture_complete" if fixture else "eligible_complete"
    if any(s["status"] != complete for s in slots):
        reasons.append("COMPLETE_CURRENT_VALUES_AND_ALL_FROZEN_POOL_ENDPOINTS_REQUIRED")
    if declaration is None:
        reasons.append("EXPLICIT_MAS_ADDITIVE_SCOPE_REQUIRED")
    if reasons:
        return _null(reasons, fixture)
    subjects = [s["current"] for s in slots] + [m for s in slots for m in s["pool_members"]]
    _need(not any("sum" in s["use_scope"]["excluded_uses"] for s in subjects),
          "EXACT_ACCEPTED_OWNER_SCOPE_EXCLUDES_SUM")
    methods = [s["current"]["method_binding"] for s in slots]
    _need(all(method == methods[0] for method in methods), "COMPONENT_SHARED_COMPUTATIONAL_KERNEL_MISMATCH")
    value, pin = _record(declaration)
    subject = additive_subject(packet, slots)
    _need(value.get("schema_version") == ADDITIVE_SCHEMA and value.get("fixture_only") is fixture and
          value.get("status") == "complete" and value.get("subject") == subject and
          type(value.get("limitations")) is list,
          "EXACT_MAS_ADDITIVE_SUBJECT_REQUIRED")
    v = _exact_sum([s["V"] for s in slots])
    low = _exact_sum([s["L"] for s in slots])
    high = _exact_sum([s["H"] for s in slots])
    domain = _map(v, low, high)
    refs = {"current": [s["reference"] for s in slots],
            "lower": [r for s in slots for r in s["result_references"]["lower"]],
            "upper": [r for s in slots for r in s["result_references"]["upper"]]}
    return {**_null([], fixture), **freeze_binding(packet), "status": complete,
            "V": v, "L": low, "H": high, "value_lexeme": v, "range": domain,
            "color": domain["color"], "marker": {"shape": "solid_triangle", **domain},
            "result_references": refs, "additive_scope": {"status": "complete", "subject": subject,
                "declaration_reference": pin, "limitations": copy.deepcopy(value["limitations"])},
            "owner_result": False, "sealed_ENV_result": False,
            "projection_kind": "four_actual_slots_numeric_display_sum",
            "theoretical_range": True, "feasible_optimum_claim": False,
            "Module_D_netted": False, "contributions": [copy.deepcopy(s["current"]) for s in slots]}


def _project(packet, owner_reports, qualifications, proof_record, declaration, previous, fixture):
    diagnostics = []
    result = {"schema_version": SCHEMA, "fixture_only": fixture, "status": "unavailable",
              "freeze_id": None, "input_sha256": None, "saved_record_sha256": None,
              "slots": [], "component": _null([], fixture), "diagnostics": diagnostics,
              "scientific_comparability_granted": False, "common_LCIA_equivalence_claim": False,
              "ranking_available": False, "optimization_available": False,
              "effects": copy.deepcopy(EFFECTS)}
    try:
        inputs = _freeze(packet, fixture)
        result.update(freeze_binding(packet))
        by_role = {s["role"]: s for s in inputs["slots"]}
        reports = {}
        for report in owner_reports:
            key = _reference(report.get("reference"))
            _need(key not in reports, "DUPLICATE_OWNER_RESULT_REFERENCE")
            reports[key] = report
        qualified = []
        for record in qualifications:
            try:
                key, qual = _qualification(record, packet, by_role, proof_record, fixture)
                _need(not any(q[0] == key and q[1]["role"] == qual["role"] for q in qualified),
                      "DUPLICATE_QUALIFIED_RESULT_FOR_SLOT")
                _need(key in reports, "QUALIFIED_ORIGINAL_OWNER_REPORT_MISSING")
                member = _report(reports[key], qual, packet, proof_record, fixture,
                                 previous=qual["purposes"] == ["previous"])
                qualified.append((key, qual, member))
            except (ValueError, KeyError, TypeError, UnicodeError) as failure:
                diagnostics.append({"status": "unavailable", "reason": str(failure)})
        for role in ROLES:
            slot = by_role[role]
            local = [q for q in qualified if q[1]["role"] == role]
            currents = [q for q in local if "current" in q[1]["purposes"]]
            projected = {**_null([], fixture), **freeze_binding(packet), "role": role,
                         "slot_instance_id": slot["slot_instance_id"], "current": None,
                         "reference": None, "pool_members": [], "pool_identity": None,
                         "pool_complete": False, "current_values_complete": False,
                         "candidate_bounds_complete": False, "previous_status": "not_supplied"}
            if len(currents) != 1:
                projected["reasons"] = ["EXACT_ONE_QUALIFIED_CURRENT_RESULT_REQUIRED"]
                result["slots"].append(projected)
                continue
            current = currents[0][2]
            projected.update(status="fixture_current_only" if fixture else "current_only",
                             V=current["value_lexeme"], value_lexeme=current["value_lexeme"],
                             current=copy.deepcopy(current), reference=copy.deepcopy(current["reference"]),
                             marker={"shape": "solid_triangle", "value_lexeme": current["value_lexeme"],
                                     "reference": copy.deepcopy(current["reference"]), "position": None},
                             current_values_complete=True)
            members = slot["selected_package"]["members"]
            ids = [m["member_record_id"] for m in members]
            selected = [q for q in local if "candidate" in q[1]["purposes"]]
            pool = []
            problems = []
            if not ids or len(ids) != len(set(ids)):
                problems.append("EXACT_EXPLICIT_FROZEN_PACKAGE_MEMBER_SET_REQUIRED")
            for member_id in ids:
                hits = [q[2] for q in selected if q[1]["member_record_id"] == member_id]
                if len(hits) != 1:
                    problems.append("QUALIFIED_SELECTED_MEMBER_RESULT_MISSING_OR_AMBIGUOUS:" + member_id)
                else:
                    pool.append(hits[0])
            if any(set(m["use_scope"]["excluded_uses"]) & {"range", "comparison"}
                   for m in [current, *pool]):
                problems.append("EXACT_ACCEPTED_OWNER_SCOPE_EXCLUDES_RANGE_OR_COMPARISON")
            if problems:
                projected["reasons"] = problems
                result["slots"].append(projected)
                continue
            low = min(pool, key=lambda m: _decimal(m["value_lexeme"]))["value_lexeme"]
            high = max(pool, key=lambda m: _decimal(m["value_lexeme"]))["value_lexeme"]
            domain = _map(current["value_lexeme"], low, high, len(pool))
            pool_identity = _sha(_canonical({"freeze_binding": freeze_binding(packet),
                "role": role, "slot_instance_id": slot["slot_instance_id"],
                "selected_package": slot["selected_package"], "members": pool}))
            bounds = {"current": copy.deepcopy(current["reference"]),
                      "lower": [copy.deepcopy(m["reference"]) for m in pool if _decimal(m["value_lexeme"]) == _decimal(low)],
                      "upper": [copy.deepcopy(m["reference"]) for m in pool if _decimal(m["value_lexeme"]) == _decimal(high)]}
            projected.update(status="fixture_complete" if fixture else "eligible_complete", L=low, H=high,
                range=domain, color=domain["color"], marker={"shape": "solid_triangle", "reference": current["reference"], **domain},
                pool_members=copy.deepcopy(pool), pool_identity=pool_identity, pool_complete=True,
                candidate_bounds_complete=True, result_references=bounds,
                additive_scope={"status": "complete", "kind": "slot_declared_numeric_position",
                                "qualification_references": [m["qualification_reference"] for m in [current, *pool]]})
            predecessors = [p for p in previous if type(p) is dict and p.get("role") == role]
            if predecessors:
                hits = [q[2] for q in local if "previous" in q[1]["purposes"] and len(predecessors) == 1 and
                        q[1]["reference"] == predecessors[0].get("reference")]
                if len(hits) == 1 and not set(hits[0]["use_scope"]["excluded_uses"]) & {"range", "comparison"}:
                    projected.update(previous={"shape": "hollow_triangle", "reference": hits[0]["reference"],
                        "qualification_reference": hits[0]["qualification_reference"],
                        **_map(hits[0]["value_lexeme"], low, high, len(pool))}, previous_status="explicit_qualified_reference")
                else:
                    projected["previous_status"] = "rejected_not_explicit_qualified_same_frozen_basis"
            result["slots"].append(projected)
        try:
            result["component"] = _component(packet, result["slots"], declaration, fixture)
        except (ValueError, KeyError, TypeError, UnicodeError) as failure:
            result["component"] = _null([str(failure)], fixture)
        result["status"] = result["component"]["status"]
    except (ValueError, KeyError, TypeError, UnicodeError) as failure:
        diagnostics.append({"status": "unavailable", "reason": str(failure)})
        result["component"] = _null([str(failure)], fixture)
    result["current_values_complete"] = len(result["slots"]) == 4 and all(
        s["current_values_complete"] for s in result["slots"])
    result["candidate_bounds_complete"] = len(result["slots"]) == 4 and all(
        s["candidate_bounds_complete"] for s in result["slots"])
    result["result_references"] = {"slots": copy.deepcopy(result["slots"])}
    result["components"] = [{"component_id": kind,
        **(copy.deepcopy(result["component"]) if kind == "external_wall" else _null(["NO_FROZEN_COMPONENT_INPUTS"], fixture)),
        "current_values_complete": result["current_values_complete"] if kind == "external_wall" else False,
        "candidate_bounds_complete": result["candidate_bounds_complete"] if kind == "external_wall" else False,
        "slots": copy.deepcopy(result["slots"]) if kind == "external_wall" else []}
        for kind in COMPONENTS]
    result["projection_sha256"] = _sha(_canonical(result))
    return result


def project_frozen_numeric(frozen_read_packet, *, owner_reports=(), qualifications=(), scientific_proof=None,
                           additive_scope=None, previous=()):
    """Production-shape pure adapter; authentic owner facts are caller-owned.

    ``owner_reports`` rows are {reference, original_result_raw: bytes,
    owner_read: record}; owner_read is the unchanged normal owner-read view.
    ``qualifications`` are immutable MAS-normalized projections of authenticated
    post-freeze owner decisions, never edits to frozen missing fields.
    ``scientific_proof`` is the immutable inspection record referenced by every
    qualified member. Qualification.scientific_reuse must bind the full subject
    returned by ``reuse_binding_subject``. Administrative Path/snapshot/context
    differences are covered there; scientific operands use exact binary64 joins.
    ``additive_scope`` is an immutable MAS additive declaration with exact
    ``additive_subject(packet, projected_slots)``. No new signature is required
    by this module. ``previous`` contains explicit {role, reference} selections;
    only separately qualified references can produce hollow triangles.
    """
    return _project(frozen_read_packet, owner_reports, qualifications, scientific_proof, additive_scope, previous, False)


def project_frozen_numeric_fixture(frozen_read_packet, *, owner_reports=(), qualifications=(), scientific_proof=None,
                                   additive_scope=None, previous=()):
    """Synthetic mechanism only. Every numeric row remains fixture_only=true."""
    return _project(frozen_read_packet, owner_reports, qualifications, scientific_proof, additive_scope, previous, True)


def _projection_record(value, label):
    raw = _canonical(value)
    return {"reference": {"record_id": label, "bytes": len(raw), "sha256": _sha(raw)}, "raw": raw}


def _current_owner_return(packet, owner_reports, proof_record, request_record, return_record, previous, fixture):
    """Adapt the actual narrow owner request/return shape without issuing it."""
    base = _project(packet, (), (), proof_record, None, (), fixture)
    try:
        actual = _freeze(packet, fixture)
        _need(return_record is not None, "CURRENT_FROZEN_OWNER_USE_AND_TERMINAL_BINDING_PENDING")
        request, request_pin = _record(request_record)
        returned, returned_pin = _record(return_record)
        _need(request.get("schema_version") == "mas-path-b-current-frozen-env-reuse-request/1.0" and
              returned.get("schema_version") == "mas-path-b-current-frozen-env-reuse-owner-return/1.0" and
              request.get("fixture_only") is fixture and returned.get("fixture_only") is fixture and
              returned.get("owner") == "multi_agent_system" and returned.get("record_id") == returned_pin["record_id"] and
              returned.get("request_sha256") == request_pin["sha256"], "EXACT_CURRENT_OWNER_REQUEST_RETURN_REQUIRED")
        _need(returned.get("binding") == request.get("binding") and all(
              request["binding"].get(k) == v for k, v in freeze_binding(packet).items()) and
              request["binding"].get("event_path_id") == "Path_B", "OWNER_RETURN_EXACT_FROZEN_TRIPLE_REQUIRED")
        calculation_scope = request["binding"]["original_store"]["scope"]
        _need(calculation_scope.get("path_id") in ("Path_A", "Path_B") and all(
              calculation_scope.get(k) == actual[k] for k in SCOPE_FIELDS if k != "path_id"),
              "OWNER_RETURN_CALCULATION_CONSUMPTION_SCOPE_BRIDGE_REQUIRED")
        _, proof_pin = _record(proof_record)
        requested_proof = request.get("scientific_input_proof_ref", {})
        _need(requested_proof.get("bytes") == proof_pin["bytes"] and requested_proof.get("sha256") == proof_pin["sha256"] and
              returned.get("scientific_input_proof_ref") == requested_proof,
              "OWNER_RETURN_EXACT_SCIENTIFIC_PROOF_PIN_REQUIRED")
        _need(returned.get("requested_increment") == request.get("requested_increment") and
              returned.get("originals_unchanged") is True and returned.get("execution_authorized") is False and
              returned.get("new_sealed_whole_component_ENV_result") is False and
              returned.get("formal_search_runtime_enabled") is False, "OWNER_RETURN_NARROW_NONEXECUTING_USE_REQUIRED")
        _pin(returned.get("owning_boundary_ref"))
        decisions = returned.get("decisions", {})
        purposes = ("current_frozen_input_reuse", "slot_numeric_ranges", "mas_display_sum")
        _need(type(decisions) is dict and set(decisions) == set(purposes) and all(
              type(decisions[k]) is dict and set(decisions[k]) == {"decision", "reason"} and
              decisions[k]["decision"] in ("accepted", "pending", "refused") and _text(decisions[k]["reason"])
              for k in purposes), "EXACT_NARROW_OWNER_DECISIONS_REQUIRED")
        pending = [k + ":" + decisions[k]["decision"] + ":" + decisions[k]["reason"]
                   for k in purposes if decisions[k]["decision"] != "accepted"]
        _need(decisions["current_frozen_input_reuse"]["decision"] == "accepted",
              "CURRENT_FROZEN_OWNER_USE_AND_TERMINAL_BINDING_PENDING:" + "|".join(pending))
        expected = [(slot["role"], member["member_record_id"]) for slot in actual["slots"]
                    for member in slot["selected_package"]["members"]]
        requested_members = request.get("selected_member_results", [])
        _need([(row.get("role"), row.get("member_record_id")) for row in requested_members] == expected and
              returned.get("selected_member_results") == [{k: row[k] for k in
              ("role", "member_record_id", "original_result_reference")} for row in requested_members],
              "OWNER_RETURN_COMPLETE_EXPLICIT_FROZEN_MEMBER_SET_REQUIRED")
        by_reference = {_reference(report["reference"]): report for report in owner_reports}
        quals = []
        for requested in requested_members:
            role, member_id, ref = requested["role"], requested["member_record_id"], requested["original_result_reference"]
            report = by_reference.get(_reference(ref))
            if report is None:
                continue  # The normal projector reports the affected missing member.
            slot = next(s for s in actual["slots"] if s["role"] == role)
            selected = next(m for m in slot["selected_package"]["members"] if m["member_record_id"] == member_id)
            uses = ["candidate"]
            if member_id == slot["source_binding"]["member_record_id"]:
                uses.insert(0, "current")
            exclusions = list(request.get("excluded_grants", []))
            if decisions["slot_numeric_ranges"]["decision"] != "accepted":
                exclusions.extend(("range", "comparison"))
            if decisions["mas_display_sum"]["decision"] != "accepted":
                exclusions.append("sum")
            qualification = {"schema_version": QUALIFICATION_SCHEMA,
                "status": "fixture_qualified" if fixture else "qualified", "fixture_only": fixture,
                "freeze_binding": freeze_binding(packet), "scope": _scope(actual), "role": role,
                "slot_instance_id": slot["slot_instance_id"], "member_record_id": member_id, "reference": ref,
                "purposes": uses, "actual_input_binding": actual_input_binding(actual, slot),
                "source_binding": copy.deepcopy(selected["source_binding"]),
                "method_binding": {k: slot["method_binding"][k] for k in METHOD_FIELDS},
                "scientific_reuse": reuse_binding_subject(packet, scientific_proof=proof_record, role=role,
                    member_record_id=member_id, original_result_raw=report["original_result_raw"]),
                "use_scope": {"status": "resolved", "excluded_uses": exclusions,
                    "source_reference": returned_pin, "source_json_pointer": "/decisions",
                    "original_scope": {"decisions": decisions, "requested_increment": request["requested_increment"],
                        "owning_boundary_ref": returned["owning_boundary_ref"], "request_reference": request_pin}}}
            quals.append(_projection_record(qualification, "MAS_NORMALIZED_QUALIFICATION_" + role + "_" + member_id + "_" + returned_pin["sha256"]))
        first = _project(packet, owner_reports, quals, proof_record, None, previous, fixture)
        declaration = None
        if decisions["mas_display_sum"]["decision"] == "accepted" and first["candidate_bounds_complete"]:
            declaration = _projection_record({"schema_version": ADDITIVE_SCHEMA, "fixture_only": fixture,
                "status": "complete", "subject": additive_subject(packet, first["slots"]),
                "limitations": {"owner_return_reference": returned_pin, "scope": request["requested_increment"]["mas_display_sum"],
                    "excluded_grants": request.get("excluded_grants", [])}}, "MAS_CURRENT_FROZEN_ADDITIVE_" + returned_pin["sha256"])
            # The low-level declaration has a list of original scope facts; it is
            # a MAS display ledger, not another owning acceptance/signature.
            parsed, _ = _record(declaration)
            parsed["limitations"] = [parsed["limitations"]]
            declaration = _projection_record(parsed, declaration["reference"]["record_id"])
        result = _project(packet, owner_reports, quals, proof_record, declaration, previous, fixture)
        result.update(owner_request_reference=request_pin, owner_return_reference=returned_pin,
                      owning_boundary_reference=copy.deepcopy(returned["owning_boundary_ref"]),
                      pending_owner_scopes=pending, owner_origin_authenticated_by_this_module=False)
        if result["component"]["V"] is not None:
            proposed = request["requested_increment"]["mas_display_sum"]
            _need(all(_decimal(result["component"][key]) == _decimal(proposed[key + "_lexeme"])
                      for key in ("V", "L", "H")), "OWNER_REQUEST_DISPLAY_ARITHMETIC_SUBJECT_MISMATCH")
        result.pop("projection_sha256", None)
        result["projection_sha256"] = _sha(_canonical(result))
        return result
    except (ValueError, KeyError, TypeError, UnicodeError) as failure:
        base["diagnostics"].append({"status": "unavailable", "reason": str(failure)})
        base["component"] = _null([str(failure)], fixture)
        for component in base["components"]:
            if component["component_id"] == "external_wall":
                component.update(copy.deepcopy(base["component"]))
        base.pop("projection_sha256", None)
        base["projection_sha256"] = _sha(_canonical(base))
        return base


def project_current_frozen_owner_return(frozen_read_packet, *, owner_reports,
        scientific_proof, request_record, owner_return_record=None, previous=()):
    """Direct adapter for current_frozen_env_owner_r1's actual request/return.

    All records contain immutable ``raw: bytes`` and record_id/bytes/SHA pin.
    The caller must authenticate the actual original owning issuance before
    calling. This checks the narrow source shape and exact bindings; it does
    not infer authority from a schema, signature-looking value or caller bool.
    A missing/pending/refused owning current-use decision stays unavailable.
    """
    return _current_owner_return(frozen_read_packet, owner_reports, scientific_proof,
                                request_record, owner_return_record, previous, False)


def project_current_frozen_owner_return_fixture(frozen_read_packet, *, owner_reports,
        scientific_proof, request_record, owner_return_record=None, previous=()):
    """Explicit synthetic adapter test seam, never an owning return."""
    return _current_owner_return(frozen_read_packet, owner_reports, scientific_proof,
                                request_record, owner_return_record, previous, True)


__all__ = ["project_frozen_numeric", "project_frozen_numeric_fixture", "freeze_binding",
           "actual_input_binding", "reuse_binding_subject", "additive_subject",
           "project_current_frozen_owner_return", "project_current_frozen_owner_return_fixture"]
