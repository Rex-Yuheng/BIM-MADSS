"""Finite research scenarios. Definitions supply no scientific qualification."""
from __future__ import annotations

import copy

from .contracts import METHOD, FIXED_METHOD, FIXED_BASIS, REGIONAL_METHOD, RELATIVE_METHOD, need

_HUMAN_METHOD = {"record_id": "HUMAN_APPROVED_MAS_STANDARD_SENSITIVITY_NO_MANUAL_VALUES_IMPLEMENTATION_20261022_R1",
    "bytes": 13283, "sha256": "6b38e93b416be47c3e65d68c5994a3baa4418ab1c697fdd5fdf9a77d43172495"}
_S6 = {"source_id": "S6", "name": "DGNB ECO1.1 Version 2023",
    "bytes": 928419, "sha256": "a6f15b58cf89eac02b62920cdef51358ffbb15d1487a572e39f8adec432d89f2",
    "locator": "PDF pages 16, 19, 34", "use": "Verified 2023 source; research reference, no certification claim"}
_S7 = {"source_id": "S7", "name": "DGNB VORABFASSUNG 2023.2",
    "bytes": 8430100, "sha256": "905a2c290264ed26f64b2dd04d997cb77d54652b8a5c35108657fbf341974640",
    "locator": "pages 193-194, 209", "use": "Verified prepublication source; final 2023.2 ECO text remains unverified"}


def _definition(profile_id, label, growth, sources, role):
    return {"profile_id": profile_id, "profile_version": "1.0", "label": label,
        "role": role, "method_id": METHOD, "study_period_years": 50,
        "currency": "EUR", "tax_basis": "net", "rate_basis": "nominal",
        "annual_growth_rate_lexeme": growth, "annual_discount_rate_lexeme": "0.03",
        "compounding": "annual_effective", "annual_maintenance_fraction_lexeme": "0.001",
        "maintenance_purpose": "main_lcc", "eligible_basis": "attributable_in_scope_KG300_year0_net_cost",
        "payment_years": list(range(1, 51)), "payment_timing": "year_end",
        "payment_date_rule": "valuation_anniversary_last_valid_day_of_month",
        "growth_time_origin": "qualified_year0_cost_basis", "discount_time_origin": "valuation_date",
        "numeric_policy": "exact_fraction_annual_basis_then_original_nominal_decimal60_half_even",
        "detailed_plan_rule": "replace_exact_overlapping_estimate_coverage_never_add_both",
        "changed_dependencies": ["ECO_economic_profile", "primary_maintenance_method"],
        "unchanged_dependencies": ["accepted_ENV", "project_quantities", "functional_background", "shared_event_calendar"],
        "source_evidence": copy.deepcopy(sources), "human_method_ref": copy.deepcopy(_HUMAN_METHOD),
        "hypothesis_not_project_fact": True, "qualification_created": False,
        "historical_method_replaced": False, "user_numeric_entry_required": False}


_PROFILES = (
    _definition("MAS-NOMINAL-3G-3D-KG300-0P1-50Y", "Research baseline: 3% growth / 3% discount", "0.03", [_S6, _S7], "reference_baseline"),
    _definition("MAS-NOMINAL-2G-3D-KG300-0P1-50Y", "Reference scenario: 2% growth / 3% discount", "0.02", [_S6], "single_factor_growth_reference"),
)


def _fixed_definition(original, growth):
    value = copy.deepcopy(original)
    value.update(profile_id="MAS-NOMINAL-" + growth + "G-3D-FIXED-INITIAL-BASE-0P1-50Y",
        profile_version="2.0", method_id=FIXED_METHOD, eligible_basis=FIXED_BASIS,
        fixed_base=True, basis_derivation_version="2.0",
        initial_year0_costs_under_rate_sensitivity="retain_original_frozen_year0_amounts",
        base_composition=["year0_material_installation_net", "unique_initial_construction_scaffolding_net_not_already_included"],
        excluded_base_events=["replacement", "terminal"],
        base_reset_by_later_events=False,
        Mittel_definition="Estimated material supply-and-installation service cost based on SIRADOS market reference prices",
        Mittel_price_boundary="Mittel is the original net unit price for the described service; compatible actual quantity produces its cost estimate",
        research_adaptation="Explicit assessed-scope research adaptation informed by DGNB; no certification or material-specific measured maintenance claim",
        human_method_ref={"record_id": "HUMAN_APPROVED_FIXED_INITIAL_INSTALL_SCAFFOLD_MAINTENANCE_BASE_AND_MITTEL_DEFINITION_20261022_R1",
            "bytes": 17547, "sha256": "e7fe6c3a0020ca2f294b43427cb21dbe7326423c699ab01bb20600f49b94bca4"})
    return value


