"""Portable service data on the existing atomic shared-pool writer.

Validation establishes readable inputs, never project adoption or independent review.
"""
from decimal import Decimal, InvalidOperation
import re

from .batch_contract import (PreparedPackage, PreparedRecord, _archive, canonical,
                            document, member_path, need, sha, text)

SCHEMA = 'mas-service-package/1.0'
RECORDS = 'mas-service-package-records/1.0'
RULE = 'mas-uploaded-service-validation/1.0'
SCAFFOLD = 'mas-scaffold-kit/1.1'
REMOVAL = 'mas-removal-disposal-service/1.0'
KINDS = {'scaffolding': SCAFFOLD, 'removal_disposal': REMOVAL}
ROLES = ('setup', 'rental', 'dismantling')


class ServicePackageError(ValueError):
    def __init__(self, issues):
        self.issues = issues
        super().__init__('SERVICE_PACKAGE_REJECTED: ' + canonical(issues).decode())


def compatible(manifest):
    return manifest.get('schema_version') == SCHEMA


def _object(value, required, optional=()):
    need(type(value) is dict and set(required) <= set(value) <= set(required) | set(optional),
         'SERVICE_FIELDS_REQUIRED_OR_UNSUPPORTED')


def _texts(value, *, nonempty=False):
    need(type(value) is list and (value or not nonempty), 'SERVICE_TEXT_LIST_REQUIRED')
    for item in value:
        text(item)
    need(len(set(value)) == len(value), 'SERVICE_DUPLICATE_LIST_VALUE')


def _decimal(value):
    need(type(value) is str and 0 < len(value) <= 1000, 'SERVICE_PRICE_DECIMAL_TEXT_REQUIRED')
    need(re.fullmatch(r'(0|[1-9][0-9]*)(\.[0-9]+)?', value) is not None, 'SERVICE_PRICE_DECIMAL_TEXT_REQUIRED')
    try:
        number = Decimal(value)
    except InvalidOperation as exc:
        raise ValueError('SERVICE_PRICE_DECIMAL_TEXT_REQUIRED') from exc
    need(number.is_finite() and number >= 0, 'SERVICE_FINITE_NONNEGATIVE_PRICE_REQUIRED')
    return number


def _source(source):
    _object(source, ('name', 'original_id', 'version_or_period', 'evidence_refs'))
    for key in ('name', 'original_id', 'version_or_period'):
        text(source[key])
    need(type(source['evidence_refs']) is list, 'SERVICE_SOURCE_REFERENCES_REQUIRED')


def validate_scaffold(kit):
    _object(kit, ('schema_version', 'kit_id', 'version', 'label', 'system', 'load_class',
                 'width_class', 'currency', 'net_basis', 'price_context', 'geometry_method',
                 'applicable_phases', 'conditions', 'shared_scope', 'rates'))
    need(kit['schema_version'] == SCAFFOLD, 'SERVICE_SCAFFOLD_SCHEMA_REQUIRED')
    for key in ('kit_id', 'version', 'label', 'system', 'load_class', 'width_class', 'shared_scope'):
        text(kit[key])
    need(kit['currency'] == 'EUR' and kit['net_basis'] == 'net', 'SERVICE_NET_EUR_REQUIRED')
    _object(kit['price_context'], ('reference_period', 'rate_basis'))
    for value in kit['price_context'].values():
        text(value)
    need(kit['geometry_method'] == 'sum_actual_facade_length_times_height',
         'SERVICE_UNSUPPORTED_SCAFFOLD_QUANTITY_ROUTE')
    _texts(kit['applicable_phases'], nonempty=True)
    need(set(kit['applicable_phases']) <= {'construction', 'replacement'}, 'SERVICE_UNSUPPORTED_SCAFFOLD_PHASE')
    _texts(kit['conditions'], nonempty=True)
    need(type(kit['rates']) is dict and set(kit['rates']) == set(ROLES), 'SERVICE_COMPLETE_THREE_PART_KIT_REQUIRED')
    for role in ROLES:
        rate = kit['rates'][role]
        _object(rate, ('amount_lexeme', 'unit', 'source', 'included', 'excluded', 'pricing_condition'),
                ('period_weeks', 'included_weeks'))
        _decimal(rate['amount_lexeme']); _source(rate['source'])
        _texts(rate['included'], nonempty=True); _texts(rate['excluded']); text(rate['pricing_condition'])
        need(rate['unit'] == ('EUR/(m2*week)' if role == 'rental' else 'EUR/m2'),
             'SERVICE_UNSUPPORTED_SCAFFOLD_BILLING_UNIT')
        if role == 'rental':
            need(_decimal(rate.get('period_weeks')) == 1 and _decimal(rate.get('included_weeks')) == 0,
                 'SERVICE_UNSUPPORTED_SCAFFOLD_RENTAL_PERIOD')
        else:
            need(not {'period_weeks', 'included_weeks'} & set(rate), 'SERVICE_UNEXPECTED_RENTAL_PERIOD')
    need(len({row['pricing_condition'] for row in kit['rates'].values()}) == 1,
         'SERVICE_KIT_PRICING_CONDITIONS_DIFFER')
    return kit


