"""Fixed B0 from the original qualified year-zero service ledger, version2.

Only actual cashflows are counted, never the category/event views. Neither a
KG300 guess nor a new user amount is an input. Unknown coverage stays typed.
"""
from __future__ import annotations

import copy
import json
from fractions import Fraction

from standard_sensitivity_r1.contracts import FIXED_METHOD, FIXED_BASIS, RELATIVE_METHOD, digest, need


def _record_ref(value, kind):
    raw = json.dumps(value, ensure_ascii=False, sort_keys=True, allow_nan=False, separators=(",", ":")).encode()
    return {"record_id": kind + ":sha256:" + digest(value), "bytes": len(raw), "sha256": digest(value)}


def _matches(row, selector):
    if "cashflow_id" in selector:
        return row.get("cashflow_id") == selector["cashflow_id"]
    ids = selector.get("line_ids")
    return (type(ids) is list and bool(ids) and set(ids) <= set(row.get("line_ids", [])) and
            row.get("event_id") == selector.get("event_id"))


def plan_fixed_initial(*, original_result, profile, scope_object_tokens, inclusion_bindings=(), detailed_plans=(), project_shared_base=False):
    from lcc_service_cashflow_r1.arithmetic_from_eco_r7 import decimal, lexeme
    need(profile.get("method_id") in (FIXED_METHOD, RELATIVE_METHOD) and profile.get("eligible_basis") == FIXED_BASIS,
         "FIXED_INITIAL_BASE_EXPLICIT_SUCCESSOR_PROFILE_REQUIRED")
    from .project_rates import validate_maintenance_profile
    validate_maintenance_profile(profile)
    need(type(scope_object_tokens) in (list, tuple) and bool(scope_object_tokens),
         "FIXED_INITIAL_BASE_EXACT_ASSESSMENT_OBJECT_SCOPE_REQUIRED")
    all_flows = original_result["cashflows"]
    initial = [row for row in all_flows if row.get("purpose") == "main_lcc" and
        row.get("event_kind") == "initial_installation" and row.get("category") in ("initial_installation", "scaffolding")]
    if project_shared_base:
        need(original_result.get('cost_attribution', {}).get('level') == 'project'
            and original_result.get('cost_scope') == 'building_scaffold_work_package_only'
            and initial and all(row.get('category') == 'scaffolding' for row in initial),
            'FIXED_INITIAL_BASE_EXACT_PROJECT_SHARED_SCOPE_REQUIRED')
    else:
        need(any(row.get("category") == "initial_installation" for row in initial),
             "FIXED_INITIAL_BASE_QUALIFIED_MATERIAL_INSTALLATION_COST_REQUIRED")
    events = [row for row in original_result["cost_summary"].get("events", []) if row.get("kind") == "initial_installation"]
    need(events and all(not row.get("cost", {}).get("missing_inputs") for row in events),
         "FIXED_INITIAL_BASE_INITIAL_EVENT_COVERAGE_OR_ACCESS_DECISION_UNAVAILABLE")
    excluded, included_refs = set(), []
    for binding in inclusion_bindings:
        included = [row for row in initial if _matches(row, binding.get("included", {}))]
        container = [row for row in initial if _matches(row, binding.get("container", {}))]
        need(len(included) == len(container) == 1 and included[0] is not container[0] and
             included[0]["category"] == "scaffolding" and container[0]["category"] == "initial_installation",
             "FIXED_INITIAL_BASE_EXACT_INCLUDED_SERVICE_AND_CONTAINER_REQUIRED")
        operations = set(included[0].get("operations", []))
        need(operations and operations <= set(container[0].get("source_scope", {}).get("included_operations", [])) and
             set(included[0].get("object_tokens", [])) <= set(container[0].get("object_tokens", [])) and
             binding.get("evidence_refs"), "FIXED_INITIAL_BASE_INCLUDED_COVERAGE_NOT_SOURCE_BOUND")
        excluded.add(included[0]["cashflow_id"])
        included_refs.append({"included_cashflow_id": included[0]["cashflow_id"],
            "container_cashflow_id": container[0]["cashflow_id"], "evidence_refs": copy.deepcopy(binding["evidence_refs"])})
    from .canonical_lcc_kernel import installation_access_overlaps
    need(not installation_access_overlaps([row for row in initial if row["cashflow_id"] not in excluded]),
         "FIXED_INITIAL_BASE_UNAVAILABLE_OVERLAP_UNKNOWN")
    groups = {}
    for row in initial:
        if row["cashflow_id"] in excluded:
            continue
        need(row.get("status") == "calculated" and not row.get("missing_inputs") and
             row.get("event_year") == "0" and row.get("timing", {}).get("t_years") == "0" and
             row.get("present_value") is not None and row.get("currency") == "EUR" and row.get("net_basis") == "net",
             "FIXED_INITIAL_BASE_KNOWN_NET_YEAR0_COST_REQUIRED_NO_ZERO_DEFAULT")
        objects = row.get("object_tokens")
        coverage = row.get("coverage")
        need(type(objects) is list and bool(objects) and set(objects) <= set(scope_object_tokens) and
             type(coverage) is list and bool(coverage) and row.get("source_refs"),
             "FIXED_INITIAL_BASE_SCOPE_COVERAGE_OR_ORIGINAL_COST_EVIDENCE_REQUIRED")
        need(all(item.get("object_token") in objects and item.get("scope_id") and
                 item.get("fraction") is not None and 0 < decimal(item["fraction"]) <= 1
                 for item in coverage), "FIXED_INITIAL_BASE_EXACT_NONOVERLAPPING_SERVICE_COVERAGE_REQUIRED")
        decimal(row["present_value"])
        if row["category"] == "scaffolding":
            need(row.get("access_package_id") and row.get("physical_event_id") and row.get("operations"),
                 "FIXED_INITIAL_BASE_ACTUAL_SHARED_WORK_PACKAGE_REQUIRED")
            for container in initial:
                if container["category"] == "initial_installation" and set(row["operations"]) & set(container.get("source_scope", {}).get("included_operations", [])):
                    need(not set(objects) & set(container.get("object_tokens", [])),
                         "FIXED_INITIAL_BASE_POSSIBLY_BUNDLED_ACCESS_NEEDS_EXACT_COVERAGE_BINDING")
            key = (row["physical_event_id"], row["access_package_id"], tuple(sorted(row["operations"])),
                row.get("service_id"), row.get("service_version"), digest(coverage))
        else:
            key = (row["cashflow_id"],)
        signature = digest({name: row.get(name) for name in ("category", "base_amount", "nominal_amount", "present_value", "timing", "source_scope")})
        old = groups.get(key)
        need(old is None or old["signature"] == signature, "FIXED_INITIAL_BASE_CONFLICTING_SHARED_SERVICE_COST")
        if old is None:
            groups[key] = {"signature": signature, "row": row, "refs": [], "ids": []}
        groups[key]["refs"].append(_record_ref(row, "original-qualified-cashflow"))
        groups[key]["ids"].append(row["cashflow_id"])
    cells = []
    initial_refs = []
    total = Fraction(0)
    for key, group in sorted(groups.items(), key=lambda item: str(item[0])):
        row = group["row"]
        amount = decimal(row["present_value"])
        total += amount
        initial_refs.extend(group["refs"])
        cells.append({"scope_id": "fixed-initial-service:" + digest(key), "year0_net_amount_lexeme": lexeme(amount),
            "original_cost_ref": group["refs"][0], "original_cashflow_ids": group["ids"]})
    valuation_dates = {group["row"]["timing"].get("valuation_date") for group in groups.values()}
    relative = profile["method_id"] == RELATIVE_METHOD
    if relative:
        from standard_sensitivity_r1.relative import validate_clock
        validate_clock(profile)
        for group in groups.values():
            timing = group["row"]["timing"]
            validate_clock(timing)
            need(timing.get("valuation_date") is None and timing.get("valuation_study_year") == "0" and
                 timing.get("t_years") == "0" and timing.get("tau_years") == "0",
                 "FIXED_INITIAL_BASE_RELATIVE_YEAR0_REQUIRED")
    need(len(valuation_dates) == 1 and (relative or None not in valuation_dates), "FIXED_INITIAL_BASE_ONE_ACCEPTED_VALUATION_DATE_REQUIRED")
    basis = {"basis_kind": FIXED_BASIS, "version": "2.0", "frozen_input_ref": copy.deepcopy(original_result["frozen_input_ref"]),
        "scope_object_tokens": sorted(scope_object_tokens), "valuation_date": next(iter(valuation_dates)),
        "cells": cells, "included_coverage_refs": included_refs, "B0_lexeme": lexeme(total), "unit": "EUR"}
    if relative:
        from standard_sensitivity_r1.relative import CLOCK
        basis.update(CLOCK, valuation_study_year="0", price_basis="original_unadjusted")
    if project_shared_base:basis["attribution_level"] = "project"
    basis_ref = _record_ref(basis, "fixed-initial-base")
    # A detailed plan must name the actual derived cells or original cost refs;
    # the Owner supplies its accepted same-coverage mapping, never a numeric UI.
    replaced = {}
    for detail in detailed_plans:
        need(detail.get("coverage_services") == ["inspection", "maintenance"] and detail.get("qualification_ref"),
             "FIXED_INITIAL_BASE_PARTIAL_DETAILED_COVERAGE_NEEDS_QUALIFIED_ALLOCATION")
        selected = detail.get("scope_ids", [])
        need(selected and set(selected) <= {row["scope_id"] for row in cells},
             "FIXED_INITIAL_BASE_DETAILED_SCOPE_NOT_BOUND_TO_ORIGINAL_INITIAL_COSTS")
        years = detail.get("replaces_estimate_years")
        need(type(years) is list and years and len(set(years)) == len(years) and
             all(type(year) is int and 1 <= year <= 50 for year in years), "FIXED_INITIAL_BASE_DETAILED_YEARS_REQUIRED")
        for scope_id in selected:
            for year in years:
                need((scope_id, year) not in replaced, "FIXED_INITIAL_BASE_OVERLAPPING_DETAILED_MAINTENANCE")
                replaced[scope_id, year] = detail["plan_ref"]
    estimate = [{"scope_id": cell["scope_id"], "year": year, "year0_cost_ref": cell["original_cost_ref"],
        "year0_net_amount_lexeme": cell["year0_net_amount_lexeme"], "annual_fraction_lexeme": "0.001",
        "tau_years_lexeme": str(year), "t_years_lexeme": str(year), "purpose": "main_lcc"}
        for cell in cells for year in profile["payment_years"] if (cell["scope_id"], year) not in replaced]
    later = [_record_ref(row, "excluded-later-event-cashflow") for row in all_flows if row.get("event_kind") in ("replacement", "terminal")]
    fixed = {**basis, "initial_cost_refs": initial_refs, "excluded_later_event_refs": later,
        "fixed_within_frozen_assessment": True, "reason": None}
    plan = {"schema_version": "mas-primary-fixed-initial-maintenance-plan/" + ("4.0" if relative else "2.0"), "method_id": profile["method_id"],
        "status": "prepared_for_original_owner_qualification", "profile_id": profile["profile_id"],
        "profile_version": profile["profile_version"], "valuation_date": basis["valuation_date"], "basis_ref": basis_ref,
        "estimate_flows": estimate, "detailed_plans": copy.deepcopy(list(detailed_plans)),
        "replaced_estimate_coverage": [{"scope_id": key[0], "year": key[1], "detailed_plan_ref": ref} for key, ref in sorted(replaced.items())],
        "fixed_base": fixed, "included_charge_exclusions": sorted(excluded),
        "calculation_started": False, "qualification_created": False, "Store_called": False}
    if relative:
        from standard_sensitivity_r1.relative import CLOCK
        plan.update(CLOCK, valuation_study_year="0")
    plan["plan_sha256"] = digest(plan)
    return plan
