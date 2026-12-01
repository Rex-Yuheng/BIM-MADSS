"""Current derived assessment fragments on the original serial Owner."""
from collections import deque
from collections.abc import Mapping
from copy import deepcopy
from hashlib import sha256
import json
import re

from .assessment_scheduler import component_display, split_display_header, split_aggregate_details, _display_metrics
from .canonical_env_evaluator import canonical
from .canonical_preparation import need

VERSION = 'mas-current-model-publication/1.4'
_FRAGMENT_REFS = b'mas-current-model-component-evidence-refs/1.0\n'
_LOCAL_EVIDENCE = {'source_evidence', 'source_refs', 'reference_area'}


def _local_evidence_refs(value, path, first, refs):
    """Keep one exact copy of each repeated evidence field in this component."""
    if type(value) is list:
        for index, item in enumerate(value):
            _local_evidence_refs(item, (*path, index), first, refs)
    elif type(value) is dict:
        for key, item in list(value.items()):
            location = (*path, key)
            if key not in _LOCAL_EVIDENCE:
                _local_evidence_refs(item, location, first, refs)
                continue
            exact = canonical(item)
            # Short values are cheaper to keep inline than to locate.
            if len(exact) <= 192:
                continue
            original = first.setdefault((key, exact), location)
            if original != location and len(canonical((location, original))) < len(exact):
                refs.append((location, original))
                del value[key]


def _maintenance_binding(component):
    """Only the currently bound physical ECO result owns this direct reference."""
    scope = (component.get('preparation_ref') or {}).get('scope')
    result_ref = (component.get('saved_domain_results') or {}).get('ECO')
    lifecycle_ref = (component.get('lifecycle_eco') or {}).get('result_ref')
    if (component.get('economic_result_reuse') is None
            and type(scope) is dict and scope.get('component_instance_id') == component['instance_id']
            and type(result_ref) is dict and set(result_ref) == {'result_id', 'result_sha256'}
            and lifecycle_ref == {**result_ref, 'json_pointer': '/facts/lifecycle_eco'}):
        return scope, result_ref
    return None


class _PackingRangeCoverage:
    """One publication's coverage from its own exact sealed Store readback."""

    def __init__(self, namespace, original):
        from mas_installed_product.backend.reviewed_material_store import ReviewedMaterialStore
        from .environment_reference_ranges import reference_coverage

        code = 'MODEL_PUBLICATION_DERIVED_RANGE_RESULT_REQUIRED'
        need(type(namespace) is ReviewedMaterialStore and set(original) == {'result','result_id','result_sha256'}, code)
        body = original['result']
        facts = body['facts']
        need(body['sealed'] is True and body['result_id'] == original['result_id']
             and body['scope'] == facts['scope'] and sha256(canonical(body)).hexdigest() == original['result_sha256'], code)
        self.namespace = namespace
        self.identity = (original['result_id'], original['result_sha256'])
        self.scope = deepcopy(facts['scope'])
        self.method = facts['schema_version']
        self.model_ref = deepcopy(facts['resolved_reference_inputs']['accepted_model_ref'])
        self.slots = tuple((row['slot_id'], reference_coverage(row)) for row in facts['slots'])


