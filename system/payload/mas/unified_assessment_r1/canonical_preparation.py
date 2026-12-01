"""Prepare canonical pool facts and actual native quantities for original science.

No raw Source file reader, admission decision, Store or numerical ENV formula lives
here. The serial Owner supplies the selected canonical collection and original kernel.
"""
from __future__ import annotations

import copy
from decimal import Decimal, InvalidOperation
import math
import re

from .canonical_env_evaluator import canonical, digest, pending_terminal_scenarios, seal
from .catalogue.canonical_capture import required_slots, validate_selected_membership
from .catalogue.canonical_identity import validate_active_payload
from .numeric_comparison import quantities_agree

SERVICE_LIFE_PREPARATION_VERSION = "mas-source-life-to-shared-schedule/1.3"
NATIVE_ENV_PREPARATION_VERSION = "mas-native-source-env-facts/1.9"
ECO_DEPENDENCY_SEMANTICS = "mas-eco-frozen-scaffold-dependencies/1.0"
ECO_ATTRIBUTION_VERSION = 'mas-eco-slot-installation-component-own-project-shared/1.1'
GLAZING_QUOTE_AREA_BAND = 'Source_glazing_pane_area_band_m2'
IGU_DECLARATION_REQUIRED = 'EXACT_IGU_SOURCE_REQUIRES_NATIVE_GLAZING_ASSEMBLY_DECLARATION'


def need(ok, code):
    if not ok:
        raise ValueError(code)


def number(value):
    try:
        result = Decimal(str(value))
    except InvalidOperation as error:
        raise ValueError("SOURCE_NUMERIC_LEXEME_REQUIRED") from error
    need(result.is_finite(), "FINITE_SOURCE_NUMBER_REQUIRED")
    return result


def field(rows, label):
    matches = [row for row in rows if row.get("label") == label]
    need(len(matches) == 1, "UNIQUE_QUALIFIED_SOURCE_FIELD_REQUIRED:" + label)
    return matches[0]


def source_ref(binding, pointer="/data"):
    ref = binding["imported_record_ref"]
    return {"schema_version": "mas-canonical-pool-source-reference/1.0", "record_ref": copy.deepcopy(ref),
            "source_profile_id": binding["source_profile_id"], "field_pointer": pointer}


def capture_scope(packet, selected, catalogue, *, require_bindings=True):
    need(packet.get("schema_version") == "mas-canonical-component-native-capture/1.0" and
         packet.get("status") == "OBSERVED_NOT_ADMITTED", "CANONICAL_NATIVE_CAPTURE_SCHEMA_REQUIRED")
    need(packet.get("catalogue_ref") == catalogue["selected_ref"] and
         ("catalogue_ref" not in selected or selected["catalogue_ref"] == catalogue["selected_ref"]),
         "CAPTURE_SELECTED_CATALOGUE_MISMATCH")
    submitted = packet.get("assessment_scope") or {}
    validate_active_payload(submitted)
    need(not {"mode_id", "mode_session_id", "regional_factor", "regional_multiplier", "regional_coefficient"}.intersection(packet),
         "REMOVED_MODE_OR_REGIONAL_INPUT")
    need(all(submitted.get(key) == selected.get(key) and type(selected.get(key)) is str and selected[key]
             for key in ("project_id", "assessment_session_id")), "CAPTURE_SELECTED_PROJECT_SESSION_MISMATCH")
    observation = packet["observation"]
    semantic = copy.deepcopy(observation)
    semantic.pop("observed_at_utc", None)
    sha = digest(semantic)
    need(packet["snapshot_identity"] == {"snapshot_id": "canonical-component-observation-sha256:" + sha,
         "semantic_observation_sha256": sha, "full_model_snapshot": False} and
         packet.get("request_id") == "canonical-capture-" + sha, "NATIVE_CAPTURE_SEMANTIC_HASH_MISMATCH")
    before, after = observation["state_before"], observation["state_after"]
    need(before == after, "NATIVE_CAPTURE_CHANGED_DURING_READ")
    doc = before["document"]["unique_id"]
    wall = before["wall"]["unique_id"]
    if submitted.get("native_document_unique_id") is not None:
        need(submitted["native_document_unique_id"] == doc, "NATIVE_CAPTURE_DOCUMENT_MISMATCH")
    category = packet["component_category"]
    need(category == "external_wall", "UNSUPPORTED_NATIVE_GEOMETRY_ADAPTER:" + category)
    if require_bindings:
        bindings = observation["slot_bindings"]
        validate_selected_membership(bindings, catalogue, category)
        need({row["canonical_slot_id"] for row in bindings} == set(required_slots(catalogue, category)) and
             len(bindings) == len(required_slots(catalogue, category)), "CAPTURE_EXACT_REQUIRED_SLOT_COVERAGE")
    return {"schema_version": "mas-canonical-assessment-scope/1.0", "project_id": selected["project_id"],
        "assessment_session_id": selected["assessment_session_id"], "catalogue_ref": copy.deepcopy(catalogue["selected_ref"]),
        "snapshot_id": packet["snapshot_identity"]["snapshot_id"], "native_document_unique_id": doc,
        "component_instance_id": wall, "component_category": category}


def native_quantity(observation, binding):
    inventory = observation["nonpaint_material_quantities"]
    need(inventory.get("status") == "available", "ACTUAL_NONPAINT_NATIVE_QUANTITIES_REQUIRED")
    rows = [row for row in inventory["items"] if row["material"] == binding["material"]]
    need(len(rows) == 1, "UNIQUE_ACTUAL_MATERIAL_QUANTITY_REQUIRED")
    row = rows[0]
    need(row.get("grain") == "wall_material_aggregate" and
         row.get("native_layer_indices") == [binding["native_layer_index"]],
         "MATERIAL_AGGREGATE_MUST_HAVE_ONE_EXACT_BOUND_LAYER")
    return copy.deepcopy(row)


def pool_fields(provider, binding, *, task_facts=None, reference_views=False, declaration_reader=None):
    if callable(getattr(provider, "lookup_fields", None)):
        from .canonical_source_fields import read_selected_facets
        read = getattr(declaration_reader, 'terminal_environment', None)
        return read_selected_facets(provider, binding, task_facts=task_facts, reference_views=reference_views,
                                    terminal=read(binding) if read is not None else None)
    # Explicit predecessor provider replay; normal3 never falls back to roots.

    requests = [{"source_profile_id": binding["source_profile_id"], "use_identity": binding["qualified_Use_ref"],
                 "field_pointer": pointer} for pointer in
                ("/data/technical_evidence/profiles/0", "/data/technical_evidence/selected_Uses/0")]
    views = provider.read_fields(binding["imported_record_ref"], requests)
    need(len(views) == 2 and all(row["availability"] == "present" and row.get("validation_ref") for row in views),
         "CURRENT_POOL_VALIDATED_PROFILE_AND_USE_REQUIRED")
    need(views[0]["validation_ref"] == views[1]["validation_ref"], "ONE_EXACT_PROFILE_USE_VALIDATION_STATE_REQUIRED")
    profile, use = [row["value"] for row in views]
    need(profile["source_profile_id"] == use["source_profile_id"] == binding["source_profile_id"] and
         all(use[key] == binding["qualified_Use_ref"][key] for key in ("use_id", "canonical_slot_id")),
         "EXACT_SELECTED_POOL_PROFILE_USE_MISMATCH")
    if reference_views:
        from .canonical_source_fields import source_field_references
        views = source_field_references(views)
    return copy.deepcopy(profile), copy.deepcopy(use), copy.deepcopy(views)


def _context(scope, scenario, context_view):
    need(scenario.get("study_period_years") == 50 and scenario.get("material_in_service_start_year") == 0,
         "EXPLICIT_NEW_BUILD_FIFTY_YEAR_SCENARIO_REQUIRED")
    for key in ("scenario_id", "method_id"):
        need(type(scenario.get(key)) is str and scenario[key], "SELECTED_SCENARIO_FIELD_REQUIRED:" + key)
    # Context provenance is the exact Owner record, never a COL release.
    env_context = {"schema_version": "mas-env-project-context/1.0", "project_id": scope["project_id"],
        "assessment_session_id": scope["assessment_session_id"], "scenario_id": scenario["scenario_id"],
        "method_id": scenario["method_id"], "study_period_years": 50, "material_in_service_start_year": 0}
    raw = canonical(env_context)
    env_context_id = "assessment-env-context:" + digest(env_context)
    return seal({"schema_version": "mas-shared-env-evaluator/1.0", "assessment_session_id": scope["assessment_session_id"],
        "workflow_path": "shared_env_assessment", "case_id": scope["project_id"], "snapshot_id": scope["snapshot_id"],
        "project_context_id": env_context_id, "project_context_ref": {"evidence_kind": "mas_project_context",
            "record_id": env_context_id, "bytes": len(raw), "sha256": digest(env_context)},
        "project_context_payload": env_context,
        "method_id": scenario["method_id"], "scenario_id": scenario["scenario_id"], "study_period_years": 50,
        "assessment_grain": "per_instance_wall_material_aggregate", "quantity_method": "native_volume_times_intensity",
        "initial_state": "new_build_entering_service_at_year_0",
        "end_of_study_scenario": "modeled_retirement_of_remaining_product_not_exact_RSL",
        "included_modules": ["A1-A3", "B4", "C3", "C4"], "C_module_policy": "at_least_one_applicable_module_source_resolved",
        "replacement_source_rule": "A1-A3_plus_selected_C_modules", "replacement_quantity_rule": "full_like_for_like_initial_quantity",
        "event_factor_rule": "explicit_same_selected_factors_each_event"}, "context_sha256")


