"""One region/cohort calendar shared by ENV and ECO, never an Agent scheduler.

The original Owner supplies disjoint physical atoms and selected construction
rules. Distinct labels alone do not prove disjointness or a dependency. This
module has no I/O, source resolver, Store, price selection or qualification.
"""
from __future__ import annotations

import copy
from dataclasses import dataclass
from fractions import Fraction

from .contracts import digest, fact, lexeme, need, number, references, sha, text, VERSION


@dataclass(frozen=True)
class RegionAtom:
    atom_id: str
    slot_instance_id: str
    quantity: dict


@dataclass(frozen=True)
class RegionPartition:
    partition_id: str
    object_id: str
    atoms: tuple[RegionAtom, ...]
    disjointness_refs: tuple[dict, ...]


@dataclass(frozen=True)
class Cohort:
    cohort_id: str
    slot_instance_id: str
    material_version: str
    installation_year: str
    region_atom_ids: tuple[str, ...]
    service_life: dict
    source_refs: tuple[dict, ...]
    baseline_future_events: tuple[dict, ...]


def _life(life, horizon):
    need(type(life) is dict, "EXPLICIT_SERVICE_LIFE_REQUIRED")
    references(life.get("source_refs"))
    references(life.get("use_refs"))
    text(life.get("profile_id"), "SERVICE_LIFE_PROFILE_REQUIRED")
    kind = life.get("kind")
    if kind == "exact_years":
        return number(life.get("years_lexeme"), "EXACT_POSITIVE_SERVICE_LIFE_REQUIRED", positive=True), None
    if kind == "lower_bound_inclusive_years":
        lower = number(life.get("minimum_years_lexeme"), "EXACT_SERVICE_LIFE_LOWER_BOUND_REQUIRED", positive=True)
        return None, None if lower >= horizon else "LOWER_BOUND_BELOW_STUDY_PERIOD_SCHEDULE_UNDETERMINED"
    need(kind in {"unknown", "conditional"}, "SERVICE_LIFE_KIND_NOT_SUPPORTED")
    return None, "SERVICE_LIFE_CONDITION_NOT_RESOLVED" if kind == "conditional" else "SERVICE_LIFE_UNKNOWN"


def _replacement(spec, horizon):
    need(type(spec) is dict, "EXPLICIT_NEW_MATERIAL_COHORT_SPEC_REQUIRED")
    text(spec.get("material_version"))
    references(spec.get("source_refs"))
    _life(spec.get("service_life"), horizon)
    return copy.deepcopy(spec)


def affected_quantity(partition, atom_ids):
    """Q13/T04: sum a qualified disjoint atom union; no min/max heuristic."""
    need(isinstance(partition, RegionPartition) and type(partition.atoms) is tuple,
         "EXPLICIT_REGION_PARTITION_REQUIRED")
    references(partition.disjointness_refs, "ACTUAL_PHYSICAL_DISJOINTNESS_EVIDENCE_REQUIRED")
    selected = set(atom_ids)
    need(selected, "EXPLICIT_AFFECTED_REGION_REQUIRED")
    atoms = {atom.atom_id: atom for atom in partition.atoms}
    need(len(atoms) == len(partition.atoms) and selected <= set(atoms), "AFFECTED_REGION_OUTSIDE_EXACT_PARTITION")
    units = {fact(atoms[key].quantity)["unit"] for key in selected}
    need(len(units) == 1, "REGION_UNION_QUANTITY_UNIT_MISMATCH")
    total = sum((number(atoms[key].quantity.get("value_lexeme")) for key in sorted(selected)), Fraction(0))
    return {"region_atom_ids": sorted(selected), "value_lexeme": lexeme(total), "unit": next(iter(units)),
            "partition_id": partition.partition_id, "partition_sha256": digest(partition),
            "conversion_performed": False}


