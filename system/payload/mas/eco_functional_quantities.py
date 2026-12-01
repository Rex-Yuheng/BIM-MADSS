"""Deterministic preparation of the R6 wall's functional ECO quantities.

This is a read-only Source adapter. It preserves native Revit observations,
prepares an explicitly experimental service mapping, and grants no admission
or calculation permission. It opens only fixed MAS-local evidence files.
"""
from __future__ import annotations

import copy
from decimal import Decimal, localcontext
import hashlib
import json
import math
from pathlib import Path
from typing import Any


SCHEMA_VERSION = "mas-functional-eco-native-quantity-preparation/1.0-source"
_RUNTIME = Path(__file__).resolve().parent.parent
OBSERVATION_PIN = {
    "relative_path": "dynamo/current_wall_eco_capture_r2/Current_Wall_ECO_Observation_R2.json",
    "bytes": 49222,
    "sha256": "aab19a977288867f9b65f0fa01e8a054521bb59f7b9c9ff7f47354e25005a850",
}
GEOMETRY_PIN = {
    "relative_path": "dynamo/whole_wall_five_views_r1/Current_Wall_Complete_Solid_Display_R1.json",
    "bytes": 12933,
    "sha256": "e5695a02bef77f15e3b30c9d5561d9e9d13228a23d6836c037759d6f6fae1739",
}
SCAFFOLD_AREA_DECISION_REF = {
    "producer_domain": "construction_options_library",
    "metadata_file": "COL_SCAFFOLD_SINGLE_WALL_AREA_DIRECT_HUMAN_DECISION_R7.json",
    "bytes": 4853,
    "sha256": "a566a681155e94d35cb6027f46e8e46d589994587ff36b1149939e434e851bc2",
}
SCAFFOLD_FIELD_DECISION_REF = {
    "producer_domain": "construction_options_library",
    "metadata_file": "COL_SCAFFOLD_LENGTH_HEIGHT_NOT_HEATMAP_ENDPOINTS_R8.json",
    "bytes": 3260,
    "sha256": "7203883c91e8b7ddb9069cfeee464b95390a20ecfd45d961219dfcf4fdeb44a3",
}
FUNCTIONAL_OWNER_TASK_REF = {
    "producer_domain": "construction_options_library",
    "metadata_file": "COL_EXTERIOR_WALL_FUNCTIONAL_ECO_SERVICE_OWNER_TASK_R6.json",
    "bytes": 11499,
    "sha256": "bb7df57516ded9318ae04f4007d777b981128b8ac0f7ede1437c4d0dfc0d16b9",
}
_DOCUMENT_UID = "8764c510-57b7-44c3-bddf-266d86c26380-0000c160"
_WALL_UID = "7c88b00e-431b-4c27-86f3-0e77593fcf8c-0005273a"
_MATERIAL_UIDS = {
    "CORE": "7c88b00e-431b-4c27-86f3-0e77593fcf8c-000526d6",
    "EXTF": "7c88b00e-431b-4c27-86f3-0e77593fcf8c-000526d3",
    "INTF": "7c88b00e-431b-4c27-86f3-0e77593fcf8c-000526d4",
    "INSL": "e3e05304-0156-11d5-9301-0000863f27ad-00000222",
}
_PHASE_FIELDS = (
    ("scaffold_installation_weeks", "installation_weeks"),
    ("scaffold_replacement_weeks", "replacement_weeks"),
)


def _canonical(value: Any) -> bytes:
    return json.dumps(value, ensure_ascii=False, allow_nan=False, sort_keys=True,
                      separators=(",", ":")).encode("utf-8")


def _read_pinned(pin: dict) -> dict:
    data = (_RUNTIME / pin["relative_path"]).read_bytes()
    if len(data) != pin["bytes"] or hashlib.sha256(data).hexdigest() != pin["sha256"]:
        raise ValueError("FUNCTIONAL_ECO_EVIDENCE_PIN_MISMATCH:" + pin["relative_path"])
    return json.loads(data)


