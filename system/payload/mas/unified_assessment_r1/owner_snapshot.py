"""Mode-free projection of original published captures and saved Owner results.

Only the existing serial Owner calls scope construction after capture/freeze
acceptance. HTTP reads consume that publication and never create a scope.
"""
import copy
import hashlib
import json

from .catalogue.canonical_identity import validate_active_payload, validate_identity
from .unified_assessment import project_assessment
from assessment_bounds_r1.assessment_bounds import _need, _number


def _pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def _original(transport, name):
    text = transport.get(name + "_raw_utf8")
    _need(type(text) is str and _pin(text.encode("utf-8")) == transport.get(name + "_pin"), "ASSESSMENT_ORIGINAL_" + name.upper() + "_PIN_REQUIRED")
    return json.loads(text)


def construct_assessment_scope(accepted_preparations, catalogue, *, selected_scope=None):
    """Validate the exact new scope retained by original capture/freeze acceptance.

    This neither creates a session nor promotes a predecessor publication. The
    accepted capture/freeze input must already contain the explicit scope.
    """
    accepted_preparations = [row for row in accepted_preparations if row.get("assessment_scope") is not None and
        (selected_scope is None or all(row["assessment_scope"].get(key) == selected_scope.get(key)
            for key in ("project_id", "assessment_session_id")))]
    scopes = [row["assessment_scope"] for row in accepted_preparations]
    if not scopes:
        return None
    scope = scopes[0]
    _need(all(item == scope for item in scopes), "ONE_EXACT_ACCEPTED_ASSESSMENT_SCOPE_REQUIRED")
    validate_active_payload(scope)
    _need(scope.get("catalogue_ref") == catalogue["selected_ref"] and all(type(scope.get(key)) is str and scope[key]
        for key in ("assessment_session_id", "snapshot_id", "project_id")) and type(scope.get("binding_ref")) is dict,
        "EXACT_SELECTED_CATALOGUE_SESSION_SNAPSHOT_SCOPE_REQUIRED")
    documents = {row["native_binding"]["document"]["unique_id"] for row in accepted_preparations}
    _need(len(documents) == 1 and scope.get("native_document_unique_id") == next(iter(documents)),
        "ASSESSMENT_SCOPE_EXACT_NATIVE_DOCUMENT_REQUIRED")
    for prepared in accepted_preparations:
        _need(prepared.get("snapshot_id") == scope["snapshot_id"], "ACCEPTED_PREPARATION_SNAPSHOT_SCOPE_MISMATCH")
        for selected in prepared["selected_slots"]:
            identity = selected["library_identity"]
            validate_identity({key: identity.get(key) for key in ("authority_namespace_id", "permanent_object_id", "database_version")},
                selected["canonical_slot_id"], catalogue)
    _need(len({row["project_context_id"] for row in accepted_preparations}) == 1,
        "SHARED_ACCEPTED_ASSESSMENT_SCENARIO_REQUIRED")
    return copy.deepcopy(scope)


def attach_assessment_scope(collection, accepted_preparations, catalogue, *, selected_scope=None):
    """Called at the original serial publication point, after original acceptance."""
    scope = construct_assessment_scope(accepted_preparations, catalogue, selected_scope=selected_scope)
    return {**collection, "assessment_scope": scope, "assessment_scope_status": "accepted_input_reference" if scope else
        "pending_new_catalogue_capture_or_freeze_predecessor_preserved"}


def _context(prepared, *, assessment_sha=None):
    project = json.loads(prepared["project_scope_raw_utf8"])
    scope = prepared["assessment_scope"]
    _need(project.get("project_id") == scope["project_id"], "ACCEPTED_PROJECT_SCOPE_REQUIRED")
    return {"project_id": scope["project_id"], "case_id": prepared["owner_scope"]["case_id"],
        "scenario_id": prepared["project_context_id"], "snapshot_id": prepared["snapshot_id"],
        "project_snapshot_sha256": prepared["project_scope_pin"]["sha256"],
        "bim_snapshot_sha256": prepared["snapshot_identity"]["observation_payload_sha256"],
        "assessment_context_sha256": assessment_sha}


