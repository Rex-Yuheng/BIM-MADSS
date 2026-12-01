"""Main-assessment adapters over accepted native facts and the existing kernels."""
from copy import deepcopy
from .canonical_env_evaluator import digest
from .canonical_preparation import need

CAPTURE = 'mas-canonical-component-native-capture/1.1'
COMPACT_CAPTURE = 'mas-canonical-component-native-capture/1.2'
_NATIVE_DOCUMENT_FIELDS = ('document_unique_id', 'document_version_guid', 'document_is_modified')
INPUT = 'mas-component-assessment-native-input/1.0'
from .catalogue.capture_selection import ADAPTERS


def applicability(binding, profile, use, selected, context, coverage_binder=None):
    """Bind an exact imported functional Use to this actual-quantity adapter.

    Software-owner qualification covers this native mapping, not new source
    evidence or project compliance. Event-service permissions are separate.
    """
    from .canonical_preparation import binding_applicability
    need(use.get('use_id') == binding['qualified_Use_ref']['use_id']
        and use.get('source_profile_id') == binding['source_profile_id']
        and use.get('canonical_slot_id') == binding['canonical_slot_id'],
        'ASSESSMENT_EXACT_INDEXED_FUNCTIONAL_USE_REQUIRED')
    pointers = profile.get('qualified_facet_pointers')
    if selected or (profile.get('source_evidence') or {}).get('evidence_maturity') == 'user_provided' or pointers is None:
        return binding_applicability(binding, profile, use, selected, context, coverage_binder)
    chosen = {'qualified_Use_ref': deepcopy(binding['qualified_Use_ref']),
        'imported_record_ref': deepcopy(binding['imported_record_ref']),
        'ENV': bool(pointers.get('environment')), 'ECO': bool(pointers.get('initial_cost')),
        'ENV_reason': 'ASSESSMENT_FUNCTIONAL_USE_ENV_FACET_NOT_COVERED',
        'ECO_reason': 'ASSESSMENT_FUNCTIONAL_USE_INSTALLATION_FACET_NOT_COVERED',
        'ECO_scope': 'source_covered_initial_installation_only',
        'source_Use_scope': deepcopy(use.get('original_Use_identity_and_scope')),
        'applicability_basis': 'accepted_native_component_exact_indexed_functional_Use',
        'native_mapping_schema': INPUT,
        'project_compliance_claimed': False}
    declared = (profile.get('bounded_ENV') or {}).get('C_coverage')
    if (type(declared) is dict and declared.get('selected_C_modules') == ['C3', 'C4']
            and declared.get('process_relationship') == 'distinct' and pointers.get('environment')):
        from .canonical_preparation import source_ref
        chosen['C_coverage'] = {**deepcopy(declared),
            'source_selection_ref': source_ref(binding, pointers['environment'][0])}
        # An explicit current source declaration does not need an old-product
        # carry-forward mapping. The original kernel still validates its meaning.
        coverage_binder = None
    return binding_applicability(binding, profile, use, chosen, context, coverage_binder)


def capture_packet(model, obj, catalogue):
    return _capture_packet(model, obj, catalogue)


def native_expectation_document(capture):
    if capture.get('schema_version') == COMPACT_CAPTURE:
        return capture['native_expectation_document']
    return capture.get('native_expectation_after') or {}


def _capture_packet(model, obj, catalogue, *, verified_model_ref=None, object_index=None, compact_host=False):
    """Allow a serial option projection to carry its exact original Store join."""
    from .component_native_inputs import _assessment_native_inputs
    need(not compact_host or verified_model_ref is not None, 'COMPONENT_COMPACT_CAPTURE_EXACT_PARENT_REQUIRED')
    native = _assessment_native_inputs(model, obj, catalogue, verified_model_ref=verified_model_ref,
                                      object_index=object_index)
    pointer = native['native_observation_ref']['json_pointer'].rsplit('/', 1)[1]
    observation = deepcopy(obj.get(pointer) or {})
    need(observation.get('schema_version') == 'mas-native-component-observation/1.0'
         or obj.get('component_id')=='external_wall' and
         {'document','wall','state_before','state_after'}<=set(observation),
         'NATIVE_COMPONENT_SCIENTIFIC_ADAPTER_REQUIRES_SUPPORTED_CAPTURE')
    identity = {'accepted_model_ref': native['accepted_model_ref'],
                'component_instance_id': obj['instance_id'], 'component_category': obj['component_id'],
                'native_observation_ref': native['native_observation_ref']}
    sha = digest(identity)
    source = model['source_packet']
    host = ({'native_expectation_document': {key: deepcopy(source['native_expectation_after'][key])
                                          for key in _NATIVE_DOCUMENT_FIELDS}}
            if compact_host else {key: deepcopy(source[key]) for key in
                                  ('source_refs', 'host_binding', 'native_expectation_before', 'native_expectation_after')})
    return {'schema_version': COMPACT_CAPTURE if compact_host else CAPTURE, 'status': 'OBSERVED_NOT_ADMITTED',
        'assessment_scope': {key: deepcopy(model['scope'][key]) for key in
            ('project_id', 'assessment_session_id', 'catalogue_ref', 'native_document_unique_id')},
        'catalogue_ref': deepcopy(model['scope']['catalogue_ref']),
        'component_category': obj['component_id'], 'component_instance_id': obj['instance_id'],
        'accepted_model_ref': deepcopy(native['accepted_model_ref']),
        'request_id': 'canonical-component-assessment:' + sha,
        'snapshot_identity': {'snapshot_id': 'canonical-component-assessment-sha256:' + sha,
            'native_observation_sha256': native['native_observation_sha256'], 'full_model_snapshot': False},
        'observation': observation, 'assessment_native_inputs': native, **host}


