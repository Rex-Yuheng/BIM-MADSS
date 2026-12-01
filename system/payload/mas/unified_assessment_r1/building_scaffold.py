"""Prospective shared building work package on the original pool/kernel/Store."""
from copy import deepcopy
from decimal import Decimal, localcontext
import math
from .canonical_env_evaluator import canonical, digest
from .canonical_preparation import need, ECO_ATTRIBUTION_VERSION
from .canonical_lcc_contracts import PRICE_FACT, SERVICE_USE, validate_record
from .catalogue.canonical_host_contracts import (
    FACADE_METHOD_STATEMENTS, LEVEL_FACADE_METHOD, facade_level_span, facade_spans_overlap, facade_work_envelope)
from .catalogue.capture_selection import facade_level_dependencies

TASK = 'mas-building-scaffold-work-package-task/1.0'
BIM = 'mas-building-facade-native-bim-input/1.0'
MARKER = 'mas-builtin-scaffold-study-price-projection/1.0'
UPLOADED_MARKER = 'mas-uploaded-scaffold-price-projection/1.0'
OPERATIONS = {'setup': 'scaffold_setup', 'rental': 'scaffold_rental', 'dismantling': 'scaffold_dismantling'}
CAPTURE = 'mas-canonical-building-facade-native-capture/1.0'
CAPTURE_RESULT = 'mas-canonical-building-facade-capture-result/1.0'
FACADE_REFRESH_PENDING = 'BUILDING_FACADE_CONFIRMED_REFRESH_PUBLICATION_PENDING'
CONSTRUCTION_PREPARATION_VERSION = 'mas-building-scaffold-construction-preparation/1.3'
ZERO_WEEK_POLICY = 'phase_zero_weeks_no_access_package/1.0'


def _provider(service):
    service._serial()
    need(service._shared_evidence_pool is not None, 'SCAFFOLD_POOL_NOT_INITIALIZED')
    return service._shared_evidence_pool.material_provider()


def _descriptor(loaded):
    from shared_evidence_pool_r1.uploaded_service_package_r1 import normalize_scaffold
    kit = normalize_scaffold(loaded['data'])
    return {'kit_id': kit['kit_id'], 'version': kit['version'], 'label': kit['label'],
        'kit_ref': deepcopy(loaded['record_ref']), 'selection_scope': 'building_scenario',
        'system': kit['system'], 'load_class': kit['load_class'], 'width_class': kit['width_class'],
        'currency': kit['currency'], 'net_basis': kit['net_basis'], 'services': deepcopy(kit['services']),
        'geometry_method': kit['geometry_method'], 'allowed_event_kinds': kit['allowed_event_kinds'],
        'conditions': deepcopy(kit['conditions']), 'shared_scope': kit['shared_scope']}


def validate_selected_kit(service, ref):
    from contextlib import nullcontext
    from normal_entry_pool_bridge_r1 import protected_admission_replay
    installed = getattr(service.pipeline_authority, "_installed_runtime", None)
    read_scope = installed.library_read_scope() if installed is not None and getattr(installed, "_library_read_scope", None) is None else nullcontext()
    with protected_admission_replay(), read_scope:
        release = service.user_data_packages.selected_library_release('scaffolding')
        need(release is not None, 'SCAFFOLD_PROJECT_PACKAGE_NOT_SELECTED')
        loaded = _provider(service).get_selected_service_record(release, package_kind='scaffolding', record_ref=ref)
        return {**_descriptor(loaded), 'release_ref': release}


def _task_kit(service, task):
    provider = _provider(service)
    release = task.get('scaffolding_release_ref')
    ref = task['selected_scaffold_kit_ref']
    if release is None:
        # Already-issued tasks retain their original operand shape during recovery.
        return provider.get_builtin_scaffold_record(ref)
    return {**provider.get_selected_service_record(release, package_kind='scaffolding', record_ref=ref, historical=True),
            'release_ref': release}


def _selected_context_kit(view):
    release = (view.get('project_service_releases') or {}).get('scaffolding')
    if release is None or view.get('scaffold_kit_release_ref') != release:
        return None, None
    return (view.get('context') or {}).get('selected_scaffold_kit_ref'), release


def _preparation(service, ref):
    service._serial();entry = service.package_source_entry;entry._same_original_store()
    session = service.canonical_assessment._session()
    need(all(ref['scope'].get(key) == session[key] for key in ('project_id', 'assessment_session_id')),
         'BUILDING_WORK_PACKAGE_PROJECT_SESSION_CHANGED')
    value = entry.namespace.preparation(ref['preparation_id'], ref['scope'], ref['input_sha256'])
    need(digest(value) == ref['input_sha256'], 'BUILDING_WORK_PACKAGE_ORIGINAL_INPUT_HASH_CHANGED')
    return value


def _facade_measurement_method(confirmation, rows, document_id):
    if 'facade_measurement_method' not in confirmation:
        envelope_fields = {'facade_measurement_method', 'native_face_normal', 'native_line_loops_internal_ft',
                           'outer_loop_index', 'native_wall_level_constraints', 'visible_z_internal_ft', 'nominal_z_internal_ft'}
        need(confirmation.get('method_basis') not in FACADE_METHOD_STATEMENTS.values()
             and not any(envelope_fields.intersection(proof)
                         or proof.get('opening_treatment') == 'gross_work_envelope_including_openings_and_edge_recesses'
                         for row in rows for proof in row['native_measurement_refs']),
             'FACADE_ENVELOPE_EXPLICIT_ADOPTION_REQUIRED')
        return {}
    method = confirmation['facade_measurement_method']
    need(type(method) is str and method in FACADE_METHOD_STATEMENTS
         and confirmation.get('method_basis') == FACADE_METHOD_STATEMENTS[method]
         and 'assessment_scope_adoption' not in confirmation, 'FACADE_ENVELOPE_EXPLICIT_ADOPTION_REQUIRED')
    measured = []
    for row in rows:
        refs = row['native_measurement_refs']
        need(len(row['native_identity_refs']) == 1
             and row['native_identity_refs'][0].get('document_unique_id') == document_id,
             'FACADE_ENVELOPE_EXACT_NATIVE_DOCUMENT_REQUIRED')
        if row['status'] == 'unknown':
            need(not refs and row['length'] is None and row['height'] is None and row['reason_codes'],
                 'FACADE_ENVELOPE_EXACT_UNAVAILABLE_MEASUREMENT_REQUIRED')
            continue
        need(row['status'] == 'available' and len(refs) == 1 and not row['reason_codes'],
             'FACADE_ENVELOPE_EXACT_NATIVE_MEASUREMENT_REQUIRED')
        proof, = refs
        identity, = row['native_identity_refs']
        fields = {'facade_measurement_method', 'api', 'geometry_reference', 'native_face_normal',
                            'native_line_loops_internal_ft', 'outer_loop_index', 'opening_treatment',
                            'unit_conversion', 'numeric_noise_internal_ft_lexeme', 'nominal_design_tolerance_added'}
        if method == LEVEL_FACADE_METHOD:
            fields |= {'native_wall_level_constraints', 'visible_z_internal_ft', 'nominal_z_internal_ft'}
        need(set(proof) == fields and proof['facade_measurement_method'] == method
             and proof['api'] == 'HostObjectUtils.GetSideFaces/PlanarFace.GetEdgesAsCurveLoops/Curve.GetEndPoint'
             and type(proof['geometry_reference']) is str and bool(proof['geometry_reference'])
             and proof['geometry_reference'] == identity.get('exterior_face_reference')
             and row['facade_id'] == 'native-exterior-face:' + identity['element_unique_id'] + ':' + proof['geometry_reference']
             and proof['opening_treatment'] == 'gross_work_envelope_including_openings_and_edge_recesses'
             and proof['unit_conversion'] == 'UnitUtils.ConvertFromInternalUnits(UnitTypeId.Meters)'
             and proof['nominal_design_tolerance_added'] is False, 'FACADE_ENVELOPE_NATIVE_PROOF_BINDING_REQUIRED')
        spans, outer = facade_work_envelope(proof['native_face_normal'], proof['native_line_loops_internal_ft'])
        if method == LEVEL_FACADE_METHOD:
            height, base, top = facade_level_span(proof['native_wall_level_constraints'], spans)
            need(proof['visible_z_internal_ft'] == list(spans[4:6]) and proof['nominal_z_internal_ft'] == [base, top],
                 'FACADE_LEVEL_NATIVE_CONSTRAINT_SPANS_CHANGED')
            spans = (spans[0], height, spans[2], spans[3], base, top, spans[6])
        measured.append(spans)
        need(type(proof['outer_loop_index']) is int and proof['outer_loop_index'] == outer
             and proof['numeric_noise_internal_ft_lexeme'] == repr(spans[6]), 'FACADE_ENVELOPE_NATIVE_PROOF_CHANGED')
        for name, span in zip(('length', 'height'), spans):
            scalar = row[name]
            need(set(scalar) == {'unit', 'value_lexeme', 'native_unit', 'native_value_lexeme'}
                 and all(type(value) is str for value in scalar.values()) and scalar['unit'] == 'm'
                 and scalar['native_unit'] == 'ft' and scalar['native_value_lexeme'] == repr(span),
                 'FACADE_ENVELOPE_NATIVE_SPAN_CHANGED')
            metres = span * 0.3048
            value = float(scalar['value_lexeme'])
            need(math.isfinite(value) and value > 0 and scalar['value_lexeme'] == repr(value)
                 and abs(value - metres) <= 4 * math.ulp(metres),
                 'FACADE_ENVELOPE_NATIVE_UNIT_CONVERSION_CHANGED')
    need(not any(facade_spans_overlap(one, two) for i, one in enumerate(measured) for two in measured[i + 1:]),
         'FACADE_ENVELOPE_SELECTED_EXTERIOR_FACE_PATCHES_OVERLAP')
    return {'facade_measurement_method': method}


def _derive_quantity(value, ref, *, checked_measurement=None):
    need(value.get('schema_version') == BIM and value.get('producer_role') == 'bim_agent' and
        value.get('scope') == ref['scope'] and value.get('scope_completeness') == 'complete_declared_building_facades',
        'ORIGINAL_BIM_COMPLETE_BUILDING_FACADE_INPUT_REQUIRED')
    rows = value['facades'];inventory = value['declared_facade_inventory']
    measurement = (_facade_measurement_method(value.get('scope_confirmation', {}), rows, value['scope'].get('native_document_unique_id'))
                   if checked_measurement is None else checked_measurement)
    need(type(rows) is list and rows and len(rows) == len(inventory) == len(set(inventory)) and
        {row['facade_id'] for row in rows} == set(inventory), 'EXACT_ACTUAL_BUILDING_FACADE_INVENTORY_REQUIRED')
    values = []
    for row in rows:
        need(row.get('native_identity_refs') and row.get('native_measurement_refs'), 'NATIVE_FACADE_IDENTITY_AND_MEASUREMENTS_REQUIRED')
        pair = []
        for key in ('length', 'height'):
            scalar = row[key];number = Decimal(scalar['value_lexeme'])
            need(scalar['unit'] == 'm' and number.is_finite() and number >= 0, 'ACTUAL_FACADE_LENGTH_HEIGHT_METRES_REQUIRED')
            pair.append(number)
        values.append(pair)
    with localcontext() as context:
        context.prec = max(64, sum(len(x.as_tuple().digits) + abs(x.as_tuple().exponent) for pair in values for x in pair) + 8)
        area = sum((length * height for length, height in values), Decimal(0))
    return {'ref': deepcopy(ref), 'status': 'available', 'area_lexeme': format(area, 'f'), 'unit': 'm2',
        'method': 'sum_actual_facade_length_times_height', 'measurement_basis': 'explicit_project_approximation',
        'actual_facade_inventory': deepcopy(inventory), 'reason_codes': [], 'wall_count_assumed': False,
        **measurement}


def _level_facade_evidence_digest(method, rows):
    return digest({'method': method,
        'facades': sorted(rows, key=lambda row: row['native_identity_refs'][0]['element_unique_id'])})


def level_quantity_gap(publication, model):
    """VersionGuid does not cover all unsaved changes to level elevations or offsets."""
    method = publication.get('facade_measurement_method')
    if method != LEVEL_FACADE_METHOD:
        return None
    if model is None:
        return 'BUILDING_FACADE_LEVEL_MEASUREMENTS_NOT_IN_SNAPSHOT'
    source = model['source_packet']
    refresh = source['observation'].get('confirmed_facade_refresh') or {}
    if not refresh:
        return 'BUILDING_FACADE_LEVEL_MEASUREMENTS_NOT_IN_SNAPSHOT'
    if refresh.get('status') != 'observed':
        return 'BUILDING_FACADE_LEVEL_EVIDENCE_CHANGED_SYNC_MODEL_REQUIRED'
    packet = refresh['packet']
    rows = packet['observation']['facades']
    expectation = source.get('native_expectation_after') or {}
    observed = {row['unique_id']: row['version_guid'] for row in expectation.get('objects', [])}
    matches = (packet['scope_confirmation'].get('facade_measurement_method') == method
            and expectation.get('document_unique_id') == publication.get('native_document_unique_id')
            and all(observed.get(row['unique_id']) == row['version_guid']
                    for row in publication['native_facade_inventory'] + publication['native_facade_level_dependencies'])
            and _level_facade_evidence_digest(method, rows) == publication.get('native_facade_level_evidence_sha256'))
    return None if matches else 'BUILDING_FACADE_LEVEL_EVIDENCE_CHANGED_SYNC_MODEL_REQUIRED'


