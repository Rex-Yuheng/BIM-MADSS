"""Explicit portable commands on the original serial service and shared broker.

This controller owns only detached mechanical publications. It creates no
Store, pool, background queue, admission, restart recovery or package import.
An existing Owner drain tick settles the already submitted worker Future.
"""
import copy
import hashlib
import re
import threading

from material_pipeline_r1.contracts import document
from material_pipeline_r1.resources import ResourceUnavailable
from .portable_owner_binding_r1 import canonical, closed, need, reference

SCHEMA = "mas-portable-preparation-command/1.0"
PUBLIC_SCHEMA = "mas-published-portable-preparation/1.0"
DISPATCH_SCHEMA = "mas-portable-owner-dispatch/1.0"
OPERATIONS = {
    "pipeline_portable_prepare": "prepare",
    "pipeline_portable_verify_origin": "verify_origin",
    "pipeline_portable_release": "release",
}


def parse_command(raw):
    need(type(raw) is bytes and 0 < len(raw) <= 1048576, "PORTABLE_BOUNDED_ORIGINAL_COMMAND_REQUIRED")
    value = document(raw)
    need(type(value) is dict, "PORTABLE_CLOSED_COMMAND_REQUIRED")
    fields = {"schema_version", "request_id", "preparation_id", "selection_ref", "action"}
    if value.get("action") == "verify_origin":
        fields.add("origin")
    closed(value, fields, "PORTABLE_CLOSED_COMMAND_REQUIRED")
    need(value["schema_version"] == SCHEMA and value["action"] in OPERATIONS.values()
         and all(type(value[k]) is str and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,127}", value[k])
                 for k in ("request_id", "preparation_id")), "PORTABLE_EXACT_COMMAND_IDENTITY_REQUIRED")
    reference(value["selection_ref"])
    if value["action"] == "verify_origin":
        origin = closed(value["origin"], ("namespace", "record_identity", "original_ref"), "PORTABLE_EXACT_ORIGIN_REQUIRED")
        need(type(origin["namespace"]) is str and bool(origin["namespace"])
             and type(origin["record_identity"]) is dict, "PORTABLE_EXACT_ORIGIN_ID_REQUIRED")
        reference(origin["original_ref"])
    return value


def _borrow_metadata(borrow):
    # This consumer exposes no raw payload or scientific result. The low-level
    # adapter has verified full original EOF before invoking it and replays after.
    need(borrow.complete_core_EOF_verified is True, "PORTABLE_COMPLETE_EOF_REQUIRED")
    return {"original_ref": copy.deepcopy(borrow.original_ref), "bytes": borrow.bytes,
            "sha256": borrow.sha256, "complete_core_EOF_verified": True,
            "verified_spool_path": borrow.spool_path}


