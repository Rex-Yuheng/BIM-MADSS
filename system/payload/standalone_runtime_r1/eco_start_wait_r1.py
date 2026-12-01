"""Owner/Web initialization observation on the original controller/children.

The observation window is a checkpoint for an exactly identified, retained
owner that has not published its first observation. It is not a cancellation
deadline. The selected current profile checks the live original project and
its existing transport; the explicit historical profile retains full health.
"""
from __future__ import annotations

from dataclasses import replace
from datetime import datetime
import subprocess
import sys
import threading
import time
import uuid
from pathlib import Path
import re
from sqlite3 import Error as SqliteError

from runtime_environment import HERE, NODE
from startup_diagnostics_r1 import call, event

if str(HERE.parent / "standalone_r1") not in sys.path:
    sys.path.insert(0, str(HERE.parent / "standalone_r1"))
import standalone_core as core


INITIALIZING = "ECO_OWNER_INITIALIZING_BEFORE_FIRST_OBSERVATION"
WEB_QUALIFICATION_BEGIN = "MAS_WEB_CONTEXT_ASSETS_QUALIFICATION_BEGIN"
WEB_TIMING_SCOPE = "same_web_process_self_report_not_native_birth_or_ready"
WEB_ENTRY = "mas/new_model_display_r5/display_server.mjs"


def _web_source_checkpoint(supervisor, service, prior=None):
    """Check the same already-held selected Node Source, never a new grant.

    Installed admission replays its own retained exact reader; historical
    admission replays its pooled Native handle. Neither path acquires another
    pool or caches a file or business fact. Each use checks original custody
    and the exact current build. No admission window spans a child/wait.
    """
    import normal_entry_pool_bridge_r1 as bridge
    core.need(service.name == "web" and service.command == (
        str(NODE), str(HERE.parent / WEB_ENTRY), "--port", "43808", "--mas-status-port", "44909")
        and service.cwd == HERE.parent, "WEB_WAIT_EXACT_SELECTED_NODE_COMMAND_REQUIRED")
    core.need(getattr(supervisor.admission, "closed", True) is False,
              "WEB_WAIT_ORIGINAL_ADMISSION_CLOSED")
    try:
        view = bridge.selected_runtime_build_view()
        pool = bridge._ACTIVE
        core.need(pool is not None and pool.selected_runtime_build() is view
            and bridge._ACTIVE_ROOT_MEMBERS is view.root_members,
            "WEB_WAIT_ORIGINAL_SELECTED_CUSTODY_CHANGED")
        name = view.runtime_relative + "/" + WEB_ENTRY
        reference = view.member_ref(name)
        if type(pool.scope) is bridge.InstallationSourceScope:
            reader = bridge.installed_ordinary_runtime_ports()["read_exact"]
            raw = reader(pool.artifact_layout.local_ref(name))
            token = (pool, view, reader, raw, reference)
        else:
            entry = pool.entries.get(name)
            core.need(entry is not None, "WEB_WAIT_SELECTED_NODE_NATIVE_HANDLE_NOT_HELD")
            raw = pool._locked_bytes(entry, name)
            token = (pool, view, entry, raw, reference)
        if prior is not None:
            core.need(all(token[index] is prior[index] for index in range(4))
                and reference == prior[4], "WEB_WAIT_SELECTED_NODE_GENERATION_CHANGED")
        return token
    except core.Refused:
        raise
    except (OSError, ValueError, RuntimeError) as error:
        raise core.Refused("WEB_WAIT_SELECTED_SOURCE_UNAVAILABLE:" + str(error)) from error


def _web_qualification_marker(child):
    """One process-bound diagnostic phase. It never supplies health/birth."""
    rows = []
    for line in tuple(child.lines):
        try:
            value = core.document(line)
        except (ValueError, UnicodeError, core.Refused):
            continue
        if isinstance(value, dict) and value.get("status") == WEB_QUALIFICATION_BEGIN:
            rows.append(value)
    core.need(len(rows) == 1, "WEB_WAIT_ONE_ORIGINAL_QUALIFICATION_MARKER_REQUIRED")
    row = rows[0]
    core.need(set(row) == {"status", "pid", "utc", "monotonic_ns", "timing_scope"}
        and type(row["pid"]) is int and row["pid"] == child.process.pid
        and type(row["monotonic_ns"]) is str and row["monotonic_ns"].isdigit()
        and int(row["monotonic_ns"]) > 0 and type(row["utc"]) is str
        and row["utc"].endswith("Z") and row["timing_scope"] == WEB_TIMING_SCOPE,
        "WEB_WAIT_ORIGINAL_QUALIFICATION_MARKER_MISMATCH")
    try:
        utc = datetime.fromisoformat(row["utc"])
        core.need(utc.utcoffset() is not None and utc.utcoffset().total_seconds() == 0,
                  "WEB_WAIT_QUALIFICATION_UTC_REQUIRED")
    except ValueError as error:
        raise core.Refused("WEB_WAIT_QUALIFICATION_UTC_REQUIRED") from error
    return row


