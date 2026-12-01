"""Read-only unified assessment over the original verified Owner observation.

The caller is the existing Owner bridge, after its source/Store/native checks.
Qualification dependencies describe that read; they confer no authority here.
Frozen predecessor observations remain historical until their exact new scope exists.
"""
from __future__ import annotations

import copy
from decimal import Decimal, ROUND_HALF_EVEN, ROUND_HALF_UP, localcontext

from assessment_bounds_r1 import assessment_bounds as existing
from .owner_metrics import slot_metric
from .catalogue.canonical_identity import validate_catalogue, validate_identity

SCHEMA = "mas-assessment-view/1.0"
OBJECTIVES = {"ENV": "component_gwp_50y_kgco2e", "ECO": "scoped_lcc_without_repair"}
PHASES = {"Construction": "initial_installation", "Replacement": "replacement",
          "Maintenance": "maintenance", "End_of_life": "terminal"}
DISPLAY_UNITS = {"kgCO2eq": "kg CO₂ eq", "kgCO2eq/m2 BE": "kg CO₂ eq/m² BE",
                 "EUR": "€", "EUR/m2 BE": "€/m² BE"}
EFFECTS = dict(existing.NO_EFFECTS)


def slot_display_name(slot_id, source_name):
    # Presentation only: canonical catalogue labels and identities stay unchanged.
    return {"floor_screed": "Foundation Screed",
            "floor_covering": "Foundation Upper Finish",
            "floor_screed_load_distribution": "Floor Screed"}.get(slot_id, source_name)


def display_catalogue(catalogue):
    result = copy.deepcopy(catalogue)
    for slot in result["material_slots"]:
        slot["display_name"] = slot_display_name(slot["slot_id"], slot["display_name"])
    return result


def _public_context(value):
    return {key: copy.deepcopy(item) for key, item in (value or {}).items() if key not in ("mode_id", "mode_session_id")}


def _display_refs(refs):
    # Original references remain verbatim in history; active display locators
    # retain their exact result ID/hash without exposing a retired selector.
    return [{key: copy.deepcopy(ref[key]) for key in ("result_id", "result_sha256", "json_pointer") if key in ref}
            for ref in refs]


def _display(value, domain):
    if value is None:
        return "Unknown"
    number = existing._number(value)
    with localcontext() as context:
        context.prec = max(40, len(number.as_tuple().digits) + abs(number.as_tuple().exponent) + 8)
        rounded = number.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP if domain == "ENV" else ROUND_HALF_EVEN)
    return "0.00" if rounded == 0 else format(rounded, ".2f")


def _amount(value, unit, domain, reasons=()):
    return {"status": "available" if value is not None else "unknown", "value_lexeme": value,
            "display_value": _display(value, domain), "unit": unit,
            "display_unit": DISPLAY_UNITS.get(unit, unit), "reason_codes": list(reasons)}


def _area(instance, qualification):
    area = instance.get("component_reference_area") or {}
    ref = area.get("binding_ref")
    valid = (area.get("basis") == "formal_component_reference_area" and area.get("unit") == "m2" and
        area.get("component_instance_id") == instance.get("instance_id") and
        area.get("snapshot_id") == instance.get("context_binding", {}).get("snapshot_id") and
        existing._known_ref(ref, qualification, "denominator_refs"))
    if not valid:
        return None
    value = existing._number(area.get("value_lexeme"))
    return area if value > 0 else None


def _divide(value, denominator):
    left, right = existing._number(value), existing._number(denominator)
    with localcontext() as context:
        context.prec = max(50, len(left.as_tuple().digits) + len(right.as_tuple().digits) + 20)
        return format(left / right, "f")


def _module_D_items(metric):
    """Module D as the material sources declare it, one row per material (reported, never summed)."""
    d = metric.get('module_D')
    if not isinstance(d, dict):
        return []
    material = (((d.get('source_ref') or {}).get('record_ref') or {}).get('permanent_id')
                or (((d.get('qualified_Use_ref') or {}).get('object_identity') or {}).get('permanent_object_id')))
    if material is None:
        evidence = [((item.get('record_ref') or {}).get('permanent_id')) for item in metric.get('source_evidence') or []]
        material = evidence[0] if len(set(evidence)) == 1 and evidence else None
    value = d.get('source_value_lexeme') or d.get('value_lexeme')
    return [{'material_id': material, 'status': d.get('status'), 'value_lexeme': value,
             'display_value': d.get('display_value'), 'unit': d.get('unit'),
             'declared_reference_flow': copy.deepcopy(d.get('declared_reference_flow')),
             'value_basis': d.get('value_basis'), 'reason': d.get('reason'), 'count': 1}]


