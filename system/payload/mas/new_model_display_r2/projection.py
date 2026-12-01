"""Project independently accepted wall transports; never combine assessments.

Observed wall associations remain observational. Only each published owner's
actual scope and original result references identify its accepted calculation.
The original five-view consumer retains the numerical/range/colour checks.
"""
from __future__ import annotations

import copy
import hashlib
import json

from material_dimension_identity_r1 import mask_display_for_dimension

from new_model_display_r1.projection import (
    canonical, project_current_design, project_current_design_fixture,
)

TRANSPORT = "mas-current-design-read-transport/0.1-source"
COLLECTION = "mas-current-design-collection-read/0.1-source"
DISPLAY = "mas-current-design-collection-display/0.1-source"
READ_EFFECTS = {"read_only": True, "ENV_called": False, "ECO_called": False,
                "Store_written": False, "Agent_called": False, "LLM_called": False}


def need(value, reason):
    if not value:
        raise ValueError(reason)


def original(value, name):
    text, pin = value.get(name + "_raw_utf8"), value.get(name + "_pin")
    need(type(text) is str and type(pin) is dict, "WALL_DISPLAY_ORIGINAL_BYTES_REQUIRED")
    raw = text.encode("utf-8")
    need(len(raw) == pin.get("bytes") and hashlib.sha256(raw).hexdigest() == pin.get("sha256"),
         "WALL_DISPLAY_ORIGINAL_PIN_MISMATCH")
    return raw


def _state(value, *, fixture):
    need(type(value) is dict and value.get("schema_version") == TRANSPORT,
         "WALL_DISPLAY_ORIGINAL_TRANSPORT_REQUIRED")
    effects = value.get("effects")
    need(type(effects) is dict and all(effects.get(key) is expected for key, expected in READ_EFFECTS.items()),
         "WALL_DISPLAY_READ_ONLY_TRANSPORT_REQUIRED")
    prepared = value.get("preparation")
    need(prepared is None or type(prepared) is dict and prepared.get("fixture_only") is fixture,
         "WALL_DISPLAY_PREPARATION_FIXTURE_MODE_MISMATCH")
    result = {"status": value.get("status", "unavailable"), "reason": value.get("reason"),
        "display": None, "current_design": None, "preparation": copy.deepcopy(value.get("preparation")),
        "capture_pin": copy.deepcopy(value.get("capture_pin")),
        "owner_pin": copy.deepcopy(value.get("owner_pin")),
        "owner_observations": copy.deepcopy(value.get("owner_observations")),
        "material_thickness_applicability": copy.deepcopy(value.get("material_thickness_applicability")),
        "material_dimension_identity": copy.deepcopy(value.get("material_dimension_identity")),
        "current_design_qualification": copy.deepcopy(value.get("current_design_qualification")),
        "read_starts_calculation": False}
    capture = None
    if value.get("capture_raw_utf8") is not None:
        capture_raw = original(value, "capture")
        capture = json.loads(capture_raw)
        need(type(capture) is dict, "WALL_DISPLAY_CAPTURE_OBJECT_REQUIRED")
        need(capture.get("fixture_only", False) is fixture, "WALL_DISPLAY_CAPTURE_FIXTURE_MODE_MISMATCH")
        result["capture_raw_utf8"] = value["capture_raw_utf8"]
    if value.get("owner_raw_utf8") is None:
        return result, capture
    need(capture is not None, "WALL_DISPLAY_CAPTURE_REQUIRED_FOR_RESULT")
    owner_raw = original(value, "owner")
    projector = project_current_design_fixture if fixture else project_current_design
    display = projector(capture_raw=capture_raw, owner_raw=owner_raw)
    dimension = value.get("material_dimension_identity")
    need(type(dimension) is dict and dimension.get("schema_version") == "mas-current-design-material-dimension-identity/0.1-source",
        "CURRENT_MATERIAL_DIMENSION_OWNER_OVERLAY_REQUIRED")
    display = mask_display_for_dimension(display, dimension)
    qualification = value.get("current_design_qualification")
    owner_unavailable = value.get("status") == "unavailable" or (type(qualification) is dict and
        qualification.get("eligibility", {}).get("independent_env_eligible") is False)
    physical_failure = next((row for row in dimension["slots"] if row["dimension_eligible"] is not True), None)
    owner_unavailable = owner_unavailable or physical_failure is not None or dimension["result_binding_current"] is not True
    result.update(status="unavailable" if owner_unavailable else display["status"],
                  reason=(physical_failure["reason_code"] if physical_failure else value.get("reason") or
                    (qualification.get("reason") if type(qualification) is dict else None) or "CURRENT_MATERIAL_RESULT_BINDING_STALE") if owner_unavailable else None,
                  display=display, current_design=json.loads(owner_raw))
    return result, capture


def unavailable_state(reason):
    return {"status": "unavailable", "reason": reason, "display": None,
        "current_design": None, "preparation": None, "capture_pin": None,
        "owner_pin": None, "owner_observations": None, "read_starts_calculation": False}


