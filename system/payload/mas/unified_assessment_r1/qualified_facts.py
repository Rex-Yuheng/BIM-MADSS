"""Typed source/native fact joins; arithmetic remains in the original kernels."""
from copy import deepcopy
from decimal import Decimal
import re

MATERIAL_FACTS = 'mas-qualified-material-facts/1.0'
CONDITION_RULES = 'mas-service-condition-rules/1.0'
USE_RULES = 'mas-material-use-applicability/1.0'
LIFE_SELECTION = 'mas-material-service-life-selection/1.0'
WALL_USAGE = {0: 'NonBearing', 1: 'Bearing', 2: 'Shear', 3: 'Combined'}
NATIVE_FACTS = {'component_category': None, 'wall_structural_usage': None,
    'member_thickness': 'm', 'member_service_area': 'm2', 'member_net_volume': 'm3',
    'individual_glazing_area': 'm2', 'glazing_pane_thicknesses': 'mm',
    'component_reference_area': 'm2', 'group_thickness': 'm', 'workfront_billing_quantity': '*'}
COMPONENT_FACTS = {'component_category', 'wall_structural_usage', 'component_reference_area'}
WORK_SCOPE_FACTS = {'group_thickness', 'workfront_billing_quantity'}


def need(ok, reason):
    if not ok:
        raise ValueError(reason)


def _code(value):
    return type(value) is str and re.fullmatch(r'[a-z][a-z0-9_]*', value) is not None


def validate_value(value, *, membership=False, extra_units=()):
    need(type(value) is dict and set(value) == {'value', 'unit'}, 'QUALIFIED_FACT_VALUE_REQUIRED')
    unit, body = value['unit'], value['value']
    need(unit is None or unit in ('m', 'mm', 'm2', 'm3', 'kg', 'kg/m3', *extra_units), 'QUALIFIED_FACT_UNIT_UNSUPPORTED')
    values = body if type(body) is list else [body]
    need(bool(values) and len(values) <= 128, 'QUALIFIED_FACT_NONEMPTY_VALUE_REQUIRED')
    if membership:
        need(type(body) is list and unit is None, 'QUALIFIED_FACT_CATEGORICAL_MEMBERSHIP_REQUIRED')
    for item in values:
        if unit is None:
            need(type(item) is bool or _code(item) or item in tuple(WALL_USAGE.values()),
                 'QUALIFIED_FACT_ENGLISH_CODE_REQUIRED')
        elif unit == 'code' and 'code' in extra_units:
            need(type(item) is str and 0 < len(item) <= 128
                 and re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9 _.,/()+:%*^=<>-]*', item) is not None,
                 'QUALIFIED_FACT_TECHNICAL_CODE_REQUIRED')
        else:
            need(type(item) is str, 'QUALIFIED_FACT_DECIMAL_LEXEME_REQUIRED')
            try:
                valid = Decimal(item).is_finite()
            except ArithmeticError:
                valid = False
            need(valid, 'QUALIFIED_FACT_FINITE_NUMBER_REQUIRED')


def validate_material_facts(value):
    need(type(value) is dict and set(value) == {'schema_version', 'values'}
         and value['schema_version'] == MATERIAL_FACTS and type(value['values']) is dict
         and len(value['values']) <= 128, 'QUALIFIED_MATERIAL_FACTS_REQUIRED')
    for name, fact in value['values'].items():
        need(_code(name), 'QUALIFIED_FACT_ENGLISH_KEY_REQUIRED')
        validate_value(fact)
    return value


def validate_installed_scope(value):
    """Source price coverage only; it never asserts actual project applicability."""
    need(type(value) is dict and set(value) == {'schema_version', 'included', 'excluded', 'unknown'}
         and value['schema_version'] == 'mas-installed-service-scope/1.0', 'INSTALLED_SERVICE_SCOPE_REQUIRED')
    seen = set()
    for status in ('included', 'excluded', 'unknown'):
        terms = value[status]
        # Null means not declared; an empty list means explicitly no listed terms.
        if terms is None:
            continue
        need(type(terms) is list and len(terms) <= 128, 'INSTALLED_SCOPE_TERMS_REQUIRED')
        for term in terms:
            need(type(term) is dict and set(term) in (
                {'operation', 'subject'}, {'operation', 'subject', 'qualifiers'})
                 and _code(term['operation']) and _code(term['subject']), 'INSTALLED_SCOPE_ENGLISH_TERM_REQUIRED')
            qualifiers = term.get('qualifiers', {})
            need(type(qualifiers) is dict and len(qualifiers) <= 128, 'INSTALLED_SCOPE_QUALIFIERS_REQUIRED')
            for name, fact in qualifiers.items():
                need(_code(name), 'QUALIFIED_FACT_ENGLISH_KEY_REQUIRED')
                validate_value(fact, extra_units=('1', 'cm', 'week', 'code'))
            import json
            key = json.dumps({**term, 'qualifiers': qualifiers}, sort_keys=True, separators=(',', ':'))
            need(key not in seen, 'INSTALLED_SCOPE_DUPLICATE_OR_CONFLICT')
            seen.add(key)
    return value


def _rule_branches(rule):
    need(type(rule) is dict, 'STRUCTURED_RULE_REQUIRED')
    if set(rule) == {'any'}:
        need(type(rule['any']) is list and 1 < len(rule['any']) <= 8,
             'STRUCTURED_RULE_BOUNDED_ALTERNATIVES_REQUIRED')
        branches = rule['any']
    else:
        branches = [rule]
    for branch in branches:
        need(type(branch) is dict and set(branch) in ({'all'}, {'unresolved'}),
             'STRUCTURED_RULE_LEAF_REQUIRED')
        if 'unresolved' in branch:
            need(_code(branch['unresolved']), 'STRUCTURED_RULE_UNRESOLVED_REASON_REQUIRED')
    return branches


def _validate_clauses(rule, slots, allowed_bases):
    for branch in _rule_branches(rule):
        if 'all' in branch:
            _validate_all(branch, slots, allowed_bases)


def _validate_all(rule, slots, allowed_bases):
    need(type(rule) is dict and set(rule) == {'all'} and type(rule['all']) is list
         and 0 < len(rule['all']) <= 64, 'STRUCTURED_RULE_ALL_CLAUSES_REQUIRED')
    for clause in rule['all']:
        need(type(clause) is dict and set(clause) in (
            {'target', 'fact', 'operator', 'expected'},
            {'target', 'fact', 'operator', 'expected', 'member_slots'}), 'STRUCTURED_RULE_CLAUSE_REQUIRED')
        target, fact, op = clause['target'], clause['fact'], clause['operator']
        need(target in ('component', 'each_member', 'work_scope', *slots), 'STRUCTURED_RULE_COVERED_TARGET_REQUIRED')
        need(type(fact) is str and fact.count('/') == 1, 'STRUCTURED_RULE_FACT_PATH_REQUIRED')
        root, name = fact.split('/')
        need(root in ('material', 'native', 'project') and _code(name), 'STRUCTURED_RULE_FACT_ROOT_UNSUPPORTED')
        if 'member_slots' in clause:
            members = clause['member_slots']
            need(target == 'work_scope' and fact == 'native/group_thickness'
                 and type(members) is list and bool(members) and all(type(m) is str for m in members)
                 and len(set(members)) == len(members) and set(members) <= set(slots),
                 'STRUCTURED_RULE_GROUP_MEMBERS_REQUIRED')
        if root in ('material', 'project'):
            need(target not in ('component', 'work_scope'), 'STRUCTURED_RULE_MEMBER_REQUIRED')
            if root == 'project':
                need(bool({'explicit_project_declaration', 'reviewed_project_evidence'} & set(allowed_bases)),
                     'STRUCTURED_RULE_PROJECT_EVIDENCE_NOT_PERMITTED')
        else:
            need(name in NATIVE_FACTS and (target == 'component') == (name in COMPONENT_FACTS)
                 and (target == 'work_scope') == (name in WORK_SCOPE_FACTS), 'STRUCTURED_RULE_NATIVE_GRAIN_MISMATCH')
            need(NATIVE_FACTS[name] == '*' or clause['expected']['unit'] == NATIVE_FACTS[name],
                 'STRUCTURED_RULE_NATIVE_UNIT_MISMATCH')
        need(op in ('equals', 'in', 'at_most', 'at_least', 'greater_than'), 'STRUCTURED_RULE_OPERATOR_UNSUPPORTED')
        validate_value(clause['expected'], membership=op == 'in')
        if op in ('at_most', 'at_least', 'greater_than'):
            need(clause['expected']['unit'] is not None and type(clause['expected']['value']) is str,
                 'STRUCTURED_RULE_SCALAR_BOUND_REQUIRED')


