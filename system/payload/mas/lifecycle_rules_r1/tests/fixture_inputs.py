"""Synthetic mechanism inputs. No release, current grant or scientific evidence."""
from __future__ import annotations

import copy
import hashlib
import importlib.util
from pathlib import Path

from lifecycle_rules_r1.borrowed import BorrowedFunction, OwnerCore
from lifecycle_rules_r1.contracts import digest, lexeme, number
from lifecycle_rules_r1.events import Cohort, RegionAtom, RegionPartition, build_shared_event_plan

_RAW = b"lifecycle fixture only; no original Owner or source qualification"
REF = {"relative_path": "synthetic_fixture_source.json", "bytes": len(_RAW), "sha256": hashlib.sha256(_RAW).hexdigest()}


def _fixture_fact(value="1", unit="m2", purpose="quantity", **extra):
    return {"value_state": "known", "value_lexeme": value, "unit": unit, "purpose": purpose,
        "profile_id": "synthetic-profile", "use_id": "synthetic-use", "source_refs": [REF], "use_refs": [REF],
        "fixture_only": True, **extra}


def _fixture_life(years="20", kind="exact_years"):
    result = {"kind": kind, "profile_id": "synthetic-rsl", "source_refs": [REF], "use_refs": [REF]}
    if kind == "exact_years": result["years_lexeme"] = years
    if kind == "lower_bound_inclusive_years": result["minimum_years_lexeme"] = years
    return result


def _fixture_plan(*, atoms=None, cohorts=None, rules=(), causes=(), life=None, installed="0", max_events=100):
    atoms = atoms or (RegionAtom("finish-a", "finish", _fixture_fact()),)
    cohorts = cohorts or (Cohort("original-finish", "finish", "finish-v1", installed,
        tuple(row.atom_id for row in atoms), life or _fixture_life(), (REF,),
        ({"event_id": "independent-finish-40", "year_lexeme": "40", "source_refs": [REF]},)),)
    context = {"mode_id": "material_mode", "mode_session_id": "synthetic-session", "workflow_path": "path_b",
        "context_id": "synthetic-context", "snapshot_id": "synthetic-frozen-snapshot",
        "frozen_snapshot_sha256": REF["sha256"], "object_id": "synthetic-object", "event_rule_version": "synthetic-rule/1",
        "study_period_years": 50, "source_refs": [REF], "method_id": "synthetic-method/full", "indicator": "GWP",
        "selected_C_modules": ["C3", "C4"], "module_scope_refs": [REF], "formal_search_runtime_enabled": False}
    partition = RegionPartition("synthetic-partition", context["object_id"], atoms, (REF,))
    return build_shared_event_plan(context=context, partition=partition, cohorts=cohorts,
        rules=rules, causes=causes, max_events=max_events), partition, cohorts, context


def _fixture_action(regions, *, slot="finish", disposition="destroyed", replacement=None):
    result = {"slot_instance_id": slot, "region_atom_ids": list(regions), "disposition": disposition, "source_refs": [REF]}
    if disposition in {"direct", "destroyed"}:
        result["replacement"] = replacement or {"material_version": slot + "-v1", "service_life": _fixture_life(), "source_refs": (REF,)}
    return result


def _fixture_cause(identity="synthetic-cause", year="30", actions=None, *, slot="finish", region=None, rules=()):
    return {"cause_id": identity, "year_lexeme": year, "trigger_slot_instance_id": slot,
        "trigger_region_atom_ids": region or ["finish-a"], "source_refs": [REF],
        "actions": actions or [_fixture_action(region or ["finish-a"])], "rule_ids": list(rules)}


def _fixture_nominal_profile(g="0.03", i="0.03"):
    return {"profile_id": "synthetic-paired-profile", "convention": "paired_nominal", "permitted_use": "main_cost",
        "currency": "EUR", "tax_basis": "net", "time_unit": "year", "growth_start": "explicit_price_base",
        "numeric_policy": "decimal_power_60_digits_half_even_r1", "g_lexeme": g, "i_lexeme": i,
        "source_refs": [REF], "use_refs": [REF], "fixture_only": True}


def _fixture_timing(t="20", tau="20"):
    return {"price_base_date": "synthetic-price-date", "payment_date": "synthetic-payment-date",
        "valuation_date": "synthetic-valuation-date", "timing_basis_id": "synthetic-explicit-years",
        "t_lexeme": t, "tau_lexeme": tau, "source_refs": [REF], "use_refs": [REF]}


