"""Shared MAS 1.1 envelope, identity, request and dependency contracts."""

from __future__ import annotations

import hashlib
import json
import re
from copy import deepcopy
from typing import Any


ENVELOPE_SCHEMA_VERSION = "mas-message-envelope/1.0"
MESSAGE_TYPES = {
    "evidence_result",
    "evidence_request",
    "review_request",
    "decision",
    "refusal",
    "invalidation",
}
IDENTITY_FIELDS = {
    "case_id",
    "project_snapshot_id",
    "bim_snapshot_id",
    "site_scenario_id",
    "assessment_scenario_id",
    "preference_profile_id",
    "main_component_id",
    "component_scope_id",
    "observed_component_scope_id",
    "construction_family_id",
    "physical_node_id",
    "buildable_assembly_candidate_id",
    "reviewed_buildable_assembly_option_id",
    "project_component_group_id",
    "assessment_context_id",
    "functional_comparability_receipt_id",
    "replacement_event_schedule_id",
    "path_a_comparison_case_id",
    "dataset_binding_candidate_id",
    "candidate_composition_id",
    "candidate_id",
}
FORBIDDEN_GENERIC_IDENTITY_FIELDS = {
    "scenario_id",
    "option_id",
    "package_id",
    "project_scenario_id",
    "formal_library_option_id",
}
ENVELOPE_REQUIRED_FIELDS = {
    "envelope_schema_version",
    "message_id",
    "message_type",
    "producer_id",
    "created_at",
    "correlation_id",
    "input_message_ids",
    "payload_schema_version",
    "payload_identity",
    "assessment_grain",
    "payload_hash",
    "payload",
}
REVIEW_REQUEST_REQUIRED_FIELDS = {
    "review_request_id",
    "requester_id",
    "reviewer_role",
    "object_identity",
    "question",
    "trigger_reasons",
    "evidence_refs",
    "affected_uses",
    "blocking_scope",
    "continuation_policy",
    "batch_id",
    "needed_by_stage",
    "review_status",
    "decision_ref",
}
DEPENDENCY_REQUIRED_FIELDS = {
    "input_message_ids",
    "input_payload_hashes",
    "dependency_dimensions",
    "method_versions",
    "profile_versions",
    "identity_refs",
}


class ContractViolation(ValueError):
    """Fail-closed current-contract violation."""


def canonical_json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def hash_payload(payload: Any) -> str:
    digest = hashlib.sha256(canonical_json(payload).encode("utf-8")).hexdigest()
    return f"sha256:{digest}"


def _require(condition: bool, message: str) -> None:
    if not condition:
        raise ContractViolation(message)


def validate_identity(identity: dict[str, Any]) -> None:
    _require(isinstance(identity, dict) and bool(identity), "payload_identity_required")
    fields = set(identity)
    forbidden = fields & FORBIDDEN_GENERIC_IDENTITY_FIELDS
    _require(not forbidden, f"generic_identity_forbidden:{sorted(forbidden)}")
    unknown = fields - IDENTITY_FIELDS
    _require(not unknown, f"unknown_identity_namespace:{sorted(unknown)}")
    _require(
        all(isinstance(value, str) and value.strip() for value in identity.values()),
        "identity_values_must_be_nonempty_strings",
    )


def validate_dependency_manifest(manifest: dict[str, Any]) -> None:
    _require(isinstance(manifest, dict), "dependency_manifest_must_be_object")
    _require(
        set(manifest) >= DEPENDENCY_REQUIRED_FIELDS,
        f"dependency_manifest_missing:{sorted(DEPENDENCY_REQUIRED_FIELDS - set(manifest))}",
    )
    for name in DEPENDENCY_REQUIRED_FIELDS:
        _require(isinstance(manifest[name], list), f"dependency_manifest_list:{name}")
    _require(
        len(manifest["input_message_ids"]) == len(manifest["input_payload_hashes"]),
        "dependency_input_hash_cardinality",
    )
    _require(
        len(manifest["input_message_ids"])
        == len(set(manifest["input_message_ids"])),
        "dependency_input_message_ids_must_be_unique",
    )
    _require(
        all(
            isinstance(item, str) and item.startswith("sha256:") and len(item) == 71
            for item in manifest["input_payload_hashes"]
        ),
        "dependency_input_payload_hash_format",
    )
    for name in ("dependency_dimensions", "method_versions", "profile_versions", "identity_refs"):
        _require(
            all(isinstance(item, str) and bool(item.strip()) for item in manifest[name]),
            f"dependency_manifest_nonempty_strings:{name}",
        )


