"""One exact wall command, one retained Owner port, the original full DAG.

No Store constructor, scientific arithmetic, Host action, search or inference
belongs here. The original serial Owner remains the sole ECO executor.
"""
from __future__ import annotations

import copy
from pathlib import Path
import re

from production_owner_bridge_r1.core import (NO_EFFECTS, RUNTIME_RELATIVE,
    canonical, document, hash_value, need, pin)
from production_owner_bridge_r1.owner_port import NormalOwnerPort
from production_owner_bridge_r1 import scheduler as bridge_scheduler
from production_owner_bridge_r1.tools import _registry, TOOL_RESPONSIBILITIES

SCHEMA = "mas-project-assessment-autonomous-run/0.1-source-candidate"
TARGET_TASKS = tuple(bridge_scheduler.DEPENDENCIES)
WALL_UID_PATTERN = r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}-[0-9a-f]{8}$"
ENTRY_FILES = ("__init__.py", "api.py", "service.py")


def _reason(error):
    return str(getattr(error, "code", str(error)))[:512]


def _fields(value, names):
    value = value if type(value) is dict else {}
    return {name: copy.deepcopy(value.get(name)) for name in names}


class _ObservedTransport:
    """Observe the existing normal transport, including an uncertain return."""
    def __init__(self, original, port):
        self.original, self.port = original, port

    def owner_eco_http(self, *, raw):
        self.port.owner_post_attempts += 1
        self.port.submitted_command_pin = pin(raw)
        status, body = self.original.owner_eco_http(raw=raw)
        self.port.owner_post_responses += 1
        self.port.owner_reply_ref = {"http_status": status, **pin(body)}
        return status, body


class _AutonomousOwnerPort(NormalOwnerPort):
    """NormalOwnerPort plus request-local transport counters; no retry logic."""
    def __init__(self, **options):
        super().__init__(**options)
        self.owner_post_attempts = self.owner_post_responses = 0
        self.submitted_command_pin = self.owner_reply_ref = None

    def _module(self, name):
        original = super()._module(name)
        return _ObservedTransport(original, self) if name == "new_model_display_r3.api" else original


def _extension_coverage(port):
    """The retained bridge grant cannot silently authorize newly added Source."""
    runtime = port.workspace / RUNTIME_RELATIVE / "mas"
    package = Path(__file__).resolve().parent
    need(package == (runtime / "autonomous_run_r1").resolve(),
         "AUTONOMOUS_RUN_SOURCE_NOT_INSTALLED_AT_BOUND_ORIGIN")
    selected_path = runtime / "production_owner_bridge_r1/root_binding/current_owner_bridge_expected_binding.json"
    selected = document(selected_path.read_bytes())
    manifest_ref = selected["source_manifest_ref"]
    # activation() already holds and verifies this exact Root-selected file.
    retained_raw = next((held.raw.get(manifest_ref["relative_path"])
        for held in port._dependency_handles if hasattr(held, "raw") and
        manifest_ref["relative_path"] in held.raw), None)
    need(retained_raw is not None, "AUTONOMOUS_RUN_RETAINED_ROOT_SOURCE_MANIFEST_REQUIRED")
    files = document(retained_raw)["files"]
    for name in ENTRY_FILES:
        relative = RUNTIME_RELATIVE + "/mas/autonomous_run_r1/" + name
        expected = pin((package / name).read_bytes())
        need(any(row.get("relative_path") == relative and
            all(row.get(key) == expected[key] for key in ("bytes", "sha256")) for row in files),
            "AUTONOMOUS_RUN_EXTENSION_NOT_IN_EXACT_ROOT_SOURCE:" + name)
    return {"extension_entry": "autonomous_run_r1.api.install_routes",
        "extension_source_in_root_manifest": True, "source_manifest_ref": copy.deepcopy(manifest_ref)}


def _binding(port):
    try:
        value = port.activation()
        need(value.get("status") == "active" and value.get("production_bridge_bound") is True,
             value.get("reason") or "CURRENT_SEVEN_ROLE_OWNER_BRIDGE_SOURCE_NOT_ROOT_BOUND")
        return {**value, **_extension_coverage(port)}
    except Exception as error:
        return {"status": "unavailable", "production_bridge_bound": False,
            "reason": _reason(error), "authority_created": False,
            "extension_source_in_root_manifest": False}


