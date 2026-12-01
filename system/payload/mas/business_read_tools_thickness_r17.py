"""Registered Python reads and an explicit qualified ECO calculation seam.

This module never imports a Store, owner constructor, ENV evaluator or Host API.
Reading /status.json consumes an already published observation; it does not call
the original report method again. Frozen report admissions retain their original
epoch. Current read acceptance is copied separately from the published owner.
"""
from __future__ import annotations

import copy
import hashlib
import json
import os
from pathlib import Path
import stat
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener


RUNTIME_RELATIVE = ".bounded/mas_product_integrated_closure_r1/product_runtime_r1"
DEFAULT_STATUS_URL = "http://127.0.0.1:44909/status.json"
BASE_PROJECTION_SHA256 = "498bd03cda19519fd9a513032c5c291b407ac93785e1daab9d107ad0dc3c994d"
NUMERIC_PROJECTION_SHA256 = "d881b20341d3631f021b035eb70b0ada7c9fcd4a1dfa92e2d1f92172c893f7a1"
CURRENT_STATE_ID = "state-sha256:991482a20c419dab5ec7e4c74a07d1812366431b9b502dda201784729797f938"
ORIGINAL_SNAPSHOT_SHA256 = "989054cde8ee9f70b83bd163d2f28a000b04ffe616be421605f49dd3ee7d72ce"
ROLES = ("CORE", "EXTF", "INSL", "INTF")
READ_FALSE_FLAGS = ("ENV_called", "preparation_created", "job_created", "result_sealed")
REFERENCE_FIELDS = frozenset(("preparation_id", "input_sha256", "result_id", "result_sha256", "ENV_result_sha256", "mode_id"))
CANDIDATE_RANGE_DESCRIPTOR = {
    "relative_path": RUNTIME_RELATIVE + "/mas/env_candidate_ranges_r1/actual-owner-candidate-ranges-r7.json",
    "bytes": 397999,
    "sha256": "ca938866261e830c4738dfd0b1eb8d87f244ac04c5b1388c25b85191f427c83f",
}
NO_NEW_EFFECTS = {
    "Store_constructor_calls": 0, "ENV_called": False, "Store_written": False,
    "Host_called": False, "Start_B_started": False, "result_sealed": False,
    "formal_search_enabled": False, "LLM_called": False,
    "original_owner_method_called": False, "current_snapshot_rebinding": False,
}
TOOL_RESPONSIBILITIES = {
    "read_current_wall_capture": "bim_agent",
    "read_accepted_owner_reports": "environmental_performance_screening_agent",
    "verify_shared_display": "bim_agent",
    "diagnose_business_quality": "data_quality_uncertainty_agent",
    "build_display_references": "mcdm_explanation_agent",
    "prepare_eco_project_inputs": "economic_performance_screening_agent",
    "execute_eco_project": "economic_performance_screening_agent",
    "assess_material_thickness_applicability": "constraint_agent",
}


def business_effects_valid(tool, effects):
    """Allow truthful ECO math while retaining every non-ECO effect boundary."""
    if type(effects) is not dict:
        return False
    expected = dict(NO_NEW_EFFECTS)
    if tool == "execute_eco_project":
        if type(effects.get("ECO_called")) is not bool or type(effects.get("original_owner_method_called")) is not bool:
            return False
        expected["ECO_called"] = effects["ECO_called"]
        expected["original_owner_method_called"] = effects["original_owner_method_called"]
    return effects == expected


def _descriptor(relative_path, size, digest):
    return {"relative_path": relative_path, "bytes": size, "sha256": digest}


_EXTF_OUTPUT = RUNTIME_RELATIVE + "/extf45_consumer/owner_execution_candidate/actual_readbacks_r1/"
INPUT_DESCRIPTORS = {
    "capture": _descriptor(RUNTIME_RELATIVE + "/dynamo/Current_Wall_Native_Capture_R1.json", 14996,
        "a27c6130634ba4b2b2d94551ca0eedc69d0decfa6e510483c12ba6cd2e85c4f8"),
    "display_packet": _descriptor(RUNTIME_RELATIVE + "/dynamo/numeric_heatmap_paper_palette_r1/numeric-packet-paper_final_r1.json", 462901,
        "f3107fa96dd4254c1926a8949312afc47503a410719ca0838315ec509da3def3"),
    "CORE": {
        "result": _descriptor(".bounded/fw_core_owner_execution_r1/actual_execution_readback_r2/original_result_blob.json", 274776,
            "1927e54e8b6f0f31189b3217dd5a3c9039e4095ab492bdf1c132cad5e1cdd1b3"),
        "path_a": _descriptor(".bounded/fw_g23_retained_result_refresh_r1/CORE/actual_original_readback_r1/path_a_readback.json", 280522,
            "6e6b91e8d6d044d041423ce7e6f6b62892a4493c302f185774c3b74e42327aaa"),
        "path_b": _descriptor(".bounded/fw_g23_retained_result_refresh_r1/CORE/actual_original_readback_r1/path_b_readback.json", 280522,
            "9051b069c065b6d2fd7bc2dc614a7b39ba1d096f72424bda26656e8be1a077c9"),
    },
    "EXTF": {
        "result": _descriptor(_EXTF_OUTPUT + "459bc0b1256ecd16a0b52595f19e3e75a30d2afeb2bd9fb89ffd0cfc9dcb13a2.json", 308160,
            "459bc0b1256ecd16a0b52595f19e3e75a30d2afeb2bd9fb89ffd0cfc9dcb13a2"),
        "path_a": _descriptor(_EXTF_OUTPUT + "5592f25a0a0cc0e9c886508bafb40a05d282fa5ea87c91ccb93ff4a9731ca331.json", 648002,
            "5592f25a0a0cc0e9c886508bafb40a05d282fa5ea87c91ccb93ff4a9731ca331"),
        "path_b": _descriptor(_EXTF_OUTPUT + "f005df5b7d37d4d13929d5b7ac0ca1db3eb2eb50a0d4371eeaaca79be061aaa9.json", 648002,
            "f005df5b7d37d4d13929d5b7ac0ca1db3eb2eb50a0d4371eeaaca79be061aaa9"),
    },
    "INSL": {
        "result": _descriptor(".bounded/fw_insl_owner_execution_r1/actual_execution_readback_r1/original_result_blob.json", 321288,
            "0481cd45ce1ef526c54b7a61108d973d3732f028334eb02ffc68806edddfaad0"),
        "path_a": _descriptor(".bounded/fw_g23_retained_result_refresh_r1/INSL/actual_original_readback_r1/path_a_readback.json", 326876,
            "29da7c72838b63ff8eec4b3466af95befec1c092775c3b2cd4e3cb2574d7b077"),
        "path_b": _descriptor(".bounded/fw_g23_retained_result_refresh_r1/INSL/actual_original_readback_r1/path_b_readback.json", 326876,
            "0e8ebf7fcc82ecf0eabc5975d9cbceeea66c6f5e6120960d4ff013439be3a06e"),
    },
    "INTF": {
        "result": _descriptor(".bounded/fw_intf_owner_execution_r1/actual_execution_readback_r1/original_result_blob.json", 303720,
            "08b34e0b0026cc3d263825ea94769b828d3d6da245c448e13bf5957c237cdab0"),
        "path_a": _descriptor(".bounded/fw_intf_owner_execution_r1/actual_execution_readback_r1/path_a_readback.json", 310023,
            "886091a61be12742571b686373917f4f262a883899726cc3f3872840cba35ca9"),
        "path_b": _descriptor(".bounded/fw_intf_owner_execution_r1/actual_execution_readback_r1/path_b_readback.json", 310023,
            "71b6e7ba0585dc31d8803ddfdbab4cd164064860f177d62f228a5dcf814b93cf"),
    },
}


