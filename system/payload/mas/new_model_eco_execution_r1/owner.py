"""Thin serial current-design ECO extension to the original multiwall owner.

The runner privately binds its genuine, already-open service. Public operations
accept only four identity fields; no caller supplies owners, prices, quantities,
paths, raw evidence or grants. All fees stay unavailable until the separately
accepted Root ECO use replays. Only the private observation extension may append
the original result on the same already-open Store under its explicit use.
"""
from __future__ import annotations

import copy
import threading

from eco_cost_execution_r7 import adapter as original
from eco_cost_execution_r7 import installed_cost_bridge as installed
from eco_service_owner_r7.authority import REGISTRATION, NONREVOCATION, LOCAL_NAMESPACE
from eco_service_owner_r7.project_inputs import _normalize_pins, _local_pin
from .admission import CurrentDesignECOAdmission, PARAMETERS, _old_local_pin, validate_prepared_project_context
from .inputs import ROLES, _owned_plan, _validate_native_quantity, canonical, document, need, pin
from .maintenance import _consume_on_owned_context, unavailable as maintenance_unavailable
from .applicability import (evaluate_member, installed_scope_input, project_current_design_thickness_applicability,
    source_mismatch)
from eight_agent_runtime_r1.outcomes import eco_acceptance, operation_outcome

SCHEMA = "mas-current-design-eco-owner-return/0.1-source"
_CURRENT = None
OPERATION_BINDING_SCHEMA = "mas-current-design-eco-operation-binding/1.0"


def validate_saved_native_binding(value):
    """Identity grammar only. The serial Owner still verifies permission."""
    need(type(value) is dict and set(value) == {"schema_version", "tool_family", "command", "binding"} and
         value["schema_version"] == OPERATION_BINDING_SCHEMA and value["tool_family"] == "current_design_ECO",
         "CURRENT_DESIGN_ECO_SAVED_OPERATION_BINDING_REQUIRED")
    command = validate_command(value["command"])
    binding = value["binding"]
    need(type(binding) is dict and set(binding) == {"wall_unique_id", "component_id", "capture_pin",
         "preparation_sha256", "current_design_result_sha256", "policy_ref"} and
         binding["wall_unique_id"] == command["wall_unique_id"] and
         binding["preparation_sha256"] == command["expected_preparation_sha256"] and
         binding["current_design_result_sha256"] == command["expected_current_design_result_sha256"] and
         type(binding["component_id"]) is str and bool(binding["component_id"]),
         "CURRENT_DESIGN_ECO_SAVED_OPERATION_IDENTITY_CHANGED")
    capture, policy = binding["capture_pin"], binding["policy_ref"]
    need(type(capture) is dict and set(capture) == {"bytes", "sha256"} and
         type(capture["bytes"]) is int and capture["bytes"] > 0 and
         type(capture["sha256"]) is str and len(capture["sha256"]) == 64 and
         all(c in "0123456789abcdef" for c in capture["sha256"]),
         "CURRENT_DESIGN_ECO_SAVED_CAPTURE_PIN_REQUIRED")
    from .admission import ref
    ref(policy)
    return copy.deepcopy(value)


def _operation_binding(command, binding):
    return validate_saved_native_binding({"schema_version": OPERATION_BINDING_SCHEMA,
        "tool_family": "current_design_ECO", "command": copy.deepcopy(command), "binding": copy.deepcopy(binding)})


def _with_operation_facts(value, command, saved, *, outcome=None, recovery_method=None):
    """Attach response facts after original scientific bytes have been pinned."""
    result = copy.deepcopy(value)
    persistence = result.get("persistence") or {}
    if outcome is None:
        uncertain = persistence.get("write_outcome") == "not_confirmed_readback_required" or (
            "Store_written" in persistence and persistence["Store_written"] is None)
        outcome = "unknown" if uncertain else "settled"
    result["operation_outcome"] = outcome
    result["saved_native_binding"] = copy.deepcopy(saved)
    result["operation_receipt"] = {"request_id": command["request_id"], "command": copy.deepcopy(command),
        "original_result_request_id": value.get("request_id"), "operation_outcome": outcome,
        "recovery_method": recovery_method, "persistence_status": persistence.get("status", "unrecorded")}
    result["result_acceptance"] = eco_acceptance(result)
    result["accepted_result_refs"] = copy.deepcopy(result["result_acceptance"]["accepted_result_refs"])
    return result


def _scope_code(error, fallback):
    value = str(error)
    return value if value and len(value) <= 180 and not any(c in value for c in ("/", "\\", "\n")) else fallback


def _match_installed_source_identity(record, selected):
    """Compare immutable provenance metadata; never open its old locator."""
    identity = record.get("object_identity", {})
    expected = {"mode_id": "material_mode", "authority_namespace_id": identity.get("authority_namespace_id"),
        "permanent_object_id": identity.get("permanent_object_id"), "option_version": identity.get("option_version"),
        "database_version": record.get("database_version")}
    need(selected.get("library_identity") == expected and selected.get("member_record_id") == record.get("member_record_id") ==
         expected["permanent_object_id"], "CURRENT_DESIGN_ECO_INSTALLED_PERMANENT_TUPLE_OR_VERSION_CHANGED")
    original = record.get("provenance", {}).get("current_frozen_source_profile", {})
    current = selected.get("release_binding", {}).get("source_profile", {})
    need(all(type(original.get(key)) is type(current.get(key)) and original.get(key) == current.get(key)
             for key in ("bytes", "sha256")) and type(original.get("bytes")) is int and original["bytes"] > 0,
         "CURRENT_DESIGN_ECO_INSTALLED_SOURCE_PROFILE_BYTES_CHANGED")


# Exact bounds extracted from the four already-admitted installed-service scope
# strings below. These are source application limits, not German defaults or
# a price-per-thickness model. A different source wording fails closed.
_INSTALLED_THICKNESS_SCOPES = {'M-EW-CORE-001': {'role': 'CORE', 'source_pointer': '/facts/included_scopes/0', 'source_text': 'one square metre of installed 36.5 cm external-wall clay plan-brick masonry at the displayed technical application', 'minimum_m_lexeme': '0.365', 'maximum_m_lexeme': '0.365'}, 'M-EW-INSL-001': {'role': 'INSL', 'source_pointer': '/facts/included_scopes/0', 'source_text': 'one square metre of 160 mm mineral-wool insulation boards installed in bonded arrangement on a wall surface suitable for tensile-strength bonding', 'minimum_m_lexeme': '0.16', 'maximum_m_lexeme': '0.16'}, 'M-EW-INTF-001': {'role': 'INTF', 'source_pointer': '/facts/included_scopes/1', 'source_text': 'B1 (PIV), Q3 smoothed finish within the source-native 12-15 mm service band', 'minimum_m_lexeme': '0.012', 'maximum_m_lexeme': '0.015'}, 'M-EW-EXTF-001': {'role': 'EXTF', 'source_pointer': '/facts/included_scopes/0', 'source_text': 'one square metre of 20 mm exterior lime-cement undercoat on sand-lime masonry', 'minimum_m_lexeme': '0.02', 'maximum_m_lexeme': '0.02'}}


