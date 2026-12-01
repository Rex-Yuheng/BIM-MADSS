"""Canonical catalogue scope and external-wall adapter over actual R5 native reads."""
import copy
import hashlib
import json
import re
import uuid
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP, localcontext
from .canonical_identity import validate_active_payload, validate_catalogue, validate_identity


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False,
        separators=(",", ":"), allow_nan=False).encode("utf-8")).hexdigest()


def portable_material_reference(payload, catalogue=None):
    """Decode public portable ID/version metadata; no pool lookup or native write."""
    if type(payload) is not dict or 'material_record_ref' not in payload:
        return None
    required={'schema_version','schema_guid','kind','material_record_ref'}
    if not required<=set(payload) or set(payload)-required-{'canonical_slot_id'}:
        raise ValueError('PORTABLE_NATIVE_MATERIAL_REFERENCE_CLOSED_PAYLOAD_REQUIRED')
    if (payload['schema_version']!='mas-revit-library-binding/1.0' or
            payload['schema_guid']!='0ce0724a-f9c0-49c8-9593-349948735362' or payload['kind']!='material'):
        raise ValueError('PORTABLE_NATIVE_MATERIAL_REFERENCE_CARRIER_REQUIRED')
    ref=payload['material_record_ref']
    if type(ref) is not dict or set(ref)!={'permanent_id','record_version'} or any(
            type(ref[key]) is not str or not ref[key] or ref[key]!=ref[key].strip()
            or len(ref[key])>256 or '\x00' in ref[key] for key in ref):
        raise ValueError('PORTABLE_NATIVE_EXACT_MATERIAL_ID_VERSION_REQUIRED')
    result=copy.deepcopy(ref)
    if 'canonical_slot_id' in payload:
        slot=payload['canonical_slot_id']
        if type(slot) is not str or not slot or (catalogue is not None and
                slot not in {row['slot_id'] for row in catalogue['material_slots']}):
            raise ValueError('PORTABLE_NATIVE_DECLARED_SLOT_NOT_IN_SELECTED_CATALOGUE')
        result['canonical_slot_id']=slot
    return result


def native_source_matches(payload, binding):
    """Match only already selected source rows; names and internal package guesses never join."""
    ref=portable_material_reference(payload)
    if ref is None:
        return (binding.get('canonical_slot_id')==payload.get('canonical_slot_id') and
            binding.get('library_identity')==payload.get('library_identity') and
            binding.get('release_binding')==payload.get('release_binding'))
    record=binding.get('imported_record_ref') or {}
    return (record.get('permanent_id')==ref['permanent_id'] and record.get('record_version')==ref['record_version'] and
        ('canonical_slot_id' not in ref or binding.get('canonical_slot_id')==ref['canonical_slot_id']))


def required_slots(catalogue, component_category, *, not_applicable=()):
    validate_catalogue(catalogue)
    if component_category not in catalogue["main_components"]:
        raise ValueError("COMPONENT_CATEGORY_OUTSIDE_SELECTED_CATALOGUE")
    absent = set(not_applicable)
    if len(absent) != len(not_applicable) or not absent <= set(optional_slots(catalogue, component_category)):
        raise ValueError("ONLY_OPTIONAL_COMPONENT_SLOTS_CAN_BE_NOT_APPLICABLE")
    return [row["slot_id"] for row in catalogue["material_slots"]
            if row["main_component_id"] == component_category and row["slot_id"] not in absent]


def optional_slots(catalogue, component_category):
    return [row["slot_id"] for row in catalogue["material_slots"]
            if row["main_component_id"] == component_category and row.get("optional") is True]


def validate_selected_membership(rows, catalogue, component_category=None):
    """Validate the current admitted reader's members; never authorize a source read."""
    allowed = set(required_slots(catalogue, component_category)) if component_category else {
        row["slot_id"] for row in catalogue["material_slots"]}
    seen = set()
    for row in rows:
        slot = row["canonical_slot_id"]
        if slot not in allowed:
            raise ValueError("MEMBER_SLOT_OUTSIDE_SELECTED_COMPONENT")
        normal3=row.get('release_binding',{}).get('schema_version')=='mas-canonical-native-record-binding/1.1'
        if normal3:
            from .canonical_identity import validate_registered_application
            validate_registered_application(row,catalogue)
            key=json.dumps({'slot':slot,'identity':row['library_identity']},sort_keys=True)
        else:
            validate_identity(row["library_identity"], slot, catalogue)
            key = json.dumps(row["library_identity"], sort_keys=True)
        if key in seen:
            raise ValueError("DUPLICATE_CANONICAL_MEMBER_IDENTITY")
        seen.add(key)
    validate_active_payload(rows)
    return rows