def owner_health(read_live, full_health, *, profile="legacy_persistence", original_store=None):
    """Distinguish the actual initial diagnostic DTO from ready or malformed."""
    live = read_live(44909, "/status.json")
    core.need(isinstance(live, dict) and live.get("schema_version") == "mas-owner-live-status/1.0"
        and live.get("diagnostic_only") is True and live.get("request_triggers_owner_read") is False
        and live.get("scientific_execution") is False and live.get("formal_search_enabled") is False,
        "OWNER_LIVE_STATUS_CONTRACT_MISMATCH")
    if live.get("state") == "not_observed":
        session = live.get("session_id")
        core.need(type(live.get("revision")) is int and live["revision"] == 0
            and live.get("observation") is None and live.get("reason") is None
            and live.get("whole_process_read_only") is False and type(session) is str
            and len(session) == 32 and all(c in "0123456789abcdef" for c in session),
            "OWNER_INITIAL_DIAGNOSTIC_CONTRACT_MISMATCH")
        raise core.Refused(INITIALIZING)
    if profile == "current":
        return _current_owner_health(read_live, live, original_store)
    core.need(profile == "legacy_persistence", "OWNER_STARTUP_PROFILE_REQUIRED")
    core.need(live.get("state") == "observed", "OWNER_LIVE_STATUS_CONTRACT_MISMATCH")
    # Original freeze, original owner, constructor history, source scope and
    # the inherited three-wall read-only collection gate all remain here.
    return full_health()


def _current_owner_health(read_live, live, original_store):
    """A started project/transport is distinct from historical domain results.

    Native listener/process custody and the owning admissions remain in the
    original supervisor scan. These two GETs copy publications only. Task/write
    uncertainty in the transport still blocks idle closure, not basic liveness.
    """
    scope = original_store.get("scope") if type(original_store) is dict else None
    current_scope = (type(scope) is dict and set(scope) == {"project_id", "assessment_session_id", "catalogue_ref"}
                     and scope["project_id"] == original_store.get("project_id")
                     and type(scope["assessment_session_id"]) is str and bool(scope["assessment_session_id"]))
    core.need(type(original_store) is dict and type(original_store.get("project_id")) is str
        and bool(original_store["project_id"]) and type(original_store.get("scope")) is dict
        and (current_scope or original_store["scope"].get("mode_id") in ("material_mode", "component_mode")),
        "CURRENT_OWNER_QUALIFIED_PROJECT_IDENTITY_REQUIRED")
    core.need(live.get("state") == "owner_started" and live.get("reason") is None
        and type(live.get("revision")) is int and live["revision"] > 0
        and type(live.get("session_id")) is str and re.fullmatch(r"[0-9a-f]{32}", live["session_id"]),
        "CURRENT_OWNER_START_NOT_PUBLISHED")
    observation = live.get("observation")
    core.need(type(observation) is dict and observation.get("operation") == "existing_original_owner_start"
        and observation.get("status") == "ready", "CURRENT_OWNER_START_NOT_PUBLISHED")
    effects = observation.get("effects")
    core.need(type(effects) is dict and all(effects.get(key) is False for key in
        ("historical_freeze_required", "historical_results_read_by_driver", "Start_B_started"))
        and all(type(effects.get(key)) is int and effects[key] == 0 for key in
            ("startup_driver_ENV_calls", "startup_driver_ECO_calls", "startup_driver_Host_calls")),
        "CURRENT_OWNER_START_EFFECTS_MISMATCH")
    startup = effects.get("owner_startup")
    core.need(type(startup) is dict and startup.get("project_id") == original_store["project_id"]
        and startup.get("scope") == original_store["scope"]
        and startup.get("original_owner_active") is True
        and type(startup.get("Store_constructor_calls")) is int and startup["Store_constructor_calls"] == 1
        and type(startup.get("owner_pid")) is int and startup["owner_pid"] > 0
        and type(startup.get("transport_instance_id")) is str
        and re.fullmatch(r"[0-9a-f]{32}", startup["transport_instance_id"])
        and type(startup.get("project_scope_raw_sha256")) is str
        and re.fullmatch(r"[0-9a-f]{64}", startup["project_scope_raw_sha256"]),
        "CURRENT_OWNER_ORIGINAL_PROJECT_IDENTITY_OR_CONSTRUCTOR_MISMATCH")
    # The admitted profile currently has a full scope-source pin, not a hash of
    # the encoded local_project_scope subset. Do not equate those hashes or
    # manufacture a new expected value. Compare a raw-scope pin when supplied.
    expected = original_store.get("project_scope_raw_sha256")
    core.need(expected is None or startup["project_scope_raw_sha256"] == expected,
        "CURRENT_OWNER_PROJECT_SCOPE_RAW_MISMATCH")
    from application_endpoints_r1 import current_owner_endpoint
    transport = read_live(current_owner_endpoint()["port"], "/project-lifecycle/idle-safety")
    core.need(type(transport) is dict and transport.get("schema_version") == "mas-project-idle-safety/1.0"
        and transport.get("transport_instance_id") == startup["transport_instance_id"]
        and transport.get("owner_session_id") == startup["transport_instance_id"]
        and type(transport.get("owner_pid")) is int and transport["owner_pid"] == startup["owner_pid"]
        and type(transport.get("revision")) is int and transport["revision"] >= 0
        and transport.get("readiness") in ("known", "unknown") and type(transport.get("quiesced")) is bool
        and all(type(transport.get(key)) is int and transport[key] >= 0 for key in
            ("active_tasks", "queued_tasks", "unresolved_operations", "pending_saves", "unknown_writes")),
        "CURRENT_OWNER_ORIGINAL_TRANSPORT_NOT_READY")
    return True


