"""Explicit R5 projections; original kernels/legacy R4 never rewritten.

The caller selects this API via a newly accepted owning binding. Its Source,
structural refs or fixture callbacks do not admit inputs or qualify results.
"""
from __future__ import annotations
import copy
from .contracts import InputUnavailable, digest, fact, need, references, result_number, sha, trace, value_data
from .costs import limited_service_amount, unique_physical_services
from .environment import evaluate_environment
from .events import verify_event_plan
from .registry import (FormulaRequest, FORMULA_IDS, SPEC_PIN, execute_formula,
                       replay_retained_result)

VERSION = "mas-explicit-formula-execution/1.0-r5"
_Q_ROUTES = {"Q02":"identity", "Q03":"area_to_volume", "Q04":"volume_to_mass",
 "Q05":"area_to_mass", "Q06":"area_to_volume_to_mass", "Q07":"length_to_area",
 "Q08":"count_to_area", "Q09":"count_to_mass"}

def _trace_data(value):
    """Losslessly represent internal exact tuple-key factor maps for hashing."""
    value = value_data(value)
    if isinstance(value, dict):
        if any(not isinstance(key, str) for key in value):
            need(all(isinstance(key, tuple) and all(type(item) is str for item in key)
                     for key in value), "EXACT_FACTOR_TUPLE_KEYS_REQUIRED")
            return {"__r5_exact_tuple_key_map__":[[list(key), _trace_data(item)]
                    for key, item in sorted(value.items())]}
        need("__r5_exact_tuple_key_map__" not in value, "RESERVED_FORMULA_TRACE_MAP_KEY")
        return {key:_trace_data(item) for key,item in value.items()}
    if isinstance(value, (list,tuple)):
        return [_trace_data(item) for item in value]
    return value

def _input_hash(value):
    try:return digest(_trace_data(value))
    except (InputUnavailable,TypeError,ValueError):return None

def quantity_projection(*, formula_id, record, core):
    """Select original reconciliation fields; do not repeat its arithmetic."""
    need(type(record) is dict, "ORIGINAL_QUANTITY_RECONCILIATION_REQUIRED")
    if formula_id in _Q_ROUTES:
        need(record.get("conversion_route") == _Q_ROUTES[formula_id],
             "FORMULA_QUANTITY_CONVERSION_ROUTE_MISMATCH")
    else:
        need(formula_id == "Q10", "QUANTITY_PROJECTION_FORMULA_REQUIRED")
    result = core.invoke("env.reconcile_quantity", copy.deepcopy(record))
    need(type(result) is dict and result.get("reconciliation_status") == "reconciled",
         "ORIGINAL_RECONCILIATION_RESULT_REQUIRED")
    if formula_id == "Q10":
        value, unit = result["computed_declared_unit_count"], "dimensionless_declared_flow_count"
    else:
        value, unit = result["computed_converted_quantity"]["value"], result["computed_converted_quantity"]["unit"]
    result_number(str(value))
    return {"status":"mechanism_calculated", "value_lexeme":str(value), "unit":unit,
        "original_reconciliation":result, "code_dependency":core.provenance("env.reconcile_quantity"),
        "new_arithmetic_performed":False, "conversion_repeated":False}

def dimension_projection(*, formula_id, capture, core):
    need(formula_id in {"Q11","Q12"}, "EXPLICIT_DIMENSION_FORMULA_REQUIRED")
    dimensions = core.invoke("eco.scaffold_dimensions", capture)
    need(type(dimensions) is dict and dimensions.get("unit") == "m2"
         and dimensions.get("mesh_used_for_geometry_support_only") is True
         and dimensions.get("material_area_aliased_as_scaffold_area") is False,
         "ORIGINAL_TRIAL_FACADE_DIMENSION_RECORD_REQUIRED")
    field, unit = ("facade_length_m_lexeme","m") if formula_id == "Q11" else ("area_lexeme","m2")
    value = dimensions.get(field)
    need(result_number(value) > 0, "POSITIVE_ORIGINAL_TRIAL_DIMENSION_REQUIRED")
    return {"status":"mechanism_calculated", "value_lexeme":value, "unit":unit,
        "original_dimension_record":copy.deepcopy(dimensions),
        "original_dimension_record_sha256":digest(dimensions),
        "code_dependency":core.provenance("eco.scaffold_dimensions"),
        "scope":"original_straight_horizontal_rectangular_wall_trial_only",
        "multi_zone_aggregation_performed":False, "DIN_billing_claim":False,
        "new_geometry_or_quantity_math":False}

