"""Pure, bounded integrity verification for the formal static Material package.

ExpectedContext must come from independently accepted CURRENT authority, Source02,
registration, catalogue and revocation evidence. Never derive it from the package.
The caller separately proves exact COL physical-specification derivation acceptance.
The accepted nonrevocation pin locks the complete physical subject identity set;
nonrevoked status alone is not proof that COL accepted its technical derivation.
This module authenticates neither human review nor Git commit membership. SHA-1
blob checks prove byte identity only. The caller owns external Git closure, current
ledger discovery, clean producer source custody and authenticated MAS inbox intake.
A PASS is integrity_and_declared_bindings_only, as of the supplied accepted state;
it creates no release, scientific admission, clock, calculation or runtime permission.
No network, filesystem traversal, subprocess, mutable registry or callbacks are used.
"""
from __future__ import annotations

from dataclasses import dataclass
from decimal import (
    Clamped, Context, Decimal, DecimalException, Inexact, InvalidOperation,
    MAX_EMAX, MIN_EMIN, Overflow, ROUND_HALF_EVEN, Rounded, Underflow,
)
import hashlib
import json
import math
from pathlib import Path, PurePosixPath
from typing import Any, Mapping

from jsonschema import Draft202012Validator

from docs.framework.control_state.canonical import canonical_json_bytes, sha256_bytes

MAX_FILE_BYTES = 16 * 1024 * 1024
MAX_TOTAL_BYTES = 64 * 1024 * 1024
MAX_FILES = 4096
MAX_DEPTH = 64
SCHEMA_PATH = Path(__file__).with_name('formal_static_material_release_v1_0.schema.json')
SUBJECT_FIELDS = ('object_identity', 'canonical_slot_id', 'source_payload', 'physical_specification')
COMMON_FIELDS = ('mode_id', 'release_id', 'release_subject_id', 'release_subject_version')


class StaticReleaseError(ValueError):
    """Stable machine reason; untrusted content is never echoed in errors."""
    def __init__(self, code: str):
        self.code = code
        super().__init__('formal_static_material_release:' + code)


def require(condition: bool, code: str) -> None:
    if not condition:
        raise StaticReleaseError(code)


def _check_json_depth_before_parse(raw: bytes) -> None:
    # Bound parser nesting before json.loads allocates containers. Quoted brackets
    # and escaped quotes/backslashes are data, not structure; JSON syntax remains
    # the parser's responsibility. Root container depth is zero, as below.
    containers = []
    quoted = escaped = False
    for byte in raw:
        if quoted:
            if escaped:
                escaped = False
            elif byte == 92:
                escaped = True
            elif byte == 34:
                quoted = False
            continue
        if byte in (91, 123):
            require(len(containers) <= MAX_DEPTH, 'json_depth_bound')
            containers.append(byte)
        elif byte in (93, 125):
            require(bool(containers) and containers[-1] == (91 if byte == 93 else 123), 'json_invalid')
            containers.pop()
        elif byte not in (9, 10, 13, 32, 44, 58):
            require(len(containers) <= MAX_DEPTH, 'json_depth_bound')
            if byte == 34:
                quoted = True


def strict_json(raw: bytes) -> Any:
    require(type(raw) is bytes and 0 < len(raw) <= MAX_FILE_BYTES, 'json_bytes_bound')
    require(not raw.startswith(b'\xef\xbb\xbf'), 'json_bom')
    _check_json_depth_before_parse(raw)
    def pairs(items):
        result = {}
        for key, value in items:
            require(key not in result, 'json_duplicate_key')
            result[key] = value
        return result
    def nonfinite(_):
        raise StaticReleaseError('json_nonfinite')
    try:
        value = json.loads(raw.decode('utf-8'), object_pairs_hook=pairs, parse_constant=nonfinite,
                           parse_float=Decimal)
        stack = [(value, 0)]
        while stack:
            item, depth = stack.pop()
            require(depth <= MAX_DEPTH, 'json_depth_bound')
            if isinstance(item, (float, Decimal)):
                require(item.is_finite() if isinstance(item, Decimal) else math.isfinite(item), 'json_nonfinite')
            elif isinstance(item, dict):
                stack.extend((child, depth + 1) for child in item.values())
            elif isinstance(item, list):
                stack.extend((child, depth + 1) for child in item)
            elif isinstance(item, str):
                require(not any(0xD800 <= ord(c) <= 0xDFFF for c in item), 'json_unicode_scalar')
        return value
    except StaticReleaseError:
        raise
    except (UnicodeError, ValueError, RecursionError, ArithmeticError):
        raise StaticReleaseError('json_invalid') from None


def safe_path(value: Any) -> str:
    require(isinstance(value, str) and 0 < len(value) <= 512, 'path_invalid')
    require('\\' not in value and ':' not in value and '\x00' not in value, 'path_invalid')
    parsed = PurePosixPath(value)
    require(not parsed.is_absolute() and '..' not in parsed.parts and str(parsed) == value,
            'path_invalid')
    require(value != '.' and not any(c in value for c in '*?[]')
            and not any(part.casefold() in ('latest', 'component_mode') for part in parsed.parts), 'path_invalid')
    return value


def pin(path: str, raw: bytes) -> dict:
    return {'path': path, 'bytes': len(raw), 'sha256': sha256_bytes(raw)}


