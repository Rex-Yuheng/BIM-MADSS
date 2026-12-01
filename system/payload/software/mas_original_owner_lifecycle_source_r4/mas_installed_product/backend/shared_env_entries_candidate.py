"""Thin A/B ENV routes over one A1-A3/B4/selected-C direct evaluator.

Session records are immutable DATA and integrity checks only. They create no
runtime session, owner, admitted release, cache, Store namespace or authority.
"""
from __future__ import annotations

import copy

from .shared_env_evaluator_candidate import (
    MODULES, NO_GRANTS, SCHEMA, canonical, digest, evaluate_shared_batch_candidate,
    need, seal, text, validate_context, validate_schedule, verify,
    resolve_C_coverage, terminal_coverage_identity, B4_condition_identity,
    C_selection_source_and_scenario_hash, color_scope_identity,
    object_terminal_coverage_index, C_coverage_comparison_key,
)

SESSION_SCHEMA = "mas-shared-env-session-candidate/0.1-source-proposed"
DELIVERY_SCHEMA = "mas-shared-env-delivery-candidate/0.1-source-proposed"
SHARED_ENV_SCOPE_ID = "path_a_b_shared_A1A3_B4_selected_C_direct_kernel_source_candidate_v2"
# Import compatibility only; this alias resolves to the new selected-C scope.
FOUR_MODULE_SCOPE_ID = SHARED_ENV_SCOPE_ID
PATHS = ("path_a", "path_b")


def prepare_session_candidate(*, session_id: str, workflow_path: str,
                              profile: dict, objects: list) -> dict:
    """Bind an explicit route/session to exact unchanged ENV input bytes."""
    text(session_id, "session_id")
    need(workflow_path in PATHS, "EXPLICIT_PATH_A_OR_B_REQUIRED")
    validate_context(profile)
    need(type(objects) is list and bool(objects), "NONEMPTY_OBJECT_LIST_REQUIRED")
    for obj in objects:
        verify(obj, "object_sha256")
        need(obj.get("context_sha256") == profile["context_sha256"], "OBJECT_CONTEXT_MISMATCH")
    return seal({"schema_version": SESSION_SCHEMA, "session_id": session_id,
                 "mode_id": profile["mode_id"], "workflow_path": workflow_path,
                 "scope_id": FOUR_MODULE_SCOPE_ID, "context_sha256": profile["context_sha256"],
                 "input_sha256": digest({"profile": profile, "objects": objects}),
                 "namespace": [profile["mode_id"], workflow_path, session_id],
                 "qualification": "ordinary_source_session_DATA_not_runtime_session",
                 "no_grants": dict(NO_GRANTS)}, "session_sha256")


def _entry(expected_path: str, *, session: dict, profile: dict, objects: list) -> dict:
    session, profile, objects = copy.deepcopy(session), copy.deepcopy(profile), copy.deepcopy(objects)
    verify(session, "session_sha256")
    need(session.get("schema_version") == SESSION_SCHEMA, "EXACT_SESSION_SCHEMA_REQUIRED")
    need(session.get("workflow_path") == expected_path, "CROSS_PATH_SESSION_REJECTED")
    need(session.get("mode_id") == profile.get("mode_id") == "material_mode", "CROSS_MODE_OR_UNSUPPORTED_MODE_REJECTED")
    need(session.get("scope_id") == FOUR_MODULE_SCOPE_ID and profile.get("included_modules") == list(MODULES),
         "EXACT_FOUR_MODULE_SCOPE_REQUIRED_NO_FALLBACK")
    namespace = [session["mode_id"], expected_path, text(session.get("session_id"), "session_id")]
    need(session.get("namespace") == namespace, "SESSION_NAMESPACE_DRIFT")
    need(session.get("context_sha256") == profile.get("context_sha256") and
         session.get("input_sha256") == digest({"profile": profile, "objects": objects}),
         "SESSION_INPUT_IDENTITY_DRIFT")
    # Both public paths call this exact direct evaluator. No normalization,
    # candidate admission, ECO/SOC dependency, cache substitution, or search.
    result = evaluate_shared_batch_candidate(profile, objects)
    return seal({"schema_version": DELIVERY_SCHEMA, "namespace": namespace,
                 "session_sha256": session["session_sha256"], "scope_id": FOUR_MODULE_SCOPE_ID,
                 "workflow_path": expected_path, "mode_id": session["mode_id"],
                 "ENV_result": result, "ENV_result_sha256": digest(result),
                 "owner_integration": "unconnected_shared_ENV_source_candidate",
                 "no_grants": dict(NO_GRANTS)}, "delivery_sha256")


def evaluate_path_a_env_candidate(*, session: dict, profile: dict, objects: list) -> dict:
    return _entry("path_a", session=session, profile=profile, objects=objects)


def evaluate_path_b_env_candidate(*, session: dict, profile: dict, objects: list) -> dict:
    return _entry("path_b", session=session, profile=profile, objects=objects)