class PortablePreparationController:
    def __init__(self, *, service):
        from .service import MaterialPipelineOwnerService
        need(type(service) is MaterialPipelineOwnerService and service.fixture_only is False,
             "PORTABLE_GENUINE_ORIGINAL_SERVICE_REQUIRED")
        self._initialize(service=service, fixture_only=False)

    def _initialize(self, *, service, fixture_only, fixture_api=None):
        self.service, self.shared_broker = service, service.shared_broker
        self.fixture_only, self._api_fixture = fixture_only, fixture_api
        self._thread, self._closed = threading.get_ident(), False
        self._bindings, self._prepared, self._requests = {}, {}, {}
        self.publications = {}

    @classmethod
    def _fixture(cls, *, service, api):
        need(service.fixture_only is True and api.fixture_only is True,
             "PORTABLE_EXPLICIT_CONTROLLER_FIXTURE_REQUIRED")
        value = object.__new__(cls)
        value._initialize(service=service, fixture_only=True, fixture_api=api)
        return value

    def _serial(self):
        need(not self._closed and threading.current_thread() is threading.main_thread()
             and threading.get_ident() == self._thread and self.service.shared_broker is self.shared_broker,
             "PORTABLE_ORIGINAL_SERIAL_SERVICE_AND_BROKER_REQUIRED")
        self.service._serial()

    def _api(self):
        if self.fixture_only:
            return self._api_fixture
        from material_portable_adapter_r1 import adapter
        return adapter

    def _binding(self, command):
        name = command["preparation_id"]
        binding = self._bindings.get(name)
        if binding is None:
            binding = self._api().bind_current_owner_portable_adapter(original_owner=self.service.original,
                pipeline_service=self.service, selection_ref=command["selection_ref"])
            need(binding.preparation_id == name and binding.shared_broker is self.shared_broker
                 and binding.fixture_only is self.fixture_only, "PORTABLE_EXACT_PREPARATION_BINDING_REQUIRED")
            self._bindings[name] = binding
        need(binding.selection_ref == command["selection_ref"], "PORTABLE_PREPARATION_SELECTION_CONFLICT")
        binding.assert_current()
        return binding

    def _publish(self, row, status, *, result=None, error=None):
        command = row["command"]
        value = {"schema_version": PUBLIC_SCHEMA, "request_id": command["request_id"],
            "preparation_id": command["preparation_id"], "command_sha256": row["command_sha256"],
            "selection_ref": command["selection_ref"], "action": command["action"], "status": status,
            "fixture_only": self.fixture_only, "scientific_ready": False,
            "runtime_admission_created": False, "retry_authorized": False,
            "Store_write_requested": False, "conclusion_ceiling": "mechanical_immutable_transport_preparation_only"}
        if result is not None:
            value["mechanical_response"] = result
        if error is not None:
            value["reason"] = str(error)
            value["retained_paths"] = list(getattr(error, "retained_paths", ()))
            value["settlement"] = "worker_failed" if row.get("worker_failed") else "not_confirmed"
        row["publication"] = document(canonical(value))
        row["http_status"] = 202 if status == "pending" else 422 if status == "unavailable" else 200
        self.publications[row["command_sha256"]] = row["publication"]
        self.service.public_portable_preparations = self.publications
        return copy.deepcopy(row["publication"])

    def dispatch(self, operation, envelope):
        self._serial()
        closed(envelope, ("schema_version", "request_id", "command_utf8"), "PORTABLE_EXACT_DISPATCH_REQUIRED")
        need(envelope["schema_version"] == DISPATCH_SCHEMA and type(envelope["command_utf8"]) is str,
             "PORTABLE_ORIGINAL_COMMAND_ENVELOPE_REQUIRED")
        raw = envelope["command_utf8"].encode("utf-8")
        command = parse_command(raw)
        need(operation in OPERATIONS and OPERATIONS[operation] == command["action"]
             and envelope["request_id"] == command["request_id"], "PORTABLE_DISPATCH_IDENTITY_CHANGED")
        key = hashlib.sha256(raw).hexdigest()
        old = self._requests.get(command["request_id"])
        if old is not None:
            need(old["raw"] == raw, "PORTABLE_OPERATION_IDEMPOTENCY_CONFLICT")
            return old["http_status"], copy.deepcopy(old["publication"])
        # Claim the exact bytes before authorization/submission. Failures remain
        # visible and cannot turn a same-ID repeat into another preparation.
        row = {"raw": raw, "command": command, "command_sha256": key, "future": None}
        self._requests[command["request_id"]] = row
        try:
            binding, api = self._binding(command), self._api()
            row["binding"] = binding
            prepared = self._prepared.get(command["preparation_id"])
            if command["action"] == "prepare":
                need(prepared is None and not any(r is not row and r["command"]["preparation_id"] == command["preparation_id"]
                     and r["command"]["action"] == "prepare" for r in self._requests.values()),
                     "PORTABLE_PREPARATION_ALREADY_REQUESTED_NO_RETRY")
                row["future"] = api.submit_portable_prepare(selected_core=api.select_shared_core(),
                    exact_package_selection=binding.exact_package_selection(), input_root=binding.input_root,
                    frozen_root=binding.frozen_root, shared_broker=self.shared_broker,
                    raw_reservation_bytes=binding.selected["limits"]["raw_reservation_bytes"], owner_binding=binding)
            elif command["action"] == "verify_origin":
                need(prepared is not None, "PORTABLE_SETTLED_PREPARATION_REQUIRED")
                row["future"] = api.submit_verified_origin(prepared, command["origin"], shared_broker=self.shared_broker,
                    consumer=_borrow_metadata, verified_spool_root=binding.spool_root, owner_binding=binding)
            else:
                need(prepared is not None and not any(r.get("future") is not None and not r["future"].done()
                     and r["command"]["preparation_id"] == command["preparation_id"] for r in self._requests.values()),
                     "PORTABLE_PENDING_WORK_MUST_SETTLE_BEFORE_RELEASE")
                response = api.release_prepared_portable(prepared, shared_broker=self.shared_broker)
                return 200, self._publish(row, "released", result=response)
        except (ValueError, OSError, ResourceUnavailable, KeyError) as error:
            return 422, self._publish(row, "unavailable", error=error)
        return 202, self._publish(row, "pending")

    def settle(self):
        """Called on an existing serial drain tick, never by a GET or worker."""
        self._serial()
        changed = False
        for row in self._requests.values():
            future = row.get("future")
            if future is None or not future.done() or row["publication"]["status"] != "pending":
                continue
            changed = True
            result = None
            try:
                try:
                    result = future.result()
                except Exception:
                    row["worker_failed"] = True
                    raise
                # Keep the handle even if current authority changes after
                # mechanical completion; shutdown can still close metadata.
                if row["command"]["action"] == "prepare":
                    self._prepared[row["command"]["preparation_id"]] = result
                row["binding"].assert_current()
                if row["command"]["action"] == "prepare":
                    self._publish(row, "prepared", result=result.report())
                else:
                    self._publish(row, "origin_verified", result=result)
            except Exception as error:
                self._publish(row, "failed" if row.get("worker_failed") else "unknown", error=error)
        return changed

    def close_after_broker(self):
        """The original composition already joined its only broker first."""
        need(threading.get_ident() == self._thread and self.shared_broker._closed is True,
             "PORTABLE_ORIGINAL_BROKER_CLOSE_ORDER_REQUIRED")
        for row in self._requests.values():
            future = row.get("future")
            need(future is None or future.done(), "PORTABLE_WORKER_NOT_SETTLED_AT_NORMAL_CLOSE")
            if future is not None and row["command"]["action"] == "prepare" and not future.cancelled():
                try:
                    self._prepared.setdefault(row["command"]["preparation_id"], future.result())
                except Exception:
                    pass  # Failed mechanical files stay retained, never retried.
        for prepared in self._prepared.values():
            self._api().release_prepared_portable(prepared, shared_broker=self.shared_broker)
        for binding in self._bindings.values():
            binding.close()
        self._closed = True
