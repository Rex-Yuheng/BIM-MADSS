"""Prepare existing maintenance bindings without evaluating costs or opening refs.

The formula is reused at its original grain. Project C0 and rate declarations
never establish admission, review, current ownership or execution qualification.
Only the two fixed local method sources are read; supplied evidence pins remain
references for the owning consumers. No Store, Host or economic Agent is opened.
"""
from __future__ import annotations

import copy
from decimal import Decimal
from fractions import Fraction
from pathlib import PurePosixPath
import re
from typing import Any, Mapping

from eco_preparation_status import read_existing_maintenance_method


SCHEMA_VERSION = "mas-eco-maintenance-preparation/0.1-source"
PROFILE_ID = "PATH-B-MAINT-DE-BNB-KG300-0P1-50Y/1.0"
_DECIMAL = re.compile(r"-?(0|[1-9][0-9]*)(\.[0-9]+)?\Z")
_SHA = re.compile(r"[a-f0-9]{64}\Z")


def _text(value):
    return isinstance(value, str) and bool(value.strip())


def _number(value):
    if not isinstance(value, str) or len(value) > 1000 or not _DECIMAL.fullmatch(value):
        return None
    return Decimal(value)


def _pin_valid(value):
    if not isinstance(value, Mapping):
        return False
    path = value.get("relative_path")
    return (_text(path) and not any(char in path for char in (":", "\\", "\x00"))
            and not PurePosixPath(path).is_absolute() and ".." not in PurePosixPath(path).parts
            and type(value.get("bytes")) is int and value["bytes"] > 0
            and isinstance(value.get("sha256"), str) and bool(_SHA.fullmatch(value["sha256"])))


def _check_pins(record, names, path, problems):
    for name in names:
        if record.get(name) is not None and not _pin_valid(record[name]):
            problems.append({"path": path + "/" + name, "reason": "BINDING_EVIDENCE_PIN_INVALID"})


def _dependencies() -> list[dict[str, Any]]:
    return [
        {"dependency_id": "eligible_installed_C0_binding", "owner": "economic_performance_screening_agent",
         "reason": "EXACT_ELIGIBLE_INSTALLED_C0_BINDING_NOT_SUPPLIED_TO_PREPARATION",
         "required": ["one BKI or SIRADOS installed-cost basis; SIRADOS uses original net Mittel",
                      "exact member/source, native quantity and installed initial-cost references",
                      "non-overlapping year-0 service coverage and its receipt",
                      "cost year, native units, tax basis and exact project/snapshot/context identity"]},
        {"dependency_id": "exact_project_discount_context", "owner": "project_context_agent",
         "reason": "EXACT_PROJECT_REAL_DISCOUNT_CONTEXT_NOT_SUPPLIED_TO_PREPARATION",
         "required": ["exact existing reviewed real-rate context and original rate lexeme",
                      "same project/snapshot/assessment-context identity and cost year as C0",
                      "original context and review pins; no historical-rate fallback"]},
        {"dependency_id": "owning_maintenance_consumer_binding", "owner": "economic_performance_screening_agent",
         "reason": "OWNING_MAINTENANCE_CONSUMER_WITH_EXACT_PROJECT_RATE_NOT_BOUND",
         "required": ["owning consumer binding to the exact C0 and rate context",
                      "actual release/admission/execution qualifications at their owning seams"],
         "formula_rate_cycle_review_required": False},
    ]


def _identity_problems(binding, context, prefix) -> list[dict[str, str]]:
    problems = []
    if not isinstance(binding, Mapping):
        return [{"path": "/" + prefix, "reason": "BINDING_OBJECT_REQUIRED"}]
    if not isinstance(context, Mapping):
        return [{"path": "/context", "reason": "EXACT_PROJECT_CONTEXT_BINDING_REQUIRED"}]
    for name in ("project_id", "snapshot_id", "scope_id", "assessment_context_sha256", "price_date_or_year"):
        if not _text(binding.get(name)) or not _text(context.get(name)) or binding.get(name) != context.get(name):
            reason = "DISCOUNT_CONTEXT_IDENTITY_MISMATCH" if prefix == "discount_context" else "INSTALLED_COST_CONTEXT_IDENTITY_MISMATCH"
            problems.append({"path": f"/{prefix}/{name}", "reason": reason})
    digest = binding.get("assessment_context_sha256")
    if not isinstance(digest, str) or not _SHA.fullmatch(digest):
        problems.append({"path": f"/{prefix}/assessment_context_sha256", "reason": "ASSESSMENT_CONTEXT_HASH_INVALID"})
    return problems


