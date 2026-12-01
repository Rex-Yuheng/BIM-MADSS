"""Compose installed current services and preserve the historical r4 factory."""
from __future__ import annotations

from dataclasses import replace
from pathlib import Path
import sys
from startup_diagnostics_r1 import call, measured

from runtime_environment import HERE, PYTHON, NODE, need
import services_observation_r2 as inherited

RUNTIME = HERE.parent
WEB_ENTRY = RUNTIME / "mas/new_model_display_r5/display_server.mjs"
BASE = inherited.inherited


def load_gate():
    need(Path(__file__).resolve() == HERE / "services_web_context_assets_r1.py", "WEB_CONTEXT_ASSETS_FIXED_SERVICE_ORIGIN_REQUIRED")
    mas = str(RUNTIME / "mas")
    if mas not in sys.path:
        sys.path.insert(0, mas)
    from web_context_assets_extension_r1.admission import WebContextAssetsAdmission
    need(Path(sys.modules[WebContextAssetsAdmission.__module__].__file__).resolve() == RUNTIME / "mas/web_context_assets_extension_r1/admission.py", "WEB_CONTEXT_ASSETS_FIXED_GATE_ORIGIN_REQUIRED")
    gate = WebContextAssetsAdmission()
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


def web_identity(process):
    args = BASE.inherited._arguments(process)
    normalized = BASE.inherited._normalized
    return (len(args) == 6 and normalized(process.get("executable", "")) == normalized(NODE)
            and normalized(args[0]) == normalized(NODE) and normalized(args[1]) == normalized(WEB_ENTRY)
            and args[2:] == ["--port", "43808", "--mas-status-port", "44909"])


def current_services_observed(value):
    services = value.get("services", {})
    if value.get("operation") != "running" or set(services) != {"owner", "api", "web"}:
        return False
    identities = {"owner": BASE.owner_identity, "api": BASE.api_identity, "web": web_identity}
    ports = {"owner": {44909, 44929, BASE.OWNER_PORT}, "api": {44919}, "web": {43808}}
    return all(isinstance(row, dict) and row.get("state") == "healthy"
               and {listener.get("port") for listener in row.get("listeners", [])} == ports[name]
               and identities[name](row.get("process", {})) for name, row in services.items())


def project_control_observation(value):
    if value.get("operation") == "running" and not current_services_observed(value):
        return {"status": "unavailable", "operation": "web_context_assets_entry_unavailable",
                "reason": "WEB_CONTEXT_ASSETS_EXACT_SERVICE_SET_NOT_OBSERVED_NORMAL_CLOSE_REQUIRED",
                "services": value.get("services", {}), "previous_controller_observation": value,
                "services_started_by_projection": 0, "services_force_killed": 0}
    return value


@measured("supervisor.current_factories_inclusive")
def production_supervisor(original, base_factory, *, full_source=True):
    extension = call("supervisor.web_admission.load", load_gate)  # Original ordering remains strict.
    supervisor = combined = None
    from normal_entry_pool_bridge_r1 import protected_admission_replay
    try:
        if extension.installed:
            supervisor = _installed_supervisor(original, base_factory, extension, full_source=full_source)
            return supervisor
        # The synchronous factory layers recheck the same held admissions.
        # Reuse only their exact facts until the existing native exit check.
        with protected_admission_replay():
            supervisor = call("supervisor.inherited_factories_inclusive", inherited.production_supervisor,
                              original, base_factory, full_source=full_source,
                              _borrowed_observation=inherited._BorrowedObservation(extension))
            inherited.selected_services(supervisor)
            owner, api, web = supervisor.services
            combined = inherited._Admissions(supervisor.admission, extension)
            supervisor.admission = combined
            base_preflight = supervisor.preflight

            @measured("supervisor.current_preflight_inclusive")
            def preflight(observations):
                from normal_entry_pool_bridge_r1 import protected_admission_replay
                need(not combined.closed, "OBSERVATION_EXTENSION_HELD_ADMISSIONS_CLOSED")
                extension.replay()
                result = base_preflight(observations)
                with protected_admission_replay():
                    need(not combined.closed, "OBSERVATION_EXTENSION_HELD_ADMISSIONS_CLOSED")
                    # The receipt replays this layer; publish after normal Source exit.
                    result["checks"]["versioned_web_context_assets"] = {"status": "passed", "observation": extension.receipt()}
                return result

            supervisor.services = (owner, api, replace(web,
                command=(str(NODE), str(WEB_ENTRY), "--port", "43808", "--mas-status-port", "44909"), identity=web_identity))
            supervisor.preflight = preflight
            selected_services(supervisor)
        if not full_source:
            return supervisor
        from normal_entry_pool_bridge_r1 import bind_selected_unexpected_termination_recovery
        return call("supervisor.selected_recovery_binding", bind_selected_unexpected_termination_recovery, original, supervisor)
    except BaseException:
        try:
            if supervisor is not None and supervisor.admission is not None:
                supervisor.admission.close()
        finally:
            if combined is None:
                extension.close()
        raise


