"""Qualified common monetary factor at the final main-LCC projection only.

Source prices, service PVs and B0 stay unregionalized. No source, Owner, Store
or current authority is opened here. Original Owner custody authenticates refs.
"""
from __future__ import annotations

import copy
import calendar
from datetime import date
from decimal import Decimal, localcontext, ROUND_HALF_EVEN
import re

from .contracts import REGIONAL_METHOD, RELATIVE_METHOD, digest, need, text

STAGE = "main_lcc_total_once"
RESULT_METHOD = "mas-lcc-service-cashflow-regional-primary-maintenance/4.0"
RELATIVE_RESULT_METHOD = "mas-lcc-service-cashflow-regional-relative-primary-maintenance/5.0"


def _period(value):
    """Comparison bounds only; never invent an exact source publication day."""
    need(type(value) is str and re.fullmatch(r"[0-9]{4}(?:-[0-9]{2}(?:-[0-9]{2})?)?", value),
         "LCC_EXACT_SOURCE_YEAR_MONTH_OR_DATE_REQUIRED")
    if len(value) == 4:
        return date(int(value), 1, 1), date(int(value), 12, 31)
    if len(value) == 7:
        year, month = map(int, value.split("-"))
        return date(year, month, 1), date(year, month, calendar.monthrange(year, month)[1])
    parsed = date.fromisoformat(value)
    return parsed, parsed


