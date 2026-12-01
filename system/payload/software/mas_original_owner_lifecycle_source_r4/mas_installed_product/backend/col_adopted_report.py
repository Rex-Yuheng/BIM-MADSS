"""Exact R2 display decoder. Injected bytes only; no IO, adoption or calculation."""
import copy
import hashlib
import json
import re
from decimal import Decimal

from ..core.area_fixed_spec import need

SCHEMA = "col-material-adopted-decision-projection/1.0-candidate"
REPORT_SIZE = 30198
REPORT_SHA = "71307946bd91afbcc8dae59471e33dc4f6eade11f3a93fc522248dd4f411c8e4"



def _resource_unavailable(error, subject):
    refusal = ValueError("RESOURCE_UNAVAILABLE")
    refusal.code = "RESOURCE_UNAVAILABLE"
    refusal.subject = subject
    refusal.original_error = error
    return refusal


def _integer_conversion_unavailable(error):
    message = str(error)
    return (type(error) is ValueError and message.startswith("Exceeds the limit (")
            and "for integer string conversion" in message)


def _validate_member_inputs(members):
    try:
        need(type(members) is dict and all(type(body) is bytes for body in members.values()),
             "R2_MEMBER_LIMIT")
        return members
    except (MemoryError, RecursionError, OSError) as error:
        raise _resource_unavailable(error, "col_adopted_report._validate_member_inputs") from error
    except ValueError as error:
        if not _integer_conversion_unavailable(error):
            raise
        raise _resource_unavailable(error, "col_adopted_report._validate_member_inputs") from error


def decimal_text(value):
    try:
        need(type(value) is str and
             re.fullmatch(r"-?(0|[1-9][0-9]*)(\.[0-9]+)?", value) is not None,
             "R2_DECIMAL_TEXT")
        return Decimal(value)
    except (MemoryError, RecursionError, OSError) as error:
        raise _resource_unavailable(error, "col_adopted_report.decimal_text") from error
    except ValueError as error:
        if not _integer_conversion_unavailable(error):
            raise
        raise _resource_unavailable(error, "col_adopted_report.decimal_text") from error


def pointer(document, path):
    need(type(path) is str and path.startswith("/"), "R2_FIELD_POINTER")
    for encoded in path[1:].split("/"):
        need(re.search(r"~(?![01])", encoded) is None, "R2_FIELD_POINTER_ESCAPE")
        key = encoded.replace("~1", "/").replace("~0", "~")
        if type(document) is list:
            need(re.fullmatch(r"0|[1-9][0-9]*", key) is not None and
                 int(key) < len(document), "R2_FIELD_INDEX")
            document = document[int(key)]
        else:
            need(type(document) is dict and key in document, "R2_FIELD_MISSING")
            document = document[key]
    return document


def source_decimal(value):
    try:
        # JSON decimal tokens are parsed directly as Decimal, never through float.
        if type(value) is Decimal:
            need(value.is_finite(), "R2_SOURCE_NUMBER")
            return value
        if type(value) is int:
            return Decimal(value)
        return decimal_text(value)
    except (MemoryError, RecursionError, OSError) as error:
        raise _resource_unavailable(error, "col_adopted_report.source_decimal") from error
    except ValueError as error:
        if not _integer_conversion_unavailable(error):
            raise
        raise _resource_unavailable(error, "col_adopted_report.source_decimal") from error


