"""Actual pinned pymoo0.6.2, synthetic categorical assessments only."""
import itertools
import unittest
from mas.discrete_optimization_r1.backend_pymoo062 import Pymoo062AskTell
from mas.discrete_optimization_r1.contracts import Budget, OptimizationError, OptimizationInputBundle, canonical, digest
from mas.discrete_optimization_r1.engine import OptimizationDriver
from mas.material_pipeline_r1.resources import ResourceLimits, SharedResourceBroker
from .test_contracts import bundle_value, assessment
from .test_engine import AssessmentOwnerFixture, JournalFixture, drive_until
import json


def categorical_bundle(counts):
    source = bundle_value()
    template = source['variable_slots'][0]['legal_options']
    source['variable_slots'], source['baseline_genome'] = [], {}
    for slot_index, count in enumerate(counts):
        name, choices = 'opaque-slot-' + str(slot_index), []
        for index in range(count):
            choice = json.loads(canonical(template[index % 2]))
            choice['option_id'] = 'opaque-material/' + str(slot_index) + '/choice-' + str(index)
            choice['packet']['material_identity']['permanent_object_id'] = choice['option_id']
            choice['packet_sha256'] = digest(choice['packet'])
            choices.append(choice)
        source['variable_slots'].append({'slot_instance_id': name, 'legal_options': choices})
        source['baseline_genome'][name] = choices[0]['option_id']
    return OptimizationInputBundle(source)


