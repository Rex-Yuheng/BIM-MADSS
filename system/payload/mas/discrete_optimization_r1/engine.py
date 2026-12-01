"""Explicit injected Ask/Tell coordinator; formal search remains disabled.

No Store, thread, executor, cache or connection is constructed. The fixture
factory enables synthetic checks; the Owner port enables the explicit external-wall
example. Public routine start cannot be
activated by a caller flag. GET/reconnect/report uses read, which never creates
a backend, asks, assesses, tells or appends a checkpoint.
"""
from __future__ import annotations
import json
from math import prod
import threading
from .contracts import Budget, OptimizationInputBundle, OptimizationError, OriginalBatchFailure, canonical, digest, eligible_objectives, need, text, uses_initial_installation, objective_keys, thickness_passes, is_external_wall_example, is_component_optimization, is_optional_component_search, thermal_screen
from .backend_pymoo062 import Pymoo062AskTell, RandomAskTell
from .contracts import USER_STOP_AT_CANDIDATE_BOUNDARY

CHECKPOINT_SCHEMA = 'mas-discrete-optimization-checkpoint/1.0'
INITIAL_CHECKPOINT_SCHEMA = 'mas-discrete-optimization-checkpoint/2.0'
TERMINAL = frozenset({'cancelled', 'budget_exhausted', 'proposal_space_exhausted', 'failed'})
BUSY_CODES = frozenset({'PATH_A_PRIORITY_ACTIVE', 'BACKGROUND_QUEUE_FULL', 'RESOURCE_BROKER_CLOSED'})


def detached(value):
    return json.loads(canonical(value))


