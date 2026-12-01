"""New commands share the existing serial queue; GET copies published state only."""
from concurrent.futures import Future
import copy
import hashlib
import json
import queue
from urllib.parse import urlsplit, parse_qs, unquote
from project_demo_context_r1.transport import DemoContextHttpServer, drain_one_on_owner as original_drain
from .admission import need
from .owner_port import canonical
from .task_context import FrozenArray, FrozenObject


def unavailable(reason):
    return {"schema_version": "mas-agent-run-error/1.0", "status": "unavailable", "reason": reason,
            "LLM_calls": 0, "formal_solver_runs": 0}


def _same_publication(left, right):
    """JSON equality must preserve canonical types and signed float zero."""
    if type(left) is not type(right):
        return False
    if isinstance(left, (dict, FrozenObject)):
        return (left.keys() == right.keys()
                and all(_same_publication(left[key], right[key]) for key in left))
    if isinstance(left, (list, FrozenArray)):
        return len(left) == len(right) and all(_same_publication(a, b) for a, b in zip(left, right))
    if type(left) is float:
        return left.hex() == right.hex()
    return left == right


def _publication_bytes(values, previous):
    result = {}
    for key, value in values.items():
        retained = previous.get(key)
        if retained is None or not _same_publication(retained[0], value):
            snapshot = copy.deepcopy(value)
            retained = snapshot, canonical(snapshot)
        result[key] = retained
    return result


