"""Synthetic boundary checks. No Owner, Store, native data or solver invocation."""
import unittest
from mas.discrete_optimization_r1.contracts import (OptimizationInputBundle, OptimizationError, INPUT_SCHEMA, ASSESSMENT_SCHEMA,
    Budget, digest, eligible_objectives)


def reference(name):
    return {'path': name, 'sha256': digest(name)}


def bundle_value():
    choices = []
    for name in ('material-A/thin', 'material-B/thick'):
        packet = {key: reference(key + name) for key in ('release_ref', 'physical_spec_ref', 'thickness_choice_ref',
            'env_profile_ref', 'eco_profile_ref', 'use_relation_ref', 'quantity_model_ref')}
        packet['material_identity'] = {'authority_namespace_id': 'fixture', 'permanent_object_id': name, 'option_version': 'fixture-v1'}
        choices.append({'option_id': name, 'packet': packet, 'packet_sha256': digest(packet)})
    return {'schema_version': INPUT_SCHEMA, 'fixture_only': True, 'mode_id': 'material_mode', 'component_instance_id': 'fixture-component',
        'frozen_bim_ref': reference('frozen'), 'assessment_context_ref': reference('context'), 'dependency_graph_ref': reference('dependency'),
        'background_input_ref': reference('background'), 'complete_required_background': True, 'background_affected_by_variable_slots': True,
        'variable_slots': [{'slot_instance_id': 'fixture-slot', 'legal_options': choices}], 'fixed_slots': [],
        'baseline_genome': {'fixture-slot': choices[0]['option_id']}}


def assessment(bundle, candidate, *, gwp=1.23456789, lcc=2.34567891):
    row = {'schema_version': ASSESSMENT_SCHEMA, 'candidate_key': candidate['candidate_key'], 'input_sha256': bundle.sha256,
        'component_instance_id': candidate['component_instance_id'], 'fixture_only': True, 'ENV_qualification': 'qualified',
        'ECO_qualification': 'qualified', 'constraint_status': 'passed', 'admission_status': 'accepted', 'whole_component_scope': True,
        'unrounded_owner_values': True, 'objective_units': ['kgCO2eq', 'EUR'], 'component_gwp_50y_kgco2e': gwp,
        'component_scoped_lcc_50y_eur': lcc}
    for key in ('environmental_result_ref','economic_result_ref','constraint_result_ref','admission_result_ref','event_set_ref'):
        row[key] = reference(key + candidate['candidate_key'])
    return row


class ContractTests(unittest.TestCase):
    def test_whole_packet_copy_and_immutable_fingerprint(self):
        value = bundle_value(); bundle = OptimizationInputBundle(value)
        value['variable_slots'][0]['legal_options'][0]['packet']['env_profile_ref']['sha256'] = '0'*64
        candidate = bundle.candidate({'fixture-slot': 'material-A/thin'})
        self.assertEqual(candidate['complete_option_packets']['fixture-slot']['packet_sha256'],
            digest(candidate['complete_option_packets']['fixture-slot']['packet']))
        self.assertFalse(candidate['optimizer_treats_background_as_constant'])

    def test_numeric_interpolation_is_not_a_category(self):
        bundle = OptimizationInputBundle(bundle_value())
        with self.assertRaises(OptimizationError):bundle.candidate({'fixture-slot': 0.5})

    def test_missing_background_and_other_mode_refuse(self):
        for key, value in (('mode_id','component_mode'), ('complete_required_background',False)):
            source = bundle_value(); source[key] = value
            with self.assertRaises(OptimizationError):OptimizationInputBundle(source)

    def test_owner_unrounded_totals_only_and_missing_LCC_has_no_penalty(self):
        bundle = OptimizationInputBundle(bundle_value()); candidate = bundle.candidate(bundle.record()['baseline_genome'])
        row = assessment(bundle,candidate)
        values,reasons = eligible_objectives(bundle,candidate,row)
        self.assertEqual(values,[1.23456789,2.34567891]); self.assertEqual(reasons,[])
        row['ECO_qualification'] = 'unavailable'; row['component_scoped_lcc_50y_eur'] = None
        values,reasons = eligible_objectives(bundle,candidate,row)
        self.assertIsNone(values); self.assertTrue(reasons)

    def test_input_fingerprint_is_a_read_only_original_bytes_property(self):
        bundle = OptimizationInputBundle(bundle_value())
        with self.assertRaises(AttributeError):
            bundle.sha256 = '0'*64

    def test_malformed_option_and_negative_seed_have_typed_refusals(self):
        source = bundle_value(); source['variable_slots'][0]['legal_options'] = [None]
        with self.assertRaises(OptimizationError):
            OptimizationInputBundle(source)
        with self.assertRaises(OptimizationError):
            Budget(seed=-1).validate()

    def test_nonrepresentable_integer_total_stays_diagnostic_without_rounded_F(self):
        bundle = OptimizationInputBundle(bundle_value()); candidate = bundle.candidate(bundle.record()['baseline_genome'])
        values, reasons = eligible_objectives(bundle, candidate, assessment(bundle, candidate, gwp=2**53+1))
        self.assertIsNone(values)
        self.assertIn('OWNER_TOTAL_NOT_EXACTLY_REPRESENTABLE_IN_PYMOO_F', reasons)


if __name__ == '__main__':unittest.main()
