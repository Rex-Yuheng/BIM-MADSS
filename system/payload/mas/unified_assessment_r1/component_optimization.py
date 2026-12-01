"""Closed optional component command and selected-catalogue scope.

The external-wall example retains its original schemas and immutable inputs.
This entry is separate from ordinary analysis and general formal search.
"""
from copy import deepcopy
from math import isfinite
import re

from .canonical_env_evaluator import canonical
from .canonical_preparation import need,number
from .optimization_thickness import POLICY

COMMAND='mas-component-optimization-command/1.0'
FIXED_SLOT_COMMAND='mas-component-optimization-command/1.1'
COMMAND_VERSIONS=(COMMAND,FIXED_SLOT_COMMAND)
SCOPE='component'
CAPABILITIES='mas-component-optimization-capabilities/1.0'
COMPONENT_POLICY={
    'schema_version':'mas-component-optimization-policy/1.0','execution_scope':'component',
    'category_source':'selected_catalogue.main_components',
    'slot_inventory_source':'selected_catalogue.material_slots_by_main_component_id',
    'thickness_policy':POLICY,'minimum_default_mm':'0',
    'maximum_basis':'explicit_user_total_thickness_interval',
    'maximum_default_basis':'accepted_native_selected_catalogue_component_total_thickness',
    'minimum_editable':True,'maximum_editable':True,'model_thickness_is_cap':False,
    'all_required_slots_variable':True,
    'objective_definition_id':'component_gwp50_initial_installed_service_net','objective_version':'1.0.0',
    'population':64,'seed':42,'generations':100,'distinct_combinations':5000,'proposal_attempts':20000,
    'ordinary_start_enabled':False,'automatic_selection':False,'BIM_writeback':False}


COMPONENT_FIXED_RECIPE_COST_POLICY={
    'schema_version':'mas-component-fixed-recipe-cost-policy/1.0',
    'execution_scope':'component','objective_definition_id':'component_gwp50_initial_installed_service_net',
    'objective_version':'1.1.0','qualified_price_basis':'exact_project_adopted_net_fixed_reference_recipe_quote'}