def level_quantity_matches_model(publication, model):
    return level_quantity_gap(publication, model) is None


def _single_wall_scope(native, prepared, native_ref, quantity_ref):
    """Explicit scope equality, never inference from a one-row facade list."""
    adoption = native.get('scope_confirmation', {}).get('assessment_scope_adoption')
    if adoption is None:
        return None
    scope = prepared['scope'];component = scope['component_instance_id']
    expected = {'schema_version':'mas-single-selected-wall-assessment-scope/1.0',
        'scope_kind':'independent_selected_wall_test','native_document_unique_id':scope['native_document_unique_id'],
        'component_instance_id':component,'other_components_excluded':True,
        'installation_scaffold_cost_boundary':'excluded_by_explicit_project_assumption'}
    confirmation = native['scope_confirmation'];rows = native['facades']
    need(adoption == expected and confirmation.get('confirmed_complete_facade_wall_selection') is True
        and confirmation.get('selected_wall_unique_ids') == [component] and len(rows) == 1
        and rows[0]['native_identity_refs'][0]['element_unique_id'] == component
        and native['declared_facade_inventory'] == [rows[0]['facade_id']]
        and all(native['scope'].get(key) == scope.get(key) for key in
            ('project_id','assessment_session_id','native_document_unique_id'))
        and all(native['scope'].get(key) == prepared['scenario'].get(key) for key in ('scenario_id','method_id')),
        'SINGLE_WALL_EXPLICIT_SCOPE_AND_CONFIRMED_NATIVE_INVENTORY_MISMATCH')
    return {'schema_version':'mas-identical-component-scaffold-scope/1.0',
        'assessment_scope':deepcopy(scope),'adoption':deepcopy(adoption),
        'native_bim_ref':deepcopy(native_ref),'quantity_ref':deepcopy(quantity_ref),
        'native_facade_inventory':deepcopy([row['native_identity_refs'][0] for row in rows]),
        'slot_allocation':'not_permitted'}

def checked_component_scope(service, prepared, task):
    binding = task.get('component_scope_binding')
    if binding is None:
        return None
    native_ref = binding['native_bim_ref'];native = _preparation(service, native_ref)
    expected = _single_wall_scope(native, prepared, native_ref, task['building_quantity_ref'])
    need(expected == binding, 'SINGLE_WALL_ORIGINAL_SCOPE_BINDING_CHANGED')
    return binding


def scoped_project_accounting(service, prepared, frozen_ref):
    """Carry the explicit test assumption; never edit source inclusion facts."""
    publication = prepared['project_context'].get('building_quantity_publication')
    if not publication or not publication.get('building_quantity_ref'):
        return None
    native_ref = publication['native_capture_ref'];native = _preparation(service, native_ref)
    binding = _single_wall_scope(native, prepared, native_ref, publication['building_quantity_ref'])
    if binding is None:
        return None
    source = {'record_id':native_ref['preparation_id'],'sha256':native_ref['input_sha256']}
    return {'state':'excluded_by_explicit_human_demo_policy','policy_ref':source,
        'qualification_refs':[deepcopy(source)],'frozen_input_ref':deepcopy(frozen_ref),
        'original_native_scope_adoption':deepcopy(binding),
        'source_inclusion_facts_changed':False,'maintenance_basis_expanded':False}


def prepare_building_quantity(service, native_bim_ref):
    service.canonical_assessment._permission('capture_assessment')
    value = _preparation(service, native_bim_ref)
    quantity = _derive_quantity(value, native_bim_ref)
    return _store_quantity(service, native_bim_ref, quantity)


def _store_quantity(service, native_bim_ref, quantity):
    document = {'schema_version': 'mas-building-scaffold-quantity-preparation/1.0', 'scope': deepcopy(native_bim_ref['scope']),
        'original_native_bim_input_ref': deepcopy(native_bim_ref), 'quantity': quantity}
    sha = digest(document);ref = {'preparation_id': 'building-scaffold-quantity:' + sha,
        'scope': deepcopy(native_bim_ref['scope']), 'input_sha256': sha}
    entry = service.package_source_entry
    with service.shared_broker.raw_bytes(len(canonical(document))), entry.mutex:
        entry.namespace.prepare(ref['preparation_id'], ref['scope'], sha, document)
    need(_preparation(service, ref) == document, 'BUILDING_QUANTITY_ORIGINAL_STORE_READBACK')
    return ref


def accept_native_capture(owner, packet):
    """Existing serial capture Owner accepts one confirmed native facade intent."""
    authority = owner._permission('capture_assessment')
    need(type(packet) is dict and set(packet) == {'schema_version', 'request_id', 'assessment_scope', 'observation',
        'scope_confirmation', 'snapshot_identity', 'source_refs', 'host_binding',
        'native_expectation_before', 'native_expectation_after'} and packet['schema_version'] == CAPTURE,
        'CLOSED_BUILDING_FACADE_NATIVE_CAPTURE_REQUIRED')
    scope, observation, confirmation = packet['assessment_scope'], packet['observation'], packet['scope_confirmation']
    session = owner._session()
    need(all(scope.get(key) == session[key] for key in ('project_id', 'assessment_session_id')),
         'BUILDING_FACADE_CAPTURE_PROJECT_SESSION_MISMATCH')
    need(all(type(scope.get(key)) is str and scope[key] for key in
        ('native_document_unique_id', 'building_scope_id', 'scenario_id', 'method_id')), 'BUILDING_FACADE_EXPLICIT_SCOPE_REQUIRED')
    selected = authority.policy['canonical_assessment_scope']
    from .project_scenario import resolve_project_scenario
    scenario = resolve_project_scenario(owner.service, allow_unstored=True)['scenario']
    need(all(scope[key] == scenario[key] for key in ('scenario_id', 'method_id')), 'BUILDING_FACADE_SELECTED_SCENARIO_METHOD_MISMATCH')
    if selected.get('native_document_unique_id') is not None:
        need(selected['native_document_unique_id'] == scope['native_document_unique_id'], 'BUILDING_FACADE_SELECTED_DOCUMENT_MISMATCH')
    need(observation['document_before'] == observation['document_after'] and
        observation['document_before']['unique_id'] == scope['native_document_unique_id'], 'BUILDING_FACADE_DOCUMENT_CHANGED_OR_MISMATCH')
    intent = {'assessment_scope': scope, 'observation': observation, 'scope_confirmation': confirmation}
    need(packet['request_id'] == 'canonical-building-facade-capture-' + digest(intent) and
        packet['snapshot_identity'] == {'semantic_observation_sha256': digest(observation)}, 'BUILDING_FACADE_ORIGINAL_INTENT_HASH_MISMATCH')
    rows = observation['facades'];ids = [row['native_identity_refs'][0]['element_unique_id'] for row in rows]
    expectation = owner._capture_source_host_gate(packet, authority)
    objects = [{'unique_id': row['native_identity_refs'][0]['element_unique_id'],
                'version_guid': row['native_identity_refs'][0]['version_guid']} for row in rows]
    display=observation.get('display_objects',[])
    if display:
        from .canonical_projection import validate_facade_display
        validate_facade_display(display,rows,confirmation,scope['native_document_unique_id'])
        objects.extend({'unique_id':row['instance_id'],'version_guid':row['identity_binding']['version_id']}
            for row in display if row['assessment_scope']=='geometry_only_excluded_from_assessment')
    measurement = _facade_measurement_method(confirmation, rows, scope['native_document_unique_id'])
    objects.extend(facade_level_dependencies(rows))
    need(expectation['document_unique_id'] == scope['native_document_unique_id'] and
        packet['native_expectation_before'] == packet['native_expectation_after'] == expectation and
        sorted(expectation['objects'], key=lambda row: row['unique_id']) == sorted(objects, key=lambda row: row['unique_id']),
        'CURRENT_HOST_EXPECTATION_EXACT_BUILDING_FACADE_INVENTORY_MISMATCH')
    need(rows and len(ids) == len(set(ids)) and confirmation.get('confirmed_complete_facade_wall_selection') is True and
        sorted(ids) == sorted(confirmation['selected_wall_unique_ids']) and
        observation['declared_facade_inventory'] == [row['facade_id'] for row in rows],
        'BUILDING_FACADE_EXACT_CONFIRMED_NATIVE_INVENTORY_REQUIRED')
    complete = all(row['status'] == 'available' for row in rows)
    need(observation['scope_completeness'] == ('complete_declared_building_facades' if complete else 'incomplete_native_facade_measurement'),
         'BUILDING_FACADE_MEASUREMENT_COMPLETENESS_MISMATCH')
    return _persist_native_capture(owner,packet, checked_measurement=measurement)


def _persist_native_capture(owner,packet, *, checked_measurement=None):
    scope,observation,confirmation=packet['assessment_scope'],packet['observation'],packet['scope_confirmation']
    rows=observation['facades'];display=observation.get('display_objects',[])
    measurement = (_facade_measurement_method(confirmation, rows, scope['native_document_unique_id'])
                   if checked_measurement is None else checked_measurement)
    complete=all(row['status']=='available' for row in rows)
    if 'facade_inventory_source' in confirmation:
        need(confirmation['facade_inventory_source']=='document_inventory'
             and 'assessment_scope_adoption' not in confirmation,
             'BUILDING_FACADE_AUTOMATIC_SCOPE_ORIGIN_REQUIRED')
    publish = getattr(owner.service, 'publish_building_quantity', None)
    need(callable(publish), 'BUILDING_QUANTITY_ORIGINAL_CONTEXT_PUBLICATION_NOT_BOUND')
    body = {'schema_version': BIM, 'producer_role': 'bim_agent', 'scope': deepcopy(scope),
        'scope_completeness': observation['scope_completeness'], 'declared_facade_inventory': observation['declared_facade_inventory'],
        'facades': deepcopy(rows), 'original_native_request_id': packet['request_id'],
        'original_native_command_sha256': digest(packet), 'scope_confirmation': deepcopy(confirmation),
        'original_native_expectation': deepcopy(packet['native_expectation_after']),
        'display_objects':deepcopy(display)}
    sha = digest(body);ref = {'preparation_id': 'native-building-facades:' + sha, 'scope': deepcopy(scope), 'input_sha256': sha}
    quantity = _derive_quantity(body, ref, checked_measurement=measurement) if complete else None
    from .project_scenario import ensure_fixed_project_method
    ensure_fixed_project_method(owner.service)
    with owner.service.shared_broker.raw_bytes(len(canonical(body))), owner.entry.mutex:
        owner.entry.namespace.prepare(ref['preparation_id'], scope, sha, body)
    need(_preparation(owner.service, ref) == body, 'BUILDING_FACADE_ORIGINAL_BIM_STORE_READBACK')
    quantity_ref = _store_quantity(owner.service, ref, quantity) if complete else None
    publication = publish(quantity_ref, ref)
    return {'schema_version': CAPTURE_RESULT, 'request_id': packet['request_id'], 'status': 'PREPARED' if complete else 'WAITING',
        'scope': deepcopy(scope), 'native_bim_ref': ref, 'building_quantity_ref': quantity_ref,
        'original_command_sha256': digest(packet), 'original_store_persisted': True, 'context_publication': publication,
        'reason_codes': sorted({reason for row in rows for reason in row['reason_codes']}),
        'ENV_called': False, 'ECO_called': False, 'LLM_calls': 0}


def validate_building_quantity_publication(service, quantity_ref, native_capture_ref):
    """Read exact original preparation refs; publication never derives area again."""
    publication, _ = _read_building_quantity_publication(service, quantity_ref, native_capture_ref)
    return publication


