"""Reuse genuine Source39/62/59 preparation over fresh captured quantities.

No coordinator start, ENV evaluator, Store constructor or write occurs here.
The resulting five-field inputs still require exact original-owner admission.
"""
from __future__ import annotations

import copy

from .inputs import LOCATOR, RUNTIME, NO_EFFECTS, _read, need, pin, canonical, document
from env_candidate_execution_seam.owner_source_successor_r2.adapter import api as original_api
from env_candidate_execution_seam.owner_source_successor_r2.adapter import request_preparation as original_requests
from . import request_preparation as scoped_requests
from .thickness_binding import apply_preparation_thickness


class _ExactInputView:
    _RUNTIME = RUNTIME
    _INVENTORY = LOCATOR

    def __init__(self, blobs, inventory_pin):
        self._blobs = blobs
        self._INVENTORY = inventory_pin

    def _read(self, expected, root=None):
        raw = self._blobs.get(expected["sha256"])
        if raw is None:
            need(expected == original_requests.METHOD_PIN,
                 "REQUEST_PREPARATION_UNDECLARED_SOURCE_READ")
            raw = _read(expected)
        need(pin(raw) == {key: expected[key] for key in ("bytes", "sha256")}, "REQUEST_INPUT_BYTES_DRIFT")
        return raw


def prepare_owner_requests_source(prepared, blobs, *, owner_thickness_inputs_by_member=None, owner_dimension_inputs_by_member=None):
    """Actual Source preparation only. A Source62 refusal never becomes runnable."""
    loader, _ = original_api._source_loader()
    view = _ExactInputView(blobs, prepared["inventory_pin"])
    original_requests._reuse_exact_method_acceptance(loader, view)
    requests = []
    for candidate in prepared["candidates"]:
        row_view = {**prepared, "preparation_id": prepared["current_design_id"],
                    "manifest_pin": candidate["manifest_pin"], "index_pin": candidate["index_pin"]}
        row = scoped_requests._one(candidate, row_view, loader, view,
            project_scope_raw=prepared["project_scope_raw_utf8"].encode("utf-8"))
        if prepared.get("base_binding") is not None:
            # Reuse unchanged Source39/62 operands; append the actual common
            # wrapper bytes to the original five-field evidence/request hash.
            data = row["scientific_inputs"]
            if candidate.get("static_source_identity") is not None:
                original = document(data["original_input_raw"])
                original["instances"][0]["source_identity"] = copy.deepcopy(candidate["static_source_identity"])
                data["original_input_raw"] = canonical(original)
                supplement = document(data["supplement_raw"])
                supplement["original_input"] = pin(data["original_input_raw"])
                data["supplement_raw"] = canonical(supplement)
            extras = [("common_base_" + key, view._read(ref))
                      for key, ref in candidate["common_member_pins"].items()]
            existing = {pin(raw)["sha256"] for _, raw in data["evidence_items"]}
            unique = []
            for key, raw in extras:
                if pin(raw)["sha256"] not in existing:
                    unique.append((key, raw))
                    existing.add(pin(raw)["sha256"])
            extras = unique
            data["evidence_items"] = (*data["evidence_items"], *extras)
            data["item_roles"] = (*data["item_roles"], *((key, "owner_source_view") for key, _ in extras))
            if candidate.get("static_source_identity") is not None:
                quantity = loader.import_module("mas_installed_product.backend.env_r3_quantity_adapter")
                binding = supplement["bindings"][0]["quantity_binding"]
                adapted = quantity.adapt_r3_quantity_reconciliation_source_proposed(
                    input_raw=data["original_input_raw"], input_bytes=len(data["original_input_raw"]),
                    input_sha256=pin(data["original_input_raw"])["sha256"], quantity_pointer="/instances/0/quantity_reconciliation",
                    expected_quantity_schema_version=binding["expected_quantity_schema_version"],
                    evidence_items=data["evidence_items"], item_roles=data["item_roles"], converted_quantity_unit="m3",
                    source_quantity_binding=binding["source_quantity_binding"], reference_flow_binding=binding["reference_flow_binding"],
                    parameter_bindings=())
                need(document(canonical(adapted["kernel_record"])) == row["normalized_candidate"]["input_object"]["quantity_reconciliation"],
                     "SOURCE_IDENTITY_ADDITION_CHANGED_NATIVE_QUANTITY")
            prepare = loader.load_public_export("mas_installed_product.backend.unified_env_producer_candidate", "prepare_unified_env_source_candidate")
            inputs = {key: value for key, value in data.items() if key != "request_raw"}
            try:
                read, session = prepare(**inputs)
                need(read["objects"] == [row["normalized_candidate"]["input_object"]], "COMMON_BASE_SOURCE62_OPERANDS_DRIFT")
                row["Source62_preparation_passed"], row["Source62_refusal"] = True, None
            except (ValueError, TypeError, KeyError, RuntimeError) as error:
                row["Source62_preparation_passed"] = False
                row["Source62_refusal"] = {"exception_type": type(error).__name__, "reason": str(error)}
                session = row["shared_session"]
                read = {"objects": [row["normalized_candidate"]["input_object"]], "profile": candidate["context"]}
            request = document(data["request_raw"])
            request["original_input_sha256"] = pin(data["original_input_raw"])["sha256"]
            request["supplement_sha256"] = pin(data["supplement_raw"])["sha256"]
            request["evidence_bindings"].extend({"record_id": key, "role": "owner_source_view", **pin(raw)} for key, raw in extras)
            request["shared_input_hash"] = session["input_sha256"]
            data["request_raw"] = canonical(request)
            validator = loader.load_public_export("mas_installed_product.backend.unified_env_request_candidate", "validate_request")
            validator(data["request_raw"], inputs, read, session)
            row.update(request=request, request_sha256=pin(data["request_raw"])["sha256"], shared_session=session)
            row["owner_record_fields"].update(request_sha256=row["request_sha256"], retained_input_refs=[
                {"role": "original_input", "record_id": "original_input", **pin(data["original_input_raw"])},
                {"role": "supplement", "record_id": "supplement", **pin(data["supplement_raw"])}, *request["evidence_bindings"]])
        apply_preparation_thickness(request_row=row, candidate=candidate,
            owner_inputs_by_member={} if owner_thickness_inputs_by_member is None else owner_thickness_inputs_by_member)
        from .dimension_binding import evaluate_candidate_dimension, dimension_refusal
        row["material_dimension_identity"] = evaluate_candidate_dimension(candidate,
            {} if owner_dimension_inputs_by_member is None else owner_dimension_inputs_by_member)
        row["dimension_refusal"] = dimension_refusal(row["material_dimension_identity"])
        row["executable_after_exact_owner_admission"] = (row["executable_after_exact_owner_admission"]
            and row["dimension_refusal"] is None)
        requests.append(row)
    return {"schema_version": "mas-new-model-original-owner-request-preparation/0.1-source",
        "status": "prepared_not_admitted", "requests": requests,
        "current_design_id": prepared["current_design_id"], "preparation_sha256": prepared["preparation_sha256"],
        "original_owner_source_manifest_sha256": original_api.SOURCE_MANIFEST_SHA256,
        "base_binding": prepared.get("base_binding"), "base_use_refs": prepared.get("base_use_refs", []),
        "fixture_only": prepared["fixture_only"], "effects": dict(NO_EFFECTS), "owner_binding_issued": False}


