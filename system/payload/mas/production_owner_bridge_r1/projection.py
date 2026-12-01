"""Owner-grain observations over exact current published bytes, without math."""
from __future__ import annotations

import copy
import importlib
from pathlib import Path

from .core import (NO_EFFECTS, OBSERVATION_SCHEMA, canonical, copy_fields, document,
    need, pin, read_effects, unavailable, workspace, RUNTIME_RELATIVE)
from .owner_port import NormalOwnerPort, SOURCE_DIAGNOSTIC_FIELDS, source_consumer_use

ENV_OWNER = "environmental_performance_screening_agent"
ECO_OWNER = "economic_performance_screening_agent"
SOC_OWNER = "social_performance_screening_agent"
WALL_SLOTS = {"CORE": "external_wall_core_structure", "EXTF": "external_wall_exterior_finish",
              "INSL": "external_wall_insulation", "INTF": "external_wall_interior_finish"}


def _capture_slot_declarations(capture, prepared, qualification):
    """Represent the original four native bindings; issue no new declaration."""
    observation = capture["observation"]
    selected, bindings = prepared["selected_slots"], observation["slot_bindings"]
    need(len(observation["compound_structure"]["layers"]) == len(bindings) == len(selected) == 4 and
         {row["role"] for row in bindings} == {row["role"] for row in selected} == set(WALL_SLOTS) and
         observation["document"]["unique_id"] == prepared["native_binding"]["document"]["unique_id"] and
         observation["wall"]["unique_id"] == prepared["native_binding"]["wall"]["unique_id"] and
         capture["snapshot_identity"]["snapshot_id"] == prepared["snapshot_id"],
         "ORIGINAL_FOUR_SLOT_USAGE_BINDING_REQUIRED")
    declarations = []
    for row in selected:
        matches = [binding for binding in bindings if binding["role"] == row["role"]]
        need(len(matches) == 1 and row["canonical_slot_id"] == WALL_SLOTS[row["role"]] and
             all(row[key] == matches[0][key] for key in ("canonical_slot_id", "current_slot_instance_id",
                 "native_layer_id", "native_layer_index", "library_identity", "release_binding")) and
             row["native_material_unique_id"] == matches[0]["material"]["unique_id"],
             "ORIGINAL_SLOT_USAGE_NATIVE_IDENTITY_CHANGED")
        declarations.append({"slot_id": row["canonical_slot_id"], "state": "used",
            "slot_instance_id": row["current_slot_instance_id"],
            "native_material_unique_id": row["native_material_unique_id"]})
    reference = {"kind": "original_capture_slot_usage_reference", "representation_only": True,
        "capture_pin": copy.deepcopy(prepared["capture_pin"]),
        "preparation_sha256": prepared["preparation_sha256"], "snapshot_id": prepared["snapshot_id"],
        "wall_unique_id": observation["wall"]["unique_id"], "json_pointer": "/observation/slot_bindings"}
    qualification["slot_declaration_refs"].append(copy.deepcopy(reference))
    return declarations, reference


