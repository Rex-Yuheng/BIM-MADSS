"""Versioned, explicitly synthetic Path A assessment; not production admission.

Evidence registry is a sealed in-memory fixture input owned by the offline
qualification caller. No directory discovery, release intake, host or Agents.
Previous values are read from sealed results, never recalculated here.
"""
from __future__ import annotations
from decimal import Decimal, localcontext
import hashlib
import json
import re
from ..core import area_fixed_spec as fixed_spec

SCHEMA = "mas-path-a-assessment/2.0"
QUALIFICATION = "VERIFY_SYNTHETIC"
CEILING = "VERIFY_SYNTHETIC offline contract qualification only; no production input, real result, ranking, recommendation, selection or scientific claim."
# Runtime quantities are area; these are ENV source/declared-flow units only.
UNITS = {"kg", "m2", "m3"}
INPUT_KEYS = "schema_version message_type request_id mode_id path_id task project_id mode_session_id context_id snapshot_id selected_component_id model_object_id location_id use_position authority_binding qualification assessment_basis component_route slots constraints total_thickness_constraint predecessor_result_id predecessor_result_sha256"
SCOPE_KEYS = "project_id mode_id mode_session_id selected_component_id model_object_id location_id use_position qualification"
SLOT_KEYS = "slot_id state intentional_unused thickness_m triple binding_id quantity release_ref conversion_receipt conversion_receipt_ref"



def _resource_unavailable(error, subject):
    refusal = ValueError("RESOURCE_UNAVAILABLE")
    refusal.code = "RESOURCE_UNAVAILABLE"
    refusal.subject = subject
    refusal.original_error = error
    return refusal


def _integer_conversion_unavailable(error):
    message = str(error)
    return (type(error) is ValueError and message.startswith("Exceeds the limit (")
            and "for integer string conversion" in message)


def require(ok, code):
    if not ok:
        raise ValueError(code)


def keys(value, names):
    require(type(value) is dict and set(value) == set(names.split()), "UNKNOWN_FIELD")