def _area(capture, prepared, instance_id, qualification):
    if capture.get('assessment_native_inputs') is not None:
        from .component_assessment import reference_area
        return reference_area(capture, prepared['snapshot_id'], instance_id)
    native = capture["observation"]
    before = native.get("state_before") or {}
    area = before.get("wall_area")
    if not area or native.get("wall_area") != area:
        return None
    si = area.get("si") or {}
    _need(native.get("state_after") == before, "NATIVE_CAPTURE_CHANGED_DURING_READ")
    if not (area.get("status") == "available" and area.get("native_unit_basis") == "Revit_internal_area" and
            area.get("parameter_source", {}).get("parameter_id") == -1012805 and
            area.get("parameter_source", {}).get("builtin_parameter") in ("HOST_AREA_COMPUTED", "-1012805") and
            si.get("unit") == "m2" and si.get("method") == "UnitUtils.ConvertFromInternalUnits" and
            type(si.get("destination_type_id")) is str and "squareMeters" in si["destination_type_id"]):
        return None
    _need(_number(si.get("lexeme")) > 0, "POSITIVE_FORMAL_COMPONENT_AREA_REQUIRED")
    ref = {**copy.deepcopy(prepared["capture_pin"]), "json_pointer": "/observation/state_before/wall_area",
        "snapshot_id": prepared["snapshot_id"], "component_instance_id": instance_id}
    qualification["denominator_refs"].append(copy.deepcopy(ref))
    return {"basis": "formal_component_reference_area", "unit": "m2", "value_lexeme": si["lexeme"],
        "component_instance_id": instance_id, "snapshot_id": prepared["snapshot_id"], "binding_ref": ref,
        "native_observation": copy.deepcopy(area)}


def _initial_cost(value, prepared, selected, qualification):
    unavailable = {"status": "unavailable", "reason": "EXACT_SAVED_INITIAL_INSTALLATION_RESULT_UNAVAILABLE"}
    if (not value or value.get("stale") is not False or value.get("status") == "unavailable" or
            (value.get("current_design_qualification") or {}).get("eligibility", {}).get("installed_cost_eligible") is not True):
        return unavailable
    _need(all(value.get(key) == prepared[key] for key in ("capture_pin", "preparation_sha256", "snapshot_id", "project_context_id", "base_binding")),
        "INITIAL_COST_EXACT_CAPTURE_SCOPE_REQUIRED")
    stored = value.get("persistence") or {}
    text = stored.get("original_result_raw_utf8")
    _need(stored.get("status") in ("saved", "restored") and stored.get("fixture_only") is False and type(text) is str and
        _pin(text.encode("utf-8")) == {"bytes": stored.get("stored_bytes"), "sha256": stored.get("result_sha256")},
        "INITIAL_COST_ORIGINAL_STORE_BYTES_REQUIRED")
    original = json.loads(text)
    project = json.loads(prepared["project_scope_raw_utf8"])
    _need(original.get("wall_unique_id") == prepared["native_binding"]["wall"]["unique_id"] == value.get("wall_unique_id") and
        original.get("preparation_sha256") == prepared["preparation_sha256"] and original.get("owner_scope") == prepared["owner_scope"] and
        all((stored.get("owner_store_identity") or {}).get(key) == project["store"][key] for key in ("database_path", "device", "inode")),
        "INITIAL_COST_SAME_ORIGINAL_STORE_NATIVE_INSTANCE_REQUIRED")
    scope = value["eco"]["scope_results"]["initial_installation"]
    matches = [(index, row) for index, row in enumerate(scope.get("lines", [])) if
        row.get("material_identity", {}).get("slot_instance_id") == selected["current_slot_instance_id"]]
    if len(matches) != 1:
        return unavailable
    index, line = matches[0]
    _need(line.get("source_amount_field") == "Mittel" and line.get("event_year") == 0 and
        line.get("material_identity", {}).get("permanent_material_id") == selected["member_record_id"] and
        line.get("material_identity", {}).get("material_id") == selected["native_material_unique_id"], "INITIAL_COST_MITTEL_NATIVE_SERVICE_IDENTITY_REQUIRED")
    reference = {"result_id": stored["result_id"], "result_sha256": stored["result_sha256"],
        "json_pointer": "/eco/scope_results/initial_installation/lines/" + str(index) + "/amount_lexeme"}
    qualification["result_refs"].append(copy.deepcopy(reference))
    return {"status": "available", "owner_id": "economic_performance_screening_agent", "result_ref": reference,
        "value_lexeme": line["amount_lexeme"], "unit": "EUR", "context_binding": _context(prepared),
        "study_period_years": "50", "module_scope": {"operation": "initial_installation", "event_year": 0},
        "cost_scope": "initial_installed_slot_service_only_not_scoped_lcc", "source_amount_field": "Mittel",
        "option_identity": copy.deepcopy(selected["library_identity"]), "fixture_only": False}