def qualify_factor(*, data, qualification, data_ref, qualification_ref, freeze_ref, instance_refs,
                   scope_object_tokens, valuation_date=None, study_clock=None):
    from lcc_service_cashflow_r1.contracts import CATEGORIES, KINDS
    from lcc_service_cashflow_r1.arithmetic_from_eco_r7 import decimal
    need(data.get("schema_version") == "mas-common-monetary-regional-factor/1.0" and
         data.get("value_state") == "known" and data.get("unit") == "1",
         "LCC_EXPLICIT_DIMENSIONLESS_KNOWN_REGIONAL_FACTOR_REQUIRED_NO_DEFAULT")
    need(decimal(data.get("value_lexeme")) > 0, "LCC_COMMON_REGIONAL_FACTOR_MUST_BE_POSITIVE")
    for field in ("factor_id", "factor_version", "source_region_id", "target_region_id", "source_version"):
        text(data.get(field), "LCC_EXACT_REGIONAL_FACTOR_SOURCE_VERSION_REGION_REQUIRED")
    _period(data.get("source_date"))
    app = data.get("applicability")
    need(type(app) is dict, "LCC_REGIONAL_FACTOR_EXPLICIT_APPLICABILITY_REQUIRED")
    relative = study_clock is not None
    if relative:
        from .relative import CLOCK, validate_clock
        validate_clock(study_clock)
        need(app.get("study_clock") == CLOCK and app.get("valuation_date") is None and
             app.get("time_basis") == "source_price_period", "LCC_REGIONAL_RELATIVE_CLOCK_OR_SOURCE_PERIOD_BINDING_REQUIRED")
    need(type(app) is dict and app.get("mode_id") == "material_mode" and app.get("workflow_path") == "path_b" and app.get("currency") == "EUR" and
         app.get("tax_basis") == "net" and app.get("study_period_years") == 50 and
         app.get("freeze_ref") == freeze_ref and app.get("instance_refs") == instance_refs and
         app.get("valuation_date") == valuation_date and
         app.get("scope_object_tokens") == sorted(scope_object_tokens) and bool(scope_object_tokens) and
         app.get("input_price_basis") == "original_unadjusted" and app.get("application_stage") == STAGE,
         "LCC_REGIONAL_FACTOR_EXACT_FROZEN_SCOPE_OR_MAIN_SERVICE_APPLICABILITY_REQUIRED")
    for key, allowed in (("categories", [*CATEGORIES, "combined_demolition_disposal"]), ("event_kinds", KINDS)):
        values = app.get(key)
        need(type(values) is list and bool(values) and len(values) == len(set(values)) and set(values) <= set(allowed),
             "LCC_REGIONAL_FACTOR_DECLARED_SERVICE_OR_EVENT_SCOPE_INVALID")
    time_basis = app.get("time_basis")
    need(time_basis in ("source_price_period", "valuation_date"), "LCC_REGIONAL_FACTOR_EXPLICIT_TIME_APPLICABILITY_BASIS_REQUIRED")
    if time_basis == "valuation_date":
        start, end = _period(data.get("valid_from"))[0], _period(data.get("valid_until"))[1]
        need(start <= date.fromisoformat(valuation_date) <= end, "LCC_REGIONAL_FACTOR_NOT_APPLICABLE_AT_VALUATION_DATE")
    else:
        periods = data.get("price_period_scope")
        need(type(periods) is list and bool(periods), "LCC_REGIONAL_FACTOR_EXACT_PRICE_PERIOD_SCOPE_REQUIRED")
        for period in periods:
            _period(period)
        # No null endpoint means infinite validity. This declared use is tied
        # to source price periods instead of a fabricated daily validity span.
        for key in ("valid_from", "valid_until"):
            if data.get(key) is not None:
                _period(data[key])
        need((data.get("valid_from") is None) == (data.get("valid_until") is None),
             "LCC_REGIONAL_FACTOR_PARTIAL_VALIDITY_WINDOW_IS_NOT_OPEN_ENDED_PERMISSION")
        if data.get("valid_from") is not None:
            low, high = _period(data["valid_from"])[0], _period(data["valid_until"])[1]
            need(all(low <= _period(period)[0] <= _period(period)[1] <= high for period in periods),
                 "LCC_REGIONAL_FACTOR_PRICE_PERIOD_AND_VALIDITY_WINDOW_CONFLICT")
    regions = app.get("source_price_regions")
    need(type(regions) is list and bool(regions) and len(set(regions)) == len(regions) and
         all(type(item) is str and bool(item.strip()) for item in regions),
         "LCC_REGIONAL_FACTOR_EXPLICIT_SOURCE_PRICE_REGION_MAPPING_REQUIRED")
    need(type(data.get("source_refs")) is list and bool(data["source_refs"]), "LCC_REGIONAL_FACTOR_EXACT_SOURCE_REFS_REQUIRED")
    need(qualification.get("schema_version") == "mas-monetary-regional-factor-qualification/1.0" and
         qualification.get("decision") == "accepted_exact_common_monetary_regional_factor" and
         qualification.get("method_id") == (RELATIVE_METHOD if relative else REGIONAL_METHOD) and qualification.get("purpose") == "main_lcc" and
         qualification.get("workflow_path") == "path_b" and
         qualification.get("factor_id") == data["factor_id"] and qualification.get("factor_version") == data["factor_version"] and
         qualification.get("data_sha256") == data_ref["sha256"] and
         qualification.get("applicability_sha256") == digest(app) and
         qualification.get("freeze_ref") == freeze_ref and qualification.get("instance_refs") == instance_refs and
         qualification.get("application_stage") == STAGE,
         "LCC_EXACT_OWNED_REGIONAL_FACTOR_USE_QUALIFICATION_REQUIRED")
    return {**copy.deepcopy(data), "data_ref": copy.deepcopy(data_ref), "qualification_ref": copy.deepcopy(qualification_ref)}


