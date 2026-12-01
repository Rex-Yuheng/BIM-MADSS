"""Pure prepare/evaluate/read for an independently selected native reference.

Original Owner loader, current test qualification and immutable source custody
remain caller responsibilities. A Python type or matching hash authenticates
none of them. This module opens no files and creates no Owner, Store or session.
Real source classes and original Use quantity facts remain unchanged. Only the
assessment quantity is a reference test condition, never a project quantity.
"""
from dataclasses import dataclass
import copy
import re

from .borrowed import OwnerCore
from .contracts import digest, need, number, references, result_number, sha, text

SCHEMA = 'mas-isolated-native-reference-envelope/1.0'
ENV_MODULE = 'mas_installed_product.backend.selected_env_calculation'
ENV_SHA = 'b5ad6c575411c335ab370c4241ea772dc399987d0b38e4a79ce4918c1ffc2e59'
ECO_MODULE = 'mas.eco_cost_execution_r7.calculations'
ECO_SHA = 'e59b6841ae782ff940362e2746e66bf35d5edd7721ec4f14961ab529e89f8cdc'
MODULES = {'A1-A3', 'C2', 'C3', 'C4', 'D'}
ECO_YEAR_GAP = 'ORIGINAL_ECO_LINE_REQUIRES_EVENT_YEAR_REFERENCE_HAS_NONE'


@dataclass(frozen=True)
class ExpectedReferenceContext:
    """Independent accepted caller facts, never derived from request/result."""
    request_sha256: str
    qualification_ref: dict
    source_projection_ref: dict
    expected_values: dict
    port_refs: dict


def _quantity(value, unit):
    need(type(value) is dict and value.get('kind') == 'native_reference_test_condition'
         and number(value.get('value_lexeme')) == 1, 'ONE_DECLARED_NATIVE_REFERENCE_REQUIRED')
    need(value.get('unit') == unit, 'EXACT_NATIVE_REFERENCE_UNIT_REQUIRED')
    references(value.get('source_refs'))


def _port(core, expected, key, module, symbol):
    port = core.port(key)
    need(port.module == module and port.symbol == symbol
         and port.source_ref == expected.port_refs.get(key), 'EXACT_REFERENCE_KERNEL_PORT_REQUIRED:' + key)
    if key == 'env.indicator_impact':
        need(port.source_ref['bytes'] == 16917 and port.source_ref['sha256'] == ENV_SHA,
             'UNCHANGED_ORIGINAL_ENV_SCALAR_REQUIRED')
    else:
        need(port.source_ref['bytes'] == 20373 and port.source_ref['sha256'] == ECO_SHA,
             'UNCHANGED_ORIGINAL_ECO_PURE_MODULE_REQUIRED')
    return port


def _price_mapping(eco):
    """Validate an explicitly supplied lexical mapping; never select a field."""
    profile = eco['source_profile']
    original = text(eco.get('original_price_lexeme'))
    value_ref = eco.get('original_price_value_ref')
    mapping = eco.get('lexical_conversion')
    need(type(value_ref) is dict and bool(value_ref) and type(mapping) is dict,
         'ORIGINAL_PRICE_AND_ACCEPTED_LEXICAL_MAPPING_REQUIRED')
    need(mapping.get('original_literal') == original
         and mapping.get('canonical_lexeme') == profile.get('price_lexeme')
         and mapping.get('source_value_ref') == value_ref,
         'EXACT_LITERAL_VALUE_REF_AND_CANONICAL_MAPPING_REQUIRED')
    references(mapping.get('selection_refs'))
    canonical = profile.get('price_lexeme')
    number(canonical)
    if mapping.get('kind') == 'identity':
        need(original == canonical, 'IDENTITY_PRICE_LITERAL_CHANGED')
    elif mapping.get('kind') == 'explicit_decimal_comma_to_dot':
        need(re.fullmatch(r'(0|[1-9][0-9]*),[0-9]+', original) is not None
             and original.replace(',', '.') == canonical,
             'ONLY_EXPLICIT_SINGLE_DECIMAL_COMMA_MAPPING_SUPPORTED')
    else:
        need(False, 'UNSELECTED_PRICE_LEXICAL_MAPPING')
    return mapping