def capture_scope(packet, selected, catalogue, native):
    from .catalogue.canonical_capture import required_slots
    need(packet.get('schema_version') in (CAPTURE, COMPACT_CAPTURE) and packet.get('status') == 'OBSERVED_NOT_ADMITTED'
         and native.get('schema_version') == INPUT and packet['assessment_native_inputs'] == native,
         'COMPONENT_ASSESSMENT_NATIVE_CAPTURE_REQUIRED')
    if packet['schema_version'] == COMPACT_CAPTURE:
        document = native_expectation_document(packet)
        need(type(document) is dict and set(document) == set(_NATIVE_DOCUMENT_FIELDS)
             and type(document['document_version_guid']) is str and bool(document['document_version_guid'])
             and type(document['document_is_modified']) is bool
             and document['document_unique_id'] == packet['assessment_scope']['native_document_unique_id']
             and not {'source_refs', 'host_binding', 'native_expectation_before', 'native_expectation_after'}.intersection(packet),
             'COMPONENT_COMPACT_CAPTURE_EXACT_PARENT_REQUIRED')
    submitted = packet['assessment_scope']; category = packet['component_category']
    need((category in ADAPTERS or category=='external_wall')
         and packet['catalogue_ref'] == catalogue['selected_ref'] == submitted['catalogue_ref'],
         'COMPONENT_NATIVE_SELECTED_CATALOGUE_CHANGED')
    need(all(submitted[key] == selected[key] for key in ('project_id', 'assessment_session_id'))
         and native['accepted_model_ref']['scope']['native_document_unique_id'] == submitted['native_document_unique_id'],
         'COMPONENT_NATIVE_SELECTED_PROJECT_DOCUMENT_SESSION_CHANGED')
    need(native['accepted_model_ref'] == packet['accepted_model_ref']
         and native['native_observation_sha256'] == digest(packet['observation'])
         and native['component_instance_id'] == packet['component_instance_id']
         and native['component_category'] == category,
         'COMPONENT_NATIVE_IDENTITY_OR_BYTES_CHANGED')
    identity = {'accepted_model_ref': native['accepted_model_ref'],
                'component_instance_id': packet['component_instance_id'], 'component_category': category,
                'native_observation_ref': native['native_observation_ref']}
    sha = digest(identity)
    need(packet['request_id'] == 'canonical-component-assessment:' + sha and packet['snapshot_identity'] == {
        'snapshot_id': 'canonical-component-assessment-sha256:' + sha,
        'native_observation_sha256': native['native_observation_sha256'], 'full_model_snapshot': False},
        'COMPONENT_ASSESSMENT_SNAPSHOT_IDENTITY_CHANGED')
    slots = [row['canonical_slot_id'] for row in native['slots']]
    expected = required_slots(catalogue, category, not_applicable=native.get('not_applicable_slot_ids', ()))
    need(len(slots) == len(set(slots)) and set(slots) <= set(expected),
         'COMPONENT_NATIVE_SLOT_INVENTORY_CHANGED')
    return {'schema_version': 'mas-canonical-assessment-scope/1.0',
        **{key: deepcopy(submitted[key]) for key in
            ('project_id', 'assessment_session_id', 'catalogue_ref', 'native_document_unique_id')},
        'snapshot_id': packet['snapshot_identity']['snapshot_id'],
        'component_instance_id': packet['component_instance_id'], 'component_category': category}


def binding_gaps(native, required):
    """Keep quantity/area gaps local; never authorize ambiguous slot attribution."""
    gaps = {}
    for row in native['input_gaps']:
        code = row['reason_code']; slot = row.get('canonical_slot_id')
        # Missing volume can leave area-priced installation usable, and vice versa.
        if code in ('FORMAL_NATIVE_COMPONENT_AREA_REQUIRED', 'FORMAL_NATIVE_TOTAL_THICKNESS_REQUIRED',
                    'EXACT_NATIVE_SLOT_VOLUME_REQUIRED', 'EXACT_NATIVE_SLOT_AREA_REQUIRED'):
            continue
        affected = [slot] if slot is not None else required
        for sid in affected:
            gaps.setdefault(sid, []).append(code)
    return gaps


def reference_area(capture, snapshot_id, instance_id):
    native = capture['assessment_native_inputs']; area = native['reference_area']
    need(native['component_instance_id'] == instance_id
         and native['native_observation_sha256'] == digest(capture['observation']),
         'COMPONENT_AREA_NATIVE_IDENTITY_CHANGED')
    if area['status'] != 'available':
        return None
    return {'basis': 'formal_component_reference_area', 'unit': 'm2',
        'value_lexeme': area['lexeme'], 'component_instance_id': instance_id, 'snapshot_id': snapshot_id,
        'binding_ref': {'accepted_model_ref': deepcopy(native['accepted_model_ref']),
            'json_pointer': area['source_pointer'], 'native_observation_sha256': native['native_observation_sha256']},
        'native_observation': deepcopy(area['native_source'])}
