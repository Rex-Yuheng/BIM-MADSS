"""Resident desktop lease for the original runtime; JSONL is a GUI pipe only."""
from __future__ import annotations

from pathlib import Path
from contextlib import ExitStack
import os
import re
import socket
import sys
import uuid
from datetime import datetime, timezone
from http.client import HTTPException
from urllib.parse import urlsplit

MAX_LINE = 8 * 1024 * 1024
MAX_LIBRARY_LINE = 4 * ((64 * 1024 * 1024 + 2) // 3) + 8192
REQUEST_SCHEMA = "mas-desktop-command/1.0"
RESPONSE_SCHEMA = "mas-desktop-response/1.0"
PROJECT_CHOICES = {
    'initialize_new_installation': {'action','project_name'},
    'create_new_project': {'action','project_name','expected_project_id'},
    'select_existing_project': {'action','project_id','project_creation_request_id','expected_project_id'},
    'continue_original': {'action','pending_request_id'},
}


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def parse_command(raw, document):
    require(len(raw) <= MAX_LIBRARY_LINE, "DESKTOP_COMMAND_TOO_LARGE")
    value = document(raw)
    require(type(value) is dict and set(value) == {"schema_version", "request_id", "action", "parameters"}
            and value["schema_version"] == REQUEST_SCHEMA
            and type(value["request_id"]) is str and re.fullmatch("[0-9a-f]{32}", value["request_id"])
            and value["action"] in ("connect", "status", "environment", "exit", "library_request", "project_choices", "project_apply"),
            "DESKTOP_CLOSED_LIFECYCLE_COMMAND_REQUIRED")
    parameters = value['parameters']
    if value['action'] == 'library_request':
        require(type(parameters) is dict and set(parameters) == {'path','method','body'} and
                type(parameters['path']) is str and len(parameters['path']) <= 256 and
                parameters['method'] in ('GET','POST') and
                (parameters['body'] is None if parameters['method'] == 'GET' else type(parameters['body']) is dict),
                'DESKTOP_EXACT_LIBRARY_REQUEST_REQUIRED')
    elif value['action'] == 'project_apply':
        require(len(raw) <= 8192 and type(parameters) is dict and type(parameters.get('action')) is str
                and set(parameters) == PROJECT_CHOICES.get(parameters['action']), 'DESKTOP_EXACT_PROJECT_CHOICE_REQUIRED')
        for key, selected in parameters.items():
            if key == 'project_name':
                require(type(selected) is str and 0 < len(selected.strip()) <= 200 and
                        all(ord(character) >= 32 for character in selected), 'DESKTOP_PROJECT_NAME_REQUIRED')
            elif key != 'action':
                require(type(selected) is str and re.fullmatch('[a-f0-9]{32}',selected), 'DESKTOP_EXACT_PROJECT_CHOICE_REQUIRED')
    else:
        require(len(raw) <= MAX_LINE and parameters == {}, 'DESKTOP_CLOSED_LIFECYCLE_COMMAND_REQUIRED')
    return value


def endpoint_state(service, host, port):
    try:
        with socket.create_connection((host, port), timeout=0.3):
            pass
        status = "listening"
    except ConnectionRefusedError:
        status = "not_listening"
    except OSError:
        status = "unknown"
    return {"service": service, "host": host, "port": port, "status": status,
            "observation": "bounded_tcp_connect_not_service_identity"}


def file_version(path):
    if sys.platform != "win32" or not path.is_file():
        return None
    import ctypes
    from ctypes import wintypes
    api = ctypes.WinDLL("version", use_last_error=True)
    api.GetFileVersionInfoSizeW.argtypes = (wintypes.LPCWSTR, ctypes.POINTER(wintypes.DWORD))
    api.GetFileVersionInfoW.argtypes = (wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, wintypes.LPVOID)
    api.VerQueryValueW.argtypes = (wintypes.LPCVOID, wintypes.LPCWSTR, ctypes.POINTER(wintypes.LPVOID), ctypes.POINTER(wintypes.UINT))
    size = api.GetFileVersionInfoSizeW(str(path), None)
    if not size:
        return None
    buffer = ctypes.create_string_buffer(size)
    pointer, length = wintypes.LPVOID(), wintypes.UINT()
    if not api.GetFileVersionInfoW(str(path), 0, size, buffer) or not api.VerQueryValueW(buffer, "\\", ctypes.byref(pointer), ctypes.byref(length)):
        return None
    if length.value < 52:
        return None
    value = ctypes.cast(pointer, ctypes.POINTER(wintypes.DWORD * 13)).contents
    if value[0] != 0xFEEF04BD:
        return None
    return ".".join(str(part) for part in (value[2] >> 16, value[2] & 65535, value[3] >> 16, value[3] & 65535))


def registered_revit_installation(expected_file_version):
    """Observe supported-major files at declared Windows/Autodesk locators only."""
    unknown = {"status": "not_registered_or_unknown", "path": None, "file_version": None}
    if sys.platform != "win32" or not re.fullmatch(r"\d{2}\.\d+\.\d+\.\d+", expected_file_version or ""):
        return unknown
    import os
    import winreg
    major = expected_file_version.split('.')[0]
    candidates = {}

    def observe(value, locator):
        if type(value) is not str or not value.strip():
            return
        candidate = Path(value.strip().strip('"'))
        if not candidate.is_absolute() or not candidate.is_file():
            return
        version = file_version(candidate)
        if version is None or version.split('.')[0] != major:
            return
        identity = os.path.normcase(str(candidate.resolve()))
        row = candidates.setdefault(identity, {"status": "registered_file", "path": str(candidate),
            "file_version": version, "registry_locators": []})
        row["registry_locators"].append(locator)

    app_paths = r"SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths\Revit.exe"
    for hive in (winreg.HKEY_LOCAL_MACHINE, winreg.HKEY_CURRENT_USER):
        try:
            with winreg.OpenKey(hive, app_paths, 0, winreg.KEY_READ | winreg.KEY_WOW64_64KEY) as key:
                observe(winreg.QueryValueEx(key, "")[0], "App Paths/Revit.exe")
        except OSError:
            pass
    # Autodesk documents REVIT-05:<locale>/InstallationLocation. Enumerate only
    # this supported year's bounded registration keys, never disk directories.
    root = "SOFTWARE\\Autodesk\\Revit\\" + str(2000 + int(major))
    try:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, root, 0, winreg.KEY_READ | winreg.KEY_WOW64_64KEY) as key:
            count = winreg.QueryInfoKey(key)[0]
            if count > 64:
                return {**unknown, "reason": "AUTODESK_SUPPORTED_YEAR_REGISTRATION_LIMIT"}
            names = [winreg.EnumKey(key, index) for index in range(count)]
        for name in names:
            if not re.fullmatch(r"REVIT-05:[0-9A-Fa-f]{4}", name):
                continue
            try:
                with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, root + "\\" + name, 0,
                                    winreg.KEY_READ | winreg.KEY_WOW64_64KEY) as key:
                    location = winreg.QueryValueEx(key, "InstallationLocation")[0]
                if type(location) is str and location.strip():
                    observe(str(Path(location.strip().strip('"')) / "Revit.exe"), root + "\\" + name + "\\InstallationLocation")
            except OSError:
                pass
    except OSError:
        pass
    if len(candidates) == 1:
        return next(iter(candidates.values()))
    return {**unknown, "status": "ambiguous_registered_installations" if candidates else unknown["status"],
            "candidates": list(candidates.values())}


