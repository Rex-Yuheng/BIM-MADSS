"""Versioned immutable categorical input and owning assessment boundary.

Option identifiers represent complete packets, never numeric material values.
No formula, sum, scientific eligibility or persistence authority is supplied.
"""
from __future__ import annotations
from dataclasses import dataclass
import hashlib
import json
import math
from decimal import Decimal, localcontext

INPUT_SCHEMA = 'mas-discrete-optimization-input/1.0'  # Retained fixture/history bytes.
CURRENT_INPUT_SCHEMA = 'mas-discrete-optimization-input/1.1'
INITIAL_INPUT_SCHEMA = 'mas-discrete-optimization-input/1.2'
INITIAL_ASSESSMENT_SCHEMA = 'mas-discrete-optimization-owner-assessment/1.1'
INITIAL_OBJECTIVES = ('component_gwp_50y_kgco2e', 'component_initial_installation_net_eur')
ASSESSMENT_SCHEMA = 'mas-discrete-optimization-owner-assessment/1.0'
OBJECTIVES = ('component_gwp_50y_kgco2e', 'component_scoped_lcc_50y_eur')
FORMAL_SEARCH_RUNTIME_ENABLED = False
BATCH_FAILURE_SCHEMA = 'mas-canonical-optimization-batch-failure/1.0'
USER_STOP_AT_CANDIDATE_BOUNDARY = 'OPTIMIZATION_USER_STOP_AT_CANDIDATE_BOUNDARY'
BATCH_FAILURE_PHASES = {'before_owner_claim': 'not_claimed',
    'owner_claim_or_execution_unknown': 'unknown', 'transport_response_unknown': 'unknown'}
MITTEL_COST_BASIS = 'initial_installed_service_net_sum_unique_native_q_times_Mittel'
QUALIFIED_QUOTE_COST_BASIS = 'initial_installed_service_net_sum_unique_native_q_times_qualified_quote'
PACKET_FIELDS = frozenset({'material_identity', 'release_ref', 'physical_spec_ref', 'thickness_choice_ref',
    'env_profile_ref', 'eco_profile_ref', 'use_relation_ref', 'quantity_model_ref'})


class OptimizationError(ValueError):
    def __init__(self, code):
        self.code = code
        super().__init__(code)


class OriginalBatchFailure(OptimizationError):
    def __init__(self, code, phase):
        super().__init__(code)
        self.phase = phase


def batch_failure(command, error, phase):
    reason = getattr(error, 'code', None) or str(error) or type(error).__name__
    return {'schema_version': BATCH_FAILURE_SCHEMA, 'status': 'unavailable',
        'batch_id': command.get('request_id'), 'original_command_sha256': digest(command),
        'phase': phase, 'owner_disposition': BATCH_FAILURE_PHASES[phase], 'reason': reason}


def exact_batch_failure(command, value):
    return (type(value) is dict and value.get('schema_version') == BATCH_FAILURE_SCHEMA
        and value.get('status') == 'unavailable' and value.get('batch_id') == command['request_id']
        and value.get('original_command_sha256') == digest(command)
        and type(value.get('phase')) is str and value['phase'] in BATCH_FAILURE_PHASES
        and value.get('owner_disposition') == BATCH_FAILURE_PHASES[value['phase']]
        and type(value.get('reason')) is str and bool(value['reason']))


def need(value, code):
    if not value:
        raise OptimizationError(code)


def canonical(value):
    try:
        return json.dumps(value, sort_keys=True, ensure_ascii=False, allow_nan=False,
                          separators=(',', ':')).encode('utf-8')
    except (ValueError, TypeError, UnicodeError):
        raise OptimizationError('FINITE_CANONICAL_OPTIMIZATION_JSON_REQUIRED') from None


def digest(value):
    return hashlib.sha256(canonical(value)).hexdigest()


def finite_number(value):
    try:
        return type(value) in (int, float) and math.isfinite(value)
    except OverflowError:
        return False


def text(value, code='EXACT_OPTIMIZATION_ID_REQUIRED'):
    need(type(value) is str and bool(value.strip()), code)
    return value


def reference(value):
    need(type(value) is dict and bool(value), 'EXACT_OWNING_REFERENCE_REQUIRED')
    canonical(value)
    need(type(value.get('sha256')) is str and len(value['sha256']) == 64
         and all(c in '0123456789abcdef' for c in value['sha256']), 'EXACT_OWNING_REFERENCE_HASH_REQUIRED')
    need(any(type(value.get(key)) is str and value[key] for key in ('path', 'relative_path', 'result_id')),
         'EXACT_OWNING_REFERENCE_IDENTITY_REQUIRED')