def _contains_key(value: Any, forbidden_keys: set[str]) -> bool:
    if isinstance(value, dict):
        return bool(set(value) & forbidden_keys) or any(
            _contains_key(item, forbidden_keys) for item in value.values()
        )
    if isinstance(value, list):
        return any(_contains_key(item, forbidden_keys) for item in value)
    return False


def _validate_project_intake_payload(payload: dict[str, Any]) -> None:
    required = {
        "schema_version",
        "payload_identity",
        "requested_mode",
        "case_authenticity",
        "source_evidence_refs",
        "missing_inputs",
        "warnings",
        "evidence_requests",
        "continuation_policy",
        "formal_case_admission",
        "claim_ceiling",
    }
    _require(required <= set(payload), "project_intake_fields_required")
    validate_identity(payload["payload_identity"])
    _require(
        payload["requested_mode"]
        in {"path_a_quick_feedback", "path_b_joint_tradeoff"},
        "project_intake_requested_mode",
    )
    _require(
        payload["case_authenticity"] == "fixture_only"
        and payload["formal_case_admission"] is False
        and payload["claim_ceiling"] == "fixture_mechanism_only",
        "project_intake_fixture_claim_ceiling",
    )
    _require(
        isinstance(payload["source_evidence_refs"], list)
        and bool(payload["source_evidence_refs"])
        and isinstance(payload["missing_inputs"], list)
        and isinstance(payload["warnings"], list)
        and isinstance(payload["evidence_requests"], list),
        "project_intake_typed_lists",
    )
    for request in payload["evidence_requests"]:
        validate_evidence_request(request)
        _require(
            request["object_identity"] == payload["payload_identity"],
            "project_intake_request_identity_mismatch",
        )
    _require(
        not _contains_key(payload, {"human_review_required", "global_blocking"}),
        "project_intake_global_gate_forbidden",
    )