def _eco_reference(eco):
    need(type(eco) is dict and eco.get('state') in {'declared', 'missing'},
         'TYPED_ECO_REFERENCE_STATE_REQUIRED')
    if eco['state'] == 'missing':
        text(eco.get('reason'), 'EXPLICIT_MISSING_ECO_REASON_REQUIRED')
        return
    _quantity(eco['quantity'], 'm2')
    profile = eco['source_profile']
    need(type(profile) is dict and profile.get('quantity_unit') == profile.get('native_unit') == 'm2',
         'NO_ECO_NATIVE_UNIT_CONVERSION')
    need(eco.get('purpose') == 'initial_installed_service_native_reference'
         and eco.get('time_or_project_event') is None,
         'NO_PROJECT_LCC_OR_INVENTED_EVENT_YEAR')
    need(profile.get('source_amount_field') == 'Mittel' and profile.get('currency') == 'EUR'
         and profile.get('net_basis') == 'net', 'ORIGINAL_NET_MITTEL_SERVICE_TOTAL_REQUIRED')
    text(profile.get('source_position'), 'ORIGINAL_SERVICE_POSITION_REQUIRED')
    text(profile.get('price_date_or_year'), 'ORIGINAL_SOURCE_PRICE_DATE_REQUIRED')
    need(type(profile.get('operations')) is list and 'installation' in profile['operations'],
         'ORIGINAL_INSTALLATION_SERVICE_SCOPE_REQUIRED')
    for key in ('included_scopes', 'excluded_scopes', 'unknown_scopes'):
        need(type(profile.get(key)) is list and all(type(item) is str and bool(item) for item in profile[key]),
             'EXPLICIT_SOURCE_SERVICE_BOUNDARY_REQUIRED:' + key)
    need(bool(profile['included_scopes']), 'EXPLICIT_INSTALLED_SERVICE_INCLUSION_REQUIRED')
    references(profile.get('source_refs'))
    _price_mapping(eco)


def prepare_reference_test(request, *, expected):
    need(isinstance(expected, ExpectedReferenceContext), 'INDEPENDENT_EXPECTED_REFERENCE_CONTEXT_REQUIRED')
    references([expected.qualification_ref, expected.source_projection_ref])
    need(type(request) is dict and request.get('schema_version') == SCHEMA
         and digest(request) == expected.request_sha256, 'EXACT_INDEPENDENT_REFERENCE_INPUT_REQUIRED')
    need(request.get('mode_id') == 'material_mode' and request.get('project_actual_quantity') is None
         and request.get('assessment_kind') == 'source_native_reference_interface_test',
         'REFERENCE_IS_NOT_PROJECT_QUANTITY_OR_OTHER_MODE')
    identity = request.get('object_identity')
    need(type(identity) is dict and set(identity) == {'authority_namespace_id', 'permanent_object_id', 'option_version'},
         'EXACT_MATERIAL_IDENTITY_VERSION_REQUIRED')
    for value in identity.values():
        text(value)
    for key in ('source_class', 'profile_id', 'use_id'):
        text(request.get(key))
    references(request.get('source_refs'))
    references(request.get('source_origin_refs'))
    references(request.get('reviewed_scope_refs'))
    env = request['ENV']
    _quantity(env['quantity'], 'm3')
    need(number(env['reference_flow']['value_lexeme']) == 1
         and env['quantity']['unit'] == env['reference_flow']['unit'], 'NATIVE_FLOW_CONVERSION_NOT_SUPPORTED')
    references(env['reference_flow']['source_refs'])
    for key in ('dataset_id', 'dataset_version', 'method_id', 'method_version', 'indicator_id', 'indicator_unit'):
        text(env.get(key), 'EXACT_METHOD_INDICATOR_OR_DATASET_REQUIRED')
    need(type(env['stages']) is list and len(env['stages']) == len(MODULES)
         and {row['module'] for row in env['stages']} == MODULES,
         'EXACT_UNIQUE_DECLARED_AND_TYPED_MISSING_MODULE_SCOPE_REQUIRED')
    for row in env['stages']:
        need(row['module'] in MODULES, 'REFERENCE_MODULE_OUTSIDE_SELECTED_SCOPE')
        need(type(row.get('scenario_literal')) is str, 'PRESERVE_ORIGINAL_SCENARIO_LITERAL_REQUIRED')
        need(row['state'] in {'declared', 'not_declared', 'excluded', 'missing'}, 'TYPED_ORIGINAL_MODULE_STATE_REQUIRED')
        references(row['source_refs'])
        if row['state'] == 'declared':
            text(row.get('factor_lexeme'), 'ORIGINAL_FACTOR_LEXEME_REQUIRED')
            need(type(row.get('original_value_ref')) is dict and bool(row['original_value_ref']),
                 'ORIGINAL_FACTOR_VALUE_REF_REQUIRED')
            need(row.get('indicator_unit') == env['indicator_unit'], 'MODULE_INDICATOR_UNIT_MISMATCH')
        else:
            need(row.get('factor_lexeme') is None and row.get('original_value_ref') is None,
                 'UNDECLARED_OR_EXCLUDED_MODULE_CANNOT_SUPPLY_ZERO_OR_FACTOR')
            text(row.get('reason'), 'EXPLICIT_TYPED_MODULE_REASON_REQUIRED')
    _eco_reference(request['ECO'])
    return {'schema_version': SCHEMA, 'state': 'prepared', 'input': copy.deepcopy(request),
            'input_sha256': expected.request_sha256, 'qualification_ref': copy.deepcopy(expected.qualification_ref),
            'source_projection_ref': copy.deepcopy(expected.source_projection_ref)}