def _dimension_display_envelope(prepared, owner, transport):
    """G28 source-value display only; never promote a generic scientific pool.

    Validate original per-candidate refs and the complete applicable package.
    Reuse the existing display arithmetic, retaining per-source C/module limits.
    Generic method/module/thickness and ECO/LCC gates remain unchanged.
    """
    # NormalOwnerPort holds these exact files from DEPENDENCY_PINS_R1 through
    # the complete read. Reject a preloaded module from a different origin.
    root = workspace() / RUNTIME_RELATIVE / "mas"
    kernels = {}
    for name, relative in (("env_candidate_ranges_r1.builder", "env_candidate_ranges_r1/builder.py"),
            ("component_display_ranges", "component_display_ranges.py"), ("component_heatmap", "component_heatmap.py")):
        module = importlib.import_module(name)
        need(Path(module.__file__).resolve() == (root / relative).resolve(), "DISPLAY_ENVELOPE_KERNEL_ORIGIN_CHANGED")
        kernels[name] = module
    _range = kernels["env_candidate_ranges_r1.builder"]._range
    aggregate_component_display_range = kernels["component_display_ranges"].aggregate_component_display_range

    overlay = transport["material_dimension_identity"]
    need(overlay.get("schema_version") == "mas-current-design-material-dimension-identity/0.1-source" and
         overlay.get("result_binding_current") is True and
         all(overlay.get(key) == prepared[key] for key in
             ("capture_pin", "preparation_sha256", "current_design_id", "snapshot_id", "base_binding")) and
         overlay.get("current_design_result_sha256") == transport["owner_pin"]["sha256"] and
         overlay.get("wall_unique_id") == prepared["native_binding"]["wall"]["unique_id"],
         "DISPLAY_ENVELOPE_CURRENT_OWNER_JOIN_REQUIRED")
    need(overlay.get("pool_contract") == "applicable_candidates_from_user_selected_local_formal_package_exact_manifest",
         "DISPLAY_ENVELOPE_EXACT_POOL_CONTRACT_REQUIRED")
    pools = [overlay["candidate_ranges_by_role"][row["role"]]["pool"] for row in overlay["slots"]]
    need(pin(canonical(pools))["sha256"] == overlay["candidate_pool_hash"], "DISPLAY_ENVELOPE_POOL_HASH_CHANGED")
    views, component_rows = {}, []
    for selected in prepared["selected_slots"]:
        role, instance = selected["role"], selected["current_slot_instance_id"]
        current = [row for row in overlay["slots"] if row["role"] == role and row["slot_instance_id"] == instance]
        need(len(current) == 1 and current[0]["library_identity"] == selected["library_identity"],
             "DISPLAY_ENVELOPE_CURRENT_SLOT_IDENTITY_CHANGED")
        rows = [row for row in overlay["candidate_dimensions"] if row["role"] == role]
        pool = overlay["candidate_ranges_by_role"][role]["pool"]
        need(pool["slot_instance_id"] == instance and pool["package_member_records"] == rows and
             len({row["member_record_id"] for row in rows}) == len(rows) and all(
             row["slot_instance_id"] == instance and row["canonical_slot_id"] == selected["canonical_slot_id"] and
             row["component_instance_id"] == overlay["wall_unique_id"] and
             row["native_quantity_pin"] == prepared["capture_pin"] and
             row["actual_thickness"]["value_lexeme"] == selected["project_quantity"]["thickness_m_lexeme"]
             for row in rows), "DISPLAY_ENVELOPE_EXACT_PACKAGE_SLOT_MEMBERSHIP_REQUIRED")
        applicable, unknown, source_scopes = [], [], {}
        for candidate in rows:
            if candidate["status"] == "mismatch":
                continue
            accepted = candidate.get("accepted_result")
            if not (candidate["status"] == "match" and candidate["dimension_eligible"] is True and
                    candidate.get("environmental_use_eligible") is True and
                    candidate.get("result_binding_current") is True and type(accepted) is dict):
                unknown.append(candidate["member_record_id"])
                continue
            matches = [row for row in owner["results"] if row["member_record_id"] == candidate["member_record_id"] and
                row["slot_instance_id"] == instance and row["object_sha256"] == accepted["object_sha256"] and
                row["context_sha256"] == accepted["context_sha256"]]
            need(len(matches) == 1, "DISPLAY_ENVELOPE_ORIGINAL_RESULT_JOIN_REQUIRED")
            result = matches[0]
            need(result.get("owner_issued") is True and result["status"] == "available" and
                 result["read_admission"]["status"] == "current_accepted" and result["unit"] == "kgCO2eq" and
                 result["capture_pin"] == prepared["capture_pin"] and result["snapshot_id"] == prepared["snapshot_id"] and
                 result["project_context_id"] == prepared["project_context_id"] and
                 result["reference"] == result["original_result_reference"] == accepted["reference"] and
                 result["reference"]["result_sha256"] == result["original_result_pin"]["sha256"] and
                 result["value_lexeme"] == accepted["value_lexeme"] and
                 result["included_modules"] == accepted["included_modules"],
                 "DISPLAY_ENVELOPE_ACCEPTED_ORIGINAL_RESULT_REQUIRED")
            applicable.append(dict(accepted, member_record_id=candidate["member_record_id"]))
            source_scopes[candidate["member_record_id"]] = {"context_sha256": result["context_sha256"],
                "included_modules": copy.deepcopy(result["included_modules"]),
                "result_reference": copy.deepcopy(result["reference"])}
        known_ids = [row["member_record_id"] for row in rows if row["status"] == "mismatch"]
        need(pool["applicable_member_ids"] == [row["member_record_id"] for row in applicable] and
             pool["unknown_member_ids"] == unknown and
             [row["member_record_id"] for row in pool["known_not_applicable"]] == known_ids,
             "DISPLAY_ENVELOPE_APPLICABILITY_PARTITION_CHANGED")
        original = next(row for row in owner["candidate_ranges"]["slots"] if row["role"] == role)
        scope = original.get("additive_scope") or {}
        # The original producer derives scope.status from availability of ALL
        # formal-package numeric results. R55 excludes known inapplicable
        # members; that numeric status is not the fixed scope declaration.
        # Validate the declaration itself and leave its original status intact.
        need(scope.get("status") in ("complete", "unavailable") and
             scope.get("basis") == "same_new_capture_slot_native_volume_A1A3_B4_selected_C_excluding_D" and
             scope.get("snapshot_id") == prepared["snapshot_id"] and
             scope.get("Module_D_netted") is False and
             str(original.get("study_period_years")) == "50" and original.get("unit") == "kgCO2eq" and
             set(scope.get("required_member_record_ids", [])) == {row["member_record_id"] for row in rows},
             "DISPLAY_ENVELOPE_ORIGINAL_SLOT_SCOPE_REQUIRED")
        selected_rows = [row for row in rows if row["is_current_member"] is True]
        need(len(selected_rows) == 1 and selected_rows[0]["library_identity"] == selected["library_identity"],
             "DISPLAY_ENVELOPE_SELECTED_OPTION_VERSION_CHANGED")
        valid_current = all(current[0].get(key) is True for key in
            ("dimension_eligible", "result_binding_current", "environmental_use_eligible")) and current[0]["status"] == "match"
        current_result = selected_rows[0].get("accepted_result")
        value = current_result["value_lexeme"] if valid_current and type(current_result) is dict else None
        complete = bool(rows) and bool(applicable) and not unknown
        # The producer's bound status also requires a current operand. A
        # rejected current member has none even if its alternative pool is
        # complete; that must not reject independent valid slot envelopes.
        producer_has_current_operand = (type(current_result) is dict and
            current_result.get("value_lexeme") is not None)
        need((overlay["candidate_bound_status_by_role"][role] == "complete") ==
             (complete and producer_has_current_operand),
             "DISPLAY_ENVELOPE_COMPLETE_POOL_STATUS_CHANGED")
        bounds = _range(value, applicable) if complete and value is not None else None
        view = {"status": "available" if bounds else "actual_only" if value is not None else "unavailable",
            "reason_codes": [] if bounds else ["COMPLETE_SCOPED_DISPLAY_POOL_REQUIRED"] if value is not None else
                [current[0].get("reason_code") or "CURRENT_ENV_OWNER_RESULT_UNAVAILABLE"],
            "message": None if bounds else "Current value retained; the applicable candidate range is incomplete." if value is not None else
                current[0].get("reason") or "The owner result for the current material is not bound; the current heatmap is unavailable.",
            "V": value, "L": bounds["low_lexeme"] if bounds else None, "H": bounds["high_lexeme"] if bounds else None,
            "range": bounds, "color": bounds["color"] if bounds else "#8a8a8a",
            "marker": copy.deepcopy(bounds["marker"]) if bounds else None,
            "canonical_slot_id": selected["canonical_slot_id"], "slot_instance_id": instance,
            "option_identity": copy.deepcopy(selected["library_identity"]),
            "material_dimension_identity": copy.deepcopy(current[0]),
            "current_result_ref": copy.deepcopy(current_result["reference"]) if value is not None else None,
            "candidate_pool": {"status": "complete_verified_scoped_display_pool" if complete else "unavailable",
                "pool_hash": overlay["candidate_pool_hash"], "source_pool": copy.deepcopy(pool)},
            "source_scopes_by_member": source_scopes,
            "original_additive_scope": copy.deepcopy(scope),
            "source_method_binding_current": copy.deepcopy((original.get("context") or {}).get("source_method_binding")),
            "Module_D_netted": False}
        views[role] = view
        component_rows.append({"role": role, "slot_instance_id": instance,
            "status": "accepted_original_result" if value is not None else "unavailable",
            "unit": "kgCO2eq", "value_lexeme": value,
            "reference": copy.deepcopy(current_result["reference"]) if value is not None else {},
            "candidate_range": {"status": bounds["status"], "range": bounds} if bounds else {"status": "unavailable"},
            "candidate_package": copy.deepcopy(pool)})
    scope = owner["candidate_ranges"]["component"].get("additive_scope") or {}
    need(scope.get("status") in ("complete", "unavailable") and
         scope.get("basis") == "complete_four_slot_new_capture_display_aggregate_A1A3_B4_selected_C_excluding_D" and
         scope.get("snapshot_id") == prepared["snapshot_id"] and
         scope.get("Module_D_netted") is False and set(scope.get("required_slot_roles", [])) == set(WALL_SLOTS),
         "DISPLAY_ENVELOPE_ORIGINAL_COMPONENT_ADDITIVE_SCOPE_REQUIRED")
    aggregate = aggregate_component_display_range(component_id="external_wall", component_instance_id=overlay["wall_unique_id"],
        required_slot_ids=[row["slot_instance_id"] for row in component_rows], slot_rows=component_rows)
    complete = aggregate["current_values_complete"] and aggregate["candidate_bounds_complete"]
    component_range = _range(aggregate["V"], [{"member_record_id": "DISPLAY_LOWER", "value_lexeme": aggregate["L"]},
        {"member_record_id": "DISPLAY_UPPER", "value_lexeme": aggregate["H"]}]) if complete else None
    return {"schema_version": "mas-qualified-source-value-display-envelope/0.1-source", "status": "available",
        "representation_only": True, "assessment_kind": "existing_source_value_display_envelope_not_generic_scientific_comparison",
        "capture_pin": copy.deepcopy(prepared["capture_pin"]), "preparation_sha256": prepared["preparation_sha256"],
        "owner_result_pin": copy.deepcopy(transport["owner_pin"]), "snapshot_id": prepared["snapshot_id"],
        "current_design_id": prepared["current_design_id"], "wall_unique_id": overlay["wall_unique_id"],
        "base_binding": copy.deepcopy(prepared["base_binding"]),
        "study_period_years": "50",
        "candidate_pool_hash": overlay["candidate_pool_hash"], "slots": views, "component": aggregate,
        "component_view": {"status": "available" if complete else "actual_only" if aggregate["current_values_complete"] else "unavailable",
            "V": aggregate["V"], "L": aggregate["L"], "H": aggregate["H"], "range": component_range,
            "color": component_range["color"] if component_range else "#8a8a8a",
            "marker": copy.deepcopy(component_range["marker"]) if component_range else None,
            "reason_codes": [] if complete else list(dict.fromkeys(code for view in views.values() for code in view["reason_codes"])),
            "message": None if complete else "The registered material specification does not match the Revit dimensions. Choose a material with matching dimensions." if any(
                "MATERIAL_REGISTERED_DIMENSION_MISMATCH" in view["reason_codes"] for view in views.values()) else
                "Current whole-wall results or their complete applicable scope are incomplete. Historical values cannot fill these gaps."},
        "additive_scope": copy.deepcopy(scope),
        "display_scope_status_basis": "original_scope_status_is_full_formal_package_numeric_completeness; display_bounds_use_only_current_qualified_applicable_pool",
        "scientific_comparability_granted": False,
        "generic_method_and_module_gates_unchanged": True, "new_result_issued": False,
        "contract_ref": {"relative_path": ".bounded/g28_new_mas_actual_adoption_r1/transport/docs/framework/path_runtime_contract.json",
            "bytes": 27653, "sha256": "37c13ca8379152eb3496c40f589755a6c5c46526c9e3d53227ab3e41baca57ad",
            "json_pointer": "/path_a_quick_feedback/visualization/current_component_display_sum"}}