def _validate_social_payload(payload: dict[str, Any]) -> None:
    required = {
        "schema_version",
        "assessment_grain",
        "diagnostics",
        "review_gate_evidence",
        "active_diagnostic_ids",
        "deferred_diagnostic_ids",
        "optimization_objective",
        "aggregate_social_score",
        "constraint_decision_owner",
        "claim_ceiling",
    }
    _require(required <= set(payload), "social_result_fields_required")
    _require(
        payload["active_diagnostic_ids"]
        == ["thermal_risk", "visual_daylight_potential"],
        "social_active_diagnostic_set",
    )
    _require(
        payload["deferred_diagnostic_ids"] == ["acoustic_potential"],
        "social_deferred_diagnostic_set",
    )
    _require(
        payload["optimization_objective"] is False
        and payload["aggregate_social_score"] is None,
        "social_score_or_objective_forbidden",
    )
    diagnostics = payload["diagnostics"]
    _require(
        isinstance(diagnostics, list) and len(diagnostics) == 3,
        "social_three_diagnostics_required",
    )
    by_id = {
        item.get("diagnostic_id"): item
        for item in diagnostics
        if isinstance(item, dict)
    }
    _require(
        set(by_id)
        == {"thermal_risk", "visual_daylight_potential", "acoustic_potential"},
        "social_exact_diagnostic_set",
    )
    diagnostic_required = {
        "diagnostic_id",
        "assessment_grain",
        "result_status",
        "raw_diagnostic_values",
        "missing_inputs",
        "applicability_status",
        "candidate_sensitivity",
        "data_basis",
        "confidence",
        "assumptions",
        "warnings",
        "method",
        "evidence_requests",
        "review_requests",
    }
    for diagnostic_id, item in by_id.items():
        _require(
            diagnostic_required <= set(item),
            f"social_diagnostic_fields:{diagnostic_id}",
        )
        _require(
            isinstance(item["confidence"], dict)
            and bool(item["confidence"].get("type"))
            and bool(item["confidence"].get("status")),
            f"social_typed_confidence:{diagnostic_id}",
        )
        _require(
            isinstance(item["missing_inputs"], list)
            and isinstance(item["data_basis"], list)
            and isinstance(item["assumptions"], list)
            and isinstance(item["warnings"], list)
            and isinstance(item["evidence_requests"], list)
            and isinstance(item["review_requests"], list),
            f"social_diagnostic_lists:{diagnostic_id}",
        )
        for request in item["evidence_requests"]:
            validate_evidence_request(request)
        for request in item["review_requests"]:
            validate_review_request(request)
    _require(
        by_id["acoustic_potential"]["result_status"] == "deferred",
        "social_acoustic_must_be_deferred",
    )

    gates = payload["review_gate_evidence"]
    _require(
        isinstance(gates, list) and len(gates) == 4,
        "social_four_review_gate_evidence_items_required",
    )
    by_gate = {
        item.get("review_gate_id"): item
        for item in gates
        if isinstance(item, dict)
    }
    _require(
        set(by_gate)
        == {
            "fire_egress",
            "critical_moisture_mould_risk",
            "minimum_acoustic_requirements",
            "accessibility_minimum",
        },
        "social_exact_review_gate_set",
    )
    for gate_id, item in by_gate.items():
        _require(
            {"review_gate_id", "evidence_status", "evidence_refs"} <= set(item),
            f"social_review_gate_fields:{gate_id}",
        )
        _require(
            item["evidence_status"]
            in {"available", "partial", "missing", "unknown", "not_applicable"},
            f"social_review_gate_status:{gate_id}",
        )
        _require(
            isinstance(item["evidence_refs"], list),
            f"social_review_gate_evidence_refs:{gate_id}",
        )
        _require(
            "constraint_decision" not in item and "blocking" not in item,
            f"social_review_gate_decision_forbidden:{gate_id}",
        )
    _require(
        not _contains_key(
            payload,
            {
                "human_review_required",
                "social_performance_score",
                "social_performance_score_0_100",
                "optimization_penalty",
            },
        ),
        "social_forbidden_global_or_score_field",
    )


def _validate_constraint_payload(payload: dict[str, Any]) -> None:
    _require(
        {
            "schema_version",
            "constraint_status",
            "blocking",
            "items",
            "status_owner",
        }
        <= set(payload),
        "constraint_result_fields_required",
    )
    _require(
        payload["constraint_status"] in {"pass", "fail", "unknown", "not_applicable"},
        "constraint_result_status",
    )
    _require(isinstance(payload["blocking"], bool), "constraint_blocking_boolean")
    _require(isinstance(payload["items"], list), "constraint_items_list")
    _require(payload["status_owner"] == "constraint_agent", "constraint_status_owner")
    _require(
        not _contains_key(
            payload,
            {"optimization_penalty", "penalty", "penalty_value"},
        ),
        "constraint_penalty_forbidden",
    )


