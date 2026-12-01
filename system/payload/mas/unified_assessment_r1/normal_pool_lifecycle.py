"""Freeze project-linked service inputs at the ordinary capture/scenario boundary.

No pool scan or runtime ZIP reader: receipts were restored by the original intake
Owner. Analyze consumes this immutable task through its existing domain operation.
"""
from copy import deepcopy
from .canonical_env_evaluator import canonical, digest
from .canonical_preparation import need
from .canonical_pool_services import INTERNAL_SCOPE, UPLOADED_SCOPE, resolve_internal_services, prepare_resolved_service_events, correspondence_covered_roles
from .canonical_lcc_family import shared_replacement_events, _token
from .canonical_lcc_contracts import OWNER_CONTEXT, SCHEDULE, CATEGORIES, SUBJECT
from .numeric_comparison import quantities_agree, quantity_records_agree


PREPARATION_VERSION = 'mas-normal-pool-lifecycle-preparation/1.7'
DESIGN_MASS_PREPARATION_VERSION = 'mas-normal-pool-lifecycle-preparation/1.8'
AREAL_DOSE_PREPARATION_VERSION = 'mas-normal-pool-lifecycle-preparation/1.9'
SERVICE_ROW_BINDING_VERSION = 'mas-service-covered-row-binding/1.9'
NATIVE_SLOT_ATTRIBUTION_GAP = 'LCC_COMPONENT_EXACT_NATIVE_SLOT_ATTRIBUTION_REQUIRED'
BINDING_PREFLIGHT_VERSION = 'mas-lcc-native-binding-preflight/1.2'
CORRELATED_SELECTION_VERSION = 'mas-correlated-service-selection/1.1'


def native_binding_gaps(prepared):
    """Require the complete component binding before reading removal services."""
    gaps = []
    for slot in prepared['slots']:
        binding = slot.get('binding')
        identity = binding.get('library_identity') if type(binding) is dict else None
        if (type(identity) is not dict or not identity
                or type(binding.get('imported_record_ref')) is not dict):
            gaps.append('LCC_NATIVE_SLOT_MATERIAL_BINDING_REQUIRED:' + slot['slot_id'])
    return gaps


def lifecycle_preparation_version(context):
    ref = (context or {}).get('source_preparation_choices_ref')
    if ref is not None:
        from .project_source_choices import FROZEN_CHOICES
        version = ref.get('lifecycle_preparation_version')
        need(ref.get('schema_version') == FROZEN_CHOICES and
             version in (PREPARATION_VERSION, DESIGN_MASS_PREPARATION_VERSION, AREAL_DOSE_PREPARATION_VERSION),
             'PROJECT_SOURCE_FROZEN_CONTEXT_LIFECYCLE_VERSION_CHANGED')
        return version
    choices = ((context or {}).get('context') or {}).get('source_preparation_choices', [])
    if any(row.get('kind')=='project_areal_dry_product_dose_estimate' for row in choices):
        return AREAL_DOSE_PREPARATION_VERSION
    return (DESIGN_MASS_PREPARATION_VERSION if any(row.get('kind') == 'design_dry_product_mass' for row in choices)
            else PREPARATION_VERSION)


def _removal_release(view):
    return ((view or {}).get('project_service_releases') or {}).get('removal_disposal')


def requires_lifecycle_preparation_successor(owner, prepared):
    """Explicit Analyze only: retain immutable old tasks, prepare a successor."""
    from .canonical_lcc_contracts import CONDITION_EVIDENCE
    events = ((prepared.get('lifecycle_cost_input') or {}).get('operands') or {}).get('event_set', {}).get('events', [])
    for event in events:
        for binding in (event.get('owner_binding') or {}).get('condition_bindings', {}).values():
            if any(set(value) - set(CONDITION_EVIDENCE['properties'])
                   for value in binding.get('conditions', {}).values()):
                # Old frozen inputs retain their bytes. Explicit analysis prepares
                # new evidence through the current adapter; reads never repair it.
                return True
    from .canonical_preparation import ECO_ATTRIBUTION_VERSION
    stale_gaps = {"LCC_NORMAL_POOL_TASK_LOCAL_GAP:'library_identity'",
                  "LCC_NORMAL_POOL_TASK_LOCAL_GAP:'material_binding'",
                  'LCC_NORMAL_POOL_TASK_LOCAL_GAP:' + NATIVE_SLOT_ATTRIBUTION_GAP}
    if (prepared.get('lifecycle_binding_preflight_version') != BINDING_PREFLIGHT_VERSION
            and stale_gaps.intersection(prepared.get('lifecycle_cost_preparation_gaps') or [])):
        return True
    if prepared.get("ECO_attribution_version") != ECO_ATTRIBUTION_VERSION:
        return True
    scope = prepared['scope']
    extent = ((prepared.get('project_context') or {}).get('context') or {}).get('lifecycle_event_scope') or {}
    if (prepared.get('lifecycle_service_row_binding_version') != SERVICE_ROW_BINDING_VERSION
            and (any(row['instance_id'] == scope['component_instance_id'] for row in extent.get('uploaded_removal_choices', []))
                 or (scope.get('component_category') == 'window' and any(
                     (row.get('project_review') or {}).get('application_scope') == 'matching_native_glazing_installation'
                     for row in extent.get('uploaded_removal_choices', [])))
                 or (scope.get('component_category') == 'external_wall'
                     and any(row['instance_id'] == scope['component_instance_id'] for row in extent.get('component_bindings', []))))):
        return True
    if (not prepared.get('lifecycle_cost_input')
            and prepared.get('lifecycle_service_row_binding_version') != SERVICE_ROW_BINDING_VERSION
            and 'LCC_NORMAL_POOL_TASK_LOCAL_GAP:LCC_CORRESPONDENCE_FULL_IDENTITY_OR_CONTENT_MISMATCH'
                in (prepared.get('lifecycle_cost_preparation_gaps') or [])):
        return True
    from .canonical_pool_lcc import POOL_TASK_BINDING_VERSION
    if (not prepared.get('lifecycle_cost_input')
            and prepared.get('lifecycle_pool_task_binding_version') != POOL_TASK_BINDING_VERSION
            and 'LCC_NORMAL_POOL_TASK_LOCAL_GAP:LCC_POOL_TASK_EXACT_PRICE_AND_USE_RECORDS_REQUIRED'
                in (prepared.get('lifecycle_cost_preparation_gaps') or [])):
        return True
    version = prepared.get('lifecycle_preparation_version')
    if (version != lifecycle_preparation_version(prepared.get('project_context'))
            and (version != PREPARATION_VERSION or 'LCC_NORMAL_POOL_TASK_LOCAL_GAP:' + NATIVE_SLOT_ATTRIBUTION_GAP
                 in (prepared.get('lifecycle_cost_preparation_gaps') or []))):
        return True
    def choices(context):
        extent = ((context or {}).get('context') or {}).get('lifecycle_event_scope') or {}
        instance = prepared['scope']['component_instance_id']
        # Type-level method reuse: any saved removal choice may apply to this instance.
        return [[row for row in extent.get('correlated_service_scopes', []) if row['instance_id'] == instance],
                extent.get('uploaded_removal_choices', [])]
    if choices(prepared.get('project_context')) != choices(getattr(owner,'context_view',None)):
        return True
    if (prepared.get('correlated_service_selection_version') != CORRELATED_SELECTION_VERSION
            and any(gap.startswith('LCC_CORRELATED_EXPLICIT_PROJECT_SERVICE_SELECTION_REQUIRED:')
                for gap in prepared.get('lifecycle_cost_preparation_gaps', []))):
        from .correlated_service_scope import saved_choice
        services = ((prepared.get('lifecycle_cost_input') or {}).get('operands') or {}).get('resolved_services', {})
        if any(saved_choice(prepared, slot, service, kind) is not None
                for service in services.values() if service.get('companion_rule', {}).get('target_branches')
                for slot in prepared['slots'] for kind in service['companion_rule']['allowed_event_kinds']):
            return True
    return _removal_release(prepared.get('project_context')) != _removal_release(getattr(owner,'context_view',None))


