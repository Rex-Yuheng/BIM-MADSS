"""Parameterized original project on the existing serial Owner/server family.

No legacy project, model, multiwall, Agent or frozen-result policy is created.
The qualified runtime admission and actual original Store remain authoritative.
"""
import copy
from functools import partial
import hashlib
import os
from pathlib import Path
import re
import threading
from urllib.parse import urlsplit

from .admission import MaterialPipelineAdmission, need
from .journal import canonical


def _retired_business_handoff(lifecycle, data_root, binding, previous, *, core):
    """Read the optional disposition from the exact selected successor build."""
    from standalone_r1.store_continuity import exact_bytes
    continuity = getattr(lifecycle, 'store_continuity', None)
    if continuity is None or 'archive_manifest_ref' not in continuity:
        return previous
    build = core.document(exact_bytes(data_root, continuity['build_ref']))
    proof = build['verification'].get('business_handoff_retirement')
    if proof is None:
        return previous
    need(type(proof) is dict and set(proof) == {'schema_version','binding','checkpoint_ref','checkpoint_business_sha256',
         'original_abandonment_selection_sha256','spent','failed_before_handoff','business_completion_inferred'}
         and proof['schema_version'] == 'mas-r57-original-business-handoff-cut-proof/1.0'
         and proof['business_completion_inferred'] is False and proof['checkpoint_ref'] in continuity['checkpoint_refs'],
         'ORIGINAL_BUSINESS_HANDOFF_RETIREMENT_PROOF_CHANGED')
    if proof['binding'] != binding:
        return previous
    if previous is None:
        return None, tuple(proof['spent'])
    from .owner_activity import _decode
    spent = {(item['operation'],item['command_sha256']):item for item in proof['spent']}
    retired_attempts = {item['attempt_id']:item for item in proof['failed_before_handoff']}
    need(len(spent) == len(proof['spent']) and len(retired_attempts) == len(proof['failed_before_handoff']),
         'ORIGINAL_BUSINESS_HANDOFF_RETIREMENT_PROOF_CHANGED')
    operations, opaque = [], []
    for row in previous['operations']:
        pin = spent.get((row['operation'],row['command_sha256']))
        if pin is None:
            operations.append(row)
            continue
        command = row['command']
        need(command['type'] == 'dict' and _decode(command['value']['request_id']) == pin['request_id']
             and row['origin'] == pin['origin'] and row['disposition'] == 'unknown'
             and pin['disposition'] == 'user_abandoned_historical_unknown',
             'ORIGINAL_BUSINESS_HANDOFF_RETIREMENT_COMMAND_CHANGED')
    for group in previous['opaque_unknown_groups']:
        pin = retired_attempts.get(group.get('source_attempt_id'))
        if pin is None:
            opaque.append(group)
            continue
        need(hashlib.sha256(canonical(group)).hexdigest() == pin['opaque_group_sha256']
             and pin['disposition'] == 'failed_before_business_handoff',
             'ORIGINAL_BUSINESS_HANDOFF_RETIREMENT_ATTEMPT_CHANGED')
    return {**previous,'operations':operations,'opaque_unknown_groups':opaque}, tuple(proof['spent'])