def _metric(metric, domain, area=None, *, building=False):
    total_value = metric.get("actual_lexeme") if metric.get("actual_status") == "available" else None
    reasons = list(metric.get("reason_codes") or [])
    unit = "kgCO2eq" if domain == "ENV" else "EUR"
    known_value = None
    if domain == "ENV" and metric.get("source_coverage_partial"):
        known_value, total_value = total_value, None
    total = _amount(total_value, unit, domain, reasons if total_value is None else ())
    intensity_value = _divide(total_value, area["value_lexeme"]) if area and total_value is not None else None
    intensity = _amount(intensity_value, unit + "/m2 BE", domain,
        ["FORMAL_COMPONENT_REFERENCE_AREA_UNAVAILABLE"] if area is None else reasons if total_value is None else ())
    result = {**(total if building else intensity), "total": total, "intensity": intensity,
        "reason_codes": list(dict.fromkeys(reasons + ([] if building or area else ["FORMAL_COMPONENT_REFERENCE_AREA_UNAVAILABLE"]))),
        "result_refs": _display_refs(metric.get("result_refs") or []),
        "context_binding": _public_context(metric.get("context_binding")),
        "reference_area": copy.deepcopy(area), "module_D": copy.deepcopy(metric.get("module_D")),
        "source_evidence": copy.deepcopy(metric.get("source_evidence", [])),
        "module_D_netted": False}
    if domain == "ENV":
        if known_value is not None:
            result['known_subtotal'] = _amount(known_value, unit, domain)
        if 'module_coverage' in metric:
            result['module_coverage'] = copy.deepcopy(metric['module_coverage'])
        if 'module_totals' in metric:
            result['module_totals'] = {module: {**row, 'display_value': _display(row['value_lexeme'], domain) if row.get('value_lexeme') is not None else None}
                                       for module, row in metric['module_totals'].items()}
        reported = metric.get('module_D_reported')
        if reported is None and isinstance(metric.get('module_D'), dict):
            reported = _module_D_items(metric)
        if reported is not None:
            result['module_D_reported'] = copy.deepcopy(reported)
        result["range"] = {"status": "unknown", "color": existing.GREY, "marker": None}
    if domain == "ENV" and metric.get("range_status") == "available" and (building or area):
        divisor = "1" if building else area["value_lexeme"]
        result["range"] = {"status": "available", **{
            key: _divide(metric[key], divisor) for key in ("lower_lexeme", "upper_lexeme", "midpoint_lexeme")},
            "color": metric["color"], "marker": copy.deepcopy(metric["marker"])}
        result["range"].update({name + "_display": _display(result["range"][name + "_lexeme"], domain)
            for name in ("lower", "upper", "midpoint")})
    if domain == "ECO":
        result.update(cost_scope="scoped_lcc_without_repair", study_period_years=50, value_basis="present_value")
    return result