def _execution_command(port):
    rows = port.collection()["walls"]
    need(len(rows) == 1 and rows[0].get("wall_unique_id") == port.wall_unique_id,
         "AUTONOMOUS_RUN_EXACT_CURRENT_WALL_REQUIRED")
    row = rows[0]
    need(row.get("owner_scope", {}).get("mode_id") == "material_mode",
         "AUTONOMOUS_RUN_CROSS_MODE_WALL_REFUSED")
    transport = row["transport"]
    preparation = hash_value(transport["preparation"]["preparation_sha256"])
    result = hash_value(transport["current_design_result_sha256"])
    # The Owner supplies both hashes. The request ID is deterministic so two
    # concurrent requests also reach the Owner's existing idempotency seam.
    identity = {"mode_id": port.mode_id, "wall_unique_id": port.wall_unique_id,
        "expected_preparation_sha256": preparation,
        "expected_current_design_result_sha256": result}
    return {"request_id": "mas-autonomous-r1:" + pin(canonical(identity))["sha256"],
        **{key: value for key, value in identity.items() if key != "mode_id"}}


def _effect_counts(port, *, role=None):
    economic = role in (None, "economic_assessment")
    attempts = port.owner_post_attempts if economic else 0
    return {"registered_Python_tool_invocations": None,
        "original_owner_ECO_POST_attempts": attempts,
        "original_owner_ECO_POST_responses": port.owner_post_responses if economic else 0,
        "ENV_calculations": 0, "ECO_calculations": None if attempts else 0,
        "original_Store_writes": None if attempts else 0,
        "new_Store_constructors": 0, "Host_calls": 0, "LLM_calls": 0,
        "formal_solver_runs": 0,
        "unknown_count_reason": "ORIGINAL_OWNER_POST_IS_NOT_A_PER_REQUEST_COMPUTE_OR_WRITE_RECEIPT" if attempts else None}


def _effects(port, *, role=None):
    counts = _effect_counts(port, role=role)
    return {**NO_EFFECTS, "ECO_called": None if counts["original_owner_ECO_POST_attempts"] else False,
        "Store_written": None if counts["original_owner_ECO_POST_attempts"] else False}


def _owner_ref(owner, output):
    saved = owner.get("persistence") or {}
    identity = saved.get("owner_store_identity") or {}
    return {"source_ref": copy.deepcopy(output.get("source_ref") or output.get("raw_pin")),
        "original_result_pin": copy.deepcopy(owner.get("original_eco_result_pin")),
        "persistence": {**_fields(saved, ("status", "reason", "result_id", "result_sha256", "stored_bytes",
            "saved_record_sha256", "persistence_qualification_ref", "idempotent_replay")),
            "binding": _fields(saved.get("binding"), ("wall_unique_id", "preparation_sha256",
                "current_design_result_sha256", "capture_pin", "policy_ref")),
            "original_store_identity": {**_fields(identity, ("database_path", "device", "inode", "project_id", "project_scope_sha256")),
                "owner_scope": _fields(identity.get("owner_scope"), ("mode_id", "case_id", "component_id", "mode_session_id", "path_id"))}}}


def _execution(cycle, port, command, preparation_error, binding):
    step = (cycle.get("outputs") or {}).get("ECO_calculation") or {}
    output = step.get("output") or {}
    owner = output.get("owner_return") or {}
    status = "unavailable"
    reason = step.get("reason") or output.get("reason") or owner.get("reason")
    if not binding["production_bridge_bound"]:
        reason = binding["reason"]
    elif preparation_error:
        reason = preparation_error
    elif output.get("status") == "reused_original_owner_result":
        status = "reused_original_owner_result"
    elif port.owner_post_attempts:
        status = ("original_owner_returned" if port.owner_post_responses and owner and
            owner.get("status") != "unavailable" and output.get("http_status", 500) < 400 else "unavailable")
        if not port.owner_post_responses:
            status, reason = "unconfirmed", reason or "ORIGINAL_OWNER_POST_RETURN_NOT_CONFIRMED_READBACK_REQUIRED"
    counts = _effect_counts(port)
    counts["registered_Python_tool_invocations"] = int(bool(step.get("registered_tool_invoked")))
    return {"status": status, "reason": reason, "owner_status": owner.get("status"),
        "execution_command": copy.deepcopy(command), "command_created_by": "server_current_normal_owner_read",
        "owner_result_ref": _owner_ref(owner, output),
        "duplicate_calculation_prevented": output.get("duplicate_calculation_prevented", False),
        "owner_post_attempted": bool(port.owner_post_attempts),
        "owner_post_response_received": bool(port.owner_post_responses),
        "owner_transport_reply_ref": copy.deepcopy(port.owner_reply_ref),
        "automatic_POST_retry": False, "refresh_observation_required": bool(port.owner_post_attempts),
        "historical_owner_effects_excluded_from_current_counts": True,
        "effect_counts": counts, "effects": _effects(port)}


