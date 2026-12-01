"""Serial adapter in the original owner thread, sharing its genuine entry/loader."""
from __future__ import annotations

import copy
import threading

from .admission import NewModelAdmission
from .inputs import NO_EFFECTS, canonical, document, pin, need, prepare_current_design_source, current_project_context
from .owner import _dispatch_on_original_owner, _freeze_on_original_owner
from .projection import project_owner_return
from .requests import prepare_owner_requests_source, public_request_pins
from env_candidate_execution_seam.owner_source_successor_r2.adapter import api as original_api


def _validate_restored_projection(*, prepared, requests, owner):
    """Reproduce cached display fields from freshly replayed native inputs.

    Original result values are independently reread by the caller on the same
    genuine entry. This check binds the publication's display to those values
    and the exact current preparation; it does not perform ENV assessment.
    """
    need(owner.get("fixture_only") is prepared["fixture_only"] and owner.get("mode_id") == "material_mode"
         and owner.get("path_id") == "Path_A", "CURRENT_DESIGN_RESTART_OWNER_SCOPE_CHANGED")
    for key in ("project_context_id", "project_context", "owner_scope", "snapshot_identity", "selected_slots",
                "shared_replacement_schedule", "base_binding", "base_use_refs"):
        need(owner.get(key) == prepared[key], "CURRENT_DESIGN_RESTART_NATIVE_CONTEXT_OR_BASE_CHANGED:" + key)
    seed = copy.deepcopy(owner)
    seed["comparison"] = copy.deepcopy(prepared["comparison"])
    replayed = project_owner_return(prepared=prepared, requests=requests, owner_return=seed)
    need(owner.get("candidate_ranges") == replayed["candidate_ranges"]
         and owner.get("comparison") == replayed["comparison"], "CURRENT_DESIGN_RESTART_DISPLAY_PROJECTION_CHANGED")