def _basis_problems(basis, context) -> list[dict[str, str]]:
    problems = _identity_problems(basis, context, "installed_cost_basis")
    if not isinstance(basis, Mapping):
        return problems
    amount = _number(basis.get("amount_lexeme"))
    if basis.get("amount_lexeme") is not None and (amount is None or amount < 0):
        problems.append({"path": "/installed_cost_basis/amount_lexeme", "reason": "INSTALLED_COST_DECIMAL_LEXEME_INVALID"})
    if basis.get("currency") != "EUR":
        problems.append({"path": "/installed_cost_basis/currency", "reason": "INSTALLED_C0_CURRENCY_MUST_BE_EUR"})
    for name in ("basis_id", "assessment_grain"):
        if not _text(basis.get(name)):
            problems.append({"path": "/installed_cost_basis/" + name, "reason": "INSTALLED_COST_IDENTITY_OR_GRAIN_REQUIRED"})
    _check_pins(basis, ("reviewed_basis_ref", "initial_cost_result_ref", "coverage_receipt_ref"),
                "/installed_cost_basis", problems)
    if basis.get("basis_source") not in ("BKI", "SIRADOS"):
        problems.append({"path": "/installed_cost_basis/basis_source", "reason": "MAINTENANCE_C0_SOURCE_NOT_ELIGIBLE"})
    if basis.get("material_only_or_installed") != "installed":
        problems.append({"path": "/installed_cost_basis/material_only_or_installed", "reason": "MAINTENANCE_C0_INSTALLED_BASIS_REQUIRED"})
    if basis.get("basis_source") == "SIRADOS" and basis.get("net_or_gross") != "net":
        problems.append({"path": "/installed_cost_basis/net_or_gross", "reason": "SIRADOS_INSTALLED_C0_REQUIRES_NET_BASIS"})
    covered = set()
    services = set()
    lines = basis.get("cost_lines")
    if not isinstance(lines, list) or not lines:
        problems.append({"path": "/installed_cost_basis/cost_lines", "reason": "INSTALLED_C0_LEDGER_REQUIRED"})
        return problems
    line_amounts = []
    for index, line in enumerate(lines):
        path = f"/installed_cost_basis/cost_lines/{index}"
        if not isinstance(line, Mapping):
            problems.append({"path": path, "reason": "INSTALLED_COST_LINE_OBJECT_REQUIRED"})
            continue
        line_amount = _number(line.get("amount_lexeme"))
        if line_amount is None or line_amount < 0:
            problems.append({"path": path + "/amount_lexeme", "reason": "INSTALLED_COST_DECIMAL_LEXEME_INVALID"})
        else:
            line_amounts.append(Fraction(line_amount))
        if line.get("operation") != "initial_installation" or type(line.get("event_year")) is not int or line.get("event_year") != 0:
            problems.append({"path": path, "reason": "NON_INSTALLATION_SERVICE_NOT_ELIGIBLE_FOR_MAINTENANCE_C0"})
        included = line.get("included_scopes")
        if not isinstance(included, list) or not all(_text(scope) for scope in included):
            problems.append({"path": path + "/included_scopes", "reason": "DECLARED_INSTALLED_SERVICE_BOUNDARY_REQUIRED"})
        elif {"demolition", "removal", "disposal", "replacement", "repair", "maintenance"}.intersection(included):
            problems.append({"path": path + "/included_scopes", "reason": "NON_INSTALLATION_SERVICE_NOT_ELIGIBLE_FOR_MAINTENANCE_C0"})
        if basis.get("basis_source") == "SIRADOS" and line.get("source_amount_field") != "Mittel":
            problems.append({"path": path + "/source_amount_field", "reason": "SIRADOS_INSTALLED_C0_REQUIRES_MITTEL"})
        if line.get("price_date_or_year") != basis.get("price_date_or_year"):
            problems.append({"path": path + "/price_date_or_year", "reason": "INSTALLED_COST_PRICE_YEAR_MISMATCH"})
        quantity = line.get("native_quantity")
        if not isinstance(quantity, Mapping):
            problems.append({"path": path + "/native_quantity", "reason": "NATIVE_INSTALLED_QUANTITY_OBJECT_REQUIRED"})
            quantity = {}
        if quantity.get("value_lexeme") is not None:
            quantity_number = _number(quantity["value_lexeme"])
            if quantity_number is None or quantity_number < 0:
                problems.append({"path": path + "/native_quantity/value_lexeme", "reason": "INSTALLED_COST_DECIMAL_LEXEME_INVALID"})
        _check_pins(quantity, ("measurement_ref",), path + "/native_quantity", problems)
        if not _text(quantity.get("unit")) or quantity.get("unit") != line.get("source_native_unit"):
            problems.append({"path": path + "/native_quantity/unit", "reason": "INSTALLED_COST_NATIVE_QUANTITY_UNIT_MISMATCH"})
        member = line.get("source_member_ref")
        if not isinstance(member, Mapping) or member.get("mode_id") != "material_mode" or member.get("workflow_path") != "path_b":
            problems.append({"path": path + "/source_member_ref", "reason": "INSTALLED_COST_MEMBER_MODE_OR_PATH_MISMATCH"})
        else:
            if member.get("producer_domain") != "construction_options_library":
                problems.append({"path": path + "/source_member_ref/producer_domain", "reason": "INSTALLED_COST_MEMBER_PRODUCER_DOMAIN_MISMATCH"})
            for name in ("release_id", "member_record_id", "producer_domain"):
                if not _text(member.get(name)):
                    problems.append({"path": path + "/source_member_ref/" + name, "reason": "EXACT_INSTALLED_COST_MEMBER_REFERENCE_REQUIRED"})
            for name, length in (("producer_commit", 40), ("release_manifest_sha256", 64), ("member_sha256", 64)):
                if not isinstance(member.get(name), str) or not re.fullmatch(r"[a-f0-9]{" + str(length) + r"}", member[name]):
                    problems.append({"path": path + "/source_member_ref/" + name, "reason": "EXACT_INSTALLED_COST_MEMBER_REFERENCE_REQUIRED"})
        service_id = line.get("cost_service_id")
        if not _text(service_id):
            problems.append({"path": path + "/cost_service_id", "reason": "INSTALLED_COST_SERVICE_ID_REQUIRED"})
        elif service_id in services:
            problems.append({"path": path + "/cost_service_id", "reason": "DUPLICATE_INSTALLED_COST_SERVICE_ID"})
        else:
            services.add(service_id)
        scopes = line.get("coverage_scope_ids")
        if not isinstance(scopes, list) or not scopes or not all(_text(scope) for scope in scopes):
            problems.append({"path": path + "/coverage_scope_ids", "reason": "INSTALLED_SERVICE_COVERAGE_REQUIRED"})
            scopes = []
        for scope_id in scopes:
            if scope_id in covered:
                problems.append({"path": path + "/coverage_scope_ids", "reason": "DUPLICATE_INSTALLED_SERVICE_COVERAGE"})
            covered.add(scope_id)
        pins = line.get("source_pins")
        if not isinstance(pins, list) or not pins or not all(_pin_valid(pin) for pin in pins):
            problems.append({"path": path + "/source_pins", "reason": "BINDING_EVIDENCE_PIN_INVALID"})
    # Reconcile already declared owner amounts; never derive a price or maintenance value.
    if amount is not None and len(line_amounts) == len(lines) and sum(line_amounts, Fraction(0)) != Fraction(amount):
        problems.append({"path": "/installed_cost_basis/amount_lexeme", "reason": "INSTALLED_C0_LEDGER_TOTAL_MISMATCH"})
    return problems