def validate_condition_rules(value, uses, slots):
    need(type(value) is dict and set(value) == {'schema_version', 'uses'}
         and value['schema_version'] == CONDITION_RULES and type(value['uses']) is list
         and 0 < len(value['uses']) <= len(uses), 'STRUCTURED_SERVICE_RULES_REQUIRED')
    declared = {(u['use_id'], u['use_version']): u for u in uses}
    seen = set()
    for row in value['uses']:
        need(type(row) is dict and set(row) in (
            {'use_id', 'use_version', 'conditions'},
            {'use_id', 'use_version', 'conditions', 'scope'}), 'STRUCTURED_USE_RULE_REQUIRED')
        key = (row['use_id'], row['use_version'])
        need(key in declared and key not in seen, 'STRUCTURED_RULE_EXACT_USE_REQUIRED')
        seen.add(key)
        required = {r['condition_id']: r for r in declared[key]['required_conditions']}
        need(type(row['conditions']) is dict and (bool(row['conditions']) or 'scope' in row)
             and set(row['conditions']) <= set(required), 'STRUCTURED_RULE_REQUIRED_CONDITION_NOT_FOUND')
        if 'scope' in row:
            scope = row['scope']
            need(type(scope) is dict and set(scope) == {'rule', 'allowed_evidence_bases'},
                 'STRUCTURED_USE_SCOPE_REQUIRED')
            bases = scope['allowed_evidence_bases']
            need(type(bases) is list and bool(bases) and all(type(b) is str for b in bases)
                 and len(set(bases)) == len(bases) and set(bases) <= {
                     'frozen_native_measurement', 'reviewed_project_evidence', 'explicit_project_declaration'},
                 'STRUCTURED_USE_SCOPE_EVIDENCE_BASES_REQUIRED')
            _validate_clauses(scope['rule'], slots, bases)
        for condition_name, rule in row['conditions'].items():
            need(required[condition_name]['operator'] == 'equals' and required[condition_name]['expected'] == {'value': True, 'unit': None},
                 'STRUCTURED_RULE_DERIVED_BOOLEAN_USE_REQUIRED')
            _validate_clauses(rule, slots, required[condition_name]['allowed_evidence_bases'])
    return value


def validate_material_use_rules(value):
    need(type(value) is dict and set(value) == {'schema_version', 'claims'}
         and value['schema_version'] == USE_RULES and type(value['claims']) is dict
         and bool(value['claims']) and set(value['claims']) <= {'service_life', 'environment', 'initial_installation'},
         'MATERIAL_USE_APPLICABILITY_RULES_REQUIRED')
    for rule in value['claims'].values():
        _validate_clauses(rule, (), ('frozen_native_measurement',))
        # This carrier currently transports the shared native role facts only.
        need(all(c['target'] == 'component' and c['fact'] in (
            'native/component_category', 'native/wall_structural_usage')
            for branch in _rule_branches(rule) for c in branch.get('all', [])),
            'MATERIAL_USE_NATIVE_ROLE_FACT_REQUIRED')
    return value


def material_use_applicability(use, native):
    rules = use.get('applicability_rules')
    if rules is None:
        return {}
    validate_material_use_rules(rules)
    native = native or {}
    observation = native.get('native_observation_ref') or {}
    task = {'freeze_ref': {'component_category': native.get('component_category')},
            'wall_structural_usage_fact': wall_usage_fact(native),
            'frozen_input_ref': {'record_id': 'native-observation:' + observation.get('sha256', ''),
                                 'sha256': observation.get('sha256')}}
    return {claim: resolve_condition(task, {}, (), rule, allowed_bases=('frozen_native_measurement',))
            for claim, rule in rules['claims'].items()}


def validate_service_life_selection(value):
    """Source-defined alternatives; never infer a lifetime from a product ID."""
    need(type(value) is dict and set(value) == {'schema_version', 'cases'}
         and value['schema_version'] == LIFE_SELECTION and type(value['cases']) is list
         and 0 < len(value['cases']) <= 32, 'SERVICE_LIFE_SELECTION_REQUIRED')
    seen = set()
    for case in value['cases']:
        need(type(case) is dict and set(case) == {'case_id', 'applicability_rules', 'service_life'}
             and _code(case['case_id']) and case['case_id'] not in seen, 'SERVICE_LIFE_CASE_ID_REQUIRED')
        seen.add(case['case_id'])
        validate_material_use_rules(case['applicability_rules'])
        need(set(case['applicability_rules']['claims']) == {'service_life'}, 'SERVICE_LIFE_CASE_CLAIM_REQUIRED')
        life = case['service_life']
        need(type(life) is dict and type(life.get('code')) is str and bool(life['code'])
             and type(life.get('sheet')) is str and bool(life['sheet'])
             and type(life.get('excel_row')) is int and life['excel_row'] > 0,
             'SERVICE_LIFE_CASE_SOURCE_ROW_REQUIRED')
        ref = life.get('source_document_ref')
        need(type(ref) is dict and set(ref) == {'sha256', 'bytes'}
             and type(ref['sha256']) is str and re.fullmatch('[a-f0-9]{64}', ref['sha256'])
             and type(ref['bytes']) is int and ref['bytes'] > 0, 'SERVICE_LIFE_CASE_SOURCE_DOCUMENT_REQUIRED')
        from .canonical_preparation import _normalize_service_life
        need(_normalize_service_life(life)['value_kind'] != 'unknown', 'SERVICE_LIFE_CASE_TYPED_VALUE_REQUIRED')
    return value


def selected_service_life(use, native):
    selection = use.get('service_life_selection')
    if selection is None:
        return deepcopy(use.get('service_life') or {}), None
    validate_service_life_selection(selection)
    verdicts = [(case, material_use_applicability(case, native)['service_life']) for case in selection['cases']]
    matches = [(case, verdict) for case, verdict in verdicts if verdict['condition_state'] == 'satisfied']
    if len(matches) == 1 and all(verdict['condition_state'] in ('satisfied', 'not_satisfied') for _, verdict in verdicts):
        case, verdict = matches[0]
        return deepcopy(case['service_life']), {**deepcopy(verdict), 'selected_case_id': case['case_id'],
            'source_life_selection': deepcopy(selection)}
    state = 'conflict' if len(matches) > 1 else 'missing'
    return {}, {'condition_state': state, 'reason': 'SERVICE_LIFE_UNIQUE_APPLICABLE_SOURCE_REQUIRED',
                'case_verdicts': [{'case_id': case['case_id'], **verdict} for case, verdict in verdicts]}


def wall_usage_fact(native):
    """An absent old capture is unknown, never non-bearing."""
    observed = native.get('wall_structural_usage')
    if observed is None:
        return {'status': 'missing', 'reason': 'NATIVE_WALL_STRUCTURAL_USAGE_NOT_CAPTURED'}
    if observed.get('status') != 'available':
        return {'status': 'missing', 'reason': observed.get('reason', 'NATIVE_WALL_STRUCTURAL_USAGE_UNAVAILABLE')}
    if (observed.get('schema_version') != 'mas-native-wall-structural-usage/1.0'
            or observed.get('source_api') != 'Autodesk.Revit.DB.Wall.StructuralUsage'
            or native.get('component_category') not in ('internal_wall', 'external_wall')
            or observed.get('native_owner', {}).get('unique_id') != native.get('component_instance_id')
            or type(observed.get('native_value')) is not int
            or WALL_USAGE.get(observed['native_value']) != observed.get('value')):
        return {'status': 'conflict', 'reason': 'NATIVE_WALL_STRUCTURAL_USAGE_BINDING_CONFLICT'}
    ref = native['native_observation_ref']
    return {'status': 'available', 'value': observed['value'], 'unit': None,
            'source_refs': [{'record_id': 'native-observation:' + ref['sha256'], 'sha256': ref['sha256']}],
            'native_observation_ref': deepcopy(ref)}


def validate_project_facts(value, slots):
    need(type(value) is dict and set(value) == {'schema_version', 'members'}
         and value['schema_version'] == 'mas-scoped-project-facts/1.0'
         and type(value['members']) is dict and set(value['members']) <= set(slots),
         'SCOPED_PROJECT_FACTS_REQUIRED')
    for facts in value['members'].values():
        validate_material_facts({'schema_version': MATERIAL_FACTS, 'values': facts})


# Early-estimate project-fact derivation (BIM-MAS chain, owner-approved 2026-11-23). The rules are
# the 'project_derivations' of the data delivery's fact_vocabulary.json, pinned here by its sha256.
early_estimate_policy_ref = {'record_id': 'bim-mas-fact-vocabulary:v1.18:project_derivations',
                             'sha256': '169adbda876df6ebb7a06bcd20cdd7be7fad8f7b9f8c9f03799aa393a43af470'}
_core_suffixes = ('_core_structure', '_loadbearing_structure')
_masonry = {'clay_brick', 'calcium_silicate_masonry', 'aerated_concrete', 'gypsum_block'}
_concrete = {'reinforced_concrete', 'unreinforced_concrete'}
_board_insulation = {'expanded_polystyrene', 'extruded_polystyrene', 'mineral_wool', 'polyurethane_foam',
                     'wood_fibre_insulation'}
_ceilings = {'floor_underside_finish', 'roof_interior_finish'}
derivation_hits = {}


def _layer_class(objects, token):
    row = objects.get(token) or {}
    value = (row.get('subject') or {}).get('material_class_id')
    if value is None:
        fact = ((row.get('qualified_material_facts') or {}).get('values') or {}).get('material_class_id') or {}
        value = fact.get('value')
    return value


def _layer_at(objects, index):
    hits = [token for token, row in objects.items() if row.get('native_layer_index') == index]
    return hits[0] if len(hits) == 1 else None


