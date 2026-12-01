"""Read-only scoped cost execution at the existing original ECO owner seam.

Public production callers supply project declarations only. The fixed owner
resolves and qualifies exact current freeze, event, source, rate and use inputs.
Licensed prices are then obtained through the existing admitted-member resolver.
The Source fixture route cannot emit a project cost or install a production port.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from eco_service_profile import _workspace
from types import MappingProxyType
import copy
import hashlib
import json
import math
from typing import Any, Mapping

from eco_service_intake_candidate import intake
from eco_service_intake_candidate.file_custody import HeldFiles
from eco_maintenance_consumer_r2 import consume_maintenance_consumer, consume_maintenance_consumer_fixture
from eco_maintenance_consumer_r2.adapter import r1 as maintenance_source
from . import calculations as calc
from regional_project_context_r1 import current_scaffold_phase_weeks


SCHEMA_VERSION = "mas-eco-project-cost-execution/0.1-source"
CONTRACT = "mas-eco-project-scoped-cost-consumer/0.1-source-candidate"
NONADDITIVE_BOUNDARY = "mas-installed-access-nonadditive-cost/1.0"
_RUNTIME = Path(__file__).resolve().parents[2]
_CORE_SCOPES = ("initial_installation", "replacement", "scaffolding", "whole_wall_demolition")


@dataclass(frozen=True)
class QualifiedProjectCostInputs:
    """Original-owner output; a caller-created instance is never a public input.