def backend_factory(original_host, catalogue):
    class CanonicalWallBackend(original_host.RevitBackend):
        def verify_binding(self, plan):
            expected = required_slots(catalogue, plan["component_category"])
            if plan["component_category"] != "external_wall":
                raise ValueError("EXTERNAL_WALL_NATIVE_ADAPTER_CATEGORY_REQUIRED")
            current = self.inspect()
            target = {"document_unique_id": current["document"]["unique_id"],
                      "wall_unique_id": current["wall"]["unique_id"]}
            if target != plan["target"]:
                raise ValueError("CANONICAL_CAPTURE_NATIVE_TARGET_CHANGED")
            sources = validate_selected_membership(plan["source_bindings"], catalogue, "external_wall")
            layers = current["compound_structure"]["layers"]
            if len(layers) != len(expected):
                raise ValueError("NATIVE_COMPONENT_REQUIRED_SLOT_COVERAGE")
            slots, seen = [], set()
            for layer in layers:
                material = self.doc.GetElement(layer["material"]["unique_id"])
                if material is None or not isinstance(material, self.DB.Material):
                    raise ValueError("CANONICAL_NATIVE_LAYER_MATERIAL_REQUIRED")
                native = self._get(material)
                if type(native) is not dict or native.get("kind") != "material":
                    raise ValueError("CANONICAL_NATIVE_MATERIAL_BINDING_REQUIRED")
                portable=portable_material_reference(native,catalogue)
                if portable is None and native.get('release_binding',{}).get('schema_version')!='mas-canonical-native-record-binding/1.1':
                    validate_identity(native["library_identity"], native['canonical_slot_id'], catalogue)
                matches = [row for row in sources if native_source_matches(native,row)]
                slot = matches[0]['canonical_slot_id'] if len(matches)==1 else None
                if slot not in expected or slot in seen or len(matches) != 1:
                    raise ValueError("CANONICAL_NATIVE_SLOT_IDENTITY_SOURCE_AMBIGUOUS_OR_MISSING")
                source = matches[0]
                if not source.get("imported_record_ref") or not source.get("qualified_Use_ref"):
                    raise ValueError("CANONICAL_CAPTURE_IMPORTED_RECORD_AND_USE_REQUIRED")
                seen.add(slot)
                slots.append({"canonical_slot_id": slot, "native_layer_index": layer["native_index"],
                    "native_layer_id": layer["native_layer_id"], "material": self.identity(material),
                    "library_identity": copy.deepcopy(source["library_identity"]),
                    "release_binding": copy.deepcopy(source["release_binding"]),
                    "imported_record_ref": copy.deepcopy(source["imported_record_ref"]),
                    "source_profile_id": source["source_profile_id"],
                    "qualified_Use_ref": copy.deepcopy(source["qualified_Use_ref"]),
                    "current_slot_instance_id": "revit-slot-sha256:" + digest({**target,
                        "native_layer_id": layer["native_layer_id"], "canonical_slot_id": slot})})
            if seen != set(expected):
                raise ValueError("CANONICAL_NATIVE_REQUIRED_SLOT_COVERAGE")
            return {"kind": "canonical_native_wall_association", "target": target, "slots": slots}
    return CanonicalWallBackend


def capture_component(*, original_host, catalogue, plan, source_guard):
    category = plan["component_category"]
    required_slots(catalogue, category)
    if category != "external_wall":
        return {"status": "unsupported_native_geometry_adapter", "component_category": category,
                "required_slots": required_slots(catalogue, category), "model_writes": 0,
                "reason": "No qualified native adapter registered for this component category."}
    validate_active_payload(plan)
    source_guard(plan)
    backend = backend_factory(original_host, catalogue)(plan["target"])
    observation = backend.capture_observation(plan)
    source_guard(plan)
    semantic = copy.deepcopy(observation)
    semantic.pop("observed_at_utc", None)
    return {"schema_version": "mas-canonical-component-native-capture/1.0", "status": "OBSERVED_NOT_ADMITTED",
            "request_id": "canonical-capture-" + digest(semantic),
            "component_category": category, "catalogue_ref": copy.deepcopy(catalogue["selected_ref"]),
            "assessment_scope": copy.deepcopy(plan.get("assessment_scope")),
            "snapshot_identity": {"snapshot_id": "canonical-component-observation-sha256:" + digest(semantic),
                "semantic_observation_sha256": digest(semantic), "full_model_snapshot": False},
            "observation": observation, "effects": {"model_writes": 0, "Store_called": False,
                "ENV_called": False, "ECO_called": False, "LLM_called": False}}


