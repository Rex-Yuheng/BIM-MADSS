"""Deterministic unit and declared-flow kernel for environmental screening.

Mapping owns the selected conversion route and its evidence.  This module does
not infer material identity or conversion parameters; it replays the supplied
route and exposes a numeric mechanism ledger, never execution qualification.
"""

from __future__ import annotations

import copy
import math
from decimal import Decimal, InvalidOperation
from typing import Any


QUANTITY_RECONCILIATION_SCHEMA = "mas-quantity-reconciliation/1.0"
RELATIVE_TOLERANCE = 1e-9
ABSOLUTE_TOLERANCE = 1e-9

NUMERIC_SOURCE_VERSION = "mas-env-float-round12-range-guards/0.1-source-proposed"


class EnvNumericRefusal(ValueError):
    """Original typed range/precision cause; never an owner qualification."""
    def __init__(self, code, field, operation, unit):
        self.code = code
        self.field = field
        self.operation = operation
        self.unit = unit
        self.source_version = NUMERIC_SOURCE_VERSION
        super().__init__(f"{code}:{field}:{operation}")


def _input_float(value, field, *, unit=None, positive=False):
    if isinstance(value, bool):
        raise ValueError(f"{field}_must_be_finite_positive" if positive else f"{field}_must_be_finite")
    try:
        number = float(value)
    except OverflowError as exc:
        raise EnvNumericRefusal("ENV_FLOAT_CONVERSION_OVERFLOW", field, "float_input", unit) from exc
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{field}_must_be_finite_positive" if positive else f"{field}_must_be_finite") from exc
    if not math.isfinite(number):
        raise EnvNumericRefusal("ENV_NONFINITE_INPUT", field, "float_input", unit)
    # Decimal is used only to classify an exact scalar token, never to replace
    # float arithmetic, choose Decimal80, round a factor or claim precision.
    if number == 0 and isinstance(value, (int, float, str, Decimal)):
        try:
            exact = Decimal(str(value))
        except InvalidOperation as exc:
            raise EnvNumericRefusal("ENV_INPUT_ZERO_CLASSIFICATION_UNAVAILABLE",
                                    field, "float_input", unit) from exc
        if exact.is_finite() and not exact.is_zero():
            raise EnvNumericRefusal("ENV_FLOAT_INPUT_UNDERFLOW", field, "float_input", unit)
    if positive and number <= 0:
        raise ValueError(f"{field}_must_be_finite_positive")
    return number


def _working(value, *, field, operation, unit, positive=False, nonzero=False):
    if not math.isfinite(value):
        raise EnvNumericRefusal("ENV_NONFINITE_WORKING_RESULT", field, operation, unit)
    if (positive or nonzero) and value == 0:
        raise EnvNumericRefusal("ENV_ARITHMETIC_UNDERFLOW", field, operation, unit)
    if positive and value < 0:
        raise EnvNumericRefusal("ENV_POSITIVE_WORKING_DOMAIN_REQUIRED", field, operation, unit)
    return value


def _product(left, right, *, unit, operation, positive=True):
    return _working(left * right, field="computed_converted_quantity" if positive else "indicator_impact",
                    operation=operation, unit=unit, positive=positive,
                    nonzero=(left != 0 and right != 0))


def _round12(value, *, field, unit, positive=False, nonzero=False):
    rounded = round(value, 12)
    if not math.isfinite(rounded):
        raise EnvNumericRefusal("ENV_NONFINITE_ROUNDED_RESULT", field, "round12_ledger", unit)
    if (positive or nonzero) and rounded == 0:
        raise EnvNumericRefusal("ENV_ROUND12_NONZERO_PRECISION_LOSS", field, "round12_ledger", unit)
    if positive and rounded < 0:
        raise EnvNumericRefusal("ENV_POSITIVE_ROUNDED_DOMAIN_REQUIRED", field, "round12_ledger", unit)
    return rounded


