"""Pure fixed-byte representation adapter; no filesystem/Owner/signature activation.

Only exact original selectors are composed. Original fields_and_claims are copied
as literal arrays; they are never split into an invented field/claim union.
"""
from dataclasses import asdict, dataclass
import re

from .contracts_v3 import (CompactIndex, INDEX_VERSION, DOMAIN_LABELS, CanonicalNavigation,
    DomainView, FileRef, IndexEntry, ProvenancePin, ReviewCoverage, Selector, SignatureFact,
    ValueOrigin, TypedGap, document, encoded, digest, need, pointer)


@dataclass(frozen=True)
class NavigationSelection:
    selection_ref: ProvenancePin
    catalogue_ref: FileRef
    catalogue_provenance_ref: ProvenancePin
    source_state_id: str
    rows: tuple[tuple[str,str,str],...]
    @classmethod
    def from_bytes(cls, selection_raw, selection_ref, catalogue_raw, *, catalogue_owner_relative_ref=None):
        selection_ref.verify(selection_raw)
        row=document(selection_raw)['canonical_navigation']
        provenance=ProvenancePin(**row['catalogue_ref']);provenance.verify(catalogue_raw)
        catalogue_ref=FileRef(provenance.path,provenance.bytes,provenance.sha256) if catalogue_owner_relative_ref is None else catalogue_owner_relative_ref
        need(type(catalogue_ref) is FileRef and (catalogue_ref.bytes,catalogue_ref.sha256)==(provenance.bytes,provenance.sha256),
             'EXPLICIT_OWNER_RELATIVE_CATALOGUE_REF_AND_NATIVE_PROVENANCE_REQUIRED')
        catalogue=document(catalogue_raw)
        observed=[]
        for item in row['rows']:
            selected=item['catalogue_pointer']
            need(re.fullmatch(r'/ordered_material_slots/(0|[1-9][0-9]*)/main_component_id',selected) is not None,
                 'EXACT_DECLARED_ROOT_NAVIGATION_SELECTOR_REQUIRED')
            original=pointer(catalogue,selected.rsplit('/',1)[0])
            need(original['slot_id']==item['slot_id'] and original['main_component_id']==item['component_type'],
                 'ROOT_NAVIGATION_ROW_OR_DECLARED_SLOT_MISMATCH')
            observed.append((item['slot_id'],item['component_type'],selected))
        need(len(observed)==len(catalogue['ordered_material_slots']) and
             len({x[0] for x in observed})==len(observed) and bool(row['source_state_id']),
             'EXACT_ROOT_NAVIGATION_VECTOR_REQUIRED')
        return cls(selection_ref,catalogue_ref,provenance,row['source_state_id'],tuple(observed))
    def lookup(self, declared_slot):
        found=[x for x in self.rows if x[0]==declared_slot]
        if len(found)!=1:
            return CanonicalNavigation('pending',None,self.catalogue_ref,self.catalogue_provenance_ref,None,self.selection_ref,self.source_state_id,
                'DECLARED_SLOT_HAS_NO_EXACT_ROOT_NAVIGATION_ROW_SOURCE_EXCEPTION_NOT_EXTENDED')
        slot,component,selected=found[0]
        return CanonicalNavigation('bound_navigation_only',component,self.catalogue_ref,self.catalogue_provenance_ref,selected,self.selection_ref,
            self.source_state_id,'EXACT_DECLARED_SLOT_ROW_ONLY_NOT_MATERIAL_APPLICABILITY_OR_BIM_INSTANCE')


def _identity(row):
    need(type(row) is dict and set(row)=={'authority_namespace_id','permanent_object_id','option_version'},
         'EXACT_ORIGINAL_IDENTITY_REQUIRED')
    return tuple(row[k] for k in ('authority_namespace_id','permanent_object_id','option_version'))


def _relative_selector(row, origin):
    need(set(row)=={'file','json_pointer'} and FileRef(**row['file'])==origin.selector.file,
         'SELECTOR_MUST_RETAIN_EXACT_ORIGINAL_FILE_AND_CONTEXT')
    return origin.with_pointer(row['json_pointer'])