def _basis_missing(basis) -> list[dict[str, str]]:
    missing = []
    if not isinstance(basis, Mapping):
        return missing
    for name, reason in (("amount_lexeme", "INSTALLED_C0_AMOUNT_REQUIRED"),
                         ("reviewed_basis_ref", "INSTALLED_COST_REVIEW_REFERENCE_REQUIRED"),
                         ("initial_cost_result_ref", "OWNING_INSTALLED_INITIAL_COST_REFERENCE_REQUIRED"),
                         ("coverage_receipt_ref", "INSTALLED_COST_COVERAGE_RECEIPT_REQUIRED")):
        if basis.get(name) is None:
            missing.append({"path": "/installed_cost_basis/" + name, "reason": reason})
    for index, line in enumerate(basis.get("cost_lines") if isinstance(basis.get("cost_lines"), list) else []):
        if not isinstance(line, Mapping):
            continue
        quantity = line.get("native_quantity") if isinstance(line.get("native_quantity"), Mapping) else {}
        if quantity.get("value_lexeme") is None:
            missing.append({"path": f"/installed_cost_basis/cost_lines/{index}/native_quantity/value_lexeme",
                            "reason": "NATIVE_INSTALLED_QUANTITY_REQUIRED"})
        if quantity.get("measurement_ref") is None:
            missing.append({"path": f"/installed_cost_basis/cost_lines/{index}/native_quantity/measurement_ref",
                            "reason": "NATIVE_INSTALLED_QUANTITY_REFERENCE_REQUIRED"})
    return missing