class BusinessReadUnavailable(ValueError):
    def __init__(self, code):
        self.code = code
        super().__init__(code)


class _NumberLexeme(str):
    """Original JSON numeric token, never a binary64 parse/serialize round trip."""


def _need(condition, code):
    if not condition:
        raise BusinessReadUnavailable(code)


def _sha(raw):
    return hashlib.sha256(raw).hexdigest()


def _json(raw):
    def pairs(items):
        value = {}
        for key, item in items:
            _need(key not in value, "BUSINESS_JSON_DUPLICATE_KEY")
            value[key] = item
        return value

    def nonfinite(_):
        raise BusinessReadUnavailable("BUSINESS_JSON_NONFINITE")

    return json.loads(raw.decode("utf-8", errors="strict"), object_pairs_hook=pairs,
                      parse_float=_NumberLexeme, parse_constant=nonfinite)


def _read_pinned(workspace, descriptor):
    """Read one internally selected exact DATA file, retaining its descriptor."""
    root = Path(os.path.abspath(workspace))
    relative = Path(descriptor["relative_path"])
    _need(not relative.is_absolute() and ".." not in relative.parts, "BUSINESS_FIXED_INPUT_PATH")
    path = root / relative
    _need(not any(p.is_symlink() or p.is_junction() for p in (path, *path.parents)),
          "BUSINESS_INPUT_REPARSE_REFUSED")
    # Windows fstat and path.stat can expose different ctime values for the
    # same file. Compare each ctime within its own API, as well as the shared
    # device/inode/link/size/mtime identity across the retained handle and path.
    signature = lambda s: (s.st_dev, s.st_ino, s.st_nlink, s.st_size, s.st_mtime_ns)
    path_before = path.stat()
    with path.open("rb") as stream:
        held = os.fstat(stream.fileno())
        _need(stat.S_ISREG(held.st_mode) and held.st_nlink == 1, "BUSINESS_INPUT_SINGLE_LINK_FILE_REQUIRED")
        raw = stream.read()
        _need(len(raw) == descriptor["bytes"] and _sha(raw) == descriptor["sha256"],
              "BUSINESS_INPUT_RAW_PIN_MISMATCH")
        held_after, path_after = os.fstat(stream.fileno()), path.stat()
        _need(signature(held) == signature(held_after) == signature(path_before) == signature(path_after)
              and held.st_ctime_ns == held_after.st_ctime_ns
              and path_before.st_ctime_ns == path_after.st_ctime_ns,
              "BUSINESS_INPUT_CUSTODY_CHANGED")
        return raw


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise BusinessReadUnavailable("BUSINESS_READ_REDIRECT_REFUSED")


def _loopback_origin(url, *, status=False):
    _need(type(url) is str, "BUSINESS_LOOPBACK_URL_REQUIRED")
    parsed = urlsplit(url)
    _need(parsed.scheme == "http" and parsed.hostname == "127.0.0.1" and
          parsed.username is None and parsed.password is None and parsed.port is not None and
          1 <= parsed.port <= 65535 and not parsed.query and not parsed.fragment and
          parsed.path in (("/status.json",) if status else ("", "/")),
          "BUSINESS_EXACT_LOOPBACK_URL_REQUIRED")
    return "http://127.0.0.1:" + str(parsed.port)


def _http_get(url):
    """Standard-library GET; no proxies, redirects, credentials or side effects."""
    request = Request(url, method="GET", headers={"Accept": "application/json", "Cache-Control": "no-store"})
    try:
        with build_opener(ProxyHandler({}), _NoRedirect()).open(request, timeout=5.0) as response:
            _need(response.status == 200 and response.headers.get_content_type() == "application/json",
                  "BUSINESS_JSON_ENDPOINT_REQUIRED")
            # The finite largest accepted input is the 648002-byte public report.
            raw = response.read(2_000_001)
            _need(len(raw) <= 2_000_000, "BUSINESS_READ_RESPONSE_TOO_LARGE")
            return raw
    except HTTPError as error:
        raise BusinessReadUnavailable("BUSINESS_READ_HTTP_" + str(error.code)) from error
    except (URLError, TimeoutError, OSError) as error:
        raise BusinessReadUnavailable("BUSINESS_READ_TRANSPORT_UNAVAILABLE") from error


