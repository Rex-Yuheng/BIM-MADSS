import {validScaffoldEvents,mountScaffoldEvents} from './scaffold-events.mjs';
import {COMPONENT_LABELS,SINGULAR_LABELS,quantityDisplay} from './assessment-view.mjs';
const CONTEXT_ENDPOINT='/api/project-data/context';
const GROSS_FACADE_METHOD='gross_native_facade_work_envelope/1.0';
const LEVEL_FACADE_METHOD='native_level_constrained_facade_work_envelope/1.0';
const FACADE_ESTIMATES=new Map([
 [GROSS_FACADE_METHOD,{
  label:'Gross scaffold work envelope · Early estimate',
  help:'Uses each exterior face’s full horizontal × vertical spans and includes openings and edge recesses.'
 }],
 [LEVEL_FACADE_METHOD,{
  label:'Level-constrained scaffold envelope · Early estimate',
  help:'Uses the full facade width and the height between Revit wall base and top levels, including their offsets. Includes openings and edge recesses. Scaffold ground elevation is outside this estimate.'
 }]
]);

const weekKeys=['scaffold_installation_weeks','scaffold_replacement_weeks'];
const contextKeys=[...weekKeys,'selected_scaffold_kit_ref','lifecycle_event_scope','reference_recipe_estimate','source_preparation_choices','scaffold_replacement_events'];
export function savedScaffoldKit(record){
 const contextRef=record?.context?.selected_scaffold_kit_ref??null;
 if(!Object.hasOwn(record??{},'project_service_releases'))return contextRef;
 const selectedRelease=record.project_service_releases?.scaffolding;
 return selectedRelease&&JSON.stringify(sorted(selectedRelease))===JSON.stringify(sorted(record.scaffold_kit_release_ref??null))?contextRef:null;
}
export function validLifecycleEventScope(value){
 if(value===null)return true;
 const keys=['schema_version','accepted_model_ref','component_bindings','terminal_extent','exterior_replacement_extent','WDVS_billing_area','joint_billing_volume','render_substrate_assumption'],ref=value?.accepted_model_ref,scope=ref?.scope,rows=value?.component_bindings;
 const selections=value?.correlated_service_scopes;
 if(object(value)&&Object.hasOwn(value,'correlated_service_scopes')){
  keys.push('correlated_service_scopes');
  if(!Array.isArray(selections)||!selections.length||selections.some(row=>!object(row)||Object.keys(row).sort().join(',')!=='correspondence_sha256,event_kind,instance_id,native_quantity_sha256,physical_scope,service_use_ref,slot_id,target'||!['replacement','terminal'].includes(row.event_kind)||!row.instance_id||!row.slot_id||row.physical_scope?.joint_included_work_same_scope!==true))return false;
 }
 const uploaded=value?.uploaded_removal_choices;
 if(object(value)&&Object.hasOwn(value,'uploaded_removal_choices')){
  keys.push('uploaded_removal_choices');
  if(!Array.isArray(uploaded)||!uploaded.length||uploaded.length>4096||uploaded.some(row=>!validUploadedChoice(row,value.schema_version)))return false;
 }
 return object(value)&&Object.keys(value).length===keys.length&&keys.every(key=>Object.hasOwn(value,key))&&['mas-project-lifecycle-event-scope/1.0',reviewedScopeVersion].includes(value.schema_version)&&object(ref)&&Object.keys(ref).sort().join(',')==='input_sha256,preparation_id,scope'&&/^[a-f0-9]{64}$/.test(ref.input_sha256)&&ref.preparation_id==='accepted-model-snapshot:'+ref.input_sha256&&object(scope)&&['project_id','assessment_session_id','native_document_unique_id','snapshot_id'].every(k=>typeof scope[k]==='string'&&scope[k])&&Array.isArray(rows)&&(rows.length>0||(selections?.length>0||uploaded?.length>0)&&keys.slice(3,8).every(k=>value[k]===null))&&rows.every((row,i)=>object(row)&&Object.keys(row).sort().join(',')==='instance_id,version_id'&&['instance_id','version_id'].every(k=>typeof row[k]==='string'&&row[k])&&(i===0||rows[i-1].instance_id<row.instance_id))&&[null,'whole_component_full_render_last_in_place','external_insulation_and_render_last_in_place'].includes(value.terminal_extent)&&[null,'full_continuous_exterior_render_retain_insulation'].includes(value.exterior_replacement_extent)&&[null,'native_exterior_surface_project_estimate'].includes(value.WDVS_billing_area)&&[null,'sum_covered_core_interior_native_volumes_project_estimate'].includes(value.joint_billing_volume)&&[null,'retain_sound_compatible_reinforcement_direct_finish_no_prep'].includes(value.render_substrate_assumption)&&(value.render_substrate_assumption===null||value.exterior_replacement_extent==='full_continuous_exterior_render_retain_insulation');
}
const object=value=>value!==null&&typeof value==='object'&&!Array.isArray(value);
const reviewedScopeVersion='mas-project-lifecycle-event-scope/1.1';
const nonempty=value=>typeof value==='string'&&Boolean(value.trim());
function validProjectFacts(value,slots){
 const code=value=>typeof value==='string'&&/^[a-z][a-z0-9_]*$/.test(value);
 const fact=item=>{
  if(!object(item)||Object.keys(item).sort().join(',')!=='unit,value'||![null,'m','mm','m2','m3','kg','kg/m3'].includes(item.unit))return false;
  const values=Array.isArray(item.value)?item.value:[item.value];
  return values.length>0&&values.length<=128&&values.every(v=>item.unit===null?
   typeof v==='boolean'||code(v)||['NonBearing','Bearing','Shear','Combined'].includes(v):
   typeof v==='string'&&/^[+-]?(?:\p{Decimal_Number}+(?:\.\p{Decimal_Number}*)?|\.\p{Decimal_Number}+)(?:[eE][+-]?\p{Decimal_Number}+)?$/u.test(v.trim().replaceAll('_','')));
 };
 return object(value)&&Object.keys(value).sort().join(',')==='members,schema_version'&&
  value.schema_version==='mas-scoped-project-facts/1.0'&&object(value.members)&&
  Object.entries(value.members).every(([slot,facts])=>slots.includes(slot)&&object(facts)&&
   Object.keys(facts).length<=128&&Object.entries(facts).every(([key,item])=>code(key)&&fact(item)));
}
function validReview(review,slots,conditions){
 if(!object(review)||Object.keys(review).some(k=>!['findings','materials','observation','reviewer','project_facts','application_scope'].includes(k))||
    !nonempty(review.reviewer)||!nonempty(review.observation)||!Array.isArray(slots)||
    !object(review.materials)||!object(conditions)||!object(review.findings))return false;
 if(Object.hasOwn(review,'application_scope')&&(review.application_scope!=='matching_native_glazing_installation'||
  slots.length!==1||slots[0]!=='window_glazing'||Object.keys(review.project_facts?.members?.window_glazing??{}).join()!=='actual_glazing_system'))return false;
 if(Object.hasOwn(review,'project_facts')&&!validProjectFacts(review.project_facts,slots))return false;
 const materials=Object.entries(review.materials),findings=Object.entries(review.findings);
 return materials.length===slots.length&&materials.every(([slot,material])=>slots.includes(slot)&&object(material)&&
   Object.keys(material).sort().join(',')==='permanent_id,record_version'&&Object.values(material).every(nonempty))&&
   (findings.length>0||Object.hasOwn(review,'project_facts'))&&findings.every(([key,item])=>nonempty(key)&&!Object.hasOwn(conditions,key)&&object(item)&&
     Object.keys(item).sort().join(',')==='unit,value'&&typeof item.value==='boolean'&&item.unit===null);
}
function validUploadedChoice(row,version){
 if(!object(row))return false;
 const fields=['conditions','event_kind','event_year','instance_id','scope_binding','service_use_ref','slot_ids','use_identity'];
 if(Object.hasOwn(row,'project_facts')){
  if(!Array.isArray(row.slot_ids)||!validProjectFacts(row.project_facts,row.slot_ids))return false;
  fields.push('project_facts');
 }
 if(Object.hasOwn(row,'project_review')){
   if(version!==reviewedScopeVersion||!validReview(row.project_review,row.slot_ids,row.conditions))return false;
   fields.push('project_review');
 }
 if(Object.keys(row).length!==fields.length||!fields.every(key=>Object.hasOwn(row,key)))return false;
 const use=row.service_use_ref, identity=row.use_identity, scope=row.scope_binding;
 return typeof row.instance_id==='string'&&Boolean(row.instance_id)&&Array.isArray(row.slot_ids)&&row.slot_ids.length>0
  &&row.slot_ids.every((slot,index)=>typeof slot==='string'&&slot&&(index===0||row.slot_ids[index-1]<slot))
  &&Number.isInteger(row.event_year)&&(row.event_kind==='terminal'&&row.event_year===50||row.event_kind==='replacement'&&row.event_year>0&&row.event_year<50)
  &&object(use)&&['permanent_id','record_version','sha256'].every(key=>typeof use[key]==='string'&&use[key])&&/^[a-f0-9]{64}$/.test(use.sha256)
  &&object(identity)&&typeof identity.use_id==='string'&&identity.use_id&&typeof identity.use_version==='string'&&identity.use_version
  &&object(scope)&&scope.component_instance_id===row.instance_id&&object(scope.outgoing_batch_ids)&&object(scope.native_billing_quantity)
  &&object(row.conditions)&&Object.entries(row.conditions).every(([key,item])=>key&&object(item)&&Object.keys(item).sort().join(',')==='unit,value'
    &&(typeof item.value==='boolean'||typeof item.value==='string'&&item.value)&&(item.unit===null||typeof item.unit==='string'&&item.unit));
}
const kitKeys=['producer_domain','source_schema_version','permanent_id','record_version','sha256'];
const kitRef=value=>value===null||object(value)&&Object.keys(value).length===kitKeys.length&&kitKeys.every(key=>typeof value[key]==='string'&&Boolean(value[key]))&&/^[a-f0-9]{64}$/.test(value.sha256);
export function validProjectRecord(value){
 return value?.schema_version==='mas-project-context/9.0'&&typeof value.project_id==='string'&&Boolean(value.project_id)&&
  typeof value.assessment_session_id==='string'&&Boolean(value.assessment_session_id)&&
  (value.context===null||object(value.context)&&Object.keys(value.context).length===contextKeys.length&&
   Object.keys(value.context).every(key=>contextKeys.includes(key))&&weekKeys.every(key=>Number.isSafeInteger(value.context[key])&&value.context[key]>=0)&&kitRef(value.context.selected_scaffold_kit_ref)&&validLifecycleEventScope(value.context.lifecycle_event_scope)&&typeof value.context.reference_recipe_estimate==='boolean'&&Array.isArray(value.context.source_preparation_choices)&&(value.context.scaffold_replacement_events===null||validScaffoldEvents(value.context.scaffold_replacement_events)));
}
export function projectCommand(values,record,requestId){
 if(!validProjectRecord(record))throw Error('Read project assumptions from the original service before saving.');
 if(typeof requestId!=='string'||!/^[-a-zA-Z0-9_]{1,96}$/.test(requestId))throw Error('The original save request needs a unique operation identity.');
 if(!object(values)||Object.keys(values).length!==contextKeys.length||Object.keys(values).some(key=>!contextKeys.includes(key))||!kitRef(values.selected_scaffold_kit_ref)||!validLifecycleEventScope(values.lifecycle_event_scope)||typeof values.reference_recipe_estimate!=='boolean'||!Array.isArray(values.source_preparation_choices))throw Error('Read the current project settings and choose a published scaffolding kit.');
 if(!validScaffoldEvents(values.scaffold_replacement_events))throw Error('Check replacement events: years 1–49, whole weeks, a work description and selected facades. Active events cannot charge the same facade twice in one year.');
 const context={};
 for(const key of weekKeys){const text=String(values[key]??'');if(!/^\d+$/.test(text)||!Number.isSafeInteger(Number(text)))throw Error('Enter non-negative whole weeks for installation and replacement.');context[key]=Number(text);}
 context.selected_scaffold_kit_ref=values.selected_scaffold_kit_ref===null?null:structuredClone(values.selected_scaffold_kit_ref);
 context.lifecycle_event_scope=values.lifecycle_event_scope===null?null:structuredClone(values.lifecycle_event_scope);
 context.reference_recipe_estimate=values.reference_recipe_estimate;
 context.source_preparation_choices=structuredClone(values.source_preparation_choices);
 context.scaffold_replacement_events=structuredClone(values.scaffold_replacement_events);
 return {schema_version:'mas-project-context-save/9.0',request_id:requestId,expected_revision_id:record.revision_id??null,context};
}
export function projectSaveMatches(value,pending){
 return validProjectRecord(value)&&value.project_id===pending.project_id&&value.assessment_session_id===pending.assessment_session_id&&
  value.original_store_persisted===true&&value.last_request_id===pending.command.request_id&&
  value.last_command_sha256===pending.command_sha256&&
  typeof value.revision_id==='string'&&Boolean(value.revision_id)&&
  weekKeys.every(key=>value.context?.[key]===pending.command.context[key])&&
  (!['mas-project-context-save/5.0','mas-project-context-save/6.0','mas-project-context-save/7.0','mas-project-context-save/8.0','mas-project-context-save/9.0'].includes(pending.command.schema_version)||JSON.stringify(sorted(value.context?.selected_scaffold_kit_ref))===JSON.stringify(sorted(pending.command.context.selected_scaffold_kit_ref)))&&
   (!['mas-project-context-save/6.0','mas-project-context-save/7.0','mas-project-context-save/8.0','mas-project-context-save/9.0'].includes(pending.command.schema_version)||JSON.stringify(sorted(value.context?.lifecycle_event_scope))===JSON.stringify(sorted(pending.command.context.lifecycle_event_scope)))&&
   (!['mas-project-context-save/7.0','mas-project-context-save/8.0','mas-project-context-save/9.0'].includes(pending.command.schema_version)||value.context.reference_recipe_estimate===pending.command.context.reference_recipe_estimate)&&
   (!['mas-project-context-save/8.0','mas-project-context-save/9.0'].includes(pending.command.schema_version)||JSON.stringify(sorted(value.context.source_preparation_choices))===JSON.stringify(sorted(pending.command.context.source_preparation_choices)))&&
   (pending.command.schema_version!=='mas-project-context-save/9.0'||sameValue(value.context.scaffold_replacement_events,pending.command.context.scaffold_replacement_events));
}
const sorted=value=>Array.isArray(value)?value.map(sorted):object(value)?Object.fromEntries(Object.keys(value).sort().map(key=>[key,sorted(value[key])])):value;
const sameValue=(left,right)=>JSON.stringify(sorted(left))===JSON.stringify(sorted(right));

