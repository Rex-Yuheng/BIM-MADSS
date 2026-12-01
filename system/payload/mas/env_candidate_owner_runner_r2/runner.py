"""One supervised successor owner; a finite qualified local execution queue.

Default preflight creates no entry/Store. --run is for the authorised normal
close/start handoff only. There is no HTTP execution channel or injected code.
"""
from __future__ import annotations

import argparse
from collections import deque
import json
import os
from pathlib import Path
import sys
import threading
import time

from . import fixed_runtime as runtime
from .existing_project import ExistingProjectReports, install_existing_project_guard, REPORT_OUTPUT_ROOT
from live_status import LiveStatusServer
from business_read_tools import INPUT_DESCRIPTORS

MEMBERS = ("M-EW-CORE-002", "M-EW-INSL-002", "M-EW-INSL-003", "M-EW-INSL-004")
STATUS_PORT = 44909
# Original owner plus the normally closed failed start in
# ACTUAL_SUCCESSOR_STDOUT_R1.jsonl (1736 bytes, SHA256 5faf7fe189fd2064fe6a4360d423fdfe9012aa6523e43d3bed9577e133a7adda).
# A retry is a new constructor, never a reset of that observed history.
PRIOR_OBSERVED_STORE_CONSTRUCTORS = 2
PRIOR_FAILED_CANDIDATE_STARTS = 1


def emit(value):
    print(json.dumps(value, ensure_ascii=False, allow_nan=False, default=runtime.source_json_default), flush=True)


def original_report_bytes(value):
    def default(item):
        if type(item) is bytes:
            text = item.decode("utf-8", errors="strict")
            runtime.need(text.encode("utf-8") == item, "PUBLIC_REPORT_LOSSLESS_UTF8_REQUIRED")
            return text
        return runtime.source_json_default(item)
    return json.dumps(value, sort_keys=True, ensure_ascii=False, allow_nan=False,
        separators=(",", ":"), default=default).encode("utf-8")


def freeze_original_reports(project, reference, reports, output_pins):
    runtime.need(len(reports) == 2 and [r["consuming_path"] for r in reports] == ["path_a", "path_b"],
                 "EXACT_ORIGINAL_AB_REPORTS_REQUIRED")
    original = reports[0]["original_result_raw"]
    runtime.need(type(original) is bytes and reports[1]["original_result_raw"] == original
        and runtime.sha256(original) == reference["result_sha256"], "SAME_ORIGINAL_AB_BYTES_REQUIRED")
    runtime.need(all(r["reference"] == reference and r["read_admission"]["status"] == "current_accepted"
        and all(r[flag] is False for flag in runtime.READ_FALSE_FLAGS) for r in reports),
        "CURRENT_QUALIFIED_ORIGINAL_AB_READS_REQUIRED")
    material = [("result", original), ("reference", original_report_bytes(reference)),
        ("path_a", original_report_bytes(reports[0])), ("path_b", original_report_bytes(reports[1]))]
    runtime.need(not output_pins, "EMPTY_INTERNAL_OUTPUT_MAP_REQUIRED")
    frozen = []
    try:
        for _, raw in material:
            output_pins[REPORT_OUTPUT_ROOT / (runtime.sha256(raw) + ".json")] = (len(raw), runtime.sha256(raw))
        for role, raw in material:
            path = REPORT_OUTPUT_ROOT / (runtime.sha256(raw) + ".json")
            try:
                with path.open("xb") as stream:
                    runtime.need(stream.write(raw) == len(raw), "ORIGINAL_REPORT_EXCLUSIVE_WRITE_INCOMPLETE")
                    stream.flush()
                    os.fsync(stream.fileno())
            except FileExistsError:
                pass
            runtime.need(project.inputs.read(path, digest=runtime.sha256(raw), size=len(raw)) == raw,
                         "ORIGINAL_REPORT_READBACK_MISMATCH")
            frozen.append({"role": role, "relative_path": path.relative_to(runtime.WORKSPACE).as_posix(),
                "bytes": len(raw), "sha256": runtime.sha256(raw)})
    finally:
        output_pins.clear()
    return frozen


def load_original_extf(project):
    descriptors = INPUT_DESCRIPTORS["EXTF"]
    pinned = {}
    for role in ("result", "path_a", "path_b"):
        pin = descriptors[role]
        pinned[role] = project.inputs.read(runtime.WORKSPACE / pin["relative_path"],
            digest=pin["sha256"], size=pin["bytes"])
    a, b = (json.loads(pinned[key]) for key in ("path_a", "path_b"))
    reference = a["reference"]
    runtime.need(reference == b["reference"] and reference["result_sha256"] == runtime.sha256(pinned["result"]),
                 "ORIGINAL_EXTF_EXACT_REFERENCE_JOIN_REQUIRED")
    return reference, pinned["result"]


