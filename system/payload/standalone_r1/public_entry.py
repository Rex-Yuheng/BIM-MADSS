"""Ordinary installed entry; explicit actions retain original lifecycle ownership."""
import argparse
from contextlib import nullcontext
import json
import os
from pathlib import Path
import subprocess
import sys
import uuid
import traceback

HERE = Path(__file__).absolute().parent
sys.path.insert(0, str(HERE))
from installation_instance import read_instance_and_profile, resolve_installation_layout, need

RUNTIME = Path(__file__).absolute().parent.parent


def installed_entries(runtime_root=RUNTIME):
    record, profile = read_instance_and_profile(runtime_root)
    layout = resolve_installation_layout(record, profile, runtime_root)
    return record, profile, layout


def configured_web_uri():
    from mas_standalone import client_service_endpoints
    return client_service_endpoints()["web"]["base_url"] + "/model"


def edge_executable(environment=None):
    environment = os.environ if environment is None else environment
    candidates = [Path(environment[key]) / "Microsoft/Edge/Application/msedge.exe"
                  for key in ("ProgramFiles(x86)", "ProgramFiles", "LOCALAPPDATA") if environment.get(key)]
    selected = next((path for path in candidates if path.is_file()), None)
    need(selected is not None, "MICROSOFT_EDGE_INSTALLATION_REQUIRED")
    return selected


def choose_project_action(state, pending_action="", *, runtime_root=RUNTIME, run=subprocess.run, projects=None):
    from standalone_core import pwsh_executable
    shell = Path(pwsh_executable())
    script = Path(runtime_root) / "standalone_r1/installation_dialog.ps1"
    need(shell.is_file() and script.is_file(), "INSTALLED_PROJECT_SETUP_UI_REQUIRED")
    result = run([str(shell), "-NoProfile", "-NonInteractive", "-File", str(script),
                  "-EntryState", state, "-PendingAction", pending_action],
                 input=json.dumps(projects or {"current_project_id":None,"projects":[]}),
                 cwd=str(runtime_root), check=False, capture_output=True, encoding="utf-8", errors="strict",
                 creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    need(result.returncode == 0, "PROJECT_SETUP_UI_FAILED:" + result.stderr)
    value = json.loads(result.stdout)
    need(type(value) is dict and value.get("action") in ("initialize_new_installation", "create_new_project", "select_existing_project", "recover_existing", "continue_original", "cancel")
         and set(value) == ({"action", "project_name"} if value["action"] in ("initialize_new_installation", "create_new_project") else
             {"action","project_id","project_creation_request_id","expected_project_id"} if value["action"] == "select_existing_project" else {"action"}),
         "CLOSED_PROJECT_SETUP_UI_CHOICE_REQUIRED")
    return value


def show_notice(message, *, runtime_root=RUNTIME, run=subprocess.run):
    from standalone_core import pwsh_executable
    return run([pwsh_executable(), "-NoProfile", "-NonInteractive", "-File",
                str(Path(runtime_root) / "standalone_r1/installation_dialog.ps1"),
                "-EntryState", "notice", "-Notice", message], cwd=str(runtime_root), check=False,
               creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))


def _project_choices(ports, pending, initialized):
    if pending is not None and pending['status'] == 'PENDING':
        return {'state':'pending', 'pending_action':pending['command']['action'],
                'pending_request_id':pending['command']['request_id'], 'current_project_id':None, 'projects':[]}
    choices = {'current_project_id':None, 'projects':[]}
    if initialized:
        choices = ports['module'].existing_project_choices(ports['layout']['data_root'],
            installation_id=ports['installation_record']['installation_id'],
            continuity=ports['module'].installed_store_continuity(ports),
            sqlite_state=ports['module'].runtime_state.selected(ports['installation_record']))
    return {'state':'ready' if initialized else 'uninitialized', 'pending_action':None, 'pending_request_id':None, **choices}


def _read_pending(ports):
    initializer = ports['module']
    return initializer.read_pending_lifecycle(ports['layout']['data_root'],
        continuity=initializer.installed_store_continuity(ports),
        sqlite_state=initializer.runtime_state.selected(ports['installation_record']))


