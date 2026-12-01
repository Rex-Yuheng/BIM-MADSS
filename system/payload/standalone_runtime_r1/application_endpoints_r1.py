"""Explicit transport endpoints from the existing pinned installation profile."""
from __future__ import annotations

import json


def current_owner_endpoint(profile=None):
    if profile is None:
        from normal_entry_pool_bridge_r1 import installation_instance_and_profile
        _, profile = installation_instance_and_profile()
    endpoints = profile.get("application_endpoints") if type(profile) is dict else None
    if (type(endpoints) is not dict or set(endpoints) != {"schema_version", "current_owner"}
            or endpoints["schema_version"] != "mas-local-application-endpoints/1.0"):
        raise ValueError("CURRENT_INSTALLATION_EXPLICIT_APPLICATION_ENDPOINTS_REQUIRED")
    owner = endpoints["current_owner"]
    if (type(owner) is not dict or set(owner) != {"host", "port"}
            or owner["host"] != "127.0.0.1" or type(owner["port"]) is not int
            or not 1024 <= owner["port"] < 49152
            or owner["port"] in (43808, 44909, 44919, 44929, 44939)):
        raise ValueError("CURRENT_OWNER_EXACT_DISTINCT_LOOPBACK_ENDPOINT_REQUIRED")
    return {"host": owner["host"], "port": owner["port"],
            "base_url": "http://127.0.0.1:" + str(owner["port"])}


def current_application_ports(profile=None):
    return sorted((43808, 44909, 44919, 44929, 44939, current_owner_endpoint(profile)["port"]))

def preflight_application_endpoints(inventory, runtime_root, *, profile=None):
    """Refuse unrelated listeners; the original service bind remains authoritative."""
    from process_identity import classify_runtime_process
    owner = current_owner_endpoint(profile)
    ports = (44909, owner["port"], 44929, 44919, 43808, 44939)
    native = inventory.observe(ports)
    connections, processes, listeners = (native.get(key) for key in ("tcp_connections", "processes", "listeners"))
    if (type(connections) is not list or type(processes) is not list or type(listeners) is not list
            or any(type(row) is not dict for row in connections + processes + listeners)):
        raise ValueError("APPLICATION_TCP_ENDPOINT_OBSERVATION_UNKNOWN")
    by_pid = {row.get("pid"): row for row in processes}
    conflicts, deferred = [], []
    for row in connections:
        if row.get("port") not in ports or type(row.get("pid")) is not int or not row.get("state"):
            raise ValueError("APPLICATION_TCP_ENDPOINT_ROW_UNKNOWN")
    # Windows also reports wildcard Bound and established outbound rows for a
    # client's local port. They do not establish a service listener or prove
    # that its loopback bind will fail. Inventory already separates listeners.
    for row in listeners:
        if row.get("port") not in ports or type(row.get("pid")) is not int:
            raise ValueError("APPLICATION_TCP_ENDPOINT_ROW_UNKNOWN")
        process = by_pid.get(row["pid"])
        related = (classify_runtime_process(process, runtime_root)["related_to_runtime"]
                   if process is not None else None)
        if related is True:
            # The original service/controller checks still require its exact
            # native identity and current command/binding. This is no adoption.
            deferred.append(dict(row))
        else:
            conflicts.append({**row, "process_name": (process or {}).get("name"),
                              "reason": "selected local application endpoint is already bound"})
    if conflicts:
        raise ValueError("APPLICATION_ENDPOINT_CONFLICT:" + json.dumps(conflicts, ensure_ascii=False,
                         allow_nan=False, sort_keys=True, separators=(",", ":")))
    return {"status": "no_unrelated_application_listeners_observed", "ports": list(ports),
            "deferred_to_original_exact_identity_checks": deferred}