def describe_numeric_policy():
    return {
        "source_version": NUMERIC_SOURCE_VERSION,
        "working_arithmetic": "python_builtin_float",
        "active_quantity_and_count": "finite_strict_positive; unused/zero routed upstream",
        "factor_domain": "finite_zero_or_signed; no factor pre-round",
        "relative_tolerance": RELATIVE_TOLERANCE,
        "absolute_tolerance": ABSOLUTE_TOLERANCE,
        "comparison_units": {
            "converted_quantity": "actual supplied converted_quantity.unit; absolute tolerance in that unit",
            "declared_unit_count": "dimensionless number of the exact declared flow; absolute tolerance in counts",
        },
        "rounding": {
            "converted_quantity_ledger": "round12 in actual converted unit, reject positive-to-zero",
            "declared_unit_count_ledger": "round12 dimensionless count; existing pipeline retained, reject positive-to-zero",
            "indicator_impact": "round12 in actual factor indicator unit; optional indicator_unit documents it, no inferred unit",
        },
        "range_boundary": "Every conversion product, chained intermediate, flow division and impact product guarded; signed nonzero impact cannot become zero by underflow/round12.",
        "scientific_method_qualified": False,
        "scientific_ready": False,
    }


def _finite_positive(value: Any, field: str) -> float:
    return _input_float(value, field, positive=True)


def _required_evidence_id(record: dict[str, Any], field: str) -> str:
    evidence_id = record.get("evidence_id")
    if not isinstance(evidence_id, str) or not evidence_id.strip():
        raise ValueError(f"{field}_evidence_id_required")
    return evidence_id.strip()


def _parameter_map(parameters: Any) -> tuple[dict[str, dict[str, Any]], list[str]]:
    if not isinstance(parameters, list):
        raise ValueError("quantity_reconciliation_parameters_must_be_a_list")
    by_name: dict[str, dict[str, Any]] = {}
    evidence_ids: list[str] = []
    for raw in parameters:
        if not isinstance(raw, dict):
            raise ValueError("quantity_reconciliation_parameter_must_be_an_object")
        name = raw.get("name")
        if not isinstance(name, str) or not name or name in by_name:
            raise ValueError("quantity_reconciliation_parameter_name_invalid_or_duplicate")
        _finite_positive(raw.get("value"), f"parameter_{name}")
        evidence_ids.append(_required_evidence_id(raw, f"parameter_{name}"))
        by_name[name] = copy.deepcopy(raw)
    return by_name, evidence_ids


def _require_parameter(
    parameters: dict[str, dict[str, Any]],
    *,
    name: str,
    unit: str,
) -> float:
    record = parameters.get(name)
    if not isinstance(record, dict) or record.get("unit") != unit:
        raise ValueError(f"quantity_reconciliation_requires_{name}_{unit}")
    return _finite_positive(record.get("value"), f"parameter_{name}")


def _close(left: float, right: float) -> bool:
    return math.isclose(
        left,
        right,
        rel_tol=RELATIVE_TOLERANCE,
        abs_tol=ABSOLUTE_TOLERANCE,
    )