def initial_objective_definition(*, fixed_recipe=False):
    """Approved optional pair; assessment LCC retains its independent definition."""
    return {'schema_version':'mas-optimization-objective-definition/1.0',
        'objective_definition_id':'component_gwp50_initial_installed_service_net', 'version':'1.1.0' if fixed_recipe else '1.0.0',
        'input_schema_version':INITIAL_INPUT_SCHEMA, 'assessment_schema_version':INITIAL_ASSESSMENT_SCHEMA,
        'objectives':list(INITIAL_OBJECTIVES), 'objective_units':['kgCO2eq','EUR'], 'direction':['min','min'],
        'ENV_basis':'A1-A3+B4+selected_C_excluding_D', 'ENV_study_period_years':50,
        'cost_basis':QUALIFIED_QUOTE_COST_BASIS if fixed_recipe else MITTEL_COST_BASIS,
        **({'qualified_price_sources':['net_original_Mittel','exact_project_adopted_fixed_reference_recipe_quote']}
            if fixed_recipe else {}),
        'cost_period':'construction_year_0', 'additional_scaffolding_included':False,
        'source_installed_service_boundary_preserved':True, 'assessment_lifecycle_cost_definition_changed':False,
        'formal_search_runtime_enabled':False}


def initial_objective_definition_ref(*, fixed_recipe=False):
    value = initial_objective_definition(fixed_recipe=fixed_recipe)
    return {'path':'mas-optimization-objective-definition/component_gwp50_initial_installed_service_net/'+value['version'],
        'sha256':digest(value)}


def uses_fixed_recipe_cost(value):
    return (value.get('execution_scope') == 'component'
            and value.get('objective_definition_ref') == initial_objective_definition_ref(fixed_recipe=True))


def is_external_wall_example(bundle):
    return bundle.execution_scope == 'external_wall_example'


def is_component_optimization(bundle):
    return bundle.execution_scope == 'component'


def is_optional_component_search(bundle):
    return is_external_wall_example(bundle) or is_component_optimization(bundle)


def external_wall_example_input(value, *, minimum_total_mm='0', maximum_total_mm=None):
    """Freeze the opt-in example interval; no solver or main-run side effects."""
    from unified_assessment_r1.optimization_thickness import limits, POLICY, EXAMPLE_SCOPE
    value = json.loads(canonical(value))
    need(value.get('component_category') == 'external_wall', 'EXTERNAL_WALL_EXAMPLE_ONLY')
    need(value.get('schema_version') == INITIAL_INPUT_SCHEMA, 'EXAMPLE_INITIAL_OBJECTIVES_REQUIRED')
    # Open every functional slot using only its already prepared options.
    for row in value['fixed_slots']:
        value['variable_slots'].append({'slot_instance_id':row['slot_instance_id'],
            'canonical_slot_id':row['canonical_slot_id'],'legal_options':[row['fixed_option']]})
        value['baseline_genome'][row['slot_instance_id']]=row['fixed_option']['option_id']
    value['fixed_slots']=[]
    value['opened_slot_instance_ids']=[row['slot_instance_id'] for row in value['variable_slots']]
    value.update(execution_scope=EXAMPLE_SCOPE, thickness_policy=POLICY,
        thickness_limits_mm=limits(value['actual_native_width'], minimum_total_mm, maximum_total_mm))
    OptimizationInputBundle(value)
    return value


def thickness_passes(dimensions):
    if dimensions.get('policy') == 'component_total_thickness_interval_qualified_slot_choices':
        return dimensions['within_total_thickness_bounds']
    return dimensions['sum_matches_frozen_total']  # Frozen equality-policy history.


def uses_initial_installation(bundle):
    return bundle.schema_version == INITIAL_INPUT_SCHEMA


def objective_keys(bundle):
    return INITIAL_OBJECTIVES if uses_initial_installation(bundle) else OBJECTIVES


