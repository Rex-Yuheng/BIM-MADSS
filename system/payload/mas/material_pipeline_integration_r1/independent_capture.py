"""Closed explicit new-capture lifecycle protocol; historical unknown is retained.

Only OwnerActivity owns a live reservation. These validators create no grant,
Host evidence, Store, result or invocation. Ordinary capture routes are unchanged.
"""
import hashlib
import json
import re


def need(condition, reason):
    if not condition:
        raise ValueError(reason)


def canonical(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(',', ':'), allow_nan=False).encode('utf-8')


def reference(value):
    need(type(value) is dict and set(value) == {'relative_path', 'bytes', 'sha256'}
         and type(value['relative_path']) is str and value['relative_path']
         and ':' not in value['relative_path'] and '\\' not in value['relative_path']
         and all(p not in ('', '.', '..') for p in value['relative_path'].split('/'))
         and type(value['bytes']) is int and value['bytes'] > 0
         and type(value['sha256']) is str and re.fullmatch('[0-9a-f]{64}', value['sha256']),
         'INDEPENDENT_CAPTURE_EXACT_REFERENCE_REQUIRED')


def validate_reservation_command(value):
    fields = {'schema_version', 'transition_id', 'expected_owner_session_id', 'expected_owner_pid',
              'old_invocation_ref', 'old_outcome', 'excluded_request_ids', 'new_request_id',
              'binding', 'host_expectation', 'host_action', 'source_refs', 'new_nonce'}
    need(type(value) is dict and set(value) == fields
         and value['schema_version'] == 'mas-independent-capture-request/1.0'
         and value['old_outcome'] == 'unknown', 'INDEPENDENT_CAPTURE_EXPLICIT_REQUEST_REQUIRED')
    for key in ('transition_id', 'new_request_id'):
        need(type(value[key]) is str and re.fullmatch('[A-Za-z0-9_.:-]{1,160}', value[key]),
             'INDEPENDENT_CAPTURE_NEW_IDENTITY_REQUIRED')
    reference(value['old_invocation_ref'])
    refs = value['source_refs']
    need(type(refs) is dict and set(refs) == {'bootstrap', 'node', 'graph'}, 'INDEPENDENT_CAPTURE_SOURCE_VECTOR_REQUIRED')
    for ref in refs.values():
        reference(ref)
    excluded = value['excluded_request_ids']
    need(type(excluded) is list and 1 <= len(excluded) <= 64 and len(set(excluded)) == len(excluded)
         and all(type(item) is str and re.fullmatch('[A-Za-z0-9_.:-]{1,160}', item) for item in excluded)
         and value['new_request_id'] not in excluded and value['transition_id'] not in excluded,
         'INDEPENDENT_CAPTURE_OLD_REQUEST_REPLAY_REFUSED')
    action = value['host_action']
    need(type(action) is dict and set(action) == {'process_id', 'process_start_ticks', 'workspace_runtime_hash', 'evaluation_count'}
         and all(type(item) is int for item in action.values()) and action['process_id'] > 0
         and action['process_start_ticks'] > 0 and action['evaluation_count'] >= 0
         and type(value['new_nonce']) is int and value['new_nonce'] >= 0,
         'INDEPENDENT_CAPTURE_NATIVE_ACTION_REQUIRED')
    need(type(value['host_expectation']) is dict and len(value['host_expectation'].get('native', {}).get('objects', [])) == 1,
         'INDEPENDENT_CAPTURE_ONE_FRESH_WALL_REQUIRED')
    return json.loads(canonical(value))