def _factor(profile, module, binding, context):
    evidence = profile.get("bounded_ENV") or {}
    rows = evidence.get("reviewed_environment_fields", [])
    if not rows and evidence:
        from .canonical_source_env import native_environment_projection
        projected = profile.get("native_environment_projection")
        if projected is None:
            projected = native_environment_projection(evidence)
        native = projected.get("factors", {}).get(module) or {"status": "unavailable", "reason": projected["reason"]}
        if native["status"] != "available":
            return {"status": native["status"], "value": None, "reason": native["reason"],
                "source_ref": source_ref(binding), "source_native_projection": copy.deepcopy(native),
                **({"fixed_recipe": copy.deepcopy(native["fixed_recipe"])} if "fixed_recipe" in native else {})}
        return {"status": "available", "value": float(number(native["value_lexeme"])),
            "source_value_lexeme": native["value_lexeme"], "source_ref": source_ref(binding),
            "source_module": module, "indicator": "GWP-total", "unit": "kgCO2eq", "raw_unit": "kgCO2eq/m3",
            **({"method_id": context["method_id"], "scenario_id": context["scenario_id"]} if context is not None else {}),
            "source_method": copy.deepcopy(native["source_method_records"]),
            "declared_reference_flow": {"value": 1, "unit": "m3"},
            "source_declared_reference_flow": copy.deepcopy(native["source_reference_amounts"]),
            "source_field": copy.deepcopy(native),
            **({"fixed_recipe": copy.deepcopy(native["fixed_recipe"]),
                "source_datasets": copy.deepcopy(native["fixed_recipe"]["source_datasets"])} if "fixed_recipe" in native else
               {"source_dataset": {key: projected[key] for key in ("dataset_uuid", "dataset_version")}}),
            "source_method_dependency": projected.get("source_method_dependency")}
    if not rows and profile.get('qualified_facet_pointers') is not None:
        return {"status": "unavailable", "value": None, "reason": "ENV_FACET_NOT_SOURCE_COVERED",
            "source_ref": source_ref(binding)}
    candidates = [row for row in rows if row.get("label") in
                  (module + " native source factor", module + "_locked_precise native source factor") and
                  row.get("value") not in (None, "-")]
    labels = (module + " native source factor", module + "_locked_precise native source factor")
    need(all(sum(row["label"] == label for row in candidates) <= 1 for label in labels),
         "AMBIGUOUS_NATIVE_SOURCE_FACTOR:" + module)
    if not candidates:
        return {"status": "not_declared", "value": None, "reason": "SOURCE_NATIVE_MODULE_NOT_DECLARED:" + module}
    if len(candidates) == 2:
        # Both fields belong to this exact qualified profile/record and share
        # its indicator, method and reference flow. Collapse representations
        # only for an identical native-volume value; conflicting evidence stays
        # ambiguous. Rounded display fields never enter this candidate set.
        by_label = {row["label"]: row for row in candidates}
        row, precise = (by_label[label] for label in labels)
        need(number(row["value"]) == number(precise["value"]) and
             all("kgCO2eq/m3" in str(item.get("original_display_format")) for item in (row, precise)),
             "AMBIGUOUS_NATIVE_SOURCE_FACTOR:" + module)
    else:
        row = candidates[0]
    if "kgCO2eq/m3" not in str(row.get("original_display_format")):
        return {"status": "unavailable", "value": None, "reason": "SOURCE_FACTOR_UNSUPPORTED_BY_SELECTED_NATIVE_VOLUME_ROUTE",
            "source_field": copy.deepcopy(row)}
    if "GWP-total" not in str(field(rows, "Indicator")["value"]):
        return {"status": "unavailable", "value": None, "reason": "SOURCE_INDICATOR_NOT_GWP_TOTAL", "source_field": copy.deepcopy(row)}
    return {"status": "available", "value": float(number(row["value"])), "source_ref": source_ref(binding),
        "source_module": module, "indicator": "GWP-total", "unit": "kgCO2eq", "raw_unit": "kgCO2eq/m3",
        **({"method_id": context["method_id"], "scenario_id": context["scenario_id"]} if context is not None else {}),
        "source_method": field(rows, "Method")["value"], "declared_reference_flow": {"value": 1, "unit": "m3"},
        "source_declared_reference_flow": field(rows, "Declared reference flow")["value"],
        "source_field": copy.deepcopy(row),
        **({"equivalent_source_fields": copy.deepcopy(candidates)} if len(candidates) == 2 else {})}


def _normalize_service_life(life):
    """Normalize explicit source-year facts, without choosing a missing lifetime."""
    unknown = {"value_kind": "unknown", "exact_years": None, "minimum_years": None}
    def whole_years(value):
        if type(value) not in (int, float):return None
        parsed = number(value)
        return int(parsed) if parsed > 0 and parsed == parsed.to_integral_value() else None
    def candidate(kind, value):
        try:years = whole_years(value)
        except ValueError:years = None
        return (kind, years) if years is not None else None
    meta = life.get("original_BBSR_binding_metadata") or {}
    bounded = meta.get("BBSR_binding_scope") or {}
    candidates = []
    if bounded.get("value_kind"):
        kind = {"lower_bound_inclusive": "lower_bound_inclusive_years", "exact_years": "exact_years"}.get(bounded["value_kind"])
        value = candidate(kind, bounded.get("lower_bound_inclusive_years" if kind == "lower_bound_inclusive_years" else "exact_years"))
        if kind is None or value is None:return unknown
        candidates.append(value)
    else:
        reviewed = re.fullmatch(r">=([0-9]+) years", str(life.get("reviewed_planning_lifetime", {}).get("value")))
        semantic = re.fullmatch(r"inclusive_lower_bound_([0-9]+)_or_more", str(meta.get("BBSR_service_life_semantics")))
        expression = re.fullmatch(r">=([0-9]+) years", str(meta.get("original_life_expression")))
        claims = [int(match[1]) for match in (semantic, expression) if match]
        if claims and reviewed:
            if not all(value == int(reviewed[1]) for value in claims):return unknown
            value = candidate("lower_bound_inclusive_years", int(reviewed[1]))
            if value is not None:candidates.append(value)
    # Read only structured declarations on this selected Use, never another product.
    own = life.get("own_function_boundary")
    if own is not None:
        if type(own) is not dict:return unknown
        if ("unit" in life and life["unit"] not in ("a", "years")) or life.get("maximum_years") is not None:return unknown
        if own.get("service_life_semantics") == "exact":
            value = candidate("exact_years", own.get("exact_service_life_years"))
            if value is None or own.get("lower_bound_inclusive_years") is not None:return unknown
        else:
            semantic = re.fullmatch(r"inclusive_lower_bound_([0-9]+)_or_more", str(own.get("service_life_semantics")))
            value = candidate("lower_bound_inclusive_years", own.get("lower_bound_inclusive_years"))
            if (semantic is None or value is None or value[1] != int(semantic[1])
                    or own.get("exact_service_life_years") is not None):return unknown
        candidates.append(value)
    semantic_claims = []
    for key in ("value_type", "original_service_life_semantics"):
        match = re.fullmatch(r"inclusive_lower_bound_([0-9]+)_or_more", str(life.get(key)))
        if match:semantic_claims.append(int(match[1]))
    if semantic_claims:
        if life.get("value_type") not in (None, "inclusive_lower_bound", "inclusive_lower_bound_"+str(semantic_claims[0])+"_or_more"):return unknown
        value = candidate("lower_bound_inclusive_years", life.get("minimum_years"))
        if (value is None or any(years != value[1] for years in semantic_claims)
                or life.get("exact_years") is not None or life.get("lower_bound_inclusive") is False):return unknown
        candidates.append(value)
    if life.get("value_type") or any(life.get(key) is not None for key in ("exact_years", "minimum_years", "maximum_years")):
        # Typed *_years fields carry the unit; any explicit unit must still agree.
        if ("unit" in life and life["unit"] not in ("a", "years")) or life.get("maximum_years") is not None:return unknown
        kind = "inclusive_lower_bound" if semantic_claims else life.get("value_type")
        if kind in (None, "exact") and life.get("minimum_years") is None and life.get("lower_bound_inclusive") is None:
            value = candidate("exact_years", life.get("exact_years"))
        elif (kind in (None, "inclusive_lower_bound") and life.get("exact_years") is None
                and (life.get("lower_bound_inclusive") is True or semantic_claims)):
            value = candidate("lower_bound_inclusive_years", life.get("minimum_years"))
        else:return unknown
        if value is None:return unknown
        candidates.append(value)
    if not candidates or len(set(candidates)) != 1:return unknown
    kind, years = candidates[0]
    return {"value_kind": kind, "exact_years": years if kind == "exact_years" else None,
        "minimum_years": years if kind == "lower_bound_inclusive_years" else None}


def requires_lifetime_preparation_successor(prepared):
    """An explicit new task may replace only an old now-derivable schedule gap."""
    if prepared.get("lifetime_preparation_version") == SERVICE_LIFE_PREPARATION_VERSION:return False
    for slot in prepared.get("slots", []):
        if (slot.get("ENV_input") or {}).get("replacement_schedule", {}).get("status") == "complete":continue
        life = _normalize_service_life((slot.get("source_Use") or {}).get("service_life") or {})
        if life["value_kind"] == "exact_years" or (life["value_kind"] == "lower_bound_inclusive_years" and life["minimum_years"] >= 50):
            return True
    return False


def requires_environment_preparation_successor(prepared):
    """An explicit task may replace an affected predecessor preparation."""
    if prepared.get('native_ENV_preparation_version') == NATIVE_ENV_PREPARATION_VERSION:return False
    for slot in prepared.get('slots', []):
        for member in [slot, *slot.get('candidate_pool', {}).get('members', [])]:
            obj = member.get('ENV_input') or {}
            factors = obj.get('factors') or {}
            if all(module in factors for module in ('C3','C4')) and pending_terminal_scenarios(
                    factors, obj.get('selected_C_modules'), obj.get('C_coverage') or {}):
                return True
    for key in ('assessment_native_inputs', 'optimization_native_inputs'):
        native = prepared.get('capture', {}).get(key) or {}
        for native_slot in native.get('slots', []):
            mass = (native_slot.get('native_quantity') or {}).get('mass') or {}
            if mass.get('reason') == 'PRODUCT_MASS_STATE_USE_AND_SOURCE_REQUIRED':return True
            thickness = native_slot.get('thickness_si') or {}
            raw = thickness.get('native_source') or {}
            source = raw.get('si', raw)
            try:zero_width = number(source.get('lexeme', source.get('value_lexeme'))) == 0
            except ValueError:zero_width = False
            if (thickness.get('status') != 'available' and source.get('unit') == 'm'
                    and zero_width):
                return True
    from .canonical_source_fields import source_use_conditions
    from .canonical_source_env import native_environment_projection
    gaps = {'SOURCE_ENV_DATASET_SELECTION_NOT_UNIQUE_OR_NOT_DECLARED', 'SOURCE_NATIVE_REFERENCE_UNIT_OR_AMOUNT_NOT_UNIQUE',
            'MULTI_SOURCE_QUANTITIES_AND_COMMON_METHOD_REQUIRED'}
    for slot in prepared.get('slots', []):
        if ('QUALIFIED_SOURCE_LAYER_THICKNESS_NOT_DECLARED_OR_NOT_PREPARED' in slot.get('ENV_reasons', [])
                and (source_use_conditions(slot.get('source_Use') or {}).get(
                    'Source_nominal_designation_not_measured_thickness') is True
                    or (slot.get('slot_id') != 'window_glazing'
                        and any(prepared.get('capture', {}).get(key) is not None for key in
                            ('assessment_native_inputs', 'optimization_native_inputs'))
                        and slot.get('dimension_comparison', {}).get('registered_source_thickness') is None))):
            # Re-enter the shared preparation checks; do not adopt the old gap or bypass applicability.
            return True
        factors = (slot.get('ENV_input') or {}).get('factors', {})
        affected = [module for module,factor in factors.items() if factor.get('reason') in gaps]
        fields = [row['value'] for row in slot.get('source_field_views', []) if row.get('availability') == 'present' and 'value' in row
            and row.get('binding', {}).get('field_pointer', '').endswith(('/bounded_ENV','/ENV_candidate'))]
        values = {digest(value):value for value in fields if type(value) is dict}
        if len(values) != 1:continue
        from .component_preparation import NATIVE_UNITS
        projected = native_environment_projection(next(iter(values.values())),native_reference_units=NATIVE_UNITS)
        if any(factors.get(module,{}).get('status')=='available' and
                factor.get('reason')=='SOURCE_IMPACT_NUMERATOR_UNIT_UNSUPPORTED'
                for module,factor in projected.get('factors',{}).items()):return True
        if any(projected.get('factors', {}).get(module, {}).get('status') == 'available' for module in affected):return True
    return False