def validate_assessment_boundary_limitation_record(
    record: dict[str, Any],
) -> None:
    required = {
        "schema_version",
        "record_owner",
        "record_status",
        "limitation_record_id",
        "assessment_context_id",
        "path_id",
        "affected_result_or_comparison_id",
        "method_scope_contract_id",
        "method_scope_contract_sha256",
        "method_exclusion_id",
        "simplification_type",
        "reason_code",
        "reason_narrative",
        "decision_owner_id",
        "decision_date",
        "physical_truth_status",
        "affected_modules_and_metrics",
        "environmental_magnitude_status",
        "residual_unquantified_impact",
        "applicability_status",
        "factor_boundary_overlap_status",
        "ENV_ECO_subboundary_difference",
        "supporting_evidence_refs_and_sha256",
        "missing_inputs",
        "uncertainty_characterization",
        "warnings",
        "permitted_use",
        "claim_ceiling",
        "review_status",
        "supersedes_limitation_record_id",
        "record_sha256",
        "method_scope_authorization_created",
        "environmental_recalculation_performed",
        "economic_recalculation_performed",
    }
    _require(isinstance(record, dict), "boundary_limitation_record_object_required")
    _require(required <= set(record), "boundary_limitation_record_fields_required")
    _require(
        record["schema_version"] == "assessment-boundary-limitation-record/1.0",
        "boundary_limitation_record_schema",
    )
    _require(
        record["record_owner"] == "data_quality_uncertainty_agent"
        and record["record_status"] in {
            "valid_current",
            "invalid_or_incomplete",
            "conflicted",
            "superseded",
        },
        "boundary_limitation_record_owner_or_status",
    )
    _require(
        record["method_scope_authorization_created"] is False
        and record["environmental_recalculation_performed"] is False
        and record["economic_recalculation_performed"] is False,
        "boundary_limitation_record_dq_overreach",
    )
    _require(
        isinstance(record["method_scope_contract_sha256"], str)
        and bool(re.fullmatch(r"[0-9a-f]{64}", record["method_scope_contract_sha256"])),
        "boundary_limitation_method_scope_hash",
    )
    supporting = record["supporting_evidence_refs_and_sha256"]
    _require(
        isinstance(supporting, list) and bool(supporting),
        "boundary_limitation_supporting_evidence_required",
    )
    for item in supporting:
        _require(
            isinstance(item, dict)
            and isinstance(item.get("evidence_ref"), str)
            and bool(item["evidence_ref"].strip())
            and isinstance(item.get("sha256"), str)
            and bool(re.fullmatch(r"[0-9a-f]{64}", item["sha256"])),
            "boundary_limitation_supporting_evidence_hash",
        )
    _require(
        isinstance(record["affected_modules_and_metrics"], dict)
        and bool(record["affected_modules_and_metrics"])
        and isinstance(record["uncertainty_characterization"], dict)
        and bool(record["uncertainty_characterization"]),
        "boundary_limitation_affected_scope_and_uncertainty_required",
    )
    for name in ("missing_inputs", "warnings", "permitted_use"):
        _require(isinstance(record[name], list), f"boundary_limitation_{name}_list")
    record_without_hash = deepcopy(record)
    recorded_hash = record_without_hash.pop("record_sha256")
    _require(
        recorded_hash == hash_payload(record_without_hash),
        "boundary_limitation_record_hash_mismatch",
    )


def _validate_data_quality_payload(payload: dict[str, Any]) -> None:
    required = {
        "schema_version",
        "evidence_risks",
        "permitted_uses",
        "conclusion_ceiling",
        "domain_statuses",
        "local_refusal_advisories",
        "ordinary_risks_continue_with_ceiling",
        "evidence_requests",
        "typed_signals_only",
        "scalar_aggregation_performed",
        "ranking_owned",
        "admission_owned",
        "assessment_boundary_limitation_records",
        "method_scope_authorization_created",
        "environmental_recalculation_performed",
        "economic_recalculation_performed",
    }
    _require(required <= set(payload), "data_quality_result_fields_required")
    _require(
        payload["typed_signals_only"] is True
        and payload["scalar_aggregation_performed"] is False
        and payload["ranking_owned"] is False
        and payload["admission_owned"] is False,
        "data_quality_owner_flags",
    )
    _require(
        payload["method_scope_authorization_created"] is False
        and payload["environmental_recalculation_performed"] is False
        and payload["economic_recalculation_performed"] is False,
        "data_quality_boundary_limitation_owner_flags",
    )
    _require(
        isinstance(payload["evidence_risks"], list)
        and isinstance(payload["permitted_uses"], list)
        and isinstance(payload["local_refusal_advisories"], list),
        "data_quality_typed_lists",
    )
    _require(
        isinstance(payload["evidence_requests"], list),
        "data_quality_evidence_requests_list",
    )
    for request in payload["evidence_requests"]:
        validate_evidence_request(request)
    _require(
        isinstance(payload["assessment_boundary_limitation_records"], list),
        "data_quality_boundary_limitation_records_list",
    )
    for record in payload["assessment_boundary_limitation_records"]:
        validate_assessment_boundary_limitation_record(record)
    _require(
        not _contains_key(
            payload,
            {
                "data_quality_score",
                "quality_score",
                "global_blocking",
                "global_gate",
                "optimization_penalty",
            },
        ),
        "data_quality_global_score_or_gate_forbidden",
    )


