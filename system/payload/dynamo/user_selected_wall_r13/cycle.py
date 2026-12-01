"""Original HTTP/Owner cycle; strict published read validation is explicitly injected."""
import time

from .contracts import (canonical, document, need, owner_from_read, owner_transport, pin, preparation,
                        reason, same_pin, unavailable_display)

PENDING_SECONDS = 45
POLL_SECONDS = 1


class _PendingWait(Exception):
    def __init__(self, phase):
        super().__init__("FEEDBACK_REQUEST_STILL_PENDING_NOT_REPOSTED")
        self.phase = phase


def _cycle(fresh_raw, *, transport, source_guard, native_guard, colour_map, request_id, fixture, read_validator, resume=None, read_only=False):
    trace = {"capture_prepare_sent": False, "execute_sent": False, "read_sent": False,
             "request_id": request_id, "HTTP_status_by_phase": {}, "direct_Store_calls": 0, "direct_ENV_calls": 0,
             "model_writes": 0, "RVT_saved": False, "Path_B_requested": False,
             "LLM_called": False, "owner_effects": None, "owner_execution_outcome": "not_requested",
             "capture_prepare_sent_this_call": False, "execute_sent_this_call": False}
    prepared = owner = owner_raw = transport_failure_phase = None
    try:
        need(type(read_only) is bool and (not read_only or resume is not None),
             "FEEDBACK_READ_ONLY_REQUIRES_ORIGINAL_INTENT")
        def guard():
            source_guard()
            native_guard()
        def send(operation, raw=None, *, phase):
            nonlocal transport_failure_phase
            try:
                return transport.send(operation, raw)
            except Exception:
                # A missing transport response is not an Owner refusal. Retain
                # the real error and allow the original intent to query only.
                transport_failure_phase = phase
                raise
        def acknowledge(value):
            # The existing Owner queues this exact POST and returns this public
            # envelope. A capture byte payload has null IDs in that envelope;
            # any IDs supplied by the Owner must still name this same intent.
            need(type(value) is dict and set(value) == {"schema_version", "status", "request_id", "wall_unique_id", "reason"}
                 and value.get("schema_version") == "mas-current-design-read-transport/0.1-source"
                 and value.get("status") == "pending"
                 and value.get("reason") == "CURRENT_DESIGN_IN_FLIGHT_RETRY_SAME_IDENTITY"
                 and value.get("request_id") in (None, request_id)
                 and value.get("wall_unique_id") in (None, document(fresh_raw)["observation"]["wall"]["unique_id"]),
                 "FEEDBACK_ORIGINAL_202_ACKNOWLEDGEMENT_REQUIRED")
        def unpublished(status, value, phase):
            if phase not in ("capture_preparation", "owner_execution") or status != 503:
                return False
            operation = "capture" if phase == "capture_preparation" else "execute"
            if trace["HTTP_status_by_phase"].get(operation) != 202:
                return False
            fields = {"schema_version", "status", "reason", "request_id", "capture_raw_utf8", "owner_raw_utf8",
                      "capture_pin", "owner_pin", "preparation", "effects"}
            effect_names = {"ENV_called", "ECO_called", "Store_called", "Store_written", "Host_called",
                            "Start_B_started", "Agent_called", "LLM_called", "formal_search_enabled"}
            owner_missing = (type(value) is dict and set(value) == fields
                and value.get("schema_version") == "mas-current-design-read-transport/0.1-source"
                and value.get("status") == "unavailable"
                and value.get("reason") == "MULTIWALL_REQUESTED_WALL_NOT_OBSERVED"
                and all(value.get(key) is None for key in ("request_id", "capture_raw_utf8", "owner_raw_utf8", "capture_pin", "owner_pin", "preparation"))
                and type(value.get("effects")) is dict and set(value["effects"]) == effect_names
                and all(item is False for item in value["effects"].values()))
            # The existing API projector strips the same missing-wall response.
            # Its typed thickness refusal has a different reason and nonempty
            # capture/qualification fields; it is never an unpublished result.
            api_fields = {"schema_version", "status", "reason", "display", "current_design", "preparation",
                          "read_starts_calculation", "effects", "wall_unique_id", "capture_pin", "owner_pin",
                          "current_design_qualification"}
            api_effects = {"ENV_called", "ECO_called", "Store_called", "Host_called", "Start_B_started", "LLM_called"}
            api_missing = (type(value) is dict and set(value) == api_fields
                and value.get("schema_version") == "mas-current-design-service-state/0.1-source"
                and value.get("status") == "unavailable"
                and value.get("reason") == "MULTIWALL_REQUESTED_WALL_NOT_OBSERVED"
                and all(value.get(key) is None for key in ("display", "current_design", "preparation", "wall_unique_id",
                                                           "capture_pin", "owner_pin", "current_design_qualification"))
                and value.get("read_starts_calculation") is False
                and type(value.get("effects")) is dict and set(value["effects"]) == api_effects
                and all(item is False for item in value["effects"].values()))
            return owner_missing or api_missing
        def original_command_read():
            nonlocal owner, owner_raw
            trace["command_read_count"] = trace.get("command_read_count", 0) + 1
            status, raw = send("read_operation", canonical({"operation": "execute", "request_id": request_id}), phase="owner_execution")
            trace["HTTP_status_by_phase"]["command_read"] = status
            packet = document(raw)
            # An older transport has no retained record. That is still unknown,
            # never permission to repeat execute or fabricate its lost error.
            if status == 404 and packet.get("schema_version") == "mas-current-design-read-transport/0.1-source" and packet.get("reason") == "UNKNOWN_CURRENT_DESIGN_ROUTE":
                trace["original_command_observation"] = "old_transport_has_no_command_read"
                return
            need(status in (200, 404) and packet.get("schema_version") == "mas-current-design-command-status/1.0"
                 and packet.get("operation") == "execute" and packet.get("request_id") == request_id
                 and packet.get("mode_id") == "material_mode" and packet.get("path_id") == "Path_A"
                 and packet.get("retry_authorized") is False,
                 "FEEDBACK_EXACT_ORIGINAL_COMMAND_READ_REQUIRED")
            instance = {"transport_instance_id": packet.get("transport_instance_id"),
                        "transport_process_id": packet.get("transport_process_id")}
            need(type(instance["transport_instance_id"]) is str and len(instance["transport_instance_id"]) == 32
                 and all(c in "0123456789abcdef" for c in instance["transport_instance_id"])
                 and type(instance["transport_process_id"]) is int and instance["transport_process_id"] > 0,
                 "FEEDBACK_ORIGINAL_TRANSPORT_INSTANCE_REQUIRED")
            need(trace.get("original_command_transport_instance", instance) == instance,
                 "FEEDBACK_ORIGINAL_COMMAND_TRANSPORT_INSTANCE_CHANGED")
            trace["original_command_transport_instance"] = instance
            trace["original_command_status"] = packet
            if status == 404:
                need(packet.get("phase") == packet.get("status") == "unknown"
                     and packet.get("reason") == "CURRENT_DESIGN_NO_RETAINED_COMMAND_IN_THIS_TRANSPORT_LIFETIME",
                     "FEEDBACK_ORIGINAL_COMMAND_ABSENCE_IS_UNKNOWN")
                return
            expected = {"request_id": request_id, "wall_unique_id": document(fresh_raw)["observation"]["wall"]["unique_id"],
                        "expected_preparation_sha256": prepared["preparation_sha256"]}
            need(packet.get("command") == expected and packet.get("wall_unique_id") == expected["wall_unique_id"]
                 and packet.get("command_sha256") == pin(canonical(expected))["sha256"]
                 and packet.get("phase") in ("queued", "running", "completed", "failed", "unknown"),
                 "FEEDBACK_ORIGINAL_COMMAND_PAYLOAD_CHANGED")
            if packet["phase"] == "failed":
                failed_raw = packet.get("original_response_utf8")
                need(type(failed_raw) is str and packet.get("original_response_pin") == pin(failed_raw.encode("utf-8"))
                     and type(packet.get("original_http_status")) is int and 400 <= packet["original_http_status"] <= 599,
                     "FEEDBACK_ORIGINAL_COMMAND_FAILURE_BYTES_REQUIRED")
                failed = document(failed_raw.encode("utf-8"))
                need(type(failed) is dict and failed.get("request_id") in (None, request_id),
                     "FEEDBACK_ORIGINAL_COMMAND_FAILURE_REQUEST_CHANGED")
                if failed.get("owner_raw_utf8") is not None:
                    owner, owner_raw = owner_transport(failed, fresh_raw, prepared, request_id, fixture=fixture)
                    trace["owner_effects"] = owner.get("effects")
                elif type(failed.get("effects")) is dict:
                    trace["unwrapped_owner_failure_effects_observed"] = failed["effects"]
                trace["owner_execution_outcome"] = "original_command_failed_with_retained_response"
                raise ValueError(reason(owner or failed, "FEEDBACK_ORIGINAL_COMMAND_HTTP_" + str(packet["original_http_status"])))
        def read(phase=None):
            guard()
            trace["read_sent"] = True
            trace["read_count"] = trace.get("read_count", 0) + 1
            if trace["execute_sent"] and (trace["HTTP_status_by_phase"].get("execute") == 202 or trace.get("resumed_owner_read_only")):
                original_command_read()
            status, raw = send("read", phase=phase or ("owner_execution" if trace["execute_sent"] else None))
            trace["HTTP_status_by_phase"]["read"] = status
            value = document(raw)
            if unpublished(status, value, phase):
                trace["unpublished_read_count"] = trace.get("unpublished_read_count", 0) + 1
                return None
            need(200 <= status < 300, reason(value, "FEEDBACK_READ_HTTP_" + str(status)))
            return value
        def pending_read(accept, phase):
            deadline = time.monotonic() + PENDING_SECONDS
            while True:
                value = read(phase)
                accepted = accept(value) if value is not None else None
                if accepted is not None:
                    return value, accepted
                if time.monotonic() >= deadline:
                    raise _PendingWait(phase)
                time.sleep(POLL_SECONDS)
        def accepted_preparation(item):
            need(item.get("status") != "unavailable", reason(item, "FEEDBACK_PENDING_PREPARATION_UNAVAILABLE"))
            candidate = item.get("preparation")
            if candidate is None:
                need(item.get("schema_version") == "mas-current-design-service-state/0.1-source"
                     and item.get("read_starts_calculation") is False and item.get("current_design") is None,
                     "FEEDBACK_ORIGINAL_PENDING_PREPARATION_READ_REQUIRED")
                return None
            if item.get("schema_version") == "mas-current-design-read-transport/0.1-source":
                return preparation(item, fresh_raw, fixture=fixture)
            return preparation(candidate, fresh_raw, fixture=fixture)
        def accepted_owner(item):
            # A prepared cache projection may precede the publication. Neither
            # another capture nor another request may be treated as pending.
            replay = accepted_preparation(item)
            need(replay == prepared, "FEEDBACK_READ_PREPARATION_CHANGED")
            candidate = item.get("current_design")
            if candidate is None:
                need(item.get("status") == "prepared" and item.get("owner_pin") is None
                     and item.get("owner_raw_utf8") is None, "FEEDBACK_ORIGINAL_PENDING_OWNER_READ_REQUIRED")
                return None
            need(candidate.get("request_id") == request_id, "FEEDBACK_PENDING_OWNER_REQUEST_CHANGED")
            return owner_from_read(item, fresh_raw, prepared, request_id, fixture=fixture)
        owner_read_resume = False
        source_guard()
        native_guard()
        if resume is None:
            trace["capture_prepare_sent"] = trace["capture_prepare_sent_this_call"] = True
            status, raw = send("capture", fresh_raw, phase=None)
            trace["HTTP_status_by_phase"]["capture"] = status
            value = document(raw)
            need(200 <= status < 300, reason(value, "FEEDBACK_PREPARE_HTTP_" + str(status)))
            if status == 202:
                # Acknowledged mutations are never repeated or cancelled.
                acknowledge(value)
                value, prepared = pending_read(accepted_preparation, "capture_preparation")
            else:
                prepared = preparation(value, fresh_raw, fixture=fixture)
        else:
            # Only this original capture may continue. Once execute was claimed,
            # this same public seam can read the result but can never POST again.
            waiting = resume.get("pending", {})
            previous_trace = resume.get("trace", {})
            need((resume.get("status") == "pending" or
                  (resume.get("status") == "unavailable" and resume.get("transport_continuation_only") is True))
                 and resume.get("fixture_only") is fixture
                 and previous_trace.get("capture_prepare_sent") is True
                 and waiting.get("request_id") == previous_trace.get("request_id") == request_id
                 and waiting.get("capture_pin") == pin(fresh_raw)
                 and waiting.get("snapshot_id") == document(fresh_raw)["snapshot_identity"]["snapshot_id"]
                 and resume.get("owner_pin") is None and resume.get("owner_return") is None
                 and waiting.get("mutation_reposted") is False and waiting.get("cancellation_sent") is False,
                 "FEEDBACK_SAME_UNEXECUTED_CAPTURE_INTENT_REQUIRED")
            trace["HTTP_status_by_phase"] = dict(previous_trace.get("HTTP_status_by_phase", {}))
            if "original_command_transport_instance" in previous_trace:
                trace["original_command_transport_instance"] = dict(previous_trace["original_command_transport_instance"])
            trace["capture_prepare_sent"] = True  # original acknowledged call, not a new POST
            if waiting.get("phase") == "capture_preparation":
                need(waiting.get("execute_sent") is False and previous_trace.get("execute_sent") is False
                     and trace["HTTP_status_by_phase"].get("capture") == 202,
                     "FEEDBACK_SAME_UNEXECUTED_CAPTURE_INTENT_REQUIRED")
                trace["resumed_capture_preparation"] = True
                value, prepared = pending_read(accepted_preparation, "capture_preparation")
            else:
                need(waiting.get("phase") == "owner_execution" and waiting.get("execute_sent") is True
                     and previous_trace.get("execute_sent") is True,
                     "FEEDBACK_SAME_ORIGINAL_EXECUTED_INTENT_READ_ONLY_REQUIRED")
                prepared = preparation(resume.get("preparation", {}), fresh_raw, fixture=fixture)
                need(waiting.get("preparation_sha256") == prepared["preparation_sha256"]
                     and waiting.get("current_design_id") == prepared["current_design_id"],
                     "FEEDBACK_RESUME_PREPARATION_CHANGED")
                owner_read_resume = True
                trace["execute_sent"] = True  # historical claim, no new execute
                trace["resumed_owner_read_only"] = True
            need(waiting.get("preparation_sha256") in (None, prepared["preparation_sha256"]),
                 "FEEDBACK_RESUME_PREPARATION_CHANGED")
        source_guard()
        native_guard()
        if owner_read_resume:
            if trace["HTTP_status_by_phase"].get("execute") == 202:
                value, (owner, owner_raw) = pending_read(accepted_owner, "owner_execution")
            else:
                # An execute with no acknowledged response is still never sent
                # again. Only one strict GET may establish its original result.
                value = read()
                found = accepted_owner(value)
                if found is None:
                    raise _PendingWait("owner_execution")
                owner, owner_raw = found
            trace["owner_effects"] = owner.get("effects")
            trace["owner_execution_outcome"] = owner.get("status", "owner_returned")
            display = read_validator(value, fresh_raw, prepared, owner, owner_raw, colour_map, fixture=fixture)
            guard()
            return {"status": display["status"], "display": display, "preparation": prepared,
                    "owner_pin": value["owner_pin"], "owner_return": owner, "trace": trace, "fixture_only": fixture}
        if read_only:
            return {"status": "prepared", "reason": "FEEDBACK_ORIGINAL_CAPTURE_PREPARED_EXECUTE_NOT_REQUESTED",
                    "display": unavailable_display(fresh_raw, "FEEDBACK_ORIGINAL_CAPTURE_PREPARED_EXECUTE_NOT_REQUESTED", prepared, fixture=fixture),
                    "preparation": prepared, "owner_pin": None, "owner_return": None,
                    "trace": trace, "fixture_only": fixture}
        command = canonical({"request_id": request_id, "expected_preparation_sha256": prepared["preparation_sha256"]})
        if resume is not None:
            # Claim before the POST: even a lost response cannot repeat execute.
            resume["pending"]["execute_sent"] = resume["trace"]["execute_sent"] = True
            resume["pending"]["phase"] = "owner_execution"
            resume["preparation"] = prepared
            resume["pending"]["preparation_sha256"] = prepared["preparation_sha256"]
            resume["pending"]["current_design_id"] = prepared["current_design_id"]
        trace["execute_sent"] = True
        trace["execute_sent_this_call"] = True
        trace["owner_execution_outcome"] = "unknown_until_original_owner_return"
        status, raw = send("execute", command, phase="owner_execution")
        trace["HTTP_status_by_phase"]["execute"] = status
        if resume is not None:
            resume["trace"].setdefault("HTTP_status_by_phase", {})["execute"] = status
        value = document(raw)
        # Qualified and typed-unavailable owner returns both retain genuine
        # effects. A failed/timeout POST is not automatically retried.
        if value.get("schema_version") == "mas-current-design-read-transport/0.1-source" and value.get("owner_raw_utf8") is not None:
            owner, owner_raw = owner_transport(value, fresh_raw, prepared, request_id, fixture=fixture)
            trace["owner_effects"] = owner.get("effects")
            trace["owner_execution_outcome"] = owner.get("status", "owner_returned")
        elif type(value.get("effects")) is dict:
            trace["unwrapped_owner_failure_effects_observed"] = value["effects"]
        need(200 <= status < 300, reason(owner or value, "FEEDBACK_EXECUTE_HTTP_" + str(status)))
        if status == 202:
            acknowledge(value)
            value, (owner, owner_raw) = pending_read(accepted_owner, "owner_execution")
            trace["owner_effects"] = owner.get("effects")
            trace["owner_execution_outcome"] = owner.get("status", "owner_returned")
        else:
            need(owner is not None, reason(value, "FEEDBACK_ORIGINAL_OWNER_RETURN_REQUIRED"))
            value = read()
        display = read_validator(value, fresh_raw, prepared, owner, owner_raw, colour_map, fixture=fixture)
        source_guard()
        native_guard()
        return {"status": display["status"], "display": display, "preparation": prepared,
                "owner_pin": value["owner_pin"], "owner_return": owner, "trace": trace, "fixture_only": fixture}
    except Exception as error:
        # Current geometry may be rendered grey only after the caller repeats
        # the native guard. A changed model clears every previous numeric view.
        result = {"status": "pending" if isinstance(error, _PendingWait) else "unavailable", "reason": str(error),
                "display": unavailable_display(fresh_raw, str(error), prepared, fixture=fixture),
                "preparation": prepared, "owner_return": owner,
                "owner_pin": pin(owner_raw) if owner_raw is not None else None,
                "trace": trace, "fixture_only": fixture}
        continuation_phase = error.phase if isinstance(error, _PendingWait) else transport_failure_phase
        if (continuation_phase == "capture_preparation" and trace["HTTP_status_by_phase"].get("capture") == 202
                or continuation_phase == "owner_execution" and trace["execute_sent"] is True):
            result["pending"] = {"phase": continuation_phase, "request_id": request_id,
                "capture_pin": pin(fresh_raw), "snapshot_id": document(fresh_raw)["snapshot_identity"]["snapshot_id"],
                "preparation_sha256": prepared["preparation_sha256"] if prepared else None,
                "current_design_id": prepared["current_design_id"] if prepared else None,
                "execute_sent": trace["execute_sent"], "mutation_reposted": False, "cancellation_sent": False,
                "read_only_continuation_button": "This wall · Show result"}
            if not isinstance(error, _PendingWait):
                result["transport_continuation_only"] = True  # status remains unavailable
        return result