def validate_operands(operands, factor):
    from lcc_service_cashflow_r1.kernel import _category
    need(type(factor) is dict, "LCC_QUALIFIED_REGIONAL_FACTOR_BINDING_REQUIRED_NO_DEFAULT")
    app = factor["applicability"]
    expected_freeze = {"record_id": "original-path-b-freeze:" + app["freeze_ref"]["freeze_id"],
        "sha256": app["freeze_ref"]["sha256"]}
    relative = operands["economic_profile"].get("time_basis") == "relative_study_years"
    if relative:
        from .relative import CLOCK, validate_relative_operands
        validate_relative_operands(operands)
        need(app.get("study_clock") == CLOCK, "LCC_REGIONAL_RUNTIME_STUDY_CLOCK_CHANGED")
    need(sorted(operands["owner_context"]["object_bindings"]) == app["scope_object_tokens"] and
         operands["owner_context"]["frozen_input_ref"] == expected_freeze and
         operands["economic_profile"]["valuation_date"] == app["valuation_date"],
         "LCC_REGIONAL_FACTOR_RUNTIME_OBJECT_SCOPE_OR_DATE_CHANGED")
    categories, kinds = {"maintenance"}, {"maintenance"}
    for event in operands["event_set"]["events"]:
        for line in event["project_fields"]["services"]:
            if line["purpose"] != "main_lcc":
                continue
            categories.add(_category(event["project_fields"]["kind"], line["operations"]))
            kinds.add(event["project_fields"]["kind"])
            resolved = operands["resolved_services"].get(line["service_token"])
            need(type(resolved) is dict and type(resolved.get("price_fact")) is dict,
                 "LCC_REGIONAL_MAIN_SERVICE_OR_PRICE_BASIS_UNAVAILABLE")
            fact = resolved["price_fact"]
            need(fact.get("price_basis") == "original_unadjusted", "LCC_REGIONAL_ALREADY_ADJUSTED_OR_UNKNOWN_PRICE_BASIS_REFUSED")
            need(fact.get("currency") == "EUR" and fact.get("net_basis") == "net" and
                 fact.get("price_region") in app["source_price_regions"],
                 "LCC_REGIONAL_SERVICE_PRICE_REGION_CURRENCY_OR_TAX_BASIS_MISMATCH")
            if app["time_basis"] == "source_price_period":
                source_period = fact.get("price_base_date") or fact.get("price_base_period")
                low, high = _period(source_period)
                need(any(_period(period)[0] <= low <= high <= _period(period)[1]
                         for period in factor["price_period_scope"]), "LCC_REGIONAL_FACTOR_SOURCE_PRICE_PERIOD_NOT_COVERED")
            use = resolved.get("service_use", {})
            need(event["project_fields"]["kind"] in use.get("allowed_event_kinds", []) and
                 line["purpose"] in use.get("allowed_purposes", []) and
                 set(line["operations"]) <= set(use.get("operations", [])) <= set(fact.get("included_operations", [])) and
                 not set(line["operations"]) & set(fact.get("excluded_operations", []) + fact.get("unknown_operations", [])),
                 "LCC_REGIONAL_MAIN_SERVICE_EVENT_PURPOSE_OR_INCLUDED_SCOPE_NOT_QUALIFIED")
    need(categories <= set(app["categories"]) and kinds <= set(app["event_kinds"]),
         "LCC_REGIONAL_FACTOR_ACTUAL_MAIN_SERVICE_OR_EVENT_SCOPE_NOT_COVERED")


def _product(value, factor):
    if value is None:
        return None
    with localcontext() as context:
        context.prec = 60
        context.rounding = ROUND_HALF_EVEN
        value = format(Decimal(value) * Decimal(factor), "f")
    return value.rstrip("0").rstrip(".") if "." in value else value


def apply_factor(result, factor):
    need(type(factor) is dict and factor.get("unit") == "1" and
         factor.get("data_ref") and factor.get("qualification_ref"), "LCC_QUALIFIED_REGIONAL_FACTOR_BINDING_REQUIRED_NO_DEFAULT")
    need(not result.get("regionalization") and not result["cost_summary"].get("unregionalized_total"),
         "LCC_REGIONAL_FACTOR_ALREADY_APPLIED_REFUSED")
    output = copy.deepcopy(result)
    raw = copy.deepcopy(result["cost_summary"]["total"])
    complete = raw.get("status") == "calculated" and raw.get("present_value") is not None and not raw.get("missing_inputs")
    final = copy.deepcopy(raw)
    for field in ("base_amount", "nominal_amount", "present_value", "known_base_amount_subtotal",
                  "known_nominal_amount_subtotal", "known_present_value_subtotal"):
        final[field] = _product(raw.get(field), factor["value_lexeme"]) if complete else None
    final.update(projection_role="qualified_regional_unique_main_total", regional_factor_application_count=1 if complete else 0,
        unregionalized_present_value=raw.get("present_value"), price_basis="regionalized_final_total")
    output["cost_summary"].update(total=final, unregionalized_total=raw)
    missing = copy.deepcopy(raw.get("missing_inputs", []))
    if not complete and not missing:
        missing = ["LCC_COMPLETE_UNREGIONALIZED_MAIN_SUBTOTAL_REQUIRED"]
    output["regionalization"] = {"schema_version": "mas-common-monetary-regionalization-result/1.0",
        "status": "applied" if complete else "unavailable", "application_stage": STAGE,
        "application_count": 1 if complete else 0, "factor": copy.deepcopy(factor),
        "unregionalized_present_value": raw.get("present_value"), "regionalized_present_value": final["present_value"],
        "unit": "EUR", "eligible_for_budget_and_objective": complete, "missing_requirements": missing,
        "original_cashflows_unchanged": True, "B0_unregionalized": True}
    output["method_id"] = RELATIVE_RESULT_METHOD if result.get("primary_maintenance", {}).get("method_id") == RELATIVE_METHOD else RESULT_METHOD
    output["input_sha256"] = digest({"unregionalized_input_sha256": result["input_sha256"], "regional_factor_binding": factor})
    output.pop("result_id", None); output.pop("result_sha256", None)
    output["result_sha256"] = digest(output)
    output["result_id"] = "mas-lcc-regional-primary-maintenance:sha256:" + output["result_sha256"]
    return output


