"""One retained production port over current owner caches and scoped releases.

No caller root, owner object, callback, price or readiness flag is accepted.
The fixed normal readers retain their own source custody and qualifications.
Reading this port never constructs/recover-opens a Store or runs a calculation.
"""
from __future__ import annotations

import copy
import importlib
from pathlib import Path
import sys
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import HTTPRedirectHandler, Request

from .core import (NO_EFFECTS, ROOT_THREAD, RUNTIME_RELATIVE, Refusal, canonical,
    document, hash_value, need, pin, read_effects, unavailable, wall_id, workspace)

from common_base_read_r2.adapter import need as need_common_base
from application_endpoints_r1 import current_owner_endpoint
OWNER_BASE = current_owner_endpoint()["base_url"]
PROJECT_URL = "http://127.0.0.1:44919/api/project-context"
ORIGINAL_STORE_URL = "http://127.0.0.1:44929/eco-result.json"
MAX_BYTES = 32 * 1024 * 1024

# Fields are the exact existing common_base_read_r2 vocabulary, not new facets.
SOURCE_DIAGNOSTIC_FIELDS = {
    "ECO": ("identity", "physical", "service_life", "initial_installed_service_cost"),
    "SOC": ("identity", "social"),
    "CONSTRAINT": ("identity", "physical", "service_life"),
    "DATA_QUALITY": ("identity", "physical", "environment", "service_life",
                     "initial_installed_service_cost", "social"),
}


def source_consumer_use(purpose, scenario_id):
    need(purpose in SOURCE_DIAGNOSTIC_FIELDS and type(scenario_id) is str and bool(scenario_id),
         "OWNER_BRIDGE_EXACT_SOURCE_DIAGNOSTIC_PURPOSE_REQUIRED")
    return {"workflow_path": "Path_B", "task_id": purpose, "scenario_id": scenario_id,
            "use_scope_id": "material_mode_common_base_" + purpose.lower() + "_source_diagnostics"}


def _check_diagnostic_record(record, *, purpose, consumer, prepared, member_record_id, fields, receipt):
    selected = [row for row in prepared.get("selected_slots", []) if row.get("member_record_id") == member_record_id]
    need(selected, "OWNER_BRIDGE_DIAGNOSTIC_CURRENT_MEMBER_NOT_SELECTED")
    need(record.get("status") == "accepted_scoped_source_read" and record.get("fixture_only") is False
         and record.get("member_record_id") == member_record_id and record.get("consumer_use") == consumer
         and record.get("base_binding") == receipt["base_binding"] == prepared["base_binding"]
         and record.get("base_identity_sha256") == pin(canonical(receipt["base_binding"]))["sha256"]
         and record.get("base_binding", {}).get("mode_id") == "material_mode"
         and set(record.get("fields", {})) == set(fields),
         "OWNER_BRIDGE_DIAGNOSTIC_SOURCE_CONTEXT_OR_MODE_MISMATCH")
    for slot in selected:
        identity = slot.get("library_identity") or {}
        need(identity.get("mode_id") == "material_mode" and
             all(record.get("object_identity", {}).get(key) == identity.get(key) and type(identity.get(key)) is str
                 for key in ("authority_namespace_id", "permanent_object_id", "option_version"))
             and record.get("canonical_slot_id") == slot.get("canonical_slot_id"),
             "OWNER_BRIDGE_DIAGNOSTIC_PERMANENT_VERSION_OR_SLOT_MISMATCH")


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def _get(url):
    from standalone_core import loopback_http_opener

    request = Request(url, method="GET", headers={"Accept": "application/json", "Cache-Control": "no-store"})
    try:
        response = loopback_http_opener(_NoRedirect()).open(request, timeout=5)
    except HTTPError as error:
        response = error
    except (URLError, TimeoutError, OSError) as error:
        raise Refusal("OWNER_BRIDGE_PUBLISHED_TRANSPORT_UNAVAILABLE") from error
    with response:
        raw = response.read(MAX_BYTES + 1)
        need(len(raw) <= MAX_BYTES and response.headers.get_content_type() == "application/json",
             "OWNER_BRIDGE_BOUNDED_JSON_TRANSPORT_REQUIRED")
        need(response.code in (200, 503), "OWNER_BRIDGE_UNEXPECTED_READ_STATUS")
        return response.code, raw