def _read_building_quantity_publication(service, quantity_ref, native_capture_ref):
    body = _preparation(service, native_capture_ref)
    need(body['schema_version'] == BIM and body['producer_role'] == 'bim_agent' and
        body['scope'] == native_capture_ref['scope'] and body.get('original_native_command_sha256'),
        'BUILDING_QUANTITY_PUBLICATION_NATIVE_OWNER_PREPARATION_REQUIRED')
    complete = body['scope_completeness'] == 'complete_declared_building_facades'
    confirmation = body.get('scope_confirmation', {})
    measurement = {}
    if 'facade_measurement_method' in confirmation:
        method = confirmation['facade_measurement_method']
        need(type(method) is str and method in FACADE_METHOD_STATEMENTS
             and confirmation.get('method_basis') == FACADE_METHOD_STATEMENTS[method]
             and 'assessment_scope_adoption' not in confirmation, 'FACADE_ENVELOPE_ORIGINAL_ADOPTION_CHANGED')
        measurement = {'facade_measurement_method': method}
        if method == LEVEL_FACADE_METHOD:
            measurement['native_facade_level_dependencies'] = facade_level_dependencies(body['facades'])
            measurement['native_facade_level_evidence_sha256'] = _level_facade_evidence_digest(method, body['facades'])
    if quantity_ref is not None:
        quantity = _preparation(service, quantity_ref)
        need(complete and quantity['schema_version'] == 'mas-building-scaffold-quantity-preparation/1.0' and
            quantity['scope'] == body['scope'] and quantity['original_native_bim_input_ref'] == native_capture_ref
            and quantity['quantity'].get('facade_measurement_method') == measurement.get('facade_measurement_method'),
            'BUILDING_QUANTITY_PUBLICATION_EXACT_DERIVATION_MISMATCH')
    else:
        need(not complete, 'COMPLETE_BUILDING_CAPTURE_MUST_PUBLISH_ORIGINAL_QUANTITY')
    inventory = [{'unique_id': row['native_identity_refs'][0]['element_unique_id'],
        'version_guid': row['native_identity_refs'][0]['version_guid']} for row in body['facades']]
    publication = {'schema_version': 'mas-building-quantity-publication/1.0', 'scope': deepcopy(body['scope']),
        'native_capture_ref': deepcopy(native_capture_ref), 'building_quantity_ref': deepcopy(quantity_ref),
        'native_document_unique_id': body['scope']['native_document_unique_id'], 'native_facade_inventory': inventory,
        'status': 'available' if complete else 'unavailable',
        'reason_codes': sorted({reason for row in body['facades'] for reason in row['reason_codes']}),
        'original_native_request_id': body['original_native_request_id'], 'ENV_called': False, 'ECO_called': False,
        **measurement}
    if 'facade_inventory_source' in confirmation:
        need(confirmation['facade_inventory_source']=='document_inventory'
             and 'assessment_scope_adoption' not in confirmation,
             'BUILDING_FACADE_AUTOMATIC_SCOPE_ORIGIN_REQUIRED')
        publication['facade_inventory_source'] = confirmation['facade_inventory_source']
    return publication, body


def building_quantity(service, ref):
    if ref is None:
        return {'ref': None, 'status': 'unknown', 'area_lexeme': None, 'unit': 'm2',
            'reason_codes': ['WHOLE_BUILDING_FACADE_BIM_INPUT_REQUIRED']}
    value = _preparation(service, ref)
    need(value.get('schema_version') == 'mas-building-scaffold-quantity-preparation/1.0' and value['scope'] == ref['scope'],
         'ORIGINAL_BUILDING_QUANTITY_PREPARATION_REQUIRED')
    return {**deepcopy(value['quantity']), 'ref': deepcopy(ref)}


def building_scaffold_options(service, *, building_quantity_ref=None):
    from contextlib import nullcontext
    from normal_entry_pool_bridge_r1 import protected_admission_replay
    installed = getattr(service.pipeline_authority, "_installed_runtime", None)
    read_scope = installed.library_read_scope() if installed is not None and getattr(installed, "_library_read_scope", None) is None else nullcontext()
    with protected_admission_replay(), read_scope:
        release = service.user_data_packages.selected_library_release('scaffolding')
        selected = {'records': [], 'gaps': []} if release is None else _provider(service).selected_service_records(
            release, package_kind='scaffolding', include_gaps=True)
        records, gaps = selected['records'], selected['gaps']
        facades = []
        if building_quantity_ref is not None:
            from .scaffold_events import facade_options
            saved = _preparation(service, building_quantity_ref)
            facades = facade_options(_preparation(service, saved['original_native_bim_input_ref']))
        return {'schema_version': 'mas-building-scaffold-options/1.0', 'selection_scope': 'building_scenario',
            'kits': [_descriptor(row) for row in records], 'building_quantity': building_quantity(service, building_quantity_ref),
            'facades': facades,
            'release_ref': release, 'week_defaults': {'installation': 4, 'replacement': 2},
            'service_source_gaps': gaps, 'reason_codes': (['SCAFFOLD_PROJECT_PACKAGE_NOT_SELECTED'] if release is None else
                ['SCAFFOLD_SELECTED_PACKAGE_NO_AVAILABLE_KITS'] if not records else []), 'calculation_called': False}


def validate_scaffold_event_selection(service, events):
    from .scaffold_events import resolve_events
    view = service.canonical_assessment.context_view or {}
    publication = view.get('building_quantity_publication') or {}
    native_ref, quantity_ref = publication.get('native_capture_ref'), publication.get('building_quantity_ref')
    need(native_ref is not None and quantity_ref is not None, 'WHOLE_BUILDING_FACADE_BIM_INPUT_REQUIRED')
    validate_building_quantity_publication(service, quantity_ref, native_ref)
    return resolve_events(events, _preparation(service, native_ref))


def project_kit_services(loaded):
    """MAS study DTO from one validated DATA row; no historical SourceUse required."""
    from shared_evidence_pool_r1.builtin_scaffold_data import normalize_kit
    from shared_evidence_pool_r1.uploaded_service_package_r1 import SCAFFOLD, normalize_scaffold
    uploaded = loaded['data']['schema_version'] == SCAFFOLD
    kit, ref = (normalize_scaffold if uploaded else normalize_kit)(loaded['data']), loaded['record_ref']
    source = {'record_id': ref['permanent_id'] + '@' + ref['record_version'], 'sha256': ref['sha256']}
    resolved = {}
    for role, operation in OPERATIONS.items():
        row = kit['services'][role];identity = kit['kit_id'] + ':' + role
        fact = {'schema_version': PRICE_FACT, 'service_id': identity, 'service_version': kit['version'],
            'source_position': row['source_position'] if uploaded else row['sirados_code'],
            'source_amount_field': 'uploaded_net_unit_rate' if uploaded else 'builtin_study_net_unit_rate',
            'net_basis': 'net', 'currency': 'EUR', 'native_unit': row['native_unit'], 'quantity_unit': row['quantity_unit'],
            'unit_net_price': row['amount_lexeme'], 'price_base_date': None, 'price_region': None,
            'price_period_literal': kit['price_context_literal'], 'price_base_period': None, 'price_date_state': 'source_literal_only',
            'source_scope_notes': ([*kit['conditions'], *row['included'], *row['excluded']] if uploaded else
                                   ['Versioned built-in prospective scaffold study; SIRADOS code trace only.']),
            'source_observation_or_review_state': 'source_observation' if uploaded else 'released_source',
            'review_binding_refs': [] if uploaded else [source],
            'price_basis': 'original_unadjusted', 'price_kind': 'unit_service_price',
            'billing': {**deepcopy(row['billing']), 'source_refs': [source]}, 'included_operations': [operation],
            'excluded_operations': [], 'unknown_operations': [], 'source_refs': [source]}
        use = {'schema_version': SERVICE_USE, 'service_id': identity, 'service_version': kit['version'],
            'use_id': ('mas-uploaded-scaffold:' if uploaded else 'mas-builtin-scaffold-study:') + identity,
            'use_version': kit['version'],
            'allowed_event_kinds': kit['allowed_event_kinds'] if uploaded else ['initial_installation', 'replacement'],
            'allowed_purposes': ['main_lcc'],
            'operations': [operation], 'subject_conditions': [{'grain': 'service', 'system_tokens': [kit['system']]}],
            'required_conditions': [], 'measurement_rule_ref': source,
            'allowed_quantity_bases': ['explicit_project_approximation'], 'qualification_state': 'qualified_for_declared_use',
            'missing_inputs': [], 'source_refs': [source]}
        validate_record(fact, PRICE_FACT);validate_record(use, SERVICE_USE)
        resolved[role] = {'price_fact': fact, 'service_use': use, 'qualification_refs': [source], 'registered_source_refs': [source],
            ('uploaded_scaffold_projection' if uploaded else 'builtin_scaffold_study_projection'): {
                'schema_version': UPLOADED_MARKER if uploaded else MARKER, 'kit_ref': deepcopy(ref),
                'price_fact_semantic_sha256': digest(fact), 'service_use_semantic_sha256': digest(use),
                **({'release_ref': deepcopy(loaded['release_ref']), 'source': deepcopy(row['source']),
                    'evidence_maturity': 'user_provided', 'formal_review_status': 'not_independently_verified'} if uploaded else {})}}
    return resolved


def _event_quantities(task, declared, quantity):
    if task.get('replacement_event_policy') is not None:
        from .scaffold_events import VERSION
        need(task['replacement_event_policy'] == VERSION, 'SCAFFOLD_EVENT_POLICY_UNSUPPORTED')
        if declared['kind'] == 'replacement':
            weeks, area = declared['weeks'], Decimal(declared['area_lexeme'])
            need(type(weeks) is int and weeks >= 0 and area.is_finite() and area >= 0
                 and area <= Decimal(quantity['area_lexeme']), 'SCAFFOLD_EVENT_QUANTITY_INVALID')
            return weeks, format(area, 'f')
    return task['weeks'][declared['kind']], quantity['area_lexeme']


def build_kernel_operands(task, loaded, quantity):
    """Prepare the existing DTOs; original kernel alone prices and discounts."""
    from .canonical_lcc_contracts import WORK_PACKAGE_OWNER_CONTEXT, SCHEDULE, RELATIVE_EVENT_SET, CATEGORIES
    scope, kit = task['scope'], loaded['data']
    need(task.get('zero_week_policy') in (None, ZERO_WEEK_POLICY), 'BUILDING_SCAFFOLD_ZERO_WEEK_POLICY_UNSUPPORTED')
    zero_disables = task.get('zero_week_policy') == ZERO_WEEK_POLICY
    source = {'record_id': loaded['record_ref']['permanent_id'] + '@' + loaded['record_ref']['record_version'],
              'sha256': loaded['record_ref']['sha256']}
    frozen = {'record_id': 'building-scaffold-input:' + digest(task), 'sha256': digest(task)}
    native = {'record_id': quantity['ref']['preparation_id'], 'sha256': quantity['ref']['input_sha256']}
    token = 'building-scaffold-service'
    services = project_kit_services(loaded)
    groups = {}
    for declared in task['work_package_events']:
        year_value = Decimal(declared['year'])
        need(year_value.is_finite() and (declared['kind'] == 'initial_installation' and year_value == 0 or
            declared['kind'] == 'replacement' and 0 < year_value < 50), 'BUILDING_SCAFFOLD_NO_TERMINAL_OR_OUTSIDE_STUDY_EVENT')
        key = declared['physical_work_package_id'];text = (declared['kind'], format(year_value, 'f'))
        terms = _event_quantities(task, declared, quantity)
        need(declared.get('originating_schedule_refs'), 'BUILDING_PACKAGE_ORIGINAL_SCHEDULE_REFERENCES_REQUIRED')
        if key in groups:
            need(groups[key]['identity'] == text and groups[key]['terms'] == terms, 'BUILDING_PACKAGE_PHYSICAL_EVENT_CONFLICT')
            groups[key]['refs'].extend(deepcopy(declared['originating_schedule_refs']))
        else:
            groups[key] = {'identity': text, 'terms': terms, 'refs': deepcopy(declared['originating_schedule_refs'])}
    events, replacements = [], []
    previous = scope['building_scope_id'] + ':scaffold-service:initial'
    for physical, group in sorted(groups.items(), key=lambda item: (Decimal(item[1]['identity'][1]), item[0])):
        kind, year = group['identity'];duration = str(group['terms'][0])
        event_id = 'building-scaffold-event:' + digest({'scope': scope, 'physical': physical, 'kind': kind, 'year': year})
        refs = list({digest(ref): ref for ref in group['refs']}.values())
        scaffold = {'access_required': True, 'setup_token': physical, 'work_zone': scope['building_scope_id'],
            'system_token': kit['system'], 'load_class': str(kit['load_class']), 'width_class_literal': kit['width_class'],
            'coverage_geometry_token': quantity['ref']['preparation_id'], 'duration_weeks': duration,
            'served_object_tokens': [token], 'sharing_basis': 'One declared actual whole-building facade work package',
            'allocation': {'method': 'unallocated', 'rationale': 'No wall or material allocation supplied'}}
        scaffold['access_required'] = not (zero_disables and Decimal(duration) == 0)
        lines, quantities, coverage, times = [], {}, {}, {}
        for role, operation in (OPERATIONS.items() if scaffold['access_required'] else ()):
            line_id = event_id + ':' + role;fact = services[role]['price_fact']
            amount = group['terms'][1]
            if fact['quantity_unit'] in ('m2week', 'm2_week'):
                amount = format(Decimal(amount) * Decimal(duration), 'f')
            lines.append({'line_id': line_id, 'service_token': role, 'purpose': 'main_lcc',
                'operations': [operation], 'object_tokens': [token], 'quantity': {'value': amount, 'unit': fact['quantity_unit']}})
            quantities[line_id] = {'value': amount, 'unit': fact['quantity_unit'], 'measurement_rule_ref': source,
                'measurement_basis': 'explicit_project_approximation', 'source_refs': [native]}
            coverage[line_id] = [{'object_token': token, 'scope_id': scope['building_scope_id'], 'operations': [operation], 'fraction': '1'}]
            times[line_id] = {'tau_years': year, 't_years': year, 'source_refs': [source, *refs]}
        schedule_id = None
        if kind == 'replacement':
            schedule_id = 'building-scaffold-schedule:' + digest({'physical': physical, 'year': year})
            following = scope['building_scope_id'] + ':scaffold-service:' + physical
            replacements.append({'event_id': schedule_id, 'event_year': year, 'object_tokens': [token],
                'removed_batches': {token: previous}, 'installed_batches': {token: following}})
            previous = following
        events.append({'event_id': event_id, 'project_fields': {'kind': kind, 'occurrence_date': None, 'payment_date': None,
            'object_tokens': [token], 'study_year': year, 'schedule_event_token': schedule_id, 'services': lines, 'scaffolding': scaffold},
            'owner_binding': {'physical_event_id': physical, 'event_year': year, 'frozen_input_ref': frozen,
                'source_refs': refs, 'quantity_bindings': quantities, 'coverage_bindings': coverage,
                'cashflow_time_bindings': times, 'shared_schedule_event_id': schedule_id, 'terminal_batch_bindings': {},
                'scaffold_evidence': {key: deepcopy(scaffold[key]) for key in
                    ('setup_token', 'work_zone', 'system_token', 'load_class', 'width_class_literal', 'coverage_geometry_token')}
                    | {'source_refs': [native]}
                    | ({'access_not_required_refs': [frozen]} if not scaffold['access_required'] else {})}})
    return {'owner_context': {'schema_version': WORK_PACKAGE_OWNER_CONTEXT, 'cost_scope': 'building_scaffold_work_package_only', 'workflow_path': task['workflow_path'],
        'assessment_id': 'building-scaffold:' + digest(scope), 'frozen_input_ref': frozen, 'fixture_only': False,
        'object_bindings': {token: {'object_id': scope['building_scope_id'], 'grain': 'service'}},
        'required_categories': {category: {'state': 'required' if category == 'scaffolding' and any(event['project_fields']['scaffolding']['access_required'] for event in events) else 'not_required',
            'source_refs': [source]} for category in CATEGORIES}},
        'economic_profile': deepcopy(task['economic_profile']), 'event_set': {'schema_version': RELATIVE_EVENT_SET, 'events': events,
            'time_basis': 'relative_study_years', 'origin': 'initial_installation', 'study_period_years': 50, 'assessment_scope': 'new_design'},
        'resolved_services': services, 'shared_schedule': {'schema_version': SCHEDULE, 'study_period_years': 50,
            'schedule_ref': {'record_id': 'building-scaffold-schedule:' + digest(replacements), 'sha256': digest(replacements)},
            'frozen_input_ref': frozen, 'events': replacements, 'terminal_batches': {token: previous}}}