def _entry(row, *, fixture):
    result = {key: copy.deepcopy(row.get(key)) for key in (
        "wall_unique_id", "observed_component_scope_id", "component_id", "owner_scope",
        "publication_ref", "predecessor_publication_ref")}
    try:
        state, capture = _state(row.get("transport"), fixture=fixture)
        prepared, owner = state.get("preparation"), state.get("current_design")
        scope = row.get("owner_scope")
        need(type(scope) is dict and type(row.get("component_id")) is str and
             bool(row["component_id"]) and scope.get("component_id") == row["component_id"] and
             scope.get("mode_id") == "material_mode" and scope.get("path_id") == "Path_A",
             "WALL_DISPLAY_ACTUAL_OWNER_COMPONENT_SCOPE_REQUIRED")
        # A native association cannot stand in for an accepted owner scope.
        for source in (prepared, owner):
            if source is not None:
                need(type(source) is dict and source.get("owner_scope") == scope,
                     "WALL_DISPLAY_OWNER_SCOPE_JOIN_MISMATCH")
        if state["status"] == "unavailable" and capture is None and prepared is None:
            result["state"] = state
            return result
        observation = capture.get("observation", {}) if capture else (prepared or {}).get("native_binding", {})
        need(type(observation) is dict and type(observation.get("wall")) is dict and
             observation["wall"].get("unique_id") == row["wall_unique_id"],
             "WALL_DISPLAY_NATIVE_WALL_JOIN_MISMATCH")
        association = observation.get("native_association")
        if association is not None:
            need(type(association) is dict and association.get("wall_unique_id") == row["wall_unique_id"] and
                 association.get("observed_component_scope_id") == row.get("observed_component_scope_id"),
                 "WALL_DISPLAY_OBSERVED_ASSOCIATION_MISMATCH")
        result["state"] = state
    except (ValueError, TypeError, KeyError, UnicodeError) as error:
        result["state"] = unavailable_state(str(error))
    return result


def _project(value, *, fixture):
    need(type(value) is dict and value.get("schema_version") == COLLECTION,
         "WALL_COLLECTION_OWNER_SCHEMA_REQUIRED")
    need(value.get("maximum_walls") == 3 and type(value.get("walls")) is list and
         len(value["walls"]) <= value["maximum_walls"], "WALL_COLLECTION_BOUNDED_WALL_LIST_REQUIRED")
    effects = value.get("effects", {})
    need(type(effects) is dict and all(effects.get(key) is expected for key, expected in READ_EFFECTS.items()),
         "WALL_COLLECTION_READ_ONLY_EFFECTS_REQUIRED")
    rows = value["walls"]
    ids = [row.get("wall_unique_id") for row in rows if type(row) is dict]
    need(len(ids) == len(rows) and all(type(name) is str and name for name in ids) and
         len(set(ids)) == len(ids), "WALL_COLLECTION_DISTINCT_NATIVE_WALLS_REQUIRED")
    walls = [_entry(row, fixture=fixture) for row in rows]

    # These joins prevent one wall's accepted identity from being displayed for
    # another. They do not calculate or issue scientific admission.
    seen = {"scope": {}, "slot": {}, "result": {}}
    conflicts = set()
    document = None
    for index, row in enumerate(walls):
        state = row["state"]
        if state["status"] == "unavailable" and state.get("display") is None:
            continue
        packet, prepared = state.get("display"), state.get("preparation") or {}
        native = (packet or {}).get("document") or prepared.get("native_binding", {}).get("document")
        if native is not None:
            identity = (native.get("unique_id"), native.get("path"))
            if document is None:
                document = identity
            elif identity != document:
                conflicts.add(index)
        identities = [("scope", row["component_id"])]
        for binding in (packet or {}).get("native_bindings", []):
            identities.append(("slot", binding["slot_instance_id"]))
            reference = binding.get("result_reference")
            if reference:
                identities.append(("result", (reference.get("result_id"), reference.get("result_sha256"))))
        for kind, key in identities:
            prior = seen[kind].get(key)
            if prior is not None and prior != index:
                conflicts.update((prior, index))
            else:
                seen[kind][key] = index
    for index in conflicts:
        walls[index]["state"] = unavailable_state("WALL_COLLECTION_INDEPENDENT_IDENTITY_OR_DOCUMENT_CONFLICT")

    complete = [row for row in walls if row["state"]["status"] == "complete"]
    available = [row for row in walls if row["state"].get("display") is not None]
    status = "complete" if walls and len(complete) == len(walls) else "partial" if available else "unavailable"
    return {"schema_version": DISPLAY, "status": status, "fixture_only": fixture,
        "maximum_walls": value["maximum_walls"], "walls": walls,
        "default_wall_unique_id": value.get("default_wall_unique_id"),
        "shared_ECO": copy.deepcopy(value.get("shared_ECO")),
        "reason": value.get("reason"), "effects": copy.deepcopy(effects),
        "owner_observations": copy.deepcopy(value.get("owner_observations")),
        "cross_wall_ENV_sum_performed": False, "shared_ECO_multiplied_by_wall_count": False,
        "observed_scope_is_scientific_admission": False, "read_starts_calculation": False}


def project_collection(value):
    return _project(value, fixture=False)


def project_collection_fixture(value):
    return _project(value, fixture=True)