def _empty_qualification():
    return {"fixture_only": False, **{name: [] for name in ("result_refs", "pool_refs",
        "combination_refs", "additive_scope_refs", "service_boundary_refs", "shared_service_scope_refs",
        "slot_declaration_refs", "source_refs")}, "qualification_created": False}


def _original(transport, name):
    text = transport.get(name + "_raw_utf8")
    need(type(text) is str and pin(text.encode("utf-8")) == transport.get(name + "_pin"),
         "OWNER_BRIDGE_ORIGINAL_" + name.upper() + "_PIN_MISMATCH")
    return document(text.encode("utf-8"))


def _context(prepared, *, assessment_sha=None):
    scope = prepared["owner_scope"]
    project = document(prepared["project_scope_raw_utf8"].encode("utf-8"))
    return {"project_id": project.get("project_id"), "case_id": scope["case_id"],
        "mode_session_id": scope["mode_session_id"], "project_context_id": prepared["project_context_id"],
        "project_snapshot_sha256": prepared["project_scope_pin"]["sha256"],
        "project_snapshot_kind": "per_component_owner_project_scope",
        "bim_snapshot_sha256": prepared["snapshot_identity"]["observation_payload_sha256"],
        "bim_snapshot_kind": "bound_wall_native_observation_not_full_model",
        "snapshot_id": prepared["snapshot_id"], "scenario_id": prepared["project_context_id"],
        "assessment_context_sha256": assessment_sha,
        "project_context_revision_id": None, "project_context_revision_sha256": None,
        "project_context_revision_status": "not_bound_in_current_owner_transport"}