def _work_package(service, task, execute_kernel):
    """One building package, original unique cashflows/PV; never a wall allocation."""
    from contextlib import nullcontext
    from normal_entry_pool_bridge_r1 import protected_admission_replay
    installed = getattr(service.pipeline_authority, "_installed_runtime", None)
    read_scope = installed.library_read_scope() if installed is not None and getattr(installed, "_library_read_scope", None) is None else nullcontext()
    with protected_admission_replay(), read_scope:
        service._serial()
        need(task.get('schema_version') == TASK and task.get('scope_grain') == 'building_work_package', 'BUILDING_WORK_PACKAGE_TASK_REQUIRED')
        scope = task['scope'];selected = task['selected_scaffold_kit_ref']
        loaded = _task_kit(service, task)
        weeks = task['weeks']
        need(task.get('zero_week_policy') in (None, ZERO_WEEK_POLICY), 'BUILDING_SCAFFOLD_ZERO_WEEK_POLICY_UNSUPPORTED')
        need(set(weeks) == {'initial_installation', 'replacement'} and all(type(x) is int and x >= 0 for x in weeks.values()),
             'BUILDING_SCAFFOLD_EXPLICIT_NONNEGATIVE_INTEGER_WEEKS_REQUIRED')
        quantity = building_quantity(service, task.get('building_quantity_ref'))
        if quantity['status'] != 'available':
            return {'status': 'waiting', 'scope_grain': 'building_work_package', 'scope': deepcopy(scope),
                'selected_scaffold_kit_ref': deepcopy(selected), 'quantity': quantity, 'cashflow_result': None,
                'reason_codes': quantity['reason_codes'], 'component_allocation': 'unallocated', 'kernel_called': False}
        need(all(task['building_quantity_ref']['scope'].get(key) == scope.get(key) for key in
            ('project_id', 'assessment_session_id', 'native_document_unique_id', 'building_scope_id', 'scenario_id')),
            'BUILDING_FACADE_QUANTITY_SCOPE_CHANGED')
        operands = deepcopy(task['original_kernel_operands']) if 'original_kernel_operands' in task else build_kernel_operands(task, loaded, quantity)
        expected_services = project_kit_services(loaded)
        need(operands['resolved_services'] == expected_services, 'BUILDING_PACKAGE_SINGLE_EXACT_KIT_REQUIRED')
        subjects = operands['owner_context']['object_bindings']
        need(len(subjects) == 1 and all(row.get('grain') == 'service' and row.get('object_id') == scope['building_scope_id']
            for row in subjects.values()), 'BUILDING_PACKAGE_CANNOT_REBIND_WALL_OR_MATERIAL_GRAIN')
        area = Decimal(quantity['area_lexeme']);events = operands['event_set']['events'];seen = set()
        declarations = {row['physical_work_package_id']:row for row in task['work_package_events']}
        if task.get('replacement_event_policy'):
            from .scaffold_events import resolve_events
            need(len(declarations) == len(task['work_package_events']),
                 'SCAFFOLD_EXPLICIT_EVENTS_REQUIRE_DISTINCT_WORK_PACKAGES')
            binding = task['facade_schedule_binding']
            native = _preparation(service, binding['native_capture_ref'])
            fields = ('event_id','year','component_category','description','facade_ids','weeks','enabled')
            adopted = [{key:row[key] for key in fields} for row in binding['replacement_events']]
            need(resolve_events(adopted, native) == binding['replacement_events'],
                 'SCAFFOLD_EVENT_ACTUAL_QUANTITY_CHANGED')
            expected_events = {(row['event_id'],str(row['year']),row['weeks'],row['area_lexeme'],row['component_category'],tuple(row['facade_ids']))
                               for row in binding['replacement_events']}
            actual_events = [(row['project_event_id'],row['year'],row['weeks'],row['area_lexeme'],row['component_category'],tuple(row['facade_ids']))
                             for row in task['work_package_events'] if row['kind']=='replacement']
            need(len(actual_events) == len(expected_events) and set(actual_events) == expected_events,
                 'SCAFFOLD_EVENT_DECLARED_SELECTION_CHANGED')
        for event in events:
            project, owned = event['project_fields'], event['owner_binding'];kind = project['kind'];year = Decimal(owned['event_year'])
            need(kind in weeks and (kind == 'initial_installation' and year == 0 or kind == 'replacement' and 0 < year < 50),
                 'BUILDING_SCAFFOLD_NO_TERMINAL_OR_OUTSIDE_STUDY_EVENT')
            identity = owned['physical_event_id']
            need(identity not in seen, 'BUILDING_PACKAGE_DUPLICATE_PHYSICAL_EVENT_MUST_BE_NORMALIZED');seen.add(identity)
            event_weeks, event_area = _event_quantities(task, declarations[identity], quantity)
            scaffold = project['scaffolding']
            need(Decimal(scaffold['duration_weeks']) == event_weeks and scaffold['system_token'] == loaded['data']['system'] and
                str(scaffold['load_class']) == str(loaded['data']['load_class']) and scaffold['width_class_literal'] == loaded['data']['width_class'] and
                scaffold['allocation']['method'] == 'unallocated', 'BUILDING_PACKAGE_KIT_DURATION_OR_ALLOCATION_CHANGED')
            if task.get('zero_week_policy') == ZERO_WEEK_POLICY and event_weeks == 0:
                need(scaffold['access_required'] is False and not project['services'] and
                     owned['scaffold_evidence'].get('access_not_required_refs'), 'BUILDING_PACKAGE_ZERO_WEEK_ACCESS_DECISION_REQUIRED')
                continue
            need(scaffold['access_required'] is True, 'BUILDING_PACKAGE_POSITIVE_WEEKS_REQUIRE_ACCESS')
            need({row['service_token'] for row in project['services']} == set(OPERATIONS) and len(project['services']) == 3,
                 'BUILDING_PACKAGE_THREE_UNIQUE_SERVICE_LINES_REQUIRED')
            for line in project['services']:
                role = line['service_token'];fact = expected_services[role]['price_fact'];native = owned['quantity_bindings'][line['line_id']]
                value = Decimal(event_area) * event_weeks if fact['quantity_unit'] in ('m2week', 'm2_week') else Decimal(event_area)
                need(Decimal(line['quantity']['value']) == value and line['quantity']['unit'] == fact['quantity_unit'] and
                    native['measurement_basis'] == 'explicit_project_approximation', 'BUILDING_PACKAGE_ACTUAL_AREA_BILLING_QUANTITY_REQUIRED')
        need(any(event['project_fields']['kind'] == 'initial_installation' for event in events), 'BUILDING_PACKAGE_CONSTRUCTION_EVENT_REQUIRED')
        from .canonical_lcc_kernel import evaluate_lcc
        from .canonical_lcc_contracts import EVENT_SET, PROFILE, RELATIVE_EVENT_SET, RELATIVE_PROFILES, OWNER_CONTEXT, WORK_PACKAGE_OWNER_CONTEXT
        from standard_sensitivity_r1.relative import relative_time
        relative = operands['economic_profile']['schema_version'] in RELATIVE_PROFILES
        def validate(value, schema):
            return validate_record(value, {OWNER_CONTEXT: WORK_PACKAGE_OWNER_CONTEXT, EVENT_SET: RELATIVE_EVENT_SET, PROFILE: operands['economic_profile']['schema_version']}.get(schema, schema) if relative else {OWNER_CONTEXT: WORK_PACKAGE_OWNER_CONTEXT}.get(schema, schema))
        validate(operands['owner_context'], OWNER_CONTEXT)
        validate(operands['event_set'], EVENT_SET)
        validate(operands['economic_profile'], PROFILE)
        if not execute_kernel:
            return {'status': 'prepared_for_original_kernel', 'kernel_called': False}
        result = evaluate_lcc(**operands, record_validator=validate, time_resolver=relative_time if relative else None, source_price_reporting=True)
        if task.get('ECO_attribution_version'):
            from .canonical_preparation import ECO_ATTRIBUTION_VERSION
            from .canonical_lcc import _maintenance
            need(task['ECO_attribution_version'] == ECO_ATTRIBUTION_VERSION,
                'BUILDING_SHARED_COST_ATTRIBUTION_VERSION_UNSUPPORTED')
            profile = task['primary_maintenance_profile']
            result['cost_scope'] = operands['owner_context']['cost_scope']
            result['cost_attribution'] = {'schema_version':'mas-eco-cost-attribution/1.0','level':'project',
                'project_shared_included':True,'component_allocation_required':False}
            method_ref = {'record_id':'mas-lcc-record:sha256:'+digest(profile),'bytes':len(canonical(profile)),'sha256':digest(profile)}
            construction_unused = task.get('zero_week_policy') == ZERO_WEEK_POLICY and weeks['initial_installation'] == 0
            if not construction_unused:
                result = _maintenance(result, {'derive_fixed_B0':True,'project_shared_base':True,
                    'scope_object_tokens':sorted(subjects),'profile':deepcopy(profile),'evidence_refs':[method_ref]})
            else:
                result['maintenance_scope'] = {'status':'not_required','reason':'no_construction_scaffold_base',
                    'source_refs':[operands['owner_context']['frozen_input_ref']]}
            for row in result['cashflows']:row['attribution_level'] = 'project'
            if task.get('replacement_event_policy'):
                by_event = {event['event_id']: declarations[event['owner_binding']['physical_event_id']]
                            for event in events}
                for row in result['cashflows']:
                    declared = by_event.get(row.get('event_id'))
                    if declared and declared['kind'] == 'replacement':
                        row['component_category_attribution'] = declared['component_category']
                        row['scaffold_event_description'] = declared['description']
                        row['scaffold_facade_ids'] = deepcopy(declared['facade_ids'])
                result['replacement_event_policy'] = task['replacement_event_policy']
            for row in result['cost_summary']['categories']:
                if row['category'] == 'maintenance':row['requirement_source_refs'] = [method_ref]
            result['phase_coverage'] = {'End_of_life':{'status':'not_required','reason_codes':[]}}
            if task.get('zero_week_policy') == ZERO_WEEK_POLICY:
                for phase, kind in (('Construction','initial_installation'),('Replacement','replacement')):
                    if not any(event['project_fields']['kind'] == kind and event['project_fields']['scaffolding']['access_required'] for event in events):
                        result['phase_coverage'][phase] = {'status':'not_required','reason_codes':[]}
            if not any(event['project_fields']['kind']=='replacement' for event in events):
                result['phase_coverage']['Replacement']={'status':'not_required','reason_codes':[]}
        if (task.get('replacement_event_coverage') != 'complete_declared_building_facade_schedule' and
                not (task.get('zero_week_policy') == ZERO_WEEK_POLICY and weeks['replacement'] == 0)):
            reason = 'BUILDING_FACADE_REPLACEMENT_EVENT_COVERAGE_NOT_BOUND'
            for view in (result['cost_summary']['total'], next(row for row in result['cost_summary']['categories'] if row['category'] == 'scaffolding')):
                view['missing_inputs'].append(reason)
                view.update(status='unavailable', present_value=None)
            result['phase_coverage'] = {**result.get('phase_coverage',{}), 'Construction': {'status': 'available_in_declared_scaffold_scope', 'reason_codes': []},
                'Replacement': {'status': 'unavailable', 'reason_codes': [reason]}}
        return {'status': 'evaluated', 'scope_grain': 'building_work_package', 'scope': deepcopy(scope),
            'selected_scaffold_kit_ref': deepcopy(selected), 'quantity': quantity, 'cashflow_result': result,
            'reason_codes': result['cost_summary']['total']['missing_inputs'], 'component_allocation': 'unallocated',
            'kernel_called': True, 'full_building_LCC_claimed': False, 'building_B0_complete': False,
            **({'ECO_attribution_version': task['ECO_attribution_version']} if task.get('ECO_attribution_version') else {})}