def current_client_health(read_live, *, service, original_store, source_identity, installation_id, supervisor_session_id, fixture_only=False):
    """Check actual API/Web forwarding, without a client attach or Store read."""
    from project_clients import binding_from_source_identity, SCHEMA
    core.need(service in ("api", "web"), "CURRENT_CLIENT_SERVICE_REQUIRED")
    port = 44919 if service == "api" else 43808
    if service == "web":
        status = read_live(port, "/runtime-status.json")
        core.need(type(status) is dict and status.get("schema_version") == "mas-local-display-runtime/1.0"
            and status.get("state") == "ready"
            and all(status.get(key) is False for key in ("ENV_executed", "Store_written", "Host_called", "Start_B_started")),
            "WEB_READ_ONLY_DISPLAY_CONTRACT_MISMATCH")
    scope = original_store["scope"]
    session = ({"assessment_session_id": scope["assessment_session_id"]} if "assessment_session_id" in scope else
               {"mode_id": scope["mode_id"], "mode_session_id": scope["mode_session_id"]})
    expected = binding_from_source_identity(source_identity=source_identity,
        installation_id=installation_id, project_id=original_store["project_id"], **session)
    value = read_live(port, "/api/project-clients/binding")
    core.need(type(value) is dict and value.get("schema_version") == SCHEMA and value.get("status") == "available"
        and value.get("binding") == expected and type(supervisor_session_id) is str
        and re.fullmatch(r"[0-9a-f]{32}", supervisor_session_id)
        and value.get("supervisor_session_id") == supervisor_session_id
        and value.get("fixture_only") is fixture_only, "CURRENT_CLIENT_ORIGINAL_PROJECT_BINDING_NOT_READY")
    return True