@dataclass(frozen=True)
class Budget:
    population: int = 64
    seed: int = 42
    generations: int = 100
    distinct_evaluations: int = 5000
    proposal_attempts: int = 20000
    crossover_probability: float = .9
    # Robustness reference (thesis, 2026-11-26): 'random' = uniform random sampling, same budget and same
    # evaluation path. The default NSGA-II budget record stays byte-identical (see record()).
    algorithm: str = 'nsga2'

    def validate(self):
        need(self.algorithm in ('nsga2', 'random'), 'OPTIMIZATION_ALGORITHM_INVALID')
        for value in (self.population, self.generations, self.distinct_evaluations, self.proposal_attempts):
            need(type(value) is int and value > 0, 'POSITIVE_FROZEN_OPTIMIZATION_BUDGET_REQUIRED')
        need(self.population <= 64 and self.generations <= 100 and self.distinct_evaluations <= 5000
             and self.proposal_attempts <= 20000, 'EXISTING_OPTIMIZATION_BUDGET_CEILING_EXCEEDED')
        need(type(self.seed) is int and self.seed >= 0 and type(self.crossover_probability) in (int, float)
             and 0 <= self.crossover_probability <= 1, 'VALID_FROZEN_SEED_AND_CROSSOVER_REQUIRED')

    def record(self):
        self.validate()
        value = dict(vars(self))
        if value['algorithm'] == 'nsga2':
            value.pop('algorithm')
        return value