def validate_submission(command, reservation):
    need(type(command) is dict and set(command) == {'reservation_id', 'operation', 'raw_utf8', 'binding', 'host_action', 'source_refs'}
         and command['operation'] in ('capture', 'execute') and type(command['raw_utf8']) is str,
         'INDEPENDENT_CAPTURE_EXACT_SUBMISSION_REQUIRED')
    need(all(command[key] == reservation[key] for key in ('binding', 'host_action', 'source_refs')),
         'INDEPENDENT_CAPTURE_SUBMISSION_BINDING_CHANGED')
    raw = command['raw_utf8'].encode('utf-8')
    value = json.loads(raw)
    native = reservation['host_expectation']['native']
    wall = native['objects'][0]
    if command['operation'] == 'capture':
        need(type(value) is dict and value.get('schema_version') == 'mas-bound-wall-native-capture/1.0-source',
             'INDEPENDENT_CAPTURE_FRESH_CAPTURE_REQUIRED')
        observation = value.get('observation', {})
        need(observation.get('wall', {}).get('unique_id') == wall['unique_id']
             and observation.get('wall', {}).get('version_guid') == wall['version_guid']
             and observation.get('document', {}).get('unique_id') == native['document_unique_id']
             and observation.get('state_before', {}).get('state', {}).get('document_version_guid') == native['document_version_guid']
             and observation.get('state_before', {}).get('is_modified') == native['document_is_modified'],
             'INDEPENDENT_CAPTURE_CURRENT_NATIVE_INPUT_CHANGED')
        return 'capture', raw, raw
    need(type(value) is dict and set(value) == {'request_id', 'wall_unique_id', 'expected_preparation_sha256'}
         and value['request_id'] == reservation['new_request_id']
         and value['request_id'] not in reservation['excluded_request_ids']
         and value['wall_unique_id'] == wall['unique_id']
         and type(value['expected_preparation_sha256']) is str
         and re.fullmatch('[0-9a-f]{64}', value['expected_preparation_sha256']),
         'INDEPENDENT_CAPTURE_NEW_EXECUTE_IDENTITY_REQUIRED')
    return 'execute', value, raw


def respond_independent(activity, handler, encode, transport):
    """Existing local lifecycle channel; queues work on its original transport."""
    from urllib.parse import urlsplit
    route = urlsplit(handler.path).path.rsplit('/', 1)[-1]
    need(handler.command == 'POST' and route in ('reserve', 'submit', 'close', 'status') and transport is not None,
         'INDEPENDENT_CAPTURE_CLOSED_LIFECYCLE_ROUTE_REQUIRED')
    limit = 64 * 1024 * 1024 + 65536 if route == 'submit' else 65536
    length = handler.headers.get('Content-Length', '')
    need(length.isdigit() and 0 < int(length) <= limit and handler.headers.get('Transfer-Encoding') is None
         and handler.headers.get('Content-Type', '').split(';')[0].strip() == 'application/json',
         'INDEPENDENT_CAPTURE_BOUNDED_JSON_REQUIRED')
    raw = handler.rfile.read(int(length))
    need(len(raw) == int(length), 'INDEPENDENT_CAPTURE_COMPLETE_REQUEST_REQUIRED')
    command = json.loads(raw)
    if route == 'status':
        value = activity.read_independent_capture(command)
        handler.reply(404 if value['status'] == 'unknown' else 200, encode(value))
    elif route == 'reserve':
        value = activity.reserve_independent_capture(command)
        try:
            handler.reply(200, encode(value))
        except (BrokenPipeError, ConnectionResetError):
            activity.close_independent_capture({'reservation_id': value['reservation_id'], 'cancel': True})
            raise
    elif route == 'close':
        value = activity.close_independent_capture(command)
        handler.reply(202 if value.get('close_pending') else 200, encode(value))
    else:
        future = activity.submit_independent_capture(command, transport)
        try:
            response = future.result(timeout=45)
        except TimeoutError:
            response = 202, encode({'schema_version': 'mas-current-design-read-transport/0.1-source',
                'status': 'pending', 'request_id': None, 'wall_unique_id': None,
                'reason': 'CURRENT_DESIGN_IN_FLIGHT_RETRY_SAME_IDENTITY'})
        try:
            handler.reply(*response)
        except (BrokenPipeError, ConnectionResetError):
            activity.close_independent_capture({'reservation_id': command['reservation_id'], 'cancel': True})
            raise
    return True
