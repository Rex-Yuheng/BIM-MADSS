"""Read-only slot masking over original, exactly joined owner publications.

The original calculation and its bytes remain historical facts. This consumer
copies only still-applicable slot views; it cannot grant a whole-wall use,
change an owning decision, calculate a value or select a different wall.
"""
import copy
import hashlib

from .contracts import canonical, digest, need, strict

COLLECTION = "mas-current-design-collection-display/0.1-source"
TRANSPORT = "mas-current-design-read-transport/0.1-source"
ROLES = ("COMPONENT", "CORE", "EXTF", "INSL", "INTF")
THICKNESS_REASONS = {
    "CURRENT_DESIGN_ENV_MATERIAL_SPECIFICATION_THICKNESS_MISMATCH",
    "CURRENT_DESIGN_ENV_SOURCE_APPLICATION_THICKNESS_MISMATCH",
    "CURRENT_DESIGN_ENV_THICKNESS_APPLICABILITY_PENDING",
}


def _original(state, name):
    text = state.get(name + "_raw_utf8")
    if name == "owner" and text is None:
        owner = state.get("current_design")
        need(type(owner) is dict, "CLIENT_PARTIAL_ORIGINAL_OWNER_REQUIRED")
        raw = canonical(owner)
    else:
        need(type(text) is str, "CLIENT_PARTIAL_ORIGINAL_BYTES_REQUIRED")
        raw = text.encode("utf-8")
    reference = state.get(name + "_pin")
    need(type(reference) is dict and reference.get("bytes") == len(raw),
         "CLIENT_PARTIAL_ORIGINAL_PIN_MISMATCH")
    # Owner canonical reconstruction is permitted only when its original byte
    # SHA and count agree. Capture keeps its original textual representation.
    need(reference["sha256"] == hashlib.sha256(raw).hexdigest(),
         "CLIENT_PARTIAL_ORIGINAL_PIN_MISMATCH")
    return raw, strict(raw)


def select_wall_state(collection, wall_uid):
    need(type(collection) is dict and collection.get("schema_version") == COLLECTION
         and collection.get("maximum_walls") == 3, "CLIENT_PARTIAL_ORIGINAL_COLLECTION_REQUIRED")
    walls = collection.get("walls")
    need(type(walls) is list and 1 <= len(walls) <= 3 and all(type(row) is dict for row in walls),
         "CLIENT_PARTIAL_BOUNDED_COLLECTION_REQUIRED")
    ids = [row.get("wall_unique_id") for row in walls]
    need(all(type(uid) is str and uid for uid in ids) and len(set(ids)) == len(ids),
         "CLIENT_PARTIAL_DISTINCT_WALLS_REQUIRED")
    selected = [row for row in walls if row["wall_unique_id"] == wall_uid]
    need(len(selected) == 1, "CLIENT_PARTIAL_EXACT_SELECTED_WALL_REQUIRED")
    effects = collection.get("effects")
    need(type(effects) is dict and effects.get("read_only") is True and all(
         effects.get(key) is False for key in ("ENV_called", "ECO_called", "Store_written", "Agent_called", "LLM_called")),
         "CLIENT_PARTIAL_READ_ONLY_COLLECTION_REQUIRED")
    row, state = selected[0], copy.deepcopy(selected[0].get("state"))
    need(type(state) is dict and state.get("read_starts_calculation") is False,
         "CLIENT_PARTIAL_READ_ONLY_WALL_STATE_REQUIRED")
    _, capture = _original(state, "capture")
    _, owner = _original(state, "owner")
    observation = capture["observation"]
    association, scope = observation.get("native_association", {}), row.get("owner_scope")
    need(observation["wall"]["unique_id"] == wall_uid and association.get("wall_unique_id") == wall_uid
         and association.get("document_unique_id") == observation["document"]["unique_id"]
         and association.get("observed_component_scope_id") == row.get("observed_component_scope_id"),
         "CLIENT_PARTIAL_NATIVE_WALL_ASSOCIATION_MISMATCH")
    need(type(scope) is dict and scope.get("mode_id") == "material_mode" and scope.get("path_id") == "Path_A"
         and bool(row.get("component_id")) and scope.get("component_id") == row["component_id"]
         and owner.get("owner_scope") == scope and state.get("preparation", {}).get("owner_scope") == scope,
         "CLIENT_PARTIAL_EXACT_OWNER_SCOPE_REQUIRED")
    need(state.get("current_design") == owner, "CLIENT_PARTIAL_PARSED_OWNER_DRIFT")
    return {**state, "schema_version": TRANSPORT, "effects": copy.deepcopy(effects)}


