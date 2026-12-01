"""Finite original-Owner binding for two separately qualified reference tests.

This is a candidate integration seam, not a grant or a scientific Owner. The
genuine current admission must select the exact Root binding member before any
input is opened. Its original Entry/loader supplies ENV and the original ECO
module. The unchanged native component retains every selected file/directory.
No discovery, fallback import, copied formula, Store operation or new pool.
"""
import copy
import json
from pathlib import PureWindowsPath
import re
import sys
import threading

from mas.lifecycle_rules_r1.borrowed import BorrowedFunction, OwnerCore
from mas.lifecycle_rules_r1.contracts import need, references, sha
from mas.lifecycle_rules_r1 import native_reference_test as reference
from mas.eco_native_reference_port_r1 import adapter as service

SCHEMA = 'mas-original-owner-native-reference-binding/1.0'
PURPOSE = 'EWIN_original_native_reference_ENV_and_non_temporal_ECO'
C_STATUS = 'C_ACCEPTED_FINITE_ENGINEERING_ONLY_NOT_ACTUAL_MATERIAL_NUMERIC_OR_CONSUMER_GRANT'
C_FINAL_PIN = (32335, 'bbda2e1a6243d805e9b570d430181ffa6b929fca69c86903ff42d4dd69eaab2b')
IDENTITY = {'authority_namespace_id': 'kit-col-base-v1',
            'permanent_object_id': 'M-EW-INTF-001', 'option_version': '1.0.0'}
PROFILE_ID = 'source-profile:sha256:369837802cd2f6b45a1f12670dd488320cda1bd5b1207c6fc46a3521ce8692f5'
USE_ID = 'use:sha256:462c326be47b6cee766b07b54d05598bbe74afb714186b871a464bfdec0b5c67'
PRIVATE_PORTS = {'eco.source': '_source', 'eco.quantity': '_quantity',
                 'eco.line': '_line', 'eco.price_decimal': 'decimal',
                 'eco.amount_lexeme': 'lexeme'}
PORT_BINDINGS = {'env.indicator_impact': {'module': reference.ENV_MODULE,
    'symbol': 'calculate_indicator_impact', 'reference_result': 'invoke'}}
for _key, _symbol in PRIVATE_PORTS.items():
    PORT_BINDINGS[_key] = {'module': reference.ECO_MODULE, 'symbol': _symbol}
    if _key in {'eco.source', 'eco.quantity', 'eco.line'}:
        PORT_BINDINGS[_key]['reference_result'] = 'provenance_only'
    if _key != 'eco.line':
        PORT_BINDINGS[_key]['separate_non_temporal_ECO_result'] = 'invoke'
CODE_MODULES = {
    'binder': __name__, 'native_custody': 'portable_transfer_native_r1',
    'borrowed': 'mas.lifecycle_rules_r1.borrowed',
    'contracts': 'mas.lifecycle_rules_r1.contracts',
    'reference_consumer': 'mas.lifecycle_rules_r1.native_reference_test',
    'service_consumer': 'mas.eco_native_reference_port_r1.adapter',
    'ENV_kernel': reference.ENV_MODULE, 'ECO_kernel': 'eco_cost_execution_r7.calculations'}
FIXED_CODE_PINS = {
    'native_custody': (14944, 'a9c3edda54a8ea49d536af87b21837f47c5739ab2d48c6fa7e67bf2e5f916454'),
    'ENV_kernel': (16917, reference.ENV_SHA), 'ECO_kernel': (20373, reference.ECO_SHA),
    'reference_consumer': (15329, 'b3dc8f90558724722d8c8107f132618e24e0a74c57c8bb657b069b90ab2ac9dd'),
    'service_consumer': (9620, '79bb676350441a00df1a68115eb4a44e1967b600d0463083e9c3a3055d89ca5d')}
DATA_ROLES = {'owner_projection', 'reference_request', 'service_request',
              'reference_expected', 'service_expected'}
BINDING_KEYS = {'schema_version', 'purpose', 'current_binding', 'mode_id',
    'owner_scope', 'input_sha256', 'request_id', 'command_sha256', 'object_identity', 'profile_id', 'use_id',
    'code_qualification_refs', 'expected_context_qualification_ref', 'C_engineering_acceptance', 'code_members',
    'data_members', 'directories', 'source_value_bindings', 'selection_refs', 'port_bindings'}


