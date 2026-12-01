"""One fixed reference tool on the original pipeline queue; GET never enters.

No service/Entry/SDK/Store construction. Current Root must select the new tool,
its whole raw command and exact retained Code before the fixed consumer import.
The command/Future and returned-byte publication last only this Owner lifetime.
An unknown delivery is read with GET; it is not a cross-restart retry grant.
"""
import copy
import hashlib
import importlib
from pathlib import Path
import sys
import types

from .admission import need
from .journal import canonical, _document, require_hash

COMMAND_SCHEMA = 'mas-original-native-reference-command/1.0'
DISPATCH_SCHEMA = 'mas-original-native-reference-dispatch/1.0'
OPERATION = 'pipeline_native_reference_once'
PURPOSE = 'EWIN_original_native_reference_ENV_and_non_temporal_ECO'
_FILES = {
    'binder': ('mas.native_reference_original_owner_r1.binding', 'native_reference_original_owner_r1/binding.py'),
    'borrowed': ('mas.lifecycle_rules_r1.borrowed', 'lifecycle_rules_r1/borrowed.py'),
    'contracts': ('mas.lifecycle_rules_r1.contracts', 'lifecycle_rules_r1/contracts.py'),
    'reference_consumer': ('mas.lifecycle_rules_r1.native_reference_test', 'lifecycle_rules_r1/native_reference_test.py'),
    'service_consumer': ('mas.eco_native_reference_port_r1.adapter', 'eco_native_reference_port_r1/adapter.py'),
    'native_custody': ('portable_transfer_native_r1', 'portable_transfer_native_r1.py')}


def parse_command(raw):
    need(type(raw) is bytes and bool(raw), 'NATIVE_REFERENCE_EXACT_RAW_COMMAND_REQUIRED')
    command = _document(raw)
    need(type(command) is dict and set(command) == {'schema_version', 'request_id', 'input_sha256', 'operation'}
         and command['schema_version'] == COMMAND_SCHEMA and command['operation'] == OPERATION
         and type(command['request_id']) is str and bool(command['request_id'].strip()),
         'NATIVE_REFERENCE_CLOSED_EXPLICIT_COMMAND_REQUIRED')
    require_hash(command['input_sha256'])
    return command


def _selection(service, command, raw_sha256):
    service._serial()
    need(service.fixture_only is False, 'NATIVE_REFERENCE_GENUINE_ORIGINAL_SERVICE_REQUIRED')
    authority = service.pipeline_authority
    journal = service._journals.get(command['input_sha256'])
    need(journal is not None and journal.authority is authority and journal.fixture_only is False,
         'NATIVE_REFERENCE_SAME_EXISTING_ENTRY_PENDING')
    current = authority.authorize(journal.entry, 'read_lifecycle_diagnostic', authority.capability)
    rows = [row for row in authority.policy.get('accepted_lifecycle_inputs', [])
            if row.get('input_sha256') == command['input_sha256'] and row.get('owner_scope') == current['owner_scope']]
    need(len(rows) == 1 and type(rows[0].get('native_reference_test_binding_ref')) is dict,
         'CURRENT_ROOT_NATIVE_REFERENCE_SCOPE_PENDING')
    selected_ref = rows[0]['native_reference_test_binding_ref']
    selected = authority._grain_root_document(selected_ref)
    need(type(selected) is dict and selected.get('purpose') == PURPOSE and selected.get('mode_id') == 'material_mode'
         and selected.get('current_binding') == authority.policy['current_binding']
         and selected.get('owner_scope') == current['owner_scope']
         and selected.get('input_sha256') == command['input_sha256']
         and selected.get('request_id') == command['request_id']
         and selected.get('command_sha256') == raw_sha256,
         'NATIVE_REFERENCE_EXACT_CURRENT_COMMAND_SCOPE_REQUIRED')
    return copy.deepcopy(selected_ref), selected