def evaluate_work_package(service, task):
    return _work_package(service, task, True)


def component_reference(result_ref, result):
    reasons = result['reason_codes'] if result.get('ECO_attribution_version') else result['reason_codes'] + ['SHARED_BUILDING_SCAFFOLD_COST_NOT_ALLOCATED_TO_COMPONENT']
    return {'building_work_package_result_ref': deepcopy(result_ref), 'scope': deepcopy(result['scope']),
        'scope_grain': 'building_work_package', 'status': result['status'],
        'selected_scaffold_kit_ref': deepcopy(result['selected_scaffold_kit_ref']), 'component_allocation': 'unallocated',
        'component_amount': None, 'reason_codes': sorted(set(reasons)), 'attribution_level':'project'}


def requires_construction_preparation_successor(prepared):
    """Only the old false attribution/scope gap requests a fresh immutable cost preparation."""
    if prepared.get('construction_scaffold_preparation_version') == CONSTRUCTION_PREPARATION_VERSION:
        return False
    if prepared.get('building_scaffold_preparation_gaps') not in (
            ['FROZEN_BUILDING_QUANTITY_PROJECT_DOCUMENT_SCENARIO_CHANGED'],
            ["BUILDING_SCAFFOLD_PREPARATION_LOCAL_GAP:'state_before'"]):
        return False
    context = prepared.get('project_context') or {};publication = context.get('building_quantity_publication') or {}
    scope = publication.get('scope') or {};scenario = prepared.get('scenario') or {}
    if (not (context.get('context') or {}).get('selected_scaffold_kit_ref')
            or publication.get('schema_version') != 'mas-building-quantity-publication/1.0'
            or publication.get('status') != 'available' or 'ECO_attribution_version' in publication
            or prepared.get('ECO_attribution_version') != ECO_ATTRIBUTION_VERSION
            or scenario.get('building_scaffold_work_package_task_ref') is not None):
        return False
    return (all(scope.get(key) and scope[key] == prepared.get('scope',{}).get(key)
                for key in ('project_id','assessment_session_id','native_document_unique_id'))
        and all(scope.get(key) and scope[key] == scenario.get(key) for key in ('scenario_id','method_id'))
        and all(type(publication.get(key)) is dict and publication[key].get('scope') == scope
                for key in ('building_quantity_ref','native_capture_ref')))


def prepare_construction_for_frozen_input(service, prepared, *, verified_model=None, accepted_model_ref=None):
    """Prepare the supported building construction scope, never future events."""
    prepared['construction_scaffold_preparation_version'] = CONSTRUCTION_PREPARATION_VERSION
    if prepared['scope']['component_category'] != 'external_wall':
        prepared['building_scaffold_scope_status'] = 'component_outside_confirmed_facade_scope'
        return
    context_view = prepared['project_context'];context = context_view.get('context', {})
    selected, release = _selected_context_kit(context_view)
    if selected is None or prepared['scenario'].get('building_scaffold_work_package_task_ref') is not None:
        return
    publication = context_view.get('building_quantity_publication')
    if not publication:
        prepared['building_scaffold_preparation_gaps'] = ['WHOLE_BUILDING_FACADE_BIM_INPUT_REQUIRED']
        return
    quantity_ref, native_ref = publication.get('building_quantity_ref'), publication.get('native_capture_ref')
    original, native = _read_building_quantity_publication(service, quantity_ref, native_ref)
    need(all(publication.get(key) == original[key] for key in original), 'FROZEN_BUILDING_QUANTITY_PUBLICATION_CHANGED')
    if quantity_ref is None:
        prepared['building_scaffold_preparation_gaps'] = original['reason_codes']
        return
    from .component_assessment import COMPACT_CAPTURE, native_expectation_document
    capture = prepared['capture']
    compact = capture.get('schema_version') == COMPACT_CAPTURE
    model = verified_model
    ref = accepted_model_ref or prepared.get('accepted_model_ref')
    if compact:
        need(ref is not None and capture['accepted_model_ref'] == ref,
             'BUILDING_COMPACT_CAPTURE_EXACT_PARENT_REQUIRED')
    if (compact or original.get('facade_measurement_method') == LEVEL_FACADE_METHOD) and model is None and ref:
        from .model_acceptance import read_model
        model = read_model(service.canonical_assessment, ref)
    observation = capture['observation']
    if observation.get('schema_version') == 'mas-native-component-observation/1.0':
        need(observation.get('component_id') == 'external_wall', 'BUILDING_SCAFFOLD_NATIVE_FACADE_CATEGORY_REQUIRED')
        wall = observation['element']
    else:
        wall = observation['state_before']['wall']
    component = wall['unique_id']
    need(component == prepared['scope']['component_instance_id'] and type(wall.get('version_guid')) is str
         and bool(wall['version_guid']), 'BUILDING_SCAFFOLD_EXACT_COMPONENT_IDENTITY_REQUIRED')
    if (model is not None and any(row['unique_id'] == component for row in original['native_facade_inventory'])
            and confirmed_facade_refresh_pending(service, original, model, saved_native=native)):
        prepared['building_scaffold_preparation_gaps'] = [FACADE_REFRESH_PENDING]
        return
    if original.get('facade_measurement_method') == LEVEL_FACADE_METHOD:
        gap = level_quantity_gap(original, model)
        if gap:
            prepared['building_scaffold_preparation_gaps'] = [gap]
            return
    if not (all(original['scope'].get(key) == prepared['scope'].get(key) for key in
        ('project_id', 'assessment_session_id', 'native_document_unique_id')) and
        all(original['scope'][key] == prepared['scenario'][key] for key in ('scenario_id', 'method_id'))):
        prepared['building_scaffold_preparation_gaps'] = ['FROZEN_BUILDING_QUANTITY_PROJECT_DOCUMENT_SCENARIO_CHANGED']
        return
    # Attribution belongs to the prepared cost input, not the BIM quantity publication.
    attribution = prepared.get('ECO_attribution_version')
    need(attribution is None or attribution == ECO_ATTRIBUTION_VERSION,
         'BUILDING_SHARED_COST_ATTRIBUTION_VERSION_UNSUPPORTED')
    if component not in {row['native_identity_refs'][0]['element_unique_id'] for row in native['facades']}:
        prepared['building_scaffold_scope_status'] = 'component_outside_confirmed_facade_scope'
        return
    measured = next(row['native_identity_refs'][0] for row in native['facades']
        if row['native_identity_refs'][0]['element_unique_id'] == component)
    if measured['version_guid'] != wall['version_guid']:
        prepared['building_scaffold_preparation_gaps'] = ['BUILDING_FACADE_NATIVE_OBJECT_VERSION_CHANGED_RECAPTURE_REQUIRED']
        return
    current_native = capture.get('native_expectation_after') or {}
    if compact:
        need(model is not None and model['scope'] == ref['scope'], 'BUILDING_COMPACT_CAPTURE_EXACT_PARENT_REQUIRED')
        current_native = model['source_packet']['native_expectation_after']
        document = native_expectation_document(capture)
        need(all(current_native.get(key) == value for key, value in document.items()),
             'BUILDING_COMPACT_CAPTURE_EXACT_PARENT_REQUIRED')
    old_native = native.get('original_native_expectation') or {}
    old_objects = {row['unique_id']: row['version_guid'] for row in original['native_facade_inventory']
                   + original.get('native_facade_level_dependencies', [])}
    current_objects = {row['unique_id']: row['version_guid'] for row in current_native.get('objects', [])
                       if row['unique_id'] in old_objects}
    if (current_native.get('document_unique_id') != original['native_document_unique_id'] or
            not old_native or any(current_objects.get(uid) != version for uid, version in old_objects.items())):
        prepared['building_scaffold_preparation_gaps'] = ['BUILDING_FACADE_FULL_NATIVE_INVENTORY_FRESHNESS_NOT_BOUND_OR_CHANGED']
        return
    operands = (prepared.get('lifecycle_cost_input') or {}).get('operands', {})
    profile = prepared.get('project_economic_profile', operands.get('economic_profile'))
    if not (type(profile) is dict and profile.get('schema_version') in ('mas-lcc-relative-economic-profile/2.0', 'mas-lcc-project-economic-profile/3.0')
            and profile.get('assessment_scope') == 'new_design' and profile.get('origin') == 'initial_installation'):
        prepared['building_scaffold_preparation_gaps'] = ['BUILDING_SCAFFOLD_RELATIVE_YEAR0_ECONOMIC_PROFILE_NOT_BOUND']
        return
    scope = deepcopy(original['scope'])
    identity = {key: scope[key] for key in ('project_id', 'assessment_session_id', 'native_document_unique_id', 'building_scope_id', 'scenario_id')}
    source = {'record_id': native_ref['preparation_id'], 'sha256': native_ref['input_sha256']}
    task = {'schema_version': TASK, 'zero_week_policy': ZERO_WEEK_POLICY, 'scope_grain': 'building_work_package', 'scope': scope,
        'preparation_kind': 'construction_only_from_accepted_facade_quantity',
        'selected_scaffold_kit_ref': deepcopy(selected), 'scaffolding_release_ref': deepcopy(release),
        'building_quantity_ref': deepcopy(quantity_ref),
        'weeks': {'initial_installation': context['scaffold_installation_weeks'], 'replacement': context['scaffold_replacement_weeks']},
        'workflow_path': operands.get('owner_context', {}).get('workflow_path', 'path_a'), 'economic_profile': deepcopy(profile),
        **({'ECO_attribution_version': prepared['ECO_attribution_version'], 'primary_maintenance_profile': deepcopy(prepared['project_primary_maintenance_profile'])}
            if prepared.get('project_primary_maintenance_profile') and prepared.get('ECO_attribution_version') else {}),
        'replacement_event_coverage': 'not_bound_full_building_replacement_schedule',
        'work_package_events': [{'physical_work_package_id': 'building-construction:' + digest(identity),
            'kind': 'initial_installation', 'year': '0', 'originating_schedule_refs': [source]}]}
    component_scope = _single_wall_scope(native, prepared, native_ref, quantity_ref)
    if component_scope is not None and context.get('scaffold_replacement_events') is None:
        from .canonical_lcc_family import shared_replacement_events
        schedules = [row['ENV_input']['replacement_schedule'] for row in prepared['slots']]
        complete = all(row.get('status') == 'complete' for row in schedules)
        task.update(preparation_kind='single_selected_wall_assessment', component_scope_binding=component_scope,
            component_schedule_dependencies={component:digest(schedules)},
            replacement_event_coverage=('complete_declared_building_facade_schedule' if complete
                else 'single_wall_replacement_schedule_incomplete'))
        years = sorted({str(event['year']) for schedule in schedules for event in schedule.get('events') or []}, key=Decimal)
        for year in years:
            need(Decimal(0) < Decimal(year) < Decimal(50), 'SINGLE_WALL_REPLACEMENT_OUTSIDE_STUDY_PERIOD')
            task['work_package_events'].append({'physical_work_package_id':'single-wall-scaffold-replacement:' + digest({'scope':scope,'year':year}),
                'kind':'replacement','year':year,'originating_schedule_refs':[source,
                    {'record_id':'single-wall-frozen-schedule:'+component,'sha256':digest(schedules)}]})
    prepared['scenario']['building_scaffold_work_package_task_ref'] = prepare_work_package(service, task)


