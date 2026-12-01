"""One external-wall example constraint, independent of lifecycle costs."""
from decimal import Decimal
from math import isfinite
from .canonical_preparation import need, number

POLICY = 'component_total_thickness_interval_qualified_slot_choices'
EXAMPLE_SCOPE = 'external_wall_example'


def _decimal_text(value):
    text = format(value, 'f')
    return text.rstrip('0').rstrip('.') if '.' in text else text


def limits(actual_native_width, minimum_total_mm='0', maximum_total_mm=None):
    need(type(actual_native_width) is dict and actual_native_width.get('unit') == 'm',
         'OPTIMIZATION_MODEL_THICKNESS_METRES_REQUIRED')
    model = number(actual_native_width.get('lexeme')) * Decimal(1000)
    need(model > 0, 'OPTIMIZATION_MODEL_THICKNESS_POSITIVE_REQUIRED')
    maximum = model if maximum_total_mm is None else number(maximum_total_mm)
    minimum = number(minimum_total_mm)
    need(isfinite(float(minimum)) and isfinite(float(maximum)), 'FINITE_OPTIMIZATION_THICKNESS_INTERVAL_REQUIRED')
    need(0 <= minimum <= maximum, 'OPTIMIZATION_THICKNESS_INTERVAL_INVALID')
    return {'minimum': _decimal_text(minimum), 'maximum': _decimal_text(maximum), 'unit': 'mm'}


def matches_limits(requested, actual_native_width):
    if (type(requested) is not dict or set(requested) != {'minimum', 'maximum', 'unit'}
            or requested['unit'] != 'mm'):
        return False
    expected = limits(actual_native_width, requested['minimum'], requested['maximum'])
    return number(requested['maximum']) == number(expected['maximum'])


def check_total(total_m, actual_native_width, minimum_total_mm='0', maximum_total_mm=None):
    from thickness_applicability import compare_source_thickness_bounds, COMPARISON_PROFILE
    bounds = limits(actual_native_width, minimum_total_mm, maximum_total_mm)
    low, high = Decimal(bounds['minimum']) / 1000, Decimal(bounds['maximum']) / 1000
    total = number(total_m)
    # Only native conversion noise at physical limits; no percentage expansion.
    passed, lower_noise, upper_noise = compare_source_thickness_bounds(float(total), float(low), float(high))
    return {'policy': POLICY, 'status': 'pass' if passed else 'fail',
        'thickness_limits_mm': bounds, 'registered_total': {'lexeme': str(total), 'unit': 'm'},
        'within_total_thickness_bounds': passed, 'comparison_profile': COMPARISON_PROFILE,
        'lower_conversion_noise_m': repr(lower_noise), 'upper_conversion_noise_m': repr(upper_noise),
        'nominal_design_tolerance_added': False}
