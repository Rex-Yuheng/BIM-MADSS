"""Reviewed result namespace on the existing owner connection/lock only.

No SQLite connection, filesystem root, worker, deletion, or second Store owner.
Exact predecessor is supplied explicitly; idempotent Start never grants a rerun.
"""
from ..core.area_fixed_spec import canonical, digest, need
from .assessment_receipt_chain import decode, sha
from contextlib import contextmanager, nullcontext
from copy import deepcopy
from json import loads
from threading import get_ident

TABLES = ("reviewed_material_preparations", "reviewed_material_jobs", "reviewed_material_operations")
_ARCHIVE_REVIEWED_SCOPE = 'mas-original-archive-reviewed-v1'
_ARCHIVE_ALIAS_KIND = 'mas_original_archive_alias_v1:'
_ARCHIVE_ALIAS_STATE = 'ARCHIVED_ORIGINAL_RESTORE_REQUIRED'
_ARCHIVE_ALIASES = frozenset(('preparation', 'job', 'result', 'start', 'role_run', 'role_create', 'role_append', 'optimization_run', 'optimization_create', 'optimization_append',
                              'assessment_head', 'assessment_capture', 'model_capture'))


class ArchivedOriginalRestoreRequired(RuntimeError):
    """An exact identity survives cold storage. Never treat this as a missing input."""

    def __init__(self, *, scope, kind, identity, archive_ref):
        super().__init__(_ARCHIVE_ALIAS_STATE)
        self.scope, self.kind, self.identity, self.archive_ref = scope, kind, identity, archive_ref


class AcceptedModelSnapshotRetired(ValueError):
    """The original selection was replaced and no longer has a model body."""


def _read_archive_alias(db, kind, identity, *, scope):
    need(kind in _ARCHIVE_ALIASES, 'ORIGINAL_ARCHIVE_ALIAS_KIND_REQUIRED')
    row = db.execute('SELECT payload,state FROM records WHERE scope=? AND kind=? AND id=?',
                     (scope, _ARCHIVE_ALIAS_KIND + kind, identity)).fetchone()
    if row is None:
        return
    # Even a damaged alias must fail closed and reserve the exact key.
    try:
        value = decode(row[0])
        valid = (row[1] == _ARCHIVE_ALIAS_STATE and type(value) is dict and
                 (
                     set(value) == {'schema_version', 'scope', 'kind', 'identity', 'group_id', 'manifest_sha256'}
                     and value['schema_version'] == 'mas-original-archive-alias/1.0'
                     or kind == 'role_run' and set(value) == {'schema_version', 'scope', 'kind', 'identity',
                         'group_id', 'manifest_sha256', 'retired_publication_sha256'}
                     and value['schema_version'] == 'mas-original-archive-alias/1.1'
                     and _is_archive_sha256(value['retired_publication_sha256'])) and
                 (value['scope'], value['kind'], value['identity']) == (scope, kind, identity) and
                 type(value['group_id']) is str and bool(value['group_id']) and
                 type(value['manifest_sha256']) is str and len(value['manifest_sha256']) == 64 and
                 all(ch in '0123456789abcdef' for ch in value['manifest_sha256']) and canonical(value) == row[0])
    except (AttributeError, KeyError, TypeError, ValueError):
        valid = False
    if not valid:
        raise RuntimeError('ORIGINAL_ARCHIVE_ALIAS_INTEGRITY')
    return value


def _is_archive_sha256(value):
    return type(value) is str and len(value) == 64 and all(ch in '0123456789abcdef' for ch in value)


def _require_online_archive_identity(db, kind, identity, *, scope=_ARCHIVE_REVIEWED_SCOPE):
    value = _read_archive_alias(db, kind, identity, scope=scope)
    if value is None:
        return
    raise ArchivedOriginalRestoreRequired(scope=scope, kind=kind, identity=identity,
        archive_ref={'group_id': value['group_id'], 'manifest_sha256': value['manifest_sha256']})


RETIRED_ROLE_PUBLICATION_SCHEMA = 'mas-retired-canonical-role-publication/1.0'
_RETIRED_ROLE_PUBLICATION_KIND = 'mas_retired_canonical_role_publication_v1'
_RETIRED_ROLE_PUBLICATION_FIELDS = frozenset(('schema_version', 'scope', 'owner_binding',
    'command_binding', 'agent_run_ref', 'terminal_revision_sha256', 'terminal_operation_id',
    'terminal_response_sha256', 'projection', 'archive_ref'))
_ROLE_RUN_KIND = 'eight_agent_runtime_r1_run_binding'


def _read_retired_role_publication(db, scope, run_id, archive_ref):
    key = (scope, _RETIRED_ROLE_PUBLICATION_KIND, run_id)
    row = db.execute('SELECT payload,state FROM records WHERE scope=? AND kind=? AND id=?', key).fetchone()
    alias = _read_archive_alias(db, 'role_run', run_id, scope=scope)
    selected = None if alias is None else alias.get('retired_publication_sha256')
    code = 'ORIGINAL_RETIRED_ROLE_PUBLICATION_INTEGRITY'
    if row is None:
        need(selected is None, code)
        return None
    need(selected is not None and {key: alias[key] for key in ('group_id', 'manifest_sha256')} == archive_ref, code)
    raw, checksum = row
    need(type(raw) is bytes and sha(raw) == checksum, code)
    value = decode(raw)
    need(type(value) is dict and set(value) == _RETIRED_ROLE_PUBLICATION_FIELDS
         and value['schema_version'] == RETIRED_ROLE_PUBLICATION_SCHEMA
         and value['scope'] == scope and value['archive_ref'] == archive_ref
         and type(value['agent_run_ref']) is dict and value['agent_run_ref'].get('run_id') == run_id
         and canonical(value) == raw, code)
    need(digest({key: item for key, item in value.items() if key != 'archive_ref'}) == selected, code)
    need(db.execute('SELECT 1 FROM records WHERE scope=? AND kind=? AND id=?',
                    (scope, _ROLE_RUN_KIND, run_id)).fetchone() is None, code)
    return value


def _write_retired_role_publication(db, *, scope, run_id, body, body_sha256, archive_ref):
    """Write the selected exact terminal evidence only in the staged archive transaction."""
    need(db.in_transaction and type(body) is dict
         and set(body) == _RETIRED_ROLE_PUBLICATION_FIELDS - {'archive_ref'}
         and sha(canonical(body)) == body_sha256,
         'ORIGINAL_RETIRED_ROLE_PUBLICATION_SELECTED_BODY_REQUIRED')
    value = {**body, 'archive_ref': archive_ref}
    raw = canonical(value)
    db.execute('INSERT INTO records(scope,kind,id,payload,state) VALUES (?,?,?,?,?)',
               (scope, _RETIRED_ROLE_PUBLICATION_KIND, run_id, raw, sha(raw)))
    need(_read_retired_role_publication(db, scope, run_id, archive_ref) == value,
         'ORIGINAL_RETIRED_ROLE_PUBLICATION_READBACK_CHANGED')


ANALYSIS_GENERATION_SCHEMA = 'mas-original-analysis-generation/1.0'
_ANALYSIS_GENERATION_KIND = 'mas_original_analysis_generation_v1'


def _validate_analysis_generation_record(value, session):
    def is_hash(text):
        return type(text) is str and len(text) == 64 and all(char in '0123456789abcdef' for char in text)

    code = 'ORIGINAL_ANALYSIS_GENERATION_RECORD_CHANGED'
    need(type(value) is dict and set(value) == {'schema_version', 'session', 'maintenance_operation_id',
         'accepted_model_ref', 'predecessor_generation_sha256', 'selection_sha256', 'checkpoint_sha256'}
         and value['schema_version'] == ANALYSIS_GENERATION_SCHEMA and value['session'] == session, code)
    operation = value['maintenance_operation_id']
    model = value['accepted_model_ref']
    predecessor = value['predecessor_generation_sha256']
    need(type(operation) is str and len(operation) == 32 and all(char in '0123456789abcdef' for char in operation)
         and all(is_hash(value[key]) for key in ('selection_sha256', 'checkpoint_sha256'))
         and (predecessor is None or is_hash(predecessor))
         and type(model) is dict and set(model) == {'preparation_id', 'scope', 'input_sha256'}
         and is_hash(model['input_sha256']) and model['preparation_id'] == 'accepted-model-snapshot:' + model['input_sha256']
         and type(model['scope']) is dict and all(model['scope'].get(key) == item for key, item in session.items()), code)


def _read_analysis_generation(db, session_key, session):
    def row(identity):
        return db.execute('SELECT payload,state FROM records WHERE scope=? AND kind=? AND id=?',
                          (session_key, _ANALYSIS_GENERATION_KIND, identity)).fetchone()

    current = row('current')
    if current is None:
        need(db.execute('SELECT 1 FROM records WHERE scope=? AND kind=? LIMIT 1',
                        (session_key, _ANALYSIS_GENERATION_KIND)).fetchone() is None,
             'ORIGINAL_ANALYSIS_GENERATION_CURRENT_MISSING')
        return None
    raw, checksum = current
    code = 'ORIGINAL_ANALYSIS_GENERATION_RECORD_CHANGED'
    need(type(raw) is bytes and sha(raw) == checksum, code)
    generation = decode(raw)
    need(type(generation) is str and len(generation) == 64 and canonical(generation) == raw, code)
    original = row(generation)
    need(original is not None and type(original[0]) is bytes and original[1] == generation
         and sha(original[0]) == generation, code)
    body = decode(original[0])
    _validate_analysis_generation_record(body, session)
    need(canonical(body) == original[0], code)
    return generation


def _publish_analysis_generation(namespace, session, value):
    """Called by the staged Original Owner actor after exact dependency replay."""
    db = namespace.owner._db
    session_key = namespace._assessment_session_key(session)
    need(db.in_transaction, 'ORIGINAL_ANALYSIS_GENERATION_TRANSACTION_REQUIRED')
    _validate_analysis_generation_record(value, session)
    raw = canonical(value)
    generation = sha(raw)
    prior = _read_analysis_generation(db, session_key, session)
    if prior == generation:
        return generation
    need(prior == value['predecessor_generation_sha256'], 'ORIGINAL_ANALYSIS_GENERATION_PREDECESSOR_CHANGED')
    db.execute('INSERT INTO records(scope,kind,id,payload,state) VALUES (?,?,?,?,?)',
               (session_key, _ANALYSIS_GENERATION_KIND, generation, raw, generation))
    pointer = canonical(generation)
    db.execute('INSERT INTO records(scope,kind,id,payload,state) VALUES (?,?,?,?,?) '
               'ON CONFLICT(scope,kind,id) DO UPDATE SET payload=excluded.payload,state=excluded.state',
               (session_key, _ANALYSIS_GENERATION_KIND, 'current', pointer, sha(pointer)))
    need(_read_analysis_generation(db, session_key, session) == generation,
         'ORIGINAL_ANALYSIS_GENERATION_READBACK_CHANGED')
    namespace.mark_model_publication_change(session)
    return generation


_PUBLICATION_MARK = "canonical_model_publication_change_v1"
_PUBLICATION_MANIFEST = "canonical_model_publication_manifest_v1"
_PUBLICATION_COMPONENT = "canonical_model_publication_component_v1"
_PUBLICATION_COMPONENT_SUMMARY = "canonical_model_publication_component_summary_v1"
_PUBLICATION_DETAIL = "canonical_model_publication_aggregate_detail_v1"
_PUBLICATION_GEOMETRY = "canonical_model_publication_geometry_v1"
MODEL_HEAD_STORAGE_FORMAT = 'canonical-model-head-deltas/2.0'
MODEL_SNAPSHOT_STORAGE_FORMAT = 'canonical-current-model-object-refs/1.0'
_MODEL_OBJECT = 'canonical_current_model_object_v1'
_MODEL_SNAPSHOT_RETIREMENT = 'canonical_model_snapshot_retired_v1'
_MODEL_DOCUMENT_CURRENT = 'canonical_current_model_document_v1'
_MODEL_DOCUMENT_PENDING = 'canonical_model_document_retirement_pending_v1'
_MODEL_SELECTION_BINDINGS = 'canonical_current_model_selection_bindings_v1'
_MODEL_REUSE_WITNESS = 'canonical_model_retired_scientific_input_v1'
_MODEL_EVENT_WITNESS = 'canonical_model_retired_lifecycle_event_v1'
_ACCEPTED_MODEL = 'mas-canonical-accepted-model-snapshot/1.0'
ASSESSMENT_HEAD_STORAGE_FORMAT = 'canonical-assessment-head-deltas/2.0'
_ASSESSMENT_HEAD = 'canonical_assessment_head_v1'
_ASSESSMENT_DELTA = 'canonical_assessment_head_delta_v2'
_ASSESSMENT_TAIL = 'canonical_assessment_head_tail_v2'
_ASSESSMENT_UID = 'canonical_assessment_head_instance_v2'
_ASSESSMENT_HASH = 'canonical_assessment_head_hash_v2'
_ASSESSMENT_SEEN = 'canonical_assessment_head_seen_v2'
REVIEWED_RESULT_STORAGE_FORMAT = 'canonical-reviewed-result-facts/1.0'
REVIEWED_OPTIMIZATION_RESULT_STORAGE_FORMAT = 'canonical-reviewed-optimization-result-facts/1.0'
OPTIMIZATION_OBSERVATION_STORAGE_FORMAT = 'mas-saved-candidate-observation/1.1'
REVIEWED_RANGE_COLLECTIONS_FORMAT = 'mas-reviewed-range-input-collections/1.0'
REVIEWED_RANGE_SOURCE_COLLECTIONS_FORMAT = 'mas-reviewed-range-input-collections/1.1'
_RANGE_COLLECTION_RECORD = 'canonical_range_input_collection_v1'
_RANGE_COLLECTION_REFS = 'range_input_collection_refs'
_RANGE_OUTPUT_COLLECTION_REF = 'range_output_collection_ref'
_RANGE_USE_MEMBER = 'range_source_Use_member'
_RANGE_COLLECTION_PREFIX = ('{"schema_version":"' + REVIEWED_RANGE_COLLECTIONS_FORMAT + '",').encode('ascii')
_RANGE_SOURCE_COLLECTION_PREFIX = ('{"schema_version":"' + REVIEWED_RANGE_SOURCE_COLLECTIONS_FORMAT + '",').encode('ascii')
_RANGE_COLLECTION_PREFIXES = (_RANGE_COLLECTION_PREFIX, _RANGE_SOURCE_COLLECTION_PREFIX)
_PUBLICATION_RANGE_COLLECTION_BYTES = 16 * 1024 * 1024
_RANGE_COLLECTION_FIELDS = {
    'source': (('uuid_inventory', 'outside_uuid_set'),
               ('candidate_source_key', 'reference_datasets', 'reference_provenance'), (), ()),
    'ENV': ((), (), ('factors', 'C_coverage', 'selected_C_modules'), ()),
    'schedule_source': ((), (), (), ('service_life', 'source_ref', 'schedule_id', 'status', 'reason')),
}
_RANGE_OUTPUT_SLOT_FIELDS = ('excluded_uuids', 'outside_uuid_set')
_RANGE_OUTPUT_MEMBER_FIELDS = ('source_factor_intervals', 'reference_provenance', 'identity_lineage',
    'excluded_declarations', 'source_refs', 'source_precision_policy')
LCC_OPERANDS_STORAGE_FORMAT = 'mas-reviewed-lcc-operands-ref/1.0'
SCAFFOLD_RESULT_READER = 'canonical-reviewed-scaffold-result-facts/1.0'
REVIEWED_PARENT_STORAGE_FORMAT = 'canonical-reviewed-result-domain-refs/1.0'
REVIEWED_MODEL_SUMMARY_STORAGE_FORMAT = 'canonical-reviewed-model-summary/1.0'
_MODEL_SUMMARY_SCHEMA = 'mas-canonical-model-analysis-summary/1.1'
_MODEL_SUMMARY_REQUIRED = frozenset(('schema_version','storage_format','result_id','scope','input_sha256','sealed',
    'accepted_model_ref','input_context_sha256','analysis_status','scientific_input_refs','result_refs',
    'reference_result_refs','reference_reason_codes','workflow_outcomes','component_outcomes',
    'shared_building_contributions','resolved_context_sha256','reason_codes','formal_consumption_allowed',
    'read_starts_calculation','local_project_binding'))
_MODEL_SUMMARY_OPTIONAL = frozenset(('scientific_scope','stop_observation','operation_outcome',
    'unsettled_workflow_refs','unprocessed_instance_ids'))
_REFERENCE_METHODS = frozenset(f'gwp-environment-uuid-at-model-layer-thickness/1.{version}' for version in (2, 3, 4, 5))
_MODEL_HEAD = 'canonical_model_head_v1'
_MODEL_DELTA = 'canonical_model_head_delta_v2'
_MODEL_TAIL = 'canonical_model_head_current_v2'
_MODEL_FENCE = 'mas-canonical-model-head-format-fence/2.0'
_MODEL_ORDINAL_WIDTH = 16
_MODEL_MAPS = {'component': ('component_inputs', 'component_adoptions'), 'reference': ('reference_results',)}
_MODEL_OBJECT_OPERANDS = ('identity_binding','component_id','geometry','material_bindings')
_MODEL_CAPTURE_FIELDS = ('native_observation','optimization_native_observation')
_MODEL_CAPTURE_METADATA = (
    ('observed_at_utc',), ('state_before','is_modified'), ('state_after','is_modified'),
    ('state_before','state','document_number_of_saves'), ('state_after','state','document_number_of_saves'),
    ('state_before','state','document_version_guid'), ('state_after','state','document_version_guid'),
)
_MODEL_DOCUMENT_FIELDS = ('project_id','assessment_session_id','catalogue_ref','native_document_unique_id')


def _model_capture_parent(value, path):
    for key in path[:-1]:
        value = value.get(key) if type(value) is dict else None
    return value if type(value) is dict else None


def _split_model_object(obj):
    from copy import deepcopy
    body = dict(obj)
    metadata = {}
    for field in _MODEL_CAPTURE_FIELDS:
        original = obj.get(field)
        if type(original) is not dict:
            continue
        paths = [(path, _model_capture_parent(original, path)) for path in _MODEL_CAPTURE_METADATA]
        captured = {'/'.join(path): parent[path[-1]] for path,parent in paths
                    if parent is not None and path[-1] in parent}
        if not captured:
            continue
        stripped = deepcopy(original)
        for path in _MODEL_CAPTURE_METADATA:
            if '/'.join(path) in captured:
                _model_capture_parent(stripped, path).pop(path[-1])
        body[field] = stripped
        metadata[field] = captured
    return body, metadata


def _restore_model_object(obj, metadata):
    allowed = {'/'.join(path): path for path in _MODEL_CAPTURE_METADATA}
    need(type(metadata) is dict and set(metadata) <= set(_MODEL_CAPTURE_FIELDS),
         'MODEL_CURRENT_SNAPSHOT_CAPTURE_METADATA')
    for field,captured in metadata.items():
        need(type(captured) is dict and captured and set(captured) <= allowed.keys(),
             'MODEL_CURRENT_SNAPSHOT_CAPTURE_METADATA')
        for name,value in captured.items():
            path = allowed[name]
            parent = _model_capture_parent(obj.get(field), path)
            need(parent is not None and path[-1] not in parent, 'MODEL_CURRENT_SNAPSHOT_CAPTURE_METADATA')
            parent[path[-1]] = value
    return obj


def _model_snapshot_manifest(model):
    """Keep one physical copy of each exact native object in this document."""
    need(model.get('schema_version') == _ACCEPTED_MODEL, 'MODEL_CURRENT_SNAPSHOT_LOGICAL_SCHEMA')
    objects = model['objects']
    need(type(objects) is list and objects and all(type(obj) is dict and type(obj.get('instance_id')) is str
        and obj['instance_id'] for obj in objects) and len({obj['instance_id'] for obj in objects}) == len(objects),
        'MODEL_CURRENT_SNAPSHOT_INSTANCE_IDS')
    records = {}
    refs = []
    for obj in objects:
        body, metadata = _split_model_object(obj)
        raw = canonical(body)
        key = sha(raw)
        records[key] = raw
        refs.append({'instance_id': obj['instance_id'], 'sha256': key, 'capture_metadata':metadata})
    source = model['source_packet']
    observation = source['observation']
    source_has_objects = 'objects' in observation
    if source_has_objects:
        need(canonical(observation['objects']) == canonical(objects), 'MODEL_CURRENT_SNAPSHOT_ORIGINAL_OBJECTS_CHANGED')
        source = {**source, 'observation': {key: value for key, value in observation.items() if key != 'objects'}}
    header = {key: value for key, value in model.items() if key != 'objects'}
    header['source_packet'] = source
    return {'schema_version': MODEL_SNAPSHOT_STORAGE_FORMAT, 'model_header': header,
            'objects': refs, 'source_observation_has_objects': source_has_objects}, records


def _verify_reviewed_range_evidence_pointers(facts):
    """Check same-result targets without expanding their stored source evidence."""
    import re

    code = 'REVIEWED_COMPACT_RANGE_EVIDENCE_POINTER_CHANGED'
    inputs = facts['resolved_reference_inputs']
    need(facts['reference_output_evidence_format'] == 'mas-reviewed-range-source-evidence-refs/1.0'
         and inputs['actual_result_ref'] == facts['actual_result_ref'], code)
    source_slots, result_slots = inputs['slots'], facts['slots']
    need(type(source_slots) is list and type(result_slots) is list and len(source_slots) == len(result_slots), code)
    pattern = re.compile(r'/slots/(0|[1-9][0-9]*)/(?:members/(?:0|[1-9][0-9]*)/(?:reference_provenance|'
        r'reference_datasets/(?:0|[1-9][0-9]*)|ENV_input/factors/(?:A1-A3|C3|C4)/source_ref)|'
        r'uuid_inventory/(?:0|[1-9][0-9]*)/provenance)')
    for index, (source_slot,result_slot) in enumerate(zip(source_slots,result_slots,strict=True)):
        need(source_slot['slot_id'] == result_slot['slot_id'], code)
        pending = [result_slot]
        while pending:
            value = pending.pop()
            if type(value) is list:
                pending.extend(value)
            elif type(value) is dict:
                if 'resolved_reference_input_pointer' not in value:
                    pending.extend(value.values())
                    continue
                pointer = value['resolved_reference_input_pointer']
                match = pattern.fullmatch(pointer) if type(pointer) is str and len(pointer) <= 120 else None
                need(set(value) == {'resolved_reference_input_pointer'} and match is not None
                     and int(match[1]) == index, code)
                target = inputs
                try:
                    for part in pointer.split('/')[1:]:
                        target = target[int(part)] if type(target) is list else target[part]
                except (KeyError, IndexError, TypeError, ValueError) as error:
                    raise ValueError(code) from error
                need(type(target) is dict and bool(target), code)


def _range_collection_ref(raw):
    return {'sha256':sha(raw), 'bytes':len(raw)}


def _factor_range_slot(slot, collections, *, source_collections=False):
    need(_RANGE_COLLECTION_REFS not in slot, 'REVIEWED_RANGE_COLLECTION_RESERVED_FIELD')
    body = {**slot, 'members': [{**row, 'ENV_input':dict(row['ENV_input'])} for row in slot['members']]}
    refs = {}
    for kind, (slot_fields, member_fields, env_fields, schedule_fields) in _RANGE_COLLECTION_FIELDS.items():
        if schedule_fields and not source_collections:
            continue
        source_slot = {key:slot[key] for key in slot_fields if key in slot}
        source_members = []
        for row in slot['members']:
            source = {key:row[key] for key in member_fields if key in row}
            env = row['ENV_input']
            if env_fields:
                source['ENV_input'] = {key:env[key] for key in env_fields if key in env}
            schedule = env.get('replacement_schedule')
            if schedule_fields and type(schedule) is dict:
                selected = {key:schedule[key] for key in schedule_fields if key in schedule}
                if selected:
                    source['ENV_input'] = {'replacement_schedule':selected}
            source_members.append(source)
        if schedule_fields and not any(source_members):
            continue
        raw = canonical({'kind':kind, 'slot_id':slot['slot_id'], 'slot':source_slot, 'members':source_members})
        ref = _range_collection_ref(raw)
        if len(raw) <= len(canonical({_RANGE_COLLECTION_REFS:{kind:ref}})):
            continue
        refs[kind] = ref
        collections[ref['sha256']] = raw
        for key in source_slot:
            body.pop(key)
        for row, source in zip(body['members'],source_members,strict=True):
            for key in source.keys() - {'ENV_input'}:
                row.pop(key)
            for key, selected in source.get('ENV_input', {}).items():
                if key == 'replacement_schedule':
                    row['ENV_input'][key] = {field:value for field,value in row['ENV_input'][key].items()
                                             if field not in selected}
                else:
                    row['ENV_input'].pop(key)
    return {**body, _RANGE_COLLECTION_REFS:refs} if refs else slot


def _range_result_with_slots(result, slots, output_slots):
    facts = result['facts']
    return {**result, 'facts':{**facts, 'slots':output_slots,
                               'resolved_reference_inputs':{**facts['resolved_reference_inputs'], 'slots':slots}}}


def _range_collection_dependencies(result):
    """Result-specific edges for Original Owner archive and survivor closure."""
    edges = set()
    for slot in result['facts']['resolved_reference_inputs']['slots']:
        refs = slot.get(_RANGE_COLLECTION_REFS, {})
        need(type(refs) is dict and refs.keys() <= _RANGE_COLLECTION_FIELDS.keys(),
             'REVIEWED_RANGE_COLLECTION_BINDING_CHANGED')
        edges.update(_range_collection_identity(ref) for ref in refs.values())
    for slot in result['facts']['slots']:
        if _RANGE_OUTPUT_COLLECTION_REF in slot:
            edges.add(_range_collection_identity(slot[_RANGE_OUTPUT_COLLECTION_REF]))
    return edges


def _range_collection_identity(ref):
    need(type(ref) is dict and set(ref) == {'sha256','bytes'} and _is_archive_sha256(ref['sha256'])
         and type(ref['bytes']) is int and ref['bytes'] > 0, 'REVIEWED_RANGE_COLLECTION_BINDING_CHANGED')
    return ref['sha256']


def _restore_range_slot(slot, read_collection, *, source_collections=False):
    refs = slot.pop(_RANGE_COLLECTION_REFS, {})
    code = 'REVIEWED_RANGE_COLLECTION_BINDING_CHANGED'
    need(type(refs) is dict and refs.keys() <= _RANGE_COLLECTION_FIELDS.keys(), code)
    for kind, ref in refs.items():
        slot_fields, member_fields, env_fields, schedule_fields = _RANGE_COLLECTION_FIELDS[kind]
        need(not schedule_fields or source_collections, code)
        value = read_collection(ref)
        need(type(value) is dict and set(value) == {'kind','slot_id','slot','members'}
             and value['kind'] == kind and value['slot_id'] == slot['slot_id']
             and type(value['slot']) is dict and value['slot'].keys() <= set(slot_fields)
             and not slot.keys() & value['slot'].keys()
             and type(value['members']) is list and len(value['members']) == len(slot['members']), code)
        slot.update(value['slot'])
        for row, source in zip(slot['members'],value['members'],strict=True):
            need(type(source) is dict and source.keys() <= set(member_fields) | {'ENV_input'}
                 and not row.keys() & (source.keys() - {'ENV_input'}), code)
            env = source.pop('ENV_input', {})
            need(type(env) is dict and env.keys() <= (set(env_fields) | ({'replacement_schedule'} if schedule_fields else set())), code)
            schedule = env.pop('replacement_schedule', None)
            target = row['ENV_input']
            need(not target.keys() & env.keys(), code)
            if schedule is not None:
                held = target.get('replacement_schedule')
                need(type(held) is dict and type(schedule) is dict and schedule.keys() <= set(schedule_fields)
                     and not held.keys() & schedule.keys(), code)
                held.update(schedule)
            row.update(source)
            target.update(env)
    return slot


