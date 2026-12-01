"""New versioned, non-temporal installed-service reference operation.

The original ECO _line requires a year and is not invoked here. This adapter
introduces the explicit quantity * original_decimal(Mittel) operation and uses
the original lexeme formatter. Current Owner/Root selection, actual numeric
permission, native code origin and finite retained input custody are external
owning requirements. Types, callbacks or matching refs authenticate none of them.
No files, runtime, Owner, Store, ENV function or session are opened by this code.
"""
from dataclasses import dataclass
import copy
import re

from mas.lifecycle_rules_r1.borrowed import OwnerCore
from mas.lifecycle_rules_r1.contracts import digest, need, number, references, text

INPUT_SCHEMA = 'mas-eco-native-service-reference-input/1.0'
RESULT_SCHEMA = 'mas-eco-native-service-reference-result/1.0'
OPERATION = 'mas-eco-native-base-service-amount/1.0'
ASSESSMENT_KIND = 'source_native_reference_interface_test'
ECO_MODULE = 'mas.eco_cost_execution_r7.calculations'
ECO_PIN = {'bytes': 20373, 'sha256': 'e59b6841ae782ff940362e2746e66bf35d5edd7721ec4f14961ab529e89f8cdc'}
PORTS = {'eco.source': '_source', 'eco.quantity': '_quantity',
         'eco.price_decimal': 'decimal', 'eco.amount_lexeme': 'lexeme'}
INPUT_KEYS = {'schema_version', 'assessment_kind', 'mode_id', 'object_identity', 'profile_id', 'use_id',
    'source_class', 'project_actual_quantity', 'source_refs', 'source_origin_refs', 'reviewed_scope_refs',
    'source_profile', 'quantity', 'original_price_lexeme', 'original_price_value_ref', 'lexical_conversion', 'purpose'}


@dataclass(frozen=True)
class ExpectedNativeServiceContext:
    """Independent owning input/oracle facts; this class creates no authority."""
    request_sha256: str
    qualification_ref: dict
    source_projection_ref: dict
    expected_value_lexeme: str
    expected_unit: str
    port_refs: dict


def _validate_input(request, expected):
    need(isinstance(expected, ExpectedNativeServiceContext), 'INDEPENDENT_NATIVE_SERVICE_EXPECTED_REQUIRED')
    references([expected.qualification_ref, expected.source_projection_ref])
    need(expected.expected_unit == 'EUR', 'EXACT_INDEPENDENT_EXPECTED_AMOUNT_UNIT_REQUIRED')
    number(expected.expected_value_lexeme)
    need(type(request) is dict and set(request) == INPUT_KEYS
         and request['schema_version'] == INPUT_SCHEMA and digest(request) == expected.request_sha256,
         'EXACT_SELECTED_NATIVE_SERVICE_INPUT_NO_TIME_ARGUMENTS_REQUIRED')
    need(request['mode_id'] == 'material_mode' and request['assessment_kind'] == ASSESSMENT_KIND
         and request['purpose'] == 'initial_installed_service_native_reference'
         and request['project_actual_quantity'] is None, 'ONLY_NATIVE_REFERENCE_NOT_PROJECT_OR_LCC')
    identity = request['object_identity']
    need(type(identity) is dict and set(identity) == {'authority_namespace_id', 'permanent_object_id', 'option_version'},
         'EXACT_SOURCE_OBJECT_IDENTITY_REQUIRED')
    for value in identity.values():
        text(value)
    for field in ('source_class', 'profile_id', 'use_id'):
        text(request[field])
    for field in ('source_refs', 'source_origin_refs', 'reviewed_scope_refs'):
        references(request[field])
    source = request['source_profile']
    need(type(source) is dict and source.get('source_amount_field') == 'Mittel'
         and source.get('net_basis') == 'net' and source.get('currency') == 'EUR',
         'ORIGINAL_NET_EUR_MITTEL_COMPLETE_SERVICE_REQUIRED')
    text(source.get('source_position'), 'EXACT_ORIGINAL_SERVICE_POSITION_REQUIRED')
    text(source.get('price_date_or_year'), 'ORIGINAL_PRICE_DATE_LITERAL_REQUIRED')
    text(source.get('native_unit'), 'ORIGINAL_NATIVE_UNIT_REQUIRED')
    need(source.get('native_unit') == source.get('quantity_unit'), 'NO_NATIVE_QUANTITY_CONVERSION')
    need(type(source.get('operations')) is list and 'installation' in source['operations'],
         'EXACT_ORIGINAL_INSTALLATION_SERVICE_SCOPE_REQUIRED')
    references(source.get('source_refs'))
    for field in ('included_scopes', 'excluded_scopes', 'unknown_scopes'):
        need(type(source.get(field)) is list and all(type(v) is str and bool(v) for v in source[field]),
             'EXPLICIT_ORIGINAL_SERVICE_BOUNDARY_REQUIRED:' + field)
    need(bool(source['included_scopes']), 'COMPLETE_INSTALLED_SERVICE_INCLUSION_REQUIRED')
    quantity = request['quantity']
    need(type(quantity) is dict and set(quantity) == {'kind', 'value_lexeme', 'unit', 'source_refs'}
         and quantity['kind'] == 'native_reference_test_condition'
         and number(quantity['value_lexeme']) == 1 and quantity['unit'] == source['native_unit'],
         'EXACT_ONE_SAME_NATIVE_REFERENCE_QUANTITY_REQUIRED')
    references(quantity['source_refs'])
    literal = text(request['original_price_lexeme'])
    value_ref, mapping = request['original_price_value_ref'], request['lexical_conversion']
    need(type(value_ref) is dict and bool(value_ref) and type(mapping) is dict
         and mapping.get('source_value_ref') == value_ref and mapping.get('original_literal') == literal
         and mapping.get('canonical_lexeme') == source.get('price_lexeme'),
         'EXACT_ORIGINAL_PRICE_VALUE_REF_AND_EXPLICIT_MAPPING_REQUIRED')
    references(mapping.get('selection_refs'))
    if mapping.get('kind') == 'identity':
        need(literal == source['price_lexeme'], 'IDENTITY_PRICE_LITERAL_CHANGED')
    elif mapping.get('kind') == 'explicit_decimal_comma_to_dot':
        need(re.fullmatch(r'(0|[1-9][0-9]*),[0-9]+', literal) is not None
             and literal.replace(',', '.') == source['price_lexeme'],
             'ONLY_EXPLICIT_SINGLE_DECIMAL_COMMA_MAPPING_SUPPORTED')
    else:
        need(False, 'EXPLICIT_SOURCE_PRICE_MAPPING_NOT_SELECTED')
    need(type(expected.port_refs) is dict and set(expected.port_refs) == set(PORTS),
         'EXACT_FOUR_ORIGINAL_PRIVATE_PORT_SELECTIONS_REQUIRED')
    return source


