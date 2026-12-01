"""Type-level thermal value rules for the 22 sub-components.

Every material option resolves by rule, never by its permanent ID:
1. original value first: the record's own SIRADOS-derived facts (glazing Ug, design or declared
   thermal conductivity, WLG/WLS literal, value in the SIRADOS position title);
2. otherwise a supplemented value from DIN 4108-4:2017-03 (Tab.1, Tab.2, Tab.10) or, where DIN 4108-4
   points to it, DIN EN ISO 10456. Where the standard gives a range or several rows for the class,
   MAS uses the unfavourable end (higher lambda or Ug). The favourable end is kept beside it for
   sensitivity studies only; MAS never computes with it.
Coatings are negligible (R = 0). Coverings on a ventilated layer lie outside the thermal layer.
"""
from __future__ import annotations

import re

DIN = 'DIN 4108-4:2017-03'
ISO = 'DIN EN ISO 10456:2007 Tab.3'
ISO_NOTE = 'value via the DIN 4108-4 pointer to ISO 10456; check against the ISO 10456 original before release'
RULES_VERSION = '1.0.0'

# DIN 4108-4 Tab.1 rows by bulk density class (kg/m3 -> lambda_B W/(mK)).
KS = {1000: '0.50', 1200: '0.56', 1400: '0.70', 1600: '0.79', 1800: '0.99', 2000: '1.1', 2200: '1.3', 2400: '1.6', 2600: '1.8'}
PP = {350: '0.11', 400: '0.13', 450: '0.15', 500: '0.16', 550: '0.18', 600: '0.19', 650: '0.21', 700: '0.22', 750: '0.24', 800: '0.25'}
PP_ROOF = {350: '0.11', 400: '0.12', 450: '0.13', 500: '0.14', 550: '0.16', 600: '0.18', 650: '0.19', 700: '0.20', 750: '0.21', 800: '0.23'}
HLZ_DM = {550: '0.32', 600: '0.33', 650: '0.35', 700: '0.36', 750: '0.38', 800: '0.39', 850: '0.41', 900: '0.42', 950: '0.44', 1000: '0.45'}
VZ = {1200: '0.50', 1400: '0.58', 1600: '0.68', 1800: '0.81', 2000: '0.96', 2200: '1.2', 2400: '1.4'}
GYPBLOCK = {750: '0.35', 900: '0.41', 1000: '0.47', 1200: '0.58'}
# DIN 4108-4 Tab.2: range of lambda_D per product, converted to lambda_B (x1.03, at least +0.001; WF x1.05).
INSULATION = {
    'mineral_wool': ('0.052', '0.031', 'Tab.2 row 5.1 MW, lambda_D 0,030 to 0,050 -> lambda_B 0,031 to 0,052 (p.22)'),
    'expanded_polystyrene': ('0.052', '0.031', 'Tab.2 row 5.2 EPS, lambda_D 0,030 to 0,050 -> lambda_B 0,031 to 0,052 (p.22)'),
    'extruded_polystyrene': ('0.046', '0.027', 'Tab.2 row 5.3 XPS, lambda_D 0,026 to 0,045 -> lambda_B 0,027 to 0,046 (p.22)'),
    'polyurethane_foam': ('0.041', '0.021', 'Tab.2 row 5.4 PU, lambda_D 0,020 to 0,040 -> lambda_B 0,021 to 0,041 (p.22)'),
    'wood_fibre_insulation': ('0.063', '0.034', 'Tab.2 row 5.10 WF, lambda_D 0,032 to 0,060 -> lambda_B x1,05 0,034 to 0,063 (p.24)'),
    'cellular_glass_gravel': ('0.057', '0.040', 'Tab.2 row 5.6 CG, lambda_D 0,038 to 0,055 -> lambda_B 0,040 to 0,057 (p.22); board row, gravel not listed'),
}
NEGLIGIBLE = {'dispersion_paint', 'dispersion_silicate_paint', 'dispersion_glaze', 'lime_paint'}
VENTILATED = {'clay_roof_tile': '1.0', 'concrete_roof_tile': '1.5', 'aluminium': '160', 'copper': '380'}
SOFTWOOD = re.compile(r'Fichte|Tanne|Kiefer|Nadel|KVH|BSH|Konstruktionsvollholz|Brettschicht', re.I)


