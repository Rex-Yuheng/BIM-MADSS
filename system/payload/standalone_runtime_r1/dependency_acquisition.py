"""Pure finite acquisition partition; the original owning admission is required.

The complete Source/artifact identity and all original at-use custody remain.
This module does not read a plan, select a build, cache an authority or retire a
file. Its installed Code itself belongs to the active selected Source closure.
"""
from collections.abc import Mapping
import hashlib
import json
import ntpath


MEMBER_FIELDS = ('source_path', 'installed_relative_to_workspace', 'git_blob', 'bytes', 'sha256')


def need(value, code):
    if not value:
        raise ValueError(code)


def relative(value):
    need(type(value) is str and value and '\\' not in value and ':' not in value and not value.startswith('/')
         and all(part not in ('', '.', '..') for part in value.split('/')), 'ACQUISITION_RELATIVE_TARGET_REQUIRED')
    return value


def hex_value(value, length):
    return type(value) is str and len(value) == length and all(char in '0123456789abcdef' for char in value)


def file_ref(value):
    need(type(value) is dict and set(value) == {'path', 'bytes', 'sha256'}, 'ACQUISITION_FILE_REF_FIELDS')
    path = value['path']
    need(type(path) is str and path and '\x00' not in path, 'ACQUISITION_FILE_REF_PATH')
    drive, tail = ntpath.splitdrive(path)
    need(path.startswith('/') or bool(drive) and tail.startswith(('/', '\\')), 'ACQUISITION_ABSOLUTE_FILE_REF_REQUIRED')
    need(type(value['bytes']) is int and value['bytes'] >= 0 and hex_value(value['sha256'], 64), 'ACQUISITION_FILE_REF_PIN')
    return value


def source_identity(value):
    need(isinstance(value, Mapping) and set(value) == {'commit', 'tree', 'members_sha256'}, 'ACQUISITION_SOURCE_IDENTITY_FIELDS')
    need(hex_value(value['commit'], 40) and hex_value(value['tree'], 40) and hex_value(value['members_sha256'], 64),
         'ACQUISITION_SOURCE_IDENTITY_PIN')


def member_tuple(value):
    need(isinstance(value, Mapping) and set(value) == set(MEMBER_FIELDS), 'ACQUISITION_MEMBER_FIELDS')
    relative(value['source_path'])
    relative(value['installed_relative_to_workspace'])
    need(hex_value(value['git_blob'], 40) and hex_value(value['sha256'], 64)
         and type(value['bytes']) is int and value['bytes'] >= 0, 'ACQUISITION_MEMBER_PIN')
    return dict(value)