def _project_context(context: dict | None) -> tuple[dict, dict, list[dict]]:
    pin = None
    saved_id = None
    if context is None:
        relative_path = "business_state_r1/project-context.json"
        data = (_RUNTIME / relative_path).read_bytes()
        saved = json.loads(data)
        context, saved_id = saved["context"], saved["context_id"]
        pin = {"relative_path": relative_path, "bytes": len(data),
               "sha256": hashlib.sha256(data).hexdigest()}
    if type(context) is not dict:
        raise TypeError("FUNCTIONAL_ECO_PROJECT_CONTEXT_OBJECT_REQUIRED")
    from regional_project_context_r1 import current_scaffold_phase_weeks
    current_scaffold_phase_weeks(context)
    context = copy.deepcopy(context)
    context_id = "project-context-sha256:" + hashlib.sha256(_canonical(context)).hexdigest()
    if saved_id is not None and saved_id != context_id:
        raise ValueError("FUNCTIONAL_ECO_SAVED_PROJECT_CONTEXT_CONTENT_ID_MISMATCH")
    missing = []
    location = context.get("location")
    if location is None:
        missing.append({"path": "/project_context/location", "code": "PROJECT_LOCATION_REQUIRED",
                        "reason": "No project location was supplied", "owner": "MAS_project_context"})
    elif type(location) is not str or not location.strip():
        raise ValueError("FUNCTIONAL_ECO_PROJECT_LOCATION_TEXT_REQUIRED")
    for context_key, _ in _PHASE_FIELDS:
        value = context.get(context_key)
        if value is None:
            missing.append({"path": "/project_context/" + context_key, "code": "PROJECT_PHASE_WEEKS_REQUIRED",
                            "reason": "Independent project phase duration remains unknown; historical scaffold_weeks does not fill it",
                            "owner": "MAS_project_context"})
        elif type(value) is not int or value < 0:
            raise ValueError("PROJECT_PHASE_NONNEGATIVE_INTEGER_REQUIRED:" + context_key)
    return context, {
        "origin": "saved_MAS_project_context_direct_read" if pin is not None else "caller_supplied_project_scenario",
        "context_id": context_id, "original_bytes_pin": pin,
        "source_kind": "project_scenario_not_source_price_data_or_review_receipt",
    }, missing


def _validate_native_quantity(quantity: dict, si_unit: str) -> None:
    """Replay stored lexeme/binary64 identity; never reconvert a native quantity."""
    if quantity["status"] != "available" or quantity["si"]["unit"] != si_unit:
        raise ValueError("NATIVE_QUANTITY_STATUS_OR_UNIT_MISMATCH")
    for value, lexeme, binary64 in (
        (quantity["native_value"], quantity["native_lexeme"], quantity["native_binary64_hex"]),
        (quantity["si"]["value"], quantity["si"]["lexeme"], quantity["si"]["binary64_hex"]),
    ):
        if (type(value) not in (int, float) or not math.isfinite(value)
                or not isinstance(lexeme, str) or not Decimal(lexeme).is_finite()
                or float(lexeme).hex() != binary64 or float(value).hex() != binary64):
            raise ValueError("NATIVE_QUANTITY_LEXEME_BINARY64_MISMATCH")
    if quantity["si"]["method"] != "UnitUtils.ConvertFromInternalUnits":
        raise ValueError("NATIVE_QUANTITY_CONVERSION_METHOD_MISMATCH")


