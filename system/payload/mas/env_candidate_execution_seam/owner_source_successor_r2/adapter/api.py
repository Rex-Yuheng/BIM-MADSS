"""Borrow the existing ENV owner route; never provision an owner or Store.

Preparation is actual-source DATA. Only the original entry's fixed inspector
can qualify execution. A supplied boolean or a Source calculation cannot do so.
"""
from __future__ import annotations

import copy
import hashlib
import json
from pathlib import Path

SCHEMA = "mas-env-candidate-execution-seam/0.1-source"
SOURCE_MANIFEST_SHA256 = "9ba2035761ab7c712acbc912fe6e8acada34679b40a9bf800a6c9d497d12d7f7"
SOURCE_VERSION = "0.18-four-candidate-owner-source-candidate"
ROUTE = {
    "entry_class": "mas_installed_product.local_entry.LocalProjectBaselineEntry",
    "entry_method": "start_baseline",
    "module": "mas_installed_product.backend.unified_env_store_coordinator_candidate",
    "start_export": "start_unified_env_on_original_entry_candidate",
    "read_export": "open_analysis_report_on_original_entry_candidate",
    "owning_inspector": "inspect_unified_env_owner_acceptance_v1",
    "source_manifest_sha256": SOURCE_MANIFEST_SHA256,
}
INPUT_FIELDS = frozenset(("request_raw", "original_input_raw", "supplement_raw", "evidence_items", "item_roles"))
REFERENCE_FIELDS = frozenset(("preparation_id", "input_sha256", "result_id", "result_sha256", "ENV_result_sha256", "mode_id"))
NO_EFFECTS = {"ENV_called": False, "Store_opened": False, "Store_written": False,
              "owner_started": False, "Host_called": False, "LLM_called": False,
              "formal_search_started": False}


class CandidateExecutionRefusal(ValueError):
    def __init__(self, code):
        self.code = code
        super().__init__(code)


def _need(condition, code):
    if not condition:
        raise CandidateExecutionRefusal(code)


def _sha(raw):
    return hashlib.sha256(raw).hexdigest()


def _digest(value):
    return _sha(json.dumps(value, sort_keys=True, ensure_ascii=False,
                           allow_nan=False, separators=(",", ":")).encode("utf-8"))


def _dependency(identity, reason, fields):
    return {"dependency_id": identity, "status": "unavailable", "reason": reason,
            "required_fields": fields}


def prepare_env_candidate_execution(*, candidate_inputs=None):
    """Prepare deterministic per-slot inputs without calculating or opening Store."""
    if candidate_inputs is not None:
        _need(candidate_inputs.get("fixture_only") is False and
              candidate_inputs.get("actual_source_preparation") is True,
              "ACTUAL_SOURCE_PREPARATION_REQUIRED_USE_EXPLICIT_FIXTURE_API")
        return _prepare(candidate_inputs, fixture=False)
    return {"schema_version": SCHEMA, "status": "unavailable", "route": dict(ROUTE),
            "candidates": [], "dependencies": [_dependency(
                "exact_candidate_context_and_input_object",
                "No exact candidate binding was supplied to this preparation interface.",
                ["candidates[].context", "candidates[].input_object"])],
            "effects": dict(NO_EFFECTS), "scientific_qualification_created": False,
            "original_four_result_display_requires_new_candidate_execution": False}


def _source_loader():
    try:
        from .source_selection import select_backend
    except ImportError:
        from source_selection import select_backend
    loader, entry_class, _ = select_backend()
    return loader, entry_class


