"""Explicit composition of the original serial Owner and its domain facades.

Only the persistence loop opens the original project. This module selects and
injects dependencies; it never changes another module's globals or calls an
older public main. Admissions and service resources belong to this invocation.
"""
from __future__ import annotations

from contextlib import ExitStack, nullcontext
from dataclasses import dataclass
from functools import partial
import copy
import hashlib
from pathlib import Path
import queue
import re
import sys


@dataclass(frozen=True)
class OwnerLoopPorts:
    project_factory: object
    transport_factory: object
    live_factory: object
    install_guard: object
    emit: object
    project_opened: object
    owner_tick: object
    legacy_persistence: bool = False
    project_closing: object = None
    bind_normal_stop: object = None


class SerialInterleave:
    """Run current commands on the existing Store thread, never a new worker."""
    def __init__(self, original, application):
        self.original, self.application = original, application

    def put_nowait(self, value):
        return self.original.put_nowait(value)

    def get(self, block=True, timeout=None):
        if self.application.normal_stop_requested() or self.application.drain() or self.application.normal_stop_requested():
            raise queue.Empty
        return self.original.get(block=block, timeout=timeout)


class Application:
    def __init__(self, *, profile, dependencies, argv=None):
        self.profile, self.dependencies = profile, dependencies
        self.resources = ExitStack()
        self.service = self.server = None
        self.admissions = {}
        self.reasons = {}
        self.formula_preparation = self.flooring_registration = None
        self.activity = None
        self.project = None
        self.argv, self.constructor_history_input = argv, None
        self._last_installed_handoff_sha256 = None
        self.analysis_successor_maintenance = None
        self.normal_stop_requested = lambda: False

    def __enter__(self):
        return self

    def __exit__(self, *error):
        return self.resources.__exit__(*error)

    def prepare(self):
        d = self.dependencies
        provider = getattr(d, "constructor_history_provider", None)
        if provider is not None:
            selected, lease = provider()
            if lease is not None:
                self.resources.callback(lease.close)
            self.constructor_history_input = selected
            if selected is not None:
                seed = selected["quality"]["known_observed_constructor_total"]
                argv = self.argv
                if selected.get("normal_partial_history") is True:
                    if (type(argv) is not list or argv.count("--prior-owner-constructors") != 1
                            or len(argv) < 2 or argv[-2] != "--prior-owner-constructors"
                            or type(argv[-1]) is not str or not argv[-1].isascii() or not argv[-1].isdigit()
                            or str(int(argv[-1])) != argv[-1] or int(argv[-1]) < seed):
                        raise ValueError("NORMAL_PARTIAL_KNOWN_OBSERVED_PRIOR_ROLLBACK")
                    # The original before_spawn has just checked this command
                    # against its current ledger; no Store or second load here.
                    self.constructor_history_input = copy.deepcopy(selected)
                    self.constructor_history_input["quality"]["known_observed_constructor_total"] = int(argv[-1])
                elif (type(argv) is not list or argv.count("--prior-owner-constructors") != 1
                        or argv[-2:] != ["--prior-owner-constructors", str(seed)]):
                    raise ValueError("RETIRED_UNKNOWN_EXACT_KNOWN_OBSERVED_PRIOR_REQUIRED")
        for name, factory, replay, optional in d.admissions:
            admission = factory()
            # Transfer custody only after successful protected admission. All
            # early failures close the object exactly once, including fatal ones.
            with ExitStack() as pending:
                pending.callback(admission.close)
                failure = None
                with d.phase("owner." + name + "_preflight_inclusive"):
                    with d.protected_replay():
                        try:
                            admission.load()
                            if replay:
                                admission.replay()
                        except d.source_refusal:
                            raise
                        except (ValueError, KeyError, TypeError, OSError, RuntimeError) as error:
                            if not optional:
                                d.emit({"operation": "current_design_owner_preflight", "status": "unavailable",
                                        "reason": str(error), "Store_constructor_calls": 0, "ENV_calls": 0,
                                        "ECO_calls": 0, "Host_calls": 0, "listeners_started": 0})
                                return False
                            failure = str(error)
                self.reasons[name] = failure
                if failure is None:
                    self.admissions[name] = admission
                    self.resources.callback(pending.pop_all().close)
                else:
                    self.admissions[name] = None
        current = self.admissions.get("current")
        if current is not None:
            d.emit({"operation": "current_design_owner_preflight",
                    "status": "accepted_exact_owner_use", "admission": current.receipt(),
                    "Store_constructor_calls": 0, "listeners_started": 0})
        if "context" in self.admissions:
            d.emit({"operation": "demo_context_owner_preflight",
                    "context_reason": self.reasons["context"], "ECO_reason": self.reasons["eco"],
                    "Store_constructor_calls": 0, "ENV_calls": 0, "ECO_calls": 0})
        return True

    def compose_service(self, project):
        d = self.dependencies
        self.project = project
        if self.service is not None:
            raise RuntimeError("ORIGINAL_OWNER_SERVICE_ALREADY_COMPOSED")
        if project.reason is not None or project.entry is None:
            return
        current = self.admissions["current"]
        current.replay()
        options = dict(existing_original_entry=project.entry, normal_loader=project.loader, admission=current)
        if d.freeze_entry is not None:
            options["freeze_entry"] = d.freeze_entry(existing_original_entry=project.entry)
        service = d.call("owner.original_service_constructor_and_recovery_inclusive",
                         d.build_domain_service, options, self.admissions, self.reasons, self.resources)
        if self.profile == "pipeline":
            service = d.call("owner.material_pipeline_facade_constructor_inclusive",
                             self._compose_pipeline, original=service, entry=project.entry)
        self.service = service
        controller = getattr(service, 'canonical_assessment', None)
        defer_assessment = getattr(controller, '_assessment_publication_deferred', False)
        if controller is not None:
            controller._normal_stop_requested = self.normal_stop_requested
            if self.activity is not None:
                controller.run_history_activity = self.activity
                controller._model_stop_requested = self.activity.model_stop_requested
                controller._model_pause_at_boundary = self.activity.model_pause_at_boundary
                controller._model_retirement_dependencies = self.activity.model_retirement_dependencies
        selected = self.constructor_history_input
        if self.activity is not None and selected is not None and selected.get('ordinary_restart') is True:
            binding = selected['business_handoff_binding']
            self.activity.bind_spent_business_handoff(selected.get('spent_business_handoff', ()))
            if binding['project_id'] != project.entry.project['project_id'] or binding['scope'] != project.entry.project['scope']:
                raise ValueError('BUSINESS_HANDOFF_ORIGINAL_OPEN_PROJECT_CHANGED')
            context = getattr(service, 'project_context_entry', None)
            scopes = ({'unified_project_context_save': {'project_id': context.original.project['project_id'],
                'assessment_session_id': context.session_id}} if context is not None else {})
            from .grain_io_guard_r1 import bind_restart_checkpoint
            import os
            bind_restart_checkpoint(selected['business_checkpoint'], binding,
                {'owner_pid': os.getpid(), 'transport_instance_id': self.activity.session_id})
            if selected.get('sqlite_business_state') is True:
                from .sqlite_business_handoff import SqliteBusinessHandoff
                from .owner_activity import validate_business_handoff
                state = SqliteBusinessHandoff(project.owner, binding,
                    selected['business_checkpoint']['startup_operation_id'],
                    previous_attempts=selected['previous_startup_operation_ids'])
                previous = state.restore()
                if previous is not None:
                    validate_business_handoff(previous, binding)
                self.activity._sqlite_handoff = state
                self.activity._spent_business_handoff |= state.retired_run_requests()
                self.activity._bind_business_handoff(binding, self.emit_business_handoff,
                    previous, scopes, installed=True)
            elif selected.get('installed_runtime_history') is True:
                self.activity._bind_business_handoff(binding, self.emit_business_handoff,
                    selected.pop('business_handoff'), scopes, installed=True)
            else:
                self.activity.bind_business_handoff(binding, self.emit_business_handoff, selected['business_handoff'],
                    operation_scopes=scopes)
            def read_original_analyze_rejection(command, original_response, original_identity):
                from unified_assessment_r1.model_acceptance import read_original_analyze_rejection as read_original
                return read_original(service,command,original_response,original_identity=original_identity)
            def read_original_capture_acceptance(command, original_response, original_identity):
                from unified_assessment_r1.model_acceptance import (read_original_capture_acceptance as read_original,
                    read_committed_capture_after_error)
                if original_response[0] == 503:
                    return read_committed_capture_after_error(service,command,original_response,
                        original_identity=original_identity)
                return read_original(service,command,original_response,original_identity=original_identity)
            self.activity.reconcile_handoff(service,read_original=True,
                read_assessment_original=not defer_assessment,
                read_original_analyze_rejection=read_original_analyze_rejection,
                read_original_capture_acceptance=read_original_capture_acceptance)
            if defer_assessment:
                controller.reconcile_selected_assessment = lambda: self.activity.reconcile_handoff(service,
                    read_original=True, assessment_only=True,
                    read_original_analyze_rejection=read_original_analyze_rejection,
                    read_original_capture_acceptance=read_original_capture_acceptance)
        if "context" in self.admissions:
            self.server.publish_context(service.context_value)
        if "agents" in self.admissions:
            self.server.publish_agents(service)
        if self.profile == "pipeline":
            authority = service.pipeline_authority
            if authority is not None and authority.policy.get("accepted_formula_preparations"):
                self.formula_preparation = d.prepare_formula(service)
            if authority is not None and authority.policy.get("accepted_flooring_rule_preparations"):
                self.flooring_registration = d.prepare_flooring(service)
            self.publish_prepared()
            d.call("owner.initial_pipeline_publication", self.server.publish_pipeline, service)
            d.event("owner.initial_service_facade_published_not_API_or_Web_ready")
        self.server.publish_collection(d.canonical(service.read_collection()))
        if self.profile == "pipeline":
            from unified_assessment_r1.context.context_transport import publish_context
            publish_context(self.server, service)
            _run_selected_analysis_successor(self)
            self.server.publish_assessment()
        self.publish_host_binding()

    def _compose_pipeline(self, *, original, entry):
        # Reuse only retained Source facts within this synchronous constructor.
        # Each nested authorization still checks native custody before returning.
        with self.dependencies.protected_replay():
            service = self.dependencies.pipeline_service(original=original)
            # Register all returned resources before the outer native exit can
            # refuse. ExitStack attempts every release if a closer fails.
            if service.pipeline_authority is not None:
                self.resources.callback(service.pipeline_authority.close)
            if service.shared_broker is not None:
                self.resources.callback(service.close_portable_preparations_after_broker)
                self.resources.callback(service.shared_broker.close)
            self.resources.callback(service.close_material_grain_resources)
            service.package_source_entry = entry
            from shared_evidence_pool_r1.owner_lifetime import bind_shared_evidence_pool
            # Last registered resources close before their borrowed broker and
            # authority, including failure during the following constructors.
            self.resources.callback(service.close_shared_evidence_pool)
            canonical_material, canonical_error = None, None
            if service.pipeline_authority is not None and "canonical_source_authority" in service.pipeline_authority.policy:
                try:
                    from shared_evidence_pool_r1.original_source_authority_r1 import bind_original_source_input
                    canonical_material = bind_original_source_input(service.pipeline_authority, service=service, resources=self.resources)
                except (ValueError, OSError, RuntimeError) as error:
                    canonical_error = str(error)
            installed_pool = getattr(service.pipeline_authority, "installed_pool_profile", None)
            catalogue = None
            if installed_pool is not None:
                # Genuine initialized pool metadata exists before any material
                # release. Source-dependent fact/import gates stay independent.
                from pathlib import Path
                from unified_assessment_r1.catalogue.catalogue_provider import load_catalogue
                from shared_evidence_pool_r1.user_material_package_r1 import bind_user_material_input
                catalogue = load_catalogue(Path(__file__).resolve().parents[1] / "unified_assessment_r1/catalogue")
                user_material = bind_user_material_input(catalogue=catalogue, replay_current=service._serial)
                bind_shared_evidence_pool(service, getattr(self.dependencies, "profile", {}),
                    canonical_material=canonical_material, user_material=user_material)
                service._canonical_material_source_error = canonical_error
            elif canonical_error is None and canonical_material is not None:
                bind_shared_evidence_pool(service, getattr(self.dependencies, "profile", {}),
                    canonical_material=canonical_material)
            else:
                service._shared_evidence_pool_selected = True
                service._shared_evidence_pool = None
                service._shared_evidence_pool_error = canonical_error or "CANONICAL_SOURCE_AUTHORITY_NOT_SELECTED"
            if service._shared_evidence_pool_selected and service._shared_evidence_pool is not None:
                from .registered_source_aliases_r1 import bind_original_owner_controller
                bind_original_owner_controller(service)
            service.user_data_packages.refresh_bindings()
            restore_bound = getattr(self.dependencies, "restore_pipeline_publications_after_binding", None)
            if restore_bound is not None:
                restore_bound(service)
            from pathlib import Path
            from unified_assessment_r1.catalogue.catalogue_provider import load_catalogue
            from unified_assessment_r1.canonical_owner import bind_canonical_owner
            from unified_assessment_r1.canonical_host_binding import bind_activity
            from unified_assessment_r1.context_binding import compose_project_data
            selected_scope = service.pipeline_authority.policy.get("canonical_assessment_scope") if service.pipeline_authority is not None else None
            installed = getattr(service.pipeline_authority, '_installed_runtime', None)
            admission = (installed.library_read_scope() if installed is not None
                and getattr(installed, '_library_read_scope', None) is None else nullcontext())
            with admission:
                if selected_scope is not None:
                    service.publish_runtime_progress = self.activity.publish_progress
                    service.canonical_host_binding = bind_activity(self.activity, selected_scope)
                    if "read_assessment" in service.pipeline_authority.policy.get("canonical_assessment_operations", []):
                        if catalogue is None:
                            catalogue = load_catalogue(Path(__file__).resolve().parents[1] / "unified_assessment_r1/catalogue")
                        bind_canonical_owner(service, catalogue)
                    else:
                        service.canonical_assessment_unavailable_reason = "CANONICAL_ASSESSMENT_CURRENT_ROOT_OPERATION_NOT_SELECTED"
                return compose_project_data(original=service, original_entry=entry, defer_assessment=installed is not None)

    def publish_host_binding(self):
        installation = getattr(self.dependencies, 'installation', None)
        if self.activity is None or self.project is None or installation is None:
            return
        entry = self.project.entry
        owner = getattr(self.service, '_wall_owner', None)
        native = [(state.prepared or {}).get('native_binding')
                  for state in getattr(owner, '_walls', {}).values()]
        canonical_owner = getattr(self.service, "canonical_assessment", None)
        canonical_native = getattr(canonical_owner, "native_binding_publication", None)
        if canonical_native is not None:
            if type(canonical_native.get('objects')) is list:
                # The accepted model is the current explicit inventory; old
                # scientific wall publications remain historical Store facts.
                native = [canonical_native]
            else:
                native = [value for value in native if type(value) is dict and not (
                    value.get("document", {}).get("unique_id") == canonical_native["document"]["unique_id"] and
                    value.get("wall", {}).get("unique_id") == canonical_native["wall"]["unique_id"])] + [canonical_native]
        self.activity.publish_host_binding({
            'installation_id': installation['installation_id'],
            'source_origin': installation['source_origin'],
            'project_id': entry.project['project_id'], 'scope': entry.project['scope'],
            'native_bindings': [value for value in native if type(value) is dict],
            'accepted_model_ref': (getattr(canonical_owner, 'accepted_model_publication', None) or {}).get('accepted_model_ref')})

    def publish_prepared(self):
        d = self.dependencies
        changed = False
        if self.formula_preparation is not None:
            changed = d.append_formula(self.service, self.formula_preparation)
        if self.flooring_registration is not None:
            changed = d.append_flooring(self.service, self.flooring_registration) or changed
        if changed:
            self.server.publish_pipeline(self.service)

    def drain(self):
        if self.service is None or self.server is None:
            return False
        processed = self.dependencies.drain(server=self.server, service=self.service)
        if self.normal_stop_requested():
            return processed
        if processed and self.profile == "pipeline":
            self.publish_prepared()
            controller = getattr(self.service, 'canonical_assessment', None)
            if getattr(controller, '_publish_selected_project_context', False):
                from unified_assessment_r1.context.context_transport import publish_context
                publish_context(self.server, self.service)
                controller._publish_selected_project_context = False
        if processed:
            self.publish_host_binding()
        return processed

    def owner_tick(self):
        if self.activity is not None and self.service is not None:
            self.activity.flush_business_state()
            runs = getattr(self.service, "public_runs", None)
            canonical_owner = getattr(self.service, "canonical_assessment", None)
            held = getattr(canonical_owner, '_held_model_publication', None)
            if (held is not None and not canonical_owner._assessment_publication_deferred
                    and getattr(canonical_owner, '_model_analysis_batch', None) is None and not self.normal_stop_requested()):
                from project_clients import assessment_history_revision
                from unified_assessment_r1.model_publication import run_history_visibility
                visibility = run_history_visibility(self.service, canonical_owner._session()['project_id'])
                if held.manifest['dependencies'].get('assessment_visibility_sha256') != assessment_history_revision(visibility):
                    canonical_owner.refresh_model_publication()
            canonical_pair = getattr(canonical_owner, "path_b_publication", None)
            if canonical_pair is not None:
                runs = {**(runs or {}), canonical_pair["state"]["run_id"]: canonical_pair["state"]}
            if type(runs) is dict:
                self.activity.reconcile_agent_starts(runs)
            # Path A and display-only work have no Agent run. Their original
            # responses still need normal reconciliation and idle settlement.
            self.activity.reconcile(self.service)
            self.activity.reconcile_handoff(self.service,
                read_assessment_original=not getattr(canonical_owner, '_assessment_publication_deferred', False),
                publish_recovered_packages=getattr(self.server, 'publish_recovered_packages', None))
            if (canonical_owner is not None and not canonical_owner._assessment_publication_deferred
                    and 'model_snapshot_storage' in self.service.pipeline_authority.policy
                    and not self.normal_stop_requested()):
                revision = self.activity.snapshot()['revision']
                if getattr(canonical_owner, '_model_retirement_checked_revision', None) != revision:
                    canonical_owner._model_retirement_checked_revision = revision
                    try:
                        namespace = canonical_owner.entry.namespace
                        pending = namespace.pending_model_snapshot_successors(canonical_owner._session())
                    except (ValueError, KeyError, TypeError, OSError) as error:
                        canonical_owner.entry.secondary_failures.append(error)
                        pending = []
                    active = (canonical_owner.model_descriptor() or {}).get('accepted_model_ref') if pending else None
                    for ref in pending:
                        if self.normal_stop_requested():
                            break
                        try:
                            if canonical_owner.retire_settled_model_predecessor(ref) and ref == active:
                                canonical_owner.refresh_model_publication()
                        except (ValueError, KeyError, TypeError, OSError) as error:
                            canonical_owner.entry.secondary_failures.append(error)
            self.activity.publish(runs if type(runs) is dict else {})

    def emit_business_handoff(self, value):
        selected = self.constructor_history_input
        if value['operation'] == 'original_owner_business_handoff':
            handoff = value['business_handoff']
            if selected.get('installed_runtime_history') is True:
                from .grain_io_guard_r1 import write_installed_current_checkpoint
                body = self.dependencies.canonical(handoff)
                digest = hashlib.sha256(body).hexdigest()
                metadata = {**selected['business_checkpoint'], 'business_handoff_sha256': digest}
                # The handoff key sorts first in the fixed v1 checkpoint envelope.
                raw = b''.join((b'{"business_handoff":', body, b',', self.dependencies.canonical(metadata)[1:]))
                checkpoint = {**metadata, 'business_handoff': handoff}
                changed = write_installed_current_checkpoint(checkpoint, raw)
                if changed or self._last_installed_handoff_sha256 != digest:
                    publication = {'operation': value['operation'], 'business_handoff_sha256': digest}
                    if selected.get('stdout_diagnostics_only') is not True:
                        publication['business_handoff'] = handoff
                    self.dependencies.emit(publication)
                    self._last_installed_handoff_sha256 = digest
                return
            checkpoint = {**selected['business_checkpoint'], 'business_handoff': value['business_handoff'],
                          'business_handoff_sha256': value['business_handoff_sha256']}
            from .grain_io_guard_r1 import restart_checkpoint_io
            raw = self.dependencies.canonical(checkpoint)
            with restart_checkpoint_io(checkpoint, raw):
                selected['business_checkpoint_writer'](Path(checkpoint['path']), raw)
        elif value['operation'] == 'original_owner_business_reconciliation' and selected.get('stdout_diagnostics_only') is True:
            row = value['original_operation']
            value = {**value, 'original_operation': {key: row[key] for key in
                ('origin', 'operation', 'command_sha256', 'disposition')}}
        self.dependencies.emit(value)

    def qualify_constructor_observation(self, value):
        selected = self.constructor_history_input
        if selected is None:
            return value
        calls = value.get("Store_constructor_calls_this_process")
        if calls is None and self.project is not None:
            calls = self.project.constructor_calls
        if selected.get("installed_runtime_history") is True:
            quality = copy.deepcopy(selected["quality"])
            quality["known_observed_constructor_total"] += calls if calls is not None else 0
            return {**value, "constructor_history": quality,
                "observed_total_semantics": "known_observed_runtime_owner_constructors_unknown_attempts_retained",
                "new_lifetime_actual_constructor_calls": calls}
        if calls is not None and (type(calls) is not int or calls not in (0, 1)):
            raise ValueError("RETIRED_UNKNOWN_CURRENT_LIFETIME_COUNT_INVALID")
        quality = copy.deepcopy(selected["quality"])
        seed = quality["known_observed_constructor_total"]
        quality["known_observed_constructor_total"] += calls if calls is not None else 0

        def qualified(mapping):
            if ("prior_observed_Store_constructors" in mapping
                    and mapping["prior_observed_Store_constructors"] != seed):
                raise ValueError("RETIRED_UNKNOWN_OBSERVATION_PRIOR_CHANGED")
            if ("observed_Store_constructors_including_this_process" in mapping
                    and (calls is None or mapping["observed_Store_constructors_including_this_process"]
                         != quality["known_observed_constructor_total"])):
                raise ValueError("RETIRED_UNKNOWN_OBSERVATION_KNOWN_TOTAL_CHANGED")
            return {**mapping, "constructor_history": copy.deepcopy(quality),
                "constructor_history_disposition_ref": dict(selected["disposition_ref"]),
                "observed_total_semantics": "known_observed_constructor_total",
                "new_lifetime_actual_constructor_calls": calls,
                **({"constructor_history_continuation_ref": dict(selected["continuation_ref"])}
                   if selected.get("normal_partial_history") is True else {}),
                **({"ordinary_restart_snapshot_ref": dict(selected["restart_snapshot_ref"]),
                    "generic_restart_contract_ref": dict(selected["generic_restart_contract_ref"])}
                   if selected.get("ordinary_restart") is True else {})}

        def accounting_effects(mapping):
            result = dict(mapping)
            effects = result.get("effects")
            if type(effects) is dict and ("prior_observed_Store_constructors" in effects
                    or "observed_Store_constructors_including_this_process" in effects):
                result["effects"] = qualified(effects)
            return result

        result = accounting_effects(qualified(value))
        if type(result.get("results")) is list:
            result["results"] = [{**row, "output": accounting_effects(row["output"])}
                if type(row) is dict and type(row.get("output")) is dict else row for row in result["results"]]
        return result

    def emit(self, value):
        if (self.analysis_successor_maintenance is not None
                and value.get("operation") == "existing_original_owner_close"
                and value.get("owner_close_returned") is True):
            value = {**value, "analysis_successor_maintenance": self.analysis_successor_maintenance}
        self.dependencies.emit(self.qualify_constructor_observation(value))

    def loop_ports(self):
        d, application = self.dependencies, self
        if self.profile == "persistence":
            return OwnerLoopPorts(d.project, d.persistence_transport, d.live, d.original_guard,
                                  self.emit, lambda project: None, lambda: None, True)

        from .owner_activity import OwnerActivity, respond

        class CurrentTransport(d.transport):
            def __init__(self):
                super().__init__()
                application.activity = OwnerActivity(self._transport_instance_id)
                self.original_analysis_recovery=application.activity.original_analysis_recovery
                self.commands = application.activity.track_queue(self.commands)

            def respond(self, handler):
                if not respond(application.activity, handler, d.canonical, transport=self):
                    return super().respond(handler)

        class SharedTransport(d.persistence_transport):
            def __init__(self, *args, **kwargs):
                super().__init__(*args, **kwargs)
                self.current_design = CurrentTransport()
                application.server = self.current_design
                self.commands = application.activity.track_queue(self.commands, operation='persistence_freeze_start')
                self.eco_commands = application.activity.track_queue(self.eco_commands, operation='persistence_eco_save')
                self.commands = SerialInterleave(self.commands, application)

            def start(self):
                self.current_design.start()
                try:
                    super().start()
                except BaseException:
                    self.current_design.close()
                    raise

            def close(self):
                try:
                    self.current_design.close()
                finally:
                    super().close()

        class ScopedLive(d.live):
            def publish(self, observation):
                observation = dict(observation)
                observation["effects"] = dict(observation.get("effects", {}))
                observation["effects"]["startup_observation_scope"] = "current_project_original_owner_lifecycle"
                if application.service is not None:
                    observation["effects"]["current_design_owner"] = dict(application.service.observations)
                return super().publish(application.qualify_constructor_observation(observation))

        def emit(value):
            value = dict(value)
            value["retained_runner_observation_scope"] = "current_project_original_owner_lifecycle"
            if application.service is not None:
                value["current_design_owner_observations"] = dict(application.service.observations)
            application.emit(value)

        def bind_normal_stop(event):
            self.normal_stop_requested = event.is_set

        def close_project_resources():
            try:
                if self.activity is not None and self.activity._sqlite_handoff is not None:
                    self.activity.flush_business_state()
                    # The existing closed-data route consumes this derived proof
                    # once. Live recovery opens the original SQLite rows.
                    self.emit_business_handoff({'operation': 'original_owner_business_handoff',
                        'business_handoff': self.activity.business_handoff()})
            finally:
                self.resources.close()

        return OwnerLoopPorts(d.project, SharedTransport, ScopedLive,
                              partial(d.guard, admission=self.admissions["current"]), emit,
                              self.compose_service, self.owner_tick, project_closing=close_project_resources,
                              bind_normal_stop=bind_normal_stop)


