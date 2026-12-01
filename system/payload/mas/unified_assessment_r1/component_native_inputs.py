"""Shared native facts; callers separately enforce assessment or search admission."""
from copy import deepcopy
from decimal import Decimal, InvalidOperation, localcontext
import hashlib
import json


def _digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False,
        separators=(',', ':'), allow_nan=False).encode('utf-8')).hexdigest()


def _positive(value):
    if type(value) is not str:
        return False
    try:
        number = Decimal(value)
        return number.is_finite() and number > 0
    except (InvalidOperation, TypeError, ValueError):
        return False


def _scalar(value, unit, pointer, basis, grain, *, allow_zero=False):
    value = value or {}
    si = value.get('si', value)
    lexeme = si.get('lexeme', si.get('value_lexeme'))
    try:
        zero = allow_zero and type(lexeme) is str and Decimal(lexeme).is_finite() and Decimal(lexeme) == 0
    except (InvalidOperation, TypeError, ValueError):
        zero = False
    available = (value.get('status') == 'available' or zero and value.get('status') == 'observed_zero_not_scientifically_usable') and (
        si.get('unit') == unit and (_positive(lexeme) or zero))
    return {'status': 'available' if available else 'pending_evidence',
        'lexeme': lexeme if available else None, 'value_lexeme': lexeme if available else None,
        'unit': unit, 'basis': basis, 'grain': grain, 'source_pointer': pointer,
        'quantity_status': 'known_zero' if available and zero else 'positive' if available else 'unavailable',
        'native_source': deepcopy(value)}


PRODUCT_MASS_SCHEMA = 'mas-native-product-mass-input/1.0'
PRODUCT_MASS_PARAMETER_GUID = '2d40517f-c13a-49b3-9226-5e22aed81f40'


def _bound_product_mass(observation, quantity, exact, layer, native_owner):
    """Only an explicit instance declaration can supply product mass, never EPD density."""
    pending = {'status': 'unavailable', 'reason': 'ACCEPTED_PRODUCT_MASS_INPUT_BINDING_REQUIRED'}
    declaration = observation.get('product_mass_inputs')
    if not declaration:
        return pending
    if type(declaration) is not dict:
        return {'status': 'unavailable', 'reason': 'PRODUCT_MASS_DECLARATION_FIELDS_REQUIRED'}
    if declaration.get('status')=='unavailable':
        return {'status':'unavailable','reason':declaration.get('reason','PRODUCT_MASS_DECLARATION_FIELDS_REQUIRED')}
    try:
        source = declaration['source_parameter']; payload = declaration['value']
        if (source['shared_parameter_guid'] != PRODUCT_MASS_PARAMETER_GUID
                or source['native_owner'] != native_owner
                or source['value_sha256'] != _digest(payload)
                or source['value_origin'] != 'explicit_user_declared_instance_parameter'
                or payload['schema_version'] not in (PRODUCT_MASS_SCHEMA, 'mas-native-product-mass-input/1.1')
                or not isinstance(payload['entries'], list)):
            raise ValueError('PRODUCT_MASS_DECLARATION_PROVENANCE_MISMATCH')
        record = {k: exact[k] for k in ('permanent_id', 'record_version')}
        if any(type(item) is not dict for item in payload['entries']):
            raise ValueError('PRODUCT_MASS_DECLARATION_FIELDS_REQUIRED')
        rows = [(i, item) for i, item in enumerate(payload['entries'])
                if item.get('canonical_slot_id') == exact['canonical_slot_id']]
        if not rows:
            return pending
        if len(rows) != 1:
            raise ValueError('PRODUCT_MASS_SLOT_DECLARATION_AMBIGUOUS')
        index, item = rows[0]
        basis = {'material': quantity['material'], 'area': quantity.get('area'),
                 'volume': quantity.get('volume'), 'layer': layer}
        if (item['material_record_ref'] != record or item['native_quantity_basis_sha256'] != _digest(basis)):
            raise ValueError('PRODUCT_MASS_MATERIAL_OR_NATIVE_QUANTITY_CHANGED')
        extra = {}
        if 'reference_quantity_evidence' in item:
            facts = item['reference_quantity_evidence']
            if (payload['schema_version'] != 'mas-native-product-mass-input/1.1'
                    or type(facts) is not dict or set(facts) != {'source','conditions','inputs'}
                    or any(type(facts[key]) is not dict for key in facts)
                    or not all(isinstance(item.get(key), str) and item[key].strip()
                               for key in ('physical_state','use_id','source_profile_id','source_ref'))):
                raise ValueError('REFERENCE_QUANTITY_SUPPLEMENT_FIELDS_REQUIRED')
            extra['reference_quantity_evidence'] = {
                'facts': deepcopy(facts), 'record': record, 'use_id': item['use_id'], 'source_profile_id': item['source_profile_id'],
                'physical_state': item['physical_state'], 'source_ref': item['source_ref'],
                'native_quantity_basis_sha256': item['native_quantity_basis_sha256'],
                'declaration_sha256': _digest(declaration)}
            if 'quantity' not in item:
                return {**pending, **extra}
        amount = item['quantity']
        lexeme=amount['value_lexeme']
        if (amount['unit'] not in ('kg', 't') or type(lexeme) is not str
                or not Decimal(lexeme).is_finite() or Decimal(lexeme)<0):
            raise ValueError('PRODUCT_MASS_NONNEGATIVE_KG_OR_T_REQUIRED')
        # Product/Use/quantity provenance establishes this declared product mass.
        # The descriptive material state is not an additional conversion gate.
        if (not isinstance(item['physical_state'], str) or not item['physical_state'].strip()
                or not isinstance(item['use_id'], str) or not item['use_id'].strip()
                or not isinstance(item['source_ref'], str) or not item['source_ref'].strip()
                or item['quantity_kind'] not in ('measured_product_mass', 'project_takeoff_product_mass')):
            raise ValueError('PRODUCT_MASS_STATE_USE_AND_SOURCE_REQUIRED')
        return {**extra, 'status': 'available', 'si': {'lexeme': amount['value_lexeme'], 'unit': amount['unit']},
                'physical_state': item['physical_state'], 'use_id': item['use_id'],
                'origin': {'kind': item['quantity_kind'], 'source_ref': item['source_ref'],
                    'declaration_sha256': _digest(declaration), 'json_pointer': '/value/entries/' + str(index),
                    'native_quantity_basis_sha256': item['native_quantity_basis_sha256'],
                    'material_record_ref': record,
                    'evidence_maturity': 'user_declared_project_quantity_not_independently_verified'}}
    except (KeyError, TypeError, ValueError, InvalidOperation) as error:
        return {'status': 'unavailable', 'reason': str(error) if isinstance(error, ValueError)
                else 'PRODUCT_MASS_DECLARATION_FIELDS_REQUIRED'}