class OptimizationInputBundle:
    """Keep canonical original bytes; record() returns a detached JSON value."""
    __slots__ = ('_raw', '_sha256', '_options', '_candidate_fields', '_display_slots', '_thermal_limit')
    def __init__(self, value):
        need(type(value) is dict and value.get('schema_version') in (INPUT_SCHEMA, CURRENT_INPUT_SCHEMA, INITIAL_INPUT_SCHEMA),
             'OPTIMIZATION_INPUT_SCHEMA_REQUIRED')
        current = value['schema_version'] in (CURRENT_INPUT_SCHEMA, INITIAL_INPUT_SCHEMA)
        if value['schema_version'] == INITIAL_INPUT_SCHEMA:
            need(value.get('objective_definition_ref') == initial_objective_definition_ref()
                 or uses_fixed_recipe_cost(value),
                 'EXACT_INITIAL_INSTALLATION_OBJECTIVE_DEFINITION_REQUIRED')
        if current:
            _current_input(value)
        else:
            need(value.get('mode_id') == 'material_mode', 'MATERIAL_MODE_OPTIMIZATION_ONLY')
        need(type(value.get('fixture_only')) is bool, 'EXPLICIT_OPTIMIZATION_EVIDENCE_CLASS_REQUIRED')
        text(value.get('component_instance_id'))
        for field in ('frozen_bim_ref', 'assessment_context_ref', 'dependency_graph_ref', 'background_input_ref'):
            reference(value.get(field))
        need(value.get('complete_required_background') is True, 'QUALIFIED_COMPLETE_BACKGROUND_REQUIRED')
        need(type(value.get('background_affected_by_variable_slots')) is bool,
             'EXPLICIT_BACKGROUND_DEPENDENCY_STATE_REQUIRED')
        variable, fixed = value.get('variable_slots'), value.get('fixed_slots')
        need(type(variable) is list and (current or bool(variable)) and type(fixed) is list,
             'EXPLICIT_VARIABLE_AND_FIXED_SLOTS_REQUIRED')
        names, options = set(), {}
        for row in variable + fixed:
            need(type(row) is dict, 'EXACT_SLOT_INSTANCE_REQUIRED')
            name = text(row.get('slot_instance_id'))
            need(name not in names, 'DUPLICATE_SLOT_INSTANCE')
            names.add(name)
        for row in variable:
            choices = row.get('legal_options')
            need(type(choices) is list and bool(choices), 'EXPLICIT_LEGAL_CATEGORY_SET_REQUIRED')
            local = {}
            for choice in choices:
                need(type(choice) is dict, 'COMPLETE_IMMUTABLE_OPTION_PACKET_REQUIRED')
                key = text(choice.get('option_id'))
                packet = choice.get('packet')
                need(type(packet) is dict and set(packet) == PACKET_FIELDS, 'COMPLETE_IMMUTABLE_OPTION_PACKET_REQUIRED')
                need(type(packet['material_identity']) is dict and set(packet['material_identity']) in
                     (({'authority_namespace_id', 'permanent_object_id', 'database_version'},
                       {'authority_namespace_id', 'permanent_object_id', 'option_version', 'database_version'}) if current else
                      ({'authority_namespace_id', 'permanent_object_id', 'option_version'},)), 'EXACT_MATERIAL_VERSION_REQUIRED')
                for item in packet['material_identity'].values():
                    text(item)
                for name in PACKET_FIELDS - {'material_identity'}:
                    reference(packet[name])
                need(choice.get('packet_sha256') == digest(packet), 'OPTION_PACKET_BYTES_HASH_MISMATCH')
                need(key not in local, 'DUPLICATE_CATEGORY_KEY')
                local[key] = choice
            options[row['slot_instance_id']] = local
        for row in fixed:
            reference(row.get('option_ref'))
        baseline = value.get('baseline_genome')
        need(baseline is None or type(baseline) is dict, 'EXPLICIT_BASELINE_OR_NULL_REQUIRED')
        if baseline is not None:
            self._validate_genome(baseline, options)
        self._raw = canonical(value)
        self._sha256 = hashlib.sha256(self._raw).hexdigest()
        self._options = json.loads(canonical(options))
        # Candidate construction needs the selected packets and slot identities.
        # The full frozen roster remains in record(), without decoding it on each ask.
        fields = ('schema_version', 'execution_scope', 'fixture_only', 'component_instance_id', 'component_category',
                  'background_input_ref', 'dependency_graph_ref', 'background_affected_by_variable_slots',
                  'frozen_scope', 'actual_native_width', 'reported_dimensions_ref', 'frozen_bim_ref',
                  'thickness_policy', 'thickness_limits_mm', 'objective_definition_ref',
                  'candidate_quantity_method_ref', 'candidate_quantity_class', 'fixed_slots')
        self._candidate_fields = json.loads(canonical({
            **{key: value[key] for key in fields if key in value},
            'variable_slots': [{key: row[key] for key in ('slot_instance_id', 'canonical_slot_id') if key in row}
                               for row in variable],
        }))
        self._display_slots = ()
        if current and value.get('execution_scope') == 'component':
            labels = {slot['slot_id']: slot['display_name'] for slot in value['selected_catalogue']['material_slots']}
            self._display_slots = tuple((slot['slot_instance_id'], slot['canonical_slot_id'],
                                         labels[slot['canonical_slot_id']]) for slot in variable + fixed)
        # Experimental thermal feature (V2.1): an optional maximum U from the start command. Without it
        # the bundle, its hash and every candidate stay exactly as before.
        command = value.get('component_command') if value.get('execution_scope') == 'component' else None
        limit = command.get('thermal_limit') if type(command) is dict else None
        if limit is not None:
            from thermal_r1.service import parse_limit
            try:
                limit = parse_limit(limit)
            except ValueError:
                need(False, 'OPTIMIZATION_THERMAL_LIMIT_INVALID')
        self._thermal_limit = limit

    @property
    def display_slots(self):
        return self._display_slots

    @property
    def thermal_limit(self):
        return self._thermal_limit

    def record(self):
        return json.loads(self._raw)

    @property
    def sha256(self):
        return self._sha256

    @property
    def fixture_only(self):
        return self._candidate_fields['fixture_only']

    @property
    def execution_scope(self):
        return self._candidate_fields.get('execution_scope')

    @property
    def schema_version(self):
        return self._candidate_fields['schema_version']

    @property
    def choices(self):
        return {key: tuple(value) for key, value in self._options.items()}

    @staticmethod
    def _validate_genome(value, options):
        need(type(value) is dict and set(value) == set(options), 'EXACT_VARIABLE_GENOME_REQUIRED')
        need(all(type(choice) is str and choice in options[slot] for slot, choice in value.items()),
             'ILLEGAL_OR_INTERPOLATED_CATEGORY')

    def validate_genome(self, value):
        self._validate_genome(value, self._options)

    def candidate(self, genome):
        self.validate_genome(genome)
        value = self._candidate_fields
        assignment = {slot: self._options[slot][key] for slot, key in genome.items()}
        result = {'schema_version': 'mas-discrete-optimization-candidate/1.0', 'input_sha256': self.sha256,
            'candidate_key': digest({'input_sha256': self.sha256, 'genome': genome}), 'genome': genome,
            'component_instance_id': value['component_instance_id'], 'complete_option_packets': assignment,
            'fixed_slots': value['fixed_slots'], 'background_input_ref': value['background_input_ref'],
            'dependency_graph_ref': value['dependency_graph_ref'],
            'background_affected_by_variable_slots': value['background_affected_by_variable_slots'],
            'optimizer_treats_background_as_constant': False, 'fixture_only': self.fixture_only}
        if value['schema_version'] in (CURRENT_INPUT_SCHEMA, INITIAL_INPUT_SCHEMA):
            result['schema_version'] = 'mas-discrete-optimization-candidate/1.1'
            result['frozen_scope'] = value['frozen_scope']
            result['thickness_dimensions'] = _candidate_dimensions(value, assignment)
            if value['schema_version'] == INITIAL_INPUT_SCHEMA:
                result['schema_version'] = 'mas-discrete-optimization-candidate/1.2'
                result['objective_definition_ref'] = value['objective_definition_ref']
                if value.get('candidate_quantity_method_ref') is not None:
                    result['candidate_quantity_method_ref'] = value['candidate_quantity_method_ref']
                    result['quantity_class'] = value['candidate_quantity_class']
        # Detach the chosen input and output once. In particular thickness rows
        # must not hand the caller a mutable reference to the frozen option.
        return json.loads(canonical(result))


