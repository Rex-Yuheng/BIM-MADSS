"""Evaluate native ENV modules with B4 owned by the MAS shared schedule/kernel."""
from __future__ import annotations
import copy
import hashlib
import json
from typing import Any
MODULES = ('A1-A3', 'B4', 'C3', 'C4')
SOURCE_MODULES = ('A1-A3', 'C3', 'C4')
GRAINS = {'one_bim_material_slot_instance': 'material_slot_instance',
    'per_instance_wall_material_aggregate': 'wall_material_aggregate',
    'per_instance_element_material_aggregate': 'element_material_aggregate',
    'per_instance_window_glazing_declared_native_parameter':'window_glazing_single_pane_declared_native_parameter',
    'per_instance_window_glazing_assembly_declared_native_parameter':'window_glazing_assembly_declared_native_parameter'}
AGGREGATE_GRAINS = GRAINS.keys() - {'one_bim_material_slot_instance'}
DECLARED_FLOW_GRAINS = AGGREGATE_GRAINS - {'per_instance_wall_material_aggregate'}
GLAZING_ASSEMBLY_GRAIN = 'per_instance_window_glazing_assembly_declared_native_parameter'
UNIT = 'kgCO2eq'
SCHEMA = 'mas-shared-env-evaluator/1.0'
MISSING = {'unknown', 'not_declared', 'not_assessed', 'unavailable'}
NO_GRANTS = {'scientific_ready': False, 'release_admitted': False, 'current_activation': False, 'production_consumption_allowed': False, 'formal_search_runtime_enabled': False, 'llm_calls': 0}

class CandidateRefusal(ValueError):

    def __init__(self, code: str):
        self.code = code
        super().__init__(code)

def need(ok: bool, code: str) -> None:
    if not ok:
        raise CandidateRefusal(code)

def canonical(value: Any) -> bytes:
    return json.dumps(value, sort_keys=True, ensure_ascii=False, allow_nan=False, separators=(',', ':')).encode('utf-8')

def digest(value: Any) -> str:
    return hashlib.sha256(canonical(value)).hexdigest()

def seal(value: dict, field: str) -> dict:
    core = copy.deepcopy(value)
    need(field not in core, 'HASH_FIELD_ALREADY_PRESENT')
    return {**core, field: digest(core)}

def verify(value: dict, field: str) -> None:
    need(type(value) is dict and field in value, 'HASH_BOUND_INPUT_REQUIRED:' + field)
    need(value[field] == digest({k: v for k, v in value.items() if k != field}), 'HASH_DRIFT:' + field)

def text(value: Any, field: str) -> str:
    need(type(value) is str and bool(value.strip()), 'TEXT_REQUIRED:' + field)
    return value

def source_ref(ref):
    need(type(ref) is dict, 'SOURCE_REFERENCE_REQUIRED')
    schema = ref.get('schema_version')
    if schema == 'mas-canonical-pool-source-reference/1.0':
        record = ref.get('record_ref')
        need(type(record) is dict and set(record) == {'producer_domain', 'source_schema_version', 'permanent_id', 'record_version', 'sha256'}, 'EXACT_CANONICAL_POOL_RECORD_REFERENCE_REQUIRED')
        for key in ('producer_domain', 'source_schema_version', 'permanent_id', 'record_version'):
            text(record.get(key), key)
        sha = record.get('sha256')
        text(ref.get('source_profile_id'), 'source_profile_id')
        text(ref.get('field_pointer'), 'field_pointer')
    elif schema == 'mas-retained-scoped-source-reference/1.0':
        document = ref.get('source_document_ref')
        need(type(document) is dict and type(document.get('bytes')) is int and (document['bytes'] > 0), 'EXACT_RETAINED_SOURCE_DOCUMENT_REQUIRED')
        text(document.get('relative_path'), 'source_document_relative_path')
        text(ref.get('review_id'), 'review_id')
        text(ref.get('source_locator'), 'source_locator')
        sha = document.get('sha256')
    else:
        need(False, 'EXPLICIT_CANONICAL_OR_RETAINED_SOURCE_REFERENCE_REQUIRED')
    need(type(sha) is str and len(sha) == 64 and all((c in '0123456789abcdef' for c in sha)), 'SOURCE_CONTENT_SHA_REQUIRED')

def project_context_ref(ref: Any) -> None:
    """Project scenario provenance is MAS evidence, never a COL release."""
    need(type(ref) is dict and ref.get('evidence_kind') == 'mas_project_context', 'MAS_PROJECT_CONTEXT_EVIDENCE_REQUIRED')
    text(ref.get('record_id'), 'project_context_record_id')
    need(type(ref.get('bytes')) is int and ref['bytes'] > 0, 'PROJECT_CONTEXT_BYTES_REQUIRED')
    sha = ref.get('sha256')
    need(type(sha) is str and len(sha) == 64 and all((c in '0123456789abcdef' for c in sha)), 'PROJECT_CONTEXT_SHA_REQUIRED')
    need('release_id' not in ref and 'member_record_id' not in ref, 'PROJECT_CONTEXT_MUST_NOT_IMPERSONATE_CONSTRUCTION_RELEASE')

