"""Authoring utility: derive a finite register from exact approved requirements.

It has no runtime loader, scientific facts resolver or service action. All
paths are explicit CLI input. Creation refuses an existing output.
"""
from __future__ import annotations

import argparse
import ast
import hashlib
import json
from pathlib import Path

from .contracts import need
from .registry import FORMULA_IDS, SPEC_PIN, formula_dispositions

_FILES = {
    "ECO": ("mas/eco_cost_execution_r7/calculations.py", ["_source", "_quantity", "_line", "_pv", "_rate", "_period_multiplier", "calculate_scaffolding", "calculate_replacement", "calculate_demolition"]),
    "ECO_SUM": ("mas/eco_cost_execution_r7/adapter.py", ["_cost_rate", "_compute"]),
    "C0": ("mas/eco_cost_execution_r7/installed_cost_bridge.py", ["_build", "_build_rate"]),
    "MAINT": ("mas/eco_maintenance_consumer_r2/adapter.py", ["_engine", "consume_maintenance_consumer"]),
    "DIM": ("mas/new_model_eco_execution_r1/inputs.py", ["_scaffold_dimensions"]),
    "ENV_OWNER": ("mas/new_model_execution_candidate_r1/owner.py", ["_dispatch_on_original_owner"]),
    "ENV_LOADER": ("mas/new_model_execution_candidate_r1/owning_integration.py", ["inspect_parameterized_source_use", "inspect_current_design_owner_acceptance"]),
    "SCHEDULE": ("mas/eco_replacement_candidate_r1/schedule.py", ["_derive", "_build"]),
    "RANGE": ("mas/component_display_ranges.py", ["aggregate_component_display_range"]),
    "COLOUR": ("mas/component_heatmap.py", ["map_component_colour"]),
    "NATIVE_QUANTITY": ("mas/eco_functional_quantities.py", ["_validate_native_quantity"]),
}


