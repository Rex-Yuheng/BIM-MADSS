"""Explicit C0/r maintenance consumer Source; actual use stays preparation only.

Only the named fixture API evaluates numbers. It reuses pinned existing pure
discount helpers and the unchanged annual round(C0 * 0.001, 6), years 1..50.
"""
from __future__ import annotations

import ast
import copy
import hashlib
import json
import math
from pathlib import Path
from eco_service_profile import _workspace
from typing import Any

import eco_maintenance_preparation as preparation


_RUNTIME = Path(__file__).resolve().parents[2]
_IMPLEMENTATION = {"relative_path": "bim_agent_prototype/agents/economic_performance_screening_agent/implementation.py",
    "bytes": 71894, "sha256": "8d2a92b7aaaa58a28814b1c738598c5b1ef675ddcb4b07223cbe833f272a7492"}
_PREPARATION = {"relative_path": ".bounded/mas_product_integrated_closure_r1/product_runtime_r1/mas/eco_maintenance_preparation.py",
    "bytes": 21775, "sha256": "ee61c7959d43797575a998218d6fb4f83ebcd60ce3214157c61cf4420020895d"}
_FUNCTIONAL = {"relative_path": ".bounded/mas_product_integrated_closure_r1/product_runtime_r1/mas/eco_functional_quantities_r6/PREPARED_FUNCTIONAL_ECO_QUANTITIES_R6.json",
    "bytes": 35335, "sha256": "bee51dd35f0ca4b84a32aa2e4f4838efb86a894c6847292321b4d776eeae59b5"}
_PROFILE = "PATH-B-MAINT-DE-BNB-KG300-0P1-50Y/1.0"


def _canonical(value: Any) -> bytes:
    return json.dumps(value, sort_keys=True, ensure_ascii=False, allow_nan=False, separators=(",", ":")).encode("utf-8")


