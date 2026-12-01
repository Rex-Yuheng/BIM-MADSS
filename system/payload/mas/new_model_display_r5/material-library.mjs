// Original material-package transport only; this client owns no pool or result.
const BASE='/api/material-pipeline/data-packages';
export const MAX_PACKAGE_BYTES=64*1024*1024;
const object=value=>value!==null&&typeof value==='object'&&!Array.isArray(value);
const validScope=value=>object(value)&&typeof value.project_id==='string'&&value.project_id&&typeof value.assessment_session_id==='string'&&value.assessment_session_id;
export const PACKAGE_LABELS={materials:'Materials',removal_disposal:'Removal & Disposal',scaffolding:'Scaffolding'};
const packageKind=value=>Object.hasOwn(PACKAGE_LABELS,value);
export function packageZipName(kind,identity,displayName=null){
 const category={materials:'Materials',removal_disposal:'Removal_Disposal',scaffolding:'Scaffolding'};
 if(!Object.hasOwn(category,kind)||![identity?.package_id,identity?.package_version].every(value=>typeof value==='string'&&value))return null;
 if(displayName!==null&&(!new RegExp('^MAS_'+category[kind]+'_V[A-Za-z0-9][A-Za-z0-9._-]{0,40}$').test(displayName)||displayName.endsWith('.zip')))throw Error('Invalid package display name.');
 const name=displayName?displayName+'.zip':`MAS_${category[kind]}_V${identity.package_version}.zip`;
 return name.length<=255&&!/[<>:"/\\|?*\x00-\x1f]/.test(name)?name:null;
}
export function packageDisplayName(kind,identity,displayName=null){
 return packageZipName(kind,identity,displayName)?.slice(0,-4)??'Package name unavailable';
}
export function packageReleaseLabel(row,peers=[]){
 const kind=row.package_kind??'materials',ref=row.release_ref;
 const duplicate=peers.some(other=>other!==row&&(other.package_kind??'materials')===kind
  &&packageDisplayName(kind,other.release_ref,other.display_name??null)===packageDisplayName(kind,ref,row.display_name??null)&&libraryCanonical(other.release_ref)!==libraryCanonical(ref));
 return packageDisplayName(kind,ref,row.display_name??null)
  +(duplicate?` · ${ref.package_id} · ${ref.archive_sha256.slice(0,8)}`:'')
  +(row.status==='retired'?' · Retired':'');
}
export function packageCommand({scope,requestId,filename,packageBase64,kind}){
 const shared=packageKind(kind);
 if((!shared&&!validScope(scope))||!/^[-A-Za-z0-9_]{1,96}$/.test(requestId??''))throw Error('The exact import identity is unavailable.');
 if(typeof filename!=='string'||!filename.toLowerCase().endsWith('.zip')||/[\\/\x00-\x1f]/.test(filename))throw Error('Choose one ZIP package.');
 if(typeof packageBase64!=='string'||!packageBase64.length||packageBase64.length%4||!/^[A-Za-z0-9+/]+={0,2}$/.test(packageBase64)||packageBase64.length>4*Math.ceil(MAX_PACKAGE_BYTES/3))throw Error('Choose a nonempty ZIP up to 64 MiB.');
 if(shared)return {schema_version:'mas-user-data-package-upload/1.2',request_id:requestId,filename,package_kind:kind,package_base64:packageBase64};
 return {schema_version:'mas-user-data-package-upload/1.1',request_id:requestId,project_id:scope.project_id,assessment_session_id:scope.assessment_session_id,filename,package_base64:packageBase64};
}
export function packageRecovery(pending){
 if(!/^[-A-Za-z0-9_]{1,96}$/.test(pending?.request_id??'')||!packageKind(pending.package_kind)&&!validScope(pending))throw Error('The exact original import identity is unavailable.');
 if(packageKind(pending.package_kind))return {schema_version:'mas-user-data-package-recovery/1.2',request_id:pending.request_id};
 return {schema_version:'mas-user-data-package-recovery/1.1',request_id:pending.request_id,project_id:pending.project_id,assessment_session_id:pending.assessment_session_id};
}
export function packageOutcome(result,pending){
 if(!pending||!object(result)||result.request_id!==pending.request_id)return 'unknown';
 if(packageKind(pending.package_kind)){
  if(result.package_kind!==pending.package_kind)return 'unknown';
  if(result.status==='rejected'&&result.no_operation===true)return 'rejected';
  if(result.status==='registered'&&result.shared_import_status==='committed'&&result.project_binding_status==='not_bound'
   &&result.owning_store==='original_shared_pool'&&result.shared_import?.archive_sha256===pending.package_sha256)return 'registered';
  return 'unknown';
 }
 if(!object(result)||result.request_id!==pending?.request_id||result.project_id!==pending.project_id||result.assessment_session_id!==pending.assessment_session_id||result.collection!=='canonical_material')return 'unknown';
 const archive=result.shared_import?.archive_sha256,archiveMatches=archive===pending.package_sha256||pending.package_sha256===null&&pending.original_operation_selected===true&&/^[a-f0-9]{64}$/.test(archive??'');
 if(result.status==='registered'&&result.registration_status==='registered'&&result.shared_import_status==='committed'&&result.project_binding_status==='bound'&&archiveMatches)return 'registered';
 if(result.status==='rejected'&&result.no_operation===true)return 'rejected';
 return 'unknown';
}
export function createMaterialPackageClient({request,persist,remove,scope,shared=false}){
 let pending=null;
 const setPending=value=>{persist(value);pending=value;};
 async function observe(result){
  const outcome=pending?packageOutcome(result,pending):'unknown';
  if(outcome!=='unknown'){remove();pending=null;}
  return {result,outcome,pending};
 }
 const matches=value=>shared?packageKind(value?.package_kind):validScope(value)&&validScope(scope)&&value.project_id===scope.project_id&&value.assessment_session_id===scope.assessment_session_id;
 return {get pending(){return pending;},restore(value){if(matches(value)&&/^[-A-Za-z0-9_]{1,96}$/.test(value.request_id??'')&&(/^[a-f0-9]{64}$/.test(value.package_sha256??'')||value.package_sha256===null&&value.original_operation_selected===true))pending=value;},
  selectOriginal(value){if(pending)throw Error('Read or recover the retained original import first.');if(!matches(value)||!/^[-A-Za-z0-9_]{1,96}$/.test(value.request_id??'')||!(value.archive_sha256===null||/^[a-f0-9]{64}$/.test(value.archive_sha256??'')))throw Error('The original operation has an unsupported identity.');setPending({...(shared?{package_kind:value.package_kind}:{project_id:value.project_id,assessment_session_id:value.assessment_session_id}),request_id:value.request_id,filename:value.filename,package_sha256:value.archive_sha256,original_operation_selected:true});},
  async upload(file,kind){
   if(pending)throw Error('Read or recover the original pending import before choosing a new package.');
   if(!file||!file.size||file.size>MAX_PACKAGE_BYTES)throw Error('Choose a nonempty ZIP up to 64 MiB.');
   const bytes=new Uint8Array(await file.arrayBuffer()),hash=[...new Uint8Array(await crypto.subtle.digest('SHA-256',bytes))].map(v=>v.toString(16).padStart(2,'0')).join('');
   let binary='';for(let i=0;i<bytes.length;i+=32768)binary+=String.fromCharCode(...bytes.subarray(i,i+32768));
   const requestId=crypto.randomUUID().replaceAll('-',''),command=packageCommand({scope,requestId,filename:file.name,packageBase64:btoa(binary),kind:shared?kind:undefined});
   setPending({...(shared?{package_kind:kind}:{project_id:scope.project_id,assessment_session_id:scope.assessment_session_id}),request_id:requestId,filename:file.name,bytes:bytes.length,package_sha256:hash});
   return observe(await request(BASE,{method:'POST',body:command}));
  },async status(){if(!pending)throw Error('No original import is pending in this project session.');return observe(await request(BASE+'/'+pending.request_id));},
  async recover(){if(!pending)throw Error('No original import is pending in this project session.');return observe(await request(BASE+'/recover',{method:'POST',body:packageRecovery(pending)}));}
 };
}
export async function readMaterialResponse(response){
 if(!response.headers.get('content-type')?.includes('application/json'))throw Error('The original material service returned an unsupported response.');
 const value=await response.json();
 if(!response.ok&&response.status!==202&&!['mas-user-data-package-status/1.1','mas-user-data-package-status/1.2','mas-shared-library-operation/1.0'].includes(value?.schema_version)){
  const error=Error(value.message??value.reason??value.detail??`The original material service returned HTTP ${response.status}.`);
  if(value?.status==='unavailable'&&((response.status===405&&value.detail==='WEB_CONTEXT_ASSETS_METHOD_REFUSED')||(response.status===404&&value.detail==='UNIFIED21_SELECTED_ROUTE_REQUIRED')))error.web_pre_dispatch_refusal={http_status:response.status,detail:value.detail};
  throw error;
 }
 return value;
}
export function validationFindings(value){
 if(value?.validation_findings===undefined)return [];
 if(!Array.isArray(value.validation_findings))throw Error('The original validation findings have an unsupported shape.');
 return value.validation_findings.map(finding=>{
  if(!object(finding)||Object.keys(finding).sort().join(',')!=='code,json_pointer,message,record_index,record_ref'||typeof finding.code!=='string'||typeof finding.message!=='string'||!(finding.record_index===null||Number.isInteger(finding.record_index)&&finding.record_index>=0)||!(finding.json_pointer===null||typeof finding.json_pointer==='string')||!(finding.record_ref===null||object(finding.record_ref)&&Object.keys(finding.record_ref).sort().join(',')==='permanent_id,producer_domain,record_version,sha256,source_schema_version'))throw Error('The original validation finding has an unsupported shape.');
  const location=[finding.record_index===null?null:`record index ${finding.record_index}`,finding.json_pointer,finding.record_ref?`${finding.record_ref.permanent_id} @ ${finding.record_ref.record_version}`:null].filter(value=>value!==null).join(' · ');
  return `${finding.code}${location?' · '+location:''}: ${finding.message}`;
 });
}

const readinessLabels={ENV:'ENV source inputs',initial_installation:'Initial installation service inputs',SOC:'SOC source facts'};
const readinessStatus=value=>({source_inputs_normalizable:'Source fields normalizable',project_selection_required:'Project choice required',declared_source_field_present:'Declared source field present',source_gaps:'Source inputs unresolved',mixed_per_Use:'Mixed by Use',not_checked:'Not checked'}[value]??'Not checked');
export function sourceInputReadiness(value){
 const summary=value?.source_input_readiness;
 if(!summary)return {message:'Source-input readiness was not recorded for this import. Import success does not establish ENV, service or SOC readiness.',rows:[],details:[]};
 if(summary.schema_version!=='mas-source-input-readiness/1.0'||summary.calculation_started!==false||!Array.isArray(summary.records))throw Error('The original source-input summary has an unsupported shape.');
 const rows=Object.entries(readinessLabels).map(([domain,label])=>`${label}: ${Object.entries(summary.counts?.[domain]??{}).map(([status,count])=>`${readinessStatus(status)} ${count}`).join(' · ')||'Not checked'}`);
 const details=summary.records.map(record=>{
  if(!object(record.record_ref)||typeof record.record_ref.permanent_id!=='string'||!Array.isArray(record.Uses))throw Error('The original source-input record has an unsupported shape.');
  const cells=Object.keys(readinessLabels).map(domain=>readinessStatus(record.status_by_domain?.[domain]));
  const findings=record.Uses.flatMap((use,index)=>Object.entries(readinessLabels).flatMap(([domain,label])=>{
   const data=use.domains?.[domain];return (data?.reason_codes??[]).map(code=>`Application ${index+1} · ${label} · ${data.conditional_reason_codes?.includes(code)?'Source declaration available; explicit project choice required · ':''}${code}${data.findings?.find(f=>f.code===code)?.json_pointers?.length?' · '+data.findings.find(f=>f.code===code).json_pointers.join(', '):''}`);
  }));
  const external=[...new Set(record.Uses.flatMap(use=>Object.values(use.domains??{}).flatMap(domain=>[...(domain.external_requirements??[]),...(domain.lifecycle_external_requirements??[])])))];
  return {label:`${record.record_ref.permanent_id} @ ${record.record_ref.record_version}`,cells,findings,external,
   selection:record.selection_required?'Multiple Uses are declared; inspect the exact application before Analyze.':''};
 });
 return {message:summary.status==='not_checked'?`Source-input readiness was not checked: ${(summary.reason_codes??['Reason not recorded']).join(', ')}. Import status remains separate.`:'Import-time source inputs only. Native quantities, specification/application and project conditions remain required. Initial service inputs do not establish full lifecycle cost; no calculation or compliance assessment has run.',rows,details};
}

const capabilityLabels={GWP:'50-year GWP',initial_installation:'Initial installation',other_LCC:'Other lifecycle costs',SOC:'Social evidence',lifetime:'Service life',optimization:'Optional optimization'};
const capabilityStates={model_and_Use_inputs_required:'Source inputs present; model quantities and application needed',model_inputs_required:'Source rate present; model billing quantity needed',source_inputs_required:'Source inputs needed',service_and_event_inputs_required:'Applicable services and event inputs needed',source_facts_present:'Source facts declared',not_declared:'Not declared',source_declared:'Source declared',model_and_candidate_inputs_required:'Source inputs present; model and candidate inputs needed',
 use_selection_required:'Source alternatives declared; select an applicable Use scenario',
 reference_recipe_and_model_inputs_required:'Reference recipe price declared; actual recipe and billing quantity require validation'};
export function sourceCapabilityView(report){
 if(report===null||report===undefined)return {message:'Source capability was not recorded for this import.',applications:[],findings:[]};
 if(report.schema_version!=='mas-source-input-capabilities/1.0'||report.project_computed!==false||report.scientific_permission_created!==false||!Array.isArray(report.uses)||!Array.isArray(report.findings))throw Error('The saved source capability has an unsupported shape.');
 return {message:`Identity ${report.identified===true?'identified':'unresolved'}; application ${report.classified===true?'classified':'unresolved'}. This source check does not calculate project results.`,
  applications:report.uses.map(use=>({slot:use.canonical_slot_id,useId:use.use_id,rows:Object.entries(capabilityLabels).map(([key,label])=>`${label}: ${capabilityStates[use[key]?.state]??'Not checked'}`)})),
  findings:report.findings.map(finding=>({text:`${finding.impact??finding.domain??'Source input'}: ${finding.remedy??'Provide the missing source evidence.'}`,scope: {material_identity:finding.material_identity,canonical_slot_id:finding.canonical_slot_id,use_id:finding.use_id,field:finding.field,code:finding.code}}))};
}
export function materialSlotCoverage(proof,catalogue){
 if(!Array.isArray(catalogue?.material_slots))return [];
 return catalogue.material_slots.map(slot=>{const refs=new Set((proof?.choices??[]).filter(choice=>choice.canonical_slot_id===slot.slot_id||choice.source_input_capabilities?.uses?.some(use=>use.canonical_slot_id===slot.slot_id)).map(choice=>libraryCanonical(choice.record_ref)));return {slot_id:slot.slot_id,label:slot.display_name,materials:refs.size,state:refs.size?'Imported materials':'No imported material'};});
}
export function libraryNextStep({hasReusableLibrary=false,adopted=false,nativeConnected=false}={}){
 return !hasReusableLibrary?'Import ZIP to add a portable library.':!adopted?'Choose an exact version and select Use existing library.':!nativeConnected?'Connect the current Revit project, then prepare the model materials and layers.':'Review model scope and inputs, then select Run / Analyze explicitly.';
}
function appendCapabilityView(document,parent,report,slotName=id=>id?.replaceAll('_',' ')??'Unknown application'){
 const node=(tag,text,into=parent)=>{const item=document.createElement(tag);item.textContent=text;into.append(item);return item;},view=sourceCapabilityView(report);
 node('p',view.message);
 for(const [index,application] of view.applications.entries()){node('h4',`${slotName(application.slot)} · Application ${index+1}`);const list=node('ul','');for(const text of application.rows)node('li',text,list);}
 const findings=[...new Set(view.findings.map(finding=>finding.text))];if(findings.length){node('h4','Inputs and choices');const list=node('ul','');for(const text of findings)node('li',text,list);}
 if(view.applications.length)node('p','Before Analyze: supply accepted model quantities, exact material application and project scenario. Full lifecycle cost also needs service and event coverage.');
}

export function renderMaterialImportDetails(document,value){
 const $=id=>document.getElementById(id),evidence=$('material-import-evidence');
 const keys=['schema_version','request_id','filename','owning_store','status','record_id','record_sha256','original_shared_import_sha256','project_library_binding_ref'];
 evidence.textContent=JSON.stringify(Object.fromEntries(keys.filter(key=>key in value).map(key=>[key,value[key]])),null,2);
 let download=$('material-import-evidence-download');
 if(!download){download=document.createElement('button');download.id='material-import-evidence-download';download.type='button';evidence.after(download);}
 download.textContent='Download full response JSON';
 download.title='Complete received data, reserialized as JSON. Original Store/source references remain authoritative; export formatting is not original signed or source bytes.';
 download.onclick=()=>{
  const url=URL.createObjectURL(new Blob([JSON.stringify(value,null,2)],{type:'application/json'})),link=document.createElement('a');
  link.href=url;link.download=`material-library-response-${String(value.request_id??'unknown').replace(/[^A-Za-z0-9_-]/g,'_')}.json`;
  try{link.click();}finally{setTimeout(()=>URL.revokeObjectURL(url),0);}
 };
 let panel=$('material-source-input-readiness');
 if(!panel){panel=document.createElement('section');panel.id='material-source-input-readiness';$('material-import-progress').after(panel);}
 panel.replaceChildren();
 try{
  const capabilities=value.source_input_capabilities;
  if(capabilities?.schema_version==='mas-package-source-capabilities/1.0'&&Array.isArray(capabilities.materials)){
   const message=document.createElement('p');message.textContent=`${capabilities.material_count} materials inspected. Source capability is separate from import status and project results.`;panel.append(message);
   for(const report of capabilities.materials){const group=document.createElement('details'),heading=document.createElement('summary');heading.textContent=`${report.material_identity?.permanent_object_id??'Material'} @ ${report.material_identity?.database_version??'Unknown version'}`;group.append(heading);group.addEventListener('toggle',()=>{if(!group.open){group.replaceChildren(heading);return;}if(group.childNodes.length===1)appendCapabilityView(document,group,report);});panel.append(group);}return;
  }
  const summary=sourceInputReadiness(value),message=document.createElement('p');message.textContent=summary.message;panel.append(message);
  const counts=document.createElement('ul');for(const text of summary.rows){const row=document.createElement('li');row.textContent=text;counts.append(row);}panel.append(counts);
  if(summary.details.length){
   const details=document.createElement('details'),title=document.createElement('summary');title.textContent=`Source-input details · ${summary.details.length} records`;details.append(title);
   details.addEventListener('toggle',()=>{
    if(!details.open){details.replaceChildren(title);return;}
    if(details.childNodes.length>1)return;
    for(const record of summary.details){
     const group=document.createElement('details'),heading=document.createElement('summary');heading.textContent=record.label+' · '+record.cells.join(' / ');group.append(heading);
     group.addEventListener('toggle',()=>{
      if(!group.open){group.replaceChildren(heading);return;}
      if(group.childNodes.length>1)return;
      for(const text of [record.selection,...record.findings,...record.external].filter(Boolean)){const line=document.createElement('p');line.textContent=text;group.append(line);}
     });
     details.append(group);
    }
   });
   panel.append(details);
  }
 }catch(error){const line=document.createElement('p');line.textContent=error.message+' Import status and saved results remain separate.';panel.append(line);}
}

const libraryActions=['use_existing','remove_from_project','clear_cache','retire','restore'];
const libraryCanonical=value=>JSON.stringify(value,(_key,item)=>object(item)?Object.fromEntries(Object.keys(item).sort().map(key=>[key,item[key]])):item);
async function libraryHash(value){return [...new Uint8Array(await crypto.subtle.digest('SHA-256',new TextEncoder().encode(libraryCanonical(value))))].map(v=>v.toString(16).padStart(2,'0')).join('');}
const releaseKeys=['producer_domain','package_id','package_version','archive_sha256','manifest_sha256'];
export function validLibraryRelease(ref){return object(ref)&&Object.keys(ref).length===releaseKeys.length&&releaseKeys.every(key=>typeof ref[key]==='string'&&ref[key])&&['archive_sha256','manifest_sha256'].every(key=>/^[a-f0-9]{64}$/.test(ref[key]));}
export function sharedLibraryCommand(row,action,requestId){
 if(!['inspect','retire','restore'].includes(action)||!validLibraryRelease(row?.release_ref)||!/^[-A-Za-z0-9_]{1,96}$/.test(requestId))throw Error('Choose an exact package release.');
 return {schema_version:'mas-shared-library-command/1.2',request_id:requestId,action,release_ref:structuredClone(row.release_ref)};
}
export async function sharedLibraryOutcome(value,command){
 const exact=value?.schema_version==='mas-shared-library-operation/1.0'&&value.request_id===command.request_id&&value.action===command.action
  &&value.original_command_sha256===await libraryHash(command)&&libraryCanonical(value.release_ref)===libraryCanonical(command.release_ref);
 if(!exact||value.operation_outcome!=='settled')return 'unknown';
 if(value.status==='rejected'&&value.no_operation===true)return 'rejected';
 if(value.status!=='completed'||!object(value.result))return 'unknown';
 if(command.action==='inspect')return value.no_operation===true&&value.result.project_binding_changed===false&&value.result.scientific_calculations===0?'completed':'unknown';
 const ref=value.original_operation_ref;
 return value.no_operation===false&&ref?.owning_store==='original_shared_pool'&&ref.request_id==='library-'+command.request_id
  &&value.result.immutable_data_removed===false&&value.result.historical_references_retained===true?'completed':'unknown';
}
export function libraryCommand(scope,management,row,action,requestId){
 if(!validScope(scope)||management?.schema_version!=='mas-shared-library-management/1.0'||management.project_id!==scope.project_id||!libraryActions.includes(action)||row?.actions?.[action]!==true||!validLibraryRelease(row.release_ref)||!/^[-A-Za-z0-9_]{1,96}$/.test(requestId))throw Error('Read the exact library release and available action before continuing.');
 if(management.actions_endpoint!==BASE+'/library'||management.operation_status_base!==BASE+'/')throw Error('The original library management route is unavailable.');
 if(!Array.isArray(management.libraries)||!management.libraries.some(candidate=>libraryCanonical(candidate.release_ref)===libraryCanonical(row.release_ref)&&candidate.actions?.[action]===true))throw Error('The selected release and action are not in the current library read.');
 return {schema_version:'mas-shared-library-command/1.0',request_id:requestId,project_id:scope.project_id,assessment_session_id:scope.assessment_session_id,action,release_ref:structuredClone(row.release_ref),expected_project_library_binding_ref:structuredClone(management.project_library_binding_ref)};
}
export function libraryPreDispatchProof(value){return object(value)&&((value.http_status===405&&value.detail==='WEB_CONTEXT_ASSETS_METHOD_REFUSED')||(value.http_status===404&&value.detail==='UNIFIED21_SELECTED_ROUTE_REQUIRED'));}
export function libraryLegacyApiRefusal(pending){
 const value=pending?.terminal,command=pending?.command;
 return pending?.forward_attempted===true&&pending.wire_client_forward_attempted!==true&&pending.api_legacy_refusal_attested!==true&&!pending.api_refusal&&!!command&&value?.schema_version==='mas-shared-library-operation/1.0'&&value.status==='rejected'&&value.no_operation===true&&value.retry_authorized===false&&value.operation_outcome==='settled'&&value.owning_store==='original'&&value.reason==='MATERIAL_PIPELINE_SAVED_CANONICAL_BYTES_CHANGED'&&!value.dispatch&&['request_id','project_id','assessment_session_id','action'].every(key=>value[key]===command[key])&&libraryCanonical(value.release_ref)===libraryCanonical(command.release_ref)&&JSON.stringify(command)!==libraryCanonical(command);
}
async function libraryApiProof(value,command){
 const exact=value?.schema_version==='mas-shared-library-operation/1.0'&&value.status==='rejected'&&value.no_operation===true&&value.retry_authorized===false&&value.operation_outcome==='settled'&&value.owning_store==='original'&&value.reason==='MATERIAL_PIPELINE_SAVED_CANONICAL_BYTES_CHANGED'&&['request_id','project_id','assessment_session_id','action'].every(key=>value[key]===command[key])&&libraryCanonical(value.release_ref)===libraryCanonical(command.release_ref)&&value.original_command_sha256===await libraryHash(command);
 if(!exact)return false;
 const dispatch=value.dispatch;
 if(dispatch?.schema_version!=='mas-library-api-dispatch/1.0'||dispatch.phase!=='before_owner_forward'||dispatch.owner_forwarded!==false||dispatch.route!==BASE+'/library'||dispatch.original_command_sha256!==value.original_command_sha256)return false;
 const wire=[...new Uint8Array(await crypto.subtle.digest('SHA-256',new TextEncoder().encode(JSON.stringify(command))))].map(value=>value.toString(16).padStart(2,'0')).join('');
 return dispatch.wire_sha256===wire;
}
export function createLibraryManagementClient({request,persist,remove,scope}){
 let pending=null;
 const hold=value=>{persist(value);pending=value;};
 function envelope(action){return {...pending.continuation,operation:'pipeline_library_manage',command:pending.command,action};}
 async function ownerContinuation(){
  const owner=await request('/api/material-pipeline/library');
  if(owner?.schema_version!=='mas-canonical-binding-read-owner/1.0'||owner.status!=='available'||owner.assessment_scope?.project_id!==scope.project_id||owner.assessment_scope?.assessment_session_id!==scope.assessment_session_id||!Number.isSafeInteger(owner.owner_pid)||owner.owner_pid<=0||!/^[a-f0-9]{32}$/.test(owner.transport_instance_id??''))throw Error('The exact original library Owner is unavailable. No action was submitted.');
  return {expected_owner_pid:owner.owner_pid,expected_owner_session_id:owner.transport_instance_id};
 }
 async function submitOriginal(){
  const command=pending.command;
  // Clear pre-dispatch permission before sending. A lost/unknown reply never
  // leaves permission to submit again, even after reload.
  hold({...pending,web_refusal:null,api_refusal:null,terminal:undefined,prior_api_refusal:pending.api_refusal??pending.prior_api_refusal,wire_client_forward_attempted:true,forward_attempted:true});
  try{return consume(await request(BASE+'/library',{method:'POST',body:command}));}
  catch(error){
   if(libraryPreDispatchProof(error.web_pre_dispatch_refusal))hold({...pending,web_refusal:{...error.web_pre_dispatch_refusal,source:'same_submission_http_response',original_command_sha256:await libraryHash(command)}});
   throw error;
  }
 }

 async function consume(value){
  const command=pending.command;
  const exact=value?.schema_version==='mas-shared-library-operation/1.0'&&value.owning_store==='original'&&value.retry_authorized===false&&value.operation_outcome==='settled'&&value.request_id===command.request_id&&value.project_id===command.project_id&&value.assessment_session_id===command.assessment_session_id&&value.action===command.action&&libraryCanonical(value.release_ref)===libraryCanonical(command.release_ref)&&value.original_command_sha256===await libraryHash(command);
  const terminal=exact&&(value.status==='completed'&&value.no_operation===false&&object(value.original_operation_ref)||value.status==='rejected'&&value.no_operation===true);
  if(value?.status==='pending'&&value.request_id===command.request_id&&value.retry_authorized===false
     &&value.reason==='ORIGINAL_OWNER_OPERATION_CONTINUES_DO_NOT_RESUBMIT')return {result:value,outcome:'pending',pending};
  if(!terminal)return {result:value,outcome:'unknown',pending};
  if(await libraryApiProof(value,command)){
   hold({...pending,terminal:value,api_refusal:{source:'exact_received_API_dispatch_state',original_command_sha256:value.original_command_sha256,receipt:structuredClone(value)}});
   return {result:value,outcome:'not_forwarded',pending};
  }
  hold({...pending,terminal:value});
  try{
   const ack=await request(BASE+'/library/operation',{method:'POST',body:envelope('release'),includeStatus:true});
   if(ack.http_status!==200||ack.value?.status!=='released'||ack.value.request_id!==command.request_id)throw Error('The original operation consumption acknowledgment is unconfirmed.');
   remove();pending=null;
   return {result:value,outcome:value.status,pending:null,release_acknowledged:true};
  }catch(error){return {result:value,outcome:value.status,pending,release_acknowledged:false,cleanup_reason:error.message};}
 }
 return {get pending(){return pending;},restore(value){
  if(value?.command?.schema_version==='mas-shared-library-command/1.0'&&value.command.project_id===scope.project_id&&value.command.assessment_session_id===scope.assessment_session_id&&validLibraryRelease(value.command.release_ref)&&Number.isSafeInteger(value.continuation?.expected_owner_pid)&&/^[a-f0-9]{32}$/.test(value.continuation?.expected_owner_session_id??''))pending=value;
 },async run(management,row,action){
  if(pending)throw Error('Read the retained original library operation before another action.');
  const command=libraryCommand(scope,management,row,action,crypto.randomUUID().replaceAll('-',''));
  const continuation=await ownerContinuation();
  hold({command,continuation});
  return submitOriginal();
 },async confirmObservedWebRefusal(){
  if(!pending||pending.terminal||pending.web_refusal||pending.forward_attempted!==undefined)throw Error('Legacy Web refusal confirmation is unavailable after a current-client forward attempt. Read the retained original operation.');
  hold({...pending,web_refusal:{http_status:405,detail:'WEB_CONTEXT_ASSETS_METHOD_REFUSED',source:'explicit_user_observed_original_submission',original_command_sha256:await libraryHash(pending.command)}});
 },async confirmObservedApiValidationRefusal(){
  if(!libraryLegacyApiRefusal(pending)||pending.terminal.original_command_sha256!==await libraryHash(pending.command))throw Error('The exact original pre-Owner API validation rejection is required; unknown Owner outcomes cannot be retried.');
  hold({...pending,api_legacy_refusal_attested:true,api_refusal:{source:'explicit_legacy_API_validation_receipt_confirmation',original_command_sha256:pending.terminal.original_command_sha256,receipt:structuredClone(pending.terminal)}});
 },async continueUnforwarded(){
  const api=pending?.api_refusal;
  const apiAllowed=!!api&&api.original_command_sha256===await libraryHash(pending.command)&&api.receipt?.original_command_sha256===api.original_command_sha256&&(api.source==='explicit_legacy_API_validation_receipt_confirmation'&&pending.api_legacy_refusal_attested===true&&libraryLegacyApiRefusal({...pending,api_refusal:null,api_legacy_refusal_attested:false})&&libraryCanonical(api.receipt)===libraryCanonical(pending.terminal)||api.source==='exact_received_API_dispatch_state'&&await libraryApiProof(api.receipt,pending.command));
  const webAllowed=!!pending&&!pending.terminal&&libraryPreDispatchProof(pending.web_refusal)&&pending.web_refusal.original_command_sha256===await libraryHash(pending.command);
  if(!pending||!apiAllowed&&!webAllowed)throw Error('A proven refusal before forwarding is required. Unknown Owner operations cannot be resubmitted.');
  const continuation=await ownerContinuation();
  hold({...pending,continuation});
  return submitOriginal();
 },async status(){
  if(!pending)throw Error('No original library operation is pending.');
  if(pending.terminal)return consume(pending.terminal);
  return consume(await request(BASE+'/library/operation',{method:'POST',body:envelope('read')}));
 }};
}
export function mountMaterialLibrary(document,{onAvailability=()=>{},getCatalogue=()=>null,onProjectSelection=()=>{},desktopRequest=null,installationId=null}={}){
 const $=id=>document.getElementById(id),form=$('material-package-form');
 let scope=null,legacyClient=null,busy=false,capabilities=null,managementClient=null,rosterClient=null,rosterProof=null,rosterRows=[],rosterLimit=50,capabilityRead=null,rosterObservation=null,kind='materials';
 const request=async(path,{method='GET',body,includeStatus=false}={})=>{
  const response=desktopRequest?await desktopRequest({path,method,body}):await fetch(path,{method,headers:{Accept:'application/json',...(body===undefined?{}:{'Content-Type':'application/json'})},body:body===undefined?undefined:JSON.stringify(body),cache:'no-store',credentials:'same-origin',redirect:'error'});
  if(path==='/api/material-pipeline/library'&&method==='POST'&&response.status===410){const value=await response.json(),error=Error(value.reason??value.message??'The original material read is unavailable.');error.original_read_expired=value.status==='unavailable'&&['CANONICAL_BINDING_READ_OWNER_EXPIRED_EXPLICIT_FRESH_OPERATION_REQUIRED','CANONICAL_BINDING_READ_NOT_RETAINED_EXPLICIT_FRESH_OPERATION_REQUIRED','CANONICAL_BINDING_READ_DISPOSED_EXPLICIT_FRESH_OPERATION_REQUIRED'].includes(value.reason);throw error;}
  const value=await readMaterialResponse(response);return includeStatus?{http_status:response.status,value}:value;
 };
 const storage=installationId?localStorage:sessionStorage,keySuffix=installationId?':'+installationId:'';
 const sharedKey='mas.shared-library.import.v1'+keySuffix,sharedClient=createMaterialPackageClient({request,shared:true,
  persist:value=>storage.setItem(sharedKey,JSON.stringify(value)),remove:()=>storage.removeItem(sharedKey)});
 try{sharedClient.restore(JSON.parse(storage.getItem(sharedKey)??'null'));}catch(error){$('material-import-status').textContent=error.message;}
 const currentClient=()=>legacyClient?.pending?legacyClient:sharedClient;
 const sharedActionKey='mas.shared-library.action.v1'+keySuffix;let sharedAction=null;
 try{const saved=JSON.parse(storage.getItem(sharedActionKey)??'null');if(saved?.schema_version==='mas-shared-library-command/1.2'&&['retire','restore'].includes(saved.action)&&validLibraryRelease(saved.release_ref)&&/^[-A-Za-z0-9_]{1,96}$/.test(saved.request_id))sharedAction=saved;}catch(error){$('library-operation-status').textContent=error.message;}
 const rosterNode=(tag,text,parent,className)=>{const node=document.createElement(tag);if(text!==undefined)node.textContent=text;if(className)node.className=className;parent?.append(node);return node;};
 const slotName=id=>getCatalogue()?.material_slots?.find(row=>row.slot_id===id)?.display_name??id.replaceAll('_',' ');
 function rosterControls(){const pending=Boolean(rosterClient?.pending);$('read-material-roster').disabled=busy||!validScope(scope)||!pending&&selectedLibrary()?.project_status!=='in_use';$('read-material-roster').textContent=rosterObservation?'Reading materials…':pending?'Reconnect material read':'Read materials';for(const id of ['material-search','material-slot-filter','material-binding-filter'])$(id).disabled=!rosterProof;}
 function renderRoster(){
  const filters={search:$('material-search').value,slot:$('material-slot-filter').value,binding:$('material-binding-filter').value},rows=filterMaterialRoster(rosterRows,filters),target=$('material-roster-rows');target.replaceChildren();
  $('material-roster-count').textContent=rosterProof?`${Math.min(rows.length,rosterLimit)} of ${rows.length} matching materials · ${rosterRows.length} in this version`:'No materials read.';
  let coverage=$('material-slot-coverage');if(!coverage){coverage=rosterNode('details');coverage.id='material-slot-coverage';$('material-roster-count').after(coverage);}coverage.replaceChildren();coverage.hidden=!rosterProof;
  if(rosterProof){const slots=materialSlotCoverage(rosterProof,getCatalogue());rosterNode('summary',`${slots.filter(slot=>slot.materials>0).length} of ${slots.length} Sub-Components contain imported materials`,coverage);rosterNode('p','Library coverage describes declared applications; it does not establish model support or assessment eligibility.',coverage);const list=rosterNode('ul',undefined,coverage);for(const slot of slots)rosterNode('li',`${slot.label}: ${slot.materials} materials · ${slot.state}`,list);}
  if(!rows.length){const tr=rosterNode('tr',undefined,target),td=rosterNode('td',rosterProof?'No matching materials. Clear the search or filters.':'Read an adopted library version to inspect its materials.',tr);td.colSpan=6;}
  for(const row of rows.slice(0,rosterLimit)){const tr=rosterNode('tr',undefined,target),identity=rosterNode('td',undefined,tr);rosterNode('strong',row.name,identity);rosterNode('small',row.id,identity);rosterNode('td',row.version,tr);rosterNode('td',row.slots.map(slotName).join(', ')||'Unknown',tr);rosterNode('td',row.thickness,tr,'num');rosterNode('td',row.binding==='available'?'Available':'Gap',tr);const actions=rosterNode('td',undefined,tr),button=rosterNode('button','Details',actions);button.type='button';button.setAttribute('aria-label','Source facts for '+row.id+' version '+row.version);button.addEventListener('click',()=>{for(const peer of target.children)peer.setAttribute('aria-selected',String(peer===tr));renderMaterialRecord(row);});}
  $('material-roster-more').hidden=rows.length<=rosterLimit;
  $('material-record-detail').hidden=true;
 }
 function renderMaterialRecord(row){const root=$('material-record-detail');root.hidden=false;root.replaceChildren();rosterNode('h3',row.name,root);const dl=rosterNode('dl',undefined,root),fact=(label,value)=>{rosterNode('dt',label,dl);rosterNode('dd',value,dl);},supplied=value=>object(value)&&(value.value!==null&&value.value!==undefined||['ambiguous','not_applicable','not_declared','not_required','explicitly_absent'].includes(value.status)||value.status==='unknown'&&value.reason_codes?.length),shown=value=>value?.status==='available'&&value.value!==null&&value.value!==undefined?String(value.value):({ambiguous:'Unknown (multiple declarations)',not_applicable:'Not applicable',not_declared:'Not declared',not_required:'Not required',explicitly_absent:'Explicitly absent'})[value?.status]??'Unknown';let omitted=false;
  fact('Permanent ID',row.id);fact('Record version',row.version);fact('Sub-Component',row.slots.map(slotName).join(', ')||'Unknown');fact('Registered thickness',row.thickness);fact('Source binding',row.binding==='available'?'Available · assessment eligibility is checked separately':'Gap · inspect the declared application');
  const maturity=[...new Set(row.profiles.map(p=>p.evidence_maturity).filter(Boolean))];fact('Evidence',maturity.map(value=>value==='user_provided'?'User-provided · not independently verified':value.replaceAll('_',' ')).join('; ')||'Unknown');
  rosterNode('h4','Source capability',root);const reports=new Map(row.profiles.filter(profile=>profile.source_input_capabilities).map(profile=>[libraryCanonical(profile.source_input_capabilities),profile.source_input_capabilities]));if(reports.size){for(const report of reports.values())appendCapabilityView(document,root,report,slotName);}else appendCapabilityView(document,root,null,slotName);
  const datasets=new Map();for(const metadata of row.metadata)for(const dataset of metadata.environment_datasets??[])datasets.set(libraryCanonical(dataset),dataset);for(const profile of row.profiles)for(const dataset of profile.reference_environment_datasets??[])datasets.set(libraryCanonical(dataset),dataset);
  rosterNode('h4','Environmental source',root);const env=rosterNode('dl',undefined,root);if(!datasets.size){rosterNode('dt','Dataset',env);rosterNode('dd','Unknown',env);}for(const dataset of datasets.values())for(const [label,key]of [['Dataset UUID','dataset_uuid'],['Dataset version','dataset_version'],['Declared unit','declared_unit']]){if(!supplied(dataset[key])){omitted=true;continue;}rosterNode('dt',label,env);rosterNode('dd',shown(dataset[key]),env);}
  const facts=rosterNode('dl'),seen=new Set();for(const metadata of row.metadata){for(const spec of [{label:'Service billing unit',...(metadata.declared_unit??{})},...(metadata.specifications??[])]){if(!supplied(spec)){omitted=true;continue;}const key=libraryCanonical(spec);if(seen.has(key))continue;seen.add(key);rosterNode('dt',spec.label,facts);rosterNode('dd',shown(spec)+(spec.status==='available'&&spec.unit?' '+spec.unit:''),facts);}for(const description of metadata.source_descriptions??[])rosterNode('p',description,root);}
  if(facts.children.length){rosterNode('h4','Declared material facts',root);root.append(facts);}if(omitted||!row.metadata.length)rosterNode('p','Additional optional facts are not projected by this library view.',root,'muted');
  const gaps=[...new Set(row.uses.map(use=>use.native_binding_unavailable_reason).filter(Boolean))];for(const gap of gaps)rosterNode('p',gap.replaceAll('_',' ').toLowerCase(),root,'reason-text');
  const evidence=rosterNode('details',undefined,root);rosterNode('summary','Exact source references & applications',evidence);rosterNode('pre',JSON.stringify({record_ref:row.record_ref,profiles:row.profiles,query:rosterProof?.query,assessment_scope:rosterProof?.assessment_scope},null,2),evidence);
 }
 async function readRoster(){
  if(rosterObservation||!rosterClient)return;
  const activeScope=scope,reader=rosterClient,release=selectedLibrary()?.release_ref,token=new AbortController();
  rosterObservation=token;busy=true;controls();
  const active=()=>scope===activeScope&&rosterObservation===token&&!token.signal.aborted;
  $('material-roster-status').textContent='Reading materials from the selected library…';
  let displayed=null;
  try{
   await observeMaterialRoster(reader,release,{signal:token.signal,active,onUpdate:result=>{
    if(!active())return;
    if(result.status==='pending'){$('material-roster-status').textContent='Reading materials · waiting for the original service';return;}
    if(result.view!==displayed){displayed=result.view;
rosterProof=result.view;rosterRows=materialRosterRows(rosterProof);rosterLimit=50;const select=$('material-slot-filter'),previous=select.value;select.replaceChildren();const blank=rosterNode('option','All Sub-Components',select);blank.value='';for(const id of [...new Set([...(getCatalogue()?.material_slots??[]).map(slot=>slot.slot_id),...rosterRows.flatMap(row=>row.slots)])]){const option=rosterNode('option',slotName(id),select);option.value=id;}select.value=[...select.options].some(option=>option.value===previous)?previous:'';renderRoster();$('material-roster-status').textContent=result.release_pending?'Materials received · finishing the original read…':`Library version ${rosterProof.query.package_ref.package_version} · source facts, not assessment results.`;
    }else if(!result.release_pending){$('material-roster-status').textContent=`Library version ${result.view.query.package_ref.package_version} · source facts, not assessment results.`;}
   }});
  }catch(error){if(active())$('material-roster-status').textContent=(error.public_message??error.message)+(reader.pending?' Reconnect to observe the same retained read.':'');}
  finally{if(rosterObservation===token){rosterObservation=null;busy=false;controls();}}
 }
 function stopRosterObservation(){if(rosterObservation){rosterObservation.abort();rosterObservation=null;busy=false;}}
 globalThis.window?.addEventListener('pagehide',stopRosterObservation);
 globalThis.window?.addEventListener('pageshow',()=>{if(rosterClient?.pending)void readRoster();});
 $('read-material-roster').addEventListener('click',()=>{if(!$('read-material-roster').disabled)return readRoster();});
 for(const id of ['material-search','material-slot-filter','material-binding-filter'])$(id).addEventListener(id==='material-search'?'input':'change',()=>{rosterLimit=50;renderRoster();});
 $('material-roster-more').addEventListener('click',()=>{rosterLimit+=50;renderRoster();});

 const key=value=>'mas.material-library.pending.v1:'+JSON.stringify([value.project_id,value.assessment_session_id]);
 function controls(){
  const pending=Boolean(currentClient().pending),ready=capabilities?.import_available===true;
  $('material-package').disabled=busy||pending||!ready;
  $('choose-material-package').disabled=$('material-package').disabled||capabilities?.import_available!==true;$('open-materials-import').disabled=$('choose-material-package').disabled;
  $('material-package-selection').textContent=$('material-package').files[0]?.name??'No file selected';
  $('import-material-package').disabled=busy||pending||!ready||capabilities?.import_available!==true||!$('material-package').files.length;
  $('read-material-import').disabled=busy||!pending;$('recover-material-import').disabled=busy||!pending;
  $('material-original-operation').disabled=busy||pending||!ready;
  $('select-material-operation').disabled=busy||pending||!$('material-original-operation').value;
  form.setAttribute('aria-busy',String(busy));
  managementControls();rosterControls();if(pending)$('material-import-details').open=true;
 }
 const managementKey=value=>'mas.material-library.management.v1:'+JSON.stringify([value.project_id,value.assessment_session_id]);
 const management=()=>capabilities?.library_management;
 const availableRows=()=>Array.isArray(management()?.libraries)?management().libraries.filter(row=>validLibraryRelease(row.release_ref)):[];
 const rowKind=row=>row.package_kind??'materials';
 const releaseName=row=>packageDisplayName(rowKind(row),row.release_ref,row.display_name??null);
 const releaseLabel=row=>packageReleaseLabel(row,availableRows());
 function managementEvidence(result){$('library-management-evidence').textContent=JSON.stringify({command:managementClient?.pending?.command,continuation:managementClient?.pending?.continuation,web_refusal:managementClient?.pending?.web_refusal,forward_attempted:managementClient?.pending?.forward_attempted,api_refusal:managementClient?.pending?.api_refusal,prior_api_refusal:managementClient?.pending?.prior_api_refusal,api_legacy_refusal_attested:managementClient?.pending?.api_legacy_refusal_attested,wire_client_forward_attempted:managementClient?.pending?.wire_client_forward_attempted,result:result??managementClient?.pending?.terminal},null,2);}

 const selectedLibrary=()=>management()?.libraries?.find(row=>libraryCanonical(row.release_ref)===$('library-release').value);
 function managementControls(){
  const ready=management()?.schema_version==='mas-shared-library-management/1.0';
  const pending=Boolean(managementClient?.pending),blocked=busy||pending||Boolean(sharedAction)||Boolean(currentClient().pending)||Boolean(rosterClient?.pending)||!ready;
  if(pending)$('library-maintenance').open=true;
  $('library-release').disabled=blocked;
  $('query-library-package').disabled=busy||!selectedLibrary();
  for(const action of libraryActions)$('library-'+action).disabled=blocked||(!['retire','restore'].includes(action)&&!managementClient)||selectedLibrary()?.actions?.[action]!==true;
  for(const item of $('project-library-choices').querySelectorAll('select,button')){
   if(item.tagName==='SELECT')item.disabled=blocked;
   else{const select=item.closest('.project-library-row').querySelector('select');
    const selected=availableRows().find(row=>item.dataset.libraryAction==='remove_from_project'
      ?rowKind(row)===select.dataset.kind&&row.project_status==='in_use'
      :libraryCanonical(row.release_ref)===select.value);
    item.disabled=blocked||!managementClient||selected?.actions?.[item.dataset.libraryAction]!==true;}
  }
  $('library-read-operation').disabled=busy||!pending&&!sharedAction;
  if(sharedAction)$('library-maintenance').open=true;
  $('project-library-read-operation').hidden=!pending||!scope;
  $('project-library-read-operation').disabled=busy;
  const refused=libraryPreDispatchProof(managementClient?.pending?.web_refusal)||Boolean(managementClient?.pending?.api_refusal),legacyApi=libraryLegacyApiRefusal(managementClient?.pending);
  $('library-confirm-web-refusal').hidden=!legacyApi&&(!pending||refused||Boolean(managementClient?.pending?.terminal)||managementClient?.pending?.forward_attempted!==undefined);
  $('library-confirm-web-refusal').textContent=legacyApi?'Confirm original API validation refusal':'Confirm original Web refusal';
  $('library-confirm-web-refusal').disabled=busy||!pending||!legacyApi&&managementClient?.pending?.forward_attempted!==undefined;
  $('library-continue-unforwarded').hidden=!pending||!refused;
  $('library-continue-unforwarded').disabled=busy||!pending||!refused;

 }
 function renderManagement(){
  const selector=$('library-release'),previous=selector.value,placeholder=document.createElement('option');placeholder.value='';placeholder.textContent='Choose an exact library release';selector.replaceChildren(placeholder);
  const rows=availableRows(),selectedRows=rows.filter(row=>rowKind(row)===kind);
  for(const row of selectedRows){const option=rosterNode('option',releaseLabel(row),selector);option.value=libraryCanonical(row.release_ref);}
  selector.value=[...selector.options].some(option=>option.value===previous)?previous:'';
  $('library-selection-status').textContent=managementClient?.pending?'Read the retained library operation.':selectedRows.length?'Choose a version to inspect.':'No versions available. Choose a ZIP to import.';
  const adopted=selectedRows.find(row=>row.project_status==='in_use');
  $('library-current').textContent=adopted?`In project · ${releaseName(adopted)}`:'';
  $('library-current').hidden=!adopted;
  renderProjectSelections(rows);
  managementControls();rosterControls();
 }
 function renderProjectSelections(rows){
  const root=$('project-library-choices');
  const drafts=Object.fromEntries([...root.querySelectorAll('select')].map(select=>[select.dataset.kind,select.value]));
  root.replaceChildren();$('project-library-selections').hidden=false;
  if(!scope){rosterNode('p','Open or create a project to select package versions. Shared packages are available in Materials.',root,'muted');return;}
  for(const [id,label] of Object.entries(PACKAGE_LABELS)){
   const row=rosterNode('div',undefined,root,'project-library-row'),selectId=`project-release-${id}`;
   rosterNode('label',label,row).htmlFor=selectId;
   const select=rosterNode('select',undefined,row);select.id=selectId;select.dataset.kind=id;
   rosterNode('option','Choose an exact package version',select).value='';
   const matching=rows.filter(value=>rowKind(value)===id&&(value.actions?.use_existing===true||value.project_status==='in_use'));
   for(const item of matching)rosterNode('option',releaseLabel(item),select).value=libraryCanonical(item.release_ref);
   const adopted=matching.find(item=>item.project_status==='in_use'),draft=drafts[id];
   select.value=[...select.options].some(option=>option.value===draft)?draft:adopted?libraryCanonical(adopted.release_ref):'';
   const currentKey=adopted?libraryCanonical(adopted.release_ref):'';
   const use=rosterNode('button','Use version',row);use.type='button';use.dataset.libraryAction='use_existing';
   use.addEventListener('click',()=>void managementAct('use_existing',matching.find(item=>libraryCanonical(item.release_ref)===select.value)));
   const selection=rosterNode('span',undefined,row,'project-package-state');
   selection.setAttribute('aria-live','polite');
   const selectedStatus=()=>{
    const draft=Boolean(select.value&&select.value!==currentKey);
    use.hidden=!draft;
    const count=Number.isSafeInteger(adopted?.service_use_count)?
     adopted.price_record_count+' price records · '+adopted.service_use_count+' conditional rules':
     adopted?.record_count+' records';
    selection.textContent=draft?(adopted?'Selected for change · '+releaseName(adopted)+' in use':'Selected for use'):
     adopted?'In use · '+count:'No version selected';
   };
   select.addEventListener('change',()=>{selectedStatus();managementControls();});selectedStatus();
   const source=rosterNode('details',undefined,row,'project-package-source');rosterNode('summary','Package details',source);
   if(adopted){
    const detach=rosterNode('button','Detach active version',source);detach.type='button';detach.dataset.libraryAction='remove_from_project';
    detach.addEventListener('click',()=>void managementAct('remove_from_project',adopted));
   }
   const showSource=()=>{if(!source.open)return;const item=matching.find(value=>libraryCanonical(value.release_ref)===select.value);
    let content=source.querySelector('pre');if(!content)content=rosterNode('pre',undefined,source);
    content.textContent=item?JSON.stringify({release_ref:item.release_ref,record_count:item.record_count,
     ...(item.filename?{original_filename:item.filename}:{}),recommended_filename:packageZipName(id,item.release_ref,item.display_name??null)},null,2):'Choose a package version to inspect its source.';};
   source.addEventListener('toggle',showSource);select.addEventListener('change',showSource);
  }
 }
 function showManagementStatus(message){
  $('library-operation-status').textContent=message;
  if(scope)$('project-library-selection-status').textContent=message;
 }
 async function managementAct(action,row=selectedLibrary()){
  if(busy)return;const activeScope=scope,manager=managementClient;
  if(!manager)return;
  busy=true;controls();
  showManagementStatus(action===null?'Reading the retained package action…':action==='continue_unforwarded'?'Continuing the retained package action…':'Saving package selection…');
  try{
   const observed=action===null?await manager.status():action==='continue_unforwarded'?await manager.continueUnforwarded():await manager.run(management(),row,action);
   if(scope!==activeScope)return;
   const message=observed.outcome==='not_forwarded'?'The API rejected this exact request before Owner forwarding. Continue only this same unforwarded command after the software correction.':observed.outcome==='completed'?'Package selection saved. Review applicable inputs, then run assessment explicitly.':observed.outcome==='rejected'?`The original action was rejected: ${observed.result.reason??'Review the evidence.'}`:observed.outcome==='pending'?'The original package action is still running. Read this retained operation for an update.':'The original outcome remains unconfirmed. Read this retained operation.';
   showManagementStatus(message+(observed.release_acknowledged===false?' Consumption acknowledgment is unconfirmed. Read the retained operation to acknowledge it.':''));
   $('library-management-evidence').textContent=JSON.stringify({command:manager.pending?.command,result:observed.result,release_acknowledged:observed.release_acknowledged,cleanup_reason:observed.cleanup_reason},null,2);
   if(observed.outcome==='completed'||observed.outcome==='rejected'){const next=await request(BASE+'/capabilities');if(scope!==activeScope)return;capabilities=next;renderManagement();
    if(observed.outcome==='completed'&&['use_existing','remove_from_project'].includes(observed.result.action))void onProjectSelection();}
  }catch(error){if(scope!==activeScope)return;showManagementStatus(error.message+(managementClient?.pending?.web_refusal?' The original command was refused by Web before forwarding. Continue only this exact unforwarded command.':managementClient?.pending?' The original command is retained; read its status.':''));managementEvidence({message:error.message});}
  finally{busy=false;controls();}
 }
 $('library-release').addEventListener('change',()=>{managementControls();rosterProof=null;rosterRows=[];$('library-package-details').hidden=true;$('material-roster-status').textContent='Read this adopted library version to inspect its materials.';renderRoster();rosterControls();});
 function renderPackage(row,value){
  const root=$('library-package-details');root.hidden=false;root.replaceChildren();
  rosterNode('h3',releaseName(row),root).style.overflowWrap='anywhere';
  const details=rosterNode('dl',undefined,root,'key-values');
  for(const [label,value] of [['Package ID',row.release_ref.package_id],['Version',row.release_ref.package_version],['Records',row.record_count],['Availability',row.status==='retired'?'Retired':'Available'],['Recommended ZIP name',packageZipName(rowKind(row),row.release_ref,row.display_name??null)??'Use the original filename'],...(row.filename?[['Original filename',row.filename]]:[])]){
   rosterNode('dt',label,details);rosterNode('dd',String(value),details);
  }
  if(Array.isArray(value?.record_refs)&&value.record_refs.length){
   const records=rosterNode('details',undefined,root);rosterNode('summary',`${value.record_refs.length} package records`,records);
   const render=()=>{if(!records.open||records.querySelector('ul'))return;const list=rosterNode('ul',undefined,records);
    for(const ref of value.record_refs)rosterNode('li',`${ref.permanent_id??ref.service_id??ref.kit_id??ref.record_id} · ${ref.record_version??ref.service_version??ref.kit_version??''}`,list);};
   records.addEventListener('toggle',render);
  }
  const evidence=rosterNode('details',undefined,root);rosterNode('summary','Package identity and source evidence',evidence);rosterNode('pre',JSON.stringify(row.release_ref,null,2),evidence);
 }
 async function sharedManagement(action){
  if(busy)return;
  const row=selectedLibrary(),status=$('library-operation-status');
  if(action!==null&&!row)return;
  if(action==='retire'&&!window.confirm(`Remove ${releaseName(row)} from available packages? Saved references are kept.`))return;
  busy=true;controls();
  try{
   const command=action===null?sharedAction:sharedLibraryCommand(row,action,crypto.randomUUID().replaceAll('-',''));
   if(action&&action!=='inspect'){storage.setItem(sharedActionKey,JSON.stringify(command));sharedAction=command;}
   const value=action===null?await request(BASE+'/library/operation',{method:'POST',body:{schema_version:'mas-shared-library-operation-read/1.2',action:'read',command}}):await request(BASE+'/library',{method:'POST',body:command});
   const outcome=await sharedLibraryOutcome(value,command);
   if(command.action==='inspect'){
    if(outcome==='completed'){if(selectedLibrary()===row)renderPackage(row,value.result);status.textContent='';}
    else status.textContent=value.reason??'The exact package read is unavailable.';
    return;
   }
   $('library-management-evidence').textContent=JSON.stringify({command,result:value},null,2);
   if(outcome==='unknown'){status.textContent='The original package action is unconfirmed. Read its status.';return;}
   storage.removeItem(sharedActionKey);sharedAction=null;
   status.textContent=outcome==='completed'?(command.action==='retire'?'Package removed from availability.':'Package restored.'):value.reason??'The package action was refused.';
   await api.setProject(scope);
  }catch(error){status.textContent=error.message+(sharedAction?' Read the retained package action before continuing.':'');}
  finally{busy=false;controls();}
 }
 $('query-library-package').addEventListener('click',()=>void sharedManagement('inspect'));
 const tabs=[...$('package-kind-tabs').querySelectorAll('[data-package-kind]')];
 function selectKind(tab,focus=false){
  kind=tab.dataset.packageKind;
  for(const item of tabs){item.setAttribute('aria-selected',String(item===tab));item.tabIndex=item===tab?0:-1;}
  $('package-kind-panel').setAttribute('aria-labelledby',tab.id);$('library-package-details').hidden=true;
  $('material-roster-panel').hidden=kind!=='materials'||!scope;$('material-revit-help').hidden=kind!=='materials';
  $('material-package').value='';$('material-package-selection').textContent='No file selected';
  renderManagement();controls();if(focus)tab.focus();
 }
 for(const tab of tabs)tab.addEventListener('click',()=>selectKind(tab));
 $('package-kind-tabs').addEventListener('keydown',event=>{
  const index=tabs.indexOf(event.target);if(index<0)return;
  const next=event.key==='ArrowRight'?(index+1)%tabs.length:event.key==='ArrowLeft'?(index+tabs.length-1)%tabs.length:event.key==='Home'?0:event.key==='End'?tabs.length-1:null;
  if(next!==null){event.preventDefault();selectKind(tabs[next],true);}
 });
 for(const action of libraryActions)$('library-'+action).addEventListener('click',()=>{if(!$('library-'+action).disabled)void (['retire','restore'].includes(action)?sharedManagement(action):managementAct(action));});
 $('library-read-operation').addEventListener('click',()=>void (sharedAction?sharedManagement(null):managementAct(null)));
 $('project-library-read-operation').addEventListener('click',()=>void managementAct(null));
 $('library-continue-unforwarded').addEventListener('click',()=>void managementAct('continue_unforwarded'));
 $('library-confirm-web-refusal').addEventListener('click',async()=>{
  const legacyApi=libraryLegacyApiRefusal(managementClient?.pending);
  if(busy||!managementClient?.pending||!legacyApi&&(managementClient.pending.web_refusal||managementClient.pending.forward_attempted!==undefined))return;
  managementEvidence();
  const accepted=window.confirm(legacyApi?'Confirm the retained ORIGINAL submission was rejected before Owner forwarding by the old API request parser: MATERIAL_PIPELINE_SAVED_CANONICAL_BYTES_CHANGED, rejected, no_operation=true. This is not permission to retry a timeout, Owner unknown, or failed status read. The exact receipt and command hash remain in evidence. Confirmation sends nothing; only Continue submits the same command once.':'Confirm only if you directly observed the ORIGINAL action submission return HTTP 405 WEB_CONTEXT_ASSETS_METHOD_REFUSED before it reached the API. Do not confirm a timeout, network failure, Owner error, or a failed status read. This preserves the exact command and request ID; it does not submit it.');
  if(!accepted)return;
  busy=true;controls();try{if(legacyApi)await managementClient.confirmObservedApiValidationRefusal();else await managementClient.confirmObservedWebRefusal();$('library-operation-status').textContent='The original pre-forward refusal is recorded. No command has been submitted. Continue exact unforwarded command when ready.';managementEvidence();}catch(error){$('library-operation-status').textContent=error.message;}finally{busy=false;controls();}
 });

 function show(observed){
  const value=observed.result;
  if(observed.outcome==='registered'&&(value.package_kind??'materials')==='materials')onAvailability({hasReusableLibrary:true});
  const importedKind=value.package_kind??'materials',importedName=packageDisplayName(importedKind,value.package);
  $('material-import-status').textContent=observed.outcome==='registered'?`${importedName??PACKAGE_LABELS[importedKind]+' package'} imported. Select the version in Project & Data to use it.`:observed.outcome==='rejected'?`The original import was refused: ${value.reason??value.message??'Review the package evidence.'}`:`Original import ${value.status??'unknown'}. Read status or recover this request.`;
  renderMaterialImportDetails(document,value);if(observed.outcome==='rejected'||value.validation_findings?.length)$('material-import-details').open=true;
  $('material-validation-findings').replaceChildren(...validationFindings(value).map(text=>{const item=document.createElement('li');item.textContent=text;return item;}));
  const rows=[['Package format',value.format_status],['Registration',value.registration_status],['Shared pool import',value.shared_import_status],['Project binding',value.project_binding_status]];
  $('material-import-progress').replaceChildren(...rows.map(([label,status])=>{const item=document.createElement('li');item.textContent=`${label}: ${status??'Unknown'}`;return item;}));
 }
 async function act(operation){if(busy)return;busy=true;controls();try{const observed=await operation();show(observed);if(observed.outcome==='registered')await api.setProject(scope);}catch(error){$('material-import-status').textContent=error.message+(currentClient().pending?' The original outcome is unconfirmed; read or recover this same request.':'');}finally{busy=false;controls();}}
 form.addEventListener('submit',event=>{event.preventDefault();if(!$('import-material-package').disabled)void act(()=>sharedClient.upload($('material-package').files[0],kind));});
 $('material-package').addEventListener('change',controls);
 $('choose-material-package').addEventListener('click',()=>$('material-package').click());
 $('read-material-import').addEventListener('click',()=>void act(()=>currentClient().status()));
 $('recover-material-import').addEventListener('click',()=>void act(()=>currentClient().recover()));
 $('material-original-operation').addEventListener('change',controls);
 $('select-material-operation').addEventListener('click',()=>{
  const value=capabilities?.recent_operations?.find(row=>row.request_id===$('material-original-operation').value);
  if(!value)return;try{(packageKind(value.package_kind)&&!value.project_id?sharedClient:legacyClient)?.selectOriginal(value);$('material-import-status').textContent='Original import selected. Read its status or recover the same request.';}catch(error){$('material-import-status').textContent=error.message;}controls();
 });
 const api={async setProject(record,{read=true}={}){
  if(!validScope(record)&&scope){stopRosterObservation();scope=null;legacyClient=null;managementClient=null;rosterClient=null;rosterProof=null;rosterRows=[];capabilities=null;capabilityRead=null;renderRoster();}
  if(validScope(record)&&(!scope||scope.project_id!==record.project_id||scope.assessment_session_id!==record.assessment_session_id)){
   stopRosterObservation();scope={project_id:record.project_id,assessment_session_id:record.assessment_session_id};
   capabilities=null;capabilityRead=null;const projectScope=scope;
   legacyClient=createMaterialPackageClient({request,scope,persist:value=>sessionStorage.setItem(key(projectScope),JSON.stringify(value)),remove:()=>sessionStorage.removeItem(key(projectScope))});
   managementClient=createLibraryManagementClient({request,scope,persist:value=>sessionStorage.setItem(managementKey(projectScope),JSON.stringify(value)),remove:()=>sessionStorage.removeItem(managementKey(projectScope))});
   const rosterKey='mas.material-library.roster-read.v1:'+JSON.stringify([scope.project_id,scope.assessment_session_id]);rosterClient=createMaterialRosterClient({request,scope,persist:value=>sessionStorage.setItem(rosterKey,JSON.stringify(value)),remove:()=>sessionStorage.removeItem(rosterKey)});rosterProof=null;rosterRows=[];
   try{rosterClient.restore(JSON.parse(sessionStorage.getItem(rosterKey)??'null'));}catch(error){$('material-roster-status').textContent=error.message;}renderRoster();
   try{managementClient.restore(JSON.parse(sessionStorage.getItem(managementKey(scope))??'null'));showManagementStatus(managementClient.pending?'Read the retained package action.':'');}catch{showManagementStatus('The tab could not read its retained library command.');}
   try{legacyClient.restore(JSON.parse(sessionStorage.getItem(key(scope))??'null'));}catch{$('material-import-status').textContent='The tab could not read its retained import identity.';}
  }
  $('material-roster-panel').hidden=kind!=='materials'||!scope;
  if(!read){controls();return;}
  if(capabilityRead)return capabilityRead;
  const activeScope=scope;capabilities=null;controls();
  const reading=(async()=>{
  try{const next=await request(BASE+'/capabilities');if(scope!==activeScope)return;capabilities=next;$('material-capability-status').textContent=capabilities.status==='available'?'':capabilities.message??'Material service unavailable. Read project state to retry.';
   const select=$('material-original-operation'),placeholder=document.createElement('option');placeholder.value='';placeholder.textContent='Choose an original import';select.replaceChildren(placeholder);
   for(const row of capabilities.recent_operations??[]){if(row.project_id&&(row.project_id!==scope?.project_id||row.assessment_session_id!==scope?.assessment_session_id))continue;const option=document.createElement('option');option.value=row.request_id;option.textContent=`${row.filename??'Original ZIP'} · ${row.status}`;select.append(option);}renderManagement();controls();onAvailability({hasReusableLibrary:availableRows().some(row=>rowKind(row)==='materials'&&row.status!=='retired')});}
  catch(error){if(scope!==activeScope)return;capabilities=null;$('material-capability-status').textContent=error.message;renderManagement();controls();}
  if(managementClient?.pending)managementEvidence();
  if(currentClient().pending)$('material-import-status').textContent='An original import is retained. Read status or recover that same request.';
  })();capabilityRead=reading;
  try{await reading;}finally{if(capabilityRead===reading)capabilityRead=null;}
  if(scope===activeScope&&rosterClient?.pending&&!rosterObservation)void readRoster();
 },setNativeAvailability(value){$('material-native-status').textContent=value?.available===true?'Revit is connected. Transfer materials from the paired COL RVT with Transfer Project Standards, then assign layers in Edit Type → Structure.':'Transfer materials from the paired COL RVT with Revit Transfer Project Standards, then assign layers in Edit Type → Structure.';}};
 return api;
}

// Explicit browsing uses the existing retained Owner read, never import or assessment.
export function createMaterialRosterClient({request,scope,persist,remove}){
 let pending=null,received=null;
 const exactScope=value=>object(value)&&Object.keys(value).sort().join(',')==='assessment_session_id,catalogue_ref,project_id'&&value.project_id===scope.project_id&&value.assessment_session_id===scope.assessment_session_id&&object(value.catalogue_ref);
 const packageRef=value=>object(value)&&Object.keys(value).sort().join(',')==='package_id,package_version,producer_domain'&&Object.values(value).every(item=>typeof item==='string'&&item);
 const hold=value=>{persist(value);pending=value;};
 const expired=error=>{if(error.original_read_expired!==true||!pending)return false;remove();pending=null;received=null;error.public_message='The previous material read is no longer retained by the current connection. Read materials to start a fresh read.';return true;};
 async function finish(){
  try{const value=await request('/api/material-pipeline/library',{method:'POST',body:{...pending.command,action:'release'}});if(value?.status!=='released'||value.request_id!==pending.command.request_id)throw Error('Material read cleanup is unconfirmed.');remove();pending=null;return {status:'available',view:received};}
  catch(error){if(expired(error))throw error;return {status:'available',view:received,release_pending:true,message:error.message};}
 }
 return {get pending(){return pending;},restore(value){
  if(value===null)return;
  const c=value?.command,q=c?.library_query;
  if(!exactScope(c?.assessment_scope)||!/^canonical-binding-read-[a-f0-9]{64}$/.test(c?.request_id??'')||typeof c.transport_instance_id!=='string'||!c.transport_instance_id||q?.schema_version!=='mas-material-library-release-query/1.0'||Object.keys(q).sort().join(',')!=='package_ref,schema_version'||!packageRef(q.package_ref)||!/^[a-f0-9]{32}$/.test(value.consumption_id??''))throw Error('The retained material read has an invalid binding.');pending=value;
 },async read(release){try{
  if(received&&pending)return finish();
  if(!pending){
   received=null;
   if(!validLibraryRelease(release))throw Error('Choose an exact adopted library version.');
   const owner=await request('/api/material-pipeline/library');
   if(owner?.schema_version!=='mas-canonical-binding-read-owner/1.0'||owner.status!=='available'||!exactScope(owner.assessment_scope)||typeof owner.transport_instance_id!=='string'||!owner.transport_instance_id)throw Error('The current project material reader is unavailable.');
   const query={schema_version:'mas-material-library-release-query/1.0',package_ref:Object.fromEntries(['producer_domain','package_id','package_version'].map(key=>[key,release[key]]))},command={assessment_scope:structuredClone(owner.assessment_scope),library_query:query};
   const operationId=crypto.randomUUID().replaceAll('-',''),digest=await libraryHash(command),requestDigest=[...new Uint8Array(await crypto.subtle.digest('SHA-256',new TextEncoder().encode(operationId+digest)))].map(byte=>byte.toString(16).padStart(2,'0')).join('');
   hold({command:{...command,request_id:'canonical-binding-read-'+requestDigest,transport_instance_id:owner.transport_instance_id},consumption_id:crypto.randomUUID().replaceAll('-','')});
   // Persist before the one submit. An uncertain response only continues this read.
   await request('/api/material-pipeline/library',{method:'POST',body:{...pending.command,action:'submit'}});
  }
  const value=await request('/api/material-pipeline/library',{method:'POST',body:{...pending.command,action:'continue',consumption_id:pending.consumption_id}});
  if(value?.status==='pending'&&value.schema_version==='mas-canonical-binding-read-continuation/1.0'&&value.request_id===pending.command.request_id&&value.transport_instance_id===pending.command.transport_instance_id)return {status:'pending'};
  if(value?.schema_version!=='mas-canonical-material-library-read/1.0'||libraryCanonical(value.assessment_scope)!==libraryCanonical(pending.command.assessment_scope)||libraryCanonical(value.query)!==libraryCanonical(pending.command.library_query)||value.list_scope!=='selected_release'||!Array.isArray(value.release_membership)||!Array.isArray(value.choices)||!Array.isArray(value.checked_records)||typeof value.pool_id!=='string'||!value.pool_id)throw Error('The material response does not match the retained project and library read.');
  const members=new Set(value.release_membership.map(libraryCanonical)),choices=new Set(value.choices.map(row=>libraryCanonical(row.record_ref))),checked=new Set(value.checked_records.map(row=>libraryCanonical(row.record_ref)));
  if(members.size!==value.release_membership.length||members.size!==choices.size||[...members].some(ref=>!choices.has(ref)||!checked.has(ref)))throw Error('The material roster does not cover its exact release membership.');
  received=value;return await finish();
 }catch(error){expired(error);throw error;}
 }};
}
export function materialRosterRows(proof){
 const groups=new Map();
 for(const choice of proof?.choices??[]){const ref=choice?.record_ref;if(!object(ref)||!['permanent_id','record_version','producer_domain','source_schema_version','sha256'].every(key=>typeof ref[key]==='string'&&ref[key])||!Array.isArray(choice.Use_choices))throw Error('The imported material roster has an invalid record reference.');
  const key=libraryCanonical(ref);if(!groups.has(key))groups.set(key,{key,record_ref:ref,profiles:[]});groups.get(key).profiles.push(choice);
 }
 const one=(values,missing='Unknown')=>{const unique=[...new Set(values.filter(value=>typeof value==='string'&&value))];return unique.length===1?unique[0]:unique.length?'Unknown (multiple declarations)':missing;};
 return [...groups.values()].map(row=>{const uses=row.profiles.flatMap(p=>p.Use_choices),metadata=uses.map(use=>use.display_metadata).filter(object),slots=[...new Set([...row.profiles.map(profile=>profile.canonical_slot_id),...uses.map(use=>use.source_binding?.canonical_slot_id)].filter(value=>typeof value==='string'))];
  return {...row,metadata,uses,slots,name:one(row.profiles.map(p=>p.display_label),'Unknown material name'),version:row.record_ref.record_version,id:row.record_ref.permanent_id,
   thickness:one(metadata.map(data=>data.registered_thickness?.status==='available'&&typeof data.registered_thickness.display_value==='string'?data.registered_thickness.display_value+' mm':null)),
   binding:uses.length&&uses.every(use=>object(use.source_binding))?'available':'gap'};
 });
}
export function filterMaterialRoster(rows,{search='',slot='',binding=''}={}){const needle=search.trim().toLocaleLowerCase();return rows.filter(row=>(!needle||[row.id,row.name,row.version,...row.slots].some(value=>value.toLocaleLowerCase().includes(needle)))&&(!slot||row.slots.includes(slot))&&(!binding||row.binding===binding));}

// Observe only the retained read. Cancellation releases this observer, not the Owner task.
export async function observeMaterialRoster(reader,release,{signal,active=()=>true,onUpdate=()=>{},wait}={}){
 const pause=wait??(ms=>new Promise(resolve=>{
  if(signal?.aborted){resolve();return;}
  const done=()=>{clearTimeout(timer);signal?.removeEventListener('abort',done);resolve();};
  const timer=setTimeout(done,ms);signal?.addEventListener('abort',done,{once:true});
 }));
 while(active()&&!signal?.aborted){
  const result=await reader.read(release);
  if(!active()||signal?.aborted)return;
  onUpdate(result);
  if(result.status!=='pending'&&!result.release_pending)return result;
  await pause(1000);
 }
}