def normalize_scaffold(kit):
    """Use the established area/week route; preserve source prices without rounding."""
    validate_scaffold(kit)
    services = {role: dict(source=rate['source'], source_position=rate['source']['original_id'],
        amount_lexeme=rate['amount_lexeme'], native_unit='m2week' if role == 'rental' else 'm2',
        quantity_unit='m2', billing={'kind': 'native_weeks' if role == 'rental' else 'once'},
        included=rate['included'], excluded=rate['excluded']) for role, rate in kit['rates'].items()}
    return {**kit, 'services': services,
        'allowed_event_kinds': [('initial_installation' if phase == 'construction' else phase)
                                for phase in kit['applicable_phases']],
        'price_context_literal': kit['price_context']['reference_period'], 'load_class_literal': kit['load_class']}


def validate_removal(service):
    from unified_assessment_r1.canonical_lcc_contracts import PRICE_FACT, SERVICE_USE, validate_record
    _object(service, ('schema_version', 'service_id', 'version', 'label', 'source', 'price', 'uses',
                     'sub_component_types', 'quantity_basis', 'included', 'excluded', 'mutually_exclusive_services'),
                     ('applicability', 'observation_only', 'condition_rules'))
    need(service['schema_version'] == REMOVAL, 'SERVICE_REMOVAL_SCHEMA_REQUIRED')
    observation = service.get('observation_only', False)
    need(type(observation) is bool, 'SERVICE_QUOTATION_STATUS_REQUIRED')
    for key in ('service_id', 'version', 'label', 'quantity_basis'):
        text(service[key])
    _source(service['source'])
    for key in ('sub_component_types', 'included', 'excluded', 'mutually_exclusive_services'):
        _texts(service[key], nonempty=key in ('sub_component_types', 'included') and not observation)
    price = service['price']; validate_record(price, PRICE_FACT)
    need((price['service_id'], price['service_version']) == (service['service_id'], service['version']),
         'SERVICE_PRICE_IDENTITY_CONFLICT')
    _decimal(price['unit_net_price'])
    need(price['price_basis'] == 'original_unadjusted' and price['price_kind'] == 'unit_service_price'
         and price['billing']['kind'] == 'once', 'SERVICE_UNSUPPORTED_REMOVAL_PRICE_BASIS')
    need(price['native_unit'] in ('m2', 'm3', 'kg', 't', 'm', 'piece')
         and price['native_unit'] == price['quantity_unit'], 'SERVICE_UNSUPPORTED_REMOVAL_QUANTITY_UNIT')
    need(price['price_date_state'] != 'not_declared', 'SERVICE_PRICE_PERIOD_REQUIRED')
    need(type(service['uses']) is list and bool(service['uses']) != observation
         and (not observation or 'applicability' not in service), 'SERVICE_APPLICABLE_USES_REQUIRED')
    seen = set()
    for use in service['uses']:
        validate_record(use, SERVICE_USE)
        key = (use['use_id'], use['use_version'])
        need(key not in seen, 'SERVICE_DUPLICATE_USE'); seen.add(key)
        need((use['service_id'], use['service_version']) == (service['service_id'], service['version']),
             'SERVICE_USE_PRICE_IDENTITY_CONFLICT')
        need(set(use['operations']) <= {'demolition', 'disposal'}
             and set(use['allowed_event_kinds']) <= {'replacement', 'terminal'}, 'SERVICE_REMOVAL_SCOPE_REQUIRED')
        need(set(use['operations']) <= set(price['included_operations'])
             and not set(use['operations']) & set(price['excluded_operations']), 'SERVICE_OPERATION_COVERAGE_CONFLICT')
        need(use['qualification_state'] == 'qualified_for_declared_use' and not use['missing_inputs'],
             'SERVICE_DECLARED_USE_INPUTS_INCOMPLETE')
    if 'applicability' in service:
        rule = service['applicability']
        from unified_assessment_r1.canonical_service_rules import CONDITIONAL_MEMBERS_SCOPE
        conditional = type(rule) is dict and rule.get('schema_version') == CONDITIONAL_MEMBERS_SCOPE
        _object(rule, ('schema_version','scope','members','minimum_optional_members') if conditional else
                ('schema_version','scope','members'))
        need((conditional or rule['schema_version']=='mas-removal-scope-applicability/1.0')
             and rule['scope'] in ('sub_component','sub_component_group','component')
             and type(rule['members']) is list and 0 < len(rule['members']) <= 128,
             'SERVICE_EXACT_SCOPE_APPLICABILITY_REQUIRED')
        roles, conditions = [], []
        for member in rule['members']:
            _object(member, ('slot_id','subject_condition','required') if conditional else ('slot_id','subject_condition'))
            if conditional:
                need(type(member['required']) is bool, 'SERVICE_EXPLICIT_MEMBER_REQUIREMENT_REQUIRED')
            roles.append(text(member['slot_id']))
            subject = member['subject_condition']
            need(type(subject) is dict and subject.get('grain')=='material_layer' and 'permanent_ids' not in subject,
                 'SERVICE_LAYER_PREDICATES_REQUIRED')
            if subject.get('minimum_thickness_exclusive'):
                need(subject.get('minimum_thickness_m') is not None,
                     'SERVICE_EXCLUSIVE_MINIMUM_THICKNESS_REQUIRED')
            conditions.append(subject)
        if conditional:
            optional_count = sum(not member['required'] for member in rule['members'])
            minimum = rule['minimum_optional_members']
            need(rule['scope'] == 'sub_component_group' and type(minimum) is int
                 and 0 < minimum <= optional_count < len(roles), 'SERVICE_CONDITIONAL_SCOPE_REQUIREMENTS_INVALID')
        need(set(roles)==set(service['sub_component_types']) and len(set(roles))==len(roles)
             and (len(roles)==1 if rule['scope']=='sub_component' else len(roles)>1
                  if rule['scope']=='sub_component_group' else True), 'SERVICE_EXACT_SCOPE_MEMBER_SET_REQUIRED')
        for use in service['uses']:
            need(use['subject_conditions']==[{'grain':'service'}], 'SERVICE_SCOPE_PREDICATES_REQUIRED')
            validate_record({**use,'subject_conditions':conditions}, SERVICE_USE)
    if service['quantity_basis'] == 'source_native_group_measured':
        need(not observation and service.get('applicability',{}).get('scope') in ('sub_component_group','component')
             and all('source_native_measured' in use['allowed_quantity_bases'] for use in service['uses']),
             'SERVICE_MEASURED_WORK_SCOPE_REQUIRED')
    if 'condition_rules' in service:
        from unified_assessment_r1.qualified_facts import validate_condition_rules
        validate_condition_rules(service['condition_rules'], service['uses'], service['sub_component_types'])
    return service


