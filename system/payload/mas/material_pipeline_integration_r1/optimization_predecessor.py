"""Semantic continuation after accepted installed-predecessor provenance is verified.

No authority, Store IO, whitelist or mutation is implemented here.
"""
from copy import deepcopy
from .admission import need
from .journal import digest,_no_fixture


def validate_saved_optimization(*,header,checkpoint,current_owner,old_profile,current_profile):
    from discrete_optimization_r1.contracts import OptimizationInputBundle,is_optional_component_search,uses_fixed_recipe_cost
    from unified_assessment_r1.component_optimization import parse_selected_command,COMPONENT_POLICY,COMPONENT_FIXED_RECIPE_COST_POLICY
    from unified_assessment_r1.external_wall_example import EXAMPLE_POLICY
    from unified_assessment_r1.candidate_quantities import design_method_ref,component_design_method_supported
    need(type(header) is dict and set(header)=={'schema_version','run_id','input_sha256','input_binding','owner_binding','request_id','fixture_only'}
        and header['schema_version']=='mas-optimization-owner-binding/1.0' and header['fixture_only'] is False,
        'OPTIMIZATION_EXACT_HISTORICAL_HEADER_REQUIRED')
    _no_fixture(header);_no_fixture(checkpoint)
    old=deepcopy(header['owner_binding']);current=deepcopy(current_owner)
    need(set(old)==set(current)=={'policy_ref','owner_scope','fixture_only','original_owner_binding'}
        and old['fixture_only'] is current['fixture_only'] is False,'OPTIMIZATION_EXACT_INSTALLED_OWNER_BINDING_REQUIRED')
    old_ref=old.pop('policy_ref');current_ref=current.pop('policy_ref')
    for owner,ref in ((old,old_ref),(current,current_ref)):
        inner=owner['original_owner_binding']
        need(type(inner) is dict and set(inner)=={'schema_version','policy_ref','run_context','original_store'}
            and inner['schema_version']=='mas-installed-original-store-owner-binding/1.0' and inner.pop('policy_ref')==ref,
            'OPTIMIZATION_EXACT_INSTALLED_STORE_BINDING_REQUIRED')
    need(old==current and old_ref!=current_ref,'OPTIMIZATION_PREDECESSOR_INSTALLATION_PROJECT_SESSION_STORE_CHANGED')
    need(all(profile.get('schema_version')=='mas-installed-original-owner-runtime-policy/1.0'
        and profile.get('owner')=='multi_agent_system' and profile.get('fixture_only') is False
        and profile.get('formal_search_enabled') is False and profile.get('LLM_execution') is False
        for profile in (old_profile,current_profile)),'OPTIMIZATION_ACCEPTED_PROFILE_SCOPE_REQUIRED')
    bundle=OptimizationInputBundle(checkpoint['input_bundle']);value=bundle.record();component=value.get('execution_scope')=='component'
    command=value.get('component_command' if component else 'example_command');parse_selected_command(command,catalogue=value['selected_catalogue'])
    expected_policy=COMPONENT_POLICY if component else EXAMPLE_POLICY;key='component_optimization_policy' if component else 'external_wall_example_policy'
    need(all(profile['policy'].get(key)==expected_policy for profile in (old_profile,current_profile)),
        'OPTIMIZATION_PREDECESSOR_SCOPED_SCIENTIFIC_POLICY_CHANGED')
    if uses_fixed_recipe_cost(value):
        need(all(profile['policy'].get('component_fixed_recipe_cost_policy')==COMPONENT_FIXED_RECIPE_COST_POLICY
            for profile in (old_profile,current_profile)),'OPTIMIZATION_PREDECESSOR_FIXED_RECIPE_COST_POLICY_CHANGED')
    operations={'read_optimization_journal','append_optimization_checkpoint','cancel_optimization_journal'}
    need(all(operations<=set(p['ordinary_runtime_ports']) for p in (old_profile,current_profile)),
        'OPTIMIZATION_PREDECESSOR_OPERATION_SCOPE_CHANGED')
    scope=current_owner['owner_scope'];binding=header['input_binding']
    need(not bundle.fixture_only and is_optional_component_search(bundle)
        and checkpoint.get('execution_scope')==value['execution_scope']==binding.get('execution_scope')
        and checkpoint['input_sha256']==header['input_sha256']==binding['input_sha256']==bundle.sha256
        and binding['owner_scope']==scope and all(value['frozen_scope'][k]==scope[k] for k in ('project_id','assessment_session_id','catalogue_ref'))
        and command['action']=='start' and command['request_id']==header['request_id']
        and checkpoint['objective_definition_ref']==value['objective_definition_ref']
        and (component_design_method_supported(value['candidate_quantity_method_ref']) if component else
            value['candidate_quantity_method_ref']==design_method_ref())
        and old_profile['catalogue_ref']==current_profile['catalogue_ref']==scope['catalogue_ref'],
        'OPTIMIZATION_PREDECESSOR_FROZEN_INPUT_OR_OBJECTIVE_CHANGED')
    return {'run_id':header['run_id'],'input_sha256':bundle.sha256,'checkpoint_unchanged':True,
        'current_authority_required':True,'old_authority_activated':False}
