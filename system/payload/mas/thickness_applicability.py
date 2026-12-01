"""Pure shared technical thickness gate over already-bound owner evidence.

The caller owns release/member/identity/hash and native-quantity validation.
``kind`` is an explicit owner semantic, never inferred from a number, an ENV
unit, a historical result, a source title or a price. This module does not open
locators, authenticate owners, calculate ENV/ECO, admit candidates or authorize
runtime/search. Reference thickness alone grants no applicability range.

Each domain accepts kind, unit='m', source_refs and, as relevant, fixed_m_lexeme,
minimum_m_lexeme/maximum_m_lexeme or reference_m_lexeme. A source_ref preserves
{file:{path,bytes,sha256},json_pointer}. Installed cost additionally requires
price_rule with kind='use_original_quote', or an explicit 'owner_declared_model'
with model_id/model_version and its source_refs. No price model runs here.
"""
from __future__ import annotations

import copy
import math
import re
from collections.abc import Mapping
from decimal import Decimal


SCHEMA_VERSION = "mas-thickness-applicability/0.1-source"
COMPARISON_PROFILE = "source_bound_with_at_most_two_binary64_ULPs_for_unit_conversion_only"
_NUMBER = re.compile(r"-?(?:0|[1-9][0-9]*)(?:\.[0-9]+)?(?:[eE][+-]?[0-9]+)?\Z")
_SHA = re.compile(r"[0-9a-f]{64}\Z")
_KINDS = {"fixed", "range", "not_thickness_limited", "reference_only", "unknown"}
_CODES = {
    "material_specification": ("MATERIAL_THICKNESS_SPECIFICATION_MISMATCH", "MATERIAL_THICKNESS_SPECIFICATION_EVIDENCE_MISSING"),
    "environmental": ("ENVIRONMENTAL_THICKNESS_APPLICABILITY_MISMATCH", "ENVIRONMENTAL_THICKNESS_APPLICABILITY_EVIDENCE_MISSING"),
    "installed_cost": ("INSTALLED_COST_THICKNESS_MISMATCH", "INSTALLED_COST_THICKNESS_EVIDENCE_MISSING"),
}
_REQUIRED = {
    "material_specification": "Owner-declared product/application thickness semantics: fixed, evidenced range, or explicitly not thickness limited, bound to the selected material identity.",
    "environmental": "Independent owner-declared ENV applicability to the current material/quantity and thickness; a reference thickness or m3 unit alone is insufficient.",
    "installed_cost": "An exact installed-service quote applicable to this thickness, or an explicitly owner-declared pricing model with evidenced applicability; no default scaling or interpolation.",
}


def _positive(value):
    if not isinstance(value, str) or _NUMBER.fullmatch(value) is None:
        return None
    try:
        number = float(value)
    except (ValueError, OverflowError):
        return None
    return number if math.isfinite(number) and number > 0 else None


def _refs(value):
    if not isinstance(value, list) or not value:
        return None
    for reference in value:
        if not isinstance(reference, Mapping) or not isinstance(reference.get("file"), Mapping):
            return None
        file = reference["file"]
        if (not isinstance(file.get("path"), str) or not file["path"].strip()
                or type(file.get("bytes")) is not int or file["bytes"] <= 0
                or not isinstance(file.get("sha256"), str) or _SHA.fullmatch(file["sha256"]) is None
                or not isinstance(reference.get("json_pointer"), str)
                or (reference["json_pointer"] and not reference["json_pointer"].startswith("/"))):
            return None
    return copy.deepcopy(value)


def _price_rule(value):
    if not isinstance(value, Mapping):
        return None
    refs = _refs(value.get("source_refs"))
    if refs is None:
        return None
    kind = value.get("kind")
    if kind == "use_original_quote":
        return {"kind": kind, "source_refs": refs}
    if kind == "owner_declared_model" and all(isinstance(value.get(key), str) and value[key].strip()
                                             for key in ("model_id", "model_version")):
        return {"kind": kind, "model_id": value["model_id"], "model_version": value["model_version"], "source_refs": refs}
    return None


def compare_binary64_conversion_bounds(current, minimum, maximum):
    """Compare values already in the same unit, allowing conversion noise only."""
    lower_noise = None if minimum is None else 2 * math.ulp(minimum)
    upper_noise = None if maximum is None else 2 * math.ulp(maximum)
    matched = (math.isfinite(current)
        and (minimum is None or minimum - lower_noise <= current)
        and (maximum is None or current <= maximum + upper_noise))
    return matched, lower_noise, upper_noise


def compare_source_thickness_bounds(current, minimum, maximum):
    """Existing binary64 unit-conversion rule, without a design tolerance."""
    return compare_binary64_conversion_bounds(current, minimum, maximum)