def shared_for_prepared(service, prepared):
    """Explicit Analyze joins the saved building package; ordinary GET never does."""
    allocation_gap=[] if prepared.get('ECO_attribution_version')==ECO_ATTRIBUTION_VERSION else ['SHARED_BUILDING_SCAFFOLD_COST_NOT_ALLOCATED_TO_COMPONENT']
    view = prepared['project_context']
    context = view.get('context', {})
    selected, release = _selected_context_kit(view)
    if selected is None:
        return []
    if prepared.get('building_scaffold_scope_status') == 'component_outside_confirmed_facade_scope':
        return []
    try:
        need(validate_selected_kit(service, selected)['release_ref'] == release,
             'SCAFFOLD_PROJECT_PACKAGE_SELECTION_CHANGED')
    except ValueError as error:
        if str(error) not in ('SCAFFOLD_PROJECT_PACKAGE_NOT_SELECTED', 'SCAFFOLD_PROJECT_PACKAGE_SELECTION_CHANGED',
                              'POOL_SERVICE_NOT_IN_SELECTED_PACKAGE', 'POOL_SELECTED_SERVICE_MEMBER_REVOKED'):
            raise
        return [{'scope_grain': 'building_work_package', 'status': 'unavailable', 'selected_scaffold_kit_ref': deepcopy(selected),
            'building_work_package_result_ref': None, 'component_allocation': 'unallocated', 'component_amount': None,
            'reason_codes': [str(error), *allocation_gap]}]
    task_ref = prepared['scenario'].get('building_scaffold_work_package_task_ref')
    if task_ref is None:
        return [{'scope_grain': 'building_work_package', 'status': 'waiting', 'selected_scaffold_kit_ref': deepcopy(selected),
            'building_work_package_result_ref': None, 'component_allocation': 'unallocated', 'component_amount': None,
            'reason_codes': sorted(set(prepared.get('building_scaffold_preparation_gaps',
                ['BUILDING_SCAFFOLD_ORIGINAL_TASK_INPUT_NOT_BOUND']) + allocation_gap))}]
    task = _preparation(service, task_ref)
    need(task['selected_scaffold_kit_ref'] == selected and task['weeks'] == {
        'initial_installation': context['scaffold_installation_weeks'], 'replacement': context['scaffold_replacement_weeks']},
        'BUILDING_WORK_PACKAGE_CONTEXT_SELECTION_OR_WEEKS_CHANGED')
    need(all(task['scope'].get(key) == prepared['scope'].get(key) for key in
        ('project_id', 'assessment_session_id', 'native_document_unique_id')), 'BUILDING_WORK_PACKAGE_COMPONENT_PROJECT_CHANGED')
    if task.get('preparation_kind') == 'construction_only_from_accepted_facade_quantity':
        need(task['replacement_event_coverage'] == 'not_bound_full_building_replacement_schedule' and
            all(row['kind'] == 'initial_installation' and row['year'] == '0' for row in task['work_package_events']),
            'CONSTRUCTION_ONLY_TASK_CANNOT_ASSERT_BUILDING_REPLACEMENT_COVERAGE')
    else:
        schedule = task.get('component_schedule_dependencies', {}).get(prepared['scope']['component_instance_id'])
        expected = digest([row['ENV_input']['replacement_schedule'] for row in prepared['slots']])
        need(schedule == expected, 'BUILDING_WORK_PACKAGE_CURRENT_COMPONENT_SCHEDULE_NOT_BOUND')
    binding = checked_component_scope(service, prepared, task)
    facts, ref = save_work_package(service, task_ref)
    reference = component_reference(ref, facts)
    if binding is not None and not prepared.get('ECO_attribution_version'):
        result = facts['cashflow_result']
        reference.update(component_allocation='identical_explicit_component_scope',
            component_scope_binding=deepcopy(binding), component_cashflow_result=deepcopy(result),
            component_amount=result['cost_summary']['total']['present_value'],
            reason_codes=deepcopy(facts['reason_codes']))
    return [reference]


def prepare_work_package(service, task):
    service.canonical_assessment._permission('capture_assessment')
    need(task.get('schema_version') == TASK and task.get('scope_grain') == 'building_work_package', 'BUILDING_WORK_PACKAGE_TASK_REQUIRED')
    need(task.get('scaffolding_release_ref') and validate_selected_kit(service, task['selected_scaffold_kit_ref'])['release_ref']
         == task['scaffolding_release_ref'], 'SCAFFOLD_PROJECT_PACKAGE_SELECTION_CHANGED')
    scope = task['scope'];session = service.canonical_assessment._session()
    need(all(scope.get(key) == session[key] for key in ('project_id', 'assessment_session_id')), 'BUILDING_WORK_PACKAGE_PROJECT_SESSION_CHANGED')
    _work_package(service, task, False)
    sha = digest(task);ref = {'preparation_id': 'building-scaffold-task:' + sha, 'scope': deepcopy(scope), 'input_sha256': sha}
    entry = service.package_source_entry
    with service.shared_broker.raw_bytes(len(canonical(task))), entry.mutex:
        entry.namespace.prepare(ref['preparation_id'], scope, sha, task)
    need(_preparation(service, ref) == task, 'BUILDING_WORK_PACKAGE_ORIGINAL_PREPARATION_READBACK')
    return ref


def _work_package_result_storage(owner, authority):
    from mas_installed_product.backend.reviewed_material_store import SCAFFOLD_RESULT_READER
    from material_pipeline_integration_r1.installed_runtime_admission import InstalledRuntimeBinding
    from .domain_execution import _result_storage_format
    installed = getattr(authority, '_installed_runtime', None)
    if (type(installed) is InstalledRuntimeBinding
            and SCAFFOLD_RESULT_READER in installed.lifecycle.record.get('minimum_store_reader', ())):
        return _result_storage_format(owner, authority, permit_compact=True)


def save_work_package(service, task_ref):
    from .domain_execution import _seal_canonical_result
    owner = service.canonical_assessment
    authority = owner._permission('analyze_assessment')
    task = _preparation(service, task_ref);scope = task_ref['scope'];sha = task_ref['input_sha256']
    entry = service.package_source_entry;namespace = entry.namespace
    need(entry is owner.entry, 'BUILDING_WORK_PACKAGE_ORIGINAL_OWNER_ENTRY_REQUIRED')
    _task_kit(service, task)
    state = namespace.known_preparation_state(task_ref['preparation_id'], scope, sha)
    if state['state'] == 'COMPLETED':
        saved = state['sealed_result']
        return deepcopy(saved['result']['facts']), {'result_id': saved['result']['result_id'], 'result_sha256': saved['result_sha256'], 'scope': deepcopy(scope)}
    need(state['state'] == 'PREPARED', 'BUILDING_WORK_PACKAGE_ORIGINAL_OUTCOME_UNSETTLED_DO_NOT_REPLAY')
    storage = _work_package_result_storage(owner, authority)
    job, execute = namespace.claim(task_ref['preparation_id'], 'building-scaffold-evaluate:' + sha, scope, sha)
    need(execute, 'BUILDING_WORK_PACKAGE_ORIGINAL_OUTCOME_UNSETTLED_DO_NOT_REPLAY')
    try:
        with service.shared_broker.raw_bytes(len(canonical(task))):
            facts = evaluate_work_package(service, task)
        with entry.mutex:
            state = _seal_canonical_result(owner, job, scope, sha, facts, storage_format=storage)
        saved = state['sealed_result']
        return deepcopy(facts), {'result_id': saved['result_id'], 'result_sha256': saved['result_sha256'], 'scope': deepcopy(scope)}
    except BaseException as primary:
        entry.last_failure = primary
        try:namespace.terminal(job, scope, sha, 'FAILED')
        except BaseException as secondary:entry.secondary_failures.append(secondary)
        raise


FACADE_SCHEDULE_BINDING_VERSION = 'mas-building-facade-schedule-binding/1.0'


def _same_facade_native_operands(model, obj, catalogue, accepted_model_ref, prepared):
    """Use the same selected native representation as original preparation."""
    from .component_assessment import CAPTURE, COMPACT_CAPTURE
    from .model_acceptance import component_packet, native_operands
    capture = prepared['capture']
    legacy = 'mas-canonical-component-native-capture/1.0'
    need(capture.get('schema_version') in (legacy, CAPTURE, COMPACT_CAPTURE),
         'BUILDING_FACADE_SAVED_NATIVE_CAPTURE_FORM_UNSUPPORTED')
    current = component_packet(model, obj, catalogue,
        legacy_wall=capture['schema_version'] == legacy,
        verified_model_ref=accepted_model_ref,
        compact_host=capture['schema_version'] == COMPACT_CAPTURE)
    return native_operands(capture['observation']) == native_operands(current['observation'])


