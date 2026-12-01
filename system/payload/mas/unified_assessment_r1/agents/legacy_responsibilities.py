"""Exact2.0 recovery and immutable producer evidence; never active registration."""
from types import MappingProxyType
from .roles import RoleSpec

REGISTRY = MappingProxyType({spec.role_id: spec for spec in (
    RoleSpec("project_bim_context", ("project_context_agent", "bim_agent", "site_climate_agent"), "context_and_source_evidence"),
    RoleSpec("material_component_binding", ("material_epd_mapping_agent",), "reviewed_bindings_not_objectives"),
    RoleSpec("environmental_assessment", ("environmental_performance_screening_agent",), "owner_environmental_result_refs"),
    RoleSpec("economic_assessment", ("economic_performance_screening_agent",), "owner_economic_result_refs"),
    RoleSpec("social_assessment", ("social_performance_screening_agent",), "non_aggregated_diagnostics_not_constraints"),
    RoleSpec("constraint_evidence_quality", ("constraint_agent", "data_quality_uncertainty_agent"), "separate_constraint_and_quality_evidence"),
    RoleSpec("optimisation", ("optimization_agent",), "composition_only_formal_solver_disabled"),
    RoleSpec("explanation", ("mcdm_explanation_agent",), "read_only_upstream_refs_no_ranking_or_selection"),
)})
