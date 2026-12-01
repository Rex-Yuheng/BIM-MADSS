"""51 explicit formula dispositions and one mechanism-only call boundary."""
from __future__ import annotations

import copy
from dataclasses import dataclass

from .contracts import InputUnavailable, VERSION, digest, fact, need, references, result_number, sha, text, trace, unavailable
from .costs import limited_service_amount, main_cost_total, replacement_expenditure, unique_physical_services
from .environment import coupled_delta, normalize_explicit_denominator
from .events import affected_quantity, build_shared_event_plan
from .nominal import equivalent_real_rate, paired_nominal_cashflow

SPEC_PIN = {"relative_path": "APPROVED_ENV_ECO_RULES_IMPLEMENTATION_SPEC_20261015_R1.json",
            "bytes": 96444, "sha256": "183adc8b0f31cbc41f44bdde6ae6999d3bc0c145ed0b96194eb3d348c2528c3d"}
FORMULA_IDS = tuple(["Q%02d" % i for i in range(1, 14)] + ["T%02d" % i for i in range(1, 5)]
    + ["E%02d" % i for i in range(1, 13)] + ["C%02d" % i for i in range(1, 18)]
    + ["D%02d" % i for i in range(1, 6)])
EXTENSIONS = {"Q13", "T03", "T04", "E11", "C03", "C04", "C06", "C11", "C12", "C13", "C14"}
EXACT_USES = {"Q11", "Q12", "E12", "C07", "C08", "C09", "C10", "C17"}

_LOCAL = {"Q13": affected_quantity, "T03": build_shared_event_plan, "T04": unique_physical_services,
    "E11": coupled_delta, "E12": normalize_explicit_denominator,
    "C03": paired_nominal_cashflow, "C04": paired_nominal_cashflow,
    "C06": equivalent_real_rate, "C11": replacement_expenditure, "C12": limited_service_amount,
    "C13": main_cost_total, "C14": main_cost_total}

# Only pure functions can be supplied under these keys. The family/symbol and
# native code origin are verified by the accepted original loader in parent
# glue. This leaf has no Python/import/file resolver for these selections.
PURE_REUSE_PORTS = {**{key: "env.reconcile_quantity" for key in FORMULA_IDS if key.startswith("Q") and key not in {"Q01", "Q11", "Q12", "Q13"}},
    "Q11": "eco.scaffold_dimensions", "Q12": "eco.scaffold_dimensions",
    "T01": "schedule.derive", "T02": "schedule.derive", "E01": "env.indicator_impact",
    "E02": "env.native_volume_impact", "C01": "eco.line", "C05": "eco.pv",
    "C07": "eco.scaffolding", "C08": "eco.period_multiplier", "C09": "eco.period_multiplier",
    "C10": "eco.period_multiplier", "C17": "maintenance.present_value_series",
    "D01": "env.indicator_impact", "D02": "display.two_decimals", "D04": "display.colour", "D05": "display.aggregate"}
RETAINED_RESULT_FORMULAS = {"Q01", "E03", "E04", "E05", "E06", "E07", "E08", "E09", "E10", "C02", "C15", "C16", "D03"}


@dataclass(frozen=True)
class FormulaRequest:
    formula_id: str
    arguments: dict
    parameter_refs: tuple[dict, ...]
    use_refs: tuple[dict, ...]
    unit: str
    applicability: dict
    method_id: str | None
    event_set_sha256: str | None


def formula_dispositions():
    rows = []
    for key in FORMULA_IDS:
        disposition = "implement_conditional_versioned_extension" if key in EXTENSIONS else (
            "retain_or_implement_only_exact_qualified_use" if key in EXACT_USES else "reuse_existing_owner_core_and_verify_actual_gap")
        kind = ("new_pure_extension" if key in EXTENSIONS else "explicit_qualified_pure_projection") if key in _LOCAL else (
            "explicit_accepted_owner_result_replay" if key in RETAINED_RESULT_FORMULAS else "borrowed_original_pure_function")
        rows.append({"formula_id": key, "formula_version": VERSION, "implementation_disposition": disposition,
            "execution_kind": kind, "callable": _LOCAL[key].__name__ if key in _LOCAL else (
                "replay_native_quantity_conversion" if key == "Q01" else
                "replay_retained_result" if key in RETAINED_RESULT_FORMULAS else PURE_REUSE_PORTS.get(key)),
            "input_status": "requires_exact_explicit_inputs", "scientific_parameter_defaults_allowed": False,
            "current_runtime_admission_inferred": False})
    return tuple(rows)


def replay_retained_result(*, formula_id, original, expected_input_sha256, expected_event_sha256):
    """Reuse source/result bytes; never reissue an acceptance or perform reads."""
    record = fact(original)
    need(record.get("formula_id") == formula_id, "ORIGINAL_FORMULA_RESULT_IDENTITY_MISMATCH")
    need(record.get("input_sha256") == expected_input_sha256
         and record.get("event_set_sha256") == expected_event_sha256, "ORIGINAL_RESULT_INPUT_OR_EVENT_HASH_MISMATCH")
    references(record.get("original_result_refs"))
    references(record.get("original_owner_acceptance_refs"))
    result_number(record.get("value_lexeme"))
    return {"status": "retained_original_result", "original": copy.deepcopy(original),
            "original_result_record_sha256": digest(original), "original_bytes_rewritten": False,
            "new_acceptance_issued": False, "scientific_ready": False}