def _env_result(row, selected, prepared, scientific_context, qualification):
    need(row.get("owner_issued") is True and row.get("status") == "available"
         and row.get("read_admission", {}).get("status") == "current_accepted"
         and row.get("snapshot_id") == prepared["snapshot_id"]
         and row.get("project_context_id") == prepared["project_context_id"]
         and row.get("capture_pin") == prepared["capture_pin"], "OWNER_BRIDGE_ENV_ACCEPTANCE_OR_CONTEXT_MISMATCH")
    ref = row.get("reference")
    need(type(ref) is dict and ref.get("mode_id") == prepared["owner_scope"]["mode_id"]
         and row.get("original_result_reference") == ref and ref.get("result_sha256") == row["original_result_pin"]["sha256"],
         "OWNER_BRIDGE_ENV_ORIGINAL_REFERENCE_MISMATCH")
    native = prepared["native_binding"]
    slot = next((value for value in prepared["selected_slots"] if value["current_slot_instance_id"] == row["slot_instance_id"]), None)
    need(slot is not None and row.get("quantity_basis", {}).get("document_id") == native["document"]["unique_id"] and
         row.get("quantity_basis", {}).get("element_id") == native["wall"]["unique_id"] and
         row.get("quantity_basis", {}).get("material_id") == slot["native_material_unique_id"],
         "OWNER_BRIDGE_ENV_NATIVE_QUANTITY_IDENTITY_MISMATCH")
    qualification["result_refs"].append(copy.deepcopy(ref))
    return {"status": "available", "reason": None, "owner_id": ENV_OWNER, "mode_id": ref["mode_id"],
        "value_lexeme": row["value_lexeme"], "unit": row["unit"], "result_ref": copy.deepcopy(ref),
        "original_result_pin": copy.deepcopy(row["original_result_pin"]),
        "context_binding": _context(prepared, assessment_sha=row["context_sha256"]),
        "assessment_context": copy.deepcopy(scientific_context), "study_period_years": "50",
        "method_binding": copy.deepcopy((scientific_context or {}).get("source_method_binding")),
        "module_scope": copy.deepcopy(row["included_modules"]), "module_D": copy.deepcopy(row.get("module_D")),
        "quantity_basis": copy.deepcopy(row["quantity_basis"]), "owner_read_admission": copy.deepcopy(row["read_admission"]),
        "option_identity": copy.deepcopy(selected), "fixture_only": False, "thickness_eligible": True,
        "candidate_pool": {"status": "unavailable", "pool_ref": None,
            "reason": "NO_EXACT_OWNER_QUALIFIED_GENERIC_CANDIDATE_POOL"}, "candidate_values": [],
        "new_result_issued": False, "scientific_ready": False}


def _eco_scope(eco, prepared, slot, qualification):
    if eco is None:
        return unavailable("CURRENT_ECO_OWNER_RESULT_NOT_READ", unit="EUR", owner_id=ECO_OWNER)
    value, source_ref = eco
    need(value.get("wall_unique_id") == prepared["native_binding"]["wall"]["unique_id"],
         "OWNER_BRIDGE_ECO_CAPTURE_CONTEXT_OR_BASE_CHANGED")
    overlay = value.get("current_design_qualification") or {}
    if (value.get("stale") is not False or value.get("status") == "unavailable" or
            overlay.get("eligibility", {}).get("installed_cost_eligible") is not True):
        return unavailable(value.get("reason") or overlay.get("reason") or "CURRENT_ECO_SCOPE_UNAVAILABLE",
                           unit="EUR", owner_id=ECO_OWNER, source_ref=source_ref)
    need(value.get("capture_pin") == prepared["capture_pin"] and
         value.get("preparation_sha256") == prepared["preparation_sha256"] and
         value.get("snapshot_id") == prepared["snapshot_id"] and
         value.get("project_context_id") == prepared["project_context_id"] and
         value.get("base_binding") == prepared["base_binding"], "OWNER_BRIDGE_ECO_CAPTURE_CONTEXT_OR_BASE_CHANGED")
    stored = value.get("persistence") or {}
    raw_text = stored.get("original_result_raw_utf8")
    need(stored.get("status") in ("saved", "restored") and type(raw_text) is str and
         pin(raw_text.encode("utf-8")) == {"bytes": stored.get("stored_bytes"), "sha256": stored.get("result_sha256")}
         and stored.get("fixture_only") is False, "OWNER_BRIDGE_CURRENT_ECO_ORIGINAL_STORE_INTEGRITY")
    # Stored bytes include the original wall identity; no first-wall freeze is
    # reused for another instance and no SQLite constructor is ever opened.
    original = document(raw_text.encode("utf-8"))
    need(original.get("wall_unique_id") == value["wall_unique_id"] and
         original.get("preparation_sha256") == prepared["preparation_sha256"],
         "OWNER_BRIDGE_CURRENT_ECO_ORIGINAL_WALL_MISMATCH")
    expected_store = document(prepared["project_scope_raw_utf8"].encode("utf-8"))["store"]
    store_identity = stored.get("owner_store_identity") or {}
    need(all(store_identity.get(key) == expected_store[key] for key in ("database_path", "device", "inode")) and
         store_identity.get("owner_scope") == prepared["owner_scope"] and original.get("owner_scope") == prepared["owner_scope"],
         "OWNER_BRIDGE_CURRENT_ECO_SAME_ORIGINAL_STORE_REQUIRED")
    scope = value["eco"]["scope_results"]["initial_installation"]
    rows = [row for row in scope.get("lines", []) if
            row.get("material_identity", {}).get("slot_instance_id") == slot["current_slot_instance_id"]]
    if len(rows) != 1:
        return unavailable(scope.get("reason") or "EXACT_INITIAL_INSTALLED_SLOT_COST_NOT_AVAILABLE",
                           unit="EUR", owner_id=ECO_OWNER, source_ref=source_ref)
    line = rows[0]
    need(line.get("source_amount_field") == "Mittel" and
         line.get("material_identity", {}).get("permanent_material_id") == slot["member_record_id"] and
         line.get("material_identity", {}).get("material_id") == slot["native_material_unique_id"],
         "OWNER_BRIDGE_MITTEL_OR_MATERIAL_IDENTITY_MISMATCH")
    ref = {"result_id": stored["result_id"], "result_sha256": stored["result_sha256"],
        "mode_id": value["mode_id"], "json_pointer": "/eco/scope_results/initial_installation/lines/" +
            str(scope["lines"].index(line)) + "/amount_lexeme", "source_ref": source_ref}
    qualification["result_refs"].append(copy.deepcopy(ref))
    return {"status": "available", "reason": None, "owner_id": ECO_OWNER, "mode_id": value["mode_id"],
        "value_lexeme": line["amount_lexeme"], "unit": "EUR", "result_ref": ref,
        "context_binding": _context(prepared), "assessment_context": copy.deepcopy(value.get("owning_use")),
        "study_period_years": "50", "module_scope": {"operation": "initial_installation", "event_year": line["event_year"]},
        "option_identity": copy.deepcopy(slot["library_identity"]), "fixture_only": False,
        "cost_scope": "initial_installed_slot_service_only_not_scoped_lcc",
        "service_boundary_binding": None, "candidate_pool": {"status": "unavailable", "pool_ref": None,
            "reason": "NO_QUALIFIED_COST_CANDIDATE_POOL_AND_MATCHED_SERVICE_BOUNDARY"}, "candidate_values": [],
        "native_quantity": copy.deepcopy(line["native_quantity"]),
        "source_amount_field": "Mittel", "shared_service_event_ids": [], "source_line": copy.deepcopy(line),
        "scientific_ready": False}


