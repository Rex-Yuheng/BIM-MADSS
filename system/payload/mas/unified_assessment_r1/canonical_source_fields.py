"""Resolve exact imported profile/Use facets without promoting raw discovery values."""
from copy import deepcopy
from decimal import Decimal
import json
import hashlib
import re
from itertools import chain

from .canonical_env_evaluator import canonical

FIELD_REFERENCE_SCHEMA='mas-canonical-material-field-reference/1.0'
_TASK_FACT_LIMIT = 4096


def source_field_references(views):
    """Retain exact field evidence refs; full values remain in original custody."""
    keys=('record_ref','binding','validation_ref','availability','reason','source_json_type',
        'source_refs','review_refs','limits','scope_limits','known_missing','evidence_maturity',
        'formal_review_status','independent_review_asserted','provisional_early_screening_only',
        'scientific_ready','numeric_project_readiness','Store_grant_created')
    result=[]
    for view in views:
        if view.get('schema_version')==FIELD_REFERENCE_SCHEMA:
            need('value' not in view and view.get('value_included') is False,'SOURCE_FIELD_REFERENCE_MUST_NOT_CLAIM_FULL_VALUE')
            result.append(deepcopy(view));continue
        item={key:deepcopy(view[key]) for key in keys if key in view}
        item.update(schema_version=FIELD_REFERENCE_SCHEMA,value_included=False)
        if view.get('availability')=='present' and 'value' in view:
            raw=json.dumps(view['value'],sort_keys=True,ensure_ascii=False,separators=(',',':'),allow_nan=False).encode('utf-8')
            item['field_value_sha256']=hashlib.sha256(raw).hexdigest()
        if not all(type(view.get(key)) is dict and view[key] for key in ('record_ref','binding','validation_ref')):
            item['reference_reason_codes']=['SOURCE_FIELD_REFERENCE_METADATA_INCOMPLETE']
        result.append(item)
    return result


def source_field_matches_value(view,value,*,record_ref=None,source_profile_id=None,use_identity=None):
    """Match a held full value or compact hash with the same exact field binding."""
    if view.get('availability')!='present' or not view.get('validation_ref'):return False
    binding=view.get('binding') or {}
    if record_ref is not None and view.get('record_ref')!=record_ref:return False
    if source_profile_id is not None and binding.get('source_profile_id')!=source_profile_id:return False
    if use_identity is not None and binding.get('use_identity')!=use_identity:return False
    if 'value' in view:return view['value']==value
    if (view.get('schema_version')!=FIELD_REFERENCE_SCHEMA or view.get('value_included') is not False
            or not all(type(view.get(key)) is dict and view[key] for key in ('record_ref','binding','validation_ref'))):return False
    raw=json.dumps(value,sort_keys=True,ensure_ascii=False,separators=(',',':'),allow_nan=False).encode('utf-8')
    return view.get('field_value_sha256')==hashlib.sha256(raw).hexdigest()


def source_social_facts(slot):
    """Read explicit SOC facts or an exactly proved retained physical child."""
    if slot.get('source_SOC'):return deepcopy(slot['source_SOC'])
    physical=slot.get('physical_profile') or {};facts=physical.get('source_SOC')
    binding=slot.get('binding') or {}
    if facts and binding.get('imported_record_ref'):
        for view in slot.get('source_field_views',[]):
            if (view.get('binding',{}).get('field_pointer','').endswith(('/physical_profile','/physical'))
                    and source_field_matches_value(view,physical,record_ref=binding['imported_record_ref'],
                        source_profile_id=binding.get('source_profile_id'),use_identity=binding.get('qualified_Use_ref'))):
                return deepcopy(facts)
    if 'source_SOC' in slot:return deepcopy(slot['source_SOC'])
    return deepcopy(((slot.get('source_field_views') or [{}])[0].get('value') or {}).get('source_SOC'))