def project_published_assessment(collection, eco_by_instance, catalogue, *, saved_lcc=None):
    """Consume the existing original publication and original saved ECO reads."""
    scope = collection.get("assessment_scope")
    qualification = {"fixture_only": False, **{name: [] for name in ("result_refs", "assessment_scope_refs",
        "denominator_refs", "additive_scope_refs", "slot_declaration_refs", "pool_refs")}}
    observation = {"fixture_only": False, "workflow_path": "path_a", "assessment_scope": scope, "component_instances": []}
    if scope is None:
        for row in collection.get("walls", []):
            transport = row.get("transport") or {}
            if transport.get("owner_raw_utf8"):
                original = _original(transport, "owner")
                qualification["result_refs"].extend(copy.deepcopy(item["reference"]) for item in original.get("results", []) if item.get("reference"))
        return project_assessment(observation=observation, qualification=qualification, catalogue=catalogue)
    preparations = [row["transport"]["preparation"] for row in collection["walls"]]
    _need(construct_assessment_scope(preparations, catalogue, selected_scope=scope) == scope, "PUBLISHED_ACCEPTED_ASSESSMENT_SCOPE_JOIN_REQUIRED")
    qualification["assessment_scope_refs"].append(copy.deepcopy(scope["binding_ref"]))
    for row in collection["walls"]:
        transport, prepared = row["transport"], row["transport"]["preparation"]
        if prepared.get("assessment_scope") != scope:
            if transport.get("owner_raw_utf8"):
                old = _original(transport, "owner")
                qualification["result_refs"].extend(copy.deepcopy(item["reference"]) for item in old.get("results", []) if item.get("reference"))
            continue
        capture = _original(transport, "capture")
        owner = _original(transport, "owner") if transport.get("owner_raw_utf8") else {"results": []}
        native, context = capture["observation"], _context(prepared)
        instance_id = row["wall_unique_id"]
        _need(prepared["capture_pin"] == transport["capture_pin"] and native["wall"]["unique_id"] == instance_id == prepared["native_binding"]["wall"]["unique_id"] and
            capture["snapshot_identity"] == prepared["snapshot_identity"], "EXACT_NATIVE_CAPTURE_PREPARATION_JOIN_REQUIRED")
        usage_ref = {**prepared["capture_pin"], "json_pointer": "/observation/slot_bindings"}
        qualification["slot_declaration_refs"].append(usage_ref)
        model_scope = prepared["native_binding"].get("model_scope") or {}
        identity = {"document_id": native["document"]["unique_id"], "element_unique_id": instance_id,
            "element_type_id": native["wall_type"]["unique_id"], "version_id": native["wall"].get("version_guid"),
            "design_option_id": (model_scope.get("design_option") or {}).get("unique_id"),
            "design_variant_id": None, "native_model_scope": copy.deepcopy(model_scope)}
        geometry = copy.deepcopy(native.get("whole_wall_geometry"))
        if geometry:
            geometry.update(snapshot_id=prepared["snapshot_id"], document_id=identity["document_id"],
                geometry_sha256=hashlib.sha256(json.dumps(geometry, sort_keys=True, ensure_ascii=False,
                    separators=(",", ":"), allow_nan=False).encode("utf-8")).hexdigest())
        category = native["native_association"]["component_scope_kind"]
        selected_ids = {item["canonical_slot_id"] for item in prepared["selected_slots"]}
        expected_ids = {item["slot_id"] for item in catalogue["material_slots"] if item["main_component_id"] == category}
        declarations = copy.deepcopy(prepared.get("assessment_slot_declarations") or [])
        if not declarations and selected_ids == expected_ids:
            declarations = [{"slot_id": item["canonical_slot_id"], "state": "used"} for item in prepared["selected_slots"]]
        instance = {"component_id": category, "instance_id": instance_id, "context_binding": context,
            "group_id": prepared.get("group_id"), "display_name": prepared.get("display_name"),
            "identity_binding": identity,
            "slot_results": [], "slot_declarations": declarations,
            "slot_declaration_ref": usage_ref, "additive_scope": copy.deepcopy(prepared.get("assessment_additive_scope") or {}),
            "geometry": geometry}
        instance["component_reference_area"] = _area(capture, prepared, instance_id, qualification)
        expected_lcc = (scope.get("lifecycle_result_refs") or {}).get(instance_id)
        if expected_lcc and saved_lcc:
            matches = [item for item in saved_lcc["results"] if all(item.get(key) == expected_lcc.get(key) for key in ("result_id", "result_sha256"))]
            _need(len(matches) <= 1, "AMBIGUOUS_LIFECYCLE_RESULT_REFERENCE_REFUSED")
            if matches:
                view = matches[0]
                _need(expected_lcc.get("snapshot_id") == scope["snapshot_id"] and view.get("original_store_persisted") is True and
                    view.get("selection_status") == "current_for_selection" and view.get("fixture_only") is False and
                    view.get("freeze_ref") == expected_lcc.get("freeze_ref") and
                    view.get("final_lcc_qualification", {}).get("eligible_for_budget_and_objective") is True, "EXACT_CURRENT_LIFECYCLE_FREEZE_RESULT_REQUIRED")
                reference = {key: view[key] for key in ("result_id", "result_sha256")}
                qualification["result_refs"].append(reference)
                instance.update(qualified_cashflow_result={"cashflows": copy.deepcopy(view.get("cashflows") or []), "cost_summary": copy.deepcopy(view["cost_summary"]),
                    "cost_scope": "scoped_lcc_without_repair", "study_period_years": 50, "value_basis": "present_value"},
                    cashflow_result_ref=reference, fixed_maintenance_base=copy.deepcopy(view.get("primary_maintenance")))
        for additive in instance["additive_scope"].values():
            if additive.get("scope_ref") is not None:
                qualification["additive_scope_refs"].append(copy.deepcopy(additive["scope_ref"]))
        for selected in prepared["selected_slots"]:
            matches = [item for item in native["slot_bindings"] if item["current_slot_instance_id"] == selected["current_slot_instance_id"]]
            _need(len(matches) == 1 and matches[0]["canonical_slot_id"] == selected["canonical_slot_id"] and
                matches[0]["library_identity"] == selected["library_identity"] and matches[0]["material"]["unique_id"] == selected["native_material_unique_id"],
                "EXACT_NATIVE_SLOT_LIBRARY_IDENTITY_REQUIRED")
            dimensions = (transport.get("material_dimension_identity") or {}).get("slots", [])
            dimension = next((item for item in dimensions if item.get("slot_instance_id") == selected["current_slot_instance_id"]), None)
            thicknesses = (transport.get("material_thickness_applicability") or {}).get("slots", [])
            thickness = next((item.get("decision") for item in thicknesses if item.get("slot_instance_id") == selected["current_slot_instance_id"]), None)
            slot = {"slot_id": selected["canonical_slot_id"], "slot_instance_id": selected["current_slot_instance_id"],
                "option_identity": copy.deepcopy(selected["library_identity"]), "context_binding": context,
                "quantity_binding": copy.deepcopy(selected["project_quantity"]),
                "material_dimension_identity": copy.deepcopy(dimension),
                "thickness_applicability": copy.deepcopy(thickness), "owner_results": {}}
            results = [item for item in owner["results"] if item["slot_instance_id"] == slot["slot_instance_id"] and item.get("is_current_member") is True]
            env = {"status": "unavailable", "reason": "ACCEPTED_50Y_ENV_RESULT_PENDING"}
            source_gap = ((prepared.get("assessment_source_gaps") or {}).get(selected["canonical_slot_id"]) or {}).get("ENV")
            if source_gap:
                env = {"status": "unavailable", **copy.deepcopy(source_gap)}
            elif len(results) == 1 and results[0].get("status") == "available" and results[0].get("read_admission", {}).get("status") == "current_accepted":
                result = results[0]
                reference = result["original_result_reference"]
                _need(result.get("owner_issued") is True and result.get("status") == "available" and result.get("read_admission", {}).get("status") == "current_accepted" and
                    result["snapshot_id"] == prepared["snapshot_id"] and result["capture_pin"] == prepared["capture_pin"] and result["project_context_id"] == prepared["project_context_id"] and
                    reference == result["reference"] and reference["result_sha256"] == result["original_result_pin"]["sha256"], "ACCEPTED_ORIGINAL_ENV_RESULT_REQUIRED")
                quantity = result["quantity_basis"]
                _need(quantity["document_id"] == native["document"]["unique_id"] and quantity["element_id"] == instance_id and quantity["material_id"] == selected["native_material_unique_id"],
                    "ENV_EXACT_NATIVE_QUANTITY_IDENTITY_REQUIRED")
                qualification["result_refs"].append(copy.deepcopy(reference))
                env = {"status": "available", "owner_id": "environmental_performance_screening_agent", "result_ref": copy.deepcopy(reference),
                    "value_lexeme": result["value_lexeme"], "unit": result["unit"], "context_binding": _context(prepared, assessment_sha=result["context_sha256"]),
                    "study_period_years": "50", "module_scope": copy.deepcopy(result["included_modules"]), "module_D": copy.deepcopy(result.get("module_D")),
                    "option_identity": copy.deepcopy(selected["library_identity"]), "owner_read_admission": copy.deepcopy(result["read_admission"]), "fixture_only": False}
            slot["owner_results"]["ENV"] = env
            slot["construction_contribution"] = _initial_cost(eco_by_instance.get(instance_id), prepared, selected, qualification)
            instance["slot_results"].append(slot)
        # Reuse only the original Owner's explicit complete ENV additive scope.
        env_scope = (owner.get("candidate_ranges") or {}).get("component", {}).get("additive_scope") or {}
        if (env_scope.get("status") == "complete" and env_scope.get("snapshot_id") == prepared["snapshot_id"] and
                env_scope.get("Module_D_netted") is False and
                env_scope.get("basis") == "complete_four_slot_new_capture_display_aggregate_A1A3_B4_selected_C_excluding_D" and
                set(env_scope.get("required_slot_roles", [])) == {item["role"] for item in prepared["selected_slots"]}):
            reference = {**transport["owner_pin"], "json_pointer": "/candidate_ranges/component/additive_scope"}
            qualification["additive_scope_refs"].append(reference)
            instance["additive_scope"]["ENV"] = {"status": "complete_qualified", "scope_ref": reference}
        observation["component_instances"].append(instance)
    for additive in [scope.get("building_additive_scope") or {}, *scope.get("group_scopes", [])]:
        if additive.get("scope_ref") is not None:
            qualification["additive_scope_refs"].append(copy.deepcopy(additive["scope_ref"]))
    return project_assessment(observation=observation, qualification=qualification, catalogue=catalogue)
