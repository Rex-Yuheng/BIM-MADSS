"""One service charge ledger, projected into cost classes and actual events.

Pure arithmetic over bindings exported by the original qualified ECO Owner.
This module neither resolves sources nor opens a Store, changes a schedule,
grants applicability, selects a source by price, or starts scientific work.
"""
from copy import deepcopy
from datetime import date
from decimal import Decimal, localcontext, ROUND_HALF_EVEN
from fractions import Fraction
import re
import math

from lcc_service_cashflow_r1.arithmetic_from_eco_r7 import (
    CostInputError, canonical, digest, decimal, lexeme, _period_multiplier,
)
from .canonical_lcc_contracts import (
    CATEGORIES, EVENT_SET, PROFILE, PRICE_FACT, SERVICE_USE, OWNER_CONTEXT,
    SCHEDULE, RESULT, METHOD, LccContractError, validate_record,
)

PRECISION = 50
SHARED_SCOPE_BASIS = 'original_building_work_package_outside_component_allocation'
SCAFFOLD_OPS = frozenset({"scaffold_setup", "scaffold_rental", "scaffold_dismantling", "scaffold_alteration", "scaffold_additional_service"})
SCAFFOLD_REQUIRED = frozenset({"scaffold_setup", "scaffold_rental", "scaffold_dismantling"})
JOINT = "combined_demolition_disposal"


def need(condition, code):
    if not condition:
        raise CostInputError(code)


def _decimal(value):
    if isinstance(value, Fraction):
        return Decimal(value.numerator) / Decimal(value.denominator)
    return Decimal(value)


def _string(value):
    if isinstance(value, Fraction):
        value = _decimal(value)
    result = format(value, "f")
    return result.rstrip("0").rstrip(".") if "." in result else result


def _refs(value):
    need(type(value) is list and bool(value), "LCC_OWNER_EVIDENCE_REFERENCES_REQUIRED")
    for item in value:
        need(type(item) is dict and type(item.get("record_id")) is str and bool(item["record_id"])
             and type(item.get("sha256")) is str and re.fullmatch(r"[0-9a-f]{64}", item["sha256"]),
             "LCC_EXACT_OWNER_EVIDENCE_REFERENCE_REQUIRED")
        member = item.get("member_path")
        if member is not None:
            need(type(member) is str and not member.startswith("/") and "\\" not in member and ":" not in member
                 and all(part not in ("", ".", "..") for part in member.split("/")), "LCC_RELATIVE_PACKAGE_MEMBER_REQUIRED")
    return deepcopy(value)


def nominal_3pct_profile(*, profile_id, profile_version, valuation_date, year_fraction_basis, source_refs):
    """Explicit construction only; evaluate_lcc never supplies a profile."""
    value = {"schema_version": PROFILE, "profile_id": profile_id, "profile_version": profile_version,
        "method_id": METHOD, "study_period_years": 50, "currency": "EUR", "rate_basis": "nominal",
        "annual_growth_rate": "0.03", "annual_discount_rate": "0.03", "compounding": "annual_effective",
        "year_fraction_basis": year_fraction_basis, "valuation_date": valuation_date, "source_refs": deepcopy(source_refs)}
    validate_record(value, PROFILE)
    return value


def _category(kind, operations):
    ops = frozenset(operations)
    if ops == {"demolition", "disposal"}:
        return JOINT
    if ops and ops <= SCAFFOLD_OPS:
        return "scaffolding"
    if ops == {"installation"}:
        need(kind in ("initial_installation", "replacement"), "LCC_INSTALLATION_NOT_PERMITTED_AT_THIS_EVENT")
        return "initial_installation" if kind == "initial_installation" else "replacement_installation"
    if ops == {"maintenance"}:
        return "maintenance"
    if ops == {"demolition"}:
        return "demolition"
    if ops == {"disposal"}:
        return "disposal"
    raise CostInputError("LCC_INDIVISIBLE_MULTI_CATEGORY_SERVICE_NOT_SUPPORTED")


def _subject_matches(subject, condition):
    if subject.get("grain") != condition["grain"]:
        return False
    ids = condition.get("permanent_ids", [])
    members = subject.get("member_refs")
    if subject["grain"] == "service" and (members is not None or len(ids) > 1):
        if (type(members) is not list or not members or "permanent_id" in subject or "object_version" in subject
                or not ids or any(type(row) is not dict or set(row) != {"id", "version"} for row in members)):
            return False
        normalized = sorted(members, key=lambda row: (row["id"], row["version"]))
        if (members != normalized or len({(row["id"], row["version"]) for row in members}) != len(members)
                or normalized != sorted(ids, key=lambda row: (row["id"], row["version"]))):
            return False
    elif members is not None or "permanent_ids" in condition and (
            not ids or {"id": subject.get("permanent_id"), "version": subject.get("object_version")} not in ids):
        return False
    for key, selection in (("material_class_id", "material_class_ids"), ("substrate_id", "substrate_ids"),
                           ("system_token", "system_tokens"), ("location_id", "location_ids"), ("load_class", "load_classes")):
        if selection in condition and (not condition[selection] or subject.get(key) not in condition[selection]):
            return False
    for key in ("layer_count", "spray_coat"):
        if key in condition and subject.get(key) != condition[key]:
            return False
    if condition.get("minimum_thickness_exclusive"):
        from .numeric_comparison import compare_conversion_boundary
        actual, minimum = subject.get("thickness_m"), condition.get("minimum_thickness_m")
        if actual is None or minimum is None or not compare_conversion_boundary(
                decimal(actual), decimal(minimum), 'greater_than'):
            return False
    for key, minimum, maximum in (("thickness_m", "minimum_thickness_m", "maximum_thickness_m"),
                                  ("width_m", "minimum_width_m", "maximum_width_m")):
        low, high = condition.get(minimum), condition.get(maximum)
        if low is not None or high is not None:
            if subject.get(key) is None:
                return False
            actual = decimal(subject[key])
            if low is not None and actual < decimal(low) or high is not None and actual > decimal(high):
                if key != "thickness_m":
                    return False
                from thickness_applicability import compare_source_thickness_bounds
                try:
                    matched, _, _ = compare_source_thickness_bounds(float(actual),
                        None if low is None else float(decimal(low)), None if high is None else float(decimal(high)))
                except (OverflowError, ValueError):
                    return False
                if not matched:
                    return False
    return True