_THERMAL = 'thermal_conductivity_w_mk'
_DESIGN_THERMAL = 'design_thermal_conductivity_w_mk'
_FIRE = 'reaction_to_fire'
_GLAZING_UG = 'glazing_ug_w_m2k'
_LAMBDA_UNIT = 'W/(m K)'
_UG_UNIT = 'W/(m² K)'
_SOC_ARRAY_FIELDS = {
    'thermal_conductivity_w_mk': (_THERMAL, None),
    'Wärmeleitfähigkeit': (_THERMAL, None),
    'Wärmedurchlasswiderstand': ('thermal_resistance_source', None),
    'Brandverhalten': (_FIRE, None),
    'Brandverhalten (DIN EN 13501-1)': (_FIRE, 'DIN EN 13501-1'),
    'Brandverhalten DIN EN 13501': (_FIRE, 'DIN EN 13501'),
    'EN13501': (_FIRE, None),
    'DIN4102': (_FIRE, None),
    'Baustoffklasse (DIN 4102-1)': (_FIRE, 'DIN 4102-1'),
    'reaction_to_fire': (_FIRE, None),
    'Schalldämmmaß': ('sound_reduction_source', None),
    'Schalldämmmaß Rw': ('weighted_sound_reduction_index', None),
    'Emissionsklasse': ('emission_class_source', None),
    'emission_original': ('emission_class_source', None),
    'Rutschhemmung': ('slip_resistance_class', None),
}
_SOC_SCALARS = {
    'thermal_conductivity_w_mk': (_THERMAL, _LAMBDA_UNIT),
    'design_thermal_conductivity_w_mk': (_DESIGN_THERMAL, _LAMBDA_UNIT),
    'design_thermal_conductivity_w_per_mk': (_DESIGN_THERMAL, _LAMBDA_UNIT),
    'design_lambda_W_mK': (_DESIGN_THERMAL, _LAMBDA_UNIT),
    'Source_design_lambda_W_mK': (_DESIGN_THERMAL, _LAMBDA_UNIT),
    'Source_design_lambda_w_mk': (_DESIGN_THERMAL, _LAMBDA_UNIT),
    'Source_design_thermal_conductivity_w_mk': (_DESIGN_THERMAL, _LAMBDA_UNIT),
    'Source_B1_DIN4102_1': (_FIRE, None),
    'Source_displayed_reaction_to_fire': (_FIRE, None),
    'emission_original': ('emission_class_source', None),
    'emission_class_verbatim': ('emission_class_source', None),
    'Source_glazing_Ug_w_m2K': (_GLAZING_UG, _UG_UNIT),
    'Source_glazing_thermal_Ug_w_m2K': (_GLAZING_UG, _UG_UNIT),
    'glazing_ug_w_m2k': (_GLAZING_UG, _UG_UNIT),
    'Ug_source_W_m2K': (_GLAZING_UG, _UG_UNIT),
    'airborne_sound_reduction_db': ('airborne_sound_reduction_db', 'dB'),
    'impact_sound_improvement_db': ('impact_sound_improvement_db', 'dB'),
    'Rw_source_dB': ('weighted_sound_reduction_index', 'dB'),
    'sound_class_source_native': ('sound_class_source', None),
    'acoustic_class_source': ('sound_class_source', None),
    'glazing_light_transmittance': ('visible_light_transmittance', None),
    'glazing_g': ('solar_g_value', None),
    'visible_light_transmittance_percent': ('visible_light_transmittance', '%'),
    'solar_g_value_percent': ('solar_g_value', '%'),
}
_SOC_STRUCTURED = {
    'Source_design_lambda': _DESIGN_THERMAL,
    'product_reaction_to_fire': _FIRE,
    'Source_reaction_to_fire': _FIRE,
    'reaction_to_fire': _FIRE,
}
_SOC_SOURCE_GROUPS = ((), ('thermal',), ('acoustic',), ('daylight',), ('Source_acoustic_context',),
                      ('Source_daylight_context',), ('Source_PW_dh_design035_constraints',))
_SOC_PHYSICAL_GROUPS = ((), ('Source_technical',), ('Source_technical','declared_IGU'), ('Source_operative_technical',))
_GLAZING_FIELDS = {_GLAZING_UG,'visible_light_transmittance','solar_g_value'}
_SOC_MISSING = {'not_declared','not_applicable','unknown'}
_FLOOR_PRODUCT_CLASSES = {
    'Brandverhalten (DIN EN 13501-1)': (_FIRE,'DIN EN 13501-1',
        re.compile(r'(?:A1fl|(?:A2|[BCD])fl-s[12]|[EF]fl)')),
    'Rutschhemmung': ('slip_resistance_class',None,re.compile(r'R(?:9|1[0-3])')),
}