def read_original_rows(project, extf):
    observation = project.read()
    reference, raw = extf
    for path in ("path_a", "path_b"):
        report = runtime.read_original_report(existing_original_entry=project.entry, reference=reference,
            consuming_path=path, jsonschema_version=project.jsonschema_version,
            source_selection=runtime.SOURCE_SELECTION)
        runtime.need(report["original_result_raw"] == raw, "ORIGINAL_EXTF_BYTES_CHANGED")
        obj = runtime.strict_json(raw)["facts"]["ENV_result"]["objects"][0]
        metric = obj["cumulative_excluding_D"]
        observation["reports"].append({"role": "EXTF", "consuming_path": path, "status": "ok",
            "reference": reference, "result_bytes": len(raw), "result_sha256": runtime.sha256(raw),
            "original_result_bytes_equal": True, "value_lexeme": str(metric["value"]), "unit": metric["unit"],
            "read_admission": report["read_admission"], **{flag: report[flag] for flag in runtime.READ_FALSE_FLAGS}})
    runtime.need(len(observation["reports"]) == 8 and all(r["status"] == "ok" for r in observation["reports"]),
                 "ALL_EIGHT_ORIGINAL_REPORTS_REQUIRED")
    return observation


def fixed_preflight():
    from env_candidate_execution_seam.owner_source_successor_r2.owner_binding import prepare_owner_use_preflight
    return prepare_owner_use_preflight()