def inspect_col_source_batch(*, request_raw, request_ref, batch_raw, batch_ref, origin_catalogue,
                             original_documents, navigation, data_origin):
    """Data grammar only. original_documents is supplied exact (namespace,FileRef)->bytes.

    No path is opened, Owner constructed, producer code imported or qualification
    granted. A real batch cannot enter the explicit TEST_ONLY fixture branch.
    """
    request_ref.verify(request_raw);batch_ref.verify(batch_raw)
    request,batch=document(request_raw),document(batch_raw)
    need(request['mode_id']==batch['mode_id']=='material_mode' and
         all(batch['selected_interface'].get(k)==request['selected_interface'].get(k) for k in ('interface_id','version')),
         'EXACT_SOURCE_BATCH_REQUEST_INTERFACE_REQUIRED')
    chosen=[x for x in request['interface_versions'] if
        (x['interface_id'],x['version'])==(request['selected_interface']['interface_id'],request['selected_interface']['version'])]
    need(len(chosen)==1 and chosen[0]==batch['selected_interface'],'EXPLICIT_SOURCE_INTERFACE_SELECTION_REQUIRED')
    if data_origin=='synthetic_fixture':
        need(batch.get('test_only') is True and request.get('test_only') is True,
             'REAL_SOURCE_CANNOT_BE_RELABELLED_AS_FIXTURE')
    else:
        need(data_origin=='real_issued_source' and batch.get('test_only',False) is False,
             'REAL_SOURCE_DATA_ORIGIN_MUST_REMAIN_EXPLICIT')
    need(batch['new_signature_or_issued_release_created'] is False and
         batch['owner_authentication_or_qualification_performed'] is False and
         batch['scientific_or_runtime_admission_created'] is False,
         'PREPARATION_IS_NOT_SIGNATURE_AUTHENTICATION_OR_ADMISSION')
    catalogue={}
    for raw in origin_catalogue:
        origin=ValueOrigin.from_source(raw,default_pointer='')
        key=(origin.namespace,origin.selector.file)
        need(key not in catalogue or catalogue[key]==origin,'DUPLICATE_NAMESPACE_FILE_WITH_DIFFERENT_BINDING')
        catalogue[key]=origin
    def original(origin):
        key=(origin.namespace,origin.selector.file)
        need(key in original_documents,'EXACT_ORIGINAL_METADATA_BYTES_NOT_SUPPLIED')
        raw=original_documents[key]
        origin.selector.file.verify(raw)
        return document(raw)
    def resolve(relative, *, review_origin, use_origin):
        file=FileRef(**relative['file'])
        namespace=use_origin.namespace if file==use_origin.selector.file else review_origin.namespace
        # The enclosing original context supplies namespace/custody provenance.
        # This preserves an opaque declared ref; it creates NO native mapping.
        # A later qualified reader still requires its exact NativeOrigin and
        # ValueOrigin grant. Never replace this FileRef by an equal-hash member.
        context=use_origin if file==use_origin.selector.file else review_origin
        return ValueOrigin(namespace,Selector(file,relative['json_pointer']),context.origin_binding_ref)
    requests={_identity(x['object_identity']):x for x in request['members']}
    compact={(_identity(x['object_identity']),x['profile_id'],digest(x['use_origin'])):x for x in batch['compact_index']}
    entries=[]
    for member in batch['members']:
        identity=_identity(member['object_identity']);need(identity in requests,'MATERIAL_OUTSIDE_EXACT_SOURCE_REQUEST')
        requested=requests[identity]
        review_origin=ValueOrigin.from_source(member['original_review_origin'],default_pointer='')
        need(review_origin==ValueOrigin.from_source(requested['review_origin'],default_pointer=''),
             'EXACT_REQUESTED_ORIGINAL_REVIEW_ORIGIN_REQUIRED')
        review=original(review_origin)
        for profile in member['profiles']:
            profile_origin=ValueOrigin.from_source(profile['original_profile_origin'])
            selected_profiles=[x for x in requested['profile_selections'] if x['profile_id']==profile['profile_id']]
            need(len(selected_profiles)==1,'PROFILE_OUTSIDE_EXACT_SOURCE_REQUEST')
            for use in profile['uses']:
                use_origin=ValueOrigin.from_source(use['origin'])
                key=(identity,profile['profile_id'],digest(use['origin']))
                need(key in compact,'USE_OUTSIDE_EXACT_SOURCE_COMPACT_INDEX')
                index=compact[key]
                need(use_origin in tuple(ValueOrigin.from_source(x['origin']) for x in selected_profiles[0]['uses']),
                     'USE_SELECTOR_OUTSIDE_EXACT_SOURCE_PROFILE')
                coverages,views=[],[]
                for label,projection in use['views'].items():
                    need(label in DOMAIN_LABELS,'EXPLICIT_DOMAIN_LABEL_MAP_REQUIRED')
                    domain=DOMAIN_LABELS[label]
                    for projected in projection['field_bindings']:
                        disposition=projected['review_disposition'];binding=projected['original_field_binding']
                        scope_origin=_relative_selector(disposition['scope_item_ref'],review_origin)
                        scope=pointer(review,scope_origin.selector.json_pointer)
                        need(scope['scope_item_id']==disposition['scope_item_id'] and
                             disposition['field_id']==binding['field_id'] and binding['field_id'] in scope['fields_and_claims'] and
                             scope['binding']==requested['expected_review_binding'] and
                             scope['status']==disposition['original_scope_status'] and
                             scope['reason']==disposition['reason'] and scope['limits']==disposition['limits'],
                             'ORIGINAL_FIELD_SCOPE_LITERAL_BINDING_OR_DISPOSITION_CHANGED')
                        steps=[]
                        need(disposition['original_step_ids']==['source_conversion','official_environment'] and
                             len(disposition['original_step_result_refs'])==2,'TWO_ORIGINAL_CONTRIBUTION_SELECTORS_REQUIRED')
                        for step_id,source in zip(disposition['original_step_ids'],disposition['original_step_result_refs']):
                            selected=_relative_selector(source,review_origin)
                            need(pointer(review,selected.selector.json_pointer)['scope_item_id']==scope['scope_item_id'] and
                                 pointer(review,selected.selector.json_pointer.rsplit('/scope_results/',1)[0])['step_id']==step_id,
                                 'CONTRIBUTION_SELECTOR_MUST_JOIN_ITS_ORIGINAL_SCOPE_AND_STEP')
                            steps.append(selected)
                        signature=SignatureFact(**{**disposition['original_signature_event'],
                            'signature_ref':FileRef(**disposition['original_signature_event']['signature_ref'])})
                        need(asdict(signature)==review['signature_event'] and
                             review['final_decision']['decision']==disposition['original_final_decision'] and
                             scope['scope_item_id'] in review['final_decision']['accepted_scope_item_ids'],
                             'EXACT_ORIGINAL_FINAL_DECISION_AND_SHARED_SIGNATURE_REQUIRED')
                        fields=scope['fields_and_claims']
                        need(type(fields) is list and all(type(x) is str for x in fields),
                             'OPAQUE_FIELDS_AND_CLAIMS_ARRAY_MUST_BE_COPIED_LITERAL')
                        coverage=ReviewCoverage(domain,binding['field_id'],scope['scope_item_id'],scope_origin,
                            steps[0],steps[1],review_origin.with_pointer('/final_decision'),
                            review_origin.with_pointer('/signature_event'),signature,tuple(fields),
                            disposition['original_final_decision'],scope['status'],scope['reason'],tuple(scope['limits']),
                            encoded(scope['binding']).decode('utf-8'),tuple(FileRef(**x) for x in scope['source_pins']))
                        value=resolve(binding['value_ref'],review_origin=review_origin,use_origin=use_origin)
                        permitted=tuple(_relative_selector(x,use_origin) for x in binding['permitted_use_refs'])
                        limits=tuple(resolve(x,review_origin=review_origin,use_origin=use_origin)
                                     for x in binding['applicability_limit_refs'])
                        unit=use['native_units'].get(label)
                        if domain=='RSL':
                            life=pointer(original(value),value.selector.json_pointer)['service_life']
                            unit=life['original_unit']
                        coverages.append(coverage)
                        views.append(DomainView(domain,label,binding['field_id'],scope['scope_item_id'],value,permitted,
                            limits,unit,encoded(projection).decode('utf-8'),()))
                entry=IndexEntry('use:'+digest({'identity':identity,'profile':profile_origin.as_source(),'use':use_origin.as_source()}),
                    identity,index['database_version'],profile['profile_id'],profile_origin,use_origin,
                    ValueOrigin.from_source(requested['physical_origin'],default_pointer=''),member['release_id'],
                    requested['expected_review_binding']['path_id'],use['canonical_slot_id'],None,use['main_component_id'],
                    navigation.lookup(use['canonical_slot_id']),tuple(coverages),tuple(views),())
                entries.append(entry)
    material_count=len({(x.identity,x.database_version) for x in entries})
    profile_count=len({(x.identity,x.database_version,x.profile_id,x.profile_origin) for x in entries})
    use_count=len({(x.identity,x.database_version,x.profile_id,x.use_origin,x.path_id) for x in entries})
    need((material_count,profile_count,use_count)==(batch['counts']['materials'],batch['counts']['profiles'],batch['counts']['uses']),
         'EXACT_SOURCE_MATERIAL_PROFILE_USE_COUNTS_REQUIRED')
    return CompactIndex(INDEX_VERSION,'material_mode',data_origin,batch_ref,request_ref,
        chosen[0]['interface_id'],chosen[0]['version'],chosen[0]['adoption_state'],None,
        material_count,profile_count,use_count,tuple(entries))