def _range_input_source_use(member):
    binding = (member.get('reference_provenance') or {}).get('source_binding') or member.get('binding') or {}
    return {key:value for key,value in {'record_ref':binding.get('imported_record_ref'),
        'source_profile_id':binding.get('source_profile_id'),
        'qualified_Use_ref':binding.get('qualified_Use_ref')}.items() if value is not None and value != {}}


def _range_output_use_locations(slot):
    for endpoint in ('lower_reference', 'upper_reference'):
        row = slot.get(endpoint)
        if type(row) is dict:
            yield row
    yield from slot.get('excluded_uses', [])
    for member in slot['members']:
        yield from member.get('use_variants', [])
        for variant in member.get('factor_variants', []):
            yield from variant.get('source_origins', [])
        for interval in member.get('source_factor_intervals', {}).values():
            yield from interval.get('declarations', [])


def _factor_range_output(slot, input_slot, collections):
    need(_RANGE_OUTPUT_COLLECTION_REF not in slot, 'REVIEWED_RANGE_COLLECTION_RESERVED_FIELD')
    body = deepcopy(slot)
    source = {key:body[key] for key in _RANGE_OUTPUT_SLOT_FIELDS if key in body}
    members = [{key:member[key] for key in _RANGE_OUTPUT_MEMBER_FIELDS if key in member}
               for member in body['members']]
    raw = canonical({'kind':'output_source','slot_id':slot['slot_id'],'slot':source,'members':members})
    ref = _range_collection_ref(raw)
    if len(raw) > len(canonical({_RANGE_OUTPUT_COLLECTION_REF:ref})):
        collections[ref['sha256']] = raw
        body[_RANGE_OUTPUT_COLLECTION_REF] = ref
        for key in source:
            body.pop(key)
        for member, held in zip(body['members'], members, strict=True):
            for key in held:
                member.pop(key)
    exact_uses = {canonical(use):index for index,member in enumerate(input_slot['members'])
                  if (use := _range_input_source_use(member))}
    for row in _range_output_use_locations(body):
        need(_RANGE_USE_MEMBER not in row, 'REVIEWED_RANGE_COLLECTION_RESERVED_FIELD')
        if 'source_Use_ref' in row:
            index = exact_uses.get(canonical(row['source_Use_ref']))
            if index is not None:
                row.pop('source_Use_ref')
                row[_RANGE_USE_MEMBER] = index
    return body


def _restore_range_output(slot, input_slot, read_collection):
    code = 'REVIEWED_RANGE_COLLECTION_BINDING_CHANGED'
    ref = slot.pop(_RANGE_OUTPUT_COLLECTION_REF, None)
    if ref is not None:
        held = read_collection(ref)
        need(type(held) is dict and set(held) == {'kind','slot_id','slot','members'}
             and held['kind'] == 'output_source' and held['slot_id'] == slot['slot_id']
             and type(held['slot']) is dict and held['slot'].keys() <= set(_RANGE_OUTPUT_SLOT_FIELDS)
             and not slot.keys() & held['slot'].keys()
             and type(held['members']) is list and len(held['members']) == len(slot['members']), code)
        slot.update(held['slot'])
        for row, member in zip(slot['members'], held['members'], strict=True):
            need(type(member) is dict and member.keys() <= set(_RANGE_OUTPUT_MEMBER_FIELDS)
                 and not row.keys() & member.keys(), code)
            row.update(member)
    for row in _range_output_use_locations(slot):
        if _RANGE_USE_MEMBER in row:
            index = row.pop(_RANGE_USE_MEMBER)
            need(type(index) is int and 0 <= index < len(input_slot['members']) and 'source_Use_ref' not in row, code)
            use = _range_input_source_use(input_slot['members'][index])
            need(bool(use), code)
            row['source_Use_ref'] = deepcopy(use)


from hashlib import sha256 as _legacy_result_sha256
import json as _legacy_result_json


_legacy_result_FORMAT = 'mas-reviewed-legacy-result-view-refs/1.0'
_legacy_result_RANGE_METHODS = _REFERENCE_METHODS
_legacy_result_VIEWS = {'report_view', 'explanation_view'}
_legacy_result_RESULT_FIELDS = {'result_id', 'scope', 'input_sha256', 'sealed', 'formal_consumption_allowed',
                  'facts', 'local_project_binding'}


def _legacy_result_canonical(value):
    return _legacy_result_json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=False, allow_nan=False).encode('utf-8')


def _legacy_result_need(condition, reason):
    if not condition:
        raise ValueError(reason)


def _legacy_result_canonical_document(raw):
    _legacy_result_need(type(raw) is bytes and raw, 'LEGACY_RESULT_BYTES_REQUIRED')
    value = _legacy_result_json.loads(raw.decode('utf-8'))
    _legacy_result_need(type(value) is dict and _legacy_result_canonical(value) == raw, 'LEGACY_RESULT_CANONICAL_BYTES_REQUIRED')
    return value


def _legacy_result_validate_result(result, *, preparation_id, result_id, scope):
    _legacy_result_need(type(result) is dict and type(result.get('facts')) is dict,
                        'LEGACY_RESULT_FIELDS_REQUIRED')
    is_summary = preparation_id.startswith('model-analysis-intent:')
    summary_required = (_MODEL_SUMMARY_REQUIRED - {'schema_version', 'storage_format'}) | {'facts'}
    _legacy_result_need(
        summary_required <= set(result) <= summary_required | _MODEL_SUMMARY_OPTIONAL if is_summary
        else set(result) == _legacy_result_RESULT_FIELDS, 'LEGACY_RESULT_FIELDS_REQUIRED')
    _legacy_result_need(type(scope) is dict and (
              set(scope) == set(_MODEL_DOCUMENT_FIELDS) | {'snapshot_id'} if is_summary
              else scope.get('schema_version') == 'mas-canonical-assessment-scope/1.0')
          and _legacy_result_canonical(result['scope']) == _legacy_result_canonical(scope), 'LEGACY_RESULT_CANONICAL_SCOPE_REQUIRED')
    pin, facts = result['input_sha256'], result['facts']
    _legacy_result_need(type(pin) is str and len(pin) == 64 and all(char in '0123456789abcdef' for char in pin)
          and type(facts) is dict and _legacy_result_canonical(facts.get('scope')) == _legacy_result_canonical(scope)
          and result['sealed'] is True and result['formal_consumption_allowed'] is False,
          'LEGACY_RESULT_EXACT_FACT_BINDING_REQUIRED')
    schema = facts.get('schema_version')
    _legacy_result_need(type(schema) is str, 'LEGACY_RESULT_FACT_SCHEMA_REQUIRED')
    if is_summary:
        family = 'model-analysis-intent:'
        ref = result.get('accepted_model_ref')
        _legacy_result_need(
            schema == 'mas-canonical-model-analysis-summary/1.0'
            and result.get('read_starts_calculation') is False
            and type(ref) is dict and set(ref) == {'preparation_id', 'scope', 'input_sha256'}
            and ref['scope'] == scope and type(ref['input_sha256']) is str
            and ref['preparation_id'] == 'accepted-model-snapshot:' + ref['input_sha256']
            and all(key in result and _legacy_result_canonical(value) == _legacy_result_canonical(result[key])
                    for key, value in facts.items() if key != 'schema_version'),
            'LEGACY_RESULT_EXACT_MODEL_SUMMARY_REQUIRED')
    elif schema == 'mas-canonical-assessment-result/1.0':
        family = 'canonical-assessment-preparation:'
    elif schema == 'mas-canonical-domain-result/1.0':
        domain = facts.get('domain')
        _legacy_result_need(domain in ('ENV', 'ECO') and facts.get('consumed_input_sha256') == pin,
              'LEGACY_RESULT_EXACT_DOMAIN_INPUT_REQUIRED')
        family = f'canonical-domain:{domain}:'
    else:
        if schema in ('gwp-environment-uuid-at-model-layer-thickness/1.0',
                      'gwp-environment-uuid-at-model-layer-thickness/1.1'):
            actual = facts.get('actual_result_ref')
            _legacy_result_need(type(actual) is dict and set(actual) == {'result_id', 'result_sha256'}
                  and type(actual['result_id']) is str and _is_archive_sha256(actual['result_sha256']),
                  'LEGACY_RESULT_EXACT_RANGE_INPUT_REQUIRED')
        else:
            _legacy_result_need(schema in _legacy_result_RANGE_METHODS, 'LEGACY_RESULT_FACT_SCHEMA_REQUIRED')
            resolved = facts.get('resolved_reference_inputs')
            _legacy_result_need(type(resolved) is dict and resolved.get('schema_version') == schema
                  and _legacy_result_canonical(resolved.get('scope')) == _legacy_result_canonical(scope),
                  'LEGACY_RESULT_EXACT_RANGE_INPUT_REQUIRED')
        family = 'gwp-reference:'
    _legacy_result_need(preparation_id == family + pin, 'LEGACY_RESULT_EXACT_PREPARATION_REQUIRED')
    job_digest = _legacy_result_sha256(_legacy_result_canonical([preparation_id, scope, pin])).hexdigest()
    _legacy_result_need(result_id == result['result_id'] == f'REVIEWED_JOB_{job_digest}_RESULT', 'LEGACY_RESULT_EXACT_ID_REQUIRED')


def _legacy_result_original_raw(value, physical_raw, *, result_sha256, preparation_id, result_id, scope):
    if 'schema_version' in value:
        _legacy_result_need(set(value) == {'schema_version', 'original_bytes', 'original_result'} and value['schema_version'] == _legacy_result_FORMAT
              and type(value['original_bytes']) is int and value['original_bytes'] > len(physical_raw),
              'LEGACY_RESULT_PHYSICAL_FORMAT_REQUIRED')
        result = value['original_result']
        _legacy_result_validate_result(result, preparation_id=preparation_id, result_id=result_id, scope=scope)
        raw = _legacy_result_canonical({**result, **dict.fromkeys(_legacy_result_VIEWS, result['facts'])})
        _legacy_result_need(len(raw) == value['original_bytes'], 'LEGACY_RESULT_ORIGINAL_SIZE_CHANGED')
    else:
        _legacy_result_need(_legacy_result_VIEWS <= set(value), 'LEGACY_RESULT_FIELDS_REQUIRED')
        result = {key: item for key, item in value.items() if key not in _legacy_result_VIEWS}
        _legacy_result_validate_result(result, preparation_id=preparation_id, result_id=result_id, scope=scope)
        facts_raw = _legacy_result_canonical(value['facts'])
        _legacy_result_need(all(_legacy_result_canonical(value[view]) == facts_raw for view in _legacy_result_VIEWS), 'LEGACY_RESULT_VIEW_BYTES_DIFFER')
        raw = physical_raw
    _legacy_result_need(_legacy_result_sha256(raw).hexdigest() == result_sha256, 'LEGACY_RESULT_ORIGINAL_SHA_CHANGED')
    return raw, result


def _legacy_result_verified_views(raw, expected_sha, preparation_id, result_id, scope):
    from copy import deepcopy
    value = decode(raw)
    need(type(value) is dict and set(value) == {'schema_version', 'original_bytes', 'original_result'}
         and value['schema_version'] == _legacy_result_FORMAT and type(value['original_bytes']) is int
         and value['original_bytes'] > len(raw), 'LEGACY_RESULT_PHYSICAL_FORMAT_REQUIRED')
    result = value['original_result']
    _legacy_result_validate_result(result, preparation_id=preparation_id, result_id=result_id, scope=scope)
    facts = result['facts']
    encoded_fields = {key: (_legacy_result_canonical(key) + b':', _legacy_result_canonical(item))
                      for key, item in result.items()}
    facts_raw = encoded_fields['facts'][1]
    view_fields = {key: (_legacy_result_canonical(key) + b':', facts_raw) for key in _legacy_result_VIEWS}

    def result_chunks(fields):
        yield b'{'
        for index, key in enumerate(sorted(fields)):
            if index:
                yield b','
            yield from fields[key]
        yield b'}'

    # Check canonical physical bytes without allocating another full wrapper.
    offset = 0
    for chunk in (b'{"original_bytes":' + str(value['original_bytes']).encode('ascii') + b',"original_result":',
                  *result_chunks(encoded_fields), b',"schema_version":' + _legacy_result_canonical(_legacy_result_FORMAT) + b'}'):
        need(raw.startswith(chunk, offset), 'LEGACY_RESULT_CANONICAL_BYTES_REQUIRED')
        offset += len(chunk)
    need(offset == len(raw), 'LEGACY_RESULT_CANONICAL_BYTES_REQUIRED')

    # The legacy SHA includes both views. Feed the same facts bytes for each view.
    digest_ = _legacy_result_sha256()
    size = 0
    for chunk in result_chunks({**encoded_fields, **view_fields}):
        digest_.update(chunk)
        size += len(chunk)
    need(size == value['original_bytes'], 'LEGACY_RESULT_ORIGINAL_SIZE_CHANGED')
    need(digest_.hexdigest() == expected_sha, 'LEGACY_RESULT_ORIGINAL_SHA_CHANGED')
    return {**result, **{view: deepcopy(facts) for view in _legacy_result_VIEWS}}


def _legacy_result_restore(physical_raw, *, result_sha256, preparation_id, result_id, scope):
    """Return exact logical legacy bytes using the original Store row identity."""
    value = _legacy_result_canonical_document(physical_raw)
    raw, _ = _legacy_result_original_raw(value, physical_raw, result_sha256=result_sha256,
                           preparation_id=preparation_id, result_id=result_id, scope=scope)
    return raw


def _legacy_result_factor(physical_raw, *, result_sha256, preparation_id, result_id, scope):
    """Return smaller selected row bytes, or the same bytes on an exact retry."""
    value = _legacy_result_canonical_document(physical_raw)
    original, result = _legacy_result_original_raw(value, physical_raw, result_sha256=result_sha256,
                                   preparation_id=preparation_id, result_id=result_id, scope=scope)
    if value.get('schema_version') == _legacy_result_FORMAT:
        return physical_raw
    compact = _legacy_result_canonical({'schema_version': _legacy_result_FORMAT, 'original_bytes': len(original), 'original_result': result})
    return compact if len(compact) < len(original) else physical_raw


def _encode_reviewed_legacy_result_payload(raw, expected_sha, preparation_id):
    need(sha(raw) == expected_sha, 'REVIEWED_LEGACY_ORIGINAL_SHA_CHANGED')
    result = decode(raw)
    try:
        compact = _legacy_result_factor(raw, result_sha256=expected_sha, preparation_id=preparation_id,
                                        result_id=result.get('result_id'), scope=result.get('scope'))
    except ValueError:
        return None
    if compact != raw:
        return compact
    return None


def _decode_reviewed_result_payload(raw, expected_sha, preparation_id, result_id, scope):
    if sha(raw) == expected_sha:
        value = decode(raw)
        need(value.get('schema_version') != _legacy_result_FORMAT, 'REVIEWED_LEGACY_LOGICAL_HASH_REQUIRED')
        return value
    return _legacy_result_verified_views(raw, expected_sha, preparation_id, result_id, scope)


def _verify_reviewed_result_facts(result, preparation_id):
    if 'storage_format' not in result:
        need('facts' in result and 'report_view' in result and 'explanation_view' in result
             and result['facts'] == result['report_view'] == result['explanation_view'], 'REVIEWED_RESULT_FACT_PARITY')
        return
    storage = result['storage_format']
    if storage == REVIEWED_MODEL_SUMMARY_STORAGE_FORMAT:
        fields = set(result)
        ref = result.get('accepted_model_ref')
        unknown = result.get('analysis_status') == 'OUTCOME_UNKNOWN'
        need(_MODEL_SUMMARY_REQUIRED <= fields <= _MODEL_SUMMARY_REQUIRED | _MODEL_SUMMARY_OPTIONAL
             and result['schema_version'] == _MODEL_SUMMARY_SCHEMA
             and preparation_id == 'model-analysis-intent:' + result['input_sha256']
             and type(ref) is dict and set(ref) == {'preparation_id','scope','input_sha256'}
             and ref['scope'] == result['scope'] and ref['preparation_id'] == 'accepted-model-snapshot:' + ref['input_sha256']
             and result['formal_consumption_allowed'] is False and result['read_starts_calculation'] is False
             and result['analysis_status'] in ('COMPLETED','WAITING','STOPPED','OUTCOME_UNKNOWN')
             and all(type(result[key]) is list for key in ('scientific_input_refs','result_refs','reference_result_refs','workflow_outcomes'))
             and all(type(result[key]) is dict for key in ('reason_codes','reference_reason_codes','component_outcomes'))
             and (unknown and result.get('operation_outcome') == 'unknown'
                  and type(result.get('unsettled_workflow_refs')) is list and bool(result['unsettled_workflow_refs'])
                  and type(result.get('unprocessed_instance_ids')) is list
                  or not unknown and not fields.intersection({'operation_outcome','unsettled_workflow_refs','unprocessed_instance_ids'})),
             'REVIEWED_COMPACT_MODEL_SUMMARY_BINDING')
        return
    fields = {'storage_format', 'result_id', 'scope', 'input_sha256', 'sealed', 'formal_consumption_allowed',
              'facts', 'local_project_binding'}
    need(set(result) == fields and storage in (REVIEWED_RESULT_STORAGE_FORMAT, REVIEWED_PARENT_STORAGE_FORMAT,
                                              REVIEWED_OPTIMIZATION_RESULT_STORAGE_FORMAT)
         and result['formal_consumption_allowed'] is False, 'REVIEWED_COMPACT_RESULT_ENVELOPE_REQUIRED')
    facts, scope, pin = result['facts'], result['scope'], result['input_sha256']
    need(type(facts) is dict and type(scope) is dict, 'REVIEWED_COMPACT_RESULT_SCOPE_REQUIRED')
    if storage == REVIEWED_RESULT_STORAGE_FORMAT and preparation_id in (
            'building-scaffold-task:' + pin, 'building-facade-schedule-binding:' + pin):
        need(all(type(scope.get(key)) is str and scope[key] for key in ('project_id', 'assessment_session_id',
            'native_document_unique_id', 'building_scope_id', 'scenario_id', 'method_id')),
            'REVIEWED_COMPACT_SCAFFOLD_BUILDING_SCOPE_REQUIRED')
        if preparation_id.startswith('building-scaffold-task:'):
            need(facts.get('scope') == scope and facts.get('scope_grain') == 'building_work_package'
                 and type(facts.get('selected_scaffold_kit_ref')) is dict and 'cashflow_result' in facts
                 and (facts.get('status') == 'evaluated' and type(facts['cashflow_result']) is dict
                      or facts.get('status') == 'waiting' and facts['cashflow_result'] is None),
                 'REVIEWED_COMPACT_SCAFFOLD_RESULT_REQUIRED')
        else:
            identity, binding, task = (facts.get(key) for key in ('identity', 'binding', 'task_ref'))
            need(set(facts) == {'identity', 'binding', 'task_ref'} and type(identity) is dict
                 and identity.get('schema_version') == 'mas-building-facade-schedule-binding/1.0'
                 and identity.get('scope') == scope and digest(identity) == pin
                 and type(binding) is dict and all(binding.get(key) == value for key, value in identity.items())
                 and type(task) is dict and set(task) == {'preparation_id', 'scope', 'input_sha256'}
                 and task['scope'] == scope and type(task['input_sha256']) is str
                 and len(task['input_sha256']) == 64 and all(c in '0123456789abcdef' for c in task['input_sha256'])
                 and task['preparation_id'] == 'building-scaffold-task:' + task['input_sha256'],
                 'REVIEWED_COMPACT_FACADE_BINDING_RESULT_REQUIRED')
        return
    if storage == REVIEWED_OPTIMIZATION_RESULT_STORAGE_FORMAT:
        need(scope.get('schema_version') == 'mas-canonical-assessment-scope/1.0',
             'REVIEWED_COMPACT_RESULT_SCOPE_REQUIRED')
        return
    need(facts.get('scope') == scope and scope.get('schema_version') == 'mas-canonical-assessment-scope/1.0',
         'REVIEWED_COMPACT_RESULT_SCOPE_REQUIRED')
    schema = facts.get('schema_version')
    if storage == REVIEWED_PARENT_STORAGE_FORMAT:
        need(schema == 'mas-canonical-assessment-result/1.0'
             and preparation_id == 'canonical-assessment-preparation:' + pin
             and set(facts) - {'calculation_scope'} == {'schema_version','scope','execution_path','agent_calls',
                 'LLM_calls','formal_search_runtime_enabled','domain_result_refs','domain_input_sha256','slot_ids'}
             and facts.get('calculation_scope','provisional_early_screening') == 'provisional_early_screening'
             and facts['formal_search_runtime_enabled'] is False and type(facts['LLM_calls']) is int and facts['LLM_calls'] == 0
             and facts.get('execution_path') in ('Path_A','Path_B')
             and type(facts.get('domain_result_refs')) is dict and set(facts['domain_result_refs']) == {'ENV','ECO'}
             and type(facts.get('domain_input_sha256')) is dict and set(facts['domain_input_sha256']) == {'ENV','ECO'}
             and type(facts.get('slot_ids')) is list and bool(facts['slot_ids'])
             and all(type(slot) is str and bool(slot) for slot in facts['slot_ids'])
             and len(set(facts['slot_ids'])) == len(facts['slot_ids']), 'REVIEWED_DOMAIN_REFERENCE_PARENT_FIELDS_REQUIRED')
    elif schema == 'mas-canonical-domain-result/1.0':
        domain = facts.get('domain')
        need(domain in ('ENV', 'ECO') and facts.get('consumed_input_sha256') == pin
             and preparation_id == f'canonical-domain:{domain}:{pin}', 'REVIEWED_COMPACT_DOMAIN_RESULT_INPUT_REQUIRED')
    elif schema in _REFERENCE_METHODS:
        need(preparation_id == 'gwp-reference:' + pin and type(facts.get('resolved_reference_inputs')) is dict
             and facts['resolved_reference_inputs'].get('scope') == scope
             and facts['resolved_reference_inputs'].get('schema_version') == schema,
             'REVIEWED_COMPACT_RANGE_RESULT_INPUT_REQUIRED')
    else:
        need(schema == 'mas-canonical-assessment-result/1.0'
             and preparation_id == 'canonical-assessment-preparation:' + pin,
             'REVIEWED_COMPACT_ASSESSMENT_RESULT_INPUT_REQUIRED')


def _verify_reviewed_optimization_result_input(result, preparation_id, prepared):
    if result.get('storage_format') != REVIEWED_OPTIMIZATION_RESULT_STORAGE_FORMAT:
        return
    need(type(prepared) is dict, 'REVIEWED_OPTIMIZATION_ORIGINAL_INPUT_REQUIRED')
    facts, scope, pin = result['facts'], result['scope'], result['input_sha256']
    schema = facts.get('schema_version')
    if schema == 'mas-component-initial-installation-objective/1.0':
        need(preparation_id == 'canonical-initial-installation:' + pin
             and prepared.get('schema_version') == 'mas-canonical-initial-installation-objective-input/1.0'
             and digest(prepared) == pin and prepared['scope'] == facts.get('scope') == scope
             and facts.get('consumed_input_sha256') == pin
             and facts.get('objective_definition_ref') == prepared['objective_definition_ref']
             and facts.get('expected_slot_ids') == sorted(prepared['expected_slot_ids']),
             'REVIEWED_OPTIMIZATION_INITIAL_INPUT_CHANGED')
        return

    code = 'REVIEWED_OPTIMIZATION_BATCH_INPUT_CHANGED'
    request = facts.get('batch_id')
    initial = schema == 'mas-canonical-optimization-batch-result/1.1'
    need((initial or schema == 'mas-canonical-optimization-batch-result/1.0')
         and type(request) is str and request and preparation_id == 'canonical-optimization-batch:' + request
         and prepared.get('parent_current', {}).get('scope') == scope
         and facts.get('original_store_persisted') is True, code)
    if prepared.get('schema_version') == 'mas-canonical-optimization-batch-input/1.0':
        need(digest(prepared) == pin and prepared['request_id'] == request, code)
        command = {field:prepared[field] for field in ('request_id', 'input_bundle', 'candidates')}
        expected = {'input_sha256':digest(command['input_bundle']),
                    'candidate_keys':[row['candidate_key'] for row in command['candidates']],
                    'original_command_sha256':digest(command)}
        if initial:
            expected['objective_definition_ref'] = command['input_bundle']['objective_definition_ref']
    else:
        need(prepared.get('schema_version') == 'mas-canonical-optimization-batch-input/1.1'
             and prepared.get('legacy_logical_batch_sha256') == pin and prepared.get('batch_id') == request, code)
        expected = {field:prepared[field] for field in ('input_sha256', 'candidate_keys', 'original_command_sha256')}
        if initial:
            expected['objective_definition_ref'] = prepared['objective_definition_ref']
    candidate_keys = expected['candidate_keys']
    rows = facts.get('assessments')
    need(all(facts.get(field) == value for field,value in expected.items())
         and type(candidate_keys) is list and 0 < len(candidate_keys) <= 64
         and all(_is_archive_sha256(key) for key in candidate_keys) and len(set(candidate_keys)) == len(candidate_keys)
         and _is_archive_sha256(expected['input_sha256']) and _is_archive_sha256(expected['original_command_sha256'])
         and type(rows) is list and len(rows) == len(candidate_keys)
         and all(type(row) is dict and row.get('candidate_key') == key
                 and row.get('input_sha256') == expected['input_sha256']
                 and row.get('component_instance_id') == scope['component_instance_id']
                 and (not initial or row.get('objective_definition_ref') == expected['objective_definition_ref'])
                 for row,key in zip(rows,candidate_keys)), code)


def _native_scientific_operands(observation):
    """Same narrow component comparison as the original model adapter."""
    from copy import deepcopy
    value = {key:deepcopy(item) for key,item in observation.items() if key!='observed_at_utc'}
    for phase in ('state_before', 'state_after'):
        observed = value.get(phase, {})
        observed.pop('is_modified', None)
        state = observed.get('state', {})
        for key in ('document_number_of_saves', 'document_version_guid'):
            state.pop(key, None)
    return value


def _reused_native_observation(prepared, source, source_ref, before, after):
    """Follow the frozen capture's source, never another native representation."""
    capture = prepared['capture']
    native = capture.get('assessment_native_inputs')
    field = 'native_observation'
    if native is not None:
        ref = native.get('native_observation_ref') or {}
        parts = str(ref.get('json_pointer', '')).split('/')
        need(len(parts) == 4 and parts[:2] == ['', 'objects']
             and parts[2].isascii() and parts[2].isdigit()
             and str(int(parts[2])) == parts[2]
             and parts[3] in ('native_observation', 'optimization_native_observation'),
             'MODEL_REUSE_NATIVE_OBSERVATION_POINTER')
        index, field = int(parts[2]), parts[3]
        need(index < len(source['objects']) and source['objects'][index] == before
             and native.get('accepted_model_ref') == source_ref
             and capture.get('accepted_model_ref') == source_ref
             and ref.get('accepted_model_ref') == source_ref
             and native.get('component_instance_id') == before['instance_id']
             and native.get('component_category') == before['component_id'],
             'MODEL_REUSE_NATIVE_OBSERVATION_SOURCE_JOIN')
        original = before.get(field)
        need(type(original) is dict and digest(original) == ref.get('sha256')
             == native.get('native_observation_sha256'),
             'MODEL_REUSE_NATIVE_OBSERVATION_SOURCE_HASH')
    else:
        need(capture.get('schema_version') not in ('mas-canonical-component-native-capture/1.1',
                                                 'mas-canonical-component-native-capture/1.2'),
             'MODEL_REUSE_NATIVE_OBSERVATION_REF_REQUIRED')
    need(type(before.get(field)) is dict and type(after.get(field)) is dict
         and canonical(capture['observation']) == canonical(before[field]),
         'MODEL_REUSE_CAPTURE_OBSERVATION_SOURCE_CHANGED')
    return field