def canonical_subject_bytes(value: Any) -> bytes:
    """Replay the COL-prepared subject algorithm; no float rounding or normalization.

    Decimal tokens retain direct str(Decimal) spelling, including exponent and
    trailing zeros. This is a specific owner-declared format, not generic JCS.
    """
    def emit(item, depth=0):
        require(depth <= MAX_DEPTH, 'canonical_depth_bound')
        if item is None:
            return 'null'
        if type(item) is bool:
            return 'true' if item else 'false'
        if type(item) is int:
            return str(item)
        if type(item) is Decimal:
            require(item.is_finite(), 'canonical_nonfinite')
            return str(item)
        if type(item) is str:
            require(not any(0xD800 <= ord(c) <= 0xDFFF for c in item), 'json_unicode_scalar')
            return json.dumps(item, ensure_ascii=False)
        if type(item) is list:
            return '[' + ','.join(emit(child, depth + 1) for child in item) + ']'
        if type(item) is dict:
            require(all(type(key) is str for key in item), 'canonical_key_type')
            return '{' + ','.join(emit(key, depth + 1) + ':' + emit(item[key], depth + 1)
                                  for key in sorted(item)) + '}'
        raise StaticReleaseError('canonical_type')
    result = (emit(value) + '\n').encode('utf-8')
    require(len(result) <= MAX_FILE_BYTES, 'canonical_bytes_bound')
    return result


@dataclass(frozen=True)
class ExpectedContext:
    """Caller-provided accepted expectations, never a package self-attestation."""
    issuer: Mapping[str, Any]
    registration: Mapping[str, Any]
    nonrevocation: Mapping[str, Any]
    catalogue: Mapping[str, Any]
    source_payloads: tuple[Mapping[str, Any], ...]
    producer_commit: str
    custody_commit: str
    registry_id: str
    registry_sequence: int
    as_of_state_id: str


def _key(subject: Mapping[str, Any]) -> tuple:
    identity = subject['object_identity']
    return tuple(identity[k] for k in ('authority_namespace_id', 'permanent_object_id', 'option_version'))


def _subject(value: Mapping[str, Any]) -> dict:
    return {key: value[key] for key in SUBJECT_FIELDS}


def _refs(value: Any):
    if isinstance(value, dict):
        if {'path', 'bytes', 'sha256'} <= value.keys():
            yield {key: value[key] for key in ('path', 'bytes', 'sha256')}
        else:
            for child in value.values():
                yield from _refs(child)
    elif isinstance(value, list):
        for child in value:
            yield from _refs(child)


def _pointer(value: Any, pointer: str) -> Any:
    if pointer == '':
        return value
    for token in pointer[1:].split('/'):
        token = token.replace('~1', '/').replace('~0', '~')
        if isinstance(value, dict):
            require(token in value, 'physical_subject_pointer')
            value = value[token]
        elif isinstance(value, list):
            require(token.isascii() and token.isdecimal() and (token == '0' or not token.startswith('0')),
                    'physical_subject_pointer')
            index = int(token)
            require(index < len(value), 'physical_subject_pointer')
            value = value[index]
        else:
            raise StaticReleaseError('physical_subject_pointer')
    return value


def _decimal(value: Any) -> Decimal:
    require(type(value) in (str, int, Decimal), 'decimal_type')
    try:
        result = Decimal(value)
    except (InvalidOperation, ValueError):
        raise StaticReleaseError('decimal_lexical') from None
    require(result.is_finite(), 'decimal_nonfinite')
    return result


def _exact_decimal_product(left: Decimal, right: Decimal) -> Decimal:
    # The coefficient product needs at most the sum of input digit counts.
    # Do not inherit caller precision, exponent limits, rounding or traps.
    try:
        context = Context(
            prec=max(1, len(left.as_tuple().digits) + len(right.as_tuple().digits)),
            Emin=MIN_EMIN, Emax=MAX_EMAX, rounding=ROUND_HALF_EVEN, clamp=0,
            traps=[Clamped, Inexact, InvalidOperation, Overflow, Rounded, Underflow],
        )
        result = context.multiply(left, right)
    except (DecimalException, ValueError, OverflowError):
        raise StaticReleaseError('decimal_product_unrepresentable') from None
    require(result.is_finite(), 'decimal_product_unrepresentable')
    return result


def _validate_decimal_fidelity(payload: Mapping[str, Any]) -> None:
    environment = payload['environment']
    flow = environment['declared_reference_flow']
    require(_decimal(flow['value']) == _decimal(flow['value_lexical']), 'decimal_fidelity')
    observation = flow['native_observation']
    require(observation['amounts_observed_not_defaulted'] is True, 'native_amounts_unobserved')
    observed = _exact_decimal_product(_decimal(observation['exchange_amount_lexical']),
                                      _decimal(observation['flow_unit_amount_lexical']))
    require(observed == _decimal(flow['value']), 'native_denominator')
    for factor in environment['factors']:
        for field in ('original_value', 'normalized_value'):
            require(_decimal(factor[field]) == _decimal(factor[field + '_lexical']), 'decimal_fidelity')
        denominator = factor['original_denominator']
        require(_decimal(denominator['value']) == _decimal(denominator['value_lexical'])
                == _decimal(flow['value']), 'factor_denominator')
        require(denominator['unit'] == flow['unit'], 'factor_denominator_unit')
        require(_decimal(factor['original_value']) == _decimal(factor['normalized_value']), 'unscaled_value')
        require(factor['other_module_or_subindicator_addition'] is False, 'factor_addition')
    for field in ('Von_lexical', 'Bis_lexical', 'EP_lexical', 'Mittel_lexical'):
        _decimal(payload['locked_internal_input']['cost'][field])



LIMITED_NATIVE_JSON_PAYLOAD_VERSION = 'col-material-limited-native-json-observation/0.3-source-candidate'
LIMITED_NATIVE_JSON_MAPPING_PIN = (
    129810, 'ad88ae41af53a06d1f5be4797b5fafef1ea9d767104eef392c37b470c2e71994',
)