def rental_service_line(*, formula_id, plan, service, core):
    """Return the original net EUR line, not a period multiplier labelled EUR."""
    need(formula_id in {"C08","C09","C10"}, "EXPLICIT_RENTAL_FORMULA_REQUIRED")
    need(type(service) is dict and service.get("category") == "access"
         and service.get("operation") == "rental", "PURPOSE_QUALIFIED_RENTAL_SERVICE_REQUIRED")
    profile, billing = service.get("source_profile"), service.get("billing")
    need(type(profile) is dict and type(billing) is dict and profile.get("billing") == billing,
         "RENTAL_BILLING_MUST_MATCH_ORIGINAL_SOURCE_PROFILE")
    if formula_id == "C08":
        need(billing.get("kind") == "native_weeks" and profile.get("native_unit") == "m²Wo"
             and profile.get("quantity_unit") == "m2", "C08_EXACT_NATIVE_AREA_WEEK_SOURCE_REQUIRED")
    else:
        rounding = "per_started_period" if formula_id == "C09" else "pro_rata"
        need(billing.get("kind") == "additional_periods" and billing.get("rounding") == rounding,
             "RENTAL_FORMULAS_REQUIRE_MUTUALLY_EXCLUSIVE_SOURCE_TERMS")
    normalized = unique_physical_services(plan=plan, services=(service,))
    need(len(normalized) == 1, "ONE_EXACT_RENTAL_PHYSICAL_SERVICE_REQUIRED")
    line = limited_service_amount(service=normalized[0], core=core)
    need(line.get("unit") == "EUR", "RENTAL_LINE_EUR_REQUIRED")
    result_number(line.get("value_lexeme"))
    return {"status":"mechanism_calculated", **line,
        "rental_formula_id":formula_id, "price_basis":"original_net_Mittel",
        "rental_only_not_complete_access_package":True,
        "once_erection_and_dismantling_fees_cancelled":False,
        "billing_multiplier_is_intermediate_not_EUR":True,
        "new_price_or_period_arithmetic":False}

def access_once_projection(*, packet, profiles, phase_durations, core):
    need(type(packet) is dict and type(packet.get("events")) is list and packet["events"],
         "C07_EXACT_ACCESS_EVENT_PACKET_REQUIRED")
    need(type(profiles) is dict and type(phase_durations) is dict, "C07_EXPLICIT_PROFILES_AND_TIMING_REQUIRED")
    for event in packet["events"]:
        need(type(event) is dict and type(event.get("services")) is list, "C07_EXPLICIT_EVENT_SERVICE_SET_REQUIRED")
        for service in event["services"]:
            need(type(service) is dict, "C07_EXACT_SERVICE_RECORD_REQUIRED")
            profile = profiles.get(service.get("profile_key"), {})
            need(type(profile) is dict, "C07_EXACT_SOURCE_PROFILE_REQUIRED")
            billing = profile.get("billing")
            need(type(billing) is dict, "C07_EXACT_SOURCE_BILLING_REQUIRED")
            need(service.get("operation") in {"erection", "dismantling"}
                 and billing.get("kind") == "once",
                 "C07_ONCE_FEES_ONLY_RENTAL_IS_SEPARATE")
    result = core.invoke("eco.scaffolding", packet, profiles, phase_durations, rate_lexeme=None)
    need(type(result) is dict and result.get("unit") == "EUR", "ORIGINAL_ACCESS_EUR_SCOPE_REQUIRED")
    return {**result,"only_explicit_erection_and_dismantling":True,
        "rental_added":False,"complete_access_package_claim":False,
        "code_dependency":core.provenance("eco.scaffolding")}