def _bound_service_subject(context, event, binding, line, resolved=None):
    owned = binding.get("service_scope_bindings", {}).get(line["line_id"])
    if resolved is not None and 'companion_rule' in resolved:
        from .canonical_service_rules import verify_projection
        need(type(owned) is dict and owned['service_scope_token']==line['service_scope_token']
            and owned['frozen_input_ref']==context['frozen_input_ref']
            and set(owned['object_tokens'])==set(line['object_tokens']), 'LCC_EXACT_COMPANION_SCOPE_REQUIRED')
        proof=binding.get('companion_rule_bindings',{}).get(line['line_id'])
        verify_projection(context=context,event=event,binding=binding,line=line,service=resolved,proof=proof)
        need(owned['companion_rule_binding']==proof and owned['subject']['grain']==resolved['companion_rule']['scope_classification']['pricing_grain'],
            'LCC_COMPANION_PRICING_GRAIN_CHANGED')
        need(owned['material_bindings']=={token:row['material_binding'] for token,row in proof['evaluation_input']['objects'].items()},
            'LCC_COMPANION_SCOPE_SOURCE_IDENTITIES_CHANGED')
        return owned['subject']
    kind = event['project_fields']['kind']
    uploaded = (resolved or {}).get('uploaded_removal_projection')
    need(type(owned) is dict and owned.get("service_scope_token") == line["service_scope_token"]
         and (kind == 'terminal' or uploaded is not None and kind == 'replacement'),
         "LCC_EXACT_BOUND_TERMINAL_SERVICE_SCOPE_REQUIRED")
    tokens = line["object_tokens"]
    need(sorted(owned.get("object_tokens", [])) == sorted(tokens) and len(set(tokens)) == len(tokens),
         "LCC_SERVICE_SCOPE_PHYSICAL_MEMBER_SET_CHANGED")
    subject = owned.get("subject", {})
    need(subject.get("grain") == "service" and subject.get("object_id") == line["service_scope_token"]
         and          "permanent_id" not in subject and "object_version" not in subject,
         "LCC_SERVICE_SCOPE_CANNOT_FAKE_SINGLE_MATERIAL_IDENTITY")
    applicability = (uploaded or {}).get('applicability')
    if applicability is not None:
        from .canonical_service_rules import scoped_removal_members
        exiting = binding['_shared_terminal_batches'] if kind == 'terminal' else binding['_shared_replacement_row']['removed_batches']
        selection = scoped_removal_members(applicability, context['object_bindings'], exiting)
        need(set(subject)=={'grain','object_id'} and selection == sorted(tokens),
             'LCC_SCOPED_SERVICE_LAYER_CONDITIONS_UNMET')
    else:
        members = [{"id": context["object_bindings"][token].get("permanent_id"),
            "version": context["object_bindings"][token].get("object_version")} for token in tokens]
        need(all(type(row["id"]) is str and type(row["version"]) is str for row in members)
             and len({(row["id"], row["version"]) for row in members}) == len(tokens)
             and subject.get("member_refs") == sorted(members, key=lambda row: (row["id"], row["version"])),
             "LCC_SERVICE_SCOPE_EXACT_FROZEN_MEMBER_IDENTITIES_REQUIRED")
    need(owned.get("frozen_input_ref") == binding["frozen_input_ref"] == context["frozen_input_ref"]
         and bool(owned.get("source_refs")), "LCC_SERVICE_SCOPE_FREEZE_OR_PROVENANCE_CHANGED")
    if kind == 'terminal':
        expected = {token: binding['_shared_terminal_batches'].get(token) for token in tokens}
        need(all(value is not None for value in expected.values())
             and owned.get('terminal_batch_bindings') == expected
             and all(binding.get('terminal_batch_bindings', {}).get(token) == value for token, value in expected.items()),
             'LCC_SERVICE_SCOPE_ORIGINAL_TERMINAL_COHORT_CHANGED')
    else:
        expected = {token: binding['_shared_replacement_row']['removed_batches'].get(token) for token in tokens}
        need(all(value is not None for value in expected.values()) and owned.get('outgoing_batch_bindings') == expected,
             'LCC_SERVICE_SCOPE_ORIGINAL_REPLACEMENT_COHORT_CHANGED')
    if uploaded is not None and applicability is None:
        need(set(tokens) == set(uploaded['sub_component_types']), 'LCC_UPLOADED_SERVICE_SLOT_COVERAGE_CHANGED')
    return subject


def source_condition_matches(required, actual_value, *, evidence_basis=None):
    expected_value = required["expected"]
    if actual_value["unit"] != expected_value["unit"]:
        return False
    operation = required["operator"]
    if operation == "equals":
        return type(actual_value["value"]) is type(expected_value["value"]) and actual_value["value"] == expected_value["value"]
    key = required["condition_id"]
    expected = decimal(expected_value["value"], "LCC_SOURCE_CONDITION_DECIMAL_EXPECTED:" + key)
    actual = decimal(actual_value["value"], "LCC_SOURCE_CONDITION_DECIMAL_ACTUAL:" + key)
    if (evidence_basis == 'frozen_native_measurement' and key.endswith('_thickness')
            and expected_value['unit'] in ('m','mm') and operation in ('at_most','at_least')):
        from .numeric_comparison import compare_conversion_boundary
        return compare_conversion_boundary(actual, expected, operation,
            native_scale=1000 if expected_value['unit'] == 'mm' else 1)
    return actual <= expected if operation == "at_most" else actual >= expected


def _required_conditions(event, binding, line, use):
    """Check the complete source condition set, all joined by AND.

    The original Owner authenticates these references before constructing this
    record. A user's declaration is usable only if the qualified source use
    explicitly permits it and it matches that same saved event/line input.
    """
    requirements = use["required_conditions"]
    ids = [item["condition_id"] for item in requirements]
    need(len(ids) == len(set(ids)), "LCC_DUPLICATE_SOURCE_CONDITION_ID")
    owned = binding.get("condition_bindings", {}).get(line["line_id"])
    if not requirements and owned is None:
        return []
    need(type(owned) is dict, "LCC_COMPLETE_SOURCE_CONDITION_BINDINGS_REQUIRED")
    need((owned["use_id"], owned["use_version"]) == (use["use_id"], use["use_version"]),
         "LCC_SOURCE_CONDITION_USE_IDENTITY_MISMATCH")
    conditions = owned["conditions"]
    need(set(conditions) == set(ids), "LCC_SOURCE_CONDITION_SET_INCOMPLETE_OR_DIFFERENT")
    results = []
    for required in requirements:
        key = required["condition_id"]
        source_refs = _refs(required["source_refs"])
        actual = conditions[key]
        need(actual["state"] == "known" and actual["actual"] is not None,
             "LCC_SOURCE_CONDITION_UNKNOWN:" + key)
        need(actual["evidence_basis"] in required["allowed_evidence_bases"],
             "LCC_SOURCE_CONDITION_EVIDENCE_BASIS_NOT_PERMITTED:" + key)
        evidence_refs = _refs(actual["source_refs"])
        expected_value, actual_value = required["expected"], actual["actual"]
        need(actual_value["unit"] == expected_value["unit"], "LCC_SOURCE_CONDITION_UNIT_MISMATCH:" + key)
        if actual["evidence_basis"] == "explicit_project_declaration":
            declared = event["project_fields"].get("condition_inputs", {}).get(line["line_id"], {}).get(key)
            need(type(declared) is dict and all(type(declared.get(field)) is type(actual_value[field])
                 and declared.get(field) == actual_value[field] for field in ("value", "unit")),
                 "LCC_SOURCE_CONDITION_NOT_BOUND_TO_SAVED_PROJECT_INPUT:" + key)
        operation = required["operator"]
        need(source_condition_matches(required, actual_value, evidence_basis=actual['evidence_basis']),
             "LCC_SOURCE_CONDITION_NOT_SATISFIED:" + key)
        results.append({"condition_id": key, "operator": operation, "expected": deepcopy(expected_value),
            "actual": deepcopy(actual_value), "evidence_basis": actual["evidence_basis"],
            "source_refs": source_refs, "evidence_refs": evidence_refs,
            **({"evidence_scope":actual["reason"]} if actual.get("reason") is not None else {})})
    return results


def _event_binding(event, context, shared_schedule):
    project, binding = event["project_fields"], event.get("owner_binding")
    need(type(binding) is dict, "LCC_ORIGINAL_OWNER_EVENT_BINDING_REQUIRED")
    need(binding["frozen_input_ref"] == context["frozen_input_ref"], "LCC_EVENT_FREEZE_MISMATCH")
    _refs(binding["source_refs"])
    year = decimal(binding["event_year"])
    need(0 <= year <= 50, "LCC_EVENT_OUTSIDE_UNCHANGED_50_YEAR_SCOPE")
    for token in project["object_tokens"]:
        subject = context["object_bindings"].get(token)
        need(type(subject) is dict, "LCC_OBJECT_NOT_IN_CURRENT_SCOPED_FREEZE")
    if project["kind"] == "initial_installation":
        need(year == 0, "LCC_INITIAL_INSTALLATION_YEAR_MUST_BE_ZERO")
    if project["kind"] not in ("replacement", "terminal"):
        return binding
    need(type(shared_schedule) is dict, "LCC_ORIGINAL_SHARED_SCHEDULE_REQUIRED")
    validate_record(shared_schedule, SCHEDULE)
    need(shared_schedule["frozen_input_ref"] == context["frozen_input_ref"], "LCC_SHARED_SCHEDULE_FREEZE_MISMATCH")
    _refs([shared_schedule["schedule_ref"]])
    if project["kind"] == "replacement":
        need(year < 50, "LCC_YEAR_50_IS_RETIREMENT_NOT_NEW_INSTALLATION")
        selected = binding.get("shared_schedule_event_id")
        rows = [row for row in shared_schedule["events"] if row["event_id"] == selected]
        need(len(rows) == 1 and decimal(rows[0]["event_year"]) == year
             and set(project["object_tokens"]) <= set(rows[0]["object_tokens"]), "LCC_EXACT_SHARED_REPLACEMENT_EVENT_REQUIRED")
        return {**binding, "_shared_replacement_row": rows[0]}
    else:
        need(year == 50, "LCC_TERMINAL_EVENT_YEAR_MUST_BE_FIFTY")
        return {**binding, "_shared_terminal_batches": shared_schedule["terminal_batches"]}