export function wallScopeCoverage(saved,options){
 const current=options?.component_bindings??[],bound=saved?.component_bindings??[];
 const unbound=current.filter(row=>!bound.some(old=>sameValue(old,row)));
 return {bound:bound.length,accepted:current.length,unbound:unbound.map(row=>options.component_labels?.[row.instance_id]??row.instance_id),
  canRebind:bound.length>0&&current.length>0&&(!sameValue(saved.accepted_model_ref,options.accepted_model_ref)||!sameValue(bound,current))};
}

export function lifecycleScopeDraft({saved,options,choices,correlated,rebind=false}){
 const wall=Object.values(choices).some(value=>value!==null);
 const uploaded=saved?.uploaded_removal_choices??[];
 if(!wall&&!correlated.length&&!uploaded.length)return null;
 const unchanged=saved&&Object.keys(choices).every(key=>choices[key]===saved[key]);
 if(unchanged&&!rebind&&sameValue(correlated,saved.correlated_service_scopes??[]))return structuredClone(saved);
 const anchor=wall&&unchanged&&!rebind?saved:options;
 if(!anchor?.accepted_model_ref||wall&&!anchor.component_bindings?.length)throw Error('Read the accepted model scope before saving event extent.');
 if(uploaded.length&&!sameValue(anchor.accepted_model_ref,saved.accepted_model_ref))throw Error('Saved removal choices require the model snapshot they were recorded for.');
 return {schema_version:saved?.schema_version??'mas-project-lifecycle-event-scope/1.0',accepted_model_ref:structuredClone(anchor.accepted_model_ref),
  component_bindings:wall?structuredClone(anchor.component_bindings):[],...choices,
  ...(correlated.length?{correlated_service_scopes:structuredClone(correlated)}:{}),
  ...(uploaded.length?{uploaded_removal_choices:structuredClone(uploaded)}:{})};
}

