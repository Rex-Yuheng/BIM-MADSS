"""Uninstalled ECO consumer seam; normal use needs a new exact owner contract.

The callable fixture seam invokes the original cost functions. It accepts one
slot's replacement services per actual slot event, and keeps shared access in
the original scaffolding scope. It never multiplies a wall C0 by event count.
"""
from __future__ import annotations

import copy

from eco_cost_execution_r7 import calculations as calc
from eco_cost_execution_r7.adapter import _cost_rate
from .schedule import (SCHEMA, NO_EFFECTS, ReplacementInputError, canonical,
                       fixture_boundary, need, schedule_ref, verify, _helpers)


CONSUMER_SCHEMA = "mas-eco-shared-replacement-consumer-candidate/0.1-source"
OWNER_GAP = "CURRENT_SHARED_REPLACEMENT_OWNER_CONTRACT_NOT_BOUND"


def _empty(reason, *, fixture_only):
    return {"schema_version": CONSUMER_SCHEMA, "status": "unavailable", "reason": reason,
        "fixture_only": fixture_only, "candidate_only": True, "scientific_ready": False,
        "owner_execution_qualified": False, "ECO_calculated": False, "ECO_value": None,
        "replacement": calc.scope(reason=reason), "replacement_access": calc.scope(reason=reason),
        "shared_schedule_ref": None, "fixture_arithmetic_ran": False,
        "maintenance_recomputed": False, "maintenance_in_core_objective": False,
        "maintenance_scope": "original_R5_sensitivity_unchanged_outside_this_delta",
        "access_is_separate_scaffolding_scope": True,
        "effects": copy.deepcopy(NO_EFFECTS), "blocking_reasons": [reason]}


def consume_current_replacement_candidate(*, expected_freeze_id, project_context_id):
    """Closed normal seam, deliberately unavailable until exact Root binding.

No caller raw values, paths, qualification flags, alternate owners, or fixture
payloads are accepted. Existing R5 binding does not qualify this new seam.
"""
    result = _empty(OWNER_GAP, fixture_only=False)
    if (type(expected_freeze_id) is not str or len(expected_freeze_id) != 64
            or any(char not in "0123456789abcdef" for char in expected_freeze_id)
            or type(project_context_id) is not str
            or not project_context_id.startswith("project-context-sha256:")
            or len(project_context_id) != len("project-context-sha256:") + 64
            or any(char not in "0123456789abcdef" for char in project_context_id.split(":", 1)[1])):
        result.update(status="invalid", reason="EXACT_PROJECT_AND_FREEZE_IDENTITY_REQUIRED",
                      blocking_reasons=["EXACT_PROJECT_AND_FREEZE_IDENTITY_REQUIRED"])
    result["consumer_attempt"] = {"current_owner_contract_bound": False,
        "original_R5_owner_called": False, "cost_engine_called": False}
    result["required_owner_bindings"] = [
        "exact_shared_calendar_and_current_freeze_project_context_join",
        "retained_slot_RSL_conditions_and_ENV_ECO_shared_use_scope",
        "each_due_slot_replacement_service_native_quantity_and_original_Mittel_scope",
        "same_event_access_package_and_service_inclusion_or_exclusion_decision"]
    return result


def _shared(schedule, environmental_schedule_ref, economic_schedule_ref):
    need(schedule.get("schema_version") == SCHEMA, "EXACT_SHARED_CALENDAR_SCHEMA_REQUIRED")
    verify(schedule, "schedule_sha256")
    need(schedule.get("calendar_status") == "complete" and not schedule.get("unavailable_slots"),
         "SHARED_REPLACEMENT_CALENDAR_UNAVAILABLE")
    need(schedule.get("year_50_replacement_allowed") is False
         and schedule.get("initial_year") == 0 and schedule.get("study_period_years") == 50,
         "OPEN_50_YEAR_REPLACEMENT_WINDOW_REQUIRED")
    helpers, _ = _helpers()
    adapter, env = helpers["replacement_schedule_adapter"], helpers["shared_env_evaluator_candidate"]
    same = adapter.require_shared_replacement_schedule(
        environmental_schedule_ref=environmental_schedule_ref, economic_schedule_ref=economic_schedule_ref)
    need(same == schedule_ref(schedule), "SHARED_SCHEDULE_REFERENCE_NOT_THIS_CALENDAR")
    index = {}
    for slot in schedule["slots"]:
        events, reason = env.validate_schedule(slot["schedule"], schedule["calendar_context"], slot["slot_instance_id"])
        need(reason is None, "SHARED_SLOT_CALENDAR_UNAVAILABLE")
        for event in events:
            key = (slot["slot_instance_id"], event["event_id"])
            need(key not in index, "DUPLICATE_SHARED_SLOT_EVENT")
            index[key] = {"slot": slot, "event_year": event["year"]}
    grouped = {}
    for event in schedule["known_events"]:
        year = event.get("event_year")
        need(type(year) is int and 0 < year < 50 and year not in grouped,
             "REPLACEMENT_OUTSIDE_OPEN_50_YEAR_WINDOW")
        need(event.get("event_id") == schedule["schedule_id"] + "#event-year=" + str(year),
             "EXACT_SHARED_PHYSICAL_EVENT_ID_REQUIRED")
        grouped[year] = event
    flat = {}
    for event in grouped.values():
        for affected in event["affected_slots"]:
            key = (affected["slot_instance_id"], affected["slot_event_id"])
            need(key in index and key not in flat, "SHARED_EVENT_SLOT_COVERAGE_DRIFT")
            original = index[key]
            need(event["event_year"] == original["event_year"]
                 and affected["role"] == original["slot"]["role"]
                 and affected["member_record_id"] == original["slot"]["source_binding"]["member_record_id"]
                 and affected["slot_schedule_ref"] == schedule_ref(original["slot"]["schedule"]),
                 "SHARED_EVENT_SLOT_IDENTITY_DRIFT")
            flat[key] = event["event_year"]
    need(set(flat) == set(index), "SHARED_EVENT_SLOT_COVERAGE_DRIFT")
    return index, grouped