def installed_environment(runtime_root, description, profile, *, api_port=None):
    """Inspect declared components/endpoints only; never enumerate materials."""
    from application_endpoints_r1 import current_owner_endpoint
    from runtime_environment import PYTHON, NODE
    checks = []
    for component, path, required in (
            ("private_python", PYTHON, True), ("bundled_node", NODE, True),
            ("desktop_host", runtime_root / "desktop/MAS.exe", True),
            ("public_graph", Path(description["graph_path"]), False)):
        checks.append({"component": component, "status": "installed_file" if path.is_file() else "missing",
                       "path": str(path), "file_version": file_version(path), "required_for_library_work": required})
    checks[0].update(version=sys.version.split()[0], running_executable=sys.executable,
                     executing_selected_private_python=Path(sys.executable).resolve() == Path(PYTHON).resolve())
    installation = registered_revit_installation(description.get("supported_host_baseline", {}).get("Revit_file_version"))
    revit = None if installation["path"] is None else Path(installation["path"])
    checks.append({"component": "Revit", **installation, "required_for_library_work": False,
                   "observation": "installation_files_only",
                   "connected_host_qualification": "not_assessed_by_environment_observation",
                   "qualification": "Revit/Dynamo native adapter independently verifies the supported host"})
    if revit is not None:
        dynamo = revit.parent / "AddIns/DynamoForRevit/DynamoCore.dll"
        checks.append({"component": "Dynamo", "status": "installed_file" if dynamo.is_file() else "not_observed",
                       "path": str(dynamo), "file_version": file_version(dynamo), "required_for_library_work": False})
    uri = urlsplit(description["web_uri"])
    require(uri.scheme == "http" and uri.hostname == "127.0.0.1" and uri.port is not None,
            "DESKTOP_ORIGINAL_LOOPBACK_WEB_URI_REQUIRED")
    owner = current_owner_endpoint(profile)
    endpoints = [endpoint_state("existing_web", uri.hostname, uri.port),
                 endpoint_state("original_owner", owner["host"], owner["port"])]
    if api_port is not None:
        endpoints.append(endpoint_state("original_project_api", "127.0.0.1", api_port))
    return {"revit_required": False, "checks": checks, "endpoints": endpoints,
            "observed_at_utc": datetime.now(timezone.utc).isoformat(),
            "material_scans": 0, "calculation_requested": False}


