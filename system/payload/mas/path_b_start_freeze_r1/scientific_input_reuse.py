"""Read-only comparison of kernel operands, bindings, and scoped permissions.

This diagnostic never executes ENV, instantiates Store, changes a freeze, or
issues a reuse qualification. Original result bytes and source tokens survive
the comparison. Equality here is equality of the accepted kernel's consumed
binary64 operands, never equality of rounded outputs or a new tolerance.
"""
from __future__ import annotations

import copy
from decimal import Decimal
import math

from . import inputs as i

SCHEMA = "mas-path-b-scientific-input-reuse-inspection/1.0"
PACKAGE = i.RUNTIME_RELATIVE + "/extf45_owner_successor"
MANIFEST_PIN = i.fixed_pin(PACKAGE + "/UNIFIED_ENV_ENTRY_SUCCESSOR_CLOSURE_SOURCE_CANDIDATE_R1.json",
    46556, "dc1d5c1dd498ab14dbb217889019c0eaee9f238c607ac4cbea1c0bfacd5bb5e8")
METHOD_PIN = i.fixed_pin(PACKAGE + "/mas_installed_product/backend/unified_env_inputs/"
    "521ce3f1480dab22b12997da42c3c7ee038160e22429f1ba6751a314fe1a0c95.json", 1655,
    "521ce3f1480dab22b12997da42c3c7ee038160e22429f1ba6751a314fe1a0c95")
G28_READ_PINS = (
    i.fixed_pin(PACKAGE + "/root_registration_inbox_r1/ROOT_G28_THREE_ORIGINAL_RETAINED_RESULT_READ_USE_R1.json",
        3521, "f8824d9379d4b87f1b3c0ce8e80c4865001717b63a774c18a79703bbc1e77cb9"),
    i.fixed_pin(PACKAGE + "/read_use_g28/inbox/ROOT_G28_THREE_ORIGINAL_RESULT_READ_BOUNDARY_R1.json",
        13208, "880b5f3e4157fd58e34c10d6cae9a7c6d3dc1cdf4021871d94997103c16529f5"),
)
METHOD_FIELDS = ("method_id", "method_version", "method_sha256", "acceptance_record_sha256")
RULES = {
    "quantity_method": "native_volume_times_intensity",
    "replacement_quantity_rule": "full_like_for_like_initial_quantity",
    "replacement_source_rule": "A1-A3_plus_selected_C_modules",
    "event_factor_rule": "explicit_same_selected_factors_each_event",
    "C_module_policy": "at_least_one_applicable_module_source_resolved",
}
TERMINAL = "modeled_retirement_of_remaining_product_not_exact_RSL"
EFFECTS = {"Host_runs": 0, "ENV_calls": 0, "Store_constructor_calls": 0,
    "Store_writes": 0, "freeze_writes": 0, "qualification_issued": False,
    "formal_search_runtime_enabled": False}


def scalar_consumption(value, *, positive=False):
    """Describe _input_float consumption without invoking any ENV export."""
    i.need(not isinstance(value, bool) and isinstance(value, (str, int, float, Decimal)),
           "KERNEL_SCALAR_TOKEN_REQUIRED")
    token = str(value)
    exact = Decimal(token)
    number = float(value)
    i.need(exact.is_finite() and math.isfinite(number), "KERNEL_SCALAR_NONFINITE")
    i.need(not (number == 0 and not exact.is_zero()), "KERNEL_SCALAR_INPUT_UNDERFLOW")
    i.need(not positive or number > 0, "KERNEL_SCALAR_STRICT_POSITIVE_REQUIRED")
    return {"value_lexeme": token, "binary64_hex": number.hex(),
            "consumption": "accepted_kernel_input_float"}


def compare_scalar_consumption(original, current, *, positive=False):
    left = scalar_consumption(original, positive=positive)
    right = scalar_consumption(current, positive=positive)
    return {"original": left, "current": right,
        "lexemes_equal": left["value_lexeme"] == right["value_lexeme"],
        "exact_decimal_values_equal": Decimal(left["value_lexeme"]) == Decimal(right["value_lexeme"]),
        "binary64_consumption_equal": left["binary64_hex"] == right["binary64_hex"],
        "tolerance_applied": False, "rounding_applied": False,
        "impact_outputs_compared": False}


