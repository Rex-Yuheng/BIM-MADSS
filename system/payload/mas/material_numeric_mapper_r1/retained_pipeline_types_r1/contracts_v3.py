"""Explicit v3 grain: original selectors and separate per-field review scopes.

This new representation inherits no v2/finite63/legacy8 authority. ProvenancePin
is an opaque original locator, never a filesystem-read permission or alias.
"""
from __future__ import annotations
from dataclasses import asdict, dataclass
import re

from .contracts import FileRef, TypedGap, PipelineRefusal, document, encoded, digest, need, pointer

INDEX_VERSION = 'mas-material-compact-index/3.0'
PROFILE = 'mas-generic-material-static-pipeline/3.0'
SCOPE = 'MAS_GENERIC_MATERIAL_STATIC_PIPELINE_R3'
DOMAIN_LABELS = {'ENV':'ENV', 'ECO':'ECO', 'Constraint':'CONSTRAINT', 'SOC':'SOC', 'Lifetime':'RSL'}
DOMAINS = tuple(DOMAIN_LABELS.values())


def json_pointer(value):
    need(type(value) is str and (value == '' or value.startswith('/'))
         and re.search(r'~(?![01])', value) is None, 'EXACT_V3_SELECTOR_REQUIRED')
    return value


@dataclass(frozen=True)
class ProvenancePin:
    """Literal source evidence pin; absolute original locators stay opaque."""
    path: str
    bytes: int
    sha256: str
    def __post_init__(self):
        need(type(self.path) is str and bool(self.path), 'EXACT_ORIGINAL_PROVENANCE_LOCATOR_REQUIRED')
        FileRef('_original_pin_', self.bytes, self.sha256)
    def verify(self, raw):
        FileRef('_original_pin_', self.bytes, self.sha256).verify(raw)


@dataclass(frozen=True)
class Selector:
    file: FileRef
    json_pointer: str
    def __post_init__(self):
        need(isinstance(self.file, FileRef), 'EXACT_V3_SELECTOR_FILE_REQUIRED')
        json_pointer(self.json_pointer)
    def select(self, raw):
        self.file.verify(raw)
        return pointer(document(raw), self.json_pointer)


@dataclass(frozen=True)
class ValueOrigin:
    namespace: str
    selector: Selector
    origin_binding_ref: ProvenancePin
    def __post_init__(self):
        need(type(self.namespace) is str and bool(self.namespace) and isinstance(self.selector, Selector)
             and isinstance(self.origin_binding_ref, ProvenancePin), 'EXACT_V3_NAMESPACE_AND_SELECTOR_BINDING_REQUIRED')
    @classmethod
    def from_source(cls, row, *, default_pointer=None):
        need(type(row) is dict and set(row) in ({'namespace','file','origin_binding_ref'},
             {'namespace','file','origin_binding_ref','json_pointer'}), 'EXACT_ORIGINAL_VALUE_ORIGIN_SHAPE_REQUIRED')
        selected = row.get('json_pointer', default_pointer)
        need(selected is not None, 'ORIGINAL_POINTER_MUST_NOT_BE_DISCARDED')
        return cls(row['namespace'], Selector(FileRef(**row['file']), selected), ProvenancePin(**row['origin_binding_ref']))
    def as_source(self):
        return {'namespace':self.namespace, 'file':asdict(self.selector.file),
            'json_pointer':self.selector.json_pointer, 'origin_binding_ref':asdict(self.origin_binding_ref)}
    def with_pointer(self, selected):
        return ValueOrigin(self.namespace, Selector(self.selector.file, selected), self.origin_binding_ref)


@dataclass(frozen=True)
class SignatureFact:
    signature_id: str
    signature_ref: FileRef
    signer_id: str
    signed_at: str
    def __post_init__(self):
        need(all(type(x) is str and bool(x) for x in (self.signature_id,self.signer_id,self.signed_at)),
             'EXACT_ORIGINAL_SIGNATURE_FACT_REQUIRED')


@dataclass(frozen=True)
class ReviewCoverage:
    domain: str
    field_id: str
    scope_id: str
    scope_origin: ValueOrigin
    source_conversion: ValueOrigin
    official_environment: ValueOrigin
    final_decision: ValueOrigin
    signature_event: ValueOrigin
    signature: SignatureFact
    fields_and_claims: tuple[str,...]
    outcome: str
    original_scope_status: str
    reason: str
    limits: tuple[str,...]
    binding_json: str
    source_pins: tuple[FileRef,...]
    def __post_init__(self):
        need(self.domain in DOMAINS and type(self.scope_id) is str and bool(self.scope_id)
             and type(self.fields_and_claims) is tuple and bool(self.fields_and_claims)
             and all(type(x) is str for x in self.fields_and_claims)
             and self.field_id in self.fields_and_claims, 'ONE_EXACT_ORIGINAL_FIELD_SCOPE_REQUIRED')
        need(type(self.limits) is tuple and all(type(x) is str for x in self.limits)
             and bool(self.reason) and bool(self.outcome) and bool(self.original_scope_status),
             'ORIGINAL_DISPOSITION_REASON_AND_LIMITS_REQUIRED')
        origins=(self.scope_origin,self.source_conversion,self.official_environment,self.final_decision,self.signature_event)
        need(all(x.namespace==self.scope_origin.namespace and x.selector.file==self.scope_origin.selector.file
                 and x.origin_binding_ref==self.scope_origin.origin_binding_ref for x in origins),
             'CONTRIBUTIONS_AND_DECISION_MUST_JOIN_THE_SAME_ORIGINAL_REVIEW')
        document(self.binding_json.encode('utf-8'))


