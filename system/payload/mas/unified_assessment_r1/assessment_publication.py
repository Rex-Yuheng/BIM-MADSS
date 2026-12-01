"""Compact views and exact geometry from the same original accepted publication."""
import copy
import hashlib
import json

from .owner_snapshot import project_published_assessment


def canonical(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False, allow_nan=False, separators=(",", ":")).encode("utf-8")


def prepare_publication(collection, saved_lcc, catalogue):
    eco = {row["wall_unique_id"]: row["ECO"] for row in collection.get("walls", []) if row.get("ECO") is not None}
    view = project_published_assessment(collection, eco, catalogue, saved_lcc=saved_lcc)
    geometry = {}
    for instance in view["component_instances"]:
        value = instance.get("geometry")
        if not value:
            continue
        raw = canonical(value)
        sha = hashlib.sha256(raw).hexdigest()
        geometry[sha] = raw
        instance["geometry"] = {"status": "available", "endpoint": "/api/assessment/geometry/" + sha + ".json",
            "sha256": sha, "bytes": len(raw), "snapshot_id": value["snapshot_id"], "document_id": value["document_id"]}
    actions = collection.get("assessment_actions")
    if actions is not None:
        if actions.get("snapshot_id") != view["snapshot_id"] or actions.get("assessment_session_id") != view["assessment_session_id"] or not actions.get("registration_ref"):
            raise ValueError("EXACT_REGISTERED_ASSESSMENT_ACTION_BINDING_REQUIRED")
        view["actions"] = copy.deepcopy(actions["actions"])
    view["read_starts_calculation"] = False
    view["publication_read"] = {"source": "existing_original_owner_publication", "geometry_separate": True,
        "atomic_with_original_compatibility_routes": False}
    return canonical(view), geometry