def _reference_slot_coverage(component, model_ref, index, session, read_result, saved, packing=None):
    from mas_installed_product.backend.reviewed_material_store import ArchivedOriginalRestoreRequired
    from .environment_reference_ranges import reference_coverage

    code = 'MODEL_PUBLICATION_DERIVED_RANGE_RESULT_REQUIRED'
    slot = component['slots'][index]
    display = slot.get('metrics', {}).get('ENV', {}).get('range') or {}
    ref = display.get('reference_result_ref')
    member = display.get('reference_members_ref')
    scope = (component.get('preparation_ref') or {}).get('scope')
    need(display.get('reference_bound_reuse') is None and type(ref) is dict
         and set(ref) == {'result_id', 'result_sha256'} and type(member) is dict
         and set(member) == {'result_id', 'result_sha256', 'json_pointer'}
         and all(member[key] == value for key,value in ref.items()), code)
    pointer = member['json_pointer']
    match = re.fullmatch(r'/facts/slots/(0|[1-9][0-9]{0,3})/members', pointer) if type(pointer) is str else None
    need(read_result is not None and match is not None and type(scope) is dict
         and scope.get('component_instance_id') == component['instance_id']
         and all(scope.get(key) == value for key,value in session.items())
         and scope.get('native_document_unique_id') == model_ref['scope']['native_document_unique_id'], code)
    identity = (ref['result_id'], ref['result_sha256'])
    ordinal = int(match[1])
    if (packing is not None and packing.identity == identity and packing.scope == scope
            and packing.method == display.get('reference_method') and packing.model_ref == model_ref
            and 0 <= ordinal < len(packing.slots) and packing.slots[ordinal][0] == slot['slot_id']):
        return display, packing.slots[ordinal][1]
    if identity not in saved:
        try:
            result = read_result(*identity, scope)
        except ArchivedOriginalRestoreRequired as error:
            raise ValueError(code) from error
        need(all(result[key] == value for key,value in ref.items()), code)
        body = result['result']
        facts = body['facts']
        need(body['scope'] == facts['scope'] == scope
             and facts['schema_version'] == display.get('reference_method')
             and facts['resolved_reference_inputs']['accepted_model_ref'] == model_ref, code)
        saved[identity] = facts
    facts = saved[identity]
    need(facts['scope'] == scope and facts['schema_version'] == display.get('reference_method')
         and 0 <= ordinal < len(facts['slots']) and facts['slots'][ordinal]['slot_id'] == slot['slot_id'], code)
    return display, reference_coverage(facts['slots'][ordinal])


def _packed_detail(exact, *, session=None, read_result=None, packing=None):
    document = json.loads(exact)
    component = document['component']
    aliases = []
    lifecycle = component.get('lifecycle_eco') or {}
    maintenance = bool(lifecycle.get('fixed_maintenance_base')) and _maintenance_binding(component) is not None
    if maintenance:
        del lifecycle['fixed_maintenance_base']
    bound_slots = []
    if read_result is not None:
        saved = {}
        for index, slot in enumerate(component.get('slots', [])):
            display = slot.get('metrics', {}).get('ENV', {}).get('range') or {}
            if type(display.get('reference_coverage')) is not dict or not display.get('reference_members_ref'):
                continue
            try:
                target, coverage = _reference_slot_coverage(component, document['accepted_model_ref'],
                                                            index, session, read_result, saved, packing)
            except (ValueError, KeyError, TypeError):
                continue
            if canonical(target['reference_coverage']) == canonical(coverage):
                del target['reference_coverage']
                bound_slots.append(index)
    _local_evidence_refs(component, (), {}, aliases)
    if not aliases and not maintenance and not bound_slots:
        return exact
    raw = _FRAGMENT_REFS + canonical({'detail': document, 'local_evidence_refs': aliases,
                                     'fixed_maintenance_from_bound_eco': maintenance,
                                     **({'bound_range_coverage_slots':bound_slots} if bound_slots else {})})
    return raw if len(raw) < len(exact) else exact


def _evidence_value(document, path):
    for part in path:
        document = document[part]
    return document


