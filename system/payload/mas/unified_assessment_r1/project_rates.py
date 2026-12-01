"""Explicit user economic assumptions; immutable historical profiles stay unchanged."""
from copy import deepcopy
from decimal import Decimal
import re

from .canonical_env_evaluator import digest
from .canonical_preparation import need

RATES = 'mas-project-economic-rates/1.0'
RATE_PATTERN = r'-?(?:0|[1-9][0-9]{0,5})(?:\.[0-9]{1,6})?'


def validate_rate(value):
    need(type(value) is str and re.fullmatch(RATE_PATTERN, value) is not None,
         'PROJECT_RATE_DECIMAL_STRING_MAX_SIX_FRACTION_DIGITS_REQUIRED')
    number = Decimal(value)
    need(number > -1, 'PROJECT_RATE_MUST_EXCEED_MINUS_100_PERCENT')
    canonical = format(number, 'f').rstrip('0').rstrip('.') if '.' in value else value
    if number == 0:
        canonical = '0'
    need(value == canonical, 'PROJECT_RATE_CANONICAL_DECIMAL_REQUIRED')
    return value


def option(selection):
    need(type(selection) is dict and set(selection) == {
        'schema_version', 'annual_growth_rate', 'annual_discount_rate'}
        and selection['schema_version'] == RATES, 'CLOSED_PROJECT_RATE_SELECTION_REQUIRED')
    for key in ('annual_growth_rate', 'annual_discount_rate'):
        validate_rate(selection[key])
    from .project_scenario import _eligible_profiles
    bases = [row for row in _eligible_profiles()[0]
             if row['definition']['annual_growth_rate_lexeme'] == '0.03'
             and row['definition']['annual_discount_rate_lexeme'] == '0.03']
    need(len(bases) == 1, 'PROJECT_RATE_EXISTING_MAINTENANCE_METHOD_NOT_UNIQUE')
    base = bases[0]
    definition = deepcopy(base['definition'])
    identity = digest({'base_profile_ref': base['profile_ref'], 'selection': selection})
    definition.update(profile_id='project-economic-rates:' + identity, profile_version='1.0',
        label='Project economic assumptions', annual_growth_rate_lexeme=selection['annual_growth_rate'],
        annual_discount_rate_lexeme=selection['annual_discount_rate'],
        role='user_selected_project_assumptions', user_numeric_entry_required=True,
        rate_provenance='explicit_project_user_selection_not_source_or_standard_prescribed',
        inherited_evidence_scope='Existing maintenance base, schedule and method only; selected rates are user assumptions.',
        project_rate_selection=deepcopy(selection), base_profile_ref=deepcopy(base['profile_ref']))
    return {'profile_ref': deepcopy(selection), 'definition': definition, 'label': definition['label']}


def validate_maintenance_profile(profile):
    if type(profile) is dict and 'project_rate_selection' in profile:
        expected = option(profile['project_rate_selection'])['definition']
    else:
        from .canonical_lcc_family import canonical_standard_profile
        expected = canonical_standard_profile(profile.get('profile_id'), profile.get('profile_version'))
    need(profile == expected, 'EXACT_ADOPTED_MAINTENANCE_METHOD_AND_RATE_DEFINITION_REQUIRED')
    return profile
