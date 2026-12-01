"""One explicit Manual cycle through the existing original owner HTTP seam."""
import time

from .contracts import (canonical, document, need, owner_from_read, owner_transport, pin, preparation,
                        reason, unavailable_display, validate_read)

PENDING_SECONDS = 45
POLL_SECONDS = 1


def _cycle(fresh_raw, *, transport, source_guard, native_guard, colour_map, request_id, fixture):
    trace = {"capture_prepare_sent": False, "execute_sent": False, "read_sent": False,
             "request_id": request_id, "direct_Store_calls": 0, "direct_ENV_calls": 0,
             "model_writes": 0, "RVT_saved": False, "Path_B_requested": False,
             "LLM_called": False, "owner_effects": None, "owner_execution_outcome": "not_requested"}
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
        def pending_read(accept):
            deadline = time.monotonic() + PENDING_SECONDS
            while True:
                value = read()
                accepted = accept(value)
                if accepted is not None:
                    return value, accepted
                need(time.monotonic() < deadline, "FEEDBACK_REQUEST_STILL_PENDING_NOT_REPOSTED")
                time.sleep(POLL_SECONDS)
        source_guard()
        native_guard()
        trace["capture_prepare_sent"] = True
        status, raw = transport.send("capture", fresh_raw)
        value = document(raw)
        need(200 <= status < 300, reason(value, "FEEDBACK_PREPARE_HTTP_" + str(status)))
        if status == 202:
            # Do not repeat a mutation after an asynchronous acknowledgement.
            # GET may still expose an older design; it never supplies its value.
            def accepted_preparation(item):
                candidate = item.get("preparation")
                if not candidate or candidate.get("snapshot_id") != document(fresh_raw)["snapshot_identity"]["snapshot_id"]:
                    return None
                return preparation(candidate, fresh_raw, fixture=fixture)
            value, prepared = pending_read(accepted_preparation)
        else:
            prepared = preparation(value, fresh_raw, fixture=fixture)
        source_guard()
        native_guard()
        command = canonical({"request_id": request_id, "expected_preparation_sha256": prepared["preparation_sha256"]})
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
            value, (owner, owner_raw) = pending_read(accepted_owner)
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
        return {"status": "unavailable", "reason": str(error),
                "display": unavailable_display(fresh_raw, str(error), prepared, fixture=fixture),
                "preparation": prepared, "owner_return": owner,
                "owner_pin": pin(owner_raw) if owner_raw is not None else None,
                "trace": trace, "fixture_only": fixture}


def run_current_cycle(fresh_raw, *, source_guard, native_guard, colour_map, request_id):
    from .http_client import LocalCurrentDesignHTTP
    return _cycle(fresh_raw, transport=LocalCurrentDesignHTTP(), source_guard=source_guard,
                  native_guard=native_guard, colour_map=colour_map, request_id=request_id, fixture=False)


def run_current_cycle_fixture(fresh_raw, *, transport, source_guard, native_guard, colour_map, request_id):
    return _cycle(fresh_raw, transport=transport, source_guard=source_guard,
                  native_guard=native_guard, colour_map=colour_map, request_id=request_id, fixture=True)