def parse_component_command(value, *, catalogue=None):
    need(type(value) is dict and value.get('schema_version') in COMMAND_VERSIONS
        and value.get('execution_scope')==SCOPE and value.get('thickness_policy')==POLICY,
        'EXPLICIT_COMPONENT_OPTIMIZATION_COMMAND_REQUIRED')
    action=value.get('action')
    fields={'schema_version','execution_scope','component_category','thickness_policy','request_id','action'}
    fields|=({'accepted_model_ref','component_instance_id','minimum_total_mm','maximum_total_mm'}
        if action=='start' else {'run_id'})
    lock_selection=action=='start' and value['schema_version']==FIXED_SLOT_COMMAND
    if lock_selection:
        fields.add('fixed_slot_ids')
    # Optional user evaluation limit (owner request 2026-11-24): the search stops after this many
    # distinct candidates; without it the search policy's own limit applies.
    if action=='start' and 'evaluation_limit' in value:
        fields.add('evaluation_limit')
        need(type(value['evaluation_limit']) is int and 1<=value['evaluation_limit']<=5000,
             'OPTIMIZATION_EVALUATION_LIMIT_INVALID')
    # Robustness test (thesis 2026-11-26): optional search seed (default 42) and optional algorithm
    # ('random' = uniform random sampling reference; default NSGA-II). Evaluation is unchanged.
    if action=='start' and 'seed' in value:
        fields.add('seed')
        need(type(value['seed']) is int and 0<=value['seed']<=2147483647,'OPTIMIZATION_SEED_INVALID')
    if action=='start' and 'algorithm' in value:
        fields.add('algorithm')
        need(value['algorithm'] in ('nsga2','random'),'OPTIMIZATION_ALGORITHM_INVALID')
    # Search method set-up (Rex 2026-11-28): NSGA-II stops after this many generations.
    if action=='start' and 'generations' in value:
        fields.add('generations')
        need(type(value['generations']) is int and 1<=value['generations']<=100,'OPTIMIZATION_GENERATIONS_INVALID')
    # Optional experimental maximum U (V2.1 thermal feature); candidates above it never enter the search.
    if action=='start' and 'thermal_limit' in value:
        fields.add('thermal_limit')
        from thermal_r1.service import parse_limit
        try:
            parse_limit(value['thermal_limit'])
        except ValueError:
            need(False,'OPTIMIZATION_THERMAL_LIMIT_INVALID')
    need(action in ('start','pause','cancel','resume','recover') and set(value)==fields
        and type(value['request_id']) is str and 0<len(value['request_id'])<=200,
        'EXACT_COMPONENT_OPTIMIZATION_ACTION_REQUIRED')
    category=value.get('component_category')
    need(type(category) is str and 0<len(category)<=128 and category==category.strip(),
        'EXACT_SELECTED_COMPONENT_CATEGORY_REQUIRED')
    required=None
    if catalogue is not None:
        from .catalogue.canonical_capture import required_slots
        required=set(required_slots(catalogue,category))
        need(required,'SELECTED_COMPONENT_SLOT_INVENTORY_REQUIRED')
    if lock_selection:
        fixed=value['fixed_slot_ids']
        need(type(fixed) is list and 0<len(fixed)<=128
             and all(type(slot) is str and re.fullmatch(r'[a-z][a-z0-9_]{0,127}',slot) for slot in fixed)
             and fixed==sorted(set(fixed)),'OPTIMIZATION_EXACT_FIXED_SUB_COMPONENTS_REQUIRED')
        need(required is None or set(fixed)<required,'OPTIMIZATION_LEAVE_A_SUB_COMPONENT_VARIABLE')
    if action=='start':
        need(type(value['component_instance_id']) is str and bool(value['component_instance_id']),
            'EXACT_ACCEPTED_COMPONENT_INSTANCE_REQUIRED')
        low,high=(number(value[key]) for key in ('minimum_total_mm','maximum_total_mm'))
        need(isfinite(float(low)) and isfinite(float(high)) and 0<=low<=high,
            'OPTIMIZATION_THICKNESS_INTERVAL_INVALID')
        ref=value['accepted_model_ref']
        need(type(ref) is dict and set(ref)=={'preparation_id','input_sha256','scope'}
            and type(ref['preparation_id']) is str and bool(ref['preparation_id'])
            and type(ref['input_sha256']) is str and re.fullmatch('[0-9a-f]{64}',ref['input_sha256'])
            and type(ref['scope']) is dict,'EXACT_ACCEPTED_COMPONENT_MODEL_REFERENCE_REQUIRED')
    else:
        need(type(value['run_id']) is str and re.fullmatch('mas-optimization-run:sha256:[0-9a-f]{64}',value['run_id']),
            'EXACT_COMPONENT_OPTIMIZATION_RUN_REQUIRED')
    canonical(value)
    return deepcopy(value)


def parse_selected_command(value, *, catalogue=None):
    if type(value) is dict and value.get('schema_version') in COMMAND_VERSIONS:
        return parse_component_command(value,catalogue=catalogue)
    from .external_wall_example import parse_command
    return parse_command(value)


def fixed_slots_enabled(authority):
    from installation_instance import COMPONENT_FIXED_SLOTS_READER
    lifecycle=getattr(getattr(authority,'_installed_runtime',None),'lifecycle',None)
    return COMPONENT_FIXED_SLOTS_READER in getattr(lifecycle,'record',{}).get('minimum_store_reader',())


def selected_categories(catalogue):
    from .catalogue.canonical_identity import validate_catalogue
    validate_catalogue(catalogue)
    return [{'component_category':category,'display_name':category.replace('_',' ').capitalize()}
        for category in catalogue['main_components']]


def scientific_scope(catalogue,category,*,not_applicable=()):
    from .catalogue.canonical_capture import required_slots
    return {'component_category':category,'catalogue_ref':deepcopy(catalogue['selected_ref']),
        'required_slot_ids':required_slots(catalogue,category,not_applicable=not_applicable),
        **({'not_applicable_slot_ids':sorted(not_applicable)} if not_applicable else {}),
        'coverage_basis':'complete_selected_catalogue_functional_slot_inventory',
        'whole_native_window_assembly_claim':False if category=='window' else None,
        'scope_note':'Selected window glazing only; frame and hardware are outside the selected catalogue slot inventory.'
            if category=='window' else 'Selected catalogue component; no compliance or construction approval.'}