def _limited_source_subject(ref: Mapping[str, Any], inventory: Mapping[str, bytes]) -> Any:
    """Replay supplied exact JSON DATA; this never authenticates an owner."""
    require(type(ref) is dict and set(ref) == {'file', 'pointer'}, 'limited_subject_ref')
    file = ref['file']
    require(type(file) is dict and set(file) == {'path', 'bytes', 'sha256'}, 'limited_file_ref')
    path = safe_path(file['path'])
    require(type(file['bytes']) is int and file['bytes'] > 0, 'limited_file_bytes')
    require(path in inventory and type(inventory[path]) is bytes, 'limited_file_missing')
    require(pin(path, inventory[path]) == file, 'limited_file_pin')
    pointer = ref['pointer']
    require(type(pointer) is str and (pointer == '' or pointer.startswith('/')), 'limited_pointer')
    return _pointer(strict_json(inventory[path]), pointer)



EXPLICIT_NATIVE_FLOW_PAYLOAD_VERSION = 'col-material-limited-native-json-observation/0.4-source-candidate'
EXPLICIT_NATIVE_FLOW_CONNECTION_PIN = (
    31594, '8e7e1c91e0d07cf0a4106e323dfc5e4d3c7b03adfe345463e862573c053f52df')


def _validate_explicit_native_reference_flow(payload: Mapping[str, Any],
                                            inventory: Mapping[str, bytes],
                                            source: Mapping[str, Any],
                                            mapping_binding: Mapping[str, Any]) -> None:
    """Replay existing static source flow; never supply actual model quantity."""
    flow = payload['environment']['declared_reference_flow']
    require(type(flow) is dict and set(flow) == {
        'state', 'value', 'value_literal', 'quantity_unit', 'interpretation',
        'binding_ref', 'native_reference_scope_ref', 'value_ref', 'unit_ref',
        'explicit_state_refs', 'dataset_uuid_ref', 'dataset_version_ref',
        'quantity_use_ref', 'fullUse_ref'}, 'explicit_flow_closed_fields')
    connection_ref = flow['binding_ref']
    selected = _limited_source_subject(connection_ref, inventory)
    require((connection_ref['file']['bytes'], connection_ref['file']['sha256']) ==
            EXPLICIT_NATIVE_FLOW_CONNECTION_PIN, 'explicit_flow_connection_pin')
    connection = strict_json(inventory[safe_path(connection_ref['file']['path'])])
    require(connection['record_kind'] ==
            'COL_actual_inline_source_declared_reference_flow_and_parameter_connection/1.0',
            'explicit_flow_connection_family')
    require((connection['mapping']['bytes'], connection['mapping']['sha256']) ==
            (mapping_binding['file']['bytes'], mapping_binding['file']['sha256']),
            'explicit_flow_mapping_join')
    matches = [(index, row) for index, row in enumerate(connection['rows'])
               if row['object_identity'] == payload['object_identity']
               and row['canonical_slot_id'] == payload['canonical_slot_id']]
    require(len(matches) == 1, 'explicit_flow_business_scope')
    index, row = matches[0]
    require(connection_ref['pointer'] == '/rows/' + str(index) and selected == row,
            'explicit_flow_connection_pointer')
    require(row['dataset_identity'] == payload['environment']['source_identity'],
            'explicit_flow_dataset_identity')
    for field in ('native_reference_scope_ref', 'value_ref', 'unit_ref',
                  'explicit_state_refs', 'dataset_uuid_ref', 'dataset_version_ref',
                  'quantity_use_ref', 'fullUse_ref'):
        require(flow[field] == row[field], 'explicit_flow_original_refs')
    require(flow['quantity_use_ref'] == source['declared_reference_flow']['source_ref']
            and flow['fullUse_ref'] == source['declared_reference_flow']['fullUse_ref'],
            'explicit_flow_old_route_scope')
    require(flow['state'] == 'explicit_source_flow_serialized_not_qualified'
            and flow['interpretation'] ==
            'existing_inline_source_reference_only_not_actual_model_quantity',
            'explicit_flow_static_interpretation')
    require(type(flow['value_literal']) is str and flow['value_literal'] == row['value_literal'],
            'explicit_flow_source_literal')
    full_use = _limited_source_subject(flow['fullUse_ref'], inventory)
    route = _limited_source_subject(flow['quantity_use_ref'], inventory)
    native = _limited_source_subject(flow['native_reference_scope_ref'], inventory)
    require(type(full_use) is dict and type(route) is dict and type(native) is dict,
            'explicit_flow_scope_objects')
    require(full_use['object_identity'] == payload['object_identity']
            and full_use['canonical_slot_id'] == payload['canonical_slot_id']
            and full_use['quantity_use'] == route, 'explicit_flow_full_use_identity_route')
    # Native scope and route are separate exact subjects, never interchangeable.
    for ref in ([flow['native_reference_scope_ref'], flow['value_ref'], flow['unit_ref'],
                 flow['dataset_uuid_ref'], flow['dataset_version_ref'], flow['quantity_use_ref']]
                + flow['explicit_state_refs']):
        require(ref['file'] == flow['fullUse_ref']['file']
                and ref['pointer'].startswith(flow['fullUse_ref']['pointer'] + '/'),
                'explicit_flow_full_use_pointer_scope')
    for ref in [flow['value_ref'], flow['unit_ref']] + flow['explicit_state_refs']:
        require(ref['pointer'].startswith(flow['native_reference_scope_ref']['pointer'] + '/'),
                'explicit_flow_native_pointer_scope')
    value = _limited_source_subject(flow['value_ref'], inventory)
    unit = _limited_source_subject(flow['unit_ref'], inventory)
    require(_decimal(value) > 0 and _decimal(value) == _decimal(row['value'])
            == _decimal(flow['value']) == _decimal(flow['value_literal']),
            'explicit_flow_native_value')
    require(type(unit) is str and unit == row['quantity_unit'] == flow['quantity_unit'],
            'explicit_flow_native_unit')
    require(type(flow['explicit_state_refs']) is list,
            'explicit_flow_state_ref_list')
    for ref in flow['explicit_state_refs']:
        require(_limited_source_subject(ref, inventory) == 'known',
                'explicit_flow_native_state_unknown')
    require(_limited_source_subject(flow['dataset_uuid_ref'], inventory) ==
            row['dataset_identity']['record_id']
            and _limited_source_subject(flow['dataset_version_ref'], inventory) ==
            row['dataset_identity']['version'], 'explicit_flow_native_dataset')