def _facade_schedule_inputs(service, accepted_model_ref, scientific_input_refs):
    """Join frozen current model/input facts; never gather a subset as a building."""
    owner = service.canonical_assessment
    owner._permission('read_assessment')
    entry = service.package_source_entry
    head = entry.namespace.model_head(owner._session())
    need(head is not None and head['value']['accepted_model_ref'] == accepted_model_ref,
         'BUILDING_FACADE_CURRENT_ACCEPTED_MODEL_REQUIRED')
    model = _preparation(service, accepted_model_ref)
    objects = {row['instance_id']: row for row in model['objects']}
    need(len(objects) == len(model['objects']), 'BUILDING_FACADE_DUPLICATE_MODEL_INSTANCE')
    context_view = owner.context_view or {}
    context = context_view.get('context', {})
    selected, release = _selected_context_kit(context_view)
    need(selected is not None, 'BUILDING_SCAFFOLD_KIT_NOT_SELECTED')
    publication = context_view.get('building_quantity_publication') or {}
    native_ref = publication.get('native_capture_ref');quantity_ref = publication.get('building_quantity_ref')
    need(native_ref is not None and quantity_ref is not None, 'WHOLE_BUILDING_FACADE_BIM_INPUT_REQUIRED')
    checked = validate_building_quantity_publication(service, quantity_ref, native_ref)
    need(all(publication.get(key) == value for key,value in checked.items()), 'FROZEN_BUILDING_QUANTITY_PUBLICATION_CHANGED')
    native = _preparation(service, native_ref)
    need(not confirmed_facade_refresh_pending(service, checked, model, saved_native=native), FACADE_REFRESH_PENDING)
    need(native.get('scope_confirmation', {}).get('assessment_scope_adoption') is None,
         'EXPLICIT_SINGLE_WALL_SCOPE_USES_EXISTING_COMPONENT_BINDING')
    scope = native['scope']
    need(all(scope.get(key) == accepted_model_ref['scope'].get(key) for key in
             ('project_id','assessment_session_id','native_document_unique_id')),
         'BUILDING_FACADE_MODEL_PROJECT_DOCUMENT_CHANGED')
    inventory = checked['native_facade_inventory']
    ids = [row['unique_id'] for row in inventory]
    need(ids and len(ids) == len(set(ids)), 'BUILDING_FACADE_DUPLICATE_NATIVE_INSTANCE')
    need(set(ids) <= set(objects), 'FULL_FACADE_CURRENT_DEPENDENCIES_NOT_OBSERVED_SUBSET_NOT_REPRICED')
    if checked.get('facade_measurement_method') == LEVEL_FACADE_METHOD:
        gap = level_quantity_gap(checked, model)
        if gap:
            raise ValueError(gap)
    from .project_scenario import resolve_project_scenario
    adopted = resolve_project_scenario(service, context_view)
    profile = adopted.get('economic_profile')
    need(type(profile) is dict and profile.get('schema_version') in ('mas-lcc-relative-economic-profile/2.0', 'mas-lcc-project-economic-profile/3.0')
         and profile.get('assessment_scope') == 'new_design' and profile.get('origin') == 'initial_installation',
         'BUILDING_SCAFFOLD_RELATIVE_YEAR0_ECONOMIC_PROFILE_NOT_BOUND')
    need(all(adopted['scenario'].get(key) == scope.get(key) for key in ('scenario_id','method_id')),
         'BUILDING_FACADE_SCENARIO_METHOD_CHANGED')
    supplied = {}
    for ref in scientific_input_refs:
        uid = ref['scope']['component_instance_id']
        need(uid not in supplied, 'BUILDING_FACADE_DUPLICATE_PREPARATION_REFERENCE')
        need(uid in objects, 'BUILDING_FACADE_PREPARATION_OUTSIDE_ACCEPTED_MODEL')
        need(head['value'].get('component_inputs', {}).get(uid) == ref,
             'BUILDING_FACADE_PREPARATION_NOT_CURRENT_MODEL_BINDING')
        supplied[uid] = ref
    refs, dependencies, years = {}, {}, {}
    explicit = context.get('scaffold_replacement_events') is not None
    if explicit:
        from .scaffold_events import resolve_events
        resolved_events = resolve_events(context['scaffold_replacement_events'], native)
        for identity in inventory:
            uid = identity['unique_id']; obj = objects[uid]
            need(obj.get('component_id') == 'external_wall'
                 and obj['identity_binding']['element_unique_id'] == uid
                 and obj['identity_binding']['document_id'] == scope['native_document_unique_id']
                 and obj['identity_binding']['version_id'] == identity['version_guid'],
                 'BUILDING_FACADE_NATIVE_INSTANCE_VERSION_CHANGED')
            dependencies[uid] = {'native_identity':deepcopy(obj['identity_binding'])}
            if uid in supplied:
                refs[uid] = deepcopy(supplied[uid])
    for identity in ([] if explicit else inventory):
        uid = identity['unique_id'];obj = objects[uid]
        need(obj.get('component_id') == 'external_wall' and obj['identity_binding']['element_unique_id'] == uid
             and obj['identity_binding']['document_id'] == scope['native_document_unique_id']
             and obj['identity_binding']['version_id'] == identity['version_guid'],
             'BUILDING_FACADE_NATIVE_INSTANCE_VERSION_CHANGED')
        ref = supplied.get(uid, head['value'].get('component_inputs', {}).get(uid))
        need(ref is not None, 'BUILDING_FACADE_SAVED_COMPONENT_SCHEDULE_MISSING')
        prepared = _preparation(service, ref)
        need(prepared.get('schema_version') == 'mas-canonical-scientific-input/1.0'
             and prepared['scope'] == ref['scope'] and prepared['scope']['component_instance_id'] == uid
             and all(prepared['scope'].get(key) == accepted_model_ref['scope'].get(key) for key in
                 ('project_id','assessment_session_id','native_document_unique_id','catalogue_ref')),
             'BUILDING_FACADE_SAVED_PREPARATION_SCOPE_CHANGED')
        need(all(prepared['scenario'].get(key) == scope.get(key) for key in ('scenario_id','method_id'))
             and prepared.get('project_economic_profile') == profile,
             'BUILDING_FACADE_SAVED_METHOD_OR_ECONOMIC_PROFILE_CHANGED')
        need(_same_facade_native_operands(model, obj, owner.catalogue, accepted_model_ref, prepared),
             'BUILDING_FACADE_SAVED_NATIVE_SNAPSHOT_CHANGED')
        # Existing fresh source/Use/adoption guards; no evaluation or raw-source reader.
        owner._revalidate(prepared)
        from .catalogue.canonical_capture import portable_material_reference, native_source_matches
        physical = [row for row in obj['material_bindings'] if type(row.get('physical_binding')) is dict]
        legacy = [row['physical_binding'] for row in physical
                  if portable_material_reference(row['physical_binding'],owner.catalogue) is None]
        bindings = {row['canonical_slot_id']:row for row in legacy}
        need(len(bindings) == len(legacy), 'BUILDING_FACADE_DUPLICATE_PHYSICAL_SLOT_BINDING')
        slots = prepared['slots'];slot_ids = [row['slot_id'] for row in slots]
        required = {row['slot_id'] for row in owner.catalogue['material_slots'] if row['main_component_id'] == 'external_wall'}
        need(required and len(slot_ids) == len(set(slot_ids)) and set(slot_ids) == required,
             'BUILDING_FACADE_SELECTED_CATALOGUE_SLOT_SCHEDULE_COVERAGE_REQUIRED')
        values = []
        for index,row in enumerate(slots):
            schedule = row['ENV_input']['replacement_schedule'];binding = row['binding']
            native_binding = bindings.get(row['slot_id'])
            material_release = (native_binding or {}).get('release_binding') or {}
            matched = (native_binding is not None and binding.get('canonical_slot_id') == native_binding.get('canonical_slot_id')
                 and binding.get('library_identity') == native_binding.get('library_identity')
                 and binding.get('imported_record_ref') == material_release.get('record_ref')
                 and binding.get('source_profile_id') == material_release.get('source_profile_id'))
            if native_binding is None:
                # Thin metadata stays physical; the exact qualified source/Use is the frozen Owner binding above.
                native_uid = (binding.get('material') or {}).get('unique_id')
                thin = [row['physical_binding'] for row in physical if native_uid
                        and (row.get('material') or {}).get('unique_id') == native_uid
                        and portable_material_reference(row['physical_binding'],owner.catalogue) is not None]
                matched = len(thin) == 1 and native_source_matches(thin[0],binding)
            need(matched and type(binding.get('qualified_Use_ref')) is dict,
                 'BUILDING_FACADE_CURRENT_MATERIAL_USE_BINDING_CHANGED')
            need(schedule.get('status') == 'complete' and schedule.get('schedule_sha256') ==
                 digest({key:value for key,value in schedule.items() if key != 'schedule_sha256'}),
                 'BUILDING_FACADE_REPLACEMENT_SCHEDULE_INCOMPLETE_OR_CHANGED')
            values.append({'slot_id':row['slot_id'],'binding':deepcopy(binding),
                'schedule_sha256':schedule['schedule_sha256'],'service_life':deepcopy(row.get('source_Use', {}).get('service_life'))})
            for event in schedule.get('events') or []:
                year = Decimal(str(event['year']))
                need(year.is_finite() and 0 < year < 50, 'BUILDING_SCAFFOLD_NO_TERMINAL_OR_OUTSIDE_STUDY_EVENT')
                pointer = {'record_id':ref['preparation_id']+'#/slots/'+str(index)+'/ENV_input/replacement_schedule',
                           'sha256':schedule['schedule_sha256']}
                years.setdefault(format(year.normalize(),'f'), []).append(pointer)
        refs[uid] = deepcopy(ref)
        dependencies[uid] = {'scope':deepcopy(prepared['scope']), 'native_identity':deepcopy(obj['identity_binding']),
                             'material_schedules':values}
    identity = {'schema_version':FACADE_SCHEDULE_BINDING_VERSION,'zero_week_policy':ZERO_WEEK_POLICY,'scope':deepcopy(scope),
        'native_capture_ref':deepcopy(native_ref),'building_quantity_ref':deepcopy(quantity_ref),
        'selected_scaffold_kit_ref':deepcopy(selected), 'scaffolding_release_ref':deepcopy(release),
        'weeks':{'initial_installation':context['scaffold_installation_weeks'],'replacement':context['scaffold_replacement_weeks']},
        'economic_profile':deepcopy(profile),'scenario_adoption_ref':deepcopy(adopted['adoption_ref']),
        'ECO_attribution_version': ECO_ATTRIBUTION_VERSION,
        'primary_maintenance_profile': deepcopy(adopted['profile_definition']),
        'facade_dependencies':dependencies}
    if explicit:
        from .scaffold_events import VERSION
        identity.update(replacement_event_policy=VERSION,
            replacement_events=resolved_events,
            project_context_revision_id=context_view['revision_id'])
    return identity, refs, years, set(ids) <= set(supplied)


def _superseded_construction_refs(service, binding):
    """Annotate exact saved construction-only predecessors; never rewrite their ledgers."""
    source = {'record_id':binding['native_capture_ref']['preparation_id'],'sha256':binding['native_capture_ref']['input_sha256']}
    refs,seen = [],set()
    for prepared_ref in binding['source_preparation_refs'].values():
        prepared = _preparation(service,prepared_ref)
        task_ref = prepared.get('scenario',{}).get('building_scaffold_work_package_task_ref')
        if task_ref is None or digest(task_ref) in seen:continue
        seen.add(digest(task_ref));task = _preparation(service,task_ref)
        if (task.get('preparation_kind') != 'construction_only_from_accepted_facade_quantity'
                or task.get('replacement_event_coverage') != 'not_bound_full_building_replacement_schedule'
                or task.get('scope') != binding['scope'] or task.get('building_quantity_ref') != binding['building_quantity_ref']
                or task.get('selected_scaffold_kit_ref') != binding['selected_scaffold_kit_ref']
                or task.get('scaffolding_release_ref') != binding.get('scaffolding_release_ref')
                or task.get('weeks') != binding['weeks'] or task.get('economic_profile') != binding['economic_profile']):continue
        events = task.get('work_package_events') or []
        if not events or any(event.get('kind') != 'initial_installation' or Decimal(event['year']) != 0
                             or source not in event.get('originating_schedule_refs',[]) for event in events):continue
        state = service.package_source_entry.namespace.known_preparation_state(task_ref['preparation_id'],task_ref['scope'],task_ref['input_sha256'])
        if state['state'] != 'COMPLETED':continue
        saved=state['sealed_result'];result=saved['result']
        need(saved['result_sha256']==digest(result) and result['scope']==binding['scope']
             and result['input_sha256']==task_ref['input_sha256'], 'BUILDING_FACADE_OLD_CONSTRUCTION_RESULT_CHANGED')
        if 'BUILDING_FACADE_REPLACEMENT_EVENT_COVERAGE_NOT_BOUND' not in result['facts'].get('reason_codes',[]):continue
        refs.append({'result_id':saved['result_id'],'result_sha256':saved['result_sha256'],'scope':deepcopy(binding['scope'])})
    return sorted(refs,key=lambda row:(row['result_id'],row['result_sha256']))


def _facade_contribution(service, task_ref, binding):
    entry = service.package_source_entry
    task = _preparation(service, task_ref)
    need(task.get('facade_schedule_binding') == binding, 'BUILDING_FACADE_PACKAGE_BINDING_CHANGED')
    state = entry.namespace.known_preparation_state(task_ref['preparation_id'],task_ref['scope'],task_ref['input_sha256'])
    need(state['state'] == 'COMPLETED', 'BUILDING_FACADE_PACKAGE_NOT_SAVED')
    saved = state['sealed_result'];result = saved['result'];facts = result['facts']
    need(saved['result_id'] == result['result_id'] and saved['result_sha256'] == digest(result)
         and result['scope'] == task_ref['scope'] and result['input_sha256'] == task_ref['input_sha256'],
         'BUILDING_FACADE_PACKAGE_RESULT_HASH_OR_SCOPE_CHANGED')
    ref = {'result_id':saved['result_id'],'result_sha256':saved['result_sha256'],'scope':deepcopy(task_ref['scope'])}
    contribution = component_reference(ref,facts)
    contribution.update(original_saved_result=deepcopy(saved),task_ref=deepcopy(task_ref),
        native_capture_ref=deepcopy(binding['native_capture_ref']),building_quantity_ref=deepcopy(binding['building_quantity_ref']),
        facade_schedule_binding=deepcopy(binding),current_binding_status='current',
        superseded_construction_result_refs=_superseded_construction_refs(service,binding))
    return contribution


