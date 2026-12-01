"""Select three fixed current-design services after the owning new-use gate.

The exact installed profile and current project admission select the original
supervisor's current startup path. The single Store owner, retained callbacks,
controller state and constructor counters remain in the original lifecycle.
No Source presence or caller boolean grants current-design execution.
"""
from __future__ import annotations

from dataclasses import replace
from pathlib import Path
import shlex
import sys
from urllib.error import HTTPError

from runtime_environment import HERE, BASE, PYTHON, NODE, need

RUNTIME = HERE.parent
OWNER_MODULE = "new_model_multiwall_r1.runner"
from application_endpoints_r1 import current_owner_endpoint
OWNER_PORT = current_owner_endpoint()["port"]
API_ENTRY = RUNTIME / "mas/new_model_display_r2/api_launcher.py"
WEB_ENTRY = RUNTIME / "mas/new_model_display_r2/display_server.mjs"
MAX_CACHED_HEALTH_RESPONSE = 5 * 1024 * 1024  # Retain the original loopback response ceiling.


def load_gate():
    mas = str(RUNTIME / "mas")
    if mas not in sys.path:
        sys.path.insert(0, mas)
    from new_model_multiwall_r1.admission import MultiWallAdmission as NewModelAdmission
    gate = NewModelAdmission()
    try:
        gate.load()
        gate.replay()
        return gate
    except BaseException:
        gate.close()
        raise


class _Admissions:
    def __init__(self, original, current):
        self.original, self.current, self.closed = original, current, False

    def __getattr__(self, name):
        return getattr(self.original, name)

    def close(self):
        if self.closed:
            return
        self.closed = True
        try:
            self.original.close()
        finally:
            self.current.close()


def _arguments(process):
    try:
        return [part.strip('"') for part in shlex.split(process["command_line"], posix=False)]
    except (ValueError, KeyError, TypeError):
        return []


def _normalized(path):
    return str(Path(path).resolve()).replace("\\", "/").lower()


def _python_process(process, arguments):
    choices = {_normalized(PYTHON), _normalized(BASE / "python.exe")}
    return bool(arguments) and _normalized(process.get("executable", "")) in choices and _normalized(arguments[0]) in choices


def owner_identity(process):
    arguments = _arguments(process)
    return (_python_process(process, arguments) and len(arguments) == 12 and
            arguments[1:-1] == ["-B", "-X", "utf8", "-m", OWNER_MODULE, "--run", "--watch",
                                "--interval", "30", "--prior-owner-constructors"] and arguments[-1].isdigit())


def api_identity(process):
    arguments = _arguments(process)
    return (_python_process(process, arguments) and len(arguments) == 5 and arguments[1:4] == ["-B", "-X", "utf8"] and
            _normalized(arguments[4]) == _normalized(API_ENTRY))


def web_identity(process):
    arguments = _arguments(process)
    return (len(arguments) == 6 and _normalized(process.get("executable", "")) == _normalized(NODE) and
            _normalized(arguments[0]) == _normalized(NODE) and _normalized(arguments[1]) == _normalized(WEB_ENTRY) and
            arguments[2:] == ["--port", "43808", "--mas-status-port", "44909"])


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
        return {"status": "unavailable", "operation": "current_design_entry_unavailable",
                "reason": "CURRENT_DESIGN_EXACT_SERVICE_SET_NOT_OBSERVED_NORMAL_CLOSE_REQUIRED",
                "services": value.get("services", {}), "previous_controller_observation": value,
                "services_started_by_projection": 0, "services_force_killed": 0}
    return value


def _current_design_cache(original):
    try:
        # The empty single-wall placeholder has no cached-read effect fields.
        # The published collection declares them even before a wall is observed.
        return original.loopback_json(OWNER_PORT, "/current-design/collection.json")
    except HTTPError as error:
        # A started owner initially publishes a 503 unavailable domain result.
        # Server liveness is separate from capture/result readiness. The exact
        # cached-read schema and no-execution effects are checked by owner_health.
        try:
            if error.code != 503:
                raise
            need(error.headers.get_content_type() == "application/json", "CURRENT_DESIGN_CACHED_JSON_REQUIRED")
            raw = error.read(MAX_CACHED_HEALTH_RESPONSE + 1)
            need(len(raw) <= MAX_CACHED_HEALTH_RESPONSE, "CURRENT_DESIGN_CACHED_RESPONSE_TOO_LARGE")
            return original.document(raw)
        finally:
            error.close()