def _glazing_quote_area(profile, binding, unit, quantity, early_design=None, *, package_area_rule=None):
    cost = profile.get('complete_installed_service') or {}
    if binding['canonical_slot_id'] != 'window_glazing' or GLAZING_QUOTE_AREA_BAND not in cost:
        return None
    band = cost[GLAZING_QUOTE_AREA_BAND]
    pointer = (profile.get('qualified_facet_pointers', {}).get('initial_cost') or ['/data/profile/complete_installed_service'])[0]
    proof = {'status': 'unknown', 'reason': None, 'basis': 'per_glazing_unit_net_area',
        'billing_quantity_lexeme': quantity, 'billing_quantity_unit': unit,
        'registered_band_m2': copy.deepcopy(band), 'source_ref': source_ref(binding, pointer + '/' + GLAZING_QUOTE_AREA_BAND)}
    if band is None or band == {'minimum': None, 'maximum': None}:
        declaration = package_area_rule
        if declaration is not None:
            if unit == declaration['quantity_unit'] and number(quantity) > 0:
                proof.update(status='applicable', basis=declaration['quantity_source'])
            else:
                proof['reason'] = 'EXACT_REVIT_INDIVIDUAL_NET_GLAZING_AREA_REQUIRED'
            return proof
        if early_design is not None:
            from .glazing_quote_context import match_area_operand
            if unit == 'm2' and match_area_operand(quantity, early_design['net_glazing_unit_area']):
                proof.update(status='applicable', basis='explicit_early_design_quote_point',
                    research_quote_condition=copy.deepcopy(early_design))
            else:
                proof['reason'] = 'GLAZING_QUOTE_POINT_REQUIRES_EXACT_NET_AREA_PER_GLAZING_UNIT'
            return proof
        proof['reason'] = 'SOURCE_GLAZING_QUOTE_AREA_BAND_NOT_DECLARED'
        return proof
    try:
        need(type(band) is dict and set(band) == {'minimum', 'maximum'}, 'SOURCE_GLAZING_QUOTE_AREA_BAND_INVALID')
        lower, upper = (number(band[key]) for key in ('minimum', 'maximum'))
        need(0 < lower <= upper and float(lower) > 0 and math.isfinite(float(upper)),
            'SOURCE_GLAZING_QUOTE_AREA_BAND_INVALID')
    except ValueError:
        proof['reason'] = 'SOURCE_GLAZING_QUOTE_AREA_BAND_INVALID'
        return proof
    if unit != 'm2':
        proof['reason'] = 'GLAZING_QUOTE_REQUIRES_NET_AREA_PER_GLAZING_UNIT'
        return proof
    # The source's “bis” range is closed. Allow only binary64 unit-conversion noise.
    lower_noise, upper_noise = (Decimal.from_float(2 * math.ulp(float(endpoint))) for endpoint in (lower, upper))
    applicable = lower - lower_noise <= number(quantity) <= upper + upper_noise
    proof.update(status='applicable' if applicable else 'out_of_band',
        reason=None if applicable else 'GLAZING_QUOTE_NET_AREA_OUTSIDE_DECLARED_SOURCE_BAND',
        endpoint_semantics='inclusive_both', lower_conversion_noise_m2_lexeme=str(lower_noise),
        upper_conversion_noise_m2_lexeme=str(upper_noise))
    return proof


def historical_terminal_selection(profile, binding, factors, selected_coverage, applicability, source_limited_terminal_required, issues):
    selected = [module for module in ("C3", "C4") if factors[module]["status"] == "available"]
    coverage = {"process_relationship": "single" if len(selected) == 1 else "unavailable"}
    from .fixed_recipe_environment import prepared_terminal
    from .typed_source_inputs import TERMINAL_SOURCE_LIMITED_SCHEMA
    recipe_terminal = prepared_terminal(factors, source_ref(binding))
    declaration = (profile.get('bounded_ENV') or {}).get('terminal_declaration')
    source_limited_terminal_required = source_limited_terminal_required or (
        type(declaration) is dict and declaration.get('schema_version') == TERMINAL_SOURCE_LIMITED_SCHEMA)
    if source_limited_terminal_required and (selected_coverage or {}).get('unselected_C_module_status') is None:
        selected, coverage = [], {'process_relationship': 'unresolved'}
        issues.append('EXPLICIT_PROJECT_TERMINAL_SELECTION_REQUIRED')
    elif selected_coverage is not None:
        selected = selected_coverage["selected_C_modules"]
        coverage = {key:copy.deepcopy(value) for key,value in selected_coverage.items() if key!="selected_C_modules"}
    elif recipe_terminal is not None:
        selected, coverage = recipe_terminal
    elif (applicability.get("C_coverage") or {}).get("package_operand_ref"):
        declared = applicability["C_coverage"]
        selected = list(declared["selected_C_modules"])
        coverage = copy.deepcopy({key: value for key, value in declared.items() if key != "selected_C_modules"})
        if any(factors[module]["status"] != "available" for module in selected):
            issues.append("DECLARED_TERMINAL_OPERAND_UNAVAILABLE")
    elif len(selected) == 2:
        declared = applicability.get("C_coverage") or {}
        if (declared.get("selected_C_modules") == selected and declared.get("process_relationship") == "distinct"
                and type(declared.get("source_selection_ref")) is dict and declared["source_selection_ref"]):
            coverage = copy.deepcopy({key: value for key, value in declared.items() if key != "selected_C_modules"})
        else:
            issues.append("EXACT_C3_C4_PROCESS_RELATION_AND_SCENARIO_SELECTION_UNAVAILABLE")
            coverage = {"process_relationship": "unresolved"}
    pending = pending_terminal_scenarios(factors, selected, coverage)
    if pending:
        selected, coverage = [], {'process_relationship':'unresolved'}
        issues.extend(pending)
    return selected, coverage


def package_environment_projection(terminal):
    """Read the publisher's selected columns. Documentary alternatives remain in the declaration."""
    entry = terminal['entry']
    flow = entry['reference_flow']
    rows = {}
    for module, stage in {**entry['stages'], 'D': entry['D']}.items():
        if not stage['selected']:
            rows[module] = {'status': 'not_declared' if stage['state'] == 'not_declared' else 'unavailable',
                            'reason': stage['state'], 'declared_values': stage['values']}
            continue
        value, = (v for v in stage['values'] if v['scenario'] == stage['selected_scenario'])
        location = value['source_pointer']
        pointers = ([part['factor_pointer'] for part in entry['source_trace'][module]['source_parts']]
                    if location.startswith('#/') else [location])
        rows[module] = {'status': 'available', 'value_lexeme': value['value_literal'],
                        'source_native_units': [flow['unit']], 'source_reference_amounts': [flow['amount_literal']],
                        'source_pointers': ['/data' + path for path in pointers], 'source_scenario': value['scenario'],
                        'source_method_records': [{k: flow[k] for k in ('method_uuid', 'method_version')
                                                   if flow[k] is not None}]}
    return {'factors': rows, 'dataset_uuid': flow['dataset_uuid'], 'dataset_version': flow['dataset_version']}


def package_initial_net_context(profile, binding, terminal):
    entry = terminal['entry']
    declared = entry.get('early_design_initial_cost')
    if declared is None:
        return None
    return {
        'cost_sha256': digest(profile.get('complete_installed_service')),
        'effective_net_basis': 'NET', 'no_VAT_conversion': True,
        'source_refs': [source_ref(binding, '/data' + declared['amount_pointer'])],
        'project_selection_ref': {
            'package_ref': terminal['package_ref'], 'reviews_ref': terminal['reviews_ref'],
            'record_ref': binding['imported_record_ref'], 'source_profile_id': entry['source_profile_id'],
            'use_id': entry['use_id'], 'route_id': entry['route_id']},
        'declaration': copy.deepcopy(declared)}