def project_service_sources(owner, *, context_view=None):
    """Only the exact removal/disposal release adopted for this project."""
    view = owner.context_view if context_view is None else context_view
    release = _removal_release(view)
    if release is None:
        return [], {}, []
    provider = owner._provider()
    selected = provider.selected_service_records(release, package_kind='removal_disposal', include_gaps=True)
    loaded = {digest(row['record_ref']): row for row in selected['records']}
    gaps = deepcopy(selected['gaps'])
    prices_by_identity = {}
    for row in loaded.values():
        if row['record_ref']['source_schema_version'] == 'mas-lcc-service-price-fact/1.0':
            price = row['data']
            prices_by_identity.setdefault((price['service_id'],price['service_version']),[]).append(row)
    result = []
    for row in loaded.values():
        ref, data = row['record_ref'], row['data']
        if ref['source_schema_version'] == 'mas-lcc-service-use/1.1':
            prices = prices_by_identity.get((data['service_id'], data['service_version']), [])
            if len(prices) != 1:
                gaps.append({'record_ref':deepcopy(ref), 'reason':'LCC_PROJECT_EXACT_SERVICE_PRICE_NOT_UNIQUE'})
                continue
            token = _token('pool-service', {'price': prices[0]['record_ref'], 'use': ref})
            operands = [(token, 'price_fact', prices[0], INTERNAL_SCOPE, {}), (token, 'service_use', row, INTERNAL_SCOPE, {})]
        elif ref['source_schema_version'] == 'mas-removal-disposal-service/1.0':
            operands = []
            for use in data['uses']:
                identity = [use['use_id'], use['use_version']]
                token = _token('uploaded-service', {'record_ref': ref, 'use': identity})
                operands += [(token, role, row, UPLOADED_SCOPE, {'use_identity': identity}) for role in ('price_fact','service_use')]
        else:
            continue
        for token, role, source, scope, extra in operands:
            result.append({'service_token': token, 'operand_role': role, 'internal_service_scope': scope,
                **{key: deepcopy(source[key]) for key in ('record_ref', 'validation_ref', 'validation_rule')},
                'release_ref': deepcopy(release), **extra})
    return result, loaded, gaps


def _matches_native_service_quantity(slot, observed):
    quantity = slot['native_quantity']
    if quantity == observed:
        return True
    # ENV may add a reference-flow mass. The native service inventory below
    # reads only observed area and volume; mass-billed Uses need their own proof.
    basis = (slot.get('ENV_input') or {}).get('quantity_basis') or {}
    return (basis.get('source_quantity_evidence_id') == 'native-quantity-sha256:' + digest(quantity)
        and {key: value for key, value in quantity.items() if key != 'mass'}
        == {key: value for key, value in observed.items() if key != 'mass'})


def _restore_wall_measurements(task, prepared, observation):
    from eco_functional_quantities import _validate_native_quantity
    rows = observation.get('nonpaint_material_quantities', {}).get('items', [])
    for slot in prepared['slots']:
        quantity = slot['native_quantity']
        index = slot['binding']['native_layer_index']
        matches = [row for row in rows if row.get('paint') is False and row.get('grain') == 'wall_material_aggregate'
                   and row.get('material') == slot['binding']['material'] == quantity.get('material')
                   and row.get('native_layer_indices') == quantity.get('native_layer_indices') == [index]]
        if len(matches) != 1:
            continue
        row = matches[0]
        for key, unit, origin in [('area', 'm2', 'Element.GetMaterialArea(actual non-paint materialId,false)'),
                                  ('volume', 'm3', 'Element.GetMaterialVolume(actual materialId)')]:
            basic = quantity.get(key) or {}
            full = row.get(key) or {}
            if (basic.get('status') != 'available' or basic.get('unit') != unit
                    or basic.get('native_unit') != {'m2': 'ft2', 'm3': 'ft3'}[unit]
                    or full.get('status') != 'available' or full.get('api_origin') != origin):
                continue
            try:
                _validate_native_quantity(full, unit)
                if (not quantities_agree(basic['value_lexeme'],full['si']['lexeme'])
                        or not quantities_agree(basic['native_value_lexeme'],full['native_lexeme'])):
                    continue
            except (KeyError, TypeError, ValueError, OverflowError):
                continue
            if key == 'area':
                task['native_area_observations'][slot['slot_id']] = deepcopy(full)
            else:
                task['native_volume_observations'][slot['slot_id']] = {
                    **{field: deepcopy(row[field]) for field in ('material', 'grain', 'native_layer_indices', 'volume')},
                    'bound_layer_index': index}


def _source_material_class(physical):
    if 'qualified_facts' in physical:
        from .qualified_facts import validate_material_facts
        value = validate_material_facts(physical['qualified_facts'])['values'].get('material_class_id')
        return value['value'] if value and value['unit'] is None else None
    declared = physical.get('Source_material_class_id') or physical.get('Source_product')
    if declared:
        return declared
    technical = physical.get('Source_technical')
    if isinstance(technical, dict) and technical.get('material') == 'EPS' and technical.get('application_type') == 'WAP':
        return 'expanded_polystyrene'
    return None


def glazing_installation_key(obj):
    obs = obj.get('native_observation') or {}
    glazing = obs.get('window_glazing_scope') or {}
    membership = obj.get('native_glazing_membership') or {}
    identity = obj.get('identity_binding') or {}
    native_type = obs.get('native_type') or {}
    if (obj.get('component_id') != 'window' or glazing.get('status') != 'available'
            or membership.get('membership_source') != 'CurtainGrid.GetPanelIds'
            or membership != (glazing.get('declaration_ref') or {}).get('native_curtain_panel_scope')
            or (membership.get('panel') or {}).get('unique_id') != obj.get('instance_id')
            or identity.get('element_unique_id') != obj.get('instance_id')):
        return None
    material = glazing.get('material') or {}
    parameters = glazing.get('parameters') or {}
    key = (identity.get('document_id'), native_type.get('unique_id'), native_type.get('version_guid'),
           membership.get('original_native_category_id'), material.get('unique_id'),
           material.get('version_guid'), *((parameters.get(name) or {}).get('value')
           for name in ('assembly_kind', 'build_up_mm', 'permanent_id', 'record_version')))
    return key if all(key) else None


def glazing_build_up_key(key):
    """Chain copy: the installation fact follows the glazing build-up, not the size class.

    Panels of one document and native category with the same declared assembly kind and
    build-up (e.g. 4/16/4) share an installation review; type and material identity, which
    only encode the SIRADOS area class, are not part of this key.
    """
    if not key:
        return None
    document, _, _, category, _, _, assembly, build_up, permanent_id, record_version = key
    return (document, category, assembly, build_up), {'permanent_id': permanent_id, 'record_version': record_version}


def _method_observations(owner, ref, wanted):
    from mas_installed_product.backend.reviewed_material_store import AcceptedModelSnapshotRetired
    from .model_acceptance import read_model, MODEL, native_component_slot_id
    from .component_native_inputs import _assessment_native_inputs
    batch = getattr(owner, '_model_analysis_batch', None)
    cache = (batch.setdefault('removal_method_observations', {}).setdefault(ref['input_sha256'], {})
             if batch is not None else {})
    missing = wanted - cache.keys()
    if not missing:
        return {uid:cache[uid] for uid in wanted if cache[uid] is not None}
    try:
        model = batch['model'] if batch and batch.get('ref') == ref else read_model(owner, ref)
    except AcceptedModelSnapshotRetired:
        from material_pipeline_integration_r1.sqlite_business_handoff import settled_capture_observation
        store = owner.entry.namespace.owner
        with store._mutex:
            observation = settled_capture_observation(store._db, ref)
        if observation is None:
            return {}
        model = {'schema_version':MODEL, 'scope':ref['scope'], 'objects':observation['objects']}
    results = dict.fromkeys(missing)
    for index, obj in enumerate(model['objects']):
        uid = obj['instance_id']
        if uid not in missing:
            continue
        category = obj['component_id']
        native = _assessment_native_inputs(model, obj, owner.catalogue, verified_model_ref=ref, object_index=index)
        obs = obj.get('optimization_native_observation') or obj.get('native_observation') or {}
        layers = (obs.get('compound_structure') or {}).get('layers') or []
        def layer_key(layer):
            return (layer.get('canonical_slot_id'), layer.get('native_function'), (layer.get('material') or {}).get('unique_id'))
        result = {'category':category, 'type':(obs.get('native_type') or {}).get('unique_id'),
                  'glazing':glazing_installation_key(obj), 'slots':{}}
        for slot in native['slots']:
            token = slot['canonical_slot_id']
            mat = slot['material']
            physical = slot['material_record_ref']
            i = slot['native_layer_index']
            neighbours = ()
            function = None
            if type(i) is int and 0 <= i < len(layers):
                function = layers[i].get('native_function')
                neighbours = tuple(layer_key(layers[j]) if 0 <= j < len(layers) else None for j in (i-1, i+1))
            result['slots'][token] = {
                'batch_origin':native_component_slot_id(ref, uid, category, slot, token),
                'key':(physical, mat.get('unique_id'), mat.get('version_guid'), function),
                'neighbours':neighbours}
        results[uid] = result
    cache.update(results)
    return {uid:cache[uid] for uid in wanted if cache[uid] is not None}


def _recaptured_method_sources(owner, prepared, extent):
    old = extent.get('accepted_model_ref')
    current = prepared.get('accepted_model_ref')
    choices = extent.get('uploaded_removal_choices', [])
    if not choices or not old or not current or old == current:
        return None
    if ({k:v for k,v in old['scope'].items() if k != 'snapshot_id'} !=
            {k:v for k,v in current['scope'].items() if k != 'snapshot_id'}):
        return None
    wanted = {r['instance_id'] for r in choices}
    uid = prepared['scope']['component_instance_id']
    if uid not in wanted and prepared['scope']['component_category'] != 'window':
        return None
    previous = _method_observations(owner, old, wanted)
    actual = _method_observations(owner, current, wanted | {uid}).get(uid)
    return (previous, actual) if actual else None