def _native_ledger(capture: dict) -> list[dict]:
    observation = capture["observation"]
    if (observation["document"]["unique_id"] != _DOCUMENT_UID
            or observation["wall"]["unique_id"] != _WALL_UID
            or observation["wall"]["element_id"] != 337722):
        raise ValueError("FUNCTIONAL_ECO_WALL_IDENTITY_MISMATCH")
    items = observation["nonpaint_material_quantities"]["items"]
    ledger = []
    for slot, uid in _MATERIAL_UIDS.items():
        matches = [(index, item) for index, item in enumerate(items) if item["material"]["unique_id"] == uid]
        if len(matches) != 1:
            raise ValueError("FUNCTIONAL_ECO_EXACT_MATERIAL_MEMBERSHIP_REQUIRED:" + slot)
        index, item = matches[0]
        if item["paint"] is not False or item["grain"] != "wall_material_aggregate":
            raise ValueError("FUNCTIONAL_ECO_NONPAINT_MATERIAL_AGGREGATE_REQUIRED")
        _validate_native_quantity(item["area"], "m2")
        _validate_native_quantity(item["volume"], "m3")
        ledger.append({
            "slot": slot, "material": copy.deepcopy(item["material"]),
            "identity_basis": "exact_native_material_UID_not_name",
            "quantity_grain": item["grain"], "paint": False,
            "native_layer_indices_observed": copy.deepcopy(item["native_layer_indices"]),
            "per_layer_quantity_allocation": False,
            "native_area_observation": copy.deepcopy(item["area"]),
            "native_volume_observation": copy.deepcopy(item["volume"]),
            "capture_pin": copy.deepcopy(OBSERVATION_PIN),
            "source_pointer": f"/observation/nonpaint_material_quantities/items/{index}",
        })
    return ledger


def _services(ledger: list[dict]) -> list[dict]:
    by_slot = {item["slot"]: item for item in ledger}
    parts = [{"slot": slot, "material_unique_id": by_slot[slot]["material"]["unique_id"],
              "si_lexeme": by_slot[slot]["native_volume_observation"]["si"]["lexeme"],
              "si_binary64_hex": by_slot[slot]["native_volume_observation"]["si"]["binary64_hex"],
              "ledger_pointer": "/quantity_ledger/" + str(ledger.index(by_slot[slot]))}
             for slot in ("CORE", "EXTF", "INTF")]
    # The exact decimal sum is independent of process-global Decimal precision.
    with localcontext() as arithmetic:
        arithmetic.prec = 80
        total = sum((Decimal(item["si_lexeme"]) for item in parts), Decimal(0))
    total_lexeme = format(total, "f")
    insulation = by_slot["INSL"]["native_area_observation"]["si"]
    return [
        {"source_position": "1.384.0.08.145", "covered_slots": ["CORE", "EXTF", "INTF"],
         "applicability": "experimental_cost_proxy",
         "source_scope": "40-60cm double-plastered brick wall demolition/disposal; WDVS not declared",
         "native_quantity": {
             "value_lexeme": total_lexeme, "unit": "m3",
             "binary64_roundtrip_lexeme": repr(float(total_lexeme)),
             "binary64_hex": float(total_lexeme).hex(),
             "method": "exact_decimal_sum_of_original_si_lexemes", "aggregation_count": 1,
             "grain": "explicit_nonoverlapping_wall_material_aggregate_set",
             "components": parts,
         }},
        {"source_position": ".04.115", "covered_slots": ["INSL"],
         "applicability": "functional_trial_insulation_only_source_mapping",
         "source_scope": "mineral-wool insulation removal and its own disposal only",
         "source_position_identity": "retained_suffix_pending_exact_formal_service_subject",
         "native_quantity": {
             "value_lexeme": insulation["lexeme"], "unit": insulation["unit"],
             "binary64_hex": insulation["binary64_hex"],
             "method": "direct_original_native_material_area_si_no_reconversion",
             "grain": "wall_material_aggregate", "aggregation_count": 0,
             "ledger_pointer": "/quantity_ledger/3",
         }},
    ]