def prepare_slot(*, binding, observation, profile, use, views, scope, context, schedule_adapter, applicability,
        supplemental_use=None, native_inputs=None, reference_recipe_estimate=False, preparation_selections=None,
        source_limited_terminal_required=False, views_are_references=False):
    selection_gaps, selection_bindings, selected_coverage = [], [], None
    effective_net_context, early_design_glazing_quote, cost_selection_gaps = None, None, []
    repeated_selection, declared_D = None, None
    terminal = profile.get('adopted_terminal_environment')
    initial_rules = {key: terminal['entry'][key] for key in
        ('initial_glazing_net_area', 'early_design_initial_cost', 'initial_fixed_recipe_quote')
        if terminal and key in terminal['entry']}
    package_cost = {'adopted_package_initial_service': initial_rules} if initial_rules else {}
    package_projection = package_environment_projection(terminal) if terminal is not None else None
    # Module D a package declares but does not select (fixed recipes: one value per reference flow).
    # Reported as the source declares it; never an event total and never in the cumulative result.
    declared_package_D = None
    if package_projection is not None:
        d_row = package_projection['factors'].get('D') or {}
        d_values = d_row.get('declared_values') or []
        if d_row.get('status') != 'available' and len(d_values) == 1 and d_values[0].get('value_literal') is not None:
            d_flow = terminal['entry']['reference_flow']
            declared_package_D = {'status': 'available', 'source_value_lexeme': str(d_values[0]['value_literal']),
                'unit': 'kgCO2eq', 'declared_reference_flow': {'value': d_flow['amount_literal'], 'unit': d_flow['unit']},
                'source_scenario': d_values[0].get('scenario'), 'source_field_pointers': ['/data' + d_values[0]['source_pointer']],
                'declared_state': d_row.get('reason'), 'included_in_cumulative': False,
                'selection_basis': 'declared_package_reference_only'}
    if native_inputs is not None:
        from .component_preparation import native_quantity as component_quantity,native_factors,native_reconciliation,native_slot,NATIVE_UNITS
        native=component_quantity(native_inputs,binding)
        if type(preparation_selections) is list:
            from .canonical_initial_service import prepare_repeated_selection,REPEAT_CHOICE
            repeated_selection=prepare_repeated_selection(preparation_selections,scope,binding,native,
                native_slot(native_inputs,binding)['thickness_si'],profile)
            preparation_selections=[row for row in preparation_selections if not (type(row) is dict
                and type(row.get('selection')) is dict and row['selection'].get('kind')==REPEAT_CHOICE)]
            from .preparation_bindings import prepare_net_selection
            effective_net_context,cost_selection_gaps,cost_bindings=prepare_net_selection(
                selections=preparation_selections,scope=scope,binding=binding,native=native,
                thickness=native_slot(native_inputs,binding)['thickness_si'],profile=profile)
            preparation_selections=[row for row in preparation_selections if not (type(row) is dict
                and type(row.get('selection')) is dict and row['selection'].get('kind')=='research_net_price')]
            from .glazing_quote_context import KIND, prepare_quote_selection
            early_design_glazing_quote, quote_gaps, quote_bindings = prepare_quote_selection(selections=preparation_selections,
                scope=scope, binding=binding, native=native, thickness=native_slot(native_inputs,binding)['thickness_si'], profile=profile)
            cost_selection_gaps.extend(quote_gaps)
            cost_bindings.extend(quote_bindings)
            preparation_selections=[row for row in preparation_selections if not (type(row) is dict
                and type(row.get('selection')) is dict and row['selection'].get('kind')==KIND)]
        else:
            cost_bindings=[]
        if preparation_selections:
            from .canonical_source_env import native_environment_projection
            from .preparation_bindings import prepare_selected_inputs
            projected=package_projection if terminal else native_environment_projection(profile.get('bounded_ENV') or {},native_reference_units=NATIVE_UNITS)
            prepared_factors,flow=native_factors(profile,binding,context,projected=projected)
            declared_D=copy.deepcopy(prepared_factors['D'])
            native,projected,selected_coverage,selection_gaps,selection_bindings=prepare_selected_inputs(
                selections=preparation_selections,scope=scope,binding=binding,native=native,
                thickness=native_slot(native_inputs,binding)['thickness_si'],profile=profile,projected=projected,flow=flow)
            if selected_coverage is not None:
                prepared_factors,flow=native_factors(profile,binding,context,projected=projected)
        else:
            prepared_factors,flow=native_factors(profile,binding,context,projected=package_projection)
        if terminal is not None and 'quantity_rule' in terminal['entry']:
            from .component_preparation import package_product_mass
            native['mass'] = package_product_mass(terminal, native, native_slot(native_inputs,binding), binding, source_use=use)
        quantity,quantity_gaps=native_reconciliation(native,flow,binding)
        selection_bindings.extend(cost_bindings)
    else:
        native = native_quantity(observation, binding)
        quantity_gaps=[]
        if preparation_selections:
            selection_gaps.append("PROJECT_PREPARATION_REQUIRES_SOURCE_AWARE_NATIVE_INPUT")
    slot = binding["canonical_slot_id"]
    evidence = "native-quantity-sha256:" + digest(native)
    if native_inputs is None:
        volume = native["volume"]["si"]
        need(volume["unit"] == "m3" and number(volume["lexeme"]) >= 0, "ACTUAL_NATIVE_VOLUME_UNIT_REQUIRED")
        quantity = {"schema_version": "mas-quantity-reconciliation/1.0",
            "source_quantity": {"value": volume["value"], "unit": "m3", "evidence_id": evidence},
            "converted_quantity": {"value": volume["value"], "unit": "m3", "evidence_id": evidence},
            "declared_reference_flow": {"value": 1, "unit": "m3", "evidence_id": "source-factor-basis:" + binding["imported_record_ref"]["sha256"]},
            "conversion_route": "identity", "parameters": [], "declared_unit_count": volume["value"]}
    from .qualified_facts import selected_service_life
    life, life_selection = selected_service_life(use, native_inputs)
    normalized_life = _normalize_service_life(life)
    life_pointer = (profile.get("qualified_facet_pointers", {}).get("service_life") or ["/data"])[0]
    if life_selection is not None and life_selection.get('selected_case_id') is not None:
        cases = use['service_life_selection']['cases']
        selected_index = next(i for i, case in enumerate(cases) if case['case_id'] == life_selection['selected_case_id'])
        if life_pointer.endswith('/service_life_selection'):
            life_pointer += f'/cases/{selected_index}/service_life'
    normalized_life.update(source_ref=source_ref(binding, life_pointer), original_binding=copy.deepcopy(life))
    from .qualified_facts import material_use_applicability
    material_claims = material_use_applicability(use, native_inputs)
    if life_selection is not None:
        existing_life = material_claims.get('service_life')
        if existing_life is None or existing_life['condition_state'] == 'satisfied':
            material_claims['service_life'] = life_selection
    claim_gaps = {claim: 'MATERIAL_USE_' + claim.upper() + '_' + verdict['condition_state'].upper()
                  for claim, verdict in material_claims.items() if verdict['condition_state'] != 'satisfied'}
    if material_claims:
        applicability = copy.deepcopy(applicability)
        applicability['material_use_claims'] = material_claims
    initial_use_gap = claim_gaps.get('initial_installation')
    if initial_use_gap:
        applicability.update(ECO=False, ECO_reason=initial_use_gap)
    issues = list(quantity_gaps) + selection_gaps
    from .canonical_source_fields import source_thickness as read_source_thickness,source_field_references
    source_thickness = read_source_thickness(profile["physical_profile"])
    if native_inputs is not None:
        from .component_preparation import native_slot
        measured=native_slot(native_inputs,binding)['thickness_si']
        width={'lexeme':measured['lexeme'],'unit':measured['unit']}
    else:
        actual_layers = [row for row in observation["state_before"]["compound_structure"]["layers"]
            if row["native_index"] == binding["native_layer_index"] and row["material"] == binding["material"]]
        need(len(actual_layers) == 1, "EXACT_NATIVE_LAYER_DIMENSION_BINDING_REQUIRED")
        width = actual_layers[0]["width"]["si"]
    need(width["unit"] == "m", "NATIVE_LAYER_LENGTH_UNIT_REQUIRED")
    need(number(width['lexeme']) >= 0, 'NONNEGATIVE_NATIVE_LAYER_THICKNESS_REQUIRED')
    from thickness_applicability import compare_source_thickness_bounds, COMPARISON_PROFILE
    # Missing source thickness is not a declared product limit. Actual quantity,
    # conversion, Use, recipe and glazing checks remain independent below.
    unconstrained_thickness = source_thickness is None and native_inputs is not None and slot != 'window_glazing'
    dimension_matches, lower_noise, upper_noise = unconstrained_thickness, None, None
    if source_thickness is not None:
        low = source_thickness.get("minimum_value_mm", source_thickness["value"])
        high = source_thickness.get("maximum_value_mm", source_thickness["value"])
        actual_m = float(number(width["lexeme"]))
        # An open range (only a lower bound) has no upper limit: the actual width bounds itself.
        high_m = max(actual_m, float(number(low) / Decimal(1000))) if high is None else float(number(high) / Decimal(1000))
        dimension_matches, lower_noise, upper_noise = compare_source_thickness_bounds(
            actual_m, float(number(low) / Decimal(1000)), high_m)
    # An explicitly documentary membrane grade is not a measured thickness.
    # This narrow area-native route does not exempt declared thickness bounds,
    # glazing build-up, fixed recipes or any other Use applicability condition.
    from .canonical_source_fields import source_use_conditions
    source_conditions = source_use_conditions(use)
    designation = ((profile['physical_profile'].get('documentary_source_context') or {})
        .get('membrane_designation') or {})
    designation_only = (source_thickness is None and native_inputs is not None
        and source_conditions.get('Source_nominal_designation_not_measured_thickness') is True
        and designation.get('scope') == 'documentary_interpretation_of_membrane_designation_only'
        and type(flow) is dict and flow.get('unit') == 'm2'
        and slot != 'window_glazing')
    if designation_only:
        dimension_matches = True
    # Rex 2026-11-26 (option B, same basis as the GWP reference range): a product declared per m3 or per
    # unit of mass is a bulk material; its registered thickness is the tested build-up, not a product
    # limit, so it is assessed on the Revit layer's own volume (mass = volume x density). A product
    # declared per m2 (sheet, board, membrane) still has to match its registered thickness; glazing too.
    bulk_scaled = (not dimension_matches and source_thickness is not None and native_inputs is not None
        and slot != 'window_glazing' and type(flow) is dict and flow.get('unit') in ('m3', 'kg', 't'))
    if bulk_scaled:
        dimension_matches = True
    dimension = {"status": ("applicable" if dimension_matches else "mismatch") if source_thickness is not None else "unknown",
        "profile": COMPARISON_PROFILE, "actual_native_width": copy.deepcopy(width),
        "registered_source_thickness": copy.deepcopy(source_thickness),
        "lower_conversion_tolerance_m_lexeme": repr(lower_noise) if lower_noise is not None else None,
        "upper_conversion_tolerance_m_lexeme": repr(upper_noise) if upper_noise is not None else None,
        "nominal_design_tolerance_added": False, "source_ref": source_ref(binding)}
    if unconstrained_thickness:
        dimension.update(status='applicable', comparison_kind='no_declared_source_thickness_bound',
            reason='NO_SOURCE_THICKNESS_BOUND_ACTUAL_QUALIFIED_QUANTITY_REQUIRED',
            source_thickness_verified=False)
    if bulk_scaled:
        dimension.update(status='applicable', comparison_kind='bulk_native_unit_scaled_to_layer_thickness',
            reason='REGISTERED_THICKNESS_IS_TEST_BUILD_UP_LAYER_VOLUME_USED', source_thickness_verified=False)
    if designation_only:
        dimension.update(status='applicable', comparison_kind='source_designation_not_measured_thickness',
            reason='SOURCE_DESIGNATION_PRESERVED_AREA_NATIVE_QUANTITY_USED',
            source_use_conditions_ref=source_ref(binding, '/data/Uses'),
            source_designation_ref=source_ref(binding,
                '/data/profile/physical/documentary_source_context/membrane_designation'))
    from .component_preparation import published_early_estimate_match
    published_match = published_early_estimate_match(use, width)
    if published_match is not None:
        dimension_matches = published_match
        dimension.update(status='applicable' if published_match else 'mismatch',
            comparison_kind='published_early_estimate_use_range',
            published_use=copy.deepcopy(use['early_estimate_use']))
    if not dimension_matches:
        issues.append("ACTUAL_NATIVE_THICKNESS_OUTSIDE_EXACT_QUALIFIED_SOURCE_APPLICATION" if source_thickness is not None
            else "QUALIFIED_SOURCE_LAYER_THICKNESS_NOT_DECLARED_OR_NOT_PREPARED")
    glazing_dimension_gap=None
    if slot=='window_glazing':
        from .catalogue.canonical_capture import source_glazing_specification
        specification=source_glazing_specification(profile['physical_profile'])
        declaration=native.get('declaration_ref') or {}
        assembly=(declaration.get('schema_version') in ('mas-native-window-glazing-declaration/1.1','mas-native-window-glazing-declaration/1.2')
            and declaration.get('assembly_kind')=='insulating_glass_unit'
            and native.get('grain')=='window_glazing_assembly_declared_native_parameter')
        if specification is not None or assembly:
            actual=declaration.get('build_up_mm') if assembly else None
            matches=(specification is not None and type(actual) is list and
                [number(v) for v in actual[::2]]==[number(v) for v in specification['pane_thicknesses_mm']] and
                [number(v) for v in actual[1::2]]==[number(v) for v in specification['cavity_thicknesses_mm']])
            status='applicable' if matches else 'mismatch' if specification is not None else 'unknown'
            dimension['glazing_build_up']={'actual_mm':copy.deepcopy(actual),'registered':specification,'status':status}
            if not matches:
                glazing_dimension_gap=('QUALIFIED_SOURCE_GLAZING_BUILD_UP_REQUIRED' if specification is None else
                    'ACTUAL_NATIVE_GLAZING_BUILD_UP_OUTSIDE_EXACT_QUALIFIED_SOURCE_APPLICATION' if assembly else
                    IGU_DECLARATION_REQUIRED)
                dimension_matches=False
                dimension['status']=status
                issues.append(glazing_dimension_gap)
    if applicability.get("ENV") is not True:
        issues.append(applicability.get("ENV_reason", "CURRENT_FUNCTIONAL_USE_ENV_NOT_QUALIFIED"))
    insulated_finish = (slot == "external_wall_exterior_finish" and
        applicability.get("functional_use") == "generic_mineral_exterior_render_on_thermal_insulation")
    if insulated_finish and supplemental_use is None:
        issues.append("EXTF_INSULATED_FUNCTION_REQUIRES_EXACT_45_YEAR_SUPPLEMENT_NO_FIFTY_YEAR_FALLBACK")
    algorithm = {"schema_version": "construction-ServiceLifeEvidenceBinding/1.1", "service_life_value": {
        "value_kind": normalized_life["value_kind"], "source_display_value":
            (">=" + str(normalized_life["minimum_years"]) if normalized_life["value_kind"] == "lower_bound_inclusive_years" else
             str(normalized_life["exact_years"]) if normalized_life["value_kind"] == "exact_years" else None),
        "unit": "years", "exact_years": normalized_life["exact_years"], "minimum_years": normalized_life["minimum_years"], "maximum_years": None}}
    if supplemental_use is not None:
        need(slot == "external_wall_exterior_finish" and supplemental_use["source_life_years"] == 45,
             "SUPPLEMENTAL_USE_SCOPE_MISMATCH")
        normalized_life = {"value_kind": "exact_years", "exact_years": 45, "minimum_years": None,
            "source_ref": {"schema_version": "mas-retained-scoped-source-reference/1.0",
                "review_id": supplemental_use["original_review"]["review_id"],
                "source_locator": supplemental_use["source_reference"],
                "source_document_ref": copy.deepcopy(supplemental_use["retained_evidence_refs"]["supplement"])},
            "source_semantics": "nominal_source_planning_value_not_measured_product_lifetime",
            "original_binding": copy.deepcopy(supplemental_use)}
        algorithm["service_life_value"] = {"value_kind": "exact_years", "source_display_value": "45",
            "unit": "years", "exact_years": 45, "minimum_years": None, "maximum_years": None}
        issues = [issue for issue in issues if issue != applicability.get("ENV_reason", "CURRENT_FUNCTIONAL_USE_ENV_NOT_QUALIFIED")]
    issues.extend(reason for claim, reason in claim_gaps.items() if claim in ('service_life', 'environment'))
    determinate = 'service_life' not in claim_gaps and (normalized_life["value_kind"] == "exact_years" or (
        normalized_life["value_kind"] == "lower_bound_inclusive_years" and normalized_life["minimum_years"] >= 50))
    schedule_gap = claim_gaps.get('service_life', 'SOURCE_LIFETIME_DOES_NOT_DETERMINE_REPLACEMENT_WINDOW')
    if determinate:
        years, derivation, _ = schedule_adapter._derive_service_life_events(algorithm, 50)
    else:
        years, derivation = [], {"status": "unknown", "reason": schedule_gap}
    ident = binding["current_slot_instance_id"]
    schedule_raw = {"algorithm_input": algorithm, "derivation": derivation, "years": years, "source_Use": use}
    if 'service_life' in material_claims:
        schedule_raw['service_life_applicability'] = material_claims['service_life']
    events = []
    previous = ident + ":initial"
    for year in years:
        following = ident + ":year:" + str(year)
        events.append({"event_id": ident + ":replacement:" + str(year), "year": year,
            "retired_cohort_id": previous, "replacement_cohort_id": following})
        previous = following
    schedule = seal({"object_id": ident, "context_sha256": context["context_sha256"],
        "schedule_id": "replacement-schedule:" + digest(schedule_raw), "status": "complete" if determinate else "unknown",
        "reason": None if determinate else schedule_gap, "service_life": normalized_life,
        "initial_cohort_id": ident + ":initial", "final_cohort_id": previous if determinate else None, "events": events if determinate else None,
        "source_ref": {"evidence_kind": "mas_replacement_schedule", "record_id": "replacement-schedule:" + digest(schedule_raw),
            "bytes": len(canonical(schedule_raw)), "sha256": digest(schedule_raw)}}, "schedule_sha256")
    factors = (prepared_factors if native_inputs is not None else
        {module: _factor(profile, module, binding, context) for module in ("A1-A3", "C3", "C4", "D")})
    if terminal is not None:
        need(native_inputs is not None and selected_coverage is None, 'ADOPTED_PACKAGE_TERMINAL_CONTEXT_CHANGED')
        entry = terminal['entry']
        selected = list(entry['selected_C_modules'])
        coverage = {'selected_C_modules': selected, 'process_relationship': entry['process_relationship'] or 'unavailable',
                    'module_coverage': {m: {'selected': m in selected, 'source_status': factors[m]['status']}
                                        for m in ('C3','C4')},
                    'package_declaration_ref': {'package_ref': terminal['package_ref'], 'reviews_ref': terminal['reviews_ref'],
                                                'record_ref': binding['imported_record_ref'], 'source_profile_id': entry['source_profile_id'],
                                                'use_id': entry['use_id'], 'route_id': entry['route_id']},
                    'source_factor_scenarios': {m: entry['stages'][m]['selected_scenario'] for m in selected},
                    'source_limitations': entry['limitations'], 'partial_C4': entry['partial_C4']}
        for module, stage in entry['stages'].items():
            partial = stage.get('coverage_status') == 'partial' or (
                entry.get('coverage_status') == 'partial' and module in entry.get('source_trace', {}))
            if stage['selected'] and partial:
                coverage['module_coverage'].setdefault(module, {'selected': True, 'source_status': factors[module]['status']})
                coverage['module_coverage'][module]['coverage_status'] = 'partial'
        if effective_net_context is None:
            effective_net_context = package_initial_net_context(profile, binding, terminal)
        if entry.get('initial_fixed_recipe_quote') and dimension_matches and source_thickness is not None and (
                native.get('native_layer_indices') == [binding['native_layer_index']]):
            reference_recipe_estimate = True
        if entry['status'] == 'bounded_fixed_recipe' and (source_thickness is None or
                native.get('native_layer_indices') != [binding['native_layer_index']]):
            issues.append('BOUNDED_RECIPE_EXACT_NATIVE_LAYER_THICKNESS_REQUIRED')
    else:
        selected, coverage = historical_terminal_selection(profile, binding, factors, selected_coverage,
                                                          applicability, source_limited_terminal_required, issues)
    obj = seal({"object_id": ident, "context_sha256": context["context_sha256"],
        "record_grain": context['assessment_grain'], "document_id": scope["native_document_unique_id"],
        "element_id": scope["component_instance_id"], "material_id": binding["material"]["unique_id"],
        "quantity_reconciliation": quantity, "quantity_basis": {"source_grain": native['grain'],
            "document_id": scope["native_document_unique_id"], "element_id": scope["component_instance_id"],
            "material_id": binding["material"]["unique_id"], "source_quantity_evidence_id": evidence,
            "allocation": "not_allocated_to_layers"}, "replacement_schedule": schedule, "factors": factors,
        "selected_C_modules": selected, "C_coverage": coverage,
        **({'unselected_source_D':declared_D} if factors['D'].get('reason')=='D_NOT_IN_SELECTED_SOURCE_ROUTE'
            and declared_D is not None and declared_D.get('status')=='available' and declared_D.get('source_dataset') else {}),
        **({'declared_package_D':declared_package_D} if declared_package_D is not None and factors['D'].get('status')!='available' else {})}, "object_sha256")
    cost = {"status": "unknown", "value_lexeme": None, "unit": "EUR",
            "reason_codes": [glazing_dimension_gap or applicability.get("ECO_reason", "CURRENT_INSTALLED_SERVICE_USE_NOT_QUALIFIED")]}
    if applicability.get("ECO") is True and dimension_matches:
        from .canonical_initial_source import normalize_initial_cost_source
        normalized = (normalize_initial_cost_source(profile, reference_recipe_estimate=reference_recipe_estimate,
            effective_net_context=effective_net_context) if not cost_selection_gaps else
            {'status':'unknown','reason_codes':cost_selection_gaps})
        if normalized["status"] != "prepared":
            cost["reason_codes"] = normalized["reason_codes"]
            return {"slot_id": slot, "binding": copy.deepcopy(binding), "native_quantity": native, "ENV_input": obj,
                "ENV_reasons": issues, "ECO": cost, "project_preparation_bindings": selection_bindings, **package_cost,
                **({"replacement_installation_selection": repeated_selection} if repeated_selection is not None else {}),
                **({"initial_cost_net_context": copy.deepcopy(effective_net_context)} if effective_net_context is not None else {}),
                "source_field_views": views if views_are_references else source_field_references(views), "source_Use": use,
                "physical_profile": copy.deepcopy(profile["physical_profile"]), "source_SOC": copy.deepcopy(profile.get("source_SOC")), "source_evidence": copy.deepcopy(profile.get("source_evidence")), "dimension_comparison": dimension,
                "use_applicability": copy.deepcopy(applicability)}
        unit = normalized["source"]["quantity_unit"]
        billing = native.get("area" if unit == "m2" else "volume",{})
        area = copy.deepcopy(billing.get("si",billing)) if native_inputs is not None else billing["si"]
        if native_inputs is not None and "lexeme" not in area and "value_lexeme" in area:
            area["lexeme"]=area["value_lexeme"]
        missing_native_billing=native_inputs is not None and (billing.get('status') not in
            ('available','observed_zero_not_scientifically_usable') or area.get("unit")!=unit or area.get("lexeme") is None)
        quote_area=None
        if missing_native_billing:
            cost["reason_codes"]=["COMPONENT_NATIVE_INITIAL_SERVICE_BILLING_QUANTITY_UNAVAILABLE"]
        else:
            need(area["unit"] == unit and number(area["lexeme"]) >= 0, "ACTUAL_NATIVE_BILLING_QUANTITY_REQUIRED")
            quote_area = _glazing_quote_area(profile, binding, unit, area['lexeme'], early_design_glazing_quote,
                                            package_area_rule=initial_rules.get('initial_glazing_net_area'))
            if (quote_area or {}).get('basis') == 'revit_individual_net_glazing_unit_area' and (
                    native_inputs is None or native.get('quantity_scope') != 'window_glazing'
                    or native['grain'] != 'window_glazing_assembly_declared_native_parameter'):
                quote_area.update(status='unknown', reason='EXACT_REVIT_INDIVIDUAL_NET_GLAZING_AREA_REQUIRED')
            if quote_area is not None and quote_area['reason'] is not None:
                cost.update(reason_codes=[quote_area['reason']],glazing_quote_area=quote_area)
        if not missing_native_billing and (quote_area is None or quote_area['reason'] is None):
            source = {**normalized["source"],"source_refs":[source_ref(binding)]}
            if early_design_glazing_quote is not None:
                source['glazing_quote_research_condition'] = copy.deepcopy(early_design_glazing_quote)
            service = {"service_line_id": ident + ":initial-installation", "charge_key": ident + ":initial-installation",
                "operation": "initial_installation", "quantity": {"source_refs": [{"native_quantity_sha256": digest(native)}]}}
            cost = {"status": "prepared", "value_lexeme": None, "cost_input": {
                    "service": service, "source": source, "billing_quantity_lexeme": area["lexeme"]},
                "unit": "EUR", "native_billing_quantity": copy.deepcopy(area), "source_price": copy.deepcopy(normalized["source_price_field"]),
                "price_statistic": source.get("source_amount_field", "Mittel"), "tax_basis": "NET", "event_year": 0,
                "permitted_service_use": copy.deepcopy(applicability), "reason_codes": []}
            if quote_area is not None:cost['glazing_quote_area']=quote_area
    result = {"slot_id": slot, "binding": copy.deepcopy(binding), "native_quantity": native, "ENV_input": obj,
        "ENV_reasons": issues, "ECO": cost, "project_preparation_bindings": selection_bindings, **package_cost,
                **({"replacement_installation_selection": repeated_selection} if repeated_selection is not None else {}),
        **({"initial_cost_net_context": copy.deepcopy(effective_net_context)} if effective_net_context is not None else {}),
        "source_field_views": views if views_are_references else source_field_references(views), "source_Use": use,
        "physical_profile": copy.deepcopy(profile["physical_profile"]), "source_SOC": copy.deepcopy(profile.get("source_SOC")), "source_evidence": copy.deepcopy(profile.get("source_evidence")), "dimension_comparison": dimension,
        "use_applicability": copy.deepcopy(applicability)}
    if terminal is not None and 'quantity_rule' in terminal['entry']:
        result['reference_quantity_rule'] = {key:copy.deepcopy(terminal[key]) for key in ('package_ref','reviews_ref')}
        result['reference_quantity_rule']['entry'] = {'quantity_rule':copy.deepcopy(terminal['entry']['quantity_rule'])}
    if native_inputs is not None and native_inputs.get('schema_version')=='mas-component-optimization-native-input/1.0':
        result['initial_service_projection']={'status':'unused','scope':'optional_initial_objective_only_not_full_LCC'}
        return result
    from .canonical_initial_service import project_declared_initial_service,project_prepared_initial_service
    installed_service = profile.get('complete_installed_service') or {}
    mapping = installed_service.get('initial_lcc_field_mapping')
    glazing_quote_not_applicable = (slot=='window_glazing' and GLAZING_QUOTE_AREA_BAND in installed_service
        and cost['status']!='prepared')
    result["initial_service_projection"] = (project_declared_initial_service(binding=binding,profile=profile,
        source_use=use,views=views,mapping=mapping) if mapping is not None and not glazing_dimension_gap and not glazing_quote_not_applicable
        and early_design_glazing_quote is None and published_match is not False and initial_use_gap is None
        else project_prepared_initial_service(result))
    return result