def schedule_provenance_ref(ref: Any) -> None:
    """A derived schedule is MAS evidence; its RSL source remains COL-owned."""
    need(type(ref) is dict and ref.get('evidence_kind') == 'mas_replacement_schedule', 'MAS_REPLACEMENT_SCHEDULE_PROVENANCE_REQUIRED')
    text(ref.get('record_id'), 'schedule_provenance_record_id')
    need(type(ref.get('bytes')) is int and ref['bytes'] > 0, 'SCHEDULE_PROVENANCE_BYTES_REQUIRED')
    sha = ref.get('sha256')
    need(type(sha) is str and len(sha) == 64 and all((c in '0123456789abcdef' for c in sha)), 'SCHEDULE_PROVENANCE_SHA_REQUIRED')
    need('release_id' not in ref and 'member_record_id' not in ref, 'MAS_SCHEDULE_MUST_NOT_IMPERSONATE_CONSTRUCTION_RELEASE')

def total(values: list[float], *, kernel) -> float:
    value = 0.0
    for item in values:
        value = kernel._working(value + item, field='module_event_accumulation', operation='ordered_float_sum', unit=UNIT)
    return kernel._round12(value, field='module_event_accumulation', unit=UNIT, nonzero=value != 0)

def validate_context(context: dict) -> None:
    verify(context, 'context_sha256')
    need(context.get('schema_version') == SCHEMA, 'CANDIDATE_CONTEXT_SCHEMA')
    need(context.get('workflow_path') == 'shared_env_assessment' and type(context.get('assessment_session_id')) is str and bool(context['assessment_session_id']), 'EXACT_UNIFIED_ASSESSMENT_SESSION_REQUIRED')
    need(context.get('assessment_grain') in GRAINS, 'EXPLICIT_SUPPORTED_ASSESSMENT_GRAIN_REQUIRED')
    for name in ('case_id', 'snapshot_id', 'project_context_id', 'method_id', 'scenario_id'):
        text(context.get(name), name)
    period = context.get('study_period_years')
    need(type(period) is int and period == 50, 'EXPLICIT_CURRENT_50_YEAR_PROJECT_PERIOD_REQUIRED')
    need(context.get('initial_state') == 'new_build_entering_service_at_year_0', 'EXPLICIT_NEW_BUILD_YEAR_ZERO_CONTEXT_REQUIRED')
    need(context.get('end_of_study_scenario') == 'modeled_retirement_of_remaining_product_not_exact_RSL', 'EXPLICIT_SUPPORTED_END_OF_STUDY_SCENARIO_REQUIRED')
    project_context_ref(context.get('project_context_ref'))
    need(context.get('included_modules') == list(MODULES), 'EXPLICIT_SELECTED_MODULES_REQUIRED')
    need(context.get('quantity_method') in ('declared_flow_count_times_factor', 'native_volume_times_intensity'), 'EXPLICIT_QUANTITY_METHOD_REQUIRED')
    if context['assessment_grain'] in DECLARED_FLOW_GRAINS:
        need(context['quantity_method']=='declared_flow_count_times_factor',
             'COMPONENT_NATIVE_DECLARED_FLOW_METHOD_REQUIRED')
    need(context.get('C_module_policy') == 'at_least_one_applicable_module_source_resolved' and context.get('replacement_source_rule') == 'A1-A3_plus_selected_C_modules' and ('replacement_source_modules' not in context), 'EXPLICIT_C3_OR_C4_SELECTION_POLICY_REQUIRED')
    need(context.get('replacement_quantity_rule') == 'full_like_for_like_initial_quantity' and context.get('event_factor_rule') == 'explicit_same_selected_factors_each_event', 'EXPLICIT_QUANTITY_AND_FACTOR_REUSE_SCOPE_REQUIRED')

def derive_event_years_candidate(service_life: dict, period: int) -> list | None:
    """Reuse independent adapter exact/lower-bound algorithm, with no defaults.

    Lower-bound evidence covering the entire window proves an empty schedule;
    it never becomes an exact RSL. This helper grants no review/admission.
    """
    need(type(service_life) is dict, 'EXPLICIT_SERVICE_LIFE_REQUIRED')
    kind = service_life.get('value_kind')
    if kind == 'unknown':
        need(service_life.get('exact_years') is None and service_life.get('minimum_years') is None, 'UNKNOWN_SERVICE_LIFE_CANNOT_HAVE_VALUE')
        return None
    source_ref(service_life.get('source_ref'))
    if kind == 'exact_years':
        years = service_life.get('exact_years')
        need(type(years) is int and years > 0 and (service_life.get('minimum_years') is None), 'EXACT_SERVICE_LIFE_SHAPE')
        return list(range(years, period, years))
    need(kind == 'lower_bound_inclusive_years' and service_life.get('exact_years') is None, 'SERVICE_LIFE_KIND_REQUIRED')
    minimum = service_life.get('minimum_years')
    need(type(minimum) is int and minimum > 0, 'LOWER_BOUND_SERVICE_LIFE_SHAPE')
    return [] if minimum >= period else None

