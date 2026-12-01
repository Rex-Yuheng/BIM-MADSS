"""Prepare a saved single-point glazing quote condition at the owning area grain."""
from copy import deepcopy
import math
import re

from .canonical_env_evaluator import digest
from .canonical_preparation import GLAZING_QUOTE_AREA_BAND, need, number
from .numeric_comparison import compare_conversion_boundary
from .preparation_bindings import _choice, selection_target

KIND = 'glazing_quote_area_research'
SUBJECT = {'record_ref', 'use_id', 'source_profile_id', 'own_use_sha256', 'quote_sha256', 'net_glazing_unit_area'}


def normalize_glazing_quote_context(*, declaration, binding, source_data, read_value):
    need(type(declaration) is dict and set(declaration) == SUBJECT | {'schema_version', 'authorization_ref'}
         and declaration['schema_version'] == 'mas-glazing-quote-area-research-declaration/1.0',
         'GLAZING_QUOTE_POINT_DECLARATION_REQUIRED')
    profile = source_data['profile']
    cost = profile['complete_installed_service']
    uses = [row for row in source_data['Uses'] if row['use_id'] == declaration['use_id']]
    need(len(uses) == 1 and declaration['record_ref'] == binding['imported_record_ref']
         and declaration['use_id'] == binding['qualified_Use_ref']['use_id']
         and declaration['source_profile_id'] == binding['source_profile_id'] == profile['source_profile_id']
         and uses[0]['source_profile_id'] == binding['source_profile_id']
         and uses[0]['canonical_slot_id'] == binding['canonical_slot_id'] == 'window_glazing'
         and source_data['material_identity'] == binding['library_identity']
         and declaration['own_use_sha256'] == digest(uses[0]) and declaration['quote_sha256'] == digest(cost),
         'GLAZING_QUOTE_POINT_EXACT_OWN_USE_AND_QUOTE_REQUIRED')
    area = declaration['net_glazing_unit_area']
    need(type(area) is dict and set(area) == {'unit', 'value_lexeme'} and area['unit'] == 'm2'
         and type(area['value_lexeme']) is str and number(area['value_lexeme']) > 0
         and math.isfinite(float(number(area['value_lexeme'])))
         and GLAZING_QUOTE_AREA_BAND in cost and cost[GLAZING_QUOTE_AREA_BAND] in (None, {'minimum': None, 'maximum': None}),
         'GLAZING_QUOTE_POINT_REQUIRES_UNDECLARED_SOURCE_BAND_AND_POSITIVE_AREA')
    authorization = declaration['authorization_ref']
    need(type(authorization) is dict and set(authorization) == {'FileRef', 'json_pointer', 'canonical_value_sha256'}
         and authorization['json_pointer'] == '/applications/' + declaration['record_ref']['permanent_id'],
         'GLAZING_QUOTE_POINT_EXACT_AUTHORIZATION_REFERENCE_REQUIRED')
    application = read_value(authorization)
    file_ref = authorization['FileRef']
    authorization_doc = read_value({'FileRef': file_ref, 'json_pointer': '', 'canonical_value_sha256': file_ref['sha256']})
    decision = authorization_doc.get('human_decision')
    need(authorization_doc.get('schema_version') == 'col-glazing-quote-area-research-authorization/1.0'
         and type(decision) is dict and set(decision) == {'answer', 'questionItemId', 'reviewed_manifest_sha256'}
         and all(type(item) is str and item.strip() for item in decision.values())
         and re.fullmatch('[a-f0-9]{64}', decision['reviewed_manifest_sha256']),
         'GLAZING_QUOTE_POINT_CARRIED_RESEARCH_SCOPE_REQUIRED')
    expected = {key: declaration[key] for key in SUBJECT}
    expected.update(early_design_only=True, source_band_remains_undeclared=True, actual_project_adopted=False)
    need(application == expected and digest(application) == authorization['canonical_value_sha256'],
         'GLAZING_QUOTE_POINT_EXACT_AUTHORIZATION_REQUIRED')
    return {'kind': KIND, **{key: deepcopy(binding[key]) for key in ('imported_record_ref', 'qualified_Use_ref', 'library_identity')},
        'quote_sha256': declaration['quote_sha256'], 'net_glazing_unit_area': deepcopy(area),
        'source_refs': [deepcopy(authorization)], 'project_adopted': False,
        'source_claim_maturity': 'portable_provenance_requires_explicit_project_adoption',
        'conditions': f"{area['value_lexeme']} m² net per glazing unit, under the original quote and glazing specification.",
        'disclosure': 'Proposed exact-area early-design estimate. The source band is undeclared. Confirm and save this project choice to adopt it.'}


def match_area_operand(value, declared_area):
    return compare_conversion_boundary(number(value), number(declared_area['value_lexeme']), 'equals')


def match_area(native, declared_area):
    area = native.get('area') or {}
    amount = area.get('si', area)
    value = amount.get('lexeme', amount.get('value_lexeme'))
    if (area.get('status') != 'available' or native.get('quantity_scope') != 'window_glazing'
            or native.get('grain') not in ('window_glazing_assembly_declared_native_parameter',
                'window_glazing_single_pane_declared_native_parameter')
            or amount.get('unit') != 'm2' or value is None):
        return False
    return match_area_operand(value, declared_area)


def prepare_quote_selection(*, selections, scope, binding, native, thickness, profile):
    rows = [row for row in selections if type(row) is dict and (row.get('selection') or {}).get('kind') == KIND]
    if not rows:
        return None, [], []
    try:
        need(len(rows) == 1, 'DUPLICATE_PROJECT_PREPARATION_CHOICE')
        target = selection_target(scope, binding, native, thickness)
        choice, declaration = _choice(rows[0], target)
        need(choice.get('early_design_quote_condition_confirmed') is True and declaration['kind'] == KIND
             and declaration['quote_sha256'] == digest(profile['complete_installed_service'])
             and declaration['source_refs'] and declaration['project_adopted'] is False,
             'GLAZING_QUOTE_POINT_EXACT_SAVED_CONTEXT_REQUIRED')
        need(match_area(native, declaration['net_glazing_unit_area']), 'GLAZING_QUOTE_POINT_REQUIRES_EXACT_NET_AREA_PER_GLAZING_UNIT')
        ref = rows[0]['selection_ref']
        adopted = {**deepcopy(declaration),'project_selection_ref':deepcopy(ref)}
        return adopted, [], [{'kind':KIND, 'selection_ref':deepcopy(ref),
            'declaration_sha256':digest(declaration), 'target_sha256':digest(target)}]
    except (ValueError, KeyError, TypeError) as error:
        return None, ['PROJECT_PREPARATION_LOCAL_GAP:' + str(error)], []