def result_qualification(result):
    if result.get("method_id") == SOURCE_PRICE_METHOD:
        scope = result.get("monetary_scope", {})
        need(scope.get("method_id") == SOURCE_PRICE_METHOD and scope.get("data_ref") and scope.get("qualification_ref"),
             "LCC_EXACT_SOURCE_PRICE_REPORTING_SCOPE_REQUIRED")
        total = result["cost_summary"]["total"]
        complete = (total.get("status") == "calculated" and total.get("present_value") is not None
            and not total.get("missing_inputs"))
        return {"status": "source_price_complete" if complete else "source_price_partial",
            "eligible_for_scoped_lcc": complete,
            "eligible_for_budget_and_objective": False,
            "reason": None if complete else "LCC_SOURCE_PRICE_SCOPED_TOTAL_INCOMPLETE",
            "limitations": ["LCC_SOURCE_PRICE_REPORTING_IS_NOT_REGIONALLY_ADJUSTED"],
            "present_value": total.get("present_value") if complete else None, "unit": "EUR",
            "source_price_total": total.get("present_value") if complete else None,
            "known_source_price_subtotal": total.get("known_present_value_subtotal"),
            "reporting_method_id": SOURCE_PRICE_METHOD}
    row = result.get("regionalization", {})
    total = result["cost_summary"]["total"]
    factor = row.get("factor", {})
    eligible = (result.get("method_id") in (RESULT_METHOD, RELATIVE_RESULT_METHOD) and row.get("status") == "applied" and
        row.get("application_stage") == STAGE and type(row.get("application_count")) is int and row["application_count"] == 1 and
        row.get("eligible_for_budget_and_objective") is True and factor.get("unit") == "1" and
        bool(factor.get("data_ref")) and bool(factor.get("qualification_ref")) and
        row.get("original_cashflows_unchanged") is True and row.get("B0_unregionalized") is True and
        total.get("status") == "calculated" and total.get("price_basis") == "regionalized_final_total" and
        total.get("regional_factor_application_count") == 1 and total.get("present_value") is not None and
        total["present_value"] == row.get("regionalized_present_value") and not total.get("missing_inputs"))
    return {"status": "eligible" if eligible else "unavailable", "eligible_for_budget_and_objective": eligible,
        "eligible_for_scoped_lcc": eligible,
        "reason": None if eligible else "LCC_QUALIFIED_ONCE_REGIONAL_MAIN_TOTAL_REQUIRED",
        "present_value": total["present_value"] if eligible else None, "unit": "EUR"}


def result_region_view(result):
    if "regionalization" in result:
        return copy.deepcopy(result["regionalization"])
    return {"schema_version": "mas-common-monetary-regionalization-result/1.0", "status": "legacy_unregionalized",
        "application_stage": STAGE, "application_count": 0, "factor": None,
        "unregionalized_present_value": result["cost_summary"]["total"].get("present_value"),
        "regionalized_present_value": None, "unit": "EUR", "eligible_for_budget_and_objective": False,
        "missing_requirements": ["LCC_LEGACY_SCOPE_HAS_NO_NEW_REGIONAL_METHOD_ACCEPTANCE"],
        "original_cashflows_unchanged": True, "B0_unregionalized": True}


SOURCE_PRICE_METHOD = "mas-lcc-relative-source-price-as-published-reporting/1.0"
SOURCE_PRICE_STATUS = "not_applied_source_geographic_adjustment_unavailable"


