"""Read the eight explicitly frozen originals through the existing sole owner.

This adapter distinguishes scientific equality from the remaining scoped use
binding. It performs no ENV execution, admission, Start B or reference write.
The frozen packages, original bytes and retained R7 pins select the members;
neither numeric value nor a filesystem search selects evidence.
"""
from __future__ import annotations

import copy

from env_candidate_owner_runner_r2.runner import original_report_bytes

from . import inputs as i
from .scientific_input_reuse import inspect_scientific_input_reuse
from .frozen_numeric_projection_r1 import project_current_frozen_owner_return

PROOF_PIN = i.fixed_pin(i.RUNTIME_RELATIVE +
    "/mas/path_b_start_freeze_r1/SCIENTIFIC_INPUT_REUSE_PROOF_R1.json", 253312,
    "03154916d97f2d8750391039dc2bd904a603f51e899d6e751fa6b6bfdd703003")


def normalize_owner_report(report):
    """Losslessly transport the normal immutable Python carrier, without pickle."""
    original = report["original_result_raw"]
    i.need(type(original) is bytes, "ORIGINAL_OWNER_RESULT_BYTES_REQUIRED")
    view_raw = original_report_bytes(report)
    public = i.document(view_raw)
    i.need(public["original_result_raw"].encode("utf-8") == original,
           "LOSSLESS_NORMAL_OWNER_RESULT_TRANSPORT_REQUIRED")
    return {**public, "original_result_raw": original}, view_raw


def read_selected_member_reports(*, existing_original_entry, actual_inputs,
                                retained_evidence, read_original_report):
    i.validate_actual_inputs(actual_inputs)
    ranges = i.document(retained_evidence.read(i.RANGES_PIN))
    reports, projection_reports, observations = [], [], []
    for slot in actual_inputs["slots"]:
        role_rows = [row for row in ranges["rows"] if row["role"] == slot["role"]]
        i.need(len(role_rows) == 1, "EXACT_RETAINED_ROLE_PACKAGE_REQUIRED")
        candidates = role_rows[0]["candidate_package"]["candidates"]
        for selected in slot["selected_package"]["members"]:
            hits = [row for row in candidates if
                    row["member_record_id"] == selected["member_record_id"]]
            i.need(len(hits) == 1, "EXPLICIT_FROZEN_MEMBER_ORIGINAL_REQUIRED")
            member = hits[0]
            provenance = member["provenance"]
            if "original_files" in provenance:
                pins = [p for p in provenance["original_files"] if p["role"] == "result"]
            else:
                pins = [p for p in ranges["custody"]["files"] if
                        p["sha256"] == provenance["original_result_pin"]["sha256"]]
            i.need(len(pins) == 1, "ONE_EXACT_ORIGINAL_RESULT_PIN_REQUIRED")
            original = retained_evidence.read(pins[0])
            reference = member["reference"]
            i.need(i.sha(original) == reference["result_sha256"],
                   "REGISTERED_ORIGINAL_RESULT_HASH_MISMATCH")
            report = read_original_report(existing_original_entry=existing_original_entry,
                reference=reference, consuming_path="path_b")
            i.need(report["original_result_raw"] == original and
                   report["reference"] == reference and
                   report.get("read_admission", {}).get("status") == "current_accepted",
                   "CURRENT_NORMAL_ORIGINAL_OWNER_READ_REQUIRED")
            # The original normal read is preserved as a view; only the binary
            # result is encoded losslessly to construct its JSON transport pin.
            report, view_raw = normalize_owner_report(report)
            view_pin = {"record_id": "normal-owner-path-b-read:" + i.sha(view_raw),
                        "bytes": len(view_raw), "sha256": i.sha(view_raw)}
            projection_reports.append({"reference": copy.deepcopy(reference),
                "original_result_raw": original,
                "owner_read": {"reference": view_pin, "raw": view_raw}})
            reports.append({**report, "role": slot["role"],
                            "member_record_id": selected["member_record_id"]})
            observations.append({"role": slot["role"],
                "member_record_id": selected["member_record_id"],
                "reference": copy.deepcopy(reference), "result_bytes": len(original),
                "original_result_bytes_equal": True, "consuming_path": "path_b",
                "read_admission": copy.deepcopy(report["read_admission"]),
                "owner_read_reference": view_pin})
    i.need(len(reports) == sum(len(s["selected_package"]["members"])
                              for s in actual_inputs["slots"]),
           "COMPLETE_EXPLICIT_FROZEN_MEMBER_READS_REQUIRED")
    retained_evidence.replay()
    return reports, projection_reports, observations


def inspect_current_reuse(*, saved, prepared, existing_original_entry, read_original_report,
                          request_raw, request_pin):
    reports, projection_reports, observations = read_selected_member_reports(
        existing_original_entry=existing_original_entry, actual_inputs=prepared.actual_inputs,
        retained_evidence=prepared.evidence, read_original_report=read_original_report)
    proof = inspect_scientific_input_reuse(prepared.actual_inputs,
        original_reports=reports, retained_evidence=prepared.evidence)
    # No actual post-freeze owner return has been supplied. A pure numeric
    # adapter is connected, but it cannot promote the old G28 read-only scope.
    original_proof = prepared.evidence.read(PROOF_PIN)
    def record(raw, pin):
        return {"reference": {"record_id": pin["relative_path"],
                "bytes": pin["bytes"], "sha256": pin["sha256"]}, "raw": raw}
    numeric = project_current_frozen_owner_return(saved, owner_reports=projection_reports,
        scientific_proof=record(original_proof, PROOF_PIN),
        request_record=record(request_raw, request_pin), owner_return_record=None)
    equal = proof["scientific_status"] == "all_kernel_operands_and_event_rules_equal"
    binding = {"status": "pending_scoped_owner_return" if equal else "scientific_differences_present",
        "scientific_input_status": proof["scientific_status"],
        "explicit_member_count": len(reports), "current_owner_read_count": len(observations),
        "required_uses": ["current_frozen_input_reuse", "slot_numeric_ranges", "mas_display_sum"],
        "originals_recomputed": False, "qualification_issued": False,
        "scientific_input_change_requires_recalculation": not equal,
        "remaining_boundary": "G28_READ_EXISTING_SEALED_RESULT_ONLY_DOES_NOT_GRANT_CURRENT_FREEZE_RANGE_OR_SUM"}
    return {"scientific_input_reuse": proof, "owner_read_observations": observations,
            "current_result_binding": binding, "numeric_projection": numeric,
            "matching": {"status": binding["status"], "result_references": [],
                         "scientific_inputs_equal": equal,
                         "administrative_differences_are_not_scientific_changes": True,
                         "old_results_automatically_rebound": False}}