def _declared(values):
    values=[value for value in values if value is not None and value!='']
    unique={str(value):value for value in values}
    return {'status':'available','value':next(iter(unique.values()))} if len(unique)==1 else {
        'status':'ambiguous' if unique else 'unknown','value':None}


def environment_metadata(datasets):
    return [dict(dataset_uuid={'status':'available','value':row['dataset_uuid']},
        dataset_version={'status':'available' if row.get('dataset_version') else 'unknown','value':row.get('dataset_version')},
        declared_unit=_declared(row.get('declared_units',[]))) for row in datasets]


def material_caption(metadata, *, permanent_id, fallback=None):
    """A source description can label a choice without inventing a material-name fact."""
    name=metadata['name']
    if name['status']=='available' and name['value']!=permanent_id:return name['value']
    designation=metadata.get('source_designation',{})
    if designation.get('status')=='available':return designation['value']
    if fallback and fallback not in (permanent_id,'Unknown material name','Unknown'):return fallback
    descriptions={text.strip().splitlines()[0] for text in metadata.get('source_descriptions',[]) if type(text) is str and text.strip()}
    return 'Source: '+next(iter(descriptions)) if len(descriptions)==1 else 'Unknown material name'




def _thickness_need(ok, code):
    if not ok:
        raise ValueError(code)


# These are typed operative Source paths in the actual direct/grouped wire
# shapes. Descriptions, grain size, reference density and nonexecuting quantity
# proposals are deliberately absent.
_THICKNESS_PATHS = (
    ('Source_board_thickness_mm',), ('Source_nominal_board_thickness_mm',),
    ('Source_declared_plate_thickness_mm',), ('thickness_mm_decimal',), ('thickness_mm',),
    ('declared_finished_layer_thickness_mm',),
    ('Source_declared_dimensions', 'Source_thickness_mm'),
    ('Source_technical', 'Source_nominal_gross_wall_thickness_mm'),
    ('Source_technical', 'Source_nominal_total_layer_thickness_mm'),
    ('Source_technical', 'Source_nominal_plaster_thickness_mm'),
    ('Source_technical', 'Source_total_service_thickness_mm'),
    ('Source_technical', 'Source_nominal_total_insulation_thickness_mm'),
    ('Source_technical', 'nominal_total_insulation_thickness_mm'),
    ('Source_technical', 'Source_named_product_total_insulation_thickness_mm'),
    ('Source_technical', 'nominal_masonry_thickness_mm'),
    ('Source_technical', 'Source_wall_thickness_mm'),
    ('Source_technical', 'source_nominal_thickness_mm'),
    ('Source_technical', 'source_named_insulation_thickness_mm'),
    ('Source_dimension_axes', 'named_product_or_total_insulation_thickness_mm'),
    ('declared_layout', 'nominal_total_thickness_mm'),
    ('nominal_masonry_wall_thickness_mm',), ('Source_nominal_layer_thickness_mm',),
    ('Source_nominal_total_service_thickness_mm',), ('source_nominal_thickness_mm',),
    ('nominal_thickness_mm',), ('wall_thickness_mm',), ('source_nominal_plate_thickness_mm',),
    ('Source_quantity_basis', 'nominal_thickness_mm'), ('source_native_technical', 'thickness_mm'),
    ('source_technical', 'thickness_mm'), ('technical', 'thickness_mm'),
    ('source_physical', 'technical', 'thickness_mm'),
    ('Source_nominal_wall_thickness_mm',),
    ('Source_technical', 'thickness_mm'), ('Source_technical', 'nominal_thickness_mm'),
    ('Source_technical', 'nominal_board_thickness_mm'),
    ('Source_technical', 'nominal_total_thickness_mm'),
    ('source_quantity_basis', 'source_native_board_area_and_nominal_thickness', 'board_thickness_mm'),
    ('Source_own_reviewed_application_thickness_mm',), ('thickness', 'exact_mm'),
    ('Source_technical', 'Source_nominal_plate_thickness_mm'),
    ('Source_technical', 'Source_declared_plate_thickness_mm'),
    ('Source_technical', 'source_plate_thickness_mm'),
    ('Source_technical', 'deck_thickness_mm'),
)


