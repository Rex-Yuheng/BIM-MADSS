"""Versioned role decisions over one canonical frozen assessment input."""
from contextlib import ExitStack, contextmanager, nullcontext
import copy
from decimal import Decimal
from .canonical_source_fields import provisional_social_source_fields, source_social_facts
import json

from .agents.contracts import (COMMAND_SCHEMA, DECISION_POLICY_VERSION, DIAGNOSTIC_RECEIPT_FORMAT,
                               LEGACY_COMMAND_SCHEMA, diagnostic_evidence, fingerprint_from_observation, sha256_json)
from .agents.coordinator import (Coordinator, SCREENING_AUTONOMY_COMPLETION_VERSION,
                                 SCREENING_OUTPUT_ROLES, SCREENING_REQUIRED_ROLES)
from .agents.owner_store import (OriginalOwnerRunStore, ROLE_DISPLAY_FIELDS, ROLE_STATE_FIELDS,
                                 WORKFLOW_REFERENCE, workflow_reference)
from .agents.policy import (SIX_COMMAND_SCHEMA, SIX_DECISION_POLICY, is_six, autonomous,
                            assessment_task, completion_scope, output_roles)
from .agents.roles import ROLE_REGISTRY, ROLE_IDS, normalize_role, registry_for
from .agents.task_context import TaskInputContext, detached_json
from .assessment_command import component_request_identity, generation_fields, selected_generation_fields
from .canonical_env_evaluator import canonical, digest
from .canonical_preparation import need
from .domain_execution import (assessment_domain_results, is_reference_parent, recover_reference_parent_head,
                               parent_input, domain_input, execute_domain, assemble_domains)


DOMAIN_ROLES = {"ENV": "environmental_assessment", "ECO": "economic_assessment"}


def _owner_task_command(command, policy_ref):
    """Execution authority belongs to the role run, never to scientific operands."""
    request = command['request_id']
    if 'decision_policy_version' in command:
        request += ':decision:' + digest(command['decision_policy_version'])
    if 'diagnostic_receipt_format' in command:
        request += ':diagnostic:' + digest(command['diagnostic_receipt_format'])
    return {**command, 'request_id': request + ':owner:' + digest(policy_ref)}


def _inline_task_command(store, command):
    return _owner_task_command({**command, 'decision_policy_version': DECISION_POLICY_VERSION},
                               store._authority.policy_ref)


def _historical_task_command(store, command):
    installed = getattr(store._authority, '_installed_runtime', None)
    if installed is not None:
        from material_pipeline_integration_r1.installed_runtime_admission import InstalledRuntimeBinding
        if (type(installed) is InstalledRuntimeBinding
                and DIAGNOSTIC_RECEIPT_FORMAT in installed.lifecycle.record['minimum_store_reader']):
            return _owner_task_command({**command, 'decision_policy_version': DECISION_POLICY_VERSION,
                                        'diagnostic_receipt_format': DIAGNOSTIC_RECEIPT_FORMAT},
                                       store._authority.policy_ref)
    return _inline_task_command(store, command)


def _current_task_command(store, command):
    original = _historical_task_command(store, command)
    successor = {**command, "schema_version": SIX_COMMAND_SCHEMA,
                 "decision_policy_version": SIX_DECISION_POLICY, "task_scope": assessment_task()}
    if "diagnostic_receipt_format" in original:
        successor["diagnostic_receipt_format"] = original["diagnostic_receipt_format"]
    return _owner_task_command(successor, store._authority.policy_ref)


def _run_id(command):
    return 'mas-agent-run:sha256:' + sha256_json(command)


def _component_path_b_request(current, operation=None):
    return component_request_identity({'path_id': 'Path_B', 'input_sha256': current['input_sha256'],
                                       **generation_fields(operation or {})})


def _matches_task_command(base, actual, saved_owner):
    """Accept only one of the original declared request constructions."""
    if is_six(actual):
        successor = {**base, 'schema_version': SIX_COMMAND_SCHEMA,
                     'decision_policy_version': SIX_DECISION_POLICY, 'task_scope': assessment_task()}
        if 'diagnostic_receipt_format' in actual:
            successor['diagnostic_receipt_format'] = DIAGNOSTIC_RECEIPT_FORMAT
        return actual == _owner_task_command(successor, saved_owner['pipeline_policy_ref'])
    if actual.get('schema_version') == LEGACY_COMMAND_SCHEMA:
        return actual == {**base, 'schema_version': LEGACY_COMMAND_SCHEMA}
    if 'decision_policy_version' in actual:
        if actual['decision_policy_version'] != DECISION_POLICY_VERSION:
            return False
        base = {**base, 'decision_policy_version': DECISION_POLICY_VERSION}
        if 'diagnostic_receipt_format' in actual:
            if actual['diagnostic_receipt_format'] != DIAGNOSTIC_RECEIPT_FORMAT:
                return False
            base['diagnostic_receipt_format'] = DIAGNOSTIC_RECEIPT_FORMAT
        return actual == _owner_task_command(base, saved_owner['pipeline_policy_ref'])
    return actual == base or actual == _owner_task_command(base, saved_owner['pipeline_policy_ref'])


def _saved_task_pair(store, command, retained=None, *, state_only=False, archived_display_candidates=None,
                     use_held=True):
    """Exact current execution plus legacy commands; no history scan or dispatch."""
    current_command = _current_task_command(store, command)
    if retained is None and use_held and ':generation:' not in command['request_id']:
        held = getattr(store.controller, '_held_model_publication', None)
        uid = command['instance_refs'][0]['instance_id']
        if held is not None and uid in held.summaries:
            packet = json.loads(held.detail(held.summaries[uid]['detail_ref']['sha256']))
            retained = next((row['agent_run'] for row in packet.get('saved_role_publications', [])
                             if row['instance_id'] == uid), None)
        if retained is None:
            retained = getattr(store.controller, 'path_b_publication', None)
    prior_policy_form = _owner_task_command(command, store._authority.policy_ref)
    inline_form = _inline_task_command(store, command)
    preferred = [current_command, _historical_task_command(store, command)]
    if inline_form != current_command:
        preferred.append(inline_form)
    preferred.extend((prior_policy_form, command, {**command, 'schema_version': LEGACY_COMMAND_SCHEMA}))
    retained_run_id = None
    if retained is not None and retained.get('schema_version') == 'mas-canonical-role-display/1.0':
        prior = retained['state']['command']
        retained_base = retained.get('base_request_id')
        if ((retained_base == command['request_id']
             or retained_base is None and ':generation:' not in command['request_id'])
                and all(prior.get(key) == command[key] for key in ('workflow_path', 'freeze_ref', 'instance_refs'))):
            retained_run_id = retained['agent_run_ref']['run_id']
    if retained is not None and retained.get('schema_version') != 'mas-canonical-role-display/1.0':
        prior = retained['state']['command']
        # A held publication only identifies the run to read. The Store must
        # still verify the historical Owner and the exact original suffix.
        other_fields = {key: value for key, value in prior.items()
                        if key not in ('schema_version', 'request_id', 'decision_policy_version', 'diagnostic_receipt_format')}
        if (other_fields == {key: value for key, value in command.items() if key not in ('schema_version', 'request_id')}
                and prior['request_id'].startswith((command['request_id'] + ':owner:',
                                                    command['request_id'] + ':decision:'))
                and prior not in preferred):
            preferred.insert(1, prior)

    found = []
    unconfirmed = []
    archived = []
    archive_error = getattr(store, 'archived_restore_error', ())
    with store.publication_lookup_scope() as predecessors:
        commands = {_run_id(candidate): candidate for candidate in preferred}
        if retained_run_id is not None:
            commands.setdefault(retained_run_id, None)
        owner_forms = (inline_form, prior_policy_form)
        if current_command != inline_form:
            owner_forms = (current_command, *owner_forms)
        for template in owner_forms:
            # Each canonical command form ends with the exact Owner hash.
            request_prefix = template['request_id'][:-64]
            for policy_sha256 in predecessors:
                candidate = {**template, 'request_id': request_prefix + policy_sha256}
                commands.setdefault(_run_id(candidate), candidate)
        present = store.present_publication_ids(list(commands))
        for run_id, candidate in commands.items():
            if run_id not in present:
                continue
            saved_owner = []
            try:
                pair = store.read_publication(run_id, owner_binding_sink=saved_owner,
                                              **({'state_only': True} if state_only else {}))
            except archive_error as error:
                archived.append((candidate, error))
                continue
            actual = pair['state']['command']
            need((candidate is None or actual == candidate) and _run_id(actual) == run_id and len(saved_owner) == 1
                 and _matches_task_command(command, actual, saved_owner[0]), 'PATH_B_ORIGINAL_COMMAND_CHANGED')
            if candidate is None:
                preferred.insert(1, actual)
                candidate = actual
            found.append((candidate, pair))
            if _unfinished_roles(pair['state']):
                unconfirmed.append((candidate, pair))
    need(len(unconfirmed) <= 1, 'PATH_B_MULTIPLE_UNCONFIRMED_ORIGINAL_ROLE_RUNS')
    if unconfirmed:
        return unconfirmed[0]
    if archived:
        # An already valid current result stays readable. Otherwise an exact
        # archived match must not become permission to start a replacement.
        for candidate, pair in found:
            if candidate == current_command and pair['state']['task_status'] in ('completed', 'cancelled', 'failed'):
                return candidate, pair
        chosen = next((error for candidate, error in archived if candidate == current_command), archived[0][1])
        if archived_display_candidates is not None:
            archived_display_candidates.extend(archived)
        raise chosen
    for preference in preferred:
        for located in found:
            if located[0] == preference:
                return located
    need(len(found) <= 1, 'PATH_B_MULTIPLE_ORIGINAL_ROLE_PUBLICATIONS')
    if found:
        return found[0]
    raise ValueError('EIGHT_AGENT_RUN_NOT_FOUND')


def saved_task_command(current, native, request_id):
    model_scope = native.get("model_scope") or native.get("state_before", {}).get("model_scope") or {}
    need(model_scope.get("design_option", {}).get("status") == "main_model", "CANONICAL_PATH_B_EXACT_DESIGN_OPTION_IDENTITY_REQUIRED")
    scope = current["scope"]
    element = native.get('element') or native.get('wall')
    element_type = native.get('native_type') or native.get('wall_type')
    need(element and element_type and element['unique_id']==scope['component_instance_id'],
         'CANONICAL_PATH_B_EXACT_NATIVE_INSTANCE_REQUIRED')
    identity = {key: scope[key] for key in ("project_id", "assessment_session_id", "snapshot_id", "catalogue_ref")}
    return {"schema_version": COMMAND_SCHEMA, "request_id": request_id, "workflow_path": "path_b",
        "freeze_ref": {"freeze_id": current["input_sha256"], "sha256": current["input_sha256"],
            "record_sha256": current["input_sha256"], "identity": identity},
        "instance_refs": [{"component_id": scope["component_category"], "instance_id": scope["component_instance_id"],
            "identity_binding": {"document_id": scope["native_document_unique_id"], "element_unique_id": scope["component_instance_id"],
                "element_type_id": element_type["unique_id"], "version_id": element["version_guid"],
                "design_option_id": None, "design_variant_id": None}}], "goals": ["sustainability_screening"]}


