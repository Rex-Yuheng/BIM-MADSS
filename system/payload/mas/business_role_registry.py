"""Seven local business-tool roles from one exact received G28 contract member.

The eleven semantic owners remain distinct. Loading this registry neither
starts seven agents/processes nor activates authority, routing or formal search.
Only the fixed workspace-relative contract member is read; no directory scan,
Store, Host or sibling workspace is involved.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any


_CONTRACT_MEMBER = Path(
    ".bounded/g28_new_mas_actual_adoption_r1/transport/docs/framework/"
    "path_runtime_contract.json"
)
_CONTRACT_BYTES = 27653
_CONTRACT_SHA256 = "37c13ca8379152eb3496c40f589755a6c5c46526c9e3d53227ab3e41baca57ad"
_MAPPING_POINTER = "/client_runtime_boundary/target_role_organization/mapping"
_ROLE_RESPONSIBILITIES = (
    ("project_bim_context", ("project_context_agent", "bim_agent", "site_climate_agent")),
    ("material_component_binding", ("material_epd_mapping_agent",)),
    ("environmental_assessment", ("environmental_performance_screening_agent",)),
    ("economic_assessment", ("economic_performance_screening_agent",)),
    ("constraint_evidence_quality", (
        "constraint_agent", "data_quality_uncertainty_agent", "social_performance_screening_agent",
    )),
    ("optimisation", ("optimization_agent",)),
    ("explanation", ("mcdm_explanation_agent",)),
)


class RoleRegistryError(ValueError):
    """Typed local registry refusal, never a fallback role or authority grant."""

    def __init__(self, code: str):
        self.code = code
        super().__init__(code)


def _require(condition: bool, code: str) -> None:
    if not condition:
        raise RoleRegistryError(code)


def _unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        _require(key not in result, "G28_ROLE_CONTRACT_DUPLICATE_KEY")
        result[key] = value
    return result


def _reject_nonfinite(_: str) -> None:
    raise RoleRegistryError("G28_ROLE_CONTRACT_NONFINITE_JSON")


def _validate_mapping(mapping: Any) -> None:
    expected = {role: list(owners) for role, owners in _ROLE_RESPONSIBILITIES}
    _require(type(mapping) is dict and mapping == expected, "G28_ROLE_MAPPING_MISMATCH")


def load_role_registry(workspace: Path) -> dict[str, Any]:
    """Read and pin-check the received member, then register its exact seven roles.

    The returned plain dictionary is JSON serializable. Source status and the
    contract's false implementation/process/chain flags are retained verbatim;
    registration supplies a local responsibility lookup, not owner qualification.
    """
    try:
        raw = (Path(workspace) / _CONTRACT_MEMBER).read_bytes()
    except (OSError, TypeError, ValueError) as error:
        raise RoleRegistryError("G28_ROLE_CONTRACT_UNAVAILABLE") from error
    _require(
        len(raw) == _CONTRACT_BYTES
        and hashlib.sha256(raw).hexdigest() == _CONTRACT_SHA256,
        "G28_ROLE_CONTRACT_RAW_PIN_MISMATCH",
    )
    try:
        contract = json.loads(
            raw.decode("utf-8", errors="strict"),
            object_pairs_hook=_unique_object,
            parse_constant=_reject_nonfinite,
        )
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise RoleRegistryError("G28_ROLE_CONTRACT_INVALID_JSON") from error
    _require(
        type(contract) is dict
        and contract.get("schema_version") == "structure-path-runtime-contract/1.0"
        and contract.get("contract_id") == "structure-path-runtime-1.2.0",
        "G28_ROLE_CONTRACT_KIND_MISMATCH",
    )
    client = contract.get("client_runtime_boundary")
    _require(type(client) is dict, "G28_ROLE_CLIENT_BOUNDARY_REQUIRED")
    organization = client.get("target_role_organization")
    _require(type(organization) is dict, "G28_ROLE_ORGANIZATION_REQUIRED")
    mapping = organization.get("mapping")
    _validate_mapping(mapping)
    _require(
        organization.get("target_logical_role_count") == 7
        and organization.get("preserved_semantic_responsibility_count") == 11,
        "G28_ROLE_COUNTS_MISMATCH",
    )
    _require(
        all(organization.get(key) is False for key in (
            "runtime_implemented_by_mapping", "mandatory_fixed_runtime_chain",
            "independent_process_count_implied", "registered_state_relabelled_by_role_mapping",
        ))
        and client.get("path_a_runtime_agent_count") == 0
        and client.get("path_a_runtime_LLM_count") == 0
        and contract.get("path_b_lifecycle_tradeoff", {}).get("formal_search_runtime_enabled") is False
        and contract.get("search_method_semantics", {}).get("formal_search_runtime_enabled") is False,
        "G28_ROLE_EXECUTION_BOUNDARY_MISMATCH",
    )
    return {
        "registration_kind": "local_business_tool_role_registry",
        "mapping": mapping,
        "source_pin": {
            "path": _CONTRACT_MEMBER.as_posix(), "bytes": _CONTRACT_BYTES,
            "sha256": _CONTRACT_SHA256, "mapping_pointer": _MAPPING_POINTER,
            "schema_version": contract["schema_version"], "contract_id": contract["contract_id"],
            "contract_status": contract.get("status"),
        },
        "boundary": {
            **{key: value for key, value in organization.items() if key != "mapping"},
            "path_a_runtime_agent_count": client["path_a_runtime_agent_count"],
            "path_a_runtime_LLM_count": client["path_a_runtime_LLM_count"],
            "formal_search_runtime_enabled": False,
            "current_authority_activation_claimed": False,
            "current_routing_activation_claimed": False,
        },
    }


def role_for_responsibility(responsibility_id: str, *, registry: dict[str, Any]) -> str:
    """Return one exact role; unknown owners and altered mappings are refused."""
    _require(type(registry) is dict, "MAS_BUSINESS_ROLE_REGISTRY_REQUIRED")
    mapping = registry.get("mapping")
    _validate_mapping(mapping)
    _require(type(responsibility_id) is str, "MAS_RESPONSIBILITY_ID_REQUIRED")
    for role, owners in mapping.items():
        if responsibility_id in owners:
            return role
    raise RoleRegistryError("UNKNOWN_MAS_RESPONSIBILITY")


__all__ = ["RoleRegistryError", "load_role_registry", "role_for_responsibility"]