def _attempt(tool, operation, *, effects=None):
    result = {"tool": tool, "responsibility_id": TOOL_RESPONSIBILITIES[tool],
              "effects": dict(NO_NEW_EFFECTS) if effects is None else effects}
    if tool == "verify_shared_display":
        result["implementation_component_id"] = "bim_lca_hotspot_feedback_adapter"
    try:
        return {**result, "status": "ok", "output": operation()}
    except Exception as error:
        return {**result, "status": "unavailable", "reason": getattr(error, "code", str(error)),
                "exception_type": type(error).__name__, "blocking_scope": tool,
                "continuation_policy": "continue_independent_requested_tools"}


def assess_material_thickness_applicability(*, current_thickness_m_lexeme,
        material_specification, environmental_applicability, installed_cost_applicability):
    """Technical source binding only; reuse the same direct Path A gate.

    A fixed reviewed selected application is not a manufacturer-wide catalogue
    restriction. Owner-normalized source conditions and quote scope stay separate.
    The caller supplies already-bound evidence; this tool grants no qualification.
    """
    from thickness_applicability import evaluate_thickness_applicability
    return _attempt("assess_material_thickness_applicability", lambda: evaluate_thickness_applicability(
        current_thickness_m_lexeme=current_thickness_m_lexeme,
        material_specification=material_specification, environmental_applicability=environmental_applicability,
        installed_cost_applicability=installed_cost_applicability))


def _output(result, tool):
    _need(type(result) is dict and result.get("tool") == tool and result.get("status") == "ok",
          "BUSINESS_DEPENDENCY_UNAVAILABLE:" + tool)
    _need(business_effects_valid(tool, result.get("effects")) and type(result.get("output")) is dict,
          "BUSINESS_DEPENDENCY_EFFECT_BOUNDARY")
    return result["output"]


def read_current_wall_capture(*, workspace: Path) -> dict:
    """BIM responsibility: read the exact existing capture; no new Revit read."""
    def read():
        descriptor = INPUT_DESCRIPTORS["capture"]
        capture = _json(_read_pinned(workspace, descriptor))
        _need(capture.get("schema_version") == "mas-current-wall-readonly-observation/1.0-source" and
              capture.get("status") == "OBSERVED_NOT_ADMITTED", "BUSINESS_CURRENT_CAPTURE_SCHEMA")
        effects = capture.get("effects", {})
        _need(all(effects.get(key) is False for key in ("ENV_called", "RVT_saved", "StartB_called",
              "Store_called", "old_result_rebound", "scientific_authorization_created")) and
              type(effects.get("model_writes")) is int and effects["model_writes"] == 0,
              "BUSINESS_CAPTURE_EFFECT_BOUNDARY")
        _need(capture.get("snapshot_identity", {}).get("full_model_snapshot") is False,
              "BUSINESS_CAPTURE_IS_NOT_FULL_MODEL_SNAPSHOT")
        return {"capture_pin": copy.deepcopy(descriptor), "capture": capture,
                "scope": "fixed_previously_observed_wall_not_live_model_poll",
                "scientific_admission_created": False, "complete_current_wall_result": False}
    return _attempt("read_current_wall_capture", read)


def _status(status_url):
    _loopback_origin(status_url, status=True)
    raw = _http_get(status_url)
    value = _json(raw)
    _need(value.get("schema_version") == "mas-owner-live-status/1.0" and value.get("diagnostic_only") is True
          and value.get("state") == "observed" and type(value.get("session_id")) is str
          and type(value.get("revision")) is int, "BUSINESS_PUBLISHED_OWNER_STATUS_REQUIRED")
    _need(all(value.get(key) is False for key in ("formal_search_enabled", "request_triggers_owner_read",
          "scientific_execution")), "BUSINESS_STATUS_EFFECT_BOUNDARY")
    owner = value.get("observation", {}).get("owner_read", {})
    source_selection = owner.get("source_selection")
    _need(owner.get("status") == "ok" and source_selection in
          ("extf45-owner-successor", "four-candidate-owner-successor")
          and owner.get("owner_class") == "mas_installed_product.backend.application.Store"
          and owner.get("entry_class") == "mas_installed_product.local_entry.LocalProjectBaselineEntry"
          and owner.get("project_scope_raw_sha256") == "be9031a7b2df3446b88e080993ab8888b9c8dae2c6537f4bf4f5a16d93073fe6",
          "BUSINESS_ORIGINAL_OWNER_OBSERVATION_REQUIRED")
    effects = owner.get("effects", {})
    # A normal read-only successor reuses the original eight A/B reports with
    # no Source61 start. Four remains the exact historical candidate-run count.
    allowed_starts = (1,) if source_selection == "extf45-owner-successor" else (0, 4)
    if source_selection == "four-candidate-owner-successor":
        prior_constructors = effects.get("prior_observed_Store_constructors")
        _need(effects.get("normal_lifecycle_successor") is True
              and type(prior_constructors) is int and prior_constructors >= 1
              and effects.get("original_four_results_recomputed") is False,
              "BUSINESS_SUCCESSOR_LIFECYCLE_OBSERVATION_REQUIRED")
    constructor_calls = effects.get("Store_constructor_calls")
    start_calls = effects.get("Source61_start_calls_by_driver")
    _need(effects.get("original_owner_active") is True
          and type(constructor_calls) is int and constructor_calls == 1
          and type(start_calls) is int and start_calls in allowed_starts and
          all(effects.get(key) is False for key in ("ENV_called", "Start_B_started", "Host_called")),
          "BUSINESS_OWNER_READ_OBSERVATION_BOUNDARY")
    rows = owner.get("reports")
    _need(type(rows) is list and len(rows) == 8, "BUSINESS_EIGHT_CURRENT_AB_REPORTS_REQUIRED")
    indexed = {}
    for row in rows:
        key = (row.get("role"), row.get("consuming_path"))
        _need(key[0] in ROLES and key[1] in ("path_a", "path_b") and key not in indexed,
              "BUSINESS_OWNER_REPORT_SET_INVALID")
        reference = row.get("reference", {})
        _need(type(reference) is dict and set(reference) == REFERENCE_FIELDS and reference.get("mode_id") == "material_mode"
              and reference.get("result_sha256") == INPUT_DESCRIPTORS[key[0]]["result"]["sha256"],
              "BUSINESS_OWNER_REFERENCE_MISMATCH")
        admission = row.get("read_admission", {})
        binding = admission.get("current_owner_acceptance", {}).get("current_binding", {})
        _need(row.get("status") == "ok" and admission.get("status") == "current_accepted"
              and binding.get("generation") == 28 and binding.get("state_id") == CURRENT_STATE_ID
              and row.get("original_result_bytes_equal") is True and row.get("unit") == "kgCO2eq"
              and type(row.get("value_lexeme")) is str
              and row.get("result_bytes") == INPUT_DESCRIPTORS[key[0]]["result"]["bytes"]
              and row.get("result_sha256") == reference["result_sha256"]
              and all(row.get(flag) is False for flag in READ_FALSE_FLAGS),
              "BUSINESS_CURRENT_REPORT_OBSERVATION_INVALID")
        indexed[key] = row
    return value, indexed, {"url": status_url, "bytes": len(raw), "sha256": _sha(raw),
                            "session_id": value["session_id"], "revision": value["revision"]}