def _installed_native_applicability(record, selected, native, source_ref, *, owner_inputs=None, dimension_input=None):
    """Narrow applicability only, after the original fact and native joins.

    Two binary64 ULPs allow only unit-conversion representation noise at a
    signed bound. This is not a construction tolerance or a different nominal
    thickness. No quantity, original Mittel, price or source year is changed.
    """
    member_id, role = record["member_record_id"], native["role"]
    rule = _INSTALLED_THICKNESS_SCOPES.get(member_id)
    need(rule is not None and rule["role"] == role and
         record.get("source_field_pointers", {}).get("included_scopes") == "/facts/included_scopes" and
         installed._pointer(record, rule["source_pointer"]) == rule["source_text"],
         "CURRENT_DESIGN_INSTALLED_SERVICE_THICKNESS_SCOPE_NOT_BOUND:" + role)
    width = native.get("native_layer_width")
    need(type(width) is dict, "CURRENT_DESIGN_INSTALLED_SERVICE_NATIVE_WIDTH_REQUIRED:" + role)
    _validate_native_quantity(width, "m")
    expected = {"area_m2_lexeme": native["native_area"]["si"]["lexeme"],
                "volume_m3_lexeme": native["native_volume"]["si"]["lexeme"],
                "thickness_m_lexeme": width["si"]["lexeme"]}
    for name, unit in (("native_area", "m2"), ("native_volume", "m3")):
        _validate_native_quantity(native[name], unit)
    need(selected.get("project_quantity") == expected and
         native.get("thickness") == {"value_lexeme": width["si"]["lexeme"], "unit": "m"} and
         native["area"] == {"value_lexeme": expected["area_m2_lexeme"], "unit": "m2"} and
         native["volume"] == {"value_lexeme": expected["volume_m3_lexeme"], "unit": "m3"} and
         native["member_record_id"] == selected["member_record_id"] == member_id and
         native.get("native_layer_width_pointer") == "/observation/compound_structure/layers/" +
             str(selected["native_layer_index"]) + "/width",
         "CURRENT_DESIGN_INSTALLED_SERVICE_NATIVE_SCOPE_JOIN_CHANGED:" + role)
    cost_input = installed_scope_input(rule=rule, source_ref=source_ref)
    decision = evaluate_member(native=native, owner_inputs=owner_inputs, installed_cost_input=cost_input)
    from material_dimension_identity_r1 import evaluate_material_dimension
    dimension = evaluate_material_dimension(library_identity=selected["library_identity"],
        canonical_slot_id=selected["canonical_slot_id"], component_instance_id=native["material_identity"]["element_id"],
        slot_instance_id=native["slot_instance_id"], actual_thickness=native["thickness"], registered_input=dimension_input)
    applicable = decision["eligibility"]["installed_cost_eligible"] is True and dimension["dimension_eligible"] is True
    mismatch_domain = ("MATERIAL_SPECIFICATION" if source_mismatch(decision, ("material_specification",)) else
                       "INSTALLED_SERVICE")
    reason = None if applicable else "CURRENT_DESIGN_" + mismatch_domain + "_THICKNESS_SCOPE_MISMATCH:" + role + ":" + member_id
    if decision["installed_cost"]["status"] == "evidence_missing":
        reason = "CURRENT_DESIGN_INSTALLED_SERVICE_THICKNESS_APPLICABILITY_PENDING:" + role + ":" + member_id
    if dimension["dimension_eligible"] is not True:
        reason = dimension["reason_code"]
    comparison = decision["installed_cost"]["comparison"] or {}
    return {"status": "applicable" if applicable else "unavailable",
        "reason": reason,
        "role": role, "member_record_id": member_id, "source_ref": copy.deepcopy(source_ref),
        "source_pointer": rule["source_pointer"], "source_text": rule["source_text"],
        "minimum_m_lexeme": rule["minimum_m_lexeme"], "maximum_m_lexeme": rule["maximum_m_lexeme"],
        "current_native_layer_width": copy.deepcopy(width), "current_native_layer_width_pointer": native["native_layer_width_pointer"],
        "current_thickness_m_lexeme": width["si"]["lexeme"],
        "comparison": "source_bound_with_at_most_two_binary64_ULPs_for_unit_conversion_only",
        "lower_conversion_tolerance_m_lexeme": comparison.get("lower_conversion_tolerance_m_lexeme"),
        "upper_conversion_tolerance_m_lexeme": comparison.get("upper_conversion_tolerance_m_lexeme"),
        "thickness_applicability": decision, "material_dimension_identity": dimension,
        "check_scope": "signed_source_thickness_and_current_native_quantity_join_only", "technical_fit_claimed": False,
        "different_nominal_thickness_supported": False, "price_scaling_applied": False, "fee_arithmetic_performed_by_this_check": False}


def _held_installed_inputs(admission, prepared, native_rows):
    """Project only already loaded admitted facts, without a price or file read."""
    result = {}
    selected = {row["role"]: row for row in prepared["selected_slots"]}
    owner_inputs = getattr(admission.current, "thickness_inputs_by_member", {})
    for role in ROLES:
        native = native_rows[role]
        member = native["member_record_id"]
        if member not in admission.policy["initial_installed_member_ids"]:
            continue
        fact = admission.facts["by_member"][member]
        need(fact["role"] == role, "CURRENT_DESIGN_ECO_INSTALLED_FACT_ROLE_CHANGED")
        record, source_ref = fact["record"], admission.facts["admitted_member_pins"][role]
        _match_installed_source_identity(record, selected[role])
        # The exact original wording and native joins remain mandatory. Shared
        # evaluation supplies the sole thickness comparison for every caller.
        _installed_native_applicability(record, selected[role], native, source_ref,
            owner_inputs=owner_inputs.get(member), dimension_input=admission.current.dimension_inputs_by_member.get(member))
        result[member] = installed_scope_input(rule=_INSTALLED_THICKNESS_SCOPES[member], source_ref=source_ref)
    return result


def validate_command(value):
    if type(value) is bytes:
        value = document(value)
    keys = {"request_id", "wall_unique_id", "expected_preparation_sha256", "expected_current_design_result_sha256"}
    need(type(value) is dict and set(value) == keys, "CURRENT_DESIGN_ECO_CLOSED_FOUR_FIELD_COMMAND_REQUIRED")
    need(all(type(value[key]) is str and 0 < len(value[key]) <= 200 for key in ("request_id", "wall_unique_id")),
         "CURRENT_DESIGN_ECO_REQUEST_AND_NATIVE_WALL_ID_REQUIRED")
    for key in keys - {"request_id", "wall_unique_id"}:
        need(type(value[key]) is str and len(value[key]) == 64 and all(c in "0123456789abcdef" for c in value[key]),
             "CURRENT_DESIGN_ECO_EXPECTED_SHA256_REQUIRED")
    return copy.deepcopy(value)


def _unavailable(wall, reason, *, trace=None):
    eco = original._empty({})
    eco["blocking_reasons"] = [reason]
    for value in eco["scope_results"].values():
        value.update(reason=reason, blocking_reasons=[reason])
    if trace is not None:
        eco["effects"].update(ECO_called=bool(trace.get("ECO_called") or trace.get("C0_arithmetic_ran")),
            ordinary_parameter_file_writes=trace.get("ordinary_parameter_file_writes", 0),
            private_price_payloads_read=trace.get("private_price_payloads_read") is True)
    return {"schema_version": SCHEMA, "status": "unavailable", "reason": reason,
        "mode_id": "material_mode", "path_id": "Path_A",
        "wall_unique_id": wall, "component_id": None, "capture_pin": None,
        "preparation_sha256": None, "current_design_result_sha256": None, "eco": eco,
        "fixture_only": False, "scientific_ready": False, "stale": "PREVIOUS_CAPTURE" in reason,
        "persistence": {"status": "unavailable", "reason": reason, "Store_written": False},
        "claim_ceiling": "one_current_native_wall_scenario_early_cost_screening_not_building_LCC_or_selection",
        "collection_aggregation": "independent_wall_scenarios_not_additive"}


