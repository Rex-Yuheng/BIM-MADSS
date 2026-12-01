"""Cohort accounting using borrowed original ENV kernels, not a second solver."""
from __future__ import annotations

import copy
from fractions import Fraction

from .contracts import InputUnavailable, digest, fact, lexeme, need, number, references, result_number, sha, text
from .events import verify_event_plan


def _factor(factors, cohort, module, purpose, context):
    key = (cohort["material_version"], module, purpose)
    need(key in factors, "EXACT_PURPOSE_MODULE_FACTOR_UNAVAILABLE:" + ":".join(key))
    factor = fact(factors[key], purpose=purpose)
    need(factor.get("material_version") == cohort["material_version"] and factor.get("module") == module,
         "FACTOR_MATERIAL_VERSION_OR_MODULE_MISMATCH")
    text(context.get("indicator"), "EXACT_INDICATOR_BINDING_REQUIRED")
    need(factor.get("method_id") == context["method_id"] and factor.get("indicator") == context["indicator"],
         "FULL_METHOD_INDICATOR_BINDING_REQUIRED_A2_MARKER_INSUFFICIENT")
    text(factor.get("source_field_locator"), "EXACT_FACTOR_FIELD_LOCATOR_REQUIRED")
    references(factor.get("method_refs"))
    references(factor.get("review_refs"))
    references(factor.get("nonrevocation_refs"))
    text(factor.get("owner_release_id"))
    flow = factor.get("reference_flow")
    need(type(flow) is dict and text(flow.get("unit")) and number(flow.get("value_lexeme"), positive=True),
         "EXPLICIT_POSITIVE_REFERENCE_FLOW_REQUIRED")
    number(factor.get("value_lexeme"), signed=True)
    quantity = fact(cohort["quantity"])
    if factor.get("quantity_route") == "native_volume_intensity":
        need(quantity["unit"] == "m3" and quantity.get("origin_kind") == "native_revit"
             and factor["unit"] == "kgCO2eq/m3", "NATIVE_VOLUME_INTENSITY_ROUTE_MISMATCH")
    else:
        need(factor.get("quantity_route") == "declared_reference_flow", "EXPLICIT_ACCEPTED_QUANTITY_ROUTE_REQUIRED")
        if quantity["unit"] != flow["unit"]:
            reconciliation = quantity.get("quantity_reconciliation")
            need(type(reconciliation) is dict
                 and reconciliation.get("source_quantity", {}).get("unit") == quantity["unit"]
                 and reconciliation.get("declared_reference_flow", {}).get("unit") == flow["unit"],
                 "REFERENCE_FLOW_QUANTITY_UNIT_MISMATCH")
    return factor