def _lifecycle_quality_gaps(current, prepared):
    """Project the exact frozen ECO preparation evidence with its scope."""
    context = prepared.get('project_context') or {}
    releases = context.get('project_service_releases') or {}
    removal = releases.get('removal_disposal')
    scaffold = releases.get('scaffolding')
    scenario = prepared.get('scenario') or {}
    task_ref = scenario.get('lifecycle_pool_task_input_ref')
    lifecycle = prepared.get('lifecycle_cost_input') or {}
    gaps = []
    for reason in dict.fromkeys(prepared.get('lifecycle_cost_preparation_gaps', [])):
        removal_operation = (reason.startswith(('LCC_QUALIFIED_SERVICE_MISSING:', 'LCC_QUALIFIED_SERVICE_AMBIGUOUS:'))
                             and reason.endswith((':demolition', ':disposal')))
        gap = {'field': 'ECO.removal_disposal' if removal_operation else 'ECO.lifecycle_preparation',
               'reason': reason, 'scientific_input_ref': current, 'lifecycle_pool_task_input_ref': task_ref}
        if removal_operation and 'project_service_releases' in context:
            gap.update(project_package_status='selected' if removal else 'not_selected', release_ref=removal)
        gaps.append(gap)
    if removal is not None:
        for source_gap in lifecycle.get('removal_service_source_gaps', []):
            gaps.append({'field': 'ECO.removal_disposal', 'reason': source_gap['reason'],
                         'scientific_input_ref': current, 'lifecycle_pool_task_input_ref': task_ref,
                         'project_package_status': 'selected', 'release_ref': removal, 'source_gap': source_gap})
    for reason in dict.fromkeys(prepared.get('building_scaffold_preparation_gaps', [])):
        gaps.append({'field': 'ECO.scaffolding', 'reason': reason, 'scientific_input_ref': current,
                     'scope': 'shared_building_work_package', 'release_ref': scaffold,
                     'selected_kit_ref': (context.get('context') or {}).get('selected_scaffold_kit_ref')})
    return copy.deepcopy(gaps)


class CanonicalAssessmentPort:
    def __init__(self, owner, current, command, prepared, *, domain_scope=nullcontext):
        need(not is_six(command) or command['task_scope'] == assessment_task(),
             'ASSESSMENT_PORT_REQUIRES_ASSESSMENT_SCOPE_USE_ORIGINAL_SEARCH_OR_SCENARIO_ENTRY')
        self.owner, self.current, self.command, self.prepared = owner, current, command, prepared
        self.domain_scope = domain_scope
        self.task_context = None
        self.current_policy = autonomous(command)
        self.domain_refs = {}
        for domain in DOMAIN_ROLES:
            input_sha256 = digest(domain_input(prepared, domain))
            self.domain_refs[domain] = {"preparation_id": "canonical-domain:" + domain + ":" + input_sha256,
                "input_sha256": input_sha256, "scope": prepared["scope"]}
        self._diagnostic_inputs = None

    def stop_requested(self):
        return getattr(self.owner, '_normal_stop_requested', lambda: False)()

    @contextmanager
    def task_scope(self, command):
        need(command == self.command, "CANONICAL_ROLE_COMMAND_CHANGED")
        if self.task_context is not None:
            yield self.task_context
            return
        self.owner._permission("read_assessment")
        self.task_context = TaskInputContext(command=command, actual_inputs={**command["freeze_ref"]["identity"],
            "instance_refs": command["instance_refs"], "preparation_ref": self.current}, original_owner=self.owner.entry.owner)
        try:
            yield self.task_context
        finally:
            self.task_context = None

    def domain_states(self, domains=DOMAIN_ROLES, *, whole=None):
        namespace = self.owner.entry.namespace
        states = {}
        with self.owner.entry.mutex:
            for domain in domains:
                ref = self.domain_refs[domain]
                state = namespace.known_preparation_state(ref["preparation_id"], ref["scope"], ref["input_sha256"])
                if state["state"] in ("NOT_STARTED", "PREPARED"):
                    if whole is None:
                        whole = namespace.assessment_operation_state(self.current)
                    if whole["state"] != "PREPARED":
                        state = whole
                states[domain] = state
        return states

    def domain_outcome(self, domain, state, operation_id=None):
        if state["state"] != "COMPLETED":
            if self.current_policy and state['state'] in ('FAILED', 'INTERRUPTED'):
                return {"result_status": "failed", "result_refs": [], "accepted_result_refs": [],
                    "operation_outcome": "settled", "reason": "ORIGINAL_DOMAIN_OPERATION_" + state["state"],
                    "missing_fields": [], **({"operation_id": operation_id} if operation_id is not None else {})}
            dispatchable = self.current_policy and state['state'] in ('NOT_STARTED', 'PREPARED')
            return {"result_status": "pending", "result_refs": [], "accepted_result_refs": [],
                "operation_outcome": "unrecorded" if dispatchable else "unknown",
                "reason": "ORIGINAL_DOMAIN_OPERATION_" + state["state"], "missing_fields": []}
        saved = state["sealed_result"]
        if is_reference_parent(saved):
            saved = assessment_domain_results(self.owner, self.prepared, saved)[domain]
        facts = saved["result"]["facts"]
        missing = []
        if domain == "ENV":
            for row in facts["slots"]:
                env = row.get("ENV")
                reasons = row.get("ENV_reasons", []) if env is None else [item["reason"] for item in env.get("evidence_requests", [])]
                if env is None or env["cumulative_excluding_D"]["status"] != "available":
                    missing.extend({"field": "ENV." + row["slot_id"], "reason": reason} for reason in reasons or ["CURRENT_50_YEAR_GWP_UNAVAILABLE"])
        else:
            # The objective is the original component ledger. Unallocated
            # shared costs leave slot intensities unknown, not the ledger.
            component = facts.get("lifecycle_eco") or {}
            total = component.get("cost_summary", {}).get("total", {})
            complete = (component.get("cost_scope") == "scoped_lcc_without_repair"
                and component.get("study_period_years") == 50 and component.get("value_basis") == "present_value"
                and component.get("status") == "available" and component.get("value_lexeme") is not None
                and total.get("status") == "calculated" and not total.get("missing_inputs"))
            if not complete:
                reasons = component.get("reason_codes") or total.get("missing_inputs") or ["CURRENT_COMPONENT_FULL_50_YEAR_LCC_UNAVAILABLE"]
                missing.extend({"field": "ECO.component_lifecycle_cost", "reason": reason} for reason in reasons)
        ref = {key: saved[key] for key in ("result_id", "result_sha256")}
        performed = not self.current_policy or state.get("result_saved_this_call") is True
        outcome = {"result_status": "partial" if missing else "available", "result_refs": [ref], "accepted_result_refs": [ref],
            "operation_outcome": "settled", "persistence": {"status": "saved", "original_store": True},
            "missing_fields": missing, "LLM_calls": 0,
            "side_effects": {"ENV_called": performed and domain == "ENV", "ECO_called": performed and domain == "ECO"}}
        if self.current_policy:
            outcome['eligibility'] = {'status': 'eligible', 'scopes': ['original_canonical_domain_result']}
        if facts.get('source_evidence'):
            outcome['source_evidence'] = facts['source_evidence']
            outcome['calculation_scope'] = 'provisional_early_screening'
        if operation_id is not None:
            outcome["operation_id"] = operation_id
        return outcome

    def diagnostic_inputs(self):
        if self._diagnostic_inputs is not None:
            return self._diagnostic_inputs
        context = {"project_context_ref": {
            "preparation_id": self.current["preparation_id"], "input_sha256": self.current["input_sha256"],
            "scope": self.current["scope"], "json_pointer": "/project_context"}, "snapshot": self.prepared["scope"],
            "instance_refs": self.command["instance_refs"], "climate_dependent_claim_requested": False}
        binding = {"bindings": [{"slot_id": row["slot_id"], "binding": row["binding"],
            "source_validation_refs": [view["validation_ref"] for view in row["source_field_views"]],
            "native_quantity": row["native_quantity"],
            **({'reason_codes': (row.get('dimension_comparison') or {}).get('reason_codes', [])}
               if self.current_policy and row.get('source_state') == 'unresolved' else {})}
            for row in self.prepared["slots"]]}
        social = {"source_facts": [{"slot_id": row["slot_id"],
            "source_SOC": source_social_facts(row),
            "source_evidence": copy.deepcopy(row.get("source_evidence")),
            "source_refs": [{key: view[key] for key in ("record_ref", "binding", "validation_ref") if key in view}
                for view in row["source_field_views"]],
            **(provisional_social_source_fields(row) if self.current_policy else {})}
            for row in self.prepared["slots"]], "SOC_score": None, "scope": "source_facts_only_no_project_performance_claim"}
        quality = {"scope": "source_bound_physical_dimensions_and_evidence_only", "checks": [
            {"slot_id": row["slot_id"], "dimension": row["dimension_comparison"], "ENV_gaps": row["ENV_reasons"],
                "ECO_gaps": row["ECO"].get("reason_codes", []), "source_evidence": copy.deepcopy(row.get("source_evidence"))} for row in self.prepared["slots"]],
            "lifecycle_preparation_gaps": _lifecycle_quality_gaps(self.current, self.prepared)}
        self._diagnostic_inputs = {"project_bim_context": context, "material_component_binding": binding,
                                   "social_assessment": social, "constraint_evidence_quality": quality}
        if is_six(self.command):
            self._diagnostic_inputs = {
                'project_bim_context': {**context, **binding, 'evidence_checks': quality},
                'social_assessment': social}
        return self._diagnostic_inputs

    def observe(self, command, *, adopted_roles=None):
        need(command == self.command, "CANONICAL_ROLE_COMMAND_CHANGED")
        refs = [{"kind": "original_canonical_preparation", "sha256": self.current["input_sha256"],
                 "preparation_id": self.current["preparation_id"]}]
        registry = registry_for(command)
        roles = {}

        def diagnostic(role, inputs):
            diagnostic_refs = refs
            if self.current_policy and (role == 'material_component_binding'
                    or is_six(command) and role == 'project_bim_context'):
                diagnostic_refs = (refs if is_six(command) else []) + [ref for binding in inputs['bindings'] for ref in binding['source_validation_refs']]
            elif self.current_policy and role == 'social_assessment':
                diagnostic_refs = [ref for fact in inputs['source_facts'] for ref in fact['source_refs']]
            roles[role] = {"inputs": inputs, "input_refs": diagnostic_refs, "result_status": "pending", "result_refs": [],
                "accepted_result_refs": [], "missing_fields": [], "tool_inputs_ready": True,
                "eligibility": {"status": "eligible", "scopes": ["source_bound_read_only_diagnostic"]},
                "fingerprint_dependencies": {}, "tool": {"tool_id": "diagnose:" + role, "version": "1.0",
                    "responsibility_id": registry[role].responsibility_ids[0], "side_effect": "read"}}
            return roles[role]

        for role, inputs in self.diagnostic_inputs().items():
            diagnostic(role, inputs)

        states = self.domain_states()
        outcomes = {}
        for domain, role in DOMAIN_ROLES.items():
            outcome = outcomes[domain] = self.domain_outcome(domain, states[domain])
            input_sha256 = self.domain_refs[domain]["input_sha256"]
            roles[role] = {**outcome, "inputs": {"domain": domain, "consumed_input_sha256": input_sha256,
                "scope": self.prepared["scope"]}, "input_refs": [{"sha256": input_sha256}],
                "dependencies": {}, "fingerprint_dependencies": {},
                "tool_inputs_ready": not self.current_policy or states[domain]["state"] in ("NOT_STARTED", "PREPARED"),
                "tool": {"tool_id": "canonical:" + domain, "version": "1.0",
                         "responsibility_id": registry[role].responsibility_ids[0], "side_effect": "write"}}
        if self.current_policy:
            roles['optimisation'] = {'required': False, 'result_status': 'not_applicable', 'reason': 'ROLE_NOT_REQUESTED'}
            explanation = diagnostic('explanation', {'domain_results': {}, 'ranking': None, 'selection': None})
            self._bind_explanation(explanation, roles, outcomes, adopted_roles or {})
            if is_six(command):
                from .agents.analysis import assessment_analysis
                for role_id, observation in roles.items():
                    observation['requested_by'] = ('project_bim_context' if role_id in
                        ('environmental_assessment', 'economic_assessment', 'social_assessment') else None)
                explanation['inputs']['analysis'] = assessment_analysis(
                    explanation['inputs']['domain_results'], self.diagnostic_inputs()['social_assessment'])
                return {'roles': roles, 'whole_result_refs': [], 'completion_scope': completion_scope(command)}
            return {'roles': roles, 'whole_result_refs': [], 'completion_scope': {
                'status': 'specified', 'mapping_version': SCREENING_AUTONOMY_COMPLETION_VERSION,
                'decision_policy_version': DECISION_POLICY_VERSION, 'required_role_ids': list(SCREENING_REQUIRED_ROLES),
                'diagnostic_role_ids': ['social_assessment'], 'requested_outputs': list(SCREENING_OUTPUT_ROLES)}}

        roles["optimisation"] = {"inputs": {"formal_search_runtime_enabled": False}, "input_refs": refs,
            "result_status": "blocked", "reason": "FORMAL_SEARCH_RUNTIME_DISABLED", "tool": {"tool_id": "formal_search",
                "version": "1.0", "responsibility_id": registry["optimisation"].responsibility_ids[0], "side_effect": "read", "kind": "formal_solver"}}
        diagnostic("explanation", {"domain_results": outcomes, "ranking": None, "selection": None,
            "source_evidence": [copy.deepcopy(row["source_evidence"]) for row in self.prepared["slots"] if row.get("source_evidence")]})
        roles["explanation"]["tool_inputs_ready"] = all(state["state"] == "COMPLETED" for state in states.values())
        return {"roles": roles, "whole_result_refs": [], "completion_scope": {"status": "specified",
            "required_role_ids": [role for role in ROLE_IDS if role != "optimisation"],
            "scope": "current_component_ENV_and_six_category_50y_LCC_with_local_gaps_and_read_only_diagnostics"}}

    def _bind_explanation(self, explanation, roles, outcomes, adopted_roles):
        inputs = explanation['inputs']
        dependencies, dependency_result_refs, adopted = {}, {}, []
        for domain, role in DOMAIN_ROLES.items():
            current = outcomes[domain]
            prior = adopted_roles.get(role, {})
            refs = prior.get('adopted_result_refs', [])
            fingerprint = fingerprint_from_observation(role, self.command, roles[role])
            if not (refs and refs == current['accepted_result_refs'] and prior.get('input_fingerprint') == fingerprint
                    and prior.get('task_status') in ('completed', 'waiting')):
                continue
            dependencies[role] = fingerprint
            dependency_result_refs[role] = refs
            for ref in refs:
                if ref not in adopted:
                    adopted.append(ref)
            inputs['domain_results'][domain] = {key: current[key] for key in
                ('result_status', 'missing_fields', 'source_evidence', 'calculation_scope') if key in current}
            inputs['domain_results'][domain]['result_refs'] = refs
        if is_six(self.command):
            social = adopted_roles.get('social_assessment', {})
            social_refs = social.get('adopted_result_refs', [])
            social_fp = fingerprint_from_observation('social_assessment', self.command,
                                                    {'dependencies': {}, **roles['social_assessment']})
            if social_refs and social.get('input_fingerprint') == social_fp:
                dependencies['social_assessment'] = social_fp
                dependency_result_refs['social_assessment'] = social_refs
                inputs['SOC_result_refs'] = copy.deepcopy(social_refs)
                adopted.extend(ref for ref in social_refs if ref not in adopted)
        explanation.update(dependencies=dependencies, dependency_result_refs=dependency_result_refs,
            adoption_dependencies=adopted, tool_inputs_ready=bool(adopted) and not any(
                roles[role]['tool_inputs_ready'] or (roles[role]['accepted_result_refs'] and role not in dependencies)
                for role in DOMAIN_ROLES.values()))
        if is_six(self.command) and not inputs.get('SOC_result_refs'):
            explanation['tool_inputs_ready'] = False
        if not adopted and all(outcome['operation_outcome'] == 'settled'
                               and outcome['result_status'] in ('failed', 'unavailable', 'not_applicable')
                               for outcome in outcomes.values()):
            explanation.update(result_status='unavailable', operation_outcome='settled',
                missing_fields=[{'field': 'explanation.upstream_results', 'reason': 'NO_ADOPTED_DOMAIN_RESULTS',
                                 'request_required': False}])

    def _diagnostic(self, role, inputs, operation_id=None):
        # Same deterministic diagnostic transport as original OwnerPort._invoke;
        # its receipt creates no scientific result, score, signature or ranking.
        referenced = self.command.get('diagnostic_receipt_format') == DIAGNOSTIC_RECEIPT_FORMAT
        output = {"schema_version": DIAGNOSTIC_RECEIPT_FORMAT if referenced else "mas-agent-diagnostic/1.0",
            "role_id": role, "input_sha256": digest(inputs), "SOC_score": None, "LLM_calls": 0,
            "scientific_result_created": False,
            **({"operation_id": operation_id} if referenced else {"evidence": detached_json(inputs)})}
        refs = [{"kind": "deterministic_diagnostic", "sha256": digest(output), "payload": output}]
        missing = _diagnostic_gaps(role, inputs, current_policy=self.current_policy)
        if is_six(self.command) and role == 'project_bim_context':
            missing += _diagnostic_gaps('material_component_binding', inputs, current_policy=True)
        if is_six(self.command) and role == 'social_assessment':
            from .agents.analysis import social_dimension_gaps
            missing += social_dimension_gaps(inputs)
        outcome = {"result_status": "partial" if missing else "available", "result_refs": refs, "accepted_result_refs": copy.deepcopy(refs),
            "operation_outcome": "settled", "persistence": {"status": "not_applicable", "Store_written": False},
            "missing_fields": missing, "side_effects": {"read_only": True, "ENV_called": False, "ECO_called": False, "Store_written": False}}
        if self.current_policy:
            outcome['eligibility'] = {'status': 'eligible', 'scopes': ['source_bound_read_only_diagnostic']}
        return outcome

    def invoke(self, tool, inputs, operation_id):
        if tool["tool_id"] in ("canonical:ENV", "canonical:ECO"):
            with self.domain_scope():
                self.owner._permission("analyze_assessment")
                domain = tool["tool_id"].split(":")[1]
                need(inputs.get("consumed_input_sha256") == self.domain_refs[domain]['input_sha256'],
                     "CANONICAL_DOMAIN_TOOL_FROZEN_INPUT_HASH")
                state = execute_domain(self.owner, self.current, domain)
                # Same sealed-domain publication boundary as Path A. No new work.
                if state.get("result_saved_this_call") is True:
                    try:
                        batch=getattr(self.owner, '_model_analysis_batch', None)
                        callback=(batch or {}).get('domain_saved')
                        if callable(callback):callback(domain, self.current)
                        else:self.owner.refresh_model_publication()
                    except Exception as error:
                        self.owner.entry.secondary_failures.append(error)
                        import errno
                        import sqlite3
                        if ((isinstance(error, OSError) and error.errno == errno.ENOSPC)
                                or (isinstance(error, sqlite3.Error)
                                    and getattr(error, 'sqlite_errorcode', None) == sqlite3.SQLITE_FULL)):
                            raise
                return self.domain_outcome(domain, state, operation_id)
        self.owner._permission("analyze_assessment")
        need(tool["tool_id"].startswith("diagnose:"), "CANONICAL_REGISTERED_ROLE_TOOL_REQUIRED")
        role = tool["tool_id"].split(":")[1]
        need(role in registry_for(self.command) and tool["side_effect"] == "read", "CANONICAL_DIAGNOSTIC_TOOL_REQUIRED")
        return {**self._diagnostic(role, inputs, operation_id), "operation_id": operation_id}

    def reconcile_dispatch(self, dispatch, command):
        need(command == self.command, "CANONICAL_RECONCILE_COMMAND_CHANGED")
        tool = dispatch["tool"]
        if tool["tool_id"] in ("canonical:ENV", "canonical:ECO"):
            domain = tool["tool_id"].split(":")[1]
            state = self.domain_states((domain,))[domain]
            if state["state"] in ("NOT_STARTED", "PREPARED"):
                return {"status": "not_started", "operation_id": dispatch["operation_id"], "reason": "ORIGINAL_FIXED_ENTRY_NO_CLAIM_BEFORE_NUMERICS"}
            result = self.domain_outcome(domain, state, dispatch['operation_id'])
            if result['operation_outcome'] != 'settled':
                return {"status": "unknown", "operation_id": dispatch["operation_id"], "reason": "ORIGINAL_DOMAIN_OPERATION_" + state["state"]}
            return {"status": "completed", "operation_id": dispatch["operation_id"],
                "result": result}
        outcome = self._diagnostic(tool["tool_id"].split(":")[1], dispatch["inputs"], dispatch["operation_id"])
        return {"status": "completed", "operation_id": dispatch["operation_id"], "result": {**outcome, "operation_id": dispatch["operation_id"]}}


