"""Change only the Web command after the original seven-owner factory qualifies."""
from __future__ import annotations

from dataclasses import replace
from pathlib import Path
import sys

from runtime_environment import HERE, PYTHON, NODE, need
import services_seven_owner_r1 as inherited

RUNTIME = HERE.parent
WEB_ENTRY = RUNTIME / "mas/new_model_display_r4/display_server.mjs"


def load_gate():
    need(Path(__file__).resolve() == HERE / "services_observation_r2.py",
         "OBSERVATION_EXTENSION_FIXED_SERVICE_MODULE_ORIGIN_REQUIRED")
    mas = str(RUNTIME / "mas")
    if mas not in sys.path:
        sys.path.insert(0, mas)
    from observation_proxy_extension_r2.admission import ObservationProxyAdmission
    need(Path(sys.modules[ObservationProxyAdmission.__module__].__file__).resolve() ==
         RUNTIME / "mas/observation_proxy_extension_r2/admission.py",
         "OBSERVATION_EXTENSION_FIXED_GATE_MODULE_ORIGIN_REQUIRED")
    gate = ObservationProxyAdmission()
    from normal_entry_pool_bridge_r1 import protected_admission_replay
    try:
        with protected_admission_replay():
            loaded = gate.load()
        return loaded
    except BaseException as primary:
        try:
            gate.close()
        except BaseException as cleanup:
            raise primary from cleanup
        raise


class _Admissions:
    def __init__(self, original, extension):
        self.original, self.extension, self.closed = original, extension, False

    def __getattr__(self, name):
        return getattr(self.original, name)

    def replay(self):
        need(not self.closed, "OBSERVATION_EXTENSION_HELD_ADMISSIONS_CLOSED")
        from normal_entry_pool_bridge_r1 import protected_admission_replay
        with protected_admission_replay():
            self.extension.replay()
            if self.original is not getattr(self.extension, "installed_lifecycle", None):
                self.original.replay()
                self.extension.replay()

    def close(self):
        if self.closed:
            return
        self.closed = True
        try:
            if self.original is not getattr(self.extension, "installed_lifecycle", None):
                self.original.close()
        finally:
            self.extension.close()


def web_identity(process):
    args = inherited.inherited._arguments(process)
    normalized = inherited.inherited._normalized
    return (len(args) == 6 and normalized(process.get("executable", "")) == normalized(NODE) and
            normalized(args[0]) == normalized(NODE) and normalized(args[1]) == normalized(WEB_ENTRY) and
            args[2:] == ["--port", "43808", "--mas-status-port", "44909"])


def current_services_observed(value):
    services = value.get("services", {})
    if value.get("operation") != "running" or set(services) != {"owner", "api", "web"}:
        return False
    identities = {"owner": inherited.owner_identity, "api": inherited.api_identity, "web": web_identity}
    ports = {"owner": {44909, 44929, inherited.OWNER_PORT}, "api": {44919}, "web": {43808}}
    return all(isinstance(row, dict) and row.get("state") == "healthy" and
               {listener.get("port") for listener in row.get("listeners", [])} == ports[name] and
               identities[name](row.get("process", {})) for name, row in services.items())


def project_control_observation(value):
    if value.get("operation") == "running" and not current_services_observed(value):
        return {"status": "unavailable", "operation": "observation_extension_entry_unavailable",
                "reason": "OBSERVATION_EXTENSION_EXACT_SERVICE_SET_NOT_OBSERVED_NORMAL_CLOSE_REQUIRED",
                "services": value.get("services", {}), "previous_controller_observation": value,
                "services_started_by_projection": 0, "services_force_killed": 0}
    return value


