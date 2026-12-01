"""Compare Host expectations with publications of the same original Owner.

This module has no Store, native Host API, capture, recovery or I/O dependency.
An unmatched selection may use the project connection; it is never relabelled
as an accepted native/scientific input.
"""
from copy import deepcopy
import re
import uuid

SCHEMA = 'mas-host-project-binding/1.0'


def need(condition, reason):
    if not condition:
        raise ValueError(reason)


def checked_native_expectation(value):
    need(type(value) is dict and set(value) == {'workspace_guid', 'native'},
         'HOST_EXPECTED_NATIVE_IDENTITY_REQUIRED')
    need(type(value['workspace_guid']) is str and
         re.fullmatch(r'[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}', value['workspace_guid']),
         'HOST_EXPECTED_WORKSPACE_REQUIRED')
    native = value['native']
    need(type(native) is dict and set(native) == {'document_unique_id', 'document_version_guid',
         'document_is_modified', 'objects'}, 'HOST_EXPECTED_NATIVE_IDENTITY_REQUIRED')
    need(type(native['document_unique_id']) is str and 0 < len(native['document_unique_id']) <= 200
         and type(native['document_version_guid']) is str
         and re.fullmatch(r'[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}', native['document_version_guid'])
         and type(native['document_is_modified']) is bool and type(native['objects']) is list
         and len(native['objects']) <= 64, 'HOST_EXPECTED_NATIVE_IDENTITY_REQUIRED')
    objects = native['objects']
    need(all(type(row) is dict and set(row) == {'unique_id', 'version_guid'}
         and type(row['unique_id']) is str and 0 < len(row['unique_id']) <= 200
         and type(row['version_guid']) is str
         and re.fullmatch(r'[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}', row['version_guid'])
         for row in objects), 'HOST_EXPECTED_OBJECT_VERSION_REQUIRED')
    need(objects == sorted(objects, key=lambda row: row['unique_id'])
         and len({row['unique_id'] for row in objects}) == len(objects), 'HOST_EXPECTED_OBJECT_SET_REQUIRED')
    return deepcopy(value)


def evaluate_host_binding(command, snapshot):
    """Use only an Owner-thread publication, without accepting new input."""
    need(type(command) is dict and set(command) == {'binding', 'host_expectation'},
         'HOST_PROJECT_BINDING_EXACT_COMMAND_REQUIRED')
    expectation = checked_native_expectation(command['host_expectation'])
    binding = command['binding']
    need(type(binding) is dict and set(binding) == {'installation_id', 'source_origin',
         'project_id', 'mode_id', 'mode_session_id'}, 'HOST_PROJECT_BINDING_REQUIRED')
    try:
        instance = uuid.UUID(binding['installation_id'])
    except (ValueError, AttributeError, TypeError) as error:
        raise ValueError('HOST_INSTALLATION_INSTANCE_REQUIRED') from error
    need(instance.version == 4 and str(instance) == binding['installation_id']
         and type(binding['source_origin']) is dict
         and set(binding['source_origin']) == {'commit', 'tree', 'members_sha256'}
         and all(type(binding['source_origin'][key]) is str and re.fullmatch(pattern, binding['source_origin'][key])
             for key, pattern in (('commit', r'[0-9a-f]{40}'), ('tree', r'[0-9a-f]{40}'), ('members_sha256', r'[0-9a-f]{64}')))
         and type(binding['project_id']) is str and bool(binding['project_id'])
         and binding['mode_id'] in ('material_mode', 'component_mode')
         and type(binding['mode_session_id']) is str and bool(binding['mode_session_id']),
         'HOST_EXPECTED_PROJECT_MODE_SESSION_REQUIRED')
    need(type(snapshot) is dict and type(snapshot.get('scope')) is dict
         and type(snapshot.get('native_bindings')) is list
         and type(snapshot.get('owner_pid')) is int and snapshot['owner_pid'] > 0
         and type(snapshot.get('transport_instance_id')) is str
         and re.fullmatch(r'[0-9a-f]{32}', snapshot['transport_instance_id']),
         'HOST_ORIGINAL_OWNER_PROJECT_NOT_PUBLISHED')
    need(all(binding.get(key) == snapshot.get(key) for key in ('installation_id', 'source_origin', 'project_id'))
         and all(binding.get(key) == snapshot['scope'].get(key) for key in ('mode_id', 'mode_session_id')),
         'HOST_EXPECTED_INSTALLATION_PROJECT_MODE_SESSION_MISMATCH')
    native = expectation['native']
    rows = [row for row in snapshot['native_bindings'] if type(row) is dict
            and type(row.get('document')) is dict and type(row.get('wall')) is dict
            and row['document'].get('unique_id') == native['document_unique_id']]
    checks = []
    for expected in native['objects']:
        matches = [row for row in rows if row['wall'].get('unique_id') == expected['unique_id']]
        # Multiple historical versions do not select a convenient/latest one.
        same = len(matches) == 1 and matches[0]['wall'].get('version_guid') == expected['version_guid']
        checks.append({'unique_id': expected['unique_id'], 'version_guid': expected['version_guid'],
                       'status': 'matched' if same else 'not_covered_or_changed'})
    object_match = bool(checks) and all(row['status'] == 'matched' for row in checks)
    documents = [row['document'] for row in rows]
    covered = [row for row in documents if 'version_guid' in row and 'is_modified' in row]
    document_version = ('matched' if covered and all(
        row['version_guid'] == native['document_version_guid'] and
        row['is_modified'] is native['document_is_modified'] for row in covered)
        else 'changed' if covered else 'not_covered')
    object_match = object_match and document_version != 'changed'
    return {'schema_version': SCHEMA,
            'status': 'native_bound' if object_match else 'project_connected_native_unbound',
            'binding': deepcopy(binding), 'host_expectation': expectation,
            'owner_pid': snapshot['owner_pid'], 'transport_instance_id': snapshot['transport_instance_id'],
            'native_check': {'document_identity': 'matched' if rows else 'not_covered',
                'document_version': document_version, 'objects': checks,
                'conclusion_scope': 'existing_accepted_object_version_only' if object_match else 'project_connection_only'},
            'scientific_input_accepted_by_connection': False,
            'effects': {'Store_called': False, 'Store_written': False, 'capture_called': False,
                        'analysis_started': False, 'BIM_written': False}}