def prepare(raw, *, files=None, read_existing_attachment=None):
    files = _archive(raw) if files is None else files
    need({'manifest.json', 'records.json', 'reviews.json'} <= set(files), 'POOL_THREE_BATCH_DOCUMENTS_REQUIRED')
    manifest, records, reviews = (document(files[name]) for name in ('manifest.json', 'records.json', 'reviews.json'))
    _object(manifest, ('schema_version', 'package_kind', 'package_id', 'package_version', 'producer_domain',
                       'record_schema', 'members', 'records'))
    need(compatible(manifest) and manifest['package_kind'] in KINDS, 'SERVICE_PACKAGE_KIND_REQUIRED')
    need(manifest['record_schema'] == KINDS[manifest['package_kind']], 'SERVICE_PACKAGE_RECORD_SCHEMA_CONFLICT')
    for key in ('package_id', 'package_version', 'producer_domain'):
        text(manifest[key])
    _object(records, ('schema_version', 'records'))
    need(records['schema_version'] == RECORDS and type(records['records']) is list and records['records'],
         'SERVICE_RECORDS_REQUIRED')
    _object(reviews, ('schema_version', 'reviews'))
    need(reviews['schema_version'] == 'mas-service-package-reviews/1.0' and type(reviews['reviews']) is list,
         'SERVICE_REVIEWS_REQUIRED')
    need(type(manifest['members']) is list and type(manifest['records']) is list, 'SERVICE_INVENTORY_REQUIRED')
    members, by_hash, issues, descriptors = {}, {}, [], {}
    for meta in manifest['members']:
        _object(meta, ('path', 'bytes', 'sha256', 'media_type'))
        name = member_path(meta['path'])
        need(name != 'manifest.json' and name not in members and name in files and type(meta['bytes']) is int
             and meta['bytes'] == len(files[name]) and meta['sha256'] == sha(files[name]), 'SERVICE_MEMBER_CONTENT_CONFLICT')
        if name not in ('records.json', 'reviews.json'):
            need(name == 'attachments/' + meta['sha256'] and meta['media_type'] in
                 ('application/pdf', 'image/png', 'image/jpeg', 'text/plain', 'application/json'),
                 'SERVICE_DATA_ATTACHMENT_REQUIRED')
            need(not files[name].startswith((b'MZ', b'\x7fELF', b'#!')), 'SERVICE_EXECUTABLE_CONTENT_REFUSED')
        members[name] = (canonical(meta), files[name])
        need(meta['sha256'] not in by_hash, 'SERVICE_DUPLICATE_ATTACHMENT_CONTENT')
        by_hash[meta['sha256']] = members[name]
    need(set(files) == set(members) | {'manifest.json'}, 'SERVICE_UNDECLARED_MEMBER')
    for row in manifest['records']:
        _object(row, ('record_id', 'permanent_id', 'record_version', 'sha256'))
        for key in ('record_id', 'permanent_id', 'record_version'):
            text(row[key])
        need(row['record_id'] not in descriptors, 'SERVICE_DUPLICATE_RECORD_ID')
        descriptors[row['record_id']] = row
    external_members = {}
    def check_refs(value, path, used):
        if type(value) is dict:
            if 'sha256' in value:
                key = value['sha256']
                if key not in by_hash:
                    need(type(value.get('bytes')) is int and value['bytes'] > 0 and callable(read_existing_attachment),
                         'SERVICE_EXACT_EVIDENCE_REFERENCE_MISSING:' + path)
                    evidence = read_existing_attachment(dict(sha256=key, bytes=value['bytes']))
                    need(type(evidence) is bytes and len(evidence) == value['bytes'] and sha(evidence) == key,
                         'SERVICE_EXACT_EVIDENCE_CONTENT_CONFLICT:' + path)
                    need(not evidence.startswith((b'MZ', b'\x7fELF', b'#!')), 'SERVICE_EXECUTABLE_CONTENT_REFUSED')
                    meta = dict(path='attachments/' + key, sha256=key, bytes=len(evidence),
                                media_type='application/octet-stream', storage_origin='already_imported_pool')
                    external_members[key] = (canonical(meta), evidence)
                    by_hash[key] = external_members[key]
                meta = document(by_hash[value['sha256']][0])
                need(value.get('bytes', meta['bytes']) == meta['bytes'], 'SERVICE_EVIDENCE_SIZE_CONFLICT:' + path)
                used.add(value['sha256'])
            for key, child in value.items():
                check_refs(child, path + '/' + key, used)
        elif type(value) is list:
            for index, child in enumerate(value):
                check_refs(child, path + '/' + str(index), used)
    validation = canonical(dict(rule_version=RULE, status='valid', known_missing=[],
        limits=['User-provided source declarations; no independent review conferred.', 'Project quantities and adoption are required separately.']))
    prepared, identities, seen = [], set(), set()
    for index, row in enumerate(records['records']):
        path = '/records/' + str(index)
        try:
            _object(row, ('record_id', 'data'))
            text(row['record_id']); need(row['record_id'] not in seen, 'SERVICE_DUPLICATE_RECORD_ID')
            seen.add(row['record_id'])
            desc = descriptors.get(row['record_id'])
            need(desc is not None and desc['sha256'] == sha(canonical(row)), 'SERVICE_RECORD_CONTENT_CONFLICT')
            data = row['data']
            validator = validate_scaffold if manifest['package_kind'] == 'scaffolding' else validate_removal
            validator(data)
            id_key = 'kit_id' if manifest['package_kind'] == 'scaffolding' else 'service_id'
            need((data[id_key], data['version']) == (desc['permanent_id'], desc['record_version']), 'SERVICE_RECORD_IDENTITY_CONFLICT')
            used = set()
            check_refs(data, path + '/data', used)
            identity = dict(mode_id='material_mode', producer_domain=manifest['producer_domain'],
                source_schema_version=manifest['record_schema'], permanent_id=desc['permanent_id'], record_version=desc['record_version'])
            key = canonical(identity); need(key not in identities, 'SERVICE_DUPLICATE_RECORD_IDENTITY'); identities.add(key)
            prepared.append(PreparedRecord(identity=key, raw=canonical(row), members=tuple(by_hash[ref] for ref in sorted(used)),
                                           format=SCHEMA, validation_raw=validation))
        except (ValueError, TypeError, KeyError) as exc:
            issues.append(dict(path=path, record_id=row.get('record_id') if type(row) is dict else None, reason=str(exc)))
    if seen != set(descriptors):
        issues.append(dict(path='/manifest/records', reason='SERVICE_RECORD_INVENTORY_CONFLICT'))
    if issues:
        raise ServicePackageError(issues)
    return PreparedPackage(identity=canonical(dict(mode_id='material_mode', producer_domain=manifest['producer_domain'],
        package_id=manifest['package_id'], package_version=manifest['package_version'])), raw=raw,
        manifest_raw=files['manifest.json'], reviews_raw=files['reviews.json'], members=tuple(members.values()) + tuple(external_members.values()),
        records=tuple(prepared), validation_raw=validation, external_refs=())