def installed_constructor_history(lifecycle, lifecycle_ports):
    """Use the original supervisor's actual attempt and existing checkpoint."""
    from owner_lifecycle import file_pin
    import standalone_core as core
    root = lifecycle_ports["layout"]["state_root"]
    _pin, raw = file_pin(root / "owner-lifecycle.json")
    ledger = core.document(raw)
    startup, session = os.environ.get("MAS_ORIGINAL_STARTUP_OPERATION_ID"), os.environ.get("MAS_ORIGINAL_SUPERVISOR_SESSION_ID")
    need(all(type(value) is str and re.fullmatch("[a-f0-9]{32}", value) for value in (startup, session))
         and ledger.get("installation_id") == lifecycle.record["installation_id"]
         and ledger.get("baseline_total") == 0 and ledger.get("attempts"), "INSTALLED_ORIGINAL_SUPERVISOR_ATTEMPT_REQUIRED")
    attempt = ledger["attempts"][-1]
    need(attempt.get("creator_context", {}).get("operation_id") == startup and
         attempt["creator_context"].get("supervisor_session_id") == session,
         "INSTALLED_ORIGINAL_SUPERVISOR_ATTEMPT_IDENTITY_CHANGED")
    project = lifecycle.original_project_scope
    original_store = {"relative_path": lifecycle.database_path.relative_to(lifecycle_ports["layout"]["data_root"]).as_posix(),
        "project_id": project["project_id"], "scope": copy.deepcopy(project["scope"]),
        "device": project["store"]["device"], "inode": project["store"]["inode"]}
    if getattr(lifecycle, 'store_continuity', None) is not None:
        from standalone_r1.store_continuity import business_store
        original_store = business_store({'original_store': original_store, '_store_continuity': lifecycle.store_continuity})
    binding = {"project_id": project["project_id"], "scope": copy.deepcopy(project["scope"]), "original_store": original_store}
    history = ledger['attempts'][:-1]
    sqlite_state = lifecycle.sqlite_state
    if sqlite_state:
        previous, spent = None, ()
    else:
        previous = _retained_installed_handoff(history, root, binding,
            core=core, file_pin=file_pin, installation_id=ledger['installation_id'])
        retirement = _retired_business_handoff(lifecycle, lifecycle_ports['layout']['data_root'],
                                                binding, previous, core=core)
        previous, spent = retirement if type(retirement) is tuple else (retirement, ())
    quality = {"schema_version": "mas-installed-runtime-constructor-history/1.0",
        "counter_scope": "runtime_owner_store_constructors_for_this_installation",
        "known_observed_constructor_total": attempt["prior_observed"],
        "unknown_constructor_attempt_ids": [row["attempt_id"] for row in history if row.get("actual_constructor_calls") is None]}
    unavailable = [row["attempt_id"] for row in history
        if row.get("closed_verified") is True and row.get("close_evidence") is None]
    if unavailable:
        quality["historical_close_evidence_unavailable_attempt_ids"] = unavailable
    return {"installed_runtime_history": True, "ordinary_restart": True, "quality": quality,
        "stdout_diagnostics_only": attempt.get('stdout_diagnostics_only') is True,
        "sqlite_business_state": sqlite_state,
        "previous_startup_operation_ids": [row['creator_context']['operation_id'] for row in history
            if row.get('creator_context', {}).get('operation_id')],
        "business_handoff_binding": binding, "business_handoff": previous, "spent_business_handoff": spent,
        "business_checkpoint": {"schema_version": "mas-original-owner-business-checkpoint/1.0",
            "path": str(root / ("business-handoff.current." + startup + ".json")),
            "startup_operation_id": startup, "supervisor_session_id": session}}, None


class InitializedProjectFacade:
    """Transport base over the one genuine opened project; no scientific core."""
    def __init__(self, *, existing_original_entry, normal_loader, admission):
        need(type(admission) is MaterialPipelineAdmission, "INSTALLED_GENUINE_PIPELINE_ADMISSION_REQUIRED")
        existing_original_entry._same_original_store()
        admission.replay()
        self._entry, self._loader, self.authority = existing_original_entry, normal_loader, admission
        self._thread = threading.get_ident()
        self.observations = {"profile": "installed_original_project", "original_entry_bound": True,
            "legacy_project_or_model_policy_created": False}

    def _serial(self):
        need(threading.current_thread() is threading.main_thread() and threading.get_ident() == self._thread,
             "INSTALLED_ORIGINAL_OWNER_MAIN_THREAD_REQUIRED")
        self._entry._same_original_store()
        self.authority.replay()

    def read_collection(self):
        self._serial()
        return {"schema_version": "mas-initialized-project-collection/1.0", "status": "available",
            "project_id": self._entry.project["project_id"],
            "project_scope": copy.deepcopy(self._entry.project["scope"]), "walls": [],
            "assessment_scope": None, "assessment_scope_status": "NO_ACCEPTED_BIM_SNAPSHOT",
            "effects": {"read_only": True, "request_triggers_owner_read": False}}

    def handle(self, operation, payload):
        self._serial()
        return 503, canonical({"status": "unavailable", "reason": "LEGACY_OPERATION_NOT_SELECTED_FOR_INSTALLED_PROJECT",
            "operation": operation, "no_operation": True, "retry_authorized": False})