def _soc_member_path(base, parts):
    return base + ''.join('/' + str(part).replace('~','~0').replace('/','~1') for part in parts)


def _provisional_soc_observations(root, *, explicit):
    """Yield declared source observations from fixed profile paths."""
    groups = _SOC_SOURCE_GROUPS if explicit else _SOC_PHYSICAL_GROUPS
    for path in groups:
        parent = root
        for part in path:
            parent = parent.get(part) if type(parent) is dict else None
        if (type(parent) is not dict or parent.get('status') in _SOC_MISSING
                or parent.get('source_placeholder') is True):
            continue
        for key, (property_, unit) in _SOC_SCALARS.items():
            value = parent.get(key)
            if type(value) not in (str, int, float) or (type(value) is str and value.strip() in ('','-','—')):
                continue
            if unit is not None and type(value) not in (int,float):
                continue
            field = {'property':property_, 'value':value, 'unit':unit}
            if key == 'Source_B1_DIN4102_1':
                field['standard'] = 'DIN 4102-1'
            for original, projected in (('applicability','applicability'), ('claim_limit','scope_note')):
                if original in parent:
                    field[projected] = parent[original]
            yield (*path,key), field
        for key, property_ in _SOC_STRUCTURED.items():
            item = parent.get(key)
            if (type(item) is dict and type(item.get('value')) in (int,float,str)
                    and item.get('status') not in _SOC_MISSING):
                field = {**item,'property':property_}
                if 'original_lexeme' in item:
                    field['lexeme'] = item['original_lexeme']
                yield (*path,key,'value'), field
            if key == 'reaction_to_fire' and type(item) is str and item.strip() not in ('','-','—'):
                yield (*path,key), {'property':_FIRE,'value':item}
        facts = parent.get('facts')
        if type(facts) is list:
            for index, item in enumerate(facts):
                if type(item) is not dict or item.get('section') is True:
                    continue
                label = item.get('field') or item.get('property')
                if type(label) is not str or not label.strip() or (not explicit and label not in _SOC_ARRAY_FIELDS):
                    continue
                if not explicit and item.get('source_reported') is not True:
                    continue
                value = item.get('value')
                if type(value) not in (type(None),str,bool,int,float):
                    continue
                if explicit and (value is None or item.get('source_placeholder') is True
                        or item.get('status') in _SOC_MISSING):
                    continue
                property_, standard = _SOC_ARRAY_FIELDS.get(label, (label,None))
                field = {**item,'property':property_, 'standard':item.get('standard') or standard}
                if property_ == _THERMAL and item.get('object_scope') == 'Wärmeleitfähigkeit (Bemessungswert)':
                    field['property'] = _DESIGN_THERMAL
                yield (*path,'facts',index,'value'), field


def _floor_product_class_literals(root):
    """Read labelled class literals from a floor-product source card."""
    block = root.get('Source_basic')
    if (type(block) is not dict or block.get('status') in _SOC_MISSING
            or block.get('source_placeholder') is True):
        return
    description = block.get('description_de')
    if type(description) is not str:
        return
    for index, line in enumerate(description.splitlines(), 1):
        label, _, token = line.strip().partition(':')
        mapping = _FLOOR_PRODUCT_CLASSES.get(label)
        if mapping and mapping[2].fullmatch(token.strip()):
            property_, standard, _ = mapping
            yield ('Source_basic','description_de'), {
                'property':property_, 'value':token.strip(), 'standard':standard, 'lexeme':token.strip(),
                'source_line':index, 'source_line_lexeme':line, 'object_scope':'declared_floor_covering_product'}