def _current_state(service, admission, command):
    """No numerical ENV result or old cost result is an input to this check."""
    from new_model_multiwall_r1.service import _MultiWallOwnerService
    from new_model_multiwall_r1.admission import MultiWallAdmission
    need(type(service) is _MultiWallOwnerService and type(service._admission) is MultiWallAdmission,
         "CURRENT_DESIGN_ECO_GENUINE_MULTIWALL_OWNER_REQUIRED")
    need(threading.get_ident() == service._thread_id, "CURRENT_DESIGN_ECO_ORIGINAL_OWNER_THREAD_REQUIRED")
    admission.replay()
    service._admission.replay()
    need(service._admission.delivery["policy_ref"] == admission.policy["current_design_policy_ref"],
         "CURRENT_DESIGN_ECO_OWNER_POLICY_CHANGED")
    state = service._walls.get(command["wall_unique_id"])
    need(state is not None and state.prepared is not None and state.capture_raw is not None and state.owner_raw is not None,
         "CURRENT_DESIGN_ECO_NATIVE_OWNER_CACHE_REQUIRED")
    prepared = state.prepared
    need(prepared["preparation_sha256"] == command["expected_preparation_sha256"] and
         pin(state.owner_raw)["sha256"] == command["expected_current_design_result_sha256"],
         "CURRENT_DESIGN_ECO_EXPECTED_NATIVE_OWNER_STATE_CHANGED")
    need(prepared["fixture_only"] is False and prepared["base_binding"] == admission.policy["common_base_binding"] and
         validate_prepared_project_context(prepared, admission.policy,
             reason="CURRENT_DESIGN_ECO_CONTEXT_BASE_OR_NATIVE_WALL_CHANGED") and
         prepared["native_binding"]["wall"]["unique_id"] == command["wall_unique_id"],
         "CURRENT_DESIGN_ECO_CONTEXT_BASE_OR_NATIVE_WALL_CHANGED")
    state._admission.assert_preparation(prepared, state.requests)
    project = state._admission.project_for_preparation(prepared)
    need(admission.current.project_for_preparation(prepared) == project,
         "CURRENT_DESIGN_ECO_CURRENT_COMPONENT_SCOPE_CHANGED")
    from env_candidate_execution_seam.owner_source_successor_r2.adapter import api as original_api
    original_api._borrow_original_entry(state._entry, state._loader)
    need(state._entry.project == project and prepared["owner_scope"] == project["scope"], "CURRENT_DESIGN_ECO_ORIGINAL_COMPONENT_ENTRY_CHANGED")
    need(state.publication_ref is not None, "CURRENT_DESIGN_ECO_ORIGINAL_PUBLICATION_REQUIRED")
    archive = state._admission.archive
    publication = document(archive.read(state.publication_ref))
    need(archive.read(publication["capture_ref"]) == state.capture_raw and
         archive.read(publication["prepared_ref"]) == canonical(prepared) and
         archive.read(publication["owner_ref"]) == state.owner_raw and
         publication["component_id"] == state.component_id and publication["wall_unique_id"] == command["wall_unique_id"],
         "CURRENT_DESIGN_ECO_ORIGINAL_PUBLICATION_BYTES_CHANGED")
    return state, publication


def _write(admission, raw, trace):
    """Reuse the exact existing content-addressed, guarded owner archive."""
    admission.replay()
    before = admission.current.archive.writes
    value = admission.current.archive.put(raw)
    trace["ordinary_parameter_file_writes"] += admission.current.archive.writes - before
    need(value == {"relative_path": PARAMETERS + pin(raw)["sha256"] + ".json", **pin(raw)},
         "CURRENT_DESIGN_ECO_FIXED_PARAMETER_PREFIX_REQUIRED")
    need(admission.current.archive.read(value) == raw, "CURRENT_DESIGN_ECO_PARAMETER_ORIGINAL_READBACK_MISMATCH")
    admission.replay()
    return value


def _current_parameter_bundle(bundle):
    """Keep the old numeric ABI; make its emitted lineage truthful for Path A.

    The original C0 helper uses a historical current_freeze_ref parameter name.
    The private call aliases the already verified current capture to that slot;
    no B freeze is created or claimed. Re-pin affected records before any write.
    All prices, quantities, arithmetic and coverage fields remain unchanged.
    """
    records = copy.deepcopy(bundle["evidence_records"])
    measurements = {}
    for name, value in records.items():
        if "current_freeze_ref" in value:
            value["current_capture_ref"] = value.pop("current_freeze_ref")
            value["workflow_path"] = "Path_A"
            measurements[name] = value
    measurement_pins = {name: {"relative_path": PARAMETERS + pin(canonical(value))["sha256"] + ".json", **pin(canonical(value))}
                        for name, value in measurements.items()}
    lines = copy.deepcopy(bundle["installed_cost_basis"]["cost_lines"])
    for line in lines:
        old = line["native_quantity"]["measurement_ref"]["relative_path"]
        line["native_quantity"]["measurement_ref"] = measurement_pins[old]
    result_name = bundle["installed_cost_basis"]["initial_cost_result_ref"]["relative_path"]
    coverage_name = bundle["installed_cost_basis"]["coverage_receipt_ref"]["relative_path"]
    records[result_name]["cost_lines"] = copy.deepcopy(lines)
    records[result_name]["formula"] = "sum(original_net_Mittel_per_source_native_unit * current_captured_native_quantity)"
    records[result_name]["workflow_path"] = "Path_A"
    locations = {name: PARAMETERS + pin(canonical(value))["sha256"] + ".json" for name, value in records.items()}
    records = {locations[name]: value for name, value in records.items()}
    raw, pins = installed._encode_records(records)
    basis = copy.deepcopy(bundle["installed_cost_basis"])
    basis.update(cost_lines=lines, initial_cost_result_ref=pins[locations[result_name]], coverage_receipt_ref=pins[locations[coverage_name]])
    result = {**bundle, "installed_cost_basis": basis,
        "installed_cost_evidence": {"basis_sha256": original.calc.digest(basis), "original_owner_evidence_ref": pins[locations[result_name]]},
        "evidence_records": records, "evidence_record_bytes": raw, "pending_parameter_file_pins": list(pins.values())}
    problems = installed.preparation._basis_problems(basis, bundle["context"]) + installed.preparation._basis_missing(basis)
    need(not problems, "CURRENT_DESIGN_ECO_PARAMETER_REPRESENTATION_INVALID")
    return result


def _c0_on_owned_native(admission, plan, prepared, publication, trace):
    from material_pipeline_integration_r1.registered_source_aliases_r1 import registered_source_read_scope
    with registered_source_read_scope():
        return _c0_on_owned_native_source(admission, plan, prepared, publication, trace)