def eligible_objectives(bundle, candidate, row):
    """Only exact Owner-qualified whole scope enters sorting; no penalty values."""
    frozen = bundle._candidate_fields
    initial = uses_initial_installation(bundle)
    example = is_optional_component_search(bundle)
    need(type(row) is dict and row.get('schema_version') == (INITIAL_ASSESSMENT_SCHEMA if initial else ASSESSMENT_SCHEMA),
         'OWNER_ASSESSMENT_SCHEMA_REQUIRED')
    if is_component_optimization(bundle):
        need(row.get('execution_scope')=='component'
            and row.get('component_category')==frozen['component_category'],
            'OWNER_COMPONENT_OPTIMIZATION_SCOPE_MISMATCH')
    cost_status = 'initial_installation_qualification' if initial else 'ECO_qualification'
    cost_ref = 'initial_installation_result_ref' if initial else 'economic_result_ref'
    if initial:
        need(row.get('objective_definition_ref') == candidate.get('objective_definition_ref') ==
             frozen['objective_definition_ref'], 'OWNER_OBJECTIVE_DEFINITION_MISMATCH')
    need(row.get('candidate_key') == candidate['candidate_key'] and row.get('input_sha256') == bundle.sha256
         and row.get('component_instance_id') == candidate['component_instance_id'], 'OWNER_ASSESSMENT_IDENTITY_MISMATCH')
    need(row.get('fixture_only') is bundle.fixture_only, 'OWNER_ASSESSMENT_EVIDENCE_CLASS_MISMATCH')
    # Unavailable results have no invented receipt. Independent qualified ENV
    # diagnostics remain visible when full ECO or admission is unavailable.
    required_refs = [('environmental_result_ref','ENV_qualification','qualified'),(cost_ref,cost_status,'qualified')]
    if not example:
        required_refs += [('constraint_result_ref','constraint_status','passed'),('admission_result_ref','admission_status','accepted')]
    for field, status, accepted in required_refs:
        if row.get(field) is not None or row.get(status) == accepted or (example and row.get(status) == 'provisional'):
            reference(row.get(field))
    if row.get('event_set_ref') is not None:
        reference(row['event_set_ref'])
    reasons = []
    required_statuses = [('ENV_qualification','qualified'),(cost_status,'qualified')]
    if not example:required_statuses += [('constraint_status','passed'),('admission_status','accepted')]
    for field, expected in required_statuses:
        if (example and row.get(field)=='provisional' and row.get('source_evidence')
                and row.get('calculation_scope')=='provisional_early_screening'):
            continue
        if row.get(field) != expected:
            reasons.append(field + ':' + str(row.get(field, 'missing')))
    if initial and not example and row.get('admission_status') == 'accepted':
        if row.get('admission_objective_definition_ref') != initial_objective_definition_ref():
            reasons.append('INITIAL_OBJECTIVE_SCOPE_ADMISSION_REQUIRED')
    method = frozen.get('candidate_quantity_method_ref')
    if method is not None and (row.get('candidate_quantity_method_ref') != method
            or row.get('quantity_class') != 'candidate_design_estimate'):
        reasons.append('EXACT_CANDIDATE_DESIGN_OWNER_METHOD_BINDING_REQUIRED')
    if row.get('whole_component_scope') is not True or row.get('unrounded_owner_values') is not True:
        reasons.append('QUALIFIED_UNROUNDED_WHOLE_COMPONENT_TOTALS_REQUIRED')
    if row.get('objective_units') != ['kgCO2eq', 'EUR']:
        reasons.append('EXACT_OBJECTIVE_UNITS_REQUIRED')
    values = [row.get(key) for key in objective_keys(bundle)]
    if any(not finite_number(value) for value in values):
        reasons.append('FINITE_OWNER_TOTALS_REQUIRED')
    elif any(type(value) is int and float(value) != value for value in values):
        reasons.append('OWNER_TOTAL_NOT_EXACTLY_REPRESENTABLE_IN_PYMOO_F')
    if bundle.schema_version in (CURRENT_INPUT_SCHEMA, INITIAL_INPUT_SCHEMA):
        dimensions = candidate['thickness_dimensions']
        cost_bindings = (('initial_installation_total_basis', initial_objective_definition(fixed_recipe=uses_fixed_recipe_cost(frozen))['cost_basis']),
            ('complete_initial_service_coverage', True), ('comparable_initial_installation_coverage', True),
            ('additional_scaffolding_included', False)) if initial else (
                ('ECO_total_basis', 'full_50y_lcc_present_value'), ('full_event_cost_coverage', True))
        for field, expected in (('study_period_years', 50), ('ENV_total_basis', 'A1-A3+B4+selected_C_excluding_D'),
                *cost_bindings, ('comparable_ENV_coverage', True), ('thickness_dimensions_sha256', digest(dimensions))):
            if row.get(field) != expected or (type(expected) is bool and row.get(field) is not expected):
                reasons.append('CURRENT_OWNER_OBJECTIVE_BINDING_REQUIRED:' + field)
        if not thickness_passes(dimensions):
            reasons.append('COMPONENT_TOTAL_THICKNESS_OUTSIDE_BOUNDS' if is_optional_component_search(bundle) else 'FROZEN_COMPONENT_TOTAL_THICKNESS_MISMATCH')
        if getattr(bundle, 'thermal_limit', None) is not None:
            thermal_reason, _ = thermal_screen(bundle, candidate)
            if thermal_reason:
                reasons.append(thermal_reason)
    if not reasons:
        reference(row.get('ENV_replacement_schedule_ref') if initial else row.get('event_set_ref'))
    canonical(row)
    return None if reasons else values, reasons