def _coverage(ledger: list[dict]) -> list[dict]:
    """One selected removal/disposal service per observed material aggregate."""
    coverage = []
    for item in ledger:
        position = ".04.115" if item["slot"] == "INSL" else "1.384.0.08.145"
        coverage.append({
            "slot": item["slot"], "material_unique_id": item["material"]["unique_id"],
            "grain": "wall_material_aggregate_not_layer_allocation",
            "removal": {"status": "included_once", "service_position": position},
            "own_disposal": {"status": "included_once", "service_position": position},
            "transport": {"status": "unknown", "value": None,
                          "reason": "EXACT_TRANSPORT_BOUNDARY_REMAINS_IN_COL_FORMAL_SERVICE_PAYLOAD"},
            "event_binding": {"status": "unavailable", "value": None,
                              "reason": "SELECTED_SERVICE_SET_IS_NOT_AN_EXECUTED_REMOVAL_EVENT"},
        })
    return coverage


def _exclusions() -> list[dict]:
    return [
        {"service_kind": "WDVS_removal", "source_position": ".07.335", "status": "excluded_overlap",
         "cost": None, "reason": "WDVS_EXTERIOR_FINISH_AND_DISPOSAL_OVERLAP_SELECTED_COMPOSITE_AND_INSULATION"},
        {"service_kind": "separate_exterior_render_removal", "source_position": None,
         "status": "excluded_overlap", "cost": None, "reason": "EXTERIOR_RENDER_ALREADY_COVERED_BY_COMPOSITE"},
        {"service_kind": "separate_interior_plaster_removal", "source_position": None,
         "status": "excluded_overlap", "cost": None, "reason": "INTERIOR_PLASTER_ALREADY_COVERED_BY_COMPOSITE"},
        {"service_kind": "additional_disposal_for_already_covered_waste", "source_position": None,
         "status": "excluded_overlap", "cost": None, "reason": "EACH_SELECTED_SERVICE_INCLUDES_ITS_OWN_DISPOSAL_ONCE"},
    ]


def _derived_quantity(value: Decimal, unit: str) -> dict:
    lexeme = format(value, "f")
    if "." in lexeme:
        lexeme = lexeme.rstrip("0").rstrip(".")
    return {"value_lexeme": lexeme, "unit": unit,
            "binary64_roundtrip_lexeme": repr(float(value)), "binary64_hex": float(value).hex()}