def _result_object(result, reference):
    _need(result.get("sealed") is True and result.get("result_id") == reference["result_id"]
          and result.get("input_sha256") == reference["input_sha256"]
          and result.get("scope", {}).get("mode_id") == "material_mode", "BUSINESS_SEALED_RESULT_REFERENCE_JOIN")
    facts = result.get("facts", {})
    objects = facts.get("ENV_result", {}).get("objects")
    _need(facts.get("ENV_result_sha256") == reference["ENV_result_sha256"]
          and facts.get("whole_wall_sum") is False and type(objects) is list and len(objects) == 1,
          "BUSINESS_ORIGINAL_SINGLE_MATERIAL_SCOPE")
    obj = objects[0]
    _need(obj.get("identity", {}).get("record_grain") == "per_instance_wall_material_aggregate"
          and obj.get("module_D", {}).get("included_in_cumulative") is False,
          "BUSINESS_ORIGINAL_GRAIN_AND_D_BOUNDARY")
    return obj


def _lexeme(number):
    _need(isinstance(number, (str, int)) and not isinstance(number, bool), "BUSINESS_ORIGINAL_NUMERIC_LEXEME_REQUIRED")
    return str(number)


def read_accepted_owner_reports(*, workspace: Path, status_url=DEFAULT_STATUS_URL) -> dict:
    """ENV responsibility: consume eight published reads and their frozen originals."""
    def read():
        before, current, before_pin = _status(status_url)
        reports, results = [], []
        for role in ROLES:
            descriptor = INPUT_DESCRIPTORS[role]
            raw = _read_pinned(workspace, descriptor["result"])
            result = _json(raw)
            a, b = (current[(role, path)] for path in ("path_a", "path_b"))
            _need(a["reference"] == b["reference"] and a["value_lexeme"] == b["value_lexeme"]
                  and a["read_admission"] == b["read_admission"], "BUSINESS_CURRENT_AB_REFERENCE_JOIN")
            obj = _result_object(result, a["reference"])
            cumulative = obj.get("cumulative_excluding_D", {})
            _need(cumulative.get("status") == "available" and cumulative.get("unit") == "kgCO2eq"
                  and _lexeme(cumulative.get("value")) == a["value_lexeme"], "BUSINESS_ORIGINAL_VALUE_LEXEME_JOIN")
            result_row = {"role": role, "reference": copy.deepcopy(a["reference"]),
                "value_lexeme": a["value_lexeme"], "unit": "kgCO2eq", "original_result": copy.deepcopy(descriptor["result"]),
                "scope": copy.deepcopy(result["scope"]), "native_identity": copy.deepcopy(obj["identity"]),
                "input_context": copy.deepcopy(obj["input_context"]), "module_scope": copy.deepcopy(obj["included_modules"]),
                "module_D": copy.deepcopy(obj["module_D"]), "quantity_basis": copy.deepcopy(obj["quantity_basis"]),
                "whole_wall_sum": False, "complete_current_wall_result": False}
            results.append(result_row)
            for path in ("path_a", "path_b"):
                frozen = _json(_read_pinned(workspace, descriptor[path]))
                published = current[(role, path)]
                ledger = frozen.get("original_readback_ledger", {})
                _need(frozen.get("reference") == published["reference"] and frozen.get("consuming_path") == path
                      and all(frozen.get(flag) is False for flag in READ_FALSE_FLAGS)
                      and ledger.get("original_parent_raw_pin", {}).get("sha256") == descriptor["result"]["sha256"]
                      and ledger["original_parent_raw_pin"].get("bytes") == len(raw)
                      and ledger.get("scope5") == result["scope"], "BUSINESS_FROZEN_REPORT_ORIGINAL_JOIN")
                embedded = frozen.get("original_result_raw")
                if embedded is not None:
                    _need(type(embedded) is str and embedded.encode("utf-8") == raw,
                          "BUSINESS_EMBEDDED_ORIGINAL_BYTES_MISMATCH")
                _need(frozen.get("carrier", {}).get("result", {}).get("facts", {}).get("ENV_result_sha256")
                      == published["reference"]["ENV_result_sha256"], "BUSINESS_FROZEN_CARRIER_ENV_REFERENCE_JOIN")
                reports.append({**copy.deepcopy(result_row), "consuming_path": path,
                    "original_report": copy.deepcopy(descriptor[path]),
                    "original_readback_ledger": ledger,
                    "frozen_read_admission": frozen["read_admission"],
                    "published_current_read_admission": copy.deepcopy(published["read_admission"]),
                    "published_owner_report": copy.deepcopy(published),
                    "source_fields": {"evidence_requests": copy.deepcopy(obj.get("evidence_requests")),
                        "scenario_interpretation": copy.deepcopy(obj.get("scenario_interpretation")),
                        "project_use_conditions": copy.deepcopy(obj["input_context"].get("project_use_conditions")),
                        "source_joins": copy.deepcopy(result.get("facts", {}).get("source_joins")),
                        "claim_scope": copy.deepcopy(result.get("facts", {}).get("owner_execution", {}).get("claim_scope"))}})
        after, current_after, after_pin = _status(status_url)
        _need(before["session_id"] == after["session_id"] and after["revision"] >= before["revision"]
              and current == current_after, "BUSINESS_OWNER_OBSERVATION_CHANGED_DURING_READ")
        return {"results": results, "reports": reports, "report_count": len(reports),
            "published_status_before": before_pin, "published_status_after": after_pin,
            "owner_effect_observation": copy.deepcopy(after["observation"]["owner_read"]["effects"]),
            "read_scope": "frozen_original_reports_joined_to_published_existing_owner_observation",
            "original_owner_method_called": False, "new_ENV_execution": False,
            "frozen_admissions_rewritten": False, "complete_current_wall_result": False}
    return _attempt("read_accepted_owner_reports", read)


