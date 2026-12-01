"""HTTP routes of the experimental thermal (U-value) feature on the Python API (port 44919).

GET  /api/thermal/catalogue   built-in lambda / Ug catalogue for the 22 sub-components, with GEG limits
POST /api/thermal/evaluate    U value of up to 400 components, each from its sub-component rows
Both are read-only; nothing is written to the project store.
"""
from __future__ import annotations

import asyncio
import json

from . import service
from .u_value import BOUNDARIES, CATEGORY, ThermalError

# FastAPI resolves the route annotations from this module's globals (annotations are strings here), so Request
# must be importable at module level, or `request: Request` is read as a required query parameter (HTTP 422).
try:
    from fastapi import Request
except ImportError:  # unit tests without the web stack
    Request = None

COMMAND = 'mas-thermal-command/1.0'
MAX_COMPONENTS = 400
MAX_BODY = 1048576


def catalogue_view():
    value = service.catalogue()
    slots = {}
    for permanent_id, entry in sorted(value['entries'].items()):
        slots.setdefault(entry['slot'], {'component': entry['component'], 'slot': entry['slot'], 'options': []})
        slots[entry['slot']]['options'].append({'permanent_id': permanent_id, **entry})
    return {'schema_version': 'mas-thermal-catalogue-view/1.0', 'catalogue_ref': service.catalogue_ref(),
            'value_policy': value['value_policy'], 'value_scenarios': list(service.VALUE_SCENARIOS), 'method': {
                'formula': 'U = 1 / (Rsi + sum(d/lambda) + Rse)', 'window': 'Ug,BW = Ug + dUg, dUg = 0',
                'basis': 'GEG section 37 (GModG) -> DIN 4108-4:2017-03 and DIN EN ISO 6946:2008-04',
                'Rsi': {'up': '0.10', 'horizontal': '0.13', 'down': '0.17'}, 'Rse': {'exterior_air': '0.04', 'ventilated': 'Rse = Rsi',
                'ground': '0', 'unheated_space': 'Rse = Rsi', 'heated_space': 'Rse = Rsi'},
                'categories': {k: {'heat_flow': v[0], 'default_boundary': v[1]} for k, v in service.CATEGORY.items()}},
            'limits': {'geg_anlage_7': {k: {'u_max_W_m2K': v[0], 'quantity': v[1], 'label': v[2]} for k, v in service.GEG_ANLAGE_7.items()},
                       'geg_anlage_1_reference': {k: {'u_max_W_m2K': v[0], 'quantity': v[1], 'label': v[2]} for k, v in service.GEG_ANLAGE_1.items()}},
            'slots': [slots[key] for key in sorted(slots, key=lambda s: (slots[s]['component'], s))]}


def parse_command(value):
    base = {'schema_version', 'preset', 'u_max_W_m2K', 'components'}
    if not (type(value) is dict and set(value) in (base, base | {'value_scenario'})
            and value.get('value_scenario', 'conservative') in service.VALUE_SCENARIOS
            and value['schema_version'] == COMMAND and value['preset'] in service.PRESETS
            and (value['u_max_W_m2K'] is None or type(value['u_max_W_m2K']) is str)
            and type(value['components']) is list and 0 < len(value['components']) <= MAX_COMPONENTS):
        raise ThermalError('THERMAL_CLOSED_COMMAND_REQUIRED')
    for row in value['components']:
        if not (type(row) is dict and set(row) == {'id', 'category', 'boundary', 'layers'} and type(row['id']) is str
                and 0 < len(row['id']) <= 200 and row['category'] in CATEGORY
                and (row['boundary'] is None or row['boundary'] in BOUNDARIES)
                and type(row['layers']) is list and 0 < len(row['layers']) <= 32):
            raise ThermalError('THERMAL_CLOSED_COMPONENT_REQUIRED')
        for layer in row['layers']:
            if not (type(layer) is dict and set(layer) <= {'canonical_slot_id', 'material_identity', 'registered_thickness_mm'}
                    and type(layer.get('canonical_slot_id')) is str and type(layer.get('material_identity')) is dict
                    and (layer.get('registered_thickness_mm') is None or type(layer.get('registered_thickness_mm')) is str)):
                raise ThermalError('THERMAL_CLOSED_LAYER_REQUIRED')
    return value


def evaluate_command(value):
    command = parse_command(value)
    results = []
    for row in command['components']:
        try:
            result = service.evaluate(row['category'], row['layers'], boundary=row['boundary'], preset=command['preset'],
                                      u_max=command['u_max_W_m2K'],
                                      value_scenario=command.get('value_scenario', 'conservative'))
            result.pop('catalogue_ref', None)
        except ThermalError as error:
            result = {'status': 'unavailable', 'reason': error.code}
        results.append({'id': row['id'], **result})
    return {'schema_version': 'mas-thermal-evaluation/1.0', 'catalogue_ref': service.catalogue_ref(),
            'preset': command['preset'], 'value_scenario': command.get('value_scenario', 'conservative'),
            'results': results, 'store_written': False}


def install_thermal_routes(app):
    from fastapi import Request
    from fastapi.responses import JSONResponse

    headers = {'Cache-Control': 'no-store'}

    async def run(function, *args):
        try:
            return JSONResponse(await asyncio.to_thread(function, *args), headers=headers)
        except ThermalError as error:
            return JSONResponse({'status': 'refused', 'reason': error.code}, status_code=422, headers=headers)
        except ValueError as error:
            return JSONResponse({'status': 'refused', 'reason': str(error)}, status_code=422, headers=headers)

    async def catalogue_route(request: Request):
        return await run(catalogue_view)

    async def evaluate_route(request: Request):
        raw = await request.body()
        if len(raw) > MAX_BODY:
            return JSONResponse({'status': 'refused', 'reason': 'THERMAL_BOUNDED_BODY_REQUIRED'}, status_code=413, headers=headers)
        try:
            body = json.loads(raw or b'{}')
        except ValueError:
            return JSONResponse({'status': 'refused', 'reason': 'THERMAL_JSON_BODY_REQUIRED'}, status_code=422, headers=headers)
        return await run(evaluate_command, body)

    app.add_api_route('/api/thermal/catalogue', catalogue_route, methods=['GET', 'HEAD'])
    app.add_api_route('/api/thermal/evaluate', evaluate_route, methods=['POST'])