def model_run_scope(model):
    from ntpath import normcase, normpath
    selection = model.get('selection_scope') or {}
    kind = selection.get('kind')
    observation = (model.get('source_packet') or {}).get('observation', {})
    document = observation.get('document_after') or observation.get('document') or {}
    scope = model.get('scope') or {}
    if (kind not in ('entire_building', 'selected_elements') or not document.get('path')
            or not document.get('unique_id') or document['unique_id'] != scope.get('native_document_unique_id')
            or not scope.get('project_id')):
        return None
    identity = [scope['project_id'], document['unique_id'], normcase(normpath(document['path'])), kind]
    if kind == 'selected_elements':
        members = selection.get('instance_ids')
        if not members:
            return None
        identity.extend([sorted(selection.get('original_selected_ids', members)), sorted(members)])
    return digest(identity)


def _model_reuse_operands(obj):
    return digest({key:obj.get(key) for key in _MODEL_OBJECT_OPERANDS})


def _attach_closed_existing_no_ddl(owner):
    """Private original constructor attachment; no __init__, DDL or UPDATE."""
    import sys
    import types
    from .application import Store
    need(type(owner) is Store, "CLOSED_EXISTING_NAMESPACE_OWNER_CLASS")
    frame = sys._getframe(1)
    module = sys.modules.get("mas_installed_product.backend.application")
    need(type(module) is types.ModuleType and vars(module).get("Store") is Store and
            frame.f_code is Store._open_closed_existing_no_ddl.__code__ and
            frame.f_globals is vars(module) and type(frame.f_back) is types.FrameType and
            frame.f_back.f_code is Store.__init__.__code__ and
            frame.f_back.f_globals is vars(module),
            "CLOSED_EXISTING_NAMESPACE_FIXED_CONSTRUCTOR_CALLER")
    retained = vars(owner).get("_closed_existing_no_ddl_resources")
    need(type(retained) is tuple and len(retained) == 5 and
            retained[0] is owner._db and retained[1] is owner._mutex and
            retained[2] is owner._lock and retained[3] is owner._production_custody and
            owner._db is not None and owner._lock is not None and
            owner._owned_resource_closes[0]["resource"] is owner._db and
            owner._owned_resource_closes[1]["resource"] is owner._lock and
            owner._production_custody["initialization"] == "existing_only",
            "CLOSED_EXISTING_NAMESPACE_SAME_ORIGINAL_RESOURCES")
    with owner._mutex:
        previous = vars(owner).get("_reviewed_material_namespace")
        if previous is not None:
            need(type(previous) is ReviewedMaterialStore and vars(previous).get("owner") is owner,
                    "CLOSED_EXISTING_NAMESPACE_ORIGINAL_ASSOCIATION")
            return previous
        # The authenticated Source class is attached to the acquired original
        # owner; this mechanical namespace object is not an accepted Root input.
        result = object.__new__(ReviewedMaterialStore)
        result.owner = owner
        owner._reviewed_material_namespace = result
        return result



