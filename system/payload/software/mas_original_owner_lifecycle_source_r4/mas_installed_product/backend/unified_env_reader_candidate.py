"""MAS-owned lifecycle DTO adapter, ordinary Source only; no admission or IO."""
from __future__ import annotations

import copy
import hashlib
import json
from decimal import Decimal
from pathlib import Path

from jsonschema import Draft202012Validator
from . import env_r3_quantity_adapter as quantity_adapter
from .shared_env_evaluator_candidate import canonical, digest, seal, validate_context, verify
from .shared_env_entries_candidate import FOUR_MODULE_SCOPE_ID
from .unified_native_source_assembler_candidate import verify_native_object_candidate
from .shared_source_exception_reader_candidate import inspect_shared_source_exception_candidate

SCHEMA_ID = 'mas-unified-env-supplement/0.3-source-candidate'


class UnifiedReaderRefusal(ValueError):
    def __init__(self, code):
        self.code = code
        super().__init__(code)


def need(ok, code):
    if not ok:
        raise UnifiedReaderRefusal(code)


def _pairs(items):
    result = {}
    for key, value in items:
        need(key not in result, 'DUPLICATE_JSON_KEY')
        result[key] = value
    return result


def _invalid(token):
    raise UnifiedReaderRefusal('NONFINITE_JSON_TOKEN')


def parse(raw):
    need(type(raw) is bytes and bool(raw), 'ORIGINAL_BYTES_REQUIRED')
    # Original scientific decimal lexemes are retained as strings for JSON DATA.
    return json.loads(raw, object_pairs_hook=_pairs, parse_float=str, parse_constant=_invalid)


def _json_numbers(value):
    if isinstance(value, Decimal):
        return str(value)
    if type(value) is dict:
        return {key: _json_numbers(item) for key, item in value.items()}
    if type(value) in (list, tuple):
        return [_json_numbers(item) for item in value]
    return value


def _original_snapshot_binding(original,profile,rows,roles):
    token=original.get('raw_snapshot_sha256')
    need(type(token) is str and len(token)==64 and all(c in '0123456789abcdef' for c in token),
         'ORIGINAL_RAW_SNAPSHOT_SHA_REQUIRED')
    ref=original.get('bim')
    need(type(ref) is dict and ref.get('role')=='snapshot' and ref.get('sha256')==token,
         'ORIGINAL_BIM_RAW_SNAPSHOT_JOIN')
    quantity_adapter._resolve(ref,rows,roles,'original_bim_snapshot')
    need(profile.get('case_id')==original.get('case_id') and profile.get('snapshot_id')=='sha256:'+token,
         'ORIGINAL_CASE_SNAPSHOT_CONTENT_ID_JOIN')
    return {'snapshot_id':'sha256:'+token,'original_bim_ref':copy.deepcopy(ref),
            'identity_kind':'exact_original_assessment_snapshot_content_sha256'}