def _purpose_unavailable(purpose, prepared, reason):
    return {**unavailable(reason), "consumer_use": source_consumer_use(purpose, prepared.get("project_context_id")),
        "fields": {field: {"status": "unavailable", "value": None, "reason": reason, "field_bindings": {}}
                   for field in SOURCE_DIAGNOSTIC_FIELDS[purpose]}}


def _source_diagnostics(purpose, view, prepared):
    expected = source_consumer_use(purpose, prepared.get("project_context_id"))
    accepted = (view.get("status") == "accepted_scoped_source_read" and view.get("fixture_only") is False
        and view.get("consumer_use") == expected and view.get("base_binding") == prepared["base_binding"])
    reason = None if accepted else view.get("reason") or "CURRENT_COMMON_BASE_CONSUMER_USE_NOT_BOUND:" + purpose
    fields = (copy.deepcopy(view.get("fields", {})) if accepted else
              _purpose_unavailable(purpose, prepared, reason)["fields"])
    return {"schema_version": "mas-common-base-owner-source-diagnostics/0.2-source",
        "status": "source_diagnostics_observed" if accepted else "unavailable", "reason": reason,
        "purpose": purpose, "mode_id": prepared["owner_scope"]["mode_id"],
        "consumer_use": expected, "context_binding": _context(prepared),
        "base_binding": copy.deepcopy(view.get("base_binding")) if accepted else None,
        "object_identity": copy.deepcopy(view.get("object_identity")) if accepted else None,
        "database_version": view.get("database_version") if accepted else None,
        "fields": fields, "source_review_refs": copy.deepcopy(view.get("source_review_refs", [])) if accepted else [],
        "use_refs": copy.deepcopy(view.get("use_refs", {})) if accepted else {},
        "relevance_status": "not_assessed_by_source_collection" if purpose == "SOC" else "not_a_social_relevance_claim",
        "score": None, "new_decision_issued": False, "calculation_use_admission_created": False,
        "scientific_ready": False}


def _field_source_refs(fields):
    refs = []
    for field in fields.values():
        if field.get("source_ref"):
            refs.append(copy.deepcopy(field["source_ref"]))
        bindings = field.get("field_bindings") or {}
        for binding in bindings.values() if type(bindings) is dict else bindings:
            if binding.get("source_ref"):
                refs.append(copy.deepcopy(binding["source_ref"]))
            for kind in ("permitted_use_refs", "applicability_limit_refs"):
                refs.extend(copy.deepcopy(row["source_ref"]) for row in binding.get(kind, []) if row.get("source_ref"))
    return refs


