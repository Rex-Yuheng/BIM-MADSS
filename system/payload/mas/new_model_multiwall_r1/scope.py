"""Mechanical per-wall project identities under an exact Root-bounded rule.

ProjectInformation.UniqueId is native evidence, not a global document identity.
ObservedComponentScope is distinct from the scientific owning-entry scope.
This module performs no Store registration, source admission or assessment.
"""
from __future__ import annotations

import copy

from new_model_execution_candidate_r1.inputs import canonical, document, need, pin

RULE_SCHEMA = "mas-three-wall-component-scope-rule/0.1-source"
COMPONENT_PREFIX = "revit-component-sha256:"
DERIVATION = {"algorithm": "sha256_canonical_json_utf8_sort_keys_compact_ensure_ascii_false",
    "prefix": COMPONENT_PREFIX,
    "fields": ["mode_id", "case_id", "mode_session_id", "document_path_normalized",
               "project_information_unique_id", "wall_unique_id"]}


def normalized_path(value):
    need(type(value) is str and bool(value.strip()), "MULTIWALL_ACTUAL_DOCUMENT_PATH_REQUIRED")
    return value.replace("\\", "/").casefold()


def observed_id(document_unique_id, wall_unique_id):
    return "observed-wall-sha256:" + pin(canonical({"mode_id": "material_mode",
        "document_unique_id": document_unique_id, "wall_unique_id": wall_unique_id}))["sha256"]


def validate_rule(rule, original_project):
    need(type(rule) is dict and set(rule) == {"schema_version", "document_path",
         "project_information_unique_id", "maximum_components", "preserved_first_wall",
         "additional_component_derivation", "distinct_wall_types_required"}, "MULTIWALL_CLOSED_SCOPE_RULE_REQUIRED")
    need(rule["schema_version"] == RULE_SCHEMA and rule["maximum_components"] == 3
         and rule["distinct_wall_types_required"] is True and rule["additional_component_derivation"] == DERIVATION,
         "MULTIWALL_BOUNDED_THREE_WALL_RULE_REQUIRED")
    normalized_path(rule["document_path"])
    need(type(rule["project_information_unique_id"]) is str and bool(rule["project_information_unique_id"]),
         "MULTIWALL_NATIVE_PROJECT_INFORMATION_ID_REQUIRED")
    first = rule["preserved_first_wall"]
    need(type(first) is dict and set(first) == {"wall_unique_id", "component_id", "continuity_ref"}
         and type(first["wall_unique_id"]) is str and bool(first["wall_unique_id"])
         and first["component_id"] == original_project["scope"]["component_id"],
         "MULTIWALL_FIRST_LOGICAL_COMPONENT_MUST_BE_PRESERVED")
    need(original_project["scope"]["mode_id"] == "material_mode"
         and original_project["scope"]["path_id"] == "Path_A", "MULTIWALL_ORIGINAL_MATERIAL_PATH_A_REQUIRED")
    return rule


def capture_read_use(*, base_binding, consumer_use, read_receipt):
    """Select capture provenance from the already retained Root read receipt.

    Engineering capture and the later ENV read have different declared uses.
    Both must be permitted by the same exact base admission; neither grants the
    other use, and the native capture is never relabelled as an ENV read.
    """
    need(type(read_receipt) is dict and read_receipt.get("status") == "accepted_scoped_read_only"
         and read_receipt.get("base_binding") == base_binding,
         "MULTIWALL_CAPTURE_READ_BASE_ADMISSION_MISMATCH")
    allowed = read_receipt.get("allowed_consumer_uses")
    need(type(allowed) is list and consumer_use in allowed,
         "MULTIWALL_SCIENTIFIC_SOURCE_READ_USE_NOT_ADMITTED")
    engineering = [value for value in allowed if type(value) is dict
        and value.get("workflow_path") == "Path_A" and value.get("task_id") == "REVIT_MATERIAL_BINDING"]
    need(len(engineering) == 1 and set(engineering[0]) ==
         {"workflow_path", "task_id", "scenario_id", "use_scope_id"}
         and all(type(value) is str and bool(value) for value in engineering[0].values()),
         "MULTIWALL_ENGINEERING_CAPTURE_READ_USE_NOT_ADMITTED")
    return copy.deepcopy(engineering[0])


def project_for_observation(*, observation, original_project, rule, base_binding, consumer_use):
    validate_rule(rule, original_project)
    doc, wall, wall_type = (observation[key] for key in ("document", "wall", "wall_type"))
    need(normalized_path(doc["path"]) == normalized_path(rule["document_path"])
         and doc["unique_id"] == rule["project_information_unique_id"], "MULTIWALL_DOCUMENT_CONTINUITY_MISMATCH")
    association = observation.get("native_association")
    need(type(association) is dict and association.get("schema_version") == "mas-observed-wall-association/1.0-source"
         and association.get("document_unique_id") == doc["unique_id"]
         and association.get("wall_unique_id") == wall["unique_id"]
         and association.get("wall_type_unique_id") == wall_type["unique_id"]
         and association.get("component_scope_kind") == "external_wall"
         and association.get("scientific_component_registration") == "owning_entry_required",
         "MULTIWALL_EXACT_NATIVE_ASSOCIATION_REQUIRED")
    need(association.get("observed_component_scope_id") == observed_id(doc["unique_id"], wall["unique_id"]),
         "MULTIWALL_OBSERVED_ID_HASH_MISMATCH")
    need(association.get("common_base_binding") == base_binding
         and association.get("common_base_identity_sha256") == pin(canonical(base_binding))["sha256"]
         and association.get("source_read_use") == consumer_use, "MULTIWALL_COMMON_BASE_OR_USE_MISMATCH")
    need("previous_capture_ref" in association, "MULTIWALL_PREVIOUS_CAPTURE_DECLARATION_REQUIRED")
    if association["previous_capture_ref"] is not None:
        from new_model_execution_candidate_r1.admission import _ref
        _ref(association["previous_capture_ref"])
    scope = original_project["scope"]
    identity = {"mode_id": scope["mode_id"], "case_id": scope["case_id"],
        "mode_session_id": scope["mode_session_id"], "document_path_normalized": normalized_path(doc["path"]),
        "project_information_unique_id": doc["unique_id"], "wall_unique_id": wall["unique_id"]}
    first = wall["unique_id"] == rule["preserved_first_wall"]["wall_unique_id"]
    component_id = scope["component_id"] if first else COMPONENT_PREFIX + pin(canonical(identity))["sha256"]
    project = copy.deepcopy(original_project)
    project["scope"]["component_id"] = component_id
    return project, {"schema_version": "mas-wall-scientific-component-association/0.1-source",
        "wall_unique_id": wall["unique_id"], "wall_type_unique_id": wall_type["unique_id"],
        "observed_component_scope_id": association["observed_component_scope_id"],
        "component_id": component_id, "owner_scope": copy.deepcopy(project["scope"]),
        "first_logical_component_preserved": first, "derivation_input": identity,
        "observed_id_is_scientific_registration": False,
        "previous_capture_ref": copy.deepcopy(association["previous_capture_ref"])}


def project_raw(project):
    """New actual per-wall bytes, never advertised as the old SCOPE_PIN bytes."""
    return canonical(project)


def request_project(raw):
    value = document(raw)
    need(type(value) is dict and set(value) == {"schema_version", "project_id", "scope", "store"}
         and value["schema_version"] == "mas-local-project-baseline-scope/1.0", "MULTIWALL_REAL_PROJECT_SHAPE_REQUIRED")
    return value
