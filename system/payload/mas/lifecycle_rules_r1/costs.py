"""Purpose-limited ECO extension over the unchanged original pure arithmetic."""
from __future__ import annotations

import copy
from fractions import Fraction

from .contracts import InputUnavailable, digest, fact, lexeme, need, number, references, result_number, text
from .events import verify_event_plan
from .nominal import paired_nominal_cashflow

_CATEGORIES = {"initial", "replacement_installation", "temporary_reinstall",
               "limited_removal", "disposal", "access", "terminal"}


def _physical_key(service):
    """Same slot/year is insufficient: all actual service coordinates matter."""
    physical_id = text(service.get("physical_service_id"), "EXPLICIT_PHYSICAL_SERVICE_ID_REQUIRED")
    if service.get("category") == "access":
        return ("access", physical_id, *[text(service.get(key), "EXACT_CONTINUOUS_ACCESS_PACKAGE_REQUIRED")
            for key in ("access_package_id", "work_zone_id", "access_system_id", "continuous_window_id")],
            text(service.get("operation")))
    return ("event", text(service.get("event_id")), physical_id, text(service.get("operation")))


def _event_coverage(plan, service):
    category, event_id = service.get("category"), service.get("event_id")
    need(category in _CATEGORIES, "MAIN_COST_CATEGORY_NOT_SUPPORTED_NO_MAINTENANCE_OR_REPAIR")
    if category == "initial" or category == "access" and event_id == "initial":
        need(event_id == "initial" and service.get("year_lexeme") == "0", "INITIAL_COST_YEAR_ZERO_ONCE_REQUIRED")
        return {(row["slot_instance_id"], row["region_atom_id"]): row for row in plan["initial"]}
    if category == "terminal" or category == "access" and event_id == "terminal":
        need(event_id == "terminal" and service.get("year_lexeme") == "50", "TERMINAL_COST_MUST_USE_STILL_IN_PLACE_COHORTS")
        return {(row["slot_instance_id"], row["region_atom_id"]): row for row in plan["terminal"]["cohorts"]}
    event = next((row for row in plan["events"] if row["event_id"] == event_id), None)
    need(event is not None and event["year_lexeme"] == service.get("year_lexeme"), "COST_EVENT_NOT_IN_SHARED_CALENDAR")
    covered = {}
    for row in event["transitions"]:
        replacing = row["new_A1A3_required"]
        if category == "replacement_installation" and not replacing:
            continue
        if category == "temporary_reinstall" and "reinstall" not in row["dispositions"]:
            continue
        if category in {"limited_removal", "disposal"} and not replacing and "reinstall" not in row["dispositions"]:
            continue
        cohort = row["after_cohort"] if category in {"replacement_installation", "temporary_reinstall", "access"} else row["before_cohort"]
        covered[(row["slot_instance_id"], row["region_atom_id"])] = {**cohort, "quantity": row["quantity"]}
    return covered


