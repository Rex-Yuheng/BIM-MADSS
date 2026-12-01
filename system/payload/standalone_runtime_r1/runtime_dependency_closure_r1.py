"""Affected control/dependency contract checks over the original held version.

No filesystem, import loader, Native, Store or authority is created here. The
entry and installer supply the same qualified view's current member projection.
Original native scope/EOF/SHA/release validation remains with that view.
"""

import hashlib
import json
from collections.abc import Mapping

RUNTIME = '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/'
DEPENDENCY = RUNTIME + 'mas/production_owner_bridge_r1/DEPENDENCY_PINS_R1.json'
MANIFEST = RUNTIME + 'mas/production_owner_bridge_r1/SOURCE_MANIFEST_R1.json'
CURRENT_DATA = RUNTIME + 'mas/production_owner_bridge_r1/root_binding/g29_normal_history_20261016_r1/normal_history_prefix_r1.json'
GENERIC_HISTORY_PIN = (11985, '4887feaa77e0de9a509c062069aea717aa2b2560b0546fd2e0697bb78aa0534b')
GENERIC_HISTORICAL_READER_PIN = (56951, '099f6b918b9cf07ab2aa0e491a967d515987affdcbba46d71fe780710ae8731d')
READER = RUNTIME + 'standalone_runtime_r1/normal_history_prefix_reader_r1.py'
RETIRED_CONTROL_TARGET = RUNTIME + 'mas/production_owner_bridge_r1/root_binding/operational_recovery_20261016_r1/unexpected_termination_r1.json'
CONTRACT_RELATIVE_PATHS = {'dependencies': DEPENDENCY, 'manifest': MANIFEST, 'current_data': CURRENT_DATA}
CLOSURE_MODULE = 'standalone_runtime_r1/runtime_dependency_closure_r1.py'
ORIGINAL_CONTROL_MODULES = {
    'runtime_environment': 'standalone_runtime_r1/runtime_environment.py',
    'mas_independent_web_context_assets_r1': 'standalone_runtime_r1/mas_independent_web_context_assets_r1.py',
    'startup_diagnostics_r1': 'standalone_runtime_r1/startup_diagnostics_r1.py',
    'normal_entry_pool_bridge_r1': 'standalone_runtime_r1/normal_entry_pool_bridge_r1.py',
    'explicit_source_pool_r1': 'standalone_runtime_r1/explicit_source_pool_r1.py',
    'mas_with_normal_web': 'standalone_web_close_r2/mas_with_normal_web.py',
    'mas_standalone': 'standalone_r1/mas_standalone.py',
    'standalone_core': 'standalone_r1/standalone_core.py',
    'installation_instance': 'standalone_r1/installation_instance.py',
    'installed_release_artifact': 'standalone_runtime_r1/installed_release_artifact.py',
    'services_web_context_assets_r1': 'standalone_runtime_r1/services_web_context_assets_r1.py',
    'services_observation_r2': 'standalone_runtime_r1/services_observation_r2.py',
    'services_seven_owner_r1': 'standalone_runtime_r1/services_seven_owner_r1.py',
    'services_multiwall_r1': 'standalone_runtime_r1/services_multiwall_r1.py',
    'eco_start_wait_r1': 'standalone_runtime_r1/eco_start_wait_r1.py',
}
# Exact unchanged technical contracts from the accepted current source, not new
# routing defaults. Root613 explicitly retains these two outside-Root inputs.
ORIGINAL_OUTSIDE_ROOT_FIXED = {
    'standalone_r1/mas_standalone.py': (25807, 'dac285a11c77eeb3fc6f7a2d002805877d2e3d8bdcb3f74748ae3a62fccd5cb7'),
    'standalone_runtime_r1/services_multiwall_r1.py': (9333, '7b1bfe6150077963678a88bc3848f3493284ceb3a1dc4a1272e7f583db7bee5f'),
}
DIRECT_CONTROL_DEPENDENCIES = {RUNTIME + 'standalone_runtime_r1/startup_diagnostics_r1.py'}
DATA_SCHEMA = 'mas-original-owner-exact-normal-history-prefix/1.0'
DATA_PURPOSE = 'validate_exact_consumed61_prefix_for_original_normal_reader'
DATA_KEYS = {'schema_version', 'fixture_only', 'purpose', 'current_binding', 'mode_id', 'owner_scope',
             'original_store', 'implementation_ref', 'historical_ledger_ref', 'historical_prefix_sha256',
             'historical_disposition_ref', 'original_disposition_ref', 'consumed_claim_copy_ref',
             'consumed_claim_ref', 'historical_source_identity', 'successor', 'normal_start_prior'}


def need(value, reason):
    if not value:
        raise ValueError(reason)


def pin(row):
    need(isinstance(row, Mapping) and type(row.get('bytes')) is int and row['bytes'] > 0
         and type(row.get('sha256')) is str and len(row['sha256']) == 64
         and all(c in '0123456789abcdef' for c in row['sha256']),
         'CURRENT_CONTROL_PIN_FIELDS_REQUIRED')
    return row['bytes'], row['sha256']


def _absolute_windows_claim_path(value):
    path = value.replace('\\', '/')
    if '\x00' in path or '..' in path.split('/'):
        return False
    if path.startswith('//?/'):
        path = path[4:]
        if path[:4].upper() == 'UNC/':
            path = '//' + path[4:]
    return re.match(r'(?:[A-Za-z]:/|//[^/]+/[^/]+(?:/|$))', path) is not None


def validate_consumed_tail_projection(selected_members, current_data):
    rows = current_data.get('consumed_unexpected_tail_refs', [])
    need(type(rows) is list and ('consumed_unexpected_tail_refs' not in current_data or
         bool(rows) and 'unexpected_tail_recovery_ref' in current_data),
         'CURRENT_CONTROL_CONSUMED_TAIL_LIST_STALE')
    paths, claims = set(), set()
    for row in rows:
        need(type(row) is dict and set(row) == {'disposition_ref', 'consumed_claim_ref'},
             'CURRENT_CONTROL_CONSUMED_TAIL_ENTRY_STALE')
        disposition, claim = row['disposition_ref'], row['consumed_claim_ref']
        need(type(disposition) is dict and set(disposition) == {'relative_path', 'bytes', 'sha256'}
             and type(disposition['relative_path']) is str
             and disposition['relative_path'].startswith(RUNTIME + 'mas/production_owner_bridge_r1/root_binding/tail_recovery_inputs/')
             and disposition['relative_path'].endswith('/unexpected_termination_r1.json')
             and all(part not in ('', '.', '..') for part in disposition['relative_path'].split('/'))
             and '\\' not in disposition['relative_path'] and ':' not in disposition['relative_path']
             and disposition['relative_path'] in selected_members
             and pin(disposition) == pin(selected_members[disposition['relative_path']])
             and type(claim) is dict and set(claim) == {'path', 'bytes', 'sha256'}
             and type(claim['path']) is str and _absolute_windows_claim_path(claim['path']),
             'CURRENT_CONTROL_CONSUMED_TAIL_REF_STALE')
        pin(claim)
        need(disposition['relative_path'] not in paths and claim['path'] not in claims
             and disposition != current_data['unexpected_tail_recovery_ref'],
             'CURRENT_CONTROL_DUPLICATE_OR_ACTIVE_CONSUMED_TAIL')
        paths.add(disposition['relative_path'])
        claims.add(claim['path'])
    return rows


def validate_dependency_projection(selected_members, control_modules, fixed_source_pins,
                                   dependencies, manifest, current_data, *, retired_target):
    """Pure affected closure; callers obtain inputs from one held version view."""
    need(isinstance(selected_members, Mapping) and type(control_modules) is dict,
         'CURRENT_VERSION_MEMBER_AND_CONTROL_DECLARATIONS_REQUIRED')
    need(all(control_modules.get(k) == v for k, v in ORIGINAL_CONTROL_MODULES.items())
         and control_modules.get('runtime_dependency_closure_r1') == CLOSURE_MODULE
         and len(set(control_modules.values())) == len(control_modules)
         and all(type(alias) is str and type(name) is str and len(name.split('/')) == 2
                 and name.split('/')[0] in ('standalone_runtime_r1', 'standalone_r1', 'standalone_web_close_r2')
                 and name.endswith('.py') and '\\' not in name and ':' not in name and '..' not in name.split('/')
                 for alias, name in control_modules.items()),
         'CONTROL_MODULE_CONTRACT_MISSING_DUPLICATE_OR_HISTORICAL')
    need(type(fixed_source_pins) is dict, 'CURRENT_FIXED_CONTROL_DECLARATION_REQUIRED')
    overlap = {RUNTIME + name for name in fixed_source_pins if RUNTIME + name in selected_members}
    need(not overlap, 'CONTROL_SELECTED_AND_OUTSIDE_ROOT_FIXED_OVERLAP:' + ','.join(sorted(overlap)))
    expected_external = {name: value for name, value in ORIGINAL_OUTSIDE_ROOT_FIXED.items()
                         if RUNTIME + name not in selected_members}
    need(fixed_source_pins == expected_external,
         'CONTROL_EXTERNAL_FIXED_PIN_CONTRACT_CHANGED')
    origins = {}
    for alias, name in control_modules.items():
        target = RUNTIME + name
        count = int(target in selected_members) + int(name in fixed_source_pins)
        need(count == 1, 'CONTROL_MODULE_CURRENT_SOURCE_NOT_UNIQUE:' + alias)
        origins[alias] = {'target': target,
                          'kind': 'Root_selected' if target in selected_members else 'original_external_fixed',
                          'pin': pin(selected_members[target]) if target in selected_members else fixed_source_pins[name]}
    need(retired_target == RETIRED_CONTROL_TARGET and retired_target not in selected_members,
         'HISTORICAL_CONSUMED_MEMBER_IN_ACTIVE_RUNTIME')
    need(type(dependencies) is dict
         and dependencies.get('schema_version') == 'mas-owner-bridge-dependencies/0.1-source-candidate'
         and type(dependencies.get('files')) is list
         and all(type(row) is dict and type(row.get('relative_path')) is str for row in dependencies['files']),
         'CURRENT_CONTROL_DEPENDENCY_CONTRACT_REQUIRED')
    direct = [r for r in dependencies['files'] if r['relative_path'] in DIRECT_CONTROL_DEPENDENCIES]
    need(len(direct) == len(DIRECT_CONTROL_DEPENDENCIES)
         and {r['relative_path'] for r in direct} == DIRECT_CONTROL_DEPENDENCIES,
         'DIRECT_CONTROL_DEPENDENCY_MISSING_OR_DUPLICATE')
    for row in direct:
        name = row['relative_path']
        need(name in selected_members and pin(row) == pin(selected_members[name]),
             'DIRECT_CONTROL_DEPENDENCY_PIN_STALE:' + name)
    need(type(manifest) is dict
         and manifest.get('schema_version') == 'mas-seven-role-owner-bridge-source-manifest/0.1-source-candidate'
         and type(manifest.get('dependency_manifest')) is dict
         and type(manifest.get('files')) is list
         and all(type(row) is dict and type(row.get('relative_path')) is str for row in manifest['files']),
         'CURRENT_CONTROL_SOURCE_MANIFEST_CONTRACT_REQUIRED')
    declaration = manifest['dependency_manifest']
    rows = [r for r in manifest['files'] if r['relative_path'] == DEPENDENCY]
    need(declaration['relative_path'] == DEPENDENCY and len(rows) == 1
         and DEPENDENCY in selected_members
         and pin(rows[0]) == pin(declaration) == pin(selected_members[DEPENDENCY]),
         'DIRECT_SOURCE_MANIFEST_DEPENDENCY_STALE')
    need(type(current_data) is dict and set(current_data) - {'generic_restart_contract_ref', 'consumed_unexpected_tail_refs', 'retired_unobserved_disposition_ref', 'normal_partial_history_continuation_ref'} in
         (DATA_KEYS, DATA_KEYS | {'unexpected_tail_recovery_ref'},
          DATA_KEYS | {'unexpected_tail_recovery_ref', 'consumed_tail_claim_ref'})
         and current_data['schema_version'] == DATA_SCHEMA and current_data['purpose'] == DATA_PURPOSE
         and current_data['fixture_only'] is False, 'CURRENT_CONTROL_READER_FIELD_CONTRACT_STALE')
    validate_consumed_tail_projection(selected_members, current_data)
    if 'generic_restart_contract_ref' in current_data:
        generic = _dy_ref(current_data['generic_restart_contract_ref'])
        name = generic['relative_path']
        need(name == RUNTIME + 'mas/production_owner_bridge_r1/root_binding/generic_restart_r1/generic_restart_contract_r1.json'
            and name in selected_members and pin(generic) == pin(selected_members[name]),
            'CURRENT_CONTROL_GENERIC_RESTART_CONTRACT_REF_STALE')
    if 'retired_unobserved_disposition_ref' in current_data:
        retired = _dy_ref(current_data['retired_unobserved_disposition_ref'])
        name = retired['relative_path']
        need(name.startswith(RUNTIME + 'mas/production_owner_bridge_r1/root_binding/')
             and name.endswith('/unexpected_termination_r1.json')
             and name in selected_members and pin(retired) == pin(selected_members[name]),
             'CURRENT_CONTROL_RETIRED_DISPOSITION_REF_STALE')
    if 'normal_partial_history_continuation_ref' in current_data:
        continuation = _dy_ref(current_data['normal_partial_history_continuation_ref'])
        name = continuation['relative_path']
        need(name.startswith(RUNTIME + 'mas/production_owner_bridge_r1/root_binding/')
             and name.endswith('.json') and name in selected_members
             and pin(continuation) == pin(selected_members[name]),
             'CURRENT_CONTROL_NORMAL_PARTIAL_CONTINUATION_REF_STALE')
    implementation = current_data['implementation_ref']
    if 'generic_restart_contract_ref' in current_data:
        need(pin(selected_members[CURRENT_DATA]) == GENERIC_HISTORY_PIN
            and implementation['relative_path'] == READER
            and pin(implementation) == GENERIC_HISTORICAL_READER_PIN and READER in selected_members,
            'CURRENT_CONTROL_EXACT_ISSUED_GENERIC_HISTORY_REQUIRED')
    else:
        need(implementation['relative_path'] == READER and READER in selected_members
             and pin(implementation) == pin(selected_members[READER]),
             'CURRENT_CONTROL_READER_IMPLEMENTATION_STALE')
    if 'unexpected_tail_recovery_ref' in current_data:
        tail = current_data['unexpected_tail_recovery_ref']
        need(type(tail) is dict and set(tail) == {'relative_path', 'bytes', 'sha256'}
             and type(tail['relative_path']) is str
             and tail['relative_path'].startswith(RUNTIME + 'mas/production_owner_bridge_r1/root_binding/tail_recovery_inputs/')
             and tail['relative_path'].endswith('/unexpected_termination_r1.json')
             and all(part not in ('', '.', '..') for part in tail['relative_path'].split('/'))
             and '\\' not in tail['relative_path'] and ':' not in tail['relative_path']
             and tail['relative_path'] in selected_members
             and pin(tail) == pin(selected_members[tail['relative_path']]),
             'CURRENT_CONTROL_DECLARED_TAIL_SOURCE_REF_STALE')
    if 'consumed_tail_claim_ref' in current_data:
        claim = current_data['consumed_tail_claim_ref']
        need(type(claim) is dict and set(claim) == {'path', 'bytes', 'sha256'}
             and type(claim['path']) is str and _absolute_windows_claim_path(claim['path']),
             'CURRENT_CONTROL_CONSUMED_TAIL_CLAIM_REF_STALE')
        pin(claim)
    return {'status': 'PASS_AFFECTED_CONTROL_AND_DIRECT_DEPENDENCY_METADATA_ONLY',
            'control_modules': len(origins), 'selected_control_modules': len(origins) - len(fixed_source_pins),
            'external_fixed_control_modules': len(fixed_source_pins), 'origins': origins,
            'direct_dependency_targets': sorted(DIRECT_CONTROL_DEPENDENCIES),
            'source_manifest_dependency_references': 2, 'current_DATA_contract_fields': len(current_data),
            'science_Mode_release_kernel_or_history_revalidated': False,
            'actual_Native_Store_or_Owner_effects': 0}