def _scaffold_geometry(capture: dict, geometry: dict) -> dict:
    """Bind the human-confirmed single-facade trial rule to original geometry.

    The fixed wall is axis aligned. Its native tessellated exterior points
    supply horizontal extent, not an unobserved analytic Length parameter.
    The independently captured native wall-height parameter supplies the trial's
    tower-height estimate; tessellation noise does not replace that parameter.
    """
    observed = geometry["observation"]
    if (observed["document_unique_id"] != _DOCUMENT_UID
            or observed["wall_unique_id"] != _WALL_UID or observed["wall_element_id"] != 337722
            or observed["coordinate_unit"] != "Revit_internal_length"):
        raise ValueError("SCAFFOLD_EXACT_GEOMETRY_IDENTITY_OR_UNIT_MISMATCH")
    for key in ("document_version_guid", "wall_version_guid", "wall_type_version_guid"):
        if observed["state_after"][key] != capture["observation"]["state_after"][key]:
            raise ValueError("SCAFFOLD_CROSS_CAPTURE_VERSION_TOKEN_MISMATCH:" + key)
    exterior = [item for item in observed["triangles"]
                if item["native_material_unique_id"] == _MATERIAL_UIDS["EXTF"]]
    if not exterior or len({item["face_stable_reference"] for item in exterior}) != 1:
        raise ValueError("SCAFFOLD_SINGLE_NATIVE_EXTERIOR_FACE_REQUIRED")
    coordinates = []
    for triangle in exterior:
        if triangle["coordinate_unit"] != "Revit_internal_length":
            raise ValueError("SCAFFOLD_NATIVE_GEOMETRY_UNIT_MISMATCH")
        for lexemes, hexes in zip(triangle["points_native_lexemes"], triangle["points_native_binary64_hex"], strict=True):
            if len(lexemes) != 3 or len(hexes) != 3:
                raise ValueError("SCAFFOLD_NATIVE_POINT_DIMENSIONS_REQUIRED")
            point = []
            for lexeme, hexadecimal in zip(lexemes, hexes, strict=True):
                value = float.fromhex(hexadecimal)
                if not math.isfinite(value) or float(lexeme).hex() != hexadecimal:
                    raise ValueError("SCAFFOLD_NATIVE_POINT_LEXEME_BINARY64_MISMATCH")
                point.append(Decimal.from_float(value))
            coordinates.append(point)
    # This deliberately accepts only the exact observed axis-aligned facade.
    # Future facades require their own actual dimensions and per-facade heights.
    if len({point[1] for point in coordinates}) != 1:
        raise ValueError("SCAFFOLD_PINNED_AXIS_ALIGNED_FACADE_REQUIRED")
    native_height = capture["observation"]["height_and_levels"]["unconnected_height_parameter"]
    _validate_native_quantity(native_height, "m")
    factor_lexeme = native_height["si"]["one_internal_unit_in_si"]
    with localcontext() as arithmetic:
        arithmetic.prec = 100
        native_extent = max(point[0] for point in coordinates) - min(point[0] for point in coordinates)
        facade_length = native_extent * Decimal(factor_lexeme)
        estimated_tower_height = Decimal(native_height["si"]["lexeme"])
        scaffold_area = facade_length * estimated_tower_height
        mesh_vertical_extent = (max(point[2] for point in coordinates) - min(point[2] for point in coordinates)) * Decimal(factor_lexeme)
    if facade_length <= 0 or estimated_tower_height <= 0:
        raise ValueError("SCAFFOLD_POSITIVE_FACADE_LENGTH_AND_ESTIMATED_TOWER_HEIGHT_REQUIRED")
    return {
        "facade_length_m": {
            **_derived_quantity(facade_length, "m"),
            "basis": "derived_observed_native_exterior_face_horizontal_extent",
            "native_extent": _derived_quantity(native_extent, "Revit_internal_length"),
            "method": "exact_binary64_x_extent_times_captured_length_conversion_lexeme",
            "conversion": {"one_internal_unit_in_si_lexeme": factor_lexeme,
                           "origin_pointer": "/observation/height_and_levels/unconnected_height_parameter/si",
                           "original_method": native_height["si"]["method"],
                           "destination_type_id": native_height["si"]["destination_type_id"]},
            "native_points_and_binary64": [{
                key: copy.deepcopy(item[key]) for key in (
                    "face_stable_reference", "face_ordinal", "mesh_triangle_index",
                    "points_native_lexemes", "points_native_binary64_hex")}
                for item in exterior],
            "capture_pin": copy.deepcopy(GEOMETRY_PIN),
            "precision_limit": "original_tessellated_binary64_vertices_not_an_analytic_wall_Length_parameter",
        },
        "estimated_tower_height_m": {
            "value_lexeme": native_height["si"]["lexeme"], "unit": "m",
            "binary64_hex": native_height["si"]["binary64_hex"],
            "basis": "native_height_parameter_as_human_authorized_functional_trial_tower_height_estimate",
            "native_observation": copy.deepcopy(native_height),
            "source_pointer": "/observation/height_and_levels/unconnected_height_parameter",
            "capture_pin": copy.deepcopy(OBSERVATION_PIN),
            "professional_working_height_verified": False,
        },
        "scaffold_area_m2": {
            **_derived_quantity(scaffold_area, "m2"),
            "method": "facade_length_m_times_estimated_tower_height_m_once",
            "unit_route": "m * m = m2",
            "grain": "one_observed_exterior_facade_functional_trial_billing_area",
            "binding_status": "prepared_pending_affected_final_quantity_use_review",
        },
        "area_rule": {
            "formula": "facade_length_m * estimated_tower_height_m",
            "status": "direct_human_confirmed_for_functional_trial", "current_side_count": 1,
            "decision_metadata_ref": copy.deepcopy(SCAFFOLD_AREA_DECISION_REF),
            "field_semantics_metadata_ref": copy.deepcopy(SCAFFOLD_FIELD_DECISION_REF),
            "future_building_rule": "sum_actual_facades_requiring_scaffold_of_facade_length_m_times_each_estimated_tower_height_m",
            "new_formula_confirmation_required": False,
        },
        "geometry_observation": {
            "observed_at_utc": observed["observed_at_utc"],
            "native_quantity_observed_at_utc": capture["observation"]["observed_at_utc"],
            "cross_capture_binding": "same_document_wall_and_version_tokens_not_one_atomic_snapshot",
            "mesh_vertical_extent_m_for_comparison_only": _derived_quantity(mesh_vertical_extent, "m"),
            "mesh_height_used_as_tower_height": False,
        },
        "professional_scaffold_design_claim": False,
        "material_area_aliased_as_scaffold_area": False,
        "four_sided_multiplier_applied": False,
        "heatmap_endpoint_fallback_forbidden": True,
    }