def _installed_supervisor(original, base_factory, extension, *, full_source):
    from web_context_assets_extension_r1.admission import WebContextAssetsAdmission
    from material_pipeline_integration_r1.admission import MaterialPipelineAdmission
    from normal_entry_pool_bridge_r1 import installed_lifecycle_ports
    from eco_start_wait_r1 import ECOStartupSupervisor, current_client_health
    from project_clients import configure_project_clients
    ports = installed_lifecycle_ports()
    lifecycle_type = ports["module"].InstallationRuntimeAdmission
    need(type(extension) is WebContextAssetsAdmission and extension.installed is True
         and type(extension.original) is MaterialPipelineAdmission
         and type(extension.installed_lifecycle) is lifecycle_type
         and ports["installation_record"] == extension.installed_lifecycle.record
         and ports["profile"] == extension.installed_lifecycle.config
         and extension.original.original is extension.installed_lifecycle
         and extension.original._installed_runtime.lifecycle is extension.installed_lifecycle,
         "INSTALLED_WEB_FACTORY_GENUINE_ORIGINAL_OWNER_REQUIRED")
    extension.replay()
    supervisor = base_factory(full_source=full_source, startup_profile="current",
                              current_admission=extension.installed_lifecycle)
    try:
        need(supervisor.admission is extension.installed_lifecycle,
             "INSTALLED_WEB_FACTORY_SAME_ORIGINAL_PROJECT_REQUIRED")
        owner, api, web = supervisor.services
        need([row.name for row in supervisor.services] == ["owner", "api", "web"]
             and owner.ports == (44909, 44929) and callable(owner.command)
             and api.command == (str(PYTHON), "-B", "-X", "utf8", str(original.HERE / "api_launcher.py"))
             and web.command == (str(NODE), str(original.HERE / "display_server.mjs"), "--port", "43808", "--mas-status-port", "44909"),
             "INSTALLED_WEB_FACTORY_ORIGINAL_SERVICE_SET_REQUIRED")
        combined = inherited._Admissions(supervisor.admission, extension)
        supervisor.admission = combined
        base_command, base_preflight = owner.command, supervisor.preflight

        def owner_command():
            combined.replay()
            command = base_command()
            need(type(command) is tuple and len(command) == 12
                 and command[:6] == (str(PYTHON), "-B", "-X", "utf8", "-m", original.FUTURE_OWNER_MODULE)
                 and command[6:11] == ("--run", "--watch", "--interval", "30", "--prior-owner-constructors")
                 and command[-1].isdigit(), "INSTALLED_WEB_FACTORY_ORIGINAL_OWNER_ARGUMENTS_REQUIRED")
            combined.replay()
            return (*command[:5], BASE.OWNER_MODULE, *command[6:])

        def preflight(observations):
            combined.replay()
            result = base_preflight(observations)
            result["checks"]["versioned_web_context_assets"] = {"status": "passed", "observation": extension.receipt()}
            return result

        installation = ports["installation_record"]
        source = installation["source_origin"]
        store = supervisor.config["original_store"]
        supervisor.services = (
            replace(owner, ports=(*owner.ports, BASE.OWNER_PORT), command=owner_command, identity=BASE.owner_identity,
                purpose="original_project_store_owner", selected_build=lambda: dict(source), runtime_root=RUNTIME),
            replace(api, command=(str(PYTHON), "-B", "-X", "utf8", str(BASE.API_ENTRY)), identity=BASE.api_identity,
                health=lambda: current_client_health(original.loopback_json, service="api", original_store=store,
                    source_identity=source, installation_id=installation["installation_id"],
                    supervisor_session_id=supervisor.session, fixture_only=supervisor.fixture_only),
                purpose="project_readonly_api", selected_build=lambda: dict(source), runtime_root=RUNTIME),
            replace(web, command=(str(NODE), str(WEB_ENTRY), "--port", "43808", "--mas-status-port", "44909"), identity=web_identity,
                health=lambda: current_client_health(original.loopback_json, service="web", original_store=store,
                    source_identity=source, installation_id=installation["installation_id"],
                    supervisor_session_id=supervisor.session, fixture_only=supervisor.fixture_only),
                purpose="project_readonly_web", selected_build=lambda: dict(source), runtime_root=RUNTIME))
        supervisor.preflight = preflight
        bind_lifetime = supervisor.bind_original_lifetime
        supervisor = ECOStartupSupervisor.from_prepared(supervisor)
        supervisor.bind_original_lifetime = bind_lifetime
        configure_project_clients(supervisor, project_id=store["project_id"],
            assessment_session_id=store["scope"]["assessment_session_id"], source_identity=source,
            installation_id=installation["installation_id"], owner_port=BASE.OWNER_PORT)
        from project_clients import committed_clear_revision
        from standalone_r1 import installation_instance, store_continuity
        data_root = Path(installation["root_layout"]["shared_data_root"]["path"])
        selected_scope = installation_instance.read_initialized_project_scope(installation, ports["profile"], RUNTIME)
        need(selected_scope["project_id"] == store["project_id"] and selected_scope["scope"] == store["scope"],
             "DISPLAY_HISTORY_SELECTED_PROJECT_CHANGED")
        def read_clear_revision():
            with store_continuity.read_project_store(data_root, {"original_store": selected_scope}) as db:
                return committed_clear_revision(db)
        supervisor.project_clients.read_history_revision = read_clear_revision
        selected_services(supervisor)
        return supervisor
    except BaseException as primary:
        try:
            if supervisor.admission is not extension.installed_lifecycle:
                supervisor.admission.close()
        except BaseException as cleanup:
            raise primary from cleanup
        raise