def _neighbours(objects, target):
    index = (objects.get(target) or {}).get('native_layer_index')
    if type(index) is not int:
        return None, None
    return _layer_at(objects, index - 1), _layer_at(objects, index + 1)


def _towards_core(objects, target):
    """The adjacent layer on the side of the component's structural core."""
    before, after = _neighbours(objects, target)
    index = (objects.get(target) or {}).get('native_layer_index')
    cores = [row['native_layer_index'] for token, row in objects.items()
             if token.endswith(_core_suffixes) and type(row.get('native_layer_index')) is int]
    if type(index) is not int or len(cores) != 1:
        return None
    return after if cores[0] > index else before if cores[0] < index else None


def _core_class(objects):
    cores = [token for token in objects if token.endswith(_core_suffixes)]
    return _layer_class(objects, cores[0]) if len(cores) == 1 else None


def _derive(objects, target, name):
    """(value, rule) for one project fact from the frozen layer stack, or None."""
    own = _layer_class(objects, target)
    before, after = _neighbours(objects, target)
    if name == 'actual_installation_system':
        # Adjacency, not the Revit layer order: a wall or floor type may list its layers either
        # exterior-first or interior-first (audit 2026-11-24, external walls 02/04).
        if target in ('floor_screed_load_distribution', 'floor_screed') and {'floor_insulation', 'foundation_insulation'} & {before, after}:
            return 'floating_screed', 'screed directly on insulation'
        if target in ('floor_insulation', 'foundation_insulation') and {'floor_screed_load_distribution', 'floor_screed'} & {before, after}:
            return 'under_floating_screed', 'insulation directly under screed'
        inward = _towards_core(objects, target)
        outward = (after if inward == before else before) if inward is not None else None
        if (target == 'external_wall_exterior_finish' and own == 'plaster' and inward == 'external_wall_insulation'
                and _layer_class(objects, inward) in _board_insulation):
            return 'wdvs', 'render directly on external wall insulation board'
        if (target == 'external_wall_insulation' and outward == 'external_wall_exterior_finish'
                and _layer_class(objects, outward) == 'plaster' and own in _board_insulation):
            return 'wdvs', 'insulation board directly under render'
        if target in ('external_wall_insulation', 'roof_insulation') and 'solid_timber' in (
                _layer_class(objects, before), _layer_class(objects, after)):
            return 'intermediate_cavity', 'insulation next to a solid timber structural layer'
        return None
    if name == 'actual_substrate_kind':
        if target == 'external_wall_exterior_finish':
            system = _derive(objects, target, 'actual_installation_system')
            if system and system[0] == 'wdvs':
                return 'reinforcing_layer', 'render of an ETICS (wdvs) build-up'
            substrate = _towards_core(objects, target)
            if substrate and substrate.endswith(_core_suffixes) and _layer_class(objects, substrate) in _masonry:
                return 'masonry', 'render directly on a masonry core'
            return None
        if target in ('internal_wall_finish_side_a', 'internal_wall_finish_side_b', 'external_wall_interior_finish'):
            core = _core_class(objects)
            if core in _masonry:
                return 'masonry', 'finish on a masonry core'
            if core in _concrete:
                return 'concrete', 'finish on a concrete core'
            return None
        if target == 'roof_surface' and after == 'roof_waterproofing':
            return 'roof_waterproofing', 'roof surface directly on the waterproofing'
        return None
    if name == 'actual_substrate_material' and target == 'external_wall_exterior_finish':
        substrate = _towards_core(objects, target)
        if substrate and substrate.endswith(_core_suffixes) and _layer_class(objects, substrate):
            return _layer_class(objects, substrate), 'material class of the core the render sits on'
        return None
    if name == 'direct_substrate_contact' and target == 'external_wall_exterior_finish':
        substrate = _towards_core(objects, target)
        if substrate is None:
            return None
        return substrate.endswith(_core_suffixes), 'render adjacent to the core layer'
    if name == 'actual_application':
        if target.endswith('_insulation'):
            return 'insulation', 'insulation slot'
        if target == 'roof_surface':
            return 'roof_covering', 'roof surface slot'
        if own == 'plaster':
            return ('ceiling_plaster' if target in _ceilings else 'wall_plaster'), 'wet-applied plaster layer'
        if own in ('gypsum_board', 'gypsum_fibreboard'):
            return ('board_ceiling' if target in _ceilings else 'dry_wall_lining'), 'gypsum board layer'
        if own in ('ceramic_tile', 'natural_stone') and '_wall_' in target:
            return 'wall_cladding', 'tile or stone cladding layer'
        return None
    if name == 'plaster_removal_extent' and '_finish' in target and own == 'plaster':
        return 'complete_to_substrate', 'the whole plaster layer exits in this event'
    if name == 'substrate_cleaning_included' and '_finish' in target and own == 'plaster':
        return True, 'plaster stripped to the substrate including cleaning'
    if name == 'tile_bedding_system' and own in ('ceramic_tile', 'natural_stone'):
        return 'thin_bed', 'early-estimate default bedding'
    if name == 'heated_screed' and target in ('floor_screed_load_distribution', 'floor_screed'):
        return False, 'early-estimate default: unheated screed (MAS_HeatedScreed empty)'
    if name == 'plaster_coat_system':
        facts = ((objects.get(target) or {}).get('qualified_material_facts') or {}).get('values') or {}
        if 'plaster_coat_system' in facts:
            return facts['plaster_coat_system'].get('value'), 'coat system of the material record'
    return None


def derived_project_fact(task, objects, target, name):
    """Resolve a project fact with the vocabulary's fact rules (material, type parameter, DRV, DEF)."""
    if target not in objects:
        return None
    stack = Stack(objects, type_facts=task.get('mas_type_facts'), glazing_operations=task.get('glazing_operations'),
                  accept_defaults=task.get('accept_early_defaults', True))
    found = stack.resolve(target, 'project/' + name)
    if found is None or found['value'] is None:
        return None
    value = found['value']
    key = '%s|%s|%s' % (name, target, value)
    derivation_hits.setdefault(key, set()).add(task.get('freeze_ref', {}).get('component_instance_id'))
    return {'status': 'available', 'value': value, 'unit': None,
            'derived': '%s %s: %s' % (found['provider'], found['rule_id'], found['basis']),
            'provider': found['provider'], 'rule_id': found['rule_id'],
            'evidence_basis': 'derived_native_layer_stack',
            'source_refs': [deepcopy(RULES_REF), deepcopy(task['frozen_input_ref'])]}


def _material_source(objects, target):
    obj = objects.get(target, {})
    source = obj.get('source_material_binding')
    legacy = obj.get('material_binding')
    need(source is None or legacy is None or source == legacy,
         'QUALIFIED_MATERIAL_SOURCE_BINDING_CHANGED')
    return source if source is not None else (legacy or {})