def _path(value):
    need(type(value) is str and value and '\x00' not in value
         and not value.startswith(('\\\\?\\', '\\\\.\\')), 'LOGICAL_ABSOLUTE_SOURCE_PATH_REQUIRED')
    result = PureWindowsPath(value)
    need(result.is_absolute() and result.drive.endswith(':') and '..' not in result.parts,
         'EXACT_LOCAL_SOURCE_PATH_NO_TRAVERSAL_REQUIRED')
    return str(result).casefold()


def _ref(value):
    need(type(value) is dict and set(value) == {'path', 'bytes', 'sha256'}, 'EXACT_WHOLE_FILE_REF_REQUIRED')
    _path(value['path'])
    need(type(value['bytes']) is int and value['bytes'] > 0, 'EXACT_POSITIVE_BYTE_COUNT_REQUIRED')
    sha(value['sha256'])
    return value


def _native_expectation(value, *, directory, pin=None):
    need(type(value) is dict and set(value) == {'identity', 'native_identity'}, 'FRESH_NATIVE_OBSERVATION_PENDING')
    identity, native = value['identity'], value['native_identity']
    need(type(identity) is dict and set(identity) == {'device', 'inode', 'nlink', 'size', 'mtime_ns'}
         and type(native) is dict and set(native) ==
         {'volume_serial', 'file_index', 'nlink', 'size', 'last_write_time', 'attributes'}
         and all(type(item) is int and item >= 0 for item in list(identity.values()) + list(native.values())),
         'COMPLETE_ORIGINAL_STAT_AND_WIN32_IDENTITY_REQUIRED')
    need(not native['attributes'] & 0x400 and bool(native['attributes'] & 0x10) == directory,
         'EXACT_NON_REPARSE_FILE_OR_DIRECTORY_REQUIRED')
    if not directory:
        need(identity['nlink'] == native['nlink'] == 1
             and identity['size'] == native['size'] == pin['bytes'], 'EXACT_SINGLE_LINK_FILE_AND_SIZE_REQUIRED')


def _member(value):
    need(type(value) is dict and set(value) == {'file_ref', 'source_origin', 'native_expectation'},
         'ROOT_SELECTED_FILE_ORIGIN_AND_NATIVE_EXPECTATION_REQUIRED')
    ref, origin = _ref(value['file_ref']), value['source_origin']
    need(type(origin) is dict and set(origin) == {'source_root', 'commit', 'tree', 'relative_path', 'git_blob', 'source_file_ref'},
         'EXACT_IMMUTABLE_SOURCE_ORIGIN_REQUIRED')
    need(type(origin['relative_path']) is str and bool(origin['relative_path']), 'EXACT_SOURCE_MEMBER_REQUIRED')
    root, relative = PureWindowsPath(origin['source_root']), PureWindowsPath(origin['relative_path'])
    _path(str(root))
    original = _ref(origin['source_file_ref'])
    need(not relative.is_absolute() and not relative.drive and '..' not in relative.parts
         and _path(str(root / relative)) == _path(original['path'])
         and (original['bytes'], original['sha256']) == (ref['bytes'], ref['sha256']), 'SOURCE_ORIGIN_PATH_CHANGED')
    # The current Root binding explicitly maps a retained physical copy to its
    # original immutable member. Matching hashes never discover/choose a copy.
    for key in ('commit', 'tree', 'git_blob'):
        need(type(origin[key]) is str and re.fullmatch('[0-9a-f]{40}', origin[key]), 'EXACT_GIT_ORIGIN_REQUIRED')
    _native_expectation(value['native_expectation'], directory=False, pin=ref)
    return value