def reconcile_quantity(record: dict[str, Any]) -> dict[str, Any]:
    """Replay an evidence-backed native-quantity to declared-flow conversion."""

    source = copy.deepcopy(record)
    if source.get("schema_version") != QUANTITY_RECONCILIATION_SCHEMA:
        raise ValueError("quantity_reconciliation_schema_mismatch")

    source_quantity = source.get("source_quantity")
    converted_quantity = source.get("converted_quantity")
    declared_flow = source.get("declared_reference_flow")
    if not all(isinstance(item, dict) for item in (source_quantity, converted_quantity, declared_flow)):
        raise ValueError("quantity_reconciliation_quantity_objects_required")

    source_value = _finite_positive(source_quantity.get("value"), "source_quantity_value")
    source_unit = source_quantity.get("unit")
    converted_expected = _finite_positive(
        converted_quantity.get("value"),
        "converted_quantity_value",
    )
    converted_unit = converted_quantity.get("unit")
    declared_value = _finite_positive(declared_flow.get("value"), "declared_reference_flow_value")
    declared_unit = declared_flow.get("unit")
    if not all(isinstance(unit, str) and unit for unit in (source_unit, converted_unit, declared_unit)):
        raise ValueError("quantity_reconciliation_units_required")
    if converted_unit != declared_unit:
        raise ValueError("converted_quantity_unit_must_equal_declared_reference_flow_unit")

    evidence_ids = [
        _required_evidence_id(source_quantity, "source_quantity"),
        _required_evidence_id(declared_flow, "declared_reference_flow"),
    ]
    parameters, parameter_evidence = _parameter_map(source.get("parameters"))
    evidence_ids.extend(parameter_evidence)
    route = source.get("conversion_route")

    if route == "identity":
        if parameters or source_unit != converted_unit:
            raise ValueError("identity_route_requires_equal_units_and_no_parameters")
        computed = source_value
        formula_id = "identity_quantity_v1"
    elif route == "mass_unit_conversion":
        if parameters or (source_unit, converted_unit) not in (("kg", "t"), ("t", "kg")):
            raise ValueError("mass_unit_conversion_route_contract_mismatch")
        computed = source_value * 1000 if converted_unit == "kg" else source_value / 1000
        formula_id = "exact_kg_t_conversion_v1"
    elif route == "area_to_volume":
        if source_unit != "m2" or converted_unit != "m3" or set(parameters) != {"thickness"}:
            raise ValueError("area_to_volume_route_contract_mismatch")
        computed = _product(source_value, _require_parameter(parameters, name="thickness", unit="m"),
                            unit=converted_unit, operation="area_times_thickness")
        formula_id = "area_times_thickness_v1"
    elif route == "volume_to_mass":
        if source_unit != "m3" or converted_unit != "kg" or set(parameters) != {"density"}:
            raise ValueError("volume_to_mass_route_contract_mismatch")
        computed = _product(source_value, _require_parameter(parameters, name="density", unit="kg/m3"),
                            unit=converted_unit, operation="volume_times_density")
        formula_id = "volume_times_density_v1"
    elif route == "area_to_mass":
        if source_unit != "m2" or converted_unit != "kg" or set(parameters) != {"mass_per_area"}:
            raise ValueError("area_to_mass_route_contract_mismatch")
        computed = _product(source_value, _require_parameter(
            parameters, name="mass_per_area", unit="kg/m2"),
            unit=converted_unit, operation="area_times_mass_per_area")
        formula_id = "area_times_mass_per_area_v1"
    elif route == "area_to_volume_to_mass":
        if source_unit != "m2" or converted_unit != "kg" or set(parameters) != {"thickness", "density"}:
            raise ValueError("area_to_volume_to_mass_route_contract_mismatch")
        intermediate_volume = _product(
            source_value, _require_parameter(parameters, name="thickness", unit="m"),
            unit="m3", operation="area_times_thickness_intermediate")
        computed = _product(
            intermediate_volume, _require_parameter(parameters, name="density", unit="kg/m3"),
            unit=converted_unit, operation="intermediate_volume_times_density")
        formula_id = "area_times_thickness_times_density_v1"
    elif route == "length_to_area":
        if source_unit != "m" or converted_unit != "m2" or set(parameters) != {"area_per_length"}:
            raise ValueError("length_to_area_route_contract_mismatch")
        computed = _product(source_value, _require_parameter(
            parameters, name="area_per_length", unit="m2/m"),
            unit=converted_unit, operation="length_times_area_per_length")
        formula_id = "length_times_area_per_length_v1"
    elif route == "count_to_area":
        if source_unit != "pcs" or converted_unit != "m2" or set(parameters) != {"area_per_item"}:
            raise ValueError("count_to_area_route_contract_mismatch")
        computed = _product(source_value, _require_parameter(
            parameters, name="area_per_item", unit="m2/pcs"),
            unit=converted_unit, operation="count_times_area_per_item")
        formula_id = "count_times_area_per_item_v1"
    elif route == "count_to_mass":
        if source_unit != "pcs" or converted_unit != "kg" or set(parameters) != {"mass_per_item"}:
            raise ValueError("count_to_mass_route_contract_mismatch")
        computed = _product(source_value, _require_parameter(
            parameters, name="mass_per_item", unit="kg/pcs"),
            unit=converted_unit, operation="count_times_mass_per_item")
        formula_id = "count_times_mass_per_item_v1"
    else:
        raise ValueError("unsupported_quantity_reconciliation_route")

    computed = _working(computed, field="computed_converted_quantity", operation="conversion_result",
                        unit=converted_unit, positive=True)
    declared_unit_count = _working(computed / declared_value, field="computed_declared_unit_count",
                                   operation="declared_flow_division", unit="dimensionless_declared_flow_count",
                                   positive=True)
    supplied_count = _finite_positive(source.get("declared_unit_count"), "declared_unit_count")
    if not _close(computed, converted_expected):
        raise ValueError("converted_quantity_reconciliation_failed")
    if not _close(declared_unit_count, supplied_count):
        raise ValueError("declared_unit_count_reconciliation_failed")

    return {
        "schema_version": QUANTITY_RECONCILIATION_SCHEMA,
        "reconciliation_status": "reconciled",
        "conversion_route": route,
        "formula_id": formula_id,
        "source_quantity": source_quantity,
        "parameters": list(copy.deepcopy(source.get("parameters") or [])),
        "computed_converted_quantity": {
            "value": _round12(computed, field="computed_converted_quantity", unit=converted_unit, positive=True),
            "unit": converted_unit,
        },
        "declared_reference_flow": declared_flow,
        "computed_declared_unit_count": _round12(declared_unit_count, field="computed_declared_unit_count",
                                                 unit="dimensionless_declared_flow_count", positive=True),
        "evidence_ids": sorted(set(evidence_ids)),
        "mapping_status": source.get("status"),
    }


