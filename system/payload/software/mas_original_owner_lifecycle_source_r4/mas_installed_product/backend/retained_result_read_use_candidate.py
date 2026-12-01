"""Exact original-three G28 retained-result read use; no Store/ENV operation.

Pure validation creates no grant. Fixed installed read-use metadata is
separate from the current Source13 execution selection.
"""
import copy
import hashlib
import json

G22 = 'state-sha256:a991441af080f5c34e616f9d0bfeb5221c2e2aedced330d1038ddd532525e2d2'
G23 = 'state-sha256:7acfbc8c7f532baebe3ed958d2ee7be1e724b7d65c42c55770a7556be2f233d8'
SUBJECTS = {'M-EW-CORE-001': '1e1d23cc-c340-4bd7-9a6c-036ba3f83647',
            'M-EW-INSL-001': '76f1c302-5fa0-4b62-8a83-27a4ec8b35c2',
            'M-EW-INTF-001': '152db619-7b0a-4df7-aebf-5c93c301ae6a'}
SCOPE = {'case_id': '5dc79187-008d-4df5-b9de-768d49c693ac',
         'mode_session_id': 'f345b752-505b-45a1-9c8b-754f38532379',
         'component_id': '140d3db4-baa3-4d3b-8aaa-f389741284e1',
         'mode_id': 'material_mode', 'path_id': 'Path_A'}


class _RetainedReadRefusal(ValueError):
    def __init__(self, code):
        self.code = code
        super().__init__(code)


def need(ok, reason):
    if not ok:
        raise _RetainedReadRefusal(reason)


def canonical(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False,
                      separators=(',', ':'), allow_nan=False).encode()


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def document(raw):
    need(type(raw) is bytes and raw, 'ORIGINAL_BYTES_REQUIRED')
    def pairs(rows):
        result = {}
        for key, value in rows:
            need(key not in result, 'DUPLICATE_JSON_KEY')
            result[key] = value
        return result
    return json.loads(raw, object_pairs_hook=pairs,
                      parse_constant=lambda value: need(False, 'NONFINITE_JSON'))


def exact(raw, ref):
    need(type(ref) is dict and type(ref.get('bytes')) is int and
          len(raw) == ref['bytes'] and sha(raw) == ref['sha256'], 'EXACT_ORIGINAL_PIN')


def closed(value, fields, code):
    need(type(value) is dict and set(value) == set(fields.split()), code)