@dataclass(frozen=True)
class CanonicalNavigation:
    state: str
    component_type: str | None
    catalogue_ref: FileRef | None
    catalogue_provenance_ref: ProvenancePin | None
    catalogue_pointer: str | None
    selection_ref: ProvenancePin | None
    source_state_id: str | None
    reason: str
    def __post_init__(self):
        need(self.state in ('bound_navigation_only','pending') and bool(self.reason), 'EXPLICIT_NAVIGATION_STATE_REQUIRED')
        if self.state=='bound_navigation_only':
            need(all(x is not None for x in (self.component_type,self.catalogue_ref,self.catalogue_pointer,
                 self.selection_ref,self.source_state_id)), 'EXACT_ROOT_NAVIGATION_ROW_REQUIRED')
            json_pointer(self.catalogue_pointer)
        else:
            need(self.component_type is None and self.catalogue_pointer is None, 'PENDING_NAVIGATION_MUST_NOT_GUESS_COMPONENT')


@dataclass(frozen=True)
class DomainView:
    domain: str
    original_domain_label: str
    field_id: str
    review_scope_id: str
    value_origin: ValueOrigin
    permitted_use_origins: tuple[ValueOrigin,...]
    applicability_limit_origins: tuple[ValueOrigin,...]
    native_unit: str | None
    original_projection_json: str
    gaps: tuple[TypedGap,...]
    def __post_init__(self):
        need(DOMAIN_LABELS.get(self.original_domain_label)==self.domain and bool(self.field_id)
             and bool(self.review_scope_id) and bool(self.permitted_use_origins), 'EXACT_DOMAIN_FIELD_USE_SELECTOR_REQUIRED')
        document(self.original_projection_json.encode('utf-8'))
        need(self.native_unit is None or (type(self.native_unit) is str and bool(self.native_unit)),
             'ORIGINAL_NATIVE_UNIT_OR_TYPED_ABSENCE_REQUIRED')


@dataclass(frozen=True)
class IndexEntry:
    entry_id: str
    identity: tuple[str,str,str]
    database_version: str
    profile_id: str
    profile_origin: ValueOrigin
    use_origin: ValueOrigin
    physical_origin: ValueOrigin
    release_id: str
    path_id: str | None
    canonical_slot_id: str
    original_component_type: str | None
    original_main_component_id: str | None
    navigation: CanonicalNavigation
    review_coverages: tuple[ReviewCoverage,...]
    domain_views: tuple[DomainView,...]
    gaps: tuple[TypedGap,...]
    def __post_init__(self):
        need(len(self.identity)==3 and all(type(x) is str and bool(x) for x in self.identity)
             and bool(self.entry_id) and bool(self.database_version) and bool(self.profile_id)
             and bool(self.release_id) and bool(self.canonical_slot_id), 'EXACT_V3_MATERIAL_PROFILE_USE_IDENTITY_REQUIRED')
        need(self.path_id is None or type(self.path_id) is str, 'ORIGINAL_PATH_NULL_OR_LITERAL_REQUIRED')
        need(all(x is None or (type(x) is str and bool(x)) for x in
                 (self.original_component_type,self.original_main_component_id)), 'ORIGINAL_NULL_NAVIGATION_MUST_BE_PRESERVED')
        keys=[(x.domain,x.field_id,x.scope_id) for x in self.review_coverages]
        need(len(keys)==len(set(keys)) and bool(keys), 'EXACT_MULTI_COVERAGE_CARDINALITY_REQUIRED')
        for view in self.domain_views:
            matches=[x for x in self.review_coverages if (x.domain,x.field_id,x.scope_id)==
                (view.domain,view.field_id,view.review_scope_id)]
            need(len(matches)==1 and self.use_origin in view.permitted_use_origins,
                 'VIEW_REQUIRES_ITS_OWN_EXACT_REVIEW_SCOPE_AND_USE')
    def coverage(self, domain, field_id):
        found=[x for x in self.review_coverages if x.domain==domain and x.field_id==field_id]
        need(len(found)==1,'EXACT_DOMAIN_USE_COVERAGE_UNAVAILABLE_OR_AMBIGUOUS')
        return found[0]