def _source_price_method(method):
    return (method.get("schema_version") == "structure-lcc-source-price-reporting-method-qualification/1.0"
        and method.get("method_id") == SOURCE_PRICE_METHOD
        and method.get("decision") == "accepted_static_source_price_reporting_without_additional_regional_adjustment"
        and method.get("treatment") == "source_prices_as_published_no_additional_regional_adjustment"
        and method.get("regionalization") == {"application_count": 0, "factor": None, "factor_ref": None,
            "regionalized_present_value": None, "eligibility_for_regionalized_budget_or_objective": False,
            "spatial_alignment": "unavailable_where_source_price_geographic_base_unknown"})


def qualify_source_price_scope(*, selector, method, data, qualification, command,
                               scope_object_tokens, study_clock, frozen_context, economic_profile, owner_record_ref=None):
    from .relative import CLOCK, validate_clock
    validate_clock(economic_profile)
    need(type(selector) is dict and set(selector) == {"method_id", "method_ref", "data_ref", "qualification_ref"}
         and selector["method_id"] == SOURCE_PRICE_METHOD,
         "LCC_EXPLICIT_SOURCE_PRICE_MONETARY_SCOPE_SELECTOR_REQUIRED")
    need(_source_price_method(method),
         "LCC_EXACT_SOURCE_PRICE_METHOD_QUALIFICATION_REQUIRED")
    fields = {"schema_version", "method_id", "method_ref", "freeze_ref", "instance_refs", "scope_object_tokens",
        "study_clock", "context_freeze_binding", "source_price_refs", "original_price_basis_and_applied_chain",
        "currency_tax_and_relative_time_basis", "regional_adjustment_status"}
    need(type(data) is dict and set(data) == fields
         and data["schema_version"] == "mas-lcc-frozen-source-price-reporting-scope/1.0"
         and data["method_id"] == SOURCE_PRICE_METHOD and data["method_ref"] == selector["method_ref"],
         "LCC_CLOSED_EXACT_FROZEN_SOURCE_PRICE_SCOPE_REQUIRED")
    need(study_clock == CLOCK and data["study_clock"] == CLOCK
         and command.get("mode_id") == "material_mode" and command.get("workflow_path") == "path_b"
         and data["freeze_ref"] == command["freeze_ref"] and data["instance_refs"] == command["instance_refs"]
         and data["scope_object_tokens"] == sorted(scope_object_tokens) and bool(scope_object_tokens),
         "LCC_SOURCE_PRICE_SCOPE_FROZEN_IDENTITY_OR_CLOCK_CHANGED")
    need(type(frozen_context) is dict and frozen_context.get("schema_version") == "mas-project-context-demo-read/2.0"
         and frozen_context.get("original_store_persisted") is True and frozen_context.get("complete") is True,
         "LCC_SOURCE_PRICE_ACCEPTED_FROZEN_CONTEXT_REQUIRED")
    context_scope = {"project_context_id": frozen_context.get("context_id"),
        "freeze_ref": command["freeze_ref"], "instance_refs": command["instance_refs"]}
    need(type(context_scope["project_context_id"]) is str and
         data["context_freeze_binding"] == context_scope,
         "LCC_SOURCE_PRICE_CONTEXT_FREEZE_BINDING_CHANGED")
    money = {"currency": "EUR", "tax_basis": "net", **CLOCK, "rate_basis": "nominal",
        "annual_growth_rate": economic_profile["annual_growth_rate"],
        "annual_discount_rate": economic_profile["annual_discount_rate"], "valuation_date": None}
    need(data["currency_tax_and_relative_time_basis"] == money and
         data["regional_adjustment_status"] == SOURCE_PRICE_STATUS,
         "LCC_SOURCE_PRICE_CURRENCY_TAX_OR_ORIGINAL_TIME_BASIS_CHANGED")
    prices = data["source_price_refs"]
    keys = {"package_id", "package_version", "member_record_id", "member_sha256"}
    need(type(prices) is list and bool(prices) and
         all(type(row) is dict and set(row) == keys and
             all(type(value) is str and bool(value) for value in row.values()) for row in prices)
         and len({digest(row) for row in prices}) == len(prices),
         "LCC_SOURCE_PRICE_EXACT_ORIGINAL_PRICE_RECORDS_REQUIRED")
    bases = data["original_price_basis_and_applied_chain"]
    need(type(bases) is list and len(bases) == len(prices)
         and all(type(row) is dict and set(row) == {"price_ref", "price_basis", "already_applied_chain"}
             and row["price_basis"] in (None, "original_unadjusted", "unknown", "already_adjusted") for row in bases)
         and sorted(digest(row["price_ref"]) for row in bases) == sorted(digest(row) for row in prices),
         "LCC_SOURCE_PRICE_ORIGINAL_BASIS_AND_APPLIED_CHAIN_REQUIRED")
    expected = {key: copy.deepcopy(value) for key, value in data.items() if key != "schema_version"}
    expected.update(schema_version="mas-lcc-frozen-source-price-reporting-qualification/1.0",
        decision="accepted_exact_frozen_source_price_reporting_without_regional_adjustment",
        data_sha256=digest(data) if owner_record_ref is not None else selector["data_ref"]["sha256"])
    need(qualification == expected, "LCC_EXACT_FROZEN_SOURCE_PRICE_SCOPE_QUALIFICATION_REQUIRED")
    result = {**copy.deepcopy(data), "data_ref": copy.deepcopy(selector["data_ref"]),
        "qualification_ref": copy.deepcopy(selector["qualification_ref"])}
    if owner_record_ref is not None:
        result.update(data_sha256=digest(data), qualification_sha256=digest(qualification),
            data_pointer="/input_binding/runtime_inputs/project_join/monetary_scope/data",
            qualification_pointer="/input_binding/runtime_inputs/project_join/monetary_scope/qualification")
    return result


