"""Run from the payload mas folder: python -m unittest thermal_r1.tests.test_thermal"""
import json
import unittest
from decimal import Decimal

from thermal_r1 import rules, service
from thermal_r1.u_value import component_u, ThermalError


def layer(d, lam, status='supplemented'):
    return {'slot': 'x', 'thickness_m': d, 'value': lam, 'status': status, 'quantity': 'lambda_W_mK'}


class Method(unittest.TestCase):
    """Course PDF p.62-63 cases (GEG section 37 -> DIN 4108-4 / ISO 6946)."""

    base = [layer('0.01', '0.87'), layer('0.365', '0.58')]

    def test_existing_wall(self):
        r = component_u('external_wall', self.base + [layer('0.02', '1.00')])
        self.assertEqual(str(r['RT'])[:12], '0.8308045977')
        self.assertEqual(str(r['U'])[:12], '1.2036524626')

    def test_variant_a_etics(self):
        r = component_u('external_wall', self.base + [layer('0.14', '0.035'), layer('0.02', '0.70')])
        self.assertEqual(str(r['RT'])[:12], '4.8393760262')
        self.assertEqual(str(r['U'])[:12], '0.2066382100')

    def test_variant_b_ventilated(self):
        r = component_u('external_wall', self.base + [layer('0.14', '0.04'),
                        {'slot': 'c', 'status': 'outside_thermal_layer', 'thickness_m': '0.03', 'value': None}])
        self.assertEqual(r['Rse'], Decimal('0.13'))
        self.assertEqual(str(r['RT'])[:12], '4.4008045977')
        self.assertEqual(str(r['U'])[:12], '0.2272311750')

    def test_surface_resistances(self):
        self.assertEqual(component_u('roof', [layer('0.2', '0.04')])['Rsi'], Decimal('0.10'))
        g = component_u('foundation', [layer('0.2', '0.04')])
        self.assertEqual((g['Rsi'], g['Rse']), (Decimal('0.17'), Decimal(0)))
        u = component_u('floor', [layer('0.2', '0.04')], boundary='unheated_space')
        self.assertEqual(u['Rse'], u['Rsi'])

    def test_window_is_glazing_ug(self):
        r = component_u('window', [{'slot': 'g', 'status': 'original', 'value': '1.1', 'quantity': 'Ug_W_m2K'}])
        self.assertEqual(r['U'], Decimal('1.1'))

    def test_missing_value_refuses(self):
        with self.assertRaises(ThermalError):
            component_u('external_wall', [{'slot': 'x', 'status': 'unavailable', 'value': None, 'thickness_m': '0.1'}])


class Catalogue(unittest.TestCase):
    def test_every_option_resolved(self):
        entries = service.catalogue()['entries']
        self.assertEqual(len(entries), 631)
        statuses = {}
        for e in entries.values():
            statuses[e['status']] = statuses.get(e['status'], 0) + 1
            if e['status'] in ('original', 'supplemented'):
                self.assertTrue(Decimal(e['value']) > 0)
                self.assertTrue(Decimal(e['favourable_value']) <= Decimal(e['value']))
        self.assertEqual(statuses, {'original': 239, 'supplemented': 353, 'negligible': 32, 'outside_thermal_layer': 7})
        self.assertEqual(len({e['slot'] for e in entries.values()}), 22)

    def test_conservative_end(self):
        view = {'material_class_id': 'reinforced_concrete'}
        self.assertEqual(rules.supplement(view)['value'], '2.5')
        view = {'material_class_id': 'mineral_wool'}
        self.assertEqual((rules.supplement(view)['value'], rules.supplement(view)['favourable_value']), ('0.052', '0.031'))

    def test_original_first(self):
        view = {'material_class_id': 'clay_brick', 'facts': [{'property': 'design_thermal_conductivity_w_mk', 'value': 0.42}]}
        self.assertEqual(rules.resolve(view)['status'], 'original')

    def test_geg_presets(self):
        self.assertEqual(service.preset_limit('geg_anlage_7', 'external_wall', None)[0], '0.24')
        self.assertEqual(service.preset_limit('geg_anlage_7', 'foundation', None)[0], '0.30')
        self.assertEqual(service.preset_limit('geg_anlage_7', 'window', None)[0], '1.1')
        self.assertIsNone(service.preset_limit('geg_anlage_7', 'internal_wall', None)[0])

    def test_evaluate_rows(self):
        rows = [{'canonical_slot_id': 'external_wall_core_structure', 'material_identity': {'permanent_object_id': 'EW-CORE-001', 'database_version': '2.2'},
                 'registered_thickness_mm': '175'}]
        r = service.evaluate('external_wall', rows)
        self.assertEqual(r['status'], 'available')
        self.assertIn('passes', r['limit'])
        json.dumps(r)

    def test_limit_parse(self):
        ok = {'schema_version': 'mas-thermal-limit/1.0', 'preset': 'geg_anlage_7', 'u_max_W_m2K': '0.24', 'boundary': 'exterior_air'}
        self.assertEqual(service.parse_limit(ok), ok)
        with self.assertRaises(ThermalError):
            service.parse_limit({**ok, 'u_max_W_m2K': '-1'})


