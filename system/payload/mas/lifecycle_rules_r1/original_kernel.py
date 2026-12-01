"""Concrete ABI over the three declared, unchanged original ENV exports.

The original qualified loader supplies the functions and their custody refs.
This module has no loader, Source file reads, grant resolver or Owner creation.
Its new cohort aggregation is explicitly not a newly invented original export.
"""
from __future__ import annotations

import copy
import math

from .borrowed import BorrowedFunction, OwnerCore
from .contracts import InputUnavailable, digest, need, number, references, result_number

KERNEL_BYTES = 16917
KERNEL_SHA256 = "b5ad6c575411c335ab370c4241ea772dc399987d0b38e4a79ce4918c1ffc2e59"
KERNEL_MODULE = "mas_installed_product.backend.selected_env_calculation"
COHORT_SUM_POLICY = "ordered_binary64_cohort_sum_then_guarded_round12/1.0"


def guarded_cohort_sum(*, values):
    """New accounting extension, same primitive policy as Source56.total.

    Source56's total is private, not a normal-loader public export. This finite
    sum therefore requires affected owning adoption with the new cohort grain.
    It neither calls nor claims an original aggregation export. An empty known
    event set is a mathematical zero; missing factors never enter this call.
    """
    need(type(values) is tuple, "EXACT_ORDERED_COHORT_VALUE_SET_REQUIRED")
    value = 0.0
    for row in values:
        need(type(row) is dict and row.get("unit") == "kgCO2eq", "COHORT_AGGREGATION_UNIT_MISMATCH")
        exact = result_number(row.get("value_lexeme"))
        try:
            item = float(exact)
            need(math.isfinite(item) and (item != 0 or exact == 0), "COHORT_SUM_FLOAT_INPUT_RANGE_INVALID")
            value += item
        except OverflowError as error:
            raise InputUnavailable("COHORT_SUM_FLOAT_INPUT_RANGE_INVALID") from error
        need(math.isfinite(value), "COHORT_SUM_NONFINITE_WORKING_RESULT")
    rounded = round(value, 12)
    need(math.isfinite(rounded) and (value == 0 or rounded != 0), "COHORT_SUM_NONZERO_ROUND12_PRECISION_LOSS")
    return {"value_lexeme": repr(rounded), "unit": "kgCO2eq", "numeric_policy": COHORT_SUM_POLICY,
        "aggregation_is_new_accounting_extension": True, "original_aggregation_export_claimed": False,
        "scientific_ready": False, "owning_acceptance_created": False}


def _selected(core, key, symbol):
    port = core.port(key)
    need(port.module == KERNEL_MODULE and port.symbol == symbol
         and port.source_ref.get("bytes") == KERNEL_BYTES and port.source_ref.get("sha256") == KERNEL_SHA256,
         "EXACT_R186_SELECTED_ORIGINAL_KERNEL_EXPORT_REQUIRED:" + symbol)
    return port


def bind_original_env_kernel(*, original_core, adapter_source_ref, adapter_selection_refs):
    """Called only by parent glue after genuine loader/custody qualification.

    Structural matching here does not authenticate a callback. The resulting
    outputs remain mechanism-only even with a fixture callback. Root/current
    Owner acceptance is never replaced by this function or its Python type.
    """
    need(isinstance(original_core, OwnerCore), "EXPLICIT_ORIGINAL_PURE_KERNEL_PORT_SET_REQUIRED")
    references([adapter_source_ref])
    references(adapter_selection_refs)
    reconcile = _selected(original_core, "env.reconcile_quantity", "reconcile_quantity")
    indicator = _selected(original_core, "env.indicator_impact", "calculate_indicator_impact")
    native = _selected(original_core, "env.native_volume_impact", "calculate_native_volume_intensity_impact")

    def module_impact(*, quantity, factor, module, purpose):
        need(factor.get("module") == module and factor.get("purpose") == purpose, "KERNEL_FACTOR_PURPOSE_JOIN_REQUIRED")
        output_unit = factor.get("output_unit")
        need(output_unit == "kgCO2eq", "EXPLICIT_CANONICAL_OUTPUT_UNIT_REQUIRED")
        reconciliation = quantity.get("quantity_reconciliation")
        need(type(reconciliation) is dict, "EXACT_OWNER_QUANTITY_RECONCILIATION_REQUIRED")
        source_quantity = reconciliation.get("source_quantity", {})
        need(source_quantity.get("unit") == quantity.get("unit")
             and result_number(str(source_quantity.get("value"))) == number(quantity.get("value_lexeme")),
             "COHORT_ORIGINAL_NATIVE_QUANTITY_RECONCILIATION_JOIN_REQUIRED")
        original_flow = reconciliation.get("declared_reference_flow", {})
        selected_flow = factor.get("reference_flow", {})
        need(original_flow.get("unit") == selected_flow.get("unit")
             and result_number(str(original_flow.get("value"))) == number(selected_flow.get("value_lexeme"), positive=True),
             "EXACT_ORIGINAL_REFERENCE_FLOW_JOIN_REQUIRED")
        reconciled = reconcile.function(copy.deepcopy(reconciliation))
        if factor.get("quantity_route") == "native_volume_intensity":
            need(reconciled["conversion_route"] == "identity" and quantity.get("origin_kind") == "native_revit",
                 "NATIVE_VOLUME_ROUTE_REQUIRES_ORIGINAL_VOLUME_IDENTITY")
            assessment_purpose = factor.get("assessment_purpose")
            need(assessment_purpose == "per_instance_wall_material_aggregate_unnormalized_screening",
                 "EXACT_ORIGINAL_NATIVE_VOLUME_ASSESSMENT_PURPOSE_REQUIRED")
            value = native.function(assessment_purpose=assessment_purpose,
                native_project_volume=source_quantity["value"], native_project_unit=source_quantity["unit"],
                source_intensity_per_m3=factor["value_lexeme"], source_intensity_unit=factor["unit"], output_unit=output_unit)
            symbol = native.symbol
        else:
            need(factor.get("quantity_route") == "declared_reference_flow", "EXPLICIT_SELECTED_QUANTITY_ROUTE_REQUIRED")
            value = indicator.function(declared_unit_count=reconciled["computed_declared_unit_count"],
                                       factor_value=factor["value_lexeme"], indicator_unit=output_unit)
            symbol = indicator.symbol
        result_number(repr(value))
        return {"value_lexeme": repr(value), "unit": output_unit,
            "original_kernel_symbol": symbol, "original_kernel_ref": copy.deepcopy(indicator.source_ref),
            "original_reconciliation_sha256": digest(reconciled), "input_quantity_sha256": digest(quantity),
            "factor_sha256": digest(factor), "numeric_policy": "original_selected_ENV_float_round12",
            "new_density_conversion_performed": False, "new_reference_flow_division_performed": False,
            "scientific_ready": False, "owning_acceptance_created": False}

    dependencies = tuple(adapter_selection_refs) + (reconcile.source_ref,) + tuple(reconcile.selection_refs)
    ports = dict(original_core._functions)
    ports["env.module_impact"] = BorrowedFunction(module_impact, __name__, "module_impact",
                                                adapter_source_ref, dependencies)
    ports["env.sum_impacts"] = BorrowedFunction(guarded_cohort_sum, __name__, "guarded_cohort_sum",
                                              adapter_source_ref, tuple(adapter_selection_refs))
    return OwnerCore(ports)