def _aggregate(metrics, domain, *, permitted, reason, context=None):
    known = [row for row in metrics if row.get("actual_status") == "available"]
    complete = bool(metrics) and len(known) == len(metrics) and permitted
    refs = [ref for row in known for ref in row.get("result_refs", [])]
    if len({existing.canonical(ref) for ref in refs}) != len(refs):
        permitted = complete = False
        reason = "DUPLICATED_FORMAL_CONTRIBUTION_REFUSED"
    # The bridge's additive scope owns overlap/service allocation. A missing
    # scope permits neither a complete total nor an invented partial sum.
    subtotal = existing._sum([row["actual_lexeme"] for row in known]) if known and permitted else None
    evidence = {existing.canonical(item): item for row in metrics for item in row.get("source_evidence", [])}
    result = {"actual_status": "available" if complete else "unavailable", "actual_lexeme": subtotal if complete else None,
        "source_evidence": copy.deepcopy(list(evidence.values())),
        "range_status": "unavailable", "result_refs": refs, "context_binding": copy.deepcopy(context),
        "known_subtotal_lexeme": subtotal, "reason_codes": [] if complete else [reason]}
    if domain == "ENV" and complete and all(row.get("range_status") == "available" for row in metrics):
        low, high = [existing._sum([row[name] for row in metrics]) for name in ("lower_lexeme", "upper_lexeme")]
        position = existing._position
        if domain == 'ENV' and all(row.get('reference_set_policy')=='qualified_comparable_reference_set_with_explicit_exclusions' for row in metrics):
            from .environment_reference_ranges import reference_position
            position = reference_position
        result.update(range_status="available", lower_lexeme=low, upper_lexeme=high,
            **position(subtotal, low, high))
    if domain == 'ENV':
        from .result_coverage import combine_module_coverage
        result['module_coverage'] = combine_module_coverage(metrics)
        # Per-module split: the known values of every contribution are summed (a partial
        # contribution adds its known part); the module is available only when all are.
        totals = {}
        for module in ('A1-A3', 'B4', 'C3', 'C4'):
            rows = [(row.get('module_totals') or {}).get(module) for row in known]
            values = [item['value_lexeme'] for item in rows if item and item.get('status') in ('available', 'partial') and item.get('value_lexeme') is not None]
            whole = [item for item in rows if item and item.get('status') == 'available' and item.get('value_lexeme') is not None]
            totals[module] = {'status': 'available' if complete and len(whole) == len(metrics) else 'partial' if values else 'unknown',
                              'included': any(item and item.get('included', True) for item in rows),
                              'value_lexeme': existing._sum(values) if values and permitted else None}
        result['module_totals'] = totals
        # Module D: the declared source values of every contributing material, merged by material.
        reported = {}
        for row in metrics:
            items = row.get('module_D_reported') if row.get('module_D_reported') is not None else _module_D_items(row)
            for item in items:
                key = existing.canonical([item.get('material_id'), item.get('value_lexeme'), item.get('unit'), item.get('status')])
                if key in reported:
                    reported[key]['count'] += item.get('count', 1)
                else:
                    reported[key] = copy.deepcopy(item)
        result['module_D_reported'] = sorted(reported.values(), key=lambda item: str(item.get('material_id')))
        if any(row.get('source_coverage_partial') for row in metrics):
            result['source_coverage_partial'] = True
    return result


def building_env_intensity_sum(instances, *, accepted_instance_count):
    """User-defined sum of owning element intensities, never a pooled-area ratio."""
    metrics, included, excluded = [], [], []
    seen = set()
    for instance in instances:
        uid = instance["instance_id"]
        if uid in seen:
            raise ValueError("DUPLICATED_FORMAL_CONTRIBUTION_REFUSED")
        seen.add(uid)
        env = instance.get("metrics", {}).get("ENV", {})
        intensity = env.get("intensity", {})
        eligible = (env.get("total", {}).get("status") == "available" and
                    intensity.get("status") == "available" and
                    intensity.get("unit") == "kgCO2eq/m2 BE")
        if not eligible:
            excluded.append({"instance_id": uid, "reason_codes": list(dict.fromkeys(
                [*env.get("reason_codes", []), *intensity.get("reason_codes", [])])) or
                ["COMPLETE_ELEMENT_GWP_INTENSITY_UNAVAILABLE"]})
            continue
        metrics.append({"actual_status": "available", "actual_lexeme": intensity["value_lexeme"],
                        "result_refs": env.get("result_refs", [])})
        included.append({"instance_id": uid, "component_id": instance.get("component_id"),
                         "value_lexeme": intensity["value_lexeme"],
                         "reference_area": copy.deepcopy(env.get("reference_area")),
                         "result_refs": copy.deepcopy(env.get("result_refs", []))})
    aggregate = _aggregate(metrics, "ENV", permitted=True,
                           reason="COMPLETE_ELEMENT_GWP_INTENSITY_UNAVAILABLE")
    value = aggregate["known_subtotal_lexeme"]
    complete = value is not None and len(included) == accepted_instance_count
    result = _amount(value, "kgCO2eq/m2 BE", "ENV", aggregate["reason_codes"])
    result.update(schema_version="mas-element-gwp-intensity-sum/1.0",
                  scope_label="Sum of element GWP intensities",
                  coverage_status="complete" if complete else "partial" if value is not None else "unavailable",
                  included_instance_count=len(included), accepted_instance_count=accepted_instance_count,
                  included_instance_ids=[row["instance_id"] for row in included],
                  included_contributions=included, excluded_instances=excluded,
                  result_refs=copy.deepcopy(aggregate["result_refs"]),
                  aggregation_method="sum_of_individual_element_intensities",
                  pooled_reference_area=None)
    return result


