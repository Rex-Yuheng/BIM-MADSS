"""One deterministic, slot-specific calendar for future ENV/ECO owner binding.

Only the existing replacement adapter derives years. The existing shared ENV
schedule validator checks the same per-slot objects consumed by the ECO seam.
Source preparation reads fixed MAS originals; it creates no qualification and
does not read a Construction workspace or calculate an environmental objective.
"""
from __future__ import annotations

import copy
import hashlib
import json
import os
from pathlib import Path
from eco_service_profile import _workspace

from eco_service_intake_candidate.file_custody import HeldFiles
from env_candidate_slot_inputs import _helpers


RUNTIME = ".bounded/mas_product_integrated_closure_r1/product_runtime_r1/"
SCHEMA = "mas-selected-slot-shared-replacement-candidate/0.1-source"
FREEZE_ID = "b77a98c0b9bee5e6f40011172ac47db46fdd682a73828ec747d31f8988bd86f6"
ROLES = ("CORE", "EXTF", "INSL", "INTF")
SOURCES = {
    "freeze": {"relative_path": RUNTIME + "eco_execution_r7/persistence_r1/ORIGINAL_FREEZE_HTTP_R5.json",
        "bytes": 1752852, "sha256": "6a15afb95ae16f56d910c2b9d8db2240b51925b4a784e59db1b4e706a2181274"},
    "scientific_proof": {"relative_path": RUNTIME + "mas/path_b_start_freeze_r1/SCIENTIFIC_INPUT_REUSE_PROOF_R1.json",
        "bytes": 253312, "sha256": "03154916d97f2d8750391039dc2bd904a603f51e899d6e751fa6b6bfdd703003"},
    "project_context": {"relative_path": RUNTIME + "eco_execution_r7/persistence_r1/ORIGINAL_PROJECT_CONTEXT_R5.json",
        "bytes": 1051, "sha256": "cd5bf1d2c7d8e1d9e887e9f9fba3a442f5ca94cab4abd5a0136d17244b432653"},
}
NO_EFFECTS = {"ENV_called": False, "ECO_called": False, "Store_called": False,
              "Store_written": False, "Host_called": False, "LLM_called": False,
              "Start_B_started": False, "formal_search_enabled": False,
              "owner_qualification_created": False, "signature_created": False}


class ReplacementInputError(ValueError):
    pass


def need(condition, code):
    if not condition:
        raise ReplacementInputError(code)


def canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, allow_nan=False,
                      separators=(",", ":")).encode("utf-8")


def digest(value):
    return hashlib.sha256(canonical(value)).hexdigest()


def seal(value, field):
    need(field not in value, "CALENDAR_HASH_FIELD_ALREADY_PRESENT")
    return {**copy.deepcopy(value), field: digest(value)}


def verify(value, field):
    need(type(value) is dict and value.get(field) == digest(
        {key: item for key, item in value.items() if key != field}), "CALENDAR_HASH_DRIFT:" + field)


def fixture_boundary(fixture_root):
    root = Path(os.path.abspath(fixture_root)).resolve()
    need(root.is_dir() and root != _workspace() and _workspace() not in root.parents,
         "REPOSITORY_EXTERNAL_UNIQUE_FIXTURE_REQUIRED")
    marker = json.loads((root / "FIXTURE_BOUNDARY.json").read_bytes())
    need(marker.get("fixture_only") is True and type(marker.get("fixture_id")) is str
         and root.name == marker["fixture_id"], "EXPLICIT_UNIQUE_FIXTURE_MARKER_REQUIRED")
    return root


