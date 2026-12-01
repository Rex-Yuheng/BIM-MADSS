"""Serial adapter in the original owner thread, sharing its genuine entry/loader."""
from __future__ import annotations

import copy
import threading

from .admission import NewModelAdmission
from .inputs import NO_EFFECTS, canonical, document, pin, need, _prepare_on_held_admission, current_project_context
from .owner import _dispatch_on_original_owner, _freeze_on_original_owner
from new_model_execution_candidate_r1.projection import project_owner_return
from .requests import prepare_owner_requests_source, public_request_pins
from env_candidate_execution_seam.owner_source_successor_r2.adapter import api as original_api


class _RestoreRead:
    def __init__(self, owner, inventory, catalog):
        self.owner, self.inventory, self.catalog = owner, inventory, catalog
        self.thread, self.active, self.error = threading.get_ident(), True, None
        self.walls, self.operations = {}, dict(owner._operations)

    def check(self, admission):
        need(self.active and threading.get_ident() == self.thread and self.owner._admission is admission,
             "MULTIWALL_EXACT_ACTIVE_RESTORE_READ_REQUIRED")
        self.inventory.check(admission.archive)


class _RestoreBundle:
    def __init__(self, scope, component, previous, capture_raw, prepared, blobs):
        self.scope, self.component = scope, component
        self.previous, self.capture_raw = copy.deepcopy(previous), capture_raw
        self.prepared, self.blobs = copy.deepcopy(prepared), dict(blobs)
        self.prepared_pin, self.used = pin(canonical(self.prepared)), False

    def take(self, admission, component, previous, capture_raw):
        try:
            self.scope.check(admission)
            need(not self.used and self.component == component and self.previous == previous
                 and self.capture_raw == capture_raw and self.prepared["owner_scope"]["component_id"] == component
                 and pin(canonical(self.prepared)) == self.prepared_pin,
                 "MULTIWALL_RESTORE_BUNDLE_SCOPE_OR_INPUT_CHANGED")
            admission.replay()
            self.scope.catalog.replay()
            self.used = True
            return copy.deepcopy(self.prepared), dict(self.blobs)
        except BaseException as error:
            if self.scope.error is None:
                self.scope.error = error
            raise


def _validate_restored_projection(*, prepared, requests, owner):
    """Reproduce cached display fields from freshly replayed native inputs.

    Original result values are independently reread by the caller on the same
    genuine entry. This check binds the publication's display to those values
    and the exact current preparation; it does not perform ENV assessment.
    """
    need(owner.get("fixture_only") is prepared["fixture_only"] and owner.get("mode_id") == "material_mode"
         and owner.get("path_id") == "Path_A", "CURRENT_DESIGN_RESTART_OWNER_SCOPE_CHANGED")
    for key in ("project_context_id", "project_context", "owner_scope", "scientific_component_association", "snapshot_identity", "selected_slots",
                "shared_replacement_schedule", "base_binding", "base_use_refs"):
        need(owner.get(key) == prepared[key], "CURRENT_DESIGN_RESTART_NATIVE_CONTEXT_OR_BASE_CHANGED:" + key)
    seed = copy.deepcopy(owner)
    seed["comparison"] = copy.deepcopy(prepared["comparison"])
    replayed = project_owner_return(prepared=prepared, requests=requests, owner_return=seed)
    need(owner.get("candidate_ranges") == replayed["candidate_ranges"]
         and owner.get("comparison") == replayed["comparison"], "CURRENT_DESIGN_RESTART_DISPLAY_PROJECTION_CHANGED")