def _diagnostic_gaps(role, inputs, *, current_policy=False):
    """Coverage of saved source diagnostics, never a performance score."""
    if current_policy and role == 'material_component_binding':
        return [{'field': 'material_binding.' + entry['slot_id'], 'reason': reason}
                for entry in inputs.get('bindings', []) for reason in entry.get('reason_codes', [])]
    if role == 'social_assessment':
        entries = inputs.get('source_facts', [])
        if not entries:
            return [{'field':'SOC', 'reason':'SOC_SOURCE_FACTS_NOT_SUPPLIED'}]
        return [{'field':'SOC.' + entry['slot_id'], 'reason':'SOC_DECLARED_SOURCE_FACT_NOT_AVAILABLE'}
            for entry in entries if not any(item['status'] == 'available' for item in _source_soc_items(entry))]
    if role == 'constraint_evidence_quality':
        if current_policy:
            gaps = [{'field': entry['slot_id'], 'reason': 'MATERIAL_REGISTERED_DIMENSION_MISMATCH'}
                    for entry in inputs.get('checks', []) if entry.get('dimension', {}).get('status') == 'mismatch']
            gaps.extend({'field': entry['slot_id'], 'reason': reason, 'request_required': False}
                        for entry in inputs.get('checks', [])
                        for reason in entry.get('ENV_gaps', []) + entry.get('ECO_gaps', []))
            gaps.extend({'field': gap['field'], 'reason': gap['reason'], 'request_required': False}
                        for gap in inputs.get('lifecycle_preparation_gaps', []))
            return gaps
        slot_gaps = [{'field':entry['slot_id'], 'reason':reason} for entry in inputs.get('checks', [])
            for reason in (list(entry.get('ENV_gaps', [])) + list(entry.get('ECO_gaps', []))
                + (['MATERIAL_REGISTERED_DIMENSION_MISMATCH'] if entry.get('dimension', {}).get('status') == 'mismatch' else []))]
        return slot_gaps + [{key: gap[key] for key in ('field', 'reason')}
                            for gap in inputs.get('lifecycle_preparation_gaps', [])]
    if role == 'explanation' and not current_policy:
        return [{'field':domain, 'reason':'UPSTREAM_DOMAIN_RESULT_INCOMPLETE'}
            for domain,result in inputs.get('domain_results', {}).items() if result.get('result_status') != 'available']
    return []