def evaluate_initial_cost(prepared):
    """Only explicit Analyze calls the unchanged original monetary arithmetic."""
    result = copy.deepcopy(prepared)
    if result["status"] != "prepared":
        return result
    from eco_cost_execution_r7 import calculations as money
    inputs = result["cost_input"]
    line = money._line(inputs["service"], inputs["source"], money.decimal(inputs["billing_quantity_lexeme"]), 0, None)
    line["price"].pop("region", None)
    if inputs['source'].get('source_amount_field') == 'fixed_reference_recipe_quote':
        line['price']['amount_field'] = 'fixed_reference_recipe_quote'
        line['research_estimate'] = copy.deepcopy(inputs['source']['reference_recipe_estimate'])
    if 'glazing_quote_research_condition' in inputs['source']:
        line['glazing_quote_research_condition'] = copy.deepcopy(inputs['source']['glazing_quote_research_condition'])
    result.update(status="available", value_lexeme=line["value_lexeme"], original_cost_line=line)
    return result


def binding_applicability(binding, profile, use, selected, context, coverage_binder=None):
    key = binding["library_identity"]["permanent_object_id"]
    provisional = (profile.get('source_evidence') or {}).get('evidence_maturity') == 'user_provided'
    applicability = copy.deepcopy(selected or {}) if not provisional else {
        'qualified_Use_ref': copy.deepcopy(binding['qualified_Use_ref']),
        'imported_record_ref': copy.deepcopy(binding['imported_record_ref']),
        'ENV': bool(profile['qualified_facet_pointers'].get('environment')),
        'ECO': bool(profile['qualified_facet_pointers'].get('initial_cost')),
        'ECO_scope': 'declared_initial_installation_only',
        'source_Use_scope': copy.deepcopy(use.get('original_Use_identity_and_scope')),
        'source_evidence': copy.deepcopy(profile['source_evidence'])}
    if provisional and not profile.get("adopted_terminal_environment"):
        from .typed_source_inputs import declared_terminal_coverage
        declared = declared_terminal_coverage(profile.get('bounded_ENV', {}))
        if (type(declared) is dict and declared.get('selected_C_modules') == ['C3','C4']
                and declared.get('process_relationship') == 'distinct' and not declared.get('normalization_basis')):
            applicability['C_coverage'] = {**copy.deepcopy(declared), 'source_selection_ref': source_ref(binding,
                profile['qualified_facet_pointers']['environment'][0])}
            if (declared.get('state') == 'source_supported_nonduplicated_scope'
                    and declared.get('overlap_or_alternative_scenarios_summed') is False
                    and declared.get('source_declaration_refs')):
                applicability['C_coverage']['package_operand_ref'] = source_ref(binding,
                    profile['qualified_facet_pointers']['environment'][0] + '/C_coverage')
    if applicability:
        need(applicability.get("qualified_Use_ref") == binding["qualified_Use_ref"] and
             applicability.get("imported_record_ref") == binding["imported_record_ref"],
             "EXACT_ROOT_SELECTED_NATIVE_USE_APPLICABILITY_REQUIRED:" + key)
    if not applicability and profile.get("qualified_facet_pointers"):
        # The imported signed initial_cost facet authorizes only this exact
        # initial-service preparation. It never authorizes full LCC/events.
        applicability = {"qualified_Use_ref": copy.deepcopy(binding["qualified_Use_ref"]),
            "imported_record_ref": copy.deepcopy(binding["imported_record_ref"]),
            "ECO": bool(profile["qualified_facet_pointers"].get("initial_cost")),
            "ECO_scope": "source_covered_initial_installation_only",
            "ENV": False, "ENV_reason": "MAPPING_OWNER_FUNCTIONAL_NATIVE_QUANTITY_USE_BINDING_REQUIRED",
            "source_Use_scope": copy.deepcopy(use.get("original_Use_identity_and_scope"))}
    if coverage_binder is not None and not provisional and not profile.get("adopted_terminal_environment") and all(
            _factor(profile, module, binding, context)["status"] == "available" for module in ("C3", "C4")):
        try:
            carried = coverage_binder(binding, profile)
            applicability["C_coverage"] = {"selected_C_modules": carried["selected_C_modules"], **carried["C_coverage"],
                "retained_coverage_binding": carried["retained_coverage_binding"]}
        except ValueError as error:
            applicability.pop("C_coverage", None)
            applicability.update(ENV=False, ENV_reason="COVERAGE_CARRYFORWARD_LOCAL_GAP:" + str(error))
    return applicability