def attach_existing(owner):
    with owner._mutex:
        if hasattr(owner, "_reviewed_material_namespace"):
            return owner._reviewed_material_namespace
        found = {r[0] for r in owner._db.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name IN (?,?,?)", TABLES).fetchall()}
        if not found:
            return None
        need(found == set(TABLES), "REVIEWED_NAMESPACE_INCOMPLETE")
        result = ReviewedMaterialStore(owner, existing=True)
        owner._reviewed_material_namespace = result
        return result


def namespace(owner):
    with owner._mutex:
        result = attach_existing(owner)
        if result is None:
            result = ReviewedMaterialStore(owner)
            owner._reviewed_material_namespace = result
        return result


_eco_ref_CAPABILITY = 'mas-reviewed-eco-preparation-parent-ref/1.0'
_eco_ref_PARENT_FIELDS = ('lifecycle_cost_input', 'project_context', 'scenario', 'project_economic_profile')
_eco_ref_OPTIONAL_PARENT_FIELDS = ('model_run_scope_sha256', 'ECO_dependency_semantics', 'ECO_attribution_version',
                          'building_scaffold_preparation_gaps', 'building_scaffold_scope_status')
_eco_ref_RULES = {
    'initial_service_eligibility_version': 'mas-provisional-initial-installed-service-consumption/1.0',
    'lifecycle_scope_rule_version': 'mas-shared-building-scaffold-scope/1.1',
}


def _eco_ref_eco_projection_v1(parent, fields):
    """Storage-format decoder. These historical keys are part of the format."""
    def operands(slot):
        source = slot.get('source_evidence')
        if source and type(source) is not list:
            source = [source]
        return {'slot_id': slot['slot_id'], 'ECO': slot['ECO'], 'native_quantity': slot['native_quantity'],
                'replacement_schedule': slot['ENV_input']['replacement_schedule'],
                **{key: slot[key] for key in ('candidate_source_key', 'candidate_lifecycle') if slot.get(key)},
                **({'source_evidence': source} if source else {})}

    slots = []
    for slot in parent['slots']:
        value = operands(slot)
        pool = slot.get('candidate_pool')
        if pool:
            value['candidate_pool'] = {'pool_ref': pool['pool_ref'], 'members': [operands(row) for row in pool['members']]}
        slots.append(value)
    return {'schema_version': 'mas-canonical-domain-input/1.0', 'scope': parent['scope'], 'domain': 'ECO',
            'ENV_context': None, 'slots': slots, **{key: parent.get(key) for key in _eco_ref_PARENT_FIELDS},
            'project_economic_gap_codes': parent.get('project_economic_gap_codes', []),
            **{key: _eco_ref_RULES[key] if key in _eco_ref_RULES else parent[key] for key in fields}}


def _eco_ref_prepare_reference(namespace, request_id, scope, input_sha, raw, parent_ref):
    """Validate a physical reference before the original preparation INSERT."""
    document = decode(raw)
    fields = sorted(set(document).intersection((*_eco_ref_OPTIONAL_PARENT_FIELDS, *_eco_ref_RULES)))
    physical = canonical({'schema_version': _eco_ref_CAPABILITY, 'parent_ref': parent_ref, 'fields': fields})
    original = _eco_ref_restore_reference(namespace, request_id, scope, input_sha, physical)
    need(original == raw, 'REVIEWED_ECO_PREPARATION_EXACT_ORIGINAL_BYTES_CHANGED')
    return physical


def _eco_ref_restore_reference(namespace, request_id, scope, input_sha, physical):
    value = decode(physical)
    code = 'REVIEWED_ECO_PREPARATION_EXACT_PARENT_REQUIRED'
    need(type(value) is dict and set(value) == {'schema_version', 'parent_ref', 'fields'}
                 and value['schema_version'] == _eco_ref_CAPABILITY and canonical(value) == physical
                 and request_id == 'canonical-domain:ECO:' + input_sha, code)
    ref, fields = value['parent_ref'], value['fields']
    need(type(ref) is dict and set(ref) == {'preparation_id', 'scope', 'input_sha256'}
                 and ref['scope'] == scope and type(ref['input_sha256']) is str
                 and ref['preparation_id'] == 'canonical-assessment-preparation:' + ref['input_sha256']
                 and type(fields) is list and all(type(key) is str for key in fields)
                 and fields == sorted(set(fields)) and set(fields) <= set(_eco_ref_OPTIONAL_PARENT_FIELDS) | _eco_ref_RULES.keys(), code)
    pin = ref['input_sha256']
    operand = namespace.preparation(ref['preparation_id'], scope, pin)
    need(type(operand) is dict and operand.get('schema_version') == 'mas-canonical-scientific-input/1.0'
                 and operand.get('scope') == scope and digest(operand) == pin, code)
    raw = canonical(_eco_ref_eco_projection_v1(operand, fields))
    need(sha(raw) == input_sha, 'REVIEWED_ECO_PREPARATION_EXACT_ORIGINAL_BYTES_CHANGED')
    return raw


ECO_PARENT_STORAGE_FORMAT = _eco_ref_CAPABILITY


class ReviewedMaterialStore:
    def _purge_run_journals_in_transaction(self, clear_request_id):
        """Compact workflow receipts before removing assessment and optimization journals.

        Call on the original serial owner after reserving an idle clear. The
        scientific journal kinds are closed; callers cannot select arbitrary Store records.
        """
        db = self.owner._db
        need(db.in_transaction, 'RUN_HISTORY_ORIGINAL_TRANSACTION_REQUIRED')
        operations = canonical(['eight_agent_runtime_r1_create', 'eight_agent_runtime_r1_append',
            'material_pipeline_r1_optimization_create', 'material_pipeline_r1_optimization_append']).decode()
        kinds = canonical(['eight_agent_runtime_r1_run_binding', 'eight_agent_runtime_r1_run_revision',
            'eight_agent_runtime_r1_run_event', 'eight_agent_runtime_r1_publication_tail',
            'material_pipeline_r1_optimization_binding', 'material_pipeline_r1_optimization_revision',
            'material_pipeline_r1_optimization_event', 'optimization_tip']).decode()
        count = 0
        for scope, operation, key, request, response in db.execute(
                'SELECT scope,op,key,request,response FROM operations '
                'WHERE op IN (SELECT value FROM json_each(?))', (operations,)):
            receipt = canonical({'schema_version': 'mas-cleared-workflow-operation/1.0',
                'clear_request_id': clear_request_id, 'operation': operation, 'request_id': key,
                'request_sha256': sha(request), 'response_sha256': sha(response)})
            db.execute('INSERT INTO records VALUES(?,?,?,?,?)', (scope, 'mas_cleared_workflow_operation_v1',
                digest([clear_request_id, operation, key]), receipt, sha(receipt)))
            count += 1
        removed = db.execute('DELETE FROM operations WHERE op IN (SELECT value FROM json_each(?))',
                             (operations,)).rowcount
        need(count == removed, 'RUN_HISTORY_WORKFLOW_OPERATIONS_CHANGED')
        rows = db.execute("DELETE FROM records WHERE (CASE WHEN instr(kind,':')=0 THEN kind "
                          "ELSE substr(kind,1,instr(kind,':')-1) END) IN "
                          "(SELECT value FROM json_each(?))", (kinds,)).rowcount
        index_count = 0
        if db.execute("SELECT 1 FROM sqlite_master WHERE type='table' "
                      "AND name='mas_optimization_revisions_v1'").fetchone():
            index_count = db.execute('DELETE FROM mas_optimization_revisions_v1').rowcount
        return {'workflow_receipts': count, 'journal_rows_removed': rows,
                'optimization_index_rows_removed': index_count}

    def _purge_scientific_inputs_in_transaction(self, clear_request_id):
        """Retire run inputs, derived range data and settled results together.

        Building measurements, material choices, accepted native snapshots and
        saved scenario preparations have an independent lifetime in this table.
        The caller settles pending work and resets its model heads in this transaction.
        """
        db = self.owner._db
        need(db.in_transaction, 'RUN_HISTORY_ORIGINAL_TRANSACTION_REQUIRED')
        run_inputs = ('canonical-assessment-preparation', 'canonical-domain',
            'canonical-initial-installation', 'canonical-pool-lcc-task', 'model-analysis-intent',
            'building-scaffold-task', 'gwp-reference', 'agent-candidate-request',
            'agent-candidate-response', 'component-optimization-parent', 'external-wall-example-input',
            'canonical-optimization-option', 'canonical-optimization-candidate',
            'canonical-optimization-batch', 'canonical-optimization-observation')
        # A terminal partial-batch receipt uses the batch preparation ID plus
        # ":terminal". Compare only the first segment for both.
        where = 'substr(id,1,instr(id,\':\')-1) IN (SELECT value FROM json_each(?))'
        args = (canonical(run_inputs).decode(),)
        ids = [row[0] for row in db.execute(
            'SELECT id FROM reviewed_material_preparations WHERE ' + where, args)]
        results = {row[0] for row in db.execute(
            'SELECT result_id FROM reviewed_material_jobs WHERE result_id IS NOT NULL '
            'AND prep IN (SELECT value FROM json_each(?))', (canonical(ids).decode(),))}
        ranges = self.reviewed_range_collection_retirement(results)
        result = self._purge_settled_jobs_in_transaction(clear_request_id, ids)
        result['run_preparations_removed'] = db.execute(
            'DELETE FROM reviewed_material_preparations WHERE ' + where, args).rowcount
        need(result['run_preparations_removed'] == len(ids), 'RUN_HISTORY_PREPARATIONS_CHANGED')
        result['range_collections_removed'] = db.executemany(
            'DELETE FROM records WHERE scope=? AND kind=? AND id=?',
            ranges['archive_collection_candidates']).rowcount
        need(result['range_collections_removed'] == len(ranges['archive_collection_candidates']),
             'RUN_HISTORY_RANGE_COLLECTION_CHANGED')
        return result

    def _reset_model_results_in_transaction(self, clear_request_id):
        """Keep each active and parked native model, with a fresh result-free selection."""
        db = self.owner._db
        need(db.in_transaction, 'RUN_HISTORY_ORIGINAL_TRANSACTION_REQUIRED')
        sessions = {}
        for raw, in db.execute('SELECT DISTINCT payload FROM records WHERE kind=?', (_MODEL_HEAD,)):
            session = decode(raw)['session']
            key = self._assessment_session_key(session)
            if key not in sessions:
                current = self._model_head(session, for_write=True, locator_only=True)
                sessions[key] = (session, current['value']['accepted_model_ref'], [])
        for raw, in db.execute('SELECT payload FROM records WHERE kind=?', (_MODEL_DOCUMENT_CURRENT,)):
            ref = decode(raw)['ref']
            pointer = self._current_model_snapshot_pointer(ref['scope'])
            session = {k: ref['scope'][k] for k in _MODEL_DOCUMENT_FIELDS if k != 'native_document_unique_id'}
            key = self._assessment_session_key(session)
            need(key in sessions, 'RUN_HISTORY_DOCUMENT_HEAD_MISSING')
            if pointer['parked_head_ref'] is not None:
                self._parked_model_snapshot_head(session, pointer)
                sessions[key][2].append(pointer)
            else:
                need(ref == sessions[key][1], 'RUN_HISTORY_CURRENT_DOCUMENT_CHANGED')

        db.execute('DELETE FROM records WHERE kind IN (SELECT value FROM json_each(?)) OR kind GLOB ?',
            (canonical([_MODEL_HEAD, _MODEL_DELTA, _MODEL_TAIL, _MODEL_SELECTION_BINDINGS,
                _ASSESSMENT_HEAD, _ASSESSMENT_DELTA, _ASSESSMENT_TAIL, _ASSESSMENT_UID, _ASSESSMENT_HASH,
                _ASSESSMENT_SEEN, _PUBLICATION_MANIFEST, _PUBLICATION_COMPONENT, _PUBLICATION_COMPONENT_SUMMARY,
                _PUBLICATION_DETAIL, _PUBLICATION_GEOMETRY]).decode(), _MODEL_DELTA + '_*'))
        for key, (session, active_ref, parked) in sessions.items():
            previous = None
            for pointer in parked:
                ref = pointer['ref']
                self._append_model_delta(key, session, previous, 'select', model_ref=ref)
                previous = self._model_head(session, for_write=True, locator_only=True)
                locator = self._model_ordinal(previous['delta_ordinal']) + ':' + previous['head_sha256']
                self._write_model_snapshot_pointer(self._model_document_key(ref['scope']),
                                                   {**pointer, 'parked_head_ref': locator})
            self._append_model_delta(key, session, previous, 'select', model_ref=active_ref)
            head = self._model_head(session, verified_model_ref=active_ref)
            need(head['value']['accepted_model_ref'] == active_ref and not head['value'].get('component_inputs')
                 and not head['value'].get('reference_results') and not head['value'].get('analysis_intent_ref'),
                 'RUN_HISTORY_NATIVE_SNAPSHOT_READBACK_FAILED')
            generation = {'schema_version': ANALYSIS_GENERATION_SCHEMA, 'session': session,
                'maintenance_operation_id': clear_request_id, 'accepted_model_ref': active_ref,
                'predecessor_generation_sha256': _read_analysis_generation(db, key, session),
                'selection_sha256': digest(active_ref), 'checkpoint_sha256': head['head_sha256']}
            epoch = _publish_analysis_generation(self, session, generation)
            raw = canonical(epoch)
            db.execute("INSERT INTO records VALUES(?, 'mas_run_history_clear_epoch_v1','current',?,?) "
                       "ON CONFLICT(scope,kind,id) DO UPDATE SET payload=excluded.payload,state=excluded.state",
                       (key,raw,sha(raw)))
        return len(sessions)

    def _purge_settled_jobs_in_transaction(self, clear_request_id, preparation_ids):
        """Remove the selected scientific jobs during the Owner's history transaction.

        Keep a small receipt per original Start. Never copy a sealed result or its
        operands into a receipt. Project inputs and model snapshots have a separate
        lifetime and are not owned by this step.
        """
        db = self.owner._db
        need(db.in_transaction, 'RUN_HISTORY_ORIGINAL_TRANSACTION_REQUIRED')
        need(isinstance(clear_request_id, str) and len(clear_request_id) == 32 and
             all(c in '0123456789abcdef' for c in clear_request_id), 'RUN_HISTORY_CLEAR_REQUEST_ID_REQUIRED')
        targets = canonical(sorted(set(preparation_ids))).decode('utf-8')
        jobs = db.execute(
            'SELECT j.id,j.prep,j.state,j.result_id,j.sha,p.scope,p.input_sha '
            'FROM reviewed_material_jobs j JOIN reviewed_material_preparations p ON p.id=j.prep '
            'WHERE j.prep IN (SELECT value FROM json_each(?)) ORDER BY j.id', (targets,)).fetchall()
        need(all(row[2] in ('COMPLETED', 'FAILED', 'INTERRUPTED') for row in jobs),
             'RUN_HISTORY_HAS_UNSETTLED_JOB')
        receipts = 0
        for job, prep, state, result, checksum, scope, input_sha in jobs:
            operations = db.execute('SELECT id,request FROM reviewed_material_operations WHERE job=?',
                                    (job,)).fetchall()
            need(bool(operations), 'RUN_HISTORY_ORIGINAL_START_MISSING')
            for operation, request in operations:
                body = canonical({'schema_version': 'mas-cleared-scientific-operation/1.0',
                    'clear_request_id': clear_request_id, 'operation_id': operation,
                    'request_sha256': sha(request), 'job_id': job,
                    'preparation_id': prep, 'input_sha256': input_sha, 'state': state,
                    'result_id': result, 'sealed_sha256': checksum})
                db.execute('INSERT INTO records(scope,kind,id,payload,state) VALUES(?,?,?,?,?)',
                           (decode(scope)['project_id'], 'mas_cleared_scientific_operation_v1',
                            digest([clear_request_id, operation]), body, sha(body)))
            receipts += len(operations)
            db.execute('DELETE FROM reviewed_material_operations WHERE job=?', (job,))
            db.execute('DELETE FROM reviewed_material_jobs WHERE id=?', (job,))
        return {'jobs_removed': len(jobs), 'operation_receipts': receipts}

    archived_restore_error = ArchivedOriginalRestoreRequired

    def require_online_archive_identity(self, kind, identity, *, scope):
        """Role extension uses the already bound original namespace and mutex."""
        with self.owner._mutex:
            _require_online_archive_identity(self.owner._db, kind, identity, scope=scope)

    def read_retired_role_publication(self, scope, run_id, *, archive_ref):
        """Point-read publication evidence on the existing original Store only."""
        with self.owner._mutex:
            return _read_retired_role_publication(self.owner._db, scope, run_id, archive_ref)

    def current_analysis_generation(self, session):
        with self.owner._mutex:
            return _read_analysis_generation(self.owner._db, self._assessment_session_key(session), session)

    def current_clear_generation(self, session):
        """A clear starts a fresh Path A as well as Path B; older maintenance was Path B only."""
        with self.owner._mutex:
            key = self._assessment_session_key(session)
            row = self.owner._db.execute("SELECT payload,state FROM records WHERE scope=? AND "
                "kind='mas_run_history_clear_epoch_v1' AND id='current'", (key,)).fetchone()
            if row is None:
                return None
            epoch = decode(row[0])
            need(sha(row[0]) == row[1] and _is_archive_sha256(epoch), 'RUN_HISTORY_CLEAR_EPOCH_CHANGED')
            return epoch

    def validate_analysis_generation(self, session, generation):
        """Validate the exact maintenance generation for a new Path B request."""
        need(generation == self.current_analysis_generation(session), 'ORIGINAL_ANALYSIS_GENERATION_NOT_CURRENT')

    def present_role_run_ids(self, scope, run_kind, encoded_ids):
        with self.owner._mutex:
            rows = self.owner._db.execute('SELECT id FROM records WHERE scope=? AND kind IN (?,?) AND id IN '
                '(SELECT value FROM json_each(?))', (scope, run_kind, _ARCHIVE_ALIAS_KIND + 'role_run', encoded_ids))
            return {identity for (identity,) in rows}

    def __init__(self, owner, *, existing=False):
        self.owner = owner
        with owner._transaction():
            if not existing:
                owner._db.execute("CREATE TABLE reviewed_material_preparations (id TEXT PRIMARY KEY, scope BLOB NOT NULL, input_sha TEXT NOT NULL, payload BLOB NOT NULL, payload_sha TEXT NOT NULL)")
                owner._db.execute("CREATE TABLE reviewed_material_jobs (id TEXT PRIMARY KEY, prep TEXT NOT NULL UNIQUE, state TEXT NOT NULL, result_id TEXT UNIQUE, payload BLOB, sha TEXT)")
                owner._db.execute("CREATE TABLE reviewed_material_operations (id TEXT PRIMARY KEY, request BLOB NOT NULL, job TEXT NOT NULL)")
            # Exactly once per owner attachment, including process restart.
            interrupted = owner._db.execute(
                "SELECT p.scope FROM reviewed_material_jobs j JOIN reviewed_material_preparations p ON p.id=j.prep WHERE j.state='RUNNING'"
            ).fetchall()
            owner._db.execute("UPDATE reviewed_material_jobs SET state='INTERRUPTED' WHERE state='RUNNING'")
            for (raw_scope,) in interrupted:
                self.mark_model_publication_change(decode(raw_scope))

    def check_storage_capacity(self, payload_bytes=0):
        """Read-only admission on the original connection and actual database volume.

        This is a bounded write estimate, not a promise that a later commit succeeds.
        Terminal settlement remains callable when admission rejects new work.
        """
        import errno
        import shutil
        need(type(payload_bytes) is int and payload_bytes >= 0, 'STORE_WRITE_SIZE_INVALID')
        with self.owner._mutex:
            db = self.owner._db
            need(db is not None, 'STORE_CLOSED')
            page = db.execute('PRAGMA page_size').fetchone()[0]
            count = db.execute('PRAGMA page_count').fetchone()[0]
            maximum = db.execute('PRAGMA max_page_count').fetchone()[0]
            free = db.execute('PRAGMA freelist_count').fetchone()[0]
            reserve = max(16 * page, 2 * payload_bytes + 16 * page)
            if (maximum - count + free) * page < reserve:
                raise OSError(errno.ENOSPC, 'STORE_SQLITE_CAPACITY_INSUFFICIENT')
            if shutil.disk_usage(self.owner.path.parent).free < reserve:
                raise OSError(errno.ENOSPC, 'STORE_VOLUME_CAPACITY_INSUFFICIENT')
            return {'required_bytes': reserve, 'payload_bytes': payload_bytes}

    def prepare(self, request_id, scope, input_sha, bundle, *, storage_format=None, eco_parent_ref=None):
        need(type(bundle) is not dict or bundle.get('schema_version') not in
             (MODEL_SNAPSHOT_STORAGE_FORMAT, LCC_OPERANDS_STORAGE_FORMAT, _eco_ref_CAPABILITY),
             'MODEL_CURRENT_SNAPSHOT_ORIGINAL_PUBLISH_REQUIRED')
        raw = canonical(bundle)
        with self.owner._transaction():
            if eco_parent_ref is not None:
                need(storage_format == _eco_ref_CAPABILITY and sha(raw) == input_sha,
                     'REVIEWED_ECO_PREPARATION_FORMAT_REQUIRED')
                physical = _eco_ref_prepare_reference(self, request_id, scope, input_sha, raw, eco_parent_ref)
                self._prepare_in_original_transaction(request_id, scope, input_sha, raw, physical=physical)
            elif storage_format is not None:
                need(storage_format == LCC_OPERANDS_STORAGE_FORMAT and sha(raw) == input_sha,
                     'REVIEWED_EXACT_LCC_OPERANDS_STORAGE_FORMAT_REQUIRED')
                physical = self._factor_lcc_operands(request_id, scope, input_sha, bundle)
                self._prepare_in_original_transaction(request_id, scope, input_sha, raw, physical=physical)
            else:
                self._prepare_in_original_transaction(request_id, scope, input_sha, raw)
        return {"preparation_id": request_id, "scope": scope, "input_sha256": input_sha, "state": "PREPARED"}

    def _lcc_original_operands(self, request_id, scope, input_sha, bundle):
        need(type(bundle) is dict, 'REVIEWED_LCC_OPERANDS_PHYSICAL_FORMAT_REQUIRED')
        schema = bundle.get('schema_version')
        component = request_id == 'canonical-assessment-preparation:' + input_sha
        need(type(scope) is dict and scope.get('schema_version') == 'mas-canonical-assessment-scope/1.0'
             and canonical(bundle['scope']) == canonical(scope) and
             (component and schema == 'mas-canonical-scientific-input/1.0' or
              request_id == 'canonical-domain:ECO:' + input_sha and schema == 'mas-canonical-domain-input/1.0'
              and bundle['domain'] == 'ECO'), 'REVIEWED_LCC_OPERANDS_EXACT_PREPARATION_SCOPE')
        lifecycle = bundle['lifecycle_cost_input']
        binding = lifecycle['source_binding']
        ref = binding['original_preparation']
        need(type(ref) is dict and set(ref) == {'preparation_id','scope','input_sha256'}
             and canonical(ref['scope']) == canonical(scope)
             and _is_archive_sha256(ref['input_sha256'])
             and ref['preparation_id'] == 'canonical-pool-lcc-task:' + ref['input_sha256']
             and binding['kind'] == 'original_shared_pool_task'
             and bundle['scenario']['lifecycle_pool_task_input_ref'] == ref,
             'REVIEWED_LCC_OPERANDS_EXACT_ORIGINAL_TASK_REQUIRED')
        task = self.preparation(ref['preparation_id'], scope, ref['input_sha256'])
        need(type(task) is dict
             and task.get('schema_version') == 'mas-canonical-lcc-pool-task-input/1.0'
             and canonical(task['scope']) == canonical(scope) and digest(task) == ref['input_sha256']
             and task['consumed_dependencies_sha256'] == binding['consumed_dependencies_sha256']
             and canonical(task['lifecycle_cost_input']['assessment_scope']) == canonical(scope),
             'REVIEWED_LCC_OPERANDS_ORIGINAL_TASK_CHANGED')
        operands = task['lifecycle_cost_input']['operands']
        need(type(operands) is dict, 'REVIEWED_LCC_OPERANDS_ORIGINAL_TASK_CHANGED')
        return operands

    def _factor_lcc_operands(self, request_id, scope, input_sha, bundle):
        lifecycle = bundle.get('lifecycle_cost_input') or {}
        if (lifecycle.get('source_binding') or {}).get('kind') != 'original_shared_pool_task':
            return None
        operands = self._lcc_original_operands(request_id, scope, input_sha, bundle)
        if canonical(lifecycle['operands']) != canonical(operands):
            return None  # Explicit scenario derivatives can hold their own distinct operands.
        logical = {**bundle, 'lifecycle_cost_input': {key: value for key,value in lifecycle.items() if key != 'operands'}}
        return canonical({'schema_version': LCC_OPERANDS_STORAGE_FORMAT, 'preparation': logical})

    def _restore_lcc_operands(self, request_id, scope, input_sha, value, raw):
        need(set(value) == {'schema_version','preparation'} and canonical(value) == raw,
             'REVIEWED_LCC_OPERANDS_PHYSICAL_FORMAT_REQUIRED')
        bundle = value['preparation']
        lifecycle = bundle.get('lifecycle_cost_input') if type(bundle) is dict else None
        need(type(lifecycle) is dict and 'operands' not in lifecycle, 'REVIEWED_LCC_OPERANDS_PHYSICAL_FORMAT_REQUIRED')
        try:
            lifecycle['operands'] = self._lcc_original_operands(request_id, scope, input_sha, bundle)
        except (KeyError, TypeError) as error:
            raise ValueError('REVIEWED_LCC_OPERANDS_PHYSICAL_FORMAT_REQUIRED') from error
        need(digest(bundle) == input_sha, 'REVIEWED_LCC_OPERANDS_LOGICAL_INPUT_CHANGED')
        return bundle

    def _original_raw_binding(self, request_id, scope, input_sha):
        need(type(request_id) is str and request_id,
             "REVIEWED_ORIGINAL_RAW_REQUEST_ID")
        need(type(scope) is dict and set(scope) ==
             {"case_id", "mode_session_id", "component_id", "mode_id", "path_id"} and
             all(type(value) is str and value for value in scope.values()) and
             scope["mode_id"] == "material_mode" and scope["path_id"] == "Path_A",
             "REVIEWED_ORIGINAL_RAW_SCOPE_FIVE")
        need(type(input_sha) is str and len(input_sha) == 64 and
             all(char in "0123456789abcdef" for char in input_sha),
             "REVIEWED_ORIGINAL_RAW_INPUT_SHA256")

    def prepare_original_raw(self, request_id, scope, input_sha, raw):
        """Persist and read back exact bytes on this original owner; no JSON cast."""
        self._original_raw_binding(request_id, scope, input_sha)
        need(type(raw) is bytes and raw and sha(raw) == input_sha,
             "REVIEWED_ORIGINAL_RAW_INPUT_HASH")
        with self.owner._mutex:
            with self.owner._transaction():
                self._prepare_original_raw_in_original_transaction(
                    request_id, scope, input_sha, raw)
            persisted = self.preparation_original_raw(request_id, scope, input_sha)
            need(persisted == raw, "REVIEWED_ORIGINAL_RAW_PREPARE_READBACK")
            return persisted

    def _prepare_original_raw_in_original_transaction(self, request_id, scope, input_sha, raw):
        self._original_raw_binding(request_id, scope, input_sha)
        need(type(raw) is bytes and raw and sha(raw) == input_sha,
             "REVIEWED_ORIGINAL_RAW_INPUT_HASH")
        # The caller owns the existing transaction. Original idempotency/conflict
        # and BLOB tables are reused; there is no second connection or namespace.
        self._prepare_in_original_transaction(request_id, scope, input_sha, raw)

    def preparation_original_raw(self, preparation_id, scope, input_sha):
        self._original_raw_binding(preparation_id, scope, input_sha)
        with self.owner._mutex:
            need(self.owner._db is not None, "STORE_CLOSED")
            row = self.owner._db.execute(
                "SELECT id,scope,input_sha,payload,payload_sha FROM reviewed_material_preparations WHERE id=?",
                (preparation_id,)).fetchone()
            if row is None:
                _require_online_archive_identity(self.owner._db, 'preparation', preparation_id)
            need(type(row) is tuple and len(row) == 5 and row[0] == preparation_id and
                 row[1] == canonical(scope) and row[2] == input_sha,
                 "REVIEWED_ORIGINAL_RAW_PREPARATION_SCOPE")
            need(type(row[3]) is bytes and row[3] and
                 sha(row[3]) == row[4] == input_sha,
                 "REVIEWED_ORIGINAL_RAW_PREPARATION_INTEGRITY")
            return row[3]

    def _prepare_in_original_transaction(self, request_id, scope, input_sha, raw, *, physical=None):
        previous = self.owner._db.execute("SELECT scope,input_sha,payload,payload_sha FROM reviewed_material_preparations WHERE id=?", (request_id,)).fetchone()
        if previous is not None:
            stored_scope, stored_input, stored_raw, stored_sha = previous
            if stored_scope == canonical(scope) and stored_input == input_sha and stored_raw != raw:
                # Old and new callers can retry one identity backed by exact factored bytes.
                if request_id.startswith(('canonical-assessment-preparation:', 'canonical-domain:ECO:')):
                    value = decode(stored_raw)
                    if type(value) is dict and value.get('schema_version') == LCC_OPERANDS_STORAGE_FORMAT:
                        need(sha(stored_raw) == stored_sha, 'REVIEWED_PREPARATION_INTEGRITY')
                        stored_raw = canonical(self._restore_lcc_operands(request_id, scope, input_sha, value, stored_raw))
                    elif type(value) is dict and value.get('schema_version') == _eco_ref_CAPABILITY:
                        need(sha(stored_raw) == stored_sha, 'REVIEWED_PREPARATION_INTEGRITY')
                        stored_raw = _eco_ref_restore_reference(self, request_id, scope, input_sha, stored_raw)
            need((stored_scope, stored_input) == (canonical(scope), input_sha) and
                 stored_raw == raw,
                 'REVIEWED_PREPARE_IDEMPOTENCY_CONFLICT')
        if previous is None:
            self._require_unretired_model_snapshot(request_id, scope, input_sha)
            _require_online_archive_identity(self.owner._db, 'preparation', request_id)
            context_prefix = request_id.partition(':')[0] + ':'
            if context_prefix in ('project-building-quantity:', 'project-assessment-scenario:'):
                from standalone_r1 import runtime_state
                installation = getattr(self.owner, 'initialization_receipt', None)
                if installation is not None and runtime_state.enabled(self.owner._db, installation):
                    value = decode(raw)
                    need(request_id == context_prefix + input_sha == context_prefix + sha(raw)
                         and value['schema_version'] == runtime_state.CONTEXT_PREPARATIONS[context_prefix]
                         and set(scope) == {'project_id', 'assessment_session_id'}
                         and all(value['scope'].get(key) == item for key, item in scope.items()),
                         'SQLITE_RUNTIME_CONTEXT_ORIGINAL_PREPARATION_CHANGED')
                    runtime_state.set_context_preparation(self.owner._db, scope, context_prefix, request_id, input_sha)
            raw = raw if physical is None or len(physical) >= len(raw) else physical
            self.check_storage_capacity(len(raw))
            self.owner._db.execute("INSERT INTO reviewed_material_preparations VALUES (?,?,?,?,?)",
                (request_id, canonical(scope), input_sha, raw, sha(raw)))

    def latest_context_preparation(self, scope, prefix):
        from standalone_r1 import runtime_state
        with self.owner._mutex:
            installation = getattr(self.owner, 'initialization_receipt', None)
            if installation is not None and runtime_state.enabled(self.owner._db, installation):
                row = runtime_state.context_preparation(self.owner._db, scope, prefix)
            else:
                row = self.owner._db.execute(
                    "SELECT id,input_sha FROM reviewed_material_preparations "
                    "WHERE scope=? AND id LIKE ? ORDER BY rowid DESC LIMIT 1",
                    (canonical(scope), prefix + '%')).fetchone()
            return self._read_preparation(row[0], scope, row[1])[0] if row else None

    def preparation(self, preparation_id, scope, input_sha):
        with self.owner._mutex:
            return self._read_preparation(preparation_id, scope, input_sha)[0]

    def _read_preparation(self, preparation_id, scope, input_sha):
        row = self.owner._db.execute("SELECT scope,input_sha,payload,payload_sha FROM reviewed_material_preparations WHERE id=?", (preparation_id,)).fetchone()
        if row is None:
            self._require_unretired_model_snapshot(preparation_id, scope, input_sha)
            _require_online_archive_identity(self.owner._db, 'preparation', preparation_id)
        need(row is not None and row[0] == canonical(scope) and row[1] == input_sha, "REVIEWED_PREPARATION_SCOPE")
        need(type(row[2]) is bytes and sha(row[2]) == row[3], "REVIEWED_PREPARATION_INTEGRITY")
        value = decode(row[2])
        if type(value) is dict and value.get('schema_version') == MODEL_SNAPSHOT_STORAGE_FORMAT:
            need(preparation_id == 'accepted-model-snapshot:' + input_sha,
                 'MODEL_CURRENT_SNAPSHOT_PREPARATION_ID_CHANGED')
            value = self._read_current_model_manifest(scope, input_sha, value)
        elif type(value) is dict and value.get('schema_version') == LCC_OPERANDS_STORAGE_FORMAT:
            need(preparation_id in ('canonical-assessment-preparation:' + input_sha, 'canonical-domain:ECO:' + input_sha),
                 'REVIEWED_LCC_OPERANDS_EXACT_PREPARATION_SCOPE')
            value = self._restore_lcc_operands(preparation_id, scope, input_sha, value, row[2])
        elif type(value) is dict and value.get('schema_version') == _eco_ref_CAPABILITY:
            value = decode(_eco_ref_restore_reference(self, preparation_id, scope, input_sha, row[2]))
        return value, row[3]

    def _model_document_key(self, scope):
        return 'canonical-model-document:' + digest({key:scope[key] for key in _MODEL_DOCUMENT_FIELDS})

    def current_model_snapshot_ref(self, document_scope):
        """Locate the current accepted snapshot of exactly one native document."""
        with self.owner._mutex:
            pointer = self._current_model_snapshot_pointer(document_scope)
            return pointer['ref'] if pointer is not None else None

    def _current_model_snapshot_pointer(self, document_scope):
        key = self._model_document_key(document_scope)
        row = self.owner._db.execute("SELECT payload,state FROM records WHERE scope=? AND kind=? AND id='current'",
                                     (key,_MODEL_DOCUMENT_CURRENT)).fetchone()
        if row is None:
            return None
        pointer = decode(row[0])
        ref = pointer['ref']
        need(row[1] == sha(row[0]) and set(pointer) == {'ref','summary','parked_head_ref'}
             and pointer['summary']['ref'] == ref
             and all(ref['scope'][field] == document_scope[field] for field in _MODEL_DOCUMENT_FIELDS),
             'MODEL_CURRENT_SNAPSHOT_DOCUMENT_POINTER_CHANGED')
        return pointer

    def _write_model_snapshot_pointer(self, key, pointer):
        raw = canonical(pointer)
        self.owner._db.execute("INSERT INTO records VALUES(?,?,'current',?,?) ON CONFLICT(scope,kind,id) "
                               'DO UPDATE SET payload=excluded.payload,state=excluded.state',
                               (key,_MODEL_DOCUMENT_CURRENT,raw,sha(raw)))

    def _park_model_snapshot_head(self, head):
        ref = head['value']['accepted_model_ref']
        pointer = self._current_model_snapshot_pointer(ref['scope'])
        if pointer is None:
            return  # Existing inline legacy rows require the selected migration.
        need(pointer['ref'] == ref and pointer['parked_head_ref'] is None and 'storage_format' in head,
             'MODEL_CURRENT_SNAPSHOT_DOCUMENT_POINTER_CHANGED')
        parked = self._model_ordinal(head['delta_ordinal']) + ':' + head['head_sha256']
        self._write_model_snapshot_pointer(self._model_document_key(ref['scope']), {**pointer,'parked_head_ref':parked})

    def _parked_model_snapshot_head(self, session, pointer):
        key = self._assessment_session_key(session)
        db = self.owner._db
        row = db.execute('SELECT id,payload,state FROM records WHERE scope=? AND kind=? AND id=?',
                         (key,_MODEL_DELTA,pointer['parked_head_ref'])).fetchone()
        need(row is not None, 'MODEL_CURRENT_SNAPSHOT_PARKED_HEAD_REQUIRED')
        tail, tail_sha = self._decode_model_delta(row, session)
        selection, selection_sha = self._model_delta_selection(key,session,tail,tail_sha)
        need(selection['model_ref'] == pointer['ref'], 'MODEL_CURRENT_SNAPSHOT_PARKED_HEAD_CHANGED')
        return {'value':self._model_delta_value(key,session,tail,tail_sha,selection,selection_sha)}

    def model_document_head(self, session, model_ref):
        """Read one already-current document's exact active or parked head."""
        with self.owner._mutex:
            pointer = self._current_model_snapshot_pointer(model_ref['scope'])
            if pointer is None or pointer['ref'] != model_ref:
                return None
            if pointer['parked_head_ref'] is not None:
                return self._parked_model_snapshot_head(session,pointer)
            head = self._model_head(session, verified_model_ref=model_ref)
            need(head is not None and head['value']['accepted_model_ref'] == model_ref,
                 'MODEL_CURRENT_SNAPSHOT_DOCUMENT_POINTER_CHANGED')
            return head

    def _stored_current_model_manifest(self, ref):
        row = self.owner._db.execute('SELECT scope,input_sha,payload,payload_sha FROM reviewed_material_preparations WHERE id=?',
                                     (ref['preparation_id'],)).fetchone()
        need(row is not None and row[0] == canonical(ref['scope']) and row[1] == ref['input_sha256']
             and type(row[2]) is bytes and sha(row[2]) == row[3], 'MODEL_CURRENT_SNAPSHOT_MANIFEST_CHANGED')
        manifest = decode(row[2])
        need(type(manifest) is dict and manifest.get('schema_version') == MODEL_SNAPSHOT_STORAGE_FORMAT
             and manifest['model_header']['scope'] == ref['scope'], 'MODEL_CURRENT_SNAPSHOT_MANIFEST_CHANGED')
        return manifest

    def _require_unretired_model_snapshot(self, preparation_id, scope, input_sha):
        if type(preparation_id) is not str or not preparation_id.startswith('accepted-model-snapshot:'):
            return
        key = self._model_document_key(scope)
        row = self.owner._db.execute('SELECT payload,state FROM records WHERE scope=? AND kind=? AND id=?',
                                    (key,_MODEL_SNAPSHOT_RETIREMENT,preparation_id)).fetchone()
        if row is not None:
            value = decode(row[0])
            need(row[1] == sha(row[0]) and value['retired_ref'] == {'preparation_id':preparation_id,
                'scope':scope,'input_sha256':input_sha}, 'MODEL_CURRENT_SNAPSHOT_RETIREMENT_CHANGED')
            raise AcceptedModelSnapshotRetired('ACCEPTED_MODEL_SNAPSHOT_RETIRED')

    def _read_current_model_manifest(self, scope, input_sha, value):
        need(set(value) == {'schema_version','model_header','objects','source_observation_has_objects'}
             and type(value['source_observation_has_objects']) is bool and type(value['objects']) is list,
             'MODEL_CURRENT_SNAPSHOT_MANIFEST_REQUIRED')
        header = value['model_header']
        need(type(header) is dict and 'objects' not in header and header['schema_version'] == _ACCEPTED_MODEL
             and header['scope'] == scope and 'objects' not in header['source_packet']['observation'],
             'MODEL_CURRENT_SNAPSHOT_HEADER_CHANGED')
        db = self.owner._db
        key = self._model_document_key(scope)
        objects, seen = [], set()
        for item in value['objects']:
            need(type(item) is dict and set(item) == {'instance_id','sha256','capture_metadata'}
                 and type(item['instance_id']) is str and item['instance_id'] and item['instance_id'] not in seen
                 and type(item['sha256']) is str and len(item['sha256']) == 64, 'MODEL_CURRENT_SNAPSHOT_INSTANCE_IDS')
            row = db.execute('SELECT payload,state FROM records WHERE scope=? AND kind=? AND id=?',
                             (key,_MODEL_OBJECT,item['sha256'])).fetchone()
            need(row is not None and type(row[0]) is bytes and row[1] == sha(row[0]) == item['sha256'],
                 'MODEL_CURRENT_SNAPSHOT_OBJECT_CHANGED')
            obj = _restore_model_object(decode(row[0]), item['capture_metadata'])
            need(obj['instance_id'] == item['instance_id'], 'MODEL_CURRENT_SNAPSHOT_OBJECT_ID_CHANGED')
            objects.append(obj)
            seen.add(item['instance_id'])
        need(objects, 'MODEL_CURRENT_SNAPSHOT_INSTANCE_IDS')
        result = {**header, 'objects':objects}
        if value['source_observation_has_objects']:
            packet = header['source_packet']
            result['source_packet'] = {**packet,'observation':{**packet['observation'],'objects':decode(canonical(objects))}}
        need(digest(result) == input_sha, 'MODEL_CURRENT_SNAPSHOT_LOGICAL_HASH_CHANGED')
        return result

    def claim(self, preparation_id, operation_id, scope, input_sha):
        operation = canonical([preparation_id, scope, input_sha])
        with self.owner._transaction():
            job, execute = self._claim_in_original_transaction(preparation_id, operation_id, scope, input_sha, operation)
        return job, execute

    def _claim_in_original_transaction(self, preparation_id, operation_id, scope, input_sha, operation):
        self.preparation(preparation_id, scope, input_sha)
        old = self.owner._db.execute("SELECT request,job FROM reviewed_material_operations WHERE id=?", (operation_id,)).fetchone()
        if old is not None:
            need(old[0] == operation, "REVIEWED_START_IDEMPOTENCY_CONFLICT")
            return old[1], False
        _require_online_archive_identity(self.owner._db, 'start', operation_id)
        row = self.owner._db.execute("SELECT id FROM reviewed_material_jobs WHERE prep=?", (preparation_id,)).fetchone()
        execute = row is None
        job = "REVIEWED_JOB_" + digest([preparation_id, scope, input_sha]) if execute else row[0]
        if execute:
            _require_online_archive_identity(self.owner._db, 'job', job)
            self.owner._db.execute("INSERT INTO reviewed_material_jobs VALUES (?,?,'RUNNING',NULL,NULL,NULL)", (job, preparation_id))
            self.mark_model_publication_change(scope)
        self.owner._db.execute("INSERT INTO reviewed_material_operations VALUES (?,?,?)", (operation_id, operation, job))
        return job, execute

    def read_result(self, result_id, expected_sha, scope):
        return self._read_result(result_id, expected_sha, scope)

    @contextmanager
    def model_publication_result_reads(self):
        """Reuse verified collection bytes only while reconstructing one view."""
        with self.owner._mutex:
            db = self.owner._db
            need(not db.in_transaction, 'MODEL_PUBLICATION_ORIGINAL_COMMITTED_READ_SCOPE')
            epoch = (db.total_changes, db.execute('PRAGMA data_version').fetchone()[0])
            cache = {}
            def read_result(result_id, expected_sha, scope):
                need(cache is not None and self.owner._db is db and get_ident() == thread,
                     'MODEL_PUBLICATION_ORIGINAL_CONNECTION_CHANGED')
                return self._read_result(result_id, expected_sha, scope, range_collections=cache)

            thread = get_ident()
            try:
                yield read_result
                need(self.owner._db is db and not db.in_transaction
                     and epoch == (db.total_changes, db.execute('PRAGMA data_version').fetchone()[0]),
                     'MODEL_PUBLICATION_ORIGINAL_CONNECTION_CHANGED')
            finally:
                cache.clear()
                cache = None

    def _range_result_collection_key(self, scope):
        need(all(type(scope.get(key)) is str and scope[key] for key in
                 ('project_id', 'assessment_session_id', 'native_document_unique_id'))
             and type(scope.get('catalogue_ref')) is dict, 'REVIEWED_RANGE_COLLECTION_SCOPE_REQUIRED')
        return self._model_document_key(scope)

    def _factor_reviewed_range_result(self, result, raw, storage_format=REVIEWED_RANGE_COLLECTIONS_FORMAT):
        facts = result['facts']
        collections = {}
        inputs = facts['resolved_reference_inputs']['slots']
        source_collections = storage_format == REVIEWED_RANGE_SOURCE_COLLECTIONS_FORMAT
        slots = [_factor_range_slot(slot, collections, source_collections=source_collections) for slot in inputs]
        outputs = facts['slots']
        if source_collections:
            need([row['slot_id'] for row in inputs] == [row['slot_id'] for row in outputs],
                 'REVIEWED_RANGE_COLLECTION_RESULT_CHANGED')
            outputs = [_factor_range_output(slot, source, collections) for slot, source in zip(outputs, inputs, strict=True)]
        if not collections:
            return raw
        physical = canonical({'schema_version':storage_format, 'value':_range_result_with_slots(result, slots, outputs)})
        if len(physical) >= len(raw):
            return raw
        db = self.owner._db
        key = self._range_result_collection_key(result['scope'])
        pending = []
        for pin, content in collections.items():
            stored = db.execute('SELECT payload,state FROM records WHERE scope=? AND kind=? AND id=?',
                                (key,_RANGE_COLLECTION_RECORD,pin)).fetchone()
            if stored is None:
                pending.append((key,_RANGE_COLLECTION_RECORD,pin,content,pin))
            else:
                need(stored == (content,pin), 'REVIEWED_RANGE_COLLECTION_CONTENT_CHANGED')
        self.check_storage_capacity(len(physical) + sum(len(row[3]) for row in pending))
        db.executemany('INSERT INTO records VALUES (?,?,?,?,?)', pending)
        return physical

    def _read_reviewed_range_result(self, raw, expected_sha, preparation_id, scope, *, range_collections=None):
        """Resolve same-document immutable input collections on the original connection."""
        physical = decode(raw)
        code = 'REVIEWED_RANGE_COLLECTION_RESULT_CHANGED'
        need(type(physical) is dict and set(physical) == {'schema_version','value'}
             and physical['schema_version'] in (REVIEWED_RANGE_COLLECTIONS_FORMAT, REVIEWED_RANGE_SOURCE_COLLECTIONS_FORMAT), code)
        source_collections = physical['schema_version'] == REVIEWED_RANGE_SOURCE_COLLECTIONS_FORMAT
        result = physical['value']
        _verify_reviewed_result_facts(result, preparation_id)
        facts = result['facts']
        need(result['scope'] == scope and result.get('storage_format') == REVIEWED_RESULT_STORAGE_FORMAT
             and facts.get('schema_version') in _REFERENCE_METHODS
             and facts.get('reference_output_evidence_format') == 'mas-reviewed-range-source-evidence-refs/1.0'
             and _range_collection_dependencies(result), code)
        db = self.owner._db
        key = self._range_result_collection_key(scope)

        def read_collection(ref):
            identity = (key, _range_collection_identity(ref), ref['bytes'])
            if range_collections is not None and identity in range_collections:
                # The exact bytes already passed the strict parser. The mutable
                # result owns its fresh parse, including nested source evidence.
                return loads(range_collections[identity].decode('utf-8'))
            row = db.execute('SELECT payload,state FROM records WHERE scope=? AND kind=? AND id=?',
                             (key,_RANGE_COLLECTION_RECORD,ref['sha256'])).fetchone()
            need(row is not None and type(row[0]) is bytes and len(row[0]) == ref['bytes']
                 and row[1] == sha(row[0]) == ref['sha256'], 'REVIEWED_RANGE_COLLECTION_CONTENT_CHANGED')
            value = decode(row[0])
            if range_collections is not None:
                used = range_collections.get(None, 0) + ref['bytes']
                if used <= _PUBLICATION_RANGE_COLLECTION_BYTES:
                    range_collections[identity] = row[0]
                    range_collections[None] = used
            return value

        inputs = facts['resolved_reference_inputs']['slots']
        for slot in inputs:
            _restore_range_slot(slot, read_collection, source_collections=source_collections)
        if source_collections:
            outputs = facts['slots']
            need([row['slot_id'] for row in inputs] == [row['slot_id'] for row in outputs], code)
            for slot, source in zip(outputs, inputs, strict=True):
                _restore_range_output(slot, source, read_collection)
        need(digest(result) == expected_sha, code)
        return result

    def reviewed_range_collection_retirement(self, retiring_result_ids):
        """Original closed-Store actor only; return exact collection edges and archive candidates."""
        need(type(retiring_result_ids) in (set, frozenset)
             and all(type(identity) is str and identity for identity in retiring_result_ids),
             'REVIEWED_RANGE_COLLECTION_RETIREMENT_IDS_REQUIRED')
        with self.owner._mutex:
            db = self.owner._db
            need(db.in_transaction, 'REVIEWED_RANGE_COLLECTION_RETIREMENT_SNAPSHOT_REQUIRED')
            surviving, retiring = set(), {}
            for prep, result_id, raw, pin, raw_scope in db.execute(
                    "SELECT j.prep,j.result_id,j.payload,j.sha,p.scope FROM reviewed_material_jobs j "
                    "LEFT JOIN reviewed_material_preparations p ON p.id=j.prep "
                    "WHERE j.prep>=? AND j.prep<? AND j.state='COMPLETED' AND substr(j.payload,1,?) IN (?,?)",
                    ('gwp-reference:', 'gwp-reference;', len(_RANGE_COLLECTION_PREFIX), *_RANGE_COLLECTION_PREFIXES)):
                scope = decode(raw_scope)
                restored = self._read_reviewed_range_result(raw, pin, prep, scope)
                need(restored['result_id'] == result_id, 'REVIEWED_RANGE_COLLECTION_RESULT_CHANGED')
                key = self._range_result_collection_key(scope)
                dependencies = _range_collection_dependencies(decode(raw)['value'])
                edges = {(key,_RANGE_COLLECTION_RECORD,sha256) for sha256 in dependencies}
                if result_id in retiring_result_ids:
                    retiring[result_id] = edges
                else:
                    surviving.update(edges)
            eligible = {edge for edges in retiring.values() for edge in edges} - surviving
            return {'retiring_result_edges':{identity:sorted(edges) for identity, edges in retiring.items()},
                    'surviving_collection_edges':sorted(surviving),
                    'archive_collection_candidates':sorted(eligible)}

    def _read_result(self, result_id, expected_sha, scope, *, domain_only=False, expected_preparation=None,
                     range_collections=None):
        with self.owner._mutex:
            row = self.owner._db.execute("SELECT state,payload,sha,prep FROM reviewed_material_jobs WHERE result_id=?", (result_id,)).fetchone()
            if row is None:
                _require_online_archive_identity(self.owner._db, 'result', result_id)
            need(row is not None and row[0] == "COMPLETED" and type(row[1]) is bytes and row[2] == expected_sha,
                 "REVIEWED_PREVIOUS_RESULT_INTEGRITY")
            result = (self._read_reviewed_range_result(row[1],expected_sha,row[3],scope,range_collections=range_collections)
                      if row[1].startswith(_RANGE_COLLECTION_PREFIXES)
                      else _decode_reviewed_result_payload(row[1],expected_sha,row[3],result_id,scope))
            need(result["scope"] == scope and result["result_id"] == result_id and result["sealed"] is True,
                 "REVIEWED_PREVIOUS_RESULT_SCOPE")
            if expected_preparation is not None:
                need((row[3], result['input_sha256']) == expected_preparation, 'REVIEWED_PREPARATION_SCOPE')
            prepared = self.preparation(row[3], scope, result["input_sha256"])
            _verify_reviewed_result_facts(result, row[3])
            _verify_reviewed_optimization_result_input(result, row[3], prepared)
            self._verify_scaffold_result_input(result, row[3], prepared)
            if domain_only:
                need(result['facts'].get('schema_version') == 'mas-canonical-domain-result/1.0',
                     'REVIEWED_DOMAIN_REFERENCE_RESULT_SCHEMA_REQUIRED')
            return {"result": result, "result_sha256": expected_sha, "result_id": result_id}

    def assessment_domain_results(self, saved):
        """Resolve a physical parent to independently sealed children, without a virtual result."""
        result = saved['result']
        scope = result['scope']
        if result.get('storage_format') != REVIEWED_PARENT_STORAGE_FORMAT:
            return {}
        with self.owner._mutex:
            original = self.read_result(saved['result_id'], saved['result_sha256'], scope)
            need(canonical(original['result']) == canonical(result), 'REVIEWED_DOMAIN_REFERENCE_ORIGINAL_PARENT_REQUIRED')
            return self._assessment_domain_results(result)

    def _assessment_domain_results(self, result):
        facts, scope = result['facts'], result['scope']
        wrappers = {}
        for domain in ('ENV','ECO'):
            ref = facts['domain_result_refs'][domain]
            need(type(ref) is dict and set(ref) == {'result_id','result_sha256'}, 'REVIEWED_EXACT_DOMAIN_REFERENCE_REQUIRED')
            wrapped = self._read_result(ref['result_id'], ref['result_sha256'], scope, domain_only=True)
            body = wrapped['result']
            child = body['facts']
            need(child.get('domain') == domain and child.get('scope') == scope
                 and body['input_sha256'] == child.get('consumed_input_sha256') == facts['domain_input_sha256'][domain]
                 and [row['slot_id'] for row in child['slots']] == facts['slot_ids']
                 and (domain != 'ECO' or type(child.get('lifecycle_eco')) is dict)
                 and all(domain in slot for slot in child['slots']),
                 'REVIEWED_DOMAIN_REFERENCE_INPUT_OR_ORDER_CHANGED')
            wrappers[domain] = wrapped
        return wrappers

    def status(self, job_id, scope, input_sha):
        with self.owner._mutex:
            row = self.owner._db.execute("SELECT prep,state,result_id,sha FROM reviewed_material_jobs WHERE id=?", (job_id,)).fetchone()
            if row is None:
                _require_online_archive_identity(self.owner._db, 'job', job_id)
            need(row is not None, "REVIEWED_JOB_MISSING")
            result = None
            if row[1] == 'COMPLETED':
                result = self._read_result(row[2], row[3], scope, expected_preparation=(row[0], input_sha))
            else:
                self.preparation(row[0], scope, input_sha)
            return {"job_id": job_id, "preparation_id": row[0], "scope": scope, "input_sha256": input_sha,
                    "state": row[1], "sealed_result": result}

    def seal(self, job_id, scope, input_sha, result, *, storage_format=None, range_collections_format=None):
        raw = canonical(result)
        with self.owner._transaction():
            self._seal_in_original_transaction(job_id, scope, input_sha, result, raw, storage_format=storage_format,
                                               range_collections_format=range_collections_format)
        return self.status(job_id, scope, input_sha)

    def _seal_in_original_transaction(self, job_id, scope, input_sha, result, raw, *, storage_format=None,
                                      range_collections_format=None):
        current = self.status(job_id, scope, input_sha)
        need(storage_format in (None, REVIEWED_RESULT_STORAGE_FORMAT, REVIEWED_PARENT_STORAGE_FORMAT,
                                REVIEWED_MODEL_SUMMARY_STORAGE_FORMAT, REVIEWED_OPTIMIZATION_RESULT_STORAGE_FORMAT)
             and storage_format == result.get('storage_format'),
             'REVIEWED_RESULT_STORAGE_FORMAT_NOT_SELECTED')
        need(result["result_id"] == job_id + "_RESULT" and result["scope"] == scope and
             result["input_sha256"] == input_sha and result["sealed"] is True and
             result["formal_consumption_allowed"] is False, "REVIEWED_RESULT_BINDING")
        _verify_reviewed_result_facts(result, current['preparation_id'])
        facts = result.get('facts')
        if type(facts) is dict and 'reference_output_evidence_format' in facts:
            need(storage_format == REVIEWED_RESULT_STORAGE_FORMAT and facts.get('schema_version') in _REFERENCE_METHODS,
                 'REVIEWED_COMPACT_RANGE_EVIDENCE_FORMAT_REQUIRED')
            _verify_reviewed_range_evidence_pointers(facts)
        if range_collections_format is not None:
            need(range_collections_format in (REVIEWED_RANGE_COLLECTIONS_FORMAT, REVIEWED_RANGE_SOURCE_COLLECTIONS_FORMAT)
                 and storage_format == REVIEWED_RESULT_STORAGE_FORMAT
                 and facts.get('schema_version') in _REFERENCE_METHODS
                 and facts.get('reference_output_evidence_format') == 'mas-reviewed-range-source-evidence-refs/1.0',
                 'REVIEWED_RANGE_COLLECTION_FORMAT_NOT_SELECTED')
        need(current["state"] == "RUNNING" or
             (current["state"] == "COMPLETED" and current["sealed_result"]["result_sha256"] == sha(raw)),
             "REVIEWED_IMMUTABLE_RESULT_CONFLICT")
        if current["state"] == "RUNNING":
            _require_online_archive_identity(self.owner._db, 'result', result['result_id'])
            self._verify_scaffold_result_input(result, current['preparation_id'])
            if storage_format == REVIEWED_OPTIMIZATION_RESULT_STORAGE_FORMAT:
                prepared = self.preparation(current['preparation_id'], scope, input_sha)
                _verify_reviewed_optimization_result_input(result, current['preparation_id'], prepared)
            if storage_format == REVIEWED_MODEL_SUMMARY_STORAGE_FORMAT:
                intent = self.preparation(current['preparation_id'], scope, input_sha)
                need(digest(intent) == input_sha and intent.get('schema_version') == 'mas-canonical-model-analysis-intent/1.0'
                     and result['accepted_model_ref'] == intent['accepted_model_ref']
                     and result['input_context_sha256'] == intent['input_context_sha256'],
                     'REVIEWED_COMPACT_MODEL_SUMMARY_ORIGINAL_INTENT_CHANGED')
            if storage_format == REVIEWED_PARENT_STORAGE_FORMAT:
                from unified_assessment_r1.domain_execution import domain_input
                parent = self.preparation(current['preparation_id'], scope, input_sha)
                facts = result['facts']
                need(digest(parent) == input_sha and parent['scope'] == scope
                     and [slot['slot_id'] for slot in parent['slots']] == facts['slot_ids']
                     and {domain:digest(domain_input(parent,domain)) for domain in ('ENV','ECO')} == facts['domain_input_sha256'],
                     'REVIEWED_DOMAIN_REFERENCE_FROZEN_PARENT_CHANGED')
                self._assessment_domain_results(result)
            physical = self._factor_reviewed_range_result(result, raw, range_collections_format) if range_collections_format else raw
            if physical is raw:
                self.check_storage_capacity(len(raw))
            self.owner._db.execute("UPDATE reviewed_material_jobs SET state='COMPLETED',result_id=?,payload=?,sha=? WHERE id=?",
                (result["result_id"], physical, sha(raw), job_id))
            self.mark_model_publication_change(scope)

    def _verify_scaffold_result_input(self, result, preparation_id, prepared=None):
        if (result.get('storage_format') != REVIEWED_RESULT_STORAGE_FORMAT
                or not preparation_id.startswith(('building-scaffold-task:', 'building-facade-schedule-binding:'))):
            return
        scope, facts = result['scope'], result['facts']
        if prepared is None:
            prepared = self.preparation(preparation_id, scope, result['input_sha256'])
        if preparation_id.startswith('building-scaffold-task:'):
            need(prepared.get('schema_version') == 'mas-building-scaffold-work-package-task/1.0'
                 and prepared.get('scope_grain') == 'building_work_package' and prepared.get('scope') == scope
                 and prepared.get('selected_scaffold_kit_ref') == facts['selected_scaffold_kit_ref'],
                 'REVIEWED_COMPACT_SCAFFOLD_ORIGINAL_INPUT_CHANGED')
        else:
            task = facts['task_ref']
            original = self.preparation(task['preparation_id'], scope, task['input_sha256'])
            need(prepared == facts['identity'] and original.get('schema_version') == 'mas-building-scaffold-work-package-task/1.0'
                 and original.get('scope') == scope and original.get('facade_schedule_binding') == facts['binding'],
                 'REVIEWED_COMPACT_FACADE_ORIGINAL_INPUT_CHANGED')

    def terminal(self, job_id, scope, input_sha, state):
        need(state in ("FAILED", "INTERRUPTED"), "REVIEWED_TERMINAL_STATE")
        with self.owner._transaction():
            self._terminal_in_original_transaction(job_id, scope, input_sha, state)
        return self.status(job_id, scope, input_sha)

    def _terminal_in_original_transaction(self, job_id, scope, input_sha, state):
        self.status(job_id, scope, input_sha)
        changed = self.owner._db.execute("UPDATE reviewed_material_jobs SET state=? WHERE id=? AND state='RUNNING'", (state, job_id))
        if changed.rowcount:
            self.mark_model_publication_change(scope)

    def save_optimization_batch_terminal(self, terminal_id, scope, input_sha, receipt):
        """Commit the exact failure witness and any claimed job outcome together."""
        code = 'REVIEWED_OPTIMIZATION_TERMINAL_RECEIPT_CHANGED'
        fields = {'schema_version','batch_id','input_sha256','original_command_sha256','original_job_id',
                  'candidate_keys','phase','failed_candidate_key','failed_candidate_execution_started',
                  'reason_code','assessments'}
        need(type(receipt) is dict and set(receipt) == fields
             and receipt['schema_version'] == 'mas-canonical-optimization-batch-terminal/1.0'
             and type(receipt['batch_id']) is str and receipt['batch_id']
             and _is_archive_sha256(input_sha) and _is_archive_sha256(receipt['input_sha256'])
             and _is_archive_sha256(receipt['original_command_sha256'])
             and type(receipt['reason_code']) is str and receipt['reason_code'], code)
        request = receipt['batch_id']
        prep = 'canonical-optimization-batch:' + request
        start = 'canonical-optimization-assess:' + request
        job, keys, rows = (receipt[field] for field in ('original_job_id','candidate_keys','assessments'))
        before_claim = job is None
        failed, executed = (receipt[field] for field in ('failed_candidate_key','failed_candidate_execution_started'))
        need(terminal_id == prep + ':terminal'
             and (before_claim or job == 'REVIEWED_JOB_' + digest([prep,scope,input_sha]))
             and receipt['phase'] == ('before_owner_claim' if before_claim else 'owner_claim_or_execution_unknown')
             and type(keys) is list and 0 < len(keys) <= 64 and all(_is_archive_sha256(key) for key in keys)
             and len(set(keys)) == len(keys) and type(rows) is list and len(rows) <= len(keys)
             and all(type(row) is dict and row.get('candidate_key') == key for row,key in zip(rows,keys))
             and (failed == next(iter(keys[len(rows):]),None) or before_claim and failed is None)
             and type(executed) is bool and (not executed or not before_claim and failed is not None)
             and (not before_claim or not rows), code)
        raw = canonical(receipt)
        with self.owner._transaction():
            db = self.owner._db
            state = self.known_preparation_state(prep,scope,input_sha)
            original_start = db.execute('SELECT request,job FROM reviewed_material_operations WHERE id=?',
                                        (start,)).fetchone()
            if original_start is None:
                _require_online_archive_identity(db, 'start', start)
            if before_claim:
                need(original_start is None and state['state'] in ('NOT_STARTED','PREPARED'), code)
            else:
                need(original_start == (canonical([prep,scope,input_sha]),job)
                     and state.get('job_id') == job and state['state'] in ('RUNNING','FAILED'), code)
            if state['state'] != 'NOT_STARTED':
                saved = self.preparation(prep,scope,input_sha)
                if saved.get('schema_version') == 'mas-canonical-optimization-batch-input/1.0':
                    command = {field:saved[field] for field in ('request_id','input_bundle','candidates')}
                    need(digest(saved) == input_sha and saved['parent_current']['scope'] == scope
                         and saved['request_id'] == request and digest(command['input_bundle']) == receipt['input_sha256']
                         and digest(command) == receipt['original_command_sha256']
                         and [row['candidate_key'] for row in command['candidates']] == keys, code)
                else:
                    need(saved.get('schema_version') == 'mas-canonical-optimization-batch-input/1.1'
                         and saved['legacy_logical_batch_sha256'] == input_sha and saved['parent_current']['scope'] == scope
                         and all(receipt[field] == saved[field] for field in (
                             'batch_id','input_sha256','original_command_sha256','candidate_keys')), code)
            if state['state'] == 'FAILED':
                need(self.preparation(terminal_id,scope,input_sha) == receipt, code)
            else:
                self._prepare_in_original_transaction(terminal_id,scope,input_sha,raw)
                if job is not None:
                    self._terminal_in_original_transaction(job,scope,input_sha,'FAILED')
                    need(self.status(job,scope,input_sha)['state'] == 'FAILED', code)
        committed = self.preparation(terminal_id,scope,input_sha)
        need(committed == receipt, code)
        return committed

    def resolve_start(self, preparation_id, operation_id, scope, input_sha):
        with self.owner._mutex:
            row = self.owner._db.execute("SELECT request,job FROM reviewed_material_operations WHERE id=?", (operation_id,)).fetchone()
            if row is None:
                _require_online_archive_identity(self.owner._db, 'start', operation_id)
            need(row is not None and row[0] == canonical([preparation_id, scope, input_sha]), "REVIEWED_START_NOT_RECORDED_OR_CONFLICT")
            return self.status(row[1], scope, input_sha)
    def _first_wall_new_business(self, operation, arguments):
        a,b,c,d=arguments
        if operation in ("prepare","prepare_original_raw"):
            row=self.owner._db.execute(
                "SELECT id FROM reviewed_material_preparations WHERE id=?",(a,)).fetchone()
            if row is None:
                _require_online_archive_identity(self.owner._db, 'preparation', a)
            need(row is None,"FIRST_WALL_PREPARE_REPLAY_NEEDS_ORIGINAL_PROTOCOL")
            return None
        if operation=="claim":
            old=self.owner._db.execute(
                "SELECT id FROM reviewed_material_operations WHERE id=?",(b,)).fetchone()
            job=self.owner._db.execute(
                "SELECT id FROM reviewed_material_jobs WHERE prep=?",(a,)).fetchone()
            if old is None:
                _require_online_archive_identity(self.owner._db, 'start', b)
            if job is None:
                _require_online_archive_identity(self.owner._db, 'preparation', a)
            need(old is None and job is None,"FIRST_WALL_START_REPLAY_NEEDS_ORIGINAL_PROTOCOL")
            return None
        row=self.owner._db.execute(
            "SELECT id,prep,state,result_id,payload,sha FROM reviewed_material_jobs WHERE id=?",
            (a,)).fetchone()
        if row is None:
            _require_online_archive_identity(self.owner._db, 'job', a)
        need(type(row) is tuple and len(row)==6 and row[0]==a and
             row[2]=="RUNNING" and row[3:]==(None,None,None),
             "FIRST_WALL_NO_EFFECT_NEEDS_ORIGINAL_PROTOCOL")
        return row

    def _first_wall_business_readback(self, operation, arguments, target, previous):
        a,b,c,d=arguments
        if operation in ("prepare","prepare_original_raw"):
            raw=d if operation=="prepare_original_raw" else canonical(d)
            if operation=="prepare_original_raw":
                self._original_raw_binding(a,b,c)
                need(type(raw) is bytes and raw and sha(raw)==c,
                     "FIRST_WALL_ORIGINAL_RAW_INPUT_HASH")
            row=self.owner._db.execute(
                "SELECT id,scope,input_sha,payload,payload_sha FROM reviewed_material_preparations WHERE id=?",
                (a,)).fetchone()
            need(type(row) is tuple and row==(a,canonical(b),c,raw,sha(raw)),
                 "FIRST_WALL_PREPARE_COMMITTED_RAW")
            return (row,)
        if operation=="claim":
            pair,scope,input_sha=target
            operation_row=self.owner._db.execute(
                "SELECT id,request,job FROM reviewed_material_operations WHERE id=?",(b,)).fetchone()
            job_row=self.owner._db.execute(
                "SELECT id,prep,state,result_id,payload,sha FROM reviewed_material_jobs WHERE id=?",
                (pair[0],)).fetchone()
            need(type(pair) is tuple and pair[1] is True and
                 type(operation_row) is tuple and operation_row==(b,canonical([a,c,d]),pair[0]) and
                 type(job_row) is tuple and job_row==(pair[0],a,"RUNNING",None,None,None),
                 "FIRST_WALL_START_COMMITTED_RAW")
            return operation_row,job_row
        row=self.owner._db.execute(
            "SELECT id,prep,state,result_id,payload,sha FROM reviewed_material_jobs WHERE id=?",
            (a,)).fetchone()
        if operation=="seal":
            raw=canonical(d)
            expected=(a,previous[1],"COMPLETED",d["result_id"],raw,sha(raw))
        else:
            expected=(a,previous[1],d,None,None,None)
        need(type(row) is tuple and row==expected,"FIRST_WALL_RESULT_COMMITTED_RAW")
        return (row,)

    def read_result_with_original_parent_member_v1(self, result_id, expected_sha, scope):
        """Retain the one original result BLOB; presentation DATA grants nothing.

        The fixed Source-qualified sole lease owns authorization before this
        method. This adds one result SELECT, retaining the original preparation
        validation SELECT. It creates no accepted member or second Store owner.
        """
        from types import MappingProxyType
        need(type(self) is ReviewedMaterialStore, "ORIGINAL_REVIEWED_NAMESPACE_CLASS_REQUIRED")
        self._original_raw_binding(result_id, scope, expected_sha)
        with self.owner._mutex:
            need(self.owner._db is not None, "STORE_CLOSED")
            row = self.owner._db.execute(
                "SELECT state,payload,sha,prep FROM reviewed_material_jobs WHERE result_id=?",
                (result_id,)).fetchone()
            if row is None:
                _require_online_archive_identity(self.owner._db, 'result', result_id)
            need(type(row) is tuple and len(row) == 4 and
                 row[0] == "COMPLETED" and type(row[1]) is bytes,
                 "REVIEWED_PREVIOUS_RESULT_INTEGRITY")
            original_parent_raw = row[1]  # First acquired BLOB object, never canonical(raw).
            original_parent_sha = sha(original_parent_raw)
            need(original_parent_sha == row[2] == expected_sha,
                 "REVIEWED_PREVIOUS_RESULT_INTEGRITY")
            result = decode(original_parent_raw)
            need(type(result) is dict and type(result.get("scope")) is dict and
                 result["scope"] == scope and result.get("result_id") == result_id and
                 result.get("sealed") is True,
                 "REVIEWED_PREVIOUS_RESULT_SCOPE")
            input_sha = result.get("input_sha256")
            self._original_raw_binding(result_id, result["scope"], input_sha)
            self.preparation(row[3], scope, input_sha)
            need(result["facts"] == result["report_view"] == result["explanation_view"],
                 "REVIEWED_RESULT_FACT_PARITY")
            carrier = {"result": result, "result_sha256": expected_sha, "result_id": result_id}
            # Immutable primitive snapshots are owner-emitted presentation DATA.
            # They are not member_ref, READ permission or scientific acceptance.
            scope5 = MappingProxyType({key: result["scope"][key] for key in
                ("case_id", "mode_session_id", "component_id", "mode_id", "path_id")})
            ledger = MappingProxyType({
                "result_id": result_id,
                "scope5": scope5,
                "input_sha256": input_sha,
                "original_parent_raw_pin": MappingProxyType({
                    "bytes": len(original_parent_raw), "sha256": original_parent_sha}),
                "original_parent_member_ref": None,
            })
            return carrier, original_parent_raw, ledger


    def _assessment_session_key(self, session):
        need(type(session) is dict and set(session) == {"project_id", "assessment_session_id", "catalogue_ref"}
             and all(type(session.get(key)) is str and session[key] for key in ("project_id", "assessment_session_id"))
             and type(session["catalogue_ref"]) is dict, "CANONICAL_EXACT_SESSION_HEAD_SCOPE_REQUIRED")
        return "canonical-assessment-session:" + digest(session)

    def mark_model_publication_change(self, scope, instance_id=None, *, selection=False):
        """Advance the derived invalidation marker inside the original business transaction."""
        fields = ("project_id", "assessment_session_id", "catalogue_ref")
        if (type(scope) is not dict or type(scope.get("catalogue_ref")) is not dict
                or any(type(scope.get(key)) is not str or not scope[key] for key in fields[:2])):
            return 0
        db = self.owner._db
        need(db.in_transaction, "MODEL_PUBLICATION_MARK_REQUIRES_ORIGINAL_TRANSACTION")
        key = self._assessment_session_key({field: scope[field] for field in fields})
        if not selection and db.execute("SELECT 1 FROM records WHERE scope=? AND kind='canonical_model_head_v1' LIMIT 1",
                                       (key,)).fetchone() is None:
            return 0
        row = db.execute(
            "INSERT INTO records VALUES(?,?,'',X'', '1') ON CONFLICT(scope,kind,id) DO UPDATE SET state=CAST(state AS INTEGER)+1 RETURNING state",
            (key, _PUBLICATION_MARK)).fetchone()
        uid = instance_id if instance_id is not None else scope.get("component_instance_id")
        if not uid:
            return 1
        db.execute("INSERT INTO records VALUES(?,?,?,X'',?) ON CONFLICT(scope,kind,id) DO UPDATE SET state=excluded.state",
                   (key, _PUBLICATION_MARK, uid, row[0]))
        return 2

    def model_publication_stamp(self, session, *, after=None):
        """Read the compact invalidation state, without opening a model or preparation."""
        key = self._assessment_session_key(session)
        with self.owner._mutex:
            db = self.owner._db
            row = db.execute("SELECT state FROM records WHERE scope=? AND kind=? AND id=''",
                             (key, _PUBLICATION_MARK)).fetchone()
            revision = int(row[0]) if row else 0
            if after is None or after == revision:
                return revision, set()
            need(0 <= after < revision, "MODEL_PUBLICATION_MARK_REGRESSED")
            rows = db.execute("SELECT id FROM records WHERE scope=? AND kind=? AND id<>'' AND CAST(state AS INTEGER)>?",
                              (key, _PUBLICATION_MARK, after))
            return revision, {uid for (uid,) in rows}

    def has_model_head(self, session):
        key = self._assessment_session_key(session)
        with self.owner._mutex:
            return self.owner._db.execute("SELECT 1 FROM records WHERE scope=? AND kind='canonical_model_head_v1' LIMIT 1",
                                          (key,)).fetchone() is not None

    def model_publication_version(self, session):
        key = self._assessment_session_key(session)
        with self.owner._mutex:
            row = self.owner._db.execute("SELECT state FROM records WHERE scope=? AND kind=? AND id='current'",
                                         (key, _PUBLICATION_MANIFEST)).fetchone()
            return row[0] if row else None

    def read_model_publication(self, session, revision, dependencies, *, summaries_only=False):
        """Read hash-bound rebuildable rows only when their original revisions agree."""
        key = self._assessment_session_key(session)
        with self.owner._mutex:
            db = self.owner._db
            row = db.execute("SELECT payload,state FROM records WHERE scope=? AND kind=? AND id='current'",
                             (key, _PUBLICATION_MANIFEST)).fetchone()
            if row is None or type(row[0]) is not bytes or sha(row[0]) != row[1]:
                return None
            manifest = decode(row[0])
            if (manifest.get("session") != session or manifest.get("revision") != revision
                    or manifest.get("dependencies") != dependencies
                    or self.model_publication_stamp(session)[0] != revision):
                return None
            if summaries_only and "component_summaries" in manifest:
                pins = manifest["component_summaries"]
                rows = db.execute("SELECT id,payload,state FROM records WHERE scope=? AND kind=?",
                                  (key, _PUBLICATION_COMPONENT_SUMMARY))
                summaries = {uid: raw for uid, raw, pin in rows
                             if uid in pins and pin == pins[uid] and type(raw) is bytes and sha(raw) == pin}
                if summaries.keys() == pins.keys() == manifest['components'].keys():
                    return manifest, summaries, None, row[1], None
                return None
            fragments = {}
            for kind, pins in ((_PUBLICATION_COMPONENT, manifest["components"]),
                               (_PUBLICATION_GEOMETRY, manifest["geometries"]),
                               (_PUBLICATION_DETAIL, manifest.get("aggregate_details", {}))):
                rows = db.execute("SELECT id,payload,state FROM records WHERE scope=? AND kind=?", (key, kind))
                fragments[kind] = {uid: raw for uid, raw, pin in rows
                                   if uid in pins and pin == pins[uid] and type(raw) is bytes and sha(raw) == pin}
                if set(fragments[kind]) != set(pins):
                    return None
            return (manifest, fragments[_PUBLICATION_COMPONENT], fragments[_PUBLICATION_GEOMETRY], row[1],
                    fragments[_PUBLICATION_DETAIL] if 'aggregate_details' in manifest else None)

    def read_model_publication_part(self, session, part, uid, pin):
        """Read one immutable projection reference through the original connection."""
        key = self._assessment_session_key(session)
        kinds = {'component': _PUBLICATION_COMPONENT, 'geometry': _PUBLICATION_GEOMETRY,
                 'aggregate': _PUBLICATION_DETAIL}
        with self.owner._mutex:
            db = self.owner._db
            need(db is not None, 'MODEL_PUBLICATION_ORIGINAL_STORE_CLOSED')
            row = db.execute('SELECT payload,state FROM records WHERE scope=? AND kind=? AND id=?',
                             (key, kinds[part], uid)).fetchone()
            need(row is not None and row[1] == pin and type(row[0]) is bytes and sha(row[0]) == pin,
                 'MODEL_PUBLICATION_DERIVED_FRAGMENT_HASH')
            return row[0]

    def save_model_publication(self, session, manifest, *, components, geometries, expected_version, replace=False,
                               aggregate_details=None, component_summaries=None):
        """CAS the current derived rows without changing any original result or head."""
        key = self._assessment_session_key(session)
        raw = canonical(manifest)
        version = sha(raw)
        need(manifest["session"] == session, "MODEL_PUBLICATION_EXACT_SESSION_REQUIRED")
        with self.owner._transaction():
            need(self.model_publication_stamp(session)[0] == manifest["revision"], "MODEL_PUBLICATION_ORIGINAL_REVISION_CHANGED")
            need(self.model_publication_version(session) == expected_version, "MODEL_PUBLICATION_DERIVED_VERSION_CHANGED")
            db = self.owner._db
            for kind, changes, pins in ((_PUBLICATION_COMPONENT, components, manifest["components"]),
                                        (_PUBLICATION_COMPONENT_SUMMARY, component_summaries or {},
                                         manifest.get("component_summaries", {})),
                                        (_PUBLICATION_GEOMETRY, geometries, manifest["geometries"]),
                                        (_PUBLICATION_DETAIL, aggregate_details or {}, manifest.get('aggregate_details', {}))):
                if replace:
                    db.execute("DELETE FROM records WHERE scope=? AND kind=?", (key, kind))
                for uid, fragment in changes.items():
                    need(sha(fragment) == pins[uid], "MODEL_PUBLICATION_DERIVED_FRAGMENT_HASH")
                    db.execute("INSERT INTO records VALUES(?,?,?,?,?) ON CONFLICT(scope,kind,id) DO UPDATE SET payload=excluded.payload,state=excluded.state",
                               (key, kind, uid, fragment, pins[uid]))
            db.execute("INSERT INTO records VALUES(?,?,'current',?,?) ON CONFLICT(scope,kind,id) DO UPDATE SET payload=excluded.payload,state=excluded.state",
                       (key, _PUBLICATION_MANIFEST, raw, version))
            db.execute("DELETE FROM records WHERE scope=? AND kind=? AND id<>''", (key, _PUBLICATION_MARK))
        with self.owner._mutex:
            row = db.execute("SELECT payload,state FROM records WHERE scope=? AND kind=? AND id='current'",
                             (key, _PUBLICATION_MANIFEST)).fetchone()
            need(row == (raw, version) and self.model_publication_stamp(session)[0] == manifest["revision"],
                 "MODEL_PUBLICATION_DERIVED_READBACK_REQUIRED")
        return version

    def assessment_selection_locator(self, session):
        """Locate a historical assessment-only scope without opening its preparation."""
        head = self.assessment_head(session, compact=True, locator_only=True)
        if head is None:
            return None
        return {'scientific_input_ref': head['value']['current'], 'assessment_head_sha256': head['head_sha256']}

    def assessment_head(self, session, *, instance_id=None, compact=False, head_sha256=None, locator_only=False):
        key = self._assessment_session_key(session)
        with self.owner._mutex:
            db = self.owner._db
            row = db.execute('SELECT id,payload,state FROM records WHERE scope=? AND kind=? ORDER BY rowid DESC LIMIT 1',
                             (key, _ASSESSMENT_HEAD)).fetchone()
            tail = db.execute('SELECT id,payload,state FROM records WHERE scope=? AND kind=? ORDER BY id DESC LIMIT 1',
                              (key, _ASSESSMENT_DELTA)).fetchone()
            pointer = db.execute('SELECT 1 FROM records WHERE scope=? AND kind=? AND id=?',
                                 (key, _ASSESSMENT_TAIL, 'current')).fetchone() if tail is None else None
            if row is None:
                need(tail is None and pointer is None, 'ASSESSMENT_DELTA_FENCE_REQUIRED')
                return None
            saved = self._assessment_head_value(row, session)
            if saved.get('storage_format') == ASSESSMENT_HEAD_STORAGE_FORMAT:
                return self._assessment_delta_head(key, session, saved, tail, instance_id, compact, head_sha256,
                                                   locator_only=locator_only)
            need(tail is None and pointer is None, 'ASSESSMENT_DELTA_FENCE_REQUIRED')
            if head_sha256 is not None and head_sha256 != row[0]:
                row = db.execute('SELECT id,payload,state FROM records WHERE scope=? AND kind=? AND id=?',
                                 (key, _ASSESSMENT_HEAD, head_sha256)).fetchone()
                if row is None:
                    _require_online_archive_identity(db, 'assessment_head', head_sha256, scope=key)
                    return None
                saved = self._assessment_head_value(row, session)
            value = self._assessment_project_head(saved, instance_id, compact)
            current = value["current"]
            if locator_only:
                need(all(current['scope'].get(k) == v for k, v in session.items()), 'CANONICAL_SAVED_HEAD_PREPARATION_JOIN')
            else:
                self._assessment_verify_current(current, session)
            return {"head_sha256": row[0], "value": value}

    @staticmethod
    def _assessment_head_value(row, session):
        need(row[2] == 'ACCEPTED' and type(row[1]) is bytes, 'CANONICAL_SAVED_HEAD_STATE')
        value = decode(row[1])
        need(value['session'] == session and row[0] == digest(value), 'CANONICAL_SAVED_HEAD_HASH_OR_SCOPE')
        return value

    @staticmethod
    def _assessment_project_head(value, instance_id, compact):
        if not compact and instance_id is None:
            return value
        value = dict(value)
        bindings = value.pop('current_instances', {})
        if instance_id is not None:
            value['current_instances'] = {instance_id: bindings[instance_id]} if instance_id in bindings else {}
        return value

    def _assessment_verify_current(self, current, session):
        prepared = self.preparation(current['preparation_id'], current['scope'], current['input_sha256'])
        need(digest(prepared) == current['input_sha256'] and all(current['scope'].get(k) == v for k,v in session.items()),
             'CANONICAL_SAVED_HEAD_PREPARATION_JOIN')

    def _assessment_decode_delta(self, row, session):
        value = decode(row[1])
        pin = sha(row[1]); ordinal = self._model_ordinal(value['ordinal'])
        need(row[2] == 'ACCEPTED' and row[0] == ordinal + ':' + pin and value['session'] == session
             and value['schema_version'] == ASSESSMENT_HEAD_STORAGE_FORMAT
             and set(value) == {'schema_version','session','ordinal','previous_head_sha256','current','result_ref'},
             'ASSESSMENT_DELTA_RECORD_CHANGED')
        return value, pin

    def _assessment_base_instances(self, row, session):
        # Retain one exact immutable base. The indexed caller still rereads its
        # original BLOB and checks bytes, so a replacement or mutation misses.
        cached = getattr(self, '_assessment_base', None)
        if cached is not None and cached[0] == (self.owner._db, row, session):
            return cached[1]
        instances = self._assessment_head_value(row, session)['current_instances']
        from copy import deepcopy
        self._assessment_base = ((self.owner._db, row, deepcopy(session)), instances)
        return instances

    def _assessment_delta_head(self, key, session, fence, tail, instance_id, compact, historical, *, locator_only=False):
        db = self.owner._db
        def exact(kind, identity):
            return db.execute('SELECT id,payload,state FROM records WHERE scope=? AND kind=? AND id=?',
                              (key, kind, identity)).fetchone()
        need(set(fence) == {'schema_version','session','storage_format','base_head_sha256','first_delta_id','legacy_prep_rowid'}
             and fence['schema_version'] == 'mas-canonical-assessment-head-fence/2.0'
             and type(fence['legacy_prep_rowid']) is int and fence['legacy_prep_rowid'] >= 0
             and tail is not None and exact(_ASSESSMENT_TAIL, 'current') == ('current', canonical(tail[0]), 'CURRENT'),
             'ASSESSMENT_DELTA_TAIL_OR_FENCE_CHANGED')
        first = exact(_ASSESSMENT_DELTA, fence['first_delta_id'])
        need(first is not None, 'ASSESSMENT_DELTA_FIRST_REQUIRED')
        beginning, _ = self._assessment_decode_delta(first, session)
        need(beginning['ordinal'] == 1 and beginning['previous_head_sha256'] == fence['base_head_sha256'],
             'ASSESSMENT_DELTA_FENCE_JOIN')
        if fence['base_head_sha256'] is not None:
            base = db.execute('SELECT state FROM records WHERE scope=? AND kind=? AND id=?',
                              (key, _ASSESSMENT_HEAD, fence['base_head_sha256'])).fetchone()
            need(base == ('ACCEPTED',), 'ASSESSMENT_DELTA_BASE_REQUIRED')
        value, pin = self._assessment_decode_delta(tail, session)
        maximum_ordinal = value['ordinal']
        if historical is not None and historical != pin:
            indexed = exact(_ASSESSMENT_HASH, historical)
            if indexed is None:
                old = exact(_ASSESSMENT_HEAD, historical)
                if old is None:
                    _require_online_archive_identity(db, 'assessment_head', historical, scope=key)
                if old is None or old[0] == digest(fence):
                    return None
                prior = self._assessment_head_value(old, session)
                self._assessment_verify_current(prior['current'], session)
                return {'head_sha256': old[0], 'value': self._assessment_project_head(prior, instance_id, compact)}
            tail = exact(_ASSESSMENT_DELTA, decode(indexed[1]))
            need(tail is not None and indexed[2] == 'INDEXED', 'ASSESSMENT_DELTA_HASH_INDEX_CHANGED')
            value, pin = self._assessment_decode_delta(tail, session)
            need(pin == historical and value['ordinal'] <= maximum_ordinal, 'ASSESSMENT_DELTA_HASH_INDEX_CHANGED')
        need(exact(_ASSESSMENT_HASH, pin) == (pin, canonical(tail[0]), 'INDEXED'), 'ASSESSMENT_DELTA_HASH_INDEX_CHANGED')
        if value['ordinal'] > 1:
            prior_id = self._model_ordinal(value['ordinal'] - 1) + ':' + value['previous_head_sha256']
            prior = exact(_ASSESSMENT_DELTA, prior_id)
            need(prior is not None, 'ASSESSMENT_DELTA_PREDECESSOR_REQUIRED')
            self._assessment_decode_delta(prior, session)
        if locator_only:
            need(all(value['current']['scope'].get(k) == v for k, v in session.items()), 'CANONICAL_SAVED_HEAD_PREPARATION_JOIN')
        else:
            self._assessment_verify_current(value['current'], session)
        logical = {k: value[k] for k in ('session','previous_head_sha256','current','result_ref')}
        logical['schema_version'] = 'mas-canonical-assessment-head/1.0'
        if not compact and instance_id is None:
            base = exact(_ASSESSMENT_HEAD, fence['base_head_sha256']) if fence['base_head_sha256'] else None
            need(fence['base_head_sha256'] is None or base is not None, 'ASSESSMENT_DELTA_BASE_REQUIRED')
            from copy import deepcopy
            bindings = deepcopy(self._assessment_base_instances(base, session)) if base else {}
            prev, ordinal = fence['base_head_sha256'], 0
            latest_indexes = {}
            for uid, entry in bindings.items():
                prefix = uid.encode('utf-8').hex() + ':'
                base_id = prefix + '0' * _MODEL_ORDINAL_WIDTH
                need(exact(_ASSESSMENT_UID, base_id) == (base_id, canonical(entry), 'BASE'),
                     'ASSESSMENT_DELTA_INSTANCE_INDEX_CHANGED')
                latest_indexes[prefix] = (prefix, canonical(base_id), 'BASE')
            rows = db.execute('SELECT id,payload,state FROM records WHERE scope=? AND kind=? AND id<=? ORDER BY id',
                              (key, _ASSESSMENT_DELTA, tail[0]))
            for row in rows:
                delta, delta_pin = self._assessment_decode_delta(row, session)
                need(delta['ordinal'] == ordinal + 1 and delta['previous_head_sha256'] == prev,
                     'ASSESSMENT_DELTA_CONTIGUOUS_CHAIN_REQUIRED')
                uid = delta['current']['scope']['component_instance_id']
                bindings[uid] = {k: delta[k] for k in ('current','result_ref')}
                prefix = uid.encode('utf-8').hex() + ':'
                index_id = prefix + self._model_ordinal(delta['ordinal'])
                locator = canonical(row[0])
                need(exact(_ASSESSMENT_UID, index_id) == (index_id, locator, 'INDEXED') and
                     exact(_ASSESSMENT_HASH, delta_pin) == (delta_pin, locator, 'INDEXED'),
                     'ASSESSMENT_DELTA_INSTANCE_INDEX_CHANGED')
                latest_indexes[prefix] = (prefix, locator, 'CURRENT')
                ordinal, prev = delta['ordinal'], delta_pin
            need(ordinal == value['ordinal'] and prev == pin, 'ASSESSMENT_DELTA_TAIL_REQUIRED')
            if historical is None:
                pointers = db.execute('SELECT id,payload,state FROM records WHERE scope=? AND kind=? AND state IN (?,?)',
                                      (key, _ASSESSMENT_UID, 'CURRENT', 'BASE'))
                actual = {row[0]: row for row in pointers if row[0].endswith(':')}
                need(actual == latest_indexes, 'ASSESSMENT_DELTA_INSTANCE_INDEX_CHANGED')
            logical['current_instances'] = bindings
        elif instance_id is not None:
            prefix = instance_id.encode('utf-8').hex() + ':'
            row = db.execute('SELECT id,payload,state FROM records WHERE scope=? AND kind=? AND id>=? AND id<=? ORDER BY id DESC LIMIT 1',
                             (key, _ASSESSMENT_UID, prefix, prefix + self._model_ordinal(value['ordinal']))).fetchone()
            if historical is None:
                pointer = exact(_ASSESSMENT_UID, prefix)
                history = row if row is not None and row[0] != prefix else None
                if history is None:
                    need(pointer is None, 'ASSESSMENT_DELTA_INSTANCE_INDEX_CHANGED')
                else:
                    expected = ((prefix, canonical(history[0]), 'BASE') if history[2] == 'BASE'
                                else (prefix, history[1], 'CURRENT'))
                    need(pointer == expected, 'ASSESSMENT_DELTA_INSTANCE_INDEX_CHANGED')
            if row is None or row[2] == 'BASE' or row[0] == prefix:
                # The immutable base pin is also retained after that UID receives a delta.
                base_id = prefix + '0' * _MODEL_ORDINAL_WIDTH
                indexed = exact(_ASSESSMENT_UID, base_id)
                legacy = exact(_ASSESSMENT_HEAD, fence['base_head_sha256']) if fence['base_head_sha256'] else None
                entry = self._assessment_base_instances(legacy, session).get(instance_id) if legacy else None
                expected = (base_id, canonical(entry), 'BASE') if entry is not None else None
                need(indexed == expected, 'ASSESSMENT_DELTA_INSTANCE_INDEX_CHANGED')
            else:
                indexed = exact(_ASSESSMENT_DELTA, decode(row[1]))
                need(row[2] == 'INDEXED' and indexed is not None, 'ASSESSMENT_DELTA_INSTANCE_INDEX_CHANGED')
                item, _ = self._assessment_decode_delta(indexed, session)
                need(row[0] == prefix + self._model_ordinal(item['ordinal']) and item['current']['scope']['component_instance_id'] == instance_id,
                     'ASSESSMENT_DELTA_INSTANCE_INDEX_CHANGED')
                entry = {k: item[k] for k in ('current','result_ref')}
            if instance_id == value['current']['scope']['component_instance_id']:
                need(entry == {k: value[k] for k in ('current','result_ref')}, 'ASSESSMENT_DELTA_INSTANCE_INDEX_CHANGED')
            if entry is not None:
                need(set(entry) == {'current', 'result_ref'} and entry['current']['scope']['component_instance_id'] == instance_id
                     and all(entry['current']['scope'].get(k) == v for k,v in session.items()), 'ASSESSMENT_DELTA_INSTANCE_INDEX_CHANGED')
            if entry is not None:
                from copy import deepcopy
                logical['current_instances'] = {instance_id: deepcopy(entry)}
            else:
                logical['current_instances'] = {}
        return {'head_sha256': pin, 'value': logical, 'storage_format': ASSESSMENT_HEAD_STORAGE_FORMAT,
                'ordinal': value['ordinal'], 'legacy_prep_rowid': fence['legacy_prep_rowid']}

    def append_assessment_head(self, session, current, result_ref, expected_head_sha256, *, storage_format=None, compact=False):
        key = self._assessment_session_key(session)
        need(storage_format in (None, ASSESSMENT_HEAD_STORAGE_FORMAT), 'ASSESSMENT_HEAD_STORAGE_FORMAT_REQUIRED')
        instance_id = current['scope']['component_instance_id']
        db = self.owner._db
        with self.owner._transaction():
            use_delta = storage_format == ASSESSMENT_HEAD_STORAGE_FORMAT
            old = self.assessment_head(session, instance_id=instance_id) if use_delta else self.assessment_head(session)
            need(not old or 'storage_format' not in old or use_delta, 'ASSESSMENT_HEAD_STORAGE_FORMAT_NOT_SELECTED')
            if old is not None and old["value"]["current"] == current and old["value"]["result_ref"] == result_ref:
                return (self.assessment_head(session, compact=compact) if use_delta else
                        {'head_sha256': old['head_sha256'], 'value': self._assessment_project_head(old['value'], None, compact)})
            need((old["head_sha256"] if old else None) == expected_head_sha256, "CANONICAL_SESSION_HEAD_COMPARE_AND_SWAP")
            retained = dict(old["value"].get("current_instances", {})) if old else {}
            if old is not None and retained.get(instance_id, {}).get("current") != current:
                seen = db.execute('SELECT id FROM records WHERE scope=? AND kind=? AND id=?',
                                  (key, _ASSESSMENT_SEEN, current['preparation_id'])).fetchone() if use_delta else None
                if seen is None and use_delta:
                    seen = db.execute('SELECT id FROM records WHERE scope=? AND kind=? AND id>? AND id<? LIMIT 1',
                        (key, _ASSESSMENT_SEEN, current['preparation_id'] + ':', current['preparation_id'] + ';')).fetchone()
                prep_row = db.execute('SELECT rowid FROM reviewed_material_preparations WHERE id=?', (current['preparation_id'],)).fetchone()
                legacy = (not use_delta or 'storage_format' not in old or
                          prep_row is not None and prep_row[0] <= old['legacy_prep_rowid'])
                if seen is None and legacy:
                    seen = db.execute("SELECT id FROM records WHERE scope=? AND kind=? AND json_extract(payload,'$.current.preparation_id')=? LIMIT 1",
                                      (key, _ASSESSMENT_HEAD, current['preparation_id'])).fetchone()
                if seen is None:
                    _require_online_archive_identity(db, 'assessment_capture', current['preparation_id'], scope=key)
                need(seen is None, "HISTORICAL_CAPTURE_REPLAY_CANNOT_REPLACE_CURRENT_HEAD")
            prepared = self.preparation(current["preparation_id"], current["scope"], current["input_sha256"])
            need(digest(prepared) == current["input_sha256"] and all(current["scope"].get(k) == v for k,v in session.items()),
                 "CANONICAL_SESSION_HEAD_PREPARATION_JOIN")
            if result_ref is not None:
                saved = self.read_result(result_ref["result_id"], result_ref["result_sha256"], current["scope"])
                need(saved["result"]["input_sha256"] == current["input_sha256"], "CANONICAL_SESSION_HEAD_RESULT_JOIN")
            if use_delta:
                self._append_assessment_delta(key, session, old, current, result_ref, instance_id)
            else:
                retained[instance_id] = {"current": current, "result_ref": result_ref}
                value = {"schema_version": "mas-canonical-assessment-head/1.0", "session": session,
                    "previous_head_sha256": expected_head_sha256, "current": current, "result_ref": result_ref,
                    "current_instances": retained}
                db.execute('INSERT INTO records VALUES (?,?,?,?,?)',
                           (key, _ASSESSMENT_HEAD, digest(value), canonical(value), 'ACCEPTED'))
            self.mark_model_publication_change(current["scope"])
        return self.assessment_head(session, compact=compact)

    def _append_assessment_delta(self, key, session, old, current, result_ref, uid):
        db = self.owner._db
        ordinal = (old or {}).get('ordinal', 0) + 1
        previous = old['head_sha256'] if old else None
        value = {'schema_version': ASSESSMENT_HEAD_STORAGE_FORMAT, 'session': session, 'ordinal': ordinal,
                 'previous_head_sha256': previous, 'current': current, 'result_ref': result_ref}
        raw = canonical(value); pin = sha(raw); position = self._model_ordinal(ordinal)
        identity = position + ':' + pin; locator = canonical(identity)
        def insert(kind, record_id, payload, status):
            db.execute('INSERT INTO records VALUES (?,?,?,?,?)', (key, kind, record_id, payload, status))
        def set_current(kind, record_id, payload):
            db.execute('INSERT INTO records VALUES (?,?,?,?,?) ON CONFLICT(scope,kind,id) DO UPDATE SET payload=excluded.payload,state=excluded.state',
                       (key, kind, record_id, payload, 'CURRENT'))
        if ordinal == 1:
            legacy = self.assessment_head(session) if old else None
            fence = {'schema_version': 'mas-canonical-assessment-head-fence/2.0', 'session': session,
                     'storage_format': ASSESSMENT_HEAD_STORAGE_FORMAT, 'base_head_sha256': previous,
                     'first_delta_id': identity, 'legacy_prep_rowid': db.execute('SELECT COALESCE(MAX(rowid),0) FROM reviewed_material_preparations').fetchone()[0]}
            insert(_ASSESSMENT_HEAD, digest(fence), canonical(fence), 'ACCEPTED')
            for member, binding in (legacy['value']['current_instances'] if legacy else {}).items():
                prefix = member.encode('utf-8').hex() + ':'
                base_id = prefix + '0' * _MODEL_ORDINAL_WIDTH
                insert(_ASSESSMENT_UID, base_id, canonical(binding), 'BASE')
                insert(_ASSESSMENT_UID, prefix, canonical(base_id), 'BASE')
        insert(_ASSESSMENT_DELTA, identity, raw, 'ACCEPTED')
        insert(_ASSESSMENT_HASH, pin, locator, 'INDEXED')
        db.execute('INSERT OR IGNORE INTO records VALUES (?,?,?,?,?)',
                   (key, _ASSESSMENT_SEEN, current['preparation_id'], locator, 'INDEXED'))
        insert(_ASSESSMENT_SEEN, current['preparation_id'] + ':' + position, locator, 'INDEXED')
        prefix = uid.encode('utf-8').hex() + ':'
        insert(_ASSESSMENT_UID, prefix + position, locator, 'INDEXED')
        set_current(_ASSESSMENT_UID, prefix, locator)
        set_current(_ASSESSMENT_TAIL, 'current', locator)

    def assessment_operation_state(self, current):
        with self.owner._mutex:
            row = self.owner._db.execute("SELECT id FROM reviewed_material_jobs WHERE prep=?", (current["preparation_id"],)).fetchone()
            if row is None:
                self.preparation(current["preparation_id"], current["scope"], current["input_sha256"])
                return {"state": "PREPARED", "sealed_result": None}
            return self.status(row[0], current["scope"], current["input_sha256"])

    def known_preparation_state(self, preparation_id, scope, input_sha):
        with self.owner._mutex:
            row = self.owner._db.execute("SELECT id FROM reviewed_material_preparations WHERE id=?", (preparation_id,)).fetchone()
            if row is None:
                _require_online_archive_identity(self.owner._db, 'preparation', preparation_id)
                need(self.owner._db.execute("SELECT 1 FROM reviewed_material_jobs WHERE prep=? LIMIT 1",
                    (preparation_id,)).fetchone() is None, "ORIGINAL_JOB_WITHOUT_PREPARATION_OUTCOME_UNKNOWN")
                return {"state": "NOT_STARTED", "sealed_result": None}
            return self.assessment_operation_state({"preparation_id": preparation_id, "scope": scope, "input_sha256": input_sha})

    @staticmethod
    def _model_ordinal(ordinal):
        need(type(ordinal) is int and 0 < ordinal < 10**_MODEL_ORDINAL_WIDTH, 'MODEL_DELTA_ORDINAL_REQUIRED')
        return f'{ordinal:0{_MODEL_ORDINAL_WIDTH}d}'

    @staticmethod
    def _decode_model_delta(row, session):
        record_id, raw, state = row
        value = decode(raw)
        ordinal = ReviewedMaterialStore._model_ordinal(value.get('ordinal'))
        record_sha = sha(raw)
        need(state == 'ACCEPTED' and value.get('schema_version') == MODEL_HEAD_STORAGE_FORMAT
             and value.get('session') == session and record_id == ordinal + ':' + record_sha
             and value.get('operation') in ('select', 'component', 'reference', 'analysis'),
             'MODEL_DELTA_RECORD_HASH_OR_SCOPE')
        fields = {'schema_version', 'session', 'operation', 'ordinal', 'previous_head_sha256'}
        operation = value['operation']
        if operation == 'select':
            fields.add('model_ref')
            if 'current_snapshot_bindings_sha256' in value:
                fields.add('current_snapshot_bindings_sha256')
                need(type(value['current_snapshot_bindings_sha256']) is str and len(value['current_snapshot_bindings_sha256']) == 64,
                     'MODEL_CURRENT_SNAPSHOT_SELECTION_BINDINGS')
        else:
            fields.update(('selection_ordinal', 'selection_head_sha256', 'analysis_intent_ref'))
            fields.update(('intent_ref',) if operation == 'analysis' else ('instance_id', 'bindings'))
        need(set(value) == fields, 'MODEL_DELTA_RECORD_FIELDS_REQUIRED')
        return value, record_sha

    def _model_delta_selection(self, key, session, tail, tail_sha):
        if tail['operation'] == 'select':
            return tail, tail_sha
        record_id = self._model_ordinal(tail['selection_ordinal']) + ':' + tail['selection_head_sha256']
        row = self.owner._db.execute('SELECT id,payload,state FROM records WHERE scope=? AND kind=? AND id=?',
            (key, _MODEL_DELTA, record_id)).fetchone()
        need(row is not None, 'MODEL_DELTA_SELECTION_REQUIRED')
        selection, selection_sha = self._decode_model_delta(row, session)
        need(selection['operation'] == 'select' and selection_sha == tail['selection_head_sha256']
             and selection['ordinal'] < tail['ordinal'], 'MODEL_DELTA_SELECTION_JOIN')
        return selection, selection_sha

    def _model_delta_tail(self, key, session, fence):
        need(set(fence) == {'schema_version', 'session', 'selection_ordinal', 'selection_head_sha256',
                            'previous_head_sha256', 'storage_format'}
             and fence['selection_ordinal'] == 1 and fence['storage_format'] == MODEL_HEAD_STORAGE_FORMAT,
             'MODEL_DELTA_FORMAT_FENCE_REQUIRED')
        db = self.owner._db
        current = db.execute('SELECT payload,state FROM records WHERE scope=? AND kind=? AND id=?',
            (key, _MODEL_TAIL, 'tail')).fetchone()
        row = db.execute('SELECT id,payload,state FROM records WHERE scope=? AND kind=? ORDER BY id DESC LIMIT 1',
            (key, _MODEL_DELTA)).fetchone()
        need(row is not None, 'MODEL_DELTA_TAIL_REQUIRED')
        need(current == (canonical(row[0]), 'CURRENT'), 'MODEL_DELTA_CURRENT_TAIL_CHANGED')
        tail, tail_sha = self._decode_model_delta(row, session)
        selection, selection_sha = self._model_delta_selection(key, session, tail, tail_sha)
        first_id = self._model_ordinal(1) + ':' + fence['selection_head_sha256']
        row = db.execute('SELECT id,payload,state FROM records WHERE scope=? AND kind=? AND id=?',
            (key, _MODEL_DELTA, first_id)).fetchone()
        need(row is not None, 'MODEL_DELTA_FORMAT_FENCE_JOIN')
        first, _ = self._decode_model_delta(row, session)
        need(first['operation'] == 'select' and first['previous_head_sha256'] == fence['previous_head_sha256'],
             'MODEL_DELTA_FORMAT_FENCE_JOIN')
        if fence['previous_head_sha256'] is not None:
            previous = db.execute('SELECT payload,state FROM records WHERE scope=? AND kind=? AND id=?',
                (key, _MODEL_HEAD, fence['previous_head_sha256'])).fetchone()
            need(previous is not None and previous[1] == 'ACCEPTED' and sha(previous[0]) == fence['previous_head_sha256'],
                 'MODEL_DELTA_LEGACY_ANCESTOR_CHANGED')
        if tail['ordinal'] > 1:
            prior_id = self._model_ordinal(tail['ordinal'] - 1) + ':' + tail['previous_head_sha256']
            row = self.owner._db.execute('SELECT id,payload,state FROM records WHERE scope=? AND kind=? AND id=?',
                (key, _MODEL_DELTA, prior_id)).fetchone()
            need(row is not None, 'MODEL_DELTA_PREVIOUS_HEAD_REQUIRED')
            prior, prior_sha = self._decode_model_delta(row, session)
            need(tail['operation'] == 'select'
                 or (prior_sha if prior['operation'] == 'select' else prior['selection_head_sha256']) == selection_sha,
                 'MODEL_DELTA_PREVIOUS_SELECTION_CHANGED')
        return tail, tail_sha, selection, selection_sha

    @staticmethod
    def _model_delta_index(selection_sha, operation, uid):
        return f'{_MODEL_DELTA}_{selection_sha}_{operation}', uid.encode('utf-8').hex() + ':'

    def _model_delta_instance(self, key, session, head, operation, uid):
        index_kind, prefix = self._model_delta_index(head['selection_head_sha256'], operation, uid)
        db = self.owner._db
        current = db.execute('SELECT payload,state FROM records WHERE scope=? AND kind=? AND id=?',
            (key, index_kind, prefix)).fetchone()
        row = db.execute('SELECT id,payload,state FROM records WHERE scope=? AND kind=? AND id>? AND id<? ORDER BY id DESC LIMIT 1',
            (key, index_kind, prefix, prefix[:-1]+';')).fetchone()
        tail = head['_verified_tail']
        if tail['operation'] == operation and tail.get('instance_id') == uid:
            need(row is not None and row[0] == prefix + self._model_ordinal(tail['ordinal']),
                 'MODEL_DELTA_INSTANCE_INDEX_REQUIRED')
        if row is None:
            need(current is None, 'MODEL_DELTA_INSTANCE_INDEX_REQUIRED')
            selection = head.get('_current_snapshot_selection')
            base = self._current_snapshot_bindings(selection) if selection is not None else {}
            return {field:base[field][uid] for field in _MODEL_MAPS[operation] if uid in base.get(field, {})}
        indexed_id, raw, state = row
        need(current == (raw, 'CURRENT'), 'MODEL_DELTA_INSTANCE_CURRENT_CHANGED')
        record_id = decode(raw)
        row = db.execute('SELECT id,payload,state FROM records WHERE scope=? AND kind=? AND id=?',
            (key, _MODEL_DELTA, record_id)).fetchone()
        need(state == 'INDEXED' and row is not None, 'MODEL_DELTA_INSTANCE_INDEX_REQUIRED')
        delta, _ = self._decode_model_delta(row, session)
        need(indexed_id == prefix + self._model_ordinal(delta['ordinal'])
             and delta['ordinal'] <= head['delta_ordinal'] and delta['operation'] == operation
             and delta['instance_id'] == uid and delta['selection_head_sha256'] == head['selection_head_sha256'],
             'MODEL_DELTA_INSTANCE_INDEX_JOIN')
        bindings = delta['bindings']
        need(type(bindings) is dict and set(bindings) == set(_MODEL_MAPS[operation]), 'MODEL_DELTA_EXACT_BINDINGS_REQUIRED')
        return bindings

    def _model_delta_value(self, key, session, tail, tail_sha, selection, selection_sha, *, task=None):
        held = task.get('head') if task is not None else None
        if held is not None:
            ordinal, previous, value = held
            need(selection['ordinal'] <= ordinal <= tail['ordinal'], 'MODEL_DELTA_ANALYSIS_PREFIX_REGRESSED')
            value = {**value, 'previous_head_sha256': tail['previous_head_sha256']}
        else:
            ordinal, previous = selection['ordinal'], selection_sha
            value = {'schema_version': 'mas-canonical-model-head/1.0', 'session': session,
                     'accepted_model_ref': selection['model_ref'], 'component_inputs': {},
                     'previous_head_sha256': tail['previous_head_sha256'],
                     **self._current_snapshot_bindings(selection)}
        if tail['operation'] == 'select':
            return value
        value['selection_head_sha256'] = selection_sha
        first = self._model_ordinal(ordinal + 1) + ':'
        last = self._model_ordinal(tail['ordinal']) + ':g'
        rows = self.owner._db.execute('SELECT id,payload,state FROM records WHERE scope=? AND kind=? AND id>=? AND id<? ORDER BY id',
            (key, _MODEL_DELTA, first, last))
        expected_indexes, copied_maps = {}, set()
        for row in rows:
            delta, record_sha = self._decode_model_delta(row, session)
            need(delta['ordinal'] == ordinal + 1 and delta['previous_head_sha256'] == previous
                 and delta['selection_ordinal'] == selection['ordinal'] and delta['selection_head_sha256'] == selection_sha,
                 'MODEL_DELTA_CONTIGUOUS_CHAIN_REQUIRED')
            operation = delta['operation']
            if operation == 'analysis':
                value['analysis_intent_ref'] = delta['intent_ref']
            else:
                uid = delta['instance_id']
                need(set(delta['bindings']) == set(_MODEL_MAPS[operation]), 'MODEL_DELTA_EXACT_BINDINGS_REQUIRED')
                for field, binding in delta['bindings'].items():
                    if held is not None and field not in copied_maps:
                        value[field] = dict(value.get(field, {}))
                        copied_maps.add(field)
                    value.setdefault(field, {})[uid] = binding
                index_kind, prefix = self._model_delta_index(selection_sha, operation, uid)
                index = expected_indexes.setdefault(index_kind, {})
                index[prefix + self._model_ordinal(delta['ordinal'])] = (row[0], 'INDEXED')
                index[prefix] = (row[0], 'CURRENT')
            need(delta['analysis_intent_ref'] == value.get('analysis_intent_ref'), 'MODEL_DELTA_ANALYSIS_INTENT_CHAIN')
            ordinal, previous = delta['ordinal'], record_sha
        need(ordinal == tail['ordinal'] and previous == tail_sha, 'MODEL_DELTA_EXACT_TAIL_REQUIRED')
        if held is None:
            for operation in _MODEL_MAPS:
                index_kind, _ = self._model_delta_index(selection_sha, operation, '')
                rows = self.owner._db.execute('SELECT id,payload,state FROM records WHERE scope=? AND kind=?', (key, index_kind))
                indexes = {row_id: (decode(raw), status) for row_id, raw, status in rows}
                need(indexes == expected_indexes.get(index_kind, {}), 'MODEL_DELTA_INSTANCE_INDEX_CHANGED')
        else:
            for index_kind, entries in expected_indexes.items():
                for index_id, expected in entries.items():
                    raw = self.owner._db.execute('SELECT payload,state FROM records WHERE scope=? AND kind=? AND id=?',
                                                 (key, index_kind, index_id)).fetchone()
                    need(raw is not None and (decode(raw[0]), raw[1]) == expected, 'MODEL_DELTA_INSTANCE_INDEX_CHANGED')
        if task is not None and not self.owner._db.in_transaction:
            task['head'] = (ordinal, previous, value)
        return value

    def _current_snapshot_bindings(self, selection):
        pin = selection.get('current_snapshot_bindings_sha256')
        if pin is None:
            return {}
        ref = selection['model_ref']
        row = self.owner._db.execute('SELECT payload,state FROM records WHERE scope=? AND kind=? AND id=?',
            (self._model_document_key(ref['scope']),_MODEL_SELECTION_BINDINGS,ref['preparation_id'])).fetchone()
        need(row is not None and row[1] == sha(row[0]) == pin, 'MODEL_CURRENT_SNAPSHOT_SELECTION_BINDINGS')
        base = decode(row[0])
        need(type(base) is dict and set(base) == {'component_inputs','component_adoptions','reference_results'}
             and all(type(rows) is dict for rows in base.values())
             and base['component_inputs'].keys() == base['component_adoptions'].keys()
             and base['reference_results'].keys() <= base['component_inputs'].keys(),
             'MODEL_CURRENT_SNAPSHOT_SELECTION_BINDINGS')
        return base

    def _append_model_delta(self, key, session, old, operation, *, model_ref=None, uid=None, bindings=None, intent_ref=None):
        prior_sha = old['head_sha256'] if old is not None else None
        previous_ordinal = (old or {}).get('delta_ordinal', 0)
        ordinal = previous_ordinal + 1
        delta = {'schema_version': MODEL_HEAD_STORAGE_FORMAT, 'session': session, 'operation': operation,
                 'ordinal': ordinal, 'previous_head_sha256': prior_sha}
        if operation == 'select':
            delta['model_ref'] = model_ref
            if bindings is not None:
                body = canonical(bindings)
                pin = sha(body)
                self.check_storage_capacity(len(body))
                self.owner._db.execute('INSERT INTO records VALUES (?,?,?,?,?)',
                    (self._model_document_key(model_ref['scope']),_MODEL_SELECTION_BINDINGS,model_ref['preparation_id'],body,pin))
                delta['current_snapshot_bindings_sha256'] = pin
        else:
            delta.update(selection_ordinal=old['selection_ordinal'], selection_head_sha256=old['selection_head_sha256'],
                analysis_intent_ref=intent_ref if operation == 'analysis' else old['value'].get('analysis_intent_ref'))
            if operation == 'analysis':
                delta['intent_ref'] = intent_ref
            else:
                delta.update(instance_id=uid, bindings=bindings)
        raw = canonical(delta)
        record_sha = sha(raw)
        ordinal_id = self._model_ordinal(ordinal)
        record_id = ordinal_id + ':' + record_sha
        db = self.owner._db
        if previous_ordinal == 0:
            fence = {'schema_version': _MODEL_FENCE, 'session': session, 'selection_ordinal': ordinal,
                'selection_head_sha256': record_sha, 'previous_head_sha256': prior_sha, 'storage_format': MODEL_HEAD_STORAGE_FORMAT}
            db.execute('INSERT INTO records VALUES (?,?,?,?,?)', (key, _MODEL_HEAD, digest(fence), canonical(fence), 'ACCEPTED'))
        db.execute('INSERT INTO records VALUES (?,?,?,?,?)', (key, _MODEL_DELTA, record_id, raw, 'ACCEPTED'))
        raw_id = canonical(record_id)
        db.execute('INSERT INTO records VALUES (?,?,?,?,?) ON CONFLICT(scope,kind,id) DO UPDATE SET payload=excluded.payload',
            (key, _MODEL_TAIL, 'tail', raw_id, 'CURRENT'))
        if uid is not None:
            index_kind, prefix = self._model_delta_index(old['selection_head_sha256'], operation, uid)
            db.execute('INSERT INTO records VALUES (?,?,?,?,?)', (key, index_kind, prefix + ordinal_id, raw_id, 'INDEXED'))
            db.execute('INSERT INTO records VALUES (?,?,?,?,?) ON CONFLICT(scope,kind,id) DO UPDATE SET payload=excluded.payload',
                (key, index_kind, prefix, raw_id, 'CURRENT'))


    def model_head(self, session, *, verified_model_ref=None, analysis_view=False):
        """Accepted native selection is independent of scientific job completion."""
        return self._model_head(session, verified_model_ref=verified_model_ref, analysis_view=analysis_view)

    @contextmanager
    def model_analysis_scope(self, session, model_ref, model):
        """Retain the one exact immutable model for this original serial analysis."""
        with self.owner._mutex:
            db = self.owner._db
            need(not db.in_transaction and getattr(self, '_model_analysis_scope', None) is None,
                 'MODEL_ANALYSIS_SCOPE_ALREADY_ACTIVE_OR_TRANSACTION')
            scope = model_ref['scope']
            sha256 = model_ref['input_sha256']
            raw = canonical(model)
            need(model['scope'] == scope and model['schema_version'] == 'mas-canonical-accepted-model-snapshot/1.0'
                 and model_ref['preparation_id'] == 'accepted-model-snapshot:' + sha256
                 and all(scope.get(key) == value for key, value in session.items()) and sha(raw) == sha256,
                 'MODEL_ANALYSIS_EXACT_ORIGINAL_MODEL_REQUIRED')
            original, payload_sha = self._read_preparation(model_ref['preparation_id'], scope, sha256)
            need(canonical(original) == raw, 'MODEL_ANALYSIS_EXACT_ORIGINAL_MODEL_REQUIRED')
            objects = {obj['instance_id']: obj for obj in original['objects']}
            indexes = {obj['instance_id']: index for index, obj in enumerate(original['objects'])}
            need(len(objects) == len(original['objects']), 'MODEL_ANALYSIS_DUPLICATE_COMPONENT_IDENTITY')
            self._model_analysis_scope = {
                'db': db, 'thread': get_ident(), 'session': canonical(session), 'model_ref': canonical(model_ref),
                'version': db.execute('PRAGMA data_version').fetchone()[0], 'model': original, 'objects': objects,
                'transactions': len(self.owner._ordinary_transaction_errors),
                'sha': sha256, 'payload_sha': payload_sha, 'scope': canonical(scope), 'preparation_id': model_ref['preparation_id']}
        try:
            yield indexes
        finally:
            with self.owner._mutex:
                self._model_analysis_scope = None

    def _active_model_analysis(self, session, model_ref):
        task = getattr(self, '_model_analysis_scope', None)
        if task is None:
            return None
        if task.get('invalidated'):
            raise ValueError('MODEL_ANALYSIS_ORIGINAL_SCOPE_INVALIDATED')
        if task['model_ref'] != canonical(model_ref) or task['session'] != canonical(session):
            self._invalidate_model_analysis(task)
            return None
        db = self.owner._db
        if (task['thread'] != get_ident() or db is not task['db'] or
                db.execute('PRAGMA data_version').fetchone()[0] != task['version']):
            self._invalidate_model_analysis(task)
            raise ValueError('MODEL_ANALYSIS_ORIGINAL_CONNECTION_CHANGED')
        row = db.execute('SELECT scope,input_sha,payload_sha FROM reviewed_material_preparations WHERE id=?',
                         (task['preparation_id'],)).fetchone()
        if row != (task['scope'], task['sha'], task['payload_sha']):
            self._invalidate_model_analysis(task)
            raise ValueError('MODEL_ANALYSIS_EXACT_ORIGINAL_MODEL_REQUIRED')
        transactions = self.owner._ordinary_transaction_errors
        if any(record['unknown'] for record in transactions[task['transactions']:]):
            self._invalidate_model_analysis(task)
            raise ValueError('MODEL_ANALYSIS_ORIGINAL_TRANSACTION_UNCONFIRMED')
        task['transactions'] = len(transactions)
        return task

    @staticmethod
    def _invalidate_model_analysis(task):
        task.clear()
        task['invalidated'] = True

    def model_selection_locator(self, session):
        """Read the exact selection locator without materializing its preparation."""
        head = self._model_head(session, for_write=True, locator_only=True)
        if head is None:
            return None
        return {'accepted_model_ref': head['value']['accepted_model_ref'],
                'model_head_sha256': head['selection_head_sha256']}

    def model_component_binding(self, session, instance_id, *, verified_model_ref=None):
        """Read one accepted component without expanding unrelated v2 bindings."""
        need(type(instance_id) is str and bool(instance_id), 'MODEL_COMPONENT_INSTANCE_REQUIRED')
        key = self._assessment_session_key(session)
        with self.owner._mutex:
            head = self._model_head(session, verified_model_ref=verified_model_ref, for_write=True)
            if head is None:
                return None
            value = head['value']
            if 'storage_format' in head:
                bindings = self._model_delta_instance(key, session, head, 'component', instance_id)
                current = bindings.get('component_inputs')
                adoption = bindings.get('component_adoptions')
            else:
                current = value.get('component_inputs', {}).get(instance_id)
                adoption = value.get('component_adoptions', {}).get(instance_id)
            return {'accepted_model_ref': value['accepted_model_ref'],
                    'scientific_input_ref': current, 'component_adoption': adoption}

    def _model_head(self, session, *, verified_model_ref=None, for_write=False, locator_only=False, analysis_view=False):
        key = self._assessment_session_key(session)
        with self.owner._mutex:
            db = self.owner._db
            row = db.execute("SELECT id,payload,state FROM records WHERE scope=? AND kind=? ORDER BY rowid DESC LIMIT 1",
                (key, _MODEL_HEAD)).fetchone()
            value = decode(row[1]) if row is not None else None
            if row is not None:
                need(row[2] == "ACCEPTED" and value["session"] == session and row[0] == digest(value),
                     "MODEL_SAVED_HEAD_HASH_OR_SCOPE")
            if value is not None and value.get('schema_version') == _MODEL_FENCE:
                tail, tail_sha, selection, selection_sha = self._model_delta_tail(key, session, value)
                ref = selection['model_ref']
                head = {'head_sha256': tail_sha, 'selection_head_sha256': selection_sha,
                        'storage_format': MODEL_HEAD_STORAGE_FORMAT, 'selection_ordinal': selection['ordinal'],
                        'delta_ordinal': tail['ordinal']}
                if for_write:
                    head['_verified_tail'] = tail
                    if 'current_snapshot_bindings_sha256' in selection and not locator_only:
                        head['_current_snapshot_selection'] = selection
                    value = {'accepted_model_ref': ref, 'analysis_intent_ref': tail.get('analysis_intent_ref')}
                else:
                    task = self._active_model_analysis(session, ref) if analysis_view else None
                    value = self._model_delta_value(key, session, tail, tail_sha, selection, selection_sha, task=task)
            else:
                need(db.execute('SELECT 1 FROM records WHERE scope=? AND kind IN (?,?) LIMIT 1',
                    (key, _MODEL_TAIL, _MODEL_DELTA)).fetchone() is None, 'MODEL_DELTA_FORMAT_FENCE_REQUIRED')
                if value is None:
                    return None
                need(value.get('schema_version') == 'mas-canonical-model-head/1.0', 'MODEL_SAVED_HEAD_SCHEMA_REQUIRED')
                ref = value['accepted_model_ref']
                head = {'head_sha256': row[0], 'selection_head_sha256': value.get('selection_head_sha256', row[0])}
            need(all(ref["scope"].get(k) == v for k,v in session.items()), "MODEL_SAVED_HEAD_PREPARATION_JOIN")
            if locator_only:
                # This locator cannot authorize a capture, result or saved projection.
                return {**head, 'value': {'accepted_model_ref': ref}}
            if self._active_model_analysis(session, ref) is not None:
                return {**head, 'value': value}
            if verified_model_ref == ref:
                # The publisher still holds this exact decoded immutable model.
                # Recheck original bytes and the join without another JSON traversal.
                stored = self.owner._db.execute(
                    "SELECT scope,input_sha,payload,payload_sha FROM reviewed_material_preparations WHERE id=?",
                    (ref["preparation_id"],)).fetchone()
                need(stored is not None and stored[0] == canonical(ref["scope"]) and type(stored[2]) is bytes
                     and sha(stored[2]) == stored[3] and stored[1] == ref["input_sha256"],
                     "MODEL_SAVED_HEAD_PREPARATION_JOIN")
                if stored[3] != stored[1]:
                    manifest = decode(stored[2])
                    need(type(manifest) is dict and manifest.get('schema_version') == MODEL_SNAPSHOT_STORAGE_FORMAT,
                         'MODEL_SAVED_HEAD_PREPARATION_JOIN')
                    self._read_current_model_manifest(ref['scope'], ref['input_sha256'], manifest)
            else:
                model = self.preparation(ref["preparation_id"], ref["scope"], ref["input_sha256"])
                need(digest(model) == ref["input_sha256"] and model.get("schema_version") == "mas-canonical-accepted-model-snapshot/1.0"
                     and model["scope"] == ref["scope"], "MODEL_SAVED_HEAD_PREPARATION_JOIN")
            return {**head, 'value': value}

    def append_model_head(self, session, model_ref, expected_head_sha256, *, storage_format=None):
        need(storage_format in (None, MODEL_HEAD_STORAGE_FORMAT), 'MODEL_HEAD_STORAGE_FORMAT_REQUIRED')
        with self.owner._transaction():
            old = self._model_head(session, for_write=True)
            if old is not None and old['value']['accepted_model_ref'] == model_ref:
                return self.model_head(session) if 'storage_format' in old else old
            self._append_model_selection(session, model_ref, expected_head_sha256, storage_format, old)
        return self.model_head(session)

    def _append_model_selection(self, session, model_ref, expected_head_sha256, storage_format, old, *, bindings=None,
                                new_preparation=False):
        key = self._assessment_session_key(session)
        need((old['head_sha256'] if old else None) == expected_head_sha256, 'MODEL_HEAD_COMPARE_AND_SWAP')
        need(not old or 'storage_format' not in old or storage_format == MODEL_HEAD_STORAGE_FORMAT,
             'MODEL_HEAD_V2_EXPLICIT_FORMAT_REQUIRED')
        model = self.preparation(model_ref['preparation_id'], model_ref['scope'], model_ref['input_sha256'])
        need(digest(model) == model_ref['input_sha256'] and model['scope'] == model_ref['scope']
             and model.get('schema_version') == _ACCEPTED_MODEL
             and all(model_ref['scope'].get(k) == v for k,v in session.items()), 'MODEL_HEAD_EXACT_PREPARATION_JOIN')
        if not new_preparation:
            db = self.owner._db
            seen = db.execute("SELECT id FROM records WHERE scope=? AND kind=? AND json_extract(payload,'$.accepted_model_ref.preparation_id')=? LIMIT 1",
                (key,_MODEL_HEAD,model_ref['preparation_id'])).fetchone()
            if seen is None and old and 'storage_format' in old:
                seen = db.execute("SELECT id FROM records WHERE scope=? AND kind=? AND json_extract(payload,'$.model_ref.preparation_id')=? LIMIT 1",
                    (key,_MODEL_DELTA,model_ref['preparation_id'])).fetchone()
            if seen is None:
                _require_online_archive_identity(db, 'model_capture', model_ref['preparation_id'], scope=key)
            need(seen is None, 'HISTORICAL_MODEL_REPLAY_CANNOT_REPLACE_CURRENT_HEAD')
        if storage_format == MODEL_HEAD_STORAGE_FORMAT:
            self._append_model_delta(key, session, old, 'select', model_ref=model_ref, bindings=bindings)
        else:
            value = {'schema_version':'mas-canonical-model-head/1.0','session':session,
                     'accepted_model_ref':model_ref,'component_inputs':{},'previous_head_sha256':expected_head_sha256}
            self.owner._db.execute('INSERT INTO records VALUES (?,?,?,?,?)',
                (key,_MODEL_HEAD,digest(value),canonical(value),'ACCEPTED'))
        self.mark_model_publication_change(session, selection=True)

    def _same_model_component_adoption(self, prepared, current, model_ref, current_object, *, source=None):
        source_ref = prepared['accepted_model_ref']
        if self._model_document_key(source_ref['scope']) != self._model_document_key(model_ref['scope']):
            return None
        try:
            if source is None:
                source = self.preparation(source_ref['preparation_id'],source_ref['scope'],source_ref['input_sha256'])
        except AcceptedModelSnapshotRetired:
            if not self.retired_model_input_matches(source_ref,model_ref,current,prepared,current_object):
                return None
        else:
            need(digest(source)==source_ref['input_sha256'] and source['scope']==source_ref['scope'],
                 'MODEL_REUSE_ORIGINAL_ACCEPTED_MODEL_HASH')
            before = next((obj for obj in source['objects'] if obj['instance_id']==current_object['instance_id']),None)
            if before is None or _model_reuse_operands(before) != _model_reuse_operands(current_object):
                return None
            field = _reused_native_observation(prepared,source,source_ref,before,before)
            observed = current_object.get(field)
            if type(observed) is not dict or canonical(_native_scientific_operands(prepared['capture']['observation'])) != canonical(_native_scientific_operands(observed)):
                return None
        actual = self.assessment_operation_state(current)
        return {'schema_version':'mas-model-scientific-input-adoption/1.0','accepted_model_ref':model_ref,
                'source_accepted_model_ref':source_ref,'scientific_input_ref':current,'instance_id':current_object['instance_id'],
                'native_observation_sha256':digest(_native_scientific_operands(prepared['capture']['observation'])),
                'original_result_ref':{k:actual['sealed_result'][k] for k in ('result_id','result_sha256')} if actual['state']=='COMPLETED' else None,
                'scientific_execution_performed':False}

    def _carry_model_snapshot_bindings(self, previous, previous_model, model_ref, model):
        inputs, adoptions, ranges = {}, {}, {}
        prior = previous['value']
        previous_ref = prior['accepted_model_ref']
        scope_key = model_run_scope(model)
        if not scope_key or model_run_scope(previous_model) != scope_key:
            return {'component_inputs':{}, 'component_adoptions':{}, 'reference_results':{}}
        objects = {obj['instance_id']:obj for obj in model['objects']}
        for uid,current in prior.get('component_inputs',{}).items():
            if uid not in objects:
                continue
            prepared = self.preparation(current['preparation_id'],current['scope'],current['input_sha256'])
            need(prepared['scope'] == current['scope'] and digest(prepared) == current['input_sha256']
                 and current['scope']['component_instance_id'] == uid and type(prepared.get('accepted_model_ref')) is dict,
                 'MODEL_CURRENT_SNAPSHOT_COMPONENT_PREIMAGE_CHANGED')
            if prepared['accepted_model_ref'] != previous_ref and prepared.get('model_run_scope_sha256') != scope_key:
                continue
            source = previous_model if prepared['accepted_model_ref'] == previous_ref else None
            adoption = self._same_model_component_adoption(prepared,current,model_ref,objects[uid],source=source)
            if adoption is None:
                continue
            inputs[uid], adoptions[uid] = current, adoption
            saved_range = prior.get('reference_results',{}).get(uid)
            if saved_range is not None and saved_range['current'] == current:
                ranges[uid] = saved_range
        return {'component_inputs':inputs,'component_adoptions':adoptions,'reference_results':ranges}

    def publish_current_model_snapshot(self, session, model_ref, model, expected_head_sha256, *, storage_format,
                                       reserve=nullcontext, before_write=None):
        """Stage object contents and publish through the existing serial model head."""
        scope, input_sha, preparation_id = (model_ref[key] for key in ('scope','input_sha256','preparation_id'))
        need(storage_format == MODEL_SNAPSHOT_STORAGE_FORMAT and model['scope'] == scope
             and preparation_id == 'accepted-model-snapshot:' + input_sha and digest(model) == input_sha
             and all(scope.get(key) == value for key,value in session.items()), 'MODEL_CURRENT_SNAPSHOT_EXACT_ORIGINAL_REF')
        manifest, objects = _model_snapshot_manifest(model)
        raw = canonical(manifest)
        with reserve(len(raw) + sum(map(len, objects.values()))):
            if before_write is not None:
                before_write()
            return self._publish_serialized_model_snapshot(session, model_ref, model, expected_head_sha256,
                                                           manifest, objects, raw)

    def _publish_serialized_model_snapshot(self, session, model_ref, model, expected_head_sha256, manifest, objects, raw):
        scope, input_sha, preparation_id = (model_ref[key] for key in ('scope','input_sha256','preparation_id'))
        key = self._model_document_key(scope)
        with self.owner._transaction():
            db = self.owner._db
            need(getattr(self, '_model_analysis_scope', None) is None, 'MODEL_CURRENT_SNAPSHOT_ANALYSIS_STILL_HELD')
            old = self._model_head(session, for_write=True)
            if old is not None and old['value']['accepted_model_ref'] == model_ref:
                need(canonical(self.preparation(preparation_id,scope,input_sha)) == canonical(model),
                     'MODEL_CURRENT_SNAPSHOT_ORIGINAL_READBACK_CHANGED')
                return self.model_head(session)
            need((old['head_sha256'] if old else None) == expected_head_sha256, 'MODEL_HEAD_COMPARE_AND_SWAP')
            self._require_unretired_model_snapshot(preparation_id,scope,input_sha)
            _require_online_archive_identity(db,'preparation',preparation_id)
            need(db.execute('SELECT 1 FROM reviewed_material_preparations WHERE id=?',(preparation_id,)).fetchone() is None,
                 'HISTORICAL_MODEL_REPLAY_CANNOT_REPLACE_CURRENT_HEAD')
            prior = self._current_model_snapshot_pointer(scope)
            prior_ref = prior['ref'] if prior is not None else None
            known_hashes = {}
            bindings = None
            if prior_ref is not None:
                prior_manifest = self._stored_current_model_manifest(prior_ref)
                known_hashes = {item['instance_id']:item['sha256'] for item in prior_manifest['objects']}
            if old is not None:
                selected = old['value']['accepted_model_ref']
                if self._model_document_key(selected['scope']) == key:
                    previous_head = self._model_head(session, verified_model_ref=selected)
                else:
                    self._park_model_snapshot_head(old)
                    previous_head = self._parked_model_snapshot_head(session,prior) if prior is not None else None
                if previous_head is not None and previous_head['value'].get('component_inputs'):
                    source_ref = previous_head['value']['accepted_model_ref']
                    source_model = self.preparation(source_ref['preparation_id'],source_ref['scope'],source_ref['input_sha256'])
                    bindings = self._carry_model_snapshot_bindings(previous_head,source_model,model_ref,model)
            for object_sha, object_raw in objects.items():
                stored = db.execute('SELECT payload,state FROM records WHERE scope=? AND kind=? AND id=?',
                                    (key,_MODEL_OBJECT,object_sha)).fetchone()
                if stored is None:
                    self.check_storage_capacity(len(object_raw))
                    db.execute('INSERT INTO records VALUES (?,?,?,?,?)', (key,_MODEL_OBJECT,object_sha,object_raw,object_sha))
                else:
                    need(stored == (object_raw,object_sha), 'MODEL_CURRENT_SNAPSHOT_OBJECT_CHANGED')
            self._prepare_in_original_transaction(preparation_id,scope,input_sha,raw)
            self._append_model_selection(session,model_ref,expected_head_sha256,MODEL_HEAD_STORAGE_FORMAT,old,
                                         bindings=bindings,new_preparation=True)
            current_hashes = {item['instance_id']:item['sha256'] for item in manifest['objects']}
            summary = {'schema_version':'mas-current-model-sync-summary/1.0','ref':model_ref,
                'changed_instance_ids':sorted(uid for uid in known_hashes.keys() | current_hashes.keys()
                                              if known_hashes.get(uid) != current_hashes.get(uid)),
                'accepted_instance_count':len(current_hashes),'outcome':'accepted'}
            self._write_model_snapshot_pointer(key,{'ref':model_ref,'summary':summary,'parked_head_ref':None})
            if prior_ref is not None and prior_ref != model_ref:
                session_key = self._assessment_session_key(session)
                need(db.execute('SELECT 1 FROM records WHERE scope=? AND kind=? AND id=?',
                                (session_key,_MODEL_DOCUMENT_PENDING,key)).fetchone() is None,
                     'MODEL_CURRENT_SNAPSHOT_PRIOR_RETIREMENT_PENDING')
                retained = canonical({'ref':prior_ref,'replacement_ref':model_ref})
                db.execute('INSERT INTO records VALUES (?,?,?,?,?)',
                           (session_key,_MODEL_DOCUMENT_PENDING,key,retained,sha(retained)))
        return self.model_head(session)

    def _pending_model_snapshot_pair(self, session, document_key, raw, payload_sha):
        value = decode(raw)
        need(payload_sha == sha(raw) and set(value) == {'ref','replacement_ref'}
             and value['ref'] != value['replacement_ref']
             and all(self._model_document_key(ref['scope']) == document_key
                     and all(ref['scope'].get(k) == v for k,v in session.items())
                     for ref in value.values()), 'MODEL_CURRENT_SNAPSHOT_RETIREMENT_ORIGINAL_PREDECESSOR')
        return value

    def pending_model_snapshot_successors(self, session):
        """Read only this session's indexed pending pairs and current document locators."""
        with self.owner._mutex:
            key = self._assessment_session_key(session)
            rows = self.owner._db.execute('SELECT id,payload,state FROM records WHERE scope=? AND kind=? ORDER BY id',
                                          (key,_MODEL_DOCUMENT_PENDING))
            successors = []
            for row in rows:
                ref = self._pending_model_snapshot_pair(session,*row)['replacement_ref']
                need(self.current_model_snapshot_ref(ref['scope']) == ref,
                     'MODEL_CURRENT_SNAPSHOT_RETIREMENT_SELECTION_CHANGED')
                successors.append(ref)
            return successors

    def pending_model_snapshot_retirement(self, model_ref):
        with self.owner._mutex:
            scope = model_ref['scope']
            session = {key:scope[key] for key in _MODEL_DOCUMENT_FIELDS if key != 'native_document_unique_id'}
            document_key = self._model_document_key(scope)
            row = self.owner._db.execute('SELECT payload,state FROM records WHERE scope=? AND kind=? AND id=?',
                (self._assessment_session_key(session),_MODEL_DOCUMENT_PENDING,document_key)).fetchone()
            if row is None:
                return None
            value = self._pending_model_snapshot_pair(session,document_key,*row)
            need(value['replacement_ref'] == model_ref,
                 'MODEL_CURRENT_SNAPSHOT_RETIREMENT_ORIGINAL_PREDECESSOR')
            return value['ref']

    def _write_model_reuse_witnesses(self, source_ref, source, retained):
        key = self._model_document_key(source_ref['scope'])
        originals = {obj['instance_id']:obj for obj in source['objects']}
        need(type(retained) is list and len({digest(ref) for ref in retained}) == len(retained),
             'MODEL_CURRENT_SNAPSHOT_RETIREMENT_INPUT_REFS')
        for ref in retained:
            need(type(ref) is dict and set(ref) == {'preparation_id','scope','input_sha256'},
                 'MODEL_CURRENT_SNAPSHOT_RETIREMENT_INPUT_REFS')
            prepared = self.preparation(ref['preparation_id'],ref['scope'],ref['input_sha256'])
            uid = ref['scope']['component_instance_id']
            obj = originals.get(uid)
            need(digest(prepared) == ref['input_sha256'] and prepared['scope'] == ref['scope']
                 and prepared.get('accepted_model_ref') == source_ref and obj is not None
                 and ref['scope']['component_category'] == obj['component_id']
                 and all(ref['scope'].get(k) == source_ref['scope'].get(k) for k in
                         ('project_id','assessment_session_id','catalogue_ref','native_document_unique_id')),
                 'MODEL_CURRENT_SNAPSHOT_RETIREMENT_INPUT_SCOPE')
            field = _reused_native_observation(prepared,source,source_ref,obj,obj)
            raw = canonical({'schema_version':'mas-retired-model-scientific-input-witness/1.0',
                 'source_model_ref':source_ref,'scientific_input_ref':ref,'instance_id':uid,'observation_field':field,
                 'object_operands_sha256':_model_reuse_operands(obj),
                 'original_observation_sha256':digest(prepared['capture']['observation'])})
            self.check_storage_capacity(len(raw))
            self.owner._db.execute('INSERT INTO records VALUES (?,?,?,?,?)',
                                   (key,_MODEL_REUSE_WITNESS,digest([source_ref,ref]),raw,sha(raw)))

    def retired_model_input_matches(self, source_ref, model_ref, scientific_ref, prepared, current_object):
        with self.owner._mutex:
            key = self._model_document_key(source_ref['scope'])
            if key != self._model_document_key(model_ref['scope']):
                return False
            try:
                self._require_unretired_model_snapshot(source_ref['preparation_id'],source_ref['scope'],source_ref['input_sha256'])
            except AcceptedModelSnapshotRetired:
                pass
            else:
                return False
            row = self.owner._db.execute('SELECT payload,state FROM records WHERE scope=? AND kind=? AND id=?',
                (key,_MODEL_REUSE_WITNESS,digest([source_ref,scientific_ref]))).fetchone()
            if row is None:
                return False
            value = decode(row[0])
            need(row[1] == sha(row[0]) and set(value) == {'schema_version','source_model_ref','scientific_input_ref',
                'instance_id','observation_field','object_operands_sha256','original_observation_sha256'}
                 and value['schema_version'] == 'mas-retired-model-scientific-input-witness/1.0'
                 and value['source_model_ref'] == source_ref and value['scientific_input_ref'] == scientific_ref
                 and value['observation_field'] in _MODEL_CAPTURE_FIELDS
                 and prepared['accepted_model_ref'] == source_ref and prepared['scope'] == scientific_ref['scope']
                 and digest(prepared) == scientific_ref['input_sha256']
                 and digest(prepared['capture']['observation']) == value['original_observation_sha256'],
                 'MODEL_CURRENT_SNAPSHOT_REUSE_WITNESS_CHANGED')
            observed = current_object.get(value['observation_field'])
            return (current_object['instance_id'] == value['instance_id']
                    and _model_reuse_operands(current_object) == value['object_operands_sha256']
                    and type(observed) is dict and canonical(_native_scientific_operands(observed))
                    == canonical(_native_scientific_operands(prepared['capture']['observation'])))

    def _write_model_lifecycle_witnesses(self, source_ref, source, retained):
        from unified_assessment_r1.lifecycle_event_scope import _event_operands
        key = self._model_document_key(source_ref['scope'])
        originals = {obj['instance_id']:obj for obj in source['objects']}
        need(type(retained) is list and len({digest(item) for item in retained}) == len(retained),
             'MODEL_CURRENT_SNAPSHOT_RETIREMENT_LIFECYCLE_BINDINGS')
        for binding in retained:
            need(type(binding) is dict and set(binding) == {'instance_id','version_id'},
                 'MODEL_CURRENT_SNAPSHOT_RETIREMENT_LIFECYCLE_BINDINGS')
            obj = originals.get(binding['instance_id'])
            need(obj is not None and obj['component_id'] == 'external_wall'
                 and obj['identity_binding']['version_id'] == binding['version_id']
                 and type(obj.get('native_observation')) is dict,
                 'MODEL_CURRENT_SNAPSHOT_RETIREMENT_LIFECYCLE_SOURCE_CHANGED')
            raw = canonical({'source_model_ref':source_ref,'component_binding':binding,
                 'object_operands_sha256':_model_reuse_operands(obj),
                 'event_operands_sha256':digest(_event_operands(obj['native_observation']))})
            self.check_storage_capacity(len(raw))
            self.owner._db.execute('INSERT INTO records VALUES (?,?,?,?,?)',
                (key,_MODEL_EVENT_WITNESS,digest([source_ref,binding['instance_id']]),raw,sha(raw)))

    def retired_model_lifecycle_witness(self, source_ref, instance_id):
        with self.owner._mutex:
            key = self._model_document_key(source_ref['scope'])
            try:
                self._require_unretired_model_snapshot(source_ref['preparation_id'],source_ref['scope'],source_ref['input_sha256'])
            except AcceptedModelSnapshotRetired:
                pass
            else:
                return None
            row = self.owner._db.execute('SELECT payload,state FROM records WHERE scope=? AND kind=? AND id=?',
                (key,_MODEL_EVENT_WITNESS,digest([source_ref,instance_id]))).fetchone()
            if row is None:
                return None
            value = decode(row[0])
            need(row[1] == sha(row[0]) and set(value) == {'source_model_ref','component_binding',
                'object_operands_sha256','event_operands_sha256'} and value['source_model_ref'] == source_ref
                 and value['component_binding']['instance_id'] == instance_id,
                 'MODEL_CURRENT_SNAPSHOT_LIFECYCLE_WITNESS_CHANGED')
            return value

    def retired_model_choice_thickness(self, target):
        key = self._model_document_key(target['scope'])
        with self.owner._mutex:
            row = self.owner._db.execute('SELECT payload,state FROM records WHERE scope=? AND kind=? AND id=?',
                (key,'canonical_model_choice_thickness_witness_v1',digest(target))).fetchone()
            if row is None:
                return None
            raw, checksum = row
            witness = decode(raw)
            need(sha(raw) == checksum and canonical(witness) == raw
                 and set(witness) == {'source_model_ref','target','thickness'} and witness['target'] == target
                 and digest(witness['thickness']) == target['thickness_sha256'],
                 'MODEL_RETIRED_SOURCE_CHOICE_WITNESS_CHANGED')
            source = witness['source_model_ref']
            marker = self.owner._db.execute('SELECT payload,state FROM records WHERE scope=? AND kind=? AND id=?',
                (key,_MODEL_SNAPSHOT_RETIREMENT,source['preparation_id'])).fetchone()
            need(marker is not None and sha(marker[0]) == marker[1] and decode(marker[0])['retired_ref'] == source
                 and all(target['scope'].get(field) == source['scope'][field] for field in _MODEL_DOCUMENT_FIELDS),
                 'MODEL_RETIRED_SOURCE_CHOICE_PROVENANCE_CHANGED')
            return witness['thickness']

    def retire_replaced_model_snapshot(self, session, predecessor_ref, successor_ref, *, verify_retirement):
        """Retire one original replaced document only inside the Owner-authorized transaction."""
        scope = predecessor_ref['scope']
        key = self._model_document_key(scope)
        need(predecessor_ref != successor_ref and key == self._model_document_key(successor_ref['scope'])
             and all(scope.get(k) == v for k,v in session.items()), 'MODEL_CURRENT_SNAPSHOT_RETIREMENT_SCOPE_CHANGED')
        with self.owner._transaction():
            db = self.owner._db
            need(getattr(self,'_model_analysis_scope',None) is None, 'MODEL_CURRENT_SNAPSHOT_ANALYSIS_STILL_HELD')
            row = db.execute("SELECT payload,state FROM records WHERE scope=? AND kind=? AND id='current'",
                             (key,_MODEL_DOCUMENT_CURRENT)).fetchone()
            need(row is not None and row[1] == sha(row[0]) and decode(row[0])['ref'] == successor_ref,
                 'MODEL_CURRENT_SNAPSHOT_RETIREMENT_SELECTION_CHANGED')
            try:
                prior = self.preparation(predecessor_ref['preparation_id'],scope,predecessor_ref['input_sha256'])
            except AcceptedModelSnapshotRetired:
                return False
            need(self.pending_model_snapshot_retirement(successor_ref) == predecessor_ref,
                 'MODEL_CURRENT_SNAPSHOT_RETIREMENT_ORIGINAL_PREDECESSOR')
            successor = self.preparation(successor_ref['preparation_id'],successor_ref['scope'],successor_ref['input_sha256'])
            # The existing serial Owner proves exact settled effects and adopted inputs.
            proof = verify_retirement(predecessor_ref,successor_ref,prior,successor)
            need(type(proof) is dict and set(proof) == {'predecessor_ref','successor_ref','unsettled_operations',
                 'unconverted_dependencies','retained_scientific_input_refs','retained_lifecycle_bindings','retained_source_choices'}
                 and proof['predecessor_ref'] == predecessor_ref and proof['successor_ref'] == successor_ref
                 and proof['unsettled_operations'] == [] and proof['unconverted_dependencies'] == [],
                 'MODEL_CURRENT_SNAPSHOT_RETIREMENT_DEPENDENCIES')
            self._write_model_reuse_witnesses(predecessor_ref,prior,proof['retained_scientific_input_refs'])
            self._write_model_lifecycle_witnesses(predecessor_ref,prior,proof['retained_lifecycle_bindings'])
            for choice in proof['retained_source_choices']:
                target, thickness = choice['target'], choice['thickness']
                need(set(choice) == {'target','thickness'} and digest(thickness) == target['thickness_sha256']
                     and all(target['scope'].get(field) == scope[field] for field in _MODEL_DOCUMENT_FIELDS),
                     'MODEL_RETIRED_SOURCE_CHOICE_PROVENANCE_CHANGED')
                witness = canonical({'source_model_ref':predecessor_ref,'target':target,'thickness':thickness})
                db.execute('INSERT INTO records VALUES (?,?,?,?,?)',
                           (key,'canonical_model_choice_thickness_witness_v1',digest(target),witness,sha(witness)))
            prior_manifest, prior_content = _model_snapshot_manifest(prior)
            _, surviving_content = _model_snapshot_manifest(successor)
            marker = {'schema_version':'mas-accepted-model-snapshot-retirement/1.0','retired_ref':predecessor_ref,
                      'replacement_ref':successor_ref,'outcome':'retired','instance_count':len(prior_manifest['objects'])}
            raw = canonical(marker)
            db.execute('INSERT INTO records VALUES (?,?,?,?,?)',
                       (key,_MODEL_SNAPSHOT_RETIREMENT,predecessor_ref['preparation_id'],raw,sha(raw)))
            removed = db.execute('DELETE FROM reviewed_material_preparations WHERE id=? AND scope=? AND input_sha=?',
                                 (predecessor_ref['preparation_id'],canonical(scope),predecessor_ref['input_sha256']))
            need(removed.rowcount == 1, 'MODEL_CURRENT_SNAPSHOT_RETIREMENT_PREIMAGE_CHANGED')
            for content_sha in prior_content.keys()-surviving_content.keys():
                db.execute('DELETE FROM records WHERE scope=? AND kind=? AND id=?', (key,_MODEL_OBJECT,content_sha))
            db.execute('DELETE FROM records WHERE scope=? AND kind=? AND id=?',
                       (key,_MODEL_SELECTION_BINDINGS,predecessor_ref['preparation_id']))
            db.execute('DELETE FROM records WHERE scope=? AND kind=? AND id=?',
                       (self._assessment_session_key(session),_MODEL_DOCUMENT_PENDING,key))
            pointer = self._current_model_snapshot_pointer(successor_ref['scope'])
            self._write_model_snapshot_pointer(key,{**pointer,'summary':{**pointer['summary'],
                'predecessor_retirement':'retired'}})
            if pointer['parked_head_ref'] is None:
                self.mark_model_publication_change(session)
        return True

    def model_snapshot_retirement_summary(self, model_ref):
        with self.owner._mutex:
            pointer = self._current_model_snapshot_pointer(model_ref['scope'])
            if pointer is None or pointer['ref'] != model_ref:
                return None
            summary = pointer['summary']
            predecessor = self.pending_model_snapshot_retirement(model_ref)
            return {**summary,'predecessor_retirement':'pending' if predecessor is not None
                    else summary.get('predecessor_retirement','no_predecessor')}

    def bind_model_component(self, session, model_ref, current):
        """A late scientific completion may retain history, never select a model."""
        key = self._assessment_session_key(session)
        with self.owner._transaction():
            old = self._model_head(session, verified_model_ref=model_ref, for_write=True)
            if old is None or old['value']['accepted_model_ref'] != model_ref:
                return False
            prepared = self.preparation(current['preparation_id'], current['scope'], current['input_sha256'])
            task = self._active_model_analysis(session, model_ref)
            model = task['model'] if task is not None else self.preparation(
                model_ref['preparation_id'], model_ref['scope'], model_ref['input_sha256'])
            need(digest(prepared) == current['input_sha256'],'MODEL_COMPONENT_EXACT_ORIGINAL_INPUT_HASH')
            uid = current['scope']['component_instance_id']
            current_object = task['objects'].get(uid) if task is not None else next(
                (obj for obj in model['objects'] if obj['instance_id'] == uid), None)
            need(current_object is not None
                and current['scope']['native_document_unique_id'] == model['scope']['native_document_unique_id']
                and all(current['scope'].get(k) == v for k,v in session.items()), 'MODEL_COMPONENT_NATIVE_SCOPE_JOIN')
            source_ref=prepared.get('accepted_model_ref')
            need(type(source_ref) is dict,'MODEL_COMPONENT_ORIGINAL_ACCEPTED_INPUT_REF_REQUIRED')
            adoption=None
            if source_ref!=model_ref:
                adoption = self._same_model_component_adoption(prepared,current,model_ref,current_object)
                need(adoption is not None, 'MODEL_REUSE_EXACT_INSTANCE_MATERIAL_GEOMETRY_QUANTITY_JOIN')
            if 'storage_format' in old:
                bindings = {'component_inputs': current, 'component_adoptions': adoption}
                if self._model_delta_instance(key, session, old, 'component', uid) == bindings:
                    return True
                self._append_model_delta(key, session, old, 'component', uid=uid, bindings=bindings)
            else:
                refs = dict(old['value'].get('component_inputs', {}))
                adoptions=dict(old['value'].get('component_adoptions',{}))
                if refs.get(uid) == current and adoptions.get(uid)==adoption:
                    return True
                refs[uid] = current
                adoptions[uid]=adoption
                value = {**old['value'], 'component_inputs': refs, 'selection_head_sha256': old['selection_head_sha256'],
                    'component_adoptions':adoptions,'previous_head_sha256': old['head_sha256']}
                self.owner._db.execute('INSERT INTO records VALUES (?,?,?,?,?)',
                    (key, _MODEL_HEAD, digest(value), canonical(value), 'ACCEPTED'))
            self.mark_model_publication_change(session, uid)
        return True

    def model_history(self, session, limit=32):
        need(type(limit) is int and 0 < limit <= 32, 'MODEL_HISTORY_BOUNDED_REF_LIST_REQUIRED')
        key = self._assessment_session_key(session)
        with self.owner._mutex:
            refs = []
            deltas = self.owner._db.execute("SELECT id,payload,state FROM records WHERE scope=? AND kind=? AND json_extract(payload,'$.operation')='select' ORDER BY rowid DESC LIMIT ?",
                (key, _MODEL_DELTA, limit)).fetchall()
            if deltas:
                self._model_head(session, for_write=True)
            for row in deltas:
                selection, _ = self._decode_model_delta(row, session)
                ref = selection['model_ref']
                try:
                    self._require_unretired_model_snapshot(ref['preparation_id'],ref['scope'],ref['input_sha256'])
                except AcceptedModelSnapshotRetired:
                    continue
                refs.append(ref)
            rows = self.owner._db.execute("SELECT id,payload FROM records WHERE scope=? AND kind=? AND json_extract(payload,'$.selection_head_sha256') IS NULL ORDER BY rowid DESC LIMIT ?",
                (key, _MODEL_HEAD, limit - len(refs))).fetchall()
            for sha,payload in rows:
                value = decode(payload)
                need(digest(value) == sha and value['session'] == session, 'MODEL_HISTORY_HEAD_HASH_OR_SCOPE')
                ref = value['accepted_model_ref']
                try:
                    self._require_unretired_model_snapshot(ref['preparation_id'],ref['scope'],ref['input_sha256'])
                except AcceptedModelSnapshotRetired:
                    continue
                if ref not in refs:
                    refs.append(ref)
                    if len(refs) == limit:
                        break
            return refs

    def adopted_model_analysis_predecessor(self, session, model_ref):
        """One exact sealed Path B intent retained for current-model display."""
        key = self._assessment_session_key(session)
        with self.owner._mutex:
            row = self.owner._db.execute('SELECT payload,state FROM records WHERE scope=? AND kind=? AND id=?',
                (key, 'canonical_model_adopted_analysis_predecessor_v1', 'current')).fetchone()
            if row is None:
                return None
            raw, checksum = row
            value = decode(raw)
            need(sha(raw) == checksum and canonical(value) == raw
                 and set(value) == {'model_ref','intent_ref','result_ref'}, 'MODEL_ADOPTED_ANALYSIS_PREDECESSOR_CHANGED')
            if value['model_ref'] != model_ref:
                return None
            ref = value['intent_ref']
            intent = self.preparation(ref['preparation_id'],ref['scope'],ref['input_sha256'])
            state = self.assessment_operation_state(ref)
            saved = state.get('sealed_result')
            need(intent['accepted_model_ref'] == model_ref and intent['path_id'] == 'Path_B'
                 and state['state'] == 'COMPLETED' and saved is not None
                 and value['result_ref'] == {field: saved[field] for field in ('result_id','result_sha256')},
                 'MODEL_ADOPTED_ANALYSIS_PREDECESSOR_CHANGED')
            return {'intent_ref':ref,'intent':intent,'sealed_result':saved}

    def bind_model_analysis(self, session, model_ref, intent_ref):
        key = self._assessment_session_key(session)
        with self.owner._transaction():
            old = self._model_head(session, for_write=True)
            if old is None or old['value']['accepted_model_ref'] != model_ref:
                return False
            body = self.preparation(intent_ref['preparation_id'],intent_ref['scope'],intent_ref['input_sha256'])
            need(digest(body) == intent_ref['input_sha256'] and body.get('schema_version') == 'mas-canonical-model-analysis-intent/1.0'
                and body.get('accepted_model_ref') == model_ref and intent_ref['scope'] == model_ref['scope'],
                'MODEL_ANALYSIS_EXACT_ORIGINAL_INTENT_JOIN')
            predecessor = old['value'].get('analysis_intent_ref')
            if predecessor == intent_ref:
                return True
            if body.get('operation_generation_sha256') is not None and predecessor is not None:
                prior_intent = self.preparation(predecessor['preparation_id'],predecessor['scope'],predecessor['input_sha256'])
                need(prior_intent.get('accepted_model_ref') == model_ref, 'MODEL_ADOPTED_ANALYSIS_PREDECESSOR_CHANGED')
                if prior_intent.get('path_id') == 'Path_B':
                    state = self.assessment_operation_state(predecessor)
                    saved = state.get('sealed_result')
                    result = saved['result'] if saved is not None else {}
                    status = (result.get('facts') or result).get('analysis_status')
                    if state['state'] == 'COMPLETED' and status in ('COMPLETED','WAITING','STOPPED'):
                        raw = canonical({'model_ref':model_ref,'intent_ref':predecessor,
                            'result_ref':{field:saved[field] for field in ('result_id','result_sha256')}})
                        self.owner._db.execute('INSERT INTO records(scope,kind,id,payload,state) VALUES (?,?,?,?,?) '
                            'ON CONFLICT(scope,kind,id) DO UPDATE SET payload=excluded.payload,state=excluded.state',
                            (key,'canonical_model_adopted_analysis_predecessor_v1','current',raw,sha(raw)))
            if 'storage_format' in old:
                self._append_model_delta(key, session, old, 'analysis', intent_ref=intent_ref)
            else:
                value = {**old['value'], 'analysis_intent_ref': intent_ref, 'selection_head_sha256': old['selection_head_sha256'],
                    'previous_head_sha256': old['head_sha256']}
                self.owner._db.execute('INSERT INTO records VALUES (?,?,?,?,?)',
                    (key,_MODEL_HEAD,digest(value),canonical(value),'ACCEPTED'))
            self.mark_model_publication_change(session)
        return True

    def bind_model_reference(self, session, model_ref, current, result_ref):
        key = self._assessment_session_key(session)
        with self.owner._transaction():
            old = self._model_head(session, for_write=True)
            if old is None or old['value']['accepted_model_ref'] != model_ref:
                return False
            uid=current['scope']['component_instance_id']
            delta = 'storage_format' in old
            component = (self._model_delta_instance(key, session, old, 'component', uid) if delta else
                {field: old['value'].get(field, {}).get(uid) for field in _MODEL_MAPS['component']})
            need(component.get('component_inputs')==current,'MODEL_REFERENCE_CURRENT_COMPONENT_INPUT_REQUIRED')
            saved=self.read_result(result_ref['result_id'],result_ref['result_sha256'],current['scope'])
            actual=self.assessment_operation_state(current)
            prepared=self.preparation(current['preparation_id'],current['scope'],current['input_sha256'])
            source_model_ref=prepared.get('accepted_model_ref')
            need(saved['result'].get('facts',{}).get('schema_version') in ('gwp-environment-uuid-at-model-layer-thickness/1.1','gwp-environment-uuid-at-model-layer-thickness/1.2','gwp-environment-uuid-at-model-layer-thickness/1.3','gwp-environment-uuid-at-model-layer-thickness/1.4','gwp-environment-uuid-at-model-layer-thickness/1.5')
                and saved['result']['facts']['resolved_reference_inputs'].get('accepted_model_ref')==source_model_ref
                and (source_model_ref==model_ref or (component.get('component_adoptions') or {}).get('scientific_input_ref')==current)
                and actual['state']=='COMPLETED' and saved['result']['facts'].get('actual_result_ref')==
                    {key:actual['sealed_result'][key] for key in ('result_id','result_sha256')},
                'MODEL_REFERENCE_EXACT_ORIGINAL_RESULT_JOIN')
            value_ref={'current':current,'result_ref':result_ref}
            if delta:
                bindings = {'reference_results': value_ref}
                if self._model_delta_instance(key, session, old, 'reference', uid) == bindings:
                    return True
                self._append_model_delta(key, session, old, 'reference', uid=uid, bindings=bindings)
            else:
                refs=dict(old['value'].get('reference_results',{}))
                if refs.get(uid)==value_ref:
                    return True
                refs[uid]=value_ref
                value={**old['value'],'reference_results':refs,'selection_head_sha256':old['selection_head_sha256'],
                    'previous_head_sha256':old['head_sha256']}
                self.owner._db.execute('INSERT INTO records VALUES(?,?,?,?,?)',
                    (key,_MODEL_HEAD,digest(value),canonical(value),'ACCEPTED'))
            self.mark_model_publication_change(session, uid)
        return True


    def model_bound_job_states(self, session, model_ref, intent_ref):
        """Read exact component/model job scopes on the same original connection."""
        with self.owner._mutex:
            need(self.owner._db is not None, 'STORE_CLOSED')
            head = self.model_head(session)
            need(head is not None and head['value'].get('accepted_model_ref') == model_ref
                 and head['value'].get('analysis_intent_ref') == intent_ref,
                 'MODEL_FAILURE_EXACT_ORIGINAL_HEAD_REQUIRED')
            inputs = head['value'].get('component_inputs')
            need(type(inputs) is dict, 'MODEL_FAILURE_COMPONENT_INPUTS_REQUIRED')
            def jobs_at(scope, excluded_preparation=None):
                rows = self.owner._db.execute(
                    'SELECT j.id,p.id,p.input_sha FROM reviewed_material_jobs j '
                    'JOIN reviewed_material_preparations p ON p.id=j.prep WHERE p.scope=? ORDER BY j.id',
                    (canonical(scope),)).fetchall()
                jobs = []
                for job, prep, input_sha in rows:
                    if prep == excluded_preparation:
                        continue
                    state = self.status(job, scope, input_sha)
                    saved = state['sealed_result']
                    jobs.append({'job_id': job, 'preparation_ref': {'preparation_id': prep,
                        'scope': scope, 'input_sha256': input_sha}, 'state': state['state'],
                        'result_ref': {key: saved[key] for key in ('result_id', 'result_sha256')} if saved else None})
                return jobs
            components = []
            for uid, current in sorted(inputs.items()):
                need(type(current) is dict and set(current) == {'preparation_id', 'scope', 'input_sha256'}
                     and current['scope'].get('component_instance_id') == uid
                     and all(current['scope'].get(key) == model_ref['scope'].get(key) for key in
                             ('project_id', 'assessment_session_id', 'catalogue_ref', 'native_document_unique_id')),
                     'MODEL_FAILURE_COMPONENT_SCOPE_JOIN')
                frozen = self.preparation(current['preparation_id'], current['scope'], current['input_sha256'])
                need(digest(frozen) == current['input_sha256'] and frozen.get('scope') == current['scope'],
                     'MODEL_FAILURE_EXACT_FROZEN_COMPONENT_REQUIRED')
                components.append({'instance_id': uid, 'scientific_input_ref': current,
                                   'job_states': jobs_at(current['scope'])})
            return {'model_head_sha256': head['head_sha256'], 'component_inputs_sha256': digest(inputs),
                    'model_scope_job_states': jobs_at(model_ref['scope'], intent_ref['preparation_id']),
                    'components': components}