def _record_role_progress(owner, current, state, *, adopted=False):
    """Project persisted role states; observing progress never dispatches tools."""
    progress=getattr(owner,'_analysis_progress',{})
    if (progress.get('status')!='Running' or progress.get('instance_id')!=current['scope']['component_instance_id']
            or any(progress.get('scope',{}).get(key)!=current['scope'].get(key)
                for key in ('project_id','assessment_session_id','native_document_unique_id'))):
        return
    current_policy = autonomous(state['command'])
    for role_id,phase in (('social_assessment','SOC'),('constraint_evidence_quality','Quality'),('explanation','Report')):
        role=state['roles'].get(role_id,{})
        status=role.get('task_status')
        if status in ('completed','failed','cancelled'):
            coverage_missing = not current_policy and any(_diagnostic_gaps(role_id, ref['payload']['evidence'])
                for ref in role.get('result_refs', []) if ref.get('kind') == 'deterministic_diagnostic')
            owner.record_analysis_phase(phase,current['scope']['component_instance_id'],
                reused=adopted or bool(role.get('reused_from')),failed=status=='failed',
                missing=coverage_missing or status!='completed' or role.get('result_status') not in ('available','not_enabled'),only_if_unseen=True)
        elif status=='waiting':
            owner.publish_analysis_progress(phase=phase,phase_state={'status':'Waiting for input'})
        elif status=='running':
            owner.publish_analysis_progress(stage={'SOC':'Reading SOC facts','Quality':'Checking constraints and evidence',
                'Report':'Preparing report'}[phase],phase=phase,phase_state={'status':'Running'})


def run_path_b(owner, command, *, compact_role_progress=False):
    with ExitStack() as reads:
        return _run_path_b(owner, command, compact_role_progress, reads)


def _unfinished_roles(state):
    return any(Coordinator._unfinished_dispatch(role) for role in state['roles'].values())


def _path_b_settled(state, whole):
    if _unfinished_roles(state):
        return False
    task_status = state['task_status']
    if task_status == 'completed':
        return whole['state'] == 'COMPLETED'
    if task_status in ('cancelled', 'failed'):
        return whole['state'] in ('NOT_STARTED', 'PREPARED', 'COMPLETED', 'FAILED', 'INTERRUPTED')
    return (task_status == 'waiting' and 'decision_policy_version' not in state['command']
            and whole['state'] == 'COMPLETED' and all(role['task_status'] == 'completed'
                or (role['task_status'] == 'waiting' and role.get('reason') == 'SCOPED_EVIDENCE_OR_REVIEW_MISSING')
                for role in state['roles'].values()))


def _domain_operations_known(states):
    return all(row['state'] in ('NOT_STARTED', 'PREPARED', 'COMPLETED', 'FAILED', 'INTERRUPTED')
               for row in states.values())


def _path_b_response(pair, *, settled, reused=False):
    state = pair['state']
    return {'schema_version': 'mas-canonical-path-b-result/1.0', 'state': state['task_status'].upper(),
            'operation_outcome': 'settled' if settled else 'unknown', 'agent_run': pair,
            'LLM_calls': 0, 'formal_solver_runs': 0,
            **({'completion_status': state['completion_status']} if 'completion_status' in state else {}),
            **({'saved_result_reused': True} if reused else {})}


def original_path_b_settled(owner, current, command, value):
    """Settle only the verified original role run for this outer assessment request."""
    pair = getattr(owner, 'path_b_publication', None)
    if (type(pair) is not dict or value.get('schema_version') != 'mas-canonical-path-b-result/1.0'
            or value.get('operation_outcome') != 'settled' or value.get('agent_run') != pair):
        return False
    try:
        state = pair['state']
        task_command = state['command']
        if (state['run_id'] != _run_id(task_command) or value.get('state') != state['task_status'].upper()
                or value.get('completion_status') != state.get('completion_status') or _unfinished_roles(state)):
            return False
        prepared = parent_input(owner, current)
        base = saved_task_command(current, prepared['capture']['observation'], command['request_id'])
        saved_owner = []
        original = OriginalOwnerRunStore(owner).read_publication(state['run_id'], owner_binding_sink=saved_owner)
        if (original != pair or len(saved_owner) != 1
                or not _matches_task_command(base, task_command, saved_owner[0])):
            return False
        whole = owner.entry.namespace.assessment_operation_state(current)
        if not _path_b_settled(state, whole):
            return False
        if not _whole_domains_verified(owner, prepared, whole):
            return False
        if state['task_status'] in ('cancelled', 'failed'):
            port = CanonicalAssessmentPort(owner, current, task_command, prepared)
            return _domain_operations_known(port.domain_states(whole=whole))
        return True
    except (AttributeError, KeyError, TypeError, ValueError):
        return False


def model_workflow_outcome(instance_id, outcome):
    return {'instance_id': instance_id, **{key: value for key, value in outcome.items() if key != 'agent_run'},
            'agent_run_ref': workflow_reference(outcome['agent_run']['state'])}


def _role_display(state, *, witness=None, base_request_id=None):
    command = state['command']
    return {'schema_version': 'mas-canonical-role-display/1.0',
        'agent_run_ref': workflow_reference(state) if witness is None else witness['agent_run_ref'],
        **({'base_request_id': base_request_id} if base_request_id is not None else {}),
        **({'history_status': 'archived_restore_required', 'archive_ref': witness['archive_ref']}
           if witness is not None else {}),
        'unfinished_role_dispatch': _unfinished_roles(state),
        'state': {**{key: state[key] for key in ROLE_STATE_FIELDS},
            **({'completion_status': state['completion_status']} if 'completion_status' in state else {}),
            'command': {key: command[key] for key in ('workflow_path', 'freeze_ref', 'instance_refs')},
            'roles': {role: {key: value[key] for key in ROLE_DISPLAY_FIELDS if key in value}
                      for role, value in state['roles'].items()}}}


def read_role_display_history(owner, locator, accepted_model_ref, instance_id):
    """Read the exact history already selected by a current display fragment."""
    held = getattr(owner, '_held_model_publication', None)
    need(held is not None and held.manifest['descriptor']['accepted_model_ref'] == accepted_model_ref
         and instance_id in held.summaries, 'EXACT_CURRENT_ROLE_DISPLAY_REQUIRED')
    ref = held.summaries[instance_id]['detail_ref']
    packet = json.loads(held.detail(ref['sha256']))
    need(packet['instance_id'] == instance_id and packet['accepted_model_ref'] == accepted_model_ref,
         'EXACT_CURRENT_ROLE_DISPLAY_REQUIRED')
    matches = [row for row in packet['saved_role_publications']
               if row['instance_id'] == instance_id and row['accepted_model_ref'] == accepted_model_ref
               and row.get('agent_run', {}).get('agent_run_ref') == locator]
    need(len(matches) == 1, 'EXACT_CURRENT_ROLE_DISPLAY_REQUIRED')
    store = OriginalOwnerRunStore(owner)
    try:
        pair = store.read_publication(locator['run_id'], revision=locator['revision'])
    except store.archived_restore_error as error:
        raise ValueError(str(error)) from error
    need(workflow_reference(pair['state']) == locator, 'EXACT_ORIGINAL_ROLE_DISPLAY_HISTORY_REQUIRED')
    return pair['events']


def _whole_domains_verified(owner, prepared, whole):
    if whole['state'] != 'COMPLETED':
        return True
    try:
        assessment_domain_results(owner, prepared, whole['sealed_result'])
    except (AttributeError, KeyError, TypeError, ValueError):
        return False
    return True


def read_original_workflow_terminal(owner, retained, workflow):
    """Observe exact saved role and domain dispositions for release only."""
    current = retained['scientific_input_ref']
    prepared = parent_input(owner, current)
    base = saved_task_command(current, prepared['capture']['observation'], retained['request_id'])
    store = OriginalOwnerRunStore(owner)
    binding, latest = [], []
    if 'agent_run_ref' in workflow:
        locator = workflow['agent_run_ref']
        if 'agent_run' in workflow or type(locator) is not dict or locator.get('run_id') != retained['run_id']:
            return None
        revision = locator.get('revision')
    else:
        embedded = workflow['agent_run']
        revision = embedded['state']['revision']
    if type(revision) is not int or revision < 0:
        return None
    try:
        historical = store.read_publication(retained['run_id'], revision=revision,
            owner_binding_sink=binding, latest_state_sink=latest)
    except ValueError as error:
        if str(error) == 'EIGHT_AGENT_PUBLICATION_REVISION_NOT_FOUND':
            return None
        raise
    published = historical['state']
    state, = latest
    command = state['command']
    if 'agent_run_ref' in workflow:
        if workflow_reference(published) != locator:
            return None
    elif canonical(historical) != canonical(embedded):
        return None
    if (state['run_id'] != _run_id(command) or published['run_id'] != retained['run_id']
            or state['revision'] < published['revision']
            or published['command'] != command or len(binding) != 1
            or not _matches_task_command(base, command, binding[0])):
        return None
    port = CanonicalAssessmentPort(owner, current, command, prepared)
    namespace = owner.entry.namespace
    whole = namespace.assessment_operation_state(current)
    if not _whole_domains_verified(owner, prepared, whole):
        return None
    states = port.domain_states(whole=whole)
    if not _domain_operations_known({'assessment': whole, **states}):
        return None
    operations = []
    for role_id, role in state['roles'].items():
        old = published['roles'][role_id].get('dispatch') or {}
        dispatch = role.get('dispatch') or {}
        published_unfinished = Coordinator._unfinished_dispatch(published['roles'][role_id])
        if published_unfinished and old.get('operation_id') != dispatch.get('operation_id'):
            return None
        if not (published_unfinished or Coordinator._unfinished_dispatch(role)):
            continue
        domain = next((name for name, domain_role in DOMAIN_ROLES.items() if role_id == domain_role), None)
        if (dispatch['input_fingerprint'] != fingerprint_from_observation(role_id, command, dispatch)
                or dispatch['operation_id'] != 'mas-agent-tool:sha256:' + sha256_json({'run_id': retained['run_id'],
                    'role_id': role_id, 'input_fingerprint': dispatch['input_fingerprint'], 'tool': dispatch['tool']})):
            return None
        if domain is None or dispatch['tool'].get('tool_id') != 'canonical:' + domain:
            return None
        ref = port.domain_refs[domain]
        if (dispatch['inputs'] != {'domain': domain, 'consumed_input_sha256': ref['input_sha256'], 'scope': ref['scope']}
                or dispatch['input_refs'] != [{'sha256': ref['input_sha256']}]):
            return None
        disposition = states[domain]
        if (dispatch.get('status') == 'not_started' and disposition['state'] in ('NOT_STARTED', 'PREPARED')
                and (dispatch.get('reason') == 'OWNER_STOP_BEFORE_TOOL_ENTRY'
                    or dispatch.get('reconciliation_receipt') == {'status': 'not_started',
                        'operation_id': dispatch['operation_id'], 'reason': 'ORIGINAL_FIXED_ENTRY_NO_CLAIM_BEFORE_NUMERICS'})):
            # The persisted original no-entry decision supplies the proof.
            # Domain absence alone cannot settle an unfinished intent.
            continue
        if disposition['state'] not in ('COMPLETED', 'FAILED', 'INTERRUPTED'):
            return None
        try:
            exact = namespace.resolve_start(ref['preparation_id'], 'canonical-domain-analyze:' + ref['input_sha256'],
                                            ref['scope'], ref['input_sha256'])
        except ValueError:
            return None
        if exact != disposition:
            return None
        operations.append({'role_id': role_id, 'operation_id': dispatch['operation_id'],
                           'job_id': exact['job_id'], 'state': exact['state']})
    return {'instance_id': retained['instance_id'], 'run_id': state['run_id'], 'revision': state['revision'],
            'operations': operations, 'domain_states': {domain: row['state'] for domain, row in states.items()},
            'assessment_state': whole['state']}