def _agent_layer(original, authority, unavailable_reason, *, history_only=False):
    from eight_agent_runtime_r1.service import AgentRunOwnerService, UnavailableAgentRunOwnerService
    binding_diagnostics = {}
    try:
        return AgentRunOwnerService(original=original, authority=authority,
            unavailable_reason=unavailable_reason, binding_diagnostics=binding_diagnostics, history_only=history_only)
    except Exception as error:
        return UnavailableAgentRunOwnerService(original=original,
            reason="EIGHT_AGENT_INITIALIZATION_FAILED:" + type(error).__name__ + ":" + str(error),
            binding_diagnostics=binding_diagnostics)


def _selected_constructor_history():
    """Read only the current selected recovery DATA; this grants no recovery."""
    import normal_entry_pool_bridge_r1 as bridge
    view = bridge.selected_runtime_build_view()
    history_ref, _ = bridge._selected_recovery_refs(view)
    if history_ref is None:
        return None, None
    selection = bridge._SelectedNormalHistory(bridge._ACTIVE, history_ref)
    try:
        current = bridge._runtime_commit_document(selection.read_ref(history_ref))
        if "generic_restart_contract_ref" in current:
            core = bridge.selected_original_metadata_module(selection, "standalone_core", "standalone_r1/standalone_core.py")
            lifecycle = bridge.selected_original_metadata_module(selection, "owner_lifecycle", "standalone_r1/owner_lifecycle.py")
            implementation = view.runtime_ref("standalone_runtime_r1/unexpected_termination_recovery_r1.py")
            module = sys.modules.get(bridge.RECOVERY_MODULE)
            if module is None:
                module = bridge._fixed_recovery_module(selection, implementation)
            else:
                bridge._verify_loaded_source(module, selection.read_ref(implementation), module.__file__)
            instance, profile = bridge.installation_instance_and_profile()
            module.validate_generic_restart_selector(current["generic_restart_contract_ref"], bridge.require)
            contract = core.document(selection.read_ref(current["generic_restart_contract_ref"]))
            module.validate_generic_restart_contract(contract, core=core, source_scope=selection.scope, config=profile)
            root = Path(module.__file__).parent.parent / "standalone_r1/runtime"
            _, ledger_raw = lifecycle.file_pin(root / "owner-lifecycle.json")
            row = core.document(ledger_raw)["attempts"][-1]
            restart = row.get("ordinary_restart")
            bridge.require(type(restart) is dict and type(restart.get("startup_operation_id")) is str
                and re.fullmatch("[a-f0-9]{32}", restart["startup_operation_id"]),
                "GENERIC_RESTART_CURRENT_STARTUP_INTENT_REQUIRED")
            reference = restart["snapshot_ref"]
            bridge.require(Path(reference["path"]) == root / ("restart." + restart["startup_operation_id"] + ".prior.json"),
                "GENERIC_RESTART_ORIGINAL_SNAPSHOT_PATH_CHANGED")
            pinned, raw = lifecycle.file_pin(reference["path"])
            snapshot = core.document(raw)
            bridge.require(pinned == reference and snapshot.get("schema_version") == "mas-original-owner-ordinary-restart-snapshot/1.0"
                and snapshot.get("fixture_only") is False and snapshot["constructor_history"] == restart["constructor_history"]
                and snapshot["startup_operation_id"] == restart["startup_operation_id"]
                and snapshot["supervisor_session_id"] == restart["supervisor_session_id"]
                and snapshot["source_identity"] == core.document(selection.scope.source_identity)
                and snapshot["root_profile_sha256"] == instance["configuration_refs"]["deployment"]["sha256"]
                and snapshot["generic_restart_contract_ref"] == current["generic_restart_contract_ref"]
                and snapshot["current_binding"] == core.document(selection.scope.current_binding)
                and snapshot["mode_id"] == selection.scope.mode_id
                and snapshot["owner_scope"] == core.document(selection.scope.owner_scope)
                and snapshot["original_store"] == profile["original_store"],
                "GENERIC_RESTART_CURRENT_STARTUP_SNAPSHOT_CHANGED")
            from .owner_activity import validate_business_handoff
            validate_business_handoff(snapshot['business_handoff'],
                {'project_id': profile['original_store']['project_id'],
                 'scope': profile['original_store']['scope'], 'original_store': profile['original_store']})
            return {"quality": snapshot["constructor_history"], "ordinary_restart": True, "normal_partial_history": True,
                "business_handoff": snapshot["business_handoff"],
                "business_checkpoint": {'schema_version': 'mas-original-owner-business-checkpoint/1.0',
                    'path': str(root / ('business-handoff.current.' + restart['startup_operation_id'] + '.json')),
                    'startup_operation_id': restart['startup_operation_id'],
                    'supervisor_session_id': restart['supervisor_session_id']},
                "business_checkpoint_writer": core.backed_write,
                "business_handoff_binding": {"project_id": profile['original_store']['project_id'],
                    "scope": profile['original_store']['scope'], "original_store": profile['original_store']},
                "disposition_ref": dict(current["retired_unobserved_disposition_ref"]),
                "continuation_ref": dict(current["normal_partial_history_continuation_ref"]),
                "restart_snapshot_ref": dict(reference), "generic_restart_contract_ref": dict(current["generic_restart_contract_ref"])}, selection
        if "retired_unobserved_disposition_ref" not in current:
            selection.close()
            return None, None
        reference = current["retired_unobserved_disposition_ref"]
        value = bridge._runtime_commit_document(selection.read_ref(reference))
        implementation = value["implementation_ref"]
        module = sys.modules.get(bridge.RECOVERY_MODULE)
        if module is None:
            module = bridge._fixed_recovery_module(selection, implementation)
        else:
            source = selection.read_ref(implementation)
            bridge._verify_loaded_source(module, source, module.__file__)
        _, profile = bridge.installation_instance_and_profile()
        bridge.require(module.is_retired_unobserved(value) and value["fixture_only"] is False
            and value["mode_id"] == selection.scope.mode_id
            and value["current_binding"] == bridge._runtime_commit_document(selection.scope.current_binding.encode("utf-8"))
            and value["owner_scope"] == bridge._runtime_commit_document(selection.scope.owner_scope.encode("utf-8"))
            and value["original_store"] == profile["original_store"],
            "RETIRED_UNKNOWN_SELECTED_CURRENT_SCOPE_OR_STORE_CHANGED")
        if "normal_partial_history_continuation_ref" in current:
            reader = sys.modules.get(bridge.NORMAL_HISTORY_MODULE)
            if reader is None:
                reader = bridge._fixed_normal_history_module(selection)
            else:
                source = selection.read_ref(current["implementation_ref"])
                bridge._verify_loaded_source(reader, source, reader.__file__)
            partial = reader.read_normal_partial_history(selection, current, value,
                need=bridge.require, document=bridge._runtime_commit_document)
            return {"quality": partial["quality"], "disposition_ref": dict(reference),
                "normal_partial_history": True,
                "continuation_ref": dict(current["normal_partial_history_continuation_ref"])}, selection
        return {"quality": module.retired_constructor_history(value, bridge.require),
            "disposition_ref": dict(reference)}, selection
    except BaseException:
        with bridge._preserve_first_scope_failure():
            selection.close()
        raise


