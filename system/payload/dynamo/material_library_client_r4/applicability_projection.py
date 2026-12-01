"""Exact current physical DTO joins and owning pure range/mask replay.

This reader grants no material/ENV/ECO qualification, calculates no assessment,
and never opens releases, a Store or another workspace. Old ENV thickness use
decisions remain an independent mask; physical match cannot override them.
"""
import copy
from decimal import Decimal, InvalidOperation

from .contracts import need, strict
from .thickness_projection import project_current_read as project_thickness_read
from .thickness_projection import select_wall_state

SCHEMA="mas-current-design-material-dimension-identity/0.1-source"
ROLES=("CORE","EXTF","INSL","INTF")
IDENTITY=("mode_id","authority_namespace_id","permanent_object_id","option_version","database_version")


def _metres(value):
    need(type(value) is str,"CLIENT_DIMENSION_NATIVE_WIDTH_LEXEME_REQUIRED")
    try:
        number=Decimal(value)
    except InvalidOperation as error:
        raise ValueError("CLIENT_DIMENSION_NATIVE_WIDTH_LEXEME_REQUIRED") from error
    need(number.is_finite() and number>0,"CLIENT_DIMENSION_POSITIVE_NATIVE_WIDTH_REQUIRED")
    return {"unit":"m","value_lexeme":format(number,"f")}


def _decision_identity(row,*,library,canonical_slot,slot_instance,wall_uid,width):
    need(type(row) is dict and row.get("schema_version")=="mas-material-dimension-identity/0.1-source"
         and row.get("library_identity")==library and set(library)==set(IDENTITY)
         and all(type(library.get(key)) is str and library[key] for key in IDENTITY)
         and library["mode_id"]=="material_mode"
         and row.get("canonical_slot_id")==canonical_slot and row.get("slot_instance_id")==slot_instance
         and row.get("component_instance_id")==wall_uid and row.get("actual_thickness")==_metres(width),
         "CLIENT_DIMENSION_OPTION_INSTANCE_OR_ACTUAL_WIDTH_DRIFT")
    need(row.get("status") in ("match","mismatch","unavailable") and type(row.get("dimension_eligible")) is bool
         and row["dimension_eligible"] is (row["status"]=="match")
         and row.get("qualification_created") is False and row.get("ENV_reference_flow_permission_created") is False
         and row.get("ECO_quote_permission_created") is False
         and row.get("dimension_grain")=="registered_material_application_thickness_only",
         "CLIENT_DIMENSION_TYPED_DECISION_OR_CLAIM_DRIFT")
    if row["status"]=="match":
        registered=row.get("registered_thickness")
        need(row.get("reason") is None and row.get("reason_code") is None
             and type(registered) is dict and registered.get("unit")=="m"
             and _metres(registered.get("value_lexeme")) is not None
             and type(registered.get("source_refs")) is list and bool(registered["source_refs"]),
             "CLIENT_DIMENSION_MATCH_REQUIRES_REGISTERED_PHYSICAL_SOURCE")
    else:
        need(type(row.get("reason_code")) is str and bool(row["reason_code"])
             and type(row.get("reason")) is str and bool(row["reason"]),
             "CLIENT_DIMENSION_UNAVAILABLE_REASON_REQUIRED")