def original_workflow_role_writes_known(owner, current, prepared, *, original_command=None):
    """Keep legacy model-error settlement from overlooking a role intent."""
    request = _component_path_b_request(current, original_command)
    base = saved_task_command(current, prepared['capture']['observation'], request)
    store = OriginalOwnerRunStore(owner)
    try:
        _, pair = _saved_task_pair(store, base, use_held=False)
    except store.archived_restore_error:
        return False  # A restore obligation is never proof that no role wrote.
    except ValueError as error:
        if str(error) != 'EIGHT_AGENT_RUN_NOT_FOUND':
            raise
        return True
    state = pair['state']
    retained = {'instance_id': current['scope']['component_instance_id'], 'scientific_input_ref': current,
                'request_id': request, 'run_id': state['run_id']}
    return read_original_workflow_terminal(owner, retained, {'agent_run': pair}) is not None


def _adopt_completed_workflow(owner, store, current, command, prepared, task_command, batch):
    """Reuse a verified owning run without registering another role operation."""
    if not generation_fields(command) or batch is None:
        return None
    uid = current['scope']['component_instance_id']
    selected = batch['adopted_role_workflows'].get(uid)
    if selected is None:
        return None
    sources, candidates, analysis = selected
    if (sources != [current] or len(candidates) != 1 or analysis['accepted_model_ref'] != batch['ref']
            or analysis['input_context_sha256'] != batch['input_context_sha256']):
        return None
    locator, request = candidates[0]
    if request == command['request_id']:
        return None
    base = saved_task_command(current, prepared['capture']['observation'], request)
    binding = []
    try:
        pair = store.read_publication(locator['run_id'], owner_binding_sink=binding, state_only=True)
    except store.archived_restore_error:
        return None  # A display witness cannot attest all live decision inputs.
    except ValueError as error:
        if str(error) == 'EIGHT_AGENT_RUN_NOT_FOUND':
            return None
        raise
    state = pair['state']
    previous = state['command']
    need(len(binding) == 1 and workflow_reference(state) == locator
         and _matches_task_command(base, previous, binding[0]), 'PATH_B_EXACT_ADOPTED_ROLE_REFERENCE_REQUIRED')
    if (previous.get('decision_policy_version') != task_command.get('decision_policy_version')
            or not autonomous(previous)
            or previous.get('diagnostic_receipt_format') != task_command.get('diagnostic_receipt_format')
            or state['task_status'] != 'completed' or _unfinished_roles(state)):
        return None
    port = CanonicalAssessmentPort(owner, current, task_command, prepared)
    if port.stop_requested():
        return None
    whole = owner.entry.namespace.assessment_operation_state(current)
    if whole['state'] != 'COMPLETED' or not _whole_domains_verified(owner, prepared, whole):
        return None
    observations = port.observe(task_command, adopted_roles=state['roles'])
    if observations['completion_scope'] != state.get('completion_scope'):
        return None
    for role_id in output_roles(task_command):
        role = state['roles'][role_id]
        observation = normalize_role(role_id, task_command, observations['roles'][role_id])
        if (role['task_status'] != 'completed' or role.get('operation_outcome') != 'settled'
                or role['input_fingerprint'] != observation['input_fingerprint']
                or role.get('eligibility') != observation.get('eligibility')
                or role.get('dependency_result_refs', {}) != observation.get('dependency_result_refs', {})
                or role.get('adoption_dependencies', []) != observation.get('adoption_dependencies', [])):
            return None
        if (observation.get('tool') or {}).get('side_effect') == 'read':
            observation = Coordinator._settled_read_observation(role, observation)
            if observation.get('operation_outcome') != 'settled':
                return None
            for result in observation['accepted_result_refs']:
                if diagnostic_evidence(role, result) != observation['inputs']:
                    return None
        if (role.get('adopted_result_refs') != observation.get('accepted_result_refs', [])
                or role['result_status'] != observation['result_status']
                or role.get('missing_fields') != observation['missing_fields']):
            return None
    if port.stop_requested():
        return None
    _record_role_progress(owner, current, state, adopted=True)
    return {**_path_b_response(pair, settled=True, reused=True), 'adopted_role_request_id': request}


def _run_path_b(owner, command, compact_role_progress, reads):
    current = {key: copy.deepcopy(command[key]) for key in ("preparation_id", "input_sha256", "scope")}
    prepared = parent_input(owner, current)
    base_command = saved_task_command(current, prepared['capture']['observation'], command['request_id'])
    store = OriginalOwnerRunStore(owner)
    task_command = _current_task_command(store, base_command)
    saved_pair = None
    try:
        _, saved_pair = _saved_task_pair(store, base_command)
    except ValueError as error:
        if str(error) != 'EIGHT_AGENT_RUN_NOT_FOUND': raise
    owner._revalidate(prepared)
    if saved_pair is None and compact_role_progress:
        batch = getattr(owner, '_model_analysis_batch', None)
        if batch is not None and 'adopted_role_workflows' in batch:
            adopted = _adopt_completed_workflow(owner, store, current, command, prepared, task_command, batch)
            if adopted is not None:
                return adopted
    if saved_pair is not None:
        saved_state = saved_pair['state']
        whole = owner.entry.namespace.assessment_operation_state(current)
        # An existing run retains its receipt representation under the same
        # Owner and exact frozen command, including when it is resumed.
        if (_matches_task_command(base_command, saved_state['command'],
                {'pipeline_policy_ref': store._authority.policy_ref})):
            task_command = saved_state['command']
        is_current = saved_state['command'] == task_command
        if not _whole_domains_verified(owner, prepared, whole):
            return _path_b_response(saved_pair, settled=False)
        saved_settled = _path_b_settled(saved_state, whole)
        if saved_settled and saved_state['task_status'] in ('cancelled', 'failed'):
            port = CanonicalAssessmentPort(owner, current, saved_state['command'], prepared)
            saved_settled = _domain_operations_known(port.domain_states(whole=whole))
        if (is_current and saved_settled) or (not is_current and not saved_settled):
            # A previous Owner's unresolved run is retained under its own identity.
            if saved_settled and whole['state'] == 'COMPLETED':
                recover_reference_parent_head(owner,current,whole['sealed_result'])
            _record_role_progress(owner, current, saved_state)
            owner.path_b_publication = saved_pair
            if not compact_role_progress:
                publish_path_b(owner, saved_pair, accepted_model_ref=prepared.get('accepted_model_ref'))
            return _path_b_response(saved_pair, settled=saved_settled, reused=saved_settled)
    installed = getattr(owner.service.pipeline_authority, '_installed_runtime', None)
    domain_scope = nullcontext
    if compact_role_progress and installed is not None and getattr(installed, '_library_read_scope', None) is None:
        from normal_entry_pool_bridge_r1 import protected_admission_replay

        def open_reads():
            reads.enter_context(protected_admission_replay())
            reads.enter_context(installed.library_read_scope())

        @contextmanager
        def original_domain_scope():
            # Domain claims, revalidation, kernels and seals keep their original scope.
            reads.close()
            yield
            open_reads()

        open_reads()
        domain_scope = original_domain_scope
    port = CanonicalAssessmentPort(owner, current, task_command, prepared, domain_scope=domain_scope)
    last_progress = None

    def after_saved_state(state):
        nonlocal last_progress
        try:
            _record_role_progress(owner, current, state)
            last_progress = state['revision']
        except Exception as error:
            owner.entry.secondary_failures.append(error)

    def after_saved(run_id, revision):
        try:
            pair = store.read_publication(run_id)
            need(pair['state']['revision'] == revision, 'PATH_B_SAVED_PUBLICATION_REVISION_CHANGED')
            owner.path_b_publication = pair
            if publish_path_b(owner, pair, accepted_model_ref=prepared.get('accepted_model_ref')):
                publish = getattr(owner, '_publish_saved_view', None)
                if callable(publish):publish()
        except Exception as error:
            # Read-only presentation failure cannot change an owning tool call.
            owner.entry.secondary_failures.append(error)
    coordinator = Coordinator(store, port, after_saved=None if compact_role_progress else after_saved,
                              after_saved_state=after_saved_state)
    if saved_pair is None or saved_pair['state']['command'] != task_command:
        coordinator.start(task_command)
    state = coordinator.resume(_run_id(task_command))
    reads.close()
    whole = owner.entry.namespace.assessment_operation_state(current)
    domain_states = port.domain_states(whole=whole)
    stopped_before_assembly = port.stop_requested()
    if (stopped_before_assembly and state['task_status'] == 'completed' and not _unfinished_roles(state)
            and whole['state'] == 'PREPARED' and _domain_operations_known(domain_states)):
        state = coordinator.cancel(state['run_id'], 'owner-stop:' + state['run_id'])
    elif (state['task_status'] not in ('cancelled', 'failed') and not _unfinished_roles(state)
            and not stopped_before_assembly and whole['state'] in ('PREPARED', 'COMPLETED')
            and all(row['state'] == 'COMPLETED' for row in domain_states.values())):
        whole = assemble_domains(owner, current)
    pair = coordinator.read_publication(state["run_id"])
    need(pair['state']['revision'] == state['revision'], 'PATH_B_SAVED_PUBLICATION_REVISION_CHANGED')
    if pair['state']['revision'] != last_progress:
        _record_role_progress(owner, current, pair['state'])
    owner.path_b_publication = pair
    if not compact_role_progress:publish_path_b(owner, pair, accepted_model_ref=prepared.get('accepted_model_ref'))
    return _path_b_response(pair, settled=_domain_operations_known(domain_states) and _path_b_settled(state, whole)
                            and _whole_domains_verified(owner, prepared, whole))


def _joined_instance(view, pair, *, accepted_model_ref=None, instance=None, model_head_sha256=None):
    state=pair['state'];command=state['command'];freeze=command['freeze_ref'];instances=command['instance_refs']
    if len(instances)!=1:return None
    if instance is None:
        rows=[row for row in view.get('component_instances',[]) if row.get('instance_id')==instances[0]['instance_id']]
        if len(rows)!=1:return None
        instance=rows[0]
    if instance.get('instance_id')!=instances[0]['instance_id']:return None
    current=instance.get('preparation_ref')
    model_ref=view.get('accepted_model_ref')
    if accepted_model_ref is not None and model_ref!=accepted_model_ref:
        adoption=instance.get('scientific_input_adoption') or {}
        if (model_head_sha256 is None or adoption.get('owning_model_head_sha256')!=model_head_sha256
                or adoption.get('accepted_model_ref')!=model_ref
                or adoption.get('source_accepted_model_ref')!=accepted_model_ref
                or current is None or adoption.get('scientific_input_ref')!=current
                or instance.get('model_binding',{}).get('accepted_model_ref')!=model_ref):return None
    if current is None:
        if len(view.get('component_instances',[]))!=1 or view.get('input_sha256')!=freeze['sha256']:return None
    elif (current['input_sha256']!=freeze['sha256'] or freeze['record_sha256']!=current['input_sha256']
          or any(freeze['identity'].get(key)!=current['scope'].get(key) for key in
                 ('project_id','assessment_session_id','snapshot_id','catalogue_ref'))
          or current['scope']['native_document_unique_id']!=instances[0]['identity_binding']['document_id']):return None
    return instance