def finalize_facade_work_package(service, accepted_model_ref, scientific_input_refs, *, workflow_path):
    """One explicit scope completion; same original writer/kernel and exact durable intent."""
    from .domain_execution import _seal_canonical_result
    owner = service.canonical_assessment
    envelope = {'schema_version':'mas-current-building-work-package-contributions/1.0',
        'accepted_model_ref':deepcopy(accepted_model_ref),'scientific_input_refs':deepcopy(scientific_input_refs),
        'status':'waiting','contributions':[],'reason_codes':[]}
    try:
        need(workflow_path in ('path_a','path_b'), 'BUILDING_FACADE_AUTHORIZED_WORKFLOW_PATH_REQUIRED')
        identity, refs, years, full_explicit_scope = _facade_schedule_inputs(service,accepted_model_ref,scientific_input_refs)
        sha = digest(identity);scope = identity['scope'];entry = service.package_source_entry;namespace = entry.namespace
        need(entry is owner.entry, 'BUILDING_WORK_PACKAGE_ORIGINAL_OWNER_ENTRY_REQUIRED')
        intent = {'preparation_id':'building-facade-schedule-binding:'+sha,'scope':deepcopy(scope),'input_sha256':sha}
        state = namespace.known_preparation_state(intent['preparation_id'],scope,sha)
        if state['state'] == 'COMPLETED':
            saved = state['sealed_result'];body = saved['result']
            need(saved['result_sha256'] == digest(body) and body['input_sha256'] == sha
                 and body['scope'] == scope and body['facts']['identity'] == identity,
                 'BUILDING_FACADE_SAVED_BINDING_CHANGED')
            binding = body['facts']['binding'];task_ref = body['facts']['task_ref']
            # Exact current dependencies matched above; historical refs are provenance, not current proof.
            contribution = _facade_contribution(service,task_ref,binding)
            envelope.update(status='available',contributions=[contribution]);return envelope
        need(state['state'] == 'NOT_STARTED', 'BUILDING_FACADE_BINDING_ORIGINAL_OUTCOME_UNSETTLED_DO_NOT_REPLAY')
        need(full_explicit_scope, 'FULL_FACADE_SCHEDULE_NOT_AUTHORIZED_SUBSET_NOT_REPRICED')
        binding = {**deepcopy(identity),'costing_accepted_model_ref':deepcopy(accepted_model_ref),
                   'source_preparation_refs':refs,'replacement_event_coverage':'complete_declared_building_facade_schedule',
                   'originating_workflow_path':workflow_path}
        native_ref = identity['native_capture_ref'];source = {'record_id':native_ref['preparation_id'],'sha256':native_ref['input_sha256']}
        stable = {key:scope[key] for key in ('project_id','assessment_session_id','native_document_unique_id','building_scope_id','scenario_id')}
        task = {'schema_version':TASK,'zero_week_policy':ZERO_WEEK_POLICY,'scope_grain':'building_work_package','scope':deepcopy(scope),
            'preparation_kind':'complete_saved_building_facade_schedules',
            'selected_scaffold_kit_ref':identity['selected_scaffold_kit_ref'],
            'scaffolding_release_ref':identity['scaffolding_release_ref'],'building_quantity_ref':identity['building_quantity_ref'],
            'weeks':identity['weeks'],'workflow_path':workflow_path,'economic_profile':identity['economic_profile'],
            'ECO_attribution_version':identity['ECO_attribution_version'],
            'primary_maintenance_profile':deepcopy(identity['primary_maintenance_profile']),
            'replacement_event_coverage':'complete_declared_building_facade_schedule','facade_schedule_binding':binding,
            'work_package_events':[{'physical_work_package_id':'building-construction:'+digest(stable),
                'kind':'initial_installation','year':'0','originating_schedule_refs':[source]}]}
        for year in sorted(years,key=Decimal):
            task['work_package_events'].append({'physical_work_package_id':'building-facade-scaffold-replacement:'+digest({'scope':scope,'year':year}),
                'kind':'replacement','year':year,'originating_schedule_refs':list({digest(row):row for row in years[year]}.values())})
        if 'replacement_event_policy' in identity:
            task['replacement_event_policy'] = identity['replacement_event_policy']
            for event in identity['replacement_events']:
                task['work_package_events'].append({
                    'physical_work_package_id':'project-scaffold-event:'+digest({'scope':stable,'event_id':event['event_id']}),
                    'project_event_id':event['event_id'],
                    'kind':'replacement','year':str(event['year']),
                    'weeks':event['weeks'],'area_lexeme':event['area_lexeme'],
                    'component_category':event['component_category'],'description':event['description'],
                    'facade_ids':event['facade_ids'],
                    'originating_schedule_refs':[source,{'record_id':identity['project_context_revision_id'],
                        'sha256':identity['project_context_revision_id'].rsplit(':',1)[-1]}]})
        authority = owner._permission('analyze_assessment')
        storage = _work_package_result_storage(owner, authority)
        task_ref = prepare_work_package(service,task)
        with entry.mutex:
            namespace.prepare(intent['preparation_id'],scope,sha,identity)
            job,execute = namespace.claim(intent['preparation_id'],'building-facade-binding:'+sha,scope,sha)
            need(execute,'BUILDING_FACADE_BINDING_ORIGINAL_OUTCOME_UNSETTLED_DO_NOT_REPLAY')
            try:
                save_work_package(service,task_ref)
                contribution = _facade_contribution(service,task_ref,binding)
                facts = {'identity':identity,'binding':binding,'task_ref':task_ref}
                _seal_canonical_result(owner, job, scope, sha, facts, storage_format=storage)
            except BaseException:
                namespace.terminal(job,scope,sha,'FAILED');raise
        envelope.update(status='available',contributions=[contribution])
    except (ValueError,KeyError,TypeError) as error:
        envelope['status']='unknown' if 'UNSETTLED' in str(error) else 'waiting'
        envelope['reason_codes']=['BUILDING_FACADE_WORK_PACKAGE_LOCAL_GAP:'+str(error)]
    return envelope


def _confirmed_facade_intent(packet, confirmation):
    # Preserve the adopted scope; the refreshed Host data supplies the quantities.
    confirmation = {key: value for key,value in confirmation.items()
                    if key not in ('geometry_only_context_unique_ids','context_assessment_scope')}
    return {'assessment_scope': packet['assessment_scope'], 'observation': packet['observation'],
            'scope_confirmation': confirmation}


def confirmed_facade_refresh_pending(service, publication, model, *, saved_native=None):
    """Identify the still-current predecessor of a newly observed facade refresh."""
    refresh = model['source_packet']['observation'].get('confirmed_facade_refresh') or {}
    prior_ref = publication.get('native_capture_ref')
    if (prior_ref and prior_ref == refresh.get('source_native_capture_ref') and refresh.get('status') == 'unavailable'
            and publication.get('facade_inventory_source') == 'document_inventory'):
        return True
    if refresh.get('status') != 'observed' or not prior_ref or prior_ref != refresh.get('source_native_capture_ref'):
        return False
    prior = _preparation(service, prior_ref) if saved_native is None else saved_native
    intent = _confirmed_facade_intent(refresh['packet'], prior['scope_confirmation'])
    return publication.get('original_native_request_id') != 'canonical-building-facade-capture-' + digest(intent)


def _bind_confirmed_facade_packet(packet, model_packet, confirmation):
    intent = _confirmed_facade_intent(packet, confirmation)
    packet['scope_confirmation'] = deepcopy(intent['scope_confirmation'])
    packet['request_id'] = 'canonical-building-facade-capture-' + digest(intent)
    for key in ('source_refs','host_binding','native_expectation_before','native_expectation_after'):
        packet[key] = deepcopy(model_packet[key])
    return packet


def prepare_confirmed_refresh(owner,model_packet):
    """Validate the nested facade observation before the original model head is written."""
    refresh=model_packet['observation'].get('confirmed_facade_refresh')
    if not refresh or refresh.get('status')!='observed':
        return None
    packet=deepcopy(refresh['packet']);observation=packet['observation']
    original=_preparation(owner.service,refresh['source_native_capture_ref'])
    publication=(owner.context_view or {}).get('building_quantity_publication') or {}
    need(original['schema_version']==BIM and original['scope']==packet['assessment_scope'] and
         all(original['scope'][key]==model_packet['assessment_scope'][key] for key in
             ('project_id','assessment_session_id','native_document_unique_id')),
         'CONFIRMED_FACADE_REFRESH_SCOPE_MISMATCH')
    ids=sorted(row['native_identity_refs'][0]['element_unique_id'] for row in observation['facades'])
    need(ids==sorted(original['scope_confirmation']['selected_wall_unique_ids']) and len(ids)==len(set(ids))
         and original['scope_confirmation']['confirmed_complete_facade_wall_selection'] is True,
         'CONFIRMED_FACADE_REFRESH_INVENTORY_CHANGED')
    need(observation['document_before']==observation['document_after']==model_packet['observation']['document_after'],
         'CONFIRMED_FACADE_REFRESH_DOCUMENT_CHANGED')
    intent={key:packet[key] for key in ('assessment_scope','observation','scope_confirmation')}
    need(packet['request_id']=='canonical-building-facade-capture-'+digest(intent) and
         packet['snapshot_identity']=={'semantic_observation_sha256':digest(observation)},
         'CONFIRMED_FACADE_REFRESH_CONTENT_CHANGED')
    need(observation['scope_completeness']==('complete_declared_building_facades' if
         all(row['status']=='available' for row in observation['facades']) else 'incomplete_native_facade_measurement') and
         observation['declared_facade_inventory']==[row['facade_id'] for row in observation['facades']],
         'CONFIRMED_FACADE_REFRESH_MEASUREMENT_COVERAGE_CHANGED')
    method = original['scope_confirmation'].get('facade_measurement_method')
    need(packet['scope_confirmation'].get('facade_measurement_method') == method
         and publication.get('facade_measurement_method') == method, 'CONFIRMED_FACADE_REFRESH_METHOD_CHANGED')
    origin = original['scope_confirmation'].get('facade_inventory_source')
    need(packet['scope_confirmation'].get('facade_inventory_source') == origin
         and publication.get('facade_inventory_source') == origin, 'CONFIRMED_FACADE_REFRESH_INVENTORY_SOURCE_CHANGED')
    measurement = _facade_measurement_method(packet['scope_confirmation'], observation['facades'],
                                             packet['assessment_scope']['native_document_unique_id'])
    _bind_confirmed_facade_packet(packet, model_packet, original['scope_confirmation'])
    need(publication.get('native_capture_ref')==refresh['source_native_capture_ref'] or
         publication.get('original_native_request_id')==packet['request_id'],
         'CONFIRMED_FACADE_SCOPE_CHANGED_DURING_RUN')
    if publication.get('original_native_request_id')==packet['request_id']:
        return None
    return packet, measurement


def refresh_confirmed_from_model(owner, prepared):
    """Publish the previously checked facade observation after model acceptance."""
    if prepared is not None:
        packet, measurement = prepared
        return _persist_native_capture(owner, packet, checked_measurement=measurement)
    return None


def publish_saved_facade_refresh(owner, accepted_model_ref, *, native_capture_ref, quantity_ref, observe_only=False):
    """Continue an accepted capture on the original serial Owner, outside its read window."""
    from sqlite3 import Error as SQLiteError
    from normal_entry_pool_bridge_r1 import protected_admission_replay
    from .model_acceptance import read_model

    result = {'schema_version': 'mas-canonical-model-facade-publication-return/1.0',
              'accepted_model_ref': deepcopy(accepted_model_ref),
              'native_bim_ref': deepcopy(native_capture_ref), 'building_quantity_ref': deepcopy(quantity_ref),
              'capture_replayed': False, 'quantity_recalculated': False, 'ENV_called': False, 'ECO_called': False}
    publication_started = False
    service = owner.service
    try:
        need(type(observe_only) is bool, 'BUILDING_FACADE_PUBLICATION_OBSERVE_ONLY_BOOLEAN_REQUIRED')
        context = getattr(owner, 'project_context_entry', None)
        publish = getattr(service, 'publish_building_quantity', None)
        need(context is not None and callable(publish), 'BUILDING_QUANTITY_ORIGINAL_CONTEXT_PUBLICATION_NOT_BOUND')
        with owner.entry.mutex:
            with protected_admission_replay():
                owner._permission('read_assessment')
                namespace = owner.entry.namespace
                locator = namespace.model_selection_locator(owner._session())
                need(locator is not None and locator['accepted_model_ref'] == accepted_model_ref
                     and namespace.current_model_snapshot_ref(accepted_model_ref['scope']) == accepted_model_ref,
                     'BUILDING_FACADE_CURRENT_ACCEPTED_MODEL_REQUIRED')
                model = read_model(owner, accepted_model_ref)
                source = model['source_packet']
                refresh = source['observation'].get('confirmed_facade_refresh') or {}
                need(refresh.get('status') == 'observed', 'BUILDING_FACADE_ACCEPTED_REFRESH_REQUIRED')
                need(all(type(ref) is dict and set(ref) == {'preparation_id','scope','input_sha256'}
                         for ref in (native_capture_ref,quantity_ref)), 'BUILDING_FACADE_SAVED_REFRESH_REFS_REQUIRED')
                checked = validate_building_quantity_publication(service, quantity_ref, native_capture_ref)
                prior_ref = refresh['source_native_capture_ref']
                prior = _preparation(service, prior_ref)
                native = _preparation(service, native_capture_ref)
                packet = _bind_confirmed_facade_packet(deepcopy(refresh['packet']), source, prior['scope_confirmation'])
                observation = packet['observation']
                need(prior['schema_version'] == BIM and prior['scope'] == native['scope'] == packet['assessment_scope']
                     and native['original_native_command_sha256'] == digest(packet)
                     and native['original_native_request_id'] == packet['request_id']
                     and native['scope_confirmation'] == packet['scope_confirmation']
                     and native['facades'] == observation['facades']
                     and native['declared_facade_inventory'] == observation['declared_facade_inventory']
                     and native['display_objects'] == observation.get('display_objects', []),
                     'BUILDING_FACADE_SAVED_REFRESH_DOES_NOT_MATCH_ACCEPTED_CAPTURE')
                expectation = source['native_expectation_after']
                versions = {row['unique_id']: row['version_guid'] for row in expectation['objects']}
                inventory = checked['native_facade_inventory']
                need(checked['status'] == 'available' and inventory
                     and all(checked['scope'].get(key) == model['scope'][key]
                             for key in ('project_id','assessment_session_id','native_document_unique_id'))
                     and expectation['document_unique_id'] == model['scope']['native_document_unique_id']
                     and all(versions.get(row['unique_id']) == row['version_guid'] for row in inventory)
                     and level_quantity_matches_model(checked, model),
                     'BUILDING_FACADE_FULL_NATIVE_INVENTORY_FRESHNESS_NOT_BOUND_OR_CHANGED')
                current = context.building_quantity_publication()
                need(current == checked or (current is not None and current.get('native_capture_ref') == prior_ref),
                     'BUILDING_FACADE_CURRENT_PUBLICATION_PREDECESSOR_CHANGED')
            if current == checked:
                return {**result, 'status': 'ALREADY_PUBLISHED', 'context_publication': current}
            if observe_only:
                return {**result, 'status': 'NOT_PUBLISHED', 'reason': 'BUILDING_FACADE_SAVED_REFRESH_PUBLICATION_NOT_FOUND'}
            publication_started = True
            saved = publish(quantity_ref, native_capture_ref)
            need(saved == checked == context.building_quantity_publication(),
                 'PROJECT_BUILDING_QUANTITY_ORIGINAL_READBACK_CHANGED')
            return {**result, 'status': 'PUBLISHED', 'context_publication': saved}
    except (ValueError, KeyError, TypeError, OSError, RuntimeError, SQLiteError) as error:
        return {**result, 'status': 'PUBLICATION_UNKNOWN' if publication_started else 'NOT_PUBLISHED',
                'reason': str(error)}
