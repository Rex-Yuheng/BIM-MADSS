"""Explicit noncurrent Flooring preparation boundary; no IO or calculation.

Not wired into current services. Structure supplies the future exact state.
Catalogue selection does not admit any material, activate a state or unlock search.
"""
import hashlib
import json
import re

CATALOGUE_SHA256 = "bbeaf266cd2d36004fde7954602fc5b260b3fd8e993180a1317e01be8f01cab5"
CATALOGUE_BYTES = 6854
CATALOGUE_ID = "structure-material-mode-catalog-1.2.0"
OLD_SLOT = "foundation_waterproofing_protection"
NEW_SLOT = "foundation_flooring"
RETIRED_IDS = frozenset(("M-FN-WPR-001", "M-FN-WPR-002"))
SUCCESSOR_SLOTS = (
    "foundation_loadbearing_structure", "foundation_insulation", NEW_SLOT,
    "external_wall_interior_finish", "external_wall_core_structure",
    "external_wall_insulation", "external_wall_exterior_finish",
    "internal_wall_finish_side_a", "internal_wall_core_structure",
    "internal_wall_finish_side_b", "floor_upper_finish",
    "floor_screed_load_distribution", "floor_insulation",
    "floor_loadbearing_structure", "floor_underside_finish",
    "roof_interior_finish", "roof_loadbearing_structure", "roof_insulation",
    "roof_weatherproofing_covering", "window_glazing",
)


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def object_bytes(raw):
    require(type(raw) is bytes and len(raw) <= 1048576, "INPUT_BYTES")
    require(not raw.startswith(b"\xef\xbb\xbf"), "BOM_REFUSED")
    def pairs(items):
        obj = {}
        for key, value in items:
            require(key not in obj, "DUPLICATE_KEY")
            obj[key] = value
        return obj
    obj = json.loads(raw.decode("utf-8"), object_pairs_hook=pairs,
                     parse_constant=lambda _: require(False, "NONFINITE"))
    require(type(obj) is dict, "OBJECT_REQUIRED")
    return obj


def prepare_catalogue(raw):
    """Accept only the named Structure candidate bytes, no material required."""
    require(type(raw) is bytes and len(raw) == CATALOGUE_BYTES and
            hashlib.sha256(raw).hexdigest() == CATALOGUE_SHA256, "CATALOGUE_BYTES_DRIFT")
    obj = object_bytes(raw)
    require(obj["catalog_id"] == CATALOGUE_ID and obj["mode_id"] == "material_mode"
            and obj["status"] == "noncurrent_foundation_flooring_successor_preparation",
            "CATALOGUE_SCOPE")
    require(tuple(r["slot_id"] for r in obj["ordered_material_slots"]) == SUCCESSOR_SLOTS
            and obj["material_slot_count"] == 20, "ORDERED_SLOTS_DRIFT")
    return {"catalogue_id": CATALOGUE_ID, "catalogue_sha256": CATALOGUE_SHA256,
            "state_id": None, "status": "PREPARED_NONCURRENT_STATE_UNASSIGNED",
            "slot_ids": list(SUCCESSOR_SLOTS), "runtime_authorized": False,
            "flooring": {"slot_id": NEW_SLOT, "status": "unavailable",
                         "reason": "MATERIAL_NOT_BOUND", "material_id": None,
                         "value": None, "physical_waterproofing": "not_assessed"}}


def validate_binding(binding, expected):
    """Expected binding is control-supplied, never recovered from a request.

    This validates identity only. Even success does not authorize runtime.
    """
    fields = {"state_id", "catalogue_id", "catalogue_sha256"}
    for item in (binding, expected):
        require(type(item) is dict and set(item) == fields, "BINDING_FIELDS")
        require(type(item["state_id"]) is str and
                re.fullmatch(r"state-sha256:[0-9a-f]{64}", item["state_id"]) is not None,
                "EXACT_SUCCESSOR_STATE_REQUIRED")
        require(item["catalogue_id"] == CATALOGUE_ID and
                item["catalogue_sha256"] == CATALOGUE_SHA256, "CATALOGUE_BINDING")
    require(binding == expected, "SUCCESSOR_BINDING_MISMATCH")


def validate_slot_request(request, expected_binding, *, production=False):
    """Preparation validation, not a release intake or assessment API."""
    require(not production, "PRODUCTION_NOT_AUTHORIZED")
    require(type(request) is dict and set(request) ==
            {"binding", "mode_id", "slot_id", "material_id", "state"}, "REQUEST_FIELDS")
    validate_binding(request["binding"], expected_binding)
    require(request["mode_id"] == "material_mode", "MODE_MISMATCH")
    require(request["slot_id"] in SUCCESSOR_SLOTS, "NONCURRENT_SLOT_REFUSED")
    material = request["material_id"]
    require(material is None or type(material) is str, "MATERIAL_ID_TYPE")
    require(material not in RETIRED_IDS, "RETIRED_WPR_ID_REFUSED")
    require(request["state"] == "unbound" and material is None,
            "MATERIAL_ADMISSION_NOT_IMPLEMENTED")
    return {"slot_id": request["slot_id"], "status": "unavailable",
            "reason": "MATERIAL_NOT_BOUND", "value": None,
            "calculation_allowed": False, "physical_waterproofing": "not_assessed"}


def validate_current_members(material_ids):
    """Every catalogue row, including tombstones, must be supplied by the caller."""
    require(type(material_ids) is list and all(type(x) is str for x in material_ids),
            "MATERIAL_IDS_REQUIRED")
    require(not RETIRED_IDS.intersection(material_ids), "RETIRED_CURRENT_ROW_REFUSED")
    return True


def validate_comparison_binding(current, previous, expected):
    validate_binding(current, expected)
    validate_binding(previous, expected)
    return True


def inspect_historical_object(raw, *, expected_sha256, purpose):
    """Explicit hash-locked audit only; no current request or calculation output."""
    require(purpose == "historical_audit", "HISTORY_PURPOSE_REQUIRED")
    require(type(expected_sha256) is str and
            re.fullmatch(r"[0-9a-f]{64}", expected_sha256) is not None, "HISTORY_HASH_REQUIRED")
    require(type(raw) is bytes and hashlib.sha256(raw).hexdigest() == expected_sha256,
            "HISTORY_HASH_DRIFT")
    obj = object_bytes(raw)
    return {"purpose": purpose, "current_consumption_allowed": False,
            "calculation_allowed": False, "source_sha256": expected_sha256, "object": obj}


class OfflineSuccessorPreparation:
    """Named preparation entry; fixed control input, not a current-state writer.

    Recreate this object explicitly for a different control binding. This does
    not implement an atomic live-current check, a host, or material admission.
    """
    def __init__(self, catalogue_raw, expected_binding):
        self.catalogue = prepare_catalogue(catalogue_raw)
        validate_binding(expected_binding, expected_binding)
        self._expected = dict(expected_binding)

    def prepare(self, request, *, production=False):
        return validate_slot_request(request, self._expected, production=production)

    def compare(self, request, predecessor_binding):
        validate_comparison_binding(request["binding"], predecessor_binding, self._expected)
        return self.prepare(request)