def _step_up(table, rho):
    for key in sorted(table):
        if key >= rho:
            return key
    return None


def density_class(title):
    """Bulk density class (kg/m3) from a SIRADOS designation such as 'KS 20-1,8' or 'RDK 0,9'."""
    m = re.search(r'\b\d{1,2}\s*-\s*(\d)\s*,\s*(\d{1,2})', title or '')
    if m:
        value = int(round(float(m.group(1) + '.' + m.group(2)) * 1000))
        return value if 300 <= value <= 3000 else None
    m = re.search(r'RDK\s*(\d),(\d{1,2})', title or '')
    if m:
        return int(round(float(m.group(1) + '.' + m.group(2)) * 1000))
    return None


def original(view):
    """(value, quantity, source) from the option's own facts, else None."""
    facts = view.get('facts') or []
    for fact in facts:
        if fact.get('property') == 'glazing_ug_w_m2k' and fact.get('value') is not None:
            return str(fact['value']), 'Ug', 'SIRADOS position text, glazing Ug (record fact glazing_ug_w_m2k)'
    for fact in facts:
        if fact.get('property') in ('design_thermal_conductivity_w_mk', 'thermal_conductivity_w_mk') and fact.get('value') is not None:
            lexeme = ', lexeme "%s"' % fact['lexeme'] if fact.get('lexeme') else ''
            return str(fact['value']), 'lambda', 'SIRADOS position text (record fact %s%s)' % (fact['property'], lexeme)
    for literal in view.get('wlg_literals') or []:
        if re.fullmatch(r'0\d\d', str(literal)):
            return '0.' + str(literal), 'lambda', 'SIRADOS position text, WLG/WLS literal "%s" read as lambda_B' % literal
    for value in view.get('design_lambdas') or []:
        return str(value), 'lambda', 'SIRADOS position text (use condition Source_thermal_design_lambda_w_mk)'
    title = view.get('title') or ''
    m = re.search(r'(\d,\d{2,3})\s*W/\(?m\s*K\)?', title)
    if m:
        return m.group(1).replace(',', '.'), 'lambda', 'SIRADOS title "%s"' % title
    m = re.search(r'\b(?:EPS|XPS|MW|PIJ|PIR|PUR|PU|WF)\b[ ,]*(0[2-6]\d)\b', title)
    if m:
        return '0.' + m.group(1), 'lambda', 'SIRADOS title code "%s" in "%s", read as lambda_B' % (m.group(1), title)
    return None


def _row(cons, fav, source, note=''):
    return {'value': cons, 'favourable_value': fav, 'status': 'supplemented', 'source': source, 'note': note}