def replay_native_quantity_conversion(*, observed, expected_capture_sha256):
    """Q01 retains the original Host API conversion; it does not convert again."""
    quantity = fact(observed)
    sha(expected_capture_sha256)
    need(quantity.get("capture_sha256") == expected_capture_sha256
         and quantity.get("conversion_state") == "original_Host_API_converted_once",
         "EXACT_ORIGINAL_CAPTURE_CONVERSION_RECEIPT_REQUIRED")
    references(quantity.get("original_conversion_refs"))
    result_number(quantity.get("value_lexeme"))
    return {"status": "retained_original_quantity_conversion", "original": copy.deepcopy(observed),
        "original_quantity_record_sha256": digest(observed), "conversion_performed": False,
        "Host_called": False, "new_acceptance_issued": False, "scientific_ready": False}


def execute_formula(request, *, core=None):
    """Never returns a qualified scientific result merely because math worked.

    Typed absence affects this formula only. Original Owner ports require an
    exact source selection; callbacks and fixture results cannot self-admit.
    """
    need(isinstance(request, FormulaRequest) and request.formula_id in FORMULA_IDS,
         "VERSIONED_EXACT_FORMULA_REQUEST_REQUIRED")
    key = request.formula_id
    try:
        references(request.parameter_refs)
        references(request.use_refs)
        text(request.unit, "EXPLICIT_RESULT_UNIT_REQUIRED")
        need(type(request.arguments) is dict and type(request.applicability) is dict, "EXPLICIT_ARGUMENTS_AND_APPLICABILITY_REQUIRED")
        state = request.applicability.get("state")
        if state == "not_applicable":
            references(request.applicability.get("source_refs"))
            return {"formula_id": key, "formula_version": VERSION, "status": "not_applicable",
                "reason": text(request.applicability.get("reason")), "value": None, "unit": request.unit,
                "applicability_sha256": digest(request.applicability), "scientific_ready": False}
        need(state == "applicable", "FORMULA_APPLICABILITY_NOT_RESOLVED")
        references(request.applicability.get("source_refs"))
        args = dict(request.arguments)
        if key in _LOCAL:
            if key == "C14":
                need(args.get("present_value") is True, "C14_REQUIRES_PRESENT_VALUE_TOTAL")
            elif key == "C13":
                need(args.get("present_value") is False, "C13_REQUIRES_UNDISCOUNTED_TOTAL")
            if key == "C12":
                need(core is not None, "ORIGINAL_ECO_PURE_CORE_REQUIRED")
                args["core"] = core
            result = _LOCAL[key](**args)
            dependency = {"module": _LOCAL[key].__module__, "symbol": _LOCAL[key].__name__, "new_versioned_extension": True}
        elif key == "Q01":
            result = replay_native_quantity_conversion(**args)
            dependency = {"kind": "original_Host_API_conversion_receipt_replay", "Host_called": False}
        elif key in RETAINED_RESULT_FORMULAS:
            result = replay_retained_result(formula_id=key, **args)
            dependency = {"kind": "exact_original_owner_read_result_input", "new_Owner_read_performed": False}
        else:
            need(key in PURE_REUSE_PORTS and core is not None, "CURRENT_BOUND_ORIGINAL_PURE_FUNCTION_NOT_AVAILABLE")
            port_key = PURE_REUSE_PORTS[key]
            result = core.invoke(port_key, *args.pop("positional", ()), **args)
            dependency = core.provenance(port_key)
        safe_result = {"mechanism_result": result, "scientific_ready": False, "owning_acceptance_created": False}
        return {"formula_id": key, "formula_version": VERSION, "status": "mechanism_returned",
            **safe_result, "code_dependency": dependency,
            "trace": trace(key, {"arguments": request.arguments, "applicability": request.applicability}, result,
                source_refs=[SPEC_PIN], parameter_refs=request.parameter_refs, use_refs=request.use_refs,
                unit=request.unit, event_hash=request.event_set_sha256, method_id=request.method_id),
            "formal_search_runtime_enabled": False, "Store_written": False}
    except (InputUnavailable, ValueError, KeyError, TypeError) as error:
        return unavailable(key, getattr(error, "code", str(error)), unit=request.unit, event_hash=request.event_set_sha256)


def evaluate_domain_scopes(*, env_call, eco_call):
    """Prepare independent scope outcomes on the caller's one quota/Owner lane."""
    results = {}
    for domain, call in (("ENV", env_call), ("ECO", eco_call)):
        need(call is None or callable(call), "EXPLICIT_DOMAIN_MECHANISM_CALL_REQUIRED")
        if call is None:
            results[domain] = {"status": "unavailable", "value": None, "reason": "EXACT_DOMAIN_INPUTS_NOT_BOUND"}
            continue
        try:
            results[domain] = call()
        except (InputUnavailable, ValueError, KeyError) as error:
            results[domain] = {"status": "unavailable", "value": None, "reason": getattr(error, "code", str(error))}
    return {"domains": results, "one_shared_event_calendar_required": True,
        "scientific_ready": False, "new_Owner_created": False, "Store_written": False,
        "formal_search_runtime_enabled": False}