def _unique_object(pairs):
    value = {}
    for key, item in pairs:
        need(key not in value, 'CURRENT_CONTROL_CONTRACT_DUPLICATE_JSON_KEY')
        value[key] = item
    return value


def _selected_document(view, relative_path, raw):
    need(type(raw) is bytes, 'CURRENT_CONTROL_CONTRACT_HELD_ORIGINAL_BYTES_REQUIRED')
    selected = view.member_ref(relative_path)
    view.require_ref(selected)
    need(pin(selected) == (len(raw), hashlib.sha256(raw).hexdigest()),
         'CURRENT_CONTROL_CONTRACT_RAW_PIN_CHANGED:' + relative_path)
    return json.loads(raw.decode('utf-8'), object_pairs_hook=_unique_object)


def validate_runtime_dependency_closure(view, declarations, contracts):
    """Check the current affected closure from one view and retained raw inputs.

    This is the same pure preflight for original entry and installer. It neither
    discovers a Root nor opens a file. Callers retain Native handles, replay the
    original Source scope, and verify this helper before importing/calling it.
    """
    need(type(declarations) is dict
         and set(declarations) == {'control_modules', 'external_fixed_pins'},
         'CURRENT_CONTROL_ACTUAL_DECLARATIONS_REQUIRED')
    need(type(contracts) is dict and set(contracts) == {
        'dependencies_bytes', 'manifest_bytes', 'current_data_bytes', 'retired_target'},
        'CURRENT_CONTROL_EXACT_HELD_CONTRACTS_REQUIRED')
    need(view.runtime_relative + '/' == RUNTIME, 'CURRENT_CONTROL_RUNTIME_NAMESPACE_CHANGED')
    partition = view.partition_control(declarations['control_modules'], declarations['external_fixed_pins'])
    need(type(partition) is dict and set(partition) == {'selected', 'external_fixed'}
         and type(partition['selected']) is tuple and type(partition['external_fixed']) is tuple,
         'CURRENT_CONTROL_BUILD_PARTITION_REQUIRED')
    for ref in partition['selected']:
        view.require_ref(ref)
    view.runtime_ref(CLOSURE_MODULE)
    view.runtime_ref('standalone_runtime_r1/normal_history_prefix_reader_r1.py')
    need(contracts['retired_target'] == RETIRED_CONTROL_TARGET
         and RETIRED_CONTROL_TARGET not in view.refs
         and view.root_member('operational_recovery/unexpected_termination_r1.json', required=False) is None,
         'HISTORICAL_CONSUMED_MEMBER_IN_ACTIVE_RUNTIME')
    dependencies = _selected_document(view, DEPENDENCY, contracts['dependencies_bytes'])
    manifest = _selected_document(view, MANIFEST, contracts['manifest_bytes'])
    current_data = _selected_document(view, CURRENT_DATA, contracts['current_data_bytes'])
    context = view.context_identity
    need(set(context) == {'mode_id', 'current_binding', 'owner_scope'}
         and current_data.get('mode_id') == context['mode_id']
         and json.dumps(current_data.get('current_binding'), ensure_ascii=True, sort_keys=True,
                        separators=(',', ':')) == context['current_binding']
         and json.dumps(current_data.get('owner_scope'), ensure_ascii=True, sort_keys=True,
                        separators=(',', ':')) == context['owner_scope'],
         'CURRENT_CONTROL_CONTRACT_CONTEXT_CHANGED')
    return validate_dependency_projection(view.refs, declarations['control_modules'],
        declarations['external_fixed_pins'], dependencies, manifest, current_data,
        retired_target=contracts['retired_target'])


def validate_installed_software_dependency_closure(view, declarations):
    """1.2 uses its actual release-artifact/Source closure, without project history."""
    need(view.context_identity.get('scope_kind') == 'installation_software'
         and set(view.context_identity) == {'scope_kind', 'installation_id'},
         'INSTALLED_SOFTWARE_EXACT_SCOPE_REQUIRED')
    need(type(declarations) is dict and set(declarations) == {'control_modules', 'external_fixed_pins'}
         and declarations['external_fixed_pins'] == {}, 'INSTALLED_SOFTWARE_BUNDLED_CONTROL_ONLY')
    controls = declarations['control_modules']
    need(type(controls) is dict and all(controls.get(name) == path for name, path in ORIGINAL_CONTROL_MODULES.items())
         and controls.get('runtime_dependency_closure_r1') == CLOSURE_MODULE
         and len(set(controls.values())) == len(controls), 'INSTALLED_SOFTWARE_CONTROL_CLOSURE_REQUIRED')
    partition = view.partition_control(controls, {})
    for ref in partition['selected']:
        view.require_ref(ref)
    need(not partition['external_fixed'], 'INSTALLED_SOFTWARE_NO_DEVELOPER_CONTROL_FALLBACK')
    return {'scope_kind': 'installation_software', 'control_refs': partition['selected'],
            'business_history_loaded': False, 'private_runtime_validation_remains_original': True}


# The installer supplies one already selected build and its original retained
# exact reader. These checks add no discovery, physical fallback or authority.
import ast
import re
from pathlib import PurePosixPath

_DY_ROOT = RUNTIME.rstrip('/')
_DY_ENTRY = '.bounded/mas_seven_agent_production_bridge_20261012_r1/native49_client_transport_delta_r1/user_entry_r13/'
_DY_BRIDGE = '.bounded/mas_seven_agent_production_bridge_20261012_r1/native_edit_bridge_delta_r1/source/material_library_read_bridge_r3/'
_DY_R5 = RUNTIME + 'dynamo/material_library_client_r5/'
_DY_BINDING_BASE = RUNTIME + 'mas/production_owner_bridge_r1/root_binding/g29_normal_operation_20261016_r1/'
_DY_OWNER_BINDER = RUNTIME + 'mas/new_model_multiwall_r1/capture_source_binding.py'
_DY_OWNER_SCHEMA = RUNTIME + 'mas/new_model_multiwall_r1/capture_source_binding.schema.json'
_DY_BINDING = _DY_BINDING_BASE + 'ROOT_CURRENT_CAPTURE_SOURCE_BINDING_R484.json'
_DY_MANIFEST = _DY_BINDING_BASE + 'SOURCE_MANIFEST_CURRENT_R484.json'
_DY_ENV = _DY_BINDING_BASE + 'ENV_RUNTIME_VECTOR_R484.json'
_DY_ECO = _DY_BINDING_BASE + 'ECO_RUNTIME_VECTOR_R484.json'
_DY_NR = _DY_BINDING_BASE + 'ROOT_ENV_EXACT_SCIENTIFIC_NONREVOCATION_R484.json'
_DY_SHARED_DIRECT = tuple(RUNTIME + name for name in (
    'mas/new_model_display_r2/api_launcher.py', 'mas/new_model_display_r2/api.py',
    'mas/new_model_display_r2/display_server.mjs',
    'mas/new_model_multiwall_r1/admission.py', 'mas/new_model_multiwall_r1/runner.py',
    'mas/new_model_multiwall_r1/service.py', 'mas/new_model_multiwall_r1/transport.py',
    'mas/new_model_multiwall_r1/owner.py',
    'mas/path_b_start_freeze_r1/runner_persistence_r1.py', 'mas/path_b_start_freeze_r1/owner_store.py',
    'mas/eco_result_persistence_r1/owner_store.py', 'mas/new_model_eco_execution_r1/owner_store.py'))
# Exact existing Root899 nine-artifact qualification and English R5 Source.
# Future Root commit/tree and metadata hashes are deliberately not guessed.
_DY_QUALIFIED = {'.bounded/mas_seven_agent_production_bridge_20261012_r1/native49_client_transport_delta_r1/user_entry_r13/bootstrap.py': (66429, "5e8d962572f3492ef612e7bf0a53a14e6ae01b671fc20b26a0fc450ac0ce46e8"), '.bounded/mas_seven_agent_production_bridge_20261012_r1/native49_client_transport_delta_r1/user_entry_r13/node_caller.py': (39196, "770a4a48a8f43887c0258b785f5cf3819a5991522b41ba1541302ba5eac37096"), '.bounded/mas_seven_agent_production_bridge_20261012_r1/native49_client_transport_delta_r1/user_entry_r13/cycle.py': (22151, 'fff65b9bbe2a424f642c28bbc0357f25a9ceea9b81945ad144d77390070d3c0c'), '.bounded/mas_seven_agent_production_bridge_20261012_r1/native49_client_transport_delta_r1/user_entry_r13/feedback.py': (4184, '6c683190242eef5e9582394b87feaa593696720e522af2f39b8f4104af4cc4fc'), '.bounded/mas_seven_agent_production_bridge_20261012_r1/native49_client_transport_delta_r1/user_entry_r13/capture_source_binding.py': (20181, 'b6e97c3a2268c5f6ab033872ce33cdb33bfcde4690cda762c587b34a46ec9fda'), '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/mas/new_model_multiwall_r1/capture_source_binding.py': (24024, '551d0babee902874cfbc5043a6ceb4c29865cb4b8c799d435c75d193156825a0'), '.bounded/mas_seven_agent_production_bridge_20261012_r1/native49_client_transport_delta_r1/user_entry_r13/capture_source_binding.schema.json': (18040, 'ffa65f0bc8f16998993419148125617d3a9eb793af681ec863ae66734b1268db'), '.bounded/mas_seven_agent_production_bridge_20261012_r1/native49_client_transport_delta_r1/user_entry_r13/MAS_User_Selected_Wall_Capture_A_R13_UNVALIDATED.dyn': (47639, '7befb8ad1e2a47e8760e99e5aa7367ab8c6f6f4418cb783ba1d03dc1e48f35f9'), '.bounded/mas_seven_agent_production_bridge_20261012_r1/native_edit_bridge_delta_r1/source/material_library_read_bridge_r3/bridge_cli.py': (12065, "2f546979b2f58c04865bb93ab60957077a783bb76f7866c0feadc5529396eb38"), '.bounded/mas_seven_agent_production_bridge_20261012_r1/native_edit_bridge_delta_r1/source/material_library_read_bridge_r3/READ_SOURCE_LOCK_R3.json': (16659, "45f13acfebf7dad6a123e44bcf1be7e1c81ff6f31cf52d26a39dbd5c7388a716"), '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/dynamo/material_library_client_r5/bootstrap.py': (33381, "43b899d8c2489ca3da530bfe913597d00f9d079d237d4cdbd2079a0d5d9a0e44"), '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/dynamo/material_library_client_r5/node_caller.py': (5544, "157fab05cfb7e7a827598ce8b909255b45e86dc191dcf5a1574bd927a07f70db"), '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/dynamo/material_library_client_r5/ui.py': (14693, "f34cefc3f9f09d9040b8bdbc6c573de396009cf4038b521ba9d52f488053d1fd"), '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/dynamo/material_library_client_r5/MAS_Selected_Wall_Result_Client_R5_UNVALIDATED.dyn': (18831, "257b10b1e3400790611ba3ff9dc9e4580080c172b9e0509e024f4bc631e9db20")}


def _dy_ref(value):
    need(type(value) is dict and set(value) == {'relative_path', 'bytes', 'sha256'},
         'DYNAMO_CLOSED_EXACT_REF_REQUIRED')
    name = value['relative_path']
    need(type(name) is str and bool(name) and '\\' not in name and ':' not in name and '\0' not in name
         and not name.startswith('/') and PurePosixPath(name).as_posix() == name
         and all(part not in ('', '.', '..') and part.rstrip(' .') == part for part in name.split('/')),
         'DYNAMO_CANONICAL_LOCAL_SOURCE_PATH_REQUIRED')
    pin(value)
    return dict(value)


def _dy_document(raw):
    def pairs(items):
        result = {}
        for key, value in items:
            need(key not in result, 'DYNAMO_DUPLICATE_JSON_KEY')
            result[key] = value
        return result
    return json.loads(raw, object_pairs_hook=pairs,
                      parse_constant=lambda value: need(False, 'DYNAMO_NONFINITE_JSON_NUMBER'))


def _dy_refs(values):
    need(type(values) is list, 'DYNAMO_EXPLICIT_FINITE_REF_VECTOR_REQUIRED')
    result = {}
    for value in values:
        value = _dy_ref(value)
        need(value['relative_path'] not in result, 'DYNAMO_DUPLICATE_SOURCE_REF')
        result[value['relative_path']] = value
    return result


def _dy_constants(raw, names, initial=None):
    """Read closed literal declarations; never execute an entry or its imports."""
    values, found = dict(initial or {}), set()
    def literal(node):
        if isinstance(node, ast.Constant):
            return node.value
        if isinstance(node, ast.Name) and node.id in values:
            return values[node.id]
        if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
            return literal(node.left) + literal(node.right)
        if isinstance(node, (ast.List, ast.Tuple, ast.Set)):
            result = [literal(item) for item in node.elts]
            return tuple(result) if isinstance(node, ast.Tuple) else set(result) if isinstance(node, ast.Set) else result
        if isinstance(node, ast.Dict):
            result = {}
            for key, value in zip(node.keys, node.values):
                key = literal(key)
                need(key not in result, 'DYNAMO_DUPLICATE_LITERAL_KEY')
                result[key] = literal(value)
            return result
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == 'frozenset' and len(node.args) == 1 and not node.keywords:
            return frozenset(literal(node.args[0]))
        raise ValueError('DYNAMO_LITERAL_DECLARATION_REQUIRED')
    for node in ast.parse(raw).body:
        if not isinstance(node, ast.Assign):
            continue
        for target in node.targets:
            if isinstance(target, ast.Name) and target.id in names:
                need(target.id not in found, 'DYNAMO_DUPLICATE_DECLARATION')
                values[target.id] = literal(node.value)
                found.add(target.id)
    need(found == set(names), 'DYNAMO_REQUIRED_DECLARATION_MISSING')
    return {name: values[name] for name in names}