def production_dependencies(profile):
    """Select real implementations once. No Store, listener or replay here."""
    from types import SimpleNamespace
    from env_candidate_owner_runner_r2.existing_project import ExistingProjectReports, install_existing_project_guard
    from live_status import LiveStatusServer
    from path_b_start_freeze_r1.http_persistence_r1 import PersistenceFreezeHttpServer
    from path_b_start_freeze_r1.owner_store import LocalProjectPathBFreezeEntry
    from path_b_start_freeze_r1.runner import emit
    from path_b_start_freeze_r1.http import canonical
    from explicit_source_pool_r1 import SourcePoolRefusal
    from normal_entry_pool_bridge_r1 import protected_admission_replay
    from startup_diagnostics_r1 import phase, call, event
    project_factory = (ExistingProjectReports if profile == "persistence" else
                       partial(ExistingProjectReports, use_historical_reports=False))
    d = SimpleNamespace(constructor_history_provider=_selected_constructor_history,
                        project=project_factory, original_guard=install_existing_project_guard,
                        persistence_transport=PersistenceFreezeHttpServer, live=LiveStatusServer,
                        freeze_entry=LocalProjectPathBFreezeEntry, emit=emit, canonical=canonical,
                        source_refusal=SourcePoolRefusal, protected_replay=protected_admission_replay,
                        phase=phase, call=call, event=event, admissions=[])
    if profile == "persistence":
        return d
    from normal_entry_pool_bridge_r1 import installation_instance_and_profile
    d.installation, d.profile = installation_instance_and_profile()
    if d.installation.get("schema_version") in ("mas-installation-instance/1.2", "mas-installation-instance/1.3"):
        from .initialized_project import InitializedProjectReports
        d.project = InitializedProjectReports
        from normal_entry_pool_bridge_r1 import load_installed_runtime_helper
        return load_installed_runtime_helper().configure_dependencies(d, profile=profile)
    from new_model_multiwall_r1.admission import NewModelAdmission
    from new_model_multiwall_r1.service import _MultiWallOwnerService
    from new_model_multiwall_r1.transport import CurrentDesignHttpServer, drain_one_on_owner
    from new_model_multiwall_r1.guard import install_current_design_guard
    d.admissions = [("current", NewModelAdmission, True, False)]
    d.transport, d.drain, d.guard = CurrentDesignHttpServer, drain_one_on_owner, install_current_design_guard
    if profile in ("demo", "agents", "pipeline"):
        from new_model_eco_execution_r1.admission import CurrentDesignECOAdmission
        from new_model_eco_execution_r1.service import _MultiWallECOOwnerService
        from project_demo_context_r1.admission import DemoContextAdmission
        from project_demo_context_r1.service import DemoContextOwnerService
        from project_demo_context_r1.transport import DemoContextHttpServer, drain_one_on_owner
        d.admissions[:0] = [("eco", CurrentDesignECOAdmission, True, True)]
        if profile != "pipeline":
            d.admissions.insert(1, ("context", DemoContextAdmission, True, True))
        d.transport, d.drain = DemoContextHttpServer, drain_one_on_owner
    if profile in ("agents", "pipeline"):
        from eight_agent_runtime_r1.admission import EightAgentAdmission
        from eight_agent_runtime_r1.service import AgentRunOwnerService, UnavailableAgentRunOwnerService
        from eight_agent_runtime_r1.transport import AgentRunHttpServer, drain_one_on_owner
        d.admissions.insert(0, ("agents", EightAgentAdmission, False, True))
        d.transport, d.drain = AgentRunHttpServer, drain_one_on_owner
    if profile == "pipeline":
        from .compose import compose_after_original_owner
        from .transport import MaterialPipelineHttpServer, drain_one_on_owner
        from .grain_io_guard_r1 import install_current_design_guard
        from .formula_core_r5 import prepare_formula_capabilities, append_prepared_capabilities
        from .flooring_rule_registration_r1 import prepare_flooring_rule_registration, append_flooring_rule_registration
        from unified_assessment_r1.context.context_transport import transport_factory
        d.transport, d.drain, d.guard = transport_factory(MaterialPipelineHttpServer), drain_one_on_owner, install_current_design_guard
        d.pipeline_service = compose_after_original_owner
        d.prepare_formula, d.append_formula = prepare_formula_capabilities, append_prepared_capabilities
        d.prepare_flooring, d.append_flooring = prepare_flooring_rule_registration, append_flooring_rule_registration

    def build_domain_service(options, admissions, reasons, resources):
        if profile == "multiwall":
            return _MultiWallOwnerService(**options)
        eco = _MultiWallECOOwnerService(**options, eco_admission=admissions["eco"],
                                       eco_unavailable_reason=reasons["eco"])
        # Register before subsequent facade constructors can fail.
        resources.callback(eco.close_eco_custody)
        service = eco
        if profile != "pipeline":
            service = DemoContextOwnerService(original=eco,
                         existing_original_entry=options["existing_original_entry"],
                         admission=admissions["context"], unavailable_reason=reasons["context"])
        if profile in ("agents", "pipeline"):
            service = _agent_layer(service, admissions["agents"], reasons["agents"], history_only=(profile == "pipeline"))
        return service
    d.build_domain_service = build_domain_service
    return d