def _read_detail(raw, read_result, model_ref, session, instance_id):
    if not raw.startswith(_FRAGMENT_REFS):
        return raw
    document = json.loads(raw[len(_FRAGMENT_REFS):])
    packet = document['detail']
    component = packet['component']
    need(packet['accepted_model_ref'] == model_ref and packet['instance_id'] == component['instance_id'] == instance_id,
         'MODEL_PUBLICATION_DERIVED_INSTANCE_BINDING')
    for destination, original in document['local_evidence_refs']:
        need(bool(destination) and bool(original) and destination[-1] == original[-1]
             and destination[-1] in _LOCAL_EVIDENCE, 'MODEL_PUBLICATION_DERIVED_EVIDENCE_POINTER')
        target = _evidence_value(component, destination[:-1])
        need(type(target) is dict and destination[-1] not in target,
             'MODEL_PUBLICATION_DERIVED_EVIDENCE_POINTER')
        target[destination[-1]] = _evidence_value(component, original)
    if document['fixed_maintenance_from_bound_eco']:
        binding = _maintenance_binding(component)
        need(binding is not None and read_result is not None, 'MODEL_PUBLICATION_DERIVED_ECO_RESULT_REQUIRED')
        scope, ref = binding
        need(all(scope.get(key) == value for key, value in session.items()),
             'MODEL_PUBLICATION_DERIVED_ECO_RESULT_SCOPE')
        saved = read_result(ref['result_id'], ref['result_sha256'], scope)
        need(saved['result_id'] == ref['result_id'] and saved['result_sha256'] == ref['result_sha256']
             and saved['result']['facts'].get('domain') == 'ECO',
             'MODEL_PUBLICATION_DERIVED_ECO_RESULT_REQUIRED')
        lifecycle = component['lifecycle_eco']
        need('fixed_maintenance_base' not in lifecycle, 'MODEL_PUBLICATION_DERIVED_ECO_RESULT_REQUIRED')
        lifecycle['fixed_maintenance_base'] = saved['result']['facts']['lifecycle_eco']['primary_maintenance']
    bound_slots = document.get('bound_range_coverage_slots', [])
    need(type(bound_slots) is list and all(type(index) is int and 0 <= index < len(component['slots'])
         for index in bound_slots) and len(set(bound_slots)) == len(bound_slots),
         'MODEL_PUBLICATION_DERIVED_RANGE_RESULT_REQUIRED')
    saved_ranges = {}
    for index in bound_slots:
        display,coverage = _reference_slot_coverage(component,model_ref,index,session,read_result,saved_ranges)
        need('reference_coverage' not in display,'MODEL_PUBLICATION_DERIVED_RANGE_RESULT_REQUIRED')
        display['reference_coverage'] = coverage
    return canonical(packet)


def run_history_visibility(service, project_id):
    lifecycle = getattr(getattr(getattr(service, 'pipeline_authority', None),
                                '_installed_runtime', None), 'lifecycle', None)
    root = getattr(lifecycle, 'data_root', None)
    return display_history_for_project(root, project_id)


def display_history_for_project(root, project_id):
    if root is None or not project_id:
        return {}
    from project_clients import display_history
    return display_history(root / 'work', project_id)

def dependencies(owner, context_sha):
    authority = owner.service.pipeline_authority
    installed = getattr(authority, '_installed_runtime', None)
    record = installed.lifecycle.record if installed is not None else {}
    pool = getattr(owner.service, '_shared_evidence_pool', None)
    if pool is not None:
        reader = owner._provider()
        read_revision = getattr(reader, 'publication_pool_revision', None)
        pool_ref = list(read_revision()) if callable(read_revision) else None
    else:
        pool_ref = None
    from project_clients import assessment_history_revision, committed_clear_revision
    visibility = run_history_visibility(owner.service, owner._session()['project_id'])
    clear_revision = committed_clear_revision(owner.entry.namespace.owner._db) if installed is not None else None
    return {'version': VERSION, 'context_sha256': context_sha, 'pool_revision': pool_ref,
        'committed_clear_revision': clear_revision,
        'assessment_visibility_sha256': assessment_history_revision(visibility),
        'source_origin': record.get('source_origin'), 'installation_selection': record.get('selected_by_operation_id'),
        'policy_ref': deepcopy(getattr(authority, 'policy_ref', None))}