def _dy_original_binding_validator(raw, relative_raw):
    """Use the selected original pure grammar, including its history rules."""
    from types import SimpleNamespace
    names = {'SCHEMA', 'COLLECTOR_FAMILY', 'CURRENT_COLLECTOR_PATHS', 'PRODUCT_COLLECTOR_PATHS',
             'RETAINED_CAPTURE_EXECUTE_AUTHORIZATION', 'HISTORY_PREFIX',
             'ORIGINAL_PROJECTION_REF', 'ORIGINAL_COMMIT', 'ORIGINAL_TREE', 'PERMITTED_USE', '_FIELDS'}
    namespace = _dy_constants(raw, names, {'PREFIX': RUNTIME})
    namespace.update(need=need, re=re, PurePosixPath=PurePosixPath,
                     _HEX=re.compile(r'[0-9a-f]{64}\Z'), _GIT=re.compile(r'[0-9a-f]{40}\Z'))
    relative = [node for node in ast.parse(relative_raw).body if isinstance(node, ast.FunctionDef) and node.name == 'relative']
    need(len(relative) == 1, 'DYNAMO_ORIGINAL_LOCAL_REF_VALIDATOR_REQUIRED')
    exec(compile(ast.Module(body=relative, type_ignores=[]), '<selected original relative validator>', 'exec'), namespace)
    wanted = {'_ref', '_key', '_refs', '_validate_binding'}
    nodes = [node for node in ast.parse(raw).body if isinstance(node, ast.FunctionDef) and node.name in wanted]
    need({node.name for node in nodes} == wanted, 'DYNAMO_ORIGINAL_CAPTURE_BINDING_VALIDATOR_REQUIRED')
    exec(compile(ast.Module(body=nodes, type_ignores=[]), '<selected original capture binding validator>', 'exec'), namespace)
    return SimpleNamespace(validate=namespace['_validate_binding'], constants=namespace)



_DY_ACTIVE_DATA_GRAPH = '.bounded/material_pipeline_intake_optimization_20261015_r1/validation/root1090_start69_parent_r1120_r1/r13_native_run_r1/MAS_User_Selected_Wall_Capture_A_R13_ACTIVE_2026101901.dyn'
_DY_ACTIVE_ENTRY_GUID = '773cd294-a612-4fc9-9943-9b2959a489de'
_DY_ACTIVE_NODE_GUID = 'f9ea680fb3a94489b33eaeeb3f499f29'
_DY_ACTIVE_PROFILE_SHA256 = '002529737134deef13723ff2d614488dcc3fe911faa82f39c265264a91d460a9'

def _dy_active_r13_sources(template_raw, caller_raw, bootstrap_raw):
    """Exact retained template plus separately registered invocation Data graph."""
    need(type(template_raw) is bytes and len(template_raw) == 47639 and
         hashlib.sha256(template_raw).hexdigest() == '7befb8ad1e2a47e8760e99e5aa7367ab8c6f6f4418cb783ba1d03dc1e48f35f9',
         'DYNAMO_IMMUTABLE_R13_TEMPLATE_CHANGED')
    graph = _dy_document(template_raw)
    old = [node for node in graph['Nodes'] if node.get('Id') == '1a68b58dfc3f44ee926b1d6ed56a784c']
    need(len(old) == 1 and len(old[0].get('Code', '').encode('utf-8')) == 33420 and
         hashlib.sha256(old[0]['Code'].encode('utf-8')).hexdigest() == '05e1941a6e00827d1f5082f61e7d50f7a75651354e88bf2911c2c4e13ad94427',
         'DYNAMO_RETAINED_TEMPLATE_HISTORICAL_CALLER_CHANGED')
    caller = _dy_constants(caller_raw, {'EXPECTED_ENTRY', 'CALLER_RELATIVE', 'GRAPH_RELATIVE', 'ENTRY_GUID',
        'NODE_GUID', 'GATE_NODE', 'NONCE_NODE', 'GRAPH_PROFILE_SHA256'})
    need(caller['CALLER_RELATIVE'] == _DY_ENTRY + 'node_caller.py' and caller['GRAPH_RELATIVE'] == _DY_ACTIVE_DATA_GRAPH
         and caller['ENTRY_GUID'] == _DY_ACTIVE_ENTRY_GUID and caller['NODE_GUID'] == _DY_ACTIVE_NODE_GUID
         and caller['GATE_NODE'] == 'ce5712d17d474993921a21b77e25b0ea'
         and caller['NONCE_NODE'] == '2fbb3edcd46244719d4163ddd37020c6'
         and caller['GRAPH_PROFILE_SHA256'] == _DY_ACTIVE_PROFILE_SHA256,
         'DYNAMO_EXACT_ACTIVE_GRAPH_REGISTRATION_CHANGED')
    boot = _dy_constants(bootstrap_raw, {'ENTRY_GUID', 'NODE_GUID', 'ACTIVE_GRAPH_RELATIVE', 'ACTIVE_GRAPH_PROFILE_SHA256'})
    need(boot == {'ENTRY_GUID': _DY_ACTIVE_ENTRY_GUID, 'NODE_GUID': _DY_ACTIVE_NODE_GUID,
        'ACTIVE_GRAPH_RELATIVE': _DY_ACTIVE_DATA_GRAPH, 'ACTIVE_GRAPH_PROFILE_SHA256': _DY_ACTIVE_PROFILE_SHA256},
        'DYNAMO_ACTIVE_GRAPH_BOOTSTRAP_REGISTRATION_CHANGED')
    return caller


def validate_dynamo_entry_dependency_closure(view, read_exact, external_fixed_refs):
    """Pure original-entry preflight over one qualified selected Source view.

    read_exact(strict3ref) must be the installer's original retained Source
    reader, for prepared or unchanged Source. Outside-Root bytes require explicit
    independently selected Source origins held by that reader. There is no P,
    latest, filesystem, import, process, Store, Host or HTTP fallback here.
    """
    need(view.runtime_relative == _DY_ROOT and callable(read_exact), 'DYNAMO_SELECTED_RUNTIME_BUILD_REQUIRED')
    external = _dy_refs(external_fixed_refs)
    need(not set(external).intersection(view.refs), 'DYNAMO_ROOT_AND_EXTERNAL_SOURCE_OVERLAP')
    seen, cache, edges = {}, {}, []
    qualified = _DY_QUALIFIED
    def source(ref, consumer):
        ref = _dy_ref(ref)
        name = ref['relative_path']
        if name in view.refs:
            need(view.member_ref(name) == ref, 'DYNAMO_ROOT_SELECTED_PIN_CHANGED:' + name)
            kind = 'Root_selected'
        else:
            need(external.get(name) == ref, 'DYNAMO_EXPLICIT_EXTERNAL_SOURCE_ORIGIN_REQUIRED:' + name)
            kind = 'original_exact_external'
        need(name not in seen or seen[name]['ref'] == ref, 'DYNAMO_CONFLICTING_CONSUMER_PIN:' + name)
        if name not in cache:
            raw = read_exact(ref)
            need(type(raw) is bytes and (len(raw), hashlib.sha256(raw).hexdigest()) == pin(ref),
                 'DYNAMO_RETAINED_SOURCE_BYTES_CHANGED:' + name)
            cache[name] = raw
            seen[name] = {'ref': ref, 'kind': kind}
        edges.append({'consumer': consumer, 'source': name})
        return cache[name]
    def selected(name, consumer):
        need(name in view.refs, 'DYNAMO_REQUIRED_ROOT_METADATA_MISSING:' + name)
        return source(view.member_ref(name), consumer)
    def anchored(name, consumer):
        count, sha = qualified[name]
        return source({'relative_path': name, 'bytes': count, 'sha256': sha}, consumer)
    binding_raw = selected(_DY_BINDING, 'Root capture source binding')
    binding = _dy_document(binding_raw)
    binder_raw = anchored(_DY_OWNER_BINDER, 'MultiWallAdmission same-package import')
    layout = _dy_current_collector_layout(binding, binder_raw)
    product = layout == 'product'
    entry = _DY_PRODUCT_ENTRY if product else _DY_ENTRY
    bridge_root = _DY_PRODUCT_BRIDGE if product else _DY_BRIDGE
    if product:
        qualified = {name: value for name, value in _DY_QUALIFIED.items()
                     if not name.startswith((_DY_ENTRY, _DY_BRIDGE))}
        qualified.update(_DY_PRODUCT_QUALIFIED)
    for name in qualified:
        anchored(name, 'qualified finite entry artifact')

    if product:
        need(entry + 'graph.dyn' in view.refs, 'DYNAMO_PRODUCT_TEMPLATE_MUST_BE_ROOT_SELECTED')
        caller = _dy_product_r13_sources(cache[entry + 'graph.dyn'],
            cache[entry + 'node_caller.py'], cache[entry + 'bootstrap.py'])
    else:
        need(_DY_ACTIVE_DATA_GRAPH not in view.refs and _DY_ACTIVE_DATA_GRAPH not in external,
             'DYNAMO_ACTIVE_GRAPH_DATA_MUST_NOT_BE_SELECTED_SOURCE')
        caller = _dy_active_r13_sources(cache[entry + 'MAS_User_Selected_Wall_Capture_A_R13_UNVALIDATED.dyn'],
            cache[entry + 'node_caller.py'], cache[entry + 'bootstrap.py'])
    source(caller['EXPECTED_ENTRY'], 'R13 embedded caller EXPECTED_ENTRY')
    need(caller['EXPECTED_ENTRY']['relative_path'] == entry + 'bootstrap.py', 'DYNAMO_BOOTSTRAP_PATH_CHANGED')
    boot = _dy_constants(cache[entry + 'bootstrap.py'], {'RUNTIME', 'HERE', 'MATERIAL_ENTRY', 'CODE_PINS', 'READ_LOCK_PIN', 'FEEDBACK_PINS'})
    need(boot['RUNTIME'] == _DY_ROOT and boot['HERE'] == entry, 'DYNAMO_BOOTSTRAP_RUNTIME_SCOPE_CHANGED')
    for group in ('CODE_PINS', 'FEEDBACK_PINS'):
        for ref in boot[group].values():
            source(ref, 'R13 bootstrap.' + group)
    material_raw = source(boot['MATERIAL_ENTRY'], 'R13 original material loader')
    material = _dy_constants(material_raw, {'RUNTIME_RELATIVE', 'INPUTS_PIN', 'CODE_PINS', 'ARTIFACT_PINS'})
    need(material['RUNTIME_RELATIVE'] == _DY_ROOT, 'DYNAMO_MATERIAL_LOADER_RUNTIME_CHANGED')
    source(material['INPUTS_PIN'], 'material loader retained Source primitive')
    for group in ('CODE_PINS', 'ARTIFACT_PINS'):
        for ref in material[group].values():
            source(ref, 'material loader.' + group)
    bridge = _dy_constants(cache[bridge_root + 'bridge_cli.py'], {'RUNTIME', 'HERE', 'PRIMITIVE', 'SOURCE_LOCK', 'CORE_PIN'})
    need(bridge['HERE'] == bridge_root and bridge['RUNTIME'] == _DY_ROOT and bridge['SOURCE_LOCK'] == boot['READ_LOCK_PIN']
         and bridge['CORE_PIN'] == boot['CODE_PINS']['contracts'] and bridge['PRIMITIVE'] == material['INPUTS_PIN'],
         'DYNAMO_R3_AND_PARENT_READER_CONTRACT_CHANGED')
    lock = _dy_document(source(bridge['SOURCE_LOCK'], 'R3 bridge main SOURCE_LOCK'))
    locked = _dy_r3_qualified_import_lock_values(lock, view.refs,
        product_bridge=view.member_ref(bridge_root + 'bridge_cli.py') if product else None)
    for ref in lock['files']:
        source(ref, 'R3 lock finite normal import')

    r5_graph = _dy_document(cache[_DY_R5 + 'MAS_Selected_Wall_Result_Client_R5_UNVALIDATED.dyn'])
    r5_nodes = [node for node in r5_graph['Nodes'] if 'Code' in node and node['Code'].encode('utf-8') == cache[_DY_R5 + 'node_caller.py']]
    need(len(r5_nodes) == 1, 'DYNAMO_R5_GRAPH_EMBEDDED_CALLER_CHANGED')
    r5_caller = _dy_constants(cache[_DY_R5 + 'node_caller.py'], {'EXPECTED_RELATIVE', 'EXPECTED_BYTES', 'EXPECTED_SHA'})
    source({'relative_path': r5_caller['EXPECTED_RELATIVE'], 'bytes': r5_caller['EXPECTED_BYTES'], 'sha256': r5_caller['EXPECTED_SHA']}, 'R5 embedded caller')
    r5 = _dy_constants(cache[_DY_R5 + 'bootstrap.py'], {'RUNTIME', 'HERE', 'MATERIAL_ENTRY', 'CODE_PINS', 'FEEDBACK_PINS'})
    need(r5['HERE'] == _DY_R5 and r5['RUNTIME'] == _DY_ROOT and r5['MATERIAL_ENTRY'] == boot['MATERIAL_ENTRY'],
         'DYNAMO_R5_GET_CLIENT_LOADER_SCOPE_CHANGED')
    for group in ('CODE_PINS', 'FEEDBACK_PINS'):
        for ref in r5[group].values():
            source(ref, 'R5 bootstrap.' + group)

    binder_pin = qualified[_DY_OWNER_BINDER]
    schema_pin = _DY_QUALIFIED[_DY_ENTRY + 'capture_source_binding.schema.json']
    binder_raw = source({'relative_path': _DY_OWNER_BINDER, 'bytes': binder_pin[0], 'sha256': binder_pin[1]}, 'MultiWallAdmission same-package import')
    source({'relative_path': _DY_OWNER_SCHEMA, 'bytes': schema_pin[0], 'sha256': schema_pin[1]}, 'MultiWallAdmission same-package schema')
    binding_raw = selected(_DY_BINDING, 'Root capture source binding')
    binding = _dy_document(binding_raw)
    env_raw = selected(_DY_ENV, 'selected ENV runtime')
    env = _dy_document(env_raw)
    manifest = _dy_document(selected(_DY_MANIFEST, 'selected active Source manifest'))
    need(env.get('schema_version') == 'mas-multiwall-runtime-dependency-vector/0.6-source' and env.get('fixture_only') is False,
         'DYNAMO_CURRENT_ENV_VECTOR_SCHEMA_REQUIRED')
    need(manifest.get('schema_version') == 'mas-seven-owner-complete-runtime-source/1.0', 'DYNAMO_CURRENT_SOURCE_MANIFEST_SCHEMA_REQUIRED')
    runtime_refs, active_refs = _dy_refs(env['files']), _dy_refs(manifest['files'])
    eco = _dy_document(selected(_DY_ECO, 'selected ECO runtime for its actual persistence consumer'))
    need(eco.get('schema_version') == 'mas-current-design-eco-runtime-dependency-vector/0.3-source' and eco.get('fixture_only') is False,
         'DYNAMO_CURRENT_ECO_VECTOR_SCHEMA_REQUIRED')
    eco_refs = _dy_refs(eco['files'])
    retired = {_DY_ENTRY.replace('user_entry_r13/', 'user_entry_r12/') + name for name in ('bootstrap.py', 'cycle.py', 'feedback.py', 'node_caller.py')}
    retired.update({_DY_BRIDGE.replace('material_library_read_bridge_r3/', 'material_library_read_bridge_r2/') + name
                    for name in ('READ_SOURCE_LOCK_R2.json', 'bridge_cli.py')})
    need(not any(retired.intersection(rows) for rows in (runtime_refs, active_refs, eco_refs)),
         'DYNAMO_RETIRED_R12_R2_IN_ACTIVE_IMPORT_ARRAY')
    active_required = [*boot['CODE_PINS'].values(), *boot['FEEDBACK_PINS'].values(), boot['MATERIAL_ENTRY'], boot['READ_LOCK_PIN'],
        {'relative_path': entry + 'bootstrap.py', 'bytes': qualified[entry + 'bootstrap.py'][0], 'sha256': qualified[entry + 'bootstrap.py'][1]},
        {'relative_path': entry + 'node_caller.py', 'bytes': qualified[entry + 'node_caller.py'][0], 'sha256': qualified[entry + 'node_caller.py'][1]},
        {'relative_path': _DY_OWNER_BINDER, 'bytes': binder_pin[0], 'sha256': binder_pin[1]},
        {'relative_path': _DY_OWNER_SCHEMA, 'bytes': schema_pin[0], 'sha256': schema_pin[1]}]
    for ref in active_required:
        need(runtime_refs.get(ref['relative_path']) == ref and active_refs.get(ref['relative_path']) == ref,
             'DYNAMO_ACTIVE_DIRECT_CONSUMER_MISSING_OR_STALE:' + ref['relative_path'])
    for name in _DY_SHARED_DIRECT:
        # The domain manifest intentionally does not enumerate every API/Web
        # wrapper. Use its actual declared scope, or the selected Root member;
        # do not invent a manifest entry or turn absence into a P fallback.
        # Some original persistence-runner Code is outside all three domain
        # arrays. It needs an independently qualified exact Source origin from
        # the Root-bound install profile, never a physical-runtime fallback.
        ref = view.member_ref(name) if name in view.refs else active_refs.get(name, runtime_refs.get(name, eco_refs.get(name, external.get(name))))
        need(ref is not None and all(rows.get(name, ref) == ref for rows in (active_refs, runtime_refs, eco_refs)),
             'DYNAMO_SHARED_HTTP_OWNER_STORE_CONSUMER_MISSING_OR_STALE:' + name)
        source(ref, 'existing shared HTTP/Owner/Store Code, no object constructed')
    for name in (_DY_R5 + item for item in ('bootstrap.py', 'node_caller.py', 'ui.py', 'MAS_Selected_Wall_Result_Client_R5_UNVALIDATED.dyn')):
        count, sha = qualified[name]
        need(runtime_refs.get(name) == {'relative_path': name, 'bytes': count, 'sha256': sha}, 'DYNAMO_R5_CURRENT_VECTOR_PIN_CHANGED:' + name)
    policy_raw = source(binding['assessment_policy_ref'], 'binding assessment policy')
    policy = _dy_document(policy_raw)
    need(view.context_identity['mode_id'] == 'material_mode' and
         json.loads(view.context_identity['current_binding']) == policy['current_binding'],
         'DYNAMO_SELECTED_MODE_OR_CURRENT_BINDING_CHANGED')
    need(binding['runtime_vector_ref'] == view.member_ref(_DY_ENV), 'DYNAMO_CAPTURE_RUNTIME_VIEW_JOIN_CHANGED')
    relative_raw = source(locked[RUNTIME + 'mas/eco_service_intake_candidate/file_custody.py'], 'original local exact-ref grammar')
    original = _dy_original_binding_validator(binder_raw, relative_raw)
    original.validate(binding, issuer=policy['issuer'], current_binding=policy['current_binding'],
        assessment_policy_ref=binding['assessment_policy_ref'], runtime_vector_ref=view.member_ref(_DY_ENV),
        original_refs=policy['capture_source_refs'])
    # These are explicit historical Source consumers in the original loader,
    # not additional active collectors or aliases that may become executable.
    root_members = {row['installed_relative_to_workspace']: row for row in view.root_members}
    for ref in binding['retained_capture_execute_authorization']['capture_source_refs']:
        need(ref['relative_path'] in view.refs, 'DYNAMO_ORIGINAL_RETAINED_SOURCE_NOT_ROOT_SELECTED')
        historical = [alias for alias in binding['historical_source_aliases'] if alias['canonical_ref'] == ref]
        if view.member_ref(ref['relative_path']) == ref:
            source(ref, 'original retained capture execute Source, never new collector')
        else:
            # The original validator above has already checked exact alias
            # coverage and old-byte identity. This is a Source read only;
            # current replacement bytes cannot stand in for retained bytes.
            need(len(historical) == 1, 'DYNAMO_EXACT_VALIDATED_RETAINED_CAPTURE_ALIAS_REQUIRED')
            retained = historical[0]['retained_ref']
            need(pin(retained) == pin(ref), 'DYNAMO_RETAINED_CAPTURE_ALIAS_OLD_BYTES_CHANGED')
            source(retained, 'same original retained capture Source through its exact historical alias')
    for alias in binding['historical_source_aliases']:
        origin, canonical, target = alias['source_origin'], alias['canonical_ref'], alias['retained_ref']
        need(origin['projection_ref']['relative_path'] in view.refs and target['relative_path'] in view.refs,
             'DYNAMO_HISTORICAL_SOURCE_ALIAS_NOT_ROOT_SELECTED')
        projection = _dy_document(source(origin['projection_ref'], 'original historical Source projection'))
        expected = {'source_path': origin['source_path'], 'installed_relative_to_workspace': canonical['relative_path'],
                    'git_blob': origin['git_blob'], 'bytes': canonical['bytes'], 'sha256': canonical['sha256']}
        need(projection.get('schema_version') == 'mas-exact-eco-consumer-source-projection/1.0' and
             projection.get('commit') == origin['commit'] and projection.get('tree') == origin['tree'] and
             projection.get('members', []).count(expected) == 1 and root_members[target['relative_path']]['git_blob'] == origin['git_blob'],
             'DYNAMO_ORIGINAL_HISTORICAL_SOURCE_MEMBERSHIP_CHANGED')
        raw = source(target, 'retained original alias Source, never active collector')
        need(hashlib.sha1(b'blob ' + str(len(raw)).encode('ascii') + b'\0' + raw).hexdigest() == origin['git_blob'],
             'DYNAMO_ORIGINAL_RETAINED_GIT_BLOB_CHANGED')
    for ref in binding['current_capture_source_refs']:
        need(runtime_refs.get(ref['relative_path']) == ref, 'DYNAMO_CURRENT_CAPTURE_NOT_IN_SELECTED_ENV')
        source(ref, 'Root current collector source')
    nr = _dy_document(selected(_DY_NR, 'original current nonrevocation'))
    need(nr.get('schema_version') == 'structure-mas-parameterized-multiwall-nonrevocation/1.0' and
         nr.get('status') == 'active_nonrevoked' and nr.get('current_binding') == policy['current_binding'] and
         nr.get('policy_ref') == binding['assessment_policy_ref'] and nr.get('runtime_vector_ref') == view.member_ref(_DY_ENV) and
         nr.get('capture_source_binding_ref') == view.member_ref(_DY_BINDING), 'DYNAMO_CURRENT_NONREVOCATION_COHORT_JOIN_CHANGED')
    # Other selected vector entries stay under the original whole-build Source
    # qualification and runtime/native/scientific gates; no payload is executed.
    for rows in (runtime_refs, active_refs, eco_refs):
        for name, ref in rows.items():
            if name in view.refs:
                need(view.member_ref(name) == ref, 'DYNAMO_ACTIVE_ROOT_MEMBER_PIN_CHANGED:' + name)
    # Use the same Python/Graph projection for the actual retained entry
    # artifacts, including their shared build API and this module's current
    # qualification map.  Own hashes alone do not validate embedded pins.
    artifact_names = [name for name in qualified
                      if name.startswith((entry, _DY_R5))
                      and name.endswith(('.py', '.dyn'))
                      and not name.endswith('/capture_source_binding.py')]
    artifact_names.extend((RUNTIME + 'standalone_runtime_r1/normal_entry_pool_bridge_r1.py',
                           RUNTIME + CLOSURE_MODULE))
    artifact_sources = {name: selected(name, 'same selected Python/Graph dependency index')
                        for name in artifact_names}
    artifact_index = validate_runtime_dependency_artifacts(view.refs, artifact_sources, external_fixed_refs,
        read_source=lambda ref: source(ref, 'reachable active typed Python/Graph dependency'))
    complete_index = validate_complete_runtime_dependency_index(
        view, lambda ref: source(ref, 'complete selected dependency index'), external_fixed_refs)
    need(set(external) == {name for name, row in seen.items() if row['kind'] == 'original_exact_external'},
         'DYNAMO_UNUSED_OR_MISSING_EXTERNAL_SOURCE_ORIGIN')
    return {'status': 'PASS_DYNAMO_ENTRY_TRANSITIVE_SOURCE_PREFLIGHT_ONLY',
        'source_identity': dict(view.source_identity), 'context_identity': dict(view.context_identity),
        'sources': seen, 'edges': edges, 'R3_finite_imports': len(locked),
        'complete_dependency_index': complete_index,
        'Python_Graph_dependency_index': artifact_index,
        'historical_refs_not_activated': True, 'R13_first_failure_close_and_native_guard_unchanged': True,
        'runtime_or_scientific_admission_created': False, 'Host_HTTP_Owner_Store_calls': 0}