def _fact(task, objects, target, path, *, tokens, declared, measurement):
    root, name = path.split('/')
    if root == 'material':
        source = objects.get(target, {}).get('qualified_material_facts')
        if source is not None and name in source['values']:
            ref = _material_source(objects, target).get('record_ref')
            need(type(ref) is dict, 'QUALIFIED_MATERIAL_SOURCE_BINDING_REQUIRED')
            return {'status': 'available', **deepcopy(source['values'][name]),
                    'source_refs': [{'record_id': ref['permanent_id'] + '@' + ref['record_version'], 'sha256': ref['sha256']}]}
    elif root == 'project':
        # What the Revit model states (MAS_Glazing_Operation on the pane or its type) is the
        # source of truth for the glazing system; an older saved review cannot override it.
        operation = (task.get('glazing_operations') or {}).get(target)
        if name == 'actual_glazing_system':
            from .normal_pool_lifecycle import _rebind_trace
            _rebind_trace((task.get('freeze_ref') or {}).get('component_instance_id'), 'glazing_fact', target=target,
                          operation=operation, declared=declared.get('project_facts', {}).get('members', {}).get(target, {}).get(name),
                          reviewed=((declared.get('project_review') or {}).get('project_facts', {}).get('members', {}).get(target, {}).get(name)),
                          declaration=str((declared.get('declaration_ref') or {}))[:160])
        if name == 'actual_glazing_system' and operation and str(operation.get('value_origin', '')).startswith('native_'):
            derived = derived_project_fact(task, objects, target, name)
            if derived is not None:
                return derived
        value = declared.get('project_facts', {}).get('members', {}).get(target, {}).get(name)
        review = declared.get('project_review') or {}
        reviewed = review.get('project_facts', {}).get('members', {}).get(target, {}).get(name)
        if value is not None and reviewed is not None and value != reviewed:
            return {'status': 'conflict', 'reason': 'PROJECT_FACT_REVIEW_CONFLICT'}
        if reviewed is not None:
            material = _material_source(objects, target).get('record_ref') or {}
            bound = review.get('materials', {}).get(target)
            if bound != {k: material.get(k) for k in ('permanent_id', 'record_version')}:
                return {'status': 'conflict', 'reason': 'PROJECT_FACT_REVIEW_MATERIAL_CHANGED'}
            value = reviewed
        if value is not None and declared.get('declaration_ref'):
            return {'status': 'available', **deepcopy(value), 'source_refs': [deepcopy(declared['declaration_ref'])],
                    'evidence_basis': 'reviewed_project_evidence' if reviewed is not None else 'explicit_project_declaration'}
        if value is None and reviewed is None:
            # Early-estimate policy (owner-approved 2026-11-23): without a declaration the fact is
            # derived from the frozen Revit layer order and neighbouring material classes.
            derived = derived_project_fact(task, objects, target, name)
            if derived is not None:
                return derived
    elif name == 'component_category':
        category = task['freeze_ref'].get('component_category')
        if category:
            return {'status': 'available', 'value': category, 'unit': None, 'source_refs': [task['frozen_input_ref']]}
    elif name == 'wall_structural_usage':
        return task.get('wall_structural_usage_fact', {'status': 'missing'})
    elif name == 'member_thickness':
        value = objects.get(target, {}).get('subject', {}).get('thickness_m')
        if value is not None:
            return {'status': 'available', 'value': str(value), 'unit': 'm', 'source_refs': [task['frozen_input_ref']]}
    elif name in ('member_service_area', 'member_net_volume'):
        value = task.get('quantities', {}).get(target, {}).get(NATIVE_FACTS[name])
        if value is not None:
            return {'status': 'available', **deepcopy(value), 'source_refs': [task['frozen_input_ref']]}
    elif name == 'glazing_pane_thicknesses':
        value = task.get('glazing_build_ups', {}).get(target, {})
        # Filled only from the accepted native assembly declaration, never source nominal thickness.
        layers = value.get('actual_mm')
        if value.get('status') == 'applicable' and type(layers) is list and len(layers) >= 3:
            return {'status': 'available', 'value': [str(v) for v in layers[::2]], 'unit': 'mm', 'source_refs': [task['frozen_input_ref']]}
    elif name == 'individual_glazing_area':
        if target in task.get('glazing_build_ups', {}):
            value = task.get('quantities', {}).get(target, {}).get('m2')
            if value is not None:
                return {'status': 'available', **deepcopy(value), 'source_refs': [task['frozen_input_ref']]}
    elif name == 'component_reference_area':
        value = task.get('component_reference_area')
        if value is not None:
            return {'status': 'available', **deepcopy(value), 'source_refs': [task['frozen_input_ref']]}
    elif name == 'group_thickness':
        values = [objects.get(t, {}).get('subject', {}).get('thickness_m') for t in tokens]
        if values and all(v is not None for v in values):
            return {'status': 'available', 'value': str(sum(Decimal(str(v)) for v in values)),
                    'unit': 'm', 'source_refs': [task['frozen_input_ref']]}
    elif name == 'workfront_billing_quantity' and measurement is not None:
        return {'status': 'available', **{k: deepcopy(measurement[k]) for k in ('value', 'unit', 'source_refs')}}
    elif name == 'workfront_billing_quantity' and tokens:
        # Without a separate measurement the work front is the members' own Revit face area (vocabulary
        # native fact, HOST_AREA_COMPUTED); the layers of one face must agree, they are never summed.
        values = [task.get('quantities', {}).get(token, {}).get('m2') for token in tokens]
        if values and all(type(v) is dict and v.get('unit') == 'm2' for v in values):
            first = Decimal(str(values[0]['value']))
            if all(abs(Decimal(str(v['value'])) - first) <= max(Decimal('0.01'), first * Decimal('0.001')) for v in values):
                return {'status': 'available', 'value': str(values[0]['value']), 'unit': 'm2',
                        'source_refs': [task['frozen_input_ref']]}
    return {'status': 'missing', 'reason': 'QUALIFIED_FACT_NOT_AVAILABLE', 'fact': path, 'target': target}


def condition_rule(service, name):
    container = service.get('uploaded_removal_projection', {}).get('condition_rules')
    if container is None:
        return None
    use = service['service_use']
    rows = [r for r in container['uses'] if (r['use_id'], r['use_version']) == (use['use_id'], use['use_version'])]
    return rows[0]['conditions'].get(name) if len(rows) == 1 else None


def service_scope_rule(service):
    container = service.get('uploaded_removal_projection', {}).get('condition_rules') or {}
    use = service['service_use']
    rows = [r for r in container.get('uses', [])
            if (r['use_id'], r['use_version']) == (use['use_id'], use['use_version'])]
    return rows[0].get('scope') if len(rows) == 1 else None


def optional_service_members(service):
    applicability = service.get('uploaded_removal_projection', {}).get('applicability') or {}
    return {row['slot_id'] for row in applicability.get('members', []) if row.get('required') is False}


def resolve_condition(task, objects, tokens, rule, *, declared=None, measurement=None, allowed_bases=(), optional_targets=()):
    """A governed missing/false fact never falls back to a manually asserted true."""
    if 'any' in rule:
        results = [resolve_condition(task, objects, tokens, branch, declared=declared,
                   measurement=measurement, allowed_bases=allowed_bases,
                   optional_targets=optional_targets) for branch in rule['any']]
        # Each alternative is a complete conjunction; never mix facts across branches.
        satisfied = [r for r in results if r['condition_state'] == 'satisfied']
        if satisfied:
            result = deepcopy(satisfied[0])
        else:
            states = {r['condition_state'] for r in results}
            state = next((s for s in ('conflict', 'missing') if s in states), 'not_satisfied')
            result = deepcopy(next(r for r in results if r['condition_state'] == state))
        result['branch_findings'] = deepcopy(results)
        return result
    if 'unresolved' in rule:
        return {'state': 'missing', 'actual': {'value': False, 'unit': None},
                'evidence_basis': 'frozen_native_measurement', 'source_refs': [],
                'condition_state': 'missing', 'fact_findings': [
                    {'state': 'missing', 'reason': rule['unresolved']}]}
    from .numeric_comparison import compare_conversion_boundary
    findings, refs, bases, derived_notes = [], [], set(), []
    for clause in rule['all']:
        targets = tokens if clause['target'] == 'each_member' else [clause['target']]
        if not targets:
            findings.append({'target': 'each_member', 'fact': clause['fact'], 'state': 'missing'})
        for target in targets:
            if target in optional_targets and target not in tokens:
                findings.append({'target': target, 'fact': clause['fact'], 'state': 'not_applicable'})
                continue
            member_tokens = clause.get('member_slots', tokens)
            member_tokens = [member for member in member_tokens if member not in optional_targets or member in tokens]
            fact = (_fact(task, objects, target, clause['fact'], tokens=member_tokens,
                          declared=declared or {}, measurement=measurement)
                    if set(member_tokens) <= set(tokens) and (target in ('component', 'work_scope') or target in tokens) else
                    {'status': 'missing', 'reason': 'STRUCTURED_RULE_GROUP_MEMBER_NOT_EXITING'})
            state = fact['status']
            if state == 'available':
                basis = fact.get('evidence_basis', 'frozen_native_measurement')
                bases.add(basis)
                expected, op = clause['expected'], clause['operator']
                if basis == 'derived_native_layer_stack':
                    derived_notes.append('%s %s=%s (%s)' % (target, clause['fact'], fact['value'], fact.get('derived')))
                # A derived fact may stand in for a native or declared basis, but its value is still
                # compared with the rule like any other fact.
                derived_allowed = basis == 'derived_native_layer_stack' and set(allowed_bases) & {
                        'frozen_native_measurement', 'explicit_project_declaration', 'reviewed_project_evidence'}
                if basis not in allowed_bases and not derived_allowed:
                    state = 'missing'
                elif fact['unit'] != expected['unit']:
                    state = 'conflict'
                elif op == 'in':
                    state = 'satisfied' if fact['value'] in expected['value'] else 'not_satisfied'
                elif expected['unit'] is None:
                    state = 'satisfied' if type(fact['value']) is type(expected['value']) and fact['value'] == expected['value'] else 'not_satisfied'
                else:
                    try:
                        a, b = fact['value'], expected['value']
                        def matches(actual, limit):
                            actual, limit = Decimal(str(actual)), Decimal(str(limit))
                            if clause['fact'].startswith('native/'):
                                return compare_conversion_boundary(actual, limit, op,
                                    native_scale=1000 if expected['unit'] == 'mm' else 1)
                            return {'equals': actual == limit, 'at_most': actual <= limit,
                                    'at_least': actual >= limit, 'greater_than': actual > limit}[op]
                        if op == 'equals':
                            same = (len(a) == len(b) and all(matches(x, y) for x, y in zip(a, b))) if type(a) is list and type(b) is list else (False if type(a) is list or type(b) is list else matches(a, b))
                        else:
                            same = matches(a, b)
                        state = 'satisfied' if same else 'not_satisfied'
                    except (ValueError, TypeError, ArithmeticError):
                        state = 'conflict'
                refs.extend(deepcopy(fact.get('source_refs', [])))
            findings.append({'target': target, 'fact': clause['fact'], 'state': state})
    states = {f['state'] for f in findings}
    state = next((s for s in ('conflict', 'not_satisfied', 'missing') if s in states), 'satisfied')
    basis = ('explicit_project_declaration' if 'explicit_project_declaration' in bases else
             'reviewed_project_evidence' if 'reviewed_project_evidence' in bases else 'frozen_native_measurement')
    if 'derived_native_layer_stack' in bases and basis == 'frozen_native_measurement' and basis not in allowed_bases:
        # A derived project fact stands in for the declaration the rule would otherwise need.
        basis = next((b for b in ('explicit_project_declaration', 'reviewed_project_evidence') if b in allowed_bases), basis)
    result = {'state': 'known' if state in ('satisfied', 'not_satisfied') else state,
        'actual': {'value': state == 'satisfied', 'unit': None},
        'evidence_basis': basis,
        'source_refs': refs,
        'condition_state': state, 'fact_findings': findings}
    if derived_notes:
        result['reason'] = ('Early-estimate derivation from the Revit layer stack: ' + '; '.join(derived_notes))[:253].rstrip() + ('...' if len('; '.join(derived_notes)) > 190 else '')
    return result