def provisional_social_source_fields(slot):
    """Project positive source facts from exact already-frozen parent field values."""
    binding, evidence = slot.get('binding') or {}, slot.get('source_evidence') or {}
    record = binding.get('imported_record_ref') or {}
    use, profile = binding.get('qualified_Use_ref'), binding.get('source_profile_id')
    if (record.get('producer_domain') != 'user_provided' or evidence.get('record_ref') != record
            or evidence.get('evidence_maturity') != 'user_provided'
            or evidence.get('formal_review_status') != 'not_independently_verified'
            or evidence.get('calculation_scope') != 'provisional_early_screening'
            or not profile or type(use) is not dict or use.get('canonical_slot_id') != slot.get('slot_id')):
        return {}
    physical = slot.get('physical_profile') or {}
    social = slot.get('source_SOC') or {}
    use_scope = (slot.get('source_Use') or {}).get('original_Use_identity_and_scope', {})
    if not isinstance(use_scope,dict) or any(key in use_scope and use_scope[key] != use.get(key)
            for key in ('use_id','canonical_slot_id')):
        return {}
    facts = []
    for view in slot.get('source_field_views', []):
        pointer = (view.get('binding') or {}).get('field_pointer','')
        if pointer.endswith(('/physical','/physical_profile')):
            value, explicit = physical, False
        elif pointer.endswith('/source_SOC'):
            value, explicit = (physical.get('source_SOC') if pointer.endswith(('/physical/source_SOC',
                '/physical_profile/source_SOC')) else social), True
            if not value:
                value = view.get('value')
        else:
            continue
        if (type(value) is not dict or view.get('evidence_maturity') != 'user_provided'
                or view.get('formal_review_status') != 'not_independently_verified' or not source_field_matches_value(
                    view, value, record_ref=record, source_profile_id=profile, use_identity=use)):
            continue
        source_base = {'record_ref':record, 'validation_ref':view['validation_ref'],
            'parent_field_pointer':pointer, 'parent_field_value_sha256':
                view.get('field_value_sha256') or hashlib.sha256(canonical(value)).hexdigest(),
            **{key:view[key] for key in ('source_refs','limits','scope_limits') if key in view}}
        roots = [((),value,explicit)]
        if not explicit and type(value.get('source_SOC')) is dict:
            roots.append((('source_SOC',),value['source_SOC'],True))
        for prefix, root, is_social in roots:
            observations = _provisional_soc_observations(root, explicit=is_social)
            if not is_social and slot['slot_id'] in ('floor_upper_finish','foundation_floor_covering'):
                observations = chain(observations,_floor_product_class_literals(root))
            for path, field in observations:
                if not is_social and field['property'] in _GLAZING_FIELDS and slot['slot_id'] != 'window_glazing':
                    continue
                source = {**source_base,'binding':{'source_profile_id':profile,'use_identity':use,
                    'field_pointer':_soc_member_path(pointer,(*prefix,*path))}}
                facts.append({'field':field,'source':source,'declared_Use_scope':use_scope,
                              'source_class':'explicit_SOC' if is_social else 'selected_physical'})
    return {'provisional_SOC_fields':facts} if facts else {}


def need(ok, code):
    if not ok:
        raise ValueError(code)


def source_use_conditions(use):
    """Read the exact Use projection produced by read_selected_facets."""
    declared = use.get('original_Use_identity_and_scope') or {}
    original = declared.get('source_use_conditions')
    direct = use.get('source_use_conditions')
    need(original is None or direct is None or original == direct,
         'SOURCE_USE_CONDITIONS_DECLARATION_CONFLICT')
    result = original if original is not None else direct
    need(result is None or type(result) is dict, 'SOURCE_USE_CONDITIONS_OBJECT_REQUIRED')
    return result or {}


def _slot(use):
    values = [use[key] for key in ('canonical_slot_id', 'slot_id') if key in use]
    need(values and len(set(values)) == 1, 'EXACT_DECLARED_USE_SLOT_REQUIRED')
    return values[0]


def _assign(target, parts, value):
    for part in parts[:-1]:
        target = target.setdefault(part, {})
    if parts:
        need(parts[-1] not in target or target[parts[-1]] == value, 'QUALIFIED_FACET_FIELD_CONFLICT')
        target[parts[-1]] = deepcopy(value)


def _facet_bytes(value):
    # Source walkers retain the original key order.
    return json.dumps(value, ensure_ascii=False, allow_nan=False, separators=(',', ':')).encode('utf-8')