def _original_chain(*, result_raw, request_raw, accepted_raw, reference, original_store, _four=False):
    """Original sealed provenance independently of the new current read use."""
    result, request, accepted = map(document, (result_raw, request_raw, accepted_raw))
    closed(reference, 'preparation_id input_sha256 result_id result_sha256 ENV_result_sha256 mode_id',
           'EXACT_RESULT_REFERENCE_FIELDS')
    need(sha(result_raw) == reference['result_sha256'] and
          sha(request_raw) == reference['input_sha256'] == result['input_sha256'] and
          result['sealed'] is True and result['result_id'] == reference['result_id'], 'SEALED_ORIGINAL_RESULT_REQUEST')
    facts = result['facts']; env = facts['owner_execution']
    need(env['schema_version'] == 'mas-env-owner-execution/1.0-source-candidate' and
          env['owner'] == 'ENV' and env['status'] == 'owner_executed', 'ORIGINAL_ENV_EXECUTION_REQUIRED')
    need(accepted['schema_version'] == 'mas-unified-env-local-assessment-acceptance/1.1-source-candidate'
          and accepted['decision'] == 'accepted', 'ORIGINAL_ACCEPTANCE_REQUIRED')
    exact(accepted_raw, env['accepted_record'])
    need(env['accepted_record']['record_id'] == accepted['acceptance_id'] and
          env['current_binding'] == accepted['current_binding'] and
          (env['current_binding']['state_id'], env['current_binding']['generation']) in
          (((G22, 22), (G23, 23), (G28_CURRENT['state_id'], 28)) if _four else ((G22, 22), (G23, 23))),
          'ORIGINAL_G22_OR_G23_EXECUTION_BINDING')
    need(accepted['request_sha256'] == env['request_sha256'] == env['input_sha256'] == sha(request_raw),
          'ORIGINAL_ACCEPTED_REQUEST_JOIN')
    need(env['method_binding'] == request['method_binding'] == accepted['method_binding'] and
          env['claim_scope'] == accepted['claim_scope'] and
          env['source_manifest_sha256'] == request['source_manifest_sha256'] == accepted['source_manifest_sha256'],
          'ORIGINAL_METHOD_SOURCE_CLAIM_JOIN')
    need(result['local_project_binding'] == accepted['original_store'] == original_store and
          result['scope'] == env['scope'] == request['scope'] == original_store['scope'] == SCOPE and
          reference['mode_id'] == 'material_mode', 'ORIGINAL_STORE_MODE_SESSION_SCOPE')
    need(reference['preparation_id'] == 'ENV_PREPARATION_' + sha(request_raw) and
          env['operation_id'] == 'ENV_OPERATION_' + sha(request_raw) and
          env['job_id'] + '_RESULT' == env['result_id'] == reference['result_id'], 'ORIGINAL_OPERATION_IDS')
    need(env['ENV_result_sha256'] == facts['ENV_result_sha256'] == reference['ENV_result_sha256'] ==
          sha(canonical(facts['ENV_result'])) and
          env['shared_input_sha256'] == facts['shared_ENV_input_sha256'] == request['shared_input_hash'] and
          env['session_sha256'] == facts['session_sha256'], 'ORIGINAL_ENV_TRACE_HASHES')
    objects = facts['ENV_result']['objects']; joins = facts['source_joins']
    need(len(objects) == len(joins) == 1, 'ONE_ORIGINAL_MATERIAL_RESULT_ONLY')
    obj, join = objects[0], joins[0]
    material = join['original_object_identity']['permanent_object_id']
    subjects = {**SUBJECTS, 'M-EW-EXTF-001': 'MAS_CURRENT_WALL_EXTF_MATERIAL_AGGREGATE_R1'} if _four else SUBJECTS
    need(material in subjects and obj['object_id'] == join['slot_instance_id'] == subjects[material],
          'ORIGINAL_EXACT_THREE_SLOT_SUBJECT')
    need((material == 'M-EW-INTF-001' and env['current_binding']['state_id'] == G23 and
          env['current_binding']['generation'] == 23) or
         (material in ('M-EW-CORE-001', 'M-EW-INSL-001') and env['current_binding']['state_id'] == G22 and
          env['current_binding']['generation'] == 22) or
         (_four and material == 'M-EW-EXTF-001' and env['current_binding'] == G28_CURRENT),
         'ORIGINAL_SUBJECT_EXECUTION_BINDING')
    coverage = request['object_terminal_coverage']
    need(coverage == accepted['object_terminal_coverage'] and len(coverage) == 1 and
          coverage[0]['object_id'] == obj['object_id'] and
          coverage[0]['object_sha256'] == obj['object_sha256'], 'ORIGINAL_OBJECT_COVERAGE_JOIN')
    context_conditions = obj['input_context'].get('project_use_conditions')
    object_conditions = obj['input_object'].get('project_use_conditions')
    need(context_conditions == object_conditions, 'ORIGINAL_CONDITIONS_NODES_DISAGREE')
    need(material not in ('M-EW-INSL-001', 'M-EW-INTF-001') or type(object_conditions) is dict,
          'ORIGINAL_INSL_CONDITIONS_REQUIRED')
    return result, env, {'reference': copy.deepcopy(reference),
        'result_bytes': len(result_raw), 'request_bytes': len(request_raw),
        'accepted_record': copy.deepcopy(env['accepted_record']),
        'owner_execution_sha256': sha(canonical(env)),
        'method_binding': copy.deepcopy(env['method_binding']),
        'source_manifest_sha256': env['source_manifest_sha256'],
        'original_store': copy.deepcopy(original_store), 'scope': copy.deepcopy(SCOPE),
        'object_id': obj['object_id'], 'permanent_material_id': material,
        'context_sha256': obj['context_sha256'], 'object_sha256': obj['object_sha256'],
        'terminal_coverage': copy.deepcopy(coverage),
        'project_conditions_sha256': None if object_conditions is None else sha(canonical(object_conditions))}