class OptimizationDriver:
    def __init__(self, *, broker, assessment_owner, journal, backend_factory=Pymoo062AskTell):
        need(broker is not None and assessment_owner is not None and journal is not None,
             'EXPLICIT_SHARED_BROKER_AND_ORIGINAL_OWNER_PORTS_REQUIRED')
        self.broker, self.assessment_owner, self.journal = broker, assessment_owner, journal
        self.backend_factory = backend_factory
        self._fixture_enabled = False
        self._example_enabled = False
        self._component_enabled = False
        self._caller_thread = threading.get_ident()
        self._backends, self._futures = {}, {}
        # Ephemeral knowledge applies only to this coordinator's synchronously
        # refused submissions. A saved pre-dispatch record in a new process is
        # ambiguous: an old submit may have succeeded before its Store CAS.
        self._known_undispatched = set()

    @classmethod
    def _fixture(cls, **ports):
        need(getattr(ports.get('assessment_owner'), 'fixture_only', False) is True
             and getattr(ports.get('journal'), 'fixture_only', False) is True,
             'EXPLICIT_SYNTHETIC_OWNER_AND_JOURNAL_REQUIRED')
        driver = cls(**ports)
        driver._fixture_enabled = True
        return driver

    def start(self, **command):
        raise OptimizationError('FORMAL_SEARCH_RUNTIME_DISABLED')

    def _fixture_actor(self):
        need(self._fixture_enabled or self._example_enabled or self._component_enabled, 'FORMAL_SEARCH_RUNTIME_DISABLED')
        need(threading.get_ident() == self._caller_thread, 'ORIGINAL_OPTIMIZATION_CALLER_THREAD_REQUIRED')

    def read(self, run_id):
        """GET-safe persisted read: no backend, Owner assessment or append."""
        text(run_id)
        return self._load(run_id)

    def _load_for_mutation(self, run_id):
        envelope=self._load(run_id);state=envelope['checkpoint']
        need((self._fixture_enabled and state['fixture_only'] is True) or
            (self._example_enabled and state['fixture_only'] is False and
             state.get('execution_scope')=='external_wall_example' and
             state['input_bundle'].get('execution_scope')=='external_wall_example' and
             state['input_bundle'].get('component_category')=='external_wall' and
             uses_initial_installation(OptimizationInputBundle(state['input_bundle']))) or
            (self._component_enabled and state['fixture_only'] is False
             and state.get('execution_scope')==state['input_bundle'].get('execution_scope')=='component'
             and uses_initial_installation(OptimizationInputBundle(state['input_bundle']))),
            'EXACT_ENABLED_OPTIMIZATION_SCOPE_REQUIRED')
        return envelope

    def _load(self, run_id):
        row = detached(self.broker.writer_call(self.journal.read, run_id))
        need(row.get('run_id') == run_id and type(row.get('revision')) is int and row['revision'] >= 0,
             'EXACT_ORIGINAL_JOURNAL_ENVELOPE_REQUIRED')
        state = row.get('checkpoint')
        need(type(state) is dict and state.get('schema_version') in (CHECKPOINT_SCHEMA, INITIAL_CHECKPOINT_SCHEMA),
             'VERSIONED_OPTIMIZATION_CHECKPOINT_REQUIRED')
        bundle = OptimizationInputBundle(state['input_bundle'])
        need(state['schema_version'] == (INITIAL_CHECKPOINT_SCHEMA if uses_initial_installation(bundle) else CHECKPOINT_SCHEMA),
             'OPTIMIZATION_CHECKPOINT_OBJECTIVE_VERSION_MISMATCH')
        if uses_initial_installation(bundle):
            need(state.get('objective_definition_ref') == state['input_bundle']['objective_definition_ref']
                and state.get('objectives') == list(objective_keys(bundle)),
                'OPTIMIZATION_CHECKPOINT_OBJECTIVE_BINDING_MISMATCH')
        need(bundle.sha256 == state['input_sha256'] and state.get('formal_search_runtime_enabled') is False
             and state.get('scientific_runtime_qualification_conferred') is False,
             'FROZEN_OPTIMIZATION_CHECKPOINT_BINDING_MISMATCH')
        return row

    def _save(self, envelope, state, event_type, **details):
        run_id = envelope['run_id']
        event = {'schema_version': 'mas-discrete-optimization-event/1.0',
                 'event_type': 'optimization_cancelled' if state['status'] == 'cancelled' else 'optimization_' + event_type,
                 'input_sha256': state['input_sha256'], 'details': details}
        if state['schema_version'] == INITIAL_CHECKPOINT_SCHEMA:
            event.update(schema_version='mas-discrete-optimization-event/1.1',
                objective_definition_ref=state['objective_definition_ref'])
        try:
            result = detached(self.broker.writer_call(self.journal.append, run_id, envelope['revision'],
                                                      detached(state), detached(event)))
            need(type(result) is dict and result.get('run_id') == run_id and
                 type(result.get('revision')) is int and result['revision'] > envelope['revision'] and
                 result.get('checkpoint') == state, 'ORIGINAL_JOURNAL_REVISION_ADVANCE_REQUIRED')
        except BaseException:
            # A failed CAS may leave volatile Ask/Tell ahead of the committed
            # journal. Reconstruct it from that journal on the next mutation.
            self._backends.pop(run_id, None)
            raise
        return result

    def start_fixture(self, *, request_id, bundle, budget=Budget()):
        self._fixture_actor()
        text(request_id)
        need(isinstance(bundle, OptimizationInputBundle) and bundle.fixture_only,
             'EXPLICIT_SYNTHETIC_OPTIMIZATION_INPUT_REQUIRED')
        return self._start_run(request_id=request_id,bundle=bundle,budget=budget)

    def start_external_wall_example(self, *, request_id, bundle, budget=Budget()):
        self._fixture_actor()
        need(self._example_enabled and not bundle.fixture_only and is_external_wall_example(bundle),
             'EXPLICIT_EXTERNAL_WALL_EXAMPLE_ENTRY_REQUIRED')
        from unified_assessment_r1.optimization_batch import OriginalAssessmentBatchPort
        from material_pipeline_integration_r1.journal import OriginalStoreOptimizationJournal
        need(type(self.assessment_owner) is OriginalAssessmentBatchPort
            and type(self.journal) is OriginalStoreOptimizationJournal
            and self.broker is self.assessment_owner.broker
            and self.journal.entry is self.assessment_owner.owner.entry,
            'EXAMPLE_GENUINE_ORIGINAL_OWNER_JOURNAL_REQUIRED')
        self.journal._guard()
        self.assessment_owner.validate_example_input(bundle)
        return self._start_run(request_id=request_id,bundle=bundle,budget=budget)

    def tick_external_wall_example(self, run_id):
        need(self._example_enabled,'EXPLICIT_EXTERNAL_WALL_EXAMPLE_ENTRY_REQUIRED')
        state=self._load(run_id)['checkpoint']
        need(state.get('execution_scope')=='external_wall_example' and state['fixture_only'] is False,
             'EXACT_EXTERNAL_WALL_EXAMPLE_RUN_REQUIRED')
        return self.tick_fixture(run_id)

    def start_component_optimization(self, *, request_id, bundle, budget=Budget()):
        self._fixture_actor()
        need(self._component_enabled and not bundle.fixture_only and is_component_optimization(bundle),
             'EXPLICIT_COMPONENT_OPTIMIZATION_ENTRY_REQUIRED')
        from unified_assessment_r1.optimization_batch import OriginalAssessmentBatchPort
        from material_pipeline_integration_r1.journal import OriginalStoreOptimizationJournal
        need(type(self.assessment_owner) is OriginalAssessmentBatchPort
            and type(self.journal) is OriginalStoreOptimizationJournal
            and self.broker is self.assessment_owner.broker
            and self.journal.entry is self.assessment_owner.owner.entry,
            'COMPONENT_GENUINE_ORIGINAL_OWNER_JOURNAL_REQUIRED')
        self.journal._guard()
        self.assessment_owner.validate_component_input(bundle)
        return self._start_run(request_id=request_id,bundle=bundle,budget=budget)

    def tick_component_optimization(self, run_id):
        need(self._component_enabled,'EXPLICIT_COMPONENT_OPTIMIZATION_ENTRY_REQUIRED')
        state=self._load(run_id)['checkpoint']
        need(state.get('execution_scope')=='component' and state['fixture_only'] is False,
             'EXACT_COMPONENT_OPTIMIZATION_RUN_REQUIRED')
        return self.tick_fixture(run_id)

    def _start_run(self, *, request_id, bundle, budget):
        text(request_id)
        budget.validate()
        start_hash = digest({'input_sha256': bundle.sha256, 'budget': budget.record()})
        state = {'schema_version': INITIAL_CHECKPOINT_SCHEMA if uses_initial_installation(bundle) else CHECKPOINT_SCHEMA, 'fixture_only': bundle.fixture_only,
            'formal_search_runtime_enabled': False, 'scientific_runtime_qualification_conferred': False,
            'input_sha256': bundle.sha256, 'input_bundle': bundle.record(), 'start_request_sha256': start_hash,
            'initial_budget': budget.record(), 'budget': budget.record(), 'status': 'queued',
            'proposal_attempts': 0, 'distinct_evaluations': 0, 'generations_completed': 0,
            'backend_counters': {'proposal_attempts': 0, 'pymoo_F_assignments': 0, 'pymoo_generation': None},
            'archive': {}, 'frontier_candidate_keys': [], 'cycles': [], 'pending': None,
            'deferred_cycle_index': None, 'control_requests': {}, 'stop_reason': None,
            'conclusion_ceiling': 'observed_fixture_frontier_only_no_global_optimum_or_infeasibility_proof'}
        if is_external_wall_example(bundle):
            state.update(execution_scope='external_wall_example',
                conclusion_ceiling='external_wall_research_example_no_selection_or_global_optimum_claim')
        elif is_component_optimization(bundle):
            state.update(execution_scope='component',
                conclusion_ceiling='selected_catalogue_component_screening_no_selection_or_global_optimum_claim')
        if uses_initial_installation(bundle):
            state.update(objective_definition_ref=state['input_bundle']['objective_definition_ref'], objectives=list(objective_keys(bundle)))
        row = detached(self.broker.writer_call(self.journal.create_once, request_id, bundle.sha256, state))
        need(row.get('checkpoint', {}).get('start_request_sha256') == start_hash,
             'OPTIMIZATION_REQUEST_ID_CONFLICT')
        return self._load(row['run_id'])

    @staticmethod
    def _budget_reason(state):
        if state.get('execution_scope') in ('external_wall_example','component'):
            pending=len((state.get('pending') or {}).get('candidates',[]))
            if len(state['archive'])+pending >= state['budget']['distinct_evaluations']:
                return 'distinct_combinations'
        for counter, key in (('proposal_attempts', 'proposal_attempts'),
                             ('distinct_evaluations', 'distinct_evaluations'),
                             ('generations_completed', 'generations')):
            if state[counter] >= state['budget'][key]:
                return key
        return None

    @staticmethod
    def _frozen_space_settled(state, bundle):
        archive = state['archive']
        cardinality = prod(len(row['legal_options']) for row in state['input_bundle']['variable_slots'])
        if state['deferred_cycle_index'] is not None or len(archive) != cardinality:
            return False
        for key, row in archive.items():
            genome = row['genome']
            bundle.validate_genome(genome)
            need(key == digest({'input_sha256': bundle.sha256, 'genome': genome}),
                 'OPTIMIZATION_ARCHIVE_GENOME_IDENTITY_MISMATCH')
            if not (row['entered_search'] if row['objectives'] is not None else row['reasons']):
                return False
        return True

    def _backend(self, envelope):
        run_id, state = envelope['run_id'], envelope['checkpoint']
        if run_id not in self._backends:
            initial = Budget(**state['initial_budget'])
            # Robustness reference: a run started with algorithm 'random' samples uniformly instead of NSGA-II.
            factory = RandomAskTell if initial.algorithm == 'random' else self.backend_factory
            backend = factory(bundle=OptimizationInputBundle(state['input_bundle']), budget=initial)
            for cycle in state['cycles']:
                backend.budget = Budget(**cycle['budget_at_ask'])
                backend.replay_cycle(cycle)
            if state['pending'] is not None:
                cycle = state['pending']['cycle']
                backend.budget = Budget(**cycle['budget_at_ask'])
                backend.replay_cycle(cycle)
            need(backend.attempts == state['proposal_attempts'], 'OPTIMIZATION_COUNTER_REPLAY_MISMATCH')
            backend.budget = Budget(**state['budget'])
            self._backends[run_id] = backend
        return self._backends[run_id]

    def tick_fixture(self, run_id):
        """One explicit caller scheduling/settlement step; never a GET action."""
        self._fixture_actor()
        envelope = self._load_for_mutation(run_id)
        state = envelope['checkpoint']
        if state['status'] in TERMINAL or state['status'] == 'paused_user':
            return envelope
        if state['pending'] is not None:
            future = self._futures.get(run_id)
            if future is not None:
                if not future.done():
                    return envelope
                if future.cancelled():
                    return self._settle(envelope, [], cancelled_before_execution=True)
                try:
                    rows = future.result()
                except OriginalBatchFailure as error:
                    stopping = (state['status'] == 'cancel_requested' and error.code == USER_STOP_AT_CANDIDATE_BOUNDARY)
                    if error.phase == 'before_owner_claim' or stopping:
                        try:
                            outcome = self._read_pending(state)
                        except (ValueError, RuntimeError, OSError):
                            outcome = None
                        if type(outcome) is dict and outcome.get('reason_code') == error.code:
                            before_claim = outcome.get('status') == 'refused_before_claim'
                            saved_stop = (stopping and outcome.get('status') in ('terminal_partial', 'terminal_no_result')
                                          and outcome.get('original_terminal_ref') is not None
                                          and outcome.get('failed_candidate_execution_started') is False)
                            if before_claim or saved_stop:
                                return self._record_batch_failure(envelope, outcome, before_claim=before_claim)
                    return self._unknown_pending(envelope,error.code,phase=error.phase)
                except Exception as error:
                    return self._unknown_pending(envelope, getattr(error, 'code', None)
                                                 or 'OWNER_BATCH_RESPONSE_UNKNOWN')
                return self._settle(envelope, rows)
            if state['pending']['dispatch_state'] == 'not_submitted' and run_id in self._known_undispatched:
                if state['status'] == 'cancel_requested':
                    return self._settle(envelope, [], cancelled_before_execution=True)
                if state['status'] == 'pause_requested':
                    state['status'] = 'paused_user'
                    return self._save(envelope, state, 'paused_before_dispatch')
                return self._dispatch(envelope)
            if not state['pending'].get('owner_disposition_required'):
                state['pending']['owner_disposition_required'] = True
                if state['status'] not in ('cancel_requested', 'pause_requested'):
                    state['status'] = 'paused_owner_disposition'
                return self._save(envelope, state, 'owner_disposition_required')
            return envelope
        if state['status'] == 'cancel_requested':
            state['status'] = 'cancelled'
            return self._save(envelope, state, 'cancelled_without_pending')
        if self.broker.path_a_active:
            if state['status'] != 'paused_path_a':
                state['status'] = 'paused_path_a'
                return self._save(envelope, state, 'path_a_priority_pause')
            return envelope
        reason = self._budget_reason(state)
        if reason:
            state['status'], state['stop_reason'] = 'budget_exhausted', reason
            return self._save(envelope, state, 'budget_exhausted', budget=reason)
        bundle = OptimizationInputBundle(state['input_bundle'])
        if state.get('execution_scope') in ('external_wall_example', 'component') and self._frozen_space_settled(state, bundle):
            state['status'], state['stop_reason'] = 'proposal_space_exhausted', 'all_frozen_combinations_settled'
            return self._save(envelope, state, 'proposal_space_exhausted', combinations=len(state['archive']))
        backend = self._backend(envelope)
        genomes = backend.ask()
        state['proposal_attempts'] = backend.attempts
        state['backend_counters'] = backend.counters()
        cycle = {'asked_genomes': detached(genomes), 'attempts_after_ask': backend.attempts,
                 'budget_at_ask': detached(state['budget']), 'told': []}
        if not genomes:
            state['cycles'].append(cycle)
            reason = self._budget_reason(state)
            state['status'] = 'budget_exhausted' if reason else 'proposal_space_exhausted'
            state['stop_reason'] = reason or 'no_more_proposals_observed_not_proof_of_infeasibility'
            return self._save(envelope, state, 'empty_ask_observed')
        candidates, local_seen = [], set()
        design_total = state['input_bundle'].get('candidate_quantity_method_ref') is not None
        remaining = state['budget']['distinct_evaluations'] - state['distinct_evaluations']
        for genome in genomes:
            candidate = bundle.candidate(genome)
            key = candidate['candidate_key']
            if key in state['archive'] or key in local_seen:
                continue
            if is_optional_component_search(bundle) and len(state['archive'])+len(candidates) >= state['budget']['distinct_evaluations']:
                break
            local_seen.add(key)
            if (design_total or is_optional_component_search(bundle)) and not thickness_passes(candidate['thickness_dimensions']):
                state['archive'][key]={'genome':candidate['genome'],'objectives':None,'owner_assessment':None,
                    'reasons':['COMPONENT_TOTAL_THICKNESS_OUTSIDE_BOUNDS' if candidate['thickness_dimensions'].get('within_total_thickness_bounds') is not None else 'FROZEN_COMPONENT_TOTAL_THICKNESS_MISMATCH'],'entered_search':False,
                    'structural_proposal_rejection':True,'constraint_owner_decision_created':False}
                continue
            if bundle.thermal_limit is not None:
                # Experimental maximum-U constraint (V2.1): excluded before any Owner evaluation.
                thermal_reason, thermal_record = thermal_screen(bundle, candidate)
                if thermal_reason:
                    state['archive'][key]={'genome':candidate['genome'],'objectives':None,'owner_assessment':None,
                        'reasons':[thermal_reason],'entered_search':False,'structural_proposal_rejection':True,
                        'constraint_owner_decision_created':False,'thermal_screen':thermal_record}
                    continue
            if len(candidates) < remaining:
                candidates.append(candidate)
        batch_id = digest({'run_id': run_id, 'input_sha256': bundle.sha256, 'cycle': len(state['cycles']),
                           'candidate_keys': [row['candidate_key'] for row in candidates]})
        state['pending'] = {'batch_id': batch_id, 'candidates': candidates, 'cycle': cycle,
                            'dispatch_state': 'not_submitted', 'evaluation_counted': False}
        state['status'] = 'running'
        envelope = self._save(envelope, state, 'proposals_persisted', batch_id=batch_id,
                              attempted=backend.attempts, distinct_new=len(candidates))
        self._known_undispatched.add(run_id)
        return self._dispatch(envelope) if candidates else self._settle(envelope, [])

    def _dispatch(self, envelope):
        state, run_id = envelope['checkpoint'], envelope['run_id']
        pending = state['pending']
        if self.broker.path_a_active:
            state['status'] = 'paused_path_a'
            return self._save(envelope, state, 'path_a_priority_before_dispatch')
        self._known_undispatched.discard(run_id)
        try:
            future = self.broker.submit_background(self.assessment_owner.evaluate_batch,
                batch_id=pending['batch_id'], input_bundle=OptimizationInputBundle(state['input_bundle']),
                candidates=detached(pending['candidates']))
        except Exception as error:
            code = getattr(error, 'code', None)
            if code not in BUSY_CODES:
                raise
            self._known_undispatched.add(run_id)
            state['status'] = 'paused_path_a' if code == 'PATH_A_PRIORITY_ACTIVE' else 'paused_resource'
            return self._save(envelope, state, 'shared_broker_refused_dispatch', code=code)
        self._futures[run_id] = future
        pending['dispatch_state'] = 'submitted'
        if not pending['evaluation_counted']:
            state['distinct_evaluations'] += len(pending['candidates'])
            pending['evaluation_counted'] = True
        return self._save(envelope, state, 'owner_batch_dispatched', batch_id=pending['batch_id'])

    def _read_pending(self, state):
        pending = state['pending']
        return self.assessment_owner.read_completed(batch_id=pending['batch_id'],
            input_bundle=OptimizationInputBundle(state['input_bundle']), candidates=detached(pending['candidates']))

    def continue_failed_reference(self, run_id):
        """Explicit recovery of a terminal display failure within the same pending solver cycle."""
        self._fixture_actor()
        envelope = self._load_for_mutation(run_id)
        state = envelope['checkpoint']
        pending = state.get('pending') or {}
        if (not self._component_enabled or state['status'] != 'paused_owner_disposition'
                or run_id in self._futures or not pending.get('evaluation_counted')
                or 'reference_continuation' in pending):
            return None
        outcome = self._read_pending(state)
        if (outcome.get('status') != 'terminal_no_result'
                or outcome.get('reason_code') != 'CANDIDATE_DESIGN_INPUT_BINDING_OR_VALUES_CHANGED'
                or not outcome.get('original_terminal_ref')):
            return None
        key, proof = self.assessment_owner.prepare_reference_continuation(
            pending['batch_id'], OptimizationInputBundle(state['input_bundle']), pending['candidates'])
        need(proof['original_terminal_ref'] == outcome['original_terminal_ref']
             and proof['original_batch_id'] == pending['batch_id'] and digest(proof) == key,
             'REFERENCE_CONTINUATION_ORIGINAL_BATCH_REQUIRED')
        state['pending'] = {'batch_id':key,'candidates':pending['candidates'],'cycle':pending['cycle'],
                            'evaluation_counted':True,'dispatch_state':'not_submitted','reference_continuation':proof}
        state['status'] = 'running'
        envelope = self._save(envelope, state, 'reference_continuation_prepared',
                              original_batch_id=proof['original_batch_id'], batch_id=key)
        self._known_undispatched.add(run_id)
        return self._dispatch(envelope)

    def recover_pending_fixture(self, run_id):
        """Explicit original Owner readback only; unknown never re-evaluates."""
        self._fixture_actor()
        envelope = self._load_for_mutation(run_id)
        state = envelope['checkpoint']
        if state['pending'] is None or run_id in self._futures:
            return envelope
        pending = state['pending']
        outcome = self._read_pending(state)
        need(type(outcome) is dict, 'EXACT_ORIGINAL_OWNER_DISPOSITION_REQUIRED')
        if outcome.get('status') == 'refused_before_claim':
            return self._record_batch_failure(envelope,outcome,before_claim=True)
        if outcome.get('status') == 'terminal_partial' or (outcome.get('status') == 'terminal_no_result'
                and outcome.get('original_terminal_ref')):
            return self._record_batch_failure(envelope,outcome,before_claim=False)
        if outcome.get('status') == 'terminal_no_result':
            code = text(outcome.get('reason_code'), 'EXACT_ORIGINAL_OWNER_TERMINAL_REASON_REQUIRED')
            return self._fail_pending(envelope, code, owner_disposition=outcome)
        if outcome.get('status') != 'completed':
            if state['status'] in ('cancel_requested', 'pause_requested'):
                return envelope
            state['status'] = 'paused_owner_disposition'
            return self._save(envelope, state, 'owner_disposition_still_unknown')
        if not pending['evaluation_counted']:
            state['distinct_evaluations'] += len(pending['candidates'])
            pending['evaluation_counted'] = True
        return self._settle(envelope, outcome.get('assessments'))

    def _unknown_pending(self, envelope, code, *, phase='transport_response_unknown'):
        # An exception says nothing about the original Owner's commit. Keep the
        # exact saved batch/candidates/cycle for read_completed, never re-submit.
        state, run_id = envelope['checkpoint'], envelope['run_id']
        pending = state['pending']
        pending['owner_disposition_required'] = True
        pending['delivery_state'] = 'unknown'
        pending['delivery_error_code'] = str(code)
        pending['delivery_phase'] = phase
        if state['status'] not in ('cancel_requested', 'pause_requested'):
            state['status'] = 'paused_owner_disposition'
        result = self._save(envelope, state, 'owner_batch_delivery_unknown',
                            batch_id=pending['batch_id'], code=str(code))
        self._futures.pop(run_id, None)
        self._known_undispatched.discard(run_id)
        return result

    def _record_batch_failure(self, envelope, outcome, *, before_claim):
        state, run_id = envelope['checkpoint'], envelope['run_id']
        pending = state['pending']
        rows = outcome['assessments']
        candidates = pending['candidates']
        code = text(outcome.get('reason_code'),'EXACT_ORIGINAL_OWNER_TERMINAL_REASON_REQUIRED')
        need(type(rows) is list and len(rows) <= len(candidates)
            and [row['candidate_key'] for row in rows] == [row['candidate_key'] for row in candidates[:len(rows)]]
            and (not before_claim or not rows),'EXACT_ORIGINAL_PARTIAL_BATCH_MEMBERSHIP_REQUIRED')
        if rows:
            bundle = OptimizationInputBundle(state['input_bundle'])
            for candidate,row in zip(candidates,rows):
                self._archive_assessment(state,bundle,candidate,row)
        if not pending['evaluation_counted']:
            state['distinct_evaluations'] += len(candidates)
        failed_key = outcome['failed_candidate_key']
        failed_count = int(outcome['failed_candidate_execution_started'])
        failure = {'batch_id':pending['batch_id'],'candidate_count':len(candidates),
            'reason_code':code,'phase':'before_owner_claim' if before_claim else 'after_owner_claim',
            'owner_disposition':'not_claimed' if before_claim else 'failed',
            'completed_candidate_count':len(rows),'failed_candidate_key':failed_key,
            'execution_failed_candidate_count':failed_count,
            'not_executed_candidate_count':len(candidates)-len(rows)-failed_count,
            'original_terminal_ref':outcome['original_terminal_ref']}
        state['last_batch_failure'] = failure
        state['pending'] = None
        state['status'] = 'cancelled' if state['status'] == 'cancel_requested' else 'failed'
        state['stop_reason'] = code
        result = self._save(envelope,state,'owner_batch_unavailable_no_retry',original_owner_disposition=failure)
        self._futures.pop(run_id,None)
        self._known_undispatched.discard(run_id)
        self._backends.pop(run_id,None)
        return result

    def _fail_pending(self, envelope, code, *, owner_disposition=None):
        state = envelope['checkpoint']
        pending = state['pending']
        if not pending['evaluation_counted']:
            state['distinct_evaluations'] += len(pending['candidates'])
            pending['evaluation_counted'] = True
        for candidate in pending['candidates']:
            state['archive'][candidate['candidate_key']] = {'genome': candidate['genome'], 'objectives': None,
                'owner_assessment': None, 'reasons': [str(code)], 'entered_search': False}
        state['cycles'].append(pending['cycle'])
        terminal = 'cancelled' if state['status'] == 'cancel_requested' else 'failed'
        state['pending'], state['status'], state['stop_reason'] = None, terminal, str(code)
        result = self._save(envelope, state, 'owner_batch_unavailable_no_retry', code=str(code),
                            original_owner_disposition=detached(owner_disposition))
        self._futures.pop(envelope['run_id'], None)
        self._known_undispatched.discard(envelope['run_id'])
        return result

    def _settle(self, envelope, rows, *, cancelled_before_execution=False):
        state, run_id = envelope['checkpoint'], envelope['run_id']
        pending = state['pending']
        bundle = OptimizationInputBundle(state['input_bundle'])
        need(state['schema_version'] == (INITIAL_CHECKPOINT_SCHEMA if uses_initial_installation(bundle) else CHECKPOINT_SCHEMA),
             'OPTIMIZATION_CHECKPOINT_OBJECTIVE_VERSION_MISMATCH')
        if uses_initial_installation(bundle):
            need(state.get('objective_definition_ref') == state['input_bundle']['objective_definition_ref']
                and state.get('objectives') == list(objective_keys(bundle)),
                'OPTIMIZATION_CHECKPOINT_OBJECTIVE_BINDING_MISMATCH')
        expected = {row['candidate_key']: row for row in pending['candidates']}
        if not cancelled_before_execution:
            if not pending['evaluation_counted']:
                state['distinct_evaluations'] += len(pending['candidates'])
                pending['evaluation_counted'] = True
            if type(rows) is not list or len(rows) != len(expected) or any(type(row) is not dict for row in rows):
                return self._fail_pending(envelope, 'EXACT_OWNER_BATCH_MEMBERSHIP_REQUIRED')
            keys = [row.get('candidate_key') for row in rows]
            if any(type(key) is not str for key in keys) or len(set(keys)) != len(keys) or set(keys) != set(expected):
                return self._fail_pending(envelope, 'EXACT_OWNER_BATCH_MEMBERSHIP_REQUIRED')
            for row in rows:
                self._archive_assessment(state,bundle,expected[row['candidate_key']],row)
        cycle = pending['cycle']
        state['cycles'].append(cycle)
        state['pending'] = None
        if state['status'] == 'cancel_requested' or cancelled_before_execution:
            state['status'] = 'cancelled'
        elif state['status'] == 'pause_requested':
            state['status'] = 'paused_user'
            state['deferred_cycle_index'] = len(state['cycles']) - 1
        else:
            self._advance(envelope, state, cycle)
            state['status'] = 'paused_path_a' if self.broker.path_a_active else 'running'
            reason = self._budget_reason(state)
            if reason:
                state['status'], state['stop_reason'] = 'budget_exhausted', reason
        result = self._save(envelope, state, 'owner_batch_settled', batch_id=pending['batch_id'])
        self._futures.pop(run_id, None)
        self._known_undispatched.discard(run_id)
        return result

    @staticmethod
    def _archive_assessment(state,bundle,candidate,row):
        try:
            values, reasons = eligible_objectives(bundle,candidate,row)
            original = detached(row)
        except OptimizationError as error:
            values, reasons = None, [error.code]
            try:
                original = detached(row)
            except OptimizationError:
                original = None
        state['archive'][candidate['candidate_key']] = {'genome':candidate['genome'],'objectives':values,
            'owner_assessment':original,'reasons':reasons,'entered_search':False}

    def _advance(self, envelope, state, cycle):
        bundle = OptimizationInputBundle(state['input_bundle'])
        need(state['schema_version'] == (INITIAL_CHECKPOINT_SCHEMA if uses_initial_installation(bundle) else CHECKPOINT_SCHEMA),
             'OPTIMIZATION_CHECKPOINT_OBJECTIVE_VERSION_MISMATCH')
        if uses_initial_installation(bundle):
            need(state.get('objective_definition_ref') == state['input_bundle']['objective_definition_ref']
                and state.get('objectives') == list(objective_keys(bundle)),
                'OPTIMIZATION_CHECKPOINT_OBJECTIVE_BINDING_MISMATCH')
        unique, told = set(), []
        for genome in cycle['asked_genomes']:
            key = bundle.candidate(genome)['candidate_key']
            item = state['archive'].get(key)
            if item is not None and item['objectives'] is not None and key not in unique:
                unique.add(key)
                told.append({'genome': genome, 'objectives': item['objectives']})
        backend = self._backend(envelope)
        if told:
            backend.tell([(row['genome'], row['objectives']) for row in told])
            for key in unique:
                state['archive'][key]['entered_search'] = True
            state['generations_completed'] += 1
            self._frontier(state)
        cycle['told'] = detached(told)
        state['backend_counters'] = backend.counters()

    @staticmethod
    def _frontier(state):
        # Ordering only: no scientific formula, weighted sum or invented score.
        # Equal original F with distinct identities stay separate.
        items = sorted((row['objectives'][0], row['objectives'][1], key)
            for key, row in state['archive'].items() if row['entered_search'] and row['objectives'] is not None)
        # A two-objective ordered sweep keeps this checkpoint operation O(n log
        # n), rather than rechecking every archived pair on the Owner thread.
        # Exact Python Owner values are ordered without rounding or conversion.
        frontier, best_y, best_x = [], None, None
        for x, y, key in items:
            if best_y is None or y < best_y:
                frontier.append(key)
                best_y, best_x = y, x
            elif y == best_y and x == best_x:
                frontier.append(key)
        state['frontier_candidate_keys'] = sorted(frontier)

    @staticmethod
    def _control(state, request_id, action, parameters=None):
        text(request_id)
        record = {'action': action, 'parameters_sha256': digest(parameters)}
        previous = state['control_requests'].get(request_id)
        if previous is not None:
            need(previous == record, 'OPTIMIZATION_CONTROL_REQUEST_ID_CONFLICT')
            return False
        state['control_requests'][request_id] = record
        return True

    def pause_fixture(self, run_id, *, request_id):
        self._fixture_actor()
        envelope = self._load_for_mutation(run_id)
        state = envelope['checkpoint']
        if state['status'] in TERMINAL or not self._control(state, request_id, 'pause'):
            return envelope
        need(state['status'] != 'cancel_requested', 'CANCEL_REQUEST_CANNOT_BE_REVERSED')
        state['status'] = 'pause_requested' if state['pending'] else 'paused_user'
        return self._save(envelope, state, 'pause_requested', request_id=request_id)

    def cancel_fixture(self, run_id, *, request_id):
        self._fixture_actor()
        envelope = self._load_for_mutation(run_id)
        state = envelope['checkpoint']
        if state['status'] in TERMINAL or not self._control(state, request_id, 'cancel'):
            return envelope
        state['status'] = 'cancel_requested' if state['pending'] else 'cancelled'
        # Commit the original user intent before changing an external Future.
        # A failed/unknown append cannot authorize a cancellation side effect.
        result = self._save(envelope, state, 'cancel_requested', request_id=request_id)
        future = self._futures.get(run_id)
        if future is not None:
            future.cancel()  # This one task Future, never a service/process kill.
        return result

    def resume_fixture(self, run_id, *, request_id):
        self._fixture_actor()
        envelope = self._load_for_mutation(run_id)
        state = envelope['checkpoint']
        # Replay a recorded request without acting on a newer task state. A
        # later pause/cancel remains intact, including after a lost response.
        if not self._control(state, request_id, 'resume'):
            return envelope
        need(state['status'] not in ('cancelled', 'cancel_requested'), 'CANCELLED_OPTIMIZATION_CANNOT_RESUME')
        need(state['status'] in ('paused_user', 'paused_path_a', 'paused_resource'), 'EXPLICIT_PAUSED_OPTIMIZATION_REQUIRED')
        if state['deferred_cycle_index'] is not None:
            self._backend(envelope)
            self._advance(envelope, state, state['cycles'][state['deferred_cycle_index']])
            state['deferred_cycle_index'] = None
        state['status'] = 'running'
        return self._save(envelope, state, 'explicit_original_run_resume', request_id=request_id)

    def extend_budget_fixture(self, run_id, *, request_id, generations, distinct_evaluations, proposal_attempts):
        self._fixture_actor()
        envelope = self._load_for_mutation(run_id)
        state = envelope['checkpoint']
        need(state['status'] not in ('cancelled', 'cancel_requested', 'failed'), 'TERMINAL_OPTIMIZATION_CANNOT_EXTEND')
        updated = dict(state['budget'], generations=generations, distinct_evaluations=distinct_evaluations,
                       proposal_attempts=proposal_attempts)
        Budget(**updated).validate()
        need(all(updated[key] >= state['budget'][key] for key in ('generations', 'distinct_evaluations', 'proposal_attempts')),
             'CUMULATIVE_OPTIMIZATION_BUDGET_CANNOT_SHRINK')
        if not self._control(state, request_id, 'extend_budget', updated):
            return envelope
        state['budget'] = updated
        if run_id in self._backends:
            self._backends[run_id].budget = Budget(**updated)
        if state['status'] == 'budget_exhausted':
            state['status'], state['stop_reason'] = 'paused_user', None
        return self._save(envelope, state, 'explicit_budget_extension', request_id=request_id)