def _validate_decision_support_payload(payload: dict[str, Any]) -> None:
    required = {
        "schema_version",
        "candidate_evidence",
        "minimum_value_by_objective",
        "tradeoff_explanation",
        "next_action_options",
        "evidence_requests",
        "selection_decision_owner",
        "default_ranking_performed",
        "why_not",
    }
    _require(required <= set(payload), "decision_support_fields_required")
    _require(
        payload["selection_decision_owner"] == "human_decision_maker",
        "selection_decision_must_be_human_owned",
    )
    _require(
        payload["default_ranking_performed"] is False,
        "default_ranking_forbidden",
    )
    _require(
        isinstance(payload["evidence_requests"], list),
        "decision_support_evidence_requests_list",
    )
    for request in payload["evidence_requests"]:
        validate_evidence_request(request)
    _require(
        not _contains_key(
            payload,
            {
                "recommended_primary_candidate",
                "recommended_candidate_id",
                "recommendation_status",
                "selection_decision",
                "ranked_alternatives",
            },
        ),
        "decision_support_recommendation_or_default_ranking_forbidden",
    )


def validate_current_payload(
    payload_schema_version: str,
    payload: dict[str, Any],
) -> None:
    """Validate current high-risk owner contracts beyond the envelope hash."""

    _require(isinstance(payload, dict), "current_payload_must_be_object")
    validators = {
        "project-intake-evidence/2.0": _validate_project_intake_payload,
        "occupant-diagnostic-result/2.0": _validate_social_payload,
        "constraint-assessment-result/2.0": _validate_constraint_payload,
        "data-quality-uncertainty-result/2.0": _validate_data_quality_payload,
        "decision-support-report/2.0": _validate_decision_support_payload,
    }
    validator = validators.get(payload_schema_version)
    if validator is None:
        return
    _require(
        payload.get("schema_version") == payload_schema_version,
        "current_payload_internal_schema_mismatch",
    )
    validator(payload)


def build_message(
    *,
    message_id: str,
    message_type: str,
    producer_id: str,
    correlation_id: str,
    input_message_ids: list[str],
    payload_schema_version: str,
    payload_identity: dict[str, str],
    assessment_grain: str,
    payload: dict[str, Any],
    created_at: str,
    supersedes_message_id: str | None = None,
) -> dict[str, Any]:
    message: dict[str, Any] = {
        "envelope_schema_version": ENVELOPE_SCHEMA_VERSION,
        "message_id": message_id,
        "message_type": message_type,
        "producer_id": producer_id,
        "created_at": created_at,
        "correlation_id": correlation_id,
        "input_message_ids": list(input_message_ids),
        "payload_schema_version": payload_schema_version,
        "payload_identity": deepcopy(payload_identity),
        "assessment_grain": assessment_grain,
        "payload_hash": hash_payload(payload),
        "payload": deepcopy(payload),
    }
    if supersedes_message_id is not None:
        message["supersedes_message_id"] = supersedes_message_id
    validate_envelope(message)
    return message


