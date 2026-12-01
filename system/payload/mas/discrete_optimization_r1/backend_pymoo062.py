"""Lazy exact-version categorical Ask/Tell. No assessment or IO in iterations.

Primary API: anyoptimization/pymoo tag0.6.2, commit
217af1554f864ab9358d88eb883091adb78cb44a; core/mixed.py,
operators/{crossover/ux,mutation/rm}.py and algorithms/moo/nsga2.py.
"""
from __future__ import annotations
from .contracts import OptimizationError, finite_number, need, is_optional_component_search

PYMOO_VERSION = '0.6.2'


class Pymoo062AskTell:
    """Only categorical packet keys enter pymoo; no integer material encoding."""
    def __init__(self, *, bundle, budget):
        need(bundle.fixture_only is True or is_optional_component_search(bundle), 'FORMAL_SEARCH_RUNTIME_DISABLED')
        budget.validate()
        try:
            import numpy as np
            import pymoo
            from pymoo.algorithms.moo.nsga2 import NSGA2, binary_tournament
            from pymoo.core.mixed import MixedVariableMating, MixedVariableSampling, MixedVariableDuplicateElimination
            from pymoo.core.population import Population
            from pymoo.core.problem import Problem
            from pymoo.core.sampling import Sampling
            from pymoo.core.termination import NoTermination
            from pymoo.core.variable import Choice
            from pymoo.operators.crossover.ux import UX
            from pymoo.operators.mutation.rm import ChoiceRandomMutation
            from pymoo.operators.selection.tournament import TournamentSelection
            from pymoo.problems.static import StaticProblem
        except ImportError:
            raise OptimizationError('PYMOO_062_DEVELOPMENT_DEPENDENCY_UNAVAILABLE') from None
        need(pymoo.__version__ == PYMOO_VERSION, 'EXACT_PYMOO_062_REQUIRED')
        self._np, self._Population, self._StaticProblem = np, Population, StaticProblem
        self.bundle, self.budget, self.attempts = bundle, budget, 0
        backend = self
        baseline = bundle.record()['baseline_genome']

        class BoundedSampling(Sampling):
            def _do(self, problem, n_samples, random_state=None, **kwargs):
                count = min(n_samples, backend.remaining_attempts)
                if count == 0:
                    return []
                values = MixedVariableSampling()._do(problem, count, random_state=random_state)
                if baseline is not None:
                    values[0] = dict(baseline)
                backend.attempts += len(values)
                return values

        class BoundedCategoricalMating(MixedVariableMating):
            def do(self, problem, pop, n_offsprings, random_state=None, n_max_iterations=None, **kwargs):
                # Preserve tag0.6.2 InfillCriterion repair/dedup/merge ordering;
                # additionally stop immediately when the global raw-proposal
                # budget is spent, rather than spinning through empty infills.
                limit = self.n_max_iterations if n_max_iterations is None else n_max_iterations
                off, iterations = Population.empty(), 0
                while len(off) < n_offsprings and backend.remaining_attempts > 0 and iterations < limit:
                    raw = self._do(problem, pop, n_offsprings - len(off), random_state=random_state, **kwargs)
                    raw = self.repair(problem, raw, random_state=random_state, **kwargs)
                    raw = self.eliminate_duplicates.do(raw, pop, off)
                    raw = raw[:n_offsprings - len(off)]
                    off = Population.merge(off, raw)
                    iterations += 1
                return off

            def _do(self, problem, pop, n_offsprings, **kwargs):
                count = min(n_offsprings, backend.remaining_attempts)
                if count == 0:
                    return Population.empty()
                raw = super()._do(problem, pop, count, **kwargs)
                # Count before InfillCriterion removes within/between-generation duplicates.
                backend.attempts += len(raw)
                return raw

        self.problem = Problem(vars={slot: Choice(options=list(keys)) for slot, keys in bundle.choices.items()},
                               n_obj=2, n_ieq_constr=0, n_eq_constr=0)
        selection = TournamentSelection(func_comp=binary_tournament)
        mating = BoundedCategoricalMating(selection=selection, crossover={Choice: UX(prob=budget.crossover_probability)},
            mutation={Choice: ChoiceRandomMutation(prob=1.0, prob_var=1 / len(bundle.choices))},
            # Retain the official 0.6.2 per-call infill limit. The separate
            # cumulative raw-proposal budget still counts every internal retry.
            eliminate_duplicates=MixedVariableDuplicateElimination(), n_max_iterations=100)
        self.algorithm = NSGA2(pop_size=budget.population, sampling=BoundedSampling(), mating=mating,
                               eliminate_duplicates=MixedVariableDuplicateElimination())
        self.algorithm.setup(self.problem, seed=budget.seed, termination=NoTermination(), verbose=False,
                             tournament_type='comp_by_rank_and_crowding')

    @property
    def remaining_attempts(self):
        return max(0, self.budget.proposal_attempts - self.attempts)

    def ask(self):
        if self.remaining_attempts == 0:
            return []
        pop = self.algorithm.ask()
        if pop is None:
            return []
        # NumPy's Choice sampler yields np.str_. Restore the exact original
        # string representation, never coerce numeric/interpolated identifiers.
        genomes = [{slot: str(choice) if isinstance(choice, self._np.str_) else choice
                    for slot, choice in value.items()} for value in pop.get('X')]
        for value in genomes:
            self.bundle.validate_genome(value)
        return genomes

    def tell(self, accepted):
        """accepted contains only original Owner admitted (genome, F) pairs."""
        need(bool(accepted), 'NO_QUALIFIED_POPULATION_TO_TELL')
        genomes, values = zip(*accepted)
        for genome in genomes:
            self.bundle.validate_genome(genome)
        need(all(type(row) in (list, tuple) and len(row) == 2 and all(
            finite_number(value) for value in row) for row in values),
            'FINITE_EXACT_OWNER_OBJECTIVE_PAIR_REQUIRED')
        need(all(type(value) is not int or float(value) == value for row in values for value in row),
             'OWNER_TOTAL_NOT_EXACTLY_REPRESENTABLE_IN_PYMOO_F')
        pop = self._Population.new(X=[dict(value) for value in genomes])
        static = self._StaticProblem(self.problem, F=self._np.asarray(values, dtype=float))
        self.algorithm.evaluator.eval(static, pop)
        self.algorithm.tell(infills=pop)

    def replay_cycle(self, cycle):
        asked = self.ask()
        need(asked == cycle['asked_genomes'] and self.attempts == cycle['attempts_after_ask'],
             'OPTIMIZATION_PROPOSAL_REPLAY_MISMATCH')
        if cycle['told']:
            self.tell([(row['genome'], row['objectives']) for row in cycle['told']])

    def counters(self):
        return {'proposal_attempts': self.attempts,
                'pymoo_F_assignments': self.algorithm.evaluator.n_eval,
                'pymoo_generation': self.algorithm.n_gen}