# These are the current executable contract families, not a second registry of
# source hashes.  Their pins always come from the one selected build view.
# Append-only provenance fields in vectors are deliberately not active imports.
_INDEX_ROOT_SCHEMAS = {
    'COMMON_RUNTIME_VECTOR_R484.json': 'mas-new-model-finite-held-runtime-dependency-vector/1.0-source',
    'ECO_RUNTIME_VECTOR_R484.json': 'mas-current-design-eco-runtime-dependency-vector/0.3-source',
    'ENV_RUNTIME_VECTOR_R484.json': 'mas-multiwall-runtime-dependency-vector/0.6-source',
    'SOURCE_MANIFEST_CURRENT_R484.json': 'mas-seven-owner-complete-runtime-source/1.0',
    'ROOT_COMMON_BASE_SCOPED_READ_ADMISSION_R484.json': 'structure-mas-common-base-scoped-read-admission/1.0',
    'ROOT_CURRENT_CAPTURE_SOURCE_BINDING_R484.json': 'structure-mas-current-capture-source-binding/1.2',
    'ROOT_EIGHT_AGENT_CURRENT_G29_R484.json': 'structure-mas-eight-agent-owner-use/1.0',
    'ROOT_OBSERVATION_CURRENT_POLICY_R484.json': 'root-observation-proxy-policy/1.0',
    'ROOT_OWNER_BRIDGE_SOURCE_ACCEPTANCE_R484.json': 'structure-mas-seven-role-owner-bridge-acceptance/1.0',
    'ROOT_ENV_EXACT_SCIENTIFIC_NONREVOCATION_R484.json': 'structure-mas-parameterized-multiwall-nonrevocation/1.0',
    'ROOT_MATERIAL_PIPELINE_CURRENT_G29_R484.json': 'mas-material-pipeline-owner-policy/1.0',
    'ROOT_OBSERVATION_CURRENT_NONREVOCATION_R484.json': 'root-observation-proxy-nonrevocation/1.0',
    'ROOT_WEB_CURRENT_POLICY_R484.json': 'root-web-context-assets-policy/1.0',
    'ROOT_G29_NORMAL_OPERATION_TRANSITION_R484.json': 'structure-original-owner-normal-operation-transition/1.0',
    'ROOT_WEB_CURRENT_NONREVOCATION_R484.json': 'root-web-context-assets-nonrevocation/1.0',
}
_INDEX_ECO_POLICY = RUNTIME + 'mas/new_model_eco_execution_r1/root_binding/repeat_use_r1/ROOT_CURRENT_DESIGN_ECO_USE_POLICY_R1.json'
_INDEX_ECO_NONREVOCATION = RUNTIME + 'mas/new_model_eco_execution_r1/root_binding/repeat_use_r1/ROOT_CURRENT_DESIGN_ECO_USE_NONREVOCATION_R1.json'
_INDEX_SCHEMAS = {
    DEPENDENCY: 'mas-owner-bridge-dependencies/0.1-source-candidate',
    MANIFEST: 'mas-seven-role-owner-bridge-source-manifest/0.1-source-candidate',
    **{(RUNTIME + 'mas/production_owner_bridge_r1/root_binding/'
        'original67_history_recovery_20261018_r1/ROOT_EIGHT_AGENT_CURRENT_G29_R1037_R1.json'
        if name == 'ROOT_EIGHT_AGENT_CURRENT_G29_R484.json' else _DY_BINDING_BASE + name): schema
       for name, schema in _INDEX_ROOT_SCHEMAS.items()},
    _INDEX_ECO_POLICY: 'structure-mas-current-design-eco-use-policy/1.0',
    _INDEX_ECO_NONREVOCATION: 'structure-mas-current-design-eco-use-nonrevocation/1.0',
}
_INDEX_VECTOR_SCHEMAS = frozenset((
    'mas-new-model-finite-held-runtime-dependency-vector/1.0-source',
    'mas-current-design-eco-runtime-dependency-vector/0.3-source',
    'mas-multiwall-runtime-dependency-vector/0.6-source',
    'mas-seven-owner-complete-runtime-source/1.0',
))
_INDEX_CONTEXT_ROLE_OWNER = _DY_BINDING_BASE + 'ROOT_G29_NORMAL_OPERATION_TRANSITION_R484.json'
_INDEX_CONTEXT_SCHEMA = 'structure-mas-demo-context-original-owner-use/1.0'
_INDEX_ACTIVE_FIELDS = frozenset((
    'files', 'dependency_manifest', 'source_files', 'source_refs',
    'current_capture_source_refs', 'assessment_policy_ref', 'runtime_vector_ref',
    'source_manifest_ref', 'policy_ref', 'capture_source_binding_ref',
    'context_policy_ref', 'pipeline_policy_ref', 'original_eight_agent_policy_ref',
    'retained_context_policy_ref', 'retained_observation_policy_ref',
    'retained_r3_source_ref', 'retained_r4_source_ref', 'normal_history_DATA_ref',
    'current_design_policy_ref', 'implementation_policy_compatibility_ref',
))
_INDEX_TYPED_DATA_FIELDS = {
    'root-web-context-assets-policy/2.0': frozenset(('source_files', 'asset_manifest_ref',
        'retained_context_policy_ref', 'retained_observation_policy_ref')),
    'root-web-context-assets-nonrevocation/1.0': frozenset(('policy_ref',)),
    'mas-material-pipeline-owner-policy/1.0': frozenset(('source_files',
        'canonical_capture_source_refs', 'original_eight_agent_policy_ref')),
    'mas-original-owner-exact-normal-history-prefix/1.0': frozenset(('implementation_ref', 'generic_restart_contract_ref', 'unexpected_tail_recovery_ref', 'retired_unobserved_disposition_ref', 'normal_partial_history_continuation_ref')),
    'structure-generic-same-owner-ordinary-restart-recovery-contract/1.0': frozenset(),
    'mas-original-owner-unexpected-termination-disposition/1.0': frozenset(('implementation_ref', 'scope_ref', 'native_evidence_ref')),
    'structure-original-owner-unexpected-termination-scope/1.0': frozenset(('native_evidence_ref',)),
    'structure-original-owner-native-supervisor-start-refusal/1.0': frozenset(),
    'structure-exact-retired-owner-unknown-count-continuation-interface/1.0': frozenset(),
    'mas-original-owner-normal-partial-history-continuation/1.0': frozenset((
        'owning_interface_ref', 'closed_ledger_ref', 'closed_state_ref',
        'normal_close_native_ref', 'consumed_claim_copy_ref')),
    'structure-g2-normal-close-partial-history-continuation-interface/1.0': frozenset(),
    'mas-parameterized-original-lifecycle-native-observation/1.0': frozenset(),
    'mas-original61-unavailable-controller-native-observation/1.0': frozenset(),
}
_INDEX_TYPED_DATA_FOLLOW_FIELDS = frozenset((
    'normal_history_DATA_ref', 'unexpected_tail_recovery_ref', 'retired_unobserved_disposition_ref', 'scope_ref', 'native_evidence_ref',
    'normal_partial_history_continuation_ref', 'owning_interface_ref', 'generic_restart_contract_ref',
))


