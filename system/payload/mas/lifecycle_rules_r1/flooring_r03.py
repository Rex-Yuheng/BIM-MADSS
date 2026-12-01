"""Explicit Flooring coverage over the unchanged shared event calendar.

These pure types carry original Owner-qualified input references; they do not
authenticate them. The current original Owner must verify those inputs before
scientific use. No slot alias, price, lifetime, rule or qualification is guessed.
"""
from __future__ import annotations

import copy
from dataclasses import dataclass

from .contracts import InputUnavailable, digest, need, number, references, text, value_data
from .events import Cohort, RegionPartition, build_shared_event_plan

VERSION = "mas-flooring-r03-event-input/1.0-r6"
CANONICAL_SLOT = "foundation_flooring"
R03_RULE_REF = {
    "path": "docs/framework/slot_semantic_migrations/flooring_20261015_r1/FLOORING_R03_RULE_SUCCESSOR_R1.json",
    "bytes": 1998,
    "sha256": "5e6f6320260d9fc52b7d89f469334c73c863101e61dbee9152a9198c8e457273",
}


@dataclass(frozen=True)
class FlooringPart:
    covered_functions: tuple[str, ...]
    material_identity: tuple[str, str, str]
    database_version: str
    use_id: str
    qualification_refs: tuple[dict, ...]
    use_refs: tuple[dict, ...]
    cohort: Cohort
    bbsr_binding_ref: dict | None = None


@dataclass(frozen=True)
class FlooringCoverage:
    coverage_kind: str
    product_boundary: str
    parts: tuple[FlooringPart, ...]
    coverage_refs: tuple[dict, ...]
    canonical_slot: str = CANONICAL_SLOT


def _checked_coverage(coverage):
    need(type(coverage) is FlooringCoverage and coverage.canonical_slot == CANONICAL_SLOT,
         "FLOORING_ACTUAL_COVERAGE_UNAVAILABLE_NO_WPR_ALIAS")
    expected = {"estrich_only": {"estrich"}, "belag_only": {"belag"}, "both": {"estrich", "belag"}}
    need(coverage.coverage_kind in expected and type(coverage.parts) is tuple and coverage.parts,
         "FLOORING_ACTUAL_FUNCTION_COVERAGE_REQUIRED")
    references(coverage.coverage_refs, "FLOORING_ORIGINAL_COVERAGE_REFS_REQUIRED")
    need(coverage.product_boundary in {"separate_layers", "inseparable_whole"},
         "FLOORING_ACTUAL_PRODUCT_BOUNDARY_REQUIRED")
    functions = set()
    for part in coverage.parts:
        need(type(part) is FlooringPart and type(part.covered_functions) is tuple and part.covered_functions
             and len(set(part.covered_functions)) == len(part.covered_functions)
             and set(part.covered_functions) <= {"estrich", "belag"}, "FLOORING_EXACT_PART_FUNCTION_REQUIRED")
        functions.update(part.covered_functions)
        need(type(part.material_identity) is tuple and len(part.material_identity) == 3,
             "FLOORING_ORIGINAL_MATERIAL_IDENTITY_REQUIRED")
        for value in (*part.material_identity, part.database_version, part.use_id):
            text(value, "FLOORING_ORIGINAL_MATERIAL_VERSION_AND_USE_REQUIRED")
        references(part.qualification_refs, "FLOORING_QUALIFIED_ORIGINAL_INPUT_REFS_REQUIRED")
        references(part.use_refs, "FLOORING_ACTUAL_QUALIFIED_USE_REFS_REQUIRED")
        need(type(part.cohort) is Cohort, "FLOORING_ORIGINAL_PHYSICAL_COHORT_REQUIRED")
        if part.bbsr_binding_ref is not None:
            references((part.bbsr_binding_ref,), "FLOORING_ORIGINAL_BBSR_USE_BINDING_REQUIRED")
        if coverage.product_boundary == "separate_layers":
            need(len(part.covered_functions) == 1, "FLOORING_WHOLE_PRODUCT_CANNOT_BE_SPLIT_BY_LABEL")
    need(functions == expected[coverage.coverage_kind], "FLOORING_DECLARED_AND_ACTUAL_COVERAGE_MISMATCH")
    if coverage.product_boundary == "inseparable_whole":
        need(coverage.coverage_kind == "both" and len(coverage.parts) == 1
             and set(coverage.parts[0].covered_functions) == {"estrich", "belag"},
             "FLOORING_INSEPARABLE_PRODUCT_REQUIRES_ONE_WHOLE_COHORT")
    return coverage