def thermal_screen(bundle, candidate):
    """Experimental maximum-U constraint: (reason or None, record); no penalty value is created."""
    from thermal_r1.service import screen_candidate
    return screen_candidate(bundle, candidate, _example_registered_thickness)


def _registered_thickness(value):
    from unified_assessment_r1.canonical_preparation import number
    need(type(value) is dict and 'mm' in str(value.get('original_display_format')),
         'SOURCE_FIXED_THICKNESS_UNIT_REQUIRED')
    result = number(value.get('value'))
    need(result > 0, 'QUALIFIED_POSITIVE_REGISTERED_THICKNESS_REQUIRED')
    return result


def _example_registered_thickness(value):
    from unified_assessment_r1.candidate_quantities import _specification_width
    width=_specification_width({'dimension_comparison':{'registered_source_thickness':value}})
    need(width is not None,'SINGLE_DISCRETE_QUALIFIED_SOURCE_THICKNESS_UNAVAILABLE')
    return width * Decimal(1000)


def _native_width(value):
    from unified_assessment_r1.canonical_preparation import number
    need(type(value) is dict and value.get('unit') == 'm', 'NATIVE_LAYER_LENGTH_UNIT_REQUIRED')
    result = number(value.get('lexeme'))
    need(result > 0, 'QUALIFIED_POSITIVE_NATIVE_WIDTH_REQUIRED')
    return result


def _fixed_native_width(value):
    from unified_assessment_r1.canonical_preparation import number
    need(type(value) is dict and set(value)=={'lexeme','unit'} and value['unit']=='m'
         and type(value['lexeme']) is str,'OPTIMIZATION_FIXED_SLOT_NATIVE_THICKNESS_REQUIRED')
    width=number(value['lexeme'])
    need(width>=0,'OPTIMIZATION_FIXED_SLOT_NATIVE_THICKNESS_REQUIRED')
    return width


