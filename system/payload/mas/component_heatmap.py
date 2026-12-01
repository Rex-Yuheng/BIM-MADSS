"""Current whole-wall availability and pure display colour, never ENV arithmetic.

The four material results retain their original contexts; they are not summed.
The colour helper ports paletteColor/interpolateByte from the existing paper
packet composer and exact-display-decimal.mjs, using the same half-up bytes.
"""
from __future__ import annotations

import copy
from decimal import Decimal, InvalidOperation, localcontext
from fractions import Fraction
import re
from typing import Any


PALETTE = ("#8fbd51", "#f2e529", "#c95750")
GREY = "#8a8a8a"
COLORMAP = "sequential_green_yellow_red_linear_srgb_two_segments"
_DECIMAL = re.compile(r"-?(0|[1-9][0-9]*)(?:\.[0-9]+)?(?:[eE][+-]?[0-9]+)?\Z")
_REQUIRED = (
    "complete_current_whole_component_owning_ENV_result",
    "one_matching_assessment_context_and_snapshot_for_all_contributions",
    "explicit_complete_additive_scope_including_actual_selected_C_modules",
    "complete_applicable_component_candidate_low_and_high_results",
    "exact_result_input_identity_hashes_and_owner_read_qualification",
)


class ComponentHeatmapError(ValueError):
    def __init__(self, code: str):
        self.code = code
        super().__init__(code)


def _decimal(value: str) -> Decimal:
    if type(value) is not str or not _DECIMAL.fullmatch(value):
        raise ComponentHeatmapError("COMPONENT_DECIMAL_LEXEME_REQUIRED")
    try:
        result = Decimal(value)
    except InvalidOperation as error:
        raise ComponentHeatmapError("COMPONENT_DECIMAL_LEXEME_REQUIRED") from error
    # Retain the existing exact display module's finite decimal-size boundary.
    if not result.is_finite() or abs(result.as_tuple().exponent) > 10000 or len(result.as_tuple().digits) > 10000:
        raise ComponentHeatmapError("COMPONENT_DECIMAL_BOUND")
    return result


