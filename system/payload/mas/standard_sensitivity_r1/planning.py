"""Read/selection/explicit-command preparation without an execution port."""
from __future__ import annotations

import copy

from .contracts import METHOD, SensitivityRefusal, digest, need, pin, request, unavailable
from .profiles import resolve_standard_profile


def _prepare(value, baseline, *, command):
    selected = request(value, command=command)
    profile = resolve_standard_profile(selected["profile_id"], selected["profile_version"])
    need(type(baseline) is dict, "SENSITIVITY_ORIGINAL_ACCEPTED_BASELINE_REQUIRED")
    for key in ("baseline_ref", "frozen_input_ref", "owner_scope"):
        need(selected[key] == baseline.get(key), "SENSITIVITY_ORIGINAL_BASELINE_BINDING_CHANGED")
    result = {"schema_version": "mas-standard-sensitivity-preparation/1.0",
        "status": "selection_only" if not command else "explicit_command_prepared_not_executed",
        "selection": selected, "standard_profile": profile,
        "baseline_result_refs": copy.deepcopy(baseline.get("result_refs", {})),
        "project_facts_changed": False, "baseline_changed": False,
        "ENV_reuse": "reuse_only_independently_valid_original_ENV_with_unchanged_scientific_dependencies",
        "ECO_invalidation": ["economic_profile", "primary_maintenance_method"],
        "lifetime_event_scenarios_selected": False, "calculation_started": False,
        "Store_called": False, "Host_called": False, "LLM_called": False,
        "formal_search_enabled": False, "qualification_created": False}
    result["preparation_sha256"] = digest(result)
    return result


def prepare_standard_selection(value, *, baseline):
    """Selection alone has no calculation callback and never creates a command."""
    try:
        return _prepare(value, baseline, command=False)
    except (SensitivityRefusal, ValueError, TypeError, KeyError) as error:
        return unavailable(str(error))


def prepare_explicit_analysis(value, *, baseline, owner_qualification=None):
    """Check a server-exported qualification declaration, never establish it.

    The original Owner must replay native custody, qualification and Store
    bindings before dispatch. This pure helper cannot perform that admission.
    No production execution seam is installed by this package.
    """
    try:
        result = _prepare(value, baseline, command=True)
        required = ("method_use_ref", "economic_profile_qualification_ref", "eligible_basis_qualification_ref",
                    "same_original_owner_session_ref", "accepted_baseline_result_ref")
        if owner_qualification is None:
            return {**unavailable("SENSITIVITY_EXACT_ORIGINAL_OWNER_QUALIFICATION_REQUIRED", missing=required),
                "preparation": result}
        need(type(owner_qualification) is dict and owner_qualification.get("method_id") == METHOD and
             owner_qualification.get("purpose") == "main_lcc" and
             owner_qualification.get("profile_id") == value["profile_id"] and
             owner_qualification.get("profile_version") == value["profile_version"],
             "SENSITIVITY_NEW_MAIN_PURPOSE_AND_EXACT_PROFILE_QUALIFICATION_REQUIRED")
        for key in required:
            pin(owner_qualification.get(key))
        need(owner_qualification["accepted_baseline_result_ref"] == value["baseline_ref"],
             "SENSITIVITY_ACCEPTED_BASELINE_QUALIFICATION_CHANGED")
        result.update(status="awaiting_original_owner_native_replay_and_dispatch",
            owner_qualification=copy.deepcopy(owner_qualification), owner_admission_performed=False,
            execution_available=False, missing_runtime_seam="original_owner_standard_sensitivity_dispatch_and_original_Store")
        result["preparation_sha256"] = digest({key: item for key, item in result.items() if key != "preparation_sha256"})
        return result
    except (SensitivityRefusal, ValueError, TypeError, KeyError) as error:
        return unavailable(str(error))