def validate_schedule(schedule: dict, context: dict, object_id: str) -> tuple[list, str | None]:
    verify(schedule, 'schedule_sha256')
    need(schedule.get('context_sha256') == context['context_sha256'] and schedule.get('object_id') == object_id, 'SCHEDULE_IDENTITY_MISMATCH')
    text(schedule.get('schedule_id'), 'schedule_id')
    initial_cohort = text(schedule.get('initial_cohort_id'), 'initial_cohort_id')
    expected_years = derive_event_years_candidate(schedule.get('service_life'), context['study_period_years'])
    status = schedule.get('status')
    if status in MISSING:
        need(schedule.get('events') is None, 'UNKNOWN_SCHEDULE_CANNOT_SUPPLY_EVENTS')
        text(schedule.get('reason'), 'schedule_reason')
        return ([], schedule['reason'])
    need(status == 'complete', 'SCHEDULE_STATUS_INVALID')
    schedule_provenance_ref(schedule.get('source_ref'))
    need(expected_years is not None, 'COMPLETE_SCHEDULE_REQUIRES_DETERMINATE_SERVICE_LIFE')
    events = schedule.get('events')
    need(type(events) is list, 'SCHEDULE_EVENTS_REQUIRED')
    ids, years, cohorts = (set(), set(), {initial_cohort})
    current_cohort = initial_cohort
    for event in events:
        need(type(event) is dict, 'EVENT_REQUIRED')
        ident = text(event.get('event_id'), 'event_id')
        year = event.get('year')
        need(type(year) in (int, float) and 0 < year < context['study_period_years'], 'EVENT_OUTSIDE_EXPLICIT_PERIOD')
        need(ident not in ids and year not in years, 'DUPLICATE_REPLACEMENT_EVENT')
        ids.add(ident)
        years.add(year)
        need(event.get('retired_cohort_id') == current_cohort, 'RETIRED_COHORT_CHAIN_MISMATCH')
        current_cohort = text(event.get('replacement_cohort_id'), 'replacement_cohort_id')
        need(current_cohort not in cohorts, 'COHORT_CANNOT_BE_REPLACED_TWICE')
        cohorts.add(current_cohort)
    need([event['year'] for event in events] == sorted(years), 'EVENTS_MUST_BE_ORDERED')
    need([event['year'] for event in events] == expected_years, 'SCHEDULE_SERVICE_LIFE_EVENT_DRIFT')
    need(schedule.get('final_cohort_id') == current_cohort, 'FINAL_REMAINING_COHORT_MISMATCH')
    return (events, None)

def pending_terminal_scenarios(factors, selected, coverage):
    available = [module for module in ('C3', 'C4') if factors[module].get('status') == 'available']
    if len(available) != 1:
        return []
    pending = [factors[module]['reason'] for module in ('C3', 'C4') if factors[module].get('status') == 'unavailable'
        and factors[module].get('reason') == 'SOURCE_MODULE_SCENARIO_SELECTION_REQUIRED:' + module]
    if (pending and selected == available and coverage.get('process_relationship') in ('mutually_exclusive', 'duplicate')
            and coverage.get('project_selection_ref') and coverage.get('source_declaration_refs')
            and coverage.get('source_scenario') and coverage.get('selection_reason')):
        source_ref(coverage.get('source_selection_ref'))
        return []
    return pending