The original owner verifies current/nonrevoked exact Source, same current
freeze/context, original input pins, admitted service members, signed permitted
uses, complete native quantity/coverage, unchanged shared schedule, actual event
bindings and the exact real-rate context before returning this object. It must
retain relevant source custody under its existing owner mechanisms. This DTO
does not create, replace or persist an authority, admission or execution grant.
"""
    request_sha256: str
    source_refs_sha256: str
    inputs_sha256: str
    inputs: Mapping[str, Any]
    qualification_ref: str
    release_admission_ref: str
    execution_authorization_ref: str


def _effects():
    return {"Store_constructor_calls": 0, "Store_called": False, "Store_opened": False,
            "Store_written": False, "ENV_called": False, "Host_called": False,
            "Start_B_started": False, "formal_search_enabled": False, "LLM_called": False,
            "authority_activated": False, "release_admitted": False, "ECO_called": False,
            "original_owner_method_called": False, "current_snapshot_rebinding": False,
            "private_price_payloads_read": False, "model_writes": 0, "new_signature_created": False,
            "ordinary_parameter_file_writes": 0}



def nonadditive_boundary():
    """Independent service observations do not prove an additive cost basis."""
    return {"schema_version": NONADDITIVE_BOUNDARY, "status": "unavailable_overlap_unknown",
            "reason": "INSTALLATION_ACCESS_INCLUSION_NOT_QUALIFIED",
            "combined_amount_lexeme": None, "combined_npv_value_lexeme": None,
            "maintenance_basis_changed": False, "access_added_to_maintenance_basis": False}


def _empty(context):
    phases = {phase: {**calc.scope(reason="SCAFFOLD_ACCESS_EVENT_BINDING_REQUIRED"),
                      "weeks": context.get("scaffold_" + phase + "_weeks")}
              for phase in calc.PHASES}
    return {"schema_version": SCHEMA_VERSION, "status": "unavailable",
            "ECO_calculated": False, "ECO_value": None, "unit": "EUR",
            "ECO_value_basis": "undiscounted_selected_wall_service_cashflows",
            "ECO_NPV_value": None, "ECO_NPV_reason": "EXACT_SCOPED_COST_DISCOUNT_CONTEXT_NOT_BOUND",
            "project_context": copy.deepcopy(context), "blocking_reasons": [],
            "scope_results": {"scaffolding": {**calc.scope(reason="CURRENT_ECO_SERVICE_PROFILE_NOT_BOUND"), "phases": phases},
                "whole_wall_demolition": calc.scope(reason="CURRENT_ECO_SERVICE_PROFILE_NOT_BOUND"),
                "maintenance": {**calc.scope(reason="CURRENT_PROJECT_ELIGIBLE_INSTALLED_C0_AND_REAL_RATE_NOT_BOUND"),
                    "annual_amount_lexeme": None, "cash_flow_ledger": None,
                    "real_discount_rate_lexeme": None, "included_in_core_objective": False},
                "initial_installation": calc.scope(reason="EXACT_ELIGIBLE_INSTALLED_C0_BINDING_REQUIRED"),
                "replacement": calc.scope(reason="EXACT_SHARED_REPLACEMENT_SCHEDULE_BINDING_REQUIRED")},
            "consumer_attempts": {"project_cost_owner": {"resolver_attempted": False,
                "current_owner_binding_verified": False, "qualification_ref": None},
                "maintenance": {"consumer_attempted": False}},
            "source_refs": [], "effects": _effects(), "fixture_only": False,
            "current_project_binding_verified": False, "project_rate_default_used": False,
            "maintenance_in_core_objective": False, "scientific_ready": False,
            "result_sealed": False, "subtotal_scope_names": [],
            "independent_scope_names": list(_CORE_SCOPES), "cost_aggregation": nonadditive_boundary(),
            "claim_ceiling": "scoped_wall_service_cost_plan_not_building_LCC_or_selection"}


def _maintenance_projection(raw):
    fixture = raw.get("fixture_only") is True
    value = raw.get("fixture_maintenance_NPV_EUR") if fixture else raw.get("maintenance_NPV_EUR")
    evaluated = raw.get("formula_evaluated") is True and value is not None
    output = calc.scope("calculated" if evaluated else raw.get("status", "unavailable"), raw.get("reason"))
    if evaluated:
        output.update(calculated=True, value_lexeme=repr(value), npv_value_lexeme=repr(value),
                      annual_amount_lexeme=repr(raw["annual_amount_real_eur"]))
    else:
        output["annual_amount_lexeme"] = None
    output.update(cash_flow_ledger=copy.deepcopy(raw.get("cash_flow_ledger")),
                  real_discount_rate_lexeme=raw.get("consumer_binding", {}).get("real_discount_rate_lexeme"),
                  included_in_core_objective=False, source_refs=copy.deepcopy(raw.get("source_refs", raw.get("source_pins", []))),
                  formula_profile_id="PATH-B-MAINT-DE-BNB-KG300-0P1-50Y/1.0",
                  project_rate_default_used=raw.get("project_rate_default_used", False),
                  fixture_only=fixture, consumer_result=raw)
    output["value_basis"] = "maintenance_sensitivity_NPV_at_its_exact_scoped_real_rate"
    if evaluated:
        output.update(npv_status="calculated", npv_reason=None)
    output["blocking_reasons"] = list(dict.fromkeys([value for value in (
        raw.get("reason"), raw.get("C0", {}).get("reason"), raw.get("discount_context", {}).get("reason")) if value]))
    if not output.get("reason") and not evaluated:
        output["reason"] = raw.get("consumer_binding", {}).get("reason", "EXACT_PROJECT_C0_AND_REAL_RATE_REQUIRED")
    return output


def _context(project_context):
    if project_context is not None:
        calc.need(type(project_context) is dict, "PROJECT_CONTEXT_OBJECT_REQUIRED")
        calc.canonical(project_context)
        return copy.deepcopy(project_context), None
    relative = "business_state_r1/project-context.json"
    with HeldFiles(_RUNTIME, [relative]) as held:
        saved = json.loads(held.raw[relative])
        context = saved["context"]
        calc.need(saved["context_id"] == "project-context-sha256:" + calc.digest(context),
                  "SAVED_PROJECT_CONTEXT_IDENTITY_DRIFT")
        source = {"relative_path": (_RUNTIME / relative).relative_to(_workspace()).as_posix(),
                  "bytes": len(held.raw[relative]), "sha256": hashlib.sha256(held.raw[relative]).hexdigest()}
        return copy.deepcopy(context), source


def _declared_inputs(value):
    if value is None:
        return None
    calc.need(type(value) is dict, "PROJECT_INPUTS_OBJECT_REQUIRED")
    calc.canonical(value)
    forbidden = {"Mittel", "price_lexeme", "profiles", "service_profiles", "owner_adapter",
                 "runtime_authorized", "qualification_override", "profile_raw", "workspace",
                 "owning_cost_execution_effects", "owning_scope_unavailable_reasons"}
    def visit(item):
        if type(item) is dict:
            calc.need(not forbidden.intersection(item), "CALLER_PRICE_ROOT_OR_QUALIFICATION_OVERRIDE_REFUSED")
            calc.need(item.get("fixture_only") is not True, "FIXTURE_INPUT_REFUSED_BY_PRODUCTION")
            for child in item.values():
                visit(child)
        elif type(item) is list:
            for child in item:
                visit(child)
    visit(value)
    return copy.deepcopy(value)


def _owning_execution_effects(result, observed):
    """Record actual effects only at the authenticated fixed-owner call seam."""
    if observed is None:
        return
    calc.need(type(observed) is dict, "OWNER_EXECUTION_EFFECTS_SHAPE_INVALID")
    calc.need(type(observed.get("ECO_called", False)) is bool, "OWNER_EXECUTION_EFFECTS_SHAPE_INVALID")
    if observed.get("ECO_called") is True:
        result["effects"]["ECO_called"] = True
    writes = observed.get("ordinary_parameter_file_writes", 0)
    calc.need(type(writes) is int and writes >= 0, "OWNER_EXECUTION_EFFECTS_SHAPE_INVALID")
    private_read = observed.get("private_price_payloads_read", False)
    calc.need(type(private_read) is bool, "OWNER_EXECUTION_EFFECTS_SHAPE_INVALID")
    result["effects"]["ordinary_parameter_file_writes"] = max(result["effects"]["ordinary_parameter_file_writes"], writes)
    result["effects"]["private_price_payloads_read"] |= private_read
    result["consumer_attempts"]["project_cost_owner"]["execution_effects"] = {
        "ECO_called": observed.get("ECO_called", False),
        "ordinary_parameter_file_writes": writes, "private_price_payloads_read": private_read}


def _owning_scope_reasons(result, inputs):
    """Keep an exact owner missing-input reason local to its affected scope."""
    if inputs.get("fixture_only") is not False:
        return
    reasons = inputs.get("owning_scope_unavailable_reasons", {})
    calc.need(type(reasons) is dict, "OWNER_SCOPE_UNAVAILABLE_REASON_SHAPE_INVALID")
    missing = {"initial_installation": inputs.get("installed_cost_basis") is None,
        "maintenance": inputs.get("installed_cost_basis") is None or inputs.get("discount_context") is None,
        "scaffolding": inputs.get("scaffolding") is None,
        "whole_wall_demolition": inputs.get("whole_wall_demolition") is None,
        "replacement": inputs.get("replacement") is None}
    for name, code in reasons.items():
        calc.need(name in missing and calc.text(code) and len(code) <= 180 and
                  not any(char in code for char in ("/", "\\", "\n")), "OWNER_SCOPE_UNAVAILABLE_REASON_SHAPE_INVALID")
        output = result["scope_results"][name]
        if missing[name] and not output["calculated"]:
            output.update(reason=code, blocking_reasons=[code])


def _source_names():
    paths = [Path(__file__).resolve(), Path(__file__).with_name("calculations.py"), Path(__file__).with_name("__init__.py")]
    return [path.relative_to(_workspace()).as_posix() for path in paths]


def _profile_projection(binding):
    """Resolve the exact local admitted member, then retain its original Mittel."""
    calc.need(type(binding) is dict and type(binding.get("profile_ref")) is dict, "EXACT_FORMAL_SERVICE_MEMBER_REFERENCE_REQUIRED")
    reference = binding["profile_ref"]
    required = {"release_id", "expected_envelope_sha256", "expected_manifest_sha256",
                "member_record_id", "expected_profile_sha256"}
    calc.need(set(reference) == required, "EXACT_FORMAL_SERVICE_MEMBER_REFERENCE_REQUIRED")
    resolved = intake.resolve_service_profile(**reference)
    calc.need(resolved.get("fixture_only") is False and resolved.get("local_release_admitted") is True
              and resolved.get("current_bound") is True, "SERVICE_MEMBER_NOT_CURRENT_AND_LOCALLY_ADMITTED")
    raw = resolved["profile_raw"]
    calc.need(type(raw) is bytes and hashlib.sha256(raw).hexdigest() == reference["expected_profile_sha256"],
              "SERVICE_PROFILE_ORIGINAL_BYTES_HASH_MISMATCH")
    profile = resolved["profile"]
    calc.need(profile.get("fixture_only") is False, "FIXTURE_SERVICE_PROFILE_REFUSED")
    positions = [(index, position) for index, position in enumerate(profile["content"]["positions"])
                 if position["position_id"] == binding.get("position_id")]
    calc.need(len(positions) == 1, "EXACT_SOURCE_POSITION_NOT_IN_ADMITTED_PROFILE")
    position_index, position = positions[0]
    calc.need(position["native_unit"] == binding.get("source_native_unit"), "SOURCE_NATIVE_UNIT_BINDING_MISMATCH")
    billing = binding.get("billing")
    if type(billing) is dict and billing.get("kind") == "additional_periods":
        pointers = binding.get("billing_source_pointers")
        calc.need(type(pointers) is dict and set(pointers) == {"included_weeks_lexeme", "period_weeks_lexeme"},
                  "ORIGINAL_SOURCE_PERIOD_POINTERS_REQUIRED")
        for key, pointer in pointers.items():
            calc.need(maintenance_source._pointer(profile, pointer) == billing.get(key),
                      "ORIGINAL_SOURCE_PERIOD_LEXEME_BINDING_MISMATCH")
        calc.refs(billing.get("source_refs"))
    if (type(billing) is dict and billing.get("kind") == "native_weeks") or (
            position.get("operation_scope") in {"erection", "scaffold_dismantling", "rental"} and
            position["native_unit"] in {"m²", "m²Wo"}):
        pointers = binding.get("billing_source_pointers")
        operations = binding.get("operations")
        fields = {"native_unit": binding.get("source_native_unit"),
            "operation_scope": operations[0] if type(operations) is list and len(operations) == 1 else None,
            "included_scopes": binding.get("source_included_scopes"),
            "price_date_or_year": binding.get("source_price_date_or_year")}
        calc.need(type(pointers) is dict and set(pointers) == set(fields) and
                  type(operations) is list and len(operations) == 1 and
                  type(fields["included_scopes"]) is list and bool(fields["included_scopes"]) and
                  (type(fields["price_date_or_year"]) in (str, int)),
                  "ORIGINAL_NATIVE_SCAFFOLD_POSITION_FIELD_POINTERS_REQUIRED")
        for key, expected in fields.items():
            calc.need(pointers[key] == "/content/positions/" + str(position_index) + "/" + key and
                      maintenance_source._pointer(profile, pointers[key]) == expected,
                      "ORIGINAL_NATIVE_SCAFFOLD_POSITION_FIELD_BINDING_MISMATCH")
        calc.need(type(billing) is dict and set(billing) == {"kind", "source_refs"},
                  "NATIVE_SCAFFOLD_BILLING_CANNOT_DECLARE_FREE_OR_ADDITIONAL_PERIODS")
        calc.refs(billing["source_refs"])
        if fields["operation_scope"] == "rental":
            calc.need(billing["kind"] == "native_weeks" and position["native_unit"] == "m²Wo" and
                      binding.get("quantity_unit") == "m2",
                      "SOURCE_NATIVE_AREA_WEEK_RENTAL_UNIT_AND_OPERATION_REQUIRED")
        else:
            calc.need(fields["operation_scope"] in {"erection", "scaffold_dismantling"} and
                      billing["kind"] == "once" and position["native_unit"] == "m²" and
                      binding.get("quantity_unit") == "m2", "SOURCE_NATIVE_ONCE_SCAFFOLD_OPERATION_AND_UNIT_REQUIRED")
    return {"source_position": position["position_id"], "price_lexeme": position["Mittel"],
            "source_amount_field": "Mittel", "native_unit": position["native_unit"],
            "quantity_unit": binding["quantity_unit"], "net_basis": position["net_basis"],
            "currency": position["currency"], "operations": copy.deepcopy(binding["operations"]),
            "billing": copy.deepcopy(billing),
            "source_refs": copy.deepcopy(position["source_pins"]) + [{**reference,
                "source_position": position["position_id"], "profile_id": profile["profile_id"],
                "version": profile["profile_version"], "admission_ref": resolved["admission_ref"]}]
                + calc.refs(binding.get("source_refs")),
            "included_scopes": copy.deepcopy(position["included_scopes"]),
            "excluded_scopes": copy.deepcopy(position["excluded_scopes"]),
            "unknown_scopes": copy.deepcopy(position["unknown_scopes"]),
            "price_date_or_year": position["price_date_or_year"], "region": position["region"]}


def _initial_installation(inputs):
    context = inputs.get("context", {})
    basis = inputs.get("installed_cost_basis")
    calc.need(type(basis) is dict, "EXACT_ELIGIBLE_INSTALLED_C0_BINDING_REQUIRED")
    calc.need(all(calc.text(context.get(name)) and basis.get(name) == context.get(name) for name in
                  ("project_id", "snapshot_id", "scope_id", "assessment_context_sha256", "price_date_or_year")),
              "EXACT_INSTALLED_C0_CONTEXT_IDENTITY_MISMATCH")
    if inputs.get("fixture_only") is not True:
        evidence = inputs.get("installed_cost_evidence")
        calc.need(type(evidence) is dict and evidence.get("basis_sha256") == calc.digest(basis)
                  and maintenance_source.preparation._pin_valid(evidence.get("original_owner_evidence_ref")),
                  "EXACT_INSTALLED_C0_ORIGINAL_OWNER_EVIDENCE_NOT_VERIFIED")
        problems = (maintenance_source.preparation._basis_problems(basis, context)
                    + maintenance_source.preparation._basis_missing(basis))
        calc.need(not problems, problems[0]["reason"] if problems else "INSTALLED_C0_BINDING_INVALID")
    amount = calc.decimal(basis.get("amount_lexeme"), "EXACT_ELIGIBLE_INSTALLED_C0_AMOUNT_REQUIRED")
    output = calc.scope("calculated")
    output.update(calculated=True, value_lexeme=calc.lexeme(amount), amount_real_lexeme=calc.lexeme(amount),
                  npv_value_lexeme=calc.lexeme(amount), npv_status="calculated", npv_reason=None,
                  value_basis="original_owner_year_zero_installed_C0",
                  source_refs=[copy.deepcopy(basis[key]) for key in ("initial_cost_result_ref", "coverage_receipt_ref", "reviewed_basis_ref") if basis.get(key)],
                  lines=copy.deepcopy(basis.get("cost_lines", [])))
    if inputs.get("installed_cost_evidence"):
        output["source_refs"].append(copy.deepcopy(inputs["installed_cost_evidence"]["original_owner_evidence_ref"]))
    return output


def _cost_rate(inputs, name):
    """A maintenance-only rate never supplies other scopes' present value."""
    rate = inputs.get("cost_discount_context")
    if rate is None:
        return None, "EXACT_SCOPED_COST_DISCOUNT_CONTEXT_NOT_BOUND", []
    calc.need(type(rate) is dict and rate.get("rate_kind") == "real"
              and type(rate.get("study_period_years")) is int and rate["study_period_years"] == 50,
              "EXACT_SCOPED_COST_REAL_50_YEAR_CONTEXT_REQUIRED")
    if name + "_present_value" not in rate.get("permitted_use", []):
        return None, "COST_DISCOUNT_CONTEXT_USE_NOT_PERMITTED_FOR_SCOPE:" + name, []
    context = inputs.get("context", {})
    calc.need(all(calc.text(context.get(key)) and context[key] == rate.get(key) for key in
                  ("project_id", "snapshot_id", "scope_id", "assessment_context_sha256", "price_date_or_year")),
              "EXACT_COST_DISCOUNT_CONTEXT_IDENTITY_MISMATCH")
    if inputs.get("fixture_only") is not True:
        calc.need(maintenance_source.preparation._pin_valid(rate.get("context_pin"))
                  and maintenance_source.preparation._pin_valid(rate.get("review_receipt_ref")),
                  "EXACT_SCOPED_COST_DISCOUNT_CONTEXT_EVIDENCE_REQUIRED")
    value = rate.get("real_discount_rate_lexeme")
    calc._rate(value)
    return value, None, [copy.deepcopy(rate[key]) for key in ("context_pin", "review_receipt_ref") if rate.get(key)]


