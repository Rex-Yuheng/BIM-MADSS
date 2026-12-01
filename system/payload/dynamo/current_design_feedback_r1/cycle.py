"""One explicit Manual cycle through the existing original owner HTTP seam."""
import time

from .contracts import (canonical, document, need, owner_from_read, owner_transport, pin, preparation,
                        reason, same_pin, unavailable_display, validate_read)

PENDING_SECONDS = 45
POLL_SECONDS = 1


class _PendingWait(Exception):
    def __init__(self, phase):
        super().__init__("FEEDBACK_REQUEST_STILL_PENDING_NOT_REPOSTED")
        self.phase = phase


def _cycle(fresh_raw, *, transport, source_guard, native_guard, colour_map, request_id, fixture, resume=None):
    trace = {"capture_prepare_sent": False, "execute_sent": False, "read_sent": False,
             "request_id": request_id, "direct_Store_calls": 0, "direct_ENV_calls": 0,
             "model_writes": 0, "RVT_saved": False, "Path_B_requested": False,
             "LLM_called": False, "owner_effects": None, "owner_execution_outcome": "not_requested",
             "capture_prepare_sent_this_call": False}
    prepared = owner = owner_raw = None
    try:
        def guard():
            source_guard()
            native_guard()
        def read():
            guard()
            trace["read_sent"] = True
            trace["read_count"] = trace.get("read_count", 0) + 1
            status, raw = transport.send("read")
            value = document(raw)
            need(200 <= status < 300, reason(value, "FEEDBACK_READ_HTTP_" + str(status)))
            return value
        def pending_read(accept, phase):
            deadline = time.monotonic() + PENDING_SECONDS
            while True:
                value = read()
                accepted = accept(value)
                if accepted is not None:
                    return value, accepted
                if time.monotonic() >= deadline:
                    raise _PendingWait(phase)
                time.sleep(POLL_SECONDS)
        def accepted_preparation(item):
            candidate = item.get("preparation")
            if not candidate or candidate.get("snapshot_id") != document(fresh_raw)["snapshot_identity"]["snapshot_id"]:
                return None
            return preparation(candidate, fresh_raw, fixture=fixture)
        source_guard()
        native_guard()
        if resume is None:
            trace["capture_prepare_sent"] = trace["capture_prepare_sent_this_call"] = True
            status, raw = transport.send("capture", fresh_raw)
            value = document(raw)
            need(200 <= status < 300, reason(value, "FEEDBACK_PREPARE_HTTP_" + str(status)))
            if status == 202:
                # Acknowledged mutations are never repeated or cancelled.
                value, prepared = pending_read(accepted_preparation, "capture_preparation")
            else:
                prepared = preparation(value, fresh_raw, fixture=fixture)
        else:
            # Only the still-open GUI's original, unexecuted intent may resume.
            # This state grants no source/native/owner qualification.
            waiting = resume.get("pending", {})
            previous_trace = resume.get("trace", {})
            need(resume.get("status") == "pending" and resume.get("fixture_only") is fixture
                 and waiting.get("phase") == "capture_preparation"
                 and waiting.get("execute_sent") is False and previous_trace.get("execute_sent") is False
                 and previous_trace.get("capture_prepare_sent") is True
                 and waiting.get("request_id") == previous_trace.get("request_id") == request_id
                 and waiting.get("capture_pin") == pin(fresh_raw)
                 and waiting.get("snapshot_id") == document(fresh_raw)["snapshot_identity"]["snapshot_id"]
                 and resume.get("owner_pin") is None and resume.get("owner_return") is None,
                 "FEEDBACK_SAME_UNEXECUTED_CAPTURE_INTENT_REQUIRED")
            trace["capture_prepare_sent"] = True  # original acknowledged call, not a new POST
            trace["resumed_capture_preparation"] = True
            value = read()
            if "capture_pin" in value or "capture_raw_utf8" in value:
                need(same_pin(value.get("capture_pin"), fresh_raw)
                     and value.get("capture_raw_utf8") == fresh_raw.decode("utf-8"), "FEEDBACK_RESUME_CAPTURE_PIN_CHANGED")
            else:
                # The original API's prepared/no-owner projection carries the
                # exact capture pin in preparation, without a raw envelope.
                need(value.get("schema_version") == "mas-current-design-service-state/0.1-source"
                     and value.get("read_starts_calculation") is False and value.get("current_design") is None,
                     "FEEDBACK_RESUME_ORIGINAL_PREPARED_READ_REQUIRED")
            if value.get("preparation") is None:
                raise _PendingWait("capture_preparation")
            prepared = preparation(value["preparation"], fresh_raw, fixture=fixture)
            need(waiting.get("preparation_sha256") in (None, prepared["preparation_sha256"]),
                 "FEEDBACK_RESUME_PREPARATION_CHANGED")
        source_guard()
        native_guard()
        command = canonical({"request_id": request_id, "expected_preparation_sha256": prepared["preparation_sha256"]})
        if resume is not None:
            # Claim before the POST: even a lost response cannot repeat execute.
            resume["pending"]["execute_sent"] = resume["trace"]["execute_sent"] = True
            resume["pending"]["phase"] = "owner_execution"
        trace["execute_sent"] = True
        trace["owner_execution_outcome"] = "unknown_until_original_owner_return"
        status, raw = transport.send("execute", command)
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
            def accepted_owner(item):
                candidate = item.get("current_design")
                if not candidate or candidate.get("request_id") != request_id:
                    return None
                return owner_from_read(item, fresh_raw, prepared, request_id, fixture=fixture)
            value, (owner, owner_raw) = pending_read(accepted_owner, "owner_execution")
            trace["owner_effects"] = owner.get("effects")
            trace["owner_execution_outcome"] = owner.get("status", "owner_returned")
        else:
            need(owner is not None, reason(value, "FEEDBACK_ORIGINAL_OWNER_RETURN_REQUIRED"))
            value = read()
        display = validate_read(value, fresh_raw, prepared, owner, owner_raw, colour_map, fixture=fixture)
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
        if isinstance(error, _PendingWait):
            result["pending"] = {"phase": error.phase, "request_id": request_id,
                "capture_pin": pin(fresh_raw), "snapshot_id": document(fresh_raw)["snapshot_identity"]["snapshot_id"],
                "preparation_sha256": prepared["preparation_sha256"] if prepared else None,
                "current_design_id": prepared["current_design_id"] if prepared else None,
                "execute_sent": trace["execute_sent"], "mutation_reposted": False, "cancellation_sent": False,
                "read_only_continuation_button": "Diese Wand · Ergebnis anzeigen"}
        return result


def run_current_cycle(fresh_raw, *, source_guard, native_guard, colour_map, request_id):
    from .http_client import LocalCurrentDesignHTTP
    return _cycle(fresh_raw, transport=LocalCurrentDesignHTTP(), source_guard=source_guard,
                  native_guard=native_guard, colour_map=colour_map, request_id=request_id, fixture=False)


def run_current_cycle_fixture(fresh_raw, *, transport, source_guard, native_guard, colour_map, request_id):
    return _cycle(fresh_raw, transport=transport, source_guard=source_guard,
                  native_guard=native_guard, colour_map=colour_map, request_id=request_id, fixture=True)