def validate_dimension_identity(transport,*,capture_raw,owner_raw,base,dimension_module,range_builder,component_builder):
    overlay=transport.get("material_dimension_identity")
    need(type(overlay) is dict and overlay.get("schema_version")==SCHEMA,
         "CLIENT_CURRENT_MATERIAL_DIMENSION_DTO_REQUIRED")
    capture,owner,prepared=strict(capture_raw),strict(owner_raw),transport["preparation"]
    observation=capture["observation"]
    wall_uid=observation["wall"]["unique_id"]
    expected={"wall_unique_id":wall_uid,"capture_pin":transport["capture_pin"],
        "preparation_sha256":prepared["preparation_sha256"],"current_design_id":owner["current_design_id"],
        "snapshot_id":owner["snapshot_id"],"base_binding":prepared["base_binding"],
        "current_design_result_sha256":transport["owner_pin"]["sha256"]}
    need(all(overlay.get(key)==value for key,value in expected.items()),"CLIENT_DIMENSION_CAPTURE_OWNER_OR_BASE_JOIN_DRIFT")
    need(overlay.get("qualification_created") is False and overlay.get("scientific_ready") is False
         and overlay.get("bounds_formula_changed") is False and overlay.get("registered_reference_quantity_created") is False
         and overlay.get("pool_contract")=="applicable_candidates_from_user_selected_local_formal_package_exact_manifest",
         "CLIENT_DIMENSION_SCOPE_OR_FORMULA_CLAIM_DRIFT")
    effects=overlay.get("read_effects")
    need(type(effects) is dict and effects.get("read_only") is True and all(effects.get(key) is False for key in
         ("ENV_called","ECO_called","Host_called","Store_called","Store_written","Start_B_started")),
         "CLIENT_DIMENSION_READ_ONLY_EFFECTS_REQUIRED")
    package_current=all(owner.get(key)==prepared.get(key) for key in
        ("capture_pin","preparation_sha256","current_design_id","snapshot_id","base_binding"))
    need(type(overlay.get("result_binding_current")) is bool and overlay["result_binding_current"] is package_current,
         "CLIENT_DIMENSION_CURRENT_PACKAGE_BINDING_DRIFT")
    request_inputs=prepared.get("owner_request_inputs")
    need(type(request_inputs) is list and bool(request_inputs)
         and all(type(row) is dict for row in request_inputs)
         and len({row.get("member_record_id") for row in request_inputs})==len(request_inputs),
         "CLIENT_DIMENSION_EXACT_PUBLIC_OWNER_REQUEST_INPUTS_REQUIRED")
    public_by_member={row["member_record_id"]:row for row in request_inputs}
    slots=overlay.get("slots")
    need(type(slots) is list and len(slots)==4 and {row.get("role") for row in slots}==set(ROLES),
         "CLIENT_DIMENSION_EXACT_SELECTED_SLOT_SET_REQUIRED")
    native_by_role={row["role"]:row for row in observation["slot_bindings"]}
    selected_by_role={row["role"]:row for row in prepared["selected_slots"]}
    thickness=transport.get("material_thickness_applicability") or {}
    for row in slots:
        role=row["role"]
        selected,native=selected_by_role[role],native_by_role[role]
        layers=[layer for layer in observation["compound_structure"]["layers"] if layer["native_index"]==native["native_layer_index"]]
        need(len(layers)==1 and row.get("member_record_id")==selected["member_record_id"]
             and row.get("object_identity")=={key:selected["library_identity"][key] for key in
                ("authority_namespace_id","permanent_object_id","option_version")}
             and row.get("database_version")==selected["library_identity"]["database_version"],
             "CLIENT_DIMENSION_SELECTED_PERMANENT_ID_OR_VERSION_DRIFT")
        _decision_identity(row,library=selected["library_identity"],canonical_slot=selected["canonical_slot_id"],
            slot_instance=selected["slot_instance_id"],wall_uid=wall_uid,width=layers[0]["width"]["si"]["lexeme"])
        public=public_by_member.get(selected["member_record_id"],{})
        current=[result for result in owner["results"] if result.get("slot_instance_id")==selected["slot_instance_id"]
            and result.get("member_record_id")==selected["member_record_id"] and result.get("is_current_member") is True
            and result.get("status")=="available" and result.get("unit")=="kgCO2eq"
            and result.get("read_admission",{}).get("status")=="current_accepted"
            and result.get("object_sha256")==public.get("input_object_sha256")
            and result.get("context_sha256")==public.get("context_sha256")]
        original_selected=[entry for entry in owner["selected_slots"] if entry.get("slot_instance_id")==selected["slot_instance_id"]]
        slot_current=package_current and len(current)==1 and len(original_selected)==1 and original_selected[0].get("library_identity")==selected["library_identity"]
        need(type(row.get("result_binding_current")) is bool and row["result_binding_current"] is slot_current,
             "CLIENT_DIMENSION_CURRENT_SLOT_RESULT_BINDING_DRIFT")
        env_use=public.get("Source62_preparation_passed") is True and public.get("thickness_refusal") is None
        need(type(row.get("environmental_use_eligible")) is bool and row["environmental_use_eligible"] is env_use,
             "CLIENT_DIMENSION_ENV_USE_PUBLIC_PREPARATION_DRIFT")
        old=[entry for entry in thickness.get("slots",[]) if entry.get("role")==role]
        if old and old[0].get("assessment_status")=="assessed" and old[0].get("decision",{}).get("eligibility",{}).get("independent_env_eligible") is False:
            need(row["environmental_use_eligible"] is False,"CLIENT_DIMENSION_CANNOT_OVERRIDE_ENV_THICKNESS_REFUSAL")
    need(type(overlay.get("current_component_dimension_eligible")) is bool and overlay["current_component_dimension_eligible"] is
         all(row["dimension_eligible"] for row in slots),"CLIENT_DIMENSION_COMPONENT_ELIGIBILITY_DRIFT")
    candidates=overlay.get("candidate_dimensions")
    need(type(candidates) is list and len(candidates)==len(request_inputs)
         and bool(candidates),"CLIENT_DIMENSION_EXACT_PREPARED_CANDIDATE_SET_REQUIRED")
    seen=set()
    for row in candidates:
        need(row.get("role") in ROLES and row.get("member_record_id") in public_by_member,
             "CLIENT_DIMENSION_CANDIDATE_MEMBER_JOIN_DRIFT")
        selected=selected_by_role[row["role"]]
        public=public_by_member[row["member_record_id"]]
        key=(row["member_record_id"],row["slot_instance_id"])
        need(key not in seen,"CLIENT_DIMENSION_DUPLICATE_CANDIDATE")
        seen.add(key)
        library=row.get("library_identity")
        need(type(library) is dict and library.get("permanent_object_id")==row["member_record_id"]
             and all(library.get(key)==selected["library_identity"][key] for key in
                ("mode_id","authority_namespace_id","option_version","database_version")),
             "CLIENT_DIMENSION_CANDIDATE_LIBRARY_BASE_DRIFT")
        native=native_by_role[row["role"]]
        layers=[layer for layer in observation["compound_structure"]["layers"] if layer["native_index"]==native["native_layer_index"]]
        _decision_identity(row,library=library,canonical_slot=selected["canonical_slot_id"],
            slot_instance=selected["slot_instance_id"],wall_uid=wall_uid,width=layers[0]["width"]["si"]["lexeme"])
        is_current=row["member_record_id"]==selected["member_record_id"]
        need(row.get("is_current_member") is is_current and row.get("native_quantity_pin")==prepared["capture_pin"]
             and row.get("quantity_grain")=="same_current_captured_slot_native_volume_not_a_new_registered_dimension_reference",
             "CLIENT_DIMENSION_CANDIDATE_QUANTITY_GRAIN_DRIFT")
        env_use=public.get("Source62_preparation_passed") is True and public.get("thickness_refusal") is None
        need(type(row.get("environmental_use_eligible")) is bool and row["environmental_use_eligible"] is env_use,
             "CLIENT_DIMENSION_CANDIDATE_ENV_USE_PUBLIC_PREPARATION_DRIFT")
        accepted=row.get("accepted_result")
        if accepted is not None:
            need(type(accepted) is dict and accepted.get("object_sha256")==public["input_object_sha256"]
                 and accepted.get("context_sha256")==public["context_sha256"],
                 "CLIENT_DIMENSION_CANDIDATE_ACCEPTED_INPUT_OR_CONTEXT_DRIFT")
        if is_current:
            slot=next(slot for slot in slots if slot["role"]==row["role"])
            physical=("schema_version","library_identity","canonical_slot_id","component_instance_id","slot_instance_id",
                "actual_thickness","actual_thickness_original","registered_thickness","status","reason_code","reason",
                "dimension_eligible","comparison","binding_sha256")
            need(all(row.get(key)==slot.get(key) for key in physical),"CLIENT_DIMENSION_CURRENT_SLOT_AND_CANDIDATE_DECISION_DRIFT")
    # The owning fixed helper joins every operand/reference/current_accepted
    # to the exact original owner result, then invokes the original G28 math.
    replayed=dimension_module.replay_candidate_ranges_from_owner(overlay,owner,
        range_builder=range_builder,component_builder=component_builder)
    need(all(overlay.get(key)==value for key,value in replayed.items()),"CLIENT_DIMENSION_RANGE_OR_POOL_REPLAY_DRIFT")
    return overlay