def build_shared_event_plan(*, context, partition, cohorts, rules, causes, max_events):
    """Pure versioned event expansion. Unknown schedules stay unknown.

    A cause's actions explicitly name target atoms and direct/destroyed/reinstall/
    retained disposition. A selected rule adds actions only for a matched,
    source-bound construction/access predicate. Prices never create events.
    """
    need(type(context) is dict and context.get("mode_id") == "material_mode", "EXACT_MATERIAL_MODE_CONTEXT_REQUIRED")
    for key in ("context_id", "snapshot_id", "object_id", "event_rule_version", "mode_session_id"):
        text(context.get(key))
    sha(context.get("frozen_snapshot_sha256"), "EXACT_IMMUTABLE_SNAPSHOT_HASH_REQUIRED")
    need(context.get("workflow_path") in {"path_a", "path_b"}, "EXPLICIT_WORKFLOW_PATH_REQUIRED")
    need(context.get("formal_search_runtime_enabled") is False, "FORMAL_SCIENTIFIC_SOLVER_MUST_REMAIN_OFF")
    references(context.get("source_refs"))
    need(type(context.get("study_period_years")) is int and context["study_period_years"] == 50,
         "EXPLICIT_50_YEAR_CONTEXT_REQUIRED")
    need(type(max_events) is int and max_events > 0, "SHARED_RESOURCE_EVENT_BUDGET_REQUIRED")
    horizon = Fraction(50)
    need(partition.object_id == context["object_id"], "REGION_PARTITION_OBJECT_MISMATCH")
    need(isinstance(partition, RegionPartition) and partition.atoms, "EXPLICIT_REGION_PARTITION_REQUIRED")
    for atom in partition.atoms:
        need(isinstance(atom, RegionAtom), "EXPLICIT_PHYSICAL_REGION_ATOM_REQUIRED")
        text(atom.atom_id)
        text(atom.slot_instance_id)
        affected_quantity(partition, [atom.atom_id])
    atoms = {atom.atom_id: atom for atom in partition.atoms}
    state, gaps, initial = {}, [], []
    need(type(cohorts) is tuple and bool(cohorts), "EXPLICIT_INITIAL_COHORTS_REQUIRED")
    need(len({item.cohort_id for item in cohorts}) == len(cohorts), "DUPLICATE_COHORT_ID")
    for cohort in cohorts:
        need(isinstance(cohort, Cohort), "EXPLICIT_COHORT_REQUIRED")
        references(cohort.source_refs)
        need(type(cohort.baseline_future_events) is tuple, "EXPLICIT_BASELINE_FUTURE_EVENT_REFS_REQUIRED")
        for future in cohort.baseline_future_events:
            text(future.get("event_id"))
            number(future.get("year_lexeme"), positive=True)
            references(future.get("source_refs"))
        installed = number(cohort.installation_year, signed=True)
        need(installed <= 0, "INITIAL_IN_PLACE_COHORT_CANNOT_BE_INSTALLED_IN_FUTURE")
        life, reason = _life(cohort.service_life, horizon - installed)
        first_due = installed + life if life else None
        if first_due is not None and first_due <= 0:
            first_due = None
            reason = "INITIAL_COHORT_AT_OR_BEYOND_RSL_NO_FUTURE_DATE_GUESSED"
        need(cohort.region_atom_ids and len(set(cohort.region_atom_ids)) == len(cohort.region_atom_ids), "EXACT_COHORT_REGION_SET_REQUIRED")
        for atom_id in cohort.region_atom_ids:
            need(atom_id in atoms and atoms[atom_id].slot_instance_id == cohort.slot_instance_id,
                 "COHORT_REGION_SLOT_MISMATCH")
            key = (cohort.slot_instance_id, atom_id)
            need(key not in state, "OVERLAPPING_INITIAL_COHORT_REGIONS")
            state[key] = {"cohort_id": cohort.cohort_id, "installation_year": installed,
                "material_version": cohort.material_version, "service_life": copy.deepcopy(cohort.service_life),
                "source_refs": cohort.source_refs, "due": first_due,
                "baseline_future_events": cohort.baseline_future_events}
            initial.append({"slot_instance_id": cohort.slot_instance_id, "region_atom_id": atom_id,
                "cohort_id": cohort.cohort_id, "material_version": cohort.material_version,
                "installation_year_lexeme": lexeme(installed), "source_refs": list(cohort.source_refs),
                "service_life": copy.deepcopy(cohort.service_life), "quantity": copy.deepcopy(atoms[atom_id].quantity)})
            if reason:
                gaps.append({"slot_instance_id": cohort.slot_instance_id, "atom_id": atom_id, "reason": reason})
    need(set(key[1] for key in state) == set(atoms), "COHORT_PARTITION_COVERAGE_INCOMPLETE")
    need(type(rules) is tuple and type(causes) is tuple, "EXPLICIT_RULE_AND_CAUSE_SETS_REQUIRED")
    rule_map = {rule["rule_id"]: rule for rule in rules}
    need(len(rule_map) == len(rules), "DUPLICATE_RULE_ID")
    for rule in rules:
        need(rule.get("version") == context["event_rule_version"], "DEPENDENCY_RULE_VERSION_MISMATCH")
        text(rule.get("trigger_slot_instance_id"))
        references(rule.get("source_refs"))
        need(type(rule.get("trigger_region_atom_ids")) is list and bool(rule["trigger_region_atom_ids"]),
             "EXPLICIT_RULE_TRIGGER_REGION_REQUIRED")
        need(all(atom in atoms and atoms[atom].slot_instance_id == rule["trigger_slot_instance_id"]
                 for atom in rule["trigger_region_atom_ids"]), "DEPENDENCY_RULE_TRIGGER_REGION_MISMATCH")
    explicit = {}
    for cause in causes:
        text(cause.get("cause_id"))
        references(cause.get("source_refs"))
        year = number(cause.get("year_lexeme"), positive=True)
        need(year < horizon, "TERMINAL_YEAR_IS_NOT_NEW_INSTALLATION")
        explicit.setdefault(year, []).append(cause)
    need(len({cause["cause_id"] for cause in causes}) == len(causes), "DUPLICATE_CAUSE_ID")
    events = []
    while True:
        due = [row["due"] for row in state.values() if row["due"] is not None and row["due"] < horizon]
        years = due + list(explicit)
        if not years:
            break
        year = min(years)
        need(len(events) < max_events, "SHARED_EVENT_EXPANSION_BUDGET_EXCEEDED")
        actions = []
        for (slot, atom_id), row in state.items():
            if row["due"] == year:
                actions.append({"slot_instance_id": slot, "region_atom_ids": [atom_id], "disposition": "direct",
                    "cause_id": "own_rsl:" + row["cohort_id"] + ":" + lexeme(year),
                    "replacement": {"material_version": row["material_version"],
                        "service_life": row["service_life"], "source_refs": row["source_refs"]},
                    "source_refs": row["source_refs"]})
        cause_queue = []
        for action in actions:
            cause_queue.append({"cause_id": action["cause_id"],
                "trigger_slot_instance_id": action["slot_instance_id"],
                "trigger_region_atom_ids": action["region_atom_ids"],
                "rule_ids": [rule["rule_id"] for rule in rules
                             if rule["trigger_slot_instance_id"] == action["slot_instance_id"]]})
        for cause in explicit.pop(year, []):
            need(type(cause.get("actions")) is list, "EXPLICIT_DIRECT_ACTIONS_REQUIRED")
            actions.extend({**action, "cause_id": cause["cause_id"]} for action in cause["actions"])
            need(type(cause.get("rule_ids")) is list, "EXPLICIT_SELECTED_RULE_IDS_REQUIRED")
            cause_queue.append(cause)
        applied_rules = set()
        while cause_queue:
            cause = cause_queue.pop(0)
            for rule_id in cause["rule_ids"]:
                need(rule_id in rule_map, "SELECTED_DEPENDENCY_RULE_NOT_BOUND")
                rule = rule_map[rule_id]
                need(rule.get("version") == context["event_rule_version"], "DEPENDENCY_RULE_VERSION_MISMATCH")
                references(rule.get("source_refs"))
                need(rule.get("trigger_slot_instance_id") == cause.get("trigger_slot_instance_id"), "DEPENDENCY_RULE_DIRECTION_MISMATCH")
                trigger_region = cause.get("trigger_region_atom_ids")
                need(type(trigger_region) is list and trigger_region, "EXPLICIT_CAUSE_TRIGGER_REGION_REQUIRED")
                if not set(trigger_region) & set(rule["trigger_region_atom_ids"]):
                    continue
                application = (rule_id, cause["cause_id"])
                if application in applied_rules:
                    continue
                applied_rules.add(application)
                predicate = rule.get("predicate_state")
                if predicate == "not_applicable":
                    continue
                if predicate != "matched":
                    gaps.append({"rule_id": rule_id, "cause_id": cause["cause_id"], "reason": "CONSTRUCTION_ACCESS_REGION_RULE_UNRESOLVED"})
                    continue
                references(rule.get("construction_refs"))
                references(rule.get("access_refs"))
                need(type(rule.get("actions")) is list, "EXPLICIT_RULE_AFFECTED_ACTIONS_REQUIRED")
                for action in rule["actions"]:
                    actions.append({**action, "cause_id": cause["cause_id"], "rule_id": rule_id})
                    if action.get("disposition") in {"direct", "destroyed"}:
                        cause_queue.append({"cause_id": cause["cause_id"],
                            "trigger_slot_instance_id": action.get("slot_instance_id"),
                            "trigger_region_atom_ids": action.get("region_atom_ids"),
                            "rule_ids": [row["rule_id"] for row in rules
                                         if row["trigger_slot_instance_id"] == action.get("slot_instance_id")]})
        merged = {}
        for action in actions:
            disposition = action.get("disposition")
            need(disposition in {"direct", "destroyed", "reinstall", "retained"}, "EXPLICIT_PHYSICAL_DISPOSITION_REQUIRED")
            references(action.get("source_refs"))
            slot = text(action.get("slot_instance_id"))
            region = action.get("region_atom_ids")
            need(type(region) in (list, tuple) and bool(region), "EXPLICIT_ACTION_REGION_REQUIRED")
            for atom_id in set(region):
                key = (slot, atom_id)
                need(key in state, "ACTION_REGION_OUTSIDE_EXACT_COHORT")
                replacing = disposition in {"direct", "destroyed"}
                spec = _replacement(action.get("replacement"), horizon) if replacing else None
                identity = ("new_installation" if replacing else disposition, digest(spec))
                if key in merged:
                    need(merged[key]["identity"] == identity, "CONFLICTING_SAME_YEAR_PHYSICAL_DISPOSITIONS")
                    merged[key]["cause_ids"].add(action["cause_id"])
                    merged[key]["dispositions"].add(disposition)
                    merged[key]["action_refs"].extend(action["source_refs"])
                    if action.get("rule_id"):
                        merged[key]["rule_ids"].add(action["rule_id"])
                else:
                    merged[key] = {"identity": identity, "replacement": spec,
                        "cause_ids": {action["cause_id"]}, "dispositions": {disposition},
                        "rule_ids": {action["rule_id"]} if action.get("rule_id") else set(),
                        "action_refs": list(action["source_refs"])}
        transitions = []
        for (slot, atom_id), action in sorted(merged.items()):
            row = state[(slot, atom_id)]
            replacing = action["identity"][0] == "new_installation"
            before = row["cohort_id"]
            before_record = {"cohort_id": before, "material_version": row["material_version"],
                "installation_year_lexeme": lexeme(row["installation_year"]),
                "service_life": copy.deepcopy(row["service_life"]), "source_refs": list(row["source_refs"])}
            displaced = []
            if replacing:
                spec = action["replacement"]
                next_life, reason = _life(spec["service_life"], horizon - year)
                displaced = [{"original_future_event": copy.deepcopy(ref), "slot_instance_id": slot,
                    "region_atom_id": atom_id, "affected_quantity": copy.deepcopy(atoms[atom_id].quantity)}
                    for ref in row["baseline_future_events"] if number(ref["year_lexeme"]) > year]
                new_id = "cohort:" + digest({"context": digest(context), "slot": slot, "atom": atom_id,
                    "year": lexeme(year), "replacement": spec, "causes": sorted(action["cause_ids"])})
                remaining_baseline = tuple(ref for ref in row["baseline_future_events"] if number(ref["year_lexeme"]) > year)
                # Natural same-material due events retain their compatible future
                # baseline references. Destructive coupling displaces them.
                previous_spec = {"material_version": row["material_version"], "service_life": row["service_life"],
                                 "source_refs": row["source_refs"]}
                natural_only = row["due"] == year and digest(spec) == digest(previous_spec)
                row.update(cohort_id=new_id, installation_year=year, material_version=spec["material_version"],
                    service_life=spec["service_life"], source_refs=spec["source_refs"],
                    due=year + next_life if next_life else None,
                    baseline_future_events=remaining_baseline if natural_only else ())
                if natural_only:
                    displaced = []
                if reason:
                    gaps.append({"slot_instance_id": slot, "atom_id": atom_id, "reason": reason})
            transitions.append({"slot_instance_id": slot, "region_atom_id": atom_id,
                "cause_ids": sorted(action["cause_ids"]), "dispositions": sorted(action["dispositions"]),
                "rule_ids": sorted(action["rule_ids"]), "action_refs": action["action_refs"],
                "retired_cohort_id": before if replacing else None, "in_place_cohort_id": row["cohort_id"],
                "before_cohort": before_record,
                "after_cohort": {"cohort_id": row["cohort_id"], "material_version": row["material_version"],
                    "installation_year_lexeme": lexeme(row["installation_year"]),
                    "service_life": copy.deepcopy(row["service_life"]), "source_refs": list(row["source_refs"])},
                "new_A1A3_required": replacing, "age_reset": replacing,
                "installation_year_lexeme": lexeme(row["installation_year"]),
                "displaced_future_event_refs": displaced, "quantity": copy.deepcopy(atoms[atom_id].quantity)})
        identity = {"context_sha256": digest(context), "year_lexeme": lexeme(year), "transitions": transitions}
        events.append({"event_id": "physical-event:" + digest(identity), **identity,
                       "purpose": "in_service_replacement_or_reinstall",
                       "disposition_sets": {kind: [{"slot_instance_id": row["slot_instance_id"],
                           "region_atom_id": row["region_atom_id"]} for row in transitions if kind in row["dispositions"]]
                           for kind in ("direct", "destroyed", "reinstall", "retained")}})
    terminal = [{"slot_instance_id": slot, "region_atom_id": atom, "cohort_id": row["cohort_id"],
        "installation_year_lexeme": lexeme(row["installation_year"]), "material_version": row["material_version"],
        "source_refs": list(row["source_refs"]), "service_life": copy.deepcopy(row["service_life"]),
        "quantity": copy.deepcopy(atoms[atom].quantity), "purpose": "end_of_study_retirement", "new_A1A3_required": False}
        for (slot, atom), row in sorted(state.items())]
    plan = {"schema_version": "mas-region-cohort-event-plan/1.0", "formula_version": VERSION,
        "context": copy.deepcopy(context), "context_sha256": digest(context), "partition_sha256": digest(partition),
        "input_sha256": digest({"partition": partition, "cohorts": cohorts, "rules": rules, "causes": causes}),
        "input_source_refs": [ref for ref in context["source_refs"]]
            + [ref for cohort in cohorts for ref in cohort.source_refs]
            + [ref for rule in rules for ref in rule["source_refs"]]
            + [ref for cause in causes for ref in cause["source_refs"]],
        "initial": initial, "events": events,
        "terminal": {"year": 50, "purpose": "end_of_study_retirement", "cohorts": terminal},
        "calendar_status": "partial" if gaps else "complete", "unavailable": gaps,
        "shared_consumers": ["ENV", "ECO"], "generated_by": "MAS_non_Agent_replacement_schedule",
        "scientific_ready": False, "owning_acceptance_created": False}
    return {**copy.deepcopy(plan), "event_set_sha256": digest(plan)}


def verify_event_plan(plan):
    need(type(plan) is dict and plan.get("schema_version") == "mas-region-cohort-event-plan/1.0", "VERSIONED_EVENT_PLAN_REQUIRED")
    sha(plan.get("event_set_sha256"))
    need(plan["event_set_sha256"] == digest({key: value for key, value in plan.items() if key != "event_set_sha256"}),
         "SHARED_EVENT_PLAN_BYTES_CHANGED")
    return plan