def _lifecycle(instance, qualification):
    value = instance.get("qualified_cashflow_result")
    ref = instance.get("cashflow_result_ref")
    meta = {"cost_scope": "scoped_lcc_without_repair", "study_period_years": 50, "value_basis": "present_value", "unit": "EUR", "display_unit": "€"}
    unavailable = {"status": "unknown", "value_lexeme": None, "known_subtotal_lexeme": None,
        "display_value": "Unknown", "unit": "EUR", "display_unit": "€", "reason_codes": ["QUALIFIED_LIFECYCLE_CASHFLOW_VIEW_UNAVAILABLE"]}
    if not value or not existing._known_ref(ref, qualification):
        return {**meta, "status": "unknown", "phases": {name: copy.deepcopy(unavailable) for name in PHASES},
            "categories": [], "fixed_maintenance_base": copy.deepcopy(instance.get("fixed_maintenance_base")), "result_ref": None}
    evidence = copy.deepcopy(value.get("source_evidence", []))
    summary = value["cost_summary"]
    flows = [row for row in value.get("cashflows", []) if row.get("purpose") == "main_lcc"]
    existing._need(len({row["cashflow_id"] for row in flows}) == len(flows), "DUPLICATE_UNIQUE_CASHFLOW_REFUSED")
    phases = {}
    for name, kind in PHASES.items():
        selected = [row for row in flows if row.get("event_kind") == kind]
        events = [row for row in summary["events"] if row["kind"] == kind]
        missing = list(dict.fromkeys(reason for row in events for reason in row["cost"].get("missing_inputs", [])))
        coverage = value.get("phase_coverage", {}).get(name, {})
        if coverage.get("status") == "unavailable":
            missing = list(dict.fromkeys([*missing, *coverage.get("reason_codes", [])]))
        complete = bool(events) and bool(selected) and not missing and all(
            row.get("status") == "calculated" and row.get("present_value") is not None for row in selected) and coverage.get("status") != "unavailable"
        subtotal = existing._sum([row["present_value"] for row in selected if row.get("status") == "calculated" and row.get("present_value") is not None]) if selected else None
        phases[name] = {"source_evidence": copy.deepcopy(evidence), "status": "available" if complete else "partial" if subtotal is not None else "unknown",
            "value_lexeme": subtotal if complete else None, "known_subtotal_lexeme": subtotal,
            "known_subtotal_display": _display(subtotal, "ECO"),
            "display_value": _display(subtotal, "ECO") if complete else "Unknown", "unit": "EUR", "display_unit": "€",
            "cashflow_ids": [row["cashflow_id"] for row in selected],
            "reason_codes": missing or ([] if complete else ["EXPECTED_PHASE_COVERAGE_UNAVAILABLE"])}
    known = existing._sum([row["present_value"] for row in flows if row.get("status") == "calculated" and row.get("present_value") is not None]) if flows else None
    total = summary["total"]
    categories = copy.deepcopy(summary["categories"])
    for category in categories:
        available = (category.get("status") == "calculated" and category.get("present_value") is not None
                     and not category.get("missing_inputs"))
        category["display_status"] = "available" if available else "unknown"
        category["display_value"] = _display(category.get("present_value"), "ECO") if available else "Unknown"
        category["known_subtotal_display"] = _display(category.get("known_present_value_subtotal"), "ECO")
        category["display_unit"] = "€"
        category["source_evidence"] = copy.deepcopy(category.get("source_evidence", evidence))
    complete = (value.get("cost_scope") == meta["cost_scope"] and value.get("study_period_years") == 50 and
        value.get("value_basis") == "present_value" and total.get("status") == "calculated" and not total.get("missing_inputs") and
        {row["category"] for row in categories} == {"initial_installation", "replacement_installation", "maintenance", "scaffolding", "demolition", "disposal"})
    return {**meta, "source_evidence": evidence, "status": "available" if complete else "unknown", "value_lexeme": total.get("present_value") if complete else None,
        "known_subtotal_lexeme": known, "reason_codes": list(total.get("missing_inputs") or []) if not complete else [],
        "phases": phases, "categories": copy.deepcopy(categories),
        "combined_demolition_disposal": copy.deepcopy(summary.get("combined_demolition_disposal")),
        "shared_building_work_packages": copy.deepcopy(value.get("shared_building_work_packages", [])),
        "phase_coverage": copy.deepcopy(value.get("phase_coverage", {})),
        "fixed_maintenance_base": copy.deepcopy(instance.get("fixed_maintenance_base") or value.get("primary_maintenance")),
        "result_ref": copy.deepcopy(ref), "views_are_additive_to_each_other": False}