def _wall(row, project, eco, qualification, base_views, purpose_views=None):
    transport = row["transport"]
    need(transport.get("schema_version") == "mas-current-design-read-transport/0.1-source", "OWNER_BRIDGE_WALL_TRANSPORT_SCHEMA")
    read_effects(transport.get("effects"))
    capture = _original(transport, "capture")
    prepared = transport["preparation"]
    need(prepared.get("fixture_only") is False and prepared["capture_pin"] == transport["capture_pin"],
         "OWNER_BRIDGE_PREPARED_CAPTURE_PIN_MISMATCH")
    native = prepared["native_binding"]
    need(native["wall"]["unique_id"] == row["wall_unique_id"] == capture["observation"]["wall"]["unique_id"]
         and prepared["owner_scope"] == row["owner_scope"], "OWNER_BRIDGE_NATIVE_COMPONENT_IDENTITY_MISMATCH")
    context_current = project.get("context_id") == prepared["project_context_id"] and project.get("context") == prepared["project_context"]
    overlay = transport.get("current_design_qualification") or {}
    eligible = context_current and overlay.get("eligibility", {}).get("independent_env_eligible") is True
    reason = (None if eligible else "CURRENT_PROJECT_CONTEXT_CHANGED" if not context_current else
              overlay.get("reason") or "CURRENT_OWNER_SCIENTIFIC_USE_NOT_QUALIFIED")
    owner = _original(transport, "owner") if transport.get("owner_raw_utf8") else {"results": []}
    if owner.get("results"):
        need(owner.get("fixture_only") is False and owner.get("capture_pin") == transport["capture_pin"]
             and owner.get("preparation_sha256") == prepared["preparation_sha256"] and
             owner.get("base_binding") == prepared["base_binding"], "OWNER_BRIDGE_OWNER_CAPTURE_BASE_JOIN_MISMATCH")
    try:
        declarations, declaration_ref = _capture_slot_declarations(capture, prepared, qualification)
        declaration_reason = None
    except Exception as error:
        declarations, declaration_ref = [], None
        declaration_reason = getattr(error, "code", str(error))
    try:
        need(bool(declarations), "DISPLAY_ENVELOPE_EXACT_SLOT_USAGE_REQUIRED")
        display_envelope = _dimension_display_envelope(prepared, owner, transport)
        display_envelope["slot_declaration_ref"] = copy.deepcopy(declaration_ref)
    except Exception as error:
        display_envelope = {"schema_version": "mas-qualified-source-value-display-envelope/0.1-source",
            "status": "unavailable", "reason": getattr(error, "code", str(error)),
            "representation_only": True, "scientific_comparability_granted": False, "new_result_issued": False}
    ranges = {value["slot_instance_id"]: value for value in (owner.get("candidate_ranges") or {}).get("slots", [])}
    dimension_overlay = transport.get("material_dimension_identity") or {}
    dimension_rows = {value["slot_instance_id"]: value for value in dimension_overlay.get("slots", [])}
    thickness_rows = (transport.get("material_thickness_applicability") or {}).get("slots", [])
    affected_slots = {value["slot_instance_id"] for value in thickness_rows if
        ((value.get("decision") or {}).get("material_specification", {}).get("status") in {"mismatch", "evidence_missing", "unknown"} or
         (value.get("decision") or {}).get("environmental", {}).get("status") in {"mismatch", "evidence_missing", "unknown"})}
    # The current dimension Owner can report an unknown slot while the older
    # thickness diagnostic remains unassessed. Preserve other individually
    # qualified slots; the unknown slot still fails dimension_current below.
    affected_slots.update(slot_id for slot_id, value in dimension_rows.items()
                          if value.get("status") in {"mismatch", "evidence_missing", "unknown"})
    slots = []
    for selected in prepared["selected_slots"]:
        identity = selected["library_identity"]
        need(identity.get("mode_id") == row["owner_scope"]["mode_id"], "OWNER_BRIDGE_SELECTED_MEMBER_MODE_MISMATCH")
        slot_id = selected["current_slot_instance_id"]
        existing = ranges.get(slot_id, {})
        dimension = dimension_rows.get(slot_id)
        dimension_current = (dimension_overlay.get("result_binding_current") is True and type(dimension) is dict
            and dimension.get("status") == "match" and dimension.get("dimension_eligible") is True
            and dimension.get("result_binding_current") is True
            and dimension.get("library_identity") == identity)
        dimension_reason = (dimension or {}).get("reason_code") or "CURRENT_MATERIAL_DIMENSION_BINDING_UNAVAILABLE"
        matches = [value for value in owner["results"] if value.get("slot_instance_id") == slot_id and
                   value.get("member_record_id") == selected["member_record_id"] and value.get("is_current_member") is True]
        env = unavailable(reason or "CURRENT_ENV_RESULT_NOT_AVAILABLE", unit="kgCO2eq", owner_id=ENV_OWNER,
            historical_result_refs=[copy.deepcopy(value.get("reference")) for value in matches])
        slot_eligible = context_current and (eligible or (bool(affected_slots) and slot_id not in affected_slots and
            overlay.get("existing_ENV_result_retained") is True))
        slot_eligible = slot_eligible and dimension_current
        if not dimension_current:
            env = unavailable(dimension_reason, unit="kgCO2eq", owner_id=ENV_OWNER)
        if slot_eligible and len(matches) == 1:
            try:
                env = _env_result(matches[0], identity, prepared, existing.get("context"), qualification)
                candidates = []
                for value in owner["results"]:
                    if value.get("slot_instance_id") != slot_id:
                        continue
                    option = {**identity, "permanent_object_id": value["member_record_id"], "option_version": None}
                    # A missing candidate version never inherits the current version.
                    view = base_views.get(value["member_record_id"], {})
                    if view.get("object_identity"):
                        option = copy.deepcopy(view["object_identity"])
                    try:
                        candidates.append(_env_result(value, option, prepared, existing.get("context"), qualification))
                    except Exception as error:
                        env.setdefault("candidate_failures", []).append({"member_record_id": value["member_record_id"],
                            "reason": getattr(error, "code", str(error))})
                allowed = {value["member_record_id"] for value in dimension_overlay.get("candidate_dimensions", [])
                    if value.get("role") == selected["role"] and value.get("dimension_eligible") is True}
                env["candidate_values"] = [value for value in candidates if
                    value.get("option_identity", {}).get("permanent_object_id") in allowed]
                if dimension_overlay.get("candidate_bound_status_by_role", {}).get(selected["role"]) != "complete":
                    env["candidate_pool"] = {"status": "unavailable", "pool_ref": None,
                        "reason": "COMPLETE_DIMENSION_ELIGIBLE_CANDIDATE_PACKAGE_REQUIRED"}
                scoped = display_envelope.get("slots", {}).get(selected["role"])
                if scoped is not None:
                    env["scoped_display_pool"] = copy.deepcopy(scoped)
                    env["candidate_pool"]["reason"] = (
                        "GENERIC_SCIENTIFIC_POOL_NOT_ESTABLISHED_SCOPED_DISPLAY_POOL_AVAILABLE"
                        if scoped["candidate_pool"]["status"] == "complete_verified_scoped_display_pool" else
                        "COMPLETE_DIMENSION_ELIGIBLE_CANDIDATE_PACKAGE_REQUIRED")
            except Exception as error:
                env = unavailable(getattr(error, "code", str(error)), unit="kgCO2eq", owner_id=ENV_OWNER)
        try:
            cost = (_eco_scope(eco, prepared, selected, qualification) if context_current and dimension_current else
                unavailable(dimension_reason if context_current else "CURRENT_PROJECT_CONTEXT_CHANGED", unit="EUR"))
        except Exception as error:
            cost = unavailable(getattr(error, "code", str(error)), unit="EUR", owner_id=ECO_OWNER)
        base = base_views.get(selected["member_record_id"], unavailable("EXACT_COMMON_BASE_MEMBER_UNAVAILABLE"))
        fields = copy.deepcopy(base.get("fields", {}))
        owned_views = {purpose: (purpose_views or {}).get(purpose, {}).get(selected["member_record_id"],
            _purpose_unavailable(purpose, prepared, "CURRENT_COMMON_BASE_CONSUMER_USE_NOT_BOUND:" + purpose))
            for purpose in SOURCE_DIAGNOSTIC_FIELDS}
        diagnostics = {purpose: _source_diagnostics(purpose, view, prepared) for purpose, view in owned_views.items()}
        for field, purpose in (("initial_installed_service_cost", "ECO"), ("social", "SOC")):
            fields[field] = copy.deepcopy(diagnostics[purpose]["fields"][field])
        qualification["source_refs"].extend(_field_source_refs(base.get("fields", {})))
        for diagnostic in diagnostics.values():
            qualification["source_refs"].extend(_field_source_refs(diagnostic["fields"]))
            qualification["source_refs"].extend(copy.deepcopy(diagnostic["source_review_refs"]))
        diagnostics["CONSTRAINT"]["original_owner_decisions"] = {
            "current_design_qualification": copy.deepcopy(overlay),
            "slot_thickness_applicability": copy.deepcopy(next((value.get("decision") for value in thickness_rows
                if value.get("slot_instance_id") == slot_id), None)),
            "owner_result_pin": copy.deepcopy(transport.get("owner_pin"))}
        thickness = next((value.get("decision") for value in thickness_rows if value.get("slot_instance_id") == slot_id), None)
        slots.append({"slot_id": selected["canonical_slot_id"], "slot_instance_id": slot_id,
            "option_identity": copy.deepcopy(identity), "quantity_binding": copy.deepcopy(selected["project_quantity"]),
            "context_binding": copy.deepcopy(env.get("context_binding") or _context(prepared)),
            "owner_results": {"ENV": env, "ECO": cost, "SOC": unavailable("NO_SCOPED_SOC_OWNER_ASSESSMENT", owner_id=SOC_OWNER)},
            "common_base_fields": copy.deepcopy(fields), "base_binding": copy.deepcopy(base.get("base_binding")),
            "common_base_sources_by_purpose": {"ENV": copy.deepcopy(base), **copy.deepcopy(owned_views)},
            "economic_source_binding": copy.deepcopy(diagnostics["ECO"]),
            "constraint_source_binding": copy.deepcopy(diagnostics["CONSTRAINT"]),
            "data_quality_source_binding": copy.deepcopy(diagnostics["DATA_QUALITY"]),
            "source_refs": [copy.deepcopy(selected["release_binding"]), *copy.deepcopy(prepared.get("base_use_refs", []))],
            "social_source_binding": copy.deepcopy(diagnostics["SOC"]),
            "thickness_applicability": copy.deepcopy(thickness),
            "material_dimension_identity": copy.deepcopy(dimension),
            "owning_instance_thickness_qualification": copy.deepcopy(overlay),
            "existing_owner_display": copy.deepcopy(existing) if eligible else unavailable(reason),
            "current_use_status": "accepted_existing_unaffected_slot_only" if slot_eligible and not eligible else
                "accepted_current_slot" if slot_eligible else "unavailable",
            "scientific_admission_created": False})
    if display_envelope.get("status") == "available":
        try:
            need(context_current, "DISPLAY_ENVELOPE_CURRENT_PROJECT_CONTEXT_REQUIRED")
            for view in display_envelope["slots"].values():
                if view["V"] is None:
                    continue
                matches = [slot for slot in slots if slot["slot_instance_id"] == view["slot_instance_id"]]
                need(len(matches) == 1 and matches[0]["owner_results"]["ENV"].get("status") == "available" and
                     matches[0]["owner_results"]["ENV"].get("result_ref") == view["current_result_ref"],
                     "DISPLAY_ENVELOPE_CURRENT_ENV_OWNER_QUALIFICATION_REQUIRED")
        except Exception as error:
            display_envelope = {"schema_version": "mas-qualified-source-value-display-envelope/0.1-source",
                "status": "unavailable", "reason": getattr(error, "code", str(error)),
                "representation_only": True, "scientific_comparability_granted": False, "new_result_issued": False}
    observation = capture["observation"]
    model_scope = native.get("model_scope") or {}
    identity = {"document_id": native["document"]["unique_id"], "element_unique_id": native["wall"]["unique_id"],
        "element_type_id": native["wall_type"]["unique_id"],
        "design_option_id": (model_scope.get("design_option") or {}).get("unique_id"),
        "design_variant_id": None, "version_id": native["wall"].get("version_guid"),
        "native_model_scope": copy.deepcopy(model_scope)}
    return {"component_id": native["native_association"]["component_scope_kind"],
        "display_name": native["wall"].get("name"), "type_display_name": native["wall_type"].get("name"),
        "component_instance_scope_id": row["component_id"], "group_id": None,
        "group_status": "OBSERVED_COMPONENT_NOT_A_FROZEN_PROJECT_GROUP", "instance_id": row["wall_unique_id"],
        "observed_component_scope_id": row["observed_component_scope_id"], "identity_binding": identity,
        "context_binding": _context(prepared), "status": "observed" if eligible else "unavailable", "reason": reason,
        "slot_results": slots, "slot_declarations": declarations, "slot_declaration_ref": declaration_ref,
        "slot_declaration_reason": declaration_reason, "scoped_display_envelope": display_envelope,
        "current_design_id": prepared["current_design_id"], "preparation_sha256": prepared["preparation_sha256"],
        "base_binding": copy.deepcopy(prepared["base_binding"]), "source_use_refs": copy.deepcopy(prepared["base_use_refs"]),
        "shared_replacement_schedule": copy.deepcopy(prepared["shared_replacement_schedule"]),
        "combination_binding": unavailable("NO_EXACT_QUALIFIED_GENERIC_LEGAL_COMPOSITION_SET"),
        "additive_scope": {name: unavailable("NO_QUALIFIED_GENERIC_ADDITIVE_SCOPE") for name in ("ENV", "ECO")},
        "shared_events": [], "shared_services_binding": unavailable("NO_QUALIFIED_GENERIC_SHARED_SERVICE_CLOSURE"),
        "geometry": {"status": "observed", "document_id": identity["document_id"], "snapshot_id": prepared["snapshot_id"],
            "capture_pin": copy.deepcopy(transport["capture_pin"]), "full_model_snapshot": False,
            "scope": "observed_component_only", "coordinate_frame": (observation.get("geometry") or {}).get("coordinate_frame"),
            **copy_fields(observation.get("whole_wall_geometry") or {}, ("unit", "triangles", "api_origin"))},
        "owner_qualification": copy.deepcopy(overlay), "capture_pin": copy.deepcopy(transport["capture_pin"]),
        "owner_result_pin": copy.deepcopy(transport["owner_pin"]),
        "original_store_persistence": copy_fields((eco or ({}, None))[0].get("persistence") or {},
            ("status", "reason", "result_id", "result_sha256", "stored_bytes", "owner_store_identity", "persistence_qualification_ref")),
        "existing_owner_component_display": copy.deepcopy((owner.get("candidate_ranges") or {}).get("component")) if eligible else None}


