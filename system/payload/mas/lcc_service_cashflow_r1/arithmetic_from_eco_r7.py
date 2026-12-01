"""Unchanged pure arithmetic definitions extracted from qualified ECO R7.

Only lexical numbers, canonical hashes and explicit source billing periods are
reused. No real-rate PV kernel or Owner package initializer is imported.
"""
import copy
import hashlib
import json
import re
from decimal import Decimal, localcontext
from fractions import Fraction

_DECIMAL = re.compile(r"-?(0|[1-9][0-9]*)(\.[0-9]+)?\Z")

class CostInputError(ValueError):
    pass


def need(condition, code):
    if not condition:
        raise CostInputError(code)


def canonical(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False, allow_nan=False,
                      separators=(",", ":")).encode("utf-8")


def digest(value):
    return hashlib.sha256(canonical(value)).hexdigest()


def decimal(value, code="EXACT_DECIMAL_LEXEME_REQUIRED", *, signed=False):
    need(type(value) is str and len(value) <= 1000 and bool(_DECIMAL.fullmatch(value)), code)
    number = Decimal(value)
    need(number.is_finite() and (signed or number >= 0), code)
    return Fraction(number)


def lexeme(number):
    with localcontext() as context:
        context.prec = max(1100, len(str(number.numerator)) + len(str(number.denominator)) + 20)
        value = format(Decimal(number.numerator) / Decimal(number.denominator), "f")
    return value.rstrip("0").rstrip(".") if "." in value else value


def text(value):
    return type(value) is str and bool(value.strip())


def refs(value):
    need(type(value) is list and bool(value) and all(type(item) is dict for item in value),
         "EXACT_SOURCE_OR_USE_REFERENCES_REQUIRED")
    return copy.deepcopy(value)


def _period_multiplier(duration, billing):
    need(type(billing) is dict and billing.get("kind") in {"once", "additional_periods", "native_weeks"},
         "EXACT_SOURCE_BILLING_TERMS_REQUIRED")
    if billing["kind"] == "once":
        return Fraction(1), {"kind": "once", "zero_weeks_cancels_base_fee": False}
    if billing["kind"] == "native_weeks":
        need(set(billing) == {"kind", "source_refs"}, "NATIVE_WEEK_RATE_CANNOT_DECLARE_FREE_OR_ADDITIONAL_PERIODS")
        refs(billing["source_refs"])
        need(duration.denominator == 1, "NATIVE_WEEK_RATE_REQUIRES_PROJECT_INTEGER_WEEKS")
        return duration, {**copy.deepcopy(billing), "billing_basis": "source_native_area_week_rate",
            "billable_week_count_lexeme": lexeme(duration), "project_duration_weeks_lexeme": lexeme(duration),
            "free_period_default_used": False, "zero_weeks_cancels_once_fees": False}
    included = decimal(billing.get("included_weeks_lexeme"), "SOURCE_INCLUDED_STAND_TIME_REQUIRED")
    period = decimal(billing.get("period_weeks_lexeme"), "SOURCE_ADDITIONAL_PERIOD_REQUIRED")
    need(period > 0 and billing.get("rounding") in {"per_started_period", "pro_rata"},
         "SOURCE_ADDITIONAL_PERIOD_ROUNDING_REQUIRED")
    refs(billing.get("source_refs"))
    ratio = max(duration - included, Fraction(0)) / period
    if billing["rounding"] == "per_started_period":
        ratio = Fraction((ratio.numerator + ratio.denominator - 1) // ratio.denominator)
    return ratio, {**copy.deepcopy(billing), "billable_period_count_lexeme": lexeme(ratio),
                   "project_duration_weeks_lexeme": lexeme(duration)}
