"""Deterministic transport from reviewed service life to shared event schedule."""

from __future__ import annotations

import hashlib
import json
import re
from typing import Any

from mas_v1_1.contracts import ContractViolation


def _canonical_sha256(value: Any) -> str:
    return hashlib.sha256(
        json.dumps(
            value,
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
            allow_nan=False,
        ).encode("utf-8")
    ).hexdigest()


def _require(condition: bool, code: str) -> None:
    if not condition:
        raise ContractViolation(code)


def _validate_service_life_binding(service_life_binding: dict[str, Any]) -> None:
    """Identical source-binding checks shared by both route envelopes."""
    _require(isinstance(service_life_binding, dict), "service_life_evidence_binding_required")
    binding_schema = service_life_binding.get("schema_version")
    _require(
        binding_schema
        in {
            "construction-ServiceLifeEvidenceBinding/1.0",
            "construction-ServiceLifeEvidenceBinding/1.1",
        },
        "service_life_evidence_binding_required",
    )
    binding_core = {
        key: value
        for key, value in service_life_binding.items()
        if key not in {"schema_version", "binding_sha256"}
    }
    _require(
        service_life_binding.get("binding_sha256") == _canonical_sha256(binding_core),
        "service_life_binding_hash_mismatch",
    )
    _require(
        service_life_binding.get("review_status") == "reviewed",
        "service_life_binding_unresolved",
    )
    _require(
        service_life_binding.get("bbsr_release_id")
        == "bbsr_component_service_life_2026_03_13",
        "service_life_authority_mismatch",
    )


def _derive_service_life_events(service_life_binding: dict[str, Any], study_period: int):
    """The existing path-independent lifetime/event algorithm, unchanged."""
    binding_schema = service_life_binding.get("schema_version")
    service_life = service_life_binding.get("service_life_value")
    service_life_schedule_fields: dict[str, Any] | None = None
    if binding_schema == "construction-ServiceLifeEvidenceBinding/1.0":
        _require(
            isinstance(service_life, int)
            and not isinstance(service_life, bool)
            and service_life > 0
            and service_life_binding.get("service_life_unit") == "years",
            "reviewed_service_life_years_required",
        )
        event_years = list(range(service_life, study_period, service_life))
    else:
        _require(
            study_period == 50,
            "a21_50_year_assessment_context_required",
        )
        required_value_fields = {
            "value_kind",
            "source_display_value",
            "unit",
            "exact_years",
            "minimum_years",
            "maximum_years",
        }
        _require(
            isinstance(service_life, dict)
            and set(service_life) == required_value_fields,
            "service_life_value_1_1_required",
        )
        value_kind = service_life.get("value_kind")
        source_display_value = service_life.get("source_display_value")
        _require(
            service_life.get("unit") == "years"
            and service_life.get("maximum_years") is None
            and isinstance(source_display_value, str),
            "service_life_value_shape_invalid",
        )
        if value_kind == "exact_years":
            exact_years = service_life.get("exact_years")
            _require(
                isinstance(exact_years, int)
                and not isinstance(exact_years, bool)
                and exact_years > 0
                and service_life.get("minimum_years") is None,
                "service_life_exact_years_shape_invalid",
            )
            display_match = re.fullmatch(r"\s*(\d+)\s*", source_display_value)
            _require(
                display_match is not None
                and int(display_match.group(1)) == exact_years,
                "service_life_exact_years_source_display_drift",
            )
            event_years = list(range(exact_years, study_period, exact_years))
            service_life_schedule_fields = {
                "derivation_status": "determinate_replacement_events_from_exact_years",
                "event_year_start": 1,
                "event_year_end": study_period - 1,
                "service_life_value_kind": "exact_years",
                "source_display_value": source_display_value,
                "exact_service_life_years": exact_years,
                "minimum_service_life_years": None,
                "exact_service_life_claimed": True,
                "permitted_claim": (
                    "replacement_events_derived_from_the_exact_reviewed_service_life_value"
                ),
            }
        else:
            _require(
                value_kind == "lower_bound_inclusive_years"
                and service_life.get("exact_years") is None,
                "service_life_lower_bound_shape_invalid",
            )
            minimum_years = service_life.get("minimum_years")
            _require(
                isinstance(minimum_years, int)
                and not isinstance(minimum_years, bool)
                and minimum_years > 0,
                "service_life_lower_bound_value_invalid",
            )
            display_match = re.fullmatch(r"\s*(?:≥|>=)\s*(\d+)\s*", source_display_value)
            _require(
                display_match is not None
                and int(display_match.group(1)) == minimum_years,
                "service_life_lower_bound_source_display_drift",
            )
            event_year_end = study_period - 1
            _require(
                minimum_years > event_year_end,
                "unknown_lower_bound_does_not_determine_full_event_window",
            )
            event_years = []
            service_life_schedule_fields = {
                "derivation_status": (
                    "determinate_no_in_window_replacement_from_lower_bound"
                ),
                "event_year_start": 1,
                "event_year_end": event_year_end,
                "service_life_value_kind": "lower_bound_inclusive_years",
                "source_display_value": source_display_value,
                "exact_service_life_years": None,
                "minimum_service_life_years": minimum_years,
                "exact_service_life_claimed": False,
                "permitted_claim": (
                    "no_replacement_event_is_due_in_the_declared_years_1_to_49_window"
                ),
            }
    return event_years, service_life_schedule_fields, service_life