def source_glazing_specification(physical):
    """Read declared pane/cavity geometry; it grants no solid-volume conversion."""
    if 'qualified_facts' in physical:
        from ..qualified_facts import validate_material_facts
        values = validate_material_facts(physical['qualified_facts'])['values']
        panes, cavities = values.get('glazing_pane_thicknesses'), values.get('glazing_cavity_thicknesses')
        if panes is None or cavities is None:
            return None
        _thickness_need(panes['unit'] == cavities['unit'] == 'mm'
                        and type(panes['value']) is type(cavities['value']) is list
                        and len(panes['value']) == len(cavities['value']) + 1,
                        'EXPLICIT_IGU_PANE_CAVITY_BUILD_UP_REQUIRED')
        p, c = [Decimal(v) for v in panes['value']], [Decimal(v) for v in cavities['value']]
        _thickness_need(len(p) in (2, 3) and all(v > 0 for v in p + c),
                        'POSITIVE_IGU_PANE_CAVITY_DIMENSIONS_REQUIRED')
        return {'total_thickness_mm': str(sum(p + c)), 'pane_thicknesses_mm': [str(v) for v in p],
            'cavity_thicknesses_mm': [str(v) for v in c],
            'source_pointers': ['/qualified_facts/values/' + k for k in ('glazing_pane_thicknesses', 'glazing_cavity_thicknesses')],
            'quantity_derivation_permission_created': False}
    if physical.get('glazing_only_not_whole_window') is not True:
        return None
    technical = physical.get('Source_technical') or {}
    literals = []
    for pointer, value in (
        ('/Source_technical/declared_IGU/whole_IGU_build_up', (technical.get('declared_IGU') or {}).get('whole_IGU_build_up')),
        ('/Source_technical/glazing_build_up_literal', technical.get('glazing_build_up_literal')),
    ):
        if value is not None: literals.append((pointer, value))
    for i, fact in enumerate(technical.get('facts', [])):
        if (fact.get('field') == 'Verglasungsaufbau' and fact.get('object_scope') == 'Verglasungsaufbau'
                and fact.get('source_reported') is True and fact.get('value') is not None):
            literals.append(('/Source_technical/facts/' + str(i) + '/value', fact['value']))
    if not literals:
        return None
    sequences = []
    for _, value in literals:
        _thickness_need(type(value) is str and re.fullmatch(r'\s*\d+(?:[.,]\d+)?(?:\s*[+/]\s*\d+(?:[.,]\d+)?){2,4}\s*', value),
                        'EXPLICIT_IGU_PANE_CAVITY_BUILD_UP_REQUIRED')
        values = tuple(Decimal(part.strip().replace(',', '.')) for part in re.split(r'[+/]', value))
        _thickness_need(len(values) in (3, 5) and all(v > 0 for v in values), 'POSITIVE_IGU_PANE_CAVITY_DIMENSIONS_REQUIRED')
        sequences.append(values)
    _thickness_need(len(set(sequences)) == 1, 'AMBIGUOUS_SOURCE_THICKNESS')
    values = sequences[0]
    total = sum(values)
    typed = technical.get('nominal_total_IGU_thickness_including_cavities_mm')
    _thickness_need(typed is None or Decimal(str(typed)) == total, 'AMBIGUOUS_SOURCE_THICKNESS')
    return {'total_thickness_mm': str(total), 'pane_thicknesses_mm': [str(v) for v in values[::2]],
        'cavity_thicknesses_mm': [str(v) for v in values[1::2]],
        'source_pointers': [p for p, _ in literals], 'quantity_derivation_permission_created': False}