def _display_status(origin, expected):
    value = _json(_http_get(origin + "/runtime-status.json"))
    _need(value.get("schema_version") == "mas-local-display-runtime/1.0" and value.get("state") == "ready"
          and value.get("projection_sha256") == BASE_PROJECTION_SHA256
          and value.get("numeric_heatmap_sha256") == NUMERIC_PROJECTION_SHA256
          and value.get("display_packet_sha256") == INPUT_DESCRIPTORS["display_packet"]["sha256"],
          "BUSINESS_DISPLAY_RUNTIME_IDENTITY_MISMATCH")
    _need(expected in (BASE_PROJECTION_SHA256, NUMERIC_PROJECTION_SHA256), "BUSINESS_EXPLICIT_FIXED_PROJECTION_REQUIRED")
    _need(all(value.get(key) is False for key in ("ENV_executed", "Store_written", "Host_called", "Start_B_started")),
          "BUSINESS_DISPLAY_RUNTIME_EFFECT_BOUNDARY")
    return value


def verify_shared_display(*, workspace: Path, display_url: str, projection_sha256: str, owner_reports: dict) -> dict:
    """BIM feedback adapter: join the exact four-row packet to original ENV bytes."""
    def read():
        origin = _loopback_origin(display_url)
        display_state = _display_status(origin, projection_sha256)
        descriptor = INPUT_DESCRIPTORS["display_packet"]
        frozen_raw = _read_pinned(workspace, descriptor)
        raw = _http_get(origin + "/display-projection.json")
        _need(raw == frozen_raw, "BUSINESS_SHARED_DISPLAY_RAW_PIN_MISMATCH")
        packet = _json(raw)
        _need(packet.get("schema_version") == "mas-readonly-dynamo-display/1.0"
              and packet.get("projection_sha256") == BASE_PROJECTION_SHA256
              and all(packet.get(key) is False for key in ("ENV_executed", "Store_written", "Host_called",
                  "Start_B_started", "formal_search_enabled")), "BUSINESS_DISPLAY_PACKET_BOUNDARY")
        numeric = packet.get("numeric_heatmap", {})
        _need(numeric.get("projection_sha256") == NUMERIC_PROJECTION_SHA256
              and numeric.get("original_contexts_preserved") is True and numeric.get("component", {}).get("status") == "unavailable"
              and numeric.get("component", {}).get("value_lexeme") is None
              and all(numeric.get("effects", {}).get(key) is False for key in ("ENV_called", "Store_written", "Host_called",
                  "Start_B_started", "result_sealed", "scientific_authorization_created", "current_snapshot_rebinding")),
              "BUSINESS_NUMERIC_DISPLAY_BOUNDARY")
        rows = numeric.get("rows")
        _need(type(rows) is list and [r.get("role") for r in rows] == list(ROLES), "BUSINESS_FOUR_NUMERIC_ROWS_REQUIRED")
        # Packet integrity is independent of current owner availability. When the
        # owner tool is unavailable, keep transport usable without claiming a join.
        owner = None
        if type(owner_reports) is dict and owner_reports.get("status") == "ok":
            owner = _output(owner_reports, "read_accepted_owner_reports")
        normalized = []
        for row in rows:
            role = row["role"]
            source = INPUT_DESCRIPTORS[role]
            result = _json(_read_pinned(workspace, source["result"]))
            ref = row.get("reference", {})
            obj = _result_object(result, ref)
            snapshot = obj["input_context"]["snapshot_id"]
            _need(snapshot.startswith("sha256:"), "BUSINESS_ORIGINAL_SNAPSHOT_ID_REQUIRED")
            snapshot_sha = snapshot.removeprefix("sha256:")
            _need(row.get("status") == "accepted_original_result" and row.get("unit") == "kgCO2eq"
                  and row.get("value_lexeme") == _lexeme(obj["cumulative_excluding_D"]["value"])
                  and ref.get("result_sha256") == source["result"]["sha256"]
                  and row.get("native_identity") == obj["identity"]
                  and row.get("basis", {}).get("snapshot_sha256") == snapshot_sha
                  and row.get("context", {}).get("snapshot_sha256") == snapshot_sha
                  and row.get("module_scope") == obj["included_modules"]
                  and row.get("module_D", {}).get("included_in_cumulative") is False,
                  "BUSINESS_DISPLAY_ORIGINAL_IDENTITY_AND_SNAPSHOT_JOIN")
            _need(snapshot_sha == (INPUT_DESCRIPTORS["capture"]["sha256"] if role == "EXTF" else ORIGINAL_SNAPSHOT_SHA256),
                  "BUSINESS_OLD_RESULT_CURRENT_SNAPSHOT_REBIND_REFUSED")
            if owner is not None:
                match = [item for item in owner["results"] if item["role"] == role]
                _need(len(match) == 1 and match[0]["reference"] == ref
                      and match[0]["value_lexeme"] == row["value_lexeme"], "BUSINESS_DISPLAY_CURRENT_OWNER_JOIN")
            normalized.append(copy.deepcopy(row))
        range_pin = None
        if CANDIDATE_RANGE_DESCRIPTOR is not None:
            range_raw = _read_pinned(workspace, CANDIDATE_RANGE_DESCRIPTOR)
            _need(_http_get(origin + "/env-candidate-ranges.json") == range_raw,
                  "BUSINESS_CANDIDATE_RANGE_HTTP_BYTES_MISMATCH")
            projected = _json(range_raw)
            _need(projected.get("schema_version") == "mas-env-candidate-range-display-projection/1.0-source"
                and projected.get("status") == "complete" and projected.get("actual_owner_results_consumed") is True
                and projected.get("fixture_only") is False and projected.get("formal_candidate_admission") is False
                and projected.get("formal_search_enabled") is False and projected.get("ranking") is False
                and projected.get("original_contexts_preserved") is True,
                "BUSINESS_ACTUAL_CANDIDATE_RANGE_BOUNDARY")
            original_pin = projected.get("original_packet_pin", {})
            _need(original_pin.get("bytes") == descriptor["bytes"]
                and original_pin.get("sha256") == descriptor["sha256"], "BUSINESS_CANDIDATE_ORIGINAL_PACKET_JOIN")
            range_rows = projected.get("rows", [])
            _need([r.get("role") for r in range_rows] == list(ROLES), "BUSINESS_CANDIDATE_EXACT_FOUR_ROWS")
            overlays = ("candidate_range", "candidate_package", "range_provenance")
            for original, changed in zip(normalized, range_rows):
                _need({k: v for k, v in original.items() if k not in overlays} ==
                      {k: v for k, v in changed.items() if k not in overlays},
                      "BUSINESS_CANDIDATE_ORIGINAL_ROW_CHANGED")
            five_pin = display_state.get("whole_wall_five_views", {})
            five_raw = _http_get(origin + "/whole-wall-five-views.json")
            _need(len(five_raw) == five_pin.get("bytes") and _sha(five_raw) == five_pin.get("sha256"),
                  "BUSINESS_CANDIDATE_FIVE_VIEW_RAW_PIN")
            five = _json(five_raw)
            source = five.get("candidate_ranges_source", {})
            _need(source.get("bytes") == CANDIDATE_RANGE_DESCRIPTOR["bytes"]
                and source.get("sha256") == CANDIDATE_RANGE_DESCRIPTOR["sha256"]
                and source.get("projection_sha256") == projected.get("projection_sha256"),
                "BUSINESS_CANDIDATE_FIVE_VIEW_PROJECTION_JOIN")
            normalized = copy.deepcopy(range_rows)
            range_pin = copy.deepcopy(CANDIDATE_RANGE_DESCRIPTOR)
        after_state = _display_status(origin, projection_sha256)
        _need(after_state.get("whole_wall_five_views") == display_state.get("whole_wall_five_views"),
              "BUSINESS_FIVE_VIEW_CHANGED_DURING_READ")
        return {"display_origin": origin, "packet_pin": copy.deepcopy(descriptor),
            "base_projection_sha256": BASE_PROJECTION_SHA256, "numeric_projection_sha256": NUMERIC_PROJECTION_SHA256,
            "display_identity": {key: copy.deepcopy(packet[key]) for key in ("original_event_sha256", "frozen_input_sha256",
                "original_association_sha256", "association_sha256", "projection_sha256")},
            "rows": normalized, "candidate_ranges_source": range_pin,
            "current_owner_join": "verified" if owner is not None else "unavailable",
            "current_capture_observation": copy.deepcopy(numeric.get("current_capture_observation")),
            "component": copy.deepcopy(numeric["component"]), "complete_current_wall_result": False,
            "scope": "original_scoped_results_displayed_together_without_snapshot_rebinding"}
    return _attempt("verify_shared_display", read)