def _shared_access_proposal() -> dict:
    return {
        "text": "same event year, work zone and compatible system form one continuous access package",
        "status": "pending_human_rule_review", "selected_rule_ref": None, "rule_applied": False,
        "automatic_event_count": None,
        "conditions_to_bind": ["event_year", "actual_work_zone", "compatible_scaffold_system", "continuous_access_interval"],
        "proposal_scope": "one_continuous_access_package_only_when_all_named_conditions_are_bound",
        "historical_source_ref": {
            "file_name": "material_40_master_catalog.json", "bytes": 3308067,
            "sha256": "8346117deaf325c952b79a0dba681886a0562d25cd9912d71ba8e08d830dc4dc",
            "json_pointer": "/objects/0/path_b_projection/scaffolding_interface",
            "MAS_retained_CORE002_pointer": "/retained_source_evidence/S007/source_facts/16/value/scaffolding_interface",
            "classification": "retained_noncurrent_rule_text_only_not_current_calculation_qualification",
            "historical_original_reopened": False,
        },
        "source_prices_or_periods_changed": False,
        "allocation_applied": False,
    }


def _execution_missing_inputs() -> list[dict]:
    # These are exact downstream bindings. They do not stop read-only quantity
    # preparation and request no repeated image/source hunt or formula approval.
    requirements = (
        ("/services/0/formal_service_binding", "COMPOSITE_FORMAL_SERVICE_BINDING_REQUIRED", "MAS_service_intake",
         "Bind .08.145 to exact independent ECO-SERVICE subject/version/content/member/release hashes and lawful local admission; experimental-use permission is already given"),
        ("/services/1/formal_service_binding", "INSULATION_FORMAL_SERVICE_BINDING_REQUIRED", "MAS_service_intake",
         "Bind the retained .04.115 suffix to its exact insulation-only ECO-SERVICE subject and lawful admitted immutable release; no guessed full position identifier"),
        ("/admission/quantity_use_binding", "EXACT_OBSERVED_QUANTITY_USE_BINDING_REQUIRED", "MAS_quantity_use_owner",
         "One affected final binding must cover original capture pins, material-aggregate sums/area, experimental proxy limits and the actual new scaffold length/height/area values"),
        ("/admission/owning_freeze_binding", "OWNING_FREEZE_BINDING_REQUIRED", "MAS_freeze_owner",
         "Bind this observed candidate through the owning current freeze seam; this preparation is not admission and requests no new Host capture"),
        ("/services/transport_boundary", "EXACT_SERVICE_TRANSPORT_BOUNDARY_REQUIRED", "Construction_service_owner",
         "Carry each selected service's exact included/excluded/unknown transport boundary from the formal payload once; do not add an assumed transport price"),
        ("/scaffold/event_binding/physical_event_id", "SCAFFOLD_PHYSICAL_EVENT_ID_REQUIRED", "MAS_project_context",
         "Name the actual access/erection/dismantling/rental event without deriving event count from phase weeks"),
        ("/scaffold/event_binding/event_year", "SCAFFOLD_EVENT_YEAR_REQUIRED", "MAS_project_context",
         "Bind each physical service event's year; project construction year alone does not date replacement or terminal events"),
        ("/scaffold/event_binding/work_zone", "SCAFFOLD_WORK_ZONE_REQUIRED", "MAS_project_context",
         "Bind the actual facade/work-zone coverage and any sharing boundary"),
        ("/scaffold/event_binding/compatible_system", "SCAFFOLD_COMPATIBLE_SYSTEM_REQUIRED", "MAS_project_context",
         "Identify the cost-service-compatible scaffold system/purpose for shared access; professional scaffold design is outside this trial"),
        ("/scaffold/event_binding/interval", "SCAFFOLD_EVENT_INTERVAL_REQUIRED", "MAS_project_context",
         "Bind the continuous access start/end or event-bound interval and its phase, including the treatment of a zero stand-time scenario"),
        ("/scaffold/source_period_binding", "SCAFFOLD_SOURCE_PERIOD_BOUNDARY_REQUIRED", "Construction_service_owner",
         "Carry exact source native billing units, included stand-time and additional-period terms without replacing them by project 4/2/0 weeks"),
        ("/scaffold/charge_boundary", "SCAFFOLD_CHARGE_BOUNDARY_REQUIRED", "MAS_Economic_owner",
         "Bind erection/dismantling/rental inclusions, service IDs and area coverage once; zero weeks never implies zero access or removal/disposal cost"),
        ("/scaffold/rule_proposal/selected_rule_ref", "SCAFFOLD_SHARED_PACKAGE_REVIEW_PENDING", "human_affected_review",
         "Inspect only the retained same-year/work-zone/compatible-system continuous-access proposal and any actual shared allocation; the area formula is already confirmed"),
        ("/maintenance/installed_C0_binding", "EXACT_ELIGIBLE_INSTALLED_C0_BINDING_REQUIRED", "MAS_Economic_owner",
         "Bind the actual eligible nonoverlapping installed C0 ledger once to the unchanged maintenance method; do not include demolition/disposal as installed C0"),
        ("/economic_execution/discount_context", "EXACT_EXISTING_DISCOUNT_CONTEXT_BINDING_REQUIRED", "MAS_Economic_owner",
         "Carry the already accepted exact discount context reference; this asks for no new rate or formula approval"),
        ("/economic_execution/shared_replacement_schedule", "EXACT_SHARED_REPLACEMENT_SCHEDULE_BINDING_REQUIRED", "MAS_replacement_schedule_adapter",
         "Bind the applicable existing BBSR-derived shared schedule and hash without deriving a second schedule"),
    )
    return [{"path": path, "code": code, "owner": owner, "reason": reason,
             "status": "unavailable", "blocks_readonly_preparation": False}
            for path, code, owner, reason in requirements]