def _current_method_choices(prepared, task, extent, sources):
    """Reuse an adopted method, rebuild each exit and bill from current quantities."""
    from .canonical_lcc_preparation import native_quantity_candidate, removal_event_scope
    previous, actual = sources
    uid = prepared['scope']['component_instance_id']
    original = previous.get(uid)
    if (not original or original['category'] != actual['category'] or not original['type']
            or original['type'] != actual['type'] or (actual['category'] == 'window' and
            (not actual['glazing'] or actual['glazing'] != original['glazing']))):
        return []
    revision = prepared['project_context']['revision_id']
    checksum = revision.removeprefix('project-context:sha256:')
    need(revision != checksum and len(checksum) == 64, 'LCC_PROJECT_EVENT_SCOPE_SAVED_REVISION_REQUIRED')
    bound = []
    for row in extent['uploaded_removal_choices']:
        tokens = row['slot_ids']
        old = row['scope_binding']
        if row['instance_id'] != uid or old['scenario_ref'] != task['scenario_ref']:
            _rebind_trace(uid, 'cmc_scenario_or_instance', row_instance=row['instance_id'], scenario_match=old['scenario_ref'] == task['scenario_ref'], task_scenario=task.get('scenario_ref'))
            continue
        year, kind = row['event_year'], row['event_kind']
        if kind == 'terminal':
            batches = task['terminal_batches']
        else:
            matches = [wp['outgoing_batch_ids'] for wp in task['workpacks'] if wp['event']['year'] == year
                       and set(tokens) <= set(wp['objects'])]
            if len(matches) != 1:
                _rebind_trace(uid, 'replacement_workpack_not_unique', tokens=tokens, year=year, matches=len(matches))
                continue
            batches = matches[0]
        for token in tokens:
            src, dst = original['slots'].get(token), actual['slots'].get(token)
            if not src or not dst or not src['key'][1] or src['key'] != dst['key']:
                _rebind_trace(uid, 'cmc_key', token=token)
                break
            facts = [((v.get('project_facts') or {}).get('members') or {}).get(token,{})
                     for v in (row, row.get('project_review') or {})]
            if any('actual_substrate_kind' in f for f in facts) and src['neighbours'] != dst['neighbours']:
                break
            old_batch = old['outgoing_batch_ids'][token]
            if not old_batch.startswith(src['batch_origin'] + ':'):
                _rebind_trace(uid, 'cmc_origin', token=token, old_batch=old_batch, origin=src['batch_origin'])
                break
            if batches.get(token) != dst['batch_origin'] + old_batch[len(src['batch_origin']):]:
                _rebind_trace(uid, 'cmc_batch', token=token, task_batch=batches.get(token), wanted=old_batch, kind=kind)
                break
        else:
            unit = old['native_billing_quantity']['unit']
            method = row['conditions'].get('group_measurement',{}).get('value')
            if len(tokens) == 1 or (unit == 'm3' and method == 'sum_native_layer_volumes'):
                quantity = native_quantity_candidate(task, tokens, unit)
            elif unit == 'm2' and method == 'one_measured_wall_face':
                area = (prepared['capture'].get('assessment_native_inputs') or {}).get('reference_area') or {}
                quantity = ({'value':area['lexeme'],'unit':unit} if area.get('status') == 'available'
                            and area.get('unit') == unit and (area.get('native_source') or {}).get('source_parameter')
                            == 'HOST_AREA_COMPUTED' else None)
            elif unit == 'm2' and method is None:
                from .lifecycle_event_scope import AREA, EXT, INS
                primary = task['quantities'].get(EXT, {}).get(unit)
                quantity = (primary if extent.get('WDVS_billing_area') == AREA and set(tokens) == {EXT, INS}
                            and primary and quantity_records_agree(primary, task['quantities'][INS].get(unit)) else None)
            else:
                quantity = None
            if quantity is None:
                _rebind_trace(uid, 'cmc_quantity', unit=unit, method=method, tokens=tokens)
                continue
            event = 'lcc-frozen-project-event:' + digest({'freeze':task['freeze_ref'],'kind':kind,'year':year})
            scope = removal_event_scope(task,tokens,event_id=event,exiting=batches)
            bound.append({**deepcopy(row), 'scope_binding':{**scope,'snapshot_id':prepared['accepted_model_ref']['scope']['snapshot_id'],
                          'native_billing_quantity':quantity},'declaration_ref':{'record_id':revision,'sha256':checksum}})
    return bound


def _foreign_choice(row, prepared):
    """A saved choice whose scope names another project/session (a replayed context)."""
    bound = row.get('scope_binding') or {}
    return any(bound.get(key) != prepared['scope'].get(key) for key in ('project_id', 'assessment_session_id'))


def _slot_batch_suffix(batch):
    """':initial' or ':year:30' of a native component-slot batch id, independent of the model ref."""
    prefix = 'revit-component-slot-sha256:'
    if type(batch) is not str or not batch.startswith(prefix) or len(batch) <= len(prefix) + 64:
        return None
    return batch[len(prefix) + 64:]


def _rebind_trace(uid, stage, **detail):
    """Test diagnostics only: active while C:\\BIM-MAS\\_logs\\rebind.debug exists (BIM-MAS copy)."""
    import os
    if not os.path.exists('C:\\BIM-MAS\\_logs\\rebind.debug'):
        return
    try:
        import ctypes, json
        from ctypes import wintypes
        kernel = ctypes.WinDLL('kernel32', use_last_error=True)
        kernel.CreateFileW.restype = wintypes.HANDLE
        path = 'C:\\BIM-MAS\\_logs\\rebind_trace_%d.jsonl' % os.getpid()
        handle = kernel.CreateFileW(path, 0x00000004, 7, None, 4, 0x80, None)  # FILE_APPEND_DATA, OPEN_ALWAYS
        if handle in (None, wintypes.HANDLE(-1).value):
            return
        raw = (json.dumps({'uid': uid, 'stage': stage, **detail}, default=str) + '\n').encode('utf-8')
        written = wintypes.DWORD(0)
        kernel.WriteFile(handle, raw, len(raw), ctypes.byref(written), None)
        kernel.CloseHandle(handle)
    except Exception:
        pass


def _type_method_choices(owner, prepared, task, extent):
    """Reuse a saved removal method across instances of one Revit type (chain copy).

    A saved choice made on template instance T is rebound to this instance U when both
    belong to the same accepted model, component category and native type, and every
    covered slot has the same material record, native material, layer function and
    neighbours. The scope binding (workzone, outgoing batches, billing quantity) is
    rebuilt from U's own frozen task, so each wall is measured, exits and is deduplicated
    on its own; nothing of T's quantity is reused.
    """
    choices = extent.get('uploaded_removal_choices', [])
    ref = prepared.get('accepted_model_ref')
    uid = prepared['scope']['component_instance_id']
    if not choices or not ref or extent.get('accepted_model_ref') != ref:
        _rebind_trace(uid, 'no_choices_or_ref', choices=len(choices), ref_match=extent.get('accepted_model_ref') == ref)
        return []
    # The instance's own saved row is rebuilt the same way, so a re-captured or re-imported
    # model keeps its method while exits, batches and quantities come from the current capture.
    templates = [row for row in choices if row['event_kind'] in ('terminal', 'replacement')
                 and (row.get('project_review') or {}).get('application_scope') != 'matching_native_glazing_installation']
    if not templates:
        return []
    wanted = {row['instance_id'] for row in templates} | {uid}
    observations = _method_observations(owner, ref, wanted)
    actual = observations.get(uid)
    if not actual or not actual['type'] or actual['category'] == 'window':
        _rebind_trace(uid, 'no_actual_or_window', has_actual=bool(actual))
        return []
    by_identity = {}
    for row in templates:
        original = observations.get(row['instance_id'])
        if (not original or original['category'] != actual['category'] or original['type'] != actual['type']):
            continue
        tokens = row['slot_ids']
        if any(not original['slots'].get(t) or not actual['slots'].get(t) or not original['slots'][t]['key'][1]
               or original['slots'][t]['key'] != actual['slots'][t]['key']
               or original['slots'][t]['neighbours'] != actual['slots'][t]['neighbours'] for t in tokens):
            _rebind_trace(uid, 'slot_key_mismatch', template=row['instance_id'], tokens=tokens,
                          keys=[(t, (original['slots'].get(t) or {}).get('key'), (actual['slots'].get(t) or {}).get('key')) for t in tokens])
            continue
        identity = (tuple(tokens), row['event_kind'], row['event_year'], digest(row['service_use_ref']), digest(row['use_identity']))
        by_identity.setdefault(identity, []).append(row)
    if not by_identity:
        return []
    # Several confirmed templates for one identity must agree on method, facts and review.
    rebased = []
    for rows in by_identity.values():
        bodies = {digest({k: row.get(k) for k in ('conditions', 'project_facts', 'project_review')}) for row in rows}
        if len(bodies) != 1:
            continue
        template = deepcopy(sorted(rows, key=lambda r: r['instance_id'])[0])
        old = template['scope_binding']
        template['instance_id'] = uid
        # The same event cohort (':initial', ':year:30') on this instance's own slot batches.
        batches = {}
        for token in template['slot_ids']:
            suffix = _slot_batch_suffix(old['outgoing_batch_ids'].get(token))
            if suffix is None:
                batches = None
                break
            batches[token] = actual['slots'][token]['batch_origin'] + suffix
        if batches is None:
            continue
        scenario = old['scenario_ref'] if not _foreign_choice(template, prepared) else deepcopy(task['scenario_ref'])
        template['scope_binding'] = dict(old, component_instance_id=uid, outgoing_batch_ids=batches,
                                         snapshot_id=ref['scope']['snapshot_id'], scenario_ref=scenario,
                                         project_id=prepared['scope']['project_id'],
                                         assessment_session_id=prepared['scope']['assessment_session_id'])
        rebased.append(template)
    if not rebased:
        _rebind_trace(uid, 'no_rebased', identities=len(by_identity))
        return []
    shadow = dict(extent, uploaded_removal_choices=rebased, accepted_model_ref=deepcopy(ref))
    previous = {uid: actual}
    bound = _current_method_choices(prepared, task, shadow, (previous, actual))
    _rebind_trace(uid, 'bound', rebased=len(rebased), bound=len(bound),
                  scenario_match=[row['scope_binding']['scenario_ref'] == task.get('scenario_ref') for row in rebased],
                  batches=[(row['scope_binding']['outgoing_batch_ids'], task.get('terminal_batches')) for row in rebased][:2])
    return bound


