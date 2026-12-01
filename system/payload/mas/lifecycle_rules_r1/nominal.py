"""Independent paired nominal profile; never replaces original real results."""
from __future__ import annotations

from decimal import Decimal, InvalidOperation, ROUND_HALF_EVEN, localcontext
from fractions import Fraction

from .contracts import InputUnavailable, digest, fact, lexeme, need, number, references, text


def _profile(profile):
    need(type(profile) is dict and profile.get("convention") == "paired_nominal",
         "EXPLICIT_PAIRED_NOMINAL_PROFILE_REQUIRED")
    text(profile.get("profile_id"))
    text(profile.get("permitted_use"))
    need(profile["permitted_use"] == "main_cost", "MAINTENANCE_PROFILE_CANNOT_PRICE_MAIN_COST")
    references(profile.get("source_refs"))
    references(profile.get("use_refs"))
    need(profile.get("currency") == "EUR" and profile.get("tax_basis") == "net", "EXACT_NET_EUR_PROFILE_REQUIRED")
    need(profile.get("time_unit") == "year" and profile.get("growth_start") == "explicit_price_base",
         "EXPLICIT_PRICE_BASE_TIMING_REQUIRED")
    need(profile.get("numeric_policy") == "decimal_power_60_digits_half_even_r1",
         "EXPLICIT_NOMINAL_NUMERIC_POLICY_REQUIRED")
    g = number(profile.get("g_lexeme"), signed=True)
    i = number(profile.get("i_lexeme"), signed=True)
    need(g > -1 and i > -1, "PAIRED_RATES_MUST_EXCEED_MINUS_ONE")
    return g, i


def _power(base, exponent):
    """Versioned Decimal policy supports explicit fractional event years."""
    with localcontext() as precision:
        precision.prec = 60
        precision.rounding = ROUND_HALF_EVEN
        try:
            b = Decimal(base.numerator) / Decimal(base.denominator)
            e = Decimal(exponent.numerator) / Decimal(exponent.denominator)
            result = b ** e
        except (ArithmeticError, InvalidOperation, ValueError) as error:
            raise InputUnavailable("NOMINAL_PRESENT_VALUE_NUMERIC_RANGE_INVALID") from error
        need(result.is_finite() and result > 0, "NOMINAL_PRESENT_VALUE_NUMERIC_RANGE_INVALID")
        return result


def paired_nominal_cashflow(*, base_amount, timing, profile, clock_validator=None):
    """C03/C04/C06. Dates, t and tau are bound inputs, not inferred years."""
    fact(base_amount, unit="EUR", purpose="base_net_service_amount")
    amount = number(base_amount.get("value_lexeme"))
    g, i = _profile(profile)
    need(type(timing) is dict, "EXPLICIT_CASHFLOW_TIMING_REQUIRED")
    if clock_validator is None:
        for key in ("price_base_date", "payment_date", "valuation_date", "timing_basis_id"):
            text(timing.get(key), "EXACT_PRICE_PAYMENT_VALUATION_TIMING_REQUIRED")
    else:
        clock_validator(timing)
    references(timing.get("source_refs"))
    references(timing.get("use_refs"))
    t = number(timing.get("t_lexeme"))
    tau = number(timing.get("tau_lexeme"))
    need(t <= 50, "PAYMENT_TIME_OUTSIDE_50_YEAR_SCOPE")
    with localcontext() as precision:
        precision.prec = 60
        precision.rounding = ROUND_HALF_EVEN
        nominal = Decimal(amount.numerator) / Decimal(amount.denominator) * _power(1 + g, tau)
        present = nominal / _power(1 + i, t)
        need(nominal.is_finite() and present.is_finite(), "NOMINAL_PRESENT_VALUE_NUMERIC_RANGE_INVALID")
    # This is a derived identity. It supplies no real-rate qualification.
    equivalent = (1 + i) / (1 + g) - 1
    return {"status": "mechanism_calculated", "convention": "paired_nominal",
        "nominal_value_lexeme": format(nominal, "f"), "present_value_lexeme": format(present, "f"),
        "unit": "EUR", "t_lexeme": lexeme(t), "tau_lexeme": lexeme(tau),
        "derived_equivalent_real_rate_lexeme": lexeme(equivalent),
        "derived_equivalent_real_rate_ratio": {"numerator": str(equivalent.numerator), "denominator": str(equivalent.denominator)},
        "equivalent_real_profile_applies_to_this_cashflow": tau == t,
        "equivalence_reason": "tau_equals_t" if tau == t else "tau_differs_from_t_no_real_profile_substitution",
        "numeric_policy": profile["numeric_policy"], "profile_sha256": digest(profile),
        "timing_sha256": digest(timing), "base_amount_sha256": digest(base_amount),
        "original_real_result_replaced": False, "maintenance_result_replaced": False,
        "scientific_ready": False, "owning_acceptance_created": False}


def equivalent_real_rate(*, profile):
    g, i = _profile(profile)
    rate = (1 + i) / (1 + g) - 1
    return {"value_lexeme": lexeme(rate), "unit": "1/year",
        "exact_ratio": {"numerator": str(rate.numerator), "denominator": str(rate.denominator)},
        "profile_sha256": digest(profile), "derived_only": True,
        "per_cashflow_equivalence_requires_tau_equals_t": True,
        "real_discount_profile_created": False, "scientific_ready": False}