def prepare_owner_source_price_scope(*, selector, method, command, scope_object_tokens,
                                    frozen_context, economic_profile, event_set, resolved_services, service_records):
    """Pure assembly from already authenticated Owner inputs; no record or grant is invented."""
    from .relative import CLOCK, validate_clock
    need(type(selector) is dict and set(selector) == {"method_id", "method_ref"}
         and selector["method_id"] == SOURCE_PRICE_METHOD and _source_price_method(method),
         "LCC_EXACT_SOURCE_PRICE_METHOD_QUALIFICATION_REQUIRED")
    validate_clock(economic_profile)
    need(type(frozen_context) is dict and frozen_context.get("original_store_persisted") is True
         and frozen_context.get("complete") is True and
         frozen_context.get("schema_version") == "mas-project-context-demo-read/2.0",
         "LCC_SOURCE_PRICE_ACCEPTED_FROZEN_CONTEXT_REQUIRED")
    selected = {line["service_token"] for event in event_set["events"]
        for line in event["project_fields"]["services"] if line["purpose"] == "main_lcc"}
    prices = {digest(service_records[token]["price_record"]): service_records[token]["price_record"] for token in selected}
    bases = {}
    for token in selected:
        price = service_records[token]["price_record"]
        value = resolved_services.get(token)
        fact = value["price_fact"] if value is not None else {}
        bases[digest(price)] = {"price_ref": copy.deepcopy(price), "price_basis": fact.get("price_basis"),
            "already_applied_chain": copy.deepcopy(fact.get("already_applied_chain"))}
    data = {"schema_version": "mas-lcc-frozen-source-price-reporting-scope/1.0", "method_id": SOURCE_PRICE_METHOD,
        "method_ref": copy.deepcopy(selector["method_ref"]), "freeze_ref": copy.deepcopy(command["freeze_ref"]),
        "instance_refs": copy.deepcopy(command["instance_refs"]), "scope_object_tokens": sorted(scope_object_tokens),
        "study_clock": copy.deepcopy(CLOCK),
        "context_freeze_binding": {"project_context_id": frozen_context["context_id"],
            "freeze_ref": copy.deepcopy(command["freeze_ref"]), "instance_refs": copy.deepcopy(command["instance_refs"])},
        "source_price_refs": [copy.deepcopy(prices[key]) for key in sorted(prices)],
        "original_price_basis_and_applied_chain": [bases[key] for key in sorted(bases)],
        "currency_tax_and_relative_time_basis": {"currency": "EUR", "tax_basis": "net", **CLOCK, "rate_basis": "nominal",
            "annual_growth_rate": economic_profile["annual_growth_rate"],
            "annual_discount_rate": economic_profile["annual_discount_rate"], "valuation_date": None},
        "regional_adjustment_status": SOURCE_PRICE_STATUS}
    qualification = {key: copy.deepcopy(value) for key, value in data.items() if key != "schema_version"}
    qualification.update(schema_version="mas-lcc-frozen-source-price-reporting-qualification/1.0",
        decision="accepted_exact_frozen_source_price_reporting_without_regional_adjustment", data_sha256=digest(data))
    return {**copy.deepcopy(selector), "data": data, "qualification": qualification}