def _not_run_cycle(port, error, binding):
    graph = bridge_scheduler.dependency_closure(TARGET_TASKS)
    registry, roles = _registry(port)
    nodes = [{"capability": task,
        "role": roles.role_for_responsibility(bridge_scheduler.RESPONSIBILITIES[task], registry=registry),
        "responsibility_id": bridge_scheduler.RESPONSIBILITIES[task], "dependencies": list(deps),
        "tool_name": bridge_scheduler.CAPABILITY_TOOLS.get(task), "status": "unavailable",
        "reason": error, "operation_invoked": False, "registered_tool_invoked": False}
        for task, deps in graph.items()]
    tools = [{"tool_name": tool, "responsibility_id": owner,
        "role_id": roles.role_for_responsibility(owner, registry=registry), "status": "registered_not_requested",
        "reason": error, "production_bridge_bound": binding["production_bridge_bound"]}
        for tool, owner in TOOL_RESPONSIBILITIES.items()]
    return {"status": "unavailable", "reason": error, "target_tasks": list(TARGET_TASKS),
        "dependency_graph": {key: list(value) for key, value in graph.items()}, "ready_batches": [],
        "capabilities": nodes, "outputs": {}, "data_access_calls": port.calls,
        "tool_registry": {"status": "registered", "mapping": registry["mapping"], "tools": tools,
            "logical_role_count": 7, "registered_tool_count": 8, "source_pin": registry["source_pin"]}}


def _roles(cycle, port):
    rows = []
    for role, responsibilities in (cycle.get("tool_registry") or {}).get("mapping", {}).items():
        nodes = [node for node in cycle.get("capabilities", []) if node.get("role") == role]
        states = [node["status"] for node in nodes]
        status = "unavailable" if not states or all(value == "unavailable" for value in states) else (
            "disabled" if all(value == "disabled" for value in states) else
            "ok" if all(value in ("ok", "disabled") for value in states) else "partial")
        reasons = list(dict.fromkeys(node["reason"] for node in nodes if node.get("reason")))
        social = (cycle.get("outputs") or {}).get("SOC_source_collection") or {}
        if role == "constraint_evidence_quality" and social.get("method_status"):
            reasons.append(social["method_status"])
        counts = _effect_counts(port, role=role)
        counts["registered_Python_tool_invocations"] = sum(bool(node.get("registered_tool_invoked")) for node in nodes)
        rows.append({"role_id": role, "status": status, "reason": reasons[0] if reasons else None,
            "reasons": reasons, "responsibility_ids": list(responsibilities),
            "capability_ids": [node["capability"] for node in nodes],
            "effects": _effects(port, role=role), "effect_counts": counts})
    return rows