def read_selected_facets(provider, binding, *, task_facts=None, reference_views=False, terminal=None):
    ref, pid, selected = binding['imported_record_ref'], binding['source_profile_id'], binding['qualified_Use_ref']
    key = None
    read_revision = getattr(provider, 'publication_pool_revision', None)
    if task_facts is not None and callable(read_revision) and callable(getattr(provider, 'check_current', None)):
        # Only immutable source values cross component preparation scopes.
        key = (provider, getattr(provider, 'rule_version', None),
            canonical((ref, pid, selected, binding['canonical_slot_id'],
                       terminal['reviews_ref'] if terminal is not None else None)))
        revision = read_revision()
        held = task_facts.get(key)
        if held is not None:
            held_revision, validation, values = held
            try:
                current = provider.check_current(ref, validation['validation_ref'])
            except ValueError as error:
                task_facts.pop(key)
                if str(error) != 'CANONICAL_FROZEN_VALIDATION_REFERENCE_CHANGED':
                    raise
            else:
                if current == validation and held_revision == revision == read_revision():
                    if type(values) is dict:
                        profile, use = json.loads(values['profile_use'])
                        if reference_views and values['references'] is None:
                            references = source_field_references(json.loads(values['raw_views']))
                            if revision == read_revision():
                                task_facts[key] = (revision, validation, {**values,'references':_facet_bytes(references)})
                            return profile, use, references
                        views = values['references'] if reference_views else values['raw_views']
                        return profile, use, json.loads(views)
                    profile, use, views = deepcopy(values)
                    return profile, use, source_field_references(views) if reference_views else views
                task_facts.pop(key)
    loaded = provider.get_record(ref)
    need(loaded['record_ref'] == ref and loaded.get('validation_ref'), 'EXACT_CURRENT_POOL_RECORD_REQUIRED')
    validation = provider.check_current(ref, loaded['validation_ref']) if key is not None else None
    source_evidence = None
    if ref['producer_domain'] == 'user_provided':
        need(loaded.get('evidence_maturity') == 'user_provided' and
            loaded.get('formal_review_status') == 'not_independently_verified',
            'RECEIVER_ASSIGNED_USER_EVIDENCE_MATURITY_REQUIRED')
        source_evidence = {'record_ref': deepcopy(ref), 'evidence_maturity': 'user_provided',
            'formal_review_status': 'not_independently_verified', 'calculation_scope': 'provisional_early_screening'}
    data = loaded['data']
    direct = 'profile' in data
    profiles = [data['profile']] if direct else data['technical_evidence']['profiles']
    uses = data['Uses'] if direct else data['technical_evidence']['selected_Uses']
    ps = [(i, row) for i, row in enumerate(profiles) if row['source_profile_id'] == pid]
    us = [(i, row) for i, row in enumerate(uses) if row['use_id'] == selected['use_id']]
    need(len(ps) == len(us) == 1, 'EXACT_SELECTED_POOL_PROFILE_USE_REQUIRED')
    pi, metadata = ps[0]
    ui, use_metadata = us[0]
    profile_ids = use_metadata.get('profile_ids', [use_metadata['source_profile_id']] if 'source_profile_id' in use_metadata else [])
    need(pid in profile_ids and _slot(use_metadata) == selected['canonical_slot_id'] == binding['canonical_slot_id'],
         'EXACT_SELECTED_POOL_PROFILE_USE_MISMATCH')
    if 'source_profile_id' in use_metadata:
        need(use_metadata['source_profile_id'] == pid, 'DECLARED_USE_PROFILE_FIELDS_CONFLICT')
    if 'object_identity' in use_metadata:
        need(use_metadata['object_identity'] == selected.get('object_identity'), 'EXACT_SELECTED_POOL_USE_OBJECT_MISMATCH')
    base = '/profile' if direct else '/technical_evidence/profiles/' + str(pi)
    use_base = '/Uses/' + str(ui) if direct else '/technical_evidence/selected_Uses/' + str(ui)
    roots = {
        'physical': [base + ('/physical' if direct else '/physical_profile')],
        'environment': [base + ('/ENV_candidate' if direct else '/bounded_ENV'), use_base + '/bounded_ENV'],
        'initial_cost': [base + '/complete_installed_service'],
        'social': [base + '/source_SOC'], 'service_life': [use_base + '/service_life'] if 'service_life' in use_metadata else [use_base],
    }
    if 'service_life_selection' in use_metadata:
        roots['service_life'] = [use_base + '/service_life_selection']
    facets, views, pointers, grouped, indexed = {}, [], {}, {}, {}
    for facet, expected in roots.items():
        fields = provider.lookup_fields(ref, source_profile_id=pid, use_id=selected['use_id'], facet=facet)
        indexed[facet]=fields
        need(type(fields) is list, 'EXACT_POOL_FIELD_INDEX_ROWS_REQUIRED')
        requests = []
        for root in expected:
            covering = [row for row in fields if root == row['data_pointer'] or root.startswith(row['data_pointer'] + '/')]
            paths = [root] if covering else [row['data_pointer'] for row in fields if row['data_pointer'].startswith(root + '/')]
            for path in dict.fromkeys(paths):
                requests.append({'source_profile_id': pid, 'use_identity': deepcopy(selected), 'field_pointer': '/data' + path})
        if facet=='social' and not requests:
            child=roots['physical'][0]+'/source_SOC'
            physical_fields=indexed['physical']
            physical_metadata=data
            for part in roots['physical'][0].split('/')[1:]:
                physical_metadata=physical_metadata[int(part)] if type(physical_metadata) is list else physical_metadata[part]
            if (type(physical_metadata) is dict and physical_metadata.get('source_SOC')
                    and any(child==row['data_pointer'] or child.startswith(row['data_pointer']+'/') for row in physical_fields)):
                roots['social'].append(child)
                requests.append({'source_profile_id':pid,'use_identity':deepcopy(selected),'field_pointer':'/data'+child})
        grouped[facet] = requests
    all_requests = [request for requests in grouped.values() for request in requests]
    all_returned = provider.read_fields(ref, all_requests) if all_requests else []
    need(len(all_returned) == len(all_requests) and all(row.get('validation_ref') == loaded['validation_ref'] for row in all_returned),
         'ONE_EXACT_PROFILE_USE_VALIDATION_STATE_REQUIRED')
    if source_evidence is not None:
        need(all(row.get('evidence_maturity') == 'user_provided' and
            row.get('formal_review_status') == 'not_independently_verified' for row in all_returned),
            'EXACT_RECEIVER_USER_FIELD_MATURITY_REQUIRED')
    offset = 0
    for facet, requests in grouped.items():
        expected = roots[facet]
        returned = all_returned[offset:offset + len(requests)]
        offset += len(requests)
        values = {}
        for request, row in zip(requests, returned):
            views.append(deepcopy(row))
            if row['availability'] != 'present':
                continue
            path = request['field_pointer'][5:]
            root = next(root for root in expected if path == root or path.startswith(root + '/'))
            if path == root:
                need(root not in values or values[root] == row['value'], 'QUALIFIED_FACET_FIELD_CONFLICT')
                values[root] = deepcopy(row['value'])
            else:
                relative = path[len(root) + 1:].split('/')
                # A reviewed array descendant is retained as its own view; it is
                # not expanded into an apparently complete source array.
                if not any(part.isdecimal() for part in relative):
                    _assign(values.setdefault(root, {}), relative, row['value'])
        unique = []
        for value in values.values():
            if value not in unique:
                unique.append(value)
        facets[facet] = unique[0] if len(unique) == 1 else {}
        pointers[facet] = ['/data' + path for path in values]
        if len(unique) > 1:
            facets[facet] = {'qualified_facet_status': 'ambiguous', 'reason': 'NON_EQUIVALENT_QUALIFIED_FACET_FIELDS_REQUIRE_CHOICE'}
    original_physical = data
    for part in roots['physical'][0].split('/')[1:]:
        original_physical = original_physical[int(part)] if type(original_physical) is list else original_physical[part]
    representation = lambda value: json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(',', ':'), allow_nan=False)
    qualified_physical = facets['physical']
    complete = type(qualified_physical) is dict and representation(qualified_physical) == representation(original_physical)
    # Normal3 separately classifies the complete Source basic/technical facts.
    # Raw documentary wrappers outside those reviewed children are not inputs.
    operative = type(qualified_physical) is dict and all(key in qualified_physical and key in original_physical and
        representation(qualified_physical[key]) == representation(original_physical[key]) for key in ('source_basic', 'source_technical'))
    need(complete or operative, 'NATIVE_PHYSICAL_SPECIFICATION_NOT_SOURCE_COVERED')
    profile = {'source_profile_id': pid, 'source_fact_key': metadata.get('source_fact_key'),
        'physical_profile': deepcopy(facets['physical']), 'bounded_ENV': deepcopy(facets['environment']),
        'complete_installed_service': deepcopy(facets['initial_cost']), 'source_SOC': deepcopy(facets['social']),
        'qualified_facet_pointers': pointers}
    use = {'use_id': use_metadata['use_id'], 'source_profile_id': pid, 'canonical_slot_id': _slot(use_metadata),
        'service_life': deepcopy(facets['service_life']) if 'service_life' in use_metadata else {}, 'original_Use_identity_and_scope': {
            key: deepcopy(use_metadata[key]) for key in ('use_id', 'source_profile_id', 'profile_ids', 'canonical_slot_id',
                'slot_id', 'source_fact_key', 'conditions_and_scope', 'source_use_conditions', 'named_use_condition', 'limits') if key in use_metadata}}
    from .typed_source_inputs import source_scope_disclosure
    if 'service_life_selection' in use_metadata:
        from .qualified_facts import validate_service_life_selection
        need(facets['service_life'] == use_metadata['service_life_selection'],
             'LIFETIME_SELECTION_NOT_SOURCE_COVERED')
        use['service_life_selection'] = deepcopy(validate_service_life_selection(facets['service_life']))
        use['service_life'] = {}
    for container in ('source_use_conditions', 'service_life'):
        value = use_metadata.get(container)
        if type(value) is dict:
            source_scope_disclosure(value.get('source_scope'))
    if 'early_estimate_use' in use_metadata:
        use['early_estimate_use'] = deepcopy(use_metadata['early_estimate_use'])
    if 'applicability_rules' in use_metadata:
        from .qualified_facts import validate_material_use_rules
        use['applicability_rules'] = deepcopy(validate_material_use_rules(use_metadata['applicability_rules']))
    if source_evidence is not None:
        profile['source_evidence'] = deepcopy(source_evidence)
        use['source_evidence'] = deepcopy(source_evidence)
    from .canonical_source_env import native_environment_projection
    if terminal is not None:
        from .canonical_preparation import package_environment_projection
        profile['adopted_terminal_environment'] = terminal
        profile['native_environment_projection'] = package_environment_projection(terminal)
    elif 'reviewed_environment_fields' not in profile['bounded_ENV']:
        from shared_evidence_pool_r1.normal3_index_r1 import REFERENCE_INDEX_VERSION
        read_index = getattr(provider, 'reference_source_facts', None)
        rows = read_index(ref, source_profile_id=pid, use_id=selected['use_id']) if read_index else []
        value_sha = hashlib.sha256(representation(profile['bounded_ENV']).encode('utf-8')).hexdigest()
        matches = [fact['projection'] for row in rows
            if row.get('index_version') == REFERENCE_INDEX_VERSION and row.get('record_ref') == ref
                and row.get('canonical_slot_id') == binding['canonical_slot_id']
            for fact in row['source_facts'] if fact['value_sha256'] == value_sha
                and '/data' + fact['data_pointer'] in pointers['environment']]
        need(not matches or all(item == matches[0] for item in matches), 'IMPORTED_ENV_REFERENCE_FACT_CONFLICT')
        profile['native_environment_projection'] = (deepcopy(matches[0]) if matches
            else native_environment_projection(profile['bounded_ENV']))
    references = source_field_references(views) if reference_views else None
    values = profile, use, views
    if key is not None and len(task_facts) < _TASK_FACT_LIMIT:
        current = provider.check_current(ref, loaded['validation_ref'])
        need(current == validation, 'CANONICAL_VALIDITY_CHANGED_DURING_READ')
        if revision == read_revision():
            from shared_evidence_pool_r1.canonical_material_collection_r1 import CanonicalMaterialCollection
            held_values = None
            if type(provider) is CanonicalMaterialCollection:
                # The original collection returns JSON documents. Keep key
                # order for consumers that walk source fields in order.
                try:
                    held_values = {'profile_use':_facet_bytes((profile,use)), 'raw_views':_facet_bytes(views),
                        'references':_facet_bytes(references) if reference_views else None}
                except (TypeError, ValueError):
                    pass  # Preserve detachment for any non-JSON value.
            task_facts[key] = (deepcopy((revision, validation, values)) if held_values is None
                               else (revision, deepcopy(validation), held_values))
    return profile, use, references if reference_views else views


# Shared with catalogue display and the native flat-loader module.
from .catalogue.canonical_capture import source_thickness
