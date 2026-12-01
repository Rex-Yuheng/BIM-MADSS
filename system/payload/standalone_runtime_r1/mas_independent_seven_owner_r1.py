"""Ordinary ECO entry with the fixed product runtime and original lifecycle."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from runtime_environment import HERE, PYTHON, process_environment, verify_runtime


def bind_normal_entry(normal):
    """Select fixed sibling origins while preserving the normal supervisor."""
    normal.original.PYTHON = PYTHON
    import services_seven_owner_r1
    inherited_factory = normal.original.production_supervisor

    def factory(*, full_source=True):
        return services_seven_owner_r1.production_supervisor(normal.original, inherited_factory, full_source=full_source)

    normal.original.production_supervisor = factory
    normal.with_normal_web = services_seven_owner_r1.selected_services
    normal.running = services_seven_owner_r1.current_services_observed
    inherited_launch = normal.launch
    expected_entry = HERE.parent / "standalone_web_close_r2/mas_with_normal_web.py"

    def launch_product(root, command):
        expected = [str(PYTHON), "-B", "-X", "utf8", str(expected_entry), "_serve"]
        if command != expected or root != normal.original.STATE:
            raise ValueError("ECO_ENTRY_EXACT_ORIGINAL_CONTROLLER_LAUNCH_REQUIRED")
        value = inherited_launch(root, [str(PYTHON), "-B", "-X", "utf8", str(HERE / "mas_independent_seven_owner_r1.py"), "_serve"])
        return services_seven_owner_r1.project_control_observation(value)

    normal.launch = launch_product
    return normal


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("check", "start", "status", "stop", "_serve"))
    args = parser.parse_args(argv)
    environment, removed = process_environment()
    os.environ.clear()
    os.environ.update(environment)
    try:
        observation = verify_runtime()
        if args.command == "check":
            observation["inherited_runtime_environment_keys_removed"] = removed
            print(json.dumps(observation, ensure_ascii=False, indent=2))
            return 0
        normal_path = HERE.parent / "standalone_web_close_r2"
        sys.path.insert(0, str(normal_path))
        import mas_with_normal_web
        normal = bind_normal_entry(mas_with_normal_web)
        if args.command == "status":
            from services_seven_owner_r1 import current_services_observed, project_control_observation
            value = project_control_observation(normal.original.control(normal.original.STATE, timeout=20))
            print(normal.canonical(value).decode("utf-8"))
            return 0 if current_services_observed(value) else 2
        if args.command == "start":
            # Qualify even an attach to an already running controller. A missing
            # ECO gate never silently starts or accepts the old ENV command set.
            from services_seven_owner_r1 import load_gate
            gate = load_gate()
            try:
                gate.replay()
                return normal.main([args.command])
            finally:
                gate.close()
        return normal.main([args.command])
    except (OSError, ValueError, KeyError, ImportError, RuntimeError, subprocess.SubprocessError) as error:
        print(json.dumps({"status": "unavailable", "operation": "current_design_ECO_entry_unavailable",
            "reason": str(error), "services_force_killed": 0,
            "qualification_inferred_from_runtime_check": False}, ensure_ascii=False))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