def glazing_installation_reviews(owner, prepared, recaptured=None):
    project = prepared['project_context']
    extent = (project.get('context') or {}).get('lifecycle_event_scope') or {}
    ref = prepared.get('accepted_model_ref')
    if not ref or (extent.get('accepted_model_ref') != ref and recaptured is None) or prepared['scope']['component_category'] != 'window':
        return []
    templates = [row for row in extent.get('uploaded_removal_choices', [])
                 if (row.get('project_review') or {}).get('application_scope') == 'matching_native_glazing_installation']
    # A reviewed glazing method applies only to panes whose Revit MAS_Glazing_Operation agrees with
    # the reviewed glazing system (fixed -> fixed_thermal_glazing, operable -> operable_sash).
    operations = [((row.get('native_quantity') or {}).get('declaration_ref') or {}).get('operation') for row in prepared['slots']]
    operation = next((item for item in operations if isinstance(item, dict) and item.get('value') in ('fixed', 'operable')), None)
    if operation is not None:
        system = {'fixed': 'fixed_thermal_glazing', 'operable': 'operable_sash'}[operation['value']]
        reviewed = lambda row: (((row.get('project_review') or {}).get('project_facts') or {}).get('members') or {}).get(
            'window_glazing', {}).get('actual_glazing_system', {}).get('value')
        templates = [row for row in templates if reviewed(row) in (None, system)]
    if not templates:
        return []
    from .model_acceptance import read_model
    batch = getattr(owner, '_model_analysis_batch', None)
    uid = prepared['scope']['component_instance_id']
    if recaptured is None:
        model = batch['model'] if batch and batch.get('ref') == ref else read_model(owner, ref)
        wanted = {uid, *(row['instance_id'] for row in templates)}
        keys = {obj['instance_id']: glazing_installation_key(obj) for obj in model['objects'] if obj['instance_id'] in wanted}
        target = keys.get(uid)
    else:
        keys = {identity:item['glazing'] for identity,item in recaptured[0].items()}
        target = recaptured[1]['glazing']
    if not target:
        return []
    revision = project['revision_id']
    checksum = revision.removeprefix('project-context:sha256:')
    need(revision != checksum and len(checksum) == 64, 'LCC_PROJECT_EVENT_SCOPE_SAVED_REVISION_REQUIRED')
    # The reviewed panel itself also takes its finding through this route, so its exits and
    # quantities always come from the current capture.
    exact = [dict(row, declaration_ref={'record_id':revision, 'sha256':checksum}) for row in templates
             if keys.get(row['instance_id']) == target]
    if exact:
        return exact
    # Chain copy: inherit the reviewed installation fact across panels with the same build-up.
    wanted_key, own_material = glazing_build_up_key(target) or (None, None)
    if wanted_key is None:
        return []
    inherited = []
    for row in templates:
        other = glazing_build_up_key(keys.get(row['instance_id']))
        if (row['instance_id'] == uid and not _foreign_choice(row, prepared)) or other is None or other[0] != wanted_key:
            continue
        review = deepcopy(row['project_review'])
        review['materials'] = {slot: dict(own_material) for slot in review['materials']}
        review['observation'] = (review['observation'] + ' Early-estimate inheritance: same native glazing build-up '
                                 + str(wanted_key[3]) + ' as reviewed panel ' + row['instance_id'] + '.')
        inherited.append(dict(row, project_review=review, declaration_ref={'record_id':revision, 'sha256':checksum}))
    return inherited