def validate_envelope(message: dict[str, Any]) -> None:
    missing = ENVELOPE_REQUIRED_FIELDS - set(message)
    _require(not missing, f"envelope_fields_missing:{sorted(missing)}")
    _require(
        message["envelope_schema_version"] == ENVELOPE_SCHEMA_VERSION,
        "envelope_schema_version",
    )
    _require(message["message_type"] in MESSAGE_TYPES, "message_type")
    for name in (
        "message_id",
        "producer_id",
        "created_at",
        "correlation_id",
        "payload_schema_version",
        "assessment_grain",
    ):
        _require(isinstance(message[name], str) and message[name].strip(), f"{name}_required")
    _require(isinstance(message["input_message_ids"], list), "input_message_ids_must_be_list")
    validate_identity(message["payload_identity"])
    _require(isinstance(message["payload"], dict), "payload_must_be_object")
    validate_current_payload(
        message["payload_schema_version"],
        message["payload"],
    )
    _require(message["payload_hash"] == hash_payload(message["payload"]), "payload_hash_mismatch")
    forbidden_duplicates = {"result", "handoff", "objective_data"} & set(message)
    _require(not forbidden_duplicates, "duplicate_result_surfaces_forbidden")
    dependency = message["payload"].get("dependency_manifest")
    if dependency is not None:
        validate_dependency_manifest(dependency)
        _require(
            dependency["input_message_ids"] == message["input_message_ids"],
            "dependency_manifest_envelope_input_mismatch",
        )
    if message["message_type"] == "evidence_request":
        _require(
            message["payload_schema_version"] == "evidence-request/1.0",
            "evidence_request_payload_schema",
        )
        validate_evidence_request(message["payload"])
    if message["message_type"] == "review_request":
        _require(
            message["payload_schema_version"] == "review-request/1.0",
            "review_request_payload_schema",
        )
        validate_review_request(message["payload"])
    if "supersedes_message_id" in message:
        _require(
            isinstance(message["supersedes_message_id"], str)
            and bool(message["supersedes_message_id"]),
            "supersedes_message_id_required",
        )
        _require(
            message["supersedes_message_id"] != message["message_id"],
            "message_cannot_supersede_itself",
        )


def validate_review_request(request: dict[str, Any]) -> None:
    missing = REVIEW_REQUEST_REQUIRED_FIELDS - set(request)
    _require(not missing, f"review_request_fields_missing:{sorted(missing)}")
    _require(request["review_status"] in {"not_reviewed", "review_pending", "accepted", "rejected"}, "review_status")
    _require(isinstance(request["object_identity"], dict), "review_object_identity")
    validate_identity(request["object_identity"])
    _require(isinstance(request["trigger_reasons"], list) and request["trigger_reasons"], "review_trigger_reasons")
    _require(isinstance(request["blocking_scope"], list), "review_blocking_scope")
    if request["review_status"] in {"accepted", "rejected"}:
        _require(bool(request["decision_ref"]), "review_decision_ref_required")
        _require(
            isinstance(request.get("reviewer_id"), str)
            and bool(request["reviewer_id"].strip()),
            "named_reviewer_required",
        )
        _require(
            isinstance(request.get("reviewed_at"), str)
            and "T" in request["reviewed_at"]
            and (
                request["reviewed_at"].endswith("Z")
                or "+" in request["reviewed_at"][10:]
                or "-" in request["reviewed_at"][10:]
            ),
            "reviewed_at_rfc3339_required",
        )
        _require(
            isinstance(request.get("accepted_uses"), list)
            and bool(request["accepted_uses"]),
            "reviewed_use_scope_required",
        )


def validate_evidence_request(request: dict[str, Any]) -> None:
    required = {
        "evidence_request_id",
        "requester_id",
        "object_identity",
        "missing_evidence",
        "affected_uses",
        "continuation_policy",
        "status",
    }
    missing = required - set(request)
    _require(not missing, f"evidence_request_fields_missing:{sorted(missing)}")
    validate_identity(request["object_identity"])
    _require(request["status"] in {"open", "resolved", "withdrawn"}, "evidence_request_status")