def project_current_read(transport,*,capture_raw,owner_raw,original_projection,dimension_module,range_builder,component_builder):
    base=original_projection(capture_raw=capture_raw,owner_raw=owner_raw)
    overlay=validate_dimension_identity(transport,capture_raw=capture_raw,owner_raw=owner_raw,base=base,
        dimension_module=dimension_module,range_builder=range_builder,component_builder=component_builder)
    publication=dimension_module.mask_display_for_dimension(base,overlay)
    need(transport.get("display")==publication,"CLIENT_DIMENSION_ORIGINAL_PUBLICATION_DISPLAY_DRIFT")
    # Retain the old independent source/application-thickness rule. Derive its
    # own presentation inputs from its exact existing qualification; do not
    # replace that decision with physical match or the new transport reason.
    prior=copy.deepcopy(transport)
    prior["display"]=base
    qualification=prior.get("current_design_qualification")
    old_unavailable=type(qualification) is dict and qualification.get("eligibility",{}).get("independent_env_eligible") is False
    prior["status"]="unavailable" if old_unavailable else "owner_result"
    prior["reason"]=qualification.get("reason") if old_unavailable else None
    thickness_view=project_thickness_read(prior,capture_raw=capture_raw,owner_raw=owner_raw,original_projection=original_projection)
    return dimension_module.mask_display_for_dimension(thickness_view,overlay)