def _bind_ports(core, expected):
    need(isinstance(core, OwnerCore), 'ORIGINAL_OWNERCORE_BORROWED_FUNCTIONS_REQUIRED')
    provenance, same_source = {}, None
    for key, symbol in PORTS.items():
        port = core.port(key)
        need(port.module == ECO_MODULE and port.symbol == symbol and port.source_ref == expected.port_refs[key]
             and all(port.source_ref.get(field) == value for field, value in ECO_PIN.items()),
             'EXACT_ORIGINAL_ECO_PRIVATE_PORT_REQUIRED:' + key)
        if same_source is None:
            same_source = port.source_ref
        need(port.source_ref == same_source, 'FOUR_PORTS_MUST_SHARE_EXACT_ORIGINAL_MODULE_SOURCE_REF')
        provenance[key] = copy.deepcopy(core.provenance(key))
    return provenance


def evaluate_native_service_reference(request, *, expected, core):
    """New non-temporal base amount. There is deliberately no year argument."""
    profile = _validate_input(request, expected)
    provenance = _bind_ports(core, expected)
    selected = core.invoke('eco.source', {request['profile_id']: copy.deepcopy(profile)}, request['profile_id'])
    quantity = core.invoke('eco.quantity', copy.deepcopy(request['quantity']), selected)
    price = core.invoke('eco.price_decimal', selected['price_lexeme'])
    need(quantity == 1, 'ORIGINAL_QUANTITY_MUST_REPLAY_ONE_NATIVE_REFERENCE')
    # NEW operation. Same original Fraction arithmetic rule as the _line base
    # amount, without its multiplier/event/_pv branches or price reconstruction.
    amount = quantity * price
    amount_lexeme = core.invoke('eco.amount_lexeme', amount)
    need(expected.expected_unit == 'EUR'
         and number(amount_lexeme) == number(expected.expected_value_lexeme),
         'INDEPENDENT_NATIVE_SERVICE_EXPECTED_AMOUNT_MISMATCH')
    return {'schema_version': RESULT_SCHEMA, 'operation_version': OPERATION, 'state': 'evaluated',
        'assessment_kind': request['assessment_kind'], 'mode_id': request['mode_id'],
        'input_sha256': expected.request_sha256, 'identity': copy.deepcopy(request['object_identity']),
        'profile_id': request['profile_id'], 'use_id': request['use_id'], 'source_class': request['source_class'],
        'native_reference_condition': copy.deepcopy(request['quantity']),
        'value_lexeme': amount_lexeme, 'unit': 'EUR', 'net_basis': 'net', 'amount_field': 'Mittel',
        'original_price_lexeme': request['original_price_lexeme'],
        'original_price_value_ref': copy.deepcopy(request['original_price_value_ref']),
        'lexical_conversion': copy.deepcopy(request['lexical_conversion']),
        'source_profile': copy.deepcopy(profile), 'source_refs': copy.deepcopy(request['source_refs']),
        'source_origin_refs': copy.deepcopy(request['source_origin_refs']),
        'original_bound_port_provenance': provenance,
        'arithmetic_route': 'new_quantity_times_original_decimal_Mittel_then_original_lexeme',
        'new_arithmetic_operation': True, 'original_line_called': False, 'direct_borrowed_port_invocations': 4,
        'project_actual_quantity': None, 'event_year': None, 'present_value': None, 'discount_rate': None,
        'replacement_schedule': None, 'lifecycle_total': None, 'complete_LCC': False,
        'qualification_ref': copy.deepcopy(expected.qualification_ref),
        'source_projection_ref': copy.deepcopy(expected.source_projection_ref),
        'independent_expected_compared': True, 'scientific_ready': False, 'qualification_created': False,
        'release_or_admission_created': False, 'Store_written': False,
        'original_loader_native_origin_and_current_Owner_qualification_required': True}