G28_CURRENT = {'generation': 28, 'state_id': 'state-sha256:991482a20c419dab5ec7e4c74a07d1812366431b9b502dda201784729797f938', 'pointer_ref': {'id': 'current_state_pointer.json', 'bytes': 640, 'sha256': '2516abb6338798a49fd00414c4faad4c9203445054daea23c5f03917789cc6a5'}, 'intake_ref': {'id': 'ACTUAL_RETURN.json', 'bytes': 259797, 'sha256': 'ba03bbb39b8ece523448c5932d03892ee8d189a6e0d007848d6d2c9a9637c282'}}
ORIGINAL_BOUNDARY = {'record_id': 'ROOT_G28_THREE_ORIGINAL_RESULT_READ_BOUNDARY_R1.json', 'bytes': 13208, 'sha256': '880b5f3e4157fd58e34c10d6cae9a7c6d3dc1cdf4021871d94997103c16529f5'}
ORIGINAL_REFERENCES = ({'ENV_result_sha256': '09b78fb746cd352597a33c87c93979d804ad9f02dfbc06d7ab95000a55cc46f0', 'input_sha256': 'ddd564ad026e7424f94820b8766115325d6dbc56ea16452366007acffdd3c2dd', 'mode_id': 'material_mode', 'preparation_id': 'ENV_PREPARATION_ddd564ad026e7424f94820b8766115325d6dbc56ea16452366007acffdd3c2dd', 'result_id': 'REVIEWED_JOB_836a4750f40930e6397f843de206f48f09a174c63b9002ba93d17f8cf6a0eca7_RESULT', 'result_sha256': '1927e54e8b6f0f31189b3217dd5a3c9039e4095ab492bdf1c132cad5e1cdd1b3'}, {'ENV_result_sha256': 'fff43a87b6ab62995d55876d49c5f4213fd96355d79ed958bb325077a99f4aec', 'input_sha256': '121393c9000e3ceb7e95b5077eb6f0f88b14b954398f32d287307b73f8896b59', 'mode_id': 'material_mode', 'preparation_id': 'ENV_PREPARATION_121393c9000e3ceb7e95b5077eb6f0f88b14b954398f32d287307b73f8896b59', 'result_id': 'REVIEWED_JOB_55a9a21002729d54478d33857acf25dad24e085e4eb8557a8950c018960c10cd_RESULT', 'result_sha256': '0481cd45ce1ef526c54b7a61108d973d3732f028334eb02ffc68806edddfaad0'}, {'ENV_result_sha256': '7c1e06bb46f7b8433eaa9932c85140c3db9a3d1e12e3ebf9497f23e71c830f22', 'input_sha256': 'c7930a6e544389293d1946ce1f9974cd864690b6c33bc08ad6e04f0e2abee872', 'mode_id': 'material_mode', 'preparation_id': 'ENV_PREPARATION_c7930a6e544389293d1946ce1f9974cd864690b6c33bc08ad6e04f0e2abee872', 'result_id': 'REVIEWED_JOB_fb420a91c208142d588c2931c039201e8cf156eac5bd71c8b156800acca6eb48_RESULT', 'result_sha256': '08b34e0b0026cc3d263825ea94769b828d3d6da245c448e13bf5957c237cdab0'})


def validate_read_use_candidate(*, binding, read_use_raw, nonrevocation_raw,
                                result_raw, request_raw, accepted_raw, reference,
                                original_store, consuming_path):
    """Historical single-result ABI retained; it cannot supply current G28 use."""
    need(False, 'LEGACY_RETAINED_READ_USE_NOT_CURRENT')


def _record_ref(value, code):
    closed(value, 'record_id bytes sha256', code)
    need(type(value['record_id']) is str and bool(value['record_id']) and
         type(value['bytes']) is int and value['bytes'] > 0 and
         type(value['sha256']) is str and len(value['sha256']) == 64 and
         all(c in '0123456789abcdef' for c in value['sha256']), code)
    return value