def runtime_dependency_acquisition_partition(selected_members, plan, *, mode_id, current_binding,
                                           owner_scope, selected_source_identity, protected_targets):
    """Validate a Root-qualified plan against the actual selected Root tuples.

    The named predecessor is qualified at preparation by the original Owner.
    Runtime compares each unchanged deferred tuple with its current selected
    tuple. The active set is the complete current complement, including new Code.
    """
    source_identity(selected_source_identity)
    need(mode_id in ('material_mode', 'component_mode') and type(current_binding) is dict and bool(current_binding)
         and type(owner_scope) is dict and bool(owner_scope), 'ACQUISITION_CURRENT_SCOPE_REQUIRED')
    need(type(plan) is dict and set(plan) == {'schema_version', 'purpose', 'mode_id', 'current_binding', 'owner_scope',
            'predecessor_basis', 'required_active_targets', 'deferred_members'}, 'ACQUISITION_PLAN_FIELDS')
    need(plan['schema_version'] == 'mas-source-acquisition-partition/1.0'
         and plan['purpose'] == 'eager_acquisition_only', 'ACQUISITION_PLAN_SCOPE')
    need(plan['mode_id'] == mode_id and plan['current_binding'] == current_binding
         and plan['owner_scope'] == owner_scope, 'ACQUISITION_FOREIGN_OWNER_MODE_OR_BINDING')
    basis = plan['predecessor_basis']
    need(type(basis) is dict and set(basis) == {'source_identity', 'source_vector_ref'}, 'ACQUISITION_PREDECESSOR_FIELDS')
    source_identity(basis['source_identity'])
    file_ref(basis['source_vector_ref'])
    need(isinstance(selected_members, (tuple, list)) and bool(selected_members), 'ACQUISITION_SELECTED_MEMBERS_REQUIRED')
    current, folded = {}, set()
    for value in selected_members:
        row = member_tuple(value)
        name = row['installed_relative_to_workspace']
        need(name.casefold() not in folded, 'ACQUISITION_SELECTED_TARGET_ALIAS')
        folded.add(name.casefold())
        current[name] = row
    need(isinstance(protected_targets, (tuple, list, set, frozenset)), 'ACQUISITION_PROTECTED_TARGET_LIST')
    required = plan['required_active_targets']
    need(type(required) is list and len(set(required)) == len(required), 'ACQUISITION_REQUIRED_TARGET_LIST')
    protected = {relative(name) for name in protected_targets} | {relative(name) for name in required}
    need(set(required) <= set(current), 'ACQUISITION_UNKNOWN_REQUIRED_TARGET')
    need(type(plan['deferred_members']) is list, 'ACQUISITION_FINITE_DEFERRALS_REQUIRED')
    deferred = {}
    for item in plan['deferred_members']:
        need(type(item) is dict and set(item) == {'member', 'role', 'eligibility_evidence_refs'}, 'ACQUISITION_DEFERRED_FIELDS')
        row = member_tuple(item['member'])
        name = row['installed_relative_to_workspace']
        need(name in current and name not in deferred, 'ACQUISITION_UNKNOWN_OR_DUPLICATE_DEFERRAL')
        need(current[name] == row, 'ACQUISITION_DEFERRED_TUPLE_CHANGED')
        need(name not in protected, 'ACQUISITION_CURRENT_OR_PROTECTED_DEPENDENCY')
        need(item['role'] in ('historical_projection_snapshot', 'saved_run_recovery_input', 'provenance_reference'),
             'ACQUISITION_DEFERRED_ROLE')
        need(type(item['eligibility_evidence_refs']) is list and bool(item['eligibility_evidence_refs']),
             'ACQUISITION_ELIGIBILITY_EVIDENCE_REQUIRED')
        for reference in item['eligibility_evidence_refs']:
            file_ref(reference)
        deferred[name] = row
    return {'active_targets': tuple(name for name in current if name not in deferred),
            'deferred_targets': tuple(deferred), 'source_identity': dict(selected_source_identity),
            'archival_members_retained': True, 'historical_reads_use_original_custody': True,
            'original_owner_qualification_required': True}


def validate_predecessor_deferrals(plan, predecessor_vector):
    """Preparation-only check over an exact-read immutable predecessor document."""
    basis = plan['predecessor_basis']['source_identity']
    need(predecessor_vector.get('commit') == basis['commit'] and predecessor_vector.get('tree') == basis['tree'],
         'ACQUISITION_PREDECESSOR_IDENTITY_CHANGED')
    # Match explicit_source_pool_r1.encoded exactly, including escaped Unicode.
    raw = json.dumps(predecessor_vector['members'], sort_keys=True, separators=(',', ':'),
                     ensure_ascii=True, allow_nan=False).encode('utf-8')
    need(hashlib.sha256(raw).hexdigest() == basis['members_sha256'], 'ACQUISITION_PREDECESSOR_MEMBERS_CHANGED')
    members = {row['installed_relative_to_workspace']: member_tuple(row) for row in predecessor_vector['members']}
    need(len(members) == len(predecessor_vector['members']), 'ACQUISITION_PREDECESSOR_DUPLICATE_MEMBER')
    for item in plan['deferred_members']:
        row = member_tuple(item['member'])
        need(members.get(row['installed_relative_to_workspace']) == row, 'ACQUISITION_NOT_AN_UNCHANGED_PREDECESSOR_TUPLE')