def _demo_view(port):
    """Project the same cached Owner revision; never run a second lookup."""
    demo = port.demo_context()
    result = _fields(demo, ("schema_version", "status", "reason", "context", "context_id",
        "context_revision_id", "source_ref", "old_scientific_context_rebound",
        "original_store_persisted", "accepted_saved_by_original_owner", "persistence_qualification_ref",
        "current_runtime_policy_ref", "historical_policy_compatibility_used"))
    result["owner_store_identity"] = _fields(demo.get("owner_store_identity"),
        ("database_path", "device", "inode", "project_id", "project_scope_sha256", "owner_scope"))
    revision = demo.get("revision") or {}
    regional = {"status": "unavailable", "reason": demo.get("reason") or "DEMO_OWNER_REVISION_RECORD_UNAVAILABLE",
        "factor_applied": False, "old_scientific_context_rebound": False}
    revision_ref = None
    year = {"status": "future_extension", "required_for_demo": False, "execution_enabled": False, "factor": None}
    if revision:
        try:
            digest = hash_value(revision["project_context_revision_hash"])
            preimage = {key: value for key, value in revision.items()
                if key not in {"project_context_revision_hash", "project_context_revision_id"}}
            need(pin(canonical(preimage))["sha256"] == digest and
                revision.get("project_context_revision_id") == "project-context:sha256:" + digest and
                demo.get("context_revision_id") == revision["project_context_revision_id"] and
                revision.get("project_context") == demo.get("context"),
                "AUTONOMOUS_RUN_DEMO_REVISION_HASH_OR_CONTEXT_MISMATCH")
            regional = _fields(revision.get("regional_price_factor"), ("schema_version", "status", "reason",
                "reason_code", "database_release_id", "database_file_sha256", "country_code",
                "source_region_name", "region_level", "provider", "edition_year", "series_as_of_month",
                "source_file_sha256", "source_page_index", "source_printed_page", "source_row_locator",
                "database_review_state", "database_final_review_ref", "database_source_owner_acceptance_ref",
                "granularity_selection", "project_location_mapping_status",
                "review_release_and_consumer_acceptance_refs", "external_owner_acceptance_required",
                "external_owner_acceptance_status", "regional_price_context_id", "production_bridge_bound", "fixture_only",
                "lookup_scope", "factor", "factor_numerator", "factor_denominator", "factor_decimal_string",
                "source_literal", "factor_id", "region_id", "region", "release_id", "source_refs",
                "regional_price_context_hash", "bound_context", "owner_policy_ref", "application_eligibility",
                "factor_applied", "project_cost_returned", "scientific_ready"))
            regional["old_scientific_context_rebound"] = False
            revision_ref = {"context_revision_id": revision["project_context_revision_id"],
                "project_context_revision_hash": digest, "identity": copy.deepcopy(revision.get("identity")),
                "owner_read_source_ref": copy.deepcopy(demo.get("source_ref")),
                "legacy_context_ref": copy.deepcopy(revision.get("legacy_context_ref"))}
            year = _fields(revision.get("year_price_index"), ("status", "required_for_demo", "execution_enabled",
                "factor", "interpolation_performed", "region_factor_used_as_time_index", "construction_year_used_as_price_period"))
        except Exception as error:
            regional["reason"] = _reason(error)
    result.update(revision_ref=revision_ref, regional_price_factor=regional, year_price_index=year,
        old_scientific_context_rebound=False)
    return result