def _g28_selection(binding, reference):
    closed(binding, 'schema_version status current_binding ordinary_entry_package original_store '
           'retained_result_read_use_selections boundary_ref root_registration', 'G28_READ_BINDING_FIELDS')
    need(binding['schema_version'] == 'mas-local-project-acceptance-binding/1.3-source-candidate' and
         binding['status'] == 'active' and binding['current_binding'] == G28_CURRENT and
         binding['boundary_ref'] == ORIGINAL_BOUNDARY, 'G28_EXACT_CURRENT_READ_BINDING')
    rows = binding['retained_result_read_use_selections']
    need(type(rows) is list and len(rows) == 3, 'G28_THREE_EXACT_SELECTIONS_REQUIRED')
    for row in rows:
        closed(row, 'reference execution_acceptance_ref acceptance_ref nonrevocation_ref',
               'G28_READ_SELECTION_FIELDS')
        closed(row['reference'], 'preparation_id input_sha256 result_id result_sha256 ENV_result_sha256 mode_id',
               'G28_EXACT_SIX_FIELD_RESULT_REFERENCE')
        for key in ('execution_acceptance_ref', 'acceptance_ref', 'nonrevocation_ref'):
            _record_ref(row[key], 'G28_EXACT_SELECTION_REF:' + key)
    need(len({canonical(row['reference']) for row in rows}) == 3, 'G28_DUPLICATE_RESULT_SELECTION')
    need({canonical(row['reference']) for row in rows} ==
         {canonical(row) for row in ORIGINAL_REFERENCES}, 'G28_EXACT_ORIGINAL_THREE_REFERENCES')
    selected = [row for row in rows if row['reference'] == reference]
    need(len(selected) == 1, 'G28_EXACT_SIX_FIELD_RESULT_NOT_SELECTED')
    return selected[0]


