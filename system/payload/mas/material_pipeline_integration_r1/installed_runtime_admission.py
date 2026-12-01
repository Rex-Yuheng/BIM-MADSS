"""Actual installed context on the original admission; no lifecycle-to-business grant."""
from copy import deepcopy
from contextlib import contextmanager
from pathlib import Path, PurePosixPath
from types import MappingProxyType, ModuleType, SimpleNamespace
import hashlib
import json
import sys
import threading

from .admission import need,OPERATIONS

SCHEMA='mas-installed-original-owner-runtime-policy/1.0'
CONTEXT='mas-installed-owner-run-context/1.0'
LIBRARY_CONTEXT='mas-installed-library-owner-run-context/1.0'
CONTEXT_PORTS={'read_project_context','append_project_context','clear_project_run_history'}
CANONICAL_PORTS={'capture_assessment','analyze_assessment','read_assessment'}
POOL_PORTS={'read_shared_evidence','read_canonical_material_collection','validate_shared_evidence','open_shared_evidence_importer',
    'close_shared_evidence_importer','import_shared_evidence','commit_shared_evidence_import',
    'recover_shared_evidence_import','change_shared_evidence_validity','commit_shared_evidence_validity'}
PORTS=OPERATIONS|CONTEXT_PORTS|CANONICAL_PORTS|POOL_PORTS
MODEL_HEAD_STORAGE_FORMAT='canonical-model-head-deltas/2.0'
MODEL_SNAPSHOT_STORAGE_FORMAT='canonical-current-model-object-refs/1.0'
LCC_OPERANDS_STORAGE_FORMAT='mas-reviewed-lcc-operands-ref/1.0'
ASSESSMENT_HEAD_STORAGE_FORMAT='canonical-assessment-head-deltas/2.0'
REVIEWED_RESULT_STORAGE_FORMAT='canonical-reviewed-result-facts/1.0'
REVIEWED_OPTIMIZATION_RESULT_STORAGE_FORMAT='canonical-reviewed-optimization-result-facts/1.0'
OPTIMIZATION_OBSERVATION_STORAGE_FORMAT='mas-saved-candidate-observation/1.1'
REVIEWED_RANGE_COLLECTIONS_FORMAT='mas-reviewed-range-input-collections/1.0'
REVIEWED_RANGE_SOURCE_COLLECTIONS_FORMAT='mas-reviewed-range-input-collections/1.1'
REVIEWED_PARENT_STORAGE_FORMAT='canonical-reviewed-result-domain-refs/1.0'
REVIEWED_MODEL_SUMMARY_STORAGE_FORMAT='canonical-reviewed-model-summary/1.0'
MODEL_HEAD_STORE_SOURCE='software/mas_original_owner_lifecycle_source_r4/mas_installed_product/backend/reviewed_material_store.py'
REVIEWED_PARENT_DOMAIN_SOURCE='mas/unified_assessment_r1/domain_execution.py'
REVIEWED_MODEL_SUMMARY_SOURCE='mas/unified_assessment_r1/model_acceptance.py'
LEGACY_APPEND_REQUEST_FORMAT='mas-agent-run-owner-legacy-append-request-ref/1.0'
LEGACY_APPEND_READER_SOURCE='mas/unified_assessment_r1/agents/owner_store.py'
HISTORICAL_PREDECESSOR_STORAGE='mas-historical-predecessor-read-scope/1.0'
DERIVED={'owner_scopes','canonical_assessment_scope','allowed_operations','canonical_assessment_operations',
    'project_context_operations','current_binding','source_files','project_id','original_store','mode_id','mode_session_id'}


def canonical(value):return json.dumps(value,sort_keys=True,ensure_ascii=False,separators=(',',':'),allow_nan=False).encode('utf-8')


def document(raw):
    def pairs(items):
        result={}
        for k,v in items:
            need(k not in result,'INSTALLED_RUNTIME_DUPLICATE_JSON_KEY');result[k]=v
        return result
    return json.loads(raw,object_pairs_hook=pairs,parse_constant=lambda _:need(False,'INSTALLED_RUNTIME_FINITE_JSON_REQUIRED'))


def exact_ref(ref):
    need(type(ref) is dict and set(ref)=={'relative_path','bytes','sha256'},'INSTALLED_RUNTIME_EXACT_RESOURCE_REF_REQUIRED')
    path=ref['relative_path']
    need(type(path) is str and path and ':' not in path and '\\' not in path and not path.startswith('/')
         and all(p not in ('','.','..') for p in path.split('/')) and str(PurePosixPath(path))==path
         and type(ref['bytes']) is int and ref['bytes']>0 and type(ref['sha256']) is str
         and len(ref['sha256'])==64 and all(c in '0123456789abcdef' for c in ref['sha256']),
         'INSTALLED_RUNTIME_LOCAL_PINNED_RESOURCE_REQUIRED')


def _validate_head_storage(template, qualified_code, key, storage_format):
    if key not in template:
        return
    choice=template[key]
    need(type(choice) is dict and set(choice)=={'format','store_source_ref'}
         and choice['format']==storage_format,'INSTALLED_RUNTIME_MODEL_HEAD_STORAGE_FORMAT_REQUIRED')
    ref=choice['store_source_ref']
    exact_ref(ref)
    need(ref['relative_path']==MODEL_HEAD_STORE_SOURCE and ref in qualified_code,
         'INSTALLED_RUNTIME_MODEL_HEAD_STORAGE_EXACT_OWNER_SOURCE_REQUIRED')
    return deepcopy(choice)


