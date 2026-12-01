"""Read exact COL preparation metadata; never read its private asset locators.

The copied Return and owner QA describe unsigned source preparation. They are
not Construction assessment members, prices, releases or calculation inputs.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path


_ROOT = Path(__file__).resolve().parent / "eco_preparation_metadata_r2"
_PINS = {
    "COL_MAS_EXTERNAL_WALL_ECO_SOURCE_PREPARATION_METADATA_RETURN_R2.json":
        (11736, "47ebc0836cc2e892a51935437b8cba962c1911c8704572d650cc88f0f2b7e556"),
    "COL_EXTERNAL_WALL_ECO_SOURCE_PREPARATION_NON_AUTHOR_QA_R2.json":
        (15933, "0474307e2749e7cbfa8356a7b8c9a3db66dbb1a4861ccc7ab4bb4da47788c26a"),
}
_GAPS = [
    {"id": "whole_wall_source", "owner": "COL", "label": "整墙拆除服务与实际材料适用性",
     "detail": "需完整覆盖承重层、保温层、内外饰面，并避免重复计入拆除和处置。"},
    {"id": "maintenance", "owner": "MAS", "label": "既有维护公式的成本基准与本次绑定",
     "detail": "复用已有每年 0.1% 的维护公式；仍需其适用的安装成本基准。无需另拟维护单价或周期。"},
    {"id": "project_quantities", "owner": "MAS", "label": "合格工程量、事件与共享分摊",
     "detail": "安装、替换和拆除阶段的周数由用户分别填写；旧脚手架共享规则待检查。墙面积不能直接代替脚手架计费面积。"},
    {"id": "formal_service_release", "owner": "interface_owners", "label": "正式服务接口与审阅发行",
     "detail": "新 ECO 服务尚未签署或发行；已有材料发行不覆盖整墙和共享脚手架服务。"},
]

_METHOD_PINS = {
    "authority/structure/structure_audited_dual_line_lifecycle_cost_successor_contract_a28.json":
        (8763, "da75d18b24b87f26e98998299ed61bab464b4973e149f5292c0b208b427c9f7f"),
    "bim_agent_prototype/agents/economic_performance_screening_agent/implementation.py":
        (71894, "8d2a92b7aaaa58a28814b1c738598c5b1ef675ddcb4b07223cbe833f272a7492"),
}


def read_existing_maintenance_method():
    """Locate the existing method bytes without evaluating Source or costs."""
    base = {"status": "unavailable", "calculated": False, "current_project_binding_verified": False,
            "formula_reuse_requested": True, "new_maintenance_price_required": False}
    try:
        workspace = Path(__file__).resolve().parents[4]
        for relative, (size, digest) in _METHOD_PINS.items():
            raw = (workspace / relative).read_bytes()
            if len(raw) != size or hashlib.sha256(raw).hexdigest() != digest:
                raise ValueError("EXISTING_MAINTENANCE_METHOD_PIN_MISMATCH")
        return {**base, "status": "located_existing_method",
            "profile_id": "PATH-B-MAINT-DE-BNB-KG300-0P1-50Y/1.0",
            "annual_rate_lexeme": "0.001", "years": {"start": 1, "end": 50},
            "annual_formula": "eligible_initial_installed_cost * 0.001",
            "present_value_formula": "sum(annual_cost / (1 + discount_rate) ** year, year=1..50)",
            "reporting": "separate_maintenance_sensitivity_not_main_front",
            "source_pins": [{"relative_path": relative, "bytes": pin[0], "sha256": pin[1]}
                            for relative, pin in _METHOD_PINS.items()]}
    except (OSError, ValueError) as error:
        return {**base, "reason": "EXISTING_MAINTENANCE_METHOD_SOURCE_UNAVAILABLE",
                "exception_type": type(error).__name__}


def _read_fixed(name):
    size, digest = _PINS[name]
    raw = (_ROOT / name).read_bytes()
    if len(raw) != size or hashlib.sha256(raw).hexdigest() != digest:
        raise ValueError("ECO_PREPARATION_METADATA_PIN_MISMATCH")
    return json.loads(raw)


def read_eco_preparation(*, context=None):
    """Return nonnumeric preparation status, including fail-closed local gaps."""
    base = {"status": "unavailable", "reason": "COL_ECO_SOURCE_PREPARATION_UNSIGNED_NOT_RELEASED",
        "ECO_value": None, "unit": "EUR", "accepted_scientific_input": False,
        "ECO_calculated": False, "private_source_payloads_read": False,
        "blocking_scope": "economic_assessment_only", "independent_ENV_reads_may_continue": True,
        "maintenance_method": read_existing_maintenance_method(),
        "scaffold_rule_review": {"status": "pending_human_rule_review", "selected_rule_ref": None,
                                 "rule_applied": False}}
    try:
        metadata_name, qa_name = _PINS
        metadata, qa = _read_fixed(metadata_name), _read_fixed(qa_name)
        final, interface = metadata["final_claims"], metadata["interface_status"]
        if not (metadata["metadata_only"] is True
                and metadata["status"] == "SOURCE_PREPARED_UNSIGNED_WITH_TYPED_GAPS"
                and interface["accepted_scientific_input"] is False
                and final["runtime_use_allowed"] is False
                and final["new_formal_release_issued"] is False
                and final["project_ECO_calculated"] is False
                and final["signature"] is None and final["final_decision"] is None
                and qa["audit_only"] is True):
            raise ValueError("ECO_PREPARATION_METADATA_BOUNDARY_MISMATCH")
        source_context = metadata["direct_human_authorization"]["project_context"]
        source_context = {"construction_year": source_context["construction_year"],
            "location": source_context["location"], "scaffold_weeks": source_context["scaffold_use_weeks"]}
        rules = [{key: row[key] for key in ("rule_id", "version", "service", "executed", "adopted_or_released")}
                 for row in metadata["proposed_reusable_rule_summaries"]]
        if any(row["executed"] is not False or row["adopted_or_released"] is not False for row in rules):
            raise ValueError("ECO_PREPARATION_RULE_EXECUTION_BOUNDARY_MISMATCH")
        counts = metadata["source_preparation"]
        return {**base, "source_preparation": {
            "status": "prepared_unsigned", "revision": counts["revision"],
            "source_records": counts["source_records"],
            "full_position_transcriptions": counts["full_position_transcriptions"],
            "blocked_navigation_only_records": counts["blocked_navigation_only_records"],
            "conditional_scaffold_candidates": interface["candidate_services"],
            "reusable_rules": rules, "existing_owner_QA_reused": True,
            "schema_shape_validation": interface["exact_candidate_shape_validation"],
            "schema_shape_is_not_runtime_qualification": True,
            "accepted_SIRADOS_net_basis_reused": counts["accepted_SIRADOS_net_basis_reused"],
            "VAT_rate_percent": counts["VAT_rate_percent"], "VAT_amount": counts["VAT_amount"],
            "source_context": source_context, "requested_context_matches_preparation": context == source_context,
            "metadata_pins": [{"relative_path": "mas/eco_preparation_metadata_r2/" + name,
                "bytes": pin[0], "sha256": pin[1]} for name, pin in _PINS.items()]},
            "remaining_dependencies": [dict(row) for row in _GAPS]}
    except (OSError, KeyError, TypeError, ValueError) as error:
        return {**base, "reason": "ECO_PREPARATION_METADATA_UNAVAILABLE",
            "source_preparation": {"status": "unavailable", "exception_type": type(error).__name__},
            "remaining_dependencies": [dict(row) for row in _GAPS]}


__all__ = ["read_eco_preparation"]
