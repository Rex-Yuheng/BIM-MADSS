"""One serial original-Owner loop with an explicit historical compatibility mode.

Current applications open their qualified project without a task freeze or
historical report prerequisite. The persistence profile alone selects the
unchanged historical eight-reference and ECO-save behavior.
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
from env_candidate_owner_runner_r2.runner import observe_normal_stop
from live_status import LiveStatusServer
from .http import canonical
from .http_persistence_r1 import PersistenceFreezeHttpServer


def run_owner_lifecycle(argv=None, *, ports):
    # Local, explicit dependencies: no mutation of imported module globals.
    ExistingProjectReports = ports.project_factory
    PersistenceFreezeHttpServer = ports.transport_factory
    LiveStatusServer = ports.live_factory
    install_existing_project_guard = ports.install_guard
    emit = ports.emit
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", action="store_true")
    parser.add_argument("--watch", action="store_true")
    parser.add_argument("--interval", type=int, default=30)
    parser.add_argument("--prior-owner-constructors", type=int, default=0)
    args = parser.parse_args(argv)
    if args.interval <= 0 or args.prior_owner_constructors < 0 or args.watch and not args.run:
        raise ValueError("VALID_REGISTERED_OWNER_LIFECYCLE_ARGUMENTS_REQUIRED")
    sys.dont_write_bytecode = True

    project = live = transport = registered = admission = None
    prepared_inputs = []
    starts = 0
    stop = threading.Event()
    bind_normal_stop = getattr(ports, 'bind_normal_stop', None)
    if bind_normal_stop is not None:
        bind_normal_stop(stop)
    exit_code = 2
    current_freeze_id = None
    legacy = ports.legacy_persistence
    eco_saves = 0
    resource_close_error = None
    try:
        if legacy:
            from .inputs import prepare_actual_start_inputs, document
            from .current_reuse_read import read_selected_member_reports
            from .scientific_input_reuse import inspect_scientific_input_reuse
            from .registered_current_use_r1 import RegisteredCurrentUse
            from eco_result_persistence_r1 import LocalProjectECOResultEntry
            from eco_result_persistence_r1.admission import PersistenceAdmission
            from .owner_store import LocalProjectPathBFreezeEntry
            from .runner import digest, transport_read
            from env_candidate_owner_runner_r2.runner import load_original_extf, read_original_rows

            initial = prepare_actual_start_inputs(workspace=runtime.WORKSPACE)
            prepared_inputs.append(initial)
            initial.replay()
            input_hash = digest(canonical(initial.actual_inputs))
            # Original Git/custody validation precedes the existing single-owner
            # audit guard. Subsequent replay uses the retained original handles.
            registered = RegisteredCurrentUse(runtime.WORKSPACE)
            registered.replay()
            emit({"operation": "registered_current_use_preflight", "status": "prepared_not_executed",
                "input_sha256": input_hash, "registration": registered.receipt(),
                "Store_constructor_calls": 0, "Start_B_started": False, "ENV_calls": 0})
            # Fixed Root acceptance and exact original observation precede every
            # listener and Store constructor. Source alone never grants this use.
            admission = PersistenceAdmission().load()
            persistence_preflight = admission.preflight_original_observation()
            runtime.need(admission.receipt["observation"]["freeze_id"] == input_hash,
                         "ECO_PERSISTENCE_PREFLIGHT_FREEZE_MISMATCH")
            emit({"operation": "eco_original_observation_persistence_preflight",
                  **persistence_preflight, "ENV_calls": 0, "Host_calls": 0})
        if not args.run:
            return 0
        # Both exclusive listeners bind before the single original constructor.
        live, transport = LiveStatusServer(44909), PersistenceFreezeHttpServer()
        live.start()
        transport.start()
        counters, trace = install_existing_project_guard()
        project = ExistingProjectReports(trace_sql=trace, source_selection=runtime.SOURCE_SELECTION)
        project.open()
        ports.project_opened(project)
        runtime.need(project.reason is None and project.entry is not None,
                     project.reason or "GENUINE_ORIGINAL_PROJECT_ENTRY_REQUIRED")
        if legacy:
            entry = LocalProjectPathBFreezeEntry(existing_original_entry=project.entry)
            eco_entry = LocalProjectECOResultEntry(existing_original_entry=project.entry, admission=admission)
            persistence_observation = admission.receipt["observation"]
            result_id = persistence_observation["result_ref"]["sha256"]
            eco_saves = 0

        def publish_eco_readback():
            admission.replay()
            before = project.owner._db.total_changes
            value = eco_entry.read_original_result(result_id=result_id,
                expected_freeze_id=persistence_observation["freeze_id"])
            runtime.need(project.owner._db.total_changes == before and
                value["effects"]["read_only"] is True and
                value["effects"]["Store_written"] is False,
                "ECO_PERSISTENCE_RECOVERY_MUST_BE_READ_ONLY")
            transport.publish_eco(canonical(value), 200 if value["status"] in ("saved", "not_saved") else 503)
            return value

        def process_eco_command(command):
            nonlocal eco_saves
            admission.replay()
            runtime.need(command["freeze_id"] == current_freeze_id == persistence_observation["freeze_id"] and
                command["project_context_id"] == persistence_observation["project_context_id"] and
                command["result_sha256"] == result_id,
                "ECO_PERSISTENCE_COMMAND_OUTSIDE_EXACT_ORIGINAL_OBSERVATION")
            before = project.owner._db.total_changes
            value = eco_entry.save_original_result(command_raw=canonical({
                "request_id": command["request_id"], "expected_freeze_id": command["freeze_id"],
                "expected_result_sha256": command["result_sha256"]}))
            after = project.owner._db.total_changes
            runtime.need(after - before == value["effects"]["row_writes"],
                         "ECO_PERSISTENCE_SAVE_EXACT_ROW_EFFECT_REQUIRED")
            if value["status"] == "saved":
                eco_saves += 1
                readback = publish_eco_readback()
                runtime.need(readback["original_result_raw_utf8"] == value["original_result_raw_utf8"] and
                    readback["result_sha256"] == result_id,
                    "ECO_PERSISTENCE_ORIGINAL_READBACK_CHANGED")
            emit({"operation": "eco_original_observation_save_and_readback", "status": value["status"],
                "request_id": command["request_id"], "freeze_id": command["freeze_id"],
                "result_sha256": result_id, "stored_bytes": value.get("stored_bytes"),
                "idempotent_replay": value.get("idempotent_replay"),
                "Store_total_changes_before": before, "Store_total_changes_after": after,
                "effects": value["effects"], "connection_observations": dict(counters)})
            return 200 if value["status"] == "saved" else 503, canonical(value)

        if legacy:
            extf = load_original_extf(project)
            read_original_rows(project, extf)

        def publish_registered(saved, prepared):
            nonlocal current_freeze_id
            prepared.replay()
            registered.replay()
            original_saved_raw = saved["original_saved_raw"]
            base = json.loads(transport_read(saved, matching={"status": "checking", "result_references": []}))
            before = project.owner._db.total_changes
            reports, projection_reports, observations = read_selected_member_reports(
                existing_original_entry=project.entry, actual_inputs=prepared.actual_inputs,
                retained_evidence=prepared.evidence,
                read_original_report=lambda **kwargs: runtime.read_original_report(
                    **kwargs, source_selection=runtime.SOURCE_SELECTION))
            science = inspect_scientific_input_reuse(prepared.actual_inputs,
                original_reports=reports, retained_evidence=prepared.evidence)
            runtime.need(science["scientific_status"] == "all_kernel_operands_and_event_rules_equal",
                         "CURRENT_REGISTERED_INPUT_SCIENTIFIC_DIFFERENCE")
            projection = registered.project(base, owner_reports=projection_reports)
            runtime.need(project.owner._db.total_changes == before,
                         "REGISTERED_CURRENT_USE_PROJECTION_MUST_NOT_WRITE")
            proposal_raw = registered.attachment_request_raw()
            proposal = document(proposal_raw)
            runtime.need(len(proposal["result_references"]) == 8 and
                proposal["freeze_id"] == saved["freeze_id"] and
                proposal["input_sha256"] == saved["input_sha256"],
                "EXACT_REGISTERED_EIGHT_REFERENCE_REQUEST_REQUIRED")
            # The existing original entry alone writes the immutable link and
            # operation. It never changes the saved freeze or any ENV record.
            attached = entry.attach_result_references(request_raw=proposal_raw)
            after_attach = project.owner._db.total_changes
            reread = entry.read_freeze(freeze_id=saved["freeze_id"])
            runtime.need(reread["original_saved_raw"] == original_saved_raw and
                reread["saved_record_sha256"] == saved["saved_record_sha256"] and
                reread["original_reference_record_raw"] == proposal_raw and
                reread["result_references"] == proposal["result_references"] and
                project.owner._db.total_changes == after_attach,
                "REGISTERED_ORIGINAL_FREEZE_AND_EIGHT_REFERENCE_READBACK_REQUIRED")
            runtime.need(after_attach - before == (0 if attached["idempotent_replay"] else 2),
                         "REGISTERED_REFERENCE_APPEND_EXACT_ROW_EFFECT_REQUIRED")
            prepared.replay()
            registered.replay()
            binding = {"status": "qualified_current_exact_frozen_selected_component",
                "scientific_input_status": science["scientific_status"],
                "explicit_member_count": 8, "current_owner_read_count": len(observations),
                "originals_recomputed": False, "qualification_issued": False,
                "existing_owner_qualification_registered": True,
                "scientific_input_change_requires_recalculation": False,
                "reference_record_sha256": reread["reference_record_sha256"],
                "root_registration_reference": projection["root_registration_reference"],
                "owner_qualification_reference": projection["owner_qualification_reference"],
                "remaining_boundary": "REAL_HOST_PREVIEW_NOT_ESTABLISHED_BY_SOURCE_OR_HTTP_DISPLAY"}
            inspection = {"numeric_projection": projection,
                "scientific_input_reuse": science, "owner_read_observations": observations,
                "current_result_binding": binding,
                "registered_current_use": registered.receipt(),
                "matching": {"status": binding["status"],
                    "result_references": reread["result_references"],
                    "scientific_inputs_equal": True,
                    "administrative_differences_are_not_scientific_changes": True,
                    "old_results_automatically_rebound": False}}
            raw = transport_read(reread, matching=inspection["matching"], reuse_inspection=inspection)
            transport.publish_reuse_request(None)
            transport.publish(raw)
            current_freeze_id = saved["freeze_id"]
            emit({"operation": "registered_current_frozen_reference_append_and_readback",
                "status": binding["status"], "freeze_id": current_freeze_id,
                "input_sha256": saved["input_sha256"], "saved_record_sha256": saved["saved_record_sha256"],
                "original_saved_bytes_equal": True, "exact_original_result_bytes_equal": True,
                "reference_record_sha256": reread["reference_record_sha256"],
                "reference_record_bytes": len(proposal_raw), "reference_count": 8,
                "attachment_idempotent_replay": attached["idempotent_replay"],
                "Store_total_changes_before": before, "Store_total_changes_after": after_attach,
                "published_packet_bytes": len(raw), "published_packet_sha256": digest(raw),
                "projection_sha256": projection["projection_sha256"],
                "component": {key: projection["component"].get(key) for key in ("status", "V", "L", "H", "unit")},
                "read_effects": reread["effects"], "connection_observations": dict(counters),
                "ENV_calls": 0, "Start_B_started_by_projection": False, "Host_calls": 0})
            return raw

        if legacy:
            # The saved baseline already exists. A missing or changed one is not
            # silently created while activating the narrowly registered projection.
            saved = entry.read_freeze(freeze_id=input_hash)
            publish_registered(saved, initial)
            publish_eco_readback()
            emit({"operation": "registered_current_use_original_owner_started", "status": "ready", "pid": os.getpid(),
                "Store_constructor_calls_this_process": project.constructor_calls,
                "prior_observed_Store_constructors": args.prior_owner_constructors,
                "observed_Store_constructors_including_this_process": args.prior_owner_constructors + project.constructor_calls,
                "prior_failed_candidate_starts": 1, "prior_failed_current_reuse_readers": 1,
                "Source61_start_calls_this_process": 0, "original_four_results_recomputed": False,
                "ECO_calculation_calls_this_process": 0, "ECO_result_saves_this_process": eco_saves,
                "ECO_persistence_admission_ref": admission.admission_pin,
                "connection_observations": dict(counters)})
        else:
            observation = {"operation": "existing_original_owner_start", "status": "ready",
                "Store_constructor_calls_this_process": project.constructor_calls,
                "prior_observed_Store_constructors": args.prior_owner_constructors,
                "observed_Store_constructors_including_this_process": args.prior_owner_constructors + project.constructor_calls,
                "pid": os.getpid(), "effects": {"historical_freeze_required": False,
                    "historical_results_read_by_driver": False, "Start_B_started": False,
                    "owner_startup": {"project_id": project.entry.project["project_id"],
                        "scope": dict(project.entry.project["scope"]),
                        "project_scope_raw_sha256": hashlib.sha256(project.scope_raw).hexdigest(),
                        "owner_pid": os.getpid(),
                        "transport_instance_id": transport.current_design._transport_instance_id,
                        "original_owner_active": project.owner is not None and project.owner._db is not None,
                        "Store_constructor_calls": project.constructor_calls},
                    "startup_driver_ENV_calls": 0, "startup_driver_ECO_calls": 0,
                    "startup_driver_Host_calls": 0},
                "connection_observations": dict(counters)}
            live.publish(observation)
            emit(observation)
        threading.Thread(target=observe_normal_stop, args=(stop,), daemon=True).start()
        next_observation = 0
        while not stop.is_set():
            ports.owner_tick()
            if stop.is_set():break
            if legacy and time.monotonic() >= next_observation:
                registered.replay()
                eco_readback = publish_eco_readback()
                observation = read_original_rows(project, extf)
                observation["effects"].update(Source61_start_calls_by_driver=0,
                    ENV_called_scope="current_report_read_observation", Start_B_started=False,
                    Start_B_accept_calls_this_process=starts, current_freeze_id=current_freeze_id,
                    prior_observed_Store_constructors=args.prior_owner_constructors,
                    prior_failed_candidate_starts=1, prior_failed_current_reuse_readers=1,
                    normal_lifecycle_successor=True, original_four_results_recomputed=False,
                    ECO_calculation_calls_this_process=0, ECO_result_saves_this_process=eco_saves,
                    ECO_original_result_id=result_id, ECO_saved_status=eco_readback["status"])
                live.publish({"operation": "registered_current_use_owner_read_observation", "status": "ok",
                    "results": [{"tool": "owner-read", "status": "ok", "output": observation}],
                    "formal_search_enabled": False, "scientific_execution": "existing_results_reads_only",
                    "connection_observations": dict(counters)})
                next_observation = time.monotonic() + args.interval
            try:
                eco_command, eco_future = transport.eco_commands.get_nowait()
            except queue.Empty:
                pass
            else:
                try:
                    if not legacy:
                        eco_future.set_result((409, canonical({"status": "unavailable",
                            "reason": "HISTORICAL_PERSISTENCE_PROFILE_NOT_SELECTED",
                            "effects": {"Store_written": False, "Store_called": False}})))
                    else:
                        eco_future.set_result(process_eco_command(eco_command))
                except Exception as error:
                    reason = str(error)
                    eco_future.set_result((409 if any(word in reason for word in
                        ("CONFLICT", "CHANGED", "OUTSIDE", "MISMATCH")) else 422,
                        canonical({"status": "unavailable", "detail": reason,
                            "request_id": eco_command["request_id"],
                            "ENV_called": False, "ECO_called": False, "Host_called": False})))
                    emit({"operation": "eco_original_observation_save_refused", "reason": reason,
                        "request_id": eco_command["request_id"], "ENV_calls": 0, "ECO_calls": 0, "Host_calls": 0})
                next_observation = 0
                continue
            try:
                command, future = transport.commands.get(timeout=.2)
            except queue.Empty:
                if not args.watch:
                    break
                continue
            try:
                if not legacy:
                    future.set_result((409, canonical({"status": "unavailable",
                        "reason": "HISTORICAL_PERSISTENCE_PROFILE_NOT_SELECTED",
                        "effects": {"Store_written": False, "Store_called": False}})))
                    continue
                prepared = prepare_actual_start_inputs(workspace=runtime.WORKSPACE, request_id=command["request_id"])
                prepared_inputs.append(prepared)
                prepared.replay()
                expected = digest(canonical(prepared.actual_inputs))
                runtime.need(expected == current_freeze_id and
                    command.get("expected_input_sha256") in (None, expected),
                    "START_B_OUTSIDE_EXACT_REGISTERED_CURRENT_FREEZE")
                starts += 1
                accepted = entry.accept_start(request_raw=prepared.request_raw)
                reread = entry.read_freeze(freeze_id=accepted["freeze_id"])
                runtime.need(reread["original_saved_raw"] == accepted["original_saved_raw"],
                             "ORIGINAL_START_B_SAVED_BYTES_CHANGED")
                response = publish_registered(reread, prepared)
                future.set_result((200, response))
                next_observation = 0
            except Exception as error:
                reason = str(error)
                future.set_result((409 if any(word in reason for word in ("CONFLICT", "CHANGED", "OUTSIDE")) else 422,
                    canonical({"status": "unavailable", "detail": reason,
                        "request_id": command["request_id"], "ENV_called": False, "Host_called": False})))
                emit({"operation": "registered_current_use_start_b_refused", "reason": reason,
                    "request_id": command["request_id"], "ENV_calls": 0, "Host_calls": 0})
        exit_code = 0
    except KeyboardInterrupt:
        exit_code = 0
    except Exception as error:
        import traceback
        emit({"operation": "registered_current_use_owner_unavailable", "status": "unavailable", "reason": str(error),
            "traceback": "".join(traceback.format_exception(error)),
            "exception_type": type(error).__name__, "Store_constructor_calls_this_process":
                0 if project is None else project.constructor_calls, "ENV_calls": 0})
    finally:
        safe_to_release = project is None or project.owner is None
        if project is not None:
            try:
                if ports.project_closing is not None:
                    ports.project_closing()
            except BaseException as error:
                resource_close_error = error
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
        if admission is not None:
            admission.close()
        if registered is not None:
            registered.close()
        for prepared in prepared_inputs:
            prepared.close()
        if transport is not None:
            transport.close()
        if live is not None:
            live.close()
        if resource_close_error is not None:
            raise resource_close_error
    return exit_code


def main(argv=None):
    from material_pipeline_integration_r1.application_factory import main as application_main
    return application_main(argv, profile="persistence")


if __name__ == "__main__":
    raise SystemExit(main())