def _rate_missing(rate) -> list[dict[str, str]]:
    if not isinstance(rate, Mapping):
        return []
    return [{"path": "/discount_context/" + name, "reason": reason}
            for name, reason in (("real_discount_rate_lexeme", "EXACT_REAL_DISCOUNT_RATE_REQUIRED"),
                                 ("context_pin", "EXACT_DISCOUNT_CONTEXT_REFERENCE_REQUIRED"),
                                 ("review_receipt_ref", "EXACT_DISCOUNT_CONTEXT_REVIEW_REFERENCE_REQUIRED"))
            if rate.get(name) is None]


def _rate_problems(rate, context):
    problems = _identity_problems(rate, context, "discount_context")
    if not isinstance(rate, Mapping):
        return problems
    value = _number(rate.get("real_discount_rate_lexeme"))
    if rate.get("real_discount_rate_lexeme") is not None and value is None:
        problems.append({"path": "/discount_context/real_discount_rate_lexeme", "reason": "REAL_DISCOUNT_RATE_LEXEME_INVALID"})
    elif value is not None and value <= -1:
        problems.append({"path": "/discount_context/real_discount_rate_lexeme", "reason": "REAL_DISCOUNT_RATE_MUST_EXCEED_MINUS_ONE"})
    if rate.get("rate_kind") != "real":
        problems.append({"path": "/discount_context/rate_kind", "reason": "EXACT_REAL_DISCOUNT_CONTEXT_REQUIRED"})
    if type(rate.get("study_period_years")) is not int or rate.get("study_period_years") != 50:
        problems.append({"path": "/discount_context/study_period_years", "reason": "MAINTENANCE_REQUIRES_EXISTING_50_YEAR_CONTEXT"})
    if not _text(rate.get("context_id")) or not isinstance(rate.get("permitted_use"), list) or "maintenance_sensitivity" not in rate["permitted_use"]:
        problems.append({"path": "/discount_context", "reason": "EXACT_MAINTENANCE_DISCOUNT_CONTEXT_USE_REQUIRED"})
    _check_pins(rate, ("context_pin", "review_receipt_ref"), "/discount_context", problems)
    return problems