def evaluate_environment(*, plan, factors, core, module_D_policy):
    """E03–E08: interim and terminal use remain independent source selections.

    Every product operation uses the existing owning pure kernel. The normalized
    aggregation port is a separately adopted finite cohort extension, not an
    invented original export. No density, second reference-
    flow division, transport module or Store operation is introduced here.
    """
    verify_event_plan(plan)
    context = plan["context"]
    text(context.get("method_id"), "EXACT_ENV_METHOD_BINDING_REQUIRED")
    selected_C = context.get("selected_C_modules")
    need(type(selected_C) is list and selected_C and len(set(selected_C)) == len(selected_C)
         and set(selected_C) <= {"C3", "C4"}, "EXPLICIT_APPLICABLE_C_MODULE_SET_REQUIRED")
    references(context.get("module_scope_refs"))
    need(type(factors) is dict, "EXPLICIT_PURPOSE_FACTOR_SET_REQUIRED")
    contributions, gaps = [], list(plan["unavailable"])

    def contribution(cohort, module, purpose, event_id, year, stage):
        try:
            selected = _factor(factors, cohort, module, purpose, context)
            result = core.invoke("env.module_impact", quantity=copy.deepcopy(cohort["quantity"]),
                factor=copy.deepcopy(selected), module=module, purpose=purpose)
            need(type(result) is dict and result.get("unit") == "kgCO2eq", "ORIGINAL_ENV_KERNEL_OUTPUT_UNIT_REQUIRED")
            result_number(result.get("value_lexeme"))
            row = {"cohort_id": cohort["cohort_id"], "region_atom_id": cohort["region_atom_id"],
                "slot_instance_id": cohort["slot_instance_id"], "material_version": cohort["material_version"],
                "installation_year_lexeme": cohort["installation_year_lexeme"], "event_id": event_id,
                "event_year_lexeme": year, "module": module, "purpose": purpose, "stage": stage,
                "factor_ref_sha256": digest(selected), "factor_source_refs": selected["source_refs"],
                "factor_use_refs": selected["use_refs"], "quantity_sha256": digest(cohort["quantity"]),
                "original_kernel_result": result, "code_dependency": core.provenance("env.module_impact"),
                "event_set_sha256": plan["event_set_sha256"], "scientific_ready": False}
            contributions.append({**row, "contribution_sha256": digest(row)})
        except (InputUnavailable, ValueError, KeyError) as error:
            gaps.append({"cohort_id": cohort["cohort_id"], "event_id": event_id, "module": module,
                "purpose": purpose, "stage": stage, "reason": getattr(error, "code", str(error)), "value": None})

    for row in plan["initial"]:
        contribution(row, "A1-A3", "initial_production", "initial", "0", "initial")
    for event in plan["events"]:
        for row in event["transitions"]:
            if not row["new_A1A3_required"]:
                continue  # Material retained/reinstalled, no new production or waste.
            location = {"region_atom_id": row["region_atom_id"], "slot_instance_id": row["slot_instance_id"],
                        "quantity": row["quantity"]}
            contribution({**row["after_cohort"], **location}, "A1-A3", "interim_production",
                         event["event_id"], event["year_lexeme"], "B4")
            for module in selected_C:
                contribution({**row["before_cohort"], **location}, module, "interim_retirement",
                             event["event_id"], event["year_lexeme"], "B4")
    for row in plan["terminal"]["cohorts"]:
        for module in selected_C:
            contribution(row, module, "terminal_retirement", "terminal", "50", "terminal")

    def subtotal(stage):
        rows = [row for row in contributions if row["stage"] == stage]
        failed = [row for row in gaps if row.get("stage") == stage or stage != "initial" and "stage" not in row]
        if failed:
            return {"status": "unavailable", "value_lexeme": None, "unit": "kgCO2eq", "reasons": failed}
        result = core.invoke("env.sum_impacts", values=tuple(row["original_kernel_result"] for row in rows))
        need(type(result) is dict and result.get("unit") == "kgCO2eq", "ORIGINAL_ENV_AGGREGATION_OUTPUT_REQUIRED")
        result_number(result.get("value_lexeme"))
        return {"status": "mechanism_calculated", "original_kernel_result": result,
                "value_lexeme": result["value_lexeme"], "unit": result["unit"],
                "contribution_refs": [row["contribution_sha256"] for row in rows]}

    stages = {stage: subtotal(stage) for stage in ("initial", "B4", "terminal")}
    if gaps:
        total = {"status": "unavailable", "value_lexeme": None, "unit": "kgCO2eq", "reason": "DECLARED_ENV_SCOPE_INCOMPLETE"}
    else:
        total = core.invoke("env.sum_impacts", values=tuple(row["original_kernel_result"] for row in contributions))
        need(type(total) is dict and total.get("unit") == "kgCO2eq", "ORIGINAL_ENV_TOTAL_OUTPUT_REQUIRED")
        result_number(total.get("value_lexeme"))
        total = {"status": "mechanism_calculated", **total}
    try:
        D = _separate_D(plan, factors, core, module_D_policy)
    except (InputUnavailable, ValueError, KeyError) as error:
        D = {"status": "unknown", "value_lexeme": None, "unit": "kgCO2eq",
             "reason": getattr(error, "code", str(error)), "separately_reported": True,
             "netted_into_G50": False}
    return {"schema_version": "mas-cohort-env-ledger/1.0", "context_sha256": plan["context_sha256"],
        "event_set_sha256": plan["event_set_sha256"], "contributions": contributions, "stages": stages,
        "G50": total, "Module_D": D, "unavailable": gaps, "Module_D_netted": False,
        "scope": ["A1-A3", "B4", *selected_C], "added_modules": [],
        "quantity_conversion_performed": False, "new_reference_flow_division_performed": False,
        "scientific_ready": False, "owning_acceptance_created": False, "Store_written": False}