def _replacement_packet(packet, profiles, index):
    need(type(packet) is dict and set(packet) == {"events", "source_refs"},
         "ONLY_EXPLICIT_SLOT_REPLACEMENT_SERVICES_ACCEPTED_NO_WALL_C0")
    calc.refs(packet["source_refs"])
    need(type(packet["events"]) is list, "EXACT_SLOT_REPLACEMENT_EVENTS_REQUIRED")
    seen, charges = set(), set()
    for event in packet["events"]:
        key = (event.get("slot_instance_id"), event.get("replacement_schedule_event_id"))
        need(key in index and key not in seen, "ONLY_DUE_SLOT_EVENTS_MAY_REPLACE")
        seen.add(key)
        expected = index[key]
        slot, year = expected["slot"], expected["event_year"]
        need(type(event.get("event_year")) is int and 0 < event["event_year"] < 50
             and event["event_year"] == year and event.get("role") == slot["role"]
             and event.get("member_record_id") == slot["source_binding"]["member_record_id"]
             and event.get("replacement_schedule_ref") == schedule_ref(slot["schedule"]),
             "EXACT_SLOT_REPLACEMENT_EVENT_IDENTITY_REQUIRED")
        services = event.get("services")
        need(type(services) is list and bool(services), "EXACT_REPLACEMENT_EXPENDITURE_SERVICES_REQUIRED")
        for service in services:
            need(service.get("operation") == "replacement"
                 and service.get("covered_scope_ids") == [slot["slot_instance_id"]],
                 "REPLACEMENT_SERVICE_MUST_COVER_ONLY_ITS_DUE_SLOT")
            source = calc._source(profiles, service.get("profile_key"))
            need("replacement" in source["operations"]
                 and "replacement_expenditure" in source.get("permitted_use", []),
                 "INITIAL_INSTALLATION_PRICE_DOES_NOT_GRANT_REPLACEMENT_USE")
            calc._quantity(service.get("quantity"), source)
            need(calc.text(service.get("charge_key")) and service["charge_key"] not in charges,
                 "DUPLICATE_PHYSICAL_SLOT_REPLACEMENT_CHARGE")
            charges.add(service["charge_key"])
    need(seen == set(index), "EXACT_REPLACEMENT_SERVICE_REQUIRED_FOR_EACH_DUE_SLOT_EVENT")


def _access_packet(packet, phase_durations, schedule, groups):
    need(type(packet) is dict and type(packet.get("events")) is list,
         "EXACT_REPLACEMENT_ACCESS_PLAN_REQUIRED")
    need(type(phase_durations) is dict, "EXPLICIT_PROJECT_PHASE_DURATIONS_REQUIRED")
    replacement_events = [event for event in packet["events"] if event.get("phase") == "replacement"]
    if not groups:
        need(len(replacement_events) == 1, "EXPLICIT_EMPTY_CALENDAR_ACCESS_DECISION_REQUIRED")
        event = replacement_events[0]
        need(event.get("access_required") is False and event.get("services") == []
             and event.get("no_replacement_events") is True
             and event.get("replacement_schedule_ref") == schedule_ref(schedule)
             and bool(event.get("source_refs")), "EMPTY_CALENDAR_ACCESS_DECISION_MISMATCH")
        return
    seen, covered = set(), {}
    for event in packet["events"]:
        if event.get("phase") != "replacement":
            continue
        year = event.get("event_year")
        need(type(year) is int and year in groups and 0 < year < 50,
             "ACCESS_MUST_BIND_A_DUE_SHARED_EVENT")
        group = groups[year]
        need(event.get("replacement_schedule_event_id") == group["event_id"]
             and event.get("replacement_schedule_ref") == schedule_ref(schedule),
             "ACCESS_SHARED_SCHEDULE_REFERENCE_DRIFT")
        need(type(event.get("access_required")) is bool and bool(event.get("source_refs")),
             "EXPLICIT_ACCESS_USE_DECISION_WITH_SOURCE_REQUIRED")
        affected = {item["slot_instance_id"] for item in group["affected_slots"]}
        ids = event.get("covered_slot_instance_ids")
        need(type(ids) is list and bool(ids) and len(ids) == len(set(ids)) and set(ids) <= affected,
             "ACCESS_CANNOT_SPILL_TO_UNRELATED_SLOTS")
        covered.setdefault(year, set()).update(ids)
        seen.add(year)
    need(seen == set(groups) and all(covered[year] == {
        item["slot_instance_id"] for item in groups[year]["affected_slots"]} for year in groups),
        "EXPLICIT_ACCESS_DECISION_REQUIRED_FOR_EACH_DUE_SLOT")
    # No replacement is itself a source-supported empty calendar. A complete
    # three-phase packet is still supplied explicitly; no false decisions or
    # zero-fee access packages are fabricated here.