def validate_binding(value, *, current_binding, owner_scope, input_sha256, request_id, command_sha256):
    """Pure shape/identity check. Only the genuine current Root loader authenticates it."""
    need(type(value) is dict and set(value) == BINDING_KEYS, 'EXACT_NATIVE_REFERENCE_BINDING_REQUIRED')
    need(value['schema_version'] == SCHEMA and value['purpose'] == PURPOSE
         and value['mode_id'] == 'material_mode' and value['current_binding'] == current_binding
         and value['owner_scope'] == owner_scope and value['input_sha256'] == input_sha256
         and value['request_id'] == request_id and value['command_sha256'] == command_sha256,
         'CURRENT_OWNER_MODE_SCOPE_AND_EXACT_INPUT_REQUIRED')
    sha(input_sha256)
    sha(command_sha256)
    need(type(request_id) is str and bool(request_id.strip()), 'EXACT_ORIGINAL_COMMAND_ID_REQUIRED')
    need(value['object_identity'] == IDENTITY and value['profile_id'] == PROFILE_ID
         and value['use_id'] == USE_ID, 'EXACT_EWIN_PROFILE_AND_SELECTED_USE_REQUIRED')
    references(value['code_qualification_refs'])
    references([value['expected_context_qualification_ref']])
    references(value['selection_refs'])
    need(value['port_bindings'] == PORT_BINDINGS, 'EXACT_ORIGINAL_PORT_PURPOSES_AND_NO_LINE_INVOCATION_REQUIRED')
    acceptance = value['C_engineering_acceptance']
    need(type(acceptance) is dict and set(acceptance) == {'ref', 'assertions'}
         and type(acceptance['assertions']) is dict and bool(acceptance['assertions']),
         'EXACT_C_ENGINEERING_ACCEPTANCE_AND_OWNER_SELECTED_ASSERTIONS_REQUIRED')
    references([acceptance['ref']])
    need((acceptance['ref']['bytes'], acceptance['ref']['sha256']) == C_FINAL_PIN
         and acceptance['assertions'].get('/status') == C_STATUS,
         'EXACT_EXISTING_TWO_SOURCE_C_ENGINEERING_FINAL_REQUIRED')
    need(type(value['code_members']) is dict and set(value['code_members']) == set(CODE_MODULES),
         'EXACT_EXECUTING_CODE_CLOSURE_REQUIRED')
    for role, row in value['code_members'].items():
        _member(row)
        if role in FIXED_CODE_PINS:
            need((row['file_ref']['bytes'], row['file_ref']['sha256']) == FIXED_CODE_PINS[role],
                 'UNCHANGED_QUALIFIED_CODE_REQUIRED:' + role)
    data = value['data_members']
    need(type(data) is dict and DATA_ROLES <= set(data), 'FINITE_INPUT_AND_INDEPENDENT_EXPECTED_FILES_REQUIRED')
    for row in data.values():
        _member(row)
    code_paths = {_path(row['file_ref']['path']) for row in value['code_members'].values()}
    data_paths = [_path(row['file_ref']['path']) for row in data.values()]
    need(len(code_paths) == len(CODE_MODULES) and len(set(data_paths)) == len(data_paths)
         and not code_paths.intersection(data_paths), 'DISTINCT_CODE_INPUT_AND_ORACLE_ORIGINS_REQUIRED')
    # Exact selected ancestors, not a discovered directory or a wildcard lease.
    parents = {str(parent).casefold() for row in list(value['code_members'].values()) + list(data.values())
               for parent in PureWindowsPath(row['file_ref']['path']).parents}
    dirs = value['directories']
    need(type(dirs) is list and len(dirs) == len(parents), 'CLOSED_SELECTED_DIRECTORY_CUSTODY_REQUIRED')
    need(all(type(row) is dict and set(row) == {'path', 'native_expectation'} for row in dirs),
         'EXACT_ANCESTOR_IDENTITIES_REQUIRED')
    need({_path(row['path']) for row in dirs} == parents, 'EXACT_ANCESTOR_IDENTITIES_REQUIRED')
    for row in dirs:
        _native_expectation(row['native_expectation'], directory=True)
    bindings = value['source_value_bindings']
    need(type(bindings) is list and bool(bindings), 'EXPLICIT_ORIGINAL_VALUE_BINDINGS_REQUIRED')
    targets = []
    for row in bindings:
        need(type(row) is dict and set(row) == {'target_role', 'target_pointer', 'source_role', 'source_pointer'}
             and row['target_role'] in {'reference_request', 'service_request'}
             and row['source_role'] in data and row['source_role'] not in DATA_ROLES - {'owner_projection'}
             and all(type(row[key]) is str and row[key].startswith('/')
                     for key in ('target_pointer', 'source_pointer')), 'FINITE_SOURCE_VALUE_REF_REQUIRED')
        targets.append((row['target_role'], row['target_pointer']))
    minimum = {(role, '/' + key) for role in ('reference_request', 'service_request')
               for key in ('object_identity', 'profile_id', 'use_id', 'source_class')}
    need(len(targets) == len(set(targets)) and minimum <= set(targets), 'EXACT_SOURCE_IDENTITY_VALUE_COVERAGE_REQUIRED')
    return copy.deepcopy(value)