def _prepare_optional_numeric_runtime():
    """Load Windows numeric DLLs before stdin readers, broker and HTTP threads.

    Importing Pymoo/console progress is deliberately left to explicit search.
    These imports neither construct an optimizer nor evaluate a candidate.
    """
    if sys.platform != "win32":
        return None
    import os
    # Process-local bounds, established before either OpenBLAS DLL initializes.
    for name in ("OPENBLAS_NUM_THREADS", "OPENBLAS_DEFAULT_NUM_THREADS", "OMP_NUM_THREADS"):
        os.environ[name] = "1"
    try:
        import numpy
        from scipy.linalg import blas
        from scipy.spatial import distance
    except (ImportError, OSError) as error:
        # Optional search dependencies must not disable ordinary assessment.
        # The original explicit search/backend still owns its admission/error.
        return {"operation": "owner_optional_numeric_initialization",
                "status": "dependency_unavailable", "exception_type": type(error).__name__,
                "solver_started": False}
    return {"operation": "owner_optional_numeric_initialization", "status": "ready",
            "blas_threads": 1, "solver_started": False}


def run_application(argv=None, *, profile="pipeline", dependencies=None, run_loop=None):
    if argv is None:
        argv = sys.argv[1:]
    if profile not in ("pipeline", "agents", "demo", "multiwall", "persistence"):
        raise ValueError("UNKNOWN_OWNER_APPLICATION_PROFILE")
    argv = list(sys.argv[1:] if argv is None else argv)
    if profile != "persistence" and "--run" in argv and "--watch" not in argv:
        raise ValueError("CURRENT_DESIGN_SERIAL_OWNER_REQUIRES_WATCH_LIFECYCLE")
    if dependencies is None:
        # This boundary is earlier than every owner-loop listener/worker/stop-reader.
        numeric_status = _prepare_optional_numeric_runtime() if profile == "pipeline" else None
        dependencies = production_dependencies(profile)
        if numeric_status is not None:
            dependencies.emit(numeric_status)
    if run_loop is None:
        from path_b_start_freeze_r1.runner_persistence_r1 import run_owner_lifecycle
        run_loop = run_owner_lifecycle
    with Application(profile=profile, dependencies=dependencies, argv=argv) as application:
        try:
            prepared = application.prepare()
        except BaseException as error:
            # This boundary precedes run_loop and its only project factory.
            # Report actual pre-Store failure, then preserve the original error.
            application.emit({"operation": "owner_application_preparation_failed",
                "status": "unavailable", "exception_type": type(error).__name__,
                "reason": str(error), "Store_constructor_calls_this_process": 0,
                "lifecycle_phase": "before_owner_loop"})
            raise
        if not prepared:
            application.emit({"operation": "owner_application_preparation_refused",
                "status": "unavailable", "Store_constructor_calls_this_process": 0,
                "lifecycle_phase": "before_owner_loop"})
            return 2
        return run_loop(argv, ports=application.loop_ports())