def _scaffold(event, binding):
    scaffold = event["project_fields"].get("scaffolding")
    need(type(scaffold) is dict and scaffold.get("access_required") is True, "LCC_SCAFFOLD_ACCESS_EVENT_REQUIRED")
    evidence = binding.get("scaffold_evidence")
    need(type(evidence) is dict, "LCC_SCAFFOLD_NATIVE_COVERAGE_EVIDENCE_REQUIRED")
    widths = [name for name in ("width_m", "width_class_literal") if name in scaffold]
    need(len(widths) == 1, "LCC_SCAFFOLD_EXACT_WIDTH_REPRESENTATION_REQUIRED")
    for name in ("setup_token", "work_zone", "system_token", "load_class", "coverage_geometry_token", *widths):
        need(name in scaffold and evidence.get(name) == scaffold[name], "LCC_SCAFFOLD_CONDITION_NOT_BOUND:" + name)
    need(set(scaffold.get("served_object_tokens", [])) == set(event["project_fields"]["object_tokens"]),
         "LCC_SCAFFOLD_COMPLETE_ACTUAL_OBJECT_SET_REQUIRED")
    need(type(scaffold.get("sharing_basis")) is str and bool(scaffold["sharing_basis"]), "LCC_SHARED_ACCESS_BASIS_REQUIRED")
    _refs(evidence["source_refs"])
    duration = decimal(scaffold.get("duration_weeks"), "LCC_ACTUAL_EVENT_DURATION_REQUIRED")
    return scaffold, evidence, duration


def _quantity(line, binding, fact, use):
    owned = binding["quantity_bindings"].get(line["line_id"])
    need(type(owned) is dict and line["quantity"] is not None, "LCC_OWNER_NATIVE_QUANTITY_REQUIRED")
    quantity = line["quantity"]
    need(quantity["value"] == owned["value"] and quantity["unit"] == owned["unit"] == fact["quantity_unit"],
         "LCC_NATIVE_QUANTITY_UNIT_OR_FROZEN_VALUE_MISMATCH")
    need(owned["measurement_rule_ref"] == use["measurement_rule_ref"], "LCC_SOURCE_MEASUREMENT_RULE_MISMATCH")
    need(owned["measurement_basis"] in use["allowed_quantity_bases"], "LCC_PROJECT_APPROXIMATION_NOT_SOURCE_NATIVE_BILLING")
    _refs(owned["source_refs"])
    value = decimal(quantity["value"])
    conversion = owned.get("conversion")
    if owned["measurement_basis"] == "source_native_converted":
        need(type(conversion) is dict, "LCC_NATIVE_UNIT_CONVERSION_EVIDENCE_REQUIRED")
    if conversion is not None:
        _refs(conversion["rule_refs"])
        factor = decimal(conversion["factor"])
        need(factor > 0 and decimal(conversion["input"]["value"]) * factor == value,
             "LCC_NATIVE_UNIT_CONVERSION_VALUE_MISMATCH")
    return value, owned


def _coverage(line, binding):
    coverage = binding["coverage_bindings"].get(line["line_id"])
    need(type(coverage) is list and coverage, "LCC_QUALIFIED_ATOMIC_SERVICE_COVERAGE_REQUIRED")
    need({row["object_token"] for row in coverage} == set(line["object_tokens"]), "LCC_SERVICE_OBJECT_COVERAGE_MISMATCH")
    for row in coverage:
        need(set(row["operations"]) <= set(line["operations"]) and 0 < decimal(row["fraction"]) <= 1,
             "LCC_SERVICE_ATOMIC_COVERAGE_INVALID")
    for token in line["object_tokens"]:
        need(set(line["operations"]) == {operation for row in coverage if row["object_token"] == token for operation in row["operations"]},
             "LCC_SERVICE_OPERATION_COVERAGE_INCOMPLETE")
    return deepcopy(coverage)


def _time(profile, event, binding, line, fact):
    payment_date = line.get("payment_date", event["project_fields"]["payment_date"])
    need(payment_date is not None, "LCC_PAYMENT_DATE_REQUIRED")
    payment, valuation = date.fromisoformat(payment_date), date.fromisoformat(profile["valuation_date"])
    if profile["year_fraction_basis"] == "actual_365_fixed":
        need(fact["price_date_state"] == "exact_date" and fact["price_base_date"] is not None,
             "LCC_EXACT_PRICE_DATE_REQUIRED_FOR_ACTUAL_DAY_BASIS")
        price_date = date.fromisoformat(fact["price_base_date"])
        need(payment >= price_date and payment >= valuation, "LCC_NEGATIVE_ELAPSED_TIME_OUTSIDE_PROFILE")
        tau, t = Fraction((payment - price_date).days, 365), Fraction((payment - valuation).days, 365)
        time_refs = []
    else:
        owned = binding.get("cashflow_time_bindings", {}).get(line["line_id"])
        need(type(owned) is dict, "LCC_INDEPENDENT_OWNER_TAU_AND_T_REQUIRED")
        tau, t = decimal(owned["tau_years"]), decimal(owned["t_years"])
        time_refs = _refs(owned["source_refs"])
        need(fact["price_base_date"] is not None or fact["price_base_period"] is not None,
             "LCC_SOURCE_PRICE_BASE_PERIOD_REQUIRED")
        if fact["price_base_date"] == profile["valuation_date"]:
            need(tau == t, "LCC_EQUAL_PRICE_AND_VALUATION_BASE_REQUIRES_EQUAL_ELAPSED_TIME")
        if fact["price_base_date"] == payment_date:
            need(tau == 0, "LCC_PAYMENT_AT_PRICE_BASE_REQUIRES_ZERO_GROWTH_TIME")
        if payment_date == profile["valuation_date"]:
            need(t == 0, "LCC_PAYMENT_AT_VALUATION_REQUIRES_ZERO_DISCOUNT_TIME")
    return tau, t, {"price_base_date": fact["price_base_date"], "price_base_period": fact["price_base_period"],
        "price_period_literal": fact["price_period_literal"], "price_date_state": fact["price_date_state"],
        "occurrence_date": event["project_fields"]["occurrence_date"], "payment_date": payment_date,
        "payment_date_source": "individual_service" if "payment_date" in line else "explicit_event_payment_date",
        "valuation_date": profile["valuation_date"], "year_fraction_basis": profile["year_fraction_basis"],
        "tau_years": _string(tau), "t_years": _string(t),
        "tau_fraction": {"numerator": str(tau.numerator), "denominator": str(tau.denominator)},
        "t_fraction": {"numerator": str(t.numerator), "denominator": str(t.denominator)}, "time_source_refs": time_refs}