def _validate_result_read_use(*, binding, read_use_raw, nonrevocation_raw,
        accepted_raw, boundary_raw, registration_raw, result_raw, request_raw,
        reference, original_store, consuming_path, _four=False):
    """Pure replay of owner-issued DATA; caller DATA creates no installed authority.

    Root's exact G28 boundary reuses the original scientific provenance. Current
    use requires separate G28 owner DATA and exact G28 Root registration.
    """
    selected = _g28_four_selection(binding, reference) if _four else _g28_selection(binding, reference)
    chain = original_four_chain if _four else original_chain
    result, execution, expected = chain(result_raw=result_raw, request_raw=request_raw,
        accepted_raw=accepted_raw, reference=reference, original_store=original_store)
    need(binding['original_store'] == original_store and
         selected['execution_acceptance_ref'] == expected['accepted_record'], 'G28_ORIGINAL_EXECUTION_SELECTION')
    exact(read_use_raw, selected['acceptance_ref'])
    exact(nonrevocation_raw, selected['nonrevocation_ref'])
    exact(accepted_raw, selected['execution_acceptance_ref'])
    exact(boundary_raw, binding['boundary_ref'])
    need(type(registration_raw) is bytes and bool(registration_raw) and
         type(binding['root_registration']) is dict, 'G28_ROOT_READ_REGISTRATION_NOT_INSTALLED')
    _record_ref(binding['root_registration'], 'G28_EXACT_ROOT_REGISTRATION_REF')
    exact(registration_raw, binding['root_registration'])
    boundary = document(boundary_raw)
    need(boundary.get('schema_version') == 'structure-retained-result-current-read-boundary/1.0' and
         boundary.get('current_source_state_id') == G28_CURRENT['state_id'] and
         boundary.get('current_pointer') == {'path': 'docs/framework/current_state_pointer.json',
            'bytes': G28_CURRENT['pointer_ref']['bytes'], 'sha256': G28_CURRENT['pointer_ref']['sha256']},
         'G28_EXACT_CURRENT_READ_BOUNDARY')
    known = boundary['exact_results']
    expected_references = FOUR_ORIGINAL_REFERENCES if _four else ORIGINAL_REFERENCES
    need(len(known) == len(expected_references) and {canonical(row['reference']) for row in known} ==
         {canonical(row) for row in expected_references}, 'G28_BOUNDARY_EXACT_ORIGINAL_REFERENCES')
    original_row = next(row for row in known if row['reference'] == reference)
    need(original_row['original_execution_generation'] == execution['current_binding']['generation'],
         'G28_ORIGINAL_EXECUTION_GENERATION_CHANGED')
    use, revocation, registration = map(document, (read_use_raw, nonrevocation_raw, registration_raw))
    closed(use, 'schema_version read_use_id owner decision current_binding reader_package original '
           'allowed_consuming_paths permitted_use execution_authorized', 'G28_READ_USE_FIELDS')
    need(use['schema_version'] == 'mas-retained-env-result-read-use/0.2-source-candidate' and
         use['owner'] == 'multi_agent_system' and use['decision'] == 'accepted_read_only' and
         use['read_use_id'] == selected['acceptance_ref']['record_id'] and
         use['current_binding'] == G28_CURRENT and use['reader_package'] == binding['ordinary_entry_package'] and
         use['original'] == expected, 'G28_EXACT_OWNER_ORIGINAL_READ_USE')
    need(use['allowed_consuming_paths'] == ['path_a', 'path_b'] and
         consuming_path in use['allowed_consuming_paths'] and
         use['permitted_use'] == 'read_existing_sealed_result_only' and
         use['execution_authorized'] is False, 'G28_READ_ONLY_NO_EXECUTION')
    closed(revocation, 'schema_version record_id owner current_binding read_use_ref status permitted_use',
           'G28_NONREVOCATION_FIELDS')
    need(revocation['schema_version'] == 'mas-retained-env-result-read-nonrevocation/0.2-source-candidate' and
         revocation['record_id'] == selected['nonrevocation_ref']['record_id'] and
         revocation['owner'] == 'multi_agent_system' and revocation['current_binding'] == G28_CURRENT and
         revocation['read_use_ref'] == selected['acceptance_ref'] and revocation['status'] == 'not_withdrawn' and
         revocation['permitted_use'] == 'read_existing_sealed_result_only', 'G28_READ_USE_NONREVOCATION')
    closed(registration, 'schema_version registration_id owner decision current_binding reader_package '
           'boundary_ref selections permitted_use execution_authorized', 'G28_ROOT_REGISTRATION_FIELDS')
    need(registration['schema_version'] == 'structure-retained-result-read-use-registration/1.0' and
         registration['registration_id'] == binding['root_registration']['record_id'] and
         registration['owner'] == 'structure_control_plane' and registration['decision'] == 'registered_read_only' and
         registration['current_binding'] == G28_CURRENT and
         registration['reader_package'] == binding['ordinary_entry_package'] and
         registration['boundary_ref'] == (binding['boundary_ref'] if _four else ORIGINAL_BOUNDARY) and
         registration['selections'] == [{key: row[key] for key in ('reference', 'acceptance_ref', 'nonrevocation_ref')}
                                       for row in binding['retained_result_read_use_selections']] and
         registration['permitted_use'] == 'read_existing_sealed_result_only' and
         registration['execution_authorized'] is False, 'G28_INDEPENDENT_ROOT_EXACT_READ_REGISTRATION')
    return {'schema_version': 'mas-env-read-admission/1.3-source-candidate',
        'status': 'current_accepted', 'reason': 'EXACT_G28_REGISTERED_RETAINED_RESULT_READ_USE',
        'reference': copy.deepcopy(reference), 'scope': copy.deepcopy(SCOPE),
        'owner_execution': copy.deepcopy(execution),
        'execution_origin_acceptance': copy.deepcopy(expected['accepted_record']),
        'current_owner_acceptance': {'record_kind': 'retained_result_read_use',
            'record_ref': copy.deepcopy(selected['acceptance_ref']), 'current_binding': copy.deepcopy(G28_CURRENT)},
        'read_nonrevocation': copy.deepcopy(selected['nonrevocation_ref']),
        'root_registration': copy.deepcopy(binding['root_registration']),
        'read_boundary': copy.deepcopy(binding['boundary_ref'] if _four else ORIGINAL_BOUNDARY),
        'execution_authorized_by_read_admission': False}


def _fixed_external_configuration(path):
    """Fixed installer-owned configuration, retaining file/handle custody."""
    import os
    need(not any(p.is_symlink() or p.is_junction() for p in (path, *path.parents)),
         'G28_FIXED_READ_CONFIGURATION_REPARSE')
    try:
        before = path.stat()
        with path.open('rb') as stream:
            held = os.fstat(stream.fileno())
            raw = stream.read()
            signature = lambda value: (value.st_dev, value.st_ino, value.st_nlink,
                                       value.st_size, value.st_mtime_ns)
            need(held.st_nlink == 1 and signature(before) == signature(held) ==
                 signature(os.fstat(stream.fileno())) == signature(path.stat()),
                 'G28_FIXED_READ_CONFIGURATION_CUSTODY')
            return raw
    except FileNotFoundError:
        need(False, 'G28_RETAINED_READ_METADATA_NOT_INSTALLED')