def limited_purpose_projection(*, plan, service, core):
    need(type(service) is dict and service.get("category") in {"limited_removal","disposal","terminal"},
         "C12_EXPLICIT_INTERIM_OR_TERMINAL_REMOVAL_DISPOSAL_REQUIRED")
    normalized = unique_physical_services(plan=plan, services=(service,))
    need(len(normalized) == 1, "C12_EXACT_LIMITED_PHYSICAL_SERVICE_REQUIRED")
    return {"status":"mechanism_calculated", **limited_service_amount(service=normalized[0], core=core),
        "purpose_and_region_verified_before_pricing":True}


def cohort_projection(*, formula_id, plan, factors, module_D_policy, core,
                      equivalence=None):
    need(formula_id in {"E03","E04","E05","E06","E07","E08"}, "COHORT_FORMULA_REQUIRED")
    verify_event_plan(plan)
    if formula_id == "E07":
        need(type(equivalence) is dict, "E07_ORIGINAL_OWNER_EVENT_EQUIVALENCE_REQUIRED")
        references(equivalence.get("source_refs")); references(equivalence.get("use_refs"))
        references(equivalence.get("original_owner_acceptance_refs"))
        need(equivalence.get("event_set_sha256") == plan["event_set_sha256"]
             and equivalence.get("context_sha256") == plan["context_sha256"],
             "E07_EQUIVALENCE_INPUT_BINDING_CHANGED")
        factor_inputs = [[*key, value] for key, value in sorted(factors.items())]
        need(equivalence.get("factor_set_sha256") == digest(factor_inputs),
             "E07_EQUIVALENCE_FACTOR_BINDING_CHANGED")
        need(len(plan["initial"]) == len(plan["terminal"]["cohorts"]) == 1
             and all(len(event["transitions"]) == 1 for event in plan["events"])
             and plan["calendar_status"] == "complete" and all(
            not row["rule_ids"] and not row["displaced_future_event_refs"]
            and row["new_A1A3_required"] and row["before_cohort"]["material_version"] == row["after_cohort"]["material_version"]
            for event in plan["events"] for row in event["transitions"]),
            "E07_PARTIAL_OR_COUPLED_SHORTCUT_FORBIDDEN")
    ledger = evaluate_environment(plan=plan, factors=factors, core=core,
                                  module_D_policy=module_D_policy)
    if formula_id in {"E03","E04","E05"}:
        stage = {"E03":"initial","E04":"B4","E05":"terminal"}[formula_id]
        selected = ledger["stages"][stage]
    elif formula_id == "E08": selected = ledger["Module_D"]
    else: selected = ledger["G50"]
    return {**copy.deepcopy(selected), "cohort_ledger":ledger,
        "cohort_ledger_sha256":digest(ledger), "event_set_sha256":plan["event_set_sha256"],
        "context_sha256":plan["context_sha256"], "shortcut_multiplier_used":False,
        "E07_requires_separate_original_owner_equivalence":formula_id == "E07"}