def main(argv=None, *, profile="pipeline"):
    from pathlib import Path
    runtime = Path(__file__).resolve().parents[2]
    helper_directory = str(runtime / "standalone_runtime_r1")
    if helper_directory not in sys.path:
        sys.path.insert(0, helper_directory)
    from normal_entry_pool_bridge_r1 import normal_source_custody
    from startup_diagnostics_r1 import diagnostic_scope, event
    with diagnostic_scope("owner"):
        event("owner.selected_runner_entered")
        with normal_source_custody(runtime, retain_authority_source_inputs=True):
            return run_application(argv, profile=profile)


_SELECTED_ANALYSIS_SUCCESSOR = {'path': 'D:/Structure/_bounded_work/r56_owner_continuity/R59C_ANALYSIS_SUCCESSOR_SELECTION.json', 'bytes': 8442, 'sha256': '49df455a31fddd71b1d39c8acca80c69bbe93862522a066b5186d0f486e98aa5'}
_SELECTED_ANALYSIS_DESKTOP_OBSERVATION = {'path': 'D:/Multi-Agent-System/.scratch/r59c_integrated_release/DESKTOP_RELEASE_OBSERVATION_R59C.json', 'bytes': 3673, 'sha256': 'f1a0b856b56e2359fee9403f5098f9a1eaf672bf055548adb55a1bf8183fd6bb'}