def has_saved_project_context(context_view, scope):
    return (isinstance(context_view, dict) and context_view.get("status") == "saved"
            and context_view.get("original_store_persisted") is True
            and all(context_view.get(key) == scope[key] for key in ("project_id", "assessment_session_id")))


def prepare_capture(*, packet, selected_scope, catalogue, provider, scenario, context_view, schedule_adapter, use_applicability,
        supplemental_use=None, candidate_pools=None, coverage_binder=None,
        resolved_bindings=None, binding_gaps=None, allow_incomplete=False, native_inputs=None, preparation_selection_reader=None,
        preparation_choice_projection=None, task_facts=None):
    if native_inputs is not None:
        if packet.get('assessment_native_inputs') is not None:
            from .component_assessment import capture_scope as component_scope
        else:
            from .component_preparation import capture_scope as component_scope
        scope=component_scope(packet,selected_scope,catalogue,native_inputs)
    else:
        scope = capture_scope(packet, selected_scope, catalogue, require_bindings=not allow_incomplete)
    need(has_saved_project_context(context_view, scope),
         "EXACT_SAVED_ORIGINAL_PROJECT_CONTEXT_REQUIRED")
    context = _context(scope, scenario, context_view)
    if native_inputs is not None:
        from .component_preparation import component_context
        context=component_context(context,native_inputs)
    selected_applicability=binding_applicability
    if native_inputs is not None:
        if packet.get('assessment_native_inputs') is not None:
            from .component_assessment import applicability as selected_applicability
        else:
            from .component_preparation import component_applicability as selected_applicability
    choice_scope=scope
    if preparation_choice_projection is not None:
        proof=preparation_choice_projection
        need(packet.get('schema_version')=='mas-component-optimization-native-capture/1.0'
            and proof.get('schema_version')=='mas-same-model-project-choice-projection/1.0'
            and proof['derived_scope']==scope and proof['accepted_model_ref']==packet['accepted_model_ref']
            and proof['derived_native_input_sha256']==digest(native_inputs)
            and proof['native_observation_ref']==native_inputs['native_observation_ref']
            and {k:v for k,v in proof['original_scope'].items() if k!='snapshot_id'}==
                {k:v for k,v in scope.items() if k!='snapshot_id'},
            'OPTIMIZATION_PROJECT_CHOICE_PROJECTION_CHANGED')
        choice_scope=proof['original_scope']
    def selections_for(binding):
        if preparation_selection_reader is None:return None,[],False
        try:
            requires_terminal=getattr(preparation_selection_reader,'requires_source_limited_terminal',None)
            required=requires_terminal(binding) if requires_terminal is not None else False
            rows=preparation_selection_reader(choice_scope,binding,native_inputs)
            need(rows is None or type(rows) is list,'PROJECT_PREPARATION_CHOICES_ARRAY_REQUIRED')
            return rows,[],required
        except (ValueError,KeyError,TypeError) as error:
            return None,['PROJECT_PREPARATION_SELECTION_READ_GAP:'+str(error)],False
    slots = []
    expected_slots = required_slots(catalogue, packet["component_category"],
        not_applicable=(native_inputs or {}).get('not_applicable_slot_ids', ()))
    for binding in (resolved_bindings if resolved_bindings is not None else packet["observation"]["slot_bindings"]):
        if allow_incomplete and binding.get("canonical_slot_id") not in expected_slots:
            continue
        try:
            profile, use, views = pool_fields(provider, binding, task_facts=task_facts, declaration_reader=preparation_selection_reader)
            applicability = selected_applicability(binding, profile, use,
                use_applicability.get(binding["library_identity"]["permanent_object_id"]), context, coverage_binder)
            selections,selection_read_gaps,terminal_required=selections_for(binding)
            prepared_slot = prepare_slot(binding=binding, observation=packet["observation"], profile=profile,
                use=use, views=views, scope=choice_scope, context=context, schedule_adapter=schedule_adapter, applicability=applicability,
                supplemental_use=supplemental_use if binding["canonical_slot_id"] == "external_wall_exterior_finish" else None,
                native_inputs=native_inputs, reference_recipe_estimate=((context_view or {}).get('context') or {}).get('reference_recipe_estimate',False),
                preparation_selections=selections, source_limited_terminal_required=terminal_required)
            prepared_slot['ENV_reasons'].extend(selection_read_gaps)
            pool = (candidate_pools or {}).get(binding["canonical_slot_id"])
            if pool is not None:
                need(pool.get("status") in ("complete_selected_formal_pool", "complete_selected_imported_pool") and pool.get("pool_ref") and type(pool.get("members")) is list,
                     "EXACT_SELECTED_FORMAL_CANDIDATE_POOL_REQUIRED")
                from .imported_candidate_ranges import source_identity
                members, seen = [], set()
                for member in pool["members"]:
                    supplied = member["source_binding"]
                    need(set(supplied) in ({"library_identity", "imported_record_ref", "qualified_Use_ref", "source_profile_id"},
                         {"library_identity", "imported_record_ref", "qualified_Use_ref", "source_profile_id", "release_binding"}),
                         "CANDIDATE_SOURCE_BINDING_MUST_NOT_OVERRIDE_NATIVE_QUANTITY")
                    candidate = {**copy.deepcopy(binding), **copy.deepcopy(supplied)}
                    if "release_binding" not in supplied:
                        candidate["release_binding"] = {"schema_version": "mas-canonical-native-record-binding/1.0",
                            "record_ref": candidate["imported_record_ref"], "source_profile_id": candidate["source_profile_id"]}
                    validate_selected_membership([candidate], catalogue, packet["component_category"])
                    key = digest(source_identity(candidate))
                    need(key not in seen, "DUPLICATE_FORMAL_CANDIDATE_REFUSED")
                    seen.add(key)
                    try:
                        candidate_profile, candidate_use, candidate_views = pool_fields(provider, candidate, task_facts=task_facts,
                                                                                      declaration_reader=preparation_selection_reader)
                        candidate_applicability = selected_applicability(candidate, candidate_profile, candidate_use,
                            member.get("applicability") or use_applicability.get(candidate["library_identity"]["permanent_object_id"]),
                            context, coverage_binder)
                        candidate_selections,candidate_selection_gaps,terminal_required=selections_for(candidate)
                        item = prepare_slot(binding=candidate, observation=packet["observation"], profile=candidate_profile,
                            use=candidate_use, views=candidate_views, scope=choice_scope, context=context, schedule_adapter=schedule_adapter,
                            applicability=candidate_applicability, supplemental_use=supplemental_use if
                                candidate["imported_record_ref"] == binding["imported_record_ref"] and binding["canonical_slot_id"] == "external_wall_exterior_finish" else None,
                            native_inputs=native_inputs, reference_recipe_estimate=((context_view or {}).get('context') or {}).get('reference_recipe_estimate',False),
                            preparation_selections=candidate_selections, source_limited_terminal_required=terminal_required)
                        item['ENV_reasons'].extend(candidate_selection_gaps)
                    except (ValueError,KeyError,TypeError) as error:
                        if native_inputs is None:raise
                        item=unresolved_slot(candidate['canonical_slot_id'],['COMPONENT_CANDIDATE_SOURCE_LOCAL_GAP:'+str(error)],candidate)
                    item["candidate_source_key"] = key
                    item['reference_recipe_estimate_adopted']=((context_view or {}).get('context') or {}).get('reference_recipe_estimate',False)
                    members.append(item)
                need(digest(source_identity(binding)) in seen, "CURRENT_MEMBER_MISSING_FROM_FORMAL_CANDIDATE_POOL")
                prepared_slot["candidate_source_key"] = digest(source_identity(binding))
                prepared_slot["candidate_pool"] = {"pool_ref": copy.deepcopy(pool["pool_ref"]), "members": members,
                    "selection": copy.deepcopy(pool.get("selection")),
                    "display_envelope_policy_ref": copy.deepcopy(pool.get("display_envelope_policy_ref"))}
        except (ValueError, KeyError, TypeError) as error:
            if not allow_incomplete:
                raise
            prepared_slot = unresolved_slot(binding["canonical_slot_id"], ["SOURCE_PREPARATION_LOCAL_GAP:" + str(error)], binding)
        prepared_slot['reference_recipe_estimate_adopted']=((context_view or {}).get('context') or {}).get('reference_recipe_estimate',False)
        slots.append(prepared_slot)
    if allow_incomplete:
        found = {slot["slot_id"] for slot in slots}
        for slot_id in expected_slots:
            if slot_id not in found:
                slots.append(unresolved_slot(slot_id, (binding_gaps or {}).get(slot_id, ["MATERIAL_BINDING_NOT_RESOLVED"])))
    from .preparation_bindings import PROJECT_CHOICE_BINDING_VERSION
    return {"schema_version": "mas-canonical-scientific-input/1.0", "lifetime_preparation_version": SERVICE_LIFE_PREPARATION_VERSION,
        "project_choice_binding_version": PROJECT_CHOICE_BINDING_VERSION,
        "native_ENV_preparation_version": NATIVE_ENV_PREPARATION_VERSION,
        "ECO_dependency_semantics": ECO_DEPENDENCY_SEMANTICS,
        "ECO_attribution_version": ECO_ATTRIBUTION_VERSION,
        "scope": scope, "capture": copy.deepcopy(packet),
        "project_context": calculation_context(context_view), "scenario": copy.deepcopy(scenario), "ENV_context": context,
        **({'project_choice_projection':copy.deepcopy(preparation_choice_projection)} if preparation_choice_projection is not None else {}),
        "slots": slots, "pool_id": provider.pool_id, "formal_search_runtime_enabled": False, "LLM_calls": 0}