def _read_with_port(port, *, fields=("identity", "physical", "environment", "service_life")):
    project = port.project_context()
    collection = port.collection()
    qualification = _empty_qualification()
    instances, failures, base_views, purpose_views = [], [], {}, {}
    from normal_entry_pool_bridge_r1 import protected_admission_replay
    # Reuse facts only across synchronous member reads, before Owner HTTP.
    with protected_admission_replay():
        for row in collection["walls"]:
            prepared = row["transport"].get("preparation") or {}
            try:
                owner = _original(row["transport"], "owner") if row["transport"].get("owner_raw_utf8") else {"results": []}
            except Exception:
                # The bad original is refused at its instance join below. It must
                # not stop source reads or original values for other instances.
                owner = {"results": []}
            needed_members = [selected["member_record_id"] for selected in prepared.get("selected_slots", [])]
            needed_members.extend(value["member_record_id"] for value in owner.get("results", []))
            for member in dict.fromkeys(needed_members):
                if member in base_views:
                    continue
                try:
                    base_views[member] = port.base_member(member, list(fields), prepared=prepared, reader_purpose="ENV")
                except Exception as error:
                    base_views[member] = unavailable(getattr(error, "code", str(error)))
    for row in collection["walls"]:
        prepared = row["transport"].get("preparation") or {}
        scoped = purpose_views.setdefault(row["wall_unique_id"], {})
        with protected_admission_replay():
            for purpose, demanded_fields in SOURCE_DIAGNOSTIC_FIELDS.items():
                scoped[purpose] = {}
                for selected in prepared.get("selected_slots", []):
                    member = selected["member_record_id"]
                    if member in scoped[purpose]:
                        continue
                    try:
                        scoped[purpose][member] = port.base_member(member, list(demanded_fields),
                            prepared=prepared, reader_purpose=purpose)
                    except Exception as error:
                        scoped[purpose][member] = _purpose_unavailable(purpose, prepared, getattr(error, "code", str(error)))
        try:
            eco = port.eco(row["wall_unique_id"])
        except Exception as error:
            eco = None
            failures.append({"instance_id": row["wall_unique_id"], "domain": "ECO", "reason": getattr(error, "code", str(error))})
        try:
            instances.append(_wall(row, project, eco, qualification, base_views, purpose_views[row["wall_unique_id"]]))
        except Exception as error:
            failures.append({"instance_id": row["wall_unique_id"], "domain": "owner_join", "reason": getattr(error, "code", str(error))})
            instances.append({"component_id": "external_wall", "instance_id": row["wall_unique_id"],
                "status": "unavailable", "reason": getattr(error, "code", str(error)), "slot_results": [],
                "observed_component_scope_id": row.get("observed_component_scope_id"), "identity_binding": {}, "group_id": None})
    activation = port.activation()
    observation = {"schema_version": OBSERVATION_SCHEMA, "status": "partial" if failures else collection["status"],
        "mode_id": port.mode_id, "workflow_path": port.workflow_path, "fixture_only": False,
        "context_binding": {"project_context_id": project.get("context_id"), "scenario_id": project.get("context_id"),
            "project_id": next((row["context_binding"].get("project_id") for row in instances if row.get("context_binding")), None),
            "case_id": None, "project_snapshot_sha256": None, "bim_snapshot_sha256": None,
            "assessment_context_sha256": None, "project_context_revision_id": None,
            "project_context_revision_sha256": None}, "project_context": project,
        "new_demo_context": port.demo_context(),
        "component_instances": instances, "source_binding_status": activation, "failures": failures,
        "common_base_views": base_views, "common_base_purpose_views": purpose_views,
        "scientific_ready": False, "new_scientific_result_issued": False,
        "geometry": {"complete_model_available": False, "full_model_snapshot": False,
            "scope": "observed_components_only", "reason": "NO_COMPLETE_MODEL_NATIVE_SNAPSHOT"},
        "effects": dict(NO_EFFECTS), "Owner_calls": copy.deepcopy(port.calls)}
    return observation, qualification


def read_observation(*, mode_id="material_mode", workflow_path="path_a", wall_unique_id=None):
    """Public normal GET input seam; callers cannot supply result/qualification."""
    port = NormalOwnerPort(mode_id=mode_id, workflow_path=workflow_path, wall_unique_id=wall_unique_id)
    try:
        observation, qualification = _read_with_port(port)
        port.finish()
        return {"observation": observation, "qualification_dependencies": qualification,
                "source_binding_status": observation["source_binding_status"], "effects": dict(NO_EFFECTS)}
    except Exception as error:
        try:
            port.finish()
        except Exception:
            pass
        return {"observation": {"schema_version": OBSERVATION_SCHEMA, "mode_id": mode_id,
            "workflow_path": workflow_path, "fixture_only": False, "status": "unavailable",
            "reason": getattr(error, "code", str(error)), "component_instances": [], "scientific_ready": False},
            "qualification_dependencies": _empty_qualification(), "source_binding_status":
                {"status": "unavailable", "production_bridge_bound": False}, "effects": dict(NO_EFFECTS)}
