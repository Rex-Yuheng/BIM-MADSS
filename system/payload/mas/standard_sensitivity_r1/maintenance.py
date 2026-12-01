"""Primary-purpose successor plan over qualified KG300 cells; never computes.

The old real-3% maintenance sensitivity and its annual rounding are untouched.
An Owner must qualify this new method before using the original nominal core.
"""
from __future__ import annotations

import copy
from datetime import date
from decimal import Decimal
import re

from .contracts import METHOD, PLAN, SensitivityRefusal, digest, need, pin, text, unavailable
from .profiles import resolve_standard_profile

_MONEY = re.compile(r"(?:0|[1-9][0-9]*)(?:\.[0-9]+)?\Z")
_SERVICES = {"inspection", "maintenance"}


def plan_primary_maintenance(*, basis, profile, detailed_plans=()):
    """Prepare symbolic annual flows. No amount, result or qualification is made.

    A cell is an Owner-evidenced non-overlapping KG300 cost scope. A detailed
    plan can replace the combined estimate only for an exact cell/year coverage.
    Partial service coverage needs an accepted allocation, never a guessed split.
    """
    try:
        need(type(basis) is dict, "PRIMARY_MAINTENANCE_ELIGIBLE_KG300_BASIS_REQUIRED")
        need(type(profile) is dict, "PRIMARY_MAINTENANCE_SUCCESSOR_PROFILE_REQUIRED")
        standard = resolve_standard_profile(profile.get("profile_id"), profile.get("profile_version"))
        need(profile == standard, "PRIMARY_MAINTENANCE_STANDARD_PROFILE_IMMUTABLE_NO_OVERRIDE")
        need(profile.get("method_id") == METHOD and profile.get("maintenance_purpose") == "main_lcc" and
             profile.get("annual_maintenance_fraction_lexeme") == "0.001" and
             profile.get("payment_years") == list(range(1, 51)), "PRIMARY_MAINTENANCE_SUCCESSOR_PROFILE_REQUIRED")
        need(basis.get("basis_kind") == "attributable_in_scope_KG300_year0_net_cost" and
             basis.get("currency") == "EUR" and basis.get("tax_basis") == "net",
             "PRIMARY_MAINTENANCE_EXACT_KG300_YEAR0_NET_SCOPE_REQUIRED")
        valuation = basis.get("valuation_date")
        need(type(valuation) is str and date.fromisoformat(valuation).isoformat() == valuation,
             "PRIMARY_MAINTENANCE_EXACT_YEAR0_DATE_REQUIRED")
        basis_ref = pin(basis.get("basis_ref"))
        attribution_ref = pin(basis.get("kg300_attribution_ref"))
        partition_ref = pin(basis.get("nonoverlap_coverage_ref"))
        need(type(basis.get("excluded_scope_ids")) is list,
             "PRIMARY_MAINTENANCE_EXPLICIT_EXCLUSIONS_REQUIRED")
        need(all(type(key) is str and bool(key.strip()) for key in basis["excluded_scope_ids"]) and
             len(set(basis["excluded_scope_ids"])) == len(basis["excluded_scope_ids"]),
             "PRIMARY_MAINTENANCE_EXPLICIT_EXCLUSIONS_REQUIRED")
        cells = basis.get("cells")
        need(type(cells) is list and bool(cells), "PRIMARY_MAINTENANCE_EXACT_COST_CELLS_REQUIRED")
        by_id = {}
        for cell in cells:
            need(type(cell) is dict, "PRIMARY_MAINTENANCE_EXACT_COST_CELLS_REQUIRED")
            key = text(cell.get("scope_id"), "PRIMARY_MAINTENANCE_EXACT_SCOPE_ID_REQUIRED")
            need(key not in by_id and key not in basis["excluded_scope_ids"],
                 "PRIMARY_MAINTENANCE_OVERLAPPING_OR_EXCLUDED_BASIS")
            amount = cell.get("year0_net_amount_lexeme")
            need(type(amount) is str and len(amount) <= 256 and _MONEY.fullmatch(amount) and
                 Decimal(amount).is_finite(), "PRIMARY_MAINTENANCE_KNOWN_NET_AMOUNT_REQUIRED_NO_ZERO_DEFAULT")
            pin(cell.get("original_cost_ref"))
            by_id[key] = copy.deepcopy(cell)
        replacements = {}
        need(type(detailed_plans) in (tuple, list), "PRIMARY_MAINTENANCE_DETAILED_PLAN_LIST_REQUIRED")
        for detailed in detailed_plans:
            need(type(detailed) is dict, "PRIMARY_MAINTENANCE_DETAILED_PLAN_REQUIRED")
            reference = pin(detailed.get("plan_ref"))
            pin(detailed.get("qualification_ref"))
            need(detailed.get("coverage_services") == sorted(_SERVICES),
                 "PRIMARY_MAINTENANCE_PARTIAL_SERVICE_OVERLAP_NEEDS_QUALIFIED_ALLOCATION")
            covered, years = detailed.get("scope_ids"), detailed.get("replaces_estimate_years")
            need(type(covered) is list and bool(covered) and len(set(covered)) == len(covered) and set(covered) <= set(by_id),
                 "PRIMARY_MAINTENANCE_DETAILED_COVERAGE_OUTSIDE_ELIGIBLE_BASIS")
            need(type(years) is list and bool(years) and len(set(years)) == len(years) and
                 all(type(year) is int and 1 <= year <= 50 for year in years),
                 "PRIMARY_MAINTENANCE_EXACT_DETAILED_COVERAGE_YEARS_REQUIRED")
            for key in covered:
                for year in years:
                    need((key, year) not in replacements,
                         "PRIMARY_MAINTENANCE_OVERLAPPING_DETAILED_PLANS")
                    replacements[key, year] = reference
        estimate, replaced = [], []
        for key in sorted(by_id):
            for year in profile["payment_years"]:
                if (key, year) in replacements:
                    replaced.append({"scope_id": key, "year": year, "detailed_plan_ref": replacements[key, year]})
                else:
                    estimate.append({"scope_id": key, "year": year, "year0_cost_ref": by_id[key]["original_cost_ref"],
                        "year0_net_amount_lexeme": by_id[key]["year0_net_amount_lexeme"],
                        "annual_fraction_lexeme": "0.001", "tau_years_lexeme": str(year), "t_years_lexeme": str(year),
                        "growth_time_origin": valuation, "discount_time_origin": valuation,
                        "payment_timing": "year_end", "purpose": "main_lcc"})
        result = {"schema_version": PLAN, "method_id": METHOD, "status": "prepared_for_original_owner_qualification",
            "profile_id": profile["profile_id"], "profile_version": profile["profile_version"],
            "basis_ref": basis_ref, "kg300_attribution_ref": attribution_ref, "nonoverlap_coverage_ref": partition_ref,
            "excluded_scope_ids": copy.deepcopy(basis["excluded_scope_ids"]), "valuation_date": valuation,
            "estimate_flows": estimate, "replaced_estimate_coverage": replaced,
            "detailed_plans": copy.deepcopy(list(detailed_plans)),
            "nominal_core": "lifecycle_rules_r1.nominal.paired_nominal_cashflow",
            "annual_basis_rule": "exact_eligible_year0_net_basis_times_0_001_no_annual_currency_rounding",
            "history_changed": False, "qualification_created": False, "calculation_started": False,
            "main_lcc_consumed": False, "Store_called": False}
        result["plan_sha256"] = digest(result)
        return result
    except (SensitivityRefusal, ValueError, TypeError, KeyError) as error:
        return unavailable(str(error))