def _saved_role_publication(view, pair, *, accepted_model_ref=None, witness=None, base_request_id=None):
    instance=_joined_instance(view,pair,accepted_model_ref=accepted_model_ref)
    if instance is None or instance.get('preparation_ref') is None:return
    uid=instance['instance_id']
    record={'instance_id':uid,'scientific_input_ref':copy.deepcopy(instance['preparation_ref']),
        'accepted_model_ref':copy.deepcopy(view.get('accepted_model_ref')),
        'agent_run':copy.deepcopy(pair if witness is None and base_request_id is None else
                                  _role_display(pair['state'], witness=witness, base_request_id=base_request_id))}
    view['saved_role_publications']=[row for row in view.get('saved_role_publications',[]) if row['instance_id']!=uid]+[record]
    status={'instance_id':uid,'scientific_input_ref':copy.deepcopy(instance['preparation_ref']),'status':'available','reason_codes':[]}
    view['role_publication_status']=[row for row in view.get('role_publication_status',[]) if row['instance_id']!=uid]+[status]


def publish_path_b(owner, pair, *, accepted_model_ref=None, witness=None, base_request_id=None):
    if getattr(owner, '_held_model_publication', None) is not None:
        # The original role commit already marked this instance for publication.
        return owner.refresh_model_publication() is not None
    if owner.publication is None:return False
    before=owner.publication;view=json.loads(before)
    if not project_path_b(view,pair,accepted_model_ref=accepted_model_ref,witness=witness):return False
    _saved_role_publication(view,pair,accepted_model_ref=accepted_model_ref,witness=witness,
                            base_request_id=base_request_id)
    _project_building_soc(view)
    after=canonical(view)
    if after==before:return False
    owner.publication=after
    return True


def _saved_display_pair(store, command, retained=None, *, state_only=False):
    """Only current display may read the retired terminal projection."""
    archives = []
    try:
        actual, pair = _saved_task_pair(store, command, retained, state_only=state_only,
                                        archived_display_candidates=archives)
        return actual, pair, None
    except store.archived_restore_error:
        matches = []
        for candidate, error in archives:
            witness = store.read_retired_publication(error.identity, archive_ref=error.archive_ref)
            if witness is None:
                continue
            state = witness['projection']
            actual = state['command']
            need((candidate is None or actual == candidate)
                 and _matches_task_command(command, actual, witness['owner_binding']),
                 'PATH_B_ORIGINAL_COMMAND_CHANGED')
            matches.append((actual, {'state': state}, witness))
        need(len(matches) <= 1, 'PATH_B_MULTIPLE_RETIRED_ROLE_PUBLICATIONS')
        if not matches:
            raise
        return matches[0]


def _adopted_analysis_index(publications, accepted):
    index = {}
    for publication in publications:
        analysis = publication.get('model_analysis') or {}
        if (analysis.get('path_id') != 'Path_B' or analysis.get('state') != 'COMPLETED'
                or analysis.get('accepted_model_ref') != accepted
                or analysis.get('context_status') == 'saved_under_previous_project_inputs'
                or analysis.get('analysis_status') == 'OUTCOME_UNKNOWN'
                or analysis.get('operation_outcome') == 'unknown'):
            continue
        prepared = {}
        outcomes = {}
        for current in analysis.get('scientific_input_refs', ()):
            prepared.setdefault(current['scope']['component_instance_id'], []).append(current)
        for row in analysis.get('workflow_outcomes', ()):
            locator = row.get('agent_run_ref')
            if type(locator) is dict and locator.get('schema_version') == WORKFLOW_REFERENCE:
                outcomes.setdefault(row['instance_id'], []).append(row)
        for uid in prepared.keys() & outcomes.keys():
            sources = prepared[uid]
            default_request = _component_path_b_request(sources[0], analysis)
            candidates = [(row['agent_run_ref'], row.get('adopted_role_request_id', default_request))
                          for row in outcomes[uid]]
            index.setdefault(uid, []).append((sources, candidates, analysis))
    return index


def _persisted_adopted_analysis(store, accepted):
    """Read the Owner's exact predecessor for this current accepted model."""
    namespace = store.entry.namespace
    read = getattr(namespace, 'adopted_model_analysis_predecessor', None)
    if accepted is None or read is None:
        return {}
    selected = read(store.project['scope'], accepted)
    if selected is None:
        return {}
    ref, intent, sealed = (selected[key] for key in ('intent_ref', 'intent', 'sealed_result'))
    value = sealed['result']
    need(ref['scope'] == accepted['scope']
         and ref['preparation_id'] == 'model-analysis-intent:' + ref['input_sha256']
         and sha256_json(intent) == ref['input_sha256']
         and intent['schema_version'] == 'mas-canonical-model-analysis-intent/1.0'
         and intent['accepted_model_ref'] == accepted and intent['path_id'] == 'Path_B'
         and value.get('scope') == ref['scope']
         and value.get('input_sha256') == ref['input_sha256']
         and value.get('accepted_model_ref') == accepted and value.get('sealed') is True
         and value.get('input_context_sha256') == intent['input_context_sha256'],
         'PATH_B_EXACT_ADOPTED_MODEL_ANALYSIS_REQUIRED')
    status = value.get('analysis_status')
    facts = value.get('facts') or {}
    if (status not in ('COMPLETED', 'WAITING', 'STOPPED') or facts.get('analysis_status', status) != status
            or any(row.get('operation_outcome') == 'unknown' or row.get('unsettled_workflow_refs')
                   for row in (value, facts))):
        return {}
    return {'model_analysis': {'path_id': 'Path_B', 'state': 'COMPLETED', 'accepted_model_ref': accepted,
        **generation_fields(intent), 'analysis_status': status,
        'input_context_sha256': intent['input_context_sha256'],
        'scientific_input_refs': value.get('scientific_input_refs', ()),
        'workflow_outcomes': [model_workflow_outcome(row['instance_id'], row)
                              if type(row.get('agent_run')) is dict else row
                              for row in value.get('workflow_outcomes', ())]}}


def adopted_role_workflows(owner, accepted):
    store = OriginalOwnerRunStore(owner)
    index = _adopted_analysis_index((_persisted_adopted_analysis(store, accepted),), accepted)
    return {uid: rows[0] for uid, rows in index.items() if len(rows) == 1}


def _adopted_role_locator(store, view, prior, available, current, adoption_index):
    """Locate one previously adopted run from exact saved publication evidence."""
    uid = current['scope']['component_instance_id']
    accepted = view.get('accepted_model_ref')
    held = getattr(store.controller, '_held_model_publication', None)
    header = {}
    candidates = [available] if available else []
    if held is not None and held.manifest['descriptor']['accepted_model_ref'] == accepted:
        header = held.manifest['header']
        if not candidates and uid in held.summaries:
            packet = json.loads(held.detail(held.summaries[uid]['detail_ref']['sha256']))
            need(packet['instance_id'] == uid and packet['accepted_model_ref'] == accepted,
                 'PATH_B_EXACT_ADOPTED_ROLE_REFERENCE_REQUIRED')
            candidates = packet['saved_role_publications']
    for row in candidates:
        if (row.get('instance_id') == uid and row.get('accepted_model_ref') == accepted
                and row.get('scientific_input_ref') == current):
            pair = row['agent_run']
            if pair.get('schema_version') == 'mas-canonical-role-display/1.0':
                return pair['agent_run_ref'], pair.get('base_request_id') or _component_path_b_request(current)
            if type(pair.get('state')) is dict:
                state = pair['state']
                request = state['command']['request_id'].split(':decision:', 1)[0].split(':owner:', 1)[0]
                return workflow_reference(state), request
    if 'publication' not in adoption_index:
        adoption_index['publication'] = _adopted_analysis_index((view, prior, header), accepted)
    for kind in ('publication', 'original'):
        if kind not in adoption_index:
            adoption_index[kind] = _adopted_analysis_index((_persisted_adopted_analysis(store, accepted),), accepted)
        for sources, candidates, analysis in adoption_index[kind].get(uid, ()):
            if current in sources:
                need(sources == [current] and len(candidates) == 1, 'PATH_B_MULTIPLE_ADOPTED_ROLE_LOCATORS')
                return candidates[0]
    return None


def _read_adopted_role_display(store, current, prepared, locator, request):
    """Read exact prior role evidence already adopted by this display."""
    base = saved_task_command(current, prepared['capture']['observation'], request)
    binding, witness = [], None
    try:
        pair = store.read_publication(locator['run_id'], owner_binding_sink=binding, state_only=True)
        state = pair['state']
        need(len(binding) == 1 and workflow_reference(state) == locator,
             'PATH_B_EXACT_ADOPTED_ROLE_REFERENCE_REQUIRED')
        owner_binding = binding[0]
    except store.archived_restore_error as error:
        witness = store.read_retired_publication(error.identity, archive_ref=error.archive_ref)
        if witness is None:
            raise
        need(witness['agent_run_ref'] == locator, 'PATH_B_EXACT_ADOPTED_ROLE_REFERENCE_REQUIRED')
        state = witness['projection']
        pair = {'state': state}
        owner_binding = witness['owner_binding']
    need(_matches_task_command(base, state['command'], owner_binding), 'PATH_B_ORIGINAL_COMMAND_CHANGED')
    if _unfinished_roles(state):
        return None
    if state['task_status'] not in ('completed', 'cancelled', 'failed'):
        # The archive witness proves no unfinished dispatch. A legacy waiting
        # witness additionally needs the exact whole result that settled it.
        if (witness is None or state['task_status'] != 'waiting'
                or not _path_b_settled(state, store.entry.namespace.assessment_operation_state(current))):
            return None
    return state['command'], pair, witness


