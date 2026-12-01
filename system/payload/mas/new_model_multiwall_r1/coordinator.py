"""New exact-use coordinator over the same original namespace and kernel.

This is the minimal fixed-inspector successor of the old four-request route.
It borrows the genuine entry; every database operation below is its existing
namespace method under its existing mutex. No Store/connection/schema is made.
"""
from __future__ import annotations

import copy

from .inputs import canonical, document, pin, need
from .admission import NewModelAdmission, ROUTE
from .owning_integration import (inspect_current_design_owner_acceptance,
                                 _inspect_restored_current_design_owner_acceptance)
from env_candidate_execution_seam.owner_source_successor_r2.adapter import api as original_api


def produce_unified_env_owner_result_v1(*, normal_loader, **kwargs):
    """Fixed genuine original producer; no replacement or caller callback."""
    from mas_installed_product.installed_source_loader import LocalInstalledManifestImport
    need(type(normal_loader) is LocalInstalledManifestImport and
         normal_loader.manifest_sha256 == original_api.SOURCE_MANIFEST_SHA256 and
         normal_loader.package_version == original_api.SOURCE_VERSION,
         "EXACT_EXISTING_NORMAL_OWNER_LOADER_REQUIRED")
    module = normal_loader.import_module("mas_installed_product.backend.unified_env_store_coordinator_candidate")
    return module.produce_unified_env_owner_result_v1(**kwargs)


def start_current_design_on_original_entry(*, entry, normal_loader, admission, scientific_inputs):
    original_api._borrow_original_entry(entry, normal_loader)
    need(type(admission) is NewModelAdmission, "FIXED_CURRENT_DESIGN_ADMISSION_REQUIRED")
    need(type(scientific_inputs) is dict and set(scientific_inputs) == original_api.INPUT_FIELDS, "CURRENT_DESIGN_CLOSED_FIVE_FIELD_INPUTS")
    admission.assert_thickness_for_owner_start(scientific_inputs)
    original = normal_loader.import_module("mas_installed_product.backend.unified_env_store_coordinator_candidate")
    request_module = normal_loader.import_module("mas_installed_product.backend.unified_env_request_candidate")
    request_raw = scientific_inputs["request_raw"]
    request = document(request_raw)
    input_sha = pin(request_raw)["sha256"]
    preparation_id, operation_id = request_module.operation_ids(request_raw)
    job, claimed, sealed = None, False, False
    with entry.mutex:
        entry._same_original_store()
        inspection, read, session = inspect_current_design_owner_acceptance(entry=entry, normal_loader=normal_loader,
            admission=admission, scientific_inputs=scientific_inputs)
        original._inspection_matches(inspection, entry, request_raw, "LOCAL_BASELINE_INPUTS_PREVALIDATED")
        need(request["scope"] == entry.project["scope"] and read["workflow_path"] == "path_a", "CURRENT_DESIGN_PATH_A_ORIGINAL_SCOPE_JOIN")
        try:
            stored = entry.namespace.prepare_original_raw(preparation_id, request["scope"], input_sha, request_raw)
            need(stored == request_raw, "CURRENT_DESIGN_ORIGINAL_PREPARATION_READBACK")
            job, claimed = entry.namespace.claim(preparation_id, operation_id, request["scope"], input_sha)
            if claimed is not True:
                state = entry.namespace.status(job, request["scope"], input_sha)
                if state["state"] == "COMPLETED":
                    saved = state["sealed_result"]
                    return entry.read_result(result_id=saved["result_id"], result_sha256=saved["result_sha256"])
                return state
            routed = produce_unified_env_owner_result_v1(normal_loader=normal_loader,
                original_project=entry.project, request_raw=request_raw, read=read, session=session, owner_inspection=inspection)
            routed = document(canonical(routed))
            facts = routed["facts"]
            need(routed["input_sha256"] == facts["request_sha256"] == input_sha and
                 facts["component_id"] == entry.project["scope"]["component_id"] and
                 facts["shared_ENV_input_sha256"] == request["shared_input_hash"] == session["input_sha256"] and
                 facts["session_sha256"] == session["session_sha256"] and
                 facts["ENV_result_sha256"] == pin(canonical(facts["ENV_result"]))["sha256"], "CURRENT_DESIGN_ORIGINAL_KERNEL_FACTS_JOIN")
            repeated, _, _ = inspect_current_design_owner_acceptance(entry=entry, normal_loader=normal_loader,
                admission=admission, scientific_inputs=scientific_inputs)
            need(repeated == inspection, "CURRENT_DESIGN_ACCEPTANCE_CHANGED_DURING_CALCULATION")
            entry._same_original_store()
            facts["owner_execution"] = original._execution_envelope(request=request, request_raw=request_raw,
                operation_id=operation_id, job=job, session=session, facts=facts, inspection=repeated, fixture=False)
            result = {"result_id": job + "_RESULT", "scope": request["scope"], "input_sha256": input_sha,
                "sealed": True, "formal_consumption_allowed": False, "facts": facts, "report_view": facts,
                "explanation_view": facts, "mechanism": routed, "local_project_binding": copy.deepcopy(entry.project)}
            state = entry.namespace.seal(job, request["scope"], input_sha, result)
            sealed = True
            need(state["state"] == "COMPLETED" and state["sealed_result"]["result"] == result and
                 state["sealed_result"]["result_sha256"] == pin(canonical(result))["sha256"], "CURRENT_DESIGN_ORIGINAL_SEALED_RAW_JOIN")
            saved = state["sealed_result"]
            return entry.read_result(result_id=saved["result_id"], result_sha256=saved["result_sha256"])
        except BaseException as error:
            entry.last_failure = error
            if claimed and not sealed:
                try:
                    entry._same_original_store()
                    entry.namespace.terminal(job, request["scope"], input_sha, "FAILED")
                except BaseException as secondary:
                    entry.secondary_failures.append(secondary)
            raise