def _c0_on_owned_native_source(admission, plan, prepared, publication, trace):
    """Only admitted matching permanent members supply original installed prices."""
    allowed = admission.policy["initial_installed_member_ids"]
    missing = [row["member_record_id"] for row in plan["native_quantity_rows"].values() if row["member_record_id"] not in allowed]
    if missing:
        return None, "CURRENT_DESIGN_INSTALLED_SERVICE_SOURCE_NOT_BOUND:" + ",".join(sorted(missing))
    authority, context = admission.current.authority, plan["context"]
    templates = {line["material_identity"]["permanent_material_id"]: line for line in admission.template["lines"]}
    actual_selected = {row["role"]: row for row in prepared["selected_slots"]}
    sources, applicability, failure = {}, [], None
    admission.replay()
    for role in ROLES:
        row = plan["native_quantity_rows"][role]
        member_id = row["member_record_id"]
        need(member_id in templates and member_id in admission.facts["by_member"], "CURRENT_DESIGN_ECO_EXACT_ADMITTED_FACT_TEMPLATE_REQUIRED")
        original_fact = admission.facts["by_member"][member_id]
        need(original_fact["role"] == role, "CURRENT_DESIGN_ECO_INSTALLED_FACT_ROLE_CHANGED")
        source_pin = copy.deepcopy(admission.facts["admitted_member_pins"][role])
        source_raw = authority.read(source_pin["relative_path"], source_pin)
        source = document(source_raw)
        need(source == original_fact["record"], "CURRENT_DESIGN_ECO_ADMITTED_FACT_ORIGINAL_BYTES_CHANGED")
        # The original admitted source check above precedes the registered
        # byte alias. No imported price or scope can alter these owner gates.
        from material_pipeline_integration_r1.registered_source_aliases_r1 import registered_source_alias
        from eco_service_owner_r7.cost_facts import RELEASE_ID as installed_release_id
        fact_manifest = admission.facts["binding"]["control_paths"]["manifest"]
        alias = registered_source_alias(mode_id=source["mode_id"],
            source_package={"producer_domain": "construction_options_library",
                "id": installed_release_id,
                "version": "sha256:" + pin(admission.facts["raw_files"][fact_manifest])["sha256"]},
            source_schema_version=source["schema_version"], permanent_id=member_id,
            record_version=source["object_identity"]["option_version"], original_raw=source_raw)
        source = document(alias["raw"])
        trace.setdefault("registered_source_refs", {})[member_id] = {"import_used": alias["import_used"],
            "registered_source_refs": alias["registered_source_refs"]}
        _match_installed_source_identity(source, actual_selected[role])
        trace["private_price_payloads_read"] = True
        check = _installed_native_applicability(source, actual_selected[role], row, source_pin,
            owner_inputs=getattr(admission.current, "thickness_inputs_by_member", {}).get(member_id),
            dimension_input=admission.current.dimension_inputs_by_member.get(member_id))
        applicability.append(check)
        failure = failure or check["reason"]
        sources[role] = (source_pin, source)
    plan["installed_service_applicability"] = applicability
    if failure is not None:
        # A local C0/maintenance input gap; independent scaffold/demolition
        # scopes continue through the existing owner dispatch below.
        return None, failure
    seed = {"policy_ref": admission.delivery["policy_ref"], "capture_ref": publication["capture_ref"],
        "prepared_ref": publication["prepared_ref"], "owner_ref": publication["owner_ref"], "context": context}
    prefix = PARAMETERS + pin(canonical(seed))["sha256"]
    quantity = {"schema_version": "mas-current-design-eco-native-quantities/0.1-source", **context,
        "fixture_only": False, "rows": copy.deepcopy(plan["native_quantity_rows"]),
        "capture_ref": copy.deepcopy(publication["capture_ref"]), "native_quantities_reobserved": False,
        "owner_scope": copy.deepcopy(prepared["owner_scope"]), "document_path": prepared["native_binding"]["document"]["path"]}
    quantity_ref = _write(admission, canonical(quantity), trace)
    signature = _local_pin(authority, authority.registration["review"]["final_scoped_signature"])
    signed = document(authority.read(signature["relative_path"], signature))
    need(signed.get("schema_version") == "col-scoped-human-review-decision/1.0" and type(signed.get("final_decision")) is dict and
         bool(signed["final_decision"]) and ("fixture_only" not in signed or signed["fixture_only"] is False),
         "CURRENT_DESIGN_ECO_ORIGINAL_SCOPED_REVIEW_REQUIRED")
    review = {"schema_version": "mas-original-scoped-review-parameter-view/1.0", **context, "fixture_only": False,
        "representation_only": True, "original_receipt_refs": [signature], "original_final_decision": copy.deepcopy(signed["final_decision"]),
        "original_receipt_fixture_only": {"state": "declared", "value": False} if "fixture_only" in signed else {"state": "not_declared"},
        "current_capture_ref": publication["capture_ref"], "new_use_policy_ref": admission.delivery["policy_ref"],
        "Root_registration_ref": {"relative_path": REGISTRATION, **pin(authority.read(REGISTRATION))},
        "Root_nonrevocation_ref": {"relative_path": NONREVOCATION, **pin(authority.read(NONREVOCATION))},
        "review_decision_created": False, "signature_created": False, "qualification_created": False}
    review_ref = _write(admission, canonical(review), trace)
    selected, lines, records = [], [], {quantity_ref["relative_path"]: quantity}
    for role in ROLES:
        row = plan["native_quantity_rows"][role]
        member_id = row["member_record_id"]
        source_pin, source = sources[role]
        line = _normalize_pins(authority, copy.deepcopy(templates[member_id]))
        line.update(material_identity=copy.deepcopy(row["material_identity"]), source_pin=source_pin,
            cost_service_id="current-native-installed:" + row["slot_instance_id"] + ":Y0",
            coverage_scope_ids=[row["slot_instance_id"] + ":initial_installation:Y0"])
        native_unit = installed._pointer(source, line["source_field_pointers"]["native_unit"])
        need(native_unit in ("m2", "m3"), "CURRENT_DESIGN_ECO_ORIGINAL_INSTALLATION_NATIVE_UNIT_REQUIRED")
        line["quantity_pointer"] = "/rows/" + role + ("/area" if native_unit == "m2" else "/volume")
        lines.append(line)
        records[source_pin["relative_path"]] = source
        selected.append({"role": role, "material_identity": copy.deepcopy(row["material_identity"]),
            "effective_parameters": {"native_area": copy.deepcopy(row["native_area"]), "native_volume": copy.deepcopy(row["native_volume"])}})
    source_binding = {**context, "fixture_only": False, "basis_id": "current-native-installed:" + prefix.rsplit("/", 1)[-1],
        "assessment_grain": "wall_material_aggregate",
        "quantity_binding_ref": quantity_ref, "current_capture_ref": copy.deepcopy(publication["capture_ref"]),
        "reviewed_basis_ref": review_ref, "lines": lines, "source_refs": [*copy.deepcopy(plan["source_refs"]),
            copy.deepcopy(admission.policy["cost_template_ref"]), copy.deepcopy(admission.delivery["policy_ref"])]}
    source_ref = _write(admission, canonical(source_binding), trace)
    abi = {**source_binding, "record_prefix": prefix, "source_binding_ref": source_ref, "current_freeze_ref": source_binding["current_capture_ref"]}
    bundle = installed._build_installed_cost_bundle(context=context, source_binding=abi, selected_slots=selected,
        quantity_binding=quantity, source_records=records, _trace=trace)
    bundle = _current_parameter_bundle(bundle)
    for name, raw in bundle["evidence_record_bytes"].items():
        need(name == PARAMETERS + pin(raw)["sha256"] + ".json", "CURRENT_DESIGN_ECO_PARAMETER_HASH_NAME_MISMATCH")
        _write(admission, raw, trace)
    bundle["parameter_evidence_written_and_replayed"] = True
    rate_ref = {"relative_path": REGISTRATION, **pin(authority.read(REGISTRATION))}
    rate_binding = {"fixture_only": False, "context_id": "current-native-maintenance-rate:" + prefix.rsplit("/", 1)[-1],
        "rate_source_ref": rate_ref, "rate_source_pointer": "/project_scope/discount/real_rate_lexeme", "review_receipt_ref": review_ref,
        "rate_kind": "real", "study_period_years": 50, "permitted_use": ["maintenance_sensitivity"]}
    try:
        rate = installed._build_maintenance_rate_projection(context=context, rate_binding=rate_binding,
            source_records={REGISTRATION: document(authority.read(REGISTRATION))}, record_prefix=prefix)
        values = list(rate["evidence_record_bytes"].values())
        need(len(values) == 1, "CURRENT_DESIGN_ECO_SINGLE_MAINTENANCE_RATE_RECORD_REQUIRED")
        rate_context = copy.deepcopy(rate["discount_context"])
        rate_context["context_pin"] = _write(admission, values[0], trace)
        bundle["discount_context"] = rate_context
    except (ValueError, KeyError, TypeError, OSError, ArithmeticError) as error:
        bundle["discount_context"] = None
        bundle["maintenance_unavailable_reason"] = _scope_code(error, "CURRENT_DESIGN_SIGNED_MAINTENANCE_RATE_UNAVAILABLE")
    admission.replay()
    return bundle, None


