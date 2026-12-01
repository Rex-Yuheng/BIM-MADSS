"""Explicit project access events; quantities stay bound to native facades."""
from copy import deepcopy
from decimal import Decimal, localcontext
import re

VERSION = 'mas-explicit-replacement-scaffold-events/1.0'
CATEGORIES = ('external_wall', 'window', 'roof')


def need(condition, reason):
    if not condition:
        raise ValueError(reason)


def validate_events(events):
    need(type(events) is list, 'SCAFFOLD_EXPLICIT_EVENT_LIST_REQUIRED')
    ids, occupied = set(), set()
    for event in events:
        need(type(event) is dict and set(event) == {
            'event_id', 'year', 'component_category', 'description', 'facade_ids', 'weeks', 'enabled'
        }, 'SCAFFOLD_EVENT_FIELDS_REQUIRED')
        key = event['event_id']
        need(type(key) is str and re.fullmatch(r'[A-Za-z0-9_.:-]{1,160}', key)
             and key not in ids, 'SCAFFOLD_EVENT_UNIQUE_ID_REQUIRED')
        ids.add(key)
        need(type(event['year']) is int and 1 <= event['year'] <= 49,
             'SCAFFOLD_EVENT_YEAR_1_TO_49_REQUIRED')
        need(event['component_category'] in CATEGORIES, 'SCAFFOLD_EVENT_CATEGORY_REQUIRED')
        need(type(event['description']) is str and 0 < len(event['description'].strip()) <= 256,
             'SCAFFOLD_EVENT_DESCRIPTION_REQUIRED')
        need(type(event['weeks']) is int and event['weeks'] >= 0,
             'SCAFFOLD_WEEKS_NONNEGATIVE_INTEGER_REQUIRED')
        need(type(event['enabled']) is bool, 'SCAFFOLD_EVENT_ENABLED_BOOLEAN_REQUIRED')
        facades = event['facade_ids']
        need(type(facades) is list and facades and all(type(x) is str and x for x in facades)
             and len(set(facades)) == len(facades), 'SCAFFOLD_EVENT_UNIQUE_FACADES_REQUIRED')
        if event['enabled'] and event['weeks'] > 0:
            keys = {(event['year'], facade) for facade in facades}
            need(not occupied.intersection(keys), 'SCAFFOLD_EVENT_SAME_YEAR_FACADE_OVERLAP')
            occupied.update(keys)
    return deepcopy(events)


def facade_options(native):
    """Read the already validated native publication, without guessing directions."""
    result = []
    for row in native['facades']:
        length, height = row['length'], row['height']
        values = [Decimal(item['value_lexeme']) for item in (length, height)]
        need(all(item['unit'] == 'm' for item in (length, height))
             and all(value.is_finite() and value >= 0 for value in values),
             'SCAFFOLD_EVENT_NATIVE_FACADE_MEASUREMENT_REQUIRED')
        with localcontext() as context:
            context.prec = max(64, sum(len(v.as_tuple().digits) + abs(v.as_tuple().exponent) for v in values) + 8)
            area = values[0] * values[1]
        result.append({'facade_id': row['facade_id'],
            'native_identity_refs': deepcopy(row['native_identity_refs']),
            'area_lexeme': format(area, 'f'), 'unit': 'm2'})
    need(len({row['facade_id'] for row in result}) == len(result),
         'SCAFFOLD_EVENT_NATIVE_FACADE_ID_CONFLICT')
    return result


def resolve_events(events, native):
    events = validate_events(events)
    facades = {row['facade_id']: row for row in facade_options(native)}
    result = []
    for event in events:
        need(set(event['facade_ids']) <= facades.keys(), 'SCAFFOLD_EVENT_FACADE_NOT_IN_CURRENT_PUBLICATION')
        if not event['enabled']:
            continue
        selected = [facades[key] for key in event['facade_ids']]
        values = [Decimal(row['area_lexeme']) for row in selected]
        with localcontext() as context:
            context.prec = max(64, sum(len(v.as_tuple().digits) + abs(v.as_tuple().exponent) for v in values) + 8)
            area = sum(values, Decimal(0))
        need(event['weeks'] == 0 or area > 0, 'SCAFFOLD_EVENT_POSITIVE_WORKING_AREA_REQUIRED')
        result.append({**event, 'area_lexeme': format(area, 'f'), 'selected_facades': selected})
    return result