@dataclass(frozen=True)
class CompactIndex:
    schema_version: str
    mode_id: str
    data_origin: str
    source_batch_ref: ProvenancePin
    source_request_ref: ProvenancePin
    source_interface_id: str
    source_interface_version: str
    source_adoption_state: str
    adopted_selection_ref: FileRef | None
    material_count: int
    profile_count: int
    use_count: int
    entries: tuple[IndexEntry,...]
    def __post_init__(self):
        need(self.schema_version==INDEX_VERSION and self.mode_id=='material_mode'
             and self.data_origin in ('real_issued_source','synthetic_fixture') and bool(self.entries),
             'EXPLICIT_V3_DATA_ORIGIN_AND_MODE_REQUIRED')
        need(self.source_adoption_state in ('not_adopted','adopted') and bool(self.source_interface_id)
             and bool(self.source_interface_version), 'CANDIDATE_SOURCE_AND_CONSUMER_ADOPTION_MUST_BE_SEPARATE')
        need(len({x.entry_id for x in self.entries})==len(self.entries), 'DUPLICATE_V3_ENTRY_ID')
        materials={(x.identity,x.database_version) for x in self.entries}
        profiles={(x.identity,x.database_version,x.profile_id,x.profile_origin) for x in self.entries}
        uses={(x.identity,x.database_version,x.profile_id,x.use_origin,x.path_id) for x in self.entries}
        need(all(type(x) is int for x in (self.material_count,self.profile_count,self.use_count)) and
             (self.material_count,self.profile_count,self.use_count)==(len(materials),len(profiles),len(uses)),
             'MATERIAL_PROFILE_USE_COUNTS_MUST_BE_SEPARATE_EXACT_COUNTS')
    def record(self):
        return asdict(self)
    def statistics(self):
        scopes={(c.scope_origin,c.scope_id) for e in self.entries for c in e.review_coverages}
        signatures={c.signature for e in self.entries for c in e.review_coverages}
        return {'materials':self.material_count,'profiles':self.profile_count,'uses':self.use_count,
            'field_use_projections':sum(len(e.review_coverages) for e in self.entries),
            'original_scopes':len(scopes),'original_signature_events':len(signatures)}
    @classmethod
    def from_bytes(cls, raw):
        try:
            row=document(raw)
            origin=lambda x:ValueOrigin(x['namespace'],Selector(FileRef(**x['selector']['file']),x['selector']['json_pointer']),
                ProvenancePin(**x['origin_binding_ref']))
            coverages=lambda x:ReviewCoverage(**{**x,**{k:origin(x[k]) for k in
                ('scope_origin','source_conversion','official_environment','final_decision','signature_event')},
                'signature':SignatureFact(**{**x['signature'],'signature_ref':FileRef(**x['signature']['signature_ref'])}),
                'fields_and_claims':tuple(x['fields_and_claims']),'limits':tuple(x['limits']),
                'source_pins':tuple(FileRef(**p) for p in x['source_pins'])})
            entries=[]
            for x in row['entries']:
                nav=dict(x['navigation'])
                nav['catalogue_ref']=None if nav['catalogue_ref'] is None else FileRef(**nav['catalogue_ref'])
                for k in ('catalogue_provenance_ref','selection_ref'):nav[k]=None if nav[k] is None else ProvenancePin(**nav[k])
                entries.append(IndexEntry(**{**x,'identity':tuple(x['identity']),
                    **{k:origin(x[k]) for k in ('profile_origin','use_origin','physical_origin')},
                    'navigation':CanonicalNavigation(**nav),'review_coverages':tuple(coverages(c) for c in x['review_coverages']),
                    'domain_views':tuple(DomainView(**{**v,'value_origin':origin(v['value_origin']),
                        'permitted_use_origins':tuple(origin(p) for p in v['permitted_use_origins']),
                        'applicability_limit_origins':tuple(origin(p) for p in v['applicability_limit_origins']),
                        'gaps':tuple(TypedGap(**g) for g in v['gaps'])}) for v in x['domain_views']),
                    'gaps':tuple(TypedGap(**g) for g in x['gaps'])}))
            return cls(**{**row,'source_batch_ref':ProvenancePin(**row['source_batch_ref']),
                'source_request_ref':ProvenancePin(**row['source_request_ref']),
                'adopted_selection_ref':None if row['adopted_selection_ref'] is None else FileRef(**row['adopted_selection_ref']),
                'entries':tuple(entries)})
        except PipelineRefusal:raise
        except (KeyError,ValueError,TypeError,AttributeError):
            raise PipelineRefusal('V3_COMPACT_INDEX_SCHEMA_INVALID') from None