class Pymoo062Tests(unittest.TestCase):
    def test_fixed_slot_is_not_a_gene_and_dependency_sensitive_background_is_not_constant(self):
        from .test_contracts import reference
        source = bundle_value()
        source['fixed_slots'] = [{'slot_instance_id': 'fixed-background-slot', 'option_ref': reference('fixed-option')}]
        bundle = OptimizationInputBundle(source)
        backend = Pymoo062AskTell(bundle=bundle, budget=Budget(population=2))
        self.assertEqual(set(backend.problem.vars), {'fixture-slot'})
        for genome in backend.ask():
            candidate = bundle.candidate(genome)
            self.assertEqual(candidate['fixed_slots'], source['fixed_slots'])
            self.assertFalse(candidate['optimizer_treats_background_as_constant'])

    def test_exact_Choice_operators_rank_crowding_and_internal_duplicates_are_budgeted(self):
        bundle = categorical_bundle((2,))
        backend = Pymoo062AskTell(bundle=bundle, budget=Budget(population=8, proposal_attempts=11))
        rows = backend.ask()
        self.assertEqual(backend.attempts, 8)  # Includes initial sample duplicates.
        backend.tell([(row, [1.123456789, 2.987654321]) for row in rows])
        self.assertEqual(backend.algorithm.tournament_type, 'comp_by_rank_and_crowding')
        self.assertEqual(backend.algorithm.mating.selection.__class__.__name__, 'TournamentSelection')
        self.assertTrue(all(item.__class__.__name__ == 'Choice' for item in backend.problem.vars.values()))
        self.assertEqual(backend.ask(), [])  # Existing two categories fill all legal possibilities.
        self.assertEqual(backend.attempts, 11)  # Three internal repeated offspring still count.
        self.assertEqual(backend.counters()['pymoo_F_assignments'], len(rows))

    def test_small_categorical_frontier_matches_exhaustive_fixture_at_three_seeds(self):
        bundle = categorical_bundle((3, 2))
        def policy(input_bundle, candidate):
            x, y = [int(value.rsplit('-', 1)[1]) for value in candidate['genome'].values()]
            return assessment(input_bundle, candidate, gwp=(x + 1) * (y + 1), lcc=(3 - x) * (2 - y))
        possible = {(float((x+1)*(y+1)), float((3-x)*(2-y))) for x,y in itertools.product(range(3),range(2))}
        expected = {values for values in possible if not any(all(a <= b for a,b in zip(other,values))
            and any(a < b for a,b in zip(other,values)) for other in possible)}
        for seed in (1, 42, 2026):
            with self.subTest(seed=seed), SharedResourceBroker(ResourceLimits(workers=1, queue=2)) as broker:
                journal, owner = JournalFixture(), AssessmentOwnerFixture(policy=policy)
                driver = OptimizationDriver._fixture(broker=broker, assessment_owner=owner, journal=journal)
                run = driver.start_fixture(request_id='pymoo-frontier-' + str(seed), bundle=bundle,
                    budget=Budget(population=64, seed=seed, generations=3, distinct_evaluations=20, proposal_attempts=256))['run_id']
                state = drive_until(driver, run, lambda row: row['status'] in ('budget_exhausted', 'proposal_space_exhausted'))['checkpoint']
                found = {tuple(state['archive'][key]['objectives']) for key in state['frontier_candidate_keys']}
                self.assertEqual(found, expected)
                self.assertEqual(len(owner.calls), 6)
                self.assertEqual(len(set(owner.calls)), 6)
                self.assertLessEqual(state['proposal_attempts'], 256)

    def test_three_real_generations_and_exact_journal_replay_without_Owner_recalculation(self):
        bundle = categorical_bundle((3, 3, 3, 3))
        for seed in (1, 42, 2026):
            with self.subTest(seed=seed), SharedResourceBroker(ResourceLimits(workers=1, queue=2)) as broker:
                owner, journal = AssessmentOwnerFixture(), JournalFixture()
                driver = OptimizationDriver._fixture(broker=broker, assessment_owner=owner, journal=journal)
                run = driver.start_fixture(request_id='pymoo-replay-' + str(seed), bundle=bundle,
                    budget=Budget(population=8, seed=seed, generations=3, distinct_evaluations=50, proposal_attempts=200))['run_id']
                drive_until(driver, run, lambda row: row['generations_completed'] == 1)
                driver.pause_fixture(run, request_id='pause')
                before = list(owner.calls)
                resumed = OptimizationDriver._fixture(broker=broker, assessment_owner=owner, journal=journal)
                resumed.read(run)
                self.assertEqual(before, owner.calls)
                resumed.resume_fixture(run, request_id='explicit-resume')
                state = drive_until(resumed, run, lambda row: row['status'] == 'budget_exhausted')['checkpoint']
                self.assertEqual(state['generations_completed'], 3)
                self.assertEqual(len(set(owner.calls)), len(owner.calls))
                self.assertEqual(state['distinct_evaluations'], len(owner.calls))
                self.assertEqual(state['backend_counters']['pymoo_F_assignments'], sum(len(row['told']) for row in state['cycles']))
                replay = Pymoo062AskTell(bundle=bundle, budget=Budget(**state['initial_budget']))
                for cycle in state['cycles']:
                    replay.replay_cycle(cycle)
                self.assertEqual(replay.counters(), state['backend_counters'])
                self.assertEqual(state['proposal_attempts'], replay.attempts)
                self.assertFalse(state['formal_search_runtime_enabled'])

    def test_default_backend_refuses_nonfixture_and_never_tells_nan_or_incomplete_F(self):
        source = bundle_value(); source['fixture_only'] = False
        with self.assertRaisesRegex(OptimizationError, 'FORMAL_SEARCH_RUNTIME_DISABLED'):
            Pymoo062AskTell(bundle=OptimizationInputBundle(source), budget=Budget())
        backend = Pymoo062AskTell(bundle=categorical_bundle((2,)), budget=Budget(population=2))
        genome = backend.ask()[0]
        for values in ([float('nan'), 1], [1, float('inf')], [1]):
            with self.assertRaises(OptimizationError):
                backend.tell([(genome, values)])
        self.assertEqual(backend.counters()['pymoo_F_assignments'], 0)


if __name__ == '__main__':
    unittest.main()