def _validate_service(plan, service):
    need(type(service) is dict, "EXPLICIT_PURPOSE_SERVICE_REQUIRED")
    references(service.get("source_refs"))
    need(service.get("event_set_sha256") == plan["event_set_sha256"], "ECO_MUST_USE_IDENTICAL_ENV_SHARED_EVENT_HASH")
    need(service.get("context_sha256") == plan["context_sha256"], "COST_CONTEXT_CHANGED")
    application = fact(service.get("application"), purpose=service.get("purpose"))
    coverage = _event_coverage(plan, service)
    regions = service.get("regions")
    need(type(regions) is list and regions, "EXPLICIT_SERVICE_REGION_COVERAGE_REQUIRED")
    keys = [(row.get("slot_instance_id"), row.get("region_atom_id")) for row in regions]
    need(len(set(keys)) == len(keys) and set(keys) <= set(coverage), "SERVICE_REGION_OUTSIDE_PHYSICAL_EVENT")
    need(set(keys) == {tuple(row) for row in application.get("covered_region_keys", [])}, "QUALIFIED_SERVICE_REGION_COVERAGE_MISMATCH")
    materials = {coverage[key]["material_version"] for key in keys}
    need(materials <= set(application.get("material_versions", [])), "SERVICE_MATERIAL_OR_PHYSICAL_SPEC_NOT_QUALIFIED")
    profile = service.get("source_profile")
    need(type(profile) is dict and service.get("operation") in profile.get("operations", []), "SOURCE_SERVICE_OPERATION_NOT_PERMITTED")
    need(application.get("source_profile_sha256") == digest(profile), "SERVICE_USE_NOT_BOUND_TO_EXACT_SOURCE_PROFILE")
    grain = profile.get("physical_scope_kind")
    need(grain == application.get("physical_scope_kind"), "SOURCE_SERVICE_GRAIN_AND_USE_MISMATCH")
    if grain == "whole_wall_indivisible":
        need(service.get("category") == "terminal" and set(keys) == set(coverage)
             and application.get("purpose") == "terminal_whole_wall_retirement",
             "INDIVISIBLE_WHOLE_WALL_PRICE_CANNOT_PRICE_LIMITED_SERVICE")
    else:
        need(grain == "explicit_region_set", "EXPLICIT_SOURCE_SERVICE_PHYSICAL_GRAIN_REQUIRED")
    need(service.get("purpose") in application.get("permitted_purposes", []), "INTERIM_TERMINAL_SERVICE_USE_NOT_QUALIFIED")
    references(profile.get("source_refs"))
    references(application.get("review_refs"))
    references(application.get("nonrevocation_refs"))
    need(profile.get("source_amount_field") == "Mittel" and profile.get("net_basis") == "net"
         and profile.get("currency") == "EUR", "ORIGINAL_NET_MITTEL_SERVICE_TOTAL_REQUIRED")
    return coverage


