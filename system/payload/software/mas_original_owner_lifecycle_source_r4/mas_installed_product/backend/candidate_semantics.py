"""Explicit noncurrent inputs using the shared owner-local validator."""
from pathlib import Path
from .path_a import require, MATERIAL_SLOTS, COMPONENT_TYPES
from .candidate_semantics_core import (
    SELECTED_CANDIDATE as STATE,
    EXPECTED_CANDIDATE_MEMBERS as EXPECTED,
    validate_candidate_bundle,
)


def selected(state):
    require(state == STATE, "CANDIDATE_NOT_SELECTED")
    path = Path(__file__).resolve().parents[1] / "contracts" / "release_converge_inputs.json"
    require(not any(p.is_symlink() or p.is_junction() for p in (path, *path.parents)), "REPARSE_REFUSED")
    objects = validate_candidate_bundle(path.read_bytes(), state)
    require(tuple(x["slot_id"] for x in objects["material_mode_catalogue"]["ordered_material_slots"]) == MATERIAL_SLOTS, "MATERIAL_MAPPING")
    require(tuple(x["option_type_id"] for x in objects["component_mode_catalogue"]["ordered_complete_options"]) == COMPONENT_TYPES, "COMPONENT_MAPPING")
    return objects


def selected_successor(binding, catalogue_raw, *, expected_binding):
    """Explicit noncurrent catalogue selection; never changes selected() default."""
    from ..core.foundation_flooring_successor import prepare_catalogue, validate_binding
    validate_binding(binding, expected_binding)
    prepared = prepare_catalogue(catalogue_raw)
    return {"binding": dict(binding), "material_slot_ids": prepared["slot_ids"],
            "status": "NONCURRENT_PREPARATION_ONLY", "runtime_authorized": False}