def resolve_C_coverage(obj: dict) -> dict:
    """Validate the source-provided C selection; never choose or zero-fill it."""
    selected = obj.get('selected_C_modules')
    need(type(selected) is list and selected in ([], ['C3'], ['C4'], ['C3', 'C4']), 'EXPLICIT_ORDERED_SELECTED_C_MODULES_REQUIRED')
    declared = obj.get('C_coverage')
    need(type(declared) is dict, 'EXPLICIT_C_COVERAGE_REQUIRED')
    factors = obj.get('factors')
    need(type(factors) is dict and all((type(factors.get(m)) is dict for m in ('C3', 'C4'))), 'TYPED_C_MODULE_FACTORS_REQUIRED')
    if 'package_declaration_ref' in declared:
        ref = declared['package_declaration_ref']
        need(declared['selected_C_modules'] == selected and all(
            factors[m].get('source_ref', {}).get('record_ref') == ref['record_ref']
            and factors[m].get('status') == 'available' for m in selected),
            'FROZEN_TERMINAL_OPERAND_REFERENCE_CHANGED')
        return copy.deepcopy(declared)
    pending = pending_terminal_scenarios(factors, selected, declared)
    if pending:
        raise CandidateRefusal(pending[0])
    available = [m for m in ('C3', 'C4') if factors[m].get('status') == 'available']
    need(all((m in available for m in selected)), 'SELECTED_C_MODULE_NOT_AVAILABLE')
    relation = declared.get('process_relationship')
    unselected = declared.get('unselected_C_module_status')
    if unselected is not None:
        need(relation == 'single' and len(selected) == 1 and available == selected
             and unselected == {m:'not_declared' for m in ('C3', 'C4') if m not in selected}
             and all(factors[m].get('status') == state for m, state in unselected.items()),
             'TERMINAL_SOURCE_LIMITED_COVERAGE_CHANGED')
        text(declared.get('coverage_limitation'), 'C_source_coverage_limitation')
    package_ref = declared.get('package_operand_ref')
    if package_ref is not None:
        source_ref(package_ref)
        binding = declared.get('source_selection_ref') or {}
        need(package_ref.get('schema_version') == 'mas-canonical-pool-source-reference/1.0'
             and package_ref == {**binding, 'field_pointer': binding.get('field_pointer','') + '/C_coverage'}
             and selected == available == ['C3','C4'] and relation == 'distinct'
             and declared.get('source_declaration_refs')
             and all(all(factors[m]['source_ref'].get(k) == package_ref[k]
                         for k in ('record_ref','source_profile_id')) for m in selected),
             'PACKAGE_TERMINAL_OPERAND_BINDING_CHANGED')
    elif len(available) == 0:
        need(not selected and relation == 'unavailable', 'NO_AVAILABLE_C_REQUIRES_UNAVAILABLE_COVERAGE')
    elif (len(available) == 1 and unselected is None and not
          (relation in ('mutually_exclusive', 'duplicate') and declared.get('project_selection_ref') and declared.get('source_declaration_refs'))):
        need(selected == available and relation == 'single', 'SINGLE_AVAILABLE_C_MUST_BE_SELECTED')
    elif relation == 'distinct':
        need(selected == ['C3', 'C4'], 'DISTINCT_APPLICABLE_C_PROCESSES_MUST_BOTH_BE_INCLUDED')
    elif relation == 'single':
        # An available source value is not necessarily an adopted terminal process.
        selection = declared.get('project_selection_ref')
        need(len(selected) == 1 and type(selection) is dict and bool(selection)
             and bool(declared.get('source_declaration_refs')), 'EXPLICIT_PROJECT_TERMINAL_SELECTION_REQUIRED')
        source_ref(declared.get('source_selection_ref'))
        text(declared.get('source_scenario'), 'selected_source_scenario')
        scenarios = declared.get('source_factor_scenarios')
        need(type(scenarios) is dict and set(scenarios) == {'C3', 'C4'}, 'EXPLICIT_PROJECT_TERMINAL_SELECTION_REQUIRED')
        text(declared.get('selection_reason'), 'C_source_selection_reason')
        need(all(factors[m].get('project_selection_ref') == selection
                 and factors[m].get('source_ref') == declared['source_selection_ref']
                 and factors[m].get('source_scenario') == scenarios[m] for m in available),
             'TERMINAL_SELECTION_FACTOR_BINDING_CHANGED')
    else:
        need(relation in ('mutually_exclusive', 'duplicate') and len(selected) == 1, 'C_SOURCE_RELATION_OR_SELECTION_UNRESOLVED')
        source_ref(declared.get('source_selection_ref'))
        text(declared.get('selection_reason'), 'C_source_selection_reason')
    coverage = {'selected_C_modules': list(selected), 'process_relationship': relation, 'module_coverage': {m: {'selected': m in selected, 'source_status': factors[m].get('status')} for m in ('C3', 'C4')}}
    for key in ('selection_reason', 'source_selection_ref', 'source_scenario',
                'source_factor_scenarios', 'project_selection_ref', 'source_declaration_refs',
                'unselected_C_module_status', 'coverage_limitation','package_operand_ref'):
        if key in declared:
            coverage[key] = copy.deepcopy(declared[key])
    return coverage

def C_coverage_comparison_key(context: dict, coverage: dict) -> str:
    """Scope semantics for grouping, independent of each member's source pin."""
    key = {'context_sha256': context['context_sha256'], 'method_id': context['method_id'], 'scenario_id': context['scenario_id'], 'end_of_study_scenario': context['end_of_study_scenario'], 'assessment_grain': context['assessment_grain'], 'unit': UNIT, 'quantity_method': context['quantity_method'], 'selected_C_modules': coverage['selected_C_modules'], 'module_coverage': coverage['module_coverage'], 'process_relationship': coverage['process_relationship']}
    if 'unselected_C_module_status' in coverage:
        key['unselected_C_module_status'] = coverage['unselected_C_module_status']
    return digest(key)

def terminal_coverage_identity(context: dict, obj: dict, coverage: dict) -> dict:
    """Coverage binds source states and scenario, never only module names."""
    reasons = {'single': 'single_available_C_module_other_retains_source_status', 'distinct': 'both_applicable_distinct_processes_included', 'unavailable': 'no_applicable_C_module_available'}
    result = {**copy.deepcopy(coverage), 'source_status': {m: obj['factors'][m]['status'] for m in ('C3', 'C4')}, 'selection_reason': coverage.get('selection_reason') or reasons.get(coverage['process_relationship']), 'method_id': context['method_id'], 'scenario_id': context['scenario_id'], 'end_of_study_scenario': context['end_of_study_scenario'], 'source_scenario_binding': {m: {k: obj['factors'][m].get(k) for k in ('source_ref', 'scenario_id', 'method_id', 'source_module', 'reason')} for m in ('C3', 'C4')}}
    return {**result, 'scope_hash': digest(result)}