def evaluate_reference_test(prepared, *, expected, core):
    need(isinstance(core, OwnerCore), 'ORIGINAL_OWNER_BORROWED_PORTS_REQUIRED')
    need(prepared.get('state') == 'prepared', 'PREPARED_REFERENCE_REQUIRED')
    request = prepared['input']
    need(prepare_reference_test(request, expected=expected) == prepared, 'PREPARED_REFERENCE_CHANGED')
    env = request['ENV']
    lines, separate_d, unavailable = [], [], []
    calls = 0
    for row in env['stages']:
        if row['state'] != 'declared':
            unavailable.append({'domain': 'ENV', 'module': row['module'], 'state': row['state'], 'value': None,
                                'reason': row.get('reason'), 'source_refs': copy.deepcopy(row['source_refs'])})
            continue
        port = _port(core, expected, 'env.indicator_impact', ENV_MODULE, 'calculate_indicator_impact')
        value = core.invoke('env.indicator_impact', declared_unit_count='1',
                            factor_value=row['factor_lexeme'], indicator_unit=env['indicator_unit'])
        result_number(repr(value))
        calls += 1
        line = {'domain': 'ENV', 'module': row['module'], 'value_lexeme': repr(value), 'unit': env['indicator_unit'],
                'scenario_literal': row['scenario_literal'], 'original_value_ref': copy.deepcopy(row['original_value_ref']),
                'original_factor_lexeme': row['factor_lexeme'],
                'native_reference_condition': copy.deepcopy(env['quantity']),
                'reference_flow': copy.deepcopy(env['reference_flow']),
                'method_binding': {key: env[key] for key in ('dataset_id', 'dataset_version', 'method_id',
                    'method_version', 'indicator_id', 'indicator_unit')},
                'source_refs': copy.deepcopy(row['source_refs']),
                'kernel': core.provenance('env.indicator_impact')}
        (separate_d if row['module'] == 'D' else lines).append(line)
    eco = request['ECO']
    if eco['state'] == 'declared':
        provenance = {}
        for key, symbol in (('eco.source', '_source'), ('eco.quantity', '_quantity'), ('eco.line', '_line')):
            _port(core, expected, key, ECO_MODULE, symbol)
            provenance[key] = copy.deepcopy(core.provenance(key))
        # This exact original ABI requires an event year and computes the amount
        # before refusing None. Report the known gap without invoking any ECO
        # callback or performing its inapplicable price arithmetic.
        unavailable.append({'domain': 'ECO', 'state': 'unavailable', 'value': None,
            'reason': ECO_YEAR_GAP, 'purpose': eco['purpose'],
            'native_reference_condition': copy.deepcopy(eco['quantity']),
            'original_price_lexeme': eco['original_price_lexeme'],
            'original_price_value_ref': copy.deepcopy(eco['original_price_value_ref']),
            'lexical_conversion': copy.deepcopy(eco['lexical_conversion']),
            'source_profile': copy.deepcopy(eco['source_profile']),
            'original_unsupported_port_provenance': provenance['eco.line'],
            'original_bound_port_provenance': provenance, 'numeric_called': False})
    else:
        unavailable.append({'domain': 'ECO', 'state': 'missing', 'value': None, 'reason': eco['reason']})
    need(type(expected.expected_values) is dict, 'INDEPENDENT_EXPECTED_VALUES_REQUIRED')
    expected_keys = {('ENV:' + row['module']) for row in env['stages'] if row['state'] == 'declared'}
    if eco['state'] == 'declared':
        expected_keys.add('ECO:initial')
    values = {('ENV:' + row['module'] if row['domain'] == 'ENV' else 'ECO:initial'): row
              for row in lines + separate_d}
    need(set(expected.expected_values) == expected_keys, 'INDEPENDENT_EXPECTED_RESULT_COVERAGE_MISMATCH')
    for key, row in values.items():
        oracle = expected.expected_values[key]
        need(row['unit'] == oracle['unit']
             and result_number(row['value_lexeme']) == result_number(oracle['value_lexeme']),
             'INDEPENDENT_NATIVE_REFERENCE_VALUE_MISMATCH:' + key)
    uncompared = sorted(expected_keys - set(values))
    return {'schema_version': SCHEMA, 'state': 'evaluated', 'assessment_kind': request['assessment_kind'],
            'input_sha256': digest(request), 'identity': copy.deepcopy(request['object_identity']),
            'mode_id': request['mode_id'], 'profile_id': request['profile_id'], 'use_id': request['use_id'],
            'source_class': request['source_class'], 'source_refs': copy.deepcopy(request['source_refs']),
            'source_origin_refs': copy.deepcopy(request['source_origin_refs']),
            'qualification_ref': copy.deepcopy(expected.qualification_ref),
            'source_projection_ref': copy.deepcopy(expected.source_projection_ref),
            'lines': lines, 'module_D_separately': separate_d, 'unavailable': unavailable,
            'status': 'partial_reference_verified' if unavailable else 'selected_reference_verified',
            'project_actual_quantity': None, 'lifecycle_total': None, 'complete_LCC': False,
            'B4': {'value': None, 'state': 'not_evaluated_without_original_shared_schedule'},
            'original_port_invocations': calls, 'independent_expected_compared': not uncompared,
            'independent_expected_compared_keys': sorted(values),
            'independent_expected_unavailable_keys': uncompared,
            'scientific_ready': False, 'release_or_admission_created': False, 'Store_written': False,
            'original_loader_origin_and_test_qualification_required': True}


