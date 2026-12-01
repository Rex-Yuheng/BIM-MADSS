"""Project location choices from the original Owner's admitted held facts.

No database, filesystem, Store or calculation port is opened here. The Owner
publishes this detached catalogue alongside its existing context snapshot.
"""
from __future__ import annotations

import copy
import json

SCHEMA = "mas-project-location-choices/1.0"


def _need(condition, reason):
    if not condition:
        raise ValueError(reason)


def unavailable(reason):
    return {"schema_version": SCHEMA, "status": "unavailable", "reason": reason,
            "options": [], "factor_applied": False, "read_starts_calculation": False}


def _project_facts(facts, binding, facts_ref, policy_ref):
    """Pure projection of facts already validated by the owning admission."""
    _need(facts.get("schema_version") == "col-regional-price-static-facts/1.0"
          and facts.get("release_id") == binding.get("release_id"),
          "LOCATION_CATALOGUE_RELEASE_MISMATCH")
    rows = facts.get("factors")
    _need(type(rows) is list and rows, "LOCATION_CATALOGUE_EMPTY")
    options, seen = [], set()
    for row in rows:
        _need(row.get("country_code") == "DE" and row.get("region_level") == "Bundesland",
              "LOCATION_CATALOGUE_UNSUPPORTED_GRAIN")
        region_id, label = row.get("region_id"), row.get("source_name")
        _need(type(region_id) is str and region_id and type(label) is str and label,
              "LOCATION_CATALOGUE_IDENTITY_REQUIRED")
        _need(region_id not in seen, "LOCATION_CATALOGUE_DUPLICATE_REGION")
        seen.add(region_id)
        options.append({"region_id": region_id, "label": label,
                        "country_code": row["country_code"], "region_level": row["region_level"]})
    options.sort(key=lambda item: (item["label"].casefold(), item["region_id"]))
    return {"schema_version": SCHEMA, "status": "available", "reason": None,
            "release_id": binding["release_id"], "facts_ref": copy.deepcopy(facts_ref),
            "owner_policy_ref": copy.deepcopy(policy_ref),
            "bound_scope": {key: binding[key] for key in
                ("mode_id", "workflow_path", "project_id", "mode_session_id")},
            "options": options, "selection_grain": "Bundesland",
            "city_mapping_inferred": False, "factor_applied": False,
            "read_starts_calculation": False}


def owner_location_choices(admission):
    """Run on the existing Owner using its already-held source admission."""
    from project_demo_context_r1.admission import DemoContextAdmission
    try:
        _need(type(admission) is DemoContextAdmission, "LOCATION_ORIGINAL_ADMISSION_REQUIRED")
        admission.replay()
        policy = admission.policy
        binding = policy.get("regional_release_binding", {})
        _need(binding.get("status") == "admitted" and binding.get("fixture_only") is False
              and "state_factor_lookup" in binding.get("allowed_uses", []),
              "LOCATION_LIBRARY_NOT_ADMITTED")
        _need(binding.get("mode_id") == policy.get("mode_id")
              and binding.get("workflow_path") == policy.get("workflow_path")
              and binding.get("project_id") == policy.get("project_id")
              and binding.get("mode_session_id") == policy.get("owner_scope", {}).get("mode_session_id"),
              "LOCATION_OWNER_SCOPE_MISMATCH")
        ref = binding["members"]["facts"]
        _need(ref in policy["source_files"], "LOCATION_FACTS_NOT_HELD_BY_OWNER")
        facts = json.loads(admission.source.raw[ref["relative_path"]])
        return _project_facts(facts, binding, ref, admission.policy_ref)
    except (ValueError, KeyError, TypeError, OSError, RuntimeError) as error:
        return unavailable(str(error))


def validate_location_selection(selection, catalogue):
    """Resolve a submitted identity against the current original Owner view."""
    _need(type(catalogue) is dict and catalogue.get("schema_version") == SCHEMA
          and catalogue.get("status") == "available", "LOCATION_OPTIONS_NOT_AVAILABLE")
    _need(type(selection) is dict and set(selection) == {"region_id", "release_id", "facts_sha256"},
          "LOCATION_EXACT_SELECTION_REQUIRED")
    _need(selection["release_id"] == catalogue["release_id"]
          and selection["facts_sha256"] == catalogue["facts_ref"]["sha256"],
          "LOCATION_SELECTION_RELEASE_CHANGED")
    matches = [row for row in catalogue["options"] if row["region_id"] == selection["region_id"]]
    _need(len(matches) == 1, "LOCATION_SELECTION_NOT_IN_ADMITTED_OPTIONS")
    row = matches[0]
    return {"location": row["label"], "location_selection": copy.deepcopy(selection),
            "regional_price_selection": {"state_name": row["label"],
                "coarse_state_estimate_explicitly_selected": True}}