class _WallOwnerService:
    """Private runner-held resources; never a caller-supplied qualification DTO."""
    def __init__(self, *, existing_original_entry, normal_loader, freeze_entry, admission, component_id, restore=False,
                 _restore_bundle=None):
        need(type(admission) is NewModelAdmission, "EXACT_CURRENT_DESIGN_ADMISSION_REQUIRED")
        admission.replay()
        original_api._borrow_original_entry(existing_original_entry, normal_loader)
        self._entry, self._loader, self._freeze_entry = existing_original_entry, normal_loader, freeze_entry
        self._admission, self._thread_id = admission, threading.get_ident()
        self.component_id, self.publication_ref, self.predecessor_publication_ref = component_id, None, None
        self._published_operation = None
        self.prepared = self.requests = self.capture_raw = self.owner_raw = None
        self._operations, self._history = {}, {}
        self.observations = {"owner_execute_commands": 0, "owner_freeze_commands": 0,
            "capture_preparations": 0, "new_Store_constructors": 0, "Agent_calls": 0, "LLM_calls": 0}
        self.restore_reason = None
        if restore:
            self._restore_published_current(_restore_bundle=_restore_bundle)

    def _restore_published_current(self, *, _restore_bundle=None):
        try:
            if _restore_bundle is None:
                previous = self._admission.archive.current(self._admission.delivery["policy_ref"]["sha256"], self.component_id)
            else:
                need(type(_restore_bundle) is _RestoreBundle, "MULTIWALL_PRIVATE_RESTORE_BUNDLE_REQUIRED")
                _restore_bundle.scope.check(self._admission)
                previous = _restore_bundle.scope.inventory.current(self.component_id)
            if previous is None:
                return
            self.publication_ref, publication = previous
            self.predecessor_publication_ref = publication["previous_publication_ref"]
            prepared = document(self._admission.archive.read(publication["prepared_ref"]))
            capture_raw = self._admission.archive.read(publication["capture_ref"])
            if _restore_bundle is None:
                repeated, blobs = _prepare_on_held_admission(capture_raw=capture_raw, admission=self._admission)
            else:
                repeated, blobs = _restore_bundle.take(self._admission, self.component_id, previous, capture_raw)
            repeated, blobs = self._admission.augment_source_inputs(repeated, blobs)
            requests = prepare_owner_requests_source(repeated, blobs,
                owner_thickness_inputs_by_member=self._admission.thickness_inputs_by_member,
                owner_dimension_inputs_by_member=self._admission.dimension_inputs_by_member)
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
            self._published_operation = copy.deepcopy(publication)
        except (ValueError, RuntimeError, OSError, KeyError, TypeError) as error:
            self.prepared = self.requests = self.capture_raw = self.owner_raw = None
            self._published_operation = None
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
        from .dimension_binding import project_dimension_identity
        dimension = (project_dimension_identity(capture_raw=self.capture_raw, prepared=self.prepared,
            owner_raw=self.owner_raw, owner_inputs=self._admission.dimension_inputs_by_member, requests=self.requests)
            if self.capture_raw is not None and self.prepared is not None else None)
        result = {"schema_version": "mas-current-design-read-transport/0.1-source",
            "material_dimension_identity": dimension,
            "status": "owner_result" if self.owner_raw else "prepared" if self.prepared else "unavailable",
            "capture_raw_utf8": self.capture_raw.decode("utf-8") if self.capture_raw else None,
            "owner_raw_utf8": self.owner_raw.decode("utf-8") if self.owner_raw else None,
            "capture_pin": pin(self.capture_raw) if self.capture_raw else None,
            "owner_pin": pin(self.owner_raw) if self.owner_raw else None,
            "current_design_result_sha256": pin(self.owner_raw)["sha256"] if self.owner_raw else None,
            "component_id": self.component_id, "publication_ref": copy.deepcopy(self.publication_ref),
            "predecessor_publication_ref": copy.deepcopy(self.predecessor_publication_ref),
            "preparation": self.public_preparation(), "owner_observations": dict(self.observations),
            "ordinary_archive_file_writes": self._admission.archive.writes,
            "reason": self.restore_reason if self.owner_raw is None and self.prepared is None else None,
            "effects": {**NO_EFFECTS, "read_only": True, "request_triggers_owner_read": False}}
        recovery = self._published_operation_recovery()
        if recovery is not None:
            result["original_operation_recovery"] = recovery
        return result

    def _published_operation_recovery(self):
        """Describe only a publication already checked on the original Owner thread."""
        self._same_thread()
        publication = self._published_operation
        if publication is None:
            return None
        command = publication["command"]
        previous = self._operations.get(("execute", command["request_id"]))
        if previous is None:
            return None
        need(previous[0] == canonical(command) and self.prepared is not None and self.owner_raw is not None,
             "CURRENT_DESIGN_RECOVERED_COMMAND_IDENTITY_CHANGED")
        owner = document(self.owner_raw)
        need(publication["schema_version"] == "mas-current-design-component-publication/0.1-source"
             and publication["fixture_only"] is False
             and publication["policy_sha256"] == self._admission.delivery["policy_ref"]["sha256"]
             and publication["component_id"] == self.component_id
             and publication["wall_unique_id"] == self.prepared["native_binding"]["wall"]["unique_id"]
             and owner["request_id"] == command["request_id"]
             and command["expected_preparation_sha256"] == self.prepared["preparation_sha256"]
             and owner["mode_id"] == self.prepared["owner_scope"]["mode_id"] == "material_mode"
             and owner["path_id"] == self.prepared["owner_scope"]["path_id"] == "Path_A"
             and owner["owner_scope"] == self.prepared["owner_scope"]
             and owner["project_context_id"] == self.prepared["project_context_id"],
             "CURRENT_DESIGN_RECOVERED_PUBLICATION_SCOPE_CHANGED")
        for key, raw in (("capture_ref", self.capture_raw), ("prepared_ref", canonical(self.prepared)),
                         ("owner_ref", self.owner_raw)):
            need({name: publication[key][name] for name in ("bytes", "sha256")} == pin(raw),
                 "CURRENT_DESIGN_RECOVERED_PUBLICATION_BYTES_CHANGED:" + key)
        publication_raw = canonical(publication)
        need({name: self.publication_ref[name] for name in ("bytes", "sha256")} == pin(publication_raw),
             "CURRENT_DESIGN_RECOVERED_PUBLICATION_REFERENCE_CHANGED")
        return {"schema_version": "mas-current-design-owner-publication-recovery/1.0",
                "operation": "execute", "request_id": command["request_id"], "command": copy.deepcopy(command),
                "mode_id": "material_mode", "path_id": "Path_A", "component_id": self.component_id,
                "project_context_id": self.prepared["project_context_id"],
                "owner_scope": copy.deepcopy(self.prepared["owner_scope"]),
                "policy_sha256": publication["policy_sha256"], "publication_ref": copy.deepcopy(self.publication_ref),
                "publication_raw_utf8": publication_raw.decode("utf-8"),
                **{key: copy.deepcopy(publication[key]) for key in ("capture_ref", "prepared_ref", "owner_ref")}}

    def _replay_operation(self, operation, command):
        key = (operation, command["request_id"])
        previous = self._operations.get(key)
        if previous is not None:
            need(previous[0] == canonical(command), "CURRENT_DESIGN_REQUEST_ID_BYTES_CONFLICT")
            return copy.deepcopy(previous[1])
        return None

    def _current_execution_refusal_response(self):
        from .thickness_binding import current_design_thickness_refusal
        refusal = current_design_thickness_refusal(prepared=self.prepared, requests=self.requests,
            owner_inputs_by_member=self._admission.thickness_inputs_by_member,
            dimension_inputs_by_member=self._admission.dimension_inputs_by_member)
        if refusal is None:
            return None
        value = self.read_transport()
        value.update(status="unavailable", reason=refusal["reason"], current_execution_refusal=refusal)
        return 503, canonical(value)

    def handle(self, operation, payload):
        self._same_thread()
        if operation == "capture":
            prepared, blobs = _prepare_on_held_admission(capture_raw=payload, admission=self._admission)
            prepared, blobs = self._admission.augment_source_inputs(prepared, blobs)
            requests = prepare_owner_requests_source(prepared, blobs,
                owner_thickness_inputs_by_member=self._admission.thickness_inputs_by_member,
                owner_dimension_inputs_by_member=self._admission.dimension_inputs_by_member)
            need(prepared["owner_scope"]["component_id"] == self.component_id, "MULTIWALL_CAPTURE_COMPONENT_MISMATCH")
            self.prepared, self.requests, self.capture_raw, self.owner_raw = prepared, requests, payload, None
            self._published_operation = None
            self.observations["capture_preparations"] += 1
            return 200, canonical(self.read_transport())
        previous = self._replay_operation(operation, payload)
        if previous is not None:
            if operation == "execute":
                # Validate the operation's original bytes first, then apply the
                # current qualification without rewriting restored history.
                need(self.prepared is not None, "CURRENT_DESIGN_CAPTURE_NOT_PREPARED")
                need(payload["expected_preparation_sha256"] == self.prepared["preparation_sha256"],
                    "CURRENT_DESIGN_PREPARATION_CHANGED")
                # Replay the original independent-slot result; whole-wall
                # numeric eligibility remains in its typed Owner/display fields.
            return previous
        need(self.prepared is not None, "CURRENT_DESIGN_CAPTURE_NOT_PREPARED")
        self._admission.replay()
        _, current_context_pin, _ = current_project_context()
        need(current_context_pin == self.prepared["project_context_pin"], "CURRENT_DESIGN_PROJECT_CONTEXT_CHANGED")
        if operation == "execute":
            need(payload["expected_preparation_sha256"] == self.prepared["preparation_sha256"], "CURRENT_DESIGN_PREPARATION_CHANGED")
            self._admission.assert_preparation(self.prepared, self.requests)
            # One invalid current slot cannot skip the other independent
            # member gates. Whole-wall totals and explicit freeze stay blocked.
            self._admission.admit_preparation(entry=self._entry, normal_loader=self._loader, prepared=self.prepared,
                requests=self.requests, capture_raw=self.capture_raw)
            self.observations["owner_execute_commands"] += 1
            report = _dispatch_on_original_owner(existing_original_entry=self._entry, normal_loader=self._loader,
                admission=self._admission, prepared=self.prepared, requests=self.requests)
            report["request_id"] = payload["request_id"]
            report = project_owner_return(prepared=self.prepared, requests=self.requests, owner_return=report)
            self.owner_raw = canonical(report)
            previous = self._admission.archive.current(self._admission.delivery["policy_ref"]["sha256"], self.component_id)
            previous_ref = previous[0] if previous else None
            publication = {"schema_version": "mas-current-design-component-publication/0.1-source", "fixture_only": False,
                "component_id": self.component_id, "wall_unique_id": self.prepared["native_binding"]["wall"]["unique_id"],
                "policy_sha256": self._admission.delivery["policy_ref"]["sha256"], "command": copy.deepcopy(payload),
                "previous_publication_ref": previous_ref, "predecessor_kind": "accepted_owner_publication" if previous else "BASELINE",
                "prepared_ref": self._admission.archive.put(canonical(self.prepared)),
                "capture_ref": self._admission.archive.put(self.capture_raw), "owner_ref": self._admission.archive.put(self.owner_raw)}
            self.publication_ref = self._admission.archive.publish(publication, expected_previous_ref=previous_ref)
            self._published_operation = copy.deepcopy(publication)
            self.predecessor_publication_ref = previous_ref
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


