"""Pure scoped comparison; callers bind identity/unit and an explicit policy.

This never edits a source value or changes a result/cache identity.
"""
from decimal import Decimal, localcontext

NATIVE_QUANTITY_RELATIVE_LIMIT = '0.001'


def quantities_agree(*values):
    """Compare native quantities only; never widen a quote's applicability range."""
    try:
        comparison = compare_numeric_group(values, relative_limit=NATIVE_QUANTITY_RELATIVE_LIMIT)
        return Decimal(comparison['lower_lexeme']) >= 0 and comparison['within_limit']
    except (ValueError, TypeError, ArithmeticError):
        return False


def quantity_records_agree(actual, expected):
    return (isinstance(actual, dict) and isinstance(expected, dict)
            and bool(actual.get('unit')) and actual['unit'] == expected.get('unit')
            and quantities_agree(actual.get('value'), expected.get('value')))


def compare_numeric_group(values, *, relative_limit):
    def number(value):
        if type(value) not in (str, int, float, Decimal):
            raise ValueError('FINITE_NUMERIC_COMPARISON_REQUIRED')
        try:result = Decimal(str(value))
        except ArithmeticError as error:raise ValueError('FINITE_NUMERIC_COMPARISON_REQUIRED') from error
        if not result.is_finite():raise ValueError('FINITE_NUMERIC_COMPARISON_REQUIRED')
        return result
    if type(values) not in (list, tuple) or not values:
        raise ValueError('NONEMPTY_NUMERIC_COMPARISON_GROUP_REQUIRED')
    numbers = [number(value) for value in values]
    limit = number(relative_limit)
    if limit < 0:raise ValueError('NONNEGATIVE_RELATIVE_LIMIT_REQUIRED')
    low, high = min(numbers), max(numbers)
    with localcontext() as context:
        context.prec = max(50, sum(len(value.as_tuple().digits) for value in [*numbers, limit]) + 20)
        difference = high - low
        scale = max(abs(low), abs(high))
        within = difference <= limit * scale if scale else difference == 0
        spread = difference / scale if scale else Decimal(0)
    return {'within_limit': within, 'lower_lexeme': str(low), 'upper_lexeme': str(high),
        'absolute_difference_lexeme': str(difference), 'scale_lexeme': str(scale),
        'relative_spread_lexeme': str(spread), 'relative_limit_lexeme': str(limit)}


def compare_conversion_boundary(value, boundary, operator, *, native_scale=1):
    """Two binary64 ULPs in the original unit, never a design percentage.

    Callers establish finite numeric provenance and compatible units. Exact
    project/source declarations use their original comparison instead.
    """
    from fractions import Fraction
    from math import isfinite, ulp
    actual, limit, scale = Fraction(value), Fraction(boundary), Fraction(native_scale)
    if scale <= 0 or operator not in ('at_most', 'at_least', 'greater_than', 'equals'):
        raise ValueError('NUMERIC_CONVERSION_BOUNDARY_POLICY_INVALID')
    endpoint = float(limit / scale)
    if not isfinite(endpoint):
        raise ValueError('FINITE_NUMERIC_COMPARISON_REQUIRED')
    # Zero remains an exact physical boundary; no subnormal zero allowance.
    noise = Fraction.from_float(2 * ulp(endpoint)) * scale if limit else Fraction(0)
    if operator == 'equals': return abs(actual-limit) <= noise
    if operator == 'at_most': return actual <= limit+noise
    if operator == 'at_least': return actual >= limit-noise
    return actual > limit+noise