def read_current_design_on_original_entry(*, entry, normal_loader, admission, reference, candidate):
    from normal_entry_pool_bridge_r1 import protected_admission_replay
    original_api._borrow_original_entry(entry, normal_loader)
    original = normal_loader.import_module("mas_installed_product.backend.unified_env_store_coordinator_candidate")
    reference = original_api._reference(reference)
    with entry.mutex, protected_admission_replay():
        entry._same_original_store()
        request_raw = entry.namespace.preparation_original_raw(reference["preparation_id"], entry.project["scope"], reference["input_sha256"])
        need(pin(request_raw)["sha256"] == reference["input_sha256"], "CURRENT_DESIGN_RESTORED_REQUEST_HASH")
        carrier, raw, ledger = entry.read_result_original_raw(result_id=reference["result_id"], result_sha256=reference["result_sha256"])
        result = carrier["result"]
        inspection, _, session = _inspect_restored_current_design_owner_acceptance(entry=entry,
            normal_loader=normal_loader, admission=admission, request_raw=request_raw)
        entry._require_accepted_project_binding(inspection, reference["input_sha256"])
        original._current_owner_join(result["facts"]["owner_execution"], inspection, document(request_raw),
            request_raw, result, reference, session)
        report = {"reference": reference, "original_result_raw": raw, "original_readback_ledger": ledger,
            "read_admission": {"schema_version": "mas-env-read-admission/1.0-source-candidate", "status": "current_accepted",
                "reason": "FIXED_CURRENT_DESIGN_OWNER_EXACT_RESULT_ACCEPTED", "reference": reference,
                "scope": copy.deepcopy(entry.project["scope"]), "current_owner_acceptance": inspection["facts"]["local_project_acceptance"],
                "owner_execution": result["facts"]["owner_execution"]},
            "ENV_called": False, "preparation_created": False, "job_created": False, "result_sealed": False}
        original._schema("read_admission.schema.json", report["read_admission"])
        entry._same_original_store()
        projected = original_api._project_owner_report(report, reference, candidate)
        projected["original_kernel_route"] = projected["route"]
        projected["route"] = dict(ROUTE)
        return projected