def validate_model_head_storage(template, qualified_code):
    return _validate_head_storage(template, qualified_code, 'model_head_storage', MODEL_HEAD_STORAGE_FORMAT)


def validate_assessment_head_storage(template, qualified_code):
    return _validate_head_storage(template, qualified_code, 'assessment_head_storage', ASSESSMENT_HEAD_STORAGE_FORMAT)


def validate_reviewed_result_storage(template, qualified_code):
    if 'reviewed_result_storage' not in template:
        return
    choice=template['reviewed_result_storage']
    need(type(choice) is dict and choice.get('format') in (REVIEWED_RESULT_STORAGE_FORMAT, REVIEWED_PARENT_STORAGE_FORMAT),
         'INSTALLED_RUNTIME_REVIEWED_RESULT_STORAGE_FORMAT_REQUIRED')
    parent = choice['format'] == REVIEWED_PARENT_STORAGE_FORMAT
    fields = {'format','store_source_ref','domain_source_ref'} if parent else {'format','store_source_ref'}
    summary = 'model_summary_source_ref' in choice
    if summary:
        fields.add('model_summary_source_ref')
    need(set(choice) == fields, 'INSTALLED_RUNTIME_REVIEWED_RESULT_STORAGE_FORMAT_REQUIRED')
    ref=choice['store_source_ref']
    exact_ref(ref)
    need(ref['relative_path']==MODEL_HEAD_STORE_SOURCE and ref in qualified_code,
         'INSTALLED_RUNTIME_REVIEWED_RESULT_STORAGE_EXACT_OWNER_SOURCE_REQUIRED')
    if parent:
        domain = choice['domain_source_ref']
        exact_ref(domain)
        need(domain['relative_path'] == REVIEWED_PARENT_DOMAIN_SOURCE and domain in qualified_code,
             'INSTALLED_RUNTIME_REVIEWED_PARENT_EXACT_DOMAIN_SOURCE_REQUIRED')
    if summary:
        ref = choice['model_summary_source_ref']
        exact_ref(ref)
        need(ref['relative_path'] == REVIEWED_MODEL_SUMMARY_SOURCE and ref in qualified_code,
             'INSTALLED_RUNTIME_REVIEWED_MODEL_SUMMARY_EXACT_SOURCE_REQUIRED')
    return deepcopy(choice)


def validate_legacy_append_request_reader(template, qualified_code):
    choice = template.get('legacy_append_request_reader')
    if 'legacy_append_request_reader' not in template:
        return None
    need(type(choice) is dict and set(choice) == {
        'format','reader_source_ref','successor_store_id','native_database','continuity_ref'}
         and choice['format'] == LEGACY_APPEND_REQUEST_FORMAT
         and type(choice['successor_store_id']) is str and bool(choice['successor_store_id']),
         'INSTALLED_RUNTIME_LEGACY_APPEND_EXACT_SUCCESSOR_REQUIRED')
    native = choice['native_database']
    need(type(native) is dict and set(native) == {'database_path','device','inode'}
         and type(native['database_path']) is str and Path(native['database_path']).is_absolute()
         and type(native['device']) is int and native['device'] >= 0
         and type(native['inode']) is int and native['inode'] > 0,
         'INSTALLED_RUNTIME_LEGACY_APPEND_EXACT_NATIVE_DATABASE_REQUIRED')
    ref = choice['reader_source_ref']
    exact_ref(ref)
    exact_ref(choice['continuity_ref'])
    need(ref['relative_path'] == LEGACY_APPEND_READER_SOURCE and ref in qualified_code,
         'INSTALLED_RUNTIME_LEGACY_APPEND_EXACT_READER_SOURCE_REQUIRED')
    return deepcopy(choice)