def production_supervisor(original, base_factory, *, full_source=True):
    # Load/retain before the original factory can inspect a Store or start an owner.
    gate = load_gate()
    supervisor = None
    try:
        supervisor = base_factory(full_source=full_source, startup_profile="current", current_admission=gate)
        need([service.name for service in supervisor.services] == ["owner", "api", "web"] and
             supervisor.admission is not None, "EXACT_BOUND_ORIGINAL_SERVICE_SET_REQUIRED")
        owner, api, web = supervisor.services
        need(owner.ports == (44909, 44929) and callable(owner.command), "EXACT_ORIGINAL_OWNER_COMMAND_REQUIRED")
        need(api.command == (str(PYTHON), "-B", "-X", "utf8", str(original.HERE / "api_launcher.py")),
             "EXACT_ORIGINAL_API_COMMAND_REQUIRED")
        need(web.command == (str(NODE), str(original.HERE / "display_server.mjs"),
                            "--port", "43808", "--mas-status-port", "44909"), "EXACT_ORIGINAL_WEB_COMMAND_REQUIRED")
        need(OWNER_PORT != original.CONTROL_PORT, "CURRENT_DESIGN_OWNER_CONTROLLER_PORT_CONFLICT")
        base_owner_command = owner.command
        def owner_command():
            gate.replay()
            command = base_owner_command()
            need(isinstance(command, tuple) and len(command) == 12 and
                 command[:6] == (str(PYTHON), "-B", "-X", "utf8", "-m", original.FUTURE_OWNER_MODULE) and
                 command[6:11] == ("--run", "--watch", "--interval", "30", "--prior-owner-constructors") and
                 command[-1].isdigit(), "EXACT_ORIGINAL_SERIAL_OWNER_ARGUMENTS_REQUIRED")
            gate.replay()
            return (*command[:5], OWNER_MODULE, *command[6:])
        base_owner_health = owner.health
        def owner_health():
            base_owner_health()
            observed = _current_design_cache(original)
            effects = observed.get("effects", {})
            need(observed.get("schema_version") == "mas-current-design-collection-read/0.1-source" and
                 observed.get("maximum_walls") == 3 and type(observed.get("walls")) is list and
                 len(observed["walls"]) <= 3 and
                 effects.get("read_only") is True and effects.get("request_triggers_owner_read") is False and
                 all(effects.get(name) is False for name in ("ENV_called", "ECO_called", "Store_called", "LLM_called")),
                 "CURRENT_DESIGN_CACHED_READ_HEALTH_REQUIRED")
            return True
        base_preflight = supervisor.preflight
        def preflight(observations):
            gate.replay()
            result = base_preflight(observations)
            result["checks"]["current_design_owner_new_use"] = {"status": "passed", "observation": gate.receipt()}
            return result
        supervisor.services = (
            replace(owner, ports=(*owner.ports, OWNER_PORT), command=owner_command, identity=owner_identity, health=owner_health),
            replace(api, command=(str(PYTHON), "-B", "-X", "utf8", str(API_ENTRY)), identity=api_identity),
            replace(web, command=(str(NODE), str(WEB_ENTRY), "--port", "43808", "--mas-status-port", "44909"), identity=web_identity),
        )
        supervisor.preflight = preflight
        supervisor.admission = _Admissions(supervisor.admission, gate)
        return supervisor
    except BaseException:
        if supervisor is not None and supervisor.admission is not None:
            supervisor.admission.close()
        gate.close()
        raise


def selected_services(supervisor):
    """N's existing main calls this after the fixed factory; never select twice."""
    need(isinstance(supervisor.admission, _Admissions), "CURRENT_DESIGN_HELD_ADMISSIONS_REQUIRED")
    supervisor.admission.current.replay()
    need([row.name for row in supervisor.services] == ["owner", "api", "web"] and
         supervisor.services[0].ports == (44909, 44929, OWNER_PORT) and
         supervisor.services[1].command[-1] == str(API_ENTRY) and
         supervisor.services[2].command[1] == str(WEB_ENTRY), "EXACT_SELECTED_CURRENT_DESIGN_SERVICES_REQUIRED")
    return supervisor
