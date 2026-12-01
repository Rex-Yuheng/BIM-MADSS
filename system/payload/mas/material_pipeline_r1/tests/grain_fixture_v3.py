"""Independent synthetic v3 scopes; no actual material/signature/Root fixture reuse."""
from dataclasses import asdict,fields,is_dataclass
import os
from pathlib import Path
import uuid
from ..contracts import encoded,FileRef
from ..contracts_v3 import (ProvenancePin,ValueOrigin,Selector,PROFILE,SCOPE)
from ..custody import native_path,NativeOrigin,fingerprint
from ..reader_v3 import AcceptedGrainSelection,create_material_grain_owner_fixture
from ..representation_v3 import NavigationSelection,inspect_col_source_batch


def walk(value):
    if isinstance(value,ValueOrigin):yield value
    elif is_dataclass(value):
        for f in fields(value):yield from walk(getattr(value,f.name))
    elif isinstance(value,(tuple,list)):
        for x in value:yield from walk(x)


def fixture_inputs():
    root=native_path(os.environ['PIPELINE_FIXTURE_PARENT'])/('mas_material_pipeline_fixture_'+uuid.uuid4().hex)
    root.mkdir(parents=True,exist_ok=False)
    documents={};native=[];catalogue=[];paths={}
    provenance=ProvenancePin('TEST_ONLY_NOT_AUTHENTICATED_ORIGIN.json',1,'a'*64)
    def create(namespace,name,value):
        raw=encoded(value);path=root/'producer'/namespace/name;path.parent.mkdir(parents=True,exist_ok=True)
        with path.open('xb') as out:out.write(raw)
        ref=FileRef.from_bytes(name,raw);documents[(namespace,ref)]=raw;paths[(namespace,name)]=path
        origin=ValueOrigin(namespace,Selector(ref,''),provenance)
        catalogue.append(origin.as_source());native.append(NativeOrigin(namespace,ref,path,fingerprint(path.stat())))
        return origin
    event=FileRef.from_bytes('TEST_ONLY_EVENT.json',encoded({'test_only':True,'no_human_signature':True}))
    signature={'signature_id':'TEST_ONLY_ONE_EVENT','signature_ref':asdict(event),'signer_id':'TEST_ONLY_NOT_A_HUMAN','signed_at':'TEST_ONLY_TIME'}
    labels=['ENV','ECO','Constraint','SOC','Lifetime'];field_ids={x:'TEST_ONLY_'+x+'; opaque.atomic_field_AND_claim' for x in labels}
    requests=[];members=[];compact=[]
    for material,profile_uses in enumerate(((2,),(1,1,1))):
        ns='TEST_ONLY_MATERIAL_'+str(material);identity={'authority_namespace_id':'TEST_ONLY_NS','permanent_object_id':ns,'option_version':'TEST_ONLY_VERSION'}
        physical=create(ns,'physical.json',{'profiles':[{'profile_id':'TEST_ONLY_PROFILE_'+str(p)} for p in range(len(profile_uses))]})
        source=create(ns,'values.json',{label:{'state':'TEST_ONLY_STATIC_NOT_SCIENTIFIC','original_literal':label} for label in labels if label!='Lifetime'})
        relations=[]
        for p,number in enumerate(profile_uses):
            for k in range(number):relations.append({'profile_id':'TEST_ONLY_PROFILE_'+str(p),'BBSR':{'service_life':{
                'kind':'lower_bound','original_unit':'TEST_ONLY_a','original_value_literal':'>= TEST_ONLY_VALUE'}}})
        uses=create(ns,'uses.json',{'relations':relations})
        binding={'mode_id':'material_mode','path_id':None,'object_identity':identity,'database_version':'TEST_ONLY_DB','reviewed_content_hash':'b'*64}
        scopes=[{'scope_item_id':ns+'.'+label,'fields_and_claims':[field_ids[label]],'status':'accepted','reason':'TEST_ONLY original scoped reason',
            'limits':['TEST_ONLY literal_limit; no scientific permission'],'binding':binding,'source_pins':[asdict(source.selector.file)]} for label in labels]
        review=create(ns,'review.json',{'scope_items':scopes,'verification_steps':[
            {'step_id':step,'scope_results':[{'scope_item_id':x['scope_item_id'],'outcome':'TEST_ONLY_passed'} for x in scopes]}
            for step in ('source_conversion','official_environment')],
            'final_decision':{'decision':'accepted','accepted_scope_item_ids':[x['scope_item_id'] for x in scopes]},'signature_event':signature})
        profiles=[];requested_profiles=[];ordinal=0
        for p,number in enumerate(profile_uses):
            profile_origin=physical.with_pointer('/profiles/'+str(p));prepared_uses=[];request_uses=[]
            for k in range(number):
                use=uses.with_pointer('/relations/'+str(ordinal));slot='TEST_ONLY_SLOT_'+str(ordinal%3)
                request_uses.append({'origin':use.as_source(),'main_component_id':None})
                views={}
                for i,label in enumerate(labels):
                    value=(uses.with_pointer(use.selector.json_pointer+'/BBSR') if label=='Lifetime' else source.with_pointer('/'+label))
                    relative=lambda o:{'file':asdict(o.selector.file),'json_pointer':o.selector.json_pointer}
                    disposition={'field_id':field_ids[label],'scope_item_id':scopes[i]['scope_item_id'],
                        'scope_item_ref':relative(review.with_pointer('/scope_items/'+str(i))),
                        'original_step_ids':['source_conversion','official_environment'],
                        'original_step_result_refs':[relative(review.with_pointer('/verification_steps/'+str(j)+'/scope_results/'+str(i))) for j in range(2)],
                        'original_scope_status':'accepted','original_final_decision':'accepted','reason':scopes[i]['reason'],
                        'limits':scopes[i]['limits'],'original_signature_event':signature}
                    views[label]={'state':'accepted','source_only':True,'field_bindings':[{'review_disposition':disposition,
                        'original_field_binding':{'field_id':field_ids[label],'value_ref':relative(value),
                            'permitted_use_refs':[relative(use)],'applicability_limit_refs':[]}}]}
                prepared_uses.append({'origin':use.as_source(),'canonical_slot_id':slot,'main_component_id':None,
                    'native_units':{'ENV':'TEST_ONLY_m3','ECO':'TEST_ONLY_m2'},'views':views})
                compact.append({'object_identity':identity,'profile_id':'TEST_ONLY_PROFILE_'+str(p),'use_origin':use.as_source(),
                    'database_version':'TEST_ONLY_DB'})
                ordinal+=1
            profiles.append({'profile_id':'TEST_ONLY_PROFILE_'+str(p),'original_profile_origin':profile_origin.as_source(),'uses':prepared_uses})
            requested_profiles.append({'profile_id':'TEST_ONLY_PROFILE_'+str(p),'uses':request_uses})
        requests.append({'object_identity':identity,'review_origin':review.as_source(),'physical_origin':physical.as_source(),
            'expected_review_binding':binding,'profile_selections':requested_profiles})
        members.append({'object_identity':identity,'original_review_origin':review.as_source(),'release_id':'TEST_ONLY_RELEASE_'+str(material),'profiles':profiles})
    selected={'interface_id':'TEST_ONLY_SOURCE_INTERFACE','version':'TEST_ONLY_VERSION','adoption_state':'not_adopted','selection_scope':'TEST_ONLY'}
    request={'test_only':True,'mode_id':'material_mode','selected_interface':{k:selected[k] for k in ('interface_id','version')},'interface_versions':[selected],'members':requests}
    batch={'test_only':True,'mode_id':'material_mode','selected_interface':selected,'members':members,'compact_index':compact,
        'counts':{'materials':2,'profiles':4,'uses':5},'new_signature_or_issued_release_created':False,
        'owner_authentication_or_qualification_performed':False,'scientific_or_runtime_admission_created':False}
    catalogue_document={'ordered_material_slots':[{'slot_id':'TEST_ONLY_SLOT_'+str(i),'main_component_id':'TEST_ONLY_COMPONENT_'+str(i)} for i in range(3)]}
    cat_raw=encoded(catalogue_document);cat_ref=ProvenancePin('TEST_ONLY_catalogue.json',len(cat_raw),FileRef.from_bytes('test',cat_raw).sha256)
    navigation_document={'canonical_navigation':{'catalogue_ref':asdict(cat_ref),'source_state_id':'TEST_ONLY_STATE',
        'rows':[{'slot_id':x['slot_id'],'component_type':x['main_component_id'],'catalogue_pointer':'/ordered_material_slots/'+str(i)+'/main_component_id'} for i,x in enumerate(catalogue_document['ordered_material_slots'])]}}
    nav_raw=encoded(navigation_document);nav_ref=ProvenancePin('TEST_ONLY_NAVIGATION.json',len(nav_raw),FileRef.from_bytes('test',nav_raw).sha256)
    navigation=NavigationSelection.from_bytes(nav_raw,nav_ref,cat_raw)
    request_raw=encoded(request);batch_raw=encoded(batch)
    request_ref=ProvenancePin('TEST_ONLY_REQUEST.json',len(request_raw),FileRef.from_bytes('test',request_raw).sha256)
    batch_ref=ProvenancePin('TEST_ONLY_BATCH.json',len(batch_raw),FileRef.from_bytes('test',batch_raw).sha256)
    index=inspect_col_source_batch(request_raw=request_raw,request_ref=request_ref,batch_raw=batch_raw,batch_ref=batch_ref,
        origin_catalogue=catalogue,original_documents=documents,navigation=navigation,data_origin='synthetic_fixture')
    return {'root':root,'index':index,'native':native,'paths':paths,'documents':documents,'request':request,'batch':batch,
        'catalogue':catalogue,'navigation':navigation,'request_ref':request_ref,'batch_ref':batch_ref}