def source_thickness(physical):
    if 'qualified_facts' in physical:
        from ..qualified_facts import validate_material_facts
        values = validate_material_facts(physical['qualified_facts'])['values']
        dimensions = {k: values[k] for k in ('nominal_thickness', 'minimum_thickness', 'maximum_thickness') if k in values}
        _thickness_need(all(v['unit'] == 'mm' and type(v['value']) is str and Decimal(v['value']) >= 0
                            for v in dimensions.values()), 'FINITE_TYPED_SOURCE_THICKNESS_REQUIRED')
        nominal = dimensions.get('nominal_thickness')
        low, high = dimensions.get('minimum_thickness'), dimensions.get('maximum_thickness')
        # A source may state only a lower bound (e.g. 'Dicke > 50 mm'): an open range (owner rule 2026-11-23).
        _thickness_need(high is None or low is not None, 'FINITE_SOURCE_THICKNESS_BOUNDS_REQUIRED')
        if low is not None:
            _thickness_need(high is None or Decimal(low['value']) <= Decimal(high['value']), 'FINITE_SOURCE_THICKNESS_BOUNDS_REQUIRED')
            _thickness_need(nominal is None or (Decimal(low['value']) <= Decimal(nominal['value'])
                            and (high is None or Decimal(nominal['value']) <= Decimal(high['value']))),
                            'AMBIGUOUS_SOURCE_THICKNESS')
        if nominal is not None:
            return {'label': 'Thickness', 'value': nominal['value'], 'original_display_format': {'unit': 'mm'},
                'source_pointers': ['/qualified_facts/values/nominal_thickness'], 'quantity_derivation_permission_created': False}
        if low is not None:
            return {'label': 'Thickness', 'value': None, 'minimum_value_mm': low['value'],
                'maximum_value_mm': high['value'] if high is not None else None,
                'original_display_format': {'unit': 'mm'},
                'source_pointers': ['/qualified_facts/values/' + k for k in ('minimum_thickness', 'maximum_thickness')
                                    if k in dimensions],
                'quantity_derivation_permission_created': False}
        glazing = source_glazing_specification(physical)
        if glazing:
            return {'label': 'Thickness', 'value': glazing['total_thickness_mm'], 'original_display_format': {'unit': 'mm'},
                'source_pointers': glazing['source_pointers'], 'quantity_derivation_permission_created': False}
        return None
    rows = [row for row in physical.get('reviewed_basic_information', []) if row.get('label') == 'Thickness' and row.get('section') is not True]
    _thickness_need(len(rows) <= 1, 'AMBIGUOUS_SOURCE_THICKNESS')
    reviewed = copy.deepcopy(rows[0]) if rows else None
    if reviewed is not None and (reviewed.get('value') is None or 'mm' not in str(reviewed.get('original_display_format'))):
        return None
    matches = [('/reviewed_basic_information/0/value', reviewed['value'])] if reviewed is not None else []
    glazing = source_glazing_specification(physical)
    if glazing:
        matches.extend((p, glazing['total_thickness_mm']) for p in glazing['source_pointers'])
    layers = (physical.get('Source_technical') or {}).get('primary_layers')
    if type(layers) is list and len(layers) == 1 and layers[0].get('source_thickness_mm') is not None:
        value = layers[0]['source_thickness_mm']
        _thickness_need(type(value) in (int, float, str) and Decimal(str(value)).is_finite()
                        and Decimal(str(value)) > 0, 'FINITE_TYPED_SOURCE_THICKNESS_REQUIRED')
        matches.append(('/Source_technical/primary_layers/0/source_thickness_mm', value))
    board = physical.get('Source_nominal_total_board_thickness_derivation')
    if type(board) is dict and board.get('kind') == 'source_nominal_geometric_derivation_only_not_ENV_dose_or_actual_quantity':
        count, plate = physical.get('Source_explicit_layer_count'), physical.get('Source_plate_thickness_mm')
        _thickness_need(type(count) is int and count > 0 and type(plate) in (int, float, str)
                        and Decimal(str(plate)).is_finite() and Decimal(str(plate)) > 0,
                        'EXPLICIT_BOARD_LAYER_SPECIFICATION_REQUIRED')
        _thickness_need(Decimal(str(board.get('value_mm'))) == count * Decimal(str(plate)), 'AMBIGUOUS_SOURCE_THICKNESS')
        matches.append(('/Source_nominal_total_board_thickness_derivation/value_mm', board['value_mm']))
    for parent, count_key, plate_key in (
        ('Source_declared_dimensions', 'Source_board_layers', 'Source_board_thickness_mm'),
        ('Source_operative_technical', 'layer_count', 'board_thickness_mm'),
    ):
        declaration = physical.get(parent) or {}
        count, plate = declaration.get(count_key), declaration.get(plate_key)
        if count is not None and plate is not None:
            _thickness_need(type(count) is int and count > 0 and type(plate) in (int, float, str)
                and Decimal(str(plate)).is_finite() and Decimal(str(plate)) > 0,
                'EXPLICIT_BOARD_LAYER_SPECIFICATION_REQUIRED')
            matches.append(('/' + parent + '/' + plate_key, str(count * Decimal(str(plate)))))
    facts = (physical.get('Source_technical') or {}).get('facts', [])
    board_counts, board_plates = [], []
    for index, fact in enumerate(facts):
        if type(fact) is not dict or fact.get('source_reported') is False or fact.get('comparator') not in (None, 'exact'):
            continue
        pointer = '/Source_technical/facts/' + str(index) + '/value'
        if fact.get('field') == fact.get('object_scope') == 'Anzahl Plattenlagen' and fact.get('value') is not None:
            match = re.fullmatch(r'([1-9][0-9]*)-lagig', str(fact['value']))
            if match: board_counts.append((pointer, int(match.group(1))))
        if fact.get('field') == 'thickness_mm' and fact.get('object_scope') == 'Dicke Platte' and fact.get('unit') == 'mm':
            value = fact.get('value')
            if value is not None:
                _thickness_need(type(value) in (int, float, str) and Decimal(str(value)).is_finite()
                    and Decimal(str(value)) > 0, 'FINITE_TYPED_SOURCE_THICKNESS_REQUIRED')
                board_plates.append((pointer, Decimal(str(value))))
    if board_counts and board_plates:
        _thickness_need(len({v for _, v in board_counts}) == len({v for _, v in board_plates}) == 1,
                        'AMBIGUOUS_SOURCE_THICKNESS')
        total = str(board_counts[0][1] * board_plates[0][1])
        matches.extend((p, total) for p, _ in board_counts + board_plates)
    literal_bounds = []
    for path in _THICKNESS_PATHS:
        value = physical
        for key in path:
            value = value.get(key) if type(value) is dict else None
        if path == ('Source_technical', 'thickness_mm') and type(value) is dict and 'literal' in value:
            value = value['literal']
            if type(value) is dict and set(value) >= {'minimum', 'maximum'}:
                low, high = Decimal(str(value['minimum'])), Decimal(str(value['maximum']))
                _thickness_need(low.is_finite() and high.is_finite() and 0 <= low <= high, 'FINITE_SOURCE_THICKNESS_BOUNDS_REQUIRED')
                literal_bounds.append((low, high, '/Source_technical/thickness_mm/literal'))
                continue
        if value is not None:
            _thickness_need(type(value) in (int, float, str) and Decimal(str(value)).is_finite(), 'FINITE_TYPED_SOURCE_THICKNESS_REQUIRED')
            if path in (('Source_technical', 'source_plate_thickness_mm'), ('Source_technical', 'Source_declared_plate_thickness_mm')):
                technical = physical['Source_technical']
                counts = [technical[k] for k in ('source_declared_layer_count', 'Source_declared_layer_count') if technical.get(k) is not None]
                if counts:
                    _thickness_need(all(type(n) is int and n > 0 for n in counts) and len(set(counts)) == 1,
                                    'EXPLICIT_BOARD_LAYER_SPECIFICATION_REQUIRED')
                    value = str(counts[0] * Decimal(str(value)))
            matches.append(('/' + '/'.join(path), value))
    for path in (('Source_nominal_wall_thickness_cm',), ('Source_thickness_cm',), ('Source_technical','nominal_thickness_cm')):
        value=physical
        for key in path:
            value=value.get(key) if type(value) is dict else None
        if value is not None:
            _thickness_need(type(value) in (int,float,str) and Decimal(str(value)).is_finite(), 'FINITE_TYPED_SOURCE_THICKNESS_REQUIRED')
            matches.append(('/'+'/'.join(path),str(Decimal(str(value))*10)))
    fact_bounds = []
    for index,fact in enumerate(facts):
        if type(fact) is not dict:continue
        if fact.get('field') == 'thickness_mm':
            if (fact.get('comparator') == 'range' and fact.get('source_reported') is True
                    and fact.get('object_scope') in ('Schichtdicke Putz', 'Schichtdicke Putz gesamt')
                    and fact.get('unit') == 'mm'):
                value = fact.get('value')
                _thickness_need(type(value) is dict and set(value) >= {'minimum', 'maximum'}, 'FINITE_SOURCE_THICKNESS_BOUNDS_REQUIRED')
                low, high = Decimal(str(value['minimum'])), Decimal(str(value['maximum']))
                _thickness_need(low.is_finite() and high.is_finite() and 0 <= low <= high, 'FINITE_SOURCE_THICKNESS_BOUNDS_REQUIRED')
                fact_bounds.append((low, high, '/Source_technical/facts/' + str(index) + '/value'))
                continue
            if fact.get('comparator') != 'exact' or fact.get('source_reported') is not True:continue
            if fact.get('object_scope') not in ('Schichtdicke Putz', 'Schichtdicke Putz gesamt', 'Dicke Werkstoff'):continue
        elif fact.get('field') != 'nominal_thickness_mm':continue
        value=fact.get('value')
        if value is None:continue
        unit_scale={'mm':Decimal(1),'cm':Decimal(10)}
        _thickness_need(fact.get('unit') in unit_scale and type(value) in (int,float,str)
            and Decimal(str(value)).is_finite(), 'FINITE_TYPED_SOURCE_THICKNESS_REQUIRED')
        if fact['unit']=='cm':value=str(Decimal(str(value))*unit_scale['cm'])
        if fact.get('normalized_value') is not None:
            normalized=fact['normalized_value']
            _thickness_need(fact.get('normalized_unit')=='mm' and type(normalized) in (int,float,str)
                and Decimal(str(normalized)).is_finite() and Decimal(str(normalized))==Decimal(str(value)),
                'AMBIGUOUS_SOURCE_THICKNESS')
        matches.append(('/Source_technical/facts/'+str(index)+'/value',value))
    bounds = literal_bounds
    value = physical.get('thickness')
    if type(value) is dict and set(value) >= {'minimum_mm', 'maximum_mm'}:
        low, high = Decimal(str(value['minimum_mm'])), Decimal(str(value['maximum_mm']))
        _thickness_need(low.is_finite() and high.is_finite() and 0 <= low <= high, 'FINITE_SOURCE_THICKNESS_BOUNDS_REQUIRED')
        bounds.append((low, high, '/thickness'))
    for path in (('source_technical', 'thickness_range_mm'), ('Source_technical', 'thickness_range_mm'), ('technical', 'thickness_range_mm'),
            ('Source_operative_technical', 'thickness_mm'),
            ('Source_technical', 'Source_nominal_plaster_thickness_range_mm'),
            ('operative_original_technical_observation', 'Source_thickness_range_mm_original')):
        value = physical
        for key in path:
            value = value.get(key) if type(value) is dict else None
        if type(value) is dict and set(value) >= {'minimum', 'maximum'}:
            low, high = Decimal(str(value['minimum'])), Decimal(str(value['maximum']))
            _thickness_need(low.is_finite() and high.is_finite() and 0 <= low <= high, 'FINITE_SOURCE_THICKNESS_BOUNDS_REQUIRED')
            bounds.append((low, high, '/' + '/'.join(path)))
    bounds.extend(fact_bounds)
    if bounds and matches:
        _thickness_need(all(low == high == Decimal(str(value)) for low, high, _ in bounds for _, value in matches),
             'AMBIGUOUS_SOURCE_THICKNESS')
    if not matches:
        if not bounds:
            return None
        _thickness_need(len({(low, high) for low, high, _ in bounds}) == 1, 'AMBIGUOUS_SOURCE_THICKNESS')
        low, high, _ = bounds[0]
        return {'label': 'Thickness', 'value': None, 'minimum_value_mm': str(low), 'maximum_value_mm': str(high),
            'original_display_format': {'unit': 'mm'}, 'source_pointers': [path for _, _, path in bounds],
            'quantity_derivation_permission_created': False}
    _thickness_need(len({Decimal(str(value)) for _, value in matches}) == 1, 'AMBIGUOUS_SOURCE_THICKNESS')
    if reviewed is not None:
        return reviewed
    return {'label': 'Thickness', 'value': matches[0][1], 'original_display_format': {'unit': 'mm'},
        'source_pointers': [path for path, _ in matches] + [path for _, _, path in bounds], 'quantity_derivation_permission_created': False}