def _bbsr_no_intermediate_scope(part):
    """A source-bound predicate only; never a second schedule generator."""
    if part.bbsr_binding_ref is None or number(part.cohort.installation_year, signed=True) != 0:
        return False
    life = part.cohort.service_life
    need(type(life) is dict, "EXPLICIT_SERVICE_LIFE_REQUIRED")
    if life.get("kind") == "lower_bound_inclusive_years":
        return number(life.get("minimum_years_lexeme"), positive=True) >= 50
    if life.get("kind") == "exact_years":
        return number(life.get("years_lexeme"), positive=True) >= 50
    return False


def build_flooring_event_plan(*, context, partition, coverage, rules=(), causes=(), max_events, rule_ref):
    """Carry exact actual Flooring inputs into the original single calendar.

Separate layers retain separate cohort clocks. No rule is synthesized from a
slot or a short Belag lifetime. A real explicit external cause still needs its
actual selected construction rule; the >=50 assumption is not damage immunity.
"""
    try:
        need(rule_ref == R03_RULE_REF, "EXACT_ROOT_FLOORING_R03_RULE_REF_REQUIRED")
        coverage = _checked_coverage(coverage)
        need(type(partition) is RegionPartition, "FLOORING_ACTUAL_PHYSICAL_PARTITION_REQUIRED")
        need(type(rules) is tuple and type(causes) is tuple, "EXPLICIT_RULE_AND_CAUSE_SETS_REQUIRED")
        cohorts = tuple(part.cohort for part in coverage.parts)
        no_intermediate_scope = all(_bbsr_no_intermediate_scope(part) for part in coverage.parts)
        # No event can trigger these hypothetical rules within this actual
        # source-bound >=50 scope. Do not demand construction/access inputs for
        # an event that is not in the calendar. Real explicit causes are kept.
        omit_hypothetical = no_intermediate_scope and not causes
        selected_rules = () if omit_hypothetical else rules
        plan = build_shared_event_plan(context=context, partition=partition, cohorts=cohorts,
            rules=selected_rules, causes=causes, max_events=max_events)
        complete = plan["calendar_status"] == "complete"
        if omit_hypothetical:
            need(complete and not plan["events"], "FLOORING_BOUND_AND_SHARED_CALENDAR_DISAGREE")
        requirement = ("not_required_for_no_applicable_intermediate_event" if complete and not plan["events"] else
                       "only_for_actual_selected_coupled_actions" if complete else "undetermined_from_typed_input_gaps")
        return {"schema_version": VERSION, "status": "mechanism_prepared" if complete else "partial_unavailable",
            "canonical_slot": CANONICAL_SLOT, "coverage_kind": coverage.coverage_kind,
            "product_boundary": coverage.product_boundary, "coverage": value_data(coverage),
            "plan": plan, "event_set_sha256": plan["event_set_sha256"],
            "actual_no_intermediate_scope": complete and not plan["events"],
            "source_bound_50y_simplification_applied": omit_hypothetical,
            "hypothetical_rules_expanded": not omit_hypothetical,
            "collateral_evidence_requirement": requirement,
            "whole_slot_candidate_set_shortcut_applied": False,
            "whole_slot_shortcut_requires_separately_qualified_immutable_candidate_set": True,
            "initial_installation_scope": "separate", "year50_terminal_scope": "separate",
            "input_sha256": digest({"context": context, "partition": partition, "coverage": coverage,
                "rules": selected_rules, "causes": causes, "rule_ref": rule_ref}),
            "rule_ref": copy.deepcopy(rule_ref), "schedule_implementation": "lifecycle_rules_r1.events.build_shared_event_plan",
            "second_schedule_created": False, "input_qualification_authenticated_by_this_pure_function": False,
            "scientific_ready": False, "owning_acceptance_created": False, "current_activation": False,
            "Store_written": False, "formal_search_runtime_enabled": False}
    except (InputUnavailable, ValueError, KeyError, TypeError, AttributeError) as error:
        return {"schema_version": VERSION, "status": "unavailable", "canonical_slot": CANONICAL_SLOT,
            "reason": getattr(error, "code", str(error)), "value": None, "plan": None,
            "actual_no_intermediate_scope": None, "source_bound_50y_simplification_applied": False,
            "scientific_ready": False, "owning_acceptance_created": False, "current_activation": False,
            "Store_written": False, "formal_search_runtime_enabled": False}