def _current_input(value):
    if 'candidate_quantity_method_ref' in value or 'candidate_quantity_class' in value:
        from unified_assessment_r1.candidate_quantities import design_method_ref,component_design_method_supported
        method=value.get('candidate_quantity_method_ref')
        valid_method=component_design_method_supported(method) if value.get('execution_scope')=='component' else method==design_method_ref()
        need(value['schema_version']==INITIAL_INPUT_SCHEMA and valid_method
            and value.get('candidate_quantity_class')=='candidate_design_estimate'
            and type(value.get('candidate_reference_area')) is dict,
            'EXACT_CANDIDATE_DESIGN_METHOD_INPUT_REQUIRED')
    from unified_assessment_r1.catalogue.canonical_identity import (
        validate_catalogue, validate_identity, validate_active_payload)
    validate_active_payload(value)
    catalogue = value.get('selected_catalogue')
    need(type(catalogue) is dict, 'SELECTED_CURRENT_CATALOGUE_REQUIRED')
    validate_catalogue(catalogue)
    scope = value.get('frozen_scope')
    need(type(scope) is dict, 'EXACT_FROZEN_OPTIMIZATION_SCOPE_REQUIRED')
    for key in ('project_id', 'assessment_session_id', 'snapshot_id', 'task_id'):
        text(scope.get(key))
    reference(scope.get('catalogue_ref'))
    for key in ('accepted_pool_commit_ref', 'source_qualification_ref', 'reported_dimensions_ref'):
        reference(value.get(key))
    from unified_assessment_r1.optimization_thickness import matches_limits, limits, POLICY, EXAMPLE_SCOPE
    fixed_ids=()
    optional=value.get('execution_scope') in (EXAMPLE_SCOPE,'component')
    component_scope = None
    if optional:
        component_search=value['execution_scope']=='component'
        need(value['schema_version'] == INITIAL_INPUT_SCHEMA
            and (component_search or value.get('component_category') == 'external_wall'),
             'SELECTED_COMPONENT_INITIAL_OBJECTIVE_SEARCH_REQUIRED')
        requested = value.get('thickness_limits_mm')
        need(type(requested) is dict and set(requested) == {'minimum','maximum','unit'},
             'EXPLICIT_THICKNESS_LIMITS_MM_REQUIRED')
        need(value.get('thickness_policy') == POLICY and matches_limits(requested,value['actual_native_width']),
             'EXPLICIT_VALID_THICKNESS_INTERVAL_REQUIRED')
        if component_search:
            from unified_assessment_r1.component_optimization import scientific_scope
            supplied = value.get('scientific_scope') or {}
            component_scope = scientific_scope(catalogue,value['component_category'],
                not_applicable=supplied.get('not_applicable_slot_ids', ()))
            need(supplied==component_scope,
                'EXACT_COMPONENT_SCIENTIFIC_SCOPE_REQUIRED')
            route=value.get('native_quantity_route')
            need(type(route) is dict and route.get('schema_version')=='mas-component-optimization-native-route/1.0'
                and route.get('quantity_method')=='declared_flow_count_times_factor'
                and route.get('quantity_class')=='candidate_design_estimate'
                and type(route.get('native_input_sha256')) is str and len(route['native_input_sha256'])==64,
                'EXACT_COMPONENT_NATIVE_QUANTITY_ROUTE_REQUIRED')
        command=value.get('component_command' if component_search else 'example_command')
        need(not component_search or command is not None,'EXACT_COMPONENT_OPTIMIZATION_COMMAND_REQUIRED')
        if command is not None:
            from unified_assessment_r1.component_optimization import parse_selected_command
            parse_selected_command(command,catalogue=catalogue)
            need(command['action']=='start' and command['execution_scope']==value['execution_scope']
                 and command['component_category']==value['component_category']
                 and command['component_instance_id']==value['component_instance_id']
                 and requested==limits(value['actual_native_width'],
                 command['minimum_total_mm'],command.get('maximum_total_mm')),
                 'EXAMPLE_EXACT_FROZEN_COMMAND_INTERVAL_REQUIRED')
            fixed_ids=command.get('fixed_slot_ids',())
        need('candidate_quantity_method_ref' in value and 'candidate_reference_area' in value,
             'EXAMPLE_FROZEN_DESIGN_QUANTITY_BINDING_REQUIRED')
    else:
        need('execution_scope' not in value and 'thickness_limits_mm' not in value and
             value.get('thickness_policy') == 'fixed_component_total_qualified_slot_choices',
             'EXPLICIT_FROZEN_COMPONENT_TOTAL_THICKNESS_POLICY_REQUIRED')
    _native_width(value.get('actual_native_width'))
    component = text(value.get('component_category'))
    required = (set(component_scope['required_slot_ids']) if component_scope is not None
        else {r['slot_id'] for r in catalogue['material_slots'] if r['main_component_id'] == component})
    need(bool(required), 'SELECTED_COMPONENT_CATEGORY_REQUIRED')
    variable, fixed = value.get('variable_slots'), value.get('fixed_slots')
    need(type(variable) is list and type(fixed) is list, 'EXPLICIT_VARIABLE_AND_FIXED_SLOTS_REQUIRED')
    rows = variable + fixed
    need(all(type(row) is dict for row in rows), 'EXACT_SLOT_INSTANCE_REQUIRED')
    for row in rows:
        text(row.get('slot_instance_id'))
        text(row.get('canonical_slot_id'))
    need(len(rows) == len(required) and {row.get('canonical_slot_id') for row in rows} == required,
         'COMPLETE_FROZEN_COMPONENT_SLOT_INVENTORY_REQUIRED')
    if optional:
        need(variable and {row['canonical_slot_id'] for row in fixed} == set(fixed_ids),
             'OPTIMIZATION_FIXED_SLOT_COMMAND_BINDING_CHANGED')
    opened = value.get('opened_slot_instance_ids')
    need(type(opened) is list and all(type(item) is str for item in opened) and len(opened) == len(set(opened)) and
         set(opened) == {row.get('slot_instance_id') for row in variable}, 'EXPLICIT_OPENED_SLOT_SET_REQUIRED')
    for row in rows:
        choices = row.get('legal_options') if row['slot_instance_id'] in opened else [row.get('fixed_option')]
        need(type(choices) is list and bool(choices), 'EXACT_QUALIFIED_OPTIONS_REQUIRED')
        for choice in choices:
            need(type(choice) is dict and type(choice.get('packet')) is dict, 'COMPLETE_IMMUTABLE_OPTION_PACKET_REQUIRED')
            packet = choice['packet']
            identity = packet.get('material_identity')
            validate_identity(identity, row['canonical_slot_id'], catalogue)
            locked=row['slot_instance_id'] not in opened
            if optional and locked:
                _fixed_native_width(row.get('fixed_native_thickness'))
                need(row.get('option_ref') == packet.get('quantity_model_ref'),
                     'OPTIMIZATION_FIXED_SLOT_OPTION_REFERENCE_CHANGED')
            else:
                (_example_registered_thickness if optional else _registered_thickness)(choice.get('registered_source_thickness'))
            if locked:
                need(set(packet) == PACKET_FIELDS, 'COMPLETE_IMMUTABLE_OPTION_PACKET_REQUIRED')
                need(choice.get('packet_sha256') == digest(packet), 'OPTION_PACKET_BYTES_HASH_MISMATCH')
                for name in PACKET_FIELDS - {'material_identity'}:
                    reference(packet[name])


