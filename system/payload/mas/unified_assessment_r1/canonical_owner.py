"""Canonical capture/freeze/analyze on the existing serial Owner and Store.

The original namespace owns prepare, idempotent claim, seal, recovery and exact
readback. HTTP GET only publishes this Owner's detached saved projection.
"""
from __future__ import annotations

import copy
from contextlib import nullcontext
from normal_entry_pool_bridge_r1 import protected_admission_replay
from startup_diagnostics_r1 import measured
import hashlib

from .canonical_env_evaluator import canonical, digest
from .canonical_preparation import need, prepare_capture, calculation_context
from .canonical_projection import project_current

CAPTURE = "unified_assessment_capture"
ANALYZE = "unified_assessment_analyze"

CORE_PIN = {"relative_path": ".bounded/mas_original_owner_lifecycle_source_r4/mas_installed_product/backend/selected_env_calculation.py",
            "bytes": 17264, "sha256": "6c5e5f35db8f07e48fc47a2a5746bd6ac7d068d7e38c5f3d8b3212b3b5fbe68d"}


def _link_previous_input(owner, prepared):
    """Link only the exact original current input of this component identity."""
    prior_head=owner.entry.namespace.assessment_head(owner._session(), instance_id=prepared['scope']['component_instance_id'])
    prior=(prior_head or {}).get('value',{}).get('current_instances',{}).get(
        prepared['scope']['component_instance_id'],{}).get('current')
    from .domain_execution import same_component_scope
    if prior is not None and same_component_scope(prior['scope'], prepared['scope']):
        prior_value=owner.entry.namespace.preparation(prior['preparation_id'],prior['scope'],prior['input_sha256'])
        need(digest(prior_value) == prior['input_sha256'] and prior_value['scope'] == prior['scope'],
            'ENV_PREDECESSOR_ORIGINAL_INPUT_HASH')
        if (prepared.get('model_run_scope_sha256') != prior_value.get('model_run_scope_sha256')
                or prepared.get('accepted_model_ref') != prior_value.get('accepted_model_ref')
                and not prepared.get('model_run_scope_sha256')):
            return
        prior_content=copy.deepcopy(prior_value)
        prior_link=prior_content.pop('previous_scientific_input_ref',None)
        if prior_content==prepared:
            if prior_link is not None:
                prepared['previous_scientific_input_ref']=copy.deepcopy(prior_link)
        else:
            prepared['previous_scientific_input_ref']=copy.deepcopy(prior)


def append_assessment_head(owner, authority, current, result_ref, previous):
    """Select the original head representation under the installed Owner pin."""
    from material_pipeline_integration_r1.installed_runtime_admission import InstalledRuntimeBinding
    installed = getattr(authority, '_installed_runtime', None)
    storage = (installed.assessment_head_write_format(owner.entry.namespace)
               if type(installed) is InstalledRuntimeBinding and 'assessment_head_storage' in authority.policy else None)
    return owner.entry.namespace.append_assessment_head(owner._session(), current, result_ref,
        previous['head_sha256'] if previous else None, storage_format=storage,
        compact=storage is not None)


def selected_bytes(authority, ref):
    selected = ref
    if type(ref) is dict and ref not in authority.policy.get("source_files", []) and hasattr(authority, "_installed_runtime"):
        # The original native packet preserves its logical Source identity.
        # The installed ordinary policy qualifies app-relative members. Join
        # them only through the active original artifact's exact pin mapping.
        from normal_entry_pool_bridge_r1 import installed_software_path
        from pathlib import Path
        need(set(ref) == {"relative_path", "bytes", "sha256"}, "CANONICAL_SELECTED_SOURCE_REF_REQUIRED")
        path = installed_software_path(ref)
        root = Path(authority.root)
        need(path.is_relative_to(root), "CANONICAL_INSTALLED_SOURCE_OUTSIDE_SELECTED_APP")
        selected = {"relative_path": path.relative_to(root).as_posix(), "bytes": ref["bytes"], "sha256": ref["sha256"]}
    need(type(selected) is dict and selected in authority.policy.get("source_files", []), "CANONICAL_SELECTED_SOURCE_REF_REQUIRED")
    raw = authority.sources.raw.get(selected["relative_path"])
    need(type(raw) is bytes and len(raw) == ref["bytes"] and hashlib.sha256(raw).hexdigest() == ref["sha256"],
         "CANONICAL_SELECTED_SOURCE_INTEGRITY")
    return raw