def unique_physical_services(*, plan, services):
    """T04: exact disjoint region union precedes pricing, including shared access.

    Distinct zones, access systems and continuous windows stay separate. Changed
    prices/uses/billing within the same physical service are conflicts, not a
    cheapest-price choice. Inclusion requires the exact containing service.
    """
    verify_event_plan(plan)
    need(type(services) is tuple, "EXPLICIT_PHYSICAL_SERVICE_SET_REQUIRED")
    groups = {}
    for service in services:
        _validate_service(plan, service)
        key = _physical_key(service)
        # Access can span different causes, but its exact payment/billing window
        # and quantity must agree; it is never merged merely by event year.
        invariant = {name: service.get(name) for name in ("category", "purpose", "operation", "source_profile",
            "billing", "duration_weeks_lexeme", "timing", "year_lexeme", "included_in_physical_service_id")}
        invariant["application"] = {name: service["application"].get(name) for name in
            ("profile_id", "use_id", "purpose", "physical_scope_kind", "permitted_purposes", "use_refs")}
        if key not in groups:
            groups[key] = {"service": copy.deepcopy(service), "invariant": digest(invariant), "regions": {},
                           "application_refs": list(service["application"]["use_refs"]), "events": set()}
        group = groups[key]
        need(group["invariant"] == digest(invariant), "CONFLICTING_SAME_PHYSICAL_SERVICE_PRICE_OR_USE")
        group["events"].add(service["event_id"])
        for region in service["regions"]:
            identity = (region["slot_instance_id"], region["region_atom_id"])
            quantity = fact(region.get("billing_quantity"))
            number(quantity.get("value_lexeme"))
            previous = group["regions"].get(identity)
            need(previous is None or previous == region, "PHYSICAL_REGION_BILLING_QUANTITY_CHANGED")
            group["regions"][identity] = copy.deepcopy(region)
    result = []
    for key, group in sorted(groups.items()):
        service = group["service"]
        quantities = [row["billing_quantity"] for row in group["regions"].values()]
        units = {row["unit"] for row in quantities}
        need(len(units) == 1, "PHYSICAL_SERVICE_UNION_UNIT_MISMATCH")
        if service["category"] == "access":
            # Every region points to the same original zone quantity. Charging
            # once per slot would multiply the same scaffolding area.
            need(all(row == quantities[0] for row in quantities), "ACCESS_PACKAGE_ZONE_QUANTITY_CHANGED")
            quantity = copy.deepcopy(quantities[0])
        else:
            quantity = {**copy.deepcopy(quantities[0]),
                "value_lexeme": lexeme(sum((number(row["value_lexeme"]) for row in quantities), Fraction(0))),
                "source_refs": [ref for row in quantities for ref in row["source_refs"]]}
        service.update(quantity=quantity, regions=list(group["regions"].values()),
            physical_charge_key="physical-service:" + digest(key), covered_event_ids=sorted(group["events"]))
        result.append(service)
    ids = {row["physical_service_id"]: row for row in result}
    need(len(ids) == len(result), "PHYSICAL_SERVICE_ID_REUSED_FOR_DISTINCT_PACKAGES")
    for row in result:
        container_id = row.get("included_in_physical_service_id")
        if container_id is None:
            continue
        need(container_id in ids and container_id != row["physical_service_id"], "EXACT_INCLUDED_SERVICE_CONTAINER_REQUIRED")
        container = ids[container_id]
        need(container.get("included_in_physical_service_id") is None, "NESTED_OR_CYCLIC_SERVICE_INCLUSION_NOT_SUPPORTED")
        need(row["purpose"] in container["source_profile"].get("included_scopes", []), "DISPOSAL_OR_ACCESS_NOT_DECLARED_INCLUDED")
        covered = {(region["slot_instance_id"], region["region_atom_id"]) for region in container["regions"]}
        need({(region["slot_instance_id"], region["region_atom_id"]) for region in row["regions"]} <= covered
             and set(row["covered_event_ids"]) <= set(container["covered_event_ids"]), "INCLUDED_SERVICE_PHYSICAL_SCOPE_MISMATCH")
    return tuple(result)


def limited_service_amount(*, service, core):
    """C12/C01: call original _source/_quantity/_line with no new price math."""
    key = service["application"]["profile_id"]
    source = core.invoke("eco.source", {key: service["source_profile"]}, key)
    quantity = core.invoke("eco.quantity", service["quantity"], source)
    multiplier, basis = core.invoke("eco.period_multiplier", number(service["duration_weeks_lexeme"]), service["billing"])
    year = number(service["year_lexeme"])
    # Original real present-value core accepts integer years. Fractional-year
    # services use the explicit paired nominal branch, never round a date.
    need(year.denominator == 1, "ORIGINAL_ECO_BASE_LINE_INTEGER_EVENT_YEAR_REQUIRED")
    original_service = {**service, "service_line_id": service["service_id"],
        "charge_key": service["physical_charge_key"]}
    result = core.invoke("eco.line", original_service, source, quantity, int(year), None,
                         multiplier=multiplier, charge_basis=basis)
    return {**result, "category": service["category"], "purpose": service["purpose"],
        "event_id": service["event_id"], "covered_event_ids": service["covered_event_ids"],
        "event_set_sha256": service["event_set_sha256"], "context_sha256": service["context_sha256"],
        "physical_service_id": service["physical_service_id"], "code_dependency": core.provenance("eco.line"),
        "use_refs": service["application"]["use_refs"], "source_profile_sha256": digest(service["source_profile"]),
        "included_in_physical_service_id": service.get("included_in_physical_service_id"),
        "scientific_ready": False, "owning_acceptance_created": False}