def restore_model_roles(owner, view, previous, prepared_rows, *, changed_instance_ids=(), model_head_sha256=None):
    """Original Owner read-only restoration; no start/resume/claim/tool call."""
    prior=json.loads(previous) if type(previous) is bytes else previous or {}
    if prior.get('accepted_model_ref')!=view.get('accepted_model_ref'):prior={}
    old_status={row['instance_id']:row for row in prior.get('role_publication_status',[])}
    old_roles={row['instance_id']:row for row in prior.get('saved_role_publications',[])}
    old_instances={row['instance_id']:row for row in prior.get('component_instances',[])}
    status=[];roles=[];store=None;adoption_index={}
    generation=selected_generation_fields(owner, 'Path_B')
    prepared_by_uid={row['scope']['component_instance_id']:row for row in prepared_rows}
    for instance in view.get('component_instances',[]):
        current=instance.get('preparation_ref')
        if current is None:continue
        uid=instance['instance_id']
        request=_component_path_b_request(current, {'path_id':'Path_B', **generation})
        lookup={'lookup_request_id':request} if generation else {}
        available=old_roles.get(uid)
        if (uid not in changed_instance_ids and available and available.get('scientific_input_ref')==current
                and (not generation or available.get('lookup_request_id')==request)
                and (instance is old_instances.get(uid) or (available['agent_run'].get('schema_version')
                    != 'mas-canonical-role-display/1.0' and project_path_b(view,available['agent_run'],
                    accepted_model_ref=available['accepted_model_ref'],instance=instance)))):
            roles.append(available)
            status.append({'instance_id':uid,'scientific_input_ref':copy.deepcopy(current),
                           'status':'available','reason_codes':[],**lookup});continue
        retained=old_status.get(uid)
        if (uid not in changed_instance_ids and retained and retained.get('scientific_input_ref')==current
                and (not generation or retained.get('lookup_request_id')==request)
                and retained['status']!='available' and not (retained['status']=='historical_not_current'
                    and (instance.get('scientific_input_adoption') or {}).get('owning_model_head_sha256')==model_head_sha256
                    and model_head_sha256 is not None)):
            status.append(retained);continue
        prepared=prepared_by_uid.get(uid)
        if prepared is None or prepared['scope']!=current['scope']:continue
        record={'instance_id':uid,'scientific_input_ref':copy.deepcopy(current),**lookup}
        try:
            command=saved_task_command(current,prepared['capture']['observation'],request)
            if store is None:store=OriginalOwnerRunStore(owner)
            base_request=request
            try:
                command,pair,witness=_saved_display_pair(store,command,available['agent_run'] if available else None,state_only=True)
            except ValueError as error:
                if not generation or str(error)!='EIGHT_AGENT_RUN_NOT_FOUND':
                    raise
                adopted=_adopted_role_locator(store, view, prior, available, current, adoption_index)
                if adopted is None or adopted[1]==request:
                    raise
                locator,base_request=adopted
                saved=_read_adopted_role_display(store,current,prepared,locator,base_request)
                if saved is None:
                    raise
                command,pair,witness=saved
            record['run_id']=pair['state']['run_id']
            need(pair['state']['command']==command,'PATH_B_EXACT_SAVED_ROLE_COMMAND_REQUIRED')
            if not project_path_b(view,pair,accepted_model_ref=prepared.get('accepted_model_ref'),instance=instance,
                                  model_head_sha256=model_head_sha256,witness=witness):
                record.update(status='historical_not_current',reason_codes=['PATH_B_SAVED_ROLE_NOT_CURRENT_MODEL_INPUT'])
            else:
                roles.append({'instance_id':uid,'scientific_input_ref':copy.deepcopy(current),
                    'accepted_model_ref':copy.deepcopy(view.get('accepted_model_ref')),
                    'agent_run':_role_display(pair['state'],witness=witness,base_request_id=base_request),
                    **lookup})
                record.update(status='available',reason_codes=[])
        except (ValueError,KeyError,TypeError,OSError,RuntimeError) as error:
            missing=isinstance(error,ValueError) and str(error)=='EIGHT_AGENT_RUN_NOT_FOUND'
            if store is not None and isinstance(error, store.archived_restore_error):
                record.update(status='archived_restore_required',reason_codes=[str(error)],run_id=error.identity,
                              archive_ref=copy.deepcopy(error.archive_ref))
            else:
                record.update(status='not_recorded' if missing else 'technical_failure',reason_codes=[str(error)])
                if not missing:owner.entry.secondary_failures.append(error)
        status.append(record)
    if roles:
        view['saved_role_publications']=roles
        _project_role_execution(view,roles[-1]['agent_run']['state'])
    view['role_publication_status']=status
    _project_building_soc(view)
    analysis=view.get('model_analysis') or {}
    # Preserve original bytes/error codes; classify only the known presentation
    # failure in a separate diagnostic, never as absent source material evidence.
    view['execution_diagnostics']=[{'status':'technical_failure','phase':'path_b_publication','instance_id':uid,
        'reason_code':'PATH_B_EXECUTION_CONTAINER_NOT_PUBLISHED','original_reason_code':code,
        'original_request_id':analysis.get('request_id'),'original_result_ref':copy.deepcopy(analysis.get('original_result_ref'))}
        for uid,codes in analysis.get('reason_codes',{}).items() for code in codes
        if code=="COMPONENT_ANALYSIS_LOCAL_GAP:'execution'"]


def _soc_fact(field, label, refs):
    sources = [{key:ref[key] for key in ('record_ref', 'validation_ref') if key in ref}
        | {'field_pointer':ref['binding']['field_pointer'], 'source_profile_id':ref['binding']['source_profile_id'],
           'use_identity':ref['binding']['use_identity']}
        | {key:ref[key] for key in ('parent_field_pointer','parent_field_value_sha256') if key in ref}
        for ref in refs]
    return {'type':field.get('field') or field.get('property') or label, 'value':copy.deepcopy(field.get('value')),
        'unit':field.get('unit'), 'grain':field.get('evidence_grain') or 'material',
        'object_scope':copy.deepcopy(field.get('object_scope')), 'applicability':copy.deepcopy(field.get('applicability')),
        'anchor_ids':copy.deepcopy(field.get('anchor_ids')), 'standard':copy.deepcopy(field.get('standard')),
        'comparator':copy.deepcopy(field.get('comparator')), 'scope_note':copy.deepcopy(field.get('scope_note')),
        'sources':sources, 'identity_status':'bound' if sources else 'unbound',
        **{key:copy.deepcopy(field[key]) for key in ('lexeme','evidence','source_placeholder',
            'source_line','source_line_lexeme') if key in field}}


def _mapped_soc_items(entry, evidence):
    """Group identical typed source values and retain distinct declarations."""
    grouped = {}
    explicit_items = set()
    for row in entry.get('provisional_SOC_fields', []):
        field, ref = row['field'], row['source']
        parent = {**ref['binding'], 'field_pointer':ref['parent_field_pointer']}
        if (ref['record_ref'] != evidence['record_ref'] or field.get('value') is None
                or field.get('source_placeholder') is True
                or not any(view.get('record_ref') == ref['record_ref']
                    and view.get('validation_ref') == ref['validation_ref'] and view.get('binding') == parent
                    for view in entry['source_refs'])):
            continue
        if type(field['value']) is str and field['value'].strip() in ('','-','—'):
            continue
        if row['source_class'] == 'explicit_SOC':
            explicit_items.add(digest([field.get('field') or field.get('property'),field['value']]))
        property_ = field['property']
        unit = field.get('unit')
        unit_key = unit.replace(' ','').replace('²','2') if type(unit) is str else unit
        standard = field.get('standard')
        standard_key = standard.replace(' ','') if type(standard) is str else standard
        value_key = str(Decimal(str(field['value'])).normalize()) if type(field['value']) in (int,float) else field['value']
        key = (property_,unit_key,standard_key,value_key)
        group = grouped.setdefault(key,{'selected':row,'refs':{},'declarations':{}})
        group['refs'][digest(ref)] = ref
        group['declarations'][digest(row)] = row
        # Prefer a directly declared SOC fact, then the original lexical source row.
        weight = lambda entry: (entry['source_class']=='explicit_SOC', bool(entry['field'].get('lexeme')))
        if weight(row) > weight(group['selected']):
            group['selected'] = row

    # A scalar without a standard can support one exact named declaration, not
    # collapse two distinct standards or different source values.
    for key in tuple(grouped):
        property_,unit,standard,value = key
        if standard is not None:
            continue
        matching = [other for other in grouped if other[0:2] == (property_,unit)
                    and other[2] is not None and other[3] == value]
        if len(matching) == 1:
            source = grouped.pop(key)
            grouped[matching[0]]['refs'].update(source['refs'])
            grouped[matching[0]]['declarations'].update(source['declarations'])
    for key in tuple(grouped):
        property_,unit,standard,value = key
        if property_ != 'thermal_conductivity_w_mk':
            continue
        design = ('design_thermal_conductivity_w_mk',unit,standard,value)
        if design in grouped:
            # The unqualified scalar can repeat a source row explicitly marked
            # Bemessungswert. Keep the original evidence and its narrower label.
            source = grouped.pop(key)
            grouped[design]['refs'].update(source['refs'])
            grouped[design]['declarations'].update(source['declarations'])
    variants = {}
    for property_,unit,standard,value in grouped:
        variants.setdefault((property_,unit,standard),set()).add(value)
    output = []
    for (property_,unit,standard,_), group in grouped.items():
        row = group['selected']
        original = row['field']
        label = original.get('field') or property_
        field = {key:value for key,value in original.items() if key != 'field'}
        if property_ in ('glazing_ug_w_m2k','visible_light_transmittance','solar_g_value',
                          'airborne_sound_reduction_db','weighted_sound_reduction_index','sound_class_source'
                          ) and entry['slot_id'] == 'window_glazing':
            field.setdefault('evidence_grain','declared_glazing_product')
        refs = list(group['refs'].values())
        value = field['value']
        unit_label = field.get('unit')
        message = json.dumps(value,ensure_ascii=False) if type(value) is bool else str(value)
        if type(value) in (int,float) and unit_label:
            message += ' ' + unit_label
        output.append({'display_name':'Provisional source fact: ' + label, 'status':'available',
            'message':message + ' — User-provided material evidence. Not independently verified. Project applicability is unassessed.',
            'scope':'material_source_fact_not_project_or_assembly_performance',
            'fact':_soc_fact(field,label,refs),
            'conflicting_declarations':len(variants[(property_,unit,standard)]) > 1,
            'source_evidence':[copy.deepcopy({**evidence, 'source_declarations':list(group['declarations'].values())})]})
    return output, explicit_items


def _source_soc_items(entry):
    source = entry.get("source_SOC") or {}
    if not isinstance(source, dict):
        return []
    evidence = entry.get("source_evidence")
    reviewed = source.get("reviewed_source_performance_fields")
    if not isinstance(reviewed, list):
        reviewed = []
    field_refs = []
    for ref in entry.get("source_refs", []):
        record = ref.get("record_ref") or {}
        binding = ref.get("binding") or {}
        use = binding.get("use_identity") or {}
        if (record.get("permanent_id") and record.get("record_version") and record.get("sha256")
                and ref.get("validation_ref") and binding.get("source_profile_id") and use.get("use_id")
                and use.get("canonical_slot_id") == entry["slot_id"]
                and binding.get("field_pointer", "").endswith(("/source_SOC", "/physical", "/physical_profile"))):
            field_refs.append(ref)
    field_refs.sort(key=digest)
    items = [{"display_name": "Source fact: " + field["label"],
        "status": "unknown" if not field_refs else "not_declared" if field.get("value") in (None, "", "-") else "available",
        "message": str(field.get("value")) + (" — " + str(field["scope_note"]) if field.get("scope_note") else ""),
        "scope": "material_source_fact_not_project_or_assembly_performance",
        "fact":_soc_fact(field, field["label"], field_refs),
        "source_evidence": [copy.deepcopy(evidence)] if evidence else []}
        for field in reviewed if isinstance(field, dict) and isinstance(field.get("label"), str)
        and field.get("section") is not True]
    if not (evidence and evidence.get("evidence_maturity") == "user_provided"
            and evidence.get("formal_review_status") == "not_independently_verified"
            and evidence.get("calculation_scope") == "provisional_early_screening"):
        return items

    record = evidence.get("record_ref") or {}
    if record.get("producer_domain") != "user_provided":
        return items
    field_refs = [ref for ref in field_refs if ref["record_ref"] == record]
    mapped, exact_explicit = _mapped_soc_items(entry,evidence)
    items.extend(mapped)
    facts = source.get("facts")
    if not field_refs or not isinstance(facts, list):
        return items

    for fact in facts:
        if not isinstance(fact, dict) or fact.get("section") is True:
            continue
        label = fact.get("field") or fact.get("property")
        value, unit = fact.get("value"), fact.get("unit")
        if not isinstance(label, str) or not label.strip() or type(value) not in (type(None), str, bool, int, float):
            continue
        status = fact.get("status")
        if status not in ("not_declared", "not_applicable", "unknown"):
            missing = (value is None or (isinstance(value, str) and value.strip() in ("", "-", "—"))
                       or fact.get("source_placeholder") is True)
            status = "not_declared" if missing else "available"
        if status == "available" and digest([label,value]) in exact_explicit:
            continue
        if status == "available":
            message = json.dumps(value) if isinstance(value, bool) else str(value)
            if type(value) in (int, float) and isinstance(unit, str) and unit:
                message += " " + unit
        else:
            message = {"not_declared": "Not declared", "not_applicable": "Not applicable", "unknown": "Unknown"}[status]
        detail = {key: fact[key] for key in ("field", "property", "value", "lexeme", "unit", "standard", "status",
                  "applicability", "comparator", "evidence_grain", "object_scope", "anchor_ids", "source_placeholder") if key in fact}
        items.append({"display_name": "Provisional source fact: " + label, "status": status,
            "message": message + " — User-provided material evidence. Not independently verified. Project applicability is unassessed.",
            "scope": "material_source_fact_not_project_or_assembly_performance",
            "fact":_soc_fact(fact, label, field_refs),
            "source_evidence": [copy.deepcopy({**evidence, "field_refs": field_refs, "source_fact": detail})]})
    return items