export async function projectCommandSha256(command){
 return [...new Uint8Array(await crypto.subtle.digest('SHA-256',new TextEncoder().encode(JSON.stringify(sorted(command)))))].map(byte=>byte.toString(16).padStart(2,'0')).join('');
}
export function projectSaveOutcome(value,pending){
 const row=value?.last_save_outcome;
 return validProjectRecord(value)&&value.project_id===pending.project_id&&value.assessment_session_id===pending.assessment_session_id&&
  object(row)&&row.schema_version==='mas-project-context-save-outcome/1.0'&&
  row.project_id===pending.project_id&&row.assessment_session_id===pending.assessment_session_id&&
  row.request_id===pending.command.request_id&&row.command_sha256===pending.command_sha256&&
  typeof row.transport_instance_id==='string'&&Boolean(row.transport_instance_id)&&
  (row.status==='saved'&&row.original_store_persisted===true&&typeof row.revision_id==='string'&&Boolean(row.revision_id)||
   row.status==='not_saved'&&row.original_store_persisted===false)?row:null;
}
const reasonText=code=>({ORIGINAL_CONTEXT_SAVE_STILL_REQUIRES_RETIRED_REGIONAL_AND_MODE_BINDING:'Project save is unavailable until the original service accepts the unified context contract.',ORIGINAL_FILE_UPLOAD_STILL_SCHEDULES_UNQUALIFIED_CYCLE:'Document upload is unavailable until the original accepted route preserves the unified execution boundary.'})[code]??'The original service has not supplied this capability.';
export function mountProjectData(document,{onRefresh,onRecord=()=>{},onStateChange=()=>{},workspaceReady=()=>true,facadePublicationLag=()=>null,facadeObject=()=>null,onShowFacade=()=>{}}){
 const $=id=>document.getElementById(id),form=$('project-context-form');
 const state={saveMessage:null,data:null,record:null,dirty:false,busy:false,pending:null,readUnavailable:false};
 const scaffoldEvents=mountScaffoldEvents(document,$('scaffold-replacement-events'),()=>{state.dirty=true;state.saveMessage=null;$('project-save-status').textContent='Unsaved project assumptions.';controls();},{facadeObject,onShowFacade});
 const storageKey=record=>'mas.unified-project-context.pending.v3:'+JSON.stringify([record.project_id,record.assessment_session_id]);
 const remember=()=>{if(state.record&&state.pending)sessionStorage.setItem(storageKey(state.record),JSON.stringify(state.pending));};
 const forget=()=>{if(state.record)sessionStorage.removeItem(storageKey(state.record));};
 const controls=()=>{const ready=workspaceReady()&&validProjectRecord(state.record)&&!state.readUnavailable;
  $('installation-weeks').disabled=state.busy||Boolean(state.pending);$('replacement-weeks').disabled=state.busy||Boolean(state.pending);
  for(const id of ['terminal-removal-extent','exterior-full-replacement','WDVS-project-area','covered-volume-project-estimate','render-substrate-assumption'])$(id).disabled=state.busy||Boolean(state.pending)||!state.record?.lifecycle_event_scope_options?.component_count;
  $('lifecycle-rebind').disabled=state.busy||Boolean(state.pending)||!ready||$('lifecycle-rebind-option').hidden;
  $('render-substrate-assumption').disabled=$('render-substrate-assumption').disabled||!$('exterior-full-replacement').checked;
  $('scaffold-kit').disabled=state.busy||Boolean(state.pending)||!ready||!(state.record?.building_scaffold_options?.kits?.length);
  $('save-project-context').disabled=state.busy||Boolean(state.pending)||!ready;
  $('reference-recipe-estimate').disabled=state.busy||Boolean(state.pending)||!ready;
  $('recover-project-context').hidden=!state.pending;$('recover-project-context').disabled=state.busy||!ready;
  $('read-project-context').disabled=state.busy||!workspaceReady();
  for(const checkbox of $('source-preparation-choices').querySelectorAll('input'))checkbox.disabled=state.busy||Boolean(state.pending)||!ready;
  for(const checkbox of $('correlated-removal-choices').querySelectorAll('input'))checkbox.disabled=state.busy||Boolean(state.pending)||!ready;
  scaffoldEvents.update(null,state.record?.building_scaffold_options?.facades,{locked:state.busy||Boolean(state.pending)||!ready});
  form.setAttribute('aria-busy',String(state.busy));
  onStateChange();
 };
 const jsonRequest=async(endpoint,{method='GET',body,multipart=false,signal}={})=>{const response=await fetch(endpoint,{method,headers:multipart?{Accept:'application/json'}:{Accept:'application/json',...(body!==undefined?{'Content-Type':'application/json'}:{})},body:body===undefined?undefined:multipart?body:JSON.stringify(body),credentials:'same-origin',redirect:'error',cache:'no-store',signal});if(!response.headers.get('content-type')?.includes('application/json'))throw Error('The original service returned an unsupported response.');const result=await response.json();if(!response.ok)throw Error(result.message??result.detail??`The original service returned HTTP ${response.status}.`);return result;};
 function eventChoices(){const replacement=$('exterior-full-replacement').checked;return {terminal_extent:$('terminal-removal-extent').value||null,exterior_replacement_extent:replacement?'full_continuous_exterior_render_retain_insulation':null,WDVS_billing_area:$('WDVS-project-area').checked?'native_exterior_surface_project_estimate':null,joint_billing_volume:$('covered-volume-project-estimate').checked?'sum_covered_core_interior_native_volumes_project_estimate':null,render_substrate_assumption:replacement&&$('render-substrate-assumption').checked?'retain_sound_compatible_reinforcement_direct_finish_no_prep':null};}
 function scopeSummary(){const selected=[['exterior-full-replacement','full-surface render replacement'],['WDVS-project-area','WDVS native surface estimate'],['render-substrate-assumption','retained reinforcement layer'],['covered-volume-project-estimate','covered core/interior volume estimate']].filter(([id])=>$(id).checked).map(([,label])=>label);const terminal=$('terminal-removal-extent');if(terminal.value)selected.unshift(terminal.selectedOptions[0].textContent);$('lifecycle-assumptions-summary').textContent=selected.length?'Selected service scope: '+selected.join('; ')+'.':'No lifecycle service assumptions selected.';
  const options=state.record?.lifecycle_event_scope_options,saved=state.record?.context?.lifecycle_event_scope,choices=eventChoices();
  const coverage=wallScopeCoverage(saved,options),unchanged=saved&&Object.keys(choices).every(key=>choices[key]===saved[key]);
  const rebindOption=$('lifecycle-rebind-option'),rebind=$('lifecycle-rebind');
  rebindOption.hidden=!(unchanged&&coverage.canRebind);
  if(rebindOption.hidden)rebind.checked=false;
  const label=$('lifecycle-scope-label');
  if(!coverage.accepted)label.textContent='Sync a model before declaring event extent.';
  else if(coverage.canRebind){
   label.textContent=`Saved wall bindings: ${coverage.bound} · Current accepted walls: ${coverage.accepted}.`;
   if(coverage.unbound.length)label.textContent+=` Without an exact saved binding: ${coverage.unbound.join(', ')}.`;
   if(rebind.checked)label.textContent+=' Saving will apply these wall assumptions to the current scope.';
  }else label.textContent=`${options.label} · ${coverage.accepted} accepted external wall instances · ${coverage.bound} saved wall bindings`;
 }
 function sourceChoices(){return [...$('source-preparation-choices').querySelectorAll('input')].filter(x=>x.checked).map(x=>structuredClone(x.sourceChoice));}
 const removalKey=choice=>JSON.stringify(sorted(choice));
 function removalChoices(){return [...$('correlated-removal-choices').querySelectorAll('input')].filter(x=>x.checked).map(x=>structuredClone(x.removalChoice));}
 function renderRemovalChoices(record,draft){
  const root=$('correlated-removal-choices'), options=record?.lifecycle_event_scope_options?.correlated_service_options??[];
  const selected=draft?.lifecycle_event_scope?.correlated_service_scopes??(state.dirty?removalChoices():record?.context?.lifecycle_event_scope?.correlated_service_scopes??[]);
  const byKey=new Map(options.map(row=>[removalKey(row.choice),row]));
  for(const choice of selected)if(!byKey.has(removalKey(choice)))byKey.set(removalKey(choice),{choice,object_label:'Previously saved scope',stale:true});
  root.replaceChildren();root.hidden=false;root.classList.add('lcc-object-options');
  const heading=document.createElement('h4');heading.textContent='Removal service conditions';root.append(heading);
  if(!byKey.size){const note=document.createElement('p');note.className='muted';note.textContent=record?.project_service_releases?.removal_disposal?'No matching service conditions are available for this snapshot.':'Choose a Removal & Disposal package in Reference packages.';root.append(note);return;}
  for(const [key,row] of byKey){
   const {choice}=row,p=choice.physical_scope,label=document.createElement('label'),box=document.createElement('input'),span=document.createElement('span');
   box.type='checkbox';box.removalChoice=structuredClone(choice);box.checked=selected.some(value=>removalKey(value)===key);
   const covering=p.kind==='outgoing_linoleum'?'linoleum':p.kind==='outgoing_floor_covering'?`${p.material_class} (${p.form.replaceAll('_',' ')})`:null;
   const facts=p.kind==='fixed_igu'?`confirm fixed ${p.build_up_mm.map(quantityDisplay).join(' + ')} mm ${p.cavity_gas} glazing only, including holders, fasteners and disposal`:`confirm outgoing ${quantityDisplay(p.thickness_mm)} mm ${covering} only, including skirting, adhesive residues, disposal and stated cleaning in the same workset`;
   const timing=choice.event_kind==='terminal'?'last in place at year 50':'outgoing at scheduled replacement';
   span.textContent=row.stale?`${row.object_label} · ${choice.target.record_ref.permanent_id} · ${timing} · current applicability unconfirmed`:`${row.object_label} · ${choice.target.record_ref.permanent_id} · ${timing} · ${quantityDisplay(p.area_m2)} m² · ${row.source_position}: ${facts}.`;
   label.append(box,span);root.append(label);
  }
 }
 function renderSourceChoices(record,draft){
  const root=$('source-preparation-choices'),selected=draft?.source_preparation_choices??(state.dirty?sourceChoices():record?.context?.source_preparation_choices??[]);
  const rows=record?.source_preparation_options?.options??[],byId=new Map(rows.map(row=>[row.choice.choice_id,row]));
  // One choice per document, component, slot and kind (the owner refuses duplicates). After a new model read the
  // current options replace earlier saved choices with the same key; a saved choice that was adopted carries its
  // adoption over to the current option with the same key (2026-11-28: re-read after a layer change).
  const keyOf=c=>JSON.stringify([c?.target?.scope?.native_document_unique_id,c?.target?.scope?.component_instance_id,c?.target?.canonical_slot_id,c?.kind]);
  const currentKeys=new Set(rows.map(row=>keyOf(row.choice))),adoptedKeys=new Set(selected.map(keyOf)),seenKeys=new Set();
  for(const choice of selected){const k=keyOf(choice);if(!byId.has(choice.choice_id)&&!currentKeys.has(k)&&!seenKeys.has(k)){seenKeys.add(k);byId.set(choice.choice_id,{choice,label:'Previously saved choice · current applicability must be checked',material_id:choice.target.imported_record_ref.permanent_id,object_label:choice.target.scope.component_instance_id});}}
  root.replaceChildren();
  for(const row of byId.values()){
   const label=document.createElement('label'),input=document.createElement('input'),text=document.createElement('span');input.type='checkbox';input.sourceChoice=structuredClone(row.choice);
   input.checked=selected.some(c=>JSON.stringify(sorted(c))===JSON.stringify(sorted(row.choice)))||(currentKeys.has(keyOf(row.choice))&&adoptedKeys.has(keyOf(row.choice))&&!selected.some(c=>c.choice_id===row.choice.choice_id));
   text.textContent=`${row.material_id} · ${row.object_label} — ${row.label}`;label.append(input,text);root.append(label);
   if(row.disclosure){const note=document.createElement('p');note.className='muted';note.textContent=row.disclosure;root.append(note);}
   if(row.conditions){const detail=document.createElement('details'),summary=document.createElement('summary'),body=document.createElement('pre');summary.textContent='Application conditions';body.textContent=typeof row.conditions==='string'?row.conditions:JSON.stringify(row.conditions,null,2);detail.append(summary,body);root.append(detail);}
  }
  const gaps=record?.source_preparation_options?.gaps??[];
  $('source-preparation-status').textContent=byId.size?`${byId.size} source-specific choices. Only checked choices are adopted.`:'No source-specific choices are available for this model and library.';
  if(gaps.length)$('source-preparation-status').textContent+=` ${gaps.length} inputs need attention; see evidence.`;
 }
  function renderFacadeQuantity(){
   const record=state.record,scaffolding=record?.building_scaffold_options,quantity=scaffolding?.building_quantity;
   const lag=facadePublicationLag(quantity);
   const estimate=FACADE_ESTIMATES.get(quantity?.facade_measurement_method);
   const quantityLabel=estimate?estimate.label+' ·':'Facade area';
   $('scaffold-quantity-basis').textContent=lag==='pending'?'Waiting for the current facade quantity publication.':
    (lag==='saved'||lag==='sync')?`Saved facade area · ${quantityDisplay(quantity.display_value)} ${quantity.display_unit??''}. Preview the model scope and save a new snapshot to include scaffolding.`:
    !lag&&quantity?.status==='available'&&typeof quantity.display_value==='string'?`${quantityLabel} ${quantityDisplay(quantity.display_value)} ${quantity.display_unit??''}`:'Preview and sync the facade walls to supply the area.';
   const visibleScaffolding=lag==='saved'?{...scaffolding,building_quantity:{...quantity,status:'saved_facade_only'}}:
    lag?{...scaffolding,building_quantity:{status:lag==='pending'?'publication_pending':'stale',ref:null}}:scaffolding;
   $('lifecycle-scope-evidence').textContent=JSON.stringify({revision_id:record?.revision_id,original_store_persisted:record?.original_store_persisted,lifecycle_event_scope:record?.context?.lifecycle_event_scope??null,current_scope_options:record?.lifecycle_event_scope_options??null,source_preparation_options:record?.source_preparation_options??null,building_scaffold_options:visibleScaffolding??null},null,2);
  }
  function renderRecord(){const record=state.record;
  const draft=state.pending?.command.context;
  renderSourceChoices(record,draft);
  renderRemovalChoices(record,draft);
  scaffoldEvents.update(draft?.scaffold_replacement_events??record?.context?.scaffold_replacement_events,record?.building_scaffold_options?.facades,{reset:Boolean(draft)||!state.dirty,initial:record?.context?.scaffold_replacement_events==null,locked:state.busy||Boolean(state.pending)});
  if(draft||!state.dirty)$('reference-recipe-estimate').checked=draft?.reference_recipe_estimate??record?.context?.reference_recipe_estimate??false;
  if(draft||!state.dirty){$('installation-weeks').value=draft?.scaffold_installation_weeks??record?.context?.scaffold_installation_weeks??4;$('replacement-weeks').value=draft?.scaffold_replacement_weeks??record?.context?.scaffold_replacement_weeks??2;}
  const options=record?.lifecycle_event_scope_options,savedExtent=draft?draft.lifecycle_event_scope:record?.context?.lifecycle_event_scope;
  const scopeKey=JSON.stringify(sorted([options?.accepted_model_ref??null,options?.component_bindings??[]])),scopeChanged=state.scopeKey!==undefined&&state.scopeKey!==scopeKey;state.scopeKey=scopeKey;
  if(!state.dirty||scopeChanged)$('lifecycle-rebind').checked=false;
  const extent=savedExtent;
  if(draft||!state.dirty||scopeChanged){$('terminal-removal-extent').value=extent?.terminal_extent||'';$('exterior-full-replacement').checked=extent?.exterior_replacement_extent==='full_continuous_exterior_render_retain_insulation';$('WDVS-project-area').checked=extent?.WDVS_billing_area==='native_exterior_surface_project_estimate';$('covered-volume-project-estimate').checked=extent?.joint_billing_volume==='sum_covered_core_interior_native_volumes_project_estimate';$('render-substrate-assumption').checked=extent?.render_substrate_assumption==='retain_sound_compatible_reinforcement_direct_finish_no_prep';}
  scopeSummary();
  const kits=record?.building_scaffold_options?.kits??[],selector=$('scaffold-kit');
  const kitReleaseKey=JSON.stringify(sorted(record?.project_service_releases?.scaffolding??null));
  const sameKitRelease=state.kitReleaseKey===kitReleaseKey;state.kitReleaseKey=kitReleaseKey;
  const selected=draft?draft.selected_scaffold_kit_ref:(state.dirty&&sameKitRelease?selectedKit():savedScaffoldKit(record));
  selector.replaceChildren();const empty=document.createElement('option');empty.value='';empty.textContent='Choose one building scaffold kit';selector.append(empty);
  for(const kit of kits){if(!kitRef(kit.kit_ref)||kit.kit_ref===null)continue;const option=document.createElement('option');option.value=JSON.stringify(sorted(kit.kit_ref));option.textContent=kit.label;selector.append(option);}
  if(selected&&!kits.some(kit=>JSON.stringify(sorted(kit.kit_ref))===JSON.stringify(sorted(selected)))){const original=document.createElement('option');original.value=JSON.stringify(sorted(selected));original.textContent='Original selected kit · currently unavailable';original.disabled=true;selector.append(original);}
  selector.value=selected?JSON.stringify(sorted(selected)):'';
   renderFacadeQuantity();
  $('scaffold-kit-note').hidden=Boolean(kits.length&&selected);
  $('scaffold-kit-note').textContent=kits.length?'Select one kit from the chosen scaffolding package.':record?.project_service_releases?.scaffolding?'No complete kit is available in this package.':'Choose a Scaffolding package in Reference packages.';
  if(state.pending)$('project-save-status').textContent='The original save is pending or unconfirmed. Refresh reads its state; Continue pending save reuses the same request identity.';
  else if(state.saveMessage)$('project-save-status').textContent=state.saveMessage;
  else if(!state.dirty)$('project-save-status').textContent=record?.original_store_persisted===true?'Project assumptions saved.':'Project assumptions have not been saved.';
  controls();
 }
 const sameScope=(left,right)=>left?.project_id===right?.project_id&&left?.assessment_session_id===right?.assessment_session_id;
 let contextRead=null,contextReadController=null,paused=false,saveReady=null,observedSave=null,selectionRevision=0;
 function readContext(expectedPending=null){
  if(paused||!workspaceReady())return Promise.resolve();
  if(contextRead)return contextRead;
  const controller=new AbortController();contextReadController=controller;
  contextRead=readContextOnce(controller.signal,expectedPending).finally(()=>{if(contextReadController===controller){contextRead=null;contextReadController=null;}});
  return contextRead;
 }
 function readReadySave(){
  const pending=state.pending;
  if(paused||!pending||pending===observedSave||!sameScope(pending,saveReady?.scope)
     ||pending.command.request_id!==saveReady.requestId)return;
  observedSave=pending;
  return Promise.resolve(contextRead).then(()=>{if(state.pending===pending)return readContext(pending);});
 }
 function observeSave(notice){
  const ready=Array.isArray(notice?.operations)&&notice.operations.find(row=>row.operation==='unified_project_context_save'&&row.response_ready===true);
  if(ready&&notice.binding){
   saveReady={scope:notice.binding,requestId:ready.request_id};
   return readReadySave();
  }
 }
 function release(){
  selectionRevision++;
  contextReadController?.abort();contextReadController=null;contextRead=null;saveReady=null;observedSave=null;
  Object.assign(state,{saveMessage:null,data:null,record:null,dirty:false,busy:false,pending:null,readUnavailable:false});
  for(const id of ['source-preparation-choices','correlated-removal-choices','scaffold-kit'])$(id).replaceChildren();
  scaffoldEvents.clear();onRecord(null);controls();
 }
 globalThis.window?.addEventListener('pagehide',()=>{paused=true;observedSave=null;contextReadController?.abort();});
 globalThis.window?.addEventListener('pageshow',event=>{
  if(!event.persisted||!paused)return;
  paused=false;
  const pending=state.pending;
  if(pending)void Promise.resolve(contextRead).then(()=>{if(state.pending===pending)return readContext(pending);});
 });
 async function readContextOnce(signal,expectedPending){
  try{const value=await jsonRequest(CONTEXT_ENDPOINT,{signal});if(!validProjectRecord(value))throw Error(value.message??'The original service has not supplied a valid unified project-context record.');
   if(signal.aborted||expectedPending&&(state.pending!==expectedPending||!sameScope(value,expectedPending)))return;
   const previous=state.record??state.pending;
   if(previous&&(previous.project_id!==value.project_id||previous.assessment_session_id!==value.assessment_session_id)){state.pending=null;state.dirty=false;state.saveMessage=null;}
   state.record=value;state.readUnavailable=false;onRecord(value);
   if(!state.pending){const saved=sessionStorage.getItem(storageKey(value));if(saved){const candidate=JSON.parse(saved);if(candidate.project_id===value.project_id&&candidate.assessment_session_id===value.assessment_session_id&&['mas-project-context-save/3.0','mas-project-context-save/4.0','mas-project-context-save/5.0','mas-project-context-save/6.0','mas-project-context-save/7.0','mas-project-context-save/8.0','mas-project-context-save/9.0'].includes(candidate.command?.schema_version))state.pending=candidate;}}
   if(state.pending){const pending=state.pending,commandSha=await projectCommandSha256(pending.command);
    if(signal.aborted||state.pending!==pending)return;
    pending.command_sha256=commandSha;const outcome=projectSaveOutcome(value,pending);
    if(outcome){forget();state.pending=null;state.dirty=outcome.status==='not_saved';state.saveMessage=outcome.status==='not_saved'?`The original save was not saved: ${outcome.reason??'Request rejected'}. Review the draft before saving a new request.`:outcome.publication_status==='failed'?`Saved by the original Store. A report publication failed: ${outcome.publication_error??'Publication unavailable'}. Refresh to read the report.`:'Project assumptions saved.';}
    else if(projectSaveMatches(value,state.pending)){forget();state.pending=null;state.dirty=false;state.saveMessage=null;}}

   $('project-data-status').textContent='';renderRecord();void readReadySave();
  }catch(error){
   if(signal.aborted||expectedPending&&state.pending!==expectedPending)return;
   state.readUnavailable=true;
   if(state.pending){
    $('project-save-status').textContent='The original save is unconfirmed. Read its saved state before continuing.';
   }else{state.record=null;onRecord(null);}
   $('project-data-status').textContent=error.message;controls();
  }
 }
 async function submitPending(){
  if(paused||!workspaceReady()||state.busy||state.readUnavailable||!state.pending||!validProjectRecord(state.record))return;
  const pending=state.pending,revision=selectionRevision;
  state.busy=true;controls();$('project-save-status').textContent='Saving project assumptions…';
  let refreshAssessment=false;
  try{await jsonRequest(CONTEXT_ENDPOINT,{method:'POST',body:pending.command});if(state.pending!==pending)return;await readContext();refreshAssessment=workspaceReady()&&!paused;}
  catch(error){if(state.pending!==pending)return;await readContext();if(state.pending===pending)$('project-save-status').textContent=`${error.message} The original save outcome is unconfirmed. Refresh or continue this same pending save.`;}
  finally{if(revision===selectionRevision){state.busy=false;controls();}}
  if(refreshAssessment&&revision===selectionRevision)void Promise.resolve().then(()=>{if(revision===selectionRevision)return onRefresh();}).catch(error=>{if(revision===selectionRevision)$('project-data-status').textContent=error.message;});
 }
 form.addEventListener('input',()=>{scopeSummary();state.saveMessage=null;state.dirty=true;$('project-save-status').textContent='Unsaved project assumptions.';controls();});
 function selectedKit(){const text=$('scaffold-kit').value;return text?JSON.parse(text):null;}
 function eventScope(){
   return lifecycleScopeDraft({options:state.record?.lifecycle_event_scope_options,choices:eventChoices(),
    saved:state.record?.context?.lifecycle_event_scope,correlated:removalChoices(),rebind:$('lifecycle-rebind').checked});
  }
 form.addEventListener('submit',event=>{event.preventDefault();if(state.busy||state.pending)return;try{const command=projectCommand({scaffold_installation_weeks:$('installation-weeks').value,scaffold_replacement_weeks:$('replacement-weeks').value,selected_scaffold_kit_ref:selectedKit(),lifecycle_event_scope:eventScope(),reference_recipe_estimate:$('reference-recipe-estimate').checked,source_preparation_choices:sourceChoices(),scaffold_replacement_events:scaffoldEvents.read()},state.record,crypto.randomUUID());state.pending={project_id:state.record.project_id,assessment_session_id:state.record.assessment_session_id,command};remember();void submitPending();}catch(error){$('project-save-status').textContent=error.message;}});
 $('read-project-context').addEventListener('click',()=>{if(!state.busy)void readContext();});
 $('recover-project-context').addEventListener('click',()=>void submitPending());
  return {refresh:readContext,release,observeSave,renderFacadeQuantity,savedScenarioReady(){return validProjectRecord(state.record)&&!state.readUnavailable&&state.record.original_store_persisted===true&&!state.busy&&!state.pending&&!state.dirty&&savedScaffoldKit(state.record)!==null&&
  (state.record.building_scaffold_options?.kits??[]).some(row=>JSON.stringify(sorted(row.kit_ref))===JSON.stringify(sorted(savedScaffoldKit(state.record))));},update(data){state.data=object(data)?data:{};
  if(!state.record)$('project-data-status').textContent=state.data.message??'Open Project & Data to read the current unified project record.';
  controls();
 }};
}
const NATIVE_ACTION='/api/project-clients/native-action';
const nativeId=value=>/^[a-f0-9]{32}$/.test(value??'');