def build_cost_ledger(*, plan, services, core, valuation_profile):
    """Keep base, nominal, original-real, maintenance and missing scopes apart."""
    lines, gaps = [], []
    valid = []
    for service in services:
        try:
            _validate_service(plan, service)
            valid.append(service)
        except (InputUnavailable, ValueError, KeyError) as error:
            gaps.append({"physical_service_id": service.get("physical_service_id"), "category": service.get("category"),
                "event_id": service.get("event_id"), "reason": getattr(error, "code", str(error)), "value": None})
    unique = unique_physical_services(plan=plan, services=tuple(valid))
    for service in unique:
        if service.get("included_in_physical_service_id") is not None:
            lines.append({"physical_service_id": service["physical_service_id"], "category": service["category"],
                "event_id": service["event_id"], "event_set_sha256": plan["event_set_sha256"],
                "status": "included_no_additional_charge", "value_lexeme": None,
                "included_in_physical_service_id": service["included_in_physical_service_id"],
                "source_refs": service["source_profile"]["source_refs"], "use_refs": service["application"]["use_refs"]})
            continue
        try:
            line = limited_service_amount(service=service, core=core)
            line["status"] = "mechanism_calculated"
            need(type(valuation_profile) is dict and valuation_profile.get("permitted_use") == "main_cost",
                 "MAINTENANCE_ONLY_RATE_NOT_MAIN_LCC")
            if valuation_profile.get("convention") == "paired_nominal":
                base = {**service["quantity"], "value_lexeme": line["value_lexeme"], "unit": "EUR",
                        "purpose": "base_net_service_amount"}
                nominal = paired_nominal_cashflow(base_amount=base, timing=service["timing"], profile=valuation_profile)
                line.update(amount_convention="paired_nominal", nominal_profile=nominal,
                    main_value_lexeme=nominal["nominal_value_lexeme"], main_present_value_lexeme=nominal["present_value_lexeme"])
            elif valuation_profile.get("convention") == "original_real":
                references(valuation_profile.get("source_refs"))
                references(valuation_profile.get("use_refs"))
                rate_lexeme = valuation_profile["r_lexeme"]
                rate = core.invoke("eco.rate", rate_lexeme)
                pv = core.invoke("eco.pv", number(line["value_lexeme"]), line["event_year"], rate)
                line.update(amount_convention="original_real", main_value_lexeme=line["value_lexeme"],
                    main_present_value_lexeme=repr(pv), original_real_profile_sha256=digest(valuation_profile))
            else:
                raise InputUnavailable("EXPLICIT_NOMINAL_PAIRED_OR_ORIGINAL_REAL_PROFILE_REQUIRED")
            lines.append(line)
        except (InputUnavailable, ValueError, KeyError) as error:
            gaps.append({"physical_service_id": service["physical_service_id"], "category": service["category"],
                "event_id": service["event_id"], "reason": getattr(error, "code", str(error)), "value": None})
    return {"schema_version": "mas-purpose-cost-ledger/1.0", "event_set_sha256": plan["event_set_sha256"],
        "context_sha256": plan["context_sha256"], "lines": lines, "unavailable": gaps,
        "status": "partial" if gaps else "mechanism_calculated", "maintenance_in_main": False,
        "repair_in_main": False, "source_prices_reconstructed": False, "scientific_ready": False,
        "owning_acceptance_created": False}


