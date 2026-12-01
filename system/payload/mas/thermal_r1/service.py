"""Built-in thermal catalogue, GEG limits and the U-value service used by analysis and optimization.

The catalogue is part of MAS (not of a data package). Each entry was resolved by the type-level
rules in rules.py from the active materials package; nothing is looked up by a hand-made ID list.
"""
from __future__ import annotations

import hashlib
import json
import re
from decimal import Decimal
from pathlib import Path

from . import rules
from .u_value import BOUNDARIES, CATEGORY, ThermalError, as_json, component_u, number, text

CATALOGUE_PATH = Path(__file__).with_name('catalogue.json')
LIMIT_SCHEMA = 'mas-thermal-limit/1.0'
REASON_ABOVE = 'COMPONENT_U_ABOVE_LIMIT'
REASON_UNAVAILABLE = 'THERMAL_VALUE_UNAVAILABLE'

# GEG Anlage 7 (zu section 36 GModG), column "Wohngebaeude und Zonen von Nichtwohngebaeuden mit
# Raum-Solltemperatur >= 19 C". Single-component U without thermal bridges.
GEG_ANLAGE_7 = {
    '1a': ('0.24', 'U', 'External walls, replacement or first installation'),
    '2c': ('1.1', 'Ug', 'Windows, glazing replaced only'),
    '5a': ('0.24', 'U', 'Roofs against outside air, top floor ceilings, walls against unheated attics'),
    '5c': ('0.20', 'U', 'Roofs against outside air with waterproofing, waterproofing replaced'),
    '6a': ('0.30', 'U', 'Walls and ceilings against ground or unheated rooms (not attics)'),
    '6d': ('0.24', 'U', 'Ceilings of heated rooms downward to outside air'),
}
# GEG Anlage 1 reference building (new construction). Project assumption, opaque components only.
GEG_ANLAGE_1 = {
    'external_wall': ('0.28', 'U', 'Reference building: external wall'),
    'roof': ('0.20', 'U', 'Reference building: roof, top floor ceiling'),
    'ground': ('0.35', 'U', 'Reference building: components against ground or unheated rooms'),
}
PRESETS = ('geg_anlage_7', 'geg_anlage_1_reference', 'custom')
# Value scenario for supplemented values (original values never change). 'conservative' (default) takes the
# unfavourable end of the DIN 4108-4 / ISO 10456 range, 'favourable' the other end (sensitivity only).
# 'original_only' uses no supplemented value: such a layer is not counted (R = 0), so U is an upper bound of the
# component's U (every omitted layer can only add resistance). A window whose Ug is supplemented has no U.
VALUE_SCENARIOS = ('conservative', 'favourable', 'original_only')

_CACHE = {}


def catalogue():
    raw = CATALOGUE_PATH.read_bytes()
    key = hashlib.sha256(raw).hexdigest()
    if _CACHE.get('sha256') != key:
        value = json.loads(raw)
        if value.get('schema_version') != 'mas-thermal-catalogue/1.0' or type(value.get('entries')) is not dict:
            raise ThermalError('THERMAL_CATALOGUE_SCHEMA_REQUIRED')
        _CACHE.clear()
        _CACHE.update(sha256=key, bytes=len(raw), value=value)
    return _CACHE['value']


def catalogue_ref():
    catalogue()
    value = _CACHE['value']
    return {'schema_version': value['schema_version'], 'rules_version': value['rules_version'],
            'sha256': _CACHE['sha256'], 'bytes': _CACHE['bytes'], 'source_package': value['source_package']}


def lookup(material_identity):
    """Entry for one material option identity {permanent_object_id, option_version|database_version}."""
    if type(material_identity) is not dict:
        return None
    permanent = material_identity.get('permanent_object_id') or material_identity.get('permanent_id')
    entry = catalogue()['entries'].get(permanent) if type(permanent) is str else None
    if entry is None:
        return None
    version = material_identity.get('option_version') or material_identity.get('database_version') or material_identity.get('record_version')
    return {**entry, 'permanent_id': permanent, 'requested_version': version,
            'catalogue_version_matches': version is None or str(version) == str(entry.get('record_version'))}