def _normal_life(raw, binding):
    need(type(raw) is dict, "EXPLICIT_SERVICE_LIFE_REQUIRED")
    kind = raw.get("value_kind")
    need(kind in {"exact_years", "lower_bound_inclusive_years", "unknown"},
         "EXPLICIT_SERVICE_LIFE_KIND_REQUIRED")
    source = {"release_id": binding["release_id"], "member_record_id": binding["member_record_id"],
              "member_sha256": binding["member_sha256"]}
    return {"value_kind": kind, "exact_years": raw.get("exact_years"),
            "minimum_years": raw.get("minimum_years"), "source_ref": source,
            "source_expression": raw.get("meaning"),
            "source_reference": raw.get("source_reference"),
            "source_version": raw.get("source_version"),
            "source_profile_pointer": raw.get("profile_pointer")}


def _derive(raw, adapter):
    kind = raw["value_kind"]
    exact, minimum = raw["exact_years"], raw["minimum_years"]
    if kind == "unknown":
        need(exact is None and minimum is None, "UNKNOWN_SERVICE_LIFE_CANNOT_HAVE_VALUE")
        return None, None, "EXACT_SOURCE_SERVICE_LIFE_UNKNOWN"
    if kind == "exact_years":
        need(type(exact) is int and exact > 0 and minimum is None, "EXACT_SERVICE_LIFE_SHAPE_REQUIRED")
        display = str(exact)
    else:
        need(type(minimum) is int and minimum > 0 and exact is None, "LOWER_BOUND_SERVICE_LIFE_SHAPE_REQUIRED")
        if minimum < 50:
            return None, None, "LOWER_BOUND_DOES_NOT_DETERMINE_FULL_REPLACEMENT_WINDOW"
        display = ">=" + str(minimum)
    # Internal normalization for the unchanged algorithm, not a COL binding or
    # a claim that this generated display string is an original source lexeme.
    algorithm_input = {"schema_version": "construction-ServiceLifeEvidenceBinding/1.1",
        "service_life_value": {"value_kind": kind, "source_display_value": display,
            "unit": "years", "exact_years": exact, "minimum_years": minimum, "maximum_years": None}}
    years, derivation, _ = adapter._derive_service_life_events(algorithm_input, 50)
    need(all(type(year) is int and 0 < year < 50 for year in years), "REPLACEMENT_OUTSIDE_OPEN_50_YEAR_WINDOW")
    return years, derivation, None


