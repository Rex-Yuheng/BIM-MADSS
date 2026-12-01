"""Original economic Owner's optional initial installed-service objective.

This is a separate result, not Construction or a replacement for lifecycle cost.
The existing initial-cost kernel keeps each source quote and native billing route.
"""
import copy

from discrete_optimization_r1.contracts import MITTEL_COST_BASIS as BASIS, QUALIFIED_QUOTE_COST_BASIS

from .canonical_env_evaluator import digest
from .canonical_preparation import evaluate_initial_cost, need
from .domain_execution import _result_storage_format, _seal_canonical_result

INPUT_SCHEMA = 'mas-canonical-initial-installation-objective-input/1.0'
RESULT_SCHEMA = 'mas-component-initial-installation-objective/1.0'
RECIPE_RULE = 'mas-selected-fixed-recipe-cost-estimate/1.0'


def adopted_recipe_selection(slot):
    """Require the exact recipe choice applied by original preparation to this Use."""
    cost = slot.get('ECO') or {}
    source = (cost.get('cost_input') or {}).get('source') or {}
    estimate = source.get('reference_recipe_estimate') or {}
    if (cost.get('status') != 'prepared' or cost.get('price_statistic') != 'fixed_reference_recipe_quote'
            or estimate.get('rule_version') != RECIPE_RULE or source.get('currency') != 'EUR'
            or source.get('quantity_unit') != 'm2' or source.get('native_unit') != 'm2'
            or source.get('effective_net_basis') != 'NET_standard_SIRADOS_database_context'):
        return None
    coverage = (slot.get('ENV_input') or {}).get('C_coverage') or {}
    ref = coverage.get('project_selection_ref')
    choices = [item['selection_ref'] for item in slot.get('project_preparation_bindings', [])
        if item.get('kind') == 'bounded_recipe_research']
    return ref if ref and choices == [ref] else None


def comparable_search_initial_cost(initial, slots, *, fixed_recipe):
    """Use the sealed complete initial-service ledger and preserve its own price basis."""
    if (not initial or initial['status'] != 'available' or not initial['complete_initial_service_coverage']
            or initial.get('unit') != 'EUR'):
        return False
    if initial['basis'] == BASIS:
        return True
    if not fixed_recipe or initial['basis'] != QUALIFIED_QUOTE_COST_BASIS:
        return False
    if (initial.get('additional_scaffolding_included') is not False
            or initial.get('source_installed_service_boundary_preserved') is not True):
        return False
    bindings = {slot['slot_id']: adopted_recipe_selection(slot) for slot in slots}
    recipe_lines = [line for line in initial['lines'] if line.get('research_estimate')]
    return bool(recipe_lines and all(line['operation'] == 'initial_installation' and line['event_year'] == 0
        and line['price']['amount_field'] == 'fixed_reference_recipe_quote' and line['price']['net_basis'] == 'net'
        and line['price']['unit'] == 'EUR/m2' and line['billed_native_quantity']['unit'] == 'm2'
        and all(bindings.get(slot_id) for slot_id in line['consumer_slot_ids'])
        for line in recipe_lines))


