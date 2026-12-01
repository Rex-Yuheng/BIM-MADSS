"""Current unified Host handshake over the original Owner's held publication."""
from copy import deepcopy
import re
import uuid

from material_pipeline_integration_r1.host_binding import checked_native_expectation, need


def evaluate(command, snapshot, scope):
    need(type(command) is dict and set(command) == {"binding", "host_expectation"}, "CANONICAL_HOST_EXACT_COMMAND_REQUIRED")
    expectation = checked_native_expectation(command["host_expectation"])
    binding = command["binding"]
    need(type(binding) is dict and set(binding) == {"installation_id", "source_origin", "project_id", "assessment_session_id"},
         "CANONICAL_HOST_PROJECT_SESSION_BINDING_REQUIRED")
    try:
        instance = uuid.UUID(binding["installation_id"])
    except (ValueError, TypeError, AttributeError) as error:
        raise ValueError("HOST_INSTALLATION_INSTANCE_REQUIRED") from error
    origin = binding["source_origin"]
    need(instance.version == 4 and str(instance) == binding["installation_id"] and type(origin) is dict and
         set(origin) == {"commit", "tree", "members_sha256"} and all(type(origin[key]) is str and
            re.fullmatch(pattern, origin[key]) for key, pattern in
            (("commit", r"[0-9a-f]{40}"), ("tree", r"[0-9a-f]{40}"), ("members_sha256", r"[0-9a-f]{64}"))),
         "HOST_EXPECTED_INSTALLATION_SOURCE_REQUIRED")
    need(type(snapshot) is dict and type(snapshot.get("native_bindings")) is list and
         type(snapshot.get("owner_pid")) is int and snapshot["owner_pid"] > 0 and
         type(snapshot.get("transport_instance_id")) is str and re.fullmatch(r"[0-9a-f]{32}", snapshot["transport_instance_id"]),
         "HOST_ORIGINAL_OWNER_PROJECT_NOT_PUBLISHED")
    need(all(binding.get(key) == snapshot.get(key) for key in ("installation_id", "source_origin", "project_id")) and
         binding["project_id"] == scope.get("project_id") and type(binding["assessment_session_id"]) is str and
         binding["assessment_session_id"] == scope.get("assessment_session_id"), "CANONICAL_HOST_CURRENT_PROJECT_SESSION_MISMATCH")
    native = expectation["native"]
    rows = [row for row in snapshot["native_bindings"] if row.get("document", {}).get("unique_id") == native["document_unique_id"]]
    checks = []
    for obj in native["objects"]:
        matches = []
        for row in rows:
            if type(row.get('objects')) is list:
                matches.extend(item.get('version_id') for item in row['objects']
                    if type(item) is dict and item.get('document_id')==native['document_unique_id']
                    and item.get('element_unique_id')==obj['unique_id'])
            elif row.get('wall',{}).get('unique_id')==obj['unique_id']:
                matches.append(row['wall'].get('version_guid'))
        same = len(matches)==1 and matches[0]==obj['version_guid']
        checks.append({**deepcopy(obj), "status": "matched" if same else "not_covered_or_changed"})
    documents = []
    generic=any(type(row.get('objects')) is list for row in rows)
    for row in rows:
        doc=row['document']
        keys=('document_version_guid','version_guid') if type(row.get('objects')) is list else ('version_guid',)
        for key in keys:
            if key in doc and 'is_modified' in doc:
                documents.append({'version_guid':doc[key],'is_modified':doc['is_modified']})
    version = ("matched" if documents and all(row["version_guid"] == native["document_version_guid"] and
        row["is_modified"] is native["document_is_modified"] for row in documents) else "changed" if documents else "not_covered")
    covered = (bool(checks) and all(row["status"] == "matched" for row in checks)
        and (version=='matched' if generic else version!='changed'))
    return {"schema_version": "mas-canonical-host-project-binding/1.0", "status": "native_bound" if covered else "project_connected_native_unbound",
        "binding": deepcopy(binding), "host_expectation": expectation, "owner_pid": snapshot["owner_pid"],
        "transport_instance_id": snapshot["transport_instance_id"], "native_check": {"document_identity": "matched" if rows else "not_covered",
            "document_version": version, "objects": checks, "conclusion_scope": "existing_accepted_object_version_only" if covered else "project_connection_only"},
        "accepted_model_ref": deepcopy(snapshot.get("accepted_model_ref")) if rows else None,
        "scientific_input_accepted_by_connection": False,
        "effects": {"Store_called": False, "Store_written": False, "capture_called": False, "analysis_started": False, "BIM_written": False}}


def bind_activity(activity, selected_scope):
    """Factory binds the genuine held activity, not a caller verification flag."""
    from material_pipeline_integration_r1.owner_activity import OwnerActivity
    need(type(activity) is OwnerActivity, "ORIGINAL_OWNER_ACTIVITY_REQUIRED")
    scope = deepcopy(selected_scope)
    def current(command):
        with activity._lock:
            snapshot = deepcopy(activity._host_binding)
        return evaluate(command, snapshot, scope)
    return current