def _installed_retained_binding():
    from pathlib import Path
    from mas_installed_product.backend.unified_env_owner_acceptance import _read_fixed_file
    expected_raw = _fixed_external_configuration(
        Path(__file__).with_name('retained_result_read_use_expected_binding.json'))
    expected = document(expected_raw)
    closed(expected, 'schema_version status metadata_ref', 'G28_EXPECTED_READ_BINDING_FIELDS')
    need(expected['schema_version'] == 'mas-retained-env-result-read-use-expected-binding/1.0' and
         expected['status'] == 'active', 'G28_EXPECTED_READ_BINDING_ACTIVE')
    ref = _record_ref(expected['metadata_ref'], 'G28_EXACT_METADATA_REF')
    need(ref['record_id'] == 'retained_result_read_use_binding.json', 'G28_FIXED_METADATA_ID')
    raw = _read_fixed_file(Path(__file__).with_name('retained_result_read_use_binding.json'), ref)
    binding = document(raw)
    from jsonschema import Draft202012Validator
    schema = json.loads(Path(__file__).with_name('local_project_read_use_binding.schema.json').read_bytes())
    need(not list(Draft202012Validator(schema).iter_errors(binding)), 'G28_READ_USE_BINDING_SCHEMA')
    return binding


def inspect_installed_retained_read_use_candidate(*, result_raw, request_raw, reference,
                                                 original_store, consuming_path):
    """Fixed original-three selector; unrelated references use Source60 normally.

    The exact historical references only choose the route. Current status still
    requires installed G28 metadata, original provenance, owner nonrevocation
    and independent Root registration. Invalid DATA never falls back to start.
    """
    closed(reference, 'preparation_id input_sha256 result_id result_sha256 ENV_result_sha256 mode_id',
           'EXACT_RESULT_REFERENCE_FIELDS')
    if reference not in FOUR_ORIGINAL_REFERENCES:
        return None
    from pathlib import Path
    from mas_installed_product.backend.unified_env_owner_acceptance import _retained_input, _read_fixed_file
    binding = _installed_retained_binding()
    four = binding['schema_version'] == 'mas-local-project-acceptance-binding/1.4-source-candidate'
    if reference == EXTF_ORIGINAL_REFERENCE and not four:
        return None
    selected = _g28_four_selection(binding, reference) if four else _g28_selection(binding, reference)
    manifest_path = Path(__file__).parents[2] / 'UNIFIED_ENV_ENTRY_SUCCESSOR_CLOSURE_SOURCE_CANDIDATE_R1.json'
    manifest_raw = _read_fixed_file(manifest_path, binding['ordinary_entry_package'])
    manifest = document(manifest_raw)
    package = binding['ordinary_entry_package']
    need(package == {'id': manifest['package_id'], 'bytes': len(manifest_raw), 'sha256': sha(manifest_raw)} and
         manifest['member_count'] == len(manifest['members']) == 80, 'G28_INSTALLED_NORMAL_READER_PACKAGE_BYTES')
    need(binding['root_registration'] is not None, 'G28_ROOT_READ_REGISTRATION_NOT_INSTALLED')
    validate = validate_four_result_read_use_candidate if four else validate_three_result_read_use_candidate
    return validate(binding=binding,
        read_use_raw=_retained_input(selected['acceptance_ref']),
        nonrevocation_raw=_retained_input(selected['nonrevocation_ref']),
        accepted_raw=_retained_input(selected['execution_acceptance_ref']),
        boundary_raw=_retained_input(binding['boundary_ref']),
        registration_raw=_retained_input(binding['root_registration']),
        result_raw=result_raw, request_raw=request_raw, reference=reference,
        original_store=original_store, consuming_path=consuming_path)


# Exact original EXTF45 result joins the unchanged original-three read lineage.
# These are immutable result identities, not computed or rounded values.
EXTF_ORIGINAL_REFERENCE = {
    'preparation_id': 'ENV_PREPARATION_715efbf6461c0803f7acbd5c87638f14adfab851f595bd54a5e34ef3f160bfdc',
    'input_sha256': '715efbf6461c0803f7acbd5c87638f14adfab851f595bd54a5e34ef3f160bfdc',
    'result_id': 'REVIEWED_JOB_25aa5f41faf6c51dc509836ae753f191883aa7775985c783c87019a4bba52ec0_RESULT',
    'result_sha256': '459bc0b1256ecd16a0b52595f19e3e75a30d2afeb2bd9fb89ffd0cfc9dcb13a2',
    'ENV_result_sha256': '9ea2e52f278f0f9008546fc9c76a8b7a45493c8b0307a8aa84a84d96be06c6b1',
    'mode_id': 'material_mode'}