def open_reader(f,broker,index=None,*,real_data_as_fixture=False):
    index=f['index'] if index is None else index
    allowed=tuple(dict.fromkeys(walk(index)))
    token=uuid.uuid4().hex;folder=f['root']/'owner_metadata';folder.mkdir(exist_ok=True)
    def write(name,value):
        raw=encoded(value);p=folder/name
        with p.open('xb') as out:out.write(raw)
        ref=FileRef.from_bytes(name,raw)
        return ref,NativeOrigin('metadata',ref,p,fingerprint(p.stat()))
    index_ref,index_native=write('index_'+token+'.json',index.record())
    binding_ref,binding_native=write('binding_'+token+'.json',{'schema_version':'mas-original-grain-reader-binding/3.0',
        'profile':PROFILE,'scope_id':SCOPE,'index_ref':asdict(index_ref),'permitted_entry_ids':[x.entry_id for x in index.entries],
        'allowed_value_origins':[asdict(x) for x in allowed],'fixture_only':True})
    selection=AcceptedGrainSelection(PROFILE,SCOPE,binding_ref,index_ref,Path(os.environ['PIPELINE_CANONICAL_REPOSITORY_ROOT']),
        fingerprint(f['root'].stat())[:3],None,(),None,None,None,tuple((*f['native'],index_native,binding_native)),allowed,
        tuple(x.entry_id for x in index.entries),True)
    return create_material_grain_owner_fixture(f['root'],selection=selection,broker=broker,
        canonical_repository_root=Path(os.environ['PIPELINE_CANONICAL_REPOSITORY_ROOT']))
