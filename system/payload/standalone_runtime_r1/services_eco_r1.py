"""Fixed ECO successor of the same original serial multiwall supervisor.

The separate ECO admission is loaded before the inherited factory can inspect
the original Store or start services. Retained Popen/stdin, constructor history,
normal close, controller state, ports and the original admission remain owned by
the existing lifecycle. This module creates no service or Store at import.
"""
from __future__ import annotations

from dataclasses import replace
import sys

from runtime_environment import HERE, PYTHON, NODE, need
import services_multiwall_r1 as inherited
from eco_start_wait_r1 import ECOStartupSupervisor, owner_health as startup_owner_health

RUNTIME = HERE.parent
OWNER_MODULE = "new_model_eco_execution_r1.runner"
OWNER_PORT = inherited.OWNER_PORT
API_ENTRY = RUNTIME / "mas/new_model_display_r3/api_launcher.py"
WEB_ENTRY = RUNTIME / "mas/new_model_display_r3/display_server.mjs"


def load_gate():
    mas = str(RUNTIME / "mas")
    if mas not in sys.path:
        sys.path.insert(0, mas)
    from new_model_eco_execution_r1.admission import CurrentDesignECOAdmission
    gate = CurrentDesignECOAdmission()
    try:
        gate.load()
        gate.replay()
        return gate
    except BaseException:
        gate.close()
        raise


class _Admissions:
    """Delegate the old admission API and retain all three owning gates."""
    def __init__(self, original, eco):
        self.original, self.eco, self.closed = original, eco, False

    def __getattr__(self, name):
        return getattr(self.original, name)

    def replay(self):
        need(not self.closed, "ECO_ENTRY_HELD_ADMISSIONS_CLOSED")
        self.eco.replay()
        self.original.current.replay()
        self.original.replay()
        self.eco.replay()

    def close(self):
        if self.closed:
            return
        self.closed = True
        try:
            self.original.close()
        finally:
            self.eco.close()


def owner_identity(process):
    args = inherited._arguments(process)
    return (inherited._python_process(process, args) and len(args) == 12 and
        args[1:-1] == ["-B", "-X", "utf8", "-m", OWNER_MODULE, "--run", "--watch",
                          "--interval", "30", "--prior-owner-constructors"] and args[-1].isdigit())


def api_identity(process):
    args = inherited._arguments(process)
    return (inherited._python_process(process, args) and len(args) == 5 and
        args[1:4] == ["-B", "-X", "utf8"] and inherited._normalized(args[4]) == inherited._normalized(API_ENTRY))


def web_identity(process):
    args = inherited._arguments(process)
    return (len(args) == 6 and inherited._normalized(process.get("executable", "")) == inherited._normalized(NODE) and
        inherited._normalized(args[0]) == inherited._normalized(NODE) and
        inherited._normalized(args[1]) == inherited._normalized(WEB_ENTRY) and
        args[2:] == ["--port", "43808", "--mas-status-port", "44909"])


def current_services_observed(value):
    services = value.get("services", {})
    if value.get("operation") != "running" or set(services) != {"owner", "api", "web"}:
        return False
    identities = {"owner": owner_identity, "api": api_identity, "web": web_identity}
    ports = {"owner": {44909, 44929, OWNER_PORT}, "api": {44919}, "web": {43808}}
    return all(isinstance(row, dict) and row.get("state") == "healthy" and
        {listener.get("port") for listener in row.get("listeners", [])} == ports[name] and
        identities[name](row.get("process", {})) for name, row in services.items())


def project_control_observation(value):
    if value.get("operation") == "running" and not current_services_observed(value):
        return {"status": "unavailable", "operation": "current_design_ECO_entry_unavailable",
            "reason": "ECO_ENTRY_EXACT_SERVICE_SET_NOT_OBSERVED_NORMAL_CLOSE_REQUIRED",
            "services": value.get("services", {}), "previous_controller_observation": value,
            "services_started_by_projection": 0, "services_force_killed": 0}
    return value


def production_supervisor(original, base_factory, *, full_source=True):
    gate = load_gate()
    supervisor = combined = None
    try:
        supervisor = inherited.production_supervisor(original, base_factory, full_source=full_source)
        inherited.selected_services(supervisor)
        combined = _Admissions(supervisor.admission, gate)
        supervisor.admission = combined
        owner, api, web = supervisor.services
        base_owner_command = owner.command
        base_owner_health = owner.health

        def owner_command():
            combined.replay()
            command = base_owner_command()
            need(isinstance(command, tuple) and len(command) == 12 and
                command[:6] == (str(PYTHON), "-B", "-X", "utf8", "-m", inherited.OWNER_MODULE) and
                command[6:11] == ("--run", "--watch", "--interval", "30", "--prior-owner-constructors") and
                command[-1].isdigit(), "ECO_ENTRY_EXACT_INHERITED_OWNER_ARGUMENTS_REQUIRED")
            combined.replay()
            return (*command[:5], OWNER_MODULE, *command[6:])

        base_preflight = supervisor.preflight

        def preflight(observations):
            combined.replay()
            result = base_preflight(observations)
            combined.replay()
            result["checks"]["current_design_ECO_new_use"] = {"status": "passed", "observation": gate.receipt()}
            return result

        supervisor.services = (
            replace(owner, command=owner_command, identity=owner_identity,
                health=lambda: startup_owner_health(original.loopback_json, base_owner_health)),
            replace(api, command=(str(PYTHON), "-B", "-X", "utf8", str(API_ENTRY)), identity=api_identity),
            replace(web, command=(str(NODE), str(WEB_ENTRY), "--port", "43808", "--mas-status-port", "44909"), identity=web_identity),
        )
        supervisor.preflight = preflight
        supervisor = ECOStartupSupervisor.from_prepared(supervisor)
        return supervisor
    except BaseException:
        try:
            if supervisor is not None and supervisor.admission is not None:
                supervisor.admission.close()
        finally:
            if combined is None:
                gate.close()
        raise


def selected_services(supervisor):
    need(type(supervisor.admission) is _Admissions, "ECO_ENTRY_HELD_ADMISSIONS_REQUIRED")
    supervisor.admission.replay()
    owner, api, web = supervisor.services
    need([row.name for row in supervisor.services] == ["owner", "api", "web"] and
        owner.ports == (44909, 44929, OWNER_PORT) and callable(owner.command) and
        api.ports == (44919,) and api.command == (str(PYTHON), "-B", "-X", "utf8", str(API_ENTRY)) and
        web.ports == (43808,) and web.command == (str(NODE), str(WEB_ENTRY), "--port", "43808", "--mas-status-port", "44909"),
        "ECO_ENTRY_EXACT_SELECTED_SERVICES_REQUIRED")
    return supervisor