def calculation_context(view):
    """Keep the complete saved revision, not its unselected UI option inventories."""
    display_only = {'source_preparation_options', 'assessment_scenario_options',
                    'building_scaffold_options', 'lifecycle_event_scope_options'}
    return copy.deepcopy({key:value for key,value in view.items() if key not in display_only})


def unresolved_slot(slot_id, reasons, binding=None):
    """A local input gap is never a scientific zero or a qualified source."""
    return {"slot_id": slot_id, "binding": copy.deepcopy(binding or {}), "source_state": "unresolved",
        "native_quantity": None, "ENV_input": {"status":"not_prepared","object_sha256":None,
            "replacement_schedule":{"status":"unknown","events":None,"reason_codes":list(reasons)}},
        "ENV_reasons": list(reasons),
        "ECO": {"status": "unknown", "value_lexeme": None, "unit": "EUR", "reason_codes": list(reasons)},
        "source_field_views": [], "source_Use": None, "physical_profile": {}, "source_SOC": None,
        "dimension_comparison": {"status": "unknown", "actual_native_width": None, "reason_codes": list(reasons)},
        "use_applicability": {"ENV": False, "ECO": False}, "initial_service_projection": None}



def prepare_candidate_design_slot(slot,*,profile,proof):
    """Adopted candidate estimate; retain the complete original native observation."""
    from .canonical_source_fields import source_thickness
    need(proof['registered_source_thickness']==source_thickness(profile['physical_profile'])
        and proof['selected_binding']==slot['binding'],'CANDIDATE_DESIGN_SOURCE_SPECIFICATION_CHANGED')
    result=copy.deepcopy(slot);obj=copy.deepcopy(slot['ENV_input']);volume=proof['volume']
    component=proof.get('execution_scope')=='component'
    env_quantity=proof.get('ENV_quantity') if component else volume
    evidence='candidate-design-quantity-sha256:'+digest(proof)
    obj['record_grain']='one_bim_material_slot_instance';obj['slot_id']=slot['slot_id']
    obj['candidate_design_quantity']=copy.deepcopy(proof)
    if env_quantity is not None:
        flow=obj['quantity_reconciliation']['declared_reference_flow']
        need(env_quantity['unit']==flow['unit'],'CANDIDATE_DESIGN_SOURCE_QUANTITY_UNIT_MISMATCH')
        obj['quantity_reconciliation']={'schema_version':'mas-quantity-reconciliation/1.0',
            'declared_reference_flow':copy.deepcopy(flow),'conversion_route':'identity','parameters':[],
            'source_quantity':{'value':env_quantity['value'],'unit':env_quantity['unit'],'evidence_id':evidence},
            'converted_quantity':{'value':env_quantity['value'],'unit':env_quantity['unit'],'evidence_id':evidence},
            'declared_unit_count':float(number(env_quantity['lexeme'])/number(flow['value']))}
        if env_quantity['unit'] in ('kg','t'):
            for key in ('source_quantity','converted_quantity'):
                obj['quantity_reconciliation'][key].update(
                    physical_state=env_quantity['physical_state'],origin=copy.deepcopy(env_quantity['origin']))
    else:
        # A baseline product's mass is not the replacement candidate's quantity.
        obj['quantity_reconciliation']={'status':'unavailable',
            'declared_reference_flow':copy.deepcopy(obj['quantity_reconciliation'].get('declared_reference_flow')),
            'reason':'CANDIDATE_SOURCE_SPECIFIC_QUANTITY_REQUIRED'}
    obj['quantity_basis']={'source_grain':'candidate_design_component_slot' if component else 'candidate_design_layer_instance','document_id':obj['document_id'],
        'element_id':obj['element_id'],'material_id':obj['material_id'],'slot_id':slot['slot_id'],
        'source_quantity_evidence_id':evidence,'allocation':'explicit_candidate_design_component_slot' if component else 'explicit_candidate_design_layer',
        'quantity_class':'candidate_design_estimate','method_ref':copy.deepcopy(proof['method_ref'])}
    obj.pop('object_sha256');result['ENV_input']=seal(obj,'object_sha256')
    result['ENV_reasons']=[r for r in slot['ENV_reasons'] if r not in ('ACTUAL_NATIVE_THICKNESS_OUTSIDE_EXACT_QUALIFIED_SOURCE_APPLICATION',
        'ACTUAL_NATIVE_GLAZING_BUILD_UP_OUTSIDE_EXACT_QUALIFIED_SOURCE_APPLICATION')
        and not (component and env_quantity is not None and r=='COMPONENT_NATIVE_ENV_QUANTITY_UNAVAILABLE')
        and not (proof.get('candidate_mass_choice') is not None and r=='ACCEPTED_PRODUCT_MASS_INPUT_BINDING_REQUIRED')]
    if env_quantity is None:
        result['ENV_reasons'].append('CANDIDATE_SOURCE_SPECIFIC_QUANTITY_REQUIRED')
    result['dimension_comparison']={**copy.deepcopy(slot['dimension_comparison']),
        'status':'applicable_candidate_design_estimate','candidate_design_thickness_si':copy.deepcopy(proof['thickness_si']),
        'actual_native_comparison_status':slot['dimension_comparison']['status']}
    missing_igu=IGU_DECLARATION_REQUIRED in result['ENV_reasons']
    cost={'status':'unknown','value_lexeme':None,'unit':'EUR',
        'reason_codes':[IGU_DECLARATION_REQUIRED if missing_igu else
            slot['use_applicability'].get('ECO_reason','CURRENT_INSTALLED_SERVICE_USE_NOT_QUALIFIED')]}
    if slot['use_applicability'].get('ECO') is True and not missing_igu:
        from .canonical_initial_source import normalize_initial_cost_source
        net_context=slot.get('initial_cost_net_context') if 'initial_cost_net_context' in slot else (
            slot.get('ECO',{}).get('cost_input',{}).get('source',{}).get('research_net_context'))
        quote_context=((slot.get('ECO') or {}).get('glazing_quote_area') or {}).get('research_quote_condition')
        if quote_context is not None:
            from .glazing_quote_context import KIND, match_area
            need(all(quote_context.get(key)==slot['binding'][key] for key in
                ('imported_record_ref','qualified_Use_ref','library_identity'))
                and quote_context.get('quote_sha256')==digest(profile['complete_installed_service'])
                and any(row.get('kind')==KIND and row.get('selection_ref')==quote_context.get('project_selection_ref')
                    for row in slot.get('project_preparation_bindings',[])),
                'CANDIDATE_QUOTE_CONTEXT_EXACT_SAVED_PRODUCT_USE_REQUIRED')
            if (slot['dimension_comparison']['status']!='applicable'
                    or not match_area(slot['native_quantity'],quote_context['net_glazing_unit_area'])):
                quote_context=None
        adopted = slot.get('adopted_package_initial_service', {})
        package_net = net_context is not None and 'declaration' in net_context
        if package_net:
            package_ref = slot['ENV_input']['C_coverage']['package_declaration_ref']
            need(net_context['declaration'] == adopted.get('early_design_initial_cost')
                 and net_context['project_selection_ref'] == package_ref
                 and package_ref['record_ref'] == slot['binding']['imported_record_ref']
                 and package_ref['use_id'] == slot['binding']['qualified_Use_ref']['use_id'],
                 'CANDIDATE_PACKAGE_NET_DECLARATION_CHANGED')
        elif net_context is not None:
            need(all(net_context.get(key)==slot['binding'][key] for key in
                ('imported_record_ref','qualified_Use_ref','library_identity')) and
                any(row.get('kind')=='research_net_price' and row.get('selection_ref')==net_context.get('project_selection_ref')
                    for row in slot.get('project_preparation_bindings',[])),
                'CANDIDATE_NET_CONTEXT_EXACT_SAVED_PRODUCT_USE_REQUIRED')
        normalized=normalize_initial_cost_source(profile,
            reference_recipe_estimate=bool(slot.get('reference_recipe_estimate_adopted') or
                (adopted.get('initial_fixed_recipe_quote') and proof['registered_source_thickness'] is not None)),
            effective_net_context=net_context)
        if net_context is not None and not package_net and normalized['status']=='prepared':
            billing_unit=normalized['source']['quantity_unit']
            original_billing=(slot.get('native_quantity') or {}).get('area' if billing_unit=='m2' else 'volume') or {}
            original_amount=original_billing.get('si',original_billing)
            design_amount=proof['reference_area']['value_lexeme'] if billing_unit=='m2' else volume['lexeme']
            if (slot['dimension_comparison']['status']!='applicable'
                    or original_amount.get('unit')!=billing_unit
                    or original_amount.get('lexeme',original_amount.get('value_lexeme')) is None
                    or not quantities_agree(original_amount.get('lexeme',original_amount.get('value_lexeme')),design_amount)):
                normalized={'status':'unknown','reason_codes':['CANDIDATE_NET_CONTEXT_NEW_QUANTITY_OR_SPECIFICATION_CHOICE_REQUIRED']}
        quote_area=None
        if normalized['status']=='prepared':
            unit=normalized['source']['quantity_unit']
            need(unit in ('m2','m3'),'CANDIDATE_DESIGN_EXISTING_BILLING_UNIT_REQUIRED')
            quantity=proof['reference_area']['value_lexeme'] if unit=='m2' else volume['lexeme']
            quote_area=_glazing_quote_area(profile,slot['binding'],unit,quantity,quote_context,
                                          package_area_rule=adopted.get('initial_glazing_net_area'))
            if quote_area is not None and quote_area['reason'] is not None:
                normalized={'status':'unknown','reason_codes':[quote_area['reason']]}
            elif unit!='m2' and (slot.get('native_quantity') or {}).get('grain')=='window_glazing_assembly_declared_native_parameter':
                normalized={'status':'unknown','reason_codes':['GLAZING_QUOTE_REQUIRES_NET_AREA_PER_GLAZING_UNIT']}
        if normalized['status']=='prepared':
            source={**normalized['source'],'source_refs':[source_ref(slot['binding'])]}
            if quote_context is not None:
                source['glazing_quote_research_condition']=copy.deepcopy(quote_context)
            ident=slot['binding']['current_slot_instance_id']
            cost={'status':'prepared','value_lexeme':None,'unit':'EUR','event_year':0,'price_statistic':normalized['source'].get('source_amount_field','Mittel'),'tax_basis':'NET',
                'cost_input':{'service':{'service_line_id':ident+':initial-installation','charge_key':ident+':initial-installation',
                    'operation':'initial_installation','quantity':{'source_refs':[{'candidate_design_quantity_sha256':digest(proof)}]}},
                    'source':source,'billing_quantity_lexeme':quantity},
                'billing_quantity_class':'candidate_design_estimate','permitted_service_use':copy.deepcopy(slot['use_applicability']),
                'source_price':copy.deepcopy(normalized['source_price_field']),'reason_codes':[]}
        else:cost['reason_codes']=normalized['reason_codes']
        if quote_area is not None:cost['glazing_quote_area']=quote_area
    result['ECO']=cost
    result['initial_service_projection']={'status':'unknown','missing_fields':['OPTIONAL_INITIAL_OBJECTIVE_ONLY_NOT_FULL_LCC']}
    return result