def qualify_owner_source_price_scope(*, selector, method, runtime, **scope):
    need(type(runtime) is dict and runtime.get("schema_version") == "mas-lcc-original-owner-runtime-inputs/2.0",
         "LCC_SOURCE_PRICE_SAVED_ORIGINAL_OWNER_SCOPE_REQUIRED")
    record = runtime.get("record_ref")
    need(type(record) is dict and set(record) == {"record_id", "sha256"}
         and all(type(record[key]) is str and bool(record[key]) for key in record)
         and len(record["sha256"]) == 64 and all(char in "0123456789abcdef" for char in record["sha256"])
         and type(runtime.get("record_bytes")) is int and runtime["record_bytes"] > 0,
         "LCC_SOURCE_PRICE_ORIGINAL_EVENT_RECORD_REF_REQUIRED")
    need(type(scope.get("frozen_context")) is dict, "LCC_SOURCE_PRICE_ACCEPTED_FROZEN_CONTEXT_REQUIRED")
    joined = runtime.get("project_join")
    need(type(joined) is dict and joined.get("schema_version") == "mas-lcc-owner-project-join/1.0"
         and joined.get("context_freeze_binding") == {
             "project_context_id": scope["frozen_context"].get("context_id"),
             "freeze_ref": scope["command"]["freeze_ref"], "instance_refs": scope["command"]["instance_refs"]},
         "LCC_SOURCE_PRICE_SAVED_PROJECT_JOIN_CHANGED")
    value = joined.get("monetary_scope")
    need(type(value) is dict and set(value) == {"method_id", "method_ref", "data", "qualification"}
         and {key: value[key] for key in ("method_id", "method_ref")} == selector,
         "LCC_SOURCE_PRICE_SAVED_METHOD_SELECTION_CHANGED")
    exact_record = {**record, "bytes": runtime["record_bytes"]}
    chosen = {**selector, "data_ref": exact_record, "qualification_ref": exact_record}
    return qualify_source_price_scope(selector=chosen, method=method, data=value["data"],
        qualification=value["qualification"], owner_record_ref=record, **scope)


def validate_source_price_operands(operands, scope, service_records):
    from lcc_service_cashflow_r1.contracts import CATEGORIES
    from .relative import validate_relative_operands
    validate_relative_operands(operands, allow_unavailable_services=True, source_price_reporting=True)
    context = operands["owner_context"]
    need(set(context["required_categories"]) == set(CATEGORIES)
         and all(row.get("state") == "required" for row in context["required_categories"].values()),
         "LCC_SOURCE_PRICE_CURRENT_SIX_CATEGORY_SCOPE_REQUIRED")
    need(context.get("mode_id") == "material_mode" and context.get("workflow_path") == "path_b"
         and sorted(context["object_bindings"]) == scope["scope_object_tokens"],
         "LCC_SOURCE_PRICE_OPERAND_SCOPE_CHANGED")
    freeze = scope["freeze_ref"]
    need(context["frozen_input_ref"] == {"record_id": "original-path-b-freeze:" + freeze["freeze_id"],
         "sha256": freeze["sha256"]}, "LCC_SOURCE_PRICE_OPERAND_FREEZE_CHANGED")
    selected = {line["service_token"] for event in operands["event_set"]["events"]
        for line in event["project_fields"]["services"] if line["purpose"] == "main_lcc"}
    actual = {digest(service_records[token]["price_record"]): service_records[token]["price_record"] for token in selected}
    need(sorted(actual) == sorted(digest(row) for row in scope["source_price_refs"]),
         "LCC_SOURCE_PRICE_SELECTED_RECORD_SET_CHANGED")
    bases = {digest(row["price_ref"]): row for row in scope["original_price_basis_and_applied_chain"]}
    for token in selected:
        value = operands["resolved_services"].get(token)
        if value is None:
            continue
        fact = value["price_fact"]
        row = bases[digest(service_records[token]["price_record"])]
        need(fact["currency"] == "EUR" and fact["net_basis"] == "net"
             and row["price_basis"] == fact["price_basis"]
             and row["already_applied_chain"] == fact.get("already_applied_chain"),
             "LCC_SOURCE_PRICE_ORIGINAL_FACT_BASIS_OR_CHAIN_CHANGED")