def _prepare(candidate_inputs, *, fixture):
    _need(type(candidate_inputs) is dict and type(candidate_inputs.get("candidates")) is list
          and bool(candidate_inputs["candidates"]), "EXACT_NONEMPTY_CANDIDATE_LIST_REQUIRED")
    loader, _ = _source_loader()
    prepare_session = loader.load_public_export(
        "mas_installed_product.backend.shared_env_entries_candidate", "prepare_session_candidate")
    rows, identities = [], set()
    for candidate in candidate_inputs["candidates"]:
        profile, obj = candidate["context"], candidate["input_object"]
        _need(candidate["object_id"] == obj["object_id"] and obj["object_id"] not in identities,
              "CANDIDATE_OBJECT_IDENTITY_MISMATCH_OR_DUPLICATE")
        identities.add(obj["object_id"])
        session = prepare_session(session_id="MAS_SLOT_PREPARATION_" + obj["object_sha256"],
                                  workflow_path="path_a", profile=profile, objects=[obj])
        rows.append({"own_use_key": candidate["own_use_key"], "object_id": obj["object_id"],
            "context_sha256": profile["context_sha256"], "object_sha256": obj["object_sha256"],
            "shared_session": session, "status": "prepared_not_owner_issued",
            "source_pins": copy.deepcopy(candidate.get("source_pins")),
            "value_lexeme": None, "result_reference": None})
    return {"schema_version": SCHEMA, "status": "prepared_needs_original_owner_binding",
        "route": dict(ROUTE), "candidates": rows, "fixture_only": fixture,
        "actual_source_preparation": not fixture, "effects": dict(NO_EFFECTS),
        "scientific_qualification_created": False,
        "original_four_result_display_requires_new_candidate_execution": False,
        "dependencies": [_dependency("exact_new_candidate_owner_request_and_archive",
            "Prepared SharedENV objects have not been joined to the original owner's selected request.",
            ["request_raw", "original_input_raw", "supplement_raw", "evidence_items", "item_roles",
             "request.evidence_bindings", "request.shared_input_hash", "request.object_terminal_coverage",
             "owner_selected_acceptance.request_sha256", "owner_selected_acceptance.retained_input_refs"]),
            _dependency("original_owner_in_memory_dispatch",
                "The running status publisher has GET/HEAD only; it cannot accept new scientific inputs.",
                ["existing_original_entry", "normal_loader", "fixed owner acceptance for the exact new request"])],
        "source_loader_selection_qualifies_execution": False}


def prepare_env_candidate_execution_fixture(*, candidate_inputs, evidence_class):
    _need(evidence_class == "VERIFY_SYNTHETIC_NOT_ADMITTED" and
          candidate_inputs.get("fixture_only") is True and
          candidate_inputs.get("actual_source_preparation") is False,
          "EXPLICIT_SYNTHETIC_FIXTURE_REQUIRED")
    return _prepare(candidate_inputs, fixture=True)


def evaluate_env_candidate_source_fixture(*, candidate, evidence_class):
    """Exercise the unchanged shared evaluator with explicitly synthetic inputs.

    This API returns mechanism output only, never an original owner result ref.
    Actual-source preparation is intentionally a different public operation.
    """
    _need(evidence_class == "VERIFY_SYNTHETIC_NOT_ADMITTED" and
          candidate.get("own_use_key", "").startswith("VERIFY_SYNTHETIC"),
          "EXPLICIT_SYNTHETIC_FIXTURE_REQUIRED")
    loader, _ = _source_loader()
    exports = {name: loader.load_public_export(
        "mas_installed_product.backend.shared_env_entries_candidate", name) for name in
        ("prepare_session_candidate", "evaluate_path_a_env_candidate", "read_session_result_candidate")}
    profile, obj = copy.deepcopy(candidate["context"]), copy.deepcopy(candidate["input_object"])
    session = exports["prepare_session_candidate"](session_id="VERIFY_SYNTHETIC_SESSION",
                    workflow_path="path_a", profile=profile, objects=[obj])
    delivery = exports["evaluate_path_a_env_candidate"](session=session, profile=profile, objects=[obj])
    result = exports["read_session_result_candidate"](expected_session=session, delivery=delivery)
    return {"schema_version": SCHEMA, "status": "synthetic_source_mechanism_available",
            "fixture_only": True, "scientific_ready": False, "owner_issued": False,
            "result_reference": None, "result": result["objects"][0],
            "shared_session": session, "effects": {**NO_EFFECTS, "ENV_called": True},
            "route": dict(ROUTE)}


def _borrow_original_entry(existing_original_entry, normal_loader):
    # The already running owner supplies both objects. No constructor, Store
    # lookup, arbitrary callback, alternative import, or provisioning fallback.
    from mas_installed_product.installed_source_loader import LocalInstalledManifestImport
    _need(type(normal_loader) is LocalInstalledManifestImport and
          normal_loader.manifest_sha256 == SOURCE_MANIFEST_SHA256 and
          normal_loader.package_version == SOURCE_VERSION,
          "EXACT_EXISTING_NORMAL_OWNER_LOADER_REQUIRED")
    entry_class = normal_loader.load_public_export(
        "mas_installed_product.local_entry", "LocalProjectBaselineEntry")
    _need(type(existing_original_entry) is entry_class, "SAME_GENUINE_ORIGINAL_ENTRY_REQUIRED")
    return normal_loader