def _run_selected_analysis_successor(application):
    """Publish one selected generation on the original serial Store thread."""
    import os

    requested = os.environ.pop('MAS_ORIGINAL_R59C_ANALYSIS_SUCCESSOR', None)
    if requested is None:
        return
    if requested != _SELECTED_ANALYSIS_SUCCESSOR['sha256']:
        raise ValueError('ANALYSIS_SUCCESSOR_EXACT_SELECTION_REQUIRED')

    import json
    from .owner_activity import _canonical, _decode, validate_business_handoff
    from normal_entry_pool_bridge_r1 import installed_lifecycle_ports, protected_admission_replay
    from unified_assessment_r1.model_acceptance import refresh_project_inputs

    def exact(reference):
        raw = Path(reference['path']).read_bytes()
        if len(raw) != reference['bytes'] or hashlib.sha256(raw).hexdigest() != reference['sha256']:
            raise ValueError('ANALYSIS_SUCCESSOR_EXACT_REFERENCE_CHANGED')
        return json.loads(raw)

    def need(condition, reason):
        if not condition:
            raise ValueError(reason)

    selected = exact(_SELECTED_ANALYSIS_SUCCESSOR)
    exact(_SELECTED_ANALYSIS_DESKTOP_OBSERVATION)
    ports = installed_lifecycle_ports()
    activity = application.activity
    owner = application.service.canonical_assessment
    owner.service._serial()
    history = application.constructor_history_input or {}
    need(type(application) is Application and application.profile == 'pipeline'
         and activity is not None and history.get('installed_runtime_history') is True
         and history.get('ordinary_restart') is True and not application.normal_stop_requested()
         and owner.entry is application.project.entry
         and selected['installation_id'] == ports['installation_record']['installation_id'],
         'ANALYSIS_SUCCESSOR_ORIGINAL_SERIAL_APPLICATION_REQUIRED')

    ledger = json.loads((ports['layout']['state_root'] / 'owner-lifecycle.json').read_bytes())
    previous, current = ledger['attempts'][-2:]
    need(previous['attempt_id'] == selected['closed_attempt_id'] and previous['closed_verified']
         and previous['store_snapshot'] == selected['closed_store_snapshot']
         and previous['close_evidence']['evidence_sha256'] == selected['closed_attempt_evidence_sha256'],
         'ANALYSIS_SUCCESSOR_ORIGINAL_PREDECESSOR_CLOSE_CHANGED')
    creator = current['creator_context']
    need(creator['creator'] == 'original_supervisor'
         and creator['operation_id'] == os.environ.get('MAS_ORIGINAL_STARTUP_OPERATION_ID')
         and creator['supervisor_session_id'] == os.environ.get('MAS_ORIGINAL_SUPERVISOR_SESSION_ID')
         and current['project_binding'] == selected['expected_handoff_binding'],
         'ANALYSIS_SUCCESSOR_ORIGINAL_SUPERVISOR_REQUIRED')

    checkpoint_ref = selected['released_closed_checkpoint_ref']
    checkpoint = exact(checkpoint_ref)
    before = exact(selected['release_observation']['pre_release_checkpoint_ref'])
    handoff, binding = checkpoint['business_handoff'], selected['expected_handoff_binding']
    before_handoff = before['business_handoff']
    validate_business_handoff(handoff, binding)
    validate_business_handoff(before_handoff, binding)
    command = selected['original_command']
    failed = [row for row in before_handoff['operations'] if row['operation'] == 'unified_assessment_analyze'
              and _decode(row['command']) == command and row['readback_outcome'] == selected['original_observation']]
    need(len(failed) == 1 and handoff == {**before_handoff,
             'operations': [row for row in before_handoff['operations'] if row != failed[0]]}
         and all(before[key] == checkpoint[key] for key in ('path', 'startup_operation_id', 'supervisor_session_id'))
         and hashlib.sha256(_canonical(handoff)).hexdigest() == checkpoint['business_handoff_sha256'],
         'ANALYSIS_SUCCESSOR_EXACT_ORIGINAL_RELEASE_TRANSITION_REQUIRED')

    helper = {'__name__': 'mas_qualified_analysis_successor'}
    exec(compile(b'"""Same-Store successor for one released, pre-dispatch failed Path B operation.\n\nOnly the separately selected Original Owner actor may call this. It supplies\nthe admitted Owner under its original lock and exact held close, release and\nhandoff evidence. This function exposes no HTTP route or standalone command.\n"""\nfrom material_pipeline_integration_r1.owner_activity import _decode, validate_business_handoff\nfrom mas_installed_product.backend.reviewed_material_store import (\n    ANALYSIS_GENERATION_SCHEMA, _publish_analysis_generation, canonical, digest, need,\n)\nfrom unified_assessment_r1.model_acceptance import (\n    _intent, analyze_command, model_operation_observation_proof, model_scientific_scope, read_model,\n)\n\n\ndef publish_failed_before_dispatch_successor(\n        owner, *, operation_id, command, observation, release_receipt, handoff,\n        expected_handoff_binding, checkpoint_sha256):\n    """Publish only a new request identity; dispatch remains explicitly separate.\n\n    All evidence arguments are verified and retained by the caller\'s custody.\n    The closed checkpoint follows the original release and is rechecked here.\n    """\n    need(command.get("path_id") == "Path_B" and\n         observation.get("schema_version") == "mas-canonical-model-analysis-operation-observation/1.0"\n         and model_operation_observation_proof(command, observation),\n         "ANALYSIS_SUCCESSOR_ORIGINAL_ZERO_DISPATCH_SETTLEMENT_REQUIRED")\n    need(release_receipt == {"status": "released", "request_id": command["request_id"]},\n         "ANALYSIS_SUCCESSOR_EXACT_RELEASE_REQUIRED")\n    validate_business_handoff(handoff, expected_handoff_binding)\n    def overlaps(row):\n        if row["disposition"] == "unknown":\n            return True\n        if row["operation"] != "unified_assessment_analyze":\n            return False\n        old = _decode(row["command"])\n        return (old.get("request_id") == command["request_id"]\n                or old.get("accepted_model_ref") == command["accepted_model_ref"])\n\n    need(not handoff["opaque_unknown_groups"] and not any(overlaps(row) for row in handoff["operations"]),\n         "ANALYSIS_SUCCESSOR_CLOSED_HANDOFF_UNSETTLED_OR_RETAINED")\n\n    owner._permission("analyze_assessment")\n    session = owner._session()\n    model_ref = command["accepted_model_ref"]\n    need(expected_handoff_binding["project_id"] == session["project_id"] and\n         all(expected_handoff_binding["scope"].get(k) == v for k, v in session.items())\n         and all(model_ref["scope"].get(k) == v for k, v in session.items()),\n         "ANALYSIS_SUCCESSOR_EXACT_CURRENT_PROJECT_SCOPE_REQUIRED")\n    project = owner.entry.project\n    store = expected_handoff_binding["original_store"]\n    need(project["project_id"] == session["project_id"] and project["scope"] == expected_handoff_binding["scope"]\n         and all(store[k] == project["store"][k] for k in ("device", "inode")),\n         "ANALYSIS_SUCCESSOR_EXACT_CURRENT_OWNER_REQUIRED")\n    namespace = owner.entry.namespace\n    with owner.entry.mutex:\n        owner.entry._same_original_store()\n        model = read_model(owner, model_ref)\n        scope = model_scientific_scope(model, owner.catalogue)\n        need(scope and scope["instance_ids"], "ANALYSIS_SUCCESSOR_EXACT_WHOLE_BUILDING_REQUIRED")\n        original_intent = _intent(command)\n        intent_ref = observation["intent_ref"]\n        selection = {"original_command": command, "original_observation": observation,\n                     "original_release": release_receipt, "closed_handoff_sha256": digest(handoff)}\n        value = {"schema_version": ANALYSIS_GENERATION_SCHEMA, "session": session,\n                 "maintenance_operation_id": operation_id, "accepted_model_ref": model_ref,\n                 "predecessor_generation_sha256": command.get("operation_generation_sha256"),\n                 "selection_sha256": digest(selection), "checkpoint_sha256": checkpoint_sha256}\n        successor = digest(value)\n\n        with namespace.owner._transaction():\n            head = (namespace.model_head(session, verified_model_ref=model_ref) or {}).get("value") or {}\n            need(head.get("accepted_model_ref") == model_ref and head.get("analysis_intent_ref") == intent_ref\n                 and head.get("component_inputs") == {} and digest(head) == observation["model_head_observation"]["value_sha256"],\n                 "ANALYSIS_SUCCESSOR_EXACT_EMPTY_MODEL_HEAD_REQUIRED")\n            need(namespace.preparation(intent_ref["preparation_id"], intent_ref["scope"], intent_ref["input_sha256"])\n                 == original_intent, "ANALYSIS_SUCCESSOR_EXACT_INTENT_REQUIRED")\n            state = namespace.resolve_start(intent_ref["preparation_id"], command["request_id"],\n                                            intent_ref["scope"], intent_ref["input_sha256"])\n            need(state["state"] == "FAILED" and state["sealed_result"] is None,\n                 "ANALYSIS_SUCCESSOR_ORIGINAL_FAILED_CLAIM_REQUIRED")\n            prior = namespace.current_analysis_generation(session)\n            need(prior in (value["predecessor_generation_sha256"], successor),\n                 "ANALYSIS_SUCCESSOR_GENERATION_PREDECESSOR_CHANGED")\n            current = analyze_command(owner, model_ref, "Path_B", scientific_scope=scope)\n            expected_fields = {k: v for k, v in command.items() if k not in {"request_id", "operation_generation_sha256"}}\n            need(all(current[k] == v for k, v in expected_fields.items())\n                 and (prior == successor or canonical(current) == canonical(command)),\n                 "ANALYSIS_SUCCESSOR_EXACT_FAILED_ACTION_REQUIRED")\n            need(_publish_analysis_generation(namespace, session, value) == successor,\n                 "ANALYSIS_SUCCESSOR_GENERATION_WRITEBACK_CHANGED")\n            next_action = analyze_command(owner, model_ref, "Path_B", scientific_scope=scope)\n            need(next_action["request_id"] != command["request_id"]\n                 and next_action["operation_generation_sha256"] == successor\n                 and all(next_action[k] == v for k, v in expected_fields.items()),\n                 "ANALYSIS_SUCCESSOR_NEW_ACTION_REQUIRED")\n        need(namespace.current_analysis_generation(session) == successor,\n             "ANALYSIS_SUCCESSOR_COMMITTED_READBACK_REQUIRED")\n        owner.entry._same_original_store()\n    return {"schema_version": "mas-original-analysis-successor-receipt/1.0",\n            "maintenance_operation_id": operation_id, "original_request_id": command["request_id"],\n            "operation_generation_sha256": successor, "successor_command": next_action,\n            "original_operation_replayed": False, "scientific_dispatches": 0, "same_store": True}\n\n', __file__ + ':analysis_successor', 'exec'), helper)
    with activity._lock:
        live = activity.business_handoff()
        validate_business_handoff(live, binding)
        need(not activity._commands and not activity._quiesced and activity._handoff_error is None
             and not live['opaque_unknown_groups'] and not any(row['disposition'] == 'unknown'
                 or row['operation'] == 'unified_assessment_analyze' for row in live['operations']),
             'ANALYSIS_SUCCESSOR_ORIGINAL_QUEUE_NOT_IDLE')
        # Keep business submission closed until the original supervisor stops this lifetime.
        activity._quiesced = True
        installed = owner.service.pipeline_authority._installed_runtime
        with protected_admission_replay(), installed.library_read_scope():
            refresh_project_inputs(owner)
            ports['source_check']()
            application.analysis_successor_maintenance = {
                'status': 'commit_unknown', 'maintenance_operation_id': selected['operation_id'],
                'selection_sha256': _SELECTED_ANALYSIS_SUCCESSOR['sha256']}
            receipt = helper['publish_failed_before_dispatch_successor'](owner,
                operation_id=selected['operation_id'], command=command, observation=selected['original_observation'],
                release_receipt={'status': 'released', 'request_id': command['request_id']}, handoff=handoff,
                expected_handoff_binding=binding, checkpoint_sha256=checkpoint_ref['sha256'])
            application.analysis_successor_maintenance = {
                **receipt, 'status': 'committed_read_back', 'selection_sha256': _SELECTED_ANALYSIS_SUCCESSOR['sha256']}