def _entry(path, reason, original=None, current=None):
    return {"path": path, "reason": reason,
            "original": copy.deepcopy(original), "current": copy.deepcopy(current)}


def _same(path, original, current, differences, reason):
    if original != current:
        differences.append(_entry(path, reason, original, current))


def _method(value):
    return {key: value.get(key) for key in METHOD_FIELDS}


def _contract(evidence):
    manifest = i.document(evidence.read(MANIFEST_PIN))
    method = i.document(evidence.read(METHOD_PIN))
    i.need(method["decision"] == "accepted_for_source_method_only", "METHOD_SOURCE_ONLY_DECISION_REQUIRED")
    rows = {row["relative_path"]: row for row in manifest["members"]}
    refs = {row["record_id"]: row for row in method["source_refs"]}
    checked = []
    for original_name, installed_name in (("accepted_env_kernel.py", "selected_env_calculation.py"),
            ("shared_env_evaluator_candidate.py", "shared_env_evaluator_candidate.py"),
            ("shared_env_entries_candidate.py", "shared_env_entries_candidate.py")):
        name = "mas_installed_product/backend/" + installed_name
        row = rows[name]
        pin = i.fixed_pin(PACKAGE + "/" + name, row["bytes"], row["sha256"])
        raw = evidence.read(pin)
        accepted = raw
        if original_name == "shared_env_evaluator_candidate.py":
            i.need(raw.count(b"from . import selected_env_calculation as kernel") == 1,
                   "EXACT_ACCEPTED_EVALUATOR_RELOCATION_REQUIRED")
            accepted = raw.replace(b"from . import selected_env_calculation as kernel",
                                   b"import accepted_env_kernel as kernel")
        if original_name == "shared_env_entries_candidate.py":
            i.need(raw.count(b"from .shared_env_evaluator_candidate import") == 1,
                   "EXACT_ACCEPTED_ENTRIES_RELOCATION_REQUIRED")
            accepted = raw.replace(b"from .shared_env_evaluator_candidate import",
                                   b"from shared_env_evaluator_candidate import")
        ref = refs[original_name]
        i.need(len(accepted) == ref["bytes"] and i.sha(accepted) == ref["sha256"],
               "ACCEPTED_METHOD_INSTALLED_SOURCE_PIN_MISMATCH:" + original_name)
        checked.append({"accepted_name": original_name, "installed_pin": pin,
                        "accepted_source_ref": copy.deepcopy(ref)})
    for pin in G28_READ_PINS:
        evidence.read(pin)
    return {"manifest_pin": copy.deepcopy(MANIFEST_PIN), "method_acceptance_pin": copy.deepcopy(METHOD_PIN),
        "method_binding": {**{key: method[key] for key in METHOD_FIELDS if key != "acceptance_record_sha256"},
                           "acceptance_record_sha256": METHOD_PIN["sha256"]},
        "checked_source_members": checked, "retained_read_boundary_pins": copy.deepcopy(G28_READ_PINS),
        "kernel_consumption_basis": "selected_env_calculation._input_float lines34-58; native_volume lines302-308",
        "identity_conversion_basis": "selected_env_calculation.reconcile_quantity lines159-198",
        "event_basis": "shared_env_evaluator_candidate.derive_event_years_candidate lines139-162",
        "permission": "source_method_only_not_current_freeze_qualification"}


def _selected(actual, role, member):
    slots = [slot for slot in actual["slots"] if slot["role"] == role]
    i.need(len(slots) == 1, "EXACT_FROZEN_ROLE_REQUIRED")
    options = [row for row in slots[0]["selected_package"]["members"] if row["member_record_id"] == member]
    i.need(len(options) == 1, "EXPLICIT_FROZEN_SELECTED_MEMBER_REQUIRED")
    return slots[0], options[0]["source_binding"]