def _candidate_dimensions(value, assignment):
    rows = []
    optional=value.get('execution_scope') in ('external_wall_example','component')
    for row in value['variable_slots'] + value['fixed_slots']:
        choice = assignment[row['slot_instance_id']] if row['slot_instance_id'] in assignment else row['fixed_option']
        rows.append({'slot_instance_id': row['slot_instance_id'], 'canonical_slot_id': row['canonical_slot_id'],
            'registered_source_thickness': choice['registered_source_thickness'],
            'thickness_choice_ref': choice['packet']['thickness_choice_ref'],
            'physical_spec_ref': choice['packet']['physical_spec_ref'],
            **({'fixed_native_thickness':row['fixed_native_thickness']} if optional and 'fixed_native_thickness' in row else {})})
    read_thickness=_example_registered_thickness if optional else _registered_thickness
    values = [_fixed_native_width(row['fixed_native_thickness'])*Decimal(1000) if 'fixed_native_thickness' in row
              else read_thickness(row['registered_source_thickness']) for row in rows]
    with localcontext() as context:
        context.prec = max(v.adjusted() for v in values) - min(v.as_tuple().exponent for v in values) + len(str(len(values))) + 2
        total = sum(values, Decimal(0)) / Decimal(1000)
    frozen = _native_width(value['actual_native_width'])
    if optional:
        from unified_assessment_r1.optimization_thickness import check_total
        return {**check_total(total,value['actual_native_width'],value['thickness_limits_mm']['minimum'],
                    value['thickness_limits_mm']['maximum']),
            'slots': rows, 'actual_native_width': value['actual_native_width'],
            'reported_dimensions_ref': value['reported_dimensions_ref'], 'frozen_bim_ref':value['frozen_bim_ref'],
            'constraint_owner_decision_created':False, 'geometry_or_material_writeback':False}
    from thickness_applicability import compare_source_thickness_bounds, COMPARISON_PROFILE
    registered_m = float(total)
    matched, lower_noise, upper_noise = compare_source_thickness_bounds(
        float(frozen), registered_m, registered_m)
    return {'policy': value['thickness_policy'], 'slots': rows,
        'registered_total': {'lexeme': str(total), 'unit': 'm'},
        'actual_native_width': value['actual_native_width'], 'reported_dimensions_ref': value['reported_dimensions_ref'],
        'frozen_bim_ref': value['frozen_bim_ref'], 'sum_matches_frozen_total': matched,
        'exact_decimal_sum_matches_frozen_total': total == frozen, 'comparison_profile': COMPARISON_PROFILE,
        'lower_conversion_noise_m': repr(lower_noise), 'upper_conversion_noise_m': repr(upper_noise),
        'nominal_design_tolerance_added': False,
        'constraint_owner_decision_created': False, 'geometry_or_material_writeback': False}