def prepare_project_entry(*, runtime_root=RUNTIME, manage=False, interactive=True, choose=choose_project_action,
                          before_execute=None, existing_source_identity=None, choices_only=False, desktop_choice=None):
    helper = str(Path(runtime_root) / "standalone_runtime_r1")
    if helper not in sys.path:
        sys.path.insert(0, helper)
    from normal_entry_pool_bridge_r1 import (normal_source_custody, installed_lifecycle_ports,
        selected_installation_catalogue_ref, load_installed_lifecycle_helper)
    # A connected desktop already holds this exact installation's source scope.
    context = normal_source_custody(runtime_root) if existing_source_identity is None else nullcontext()
    with context:
        ports = installed_lifecycle_ports()
        if existing_source_identity is not None:
            need(ports["installation_record"]["source_origin"] == existing_source_identity
                 and Path(ports["layout"]["app_root"]) == Path(runtime_root),
                 "DESKTOP_PROJECT_SOURCE_SCOPE_CHANGED")
        data = ports["layout"]["data_root"]
        pending = _read_pending(ports)
        initialized = data / "installation/initialized.json"
        if choices_only:
            choices = _project_choices(ports, pending, initialized.is_file())
            ports['source_check']()
            return choices
        if (not interactive and not initialized.is_file() and (pending is None or pending['status'] == 'COMPLETED'
                or pending['command']['action'] == 'initialize_library_pool')):
            return {"status": "project_required", "runtime_started": False,
                    "model_status": "not_connected", "library_status": "not_selected"}
        if initialized.is_file() and not manage and (pending is None or pending["status"] == "COMPLETED"):
            # Retire absent original attempts in this actor before the Start
            # subprocess/control listener exists; never reopen the Store here.
            retirement = load_installed_lifecycle_helper().prepare_existing_runtime_restart(lifecycle_ports=ports)
            return {"status": "project_ready_for_original_start", "original_runtime_retirement": retirement}
        if not interactive and desktop_choice is None:
            need(pending is not None and pending['status'] == 'PENDING', 'ORIGINAL_PENDING_LIFECYCLE_REQUIRED')
            return {'status':'original_lifecycle_pending', 'runtime_started':False, 'original_command':pending['command']}
        current = _project_choices(ports, pending, initialized.is_file())
        state = current['state']
        projects = current if state == 'ready' else None
        choice = desktop_choice if desktop_choice is not None else choose(state, current['pending_action'] or '', runtime_root=runtime_root, projects=projects)
        allowed = {"recover_existing", "cancel"} | ({"continue_original"} if state == "pending" else
            {"create_new_project", "select_existing_project"} if state == "ready" else {"initialize_new_installation"})
        need(choice["action"] in allowed, "PROJECT_SETUP_ACTION_DOES_NOT_MATCH_ORIGINAL_STATE")
        if choice["action"] == "cancel":
            return {"status": "cancelled", "runtime_started": False}
        if choice["action"] == "continue_original":
            need(pending is not None and pending["status"] == "PENDING", "ORIGINAL_PENDING_LIFECYCLE_REQUIRED")
            if desktop_choice is not None:
                need(choice['pending_request_id'] == current['pending_request_id'], 'DESKTOP_ORIGINAL_PENDING_PROJECT_CHANGED')
            command = pending["command"]
        else:
            command = {"schema_version": "mas-installation-lifecycle-command/1.0", "action": choice["action"], "request_id": uuid.uuid4().hex}
            if choice["action"] == 'select_existing_project':
                need(projects is not None and choice['expected_project_id'] == projects['current_project_id'] and
                     any(row['project_id'] == choice['project_id'] and row['project_creation_request_id'] == choice['project_creation_request_id'] for row in projects['projects']),
                     'PROJECT_SELECTION_LIST_MEMBERSHIP_REQUIRED')
                if choice['project_id'] == projects['current_project_id']:
                    return {'status': 'project_ready_for_original_start', 'selection_unchanged': True}
                command.update({key:choice[key] for key in ('project_id','project_creation_request_id','expected_project_id')})
            elif choice["action"] != "recover_existing":
                need(state != "pending", "ORIGINAL_PENDING_LIFECYCLE_MUST_SETTLE_FIRST")
                if desktop_choice is not None and choice['action'] == 'create_new_project':
                    need(choice['expected_project_id'] == current['current_project_id'], 'DESKTOP_CURRENT_PROJECT_CHANGED')
                command.update(project_name=choice["project_name"], catalogue_ref=selected_installation_catalogue_ref())
        if command["action"] not in ("recover_existing", "select_existing_project", "initialize_library_pool"):
            need(command["catalogue_ref"] == selected_installation_catalogue_ref(), "ORIGINAL_LIFECYCLE_INSTALLED_CATALOGUE_CHANGED")
        if before_execute is None:
            return _execute_project_choice(command, ports)
    # Stop releases the desktop's retained scope. Execute under fresh original custody.
    before_execute(command)
    with normal_source_custody(runtime_root):
        current_ports = installed_lifecycle_ports()
        need(current_ports["installation_record"]["source_origin"] == ports["installation_record"]["source_origin"]
             and current_ports["installation_record"]["installation_id"] == ports["installation_record"]["installation_id"],
             "DESKTOP_PROJECT_SOURCE_CHANGED_DURING_SWITCH")
        if desktop_choice is not None:
            current_data = current_ports['layout']['data_root']
            current_pending = _read_pending(current_ports)
            current_state = _project_choices(current_ports, current_pending, (current_data / 'installation/initialized.json').is_file())
            need(current_state['state'] == state and current_state['current_project_id'] == current['current_project_id']
                 and current_state['pending_request_id'] == current['pending_request_id'], 'DESKTOP_ORIGINAL_PROJECT_STATE_CHANGED')
        expected_project_id = (desktop_choice.get('expected_project_id') if desktop_choice is not None
            and desktop_choice['action'] == 'create_new_project' else None)
        return _execute_project_choice(command, current_ports, expected_current_project_id=expected_project_id)