def predecessor_bundle_roster(template, source_files, qualified_code, read):
    """Resolve exact historical member pins from the current selected policy."""
    from .historical_role_publication import FIELDS, SCHEMA, content_equal

    selectors = template.get('canonical_role_publication_predecessors', [])
    need(type(selectors) is list and len(selectors) <= len(source_files),
         'INSTALLED_RUNTIME_EXACT_PREDECESSOR_SELECTORS_REQUIRED')
    selected = {ref['relative_path']: ref for ref in source_files}
    need(len(selected) == len(source_files), 'INSTALLED_RUNTIME_DUPLICATE_RESOURCE_REF')
    for selector in selectors:
        exact_ref(selector)
    names = {selector['relative_path'] for selector in selectors}
    need(len(names) == len(selectors), 'INSTALLED_RUNTIME_DUPLICATE_PREDECESSOR_SELECTOR')
    eager = names | {ref['relative_path'] for ref in qualified_code}
    # A direct current policy dependency always keeps its eager byte admission.
    stack = [value for key, value in template.items() if key != 'canonical_role_publication_predecessors']
    while stack:
        value = stack.pop()
        if type(value) is dict:
            if isinstance(value.get('relative_path'), str):
                eager.add(value['relative_path'])
            stack.extend(value.values())
        elif type(value) is list:
            stack.extend(value)
    bundles, old_policies = {}, set()
    for selector in selectors:
        name = selector['relative_path']
        need(selected.get(name) == selector, 'INSTALLED_RUNTIME_UNSELECTED_PREDECESSOR_SELECTOR')
        value = document(read(selector))
        need(type(value) is dict and set(value) == FIELDS and value.get('schema_version') == SCHEMA,
             'INSTALLED_RUNTIME_EXACT_PREDECESSOR_SELECTOR_REQUIRED')
        policy = value['ordinary_policy']
        need(type(policy) is dict and set(policy) == {'original_ref', 'retained_ref'},
             'INSTALLED_RUNTIME_EXACT_PREDECESSOR_POLICY_REQUIRED')
        exact_ref(policy['original_ref'])
        exact_ref(policy['retained_ref'])
        need(content_equal(policy['original_ref'], policy['retained_ref']),
             'INSTALLED_RUNTIME_PREDECESSOR_POLICY_PIN_CHANGED')
        key = canonical(policy['original_ref'])
        need(key not in old_policies, 'INSTALLED_RUNTIME_AMBIGUOUS_PREDECESSOR_POLICY')
        old_policies.add(key)
        body_refs = [policy['retained_ref'], *(value[key] for key in sorted(FIELDS - {'schema_version', 'ordinary_policy'}))]
        for ref in body_refs:
            exact_ref(ref)
            need(selected.get(ref['relative_path']) == ref, 'INSTALLED_RUNTIME_UNSELECTED_PREDECESSOR_MEMBER')
        bundles[name] = tuple(ref for ref in body_refs if ref['relative_path'] not in eager)
    return bundles