def read_reference_test(result, *, expected, expected_result_sha256):
    """Replay the whole result against an external owning expected-result hash.

    The caller supplies this hash from its original accepted return, not from
    result['input_sha256'], a result self-hash or a hash computed by this reader.
    The pure function cannot authenticate who issued that independent anchor.
    """
    need(isinstance(expected, ExpectedReferenceContext), 'INDEPENDENT_EXPECTED_REFERENCE_CONTEXT_REQUIRED')
    sha(expected_result_sha256, 'EXTERNAL_OWNING_EXPECTED_RESULT_SHA256_REQUIRED')
    need(type(result) is dict and digest(result) == expected_result_sha256,
         'COMPLETE_REFERENCE_RESULT_CHANGED')
    need(result.get('state') == 'evaluated' and result.get('input_sha256') == expected.request_sha256
         and result.get('project_actual_quantity') is None and result.get('Store_written') is False,
         'EXACT_EVALUATED_REFERENCE_RESULT_REQUIRED')
    need(result.get('qualification_ref') == expected.qualification_ref
         and result.get('source_projection_ref') == expected.source_projection_ref
         and result.get('scientific_ready') is False and result.get('release_or_admission_created') is False
         and result.get('lifecycle_total') is None and result.get('complete_LCC') is False,
         'ORIGINAL_REFERENCE_TEST_RESULT_BOUNDARY_CHANGED')
    return copy.deepcopy(result)