def supplement(view):
    """Supplemented value by material class. 'value' is the conservative end used by MAS."""
    mc, pf, title = view.get('material_class_id'), view.get('product_form_id'), view.get('title') or ''
    rho = density_class(title)
    if mc in NEGLIGIBLE:
        return {'value': None, 'favourable_value': None, 'status': 'negligible',
                'source': 'DIN EN ISO 6946 layer method; coating thickness below 1 mm', 'note': 'thermal resistance taken as 0 (coating follows host)'}
    if mc == 'natural_stone' and pf == 'natural_stone_facade_plate':
        return {'value': None, 'favourable_value': None, 'status': 'outside_thermal_layer',
                'source': 'DIN EN ISO 6946 well-ventilated air layer rule (6.9.4)', 'note': 'ventilated cladding: layer and cavity ignored, Rse = Rsi'}
    if mc in VENTILATED:
        return {'value': VENTILATED[mc], 'favourable_value': VENTILATED[mc], 'status': 'outside_thermal_layer',
                'source': ISO + ' (clay tiles 1,0 / concrete tiles 1,5 / aluminium 160 / copper 380)',
                'note': 'covering on a ventilated layer: ignored in U, Rse = Rsi; lambda kept for information; ' + ISO_NOTE}
    if mc == 'calcium_silicate_masonry':
        if rho and _step_up(KS, rho):
            k = _step_up(KS, rho)
            return _row(KS[k], KS[k], DIN + ' Tab.1 row 4.2 Kalksandstein, %d kg/m3 (p.17)' % k, 'density class %d from SIRADOS designation' % rho)
        return _row('1.8', '0.50', DIN + ' Tab.1 row 4.2 Kalksandstein, 1000 to 2600 kg/m3 (p.17)', 'density class not readable: highest row used')
    if mc == 'aerated_concrete' and 'Dachplatte' in title:
        m = re.search(r'/\s*(\d),(\d{1,2})', title)
        if m:
            k = _step_up(PP_ROOF, int(round(float(m.group(1) + '.' + m.group(2)) * 1000)))
            if k:
                return _row(PP_ROOF[k], PP_ROOF[k], DIN + ' Tab.1 row 2.3 dampfgehaerteter Porenbeton (DIN EN 12602), %d kg/m3 (p.14)' % k,
                            'reinforced roof panel; density class from SIRADOS designation')
        return _row('0.23', '0.11', DIN + ' Tab.1 row 2.3 dampfgehaerteter Porenbeton, 350 to 800 kg/m3 (p.14)', 'density not readable: highest row used')
    if mc == 'aerated_concrete':
        row = '3.1.2 Porenbeton-Planbauplatten (p.15)' if ('PPpl' in title or 'Planbauplatte' in title) else '4.3 Porenbeton-Plansteine (p.17)'
        if rho and _step_up(PP, rho):
            k = _step_up(PP, rho)
            return _row(PP[k], PP[k], DIN + ' Tab.1 row %s, %d kg/m3' % (row, k), 'density class %d from SIRADOS designation' % rho)
        return _row('0.25', '0.11', DIN + ' Tab.1 row ' + row + ', 350 to 800 kg/m3', 'density not readable: highest row used')
    if mc == 'clay_brick':
        if rho and rho > 1000 and _step_up(VZ, rho):
            k = _step_up(VZ, rho)
            return _row(VZ[k], VZ[k], DIN + ' Tab.1 row 4.1.2 Vollziegel/Hochlochziegel, %d kg/m3 (p.16)' % k, 'density class %d from SIRADOS designation' % rho)
        if rho and _step_up(HLZ_DM, rho):
            k = _step_up(HLZ_DM, rho)
            return _row(HLZ_DM[k], HLZ_DM[k], DIN + ' Tab.1 row 4.1.3 HLz, NM/DM column, %d kg/m3 (p.16)' % k, 'density class %d from SIRADOS designation' % rho)
        return _row('0.45', '0.32', DIN + ' Tab.1 row 4.1.3 HLz, NM/DM column, 550 to 1000 kg/m3 (p.16)', 'density not readable: highest row used')
    if mc == 'gypsum_block':
        return _row('0.58', '0.41', DIN + ' Tab.1 row 3.3 Gips-Wandbauplatten (p.16)',
                    'M = medium density 800 to 1100 kg/m3 (EN 12859): rows 900 to 1200, highest used')
    if mc == 'reinforced_concrete':
        return _row('2.5', '2.3', DIN + ' Tab.1 row 2.1 -> ' + ISO + ' reinforced concrete, 1 % steel 2300 kg/m3 2,3 to 2 % steel 2400 kg/m3 2,5',
                    'steel content not stated: 2 % row used; ' + ISO_NOTE)
    if mc == 'unreinforced_concrete':
        return _row('2.0', '1.65', DIN + ' Tab.1 row 2.1 -> ' + ISO + ' concrete, 2200 kg/m3 1,65 to 2400 kg/m3 2,0',
                    'density not stated: 2400 row used; ' + ISO_NOTE)
    if mc == 'solid_timber':
        if SOFTWOOD.search(title):
            return _row('0.13', '0.12', DIN + ' Tab.1 row 6 -> ' + ISO + ' softwood, 450 kg/m3 0,12 to 500 kg/m3 0,13', 'softwood named in SIRADOS title; ' + ISO_NOTE)
        return _row('0.18', '0.12', DIN + ' Tab.1 row 6 -> ' + ISO + ' timber, softwood 450 kg/m3 0,12 to hardwood 700 kg/m3 0,18',
                    'species not stated: hardwood row used; ' + ISO_NOTE)
    if mc == 'wood_based_panel':
        if 'zementgebunden' in title:
            return _row('0.23', '0.23', DIN + ' Tab.1 row 6 -> ' + ISO + ' cement-bonded particleboard 1200 kg/m3', ISO_NOTE)
        if pf == 'particleboard_panel' or 'Span' in title:
            return _row('0.18', '0.14', DIN + ' Tab.1 row 6 -> ' + ISO + ' particleboard, 600 kg/m3 0,14 to 900 kg/m3 0,18', ISO_NOTE)
        if 'OSB' in title:
            return _row('0.13', '0.13', DIN + ' Tab.1 row 6 -> ' + ISO + ' OSB 650 kg/m3', ISO_NOTE)
        if SOFTWOOD.search(title):
            return _row('0.13', '0.09', DIN + ' Tab.1 row 6 -> ' + ISO + ' plywood, 300 kg/m3 0,09 to 500 kg/m3 0,13', 'softwood plywood; ' + ISO_NOTE)
        return _row('0.17', '0.13', DIN + ' Tab.1 row 6 -> ' + ISO + ' plywood / wood-based panel, 500 kg/m3 0,13 to 700 kg/m3 0,17', ISO_NOTE)
    if mc == 'gypsum_board':
        return _row('0.25', '0.25', DIN + ' Tab.1 row 3.4 Gipsplatten, 800 kg/m3 (p.16)')
    if mc == 'gypsum_fibreboard':
        return _row('0.43', '0.30', ISO + ' gypsum, 900 kg/m3 0,30 to 1200 kg/m3 0,43', 'not in DIN 4108-4 row 3.4 (EN 520 only); ' + ISO_NOTE)
    if mc == 'plaster':
        if re.search(r'Gips', title):
            return _row('0.70', '0.51', DIN + ' Tab.1 rows 1.1.2 Kalkgips/Gips 1400 kg/m3 0,70 and 1.1.4 Gipsputz ohne Zuschlag 1200 kg/m3 0,51 (p.12)', 'from SIRADOS title')
        if re.search(r'Kunstharz', title):
            return _row('0.70', '0.70', DIN + ' Tab.1 row 1.1.6 Kunstharzputz (p.12)', 'from SIRADOS title')
        if re.search(r'Leicht', title):
            return _row('0.56', '0.25', DIN + ' Tab.1 row 1.1.3 Leichtputz, below 700 kg/m3 0,25 to below 1300 kg/m3 0,56 (p.12)', 'from SIRADOS title')
        return _row('1.0', '1.0', DIN + ' Tab.1 row 1.1.1 Putzmoertel aus Kalk, Kalkzement, hydraulischem Kalk, 1800 kg/m3 (p.12)',
                    'default plaster row; course PDF uses 1,00 for interior and exterior plaster')
    if mc == 'ceramic_tile':
        return _row('1.3', '1.0', DIN + ' Tab.1 row 8.2 -> ' + ISO + ' ceramic, 2000 kg/m3 1,0 to 2300 kg/m3 1,3', ISO_NOTE)
    if mc == 'cement_screed':
        return _row('1.4', '1.4', DIN + ' Tab.1 row 1.3.2 Zement-Estrich, 2000 kg/m3 (p.13)')
    if mc == 'calcium_sulphate_screed':
        return _row('1.2', '1.2', DIN + ' Tab.1 row 1.3.3 Calciumsulfat-Estrich, 2100 kg/m3 (p.13)')
    if mc == 'linoleum':
        return _row('0.17', '0.17', DIN + ' Tab.1 row 7.1 -> ' + ISO + ' linoleum 1200 kg/m3', ISO_NOTE)
    if mc == 'rubber_floor_covering':
        return _row('0.17', '0.13', DIN + ' Tab.1 row 7.1 -> ' + ISO + ' rubber, natural 910 kg/m3 0,13 to hard 1200 kg/m3 0,17', ISO_NOTE)
    if mc == 'pvc_floor_covering':
        return _row('0.25', '0.17', DIN + ' Tab.1 row 7.1 -> ' + ISO + ' PVC 1390 kg/m3 0,17 to plastic floor covering 1700 kg/m3 0,25', ISO_NOTE)
    if mc == 'gravel':
        return _row('2.0', '0.70', DIN + ' Tab.1 row 8.1.3 Sand, Kies, Splitt trocken 0,70 (p.20) to ' + ISO + ' sand and gravel 2,0',
                    'flat-roof ballast, moisture not stated: wet ISO value used; ' + ISO_NOTE)
    if mc == 'ecb_waterproofing':
        return _row('0.17', '0.17', DIN + ' Tab.1 row 7.3.1 Bitumenbahnen (p.20)', 'ECB = ethylene copolymer bitumen, nearest row')
    if mc == 'epdm':
        return _row('0.25', '0.25', DIN + ' Tab.1 row 7.2 -> ' + ISO + ' EPDM 1150 kg/m3', ISO_NOTE)
    if mc == 'polyisobutylene':
        return _row('0.20', '0.20', DIN + ' Tab.1 row 7.2 -> ' + ISO + ' polyisobutylene 930 kg/m3', ISO_NOTE)
    if mc == 'flexible_polyolefin':
        return _row('0.50', '0.33', DIN + ' Tab.1 row 7.2 -> ' + ISO + ' polyethylene, low density 920 kg/m3 0,33 to high density 980 kg/m3 0,50', ISO_NOTE)
    if mc in INSULATION:
        cons, fav, source = INSULATION[mc]
        return _row(cons, fav, DIN + ' ' + source, 'no original value: upper end of the product range used')
    if mc == 'insulating_glazing':
        panes = view.get('glazing_panes') or 0
        if panes == 2:
            return _row('1.7', '1.1', DIN + ' Tab.10 Waermedaemmglas zweifach, Argon, 1 Beschichtung, Ug 1,1 to 1,7 (p.33)',
                        'Ug,BW = Ug + dUg (Tab.9, dUg = 0 without glazing bars)')
        return _row('0.8', '0.7', DIN + ' Tab.10 Waermedaemmglas dreifach, Argon, 2 Beschichtungen, Ug 0,7 to 0,8 (p.33)',
                    'Ug,BW = Ug + dUg (Tab.9, dUg = 0 without glazing bars)')
    return {'value': None, 'favourable_value': None, 'status': 'unavailable', 'source': '', 'note': 'no rule for this material class'}