def _build(*, freeze_id, project_context_id, scenario, slots, source_refs, fixture_only):
    need(type(freeze_id) is str and len(freeze_id) == 64 and
         all(char in "0123456789abcdef" for char in freeze_id), "EXACT_FREEZE_ID_REQUIRED")
    need(type(project_context_id) is str and project_context_id.startswith("project-context-sha256:")
         and len(project_context_id) == len("project-context-sha256:") + 64
         and all(char in "0123456789abcdef" for char in project_context_id.split(":", 1)[1]),
         "EXACT_PROJECT_CONTEXT_ID_REQUIRED")
    need(type(scenario) is dict and type(scenario.get("study_period_years")) is int
         and scenario["study_period_years"] == 50 and type(scenario.get("material_in_service_start_year")) is int
         and scenario["material_in_service_start_year"] == 0, "EXPLICIT_YEAR_ZERO_50_YEAR_SCENARIO_REQUIRED")
    need(type(slots) is list and len(slots) == 4 and tuple(slot.get("role") for slot in slots) == ROLES,
         "EXACT_FOUR_SELECTED_SLOTS_REQUIRED")
    ids = [slot.get("slot_instance_id") for slot in slots]
    need(all(type(ident) is str and bool(ident) for ident in ids) and len(set(ids)) == 4,
         "UNIQUE_SELECTED_SLOT_IDENTITIES_REQUIRED")
    helpers, helper_pins = _helpers()
    adapter, env = helpers["replacement_schedule_adapter"], helpers["shared_env_evaluator_candidate"]
    context = {"context_sha256": digest({"freeze_id": freeze_id, "project_context_id": project_context_id,
        "scenario": scenario}), "study_period_years": 50}
    prepared, gaps = [], []
    for slot in slots:
        binding = slot["source_binding"]
        life = _normal_life(slot["source_service_life"], binding)
        years, derivation, reason = _derive(life, adapter)
        identity = {"freeze_id": freeze_id, "context_sha256": context["context_sha256"],
                    "slot_instance_id": slot["slot_instance_id"], "source_binding_sha256": digest(binding),
                    "source_service_life": slot["source_service_life"], "source_refs": slot["source_refs"]}
        schedule_id = "MAS_SHARED_SLOT_REPLACEMENT_SOURCE_" + digest(identity)
        current = slot["slot_instance_id"] + "#initial-year=0"
        initial = current
        events = None if years is None else []
        for year in years or []:
            replacement = slot["slot_instance_id"] + "#replacement-year=" + str(year)
            events.append({"event_id": schedule_id + "#event-year=" + str(year), "year": year,
                           "retired_cohort_id": current, "replacement_cohort_id": replacement})
            current = replacement
        identity_raw = canonical(identity)
        schedule = seal({"schema_version": "mas-replacement-event-schedule/1.0",
            "schedule_id": schedule_id, "object_id": slot["slot_instance_id"],
            "context_sha256": context["context_sha256"], "study_period_years": 50,
            "status": "unavailable" if reason else "complete", "reason": reason,
            "service_life": life, "events": events, "initial_cohort_id": initial,
            "final_cohort_id": current, "calendar_derivation": derivation,
            "source_ref": {"evidence_kind": "mas_replacement_schedule", "record_id": schedule_id,
                "bytes": len(identity_raw), "sha256": hashlib.sha256(identity_raw).hexdigest()},
            "year_50_replacement_allowed": False, "fixture_only": fixture_only,
            "candidate_only": True, "scientific_ready": False}, "schedule_sha256")
        env_events, env_reason = env.validate_schedule(schedule, context, slot["slot_instance_id"])
        need(env_reason == reason and (reason is not None or [event["year"] for event in env_events] == years),
             "SHARED_ENV_CALENDAR_VALIDATION_DRIFT")
        if reason:
            gaps.append({"slot_instance_id": slot["slot_instance_id"], "role": slot["role"], "reason": reason})
        prepared.append({**copy.deepcopy(slot), "schedule": schedule,
                         "event_years": years, "calendar_status": schedule["status"]})
    identity = {"freeze_id": freeze_id, "project_context_id": project_context_id,
                "slot_schedule_refs": [schedule_ref(row["schedule"]) for row in prepared]}
    shared_id = "MAS_SHARED_SELECTED_SLOT_REPLACEMENT_SOURCE_" + digest(identity)
    events = []
    for year in sorted({year for slot in prepared for year in slot["event_years"] or []}):
        affected = []
        for slot in prepared:
            for event in slot["schedule"]["events"] or []:
                if event["year"] == year:
                    affected.append({"slot_instance_id": slot["slot_instance_id"], "role": slot["role"],
                        "member_record_id": slot["source_binding"]["member_record_id"],
                        "slot_schedule_ref": schedule_ref(slot["schedule"]), "slot_event_id": event["event_id"]})
        events.append({"event_id": shared_id + "#event-year=" + str(year), "event_year": year,
                       "affected_slots": affected})
    return seal({"schema_version": SCHEMA, "schedule_id": shared_id, "freeze_id": freeze_id,
        "project_context_id": project_context_id, "calendar_context": context, "scenario": copy.deepcopy(scenario),
        "study_period_years": 50, "initial_year": 0, "year_50_replacement_allowed": False,
        "end_of_study": {"year": 50, "is_replacement": False,
                         "kind": "modeled_retirement_of_remaining_product_not_exact_RSL"},
        "calendar_status": "unavailable" if gaps else "complete", "slots": prepared,
        "known_events": events, "unavailable_slots": gaps,
        "shared_consumers": ["environmental_performance_screening_agent:B4",
                             "economic_performance_screening_agent:replacement_expenditure"],
        "environmental_agent_derived_schedule": False, "economic_agent_derived_schedule": False,
        "generated_by": "replacement_schedule_adapter", "source_refs": copy.deepcopy(source_refs),
        "algorithm_source_refs": helper_pins,
        "candidate_only": True, "fixture_only": fixture_only, "scientific_ready": False,
        "owner_execution_qualified": False, "formal_result_created": False,
        "conditions_are_retained_not_new_ECO_use_permission": True,
        "context_is_source_join_candidate_not_replacement_of_original_ENV_context": True,
        "effects": copy.deepcopy(NO_EFFECTS)}, "schedule_sha256")