def _index_refs(selected_members, external_fixed_refs):
    need(isinstance(selected_members, Mapping), 'DEPENDENCY_INDEX_SELECTED_BUILD_REQUIRED')
    selected = {name: _dy_ref(dict(ref)) for name, ref in selected_members.items()}
    need(all(name == ref['relative_path'] for name, ref in selected.items()),
         'DEPENDENCY_INDEX_MEMBER_KEY_CHANGED')
    external = _dy_refs(external_fixed_refs)
    need(not set(selected).intersection(external), 'DEPENDENCY_INDEX_ROOT_FIXED_OVERLAP')
    return selected, external


def _index_context_ref(documents):
    """Resolve the active context role from the exact selected transition."""
    need(_INDEX_CONTEXT_ROLE_OWNER in documents, 'DEPENDENCY_INDEX_CONTEXT_ROLE_OWNER_REQUIRED')
    owner = _dy_document(documents[_INDEX_CONTEXT_ROLE_OWNER])
    need(type(owner) is dict and owner.get('schema_version') == _INDEX_SCHEMAS[_INDEX_CONTEXT_ROLE_OWNER],
         'DEPENDENCY_INDEX_CONTEXT_ROLE_OWNER_SCHEMA_REQUIRED')
    return _dy_ref(owner.get('context_policy_ref'))


def current_runtime_dependency_documents(selected_members, read_source, *, current_document_refs=()):
    """Read the finite current contract set and its explicitly bound context role.

    The original caller retains Source custody. No directory or schema scan and
    no historical policy selection is performed here.
    """
    selected, _ = _index_refs(selected_members, [])
    need(callable(read_source), 'DEPENDENCY_INDEX_ORIGINAL_RETAINED_READER_REQUIRED')
    documents = {}

    def read(name):
        need(name in selected, 'DEPENDENCY_INDEX_CURRENT_CONSUMER_NOT_SELECTED:' + name)
        raw = read_source(selected[name])
        need(type(raw) is bytes and pin(selected[name]) == (len(raw), hashlib.sha256(raw).hexdigest()),
             'DEPENDENCY_INDEX_ARTIFACT_OWN_PIN_CHANGED:' + name)
        documents[name] = raw

    for name in _INDEX_SCHEMAS:
        read(name)
    ref = _index_context_ref(documents)
    need(selected.get(ref['relative_path']) == ref, 'DEPENDENCY_INDEX_CONTEXT_ROLE_PIN_CHANGED')
    read(ref['relative_path'])
    need(type(current_document_refs) in (list, tuple), 'DEPENDENCY_INDEX_EXPLICIT_CURRENT_DOCUMENT_REFS_REQUIRED')
    for current in current_document_refs:
        current = _dy_ref(current)
        need(selected.get(current['relative_path']) == current, 'DEPENDENCY_INDEX_CURRENT_DOCUMENT_PIN_CHANGED')
        if current['relative_path'] not in documents:
            read(current['relative_path'])
    _index_documents(documents)
    return documents


def _index_documents(documents):
    need(type(documents) is dict and set(_INDEX_SCHEMAS) <= set(documents),
         'DEPENDENCY_INDEX_CURRENT_CONSUMER_SET_MISSING_OR_EXTRA')
    context_ref = _index_context_ref(documents)
    schemas = dict(_INDEX_SCHEMAS)
    need(context_ref['relative_path'] not in schemas, 'DEPENDENCY_INDEX_CONTEXT_ROLE_COLLISION')
    schemas[context_ref['relative_path']] = _INDEX_CONTEXT_SCHEMA
    need(set(schemas) <= set(documents), 'DEPENDENCY_INDEX_ACTIVE_CONTEXT_POLICY_MISSING')
    result = {}
    for name, raw in documents.items():
        need(type(raw) is bytes, 'DEPENDENCY_INDEX_ORIGINAL_DOCUMENT_BYTES_REQUIRED')
        doc = _dy_document(raw)
        need(type(doc) is dict and (doc.get('schema_version') == schemas[name]
             if name in schemas else doc.get('schema_version') in _INDEX_TYPED_DATA_FIELDS),
             'DEPENDENCY_INDEX_CURRENT_SCHEMA_REQUIRED:' + name)
        if 'fixture_only' in doc:
            need(doc['fixture_only'] is False, 'DEPENDENCY_INDEX_FIXTURE_IN_ACTIVE_BUILD')
        result[name] = doc
    for name in ('ROOT_OBSERVATION_CURRENT_POLICY_R484.json', 'ROOT_WEB_CURRENT_POLICY_R484.json'):
        need(result[_DY_BINDING_BASE + name].get('retained_context_policy_ref') == context_ref,
             'DEPENDENCY_INDEX_CURRENT_CONTEXT_ROLE_JOIN_CHANGED:' + name)
    historical = result[context_ref['relative_path']].get('compatible_saved_record_policy_refs', [])
    need(type(historical) is list and len(historical) <= 1,
         'DEPENDENCY_INDEX_EXACT_SAVED_POLICY_REFS_REQUIRED')
    for ref in historical:
        ref = _dy_ref(ref)
        need(ref['relative_path'] not in result, 'DEPENDENCY_INDEX_HISTORICAL_POLICY_IN_ACTIVE_DOCUMENTS')
    return result


def _index_walk(value, pointer=''):
    """Traverse nested arrays and JSON strings without executing embedded code."""
    if type(value) is dict:
        if {'relative_path', 'bytes', 'sha256'}.issubset(value):
            yield pointer, value
        for key, item in value.items():
            yield from _index_walk(item, pointer + '/' + key.replace('~', '~0').replace('/', '~1'))
    elif type(value) is list:
        for number, item in enumerate(value):
            yield from _index_walk(item, pointer + '/' + str(number))
    elif type(value) is str and value.lstrip().startswith(('{', '[')):
        # A malformed embedded contract is a refusal, never an ignored field.
        yield from _index_walk(_dy_document(value), pointer + '/@json')


def _index_active(doc):
    fields = _INDEX_TYPED_DATA_FIELDS.get(doc['schema_version'],
        {'files'} if doc['schema_version'] in _INDEX_VECTOR_SCHEMAS else _INDEX_ACTIVE_FIELDS)
    for key in doc:
        if key in fields:
            yield key, doc[key]


def declared_external_dependency_refs(selected_members, documents):
    """Read fixed refs from the same exact, already qualified declarations.

    This supplies the ordinary runtime reader; the installer independently
    supplies qualified Source origins for these refs.  It is not a path scan,
    a runtime fallback or permission to accept a caller's unpinned document.
    """
    parsed = _index_documents(documents)
    result = {}
    for doc in parsed.values():
        for key, value in _index_active(doc):
            if key not in ('files', 'source_files'):
                continue
            for pointer, value_ref in _index_walk(value, '/' + key):
                ref = _dy_ref({field: value_ref[field] for field in ('relative_path', 'bytes', 'sha256')})
                name = ref['relative_path']
                if name in selected_members:
                    continue
                need(name not in result or result[name] == ref,
                     'DEPENDENCY_INDEX_FIXED_DECLARATIONS_CONFLICT:' + name)
                result[name] = ref
    return list(result.values())


def _index_replace(value, refs):
    if type(value) is dict:
        result = {key: _index_replace(item, refs) for key, item in value.items()}
        if {'relative_path', 'bytes', 'sha256'}.issubset(value):
            current = refs.get(value['relative_path'])
            if current is not None:
                result['bytes'], result['sha256'] = current['bytes'], current['sha256']
        return result
    if type(value) is list:
        return [_index_replace(item, refs) for item in value]
    if type(value) is str and value.lstrip().startswith(('{', '[')):
        doc = _dy_document(value)
        changed = _index_replace(doc, refs)
        return value if doc == changed else json.dumps(changed, ensure_ascii=False, sort_keys=True, separators=(',', ':'))
    return value


