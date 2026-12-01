"""Current-native owning seam over unchanged maintenance parameter/method code.

The legacy public R2 entry has a fixed old-freeze owner resolver. This narrow
successor replaces that qualification step only: the original R2 Source custody
and exact parameter replay, original R1 preparation and discount helpers, annual
rounding, 1..50 ledger and sensitivity result rounding are reused unchanged.
It is not a new maintenance package, formula, rate decision or core objective.
"""
import copy
import math

from eco_maintenance_consumer_r2 import adapter as original
from eco_service_owner_r7.authority import WORKSPACE
from .inputs import need


def unavailable(reason):
    return {"status": "unavailable", "reason": reason, "formula_evaluated": False,
        "maintenance_NPV_EUR": None, "annual_amount_real_eur": None, "cash_flow_ledger": None,
        "fixture_only": False, "actual_ECO_called": False, "consumer_binding": {},
        "C0": {"reason": reason}, "discount_context": {"reason": None}, "source_refs": []}


def _prepare_current_parameters(context, basis, rate):
    # R1's public metadata wrapper also reads old fixed-wall scaffold geometry.
    # Its original parameter validator is reusable independently; no old-wall
    # observation is relevant to this current-native maintenance calculation.
    inherited = original.r1.preparation.prepare_eco_maintenance(context=context,
        installed_cost_basis=copy.deepcopy(basis), discount_context=copy.deepcopy(rate))
    return {"status": "prepared_declared_C0_and_r_needs_exact_evidence_binding" if inherited["ready_for_owner_resolution"] else inherited["status"],
        "project_context": copy.deepcopy(context), "project_context_pin": None,
        "existing_formula": copy.deepcopy(inherited["formula"]), "C0": copy.deepcopy(inherited["C0"]),
        "discount_context": copy.deepcopy(inherited["discount_context"]), "invalid": copy.deepcopy(inherited["invalid"]),
        "missing": copy.deepcopy(inherited["missing"]), "consumer_binding": {"parameter_binding_status": "not_bound"},
        "project_rate_default_used": False, "formula_evaluated": False, "maintenance_NPV_EUR": None,
        "scientific_ready": False, "runtime_consumable": False, "actual_ECO_called": False,
        "Store_opened": False, "Host_called": False, "fixture_only": False,
        "source_pins": [copy.deepcopy(original.r1._PREPARATION), copy.deepcopy(original.r1._IMPLEMENTATION)]}


def _consume_on_owned_context(*, admission, context, basis, rate, trace):
    from .admission import CurrentDesignECOAdmission
    need(type(admission) is CurrentDesignECOAdmission, "CURRENT_DESIGN_ECO_EXACT_OWNING_ADMISSION_REQUIRED")
    admission.replay()
    if basis is None or rate is None:
        return unavailable("CURRENT_DESIGN_ELIGIBLE_C0_AND_SIGNED_MAINTENANCE_RATE_REQUIRED")
    result = _prepare_current_parameters(context, basis, rate)
    result.update(schema_version=original.CONTRACT,
        engine="new_model_eco_execution_r1.maintenance::_consume_on_owned_context",
        reused_parameter_engine="eco_maintenance_consumer_r2.adapter::_parameter_evidence",
        reused_discount_engine="eco_maintenance_consumer_r1.adapter::_pure_discount_helpers",
        current_owner_binding_verified=False, exact_original_parameter_evidence_verified=False,
        current_consumer_activated=False, qualification_ref=None, release_admission_ref=None, execution_authorization_ref=None,
        actual_ECO_called=False)
    result["consumer_binding"].update(owner_resolver_anchor="new_model_eco_execution_r1.owner::_bind_on_original_owner",
        normal_candidate_consumer_available=True, qualification_source="genuine_owners_and_exact_new_Root_ECO_use_only",
        real_discount_rate_lexeme=rate["real_discount_rate_lexeme"], status="unbound", reason=None)
    try:
        need(not result["invalid"] and result["status"] == "prepared_declared_C0_and_r_needs_exact_evidence_binding",
             "EXACT_CURRENT_DESIGN_C0_AND_RATE_PARAMETER_DECLARATIONS_REQUIRED")
        with original._source_custody() as source_refs:
            admission.current.authority.assert_source_refs(source_refs)
            admission.replay()
            with original._parameter_evidence(WORKSPACE, basis, rate, context,
                    fixture=False, fixture_owner=None) as (_, observations):
                c0, discount = float(basis["amount_lexeme"]), float(rate["real_discount_rate_lexeme"])
                need(math.isfinite(c0) and math.isfinite(discount) and discount > -1, "PARAMETER_BINARY64_RANGE_INVALID")
                result["calculation_attempted"] = True
                trace["ECO_called"] = True
                # Same original float ABI and operation order as R2, including
                # rounding the annual amount before each of the 50 events.
                annual = round(c0 * 0.001, 6)
                helpers = original.r1._pure_discount_helpers()
                ledger = [{"method_profile_id": original.r1._PROFILE, "event_year": year,
                    "amount_real_eur": annual, "real_discount_rate_lexeme": rate["real_discount_rate_lexeme"],
                    "present_value_unrounded_eur": helpers["present_value_once"](annual, year, discount)} for year in range(1, 51)]
                npv = helpers["present_value_series"](annual, 50, discount, escalation_rate=0.0)
                need(math.isfinite(annual) and math.isfinite(npv) and all(math.isfinite(row["present_value_unrounded_eur"]) for row in ledger),
                     "EXISTING_DISCOUNT_HELPER_NONFINITE_REFUSAL")
            admission.replay()
            result.update(status="owner_qualified_maintenance_candidate_evaluated", formula_evaluated=True,
                annual_amount_real_eur=annual, cash_flow_ledger=ledger, maintenance_NPV_EUR=round(npv, 6),
                exact_original_parameter_evidence_verified=True, current_owner_binding_verified=True,
                qualification_ref=admission.policy["policy_id"], release_admission_ref=admission.facts["admission_ref"],
                execution_authorization_ref=copy.deepcopy(admission.delivery["policy_ref"]),
                evidence_custody=observations, source_refs=copy.deepcopy(list(source_refs)),
                parameter_binary64={"C0": c0.hex(), "real_discount_rate": discount.hex()},
                actual_ECO_called=True, private_price_payloads_read=True)
            result["consumer_binding"].update(status="owner_qualified_candidate_consumed", reason=None,
                parameter_binding_status="exact_original_bytes_pointers_context_quantity_coverage_use_verified",
                owning_execution_qualification_created=False)
        return result
    except (ValueError, KeyError, TypeError, OSError, ArithmeticError) as error:
        result = original._unavailable(result, str(error), invalid=True)
        result["actual_ECO_called"] = trace.get("ECO_called") is True
        return result
