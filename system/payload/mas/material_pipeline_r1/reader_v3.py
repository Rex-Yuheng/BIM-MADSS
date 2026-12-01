"""V3 exact domain/use reader; genuine new original Owner ports remain mandatory.

Read-only Source successor. The v2 intake writer cannot consume v3 DTOs and no
new transaction, Store, Owner lease or producer authentication is inferred here.
"""
from __future__ import annotations
from dataclasses import asdict, dataclass
from pathlib import Path
import re
import threading

from .contracts import FileRef, need, document, encoded, digest, pointer
from .contracts_v3 import CompactIndex, ValueOrigin, PROFILE, SCOPE
from .custody import NativeOrigin, fingerprint, native_path, no_reparse
from .owner import MaterialPipelineOwner as _RetainedNativeCore
from .resources import SharedResourceBroker


@dataclass(frozen=True)
class AcceptedGrainSelection:
    profile: str
    scope_id: str
    binding_ref: FileRef
    index_ref: FileRef
    canonical_repository_root: Path
    repository_native_identity: tuple
    qualification_ref: FileRef | None
    current_roles: tuple[FileRef,...]
    validator_ref: FileRef | None
    code_closure_ref: FileRef | None
    adopted_selection_ref: FileRef | None
    origins: tuple[NativeOrigin,...]
    allowed_value_origins: tuple[ValueOrigin,...]
    permitted_entry_ids: tuple[str,...]
    fixture_only: bool
    def fingerprint(self):
        return digest({'profile':self.profile,'scope':self.scope_id,'binding':asdict(self.binding_ref),
            'index':asdict(self.index_ref),'root':str(native_path(self.canonical_repository_root)),
            'root_identity':self.repository_native_identity,'qualification':None if self.qualification_ref is None else asdict(self.qualification_ref),
            'roles':[asdict(x) for x in self.current_roles],'validator':None if self.validator_ref is None else asdict(self.validator_ref),
            'code':None if self.code_closure_ref is None else asdict(self.code_closure_ref),
            'adoption':None if self.adopted_selection_ref is None else asdict(self.adopted_selection_ref),
            'values':[asdict(x) for x in self.allowed_value_origins],'entries':self.permitted_entry_ids,
            'origins':[{'namespace':x.namespace,'ref':asdict(x.ref),'path':str(native_path(x.source_origin)),
                'identity':x.expected_identity} for x in self.origins],'fixture_only':self.fixture_only})