def _compute(result, inputs, profiles, maintenance_raw):
    """Independent original event costs; optional separately permitted NPV."""
    # Preliminary no-input maintenance observations are superseded only after
    # the fixed owner supplies this exact qualified packet. Final scope gaps
    # are rebuilt below; unavailable source-member resolutions are appended by
    # the normal entry afterwards rather than inherited from the preflight.
    result["blocking_reasons"] = []
    result["scope_results"]["maintenance"] = _maintenance_projection(maintenance_raw)
    try:
        phase_durations = current_scaffold_phase_weeks(result["project_context"])
        phase_reason = None
    except ValueError as error:
        phase_durations, phase_reason = None, str(error)
    def scaffolding(rate):
        calc.need(phase_reason is None, phase_reason)
        return calc.calculate_scaffolding(inputs.get("scaffolding"), profiles, phase_durations, rate, _trace=trace)
    try:
        result["scope_results"]["initial_installation"] = _initial_installation(inputs)
    except (calc.CostInputError, TypeError, KeyError, ArithmeticError) as error:
        result["scope_results"]["initial_installation"]["reason"] = str(error) if isinstance(error, calc.CostInputError) else "INSTALLED_C0_INPUT_SHAPE_INVALID"
    trace = {"arithmetic_ran": False}
    operations = (("scaffolding", scaffolding),
                  ("whole_wall_demolition", lambda rate: calc.calculate_demolition(inputs.get("whole_wall_demolition"), profiles, rate, _trace=trace)),
                  ("replacement", lambda rate: calc.calculate_replacement(inputs.get("replacement"), profiles, rate, _trace=trace)))
    for name, operation in operations:
        try:
            rate, npv_reason, rate_refs = _cost_rate(inputs, name)
        except (ValueError, TypeError, KeyError, ArithmeticError) as error:
            rate, npv_reason, rate_refs = None, str(error) if isinstance(error, calc.CostInputError) else "SCOPED_COST_DISCOUNT_CONTEXT_INVALID", []
        try:
            result["scope_results"][name] = operation(rate)
            result["scope_results"][name]["source_refs"].extend(rate_refs)
            if rate is None:
                result["scope_results"][name]["npv_reason"] = npv_reason
        except (calc.CostInputError, TypeError, KeyError, ArithmeticError) as error:
            code = str(error) if isinstance(error, calc.CostInputError) else "COST_INPUT_SHAPE_OR_NUMERIC_RANGE_INVALID"
            previous = result["scope_results"][name]
            result["scope_results"][name] = {**previous, "reason": code, "blocking_reasons": [code]}
            result["blocking_reasons"].append(code)
    result["effects"]["ECO_called"] = inputs.get("fixture_only") is not True and (
        result["effects"]["ECO_called"] is True or trace["arithmetic_ran"] or maintenance_raw.get("actual_ECO_called") is True)
    _owning_scope_reasons(result, inputs)
    # Complete per-service values still do not establish disjoint installation
    # and access coverage. Keep the original maintenance input unchanged.
    result.update(ECO_calculated=False, ECO_value=None, ECO_NPV_value=None,
                  ECO_NPV_reason="INSTALLATION_ACCESS_INCLUSION_NOT_QUALIFIED",
                  cost_aggregation=nonadditive_boundary())
    result["status"] = "partial" if any(item["calculated"] for item in result["scope_results"].values()) else "unavailable"
    result["blocking_reasons"] = list(dict.fromkeys([item["reason"]
        for item in result["scope_results"].values() if not item["calculated"] and item.get("reason")]
        + [code for item in result["scope_results"].values() for code in item.get("blocking_reasons", [])]))
    return result