def frozen_task(owner, prepared, summary):
    """Only original frozen single-layer measurements and the shared schedule."""
    dep = {'scope': prepared['scope'], 'quantities': [row['native_quantity'] for row in prepared['slots']]}
    frozen = {'record_id': 'canonical-lcc-native:' + digest(dep), 'bytes': len(canonical(dep)), 'sha256': digest(dep)}
    objects, quantities, schedule, terminal, gaps = {}, {}, [], {}, []
    provider = owner._provider()
    extent = ((prepared.get('project_context') or {}).get('context') or {}).get('lifecycle_event_scope') or {}
    for slot in prepared['slots']:
        binding = slot['binding']; identity = binding['library_identity']; token = slot['slot_id']
        release = binding.get('release_binding', {})
        version = release['physical_specification_key'] if release.get('schema_version') == 'mas-canonical-native-record-binding/1.1' else identity['option_version']
        native = slot['native_quantity']
        need(type(native) is dict, 'LCC_NATIVE_QUANTITY_UNAVAILABLE:' + token)
        assessment_native = prepared['capture'].get('assessment_native_inputs')
        if assessment_native is not None:
            from .component_preparation import native_quantity
            from .component_assessment import binding_gaps
            observed = native_quantity(assessment_native, binding)
            need(_matches_native_service_quantity(slot, observed)
                and token not in binding_gaps(assessment_native, [token]),
                NATIVE_SLOT_ATTRIBUTION_GAP)
            native = observed
        else:
            need(native.get('grain') == 'wall_material_aggregate' and native.get('native_layer_indices') == [binding['native_layer_index']],
                'LCC_NATIVE_AGGREGATE_NEEDS_ONE_EXACT_BOUND_LAYER')
        loaded = provider.get_record(binding['imported_record_ref'])
        validation = slot['source_field_views'][0]['validation_ref']
        need(loaded['validation_ref'] == validation, 'LCC_CURRENT_MATERIAL_VALIDATION_CHANGED')
        if token=='external_wall_exterior_finish' or slot.get('replacement_installation_selection') is not None:
            from .canonical_initial_service import source_stage_snapshot
            stage = source_stage_snapshot(loaded['data'],binding)
        else:stage = None
        subject = {'object_id': binding['current_slot_instance_id'], 'grain': 'material_layer',
            'permanent_id': identity['permanent_object_id'], 'object_version': version,
            'canonical_slot_id': token, 'thickness_m': slot['dimension_comparison']['actual_native_width']['lexeme'],
            'location_id': prepared['scope']['component_category'],
            'system_token': prepared['scope']['component_instance_id']}
        profile = loaded['data'].get('profile')
        if (type(profile) is dict and profile.get('source_profile_id') == binding['source_profile_id']
                and type(profile.get('physical')) is dict):
            physical = profile['physical']
            material_class = _source_material_class(physical)
            if type(material_class) is str and material_class.strip():
                subject['material_class_id'] = material_class
        objects[token] = {'subject': subject, 'project_source_stage':stage, 'native_layer_index': binding['native_layer_index'], 'material_binding': {'record_ref': deepcopy(binding['imported_record_ref']),
            'validation_ref': deepcopy(validation), 'library_identity': {key: identity[key] for key in
                ('authority_namespace_id', 'permanent_object_id', 'database_version')}, 'data_sha256': digest(loaded['data'])}}
        if type(profile) is dict and 'qualified_facts' in profile.get('physical', {}):
            from .qualified_facts import validate_material_facts
            objects[token]['qualified_material_facts'] = deepcopy(validate_material_facts(profile['physical']['qualified_facts']))
        if token in ('floor_upper_finish','window_glazing') and extent.get('correlated_service_scopes') and 'material_identity' in loaded['data']:
            from .correlated_service_scope import target_binding
            objects[token]['correlated_material_target'] = target_binding(binding['imported_record_ref'], loaded['data'],
                profile_id=binding['source_profile_id'], own_use_id=binding['qualified_Use_ref']['use_id'], slot=token)
        quantities[token] = {}
        for unit, kind in (('m2', 'area'), ('m3', 'volume')):
            raw = native.get(kind) or {}; value = raw.get('si', raw)
            lexeme = value.get('lexeme', value.get('value_lexeme'))
            if raw.get('status') in ('available', 'observed_zero_not_scientifically_usable') and value.get('unit') == unit and lexeme is not None:
                quantities[token][unit] = {'value': lexeme, 'unit': unit}
        current = slot['ENV_input']['replacement_schedule']
        if current.get('status') != 'complete':
            gaps.append('LCC_SHARED_REPLACEMENT_SCHEDULE_UNAVAILABLE:' + token)
        else:
            for event in current.get('events') or []:
                schedule.append({'event_id': event['event_id'], 'event_year': str(event['year']), 'object_tokens': [token],
                    'removed_batches': {token: event['retired_cohort_id']}, 'installed_batches': {token: event['replacement_cohort_id']}})
            if current.get('final_cohort_id'):
                terminal[token] = current['final_cohort_id']
    schedule = shared_replacement_events(schedule)
    from .lifecycle_event_scope import scoped_wall_observation, _bind_wall_scope, bind_removal_choices
    observation = scoped_wall_observation(owner, prepared)
    declaration = _bind_wall_scope(owner, prepared, observation)
    context = prepared['project_context']['context']
    task = {'freeze_ref': deepcopy(prepared['scope']), 'input_snapshot_id': prepared['scope']['snapshot_id'],
        'scenario_ref': deepcopy(summary['adoption_ref']), 'frozen_input_ref': frozen, 'quantities': quantities,
        'geometry': None, 'terminal_batches': terminal, 'component_own_scope': True,
        'phase_weeks': {'installation': context['scaffold_installation_weeks'], 'replacement': context['scaffold_replacement_weeks']},
        'required_categories': {name: {'state': 'required', 'source_refs': [frozen]} for name in CATEGORIES},
        'frozen_scope': {'scope_object_tokens': sorted(objects)}, 'missing_inputs': gaps, 'condition_bindings': [],
        'workpacks': [{'event': {'year': int(row['event_year']), 'event_id': row['event_id']}, 'objects': row['object_tokens'],
            'token': row['event_id'], 'outgoing_batch_ids': row['removed_batches']} for row in schedule]}
    task['project_event_scope'] = declaration
    native = prepared['capture'].get('assessment_native_inputs')
    if native is not None:
        from .qualified_facts import wall_usage_fact
        task['wall_structural_usage_fact'] = wall_usage_fact(native)
        task['mas_type_facts'] = deepcopy(native.get('mas_type_facts') or {})
        area = native.get('reference_area') or {}
        if area.get('status') == 'available' and area.get('unit') == 'm2':
            task['component_reference_area'] = {'value': area['lexeme'], 'unit': 'm2'}
    task['removal_material_profiles'] = {
        s['slot_id']: (s['physical_profile'], s['binding']['imported_record_ref'])
        for s in prepared['slots'] if s.get('physical_profile') and (s.get('binding') or {}).get('imported_record_ref')
    }
    task['glazing_build_ups'] = {
        row['slot_id']: row['dimension_comparison']['glazing_build_up']
        for row in prepared['slots']
        if row.get('native_quantity', {}).get('grain') == 'window_glazing_assembly_declared_native_parameter'
        and row.get('dimension_comparison', {}).get('glazing_build_up', {}).get('status') == 'applicable'
    }
    # Pane operation captured from the native MAS_Glazing_Operation parameter (fixed / operable).
    task['glazing_operations'] = {
        row['slot_id']: row['native_quantity']['declaration_ref']['operation']
        for row in prepared['slots']
        if isinstance(((row.get('native_quantity') or {}).get('declaration_ref') or {}).get('operation'), dict)
    }
    recaptured = _recaptured_method_sources(owner, prepared, extent)
    task['glazing_installation_reviews'] = glazing_installation_reviews(owner, prepared, recaptured)
    _rebind_trace(prepared['scope']['component_instance_id'], 'glazing_reviews', count=len(task['glazing_installation_reviews']))
    removal_choices = (_current_method_choices(prepared, task, extent, recaptured)
                       if recaptured else bind_removal_choices(prepared))
    # A confirmed method of one wall applies to every wall of the same Revit type
    # and identical layer build-up; quantities, exits and batches stay this wall's own.
    rebased = _type_method_choices(owner, prepared, task, extent)
    if rebased:
        removal_choices = rebased
    for row in task['glazing_installation_reviews']:
        if _foreign_choice(row, prepared):
            row['scope_binding'] = dict(row['scope_binding'], scenario_ref=deepcopy(task['scenario_ref']))
    if removal_choices:
        task['uploaded_removal_choices'] = removal_choices
        task['accepted_model_snapshot_id'] = prepared['accepted_model_ref']['scope']['snapshot_id']
        native = prepared['capture'].get('assessment_native_inputs')
        if native and native.get('component_instance_id') == prepared['scope']['component_instance_id']:
            area = native.get('reference_area') or {}
            if (area.get('native_source') or {}).get('source_parameter') == 'HOST_AREA_COMPUTED':
                task['native_wall_area'] = deepcopy(area)
    task['native_area_observations'] = {row['slot_id']:deepcopy(row['native_quantity']['area']) for row in prepared['slots']
        if row.get('native_quantity',{}).get('area',{}).get('status')=='available'}
    task['native_volume_observations'] = {row['slot_id']:{key:deepcopy(row['native_quantity'][key])
        for key in ('material','grain','native_layer_indices','volume')} | {'bound_layer_index':row['binding']['native_layer_index']}
        for row in prepared['slots'] if row.get('native_quantity',{}).get('volume',{}).get('status')=='available'}
    if declaration is not None and observation is not prepared['capture']['observation']:
        _restore_wall_measurements(task, prepared, observation)
    faces = observation.get('geometry',{}).get('current_exterior_faces',[])
    task['native_exterior_area'] = deepcopy(faces[0]['area']) if len(faces)==1 and faces[0].get('area',{}).get('status')=='available' else None
    if not schedule and not gaps:
        task['required_categories']['replacement_installation']['state'] = 'not_required'
    if assessment_native is not None:
        # The explicit assessment covers this component's catalogue slots. Its
        # final cohorts come from the shared schedule, not a plaster scenario.
        # This declares no service price, removal technique or project condition.
        required = {row['slot_id'] for row in prepared['slots']}
        task['terminal_assessment_scope'] = ({
            'basis': 'frozen_complete_component_final_in_place_batches',
            'component_scope': deepcopy(prepared['scope']),
            'covered_slots': sorted(required), 'outgoing_batch_ids': deepcopy(terminal),
            'source_refs': [deepcopy(frozen)]}
            if required and set(objects) == set(terminal) == required and not gaps else None)
        if task['terminal_assessment_scope'] is None:
            task['missing_inputs'].append('LCC_COMPONENT_FINAL_BATCH_COVERAGE_INCOMPLETE')
    elif context.get('lifecycle_event_scope') is not None and declaration is None:
        task['missing_inputs'].append('LCC_PROJECT_EVENT_SCOPE_CHANGED')
    from .lifecycle_event_scope import TERMINAL
    if assessment_native is None and (declaration or {}).get('terminal_extent') != TERMINAL:
        task['missing_inputs'].append('LCC_PROJECT_TERMINAL_COMPONENT_EXTENT_NOT_DECLARED')
    return objects, task, schedule


def _known(value, tokens, refs, *, unit=None, grain=None, basis='frozen_native_measurement'):
    return {'state': 'known', 'value': deepcopy(value), 'unit': unit, 'grain': grain,
        'object_tokens': sorted(tokens), 'source_refs': deepcopy(refs), 'evidence_basis': basis}


def relevant_services(objects, services, sources, task):
    """Retain exact declared current routes, not every service/library row."""
    selected, eligible, mismatched, unmatched = set(), set(), set(), set()
    for key, service in services.items():
        rule = service.get('companion_rule')
        if rule is None:
            marker = service.get('uploaded_removal_projection')
            scope = (marker or {}).get('applicability') or {}
            roles = ({member['slot_id'] for member in scope['members'] if member.get('required', True)}
                     if scope else set((marker or {}).get('sub_component_types', ())))
            if marker and roles <= set(objects):
                selected.add(key)
            continue
        covered_roles = correspondence_covered_roles(rule)
        for token, obj in objects.items():
            if obj['subject'].get('canonical_slot_id') not in covered_roles:continue
            source = obj['material_binding']
            rows = [row for row in service['correspondence_table']['rows'] if row['frozen_identity'] == source['library_identity']]
            if len(rows) != 1:
                # A declared role is useful evidence about why a present rule
                # was skipped. It does not bind that rule to this material.
                unmatched.add(token)
                continue
            row = rows[0]
            if (row.get('current_material_record_sha256') != source['record_ref']['sha256']
                    or row.get('current_material_Data_sha256') != source['data_sha256']):
                mismatched.add(token)
                continue
            if row['canonical_slot_id'] != obj['subject']['canonical_slot_id']:
                continue
            eligible.add(token)
            if rule['rule_id'] in row.get('rule_candidates', []) and row['canonical_slot_id'] in rule['scope_classification']['primary_roles']:
                selected.add(key)
    # An incompatible material stays in expected coverage, but cannot acquire
    # an old correspondence or prevent independent valid service preparations.
    for token, obj in objects.items():
        # Source identity belongs to the actual frozen material, independently
        # of eligibility for a historical service correspondence. Typed rules
        # and reviewed project facts must retain this exact source reference.
        obj['source_material_binding'] = deepcopy(obj['material_binding'])
        if token not in eligible:
            obj.pop('material_binding')
    task['missing_inputs'].extend('LCC_CURRENT_SERVICE_CORRESPONDENCE_CONTENT_MISMATCH:' + token
        for token in sorted(mismatched - eligible))
    task['missing_inputs'].extend('LCC_CURRENT_SERVICE_CORRESPONDENCE_IDENTITY_UNBOUND:' + token
        for token in sorted(unmatched - eligible - mismatched))
    task['missing_inputs'] = list(dict.fromkeys(task['missing_inputs']))
    return {key: value for key, value in services.items() if key in selected}, [row for row in sources if row['service_token'] in selected]


