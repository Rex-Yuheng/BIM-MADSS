"""Normal sole-owner successor for actual Start B input persistence.

No ENV queue, calculation, scientific admission, Host action or secondary Store.
The loopback handler enqueues closed commands; all Store calls occur here.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import queue
import sys
import threading
import time

from env_candidate_owner_runner_r2 import fixed_runtime as runtime
from env_candidate_owner_runner_r2.existing_project import ExistingProjectReports, install_existing_project_guard
from env_candidate_owner_runner_r2.runner import load_original_extf, read_original_rows, observe_normal_stop
from live_status import LiveStatusServer
from .http import FreezeHttpServer, canonical
from .owner_store import LocalProjectPathBFreezeEntry, PathBFreezeError


def emit(value):
    print(json.dumps(value, ensure_ascii=False, allow_nan=False,
                     default=runtime.source_json_default), flush=True)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def transport_read(saved, *, matching, reuse_inspection=None):
    """Preserve the owner's saved bytes and keep scientific matching separate."""
    raw = saved["original_saved_raw"]
    if type(raw) is not bytes or digest(raw) != saved["saved_record_sha256"]:
        raise ValueError("ORIGINAL_OWNER_SAVED_BYTE_HASH_MISMATCH")
    packet = {key: value for key, value in saved.items() if not isinstance(value, bytes)}
    packet["original_saved_raw_utf8"] = raw.decode("utf-8")
    packet["matching"] = matching
    packet["component"] = {"status": "unavailable", "V": None, "L": None, "H": None,
        "value_lexeme": None, "unit": "kgCO2eq", "range": None,
        "freeze_id": saved["freeze_id"], "input_sha256": saved["input_sha256"],
        "study_period_years": saved["actual_inputs"]["scenario"]["study_period_years"],
        "result_references": {"current": None, "lower": None, "upper": None},
        "additive_scope": {"status": "unavailable", "reason": "NO_QUALIFIED_COMMON_FROZEN_COMPONENT_SCOPE"},
        "reason": "FROZEN_INPUT_RESULT_AND_ENDPOINT_BINDINGS_INCOMPLETE"}
    if reuse_inspection is not None:
        projection = reuse_inspection["numeric_projection"]
        runtime.need(projection.get("fixture_only") is False and
            projection.get("schema_version") == "mas-frozen-numeric-display-projection/1.0-source" and
            all(projection.get(key) == saved[key] for key in
            ("freeze_id", "input_sha256", "saved_record_sha256")),
            "NUMERIC_PROJECTION_SAVED_FREEZE_MISMATCH")
        packet.update(reuse_inspection)
        packet["component"] = projection["component"]
    packet["effects"] = {**saved.get("effects", {}), "read_only": True,
        "request_triggers_owner_read": False, "ENV_called": False,
        "Store_called": False, "Store_written": False, "Start_B_started": False,
        "Host_called": False, "LLM_called": False, "formal_search_enabled": False}
    return canonical(packet)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", action="store_true")
    parser.add_argument("--watch", action="store_true")
    parser.add_argument("--interval", type=int, default=30)
    parser.add_argument("--prior-owner-constructors", type=int, default=3)
    args = parser.parse_args(argv)
    if args.interval <= 0 or args.prior_owner_constructors < 3 or args.watch and not args.run:
        raise ValueError("VALID_OWNER_LIFECYCLE_ARGUMENTS_REQUIRED")
    sys.dont_write_bytecode = True
    from .inputs import prepare_actual_start_inputs
    from .current_reuse_read import inspect_current_reuse
    from .inputs import fixed_pin, RUNTIME_RELATIVE, document

    project = live = transport = None
    prepared_inputs = []
    starts = 0
    stop = threading.Event()
    exit_code = 2
    current_freeze_id = None
    try:
        initial = prepare_actual_start_inputs(workspace=runtime.WORKSPACE)
        prepared_inputs.append(initial)
        initial.replay()
        input_hash = digest(canonical(initial.actual_inputs))
        emit({"operation": "actual_start_b_preflight", "status": "prepared_not_executed",
            "input_sha256": input_hash, "slot_count": len(initial.actual_inputs["slots"]),
            "Store_constructor_calls": 0, "Start_B_started": False, "ENV_calls": 0})
        if not args.run:
            return 0
        # Both exclusive loopback listeners bind before the one Store constructor.
        live, transport = LiveStatusServer(44909), FreezeHttpServer()
        live.start()
        transport.start()
        counters, trace = install_existing_project_guard()
        project = ExistingProjectReports(trace_sql=trace, source_selection=runtime.SOURCE_SELECTION).open()
        runtime.need(project.reason is None and project.entry is not None,
                     project.reason or "GENUINE_ORIGINAL_PROJECT_ENTRY_REQUIRED")
        entry = LocalProjectPathBFreezeEntry(existing_original_entry=project.entry)
        extf = load_original_extf(project)
        read_original_rows(project, extf)

        def publish_freeze(saved, prepared):
            nonlocal current_freeze_id
            prepared.replay()
            base = json.loads(transport_read(saved, matching={"status": "checking", "result_references": []}))
            request_pin = fixed_pin(RUNTIME_RELATIVE +
                "/mas/path_b_start_freeze_r1/CURRENT_FROZEN_ENV_OWNER_REUSE_REQUEST_PENDING_R1.json",
                73749, "9d2b9d29f0a8830363bfde781de499976ba47e509f28c7d013728d4585b0411b")
            request_raw = prepared.evidence.read(request_pin)
            before = project.owner._db.total_changes
            inspection = inspect_current_reuse(saved=base, prepared=prepared,
                existing_original_entry=project.entry, request_raw=request_raw, request_pin=request_pin,
                read_original_report=lambda **kwargs: runtime.read_original_report(
                    **kwargs, source_selection=runtime.SOURCE_SELECTION))
            runtime.need(project.owner._db.total_changes == before,
                         "CURRENT_REUSE_READ_MUST_NOT_WRITE_ORIGINAL_STORE")
            # A single concrete request covers the remaining real owning scope.
            # It is prepared DATA, not an issued qualification or auto grant.
            request = document(request_raw)
            same_request = all(request["binding"][key] == saved[key] for key in
                               ("freeze_id", "input_sha256", "saved_record_sha256"))
            inspection["current_result_binding"]["owner_request_ref"] = request_pin if same_request else None
            inspection["current_result_binding"]["owner_request_route"] = "/current-env-reuse-request.json" if same_request else None
            transport.publish_reuse_request(request_raw if same_request else None)
            raw = transport_read(saved, matching=inspection["matching"], reuse_inspection=inspection)
            transport.publish(raw)
            current_freeze_id = saved["freeze_id"]
            emit({"operation": "current_frozen_scientific_input_reuse_read", "status": inspection["current_result_binding"]["status"],
                "freeze_id": saved["freeze_id"], "saved_record_sha256": saved["saved_record_sha256"],
                "explicit_member_count": len(inspection["owner_read_observations"]),
                "scientific_status": inspection["scientific_input_reuse"]["scientific_status"],
                "Store_total_changes_before": before, "Store_total_changes_after": project.owner._db.total_changes,
                "ENV_calls": 0, "Host_calls": 0, "qualification_issued": False})
            return raw

        try:
            saved = entry.read_freeze(freeze_id=input_hash)
            publish_freeze(saved, initial)
            emit({"operation": "actual_start_b_restart_read", "status": "original_saved_bytes_replayed",
                "freeze_id": saved["freeze_id"], "saved_record_sha256": saved["saved_record_sha256"],
                "Start_B_started": False, "read_effects": saved["effects"]})
        except PathBFreezeError as error:
            if str(error) != "PATH_B_FREEZE_NOT_FOUND_IN_ORIGINAL_SCOPE":
                raise
            emit({"operation": "actual_start_b_restart_read", "status": "not_yet_saved",
                "input_sha256": input_hash, "Start_B_started": False})
        emit({"operation": "actual_start_b_original_owner_started", "status": "ready", "pid": os.getpid(),
            "Store_constructor_calls_this_process": project.constructor_calls,
            "prior_observed_Store_constructors": args.prior_owner_constructors,
            "observed_Store_constructors_including_this_process": args.prior_owner_constructors + project.constructor_calls,
            "prior_failed_candidate_starts": 1, "Source61_start_calls_this_process": 0,
            "original_four_results_recomputed": False, "connection_observations": dict(counters)})
        threading.Thread(target=observe_normal_stop, args=(stop,), daemon=True).start()
        next_observation = 0
        while not stop.is_set():
            if time.monotonic() >= next_observation:
                observation = read_original_rows(project, extf)
                observation["effects"].update(Source61_start_calls_by_driver=0,
                    ENV_called_scope="current_report_read_observation", Start_B_started=False,
                    Start_B_accept_calls_this_process=starts,
                    current_freeze_id=current_freeze_id,
                    prior_observed_Store_constructors=args.prior_owner_constructors,
                    prior_failed_candidate_starts=1, normal_lifecycle_successor=True,
                    original_four_results_recomputed=False)
                live.publish({"operation": "actual_start_b_owner_read_observation", "status": "ok",
                    "results": [{"tool": "owner-read", "status": "ok", "output": observation}],
                    "formal_search_enabled": False, "scientific_execution": "existing_results_reads_only",
                    "connection_observations": dict(counters)})
                next_observation = time.monotonic() + args.interval
            try:
                command, future = transport.commands.get(timeout=.2)
            except queue.Empty:
                if not args.watch:
                    break
                continue
            try:
                prepared = prepare_actual_start_inputs(workspace=runtime.WORKSPACE, request_id=command["request_id"])
                prepared_inputs.append(prepared)
                prepared.replay()
                expected = digest(canonical(prepared.actual_inputs))
                if command.get("expected_input_sha256") not in (None, expected):
                    raise ValueError("START_B_EXPECTED_INPUT_CHANGED")
                before = project.owner._db.total_changes
                starts += 1
                saved = entry.accept_start(request_raw=prepared.request_raw)
                after_accept = project.owner._db.total_changes
                reread = entry.read_freeze(freeze_id=saved["freeze_id"])
                runtime.need(reread["original_saved_raw"] == saved["original_saved_raw"]
                    and project.owner._db.total_changes == after_accept,
                    "ORIGINAL_FREEZE_SAVED_READBACK_BYTES_OR_READ_EFFECT_MISMATCH")
                response = publish_freeze(reread, prepared)
                future.set_result((200, response))
                emit({"operation": "actual_start_b_accepted_saved_readback", "status": "actual_inputs_frozen",
                    "request_id": command["request_id"], "freeze_id": saved["freeze_id"],
                    "input_sha256": saved["input_sha256"], "saved_record_sha256": saved["saved_record_sha256"],
                    "idempotent_replay": saved["idempotent_replay"],
                    "Store_total_changes_before": before, "Store_total_changes_after": after_accept,
                    "original_saved_bytes_equal": True, "ENV_calls": 0, "Host_calls": 0,
                    "connection_observations": dict(counters)})
                next_observation = 0
            except Exception as error:
                reason = str(error)
                future.set_result((409 if "CONFLICT" in reason or "CHANGED" in reason else 422,
                    canonical({"status": "unavailable", "detail": reason,
                        "request_id": command["request_id"], "ENV_called": False, "Host_called": False})))
                emit({"operation": "actual_start_b_refused", "reason": reason,
                    "request_id": command["request_id"], "ENV_calls": 0, "Host_calls": 0})
        exit_code = 0
    except KeyboardInterrupt:
        exit_code = 0
    except Exception as error:
        emit({"operation": "actual_start_b_owner_unavailable", "status": "unavailable", "reason": str(error),
            "exception_type": type(error).__name__, "Store_constructor_calls_this_process":
                0 if project is None else project.constructor_calls, "ENV_calls": 0})
    finally:
        safe_to_release = project is None or project.owner is None
        if project is not None:
            closed = project.close()
            emit(closed)
            safe_to_release = project.owner is None or (closed["close_error"] is None
                and closed["owner_close_returned"] is True and closed["owner_close_unknown"] is False)
        if not safe_to_release:
            emit({"operation": "normal_close_supervision", "reason": "NORMAL_OWNER_CLOSE_UNCONFIRMED_INPUTS_RETAINED",
                "successor_start_allowed": False, "input_descriptors_closed": False})
            while True:
                try:
                    time.sleep(1)
                except KeyboardInterrupt:
                    pass
        for prepared in prepared_inputs:
            prepared.close()
        if transport is not None:
            transport.close()
        if live is not None:
            live.close()
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
