"""A stdio Host client, not a service, supervisor, or scientific executor."""
from __future__ import annotations

from pathlib import Path
import sys
import threading

RUNTIME = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RUNTIME / "standalone_runtime_r1"))
sys.path.insert(0, str(RUNTIME / "standalone_r1"))


def main():
    from normal_entry_pool_bridge_r1 import normal_source_custody, selected_runtime_build_view
    from runtime_environment import PYTHON, process_environment
    from standalone_core import run_retained_command, document, canonical, control
    from project_client_connection import ProjectClientConnection, read_expected_client_binding
    from project_clients import require
    lock = threading.RLock()

    def emit(value):
        with lock:
            print(canonical({"schema_version": "mas-host-project-client/1.0", **value}).decode("utf-8"), flush=True)

    connection, observer = None, None
    try:
        # Reuse the same current, native-protected Code pool as the original
        # product entry. This does not construct/recover any project Store.
        with normal_source_custody(RUNTIME):
            identity = dict(selected_runtime_build_view().source_identity)
            environment, _removed = process_environment()
            entry = RUNTIME / "standalone_runtime_r1/mas_independent_web_context_assets_r1.py"
            command = (str(PYTHON), "-I", "-B", "-X", "utf8", str(entry), "start")

            def ensure_runtime(client_id):
                return run_retained_command(command, cwd=RUNTIME, env=environment,
                    purpose="project_client_original_protected_start", operation_id="project-client-start:" + client_id,
                    selected_build=identity, creator_context={"client_id": client_id, "client_kind": "dynamo",
                        "start_route": "original_protected_standalone_entry"})

            eof, expected = False, None
            try:
                for raw in sys.stdin.buffer:
                    require(len(raw) <= 4096, "HOST_PROJECT_CLIENT_BOUNDED_STDIO_REQUIRED")
                    value = document(raw)
                    require(type(value) is dict and set(value) == {"operation", "workspace_guid", "expected_binding", "host_expectation"}
                            and value["operation"] in ("attach", "update")
                            and value["workspace_guid"] == "773cd294-a612-4fc9-9943-9b2959a489de"
                            and type(value["host_expectation"]) is dict
                            and value["host_expectation"].get("workspace_guid") == value["workspace_guid"],
                            "HOST_PROJECT_CLIENT_REGISTERED_WORKSPACE_REQUIRED")
                    if expected is None:
                        expected = read_expected_client_binding(RUNTIME, identity)
                    require(value["expected_binding"] == expected, "HOST_PROJECT_CLIENT_LOCAL_EXPECTED_BINDING_MISMATCH")
                    if value["operation"] == "update":
                        require(connection is not None and connection.expected_binding == expected,
                                "HOST_PROJECT_CLIENT_ORIGINAL_CONNECTION_REQUIRED")
                        updated = connection.update_host_expectation(value["host_expectation"])
                        emit({"status": "identity_updated", "client_id": connection.client_id,
                              "binding": expected, "supervisor_session_id": connection.receipt["supervisor_session_id"],
                              "host_binding": updated["host_binding"], "Store_calls": 0, "Run_called": False})
                        continue
                    require(connection is None, "HOST_PROJECT_CLIENT_ORIGINAL_CONNECTION_ALREADY_CREATED")
                    from installation_instance import read_instance_and_profile, resolve_installation_layout
                    from mas_standalone import client_service_endpoints
                    instance, profile = read_instance_and_profile(RUNTIME, expected_source_identity=identity)
                    control_root = resolve_installation_layout(instance, profile, RUNTIME)["state_root"]
                    connection = ProjectClientConnection(source_identity=identity, expected_binding=expected,
                        host_expectation=value["host_expectation"], ensure_runtime=ensure_runtime,
                        api_port=client_service_endpoints()["api"]["port"],
                        original_control=lambda: control(control_root, observe_only=True, timeout=5),
                        on_progress=lambda notice: emit({'status': 'progress', 'progress': notice,
                            'Store_calls': 0, 'Run_called': False})).start()
                    emit({"status": "connecting", "selected_build": identity,
                          "workspace_guid": value["workspace_guid"], "client_id": connection.client_id,
                          "project_id": None, "mode_id": None, "Store_calls": 0, "Run_called": False})

                    def observe_original():
                        try:
                            connection.wait_connected()
                            emit({"status": "connected", "client_id": connection.client_id,
                                  "selected_build": identity, "binding": connection.receipt["binding"],
                                  "host_binding": connection.receipt["host_binding"],
                                  "supervisor_session_id": connection.receipt["supervisor_session_id"],
                                  "Store_calls": 0, "Run_called": False})
                            connection.thread.join()
                            emit({"status": "session_ended", "client_id": connection.client_id,
                                  "reason": connection.reason, "automatic_restart": False,
                                  "new_native_workspace_or_project_use_required": True})
                        except (OSError, ValueError, RuntimeError) as error:
                            emit({"status": "connection_unavailable", "reason": str(error),
                                  "client_id": connection.client_id, "automatic_analysis": False})

                    observer = threading.Thread(target=observe_original, daemon=True)
                    observer.start()
                eof = True
            finally:
                # Keep original Code custody until both the original connection
                # and any original startup have settled, even on bad stdin.
                if connection is not None:
                    closed = connection.close()
                    if not closed["connection_closed"]:
                        closed = connection.wait_closed()
                    if connection.start_intent is not None:
                        while connection.start_intent.observe(timeout=1)["state"] != "completed":
                            pass
                    if observer is not None:
                        observer.join()
                    emit({"status": "closed", "stdin_EOF_observed": eof, **closed})
        return 0
    except (OSError, ValueError, RuntimeError, ImportError) as error:
        emit({"status": "unavailable", "reason": str(error), "Run_called": False,
              "Store_calls": 0, "processes_force_killed": 0})
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