def _native_inputs(model, obj, catalogue, *, check_default_quantity=True, verified_model_ref=None, object_index=None):
    """Project exact native layers/quantities; ambiguous material totals stay gaps."""
    from .catalogue.canonical_capture import optional_slots, portable_material_reference, required_slots
    objects = model.get('objects', [])
    if model.get('schema_version') != 'mas-canonical-accepted-model-snapshot/1.0':
        raise ValueError('EXACT_ACCEPTED_COMPONENT_OBJECT_REQUIRED')
    if object_index is None:
        if sum(row == obj for row in objects) != 1:
            raise ValueError('EXACT_ACCEPTED_COMPONENT_OBJECT_REQUIRED')
        object_index = objects.index(obj)
    elif (verified_model_ref is None or type(object_index) is not int or not 0 <= object_index < len(objects)
            or objects[object_index] != obj):
        raise ValueError('EXACT_ACCEPTED_COMPONENT_OBJECT_REQUIRED')
    category = obj.get('component_id')
    required = required_slots(catalogue, category)
    optional = set(optional_slots(catalogue, category))
    scope = model['scope']
    if scope.get('catalogue_ref') != catalogue.get('selected_ref'):
        raise ValueError('EXACT_ACCEPTED_SELECTED_CATALOGUE_REQUIRED')
    binding = obj['identity_binding']
    if (binding['document_id'] != scope['native_document_unique_id']
            or binding['element_unique_id'] != obj['instance_id']):
        raise ValueError('EXACT_ACCEPTED_NATIVE_COMPONENT_SCOPE_REQUIRED')
    observation_key = ('optimization_native_observation' if 'optimization_native_observation' in obj
        else 'native_observation')
    observation = obj.get(observation_key)
    if type(observation) is not dict:
        observation = {}
    index = object_index
    pointer = '/objects/' + str(index) + '/' + observation_key
    model_sha = _digest(model) if verified_model_ref is None else verified_model_ref['input_sha256']
    model_ref = {'preparation_id': 'accepted-model-snapshot:' + model_sha,
        'scope': deepcopy(scope), 'input_sha256': model_sha}
    if verified_model_ref is not None and verified_model_ref != model_ref:
        raise ValueError('EXACT_ACCEPTED_NATIVE_COMPONENT_MODEL_REF_REQUIRED')
    native = observation.get('element', observation.get('wall', {}))
    if native and (native.get('unique_id') != obj['instance_id']
            or native.get('version_guid') != binding.get('version_id')):
        raise ValueError('ACCEPTED_NATIVE_OBSERVATION_IDENTITY_MISMATCH')
    generic = observation.get('schema_version') == 'mas-native-component-observation/1.0'
    if generic and observation.get('component_id') != category:
        raise ValueError('ACCEPTED_NATIVE_OBSERVATION_CATEGORY_MISMATCH')
    if not generic and observation and category not in ('external_wall', 'internal_wall'):
        raise ValueError('ACCEPTED_NATIVE_OBSERVATION_FORM_MISMATCH')
    gaps = []

    def gap(code, slot=None):
        row = {'reason_code': code, 'component_instance_id': obj['instance_id']}
        if slot is not None:
            row['canonical_slot_id'] = slot
        if row not in gaps:
            gaps.append(row)

    if category == 'window':
        from .execution_summary import glazing_identity_conflict
        conflict = glazing_identity_conflict({**obj, 'native_observation': observation})
        if conflict:
            gap(conflict['reason'], 'window_glazing')

    formal = observation.get('formal_quantities', {})
    glazing_declaration=(observation.get('window_glazing_scope') or {}).get('declaration_ref') or {}
    glazing_assembly=(glazing_declaration.get('schema_version') in (
        'mas-native-window-glazing-declaration/1.1','mas-native-window-glazing-declaration/1.2')
        and glazing_declaration.get('assembly_kind')=='insulating_glass_unit')
    glazing_width='glazing_assembly_thickness' if glazing_assembly else 'glazing_pane_thickness'
    glazing_fields=('glazing_reference_area',glazing_width)
    if glazing_assembly:glazing_fields+=('glazing_glass_material_thickness',)
    area_path = '/formal_quantities/reference_area' if generic else '/wall_area'
    area = _scalar(formal.get('reference_area') if generic else observation.get('wall_area'),
        'm2', pointer + area_path, 'native_component_reference_area', 'component_instance')
    if category == 'window':
        # HOST_AREA_COMPUTED / WINDOW_WIDTH describe the product, not its glazing.
        area = _scalar(formal.get('glazing_reference_area'), 'm2',
            pointer + '/formal_quantities/glazing_reference_area', 'native_glazing_plane_area', 'window_glazing')
        if formal.get('glazing_reference_area', {}).get('scope') != 'window_glazing':
            area['status'] = 'pending_evidence';area['lexeme'] = area['value_lexeme'] = None
    if area['status'] != 'available':
        gap('FORMAL_NATIVE_GLAZING_AREA_REQUIRED' if category == 'window' else 'FORMAL_NATIVE_COMPONENT_AREA_REQUIRED')
    compound = (observation.get('compound_structure', {}) if generic else
                observation.get('state_before', {}).get('compound_structure', observation.get('compound_structure', {})))
    layers = compound.get('layers', [])
    quantities = (observation.get('material_quantities', []) if generic else
        observation.get('nonpaint_material_quantities', {}).get('items', []))
    quantity_path = '/material_quantities/' if generic else '/nonpaint_material_quantities/items/'
    # Original wall inputs already retain their qualified aggregate/layer route.
    # IsVerticallyCompound alone never disqualifies that original route.
    uniform = bool(layers) and (not generic or (compound.get('variable_layer_index', -1) < 0 and (
        compound.get('is_vertically_homogeneous') is True or not compound.get('is_vertically_compound', False))))
    if not uniform and category != 'window':
        gap('UNIFORM_NATIVE_COMPOUND_STRUCTURE_REQUIRED')
    total = _scalar(formal.get('actual_total_thickness'), 'm',
        pointer + '/formal_quantities/actual_total_thickness', 'native_compound_structure_total_width', 'component_instance')
    if category == 'window':
        total = _scalar(formal.get(glazing_width), 'm',
            pointer + '/formal_quantities/'+glazing_width,
            'native_glazing_assembly_total_thickness' if glazing_assembly else 'native_glazing_pane_thickness', 'window_glazing')
        if formal.get(glazing_width, {}).get('scope') != 'window_glazing':
            total['status'] = 'pending_evidence';total['lexeme'] = total['value_lexeme'] = None
    elif total['status'] != 'available' and uniform:
        widths = [_scalar(layer.get('width'), 'm', pointer + '/compound_structure/layers/' + str(i) + '/width',
            'native_compound_layer_width', 'native_layer') for i, layer in enumerate(layers)]
        if all(row['status'] == 'available' for row in widths):
            with localcontext() as ctx:
                ctx.prec = 80
                value = str(sum((Decimal(row['lexeme']) for row in widths), Decimal(0)))
            total.update(status='available', lexeme=value, value_lexeme=value,
                basis=('sum_exact_native_uniform_compound_layer_widths' if generic
                    else 'sum_exact_native_compound_layer_widths_original_wall_route'),
                source_pointer=pointer + '/compound_structure/layers', native_source=widths)
    if total['status'] != 'available':
        gap('FORMAL_NATIVE_GLAZING_PANE_THICKNESS_REQUIRED' if category == 'window' else 'FORMAL_NATIVE_TOTAL_THICKNESS_REQUIRED')
    materials = obj.get('material_bindings', [])
    candidates = [];excluded = []
    unplaced = []
    declared_optional = set()
    for mi, material in enumerate(materials):
        payload = material.get('physical_binding')
        declared_slot = payload.get('canonical_slot_id') if isinstance(payload, dict) else None
        optional_slot = declared_slot if isinstance(declared_slot, str) and declared_slot in optional else None
        if optional_slot is not None:
            declared_optional.add(optional_slot)
        if category == 'window':
            extra = [(i, q) for i, q in enumerate(quantities) if q.get('material') == material.get('material')
                and q.get('quantity_scope') in ('window_frame', 'window_hardware','outside_declared_glazing_scope')]
            if len(extra) == 1:
                if extra[0][1].get('quantity_scope')=='outside_declared_glazing_scope':
                    declared=observation.get('window_glazing_scope') or {}
                    if (declared.get('status')!='available' or extra[0][1].get('declaration_ref')!=declared.get('declaration_ref')
                            or material.get('material') not in declared.get('native_material_exclusions',[])
                            or material.get('material')==declared.get('material')):
                        gap('EXACT_NATIVE_GLAZING_EXCLUSION_PROVENANCE_REQUIRED');continue
                excluded.append({'material': deepcopy(material['material']),
                    'basis': ('explicit_single_pane_declaration_exclusion' if extra[0][1].get('quantity_scope')=='outside_declared_glazing_scope'
                        else 'explicit_native_non_glazing_subpart'), 'native_quantity': deepcopy(extra[0][1]),
                    'source_pointer': pointer + quantity_path + str(extra[0][0])})
                continue
        try:
            exact = portable_material_reference(payload, catalogue)
        except ValueError:
            if optional and optional_slot is None:
                unplaced.append('NATIVE_MATERIAL_RECORD_CARRIER_INVALID')
            else:
                gap('NATIVE_MATERIAL_RECORD_CARRIER_INVALID', optional_slot)
            continue
        if exact is None or exact.get('canonical_slot_id') not in required:
            if optional and optional_slot is None:
                unplaced.append('EXPLICIT_NATIVE_MATERIAL_RECORD_AND_SLOT_REQUIRED')
            else:
                gap('EXPLICIT_NATIVE_MATERIAL_RECORD_AND_SLOT_REQUIRED', optional_slot)
            continue
        candidates.append((mi, material, exact))
    absent = []
    if optional:
        # A closed native layer inventory can prove a layer was omitted. A
        # failed or unclassified capture cannot prove intentional absence.
        layer_ids = [row.get('material', {}).get('unique_id') if row.get('material') else None for row in layers]
        bound_ids = [(material.get('material') or {}).get('unique_id') for _, material, _ in candidates]
        complete = (uniform and not unplaced and all(layer_ids) and
                    len(layer_ids) == len(set(layer_ids)) and sorted(layer_ids) == sorted(uid for uid in bound_ids if uid)
                    and len(bound_ids) == len(layer_ids))
        absent = sorted(optional - declared_optional) if complete else []
        for sid in optional - declared_optional - set(absent):
            gap('OPTIONAL_NATIVE_LAYER_PRESENCE_UNRESOLVED', sid)
        for sid in set(required) - {row[2]['canonical_slot_id'] for row in candidates} - set(absent):
            for code in unplaced:
                gap(code, sid)
    slots = []
    for sid in required:
        if sid in absent:
            continue
        rows = [row for row in candidates if row[2]['canonical_slot_id'] == sid]
        if len(rows) != 1:
            gap('EXACT_NATIVE_SLOT_MATERIAL_AMBIGUOUS_OR_MISSING', sid);continue
        mi, material, exact = rows[0]
        identity = material['material'];uid = identity.get('unique_id')
        layer_rows = [(i, layer) for i, layer in enumerate(layers) if uid and layer.get('material') == identity]
        qrows = [(i, row) for i, row in enumerate(quantities) if uid and row.get('material') == identity]
        if len(qrows) != 1 or (category != 'window' and len(layer_rows) != 1):
            gap('EXACT_NATIVE_SLOT_QUANTITY_ATTRIBUTION_AMBIGUOUS_OR_MISSING', sid);continue
        qi, quantity = qrows[0]
        if quantity.get('grain') not in ('wall_material_aggregate', 'element_material_aggregate',
                'window_glazing_single_pane_declared_native_parameter','window_glazing_assembly_declared_native_parameter'):
            gap('NATIVE_MATERIAL_QUANTITY_GRAIN_UNSUPPORTED', sid);continue
        if quantity.get('native_layer_indices') is not None and category != 'window' and (
                quantity['native_layer_indices'] != [layer_rows[0][1]['native_index']]):
            gap('NATIVE_AGGREGATE_COVERS_OTHER_LAYERS', sid);continue
        li, layer = layer_rows[0] if layer_rows else (None, {})
        thickness = total if category == 'window' else _scalar(layer.get('width'), 'm',
            pointer + '/compound_structure/layers/' + str(li) + '/width', 'native_compound_layer_width', 'native_layer', allow_zero=True)
        needed = 'area' if category == 'window' else 'volume'
        amount = _scalar(quantity.get(needed), 'm2' if needed == 'area' else 'm3',
            pointer + quantity_path + str(qi) + '/' + needed, 'native_material_takeoff', quantity['grain'], allow_zero=True)
        # Assessment resolves the required quantity after reading the source unit.
        if check_default_quantity and amount['status'] != 'available':
            gap('EXACT_NATIVE_SLOT_' + needed.upper() + '_REQUIRED', sid)
        if thickness['status'] != 'available':
            gap('EXACT_NATIVE_SLOT_THICKNESS_REQUIRED', sid)
        if category == 'window' and quantity.get('quantity_scope') != 'window_glazing':
            gap('FORMAL_NATIVE_GLAZING_QUANTITY_SCOPE_REQUIRED', sid)
        if category == 'window' and any(formal.get(key, {}).get('material') != identity
                for key in glazing_fields):
            gap('FORMAL_NATIVE_GLAZING_FACTS_EXACT_MATERIAL_REQUIRED', sid)
        if quantity.get('grain') in ('window_glazing_single_pane_declared_native_parameter','window_glazing_assembly_declared_native_parameter'):
            assembly=quantity['grain']=='window_glazing_assembly_declared_native_parameter'
            area['basis']='user_declared_igu_native_parameter_net_plane_area' if assembly else 'user_declared_single_pane_native_parameter_glazing_plane_area'
            total['basis']='user_declared_igu_total_including_cavities' if assembly else 'user_declared_single_pane_native_parameter_thickness'
            proof=quantity.get('declaration_ref') or {};unsigned={k:v for k,v in proof.items() if k!='sha256'}
            from .execution_summary import glazing_current_material_binding
            current_binding=glazing_current_material_binding(proof,
                {k:exact[k] for k in ('permanent_id','record_version')})
            parameters=(('glazing_reference_area','area'),('glazing_assembly_thickness','assembly_thickness'),
                ('glazing_glass_material_thickness','glass_material_thickness')) if assembly else (
                ('glazing_reference_area','area'),('glazing_pane_thickness','pane_thickness'))
            if (category!='window' or assembly!=glazing_assembly
                    or (not current_binding and proof.get('schema_version')!=('mas-native-window-glazing-declaration/1.1' if assembly else 'mas-native-window-glazing-declaration/1.0'))
                    or proof.get('sha256')!=_digest(unsigned) or proof.get('material')!=identity
                    or proof.get('material_record_ref')!={k:exact[k] for k in ('permanent_id','record_version')}
                    or proof.get('native_owner')!=native
                    or proof.get('assembly_kind')!=('insulating_glass_unit' if assembly else 'single_material_single_pane')
                    or any(formal.get(key,{}).get('declaration_ref')!=proof
                        for key in glazing_fields)
                    or quantity.get('area')!=formal.get('glazing_reference_area')
                    or any({k:v for k,v in formal.get(field,{}).items()
                        if k not in ('scope','material','basis','declaration_ref')}!=proof.get('parameters',{}).get(parameter)
                        for field,parameter in parameters)):
                gap('EXACT_NATIVE_GLAZING_DECLARATION_PROVENANCE_REQUIRED',sid)
            if assembly:
                build_up=proof.get('build_up_mm')
                try:declared=json.loads(proof.get('parameters',{}).get('build_up_mm',{}).get('value',''))
                except ValueError:declared=None
                if (type(build_up) is not list or len(build_up) not in (3,5) or declared!=build_up
                        or any(type(v) not in (int,float) or not _positive(str(v)) for v in build_up)):
                    gap('EXACT_NATIVE_GLAZING_BUILD_UP_PROVENANCE_REQUIRED',sid)
                glass=_scalar(formal.get('glazing_glass_material_thickness'),'m',
                    pointer+'/formal_quantities/glazing_glass_material_thickness','native_glass_material_thickness','window_glazing')
                if (glass['status']!='available' or total['status']!='available'
                        or Decimal(total['lexeme'])<=Decimal(glass['lexeme'])):
                    gap('GLAZING_IGU_TOTAL_MUST_EXCEED_GLASS_MATERIAL_THICKNESS',sid)
            panel=proof.get('native_curtain_panel_scope')
            if panel is not None and (panel.get('panel')!=native
                    or panel.get('scope')!='declared_glazing_in_native_curtain_panel'
                    or panel.get('membership_source')!='CurtainGrid.GetPanelIds'
                    or panel.get('original_native_category_id')!=(obj.get('native_category') or {}).get('id')
                    or not (panel.get('host') or {}).get('unique_id')):
                gap('EXACT_NATIVE_CURTAIN_PANEL_GLAZING_SCOPE_REQUIRED',sid)
        quantity = deepcopy(quantity)
        quantity['mass'] = _bound_product_mass(observation, quantity, exact, layer, native)
        slots.append({'canonical_slot_id': sid, 'material': deepcopy(identity),
            'material_record_ref': exact, 'physical_binding': deepcopy(material['physical_binding']),
            'native_layer_index': layer.get('native_index'), 'native_quantity_index': qi,
            'native_quantity': deepcopy(quantity), 'thickness_si': deepcopy(thickness),
            'native_quantity_status': amount['quantity_status'],
            'native_pointer': pointer + quantity_path + str(qi),
            'physical_binding_pointer': '/objects/' + str(index) + '/material_bindings/' + str(mi) + '/physical_binding'})
    return {'schema_version': 'mas-component-optimization-native-input/1.0',
        'status': 'pending_evidence' if gaps else 'available', 'component_category': category,
        'component_instance_id': obj['instance_id'], 'accepted_model_ref': model_ref,
        'native_observation_sha256': _digest(observation),
        'native_observation_ref': {'accepted_model_ref': deepcopy(model_ref), 'json_pointer': pointer,
            'sha256': _digest(observation)}, 'reference_area': area, 'actual_total_thickness': total,
        'slots': slots, 'excluded_native_materials': excluded,
        **({'wall_structural_usage': deepcopy(observation['wall_structural_usage'])}
           if category in ('internal_wall', 'external_wall') and 'wall_structural_usage' in observation else {}),
        **({'mas_type_facts': deepcopy(observation['mas_type_facts'])} if observation.get('mas_type_facts') else {}),
        **({'not_applicable_slot_ids': absent} if optional else {}),
        'window_glazing_scope':deepcopy(observation.get('window_glazing_scope')) if category=='window' else None,
        'reason_codes': sorted({row['reason_code'] for row in gaps}), 'input_gaps': gaps}


def optimization_native_inputs(model, obj, catalogue):
    return _native_inputs(model, obj, catalogue)


def assessment_native_inputs(model, obj, catalogue):
    return _assessment_native_inputs(model, obj, catalogue)


def _assessment_native_inputs(model, obj, catalogue, *, verified_model_ref=None, object_index=None):
    value = _native_inputs(model, obj, catalogue, check_default_quantity=False,
                           verified_model_ref=verified_model_ref, object_index=object_index)
    value['schema_version'] = 'mas-component-assessment-native-input/1.0'
    return value
