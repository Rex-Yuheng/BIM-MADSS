"""Scoped input diagnosis, explicitly requested on the original Owner thread.

This summarizes missingness and original result references in an exact adopted
packet. It does not re-evaluate ENV/ECO, infer a complete LCC, or admit inputs.
"""
from .admission import need
from .journal import canonical, digest, require_hash, _document

PREPARE_SCHEMA = "mas-prepare-lifecycle-diagnostic-command/1.0"
PREPARATION_METHOD = "adopted_frozen_input_missingness_summary/1.0"
CORE_KEYS = ("env.reconcile_quantity", "env.indicator_impact", "env.native_volume_impact",
    "eco.scaffolding", "eco.demolition", "eco.replacement", "env.module_impact", "env.sum_impacts")


def validate_prepare(command, binding, *, owner_scope, fixture_only):
    need(type(command) is dict and set(command) == {
        "schema_version", "request_id", "input_sha256", "input"} and
        command["schema_version"] == PREPARE_SCHEMA and type(command["request_id"]) is str and
        bool(command["request_id"].strip()), "MATERIAL_PIPELINE_EXACT_PREPARE_COMMAND_REQUIRED")
    require_hash(command["input_sha256"])
    packet = command["input"]
    need(type(packet) is dict and digest(packet) == command["input_sha256"] == binding["input_sha256"],
         "MATERIAL_PIPELINE_PREPARE_INPUT_BYTES_CHANGED")
    input_ref = binding.get("input_ref")
    need(type(input_ref) is dict and set(input_ref) == {"relative_path", "bytes", "sha256"} and
         input_ref["bytes"] == len(canonical(packet)) and input_ref["sha256"] == command["input_sha256"],
         "MATERIAL_PIPELINE_EXACT_RETAINED_PREPARE_INPUT_REF_REQUIRED")
    permission = binding.get("diagnostic_preparation")
    need(type(permission) is dict and permission == {
        "method_id": PREPARATION_METHOD, "request_id": command["request_id"],
        "role_id": "constraint_evidence_quality", "allowed": True},
        "MATERIAL_PIPELINE_EXPLICIT_PREPARE_USE_UNBOUND")
    need(packet.get("schema_version") == "mas-representative-frozen-lifecycle-input/1.0" and
         packet.get("fixture_only") is fixture_only and packet.get("scientific_ready") is False and
         packet.get("formal_search_runtime_enabled") is False and packet.get("LLM_execution_enabled") is False,
         "MATERIAL_PIPELINE_SCOPED_PREPARE_PACKET_REQUIRED")
    need(packet.get("owner_scope") == owner_scope == binding["owner_scope"] and
         packet.get("component_instance_id") == binding["component_instance_id"],
         "MATERIAL_PIPELINE_PREPARE_OWNER_INSTANCE_CHANGED")
    need(type(packet.get("frozen")) is dict and type(packet["frozen"].get("freeze_ref")) is dict and
         type(packet.get("scope_semantics")) is str and bool(packet["scope_semantics"]),
         "MATERIAL_PIPELINE_EXACT_RETAINED_FREEZE_REQUIRED")
    gaps = packet.get("typed_missingness")
    need(type(gaps) is list and bool(gaps), "MATERIAL_PIPELINE_DECLARED_MISSINGNESS_REQUIRED")
    for gap in gaps:
        need(type(gap) is dict and gap.get("status") in {
            "not_assessed", "unavailable", "unknown_or_not_declared_as_original"} and
            gap.get("value") is None and all(type(gap.get(key)) is str and bool(gap[key])
                for key in ("scope", "reason", "blocks")), "MATERIAL_PIPELINE_TYPED_INPUT_GAP_REQUIRED")
    return _document(canonical(packet))


def build_diagnostic(packet, binding, *, core_provenance, fixture_only):
    """Report source-stated missingness; original values remain labelled facts."""
    return _document(canonical({"schema_version": "mas-frozen-lifecycle-input-diagnostic/1.0",
        "method_id": PREPARATION_METHOD, "role_id": "constraint_evidence_quality",
        "input_sha256": binding["input_sha256"], "input_ref": binding.get("input_ref"),
        "owner_scope": binding["owner_scope"], "component_instance_id": binding["component_instance_id"],
        "scope_semantics": packet["scope_semantics"], "freeze_ref": packet["frozen"]["freeze_ref"],
        "task_status": "completed", "result_status": "partial_unavailable",
        "reported_input_missingness": packet["typed_missingness"],
        "retained_original_facts": packet.get("expected_retained_original_facts", {}),
        "retained_input_refs": binding.get("frozen_input_refs", []),
        "original_core_handshake": {"status": "synthetic_fixture_only" if fixture_only else
            "genuine_existing_loader_and_core_verified_no_numeric_invocation", "ports": core_provenance,
            "numeric_calls": 0, "new_Owner_or_loader_constructors": 0},
        "input_checks": {"Root_exact_packet_hash": True, "Owner_scope_and_instance": True,
            "explicit_preparation_use": True, "original_frozen_ref_retained": True},
        "scientific_ready": False, "project_runtime_admission_created": False,
        "fixture_only": fixture_only, "formal_solver_runs": 0, "LLM_calls": 0,
        "cancelled_run_restarted": False, "current_model_result_claimed": False,
        "conclusion_ceiling": "adopted input missingness summary and retained original facts; no new ENV/ECO result, full LCC or scientific admission"}))