class _BoundECOOwner:
    def __init__(self, service, admission):
        from new_model_multiwall_r1.service import _MultiWallOwnerService
        need(type(service) is _MultiWallOwnerService and type(admission) is CurrentDesignECOAdmission,
             "CURRENT_DESIGN_ECO_FIXED_ORIGINAL_OWNER_BINDING_REQUIRED")
        need(threading.get_ident() == service._thread_id, "CURRENT_DESIGN_ECO_ORIGINAL_OWNER_THREAD_REQUIRED")
        admission.replay()
        service._admission.replay()
        need(service._admission.delivery["policy_ref"] == admission.policy["current_design_policy_ref"], "CURRENT_DESIGN_ECO_CURRENT_OWNER_POLICY_CHANGED")
        self.service, self.admission, self.thread = service, admission, threading.get_ident()
        self.cache, self.operations, self.store_views, self.applicability_cache = {}, {}, {}, {}
        self.dimension_cache = {}

    def prepare_readonly_applicability(self, wall):
        """Serial preparation event only; GET never calls this method."""
        need(threading.get_ident() == self.thread, "CURRENT_DESIGN_ECO_ORIGINAL_OWNER_THREAD_REQUIRED")
        self.admission.replay()
        state = self.service._walls.get(wall)
        if state is None or state.prepared is None or state.capture_raw is None:
            self.applicability_cache.pop(wall, None)
            return None
        from .inputs import _quantities
        prepared = state.prepared
        native = _quantities(document(state.capture_raw), prepared)
        installed_inputs = _held_installed_inputs(self.admission, prepared, native)
        value = project_current_design_thickness_applicability(capture_raw=state.capture_raw,
            prepared=prepared, current_design_result_sha256=pin(state.owner_raw)["sha256"] if state.owner_raw else None,
            owner_inputs_by_member=getattr(self.admission.current, "thickness_inputs_by_member", {}),
            installed_inputs_by_member=installed_inputs)
        from new_model_multiwall_r1.dimension_binding import project_dimension_identity
        self.dimension_cache[wall] = project_dimension_identity(capture_raw=state.capture_raw, prepared=prepared,
            owner_raw=state.owner_raw, owner_inputs=self.admission.current.dimension_inputs_by_member, requests=state.requests)
        self.applicability_cache[wall] = value
        return copy.deepcopy(value)

    def _with_readonly_applicability(self, value, state):
        """Copy the matching prepared overlay; retain every original result pin."""
        result = copy.deepcopy(value)
        eco = result.get("eco")
        if type(eco) is dict:
            # Preserve the original stored bytes/ref; withdraw unsafe legacy
            # combined amounts only in this explicit read representation.
            current = eco.get("cost_aggregation") == original.nonadditive_boundary()
            result["cost_representation"] = {
                "schema_version": "mas-nonadditive-cost-read-representation/1.0",
                "source_boundary": "current_nonadditive_result" if current else "legacy_boundary_not_requalified",
                "original_eco_result_pin": copy.deepcopy(result.get("original_eco_result_pin")),
                "original_record_unchanged": True, "combined_status": "unavailable_overlap_unknown",
                "combined_amount_lexeme": None, "combined_npv_value_lexeme": None}
        wall = result["wall_unique_id"]
        overlay = getattr(self, "applicability_cache", {}).get(wall)
        if overlay is not None and state is not None and state.prepared is not None and (
                overlay["capture_pin"] == state.prepared["capture_pin"] and
                overlay["preparation_sha256"] == state.prepared["preparation_sha256"] and
                overlay["current_design_result_sha256"] == (pin(state.owner_raw)["sha256"] if state.owner_raw else None)):
            result["material_thickness_applicability"] = copy.deepcopy(overlay)
        dimension = getattr(self, "dimension_cache", {}).get(wall)
        if dimension is not None and state is not None and state.prepared is not None and (
                dimension["capture_pin"] == state.prepared["capture_pin"] and
                dimension["preparation_sha256"] == state.prepared["preparation_sha256"] and
                dimension["current_design_result_sha256"] == (pin(state.owner_raw)["sha256"] if state.owner_raw else None)):
            result["material_dimension_identity"] = copy.deepcopy(dimension)
        result["result_acceptance"] = eco_acceptance(result)
        result["accepted_result_refs"] = copy.deepcopy(result["result_acceptance"]["accepted_result_refs"])
        return result

    def read_applicability(self, wall):
        """Published operand cache only; independent of ECO restore success."""
        state = self.service._walls.get(wall)
        return self._with_readonly_applicability({"wall_unique_id": wall}, state).get(
            "material_thickness_applicability")

    def _store_view(self, state):
        if self.admission.policy.get("persistence") is None:
            return None
        from .owner_store import _CurrentDesignECOResultEntry
        wall = state.prepared["native_binding"]["wall"]["unique_id"]
        if wall not in self.store_views:
            self.store_views[wall] = _CurrentDesignECOResultEntry(existing_original_entry=state._entry, admission=self.admission)
        return self.store_views[wall]

    def _binding(self, state, command):
        from .owner_store import binding_for
        return binding_for(wall_unique_id=command["wall_unique_id"], component_id=state.component_id,
            capture_pin=pin(state.capture_raw), preparation_sha256=state.prepared["preparation_sha256"],
            current_design_result_sha256=pin(state.owner_raw)["sha256"], policy_ref=self.admission.delivery["policy_ref"])

    def bind_operation(self, command):
        """Freeze the original operation identity before its side-effect intent."""
        command = validate_command(command)
        state, _ = _current_state(self.service, self.admission, command)
        return _operation_binding(command, self._binding(state, command))

    def _remember(self, command, value, *, cache=False):
        previous = self.operations.get(command["request_id"])
        need(previous is None or previous[0] == canonical(command), "CURRENT_DESIGN_ECO_REQUEST_ID_BYTES_CONFLICT")
        self.operations[command["request_id"]] = canonical(command), copy.deepcopy(value)
        if cache:
            self.cache[command["wall_unique_id"]] = copy.deepcopy(value)
        return value

    def _unconfirmed_for_wall(self, wall, request_id):
        # This is the existing serial operation-response map, not another
        # ledger or lock. A changed capture does not discharge an old effect.
        for key, (_, value) in self.operations.items():
            facts = (value.get("eco") or {}).get("effects") or {}
            might_have_effect = (value.get("original_eco_result_pin") is not None or facts.get("ECO_called") is True or
                facts.get("original_owner_method_called") is True or
                (value.get("persistence") or {}).get("write_outcome") == "not_confirmed_readback_required" or
                value.get("operation_outcome") == "unknown")
            if (key != request_id and value.get("wall_unique_id") == wall and might_have_effect and
                    operation_outcome(value) != "settled"):
                return key
        return None

    def retain_unconfirmed_operation(self, *, command, owner_receipt=None):
        """Keep a legacy dispatch in the existing map without inventing a binding.

        The injected eight-role Owner supplies the original command from its
        verified freeze. This is not an execution route and performs no read
        or write on the Store. Missing old binding stays explicitly missing.
        """
        need(threading.get_ident() == self.thread, "CURRENT_DESIGN_ECO_ORIGINAL_OWNER_THREAD_REQUIRED")
        self.admission.replay()
        command = validate_command(command)
        need(command["wall_unique_id"] in self.service._walls, "CURRENT_DESIGN_ECO_LEGACY_INSTANCE_NOT_OWNED")
        prior = self.operations.get(command["request_id"])
        need(prior is None or prior[0] == canonical(command), "CURRENT_DESIGN_ECO_REQUEST_ID_BYTES_CONFLICT")
        value = copy.deepcopy(prior[1] if prior is not None else owner_receipt)
        if value is None:
            value = _unavailable(command["wall_unique_id"], "CURRENT_DESIGN_ECO_SAVED_OPERATION_BINDING_UNRECORDED")
        need(type(value) is dict and value.get("wall_unique_id") == command["wall_unique_id"],
             "CURRENT_DESIGN_ECO_SAVED_RECEIPT_INSTANCE_CHANGED")
        if operation_outcome(value) == "settled":
            return self._remember(command, value)
        value.update(operation_outcome="unknown", settlement_metadata_status="unrecorded",
            operation_recovery_reason="CURRENT_DESIGN_ECO_SAVED_OPERATION_BINDING_UNRECORDED")
        value["operation_receipt"] = {"request_id": command["request_id"], "command": copy.deepcopy(command),
            "operation_outcome": "unknown", "recovery_method": "legacy_binding_unrecorded_no_scientific_probe"}
        value["result_acceptance"] = eco_acceptance(value)
        value["accepted_result_refs"] = []
        return self._remember(command, value)

    def read_original_binding(self, *, wall_unique_id, capture_pin, preparation_sha256, current_design_result_sha256):
        """Published original receipts only; no Store, math or live rebind."""
        candidates = [value for _, value in self.operations.values() if value.get("wall_unique_id") == wall_unique_id and
            value.get("capture_pin") == capture_pin and value.get("preparation_sha256") == preparation_sha256 and
            value.get("current_design_result_sha256") == current_design_result_sha256]
        accepted = [value for value in candidates if eco_acceptance(value)["accepted_result_refs"]]
        pins = {canonical(value["original_eco_result_pin"]) for value in accepted}
        need(len(pins) <= 1, "CURRENT_DESIGN_ECO_ORIGINAL_BINDING_RESULT_CONFLICT")
        if accepted:
            return copy.deepcopy(accepted[0])
        if candidates:
            return copy.deepcopy(candidates[0])
        return _unavailable(wall_unique_id, "CURRENT_DESIGN_ECO_ORIGINAL_BINDING_NOT_PUBLISHED")

    def reconcile_operation(self, *, saved_native_binding, owner_receipt=None):
        """Read the exact saved original binding, even after capture changes.

        No scientific method is called. An equal result from another request
        may support later reuse but cannot settle this operation identity.
        """
        need(threading.get_ident() == self.thread, "CURRENT_DESIGN_ECO_ORIGINAL_OWNER_THREAD_REQUIRED")
        self.admission.replay()
        saved = validate_saved_native_binding(saved_native_binding)
        command, binding = saved["command"], saved["binding"]
        state = self.service._walls.get(command["wall_unique_id"])
        need(state is not None and state.component_id == binding["component_id"] and
             state._entry.project["scope"]["component_id"] == binding["component_id"] and
             binding["policy_ref"] == self.admission.delivery["policy_ref"],
             "CURRENT_DESIGN_ECO_SAVED_OPERATION_SCOPE_OR_POLICY_CHANGED")
        prior = self.operations.get(command["request_id"])
        need(prior is None or prior[0] == canonical(command), "CURRENT_DESIGN_ECO_REQUEST_ID_BYTES_CONFLICT")
        receipt = copy.deepcopy(prior[1] if prior is not None else owner_receipt)
        if receipt is not None:
            need(type(receipt) is dict and receipt.get("wall_unique_id") == command["wall_unique_id"],
                 "CURRENT_DESIGN_ECO_SAVED_RECEIPT_INSTANCE_CHANGED")
            if receipt.get("saved_native_binding") is not None:
                need(receipt["saved_native_binding"] == saved, "CURRENT_DESIGN_ECO_SAVED_RECEIPT_BINDING_CHANGED")
            if operation_outcome(receipt) == "settled":
                return self._remember(command, receipt)
        try:
            view = self._store_view(state)
            need(view is not None, "CURRENT_DESIGN_ECO_RESULT_STORE_READ_USE_NOT_BOUND")
            restored = view.restore_original(binding=binding)
            if restored is not None:
                original_command = validate_command(restored["command_raw"])
                if original_command["request_id"] == command["request_id"]:
                    need(original_command == command, "CURRENT_DESIGN_ECO_SAVED_ORIGINAL_COMMAND_CHANGED")
                    value = copy.deepcopy(restored["result"])
                    value.update(original_eco_result_pin=pin(restored["original_result_raw"]), persistence=restored["persistence"])
                    value = _with_operation_facts(value, command, saved, outcome="settled",
                        recovery_method="exact_original_store_binding_and_originating_request_readback")
                    current = (state.prepared is not None and state.capture_raw is not None and state.owner_raw is not None and
                        self._binding(state, command) == binding)
                    return self._remember(command, value, cache=current)
                reason = "CURRENT_DESIGN_ECO_EQUAL_RESULT_HAS_DIFFERENT_ORIGINAL_REQUEST"
            else:
                reason = "CURRENT_DESIGN_ECO_ORIGINAL_OPERATION_RECEIPT_NOT_FOUND"
        except (ValueError, KeyError, TypeError, OSError, RuntimeError) as error:
            reason = _scope_code(error, "CURRENT_DESIGN_ECO_ORIGINAL_OPERATION_READ_UNCONFIRMED")
        value = receipt if receipt is not None else _unavailable(command["wall_unique_id"], reason)
        value.update(request_id=command["request_id"], wall_unique_id=command["wall_unique_id"],
            operation_recovery_reason=reason)
        value = _with_operation_facts(value, command, saved, outcome="unknown",
            recovery_method="exact_original_store_read_unconfirmed")
        return self._remember(command, value)

    def _restore(self, state, command):
        view = self._store_view(state)
        if view is None:
            return None
        restored = view.restore_original(binding=self._binding(state, command))
        if restored is None:
            return None
        value = restored["result"]
        value.update(original_eco_result_pin=pin(restored["original_result_raw"]), persistence=restored["persistence"])
        original_command = validate_command(restored["command_raw"])
        saved = _operation_binding(original_command, self._binding(state, original_command))
        value = _with_operation_facts(value, original_command, saved, outcome="settled",
            recovery_method="original_store_current_binding_readback")
        self.cache[command["wall_unique_id"]] = copy.deepcopy(value)
        self.operations[original_command["request_id"]] = (canonical(original_command), copy.deepcopy(value))
        return value

    def restore_current(self, wall):
        """Startup/accepted A publication: SELECT only on the serial owner."""
        need(threading.get_ident() == self.thread, "CURRENT_DESIGN_ECO_ORIGINAL_OWNER_THREAD_REQUIRED")
        state = self.service._walls.get(wall)
        if state is None or state.prepared is None or state.owner_raw is None:
            return None
        command = {"request_id": "restore-cache", "wall_unique_id": wall,
            "expected_preparation_sha256": state.prepared["preparation_sha256"],
            "expected_current_design_result_sha256": pin(state.owner_raw)["sha256"]}
        state, _ = _current_state(self.service, self.admission, command)
        return self._restore(state, command)

    def read(self, wall):
        # Cached GET: no owner read, qualification, parameter I/O or math.
        value = self.cache.get(wall)
        state = self.service._walls.get(wall)
        if value is None:
            return self._with_readonly_applicability(_unavailable(wall, "CURRENT_DESIGN_ECO_NOT_EXECUTED"), state)
        if value.get("status") == "unavailable":
            return self._with_readonly_applicability(value, state)
        if state is None or state.prepared is None or state.owner_raw is None or (
                state.prepared["preparation_sha256"] != value["preparation_sha256"] or
                pin(state.owner_raw)["sha256"] != value["current_design_result_sha256"] or pin(state.capture_raw) != value["capture_pin"]):
            return self._with_readonly_applicability(_unavailable(wall, "CURRENT_DESIGN_ECO_CACHE_IS_FOR_PREVIOUS_CAPTURE"), state)
        return self._with_readonly_applicability(value, state)

    def execute(self, command):
        command = validate_command(command)
        need(threading.get_ident() == self.thread, "CURRENT_DESIGN_ECO_ORIGINAL_OWNER_THREAD_REQUIRED")
        self.admission.replay()
        self.service._admission.replay()
        previous = self.operations.get(command["request_id"])
        if previous is not None:
            need(previous[0] == canonical(command), "CURRENT_DESIGN_ECO_REQUEST_ID_BYTES_CONFLICT")
            return copy.deepcopy(previous[1])
        state, publication = _current_state(self.service, self.admission, command)
        saved = _operation_binding(command, self._binding(state, command))
        unresolved = self._unconfirmed_for_wall(command["wall_unique_id"], command["request_id"])
        if unresolved is not None:
            value = _unavailable(command["wall_unique_id"], "CURRENT_DESIGN_ECO_PRIOR_OPERATION_UNCONFIRMED")
            value["blocked_by_operation_id"] = unresolved
            value["side_effect_started"] = False
            value = _with_operation_facts(value, command, saved, outcome="settled")
            return self._remember(command, value)
        overlay = self.prepare_readonly_applicability(command["wall_unique_id"])
        if overlay is not None and any(row["assessment_status"] == "assessed" and
                source_mismatch(row["decision"], ("material_specification",)) for row in overlay["slots"]):
            # A known selected-product contradiction refuses the whole new
            # owner dispatch. Historical observations remain readable by GET.
            value = self._with_readonly_applicability(_unavailable(command["wall_unique_id"],
                "CURRENT_DESIGN_ECO_MATERIAL_SPECIFICATION_THICKNESS_MISMATCH"), state)
            return self._remember(command, _with_operation_facts(value, command, saved, outcome="settled"))
        physical = self.dimension_cache.get(command["wall_unique_id"])
        if physical is None or physical["current_component_dimension_eligible"] is not True:
            value = self._with_readonly_applicability(_unavailable(command["wall_unique_id"],
                "CURRENT_DESIGN_ECO_REGISTERED_MATERIAL_DIMENSION_NOT_MATCHED"), state)
            return self._remember(command, _with_operation_facts(value, command, saved, outcome="settled"))
        cached = self.read(command["wall_unique_id"])
        if cached.get("original_eco_result_pin") is not None:
            # A different operation ID does not trigger repeat arithmetic for
            # the same exact accepted native inputs. The original result keeps
            # its own request ID; submitted identity is outer transport data.
            return self._remember(command, _with_operation_facts(cached, command, saved,
                outcome=operation_outcome(cached) if operation_outcome(cached) != "unrecorded" else "unknown"))
        try:
            restored = self._restore(state, command)
        except (ValueError, KeyError, TypeError, OSError, RuntimeError) as error:
            # Never replace an unreadable existing immutable observation with a
            # newly calculated value on the same native input identity.
            value = _unavailable(command["wall_unique_id"], str(error))
            return self._remember(command, _with_operation_facts(value, command, saved, outcome="unknown"))
        if restored is not None:
            return self._remember(command, _with_operation_facts(restored, command, saved, outcome="settled"))
        trace = {"ECO_called": False, "C0_arithmetic_ran": False, "ordinary_parameter_file_writes": 0, "private_price_payloads_read": False}
        try:
            prepared = state.prepared
            template = self.admission.template["project_cost_inputs"]["service_bindings"]
            plan = _owned_plan(capture_raw=state.capture_raw, prepared=prepared,
                capture_ref=publication["capture_ref"], prepared_ref=publication["prepared_ref"],
                policy_ref=self.admission.delivery["policy_ref"], service_bindings=template,
                demolition_member_ids=self.admission.policy["demolition_member_ids"])
            profiles, metadata, source_failures = {}, {}, []
            authority = self.admission.service_reads
            for key, binding in template.items():
                try:
                    from .business_reads import profile_projection_on_owned_service
                    profiles[key] = profile_projection_on_owned_service(binding)
                    trace["private_price_payloads_read"] = True
                    source_hash = binding["profile_ref"]["expected_profile_sha256"]
                    names = [name for name, value in authority.release_files.items() if value["sha256"] == source_hash]
                    need(len(names) == 1, "CURRENT_DESIGN_ECO_ORIGINAL_PROFILE_PIN_REQUIRED")
                    profile = document(authority.read(LOCAL_NAMESPACE + "/" + names[0], authority.release_files[names[0]]))
                    position = [row for row in profile["content"]["positions"] if row["position_id"] == binding["position_id"]]
                    need(len(position) == 1, "CURRENT_DESIGN_ECO_ORIGINAL_PROFILE_POSITION_REQUIRED")
                    metadata[key] = copy.deepcopy(position[0])
                except (ValueError, KeyError, TypeError, OSError) as error:
                    profiles.pop(key, None)
                    source_failures.append({"profile_key": key, "reason": str(error)})
            try:
                bundle, c0_reason = _c0_on_owned_native(self.admission, plan, prepared, publication, trace)
            except (ValueError, KeyError, TypeError, OSError, ArithmeticError) as error:
                # A cost-line or ordinary-parameter gap is local. Final custody
                # replay below still rejects a genuine authority/Source drift.
                bundle, c0_reason = None, _scope_code(error, "CURRENT_DESIGN_INSTALLED_SERVICE_PARAMETER_UNAVAILABLE")
            if bundle is not None:
                plan.update(installed_cost_basis=bundle["installed_cost_basis"], installed_cost_evidence=bundle["installed_cost_evidence"],
                            discount_context=bundle["discount_context"])
                if bundle["discount_context"] is None:
                    plan["owning_scope_unavailable_reasons"]["maintenance"] = bundle.get("maintenance_unavailable_reason", "CURRENT_DESIGN_SIGNED_MAINTENANCE_RATE_NOT_BOUND")
            else:
                plan["owning_scope_unavailable_reasons"].update(initial_installation=c0_reason, maintenance=c0_reason)
            try:
                maintenance = _consume_on_owned_context(admission=self.admission, context=plan["context"],
                    basis=plan["installed_cost_basis"], rate=plan["discount_context"], trace=trace) if bundle is not None else maintenance_unavailable(c0_reason)
            except (ValueError, KeyError, TypeError, OSError, ArithmeticError) as error:
                maintenance = maintenance_unavailable(_scope_code(error, "CURRENT_DESIGN_MAINTENANCE_PARAMETER_UNAVAILABLE"))
            eco = original._empty(prepared["project_context"])
            eco.update(current_project_binding_verified=True, source_refs=copy.deepcopy(plan["source_refs"]))
            eco["consumer_attempts"]["project_cost_owner"].update(resolver_attempted=True, current_owner_binding_verified=True,
                qualification_ref=copy.deepcopy(self.admission.delivery["policy_ref"]))
            eco["consumer_attempts"]["maintenance"]["consumer_attempted"] = bundle is not None
            eco["effects"].update(original_owner_method_called=True, ECO_called=bool(trace["ECO_called"] or trace["C0_arithmetic_ran"]),
                ordinary_parameter_file_writes=trace["ordinary_parameter_file_writes"], private_price_payloads_read=trace["private_price_payloads_read"])
            eco = original._compute(eco, plan, profiles, maintenance)
            trace["ECO_called"] |= eco["effects"]["ECO_called"]
            self.admission.replay()
            state._admission.replay()
            value = {"schema_version": SCHEMA, "status": eco["status"], "reason": None,
                "mode_id": prepared["owner_scope"]["mode_id"], "path_id": prepared["owner_scope"]["path_id"],
                "wall_unique_id": command["wall_unique_id"], "component_id": state.component_id,
                "owner_scope": copy.deepcopy(prepared["owner_scope"]), "capture_pin": pin(state.capture_raw),
                "snapshot_id": prepared["snapshot_id"], "preparation_sha256": prepared["preparation_sha256"],
                "current_design_result_sha256": pin(state.owner_raw)["sha256"], "request_id": command["request_id"],
                "current_design_publication_ref": copy.deepcopy(state.publication_ref), "owning_use": self.admission.receipt(),
                "project_context": copy.deepcopy(prepared["project_context"]), "project_context_id": prepared["project_context_id"],
                "base_binding": copy.deepcopy(prepared["base_binding"]),
                "native_quantities": copy.deepcopy(plan["native_quantity_rows"]), "scaffold_quantity_binding": copy.deepcopy(plan["scaffold_quantity_binding"]),
                "access_events": copy.deepcopy((plan["scaffolding"] or {}).get("events")), "original_service_positions": metadata,
                "source_failures": source_failures, "installed_service_applicability": copy.deepcopy(plan.get("installed_service_applicability", [])),
                "eco": eco, "fixture_only": False, "scientific_ready": False, "stale": False,
                "claim_ceiling": "one_current_native_wall_scenario_early_cost_screening_not_building_LCC_or_selection",
                "collection_aggregation": "independent_wall_scenarios_not_additive"}
            # This is the original owner-authored JSON byte representation,
            # not a reconstruction of any earlier HTTP response. The stored
            # result excludes its own persistence receipt to avoid a hash cycle.
            result_raw = canonical(value)
            value = document(result_raw)
            value["original_eco_result_pin"] = pin(result_raw)
            value["persistence"] = {"status": "unavailable", "reason": "CURRENT_DESIGN_ECO_RESULT_STORE_USE_NOT_BOUND", "Store_written": False}
            try:
                view = self._store_view(state)
                if view is not None:
                    value["persistence"] = view.append_original(command=command, result_raw=result_raw,
                        binding=self._binding(state, command))
            except (ValueError, KeyError, TypeError, OSError, RuntimeError) as error:
                value["persistence"] = {"status": "unavailable", "reason": str(error), "Store_written": None,
                    "write_outcome": "not_confirmed_readback_required", "result_discarded": False}
        except (ValueError, KeyError, TypeError, OSError, ArithmeticError) as error:
            if "eco" in locals():
                trace["ECO_called"] |= eco["effects"].get("ECO_called") is True
            value = _unavailable(command["wall_unique_id"], str(error), trace=trace)
            if trace.get("ECO_called") or trace.get("C0_arithmetic_ran") or trace.get("ordinary_parameter_file_writes"):
                value["persistence"].update(Store_written=None, write_outcome="not_confirmed_readback_required")
        value = _with_operation_facts(value, command, saved)
        return self._remember(command, value, cache=True)