def read_session_result_candidate(*, expected_session: dict, delivery: dict) -> dict:
    """Replay scope, namespace and exact input identity without recalculation."""
    expected_session, delivery = copy.deepcopy(expected_session), copy.deepcopy(delivery)
    verify(expected_session, "session_sha256")
    verify(delivery, "delivery_sha256")
    need(expected_session.get("schema_version") == SESSION_SCHEMA and delivery.get("schema_version") == DELIVERY_SCHEMA,
         "EXACT_SESSION_DELIVERY_SCHEMAS_REQUIRED")
    need(expected_session.get("scope_id") == FOUR_MODULE_SCOPE_ID and
         delivery.get("scope_id") == FOUR_MODULE_SCOPE_ID, "READBACK_EXACT_FOUR_MODULE_SCOPE_REQUIRED")
    need(expected_session.get("mode_id") == "material_mode" and
         expected_session.get("workflow_path") in PATHS and
         expected_session.get("namespace") == [expected_session["mode_id"], expected_session["workflow_path"],
                                               text(expected_session.get("session_id"), "session_id")],
         "EXPECTED_SESSION_NAMESPACE_DRIFT")
    need(delivery.get("session_sha256") == expected_session["session_sha256"] and
         delivery.get("namespace") == expected_session.get("namespace") and
         delivery.get("mode_id") == expected_session.get("mode_id") and
         delivery.get("workflow_path") == expected_session.get("workflow_path"), "CROSS_NAMESPACE_RESULT_REJECTED")
    need(delivery.get("ENV_result_sha256") == digest(delivery.get("ENV_result")), "ENV_RESULT_HASH_DRIFT")
    result = delivery["ENV_result"]
    need(type(result) is dict and result.get("schema_version") == SCHEMA, "READBACK_ENV_SCHEMA_REQUIRED")
    rows = result.get("objects")
    need(type(rows) is list and bool(rows) and type(result.get("object_count")) is int and
         result["object_count"] == len(rows), "READBACK_EXACT_OBJECT_COUNT_REQUIRED")
    input_objects, input_profile = [], None
    for row in rows:
        verify(row, "candidate_sha256")
        profile, obj = row.get("input_context"), row.get("input_object")
        validate_context(profile)
        verify(obj, "object_sha256")
        need(row.get("context_sha256") == profile["context_sha256"] == obj.get("context_sha256") ==
             expected_session.get("context_sha256"), "READBACK_CONTEXT_IDENTITY_DRIFT")
        need(profile.get("mode_id") == expected_session["mode_id"] and
             row.get("object_sha256") == obj["object_sha256"] and row.get("object_id") == obj.get("object_id"),
             "READBACK_OBJECT_IDENTITY_DRIFT")
        expected_identity = {key: obj.get(key) for key in ("document_id", "element_id", "slot_id", "material_id", "record_grain")}
        need(row.get("identity") == expected_identity and row.get("quantity_basis") == obj.get("quantity_basis"),
             "READBACK_GRAIN_OR_QUANTITY_IDENTITY_DRIFT")
        schedule = obj.get("replacement_schedule")
        validate_schedule(schedule, profile, obj["object_id"])
        need(row.get("schedule_sha256") == schedule["schedule_sha256"], "READBACK_SCHEDULE_IDENTITY_DRIFT")
        coverage = resolve_C_coverage(obj)
        terminal = terminal_coverage_identity(profile, obj, coverage)
        conditions = B4_condition_identity(profile, obj, coverage)
        need(row.get("selected_C_modules") == coverage["selected_C_modules"] and
             row.get("C_coverage") == coverage and row.get("C_coverage_sha256") == digest(coverage) and
             row.get("terminal_coverage") == terminal and row.get("coverage_comparison_key") == C_coverage_comparison_key(profile, coverage) and
             row.get("color_pool_key") == C_coverage_comparison_key(profile, coverage) and
             row.get("color_scope_key") == color_scope_identity(profile, terminal) and
             row.get("C_selection_source_and_scenario_hash") == C_selection_source_and_scenario_hash(profile, obj, coverage) and
             row.get("B4_conditions") == conditions and row.get("B4_conditions_sha256") == digest(conditions),
             "READBACK_C_SELECTION_COVERAGE_OR_B4_CONDITIONS_DRIFT")
        need(row.get("included_modules") == ["A1-A3", "B4", *coverage["selected_C_modules"]] and type(row.get("module_totals")) is dict and
             set(row["module_totals"]) == set(MODULES), "READBACK_EXACT_MODULE_SCOPE_REQUIRED")
        need(input_profile is None or canonical(input_profile) == canonical(profile), "READBACK_MIXED_PROFILES_REJECTED")
        input_profile = profile
        input_objects.append(obj)
    need(digest({"profile": input_profile, "objects": input_objects}) == expected_session.get("input_sha256"),
         "READBACK_EXACT_ORDERED_INPUT_SET_MISMATCH")
    need(result.get("object_terminal_coverage") == object_terminal_coverage_index(rows),
         "READBACK_ORDERED_OBJECT_TERMINAL_COVERAGE_DRIFT")
    return copy.deepcopy(result)