class MaterialGrainOwner:
    # Reuse exact retained descriptor/cache/close implementation. No second pool,
    # connection, queue or independent raw-memory accounting is introduced.
    _borrow=_RetainedNativeCore._borrow
    _origin=_RetainedNativeCore._origin
    _key=_RetainedNativeCore._key
    close=_RetainedNativeCore.close
    def __init__(self, repository_root, *, selection, broker, authority_port=None, validator_port=None,
                 canonical_repository_root=None):
        need(type(selection) is AcceptedGrainSelection and selection.profile==PROFILE and selection.scope_id==SCOPE,
             'NEW_V3_ORIGINAL_OWNER_SELECTION_REQUIRED_NO_V2_INHERITANCE')
        need(type(selection.fixture_only) is bool and isinstance(broker,SharedResourceBroker),
             'ONE_ORIGINAL_SHARED_BROKER_AND_EXPLICIT_DATA_ORIGIN_REQUIRED')
        self.selection,self.broker,self.authority_port,self.validator_port=selection,broker,authority_port,validator_port
        self.repository_root=native_path(repository_root)
        self.scope=selection.fingerprint();self._lock=threading.RLock();self._closed=False
        self.metrics={'opens':0,'closes':0,'bytes':0,'verified_reads':0,'payload_reads':0,'metadata_reads':0,
            'proof_verifications':0,'validator_calls':0,'index_pages':0,'queries':0}
        if selection.fixture_only:
            need(canonical_repository_root is not None,'FIXTURE_CANONICAL_ROOT_REQUIRED')
            actual=Path(repository_root).resolve(strict=True);canonical=Path(canonical_repository_root).resolve(strict=True)
            need(not actual.is_relative_to(canonical) and not canonical.is_relative_to(actual) and
                 re.fullmatch('mas_material_pipeline_fixture_[a-f0-9]{32}',actual.name),
                 'REPOSITORY_EXTERNAL_UNIQUE_FIXTURE_REQUIRED')
            need(all(native_path(x.source_origin).is_relative_to(self.repository_root) for x in selection.origins),
                 'FIXTURE_NATIVE_ORIGINS_MUST_STAY_IN_THE_SAME_SYNTHETIC_ROOT')
        else:
            need(selection.qualification_ref is not None and len(selection.current_roles)==5 and
                 selection.validator_ref is not None and selection.code_closure_ref is not None and
                 selection.adopted_selection_ref is not None and authority_port is not None and validator_port is not None,
                 'V3_ORIGINAL_OWNER_QUALIFIERS_UNBOUND')
            need(getattr(authority_port,'interface_version',None)==PROFILE and
                 getattr(validator_port,'interface_ref',None)==selection.validator_ref,
                 'EXACT_V3_AUTHORITY_AND_VALIDATOR_PORT_REQUIRED')
            need(self.repository_root==native_path(selection.canonical_repository_root) and
                 all(x.expected_identity is not None for x in selection.origins),
                 'EXACT_ORIGINAL_CANONICAL_ROOT_AND_NATIVE_IDENTITIES_REQUIRED')
        self._root_identity=fingerprint(no_reparse(self.repository_root).stat())[:3]
        need(self._root_identity==selection.repository_native_identity,'ORIGINAL_ROOT_NATIVE_IDENTITY_CHANGED')
        self._origins={(x.namespace,x.ref):x for x in selection.origins}
        need(len(self._origins)==len(selection.origins),'DUPLICATE_NATIVE_ORIGIN_BINDING_FORBIDDEN')
        try:
            self.assert_current()
            with self._borrow('metadata',selection.binding_ref) as raw:binding=document(raw)
            need(binding=={'schema_version':'mas-original-grain-reader-binding/3.0','profile':PROFILE,'scope_id':SCOPE,
                'index_ref':asdict(selection.index_ref),'permitted_entry_ids':list(selection.permitted_entry_ids),
                'allowed_value_origins':[asdict(x) for x in selection.allowed_value_origins],
                'fixture_only':selection.fixture_only},'EXACT_INDEPENDENT_V3_READ_BINDING_REQUIRED')
            with self._borrow('metadata',selection.index_ref) as raw:self.index=CompactIndex.from_bytes(raw)
            if selection.fixture_only:
                need(self.index.data_origin=='synthetic_fixture','REAL_SOURCE_CANNOT_ENTER_FIXTURE_OWNER')
            else:
                need(self.index.data_origin=='real_issued_source' and self.index.adopted_selection_ref==selection.adopted_selection_ref,
                     'CANDIDATE_PREPARATION_IS_NOT_V3_CONSUMER_ADOPTION')
                authority_port.verify_adopted_index(selection,self.index)
            self._entries={x.entry_id:x for x in self.index.entries}
            need(set(selection.permitted_entry_ids).issubset(self._entries),'ENTRY_OUTSIDE_EXACT_V3_OWNER_SELECTION')
        except BaseException:
            self.close();raise
    def assert_current(self):
        need(not self._closed,'V3_ORIGINAL_OWNER_CLOSED')
        if hasattr(self,'_root_identity'):
            need(fingerprint(no_reparse(self.repository_root).stat())[:3]==self._root_identity,
                 'ORIGINAL_ROOT_NATIVE_IDENTITY_CHANGED')
        if not self.selection.fixture_only:self.authority_port.assert_current(self.selection)
    def _value(self, origin):
        self.assert_current()
        need(origin in self.selection.allowed_value_origins,'SELECTOR_OUTSIDE_EXACT_V3_ORIGINAL_OWNER_SCOPE')
        if not self.selection.fixture_only:self.authority_port.verify_value_origin(self.selection,origin)
        with self._borrow(origin.namespace,origin.selector.file) as raw:
            return origin.selector.select(raw)
    def _contribution(self, origin, expected_step):
        self.assert_current()
        need(origin in self.selection.allowed_value_origins,'SELECTOR_OUTSIDE_EXACT_V3_ORIGINAL_OWNER_SCOPE')
        if not self.selection.fixture_only:self.authority_port.verify_value_origin(self.selection,origin)
        with self._borrow(origin.namespace,origin.selector.file) as raw:
            result=origin.selector.select(raw)
            parent=re.fullmatch(r'(/verification_steps/(?:0|[1-9][0-9]*))/scope_results/(?:0|[1-9][0-9]*)',
                                origin.selector.json_pointer)
            need(parent is not None,'ORIGINAL_CONTRIBUTION_STEP_IDENTITY_MISMATCH')
            # Inspect the parent only inside the same verified review bytes.
            # No parent selector is minted or added to the Owner's exact grants.
            step=pointer(document(raw),parent.group(1))
            need(type(step) is dict and step.get('step_id')==expected_step,
                 'ORIGINAL_CONTRIBUTION_STEP_IDENTITY_MISMATCH')
            return result
    def _entry(self, entry_id):
        self.assert_current()
        need(entry_id in self.selection.permitted_entry_ids and entry_id in self._entries,'EXACT_V3_ENTRY_NOT_PERMITTED')
        return self._entries[entry_id]
    def page(self, *, offset=0, limit=50, canonical_component=None):
        self.assert_current()
        need(type(offset) is int and offset>=0 and type(limit) is int and 0<limit<=200,'BOUNDED_INDEX_PAGE_REQUIRED')
        selected=[x for x in self.index.entries if x.entry_id in self.selection.permitted_entry_ids and
            (canonical_component is None or (x.navigation.state=='bound_navigation_only' and
                                             x.navigation.component_type==canonical_component))]
        return {'schema_version':self.index.schema_version,'counts':self.index.statistics(),'entries':
            [asdict(x) for x in selected[offset:offset+limit]],'payload_read_performed':False,'scientific_ready':False}
    def read_view(self, entry_id, *, domain, field_id):
        entry=self._entry(entry_id);coverage=entry.coverage(domain,field_id)
        selected=[x for x in entry.domain_views if (x.domain,x.field_id,x.review_scope_id)==(domain,field_id,coverage.scope_id)]
        need(len(selected)==1,'EXACT_V3_DOMAIN_FIELD_VIEW_UNAVAILABLE')
        view=selected[0]
        scope=self._value(coverage.scope_origin)
        need(scope['scope_item_id']==coverage.scope_id and tuple(scope['fields_and_claims'])==coverage.fields_and_claims and
             scope['status']==coverage.original_scope_status and scope['reason']==coverage.reason and
             tuple(scope['limits'])==coverage.limits and scope['binding']==document(coverage.binding_json.encode('utf-8')) and
             tuple(FileRef(**x) for x in scope['source_pins'])==coverage.source_pins,
             'EXACT_ORIGINAL_SCOPE_LITERAL_FIELDS_LIMITS_OR_BINDING_CHANGED')
        steps=[self._contribution(coverage.source_conversion,'source_conversion'),
               self._contribution(coverage.official_environment,'official_environment')]
        need(all(x['scope_item_id']==coverage.scope_id for x in steps),'CONTRIBUTION_MUST_REMAIN_IN_ORIGINAL_SCOPE')
        decision=self._value(coverage.final_decision);signature=self._value(coverage.signature_event)
        need(decision['decision']==coverage.outcome and coverage.scope_id in decision['accepted_scope_item_ids'] and
             signature==asdict(coverage.signature),'ORIGINAL_FINAL_DECISION_OR_SIGNATURE_FACT_CHANGED')
        need(coverage.outcome in ('accepted','conditional') and coverage.original_scope_status in ('accepted','conditional'),
             'THIS_ORIGINAL_FIELD_SCOPE_IS_NOT_ACCEPTED')
        need(entry.use_origin in view.permitted_use_origins,'EXACT_ORIGINAL_USE_SELECTOR_NOT_COVERED')
        self.metrics['queries']+=1
        value=self._value(view.value_origin);self.metrics['payload_reads']+=1
        # Original validators own scientific applicability; this adapter only
        # returns static scoped evidence and never creates its own permission.
        if not self.selection.fixture_only:
            self.validator_port.verify_domain_use(self.selection,entry,coverage,view,value)
            self.metrics['validator_calls']+=1
        return {'schema_version':'mas-original-domain-use-evidence/3.0','domain':domain,'field_id':field_id,
            'entry_id':entry_id,'scope_id':coverage.scope_id,'scope_origin':asdict(coverage.scope_origin),
            'source_conversion':asdict(coverage.source_conversion),'official_environment':asdict(coverage.official_environment),
            'fields_and_claims':list(coverage.fields_and_claims),'limits':list(coverage.limits),
            'review_outcome':coverage.outcome,'signature_fact':asdict(coverage.signature),
            'profile_origin':asdict(entry.profile_origin),'use_origin':asdict(entry.use_origin),
            'value_origin':asdict(view.value_origin),'value':value,'native_unit':view.native_unit,
            'original_projection':document(view.original_projection_json.encode('utf-8')),
            'original_component_type':entry.original_component_type,'original_main_component_id':entry.original_main_component_id,
            'canonical_navigation':asdict(entry.navigation),'data_origin':self.index.data_origin,
            'source_adoption_state':self.index.source_adoption_state,'scientific_ready':False,
            'runtime_admission_created':False,'new_signature_created':False,'fixture_only':self.selection.fixture_only}


def create_material_grain_owner(repository_root, *, selection=None, broker=None, authority_port=None, validator_port=None):
    need(type(selection) is AcceptedGrainSelection and selection.fixture_only is False,'V3_CURRENT_PRODUCTION_OWNER_UNBOUND')
    return MaterialGrainOwner(repository_root,selection=selection,broker=broker,
        authority_port=authority_port,validator_port=validator_port)


def create_material_grain_owner_fixture(repository_root, *, selection, broker, canonical_repository_root):
    need(type(selection) is AcceptedGrainSelection and selection.fixture_only is True,'EXPLICIT_V3_SYNTHETIC_FIXTURE_REQUIRED')
    return MaterialGrainOwner(repository_root,selection=selection,broker=broker,canonical_repository_root=canonical_repository_root)