def generate_replacement_event_schedule(
    *,
    service_life_binding: dict[str, Any],
    assessment_context: dict[str, Any],
    candidate_composition: dict[str, Any],
) -> dict[str, Any]:
    """Generate the one schedule shared by ENV B4 and ECO replacement."""

    _validate_service_life_binding(service_life_binding)
    _require(
        isinstance(assessment_context, dict)
        and assessment_context.get("schema_version") == "mas-AssessmentContext/1.0"
        and assessment_context.get("workflow_path") == "path_b_joint_tradeoff",
        "path_b_assessment_context_required",
    )
    study_period = assessment_context.get("study_period_years")
    _require(
        isinstance(study_period, int)
        and not isinstance(study_period, bool)
        and study_period > 0,
        "assessment_context_study_period_required",
    )
    event_years, service_life_schedule_fields, service_life = _derive_service_life_events(
        service_life_binding, study_period
    )
    _require(
        isinstance(candidate_composition, dict)
        and candidate_composition.get("schema_version") == "candidate-composition/2.0",
        "candidate_composition_required",
    )
    group_id = service_life_binding.get("project_component_group_id")
    matches = [
        assignment
        for assignment in candidate_composition.get("assignments", [])
        if assignment.get("project_component_group_id") == group_id
        and assignment.get("exact_option_release_id")
        == service_life_binding.get("release_id")
        and assignment.get("exact_option_release_sha256")
        == service_life_binding.get("release_sha256")
        and assignment.get("option_id") == service_life_binding.get("option_id")
        and assignment.get("option_version")
        == service_life_binding.get("option_version")
    ]
    _require(len(matches) == 1, "service_life_binding_assignment_mismatch")
    identity = {
        "binding_sha256": service_life_binding["binding_sha256"],
        "assessment_context_sha256": assessment_context["context_sha256"],
        "candidate_composition_sha256": candidate_composition["composition_sha256"],
        "project_component_group_id": group_id,
        "exact_option_release_id": service_life_binding["release_id"],
        "exact_option_release_sha256": service_life_binding["release_sha256"],
    }
    schedule_id = f"mas-replacement-schedule-{_canonical_sha256(identity)}"
    core: dict[str, Any] = {
        "schedule_id": schedule_id,
        **identity,
        "study_period_years": study_period,
        "event_years": event_years,
        "generated_by": "replacement_schedule_adapter",
        "shared_consumers": [
            "environmental_performance_screening_agent:B4",
            "economic_performance_screening_agent:replacement_expenditure",
        ],
        "environmental_agent_derived_schedule": False,
        "economic_agent_derived_schedule": False,
        "fixture_only": candidate_composition.get("fixture_only") is True,
        "formal_result_created": False,
    }
    if service_life_schedule_fields is None:
        core["service_life_years"] = service_life
    else:
        core.update(service_life_schedule_fields)
    return {
        "schema_version": "mas-replacement-event-schedule/1.0",
        **core,
        "schedule_sha256": _canonical_sha256(core),
    }


def require_shared_replacement_schedule(
    *,
    environmental_schedule_ref: dict[str, str],
    economic_schedule_ref: dict[str, str],
) -> dict[str, str]:
    """Reject ENV/ECO schedule drift or independent derivation."""

    required = {"schedule_id", "schedule_sha256"}
    _require(
        isinstance(environmental_schedule_ref, dict)
        and set(environmental_schedule_ref) == required
        and isinstance(economic_schedule_ref, dict)
        and set(economic_schedule_ref) == required,
        "replacement_schedule_ref_required",
    )
    _require(
        environmental_schedule_ref == economic_schedule_ref,
        "env_eco_replacement_schedule_mismatch",
    )
    _require(
        bool(
            re.fullmatch(
                r"[0-9a-f]{64}",
                environmental_schedule_ref["schedule_sha256"],
            )
        ),
        "replacement_schedule_sha256_invalid",
    )
    return dict(environmental_schedule_ref)