def _compact(cycle, port, binding, execution):
    observations = (cycle.get("observation") or {}).get("component_instances") or []
    instance = next((row for row in observations if row.get("instance_id") == port.wall_unique_id), {})
    outputs = cycle.get("outputs") or {}
    optimisation = outputs.get("optimisation_boundary") or {}
    preparation = optimisation.get("preparation") or {}
    llm = outputs.get("LLM_boundary") or {}
    demo = _demo_view(port)
    site = outputs.get("site_climate_context") or {}
    counts = _effect_counts(port)
    counts["registered_Python_tool_invocations"] = sum(bool(row.get("registered_tool_invoked")) for row in cycle.get("capabilities", []))
    tool_registry = copy.deepcopy(cycle.get("tool_registry") or {})
    tool_registry["source_binding_status"] = copy.deepcopy(binding)
    for row in tool_registry.get("tools", []):
        row["production_bridge_bound"] = binding["production_bridge_bound"]
        row["effects"] = _effects(port, role=row.get("role_id")) if row.get("tool_name") == "execute_eco_project" else dict(NO_EFFECTS)
        row["original_owner_ECO_POST_attempts"] = port.owner_post_attempts if row.get("tool_name") == "execute_eco_project" else 0
    return {"schema_version": SCHEMA, "status": cycle.get("status", "unavailable"),
        "reason": cycle.get("reason") or (execution.get("reason") if execution["status"] in ("unavailable", "unconfirmed") else None),
        "mode_id": port.mode_id, "wall_unique_id": port.wall_unique_id, "workflow_path": "path_b",
        "fixture_only": bool(port.fixture_only), "source_binding_status": copy.deepcopy(binding),
        "instance_identity": copy.deepcopy(instance.get("identity_binding")), "execution": execution,
        "role_statuses": _roles(cycle, port), "tool_registry": tool_registry,
        "run_cycle": _fields(cycle, ("status", "reason", "target_tasks", "dependency_graph", "ready_batches",
            "capabilities", "dispatch_summary", "dispatch_mode", "data_access_calls")),
        "slot_results": [{**_fields(slot, ("slot_id", "slot_instance_id")),
            "owner_results": {domain: _fields(value, ("status", "reason", "value_lexeme", "unit", "result_ref",
                "original_result_pin", "context_binding", "cost_scope", "source_amount_field"))
                for domain, value in slot.get("owner_results", {}).items()}}
            for slot in instance.get("slot_results", [])],
        "new_demo_context": demo,
        "site_climate_context": {**_fields(site, ("status", "location_input", "location_source_ref", "official_climate")),
            "demo_location_input": (demo.get("context") or {}).get("location"),
            "regional_context_extension": copy.deepcopy(demo["regional_price_factor"]),
            "regional_context_source": "same_normal_owner_cached_Demo_revision",
            "old_scientific_context_rebound": False},
        "preparations": {"optimisation": {**_fields(optimisation, ("status", "reason", "solver_executed")),
            "preparation": _fields(preparation, ("schema_version", "status", "targets", "reason_codes", "formal_search_enabled"))},
            "LLM": _fields(llm, ("status", "reason", "providers", "LLM_called"))},
        "diagnostics": {"SOC": _fields(outputs.get("SOC_source_collection"), ("status", "method_status", "SOC_score")),
            "quality": _fields((outputs.get("quality_diagnostics") or {}).get("output"),
                ("status", "instance_diagnostics", "data_quality_score", "field_failures_block_only_dependent_claims"))},
        "effects": _effects(port), "effect_counts": counts, "Agent_count": 0, "LLM_count": 0,
        "formal_solver_run": False, "scientific_ready": False, "selection_created": False,
        "reading_outputs_are_from_one_request_snapshot": True,
        "complete_original_bytes_location": "existing_original_owner_and_Store_only",
        "claim_ceiling": "HOAI_LPH_1_3_exact_observed_wall_screening_not_whole_building_or_selection"}


def _run_with_port(port):
    """Private test seam. Public callers cannot inject a port, flag or target."""
    binding = _binding(port)
    command, preparation_error = None, None
    try:
        prepared = _execution_command(port)
        # Passing no command closes only ECO while all independent roles run.
        if binding["production_bridge_bound"]:
            command = prepared
    except Exception as error:
        preparation_error = _reason(error)
    try:
        cycle = bridge_scheduler._run_with_port(port, target_tasks=TARGET_TASKS, execution_command=command)
    except Exception as error:
        cycle = _not_run_cycle(port, _reason(error), binding)
    execution = _execution(cycle, port, command, preparation_error, binding)
    return _compact(cycle, port, binding, execution)


def run_cycle(*, mode_id, wall_unique_id):
    """Normal public autonomous command. Exactly two inputs, fixed full DAG."""
    need(mode_id == "material_mode", "AUTONOMOUS_RUN_MATERIAL_MODE_ONLY")
    need(type(wall_unique_id) is str and re.fullmatch(WALL_UID_PATTERN, wall_unique_id),
         "AUTONOMOUS_RUN_EXACT_REVIT_WALL_UID_REQUIRED")
    port = _AutonomousOwnerPort(mode_id=mode_id, workflow_path="path_b", wall_unique_id=wall_unique_id)
    need(port.fixture_only is False, "AUTONOMOUS_RUN_NORMAL_OWNER_PORT_REQUIRED")
    result = None
    try:
        result = _run_with_port(port)
        return result
    finally:
        try:
            port.finish()
        except Exception as error:
            if result is None:
                raise
            result.update(status="unavailable", reason=_reason(error), retained_dependency_replay="failed")
            result["execution"].update(status="unconfirmed" if port.owner_post_attempts else "unavailable",
                reason=_reason(error), refresh_observation_required=bool(port.owner_post_attempts))