def _pin(raw: bytes, relative_path: str | None = None) -> dict:
    result = {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
    if relative_path is not None:
        result["relative_path"] = relative_path
    return result


def _need(ok: bool, code: str):
    if not ok:
        raise ValueError(code)


def _read(pin: dict) -> bytes:
    raw = (_workspace() / pin["relative_path"]).read_bytes()
    _need(_pin(raw) == {key: pin[key] for key in ("bytes", "sha256")}, "EXACT_MAINTENANCE_SOURCE_PIN_MISMATCH")
    return raw


def _pure_discount_helpers() -> dict:
    """Load only the two existing pure functions, without importing the Agent."""
    source = _read(_IMPLEMENTATION).decode("utf-8")
    parsed = ast.parse(source, filename=_IMPLEMENTATION["relative_path"])
    names = {"present_value_once", "present_value_series"}
    nodes = [node for node in parsed.body if isinstance(node, ast.FunctionDef) and node.name in names]
    _need({node.name for node in nodes} == names, "EXISTING_PURE_DISCOUNT_FUNCTIONS_REQUIRED")
    namespace = {}
    exec(compile(ast.Module(body=nodes, type_ignores=[]), _IMPLEMENTATION["relative_path"], "exec"), namespace)
    return namespace


def _current_metadata() -> tuple[dict, dict, list[dict]]:
    path = _RUNTIME / "business_state_r1/project-context.json"
    raw = path.read_bytes()
    saved = json.loads(raw)
    context = saved["context"]
    expected_id = "project-context-sha256:" + hashlib.sha256(_canonical(context)).hexdigest()
    _need(saved["context_id"] == expected_id, "SAVED_PROJECT_CONTEXT_IDENTITY_DRIFT")
    pin = _pin(raw, path.relative_to(_workspace()).as_posix())
    return copy.deepcopy(context), pin, [{"source_pin": pin, "inspected_pointer": "/context",
        "discount_rate_present": any(key in context for key in ("r", "discount_rate", "real_discount_rate_lexeme", "discount_context")),
        "installed_C0_present": any(key in context for key in ("C0", "installed_cost_basis", "installed_C0_binding")),
        "conclusion_scope": "exact_current_saved_MAS_project_context_only_not_a_global_search_or_rate_rejection"}]


def _scaffold_actual_scope() -> dict:
    functional = json.loads(_read(_FUNCTIONAL))
    scaffold = functional["scaffold"]
    return {"scope": "current_single_wall_one_side", "source_pin": copy.deepcopy(_FUNCTIONAL),
        "wall_identity": copy.deepcopy(functional["identity"]),
        "facade_length_m": copy.deepcopy(scaffold["facade_length_m"]),
        "estimated_tower_height_m": copy.deepcopy(scaffold["estimated_tower_height_m"]),
        "scaffold_area_m2": copy.deepcopy(scaffold["scaffold_area_m2"]),
        "phase_durations": copy.deepcopy(scaffold["phase_durations"]),
        "event_binding": copy.deepcopy(scaffold["event_binding"]),
        "sharing_rule": copy.deepcopy(scaffold["rule_proposal"]),
        "missing_actual_fields": [copy.deepcopy(row) for row in functional["missing_inputs"]
            if row["path"].startswith("/scaffold/")],
        "human_signature_can_supply_missing_physical_event_fields": False,
        "zero_demolition_weeks_implies_zero_demolition_disposal_or_setup_cost": False,
        "scaffold_cost": None}


def _prepare(*, context, installed_cost_basis, discount_context, fixture: bool) -> dict:
    _read(_PREPARATION)
    metadata_observation = []
    context_pin = None
    if context is None:
        context, context_pin, metadata_observation = _current_metadata()
    _need(type(context) is dict, "EXACT_PROJECT_CONTEXT_OBJECT_REQUIRED")
    inherited = (preparation.prepare_eco_maintenance_fixture if fixture else preparation.prepare_eco_maintenance)(
        context=context, installed_cost_basis=installed_cost_basis, discount_context=discount_context)
    basis, rate = copy.deepcopy(installed_cost_basis), copy.deepcopy(discount_context)
    result = {"schema_version": "mas-eco-maintenance-consumer/0.1-source", "status": inherited["status"],
        "project_context": copy.deepcopy(context), "project_context_pin": context_pin,
        "existing_formula": copy.deepcopy(inherited["formula"]),
        "C0": copy.deepcopy(inherited["C0"]), "discount_context": copy.deepcopy(inherited["discount_context"]),
        "invalid": copy.deepcopy(inherited["invalid"]), "missing": copy.deepcopy(inherited["missing"]),
        "consumer_binding": {"interface": "prepare_maintenance_consumer(context=..., installed_cost_basis=..., discount_context=...)",
            "exact_project_rate_argument_available": True, "installed_C0_argument_available": True,
            "rate_value_source": "explicit_discount_context_only", "parameter_binding_status": "not_bound",
            "real_discount_rate_lexeme": rate.get("real_discount_rate_lexeme") if isinstance(rate, dict) else None,
            "amount_lexeme": basis.get("amount_lexeme") if isinstance(basis, dict) else None,
            "legacy_entry_called": False, "owning_execution_qualification_created": False},
        "metadata_observation": metadata_observation,
        "project_rate_default_used": False, "formula_evaluated": False,
        "maintenance_NPV_EUR": None, "scientific_ready": False, "runtime_consumable": False,
        "actual_ECO_called": False, "Store_opened": False, "Host_called": False,
        "private_price_payloads_read": False, "formula_or_cycle_reapproval_required": False,
        "fixture_only": fixture, "source_pins": [copy.deepcopy(_PREPARATION), copy.deepcopy(_IMPLEMENTATION)]}
    if inherited["ready_for_owner_resolution"]:
        result["status"] = "prepared_declared_C0_and_r_needs_exact_evidence_binding"
        result["consumer_binding"]["parameter_binding_status"] = "declared_exact_fields_not_original_bytes_verified"
    if basis is None:
        result["C0"].update(reason="CURRENT_PROJECT_ELIGIBLE_INSTALLED_C0_NOT_BOUND", formal_service_status="pending_formal_release",
            source_status_scope="new_exterior_wall_ECO_service_release_not_all_existing_material_cost_sources")
    if rate is None:
        result["discount_context"].update(reason="CURRENT_PROJECT_REAL_DISCOUNT_CONTEXT_NOT_BOUND")
    result["remaining_owner_actions"] = [
        {"path": "/installed_cost_basis/initial_cost_result_ref", "owner": "MAS_Economic_owner",
         "status": "unavailable" if basis is None else "awaiting_exact_evidence_binding",
         "minimum_action": "Bind the eligible nonoverlapping installed year-0 C0 result, source member, native quantities and original amount pointer; new service payloads remain pending formal release."},
        {"path": "/discount_context/context_pin", "owner": "MAS_project_context",
         "status": "unavailable" if rate is None else "awaiting_exact_evidence_binding",
         "minimum_action": "Supply the exact existing real-rate context value/pin/pointer and same project/snapshot/scope/cost-year binding; no remembered rate fallback."},
        {"path": "/owning_ECO_entry_binding", "owner": "MAS_Economic_owner", "status": "not_activated_by_Source",
         "minimum_action": "Bind this explicit-parameter adapter at the owning ECO seam when exact source/quantity/context qualification is available; no formula or cycle reapproval."}]
    if not fixture:
        result["scaffold_actual_scope"] = _scaffold_actual_scope()
    return result


def prepare_maintenance_consumer(*, context: dict | None = None, installed_cost_basis: dict | None = None,
                                 discount_context: dict | None = None) -> dict[str, Any]:
    """Prepare explicit parameter declarations; never calculate actual costs."""
    return _prepare(context=context, installed_cost_basis=installed_cost_basis,
                    discount_context=discount_context, fixture=False)


def _all_pins(value):
    if isinstance(value, dict):
        if set(value) == {"relative_path", "bytes", "sha256"}:
            yield value
        else:
            for item in value.values():
                yield from _all_pins(item)
    elif isinstance(value, list):
        for item in value:
            yield from _all_pins(item)


def _pointer(value, pointer: str):
    _need(type(pointer) is str and pointer.startswith("/"), "EXACT_PARAMETER_SOURCE_POINTER_REQUIRED")
    for part in pointer[1:].split("/"):
        key = part.replace("~1", "/").replace("~0", "~")
        value = value[int(key)] if isinstance(value, list) else value[key]
    return value


def _fixture_evidence(*, basis, rate, evidence_items, fixture_root):
    root = Path(fixture_root).resolve()
    _need(root.is_dir() and not root.is_relative_to(_workspace().resolve()), "FIXTURE_REQUIRES_EXTERNAL_UNIQUE_TEST_ROOT")
    _need(isinstance(evidence_items, list), "EXACT_FIXTURE_EVIDENCE_ITEMS_REQUIRED")
    records = {}
    for item in evidence_items:
        pin, raw = item["pin"], item["raw"]
        _need(preparation._pin_valid(pin) and type(raw) is bytes and _pin(raw) == {key: pin[key] for key in ("bytes", "sha256")},
              "EXACT_PARAMETER_EVIDENCE_PIN_MISMATCH")
        path = root / pin["relative_path"]
        _need(path.resolve().is_relative_to(root), "FIXTURE_EVIDENCE_PATH_OUTSIDE_TEST_ROOT")
        _need(path.read_bytes() == raw, "FIXTURE_EVIDENCE_FILE_BYTES_MISMATCH")
        key = pin["relative_path"]
        _need(key not in records, "DUPLICATE_FIXTURE_EVIDENCE_PATH")
        value = json.loads(raw)
        _need(value.get("fixture_only") is True, "FIXTURE_EVIDENCE_MUST_BE_SYNTHETIC")
        records[key] = (pin, value)
    for pin in _all_pins([basis, rate]):
        _need(pin["relative_path"] in records and records[pin["relative_path"]][0] == pin,
              "DECLARED_PARAMETER_EVIDENCE_NOT_SUPPLIED")
    initial = records[basis["initial_cost_result_ref"]["relative_path"]][1]
    discount = records[rate["context_pin"]["relative_path"]][1]
    _need(_pointer(initial, basis.get("amount_source_pointer")) == basis["amount_lexeme"], "C0_ORIGINAL_LITERAL_BINDING_MISMATCH")
    _need(_pointer(discount, rate.get("rate_source_pointer")) == rate["real_discount_rate_lexeme"], "RATE_ORIGINAL_LITERAL_BINDING_MISMATCH")
    for name in ("project_id", "snapshot_id", "scope_id", "assessment_context_sha256", "price_date_or_year"):
        _need(initial.get(name) == basis[name] and discount.get(name) == rate[name], "PARAMETER_EVIDENCE_CONTEXT_IDENTITY_MISMATCH:" + name)
    _need(initial.get("currency") == "EUR" and discount.get("rate_kind") == "real" and
          type(discount.get("study_period_years")) is int and discount["study_period_years"] == 50,
          "EXACT_PARAMETER_UNIT_RATE_KIND_OR_PERIOD_MISMATCH")
    return records


def evaluate_maintenance_consumer_fixture(*, context: dict, installed_cost_basis: dict,
        discount_context: dict, evidence_items: list[dict], fixture_root: Path | str) -> dict[str, Any]:
    """Exercise the explicit-rate consumer with original synthetic bytes only."""
    result = _prepare(context=context, installed_cost_basis=installed_cost_basis,
                      discount_context=discount_context, fixture=True)
    _need(result["status"] == "prepared_declared_C0_and_r_needs_exact_evidence_binding",
          "MAINTENANCE_PARAMETER_DECLARATIONS_INVALID:" + str(result["invalid"] or result["missing"]))
    evidence = _fixture_evidence(basis=installed_cost_basis, rate=discount_context,
        evidence_items=evidence_items, fixture_root=fixture_root)
    c0_lexeme = installed_cost_basis["amount_lexeme"]
    rate_lexeme = discount_context["real_discount_rate_lexeme"]
    c0, rate = float(c0_lexeme), float(rate_lexeme)
    _need(math.isfinite(c0) and math.isfinite(rate) and rate > -1, "PARAMETER_BINARY64_RANGE_INVALID")
    annual = round(c0 * 0.001, 6)
    helpers = _pure_discount_helpers()
    try:
        ledger = [{"method_profile_id": _PROFILE, "event_year": year, "amount_real_eur": annual,
                   "real_discount_rate_lexeme": rate_lexeme,
                   "present_value_unrounded_eur": helpers["present_value_once"](annual, year, rate)}
                  for year in range(1, 51)]
        npv = helpers["present_value_series"](annual, 50, rate, escalation_rate=0.0)
    except (ArithmeticError, ValueError) as error:
        raise ValueError("EXISTING_DISCOUNT_HELPER_NUMERIC_RANGE_REFUSAL") from error
    _need(math.isfinite(annual) and math.isfinite(npv) and all(math.isfinite(line["present_value_unrounded_eur"]) for line in ledger),
          "EXISTING_DISCOUNT_HELPER_NONFINITE_REFUSAL")
    result.update(status="fixture_evaluated_not_a_project_result", fixture_maintenance_NPV_EUR=round(npv, 6),
                  annual_amount_real_eur=annual, cash_flow_ledger=ledger, formula_evaluated=True,
                  exact_synthetic_evidence_verified=True, fixture_evidence_count=len(evidence),
                  parameter_binary64={"C0": c0.hex(), "real_discount_rate": rate.hex()},
                  actual_ECO_called=False, maintenance_NPV_EUR=None)
    result["consumer_binding"]["parameter_binding_status"] = "exact_synthetic_original_bytes_and_literals_verified"
    return result