def _flow(context, profile, profile_problem, event, binding, line, resolved, *, time_resolver=None, source_price_reporting=False):
    category = _category(event["project_fields"]["kind"], line["operations"])
    need(set(line["object_tokens"]) <= set(event["project_fields"]["object_tokens"]), "LCC_SERVICE_OBJECT_OUTSIDE_EVENT")
    need(type(resolved) is dict, "LCC_EXACT_QUALIFIED_SERVICE_NOT_RESOLVED")
    fact, use = resolved.get("price_fact"), resolved.get("service_use")
    validate_record(fact, PRICE_FACT)
    validate_record(use, SERVICE_USE)
    qualifications = _refs(resolved.get("qualification_refs"))
    registered_refs = _refs(resolved.get("registered_source_refs"))
    need((fact["service_id"], fact["service_version"]) == (use["service_id"], use["service_version"]),
         "LCC_SERVICE_PRICE_USE_IDENTITY_OR_VERSION_CONFLICT")
    from .canonical_service_rules import internal_data_eligible, correlated_provisional_eligible, uploaded_service_eligible
    from .canonical_initial_service import provisional_initial_service_eligible,project_repeated_service_eligible
    provisional_initial=provisional_initial_service_eligible(resolved,event,line)
    project_repeat=project_repeated_service_eligible(resolved,context,event,binding,line)
    correlated = correlated_provisional_eligible(resolved)
    uploaded = uploaded_service_eligible(resolved)
    need(fact["source_observation_or_review_state"] != "source_observation" or uploaded or internal_data_eligible(resolved) or provisional_initial or project_repeat,
         "LCC_SOURCE_OBSERVATION_IS_NOT_QUALIFIED_SERVICE")
    if fact["price_date_state"] == "exact_date":
        need(fact["price_base_date"] is not None, "LCC_EXACT_PRICE_DATE_STATE_REQUIRES_DATE")
    else:
        need(fact["price_base_date"] is None, "LCC_SOURCE_PERIOD_MUST_NOT_INVENT_EXACT_PRICE_DATE")
        if fact["price_date_state"] == "source_period_only":
            need(fact["price_base_period"] is not None, "LCC_DECLARED_SOURCE_PRICE_PERIOD_REQUIRED")
        if fact["price_date_state"] == "source_literal_only":
            from .canonical_lcc_contracts import initial_literal_reference_eligible
            need(initial_literal_reference_eligible(resolved, event, line) or project_repeat,
                 "LCC_LITERAL_SOURCE_PRICE_REQUIRES_EXACT_INITIAL_PROJECTION")
    accepted = resolved.get("current_source_use_acceptance")
    if accepted is not None:
        need(accepted.get("state") == "exact_current_source_owner_accepted_conditional_use"
             and use["qualification_state"] == "unavailable"
             and accepted.get("price_fact_semantic_sha256") == digest(fact)
             and accepted.get("service_use_semantic_sha256") == digest(use)
             and accepted.get("accepted_scope") == {
                 "Use_identity": {"id": use["use_id"], "version": use["use_version"]},
                 "source_position": fact["source_position"]}
             and all(ref in qualifications for ref in _refs([
                 accepted["qualification_ref"], accepted["source_owner_acceptance_ref"]])),
             "LCC_EXACT_CURRENT_SERVICE_USE_ACCEPTANCE_CHANGED")
    need(correlated or accepted is not None or use["qualification_state"] == "qualified_for_declared_use" and not use["missing_inputs"],
         "LCC_SERVICE_USE_NOT_QUALIFIED")
    need(event["project_fields"]["kind"] in use["allowed_event_kinds"], "LCC_SERVICE_EVENT_USE_NOT_PERMITTED")
    need(line["purpose"] in use["allowed_purposes"],
         "LCC_MAINTENANCE_SENSITIVITY_NOT_MAIN_LCC" if line["purpose"] == "main_lcc" and "maintenance_sensitivity" in use["allowed_purposes"] else "LCC_SERVICE_PURPOSE_NOT_PERMITTED")
    normalized=resolved.get("operation_normalization")
    allowed=set(fact["included_operations"])
    if accepted is not None or correlated:
        allowed.update(use["operations"])
    if normalized is not None:
        need(normalized.get("state")=="exact_owner_operation_normalization"
             and normalized.get("price_fact_semantic_sha256")==digest(fact)
             and normalized.get("service_use_semantic_sha256")==digest(use)
             and normalized.get("original_source_operations")==fact["included_operations"]
             and normalized.get("operations")==use["operations"] and len(use["operations"])==1,
             "LCC_EXACT_OWNER_OPERATION_NORMALIZATION_CHANGED")
        _refs([normalized["decision_ref"]])
        parent=normalized["qualification_ref"]
        need(any(ref["record_id"]==parent["relative_path"] and ref["sha256"]==parent["sha256"] for ref in qualifications),
             "LCC_OPERATION_NORMALIZATION_QUALIFIED_PARENT_NOT_RETAINED")
        allowed.update(normalized["operations"])
    need(set(line["operations"]) <= set(use["operations"]) <= allowed, "LCC_SERVICE_OPERATION_NOT_IN_QUALIFIED_SOURCE_SCOPE")
    need(not set(line["operations"]) & set(fact["excluded_operations"] + fact["unknown_operations"]), "LCC_SERVICE_SCOPE_UNKNOWN_OR_EXCLUDED")
    from .canonical_lcc_contracts import initial_literal_reference_eligible
    need(fact["price_basis"] == "original_unadjusted"
         or source_price_reporting is True and fact["price_basis"] == "unknown"
         and (initial_literal_reference_eligible(resolved, event, line) or project_repeat),
         "LCC_ORIGINAL_UNADJUSTED_PRICE_REQUIRED_NO_DOUBLE_ESCALATION")
    need(fact["unit_net_price"] is not None, "LCC_ORIGINAL_NET_SERVICE_PRICE_MISSING")
    _refs(fact["source_refs"])
    _refs(use["source_refs"])
    condition_assessments = _required_conditions(event, binding, line, use)
    if 'companion_rule' in resolved:
        from .canonical_service_rules import verify_projection
        proof=binding.get('companion_rule_bindings',{}).get(line['line_id'])
        checked=verify_projection(context=context,event=event,binding=binding,line=line,service=resolved,proof=proof)
        condition_assessments += [{'condition_id':key,**value} for key,value in checked['conditions'].items()]
    quantity, owned_quantity = _quantity(line, binding, fact, use)
    coverage = _coverage(line, binding)
    if set(line["operations"]) & {"demolition", "disposal"}:
        if event["project_fields"]["kind"] == "replacement":
            removed = binding["_shared_replacement_row"]["removed_batches"]
            need(all(token in removed for token in line["object_tokens"]),
                 "LCC_REPLACED_BATCH_EVIDENCE_REQUIRED_FOR_REMOVAL_DISPOSAL")
        if event["project_fields"]["kind"] == "terminal":
            actual, terminal = binding.get("terminal_batch_bindings", {}), binding["_shared_terminal_batches"]
            need(all(token in actual and terminal.get(token) == actual[token] for token in line["object_tokens"]),
                 "LCC_LAST_IN_PLACE_BATCH_EVIDENCE_REQUIRED")
    multiplier, billing = Fraction(1), None
    scaffold = None
    if category == "scaffolding":
        need("service_scope_token" not in line, "LCC_TERMINAL_SERVICE_SCOPE_CANNOT_REBIND_SCAFFOLD")
        scaffold, evidence, duration = _scaffold(event, binding)
        subject = {"grain": "service", "system_token": scaffold["system_token"], "load_class": scaffold["load_class"],
            **{key: scaffold[key] for key in ("width_m", "width_class_literal") if key in scaffold}}
        need(all(_subject_matches(subject, condition) for condition in use["subject_conditions"]), "LCC_SCAFFOLD_SYSTEM_OR_CONDITION_NOT_APPLICABLE")
        if fact["billing"]["kind"] == "native_weeks":
            need(set(line["operations"]) == {"scaffold_rental"}, "LCC_TIME_RATE_REQUIRES_RENTAL_OPERATION")
            need(fact["native_unit"] == "m2week" and fact["quantity_unit"] == "m2",
                 "LCC_NATIVE_WEEK_RATE_REQUIRES_AREA_NOT_AREA_TIME_QUANTITY")
        elif fact["billing"]["kind"] == "once":
            need(fact["native_unit"] == fact["quantity_unit"], "LCC_ONCE_RATE_REQUIRES_ALREADY_NATIVE_QUANTITY")
        multiplier, billing = _period_multiplier(duration, fact["billing"])
    else:
        need(fact["billing"]["kind"] == "once", "LCC_NON_ACCESS_SERVICE_BILLING_RULE_NOT_SUPPORTED")
        if line.get("service_scope_token") is not None:
            subject = _bound_service_subject(context, event, binding, line, resolved)
            need(all((condition["grain"] == "service" or "companion_rule" in resolved) and _subject_matches(subject, condition)
                 for condition in use["subject_conditions"]), "LCC_EXACT_SERVICE_MEMBER_SET_NOT_APPLICABLE")
        elif not correlated:
            for token in line["object_tokens"]:
                need(all(_subject_matches(context["object_bindings"][token], condition) for condition in use["subject_conditions"]),
                     "LCC_SERVICE_SUBJECT_GRAIN_THICKNESS_SUBSTRATE_NOT_APPLICABLE")
    amount = quantity * multiplier * decimal(fact["unit_net_price"])
    cost_basis_rule = None
    if fact["price_kind"] == "cost_basis_rate":
        # The only rate rule in this version is the retained 0.1% annual
        # maintenance sensitivity. Its main-LCC use is never inferred.
        need(category == "maintenance" and line["purpose"] == "maintenance_sensitivity"
             and decimal(fact["unit_net_price"]) == Fraction(1, 1000), "LCC_COST_BASIS_RULE_OUTSIDE_RETAINED_SENSITIVITY")
        year = decimal(binding["event_year"])
        need(year.denominator == 1 and 1 <= year <= 50, "LCC_RETAINED_MAINTENANCE_ANNUAL_YEARS_1_TO_50_REQUIRED")
        try:
            # Preserve the exact existing R2 annual-rule operation, including
            # its Python float round; do not rewrite a historical method as
            # Decimal rounding. Only the new scenario's timing is separate.
            annual = round(float(quantity) * 0.001, 6)
            need(math.isfinite(annual), "LCC_MAINTENANCE_COST_BASIS_NUMERIC_RANGE_INVALID")
        except (OverflowError, ValueError):
            raise CostInputError("LCC_MAINTENANCE_COST_BASIS_NUMERIC_RANGE_INVALID") from None
        amount = Fraction(str(annual))
        cost_basis_rule = {"rule": "round_C0_times_0_001_to_6_decimals", "purpose": "maintenance_sensitivity",
                           "rounding": "existing_R2_Python_float_round_operation", "main_lcc_operand": False}
    value = {"cashflow_id": "lcc-cashflow:sha256:" + digest({"frozen_input_ref": context["frozen_input_ref"],
                 "physical_event_id": binding["physical_event_id"], "line": line, "price_fact": fact, "service_use": use,
                 "coverage": coverage, "quantity_binding": owned_quantity,
                 "condition_assessments": condition_assessments, "profile": profile,
                 **({"operation_normalization":normalized} if normalized is not None else {}),
                  **({"current_source_use_acceptance":accepted} if accepted is not None else {}),
                 **({"project_accounting":resolved["project_accounting"]} if resolved.get("project_accounting") is not None else {})}),
        "status": "calculated", "category": category, "purpose": line["purpose"], "operations": list(line["operations"]),
        "event_id": event["event_id"], "physical_event_id": binding["physical_event_id"], "event_kind": event["project_fields"]["kind"],
        "event_year": binding["event_year"], "line_ids": [line["line_id"]], "observation_event_ids": [event["event_id"]],
        "object_tokens": list(line["object_tokens"]), "service_id": fact["service_id"], "service_version": fact["service_version"],
        "use_id": use["use_id"], "use_version": use["use_version"], "source_position": fact["source_position"],
        "source_amount_field": fact["source_amount_field"], "net_basis": "net", "currency": "EUR",
        "quantity": deepcopy(line["quantity"]), "quantity_binding": deepcopy(owned_quantity),
        "billed_native_quantity": {"value": lexeme(quantity * multiplier), "unit": fact["native_unit"]},
        "billing": billing, "original_unit_net_price": fact["unit_net_price"],
        "base_amount": lexeme(amount), "nominal_amount": None, "present_value": None,
        "timing": {"price_base_date": fact["price_base_date"], "price_base_period": fact["price_base_period"],
            "price_period_literal": fact["price_period_literal"], "price_date_state": fact["price_date_state"],
            "occurrence_date": event["project_fields"]["occurrence_date"], "payment_date": line.get("payment_date", event["project_fields"]["payment_date"]),
            "payment_date_source": "individual_service" if "payment_date" in line else "explicit_event_payment_date",
            "valuation_date": profile.get("valuation_date") if type(profile) is dict else None,
            "year_fraction_basis": profile.get("year_fraction_basis") if type(profile) is dict else None,
            "tau_years": None, "t_years": None},
        "source_scope": {key: deepcopy(fact[key]) for key in ("included_operations", "excluded_operations", "unknown_operations", "source_scope_notes")},
        "coverage": coverage, "source_refs": deepcopy(fact["source_refs"] + use["source_refs"]),
        "qualification_refs": qualifications, "registered_source_refs": registered_refs,
        "condition_assessments": condition_assessments,
        "missing_inputs": [], "qualification_created": False}
    if normalized is not None:value["operation_normalization"]=deepcopy(normalized)
    if accepted is not None:value["current_source_use_acceptance"]=deepcopy(accepted)
    if resolved.get('internal_service_data_binding') is not None:
        value['internal_service_data_binding']=deepcopy(resolved['internal_service_data_binding'])
        value['companion_rule_ref']=deepcopy(resolved['companion_rule_ref'])
        value['source_evidence']=deepcopy(resolved['source_evidence'])
        value['calculation_scope']='provisional_early_screening'
        value['formal_admission_allowed']=False
    if uploaded:
        value['uploaded_service_source'] = deepcopy(resolved.get('uploaded_scaffold_projection') or resolved['uploaded_removal_projection'])
        value['calculation_scope'] = 'provisional_early_screening'
        value['formal_admission_allowed'] = False
    if correlated:
        value['correlated_source_scope'] = deepcopy(checked['correlated_source_scope'])
    if resolved.get("initial_installed_facts") is not None:
        value["initial_installed_facts"] = deepcopy(resolved["initial_installed_facts"])
    if project_repeat:
        value['project_repeated_work']=deepcopy(resolved['project_repeated_work'])
    if provisional_initial or project_repeat:
        value['source_evidence']=deepcopy(resolved['source_evidence'])
        value['calculation_scope']='provisional_early_screening'
        value['formal_admission_allowed']=False
    accounting=resolved.get("project_accounting")
    if accounting is not None and category in ("initial_installation","replacement_installation"):
        need(accounting.get("state")=="excluded_by_explicit_human_demo_policy"
             and accounting.get("frozen_input_ref")==context["frozen_input_ref"]
             and accounting.get("source_inclusion_facts_changed") is False
             and accounting.get("maintenance_basis_expanded") is False,
             "LCC_EXACT_NEW_CONTEXT_ACCOUNTING_BINDING_REQUIRED")
        _refs([accounting["policy_ref"],*accounting["qualification_refs"]])
        value["project_accounting"]=deepcopy(accounting)
    if cost_basis_rule is not None:
        value["cost_basis_rule"] = cost_basis_rule
    if scaffold is not None:
        value["access_package_id"] = scaffold["setup_token"]
        value["work_zone"] = scaffold["work_zone"]
        value["duration_weeks"] = scaffold["duration_weeks"]
    try:
        need(profile_problem is None, profile_problem or "LCC_EXPLICIT_ECONOMIC_PROFILE_REQUIRED")
        tau, t, timing = (time_resolver or _time)(profile, event, binding, line, fact)
        growth = (Decimal(1) + Decimal(profile["annual_growth_rate"])) ** _decimal(tau)
        discount = (Decimal(1) + Decimal(profile["annual_discount_rate"])) ** _decimal(t)
        nominal, present = _decimal(amount) * growth, _decimal(amount) * growth / discount
        need(nominal.is_finite() and present.is_finite(), "LCC_CASHFLOW_NUMERIC_RANGE_INVALID")
        value.update(nominal_amount=_string(nominal), present_value=_string(present), timing=timing,
            annual_growth_rate=profile["annual_growth_rate"], annual_discount_rate=profile["annual_discount_rate"],
            growth_factor=_string(growth), discount_factor=_string(discount), price_adjustment_count=1)
    except (CostInputError, LccContractError, ArithmeticError, ValueError) as error:
        value.update(status="unavailable", missing_inputs=[str(error)])
    return value