def replay_schedule(*, formula_id, original, expected_input_sha256, expected_event_sha256):
    need(type(original) is dict, "ORIGINAL_SCHEDULE_RESULT_BINDING_REQUIRED")
    sha(expected_input_sha256); sha(expected_event_sha256)
    need(original.get("formula_id") == formula_id
         and original.get("input_sha256") == expected_input_sha256
         and original.get("event_set_sha256") == expected_event_sha256,
         "ORIGINAL_SCHEDULE_INPUT_OR_FORMULA_BINDING_CHANGED")
    references(original.get("original_result_refs")); references(original.get("original_owner_acceptance_refs"))
    schedule = original.get("schedule")
    need(type(schedule) is dict, "ORIGINAL_SCHEDULE_RESULT_BINDING_REQUIRED")
    if schedule.get("status") != "complete":
        need(schedule.get("events") is None and type(schedule.get("reason")) is str,
             "UNKNOWN_SCHEDULE_IS_NOT_AN_EMPTY_EVENT_LIST")
    else:
        events = schedule.get("events")
        need(type(events) is list and all(type(row) is dict and type(row.get("year")) is int
             and 0 < row["year"] < 50 for row in events), "EXACT_ORIGINAL_IN_WINDOW_EVENTS_REQUIRED")
        life = original.get("service_life", {})
        need(type(life) is dict, "ORIGINAL_SCHEDULE_SERVICE_LIFE_RECORD_REQUIRED")
        need((formula_id == "T01" and life.get("value_kind") == "exact_years"
              and type(life.get("exact_years")) is int and life["exact_years"] > 0) or
             (formula_id == "T02" and life.get("value_kind") == "lower_bound_inclusive_years"
              and type(life.get("minimum_years")) is int and life["minimum_years"] >= 50 and not events),
             "T01_T02_EXACT_LOWER_BOUND_APPLICABILITY_MISMATCH")
    return {"status":"retained_original_schedule", "original":copy.deepcopy(original),
        "value":None, "original_bytes_rewritten":False, "events_recomputed":False}

def _replay_special(request):
    key, args = request.formula_id, request.arguments
    if key in {"T01","T02"}:
        need("original" in args, "ORIGINAL_SCHEDULE_RESULT_BINDING_REQUIRED")
        return replay_schedule(formula_id=key, **args)
    if key == "C17":
        need("original" in args, "ORIGINAL_MAINTENANCE_BINDING_REQUIRED")
        original = args["original"]
        need(type(original) is dict and original.get("growth_convention") == "year1_to_T_growth_t_minus_1"
             and original.get("escalation_rate_explicit") is True,
             "ORIGINAL_MAINTENANCE_TIMING_PROFILE_REQUIRED")
        need(original.get("unit") == "EUR" and request.unit == "EUR", "MAINTENANCE_PRESENT_VALUE_UNIT_REQUIRED")
        return replay_retained_result(formula_id=key, **args)
    need(key == "D02" and type(args.get("original")) is dict,
         "ORIGINAL_CLIENT_PRESENTATION_BINDING_REQUIRED")
    original = args["original"]
    references(original.get("original_render_refs")); references(original.get("original_result_refs"))
    need(original.get("metric") in {"ENV","ECO"} and type(original.get("display_text")) is str
         and original.get("input_sha256") == sha(args.get("expected_input_sha256")),
         "ORIGINAL_CLIENT_PRESENTATION_INPUT_BINDING_CHANGED")
    policy = "ENV_HALF_UP_2" if original["metric"] == "ENV" else "ECO_HALF_EVEN_2"
    need(original.get("rounding_policy") == policy, "ORIGINAL_CLIENT_PRESENTATION_POLICY_REQUIRED")
    return {"status":"retained_client_presentation", "original":copy.deepcopy(original),
        "presentation_only":True, "python_formatter_called":False, "scientific_numeric_input_created":False}