def decode_report(raw, members):
    """Members keyed by exact owner descriptor path; paths are never opened.

    A pinned report cannot qualify its source by assertion: each consumed
    member and pointer is checked. No old discriminator or fallback accepted.
    Remaining owner claims remain claims, not independent scientific review.
    """
    try:
        need(type(raw) is bytes and len(raw) == REPORT_SIZE and
             hashlib.sha256(raw).hexdigest() == REPORT_SHA, "R2_REPORT_IDENTITY")
        report = json.loads(raw.decode("utf-8"))
        need(report["schema_version"] == SCHEMA, "R2_SCHEMA")
        contract = report["decoder_contract"]
        need(set(report) == set(contract["required_top_level_keys"]), "R2_FIELDS")
        _validate_member_inputs(members)
        used = {}

        def bound(pin, *, parse=True):
            path = pin["path"]
            need(path in members, "R2_MEMBER_MISSING")
            body = members[path]
            need(len(body) == pin["bytes"] and hashlib.sha256(body).hexdigest() == pin["sha256"],
                 "R2_MEMBER_DRIFT")
            identity = {k: pin[k] for k in ("path", "bytes", "sha256")}
            need(path not in used or used[path] == identity, "R2_CONFLICTING_PIN")
            used[path] = identity
            return json.loads(body.decode("utf-8"), parse_float=Decimal) if parse else body

        def field(binding, key="pointer"):
            return pointer(bound(binding["source"]), binding[key])

        original = bound(report["original_decision"])
        bound(original["review_entry"])
        bound(original["presentation"], parse=False)
        bound(report["report"], parse=False)
        need(report["report_choice"] == "R2" and
             all(report[k] is False for k in
                 ("Path_B_complete", "release_ready", "runtime_eligible", "current_activation")),
             "R2_PROMOTION")
        need(report["EP"]["in_adopted_interface"] is False and
             report["EP"]["calculation_input"] is False, "R2_EP_SCOPE")
        need([m["material"] for m in report["materials"]] == ["MW", "XPS", "EPS"] and
             [d["id"] for d in report["decisions"]] == contract["required_decisions"] and
             all(d["decision"] == "ACCEPT_WITH_DECLARED_PROXY_AND_SCOPE"
                 for d in report["decisions"]), "R2_DECISIONS")
        rows = []
        for m in report["materials"]:
            bound(m["source_record"])
            bindings = m["field_bindings"]
            observed = {k: field(bindings[k]) for k in ("tax", "time", "density")}
            for name in ("Von", "Mittel", "Bis"):
                value = field(bindings["cost"][name])
                need(source_decimal(value) == decimal_text(m["cost"][name]), "R2_COST_CONFLICT")
            need("EP" not in m["cost"] and m["cost"]["unit"] == "EUR/m2" and
                 m["cost"]["currency"] == "EUR", "R2_COST_SCOPE")
            density = decimal_text(m["density_adopted"])
            need(density > 0 and source_decimal(observed["density"]) == density and
                 m["density_is_measured_product_fact"] is False, "R2_DENSITY_CONFLICT")
            observed["density_range"] = None
            if bindings["density"]["range_pointer"] is not None:
                original_range = field(bindings["density"], "range_pointer")
                need(type(original_range) is dict and
                     {k: original_range.get(k) for k in ("lower", "upper", "unit")} ==
                     m["density_original"], "R2_DENSITY_RANGE_CONFLICT")
                need(decimal_text(original_range["lower"]) <= density <=
                     decimal_text(original_range["upper"]), "R2_DENSITY_OUTSIDE_RANGE")
                observed["density_range"] = original_range
            # Keep owner-declared original missingness separate from raw source
            # representation (e.g. a typed NOT_VISIBLE object). No default replaces it.
            if m["material"] == "MW":
                need(observed["tax"] == "net excluding MwSt" and
                     observed["time"] == "SIRADOS Neubau LIVE 07/26", "R2_EXPLICIT_SOURCE_CONFLICT")
            else:
                need(observed["tax"] == {"state": "unknown", "value": None,
                                          "reason_code": "NOT_VISIBLE"} and
                     observed["time"] == "2026-07", "R2_DEFAULT_SOURCE_CONFLICT")
            env = m["environment_binding"]
            need(m["H2_modules_accepted"] == ["A1-A3"] and
                 m["C3_C4_scenario_acceptance"] is False and
                 env["C3_C4_scenario_accepted"] is False and
                 env["D_only_native_not_netted"] is True, "R2_SCENARIO_PROMOTION")
            source_env = bound(env["source"])
            modules = {key: None if env[key] is None else pointer(source_env, env[key])
                       for key in ("A1_A3_pointer", "C3_pointer", "C4_pointer", "D_pointer")}
            areas = field(env["area_candidates"])
            rows.append({"material": m["material"], "source_observed": observed,
                         "user_adopted": copy.deepcopy(m), "source_modules": modules,
                         "area_candidates_not_calculated_here": areas})
        need(set(members) == set(used), "R2_EXTRA_MEMBER")
        return {"schema_version": "mas-col-r2-display/1.0-candidate", "report_sha256": REPORT_SHA,
                "rows": rows, "member_trace": list(used.values()),
                "decision_source": copy.deepcopy(report["decision_source"]),
                "report_choice_source": copy.deepcopy(report["report_choice_source"]),
                "owner_report_unmodified": copy.deepcopy(report),
                "independent_user_message_verification": False,
                "scope": "A1-A3 board and installed price separate; C3/C4 pending; D separate",
                "prepare_packet": None, "runtime_eligible": False, "calculation_allowed": False}
    except (MemoryError, RecursionError, OSError) as error:
        raise _resource_unavailable(error, "col_adopted_report.decode_report") from error
    except ValueError as error:
        if not _integer_conversion_unavailable(error):
            raise
        raise _resource_unavailable(error, "col_adopted_report.decode_report") from error