def _reference(value):
    _need(type(value) is dict and set(value) == REFERENCE_FIELDS and
          value["mode_id"] == "material_mode", "EXACT_MATERIAL_OWNER_RESULT_REFERENCE_REQUIRED")
    _need(all(type(value[key]) is str and len(value[key]) == 64 and
              all(c in "0123456789abcdef" for c in value[key])
              for key in ("input_sha256", "result_sha256", "ENV_result_sha256")),
          "EXACT_OWNER_RESULT_REFERENCE_HASH_REQUIRED")
    return copy.deepcopy(value)


def _project_owner_report(report, reference, expected_candidate):
    from mas_runtime import strict_json
    _need(report.get("reference") == reference and
          report.get("read_admission", {}).get("status") == "current_accepted" and
          all(report.get(key) is False for key in
              ("ENV_called", "preparation_created", "job_created", "result_sealed")),
          "CURRENT_FIXED_OWNER_READ_REQUIRED")
    raw = report["original_result_raw"]
    if type(raw) is str:
        raw = raw.encode("utf-8")
    _need(type(raw) is bytes and _sha(raw) == reference["result_sha256"],
          "ORIGINAL_RESULT_BYTES_REFERENCE_MISMATCH")
    result = strict_json(raw)
    _need(result.get("sealed") is True and result.get("result_id") == reference["result_id"] and
          result.get("input_sha256") == reference["input_sha256"] and
          result.get("scope", {}).get("mode_id") == "material_mode" and
          result.get("facts", {}).get("ENV_result_sha256") == reference["ENV_result_sha256"],
          "OWNER_RESULT_IDENTITY_JOIN_REQUIRED")
    objects = result["facts"]["ENV_result"]["objects"]
    if expected_candidate is not None:
        expected = expected_candidate["input_object"]
        objects = [obj for obj in objects if obj.get("object_id") == expected["object_id"]]
        _need(len(objects) == 1 and objects[0]["object_sha256"] == expected["object_sha256"] and
              objects[0]["context_sha256"] == expected_candidate["context"]["context_sha256"],
              "OWNER_RESULT_EXACT_CANDIDATE_INPUT_JOIN_REQUIRED")
    rows = []
    for obj in objects:
        cumulative = obj["cumulative_excluding_D"]
        _need(cumulative.get("unit") == "kgCO2eq" and
              obj["module_D"].get("included_in_cumulative") is False,
              "OWNER_RESULT_UNIT_OR_MODULE_D_BOUNDARY_MISMATCH")
        status = cumulative["status"]
        value = cumulative.get("value")
        _need((status == "available" and isinstance(value, (str, int)) and not isinstance(value, bool))
              or (status != "available" and value is None), "OWNER_RESULT_TYPED_VALUE_REQUIRED")
        rows.append({"object_id": obj["object_id"], "status": status,
            "value_lexeme": str(value) if status == "available" else None, "unit": "kgCO2eq",
            "reference": reference, "context_sha256": obj["context_sha256"],
            "object_sha256": obj["object_sha256"], "quantity_basis": copy.deepcopy(obj["quantity_basis"]),
            "included_modules": copy.deepcopy(obj["included_modules"]),
            "module_D": copy.deepcopy(obj["module_D"]), "owner_issued": True})
    return {"schema_version": SCHEMA, "status": "current_accepted_owner_result",
        "results": rows, "reference": reference,
        "original_result_pin": {"bytes": len(raw), "sha256": _sha(raw)},
        "read_admission": copy.deepcopy(report["read_admission"]), "effects": dict(NO_EFFECTS),
        "scientific_qualification_created": False, "route": dict(ROUTE)}


def read_env_candidate_on_original_entry(*, existing_original_entry, normal_loader,
        reference, expected_candidate=None, consuming_path="path_a"):
    """Read an existing exact result through the borrowed original owner.

    This method never prepares, claims, evaluates, seals, or provisions Store.
    Fixed owner read admission, not a supplied qualification flag, decides use.
    """
    loader = _borrow_original_entry(existing_original_entry, normal_loader)
    _need(consuming_path in ("path_a", "path_b"), "EXPLICIT_CONSUMING_PATH_REQUIRED")
    reference = _reference(reference)
    read = loader.load_public_export(ROUTE["module"], ROUTE["read_export"])
    report = read(existing_original_entry, reference=reference, consuming_path=consuming_path)
    return _project_owner_report(report, reference, expected_candidate)


