"""Versioned study DATA validation; external material/ENV reviews are unchanged."""
from decimal import Decimal
from .batch_contract import PreparedPackage, PreparedRecord, canonical, document, need, sha, text

SCHEMA = 'mas-scaffold-study-kit/1.0'
DATASET = 'mas-scaffold-study-kit-catalogue/1.0'
PRODUCER = 'construction_options_library'
ROLES = ('setup', 'rental', 'dismantling')


def normalize_kit(data):
    """Mechanical consumer view; original dataset bytes remain in the pool."""
    validate_kit(data)
    services = {}
    for role, row in data['rates'].items():
        rental = row['unit'] == 'EUR/(m2*week)'
        services[role] = dict(sirados_code=row['sirados_code'], amount_lexeme=row['amount_lexeme'],
            native_unit='m2week' if rental else 'm2', quantity_unit='m2',
            billing={'kind': 'native_weeks' if rental else 'once'})
    return {**data, 'services': services, 'allowed_event_kinds': ['initial_installation', 'replacement'],
        'price_context_literal': data['price_context']['reference_period'], 'load_class_literal': str(data['load_class'])}


def validate_kit(data):
    need(type(data) is dict and data.get('schema_version') == SCHEMA, 'BUILTIN_SCAFFOLD_KIT_SCHEMA_REQUIRED')
    for key in ('kit_id', 'version', 'label', 'system', 'width_class'):
        text(data.get(key))
    need(type(data.get('load_class')) is int and data['load_class'] > 0, 'BUILTIN_SCAFFOLD_LOAD_CLASS_REQUIRED')
    need(data.get('currency') == 'EUR' and data.get('net_basis') == 'net', 'BUILTIN_SCAFFOLD_NET_EUR_REQUIRED')
    need(data.get('geometry_method') == 'sum_actual_facade_length_times_height' and
        data.get('applicable_phases') == ['construction', 'replacement'], 'BUILTIN_SCAFFOLD_STUDY_SCOPE_REQUIRED')
    price = data.get('price_context', {})
    for key in ('reference_period', 'rate_basis', 'relative_year0_research_basis', 'research_basis_version'):
        text(price.get(key))
    need(type(data.get('rates')) is dict and set(data['rates']) == set(ROLES), 'BUILTIN_SCAFFOLD_THREE_SERVICE_ROLES_REQUIRED')
    for role in ROLES:
        value = data['rates'][role]
        need(type(value) is dict and set(value) == {'sirados_code', 'amount_lexeme', 'unit', 'billing_rule'},
             'BUILTIN_SCAFFOLD_EXACT_VERSIONED_RATE_DATA_REQUIRED')
        text(value['sirados_code'])
        need(type(value['amount_lexeme']) is str and Decimal(value['amount_lexeme']).is_finite() and
             Decimal(value['amount_lexeme']) >= 0, 'BUILTIN_SCAFFOLD_NONNEGATIVE_RATE_REQUIRED')
        need((role == 'rental' and value['unit'] == 'EUR/(m2*week)' and value['billing_rule'] ==
                'area_times_rental_weeks_once_per_actual_shared_package') or
             (role != 'rental' and value['unit'] == 'EUR/m2' and value['billing_rule'] == 'area_once_per_actual_shared_package'),
             'BUILTIN_SCAFFOLD_VERSIONED_BILLING_RULE_REQUIRED')
    return data


def prepare_dataset(raw, *, expected_sha256):
    need(type(raw) is bytes and 0 < len(raw) <= 1024 * 1024 and sha(raw) == expected_sha256,
         'BUILTIN_SCAFFOLD_EXACT_SELECTED_DATA_BYTES_REQUIRED')
    value = document(raw)
    need(value.get('schema_version') == DATASET and type(value.get('records')) is list and len(value['records']) == 2, 'BUILTIN_SCAFFOLD_TWO_KIT_DATASET_REQUIRED')
    text(value.get('catalogue_id'));text(value.get('version'))
    records, ids = [], set()
    validation = canonical({'rule_version': SCHEMA, 'status': 'valid', 'known_missing': [],
        'limits': ['Built-in prospective study DATA; three SIRADOS code traces only; no external Source review claimed.',
                   'Actual complete building facade BIM quantities remain required.']})
    for original in value['records']:
        kit = {**original, 'shared_study_rule': value['shared_study_rule']}
        validate_kit(kit)
        need(kit['kit_id'] not in ids, 'BUILTIN_SCAFFOLD_DUPLICATE_KIT_ID');ids.add(kit['kit_id'])
        identity = dict(mode_id='material_mode', producer_domain=PRODUCER, source_schema_version=SCHEMA,
            permanent_id=kit['kit_id'], record_version=kit['version'])
        row = dict(record_id=kit['kit_id'] + '@' + kit['version'], **{k:v for k,v in identity.items() if k != 'mode_id'}, data=kit)
        records.append(PreparedRecord(identity=canonical(identity), raw=canonical(row), members=(),
            format='mas-evidence-batch/1.1', validation_raw=validation))
    identity = dict(mode_id='material_mode', producer_domain=PRODUCER, package_id=value['catalogue_id'], package_version=value['version'])
    return PreparedPackage(identity=canonical(identity), raw=raw, manifest_raw=canonical(identity),
        reviews_raw=canonical({'builtin_data_rule': SCHEMA, 'external_Source_review_claimed': False}),
        members=(), records=tuple(records), validation_raw=validation, external_refs=())