class InstalledRuntimeBinding:
    legacy_append_request_reader = None
    _historical_predecessor_scope = None

    def __init__(self,authority,*,lifecycle_admission,ordinary_policy_ref,read_exact,ordinary_source_check,run_context,
                 historical_predecessor_read_scope=None):
        module=sys.modules.get('standalone_r1.installation_initializer')
        need(module is not None and type(lifecycle_admission) is vars(module).get('InstallationRuntimeAdmission'),
             'INSTALLED_RUNTIME_ORIGINAL_LIFECYCLE_ADMISSION_REQUIRED')
        need(callable(read_exact) and callable(ordinary_source_check),'INSTALLED_RUNTIME_INDEPENDENT_ORDINARY_SOURCE_REQUIRED')
        self.authority,self.lifecycle=authority,lifecycle_admission
        self.read,self.check,self.requested_context=read_exact,ordinary_source_check,deepcopy(run_context)
        self.historical_predecessor_read_scope=historical_predecessor_read_scope
        self.ref=deepcopy(ordinary_policy_ref);self.loaded=False;self.closed=False;self.thread=threading.get_ident()
        self.root=Path(lifecycle_admission.layout['app_root']).resolve()
        self.initializer=Path(module.__file__).resolve()

    def _read(self,ref):
        exact_ref(ref)
        cache=getattr(self,'_scope_resource_bytes',None)
        key=(ref['relative_path'],ref['bytes'],ref['sha256'])
        if cache is not None and key in cache:return cache[key]
        raw=self.read(ref)
        need(type(raw) is bytes and len(raw)==ref['bytes'] and hashlib.sha256(raw).hexdigest()==ref['sha256'],
             'INSTALLED_RUNTIME_HELD_RESOURCE_CHANGED')
        if cache is not None:cache[key]=raw
        return raw

    def _context(self):
        if getattr(self.lifecycle, 'library_only', False):
            return dict(schema_version=LIBRARY_CONTEXT, installation_id=self.lifecycle.receipt['installation_id'],
                        catalogue_ref=deepcopy(self.profile['catalogue_ref']))
        scope=self.lifecycle.original_project_scope
        need(scope['schema_version']=='mas-local-project-scope/1.1','INSTALLED_RUNTIME_ACTUAL_PROJECT_SCOPE_REQUIRED')
        current=scope['scope']
        need(set(current)=={'project_id','assessment_session_id','catalogue_ref'} and current['project_id']==scope['project_id']
             and type(current['assessment_session_id']) is str and current['assessment_session_id'],
             'INSTALLED_RUNTIME_ACTUAL_SESSION_REQUIRED')
        return dict(schema_version=CONTEXT,installation_id=self.lifecycle.receipt['installation_id'],
            project_id=scope['project_id'],assessment_session_id=current['assessment_session_id'],catalogue_ref=deepcopy(current['catalogue_ref']),
            project_creation_receipt_ref=deepcopy(self.lifecycle.receipt['project_creation_receipt_ref']),original_store=deepcopy(scope['store']))

    def load(self):
        if self.loaded:self.replay();return self.authority
        self.lifecycle.replay()
        record=self.lifecycle.record;binding=self.lifecycle.config['owner_cold_start_binding']
        from installation_instance import PORTABLE_SCHEMAS
        need(record['schema_version'] in PORTABLE_SCHEMAS and self.ref==record['configuration_refs'].get('runtime_profile')
             and self.ref==binding.get('ordinary_runtime_profile_ref'),'INSTALLED_RUNTIME_INDEPENDENT_PROFILE_SELECTION_REQUIRED')
        self.raw=self._read(self.ref);self.profile=document(self.raw)
        p=self.profile
        need(type(p) is dict and set(p)=={'schema_version','owner','fixture_only','formal_search_enabled','LLM_execution',
             'lifecycle_profile_ref','catalogue_ref','ordinary_runtime_ports','qualified_code_refs','source_files','policy'}
             and p['schema_version']==SCHEMA and p['owner']=='multi_agent_system' and p['fixture_only'] is False
             and p['formal_search_enabled'] is False and p['LLM_execution'] is False,
             'INSTALLED_RUNTIME_ORDINARY_POLICY_REQUIRED')
        need(self.check(self.ref,p) is not False,'INSTALLED_RUNTIME_ORDINARY_SOURCE_NOT_QUALIFIED')
        need(p['lifecycle_profile_ref']==self.lifecycle.profile_ref,'INSTALLED_RUNTIME_LIFECYCLE_PROFILE_JOIN_REQUIRED')
        ports=p['ordinary_runtime_ports']
        need(type(ports) is list and bool(ports) and all(type(v) is str for v in ports) and len(set(ports))==len(ports)
             and set(ports)<=PORTS,'INSTALLED_RUNTIME_EXACT_ORDINARY_PORTS_REQUIRED')
        self.context=self._context()
        need(p['catalogue_ref']==self.context['catalogue_ref'] and (self.requested_context is None or self.requested_context==self.context),
             'INSTALLED_RUNTIME_CURRENT_CONTEXT_CATALOGUE_JOIN_REQUIRED')
        refs=p['source_files'];need(type(refs) is list and bool(refs),'INSTALLED_RUNTIME_QUALIFIED_SOURCE_CLOSURE_REQUIRED')
        selected={}
        for ref in refs:
            exact_ref(ref);name=ref['relative_path'];need(name not in selected,'INSTALLED_RUNTIME_DUPLICATE_RESOURCE_REF')
            selected[name]=ref
        code=p['qualified_code_refs']
        need(type(code) is list and bool(code) and len({r.get('relative_path') for r in code})==len(code)
             and all(selected.get(ref.get('relative_path')) == ref for ref in code),
             'INSTALLED_RUNTIME_EXACT_QUALIFIED_CODE_CLOSURE_REQUIRED')
        code_paths={ref['relative_path'] for ref in code}
        paths=[Path(__file__).resolve(),Path(sys.modules[self.authority.__class__.__module__].__file__).resolve(),self.initializer]
        need(all(path.is_relative_to(self.root) and path.relative_to(self.root).as_posix() in code_paths for path in paths),
             'INSTALLED_RUNTIME_EXECUTING_ORIGINAL_CODE_NOT_RETAINED')
        template=p['policy']
        need(type(template) is dict and not DERIVED.intersection(template)
             and not any(template.get(k) for k in ('accepted_optimization_inputs','accepted_lifecycle_inputs','accepted_material_intakes',
                 'accepted_portable_preparations','historical_lifecycle_diagnostic_bindings','historical_material_intake_bindings')),
             'INSTALLED_RUNTIME_TEMPLATE_CANNOT_COPY_FROZEN_DEVELOPMENT_CONTEXT')
        deferred=set()
        if 'canonical_role_publication_predecessor_storage' in template:
            mode=template['canonical_role_publication_predecessor_storage']
            need(mode==HISTORICAL_PREDECESSOR_STORAGE and callable(self.historical_predecessor_read_scope),
                 'INSTALLED_RUNTIME_EXACT_HISTORICAL_PREDECESSOR_READER_REQUIRED')
            bundles=predecessor_bundle_roster(template,refs,code,self._read)
            deferred={ref['relative_path'] for bundle in bundles.values() for ref in bundle}
            self._historical_predecessor_scope=self.historical_predecessor_read_scope
        raw={name:self._read(ref) for name,ref in selected.items() if name not in deferred}
        self.model_head_storage=validate_model_head_storage(template, code)
        self.model_snapshot_storage=_validate_head_storage(template, code, 'model_snapshot_storage', MODEL_SNAPSHOT_STORAGE_FORMAT)
        need(self.model_snapshot_storage is None or (self.model_head_storage is not None
             and MODEL_SNAPSHOT_STORAGE_FORMAT in record.get('minimum_store_reader', ())),
             'INSTALLED_RUNTIME_EXACT_MODEL_SNAPSHOT_READER_REQUIRED')
        self.assessment_head_storage=validate_assessment_head_storage(template, code)
        self.reviewed_result_storage=validate_reviewed_result_storage(template, code)
        self.reviewed_lcc_operands_storage=_validate_head_storage(template, code, 'reviewed_lcc_operands_storage',
                                                                 LCC_OPERANDS_STORAGE_FORMAT)
        need(self.reviewed_lcc_operands_storage is None or LCC_OPERANDS_STORAGE_FORMAT in record.get('minimum_store_reader', ()),
             'INSTALLED_RUNTIME_EXACT_LCC_OPERANDS_READER_REQUIRED')
        self.reviewed_eco_parent_storage=_validate_head_storage(template, code, 'reviewed_eco_parent_storage',
                                                                'mas-reviewed-eco-preparation-parent-ref/1.0')
        need(self.reviewed_eco_parent_storage is None or 'mas-reviewed-eco-preparation-parent-ref/1.0' in record.get('minimum_store_reader', ()),
             'INSTALLED_RUNTIME_EXACT_ECO_PARENT_READER_REQUIRED')
        self.legacy_append_request_reader=validate_legacy_append_request_reader(template, code)
        project=self.lifecycle.original_project_scope
        effective=deepcopy(template)
        project_scope = deepcopy(project['scope']) if project is not None else None
        effective.update(schema_version=SCHEMA,fixture_only=False,formal_search_enabled=False,LLM_execution=False,
            source_files=deepcopy(refs),owner_scopes=[project_scope] if project_scope is not None else [],
            canonical_assessment_scope=project_scope,
            current_binding=deepcopy(self.context),allowed_operations=sorted(set(ports)&OPERATIONS) if project_scope is not None else [],
            canonical_assessment_operations=sorted(set(ports)&CANONICAL_PORTS) if project_scope is not None else [],
            project_context_operations=sorted(set(ports)&CONTEXT_PORTS) if project_scope is not None else [])
        self.expected=deepcopy(effective)
        a=self.authority;a.root=self.root;a.original=self.lifecycle;a.original_capability=None;a.capability=object()
        a.policy=effective;a.policy_ref=deepcopy(self.ref);a.root_source=None;a.fixture_only=False;a._thread=self.thread;a.grain_metadata={}
        a.sources=SimpleNamespace(raw=MappingProxyType(raw));a.held=None;a.run_context=deepcopy(self.context)
        a.installed_pool_profile=deepcopy(effective.get('shared_evidence_pool'))
        self.loaded=True;self.replay();return a

    def legacy_append_request_format(self, reader):
        choice = self.legacy_append_request_reader
        if choice is None:
            return None
        self.replay()
        ref = choice['reader_source_ref']
        module = sys.modules.get('unified_assessment_r1.agents.owner_store')
        need(type(module) is ModuleType and type(reader) is vars(module).get('OriginalOwnerRunStore')
             and vars(module).get('LEGACY_APPEND_REQUEST_SCHEMA') == choice['format']
             and Path(module.__file__).resolve() == self.root / ref['relative_path'],
             'INSTALLED_RUNTIME_EXECUTING_LEGACY_APPEND_READER_REQUIRED')
        prove = getattr(self.lifecycle, 'verify_store_successor_for_reader', None)
        need(callable(prove), 'INSTALLED_RUNTIME_LEGACY_APPEND_CONTINUITY_NOT_SELECTED')
        accepted = prove(reader.owner, format=choice['format'], continuity_ref=choice['continuity_ref'])
        need(accepted == {'store_id':choice['successor_store_id'],'native_database':choice['native_database'],
                          'continuity_ref':choice['continuity_ref']},
             'INSTALLED_RUNTIME_LEGACY_APPEND_SUCCESSOR_IDENTITY_CHANGED')
        self._read(choice['continuity_ref'])
        self._read(ref)
        return choice['format']

    def model_head_write_format(self, namespace):
        return self._head_write_format(namespace, self.model_head_storage, 'MODEL_HEAD_STORAGE_FORMAT', MODEL_HEAD_STORAGE_FORMAT)

    def model_snapshot_write_format(self, namespace):
        return self._head_write_format(namespace, self.model_snapshot_storage,
                                       'MODEL_SNAPSHOT_STORAGE_FORMAT', MODEL_SNAPSHOT_STORAGE_FORMAT)

    def assessment_head_write_format(self, namespace):
        return self._head_write_format(namespace, self.assessment_head_storage,
                                       'ASSESSMENT_HEAD_STORAGE_FORMAT', ASSESSMENT_HEAD_STORAGE_FORMAT)

    def lcc_operands_write_format(self, namespace):
        return self._head_write_format(namespace, self.reviewed_lcc_operands_storage,
                                       'LCC_OPERANDS_STORAGE_FORMAT', LCC_OPERANDS_STORAGE_FORMAT)

    def eco_parent_write_format(self, namespace):
        return self._head_write_format(namespace, self.reviewed_eco_parent_storage,
                                       'ECO_PARENT_STORAGE_FORMAT', 'mas-reviewed-eco-preparation-parent-ref/1.0')

    def reviewed_result_write_format(self, namespace, *, parent=False, model_summary=False):
        if self.reviewed_result_storage is None:
            return None
        if model_summary:
            summary = self.reviewed_result_storage.get('model_summary_source_ref')
            if summary is None:
                return None
            format_ = REVIEWED_MODEL_SUMMARY_STORAGE_FORMAT
            self._head_write_format(namespace, self.reviewed_result_storage,
                                    'REVIEWED_MODEL_SUMMARY_STORAGE_FORMAT', format_,
                                    refusal='INSTALLED_RUNTIME_EXECUTING_REVIEWED_MODEL_SUMMARY_STORE_REQUIRED')
            source = sys.modules.get('unified_assessment_r1.model_acceptance')
            need(type(source) is ModuleType and Path(source.__file__).resolve() == self.root / summary['relative_path'],
                 'INSTALLED_RUNTIME_EXECUTING_REVIEWED_MODEL_SUMMARY_REQUIRED')
            self._read(summary)
            return format_
        module = sys.modules.get('mas_installed_product.backend.reviewed_material_store')
        ref = self.reviewed_result_storage['store_source_ref']
        selected = self.reviewed_result_storage['format']
        constant = 'REVIEWED_PARENT_STORAGE_FORMAT' if selected == REVIEWED_PARENT_STORAGE_FORMAT else 'REVIEWED_RESULT_STORAGE_FORMAT'
        need(type(module) is ModuleType and type(namespace) is vars(module).get('ReviewedMaterialStore')
             and vars(module).get(constant) == selected
             and Path(module.__file__).resolve() == self.root / ref['relative_path'],
             'INSTALLED_RUNTIME_EXECUTING_REVIEWED_RESULT_STORE_REQUIRED')
        self._read(ref)
        if selected == REVIEWED_PARENT_STORAGE_FORMAT:
            domain = sys.modules.get('unified_assessment_r1.domain_execution')
            domain_ref = self.reviewed_result_storage['domain_source_ref']
            need(type(domain) is ModuleType and Path(domain.__file__).resolve() == self.root / domain_ref['relative_path'],
                 'INSTALLED_RUNTIME_EXECUTING_REVIEWED_PARENT_DOMAIN_REQUIRED')
            self._read(domain_ref)
        return selected if parent else REVIEWED_RESULT_STORAGE_FORMAT

    def reviewed_optimization_result_write_format(self, namespace):
        format_ = REVIEWED_OPTIMIZATION_RESULT_STORAGE_FORMAT
        if format_ not in self.lifecycle.record['minimum_store_reader']:
            return None
        return self._head_write_format(namespace, self.reviewed_result_storage,
            'REVIEWED_OPTIMIZATION_RESULT_STORAGE_FORMAT', format_,
            refusal='INSTALLED_RUNTIME_EXECUTING_REVIEWED_OPTIMIZATION_RESULT_STORE_REQUIRED')

    def reviewed_range_collections_write_format(self, namespace):
        floors = self.lifecycle.record['minimum_store_reader']
        for constant, format_ in (
                ('REVIEWED_RANGE_SOURCE_COLLECTIONS_FORMAT', REVIEWED_RANGE_SOURCE_COLLECTIONS_FORMAT),
                ('REVIEWED_RANGE_COLLECTIONS_FORMAT', REVIEWED_RANGE_COLLECTIONS_FORMAT)):
            if format_ in floors:
                return self._head_write_format(namespace, self.reviewed_result_storage, constant, format_,
                    refusal='INSTALLED_RUNTIME_EXECUTING_REVIEWED_RANGE_COLLECTIONS_STORE_REQUIRED')

    def optimization_observation_write_format(self, namespace):
        format_ = OPTIMIZATION_OBSERVATION_STORAGE_FORMAT
        if format_ not in self.lifecycle.record['minimum_store_reader']:
            return None
        need(self.reviewed_result_storage is not None, 'INSTALLED_RUNTIME_OPTIMIZATION_OBSERVATION_STORAGE_REQUIRED')
        return self._head_write_format(namespace, self.reviewed_result_storage,
            'OPTIMIZATION_OBSERVATION_STORAGE_FORMAT', format_,
            refusal='INSTALLED_RUNTIME_EXECUTING_OPTIMIZATION_OBSERVATION_STORE_REQUIRED')

    def _head_write_format(self, namespace, storage, constant, expected, *,
                           refusal='INSTALLED_RUNTIME_EXECUTING_MODEL_HEAD_STORE_REQUIRED'):
        if storage is None:
            return None
        module = sys.modules.get('mas_installed_product.backend.reviewed_material_store')
        ref = storage['store_source_ref']
        need(type(module) is ModuleType and type(namespace) is vars(module).get('ReviewedMaterialStore')
             and vars(module).get(constant) == expected
             and Path(module.__file__).resolve() == self.root / ref['relative_path'],
             refusal)
        self._read(ref)
        return expected

    def replay(self):
        # Reuse exact locked Source facts only inside this synchronous admission.
        # Scientific claims and Store writes are outside this window; exit still
        # checks native identity and invalidates facts on failure.
        from normal_entry_pool_bridge_r1 import protected_admission_replay
        with protected_admission_replay():
            self._replay_current()

    def _replay_current(self):
        need(not self.closed and threading.get_ident()==self.thread,'INSTALLED_RUNTIME_ORIGINAL_OPEN_OWNER_THREAD_REQUIRED')
        if getattr(self,'_library_read_scope',None) is not None:
            self.lifecycle.replay_identity()
            return
        self.lifecycle.replay();need(self.check(self.ref,self.profile) is not False,'INSTALLED_RUNTIME_ORDINARY_SOURCE_NOT_QUALIFIED')
        need(self._context()==self.context and self.authority.policy==self.expected and self.read(self.ref)==self.raw
             and self.lifecycle.record['configuration_refs'].get('runtime_profile')==self.ref
             and self.lifecycle.config['owner_cold_start_binding'].get('ordinary_runtime_profile_ref')==self.ref
             and self.authority.policy_ref==self.ref,'INSTALLED_RUNTIME_CONTEXT_OR_POLICY_CHANGED')

    @contextmanager
    def library_read_scope(self):
        """Reuse ordinary admission only until this serial read's fresh exit boundary."""
        need(getattr(self,'_library_read_scope',None) is None,'INSTALLED_RUNTIME_LIBRARY_READ_SCOPE_ALREADY_ACTIVE')
        self.replay()
        self._library_read_scope=object()
        self._scope_resource_bytes={}
        self._predecessor_index=None
        self._predecessor_policy_hashes=()
        self._scope_predecessors={}
        self._scope_predecessor_failures={}
        primary=None
        try:
            yield
        except BaseException as error:
            primary=error
            raise
        finally:
            self._library_read_scope=None
            self._scope_resource_bytes=None
            self._predecessor_index=None
            self._predecessor_policy_hashes=()
            self._scope_predecessors=None
            self._scope_predecessor_failures=None
            try:
                self.replay()
            except BaseException as boundary:
                if primary is not None:
                    raise BaseExceptionGroup('Library read and fresh admission exit failed',[primary,boundary])
                raise

    def require_business(self):
        self.replay();need(self.lifecycle.store_verified is True,'INSTALLED_RUNTIME_ORIGINAL_STORE_READBACK_REQUIRED')

    def receipt(self):
        self.replay()
        return dict(schema_version='mas-installed-original-owner-runtime-admission/1.0',
            run_context=deepcopy(self.context),ordinary_policy_ref=deepcopy(self.ref),
            qualified_code_refs=deepcopy(self.profile['qualified_code_refs']),
            ordinary_runtime_ports=deepcopy(self.profile['ordinary_runtime_ports']),
            independent_ordinary_source_check='replayed',
            original_store_verified=self.lifecycle.store_verified is True,snapshot_required_for_startup=False,
            formal_search_enabled=False,LLM_execution=False,fixture_only=False)

    def authorize(self,entry,operation,capability):
        self.require_business();a=self.authority
        need(capability is a.capability and operation in OPERATIONS and operation in a.policy['allowed_operations'],
             'INSTALLED_RUNTIME_SCOPED_OPERATION_REQUIRED')
        module=sys.modules.get('mas_installed_product.local_entry')
        need(module is not None and type(entry) is vars(module).get('LocalProjectBaselineEntry'),
             'INSTALLED_RUNTIME_ORIGINAL_PROJECT_ENTRY_REQUIRED')
        entry._same_original_store()
        if operation in {'read_material_intake_operation','read_lifecycle_diagnostic','read_optimization_journal'}:
            self._verify_read_store(entry.owner)
        else:
            self.lifecycle.verify_open_store(entry.owner)
        need(entry.project==self.lifecycle.original_project_scope,'INSTALLED_RUNTIME_OTHER_PROJECT_OR_STORE_REFUSED')
        return dict(policy_ref=deepcopy(self.ref),owner_scope=deepcopy(entry.project['scope']),fixture_only=False,
            original_owner_binding=dict(schema_version='mas-installed-original-store-owner-binding/1.0',
                policy_ref=deepcopy(self.ref),run_context=deepcopy(self.context),original_store=deepcopy(entry.project['store'])))

    def _verify_read_store(self, owner):
        if getattr(self,'_library_read_scope',None) is None:
            return self.lifecycle.verify_open_store(owner)
        # Source bytes are held between this serial read scope's fresh boundaries.
        self.lifecycle.replay_identity()
        return self.lifecycle._verify_original_writer(owner)

    def historical_project_stores(self):
        """Native origins available during this selected project's lifetime."""
        from standalone_r1.store_continuity import historical_project_stores, project_scope
        lifecycle = self.lifecycle
        continuity = lifecycle.store_continuity
        if continuity is None:
            return ()
        created_on = lifecycle.project['local_project_scope']['store']
        history = historical_project_stores(continuity, created_on)
        if not history:
            return ()
        need(project_scope(lifecycle.project, lifecycle.initialization, continuity)
             == lifecycle.original_project_scope, 'INSTALLED_RUNTIME_OTHER_PROJECT_OR_STORE_REFUSED')
        return history

    def verify_canonical_role_publication(self,*,entry,capability,saved_owner,saved_command,current_command):
        """Current permission over accepted predecessor provenance; no old ports."""
        if getattr(self,'_library_read_scope',None) is None:
            with self.library_read_scope():
                return self.verify_canonical_role_publication(entry=entry,capability=capability,
                    saved_owner=saved_owner,saved_command=saved_command,current_command=current_command)
        from .historical_role_publication import publication_bindings,exact_ref
        def current_boundary():
            self.require_business()
            need(capability is self.authority.capability,'CANONICAL_ROLE_CURRENT_CAPABILITY_REQUIRED')
            self.authority.canonical_permission('read_assessment',entry.project)
            entry._same_original_store();self._verify_read_store(entry.owner)
            need(entry.project==self.lifecycle.original_project_scope,'CANONICAL_ROLE_OTHER_PROJECT_OR_STORE_REFUSED')
        current_boundary()
        try:
            old_ref=saved_owner.get('pipeline_policy_ref') if type(saved_owner) is dict else None
            exact_ref(old_ref)
            resource,_=self._selected_predecessor(old_ref,'CANONICAL_ROLE')
            predecessor=self._validated_predecessor(resource,old_ref)
            return publication_bindings(saved_owner=saved_owner,saved_command=saved_command,
                current_command=current_command,predecessor=predecessor)
        finally:current_boundary()

    def verify_saved_optimization_binding(self,*,entry,capability,header,checkpoint,allow_store_continuation=False):
        """Current capability over one exact accepted predecessor; no old ports."""
        from .optimization_predecessor import validate_saved_optimization
        if getattr(self,'_library_read_scope',None) is None:
            with self.library_read_scope():
                return self.verify_saved_optimization_binding(entry=entry,capability=capability,
                    header=header,checkpoint=checkpoint,allow_store_continuation=allow_store_continuation)
        current=self.authorize(entry,'read_optimization_journal',capability)
        old_ref=header['owner_binding']['policy_ref'];exact_ref(old_ref)
        resource,value=self._selected_predecessor(old_ref,'OPTIMIZATION')
        _,old_policy=self._read_predecessor(resource,old_ref,policy_ref=value['ordinary_policy']['retained_ref'])
        choice, continuity = self.legacy_append_request_reader, self.lifecycle.store_continuity
        if allow_store_continuation and choice is not None and continuity is not None:
            old_owner=header['owner_binding']['original_owner_binding']
            old_context=old_owner.get('run_context')
            before, after = old_owner.get('original_store'), continuity['after']
            if (type(old_context) is dict and before in self.historical_project_stores()
                    and old_context.get('original_store') == before
                    and continuity['projects'].get(current['owner_scope']['project_id'])
                    == current['original_owner_binding']['run_context']['project_creation_receipt_ref']
                    and current['original_owner_binding']['original_store'] == after
                    and current['original_owner_binding']['run_context']['original_store'] == after):
                accepted=self.lifecycle.verify_store_successor_for_reader(
                    entry.owner,format=choice['format'],continuity_ref=choice['continuity_ref'])
                need(accepted == {'store_id':choice['successor_store_id'],'native_database':after,
                                  'continuity_ref':choice['continuity_ref']}
                     and choice['native_database'] == after,'OPTIMIZATION_EXACT_STORE_SUCCESSOR_REQUIRED')
                self._read(choice['continuity_ref'])
                # Compare against the exact historical native pair. The original header stays unchanged.
                current=deepcopy(current)
                current_owner=current['original_owner_binding']
                current_owner['original_store']=before
                current_owner['run_context']['original_store']=before
        validate_saved_optimization(header=header,checkpoint=checkpoint,current_owner=current,
            old_profile=old_policy,current_profile=self.profile)
        self.authorize(entry,'read_optimization_journal',capability)

    def _selected_predecessors(self,reason_prefix):
        """Index the selected immutable roster once inside one admitted read."""
        if self._predecessor_index is None:
            resources=self.profile['policy'].get('canonical_role_publication_predecessors',[])
            need(type(resources) is list and len(resources)<=len(self.profile['source_files']),
                 reason_prefix+'_ACCEPTED_PREDECESSOR_SELECTION_REQUIRED')
            for resource in resources:exact_ref(resource)
            need(len({r['relative_path'] for r in resources})==len(resources),
                 reason_prefix+'_DUPLICATE_PREDECESSOR_RESOURCE')
            index={}
            for resource in resources:
                value=document(self._read(resource))
                previous=value.get('ordinary_policy',{}).get('original_ref')
                exact_ref(previous)
                index.setdefault(canonical(previous),[]).append((resource,value))
            self._predecessor_index=index
            self._predecessor_policy_hashes=tuple(hashlib.sha256(raw).hexdigest() for raw in index)
        return self._predecessor_index

    def canonical_role_predecessor_policy_hashes(self):
        """Exact locator suffixes only, within the current qualified read."""
        self.require_business()
        need(getattr(self,'_library_read_scope',None) is not None,
             'CANONICAL_ROLE_CURRENT_LIBRARY_READ_SCOPE_REQUIRED')
        self._selected_predecessors('CANONICAL_ROLE')
        return self._predecessor_policy_hashes

    def _selected_predecessor(self,old_ref,reason_prefix):
        index=self._selected_predecessors(reason_prefix)
        need(bool(index),reason_prefix+'_ACCEPTED_PREDECESSOR_SELECTION_REQUIRED')
        matches=index.get(canonical(old_ref),[])
        need(len(matches)==1,reason_prefix+'_SAVED_POLICY_NOT_ACCEPTED_PREDECESSOR')
        return matches[0]

    def _validated_predecessor(self,resource,old_ref):
        key=canonical(resource)
        value=self._scope_predecessors.get(key)
        if value is None:
            value,_=self._read_predecessor(resource,old_ref)
            self._scope_predecessors[key]=value
        return value

    def _read_predecessor(self,resource,old_ref,*,policy_ref=None):
        from .historical_role_publication import validate_predecessor
        def checked(read):
            value=validate_predecessor(resource=resource,read=read,
                current_record=self.lifecycle.record,current_initialization=self.lifecycle.initialization,
                saved_policy_ref=old_ref)
            return value, document(read(policy_ref)) if policy_ref is not None else None

        if self._historical_predecessor_scope is None:
            return checked(self._read)

        def read_scoped():
            with self._historical_predecessor_scope(resource) as read:
                return checked(read)

        failures=self._scope_predecessor_failures
        key=canonical(resource)
        failure=failures.get(key)
        if failure is None:
            try:
                return read_scoped()
            except (OSError, ValueError, KeyError, TypeError, RuntimeError) as error:
                failure=type(error).__name__+':'+str(error)
                failures[key]=failure
        # Raising outside the handler avoids retaining historical raw bytes.
        raise ValueError('CANONICAL_PREDECESSOR_HISTORICAL_READ_FAILED:'+failure)

    def original_pool_receipt(self):
        if getattr(self.lifecycle, 'library_only', False):
            self.replay()
        else:
            self.require_business()
        return deepcopy(self.lifecycle.initialization['pool'])

    def close(self):self.closed=True