def _validate_limited_native_json_observation_explicit_flow_0_4(payload: Mapping[str, Any],
                                             inventory: Mapping[str, bytes]) -> None:
    """Check explicit native static flow refs only; no model quantity or impact."""
    environment = payload['environment']
    indicator = environment['native_total_indicator']
    binding = indicator['literal_binding_ref']
    require((binding['file']['bytes'], binding['file']['sha256']) ==
            LIMITED_NATIVE_JSON_MAPPING_PIN, 'limited_exact_mapping')
    _limited_source_subject(binding, inventory)
    mapping = strict_json(inventory[safe_path(binding['file']['path'])])
    require(mapping['record_kind'] ==
            'current_seven_formal_source_payload_field_mapping_candidate/1.0',
            'limited_mapping_family')
    matching = [row for row in mapping['rows']
                if row['object_identity'] == payload['object_identity']
                and row['canonical_slot_id'] == payload['canonical_slot_id']]
    require(len(matching) == 1, 'limited_exact_source_scope')
    row = matching[0]
    row_index = next(index for index, candidate in enumerate(mapping['rows'])
                     if candidate is row)
    root = '/rows/' + str(row_index) + '/eight_ENV_branch_mapping'
    def bound_ref(pointer):
        return {'file': binding['file'], 'pointer': root + pointer}
    require(binding == bound_ref('/native_total_indicator'), 'limited_indicator_binding')
    source = row['eight_ENV_branch_mapping']
    require(environment['source_identity'] == source['source_identity']['value'],
            'limited_dataset_identity')
    observed_indicator = source['native_total_indicator']
    for field in ('name_source', 'project_alias', 'unit', 'source_method_label',
                  'formal_indicator_id', 'formal_indicator_id_state'):
        require(indicator[field] == observed_indicator[field], 'limited_indicator_literal')
    require(indicator['formal_indicator_id'] is None
            and indicator['formal_indicator_id_state'] == 'not_bound_in_reviewed_scope',
            'limited_formal_indicator_state')
    for field in ('method_uuid', 'method_resource_version', 'original_href'):
        missing = indicator[field]
        require(field in observed_indicator['not_proven_fields']
                and missing['value'] is None
                and missing['state'] == 'not_bound_in_reviewed_scope'
                and type(missing['reason']) is str and bool(missing['reason'])
                and missing['binding_ref'] == binding, 'limited_missing_metadata')
    evidence = environment['native_evidence']
    available = source['native_evidence']['available']
    require(evidence['evidence_kind'] == 'json_source_observation'
            and evidence['observation_format'] == available['format']
            and evidence['observation_ref'] ==
            {'file': available['file'], 'pointer': available['pointer']},
            'limited_JSON_observation_binding')
    native_value = _limited_source_subject(evidence['observation_ref'], inventory)
    factors = environment['factors']
    require(len(factors) == 1, 'limited_combined_channel_count')
    factor = factors[0]
    factor_source = source['factors']
    require(factor['module'] == factor_source['module'] == 'A1-A3'
            and factor['source_label'] == observed_indicator['name_source']
            and factor['project_alias'] == observed_indicator['project_alias']
            and factor['value_literal'] == factor_source['value_literal']
            and factor['unit_source_native'] == factor_source['unit'] == indicator['unit']
            and factor['other_module_or_subindicator_addition'] is False,
            'limited_factor_literal_unit_scope')
    require(factor['literal_binding_ref'] == bound_ref('/factors')
            and factor['source_ref'] == evidence['observation_ref'],
            'limited_factor_source_binding')
    # Numeric equality of already represented source facts is not new lexical
    # precision proof, normalization, declared-count computation or an impact.
    require(_decimal(native_value) == _decimal(factor['value_literal']),
            'limited_source_factor_value')
    flow = environment['declared_reference_flow']
    require(factor['quantity_unit_ref'] == flow['quantity_use_ref'],
            'explicit_flow_factor_route_binding')
    _validate_explicit_native_reference_flow(payload, inventory, source, binding)
    compliance = environment['native_source_compliance']
    require(compliance['source_method_label'] ==
            source['native_source_compliance']['source_label']
            and compliance['source_ref'] == bound_ref('/native_source_compliance')
            and compliance['method_equivalence'] == 'not_established_by_source_observation'
            and compliance['additional_compliance_claim'] is False,
            'limited_compliance_scope')
    field_mapping = environment['field_mapping_fact']
    require(field_mapping['mapping_ref'] == bound_ref('/field_mapping_fact')
            and field_mapping['source_native_fields_and_claims'] ==
            source['field_mapping_fact']['original_fields_and_claims']
            and field_mapping['cross_method_aggregation_or_comparison_created'] is False
            and field_mapping['qualification_created'] is False,
            'limited_source_claim_scope')
    require(environment['fact_ref'] == evidence['observation_ref'], 'limited_fact_binding')
    for field in ('Von_lexical', 'Bis_lexical', 'EP_lexical', 'Mittel_lexical'):
        _decimal(payload['locked_internal_input']['cost'][field])


