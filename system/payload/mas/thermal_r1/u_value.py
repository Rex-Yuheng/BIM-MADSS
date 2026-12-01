"""Thermal transmittance of one component from its sub-component layers.

U = 1 / (Rsi + sum(d_i / lambda_i) + Rse)        GEG section 37 -> DIN 4108-4:2017-03, DIN EN ISO 6946:2008-04
Surface resistances (DIN EN ISO 6946 Tab.1): Rsi 0.10 heat flow upward, 0.13 horizontal, 0.17 downward; Rse 0.04.
A layer outside a well-ventilated air layer is ignored and Rse = Rsi (DIN EN ISO 6946 6.9.4).
Ground contact: Rse = 0 (DIN V 18599-2 6.1.4.3). Unheated or heated adjacent space: Rse = Rsi.
Window glazing: Ug,BW = Ug + dUg (DIN 4108-4 Tab.9, dUg = 0 without glazing bars); no Uw, the frame is
outside the selected slot inventory. Thermal bridges are not included (single-component U as in GEG Anlage 7).
All arithmetic is exact decimal; no value is rounded.
"""
from __future__ import annotations

from decimal import Decimal, localcontext

METHOD_ID = 'mas-thermal-u-value/1.0'
RSI = {'up': Decimal('0.10'), 'horizontal': Decimal('0.13'), 'down': Decimal('0.17')}
RSE_EXTERIOR = Decimal('0.04')
BOUNDARIES = ('exterior_air', 'ground', 'unheated_space', 'heated_space')
# Heat-flow direction and default boundary by component category (Revit parameter MAS_Thermal_Boundary
# overrides the boundary; the direction follows the category).
CATEGORY = {
    'external_wall': ('horizontal', 'exterior_air'),
    'internal_wall': ('horizontal', 'heated_space'),
    'roof': ('up', 'exterior_air'),
    'floor': ('down', 'heated_space'),
    'foundation': ('down', 'ground'),
    'window': ('horizontal', 'exterior_air'),
}


class ThermalError(ValueError):
    def __init__(self, code):
        self.code = code
        super().__init__(code)


def number(value):
    if isinstance(value, Decimal):
        return value
    if type(value) in (int, str):
        return Decimal(value)
    if type(value) is float:
        return Decimal(repr(value))
    raise ThermalError('THERMAL_NUMBER_REQUIRED')


def text(value):
    """Plain decimal text, full precision, no exponent."""
    value = value.normalize() if value != 0 else Decimal(0)
    return format(value, 'f')


def surface_resistances(category, boundary=None, *, ventilated=False):
    if category not in CATEGORY:
        raise ThermalError('THERMAL_COMPONENT_CATEGORY_UNSUPPORTED')
    direction, default = CATEGORY[category]
    boundary = boundary or default
    if boundary not in BOUNDARIES:
        raise ThermalError('THERMAL_BOUNDARY_UNKNOWN')
    rsi = RSI[direction]
    if boundary == 'ground':
        rse, basis = Decimal(0), 'ground contact: Rse = 0'
    elif boundary in ('unheated_space', 'heated_space'):
        rse, basis = rsi, 'adjacent indoor space: Rse = Rsi'
    elif ventilated:
        rse, basis = rsi, 'ventilated layer: outer layers ignored, Rse = Rsi'
    else:
        rse, basis = RSE_EXTERIOR, 'exterior air: Rse = 0.04'
    return {'direction': direction, 'boundary': boundary, 'Rsi': rsi, 'Rse': rse, 'basis': basis}


def component_u(category, layers, *, boundary=None, delta_ug='0'):
    """layers: [{'slot', 'thickness_m', 'status', 'quantity', 'value'}] for every sub-component.

    Returns the U value with each layer's resistance, or raises ThermalError when a needed value is missing."""
    with localcontext() as context:
        context.prec = 34
        if category == 'window':
            glazing = [row for row in layers if row.get('quantity') == 'Ug_W_m2K']
            if len(glazing) != 1 or glazing[0].get('value') in (None, ''):
                raise ThermalError('THERMAL_VALUE_UNAVAILABLE')
            ug = number(glazing[0]['value'])
            u = ug + number(delta_ug)
            sides = surface_resistances(category, boundary)
            return {'method': METHOD_ID, 'category': category, 'quantity': 'Ug_BW_W_m2K', 'U': u,
                    'boundary': sides['boundary'], 'formula': 'Ug,BW = Ug + dUg', 'delta_Ug': number(delta_ug),
                    'layers': [{'slot': glazing[0].get('slot'), 'status': glazing[0].get('status'), 'Ug': ug}]}
        ventilated = any(row.get('status') == 'outside_thermal_layer' for row in layers)
        sides = surface_resistances(category, boundary, ventilated=ventilated)
        total, rows = sides['Rsi'] + sides['Rse'], []
        for row in layers:
            status = row.get('status')
            if status in ('negligible', 'outside_thermal_layer', 'not_counted'):
                rows.append({'slot': row.get('slot'), 'status': status, 'thickness_m': number(row.get('thickness_m') or 0),
                             'R': Decimal(0), 'counted': False})
                continue
            if status not in ('original', 'supplemented') or row.get('value') in (None, ''):
                raise ThermalError('THERMAL_VALUE_UNAVAILABLE')
            d, lam = number(row['thickness_m']), number(row['value'])
            if d < 0 or lam <= 0:
                raise ThermalError('THERMAL_LAYER_VALUE_INVALID')
            r = d / lam
            total += r
            rows.append({'slot': row.get('slot'), 'status': status, 'thickness_m': d, 'lambda': lam, 'R': r, 'counted': True})
        if total <= 0:
            raise ThermalError('THERMAL_RESISTANCE_INVALID')
        return {'method': METHOD_ID, 'category': category, 'quantity': 'U_W_m2K', 'U': 1 / total, 'RT': total,
                'Rsi': sides['Rsi'], 'Rse': sides['Rse'], 'direction': sides['direction'], 'boundary': sides['boundary'],
                'surface_basis': sides['basis'], 'formula': 'U = 1 / (Rsi + sum(d/lambda) + Rse)', 'layers': rows}


def as_json(result):
    """Decimal -> plain text for transport; nothing is rounded."""
    if isinstance(result, dict):
        return {k: as_json(v) for k, v in result.items()}
    if isinstance(result, list):
        return [as_json(v) for v in result]
    if isinstance(result, Decimal):
        return text(result)
    return result