def evaluate_initial_installation(prepared, expected_slot_ids):
    """Sum only complete, unique physical year-zero installed-service charges."""
    from assessment_bounds_r1.assessment_bounds import _sum
    expected = set(expected_slot_ids)
    need(bool(expected) and len(expected) == len(expected_slot_ids), 'EXACT_EXPECTED_INITIAL_SLOT_INVENTORY_REQUIRED')
    slots = prepared['slots']
    ids = [row['slot_id'] for row in slots]
    need(len(ids) == len(set(ids)), 'DUPLICATE_INITIAL_COST_SLOT_REFUSED')
    reasons = [] if set(ids) == expected else ['INCOMPLETE_REQUIRED_INITIAL_SLOT_INVENTORY']
    groups, unavailable = {}, []
    for slot in slots:
        cost = slot['ECO']
        if cost.get('status') != 'prepared':
            unavailable.append({'slot_id':slot['slot_id'], 'status':cost.get('status'),
                'reason_codes':copy.deepcopy(cost.get('reason_codes', []))})
            reasons.append('INITIAL_INSTALLED_SERVICE_UNAVAILABLE:'+slot['slot_id'])
            continue
        inputs = cost['cost_input']
        service = inputs['service']
        need(service.get('operation') == 'initial_installation' and cost.get('event_year') == 0
            and cost.get('unit') == 'EUR' and cost.get('tax_basis') in ('NET','net')
            and (cost.get('price_statistic') == 'Mittel' or
                cost.get('price_statistic') == 'fixed_reference_recipe_quote' and
                inputs['source'].get('reference_recipe_estimate',{}).get('rule_version') == RECIPE_RULE), 'EXACT_NET_INITIAL_INSTALLED_SERVICE_REQUIRED')
        key = service['charge_key']
        signature = digest({name:inputs[name] for name in ('source','billing_quantity_lexeme')})
        quantity_proof = digest(service['quantity'])
        group = groups.setdefault(key, {'cost':cost, 'signature':signature, 'quantity_proof':quantity_proof,
            'consumer_slot_ids':[], 'covered_scope_ids':set(), 'conflict':False})
        group['consumer_slot_ids'].append(slot['slot_id'])
        group['covered_scope_ids'].update(service.get('covered_scope_ids', []))
        if signature != group['signature'] or quantity_proof != group['quantity_proof']:
            group['conflict'] = True
    qualified, coverage_owners = {}, {}
    for key, group in groups.items():
        consumers = set(group['consumer_slot_ids'])
        coverage = group['covered_scope_ids']
        if group['conflict']:
            reasons.append('CONFLICTING_DUPLICATE_INITIAL_PHYSICAL_CHARGE:'+key)
            continue
        if len(consumers) > 1 and not consumers.issubset(coverage):
            reasons.append('SHARED_INITIAL_CHARGE_REQUIRES_EXACT_SLOT_COVERAGE:'+key)
            continue
        if coverage and (not coverage.issubset(expected) or not consumers.issubset(coverage)):
            reasons.append('INITIAL_SHARED_CHARGE_EXCEEDS_OR_MISMATCHES_COMPONENT_SCOPE:'+key)
            continue
        claimed = coverage if coverage else consumers
        qualified[key] = (group,claimed)
        for slot_id in claimed:
            coverage_owners.setdefault(slot_id,set()).add(key)
    overlapping = {key for keys in coverage_owners.values() if len(keys) > 1 for key in keys}
    lines, seen_coverage = [], {}
    for key, (group,claimed) in qualified.items():
        if key in overlapping:
            reasons.append('OVERLAPPING_INITIAL_INSTALLED_SERVICE_COVERAGE:'+key)
            continue
        for slot_id in claimed:
            seen_coverage[slot_id] = key
        value = evaluate_initial_cost(group['cost'])
        need(value['status'] == 'available', 'ORIGINAL_INITIAL_COST_KERNEL_RESULT_REQUIRED')
        lines.append({**copy.deepcopy(value['original_cost_line']),
            'consumer_slot_ids':group['consumer_slot_ids'], 'covered_scope_ids':sorted(claimed),
            'deduplicated_consumer_count':len(set(group['consumer_slot_ids']))})
    if set(seen_coverage) != expected:
        reasons.append('INCOMPLETE_INITIAL_INSTALLED_SERVICE_CHARGE_COVERAGE')
    subtotal = _sum([line['value_lexeme'] for line in lines]) if lines else None
    result = {'schema_version':RESULT_SCHEMA, 'status':'available' if not reasons else 'unknown',
        'scope':copy.deepcopy(prepared['scope']), 'basis':(QUALIFIED_QUOTE_COST_BASIS
            if any(line.get('research_estimate') for line in lines) else BASIS), 'unit':'EUR', 'event_year':0,
        'value_lexeme':subtotal if not reasons else None, 'known_subtotal_lexeme':subtotal,
        'complete_initial_service_coverage':not reasons, 'expected_slot_ids':sorted(expected),
        'lines':lines, 'unavailable_slots':unavailable, 'reason_codes':list(dict.fromkeys(reasons)),
        'additional_scaffolding_included':False, 'source_installed_service_boundary_preserved':True,
        'lifecycle_cost_result_replaced':False, 'formal_search_runtime_enabled':False,
        'semantic_owner':'economic_performance_screening_agent'}
    from .domain_execution import _evidence_rows
    evidence = _evidence_rows(slots)
    if evidence:
        result.update(source_evidence=evidence, calculation_scope='provisional_early_screening', formal_admission_allowed=False)
    return result


def initial_input(owner, prepared, definition_ref=None):
    """Exact original cost operands shared by the request and scientific Owner."""
    from discrete_optimization_r1.contracts import initial_objective_definition_ref
    if definition_ref is None:
        definition_ref = initial_objective_definition_ref()
    expected = [row['slot_id'] for row in owner.catalogue['material_slots']
        if row['main_component_id'] == prepared['scope']['component_category']]
    return {'schema_version':INPUT_SCHEMA, 'scope':prepared['scope'], 'expected_slot_ids':expected,
        'objective_definition_ref':definition_ref,
        'slots':[{'slot_id':row['slot_id'], 'ECO':row['ECO'],
            **({'source_evidence':copy.deepcopy(row['source_evidence'])} if row.get('source_evidence') else {})}
            for row in prepared['slots']]}


def execute_initial_installation(owner, current, prepared, *, definition_ref=None):
    """Use the original serial Owner, namespace, claim, seal and exact readback."""
    owner._permission('analyze_assessment')
    need(digest(prepared) == current['input_sha256'] and prepared['scope'] == current['scope'],
        'CANONICAL_PREPARED_CANDIDATE_INPUT_HASH_OR_SCOPE_CHANGED')
    validation_input = {**prepared, 'lifecycle_cost_input':None}
    owner._revalidate(validation_input)
    bundle = initial_input(owner, prepared, definition_ref)
    expected = bundle['expected_slot_ids']
    definition_ref = bundle['objective_definition_ref']
    sha, scope = digest(bundle), prepared['scope']
    prep = 'canonical-initial-installation:'+sha
    namespace = owner.entry.namespace
    with owner.entry.mutex:
        original = namespace.preparation(current['preparation_id'],scope,current['input_sha256'])
        need(digest(original) == current['input_sha256'], 'CANONICAL_INITIAL_OBJECTIVE_ORIGINAL_INPUT_REQUIRED')
        namespace.prepare(prep,scope,sha,bundle)
        job, execute = namespace.claim(prep,'canonical-initial-installation-analyze:'+sha,scope,sha)
        if not execute:
            return namespace.status(job,scope,sha)
        try:
            facts = evaluate_initial_installation(prepared,expected)
            facts['consumed_input_sha256'] = sha
            facts['objective_definition_ref'] = definition_ref
            owner._revalidate(validation_input)
            authority = owner._permission('analyze_assessment')
            storage = _result_storage_format(owner, authority, permit_compact=True, optimization=True)
            return _seal_canonical_result(owner, job, scope, sha, facts, storage_format=storage)
        except BaseException as primary:
            owner.entry.last_failure = primary
            try:
                namespace.terminal(job,scope,sha,'FAILED')
            except BaseException as secondary:
                owner.entry.secondary_failures.append(secondary)
            raise