def _execute_project_choice(command, ports, *, expected_current_project_id=None):
    from normal_entry_pool_bridge_r1 import load_installed_lifecycle_helper
    kwargs = {'expected_current_project_id':expected_current_project_id} if expected_current_project_id is not None else {}
    result = load_installed_lifecycle_helper().execute_lifecycle_command(command, lifecycle_ports=ports, **kwargs)
    current = _read_pending(ports)
    if current is not None and current["status"] == "PENDING":
        return {"status": "original_lifecycle_pending", "runtime_started": False, "original_command": current["command"]}
    if command['action'] == 'initialize_library_pool':
        return {'status': 'project_required', 'runtime_started': False, 'original_lifecycle_result': result}
    return {"status": "project_ready_for_original_start", "original_lifecycle_result": result}


def public_entry(action, *, runtime_root=RUNTIME, run=subprocess.run, launch=subprocess.Popen, locate_edge=edge_executable,
                 lifecycle_entry=prepare_project_entry):
    record, profile, layout = installed_entries(runtime_root)
    if action == "describe":
        return {"status": "installed_entries", "installation_id": record["installation_id"],
                "web_uri": configured_web_uri(), "graph_path": str(layout["graph"]),
                "app_root": str(layout["app_root"]), "shared_data_root": str(layout["data_root"]),
                "supported_host_baseline": {"Revit_file_version": "26.5.0.55", "Dynamo_version": "3.7.0.11777", ".NET_target": "net10.0-windows"},
                "existing_recovery_creates_objects": False}
    if action in ("open-desktop", "manage-project"):
        executable = Path(runtime_root) / "desktop/MAS.exe"
        need(executable.is_file(), "INSTALLED_MAS_DESKTOP_REQUIRED")
        arguments = [str(executable), "--installation-id", record["installation_id"]]
        if action == "manage-project":
            arguments.append("--open-project")
        process = launch(arguments,
                         cwd=str(layout["app_root"]),
                         creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        return {"status": "desktop_activation_requested", "installation_id": record["installation_id"],
                "launcher_pid": process.pid, "original_runtime_start_requested_by_launcher": False,
                "calculation_requested": False, "Host_writes": 0}
    if action == "open-graph":
        need(layout["graph"].is_file(), "INSTALLED_PUBLIC_GRAPH_MISSING")
        windows = Path(os.environ.get("SystemRoot", "C:/Windows"))
        launch([str(windows / "explorer.exe"), "/select," + str(layout["graph"])], cwd=str(layout["app_root"]))
        return {"status": "graph_located", "graph_path": str(layout["graph"]),
                "next_action": "In the current Revit document open Dynamo, open MAS Assessment.dyn, choose the action and use Manual Run.",
                "Revit_called": False, "model_changed": False}
    need(action == "open-web", "EXPLICIT_PUBLIC_ENTRY_ACTION_REQUIRED")
    from installation_instance import PORTABLE_SCHEMAS
    if record['schema_version'] in PORTABLE_SCHEMAS:
        outcome = lifecycle_entry(runtime_root=runtime_root)
        if outcome["status"] != "project_ready_for_original_start":
            return outcome
    edge = locate_edge()
    python = Path(runtime_root) / "standalone_runtime_r1/venv/Scripts/python.exe"
    entry = Path(runtime_root) / "standalone_runtime_r1/mas_independent_web_context_assets_r1.py"
    need(python.is_file() and entry.is_file(), "ORIGINAL_INSTALLED_RUNTIME_ENTRY_REQUIRED")
    # Start is the original join/recovery route. Its continuation only observes;
    # this launcher never initializes another installation, project or Store.
    completed = run([str(python), "-I", "-B", "-X", "utf8", str(entry), "start"],
                    cwd=str(layout["data_root"]), check=False, capture_output=True,
                    encoding="utf-8", errors="strict")
    try:
        original_start = json.loads(completed.stdout)
        need(type(original_start) is dict, "ORIGINAL_START_OBJECT_REQUIRED")
    except (ValueError, TypeError):
        original_start = {"status": "unknown", "reason": "ORIGINAL_START_RESPONSE_UNAVAILABLE",
                          "stdout": completed.stdout, "stderr": completed.stderr}
    if completed.returncode != 0 or original_start.get("operation") != "running":
        return {"status": "original_start_unconfirmed", "exit_code": completed.returncode or 2,
                "original_start": original_start,
                "new_initialization_attempted": False, "retry_authorized": False}
    launch([str(edge), "--new-window", configured_web_uri()], cwd=str(layout["app_root"]))
    return {"status": "original_start_returned_and_edge_requested", "clean_PC_acceptance": False,
            "original_start": original_start,
            "web_uri": configured_web_uri(), "calculation_requested": False}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("describe", "open-web", "open-graph", "manage-project", "open-desktop", "desktop-session"))
    args = parser.parse_args(argv)
    if args.action == "desktop-session":
        # The native host owns user-visible errors; this pipe never opens a
        # second management window or returns unframed launcher JSON.
        try:
            from desktop_session import serve
            return serve(RUNTIME, public_entry("describe"), prepare_project_entry)
        except Exception as error:
            print("MAS desktop lifecycle unavailable: " + type(error).__name__ + ": " + str(error), file=sys.stderr, flush=True)
            return 2
    try:
        result = public_entry(args.action)
    except Exception as error:
        first = error
        while isinstance(first, BaseExceptionGroup) and first.exceptions:
            first = first.exceptions[0]
        reason = type(first).__name__ + ": " + str(first)
        result = {"status": "unavailable", "reason": reason, "automatic_new_initialization": False}
        print(json.dumps(result, ensure_ascii=False, allow_nan=False))
        traceback.print_exception(first, file=sys.stderr)
        try:
            show_notice("MAS could not complete the original request.\n\n" + reason +
                        "\n\nAny retained pending operation must be continued with its original identity.")
        except Exception as secondary:
            print(json.dumps({"notice_unavailable": str(secondary)}, ensure_ascii=False), file=sys.stderr)
        return 2
    print(json.dumps(result, ensure_ascii=False, allow_nan=False))
    if result["status"] == "original_start_unconfirmed":
        original = result.get("original_start", {})
        show_notice("Original startup did not reach verified readiness.\n\n" +
                    str(original.get("last_error") or original.get("reason") or original.get("control_observation") or original) +
                    "\n\nNo replacement startup was requested. Continue only the retained original operation.")
    return result.get("exit_code", 0)


if __name__ == "__main__":
    raise SystemExit(main())
