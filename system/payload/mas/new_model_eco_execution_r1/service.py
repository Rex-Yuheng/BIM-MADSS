"""One ECO extension around the unchanged genuine serial multiwall service.

The nested original service owns its component entry views. This wrapper opens
no Store, listener, worker or release. Its unbound ECO scope cannot stop ENV.
"""
from __future__ import annotations

import copy
import threading

from new_model_multiwall_r1.service import _MultiWallOwnerService as OriginalService
from .admission import CurrentDesignECOAdmission
from .inputs import canonical, need
from .applicability import (current_design_qualification, project_current_design_thickness_applicability)
from . import owner
from eight_agent_runtime_r1.outcomes import eco_acceptance


class _MultiWallECOOwnerService:
    def __init__(self, *, existing_original_entry, normal_loader, admission, freeze_entry=None,
                 eco_admission=None, eco_unavailable_reason=None):
        self.original = OriginalService(existing_original_entry=existing_original_entry,
            normal_loader=normal_loader, admission=admission, freeze_entry=freeze_entry)
        self._thread_id = self.original._thread_id
        self.applicability_cache, self.qualification_cache = {}, {}
        self.eco, self.eco_admission = None, eco_admission
        self.eco_reason = eco_unavailable_reason
        self._owns_eco_admission = eco_admission is None
        if eco_unavailable_reason is None:
            try:
                if self.eco_admission is None:
                    self.eco_admission = CurrentDesignECOAdmission()
                    self.eco_admission.load()
                self.eco = owner._bind_on_original_owner(original_multiwall_service=self.original,
                    admission=self.eco_admission)
            except (ValueError, KeyError, TypeError, OSError, RuntimeError) as error:
                self.eco_reason = str(error)
                # A failed ECO gate creates no fallback, result or global ENV
                # blocker. Partially opened read custody is closed by its owner.
                if self.eco is None and self._owns_eco_admission and self.eco_admission is not None:
                    self.eco_admission.close()
                    self.eco_admission = None
        for wall in self.original._walls:
            self._restore(wall)

    @property
    def observations(self):
        return dict(self.original.observations)

    def _restore(self, wall):
        # Source/material qualification is prepared independently of successful
        # ECO persistence restore. No GET calls this serial publication seam.
        overlay = None
        if self.eco is not None:
            try:
                overlay = self.eco.prepare_readonly_applicability(wall)
                self.eco.restore_current(wall)
            except (ValueError, KeyError, TypeError, OSError, RuntimeError) as error:
                self.eco.cache[wall] = owner._unavailable(wall, str(error))
        state = self.original._walls.get(wall)
        if overlay is None and state is not None and state.prepared is not None and state.capture_raw is not None:
            # Retain the exact original ENV/source route when ECO is unavailable;
            # absent price inputs stay unknown rather than becoming a quote.
            overlay = project_current_design_thickness_applicability(capture_raw=state.capture_raw,
                prepared=state.prepared, current_design_result_sha256=(owner.pin(state.owner_raw)["sha256"]
                    if state.owner_raw else None), owner_inputs_by_member=getattr(self.original._admission,
                        "thickness_inputs_by_member", {}), installed_inputs_by_member={})
        if overlay is None:
            self.applicability_cache.pop(wall, None)
            self.qualification_cache.pop(wall, None)
            return
        self.applicability_cache[wall] = copy.deepcopy(overlay)
        original_status = "owner_result" if state.owner_raw else "prepared" if state.prepared else "unavailable"
        self.qualification_cache[wall] = current_design_qualification(overlay, original_status)

    def _cached_overlay(self, wall):
        """Only copies already published operands; no owner/file/Store read."""
        state, overlay = self.original._walls.get(wall), self.applicability_cache.get(wall)
        if overlay is not None and state is not None and state.prepared is not None and (
                overlay["capture_pin"] == state.prepared["capture_pin"] and
                overlay["preparation_sha256"] == state.prepared["preparation_sha256"] and
                overlay["current_design_result_sha256"] == (owner.pin(state.owner_raw)["sha256"] if state.owner_raw else None)):
            return copy.deepcopy(overlay), copy.deepcopy(self.qualification_cache[wall])
        return None, None

    def _annotate_transport(self, transport, wall):
        value = copy.deepcopy(transport)
        overlay, qualification = self._cached_overlay(wall)
        if overlay is not None:
            value["material_thickness_applicability"] = overlay
            value["current_design_qualification"] = qualification
            if qualification["eligibility"]["independent_env_eligible"] is not True:
                value["status"], value["reason"] = "unavailable", qualification["reason"]
        return value

    def read_eco(self, wall):
        value = (self.eco.read(wall) if self.eco is not None else
                 owner._unavailable(wall, self.eco_reason or "CURRENT_DESIGN_ECO_NEW_USE_NOT_BOUND"))
        overlay, qualification = self._cached_overlay(wall)
        if overlay is not None:
            value["material_thickness_applicability"] = overlay
            value["current_design_qualification"] = qualification
        value["result_acceptance"] = eco_acceptance(value)
        value["accepted_result_refs"] = copy.deepcopy(value["result_acceptance"]["accepted_result_refs"])
        value["read_effects"] = {"read_only": True, "request_triggers_owner_read": False,
            "ECO_called": False, "ENV_called": False, "Store_called": False, "Store_written": False,
            "Host_called": False, "LLM_called": False, "Start_B_started": False}
        return value

    def read_eco_for_binding(self, *, wall_unique_id, capture_pin, preparation_sha256, current_design_result_sha256):
        """Read matching already-published receipts, including a viewed freeze."""
        if self.eco is None:
            return owner._unavailable(wall_unique_id, self.eco_reason or "CURRENT_DESIGN_ECO_NEW_USE_NOT_BOUND")
        return self.eco.read_original_binding(wall_unique_id=wall_unique_id, capture_pin=capture_pin,
            preparation_sha256=preparation_sha256, current_design_result_sha256=current_design_result_sha256)

    def bind_eco_operation(self, command):
        need(threading.get_ident() == self._thread_id and self.eco is not None,
             "CURRENT_DESIGN_ECO_ORIGINAL_OWNER_NOT_BOUND")
        return self.eco.bind_operation(command)

    def reconcile_eco_operation(self, *, saved_native_binding, owner_receipt=None, original_command=None):
        need(threading.get_ident() == self._thread_id and self.eco is not None,
             "CURRENT_DESIGN_ECO_ORIGINAL_OWNER_NOT_BOUND")
        if saved_native_binding is None:
            return self.eco.retain_unconfirmed_operation(command=original_command, owner_receipt=owner_receipt)
        return self.eco.reconcile_operation(saved_native_binding=saved_native_binding, owner_receipt=owner_receipt)

    def read_collection(self):
        value = self.original.read_collection()
        for row in value["walls"]:
            wall = row["wall_unique_id"]
            row["transport"] = self._annotate_transport(row["transport"], wall)
            for field in ("material_thickness_applicability", "current_design_qualification"):
                if field in row["transport"]:
                    row[field] = copy.deepcopy(row["transport"][field])
            row["status"] = row["transport"]["status"]
            row["reason"] = row["transport"].get("reason")
            row["ECO"] = self.read_eco(wall)
        value["shared_ECO"] = {"status": "not_applicable", "reason": "INDEPENDENT_WALL_COMPARISON_SCENARIOS_NOT_ADDITIVE",
            "value_lexeme": None, "physical_shared_event_zone_interval_required_for_future_multicomponent_package": True}
        return value

    def read_transport(self, wall_unique_id=None):
        wall = wall_unique_id or self.original._admission.policy["multiwall_scope"]["preserved_first_wall"]["wall_unique_id"]
        return self._annotate_transport(self.original.read_transport(wall_unique_id), wall)

    def handle(self, operation, payload):
        need(threading.get_ident() == self._thread_id, "CURRENT_DESIGN_ECO_ORIGINAL_OWNER_THREAD_REQUIRED")
        if operation == "eco_execute":
            command = owner.validate_command(payload)
            value = (self.eco.execute(command) if self.eco is not None else
                owner._unavailable(command["wall_unique_id"], self.eco_reason or "CURRENT_DESIGN_ECO_NEW_USE_NOT_BOUND"))
            response = copy.deepcopy(value)
            response["submitted_request_id"] = command["request_id"]
            # A returned pin is still an observation when persistence could not
            # be confirmed. Every consumer receives the same explicit facts.
            acceptance = eco_acceptance(response)
            response["result_acceptance"] = acceptance
            response["accepted_result_refs"] = copy.deepcopy(acceptance["accepted_result_refs"])
            return (200 if acceptance["accepted_result_refs"] else 503), canonical(response)
        response = self.original.handle(operation, payload)
        if operation == "capture":
            wall = owner.document(payload)["observation"]["wall"]["unique_id"]
            self._restore(wall)
        # Capturing invalidates the old cost by its native hash. A later genuine
        # A result may restore the matching Store observation without any math.
        if operation == "execute":
            wall = payload["wall_unique_id"]
            if self._cached_overlay(wall)[0] is None:
                self._restore(wall)
            # Restored operation responses are historical bytes. Their current
            # public use must retain the same qualification as GET/collection.
            value = self._annotate_transport(owner.document(response[1]), wall)
            return (503 if value.get("status") == "unavailable" else response[0]), canonical(value)
        return response

    def close_eco_custody(self):
        if owner._CURRENT is self.eco:
            owner._CURRENT = None
        if self._owns_eco_admission and self.eco_admission is not None:
            self.eco_admission.close()