def selected_services(supervisor):
    from web_context_assets_extension_r1.admission import WebContextAssetsAdmission
    installed = (type(supervisor.admission) is inherited._Admissions
                 and type(supervisor.admission.extension) is WebContextAssetsAdmission
                 and supervisor.admission.extension.installed is True)
    if installed:
        from normal_entry_pool_bridge_r1 import installed_lifecycle_ports
        need(type(supervisor.admission.original) is installed_lifecycle_ports()["module"].InstallationRuntimeAdmission,
             "INSTALLED_WEB_FACTORY_GENUINE_LIFECYCLE_REQUIRED")
    need(type(supervisor.admission) is inherited._Admissions and (installed or type(supervisor.admission.original) is inherited._Admissions),
         "WEB_CONTEXT_ASSETS_ORIGINAL_R4_ADMISSIONS_REQUIRED")
    supervisor.admission.replay()
    need([row.name for row in supervisor.services] == ["owner", "api", "web"], "WEB_CONTEXT_ASSETS_EXACT_ORIGINAL_SERVICE_SET_REQUIRED")
    owner, api, web = supervisor.services
    need(owner.ports == (44909, 44929, BASE.OWNER_PORT) and callable(owner.command)
         and api.ports == (44919,) and api.command == (str(PYTHON), "-B", "-X", "utf8", str(BASE.API_ENTRY))
         and web.ports == (43808,) and web.command == (str(NODE), str(WEB_ENTRY), "--port", "43808", "--mas-status-port", "44909"),
         "WEB_CONTEXT_ASSETS_EXACT_SELECTED_SERVICES_REQUIRED")
    return supervisor
