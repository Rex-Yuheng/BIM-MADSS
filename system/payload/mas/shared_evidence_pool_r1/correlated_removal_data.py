"""Validate the portable static removal scope before original pool admission."""
from .batch_contract import canonical, document, need, sha, member_path
from .standalone_material_codec_r7 import pointer


def _profile_scope_matches(profile, scope):
    from lcc_service_cashflow_r1.arithmetic_from_eco_r7 import decimal
    physical = profile['physical']; technical = physical['Source_technical']
    if scope['kind']=='fixed_igu':
        igu = technical['declared_IGU']; band = physical['Source_pane_area_band_m2']
        return (igu['whole_IGU_build_up']=='+'.join(str(value) for value in scope['build_up_mm'])
            and igu['gas']==scope['cavity_gas'] and decimal(str(band['minimum']))==decimal(scope['min_area_m2'])
            and decimal(str(band['maximum']))==decimal(scope['max_area_m2']))
    facts = {row['field']:row['value'] for row in technical['facts']}
    return facts.get('Bodenbelag')=='Linoleum' and decimal(str(facts['thickness_mm']))==decimal(scope['thickness_mm'])


def prepare_correspondence(table, files, manifest, *, contains_observations=False):
    from unified_assessment_r1.canonical_service_rules import validate_rule, CORRELATED_SCHEMA
    from unified_assessment_r1.correlated_service_scope import target_binding
    inventory = table['members']; rows = table['rows']; services = table['services']
    need(type(inventory) is list and 0 < len(inventory) <= 256 and type(rows) is list and 0 < len(rows) <= 32
        and type(services) is list and 0 < len(services) <= 16 and table['scope']['authority'] == 'isolated_source_evidence_only'
        and table['scope']['branches'] == len(rows) and table['scope']['services'] == len(services),
        'SERVICE_BOUNDED_STATIC_CORRESPONDENCE_REQUIRED')
    parsed = {}; listed = set()

    def value(ref):
        path = member_path(ref['member_path']); data = files.get(path)
        need(data is not None and len(data) == ref['bytes'] and sha(data) == ref['sha256'], 'SERVICE_CORRELATED_MEMBER_CHANGED')
        if path not in parsed:
            parsed[path] = document(data)
        result = pointer(parsed[path], ref['json_pointer']) if ref['json_pointer'] else parsed[path]
        need(sha(canonical(result)) == ref['value_sha256'], 'SERVICE_CORRELATED_VALUE_CHANGED')
        return result

    for ref in inventory:
        name = member_path(ref['member_path']); raw = files.get(name)
        need(name not in listed and raw is not None and len(raw) == ref['bytes'] and sha(raw) == ref['sha256'],
            'SERVICE_CORRELATED_INVENTORY_CHANGED')
        listed.add(name)
    if not contains_observations:
        for name in set(files) - {'manifest.json', 'reviews.json', manifest['declared_scope']['correlated_service_correspondence_ref']['path']}:
            need(name in listed, 'SERVICE_CORRELATED_UNDECLARED_MEMBER')
    selection_ref = table['selected_COL_scope']; selection = value(selection_ref)
    need(type(selection) is str and selection, 'SERVICE_CORRELATED_SOURCE_SELECTION_REQUIRED')
    selected = {}; covered = set()
    for service in services:
        position = service['source_position']; price = value(service['price']); use = value(service['Use'])
        old = value(service['measurement_rule']); rule = value(service['MAS_preview_rule'])
        authority_ref = service['authority']['current_COL_correspondence_selection']
        authority = value(authority_ref)
        review = value(service['accepted_static_review_scope']); subject = value(service['original_signed_subject_scope'])
        need(use['use_id'] not in selected and use['qualification_state'] == 'unavailable' and use['missing_inputs']
            and set(use['operations']) == {'demolition', 'disposal'} and use['allowed_purposes'] == ['main_lcc']
            and use['allowed_quantity_bases'] == ['source_native_measured']
            and all(authority_ref[k] == selection_ref[k] for k in ('member_path','bytes','sha256'))
            and authority_ref['json_pointer'] == '/per_service/' + position
            and price['source_position'] == old['source_position'] == position and price['quantity_unit'] == price['native_unit'] == 'm2'
            and price['billing']['kind'] == 'once' and price['unit_net_price'] == service['Mittel']
            and all(use[k] == service[k] == authority['original_identity'][k] for k in ('service_id','service_version','use_id','use_version'))
            and (price['service_id'], price['service_version']) == (use['service_id'], use['service_version'])
            and review['status'] == 'accepted' and review['scope_item_id'] == subject['scope_item_id'] == use['use_id']
            and old['source_use_acceptance']['state'] == 'accepted_conditional_static_scope_not_project_qualification'
            and old['runtime_qualification'] is old['actual_project_inputs_supplied'] is False
            and old['quantity_method']['kind'] == 'source_native_service_area'
            and old['service_coverage']['original_complete_Mittel_not_split_or_rebuilt'] is True
            and rule['schema_version'] == CORRELATED_SCHEMA and rule['rule_id'] == old['rule_id']
            and rule['original_use_semantic_sha256'] == sha(canonical(use)) and rule['original_price_semantic_sha256'] == sha(canonical(price))
            and rule['original_measurement_rule_ref'] == use['measurement_rule_ref']
            and rule['allowed_event_kinds'] == use['allowed_event_kinds'] == subject['allowed_event_kinds']
            and not rule['pending_inputs'] and not rule['match_all'], 'SERVICE_CORRELATED_ORIGINAL_SCOPE_CHANGED')
        for key, raw_ref, historical in [('original_price', service['price'], old['price_fact_ref']),
                ('original_use', service['Use'], None), ('original_measurement_rule', service['measurement_rule'], use['measurement_rule_ref'])]:
            pins = {k: raw_ref[k] for k in ('member_path', 'bytes', 'sha256')}
            need(authority[key] == pins and (historical is None or (
                raw_ref['member_path'] == 'historical/' + historical['member_path']
                and all(raw_ref[k] == historical[k] for k in ('bytes','sha256'))
                and historical['package_id'] == table['historical_source_package_identity']['id']
                and historical['package_version'] == table['historical_source_package_identity']['version'])),
                'SERVICE_CORRELATED_HISTORICAL_IDENTITY_CHANGED')
        for key, owner_key, reference in [('signed_review_ref', 'original_review', service['accepted_static_review_scope']),
                ('signed_subject_ref', 'original_subject', service['original_signed_subject_scope'])]:
            need(rule[key] == authority[owner_key] == {'record_id': reference['member_path'], 'bytes': reference['bytes'], 'sha256': reference['sha256']},
                'SERVICE_CORRELATED_REVIEW_CHANGED')
        validate_rule(rule, allow_correlated=True)
        chosen = [row for row in rows if row['source_position'] == position]
        need([row['signed_branch_ordinal'] for row in chosen] == service['branch_ordinals']
            and len(chosen) == len(rule['target_branches']) == len(authority['selected_branches']),
            'SERVICE_CORRELATED_BRANCH_COVERAGE_CHANGED')
        for row, branch in zip(chosen, rule['target_branches'], strict=True):
            owner_branch = value(row['COL_selected_branch']); target = row['exact_target']; record = value(row['current_record'])
            data = value(row['current_Data']); own = value(row['current_Own']); profile = value(row['current_profile'])
            original = value(row['original_signed_target']); full_branch = value(row['full_signed_branch'])
            selected_hash = sha(canonical(owner_branch))
            need(selected_hash not in covered and owner_branch in authority['selected_branches']
                and all(owner_branch[key] == branch[key] for key in branch)
                and branch['target'] == target and branch['physical_scope'] == row['physical_scope']
                and _profile_scope_matches(profile, branch['physical_scope'])
                and row['frozen_identity'] == target['library_identity'] and row['canonical_slot_id'] == target['canonical_slot']
                and row['current_material_record_sha256'] == target['record_ref']['sha256'] == row['current_record']['sha256']
                and row['current_material_Data_sha256'] == target['data_sha256'] and row['rule_candidates'] == [rule['rule_id']]
                and data == record['data'] and own in data['Uses'] and profile == data['profile']
                and target['record_ref']['permanent_id'] == record['permanent_id']
                and target['record_ref']['record_version'] == record['record_version']
                and target['record_ref']['source_schema_version'] == record['source_schema_version']
                and target == target_binding(target['record_ref'], data, profile_id=profile['source_profile_id'],
                    own_use_id=own['use_id'], slot=row['canonical_slot_id']), 'SERVICE_CORRELATED_CURRENT_TARGET_CHANGED')
            covered.add(selected_hash)
            need(any(full_branch in part['exact_target_selectors'] for part in old['source_applicability_conditions'])
                and original == full_branch['original_relation_verbatim']['signed_target_binding_verbatim']
                and full_branch['branch_table_ordinal'] == row['signed_branch_ordinal'] == branch['signed_branch_ref']['historical_branch_ordinal']
                and branch['signed_branch_ref']['original_review_scope_pointer'] == service['accepted_static_review_scope']['json_pointer']
                and all(branch[key]['record_id'] == row[field]['member_path']
                    and all(branch[key][k] == row[field][k] for k in ('bytes','sha256','json_pointer','value_sha256'))
                    for key, field in [('signed_branch_ref','original_signed_target'), ('scope_companion_ref','full_signed_branch')]),
                'SERVICE_CORRELATED_SIGNED_BRANCH_CHANGED')
            evidence = row['old_material_evidence']
            for key, original_ref in [('Use',original['original_material_Use_logical_ref']),
                    ('profile',original['original_profile_logical_ref']),
                    ('accepted_material_scope',original['accepted_material_scope_ValueRef']['file'])]:
                need(all(evidence[key][field] == original_ref[field] for field in ('bytes','sha256')),
                    'SERVICE_CORRELATED_ORIGINAL_MATERIAL_EVIDENCE_CHANGED')
                value(evidence[key])
        selected[use['use_id']] = service
    need(len(covered) == len(rows), 'SERVICE_CORRELATED_UNMATCHED_BRANCH')
    return selected