# ---- Generic fact-rule interpreter (DRV-* derived, DEF-* early default) ----------------------------
import hashlib as _hashlib
import json as _json

# FACT-RULES: verbatim copy of the data delivery's fact rules (mas-rule-vocabulary draft). Replaced by the
# vocabulary that ships with the release package; MAS adds no rule of its own.
_RAW = r'''{"class_groups":{"board_insulation":["expanded_polystyrene","extruded_polystyrene","mineral_wool","polyurethane_foam","wood_fibre_insulation"],"concrete":["reinforced_concrete","unreinforced_concrete"],"gypsum_boards":["gypsum_board","gypsum_fibreboard"],"masonry":["clay_brick","calcium_silicate_masonry","aerated_concrete","gypsum_block"],"tile_or_stone":["ceramic_tile","natural_stone"]},"cost_codes":{"D":"C_D removal only","DW":"C_DW joint removal + treatment/disposal quote","W":"C_W treatment/disposal only"},"fact_rules":[{"basis":"screed marked heated (MAS_HeatedScreed)","fact":"project/actual_installation_system","id":"DRV-actual_installation_system-001","provider":"derived","seq":1,"targets":[{"group":"screed_slots"}],"value":"heated_screed","when":{"all":[{"fact":"derived/heated_screed","layer":"self","op":"equals","value":true}]}},{"basis":"screed directly on insulation","fact":"project/actual_installation_system","id":"DRV-actual_installation_system-002","provider":"derived","seq":2,"targets":[{"group":"screed_slots"}],"value":"floating_screed","when":{"all":[{"fact":"layer/slot","layer":"adjacent","op":"in","value":["floor_insulation","foundation_insulation"]}]}},{"basis":"insulation directly under a heated screed","fact":"project/actual_installation_system","id":"DRV-actual_installation_system-003","provider":"derived","seq":3,"targets":["floor_insulation","foundation_insulation"],"value":"heated_screed","when":{"all":[{"fact":"layer/slot","layer":"adjacent","op":"in","value":["floor_screed","floor_screed_load_distribution"]},{"fact":"derived/heated_screed","layer":"adjacent","op":"equals","value":true}]}},{"basis":"insulation directly under screed","fact":"project/actual_installation_system","id":"DRV-actual_installation_system-004","provider":"derived","seq":4,"targets":["floor_insulation","foundation_insulation"],"value":"under_floating_screed","when":{"all":[{"fact":"layer/slot","layer":"adjacent","op":"in","value":["floor_screed","floor_screed_load_distribution"]}]}},{"basis":"render directly on external wall insulation board","fact":"project/actual_installation_system","id":"DRV-actual_installation_system-005","provider":"derived","seq":5,"targets":["external_wall_exterior_finish"],"value":"wdvs","when":{"all":[{"fact":"material/material_class_id","layer":"self","op":"equals","value":"plaster"},{"fact":"layer/slot","layer":"toward_core","op":"equals","value":"external_wall_insulation"},{"fact":"material/material_class_id","layer":"toward_core","op":"in","value":{"group":"board_insulation"}}]}},{"basis":"insulation board directly under render","fact":"project/actual_installation_system","id":"DRV-actual_installation_system-006","provider":"derived","seq":6,"targets":["external_wall_insulation"],"value":"wdvs","when":{"all":[{"fact":"material/material_class_id","layer":"self","op":"in","value":{"group":"board_insulation"}},{"fact":"layer/slot","layer":"away_from_core","op":"equals","value":"external_wall_exterior_finish"},{"fact":"material/material_class_id","layer":"away_from_core","op":"equals","value":"plaster"}]}},{"basis":"insulation next to a solid timber structural layer","fact":"project/actual_installation_system","id":"DRV-actual_installation_system-007","provider":"derived","seq":7,"targets":["external_wall_insulation","roof_insulation"],"value":"intermediate_cavity","when":{"all":[{"fact":"material/material_class_id","layer":"adjacent","op":"equals","value":"solid_timber"}]}},{"basis":"OPEN: ceiling boards as modelled (today hard-coded in MAS for 08.680/04.610); see open point A","fact":"project/actual_installation_system","id":"DEF-actual_installation_system-001","provider":"early_default","seq":1,"targets":["floor_underside_finish"],"value":"suspended","when":{"all":[{"fact":"material/material_class_id","layer":"self","op":"in","value":{"group":"gypsum_boards"}}]}},{"basis":"cladding on a separate layer is ventilated (today hard-coded in MAS for 09.160)","fact":"project/actual_installation_system","id":"DEF-actual_installation_system-002","provider":"early_default","seq":2,"targets":["external_wall_exterior_finish"],"value":"ventilated_cladding","when":{"all":[{"fact":"material/product_form_id","layer":"self","op":"in","value":["natural_stone_facade_plate","board","particleboard_panel","plywood_panel"]}]}},{"basis":"no derivation applies","fact":"project/actual_installation_system","id":"DEF-actual_installation_system-003","provider":"early_default","seq":3,"targets":["ALL_SLOTS"],"value":"as_modelled_single_layer"},{"basis":"render of an ETICS (wdvs) build-up","fact":"project/actual_substrate_kind","id":"DRV-actual_substrate_kind-001","provider":"derived","seq":1,"targets":["external_wall_exterior_finish"],"value":"reinforcing_layer","when":{"all":[{"fact":"derived/actual_installation_system","layer":"self","op":"equals","value":"wdvs"}]}},{"basis":"render directly on a masonry core","fact":"project/actual_substrate_kind","id":"DRV-actual_substrate_kind-002","provider":"derived","seq":2,"targets":["external_wall_exterior_finish"],"value":"masonry","when":{"all":[{"fact":"layer/slot","layer":"toward_core","op":"in","value":{"group":"core_slots"}},{"fact":"material/material_class_id","layer":"toward_core","op":"in","value":{"group":"masonry"}}]}},{"basis":"finish on a masonry core","fact":"project/actual_substrate_kind","id":"DRV-actual_substrate_kind-003","provider":"derived","seq":3,"targets":["internal_wall_finish_side_a","internal_wall_finish_side_b","external_wall_interior_finish"],"value":"masonry","when":{"all":[{"fact":"material/material_class_id","layer":"core","op":"in","value":{"group":"masonry"}}]}},{"basis":"finish on a concrete core","fact":"project/actual_substrate_kind","id":"DRV-actual_substrate_kind-004","provider":"derived","seq":4,"targets":["internal_wall_finish_side_a","internal_wall_finish_side_b","external_wall_interior_finish"],"value":"concrete","when":{"all":[{"fact":"material/material_class_id","layer":"core","op":"in","value":{"group":"concrete"}}]}},{"basis":"roof surface directly on the waterproofing (MAS today: the next layer in Revit order; adjacency used here)","fact":"project/actual_substrate_kind","id":"DRV-actual_substrate_kind-005","provider":"derived","seq":5,"targets":["roof_surface"],"value":"roof_waterproofing","when":{"all":[{"fact":"layer/slot","layer":"adjacent","op":"equals","value":"roof_waterproofing"}]}},{"basis":"material class of the core the render sits on","fact":"project/actual_substrate_material","id":"DRV-actual_substrate_material-001","provider":"derived","seq":1,"targets":["external_wall_exterior_finish"],"value_from":{"fact":"material/material_class_id","layer":"toward_core"},"when":{"all":[{"fact":"layer/slot","layer":"toward_core","op":"in","value":{"group":"core_slots"}},{"fact":"material/material_class_id","layer":"toward_core","op":"exists"}]}},{"basis":"render adjacent to the core layer","fact":"project/direct_substrate_contact","id":"DRV-direct_substrate_contact-001","provider":"derived","seq":1,"targets":["external_wall_exterior_finish"],"value":true,"when":{"all":[{"fact":"layer/slot","layer":"toward_core","op":"in","value":{"group":"core_slots"}}]}},{"basis":"another layer between render and core","fact":"project/direct_substrate_contact","id":"DRV-direct_substrate_contact-002","provider":"derived","seq":2,"targets":["external_wall_exterior_finish"],"value":false,"when":{"all":[{"fact":"layer/slot","layer":"toward_core","op":"exists"}]}},{"basis":"insulation slot","fact":"project/actual_application","id":"DRV-actual_application-001","provider":"derived","seq":1,"targets":[{"group":"insulation_slots"}],"value":"insulation"},{"basis":"roof surface slot","fact":"project/actual_application","id":"DRV-actual_application-002","provider":"derived","seq":2,"targets":["roof_surface"],"value":"roof_covering"},{"basis":"wet-applied plaster on a ceiling","fact":"project/actual_application","id":"DRV-actual_application-003","provider":"derived","seq":3,"targets":[{"group":"ceiling_slots"}],"value":"ceiling_plaster","when":{"all":[{"fact":"material/material_class_id","layer":"self","op":"equals","value":"plaster"}]}},{"basis":"wet-applied plaster on a wall (a plinth render is declared by its material record instead)","fact":"project/actual_application","id":"DRV-actual_application-004","provider":"derived","seq":4,"targets":[{"group":"wall_finish_slots"}],"value":"wall_plaster","when":{"all":[{"fact":"material/material_class_id","layer":"self","op":"equals","value":"plaster"}]}},{"basis":"gypsum board on a ceiling","fact":"project/actual_application","id":"DRV-actual_application-005","provider":"derived","seq":5,"targets":[{"group":"ceiling_slots"}],"value":"board_ceiling","when":{"all":[{"fact":"material/material_class_id","layer":"self","op":"in","value":{"group":"gypsum_boards"}}]}},{"basis":"gypsum board on a wall","fact":"project/actual_application","id":"DRV-actual_application-006","provider":"derived","seq":6,"targets":[{"group":"wall_finish_slots"}],"value":"dry_wall_lining","when":{"all":[{"fact":"material/material_class_id","layer":"self","op":"in","value":{"group":"gypsum_boards"}}]}},{"basis":"tile or stone cladding layer","fact":"project/actual_application","id":"DRV-actual_application-007","provider":"derived","seq":7,"targets":[{"group":"wall_finish_slots"}],"value":"wall_cladding","when":{"all":[{"fact":"material/material_class_id","layer":"self","op":"in","value":{"group":"tile_or_stone"}}]}},{"basis":"the whole plaster layer exits in this event","fact":"project/plaster_removal_extent","id":"DRV-plaster_removal_extent-001","provider":"derived","seq":1,"targets":[{"group":"finish_slots"}],"value":"complete_to_substrate","when":{"all":[{"fact":"material/material_class_id","layer":"self","op":"equals","value":"plaster"},{"fact":"event/whole_layer_exits","layer":"self","op":"equals","value":true}]}},{"basis":"plaster stripped to the substrate including cleaning","fact":"project/substrate_cleaning_included","id":"DRV-substrate_cleaning_included-001","provider":"derived","seq":1,"targets":[{"group":"finish_slots"}],"value":true,"when":{"all":[{"fact":"material/material_class_id","layer":"self","op":"equals","value":"plaster"},{"fact":"event/whole_layer_exits","layer":"self","op":"equals","value":true}]}},{"basis":"the library's SIRADOS tile positions are Dünnbett","fact":"project/tile_bedding_system","id":"DEF-tile_bedding_system-001","provider":"early_default","seq":1,"targets":["external_wall_interior_finish","internal_wall_finish_side_a","internal_wall_finish_side_b","floor_covering","floor_upper_finish"],"value":"thin_bed","when":{"all":[{"fact":"material/material_class_id","layer":"self","op":"in","value":{"group":"tile_or_stone"}}]}},{"basis":"unheated screed unless MAS_HeatedScreed says otherwise","fact":"project/heated_screed","id":"DEF-heated_screed-001","provider":"early_default","seq":1,"targets":[{"group":"screed_slots"}],"value":false},{"basis":"largest pane of its window is fixed (owner rule, option a); computed upstream per window","fact":"project/actual_glazing_system","id":"DEF-actual_glazing_system-001","provider":"early_default","seq":1,"targets":["window_glazing"],"value":"fixed_thermal_glazing","when":{"all":[{"fact":"native/glazing_operation_default","layer":"self","op":"equals","value":"fixed"}]}},{"basis":"every other pane, and all panes of equal size, are operable; computed upstream per window","fact":"project/actual_glazing_system","id":"DEF-actual_glazing_system-002","provider":"early_default","seq":2,"targets":["window_glazing"],"value":"operable_sash","when":{"all":[{"fact":"native/glazing_operation_default","layer":"self","op":"equals","value":"operable"}]}},{"basis":"OPEN: roof lining boards fixed to the roof structure (today hard-coded for 04.500/08.610); see open point A","fact":"project/attachment_target","id":"DEF-attachment_target-001","provider":"early_default","seq":1,"targets":["roof_interior_finish"],"value":"roof_structure","when":{"all":[{"fact":"material/material_class_id","layer":"self","op":"in","value":{"group":"gypsum_boards"}}]}},{"basis":"OPEN: see open point A","fact":"project/attachment_method","id":"DEF-attachment_method-001","provider":"early_default","seq":1,"targets":["roof_interior_finish"],"value":"fixed","when":{"all":[{"fact":"material/material_class_id","layer":"self","op":"in","value":{"group":"gypsum_boards"}}]}},{"basis":"OPEN: ceiling boards on metal profiles (today hard-coded for 08.680); see open point A","fact":"project/support_material","id":"DEF-support_material-001","provider":"early_default","seq":1,"targets":["floor_underside_finish"],"value":"metal_profiles","when":{"all":[{"fact":"material/material_class_id","layer":"self","op":"in","value":{"group":"gypsum_boards"}}]}}],"follows_host":{"decided":"owner 2026-11-24","host":"toward_core","rule":"a coating layer leaves together with its host layer under the host layer's removal rule and has no price of its own; a coating renewed while its host stays (repaint) causes no removal line","when":{"all":[{"fact":"material/product_form_id","layer":"self","op":"equals","value":"coating"}]}},"material_fact_aliases":{"project/actual_application":["declared_application"]},"material_family_of_class":{"bio_based":["linoleum"],"glass":["insulating_glazing","cellular_glass_gravel"],"metal":["aluminium","copper"],"mineral":["aerated_concrete","calcium_silicate_masonry","calcium_sulphate_screed","cement_screed","ceramic_tile","clay_brick","clay_roof_tile","concrete_roof_tile","gravel","gypsum_block","gypsum_board","gypsum_fibreboard","lime_paint","mineral_wool","natural_stone","plaster","reinforced_concrete","unreinforced_concrete","dispersion_silicate_paint"],"plastic":["expanded_polystyrene","extruded_polystyrene","polyurethane_foam","pvc_floor_covering","rubber_floor_covering","flexible_polyolefin","polyisobutylene","epdm","ecb_waterproofing","dispersion_paint","dispersion_glaze"],"wood":["solid_timber","wood_based_panel","wood_fibre_insulation"]},"merged_from":["fact_vocabulary.json (R14)","revit_type_facts.json (R14)"],"native_facts":{"native/component_category":"MAS category of the Revit element (already captured)","native/component_total_thickness":"Revit type total width (already captured)","native/glazing_operation_default":"fixed | operable per pane, computed upstream for the whole window when MAS_Glazing_Operation is empty: the single largest MAS_Glazing_Plane_Area is fixed, every other pane operable, equal sizes all operable","native/glazing_pane_thicknesses":"Glazing build-up type parameter (captured via MAS parameters)","native/individual_glazing_area":"Area of each curtain panel (already captured)","native/member_thickness":"Revit compound layer width per slot (already captured)","native/wall_structural_usage":"Revit wall StructuralUsage Bearing/NonBearing/Combined (already captured)","native/workfront_billing_quantity":"Wall face area HOST_AREA_COMPUTED (already captured)"},"positions":{"components":{"EW":"external_wall","FL":"floor","FN":"foundation","IW":"internal_wall","RF":"roof","WN":"window"},"primary_layer_order":["core","screed","waterproofing","insulation","roof_layer","glazing","external_finish","floor_finish","internal_finish","ceiling_finish"],"primary_layer_slots":{"ceiling_finish":["floor_underside_finish","roof_interior_finish"],"core":["external_wall_core_structure","internal_wall_core_structure","floor_loadbearing_structure","foundation_loadbearing_structure","roof_loadbearing_structure"],"external_finish":["external_wall_exterior_finish"],"floor_finish":["floor_upper_finish","floor_covering"],"glazing":["window_glazing"],"insulation":["external_wall_insulation","floor_insulation","foundation_insulation","roof_insulation"],"internal_finish":["external_wall_interior_finish","internal_wall_finish_side_a","internal_wall_finish_side_b"],"roof_layer":["roof_surface"],"screed":["floor_screed","floor_screed_load_distribution"],"waterproofing":["roof_waterproofing"]},"sub_components":{"EW-CORE":"external_wall_core_structure","EW-EXTF":"external_wall_exterior_finish","EW-INSL":"external_wall_insulation","EW-INTF":"external_wall_interior_finish","FL-INSL":"floor_insulation","FL-LFIN":"floor_underside_finish","FL-SCRD":"floor_screed_load_distribution","FL-STR":"floor_loadbearing_structure","FL-UFIN":"floor_upper_finish","FN-INSL":"foundation_insulation","FN-SCRD":"floor_screed","FN-STR":"foundation_loadbearing_structure","FN-UFIN":"floor_covering","IW-CORE":"internal_wall_core_structure","IW-FINA":"internal_wall_finish_side_a","IW-FINB":"internal_wall_finish_side_b","RF-INSL":"roof_insulation","RF-INTF":"roof_interior_finish","RF-STR":"roof_loadbearing_structure","RF-SURF":"roof_surface","RF-WPRF":"roof_waterproofing","WN-GLZ":"window_glazing"}},"priority_levels":["1 more covered exiting layers (whole > group > single)","2 revit_measured before project_approximation","3 fewer requirements only an early default can satisfy (conditions.default_only_requirements)","4 more own clauses on the primary layer (the more specific rule)","5 still tied inside one mutual-exclusion group: data error"],"provider_order":["material","native","type_parameter","derived","early_default"],"reference_terminal_scenario":{"application":"Where an ÖKOBAUDAT dataset declares C3/C4 (and D) as mutually exclusive end-of-life routes, the record selects the highest-ranked route; complementary C3+C4 shares within one route are both counted; D stays separate.","rule":"KrWG §6 Abs. 1 waste hierarchy: reuse > recycling > other recovery (energy recovery, backfilling) > landfill"},"removal_dimensions":{"condition_classes":["scope","mas_computed","default"],"destination":["disposal","storage_for_reuse"],"grain":["single","group","whole"],"mas_computed":["all_priced_members_exit","covered_members_not_already_charged","native_billing_scope_confirmed"],"quantity_basis":["revit_measured","project_approximation"]},"required_material_facts":{"EW-CORE":["material/material_class_id","material/material_family_id","material/product_form_id"],"EW-EXTF":["material/material_class_id","material/material_family_id","material/plaster_coat_system","material/product_form_id"],"EW-INSL":["material/material_class_id","material/material_family_id","material/product_form_id"],"EW-INTF":["material/material_class_id","material/material_family_id","material/product_form_id"],"FL-INSL":["material/material_class_id","material/material_family_id","material/product_form_id"],"FL-LFIN":["material/material_class_id","material/material_family_id","material/product_form_id"],"FL-SCRD":["material/material_class_id","material/material_family_id","material/product_form_id"],"FL-STR":["material/material_class_id","material/material_family_id","material/product_form_id"],"FL-UFIN":["material/material_class_id","material/material_family_id","material/product_form_id"],"FN-INSL":["material/material_class_id","material/material_family_id","material/product_form_id"],"FN-SCRD":["material/material_class_id","material/material_family_id","material/product_form_id"],"FN-STR":["material/material_class_id","material/material_family_id","material/product_form_id"],"FN-UFIN":["material/material_class_id","material/material_family_id","material/product_form_id"],"IW-CORE":["material/material_class_id","material/material_family_id","material/product_form_id"],"IW-FINA":["material/material_class_id","material/material_family_id","material/product_form_id"],"IW-FINB":["material/material_class_id","material/material_family_id","material/product_form_id"],"RF-INSL":["material/material_class_id","material/material_family_id","material/product_form_id"],"RF-INTF":["material/material_class_id","material/material_family_id","material/product_form_id"],"RF-STR":["material/material_class_id","material/material_family_id","material/product_form_id"],"RF-SURF":["material/material_class_id","material/material_family_id","material/product_form_id"],"RF-WPRF":["material/material_class_id","material/material_family_id","material/product_form_id"],"WN-GLZ":["material/material_class_id","material/material_family_id","material/product_form_id"]},"rule_id_format":"<cost code>-<3-digit seq within cost code + sub-component>-<sub-component code>, e.g. DW-001-EW-INSL","schema_version":"mas-rule-vocabulary/1.0","slot_groups":{"ceiling_slots":["floor_underside_finish","roof_interior_finish"],"core_slots":["external_wall_core_structure","internal_wall_core_structure","floor_loadbearing_structure","foundation_loadbearing_structure","roof_loadbearing_structure"],"finish_slots":["external_wall_exterior_finish","external_wall_interior_finish","internal_wall_finish_side_a","internal_wall_finish_side_b","floor_underside_finish","roof_interior_finish","floor_upper_finish","floor_covering"],"insulation_slots":["external_wall_insulation","floor_insulation","foundation_insulation","roof_insulation"],"screed_slots":["floor_screed","floor_screed_load_distribution"],"wall_finish_slots":["external_wall_exterior_finish","external_wall_interior_finish","internal_wall_finish_side_a","internal_wall_finish_side_b"]},"type_parameters":[{"binding":"instance_over_type","categories":["OST_CurtainWallPanels","OST_Doors (curtain-grid panels)"],"data_type":"Text","fact":"project/actual_glazing_system","parameter":"MAS_Glazing_Operation","targets":["window_glazing"],"values":{"fixed":"fixed_thermal_glazing","operable":"operable_sash"}},{"binding":"instance_over_type","categories":["OST_Walls","OST_Floors","OST_StructuralFoundation"],"data_type":"Text","fact":"project/tile_bedding_system","parameter":"MAS_TileBedding","targets":["external_wall_interior_finish","internal_wall_finish_side_a","internal_wall_finish_side_b","floor_covering","floor_upper_finish"],"values":{"thick_bed":"thick_bed","thin_bed":"thin_bed"},"when":{"all":[{"fact":"material/material_class_id","layer":"self","op":"equals","value":"ceramic_tile"}]}},{"binding":"instance_over_type","categories":["OST_Floors","OST_StructuralFoundation"],"data_type":"YesNo","fact":"project/heated_screed","parameter":"MAS_HeatedScreed","targets":["floor_screed","floor_screed_load_distribution"],"values":{"no":false,"yes":true}}],"values":{"material/declared_rebate_compatibility":["sealant_free_vf3"],"material/material_class_id":["aerated_concrete","aluminium","calcium_silicate_masonry","calcium_sulphate_screed","carpet","cellular_glass_gravel","cement_screed","ceramic_tile","clay_brick","clay_roof_tile","concrete_roof_tile","copper","dispersion_glaze","dispersion_paint","dispersion_silicate_paint","ecb_waterproofing","epdm","expanded_polystyrene","extruded_polystyrene","flexible_polyolefin","gravel","gypsum_block","gypsum_board","gypsum_fibreboard","insulating_glazing","lime_paint","linoleum","mineral_wool","natural_stone","plaster","polyisobutylene","polyurethane_foam","pvc_floor_covering","reinforced_concrete","rubber_floor_covering","solid_timber","unreinforced_concrete","wood_based_panel","wood_fibre_insulation"],"material/material_family_id":["bio_based","glass","metal","mineral","plastic","wood"],"material/maximum_thickness":["0.7","0.9","10","15","2","3","5","60"],"material/minimum_thickness":["0.6","0.8","1","12","2","3","5","50"],"material/nominal_thickness":["0.6","10","100","115","12.5","120","125","13","130","140","15","150","16","160","175","18","180","19","2","2.5","20","200","21","22","220","24","240","25","250","26","27","3","3.2","3.5","30","300","32","35","350","36","365","40","400","425","45","480","5","50","55","60","600","65","7","70","75","78","80","9.5","90"],"material/plaster_coat_system":["not_applicable","not_stated","one_coat","two_coat","two_coat_with_spray_coat"],"material/product_form_id":["board","coating","cross_laminated_timber_panel","floor_covering","floor_panel","floor_tile","glazing_unit","in_situ_concrete","insulation_board","laminated_veneer_lumber_panel","loose_aggregate","masonry_unit","membrane","metal_sheet","natural_stone_facade_plate","osb_panel","particleboard_panel","plywood_panel","precast_aerated_concrete_slab","roof_panel","roof_tile","screed","stacked_solid_timber_structural_deck","wall_panel","wall_tile","wet_applied_plaster"],"material/source_application":["enhanced_sound_insulation_masonry"],"material/wire_anchor_material":["stainless_steel"],"project/actual_application":["board_ceiling","ceiling_plaster","dry_wall_lining","insulation","masonry_plinth_render","roof_covering","wall_cladding","wall_plaster"],"project/actual_glazing_system":["fixed_thermal_glazing","operable_sash"],"project/actual_installation_system":["as_modelled_single_layer","floating_screed","heated_screed","intermediate_cavity","suspended","under_floating_screed","ventilated_cladding","wdvs"],"project/actual_substrate_kind":["concrete","masonry","reinforcing_layer","roof_waterproofing"],"project/actual_substrate_material":["clay_brick"],"project/attachment_method":["fixed"],"project/attachment_target":["roof_structure"],"project/direct_substrate_contact":[false,true],"project/heated_screed":[false],"project/plaster_removal_extent":["complete_to_substrate"],"project/substrate_cleaning_included":[true],"project/support_material":["metal_profiles"],"project/tile_bedding_system":["thin_bed"]},"vocabulary_version":"1.0"}'''.encode('utf-8')
RULES = _json.loads(_RAW)
RULES_REF = {'record_id': 'mas-rule-vocabulary:%s:%s' % (RULES.get('schema_version', ''), RULES.get('vocabulary_version', '')),
             'sha256': _hashlib.sha256(_RAW).hexdigest()}