def _unavailable_flow(context, event, line, reason):
    try:
        category = _category(event["project_fields"]["kind"], line["operations"])
    except CostInputError:
        category = "unclassified"
    return {"cashflow_id": "lcc-unavailable:sha256:" + digest({"event": event, "line": line, "reason": reason}),
        "status": "unavailable", "category": category, "purpose": line["purpose"], "operations": deepcopy(line["operations"]),
        "event_id": event["event_id"], "physical_event_id": event.get("owner_binding", {}).get("physical_event_id"),
        "event_kind": event["project_fields"]["kind"], "line_ids": [line["line_id"]], "observation_event_ids": [event["event_id"]],
        "object_tokens": deepcopy(line["object_tokens"]), "base_amount": None, "nominal_amount": None, "present_value": None,
        "currency": "EUR", "coverage": [], "missing_inputs": [reason], "qualification_created": False}


def _amounts(flows, *, missing=(), status=None, explicit_zero=False):
    reasons = sorted(set(missing) | {reason for flow in flows for reason in flow["missing_inputs"]})
    result = {"status": status or ("unavailable" if reasons else "calculated"), "currency": "EUR",
        "cashflow_ids": sorted({flow["cashflow_id"] for flow in flows}), "missing_inputs": reasons}
    for field in ("base_amount", "nominal_amount", "present_value"):
        known = [Decimal(flow[field]) for flow in flows if flow.get(field) is not None]
        complete = bool(flows) and len(known) == len(flows)
        result[field] = _string(sum(known, Decimal(0))) if complete and not reasons else "0" if explicit_zero else None
        result["known_" + field + "_subtotal"] = _string(sum(known, Decimal(0))) if known else None
    return result