def calculate_native_volume_intensity_impact(*, assessment_purpose: str,
        native_project_volume: Any, native_project_unit: str,
        source_intensity_per_m3: Any, source_intensity_unit: str,
        output_unit: str | None = None) -> float:
    """Source-proposed direct intensity * project-volume arithmetic only.

    Explicit unit DATA declares this fixed method basis; it does not authenticate
    a dataset, method, unit mapping or producer. The original declared 1 m3 flow
    is replayed by the caller for source applicability, not used as a count
    multiplier. An unknown canonical output unit remains unknown. All existing
    float/range/nonzero-round guards are reused; signed and zero factors remain.
    """
    if (type(assessment_purpose) is not str or assessment_purpose !=
            "per_instance_wall_material_aggregate_unnormalized_screening"):
        raise ValueError("native_volume_intensity_exact_purpose_required")
    if (type(native_project_unit) is not str or native_project_unit != "m3" or
            type(source_intensity_unit) is not str or source_intensity_unit != "kgCO2eq/m3"):
        raise ValueError("native_volume_intensity_explicit_source_units_required")
    if output_unit is not None and (type(output_unit) is not str or not output_unit):
        raise ValueError("output_unit_must_be_explicit_nonempty_or_unknown")
    volume = _input_float(native_project_volume, "native_project_volume",
                          unit=native_project_unit, positive=True)
    intensity = _input_float(source_intensity_per_m3, "source_intensity_per_m3",
                             unit=source_intensity_unit)
    impact = _product(volume, intensity, unit=output_unit,
                      operation="native_source_intensity_times_project_volume", positive=False)
    return _round12(impact, field="indicator_impact", unit=output_unit,
                    nonzero=(intensity != 0))


def calculate_indicator_impact(*, declared_unit_count: Any, factor_value: Any,
                               indicator_unit: str | None = None) -> float:
    """Existing round12 scalar operation with finite/precision guards.

    The optional unit is explicit DATA for diagnostics, never inferred or
    authenticated here. A genuine zero/negative factor remains valid.
    """
    if indicator_unit is not None and (not isinstance(indicator_unit, str) or not indicator_unit):
        raise ValueError("indicator_unit_must_be_explicit_nonempty_or_unknown")
    count = _input_float(declared_unit_count, "declared_unit_count",
                         unit="dimensionless_declared_flow_count", positive=True)
    factor = _input_float(factor_value, "factor_value", unit=indicator_unit)
    impact = _product(count, factor, unit=indicator_unit,
                      operation="declared_count_times_factor", positive=False)
    return _round12(impact, field="indicator_impact", unit=indicator_unit,
                    nonzero=(factor != 0))