def execute_eco_project(*, project_context: dict | None = None, project_inputs: dict | None = None) -> dict[str, Any]:
    """Normal registered entry. Read only; exact owner qualification is required."""
    result = _empty(project_context if type(project_context) is dict else {})
    try:
        context, context_pin = _context(project_context)
        declarations = _declared_inputs(project_inputs)
        result = _empty(context)
        if context_pin:
            result["source_refs"].append(context_pin)
        for phase in calc.PHASES:
            weeks = context.get("scaffold_" + phase + "_weeks")
            calc.need(type(weeks) is int and weeks >= 0, "NONNEGATIVE_INTEGER_PHASE_WEEKS_REQUIRED")
        # Reuse the existing exact-rate normal consumer. Project scenario fields
        # cannot stand in for its exact identity-bearing assessment context.
        result["consumer_attempts"]["maintenance"]["consumer_attempted"] = True
        result["consumer_attempts"]["maintenance"]["attempt_count"] = 1
        raw_maintenance = consume_maintenance_consumer()
        result["scope_results"]["maintenance"] = _maintenance_projection(raw_maintenance)
        result["blocking_reasons"].extend(result["scope_results"]["maintenance"]["blocking_reasons"])
        result["consumer_attempts"]["maintenance"]["reason"] = raw_maintenance.get("reason")
        request = MappingProxyType({"consumer_contract": CONTRACT, "operation": "execute_scoped_wall_cost_plan",
            "project_context_sha256": calc.digest(context), "project_inputs_sha256": calc.digest(declarations)})
        names = _source_names()
        with HeldFiles(_workspace(), names) as held:
            source_refs = [{"path": name, "bytes": len(held.raw[name]), "sha256": hashlib.sha256(held.raw[name]).hexdigest()} for name in names]
            attempt = result["consumer_attempts"]["project_cost_owner"]
            attempt["resolver_attempted"] = True
            result["effects"]["original_owner_method_called"] = True
            owner = intake._resolve_current_owner(request)
            binding = intake._check_binding(owner, request)
            calc.need(binding.fixture_only is False and owner.authenticated_role() == intake.ECO_ROLE,
                      "PRODUCTION_ECO_OWNER_AND_NONFIXTURE_BINDING_REQUIRED")
            qualify = getattr(owner, "qualify_eco_project_inputs", None)
            calc.need(callable(qualify), "CURRENT_ECO_PROJECT_COST_INPUTS_NOT_BOUND")
            try:
                qualified = qualify(binding, request=request, candidate_source_refs=tuple(source_refs),
                                    project_context=context, project_inputs=declarations)
            except (ValueError, TypeError, KeyError, OSError, ArithmeticError) as owner_error:
                _owning_execution_effects(result, getattr(owner_error, "owning_cost_execution_effects", None))
                raise
            calc.need(type(qualified) is QualifiedProjectCostInputs, "ORIGINAL_OWNER_QUALIFIED_COST_INPUTS_REQUIRED")
            _owning_execution_effects(result, qualified.inputs.get("owning_cost_execution_effects"))
            inputs = copy.deepcopy(dict(qualified.inputs))
            calc.need(qualified.request_sha256 == calc.digest(dict(request))
                      and qualified.source_refs_sha256 == calc.digest(source_refs)
                      and qualified.inputs_sha256 == calc.digest(inputs), "QUALIFIED_COST_INPUT_OR_SOURCE_BINDING_MISMATCH")
            calc.need(inputs.get("fixture_only") is False and all(calc.text(getattr(qualified, key)) for key in
                      ("qualification_ref", "release_admission_ref", "execution_authorization_ref")),
                      "EXACT_COST_OWNER_QUALIFICATION_AND_EXECUTION_REFERENCES_REQUIRED")
            attempt.update(current_owner_binding_verified=True, qualification_ref=qualified.qualification_ref,
                           release_admission_ref=qualified.release_admission_ref,
                           execution_authorization_ref=qualified.execution_authorization_ref)
            service_bindings = inputs.get("service_bindings")
            calc.need(type(service_bindings) is dict, "EXACT_SERVICE_BINDINGS_REQUIRED")
            profiles, service_resolution = {}, {}
            for key, value in service_bindings.items():
                try:
                    profiles[key] = _profile_projection(value)
                    service_resolution[key] = {"status": "admitted_original_profile_resolved", "reason": None}
                    result["effects"]["private_price_payloads_read"] = True
                except (ValueError, TypeError, KeyError, OSError, ArithmeticError) as error:
                    code = getattr(error, "reason_code", str(error)) if isinstance(error, ValueError) else "SERVICE_PROFILE_INPUT_UNAVAILABLE"
                    service_resolution[key] = {"status": "unavailable", "reason": code}
            result["service_resolution"] = service_resolution
            raw_maintenance = consume_maintenance_consumer(context=inputs.get("context"),
                installed_cost_basis=inputs.get("installed_cost_basis"), discount_context=inputs.get("discount_context"))
            result["consumer_attempts"]["maintenance"].update(attempt_count=2,
                initial_reason=result["consumer_attempts"]["maintenance"].get("reason"), reason=raw_maintenance.get("reason"))
            result = _compute(result, inputs, profiles, raw_maintenance)
            result["blocking_reasons"].extend(item["reason"] for item in service_resolution.values()
                if item["reason"] and item["reason"] not in result["blocking_reasons"])
            result["source_refs"].extend(source_refs)
            result["effects"]["private_price_payloads_read"] |= bool(profiles)
            result["current_project_binding_verified"] = True
            result["source_custody"] = held.observations()
        # A failed retained Source replay exits via the exception path below and
        # withdraws all amounts. No numeric result survives failed custody.
        return result
    except (ValueError, TypeError, KeyError, OSError, ArithmeticError) as error:
        code = getattr(error, "reason_code", str(error)) if isinstance(error, (calc.CostInputError, ValueError)) else "ECO_COST_EXECUTION_INPUT_UNAVAILABLE"
        if not code or len(code) > 180 or any(char in code for char in ("\\", "/", "\n")):
            code = "ECO_COST_EXECUTION_INPUT_UNAVAILABLE"
        result["status"] = "unavailable" if code in {"CURRENT_ECO_SERVICE_PROFILE_NOT_BOUND", "CURRENT_ECO_PROJECT_COST_INPUTS_NOT_BOUND"} else "invalid"
        previously_qualified = result["consumer_attempts"]["project_cost_owner"].get("current_owner_binding_verified") is True
        result.update(ECO_calculated=False, ECO_value=None, ECO_NPV_value=None,
                      ECO_NPV_reason=code, current_project_binding_verified=False)
        result["blocking_reasons"] = list(dict.fromkeys([code, *result["blocking_reasons"]]))
        result["consumer_attempts"]["project_cost_owner"]["reason"] = code
        for name in _CORE_SCOPES:
            previous = result["scope_results"][name]
            result["scope_results"][name] = {**calc.scope(reason=code),
                **({"phases": {phase: {**calc.scope(reason=code), "weeks": data.get("weeks")}
                    for phase, data in previous["phases"].items()}} if name == "scaffolding" and "phases" in previous else {})}
        if previously_qualified:
            result["scope_results"]["maintenance"] = {**calc.scope(reason=code),
                "annual_amount_lexeme": None, "cash_flow_ledger": None, "real_discount_rate_lexeme": None,
                "included_in_core_objective": False}
        for output in result["scope_results"].values():
            if output.get("reason") and output["reason"] not in result["blocking_reasons"]:
                result["blocking_reasons"].append(output["reason"])
            result["blocking_reasons"].extend(code for code in output.get("blocking_reasons", [])
                if code not in result["blocking_reasons"])
        return result