def _existing_rule_binding(task, service, tokens, event_id, event_kind, batches, bindings):
    scope=task['freeze_ref'];use=service['service_use'];rule=service['companion_rule']
    rows=[row for row in bindings if row.get('use_id')==use['use_id'] and row.get('use_version')==use['use_version']
        and row.get('event_id')==event_id and row.get('event_kind')==event_kind
        and set(row.get('object_tokens',[]))==set(tokens) and set(row.get('covered_member_ids',[]))==set(tokens)
        and row.get('scenario_ref')==task['scenario_ref'] and row.get('input_snapshot_id')==task['input_snapshot_id']
        and all(row.get(key)==scope[key] for key in ('project_id','assessment_session_id','component_instance_id'))
        and row.get('outgoing_batch_ids')=={token:batches.get(token) for token in tokens}
        and row.get('measurement_input_field')==rule['measurement']['input_quantity_field']
        and row.get('pricing_grain')==rule['scope_classification']['pricing_grain']
        and row.get('quantity_basis') in use['allowed_quantity_bases'] and row.get('source_refs')]
    if len(rows)!=1:return None
    row=rows[0]
    if rule['scope_classification']['pricing_grain']=='material_layer':
        from .canonical_lcc_preparation import native_quantity_candidate
        from lcc_service_cashflow_r1.arithmetic_from_eco_r7 import decimal
        native=native_quantity_candidate(task,tokens,rule['measurement']['native_unit']);value=row.get('native_quantity')
        # This preparer covers the whole frozen material scope, not an undeclared patch fraction.
        if not quantity_records_agree(native,value):return None
    return row


def _service_quantity(task, tokens, service, *, supplied=None):
    """One provided native priced scope; included members do not define its measure."""
    from .canonical_lcc_preparation import native_quantity_candidate
    from lcc_service_cashflow_r1.arithmetic_from_eco_r7 import decimal
    rule=service['companion_rule'];unit=rule['measurement']['native_unit']
    if rule.get('scope_classification',{}).get('pricing_grain')=='whole_wall':
        # A source-native convention is not inferred. The user may select the
        # separately labelled estimate permitted by this exact service Use.
        declaration=task.get('project_event_scope') or {}
        from .lifecycle_event_scope import VOLUME,TERMINAL
        if (unit=='m3' and len(tokens)==2 and set(tokens)=={'external_wall_core_structure','external_wall_interior_finish'}
            and declaration.get('terminal_extent')==TERMINAL and declaration.get('joint_billing_volume')==VOLUME
            and 'explicit_project_approximation' in service['service_use']['allowed_quantity_bases']):
            from eco_functional_quantities import _validate_native_quantity
            rows=task.get('native_volume_observations',{})
            try:
                measured=[rows[token] for token in tokens]
                need(all(row['grain']=='wall_material_aggregate' and row['native_layer_indices']==[row['bound_layer_index']]
                    and row['volume']['native_unit_basis']=='Revit_internal_volume'
                    and row['volume']['api_origin']=='Element.GetMaterialVolume(actual materialId)' for row in measured),
                    'LCC_PROJECT_VOLUME_EXACT_COVERED_LAYER_REQUIRED')
                need(len({row['bound_layer_index'] for row in measured})==len(tokens) and
                    len({row['material']['unique_id'] for row in measured if row['material'].get('unique_id')})==len(tokens),
                    'LCC_PROJECT_VOLUME_DUPLICATE_NATIVE_MEMBER')
                for token,row in zip(tokens,measured):
                    _validate_native_quantity(row['volume'],'m3')
                    need(quantities_agree(row['volume']['si']['lexeme'],task['quantities'][token]['m3']['value']),
                        'LCC_PROJECT_VOLUME_FROZEN_QUANTITY_CHANGED')
                need(all(row['volume']['native_value']>0 and row['volume']['si']['value']>0 for row in measured)
                    and len({(row['volume']['si']['destination_type_id'],row['volume']['si']['one_internal_unit_in_si']) for row in measured})==1,
                    'LCC_PROJECT_VOLUME_NATIVE_CONVERSION_LINEAGE_CHANGED')
                value=native_quantity_candidate(task,tokens,unit)
                refs=[task['frozen_input_ref'],declaration['declaration_ref']]
                value.update(quantity_basis='explicit_project_approximation',source_refs=deepcopy(refs),project_volume_proof={
                    'schema_version':'mas-project-covered-native-volume/1.0','accepted_model_ref':deepcopy(declaration['accepted_model_ref']),
                    'component_instance_id':task['freeze_ref']['component_instance_id'],'input_snapshot_id':task['input_snapshot_id'],
                    'covered_member_ids':sorted(tokens),'member_observations':{token:deepcopy(rows[token]) for token in sorted(tokens)},
                    'sum_method':'original_native_quantity_candidate_exact_sum_of_covered_native_m3_once',
                    'value_status':'project_estimate','source_native_billing_claimed':False})
                return value
            except (ValueError,KeyError,TypeError,OverflowError):return None
        value=supplied.get('native_quantity') if supplied else None
        if not value or value.get('unit')!=unit or not value.get('source_refs'):return None
        return deepcopy(value)
    if unit=='m2' and len(tokens)>1:
        from .lifecycle_event_scope import project_area
        explicit = project_area(task,tokens,service)
        if explicit is not None:return explicit
        values=[task['quantities'].get(token,{}).get(unit) for token in tokens]
        if (any(value is None or value.get('unit')!=unit for value in values)
                or not quantities_agree(*(value['value'] for value in values))):return None
        return deepcopy(values[0])
    return native_quantity_candidate(task,tokens,unit)


def _masonry_face(objects, tokens, plaster):
    core=[token for token in tokens if objects[token]['subject']['canonical_slot_id']=='external_wall_core_structure']
    if len(core)!=1:return False
    a=objects[core[0]].get('native_layer_index');b=objects[plaster].get('native_layer_index')
    return type(a) is int and type(b) is int and a>=0 and b>=0 and abs(a-b)==1


def _coverage_scopes(rule, objects, batches, joined):
    """Enumerate only source-declared covered members that actually leave."""
    coverage = rule['exiting_coverage']
    required = set(coverage['required_roles']) | {row['role'] for row in coverage['included_residuals'] if row['mandatory']}
    by_role = {}
    for token, obj in objects.items():
        if token in joined and batches.get(token):
            by_role.setdefault(obj['subject']['canonical_slot_id'], []).append(token)
    if any(len(by_role.get(role, [])) != 1 for role in required):
        return []
    initial = {by_role[role][0] for role in required}
    optional = []
    for row in coverage['included_residuals']:
        if row['mandatory'] or row['role'] in required:
            continue
        tokens = [token for token in by_role.get(row['role'], [])
            if joined[token]['semantic_attributes'].get('material_class_id') == row['material_class_id']
            and (not row['relation'].startswith('actual_included_plaster_face') or _masonry_face(objects,initial,token))]
        if len(tokens) == 1:
            optional.append(tokens[0])
    scopes = [initial]
    for token in optional:
        scopes += [scope | {token} for scope in scopes]
    return [sorted(scope) for scope in scopes]


def _unique_coverage(candidates):
    """Independent overlap groups require one exact nonoverlapping coverage union."""
    remaining = set(range(len(candidates))); selected = []; ambiguous = []
    while remaining:
        group = {min(remaining)}
        union = set(candidates[min(group)]['tokens'])
        while True:
            extra = {index for index in remaining - group if union & set(candidates[index]['tokens'])}
            if not extra:break
            group |= extra
            union |= set().union(*(set(candidates[index]['tokens']) for index in extra))
        remaining -= group
        answers = []
        def cover(left, used):
            if len(answers) > 1:return
            if not left:
                answers.append(used);return
            token = min(left, key=lambda token: sum(token in candidates[index]['tokens'] for index in group))
            for index in sorted(group):
                members = set(candidates[index]['tokens'])
                if token in members and members <= left:cover(left - members, used + [index])
        cover(union, [])
        if len(answers) == 1:selected += [candidates[index] for index in answers[0]]
        else:ambiguous.append(sorted(union))
    return selected, ambiguous