def _validate_limited_native_json_observation(payload: Mapping[str, Any],
                                             inventory: Mapping[str, bytes]) -> None:
    """Check limited static literals/refs only; no flow default or numeric impact."""
    environment = payload['environment']
    indicator = environment['native_total_indicator']
    binding = indicator['literal_binding_ref']
    require((binding['file']['bytes'], binding['file']['sha256']) ==
            LIMITED_NATIVE_JSON_MAPPING_PIN, 'limited_exact_mapping')
    _limited_source_subject(binding, inventory)
    mapping = strict_json(inventory[safe_path(binding['file']['path'])])
    require(mapping['record_kind'] ==
            'current_seven_formal_source_payload_field_mapping_candidate/1.0',
            'limited_mapping_family')
    matching = [row for row in mapping['rows']
                if row['object_identity'] == payload['object_identity']
                and row['canonical_slot_id'] == payload['canonical_slot_id']]
    require(len(matching) == 1, 'limited_exact_source_scope')
    row = matching[0]
    row_index = next(index for index, candidate in enumerate(mapping['rows'])
                     if candidate is row)
    root = '/rows/' + str(row_index) + '/eight_ENV_branch_mapping'
    def bound_ref(pointer):
        return {'file': binding['file'], 'pointer': root + pointer}
    require(binding == bound_ref('/native_total_indicator'), 'limited_indicator_binding')
    source = row['eight_ENV_branch_mapping']
    require(environment['source_identity'] == source['source_identity']['value'],
            'limited_dataset_identity')
    observed_indicator = source['native_total_indicator']
    for field in ('name_source', 'project_alias', 'unit', 'source_method_label',
                  'formal_indicator_id', 'formal_indicator_id_state'):
        require(indicator[field] == observed_indicator[field], 'limited_indicator_literal')
    require(indicator['formal_indicator_id'] is None
            and indicator['formal_indicator_id_state'] == 'not_bound_in_reviewed_scope',
            'limited_formal_indicator_state')
    for field in ('method_uuid', 'method_resource_version', 'original_href'):
        missing = indicator[field]
        require(field in observed_indicator['not_proven_fields']
                and missing['value'] is None
                and missing['state'] == 'not_bound_in_reviewed_scope'
                and type(missing['reason']) is str and bool(missing['reason'])
                and missing['binding_ref'] == binding, 'limited_missing_metadata')
    evidence = environment['native_evidence']
    available = source['native_evidence']['available']
    require(evidence['evidence_kind'] == 'json_source_observation'
            and evidence['observation_format'] == available['format']
            and evidence['observation_ref'] ==
            {'file': available['file'], 'pointer': available['pointer']},
            'limited_JSON_observation_binding')
    native_value = _limited_source_subject(evidence['observation_ref'], inventory)
    factors = environment['factors']
    require(len(factors) == 1, 'limited_combined_channel_count')
    factor = factors[0]
    factor_source = source['factors']
    require(factor['module'] == factor_source['module'] == 'A1-A3'
            and factor['source_label'] == observed_indicator['name_source']
            and factor['project_alias'] == observed_indicator['project_alias']
            and factor['value_literal'] == factor_source['value_literal']
            and factor['unit_source_native'] == factor_source['unit'] == indicator['unit']
            and factor['other_module_or_subindicator_addition'] is False,
            'limited_factor_literal_unit_scope')
    require(factor['literal_binding_ref'] == bound_ref('/factors')
            and factor['source_ref'] == evidence['observation_ref'],
            'limited_factor_source_binding')
    # Numeric equality of already represented source facts is not new lexical
    # precision proof, normalization, declared-count computation or an impact.
    require(_decimal(native_value) == _decimal(factor['value_literal']),
            'limited_source_factor_value')
    flow = environment['declared_reference_flow']
    require(flow['source_ref'] == source['declared_reference_flow']['source_ref']
            and factor['quantity_unit_ref'] == flow['source_ref'],
            'limited_quantity_source_binding')
    quantity_source = _limited_source_subject(flow['source_ref'], inventory)
    require(type(quantity_source) is dict, 'limited_quantity_scope_object')
    # Current exact mapping supplies a quantity-use/reference route, not a new
    # serialized flow/unit. Static facts may pass with this honest missing state.
    # A future positive Source flow needs its own actual owner binding implementation.
    require(flow['state'] == 'exact_source_reference_available_not_serialized'
            and flow['value'] is None and flow['quantity_unit'] is None,
            'limited_serialized_positive_flow_not_supported')
    compliance = environment['native_source_compliance']
    require(compliance['source_method_label'] ==
            source['native_source_compliance']['source_label']
            and compliance['source_ref'] == bound_ref('/native_source_compliance')
            and compliance['method_equivalence'] == 'not_established_by_source_observation'
            and compliance['additional_compliance_claim'] is False,
            'limited_compliance_scope')
    field_mapping = environment['field_mapping_fact']
    require(field_mapping['mapping_ref'] == bound_ref('/field_mapping_fact')
            and field_mapping['source_native_fields_and_claims'] ==
            source['field_mapping_fact']['original_fields_and_claims']
            and field_mapping['cross_method_aggregation_or_comparison_created'] is False
            and field_mapping['qualification_created'] is False,
            'limited_source_claim_scope')
    require(environment['fact_ref'] == evidence['observation_ref'], 'limited_fact_binding')
    for field in ('Von_lexical', 'Bis_lexical', 'EP_lexical', 'Mittel_lexical'):
        _decimal(payload['locked_internal_input']['cost'][field])