def C_selection_source_and_scenario_hash(context: dict, obj: dict, coverage: dict) -> str:
    return digest(terminal_coverage_identity(context, obj, coverage))

def color_scope_identity(context: dict, terminal: dict) -> str:
    return digest({'context_sha256': context['context_sha256'], 'terminal_scope_hash': terminal['scope_hash']})

def B4_condition_identity(context: dict, obj: dict, coverage: dict) -> dict:
    """Selection/coverage are mandatory dependencies, including future caches."""
    return {'context_sha256': context['context_sha256'], 'object_id': obj['object_id'], 'schedule_sha256': obj['replacement_schedule']['schedule_sha256'], 'selected_C_modules': coverage['selected_C_modules'], 'C_coverage_sha256': digest(coverage), 'C_selection_source_and_scenario_hash': C_selection_source_and_scenario_hash(context, obj, coverage), 'quantity_reconciliation': obj['quantity_reconciliation'], 'quantity_basis': obj['quantity_basis'], 'selected_source_factors': {m: obj['factors'][m] for m in ('A1-A3', *coverage['selected_C_modules'])}}

def evaluate_shared_object_candidate(context: dict, obj: dict, *, kernel) -> dict:
    """One shared direct-kernel four-module result, independent of A/B route."""
    modules = MODULES
    context, obj = (copy.deepcopy(context), copy.deepcopy(obj))
    validate_context(context)
    verify(obj, 'object_sha256')
    design = None
    if obj.get('candidate_design_quantity') is not None:
        from .candidate_quantities import validate_design_object
        design = validate_design_object(context, obj)
    object_id = text(obj.get('object_id'), 'object_id')
    need(obj.get('context_sha256') == context['context_sha256'], 'OBJECT_CONTEXT_MISMATCH')
    grain = obj.get('record_grain')
    need((grain == context['assessment_grain'] or design is not None and grain == 'one_bim_material_slot_instance'
        and context['assessment_grain'] in AGGREGATE_GRAINS)
        and grain in GRAINS, 'OBJECT_GRAIN_MISMATCH')
    for field in ('document_id', 'element_id', 'material_id'):
        text(obj.get(field), field)
    reconciliation = kernel.reconcile_quantity(obj.get('quantity_reconciliation') or {})
    if context['assessment_grain'] == GLAZING_ASSEMBLY_GRAIN:
        need(reconciliation['conversion_route']=='identity' and reconciliation['source_quantity']['unit']=='m2'
             and reconciliation['computed_converted_quantity']['unit']=='m2',
             'GLAZING_ASSEMBLY_REQUIRES_ORIGINAL_NET_AREA')
    basis = obj.get('quantity_basis')
    need(type(basis) is dict and basis.get('source_grain') ==
        (('candidate_design_component_slot' if design.get('execution_scope')=='component' else 'candidate_design_layer_instance') if design is not None else GRAINS[grain]), 'SOURCE_QUANTITY_GRAIN_CANNOT_BE_RELABELLED')
    need(all((basis.get(key) == obj[key] for key in ('document_id', 'element_id', 'material_id'))) and basis.get('source_quantity_evidence_id') == reconciliation['source_quantity']['evidence_id'], 'QUANTITY_BASIS_SOURCE_IDENTITY_MISMATCH')
    if design is not None:
        need(basis.get('slot_id') == obj['slot_id'] and basis.get('allocation') in
            ('explicit_candidate_design_layer','explicit_candidate_design_component_slot')
            and basis.get('quantity_class') == 'candidate_design_estimate' and basis.get('method_ref') == design['method_ref']
            and reconciliation['source_quantity']['value'] == design.get('ENV_quantity',design['volume'])['value'], 'CANDIDATE_DESIGN_QUANTITY_BASIS_CHANGED')
    elif grain == 'one_bim_material_slot_instance':
        text(obj.get('slot_id'), 'slot_id')
        need(basis.get('slot_id') == obj['slot_id'] and basis.get('allocation') == 'native_slot_quantity', 'NATIVE_SLOT_QUANTITY_BASIS_REQUIRED')
    else:
        need(basis.get('allocation') == 'not_allocated_to_layers' and 'slot_id' not in basis, 'AGGREGATE_QUANTITY_CANNOT_BE_ALLOCATED_TO_LAYERS')
    if context['quantity_method'] == 'native_volume_times_intensity':
        need(reconciliation['conversion_route'] == 'identity' and reconciliation['source_quantity']['unit'] == 'm3' and (reconciliation['computed_converted_quantity']['unit'] == 'm3'), 'NATIVE_VOLUME_METHOD_REQUIRES_ORIGINAL_VOLUME')
    events, schedule_missing = validate_schedule(obj.get('replacement_schedule'), context, object_id)
    schedule = obj['replacement_schedule']
    factors = copy.deepcopy(obj.get('factors'))
    need(type(factors) is dict and set(factors) == set(SOURCE_MODULES) | {'D'}, 'EXACT_TYPED_FACTOR_MODULE_SET_REQUIRED')
    coverage = resolve_C_coverage(obj)
    selected_C = coverage['selected_C_modules']
    included_modules = ['A1-A3', 'B4', *selected_C]
    terminal = terminal_coverage_identity(context, obj, coverage)

    def validate_factor(module: str, factor: dict) -> None:
        need(type(factor) is dict, 'FACTOR_OBJECT_REQUIRED:' + module)
        status = factor.get('status')
        if status in MISSING:
            need(factor.get('value') is None, 'MISSING_FACTOR_CANNOT_HAVE_VALUE:' + module)
            text(factor.get('reason'), 'factor_reason')
            return
        need(status == 'available', 'FACTOR_STATUS_INVALID:' + module)
        source_ref(factor.get('source_ref'))
        need(factor.get('source_module') == module and factor.get('indicator') == 'GWP-total' and (factor.get('unit') == UNIT), 'FACTOR_MODULE_INDICATOR_UNIT_MISMATCH:' + module)
        expected_raw_unit = 'kgCO2eq/m3' if context['quantity_method'] == 'native_volume_times_intensity' else 'kgCO2eq/declared_reference_flow'
        need(factor.get('raw_unit') == expected_raw_unit, 'EXPLICIT_RAW_FACTOR_BASIS_MISMATCH:' + module)
        need(factor.get('method_id') == context['method_id'] and factor.get('scenario_id') == context['scenario_id'], 'FACTOR_METHOD_SCENARIO_MISMATCH:' + module)
        flow = reconciliation['declared_reference_flow']
        need(factor.get('declared_reference_flow') == {'value': flow['value'], 'unit': flow['unit']}, 'FACTOR_REFERENCE_FLOW_MISMATCH:' + module)
        kernel._input_float(factor.get('value'), 'factor_value', unit=UNIT)
    for module in factors:
        try:
            validate_factor(module, factors[module])
        except ValueError as error:
            if module != 'D':
                raise
            factors[module] = {'status': 'unavailable', 'value': None, 'reason': 'D_LOCAL_REFUSAL:' + str(error)}
    reference_D = factors['D'] if factors['D']['status'] == 'available' else obj.get('unselected_source_D')
    source_D_reference = None
    if reference_D is not None and reference_D.get('source_dataset'):
        try:
            validate_factor('D', reference_D)
            source_D_reference = {**{key:copy.deepcopy(reference_D[key]) for key in ('source_value_lexeme',
                'source_ref','source_dataset','source_field_pointers','source_method_records','qualified_Use_ref')},
                'status':'available', 'unit':UNIT, 'declared_reference_flow':copy.deepcopy(reference_D['declared_reference_flow']),
                'source_scenario':reference_D.get('source_scenario'), 'included_in_cumulative':False,
                'selection_basis':'selected_source_factor' if reference_D is factors['D'] else 'uniquely_declared_source_reference_only'}
        except (ValueError, KeyError, TypeError):
            pass  # A refused documentary operand cannot affect A-C or the existing D event policy.
    if source_D_reference is None and factors['D']['status'] != 'available' and type(obj.get('declared_package_D')) is dict:
        source_D_reference = copy.deepcopy(obj['declared_package_D'])
    if factors['D']['status'] == 'available' and (context.get('module_D_occurrence_rule') != 'each_replacement_removal_and_final_remaining_product' or factors['D'].get('allocation_applicability') != 'explicitly_applicable_to_each_replacement_removal_and_final_remaining_product'):
        factors['D'] = {'status': 'unavailable', 'value': None, 'reason': 'D_EVENT_MAPPING_OR_APPLICABILITY_UNRESOLVED'}
    ledger, d_ledger, requests = ([], [], [])

    def line(owner: str, event_id: str, year: int | float, source_modules: tuple, cohort_id: str | None, replacement_cohort_id: str | None=None) -> dict:
        breakdown, missing = ([], [])
        for source_module in source_modules:
            factor = factors[source_module]
            if factor['status'] != 'available':
                missing.append({'source_module': source_module, 'status': factor['status'], 'reason': factor['reason']})
                continue
            try:
                if context['quantity_method'] == 'native_volume_times_intensity' and design is None:
                    value = kernel.calculate_native_volume_intensity_impact(assessment_purpose='per_instance_wall_material_aggregate_unnormalized_screening', native_project_volume=reconciliation['source_quantity']['value'], native_project_unit='m3', source_intensity_per_m3=factor['value'], source_intensity_unit=factor['raw_unit'], output_unit=UNIT)
                else:
                    value = kernel.calculate_indicator_impact(declared_unit_count=reconciliation['computed_declared_unit_count'], factor_value=factor['value'], indicator_unit=UNIT)
            except ValueError as error:
                if owner != 'D':
                    raise
                missing.append({'source_module': 'D', 'status': 'unavailable', 'reason': 'D_LOCAL_REFUSAL:' + str(error)})
                continue
            factor_cohort = replacement_cohort_id if owner == 'B4' and source_module == 'A1-A3' else cohort_id
            breakdown.append({'source_module': source_module, 'raw_factor': factor, 'cohort_id': factor_cohort, 'allocation_key': [object_id, factor_cohort, event_id, source_module, context['scenario_id']], 'quantity_reconciliation': reconciliation, 'value': value, 'unit': UNIT})
        value = None if missing else total([row['value'] for row in breakdown], kernel=kernel)
        return {'building_module_owner': owner, 'object_id': object_id, 'event_id': event_id, 'year': year, 'status': 'unknown' if missing else 'available', 'value': value, 'unit': UNIT, 'source_breakdown': breakdown, 'missing': missing}
    ledger.append(line('A1-A3', 'initial', 0, ('A1-A3',), schedule['initial_cohort_id']))
    if 'B4' in modules:
        for event in events:
            row = line('B4', event['event_id'], event['year'], ('A1-A3', *selected_C), event['retired_cohort_id'], event['replacement_cohort_id'])
            if not selected_C:
                row.update(status='unknown', value=None)
                row['missing'].append({'source_module': 'C3_or_C4', 'status': 'unknown', 'reason': 'NO_APPLICABLE_C_MODULE_FOR_REPLACEMENT_RETIREMENT'})
            ledger.append(row)
        for module in ('C3', 'C4'):
            if module not in selected_C:
                ledger.append({'building_module_owner': module, 'object_id': object_id, 'event_id': 'final_remaining_product', 'year': context['study_period_years'], 'status': factors[module]['status'] if factors[module]['status'] != 'available' else 'not_selected_source_resolved', 'value': None, 'unit': UNIT, 'source_breakdown': [], 'missing': [], 'included_in_cumulative': False, 'reason': factors[module].get('reason') or 'SOURCE_RESOLVED_C_SELECTION'})
                continue
            row = line(module, 'final_remaining_product', context['study_period_years'], (module,), schedule.get('final_cohort_id'))
            if schedule_missing:
                row.update(status='unknown', value=None)
                row['missing'].append({'source_module': module, 'status': 'unknown', 'reason': 'FINAL_COHORT_UNRESOLVED:' + schedule_missing})
            ledger.append(row)
    for event in events:
        d_ledger.append(line('D', event['event_id'], event['year'], ('D',), event['retired_cohort_id']))
    d_ledger.append(line('D', 'final_remaining_product', context['study_period_years'], ('D',), schedule.get('final_cohort_id')))
    if schedule_missing:
        for row in d_ledger:
            row.update(status='unknown', value=None, source_breakdown=[])
            row['missing'].append({'source_module': 'D', 'status': 'unknown', 'reason': 'FINAL_COHORT_UNRESOLVED:' + schedule_missing})
    keys = [tuple(item['allocation_key']) for row in ledger + d_ledger for item in row['source_breakdown']]
    need(len(keys) == len(set(keys)), 'DUPLICATE_MODULE_COHORT_EVENT_ALLOCATION')
    module_results = {}
    for module in modules:
        rows = [row for row in ledger if row['building_module_owner'] == module]
        if module in ('C3', 'C4') and module not in selected_C:
            module_results[module] = {'status': rows[0]['status'], 'value': None, 'unit': UNIT, 'included_in_cumulative': False, 'reason': rows[0]['reason']}
            continue
        gaps = [gap for row in rows for gap in row['missing']]
        if module == 'B4' and schedule_missing:
            gaps.append({'source_module': 'B4', 'status': 'unknown', 'reason': schedule_missing})
        requests.extend(gaps)
        module_results[module] = {'status': 'unknown' if gaps else 'available', 'value': None if gaps else total([row['value'] for row in rows], kernel=kernel), 'unit': UNIT}
        if not gaps and any(coverage['module_coverage'].get(part['source_module'], {}).get('coverage_status') == 'partial'
                            for row in rows for part in row['source_breakdown']):
            module_results[module]['coverage_status'] = 'partial'
    if not selected_C:
        requests.append({'source_module': 'C3_or_C4', 'status': 'unknown', 'reason': 'AT_LEAST_ONE_APPLICABLE_C_MODULE_REQUIRED'})
    for module, status in coverage.get('unselected_C_module_status', {}).items():
        requests.append({'source_module': module, 'status': status, 'reason': factors[module]['reason']})
    complete = bool(selected_C) and all((module_results[m]['status'] == 'available' for m in included_modules))
    d_status = factors['D']['status']
    d_missing = [gap for row in d_ledger for gap in row['missing']]
    if d_status == 'available' and (schedule_missing or d_missing):
        d_status = 'unknown'
    d_value = None
    if d_status == 'available':
        try:
            d_value = total([row['value'] for row in d_ledger], kernel=kernel)
        except ValueError as error:
            d_status = 'unavailable'
            d_missing.append({'source_module': 'D', 'status': d_status, 'reason': 'D_LOCAL_REFUSAL:' + str(error)})
    result = {'schema_version': SCHEMA, 'qualification': 'numerical_evaluation_only', 'owner_integration': 'canonical_owner_binding_required_at_caller', 'object_id': object_id, 'identity': {field: obj.get(field) for field in ('document_id', 'element_id', 'slot_id', 'material_id', 'record_grain')}, 'quantity_basis': copy.deepcopy(basis), 'context_sha256': context['context_sha256'], 'object_sha256': obj['object_sha256'], 'schedule_sha256': obj['replacement_schedule']['schedule_sha256'], 'input_context': context, 'input_object': obj, 'scenario_interpretation': {'final_retirement': 'explicit_end_of_study_modeling_scenario_not_exact_material_service_life_claim', 'snapshot_edit_is_physical_replacement': False}, 'included_modules': included_modules, 'module_totals': module_results, 'selected_C_modules': selected_C, 'C_coverage': coverage, 'C_coverage_sha256': digest(coverage), 'terminal_coverage': terminal, 'C_selection_source_and_scenario_hash': C_selection_source_and_scenario_hash(context, obj, coverage), 'coverage_comparison_key': C_coverage_comparison_key(context, coverage), 'color_pool_key': C_coverage_comparison_key(context, coverage), 'color_scope_key': color_scope_identity(context, terminal), 'B4_conditions': B4_condition_identity(context, obj, coverage), 'B4_conditions_sha256': digest(B4_condition_identity(context, obj, coverage)), 'cumulative_excluding_D': {'status': 'available' if complete else 'unknown', 'value': total([module_results[m]['value'] for m in included_modules], kernel=kernel) if complete else None, 'unit': UNIT}, 'module_D': {'status': d_status, 'value': d_value, 'unit': UNIT, 'raw_selected_factor': obj['factors']['D'], 'included_in_cumulative': False, 'ledger': d_ledger, 'missing': d_missing, 'reason': schedule_missing if factors['D']['status'] == 'available' else factors['D'].get('reason')}, 'ledger': ledger, 'evidence_requests': requests, 'whole_wall_sum': None, 'whole_wall_claim': False, 'cost_dependency': 'none_ENV_independent_of_ECO', 'no_grants': dict(NO_GRANTS), 'numeric_policy': kernel.describe_numeric_policy()}
    if source_D_reference is not None:
        result['module_D']['source_D_reference'] = source_D_reference
    if design is not None:
        result.update(quantity_class='candidate_design_estimate',quantity_method_ref=copy.deepcopy(design['method_ref']),
            native_Revit_quantity_claimed=False)
    return seal(result, 'candidate_sha256')