def _bind_on_original_owner(*, original_multiwall_service, admission=None):
    """Private runner startup seam. Public HTTP/Python commands cannot call it."""
    global _CURRENT
    need(_CURRENT is None, "CURRENT_DESIGN_ECO_ORIGINAL_OWNER_ALREADY_BOUND")
    if admission is None:
        admission = CurrentDesignECOAdmission().load()
    value = _BoundECOOwner(original_multiwall_service, admission)
    _CURRENT = value
    return value


def execute_current_design_eco(*, request_id, wall_unique_id, expected_preparation_sha256, expected_current_design_result_sha256):
    command = validate_command({"request_id": request_id, "wall_unique_id": wall_unique_id,
        "expected_preparation_sha256": expected_preparation_sha256,
        "expected_current_design_result_sha256": expected_current_design_result_sha256})
    if _CURRENT is None:
        return _unavailable(wall_unique_id, "CURRENT_DESIGN_ECO_NEW_USE_NOT_BOUND")
    from material_pipeline_integration_r1.registered_source_aliases_r1 import registered_source_read_scope
    with registered_source_read_scope():
        return _CURRENT.execute(command)


def read_current_design_eco(*, wall_unique_id):
    need(type(wall_unique_id) is str and bool(wall_unique_id), "CURRENT_DESIGN_ECO_NATIVE_WALL_ID_REQUIRED")
    value = _CURRENT.read(wall_unique_id) if _CURRENT is not None else _unavailable(wall_unique_id, "CURRENT_DESIGN_ECO_NEW_USE_NOT_BOUND")
    value["read_effects"] = {"read_only": True, "request_triggers_owner_read": False, "ECO_called": False,
        "ENV_called": False, "Store_called": False, "Host_called": False, "LLM_called": False}
    return value