export function nativeCommand(documentRef,action,parameters,commandId){
 if(!nativeId(documentRef?.connection_id)||!nativeId(commandId)||!Number.isSafeInteger(documentRef.action_revision)||documentRef.action_revision<0)throw Error('Choose a current Revit document.');
 return {connection_id:documentRef.connection_id,command_id:commandId,action_revision:documentRef.action_revision,action,parameters};
}

export function nativeActionMatches(result,command){
 return result?.schema_version==='mas-native-desktop-action/1.0'&&result.connection_id===command.connection_id
  &&result.command_id===command.command_id&&result.action===command.action&&result.action_revision===command.action_revision
  &&['queued','dispatched','running','completed','refused','unknown'].includes(result.status);
}

function nativePreviewLabel(row,fallback){
 const label=Object.hasOwn(SINGULAR_LABELS,row.component_id)?SINGULAR_LABELS[row.component_id]:fallback;
 const identity=Number.isSafeInteger(row.element_id)?`Element ID ${row.element_id}`:row.unique_id;
 return identity?`${label} · ${identity}`:label;
}

export function mountDesktopNative(document,{onSelection=()=>{},onCapture=()=>{}}={}){
 const $=id=>document.getElementById(id),documentSelect=$('native-document'),scopeSelect=$('native-scope-kind');
 const scopeKind=()=>scopeSelect.querySelector('input:checked').value;
 const scopeParameters=()=>{
  const choice=scopeKind();
  return {scope_kind:choice,inventory_source:choice==='entire_building'?'document_inventory':'selection'};
 };
 const node=(tag,text)=>{const item=document.createElement(tag);if(text!=null)item.textContent=text;return item;};
 const key='mas.native-original-action/1.0',status=$('native-sync-status'),preview=$('native-sync-preview');
 let documents=[],pending=null,selected='',busy=false,timer=null,refreshing=null,terminal=null;
 let sessionId=null,inventoryAvailable=false,paused=false,reading=null,inventoryRead=null,selectedDocument=null;
 let originalRequest=null,captureBlock='',explicitDocument=false;
 const titles=new Map();
 const locatorKey=()=>key+':'+sessionId;
 const savedLocator=storageKey=>{
  const saved=JSON.parse(sessionStorage.getItem(storageKey)??'null');
  return nativeId(saved?.command_id)&&nativeId(saved?.connection_id)?saved:null;
 };
 const current=()=>inventoryAvailable?documents.find(row=>row.connection_id===selected&&row.document_unique_id===selectedDocument):null;
 const setPending=value=>{if(value)sessionStorage.setItem(locatorKey(),JSON.stringify(value));else sessionStorage.removeItem(locatorKey());pending=value;};
 const controls=()=>{
  const doc=current(),enabled=inventoryAvailable&&doc?.action_ready===true&&!pending&&!busy;
  const count=$('native-selection-count');
  count.hidden=!enabled||scopeSelect.querySelector('input:checked')?.value!=='selected_elements'||Boolean(terminal);
  const label=count.hidden?'':'Preview scope to read the current Revit selection.';
  if(count.textContent!==label)count.textContent=label;
  documentSelect.disabled=!inventoryAvailable||busy||Boolean(pending);scopeSelect.disabled=!inventoryAvailable||busy||Boolean(pending);
  for(const id of ['native-preview-scope','native-preview-facades','native-preview-selected-facades'])$(id).disabled=!enabled;
  $('native-read-action').hidden=!pending;$('native-read-action').disabled=busy;
 };
 async function request(command=null,locator=null,signal=undefined,submissionSession=null){
  const query=locator?'?'+new URLSearchParams({connection_id:locator.connection_id,command_id:locator.command_id}):'';
  const response=await fetch(NATIVE_ACTION+query,{method:command?'POST':'GET',headers:command?{'Content-Type':'application/json'}:{},
   body:command?JSON.stringify(command):undefined,signal,cache:'no-store',credentials:'same-origin',redirect:'error'});
  const result=await response.json();
  if(locator&&!response.ok)throw Error(result.message??result.reason??result.detail??`HTTP ${response.status}`);
  if(!response.ok&&!(locator||command)&&!Array.isArray(result.documents))throw Error(result.message??result.reason??result.detail??`HTTP ${response.status}`);
  if(command&&response.status===409&&result.status==='refused'&&result.phase==='before_dispatch'
   &&result.connection_id===command.connection_id&&result.command_id===command.command_id)
   return {...command,schema_version:'mas-native-desktop-action/1.0',supervisor_session_id:submissionSession,status:'refused',message:result.reason.replaceAll('_',' ').toLowerCase()};
  if(command&&response.status===422&&result.detail==='PROJECT_CLIENT_BOUNDED_ORIGINAL_COMMAND_REQUIRED')
   return {...command,schema_version:'mas-native-desktop-action/1.0',supervisor_session_id:submissionSession,status:'refused',message:'The selected native command exceeds the transport limits. Preview a smaller scope.'};
  return result;
 }
 async function refresh(){
  if(paused||refreshing)return refreshing;
  const controller=new AbortController();inventoryRead=controller;
  refreshing=(async()=>{
   try{
    const value=await request(null,null,AbortSignal.any([controller.signal,AbortSignal.timeout(15000)]));
    if(paused||controller.signal.aborted)return;
    if(!Array.isArray(value.documents)||!nativeId(value.supervisor_session_id))throw Error('The Revit connection inventory is unavailable.');
    documents=value.documents.filter(row=>nativeId(row.connection_id)&&typeof row.document_unique_id==='string'&&row.document_unique_id);
    const changedSession=sessionId!==value.supervisor_session_id;
    if(changedSession){
     sessionId=value.supervisor_session_id;pending=savedLocator(locatorKey());selected='';selectedDocument=null;explicitDocument=false;terminal=null;originalRequest=null;preview.replaceChildren();titles.clear();
    }
    const legacy=pending?null:savedLocator(key);
    if(legacy&&documents.some(row=>row.connection_id===legacy.connection_id)){
     setPending(legacy);sessionStorage.removeItem(key);
    }
    inventoryAvailable=true;
    const options=[node('option','Choose a connected document')];options[0].value='';
    for(const id of titles.keys())if(!documents.some(row=>row.connection_id===id))titles.delete(id);
    const labels=documents.map(doc=>titles.get(doc.connection_id)??doc.document_title??doc.title??'Connected Revit document');
    documents.forEach((doc,index)=>{
     const label=labels[index],same=labels.filter(value=>value===label).length;
     const option=node('option',same===1?label:label+' ('+(index+1)+')');
     option.value=doc.connection_id;options.push(option);
    });
    if(options.length!==documentSelect.options.length||options.some((option,index)=>
      option.value!==documentSelect.options[index].value||option.textContent!==documentSelect.options[index].textContent)){
     documentSelect.replaceChildren(...options);
    }
    if(!pending){
     if((!current()&&selected)||(!explicitDocument&&documents.length>1&&selected)){
      selected='';selectedDocument=null;explicitDocument=false;terminal=null;preview.replaceChildren();
     }
     if(!selected&&documents.length===1&&documents[0].action_ready===true){
      selected=documents[0].connection_id;selectedDocument=documents[0].document_unique_id;
     }
    }
    documentSelect.value=current()?.connection_id??'';
    if(current()||!selected)onSelection(current()??null);
    if(!pending&&!terminal)status.textContent=current()?'Choose a scope to preview.':documents.length?'Choose the connected Revit document.':'Open Revit and run MAS Assessment in Dynamo.';
   }catch(error){if(!paused&&!controller.signal.aborted){inventoryAvailable=false;if(!pending)status.textContent=error.message;}}
   finally{if(inventoryRead===controller)inventoryRead=null;controls();refreshing=null;schedule(0);}
  })();return refreshing;
 }
 function renderPreview(command,result){
  preview.replaceChildren();
  const form=node('form');form.className='native-preview card';
  const isModel=command.action==='preview_scope';
  const building=isModel&&result.scope_kind==='entire_building';
  const submit=node('button',isModel?'Save snapshot':'Save facade quantities');submit.type='submit';submit.className='btn primary';
  const choices=new Map();
  const facadeOptions=new Map();
  let independent=null,measurement=null,measurementHelp=null;
  const checkbox=node('input');checkbox.type='checkbox';
  const confirm=node('label');confirm.className='form-check';confirm.append(checkbox,document.createTextNode(isModel?' I confirm this is the entire building':' I confirm these walls cover the entire facade scope'));
  if(isModel){
   form.append(node('h3',building?'Entire building preview':'Selected elements preview'),node('p',`${result.assessment_unit_count} assessment objects · ${result.background_count} background objects`));
   const categories=node('dl');categories.className='native-preview-counts';
   const labels=COMPONENT_LABELS;
   for(const [id,count] of Object.entries(result.category_counts??{}))if(count){
    const row=node('div');row.append(node('dt',labels[id]??id),node('dd',String(count)));categories.append(row);
   }
   form.append(categories);
   const objects=node('details');objects.append(node('summary',`Previewed objects (${result.object_count})`));
   objects.addEventListener('toggle',()=>{
    if(!objects.open||objects.querySelector('ul'))return;
    const rows=node('ul');for(const row of result.objects??[])rows.append(node('li',nativePreviewLabel(row,'Background or function pending')));objects.append(rows);
   });form.append(objects);
   for(const row of result.objects??[]){
    if(!row.floor_function_options?.length)continue;
    const label=node('label',`${row.display_name??nativePreviewLabel(row,'Floor function pending')} · Function`),select=node('select'),empty=node('option','Choose a function');select.className='form-select';empty.value='';select.append(empty);
    for(const choice of row.floor_function_options){const id=typeof choice==='string'?choice:choice.component_id;const option=node('option',typeof choice==='string'?(labels[id]??id):(choice.label??labels[id]??id));option.value=id;select.append(option);}
    select.value=row.selected_function??'';choices.set(row.unique_id,select);label.append(select);form.append(label);
    if(row.suggested_function&&!row.selected_function)form.append(node('small',`Material binding suggests ${labels[row.suggested_function]??row.suggested_function}.`));
   }
   if(result.selection_gaps?.length){const details=node('details'),list=node('ul');details.append(node('summary',`${result.selection_gaps.length} capture gaps`),list);for(const gap of result.selection_gaps)list.append(node('li',typeof gap==='string'?gap:gap.reason??gap.reason_code??(gap.reason_codes??[]).join(', ')));form.append(details);}
   if(building)form.append(confirm);else checkbox.checked=true;
  }else{
   const automatic=result.inventory_source==='document_inventory';
   const count=result.walls?.length??0, walls=count===1?'wall':'walls';
   form.append(node('h3',automatic?`${count} exterior ${walls} found`:`${count} selected facade ${walls}`));
   const details=node('details');details.append(node('summary','Facade inventory'));
   const list=node('ul');for(const wall of result.walls??[])list.append(node('li',wall.name??nativePreviewLabel(wall,'Selected wall')));details.append(list);form.append(details);
   if(result.independent_wall_available){const label=node('label');independent=node('input');independent.type='checkbox';independent.id='independent-facade-wall';label.append(independent,document.createTextNode(' Use this wall as the complete independent assessment scope'));form.append(label);}
   const methods=result.facade_measurement_method_options;
   for(const option of Array.isArray(methods)?methods:[]){
    if(option?.includes_openings_and_edge_recesses===true&&FACADE_ESTIMATES.has(option.id))facadeOptions.set(option.id,FACADE_ESTIMATES.get(option.id));
   }
   if(facadeOptions.size){
    const label=node('label','Facade measurement method');
    measurement=node('select');measurement.id='facade-measurement-method';
    const strict=node('option','Strict rectangular facade');strict.value='';measurement.append(strict);
    for(const [id,estimate] of facadeOptions){const option=node('option',estimate.label);option.value=id;measurement.append(option);}
    measurement.value='';measurementHelp=node('small');measurementHelp.id='facade-measurement-help';
    measurement.setAttribute('aria-describedby',measurementHelp.id);
    label.append(measurement);form.append(label,measurementHelp);
   }
   form.append(confirm);
  }
  const help=node('p');help.className='form-hint';help.id='native-capture-availability';
  submit.setAttribute('aria-describedby',help.id);
  form.append(submit,help);preview.replaceChildren(form);
  const update=()=>{
   const method=measurement?.value??'';
   if(measurement){
    measurement.disabled=independent?.checked===true;
    measurementHelp.textContent=facadeOptions.get(method)?.help??'';
    measurementHelp.hidden=!measurementHelp.textContent;
   }
   if(independent)independent.disabled=Boolean(method);
   const expected=scopeParameters();
   const previewChanged=(isModel&&(expected.scope_kind!==result.scope_kind||expected.inventory_source!==result.inventory_source))||current()?.connection_id!==command.connection_id
    ||current()?.action_revision!==command.action_revision;
   const needsFunction=[...choices.values()].some(select=>!select.value);
   help.textContent=captureBlock||(pending||busy?'Waiting for Revit.':!inventoryAvailable||!current()?.action_ready?'Waiting for the Revit connection.'
    :previewChanged?'The scope changed. Preview it again.':needsFunction?'Choose a function for each listed floor.'
    :!checkbox.checked?'Confirm the scope to continue.':'');
   help.hidden=!help.textContent;
   submit.disabled=Boolean(help.textContent)||Boolean(method&&(independent?.checked===true||!facadeOptions.has(method)));
  };
  form.addEventListener('change',update);update();
  form.addEventListener('submit',event=>{event.preventDefault();update();if(submit.disabled)return;
   const method=measurement?.value??'';
   const parameters=isModel?{preview_command_id:command.command_id,confirmed_building:building,
    floor_functions:Object.fromEntries([...choices].map(([id,select])=>[id,select.value]))}:
    {preview_command_id:command.command_id,confirmed_complete:true,independent_selected_wall:independent?.checked===true,
     ...(method?{facade_measurement_method:method}:{})};
   void submitAction(isModel?'capture_model':'capture_facades',parameters);
  });
 }
 function clearObservation(){if(timer!==null){globalThis.clearTimeout(timer);timer=null;}}
 function schedule(delay){
  if(pending&&!paused&&!busy&&timer===null)timer=globalThis.setTimeout(()=>{timer=null;void observe();},delay);
 }
 async function consume(result,command){
  if(!nativeActionMatches(result,command))throw Error(result?.message??result?.reason??'The original native action outcome is unconfirmed. Read this action again.');
  status.textContent=result.message??({queued:'Waiting for Revit.',dispatched:'Sent to Revit.',running:'Revit is processing the action.',completed:'Revit action completed.',refused:'Revit refused the action.',unknown:'The original native outcome is unconfirmed.'})[result.status];
  if(['queued','dispatched','running'].includes(result.status))return 1000;
  if(result.status==='unknown'){
   originalRequest=result.observation_request_id??originalRequest;
   if(originalRequest)status.textContent+=` Original request ${originalRequest}.`;
   return 5000;
  }
  const session=sessionId;
  terminal=result;clearObservation();
  await refresh();
  if(paused||session!==sessionId)return 0;
  setPending(null);
  const selected=current();
  if(selected?.connection_id!==command.connection_id||selected.document_unique_id!==result.document_unique_id)return;
  if(result.status!=='completed')return;
  if(command.action.startsWith('preview_')){
   if(result.result?.status==='available'){
    const option=Array.from(documentSelect.options).find(item=>item.value===command.connection_id);
    if(option&&result.result.document?.title){titles.set(command.connection_id,result.result.document.title);option.textContent=result.result.document.title;}
    renderPreview(command,result.result);
   }else if(result.result?.status==='selection_required'){
    status.textContent='Select elements in Revit.';
   }else status.textContent=result.result?.reason??'The native preview is unavailable.';
  }
  else{
   preview.replaceChildren();
   if(command.action==='capture_facades'&&result.result?.facade_quantity_saved===true){
    const next=node('button','Preview model scope');next.type='button';next.className='btn';
    next.addEventListener('click',()=>$('native-preview-scope').click());
    preview.append(next);
   }
   void onCapture(result);
  }
 }
 async function observe(){
  if(!pending||busy||paused)return;
  clearObservation();
  const command=pending,session=sessionId,controller=new AbortController();
  reading=controller;busy=true;controls();
  let delay=5000;
  try{
   const result=await request(null,command,AbortSignal.any([controller.signal,AbortSignal.timeout(15000)]));
   if(paused||controller.signal.aborted||pending!==command||sessionId!==session)return;
   if(result.supervisor_session_id!==session)throw Error(result.message??result.reason??'The original native action is unavailable.');
   delay=await consume(result,command);
  }catch(error){
   if(!paused&&!controller.signal.aborted&&pending===command){
    status.textContent=error.message+` Original request ${originalRequest??command.command_id}.`;
    await refresh();
   }
  }finally{
   reading=null;busy=false;controls();schedule(delay);preview.querySelector('form')?.dispatchEvent(new Event('change'));
  }
 }
 async function submitAction(action,parameters){
  if(pending||busy||paused||!inventoryAvailable)return;
  const session=sessionId;
  let delay=5000;
  busy=true;controls();
  try{const command=nativeCommand(current(),action,parameters,crypto.randomUUID().replaceAll('-',''));
   originalRequest=null;setPending(command);preview.replaceChildren();const result=await request(command,null,undefined,session);
   if(!paused&&pending===command&&sessionId===session){
    if(result.supervisor_session_id!==session)throw Error('The original native action is unavailable.');
    delay=await consume(result,command);
   }
  }catch(error){if(!paused&&sessionId===session)status.textContent=error.message+(pending?' The original action is retained.':'');}
  finally{busy=false;controls();schedule(delay);preview.querySelector('form')?.dispatchEvent(new Event('change'));}
 }
 documentSelect.addEventListener('change',()=>{
  if(!inventoryAvailable||paused||busy||pending){documentSelect.value=current()?.connection_id??'';return;}
  selected=documentSelect.value;selectedDocument=documents.find(row=>row.connection_id===selected)?.document_unique_id??null;
  explicitDocument=Boolean(selectedDocument);
  terminal=null;preview.replaceChildren();onSelection(current()??null);controls();
 });
 scopeSelect.addEventListener('change',()=>{
  terminal=null;preview.replaceChildren();
  status.textContent=scopeKind()==='entire_building'?'Preview the full Revit document.':'Preview the elements currently selected in Revit.';
  controls();
 });
 $('native-preview-scope').addEventListener('click',()=>{
  void submitAction('preview_scope',scopeParameters());
 });
 $('native-preview-facades').addEventListener('click',()=>void submitAction('preview_facades',{inventory_source:'document_inventory'}));
 $('native-preview-selected-facades').addEventListener('click',()=>void submitAction('preview_facades',{}));
 $('native-read-action').addEventListener('click',()=>void observe());
 $('native-refresh').addEventListener('click',()=>void refresh());
 function release(){
  paused=true;inventoryAvailable=false;clearObservation();reading?.abort();inventoryRead?.abort();
  selected='';selectedDocument=null;explicitDocument=false;documents=[];titles.clear();terminal=null;preview.replaceChildren();
  const empty=node('option','Choose a connected document');empty.value='';documentSelect.replaceChildren(empty);documentSelect.value='';
  controls();
 }
 globalThis.window?.addEventListener('pagehide',release);
 globalThis.window?.addEventListener('pageshow',event=>{if(event.persisted){paused=false;void Promise.resolve(refreshing).then(refresh);}});
  $('desktop-native-actions').hidden=false;
  controls();
 return {refresh,release,setCaptureBlock(value){
  if(value===captureBlock)return;
  captureBlock=value;
  preview.querySelector('form')?.dispatchEvent(new Event('change'));
 }};
}