def canonical(value):
    try:
        return json.dumps(value, ensure_ascii=False, allow_nan=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    except (MemoryError, RecursionError, OSError) as error:
        raise _resource_unavailable(error, "path_a_assessment.canonical") from error
    except ValueError as error:
        if not _integer_conversion_unavailable(error):
            raise
        raise _resource_unavailable(error, "path_a_assessment.canonical") from error


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def digest(value):
    return sha(canonical(value))


def load(raw):
    try:
        require(type(raw) is bytes and not raw.startswith(b"\xef\xbb\xbf"), "INPUT_BYTES")
        def pairs(items):
            obj = {}
            for k, v in items:
                require(k not in obj, "DUPLICATE_FIELD")
                obj[k] = v
            return obj
        value = json.loads(raw.decode("utf-8"), object_pairs_hook=pairs,
                           parse_constant=lambda _: (_ for _ in ()).throw(ValueError("NONFINITE")))
        require(canonical(value) == raw, "CANONICAL_BYTES_REQUIRED")
        return value
    except (MemoryError, RecursionError, OSError) as error:
        raise _resource_unavailable(error, "path_a_assessment.load") from error
    except ValueError as error:
        if not _integer_conversion_unavailable(error):
            raise
        raise _resource_unavailable(error, "path_a_assessment.load") from error


def identifier(value):
    require(type(value) is str and re.fullmatch(r"VERIFY_SYNTHETIC_[A-Za-z0-9_:-]+", value) is not None, "SYNTHETIC_ID_REQUIRED")


def hash_value(value):
    require(type(value) is str and re.fullmatch("[0-9a-f]{64}", value) is not None, "HASH_INVALID")


def decimal(value, *, positive=False, nonnegative=False):
    try:
        require(type(value) is str and len(value) <= 64 and re.fullmatch(r"-?(0|[1-9][0-9]*)(\.[0-9]+)?", value) is not None, "DECIMAL_INVALID")
        result = Decimal(value)
        require(not positive or result > 0, "POSITIVE_REQUIRED")
        require(not nonnegative or result >= 0, "NONNEGATIVE_REQUIRED")
        return result
    except (MemoryError, RecursionError, OSError) as error:
        raise _resource_unavailable(error, "path_a_assessment.decimal") from error
    except ValueError as error:
        if not _integer_conversion_unavailable(error):
            raise
        raise _resource_unavailable(error, "path_a_assessment.decimal") from error


def number(value):
    if value == 0:
        return "0"
    text = format(value, "f")
    return text.rstrip("0").rstrip(".") if "." in text else text


def scope(request):
    return {k: request[k] for k in SCOPE_KEYS.split()}


def validate_input(raw, registry, *, production=False):
    try:
        request = load(raw)
        if production:
            raise ValueError("FIXTURE_NOT_PRODUCTION_INPUT" if request.get("qualification") == QUALIFICATION else "RELEASE_NOT_ADMITTED")
        require(request.get("qualification") == QUALIFICATION, "RELEASE_NOT_ADMITTED")
        keys(request, INPUT_KEYS)
        require(request["schema_version"] == SCHEMA and request["message_type"] == "assessment_input", "SCHEMA_UNSUPPORTED")
        require(request["mode_id"] in ("material_mode", "component_mode") and request["path_id"] == "path_a" and request["task"] == "assess_default", "TASK_SCOPE")
        for k in ("request_id", "project_id", "mode_session_id", "context_id", "snapshot_id", "selected_component_id", "model_object_id", "location_id", "use_position"):
            identifier(request[k])
        keys(request["authority_binding"], "candidate_state_id authority_namespace_id")
        require(request["authority_binding"] == registry["authority_binding"], "AUTHORITY_BINDING")
        prior_id, prior_hash = request["predecessor_result_id"], request["predecessor_result_sha256"]
        require((prior_id is None) == (prior_hash is None), "PREDECESSOR_PAIR_REQUIRED")
        if prior_id is not None:
            identifier(prior_id)
            hash_value(prior_hash)
        basis = request["assessment_basis"]
        keys(basis, "method_version module output_unit grain boundary_id denominator")
        require(basis["module"] == "A1-A3" and basis["output_unit"] in ("kgCO2e/m2", "gCO2e/m2") and
                basis["grain"] == "selected_component_reference_area", "GRAIN_MISMATCH")
        identifier(basis["method_version"])
        identifier(basis["boundary_id"])
        keys(basis["denominator"], "value unit source_sha256")
        decimal(basis["denominator"]["value"], positive=True)
        require(basis["denominator"]["unit"] == "m2", "UNIT_UNSUPPORTED")
        hash_value(basis["denominator"]["source_sha256"])
        require(request["component_route"] in ("material_slots", "complete_option"), "COMPONENT_ROUTE")
        require((request["mode_id"] == "material_mode") == (request["component_route"] == "material_slots"), "MODE_ROUTE")
        require(type(request["slots"]) is list and 0 < len(request["slots"]), "SLOT_COUNT")
        # Independent fixture owner qualification, not request-label self-consistency.
        position = {"scope": scope(request), "component_route": request["component_route"],
                    "slot_ids": sorted(s["slot_id"] for s in request["slots"])}
        require(position in registry["allowed_positions"], "POSITION_NOT_QUALIFIED")
        if request["component_route"] == "complete_option":
            require(len(request["slots"]) == 1, "COMPONENT_DOUBLE_COUNT")
        seen = set()
        for slot in request["slots"]:
            keys(slot, SLOT_KEYS)
            identifier(slot["slot_id"])
            require(slot["slot_id"] not in seen, "DUPLICATE_SLOT")
            seen.add(slot["slot_id"])
            require(slot["state"] in ("fixed", "variable", "actively_unused", "inapplicable", "unknown_required"), "SLOT_STATE")
            require(type(slot["intentional_unused"]) is bool, "SLOT_INTENT")
            if slot["state"] == "actively_unused":
                require(any(p.get("scope") == scope(request) and
                            p.get("slot_id") == slot["slot_id"]
                            for p in registry.get("optional_slot_permissions", [])),
                        "OPTIONAL_LAYER_NOT_QUALIFIED")
                require(slot["intentional_unused"] is True and decimal(slot["thickness_m"]) == 0 and
                        all(slot[k] is None for k in ("triple", "binding_id", "quantity", "release_ref", "conversion_receipt", "conversion_receipt_ref")), "UNUSED_NOT_EXPLICIT")
                continue
            require(slot["intentional_unused"] is False, "SLOT_INTENT")
            if slot["state"] in ("inapplicable", "unknown_required"):
                require(all(slot[k] is None for k in ("thickness_m", "triple", "binding_id", "quantity", "release_ref", "conversion_receipt", "conversion_receipt_ref")), "UNRESOLVED_SLOT_HAS_VALUES")
                continue
            decimal(slot["thickness_m"], nonnegative=True)
            triple = slot["triple"]
            require(type(triple) is dict, "BINDING_MISSING")
            keys(triple, "authority_namespace_id permanent_object_id option_version")
            require(triple["authority_namespace_id"] == request["authority_binding"]["authority_namespace_id"], "BINDING_MISSING")
            identifier(triple["permanent_object_id"])
            identifier(triple["option_version"])
            matches = [b for b in registry["bindings"] if b["binding_id"] == slot["binding_id"]]
            require(matches, "BINDING_MISSING")
            require(len(matches) == 1, "BINDING_AMBIGUOUS")
            b = matches[0]
            require(slot["slot_id"] in b["allowed_slot_ids"] and
                    request["use_position"] in b["allowed_use_positions"], "BINDING_POSITION_MISMATCH")
            require(b["triple"] == triple, "BINDING_MISSING")
            require(b["role"] == "environmental_performance_screening_agent", "ROLE_MISMATCH")
            require(b["grain"] == basis["grain"], "GRAIN_MISMATCH")
            require(not b["revoked"], "BINDING_REVOKED")
            require(b["qualified"] is True, "BINDING_UNQUALIFIED")
            require(b["admitted_fixture"] is True, "RELEASE_NOT_ADMITTED")
            release = slot["release_ref"]
            keys(release, "producer_domain mode_id release_id producer_commit manifest_sha256 member_record_id member_path member_bytes member_sha256 contract_epoch projection_path evidence_class")
            require(release["mode_id"] == request["mode_id"], "RELEASE_MODE_MISMATCH")
            require(release["projection_path"] == "path_a", "PROJECTION_PATH_MISMATCH")
            require(release["member_record_id"] == b["release_ref"]["member_record_id"] and release["member_path"] == b["release_ref"]["member_path"], "MEMBER_NOT_DECLARED")
            require(release == b["release_ref"] and release["evidence_class"] == QUALIFICATION, "RELEASE_IDENTITY_DRIFT")
            require(basis["method_version"] == b["method_version"] and basis["output_unit"] == b["output_unit"] and basis["boundary_id"] == b["boundary_id"], "METHOD_BINDING")
            spec = b.get("fixed_specification")
            require(type(spec) is dict, "FIXED_SPECIFICATION_REQUIRED")
            multiplier = fixed_spec.spec_valid(spec)
            area = b.get("area_basis")
            fixed_spec.closed(area, "component_id face_id basis sides coverage source_ref quantity_record_id")
            require(area["component_id"] == request["selected_component_id"] and
                    area["quantity_record_id"] == slot["quantity"]["origin_ref"]["quantity_record_id"], "AREA_SCOPE")
            require(area["basis"] in ("gross", "net") and type(area["sides"]) is int
                    and area["sides"] in (1, 2), "AREA_BASIS")
            for key in ("face_id", "coverage", "source_ref"):
                fixed_spec.text(area[key])
            require(spec["triple"] == triple and spec["mode_id"] == request["mode_id"], "SPEC_TRIPLE_HASH_BINDING")
            require(decimal(slot["thickness_m"], positive=True) == decimal(spec["thickness_m"], positive=True), "BIM_THICKNESS_MISMATCH")
            require(spec["environment"]["modules"].get("A1-A3") == b["factor"] and
                    spec["environment"]["method"] == b["method_version"] and
                    spec["environment"]["boundary_id"] == b["boundary_id"] and
                    b["output_unit"] == "kgCO2e/m2" and
                    b["reference_flow"] == {"value": "1", "unit": spec["environment"]["unit"]},
                    "SPEC_ENV_BINDING")
            validate_quantity(request, slot, b)
            if slot["quantity"]["status"] == "known":
                c = slot["conversion_receipt"]
                require(fixed_spec.number(c["output_quantity"]["value"]) ==
                        fixed_spec.number(slot["quantity"]["value"]) * multiplier, "SPEC_ENV_CONVERSION")
        total = request["total_thickness_constraint"]
        if total is not None:
            keys(total, "slot_ids maximum_m source_ref")
            require(type(total["slot_ids"]) is list and total["slot_ids"] and
                    all(type(s) is str for s in total["slot_ids"]) and
                    len(set(total["slot_ids"])) == len(total["slot_ids"]) and set(total["slot_ids"]) <= seen,
                    "THICKNESS_CONSTRAINT_SCOPE")
            identifier(total["source_ref"])
            limit = fixed_spec.number(total["maximum_m"], positive=True)
            chosen = [s for s in request["slots"] if s["slot_id"] in total["slot_ids"]]
            require(all(s["thickness_m"] is not None for s in chosen), "THICKNESS_CONSTRAINT_UNKNOWN")
            require(sum(fixed_spec.number(s["thickness_m"], nonnegative=True) for s in chosen) <= limit,
                    "THICKNESS_LIMIT_EXCEEDED")
        require(type(request["constraints"]) is list, "CONSTRAINTS")
        for c in request["constraints"]:
            keys(c, "constraint_id status owner evidence_ref reason_codes")
            identifier(c["constraint_id"])
            require(c["status"] in ("satisfied", "not_satisfied", "unknown", "not_assessed", "not_applicable") and
                    c["owner"] == "constraint_agent", "CONSTRAINT_OWNER")
            require(c in registry["constraint_receipts"], "CONSTRAINT_NOT_QUALIFIED")
        return request
    except (MemoryError, RecursionError, OSError) as error:
        raise _resource_unavailable(error, "path_a_assessment.validate_input") from error
    except ValueError as error:
        if not _integer_conversion_unavailable(error):
            raise
        raise _resource_unavailable(error, "path_a_assessment.validate_input") from error


def validate_quantity(request, slot, binding):
    quantity = slot["quantity"]
    keys(quantity, "value unit origin_ref status reason_codes")
    require(quantity["unit"] == "m2", "RUNTIME_M2_ONLY")
    origin = quantity["origin_ref"]
    keys(origin, "snapshot_id model_object_id location_id quantity_record_id source_sha256")
    require(all(origin[k] == request[k] for k in ("snapshot_id", "model_object_id", "location_id")), "QUANTITY_ORIGIN")
    identifier(origin["quantity_record_id"])
    hash_value(origin["source_sha256"])
    require(type(quantity["reason_codes"]) is list and all(type(x) is str for x in quantity["reason_codes"]), "QUANTITY_REASONS")
    require(quantity["status"] in ("known", "unknown"), "QUANTITY_STATUS")
    if quantity["status"] == "unknown":
        require(quantity["value"] is None and quantity["reason_codes"] and slot["conversion_receipt"] is None and slot["conversion_receipt_ref"] is None, "UNKNOWN_QUANTITY")
        return
    input_value = decimal(quantity["value"], nonnegative=True)
    receipt = slot["conversion_receipt"]
    keys(receipt, "receipt_id schema_version route_id source_quantity_sha256 input_unit output_unit parameters output_quantity reference_flow method_version source_refs review_ref")
    require(receipt["schema_version"] == "mas-path-a-unit-conversion-receipt/1.0", "SCHEMA_UNSUPPORTED")
    require(receipt["route_id"] in ("identity_v1", "linear_factor_v1"), "CONVERSION_ROUTE_UNSUPPORTED")
    require(receipt["source_quantity_sha256"] == digest(quantity) and receipt["input_unit"] == quantity["unit"], "CONVERSION_INPUT_DRIFT")
    require(receipt["input_unit"] in UNITS and receipt["output_unit"] in UNITS, "UNIT_UNSUPPORTED")
    rr = slot["conversion_receipt_ref"]
    keys(rr, "id bytes sha256")
    require(rr == {"id": receipt["receipt_id"], "bytes": len(canonical(receipt)), "sha256": digest(receipt)}, "CONVERSION_INPUT_DRIFT")
    keys(receipt["review_ref"], "review_id review_sha256 permitted_use")
    require(receipt["review_ref"] == binding["conversion_review"] and receipt["review_ref"]["permitted_use"] == QUALIFICATION,
            "CONVERSION_NOT_QUALIFIED")
    require(type(receipt["source_refs"]) is list and receipt["source_refs"], "CONVERSION_EVIDENCE_MISSING")
    for source in receipt["source_refs"]:
        keys(source, "id bytes sha256 member_record_id")
    require(receipt["source_refs"] == binding["conversion_sources"], "CONVERSION_EVIDENCE_MISSING")
    require(receipt["method_version"] == binding["conversion_method"], "CONVERSION_NOT_QUALIFIED")
    with localcontext() as ctx:
        ctx.prec = 80
        if receipt["route_id"] == "identity_v1":
            keys(receipt["parameters"], "")
            require(receipt["input_unit"] == receipt["output_unit"], "UNIT_UNSUPPORTED")
            expected = input_value
        else:
            keys(receipt["parameters"], "factor_decimal factor_unit source_ref_id")
            require(receipt["parameters"] == binding["conversion_factor"] and
                    receipt["parameters"]["source_ref_id"] in [s["id"] for s in receipt["source_refs"]] and
                    receipt["parameters"]["factor_unit"] == receipt["output_unit"] + "/" + receipt["input_unit"], "CONVERSION_EVIDENCE_MISSING")
            expected = input_value * decimal(receipt["parameters"]["factor_decimal"], positive=True)
        keys(receipt["output_quantity"], "value unit")
        require(receipt["output_quantity"]["unit"] == receipt["output_unit"] and
                decimal(receipt["output_quantity"]["value"], nonnegative=True) == expected, "CONVERSION_OUTPUT_MISMATCH")
    keys(receipt["reference_flow"], "value unit")
    require(receipt["reference_flow"] == binding["reference_flow"] and receipt["output_unit"] == receipt["reference_flow"]["unit"], "CONVERSION_INPUT_DRIFT")
    decimal(receipt["reference_flow"]["value"], positive=True)


def validate_predecessor(request, previous):
    if request["predecessor_result_id"] is None:
        require(previous is None, "UNREQUESTED_PREDECESSOR")
        return
    require(previous is not None, "PREDECESSOR_MISSING")
    keys(previous, "result_id result_sha256 result")
    require(previous["result_id"] == request["predecessor_result_id"] and
            previous["result_sha256"] == request["predecessor_result_sha256"] == digest(previous["result"]), "PREDECESSOR_HASH")
    result = previous["result"]
    require(result["schema_version"] == SCHEMA and result["message_type"] == "assessment_result" and
            result["sealed"] is True and result["qualification"] == QUALIFICATION and result["result_id"] == previous["result_id"], "PREDECESSOR_UNSEALED")
    require(result["scope"] == scope(request), "PREDECESSOR_SCOPE")
    require(result.get("authority_binding") == request["authority_binding"],
            "PREDECESSOR_AUTHORITY_MISMATCH_NO_IMPLICIT_REBASE")


def physical_signature(request):
    return {"scope": scope(request), "component_route": request["component_route"],
            "basis": comparable_basis(request["assessment_basis"]), "slots": [{"slot_id": s["slot_id"], "state": s["state"],
                "thickness_m": s["thickness_m"], "quantity": None if s["quantity"] is None else
                {k: s["quantity"][k] for k in ("value", "unit", "status")}} for s in request["slots"]]}


def comparable_basis(basis):
    if basis is None:
        return None
    # Provenance is retained in each side, but a new capture hash by itself is
    # not a new physical denominator or scientific method.
    return {**basis, "denominator": {k: basis["denominator"][k] for k in ("value", "unit")}}


def make_profiles(rows):
    profiles = []
    groups = {}
    for row in rows:
        for side in ("current", "previous"):
            value = row[side]
            if value["status"] == "known":
                basis = value["basis"]
                key = digest(comparable_basis(basis))
                groups.setdefault(key, {"basis": basis, "values": [], "members": []})
                groups[key]["values"].append(decimal(value["value"]))
                groups[key]["members"].append({"row_id": row["row_id"], "side": side})
    for key, group in sorted(groups.items()):
        lo, hi = min(group["values"]), max(group["values"])
        for side in ("current", "previous"):
            members = [m for m in group["members"] if m["side"] == side]
            if not members:
                continue
            profile = {"display_metric": side + "_absolute", "eligible_rows": members, "basis": group["basis"],
                       "lower": number(lo), "upper": number(hi), "status": "degenerate" if lo == hi else "available",
                       "palette_id": "continuous_blue_orange_nonranking", "missing_style": "grey_unavailable"}
            profile["scale_id"] = "VERIFY_SYNTHETIC_SCALE_" + digest([comparable_basis(group["basis"]), number(lo), number(hi)])
            profile["scale_sha256"] = digest(profile)
            profiles.append(profile)
    deltas = [decimal(r["comparison"]["delta"]) for r in rows if r["comparison_availability"] == "available"]
    bound = max([abs(v) for v in deltas], default=Decimal(0))
    profile = {"display_metric": "delta", "eligible_rows": [{"row_id": r["row_id"], "side": "delta"} for r in rows if r["comparison_availability"] == "available"],
               "basis": rows[0]["current"]["basis"], "lower": number(-bound) if deltas else None,
               "upper": number(bound) if deltas else None, "status": "unavailable" if not deltas else "degenerate" if bound == 0 else "available",
               "palette_id": "continuous_blue_orange_nonranking", "missing_style": "grey_unavailable",
               "scale_id": "VERIFY_SYNTHETIC_DELTA_SCALE"}
    profile["scale_sha256"] = digest(profile)
    profiles.append(profile)
    if not groups:
        empty = {**profile, "display_metric": "current_absolute", "scale_id": "VERIFY_SYNTHETIC_EMPTY_SCALE"}
        empty.pop("scale_sha256")
        empty["scale_sha256"] = digest(empty)
        profiles.append(empty)
    return profiles


def assess(request, registry, result_id, previous=None):
    """Called once by the service after input qualification and persisted claim."""
    try:
        validate_input(canonical(request), registry)
        validate_predecessor(request, previous)
        identifier(result_id)
        total, known, missing, trace = Decimal(0), 0, [], []
        basis = request["assessment_basis"]
        with localcontext() as ctx:
            ctx.prec = 80
            for slot in request["slots"]:
                if slot["state"] == "inapplicable":
                    trace.append({"slot_id": slot["slot_id"], "status": "not_applicable", "contribution": None})
                    continue
                if slot["state"] == "actively_unused":
                    known += 1
                    trace.append({"slot_id": slot["slot_id"], "status": "intentional_zero", "contribution": "0"})
                    continue
                if slot["state"] == "unknown_required" or slot["quantity"]["status"] == "unknown":
                    missing.append(slot["slot_id"])
                    trace.append({"slot_id": slot["slot_id"], "status": "unknown", "contribution": None})
                    continue
                b = next(b for b in registry["bindings"] if b["binding_id"] == slot["binding_id"])
                if b["factor"] is None:
                    missing.append(slot["slot_id"])
                    trace.append({"slot_id": slot["slot_id"], "status": "unknown", "contribution": None})
                    continue
                c = slot["conversion_receipt"]
                contribution = decimal(c["output_quantity"]["value"]) / decimal(c["reference_flow"]["value"], positive=True) * decimal(b["factor"]) / decimal(basis["denominator"]["value"], positive=True)
                total += contribution
                known += 1
                trace.append({"slot_id": slot["slot_id"], "status": "known", "contribution": number(contribution),
                              "release_ref": slot["release_ref"], "conversion_receipt_ref": slot["conversion_receipt_ref"], "quantity": slot["quantity"], "triple": slot["triple"]})
        for item in trace:
            slot = next(s for s in request["slots"] if s["slot_id"] == item["slot_id"])
            for field in ("triple", "release_ref", "conversion_receipt_ref", "quantity"):
                item[field] = slot[field]
        current_status = "partial" if missing and known else "unknown" if missing or not known else "known"
        current = {"status": current_status, "value": number(total) if current_status == "known" else None,
                   "unit": basis["output_unit"], "basis": basis, "scope": scope(request), "snapshot_id": request["snapshot_id"],
                   "subtotal": number(total) if known else None, "coverage": {"known": known, "missing": missing},
                   "trace": trace, "reason_codes": ["INCOMPLETE_EVIDENCE"] if missing else ["NO_APPLICABLE_VALUES"] if not known else []}
        prior = previous["result"]["rows"][0]["current"] if previous is not None else {
            "status": "unavailable", "value": None, "unit": None, "basis": None, "scope": scope(request), "snapshot_id": None,
            "subtotal": None, "coverage": {"known": 0, "missing": []}, "trace": [], "reason_codes": ["NO_ACCEPTED_PREDECESSOR"]}
        comparable = current["status"] == prior["status"] == "known" and comparable_basis(current["basis"]) == comparable_basis(prior["basis"])
        with localcontext() as ctx:
            ctx.prec = 80
            delta = number(decimal(current["value"]) - decimal(prior["value"])) if comparable else None
        row = {"row_id": request["location_id"], "current_value_status": current["status"], "previous_value_status": prior["status"],
               "current": current, "previous": prior, "comparison_availability": "available" if comparable else "unavailable",
               "comparison": {"delta": delta, "reason_codes": [] if comparable else ["NO_ACCEPTED_PREDECESSOR" if previous is None else "INCOMPLETE_OR_INCOMPARABLE_BASIS"]},
               "constraints": request["constraints"], "constraint_status": "not_assessed" if not request["constraints"] else
                    "not_satisfied" if any(c["status"] == "not_satisfied" for c in request["constraints"]) else
                    "unknown" if any(c["status"] == "unknown" for c in request["constraints"]) else
                    "not_assessed" if any(c["status"] == "not_assessed" for c in request["constraints"]) else
                    "satisfied" if any(c["status"] == "satisfied" for c in request["constraints"]) else "not_applicable"}
        triples = {s["slot_id"]: s["triple"] for s in request["slots"]}
        evidence = {}
        for slot in request["slots"]:
            binding = next((b for b in registry["bindings"] if b["binding_id"] == slot["binding_id"]), None)
            conversion = slot["conversion_receipt"]
            meaning = None if conversion is None else {k: conversion[k] for k in
                ("route_id", "input_unit", "output_unit", "parameters", "reference_flow", "method_version", "source_refs", "review_ref")}
            quantity = None if slot["quantity"] is None else {k: slot["quantity"][k] for k in ("value", "unit", "status")}
            evidence[slot["slot_id"]] = digest({"binding": binding, "release_ref": slot["release_ref"],
                "conversion_meaning": meaning, "quantity": quantity})
        physical = physical_signature(request)
        classification = "baseline"
        evidence_drift = set()
        if previous is not None:
            old = previous["result"]
            changed_slots = {k for k in set(triples) | set(old["triples"]) if triples.get(k) != old["triples"].get(k)}
            changed_evidence = {k for k in set(evidence) | set(old["slot_evidence_bindings"]) if evidence.get(k) != old["slot_evidence_bindings"].get(k)}
            same_physical = physical == old["physical_signature"]
            classification = "no_delta" if not changed_slots and not changed_evidence and same_physical else "single_slot" if len(changed_slots) == 1 and changed_evidence <= changed_slots and same_physical else "multi_change"
            evidence_drift = changed_evidence - changed_slots
            if evidence_drift:
                row["comparison_availability"] = "unavailable"
                row["comparison"] = {"delta": None, "reason_codes": ["EVIDENCE_VERSION_DRIFT_NO_IMPLICIT_REBASE"]}
        profiles = make_profiles([row])
        # Slot contributions remain separate from the component total. Both sides
        # retain their original sealed identities, quantities and units; no remap.
        old_trace = {t["slot_id"]: t for t in prior["trace"]}
        new_trace = {t["slot_id"]: t for t in trace}
        slot_rows = []
        for sid in sorted(set(old_trace) | set(new_trace)):
            sides = {}
            for name, entries, parent in (("current", new_trace, current), ("previous", old_trace, prior)):
                t = entries.get(sid)
                value_status = "unavailable" if t is None else "known" if t["status"] in ("known", "intentional_zero") else t["status"]
                sides[name] = {"status": value_status, "value": None if t is None else t["contribution"],
                    "unit": parent["unit"], "basis": parent["basis"], "snapshot_id": parent["snapshot_id"],
                    "triple": None if t is None else t.get("triple"), "source": t,
                    "reason_codes": ["SLOT_SIDE_UNAVAILABLE"] if t is None else [] if value_status == "known" else [value_status.upper()]}
            equal_basis = comparable_basis(sides["current"]["basis"]) == comparable_basis(sides["previous"]["basis"])
            available = all(sides[s]["status"] == "known" for s in ("current", "previous")) and equal_basis and sid not in evidence_drift
            with localcontext() as ctx:
                ctx.prec = 80
                slot_delta = number(decimal(sides["current"]["value"]) - decimal(sides["previous"]["value"])) if available else None
            slot_rows.append({"row_id": sid, "slot_id": sid, "location_id": request["location_id"], **sides,
                "comparison_availability": "available" if available else "unavailable",
                "comparison": {"delta": slot_delta, "reason_codes": [] if available else ["INCOMPLETE_OR_INCOMPARABLE_SLOT"]}})
        slot_profiles = make_profiles(slot_rows)
        prior_ref = None if previous is None else {"result_id": previous["result_id"], "sha256": previous["result_sha256"]}
        result = {"schema_version": SCHEMA, "message_type": "assessment_result", "result_id": result_id, "sealed": True,
                  "qualification": QUALIFICATION, "formal_consumption_allowed": False, "scope": scope(request),
                  "input_sha256": digest(request), "authority_binding": request["authority_binding"], "rows": [row], "slot_rows": slot_rows,
                  "physical_signature": physical, "triples": triples, "slot_evidence_bindings": evidence, "change_classification": classification,
                  "automatic_rebase": False, "claim_ceiling": CEILING,
                  "report_view": {"report_view_version": 1, "scope": scope(request), "current_result_ref": {"result_id": result_id},
                      "previous_result_ref": prior_ref, "rows": [row], "slot_rows": slot_rows, "display_profiles": profiles,
                      "slot_display_profiles": slot_profiles, "claim_ceiling": CEILING}}
        return result
    except (MemoryError, RecursionError, OSError) as error:
        raise _resource_unavailable(error, "path_a_assessment.assess") from error
    except ValueError as error:
        if not _integer_conversion_unavailable(error):
            raise
        raise _resource_unavailable(error, "path_a_assessment.assess") from error