def _registry(evidence, actual, role, member):
    slot, binding = _selected(actual, role, member)
    catalog = role if member == slot["source_binding"]["member_record_id"] else "FOUR"
    verified, canonical_slot = i._source(evidence, catalog, member)
    i.need(binding == verified and slot["canonical_slot_id"] == canonical_slot,
           "FROZEN_MEMBER_SOURCE_BINDING_DRIFT")
    profile = i.document(evidence.read(binding["source_profile_pin"]), result_tokens=True)
    ranges = i.document(evidence.read(i.RANGES_PIN))
    row = next(row for row in ranges["rows"] if row["role"] == role)
    candidates = [row for row in row["candidate_package"]["candidates"] if row["member_record_id"] == member]
    i.need(len(candidates) == 1, "EXACT_RETAINED_CANDIDATE_RESULT_REQUIRED")
    return slot, binding, profile, candidates[0], ranges


def _historical_report(candidate, ranges, role, evidence):
    provenance = candidate["provenance"]
    if "original_files" in provenance:
        pin = next(row for row in provenance["original_files"] if row["role"] == "result")
        admissions = provenance["normal_AB_read_admission"]
        admission = admissions[-1]
    else:
        pin = provenance["original_result_pin"]
        # The original pin is carried by the fixed R7 record, never found by a scan.
        pin = next(row for row in ranges["custody"]["files"] if row["sha256"] == pin["sha256"])
        admission = next(row for row in ranges["rows"] if row["role"] == role)["context"]["owner_read_admission"]
    return {"role": role, "member_record_id": candidate["member_record_id"],
        "reference": copy.deepcopy(candidate["reference"]), "original_result_raw": evidence.read(pin),
        "read_admission": copy.deepcopy(admission), "read_admission_observation": "captured_historical_R7"}


def _life(profile):
    adopted = profile.get("reviewed_application_scoped_RSL")
    if adopted is not None:
        source = adopted["submitted_content"]["service_life_candidate"]
        return {"value_kind": "exact_years", "exact_years": source["source_numeric_value_years"],
            "minimum_years": source["minimum_years"], "source_reference": source["reference"],
            "source_version": None, "meaning": source["value_kind"],
            "profile_pointer": "/reviewed_application_scoped_RSL/submitted_content/service_life_candidate"}
    source = profile["service_life"]["value"]
    return {"value_kind": "exact_years" if source["Exact years"] is not None else "lower_bound_inclusive_years",
        "exact_years": source["Exact years"], "minimum_years": source["Minimum years"],
        "source_reference": source["BBSR reference"], "source_version": source["BBSR source version"],
        "meaning": source["Source lifetime expression"], "profile_pointer": "/service_life/value"}


def _event_years(life, period):
    # Pure semantic comparison of the accepted adapter rule, no schedule/result issuance.
    if life["value_kind"] == "exact_years":
        i.need(type(life["exact_years"]) is int and life["exact_years"] > 0
               and life["minimum_years"] is None, "EXACT_LIFE_SHAPE_REQUIRED")
        return list(range(life["exact_years"], period, life["exact_years"]))
    i.need(life["value_kind"] == "lower_bound_inclusive_years" and life["exact_years"] is None
           and type(life["minimum_years"]) is int and life["minimum_years"] > 0, "LOWER_BOUND_LIFE_SHAPE_REQUIRED")
    return [] if life["minimum_years"] >= period else None