def material_metadata(*, physical_fields, data=None, environment_datasets=()):
    """Presentation of declared normalized facts only; never derive product quantities."""
    data=data or {};physical=[row['value'] for row in physical_fields if row.get('availability')=='present' and type(row.get('value')) is dict]
    nodes=[];basic=[]
    for value in physical:
        nodes.append(value)
        for key in ('source_basic','Source_basic','source_native_basic','source_physical','own_C_source_facts_verified_verbatim','own_C_verified_Source_projection_verbatim'):
            if type(value.get(key)) is dict:nodes.append(value[key])
        basic.extend(value.get('reviewed_basic_information',[]))
    technical=[]
    for value in nodes:
        if type(value.get('technical')) is dict:technical.append(value['technical'])
        if type(value.get('source_technical')) is dict:technical.append(value['source_technical'])
        if type(value.get('Source_technical')) is dict:technical.append(value['Source_technical'])
        if type(value.get('source_native_technical')) is dict:technical.append(value['source_native_technical'])
    names=[]
    for key in ('name_en','name_de','name','display_name'):
        if type(data.get(key)) is str and data[key]:names=[data[key]];break
    if not names:
        for label in ('Original German material name','Material name'):
            names=[row.get('value') for row in basic if row.get('label')==label and row.get('section') is not True]
            if names:break
    if not names:
        names=[node[key] for node in nodes for key in ('name_de','name','Source_name_de','source_name_de') if type(node.get(key)) is str and node[key]]
    # Explicit presentation fields only: never search constituent records or EPD prose.
    if not names:
        for key in ('display_name_en', 'display_name_de'):
            names=[node[key] for node in nodes if type(node.get(key)) is str and node[key].strip()]
            if names:break
    thickness=[];thickness_errors=[]
    for value in physical:
        try:specification=source_thickness(value)
        except (ValueError, InvalidOperation) as error:
            thickness_errors.append('NONNUMERIC_SOURCE_THICKNESS' if isinstance(error, InvalidOperation) else str(error));continue
        if specification and specification.get('value') is not None:
            thickness.append(specification['value'])
    parsed=[]
    for value in thickness:
        try:number=Decimal(str(value))
        except InvalidOperation:continue
        if number.is_finite() and number>=0:parsed.append(format(number.normalize(),'f'))
    amount=_declared(parsed)
    if thickness_errors:
        amount={'status':'ambiguous' if 'AMBIGUOUS_SOURCE_THICKNESS' in thickness_errors else 'unknown',
            'value':None,'reason_codes':list(dict.fromkeys(thickness_errors))}
    if amount['status']=='available':
        number=Decimal(amount['value'])
        with localcontext() as context:
            context.prec=max(40,len(number.as_tuple().digits)+abs(number.as_tuple().exponent)+8)
            amount['display_value']=format(number.quantize(Decimal('0.01'),rounding=ROUND_HALF_UP),'.2f')
        amount['unit']='mm'
    specs=[]
    for key,label,unit in (('density_kg_m3','Density','kg/m3'),('thermal_conductivity_w_mk','Thermal conductivity','W/(m K)'),
            ('fire_class','Fire class',None),('material_family','Material family',None)):
        fact=_declared([node.get(key) for node in [*nodes,*technical]])
        specs.append({'label':label,**fact,'unit':unit})
    source_rows=[row for node in nodes for row in node.get('source_native_technical',[]) if type(row) is dict]
    for source_label,label in (('Material','Material'),('WLG','Thermal conductivity class'),('Bezeichnung','Source designation'),
            ('Brandverhalten DIN EN 13501','Reaction to fire')):
        fact=_declared([row.get('value') for row in source_rows if row.get('field')==source_label])
        if fact['status']!='unknown':specs.append({'label':label,**fact,'unit':None})
    units=[row.get('value') for row in basic if row.get('label') in ('Declared unit','Reference unit') and row.get('section') is not True]
    units.extend(node.get('quantity_basis',{}).get('native_unit') for node in technical)
    environments=environment_metadata(environment_datasets)
    if not environments:
        uuids=[row.get('value') for row in basic if row.get('label')=='ÖKOBAUDAT UUID' and row.get('section') is not True]
        for value in dict.fromkeys(value for value in uuids if type(value) is str):
            try:valid=str(uuid.UUID(value))==value.lower()
            except ValueError:valid=False
            if valid:environments.append({'dataset_uuid':{'status':'available','value':value},
                'dataset_version':{'status':'unknown','value':None},'declared_unit':{'status':'unknown','value':None}})
    designation_rows=source_rows+[row for node in nodes for row in node.get('source_facts',[])
        if type(row) is dict and row.get('source_reported') is True and row.get('source_placeholder') is not True]
    designations=[row.get('value') for row in designation_rows if row.get('field')=='Bezeichnung']
    if not any(value is not None and value!='' for value in designations):
        designations=[node[key] for node in nodes for key in ('Source_title_de','source_title_de','source_title_native')
            if type(node.get(key)) is str and node[key].strip()]
    if not designations:
        # A declared assembly family labels the assembly, never one constituent's title.
        designations=[node[key] for node in nodes for key in ('Source_material_family','material_family')
            if type(node.get(key)) is str and node[key].strip()]
    return {'name':_declared(names),'source_designation':_declared(designations),
        'registered_thickness':amount,'environment_datasets':environments,
        'environment_status':'available' if environments else 'unknown','declared_unit':_declared(units),
        'specifications':specs,'source_descriptions':list(dict.fromkeys(node[key] for node in nodes
            for key in ('source_service_description_de','Source_service_description_de','description_de','source_description_de','physical_source_description')
            if type(node.get(key)) is str and node[key].strip())), 'metadata_only':True}