def _separate_D(plan, factors, core, policy):
    need(type(policy) is dict and policy.get("state") in {"declared", "not_declared", "unknown"},
         "EXPLICIT_MODULE_D_STATE_REQUIRED_NOT_ZERO")
    references(policy.get("source_refs"))
    references(policy.get("use_refs"))
    if policy["state"] != "declared":
        return {"status": policy["state"], "reason": text(policy.get("reason")), "value_lexeme": None,
                "unit": "kgCO2eq", "separately_reported": True, "netted_into_G50": False}
    text(policy.get("occurrence_policy_id"), "EXPLICIT_D_OCCURRENCE_POLICY_REQUIRED")
    occurrences = policy.get("occurrences")
    need(type(occurrences) is list and occurrences, "EXACT_D_OCCURRENCE_MAPPING_REQUIRED")
    need(len({row["occurrence_id"] for row in occurrences}) == len(occurrences), "DUPLICATE_MODULE_D_OCCURRENCE")
    contributions, gaps = [], []
    for occurrence in occurrences:
        try:
            references(occurrence.get("source_refs"))
            stage = occurrence.get("stage")
            if stage == "initial":
                need(occurrence.get("event_id") == "initial", "D_OCCURRENCE_EVENT_MISMATCH")
                candidates = plan["initial"]
            elif stage == "terminal":
                need(occurrence.get("event_id") == "terminal", "D_OCCURRENCE_EVENT_MISMATCH")
                candidates = plan["terminal"]["cohorts"]
            else:
                need(stage in {"interim_retirement", "interim_production"}, "D_OCCURRENCE_PURPOSE_NOT_BOUND")
                event = next((row for row in plan["events"] if row["event_id"] == occurrence.get("event_id")), None)
                need(event is not None, "D_OCCURRENCE_EVENT_OUTSIDE_CALENDAR")
                cohort_side = "before_cohort" if stage == "interim_retirement" else "after_cohort"
                candidates = [{**row[cohort_side], "slot_instance_id": row["slot_instance_id"],
                    "region_atom_id": row["region_atom_id"], "quantity": row["quantity"]}
                    for row in event["transitions"] if row["new_A1A3_required"]]
            cohort = next((row for row in candidates if row["cohort_id"] == occurrence.get("cohort_id")
                and row["region_atom_id"] == occurrence.get("region_atom_id")), None)
            need(cohort is not None, "D_OCCURRENCE_COHORT_NOT_IN_PLACE_OR_RETIRED_HERE")
            purpose = text(occurrence.get("factor_purpose"), "D_FACTOR_PURPOSE_REQUIRED")
            selected = _factor(factors, cohort, "D", purpose, plan["context"])
            result = core.invoke("env.module_impact", quantity=copy.deepcopy(cohort["quantity"]),
                                 factor=copy.deepcopy(selected), module="D", purpose=purpose)
            need(type(result) is dict and result.get("unit") == "kgCO2eq", "MODULE_D_OUTPUT_UNIT_REQUIRED")
            result_number(result.get("value_lexeme"))
            contributions.append({"occurrence_id": occurrence["occurrence_id"], "event_id": occurrence["event_id"],
                "cohort_id": cohort["cohort_id"], "original_kernel_result": result,
                "factor_source_refs": selected["source_refs"], "factor_use_refs": selected["use_refs"]})
        except (InputUnavailable, ValueError, KeyError) as error:
            gaps.append({"occurrence_id": occurrence.get("occurrence_id"), "reason": getattr(error, "code", str(error))})
    total = None if gaps else core.invoke("env.sum_impacts", values=tuple(row["original_kernel_result"] for row in contributions))
    if total is not None:
        need(type(total) is dict and total.get("unit") == "kgCO2eq", "MODULE_D_TOTAL_OUTPUT_REQUIRED")
        result_number(total.get("value_lexeme"))
    return {"status": "unavailable" if gaps else "mechanism_calculated", "contributions": contributions,
        "value_lexeme": total["value_lexeme"] if total is not None else None, "unit": "kgCO2eq",
        "unavailable": gaps, "separately_reported": True, "netted_into_G50": False,
        "event_set_sha256": plan["event_set_sha256"]}