def public_request_pins(bundle):
    return [{"member_record_id": row["member_record_id"], "own_use_key": row["own_use_key"],
        "request_sha256": row["request_sha256"], "Source39_quantity_adaptation_passed": row["Source39_quantity_adaptation_passed"],
        "Source62_preparation_passed": row["Source62_preparation_passed"], "Source62_refusal": copy.deepcopy(row["Source62_refusal"]),
        "Source59_request_validation_passed": row["Source59_request_validation_passed"],
        "material_thickness_applicability": copy.deepcopy(row.get("material_thickness_applicability")),
        "thickness_assessment_status": row.get("thickness_assessment_status"),
        "thickness_refusal": copy.deepcopy(row.get("thickness_refusal")),
        "input_object_sha256": row["normalized_candidate"]["input_object"]["object_sha256"],
        "context_sha256": row["normalized_candidate"]["context"]["context_sha256"],
        "five_fields": {key: pin(row["scientific_inputs"][key]) for key in ("request_raw", "original_input_raw", "supplement_raw")},
        "evidence_items": [{"record_id": key, **pin(raw)} for key, raw in row["scientific_inputs"]["evidence_items"]],
        "item_roles": [list(value) for value in row["scientific_inputs"]["item_roles"]],
        "owner_admitted": False} for row in bundle["requests"]]