def project_current_read(transport, *, capture_raw, owner_raw, original_projection):
    base = original_projection(capture_raw=capture_raw, owner_raw=owner_raw)
    need(transport.get("display") == base, "CLIENT_PARTIAL_ORIGINAL_DISPLAY_DRIFT")
    overlay, qualification = (transport.get(name) for name in
        ("material_thickness_applicability", "current_design_qualification"))
    if overlay is None and qualification is None and transport.get("status") != "unavailable":
        return base  # Preserve successful pre-overlay presentation semantics.
    need(type(overlay) is dict and overlay.get("schema_version") == "mas-current-design-thickness-applicability/0.1-source"
         and overlay.get("fixture_only") is False and type(qualification) is dict
         and qualification.get("schema_version") == "mas-current-design-thickness-qualification-overlay/0.1-source",
         "CLIENT_PARTIAL_EXACT_CURRENT_USE_OVERLAY_REQUIRED")
    capture, owner = strict(capture_raw), strict(owner_raw)
    expected = {"capture_pin": transport["capture_pin"], "wall_unique_id": base["wall"]["unique_id"],
        "preparation_sha256": owner["preparation_sha256"],
        "current_design_result_sha256": transport["owner_pin"]["sha256"]}
    for decision in (overlay, qualification):
        need(all(decision.get(key) == value for key, value in expected.items()),
             "CLIENT_PARTIAL_OVERLAY_IDENTITY_DRIFT")
        need(decision.get("scientific_ready") is False and decision.get("read_effects", {}).get("read_only") is True
             and all(decision["read_effects"].get(key) is False for key in
                ("ENV_called", "ECO_called", "Host_called", "Store_called", "Store_written", "LLM_called", "Start_B_started")),
             "CLIENT_PARTIAL_OVERLAY_READ_BOUNDARY_DRIFT")
    need(overlay.get("snapshot_id") == base["snapshot_id"] and overlay.get("current_design_id") == base["current_design_id"]
         and overlay.get("base_binding") == capture["observation"]["native_association"]["common_base_binding"],
         "CLIENT_PARTIAL_OVERLAY_DESIGN_OR_BASE_DRIFT")
    need(qualification.get("qualification_created") is False and qualification.get("existing_ENV_result_retained") is True
         and overlay.get("candidate_admission_created") is False and overlay.get("formal_search_runtime_enabled") is False
         and overlay.get("existing_ENV_result_bytes_changed") is False and overlay.get("existing_ECO_result_bytes_changed") is False,
         "CLIENT_PARTIAL_OVERLAY_CLAIM_BOUNDARY_DRIFT")
    entries = overlay.get("slots")
    need(type(entries) is list and len(entries) == 4 and {entry.get("role") for entry in entries} == set(ROLES[1:]),
         "CLIENT_PARTIAL_EXACT_OVERLAY_SLOTS_REQUIRED")
    masked, assessed = set(), []
    observation = capture["observation"]
    for slot in owner["selected_slots"]:
        rows = [row for row in entries if row.get("role") == slot["role"]]
        need(len(rows) == 1 and all(rows[0].get(key) == slot[key] for key in ("slot_instance_id", "member_record_id")),
             "CLIENT_PARTIAL_OVERLAY_SLOT_JOIN_DRIFT")
        entry = rows[0]
        native = next(row for row in observation["slot_bindings"] if row["role"] == slot["role"])
        layers = [row for row in observation["compound_structure"]["layers"] if row["native_index"] == native["native_layer_index"]]
        need(len(layers) == 1 and entry.get("current_thickness_m_lexeme") == layers[0]["width"]["si"]["lexeme"],
             "CLIENT_PARTIAL_CURRENT_NATIVE_WIDTH_DRIFT")
        decision = entry.get("decision")
        if entry.get("assessment_status") == "not_assessed_here":
            need(decision is None, "CLIENT_PARTIAL_UNASSESSED_SLOT_CANNOT_GRANT_APPLICABILITY")
            continue  # Original qualified result remains at its original grain.
        need(entry.get("assessment_status") == "assessed" and type(decision) is dict
             and decision.get("schema_version") == "mas-thickness-applicability/0.1-source"
             and decision.get("qualification_granted") is False
             and decision.get("current_thickness") == {"unit": "m", "value_lexeme": entry["current_thickness_m_lexeme"]},
             "CLIENT_PARTIAL_CURRENT_SLOT_DECISION_REQUIRED")
        eligibility = decision.get("eligibility")
        need(type(eligibility) is dict and all(type(eligibility.get(key)) is bool for key in
             ("independent_env_eligible", "installed_cost_eligible", "joint_env_eco_eligible", "optimization_thickness_eligible")),
             "CLIENT_PARTIAL_TYPED_ELIGIBILITY_REQUIRED")
        assessed.append(eligibility)
        if eligibility["independent_env_eligible"] is False:
            masked.add(slot["role"])
    expected_eligibility = {key: all(item[key] for item in assessed) for key in
        ("independent_env_eligible", "installed_cost_eligible", "joint_env_eco_eligible", "optimization_thickness_eligible")}
    need(bool(assessed) and overlay.get("eligibility") == qualification.get("eligibility") == expected_eligibility,
         "CLIENT_PARTIAL_OVERLAY_ELIGIBILITY_DRIFT")
    if not masked:
        need(transport.get("status") != "unavailable", "CLIENT_PARTIAL_UNRELATED_GLOBAL_REFUSAL")
        return base
    reason = transport.get("reason")
    need(transport.get("status") == "unavailable" and reason in THICKNESS_REASONS
         and qualification.get("reason") == reason and qualification.get("original_transport_status") == "owner_result",
         "CLIENT_PARTIAL_UNRELATED_GLOBAL_REFUSAL")
    display = copy.deepcopy(base)
    for row in display["panels"]:
        if row["role"] in masked | {"COMPONENT"}:
            row.update(status="unavailable", color=display["grey"], reasons=[reason],
                additive_scope={"status": "unavailable", "reason": reason})
            row.update({key: None for key in ("V", "L", "H", "value_lexeme", "display_value", "range", "marker", "result_references", "module_D")})
    for binding in display["native_bindings"]:
        if binding["role"] in masked:
            binding.update(result_available=False, result_reference=None)
    display.update(status="partial", current_use_projection={
        "schema_version": "mas-current-design-slot-applicability-projection/0.1-source",
        "owner_transport_status": transport["status"], "reason": reason,
        "masked_roles": [role for role in ROLES if role in masked | {"COMPONENT"}],
        "overlay_sha256": digest(overlay), "qualification_sha256": digest(qualification),
        "original_owner_pin": copy.deepcopy(transport["owner_pin"]),
        "original_owner_bytes_changed": False, "qualification_created": False})
    display.pop("projection_sha256")
    display["projection_sha256"] = digest(display)
    return display