def _inspect(actual, slot, binding, profile, report, contract, *, fixture_only):
    differences, administrative, qualification = [], [], []
    raw = report["original_result_raw"]
    i.need(type(raw) is bytes, "ORIGINAL_RESULT_BYTES_REQUIRED")
    result = i.document(raw, result_tokens=True)
    facts = result["facts"]
    env, execution, reference = facts["ENV_result"], facts["owner_execution"], report["reference"]
    i.need(i.sha(raw) == reference["result_sha256"] and result.get("sealed") is True,
           "ORIGINAL_RESULT_SHA_OR_SEAL_MISMATCH")
    i.need(env["object_count"] == 1 and len(env["objects"]) == 1
           and i.sha(i.original_canonical(env).encode("utf-8")) == facts["ENV_result_sha256"]
           == reference["ENV_result_sha256"] == execution["ENV_result_sha256"], "ORIGINAL_ENV_BYTES_IDENTITY_MISMATCH")
    for key in ("result_id", "input_sha256"):
        i.need(result[key] == execution[key] == reference[key], "ORIGINAL_EXECUTION_REFERENCE_MISMATCH:" + key)
    obj = env["objects"][0]
    old, context = obj["input_object"], obj["input_context"]
    member, role = binding["member_record_id"], slot["role"]
    prefix = role + "." + member
    quantity = compare_scalar_consumption(old["quantity_reconciliation"]["source_quantity"]["value"],
                                         slot["source_quantity"]["value_lexeme"], positive=True)
    if not quantity["binary64_consumption_equal"]:
        differences.append(_entry(prefix + ".quantity.binary64", "KERNEL_VOLUME_OPERAND_DIFFERS",
                                  quantity["original"], quantity["current"]))
    if not quantity["lexemes_equal"]:
        administrative.append(_entry(prefix + ".quantity.value_lexeme", "ORIGINAL_SOURCE_TOKENS_RETAINED",
                                     quantity["original"]["value_lexeme"], quantity["current"]["value_lexeme"]))
    q = old["quantity_reconciliation"]
    for path, original, current in (
            ("quantity.unit", q["source_quantity"]["unit"], slot["source_quantity"]["unit"]),
            ("conversion.route", q["conversion_route"], "identity"),
            ("conversion.parameters", q["parameters"], []),
            ("conversion.converted_unit", q["converted_quantity"]["unit"], "m3"),
            ("conversion.declared_flow_unit", q["declared_reference_flow"]["unit"], "m3"),
            ("conversion.declared_flow_binary64", scalar_consumption(q["declared_reference_flow"]["value"], positive=True)["binary64_hex"], float(1).hex())):
        _same(prefix + "." + path, original, current, differences, "EXACT_NATIVE_VOLUME_ROUTE_DIFFERS")
    current_si = slot["effective_parameters"]["native_volume"]["si"]
    _same(prefix + ".native_volume.si.value_lexeme", slot["source_quantity"]["value_lexeme"],
          current_si["lexeme"], differences, "FROZEN_NATIVE_VOLUME_PROJECTION_CONTRADICTION")
    _same(prefix + ".native_volume.si.binary64", quantity["current"]["binary64_hex"],
          current_si["binary64_hex"], differences, "FROZEN_NATIVE_VOLUME_BINARY64_CONTRADICTION")
    for key in ("document_id", "element_id", "material_id", "record_grain"):
        _same(prefix + ".identity." + key, obj["identity"].get(key), slot["material_identity"][key],
              differences, "ACTUAL_SLOT_NATIVE_IDENTITY_DIFFERS")
    _same(prefix + ".material.permanent_id", old["factors"]["A1-A3"]["native_source_binding"]["permanent_material_id"],
          member, differences, "SELECTED_MEMBER_MATERIAL_DIFFERS")
    for key in ("mode_id", "case_id"):
        _same(prefix + ".scope." + key, context[key], actual[key], differences, "SCIENTIFIC_SCOPE_DIFFERS")
    _same(prefix + ".method", _method(execution["method_binding"]), _method(slot["method_binding"]),
          differences, "COMPUTATIONAL_METHOD_BINDING_DIFFERS")
    _same(prefix + ".method.accepted_source", _method(execution["method_binding"]), contract["method_binding"],
          differences, "ACCEPTED_KERNEL_SOURCE_DIFFERS")
    _same(prefix + ".selected_C_modules", old["selected_C_modules"], binding["selected_C_modules"],
          differences, "SELECTED_C_SUBSET_DIFFERS")
    marker = profile["source_LCIA_method_binding"]
    source_marker = marker.get("source_method_or_A2_marker", marker.get("source_method_marker"))
    _same(prefix + ".source_LCIA_marker", context["method_id"], source_marker,
          differences, "RETAINED_SOURCE_METHOD_MARKER_DIFFERS")
    factors = {}
    for module in ("A1-A3", *binding["selected_C_modules"]):
        factor = old["factors"][module]
        selected = profile["common_ENV"]["factors"][module]["selected_factor"]
        native = factor["native_source_binding"]
        source = native["validated_native_factor"]["source_ref"]
        consumed = compare_scalar_consumption(factor["value"], selected["value"])
        if not consumed["binary64_consumption_equal"]:
            differences.append(_entry(prefix + ".factors." + module + ".binary64", "KERNEL_FACTOR_OPERAND_DIFFERS",
                                      consumed["original"], consumed["current"]))
        for key, original, current in (
                ("availability", factor["status"], "available"),
                ("indicator_alias", factor["indicator"], "GWP-total"),
                ("output_unit", factor["unit"], "kgCO2eq"),
                ("source_module", factor["source_module"], module),
                ("source_ref", factor["source_ref"], {k: binding[k] for k in ("release_id", "member_record_id", "member_sha256")}),
                ("profile", {k: native["profile_ref"][k] for k in ("bytes", "sha256")},
                 {k: binding["source_profile_pin"][k] for k in ("bytes", "sha256")}),
                ("raw_unit", factor["raw_unit"], selected["unit"]),
                ("required_native_unit", factor["raw_unit"], "kgCO2eq/m3"),
                ("declared_flow", factor["declared_reference_flow"],
                 {"value": q["declared_reference_flow"]["value"], "unit": q["declared_reference_flow"]["unit"]}),
                ("dataset_uuid", source["dataset_uuid"], selected["dataset_uuid"]),
                ("dataset_version", source["dataset_version"], selected["dataset_version"]),
                ("reference_flow", source["reference_flow"], selected["reference_flow"]),
                ("source_scenario", source["scenario"], selected["scenario"])):
            _same(prefix + ".factors." + module + "." + key, original, current,
                  differences, "EXACT_SELECTED_SOURCE_FACTOR_BINDING_DIFFERS")
        factors[module] = consumed
    for key, expected in RULES.items():
        _same(prefix + ".rules." + key, context[key], expected, differences, "SCIENTIFIC_EVENT_OR_QUANTITY_RULE_DIFFERS")
    scenario = actual["scenario"]
    _same(prefix + ".study_period_years", context["study_period_years"], scenario["study_period_years"],
          differences, "STUDY_PERIOD_DIFFERS")
    _same(prefix + ".initial_state", context["initial_state"], "new_build_entering_service_at_year_0"
          if scenario["construction_scenario"] == "prospective_new_build" and scenario["material_in_service_start_year"] == 0
          else {k: scenario[k] for k in ("construction_scenario", "material_in_service_start_year")},
          differences, "YEAR_ZERO_OR_NEW_BUILD_SCENARIO_DIFFERS")
    life = _life(profile)
    old_life = old["replacement_schedule"]["service_life"]
    for key in ("value_kind", "exact_years", "minimum_years"):
        _same(prefix + ".service_life." + key, old_life[key], life[key], differences, "SCIENTIFIC_LIFE_INPUT_DIFFERS")
    event_years = _event_years(life, scenario["study_period_years"])
    old_events = [event["year"] for event in old["replacement_schedule"]["events"]]
    _same(prefix + ".replacement_event_years", old_events, event_years, differences, "REPLACEMENT_EVENT_SEMANTICS_DIFFER")
    _same(prefix + ".terminal_semantics", context["end_of_study_scenario"], TERMINAL,
          differences, "ORIGINAL_TERMINAL_RULE_DIFFERS")
    _same(prefix + ".retained_project_use_conditions", context.get("project_use_conditions"),
          slot["project_use"]["retained_conditions"], qualification, "RETAINED_PROJECT_USE_CONDITIONS_DIFFER")
    for key, original, current in (
            ("snapshot_id", context.get("snapshot_id"), "sha256:" + actual["snapshot"]["pin"]["sha256"]),
            ("project_context_id", context.get("project_context_id"), actual["user_project"]["context_id"]),
            ("scenario_id", context.get("scenario_id"), scenario["scenario_id"]),
            ("selected_slot_instance_ids", facts.get("original_instance_selection", {}).get("selected_slot_instance_ids"),
             [slot["slot_instance_id"]])):
        _same(prefix + ".binding." + key, original, current, administrative, "BINDING_IDENTITY_DIFFERS_SEMANTICS_COMPARED_SEPARATELY")
    admission = report.get("read_admission", {})
    if admission.get("status") != "current_accepted" or admission.get("reference") != reference:
        qualification.append(_entry(prefix + ".original_result.read_admission", "CURRENT_OWNER_ACCEPTED_READ_NOT_SUPPLIED"))
    elif report.get("read_admission_observation") == "captured_historical_R7":
        qualification.append(_entry(prefix + ".original_result.read_admission", "R7_CAPTURE_IS_HISTORICAL_NOT_A_NEW_CURRENT_OWNER_READ"))
    if slot["project_use"].get("current_snapshot_qualified") is not True:
        qualification.append(_entry(prefix + ".current_freeze.use", "CURRENT_FREEZE_USE_BINDING_NOT_ATTACHED",
                                    execution.get("accepted_record"), slot["project_use"]["status"]))
    if scenario["current_snapshot_use"].get("status") != "qualified":
        qualification.append(_entry(prefix + ".current_freeze.terminal", "CURRENT_FREEZE_TERMINAL_PERMISSION_NOT_ATTACHED",
                                    {"semantic_rule": context["end_of_study_scenario"], "scope_ref": execution.get("accepted_record")},
                                    scenario["current_snapshot_use"]))
    i.need(obj["module_D"]["included_in_cumulative"] is False, "ORIGINAL_D_MUST_REMAIN_SEPARATE")
    return {"role": role, "member_record_id": member, "input_sha256": i.sha(i.canonical(actual)),
        "scientific_status": "kernel_operands_and_event_rules_equal" if not differences else "different",
        "scientific_differences": differences, "administrative_differences": administrative,
        "qualification_gaps": qualification, "reuse_qualification_issued": False,
        "original_result_reference": copy.deepcopy(reference), "original_result_bytes": len(raw),
        "original_numeric_value_lexeme": str(obj["cumulative_excluding_D"].get("value")),
        "quantity_consumption": quantity, "factor_consumption": factors,
        "scientific_vector": {"conversion_route": "identity", "effective_conversion_parameters": [],
            "source_binding": copy.deepcopy(binding), "source_method_marker": source_marker,
            "service_life": life, "replacement_event_years": event_years,
            "study_period_years": scenario["study_period_years"], "initial_year": scenario["material_in_service_start_year"],
            "original_terminal_rule": context["end_of_study_scenario"], "event_rules": copy.deepcopy(RULES)},
        "observation_and_permission_boundary": {"snapshot_pin": copy.deepcopy(actual["snapshot"]["pin"]),
            "observed_at_utc": actual["observed_at_utc"], "original_snapshot_id": context["snapshot_id"],
            "native_area": copy.deepcopy(slot["effective_parameters"]["native_area"]),
            "layer_widths": copy.deepcopy(slot["effective_parameters"]["layer_widths"]),
            "kernel_uses_area_or_layer_width_on_identity_route": False,
            "retained_project_use_conditions": copy.deepcopy(slot["project_use"]["retained_conditions"]),
            "original_owner_acceptance_ref": copy.deepcopy(execution.get("accepted_record")),
            "original_owner_claim_scope": copy.deepcopy(execution.get("claim_scope")),
            "original_terminal_coverage": copy.deepcopy(obj["terminal_coverage"]),
            "original_human_context_ref": copy.deepcopy(context.get("retained_lifecycle_context_ref", context.get("project_context_ref"))),
            "current_human_context_pin": copy.deepcopy(scenario["human_context_pin"]),
            "original_source_scenario_binding_ref": copy.deepcopy(context.get("source_scenario_binding_ref")),
            "current_terminal_permission": copy.deepcopy(scenario["current_snapshot_use"]),
            "D": {"original_status": obj["module_D"]["status"], "included_in_cumulative": False,
                  "current_source_raw": copy.deepcopy(profile["common_ENV"]["factors"]["D"]["selected_factor"])}},
        "fixture_only": fixture_only, "effects": copy.deepcopy(EFFECTS)}