if __name__ == '__main__':
    unittest.main()


class OptimizationScreen(unittest.TestCase):
    """Shape of a discrete-optimization candidate (contracts.OptimizationInputBundle.candidate)."""

    class Bundle:
        def __init__(self, u_max):
            self.thermal_limit = {'schema_version': 'mas-thermal-limit/1.0', 'preset': 'custom', 'u_max_W_m2K': u_max, 'boundary': 'exterior_air'}
            self._candidate_fields = {'component_category': 'external_wall'}

    def candidate(self, insulation='EW-INSL-023'):
        ident = lambda pid: {'authority_namespace_id': 'kit-col-base-v1', 'permanent_object_id': pid, 'database_version': '2.2'}
        packet = lambda pid: {'packet': {'material_identity': ident(pid)}}
        return {'complete_option_packets': {'s-ins': packet(insulation), 's-core': packet('EW-CORE-030')},
                'fixed_slots': [{'slot_instance_id': 's-int', 'fixed_option': packet('EW-INTF-008')}],
                'thickness_dimensions': {'slots': [
                    {'slot_instance_id': 's-core', 'canonical_slot_id': 'external_wall_core_structure', 'registered_source_thickness': {'value': '400'}},
                    {'slot_instance_id': 's-ins', 'canonical_slot_id': 'external_wall_insulation', 'registered_source_thickness': {'value': '180'}},
                    {'slot_instance_id': 's-int', 'canonical_slot_id': 'external_wall_interior_finish', 'fixed_native_thickness': {'lexeme': '0.015', 'unit': 'm'}}]}}

    def read_mm(self, value):
        return Decimal(value['value'])

    def test_pass_and_exclude(self):
        reason, record = service.screen_candidate(self.Bundle('0.24'), self.candidate(), self.read_mm)
        self.assertIsNone(reason)
        self.assertTrue(record['passes'])
        reason, record = service.screen_candidate(self.Bundle('0.05'), self.candidate(), self.read_mm)
        self.assertEqual(reason, 'COMPONENT_U_ABOVE_LIMIT')

    def test_unknown_material_is_excluded(self):
        reason, _ = service.screen_candidate(self.Bundle('0.24'), self.candidate('XX-UNKNOWN-1'), self.read_mm)
        self.assertEqual(reason, 'THERMAL_VALUE_UNAVAILABLE')