def _fixed_module(service, selected):
    """Same retained Owner source; fixed namespaces, never caller modules/exec.

    The two unchanged consumers use canonical mas.* imports. Namespace packages
    here execute no initializer and point only to this exact retained runtime.
    Existing foreign namespaces/modules are rejected rather than overwritten.
    Original short lifecycle modules/functions remain untouched.
    """
    authority = service.pipeline_authority
    runtime = Path(__file__).resolve().parents[2]
    mas_root = runtime / 'mas'
    expected = {}
    for role, (name, relative) in _FILES.items():
        target = mas_root / relative
        row = selected.get('code_members', {}).get(role)
        need(type(row) is dict and type(row.get('file_ref')) is dict,
             'NATIVE_REFERENCE_SELECTED_CODE_CLOSURE_PENDING')
        ref = row['file_ref']
        need(Path(ref['path']).resolve() == target.resolve(), 'NATIVE_REFERENCE_FIXED_CODE_ORIGIN_REQUIRED')
        logical = target.relative_to(authority.root).as_posix()
        raw = authority.sources.raw.get(logical)
        need(type(raw) is bytes and len(raw) == ref['bytes'] and hashlib.sha256(raw).hexdigest() == ref['sha256'],
             'NATIVE_REFERENCE_CODE_NOT_RETAINED_BY_CURRENT_ROOT')
        existing = sys.modules.get(name)
        need(existing is None or Path(existing.__file__).resolve() == target.resolve(),
             'NATIVE_REFERENCE_FOREIGN_MODULE_REFUSED')
        expected[name] = target
    packages = {'mas': mas_root, 'mas.lifecycle_rules_r1': mas_root / 'lifecycle_rules_r1',
        'mas.eco_native_reference_port_r1': mas_root / 'eco_native_reference_port_r1',
        'mas.native_reference_original_owner_r1': mas_root / 'native_reference_original_owner_r1'}
    # Check every already-loaded alias before creating even a namespace.
    for name, path in packages.items():
        existing = sys.modules.get(name)
        need(existing is None or (hasattr(existing, '__path__') and
             [Path(item).resolve() for item in existing.__path__] == [path.resolve()]),
             'NATIVE_REFERENCE_FOREIGN_NAMESPACE_REFUSED')
    for name, path in packages.items():
        if name not in sys.modules:
            package = types.ModuleType(name)
            package.__path__, package.__package__ = [str(path)], name
            sys.modules[name] = package
    # Native code is loaded by the same fixed original Owner module accessor;
    # no DLL call occurs until the separately authorized binder opens custody.
    authority.original.port._module('portable_transfer_native_r1')
    module = importlib.import_module('mas.native_reference_original_owner_r1.binding')
    for name, target in expected.items():
        actual = sys.modules.get(name)
        need(actual is not None and Path(actual.__file__).resolve() == target.resolve(),
             'NATIVE_REFERENCE_EXECUTED_CODE_ORIGIN_CHANGED')
    authority.replay()
    return module


def dispatch_on_existing_owner(service, envelope):
    """Called by service.handle only after dequeue on the original Owner thread."""
    need(type(envelope) is dict and set(envelope) == {'schema_version', 'request_id', 'command_utf8'}
         and envelope['schema_version'] == DISPATCH_SCHEMA and type(envelope['command_utf8']) is str,
         'NATIVE_REFERENCE_ORIGINAL_QUEUE_ENVELOPE_REQUIRED')
    raw = envelope['command_utf8'].encode('utf-8')
    command = parse_command(raw)
    need(command['request_id'] == envelope['request_id'], 'NATIVE_REFERENCE_DISPATCH_REQUEST_CHANGED')
    raw_sha = hashlib.sha256(raw).hexdigest()
    service._serial()
    records = service.__dict__.setdefault('_native_reference_commands', {})
    old = records.get(command['request_id'])
    need(old is None or old['command_sha256'] == raw_sha, 'NATIVE_REFERENCE_IDEMPOTENCY_CONFLICT')
    selected_ref, selected = _selection(service, command, raw_sha)
    fingerprint = {'binding_ref': selected_ref, 'policy_ref': copy.deepcopy(service.pipeline_authority.policy_ref)}
    if old is not None:
        need(old['selection'] == fingerprint, 'NATIVE_REFERENCE_CURRENT_SELECTION_CHANGED')
        return old['http_status'], old['response']
    # Consume before code import/Native/numeric work. Errors are retained as the
    # original typed response; never automatic re-execution in this lifetime.
    unknown = canonical({'schema_version': 'mas-original-native-reference-publication/1.0',
        'status': 'unknown', 'request_id': command['request_id'], 'command_sha256': raw_sha,
        'reason': 'ORIGINAL_REFERENCE_ATTEMPT_NOT_CONFIRMED_DO_NOT_RESUBMIT',
        'retry_authorized': False, 'Owner_lifetime_only': True})
    record = {'command_sha256': raw_sha, 'selection': fingerprint, 'state': 'attempted_unknown',
              'http_status': 503, 'response': unknown}
    records[command['request_id']] = record
    try:
        module = _fixed_module(service, selected)
        value = module.run_on_existing_pipeline_owner(pipeline_service=service,
            input_sha256=command['input_sha256'], request_id=command['request_id'], command_sha256=raw_sha)
        # Fresh original current selection is checked before publication too.
        need(_selection(service, command, raw_sha)[0] == selected_ref,
             'NATIVE_REFERENCE_EXIT_SELECTION_CHANGED')
        value = {'schema_version': 'mas-original-native-reference-publication/1.0',
            'status': 'source_native_reference_interface_test_returned', 'request_id': command['request_id'],
            'command_sha256': raw_sha, 'result': value, 'retry_authorized': False,
            'Owner_lifetime_only': True, 'Store_written': False, 'LLM_calls': 0, 'formal_solver_runs': 0}
        status, record['state'] = 200, 'returned'
    except Exception as error:
        status = 503
        value = {'schema_version': 'mas-original-native-reference-publication/1.0', 'status': 'unavailable',
            'reason': str(error), 'request_id': command['request_id'], 'command_sha256': raw_sha,
            'retry_authorized': False, 'numeric_outcome': 'unknown_do_not_resubmit',
            'Owner_lifetime_only': True, 'Store_written': False, 'LLM_calls': 0, 'formal_solver_runs': 0}
    response = canonical(value)
    record.update(http_status=status, response=response)
    service.__dict__.setdefault('public_native_reference_results', {})[raw_sha] = (status, response)
    return status, response
