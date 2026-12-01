"""Deterministic cost arithmetic. The caller owns source and execution checks.

These private functions neither resolve prices nor accept qualification flags.
Source Mittel remains an indivisible net amount. No period, replacement event,
quantity, disposal inclusion or real discount rate is supplied by default.
"""
from __future__ import annotations

import copy
from decimal import Decimal, localcontext
from fractions import Fraction
import hashlib
import json
import math
import re


PHASES = ("installation", "replacement")
SLOTS = ("CORE", "INSL", "INTF", "EXTF")
_DECIMAL = re.compile(r"-?(0|[1-9][0-9]*)(\.[0-9]+)?\Z")


class CostInputError(ValueError):
    pass


def need(condition, code):
    if not condition:
        raise CostInputError(code)


def canonical(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False, allow_nan=False,
                      separators=(",", ":")).encode("utf-8")


def digest(value):
    return hashlib.sha256(canonical(value)).hexdigest()


def decimal(value, code="EXACT_DECIMAL_LEXEME_REQUIRED", *, signed=False):
    need(type(value) is str and len(value) <= 1000 and bool(_DECIMAL.fullmatch(value)), code)
    number = Decimal(value)
    need(number.is_finite() and (signed or number >= 0), code)
    return Fraction(number)


def lexeme(number):
    with localcontext() as context:
        context.prec = max(1100, len(str(number.numerator)) + len(str(number.denominator)) + 20)
        value = format(Decimal(number.numerator) / Decimal(number.denominator), "f")
    return value.rstrip("0").rstrip(".") if "." in value else value


def text(value):
    return type(value) is str and bool(value.strip())


def refs(value):
    need(type(value) is list and bool(value) and all(type(item) is dict for item in value),
         "EXACT_SOURCE_OR_USE_REFERENCES_REQUIRED")
    return copy.deepcopy(value)


def scope(status="unavailable", reason=None):
    return {"status": status, "reason": reason, "calculated": False,
            "value_lexeme": None, "amount_real_lexeme": None, "npv_value_lexeme": None,
            "unit": "EUR", "value_basis": "undiscounted_event_service_amounts",
            "npv_status": "unavailable", "npv_reason": "EXACT_SCOPED_COST_DISCOUNT_CONTEXT_NOT_BOUND",
            "source_refs": [], "lines": [], "blocking_reasons": []}


def _rate(rate):
    value = decimal(rate, "EXACT_PROJECT_REAL_DISCOUNT_RATE_REQUIRED", signed=True)
    need(value > -1, "REAL_DISCOUNT_RATE_MUST_EXCEED_MINUS_ONE")
    number = float(value)
    need(math.isfinite(number), "REAL_DISCOUNT_RATE_NUMERIC_RANGE_INVALID")
    return number


def _pv(amount, year, rate):
    need(type(year) is int and 0 <= year <= 50, "EXACT_EVENT_YEAR_WITHIN_50_YEAR_SCOPE_REQUIRED")
    if rate is None:
        return None
    try:
        value = float(amount) / ((1.0 + rate) ** year)
    except (ArithmeticError, ValueError) as error:
        raise CostInputError("COST_PRESENT_VALUE_NUMERIC_RANGE_INVALID") from error
    need(math.isfinite(value), "COST_PRESENT_VALUE_NUMERIC_RANGE_INVALID")
    return value


def _source(profiles, key):
    need(type(profiles) is dict and text(key) and key in profiles, "EXACT_SERVICE_PROFILE_NOT_RESOLVED")
    source = profiles[key]
    need(type(source) is dict and source.get("source_amount_field") == "Mittel"
         and source.get("net_basis") == "net" and source.get("currency") == "EUR",
         "ORIGINAL_NET_MITTEL_SERVICE_TOTAL_REQUIRED")
    decimal(source.get("price_lexeme"), "ORIGINAL_MITTEL_LEXEME_REQUIRED")
    need(text(source.get("source_position")) and text(source.get("native_unit"))
         and text(source.get("quantity_unit")), "SOURCE_IDENTITY_AND_NATIVE_UNITS_REQUIRED")
    need(type(source.get("operations")) is list and bool(source["operations"]), "SOURCE_OPERATION_SCOPE_REQUIRED")
    refs(source.get("source_refs"))
    return source