def map_component_colour(*, value: str, low: str, high: str) -> dict[str, Any]:
    """Numeric-only projection of supplied complete bounds, without admission.

    No ENV result is inferred from invoking this helper. It has no relationship
    to current material values until an owning complete component seam supplies
    qualified inputs; build_component_heatmap does not call it.
    """
    current, lower, upper = (_decimal(item) for item in (value, low, high))
    if lower > upper:
        raise ComponentHeatmapError("COMPONENT_RANGE_REVERSED")
    with localcontext() as context:
        context.prec = max(len(item.as_tuple().digits) + abs(item.as_tuple().exponent)
                           for item in (current, lower, upper)) * 2 + 20
        middle = (lower + upper) / Decimal(2)
    base = {"value": value, "unit": "kgCO2eq", "range": {"low": low, "mid": format(middle, "f"), "high": high},
            "palette": list(PALETTE), "colormap": COLORMAP, "numeric_projection_only": True,
            "scientific_admission_created": False, "rounded_before_mapping": False}
    if lower == upper:
        return {**base, "state": "equal_range", "color": GREY, "position_ratio": None,
                "marker": None, "difference_claim": False}
    fraction = (Fraction(current) - Fraction(lower)) / (Fraction(upper) - Fraction(lower))
    ratio = {"numerator": str(fraction.numerator), "denominator": str(fraction.denominator)}
    if fraction < 0 or fraction > 1:
        return {**base, "state": "out_of_range", "color": GREY,
                "position_ratio": ratio, "marker": None, "clamped": False}
    first = fraction <= Fraction(1, 2)
    local = fraction * 2 if first else fraction * 2 - 1
    start, end = PALETTE[0 if first else 1], PALETTE[1 if first else 2]
    channels = []
    for index in (1, 3, 5):
        left, right = int(start[index:index + 2], 16), int(end[index:index + 2], 16)
        n, d = local.numerator, local.denominator
        byte_numerator = left * d + (right - left) * n
        channels.append((byte_numerator * 2 + d) // (2 * d))
    return {**base, "state": "mapped", "color": "#" + "".join(f"{byte:02x}" for byte in channels),
            "position_ratio": ratio, "marker": {"shape": "solid_triangle", "value": value}, "clamped": False}


def _output(value: Any) -> dict:
    if type(value) is not dict:
        return {}
    if "tool" in value:
        return value.get("output", {}) if value.get("status") == "ok" and type(value.get("output")) is dict else {}
    return value


def build_component_heatmap(*, context=None, capture=None, owner_reports=None, display=None) -> dict[str, Any]:
    """Build the honest current unavailable whole-wall tile from read-only inputs.

    This currently has no complete-component owner consumer. Caller booleans,
    material totals, display magnitudes and historical candidate pools cannot
    make it available. The owner seam must be implemented/tested separately.
    """
    capture_output = _output(capture)
    observed = capture_output.get("capture", capture_output)
    observed = observed if type(observed) is dict else {}
    observation = observed.get("observation", {})
    observation = observation if type(observation) is dict else {}
    wall, document = observation.get("wall", {}), observation.get("document", {})
    wall = wall if type(wall) is dict else {}
    document = document if type(document) is dict else {}
    snapshot = observed.get("snapshot_identity", {})
    snapshot = snapshot if type(snapshot) is dict else {}
    identity = None
    if wall.get("unique_id") is not None:
        identity = {"wall_element_id": wall.get("element_id"), "wall_unique_id": wall.get("unique_id"),
                    "wall_version_guid": wall.get("version_guid"), "wall_name": wall.get("name"),
                    "document_unique_id": document.get("unique_id"),
                    "observation_snapshot_id": snapshot.get("snapshot_id"),
                    "identity_basis": "supplied_readonly_wall_observation_not_scientific_admission"}
    owner_output, display_output = _output(owner_reports), _output(display)
    rows = owner_output.get("results", [])
    if type(rows) is not list:
        rows = []
    snapshots = []
    for row in rows:
        input_context = row.get("input_context", {}) if type(row) is dict else {}
        if type(input_context) is dict and type(input_context.get("snapshot_id")) is str:
            value = input_context["snapshot_id"]
            if value not in snapshots:
                snapshots.append(value)
    reasons = ["COMPLETE_CURRENT_COMPONENT_OWNER_RESULT_UNAVAILABLE",
               "COMPLETE_COMPONENT_CANDIDATE_BOUNDS_UNAVAILABLE",
               "COMMON_CONTEXT_SNAPSHOT_AND_ADDITIVE_SCOPE_NOT_CLOSED"]
    if identity is None:
        reasons.append("ACTUAL_WALL_IDENTITY_UNAVAILABLE")
    if len(snapshots) > 1:
        reasons.append("ORIGINAL_MATERIAL_RESULT_SNAPSHOTS_REMAIN_DISTINCT")
    return {
        "schema_version": "mas-current-component-heatmap/1.0-source",
        "state": "unavailable", "status": "unavailable", "record_grain": "whole_wall_component",
        "value": None, "value_lexeme": None, "unit": "kgCO2eq",
        "range": {"low": None, "mid": None, "high": None},
        "palette": list(PALETTE), "colormap": COLORMAP, "color": GREY, "marker": None,
        "actual_wall_identity": identity, "reasons": reasons, "required_inputs": list(_REQUIRED),
        "context": copy.deepcopy(context) if type(context) is dict else None,
        "capture_snapshot_observation": copy.deepcopy(snapshot) if snapshot else None,
        "original_material_snapshot_ids": snapshots,
        "source_status": {"capture": capture.get("status") if type(capture) is dict else None,
                          "owner_reports": owner_reports.get("status") if type(owner_reports) is dict else None,
                          "display_component": display_output.get("component", {}).get("status")
                              if type(display_output.get("component")) is dict else None},
        "partial_sum_performed": False, "original_contexts_preserved": True,
        "candidate_comparison_complete": False, "scientific_admission_created": False,
        "effects": {"ENV_called": False, "ECO_called": False, "Store_called": False,
                    "Host_called": False, "Start_B_started": False, "source_projection_only": True},
    }


__all__ = ["PALETTE", "GREY", "COLORMAP", "ComponentHeatmapError", "map_component_colour", "build_component_heatmap"]