def compose_after_initialized_owner(*, original):
    """Borrow this opened project and its genuine ordinary-runtime admission."""
    need(type(original) is InitializedProjectFacade, "INSTALLED_GENUINE_PROJECT_FACADE_REQUIRED")
    original._serial()
    from material_pipeline_r1.resources import SharedResourceBroker
    from .service import MaterialPipelineOwnerService
    broker = SharedResourceBroker()
    try:
        service = MaterialPipelineOwnerService(original=original, authority=original.authority,
            journals_by_input={}, shared_broker=broker)
        return service
    except BaseException as primary:
        try:
            broker.close()
        except BaseException as secondary:
            raise BaseExceptionGroup("INSTALLED_PIPELINE_CONSTRUCTION_AND_BROKER_CLOSE_FAILED", [primary, secondary])
        raise


def configure_dependencies(dependencies, *, profile):
    need(profile == "pipeline", "INSTALLATION_1_2_ORDINARY_PIPELINE_PROFILE_REQUIRED")
    from normal_entry_pool_bridge_r1 import bind_installed_project_runtime, installed_ordinary_runtime_ports, installed_lifecycle_ports
    from .initialized_project import InitializedProjectReports
    from .grain_io_guard_r1 import install_installed_project_guard
    from .transport import MaterialPipelineHttpServer, drain_one_on_owner
    from path_b_start_freeze_r1.http_persistence_r1 import PersistenceFreezeHttpServer
    from unified_assessment_r1.context.context_transport import transport_factory

    lifecycle = bind_installed_project_runtime()
    ordinary = installed_ordinary_runtime_ports()

    def select_admission():
        return MaterialPipelineAdmission.from_installed_runtime(lifecycle_admission=lifecycle, **ordinary)

    class InstalledTransport(MaterialPipelineHttpServer):
        def collection_snapshot(self):
            with self._lock:
                return 200, self._collection

        def publish_collection(self, raw):
            import json
            value = json.loads(raw)
            need(value.get("schema_version") == "mas-initialized-project-collection/1.0" and
                 value.get("walls") == [], "INSTALLED_INITIAL_PROJECT_COLLECTION_REQUIRED")
            with self._lock:
                self._collection, self._wall_cache, self._default_wall = raw, {}, None

        def respond(self, handler):
            path = urlsplit(handler.path).path
            if path in ("/canonical-material-bindings/read", "/assessment/capture", "/assessment/analyze",
                        "/assessment/building-facades/capture", "/assessment/building-facades/publish-saved", "/assessment/scenario",
                        "/assessment/host-binding", "/assessment/report", "/assessment/report/read", "/assessment.json", "/assessment/display.json", "/current-design/collection.json",
                        "/material-pipeline", "/material-pipeline/library", "/optimization-runs") or path.startswith(
                        ("/assessment/geometry/", "/assessment/details/", "/material-pipeline/data-packages", "/optimization-runs/")):
                return super().respond(handler)
            return handler.reply(404, canonical({"status": "unavailable", "reason": "OPERATION_NOT_SELECTED_FOR_INSTALLED_PROJECT",
                "no_operation": True}))

    class InstalledPersistenceTransport(PersistenceFreezeHttpServer):
        def respond_extension(self, handler):
            # Keep the original listener/close protocol, without historical writes.
            handler.reply(503, canonical({"status": "unavailable", "reason": "LEGACY_PERSISTENCE_ROUTE_NOT_SELECTED",
                "no_operation": True}))
            return True

    def build_service(options, admissions, reasons, resources):
        return InitializedProjectFacade(**options)

    def compose_service(*, original):
        service = compose_after_initialized_owner(original=original)
        dependencies.profile = {**dependencies.profile, "shared_evidence_pool": original.authority.installed_pool_profile}
        return service

    dependencies.project = partial(InitializedProjectReports, runtime_admission=lifecycle)
    dependencies.admissions = [("current", select_admission, True, False)]
    dependencies.constructor_history_provider = lambda: installed_constructor_history(lifecycle, installed_lifecycle_ports())
    dependencies.freeze_entry = None

    def install_guard(*, admission, **kwargs):
        lifecycle.prepare_original_writer_open()
        return install_installed_project_guard(admission=lifecycle, **kwargs)

    dependencies.guard = install_guard
    dependencies.transport = transport_factory(InstalledTransport)
    dependencies.persistence_transport = InstalledPersistenceTransport
    dependencies.drain = drain_one_on_owner
    dependencies.pipeline_service = compose_service
    dependencies.build_domain_service = build_service
    dependencies.restore_pipeline_publications_after_binding = lambda service: service.restore_saved_publications()
    return dependencies