class DesktopSession:
    def __init__(self, runtime_root, description, prepare_project):
        self.runtime_root, self.description = Path(runtime_root), description
        self.prepare_project = prepare_project
        self.connection, self.custody, self.identity = None, None, None
        self.instance, self.profile, self.layout, self.binding = None, None, None, None
        self.connect_attempted, self.closed, self.lifecycle_pending = False, False, None
        self.last_close = None
        self.environment_snapshot = None
        self.service_observation = None
        self.web_ready_once = False
        self.custody_close_error = None
        self.project_required = False
        self.library_resources = None
        self.library_controller = None
        self.library_session_id = None
        self.library_uses_original_runtime = False

    def _admit(self):
        from normal_entry_pool_bridge_r1 import normal_source_custody, selected_runtime_build_view
        from installation_instance import read_instance_and_profile, resolve_installation_layout
        self.custody = normal_source_custody(self.runtime_root)
        self.custody.__enter__()
        try:
            self.identity = dict(selected_runtime_build_view().source_identity)
            self.instance, self.profile = read_instance_and_profile(self.runtime_root, expected_source_identity=self.identity)
            self.layout = resolve_installation_layout(self.instance, self.profile, self.runtime_root)
        except BaseException:
            self._release_custody()
            raise

    def _release_custody(self):
        require(self.custody_close_error is None, "DESKTOP_ORIGINAL_SOURCE_CLOSE_UNKNOWN_NO_RETRY")
        if self.custody is not None:
            try:
                self.custody.__exit__(None, None, None)
            except BaseException as error:
                self.custody_close_error = error
                raise
            self.custody = None

    def connect(self):
        require(not self.closed, "DESKTOP_SESSION_ALREADY_CLOSED")
        if self.connect_attempted:
            return
        # The installation selection is durable. The desktop lease belongs to
        # this invocation and requires an explicit Project Chooser action.
        self.project_required = True
        self._read_library_layout()
        self.connect_attempted = True
        # BIM-MAS Live Link: when MAS opens (or Revit wakes it) and the installation already has
        # a current project, open that project at once instead of waiting on the Project Chooser.
        try:
            choices = self.project_choices()
            current = choices.get('current_project_id')
            if choices.get('state') == 'ready' and current:
                ready = self.prepare_project(runtime_root=self.runtime_root, interactive=False)
                if ready.get('status') == 'project_ready_for_original_start':
                    self.project_required = False
                    self.lifecycle_pending = None
                    self._connect_ready(expected_project_id=current)
        except (OSError, ValueError, RuntimeError):
            # Fall back to the Project Chooser exactly as before.
            self.project_required = True

    def _read_library_layout(self):
        self._admit()
        self._release_custody()

    def _connect_library(self):
        if self.library_resources is not None:
            return
        from normal_entry_pool_bridge_r1 import installed_lifecycle_ports, installed_ordinary_runtime_ports, load_installed_lifecycle_helper
        from standalone_core import LifetimeLock
        from material_pipeline_integration_r1.admission import MaterialPipelineAdmission
        from material_pipeline_integration_r1.service import MaterialPipelineOwnerService
        from material_pipeline_r1.resources import SharedResourceBroker, ResourceLimits
        from shared_evidence_pool_r1.owner_lifetime import bind_shared_evidence_pool
        from shared_evidence_pool_r1.original_source_authority_r1 import bind_original_source_input
        from shared_evidence_pool_r1.user_material_package_r1 import bind_user_material_input
        from unified_assessment_r1.catalogue.catalogue_provider import load_catalogue
        # Source custody and the same supervisor lifetime lock span every library command.
        with ExitStack() as resources:
            self._admit()
            resources.callback(self._release_custody)
            ports = installed_lifecycle_ports()
            state = self.layout['data_root'] / 'installation'
            if not (state / 'initialized-pool.json').is_file() and not (state / 'initialized.json').is_file():
                pending = ports['module'].read_pending_lifecycle(self.layout['data_root'])
                if pending is not None and pending['status'] == 'PENDING':
                    require(pending['command']['action'] == 'initialize_library_pool',
                            'DESKTOP_ORIGINAL_PROJECT_LIFECYCLE_PENDING')
                    command = pending['command']
                else:
                    command = {'schema_version':'mas-installation-lifecycle-command/1.0',
                        'action':'initialize_library_pool', 'request_id':uuid.uuid4().hex}
                load_installed_lifecycle_helper().execute_lifecycle_command(command, lifecycle_ports=ports)
            lock = LifetimeLock(self.layout['state_root'])
            resources.callback(lock.close)
            if not lock.acquire():
                # The running original Owner retains the sole library writer.
                # This desktop has no project lease and uses only global routes.
                self.library_uses_original_runtime = True
                self.library_resources = resources.pop_all()
                return
            admission = ports['module'].bind_runtime_profile(ports['profile'], installation_record=ports['installation_record'],
                layout=ports['layout'], read_exact=ports['read_exact'], source_check=ports['source_check'], library_only=True)
            resources.callback(admission.close)
            authority = MaterialPipelineAdmission.from_installed_runtime(lifecycle_admission=admission,
                **installed_ordinary_runtime_ports())
            resources.callback(authority.close)
            broker = SharedResourceBroker(ResourceLimits())
            resources.callback(broker.close)
            service = MaterialPipelineOwnerService(original=None, authority=authority, shared_broker=broker)
            catalogue = load_catalogue(self.runtime_root / 'mas/unified_assessment_r1/catalogue')
            require(catalogue['selected_ref'] == authority.run_context['catalogue_ref'], 'DESKTOP_LIBRARY_EXACT_CATALOGUE_REQUIRED')
            user_material = bind_user_material_input(catalogue=catalogue, replay_current=service._serial)
            canonical_material = None
            if 'canonical_source_authority' in authority.policy:
                try:
                    canonical_material = bind_original_source_input(authority, service=service, resources=resources)
                except (ValueError, OSError, RuntimeError) as error:
                    service._canonical_material_source_error = str(error)
            resources.callback(service.close_shared_evidence_pool)
            bind_shared_evidence_pool(service, {'shared_evidence_pool':authority.installed_pool_profile},
                canonical_material=canonical_material, user_material=user_material)
            require(service._shared_evidence_pool is not None, service._shared_evidence_pool_error or 'DESKTOP_LIBRARY_POOL_UNAVAILABLE')
            self.library_controller = service.user_data_packages
            self.library_session_id = uuid.uuid4().hex
            self.library_resources = resources.pop_all()

    def _release_library(self):
        if self.library_resources is not None:
            resources, self.library_resources = self.library_resources, None
            self.library_controller = None
            self.library_session_id = None
            self.library_uses_original_runtime = False
            resources.close()

    def _runtime_library_request(self, path, raw, command):
        from standalone_core import control
        from services_web_context_assets_r1 import current_services_observed
        from material_pipeline_integration_r1.api import owner_request
        observed = control(self.layout['state_root'], observe_only=True, timeout=5)
        clients = observed.get('project_clients', {})
        binding = clients.get('binding', {})
        require(clients.get('supervisor_session_id') == observed.get('session_id') and
                binding.get('installation_id') == self.description['installation_id'] and
                binding.get('source_origin') == self.identity and current_services_observed(observed),
                'DESKTOP_LIBRARY_EXACT_ORIGINAL_RUNTIME_UNAVAILABLE')
        try:
            return owner_request(path.removeprefix('/api'), raw)
        except (OSError, ValueError, RuntimeError, HTTPException):
            if raw is None:
                raise
            # The same original Owner may still finish or have committed. A
            # lost response supplies no permission to dispatch through the pool.
            from material_pipeline_integration_r1 import user_data_packages_r1 as uploads
            if command['schema_version'] in (uploads.LIBRARY_UPLOAD, uploads.LIBRARY_RECOVER):
                return 503, uploads.disposition(command, status='unknown',
                    reason='USER_DATA_PACKAGE_ORIGINAL_RESPONSE_UNKNOWN', recovery_available=True, no_operation=False)
            from material_pipeline_integration_r1 import project_library_lifecycle_r1 as libraries
            return 503, libraries.disposition(command, status='unknown',
                reason='LIBRARY_ORIGINAL_OPERATION_RESPONSE_UNKNOWN')

    def library_request(self, parameters):
        from material_pipeline_integration_r1 import user_data_packages_r1 as uploads
        from material_pipeline_integration_r1 import project_library_lifecycle_r1 as libraries
        require(self.project_required and not self.closed, 'DESKTOP_PROJECTLESS_LIBRARY_NOT_AVAILABLE')
        path, method, body = (parameters[key] for key in ('path','method','body'))
        base = '/api/material-pipeline/data-packages'
        command = request = None
        if method == 'POST' and path in (base, base + '/recover'):
            recover = path.endswith('/recover')
            command = uploads.parse_command(uploads.canonical(body), recover=recover)
            require(command['schema_version'] == (uploads.LIBRARY_RECOVER if recover else uploads.LIBRARY_UPLOAD),
                    'DESKTOP_PROJECTLESS_EXACT_UPLOAD_SCHEMA_REQUIRED')
        elif method == 'POST' and path in (base + '/library', base + '/library/operation'):
            if path.endswith('/operation'):
                require(set(body) == {'schema_version','action','command'} and
                        body['schema_version'] == 'mas-shared-library-operation-read/1.2' and body['action'] == 'read',
                        'DESKTOP_EXACT_ORIGINAL_LIBRARY_OPERATION_READ_REQUIRED')
                command = libraries.parse_command(uploads.canonical(body['command']))
            else:
                command = libraries.parse_command(uploads.canonical(body))
            require(command['schema_version'] == libraries.GLOBAL_SCHEMA, 'DESKTOP_PROJECTLESS_EXACT_LIBRARY_SCHEMA_REQUIRED')
        elif method == 'GET' and path.startswith(base + '/'):
            if path != base + '/capabilities':
                request = uploads.request_id(path.removeprefix(base + '/'))
        else:
            raise ValueError('DESKTOP_EXACT_LIBRARY_ROUTE_REQUIRED')
        self._connect_library()
        try:
            return self._library_request(path, method, body, base, command, request)
        finally:
            # A local operation returns only after its synchronous original
            # writer call. Keep the host free to start between library commands.
            self._release_library()

    def _library_request(self, path, method, body, base, command, request):
        from material_pipeline_integration_r1 import user_data_packages_r1 as uploads
        from material_pipeline_integration_r1 import project_library_lifecycle_r1 as libraries
        if self.library_uses_original_runtime:
            status, view = self._runtime_library_request(path, None if body is None else uploads.canonical(body), command)
            if path == base + '/capabilities':
                view['recent_operations'] = [row for row in view.get('recent_operations', []) if row.get('project_id') is None]
                management = view.get('library_management') or {}
                if management:
                    management.update(project_id=None, project_library_binding_ref=None)
                    for row in management.get('libraries', []):
                        row.update(project_status='not_selected')
                        row['actions'].update(use_existing=False, remove_from_project=False, clear_cache=False)
            elif method == 'GET':
                require(view.get('project_id') is None, 'DESKTOP_PROJECTLESS_LIBRARY_OUTCOME_SCOPE_REQUIRED')
            return {'status':status, 'body':view}
        controller = self.library_controller
        pool = controller.service._shared_evidence_pool
        if method == 'GET' and path == base + '/capabilities':
            status, view = 200, controller.normal_capabilities()
        elif method == 'GET' and path.startswith(base + '/'):
            view = controller.publications.get(request)
            if view is None:
                status, view = controller.dispatch({'schema_version':uploads.LIBRARY_RECOVER, 'request_id':request}, recover=True)
            else:
                status = {'registered':200,'completed':200,'pending':202,'rejected':409}.get(view['status'],503)
            view = uploads.public_view(view)
        elif method == 'POST' and path in (base, base + '/recover'):
            status, view = controller.dispatch(command, recover=path.endswith('/recover'))
        elif method == 'POST' and path == base + '/library':
            status, view = libraries.dispatch(controller, command)
            if view['status'] == 'unknown':
                view = {**view, 'continuation':{'expected_owner_pid':os.getpid(), 'expected_owner_session_id':self.library_session_id}}
        elif method == 'POST' and path == base + '/library/operation':
            status, view = libraries.read_original_operation(controller, command)
        pool.replay('read_shared_evidence')
        return {'status':status, 'body':view}

    def _connect_ready(self, *, expected_project_id=None):
        self.connect_attempted = True
        self._admit()
        from runtime_environment import PYTHON, process_environment
        from standalone_core import run_retained_command, control
        from mas_standalone import client_service_endpoints
        from project_client_connection import ProjectClientConnection, read_expected_client_binding
        try:
            self.binding = read_expected_client_binding(self.runtime_root, self.identity)
            require(expected_project_id is None or self.binding['project_id'] == expected_project_id,
                    'DESKTOP_CURRENT_PROJECT_CHANGED_BEFORE_ATTACHMENT')
        except BaseException:
            self.binding = None
            self.project_required = True
            self._release_custody()
            raise
        environment, _removed = process_environment()
        entry = self.runtime_root / "standalone_runtime_r1/mas_independent_web_context_assets_r1.py"
        command = (str(PYTHON), "-I", "-B", "-X", "utf8", str(entry), "start")

        def ensure_runtime(client_id):
            return run_retained_command(command, cwd=self.layout["data_root"], env=environment,
                purpose="project_client_original_protected_start", operation_id="project-client-start:" + client_id,
                selected_build=self.identity, creator_context={"client_id": client_id, "client_kind": "mas",
                    "start_route": "original_protected_standalone_entry"})

        state = self.layout["state_root"]
        self.web_ready_once = False
        self.connection = ProjectClientConnection(source_identity=self.identity, expected_binding=self.binding,
            client_kind="mas", api_port=client_service_endpoints()["api"]["port"], ensure_runtime=ensure_runtime,
            original_control=lambda: control(state, observe_only=True, timeout=5)).start()

    def _client_starting(self):
        connection = self.connection
        return (connection is not None and not self.web_ready_once and not connection.closed
                and not connection.observer_done.is_set())

    def _release_project_runtime(self):
        """Switch only after the original supervisor has safely closed its Owner."""
        from standalone_core import control, LifetimeLock
        if self.connection is not None:
            require(self.connection.receipt is not None, 'DESKTOP_PROJECT_SWITCH_ORIGINAL_CONNECTION_UNAVAILABLE')
            observed = self.connection.original_control()
            require(observed.get('session_id') == self.connection.receipt['supervisor_session_id'],
                    'DESKTOP_PROJECT_SWITCH_SESSION_CHANGED')
            clients = observed.get('project_clients', {}).get('clients')
            require(type(clients) is list, 'DESKTOP_PROJECT_SWITCH_CLIENT_STATE_REQUIRED')
            require(not any(row['client_kind'] in ('revit', 'dynamo') for row in clients),
                    'Close the native MAS connection before opening another project.')
            stopped = control(self.layout['state_root'], stop=True)
            self.last_close = stopped
            require(stopped.get('stop_completed') is True,
                    'Original shutdown is not complete. The project has not changed.')
            closed = self.connection.close()
            require(closed['connection_closed'], 'DESKTOP_PROJECT_OBSERVER_CLOSE_PENDING')
            intent = self.connection.start_intent
            require(intent is None or intent.observe(timeout=0)['state'] == 'completed',
                    'DESKTOP_ORIGINAL_START_OUTCOME_PENDING')
            # The Stop response precedes control-thread teardown. Wait for the
            # existing lifecycle lock, not a guessed PID or a replacement stop.
            import time
            lock = LifetimeLock(self.layout['state_root'])
            deadline = time.monotonic() + 10
            while not lock.acquire():
                require(time.monotonic() < deadline, 'DESKTOP_ORIGINAL_STOP_TEARDOWN_PENDING')
                time.sleep(.1)
            lock.close()
            self._release_custody()
            self.connection = None
            self.binding = None
            self.service_observation = None

    def project_choices(self):
        require(not self.closed, 'DESKTOP_SESSION_ALREADY_CLOSED')
        return self.prepare_project(runtime_root=self.runtime_root, choices_only=True,
            existing_source_identity=self.identity if self.custody is not None else None)

    def project_apply(self, choice):
        require(not self.closed, 'DESKTOP_SESSION_ALREADY_CLOSED')
        require(not self._client_starting(), 'DESKTOP_ORIGINAL_START_PENDING')

        def release_original(_):
            self._release_library()
            self._release_project_runtime()

        outcome = self.prepare_project(runtime_root=self.runtime_root, manage=True, desktop_choice=choice,
            before_execute=release_original, existing_source_identity=self.identity if self.custody is not None else None)
        if outcome.get('selection_unchanged'):
            if self.connection is None:
                ready = self.prepare_project(runtime_root=self.runtime_root, interactive=False)
                require(ready['status'] == 'project_ready_for_original_start', 'DESKTOP_ORIGINAL_SELECTED_PROJECT_UNAVAILABLE')
                self.project_required = False
                self.lifecycle_pending = None
                self._connect_ready(expected_project_id=choice['project_id'])
            return outcome
        if outcome['status'] == 'project_required':
            self.project_required = True
            self._read_library_layout()
            return outcome
        if outcome['status'] != 'project_ready_for_original_start':
            self.lifecycle_pending = outcome
            return outcome
        self.project_required = False
        self.lifecycle_pending = None
        self._connect_ready(expected_project_id=choice.get('project_id'))
        return {'status':outcome['status'], 'project_id':self.binding['project_id']}

    def view(self, *, environment=False):
        connection = self.connection
        connected = connection is not None and connection.connected and not self.closed
        web_ready = False
        starting = self._client_starting()
        if connected:
            # Same original control/session; this is an observation, never Start.
            from services_web_context_assets_r1 import current_services_observed
            try:
                observed = connection.original_control()
                require(observed.get("session_id") == connection.receipt["supervisor_session_id"],
                        "DESKTOP_ORIGINAL_CONTROL_SESSION_CHANGED")
                self.service_observation = observed
                web_ready = current_services_observed(observed)
                operation = observed.get("operation", "")
                starting = self._client_starting() and (operation == "prepared" or operation.startswith("starting_"))
                self.web_ready_once = self.web_ready_once or web_ready
            except (OSError, ValueError, RuntimeError, HTTPException) as error:
                self.service_observation = {"status": "unknown", "reason": str(error)}
                starting = starting and isinstance(error, (ConnectionError, TimeoutError))
        reason = None if connection is None else connection.reason
        if connected and not web_ready and not starting and self.service_observation:
            reason = reason or self.service_observation.get("reason") or self.service_observation.get("last_error")
        view = {"installation_id": self.description["installation_id"], "project_caption": None,
                "connection": {"status": "starting" if starting else "connected" if connected else "closed" if self.closed else
                    "project_required" if self.project_required else "pending" if self.lifecycle_pending else "unavailable" if self.connect_attempted else "not_connected",
                    "client_kind": "mas", "client_id": None if connection is None else connection.client_id,
                    "reason": reason},
                "web_uri": self.description["web_uri"] if connected else None,
                "web_ready": web_ready, "webview_user_data_folder": None,
                "pending": self.lifecycle_pending,
                "workspace": {"state": "no_project_selected" if self.project_required else "project_selected" if self.binding else "connecting",
                              "model_status": "not_connected" if self.project_required else "not_observed",
                              "library_status": "available" if self.project_required and self.layout is not None else "not_observed"},
                "actions": {"connect": not self.connect_attempted and not self.project_required,
                            "setup_project": self.project_required, "manage_project": not self.closed and not starting,
                            "environment": True, "exit": True},
                "Store_calls": 0, "calculation_requested": False, "Host_writes": 0}
        if self.binding is not None:
            view["project_caption"] = self.binding["project_id"]
        if self.layout is not None:
            view["webview_user_data_folder"] = str(self.layout["work_root"] / "desktop/webview2_profile")
        if environment and self.profile is not None:
            self.environment_snapshot = installed_environment(self.runtime_root, self.description, self.profile,
                api_port=None if connection is None else connection.api_port)
        view["environment"] = self.environment_snapshot
        view["original_services_observation"] = self.service_observation
        if self.last_close is not None:
            view["close_observation"] = self.last_close
        return view

    def exit(self):
        self.finish()
        self.closed = True
        return True

    def finish(self):
        # EOF/crash is never a Stop or a replacement operation. Retain the same
        # startup and files until their original caller-held lifetime is done.
        try:
            if self.connection is not None:
                self.last_close = self.connection.wait_closed()
                intent = self.connection.start_intent
                if intent is not None:
                    while intent.observe(timeout=1)["state"] != "completed":
                        pass
                self.connection = None
                self.binding = None
                self.service_observation = None
        finally:
            self._release_library()
            self._release_custody()