def _pointer(document, pointer):
    need(type(pointer) is str and pointer.startswith('/') and not re.search(r'~(?![01])', pointer),
         'EXACT_JSON_POINTER_REQUIRED')
    value = document
    for part in pointer[1:].split('/'):
        part = part.replace('~1', '/').replace('~0', '~')
        if type(value) is list:
            need(re.fullmatch(r'0|[1-9][0-9]*', part) is not None and int(part) < len(value),
                 'EXACT_SELECTED_JSON_POINTER_UNAVAILABLE')
            value = value[int(part)]
        else:
            need(type(value) is dict and part in value, 'EXACT_SELECTED_JSON_POINTER_UNAVAILABLE')
            value = value[part]
    return value


def _paired_inputs(documents, binding):
    request, extra = documents['reference_request'], documents['service_request']
    for item in (request, extra):
        need(item.get('object_identity') == binding['object_identity']
             and item.get('profile_id') == binding['profile_id'] and item.get('use_id') == binding['use_id']
             and item.get('mode_id') == 'material_mode' and item.get('project_actual_quantity') is None,
             'SAME_ORIGINAL_IDENTITY_USE_AND_REFERENCE_CONDITION_REQUIRED')
    eco = request['ECO']
    need(eco.get('state') == 'declared', 'PRESERVE_DECLARED_EWIN_ECO_SOURCE_FACT')
    for key in ('source_profile', 'quantity', 'original_price_lexeme', 'original_price_value_ref',
                'lexical_conversion', 'purpose'):
        need(eco[key] == extra[key], 'SEPARATE_ECO_OPERATION_CANNOT_CHANGE_SOURCE:' + key)
    need(request['source_class'] == extra['source_class'], 'SOURCE_CLASS_CANNOT_CHANGE_BETWEEN_OPERATIONS')
    for row in binding['source_value_bindings']:
        need(_pointer(documents[row['target_role']], row['target_pointer']) ==
             _pointer(documents[row['source_role']], row['source_pointer']), 'ORIGINAL_SELECTED_VALUE_REF_CHANGED')


def _compose_core(original_core, eco, binding, verified_functions):
    """Borrow exact callable objects; metadata descriptors do not authorize them."""
    original = original_core.port('env.indicator_impact')
    need(vars(eco).get('__name__') == 'eco_cost_execution_r7.calculations', 'ORIGINAL_ECO_MODULE_ALIAS_REQUIRED')
    need(original.module == reference.ENV_MODULE and original.symbol == 'calculate_indicator_impact',
         'ORIGINAL_PUBLIC_ENV_PORT_REQUIRED')
    ports = {'env.indicator_impact': BorrowedFunction(original.function, original.module,
        original.symbol, copy.deepcopy(original.source_ref), tuple(copy.deepcopy(binding['selection_refs'])))}
    eco_ref = copy.deepcopy(binding['code_members']['ECO_kernel']['file_ref'])
    # Canonical descriptor is explicit in this new ABI; actual short module
    # alias/origin remains eco_cost_execution_r7.calculations under original _module.
    for key, symbol in PRIVATE_PORTS.items():
        function = verified_functions.get(symbol)
        need(callable(function) and function is vars(eco).get(symbol), 'ORIGINAL_SELECTED_PRIVATE_PORT_MISSING:' + symbol)
        ports[key] = BorrowedFunction(function, reference.ECO_MODULE, symbol, eco_ref,
                                      tuple(copy.deepcopy(binding['selection_refs'])))
    return OwnerCore(ports)