def resolve(view):
    """One catalogue entry for one material option view."""
    found = original(view)
    sup = supplement(view)
    quantity = 'Ug_W_m2K' if view.get('material_class_id') == 'insulating_glazing' else 'lambda_W_mK'
    if sup['status'] in ('negligible', 'outside_thermal_layer'):
        entry = dict(sup)
    elif found:
        entry = {'value': found[0], 'favourable_value': found[0], 'status': 'original', 'source': found[2],
                 'note': 'supplemented value if absent: %s (%s)' % (sup['value'], sup['source']) if sup['value'] else ''}
        entry['supplement_if_absent'] = {'value': sup['value'], 'favourable_value': sup['favourable_value'], 'source': sup['source']}
    else:
        entry = dict(sup)
    entry.update(quantity=quantity, material_class_id=view.get('material_class_id'), product_form_id=view.get('product_form_id'),
                 component=view.get('component'), slot=view.get('slot'), record_version=view.get('record_version'))
    return entry


def view_from_portable_record(record):
    """Rule input from one record of a portable materials package (mas-portable-reference-package/1.0)."""
    data = record['data']
    use = data['Uses'][0]
    values = data['profile']['physical'].get('qualified_facts', {}).get('values', {})
    def fact(name):
        return (values.get(name) or {}).get('value')
    soc = data['profile'].get('source_SOC') or {}
    conditions = use.get('source_use_conditions') or {}
    return {'permanent_id': record['permanent_id'], 'record_version': record['record_version'],
            'component': use.get('component'), 'slot': use.get('canonical_slot_id'),
            'material_class_id': fact('material_class_id'), 'product_form_id': fact('product_form_id'),
            'title': '', 'facts': soc.get('facts') or [],
            'wlg_literals': [conditions[k] for k in ('Source_WLG_literal', 'WLG_literal') if conditions.get(k)],
            'design_lambdas': [conditions['Source_thermal_design_lambda_w_mk']] if conditions.get('Source_thermal_design_lambda_w_mk') is not None else [],
            'glazing_panes': len(fact('glazing_pane_thicknesses') or [])}
