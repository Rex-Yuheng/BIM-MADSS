"""Reuse the bound R1 supervisor with the normal Windows Web stdin successor.

The original owner command, persistence admission, Store lifecycle, API and
deployment profile are unchanged. Only the read-only Web entry command changes.
"""
from __future__ import annotations

import argparse
from dataclasses import replace
from pathlib import Path
import sys
import time


HERE = Path(__file__).resolve().parent
ORIGINAL = HERE.parent / "standalone_r1"
sys.path.insert(0, str(ORIGINAL))
import mas_standalone as original
from standalone_core import RetainedStartPending, canonical, launch, serve


def with_normal_web(supervisor):
    """Replace only the fixed Web script; retain every original owner callback."""
    names = [service.name for service in supervisor.services]
    if names != ["owner", "api", "web"]:
        raise ValueError("EXACT_ORIGINAL_SERVICE_SET_REQUIRED")
    updated = []
    for service in supervisor.services:
        if service.name == "web":
            command = service.command
            if (not isinstance(command, tuple) or len(command) != 6 or
                    Path(command[1]).resolve() != ORIGINAL / "display_server.mjs" or
                    command[2:] != ("--port", "43808", "--mas-status-port", "44909")):
                raise ValueError("EXACT_ORIGINAL_WEB_COMMAND_REQUIRED")
            service = replace(service, command=(command[0], str(HERE / "display_server.mjs"), *command[2:]))
        updated.append(service)
    supervisor.services = tuple(updated)
    return supervisor


def running(value):
    services = value.get("services")
    return (value.get("operation") == "running" and isinstance(services, dict) and
            set(services) == {"owner", "api", "web"} and
            all(isinstance(row, dict) and row.get("state") == "healthy" for row in services.values()))


def observe_unconfirmed_start(reason, *, expected_control=None):
    """Continue observation of this controller, never repeat a lifecycle action.

    The launch window is a checkpoint, not a cancellation deadline. The outer
    current entry retains Source custody throughout this read-only continuation.
    """
    launch_observation = {"status": "unconfirmed", "reason": reason}
    control_path = original.STATE / "control.json"
    identities = {}
    selected_build = None
    startup_operation = None
    try:
        control_raw = control_path.read_bytes()
        while True:
            original.need(control_path.read_bytes() == control_raw,
                          "START_OBSERVATION_ORIGINAL_CONTROLLER_CHANGED")
            value = dict(original.control(original.STATE, observe_only=True, timeout=20))
            original.need(control_path.read_bytes() == control_raw,
                          "START_OBSERVATION_ORIGINAL_CONTROLLER_CHANGED")
            if expected_control is not None:
                original.need((value.get('session_id'), value.get('supervisor_pid')) == expected_control,
                              'START_OBSERVATION_ORIGINAL_CONTROLLER_CHANGED')
            # New services may appear; an already observed original child may
            # not be replaced, nor may its startup operation/build change.
            children = value.get("managed_children", {})
            for name, identity in identities.items():
                original.need(children.get(name, {}).get("process_creation") == identity,
                              "START_OBSERVATION_ORIGINAL_CHILD_IDENTITY_CHANGED")
            for name, child in children.items():
                identity = child.get("process_creation")
                original.need(isinstance(identity, dict) and identity.get("native_birth")
                              and identity.get("selected_build") and identity.get("operation_id"),
                              "START_OBSERVATION_ORIGINAL_NATIVE_CREATION_REQUIRED")
                context = identity.get("creator_context", {})
                original.need(context.get("supervisor_session_id") == value.get("session_id")
                              and context.get("operation_id") == identity["operation_id"],
                              "START_OBSERVATION_ORIGINAL_STARTUP_OPERATION_MISMATCH")
                if selected_build is None:
                    selected_build, startup_operation = identity["selected_build"], identity["operation_id"]
                original.need(identity["selected_build"] == selected_build
                              and identity["operation_id"] == startup_operation,
                              "START_OBSERVATION_ORIGINAL_SOURCE_OR_OPERATION_CHANGED")
                identities.setdefault(name, identity)
            operation = value.get("operation")
            if operation != "prepared" and not (isinstance(operation, str) and operation.startswith("starting_")):
                break
            time.sleep(.5)
    except (OSError, ValueError, original.Refused) as error:
        return {"status": "unknown", "operation": "unknown", "reason": reason,
                "launch_observation": launch_observation,
                "control_observation": {"status": "unavailable", "reason": str(error)}}
    operation = value.get("operation")
    if running(value):
        value["status"] = "running"
    elif operation == "prepared" or isinstance(operation, str) and operation.startswith("starting_"):
        value["status"] = "pending"
    else:
        value["status"] = "unknown" if operation in (None, "unknown", "running") else "unavailable"
    if value["status"] != "running" and not value.get("reason"):
        value["reason"] = value.get("last_error") or reason
    value["launch_observation"] = launch_observation
    return value


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("start", "status", "stop", "_serve"))
    args = parser.parse_args(argv)
    if args.command in ("status", "stop"):
        return original.main([args.command])
    if args.command == "_serve":
        supervisor = with_normal_web(original.production_supervisor())
        try:
            return serve(supervisor, original.CONTROL_PORT)
        finally:
            if supervisor.admission is not None:
                supervisor.admission.close()
    try:
        value = launch(original.STATE, [str(original.PYTHON), "-B", "-X", "utf8", str(Path(__file__)), "_serve"])
    except RetainedStartPending as pending:
        value = pending.observe()
    except original.Refused as error:
        if str(error) == "SUPERVISOR_LOCKED_CONTROL_UNKNOWN_NO_PID_TAKEOVER":
            value = {"status": "unknown", "operation": "unknown", "reason": str(error)}
            print(canonical(value).decode("utf-8"))
            return 2
        if str(error) != "SUPERVISOR_START_UNCONFIRMED_CONTROL_RETAINED_NO_FORCE_KILL":
            raise
        value = observe_unconfirmed_start(str(error))
    else:
        operation = value.get("operation")
        if operation == "prepared" or isinstance(operation, str) and operation.startswith("starting_"):
            value = observe_unconfirmed_start("SUPERVISOR_EXISTING_START_IN_PROGRESS",
                expected_control=(value['session_id'],value['supervisor_pid']))
    print(canonical(value).decode("utf-8"))
    return 0 if running(value) else 2


if __name__ == "__main__":
    raise SystemExit(main())