def bind_original_owner_reference(*, existing_original_entry, original_normal_loader,
                                  authority, capability, input_sha256, request_id, command_sha256):
    """Enter only through the existing genuine Owner and its selected Root row."""
    from material_pipeline_integration_r1.admission import MaterialPipelineAdmission
    from material_pipeline_integration_r1.owner_core import bind_qualified_owner_core
    need(type(authority) is MaterialPipelineAdmission, 'GENUINE_ORIGINAL_PIPELINE_ADMISSION_REQUIRED')
    current = authority.authorize(existing_original_entry, 'read_lifecycle_diagnostic', capability)
    rows = [row for row in authority.policy.get('accepted_lifecycle_inputs', [])
            if row.get('input_sha256') == input_sha256 and row.get('owner_scope') == current['owner_scope']]
    need(len(rows) == 1 and type(rows[0].get('native_reference_test_binding_ref')) is dict,
         'CURRENT_ROOT_NATIVE_REFERENCE_SCOPE_PENDING')
    binding_ref = copy.deepcopy(rows[0]['native_reference_test_binding_ref'])
    value = authority._grain_root_document(binding_ref)
    binding = validate_binding(value, current_binding=authority.policy['current_binding'],
        owner_scope=current['owner_scope'], input_sha256=input_sha256,
        request_id=request_id, command_sha256=command_sha256)
    # Diagnostic authorization above establishes current original Entry only.
    # The separately selected Root member is the exact read/numeric permission.
    for ref in binding['code_qualification_refs']:
        authority._grain_root_document(ref)
    authority._grain_root_document(binding['expected_context_qualification_ref'])
    acceptance = binding['C_engineering_acceptance']
    document = authority._grain_root_document(acceptance['ref'])
    need(all(_pointer(document, pointer) == expected for pointer, expected in acceptance['assertions'].items()),
         'C_ENGINEERING_ACCEPTANCE_NOT_PASSED')
    original_core = bind_qualified_owner_core(existing_original_entry=existing_original_entry,
        original_normal_loader=original_normal_loader, authority=authority, capability=capability,
        input_sha256=input_sha256)
    eco = authority.original.port._module('eco_cost_execution_r7.calculations')
    # Reuse the existing qualified CodeType/globals/module/native-origin
    # inspector. It compiles retained Code without executing a second module.
    from material_pipeline_integration_r1.formula_core_r5 import _inspect_function, _retained
    eco_ref = rows[0]['owner_core_binding']['eco_kernel_ref']
    raw = _retained(authority, eco_ref)
    functions = {symbol: _inspect_function(eco, symbol, raw, authority.root / eco_ref['relative_path'])
                 for symbol in PRIVATE_PORTS.values()}
    import portable_transfer_native_r1 as native
    return _RetainedReferenceSession(authority, capability, existing_original_entry,
        binding_ref, binding, original_core, eco, native, functions)


class _RetainedReferenceSession:
    def __init__(self, authority, capability, entry, binding_ref, binding, original_core, eco, native, functions):
        self.authority, self.capability, self.entry = authority, capability, entry
        self.binding_ref, self.binding = copy.deepcopy(binding_ref), binding
        self._thread, self._closed, self._attempted = threading.get_ident(), False, False
        self._handles, self._files, self.close_observations = [], {}, []
        try:
            for row in binding['directories']:
                self._handles.append(native.HeldDirectory(row['path'], expected=row['native_expectation']))
            for group in ('code_members', 'data_members'):
                for role, row in binding[group].items():
                    held = native.HeldFile(row['file_ref']['path'], row['file_ref'], expected=row['native_expectation'])
                    self._handles.append(held)
                    self._files[(group, role)] = held
            for role, module_name in CODE_MODULES.items():
                module = eco if role == 'ECO_kernel' else sys.modules.get(module_name)
                need(module is not None and _path(vars(module).get('__file__')) ==
                     _path(binding['code_members'][role]['file_ref']['path']), 'ACTUAL_EXECUTING_MODULE_ORIGIN_CHANGED:' + role)
            self.core = _compose_core(original_core, eco, binding, functions)
            env = self.core.port('env.indicator_impact').function
            need(env is vars(sys.modules[reference.ENV_MODULE]).get('calculate_indicator_impact'),
                 'ORIGINAL_ENV_CALLABLE_OBJECT_CHANGED')
            self._replay()
        except BaseException:
            self.close()
            raise

    def _replay(self):
        need(not self._closed and threading.get_ident() == self._thread, 'SAME_OPEN_ORIGINAL_OWNER_THREAD_REQUIRED')
        self.authority.authorize(self.entry, 'read_lifecycle_diagnostic', self.capability)
        need(self.authority._grain_root_document(self.binding_ref) == self.binding,
             'CURRENT_ROOT_NATIVE_REFERENCE_BINDING_CHANGED')
        for ref in self.binding['code_qualification_refs']:
            self.authority._grain_root_document(ref)
        self.authority._grain_root_document(self.binding['expected_context_qualification_ref'])
        acceptance = self.binding['C_engineering_acceptance']
        accepted = self.authority._grain_root_document(acceptance['ref'])
        need(all(_pointer(accepted, pointer) == expected for pointer, expected in acceptance['assertions'].items()),
             'C_ENGINEERING_ACCEPTANCE_CHANGED')
        for held in self._handles:
            held.replay()

    def evaluate_once(self):
        need(not self._attempted, 'REFERENCE_INVOCATION_ALREADY_ATTEMPTED_NO_AUTOMATIC_RETRY')
        self._replay()
        documents = {role: json.loads(self._files[('data_members', role)].read_metadata(row['file_ref']['bytes']))
                     for role, row in self.binding['data_members'].items()}
        _paired_inputs(documents, self.binding)
        expected = reference.ExpectedReferenceContext(**documents['reference_expected'])
        service_expected = service.ExpectedNativeServiceContext(**documents['service_expected'])
        need(expected.qualification_ref == service_expected.qualification_ref ==
             self.binding['expected_context_qualification_ref']
             and expected.source_projection_ref == service_expected.source_projection_ref ==
             self.binding['data_members']['owner_projection']['file_ref'], 'SAME_INDEPENDENT_QUALIFICATION_AND_PROJECTION_REQUIRED')
        self._replay()
        self._attempted = True
        prepared = reference.prepare_reference_test(documents['reference_request'], expected=expected)
        env_result = reference.evaluate_reference_test(prepared, expected=expected, core=self.core)
        eco_result = service.evaluate_native_service_reference(documents['service_request'], expected=service_expected, core=self.core)
        self._replay()  # no returned result if custody/current control changed
        return {'schema_version': 'mas-original-owner-native-reference-pair/1.0',
            'reference_result': env_result, 'separate_non_temporal_ECO_result': eco_result,
            'binding_ref': copy.deepcopy(self.binding_ref), 'project_actual_quantity': None,
            'event_year': None, 'lifecycle_total': None, 'scientific_ready': False,
            'Store_written': False, 'complete_LCC': False, 'borrowed_Entry_is_method_origin_only': True}

    def close(self):
        if self._closed:
            return
        need(threading.get_ident() == self._thread, 'ORIGINAL_OWNER_THREAD_REQUIRED_FOR_NORMAL_CLOSE')
        errors = []
        for held in reversed(self._handles):
            try:
                held.close()
                self.close_observations.append({'normal_close': True})
            except BaseException as error:
                errors.append(error)
                self.close_observations.append({'normal_close': False, 'error': str(error)})
        self._closed = True
        if errors:
            raise errors[0]

    def __enter__(self):
        self._replay()
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        self.close()