def execute_env_candidate_on_original_entry(*, existing_original_entry, normal_loader,
        scientific_inputs, candidate):
    """Owner-only write route over the unchanged, already existing coordinator.

    The original owner's in-memory dispatch calls this explicitly. It cannot be
    reached through the read-only status service. It does not install bindings,
    issue acceptances, instantiate entry/Store, or substitute the fixture path.
    The fixed coordinator replays current qualification before claim/evaluation.
    Exceptions retain the original owner's exact codes and effects.
    """
    _need(type(candidate) is dict and
          candidate.get("own_use_key", "").startswith("MAS_PREPARED_SLOT_SCENARIO_"),
          "ACTUAL_CANDIDATE_PREPARATION_REQUIRED")
    _need(type(scientific_inputs) is dict and set(scientific_inputs) == INPUT_FIELDS and
          all(type(scientific_inputs[key]) is bytes and bool(scientific_inputs[key])
              for key in ("request_raw", "original_input_raw", "supplement_raw")),
          "EXACT_FIVE_FIELD_OWNER_SCIENTIFIC_INPUTS_REQUIRED")
    loader = _borrow_original_entry(existing_original_entry, normal_loader)
    prepare = loader.load_public_export(
        "mas_installed_product.backend.unified_env_producer_candidate", "prepare_unified_env_source_candidate")
    read, session = prepare(**{key: value for key, value in scientific_inputs.items() if key != "request_raw"})
    validate = loader.load_public_export(
        "mas_installed_product.backend.unified_env_request_candidate", "validate_request")
    validate(scientific_inputs["request_raw"], scientific_inputs, read, session)
    # Never relabel an original result/input as a new candidate own-use.
    expected = candidate["input_object"]
    _need(len(read["objects"]) == 1 and read["objects"][0] == expected and
          read["profile"] == candidate["context"] and read["workflow_path"] == "path_a",
          "EXACT_CANDIDATE_SOURCE62_INPUT_JOIN_REQUIRED")
    start = loader.load_public_export(ROUTE["module"], ROUTE["start_export"])
    carrier = start(existing_original_entry, scientific_inputs=scientific_inputs)
    if "result" not in carrier:
        return {"schema_version": SCHEMA, "status": "original_owner_operation_state",
                "owner_state": carrier, "route": dict(ROUTE),
                "effects": {**NO_EFFECTS, "ENV_called": None, "Store_written": None,
                            "owning_start_invoked": True}}
    reference = {"preparation_id": "ENV_PREPARATION_" + _sha(scientific_inputs["request_raw"]),
        "input_sha256": _sha(scientific_inputs["request_raw"]), "result_id": carrier["result_id"],
        "result_sha256": carrier["result_sha256"],
        "ENV_result_sha256": carrier["result"]["facts"]["ENV_result_sha256"], "mode_id": "material_mode"}
    result = read_env_candidate_on_original_entry(existing_original_entry=existing_original_entry,
        normal_loader=loader, reference=reference, expected_candidate=candidate)
    result["effects"] = {**NO_EFFECTS, "ENV_called": None, "Store_written": None,
                         "owning_start_invoked": True}
    result["execution_observation"] = "Original coordinator owns idempotency; this seam does not infer whether an existing result was reused."
    return result


def read_published_original_env_results():
    """Reuse the four original references through the existing fixed reader.

    GET consumes the already published snapshot; it cannot call the owner read
    method or evaluate ENV. Exact frozen original/report pins are replayed by
    the existing reader. This function does not invent new candidate results.
    """
    from business_read_tools import read_accepted_owner_reports
    from mas_runtime import WORKSPACE
    observed = read_accepted_owner_reports(workspace=WORKSPACE)
    if observed["status"] != "ok":
        return {"schema_version": SCHEMA, "status": "unavailable",
                "reason": observed["reason"], "results": [], "effects": dict(NO_EFFECTS),
                "scientific_qualification_created": False}
    output = observed["output"]
    return {"schema_version": SCHEMA, "status": "current_accepted_published_original_results",
        "results": copy.deepcopy(output["results"]),
        "published_status_before": copy.deepcopy(output["published_status_before"]),
        "published_status_after": copy.deepcopy(output["published_status_after"]),
        "current_read_admission": [copy.deepcopy(row["published_current_read_admission"])
                                    for row in output["reports"] if row["consuming_path"] == "path_a"],
        "effects": dict(NO_EFFECTS), "scientific_qualification_created": False,
        "original_owner_method_called": False, "new_candidate_results_created": False,
        "original_four_result_display_requires_new_candidate_execution": False}