class ECOStartupSupervisor(core.Supervisor):
    """Extend qualified initialization, retaining one controller/lifecycle API."""

    @classmethod
    def from_prepared(cls, prepared):
        core.need(type(prepared) is core.Supervisor and prepared.operation == "prepared"
            and not prepared.owned and not prepared.attached and not prepared.retired_children
            and prepared.preflight_result is None and prepared.last_error is None,
            "ECO_WAIT_REQUIRES_UNSTARTED_ORIGINAL_SUPERVISOR")
        # This happens before serve(), the lifetime lock or any Popen. No live
        # supervisor or child is copied or replaced. Owning gates/callbacks are
        # the same retained objects; the deployment's original Source is intact.
        selected = cls(root=prepared.root, services=prepared.services, preflight=prepared.preflight,
            inventory=prepared.inventory, fixture_only=prepared.fixture_only,
            stop_timeout=prepared.stop_timeout, start_timeout=prepared.start_timeout)
        selected.session = prepared.session
        selected.admission, selected.lifecycle, selected.config = (
            prepared.admission, prepared.lifecycle, prepared.config)
        selected._owner_start_active = False
        selected._owner_start_cancel = threading.Event()
        selected._owner_wait = None
        selected._web_wait = None
        selected._diagnostic_ready_seen = set()
        return selected

    def scan(self):
        result = super().scan()
        owner = result.get("owner", {})
        child = self.owned.get("owner")
        if owner.get("reason") == INITIALIZING and child is not None:
            # The original scan has already checked every port, loopback,
            # native command and process identity. External owners never attach
            # through this initializing branch.
            if child.owns_listener(owner.get("process", {})):
                owner.update(state="initializing", ownership="supervisor_spawned_retained_Popen")
        if not hasattr(self, "_diagnostic_ready_seen"):
            self._diagnostic_ready_seen = set()
        for name, observation in result.items():
            if (name in ("owner", "api", "web") and observation.get("state") == "healthy"
                    and name not in self._diagnostic_ready_seen):
                self._diagnostic_ready_seen.add(name)
                event("supervisor." + name + ".original_health_passed")
            if (name == "web" and self.operation in ("starting_web", "starting_web_pending")
                    and name in self.owned and observation.get("state") != "healthy"):
                # Preserve this original probe before normal cleanup scans replace it.
                event("supervisor.web.original_start_probe_unconfirmed", observation=observation)
        return result

    def status(self, *, refresh=True):
        value = super().status(refresh=refresh)
        value["owner_start_observation"] = dict(self._owner_wait) if self._owner_wait else None
        value["web_start_observation"] = dict(self._web_wait) if self._web_wait else None
        return value

    def stop(self, *, final_operation="stopped"):
        with self.lock:
            self._owner_start_cancel.set()
            if self._web_wait is not None:
                self._web_wait.update(state="original_normal_stop_requested", business_ready=False)
            return super().stop(final_operation=final_operation)

    def _start_remaining_services(self):
        """Original service gates; only a verified Web qualification may wait.

        Called after the same owned Owner passed its complete health callback.
        Keep mutation steps serialized, but release the lock between probes so
        original stop/cancel can reach the retained children. No new process,
        retry, readiness substitute or numeric timeout is introduced.
        """
        created = []
        try:
            with self.lock:
                if self._owner_start_cancel.is_set():
                    return False
                observations = self.scan()
                self.preflight_result = self.preflight(observations)
                core.need(self.preflight_result.get("ready") is True, "START_PREFLIGHT_REQUIRED")
                for service in self.services:
                    state = observations[service.name]["state"]
                    core.need(state in ("healthy", "missing"),
                        "SERVICE_NOT_SAFE_TO_START:" + service.name + ":" + state)
                    if state == "missing":
                        core.need(service.command is not None, "SERVICE_START_NOT_BOUND:" + service.name)
                        command = service.command() if callable(service.command) else service.command
                        core.need(Path(command[0]).is_file(), "SERVICE_EXECUTABLE_MISSING:" + service.name)
                        core.need(service.name not in self.owned or self.owned[service.name].process.poll() is not None,
                            "OWNED_PROCESS_ALIVE_WITHOUT_LISTENER_NO_DUPLICATE:" + service.name)
                    elif observations[service.name].get("ownership") == "external_attach_only":
                        self.attached[service.name] = observations[service.name]
            for service in self.services:
                with self.lock:
                    if self._owner_start_cancel.is_set():
                        return False
                    if observations[service.name]["state"] == "healthy":
                        continue
                    core.need(self.scan()[service.name]["state"] == "missing",
                        "PORT_CHANGED_BEFORE_SPAWN:" + service.name)
                    source = _web_source_checkpoint(self, service) if service.name == "web" else None
                    if service.name in self.owned:
                        prior = self.owned[service.name]
                        prior.normal_stop(self.stop_timeout)
                        self.retired_children.append({"service": service.name, **prior.summary()})
                    self.owned[service.name] = core.Child(service, self.root, creator_context={
                        "supervisor_session_id": self.session, "operation_id": self.start_operation_id,
                        "creator": "original_supervisor"})
                    child = self.owned[service.name]
                    created.append(service.name)
                    core.need(child.lifecycle_error is None,
                        "OWNER_LIFECYCLE_RECORD_UNCONFIRMED:" + str(child.lifecycle_error))
                    self.attached.pop(service.name, None)
                    self.operation = "starting_" + service.name
                    self.save()
                    started_at = time.monotonic()
                    deadline = started_at + self.start_timeout
                marker = None
                while True:
                    with self.lock:
                        if self._owner_start_cancel.is_set():
                            return False
                        core.need(self.owned.get(service.name) is child and child.service == service
                            and child.root == self.root and not child.stop_requested,
                            "WEB_WAIT_RETAINED_CHILD_OR_STOP_STATE_CHANGED")
                        core.need(child.lifecycle_error is None,
                            "OWNER_LIFECYCLE_RECORD_UNCONFIRMED:" + str(child.lifecycle_error))
                        core.need(child.process.poll() is None, "CHILD_EXITED_DURING_START:" + service.name)
                        if source is not None:
                            _web_source_checkpoint(self, service, source)
                        current = self.scan()
                        for dependency in self.services:
                            if dependency.name == service.name:
                                break
                            if current[dependency.name]["state"] != "healthy":
                                self.last_error_observation = {"service": dependency.name, **current[dependency.name]}
                            core.need(current[dependency.name]["state"] == "healthy",
                                "START_DEPENDENCY_HEALTH_REQUIRED:" + dependency.name)
                            if dependency.name in self.owned:
                                core.need(self.owned[dependency.name].owns_listener(
                                    current[dependency.name].get("process", {})),
                                    "SPAWNED_SERVICE_PORT_BELONGS_TO_ANOTHER_PROCESS")
                        observation = current[service.name]
                        if observation["state"] == "healthy":
                            core.need(child.owns_listener(observation.get("process", {})),
                                "SPAWNED_SERVICE_PORT_BELONGS_TO_ANOTHER_PROCESS")
                            break
                        if (observation["state"] == "unavailable" and "timed out" in str(observation.get("reason"))
                                and time.monotonic() < deadline + 9 * self.start_timeout):
                            # 2026-11-30: own child listening, health read timed out while it loads; wait.
                            self._owner_start_cancel.wait(.15)
                            continue
                        if observation["state"] != "missing":
                            # A listener with a failed route/body/identity probe
                            # is not an absent listener awaiting qualification.
                            self.last_error_observation = {"service": service.name, **observation}
                            raise core.Refused(observation.get("reason") or
                                "CHILD_START_UNCONFIRMED:" + service.name)
                        elapsed = time.monotonic() - started_at
                        if time.monotonic() >= deadline:
                            if service.name != "web":
                                raise core.Refused("CHILD_START_UNCONFIRMED:" + service.name)
                            core.need(set(observation) == {"state", "absence_observed_by_native_query"}
                                and observation["state"] == "missing"
                                and observation["absence_observed_by_native_query"] is True,
                                "WEB_WAIT_ORIGINAL_LISTENER_ABSENCE_UNCONFIRMED")
                            current_marker = _web_qualification_marker(child)
                            core.need(marker is None or current_marker == marker,
                                "WEB_WAIT_ORIGINAL_QUALIFICATION_MARKER_CHANGED")
                            marker = current_marker
                            self._web_wait = {"state": "pending_same_web_source_qualification_before_listener",
                                "soft_window_seconds": self.start_timeout, "soft_window_elapsed": True,
                                "elapsed_observation_seconds": round(elapsed, 3),
                                "web_pid": child.process.pid, "same_retained_Popen": True,
                                "qualification_phase_marker": dict(marker), "selected_node_source_ref": dict(source[4]),
                                "business_ready": False, "Native_birth_inferred": False}
                            if self.operation != "starting_web_pending":
                                self.operation = "starting_web_pending"
                                self.save()
                    self._owner_start_cancel.wait(.15)
            with self.lock:
                if self._owner_start_cancel.is_set():
                    return False
                # A long qualification cannot let a formerly healthy upstream
                # service silently become the current ready result.
                final = self.scan()
                for service in self.services:
                    if final[service.name]["state"] != "healthy":
                        self.last_error_observation = {"service": service.name, **final[service.name]}
                    core.need(final[service.name]["state"] == "healthy",
                        "FINAL_SERVICE_HEALTH_REQUIRED:" + service.name)
                    if service.name in self.owned:
                        core.need(self.owned[service.name].owns_listener(final[service.name].get("process", {})),
                            "SPAWNED_SERVICE_PORT_BELONGS_TO_ANOTHER_PROCESS")
                if self._web_wait is not None:
                    self._web_wait.update(state="full_original_health_passed", business_ready=True)
                self.operation, self.last_error = "running", None
                self.save()
                return True
        except (OSError, ValueError, RuntimeError, SqliteError, subprocess.SubprocessError) as error:
            with self.lock:
                if self._owner_start_cancel.is_set():
                    if self.last_error is None:
                        self.last_error = str(error)
                        self.save()
                    return False
                self.last_error, self.operation = str(error), "start_refused"
                self._stop_selected(created, final_operation="start_refused")
                return False

    def start(self):
        created = []
        active = False
        try:
            with self.lock:
                if self.operation == "normal_close_blocked":
                    self.last_error = "NORMAL_CLOSE_UNCONFIRMED_START_REFUSED"
                    self.save()
                    return False
                if self._owner_start_active:
                    # An explicit repeated start observes the original intent;
                    # it cannot run preflight/construct/spawn a second owner.
                    return None
                observations = self.scan()
                self._owner_start_active = active = True
                self.start_operation_id = uuid.uuid4().hex
                self.last_error_observation = None
                self._owner_start_cancel.clear()
                if observations["owner"]["state"] != "healthy":
                    self.preflight_result = call("supervisor.preflight_before_original_owner", self.preflight, observations)
                    core.need(self.preflight_result.get("ready") is True, "START_PREFLIGHT_REQUIRED")
                    for service in self.services:
                        state = observations[service.name]["state"]
                        core.need(state in ("healthy", "missing"),
                            "SERVICE_NOT_SAFE_TO_START:" + service.name + ":" + state)
                        if state == "missing":
                            core.need(service.command is not None, "SERVICE_START_NOT_BOUND:" + service.name)
                            if service.name != "owner":
                                command = service.command() if callable(service.command) else service.command
                                core.need(Path(command[0]).is_file(), "SERVICE_EXECUTABLE_MISSING:" + service.name)
                            core.need(service.name not in self.owned or self.owned[service.name].process.poll() is not None,
                                "OWNED_PROCESS_ALIVE_WITHOUT_LISTENER_NO_DUPLICATE:" + service.name)
                        elif observations[service.name].get("ownership") == "external_attach_only":
                            self.attached[service.name] = observations[service.name]
                    owner = next(s for s in self.services if s.name == "owner")
                    core.need(self.scan()["owner"]["state"] == "missing", "PORT_CHANGED_BEFORE_SPAWN:owner")
                    if "owner" in self.owned:
                        prior = self.owned["owner"]
                        prior.normal_stop(self.stop_timeout)
                        self.retired_children.append({"service": "owner", **prior.summary()})
                    # Evaluate the genuine command once at its original spawn
                    # boundary. Child retains all callbacks and receives these
                    # same checked argv bytes instead of invoking it a second time.
                    command = call("supervisor.original_owner_command", owner.command) if callable(owner.command) else owner.command
                    core.need(Path(command[0]).is_file(), "SERVICE_EXECUTABLE_MISSING:owner")
                    self.owned["owner"] = call("supervisor.original_owner_Child_constructor", core.Child,
                        replace(owner, command=command), self.root, creator_context={
                            "supervisor_session_id": self.session, "operation_id": self.start_operation_id,
                            "creator": "original_supervisor"})
                    event("supervisor.original_owner_child_retained")
                    created.append("owner")
                    child = self.owned["owner"]
                    self.attached.pop("owner", None)
                    self.operation, self.last_error = "starting_owner", None
                    started_at = time.monotonic()
                    self._owner_wait = {"state": "awaiting_first_observation", "soft_window_seconds": self.start_timeout,
                        "soft_window_elapsed": False, "owner_launcher_pid": child.process.pid,
                        "same_retained_Popen": True, "downstream_start_permitted": False}
                    self.save()
            if observations["owner"]["state"] == "healthy":
                # Reuse the same remaining-service transitions; stop/cancel can
                # still reach the original children between health probes.
                return call("supervisor.original_remaining_services_start", self._start_remaining_services)
            # The original controller's start caller keeps the same intent.
            # Releasing the lock between observations lets its existing /stop
            # use the original owned stdin even before the owner reads it.
            while True:
                remaining = False
                with self.lock:
                    if self._owner_start_cancel.is_set():
                        return False
                    core.need(self.owned.get("owner") is child, "ECO_WAIT_RETAINED_CHILD_CHANGED")
                    core.need(child.lifecycle_error is None,
                        "OWNER_LIFECYCLE_RECORD_UNCONFIRMED:" + str(child.lifecycle_error))
                    core.need(child.process.poll() is None, "CHILD_EXITED_DURING_START:owner")
                    observation = self.scan()["owner"]
                    if observation["state"] == "healthy":
                        core.need(child.owns_listener(observation.get("process", {})),
                            "SPAWNED_SERVICE_PORT_BELONGS_TO_ANOTHER_PROCESS")
                        self._owner_wait.update(state="full_original_health_passed", downstream_start_permitted=True)
                        remaining = True
                    else:
                        elapsed = time.monotonic() - started_at
                        if observation["state"] == "initializing":
                            self._owner_wait["elapsed_observation_seconds"] = round(elapsed, 3)
                            if elapsed >= self.start_timeout and (
                                    not self._owner_wait["soft_window_elapsed"] or
                                    self._owner_wait["state"] != "pending_same_owner_initialization"):
                                self._owner_wait.update(state="pending_same_owner_initialization", soft_window_elapsed=True)
                                self.operation = "starting_owner_pending"
                                self.save()
                        elif observation["state"] == "missing":
                            # Preserve the original Owner's qualified pending
                            # branch; this change adds no Owner retry or spawn.
                            core.need(set(observation) == {"state", "absence_observed_by_native_query"}
                                and observation["absence_observed_by_native_query"] is True,
                                "ECO_WAIT_ORIGINAL_OWNER_LISTENER_ABSENCE_UNCONFIRMED")
                            core.need(child.service == replace(owner, command=command)
                                and child.root == self.root and child.stop_requested is False,
                                "ECO_WAIT_RETAINED_OWNER_COMMAND_OR_STOP_STATE_CHANGED")
                            self._owner_wait["elapsed_observation_seconds"] = round(elapsed, 3)
                            if elapsed >= self.start_timeout and (
                                    not self._owner_wait["soft_window_elapsed"] or
                                    self._owner_wait["state"] != "pending_same_owner_before_listener"):
                                self._owner_wait.update(state="pending_same_owner_before_listener", soft_window_elapsed=True)
                                self.operation = "starting_owner_pending"
                                self.save()
                        elif (observation["state"] == "unavailable" and "timed out" in str(observation.get("reason"))
                                and elapsed < 10 * self.start_timeout):
                            # 2026-11-30: our own retained Owner is listening but its 3 s health read timed out
                            # (it is still loading a large Store after a forced stop). Keep waiting instead of
                            # refusing the start; any other unhealthy reason still refuses as before.
                            self._owner_wait["elapsed_observation_seconds"] = round(elapsed, 3)
                            self._owner_wait["slow_health_reads"] = self._owner_wait.get("slow_health_reads", 0) + 1
                        else:
                            self.last_error_observation = {"service": "owner", **observation}
                            raise core.Refused(observation.get("reason") or "CHILD_START_UNCONFIRMED:owner")
                if remaining:
                    completed = call("supervisor.original_remaining_services_start", self._start_remaining_services)
                    with self.lock:
                        if (completed is False and not self._owner_start_cancel.is_set()
                                and self.operation != "normal_close_blocked"):
                            self._stop_selected(created, final_operation="start_refused")
                    return completed
                self._owner_start_cancel.wait(.15)
        except (OSError, ValueError, RuntimeError, SqliteError, subprocess.SubprocessError) as error:
            with self.lock:
                if self._owner_start_cancel.is_set():
                    if self.last_error is None:
                        self.last_error = str(error)
                        self.save()
                    return False
                self.last_error, self.operation = str(error), "start_refused"
                self._stop_selected(created, final_operation="start_refused")
                return False
        finally:
            if active:
                with self.lock:
                    self._owner_start_active = False