def bind_native_conditions(task, objects, services, *, prepared=None):
    """Bind exact typed source classes, actual outgoing batches and priced coverage."""
    from .lifecycle_event_scope import terminal_scope_covers
    from .canonical_service_rules import DIMENSIONS, SOURCE_CLASS_BASIS, source_classification_provenance, project_rule
    from .canonical_pool_services import check_correspondence_identity
    from .canonical_service_rules import correlated_provisional_eligible
    from .correlated_service_scope import saved_choice
    roles = {'core_thickness_mm':'external_wall_core_structure', 'insulation_thickness_mm':'external_wall_insulation',
        'board_thickness_mm':'external_wall_interior_finish'}
    candidates = {}; rejected = {}
    original_bindings = deepcopy(task.get('condition_bindings', []))
    for service_token, supplied in services.items():
        rule = supplied.get('companion_rule')
        if rule is None:continue
        service = deepcopy(supplied); joined = {}
        correlated = correlated_provisional_eligible(service)
        covered_roles = correspondence_covered_roles(rule)
        for token, obj in objects.items():
            if obj['subject'].get('canonical_slot_id') not in covered_roles:continue
            source = obj.get('material_binding')
            if source is None:continue
            rows = [row for row in service['correspondence_table']['rows'] if row['frozen_identity'] == source['library_identity']]
            if len(rows) != 1:continue
            row = check_correspondence_identity(rows[0], record_ref=source['record_ref'],
                library_identity=source['library_identity'], data_sha256=source['data_sha256'])
            if row['canonical_slot_id'] != obj['subject']['canonical_slot_id']:continue
            joined[token] = row
            obj['subject']['component_id'] = task['freeze_ref']['component_category']
            if row.get('semantic_attributes',{}).get('material_class_id') is not None:
                obj['subject']['material_class_id'] = row['semantic_attributes']['material_class_id']
        service['material_correspondences'] = joined
        events = [('terminal', None, task['terminal_batches'])] + [('replacement', row, row['outgoing_batch_ids']) for row in task['workpacks']]
        for kind, workpack, batches in events:
            if kind not in rule['allowed_event_kinds']:continue
            if kind=='terminal' and not correlated and not ((task.get('project_event_scope') or {}).get('terminal_extent')
                    or task.get('terminal_assessment_scope')):continue
            year = 50 if kind == 'terminal' else workpack['event']['year']
            event_id = 'lcc-frozen-project-event:' + digest({'freeze':task['freeze_ref'], 'kind':kind, 'year':year})
            for tokens in _coverage_scopes(rule, objects, batches, joined):
                if (kind == 'terminal' and not correlated and not task.get('terminal_assessment_scope')
                        and not terminal_scope_covers((task.get('project_event_scope') or {}).get('terminal_extent'), tokens, batches)):
                    continue
                if workpack is not None and not set(tokens) <= set(workpack['objects']):continue
                primary = [token for token in tokens if objects[token]['subject']['canonical_slot_id'] in rule['scope_classification']['primary_roles']]
                if not primary:continue
                refs = [task['frozen_input_ref'], {'record_id':task['scenario_ref']['preparation_id'], 'sha256':task['scenario_ref']['input_sha256']}]
                choice = None
                if correlated and prepared is not None and len(tokens)==1:
                    slot = next((row for row in prepared['slots'] if row['slot_id']==tokens[0]),None)
                    if slot is not None:
                        choice = saved_choice(prepared,slot,service,kind)
                supplied=_existing_rule_binding(task,service,tokens,event_id,kind,batches,original_bindings)
                from .lifecycle_event_scope import project_fields
                fields = project_fields(task,tokens,kind,batches)
                for predicate in rule['match_all']:
                    field = predicate['field']
                    if field == 'component_id':
                        fields[field] = _known(task['freeze_ref']['component_category'], tokens, refs)
                    elif field in ('material_class_id', 'system_class_id'):
                        values = {joined[token]['semantic_attributes'].get(field) for token in primary}
                        if len(values) == 1 and None not in values:
                            use_ref = service['pool_source_refs']['service_use']
                            source = {'record_id':use_ref['permanent_id']+'@'+use_ref['record_version'], 'sha256':use_ref['sha256']}
                            fields[field] = _known(next(iter(values)), tokens, [*refs, source], basis=SOURCE_CLASS_BASIS)
                            fields[field]['source_projection'] = source_classification_provenance(service, objects, primary)
                    elif field == 'thickness_mm' or field in roles:
                        measured = [token for token in tokens if field == 'thickness_mm' or objects[token]['subject']['canonical_slot_id'] == roles[field]]
                        if len(measured) == 1:
                            fields[field] = _known(objects[measured[0]]['subject']['thickness_m'], measured, refs, unit='m', grain=DIMENSIONS[field])
                    elif field == 'actual_included_plaster_face_count':
                        faces = [token for token in tokens if joined[token]['semantic_attributes'].get('material_class_id') in ('interior_plaster','exterior_plaster') and _masonry_face(objects,tokens,token)]
                        fields[field] = _known(len(faces), tokens, refs)
                    elif field in ('each_affected_patch_area_m2','full_plaster_scope_removed') and supplied and supplied.get('fields',{}).get(field):
                        fields[field]=deepcopy(supplied['fields'][field])
                    # Patch dimensions, unqualified whole-wall thickness, bedding and
                    # separately selected MW scope remain explicit missing conditions.
                measurement = _service_quantity(task,tokens,service,supplied=supplied)
                if measurement is not None and not measurement.get('source_refs'):measurement['source_refs']=deepcopy(refs)
                conditions = {}
                facts = {'native_billing_scope_confirmed':measurement is not None,
                    'all_priced_members_exit':all(batches.get(token) for token in tokens), 'covered_members_not_already_charged':True}
                for requirement in service['service_use']['required_conditions']:
                    name = requirement['condition_id']
                    basis = ('explicit_project_declaration' if name=='native_billing_scope_confirmed' and
                        (measurement or {}).get('quantity_basis')=='explicit_project_approximation' else 'frozen_native_measurement')
                    if name in facts and basis in requirement['allowed_evidence_bases']:
                        conditions[name] = {'state':'known', 'actual':{'value':facts[name], 'unit':None},
                            'source_refs':deepcopy(refs), 'evidence_basis':basis}
                binding = {key:task['freeze_ref'][key] for key in ('project_id','assessment_session_id','component_instance_id')}
                binding.update(use_id=service['service_use']['use_id'], use_version=service['service_use']['use_version'],
                    scenario_ref=deepcopy(task['scenario_ref']), input_snapshot_id=task['input_snapshot_id'], event_id=event_id, event_kind=kind,
                    workzone_id=_token('native-workzone',task['freeze_ref']), coverage_partition_id=_token('exiting-coverage',{'event':event_id,'members':tokens}),
                    object_tokens=tokens, covered_member_ids=tokens, outgoing_batch_ids={token:batches[token] for token in tokens},
                    pricing_grain=rule['scope_classification']['pricing_grain'], fields=fields, conditions=conditions, native_quantity=measurement,
                    quantity_basis=(measurement or {}).get('quantity_basis','source_native_measured'), measurement_input_field=rule['measurement']['input_quantity_field'], source_refs=refs)
                if choice is not None:
                    selected, revision = choice
                    binding.update(selected_service_use_ref=deepcopy(selected['service_use_ref']),
                        selected_correspondence_sha256=selected['correspondence_sha256'], correlated_project_context_ref=revision,
                        correlated_physical_scope={**deepcopy(selected['physical_scope']),'state':'known','object_token':tokens[0],
                            'evidence_basis':'explicit_project_declaration','source_refs':[*refs,revision]})
                if workpack is not None:binding['shared_schedule_event_id'] = workpack['event']['event_id']
                task['condition_bindings'] = [binding]
                proof, gap = project_rule(task=task,objects=objects,service=service,event_kind=kind,event_id=event_id,tokens=tokens)
                if gap is not None and measurement is None and rule['scope_classification']['pricing_grain']=='whole_wall':
                    gap='LCC_RULE_EXACT_NATIVE_MEASUREMENT_REQUIRED:'+rule['measurement']['input_quantity_field']
                if gap is None:
                    candidates.setdefault(event_id, []).append({'tokens':tokens,'binding':binding,'service_token':service_token})
                elif gap.startswith(('LCC_RULE_ACTUAL_CONDITION_NOT_BOUND:', 'LCC_RULE_EXACT_NATIVE_MEASUREMENT_REQUIRED', 'LCC_RULE_ORIGINAL_USE_CONDITION_NOT_BOUND:', 'LCC_CORRELATED_EXPLICIT_PROJECT_SERVICE_SELECTION_REQUIRED')):
                    rejected.setdefault(event_id,[]).append({'event_id':event_id,'event_kind':kind,'object_tokens':tokens,
                        'rule_ref':deepcopy(service['companion_rule_ref']),'reason_codes':[gap]})
    processed_uses={(value['service_use']['use_id'],value['service_use']['use_version'])
        for value in services.values() if value.get('companion_rule') is not None}
    task['condition_bindings']=[row for row in original_bindings
        if (row.get('use_id'),row.get('use_version')) not in processed_uses]
    task['normalized_service_event_coverage'] = []
    task['normalized_service_event_coverage_missing'] = []
    for event_id, rows in candidates.items():
        chosen, ambiguous = _unique_coverage(rows)
        for tokens in ambiguous:
            task['missing_inputs'].append('LCC_RULE_EVENT_COVERAGE_AMBIGUOUS:'+event_id+':'+','.join(tokens))
        for row in chosen:
            task['condition_bindings'].append(row['binding'])
            service = services[row['service_token']]
            task['normalized_service_event_coverage'].append({'event_id':event_id,'service_token':row['service_token'],
                'service_id':service['service_use']['service_id'],'service_version':service['service_use']['service_version'],
                'rule_ref':deepcopy(service['companion_rule_ref']),'covered_slots':deepcopy(row['tokens']),
                'retained_slots':sorted(set(objects)-set(row['tokens'])),'outgoing_batch_ids':deepcopy(row['binding']['outgoing_batch_ids']),
                'operations':deepcopy(service['service_use']['operations']),'attribution_level':'component',
                'joint_charge_once':True,'source_data_changed':False})
    for event_id, rows in rejected.items():
        covered={token for row in task['normalized_service_event_coverage'] if row['event_id']==event_id for token in row['covered_slots']}
        task['normalized_service_event_coverage_missing'].extend(row for row in rows if not set(row['object_tokens']) <= covered)