def diagnose_business_quality(*, capture: dict, owner_reports: dict, display: dict,
                              economic_execution: dict | None = None) -> dict:
    """DQ responsibility: diagnose available evidence, without a new score/admission."""
    def diagnose():
        available = {row["tool"]: row.get("status") == "ok" for row in (capture, owner_reports, display)}
        diagnostics = []
        for row, expected_tool in ((capture, "read_current_wall_capture"),
                (owner_reports, "read_accepted_owner_reports"), (display, "verify_shared_display")):
            _need(row.get("tool") == expected_tool, "BUSINESS_DIAGNOSTIC_INPUT_TOOL_MISMATCH")
            if row.get("status") != "ok":
                diagnostics.append({"scope": row["tool"], "status": "unavailable", "reason": row.get("reason")})
            else:
                _output(row, expected_tool)
        if owner_reports.get("status") == "ok":
            owner = _output(owner_reports, "read_accepted_owner_reports")
            diagnostics.extend({"role": row["role"], "status": "available_original_scoped_result",
                "reference": copy.deepcopy(row["reference"]), "snapshot_id": row["input_context"]["snapshot_id"],
                "module_scope": copy.deepcopy(row["module_scope"]), "module_D": copy.deepcopy(row["module_D"]),
                "whole_wall_sum": False} for row in owner["results"])
        eco = {"status": "pending", "reason": "NO_CURRENT_SCOPED_ECO_INPUT_AND_RESULT"}
        if economic_execution is not None:
            _need(type(economic_execution) is dict, "ECO_QUALITY_STATUS_OBJECT_REQUIRED")
            # DQ receives execution coverage only, never licensed price payloads
            # or ECO amounts. Calculation and result ownership stay with ECO.
            keys = ("status", "reason", "blocking_reasons", "ECO_called", "ECO_calculated",
                    "calculated_scopes", "scope_statuses", "current_project_binding_verified")
            eco = {key: copy.deepcopy(economic_execution.get(key)) for key in keys}
        return {"available_tools": available, "diagnostics": diagnostics,
            "scope_limits": {"complete_current_wall_result": {"status": "unavailable", "reason": "ORIGINAL_RESULT_SNAPSHOTS_REMAIN_DISTINCT"},
                "candidate_LH": {"status": "unavailable", "reason": "NO_ADMITTED_COMPARABLE_CANDIDATE_ENDPOINTS"},
                "component_result": {"status": "unavailable", "reason": "NO_ACCEPTED_COMPLETE_COMPONENT_RESULT"},
                "ECO": eco,
                "formal_search": {"status": "disabled", "enabled": False}},
            "scientific_admission_created": False, "quality_score_created": False}
    return _attempt("diagnose_business_quality", diagnose)