class SavedPublicationGeometry(Mapping):
    def __init__(self, lengths, read_part):
        self.lengths, self.read_part = lengths, read_part

    def __getitem__(self, pin):
        size = self.lengths[pin]
        raw = self.read_part('geometry', pin, pin)
        need(len(raw) == size, 'MODEL_PUBLICATION_DERIVED_GEOMETRY_SIZE_CHANGED')
        return raw

    def __iter__(self):
        return iter(self.lengths)

    def __len__(self):
        return len(self.lengths)

    def __contains__(self, pin):
        return pin in self.lengths


class SavedPublicationComponent:
    def __init__(self, compact, read_part, uid, pin):
        self.compact, self.read_part, self.uid, self.pin = compact, read_part, uid, pin

    def restore(self, read_result, ref, session):
        prefix, separator, stored = self.read_part('component', self.uid, self.pin).partition(b'\n')
        need(prefix == self.compact and separator, 'MODEL_PUBLICATION_DERIVED_FRAGMENT_FORMAT')
        return _read_detail(stored, read_result, ref, session, self.uid)


class HeldModelPublication:
    """Detached compact display and exact detail bytes for one accepted scope."""

    def __init__(self, manifest, fragments, geometry, version, aggregate_details=None, *,
                 previous=None, exact_details=None, read_result=None, read_part=None):
        need(manifest['schema_version'] == VERSION, 'MODEL_PUBLICATION_DERIVED_SCHEMA_CHANGED')
        need('assessment_current' in manifest, 'MODEL_PUBLICATION_DERIVED_ASSESSMENT_BINDING_REQUIRED')
        self.manifest = manifest
        deferred = geometry is None
        self.fragments = ({uid: SavedPublicationComponent(compact, read_part, uid, manifest['components'][uid])
                           for uid, compact in fragments.items()} if deferred else fragments)
        self.version = version
        self._raw = None
        self._display = None
        self._delta = {}
        self._previous_summary = None
        self.previous_version = None
        self.changed = ()
        self.changed_domains = {}
        self.summaries = {}
        header, legacy_details = split_aggregate_details(manifest['header'])
        self.aggregate_details = aggregate_details if aggregate_details is not None else legacy_details
        if deferred:
            self.details = {pin: (lambda uid=uid, pin=pin: read_part('aggregate', uid, pin))
                            for uid, pin in manifest.get('aggregate_details', {}).items()}
        else:
            self.details = {sha256(raw).hexdigest(): raw for raw in self.aggregate_details.values()}
        ref = manifest['descriptor']['accepted_model_ref']
        need(ref == header['accepted_model_ref'] == header['current_model']['ref']
             == manifest['reference_dependencies']['accepted_model_ref']
             and all(ref['scope'][key] == manifest['session'][key] for key in manifest['session']),
             'MODEL_PUBLICATION_DERIVED_SCOPE_CHANGED')
        need(len(manifest['instance_ids']) == len(fragments)
             and set(manifest['instance_ids']) == set(fragments), 'MODEL_PUBLICATION_DERIVED_INSTANCE_SET_CHANGED')
        need(type(manifest['workflow_outcome_pins']) is dict
             and manifest['workflow_outcome_pins'].keys() <= fragments.keys(),
             'MODEL_PUBLICATION_DERIVED_WORKFLOW_OUTCOME_SET_CHANGED')
        for uid in manifest['instance_ids']:
            fragment = self.fragments[uid]
            if previous is not None and previous.fragments.get(uid) is fragment:
                item = previous.summaries[uid]
                self.summaries[uid] = item
                pin = item['detail_ref']['sha256']
                self.details[pin] = previous.details[pin]
                continue
            if isinstance(fragment, SavedPublicationComponent):
                compact = fragment.compact
            else:
                compact, separator, stored = fragment.partition(b'\n')
                need(bool(separator), 'MODEL_PUBLICATION_DERIVED_FRAGMENT_FORMAT')
            item = json.loads(compact)
            detail = item['detail_ref']
            need(item['instance_id'] == detail['instance_id'] == uid
                 and item['model_binding']['accepted_model_ref'] == ref,
                 'MODEL_PUBLICATION_DERIVED_INSTANCE_BINDING')
            if isinstance(fragment, SavedPublicationComponent):
                def exact(fragment=fragment, detail=detail):
                    raw = fragment.restore(read_result, ref, manifest['session'])
                    need(len(raw) == detail['bytes'], 'MODEL_PUBLICATION_DERIVED_INSTANCE_BINDING')
                    return raw
            elif exact_details is not None and uid in exact_details:
                exact = exact_details[uid]
            else:
                exact = _read_detail(stored, read_result, ref, manifest['session'], uid)
                need(sha256(exact).hexdigest() == detail['sha256'], 'MODEL_PUBLICATION_DERIVED_DETAIL_HASH')
            if type(exact) is bytes:
                need(len(exact) == detail['bytes'], 'MODEL_PUBLICATION_DERIVED_INSTANCE_BINDING')
            # Older saved compact fragments still contain full reference evidence
            # inside metrics. Re-project only those fields, preserving exact
            # detail bytes and the original derived-fragment identity.
            item = {**item, 'metrics': _display_metrics(item),
                    'slots': [{**slot, 'metrics': _display_metrics(slot)} for slot in item.get('slots', [])]}
            self.summaries[uid] = item
            self.details[detail['sha256']] = exact
        self.role_index = self._restore_role_index(manifest['role_index'], ref)
        self.role_status = self._restore_role_status(header.get('role_publication_status'))
        if self.role_status is not None:
            header['role_publication_status'] = self.role_status
        self.display_header, _, _ = split_display_header({**header,
            **({'saved_role_publications': self.role_index} if self.role_index is not None else {})})
        self.display_header['publication_read']['publication_version'] = version
        expected_geometry = {row['geometry']['sha256']: row['geometry']['bytes'] for row in self.summaries.values()
                             if row.get('geometry', {}).get('status') == 'available'}
        if deferred:
            need(expected_geometry.keys() == manifest['geometries'].keys(),
                 'MODEL_PUBLICATION_DERIVED_GEOMETRY_SET_CHANGED')
            self.geometry = SavedPublicationGeometry(expected_geometry, read_part)
        else:
            need(expected_geometry == {key: len(raw) for key, raw in geometry.items()},
                 'MODEL_PUBLICATION_DERIVED_GEOMETRY_SET_CHANGED')
            self.geometry = geometry
        if (previous is not None and previous.manifest['descriptor']['accepted_model_ref'] == ref
                and previous.manifest['dependencies'] == manifest['dependencies']
                and previous.display_header.get('catalogue') == self.display_header.get('catalogue')
                and previous.summaries.keys() == self.summaries.keys()):
            self.previous_version = previous.version
            self._previous_summary = previous.display_header
            self.changed = tuple(uid for uid in self.summaries if self.fragments[uid] is not previous.fragments.get(uid))
            # Read-only notification hints. Original fragments and result references
            # remain authoritative; an empty list can mean a non-domain update.
            for uid in self.changed:
                prior = previous.summaries.get(uid, {})
                current = self.summaries[uid]
                self.changed_domains[uid] = [domain for domain in ('ENV', 'ECO', 'SOC')
                    if prior.get('metrics', {}).get(domain) != current.get('metrics', {}).get(domain)
                    or prior.get('saved_domain_results', {}).get(domain) != current.get('saved_domain_results', {}).get(domain)]

    def _role_preparation(self, uid):
        summary = self.summaries.get(uid)
        need(summary is not None and type(summary.get('preparation_ref')) is dict,
             'MODEL_PUBLICATION_DERIVED_ROLE_PREPARATION_REQUIRED')
        return summary['preparation_ref']

    def _restore_role_index(self, index, ref):
        if index is None:
            return None
        need(type(index) is list and all(type(row) in (str, dict) for row in index),
             'MODEL_PUBLICATION_DERIVED_ROLE_INDEX_REQUIRED')
        return [row if type(row) is dict else {'instance_id': row, 'accepted_model_ref': ref,
                'scientific_input_ref': self._role_preparation(row)} for row in index]

    def _restore_role_status(self, status):
        if status is None:
            return None
        result = []
        for row in status:
            if type(row) is list:
                need(len(row) == 1 and type(row[0]) is dict and 'scientific_input_ref' not in row[0],
                     'MODEL_PUBLICATION_DERIVED_ROLE_PREPARATION_REQUIRED')
                status_row = row[0]
                row = {**status_row, 'scientific_input_ref': self._role_preparation(status_row['instance_id'])}
            result.append(row)
        return result

    def display(self, since=None, *, compact=False):
        if since == self.version:
            return canonical({'schema_version': 'mas-assessment-view-delta/1.0',
                'from_publication_version': since, 'publication_version': self.version,
                'accepted_model_ref': self.manifest['descriptor']['accepted_model_ref'],
                'unchanged': True, 'read_starts_calculation': False, 'component_instances': [],
                'changed_component_ids': [], 'changed_domains': {}})
        if since is not None and since == self.previous_version:
            if compact in self._delta:
                return self._delta[compact]
            summary = {key: value for key, value in self.display_header.items() if key != 'catalogue'}
            update = {'schema_version': 'mas-assessment-view-delta/1.0',
                'from_publication_version': since, 'publication_version': self.version,
                'accepted_model_ref': self.manifest['descriptor']['accepted_model_ref'],
                'component_instances': [self.summaries[uid] for uid in self.changed],
                'changed_component_ids': list(self.changed), 'changed_domains': self.changed_domains,
                'read_starts_calculation': False}
            if compact:
                prior = self._previous_summary
                required = {'schema_version', 'accepted_model_ref', 'read_starts_calculation', 'publication_read'}
                summary = {key: value for key, value in summary.items()
                           if key in required or key not in prior or prior[key] != value}
                update['removed_summary_keys'] = sorted(prior.keys() - self.display_header.keys())
            raw = canonical({**update, 'summary': summary})
            self._delta[compact] = raw
            return raw
        if self._display is None:
            self._display = canonical({**self.display_header, 'component_instances': list(self.summaries.values())})
        return self._display

    def detail(self, pin):
        raw = self.details.get(pin)
        if callable(raw):
            raw = raw()
        if raw is not None:
            need(sha256(raw).hexdigest() == pin, 'MODEL_PUBLICATION_DERIVED_DETAIL_HASH')
        return raw

    def full(self):
        if self._raw is None:
            document = dict(self.manifest['header'])
            for key, kind in (('building', 'building'), ('groups', 'group')):
                rows = document.get(key, []) if kind == 'group' else [document.get(key)]
                restored = []
                for row in rows:
                    if row and row.get('detail_ref', {}).get('aggregate_kind') == kind:
                        row = json.loads(self.detail(row['detail_ref']['sha256']))['aggregate']
                    restored.append(row)
                document[key] = restored if kind == 'group' else restored[0]
            roles = {}
            outcomes = {}
            rows = []
            for uid, summary in self.summaries.items():
                packet = json.loads(self.detail(summary['detail_ref']['sha256']))
                rows.append(packet['component'])
                roles.update((role['instance_id'], role) for role in packet['saved_role_publications'])
                saved = packet['workflow_outcomes']
                expected = self.manifest['workflow_outcome_pins'].get(uid)
                need((sha256(canonical(saved)).hexdigest() if saved else None) == expected
                     and all(row['instance_id'] == uid and 'agent_run' in row for row in saved),
                     'MODEL_PUBLICATION_DERIVED_WORKFLOW_OUTCOME_HASH')
                if saved:
                    outcomes[uid] = deque(saved)
            analysis = document.get('model_analysis')
            if analysis and 'workflow_outcomes' in analysis:
                restored = []
                for row in analysis['workflow_outcomes']:
                    if row.get('agent_run_detail_separate') is True and 'agent_run' not in row:
                        uid = row['instance_id']
                        queue = outcomes.get(uid)
                        need(bool(queue), 'MODEL_PUBLICATION_DERIVED_WORKFLOW_OUTCOME_JOIN')
                        saved = queue.popleft()
                        locator = {key: value for key, value in saved.items() if key != 'agent_run'}
                        need({**locator, 'agent_run_detail_separate': True} == row,
                             'MODEL_PUBLICATION_DERIVED_WORKFLOW_OUTCOME_JOIN')
                        row = saved
                    restored.append(row)
                document['model_analysis'] = {**analysis, 'workflow_outcomes': restored}
            need(not any(outcomes.values()),
                 'MODEL_PUBLICATION_DERIVED_WORKFLOW_OUTCOME_JOIN')
            document['component_instances'] = rows
            if self.role_index is not None:
                for locator, index in zip(self.manifest['role_index'], self.role_index, strict=True):
                    if type(locator) is str:
                        role = roles.get(locator)
                        need(role is not None and all(role.get(key) == value for key, value in index.items()),
                             'MODEL_PUBLICATION_DERIVED_ROLE_INDEX_JOIN')
                document['saved_role_publications'] = [roles[row['instance_id']] for row in self.role_index]
            if self.role_status is not None:
                document['role_publication_status'] = self.role_status
            self._raw = canonical(document)
        return self._raw