def resolve_record(record):
    """Rule resolution for a record of a portable materials package that is not in the built-in catalogue."""
    return rules.resolve(rules.view_from_portable_record(record))


def default_boundary(category):
    if category not in CATEGORY:
        raise ThermalError('THERMAL_COMPONENT_CATEGORY_UNSUPPORTED')
    return CATEGORY[category][1]


def preset_limit(preset, category, boundary, layers=None):
    """(u_max text or None, row id, label) for a preset. None means no requirement for this case."""
    boundary = boundary or default_boundary(category)
    if preset == 'geg_anlage_7':
        if category == 'window':
            row = '2c'
        elif boundary in ('ground', 'unheated_space'):
            row = '6a' if category != 'roof' else '5a'
        elif boundary == 'heated_space':
            return None, None, 'No GEG requirement between heated spaces'
        elif category == 'external_wall':
            row = '1a'
        elif category == 'roof':
            ventilated = any((row_ or {}).get('status') == 'outside_thermal_layer' for row_ in layers or [])
            row = '5a' if ventilated else '5c'
        elif category in ('floor', 'foundation'):
            row = '6d'
        else:
            return None, None, 'No GEG requirement for this component'
        value, quantity, label = GEG_ANLAGE_7[row]
        return value, 'GEG Anlage 7 Nr. ' + row, label + ' (' + quantity + ')'
    if preset == 'geg_anlage_1_reference':
        if category == 'window' or boundary == 'heated_space':
            return None, None, 'No reference value for this component'
        key = 'ground' if boundary in ('ground', 'unheated_space') else ('roof' if category == 'roof' else 'external_wall')
        if category in ('floor', 'foundation') and boundary == 'exterior_air':
            key = 'ground'
        value, quantity, label = GEG_ANLAGE_1[key]
        return value, 'GEG Anlage 1 reference building', label
    raise ThermalError('THERMAL_LIMIT_PRESET_UNKNOWN')


def parse_limit(value):
    """Closed optional optimization constraint {schema_version, preset, u_max_W_m2K, boundary[, value_scenario]}."""
    base = {'schema_version', 'preset', 'u_max_W_m2K', 'boundary'}
    if not (type(value) is dict and set(value) in (base, base | {'value_scenario'})
            and value.get('value_scenario', 'conservative') in VALUE_SCENARIOS
            and value['schema_version'] == LIMIT_SCHEMA and value['preset'] in PRESETS
            and value['boundary'] in BOUNDARIES and type(value['u_max_W_m2K']) is str
            and re.fullmatch(r'[0-9]{1,3}(\.[0-9]{1,12})?', value['u_max_W_m2K'])
            and Decimal(value['u_max_W_m2K']) > 0):
        raise ThermalError('OPTIMIZATION_THERMAL_LIMIT_INVALID')
    return dict(value)


def layers_from_composition(rows, value_scenario='conservative'):
    """Layers from [{canonical_slot_id, material_identity, registered_thickness_mm}] (one row per sub-component).

    value_scenario 'favourable' replaces a supplemented value by the favourable end of its range."""
    if value_scenario not in VALUE_SCENARIOS:
        raise ThermalError('THERMAL_VALUE_SCENARIO_UNKNOWN')
    layers = []
    for row in rows:
        entry = lookup(row.get('material_identity'))
        thickness = row.get('registered_thickness_mm')
        layer = {'slot': row.get('canonical_slot_id'), 'permanent_id': (row.get('material_identity') or {}).get('permanent_object_id'),
                 'thickness_m': str(number(thickness) / 1000) if thickness not in (None, '') else None}
        if entry is None:
            layer.update(status='unavailable', value=None, quantity=None, source='not in the built-in thermal catalogue')
        else:
            value = entry['value']
            if value_scenario == 'favourable' and entry['status'] == 'supplemented' and entry.get('favourable_value'):
                value = entry['favourable_value']
            status = entry['status']
            if value_scenario == 'original_only' and status == 'supplemented':
                # Glazing is the whole window: without its own Ug the window has no U value.
                status, value = ('unavailable' if entry['quantity'] == 'Ug_W_m2K' else 'not_counted'), None
            layer.update(status=status, value=value, conservative_value=entry['value'],
                         favourable_value=entry.get('favourable_value'),
                         quantity=entry['quantity'], source=entry['source'], note=entry.get('note', ''),
                         catalogue_version_matches=entry['catalogue_version_matches'])
            if entry['status'] in ('original', 'supplemented') and layer['thickness_m'] is None and entry['quantity'] != 'Ug_W_m2K':
                layer['status'] = 'unavailable'
                layer['source'] += '; thickness unavailable'
        layers.append(layer)
    return layers


