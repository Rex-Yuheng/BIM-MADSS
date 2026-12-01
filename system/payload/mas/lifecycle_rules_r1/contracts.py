"""Versioned, deterministic data and trace helpers for the original Owner."""
from __future__ import annotations

from dataclasses import asdict, is_dataclass
from decimal import Decimal, ROUND_HALF_EVEN, localcontext
from fractions import Fraction
import hashlib
import json
import re

VERSION = "mas-lifecycle-rules/1.0"
_DECIMAL = re.compile(r"-?(0|[1-9][0-9]*)(\.[0-9]+)?\Z")
_SHA = re.compile(r"[a-f0-9]{64}\Z")


class InputUnavailable(ValueError):
    """A missing or incompatible input affects only its consuming scope."""
    def __init__(self, code):
        self.code = code
        super().__init__(code)


def need(value, code):
    if not value:
        raise InputUnavailable(code)


def value_data(value):
    if is_dataclass(value):
        return value_data(asdict(value))
    if isinstance(value, Fraction):
        return {"numerator": value.numerator, "denominator": value.denominator}
    if isinstance(value, Decimal):
        return format(value, "f")
    if isinstance(value, dict):
        return {key: value_data(item) for key, item in value.items()}
    if isinstance(value, (tuple, list)):
        return [value_data(item) for item in value]
    return value


def canonical(value):
    return json.dumps(value_data(value), ensure_ascii=False, sort_keys=True,
                      separators=(",", ":"), allow_nan=False).encode("utf-8")


def digest(value):
    return hashlib.sha256(canonical(value)).hexdigest()


def text(value, code="EXPLICIT_IDENTITY_REQUIRED"):
    need(type(value) is str and bool(value.strip()), code)
    return value


def sha(value, code="EXACT_SHA256_REQUIRED"):
    need(type(value) is str and _SHA.fullmatch(value), code)
    return value


def number(value, code="EXACT_FINITE_DECIMAL_LEXEME_REQUIRED", *, positive=False, signed=False):
    need(type(value) is str and len(value) <= 256 and _DECIMAL.fullmatch(value), code)
    result = Fraction(Decimal(value))
    need(signed or result >= 0, code)
    need(not positive or result > 0, code)
    return result


def lexeme(value):
    value = Fraction(value)
    with localcontext() as context:
        context.prec = max(60, len(str(value.numerator)) + len(str(value.denominator)) + 20)
        context.rounding = ROUND_HALF_EVEN
        result = format(Decimal(value.numerator) / Decimal(value.denominator), "f")
    return result.rstrip("0").rstrip(".") if "." in result else result


def references(refs, code="EXACT_SOURCE_PARAMETER_USE_REFS_REQUIRED"):
    need(type(refs) in (tuple, list) and bool(refs), code)
    for ref in refs:
        need(type(ref) is dict and type(ref.get("bytes")) is int and ref["bytes"] > 0, code)
        if set(ref) == {"record_id", "bytes", "sha256"}:
            sha(ref["sha256"], code)
            need(ref["record_id"] == "mas-lcc-record:sha256:" + ref["sha256"], code)
        else:
            text(ref.get("path", ref.get("relative_path")), code)
            sha(ref.get("sha256"), code)
    return tuple(refs)


def fact(record, *, unit=None, purpose=None):
    need(type(record) is dict and record.get("value_state") == "known",
         "INPUT_VALUE_NOT_KNOWN_NO_ZERO_DEFAULT")
    text(record.get("profile_id"), "EXACT_PROFILE_REQUIRED")
    text(record.get("use_id"), "EXACT_USE_SELECTOR_REQUIRED")
    references(record.get("source_refs"))
    references(record.get("use_refs"))
    text(record.get("unit"), "EXACT_INPUT_UNIT_REQUIRED")
    if unit is not None:
        need(record.get("unit") == unit, "EXACT_INPUT_UNIT_MISMATCH")
    if purpose is not None:
        need(record.get("purpose") == purpose, "INPUT_PURPOSE_NOT_APPLICABLE")
    return record


def result_number(value):
    """Replay original machine decimals, including finite repr exponents."""
    need(type(value) is str and len(value) <= 256
         and re.fullmatch(r"-?(0|[1-9][0-9]*)(\.[0-9]+)?([eE][+-]?[0-9]+)?", value),
         "ORIGINAL_FINITE_RESULT_LEXEME_REQUIRED")
    parsed = Decimal(value)
    need(parsed.is_finite() and abs(parsed.as_tuple().exponent) <= 1000,
         "ORIGINAL_RESULT_NUMERIC_RANGE_INVALID")
    return Fraction(parsed)


def trace(formula_id, inputs, result, *, source_refs, parameter_refs, use_refs,
          unit, event_hash=None, method_id=None):
    references(source_refs)
    references(parameter_refs)
    references(use_refs)
    if event_hash is not None:
        sha(event_hash, "EXACT_SHARED_EVENT_HASH_REQUIRED")
    return {"formula_id": formula_id, "formula_version": VERSION,
            "formula_source_refs": list(source_refs), "parameter_refs": list(parameter_refs),
            "use_refs": list(use_refs), "input_sha256": digest(inputs),
            "parameter_sha256": digest(parameter_refs), "use_sha256": digest(use_refs),
            "event_sha256": event_hash, "result_sha256": digest(result), "unit": unit,
            "method_id": method_id, "original_owner_acceptance_created": False,
            "scientific_ready": False, "Store_written": False,
            "mechanism_output_requires_owning_acceptance": True}


def unavailable(formula_id, reason, *, unit=None, event_hash=None):
    return {"formula_id": formula_id, "formula_version": VERSION, "status": "unavailable",
            "reason": reason, "value": None, "unit": unit, "event_sha256": event_hash,
            "scientific_ready": False, "owning_acceptance_created": False}