def project_assessment(*, observation, qualification, catalogue):
    """Pure projection called only with the existing bridge's verified inputs."""
    fixture = observation.get("fixture_only") is True
    existing._need(fixture == (qualification.get("fixture_only") is True), "ASSESSMENT_FIXTURE_BOUNDARY_MISMATCH")
    slots = catalogue["material_slots"]
    validate_catalogue(catalogue)
    scope = observation.get("assessment_scope") or {}
    selected_ref = catalogue["selected_ref"]
    scoped = (scope.get("catalogue_ref") == selected_ref and scope.get("assessment_session_id") and
        scope.get("snapshot_id") and scope.get("project_id") and
        existing._known_ref(scope.get("binding_ref"), qualification, "assessment_scope_refs"))
    result = {"schema_version": SCHEMA, "status": "pending_evidence", "catalogue": display_catalogue(catalogue),
        "workflow_path": observation.get("workflow_path"), "assessment_session_id": scope.get("assessment_session_id"),
        "snapshot_id": scope.get("snapshot_id"), "project_id": scope.get("project_id"),
        "component_instances": [], "groups": [], "building": {"metrics": {}},
        "history": {"status": "preserved", "reason_codes": [], "result_refs": copy.deepcopy(qualification.get("result_refs", []))},
        "actions": {"analyze": {"enabled": False, "reason": "EXACT_REGISTERED_EXECUTION_COMMAND_NOT_BOUND"}},
        "effects": dict(EFFECTS), "Agent_count": 0, "LLM_count": 0,
        "optimization": {"targets": [{"objective_name": name, "direction": "minimize"} for name in OBJECTIVES.values()],
            "formal_search_enabled": False, "LLM_enabled": False, "population": [], "pareto": [], "admission_created": False},
        "BE_definition": "Building Element; formal component reference area",
        "ECO_scope": "scoped_lcc_without_repair", "ENV_scope": "50_year_A1A3_B4_selected_C_excluding_D"}
    if not scoped:
        result["history"]["reason_codes"] = ["EXACT_SELECTED_CATALOGUE_FROZEN_SCOPE_REQUIRED_PREDECESSOR_NOT_RELABELLED"]
        result["history"]["result_refs"] = copy.deepcopy(qualification.get("result_refs", []))
        for domain in OBJECTIVES:
            result["building"]["metrics"][domain] = _metric({}, domain, building=True)
        return result
    by_component = {name: {row["slot_id"] for row in slots if row["main_component_id"] == name} for name in catalogue["main_components"]}
    internal = []
    for instance in observation["component_instances"]:
        existing._need(instance["component_id"] in by_component, "UNREGISTERED_COMPONENT_CLASS")
        context = instance["context_binding"]
        existing._need(context.get("snapshot_id") == scope["snapshot_id"] and context.get("project_id") == scope["project_id"], "ASSESSMENT_EXACT_SNAPSHOT_PROJECT_REQUIRED")
        identity = instance.get("identity_binding") or {}
        existing._need(all(type(identity.get(key)) is str and identity[key] for key in
            ("document_id", "element_unique_id", "element_type_id", "version_id")), "EXACT_NATIVE_COMPONENT_IDENTITY_REQUIRED")
        area = _area(instance, qualification)
        row = {key: copy.deepcopy(instance.get(key)) for key in ("component_id", "instance_id", "group_id", "geometry", "identity_binding")}
        try:
            lifecycle = _lifecycle(instance, qualification)
        except ValueError as error:
            lifecycle = {"status": "unavailable", "reason_codes": [str(error)], "categories": [],
                "phases": {name: {"status": "unknown", "value_lexeme": None, "reason_codes": [str(error)]} for name in PHASES}}
        row.update(display_name=instance.get("display_name"), slots=[], metrics={}, lifecycle_eco=lifecycle,
            constraint_result=copy.deepcopy(instance.get("constraint_result")),
            data_quality_inputs=copy.deepcopy(instance.get("data_quality_inputs")))
        originals = {domain: [] for domain in OBJECTIVES}
        actual_ids = [slot["slot_id"] for slot in instance["slot_results"]]
        existing._need(len(actual_ids) == len(set(actual_ids)) and set(actual_ids) <= by_component[instance["component_id"]], "EXACT_CATALOGUE_SLOT_MEMBERSHIP_REQUIRED")
        for slot in instance["slot_results"]:
            output = {key: copy.deepcopy(slot.get(key)) for key in ("slot_id", "slot_instance_id", "option_identity", "quantity_binding", "thickness_applicability")}
            output["option_identity"] = {key: copy.deepcopy(value) for key, value in (slot.get("option_identity") or {}).items() if key != "mode_id"}
            canonical_identity = {key: (slot.get("option_identity") or {}).get(key) for key in
                ("authority_namespace_id", "permanent_object_id", "database_version")}
            validate_identity(canonical_identity, slot["slot_id"], catalogue)
            output["material_id"] = canonical_identity["permanent_object_id"]
            output["display_name"] = slot_display_name(slot["slot_id"], next(item["display_name"] for item in slots if item["slot_id"] == slot["slot_id"]))
            output["metrics"] = {}
            for domain in OBJECTIVES:
                owner = (slot.get("owner_results") or {}).get(domain) or {}
                event_year = (owner.get("module_scope") or {}).get("event_year") if domain == "ECO" else None
                valid_scope = (owner.get("cost_scope") == "scoped_lcc_without_repair" and owner.get("value_basis") == "present_value" and
                    owner.get("unit") == "EUR" and owner.get("study_period_years") == "50" and
                    owner.get("lifecycle_coverage_status") == "complete_exact_attributed_lifecycle") if domain == "ECO" else (
                    owner.get("unit") == "kgCO2eq" and
                    owner.get("study_period_years") == "50" and owner.get("module_D_netted", False) is False and
                    {"A1-A3", "B4"} <= set(owner.get("module_scope") or []) and bool({"C3", "C4"} & set(owner.get("module_scope") or [])))
                valid_scope = valid_scope and existing._same_project_boundary(owner.get("context_binding"), context) and (
                    owner.get("context_binding", {}).get("snapshot_id") == scope["snapshot_id"])
                metric = slot_metric(slot, domain, context=slot.get("context_binding") or context,
                    qualification=qualification, thickness=existing._thickness(slot)) if valid_scope else existing._unavailable(["CURRENT_OWNER_METRIC_SCOPE_REQUIRED"])
                if owner.get("reason"):
                    metric["reason_codes"] = list(dict.fromkeys([*metric.get("reason_codes", []), owner["reason"]]))
                if owner.get("reason_codes"):
                    metric["reason_codes"] = list(dict.fromkeys([*metric.get("reason_codes", []), *owner["reason_codes"]]))
                originals[domain].append(metric)
                output["metrics"][domain] = _metric(metric, domain, area)
            row["slots"].append(output)
        declared = instance.get("slot_declarations") or []
        closure = (existing._known_ref(instance.get("slot_declaration_ref"), qualification, "slot_declaration_refs") and
            {item["slot_id"] for item in declared} == by_component[instance["component_id"]] and
            len(declared) == len(by_component[instance["component_id"]]) and
            all(item.get("state") in ("used", "explicitly_absent") for item in declared) and
            set(actual_ids) == {item["slot_id"] for item in declared if item["state"] == "used"})
        totals = {}
        if closure:
            from .catalogue.canonical_capture import optional_slots
            absent = set(optional_slots(catalogue, instance["component_id"])) & {
                item["slot_id"] for item in declared if item["state"] == "explicitly_absent"}
            if absent:
                row["not_applicable_slot_ids"] = sorted(absent)
        for domain in OBJECTIVES:
            additive = (instance.get("additive_scope") or {}).get(domain) or {}
            permitted = closure and additive.get("status") == "complete_qualified" and existing._known_ref(additive.get("scope_ref"), qualification, "additive_scope_refs")
            totals[domain] = _aggregate(originals[domain], domain, permitted=permitted, reason="COMPLETE_QUALIFIED_COMPONENT_CONTRIBUTIONS_REQUIRED", context=context)
            if domain == "ECO" and lifecycle.get("result_ref"):
                totals[domain] = {"actual_status": lifecycle["status"], "actual_lexeme": lifecycle.get("value_lexeme"),
                    "known_subtotal_lexeme": lifecycle.get("known_subtotal_lexeme"), "range_status": "unknown",
                    "reason_codes": lifecycle.get("reason_codes", []), "result_refs": [lifecycle["result_ref"]], "context_binding": context}
            row["metrics"][domain] = _metric(totals[domain], domain, area)
            row["metrics"][domain]["dependent_gaps"] = [{"slot_id": item["slot_id"], "reason_codes": item["metrics"][domain]["reason_codes"]}
                for item in row["slots"] if item["metrics"][domain]["total"]["status"] != "available"]
            row["metrics"][domain]["known_subtotal"] = _amount(totals[domain]["known_subtotal_lexeme"], "kgCO2eq" if domain == "ENV" else "EUR", domain)
        internal.append((instance, row, totals, area))
        result["component_instances"].append(row)
    ids = [entry[0]["instance_id"] for entry in internal]
    existing._need(len(ids) == len(set(ids)), "DUPLICATE_COMPONENT_INSTANCE_REFUSED")
    building_scope = scope.get("building_additive_scope") or {}
    permitted = (set(ids) == set(scope.get("required_component_instance_ids", [])) and len(ids) == len(scope.get("required_component_instance_ids", [])) and
        len({entry[0]["context_binding"]["scenario_id"] for entry in internal}) == 1 and
        building_scope.get("status") == "complete_qualified" and existing._known_ref(building_scope.get("scope_ref"), qualification, "additive_scope_refs"))
    for domain in OBJECTIVES:
        aggregate = _aggregate([entry[2][domain] for entry in internal], domain, permitted=permitted, reason="COMPLETE_NONOVERLAPPING_BUILDING_SCOPE_REQUIRED")
        result["building"]["metrics"][domain] = _metric(aggregate, domain, building=True)
        result["building"]["metrics"][domain]["known_subtotal"] = _amount(aggregate["known_subtotal_lexeme"], "kgCO2eq" if domain == "ENV" else "EUR", domain)
    for group_id in dict.fromkeys(entry[0].get("group_id") for entry in internal if entry[0].get("group_id")):
        entries = [entry for entry in internal if entry[0].get("group_id") == group_id]
        kinds = {entry[0]["component_id"] for entry in entries}
        existing._need(len(kinds) == 1, "GROUP_COMPONENT_CATEGORY_MISMATCH")
        group_scope = next((row for row in scope.get("group_scopes", []) if row.get("group_id") == group_id), {})
        group_ok = (set(group_scope.get("required_instance_ids", [])) == {entry[0]["instance_id"] for entry in entries} and
            existing._known_ref(group_scope.get("scope_ref"), qualification, "additive_scope_refs"))
        area = None
        if group_ok and all(entry[3] for entry in entries):
            area = {"basis": "sum_of_nonoverlapping_formal_component_reference_areas", "unit": "m2",
                "value_lexeme": existing._sum([entry[3]["value_lexeme"] for entry in entries]),
                "component_area_refs": [copy.deepcopy(entry[3]["binding_ref"]) for entry in entries]}
        group = {"group_id": group_id, "display_name": group_scope.get("display_name"),
            "component_id": next(iter(kinds)), "metrics": {}, "instance_ids": [entry[0]["instance_id"] for entry in entries]}
        for domain in OBJECTIVES:
            total = _aggregate([entry[2][domain] for entry in entries], domain, permitted=group_ok, reason="QUALIFIED_NONOVERLAPPING_GROUP_SCOPE_REQUIRED")
            group["metrics"][domain] = _metric(total, domain, area)
        result["groups"].append(group)
    result["optimization"].update(status="read_only_interface_solver_disabled", objective_inputs=[{
        "component_instance_id": instance["instance_id"], "context_binding": _public_context(instance["context_binding"]),
        "objectives": {domain: {"objective_name": OBJECTIVES[domain], "value_lexeme": totals[domain]["actual_lexeme"],
            "unit": "kgCO2eq" if domain == "ENV" else "EUR", "result_refs": _display_refs(totals[domain]["result_refs"])} for domain in OBJECTIVES},
        "formal_admission": False} for instance, _, totals, _ in internal if
            all(totals[domain]["actual_status"] == "available" for domain in OBJECTIVES)])
    result["status"] = "available" if internal and all(result["building"]["metrics"][domain]["status"] == "available" for domain in OBJECTIVES) else "partial"
    return result