def _prepare(*, context, installed_cost_basis, discount_context, fixture):
    method = read_existing_maintenance_method()
    formula = {
        "status": method["status"], "profile_id": PROFILE_ID,
        "annual_rate_lexeme": "0.001", "annual_formula": "round(C0 * 0.001, 6)",
        "present_value_formula": "sum(round(C0 * 0.001, 6) / (1 + r) ** t, t=1..50)",
        "event_years": {"first": 1, "last": 50}, "rounding": "existing_Python_round_6_before_discounting",
        "included_in_main_front": False, "included_in_core_objective": False,
        "sensitivity_only": True, "repair_status": "excluded_by_scope_not_zero",
        "replacement_schedule": "separate_MAS_owned_BBSR_replacement_schedule",
        "formula_rate_cycle_review_required": False, "new_maintenance_unit_price_required": False,
        "source_pins": copy.deepcopy(method.get("source_pins", [])),
        "authority_activation_inferred": False,
    }
    dependencies = _dependencies()
    if method["status"] != "located_existing_method":
        dependencies.insert(0, {"dependency_id": "existing_method_source_integrity",
                               "owner": "economic_performance_screening_agent",
                               "reason": method.get("reason", "EXISTING_MAINTENANCE_METHOD_SOURCE_UNAVAILABLE")})
    result = {
        "schema_version": SCHEMA_VERSION, "status": "unavailable",
        "project_context": copy.deepcopy(context), "formula": formula,
        "C0": {"status": "unavailable", "amount_lexeme": None, "currency": "EUR",
               "reason": dependencies[-3]["reason"], "binding": None},
        "discount_context": {"status": "unavailable", "real_discount_rate_lexeme": None,
                             "reason": dependencies[-2]["reason"], "binding": None},
        "remaining_dependencies": dependencies, "invalid": [], "missing": [],
        "ready_for_owner_resolution": False, "current_project_binding_verified": False,
        "project_rate_default_used": False, "formula_evaluated": False, "ECO_calculated": False,
        "maintenance_NPV_EUR": None, "scientific_ready": False,
        "release_admitted": False, "runtime_authorized": False,
        "references_opened": False, "private_source_payloads_read": False,
        "Store_opened": False, "Store_written": False, "Host_called": False,
        "formal_search_enabled": False,
        "fixture_only": fixture, "runtime_consumable": False,
        "fixed_method_sources_verified": method["status"] == "located_existing_method",
        "consumer_binding": {
            "status": "unavailable", "owner": "economic_performance_screening_agent",
            "existing_entry": "EconomicPerformanceAgent.assess_joint_tradeoff",
            "implementation_relative_path": "bim_agent_prototype/agents/economic_performance_screening_agent/implementation.py",
            "reason": "EXISTING_ENTRY_HAS_NO_EXACT_PROJECT_DISCOUNT_RATE_ARGUMENT",
            "exact_project_rate_argument_available": False, "owning_entry_called": False,
        },
        "claim_ceiling": "source_binding_preparation_only_not_a_project_cost_result_or_admission",
    }
    basis_problems = _basis_problems(installed_cost_basis, context) if installed_cost_basis is not None else []
    rate_problems = _rate_problems(discount_context, context) if discount_context is not None else []
    for name, binding, problems in (("installed_cost_basis", installed_cost_basis, basis_problems),
                                    ("discount_context", discount_context, rate_problems)):
        if isinstance(binding, Mapping) and binding.get("fixture_only") is not fixture:
            problems.append({"path": f"/{name}/fixture_only",
                             "reason": "FIXTURE_API_REQUIRES_SYNTHETIC_BINDINGS" if fixture else "FIXTURE_BINDING_REFUSED"})
    basis_missing = _basis_missing(installed_cost_basis) if installed_cost_basis is not None else [
        {"path": "/installed_cost_basis", "reason": "EXACT_ELIGIBLE_INSTALLED_C0_BINDING_REQUIRED"}]
    rate_missing = _rate_missing(discount_context) if discount_context is not None else [
        {"path": "/discount_context", "reason": "EXACT_PROJECT_REAL_DISCOUNT_CONTEXT_REQUIRED"}]
    result["invalid"].extend(basis_problems)
    result["invalid"].extend(rate_problems)
    result["missing"].extend(basis_missing)
    result["missing"].extend(rate_missing)
    if installed_cost_basis is not None and not basis_problems and not basis_missing:
        result["C0"] = {"status": "prepared_unverified_binding",
                        "amount_lexeme": installed_cost_basis["amount_lexeme"], "currency": "EUR",
                        "binding": copy.deepcopy(installed_cost_basis)}
        dependencies[-3]["reason"] = "DECLARED_INSTALLED_C0_REQUIRES_EXACT_OWNER_RESOLUTION"
    if discount_context is not None and not rate_problems and not rate_missing:
        result["discount_context"] = {"status": "prepared_unverified_binding",
            "real_discount_rate_lexeme": discount_context["real_discount_rate_lexeme"],
            "binding": copy.deepcopy(discount_context)}
        dependencies[-2]["reason"] = "DECLARED_REAL_RATE_CONTEXT_REQUIRES_EXACT_OWNER_RESOLUTION"
    for name, problems, missing in (("C0", basis_problems, basis_missing),
                                    ("discount_context", rate_problems, rate_missing)):
        if problems or missing:
            result[name]["reason"] = (problems or missing)[0]["reason"]
    if (installed_cost_basis is not None and discount_context is not None
            and not result["invalid"] and not result["missing"] and method["status"] == "located_existing_method"):
        result["status"] = "prepared_unqualified"
        result["ready_for_owner_resolution"] = True
    if result["invalid"]:
        result["status"] = "invalid"
    return result


def prepare_eco_maintenance(*, context: Mapping[str, Any] | None = None,
                            installed_cost_basis: Mapping[str, Any] | None = None,
                            discount_context: Mapping[str, Any] | None = None) -> dict[str, Any]:
    """Validate declarations; absent exact bindings stay unavailable, never zero."""
    return _prepare(context=context, installed_cost_basis=installed_cost_basis,
                    discount_context=discount_context, fixture=False)


def prepare_eco_maintenance_fixture(*, context: Mapping[str, Any],
                                    installed_cost_basis: Mapping[str, Any] | None = None,
                                    discount_context: Mapping[str, Any] | None = None) -> dict[str, Any]:
    """Exercise synthetic declaration preparation; no evidence or runtime promotion."""
    return _prepare(context=context, installed_cost_basis=installed_cost_basis,
                    discount_context=discount_context, fixture=True)


__all__ = ["SCHEMA_VERSION", "PROFILE_ID", "prepare_eco_maintenance", "prepare_eco_maintenance_fixture"]