def build_display_references(*, capture: dict, owner_reports: dict, display: dict) -> dict:
    """Explanation responsibility: return references, original values and boundaries."""
    def build():
        shown = _output(display, "verify_shared_display")
        if shown["current_owner_join"] == "verified":
            owner = _output(owner_reports, "read_accepted_owner_reports")
            _need(all(any(original["role"] == row["role"] and original["reference"] == row["reference"]
                          and original["value_lexeme"] == row["value_lexeme"] for original in owner["results"])
                      for row in shown["rows"]), "BUSINESS_DISPLAY_REFERENCE_OWNER_JOIN")
        rows = [{"role": row["role"], "slot_instance_id": row["slot_instance_id"],
            "value_lexeme": row["value_lexeme"], "unit": row["unit"], "reference": copy.deepcopy(row["reference"]),
            "original_result": copy.deepcopy(row["original_result"]), "original_read_report": copy.deepcopy(row["original_read_report"]),
            "original_read_report_b": copy.deepcopy(row.get("original_read_report_b")),
            "basis": copy.deepcopy(row["basis"]), "context": copy.deepcopy(row["context"]),
            "module_scope": copy.deepcopy(row["module_scope"]), "module_D": copy.deepcopy(row["module_D"]),
            "owner_read_status": "current_accepted_published_observation" if shown["current_owner_join"] == "verified"
                else "unavailable_current_owner_join", "complete_current_wall_result": False} for row in shown["rows"]]
        return {"packet": {**copy.deepcopy(shown["packet_pin"]), "url": shown["display_origin"] + "/display-projection.json"},
            "projection_sha256": shown["numeric_projection_sha256"], "base_projection_sha256": shown["base_projection_sha256"],
            "references": rows, "current_capture_status": capture.get("status"),
            "original_owner_method_called": False, "complete_current_wall_result": False,
            "scope": "four_original_material_result_references_no_ranking_no_whole_wall_total"}
    return _attempt("build_display_references", build)


def consume_existing_business(*, workspace: Path, display_url: str, projection_sha256: str,
                              status_url=DEFAULT_STATUS_URL) -> dict:
    """One explicit business read batch; each tool retains its own typed failure."""
    capture = read_current_wall_capture(workspace=workspace)
    owner = read_accepted_owner_reports(workspace=workspace, status_url=status_url)
    display = verify_shared_display(workspace=workspace, display_url=display_url,
                                    projection_sha256=projection_sha256, owner_reports=owner)
    quality = diagnose_business_quality(capture=capture, owner_reports=owner, display=display)
    references = build_display_references(capture=capture, owner_reports=owner, display=display)
    results = [capture, owner, display, quality, references]
    return {"operation": "consume_existing_business", "status": "ok" if all(row["status"] == "ok" for row in results) else "partial",
            "results": results, "effects": dict(NO_NEW_EFFECTS), "complete_current_wall_result": False,
            "runtime_scope": "ordinary_python_read_tools_no_LLM_or_scientific_dispatch"}


def _economic_preparations(context):
    """Run independent fixed-source preparations, retaining local failures."""
    def one(name, operation):
        try:
            value = operation()
            _need(type(value) is dict, "ECO_PREPARATION_OBJECT_REQUIRED")
            return value
        except Exception as error:
            return {"status": "unavailable", "preparation": name,
                "reason": str(error), "exception_type": type(error).__name__,
                "blocking_scope": name, "ECO_calculated": False,
                "accepted_scientific_input": False}

    def quantities():
        from eco_functional_quantities import prepare_functional_eco_quantities
        return prepare_functional_eco_quantities(project_context=context)

    def maintenance():
        from eco_maintenance_preparation import prepare_eco_maintenance
        from eco_maintenance_consumer_r1.adapter import prepare_maintenance_consumer
        result = prepare_eco_maintenance(context=context)
        result['consumer_adapter'] = one('explicit_C0_and_rate_consumer',
            lambda: prepare_maintenance_consumer(context=context))
        # This read tool publishes Source only; it never invokes the normal cost engine.
        result['normal_consumer_source_candidate'] = one('normal_maintenance_consumer_source',
            normal_consumer_source)
        return result

    def normal_consumer_source():
        descriptor = {"relative_path": RUNTIME_RELATIVE +
            "/mas/eco_maintenance_consumer_r2/NORMAL_CONSUMER_SOURCE_CANDIDATE_R2.json",
            "bytes": 6762, "sha256": "e0f4c4f688dc8958bb79a0e70a7947942ae5800b7d5ff0f3142166202b6f8ceb"}
        source = _json(_read_pinned(Path(__file__).resolve().parents[4], descriptor))
        _need(source.get("normal_entry") == "eco_maintenance_consumer_r2.consume_maintenance_consumer"
            and source.get("shared_engine") == "eco_maintenance_consumer_r2.adapter::_engine"
            and source.get("normal_owner_resolver_anchor") == "eco_service_profile.py::resolve_current_eco_service_owner"
            and source.get("runtime_consumable") is False and source.get("scientific_ready") is False,
            "EXACT_NORMAL_MAINTENANCE_SOURCE_CANDIDATE_REQUIRED")
        for name in ("__init__.py", "adapter.py"):
            _read_pinned(Path(__file__).resolve().parents[4], source["files"][name])
        return {"status": "source_candidate_not_activated", "source_pin": descriptor,
            "normal_entry": source["normal_entry"], "normal_signature": source["normal_signature"],
            "shared_engine": source["shared_engine"], "normal_owner_resolver_anchor": source["normal_owner_resolver_anchor"],
            "normal_consumer_invoked": False, "current_owner_state_asserted": False,
            "qualification_required_before_calculation": True, "ECO_calculated": False}

    def interface():
        from eco_service_intake_candidate import candidate_interface_status
        return candidate_interface_status()

    return {"functional_trial_preparation": one("native_quantity_mapping", quantities),
            "maintenance_preparation": one("maintenance_binding", maintenance),
            "service_interface_preparation": one("service_intake_interface", interface)}