def schedule_ref(schedule):
    return {"schedule_id": schedule["schedule_id"], "schedule_sha256": schedule["schedule_sha256"]}


def generate_shared_schedule_fixture(*, fixture_root, freeze_id, project_context_id, scenario, selected_slots):
    """Raw arguments are supported only under an explicit external fixture root."""
    fixture_boundary(fixture_root)
    return _build(freeze_id=freeze_id, project_context_id=project_context_id, scenario=scenario,
                  slots=selected_slots, source_refs=[{"fixture_only": True}], fixture_only=True)


def prepare_current_shared_schedule_source_candidate():
    """Author from exact retained MAS bytes; no API, Store, price, or owner call."""
    with HeldFiles(_workspace(), [pin["relative_path"] for pin in SOURCES.values()]) as held:
        records = {}
        for key, pin in SOURCES.items():
            raw = held.raw[pin["relative_path"]]
            need(len(raw) == pin["bytes"] and hashlib.sha256(raw).hexdigest() == pin["sha256"],
                 "FIXED_MAS_SOURCE_PIN_MISMATCH:" + key)
            records[key] = json.loads(raw)
        freeze, proof, project = (records[key] for key in ("freeze", "scientific_proof", "project_context"))
        actual = freeze["actual_inputs"]
        need(freeze["freeze_id"] == freeze["input_sha256"] == digest(actual) == FREEZE_ID
             and freeze["fixture_only"] is False and proof["input_sha256"] == FREEZE_ID,
             "EXACT_CURRENT_FROZEN_SOURCE_IDENTITY_REQUIRED")
        need(project["context_id"] == "project-context-sha256:" + digest(project["context"]),
             "EXACT_RETAINED_PROJECT_CONTEXT_REQUIRED")
        slots = []
        for slot in actual["slots"]:
            matches = [(index, row) for index, row in enumerate(proof["members"])
                       if row["member_record_id"] == slot["source_binding"]["member_record_id"]]
            need(len(matches) == 1, "ONE_SELECTED_MEMBER_PROOF_REQUIRED")
            index, original = matches[0]
            vector = original["scientific_vector"]
            need(original["role"] == slot["role"] and original["scientific_differences"] == []
                 and vector["source_binding"] == slot["source_binding"], "EXACT_SELECTED_SOURCE_PROOF_REQUIRED")
            slots.append({"role": slot["role"], "slot_instance_id": slot["slot_instance_id"],
                "source_binding": copy.deepcopy(slot["source_binding"]),
                "source_service_life": copy.deepcopy(vector["service_life"]),
                "retained_original_event_years": copy.deepcopy(vector["replacement_event_years"]),
                "retained_project_use_conditions": copy.deepcopy(
                    original["observation_and_permission_boundary"]["retained_project_use_conditions"]),
                "original_ENV_result_ref": copy.deepcopy(original["original_result_reference"]),
                "scientific_proof_pointer": "/members/" + str(index),
                "source_refs": [copy.deepcopy(SOURCES["scientific_proof"]), copy.deepcopy(SOURCES["freeze"])]})
        result = _build(freeze_id=FREEZE_ID, project_context_id=project["context_id"],
            scenario=actual["scenario"], slots=slots, source_refs=list(SOURCES.values()), fixture_only=False)
        need(all(row["event_years"] == row["retained_original_event_years"] for row in result["slots"]),
             "ORIGINAL_ENV_REPLACEMENT_EVENT_DRIFT")
        return result