class _CurrentDesignOwnerService:
    """Private runner-held resources; never a caller-supplied qualification DTO."""
    def __init__(self, *, existing_original_entry, normal_loader, freeze_entry, admission):
        need(type(admission) is NewModelAdmission, "EXACT_CURRENT_DESIGN_ADMISSION_REQUIRED")
        admission.replay()
        original_api._borrow_original_entry(existing_original_entry, normal_loader)
        self._entry, self._loader, self._freeze_entry = existing_original_entry, normal_loader, freeze_entry
        self._admission, self._thread_id = admission, threading.get_ident()
        self.prepared = self.requests = self.capture_raw = self.owner_raw = None
        self._operations, self._history = {}, {}
        self.observations = {"owner_execute_commands": 0, "owner_freeze_commands": 0,
            "capture_preparations": 0, "new_Store_constructors": 0, "Agent_calls": 0, "LLM_calls": 0}
        self.restore_reason = None
        self._restore_published_current()

    def _restore_published_current(self):
        try:
            previous = self._admission.archive.current(self._admission.delivery["policy_ref"]["sha256"])
            if previous is None:
                return
            _, publication = previous
            prepared = document(self._admission.archive.read(publication["prepared_ref"]))
            capture_raw = self._admission.archive.read(publication["capture_ref"])
            repeated, blobs = prepare_current_design_source(capture_raw=capture_raw)
            repeated, blobs = self._admission.augment_source_inputs(repeated, blobs)
            requests = prepare_owner_requests_source(repeated, blobs)
            need(repeated == prepared, "CURRENT_DESIGN_RESTART_PREPARATION_CHANGED")
            self._admission.assert_preparation(prepared, requests)
            owner_raw = self._admission.archive.read(publication["owner_ref"])
            owner = document(owner_raw)
            from .coordinator import read_current_design_on_original_entry
            by_member = {row["member_record_id"]: row for row in requests["requests"]}
            for value in owner["results"]:
                reread = read_current_design_on_original_entry(entry=self._entry, normal_loader=self._loader,
                    admission=self._admission, reference=value["reference"], candidate=by_member[value["member_record_id"]]["normalized_candidate"])
                need(reread["read_admission"]["status"] == "current_accepted", "CURRENT_DESIGN_RESTART_READ_NOT_ACCEPTED")
                matches = [row for row in reread["results"] if row["reference"] == value["reference"]]
                need(len(matches) == 1 and all(matches[0].get(key) == value.get(key) for key in
                     ("object_id", "object_sha256", "context_sha256", "status", "value_lexeme", "unit", "quantity_basis", "module_D")),
                     "CURRENT_DESIGN_RESTART_ORIGINAL_VALUE_OR_SCOPE_CHANGED")
            need(owner["capture_pin"] == pin(capture_raw) and owner["preparation_sha256"] == prepared["preparation_sha256"],
                 "CURRENT_DESIGN_RESTART_PUBLICATION_IDENTITY_CHANGED")
            need(owner["request_id"] == publication["command"]["request_id"] and
                 publication["command"]["expected_preparation_sha256"] == prepared["preparation_sha256"],
                 "CURRENT_DESIGN_RESTART_COMMAND_IDENTITY_CHANGED")
            _validate_restored_projection(prepared=prepared, requests=requests, owner=owner)
            self.prepared, self.requests, self.capture_raw, self.owner_raw = prepared, requests, capture_raw, owner_raw
            self._operations[("execute", publication["command"]["request_id"])] = (canonical(publication["command"]), (200, canonical(self.read_transport())))
        except (ValueError, RuntimeError, OSError, KeyError, TypeError) as error:
            self.prepared = self.requests = self.capture_raw = self.owner_raw = None
            self.restore_reason = str(error)

    def _same_thread(self):
        need(threading.get_ident() == self._thread_id, "CURRENT_DESIGN_ORIGINAL_OWNER_THREAD_REQUIRED")

    def public_preparation(self):
        if self.prepared is None:
            return None
        result = {key: copy.deepcopy(value) for key, value in self.prepared.items() if key != "candidates"}
        result["owner_request_inputs"] = public_request_pins(self.requests)
        return result

    def read_transport(self):
        # Called only to publish bytes; HTTP GET reads the published transport cache.
        return {"schema_version": "mas-current-design-read-transport/0.1-source",
            "status": "owner_result" if self.owner_raw else "prepared" if self.prepared else "unavailable",
            "capture_raw_utf8": self.capture_raw.decode("utf-8") if self.capture_raw else None,
            "owner_raw_utf8": self.owner_raw.decode("utf-8") if self.owner_raw else None,
            "capture_pin": pin(self.capture_raw) if self.capture_raw else None,
            "owner_pin": pin(self.owner_raw) if self.owner_raw else None,
            "current_design_result_sha256": pin(self.owner_raw)["sha256"] if self.owner_raw else None,
            "preparation": self.public_preparation(), "owner_observations": dict(self.observations),
            "ordinary_archive_file_writes": self._admission.archive.writes,
            "reason": self.restore_reason if self.owner_raw is None and self.prepared is None else None,
            "effects": {**NO_EFFECTS, "read_only": True, "request_triggers_owner_read": False}}

    def _replay_operation(self, operation, command):
        key = (operation, command["request_id"])
        previous = self._operations.get(key)
        if previous is not None:
            need(previous[0] == canonical(command), "CURRENT_DESIGN_REQUEST_ID_BYTES_CONFLICT")
            return copy.deepcopy(previous[1])
        return None

    def handle(self, operation, payload):
        self._same_thread()
        if operation == "capture":
            prepared, blobs = prepare_current_design_source(capture_raw=payload)
            prepared, blobs = self._admission.augment_source_inputs(prepared, blobs)
            requests = prepare_owner_requests_source(prepared, blobs)
            self.prepared, self.requests, self.capture_raw, self.owner_raw = prepared, requests, payload, None
            self.observations["capture_preparations"] += 1
            return 200, canonical(self.read_transport())
        previous = self._replay_operation(operation, payload)
        if previous is not None:
            return previous
        need(self.prepared is not None, "CURRENT_DESIGN_CAPTURE_NOT_PREPARED")
        self._admission.replay()
        _, current_context_pin, _ = current_project_context()
        need(current_context_pin == self.prepared["project_context_pin"], "CURRENT_DESIGN_PROJECT_CONTEXT_CHANGED")
        if operation == "execute":
            need(payload["expected_preparation_sha256"] == self.prepared["preparation_sha256"], "CURRENT_DESIGN_PREPARATION_CHANGED")
            self._admission.assert_preparation(self.prepared, self.requests)
            self._admission.admit_preparation(entry=self._entry, normal_loader=self._loader, prepared=self.prepared,
                requests=self.requests, capture_raw=self.capture_raw)
            self.observations["owner_execute_commands"] += 1
            report = _dispatch_on_original_owner(existing_original_entry=self._entry, normal_loader=self._loader,
                admission=self._admission, prepared=self.prepared, requests=self.requests)
            report["request_id"] = payload["request_id"]
            report = project_owner_return(prepared=self.prepared, requests=self.requests, owner_return=report)
            self.owner_raw = canonical(report)
            previous = self._admission.archive.current(self._admission.delivery["policy_ref"]["sha256"])
            previous_ref = previous[0] if previous else None
            publication = {"schema_version": "mas-current-design-immutable-publication/0.1-source", "fixture_only": False,
                "policy_sha256": self._admission.delivery["policy_ref"]["sha256"], "command": copy.deepcopy(payload),
                "previous_publication_ref": previous_ref, "predecessor_kind": "accepted_owner_publication" if previous else "BASELINE",
                "prepared_ref": self._admission.archive.put(canonical(self.prepared)),
                "capture_ref": self._admission.archive.put(self.capture_raw), "owner_ref": self._admission.archive.put(self.owner_raw)}
            self._admission.archive.publish(publication, expected_previous_ref=previous_ref)
            self._history[pin(self.owner_raw)["sha256"]] = self.owner_raw
            response = 200 if report["results"] else 503, canonical(self.read_transport())
        elif operation == "freeze":
            need(self.owner_raw is not None and payload["expected_current_design_result_sha256"] == pin(self.owner_raw)["sha256"], "CURRENT_DESIGN_OWNER_RESULT_CHANGED")
            self._admission.assert_preparation(self.prepared, self.requests)
            self.observations["owner_freeze_commands"] += 1
            value = _freeze_on_original_owner(freeze_entry=self._freeze_entry, request_id=payload["request_id"],
                prepared=self.prepared, current_result=document(self.owner_raw))
            response = 200, canonical(value)
        else:
            raise ValueError("CLOSED_CURRENT_DESIGN_OPERATION_REQUIRED")
        self._operations[(operation, payload["request_id"])] = (canonical(payload), copy.deepcopy(response))
        return response