def _project_role_execution(view, state):
    view.setdefault("execution", {})["path_b"] = {"status": state["task_status"], "run_id": state["run_id"],
        "revision": state["revision"], "metrics": state["metrics"], "roles": {key: {field: value[field]
            for field in ("task_status", "result_status", "reason", "decision", "input_fingerprint")}
            for key,value in state["roles"].items()}, "requests": state["requests"],
        **({'completion_status': state['completion_status']} if 'completion_status' in state else {})}


def _soc_set(items):
    """Merge identical sourced facts while retaining every binding and distinct declaration."""
    groups = {}
    variants = {}
    for item in items:
        fact = item["fact"]
        identity = {key:value for key,value in fact.items() if key not in ("value", "lexeme")}
        if fact["identity_status"] != "bound":
            identity["unbound_coverage"] = item["coverage_refs"]
        key = digest(identity)
        declaration = digest({"status":item["status"], "value":fact["value"]})
        scope_key = digest({name:value for name,value in identity.items() if name not in ("scope_note", "anchor_ids", "evidence")})
        if item["status"] == "available":
            variants.setdefault(scope_key, set()).add(declaration)
        selected, coverage, evidence, _ = groups.setdefault((key, declaration), ({**item}, {}, {}, scope_key))
        coverage.update((digest(ref), ref) for ref in item["coverage_refs"])
        evidence.update((digest(ref), ref) for ref in item["source_evidence"])
    return [{**selected, "coverage_refs":list(coverage.values()), "source_evidence":list(evidence.values()),
        "conflicting_declarations":bool(selected.get('conflicting_declarations')) or len(variants.get(scope_key, ())) > 1}
        for selected, coverage, evidence, scope_key in groups.values()]


def _project_glazing_group_soc(view):
    by_id={row['instance_id']:row for row in view.get('component_instances',[])}
    for group in view.get('groups',[]):
        if group.get('basis') not in ('native_embedded_curtain_opening','native_declared_curtain_assembly'):continue
        members=[by_id[uid] for uid in group['instance_ids']]
        assessed=[row['SOC'] for row in members if row.get('SOC')]
        items=_soc_set(item for result in assessed for item in result['items'] if item.get('fact') and item.get('coverage_refs'))
        gaps=[gap for result in assessed for gap in result.get('coverage_gaps',[])]
        missing=len(members)-len(assessed)
        group['SOC']={'status':'partial' if items and (gaps or missing or group['status']!='complete') else 'available' if items else 'unknown',
            'scope':'sourced_material_facts_within_native_opening','items':items,'coverage_gaps':gaps,
            'unassessed_instance_count':missing,'SOC_score':None}
        for slot in group.get('slots',[]):slot['SOC']=copy.deepcopy(group['SOC'])


def _project_building_soc(view):
    building = view.get("building")
    if building is None:
        return
    included = set(view["included_instance_ids"]) if view.get("scientific_scope") is not None else None
    scope = [row for row in view.get("component_instances", []) if row.get("assessment_scope") !=
        "geometry_only_excluded_from_assessment" and (included is None or row["instance_id"] in included)]
    if not scope or (view.get("accepted_model_ref") is None and view.get("scientific_scope") is None):
        return
    assessed = [row["SOC"] for row in scope if row.get("SOC")]
    items = _soc_set(item for result in assessed for item in result["items"] if item.get("fact") and item.get("coverage_refs"))
    gaps = [gap for result in assessed for gap in result.get("coverage_gaps", [])]
    uncovered = len(scope) - len(assessed)
    building["SOC"] = {"status":"partial" if items and (gaps or uncovered) else "available" if items else "unknown",
        "scope":"sourced_material_facts_within_accepted_scope", "items":items, "coverage_gaps":gaps,
        "unassessed_instance_count":uncovered, "SOC_score":None}


def project_path_b(view, pair, *, accepted_model_ref=None, instance=None, model_head_sha256=None, witness=None):
    """Existing saved role projection joined to one exact current frozen input."""
    state = pair["state"]
    instance = _joined_instance(view, pair, accepted_model_ref=accepted_model_ref, instance=instance,
                                model_head_sha256=model_head_sha256)
    if instance is not None:
        _project_role_execution(view,state)
        if is_six(state['command']):
            from .agents.analysis import collaboration_projection
            instance['agent_collaboration'] = collaboration_projection(state)
        def evidence(role):
            saved = state["roles"].get(role)
            if saved is None:
                return None
            if witness is not None and 'retained_diagnostic_evidence' in saved:
                return saved['retained_diagnostic_evidence']
            for ref in saved.get("adopted_result_refs", []):
                if ref.get("kind") == "deterministic_diagnostic":
                    return diagnostic_evidence(saved, ref)
            return None
        source_soc = evidence("social_assessment")
        if not source_soc:
            instance.pop("SOC", None)
            for slot in instance['slots']:
                slot.pop("SOC", None)
        if source_soc:
            items, gaps = [], []
            for entry in source_soc["source_facts"]:
                selected = next(row for row in instance["slots"] if row["slot_id"] == entry["slot_id"])
                mismatch = selected.get("dimension_comparison", {}).get("status") == "mismatch"
                source_gap = {"source_not_in_current_adopted_project_library":"SOURCE_NOT_IN_CURRENT_ADOPTED_PROJECT_LIBRARY",
                    "source_validation_changed":"MATERIAL_CURRENT_VALIDATION_CHANGED_ANALYZE_REQUIRED"}.get(selected.get("source_state"))
                coverage = {"component_instance_id":instance["instance_id"], "slot_id":entry["slot_id"],
                    "slot_instance_id":selected.get("slot_instance_id"),
                    "applicability_status":"material_dimension_mismatch" if mismatch else "material_source_only"}
                slot_items = [] if source_gap else _soc_set(
                    {**item, "coverage_refs":[coverage]} for item in _source_soc_items(entry))
                items.extend(slot_items)
                reasons = ["MATERIAL_REGISTERED_DIMENSION_MISMATCH"] if mismatch else []
                if source_gap:
                    reasons.append(source_gap)
                elif not any(item["status"] == "available" for item in slot_items):
                    reasons.append("SOC_DECLARED_SOURCE_FACT_NOT_AVAILABLE")
                slot_gaps = [{**coverage, "reason_codes":reasons}] if reasons else []
                gaps.extend(slot_gaps)
                selected["SOC"] = {"status":"partial" if slot_items and reasons else "available" if slot_items else "unknown",
                    "items":slot_items, "coverage_gaps":slot_gaps, "SOC_score":None, "run_id":state["run_id"]}
            instance["SOC"] = {"status":"partial" if items and gaps else "available" if items else "unknown",
                "items":_soc_set(items), "coverage_gaps":gaps, "SOC_score":None, "run_id":state["run_id"]}
        quality = ((evidence('project_bim_context') or {}).get('evidence_checks')
                   if is_six(state['command']) else evidence('constraint_evidence_quality'))
        if not quality:
            instance.pop("constraints_evidence", None)
            for slot in instance['slots']:
                slot.pop("constraints_evidence", None)
        if quality:
            items = []
            for check in quality["checks"]:
                comparison = check["dimension"]
                rows = [{"display_name": "Registered material dimensions", "status": "pass" if comparison["status"] == "applicable" else
                    "fail" if comparison["status"] == "mismatch" else "unknown", "message":
                    "Source grade retained; it is not a measured thickness. Other application conditions remain separate."
                    if comparison.get('comparison_kind') == 'source_designation_not_measured_thickness' else
                    "Source-bound application thickness only; project compliance is not assessed."}]
                rows.extend({"display_name": "Evidence request", "status": "unknown", "message": reason}
                    for reason in check["ENV_gaps"] + check["ECO_gaps"])
                rows = [{**row, "source_evidence": [copy.deepcopy(check["source_evidence"])] if check.get("source_evidence") else []} for row in rows]
                items.extend({**row, "slot_id": check["slot_id"]} for row in rows)
                next(row for row in instance["slots"] if row["slot_id"] == check["slot_id"])["constraints_evidence"] = {
                    "items": rows, "run_id": state["run_id"]}
            labels = {'ECO.lifecycle_preparation': 'Lifecycle cost preparation',
                      'ECO.removal_disposal': 'Removal & disposal preparation',
                      'ECO.scaffolding': 'Shared scaffolding preparation'}
            for gap in quality.get('lifecycle_preparation_gaps', []):
                items.append({'display_name': labels[gap['field']], 'status': 'unknown', 'domain': 'ECO',
                              'message': 'No removal & disposal package was selected for this saved assessment input.'
                              if gap.get('project_package_status') == 'not_selected' else gap['reason'],
                              'source_evidence': [copy.deepcopy(gap)]})
            instance["constraints_evidence"] = {"items": items, "run_id": state["run_id"]}
        explanation = evidence("explanation")
        if not explanation:
            instance.pop("explanation", None)
        else:
            instance["explanation"] = {"run_id": state["run_id"], "items": [{"display_name": domain + " original Owner result",
                "status": result["result_status"], "message": "The saved Owner result retains its exact values, scope and local evidence gaps.",
                "result_refs": result["result_refs"], "missing_fields": copy.deepcopy(result.get("missing_fields", [])),
                "source_evidence": copy.deepcopy(result.get("source_evidence", explanation.get("source_evidence", [])))}
                for domain,result in explanation["domain_results"].items()]}
        return True
    return False


def restore_path_b(owner):
    if owner.current is None:
        return
    held=json.loads(owner.publication) if owner.publication is not None else {}
    try:
        operation=owner.command('Path_B')
        request=operation['request_id']
        generation=generation_fields(operation)
        available=next((row for row in held.get('saved_role_publications',[])
                        if row.get('scientific_input_ref')==owner.current),None)
        if not generation:
            if available:
                if available['agent_run'].get('schema_version') != 'mas-canonical-role-display/1.0':
                    owner.path_b_publication=copy.deepcopy(available['agent_run'])
                return
            if any(row.get('scientific_input_ref')==owner.current and row.get('status')!='available'
                   for row in held.get('role_publication_status',[])):return
        prepared=parent_input(owner,owner.current)
        command=saved_task_command(owner.current,prepared['capture']['observation'],request)
        store=OriginalOwnerRunStore(owner)
        try:
            try:
                _,pair,witness=_saved_display_pair(store,command,available['agent_run'] if available else None)
                base_request=request
            except ValueError as error:
                if not generation or str(error)!='EIGHT_AGENT_RUN_NOT_FOUND':
                    raise
                adopted=_adopted_role_locator(store,held,{},available,owner.current,{})
                if adopted is None or adopted[1]==request:
                    raise
                locator,base_request=adopted
                saved=_read_adopted_role_display(store,owner.current,prepared,locator,base_request)
                if saved is None:
                    raise
                _,pair,witness=saved
        except store.archived_restore_error as error:
            raise ValueError(str(error)) from error
    except ValueError as error:
        if str(error) != 'EIGHT_AGENT_RUN_NOT_FOUND':owner.entry.secondary_failures.append(error)
        return
    if witness is None and base_request==request:
        owner.path_b_publication = pair
    publish_path_b(owner, pair, accepted_model_ref=prepared.get('accepted_model_ref'), witness=witness,
                   base_request_id=base_request if witness is not None or base_request!=request else None)