def prepare_normal_pool_lifecycle(owner, prepared, summary):
    """Called only by explicit capture or scenario-save preparation, not reads."""
    if not getattr(owner.service, '_shared_evidence_pool_selected', False):
        return
    prepared['lifecycle_service_row_binding_version'] = SERVICE_ROW_BINDING_VERSION
    prepared['correlated_service_selection_version'] = CORRELATED_SELECTION_VERSION
    from .canonical_pool_lcc import freeze_pool_task_input, load_pool_task_input, POOL_TASK_BINDING_VERSION
    prepared['lifecycle_pool_task_binding_version'] = POOL_TASK_BINDING_VERSION
    # A new immutable successor owns a new task. Never reuse a stale task ref.
    prepared['scenario'].pop('lifecycle_pool_task_input_ref', None)
    prepared['lifecycle_cost_input'] = None
    prepared.pop('project_lifecycle_source_input', None)
    from .canonical_preparation import ECO_ATTRIBUTION_VERSION
    prepared['ECO_attribution_version'] = ECO_ATTRIBUTION_VERSION
    prepared['lifecycle_preparation_version'] = lifecycle_preparation_version(prepared.get('project_context'))
    prepared['lifecycle_binding_preflight_version'] = BINDING_PREFLIGHT_VERSION
    binding_gaps = native_binding_gaps(prepared)
    if binding_gaps:
        prepared['lifecycle_cost_preparation_gaps'] = binding_gaps
        return
    if summary['economic_profile'] is None:
        prepared['lifecycle_cost_preparation_gaps'] = ['PROJECT_ECONOMIC_PROFILE_NOT_SELECTED']
        return
    prepared['project_primary_maintenance_profile'] = deepcopy(summary['profile_definition'])
    sources, loaded, source_gaps = project_service_sources(owner, context_view=prepared.get('project_context'))
    prepared['lifecycle_service_selection_sha256'] = digest(_removal_release(prepared.get('project_context')))
    objects, task, schedule = frozen_task(owner, prepared, summary)
    services, _ = resolve_internal_services(owner._provider(), sources, preloaded=loaded)
    services, sources = relevant_services(objects, services, sources, task)
    bind_native_conditions(task, objects, services, prepared=prepared)
    from .canonical_lcc_family import current_initial_services, adopted_project_accounting
    initial, initial_gaps = current_initial_services(prepared, owner.service, {})
    accounting = adopted_project_accounting(prepared, owner.service, task['frozen_input_ref'])
    if accounting is None:
        from .building_scaffold import scoped_project_accounting
        accounting = scoped_project_accounting(owner.service, prepared, task['frozen_input_ref'])
    if accounting is not None:
        for service in initial.values():service['project_accounting'] = deepcopy(accounting)
    output = prepare_resolved_service_events(owner._provider(), services=services, source_records=sources, task=task,
        objects=objects, bound_token=_token, initial_services=initial)
    from .canonical_initial_service import prepare_project_repeated_work,attach_project_repeated_work
    repeated,repeat_gaps=prepare_project_repeated_work(prepared,task,objects,initial)
    attach_project_repeated_work(output,task,objects,repeated)
    replacement_requests = []
    for slot in prepared['slots']:
        old_gap = 'LCC_QUALIFIED_SERVICE_MISSING:replacement:' + slot['slot_id'] + ':installation'
        if old_gap not in output['missing_inputs'] or slot['ECO'].get('status') != 'prepared':
            continue
        source_use = slot['source_Use']
        declared = source_use.get('allowed_event_kinds')
        code = repeat_gaps.get(slot['slot_id']) or ('LCC_SOURCE_USE_EXCLUDES_REPLACEMENT_INSTALLATION' if declared is not None and 'replacement' not in declared
            else 'LCC_REPLACEMENT_INSTALLATION_SCOPE_CONDITIONS_NOT_BOUND')
        output['missing_inputs'] = [code + ':' + slot['slot_id'] if gap == old_gap else gap for gap in output['missing_inputs']]
        replacement_requests.append({'schema_version':'mas-existing-service-replacement-scope-request/1.0',
            'slot_id':slot['slot_id'],'record_ref':deepcopy(slot['binding']['imported_record_ref']),
            'source_profile_id':slot['binding']['source_profile_id'],'original_Use_ref':deepcopy(slot['binding']['qualified_Use_ref']),
            'existing_installed_service_sha256':digest(slot['ECO']['cost_input']['source']),
            'replacement_events':deepcopy(slot['ENV_input']['replacement_schedule'].get('events') or []),
            'reason_code':code,'quotation_absent':False,
            'required_binding':'Same exact new-install work and native quantity after compatible actual removal, with original source/method stage permission and evidenced substrate/service scope; no omitted preparation or included-work double charge.',
            'new_Source_Use_created':False})
    output['missing_inputs'].extend('LCC_INITIAL_SERVICE:' + row['slot_id'] + ':' + row['reason'] for row in initial_gaps)
    profile = summary['profile_definition']
    from .project_rates import validate_maintenance_profile
    validate_maintenance_profile(profile)
    maintenance = {'derive_fixed_B0': True, 'scope_object_tokens': sorted(objects),
        'profile': deepcopy(profile), 'original_method_ref': deepcopy(profile['human_method_ref']),
        'evidence_refs': [{'record_id':'mas-lcc-record:sha256:' + digest(profile),
            'bytes':len(canonical(profile)), 'sha256':digest(profile)}]}
    gaps = [gap for gap in output['missing_inputs'] if gap != 'LCC_MAINTENANCE_REQUIRES_QUALIFIED_FIXED_B0']
    family = {'assessment_scope': deepcopy(prepared['scope']), 'preparation_gaps': gaps,
        'removal_service_source_gaps': source_gaps,
        'normalized_service_event_coverage': deepcopy(task.get('normalized_service_event_coverage', [])),
        'normalized_service_event_coverage_missing':deepcopy(task.get('normalized_service_event_coverage_missing',[])), 'maintenance': maintenance, 'project_accounting': accounting,
        'replacement_installation_requests': replacement_requests,
        'project_event_scope': deepcopy(task.get('project_event_scope')),
        'project_event_measurement_proofs': [deepcopy(proof) for row in task['condition_bindings']
            for key in ('project_area_proof','project_volume_proof') if (proof:=(row.get('native_quantity') or {}).get(key)) is not None],
        'operands': {'owner_context': {'schema_version': OWNER_CONTEXT, 'workflow_path': 'path_b',
            'assessment_id': _token('assessment', prepared['scope']), 'frozen_input_ref': task['frozen_input_ref'],
            'object_bindings': {key: {name: value for name, value in row['subject'].items() if name in SUBJECT['properties']}
                for key, row in objects.items()},
            'required_categories': task['required_categories'], 'fixture_only': False},
            'economic_profile': deepcopy(summary['economic_profile']), 'event_set': output['event_set'],
            'resolved_services': output['resolved_services'], 'shared_schedule': {'schema_version': SCHEDULE,
                'study_period_years': 50, 'frozen_input_ref': task['frozen_input_ref'], 'schedule_ref': task['frozen_input_ref'],
                'events': schedule, 'terminal_batches': task['terminal_batches']}}}
    # Initial installation keeps its existing separate qualified preparation.
    # Do not invent replacement purpose, source approval or missing service rows.
    ref = freeze_pool_task_input(owner, prepared=prepared, lifecycle_cost_input=family, source_records=sources)
    prepared['scenario']['lifecycle_pool_task_input_ref'] = ref
    prepared['lifecycle_cost_input'] = load_pool_task_input(owner, prepared, ref)
    prepared['lifecycle_cost_preparation_gaps'] = list(gaps)
    prepared['replacement_installation_requests'] = deepcopy(replacement_requests)