class ValueScenario(unittest.TestCase):
    """Optional favourable end of supplemented values; original values never change."""

    def rows(self, pid, mm):
        return [{'canonical_slot_id': 'x', 'material_identity': {'permanent_object_id': pid, 'database_version': '2.2'},
                 'registered_thickness_mm': mm}]

    def test_supplemented_range_moves_original_does_not(self):
        pid = next(k for k, v in service.catalogue()['entries'].items()
                   if v['status'] == 'supplemented' and v['favourable_value'] != v['value'] and v['quantity'] == 'lambda_W_mK')
        cons = service.evaluate('internal_wall', self.rows(pid, '200'))
        fav = service.evaluate('internal_wall', self.rows(pid, '200'), value_scenario='favourable')
        self.assertEqual((cons['value_scenario'], fav['value_scenario']), ('conservative', 'favourable'))
        self.assertLess(Decimal(fav['result']['U']), Decimal(cons['result']['U']))
        self.assertEqual(fav['input_layers'][0]['value'], service.catalogue()['entries'][pid]['favourable_value'])
        cons = service.evaluate('external_wall', self.rows('EW-INSL-023', '180'))
        fav = service.evaluate('external_wall', self.rows('EW-INSL-023', '180'), value_scenario='favourable')
        self.assertEqual(cons['result']['U'], fav['result']['U'])
        with self.assertRaises(ThermalError):
            service.evaluate('external_wall', self.rows('EW-INSL-023', '180'), value_scenario='mid')

    def test_limit_and_command_accept_scenario(self):
        ok = {'schema_version': 'mas-thermal-limit/1.0', 'preset': 'custom', 'u_max_W_m2K': '0.24', 'boundary': 'exterior_air'}
        self.assertEqual(service.parse_limit({**ok, 'value_scenario': 'favourable'})['value_scenario'], 'favourable')
        with self.assertRaises(ThermalError):
            service.parse_limit({**ok, 'value_scenario': 'mid'})
        from thermal_r1 import routes
        command = {'schema_version': routes.COMMAND, 'preset': 'geg_anlage_7', 'u_max_W_m2K': None, 'value_scenario': 'favourable',
                   'components': [{'id': 'a', 'category': 'external_wall', 'boundary': None, 'layers': self.rows('EW-INSL-023', '180')}]}
        out = routes.evaluate_command(command)
        self.assertEqual((out['value_scenario'], out['results'][0]['value_scenario']), ('favourable', 'favourable'))
        with self.assertRaises(ThermalError):
            routes.parse_command({**command, 'value_scenario': 'mid'})

    def test_screen_records_scenario(self):
        bundle = OptimizationScreen.Bundle('0.24')
        bundle.thermal_limit = {**bundle.thermal_limit, 'value_scenario': 'favourable'}
        case = OptimizationScreen()
        reason, record = service.screen_candidate(bundle, case.candidate(), case.read_mm)
        self.assertIsNone(reason)
        self.assertEqual(record['value_scenario'], 'favourable')


class OriginalOnly(unittest.TestCase):
    """'original_only': no supplemented value is used; such a layer is not counted and U is an upper bound."""

    def rows(self, *pairs):
        return [{'canonical_slot_id': f's{i}', 'material_identity': {'permanent_object_id': pid, 'database_version': '2.2'},
                 'registered_thickness_mm': mm} for i, (pid, mm) in enumerate(pairs)]

    def test_supplemented_layer_not_counted(self):
        entries = service.catalogue()['entries']
        sup = next(k for k, v in sorted(entries.items()) if k.startswith('EW-') and v['status'] == 'supplemented' and v['quantity'] == 'lambda_W_mK')
        rows = self.rows(('EW-INSL-023', '180'), (sup, '20'))
        cons = service.evaluate('external_wall', rows)
        only = service.evaluate('external_wall', rows, value_scenario='original_only')
        alone = service.evaluate('external_wall', rows[:1])
        self.assertEqual(only['input_layers'][1]['status'], 'not_counted')
        self.assertEqual(only['result']['U'], alone['result']['U'])
        self.assertGreaterEqual(Decimal(only['result']['U']), Decimal(cons['result']['U']))
        self.assertEqual((only['value_basis'], only['not_counted_slots'], only['U_bound']), ('original_only', ['s1'], 'upper'))
        self.assertNotIn('U_bound', service.evaluate('external_wall', rows[:1], value_scenario='original_only'))

    def test_window_without_original_ug_has_no_u(self):
        entries = service.catalogue()['entries']
        sup = [k for k, v in sorted(entries.items()) if v['quantity'] == 'Ug_W_m2K' and v['status'] == 'supplemented']
        if sup:
            out = service.evaluate('window', self.rows((sup[0], '')), value_scenario='original_only')
            self.assertEqual((out['status'], out['missing_slots']), ('unavailable', ['s0']))

    def test_limit_accepts_original_only(self):
        ok = {'schema_version': 'mas-thermal-limit/1.0', 'preset': 'custom', 'u_max_W_m2K': '0.24', 'boundary': 'exterior_air'}
        self.assertEqual(service.parse_limit({**ok, 'value_scenario': 'original_only'})['value_scenario'], 'original_only')