def persist(owner, view, geometries, descriptor, native, reference, *, revision, dependency,
            previous, changed_instances, expected_version, replace, _packing_ranges=None):
    """Save only changed component/detail rows and the owning ancestor."""
    compact, roles, outcomes = split_display_header(view)
    header = {key: value for key, value in view.items() if key not in ('component_instances', 'saved_role_publications')}
    ordered = [row['instance_id'] for row in view['component_instances']]
    ordered_set = set(ordered)
    if outcomes:
        analysis = compact['model_analysis']
        # A workflow without a visible component has no detail to own it.
        rows = [small if original['instance_id'] in ordered_set else original
                for original, small in zip(view['model_analysis']['workflow_outcomes'],
                                           analysis['workflow_outcomes'], strict=True)]
        header['model_analysis'] = {**analysis, 'workflow_outcomes': rows}
    header, aggregate_details = split_aggregate_details(header)
    aggregate_details = {key: aggregate_details[row['detail_ref']['sha256']]
        for key, row in ([('building', header['building'])] if header.get('building') else [])
        + [('group:' + row['group_id'], row) for row in header.get('groups', [])]}
    source = previous.fragments if previous is not None and not replace else {}
    prior_pins = previous.manifest['components'] if source else {}
    outcome_pins = {uid: sha256(canonical(rows)).hexdigest()
                    for uid, rows in outcomes.items() if uid in ordered_set}
    if source:
        prior_outcomes = previous.manifest['workflow_outcome_pins']
        changed_instances = changed_instances | {uid for uid in prior_outcomes.keys() | outcome_pins.keys()
            if prior_outcomes.get(uid) != outcome_pins.get(uid)}
        prior_roles = {row['instance_id']: row for row in previous.role_index or ()}
        current_roles = {row['instance_id']: row for row in compact.get('saved_role_publications', ())}
        changed_instances |= {uid for uid in prior_roles.keys() | current_roles.keys()
                              if prior_roles.get(uid) != current_roles.get(uid)}
    fragments, pins, updates, exact_details = {}, {}, {}, {}
    session = owner._session()
    namespace = owner.entry.namespace
    read_result = getattr(namespace, 'read_result', None)
    packing_ranges = _packing_ranges if _packing_ranges is not None else {}
    for row in view['component_instances']:
        uid = row['instance_id']
        if uid in source and uid not in changed_instances:
            fragments[uid], pins[uid] = source[uid], prior_pins[uid]
            continue
        summary, exact = component_display(row, view['accepted_model_ref'], roles[uid], outcomes[uid])
        packing = packing_ranges.get(uid)
        if type(packing) is not _PackingRangeCoverage or packing.namespace is not namespace:
            packing = None
        fragment = canonical(summary) + b'\n' + _packed_detail(exact,session=session,read_result=read_result,packing=packing)
        exact_details[uid] = exact
        fragments[uid], pins[uid] = fragment, sha256(fragment).hexdigest()
        if replace or pins[uid] != prior_pins.get(uid):
            updates[uid] = fragment
        else:
            fragments[uid] = source[uid]
    geometry_pins = {key: key for key in geometries}
    geometry_updates = {key: raw for key, raw in geometries.items() if replace or key not in previous.geometry}
    # Only use a locator when the exact stored component already carries the
    # same preparation. In particular a reused fragment must not acquire a new ref.
    preparations = {row['instance_id']: row.get('preparation_ref') for row in view['component_instances']}
    if source:
        preparations.update((uid, previous.summaries[uid].get('preparation_ref'))
                            for uid in ordered if fragments[uid] is source.get(uid))
    index = compact.get('saved_role_publications')
    if index is not None:
        index = [row['instance_id'] if set(row) == {'instance_id', 'accepted_model_ref', 'scientific_input_ref'}
                 and row['accepted_model_ref'] == descriptor['accepted_model_ref']
                 and type(row['scientific_input_ref']) is dict
                 and row['scientific_input_ref'] == preparations.get(row['instance_id']) else row for row in index]
    if 'role_publication_status' in header:
        header['role_publication_status'] = [
            [{key: value for key, value in row.items() if key != 'scientific_input_ref'}]
            if type(row.get('scientific_input_ref')) is dict
            and row['scientific_input_ref'] == preparations.get(row['instance_id']) else row
            for row in header['role_publication_status']]
    manifest = {'schema_version': VERSION, 'session': session, 'revision': revision, 'dependencies': dependency,
        'descriptor': descriptor, 'native_binding': native, 'reference_dependencies': reference,
        'assessment_current': owner.current, 'header': header,
        'instance_ids': ordered, 'components': pins, 'geometries': geometry_pins,
        'workflow_outcome_pins': outcome_pins,
        'aggregate_details': {key: sha256(raw).hexdigest() for key, raw in aggregate_details.items()},
        'role_index': index}
    runtime = getattr(owner.service.pipeline_authority, '_installed_runtime', None)
    summary_options = {}
    if runtime is not None and getattr(runtime.lifecycle, 'sqlite_state', False):
        prior_summaries = previous.manifest.get('component_summaries', {}) if source else {}
        current_summaries = {}
        summary_updates = {}
        for uid, fragment in fragments.items():
            if uid in prior_summaries and uid not in updates:
                current_summaries[uid] = prior_summaries[uid]
                continue
            compact = (fragment.compact if isinstance(fragment, SavedPublicationComponent)
                       else fragment.partition(b'\n')[0])
            current_summaries[uid] = sha256(compact).hexdigest()
            summary_updates[uid] = compact
        manifest['component_summaries'] = current_summaries
        summary_options['component_summaries'] = summary_updates
    prior_aggregates = previous.manifest.get('aggregate_details', {}) if previous is not None and not replace else {}
    version = namespace.save_model_publication(session, manifest, components=updates,
        geometries=geometry_updates, aggregate_details={key: raw for key, raw in aggregate_details.items()
            if manifest['aggregate_details'][key] != prior_aggregates.get(key)},
        expected_version=expected_version, replace=replace, **summary_options)
    return HeldModelPublication(manifest, fragments, geometries, version, aggregate_details,
        previous=previous if not replace else None, exact_details=exact_details), updates.keys()