def serve(runtime_root, description, prepare_project, *, input_stream=None, output_stream=None, session_factory=DesktopSession):
    helper = str(Path(runtime_root) / "standalone_runtime_r1")
    if helper not in sys.path:
        sys.path.insert(0, helper)
    from standalone_core import document, canonical
    input_stream = sys.stdin.buffer if input_stream is None else input_stream
    output_stream = sys.stdout.buffer if output_stream is None else output_stream
    session = session_factory(runtime_root, description, prepare_project)
    try:
        while True:
            raw = input_stream.readline(MAX_LIBRARY_LINE + 1)
            if not raw:
                break
            request, exit_ready = None, False
            library_response = project_response = None
            try:
                request = parse_command(raw, document)
                action = request["action"]
                if action == "connect":
                    session.connect()
                elif action == 'project_choices':
                    project_response = session.project_choices()
                elif action == 'project_apply':
                    project_response = session.project_apply(request['parameters'])
                elif action == "exit":
                    exit_ready = session.exit()
                elif action == 'library_request':
                    library_response = session.library_request(request['parameters'])
                view = session.view(environment=action in ("connect", "environment"))
                status = "completed" if action != "exit" or exit_ready else "pending"
                if action in ("connect", "project_apply", "status", "environment") and view["connection"]["status"] == "starting":
                    status = "pending"
                elif action in ("connect", "project_apply") and view["connection"]["status"] not in ("connected", "project_required"):
                    status = "pending" if view.get("pending") else "refused"
                response = {"schema_version": RESPONSE_SCHEMA, "request_id": request["request_id"],
                            "action": action, "status": status, "view": view, "reason_codes": [],
                            "exit_ready": exit_ready}
                if library_response is not None:
                    response['library_response'] = library_response
                if project_response is not None:
                    response['project_response'] = project_response
            except (OSError, ValueError, RuntimeError, ImportError, HTTPException) as error:
                response = {"schema_version": RESPONSE_SCHEMA,
                            "request_id": None if request is None else request["request_id"],
                            "action": None if request is None else request["action"], "status": "error",
                            "view": session.view(), "reason_codes": [str(error)], "exit_ready": False}
            encoded = canonical(response)
            require(len(encoded) < MAX_LINE, "DESKTOP_RESPONSE_TOO_LARGE")
            output_stream.write(encoded + b"\n")
            output_stream.flush()
            if exit_ready:
                break
            if len(raw) > MAX_LIBRARY_LINE:
                break  # Do not interpret the remainder of an oversized line.
    finally:
        if not session.closed:
            session.finish()
    return 0
