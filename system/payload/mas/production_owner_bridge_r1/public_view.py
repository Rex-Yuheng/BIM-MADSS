"""Thin display DTOs; original bytes and complete receipts stay with owners."""
from __future__ import annotations

import copy

from .core import canonical, copy_fields, pin


def _field(field):
    return {**copy_fields(field, ("status", "reason", "required_owning_seam")),
        "view_value_sha256": pin(canonical(field.get("value")))["sha256"],
        "field_refs": [{"field_id": name, "source_ref": copy.deepcopy(row.get("source_ref")),
            "json_pointer": row.get("json_pointer"),
            "permitted_use_refs": [{"source_ref": copy.deepcopy(item.get("source_ref")),
                "json_pointer": item.get("json_pointer")} for item in row.get("permitted_use_refs", [])]}
            for name, row in (field.get("field_bindings") or {}).items()]}


def _result(result):
    out = copy_fields(result, ("status", "reason", "owner_id", "mode_id", "value_lexeme", "unit", "result_ref",
        "original_result_pin", "context_binding", "study_period_years", "module_scope", "option_identity",
        "cost_scope", "source_amount_field", "scientific_ready", "historical_result_refs"))
    if result.get("assessment_context") is not None:
        out["assessment_context_view_sha256"] = pin(canonical(result["assessment_context"]))["sha256"]
    out["owner_read_admission_status"] = (result.get("owner_read_admission") or {}).get("status")
    out["candidate_pool"] = copy.deepcopy(result.get("candidate_pool"))
    out["candidate_value_count"] = len(result.get("candidate_values") or [])
    out["scoped_display_pool"] = copy.deepcopy(result.get("scoped_display_pool"))
    module = result.get("module_D") or {}
    out["module_D"] = copy_fields(module, ("status", "reason", "value", "unit", "included_in_cumulative"))
    return out


def public_observation(value):
    result = copy_fields(value, ("schema_version", "status", "reason", "mode_id", "workflow_path", "fixture_only",
        "context_binding", "project_context", "new_demo_context", "source_binding_status", "failures", "scientific_ready",
        "new_scientific_result_issued", "geometry", "effects"))
    instances = []
    for instance in value.get("component_instances", []):
        row = copy_fields(instance, ("component_id", "display_name", "type_display_name", "component_instance_scope_id",
            "group_id", "group_status", "instance_id", "observed_component_scope_id", "identity_binding",
            "context_binding", "status", "reason", "base_binding", "source_use_refs", "geometry",
            "capture_pin", "owner_result_pin", "owner_qualification", "original_store_persistence",
            "slot_declarations", "slot_declaration_ref", "slot_declaration_reason", "scoped_display_envelope",
            "current_design_id", "preparation_sha256"))
        row["slot_results"] = [{**copy_fields(slot, ("slot_id", "slot_instance_id", "option_identity", "quantity_binding",
            "context_binding", "source_refs", "current_use_status", "scientific_admission_created", "material_dimension_identity")),
            "owner_results": {name: _result(owner) for name, owner in slot.get("owner_results", {}).items()},
            "common_base_fields": {name: _field(field) for name, field in slot.get("common_base_fields", {}).items()},
            "thickness_status": copy_fields(slot.get("thickness_applicability") or {}, ("schema_version", "eligibility"))}
            for slot in instance.get("slot_results", [])]
        instances.append(row)
    result["component_instances"] = instances
    result["full_original_bytes_location"] = "existing_original_owner_and_Store_only"
    result["public_projection_recomputes_performance"] = False
    return result