def evaluate(category, rows, *, boundary=None, preset='geg_anlage_7', u_max=None, value_scenario='conservative'):
    """U value of one component plus its check against the chosen limit. JSON-ready, nothing rounded."""
    boundary = boundary or default_boundary(category)
    layers = layers_from_composition(rows, value_scenario)
    if preset == 'custom':
        if u_max is None:
            raise ThermalError('OPTIMIZATION_THERMAL_LIMIT_INVALID')
        limit, basis, label = text(number(u_max)), 'User limit', 'User-defined maximum'
    else:
        limit, basis, label = preset_limit(preset, category, boundary, layers)
        if u_max is not None:
            limit, basis, label = text(number(u_max)), (basis or 'User limit') + ' (edited)', label
    result = {'schema_version': 'mas-thermal-component-result/1.0', 'category': category, 'boundary': boundary,
              'value_scenario': value_scenario,
              'catalogue_ref': catalogue_ref(), 'limit': {'preset': preset, 'u_max_W_m2K': limit, 'basis': basis, 'label': label},
              'input_layers': layers}
    try:
        computed = component_u(category, layers, boundary=boundary)
    except ThermalError as error:
        result.update(status='unavailable', reason=error.code if error.code != 'THERMAL_VALUE_UNAVAILABLE' else REASON_UNAVAILABLE,
                      missing_slots=[row['slot'] for row in layers if row['status'] == 'unavailable'])
        return result
    result.update(status='available', result=as_json(computed))
    used = {row['status'] for row in layers}
    result['value_basis'] = 'original_only' if used <= {'original', 'negligible', 'outside_thermal_layer', 'not_counted'} else 'includes_supplemented'
    result['not_counted_slots'] = [row['slot'] for row in layers if row['status'] == 'not_counted']
    if result['not_counted_slots']:
        result['U_bound'] = 'upper'   # layers without an original value are left out, the true U can only be lower
    if limit is not None:
        passes = computed['U'] <= number(limit)
        result['limit'].update(passes=passes, margin_W_m2K=text(number(limit) - computed['U']))
    return result


def screen_candidate(bundle, candidate, read_registered_mm):
    """Optimization pre-screen: (reason or None, record). read_registered_mm reads a registered source thickness in mm."""
    limit = bundle.thermal_limit
    category = bundle._candidate_fields['component_category']
    options = dict(candidate['complete_option_packets'])
    fixed = {row['slot_instance_id']: row for row in candidate['fixed_slots']}
    rows = []
    for slot in candidate['thickness_dimensions']['slots']:
        instance = slot['slot_instance_id']
        option = options[instance] if instance in options else fixed[instance]['fixed_option']
        if 'fixed_native_thickness' in slot:
            mm = number(slot['fixed_native_thickness']['lexeme']) * 1000
        else:
            mm = read_registered_mm(slot['registered_source_thickness'])
        rows.append({'canonical_slot_id': slot['canonical_slot_id'], 'material_identity': option['packet']['material_identity'],
                     'registered_thickness_mm': str(mm)})
    scenario = limit.get('value_scenario', 'conservative')
    result = evaluate(category, rows, boundary=limit['boundary'], preset='custom', u_max=limit['u_max_W_m2K'],
                      value_scenario=scenario)
    record = {'schema_version': 'mas-thermal-candidate-screen/1.0', 'limit': dict(limit), 'value_scenario': scenario,
              'catalogue_sha256': result['catalogue_ref']['sha256'], 'status': result['status']}
    if result['status'] != 'available':
        record['missing_slots'] = result.get('missing_slots', [])
        return REASON_UNAVAILABLE, record
    record['U_W_m2K'] = result['result']['U']
    record['passes'] = result['limit']['passes']
    return (None if record['passes'] else REASON_ABOVE), record