def compare_C_coverage_candidate(left: dict, right: dict) -> dict:
    verify(left, 'candidate_sha256')
    verify(right, 'candidate_sha256')
    same = left['context_sha256'] == right['context_sha256'] and left['coverage_comparison_key'] == right['coverage_comparison_key']
    complete = left['cumulative_excluding_D']['status'] == right['cumulative_excluding_D']['status'] == 'available'
    return {'status': 'coverage_match_only' if same and complete else 'not_comparable', 'reason': 'COVERAGE_MATCH_IS_NOT_COMPARABILITY_APPROVAL' if same and complete else 'DIFFERENT_C_COVERAGE_OR_CONTEXT_OR_INCOMPLETE_RESULT', 'comparability_approved': False}

def evaluate_shared_batch_candidate(context: dict, objects: list, *, kernel) -> dict:
    need(type(objects) is list and bool(objects), 'NONEMPTY_OBJECT_LIST_REQUIRED')
    ids = [obj.get('object_id') for obj in objects]
    need(len(ids) == len(set(ids)), 'DUPLICATE_OBJECT_IDENTITY')
    physical_ids = [(obj.get('record_grain'), obj.get('document_id'), obj.get('element_id'),
        obj.get('material_id') if obj.get('record_grain') in AGGREGATE_GRAINS else obj.get('slot_id')) for obj in objects]
    need(len(physical_ids) == len(set(physical_ids)), 'DUPLICATE_PHYSICAL_OBJECT_IDENTITY')
    results = [evaluate_shared_object_candidate(context, obj, kernel=kernel) for obj in objects]
    return {'schema_version': SCHEMA, 'objects': results, 'object_count': len(results), 'object_terminal_coverage': object_terminal_coverage_index(results), 'whole_wall_sum': None, 'whole_wall_claim': False, 'no_grants': dict(NO_GRANTS)}

def object_terminal_coverage_index(results: list) -> list:
    """Ordered coverage records; never a union that erases object boundaries."""
    return [{'object_id': row['object_id'], 'object_sha256': row['object_sha256'], 'terminal_coverage': copy.deepcopy(row['terminal_coverage']), 'C_selection_source_and_scenario_hash': row['C_selection_source_and_scenario_hash'], 'color_pool_key': row['color_pool_key'], 'color_scope_key': row['color_scope_key']} for row in results]
