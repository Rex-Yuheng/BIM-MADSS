"""Explicit new-design research clock using the unchanged nominal arithmetic.

There is no calendar origin, inferred construction date, price index or age
reset. Source quote periods remain provenance and need their exact owned use.
The explicit kernel ports are local arguments, with no shared-global mutation.
"""
from __future__ import annotations

import copy
from fractions import Fraction

from .contracts import need

CLOCK = {"time_basis": "relative_study_years", "origin": "initial_installation",
    "study_period_years": 50, "assessment_scope": "new_design"}


def validate_clock(value):
    need(type(value) is dict and all(value.get(key) == item for key, item in CLOCK.items()),
         "LCC_EXPLICIT_NEW_DESIGN_RELATIVE_STUDY_CLOCK_REQUIRED_NO_AGE_RESET")
    need(not any(key in value for key in ("existing_building_age", "elapsed_service_years", "construction_year")),
         "LCC_EXISTING_BUILDING_AGE_CANNOT_BECOME_RELATIVE_ZERO")


def study_year_options():
    return [{"study_year": str(year), "label": "Study year " + str(year)} for year in range(1, 51)]


def maintenance_year(value):
    need(type(value) is str and value in {row["study_year"] for row in study_year_options()},
         "LCC_MAINTENANCE_OWNER_PUBLISHED_STUDY_YEAR_REQUIRED")
    return value


def validate_relative_events(events, *, user_input=False):
    from lcc_service_cashflow_r1.contracts import RELATIVE_EVENT_SET, validate_record
    validate_record(events, RELATIVE_EVENT_SET, user_input=user_input)
    validate_clock(events)
    for event in events["events"]:
        fields = event["project_fields"]
        if fields["kind"] == "maintenance":
            maintenance_year(fields["study_year"])
        else:
            need(fields["study_year"] is None, "LCC_INITIAL_REPLACEMENT_TERMINAL_YEAR_IS_ORIGINAL_OWNER_OUTPUT")


def validate_relative_operands(operands, *, allow_unavailable_services=False, source_price_reporting=False):
    from lcc_service_cashflow_r1.contracts import RELATIVE_EVENT_SET, RELATIVE_PROFILE, validate_record
    profile, events = operands["economic_profile"], operands["event_set"]
    validate_record(profile, RELATIVE_PROFILE); validate_relative_events(events)
    validate_clock(profile)
    for event in events["events"]:
        fields = event["project_fields"]
        for line in fields["services"]:
            if line["purpose"] != "main_lcc":
                continue
            service = operands["resolved_services"].get(line["service_token"])
            if service is None and allow_unavailable_services:
                continue
            need(type(service) is dict, "LCC_RELATIVE_QUALIFIED_SOURCE_SERVICE_REQUIRED")
            fact = service["price_fact"]
            use = service.get("relative_price_basis")
            from lcc_service_cashflow_r1.contracts import initial_literal_reference_eligible
            literal_initial = (source_price_reporting and initial_literal_reference_eligible(service, event, line)
                and type(use) is dict and use.get("source_price_period_literal") == fact["price_period_literal"]
                and use.get("source_price_date_state") == fact["price_date_state"])
            need(type(use) is dict and use.get("time_basis") == CLOCK["time_basis"] and
                 use.get("origin") == CLOCK["origin"] and
                 use.get("treatment") == "original_quote_as_research_year0_reference" and
                 use.get("comparability_decision") == "accepted_for_declared_same_scope_research_use" and
                 use.get("source_price_date") == fact["price_base_date"] and
                 use.get("source_price_period") == fact["price_base_period"] and
                  (fact["price_base_date"] is not None or fact["price_base_period"] is not None or literal_initial),
                 "LCC_RELATIVE_ORIGINAL_QUOTE_PERIOD_AND_OWNED_COMPARABILITY_REQUIRED")


def relative_time(profile, event, binding, line, fact):
    from lcc_service_cashflow_r1.arithmetic_from_eco_r7 import decimal, lexeme
    validate_clock(profile)
    fields = event["project_fields"]
    need(fields["occurrence_date"] is None and fields["payment_date"] is None and
         line.get("payment_date") is None and profile["valuation_date"] is None,
         "LCC_RELATIVE_CLOCK_REFUSES_CALENDAR_DATES")
    t = decimal(binding["event_year"])
    need(0 <= t <= 50, "LCC_RELATIVE_EVENT_OUTSIDE_50_YEAR_SCOPE")
    if fields["kind"] == "maintenance":
        need(lexeme(t) == maintenance_year(fields["study_year"]), "LCC_RELATIVE_MAINTENANCE_YEAR_BINDING_CONFLICT")
    return t, t, {**CLOCK, "price_base_date": fact["price_base_date"],
        "price_base_period": fact["price_base_period"], "price_period_literal": fact["price_period_literal"],
        "price_date_state": fact["price_date_state"], "occurrence_date": None,
        "payment_date": None, "valuation_date": None, "payment_study_year": lexeme(t),
        "valuation_study_year": "0", "price_reference_study_year": "0",
        "source_price_treatment": "original_quote_as_research_year0_reference",
        "year_fraction_basis": "relative_study_years", "tau_years": lexeme(t), "t_years": lexeme(t),
        "tau_fraction": {"numerator": str(t.numerator), "denominator": str(t.denominator)},
        "t_fraction": {"numerator": str(t.numerator), "denominator": str(t.denominator)},
        "time_source_refs": copy.deepcopy(binding["source_refs"])}


def relative_record_validator(value, expected):
    from lcc_service_cashflow_r1.contracts import EVENT_SET, PROFILE, RELATIVE_EVENT_SET, RELATIVE_PROFILE, validate_record
    version = {EVENT_SET: RELATIVE_EVENT_SET, PROFILE: RELATIVE_PROFILE}.get(expected, expected)
    return validate_record(value, version)


def evaluate_relative_lcc(*, allow_unavailable_services=False, source_price_reporting=False, **operands):
    from lcc_service_cashflow_r1.kernel import evaluate_lcc
    validate_relative_operands(operands, allow_unavailable_services=allow_unavailable_services,
        source_price_reporting=source_price_reporting)
    return evaluate_lcc(**operands, time_resolver=relative_time, record_validator=relative_record_validator,
        source_price_reporting=source_price_reporting)


def validate_nominal_clock(timing):
    validate_clock(timing)
    need(timing.get("payment_date") is None and timing.get("valuation_date") is None and
         timing.get("valuation_study_year") == "0" and timing.get("timing_basis_id") == "relative_study_years",
         "LCC_RELATIVE_NOMINAL_CLOCK_REQUIRED")
    t, tau = Fraction(timing["t_lexeme"]), Fraction(timing["tau_lexeme"])
    need(t == tau and 0 <= t <= 50 and timing.get("payment_study_year") == timing["t_lexeme"],
         "LCC_RELATIVE_T_AND_TAU_MUST_MATCH_EXPLICIT_RESEARCH_YEAR")