def main_cost_total(*, ledger, required_service_ids, present_value=False):
    """C13/C14. An incomplete declared scope produces no partial total."""
    need(type(required_service_ids) is tuple and required_service_ids, "EXACT_DECLARED_MAIN_COST_SCOPE_REQUIRED")
    need(len(set(required_service_ids)) == len(required_service_ids), "DUPLICATE_REQUIRED_MAIN_SERVICE")
    by_id = {row["physical_service_id"]: row for row in ledger["lines"]}
    missing = [key for key in required_service_ids if key not in by_id]
    missing.extend(row["physical_service_id"] for row in ledger["unavailable"] if row["physical_service_id"] in required_service_ids)
    if missing:
        return {"status": "unavailable", "value_lexeme": None, "unit": "EUR", "missing_service_ids": sorted(set(missing)),
            "reason": "REQUIRED_COST_SCOPE_INCOMPLETE_NO_ZERO_DEFAULT", "event_set_sha256": ledger["event_set_sha256"]}
    selected = [by_id[key] for key in required_service_ids if by_id[key]["status"] != "included_no_additional_charge"]
    need(all(by_id[key].get("included_in_physical_service_id") in required_service_ids
             for key in required_service_ids if by_id[key]["status"] == "included_no_additional_charge"),
         "INCLUDED_SERVICE_TOTAL_REQUIRES_CONTAINING_SERVICE")
    need(all(row["category"] in _CATEGORIES for row in selected), "MAINTENANCE_OR_REPAIR_CANNOT_ENTER_MAIN_LCC")
    conventions = {row["amount_convention"] for row in selected}
    need(len(conventions) <= 1, "NOMINAL_AND_REAL_RESULTS_CANNOT_SHARE_TOTAL")
    need(len({row["charge_key"] for row in selected}) == len(selected), "PHYSICAL_SERVICE_DOUBLE_CHARGE")
    field = "main_present_value_lexeme" if present_value else "main_value_lexeme"
    total = sum((result_number(row[field]) for row in selected), Fraction(0))
    return {"status": "mechanism_calculated", "value_lexeme": lexeme(total), "unit": "EUR",
        "convention": next(iter(conventions), None), "present_value": present_value,
        "required_service_ids": list(required_service_ids), "contribution_refs": [digest(row) for row in selected],
        "event_set_sha256": ledger["event_set_sha256"], "context_sha256": ledger["context_sha256"],
        "main_cost_scope_only": True, "complete_building_LCC_claim": False, "maintenance_included": False,
        "scientific_ready": False, "owning_acceptance_created": False}


def replacement_expenditure(*, ledger, event_id, required_service_ids):
    """C11: expenditure excludes access; event view retains it separately."""
    rows = [row for row in ledger["lines"] if row.get("event_id") == event_id and row["status"] != "included_no_additional_charge"]
    need(type(required_service_ids) is tuple and required_service_ids, "EXACT_REPLACEMENT_EXPENDITURE_SCOPE_REQUIRED")
    event_gaps = [row for row in ledger["unavailable"] if row.get("physical_service_id") in required_service_ids]
    included = {"replacement_installation", "temporary_reinstall", "limited_removal", "disposal"}
    expenditure = [row for row in rows if row["category"] in included]
    present = {row["physical_service_id"] for row in expenditure}
    present.update(row["physical_service_id"] for row in ledger["lines"]
                   if row.get("event_id") == event_id and row["status"] == "included_no_additional_charge")
    event_gaps.extend({"physical_service_id": key, "reason": "REQUIRED_REPLACEMENT_SERVICE_UNAVAILABLE"}
                      for key in required_service_ids if key not in present)
    expenditure = [row for row in expenditure if row["physical_service_id"] in required_service_ids]
    access = [row for row in ledger["lines"] if row.get("category") == "access"
              and event_id in row.get("covered_event_ids", []) and row["status"] != "included_no_additional_charge"]
    amount = None if event_gaps else lexeme(sum((number(row["main_value_lexeme"]) for row in expenditure), Fraction(0)))
    return {"status": "unavailable" if event_gaps else "mechanism_calculated", "event_id": event_id,
        "replacement_expenditure_lexeme": amount, "unit": "EUR", "access_added_to_expenditure": False,
        "expenditure_contribution_refs": [digest(row) for row in expenditure],
        "event_view_access_contribution_refs": [digest(row) for row in access],
        "event_set_sha256": ledger["event_set_sha256"], "unavailable": event_gaps,
        "event_view_is_separate_display_projection": True, "scientific_ready": False}