def _reason(error):
    return str(error) if isinstance(error, ValueError) else "REPLACEMENT_CANDIDATE_INPUT_SHAPE_INVALID"


def _evaluate_owned_candidate(schedule, bundle, profiles, *, environmental_schedule_ref, economic_schedule_ref):
    """Future fixed-owner integration point; currently called by fixtures only."""
    result = _empty(None, fixture_only=True)
    result["blocking_reasons"] = []
    trace = {"arithmetic_ran": False}
    try:
        index, groups = _shared(schedule, environmental_schedule_ref, economic_schedule_ref)
        need(bundle.get("shared_schedule_ref") == schedule_ref(schedule), "COST_BUNDLE_SHARED_SCHEDULE_DRIFT")
        need(bundle.get("freeze_id") == schedule["freeze_id"]
             and bundle.get("project_context_id") == schedule["project_context_id"],
             "COST_BUNDLE_FREEZE_OR_CONTEXT_DRIFT")
        result["shared_schedule_ref"] = schedule_ref(schedule)
    except (ValueError, KeyError, TypeError, ArithmeticError) as error:
        return _empty(_reason(error), fixture_only=True)
    operations = (
        ("replacement", lambda: _replacement_packet(bundle.get("replacement"), profiles, index),
            lambda rate: calc.calculate_replacement(bundle["replacement"], profiles, rate, _trace=trace)),
        ("replacement_access", lambda: _access_packet(bundle.get("scaffolding"), bundle.get("phase_durations"), schedule, groups),
            lambda rate: calc.calculate_scaffolding(bundle["scaffolding"], profiles,
                bundle["phase_durations"], rate, _trace=trace)["phases"]["replacement"]),
    )
    for name, validate, execute in operations:
        try:
            validate()
            rate, npv_reason, refs = _cost_rate(bundle, "scaffolding" if name == "replacement_access" else name)
            output = execute(rate)
            output["fixture_only"] = True
            output["source_refs"].extend(refs)
            if rate is None:
                output["npv_reason"] = npv_reason
            result[name] = output
        except (ValueError, KeyError, TypeError, ArithmeticError) as error:
            code = _reason(error)
            result[name] = {**calc.scope(reason=code), "fixture_only": True}
            result["blocking_reasons"].append(code)
    complete = all(result[name].get("calculated") is True for name in ("replacement", "replacement_access"))
    partial = any(result[name].get("calculated") is True for name in ("replacement", "replacement_access"))
    result.update(status="fixture_calculated" if complete else "partial" if partial else "unavailable",
                  reason=None if complete else result["blocking_reasons"][0],
                  fixture_arithmetic_ran=trace["arithmetic_ran"])
    # Names are explicit: these are synthetic fixture amounts, never a project
    # objective or a newly sealed result. Access stays in the scaffolding scope.
    result["fixture_replacement_value_lexeme"] = result["replacement"]["amount_real_lexeme"]
    result["fixture_replacement_access_value_lexeme"] = result["replacement_access"]["amount_real_lexeme"]
    return result


def consume_replacement_fixture(*, fixture_root, schedule, bundle, profiles,
                                environmental_schedule_ref, economic_schedule_ref):
    """Only repository-external synthetic fixtures may supply raw cost arguments."""
    fixture_boundary(fixture_root)
    need(type(schedule) is dict and schedule.get("fixture_only") is True
         and type(bundle) is dict and bundle.get("fixture_only") is True
         and type(profiles) is dict and all(type(item) is dict and item.get("fixture_only") is True
                                          for item in profiles.values()), "EXPLICIT_REPLACEMENT_FIXTURE_INPUTS_REQUIRED")
    canonical({"schedule": schedule, "bundle": bundle, "profiles": profiles})
    return _evaluate_owned_candidate(copy.deepcopy(schedule), copy.deepcopy(bundle), copy.deepcopy(profiles),
        environmental_schedule_ref=copy.deepcopy(environmental_schedule_ref),
        economic_schedule_ref=copy.deepcopy(economic_schedule_ref))
