"""Fixed additive r5 entry; retain original normal service/controller lifetime."""
from __future__ import annotations

import argparse
from contextlib import nullcontext
import json
import os
from pathlib import Path
import re
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from runtime_environment import (HERE, PYTHON, process_environment, verify_runtime,
                                 control_runtime_custody, verify_control_module_origins)
from startup_diagnostics_r1 import call, diagnostic_scope, event, phase


def bind_normal_entry(normal):
    if Path(__file__).resolve() != HERE / "mas_independent_web_context_assets_r1.py":
        raise ValueError("WEB_CONTEXT_ASSETS_FIXED_CONTROLLER_ORIGIN_REQUIRED")
    normal.original.PYTHON = PYTHON
    from installation_instance import read_instance_and_profile, resolve_installation_layout
    instance, profile = read_instance_and_profile(HERE.parent)
    locations = resolve_installation_layout(instance, profile, HERE.parent)
    normal.original.WORKSPACE = locations["data_root"]
    normal.original.STATE = locations["state_root"]
    import services_web_context_assets_r1 as services
    inherited_factory = normal.original.production_supervisor

    def factory(*, full_source=True):
        return services.production_supervisor(normal.original, inherited_factory, full_source=full_source)

    normal.original.production_supervisor = factory
    normal.with_normal_web = services.selected_services
    normal.running = services.current_services_observed
    inherited_launch = normal.launch
    expected_entry = HERE.parent / "standalone_web_close_r2/mas_with_normal_web.py"

    def launch_product(root, command):
        if command != [str(PYTHON), "-B", "-X", "utf8", str(expected_entry), "_serve"] or root != normal.original.STATE:
            raise ValueError("WEB_CONTEXT_ASSETS_EXACT_ORIGINAL_CONTROLLER_LAUNCH_REQUIRED")
        from normal_entry_pool_bridge_r1 import selected_runtime_build_view
        value = inherited_launch(root,
            [str(PYTHON), "-B", "-X", "utf8", str(HERE / "mas_independent_web_context_assets_r1.py"), "_serve"],
            selected_build=dict(selected_runtime_build_view().source_identity))
        return services.project_control_observation(value)

    normal.launch = launch_product
    return normal


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("check", "start", "status", "stop", "_serve"))
    args = parser.parse_args(argv)
    capture = _supervisor_diagnostics() if args.command == "_serve" else nullcontext()
    environment, removed = process_environment(development_tools=args.command == "check")
    os.environ.clear()
    os.environ.update(environment)
    with capture:
        return _run(args, removed)


def _supervisor_diagnostics():
    sys.path.insert(0, str(HERE.parent / "standalone_r1"))
    from standalone_core import DIAGNOSTIC_LAUNCH_ENV, original_supervisor_diagnostics
    stamp = os.environ.pop(DIAGNOSTIC_LAUNCH_ENV, None)
    if stamp is None or re.fullmatch(r"[a-f0-9]{32}", stamp) is None:
        return nullcontext()
    try:
        from installation_instance import read_instance_and_profile, resolve_installation_layout
        instance, profile = read_instance_and_profile(HERE.parent)
        root = resolve_installation_layout(instance, profile, HERE.parent)["state_root"]
        if Path.cwd() == root:
            return original_supervisor_diagnostics(root, stamp)
    except (OSError, ValueError, KeyError, RuntimeError):
        pass  # The original entry independently validates its formal installation and startup.
    return nullcontext()


def _run(args, removed):
    try:
        if args.command in ("start", "stop", "status"):
            with diagnostic_scope("entry" if args.command == "start" else "control." + args.command):
                with phase("control." + args.command + ".command_inclusive"):
                    with control_runtime_custody(args.command):
                        return _normal_command(args)
        if args.command == "_serve":
            with diagnostic_scope("supervisor"):
                call("entry.verify_runtime", verify_runtime, installed_startup=True)
                from normal_entry_pool_bridge_r1 import normal_source_custody
                with normal_source_custody(HERE.parent, retain_authority_source_inputs=True):
                    return _normal_command(args)
        observation = verify_runtime(development_tools=args.command == "check")
        if args.command == "check":
            observation["inherited_runtime_environment_keys_removed"] = removed
            observation["web_context_assets_source_qualified"] = False
            print(json.dumps(observation, ensure_ascii=False, indent=2))
            return 0
        return _normal_command(args)
    except (OSError, ValueError, KeyError, ImportError, RuntimeError, subprocess.SubprocessError) as error:
        print(json.dumps({"status": "unavailable", "operation": "web_context_assets_entry_unavailable", "reason": str(error),
            "services_force_killed": 0, "qualification_inferred_from_runtime_check": False}, ensure_ascii=False))
        return 2


def _normal_command(args):
    with phase("entry.normal_import_and_bind"):
        sys.path.insert(0, str(HERE.parent / "standalone_web_close_r2"))
        import mas_with_normal_web
        normal = bind_normal_entry(mas_with_normal_web)
    if args.command in ("start", "stop", "status"):
        call("control.imported_Code_origins", verify_control_module_origins)
    if args.command == "status":
        from services_web_context_assets_r1 import current_services_observed, project_control_observation
        value = project_control_observation(call("control.original_status_roundtrip",
            normal.original.control, normal.original.STATE, timeout=20))
        print(normal.canonical(value).decode("utf-8"))
        return 0 if current_services_observed(value) else 2
    if args.command == "start":
        from services_web_context_assets_r1 import load_gate
        from application_endpoints_r1 import preflight_application_endpoints
        call("entry.application_tcp_endpoint_preflight", preflight_application_endpoints,
             normal.original.WindowsInventory(), HERE.parent)
        gate = call("entry.current_admission.load", load_gate)
        try:
            call("entry.current_admission.replay", gate.replay)
            with phase("entry.original_normal_start_inclusive"):
                return normal.main([args.command])
        finally:
            call("entry.current_admission.close", gate.close)
    if args.command == "_serve":
        event("supervisor.original_serve_dispatch")
    if args.command == "stop":
        return call("control.original_normal_stop_inclusive", normal.main, [args.command])
    return normal.main([args.command])

if __name__ == "__main__":
    raise SystemExit(main())