class CanonicalAssessmentOwner:
    def __init__(self, service, catalogue, *, defer_restore=False):
        import sys
        from material_pipeline_integration_r1.admission import MaterialPipelineAdmission
        service._serial()
        self.service = service
        self.entry = service.package_source_entry
        entry_module = sys.modules.get("mas_installed_product.local_entry")
        store_module = sys.modules.get("mas_installed_product.backend.application")
        need(type(service.pipeline_authority) is MaterialPipelineAdmission and entry_module is not None and store_module is not None and
             type(self.entry) is vars(entry_module).get("LocalProjectBaselineEntry") and
             type(self.entry.owner) is vars(store_module).get("Store"), "CANONICAL_GENUINE_ORIGINAL_AUTHORITY_ENTRY_STORE_REQUIRED")
        self.entry._same_original_store()
        self.catalogue = copy.deepcopy(catalogue)
        self.current = None
        # An empty current project must never fall through to a legacy model collection.
        self.publication = canonical({"schema_version": "mas-assessment-view/1.0",
            "status": "no_model", "fixture_only": False, **self._session(),
            "catalogue": copy.deepcopy(self.catalogue), "current_model": None,
            "accepted_model_ref": None, "component_instances": [], "groups": [],
            "actions": {}, "read_starts_calculation": False})
        self.geometries = {}
        self.context_view = None
        self.head = None
        self._assessment_publication_deferred = False
        if not defer_restore:
            self.restore()

    @property
    def publication(self):
        held = getattr(self, '_held_model_publication', None)
        return held.full() if held is not None else self._legacy_publication

    @publication.setter
    def publication(self, value):
        self._legacy_publication = value

    def _session(self):
        selected = self.service.pipeline_authority.policy["canonical_assessment_scope"]
        return {**{key: copy.deepcopy(selected[key]) for key in ("project_id", "assessment_session_id")},
            "catalogue_ref": copy.deepcopy(self.catalogue["selected_ref"])}

    def retire_settled_model_predecessor(self, successor_ref):
        """Try the exact pending pair on the original serial Owner after settlement."""
        with self.entry.mutex:
            self._permission('capture_assessment')
            namespace = self.entry.namespace
            predecessor_ref = namespace.pending_model_snapshot_retirement(successor_ref)
            if predecessor_ref is None:
                return False
            self._permission('read_assessment')
            session = self._session()
            context_entry = self.project_context_entry
            original = context_entry.original
            need(original.entry is self.entry and original.db is self.entry.db
                 and original.mutex is self.entry.mutex and context_entry.session_id == session['assessment_session_id'],
                 'MODEL_RETIREMENT_ORIGINAL_CONTEXT_SCOPE_REQUIRED')
            # Context authorization requires an idle connection. The same Owner mutex
            # holds the detached context through the original retirement transaction.
            context = context_entry.restore()['context'] or {}

            def verify(predecessor_ref, successor_ref, predecessor, successor):
                return self.verify_model_snapshot_retirement(predecessor_ref, successor_ref, predecessor, successor,
                                                             context=context)

            try:
                return namespace.retire_replaced_model_snapshot(session, predecessor_ref, successor_ref,
                                                                 verify_retirement=verify)
            except ValueError as error:
                if str(error) != 'MODEL_CURRENT_SNAPSHOT_RETIREMENT_DEPENDENCIES':
                    raise
                return False

    def verify_model_snapshot_retirement(self, predecessor_ref, successor_ref, predecessor, successor, *, context):
        """Derive the original transaction's current dependencies from this serial Owner."""
        namespace = self.entry.namespace
        need(self.entry.db.in_transaction and predecessor['scope'] == predecessor_ref['scope']
             and successor['scope'] == successor_ref['scope'], 'MODEL_RETIREMENT_ORIGINAL_TRANSACTION_REQUIRED')
        session = self._session()
        scope = predecessor_ref['scope']
        unresolved = self._model_retirement_dependencies(session, predecessor_ref, successor)

        head = namespace.model_document_head(session, successor_ref)
        need(head is not None and head['value']['accepted_model_ref'] == successor_ref,
             'MODEL_RETIREMENT_EXACT_CURRENT_HEAD_REQUIRED')
        assessment = namespace.assessment_head(session)
        current_refs = list(head['value'].get('component_inputs', {}).values())
        if assessment is not None:
            value = assessment['value']
            current_refs.extend(item['current'] for item in value.get('current_instances', {}).values())
            if value.get('current'):
                current_refs.append(value['current'])
        retained = {}
        for ref in current_refs:
            if any(ref['scope'].get(key) != scope[key] for key in (
                    'project_id', 'assessment_session_id', 'catalogue_ref', 'native_document_unique_id')):
                continue
            saved = namespace.preparation(ref['preparation_id'], ref['scope'], ref['input_sha256'])
            if saved.get('accepted_model_ref') == predecessor_ref:
                retained[ref['preparation_id']] = ref

        from .lifecycle_event_scope import validate as validate_event_scope
        event_scope = validate_event_scope(context.get('lifecycle_event_scope'))
        event_bindings = (event_scope['component_bindings'] if event_scope is not None
                          and event_scope['accepted_model_ref'] == predecessor_ref else [])
        from .project_source_choices import CANDIDATE_MASS, original_model_choice_thickness, validate_choices
        choices = validate_choices(context.get('source_preparation_choices', []))
        unconverted, choice_witnesses = [], []
        objects = {obj['instance_id']: obj for obj in predecessor['objects']}
        for choice in choices:
            target = choice['target']
            if (choice['kind'] == CANDIDATE_MASS or 'binding_version' in target
                    or target['scope'].get('native_document_unique_id') != scope['native_document_unique_id']):
                continue
            matched, thickness = original_model_choice_thickness(self, predecessor_ref, predecessor, objects, target)
            if matched and thickness is None:
                unconverted.append(choice['choice_id'])
            elif matched:
                choice_witnesses.append({'target': target, 'thickness': thickness})
        return {'predecessor_ref': predecessor_ref, 'successor_ref': successor_ref,
                'unsettled_operations': unresolved, 'unconverted_dependencies': unconverted,
                'retained_scientific_input_refs': list(retained.values()),
                'retained_lifecycle_bindings': event_bindings, 'retained_source_choices': choice_witnesses}

    def _normal_stop_requested(self):
        return False

    def restore(self):
        self._permission("read_assessment")
        with self.entry.mutex:
            if self.entry.namespace.has_model_head(self._session()):
                self.refresh_model_publication()
                return
            self.head = self.entry.namespace.assessment_head(self._session())
            if self.head is None:
                self.refresh_model_publication()
                return
            self.current = copy.deepcopy(self.head["value"]["current"])
            prepared = self.entry.namespace.preparation(self.current["preparation_id"], self.current["scope"], self.current["input_sha256"])
            state = self.entry.namespace.assessment_operation_state(self.current)
            saved = state["sealed_result"] if state["state"] == "COMPLETED" else None
            self._publish(prepared, saved)
            from .path_b import restore_path_b
            restore_path_b(self)
            self.refresh_model_publication()
            self.entry._same_original_store()

    def defer_project_assessment(self):
        """Publish the original selection locator and leave assessment data unloaded."""
        import json
        self._permission('read_assessment')
        self.saved_snapshot_locator = self.entry.namespace.model_selection_locator(self._session())
        if self.saved_snapshot_locator is None:
            self.saved_snapshot_locator = self.entry.namespace.assessment_selection_locator(self._session())
        self._assessment_publication_deferred = True
        if self.saved_snapshot_locator is not None:
            self.publication = canonical({**json.loads(self.publication), 'saved_snapshot': self.saved_snapshot_locator})

    def reload_after_history_clear(self, revision):
        """Rebuild the current view from the original Store after retirement."""
        self.current = self.head = self.path_b_publication = None
        self._held_model_publication = self._model_publication_view = self._model_projection_parts = None
        self._analysis_progress = {}
        self._analysis_phase_items = {}
        self._model_reference_dependencies = None
        self.geometries = {}
        self.publication = canonical({'schema_version':'mas-assessment-view/1.0','status':'no_model',
            'fixture_only':False,**self._session(),'catalogue':copy.deepcopy(self.catalogue),'current_model':None,
            'accepted_model_ref':None,'component_instances':[],'groups':[],'actions':{},
            'run_display_status':'history_cleared','display_history_revision':revision,'read_starts_calculation':False})
        self.saved_snapshot_locator = self.entry.namespace.model_selection_locator(self._session())
        self._assessment_publication_deferred = False
        self.refresh_model_publication()

    def select_saved_snapshot(self, locator):
        with self.entry.mutex:
            if (type(locator) is dict and 'accepted_model_ref' in locator
                    and getattr(self, '_assessment_publication_deferred', False)):
                self._load_selected_assessment(model_locator=locator)
                current = locator
            else:
                self._permission('read_assessment')
                current = self.entry.namespace.model_selection_locator(self._session())
                if current is None:
                    current = self.entry.namespace.assessment_selection_locator(self._session())
                need(current is not None and canonical(locator) == canonical(current),
                     'EXACT_CURRENT_SAVED_ASSESSMENT_SNAPSHOT_REQUIRED')
                self._load_selected_assessment()
            if 'scientific_input_ref' in current:
                import json
                value = json.loads(self.publication)
                need(value.get('input_sha256') == current['scientific_input_ref']['input_sha256'],
                     'EXACT_CURRENT_SAVED_ASSESSMENT_SNAPSHOT_REQUIRED')
                self.publication = canonical({**value, 'actions': {}, 'historical_assessment': current})
            reconcile = getattr(self, 'reconcile_selected_assessment', None)
            if callable(reconcile):
                reconcile()
                self.reconcile_selected_assessment = None
            return copy.deepcopy(current)

    def _load_selected_assessment(self, *, model_locator=None):
        if getattr(self, '_assessment_publication_deferred', False):
            self._assessment_publication_deferred = False
            try:
                if model_locator is None:
                    self.restore()
                else:
                    self.refresh_model_publication(expected_locator=model_locator)
            except BaseException:
                self._assessment_publication_deferred = True
                raise
            self._publish_selected_project_context = True

    @measured('assessment.permission_validation')
    def _permission(self, operation):
        with protected_admission_replay():
            serial = getattr(self.service, '_require_serial_owner', self.service._serial)
            serial()
            authority = self.service.pipeline_authority
            # canonical_permission includes the original replay together with
            # the exact operation and project checks for this request.
            authority.canonical_permission(operation, self.entry.project)
            self.entry._same_original_store()
            return authority

    def _helpers(self):
        # Select the current qualified kernel; legacy helper callers retain
        # their exact earlier source. Both use the original custody reader.
        from env_candidate_slot_inputs import _helpers
        helpers, _ = _helpers(kernel_reference=CORE_PIN)
        return helpers["selected_env_calculation"], helpers["replacement_schedule_adapter"]

    def _provider(self):
        need(self.service._shared_evidence_pool_selected and self.service._shared_evidence_pool is not None,
             "NO_CURRENT_SELECTED_CANONICAL_POOL_READER")
        return self.service._shared_evidence_pool.material_provider()

    def _capture_source_host_gate(self, packet, authority):
        refs = authority.policy.get("canonical_capture_source_refs")
        need(type(refs) is list and bool(refs), "CURRENT_CANONICAL_COLLECTOR_SOURCE_NOT_SELECTED")
        submitted = packet.get("source_refs")
        need(type(submitted) is list and all(submitted.count(ref) == 1 for ref in refs),
             "CURRENT_CANONICAL_COLLECTOR_SOURCE_MISMATCH")
        for ref in refs:
            selected_bytes(authority, ref)
        # Stable Host/session binding belongs to the existing original channel.
        # It is not a per-capture Root approval or a copied static capture hash.
        supplied = packet.get("host_binding")
        need(type(supplied) is dict, "CURRENT_ORIGINAL_HOST_SESSION_BINDING_REQUIRED")
        if supplied.get('schema_version')=='mas-canonical-host-capture-batches/1.0':
            from .catalogue.capture_selection import merge_model_host_receipts
            need(packet.get('schema_version')=='mas-canonical-model-native-capture/1.1'
                and type(supplied.get('batches')) is list and len(supplied['batches'])>1,
                'VERSIONED_MODEL_HOST_BATCH_RECEIPTS_REQUIRED')
            need(merge_model_host_receipts(supplied['batches'])==supplied,'MODEL_HOST_BATCH_AGGREGATE_CHANGED')
            for receipt in supplied['batches']:
                expected=self.service.canonical_host_binding({key:receipt[key] for key in ('binding','host_expectation')})
                need(all(receipt.get(key)==expected.get(key) for key in
                    ('schema_version','binding','host_expectation','owner_pid','transport_instance_id')),
                    'CURRENT_ORIGINAL_HOST_SESSION_BINDING_REQUIRED')
            return supplied['host_expectation']['native']
        expected = self.service.canonical_host_binding({key: supplied[key] for key in ("binding", "host_expectation")})
        need(all(supplied.get(key) == expected.get(key) for key in
             ("schema_version", "binding", "host_expectation", "owner_pid", "transport_instance_id")) and
             supplied.get("status") in ("native_bound", "project_connected_native_unbound"),
             "CURRENT_ORIGINAL_HOST_SESSION_BINDING_REQUIRED")
        return expected["host_expectation"]["native"]

    def _capture_gate(self, packet, authority):
        expectation = self._capture_source_host_gate(packet, authority)
        native = packet["observation"]["state_before"]
        need(expectation["document_unique_id"] == native["document"]["unique_id"] and
             packet.get("native_expectation_before") == packet.get("native_expectation_after") == expectation and
             {"unique_id": native["wall"]["unique_id"], "version_guid": native["wall"]["version_guid"]} in expectation["objects"],
             "CURRENT_HOST_EXPECTATION_NATIVE_CAPTURE_MISMATCH")

    def capture_building_facades(self, packet):
        from .building_scaffold import accept_native_capture
        with protected_admission_replay():
            value = accept_native_capture(self, packet)
        self.building_facade_publication = copy.deepcopy(value)
        if self.entry.namespace.has_model_head(self._session()):
            self.refresh_model_publication()
        elif self.current is not None:
            with self.entry.mutex:
                prepared=self.entry.namespace.preparation(self.current['preparation_id'],self.current['scope'],self.current['input_sha256'])
                state=self.entry.namespace.assessment_operation_state(self.current)
                self._publish(prepared,state['sealed_result'] if state['state']=='COMPLETED' else None)
        return value

    def capture(self, packet):
        from .model_acceptance import accept_model
        return accept_model(self, packet)

    @measured('assessment.saved_publication')
    def refresh_model_publication(self, *, model_batch=None, terminal=False, expected_locator=None):
        from .model_acceptance import publish_model
        if getattr(self, '_assessment_publication_deferred', False):
            return
        if getattr(self, '_model_analysis_batch', None) is not None and model_batch is None:
            return
        previous = getattr(self, '_held_model_publication', None)
        value = publish_model(self, model_batch=model_batch, terminal=terminal, expected_locator=expected_locator)
        publish = getattr(self, '_publish_saved_view', None)
        if callable(publish):publish()
        if value is None and getattr(self, '_held_model_publication', None) is not None:
            return
        observer = getattr(self.service, 'publish_runtime_progress', None)
        if callable(observer) and value is not None:
            held, updates = value
            ref = held.manifest['descriptor']['accepted_model_ref']
            same_model = previous is not None and previous.manifest['descriptor']['accepted_model_ref'] == ref
            changes = []
            if same_model:
                for uid in updates:
                    before, after = previous.summaries.get(uid, {}), held.summaries[uid]
                    domains = [key for key in after['metrics'] if after['metrics'][key] != before.get('metrics', {}).get(key)]
                    if after.get('detail_ref') != before.get('detail_ref') and not domains:
                        domains = ['details']
                    changes.append({'instance_id':uid, 'domains':domains,
                        'result_refs':{key:copy.deepcopy(after[key]) for key in ('saved_result','saved_domain_results') if after.get(key)}})
            analysis = held.manifest['header'].get('model_analysis') or {}
            unknown = analysis.get('operation_outcome') == 'unknown' or analysis.get('analysis_status') == 'OUTCOME_UNKNOWN'
            if (unknown or analysis.get('state') in ('FAILED', 'INTERRUPTED')) and analysis.get('context_status') == 'current':
                # Task failure is durable even when its transport response was lost.
                # Keep transport settlement separate; no task is resumed here.
                status = ('Outcome unknown' if unknown else
                    'Failed' if analysis['state'] == 'FAILED' else 'Waiting for input')
                reason = ('An original operation remains unconfirmed.' if unknown else
                    'Original task ' + analysis['state'].lower() + '.')
                self.publish_analysis_progress(request_id=analysis['request_id'], scope=copy.deepcopy(ref['scope']),
                    accepted_model_ref=copy.deepcopy(ref),
                    status=status, reason=reason + ' Saved partial results remain available.',
                    saved_summary=True)
            observer('publication', {'accepted_model_ref':copy.deepcopy(ref), 'publication_version':held.version,
                'publication_sha256':held.version, 'publication_hash_scope':'current_derived_manifest',
                'scope':self._session(), 'changed_instances':changes, 'full_refresh':not same_model,
                'analysis':{key:copy.deepcopy(analysis[key]) for key in ('request_id','state','analysis_status',
                    'input_context_sha256','original_result_ref','operation_outcome') if key in analysis}})
        elif callable(observer) and self._legacy_publication is not None:
            descriptor = self.model_descriptor() or {}
            observer('publication', {'accepted_model_ref': copy.deepcopy(descriptor.get('accepted_model_ref')),
                'publication_sha256': hashlib.sha256(self._legacy_publication).hexdigest(), 'publication_bytes': len(self._legacy_publication),
                'scope': copy.deepcopy(self._session())})
        return value

    def publish_analysis_progress(self, *, phase=None, phase_state=None, **changes):
        observer = getattr(self.service, 'publish_runtime_progress', None)
        if callable(observer):
            if not changes.get('request_id') and not getattr(self, '_analysis_progress', {}).get('request_id'):
                return
            if changes.get('request_id') is not None and changes['request_id'] != getattr(self, '_analysis_progress', {}).get('request_id'):
                self._analysis_progress = {}
                self._analysis_phase_items = {}
            self._analysis_progress = {**getattr(self, '_analysis_progress', {}), **copy.deepcopy(changes)}
            if phase is not None:
                phases = self._analysis_progress.setdefault('phases', {})
                phases[phase] = {**phases.get(phase, {}), **copy.deepcopy(phase_state)}
            observer('analysis', self._analysis_progress)

    def record_analysis_phase(self, phase, instance_id, *, reused=False, missing=False, failed=False,
                              saved=False, only_if_unseen=False):
        progress = getattr(self, '_analysis_progress', {})
        if progress.get('status') != 'Running' or phase not in progress.get('phases', {}):
            return
        items = self._analysis_phase_items.setdefault(phase, {})
        if only_if_unseen and instance_id in items:
            return
        previous = items.get(instance_id, {})
        items[instance_id] = {'reused': bool(reused), 'missing': bool(missing), 'failed': bool(failed), 'saved':bool(saved)}
        counts = {key: progress['phases'][phase].get(key, 0) + int(items[instance_id][key]) - int(previous.get(key, False))
            for key in ('reused', 'missing', 'failed', 'saved')}
        total = progress['phases'][phase].get('total')
        settled = total is not None and len(items) == total
        status = ('Completed with gaps' if counts['missing'] or counts['failed'] else 'Completed') if settled else 'Running'
        self.publish_analysis_progress(phase=phase, phase_state={**counts, 'processed': len(items),
            'completed': len(items), 'status': status})

    def model_descriptor(self):
        return copy.deepcopy(getattr(self, "accepted_model_publication", None))

    def refresh_project_input_publication(self):
        from .model_acceptance import refresh_project_inputs
        return refresh_project_inputs(self, publish=True)

    def _prepare_scientific_capture(self, packet, *, accepted_model_ref, verified_model=None, task_facts=None):
        installed = getattr(self.service.pipeline_authority, "_installed_runtime", None)
        with protected_admission_replay(), (installed.library_read_scope() if installed is not None else nullcontext()):
            authority = self._permission("analyze_assessment")
            from .model_acceptance import verify_accepted_component, resolve_bindings, _resolve_model_object_bindings
            obj = verify_accepted_component(self, accepted_model_ref, packet, verified_model=verified_model)
            native_inputs = packet.get('assessment_native_inputs')
            if verified_model is None:
                resolved, binding_gaps = resolve_bindings(self, accepted_model_ref, packet, native_inputs=native_inputs,
                    task_facts=task_facts)
            else:
                resolved, binding_gaps = _resolve_model_object_bindings(self, accepted_model_ref, verified_model, obj, packet,
                    native_inputs=native_inputs, task_facts=task_facts)
            if native_inputs is not None:
                from .component_assessment import binding_gaps as native_gaps
                from .catalogue.canonical_capture import required_slots
                blocked = native_gaps(native_inputs, required_slots(self.catalogue, packet['component_category'],
                    not_applicable=native_inputs.get('not_applicable_slot_ids', ())))
                for slot, reasons in blocked.items():
                    binding_gaps.setdefault(slot, []).extend(reasons)
                resolved = [row for row in resolved if row['canonical_slot_id'] not in blocked]
            kernel, adapter = self._helpers()
            context = self.context_view
            need(type(context) is dict, "CURRENT_ORIGINAL_PROJECT_CONTEXT_NOT_PUBLISHED")
            from .catalogue.coverage_carryforward import bind_current_C_coverage
            applicability = copy.deepcopy(authority.policy.get("canonical_use_applicability", {}))
            candidate_pools = {}
            supplemental = None
            from .project_scenario import resolve_project_scenario
            adopted = resolve_project_scenario(self.service, context, allow_unstored=True)
            from .component_assessment import COMPACT_CAPTURE, capture_scope as component_scope
            from .project_source_choices import (
                calculation_choice_index, component_calculation_context, context_selection_reader)
            choice_index, exact_scope = None, None
            if packet.get('schema_version') == COMPACT_CAPTURE:
                exact_scope = component_scope(packet, authority.policy["canonical_assessment_scope"],
                                              self.catalogue, native_inputs)
                choice_index = calculation_choice_index(self, context, task_facts)
            selected_inputs = context_selection_reader(self, context, scope=exact_scope, choice_index=choice_index)
            prepared = prepare_capture(packet=packet, selected_scope=authority.policy["canonical_assessment_scope"],
                catalogue=self.catalogue, provider=self._provider(), scenario=adopted["scenario"],
                context_view=component_calculation_context(context, exact_scope, choice_index),
                schedule_adapter=adapter,
                use_applicability=applicability, supplemental_use=supplemental, candidate_pools=candidate_pools,
                coverage_binder=lambda binding, profile: bind_current_C_coverage(authority, binding, profile=profile),
                resolved_bindings=resolved, binding_gaps=binding_gaps, allow_incomplete=True, native_inputs=native_inputs,
                preparation_selection_reader=selected_inputs, task_facts=task_facts)
            prepared["accepted_model_ref"] = copy.deepcopy(accepted_model_ref)
            from mas_installed_product.backend.reviewed_material_store import model_run_scope
            from .model_acceptance import read_model
            captured = verified_model if verified_model is not None else read_model(self, accepted_model_ref)
            scope_key = model_run_scope(captured)
            if scope_key:
                prepared['model_run_scope_sha256'] = scope_key
            if not getattr(self.service, '_shared_evidence_pool_selected', False):
                from .canonical_lcc_family import prepare_family
                try:
                    prepared["lifecycle_cost_input"] = prepare_family(prepared=prepared, service=self.service,
                        selection=authority.policy.get("canonical_lcc_family"),
                        read_selected=lambda ref: selected_bytes(authority, ref))
                except (ValueError,KeyError,TypeError,OSError,RuntimeError) as error:
                    import errno
                    import sqlite3
                    if ((isinstance(error, OSError) and error.errno == errno.ENOSPC)
                            or (isinstance(error, sqlite3.Error)
                                and getattr(error, 'sqlite_errorcode', None) == sqlite3.SQLITE_FULL)):
                        raise
                    prepared["lifecycle_cost_input"] = None
                    prepared["lifecycle_cost_gaps"] = ["LCC_FAMILY_PREPARATION_LOCAL_GAP:" + str(error)]
            from .project_scenario import apply_project_adoption, ensure_fixed_project_method
            if adopted['adoption_ref'] is None:
                adopted = ensure_fixed_project_method(self.service)
                context = self.context_view
                if exact_scope is not None:
                    choice_index = calculation_choice_index(self, context, task_facts)
                prepared['project_context'] = calculation_context(component_calculation_context(
                    context, exact_scope, choice_index))
            apply_project_adoption(prepared, adopted)
            from .normal_pool_lifecycle import prepare_normal_pool_lifecycle
            try:
                prepare_normal_pool_lifecycle(self, prepared, adopted)
            except (ValueError, KeyError, TypeError, OSError, RuntimeError) as error:
                import errno
                import sqlite3
                if ((isinstance(error, OSError) and error.errno == errno.ENOSPC)
                        or (isinstance(error, sqlite3.Error)
                            and getattr(error, 'sqlite_errorcode', None) == sqlite3.SQLITE_FULL)):
                    raise
                prepared['lifecycle_cost_input'] = None
                prepared['lifecycle_cost_preparation_gaps'] = ['LCC_NORMAL_POOL_TASK_LOCAL_GAP:' + str(error)]
            from .building_scaffold import prepare_construction_for_frozen_input
            try:
                prepare_construction_for_frozen_input(self.service, prepared,
                    verified_model=verified_model, accepted_model_ref=accepted_model_ref)
            except (ValueError, KeyError, TypeError) as error:
                prepared['building_scaffold_preparation_gaps'] = ['BUILDING_SCAFFOLD_PREPARATION_LOCAL_GAP:' + str(error)]
        from .canonical_initial_service import PROVISIONAL_INITIAL_RULE_VERSION,provisional_initial_rule_applies
        if provisional_initial_rule_applies(prepared):
            prepared['ECO_evaluation_rule_version']=PROVISIONAL_INITIAL_RULE_VERSION
        prepared["reference_preparation"] = "separate_original_task_after_actual_publication"
        with self.entry.mutex:
            _link_previous_input(self, prepared)
        input_sha = digest(prepared)
        preparation_id = "canonical-assessment-preparation:" + input_sha
        scope = prepared["scope"]
        with self.entry.mutex:
            authority = self._permission("analyze_assessment")
            from .domain_execution import save_lcc_bound_preparation
            save_lcc_bound_preparation(self, authority, preparation_id, scope, input_sha, prepared)
            stored = self.entry.namespace.preparation(preparation_id, scope, input_sha)
            need(stored == prepared, "CANONICAL_ORIGINAL_PREPARATION_READBACK_MISMATCH")
            self.entry._same_original_store()
        current = {"preparation_id": preparation_id, "input_sha256": input_sha, "scope": scope}
        with self.entry.mutex:
            old = self.entry.namespace.assessment_head(self._session(), compact=True)
            same = old is not None and old["value"]["current"] == current
            result_ref = old["value"]["result_ref"] if same else None
            self.head = append_assessment_head(self, authority, current, result_ref, old)
            state = self.entry.namespace.assessment_operation_state(current)
        self.current = current
        self._publish(stored, saved=state["sealed_result"] if state["state"] == "COMPLETED" else None)
        return {"schema_version": "mas-canonical-assessment-capture-result/1.0", "status": "PREPARED",
            **copy.deepcopy(self.current), "analyze": self.command(), "original_store_persisted": True,
            "ENV_called": False, "ECO_called": False, "LLM_calls": 0}

    def command(self, path_id="Path_A", *, reference_only=False):
        need(self.current is not None, "CANONICAL_ACCEPTED_CAPTURE_REQUIRED")
        from .assessment_command import component_request_identity, selected_generation_fields
        command = {"schema_version": "mas-canonical-assessment-analyze/1.0", **copy.deepcopy(self.current), "path_id": path_id,
            **({} if reference_only else selected_generation_fields(self, path_id))}
        command["request_id"] = component_request_identity(command)
        if reference_only:
            from .environment_reference_ranges import METHOD
            command.update(reference_method=METHOD, request_id="canonical-gwp-reference:" + path_id + ":" + METHOD + ":" + self.current["input_sha256"])
        return command

    def analyze(self, command, *, compact_role_progress=False):
        need(not getattr(self, '_assessment_publication_deferred', False), 'EXPLICIT_ASSESSMENT_SNAPSHOT_SELECTION_REQUIRED')
        if type(command) is dict and command.get("schema_version") == "mas-canonical-model-analyze/1.0":
            from .model_acceptance import analyze_model
            return analyze_model(self, command)
        with protected_admission_replay():
            authority = self._permission("analyze_assessment")
            from .environment_reference_ranges import METHOD
            reference_only = command.get("reference_method") == METHOD if type(command) is dict else False
            from .assessment_command import generation_fields, component_request_identity
            generation = generation_fields(command) if type(command) is dict else {}
            need(type(command) is dict and set(command) == ({"schema_version", "preparation_id", "input_sha256", "scope", "request_id", "path_id"} |
                 ({"reference_method","reference_dependency_sha256"} if reference_only else set(generation)))
                 and command.get("schema_version") == "mas-canonical-assessment-analyze/1.0" and
                 command.get("path_id") in ("Path_A", "Path_B") and
                 command["request_id"] == ("canonical-gwp-reference:" + command["path_id"] + ":" + METHOD + ":" + command["input_sha256"] + ":" + command.get("reference_dependency_sha256", "") if reference_only else
                    component_request_identity(command)),
                 "CANONICAL_CLOSED_STABLE_ANALYZE_COMMAND_REQUIRED")
            selected = authority.policy["canonical_assessment_scope"]
            need(all(command["scope"].get(key) == selected.get(key) for key in ("project_id", "assessment_session_id")) and
                 command["scope"].get("catalogue_ref") == self.catalogue["selected_ref"],
                 "CANONICAL_ANALYZE_SELECTED_SESSION_MISMATCH")
            current = {key: copy.deepcopy(command[key]) for key in ("preparation_id", "input_sha256", "scope")}
        if reference_only:
            from .domain_execution import parent_input
            from .environment_reference_ranges import ensure_ranges
            prepared = parent_input(self, current)
            with self.entry.mutex:
                state = self.entry.namespace.assessment_operation_state(current)
                need(state["state"] == "COMPLETED", "REFERENCE_REFRESH_REQUIRES_SAVED_ACTUAL_ASSESSMENT")
                from .model_acceptance import reference_dependencies
                from .environment_reference_ranges import reference_action
                head=self.entry.namespace.model_head(self._session())
                need(head is not None and head['value'].get('component_inputs',{}).get(current['scope']['component_instance_id'])==current,
                    'REFERENCE_REFRESH_EXACT_CURRENT_MODEL_COMPONENT_REQUIRED')
                snapshot=reference_dependencies(self,head['value']['accepted_model_ref'],[prepared])
                action=reference_action(current,prepared,state['sealed_result'],snapshot)
                need(action is not None and action['body']==command,'REFERENCE_REFRESH_DEPENDENCIES_CHANGED_PREPARE_CURRENT_ACTION')
                previous=getattr(self,'_model_reference_dependencies',None)
                self._model_reference_dependencies=snapshot
                try:reference=ensure_ranges(self,prepared,state['sealed_result'])
                finally:self._model_reference_dependencies=previous
                if reference.get('state')=='COMPLETED':
                    reference_ref={key:reference['sealed_result'][key] for key in ('result_id','result_sha256')}
                    self.entry.namespace.bind_model_reference(self._session(),head['value']['accepted_model_ref'],current,reference_ref)
                self._publish(prepared, state["sealed_result"])
                return {**state, "gwp_reference_state": reference}
        from .assessment_command import validate_current_generation
        validate_current_generation(self, command)
        if command["path_id"] == "Path_B":
            from .path_b import run_path_b
            return run_path_b(self, command, compact_role_progress=compact_role_progress)
        from .domain_execution import execute_domain, assemble_domains
        for domain in ("ENV", "ECO"):
            state = execute_domain(self, current, domain)
            if state.get("result_saved_this_call") is True:
                batch = getattr(self, '_model_analysis_batch', None)
                callback = (batch or {}).get('domain_saved')
                if callable(callback):
                    callback(domain, current)
                else:
                    self.refresh_model_publication()
            if state["state"] != "COMPLETED":
                return {**state, "analysis_stage": "domain", "domain": domain}
        return assemble_domains(self, current, execution_path="Path_A")

    def _prepare_design_quantities(self, parent, *, parent_current, selections, method_ref, reference_area, thickness_limits_mm=None):
        from .candidate_quantities import prepare_design_input
        installed = getattr(self.service.pipeline_authority, "_installed_runtime", None)
        with protected_admission_replay(), (installed.library_read_scope() if installed is not None else nullcontext()):
            self._permission("analyze_assessment")
            return prepare_design_input(parent,parent_current=parent_current,selections=selections,
                method_ref=method_ref,reference_area=reference_area,provider=self._provider(),thickness_limits_mm=thickness_limits_mm)

    def _revalidate(self, prepared, _checked=None, *, reference_pool_inputs=None):
        model=prepared.get('candidate_quantity_model') or {}
        design = model.get('quantity_class')=='candidate_design_estimate'
        installed = getattr(self.service.pipeline_authority, "_installed_runtime", None)
        with protected_admission_replay(), (installed.library_read_scope() if installed is not None and _checked is None and getattr(installed, '_library_read_scope', None) is None else nullcontext()):
            provider = self._provider()
            checked = {} if _checked is None else _checked
            # BIM-MAS speed-up: inside one analysis batch on the serial Owner a record's current
            # validation cannot change, so each record/Use is checked once per batch.
            batch = getattr(self, '_model_analysis_batch', None)
            if _checked is None and type(batch) is dict:
                checked = batch.setdefault('revalidated_sources', {})
            if design:
                from .candidate_quantities import prepare_design_input,supported_design_method
                from .domain_execution import parent_input
                need(supported_design_method(model.get('qualification_ref'),prepared['scope']['component_category'],self.catalogue),
                    'CANDIDATE_DESIGN_EXACT_ADOPTED_METHOD_VERSION_REQUIRED')
                parent=parent_input(self,model['parent_current'])
                expected=prepare_design_input(parent,parent_current=model['parent_current'],selections=model['selections'],
                    method_ref=model['qualification_ref'],reference_area=model['reference_area'],provider=self._provider(),
                    thickness_limits_mm=model.get('thickness_limits_mm'))
                if reference_pool_inputs is not None:
                    from .environment_reference_ranges import prepare_missing_reference_pools
                    from .imported_candidate_ranges import domain_validation_input
                    bundle, adapter, task_facts, reference_pools = reference_pool_inputs
                    need(bundle['scope'] == expected['scope'], 'REFERENCE_SCOPE_BINDING_CHANGED')
                    expected = domain_validation_input(prepare_missing_reference_pools(
                        self, expected, bundle, adapter, task_facts=task_facts,
                        reference_pools=reference_pools), 'ENV')
                need(digest(expected)==digest(prepared),'CANDIDATE_DESIGN_INPUT_BINDING_OR_VALUES_CHANGED')
            for slot in prepared["slots"]:
                for member in [slot, *slot.get("candidate_pool", {}).get("members", [])]:
                    need(design or not member.get('ENV_input',{}).get('candidate_design_quantity'),
                        'CANDIDATE_DESIGN_EXPLICIT_MODEL_BINDING_REQUIRED')
                    if member.get("source_state") == "unresolved":
                        continue
                    key = digest({name: member["binding"][name] for name in ("imported_record_ref", "qualified_Use_ref", "source_profile_id")})
                    if key not in checked:
                        expected = member["source_field_views"][0]["validation_ref"]
                        checked[key] = provider.check_current(member["binding"]["imported_record_ref"], expected)
                    need(checked[key]["validation_ref"] == member["source_field_views"][0]["validation_ref"],
                         "CANONICAL_SOURCE_USE_STATE_CHANGED_SINCE_FREEZE")
                    if member.get("candidate_lifecycle"):
                        from .imported_candidate_ranges import lifecycle_variant
                        self._revalidate(lifecycle_variant(prepared, slot["slot_id"], member), _checked=checked)

            lifecycle = prepared.get("lifecycle_cost_input")
            if lifecycle:
                from .project_scenario import validate_project_profile_derivation
                lifecycle = validate_project_profile_derivation(self.service, prepared, lifecycle)
                authority = self.service.pipeline_authority
                source_binding = lifecycle.get("source_binding") or {}
                if source_binding.get("kind") == "original_shared_pool_task":
                    from .canonical_lcc import dependencies
                    ref = source_binding["original_preparation"]
                    value = self.entry.namespace.preparation(ref["preparation_id"],ref["scope"],ref["input_sha256"])
                    need(digest(value) == ref["input_sha256"] and value.get("schema_version") == "mas-canonical-lcc-pool-task-input/1.0"
                        and ref["scope"] == value["scope"] == prepared["scope"]
                        and value["consumed_dependencies_sha256"] == source_binding["consumed_dependencies_sha256"] == digest(dependencies(prepared)),
                         "CANONICAL_LCC_ORIGINAL_POOL_TASK_DEPENDENCIES_CHANGED")
                    derived = {"source_records","held_source_refs","input_ref","qualification_ref","source_binding"}
                    from .canonical_pool_services import source_descriptor
                    need(digest({key:item for key,item in lifecycle.items() if key not in derived}) ==
                        digest({key:item for key,item in value["lifecycle_cost_input"].items() if key not in derived})
                        and lifecycle["source_records"] == [source_descriptor(row) for row in value["source_records"]], "CANONICAL_LCC_POOL_TASK_PAYLOAD_CHANGED")
                else:
                    for ref in (lifecycle["input_ref"], lifecycle["qualification_ref"], *lifecycle.get("held_source_refs", [])):
                        selected_bytes(authority, ref)
                for source in lifecycle["source_records"]:
                    source_key = ('lcc-source', digest(source))
                    if source_key in checked:
                        continue
                    if source.get('release_ref') is not None:
                        from .canonical_pool_services import read_source
                        current = read_source(provider, source)
                        need(current['validation_ref'] == source['validation_ref'], 'LCC_POOL_TASK_SOURCE_VALIDATION_CHANGED')
                    elif source.get('internal_service_scope') == 'internal_removal_disposal':
                        provider.check_internal_removal_current(source['record_ref'],source['validation_ref'],
                            validation_rule=source['validation_rule'])
                    else:
                        provider.check_current(source["record_ref"], source["validation_ref"],
                            **({"validation_rule":source["validation_rule"]} if "validation_rule" in source else {}))
                    checked[source_key] = True

    def _publish(self, prepared, saved):
        if getattr(self, '_model_analysis_batch', None) is not None:
            # The owning result is saved. The active model action publishes its changed instance.
            return
        if self.entry.namespace.has_model_head(self._session()):
            self.refresh_model_publication()
            return
        native = prepared["capture"]["observation"]
        expected = prepared["capture"].get("native_expectation_after")
        if prepared['capture'].get('assessment_native_inputs') is not None:
            from .model_acceptance import read_model
            model = read_model(self, prepared['capture']['accepted_model_ref'])
            self.native_binding_publication = {
                'document': copy.deepcopy(model['source_packet']['observation']['document_after']),
                'objects': [copy.deepcopy(row['identity_binding']) for row in model['objects']
                    if row['instance_id']==prepared['scope']['component_instance_id']]}
        else:
            self.native_binding_publication = {"document": {**copy.deepcopy(native["document"]),
                **({"version_guid": expected["document_version_guid"], "is_modified": expected["document_is_modified"]} if expected else {})},
                "wall": copy.deepcopy(native["wall"])}
        from .environment_reference_ranges import read_ranges
        reference_ranges = read_ranges(self, prepared, saved)
        reference_only = saved is not None and reference_ranges is None
        self.publication, self.geometries = project_current(prepared=prepared, saved=saved,
            catalogue=self.catalogue, analyze_command=self.command(reference_only=reference_only), reference_ranges=reference_ranges,
            owner=self)
        import json
        value = json.loads(self.publication)
        value["actions"]["analyze_path_b"] = {"enabled": True, "endpoint": "/api/assessment/analyze", "method": "POST",
            "body": self.command("Path_B", reference_only=reference_only), "registration": "original_serial_owner_canonical_eight_role_v2"}
        self.publication = canonical(value)
        if self.head is not None:
            if self.head.get('storage_format') and 'current_instances' not in self.head['value']:
                self.head = self.entry.namespace.assessment_head(self._session())
            value = json.loads(self.publication)
            value["retained_component_snapshots"] = copy.deepcopy(self.head["value"].get("current_instances", {}))
            value["included_instance_ids"] = [prepared["scope"]["component_instance_id"]]
            value["scope_completeness"] = {"full_model_snapshot": False, "building_total_available": False,
                "reason": "SELECTED_COMPONENT_SNAPSHOT_ONLY_OTHER_ACCEPTED_COMPONENTS_RETAINED_SEPARATELY"}
            self.publication = canonical(value)
            self._publish_building_facades(prepared,saved,value)
        self.refresh_model_publication()

    def _publish_building_facades(self, prepared, saved, value):
        """Only the serial Owner reads exact retained refs; HTTP reads detached bytes."""
        if self.entry.namespace.model_head(self._session()) is not None:
            return
        from .canonical_projection import facade_component_gap, project_facades
        from .environment_reference_ranges import read_ranges
        import json
        publication=(self.context_view or {}).get('building_quantity_publication')
        if not publication or publication.get('status')!='available':return
        native_ref=publication['native_capture_ref'];scope=native_ref['scope']
        if any(scope.get(key)!=prepared['scope'].get(key) for key in
                ('project_id','assessment_session_id','native_document_unique_id')):return
        if any(scope.get(key)!=prepared['scenario'].get(key) for key in ('scenario_id','method_id')):return
        with self.entry.mutex:
            namespace=self.entry.namespace
            native=namespace.preparation(native_ref['preparation_id'],scope,native_ref['input_sha256'])
            need(digest(native)==native_ref['input_sha256'] and native.get('schema_version')=='mas-building-facade-native-bim-input/1.0'
                and native['scope']==scope and native['scope_completeness']=='complete_declared_building_facades',
                'BUILDING_DISPLAY_EXACT_ACCEPTED_NATIVE_PREPARATION_REQUIRED')
            if native['scope_confirmation'].get('assessment_scope_adoption') is not None:return
            retained=self.head['value'].get('current_instances',{});components={};gaps={}
            for facade in native['facades']:
                identity=facade['native_identity_refs'][0];uid=identity['element_unique_id'];ref=retained.get(uid)
                if ref is None:
                    gaps[uid]='BUILDING_COMPONENT_ACCEPTED_CAPTURE_NOT_AVAILABLE';continue
                current=ref['current']
                selected=current==self.current
                frozen=prepared if selected else namespace.preparation(current['preparation_id'],current['scope'],current['input_sha256'])
                need(digest(frozen)==current['input_sha256'] and frozen['scope']==current['scope'],
                    'BUILDING_COMPONENT_EXACT_RETAINED_PREPARATION_REQUIRED')
                gap=facade_component_gap(frozen,prepared,native,identity)
                if gap:gaps[uid]=gap;continue
                result_ref=ref.get('result_ref')
                result=saved if selected else namespace.read_result(result_ref['result_id'],result_ref['result_sha256'],current['scope']) if result_ref else None
                if result is not None:
                    need(result_ref=={key:result[key] for key in ('result_id','result_sha256')}
                        and result['result']['input_sha256']==current['input_sha256'] and result['result']['facts']['scope']==current['scope'],
                        'BUILDING_COMPONENT_EXACT_RETAINED_RESULT_REQUIRED')
                if selected:
                    projected=value
                else:
                    raw,geometries=project_current(prepared=frozen,saved=result,catalogue=self.catalogue,analyze_command={},
                        reference_ranges=read_ranges(self,frozen,result),owner=self)
                    projected=json.loads(raw);self.geometries.update(geometries)
                instance=copy.deepcopy(projected['component_instances'][0])
                instance.update(preparation_ref=copy.deepcopy(current),saved_result=copy.deepcopy(result_ref))
                components[uid]=instance
            value,geometries=project_facades(view=value,native=native,native_ref=native_ref,components=components,gaps=gaps)
            self.geometries.update(geometries)
            self.publication=canonical(value)
            self.entry._same_original_store()


def bind_canonical_owner(service, catalogue):
    service.canonical_assessment = CanonicalAssessmentOwner(service, catalogue, defer_restore=True)
    return service.canonical_assessment