def installation_access_overlaps(flows):
    """Absence of an installation inclusion declaration is not exclusion."""
    result=[]
    for access in flows:
        if access.get("category")!="scaffolding":continue
        for installed in flows:
            if (installed.get("category") not in ("initial_installation","replacement_installation")
                    or access.get("physical_event_id")!=installed.get("physical_event_id")
                    or not set(access.get("object_tokens",[]))&set(installed.get("object_tokens",[]))):continue
            operations=set(access.get("operations",[]))
            scope=installed.get("source_scope",{})
            accounting=installed.get("project_accounting",{})
            if accounting.get("state")=="excluded_by_explicit_human_demo_policy":continue
            if operations and operations<=set(scope.get("excluded_operations",[])):continue
            result.append({"installation_cashflow_id":installed["cashflow_id"],"access_cashflow_id":access["cashflow_id"],
                "event_kind":installed.get("event_kind"),"reason":"unavailable_overlap_unknown"})
    return result


def _nonadditive_amounts(value):
    value=deepcopy(value)
    value["status"]="unavailable_overlap_unknown"
    value["missing_inputs"]=sorted(set(value["missing_inputs"]+["LCC_INSTALLATION_ACCESS_OVERLAP_UNKNOWN"]))
    for field in ("base_amount","nominal_amount","present_value"):
        value[field]=value["known_"+field+"_subtotal"]=None
    return value


def _shared_scaffold_scope(event, owner_context):
    """Owner-bound external scope is not a component charge or known zero."""
    fields = event['project_fields']
    scaffold = fields.get('scaffolding') or {}
    if scaffold.get('sharing_basis') != SHARED_SCOPE_BASIS:
        return False
    evidence = event.get('owner_binding', {}).get('scaffold_evidence') or {}
    refs = evidence.get('source_refs')
    _refs(refs)
    need(fields['kind'] in ('initial_installation','replacement') and scaffold.get('access_required') is True
        and scaffold.get('allocation',{}).get('method') == 'unallocated'
        and sorted(scaffold.get('served_object_tokens',[])) == sorted(fields['object_tokens'])
        and all(evidence.get(key) == scaffold.get(key) and scaffold.get(key) for key in
            ('setup_token','work_zone','system_token','coverage_geometry_token'))
        and len({scaffold[key] for key in ('setup_token','system_token','coverage_geometry_token')}) == 3
        and {scaffold[key] for key in ('setup_token','system_token','coverage_geometry_token')} <= {ref['record_id'] for ref in refs}
        and refs == owner_context['required_categories']['scaffolding']['source_refs']
        and owner_context['frozen_input_ref'] in refs
        and not any(set(line['operations']) & SCAFFOLD_OPS for line in fields['services']),
        'LCC_SHARED_BUILDING_SCAFFOLD_SCOPE_NOT_BOUND_OR_COMPONENT_CHARGE')
    return True


def _allocation(flows, event):
    scaffold = event["project_fields"].get("scaffolding")
    if not scaffold or not scaffold.get("access_required") or not flows:
        return {"status": "not_applicable", "allocations": [], "whole_package_amount_unchanged": True}
    package = _amounts(flows)
    result = {"status": "unallocated", "allocations": [], "whole_package": package,
        "whole_package_amount_unchanged": True, "billed_quantities_are_not_allocation_areas": True, "missing_inputs": []}
    allocation = scaffold.get("allocation")
    if not allocation or allocation["method"] == "unallocated":
        return result
    try:
        tokens = set(scaffold["served_object_tokens"])
        evidence = event.get("owner_binding", {}).get("scaffold_evidence", {})
        if allocation["method"] == "service_area":
            partition = evidence.get("allocation_partition")
            need(type(partition) is dict and all(partition.get(key) is True for key in
                ("same_work_conditions", "complete", "non_overlapping")), "LCC_AREA_ALLOCATION_REQUIRES_SAME_COMPLETE_NONOVERLAPPING_CONDITIONS")
            _refs(partition["source_refs"])
            rows = allocation.get("service_areas", [])
            need(rows == partition["service_areas"] and {row["object_token"] for row in rows} == tokens
                 and len(rows) == len(tokens) and set(partition["object_tokens"]) == tokens,
                 "LCC_AREA_ALLOCATION_NOT_BOUND_TO_COMPLETE_OBJECT_SET")
            ids = [part for row in rows for part in row["partition_ids"]]
            need(len(ids) == len(set(ids)) and set(ids) == set(partition["partition_ids"]), "LCC_OVERLAPPING_OR_INCOMPLETE_SERVICE_AREA_PARTITIONS")
            areas = {row["object_token"]: decimal(row["area"]) for row in rows}
            total = sum(areas.values(), Fraction(0))
            need(total > 0, "LCC_POSITIVE_SERVICE_AREA_REQUIRED_FOR_AREA_SHARES")
            weights = {token: amount / total for token, amount in areas.items()}
            result["served_areas"] = deepcopy(rows)
        else:
            rows = allocation.get("weights", [])
            need(len(rows) == len(tokens) and {row["object_token"] for row in rows} == tokens,
                 "LCC_EXPLICIT_WEIGHT_REQUIRED_FOR_EVERY_SERVED_OBJECT")
            weights = {row["object_token"]: decimal(row["weight"]) for row in rows}
            need(sum(weights.values(), Fraction(0)) == 1, "LCC_EXPLICIT_NONNEGATIVE_WEIGHTS_MUST_SUM_TO_ONE")
            _refs(evidence.get("weight_basis_refs"))
        out = [{"object_token": token, "weight": _string(weight),
                "weight_fraction": {"numerator": str(weight.numerator), "denominator": str(weight.denominator)}}
               for token, weight in sorted(weights.items())]
        for field in ("base_amount", "nominal_amount", "present_value"):
            total_value = package[field]
            allocated = Decimal(0)
            for index, row in enumerate(out):
                amount = None
                if total_value is not None:
                    amount = Decimal(total_value) - allocated if index == len(out) - 1 else Decimal(total_value) * _decimal(weights[row["object_token"]])
                    allocated += amount
                row[field] = None if amount is None else _string(amount)
            if total_value is not None:
                need(allocated == Decimal(total_value), "LCC_ALLOCATION_CHANGED_WHOLE_PACKAGE_AMOUNT")
        result.update(status="allocated", allocations=out, method=allocation["method"], rationale=allocation["rationale"],
                      precision_residual_policy="last_sorted_object_receives_decimal_precision_residual")
    except (CostInputError, KeyError, TypeError) as error:
        result["missing_inputs"] = [str(error)]
    return result