def _quantity(quantity, source):
    need(type(quantity) is dict and quantity.get("unit") == source["quantity_unit"],
         "NATIVE_SOURCE_QUANTITY_UNIT_MISMATCH_NO_CONVERSION")
    refs(quantity.get("source_refs"))
    return decimal(quantity.get("value_lexeme"), "NATIVE_QUANTITY_LEXEME_REQUIRED")


def _line(service, source, quantity, year, rate, *, multiplier=Fraction(1), charge_basis=None, _trace=None):
    need(text(service.get("service_line_id")) and text(service.get("charge_key")),
         "EXACT_PHYSICAL_SERVICE_CHARGE_ID_REQUIRED")
    price = decimal(source["price_lexeme"])
    if _trace is not None:
        _trace["arithmetic_ran"] = True
    billed = quantity * multiplier
    amount = billed * price
    pv = _pv(amount, year, rate)
    return {"service_line_id": service["service_line_id"], "charge_key": service["charge_key"],
            "event_year": year, "operation": service.get("operation"),
            "source_position": source["source_position"],
            "quantity": {"value_lexeme": lexeme(quantity), "unit": source["quantity_unit"]},
            "billed_native_quantity": {"value_lexeme": lexeme(billed), "unit": source["native_unit"]},
            "billing_multiplier_lexeme": lexeme(multiplier),
            "price": {"value_lexeme": source["price_lexeme"], "unit": "EUR/" + source["native_unit"],
                      "amount_field": "Mittel", "net_basis": "net",
                      "price_date_or_year": source.get("price_date_or_year"), "region": source.get("region")},
            "source_service_scope": {key: copy.deepcopy(source.get(key)) for key in
                ("included_scopes", "excluded_scopes", "unknown_scopes")},
            "value_lexeme": lexeme(amount), "unit": "EUR", "present_value_lexeme": repr(pv) if pv is not None else None,
            "real_discount_rate_lexeme": None,
            "source_refs": refs(source["source_refs"]) + refs(service["quantity"]["source_refs"]),
            "charge_basis": copy.deepcopy(charge_basis), "covered_scope_ids": copy.deepcopy(service.get("covered_scope_ids", []))}


def _finish(result, lines, rate_lexeme):
    result.update(status="calculated", calculated=True, reason=None,
                  lines=lines, real_discount_rate_lexeme=rate_lexeme)
    result["amount_real_lexeme"] = lexeme(sum((decimal(line["value_lexeme"]) for line in lines), Fraction(0)))
    result["value_lexeme"] = result["amount_real_lexeme"]
    if rate_lexeme is not None:
        present = sum(float(line["present_value_lexeme"]) for line in lines)
        need(math.isfinite(present), "COST_PRESENT_VALUE_NUMERIC_RANGE_INVALID")
        result.update(npv_value_lexeme=repr(present), npv_status="calculated", npv_reason=None)
    result["source_refs"] = [copy.deepcopy(pin) for line in lines for pin in line["source_refs"]]
    for line in lines:
        line["real_discount_rate_lexeme"] = rate_lexeme
    return result