def execute_formula_r5(request, *, core=None):
    """Explicit newly bound API; invoking legacy R4 remains a separate choice."""
    need(isinstance(request, FormulaRequest) and request.formula_id in FORMULA_IDS,
         "VERSIONED_EXACT_FORMULA_REQUEST_REQUIRED")
    key = request.formula_id
    try:
        references(request.parameter_refs); references(request.use_refs)
        need(type(request.arguments) is dict and type(request.applicability) is dict,
             "EXPLICIT_ARGUMENTS_AND_APPLICABILITY_REQUIRED")
        need(type(request.unit) is str and bool(request.unit), "EXPLICIT_RESULT_UNIT_REQUIRED")
        if request.applicability.get("state") == "applicable":
            references(request.applicability.get("source_refs"))
        if request.applicability.get("state") != "applicable":
            result = execute_formula(request, core=core)
        elif key in {"T01","T02","C17","D02"}:
            references(request.applicability.get("source_refs")); result = _replay_special(request)
        elif key in _Q_ROUTES or key == "Q10":
            need(core is not None, "CURRENT_BOUND_ORIGINAL_PURE_FUNCTION_NOT_AVAILABLE")
            result = quantity_projection(formula_id=key, core=core, **request.arguments)
        elif key in {"Q11","Q12"}:
            need(core is not None, "EXACT_DIMENSION_PORT_NOT_BOUND")
            result = dimension_projection(formula_id=key, core=core, **request.arguments)
        elif key == "C07":
            need(core is not None, "EXACT_ACCESS_CORE_PORT_NOT_BOUND")
            result = access_once_projection(core=core, **request.arguments)
        elif key == "C12":
            need(core is not None, "EXACT_LIMITED_SERVICE_PORTS_NOT_BOUND")
            need(sha(request.event_set_sha256) == request.arguments.get("plan", {}).get("event_set_sha256"),
                 "REQUEST_SHARED_EVENT_BINDING_CHANGED")
            result = limited_purpose_projection(core=core, **request.arguments)
        elif key in {"C08","C09","C10"}:
            need(core is not None, "EXACT_RENTAL_CORE_PORTS_NOT_BOUND")
            need(sha(request.event_set_sha256) == request.arguments.get("plan", {}).get("event_set_sha256"),
                 "REQUEST_SHARED_EVENT_BINDING_CHANGED")
            result = rental_service_line(formula_id=key, core=core, **request.arguments)
        elif key in {"E03","E04","E05","E06","E07","E08"} and "execution_path" in request.arguments:
            need(request.unit == "kgCO2eq", "COHORT_FORMULA_OUTPUT_UNIT_REQUIRED")
            args = dict(request.arguments)
            need(args.pop("execution_path") == "cohort_accounting", "EXPLICIT_COHORT_EXECUTION_PATH_REQUIRED")
            need(core is not None, "EXACT_COHORT_KERNEL_PORTS_NOT_BOUND")
            plan = args.get("plan", {})
            need(sha(request.event_set_sha256) == plan.get("event_set_sha256"), "REQUEST_SHARED_EVENT_BINDING_CHANGED")
            need(request.method_id == plan.get("context", {}).get("method_id") and request.method_id is not None,
                 "REQUEST_FULL_ENV_METHOD_BINDING_CHANGED")
            result = cohort_projection(formula_id=key, core=core, **args)
        else:
            result = execute_formula(request, core=core)
        if key in {"Q02","Q03","Q04","Q05","Q06","Q07","Q08","Q09","Q10","Q11","Q12","C07","C08","C09","C10","C12"} and request.applicability.get("state") == "applicable":
            need(result.get("unit") == request.unit, "FORMULA_OUTPUT_UNIT_MISMATCH")
        qualification = {"scientific_ready":False,"owning_acceptance_created":False,"formal_search_runtime_enabled":False,"Store_written":False}
        if result.get("formula_id") == key and "mechanism_result" in result:
            return {**result,"execution_profile":VERSION,"legacy_formula_implementation_reused":True}
        status = result.get("status", "mechanism_returned")
        return {"formula_id":key,"formula_version":VERSION,"status":status,"mechanism_result":result,
            **qualification,"trace":{**trace(key, _trace_data({"arguments":request.arguments,"applicability":request.applicability}), result,
                source_refs=[SPEC_PIN], parameter_refs=request.parameter_refs, use_refs=request.use_refs,
                unit=request.unit,event_hash=request.event_set_sha256,method_id=request.method_id),"formula_version":VERSION}}
    except (InputUnavailable, ValueError, KeyError, TypeError) as error:
        return {"formula_id":key,"formula_version":VERSION,"status":"unavailable","value":None,
            "unit":request.unit,"reason":getattr(error,"code",str(error)),
            "input_sha256":_input_hash(request.arguments),"parameter_sha256":_input_hash(request.parameter_refs),
            "use_sha256":_input_hash(request.use_refs),"event_sha256":request.event_set_sha256,
            "scientific_ready":False,"owning_acceptance_created":False,"formal_search_runtime_enabled":False}