_FIXED_PROFILES = (_fixed_definition(_PROFILES[0], "3"), _fixed_definition(_PROFILES[1], "2"))


def _regional_definition(original):
    value = copy.deepcopy(original)
    value.update(profile_version="3.0", method_id=REGIONAL_METHOD,
        input_price_basis="original_unadjusted", B0_price_basis="unregionalized",
        regional_factor_rule="qualified_same_scope_common_positive_factor_at_main_lcc_total_once",
        regional_factor_value_source="exact_original_owner_bound_data_and_use_qualification_no_default",
        regional_factor_scenario_rule="retain_same_qualified_factor_and_scope_for_economic_rate_scenarios",
        human_regional_method_ref={"record_id": "HUMAN_DIRECTED_MAS_UNIFIED_REGIONAL_SERVICE_FROZEN_INPUT_FULL_CHAIN_CLOSURE_20261022_R1",
            "bytes": 21138, "sha256": "4790e895cbfd4b8a14fae183d88add187dd1e0b210b7c1478ef2580c475069de"})
    return value


_REGIONAL_PROFILES = tuple(_regional_definition(profile) for profile in _FIXED_PROFILES)


def _relative_definition(original):
    value = copy.deepcopy(original)
    value.update(profile_version="4.0", method_id=RELATIVE_METHOD,
        time_basis="relative_study_years", origin="initial_installation", assessment_scope="new_design",
        calendar_dates_required=False, valuation_study_year="0",
        payment_date_rule="relative_study_year_end", growth_time_origin="qualified_original_quote_as_research_year0_reference",
        discount_time_origin="initial_installation_study_year0",
        source_price_period_rule="retain_original_quote_year_month_and_exact_qualified_comparability",
        building_price_index_required=False, existing_building_age_reset=False)
    return value


_CURRENT_PROFILES = tuple(_relative_definition(profile) for profile in _REGIONAL_PROFILES)


def list_standard_profiles():
    """Read-only descriptions and explicit values; no source/Store/Run port."""
    return {"schema_version": "mas-standard-sensitivity-catalogue/1.0",
        "profiles": copy.deepcopy(list(_CURRENT_PROFILES)), "selection_starts_calculation": False,
        "advanced_numeric_override": False,
        "unavailable_families": [
            {"family": "lifetime_and_events", "reason": "EXACT_SOURCE_PERMITTED_LIFETIME_VALUES_AND_EVENT_BINDINGS_REQUIRED"},
            {"family": "prices_and_regionalization", "reason": "EXACT_ELIGIBLE_SOURCE_VALUES_AND_SINGLE_ADJUSTMENT_BINDING_REQUIRED"},
            {"family": "scaffolding_and_shared_work", "reason": "EXACT_COHERENT_OBJECT_QUANTITY_DURATION_AND_SHARING_SCENARIOS_REQUIRED"}],
        "claim_ceiling": "finite_research_definitions_not_adopted_profiles_or_calculated_results"}


def resolve_standard_profile(profile_id, profile_version):
    matches = [item for item in (*_PROFILES, *_FIXED_PROFILES, *_REGIONAL_PROFILES, *_CURRENT_PROFILES) if item["profile_id"] == profile_id and
               item["profile_version"] == profile_version]
    need(len(matches) == 1, "SENSITIVITY_EXACT_STANDARD_PROFILE_VERSION_NOT_FOUND")
    return copy.deepcopy(matches[0])