def _period_multiplier(duration, billing):
    need(type(billing) is dict and billing.get("kind") in {"once", "additional_periods", "native_weeks"},
         "EXACT_SOURCE_BILLING_TERMS_REQUIRED")
    if billing["kind"] == "once":
        return Fraction(1), {"kind": "once", "zero_weeks_cancels_base_fee": False}
    if billing["kind"] == "native_weeks":
        need(set(billing) == {"kind", "source_refs"}, "NATIVE_WEEK_RATE_CANNOT_DECLARE_FREE_OR_ADDITIONAL_PERIODS")
        refs(billing["source_refs"])
        need(duration.denominator == 1, "NATIVE_WEEK_RATE_REQUIRES_PROJECT_INTEGER_WEEKS")
        return duration, {**copy.deepcopy(billing), "billing_basis": "source_native_area_week_rate",
            "billable_week_count_lexeme": lexeme(duration), "project_duration_weeks_lexeme": lexeme(duration),
            "free_period_default_used": False, "zero_weeks_cancels_once_fees": False}
    included = decimal(billing.get("included_weeks_lexeme"), "SOURCE_INCLUDED_STAND_TIME_REQUIRED")
    period = decimal(billing.get("period_weeks_lexeme"), "SOURCE_ADDITIONAL_PERIOD_REQUIRED")
    need(period > 0 and billing.get("rounding") in {"per_started_period", "pro_rata"},
         "SOURCE_ADDITIONAL_PERIOD_ROUNDING_REQUIRED")
    refs(billing.get("source_refs"))
    ratio = max(duration - included, Fraction(0)) / period
    if billing["rounding"] == "per_started_period":
        ratio = Fraction((ratio.numerator + ratio.denominator - 1) // ratio.denominator)
    return ratio, {**copy.deepcopy(billing), "billable_period_count_lexeme": lexeme(ratio),
                   "project_duration_weeks_lexeme": lexeme(duration)}


def calculate_scaffolding(packet, profiles, phase_durations, rate_lexeme=None, *, _trace=None):
    """Charge each exact shared physical access service once, never per slot."""
    rate = _rate(rate_lexeme) if rate_lexeme is not None else None
    need(type(packet) is dict and type(phase_durations) is dict and set(phase_durations) == set(PHASES),
         "TWO_PHASE_SCAFFOLD_EVENT_PACKET_REQUIRED")
    result = scope()
    result["phases"] = {}
    for phase in PHASES:
        weeks = phase_durations.get(phase)
        need(type(weeks) is int and weeks >= 0, "NONNEGATIVE_INTEGER_PHASE_WEEKS_REQUIRED")
        result["phases"][phase] = {**scope(reason="SCAFFOLD_ACCESS_EVENT_BINDING_REQUIRED"), "weeks": weeks}
    events = packet.get("events")
    need(type(events) is list and bool(events), "EXACT_SCAFFOLD_PHYSICAL_EVENTS_REQUIRED")
    seen, packages, lines = {}, {}, []
    phase_events = {phase: [] for phase in PHASES}
    for event in events:
        need(type(event) is dict and event.get("phase") in PHASES, "SCAFFOLD_EVENT_PHASE_REQUIRED")
        phase = event["phase"]
        need(type(event.get("event_year")) is int and 0 <= event["event_year"] <= 50, "EXACT_SCAFFOLD_EVENT_YEAR_REQUIRED")
        need(type(event.get("access_required")) is bool, "EXACT_ACCESS_REQUIRED_DECISION_REQUIRED")
        refs(event.get("source_refs"))
        phase_events[phase].append(event)
        if not event["access_required"]:
            need(not event.get("services"), "NO_ACCESS_EVENT_CANNOT_CONTAIN_CHARGES")
            continue
        need(all(text(event.get(key)) for key in ("physical_event_id", "access_package_id", "work_zone_id", "compatible_system_id")),
             "SCAFFOLD_PHYSICAL_EVENT_ZONE_SYSTEM_REQUIRED")
        interval = event.get("interval")
        need(type(interval) is dict and interval.get("basis") == "phase_relative_weeks",
             "EXACT_CONTINUOUS_ACCESS_INTERVAL_REQUIRED")
        start, end = decimal(interval.get("start_lexeme")), decimal(interval.get("end_lexeme"))
        duration = end - start
        need(duration >= 0 and duration == phase_durations[phase], "PHASE_EVENT_DURATION_MISMATCH")
        if phase == "replacement":
            need(text(event.get("replacement_schedule_event_id")) and bool(event.get("replacement_schedule_ref")),
                 "EXACT_SHARED_REPLACEMENT_SCHEDULE_EVENT_REQUIRED")
        key = (event["event_year"], event["work_zone_id"], event["compatible_system_id"], digest(interval), event["physical_event_id"], phase)
        package = event["access_package_id"]
        need(package not in packages or packages[package] == key, "SHARED_ACCESS_PACKAGE_IDENTITY_CONFLICT")
        packages[package] = key
        if event.get("included_by_service_id") is not None:
            need(text(event["included_by_service_id"]) and not event.get("services"), "ACCESS_INCLUSION_AND_SEPARATE_CHARGE_OVERLAP")
            refs(event.get("inclusion_source_refs"))
            continue
        services = event.get("services")
        need(type(services) is list and bool(services), "EXACT_SCAFFOLD_CHARGE_BOUNDARY_REQUIRED")
        for service in services:
            source = _source(profiles, service.get("profile_key"))
            need(service.get("operation") in source["operations"], "SERVICE_OPERATION_OUTSIDE_SOURCE_SCOPE")
            quantity = _quantity(service.get("quantity"), source)
            if type(source.get("billing")) is dict and source["billing"].get("kind") == "native_weeks":
                need(source["native_unit"] == "m²Wo" and source["quantity_unit"] == "m2" and
                     source["operations"] == ["rental"] and service["operation"] == "rental",
                     "SOURCE_NATIVE_AREA_WEEK_RENTAL_UNIT_AND_OPERATION_REQUIRED")
            multiplier, terms = _period_multiplier(duration, source.get("billing"))
            line = _line(service, source, quantity, event["event_year"], rate, multiplier=multiplier,
                         charge_basis={"access_package_id": package, **terms}, _trace=_trace)
            line.update(phase=phase, physical_event_id=event["physical_event_id"], access_package_id=package)
            # Repeated consumers of one exact package may carry different slot
            # coverage labels. They do not multiply the original service total.
            physical = (key, service["profile_key"], source["source_position"], service["operation"])
            signature = digest({key: line[key] for key in ("quantity", "billed_native_quantity", "price", "value_lexeme", "charge_basis")})
            if physical in seen:
                previous, original = seen[physical]
                need(signature == previous and line["charge_key"] == original["charge_key"], "CONFLICTING_DUPLICATE_PHYSICAL_SERVICE_CHARGE")
                original["covered_scope_ids"] = sorted(set(original["covered_scope_ids"] + line["covered_scope_ids"]))
                original["deduplicated_consumer_count"] += 1
                continue
            need(all(existing["charge_key"] != line["charge_key"] for existing in lines), "DUPLICATE_CHARGE_KEY_FOR_DIFFERENT_PHYSICAL_SERVICES")
            line["deduplicated_consumer_count"] = 1
            seen[physical] = (signature, line)
            lines.append(line)
    all_complete = True
    for phase, events_for_phase in phase_events.items():
        output = result["phases"][phase]
        subset = [line for line in lines if line["phase"] == phase]
        if not events_for_phase:
            all_complete = False
            continue
        _finish(output, subset, rate_lexeme)
        if all(not event["access_required"] for event in events_for_phase):
            output.update(status="not_required", reason="EXACT_OWNER_ACCESS_NOT_REQUIRED_DECISION", calculated=True)
        elif all(event.get("included_by_service_id") for event in events_for_phase):
            output.update(status="included_in_other_service", reason="ALREADY_INCLUDED_ACCESS_NO_ADDITIONAL_CHARGE",
                          additional_charge_only=True, included_in_service_ids=[event["included_by_service_id"] for event in events_for_phase])
        output["source_refs"].extend(pin for event in events_for_phase for pin in refs(event["source_refs"]))
    result["lines"] = lines
    if not all_complete:
        result.update(status="unavailable", reason="EXACT_SCAFFOLD_EVENTS_REQUIRED_FOR_EACH_PHASE",
                      blocking_reasons=["EXACT_SCAFFOLD_EVENTS_REQUIRED_FOR_EACH_PHASE"])
        return result
    _finish(result, lines, rate_lexeme)
    result["source_refs"].extend(pin for event in events for pin in refs(event["source_refs"]))
    return result


def calculate_demolition(packet, profiles, rate_lexeme=None, *, _trace=None):
    """Require separate, complete four-slot removal and disposal coverage."""
    rate = _rate(rate_lexeme) if rate_lexeme is not None else None
    need(type(packet) is dict and type(packet.get("events")) is list and bool(packet["events"]),
         "EXACT_WHOLE_WALL_DEMOLITION_EVENT_REQUIRED")
    lines, charges, waste = [], set(), set()
    coverage_ledger = []
    for event in packet["events"]:
        need(event.get("trigger") == "explicit_whole_wall_demolition" and text(event.get("operation_id")),
             "WHOLE_WALL_DEMOLITION_CANNOT_BE_DERIVED_FROM_MATERIAL_REPLACEMENT")
        refs(event.get("source_refs"))
        coverage = {operation: {slot: Fraction(0) for slot in SLOTS} for operation in ("demolition", "disposal")}
        services = event.get("services")
        need(type(services) is list and bool(services), "EXACT_WHOLE_WALL_DEMOLITION_SERVICES_REQUIRED")
        for service in services:
            source = _source(profiles, service.get("profile_key"))
            operations = service.get("operations")
            need(type(operations) is list and bool(operations) and len(operations) == len(set(operations))
                 and set(operations) <= {"demolition", "disposal"} and set(operations) <= set(source["operations"]),
                 "REMOVAL_DISPOSAL_OPERATION_OUTSIDE_SOURCE_SCOPE")
            need(type(service.get("coverage")) is list and bool(service["coverage"]), "WHOLE_WALL_COVERAGE_REQUIRED")
            for item in service["coverage"]:
                need(item.get("slot") in SLOTS, "WHOLE_WALL_COVERAGE_SLOT_INVALID")
                fraction = decimal(item.get("fraction_lexeme"))
                need(0 < fraction <= 1, "WHOLE_WALL_COVERAGE_FRACTION_INVALID")
                for operation in operations:
                    coverage[operation][item["slot"]] += fraction
            if "disposal" in operations:
                streams = service.get("waste_stream_ids")
                need(type(streams) is list and bool(streams) and all(text(item) for item in streams),
                     "EXACT_INCLUDED_DISPOSAL_WASTE_SCOPE_REQUIRED")
                for stream in streams:
                    key = (event["operation_id"], stream)
                    need(key not in waste, "DUPLICATE_DISPOSAL_FOR_SAME_WASTE_AND_OPERATION")
                    waste.add(key)
            need(service.get("charge_key") not in charges, "DUPLICATE_PHYSICAL_SERVICE_CHARGE")
            charges.add(service.get("charge_key"))
            quantity = _quantity(service.get("quantity"), source)
            line = _line(service, source, quantity, event.get("event_year"), rate,
                         charge_basis={"operation_id": event["operation_id"], "operations": operations,
                                       "scaffold_duration_does_not_cancel_demolition_service": True}, _trace=_trace)
            line["coverage"] = copy.deepcopy(service["coverage"])
            lines.append(line)
        for operation, slots in coverage.items():
            for slot, fraction in slots.items():
                need(fraction <= 1, "OVERLAPPING_WHOLE_WALL_" + operation.upper() + "_COVERAGE:" + slot)
                need(fraction == 1, "INCOMPLETE_WHOLE_WALL_" + operation.upper() + "_COVERAGE:" + slot)
                coverage_ledger.append({"operation_id": event["operation_id"], "operation": operation,
                                        "slot": slot, "fraction_lexeme": lexeme(fraction)})
    result = _finish(scope(), lines, rate_lexeme)
    result["coverage_ledger"] = coverage_ledger
    result["source_refs"].extend(pin for event in packet["events"] for pin in refs(event["source_refs"]))
    return result


def calculate_replacement(packet, profiles, rate_lexeme=None, *, _trace=None):
    """Consume the existing schedule's events; never derive a second schedule."""
    rate = _rate(rate_lexeme) if rate_lexeme is not None else None
    need(type(packet) is dict and type(packet.get("events")) is list and bool(packet.get("source_refs")),
         "EXACT_SHARED_REPLACEMENT_SCHEDULE_BINDING_REQUIRED")
    lines, charges = [], set()
    for event in packet["events"]:
        need(text(event.get("replacement_schedule_event_id")) and bool(event.get("replacement_schedule_ref")),
             "EXACT_SHARED_REPLACEMENT_SCHEDULE_EVENT_REQUIRED")
        services = event.get("services")
        need(type(services) is list and bool(services), "EXACT_REPLACEMENT_EXPENDITURE_SERVICES_REQUIRED")
        for service in services:
            source = _source(profiles, service.get("profile_key"))
            need(service.get("operation") == "replacement" and "replacement" in source["operations"],
                 "SERVICE_OPERATION_OUTSIDE_SOURCE_SCOPE")
            need(service.get("charge_key") not in charges, "DUPLICATE_PHYSICAL_SERVICE_CHARGE")
            charges.add(service.get("charge_key"))
            line = _line(service, source, _quantity(service.get("quantity"), source), event.get("event_year"), rate,
                         charge_basis={"replacement_schedule_event_id": event["replacement_schedule_event_id"]}, _trace=_trace)
            lines.append(line)
    result = _finish(scope(), lines, rate_lexeme)
    result["source_refs"].extend(refs(packet["source_refs"]))
    return result