def execute_eco_project_source_fixture(*, project_context: dict, cost_inputs: dict,
        profiles: dict, maintenance_inputs: dict | None = None) -> dict[str, Any]:
    """Synthetic arithmetic only; no production owner, price file or result.

maintenance_inputs, when present, is passed unchanged to the existing R2 fixture
consumer. Its original external-root, exact-byte and context checks still apply.
All numbers are returned only under fixture_* fields, outside production slots.
"""
    result = _empty(project_context)
    result["fixture_only"] = True
    try:
        calc.need(type(cost_inputs) is dict and cost_inputs.get("fixture_only") is True
                  and type(profiles) is dict and all(type(value) is dict and value.get("fixture_only") is True for value in profiles.values()),
                  "SOURCE_FIXTURE_REQUIRES_SYNTHETIC_INPUTS")
        calc.canonical(cost_inputs)
        calc.canonical(profiles)
        maintenance = (consume_maintenance_consumer_fixture(**maintenance_inputs) if maintenance_inputs is not None else
                       {"fixture_only": True, "status": "unavailable", "reason": "SYNTHETIC_MAINTENANCE_BINDINGS_NOT_SUPPLIED",
                        "formula_evaluated": False})
        result = _compute(result, copy.deepcopy(cost_inputs), copy.deepcopy(profiles), maintenance)
        result["fixture_ECO_value"] = result["ECO_value"]
        result["fixture_ECO_NPV_value"] = result["ECO_NPV_value"]
        result["fixture_scope_results"] = copy.deepcopy(result["scope_results"])
        result["scope_results"] = _empty(project_context)["scope_results"]
        result.update(status="fixture_evaluated_not_a_project_result", ECO_calculated=False, ECO_value=None, ECO_NPV_value=None,
                      fixture_only=True, claim_ceiling="synthetic_math_only_no_project_cost_or_admission")
        return result
    except (ValueError, TypeError, KeyError, OSError, ArithmeticError) as error:
        result.update(status="invalid", ECO_calculated=False, ECO_value=None,
                      blocking_reasons=[str(error) if isinstance(error, calc.CostInputError) else "SOURCE_FIXTURE_INPUT_INVALID"])
        return result