def _identity_source(instance,binding,q,snapshot,rows,roles):
    identity=binding['identity_source'];ref=identity['source_ref']
    if identity['kind']=='quantity_snapshot_inline':
        need(ref==q['source_quantity']['snapshot_ref'],'INLINE_IDENTITY_SOURCE_SNAPSHOT_JOIN')
        return snapshot
    need(identity['kind']=='original_instance_mapping_quantity','EXPLICIT_IDENTITY_SOURCE_KIND_REQUIRED')
    mapping=instance.get('mapping_review_ref',{})
    need(ref==mapping.get('original_quantity_ref') and ref.get('role')=='source_preimage' and
         mapping.get('representation_ref')==q['source_quantity']['snapshot_ref'],
         'ORIGINAL_MAPPING_QUANTITY_IDENTITY_SOURCE_JOIN')
    raw=quantity_adapter._resolve(ref,rows,roles,'original_identity_quantity')
    source=parse(raw);pointer=identity['representation_record_pointer']
    need(pointer==mapping.get('representation_pointer') and
         binding['quantity_binding']['source_quantity_binding']==mapping.get('source_quantity_binding'),
         'ORIGINAL_MAPPING_IDENTITY_QUANTITY_POINTER_JOIN')
    record=quantity_adapter._pointer(snapshot,pointer,'identity_representation_record')
    native=record['native_origin']
    need(record.get('quantity_grain')=='wall_material_aggregate' and
         native.get('quantity_ref')=={'bytes':ref['bytes'],'sha256':ref['sha256']},
         'IDENTITY_NATIVE_ORIGIN_EXACT_QUANTITY_JOIN')
    needed={name:pointer+'/source_quantity/'+suffix for name,suffix in (
        ('value_pointer','value'),('machine_unit_pointer','machine_unit'),('occurrence_id_pointer','occurrence_id'))}
    need(binding['quantity_binding']['source_quantity_binding']==needed,
         'IDENTITY_AND_QUANTITY_SAME_REPRESENTATION_RECORD')
    material_pointer=native['material_identity_pointer']
    need(material_pointer.endswith('/material'),'NATIVE_AGGREGATE_MATERIAL_POINTER_REQUIRED')
    aggregate=material_pointer[:-len('/material')]
    need(native['value_pointer']==aggregate+'/volume/conversion/converted_value' and
         native['machine_unit_pointer']==aggregate+'/volume/conversion/destination_unit_label' and
         binding['identity_pointers']=={'document_id':'/document/project_information_unique_id',
             'element_id':'/wall/wall/unique_id','material_id':material_pointer+'/unique_id'},
         'NATIVE_IDENTITY_AND_VOLUME_SAME_AGGREGATE')
    actual_value=quantity_adapter._pointer(source,native['value_pointer'],'native_identity_volume')
    actual_unit=quantity_adapter._pointer(source,native['machine_unit_pointer'],'native_identity_unit')
    need(Decimal(str(actual_value))==Decimal(str(q['source_quantity']['value'])) and
         actual_unit==q['source_quantity']['machine_unit'],'NATIVE_IDENTITY_QUANTITY_VALUE_UNIT_JOIN')
    return source