def project_runtime_dependency_documents(selected_members, documents, external_fixed_refs, *, read_source=None):
    """Derive all current declaration pins from one already selected tuple map.

    This pure build operation never chooses or activates a build.  The owning
    composer supplies exact original documents and writes returned bytes only
    after its ordinary qualification/custody gates.  Root metadata consumes the
    same function, so a changed dependency also changes every current consumer.
    Historical sections and fixed external pins are preserved byte for byte.
    """
    selected, external = _index_refs(selected_members, external_fixed_refs)
    parsed = _index_documents(documents)
    need(set(parsed) <= set(selected), 'DEPENDENCY_INDEX_CURRENT_DOCUMENT_NOT_SELECTED')
    context_ref = _index_context_ref(documents)
    need(selected.get(context_ref['relative_path']) == context_ref,
         'DEPENDENCY_INDEX_CONTEXT_ROLE_PIN_CHANGED')
    for ref in parsed[context_ref['relative_path']].get('compatible_saved_record_policy_refs', []):
        need(selected.get(ref['relative_path']) == ref, 'DEPENDENCY_INDEX_SAVED_POLICY_PIN_CHANGED')
    documents = dict(documents)
    pending = list(parsed)
    for consumer in pending:
        for key, value in _index_active(parsed[consumer]):
            if key not in _INDEX_TYPED_DATA_FOLLOW_FIELDS:
                continue
            for _, declared in _index_walk(value):
                name = _dy_ref({field: declared[field] for field in ('relative_path', 'bytes', 'sha256')})['relative_path']
                if name in parsed:
                    continue
                need(name in selected and name.endswith('.json'), 'DEPENDENCY_INDEX_TYPED_DATA_NOT_SELECTED:' + name)
                need(callable(read_source), 'DEPENDENCY_INDEX_REACHABLE_TYPED_DATA_OMITTED:' + name)
                raw = read_source(selected[name])
                need(type(raw) is bytes and pin(selected[name]) == (len(raw), hashlib.sha256(raw).hexdigest()),
                     'DEPENDENCY_INDEX_TYPED_DATA_BYTES_CHANGED:' + name)
                doc = _dy_document(raw)
                need(type(doc) is dict and doc.get('schema_version') in _INDEX_TYPED_DATA_FIELDS,
                     'DEPENDENCY_INDEX_TYPED_DATA_SCHEMA_REQUIRED:' + name)
                if 'fixture_only' in doc:
                    need(doc['fixture_only'] is False, 'DEPENDENCY_INDEX_FIXTURE_IN_ACTIVE_BUILD')
                documents[name], parsed[name] = raw, doc
                pending.append(name)
    generic = CURRENT_DATA in parsed and 'generic_restart_contract_ref' in parsed[CURRENT_DATA]
    if generic:
        need(pin(selected[CURRENT_DATA]) == GENERIC_HISTORY_PIN
            and (len(documents[CURRENT_DATA]), hashlib.sha256(documents[CURRENT_DATA]).hexdigest()) == GENERIC_HISTORY_PIN
            and pin(parsed[CURRENT_DATA]['implementation_ref']) == GENERIC_HISTORICAL_READER_PIN,
            'DEPENDENCY_INDEX_EXACT_ISSUED_GENERIC_HISTORY_REQUIRED')
        for name in (READER, RUNTIME + 'standalone_runtime_r1/unexpected_termination_recovery_r1.py'):
            need(name in selected and callable(read_source), 'DEPENDENCY_INDEX_GENERIC_CURRENT_CODE_REQUIRED:' + name)
            raw = read_source(selected[name])
            need(type(raw) is bytes and pin(selected[name]) == (len(raw), hashlib.sha256(raw).hexdigest()),
                'DEPENDENCY_INDEX_GENERIC_CURRENT_CODE_PIN_CHANGED:' + name)
    # Unchanged fixed dependencies belong to their existing owning contracts.
    # They are not silently promoted into Root Source membership or reread as
    # scientific payloads.  Exact Source origins for an actual read remain the
    # caller's responsibility and are checked by read_exact below.
    declared_fixed = _dy_refs(declared_external_dependency_refs(selected, documents))
    need(all(name not in declared_fixed or declared_fixed[name] == ref
             for name, ref in external.items()), 'DEPENDENCY_INDEX_EXTERNAL_CONTRACT_PIN_CONFLICT')
    refs = {**declared_fixed, **external, **selected}
    result, visiting, edges = {}, set(), []

    def generate(name):
        if name in result:
            return
        need(name not in visiting, 'DEPENDENCY_INDEX_CURRENT_REFERENCE_CYCLE:' + name)
        visiting.add(name)
        doc = parsed[name]
        if generic and name == CURRENT_DATA:
            for dependency in (READER, RUNTIME + 'standalone_runtime_r1/unexpected_termination_recovery_r1.py'):
                edges.append({'consumer': name, 'json_pointer': '/@qualified_current_Code',
                    'dependency': dependency, 'kind': 'Root_selected_current_Code'})
        for key, value in _index_active(doc):
            for pointer, ref in _index_walk(value, '/' + key):
                _dy_ref({field: ref[field] for field in ('relative_path', 'bytes', 'sha256')})
                dependency = ref['relative_path']
                if dependency in parsed:
                    generate(dependency)
                if dependency in refs:
                    edges.append({'consumer': name, 'json_pointer': pointer,
                                  'dependency': dependency,
                                   'kind': ('historical_provenance' if generic and key == 'implementation_ref'
                                            and doc['schema_version'] in (DATA_SCHEMA, 'mas-original-owner-unexpected-termination-disposition/1.0') else
                                            'Root_selected' if dependency in selected else
                                           'original_exact_external' if dependency in external else
                                           'owning_contract_fixed')})
        changed = dict(doc)
        for key, value in _index_active(doc):
            historical_code = generic and key == 'implementation_ref' and doc['schema_version'] in (
                DATA_SCHEMA, 'mas-original-owner-unexpected-termination-disposition/1.0')
            changed[key] = value if historical_code else _index_replace(value, refs)
        raw = documents[name] if changed == doc else (
            json.dumps(changed, ensure_ascii=False, sort_keys=True, indent=2) + '\n').encode('utf-8')
        result[name] = raw
        refs[name] = {'relative_path': name, 'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}
        visiting.remove(name)

    for name in documents:
        generate(name)
    return {'documents': result, 'refs': {name: refs[name] for name in documents},
            'reverse_edges': edges,
            'changed_documents': [name for name in documents if result[name] != documents[name]],
            'Root_or_external_source_classification_preserved': True,
            'historical_provenance_rebound_or_activated': False}


def validate_complete_runtime_dependency_index(view, read_exact, external_fixed_refs, *, current_document_refs=()):
    """Validate the same build index at pre-write, entry and retained-reader seams.

    Only explicit selected current contracts and their declared Owner sources
    are read.  No filesystem discovery, Store constructor, HTTP request, model
    operation or scientific calculation occurs.  The caller retains native
    protection and supplies the original exact reader; cached bytes do not
    replace that protection or the qualified artifact's own pin.
    """
    selected, external = _index_refs(view.refs, external_fixed_refs)
    need(callable(read_exact), 'DEPENDENCY_INDEX_ORIGINAL_RETAINED_READER_REQUIRED')
    cache = {}

    def read(ref):
        name = ref['relative_path']
        expected = selected.get(name, external.get(name))
        need(expected == ref, 'DEPENDENCY_INDEX_STALE_OR_UNREGISTERED_SOURCE:' + name)
        if name not in cache:
            raw = read_exact(ref)
            need(type(raw) is bytes and pin(ref) == (len(raw), hashlib.sha256(raw).hexdigest()),
                 'DEPENDENCY_INDEX_ARTIFACT_OWN_PIN_CHANGED:' + name)
            cache[name] = raw
        return cache[name]

    documents = current_runtime_dependency_documents(selected, read, current_document_refs=current_document_refs)
    parsed = _index_documents(documents)
    for name in (DEPENDENCY, MANIFEST):
        rows = _dy_refs([{key: row[key] for key in ('relative_path', 'bytes', 'sha256')}
                         for row in parsed[name]['files']])
        for ref in rows.values():
            read(ref)
    generated = project_runtime_dependency_documents(selected, documents, external_fixed_refs, read_source=read)
    for name in generated['documents']:
        if name not in documents:
            documents[name] = read(selected[name])
        need(generated['documents'][name] == documents[name],
             'DEPENDENCY_INDEX_STALE_CURRENT_CONSUMER:' + name)
        need(generated['refs'][name] == selected[name],
             'DEPENDENCY_INDEX_DOCUMENT_SELF_PIN_CHANGED:' + name)
    need(parsed[_INDEX_ECO_POLICY]['current_design_policy_ref'] == parsed[_DY_BINDING]['assessment_policy_ref'],
         'DEPENDENCY_INDEX_ECO_CURRENT_DESIGN_POLICY_JOIN_CHANGED')
    need(parsed[_INDEX_ECO_NONREVOCATION]['policy_ref'] == selected[_INDEX_ECO_POLICY],
         'DEPENDENCY_INDEX_ECO_NONREVOCATION_POLICY_JOIN_CHANGED')
    return {'status': 'PASS_COMPLETE_SELECTED_DEPENDENCY_INDEX_SOURCE_ONLY',
            'current_documents': len(documents),
            'Owner_direct_dependencies': len(parsed[DEPENDENCY]['files']),
            'Owner_own_source_members': len(parsed[MANIFEST]['files']),
            'current_reverse_edges': generated['reverse_edges'],
            'exact_raw_sources_checked': len(cache),
            'one_selected_tuple_map': True, 'native_protection_owned_by_original_reader': True,
            'historical_provenance_rebound_or_activated': False,
            'Native_Store_HTTP_Host_or_scientific_calls': 0}


def _artifact_literal(node, values):
    """Entry bridge's finite declaration subset; no call, eval or application."""
    if isinstance(node, ast.Constant):
        return node.value
    if isinstance(node, ast.Name) and node.id in values:
        return values[node.id]
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
        left, right = _artifact_literal(node.left, values), _artifact_literal(node.right, values)
        if type(left) is type(right) is str:
            return left + right
    if isinstance(node, (ast.List, ast.Tuple)):
        result = [_artifact_literal(item, values) for item in node.elts]
        return tuple(result) if isinstance(node, ast.Tuple) else result
    if isinstance(node, ast.Dict):
        result = {}
        for key, value in zip(node.keys, node.values):
            if key is None:
                raise ValueError('Nonliteral pin declaration')
            key = _artifact_literal(key, values)
            if key in result:
                raise ValueError('Duplicate literal declaration key')
            result[key] = _artifact_literal(value, values)
        return result
    raise ValueError('Nonliteral pin declaration')


_ARTIFACT_ACTIVE_PIN_DECLARATIONS = frozenset((
    'MATERIAL_ENTRY', 'INPUTS_PIN', 'CODE_PINS', 'FEEDBACK_PINS', 'ARTIFACT_PINS',
    'PRIMITIVE', 'SOURCE_LOCK', 'CORE_PIN', 'READ_LOCK_PIN', 'PRODUCT_ENVIRONMENT_PIN',
    'SHARED_BUILD_PIN', 'EXPECTED_ENTRY', 'EXPECTED_RELATIVE', 'EXPECTED_BYTES', 'EXPECTED_SHA',
    'CATALOGUE_PIN', 'OWNER_TRANSPORT_PIN', 'LIFECYCLE_PIN', 'MIGRATION_HISTORY_PIN',
    'MANAGED_MANUAL_REFRESH_PIN',
))


def _managed_module_mvid(raw):
    """Read the ECMA-335 Module.Mvid GUID without loading or executing the DLL."""
    import struct
    import uuid
    need(type(raw) is bytes, 'DEPENDENCY_MANAGED_ORIGINAL_BYTES_REQUIRED')
    def u16(offset): return struct.unpack_from('<H', raw, offset)[0]
    def u32(offset): return struct.unpack_from('<I', raw, offset)[0]
    try:
        need(raw[:2] == b'MZ', 'DEPENDENCY_MANAGED_PE_REQUIRED')
        pe = u32(60)
        need(raw[pe:pe + 4] == b'PE\0\0', 'DEPENDENCY_MANAGED_PE_REQUIRED')
        optional = pe + 24
        magic = u16(optional)
        need(magic in (0x10b, 0x20b), 'DEPENDENCY_MANAGED_PE_REQUIRED')
        sections = optional + u16(pe + 20)
        def rva(value):
            for index in range(u16(pe + 6)):
                row = sections + 40 * index
                start, size = u32(row + 12), max(u32(row + 8), u32(row + 16))
                if start <= value < start + size:
                    return u32(row + 20) + value - start
            raise ValueError('DEPENDENCY_MANAGED_RVA_REQUIRED')
        cli = rva(u32(optional + (96 if magic == 0x10b else 112) + 14 * 8))
        metadata = rva(u32(cli + 8))
        need(raw[metadata:metadata + 4] == b'BSJB', 'DEPENDENCY_MANAGED_METADATA_REQUIRED')
        cursor = metadata + 16 + ((u32(metadata + 12) + 3) & ~3)
        count = u16(cursor + 2)
        cursor += 4
        streams = {}
        for _ in range(count):
            offset, size = u32(cursor), u32(cursor + 4)
            end = raw.index(b'\0', cursor + 8)
            name = raw[cursor + 8:end].decode('ascii')
            need(name not in streams and metadata + offset + size <= len(raw), 'DEPENDENCY_MANAGED_STREAM_REQUIRED')
            streams[name] = (metadata + offset, size)
            cursor = (end + 4) & ~3
        table, _ = streams.get('#~', streams.get('#-', (None, None)))
        need(table is not None and '#GUID' in streams, 'DEPENDENCY_MANAGED_MODULE_REQUIRED')
        valid = struct.unpack_from('<Q', raw, table + 8)[0]
        need(valid & 1 and u32(table + 24) == 1, 'DEPENDENCY_MANAGED_SINGLE_MODULE_REQUIRED')
        rows = table + 24 + valid.bit_count() * 4
        string_size = 4 if raw[table + 6] & 1 else 2
        guid_size = 4 if raw[table + 6] & 2 else 2
        index = (u32 if guid_size == 4 else u16)(rows + 2 + string_size)
        start, size = streams['#GUID']
        need(index > 0 and index * 16 <= size, 'DEPENDENCY_MANAGED_MVID_REQUIRED')
        return str(uuid.UUID(bytes_le=raw[start + (index - 1) * 16:start + index * 16]))
    except (IndexError, KeyError, struct.error, UnicodeDecodeError) as error:
        raise ValueError('DEPENDENCY_MANAGED_METADATA_INVALID') from error


def _artifact_python_plan(name, raw, refs):
    need(type(raw) is bytes, 'DEPENDENCY_ARTIFACT_ORIGINAL_BYTES_REQUIRED')
    prefix = 3 if raw.startswith(b'\xef\xbb\xbf') else 0
    body, values, declarations, bindings = raw[prefix:], {}, {}, []
    tree = ast.parse(body, filename=name)
    # This module's current client cohort is the sole self-generation scope.
    # Original outside-Root and other historical/authority declarations are not
    # rewritten merely because their values look like a pin dictionary.
    current_scope = ({'_DY_QUALIFIED', '_DY_PRODUCT_QUALIFIED'} if name == RUNTIME + CLOSURE_MODULE else
                     set() if name == RUNTIME + 'standalone_runtime_r1/normal_entry_pool_bridge_r1.py'
                     else _ARTIFACT_ACTIVE_PIN_DECLARATIONS)
    if name == RUNTIME + 'dynamo/whole_wall_five_views_r1/current_capture_five_views_r1.py':
        current_scope = current_scope | {'FIXED_SOURCES'}

    def add(path, byte_node, sha_node, declaration):
        need(type(path) is str and path in refs, 'DEPENDENCY_ARTIFACT_TARGET_UNKNOWN:' + str(path))
        before = {'relative_path': path, 'bytes': _artifact_literal(byte_node, values),
                  'sha256': _artifact_literal(sha_node, values)}
        _dy_ref(before)
        bindings.append((path, byte_node, sha_node, declaration, before))

    def walk(node, declaration):
        if isinstance(node, ast.Dict):
            keys = [_artifact_literal(key, values) for key in node.keys]
            if set(keys) == {'relative_path', 'bytes', 'sha256'} and len(keys) == 3:
                items = dict(zip(keys, node.values))
                add(_artifact_literal(items['relative_path'], values), items['bytes'], items['sha256'], declaration)
                return
            for key, value in zip(keys, node.values):
                if type(key) is str and '/' in key and isinstance(value, ast.Tuple) and len(value.elts) == 2:
                    item = _artifact_literal(value, values)
                    if type(item[0]) is int and type(item[1]) is str and len(item[1]) == 64:
                        add(key, value.elts[0], value.elts[1], declaration)
                        continue
                walk(value, declaration)
        elif isinstance(node, (ast.List, ast.Tuple)):
            for item in node.elts:
                walk(item, declaration)

    for statement in tree.body:
        if isinstance(statement, ast.Assign) and all(isinstance(item, ast.Name) for item in statement.targets):
            targets, node = [item.id for item in statement.targets], statement.value
        elif isinstance(statement, ast.AnnAssign) and isinstance(statement.target, ast.Name):
            targets, node = [statement.target.id], statement.value
        else:
            continue
        try:
            literal = _artifact_literal(node, values)
        except (ValueError, TypeError):
            if not current_scope.intersection(targets):
                continue
            keys = {item.value for item in ast.walk(node) if isinstance(item, ast.Constant) and type(item.value) is str}
            need(not {'relative_path', 'bytes', 'sha256'}.issubset(keys),
                 'DEPENDENCY_ARTIFACT_NONLITERAL_PIN_DECLARATION:' + targets[0])
            continue
        for target in targets:
            values[target], declarations[target] = literal, node
        if current_scope.intersection(targets):
            if name == RUNTIME + 'dynamo/whole_wall_five_views_r1/current_capture_five_views_r1.py' and targets == ['FIXED_SOURCES']:
                need(isinstance(node, ast.Dict), 'DEPENDENCY_ARTIFACT_CURRENT_DISPLAY_FIXED_SOURCES_REQUIRED')
                keys = [_artifact_literal(key, values) for key in node.keys]
                need(keys.count('dimension_source') == 1, 'DEPENDENCY_ARTIFACT_CURRENT_DISPLAY_DIMENSION_REQUIRED')
                walk(node.values[keys.index('dimension_source')], 'FIXED_SOURCES.dimension_source')
            else:
                walk(node, targets[0])
    if name == RUNTIME + CLOSURE_MODULE:
        need(current_scope <= set(declarations), 'DEPENDENCY_ARTIFACT_CURRENT_DECLARATION_SCOPE_MISSING:' + name)
    split = {'EXPECTED_RELATIVE', 'EXPECTED_BYTES', 'EXPECTED_SHA'}
    if split.intersection(declarations):
        need(split <= set(declarations), 'DEPENDENCY_ARTIFACT_SPLIT_PIN_INCOMPLETE:' + name)
        add(values['EXPECTED_RELATIVE'], declarations['EXPECTED_BYTES'], declarations['EXPECTED_SHA'], 'EXPECTED_RELATIVE/BYTES/SHA')
    graph = values.get('GRAPH_RELATIVE')
    if graph is None and 'EXPECTED_GRAPH' in values:
        need(type(values['EXPECTED_GRAPH']) is str and '/' not in values['EXPECTED_GRAPH'] and '\\' not in values['EXPECTED_GRAPH'],
             'DEPENDENCY_ARTIFACT_GRAPH_NAME_CHANGED')
        graph = name.rsplit('/', 1)[0] + '/' + values['EXPECTED_GRAPH']
    retained_template = None
    if name == _DY_ENTRY + 'node_caller.py' and graph == _DY_ACTIVE_DATA_GRAPH:
        need(graph not in refs and values.get('ENTRY_GUID') == _DY_ACTIVE_ENTRY_GUID and values.get('NODE_GUID') == _DY_ACTIVE_NODE_GUID
             and values.get('GATE_NODE') == 'ce5712d17d474993921a21b77e25b0ea'
             and values.get('NONCE_NODE') == '2fbb3edcd46244719d4163ddd37020c6'
             and values.get('GRAPH_PROFILE_SHA256') == _DY_ACTIVE_PROFILE_SHA256,
             'DEPENDENCY_ARTIFACT_EXACT_ACTIVE_GRAPH_DATA_REGISTRATION_REQUIRED')
        retained_template = _DY_ENTRY + 'MAS_User_Selected_Wall_Capture_A_R13_UNVALIDATED.dyn'
        need(retained_template in refs, 'DEPENDENCY_ARTIFACT_RETAINED_TEMPLATE_REQUIRED')
        graph = None
    elif name == _DY_PRODUCT_ENTRY + 'node_caller.py':
        need(graph == _DY_PRODUCT_ENTRY + 'graph.dyn'
             and values.get('ENTRY_GUID') == _DY_ACTIVE_ENTRY_GUID
             and values.get('NODE_GUID') == _DY_ACTIVE_NODE_GUID
             and values.get('GATE_NODE') == 'ce5712d17d474993921a21b77e25b0ea'
             and values.get('NONCE_NODE') == '2fbb3edcd46244719d4163ddd37020c6'
             and values.get('GRAPH_PROFILE_SHA256') == _DY_PRODUCT_PROFILE_SHA256,
             'DEPENDENCY_ARTIFACT_EXACT_PRODUCT_GRAPH_REGISTRATION_REQUIRED')
    if graph is not None:
        need(type(graph) is str and graph in refs and graph.endswith('.dyn'),
             'DEPENDENCY_ARTIFACT_GRAPH_TARGET_UNKNOWN:' + str(graph))
    return {'body': body, 'prefix': raw[:prefix], 'bindings': bindings, 'graph': graph, 'retained_template': retained_template,
            'bootstrap_hash_input_node': values.get('BOOTSTRAP_HASH_INPUT_NODE'), 'expected_sha': values.get('EXPECTED_SHA')}


def _artifact_python_bytes(plan, refs):
    raw, total, starts, edits = plan['body'], 0, [], {}
    for line in raw.splitlines(keepends=True):
        starts.append(total); total += len(line)
    if 'managed_mvid' in plan:
        node, value = plan['managed_mvid']
        start = starts[node.lineno - 1] + node.col_offset
        end = starts[node.end_lineno - 1] + node.end_col_offset
        edits[(start, end)] = repr(value).encode('utf-8')
    for path, byte_node, sha_node, declaration, before in plan['bindings']:
        for key, node in (('bytes', byte_node), ('sha256', sha_node)):
            if before[key] == refs[path][key]:
                continue
            need(hasattr(node, 'end_lineno'), 'DEPENDENCY_ARTIFACT_AST_SOURCE_RANGE_REQUIRED')
            span = (starts[node.lineno - 1] + node.col_offset, starts[node.end_lineno - 1] + node.end_col_offset)
            value = refs[path][key]
            replacement = (str(value) if type(value) is int else json.dumps(value)).encode('utf-8')
            need(span not in edits or edits[span] == replacement, 'DEPENDENCY_ARTIFACT_PIN_RANGE_CONFLICT')
            edits[span] = replacement
    previous = len(raw)
    for (left, right), replacement in sorted(edits.items(), reverse=True):
        need(0 <= left <= right <= previous, 'DEPENDENCY_ARTIFACT_PIN_RANGES_OVERLAP')
        raw = raw[:left] + replacement + raw[right:]; previous = left
    result = plan['prefix'] + raw
    ast.parse(result)
    return result


def _artifact_graph_sites(raw):
    """Locate Code string tokens without reserializing any other Graph bytes."""
    text, decoder, sites = raw.decode('utf-8'), json.JSONDecoder(), []
    def whitespace(index):
        while index < len(text) and text[index] in ' \t\r\n':
            index += 1
        return index
    def parse(index, pointer):
        index = whitespace(index)
        if text[index] == '{':
            index, keys = whitespace(index + 1), set()
            if text[index] == '}':
                return index + 1
            while True:
                key, index = decoder.raw_decode(text, index)
                need(type(key) is str and key not in keys, 'DEPENDENCY_ARTIFACT_GRAPH_DUPLICATE_KEY')
                keys.add(key); index = whitespace(index)
                need(text[index] == ':', 'DEPENDENCY_ARTIFACT_GRAPH_JSON_REQUIRED')
                index = whitespace(parse(index + 1, pointer + '/' + key))
                if text[index] == '}':
                    return index + 1
                need(text[index] == ',', 'DEPENDENCY_ARTIFACT_GRAPH_JSON_REQUIRED'); index = whitespace(index + 1)
        if text[index] == '[':
            index, number = whitespace(index + 1), 0
            if text[index] == ']':
                return index + 1
            while True:
                index = whitespace(parse(index, pointer + '/' + str(number))); number += 1
                if text[index] == ']':
                    return index + 1
                need(text[index] == ',', 'DEPENDENCY_ARTIFACT_GRAPH_JSON_REQUIRED'); index = whitespace(index + 1)
        value, end = decoder.raw_decode(text, index)
        if pointer.endswith('/Code'):
            need(type(value) is str, 'DEPENDENCY_ARTIFACT_GRAPH_CODE_STRING_REQUIRED')
            sites.append((index, end, value, pointer))
        return end
    need(whitespace(parse(1 if text.startswith('\ufeff') else 0, '')) == len(text), 'DEPENDENCY_ARTIFACT_GRAPH_TRAILING_JSON')
    return text, sites


_NATIVE_LIFECYCLE = RUNTIME + 'mas/unified_assessment_r1/host_lifecycle/lifecycle_sources.json'

def _native_lifecycle_refs(document):
    need(type(document) is dict and document.get('schema_version') == 'mas-unified-host-lifecycle-sources/1.0',
         'DEPENDENCY_NATIVE_LIFECYCLE_SCHEMA_REQUIRED')
    groups = {key: document[key] for key in ('original_r13_bootstrap', 'original_r13_caller', 'module_sources', 'feedback_sources')}
    return [_dy_ref(value) for _, value in _index_walk(groups)]


def project_runtime_dependency_artifacts(selected_members, artifacts, external_fixed_refs, *, read_source=None):
    """Pure finite Python pins and embedded Graphs from the same selected index.

    Only qualified original bytes supplied by the caller are parsed. Bodies,
    historical/retired declarations and all non-Code Graph bytes are retained.
    Returned own pins feed project_runtime_dependency_documents, never literals
    supplied as replacement after hashes. No application Code is executed.
    """
    selected, external = _index_refs(selected_members, external_fixed_refs)
    need(type(artifacts) is dict and bool(artifacts) and all(name in selected and type(raw) is bytes
         and name.endswith(('.py', '.dyn', '.json')) for name, raw in artifacts.items()), 'DEPENDENCY_ARTIFACT_EXPLICIT_SELECTED_BYTES_REQUIRED')
    refs, plans, graph_callers, retained_templates = {**external, **selected}, {}, {}, {}
    working, locks, lifecycles, observed_external = dict(artifacts), {}, {}, set()
    # The selected native entry declares its own finite graph/Source cohort.
    if _NATIVE_LIFECYCLE in selected:
        need(callable(read_source), 'DEPENDENCY_NATIVE_LIFECYCLE_READER_REQUIRED')
        metadata_raw = read_source(selected[_NATIVE_LIFECYCLE])
        metadata = _dy_document(metadata_raw)
        _native_lifecycle_refs(metadata)
        caller = metadata['graph']['caller_relative_path']
        graph = metadata['graph']['relative_path']
        bootstrap = caller.rsplit('/', 1)[0] + '/bootstrap.py'
        for target in (_NATIVE_LIFECYCLE, bootstrap, caller, graph):
            need(target in selected, 'DEPENDENCY_NATIVE_COHORT_MEMBER_NOT_SELECTED:' + target)
            raw = metadata_raw if target == _NATIVE_LIFECYCLE else read_source(selected[target])
            need(type(raw) is bytes and pin(selected[target]) == (len(raw), hashlib.sha256(raw).hexdigest()),
                 'DEPENDENCY_NATIVE_COHORT_SOURCE_BYTES_CHANGED:' + target)
            working[target] = raw
    for name, raw in working.items():
        if name.endswith('.json'):
            value = _dy_document(raw)
            if name == _NATIVE_LIFECYCLE:
                _native_lifecycle_refs(value)
                lifecycles[name] = value
                continue
            need(type(value) is dict and set(value) == {'schema_version', 'scope', 'files'}
                 and value['schema_version'] == 'mas-revit-client-read-source-lock/1.0-source'
                 and value['scope'] == 'finite_import_sources_not_release_or_admission',
                 'DEPENDENCY_ARTIFACT_FINITE_IMPORT_LOCK_REQUIRED:' + name)
            _dy_refs(value['files'])
            locks[name] = value
    pending, visited, discovery = list(working), set(), []
    while pending:
        name = pending.pop(0)
        if name in visited:
            continue
        visited.add(name)
        raw = working[name]
        dependencies = []
        if name.endswith('.py'):
            plans[name] = _artifact_python_plan(name, raw, refs)
            managed = [binding for binding in plans[name]['bindings'] if binding[3] == 'MANAGED_MANUAL_REFRESH_PIN']
            if managed:
                need(len(managed) == 1 and callable(read_source), 'DEPENDENCY_MANAGED_SELECTED_READER_REQUIRED')
                assembly_ref = refs[managed[0][0]]
                assembly_raw = read_source(assembly_ref)
                need(type(assembly_raw) is bytes and pin(assembly_ref) == (len(assembly_raw), hashlib.sha256(assembly_raw).hexdigest()), 'DEPENDENCY_MANAGED_SELECTED_BYTES_CHANGED')
                tree = ast.parse(raw)
                nodes = [row.value for row in tree.body if isinstance(row, ast.Assign)
                         and any(isinstance(item, ast.Name) and item.id == 'MANAGED_MANUAL_REFRESH_MVID' for item in row.targets)]
                need(len(nodes) == 1 and isinstance(nodes[0], ast.Constant) and type(nodes[0].value) is str, 'DEPENDENCY_MANAGED_MVID_DECLARATION_REQUIRED')
                plans[name]['managed_mvid'] = (nodes[0], _managed_module_mvid(assembly_raw))
            dependencies.extend((path, declaration) for path, _, _, declaration, _ in plans[name]['bindings'])
            sibling = name.rsplit('/', 1)[0] + '/node_caller.py'
            if name.endswith(('/bootstrap.py', '/ui.py')) and sibling in selected:
                dependencies.append((sibling, 'same selected callable entry'))
            graph = plans[name]['graph']
            retained = plans[name]['retained_template']
            if retained is not None:
                boot = _DY_ENTRY + 'bootstrap.py'
                dependencies.extend(((retained, 'immutable registered template'), (boot, 'registered entry')))
                need(retained not in retained_templates,
                     'DEPENDENCY_ARTIFACT_EXACT_ACTIVE_GRAPH_COHORT_REQUIRED')
                retained_templates[retained] = name
            if graph is not None:
                dependencies.append((graph, 'embedded current caller'))
                need(graph not in graph_callers, 'DEPENDENCY_ARTIFACT_CURRENT_GRAPH_OMITTED_OR_DUPLICATE:' + graph)
                graph_callers[graph] = name
        elif name in locks:
            dependencies.extend((ref['relative_path'], 'finite import Source lock') for ref in locks[name]['files'])
        elif name in lifecycles:
            dependencies.extend((ref['relative_path'], 'native registered lifecycle Source') for ref in _native_lifecycle_refs(lifecycles[name]))
        for dependency, declaration in dependencies:
            discovery.append({'consumer': name, 'dependency': dependency, 'declaration': declaration,
                'kind': 'Root_selected' if dependency in selected else 'original_exact_external'})
            parse = dependency.endswith(('.py', '.dyn')) or dependency == _NATIVE_LIFECYCLE or declaration in ('SOURCE_LOCK', 'READ_LOCK_PIN')
            if not parse or dependency in working:
                continue
            need(callable(read_source), 'DEPENDENCY_ARTIFACT_REACHABLE_SOURCE_OMITTED:' + dependency)
            ref = refs[dependency]
            data = read_source(ref)
            need(type(data) is bytes and pin(ref) == (len(data), hashlib.sha256(data).hexdigest()),
                 'DEPENDENCY_ARTIFACT_REACHABLE_SOURCE_BYTES_CHANGED:' + dependency)
            if declaration in ('SOURCE_LOCK', 'READ_LOCK_PIN'):
                lock = _dy_document(data)
                need(type(lock) is dict and set(lock) == {'schema_version', 'scope', 'files'}
                     and lock['schema_version'] == 'mas-revit-client-read-source-lock/1.0-source'
                     and lock['scope'] == 'finite_import_sources_not_release_or_admission',
                     'DEPENDENCY_ARTIFACT_FINITE_IMPORT_LOCK_REQUIRED:' + dependency)
                _dy_refs(lock['files'])
                locks[dependency] = lock
            elif dependency == _NATIVE_LIFECYCLE:
                lifecycle = _dy_document(data)
                _native_lifecycle_refs(lifecycle)
                lifecycles[dependency] = lifecycle
            working[dependency] = data
            if dependency in external:
                observed_external.add(dependency)
            pending.append(dependency)
    for retained, caller in retained_templates.items():
        _dy_active_r13_sources(working[retained], working[caller], working[_DY_ENTRY + 'bootstrap.py'])
    need({name for name in working if name.endswith('.dyn')} == set(graph_callers) | set(retained_templates), 'DEPENDENCY_ARTIFACT_GRAPH_CALLER_COHORT_MISSING_OR_EXTRA')
    graph_sites = {}
    for graph, caller in graph_callers.items():
        text, sites = _artifact_graph_sites(working[graph])
        matched = [site for site in sites if site[2] == working[caller].decode('utf-8')]
        need(len(matched) == 1, 'DEPENDENCY_ARTIFACT_EXACT_EMBEDDED_CALLER_REQUIRED:' + graph)
        hash_site = None
        input_node = plans[caller]['bootstrap_hash_input_node']
        if input_node is not None:
            document = _dy_document(working[graph])
            nodes = [(i, row) for i, row in enumerate(document['Nodes']) if row['Id'] == input_node]
            need(len(nodes) == 1, 'DEPENDENCY_NATIVE_BOOTSTRAP_HASH_INPUT_REQUIRED')
            index, node = nodes[0]
            old = json.dumps(plans[caller]['expected_sha']) + ';'
            need(node.get('Code') == old, 'DEPENDENCY_NATIVE_BOOTSTRAP_HASH_INPUT_CHANGED')
            matches = [site for site in sites if site[3] == '/Nodes/' + str(index) + '/Code' and site[2] == old]
            need(len(matches) == 1, 'DEPENDENCY_NATIVE_BOOTSTRAP_HASH_SITE_REQUIRED')
            hash_site = matches[0]
        graph_sites[graph] = (text, matched[0], hash_site)
    result, visiting, edges = {}, set(), []
    def generate(name):
        if name in result:
            return
        need(name not in visiting, 'DEPENDENCY_ARTIFACT_CURRENT_REFERENCE_CYCLE:' + name)
        visiting.add(name)
        if name in plans:
            for dependency, byte_node, sha_node, declaration, before in plans[name]['bindings']:
                if dependency in working:
                    generate(dependency)
                edges.append({'consumer': name, 'declaration': declaration, 'dependency': dependency,
                              'kind': 'Root_selected' if dependency in selected else 'original_exact_external'})
            raw = _artifact_python_bytes(plans[name], refs)
        elif name in lifecycles:
            for ref in _native_lifecycle_refs(lifecycles[name]):
                dependency = ref['relative_path']
                if dependency in working:
                    generate(dependency)
                edges.append({'consumer': name, 'dependency': dependency, 'declaration': 'native registered lifecycle Source', 'kind': 'Root_selected'})
            changed = _index_replace(lifecycles[name], refs)
            raw = working[name] if changed == lifecycles[name] else (json.dumps(changed, ensure_ascii=False, indent=2) + '\n').encode('utf-8')
        elif name in locks:
            for ref in locks[name]['files']:
                dependency = ref['relative_path']
                if dependency in working:
                    generate(dependency)
            changed = dict(locks[name])
            changed['files'] = _index_replace(changed['files'], refs)
            raw = working[name] if changed == locks[name] else (
                json.dumps(changed, ensure_ascii=False, sort_keys=True, indent=2) + '\n').encode('utf-8')
        elif name in retained_templates:
            raw = working[name]
            edges.append({'consumer': name, 'declaration': '/Nodes/1/Code', 'dependency': retained_templates[name],
                'kind': 'immutable_template_historical_Code', 'historical_Code_pin': {'bytes': 33420,
                    'sha256': '05e1941a6e00827d1f5082f61e7d50f7a75651354e88bf2911c2c4e13ad94427'}})
        else:
            caller = graph_callers[name]; generate(caller)
            text, (left, right, old_code, pointer), hash_site = graph_sites[name]
            new_code = result[caller].decode('utf-8')
            edits = [(left, right, json.dumps(new_code, ensure_ascii=False))]
            if hash_site is not None:
                hleft, hright, _, _ = hash_site
                updated = _dy_constants(result[caller], {'EXPECTED_SHA'})
                edits.append((hleft, hright, json.dumps(json.dumps(updated['EXPECTED_SHA']) + ';')))
            for left, right, replacement in sorted(edits, reverse=True):
                text = text[:left] + replacement + text[right:]
            raw = text.encode('utf-8')
            _artifact_graph_sites(raw)
            edges.append({'consumer': name, 'declaration': pointer, 'dependency': caller, 'kind': 'embedded_current_Code'})
        need(name not in observed_external or raw == working[name],
             'DEPENDENCY_ARTIFACT_FIXED_ACTIVE_CONSUMER_REQUIRES_QUALIFIED_SUCCESSOR:' + name)
        result[name] = raw
        refs[name] = {'relative_path': name, 'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}
        visiting.remove(name)
    for name in working:
        generate(name)
    return {'artifacts': {name: raw for name, raw in result.items() if name in selected},
            'refs': {name: refs[name] for name in working if name in selected}, 'reverse_edges': edges + discovery,
            'changed_artifacts': [name for name in working if result[name] != working[name]],
            'reachable_active_artifacts': sorted(working), 'observed_fixed_active_artifacts': sorted(observed_external),
            'non_pin_Code_and_historical_declarations_preserved': True,
            'non_Code_Graph_original_bytes_preserved': True, 'application_Code_executed': False}


def validate_runtime_dependency_artifacts(selected_members, artifacts, external_fixed_refs, *, read_source=None):
    """Read-side check of the same finite projection, using held original bytes."""
    projected = project_runtime_dependency_artifacts(selected_members, artifacts, external_fixed_refs, read_source=read_source)
    for name, raw in projected['artifacts'].items():
        need(projected['refs'][name] == selected_members[name], 'DEPENDENCY_ARTIFACT_OWN_PIN_CHANGED:' + name)
    return {'status': 'PASS_SELECTED_PYTHON_GRAPH_DEPENDENCY_ARTIFACTS_SOURCE_ONLY',
            'current_artifacts': len(projected['artifacts']), 'reverse_edges': projected['reverse_edges'],
            'reachable_active_artifacts': projected['reachable_active_artifacts'],
            'observed_fixed_active_artifacts': projected['observed_fixed_active_artifacts'],
            'same_generation_and_read_index': True, 'application_Code_executed': False,
            'native_custody_owned_by_original_reader': True}


def project_complete_runtime_dependency_build(selected_members, artifacts, documents, external_fixed_refs, *, read_source=None):
    """Propagate Python/Graph own pins and then current JSON from that same index."""
    projected = project_runtime_dependency_artifacts(selected_members, artifacts, external_fixed_refs, read_source=read_source)
    selected = {name: dict(ref) for name, ref in selected_members.items()}
    selected.update(projected['refs'])
    documents = project_runtime_dependency_documents(selected, documents, external_fixed_refs, read_source=read_source)
    selected.update(documents['refs'])
    return {'artifacts': projected['artifacts'], 'documents': documents['documents'], 'refs': selected,
            'reverse_edges': projected['reverse_edges'] + documents['reverse_edges'],
            'changed_artifacts': projected['changed_artifacts'], 'changed_documents': documents['changed_documents'],
            'single_selected_tuple_index': True, 'historical_provenance_rebound_or_activated': False}


# Exact qualified registered-source alias import addition; no authority created.
_DY_R3_ORIGINAL60_PATHS = ('.bounded/mas_product_integrated_closure_r1/product_runtime_r1/mas/autonomous_business_scheduler.py', '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/mas/business_read_tools.py', '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/mas/business_role_registry.py', '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/mas/business_runtime.py', '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/mas/common_base_read_r2/__init__.py', '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/mas/common_base_read_r2/adapter.py', '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/mas/common_base_read_r2/contracts.py', '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/mas/common_base_read_r2/material_mode_common_base_v1.schema.json', '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/mas/component_display_ranges.py', '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/mas/component_heatmap.py', '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/mas/eco_cost_execution_r7/__init__.py', '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/mas/eco_cost_execution_r7/adapter.py', '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/mas/eco_cost_execution_r7/calculations.py', '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/mas/eco_cost_execution_r7/installed_cost_bridge.py', '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/mas/eco_functional_quantities.py', '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/mas/eco_maintenance_consumer_r1/adapter.py', '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/mas/eco_maintenance_consumer_r2/__init__.py', '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/mas/eco_maintenance_consumer_r2/adapter.py', '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/mas/eco_maintenance_preparation.py', '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/mas/eco_preparation_status.py', '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/mas/eco_project_inputs.py', '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/mas/eco_replacement_candidate_r1/__init__.py', '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/mas/eco_replacement_candidate_r1/consumer.py', '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/mas/eco_replacement_candidate_r1/schedule.py', '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/mas/eco_service_intake_candidate/__init__.py', '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/mas/eco_service_intake_candidate/contracts.py', '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/mas/eco_service_intake_candidate/file_custody.py', '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/mas/eco_service_intake_candidate/intake.py', '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/mas/eco_service_owner_r7/__init__.py', '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/mas/eco_service_owner_r7/adapter.py', '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/mas/eco_service_owner_r7/authority.py', '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/mas/eco_service_owner_r7/cost_facts.py', '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/mas/eco_service_owner_r7/project_inputs.py', '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/mas/eco_service_profile.py', '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/mas/env_candidate_execution_seam/__init__.py', '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/mas/env_candidate_execution_seam/api.py', '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/mas/env_candidate_execution_seam/owner_source_successor_r2/__init__.py', '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/mas/env_candidate_execution_seam/owner_source_successor_r2/adapter/__init__.py', '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/mas/env_candidate_execution_seam/owner_source_successor_r2/adapter/api.py', '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/mas/env_candidate_execution_seam/owner_source_successor_r2/adapter/request_preparation.py', '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/mas/env_candidate_execution_seam/owner_source_successor_r2/adapter/source_selection.py', '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/mas/env_candidate_execution_seam/request_preparation.py', '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/mas/env_candidate_owner_runner_r2/__init__.py', '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/mas/env_candidate_owner_runner_r2/existing_project.py', '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/mas/env_candidate_owner_runner_r2/fixed_runtime.py', '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/mas/env_candidate_slot_inputs.py', '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/mas/existing_project.py', '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/mas/live_status.py', '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/mas/mas_runtime.py', '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/mas/new_model_execution_candidate_r1/__init__.py', '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/mas/new_model_execution_candidate_r1/admission.py', '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/mas/new_model_execution_candidate_r1/api.py', '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/mas/new_model_execution_candidate_r1/archive.py', '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/mas/new_model_execution_candidate_r1/common_source.py', '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/mas/new_model_execution_candidate_r1/guard.py', '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/mas/new_model_execution_candidate_r1/inputs.py', '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/mas/new_model_execution_candidate_r1/owning_integration.py', '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/mas/new_model_execution_candidate_r1/policy.py', '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/mas/new_model_execution_candidate_r1/requests.py', '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/mas/new_model_execution_candidate_r1/transport.py')
_DY_R3_REGISTERED_ALIAS_PATHS = ('.bounded/mas_product_integrated_closure_r1/product_runtime_r1/mas/material_pipeline_integration_r1/__init__.py', '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/mas/material_pipeline_integration_r1/admission.py', '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/mas/material_pipeline_integration_r1/registered_source_aliases_r1.py')

def _dy_r3_legacy60_or63_import_lock_values(lock, selected_refs):
    need(type(lock) is dict and set(lock)=={'schema_version','scope','files'}
         and lock.get('schema_version')=='mas-revit-client-read-source-lock/1.0-source'
         and lock.get('scope')=='finite_import_sources_not_release_or_admission'
         and type(lock.get('files')) is list, 'DYNAMO_R3_EXACT_IMPORT_LOCK_SHAPE_REQUIRED')
    # New qualified Source selects the alias itself. Historical60 remains a
    # strict branch for its original Source, never a fallback for current63.
    addition = _DY_R3_REGISTERED_ALIAS_PATHS if _DY_R3_REGISTERED_ALIAS_PATHS[-1] in selected_refs else ()
    expected = _DY_R3_ORIGINAL60_PATHS + addition
    locked = _dy_refs(lock['files'])
    need(len(locked)==len(lock['files'])==len(expected)
         and tuple(row['relative_path'] for row in lock['files'])==expected,
         'DYNAMO_R3_ORIGINAL60_OR_EXACT_QUALIFIED_REGISTERED_ALIAS63_REQUIRED')
    if addition:
        need(all(name in selected_refs and locked[name]==selected_refs[name] for name in addition),
             'DYNAMO_R3_ADDITIONAL_THREE_MUST_JOIN_EXACT_SELECTED_SOURCE')
    return locked


# The current exact bridge cohort requires all three existing selected pool
# imports. Historical60/63 remain strict branches for their original bridge.
_DY_R3_SOURCE_POOL_PATHS = ('.bounded/mas_product_integrated_closure_r1/product_runtime_r1/standalone_runtime_r1/normal_entry_pool_bridge_r1.py', '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/standalone_runtime_r1/explicit_source_pool_r1.py', '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/standalone_runtime_r1/startup_diagnostics_r1.py')

def _dy_r3_qualified_import_lock_values(lock, selected_refs, *, product_bridge=None):
    if product_bridge is None:
        bridge = _DY_BRIDGE + 'bridge_cli.py'
        current = {'relative_path': bridge, 'bytes': _DY_QUALIFIED[bridge][0], 'sha256': _DY_QUALIFIED[bridge][1]}
        if selected_refs.get(bridge) != current:
            return _dy_r3_legacy60_or63_import_lock_values(lock, selected_refs)
    else:
        current = _dy_ref(product_bridge)
        need(current['relative_path'] == _DY_PRODUCT_BRIDGE + 'bridge_cli.py'
             and selected_refs.get(current['relative_path']) == current,
             'DYNAMO_EXACT_PRODUCT_R3_SELECTED_BRIDGE_REQUIRED')
    need(type(lock) is dict and set(lock)=={'schema_version','scope','files'}
         and lock.get('schema_version')=='mas-revit-client-read-source-lock/1.0-source'
         and lock.get('scope')=='finite_import_sources_not_release_or_admission'
         and type(lock.get('files')) is list, 'DYNAMO_R3_EXACT_IMPORT_LOCK_SHAPE_REQUIRED')
    expected = _DY_R3_ORIGINAL60_PATHS + _DY_R3_REGISTERED_ALIAS_PATHS + _DY_R3_SOURCE_POOL_PATHS
    locked = _dy_refs(lock['files'])
    need(len(locked)==len(lock['files'])==len(expected)==66
         and tuple(row['relative_path'] for row in lock['files'])==expected,
         'DYNAMO_R3_CURRENT_EXACT_QUALIFIED_SOURCE_POOL66_REQUIRED')
    need(all(name in selected_refs and locked[name]==selected_refs[name]
         for name in _DY_R3_REGISTERED_ALIAS_PATHS + _DY_R3_SOURCE_POOL_PATHS),
         'DYNAMO_R3_ADDITIONAL_SIX_MUST_JOIN_EXACT_SELECTED_SOURCE')
    return locked


_DY_PRODUCT_ENTRY = RUNTIME + 'dynamo/user_selected_wall_r13/'
_DY_PRODUCT_BRIDGE = RUNTIME + 'dynamo/material_library_read_bridge_r3/'
_DY_PRODUCT_PROFILE_SHA256 = '99d4cfb4d07747df83e8da3e89e77121a86acaba7990dca7a995b9d65f0f6dc5'


def _dy_current_collector_layout(binding, binder_raw):
    """Select one complete Root-bound layout; no union or prefix fallback."""
    paths = _dy_constants(binder_raw, {'CURRENT_COLLECTOR_PATHS', 'PRODUCT_COLLECTOR_PATHS'})
    current = frozenset(_dy_refs(binding['current_capture_source_refs']))
    if current == paths['CURRENT_COLLECTOR_PATHS']:
        return 'legacy'
    need(current == paths['PRODUCT_COLLECTOR_PATHS'], 'DYNAMO_EXACT_LEGACY29_OR_PRODUCT29_REQUIRED')
    return 'product'


def _dy_product_r13_sources(graph_raw, caller_raw, bootstrap_raw):
    """Immutable installed product graph, exact Script, and normal Manual input."""
    graph = _dy_document(graph_raw)
    caller = _dy_constants(caller_raw, {'EXPECTED_ENTRY', 'CALLER_RELATIVE', 'GRAPH_RELATIVE', 'ENTRY_GUID',
        'NODE_GUID', 'GATE_NODE', 'NONCE_NODE', 'GRAPH_PROFILE_SHA256'})
    need(caller['CALLER_RELATIVE'] == _DY_PRODUCT_ENTRY + 'node_caller.py'
         and caller['GRAPH_RELATIVE'] == _DY_PRODUCT_ENTRY + 'graph.dyn'
         and caller['ENTRY_GUID'] == _DY_ACTIVE_ENTRY_GUID and caller['NODE_GUID'] == _DY_ACTIVE_NODE_GUID
         and caller['GATE_NODE'] == 'ce5712d17d474993921a21b77e25b0ea'
         and caller['NONCE_NODE'] == '2fbb3edcd46244719d4163ddd37020c6'
         and caller['GRAPH_PROFILE_SHA256'] == _DY_PRODUCT_PROFILE_SHA256,
         'DYNAMO_EXACT_PRODUCT_GRAPH_REGISTRATION_CHANGED')
    boot = _dy_constants(bootstrap_raw, {'ENTRY_GUID', 'NODE_GUID', 'ACTIVE_GRAPH_RELATIVE', 'ACTIVE_GRAPH_PROFILE_SHA256'})
    need(boot == {'ENTRY_GUID': _DY_ACTIVE_ENTRY_GUID, 'NODE_GUID': _DY_ACTIVE_NODE_GUID,
        'ACTIVE_GRAPH_RELATIVE': _DY_PRODUCT_ENTRY + 'graph.dyn', 'ACTIVE_GRAPH_PROFILE_SHA256': _DY_PRODUCT_PROFILE_SHA256},
        'DYNAMO_PRODUCT_GRAPH_BOOTSTRAP_REGISTRATION_CHANGED')
    nodes = {row['Id']: row for row in graph['Nodes']}
    need(len(nodes) == len(graph['Nodes']) == 8 and graph.get('Uuid') == _DY_ACTIVE_ENTRY_GUID
         and graph['View']['Dynamo']['RunType'] == 'Manual'
         and nodes[_DY_ACTIVE_NODE_GUID].get('Engine') == 'CPython3'
         and len(nodes[_DY_ACTIVE_NODE_GUID].get('Inputs', [])) == 2
         and nodes[_DY_ACTIVE_NODE_GUID].get('Code', '').encode('utf-8') == caller_raw
         and nodes[caller['GATE_NODE']].get('Code') == 'false;'
         and re.fullmatch(r'[0-9]+;', nodes[caller['NONCE_NODE']].get('Code', '')),
         'DYNAMO_PRODUCT_EXACT_SCRIPT_MANUAL_FALSE_TEMPLATE_REQUIRED')
    return caller


_DY_PRODUCT_QUALIFIED = {'.bounded/mas_product_integrated_closure_r1/product_runtime_r1/dynamo/material_library_read_bridge_r3/bridge_cli.py': (12685, "ffb207b559fb30be860ce728025e2c9f02b542ef7efdcf6a672ef0deabff1095"), '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/dynamo/material_library_read_bridge_r3/READ_SOURCE_LOCK_R3.json': (16659, "45f13acfebf7dad6a123e44bcf1be7e1c81ff6f31cf52d26a39dbd5c7388a716"), '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/dynamo/user_selected_wall_r13/bootstrap.py': (100959, "882baccee55c6f12950dd50f07a6dc2be5ec02a501dbb1a07259bfa22528129e"), '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/dynamo/user_selected_wall_r13/node_caller.py': (46633, "e652712d3c2f7d6dd759a59541e3fcd2e5665e75a0db4afe165308e8ae047a45"), '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/dynamo/user_selected_wall_r13/cycle.py': (22144, "f7de5679978454c224cdd7857fe5d8c0d526a8c81fb6da01fa4418d96db97610"), '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/dynamo/user_selected_wall_r13/feedback.py': (6910, "9172594a2e243d760cb456201440e26b7dd046da28b7444758568afd5686dbad"), '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/dynamo/user_selected_wall_r13/graph.dyn': (61713, "f6f9f32e7fcf24c9916974f489dd0fe52af680d0de454991da3f527d36c9a5d8"), '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/dynamo/user_selected_wall_r13/connection_check.py': (3552, '29cc8002b8fba6083cd32b90c19fc4d017aa624f91a7b6c6fa30f03d9cc460b0')}