def observe_normal_stop(stop):
    """Owned stdin has one normal-close command, never an execution channel."""
    for line in sys.stdin:
        if line.rstrip("\r\n") == "stop-normal-owner":
            stop.set()
            return


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", action="store_true")
    parser.add_argument("--watch", action="store_true")
    parser.add_argument("--interval", type=int, default=30)
    args = parser.parse_args(argv)
    runtime.need(args.interval > 0 and (not args.watch or args.run), "POSITIVE_INTERVAL_AND_RUN_FOR_WATCH_REQUIRED")
    sys.dont_write_bytecode = True
    preflight = project = live = None
    exit_code, starts = 2, 0
    try:
        preflight = fixed_preflight()
        # Contract: retains exact Source/request/owner/archive/Root descriptors.
        # The fixed public factory already prepared and retained its descriptors.
        preflight.replay()
        from env_candidate_execution_seam.owner_source_successor_r2.adapter.request_preparation import load_prepared_env_candidate_owner_inputs
        from env_candidate_execution_seam.owner_source_successor_r2.adapter.api import execute_env_candidate_on_original_entry
        queue = deque((member, load_prepared_env_candidate_owner_inputs(member_record_id=member)) for member in MEMBERS)
        runtime.need(len({runtime.sha256(bundle["scientific_inputs"]["request_raw"]) for _, bundle in queue}) == 4,
                     "FOUR_DISTINCT_QUALIFIED_REQUESTS_REQUIRED")
        if not args.run:
            emit({"operation": "four_candidate_owner_preflight", "status": "prepared_not_executed",
                "queue_members": list(MEMBERS), "Store_constructor_calls": 0, "ENV_calls": 0})
            return 0
        REPORT_OUTPUT_ROOT.mkdir(exist_ok=True)
        output_pins = {}
        counters, trace = install_existing_project_guard(report_output_pins=output_pins)
        live = LiveStatusServer(STATUS_PORT)
        live.start()  # An occupied prior-owner port stops before any Store call.
        project = ExistingProjectReports(trace_sql=trace, source_selection=runtime.SOURCE_SELECTION)
        project.open()
        runtime.need(project.reason is None and project.entry is not None and project.loader is not None,
                     project.reason or "GENUINE_SUCCESSOR_ORIGINAL_PROJECT_ENTRY_REQUIRED")
        extf = load_original_extf(project)
        read_original_rows(project, extf)
        emit({"operation": "successor_original_owner_start", "status": "ready", "pid": os.getpid(),
            "new_python_entry_object": True, "normal_lifecycle_successor": True,
            "Store_constructor_calls_this_process": project.constructor_calls,
            "prior_observed_Store_constructors": PRIOR_OBSERVED_STORE_CONSTRUCTORS,
            "prior_failed_candidate_starts": PRIOR_FAILED_CANDIDATE_STARTS,
            "old_owner_close_observation": "not_observed",
            "preceding_failed_successor_close_returned": True,
            "effects": project.effects(), "connection_observations": counters})
        results = []
        stop = threading.Event()
        stop_listener_started = False
        while True:
            while queue:
                preflight.replay()
                member, bundle = queue.popleft()
                before = project.owner._db.total_changes
                starts += 1
                returned = execute_env_candidate_on_original_entry(existing_original_entry=project.entry,
                    normal_loader=project.loader, scientific_inputs=bundle["scientific_inputs"], candidate=bundle["candidate"])
                runtime.need(returned.get("status") == "current_accepted_owner_result", "QUALIFIED_CANDIDATE_RESULT_REQUIRED")
                reference = returned["reference"]
                reports = [runtime.read_original_report(existing_original_entry=project.entry, reference=reference,
                    consuming_path=path, source_selection=runtime.SOURCE_SELECTION) for path in ("path_a", "path_b")]
                frozen = freeze_original_reports(project, reference, reports, output_pins)
                preflight.replay()
                rows = read_original_rows(project, extf)
                result = {"operation": "qualified_candidate_original_result", "member_record_id": member,
                    "reference": reference, "rows": returned["results"], "original_files": frozen,
                    "Store_total_changes_before": before, "Store_total_changes_after": project.owner._db.total_changes,
                    "source_start_calls_this_process": starts, "original_eight_reads_unchanged": True}
                results.append(result)
                emit(result)
            observation = read_original_rows(project, extf)
            observation["effects"].update(Source61_start_calls_by_driver=starts,
                ENV_called_scope="current_report_read_observation",
                prior_observed_Store_constructors=PRIOR_OBSERVED_STORE_CONSTRUCTORS,
                prior_failed_candidate_starts=PRIOR_FAILED_CANDIDATE_STARTS,
                normal_lifecycle_successor=True, original_four_results_recomputed=False)
            published = {"operation": "four_candidate_owner_read_observation", "status": "ok",
                "results": [{"tool": "owner-read", "status": "ok", "output": observation}],
                "formal_search_enabled": False, "scientific_execution": "four_qualified_requests_finished_reads_only",
                "connection_observations": dict(counters)}
            live.publish(published)
            emit({"operation": "four_candidate_queue_checkpoint", "completed": len(results),
                "remaining": len(queue), "source_start_calls_this_process": starts,
                "original_eight_reports": 8, "connection_observations": dict(counters)})
            exit_code = 0
            if not args.watch:
                break
            if not stop_listener_started:
                threading.Thread(target=observe_normal_stop, args=(stop,), daemon=True).start()
                stop_listener_started = True
            if stop.wait(args.interval):
                emit({"operation": "owned_stdin_normal_close_requested", "source_start_calls_this_process": starts})
                break
    except KeyboardInterrupt:
        emit({"operation": "successor_owner_interrupted", "source_start_calls_this_process": starts})
        exit_code = 0
    except Exception as error:
        emit({"operation": "four_candidate_owner_preflight_or_run", "status": "unavailable",
            "reason": str(error), "exception_type": type(error).__name__,
            "Store_constructor_calls": 0 if project is None else project.constructor_calls,
            "source_start_calls_this_process": starts})
    finally:
        safe_to_release = project is None or project.owner is None
        if project is not None:
            try:
                closed = project.close()
                emit(closed)
                safe_to_release = project.owner is None or (closed["close_error"] is None
                    and closed["owner_close_returned"] is True and closed["owner_close_unknown"] is False)
            except Exception as error:
                emit({"operation": "existing_original_owner_close", "status": "unavailable",
                    "reason": str(error), "owner_close_unknown": True})
                safe_to_release = False
            if not safe_to_release:
                exit_code = 2
                if live is not None:
                    live.publish({"operation": "existing_original_owner_close", "status": "unavailable",
                        "owner_close_returned": False, "owner_close_unknown": True,
                        "reason": "NORMAL_OWNER_CLOSE_UNCONFIRMED_INPUTS_RETAINED"})
                emit({"operation": "normal_close_supervision", "status": "unavailable",
                    "reason": "NORMAL_OWNER_CLOSE_UNCONFIRMED_INPUTS_RETAINED",
                    "successor_start_allowed": False, "input_descriptors_closed": False})
                # Keep descriptor custody and supervision. No forced termination,
                # new constructor, hidden cleanup, or claimed EOF after unknown close.
                while True:
                    try:
                        time.sleep(5)
                    except KeyboardInterrupt:
                        pass
        if preflight is not None:
            preflight.close()
        if live is not None:
            live.close()
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