def compare_scientific_member(actual_inputs, *, role, candidate_member, original_report, retained_evidence=None):
    """Compare one explicitly frozen member; return diagnostics, never a grant."""
    i.validate_actual_inputs(actual_inputs)
    owned = retained_evidence is None
    evidence = retained_evidence or i.RetainedEvidence()
    try:
        contract = _contract(evidence)
        slot, binding, profile, candidate, _ = _registry(evidence, actual_inputs, role, candidate_member)
        i.need(original_report["reference"] == candidate["reference"], "EXACT_REGISTERED_ORIGINAL_RESULT_REFERENCE_REQUIRED")
        result = _inspect(actual_inputs, slot, binding, profile, original_report, contract, fixture_only=False)
        result["contract_evidence"] = contract
        provenance = candidate["provenance"]
        if "owner_use_pin" in provenance:
            owner = i.document(evidence.read(provenance["owner_use_pin"]))
            i.need(owner["decision"] == "accepted" and owner["request_sha256"] == candidate["reference"]["input_sha256"],
                   "EXACT_RETAINED_MEMBER_OWNER_USE_MISMATCH")
            result["retained_member_owner_use_pin"] = copy.deepcopy(provenance["owner_use_pin"])
            result["retained_member_owner_use"] = {key: copy.deepcopy(owner[key]) for key in
                ("acceptance_id", "decision", "request_sha256", "method_binding", "claim_scope", "object_terminal_coverage")}
        evidence.replay()
        return result
    finally:
        if owned:
            evidence.close()