class _MultiWallOwnerService:
    """One main-thread owner; collection GET is published cache only."""
    def __init__(self, *, existing_original_entry, normal_loader, admission, freeze_entry=None):
        from .entry import _OriginalComponentViews
        need(type(admission) is NewModelAdmission, "MULTIWALL_FIXED_ADMISSION_REQUIRED")
        self._admission, self._loader = admission, normal_loader
        self._views = _OriginalComponentViews(existing_original_entry=existing_original_entry,
            normal_loader=normal_loader, admission=admission)
        self._thread_id = threading.get_ident()
        self._walls, self._operations = {}, {}
        self.restore_reason = None
        self.observations = {"owner_execute_commands": 0, "owner_freeze_commands": 0,
            "capture_preparations": 0, "new_Store_constructors": 0, "Agent_calls": 0, "LLM_calls": 0}
        self._restore_all()

    def _wall(self, prepared, *, restore=False, _restore_bundle=None):
        from path_b_start_freeze_r1.owner_store import LocalProjectPathBFreezeEntry
        wall = prepared["native_binding"]["wall"]["unique_id"]
        component = prepared["owner_scope"]["component_id"]
        walls = self._walls
        if _restore_bundle is not None:
            need(type(_restore_bundle) is _RestoreBundle and _restore_bundle.scope.owner is self,
                 "MULTIWALL_ORIGINAL_RESTORE_OWNER_REQUIRED")
            _restore_bundle.scope.check(self._admission)
            walls = _restore_bundle.scope.walls
        if wall not in walls:
            entry = self._views.for_preparation(prepared)
            walls[wall] = _WallOwnerService(existing_original_entry=entry, normal_loader=self._loader,
                freeze_entry=LocalProjectPathBFreezeEntry(existing_original_entry=entry),
                admission=self._admission, component_id=component, restore=restore, _restore_bundle=_restore_bundle)
        need(walls[wall].component_id == component, "MULTIWALL_NATIVE_COMPONENT_MISMATCH")
        return walls[wall]

    def _restore_all(self):
        try:
            from new_model_execution_candidate_r1.common_source import fixed_source_catalog
            with self._admission.archive.scoped_heads(self._admission.delivery["policy_ref"]["sha256"]) as inventory:
                heads = inventory.heads()
                if not heads:
                    return
                with fixed_source_catalog() as catalog:
                    scope = _RestoreRead(self, inventory, catalog)
                    try:
                        for component, previous in heads.items():
                            publication = previous[1]
                            capture = self._admission.archive.read(publication["capture_ref"])
                            prepared, blobs = _prepare_on_held_admission(capture_raw=capture, admission=self._admission, _catalog=catalog)
                            need(prepared["owner_scope"]["component_id"] == component
                                 and prepared["native_binding"]["wall"]["unique_id"] == publication["wall_unique_id"],
                                 "MULTIWALL_RESTORED_PUBLICATION_COMPONENT_MISMATCH")
                            bundle = _RestoreBundle(scope, component, previous, capture, prepared, blobs)
                            state = self._wall(prepared, restore=True, _restore_bundle=bundle)
                            for key, operation in state._operations.items():
                                need(key not in scope.operations or scope.operations[key][0] == operation[0],
                                     "MULTIWALL_RESTORED_REQUEST_ID_BYTES_CONFLICT")
                                scope.operations[key] = copy.deepcopy(operation)
                        if scope.error is not None:
                            raise scope.error
                    finally:
                        scope.active = False
            self._walls.update(scope.walls)
            self._operations = scope.operations
        except (ValueError, RuntimeError, OSError, KeyError, TypeError) as error:
            self.restore_reason = str(error)

    def read_collection(self):
        first = self._admission.policy["multiwall_scope"]["preserved_first_wall"]["wall_unique_id"]
        rows = []
        for wall in sorted(self._walls, key=lambda value: (value != first, value)):
            state = self._walls[wall]
            prepared = state.prepared
            association = prepared["scientific_component_association"] if prepared else self._admission._associations[state.component_id]
            rows.append({"wall_unique_id": wall, "observed_component_scope_id": association["observed_component_scope_id"],
                "component_id": state.component_id, "owner_scope": copy.deepcopy(association["owner_scope"]),
                "transport": state.read_transport(), "publication_ref": copy.deepcopy(state.publication_ref),
                "predecessor_publication_ref": copy.deepcopy(state.predecessor_publication_ref)})
        result = {"schema_version": "mas-current-design-collection-read/0.1-source",
            "status": "available" if rows else "unavailable", "reason": self.restore_reason,
            "maximum_walls": 3, "default_wall_unique_id": first, "walls": rows,
            "shared_ECO": {"status": "unavailable", "reason": "MULTIWALL_SHARED_ECO_PROJECT_USE_NOT_BOUND", "value_lexeme": None},
            "effects": {**NO_EFFECTS, "read_only": True, "request_triggers_owner_read": False}}
        # The original serial Owner already accepted these preparations. Reuse
        # its publication; no second cache, Store or HTTP-triggered freeze.
        from pathlib import Path
        from unified_assessment_r1.catalogue.catalogue_provider import load_catalogue
        from unified_assessment_r1.owner_snapshot import attach_assessment_scope
        catalogue_root = Path(__file__).resolve().parents[1] / "unified_assessment_r1/catalogue"
        return attach_assessment_scope(result,
            [state.prepared for state in self._walls.values() if state.prepared is not None],
            load_catalogue(catalogue_root), selected_scope=self._admission.policy.get("canonical_assessment_scope"))


    def read_transport(self, wall_unique_id=None):
        wall = wall_unique_id or self._admission.policy["multiwall_scope"]["preserved_first_wall"]["wall_unique_id"]
        if wall in self._walls:
            return self._walls[wall].read_transport()
        from .transport import unavailable
        return document(unavailable("MULTIWALL_REQUESTED_WALL_NOT_OBSERVED"))

    def handle(self, operation, payload):
        need(threading.get_ident() == self._thread_id, "MULTIWALL_ORIGINAL_OWNER_THREAD_REQUIRED")
        if operation == "capture":
            prepared, _ = _prepare_on_held_admission(capture_raw=payload, admission=self._admission)
            wall = prepared["native_binding"]["wall"]["unique_id"]
            previous = prepared["scientific_component_association"]["previous_capture_ref"]
            current = self._walls.get(wall)
            if previous is not None:
                need(current is not None and current.capture_raw is not None and
                    {key: previous[key] for key in ("bytes", "sha256")} == pin(current.capture_raw),
                    "MULTIWALL_PREVIOUS_CAPTURE_MISMATCH")
            state = self._wall(prepared)
        else:
            key = (operation, payload["request_id"])
            if key in self._operations:
                prior, response = self._operations[key]
                need(prior == canonical(payload), "MULTIWALL_REQUEST_ID_BYTES_CONFLICT")
                return copy.deepcopy(response)
            wall = payload["wall_unique_id"]
            need(wall in self._walls, "MULTIWALL_REQUESTED_WALL_NOT_PREPARED")
            state = self._walls[wall]
        response = state.handle(operation, payload)
        if operation != "capture":
            self._operations[(operation, payload["request_id"])] = (canonical(payload), copy.deepcopy(response))
        self.observations = {key: sum(item.observations[key] for item in self._walls.values())
                             for key in self.observations}
        return response