def source_price_report(result, scope, profile, *, maintenance_unavailable=None):
    need(scope.get("method_id") == SOURCE_PRICE_METHOD and scope.get("data_ref") and scope.get("qualification_ref")
         and scope.get("regional_adjustment_status") == SOURCE_PRICE_STATUS
         and "regional_factor" not in scope, "LCC_EXACT_SOURCE_PRICE_REPORTING_SCOPE_REQUIRED")
    output = copy.deepcopy(result)
    recipe = copy.deepcopy(profile)
    if maintenance_unavailable is not None:
        output["primary_maintenance"] = {"status": "unavailable", "reason": maintenance_unavailable,
            "included_in_main_lcc": False, "B0": None, "plan": None}
        total = output["cost_summary"]["total"]
        total["missing_inputs"] = sorted(set([*total["missing_inputs"], maintenance_unavailable]))
        total.update(status="unavailable", base_amount=None, nominal_amount=None, present_value=None)
        output["cost_summary"]["status"] = "unavailable"
    governing = copy.deepcopy(recipe)
    for key in ("regional_factor_rule", "regional_factor_value_source", "regional_factor_scenario_rule"):
        governing.pop(key, None)
    governing.update(method_id=SOURCE_PRICE_METHOD,
        profile_id="mas-source-price-reporting-profile:sha256:" + digest({"method_id": SOURCE_PRICE_METHOD, "recipe": recipe}),
        profile_version="1.0", monetary_treatment="source_prices_as_published_no_additional_regional_adjustment",
        arithmetic_recipe_ref={"record_id": recipe["profile_id"], "record_version": recipe["profile_version"],
            "sha256": digest(recipe)})
    output.update(method_id=SOURCE_PRICE_METHOD, economic_profile=governing,
        arithmetic_recipe=recipe, monetary_scope={key: copy.deepcopy(scope[key]) for key in
            ("method_id", "method_ref", "data_ref", "qualification_ref",
             "source_price_refs", "regional_adjustment_status")})
    output["monetary_scope"]["schema_version"] = "mas-lcc-source-price-reporting-result-scope/1.0"
    for key in ("data_sha256", "qualification_sha256", "data_pointer", "qualification_pointer"):
        if key in scope:
            output["monetary_scope"][key] = copy.deepcopy(scope[key])
    alignment = output.setdefault("method_alignment", {})
    if "main_maintenance_method_id" in alignment:
        alignment["maintenance_arithmetic_recipe_method_id"] = alignment.pop("main_maintenance_method_id")
    alignment.update(reporting_method_id=SOURCE_PRICE_METHOD,
        arithmetic_recipe_profile_ref=copy.deepcopy(governing["arithmetic_recipe_ref"]))
    for key in ("profile_id", "profile_version"):
        alignment.pop(key, None)
    total = output["cost_summary"]["total"]
    total.update(price_basis="source_price_as_published", regional_factor_application_count=0)
    output["regionalization"] = {"schema_version": "mas-common-monetary-regionalization-result/1.0",
        "status": SOURCE_PRICE_STATUS, "application_stage": "source_price_as_published_reporting",
        "application_count": 0, "factor": None, "factor_ref": None,
        "unregionalized_present_value": total.get("present_value"), "regionalized_present_value": None,
        "eligible_for_budget_and_objective": False, "unit": "EUR",
        "missing_requirements": [], "limitations": ["SOURCE_PRICE_GEOGRAPHIC_ADJUSTMENT_UNAVAILABLE"],
        "original_cashflows_unchanged": True, "B0_unregionalized": True}
    for key in ("result_id", "result_sha256"):
        output.pop(key, None)
    output["input_sha256"] = digest({"original_input_sha256": result["input_sha256"], "source_price_scope": scope})
    output["result_sha256"] = digest(output)
    output["result_id"] = "mas-lcc-source-price-as-published:sha256:" + output["result_sha256"]
    return output