def run_original_owner_reference_once(**original_owner_arguments):
    """Original owning dispatcher calls once; publish only after normal close.

    This function creates no Owner, grant, claim, thread, Store or process. An
    exception has no automatic retry. Actual one-call authority is externally
    selected by Root, not inferred from this function or a result receipt.
    """
    session = bind_original_owner_reference(**original_owner_arguments)
    with session:
        result = session.evaluate_once()
    result['retained_custody'] = {'all_normal_closed': True,
        'close_observations': copy.deepcopy(session.close_observations)}
    return result


def run_on_existing_pipeline_owner(*, pipeline_service, input_sha256, request_id, command_sha256):
    """Narrow Owner-thread tool, to be selected by a future exact Root dispatch.

    The fixed original service handler supplies this call. An external CLI
    cannot construct an Entry here; missing original composition is refused.
    The existing service/Entry/journal are borrowed and no journal method runs.
    """
    from material_pipeline_integration_r1.service import MaterialPipelineOwnerService
    need(type(pipeline_service) is MaterialPipelineOwnerService and pipeline_service.fixture_only is False,
         'EXISTING_GENUINE_PIPELINE_OWNER_REQUIRED')
    pipeline_service._serial()
    authority = pipeline_service.pipeline_authority
    journal = pipeline_service._journals.get(input_sha256)
    need(journal is not None and journal.authority is authority and journal.fixture_only is False,
         'EXISTING_ORIGINAL_ENTRY_BINDING_PENDING')
    rows = [row for row in authority.policy.get('accepted_lifecycle_inputs', [])
            if row.get('input_sha256') == input_sha256 and row.get('owner_scope') == journal.entry.project['scope']]
    need(len(rows) == 1, 'EXACT_EXISTING_INPUT_SCOPE_REQUIRED')
    state = pipeline_service.original._wall_owner._walls.get(rows[0]['component_instance_id'])
    need(state is not None and state._entry is journal.entry, 'SAME_ORIGINAL_ENTRY_AND_LOADER_REQUIRED')
    return run_original_owner_reference_once(existing_original_entry=state._entry,
        original_normal_loader=state._loader, authority=authority,
        capability=authority.capability, input_sha256=input_sha256,
        request_id=request_id, command_sha256=command_sha256)