def read_unified_env_inputs_candidate(*, original_input_raw, supplement_raw,
                                     evidence_items, item_roles):
    """Join unchanged original R3 quantities to explicit lifecycle evidence.

    Uses exact Source39 to replay native quantities/reference flow. Original raw
    references and aggregate grain survive; no source evidence is made here.
    Schema validation is structural DATA validation, never owner authentication.
    """
    original = parse(original_input_raw)
    # Supplement hashes are JSON-value hashes; unlike original source tokens,
    # its ordinary JSON numbers must retain their canonical numeric type.
    supplement = json.loads(supplement_raw, object_pairs_hook=_pairs, parse_constant=_invalid)
    schema = json.loads(Path(__file__).with_name('unified_env_supplement.schema.json').read_bytes())
    errors = list(Draft202012Validator(schema).iter_errors(supplement))
    need(not errors, 'UNIFIED_SUPPLEMENT_SCHEMA_REQUIRED')
    need(supplement['scope_id'] == FOUR_MODULE_SCOPE_ID, 'NO_LEGACY_A1A3_SCOPE')
    need(supplement['original_input'] == {'bytes': len(original_input_raw),
         'sha256': hashlib.sha256(original_input_raw).hexdigest()}, 'ORIGINAL_INPUT_PIN_MISMATCH')
    need(original.get('schema_version') == 'mas-first-wall-scientific-input/0.2-source-proposed'
         and original.get('mode_id') == 'material_mode', 'EXACT_ORIGINAL_MATERIAL_INPUT_REQUIRED')
    profile = copy.deepcopy(supplement['profile'])
    validate_context(profile)
    need(profile.get('assessment_grain') == 'per_instance_wall_material_aggregate'
         and profile.get('quantity_method') == 'native_volume_times_intensity',
         'ORIGINAL_AGGREGATE_NATIVE_VOLUME_REQUIRED')
    instances = original.get('instances')
    need(type(instances) is list and bool(instances), 'ORIGINAL_INSTANCES_REQUIRED')
    ids = [item.get('slot_instance_id') for item in instances]
    need(len(ids) == len(set(ids)), 'ORIGINAL_INSTANCE_DUPLICATE')
    selected=supplement.get('selected_slot_instance_ids',ids)
    need(type(selected) is list and bool(selected) and len(selected)==len(set(selected)) and
         selected==[sid for sid in ids if sid in selected],'EXACT_ORDERED_ORIGINAL_INSTANCE_SELECTION')
    selection={'kind':'explicit_subset' if 'selected_slot_instance_ids' in supplement else 'all_original_instances',
        'selected_slot_instance_ids':copy.deepcopy(selected),'selected_original_indices':[ids.index(sid) for sid in selected],
        'unselected_original_slot_instance_ids':[sid for sid in ids if sid not in selected],
        'whole_wall_claim':False}
    bindings = supplement['bindings']
    need([item['slot_instance_id'] for item in bindings] == selected, 'EXACT_ORDERED_INSTANCE_BINDINGS_REQUIRED')
    raw_rows, roles = quantity_adapter._raw_map(evidence_items, item_roles)
    snapshot_binding=_original_snapshot_binding(original,profile,raw_rows,roles)
    objects, source_joins = [], []
    for binding in bindings:
        index=ids.index(binding['slot_instance_id']);instance=instances[index]
        pointer = '/instances/' + str(index) + '/quantity_reconciliation'
        q = instance['quantity_reconciliation']
        need(q['interpretation']['reference_grain'] == 'wall_material_aggregate' and
             q['source_quantity']['interpretation']['reference_grain'] == 'wall_material_aggregate',
             'ORIGINAL_GRAIN_CANNOT_BE_RELABELLED')
        need(q['conversion_route'] == 'identity' and q['source_quantity']['machine_unit'] == 'm3',
             'ORIGINAL_NATIVE_VOLUME_REQUIRED')
        adapted = quantity_adapter.adapt_r3_quantity_reconciliation_source_proposed(
            input_raw=original_input_raw, input_bytes=len(original_input_raw),
            input_sha256=hashlib.sha256(original_input_raw).hexdigest(), quantity_pointer=pointer,
            expected_quantity_schema_version=binding['quantity_binding']['expected_quantity_schema_version'],
            evidence_items=evidence_items, item_roles=item_roles, converted_quantity_unit='m3',
            source_quantity_binding=binding['quantity_binding']['source_quantity_binding'],
            reference_flow_binding=binding['quantity_binding']['reference_flow_binding'], parameter_bindings=())
        need(adapted['original_input_raw'] is original_input_raw and
             adapted['original_evidence_items'] is evidence_items, 'ORIGINAL_QUANTITY_CUSTODY_JOIN')
        obj = copy.deepcopy(binding['object'])
        verify(obj, 'object_sha256')
        guard=binding['native_source_guard']
        need(guard['permanent_material_id']==instance.get('object_identity',{}).get('permanent_object_id'),
             'NATIVE_ORIGINAL_PERMANENT_MATERIAL_JOIN')
        native_join=verify_native_object_candidate(obj=obj,guard=guard,evidence_items=evidence_items,item_roles=item_roles)
        # Noncurrent two-plaster policy is inspected only at its affected seam.
        # No old Path A policy, accepted bool, or candidate presence grants use.
        exception_facts=inspect_shared_source_exception_candidate(
            instance=instance,workflow_path=supplement['workflow_path'],profile=profile,
            obj=obj,raw_by_key=raw_rows)
        need(exception_facts['status'] in ('not_applicable','source_facts_compatible_not_current'),
             'SHARED_SOURCE_EXCEPTION_UNAVAILABLE:'+exception_facts.get('reason','unknown'))
        original_source=instance.get('source_identity')
        if original_source is not None:
            native_source=obj['factors']['A1-A3']['native_source_binding']['validated_native_factor']['source_ref']
            need(native_source['dataset_uuid']==original_source['record_id'] and
                 native_source['dataset_version']==original_source['version'],'NATIVE_ORIGINAL_DATASET_VERSION_JOIN')
        need(obj.get('object_id') == instance['slot_instance_id'], 'ORIGINAL_INSTANCE_OBJECT_ID_JOIN')
        # Aggregate slot_id, if retained, is only the exact original instance
        # mapping label; it never creates a new layer or allocates quantity.
        need('slot_id' not in obj or obj['slot_id'] == instance['slot_instance_id'],
             'ORIGINAL_INSTANCE_SLOT_MAPPING_JOIN')
        need(obj.get('record_grain') == 'per_instance_wall_material_aggregate', 'OBJECT_GRAIN_CANNOT_BE_RELABELLED')
        need(obj.get('quantity_basis', {}).get('source_grain') == 'wall_material_aggregate' and
             obj['quantity_basis'].get('allocation') == 'not_allocated_to_layers' and
             'slot_id' not in obj['quantity_basis'], 'AGGREGATE_BASIS_CANNOT_BE_REPLACED_OR_ALLOCATED')
        # The new object cannot replace Source39's quantity record or quantity labels.
        supplied_q = obj.pop('quantity_reconciliation', None)
        kernel_q = _json_numbers(adapted['kernel_record'])
        if supplied_q is not None:
            need(canonical(supplied_q) == canonical(kernel_q), 'SUPPLIED_QUANTITY_MUST_EQUAL_ORIGINAL_ADAPTER')
        obj['quantity_reconciliation'] = kernel_q
        # The mapped-native branch verifies the original representation's exact
        # material/volume occurrence join. Pointer applicability and acceptance
        # still belong to the independently qualified owning binding.
        snapshot = parse(quantity_adapter._resolve(q['source_quantity']['snapshot_ref'], raw_rows, roles, 'snapshot'))
        identity_snapshot=_identity_source(instance,binding,q,snapshot,raw_rows,roles)
        for field in ('document_id', 'element_id', 'material_id'):
            actual = quantity_adapter._pointer(identity_snapshot, binding['identity_pointers'][field], field)
            need(type(actual) is str and obj[field] == actual, 'ORIGINAL_SNAPSHOT_IDENTITY_JOIN:' + field)
        obj['quantity_basis'] = {'source_grain': 'wall_material_aggregate',
            'allocation': 'not_allocated_to_layers', **{field:obj[field] for field in ('document_id','element_id','material_id')},
            'source_quantity_evidence_id': kernel_q['source_quantity']['evidence_id']}
        old_factor = instance['factors']['A1-A3']
        new_factor = obj['factors']['A1-A3']
        need(set(obj['factors']) == {'A1-A3','C3','C4','D'}, 'FULL_TYPED_LIFECYCLE_FACTOR_SET_REQUIRED')
        need(new_factor['status'] == 'available' and
             Decimal(str(new_factor['value'])) == Decimal(str(old_factor['factor_value'])) and
             new_factor['raw_unit'] == old_factor['machine_unit'] == 'kgCO2eq/m3',
             'ORIGINAL_A1A3_FACTOR_VALUE_UNIT_JOIN')
        need(binding['original_A1_A3_source_ref'] == old_factor['source_ref'], 'ORIGINAL_A1A3_SOURCE_REF_JOIN')
        # Preserve original factor token rather than a supplemental re-encoding.
        new_factor['value'] = old_factor['factor_value']
        obj.pop('object_sha256')
        obj = seal(obj, 'object_sha256')
        objects.append(obj)
        source_joins.append({'slot_instance_id':instance['slot_instance_id'],
            'physical_node_id':instance.get('physical_node_id'), 'original_quantity_pointer':pointer,
            'quantity_occurrence_id':q['source_quantity']['occurrence_id'],
            'quantity_snapshot_ref':q['source_quantity']['snapshot_ref'],
            'original_A1_A3_factor':old_factor,
            'original_object_identity':instance.get('object_identity'),
            'identity_source':copy.deepcopy(binding['identity_source']),
            'native_source_join':native_join,
            'shared_source_exception_facts':exception_facts,
            'identity_pointers':copy.deepcopy(binding['identity_pointers']),
            'original_interpretation':q['interpretation']})
    return {'schema_version':'mas-unified-env-reader-return/0.3-source-candidate',
        'session_id':supplement['session_id'], 'workflow_path':supplement['workflow_path'],
        'scope_id':FOUR_MODULE_SCOPE_ID, 'profile':profile, 'objects':objects,
        'original_input_raw':original_input_raw, 'original_evidence_items':evidence_items,
        'original_input_sha256':hashlib.sha256(original_input_raw).hexdigest(),
        'supplement_sha256':hashlib.sha256(supplement_raw).hexdigest(),
        'source_joins':source_joins,'original_instance_selection':selection,
        'snapshot_binding':snapshot_binding, 'scientific_ready':False,
        'production_consumption_allowed':False, 'owner_authentication_performed':False}