def prepare_eco_project_inputs(*, context: dict | None = None, bundle: dict | None = None) -> dict:
    """Prepare or validate project inputs without admitting them or opening refs."""
    def prepare():
        from eco_project_inputs import new_eco_project_inputs, validate_eco_project_inputs
        _need(context is None or bundle is None, "ECO_PROJECT_TEMPLATE_OR_BUNDLE_REQUIRED")
        value = new_eco_project_inputs(context=context) if bundle is None else copy.deepcopy(bundle)
        validation = validate_eco_project_inputs(value)
        prepared = (_economic_preparations(value["project_context"]) if validation["valid"] else
            {name: {"status": "unavailable", "reason": "INVALID_SUPPLIED_PROJECT_INPUTS",
                    "ECO_calculated": False} for name in ("functional_trial_preparation",
                    "maintenance_preparation", "service_interface_preparation")})
        return {"bundle": value, "validation": validation, **prepared,
                "operation": "prepare_template" if bundle is None else "validate_supplied_bundle",
                "input_persisted": False, "references_opened": False, "ECO_calculated": False}
    return _attempt("prepare_eco_project_inputs", prepare)


def execute_eco_project(*, context: dict | None = None,
                        project_inputs: dict | None = None) -> dict:
    """Call the normal ECO owner seam; callers cannot supply an owner or prices.

    This tool is distinct from input preparation. The normal consumer resolves
    its exact current owner and validates release, quantity and execution gates.
    Missing qualification is an output of that consumer, never a fixture retry.
    No Store, ENV, Host, search or provider constructor belongs to this seam.
    """
    execution_effects = {**NO_NEW_EFFECTS, "ECO_called": False}

    def execute():
        from eco_cost_execution_r7 import execute_eco_project as execute_owner
        _need(context is None or type(context) is dict, "ECO_PROJECT_CONTEXT_OBJECT_REQUIRED")
        _need(project_inputs is None or type(project_inputs) is dict,
              "ECO_PROJECT_INPUT_OBJECT_REQUIRED")
        if project_inputs is not None:
            _need(project_inputs.get("project_context") == context,
                  "ECO_PROJECT_INPUT_CONTEXT_MISMATCH")
        result = execute_owner(project_context=copy.deepcopy(context),
                               project_inputs=copy.deepcopy(project_inputs))
        if type(result) is dict:
            reported_effects = result.get("effects") if type(result.get("effects")) is dict else {}
            observed = reported_effects.get("ECO_called")
            execution_effects["ECO_called"] = observed is True or result.get("ECO_calculated") is True
            execution_effects["original_owner_method_called"] = reported_effects.get("original_owner_method_called") is True
        _need(type(result) is dict and type(result.get("ECO_calculated")) is bool
              and type(result.get("status")) is str
              and type(result.get("blocking_reasons")) is list
              and type(result.get("scope_results")) is dict
              and result.get("unit") == "EUR", "ECO_OWNER_OUTPUT_BOUNDARY")
        _need("fixture" not in result["status"].lower() and result.get("fixture", False) is False,
              "ECO_FIXTURE_OUTPUT_REFUSED")
        _need(result["ECO_calculated"] or result.get("ECO_value") is None,
              "ECO_UNCALCULATED_TOTAL_REFUSED")
        effects = result.get("effects")
        _need(type(effects) is dict and type(effects.get("ECO_called")) is bool
              and effects["ECO_called"] == execution_effects["ECO_called"]
              and all(effects.get(key, expected) == expected
              for key, expected in NO_NEW_EFFECTS.items() if key != "original_owner_method_called")
              and all(effects.get(key, expected) == expected for key, expected in {
                  "Store_called": False, "Store_opened": False, "authority_activated": False,
                  "release_admitted": False, "model_writes": 0, "new_signature_created": False}.items()),
              "ECO_OWNER_EFFECT_BOUNDARY")
        return {**result, "normal_owner_entry_invoked": True,
                "fixture_entry_invoked": False,
                "qualification_created_by_dispatch": False}
    return _attempt("execute_eco_project", execute, effects=execution_effects)


__all__ = ["BusinessReadUnavailable", "INPUT_DESCRIPTORS", "TOOL_RESPONSIBILITIES", "NO_NEW_EFFECTS",
           "read_current_wall_capture", "read_accepted_owner_reports", "verify_shared_display",
           "diagnose_business_quality", "build_display_references", "consume_existing_business",
           "prepare_eco_project_inputs", "execute_eco_project", "business_effects_valid",
           "assess_material_thickness_applicability"]