class AgentRunHttpServer(DemoContextHttpServer):
    def __init__(self):
        super().__init__()
        self._agent_runs, self._agent_events, self._agent_preparations = {}, {}, {}
        self._agent_start_dispositions = {}
        self._agent_binding_diagnostics = {}
        self._agent_command_records = {}
        self._agent_publication_sources = {}
        self._agent_read_packets = {}
        self._agent_reason = "EIGHT_AGENT_OWNER_BINDING_REQUIRED"

    def publish_agents(self, service):
        with self._lock:
            publications = {name: _publication_bytes(getattr(service, "public_" + name),
                self._agent_publication_sources.get(name, {})) for name in (
                    "runs", "events", "preparations", "start_dispositions", "binding_diagnostics")}
            reason = None if service.authority is not None else service.reason
            # Replace together only after every original publication validates.
            for name, values in publications.items():
                setattr(self, "_agent_" + name, {key: row[1] for key, row in values.items()})
            self._agent_publication_sources = publications
            self._agent_read_packets = {key: row for key, row in self._agent_read_packets.items()
                if reason == self._agent_reason and row[0] is self._agent_runs.get(key)
                and row[1] is self._agent_start_dispositions.get(key)}
            self._agent_reason = reason

    def _published_start_replay(self, command):
        """Replay an already-published exact command without another queue item.

        Unpublished operations never acquire an inferred response here. The
        cache contains only state published by the original qualified Owner.
        """
        from production_owner_bridge_r1.core import document
        from .contracts import sha256_json
        expected_id = "mas-agent-run:sha256:" + sha256_json(command)
        replay = None
        with self._lock:
            retained = self._agent_command_records.get(("agent_start", command["request_id"]))
            if retained is not None:
                need(canonical(retained["command"]) == canonical(command), "EIGHT_AGENT_CREATE_IDEMPOTENCY_CONFLICT")
                # A same-lifetime repeat observes its exact original Future,
                # including a late failure after an already-committed creation.
                return None
            for run_id, raw in self._agent_runs.items():
                saved = document(raw)
                old = saved.get("command", {})
                if old.get("request_id") != command["request_id"]:
                    continue
                need(run_id == expected_id and saved.get("run_id") == expected_id
                     and canonical(old) == canonical(command),
                     "EIGHT_AGENT_CREATE_IDEMPOTENCY_CONFLICT")
                replay = 200, raw
        return replay

    def _queue_agent_command(self, operation, command, request_raw):
        """The existing queue/Future only; a repeated exact ID never requeues."""
        from .contracts import sha256_json
        need(type(command.get("request_id")) is str and bool(command["request_id"].strip()),
             "EIGHT_AGENT_OPERATION_REQUEST_ID_REQUIRED")
        key = operation, command["request_id"]
        with self._lock:
            previous = self._agent_command_records.get(key)
            if previous is not None:
                need(canonical(previous["command"]) == canonical(command),
                     "EIGHT_AGENT_OPERATION_IDEMPOTENCY_CONFLICT")
                return previous["future"]
            future = Future()
            run_id = ("mas-agent-run:sha256:" + sha256_json(command) if operation == "agent_start"
                      else command.get("run_id"))
            identity = {"operation": operation, "request_id": command["request_id"],
                "command_sha256": sha256_json(command), "run_id": run_id,
                "original_http_request_pin": {"bytes": len(request_raw), "sha256": hashlib.sha256(request_raw).hexdigest()},
                "fixture_only": getattr(self, "fixture_only", False) is True,
                "phase": "queued_or_in_flight", "retry_authorized": False}
            record = {"command": copy.deepcopy(command), "future": future, "view": identity,
                      "publication_attempted": False}
            self._agent_command_records[key] = record
            future.add_done_callback(lambda done: self._capture_agent_completion(key, done))
            try:
                self.commands.put_nowait((operation, command, future))
            except queue.Full:
                self._agent_command_records.pop(key)
                raise
            return future

    def _capture_agent_completion(self, key, future):
        """Capture the original Future result, including after HTTP timeout.

        This callback only changes transport memory. Store access belongs to
        the subsequent serial drain publication, never an HTTP GET/callback.
        """
        try:
            if future.cancelled():
                completion = {"outcome": "unknown", "reason": "OWNER_FUTURE_CANCELLED_WITHOUT_DOMAIN_SETTLEMENT"}
            else:
                status, raw = future.result()
                need(type(status) is int and type(raw) is bytes, "EIGHT_AGENT_ORIGINAL_FUTURE_RESPONSE_REQUIRED")
                from production_owner_bridge_r1.core import document
                value = document(raw)
                completion = {"outcome": "returned" if 200 <= status < 300 else "failed",
                    "original_http_status": status,
                    "original_response_pin": {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()},
                    "reason": value.get("reason") or value.get("detail"),
                    "response_schema_version": value.get("schema_version")}
                if completion["outcome"] != "returned":
                    completion["original_response_utf8"] = raw.decode("utf-8")
        except Exception as error:
            completion = {"outcome": "unknown", "reason": str(error)}
        with self._lock:
            record = self._agent_command_records[key]
            record["view"].update(completion, phase="completed",
                publication_status="pending_original_owner_read", completion_persistence="original_Future_owner_lifetime_only")

    def _completed_agent_commands(self):
        with self._lock:
            return [(key, copy.deepcopy(record["command"]), copy.deepcopy(record["view"]))
                for key, record in self._agent_command_records.items()
                if record["future"].done() and not record["publication_attempted"]]

    def _mark_agent_publication(self, key, *, reason=None):
        with self._lock:
            record = self._agent_command_records[key]
            record["publication_attempted"] = True
            record["view"]["publication_status"] = "unknown" if reason else "published_original_owner_read"
            if reason:
                record["view"]["publication_reason"] = reason

    def _agent_read_packet(self, run_id, raw):
        """Called under the existing cache lock; never invokes an Owner."""
        records = [record for record in self._agent_command_records.values()
                   if record["view"].get("run_id") == run_id]
        active = next((record for record in reversed(records) if not record["future"].done()), None)
        completions = [copy.deepcopy(record["view"]) for record in records]
        disposition = self._agent_start_dispositions.get(run_id)
        previous = self._agent_read_packets.get(run_id)
        if (previous is not None and previous[0] is raw and previous[1] is disposition
                and _same_publication(previous[2], completions) and previous[3] is active):
            return previous[4]
        packet = self._assemble_agent_read_packet(run_id, raw, active, completions, disposition)
        if raw is not None or disposition is not None or records:
            self._agent_read_packets[run_id] = raw, disposition, completions, active, packet
        return packet

    def _assemble_agent_read_packet(self, run_id, raw, active, completions, disposition):
        if raw is None and active is not None:
            return 202, canonical({"status": "pending", "request_id": active["view"]["request_id"],
                "run_id": run_id, "reason": "EIGHT_AGENT_OPERATION_IN_FLIGHT_DO_NOT_RESUBMIT"})
        if raw is None and completions:
            value = json.loads(disposition) if disposition is not None else {
                "schema_version": "mas-agent-start-disposition/1.0", "run_id": run_id, "read_only": True,
                "fixture_only": getattr(self, "fixture_only", False) is True, "retry_authorized": False}
            value.update(status="unknown", disposition="unknown", operation_completions=completions)
            latest = completions[-1]
            value.update(request_id=latest["request_id"], command_sha256=latest["command_sha256"],
                reason=latest.get("reason") or latest.get("publication_reason") or "ORIGINAL_OPERATION_COMPLETION_NOT_PUBLISHED_AS_A_RUN")
            return 200, canonical(value)
        if raw is not None:
            if disposition is None and not completions:
                return 200, raw
            value = json.loads(raw)
            if disposition is not None:
                value["start_disposition"] = json.loads(disposition)
            if completions:
                value["operation_completions"] = completions
            return 200, canonical(value)
        return (200, disposition) if disposition is not None else (
            404, canonical(unavailable("EIGHT_AGENT_RUN_OR_INSTANCE_NOT_FOUND")))

    def respond(self, handler):
        parsed = urlsplit(handler.path)
        if parsed.path != "/agent-runs" and not parsed.path.startswith("/agent-runs/"):
            return super().respond(handler)
        expected_host = "127.0.0.1:" + str(self.port)
        if handler.headers.get("Host") != expected_host or handler.headers.get("Origin") not in (
            None, "http://" + expected_host, "http://127.0.0.1:44919", "http://127.0.0.1:43808"):
            return handler.reply(403, canonical(unavailable("EIGHT_AGENT_LOCAL_ORIGIN_REQUIRED")))
        try:
            need(not parsed.fragment, "EIGHT_AGENT_FRAGMENT_REFUSED")
            parts = [unquote(p) for p in parsed.path.split("/") if p]
            if handler.command in ("GET", "HEAD"):
                with self._lock:
                    if self._agent_reason:
                        failure = unavailable(self._agent_reason)
                        if not parsed.query and len(parts) == 2 and parts[0] == "agent-runs":
                            diagnostic = self._agent_binding_diagnostics.get(parts[1])
                            if diagnostic is not None:
                                failure["saved_binding_diagnostic"] = json.loads(diagnostic)
                        return handler.reply(503, canonical(failure))
                    if parts == ["agent-runs", "preparation"]:
                        query = parse_qs(parsed.query, keep_blank_values=True)
                        need(set(query) == {"wall_unique_id"} and len(query["wall_unique_id"]) == 1, "EIGHT_AGENT_EXACT_PREPARATION_QUERY")
                        raw = self._agent_preparations.get(query["wall_unique_id"][0])
                    else:
                        need(not parsed.query and len(parts) in (2, 3), "EIGHT_AGENT_READ_ROUTE_REQUIRED")
                        if len(parts) == 3:
                            need(parts[2] == "events", "EIGHT_AGENT_READ_ROUTE_REQUIRED")
                        raw = (self._agent_events if len(parts) == 3 else self._agent_runs).get(parts[1])
                        if len(parts) == 2:
                            return handler.reply(*self._agent_read_packet(parts[1], raw))
                    return handler.reply(200 if raw is not None else 404, raw or canonical(unavailable("EIGHT_AGENT_RUN_OR_INSTANCE_NOT_FOUND")))
            need(handler.command == "POST" and not parsed.query, "EIGHT_AGENT_POST_REQUIRED")
            need(self._agent_reason is None, self._agent_reason or "EIGHT_AGENT_OWNER_BINDING_REQUIRED")
            length = handler.headers.get("Content-Length", "")
            need(handler.headers.get("Transfer-Encoding") is None and length.isdigit() and 0 < int(length) <= 1048576,
                 "EIGHT_AGENT_BOUNDED_JSON_BODY_REQUIRED")
            need(handler.headers.get("Content-Type", "").split(";")[0].strip() == "application/json", "EIGHT_AGENT_JSON_REQUIRED")
            raw = handler.rfile.read(int(length))
            need(len(raw) == int(length), "EIGHT_AGENT_COMPLETE_COMMAND_REQUIRED")
            from production_owner_bridge_r1.core import document
            command = document(raw)
            if parts == ["agent-runs"]:
                from .contracts import validate_command
                command = validate_command(command)
                replay = self._published_start_replay(command)
                if replay is not None:
                    return handler.reply(*replay)
                operation = "agent_start"
            elif parts == ["agent-runs", "freeze"]:
                operation = "agent_freeze"
            else:
                need(len(parts) == 3 and parts[2] in ("resume", "cancel")
                     and set(command) == {"request_id"} and type(command["request_id"]) is str
                     and bool(command["request_id"].strip()),
                     "EIGHT_AGENT_CONTROL_COMMAND_REQUIRED")
                command = {**command, "run_id": parts[1]}
                operation = "agent_" + parts[2]
            future = self._queue_agent_command(operation, command, raw)
        except (ValueError, KeyError, TypeError, queue.Full) as error:
            return handler.reply(503 if self._agent_reason else
                409 if str(error) in {"EIGHT_AGENT_CREATE_IDEMPOTENCY_CONFLICT", "EIGHT_AGENT_OPERATION_IDEMPOTENCY_CONFLICT"} else 422,
                canonical(unavailable(str(error))))
        try:
            response = future.result(timeout=45)
        except TimeoutError:
            from .contracts import sha256_json
            response = 202, canonical({"status": "pending", "request_id": command.get("request_id"),
                "run_id": "mas-agent-run:sha256:" + sha256_json(command) if operation == "agent_start" else command.get("run_id"),
                "reason": "EIGHT_AGENT_OPERATION_IN_FLIGHT_DO_NOT_RESUBMIT"})
        return handler.reply(*response)


def drain_one_on_owner(*, server, service):
    processed = original_drain(server=server, service=service)
    if processed:
        completed = server._completed_agent_commands()
        for key, command, completion in completed:
            try:
                reason = service.publish_completed_agent_operation(key[0], command, completion)
            except Exception as error:
                reason = str(error)
            server._mark_agent_publication(key, reason=reason)
        try:
            server.publish_agents(service)
        except Exception as error:
            for key, _, _ in completed:
                server._mark_agent_publication(key, reason=str(error))
    return processed