def prepare_functional_eco_quantities(*, project_context: dict | None = None) -> dict[str, Any]:
    """Prepare the named observed wall; read no price data and perform no ECO.

    None reads the already-saved project-context JSON directly, without creating
    a Store. An explicit dict is a caller-supplied project scenario. Neither
    path admits the observation or starts a host/Agent calculation.
    """
    context, context_binding, missing = _project_context(project_context)
    capture = _read_pinned(OBSERVATION_PIN)
    geometry = _read_pinned(GEOMETRY_PIN)
    ledger = _native_ledger(capture)
    scaffold = _scaffold_geometry(capture, geometry)
    scaffold.update({
        "phase_durations": {phase_key: context.get(context_key) for context_key, phase_key in _PHASE_FIELDS},
        "phase_duration_basis": "independent_human_project_scenario_not_event_count_or_source_included_period",
        "zero_weeks_implies_zero_cost": False, "cost": None,
        "zero_week_boundary": "zero_stand_time_never_cancels_demolition_disposal_erection_or_dismantling_cost",
        "rule_proposal": _shared_access_proposal(),
        "event_binding": {"physical_event_id": None, "event_year": None, "work_zone": None,
                          "compatible_system": None, "interval": None},
        "source_period_binding": None, "charge_boundary": None,
    })
    result = {
        "schema_version": SCHEMA_VERSION,
        "status": "FUNCTIONAL_TEST_QUANTITIES_PREPARED_NOT_ADMITTED",
        "mode_id": "material_mode", "workflow_path": "path_b_joint_tradeoff",
        "project_context": context, "project_context_binding": context_binding,
        "identity": {"document_unique_id": _DOCUMENT_UID, "wall_unique_id": _WALL_UID,
                     "wall_element_id": 337722,
                     "observed_snapshot_id": capture["freeze_candidate"]["snapshot_id"],
                     "grain": "named_wall_native_material_aggregate_set"},
        "pins": {"native_observation": copy.deepcopy(OBSERVATION_PIN),
                 "whole_wall_geometry": copy.deepcopy(GEOMETRY_PIN)},
        "quantity_ledger": ledger, "services": _services(ledger),
        "scaffold": scaffold, "missing_inputs": missing + _execution_missing_inputs(),
        "required_inputs_complete": False,
        "functional_trial_authorization_metadata_ref": copy.deepcopy(FUNCTIONAL_OWNER_TASK_REF),
        "review_scope": {
            "new_affected_items_once": [
                "exact_new_independent_service_subjects_and_source_content_pins",
                "composite_CORE_EXTF_INTF_native_volume_sum_and_experimental_proxy_boundary",
                "insulation_only_INSL_native_material_area_and_nonoverlapping_disposal_boundary",
                "actual_facade_length_estimated_tower_height_and_area_capture_conversion_value_bindings",
                "shared_continuous_access_package_proposal_and_actual_event_charge_allocation",
                "actual_eligible_nonoverlapping_installed_C0_and_existing_context_binding",
            ],
            "unchanged_not_reopened": [
                "direct_human_single_facade_area_formula_and_field_semantics",
                "confirmed_2026_Karlsruhe_4_2_0_project_phase_inputs",
                "maintenance_formula_rate_years_rounding_discount_sensitivity_scope",
                "EXTF45_G28_reviews_releases_and_bridges",
                "source_Mittel_and_unchanged_original_source_checks",
            ],
            "final_decision": None, "signature": None,
        },
        "use_limits": {
            "purpose": "authorized_functional_ECO_workflow_experiment_preparation",
            "region": "Germany", "HOAI_phases": [1, 2, 3],
            "complete_wall_market_cost_validated": False, "professional_scaffold_design": False,
            "paint_and_unobserved_auxiliaries": "outside_scope_not_zero",
            "repairs": "excluded_by_scope_not_zero",
            "formal_release_or_scientific_execution_permission_created": False,
        },
        "coverage_ledger": _coverage(ledger), "excluded_services": _exclusions(),
        "quantity_operations": {"thickness_multiplied": False, "density_multiplied": False,
                                "invented_subprice_subtracted": False,
                                "source_Mittel_policy": "preserve_complete_source_Mittel_after_lawful_intake"},
        "admission": {"observation_admitted": False, "service_release_admitted": False,
                      "scientific_ready": False, "execution_authorized": False},
        "effects": {"ECO_called": False, "ENV_called": False, "Store_called": False,
                    "Store_constructors": 0, "model_writes": 0, "formal_search_enabled": False,
                    "COL_price_payload_read": False, "shared_scaffold_rule_adopted": False,
                    "new_signature_created": False, "Host_action_performed": False},
        "ECO_value": None,
    }
    result["preparation_id"] = "functional-eco-quantities-sha256:" + hashlib.sha256(_canonical(result)).hexdigest()
    return result