def _compute(owner_context, economic_profile, event_set, resolved_services, shared_schedule, *, time_resolver=None, record_validator=None, source_price_reporting=False, component_own_scope=False):
    validate = record_validator or validate_record
    validate(owner_context, OWNER_CONTEXT)
    validate(event_set, EVENT_SET)
    need(type(resolved_services) is dict, "LCC_OWNER_RESOLVED_SERVICE_MAP_REQUIRED")
    profile_problem = None
    try:
        validate(economic_profile, PROFILE)
        _refs(economic_profile["source_refs"])
    except (LccContractError, CostInputError, TypeError) as error:
        from .canonical_lcc_contracts import PROJECT_PROFILE
        prefix = ("LCC_EXPLICIT_PROJECT_NOMINAL_PROFILE_REQUIRED:" if type(economic_profile) is dict
                  and economic_profile.get('schema_version') == PROJECT_PROFILE
                  else "LCC_EXPLICIT_VERSIONED_NOMINAL_3_3_PROFILE_REQUIRED:")
        profile_problem = prefix + str(error)
    work_package_only = owner_context.get('schema_version') == 'mas-building-work-package-lcc-owner-context/1.0'
    if work_package_only:
        need(owner_context.get('cost_scope') == 'building_scaffold_work_package_only' and
             all(row.get('grain') == 'service' for row in owner_context['object_bindings'].values()) and
             (owner_context['required_categories']['scaffolding']['state'] == 'required' or
              owner_context['required_categories']['scaffolding']['state'] == 'not_required' and
              bool(event_set['events']) and all(event['project_fields'].get('scaffolding', {}).get('access_required') is False and
                  not event['project_fields']['services'] and event.get('owner_binding', {}).get('scaffold_evidence', {}).get('access_not_required_refs')
                  for event in event_set['events'])) and
             all(row['state'] == 'not_required' for key, row in owner_context['required_categories'].items() if key != 'scaffolding') and
             all(row.get('builtin_scaffold_study_projection', {}).get('schema_version') ==
                 'mas-builtin-scaffold-study-price-projection/1.0' or
                 row.get('uploaded_scaffold_projection', {}).get('schema_version') == 'mas-uploaded-scaffold-price-projection/1.0'
                 for row in resolved_services.values()),
             'LCC_BUILDING_WORK_PACKAGE_SCOPE_MUST_NOT_CLAIM_COMPONENT_OR_BUILDING_LCC')
    flows, event_views, physical_events, event_ids, charges, setups = [], [], {}, {}, {}, {}
    coverage_cells = {}
    event_missing = {}
    shared_scope_events = {event['event_id'] for event in event_set['events'] if _shared_scaffold_scope(event, owner_context)}
    for event in event_set["events"]:
        event_key, event_hash = event["event_id"], digest(event)
        if event_key in event_ids:
            need(event_ids[event_key] == event_hash, "LCC_IMMUTABLE_EVENT_ID_CONFLICT")
            continue
        event_ids[event_key] = event_hash
        project, binding = event["project_fields"], event.get("owner_binding", {})
        physical = binding.get("physical_event_id")
        missing = []
        try:
            binding = _event_binding(event, owner_context, shared_schedule)
        except (CostInputError, LccContractError, KeyError) as error:
            missing.append(str(error))
        if physical is not None:
            body = deepcopy(event)
            body.pop("event_id")
            signature = digest(body)
            if physical in physical_events:
                need(physical_events[physical][0] == signature, "LCC_CONFLICTING_REPEATED_PHYSICAL_EVENT")
                original_id = physical_events[physical][1]
                for flow in flows:
                    if flow["physical_event_id"] == physical:
                        flow["observation_event_ids"].append(event_key)
                event_views.append({"event_id": event_key, "physical_event_id": physical, "duplicate_of": original_id,
                    "kind": project["kind"], "non_additive_view": True})
                continue
            physical_events[physical] = (signature, event_key)
        event_missing[event_key] = missing
        scaffold = project.get("scaffolding")
        if (scaffold and scaffold.get("access_required") and scaffold.get("setup_token") is not None
                and event_key not in shared_scope_events):
            setup = scaffold["setup_token"]
            need(setup not in setups or setups[setup] == physical, "LCC_SETUP_TOKEN_REUSED_FOR_DISTINCT_ACTUAL_EVENT")
            setups[setup] = physical
        ids = set()
        for line in project["services"]:
            need(line["line_id"] not in ids, "LCC_IMMUTABLE_EVENT_SERVICE_LINE_ID_CONFLICT")
            ids.add(line["line_id"])
            try:
                need(not missing, missing[0] if missing else "LCC_EVENT_BINDING_REQUIRED")
                flow = _flow(owner_context, economic_profile, profile_problem, event, binding, line, resolved_services.get(line["service_token"]),
                    time_resolver=time_resolver, source_price_reporting=source_price_reporting)
                # Main LCC and sensitivity are separate projections. Each still
                # deduplicates its identical physical charge exactly once.
                charge_key = (physical, flow["purpose"], flow.get("access_package_id"), flow.get("service_id"), flow.get("service_version"),
                              tuple(sorted(flow["operations"])), digest(flow["coverage"]))
                economic_signature = digest({key: flow.get(key) for key in ("quantity", "billed_native_quantity", "original_unit_net_price", "timing", "base_amount", "nominal_amount", "present_value", "billing")})
                if charge_key in charges:
                    old_signature, previous = charges[charge_key]
                    need(old_signature == economic_signature, "LCC_CONFLICTING_DUPLICATE_PHYSICAL_SERVICE_CHARGE")
                    previous["line_ids"].append(line["line_id"])
                    continue
                charges[charge_key] = (economic_signature, flow)
                for item in flow["coverage"]:
                    for operation in item["operations"]:
                        key = physical, item["object_token"], item["scope_id"], operation, line["purpose"]
                        coverage_cells.setdefault(key, []).append((decimal(item["fraction"]), flow))
            except (CostInputError, LccContractError, KeyError, TypeError) as error:
                flow = _unavailable_flow(owner_context, event, line, str(error))
            if component_own_scope:
                flow['attribution_level'] = 'component'
                flow['covered_slots'] = deepcopy(line['object_tokens'])
            flows.append(flow)
        event_views.append({"event_id": event_key, "physical_event_id": physical, "kind": project["kind"], "non_additive_view": True})
    for key, claims in coverage_cells.items():
        if sum((amount for amount, _ in claims), Fraction(0)) > 1:
            for _, flow in claims:
                flow.update(status="unavailable", base_amount=None, nominal_amount=None, present_value=None)
                flow["missing_inputs"].append("LCC_OVERLAPPING_INCLUDED_WORK_SCOPE:" + key[3] + ":" + key[2])
    main = [flow for flow in flows if flow["purpose"] == "main_lcc"]
    sensitivity = [flow for flow in flows if flow["purpose"] == "maintenance_sensitivity"]
    main_missing = []
    category_coverage_missing = {name: [] for name in CATEGORIES}
    for event in event_set["events"]:
        kind, physical = event["project_fields"]["kind"], event.get("owner_binding", {}).get("physical_event_id")
        if event["event_id"] not in event_missing:
            continue
        if not component_own_scope and not work_package_only and not any(line["purpose"] == "main_lcc" for line in event["project_fields"]["services"]):
            continue
        missing = event_missing[event["event_id"]]
        expected = {"installation"} if kind in ("initial_installation", "replacement") and not work_package_only else set()
        if kind in ("replacement", "terminal"):
            expected |= {operation for operation in ("demolition", "disposal")
                         if owner_context["required_categories"].get(operation, {}).get("state") == "required"}
        scaffold = event["project_fields"].get("scaffolding")
        if not component_own_scope and scaffold is None and kind in ("initial_installation", "replacement"):
            missing.append("LCC_EVENT_ACCESS_REQUIRED_DECISION_MISSING")
        if component_own_scope:
            pass  # Access belongs to the separately bound project work package.
        elif event['event_id'] in shared_scope_events:
            missing.append('SHARED_BUILDING_SCAFFOLD_COST_NOT_ALLOCATED_TO_COMPONENT')
        elif scaffold and scaffold.get("access_required"):
            expected |= SCAFFOLD_REQUIRED
        elif scaffold and not scaffold["access_required"]:
            evidence = event.get("owner_binding", {}).get("scaffold_evidence", {})
            try:
                _refs(evidence.get("access_not_required_refs"))
            except CostInputError as error:
                missing.append(str(error))
        for operation in expected:
            for token in event["project_fields"]["object_tokens"]:
                claims = [(key, rows) for key, rows in coverage_cells.items()
                          if key[0] == physical and key[1] == token and key[3:] == (operation, "main_lcc")]
                if not claims or any(sum((fraction for fraction, _ in rows), Fraction(0)) != 1 for _, rows in claims):
                    gap = "LCC_INCOMPLETE_EVENT_OPERATION_COVERAGE:" + operation + ":" + token
                    missing.append(gap)
                    category = ("initial_installation" if kind == "initial_installation" else "replacement_installation") if operation == "installation" else operation
                    if category in category_coverage_missing:
                        category_coverage_missing[category].append(gap)
        if component_own_scope:
            applicable = ({"initial_installation"} if kind == "initial_installation" else
                {"replacement_installation", "demolition", "disposal"} if kind == "replacement" else
                {"demolition", "disposal"} if kind == "terminal" else {"maintenance"})
            binding_gaps = [reason for reason in missing if not reason.startswith("LCC_INCOMPLETE_EVENT_OPERATION_COVERAGE:")]
            for category in applicable:
                category_coverage_missing[category].extend(binding_gaps)
        main_missing.extend(missing)
    categories, requirements = [], owner_context["required_categories"]
    joint = [flow for flow in main if flow["category"] == JOINT]
    for category in CATEGORIES:
        selected = [flow for flow in main if flow["category"] == category]
        requirement = requirements.get(category)
        missing = list(dict.fromkeys(category_coverage_missing[category])) if component_own_scope else []
        if component_own_scope and category == "scaffolding":
            need(not selected, "PROJECT_SHARED_SCAFFOLD_CANNOT_ENTER_COMPONENT_LEDGER")
            categories.append({"category": category, "status": "project_shared_separately", "base_amount": None,
                "nominal_amount": None, "present_value": None, "known_present_value_subtotal": None,
                "missing_inputs": [], "requirement_source_refs": deepcopy(requirement["source_refs"]) if requirement else [],
                "attribution_level": "project", "included_in_component_total": False})
            continue
        if requirement is None:
            missing.append("LCC_CATEGORY_REQUIREMENT_NOT_BOUND:" + category)
        elif requirement["state"] == "required" and not selected and not (joint and category in ("demolition", "disposal")):
            missing.append('SHARED_BUILDING_SCAFFOLD_COST_NOT_ALLOCATED_TO_COMPONENT' if
                category == 'scaffolding' and shared_scope_events else "LCC_REQUIRED_COST_INPUT_MISSING:" + category)
        elif requirement["state"] == "not_required" and (selected or joint and category in ("demolition", "disposal")):
            missing.append("LCC_NOT_REQUIRED_SCOPE_HAS_A_CHARGE:" + category)
        main_missing.extend(missing)
        zero = requirement is not None and requirement["state"] == "not_required" and not selected and not (joint and category in ("demolition", "disposal"))
        row = _amounts(selected, missing=missing, status="not_required" if zero else None, explicit_zero=zero)
        row["category"] = category
        row["requirement_source_refs"] = deepcopy(requirement["source_refs"]) if requirement else []
        if joint and category in ("demolition", "disposal") and not row["missing_inputs"]:
            row.update(status="inseparable_joint_charge", base_amount=None, nominal_amount=None, present_value=None,
                       joint_cashflow_ids=sorted(flow["cashflow_id"] for flow in joint))
        categories.append(row)
    for view in event_views:
        selected = [flow for flow in main if view["event_id"] in flow["observation_event_ids"]]
        view["cost"] = _amounts(selected, missing=event_missing.get(view["event_id"], []) if selected or component_own_scope else [],
                                status="not_applicable" if not selected else None)
        if installation_access_overlaps(selected):view["cost"]=_nonadditive_amounts(view["cost"])
        original = next(event for event in event_set["events"] if event["event_id"] == view.get("duplicate_of", view["event_id"]))
        view["scaffold_allocation"] = _allocation([flow for flow in selected if flow["category"] == "scaffolding"], original)
    joint_view = _amounts(joint, status="not_applicable" if not joint else None)
    joint_view.update(projection_role="exclusive_indivisible_joint_charge_bucket", independently_separable=False,
                      amounts_enter_unique_total_once=True)
    total = _amounts(main, missing=main_missing, explicit_zero=work_package_only and not main_missing and
        all(row["state"] == "not_required" for row in requirements.values()))
    overlaps=installation_access_overlaps(main)
    if overlaps:total=_nonadditive_amounts(total)
    total.update(projection_role="unique_main_cashflows_only", event_totals_added=False, sensitivity_added=False)
    summary = {"status": total["status"], "currency": "EUR", "categories": categories,
        "combined_demolition_disposal": joint_view, "total": total, "events": event_views}
    if overlaps:
        summary["installation_and_access"]={"status":"unavailable_overlap_unknown","combined_amount":None,
            "installation":_amounts([row for row in main if row["category"] in ("initial_installation","replacement_installation")]),
            "standalone_access":_amounts([row for row in main if row["category"]=="scaffolding"]),"overlap_bindings":overlaps}
    elif any(row.get("project_accounting") for row in main):
        installation=[row for row in main if row["category"] in ("initial_installation","replacement_installation")]
        access=[row for row in main if row["category"]=="scaffolding"]
        summary["installation_and_access"]={"status":"additive_under_explicit_human_demo_policy",
            "accounting_assumption":"excluded_by_explicit_human_demo_policy",
            "policy_refs":list({digest(row["project_accounting"]["policy_ref"]):row["project_accounting"]["policy_ref"]
                for row in installation if row.get("project_accounting")}.values()),
            "installation":_amounts(installation),"standalone_access":_amounts(access),
            "combined":_amounts(installation+access,missing=[reason for row in categories
                if row["category"] in ("initial_installation","replacement_installation","scaffolding")
                for reason in row["missing_inputs"]]),"source_inclusion_facts_changed":False,
            "maintenance_basis_expanded":False}
    result = {"schema_version": RESULT, "method_id": METHOD,
        "assessment_id": owner_context["assessment_id"], "frozen_input_ref": deepcopy(owner_context["frozen_input_ref"]),
        "economic_profile": deepcopy(economic_profile), "cashflows": flows, "cost_summary": summary,
        "sensitivity_summary": _amounts(sensitivity, status="not_supplied" if not sensitivity else None),
        "decimal_precision": PRECISION, "rounding": "ROUND_HALF_EVEN_no_currency_rounding_in_inputs",
        "qualification_created": False, "scientific_admission_created": False, "shared_schedule_changed": False,
        "formal_search_runtime_enabled": False, "LLM_execution_enabled": False, "fixture_only": owner_context["fixture_only"]}
    evidence={digest(row):row for flow in flows for row in flow.get('source_evidence',[])}
    if evidence:
        result.update(source_evidence=list(evidence.values()),calculation_scope='provisional_early_screening',formal_admission_allowed=False)
        summary['source_evidence']=deepcopy(result['source_evidence'])
        for row in categories:
            selected=[flow for flow in flows if flow['category']==row['category']]
            members={digest(item):item for flow in selected for item in flow.get('source_evidence',[])}
            if members:row['source_evidence']=deepcopy(list(members.values()))
    result["input_sha256"] = digest({"owner_context": owner_context, "economic_profile": economic_profile,
        "event_set": event_set, "resolved_services": resolved_services, "shared_schedule": shared_schedule})
    result["result_digest_scope"] = "canonical_result_before_result_id_and_result_sha256"
    result["result_sha256"] = digest(result)
    result["result_id"] = "mas-lcc-service-cashflow:sha256:" + result["result_sha256"]
    return result


def evaluate_lcc(*, owner_context, economic_profile, event_set, resolved_services, shared_schedule, time_resolver=None, record_validator=None, source_price_reporting=False, component_own_scope=False):
    """Calculate only supplied, Owner-qualified facts and actual frozen events.

    Structural/identity conflicts raise CostInputError/LccContractError before
    persistence. Missing service, use, quantity, time or scope is typed locally;
    independent valid flows remain visible and no missing amount becomes zero.
    """
    with localcontext() as context:
        context.prec = PRECISION
        context.rounding = ROUND_HALF_EVEN
        return _compute(owner_context, economic_profile, event_set, resolved_services, shared_schedule,
            time_resolver=time_resolver, record_validator=record_validator, source_price_reporting=source_price_reporting,
            component_own_scope=component_own_scope)