CORE_SUFFIXES = ('_core_structure', '_loadbearing_structure')
ALL_SLOTS = 'ALL_SLOTS'


def _expand(value):
    if type(value) is dict and set(value) == {'group'}:
        name = value['group']
        groups = {**RULES.get('slot_groups', {}), **RULES.get('class_groups', {})}
        if name not in groups:
            raise ValueError('FACT_RULE_UNKNOWN_GROUP:' + name)
        return list(groups[name])
    return value


def _targets(rule):
    out = []
    for t in rule.get('targets', []):
        out.extend(_expand(t) if type(t) is dict else [t])
    return out


def _applies(rule, slot):
    targets = _targets(rule)
    return ALL_SLOTS in targets or slot in targets


class Stack:
    """The frozen layer stack of one component: token (slot id) -> row."""

    def __init__(self, objects, *, type_facts=None, glazing_operations=None, exiting=None, accept_defaults=True):
        self.objects = objects
        self.type_facts = type_facts or {}
        self.glazing_operations = glazing_operations or {}
        self.exiting = set(exiting) if exiting is not None else set(objects)
        self.accept_defaults = accept_defaults
        self._busy = set()

    # -- layers ---------------------------------------------------------------------------------
    def _index(self, token):
        index = (self.objects.get(token) or {}).get('native_layer_index')
        return index if type(index) is int else None

    def _at(self, index):
        hits = [t for t in self.objects if self._index(t) == index]
        return hits[0] if len(hits) == 1 else None

    def core(self):
        cores = [t for t in self.objects if t.endswith(CORE_SUFFIXES) and self._index(t) is not None]
        return cores[0] if len(cores) == 1 else None

    def adjacent(self, token):
        index = self._index(token)
        if index is None:
            return []
        return [t for t in (self._at(index - 1), self._at(index + 1)) if t is not None]

    def toward_core(self, token):
        index, core = self._index(token), self.core()
        if index is None or core is None or core == token:
            return None
        step = 1 if self._index(core) > index else -1
        return self._at(index + step)

    def away_from_core(self, token):
        index, core = self._index(token), self.core()
        if index is None or core is None or core == token:
            return None
        step = -1 if self._index(core) > index else 1
        return self._at(index + step)

    def select(self, selector, token):
        if selector == 'self':
            return [token] if token in self.objects else []
        if selector == 'adjacent':
            return self.adjacent(token)
        if selector == 'toward_core':
            return [t for t in [self.toward_core(token)] if t]
        if selector == 'away_from_core':
            return [t for t in [self.away_from_core(token)] if t]
        if selector == 'core':
            return [t for t in [self.core()] if t]
        raise ValueError('FACT_RULE_UNKNOWN_SELECTOR:' + str(selector))

    # -- facts of a layer -------------------------------------------------------------------------
    def material(self, token, name):
        row = self.objects.get(token) or {}
        subject = row.get('subject') or {}
        if name in subject and subject[name] is not None:
            return subject[name]
        fact = ((row.get('qualified_material_facts') or {}).get('values') or {}).get(name)
        return fact.get('value') if type(fact) is dict else None

    def read(self, token, fact):
        root, _, name = fact.partition('/')
        if fact == 'layer/slot':
            return token
        if root == 'material':
            return self.material(token, name)
        if fact == 'native/glazing_operation_default':
            # Computed upstream over the whole window (largest pane fixed, all others operable).
            operation = self.glazing_operations.get(token) or {}
            origin = str(operation.get('value_origin', ''))
            return operation.get('value') if operation and not origin.startswith('native_') else None
        if root == 'native':
            subject = (self.objects.get(token) or {}).get('subject') or {}
            return subject.get({'member_thickness': 'thickness_m'}.get(name, name))
        if root == 'type_parameter':
            return (self.type_facts.get(name) or {}).get('value')
        if root == 'derived':
            found = self.resolve(token, 'project/' + name)
            return found['value'] if found else None
        if fact == 'event/whole_layer_exits':
            return token in self.exiting
        raise ValueError('FACT_RULE_UNKNOWN_FACT:' + fact)

    # -- tests ------------------------------------------------------------------------------------
    def test(self, token, clause):
        layers = self.select(clause['layer'], token)
        op, expected = clause['op'], _expand(clause.get('value'))
        if op == 'absent':
            return all(self.read(t, clause['fact']) is None for t in layers)
        if not layers:
            return False
        if op == 'unique_max':
            raise ValueError('FACT_RULE_UNIQUE_MAX_NEEDS_BUILDING_SCOPE')
        return any(self._compare(self.read(t, clause['fact']), op, expected) for t in layers)

    @staticmethod
    def _compare(actual, op, expected):
        if op == 'exists':
            return actual is not None
        if actual is None:
            return False
        if op == 'equals':
            return actual == expected and type(actual) is type(expected)
        if op == 'not_equals':
            return actual != expected
        if op == 'in':
            return actual in expected
        if op == 'not_in':
            return actual not in expected
        if op in ('gte', 'lte'):
            a, b = Decimal(str(actual)), Decimal(str(expected))
            return a >= b if op == 'gte' else a <= b
        raise ValueError('FACT_RULE_UNKNOWN_OPERATOR:' + op)

    def when(self, token, cond):
        if not cond:
            return True
        if 'all' in cond:
            return all(self.test(token, c) for c in cond['all'])
        if 'any' in cond:
            return any(self.test(token, c) for c in cond['any'])
        raise ValueError('FACT_RULE_BAD_WHEN')

    # -- resolution -------------------------------------------------------------------------------
    def resolve(self, token, fact):
        """First provider with a value: material, type_parameter, derived (seq), early_default (seq)."""
        key = (token, fact)
        if key in self._busy:
            raise ValueError('FACT_RULE_CYCLE:%s@%s' % key)
        self._busy.add(key)
        try:
            return self._resolve(token, fact)
        finally:
            self._busy.discard(key)

    def _resolve(self, token, fact):
        name = fact.split('/', 1)[1]
        aliases = RULES.get('material_fact_aliases', {}).get(fact, [])
        for material_name in [name, *aliases]:
            value = self.material(token, material_name)
            if value is not None:
                return {'value': value, 'provider': 'material', 'rule_id': 'material/' + material_name,
                        'basis': 'stated by the material record'}
        for param in RULES.get('type_parameters', []):
            if param['fact'] != fact or not _applies(param, token) or not self.when(token, param.get('when')):
                continue
            if fact == 'project/actual_glazing_system':
                operation = self.glazing_operations.get(token) or {}
                raw, origin = operation.get('value'), str(operation.get('value_origin', ''))
                if raw is not None and not origin.startswith('native_'):
                    # Building-scope early default computed upstream (largest pane of its window).
                    if not self.accept_defaults:
                        continue
                    rule = 'DEF-actual_glazing_system-001' if param['values'].get(raw) == 'fixed_thermal_glazing' \
                        else 'DEF-actual_glazing_system-002'
                    return {'value': param['values'][raw], 'provider': 'early_default', 'rule_id': rule,
                            'basis': 'pane operation by the largest-pane rule (%s)' % (origin or 'early default')}
            else:
                typed = self.type_facts.get(name) or {}
                raw = typed.get('value')
                origin = str(typed.get('value_origin', ''))
                if raw is not None and origin.startswith('early'):
                    raw = None  # a parameter left empty: the DEF rule below speaks for it
            if raw is None:
                continue
            values = {str(k).lower(): v for k, v in param['values'].items()}
            key = str(raw).lower() if type(raw) is not bool else ('yes' if raw else 'no')
            if key not in values and raw in param['values'].values():
                return {'value': raw, 'provider': 'type_parameter', 'rule_id': param['parameter'],
                        'basis': param['parameter'] + ' (' + (origin or 'native') + ')'}
            if key not in values:
                raise ValueError('FACT_RULE_PARAMETER_VALUE_NOT_ALLOWED:%s=%s' % (param['parameter'], raw))
            return {'value': values[key], 'provider': 'type_parameter', 'rule_id': param['parameter'],
                    'basis': param['parameter'] + ' (' + (origin or 'native') + ')'}
        for provider in ('derived', 'early_default'):
            if provider == 'early_default' and not self.accept_defaults:
                break
            if provider == 'early_default' and fact == 'project/actual_glazing_system':
                break  # needs the whole window (unique_max over host panels): applied upstream, above
            rules = sorted((r for r in RULES['fact_rules'] if r['fact'] == fact and r['provider'] == provider),
                           key=lambda r: r['seq'])
            for rule in rules:
                if not _applies(rule, token) or not self.when(token, rule.get('when')):
                    continue
                if 'value_from' in rule:
                    src = self.select(rule['value_from']['layer'], token)
                    value = self.read(src[0], rule['value_from']['fact']) if src else None
                    if value is None:
                        continue
                else:
                    value = rule['value']
                return {'value': value, 'provider': provider, 'rule_id': rule['id'], 'basis': rule['basis']}
        return None


_VOCABULARY_KEYS = ('fact_rules', 'type_parameters', 'slot_groups', 'class_groups', 'material_fact_aliases', 'follows_host')


def vocabulary_supported(vocabulary):
    """A removal package's vocabulary is accepted when its interpreted parts equal the ones MAS runs."""
    return (type(vocabulary) is dict and vocabulary.get('schema_version') == RULES.get('schema_version')
            and all(vocabulary.get(key) == RULES.get(key) for key in _VOCABULARY_KEYS))