FOUR_ORIGINAL_REFERENCES = ORIGINAL_REFERENCES + (EXTF_ORIGINAL_REFERENCE,)


def original_chain(*, result_raw, request_raw, accepted_raw, reference, original_store):
    """Unchanged original-three provenance ABI; it grants no current read use."""
    return _original_chain(result_raw=result_raw, request_raw=request_raw, accepted_raw=accepted_raw,
        reference=reference, original_store=original_store)


def original_four_chain(*, result_raw, request_raw, accepted_raw, reference, original_store):
    """Replay one of four exact original sealed chains; never evaluates ENV."""
    need(reference in FOUR_ORIGINAL_REFERENCES, 'ORIGINAL_EXACT_FOUR_RESULT_REFERENCE')
    return _original_chain(result_raw=result_raw, request_raw=request_raw, accepted_raw=accepted_raw,
        reference=reference, original_store=original_store, _four=True)


def _g28_four_selection(binding, reference):
    closed(binding, 'schema_version status current_binding ordinary_entry_package original_store '
           'retained_result_read_use_selections boundary_ref root_registration', 'G28_FOUR_READ_BINDING_FIELDS')
    need(binding['schema_version'] == 'mas-local-project-acceptance-binding/1.4-source-candidate' and
         binding['status'] == 'active' and binding['current_binding'] == G28_CURRENT,
         'G28_EXACT_CURRENT_FOUR_READ_BINDING')
    _record_ref(binding['boundary_ref'], 'G28_FOUR_EXACT_BOUNDARY_REF')
    rows = binding['retained_result_read_use_selections']
    need(type(rows) is list and len(rows) == 4, 'G28_FOUR_EXACT_SELECTIONS_REQUIRED')
    for row in rows:
        closed(row, 'reference execution_acceptance_ref acceptance_ref nonrevocation_ref',
               'G28_FOUR_READ_SELECTION_FIELDS')
        closed(row['reference'], 'preparation_id input_sha256 result_id result_sha256 ENV_result_sha256 mode_id',
               'G28_FOUR_EXACT_SIX_FIELD_RESULT_REFERENCE')
        for key in ('execution_acceptance_ref', 'acceptance_ref', 'nonrevocation_ref'):
            _record_ref(row[key], 'G28_FOUR_EXACT_SELECTION_REF:' + key)
    need([row['reference'] for row in rows] == list(FOUR_ORIGINAL_REFERENCES),
         'G28_EXACT_ORDERED_ORIGINAL_FOUR_REFERENCES')
    selected = [row for row in rows if row['reference'] == reference]
    need(len(selected) == 1, 'G28_FOUR_EXACT_SIX_FIELD_RESULT_NOT_SELECTED')
    return selected[0]


def validate_three_result_read_use_candidate(*, binding, read_use_raw, nonrevocation_raw,
        accepted_raw, boundary_raw, registration_raw, result_raw, request_raw,
        reference, original_store, consuming_path):
    """Retain the exact existing 1.3/original-three DATA replay ABI."""
    return _validate_result_read_use(binding=binding, read_use_raw=read_use_raw,
        nonrevocation_raw=nonrevocation_raw, accepted_raw=accepted_raw, boundary_raw=boundary_raw,
        registration_raw=registration_raw, result_raw=result_raw, request_raw=request_raw,
        reference=reference, original_store=original_store, consuming_path=consuming_path)


def validate_four_result_read_use_candidate(*, binding, read_use_raw, nonrevocation_raw,
        accepted_raw, boundary_raw, registration_raw, result_raw, request_raw,
        reference, original_store, consuming_path):
    """Replay exact four-original read-only DATA; this creates no installed grant."""
    return _validate_result_read_use(binding=binding, read_use_raw=read_use_raw,
        nonrevocation_raw=nonrevocation_raw, accepted_raw=accepted_raw, boundary_raw=boundary_raw,
        registration_raw=registration_raw, result_raw=result_raw, request_raw=request_raw,
        reference=reference, original_store=original_store, consuming_path=consuming_path, _four=True)