def inspect_scientific_input_reuse(actual_inputs, *, original_reports=(), retained_evidence=None):
    """Inspect all eight explicit frozen members, optionally with fresh reads.

    Reports use the existing matcher shape plus optional member_record_id.
    Missing reports are read from exact R7 original pins and labelled historical.
    No report's value selects a member, profile, quantity, or scenario input.
    """
    i.validate_actual_inputs(actual_inputs)
    owned = retained_evidence is None
    evidence = retained_evidence or i.RetainedEvidence()
    try:
        supplied = {}
        for report in original_reports:
            role = report["role"]
            slot = next(row for row in actual_inputs["slots"] if row["role"] == role)
            member = report.get("member_record_id", slot["source_binding"]["member_record_id"])
            i.need((role, member) not in supplied, "DUPLICATE_ORIGINAL_MEMBER_REPORT")
            _selected(actual_inputs, role, member)
            supplied[role, member] = report
        results = []
        for slot in actual_inputs["slots"]:
            for selected in slot["selected_package"]["members"]:
                role, member = slot["role"], selected["member_record_id"]
                _, _, _, candidate, ranges = _registry(evidence, actual_inputs, role, member)
                report = supplied.get((role, member))
                if report is None:
                    report = _historical_report(candidate, ranges, role, evidence)
                results.append(compare_scientific_member(actual_inputs, role=role, candidate_member=member,
                    original_report=report, retained_evidence=evidence))
        evidence.replay()
        return {"schema_version": SCHEMA, "input_sha256": i.sha(i.canonical(actual_inputs)),
            "member_count": len(results), "members": results,
            "scientific_status": "all_kernel_operands_and_event_rules_equal" if all(not r["scientific_differences"] for r in results) else "differences_present",
            "qualified_result_references": [], "reuse_qualification_issued": False,
            "conclusion_ceiling": "Operand/event semantic comparison only; binding and scoped owner permission remain separate.",
            "effects": copy.deepcopy(EFFECTS)}
    finally:
        if owned:
            evidence.close()


def compare_scientific_member_fixture(actual_inputs, *, role, candidate_member, original_report, profile, method_binding):
    """Explicit synthetic fixture seam; cannot create a production reference."""
    slot, binding = _selected(actual_inputs, role, candidate_member)
    return _inspect(actual_inputs, slot, binding, profile, original_report,
                    {"method_binding": _method(method_binding)}, fixture_only=True)