def verify_package(files: Mapping[str, bytes], *, envelope_path: str, registration_path: str,
                   expected: ExpectedContext, external_evidence: Mapping[str, bytes]) -> dict:
    """Verify an explicit byte inventory; never obtain expectations from this inventory.

    All bundle paths must be declared in manifest/registration closure. External
    evidence contains registration, accepted owner binding, catalogue and review evidence.
    Source payload external dossier links are preserved opaque and never traversed.
    """
    try:
        return _verify(files, envelope_path, registration_path, expected, external_evidence)
    except StaticReleaseError:
        raise
    except OSError:
        raise StaticReleaseError('verifier_source_unavailable') from None
    except (KeyError, TypeError, ValueError, IndexError, RecursionError, ArithmeticError):
        raise StaticReleaseError('malformed_package') from None


def _verify(files, envelope_path, registration_path, expected, external_evidence):
    require(isinstance(expected, ExpectedContext), 'expected_context_required')
    require(isinstance(files, Mapping) and isinstance(external_evidence, Mapping), 'inventory_invalid')
    require(not (set(files) & set(external_evidence)), 'inventory_overlap')
    inventory = {**external_evidence, **files}
    require(1 <= len(inventory) <= MAX_FILES, 'inventory_count_bound')
    total = 0
    names = set()
    for path, raw in inventory.items():
        safe_path(path)
        require(path.casefold() not in names, 'path_case_collision')
        names.add(path.casefold())
        require(type(raw) is bytes and 0 < len(raw) <= MAX_FILE_BYTES, 'file_bytes_bound')
        total += len(raw)
    require(total <= MAX_TOTAL_BYTES, 'package_bytes_bound')
    schema = strict_json(SCHEMA_PATH.read_bytes())
    Draft202012Validator.check_schema(schema)
    def validate(role, value):
        require(role in schema['$defs'], 'unknown_role')
        validator = Draft202012Validator({'$ref': '#/$defs/' + role, '$defs': schema['$defs']})
        require(next(validator.iter_errors(value), None) is None, 'schema_' + role)
    def check_pin(ref):
        require(isinstance(ref, Mapping) and set(ref) == {'path', 'bytes', 'sha256'}, 'pin_shape')
        path = safe_path(ref['path'])
        require(type(ref['bytes']) is int and ref['bytes'] > 0, 'pin_byte_count')
        require(path in inventory, 'pin_missing')
        require(pin(path, inventory[path]) == dict(ref), 'pin_mismatch')
        return path
    def document(ref, role):
        path = check_pin(ref)
        value = strict_json(inventory[path])
        validate(role, value)
        return value
    validate('issuer', dict(expected.issuer))
    require(expected.issuer['owner_binding']['path'] in external_evidence
            and expected.catalogue['path'] in external_evidence
            and registration_path in external_evidence, 'external_authority_boundary')
    check_pin(expected.issuer['owner_binding'])
    check_pin(expected.catalogue)
    check_pin(expected.registration)
    check_pin(expected.nonrevocation)
    require(expected.registration['path'] == registration_path, 'registration_path')
    require(type(expected.registry_sequence) is int and expected.registry_sequence > 0, 'registry_sequence')
    require(isinstance(expected.as_of_state_id, str) and expected.as_of_state_id.startswith('state-sha256:')
            and len(expected.as_of_state_id) == 77
            and all(c in '0123456789abcdef' for c in expected.as_of_state_id[13:]), 'as_of_state')
    for oid in (expected.producer_commit, expected.custody_commit):
        require(isinstance(oid, str) and len(oid) == 40 and all(c in '0123456789abcdef' for c in oid),
                'expected_commit')
    require(expected.producer_commit != expected.custody_commit, 'source_custody_commit_cycle')
    require(1 <= len(expected.source_payloads) <= 256, 'source_count')
    for ref in expected.source_payloads:
        check_pin(ref)
    catalogue = strict_json(inventory[expected.catalogue['path']])
    slots = catalogue['ordered_material_slots']
    canonical_slots = {item['slot_id'] for item in slots}
    require(catalogue['mode_id'] == 'material_mode' and type(catalogue['material_slot_count']) is int
            and catalogue['material_slot_count'] == len(slots) == len(canonical_slots) == 20, 'catalogue_20')
    require(canonical_slots == set(schema['$defs']['slot_id']['enum']), 'catalogue_slot_set')
    registration = document(expected.registration, 'registration')
    require(registration['issuer'] == dict(expected.issuer), 'registration_issuer')
    require(registration['custody_commit'] == expected.custody_commit, 'custody_commit')
    require(registration['registry_id'] == expected.registry_id
            and registration['registry_sequence'] == expected.registry_sequence, 'registry_state')
    require(registration['nonrevocation'] == dict(expected.nonrevocation), 'nonrevocation_expectation')
    require(registration['release_envelope']['path'] == envelope_path, 'envelope_path')
    envelope = document(registration['release_envelope'], 'release_envelope')
    manifest = document(envelope['source_manifest'], 'release_manifest')
    require(manifest['issuer'] == dict(expected.issuer), 'manifest_issuer')
    require(manifest['nonrevocation'] == dict(expected.nonrevocation), 'nonrevocation_expectation')
    require(envelope['source_manifest_schema_version'] == manifest['schema_version'], 'manifest_version')
    require(envelope['source_index'] == manifest['member_index'], 'index_binding')
    descriptions = manifest['artifacts']
    artifact_roles = {}
    documents = {}
    for entry in descriptions:
        path = check_pin({k: entry[k] for k in ('path', 'bytes', 'sha256')})
        require(path not in artifact_roles, 'duplicate_artifact')
        role = entry['file_role']
        artifact_roles[path] = role
        obj = strict_json(inventory[path])
        if role != 'physical_subject':
            validate(role, obj)
        documents[path] = obj
    manifest_path = envelope['source_manifest']['path']
    require(set(files) == set(artifact_roles) | {manifest_path, envelope_path}
            and not set(artifact_roles) & {manifest_path, envelope_path, registration_path}
            and len({manifest_path, envelope_path, registration_path}) == 3, 'package_closed_world')
    documents.update({manifest_path: manifest, envelope_path: envelope, registration_path: registration})
    artifact_roles.update({manifest_path: 'release_manifest', envelope_path: 'release_envelope', registration_path: 'registration'})
    custody_paths = set()
    for ref in registration['artifacts']:
        path = check_pin({k: ref[k] for k in ('path', 'bytes', 'sha256')})
        require(path not in custody_paths, 'duplicate_custody_artifact')
        custody_paths.add(path)
        blob = hashlib.sha1(b'blob ' + str(len(inventory[path])).encode('ascii') + b'\x00' + inventory[path]).hexdigest()
        require(blob == ref['git_blob'], 'git_blob_mismatch')
    require(custody_paths == set(files), 'custody_closed_world')
    edges = {}
    for path, obj in documents.items():
        role = artifact_roles[path]
        if role in ('source_payload', 'physical_subject'):
            edges[path] = []
            continue
        require(all(obj[field] == envelope[field] for field in COMMON_FIELDS), 'release_subject_join')
        if 'producer_commit' in obj:
            require(obj['producer_commit'] == expected.producer_commit, 'producer_commit')
        if 'issuer' in obj:
            require(obj['issuer'] == dict(expected.issuer), 'review_issuer')
        refs = list(_refs(obj))
        edges[path] = [check_pin(ref) for ref in refs if ref['path'] in documents]
        for ref in refs:
            check_pin(ref)
    allowed_dependencies = {
        'format_interface': {'source_payload', 'physical_subject'},
        'owner_review': {'format_interface', 'source_payload', 'physical_subject', 'owner_review'},
        'nonrevocation': {'format_interface', 'source_payload', 'physical_subject'},
        'member': {'format_interface', 'source_payload', 'physical_subject', 'owner_review'},
        'member_index': {'format_interface', 'member', 'source_payload', 'physical_subject'},
        'scientific_projection': {'format_interface', 'source_payload', 'physical_subject'},
        'release_manifest': set(artifact_roles.values()) - {'release_manifest', 'release_envelope', 'registration'},
        'release_envelope': {'release_manifest', 'member_index'},
        'registration': set(artifact_roles.values()) - {'registration'},
    }
    for path, children in edges.items():
        role = artifact_roles[path]
        for child in children:
            child_role = artifact_roles[child]
            require(child_role in allowed_dependencies.get(role, set()), 'forbidden_dependency')
            if role == child_role == 'owner_review':
                require(documents[path]['review_kind'] == 'H2'
                        and documents[child]['review_kind'] == 'H1', 'review_dependency')
    visiting, visited = set(), set()
    def visit(path):
        require(path not in visiting, 'hash_cycle')
        if path in visited:
            return
        visiting.add(path)
        for child in edges.get(path, []):
            visit(child)
        visiting.remove(path)
        visited.add(path)
    for path in documents:
        visit(path)
    def referenced(ref, role):
        path = check_pin(ref)
        require(artifact_roles.get(path) == role, 'reference_role')
        return documents[path]
    spec = referenced(manifest['specification_ref'], 'format_interface')
    index = referenced(manifest['member_index'], 'member_index')
    projection = referenced(manifest['scientific_projection'], 'scientific_projection')
    nonrevocation = referenced(manifest['nonrevocation'], 'nonrevocation')
    require(spec['canonical_catalogue'] == dict(expected.catalogue), 'catalogue_binding')
    require(nonrevocation['registry_id'] == expected.registry_id
            and nonrevocation['registry_sequence'] == expected.registry_sequence, 'nonrevocation_state')
    for role in ('format_interface', 'member_index', 'scientific_projection', 'nonrevocation'):
        require(list(artifact_roles.values()).count(role) == 1, 'singleton_role')
    subjects = {}
    for item in spec['subjects']:
        key = _key(item)
        require(key not in subjects, 'duplicate_object_identity')
        subjects[key] = _subject(item)
        require(item['canonical_slot_id'] in canonical_slots, 'noncanonical_slot')
        payload = referenced(item['source_payload'], 'source_payload')
        require(payload['object_identity'] == item['object_identity']
                and payload['canonical_slot_id'] == item['canonical_slot_id'], 'source_identity_join')
        require(payload['external_dossier_policy']['qualification_created'] is False, 'source_flag_flip')
        if payload['schema_version'] == EXPLICIT_NATIVE_FLOW_PAYLOAD_VERSION:
            _validate_limited_native_json_observation_explicit_flow_0_4(payload, inventory)
        elif payload['schema_version'] == LIMITED_NATIVE_JSON_PAYLOAD_VERSION:
            _validate_limited_native_json_observation(payload, inventory)
        else:
            _validate_decimal_fidelity(payload)
        physical = item['physical_specification']
        raw_physical = referenced(physical['physical_subject'], 'physical_subject')
        subject_value = _pointer(raw_physical, physical['subject_pointer'])
        require(sha256_bytes(canonical_subject_bytes(subject_value)) == physical['physical_subject_sha256'],
                'physical_subject_hash')
        require(physical['specification_id'] == 'col-physical-spec-sha256:' + physical['physical_subject_sha256'],
                'physical_specification_id')
    expected_sources = {canonical_json_bytes(dict(ref)) for ref in expected.source_payloads}
    source_refs = {canonical_json_bytes(item['source_payload']) for item in subjects.values()}
    require(len(expected_sources) == len(expected.source_payloads) == len(subjects)
            and source_refs == expected_sources, 'source_origin_binding')
    covered = {item['canonical_slot_id'] for item in subjects.values()}
    for obj in (spec, manifest, index):
        require(obj['member_count'] == len(subjects)
                and set(obj['covered_canonical_slot_ids']) == covered, 'declared_cardinality')
    for obj in (spec, manifest):
        require(obj['covered_slot_count'] == len(covered), 'covered_slot_count')
    require(spec['case_profile'] == manifest['case_profile']
            and spec['database_version'] == manifest['database_version'], 'spec_manifest_join')
    require(envelope['member_count'] == len(subjects), 'envelope_count')
    for path, obj in documents.items():
        if 'specification_ref' in obj:
            require(obj['specification_ref'] == manifest['specification_ref'], 'specification_binding')
    def subject_set(items):
        result = {}
        for item in items:
            key = _key(item)
            require(key in subjects and _subject(item) == subjects[key], 'subject_join')
            require(key not in result, 'duplicate_subject')
            result[key] = _subject(item)
        return result
    require(subject_set(nonrevocation['subjects']) == subjects, 'nonrevocation_subject_set')
    require(subject_set(projection['records']) == subjects, 'projection_subject_set')
    for record in projection['records']:
        source = referenced(record['source_payload'], 'source_payload')
        require(record['scientific_subject_sha256'] == sha256_bytes(canonical_subject_bytes(source['environment'])),
                'scientific_subject_hash')
    require(subject_set(index['members']) == subjects, 'index_subject_set')
    seen_records, seen_members, used_reviews = set(), set(), set()
    review_coverage = {'H1': set(), 'H2': set()}
    for entry in index['members']:
        require(entry['record_id'] == entry['object_identity']['permanent_object_id'], 'record_id_identity')
        record_key = _key(entry)
        require(record_key not in seen_records, 'duplicate_record_id')
        seen_records.add(record_key)
        member = referenced(entry['member'], 'member')
        require(entry['member']['path'] not in seen_members, 'duplicate_member')
        seen_members.add(entry['member']['path'])
        require(_subject(member) == _subject(entry), 'member_subject_join')
        for kind in ('H1', 'H2'):
            ref = member['review_refs'][kind]
            review = referenced(ref, 'owner_review')
            require(review['review_kind'] == kind, 'review_kind')
            reviewed_subjects = subject_set(review['subjects'])
            require(record_key in reviewed_subjects, 'review_coverage')
            review_coverage[kind].update(reviewed_subjects)
            used_reviews.add(ref['path'])
    require(all(covered_subjects == set(subjects) for covered_subjects in review_coverage.values()),
            'review_coverage')
    require(seen_members == {p for p, r in artifact_roles.items() if r == 'member'}, 'member_closed_world')
    # A member-referenced H2 may use an earlier H1 as evidence without a direct
    # member reference to that H1. Only follow the already role/cycle-checked DAG;
    # every newly reachable review must still contain exact declared subjects.
    pending_reviews = list(used_reviews)
    while pending_reviews:
        review_path = pending_reviews.pop()
        for child in edges[review_path]:
            if artifact_roles[child] != 'owner_review' or child in used_reviews:
                continue
            subject_set(documents[child]['subjects'])
            used_reviews.add(child)
            pending_reviews.append(child)
    require(used_reviews == {p for p, r in artifact_roles.items() if r == 'owner_review'}, 'review_closed_world')
    require({item['source_payload']['path'] for item in subjects.values()} ==
            {p for p, r in artifact_roles.items() if r == 'source_payload'}, 'source_closed_world')
    require({item['physical_specification']['physical_subject']['path'] for item in subjects.values()} ==
            {p for p, r in artifact_roles.items() if r == 'physical_subject'}, 'physical_closed_world')
    descriptors = sorted(({'path': row['member']['path'], 'sha256': row['member']['sha256']}
                          for row in index['members']), key=lambda row: row['path'])
    member_set = sha256_bytes(canonical_json_bytes(descriptors) + b'\n')
    require(all(obj['member_set_sha256'] == member_set for obj in (index, manifest, envelope)), 'member_set_hash')
    return {'status': 'PASS', 'verification_scope': 'integrity_and_declared_bindings_only',
            'as_of_state_id': expected.as_of_state_id, 'registry_id': expected.registry_id,
            'registry_sequence': expected.registry_sequence, 'member_count': len(subjects),
            'covered_slot_count': len(covered), 'canonical_slot_count': 20,
            'human_review_authenticated_by_this_verifier': False, 'git_commit_membership_proven': False,
            'formal_release_issued_by_this_verifier': False, 'static_permission_created': False,
            'scientific_origin_admission_created': False, 'calculation_consumption_allowed': False,
            'runtime_source_dossier_dereference_allowed': False}