// BIM-MAS Live Link: open or create the Revit project straight from MAS. The Revit add-in
// connects the opened document to this MAS automatically (no manual Dynamo run).
function mountRevitLiveLink(){
 if(typeof document==='undefined')return;
 const $=id=>document.getElementById(id),status=$('revit-live-status'),input=$('revit-live-path');
 if(!status||!input)return;
 const storageKey='mas.live-link.revit-path';
 try{input.value=localStorage.getItem(storageKey)??'';}catch{}
 const remember=()=>{try{localStorage.setItem(storageKey,input.value.trim());}catch{}};
 let busy=false;
 const show=text=>{status.textContent=text;};
 async function read(){
  if(busy)return;
  try{
   const response=await fetch('/api/live/revit/status',{cache:'no-store',credentials:'same-origin',redirect:'error'});
   const value=await response.json();
   const docs=(value.revit_sessions??[value]).flatMap(session=>session.documents??[]);
   if(value.revit==='connected'&&docs.length>1)show('Revit projects: '+docs.map(doc=>doc.title+(doc.active?' (active)':'')+(doc.connected?' · connected':' · not connected')).join('; '));
   else if(value.revit==='connected')show(value.active_document?`Revit is running · active project: ${value.active_document}`:'Revit is running · no project is open.');
   else show(value.revit_installed===false?'Revit 2026 was not found on this computer.':'Revit is not running. Open a project to start it.');
  }catch{show('The Revit connection status is unavailable.');}
 }
 async function send(path,body,working){
  if(busy)return;
  const target=input.value.trim();
  if(!/\.rvt$/i.test(target)){show('Enter the full path of a .rvt file.');input.focus();return;}
  busy=true;$('revit-live-open').disabled=true;$('revit-live-new').disabled=true;show(working);remember();
  try{
   const response=await fetch(path,{method:'POST',headers:{'Content-Type':'application/json'},credentials:'same-origin',redirect:'error',
    body:JSON.stringify({schema_version:'mas-live-revit-command/1.0',path:target,...body})});
   const value=await response.json();
   if(!response.ok||value.status==='error'||value.status==='refused')show('Revit could not do this: '+(value.reason??value.message??`HTTP ${response.status}`));
   else if(value.via==='revit_started')show('Starting Revit with this project. It connects to MAS when the project opens.');
   else show(`Opened in Revit: ${value.document??target}. Connecting to MAS…`);
  }catch(error){show('Revit could not be reached: '+error.message);}
  finally{busy=false;$('revit-live-open').disabled=false;$('revit-live-new').disabled=false;}
 }
 $('revit-live-open').addEventListener('click',()=>void send('/api/live/revit/open',{},'Opening the project in Revit…'));
 $('revit-live-new').addEventListener('click',()=>void send('/api/live/revit/new',{template:null},'Creating the Revit project…'));
 void read();
 globalThis.setInterval(()=>{if(!document.hidden)void read();},10000);
}
mountRevitLiveLink();