# Robustness reference (thesis, 2026-11-26): uniform random sampling with the same Ask/Tell interface.
# Each ask() draws one population uniformly per slot from the same legal options; the first proposal of the
# first ask is the existing construction, as in NSGA-II's initial sampling. tell() learns nothing; dedup,
# thickness screen, evaluation and the distinct-combination limit stay in the engine, unchanged.
class RandomAskTell:
    def __init__(self, *, bundle, budget):
        need(bundle.fixture_only is True or is_optional_component_search(bundle), 'FORMAL_SEARCH_RUNTIME_DISABLED')
        budget.validate()
        import numpy as np
        self._np = np
        self.bundle, self.budget, self.attempts = bundle, budget, 0
        self._rng = np.random.default_rng(budget.seed)
        self._slots = [(slot, list(keys)) for slot, keys in bundle.choices.items()]
        self._baseline = bundle.record()['baseline_genome']
        self._asks = 0

    @property
    def remaining_attempts(self):
        return max(0, self.budget.proposal_attempts - self.attempts)

    def ask(self):
        count = min(self.budget.population, self.remaining_attempts)
        if count == 0:
            return []
        genomes = [{slot: keys[int(self._rng.integers(len(keys)))] for slot, keys in self._slots} for _ in range(count)]
        if self._asks == 0 and self._baseline is not None:
            genomes[0] = dict(self._baseline)
        self._asks += 1
        self.attempts += len(genomes)
        for value in genomes:
            self.bundle.validate_genome(value)
        return genomes

    def tell(self, accepted):
        need(bool(accepted), 'NO_QUALIFIED_POPULATION_TO_TELL')

    def replay_cycle(self, cycle):
        asked = self.ask()
        need(asked == cycle['asked_genomes'] and self.attempts == cycle['attempts_after_ask'],
             'OPTIMIZATION_PROPOSAL_REPLAY_MISMATCH')

    def counters(self):
        return {'proposal_attempts': self.attempts, 'pymoo_F_assignments': 0, 'pymoo_generation': self._asks}
