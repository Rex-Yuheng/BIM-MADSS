"""Select new routes on the same original ASGI application and port."""
def _main_with_source_custody():
    from pathlib import Path
    import sys
    runtime = Path(__file__).resolve().parents[2]
    sys.path.insert(0, str(runtime / "mas"))
    sys.path.insert(0, str(runtime / "standalone_r1"))
    from api_launcher import serve_app
    from unified_assessment_r1.assessment_api import create_app
    from normal_entry_pool_bridge_r1 import installation_instance_and_profile
    instance, _profile = installation_instance_and_profile()
    if instance["schema_version"] in ("mas-installation-instance/1.2", "mas-installation-instance/1.3"):
        from normal_entry_pool_bridge_r1 import installed_lifecycle_ports, bind_installed_project_runtime
        ports = installed_lifecycle_ports()
        admission = bind_installed_project_runtime()
        try:
            from standalone_core import need, no_reparse
            need(type(admission) is ports["module"].InstallationRuntimeAdmission
                 and admission.record == ports["installation_record"], "API_ORIGINAL_INSTALLED_PROJECT_REQUIRED")
            scope = admission.original_project_scope["scope"]
            project, session = scope["project_id"], scope["assessment_session_id"]
            need(all(type(value) is str and value not in ("", ".", "..")
                     and Path(value).name == value and ":" not in value for value in (project, session)),
                 "API_EXACT_PROJECT_SESSION_LOCATORS_REQUIRED")
            state = no_reparse(ports["layout"]["project_root"] / project / "assessment_sessions" / session / "api")
            return serve_app(create_app(runtime_root=state, workspace=ports["layout"]["data_root"],
                                        control_root=ports["layout"]["state_root"]))
        finally:
            admission.close()
    state = runtime / "business_state_r1"
    serve_app(create_app(runtime_root=state))


def main():
    from pathlib import Path
    import sys
    runtime = Path(__file__).resolve().parents[2]
    helper_directory = runtime / "standalone_runtime_r1"
    if str(helper_directory) not in sys.path:
        sys.path.insert(0, str(helper_directory))
    from normal_entry_pool_bridge_r1 import normal_source_custody
    with normal_source_custody(runtime, retain_authority_source_inputs=True):
        return _main_with_source_custody()

if __name__ == "__main__":
    main()