def _retained_installed_handoff(attempts, root, binding, *, core, file_pin, installation_id):
    """Keep exact pending envelopes across a proven pre-hydration startup failure."""
    from owner_lifecycle import closed_attempt_evidence
    from .owner_activity import (validate_business_handoff, _decode, _settled_capture_release_candidate,
                                 _released_capture_evidence, RELEASED_CAPTURE)
    positions = {row['attempt_id']: index for index, row in enumerate(attempts)}
    marker_schema = 'mas-installed-retained-handoff-lineage/1.0'
    missing_failed_start_proof = {'status': 'unavailable',
        'reason': 'RETAINED_LINEAGE_FAILED_START_COMPACT_EVIDENCE_REQUIRED'}

    def checkpoint(attempt):
        creator = attempt.get('creator_context') or {}
        prior = creator.get('operation_id')
        path = root / ('business-handoff.current.' + prior + '.json') if prior is not None else None
        if path is None or not path.exists():return None, None
        pin, raw = file_pin(path);saved = core.document(raw);value = saved['business_handoff']
        need(saved.get('schema_version') == 'mas-original-owner-business-checkpoint/1.0'
            and Path(saved.get('path', '')) == path and saved.get('startup_operation_id') == prior
            and saved.get('supervisor_session_id') == creator.get('supervisor_session_id')
            and value.get('binding') == binding
            and saved.get('business_handoff_sha256') == hashlib.sha256(canonical(value)).hexdigest(),
            'ORIGINAL_BUSINESS_CHECKPOINT_BINDING_OR_HASH_CHANGED')
        validate_business_handoff(value, binding)
        return pin, value

    def unavailable(attempt):
        return {'schema_version': 'mas-original-owner-business-handoff/1.0', 'binding': binding,
            'publisher': {'owner_pid': None, 'transport_instance_id': None, 'identity_status': 'unavailable'},
            'operations': [], 'opaque_unknown_groups': [{'binding': binding, 'unknown_writes': None,
                'unresolved_operations': None, 'request_ids': None, 'disposition': 'unknown',
                'source_attempt_id': attempt['attempt_id'], 'reason': 'ORIGINAL_BUSINESS_CHECKPOINT_UNAVAILABLE'}],
            'read_replay_authorized': False, 'business_completion_inferred': False}

    def failed_before_handoff(attempt):
        if attempt.get('closed_verified') is not True:return False, None
        proof = attempt.get('close_evidence')
        if proof is None:return None, None
        proof = closed_attempt_evidence(attempt, installation_id=installation_id)
        if proof['schema_version'] == 'mas-owner-close-evidence/1.0':return None, None
        if attempt.get('stdout_diagnostics_only') is True:
            reference = {'failed_start_close_evidence_ref': {
                'attempt_id': attempt['attempt_id'], 'evidence_sha256': proof['evidence_sha256']}}
        else:
            pin = attempt.get('stdout_pin')
            need(type(pin) is dict and pin.get('path') == attempt.get('stdout_path'),
                 'RETAINED_LINEAGE_FAILED_START_STDOUT_PIN_REQUIRED')
            reference = {'failed_start_stdout_ref': pin}
        return proof['failed_before_handoff'], reference

    def retain_capture_receipts(value, ancestor, ancestor_pin):
        keys = {(canonical(row['origin']), row['operation'], row['command_sha256'])
                for row in value['operations']}
        retained = []
        for row in ancestor['operations']:
            released = _released_capture_evidence(row)
            if released is not None:
                if row['scope'].get('project_id') != binding['project_id']:continue
                original_key=(canonical(row['origin']),'unified_assessment_capture',released['original_envelope_sha256'])
                key=(original_key[0],RELEASED_CAPTURE,row['command_sha256'])
                if key not in keys:
                    value['operations'].append(copy.deepcopy(row));keys.add(key)
                if original_key in keys:
                    value['operations']=[item for item in value['operations'] if
                        (canonical(item['origin']),item['operation'],item['command_sha256']) != original_key]
                    keys.remove(original_key)
                retained.append({'origin':copy.deepcopy(row['origin']),'operation':RELEASED_CAPTURE,
                                 'command_sha256':released['original_envelope_sha256'],'request_id':released['request_id'],
                                 'original_response_sha256':row['readback_outcome']['original_response_sha256']})
                continue
            if not _settled_capture_release_candidate(row):continue
            command = _decode(row['command']);response = _decode(row['outcome']['response'])
            if command['assessment_scope'].get('project_id') != binding['project_id']:continue
            retained.append({'origin': copy.deepcopy(row['origin']), 'operation': row['operation'],
                'command_sha256': row['command_sha256'], 'request_id': command['request_id'],
                'original_response_sha256': hashlib.sha256(response[1]).hexdigest()})
            key = (canonical(row['origin']), row['operation'], row['command_sha256'])
            if any(item['operation']==RELEASED_CAPTURE and canonical(item['origin'])==key[0]
                   and _released_capture_evidence(item)['original_envelope_sha256']==key[2] for item in value['operations']):
                continue
            if key not in keys:
                value['operations'].append(copy.deepcopy(row));keys.add(key)
        if value['publisher'].get('identity_status') == 'unavailable' and value['operations']:
            value['publisher'] = copy.deepcopy(ancestor['publisher'])
        return {'schema_version': 'mas-installed-settled-capture-retention/1.0', 'applied': True,
            'ancestor_checkpoint_ref': copy.deepcopy(ancestor_pin), 'retained_keys': retained}

    def upgrade_capture_retention(value, marker, group, index):
        retained = marker.get('settled_capture_retention')
        if retained is not None:
            need(type(retained) is dict and retained.get('schema_version') ==
                'mas-installed-settled-capture-retention/1.0' and retained.get('applied') is True
                and retained.get('ancestor_checkpoint_ref') == marker.get('ancestor_checkpoint_ref')
                and type(retained.get('retained_keys')) is list,
                'SETTLED_CAPTURE_RETENTION_OBSERVATION_CHANGED')
            return  # A later authoritative removal is final, including a lost release response.
        reference = marker.get('ancestor_checkpoint_ref')
        if reference is None:return
        need(type(reference) is dict, 'SETTLED_CAPTURE_ANCESTOR_REF_REQUIRED')
        failed_index = positions.get(group.get('source_attempt_id'))
        if failed_index is None or failed_index > index:return
        failed = attempts[failed_index]
        if failed.get('project_binding') != binding:return
        failed_before, failure_reference = failed_before_handoff(failed)
        if failed_before is None:
            marker['historical_recovery'] = dict(missing_failed_start_proof)
            return
        marker.pop('historical_recovery', None)
        marker_reference = {key: marker[key] for key in ('failed_start_stdout_ref', 'failed_start_close_evidence_ref')
                            if key in marker}
        need(failed_before and failure_reference == marker_reference, 'SETTLED_CAPTURE_LINEAGE_FAILED_START_CHANGED')
        candidates = []
        for ordinal, attempt in enumerate(attempts[:failed_index]):
            creator = attempt.get('creator_context') or {}
            prior = creator.get('operation_id')
            expected = root / ('business-handoff.current.' + prior + '.json') if prior else None
            if expected is not None and expected == Path(reference.get('path', '')):
                candidates.append(attempt)
        need(len(candidates) == 1 and candidates[0].get('project_binding') == binding
            and candidates[0].get('closed_verified') is True,
            'SETTLED_CAPTURE_EXACT_CLOSED_ANCESTOR_REQUIRED')
        ancestor_pin, ancestor = checkpoint(candidates[0])
        need(ancestor_pin == reference and ancestor is not None, 'SETTLED_CAPTURE_ANCESTOR_PIN_CHANGED')
        marker['settled_capture_retention'] = retain_capture_receipts(value, ancestor, ancestor_pin)

    def select(limit):
        for index in range(limit - 1, -1, -1):
            attempt = attempts[index]
            if attempt.get('project_binding') != binding:continue
            selected_pin, value = checkpoint(attempt)
            if value is None:
                if attempt.get('actual_constructor_calls') == 0:continue
                value = unavailable(attempt)
            for group in value['opaque_unknown_groups'][:]:
                if (group.get('reason') != 'ORIGINAL_BUSINESS_CHECKPOINT_UNAVAILABLE'
                        or group.get('binding') != binding or group.get('disposition') != 'unknown'
                        or group.get('unknown_writes') is not None or group.get('unresolved_operations') is not None
                        or group.get('request_ids') is not None):continue
                marker = group.get('retained_lineage')
                if marker is not None:
                    original = {key: item for key, item in group.items() if key != 'retained_lineage'}
                    need(type(marker) is dict and marker.get('schema_version') == marker_schema
                        and marker.get('applied') is True
                        and marker.get('source_attempt_id') == group.get('source_attempt_id')
                        and marker.get('original_opaque_group') == original
                        and marker.get('original_opaque_group_sha256') == hashlib.sha256(canonical(original)).hexdigest(),
                        'RETAINED_LINEAGE_OBSERVATION_CHANGED')
                    upgrade_capture_retention(value, marker, group, index)
                    continue  # The current checkpoint is authoritative after any later release.
                failed_index = positions.get(group.get('source_attempt_id'))
                if failed_index is None or failed_index > index:continue
                failed_attempt = attempts[failed_index]
                if failed_attempt.get('project_binding') != binding:continue
                missing_pin, missing_value = checkpoint(failed_attempt)
                if missing_value is not None:continue
                failed_before, failure_reference = failed_before_handoff(failed_attempt)
                if failed_before is None:
                    group['historical_recovery'] = dict(missing_failed_start_proof)
                    continue
                group.pop('historical_recovery', None)
                if not failed_before:continue
                ancestor, ancestor_pin = select(failed_index)
                if ancestor is None:continue
                # Existing current envelopes remain authoritative. Only absent
                # UNKNOWN envelopes from this proven lineage are retained.
                keys = {(canonical(row['origin']), row['operation'], row['command_sha256'])
                        for row in value['operations']}
                released_keys = {(canonical(row['origin']),'unified_assessment_capture',identity['original_envelope_sha256'])
                                 for row in value['operations'] if (identity:=_released_capture_evidence(row)) is not None}
                for row in ancestor['operations']:
                    key = (canonical(row['origin']), row['operation'], row['command_sha256'])
                    if row['disposition'] == 'unknown' and key not in keys and key not in released_keys:
                        value['operations'].append(copy.deepcopy(row));keys.add(key)
                for inherited in ancestor['opaque_unknown_groups']:
                    if inherited not in value['opaque_unknown_groups']:
                        value['opaque_unknown_groups'].append(copy.deepcopy(inherited))
                if value['publisher'].get('identity_status') == 'unavailable' and value['operations']:
                    value['publisher'] = copy.deepcopy(ancestor['publisher'])
                original = copy.deepcopy(group)
                group['retained_lineage'] = {'schema_version': marker_schema, 'applied': True,
                    'source_attempt_id': failed_attempt['attempt_id'],
                    'original_opaque_group': original,
                    'original_opaque_group_sha256': hashlib.sha256(canonical(original)).hexdigest(),
                    'opaque_checkpoint_ref': selected_pin, **failure_reference,
                    'ancestor_checkpoint_ref': ancestor_pin}
                group['retained_lineage']['settled_capture_retention'] = retain_capture_receipts(value, ancestor, ancestor_pin)
            # This document and any contributing checkpoint were verified on read.
            # The lineage above only merges already-verified envelopes.
            return value, selected_pin
        return None, None

    return select(len(attempts))[0]