class NormalOwnerPort:
    fixture_only = False

    def __init__(self, *, mode_id="material_mode", workflow_path="path_b", wall_unique_id=None):
        need(mode_id in ("material_mode", "component_mode"), "OWNER_BRIDGE_MODE_REQUIRED")
        need(workflow_path in ("path_a", "path_b"), "OWNER_BRIDGE_PATH_REQUIRED")
        if wall_unique_id is not None:
            wall_id(wall_unique_id)
        self.mode_id, self.workflow_path, self.wall_unique_id = mode_id, workflow_path, wall_unique_id
        self.workspace = workspace()
        self._cache, self.calls, self._members, self._gate, self._dependency_handles = {}, [], {}, None, []
        self._read_failures = {}
        self._entered = False

    def _module(self, name):
        """Only fixed installed files may supply the retained normal owner code."""
        root = self.workspace / RUNTIME_RELATIVE / "mas"
        if str(root) not in sys.path:
            sys.path.insert(0, str(root))
        module = importlib.import_module(name)
        loaded = Path(module.__file__).resolve()
        expected = root.joinpath(*name.split("."))
        expected = expected / "__init__.py" if expected.is_dir() else expected.with_suffix(".py")
        need(loaded == expected.resolve(), "OWNER_BRIDGE_INSTALLED_MODULE_ORIGIN_MISMATCH:" + name)
        return module

    def _dependencies(self):
        if self._entered:
            return
        from .retained import RetainedFiles
        manifest = document(Path(__file__).with_name("DEPENDENCY_PINS_R1.json").read_bytes())
        need(manifest["schema_version"] == "mas-owner-bridge-dependencies/0.1-source-candidate",
             "OWNER_BRIDGE_DEPENDENCY_MANIFEST_REQUIRED")
        held = RetainedFiles(self.workspace, manifest["files"])
        held.__enter__()
        self._dependency_handles.append(held)
        self._entered = True

    def _read(self, key, url):
        self._dependencies()
        if key in self._read_failures:
            raise self._read_failures[key]
        if key not in self._cache:
            try:
                status, raw = _get(url)
            except Exception as error:
                self._read_failures[key] = error
                self.calls.append({"kind": "published_owner_GET", "url": url, "method": "GET",
                    "status": "unavailable", "reason": getattr(error, "code", str(error)), "retry_within_cycle": False})
                raise
            value = document(raw)
            self._cache[key] = (status, raw, value)
            self.calls.append({"kind": "published_owner_GET", "url": url, "http_status": status,
                "raw_pin": pin(raw), "method": "GET", "request_triggers_owner_read": False})
        return self._cache[key]

    def project_context(self):
        status, raw, value = self._read("project_context", PROJECT_URL)
        if status != 200:
            reason = value.get("reason") if type(value) is dict else None
            raise Refusal(reason if type(reason) is str and reason else "OWNER_BRIDGE_PROJECT_CONTEXT_UNAVAILABLE")
        context = value.get("context")
        context_id = value.get("context_id")
        if type(context_id) is str and context_id.startswith("project-context-demo-sha256:"):
            need(type(context) is dict and context_id ==
                 "project-context-demo-sha256:" + pin(canonical(context))["sha256"],
                 "OWNER_BRIDGE_DEMO_CONTEXT_IDENTITY_MISMATCH")
            # The saved demo revision never rebinds the retained scientific input.
            context, context_id = value.get("legacy_context"), value.get("legacy_context_id")
        need(type(context) is dict and context_id ==
             "project-context-sha256:" + pin(canonical(context))["sha256"],
             "OWNER_BRIDGE_PROJECT_CONTEXT_IDENTITY_MISMATCH")
        return {"status": value.get("status"), "context": copy.deepcopy(context),
            "context_id": context_id, "source_ref": {"url": PROJECT_URL, **pin(raw)},
            "missing_fields": copy.deepcopy(value.get("missing_fields", [])),
            "files": copy.deepcopy(value.get("files", [])), "read_only": True}

    def demo_context(self):
        """Separate new input revision; never rebind a retained scientific result."""
        try:
            _, raw, value = self._read("demo_context", OWNER_BASE + "/project-context-demo.json")
            need(value.get("schema_version") in ("mas-project-context-demo-read/1.0", "mas-project-context-demo-read/2.0") and
                 value.get("status") in ("saved", "restored", "pending", "unavailable"),
                 "OWNER_BRIDGE_DEMO_CONTEXT_READ_SCHEMA_REQUIRED")
            if value.get("status") in ("saved", "restored"):
                context = value.get("context")
                need(type(context) is dict and
                     value.get("context_id") == "project-context-demo-sha256:" + pin(canonical(context))["sha256"],
                     "OWNER_BRIDGE_DEMO_CONTEXT_EXACT_HASH_REQUIRED")
                if value.get("new_cost_execution_eligible") is True:
                    from regional_project_context_r1 import current_scaffold_phase_weeks
                    need(value.get("context_schema_version") == "mas-project-context-demo/2.0",
                         "NEW_TWO_PHASE_CONTEXT_REVISION_REQUIRED")
                    current_scaffold_phase_weeks(context)
                else:
                    value = {**value, "complete": False, "new_cost_execution_eligible": False,
                             "historical_context_preserved": True, "reason": "NEW_TWO_PHASE_CONTEXT_REVISION_REQUIRED"}
            return {**copy.deepcopy(value), "source_ref": {"url": OWNER_BASE + "/project-context-demo.json", **pin(raw)},
                "old_scientific_context_rebound": False, "scientific_ready": False}
        except Exception as error:
            return {"schema_version": "mas-project-context-demo-read/2.0", "status": "unavailable",
                "reason": getattr(error, "code", str(error)), "context": None, "context_id": None,
                "context_revision_id": None, "old_scientific_context_rebound": False, "scientific_ready": False}

    def collection(self):
        if self.mode_id != "material_mode":
            return {"status": "unavailable", "schema_version": "mas-current-design-collection-read/0.1-source",
                "walls": [], "reason": "COMPONENT_MODE_CURRENT_OWNER_TRANSPORT_NOT_BOUND"}
        _, _, value = self._read("collection", OWNER_BASE + "/current-design/collection.json")
        need(value.get("schema_version") == "mas-current-design-collection-read/0.1-source"
             and type(value.get("walls")) is list, "OWNER_BRIDGE_CURRENT_COLLECTION_SCHEMA")
        read_effects(value.get("effects"))
        seen = set()
        rows = []
        for row in value["walls"]:
            uid = wall_id(row.get("wall_unique_id"))
            need(uid not in seen, "OWNER_BRIDGE_DUPLICATE_INSTANCE_ID")
            seen.add(uid)
            need(row.get("owner_scope", {}).get("mode_id") == self.mode_id,
                 "OWNER_BRIDGE_CROSS_MODE_OWNER_RESULT_REFUSED")
            if self.wall_unique_id is None or uid == self.wall_unique_id:
                rows.append(copy.deepcopy(row))
        if self.wall_unique_id is not None:
            need(len(rows) == 1, "OWNER_BRIDGE_REQUESTED_WALL_NOT_OBSERVED")
        return {**copy.deepcopy(value), "walls": rows}

    def base_gate(self):
        self._dependencies()
        need(self.mode_id == "material_mode", "COMPONENT_MODE_CURRENT_COMMON_BASE_OWNER_NOT_BOUND")
        if self._gate is None:
            module = self._module("new_model_execution_candidate_r1.admission")
            self._gate = module.load_common_base_read_binding()
        return self._gate

    def base_member(self, member_record_id, requested_fields, *, prepared, reader_purpose):
        # These diagnostic uses are Path B only. Refuse before opening or
        # replaying a Common Base authority that cannot authorize this Path.
        if reader_purpose in SOURCE_DIAGNOSTIC_FIELDS:
            need(self.workflow_path == "path_b", "OWNER_BRIDGE_SOURCE_DIAGNOSTICS_PATH_B_REQUIRED")
        from normal_entry_pool_bridge_r1 import protected_admission_replay
        with protected_admission_replay():
            gate = self.base_gate()
            receipt = gate.receipt()
            need(prepared["base_binding"] == receipt["base_binding"], "OWNER_BRIDGE_BASE_MODE_VERSION_OR_PIN_DRIFT")
            purposes = {
                "ENV": {"workflow_path": "Path_A" if self.workflow_path == "path_a" else "Path_B",
                    "task_id": "ENV", "scenario_id": prepared["project_context_id"],
                    "use_scope_id": "new_model_current_design_native_volume_50y"},
                "REVIT_MATERIAL_BINDING": {"workflow_path": "Path_A", "task_id": "REVIT_MATERIAL_BINDING",
                    "scenario_id": "local_selected_wall_engineering_reference_import",
                    "use_scope_id": "material_mode_common_base_reference_binding"},
            }
            if reader_purpose in SOURCE_DIAGNOSTIC_FIELDS:
                need(self.workflow_path == "path_b", "OWNER_BRIDGE_SOURCE_DIAGNOSTICS_PATH_B_REQUIRED")
                need(self.mode_id == "material_mode" and prepared.get("owner_scope", {}).get("mode_id") == self.mode_id
                     and receipt["base_binding"].get("mode_id") == self.mode_id,
                     "OWNER_BRIDGE_DIAGNOSTIC_MODE_MISMATCH")
                need(type(requested_fields) in (list, tuple) and requested_fields and
                     len(set(requested_fields)) == len(requested_fields) and
                     set(requested_fields).issubset(SOURCE_DIAGNOSTIC_FIELDS[reader_purpose]),
                     "OWNER_BRIDGE_DIAGNOSTIC_FIELD_OUTSIDE_PURPOSE_WHITELIST")
                need(member_record_id in receipt["allowed_member_record_ids"],
                     "OWNER_BRIDGE_DIAGNOSTIC_MEMBER_OUTSIDE_CURRENT_READ")
                purposes[reader_purpose] = source_consumer_use(reader_purpose, prepared.get("project_context_id"))
            need(reader_purpose in purposes, "CURRENT_COMMON_BASE_CONSUMER_USE_NOT_BOUND:" + str(reader_purpose))
            consumer = purposes[reader_purpose]
            if reader_purpose == "ENV":
                need(set(requested_fields).issubset({"identity", "physical", "environment", "service_life"}),
                     "OWNER_BRIDGE_ENV_SCOPED_READ_CANNOT_SUPPLY_OTHER_OWNER_USE")
            need(consumer in receipt["allowed_consumer_uses"], "OWNER_BRIDGE_EXACT_SCOPED_READ_USE_NOT_BOUND")
            key = (member_record_id, tuple(requested_fields), canonical(consumer))
            if key not in self._members:
                adapter = self._module("common_base_read_r2.adapter")
                retained = adapter.RetainedMember(gate, member_record_id, requested_fields, consumer).load()
                self._members[key] = retained
                self.calls.append({"kind": "retained_same_mode_common_base_member", "member_record_id": member_record_id,
                    "requested_fields": list(requested_fields), "consumer_use": consumer,
                    "base_identity_sha256": retained.record["base_identity_sha256"],
                    "calculation_use_admission_created": False})
            retained = self._members[key]
            # receipt above covers a cached view; load ends with the same gate
            # replay for a new view. Keep its independent lifetime refusal.
            need_common_base(not retained.closed, "COMMON_BASE_RETAINED_VIEW_ALREADY_CLOSED")
            if reader_purpose in SOURCE_DIAGNOSTIC_FIELDS:
                _check_diagnostic_record(retained.record, purpose=reader_purpose, consumer=consumer,
                    prepared=prepared, member_record_id=member_record_id, fields=requested_fields, receipt=receipt)
            return copy.deepcopy(retained.record)

    def eco(self, uid):
        _, raw, value = self._read("eco:" + wall_id(uid), OWNER_BASE + "/current-design/eco.json?" +
                                  urlencode({"wall_unique_id": uid}))
        need(value.get("schema_version") == "mas-current-design-eco-owner-return/0.1-source"
             and value.get("wall_unique_id") == uid and value.get("mode_id") == self.mode_id
             and value.get("fixture_only") is False, "OWNER_BRIDGE_ECO_IDENTITY_OR_MODE_REQUIRED")
        read_effects(value.get("read_effects"))
        return copy.deepcopy(value), {"url": OWNER_BASE + "/current-design/eco.json?" +
                                      urlencode({"wall_unique_id": uid}), **pin(raw)}

    def original_store(self):
        _, raw, value = self._read("original_store", ORIGINAL_STORE_URL)
        need(value.get("schema_version") == "mas-original-store-eco-result-read/1.0",
             "OWNER_BRIDGE_ORIGINAL_STORE_READ_SCHEMA")
        if value.get("status") in ("saved", "restored"):
            text = value.get("original_result_raw_utf8")
            need(type(text) is str and pin(text.encode("utf-8")) ==
                 {"bytes": value.get("stored_bytes"), "sha256": value.get("result_sha256")},
                 "OWNER_BRIDGE_ORIGINAL_STORE_RAW_INTEGRITY")
            need(value.get("fixture_only") is False and value.get("effects", {}).get("read_only") is True,
                 "OWNER_BRIDGE_ORIGINAL_STORE_PROVENANCE_REQUIRED")
        # This old first-wall freeze record is not rebound to each current wall.
        return {key: copy.deepcopy(item) for key, item in value.items() if key != "original_result_raw_utf8"}, pin(raw)

    def activation(self):
        from normal_entry_pool_bridge_r1 import protected_admission_replay
        # This Source-only phase ends before any caller's HTTP or business work.
        with protected_admission_replay():
            return self._activation()

    def _activation(self):
        """A fixed Root-installed selector is required before any new POST route."""
        cached = self._cache.get("activation")
        if cached is not None:
            for held in cached[1]:
                held.replay()
            return copy.deepcopy(cached[0])
        path = self.workspace / RUNTIME_RELATIVE / "mas/production_owner_bridge_r1/root_binding/current_owner_bridge_expected_binding.json"
        if not path.is_file():
            return {"status": "unavailable", "reason": "CURRENT_SEVEN_ROLE_OWNER_BRIDGE_SOURCE_NOT_ROOT_BOUND",
                "production_bridge_bound": False, "source_candidate_read_only": True}
        from .retained import RetainedFiles
        raw = path.read_bytes()
        selector_name = path.relative_to(self.workspace).as_posix()
        selector = RetainedFiles(self.workspace, [{"relative_path": selector_name, **pin(raw)}])
        selector.__enter__()
        self._dependency_handles.append(selector)
        selected = document(selector.raw[selector_name])
        need(set(selected) == {"schema_version", "status", "root_acceptance_ref", "root_source", "source_manifest_ref"}
             and selected["schema_version"] == "mas-seven-role-owner-bridge-expected/0.1-source-candidate"
             and selected["status"] == "active", "OWNER_BRIDGE_EXACT_ROOT_SELECTOR_REQUIRED")
        held = RetainedFiles(self.workspace, [selected["root_acceptance_ref"], selected["source_manifest_ref"]])
        held.__enter__()
        self._dependency_handles.append(held)
        acceptance = document(held.raw[selected["root_acceptance_ref"]["relative_path"]])
        gate = self.base_gate()
        gate.assert_root_projection(selected["root_source"])
        acceptance_ref = selected["root_acceptance_ref"]
        need(any(row.get("installed_relative_to_workspace") == acceptance_ref["relative_path"] and
                 all(row.get(key) == acceptance_ref[key] for key in ("bytes", "sha256"))
                 for row in selected["root_source"]["members"]),
             "OWNER_BRIDGE_ACCEPTANCE_NOT_IN_EXACT_ROOT_SOURCE")
        need(acceptance.get("issuer") == {"owner": "structure_control_plane", "role": "Root", "thread_id": ROOT_THREAD}
             and acceptance.get("current_binding") == gate.admission["current_binding"]
             and acceptance.get("decision") == "accepted_exact_seven_role_owner_bridge"
             and acceptance.get("source_manifest_ref") == selected["source_manifest_ref"],
             "OWNER_BRIDGE_ORIGINAL_ROOT_ACCEPTANCE_REQUIRED")
        manifest = document(held.raw[selected["source_manifest_ref"]["relative_path"]])
        source = RetainedFiles(self.workspace, manifest["files"])
        source.__enter__()
        self._dependency_handles.append(source)
        value = {"status": "active", "production_bridge_bound": True,
            "root_acceptance_ref": copy.deepcopy(selected["root_acceptance_ref"]), "authority_created": False}
        self._cache["activation"] = (value, (selector, held, source))
        return copy.deepcopy(value)

    def execute_eco(self, command):
        """Transport an exact explicit command to the serial original owner only."""
        activation = self.activation()
        need(activation.get("production_bridge_bound") is True, activation["reason"] if "reason" in activation else
             "CURRENT_SEVEN_ROLE_OWNER_BRIDGE_SOURCE_NOT_ROOT_BOUND")
        need(self.workflow_path == "path_b" and self.mode_id == "material_mode", "OWNER_BRIDGE_PATH_B_EXECUTION_REQUIRED")
        need(type(command) is dict and set(command) == {"request_id", "wall_unique_id",
             "expected_preparation_sha256", "expected_current_design_result_sha256"}, "OWNER_BRIDGE_CLOSED_ECO_COMMAND_REQUIRED")
        wall_id(command["request_id"])
        uid = wall_id(command["wall_unique_id"])
        hash_value(command["expected_preparation_sha256"])
        hash_value(command["expected_current_design_result_sha256"])
        rows = [row for row in self.collection()["walls"] if row["wall_unique_id"] == uid]
        need(len(rows) == 1, "OWNER_BRIDGE_EXECUTION_WALL_NOT_OBSERVED")
        transport = rows[0]["transport"]
        need(transport["preparation"]["preparation_sha256"] == command["expected_preparation_sha256"]
             and transport["current_design_result_sha256"] == command["expected_current_design_result_sha256"],
             "OWNER_BRIDGE_EXECUTION_INPUT_CHANGED")
        eligibility = (transport.get("current_design_qualification") or {}).get("eligibility", {})
        need(eligibility.get("installed_cost_eligible") is True,
             (transport.get("current_design_qualification") or {}).get("reason") or "OWNER_BRIDGE_COST_THICKNESS_NOT_QUALIFIED")
        current, current_pin = self.eco(uid)
        if (current.get("stale") is False and current.get("preparation_sha256") == command["expected_preparation_sha256"] and
                current.get("current_design_result_sha256") == command["expected_current_design_result_sha256"] and
                current.get("persistence", {}).get("status") in ("saved", "restored")):
            return {"status": "reused_original_owner_result", "owner_return": current, "source_ref": current_pin,
                "duplicate_calculation_prevented": True, "normal_owner_entry_invoked": False, "effects": dict(NO_EFFECTS)}
        # The original endpoint owns qualification, computation, idempotency and
        # its original Store persistence. The bridge calculates/persists nothing.
        api = self._module("new_model_display_r3.api")
        status, raw = api.owner_eco_http(raw=canonical(command))
        value = document(raw)
        return {"status": value.get("status", "unavailable"), "owner_return": value,
            "http_status": status, "raw_pin": pin(raw), "normal_owner_entry_invoked": True,
            "effects": {**NO_EFFECTS, "ECO_called": None, "Store_written": None},
            "effect_basis": "consult_original_owner_return_not_guessed_by_transport"}

    def finish(self):
        from normal_entry_pool_bridge_r1 import protected_admission_replay
        try:
            # Only the synchronous read-only replay group is protected.
            # All closes stay outside; no window spans HTTP, tools or SDK work.
            with protected_admission_replay():
                previous_gate = None
                for member in self._members.values():
                    if previous_gate is not None and member.gate is previous_gate:
                        # Adjacent views share this exact original gate. No read,
                        # action or lifetime boundary intervenes in this group.
                        need_common_base(not member.closed, "COMMON_BASE_RETAINED_VIEW_ALREADY_CLOSED")
                    else:
                        member.replay()
                    previous_gate = member.gate
                if self._gate is not None and self._gate is not previous_gate:
                    self._gate.replay()
                for held in self._dependency_handles:
                    held.replay()
        finally:
            self._cache.pop("activation", None)
            self._cache.pop("role_registry", None)
            if self._gate is not None:
                self._gate.close()
            for held in reversed(self._dependency_handles):
                held.__exit__(None, None, None)