def build_register(spec_path, runtime_root, locator_path=None):
    raw = spec_path.read_bytes()
    need(len(raw) == SPEC_PIN["bytes"] and hashlib.sha256(raw).hexdigest() == SPEC_PIN["sha256"], "EXACT_APPROVED_SPEC_PIN_MISMATCH")
    specification = json.loads(raw)
    need(tuple(row["formula_id"] for row in specification["formula_register"]) == FORMULA_IDS, "EXACT_51_FORMULA_REGISTER_REQUIRED")
    code = {}
    for family, (relative, symbols) in _FILES.items():
        data = (runtime_root / relative).read_bytes()
        module = ast.parse(data)
        names = {node.name: node.lineno for node in module.body if isinstance(node, (ast.FunctionDef, ast.ClassDef))}
        need(set(symbols) <= set(names), "CURRENT_SOURCE_SYMBOL_MISSING:" + family)
        code[family] = {"relative_path": relative, "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest(),
            "symbols": {name: names[name] for name in symbols}, "read_kind": "actual_clean_base_source",
            "runtime_qualification_created": False}
    formatter_relative = "mas/new_model_display_r3/project-assessment-view.mjs"
    formatter = (runtime_root / formatter_relative).read_bytes()
    need(b"formatMetricDecimal" in formatter, "CURRENT_DISPLAY_FORMATTER_NOT_FOUND")
    code["FORMAT"] = {"relative_path": formatter_relative, "bytes": len(formatter), "sha256": hashlib.sha256(formatter).hexdigest(),
        "symbols": ["formatMetricDecimal"], "runtime_qualification_created": False}
    declarations = {
        "KERNEL": {"module": "mas_installed_product.backend.selected_env_calculation",
            "symbols": ["reconcile_quantity", "calculate_native_volume_intensity_impact", "calculate_indicator_impact"],
            "bytes": 16917, "sha256": "b5ad6c575411c335ab370c4241ea772dc399987d0b38e4a79ce4918c1ffc2e59"},
        "ENV": {"module": "mas_installed_product.backend.shared_env_evaluator_candidate",
            "symbols": ["derive_event_years_candidate", "evaluate_shared_object_candidate"],
            "bytes": 30987, "sha256": "87ddfbd5185b3024319b60ffc729672ef25e305b3aef12477bcb5f6012a922e4"},
        "SCHEDULE_ORIGINAL": {"module": "replacement_schedule_adapter.implementation", "symbols": ["_derive_service_life_events"],
            "bytes": 11049, "sha256": "1a8b2d7ac776ad5ad6b708aee78e0cbc8c396a5bf3e877de8f9c4d8e7598a5d5"},
        "PV_HELPER": {"module": "economic_performance_screening_agent.implementation",
            "symbols": ["present_value_once", "present_value_series"],
            "sha256": "8d2a92b7aaaa58a28814b1c738598c5b1ef675ddcb4b07223cbe833f272a7492"},
    }
    for row in declarations.values():
        row.update(selection="original_normal_loader_only", physical_source_read_in_this_leaf=False,
            current_selection_and_native_custody_replay_required=True, external_source_resolver_created=False)
    inspection = None
    if locator_path is not None:
        locator_raw = locator_path.read_bytes()
        need(len(locator_raw) == 7377 and hashlib.sha256(locator_raw).hexdigest() ==
             "0d54a996b6a0f121551066fa9607dbde002d60fc297774bf501cfbb749b13457", "EXACT_R186_LOCATOR_REQUIRED")
        locator = json.loads(locator_raw)
        kernel_path = Path(locator["ENV"]["native_source_ref"]["path"])
        source_root = kernel_path.parents[2]
        manifest_ref = locator["ENV"]["bound_normal_loader_manifest_ref"]
        manifest_raw = (source_root / Path(manifest_ref["relative_path"]).name).read_bytes()
        need(len(manifest_raw) == manifest_ref["bytes"] and hashlib.sha256(manifest_raw).hexdigest() == manifest_ref["sha256"], "R186_EXACT_MANIFEST_REQUIRED")
        members = {row["relative_path"]: row for row in json.loads(manifest_raw)["members"]}
        inspection = {"locator_ref": {"relative_path": locator_path.name, "bytes": len(locator_raw),
            "sha256": hashlib.sha256(locator_raw).hexdigest()}, "manifest_ref": manifest_ref, "members": {}}
        for family, relative in (("KERNEL", "mas_installed_product/backend/selected_env_calculation.py"),
                                 ("ENV", "mas_installed_product/backend/shared_env_evaluator_candidate.py")):
            member = members[relative]
            original_raw = (source_root / relative).read_bytes()
            need(len(original_raw) == member["bytes"] and hashlib.sha256(original_raw).hexdigest() == member["sha256"], "EXACT_SELECTED_MEMBER_SOURCE_REQUIRED")
            source_tree = ast.parse(original_raw)
            definitions = {node.name: {"line": node.lineno, "signature": ast.unparse(node.args)}
                           for node in source_tree.body if isinstance(node, ast.FunctionDef)}
            inspection["members"][family] = {"member": member, "AST_definitions": definitions,
                "source_imported_or_executed": False}
            declarations[family].update(physical_source_read_in_this_leaf=True,
                current_manifest_member_ref={key: member[key] for key in ("relative_path", "bytes", "sha256")})
        inspection["private_total_not_a_public_export"] = "total" not in members["mas_installed_product/backend/shared_env_evaluator_candidate.py"]["source_export_ids"]
        inspection["new_aggregation"] = {"module": "lifecycle_rules_r1.original_kernel", "symbol": "guarded_cohort_sum",
            "original_export_claimed": False, "affected_owner_adoption_required": True}
    mappings = {}
    for key in FORMULA_IDS:
        if key == "Q01": families = ["NATIVE_QUANTITY", "original_retained_Host_API_conversion_receipt"]
        elif key.startswith("Q") and key not in {"Q11", "Q12", "Q13"}: families = ["KERNEL"]
        elif key in {"Q11", "Q12"}: families = ["DIM"]
        elif key in {"T01", "T02"}: families = ["SCHEDULE", "SCHEDULE_ORIGINAL", "ENV"]
        elif key in {"T03", "T04", "Q13"}: families = ["new_events_extension"]
        elif key in {"E01", "E02", "D01"}: families = ["KERNEL"]
        elif key.startswith("E"): families = ["ENV", "ENV_OWNER", "ENV_LOADER"]
        elif key in {"C03", "C04", "C06"}: families = ["new_nominal_extension"]
        elif key in {"C15", "C16", "C17"}: families = ["MAINT", "PV_HELPER"]
        elif key.startswith("C"): families = ["ECO", "ECO_SUM", "C0"]
        elif key == "D02": families = ["FORMAT"]
        elif key in {"D03", "D05"}: families = ["RANGE"]
        else: families = ["COLOUR"]
        mappings[key] = families
    local = {row["formula_id"]: row for row in formula_dispositions()}
    formulas = []
    for row in specification["formula_register"]:
        copied = dict(row)
        copied.update(actual_source_mapping=mappings[row["formula_id"]], source_execution=local[row["formula_id"]],
                      source_register_is_not_parameter_truth=True)
        formulas.append(copied)
    return {"schema_version": "mas-formula-input-event-register/1.0", "requirement_source_ref": SPEC_PIN,
        "formula_count": 51, "factor_count": 21, "slot_rule_count": 20, "formula_register": formulas,
        "factor_register": specification["factor_register"], "conditional_slot_rules": specification["conditional_slot_rules"],
        "actual_clean_base_functions": code, "selected_external_declarations": declarations,
        "R186_exact_Source_AST_inspection": inspection,
        "shared_gates": specification["shared_gates"], "official_provenance_gaps": specification["official_provenance_gaps"],
        "settled_interpretation": {"Module_D": "separate; absent not_declared/unknown, never zero, never netted; not called optional",
            "review": "source_conversion plus official_environment; one scoped final decision/signature"},
        "formal_search_runtime_enabled": False, "scientific_ready": False, "parameter_defaults": False,
        "current_activation": False, "library_release_or_candidate_admission_created": False}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--spec", required=True)
    parser.add_argument("--runtime", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--locator")
    args = parser.parse_args()
    result = build_register(Path(args.spec), Path(args.runtime), Path(args.locator) if args.locator else None)
    with Path(args.output).open("xb") as stream:
        stream.write((json.dumps(result, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode("utf-8"))


if __name__ == "__main__":
    main()