def _domain(name, value, current):
    evidence = value if isinstance(value, Mapping) else {}
    supplied_kind = evidence.get("kind")
    kind = supplied_kind if isinstance(supplied_kind, str) and supplied_kind in _KINDS else "unknown"
    refs = _refs(evidence.get("source_refs"))
    result = {"status": "evidence_missing", "kind": kind, "applicable": False, "reason_codes": [],
        "fixed_m_lexeme": None, "minimum_m_lexeme": None, "maximum_m_lexeme": None,
        "reference_m_lexeme": None, "source_refs": refs or [], "comparison": None,
        "basis": evidence.get("basis") if isinstance(evidence.get("basis"), str) else None,
        "condition_scope": evidence.get("condition_scope") if isinstance(evidence.get("condition_scope"), str) else None,
        "evidence_reason": evidence.get("reason") if isinstance(evidence.get("reason"), str) else None}
    lower = upper = None
    if kind in {"reference_only", "unknown"} and _positive(evidence.get("reference_m_lexeme")) is not None:
        result["reference_m_lexeme"] = evidence["reference_m_lexeme"]
    if kind == "fixed" and _positive(evidence.get("fixed_m_lexeme")) is not None:
        lower = upper = evidence["fixed_m_lexeme"]
        result["fixed_m_lexeme"] = lower
    if kind == "range":
        minimum, maximum = evidence.get("minimum_m_lexeme"), evidence.get("maximum_m_lexeme")
        if _positive(minimum) is not None and _positive(maximum) is not None and Decimal(minimum) <= Decimal(maximum):
            lower, upper = minimum, maximum
            result.update(minimum_m_lexeme=lower, maximum_m_lexeme=upper)
    valid = (refs is not None and evidence.get("unit") == "m"
             and (kind == "not_thickness_limited" or lower is not None))
    if not valid:
        result["reason_codes"] = [_CODES[name][1]]
    elif current is None:
        result["reason_codes"] = ["NATIVE_MATERIAL_THICKNESS_EVIDENCE_MISSING"]
    else:
        matched = True
        if lower is not None:
            minimum, maximum = float(lower), float(upper)
            # Exact existing owner.py rule: binary64 conversion noise only.
            matched, lower_noise, upper_noise = compare_source_thickness_bounds(current, minimum, maximum)
            result["comparison"] = {"profile": COMPARISON_PROFILE,
                "lower_conversion_tolerance_m_lexeme": repr(lower_noise),
                "upper_conversion_tolerance_m_lexeme": repr(upper_noise),
                "nominal_design_tolerance_added": False}
        mismatch_code = _CODES[name][0]
        if name == "environmental" and result["basis"] == "reviewed_application" and result["condition_scope"] == "source_condition":
            mismatch_code = "ENV_SOURCE_APPLICATION_THICKNESS_MISMATCH"
        result.update(status="applicable" if matched else "mismatch", applicable=matched,
                      reason_codes=[] if matched else [mismatch_code])
    if current is None and "NATIVE_MATERIAL_THICKNESS_EVIDENCE_MISSING" not in result["reason_codes"]:
        result["reason_codes"].append("NATIVE_MATERIAL_THICKNESS_EVIDENCE_MISSING")
    if name == "installed_cost":
        result["price_rule"] = _price_rule(evidence.get("price_rule"))
        if result["status"] == "applicable" and result["price_rule"] is None:
            result.update(status="evidence_missing", applicable=False,
                          reason_codes=["INSTALLED_COST_PRICING_MODEL_EVIDENCE_MISSING"])
    return result


def evaluate_thickness_applicability(*, current_thickness_m_lexeme: str,
        material_specification: Mapping | None, environmental_applicability: Mapping | None,
        installed_cost_applicability: Mapping | None) -> dict:
    """Return necessary technical conditions, with independent domain results.

    An explicit product mismatch blocks uses of that selected product. Unknown
    product semantics do not erase separately supported ENV or installed cost,
    but cannot close a joint or optimization claim. Explicit failure takes
    precedence over unknown in the technical constraint report. No new human
    signature is requested, and this is not a building/project compliance result.
    """
    current = _positive(current_thickness_m_lexeme)
    domains = {name: _domain(name, value, current) for name, value in (
        ("material_specification", material_specification), ("environmental", environmental_applicability),
        ("installed_cost", installed_cost_applicability))}
    mismatches = [name for name, result in domains.items() if result["status"] == "mismatch"]
    missing = [name for name, result in domains.items() if result["status"] == "evidence_missing"]
    reasons = list(dict.fromkeys(code for result in domains.values() for code in result["reason_codes"]))
    joint = all(result["applicable"] for result in domains.values())
    product_matches = domains["material_specification"]["status"] != "mismatch"
    checks = [{"domain": name, "status": "fail" if result["status"] == "mismatch" else
               "pass" if result["applicable"] else "unknown", "reason_codes": list(result["reason_codes"]),
               "source_refs": copy.deepcopy(result["source_refs"])} for name, result in domains.items()]
    requests = [{"domain": name, "reason_code": code, "required_input": _REQUIRED[name]}
                for name in missing for code in domains[name]["reason_codes"]]
    return {"schema_version": SCHEMA_VERSION,
        "current_thickness": {"value_lexeme": current_thickness_m_lexeme if isinstance(current_thickness_m_lexeme, str) else None,
                              "unit": "m"}, **domains,
        "eligibility": {"independent_env_eligible": domains["environmental"]["applicable"] and product_matches,
            "installed_cost_eligible": domains["installed_cost"]["applicable"] and product_matches,
            "joint_env_eco_eligible": joint, "optimization_thickness_eligible": joint},
        "constraint_decision": {"status": "fail" if mismatches else "unknown" if missing else "pass",
            "blocking": bool(mismatches), "reason_codes": reasons, "checks": checks,
            "scope": "technical_source_thickness_binding_only", "project_compliance_assessed": False},
        "data_quality": {"status": "incomplete" if missing else "complete",
            "reason_codes": list(dict.fromkeys(code for name in missing for code in domains[name]["reason_codes"])),
            "evidence_requests": requests,
            "risks": [{"domain": name, "reason_code": domains[name]["reason_codes"][0],
                       "scope": "explicit_source_thickness_mismatch"} for name in mismatches],
            "constraint_status_created_by_data_quality": False},
        "qualification_granted": False,
        "claim_ceiling": "thickness_necessary_conditions_only_no_calculation_admission_or_runtime_authorization",
        "effects": {"ENV_calculated": False, "ECO_calculated": False, "price_scaling_applied": False,
            "price_interpolation_applied": False, "Store_constructed": False, "LLM_calls": 0, "Agent_calls": 0}}