def _fixture_service(plan, *, service_id="synthetic-install", category="replacement_installation",
                     purpose="interim_installation", price="100", regions=None, event=None, operation="replacement",
                     billing=None, weeks="0", physical_id=None, source_grain="explicit_region_set", included=None,
                     package="synthetic-access-package", zone="synthetic-work-zone", system="synthetic-system", window="synthetic-window"):
    if event is None:
        event = plan["events"][0]
    if event == "initial":
        event_id, year, coverage = "initial", "0", plan["initial"]
    elif event == "terminal":
        event_id, year, coverage = "terminal", "50", plan["terminal"]["cohorts"]
    else:
        event_id, year = event["event_id"], event["year_lexeme"]
        coverage = [{**row["after_cohort"], "slot_instance_id": row["slot_instance_id"], "region_atom_id": row["region_atom_id"]}
                    for row in event["transitions"]]
    keys = regions or [(row["slot_instance_id"], row["region_atom_id"]) for row in coverage]
    profile = {"source_amount_field": "Mittel", "net_basis": "net", "currency": "EUR", "price_lexeme": price,
        "source_position": "synthetic-position", "native_unit": "m2", "quantity_unit": "m2", "operations": [operation],
        "source_refs": [REF], "physical_scope_kind": source_grain, "included_scopes": [], "excluded_scopes": [], "unknown_scopes": []}
    application = _fixture_fact("1", "service_use", purpose, physical_scope_kind=source_grain,
        material_versions=list({row["material_version"] for row in coverage}), covered_region_keys=[list(key) for key in keys],
        permitted_purposes=[purpose], source_profile_sha256=digest(profile), review_refs=[REF], nonrevocation_refs=[REF])
    return {"service_id": service_id, "physical_service_id": physical_id or service_id, "category": category,
        "operation": operation, "purpose": purpose, "event_id": event_id, "year_lexeme": year,
        "event_set_sha256": plan["event_set_sha256"], "context_sha256": plan["context_sha256"],
        "source_refs": [REF], "source_profile": profile, "application": application,
        "regions": [{"slot_instance_id": slot, "region_atom_id": atom, "billing_quantity": _fixture_fact()}
                    for slot, atom in keys], "billing": billing or {"kind": "once"}, "duration_weeks_lexeme": weeks,
        "timing": _fixture_timing(year, year), "included_in_physical_service_id": included,
        "access_package_id": package, "work_zone_id": zone, "access_system_id": system, "continuous_window_id": window}


def _fixture_refresh_profile(service):
    service["application"]["source_profile_sha256"] = digest(service["source_profile"])
    return service


def _fixture_cost_core():
    """Actual unchanged pure base; import does not run package __init__/Owner."""
    path = Path(__file__).resolve().parents[2] / "eco_cost_execution_r7/calculations.py"
    raw = path.read_bytes()
    expected = "e59b6841ae782ff940362e2746e66bf35d5edd7721ec4f14961ab529e89f8cdc"
    assert hashlib.sha256(raw).hexdigest() == expected
    spec = importlib.util.spec_from_file_location("_lifecycle_original_eco_pure_fixture", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    ref = {"relative_path": "mas/eco_cost_execution_r7/calculations.py", "bytes": len(raw), "sha256": expected}
    ports = {}
    for key, symbol in {"eco.source": "_source", "eco.quantity": "_quantity", "eco.line": "_line",
        "eco.period_multiplier": "_period_multiplier", "eco.rate": "_rate", "eco.pv": "_pv"}.items():
        ports[key] = BorrowedFunction(getattr(module, symbol), "mas.eco_cost_execution_r7.calculations", symbol, ref, (REF,))
    return OwnerCore(ports)


def _fixture_env_core(calls=None):
    """Accounting boundary double, not the original scientific ENV kernel."""
    calls = calls if calls is not None else []
    def impact(*, quantity, factor, module, purpose):
        calls.append((copy.deepcopy(quantity), copy.deepcopy(factor), module, purpose))
        # Deliberately visible fixture math: production contains no substitute.
        return {"value_lexeme": lexeme(number(quantity["value_lexeme"]) * number(factor["value_lexeme"], signed=True)),
                "unit": "kgCO2eq", "fixture_boundary_double": True}
    def total(*, values):
        return {"value_lexeme": lexeme(sum((number(row["value_lexeme"], signed=True) for row in values))),
                "unit": "kgCO2eq", "fixture_boundary_double": True}
    return OwnerCore({key: BorrowedFunction(function, "synthetic_env_boundary_double", key, REF, (REF,))
        for key, function in (("env.module_impact", impact), ("env.sum_impacts", total))})


def _fixture_factors(plan, *, value="10", quantity_route="declared_reference_flow"):
    versions = {row["material_version"] for row in plan["initial"] + plan["terminal"]["cohorts"]}
    factors = {}
    for version in versions:
        for module, purpose in (("A1-A3", "initial_production"), ("A1-A3", "interim_production"),
            ("C3", "interim_retirement"), ("C4", "interim_retirement"), ("C3", "terminal_retirement"), ("C4", "terminal_retirement")):
            factors[(version, module, purpose)] = _fixture_fact(value, "kgCO2eq/m3" if quantity_route == "native_volume_intensity" else "kgCO2eq/reference_flow", purpose,
                material_version=version, module=module, method_id=plan["context"]["method_id"], indicator="GWP",
                source_field_locator="synthetic/factor", method_refs=[REF], review_refs=[REF], nonrevocation_refs=[REF],
                owner_release_id="synthetic-not-a-release", reference_flow={"value_lexeme": "1", "unit": "m3" if quantity_route == "native_volume_intensity" else "m2"},
                quantity_route=quantity_route)
    return factors


def _fixture_D_absent():
    return {"state": "not_declared", "reason": "synthetic_source_has_no_D", "source_refs": [REF], "use_refs": [REF]}