def coupled_delta(*, coupled, independent, comparability, plan):
    """E11: compare exact accepted inputs; preserve added AND displaced events."""
    verify_event_plan(plan)
    if independent is None or comparability is None:
        return {"status": "not_assessed", "value_lexeme": None, "unit": "kgCO2eq",
            "reason": "EXPLICIT_COMPARABLE_INDEPENDENT_BASELINE_NOT_BOUND", "baseline_ref": None}
    a, b = fact(coupled, unit="kgCO2eq"), fact(independent, unit="kgCO2eq")
    relation = fact(comparability, unit="comparison", purpose="coupled_vs_independent")
    a_scope = sha(a.get("comparison_scope_sha256"), "EXACT_COUPLED_COMPARISON_SCOPE_SHA256_REQUIRED")
    b_scope = sha(b.get("comparison_scope_sha256"), "EXACT_INDEPENDENT_COMPARISON_SCOPE_SHA256_REQUIRED")
    relation_scope = sha(relation.get("comparison_scope_sha256"), "EXACT_COMPARABILITY_SCOPE_SHA256_REQUIRED")
    need(a_scope == b_scope == relation_scope,
         "COUPLED_INDEPENDENT_METHOD_QUANTITY_TIME_SCOPE_NOT_COMPARABLE")
    need(a.get("event_set_sha256") == plan["event_set_sha256"], "COUPLED_RESULT_EVENT_SET_CHANGED")
    references(a.get("original_result_refs"))
    references(b.get("original_result_refs"))
    displaced = [ref for event in plan["events"] for row in event["transitions"] for ref in row["displaced_future_event_refs"]]
    return {"status": "mechanism_calculated", "star_delta_value_lexeme": lexeme(result_number(a["value_lexeme"]) - result_number(b["value_lexeme"])),
        "unit": "kgCO2eq", "coupled_result_refs": a["original_result_refs"], "baseline_ref": b["original_result_refs"],
        "comparability_refs": relation["use_refs"], "added_or_changed_event_refs": [digest(event) for event in plan["events"]],
        "displaced_future_event_refs": displaced, "event_set_sha256": plan["event_set_sha256"],
        "baseline_result_rewritten": False, "palette_reinterpreted_as_feasible_best_worst": False,
        "scientific_ready": False, "owning_acceptance_created": False}


def normalize_explicit_denominator(*, original_result, denominator):
    """E12 is an explicitly requested projection, never default annualization."""
    result = fact(original_result, unit="kgCO2eq")
    references(result.get("original_result_refs"))
    basis = fact(denominator, purpose="requested_result_denominator")
    need(basis.get("unit") in {"m2", "year", "m2*year"}, "QUALIFIED_DENOMINATOR_UNIT_NOT_SUPPORTED")
    result_scope = sha(result.get("result_scope_sha256"), "EXACT_RESULT_SCOPE_SHA256_REQUIRED")
    basis_scope = sha(basis.get("result_scope_sha256"), "EXACT_DENOMINATOR_RESULT_SCOPE_SHA256_REQUIRED")
    need(basis_scope == result_scope, "DENOMINATOR_RESULT_SCOPE_MISMATCH")
    text(basis.get("definition_id"), "EXACT_AREA_TIME_DEFINITION_REQUIRED_NO_NRF_BGF_SUBSTITUTION")
    divisor = number(basis.get("value_lexeme"), positive=True)
    ratio = result_number(result["value_lexeme"]) / divisor
    return {"value_lexeme": lexeme(ratio),
        "exact_ratio": {"numerator": str(ratio.numerator), "denominator": str(ratio.denominator)},
        "unit": "kgCO2eq/" + basis["unit"], "denominator_sha256": digest(denominator),
        "original_result_refs": result["original_result_refs"], "default_annualization_used": False,
        "scientific_ready": False, "owning_acceptance_created": False}