class _BorrowedObservation:
    """One Web-owned live admission; this view never owns its close."""
    def __init__(self, owner):
        from copy import deepcopy
        from web_context_assets_extension_r1.admission import WebContextAssetsAdmission
        from observation_proxy_extension_r2.admission import ObservationProxyAdmission
        import normal_entry_pool_bridge_r1 as bridge
        need(type(owner) is WebContextAssetsAdmission and type(owner.original) is ObservationProxyAdmission,
             "OBSERVATION_FACTORY_ORIGINAL_WEB_OWNER_REQUIRED")
        self.owner, self.original, self.closed = owner, owner.original, False
        self.pool = bridge._ACTIVE
        need(self.pool is not None, "OBSERVATION_FACTORY_ACTIVE_SOURCE_SCOPE_REQUIRED")
        self.scope, self.view = self.pool.scope, bridge.selected_runtime_build_view()
        self.binding = deepcopy(owner.policy["current_binding"])
        self.refs = deepcopy((owner.policy_ref, self.original.policy_ref, self.original.context.policy_ref))
        self._check()

    def __getattr__(self, name):
        return getattr(self.original, name)

    def _check(self):
        import json
        import normal_entry_pool_bridge_r1 as bridge
        need(not self.closed and not self.owner.closed and not self.original.closed
             and self.owner.original is self.original,
             "OBSERVATION_FACTORY_BORROWED_LIFETIME_CHANGED")
        need(bridge._ACTIVE is self.pool and self.pool.state == "active" and self.pool.scope is self.scope
             and self.pool._selected_build is self.view,
             "OBSERVATION_FACTORY_BORROWED_SOURCE_SCOPE_CHANGED")
        # Web2.0 is the unified presentation contract; its retained inner
        # observation and Source context keep their historical identities.
        schema = self.owner.policy["schema_version"]
        policy_identity = (schema == "root-web-context-assets-policy/2.0" or
            (schema == "root-web-context-assets-policy/1.0" and
             self.owner.policy["mode_id"] == self.original.policy["mode_id"] == self.view.context_identity["mode_id"]))
        need((self.owner.policy_ref, self.original.policy_ref, self.original.context.policy_ref) == self.refs
             and self.owner.policy["retained_observation_policy_ref"] == self.refs[1]
             and self.owner.policy["retained_context_policy_ref"] == self.refs[2]
             and self.owner.policy["current_binding"] == self.original.policy["current_binding"] == self.binding
             and json.loads(self.view.context_identity["current_binding"]) == self.binding
             and policy_identity,
             "OBSERVATION_FACTORY_BORROWED_CURRENT_BINDING_OR_POLICY_CHANGED")

    def replay(self):
        self._check()
        self.original.replay()
        self._check()

    def receipt(self):
        self._check()
        result = self.original.receipt()
        self._check()
        return result

    def close(self):
        self.closed = True


def production_supervisor(original, base_factory, *, full_source=True, _borrowed_observation=None):
    # No inherited Store inspection or lifecycle call can precede this gate.
    if _borrowed_observation is None:
        extension = load_gate()
    else:
        need(type(_borrowed_observation) is _BorrowedObservation,
             "OBSERVATION_FACTORY_PRIVATE_BORROW_REQUIRED")
        extension = _borrowed_observation
        extension.replay()
    supervisor = combined = None
    try:
        supervisor = inherited.production_supervisor(original, base_factory, full_source=full_source)
        inherited.selected_services(supervisor)
        owner, api, web = supervisor.services
        combined = _Admissions(supervisor.admission, extension)
        supervisor.admission = combined
        base_preflight = supervisor.preflight

        def preflight(observations):
            from normal_entry_pool_bridge_r1 import protected_admission_replay
            need(not combined.closed, "OBSERVATION_EXTENSION_HELD_ADMISSIONS_CLOSED")
            extension.replay()
            result = base_preflight(observations)
            with protected_admission_replay():
                need(not combined.closed, "OBSERVATION_EXTENSION_HELD_ADMISSIONS_CLOSED")
                # The receipt replays this layer; publish after normal Source exit.
                result["checks"]["read_only_observation_proxy_extension"] = {
                    "status": "passed", "observation": extension.receipt()}
            return result

        supervisor.services = (owner, api, replace(web,
            command=(str(NODE), str(WEB_ENTRY), "--port", "43808", "--mas-status-port", "44909"),
            identity=web_identity))
        supervisor.preflight = preflight
        selected_services(supervisor)
        return supervisor
    except BaseException:
        try:
            if supervisor is not None and supervisor.admission is not None:
                supervisor.admission.close()
        finally:
            if combined is None:
                extension.close()
        raise


def selected_services(supervisor):
    need(type(supervisor.admission) is _Admissions and
         type(supervisor.admission.original) is inherited._Admissions,
         "OBSERVATION_EXTENSION_ORIGINAL_CONTEXT_AND_ECO_ADMISSIONS_REQUIRED")
    supervisor.admission.replay()
    need([row.name for row in supervisor.services] == ["owner", "api", "web"],
         "OBSERVATION_EXTENSION_EXACT_ORIGINAL_SERVICE_SET_REQUIRED")
    owner, api, web = supervisor.services
    need(owner.ports == (44909, 44929, inherited.OWNER_PORT) and callable(owner.command) and
         api.ports == (44919,) and api.command == (str(PYTHON), "-B", "-X", "utf8", str(inherited.API_ENTRY)) and
         web.ports == (43808,) and web.command ==
         (str(NODE), str(WEB_ENTRY), "--port", "43808", "--mas-status-port", "44909"),
         "OBSERVATION_EXTENSION_EXACT_SELECTED_SERVICES_REQUIRED")
    return supervisor
