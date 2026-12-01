"""Exact request identity and nonnumeric per-object coverage projection."""
import hashlib
import json
from pathlib import Path
from jsonschema import Draft202012Validator
from .unified_env_reader_candidate import need, _pairs, _invalid
from .shared_env_evaluator_candidate import resolve_C_coverage, C_selection_source_and_scenario_hash


def sha(raw): return hashlib.sha256(raw).hexdigest()


def request_coverage(profile, objects):
    rows=[]
    for obj in objects:
        coverage=resolve_C_coverage(obj)
        rows.append({'object_id':obj['object_id'],'object_sha256':obj['object_sha256'],
            'selected_C_modules':coverage['selected_C_modules'],
            'module_coverage':{m:('included' if coverage['module_coverage'][m]['selected'] else
                'not_selected_source_alternative' if coverage['module_coverage'][m]['source_status']=='available'
                else coverage['module_coverage'][m]['source_status']) for m in ('C3','C4')},
            'C_selection_source_and_scenario_hash':C_selection_source_and_scenario_hash(profile,obj,coverage)})
    return rows


def validate_request(raw, inputs, read, session):
    need(type(raw) is bytes and bool(raw),'EXACT_REQUEST_BYTES_REQUIRED')
    request=json.loads(raw,object_pairs_hook=_pairs,parse_constant=_invalid)
    schema=json.loads(Path(__file__).with_name('unified_env_request.schema.json').read_bytes())
    need(not list(Draft202012Validator(schema).iter_errors(request)), 'UNIFIED_REQUEST_SCHEMA_REQUIRED')
    rows=inputs['evidence_items']; roles=dict(inputs['item_roles'])
    need(len(roles)==len(inputs['item_roles']) and len({key for key,_ in rows})==len(rows)
         and set(roles)=={key for key,_ in rows},'UNIFIED_EVIDENCE_UNIQUE_EXACT_ROLES')
    # The independently selected owner acceptance itself is not a scientific
    # request dependency: that would create a self-referential acceptance hash.
    evidence=[{'role':roles[key],'record_id':key,'bytes':len(value),'sha256':sha(value)}
        for key,value in rows if roles[key]!='local_project_acceptance']
    need(request['evidence_bindings']==evidence,'UNIFIED_REQUEST_EXACT_EVIDENCE_JOIN')
    need(request['original_input_sha256']==sha(inputs['original_input_raw']) and
         request['supplement_sha256']==sha(inputs['supplement_raw']), 'UNIFIED_REQUEST_RAW_INPUT_JOIN')
    need(request['shared_input_hash']==session['input_sha256'],'UNIFIED_REQUEST_SHARED_INPUT_JOIN')
    need(request['object_terminal_coverage']==request_coverage(read['profile'],read['objects']),
         'UNIFIED_REQUEST_ORDERED_OBJECT_COVERAGE_JOIN')
    # This binding names the MAS aggregation algorithm. profile.method_id is
    # independently the source LCIA method and remains in shared input identity.
    need(request['method_binding']['method_id']=='mas_shared_env_native_volume_selected_C_50y_v1',
         'UNIFIED_REQUEST_COMPUTATIONAL_METHOD_JOIN')
    return request


def operation_ids(request_raw):
    identity=sha(request_raw)
    return 'ENV_PREPARATION_'+identity,'ENV_OPERATION_'+identity
