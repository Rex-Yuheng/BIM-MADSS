// Presentation only: the original context and upload APIs own their mutations.
import {unitLabel} from './assessment-view.mjs';
import {connectProjectClient} from './project-client-lifecycle.mjs';
if(typeof window!=='undefined'&&typeof window.EventSource==='function')connectProjectClient(window);
const phaseFields=['scaffold_installation_weeks','scaffold_replacement_weeks'];
const chinese=/[\u3400-\u9fff]/u;
export function englishText(value,fallback='Original text retained in the referenced source record'){
 const text=String(value??'');return text&&!chinese.test(text)?text:fallback;
}
export function presentationEvidence(value){
 if(typeof value==='string')return englishText(value).replace(/(?:[\w-]+:)?sha256:[a-f0-9]{64}|\b[a-f0-9]{64}\b/gi,'Saved record');
 if(Array.isArray(value))return value.map(presentationEvidence);
 if(value&&typeof value==='object')return Object.fromEntries(Object.entries(value).filter(([k])=>!/(?:^|_)(?:sha(?:256)?|hash|digest)(?:$|_)/i.test(k)).map(([k,v],i)=>[englishText(k,`source_field_${i+1}`),presentationEvidence(v)]));
 return value;
}
export function validLocationChoices(value){
 return value?.schema_version==='mas-project-location-choices/1.0'&&value.status==='available'&&value.selection_grain==='Bundesland'&&
  value.factor_applied===false&&value.read_starts_calculation===false&&typeof value.release_id==='string'&&!!value.release_id&&
  typeof value.facts_ref?.relative_path==='string'&&Number.isSafeInteger(value.facts_ref?.bytes)&&value.facts_ref.bytes>0&&
  /^[a-f0-9]{64}$/.test(value.facts_ref?.sha256??'')&&Array.isArray(value.options)&&value.options.length>0&&
  value.options.every(row=>row&&typeof row.region_id==='string'&&!!row.region_id&&typeof row.label==='string'&&!!row.label&&
   row.country_code==='DE'&&row.region_level==='Bundesland')&&new Set(value.options.map(row=>row.region_id)).size===value.options.length;
}
export function contextCommand(values,choices){
 const fields=['location_region_id',...phaseFields];
 if(Object.keys(values).length!==fields.length||Object.keys(values).some(key=>!fields.includes(key)))throw Error('Save an explicit two-phase context revision before new cost execution.');
 if(!validLocationChoices(choices))throw Error('Qualified regional choices are unavailable. Read the original service before saving.');
 const region=choices.options.find(row=>row.region_id===values.location_region_id);
 if(!region)throw Error('Select a federal state supplied by the original service.');
 const result={location_selection:{region_id:region.region_id,release_id:choices.release_id,facts_sha256:choices.facts_ref.sha256}};
 for(const key of phaseFields){result[key]=Number(values[key]);if(String(values[key]??'').trim()===''||!Number.isSafeInteger(result[key])||result[key]<0)throw Error('Enter a non-negative whole number of weeks for each stage.');}
 return result;
}
function contextSaveMatches(value,pending,{completedPost=false}={}){
 const target=pending.command.location_selection,choices=value?.location_choices;
 // Pending has no operation ID: GET needs a new matching revision. Only this
 // completed original POST can also confirm an explicit idempotent replay.
 return pending.beforeRevision!==undefined&&['saved','restored'].includes(value?.status)&&
  value.original_store_persisted===true&&value.accepted_saved_by_original_owner===true&&value.fixture_only===false&&
  value.new_cost_execution_eligible===true&&value.context_schema_version==='mas-project-context-demo/2.0'&&
  typeof value.context_revision_id==='string'&&!!value.context_revision_id&&
  (value.context_revision_id!==pending.beforeRevision||completedPost&&value.idempotent_replay===true)&&
  value.revision?.project_context_revision_id===value.context_revision_id&&validLocationChoices(choices)&&
  choices.selected_region_id===target.region_id&&choices.release_id===target.release_id&&choices.facts_ref.sha256===target.facts_sha256&&
  phaseFields.every(name=>value.context?.[name]===pending.command[name]);
}
export function apiError(value,status){
 const reason=value?.reason??value?.detail;
 if(Array.isArray(reason))return 'The project service rejected one or more fields. Check the required values and try again.';
 const code=typeof reason==='string'&&/^[A-Z][A-Z0-9_:/.-]*$/.test(reason)?` Reference: ${reason}.`:'';
 return (status===409?'The saved inputs changed. Refresh their current reference before submitting again.':status===422?'The project service could not accept these inputs. Check the required fields and file types.':'The local project service could not complete the request. Read its current state before retrying.')+code;
}
const statuses={available:'Available',accepted:'Accepted',uploaded:'Uploaded',parsed:'Parsed',partial:'Partially available',unavailable:'Unavailable',failed:'Failed',unknown:'Unknown',not_enabled:'Not enabled',pending:'Pending',ready:'Ready',received:'Received'};
export function mountProject(document,window){
 const $=id=>document.getElementById(id),form=$('context-form'),inputs=Object.fromEntries(['location_region_id',...phaseFields].map(n=>[n,form.elements.namedItem(n)]));
 const state={context:null,locationChoices:null,dirty:false,busy:false,closed:false,revision:0,pending:null};const controllers=new Set();
 const node=(tag,text,parent)=>{const e=document.createElement(tag);e.textContent=text;parent.append(e);return e;};
 function message(id,text,error=false){$(id).textContent=text;$(id).dataset.error=String(error);}
 function controls(){const complete=state.context?.complete===true&&!state.dirty&&!state.pending,available=validLocationChoices(state.locationChoices);$('save-context').disabled=state.busy||!!state.pending||!available||!state.locationChoices.options.some(row=>row.region_id===inputs.location_region_id.value);inputs.location_region_id.disabled=state.busy||!available;$('read-comparison').disabled=state.busy;$('refresh').disabled=state.busy;$('project-files').disabled=state.busy||!complete;$('choose-files').disabled=state.busy||!complete;$('chosen-files').textContent=$('project-files').files?.length?`${$('project-files').files.length} file(s) selected`:'No files selected';$('upload').disabled=state.busy||!complete||!$('project-files').files?.length;$('context-status').textContent=state.pending?state.pending.status==='pending'?'Save pending':'Save outcome unconfirmed':state.dirty?'Unsaved changes':state.context?.complete===true?'Saved':state.context?'Incomplete':'Not read';form.setAttribute('aria-busy',String(state.busy));}
 function locations(value,{fill=true}={}){const select=inputs.location_region_id,current=select.value;select.replaceChildren();const available=validLocationChoices(state.locationChoices),empty=node('option',available?'Choose a qualified federal state':'Qualified regional choices unavailable',select);empty.value='';if(available)for(const row of state.locationChoices.options){const option=node('option',englishText(row.label,'Qualified federal state'),select);option.value=row.region_id;}const saved=value?.context?.location_selection?.region_id??value?.location_selection?.region_id??state.locationChoices?.selected_region_id;select.value=fill&&!state.dirty&&available&&state.locationChoices.options.some(row=>row.region_id===saved)?saved:current;const help=$('location-help');if(help)help.textContent=available?'Regional prices use the qualified federal-state scope, not a city-level estimate. Selecting a state changes this draft only; save explicitly to adopt a new context version.':'Qualified federal-state choices are unavailable. Existing location metadata remains readable; no regional factor is assumed.';}
 async function request(name,{method='GET',body,includeStatus=false}={}){
  const controller=new window.AbortController();controllers.add(controller);const multipart=body instanceof window.FormData;
  try{const response=await window.fetch('/api/'+name,{method,headers:{Accept:'application/json',...(!multipart&&body!==undefined?{'Content-Type':'application/json'}:{})},body:body===undefined?undefined:multipart?body:JSON.stringify(body),cache:'no-store',redirect:'error',mode:'same-origin',credentials:'same-origin',signal:controller.signal});
   if(!response.headers.get('content-type')?.includes('application/json'))throw Error('The local project service did not return a JSON response.');
   const value=await response.json();if(!response.ok)throw Error(apiError(value,response.status));if(state.closed)throw new window.DOMException('Page closed','AbortError');return includeStatus?{value,status:response.status}:value;
  }catch(error){if(error.name==='AbortError')throw error;if(error instanceof TypeError)throw Error('The local project service is not reachable. Your unsaved inputs are still in this page.');throw error;}finally{controllers.delete(controller);}
 }
 function files(rows){const list=$('file-list');list.replaceChildren();if(!Array.isArray(rows)||!rows.length){node('li','No project documents have been returned.',list);return;}
  for(const [i,file] of rows.entries()){const li=node('li','',list);node('strong',englishText(file.filename,`Project document ${i+1}`),li);node('p',`${englishText(file.kind,'Document').toUpperCase()} · ${statuses[file.status]??englishText(file.status,'Status not recorded')}`,li);
   const details=node('details','',li);node('summary','Parsing status and source reference',details);node('pre',JSON.stringify(presentationEvidence({file_id:file.file_id,sha256:file.sha256,bytes:file.bytes,analysis:file.analysis}),null,2),details);
  }
 }
 function comparison(value){$('comparison').textContent=value?JSON.stringify(presentationEvidence(value),null,2):'';message('comparison-message',value?'Saved comparison observation. No assessment was started.':'No saved comparison was returned.');}
 function apply(value,{fill=true}={}){if(!value||typeof value!=='object')throw Error('The context service returned an invalid record.');state.context=value;if(fill&&!state.dirty)for(const name of phaseFields)inputs[name].value=value.context?.[name]??'';locations(value,{fill});
  const historic=[['Saved location metadata',value.context?.location],['Historical construction year · source information only',value.context?.construction_year]].filter(([,v])=>v!=null);files(value.files);const dl=$('context-reference');dl.replaceChildren();for(const [label,v]of [['Context ID',value.context_id],['Completeness',value.complete===true?'Complete':'Incomplete'],...historic,['Scope','Project assumptions; not an assessment result']]){node('dt',label,dl);node('dd',englishText(v,'Not recorded'),dl);}
  $('legacy-note').hidden=value.reason!=='NEW_TWO_PHASE_CONTEXT_REVISION_REQUIRED'&&value.legacy_scaffold_weeks==null;$('legacy-note').textContent=value.reason==='NEW_TWO_PHASE_CONTEXT_REVISION_REQUIRED'?'Historical context retained. Save a new two-phase context revision before new cost execution.':value.legacy_scaffold_weeks==null?'':`A previous record used one duration (${englishText(value.legacy_scaffold_weeks,'unrecorded')} weeks). Save the two stage durations explicitly; no values are copied automatically.`;controls();
 }
 function waiting(){message('context-message','A new saved context matching your submitted values has not been confirmed. Your draft is preserved. Use Refresh to read the original service again; saving will not be repeated.');}
 function acceptSaved(value){const original=state.pending;state.pending=null;state.dirty=original.revision!==state.revision;state.locationChoices=value.location_choices;apply(value);message('context-message',state.dirty?'The saved context matches your submitted values. Your newer edits remain unsaved.':'The original service confirmed a saved context matching your submitted values. Existing frozen analyses keep their original inputs.');}
 async function refresh(){
  if(state.busy||state.closed)return;state.busy=true;controls();const revision=state.revision;message('context-message','Reading saved context and qualified regional choices…');
  try{const [saved,choices]=await Promise.allSettled([request('project-context'),request('project-location-options')]);if(state.closed)return;if(saved.status!=='fulfilled')throw saved.reason;
   if(state.pending){if(contextSaveMatches(saved.value,state.pending))acceptSaved(saved.value);else waiting();return;}
   state.locationChoices=choices.status==='fulfilled'?choices.value:null;apply(saved.value,{fill:revision===state.revision});message('context-message',validLocationChoices(state.locationChoices)?state.dirty?'Saved context read. Your unsaved changes are preserved.':'Saved context read. No assessment was started.':'Saved context read. Qualified regional choices are unavailable; saving a new location is not ready.',!validLocationChoices(state.locationChoices));
  }catch(error){if(state.closed)return;if(!state.pending){state.context=null;locations(null,{fill:false});}message('context-message',state.pending?`${error.message} The save outcome remains unconfirmed. Your draft is preserved; Refresh only reads the original service.`:error.message,true);
  }finally{state.busy=false;if(!state.closed)controls();}
 }
 form.addEventListener('input',()=>{state.dirty=true;state.revision++;message('context-message','Unsaved changes. Save them before uploading or using them in a new analysis.');controls();});
 inputs.location_region_id.addEventListener('change',()=>{state.dirty=true;state.revision++;controls();});
 form.addEventListener('submit',async event=>{event.preventDefault();if(state.busy||state.pending||state.closed)return;let command;try{command=contextCommand(Object.fromEntries(Object.entries(inputs).map(([k,e])=>[k,e.value])),state.locationChoices);}catch(error){message('context-message',error.message,true);return;}
  state.pending={command,beforeRevision:state.context?.context_revision_id,revision:state.revision,status:'unknown'};state.busy=true;controls();message('context-message','Saving project context…');
  try{const {value,status}=await request('project-context',{method:'POST',body:command,includeStatus:true});if(state.closed)return;
   if(status===202||value?.status==='pending'){state.pending.status='pending';waiting();}
   else if(contextSaveMatches(value,state.pending,{completedPost:status===200}))acceptSaved(value);else waiting();
  }catch(error){if(!state.closed)message('context-message',`${error.message} The save outcome is unconfirmed. Your draft is preserved; use Refresh to read it without submitting again.`,true);
  }finally{state.busy=false;if(!state.closed)controls();}});
 $('choose-files').addEventListener('click',()=>$('project-files').click());$('project-files').addEventListener('change',controls);
 $('read-comparison').addEventListener('click',async()=>{if(state.busy)return;state.busy=true;controls();message('comparison-message','Reading saved comparison…');try{const value=await request('business-status');comparison(value.ifc_comparison);}catch(error){message('comparison-message',error.message,true);}finally{state.busy=false;controls();}});$('refresh').addEventListener('click',refresh);
 $('upload-form').addEventListener('submit',async event=>{event.preventDefault();if(state.busy||state.pending||state.dirty||state.context?.complete!==true)return;const selected=[...$('project-files').files];if(!selected.length||selected.some(f=>!(/\.(pdf|ifc)$/i.test(f.name)))){message('upload-message','Select PDF or IFC files.',true);return;}
  const body=new window.FormData();for(const file of selected)body.append('files',file,file.name);state.busy=true;controls();message('upload-message','Uploading project documents…');try{const value=await request('project-files',{method:'POST',body});files(value.files);comparison(value.comparison);$('project-files').value='';message('upload-message',value.status==='partial'?'Some documents were received. Check each parsing and applicability state.':'Documents received. Parsing does not approve their use as assessment evidence.');apply(await request('project-context'),{fill:false});}catch(error){message('upload-message',error.message,true);}finally{state.busy=false;controls();}});
 refresh();return{refresh,state,destroy(){state.closed=true;for(const c of controllers)c.abort();}};
}
if(typeof document!=='undefined'&&document.getElementById('context-form'))mountProject(document,window);

// User package intake uses the original owner service. This client never
// supplies an admission decision or replaces the frozen analysis inputs.
const packageEndpoint='material-pipeline/data-packages';
const packageModes={material_mode:'Materials and material slots',component_mode:'Complete component options'};
const packageStates={not_checked:'Not checked',valid:'Valid format',invalid:'Invalid format',unavailable:'Unavailable',not_started:'Not started',pending:'In progress',registered:'Saved by the original service',unknown:'Outcome unconfirmed',rejected:'Not accepted',not_assessed:'Not assessed'};
const packageTerminal=new Set(['registered','rejected']);
const packageOperationKey='mas.user-data-package.pending.v1';
const validPackageRequestId=value=>typeof value==='string'&&/^[A-Za-z0-9_-]{1,96}$/.test(value)&&!['capabilities','recover'].includes(value);
export function packageVersionLabel(value){
 return /^sha256:[0-9a-f]{64}$/i.test(String(value??''))?'Content revision':englishText(value,'Version not recorded');
}
const packageIssueMessages=Object.fromEntries([
 [['MANIFEST_REQUIRED','TRANSPORT_MANIFEST_REQUIRED','EXACT_MEMBERS_AND_RECORDS_REQUIRED','EXACT_SOURCE_PACKAGE_IDENTITY_REQUIRED','DECLARED_TRANSPORT_SCOPE_REQUIRED'],'The package is missing its manifest or source declarations. Obtain a complete exported data package from its provider.'],
 [['EXACT_MEMBER_HASH_REQUIRED','MEMBER_BYTES_CONFLICT','EXACT_MEMBER_SET_REQUIRED','MEMBER_EXPANSION_CONFLICT','UNDECLARED_MEMBER','RECORD_MEMBER_BINDING_REQUIRED'],'The package contents do not match its manifest. Obtain an intact export from the provider; do not edit individual files.'],
 [['VERSION_IMMUTABILITY_CONFLICT','SOURCE_RECORD_VERSION_CONFLICT','EXACT_RECORD_MEMBER_HASH_CONFLICT'],'Different content is already registered under this package or record version. The provider must supply a distinct version for changed data. Existing data remains unchanged.'],
 [['MODE_CONFLICT','RECORD_MODE_CONFLICT','OWNER_MODE_CONFLICT','EXPLICIT_SUPPORTED_MODE_REQUIRED'],'The package does not match the selected assessment mode. Use the mode declared by the package; material and component data remain separate.'],
 [['ARCHIVE_SIZE_LIMIT','EXPANDED_SIZE_LIMIT','MEMBER_COUNT_LIMIT','MANIFEST_SIZE_LIMIT'],'This package exceeds the supported import size. Ask the provider for smaller, complete packages without removing required evidence.'],
 [['UNSAFE_MEMBER_PATH','REGULAR_UNENCRYPTED_MEMBERS_REQUIRED','DUPLICATE_MEMBER','DUPLICATE_RECORD_IDENTITY','DUPLICATE_JSON_KEY','VALID_BOUNDED_ZIP_REQUIRED','VALID_UNIQUE_FINITE_JSON_REQUIRED'],'The archive contains unsupported or ambiguous entries. Obtain a valid, unencrypted ZIP export with unique files and records.'],
 [['CURRENT_OWNER_CAPABILITY_UNBOUND','SOURCE_NAMESPACE_UNBOUND','OWNER_SCOPE_UNAVAILABLE','EXACT_SESSION_SCOPE_AMBIGUOUS'],'This service is not configured to import this package or project scope. Keep the package and contact the application administrator.'],
 [['REQUEST_IDEMPOTENCY_CONFLICT','RECOVERY_IDENTITY_CONFLICT','SAVED_OPERATION_CONFLICT'],'This import reference conflicts with an existing operation. Read the original import status; do not resubmit it with changed content.'],
 [['ORIGINAL_RESPONSE_UNKNOWN','ORIGINAL_RECOVERY_UNAVAILABLE','ORIGINAL_OPERATION_NOT_FOUND'],'The original service has not confirmed the import outcome. Refresh its status or use Continue interrupted import when offered. Do not submit a duplicate.'],
 [['BOUND_SOURCE_CHANGED','SAVED_ARCHIVE_CHANGED','SAVED_MEMBER_CHANGED','SAVED_OWNER_BINDING_CHANGED'],'The service cannot confirm the integrity or binding of saved data. Keep the existing operation and contact the application administrator before continuing.'],
 [['SOURCE_NOT_CURRENTLY_BOUND','SOURCE_ORIGIN_UNBOUND'],'The saved source is not eligible for the current assessment. Its owning provider must supply the applicable reviewed release and permitted use.']
].flatMap(([codes,message])=>codes.map(code=>['USER_DATA_PACKAGE_'+code,message])));
export function packageIssueText(issue){
 const value=typeof issue==='string'?issue:issue?.message;
 if(value==='DOMAIN_OWNER_SCIENTIFIC_QUALIFICATION_REQUIRED')return 'Scientific use has not been assessed. Each analysis separately checks source approval, method, units and applicability.';
 if(Object.hasOwn(packageIssueMessages,value))return packageIssueMessages[value];
 if(typeof value!=='string'||!value.trim()||/[\\]|(?:[a-z]:[/\\])|https?:\/\/|\.bounded|[a-f0-9]{64}/i.test(value))return 'A required input is unavailable. Check the package contents and its permitted assessment uses.';
 if(/^[A-Z0-9_:. -]+$/.test(value))return 'The data service needs an eligible package or an applicable import capability before it can continue.';
 return englishText(value.slice(0,500),'Check the package fields, units, sources and permitted uses.');
}
export function validPackageCapabilities(value){
 return value?.import_available===true&&Array.isArray(value.mode_ids)&&value.mode_ids.length>0&&
  value.mode_ids.every(id=>Object.hasOwn(packageModes,id))&&Array.isArray(value.accepted_formats)&&value.accepted_formats.includes('zip')&&
  Number.isSafeInteger(value.max_package_bytes)&&value.max_package_bytes>0&&Array.isArray(value.recent_operations);
}
const unfinishedImports=value=>(Array.isArray(value?.recent_operations)?value.recent_operations:[]).some(row=>['pending','unknown'].includes(row.status));
export function packageUploadCommand({requestId,mode,fileName,bytes,capabilities,encode}){
 if(!validPackageCapabilities(capabilities)||!capabilities.mode_ids.includes(mode))throw Error('Data import is not available for this assessment mode.');
 if(!validPackageRequestId(requestId))throw Error('An import operation could not be created.');
 if(typeof fileName!=='string'||!fileName.toLowerCase().endsWith('.zip')||/[\\/]/.test(fileName)||fileName.length>240)throw Error('Select a ZIP data package.');
 if(!(bytes instanceof Uint8Array)||bytes.length===0||bytes.length>capabilities.max_package_bytes)throw Error('The selected package is empty or exceeds the size supported by this service.');
 return {schema_version:'mas-user-data-package-upload/1.0',request_id:requestId,mode_id:mode,filename:fileName,package_base64:encode(bytes)};
}
export function createPackageIntakeController({request,newId,encode,remember=()=>{},restored=null,onChange=()=>{}}){
 const state={capabilities:null,operation:null,result:null,busy:false,closed:false,message:'Reading data-import availability…',error:false};
 if(restored&&validPackageRequestId(restored.request_id)&&Object.hasOwn(packageModes,restored.mode_id)){
  state.operation={request_id:restored.request_id,mode_id:restored.mode_id};
  state.result={...state.operation,status:'unknown',format_status:'not_checked',registration_status:'unknown',scientific_status:'not_assessed'};
 }
 const emit=()=>{if(!state.closed)onChange(state);};
 const accept=value=>{
  if(!state.operation||value?.request_id!==state.operation.request_id||value?.mode_id!==state.operation.mode_id)throw Error('The response does not identify this import. Read its status before continuing.');
  if(!['unavailable','rejected','pending','registered','unknown'].includes(value.status))throw Error('The import service returned an unrecognised operation state.');
  state.result=value;state.error=value.status==='rejected'||value.status==='unavailable'||value.status==='unknown';
  state.message=value.status==='registered'?'Package saved. Each assessment still checks its own evidence, applicability and inputs.':
   value.status==='pending'?'The service is processing this import. Refresh reads its status without submitting it again.':
   value.status==='unknown'?'Import completion is unconfirmed. Read its status; do not submit the same package again.':
   'The package could not be accepted for this operation. Review the missing inputs below.';
 };
 async function perform(action){
  if(state.busy||state.closed)return;
  state.busy=true;state.error=false;emit();
  try{await action();}catch(error){
   state.error=true;state.message=error.message;
   if(state.operation&&!packageTerminal.has(state.result?.status))state.result={...state.operation,status:'unknown',format_status:state.result?.format_status??'not_checked',registration_status:'unknown',scientific_status:'not_assessed',recovery_available:false};
  }finally{state.busy=false;emit();}
 }
 async function refresh(){return perform(async()=>{
  state.capabilities=await request(packageEndpoint+'/capabilities');
  if(state.operation)accept(await request(packageEndpoint+'/'+encodeURIComponent(state.operation.request_id)));
  else{state.error=!validPackageCapabilities(state.capabilities);state.message=state.error?'Data import is not currently available. Existing model results remain available within their original scope.':unfinishedImports(state.capabilities)?'An earlier import is unfinished. Select it below to read its status before submitting another package.':'Choose a package and its assessment mode. Importing does not start an analysis.';}
 });}
 async function selectOperation(requestId){return perform(async()=>{
  const selected=state.capabilities?.recent_operations?.find(row=>row.request_id===requestId);
  if(!selected||!Object.hasOwn(packageModes,selected.mode_id)||!validPackageRequestId(selected.request_id))throw Error('Select an import returned by this project service.');
  const identity={request_id:selected.request_id,mode_id:selected.mode_id};
  remember(identity);state.operation=identity;state.result={...identity,status:'unknown',format_status:'not_checked',registration_status:'unknown',scientific_status:'not_assessed'};
  accept(await request(packageEndpoint+'/'+encodeURIComponent(identity.request_id)));
 });}
 async function submit(file,mode){return perform(async()=>{
  if(state.operation)throw Error('Read the existing import status before starting another import.');
  if(unfinishedImports(state.capabilities))throw Error('Read the unfinished import before submitting another package.');
  if(!file||!validPackageCapabilities(state.capabilities)||!state.capabilities.mode_ids.includes(mode))throw Error('Select a supported assessment mode and ZIP package.');
  if(file.size<=0||file.size>state.capabilities.max_package_bytes)throw Error('The selected package is empty or exceeds the size supported by this service.');
  const bytes=new Uint8Array(await file.arrayBuffer());
  if(state.closed)return;
  const command=packageUploadCommand({requestId:newId(),mode,fileName:file.name,bytes,capabilities:state.capabilities,encode});
  state.operation={request_id:command.request_id,mode_id:command.mode_id};
  // Persist only the operation identity before the POST. Never cache the data
  // package or an admission decision in browser storage.
  try{remember(state.operation);}catch{state.operation=null;throw Error('This browser could not retain the import reference. No package was submitted.');}
  state.result={...state.operation,status:'pending',format_status:'not_checked',registration_status:'not_started',scientific_status:'not_assessed'};
  state.message='Importing the package through the original data service…';emit();
  accept(await request(packageEndpoint,{method:'POST',body:command}));
 });}
 async function recover(){return perform(async()=>{
  if(!state.operation||packageTerminal.has(state.result?.status)||state.result?.recovery_available!==true||state.capabilities?.recover_available!==true)throw Error('Recovery is not available for this operation. Refresh its status first.');
  accept(await request(packageEndpoint+'/recover',{method:'POST',body:{schema_version:'mas-user-data-package-recovery/1.0',...state.operation}}));
 });}
 function next(){
  if(state.busy||!packageTerminal.has(state.result?.status))return;
  try{remember(null);}catch{state.error=true;state.message='The prior import reference could not be cleared. No new import was started.';emit();return;}
  state.operation=null;state.result=null;state.error=false;state.message='Choose the next data package.';emit();
 }
 return {state,refresh,selectOperation,submit,recover,next,destroy(){state.closed=true;}};
}
export function mountDataPackages(document,window){
 const $=id=>document.getElementById(id),controllers=new Set();
 const node=(tag,text,parent)=>{const e=document.createElement(tag);e.textContent=text;parent.append(e);return e;};
 let restored=null;try{restored=JSON.parse(window.sessionStorage.getItem(packageOperationKey)||'null');}catch{}
 const request=async(name,{method='GET',body}={})=>{
  const abort=new window.AbortController();controllers.add(abort);
  try{
   const response=await window.fetch('/api/'+name,{method,headers:{Accept:'application/json',...(body===undefined?{}:{'Content-Type':'application/json'})},body:body===undefined?undefined:JSON.stringify(body),cache:'no-store',redirect:'error',mode:'same-origin',credentials:'same-origin',signal:abort.signal});
   if(!response.headers.get('content-type')?.includes('application/json'))throw Error('The data service is not available. No automatic resubmission will occur.');
   const value=await response.json();
   if(!response.ok&&!value?.request_id)throw Error('The data service could not confirm this operation. Refresh its status before trying again.');
   return value;
  }finally{controllers.delete(abort);}
 };
 function render(state){
  const cap=state.capabilities,enabled=validPackageCapabilities(cap),modes=enabled?cap.mode_ids:[];
  const history=Array.isArray(cap?.recent_operations)?cap.recent_operations:[],operationSelect=$('package-operation'),selectedOperation=operationSelect.value;
  operationSelect.replaceChildren();const placeholder=node('option','Select an import',operationSelect);placeholder.value='';
  for(const row of history){const option=node('option',`${englishText(row.package_id,'Data package')} · ${packageVersionLabel(row.package_version)} · ${packageStates[row.status]??'Unconfirmed'}`,operationSelect);option.value=row.request_id;}
  operationSelect.value=state.operation?.request_id??selectedOperation;
  $('package-history').hidden=history.length===0;operationSelect.disabled=state.busy;
  $('package-read-operation').disabled=state.busy||!operationSelect.value;
  const selected=$('package-mode').value;
  $('package-mode').replaceChildren();
  for(const id of modes){const option=node('option',packageModes[id],$('package-mode'));option.value=id;}
  if(!modes.length){const option=node('option','No available assessment mode',$('package-mode'));option.value='';}
  if(state.operation)$('package-mode').value=state.operation.mode_id;else if(modes.includes(selected))$('package-mode').value=selected;
  $('package-mode').disabled=state.busy||!enabled||!!state.operation;
  $('package-file').disabled=state.busy||!enabled||!!state.operation;
  $('package-import').disabled=state.busy||!enabled||!!state.operation||unfinishedImports(cap)||!$('package-file').files?.length;
  $('package-refresh').disabled=state.busy;
  const recovery=state.operation&&!packageTerminal.has(state.result?.status)&&state.result?.recovery_available===true&&cap?.recover_available===true;
  $('package-recover').hidden=!recovery;$('package-recover').disabled=state.busy||!recovery;
  const terminal=packageTerminal.has(state.result?.status);
  $('package-next').hidden=!terminal;$('package-next').disabled=state.busy||!terminal;
  $('package-form').setAttribute('aria-busy',String(state.busy));
  $('package-capability').textContent=enabled?'Import available':'Unavailable';
  $('package-format-help').textContent=enabled?`ZIP package · maximum ${(cap.max_package_bytes/1048576).toLocaleString('en',{maximumFractionDigits:1})} MB. Keep the manifest and source files together.`:'The service will show its supported package format when import is available.';
  $('package-message').textContent=state.message;$('package-message').dataset.error=String(state.error);
  const list=$('package-status');list.replaceChildren();
  if(state.result)for(const [label,code] of [['Format and integrity',state.result.format_status],['Package registration',state.result.registration_status],['Scientific qualification','not_assessed']]){
   node('dt',label,list);node('dd',packageStates[code]??'Unconfirmed',list);
  }
  const issues=$('package-issues');issues.replaceChildren();
  const missing=state.result?.missing_requirements??cap?.missing_requirements;
  for(const issue of (Array.isArray(missing)?missing:[]).slice(0,30))node('li',packageIssueText(issue),issues);
 }
 const controller=createPackageIntakeController({request,newId:()=>window.crypto.randomUUID(),encode:bytes=>{
  let binary='';for(let i=0;i<bytes.length;i+=16384)binary+=String.fromCharCode(...bytes.subarray(i,i+16384));return window.btoa(binary);
 },remember:operation=>operation?window.sessionStorage.setItem(packageOperationKey,JSON.stringify(operation)):window.sessionStorage.removeItem(packageOperationKey),restored,onChange:render});
 $('package-file').addEventListener('change',()=>render(controller.state));
 $('package-operation').addEventListener('change',()=>{$('package-read-operation').disabled=controller.state.busy||!$('package-operation').value;});
 $('package-read-operation').addEventListener('click',()=>void controller.selectOperation($('package-operation').value));
 $('package-form').addEventListener('submit',event=>{event.preventDefault();void controller.submit($('package-file').files?.[0],$('package-mode').value);});
 $('package-refresh').addEventListener('click',()=>void controller.refresh());
 $('package-recover').addEventListener('click',()=>void controller.recover());
 $('package-next').addEventListener('click',()=>{controller.next();if(!controller.state.operation){$('package-file').value='';void controller.refresh();}render(controller.state);});
 const ready=controller.refresh();
 return {ready,controller,destroy(){controller.destroy();for(const c of controllers)c.abort();}};
}
if(typeof document!=='undefined'&&document.getElementById('package-form'))mountDataPackages(document,window);

const {costLabels, moneyText, renderCostSummary, selectRunLifecycleResult, selectRecordedPartialLifecycleResult, finalRegionalTotal} = (() => {
// Presentation only: amounts, eligibility and totals are supplied by the owning
// assessment. Never reconstruct a lifecycle total from category cards.
const costLabels = Object.freeze({
  initial_installation: 'Initial installation',
  replacement_installation: 'Replacement installation',
  maintenance: 'Maintenance',
  scaffolding: 'Scaffolding',
  demolition: 'Demolition',
  disposal: 'Disposal',
});

const statusLabels = Object.freeze({
  available: 'Available',
  calculated: 'Calculated',
  not_required: 'Not required in the evidenced scope',
  partial: 'Partial coverage',
  partially_available: 'Partial coverage',
  unavailable: 'Inputs needed',
  not_applicable: 'Not applicable',
  unallocated: 'Not allocated',
  unsplittable: 'Included in a combined amount',
  inseparable: 'Included in a combined amount',
  inseparable_joint_charge: 'Included in a combined amount',
  sensitivity_only: 'Sensitivity analysis only',
  not_assessed: 'Not assessed',
  stale: 'Previous input version',
});

function moneyText(value, currency = 'EUR') {
  if (typeof value !== 'string' || !/^-?\d+(?:\.\d+)?$/.test(value)) return 'Unavailable';
  const negative = value.startsWith('-');
  const [whole, fraction = ''] = value.replace(/^-/, '').split('.');
  let cents = BigInt(whole) * 100n + BigInt((fraction + '00').slice(0, 2));
  const discarded = fraction.slice(2);
  const aboveHalf = discarded.length > 0 && (discarded[0] > '5' ||
    discarded[0] === '5' && /[1-9]/.test(discarded.slice(1)));
  const exactHalf = discarded[0] === '5' && !/[1-9]/.test(discarded.slice(1));
  if (aboveHalf || exactHalf && cents % 2n !== 0n) cents += 1n;
  const integer = (cents / 100n).toString().replace(/\B(?=(\d{3})+(?!\d))/g, ',');
  const decimals = (cents % 100n).toString().padStart(2, '0');
  return `${negative && cents !== 0n ? '−' : ''}${currency === 'EUR' ? '€' : `${currency} `}${integer}.${decimals}`;
}

function element(doc, tag, text, parent, className) {
  const node = doc.createElement(tag);
  if (text !== undefined) node.textContent = String(text);
  if (className) node.className = className;
  parent?.appendChild(node);
  return node;
}

function amount(doc, parent, value, currency, usable) {
  const text = usable ? moneyText(value, currency) : 'Unavailable';
  const node = element(doc, 'span', text, parent, 'lcc-amount');
  if (usable && typeof value === 'string') node.title = `Original amount: ${value} ${currency}`;
  return node;
}

function issues(doc, parent, entries) {
  if (!Array.isArray(entries) || entries.length === 0) return;
  const list = element(doc, 'ul', undefined, parent, 'lcc-missing');
  for (const row of entries) {
    const message = typeof row === 'string' ? row : row?.message ?? row?.label;
    element(doc, 'li', message ? presentationEvidence(message) : 'The assessment requires an additional qualified input.', list);
  }
}

const usableStatus = status => ['available', 'calculated', 'not_required'].includes(status);

const canonicalView = value => {
  if (Array.isArray(value)) return '[' + value.map(canonicalView).join(',') + ']';
  if (value && typeof value === 'object') return '{' + Object.keys(value).sort()
    .map(key => JSON.stringify(key) + ':' + canonicalView(value[key])).join(',') + '}';
  return JSON.stringify(value);
};

// Accepted references are supplied by the existing run acceptance projection.
// Never fill this view from another run or from the latest result list.
function selectRunLifecycleResult(state, acceptedRefs) {
  if (!state?.command?.freeze_ref || !Array.isArray(state.command.instance_refs)) return null;
  const matches = (Array.isArray(acceptedRefs) ? acceptedRefs : []).filter(ref => {
    const payload = ref?.payload;
    return ref?.kind === 'original_owner_lcc_service_cashflow' &&
      payload?.schema_version === 'mas-lcc-owning-result-view/1.0' &&
      payload.original_store_persisted === true &&
      typeof payload.result_id === 'string' && payload.result_id.length > 0 &&
      /^[0-9a-f]{64}$/.test(payload.result_sha256 ?? '') &&
      /^[0-9a-f]{64}$/.test(ref.payload_sha256 ?? '') &&
      ref.result_id === payload.result_id && ref.sha256 === payload.result_sha256 &&
      canonicalView(payload.freeze_ref) === canonicalView(state.command.freeze_ref) &&
      canonicalView(payload.instance_refs) === canonicalView(state.command.instance_refs);
  });
  return matches.length === 1 ? matches[0].payload : null;
}

function finalRegionalTotal(summary, regionalization, qualification) {
  const value = summary?.total?.present_value;
  return regionalization?.schema_version === 'mas-common-monetary-regionalization-result/1.0' &&
    regionalization.status === 'applied' && regionalization.application_stage === 'main_lcc_total_once' &&
    regionalization.application_count === 1 && regionalization.unit === 'EUR' &&
    regionalization.original_cashflows_unchanged === true && regionalization.B0_unregionalized === true &&
    regionalization.factor?.unit === '1' && typeof regionalization.factor.value_lexeme === 'string' &&
    /^(?:[1-9]\d*(?:\.\d+)?|0\.\d*[1-9]\d*)$/.test(regionalization.factor.value_lexeme) &&
    qualification?.status === 'eligible' && qualification.eligible_for_budget_and_objective === true &&
    regionalization.eligible_for_budget_and_objective === true && qualification.unit === 'EUR' &&
    summary?.currency === 'EUR' && summary?.total?.status === 'calculated' && typeof value === 'string' &&
    qualification.present_value === value && regionalization.regionalized_present_value === value &&
    summary.unregionalized_total?.status === 'calculated' &&
    summary.unregionalized_total.present_value === regionalization.unregionalized_present_value;
}

function renderCostCategories(doc, container, summary, currency, caption) {
  const table = element(doc, 'table', undefined, container, 'lcc-cost-table');
  element(doc, 'caption', caption, table);
  const head = element(doc, 'tr', undefined, element(doc, 'thead', undefined, table));
  for (const label of ['Cost category', 'Coverage', 'Present value']) {
    const th = element(doc, 'th', label, head);
    th.scope = 'col';
  }
  const body = element(doc, 'tbody', undefined, table);
  for (const [key, label] of Object.entries(costLabels)) {
    const matches = (Array.isArray(summary.categories) ? summary.categories : []).filter(row => row?.category === key);
    const row = matches.length === 1 ? matches[0] : {status: 'unavailable'};
    const tr = element(doc, 'tr', undefined, body);
    const name = element(doc, 'th', label, tr);
    name.scope = 'row';
    const usable = usableStatus(row.status) && !['sensitivity_only', 'maintenance_sensitivity'].includes(row.purpose);
    const partial = !usable && ['unavailable', 'partial', 'partially_available'].includes(row.status) &&
      !['sensitivity_only', 'maintenance_sensitivity'].includes(row.purpose) &&
      moneyText(row.known_present_value_subtotal, currency) !== 'Unavailable';
    const coverage = element(doc, 'td', partial ? 'Known subtotal' : statusLabels[row.status] ?? 'Status not recognised', tr);
    issues(doc, coverage, row.missing_inputs);
    const cell = element(doc, 'td', undefined, tr);
    if (['unsplittable', 'inseparable', 'inseparable_joint_charge'].includes(row.status)) element(doc, 'span', 'Not separately priced', cell);
    else if (usable || partial) amount(doc, cell, partial ? row.known_present_value_subtotal : row.present_value, currency, true);
    else element(doc, 'span', 'No qualified amount', cell, 'subtle');
  }

  const combined = summary.combined_demolition_disposal;
  if (combined && combined.status !== 'not_applicable') {
    const joint = element(doc, 'section', undefined, container, 'lcc-combined');
    element(doc, 'h4', 'Combined demolition and disposal', joint);
    amount(doc, joint, combined.present_value, currency, usableStatus(combined.status));
    element(doc, 'p', 'This indivisible service amount is recorded once. It is not added again under either separate category.', joint, 'subtle');
    issues(doc, joint, combined.missing_inputs);
  }
}

function renderCostEvents(doc, container, summary, currency) {
  if (Array.isArray(summary.events) && summary.events.length) {
    const events = element(doc, 'details', undefined, container);
    element(doc, 'summary', 'Work-event views · already included in the same cashflows', events);
    element(doc, 'p', 'These views are not additional costs. A shared physical work package may appear in more than one view.', events, 'subtle');
    for (const [index, event] of summary.events.entries()) {
      const row = element(doc, 'section', undefined, events, 'lcc-event-result');
      const kind = {initial_installation: 'Initial construction', replacement: 'Replacement work',
        maintenance: 'Maintenance work', terminal: 'End-of-study removal'}[event.kind] ?? 'Related work';
      element(doc, 'h4', `Work event ${index + 1} · ${kind}`, row);
      amount(doc, row, event.cost?.present_value, currency, usableStatus(event.cost?.status));
      issues(doc, row, event.cost?.missing_inputs);
      if (event.duplicate_of) element(doc, 'p', 'Shared physical event: its cashflows are counted once in the lifecycle total.', row);
      if (event.scaffold_allocation?.status === 'unallocated') {
        element(doc, 'p', 'Scaffolding cost remains at work-package level; object allocation is unavailable.', row);
        issues(doc, row, event.scaffold_allocation.missing_inputs);
      }
    }
  }
}

const sourcePriceMethod = 'mas-lcc-relative-source-price-as-published-reporting/1.0';
function renderSourcePriceSummary(container, summary, economicProfile, primaryMaintenance, regional, qualification, scope) {
  const doc = container.ownerDocument, currency = summary.currency;
  const exactRef = ref => Number.isSafeInteger(ref?.bytes) && ref.bytes > 0 && /^[a-f0-9]{64}$/.test(ref?.sha256 ?? '');
  const digest = value => /^[a-f0-9]{64}$/.test(value ?? '');
  const savedScope = typeof scope?.data_ref?.record_id === 'string' && scope.data_ref.record_id.length > 0 &&
    scope.qualification_ref?.record_id === scope.data_ref.record_id && digest(scope.data_ref.sha256) &&
    scope.qualification_ref.sha256 === scope.data_ref.sha256 &&
    scope.data_pointer === '/input_binding/runtime_inputs/project_join/monetary_scope/data' &&
    scope.qualification_pointer === '/input_binding/runtime_inputs/project_join/monetary_scope/qualification' &&
    digest(scope.data_sha256) && digest(scope.qualification_sha256);
  const bound = economicProfile?.method_id === sourcePriceMethod &&
    scope?.schema_version === 'mas-lcc-source-price-reporting-result-scope/1.0' && scope.method_id === sourcePriceMethod &&
    exactRef(scope.method_ref) && (savedScope || !scope.data_ref?.record_id && !scope.qualification_ref?.record_id &&
      exactRef(scope.data_ref) && exactRef(scope.qualification_ref)) &&
    regional?.status === 'not_applied_source_geographic_adjustment_unavailable' &&
    regional.application_count === 0 && regional.factor === null && regional.factor_ref === null &&
    regional.regionalized_present_value === null && qualification?.eligible_for_budget_and_objective === false &&
    ['source_price_complete', 'source_price_partial'].includes(qualification.status) &&
    summary.total?.price_basis === 'source_price_as_published' && summary.total.regional_factor_application_count === 0;
  element(doc, 'h3', 'Lifecycle costs', container);
  if (!bound) {
    element(doc, 'p', 'Source-price assessment unavailable.', container);
    return;
  }
  element(doc, 'p', 'Present value · Source prices · No regional adjustment', container, 'subtle');
  const scopedEligible = qualification.eligible_for_scoped_lcc === true ||
    !Object.hasOwn(qualification, 'eligible_for_scoped_lcc') && qualification.status === 'source_price_complete';
  const complete = scopedEligible && qualification.status === 'source_price_complete' && summary.total.status === 'calculated' &&
    typeof qualification.source_price_total === 'string' && qualification.source_price_total === summary.total.present_value;
  const subtotal = qualification.status === 'source_price_partial' &&
    typeof qualification.known_source_price_subtotal === 'string' &&
    qualification.known_source_price_subtotal === summary.total.known_present_value_subtotal;
  const total = element(doc, 'section', undefined, container, 'lcc-total');
  element(doc, 'h4', complete ? 'Lifecycle cost' : 'Known costs · incomplete', total);
  amount(doc, total, complete ? qualification.source_price_total : qualification.known_source_price_subtotal,
    currency, complete || subtotal);
  issues(doc, total, summary.total.missing_inputs);
  renderCostCategories(doc, container, summary, currency, 'Six cost categories · present value');
  renderCostEvents(doc, container, summary, currency);
  const assumptions = element(doc, 'details', undefined, container);
  element(doc, 'summary', 'Calculation assumptions', assumptions);
  const terms = element(doc, 'dl', undefined, assumptions);
  for (const [label, key] of [['Study period · years', 'study_period_years'],
    ['Annual growth rate', 'annual_growth_rate'], ['Annual discount rate', 'annual_discount_rate']]) {
    element(doc, 'dt', label, terms);
    element(doc, 'dd', economicProfile[key] ?? 'Not recorded', terms);
  }
  const fixed = primaryMaintenance?.fixed_base;
  if (fixed?.basis_kind === 'fixed_initial_material_installation_plus_construction_scaffolding_net' &&
      fixed.version === '2.0' && fixed.unit === 'EUR' && fixed.fixed_within_frozen_assessment === true) {
    const details = element(doc, 'details', undefined, container);
    element(doc, 'summary', 'Maintenance basis', details);
    amount(doc, details, fixed.B0_lexeme, currency, true);
    element(doc, 'p', 'Year-zero installation and initial scaffolding, counted once.', details, 'subtle');
  }
  element(doc, 'p', 'SIRADOS service-price screening. Not a regionalized budget.', container, 'subtle');
}

function renderCostSummary(container, summary, economicProfile = null, primaryMaintenance = null, regionalization = null, finalQualification = null, monetaryScope = null) {
  const doc = container.ownerDocument;
  container.replaceChildren();
  if (!summary || typeof summary !== 'object') {
    element(doc, 'p', 'Start an accepted analysis to read its lifecycle cost assessment.', container);
    return;
  }
  const currency = summary.currency === 'EUR' ? 'EUR' : summary.currency;
  if (typeof currency !== 'string' || !/^[A-Z]{3}$/.test(currency)) {
    element(doc, 'p', 'The assessment has no valid currency. Read the original result before using its amounts.', container);
    return;
  }
  if (economicProfile?.method_id === sourcePriceMethod || monetaryScope?.method_id === sourcePriceMethod) {
    renderSourcePriceSummary(container, summary, economicProfile, primaryMaintenance, regionalization, finalQualification, monetaryScope);
    return;
  }
  const heading = element(doc, 'div', undefined, container, 'lcc-result-heading');
  element(doc, 'h3', 'Lifecycle costs', heading);
  element(doc, 'span', statusLabels[summary.status] ?? 'Status not recognised', heading, 'badge');
  const regional = regionalization?.schema_version === 'mas-common-monetary-regionalization-result/1.0' ? regionalization : null;
  const eligibleFinal = finalRegionalTotal(summary, regional, finalQualification);
  element(doc, 'p', regional && regional.status !== 'legacy_unregionalized' ?
    'Cost categories and work events show the same unregionalized cashflows. The common monetary regional factor is applied once to the eligible total by the original Owner. Do not add the two views or apply the factor again.' :
    'Cost categories and work events are two views of the same recorded cashflows. Do not add the views together. Their historical price basis does not establish a currently qualified regionalized total.', container, 'subtle');
  element(doc, 'p', 'Mittel-based cost: estimated material supply-and-installation service cost based on SIRADOS market reference prices. Mittel remains the reference unit price of the described service; its compatible actual service quantity yields the cost estimate. This early-design estimate is not a project-specific awarded bid or settled invoice.', container, 'subtle');

  renderCostCategories(doc, container, summary, currency, regional && regional.status !== 'legacy_unregionalized' ?
    'Six cost categories · unregionalized present value' : 'Six cost categories · original recorded present value');
  const total = summary.total;
  const totalBox = element(doc, 'section', undefined, container, 'lcc-total');
  const originalTotal = summary.unregionalized_total ?? (regional?.status === 'legacy_unregionalized' ? total : null);
  if (originalTotal) {
    element(doc, 'h4', 'Original unregionalized total · present value', totalBox);
    amount(doc, totalBox, originalTotal.present_value, currency, usableStatus(originalTotal.status));
    element(doc, 'p', 'This original sum is retained for traceability. It is not substituted for the final regionalized LCC or an absolute budget value.', totalBox, 'subtle');
    issues(doc, totalBox, originalTotal.missing_inputs);
  } else if (!regional) {
    element(doc, 'h4', 'Original recorded lifecycle amount · historical basis', totalBox);
    amount(doc, totalBox, total?.present_value, currency, usableStatus(total?.status));
    element(doc, 'p', 'Regionalization is unconfirmed for this historical record. Its original amount remains visible; no factor of 1 or current budget eligibility is inferred.', totalBox, 'subtle');
  }
  element(doc, 'h4', 'Final lifecycle total · regionalized present value', totalBox);
  amount(doc, totalBox, total?.present_value, currency, eligibleFinal);
  element(doc, 'p', eligibleFinal ?
    'The original Owner marks this saved final amount eligible for its bound budget and objective scope. The page does not multiply a factor, reconstruct a total, run a constraint or execute optimisation.' :
    'A qualified final regionalized LCC is unavailable. The supported original costs retain their own scope and cannot replace the final amount for a budget or objective.', totalBox, 'subtle');
  if (!usableStatus(total?.status)) {
    element(doc, 'p', 'A complete lifecycle total is unavailable. Supported individual costs remain visible.', totalBox);
  }
  issues(doc, totalBox, total?.missing_inputs);
  const factor = regional?.factor;
  const factorInfo = element(doc, 'dl', undefined, totalBox, 'package-status');
  const missingValue = 'Not recorded by the original Owner';
  for (const [label, text] of [
    ['Common monetary factor kr · dimensionless', factor?.unit === '1' ? factor.value_lexeme ?? missingValue : missingValue],
    ['Factor identity / version', factor?.factor_id && factor?.factor_version ? `${factor.factor_id} / ${factor.factor_version}` : missingValue],
    ['Source region → assessed region', factor?.source_region_id && factor?.target_region_id ? `${factor.source_region_id} → ${factor.target_region_id}` : missingValue],
    ['Source version / date', factor?.source_version && factor?.source_date ? `${factor.source_version} / ${factor.source_date}` : missingValue],
    ['Validity interval', factor?.valid_from && factor?.valid_until ? `${factor.valid_from} → ${factor.valid_until}` : missingValue],
    ['Applicability', typeof factor?.applicability === 'string' ? factor.applicability : factor?.applicability ? JSON.stringify(presentationEvidence(factor.applicability)) : missingValue],
  ]) { element(doc, 'dt', label, factorInfo); element(doc, 'dd', englishText(text, missingValue), factorInfo); }
  const gaps = [...(Array.isArray(regional?.missing_requirements) ? regional.missing_requirements : [])];
  if (finalQualification?.eligible_for_budget_and_objective !== true && finalQualification?.reason) gaps.push(finalQualification.reason);
  if (gaps.length) {
    const list = element(doc, 'ul', undefined, totalBox, 'lcc-missing');
    for (const gap of gaps) element(doc, 'li', englishText(typeof gap === 'string' ? gap :
      gap?.message ?? gap?.label ?? [gap?.field, gap?.reason].filter(Boolean).join(' · '),
      'An exact regional factor, applicability or final-result qualification is missing; read its original reference.'), list);
  }
  const regionalRefs = element(doc, 'details', undefined, totalBox);
  element(doc, 'summary', 'Original regional factor, source, scope and final qualification', regionalRefs);
  element(doc, 'pre', JSON.stringify(presentationEvidence({regionalization, final_lcc_qualification: finalQualification}), null, 2), regionalRefs);
  if (['mas-primary-fixed-initial-install-scaffold-maintenance-nominal-0p1-50y/2.0',
      'mas-primary-fixed-initial-install-scaffold-maintenance-regional-nominal-0p1-50y/3.0',
      'mas-primary-fixed-initial-install-scaffold-maintenance-regional-relative-0p1-50y/4.0'].includes(primaryMaintenance?.method_id)) {
    const fixed = primaryMaintenance.fixed_base;
    const exact = fixed?.basis_kind === 'fixed_initial_material_installation_plus_construction_scaffolding_net' &&
      fixed.version === '2.0' && fixed.unit === 'EUR' && fixed.fixed_within_frozen_assessment === true &&
      typeof fixed.B0_lexeme === 'string' && /^\d+(?:\.\d+)?$/.test(fixed.B0_lexeme);
    element(doc, 'h4', 'Fixed initial maintenance base · B0', container);
    const dl = element(doc, 'dl', undefined, container, 'package-status');
    for (const [label, text] of [
      ['Saved base · net EUR at year zero', exact ? moneyText(fixed.B0_lexeme, 'EUR') : 'Unavailable'],
      ['Time origin', economicProfile?.time_basis === 'relative_study_years' ? 'Relative study year 0 · initial installation' : fixed?.valuation_date ?? 'Not recorded by the original Owner'],
    ]) { element(doc, 'dt', label, dl); element(doc, 'dd', text, dl); }
    element(doc, 'p', 'B0 comprises the same assessed scope’s year-zero net material supply-and-installation service costs plus eligible construction-phase scaffolding, including erection, provision or rental, and initial dismantling. Shared and bundled service coverage is counted once; unsupported allocation remains unavailable.', container, 'subtle');
    element(doc, 'p', 'The base remains fixed and unregionalized within this frozen assessment. Replacement scaffolding enters its bound event cashflows once and does not raise or reset B0. A detailed maintenance plan replaces an overlapping generic estimate.', container, 'subtle');
    element(doc, 'p', 'This is a DGNB-informed research adaptation for the declared assessment scope, not a complete DGNB certification assessment or a measured material-specific maintenance rate. The webpage reads the saved B0; it does not add costs or reconstruct the base.', container, 'subtle');
    if (!exact) element(doc, 'p', 'The original Owner has not supplied a usable fixed base. Missing coverage or a missing amount is unavailable, not zero.', container, 'subtle');
    const refs = element(doc, 'details', undefined, container);
    element(doc, 'summary', 'Original fixed-base amount, coverage and excluded later-event references', refs);
    element(doc, 'pre', JSON.stringify(presentationEvidence(primaryMaintenance), null, 2), refs);
  }
  renderCostEvents(doc, container, summary, currency);

  const profile = economicProfile ?? summary.profile;
  if (profile) {
    const details = element(doc, 'details', undefined, container);
    element(doc, 'summary', 'Economic scenario and original amounts', details);
    const dl = element(doc, 'dl', undefined, details);
    for (const [label, key] of [
      ['Scenario', 'profile_id'], ['Version', 'profile_version'], ['Annual nominal growth rate', 'annual_growth_rate'],
      ['Annual nominal discount rate', 'annual_discount_rate'],
      ...(profile.time_basis === 'relative_study_years' ? [
        ['Time basis', 'time_basis'], ['Clock origin', 'origin'], ['Study period · years', 'study_period_years'],
      ] : [['Historical valuation date', 'valuation_date'], ['Historical year-fraction basis', 'year_fraction_basis']]),
    ]) {
      element(doc, 'dt', label, dl);
      element(doc, 'dd', profile[key] ?? 'Not recorded', dl);
    }
    element(doc, 'p', profile.time_basis === 'relative_study_years' ?
      'This research uses relative study years 0–50. Calendar construction and valuation dates are not required. Quotation year and month are retained as source information; they are not a building-price-index adjustment. Matching rates alone do not establish comparable scope or source applicability.' :
      'Historical price-base dates and payment dates are retained separately in each cashflow. Matching rates alone do not imply matching elapsed times.', details, 'subtle');
  }
}


// A recorded partial assessment is displayed as such; it is never promoted to
// an accepted result or used to populate another run, freeze or input revision.
function selectRecordedPartialLifecycleResult(state, role) {
  const original = state?.roles?.economic_assessment;
  const receipt = role?.owner_receipt;
  const selected = role?.inputs?.lcc_selection;
  if (!original || canonicalView(original) !== canonicalView(role) ||
      role.result_status !== 'partial' || role.operation_outcome !== 'settled' ||
      role.persistence?.status !== 'confirmed_original_store_readback' ||
      role.persistence.original_store_persisted !== true ||
      receipt?.status !== 'completed' || receipt.original_store_persisted !== true ||
      !selected) return null;
  const payload = selectRunLifecycleResult(state, role.result_refs);
  if (!payload || !(payload.method_id === 'mas-lcc-service-cashflow/1.0' ||
      payload.method_id === sourcePriceMethod && payload.monetary_scope?.method_id === sourcePriceMethod &&
      payload.economic_profile?.method_id === sourcePriceMethod) ||
      !['unavailable', 'partial', 'partially_available'].includes(payload.cost_summary?.total?.status) ||
      payload.result_id !== receipt.result_id || payload.result_sha256 !== receipt.result_sha256 ||
      payload.result_id !== role.persistence.result_id || payload.result_sha256 !== role.persistence.result_sha256 ||
      payload.freeze_token !== selected.freeze_token ||
      payload.event_revision_token !== selected.event_revision_token ||
      payload.economic_profile_token !== selected.economic_profile_token ||
      canonicalView(payload.freeze_ref) !== canonicalView(selected.freeze_ref) ||
      canonicalView(payload.instance_refs) !== canonicalView(selected.instance_refs)) return null;
  return payload;
}

return {costLabels, moneyText, renderCostSummary, selectRunLifecycleResult, selectRecordedPartialLifecycleResult, finalRegionalTotal};
})();
const {selectCurrentCostResult, createLifecycleController} = (() => {
const endpoint = 'material-pipeline/lifecycle-cost';
const terminal = new Set(['saved', 'completed', 'rejected']);
const validId = value => typeof value === 'string' && /^[A-Za-z0-9_:-]{1,200}$/.test(value) && !['capabilities','events','calculate','recover','results','operations'].includes(value);
const operationKey = 'mas-lcc-pending-operation-v1';

function selectCurrentCostResult(rows, selection) {
  const matches = (Array.isArray(rows) ? rows : []).filter(row =>
    row?.original_store_persisted === true &&
    row.selection_status === 'current_for_selection' &&
    row.freeze_token === selection.freezeToken &&
    row.event_revision_token === selection.eventRevisionToken &&
    row.economic_profile_token === selection.profileToken &&
    typeof row.result_id === 'string' && row.result_id.length > 0 &&
    typeof row.result_sha256 === 'string' && /^[0-9a-f]{64}$/.test(row.result_sha256));
  return matches.length === 1 ? matches[0] : null;
}

// The original Owner owns validation, persistence, scientific qualification and
// computation. This controller only submits explicit inputs and reads results.
function createLifecycleController({request, storage, newId, onChange = () => {}}) {
  const state = {
    capabilities: null, eventSets: [], results: [], operations: [],
    selection: {freezeToken: '', eventRevisionToken: '', profileToken: ''},
    pending: null, operationResult: null, busy: false, error: null, closed: false,
    recoveryBlocked: false,
    standardSelection: {scenarioId: '', scenarioVersion: '', baselineResultId: '', baselineResultSha256: ''},
    standardResultId: '', standardReadConfirmed: false,
  };
  try {
    const old = JSON.parse(storage?.getItem(operationKey) ?? 'null');
    if (old && validId(old.request_id) && typeof old.freeze_token === 'string') state.pending = old;
    else if (old) {
      state.recoveryBlocked = true;
      state.error = 'An interrupted operation reference cannot be read. Select its original operation from the service before saving again.';
    }
  } catch {
    state.recoveryBlocked = true;
    state.error = 'The previous operation reference could not be read. Recover the original operation before saving again.';
  }
  const emit = () => { if (!state.closed) onChange(state); };
  const persist = () => {
    if (state.pending) storage?.setItem(operationKey, JSON.stringify(state.pending));
    else storage?.removeItem(operationKey);
  };
  function acceptOperation(value, expected) {
    if (!value || typeof value !== 'object' || value.request_id !== expected.request_id ||
        typeof value.status !== 'string') throw Error('The service did not confirm the original operation identity.');
    if (value.freeze_token !== undefined && value.freeze_token !== expected.freeze_token &&
        !(expected.standard_sensitivity && value.freeze_token === null)) {
      throw Error('The returned operation belongs to a different frozen analysis.');
    }
    if (['saved', 'completed'].includes(value.status) && value.original_store_persisted !== true) {
      throw Error('The service has not confirmed persistence in the original Store.');
    }
    if (expected.standard_sensitivity && ['saved', 'completed'].includes(value.status)) {
      if (!sensitivityBindingMatches(value.standard_sensitivity, expected.standard_sensitivity) ||
          typeof value.result_id !== 'string' || !/^[0-9a-f]{64}$/.test(value.result_sha256 ?? '')) {
        throw Error('The saved scenario result does not match the original requested baseline and scenario. Read the original operation before continuing.');
      }
      state.standardResultId = value.result_id;
    }
    state.operationResult = value;
    if (terminal.has(value.status)) {
      state.pending = null;
      if (value.status !== 'rejected' && value.event_revision_token &&
          state.selection.freezeToken === expected.freeze_token) {
        state.selection.eventRevisionToken = value.event_revision_token;
      }
    } else state.pending = expected;
    persist();
  }
  async function work(action) {
    if (state.busy || state.closed) return;
    state.busy = true; state.error = null; emit();
    try { return await action(); }
    catch (error) { state.error = error?.message ?? 'The original service could not complete this request.'; }
    finally { state.busy = false; emit(); }
  }
  async function read() {
    state.standardReadConfirmed = false;
    const [cap, events, results] = await Promise.all([
      request(`${endpoint}/capabilities`), request(`${endpoint}/events`), request(`${endpoint}/results`),
    ]);
    if (!cap || !Array.isArray(cap.freeze_options) || !Array.isArray(cap.profile_options) ||
        !Array.isArray(events?.event_sets) || !Array.isArray(results?.results)) {
      throw Error('The lifecycle service returned an incomplete input or result list.');
    }
    state.capabilities = cap; state.eventSets = events.event_sets; state.results = results.results;
    state.standardReadConfirmed = true;
    state.operations = Array.isArray(events.operations) ? events.operations : [];
    if (state.pending) {
      const original = state.pending;
      acceptOperation(await request(`${endpoint}/operations/${encodeURIComponent(original.request_id)}`), original);
    }
  }
  function selectFreeze(token) {
    if (state.busy || !state.capabilities?.freeze_options.some(row => row.token === token)) {
      throw Error('Select a frozen analysis offered by the original service.');
    }
    const current = state.eventSets.filter(row => row.freeze_token === token &&
      row.selection_status === 'current_for_freeze' && row.original_store_persisted === true);
    state.selection.freezeToken = token;
    state.selection.eventRevisionToken = current.length === 1 ? current[0].event_revision_token : '';
    state.selection.profileToken = current.length === 1 ? current[0].economic_profile_token ?? '' : '';
    state.operationResult = null;
    emit();
    return current.length === 1 ? current[0].event_set : null;
  }
  function selectProfile(token) {
    if (state.busy) throw Error('Wait for the current input operation before changing its economic scenario.');
    if (token !== '' && !state.capabilities?.profile_options.some(row => row.token === token)) {
      throw Error('Select an economic scenario offered by the original service.');
    }
    state.selection.profileToken = token; emit();
  }
  function selectStandardScenario(id, version) {
    if (state.busy) throw Error('Wait for the current operation before changing the scenario.');
    if (id === '' && version === '') {
      state.standardSelection.scenarioId = ''; state.standardSelection.scenarioVersion = ''; emit(); return;
    }
    const rows = state.capabilities?.standard_sensitivity?.profiles ?? [];
    if (!rows.some(row => row.scenario_id === id && row.scenario_version === version)) {
      throw Error('Choose a versioned standard scenario offered by the original Owner.');
    }
    state.standardSelection.scenarioId = id; state.standardSelection.scenarioVersion = version; emit();
  }
  function selectStandardBaseline(id) {
    if (state.busy) throw Error('Wait for the current operation before changing its baseline.');
    if (id === '') {
      state.standardSelection.baselineResultId = ''; state.standardSelection.baselineResultSha256 = ''; emit(); return;
    }
    const rows = state.capabilities?.standard_sensitivity?.baseline_options ?? [];
    const matches = rows.filter(row => row.result_id === id && /^[0-9a-f]{64}$/.test(row.result_sha256 ?? ''));
    if (matches.length !== 1) throw Error('Choose an exact saved baseline offered by the original Owner.');
    state.standardSelection.baselineResultId = id;
    state.standardSelection.baselineResultSha256 = matches[0].result_sha256; emit();
  }
  function selectStandardResult(id) {
    if (id === '') { state.standardResultId = ''; emit(); return; }
    if (!savedSensitivityResult(state.results, id)) throw Error('Choose an original saved scenario result returned by the Owner.');
    state.standardResultId = id; emit();
  }
  async function runStandardSensitivity() {
    return work(async () => {
      if (state.pending || state.recoveryBlocked) throw Error('Read or recover the original unfinished operation before running another scenario.');
      const command = standardSensitivityCommand(state, newId());
      const baseline = state.capabilities.standard_sensitivity.baseline_options.find(row =>
        row.result_id === command.baseline_result_id && row.result_sha256 === command.baseline_result_sha256);
      const original = {request_id: command.request_id, freeze_token: baseline.freeze_token,
        standard_sensitivity: {scenario_id: command.scenario_id, scenario_version: command.scenario_version,
          baseline_result_id: command.baseline_result_id, baseline_result_sha256: command.baseline_result_sha256}};
      state.pending = original; persist();
      try {
        const value = await request(`${endpoint}/calculate`, {method: 'POST', body: command});
        acceptOperation(value, original);
        if (!state.pending) await read();
      } catch (error) {
        const rejected = error?.ownerResponse;
        if (rejected?.status === 'rejected' && rejected.no_operation === true) {
          state.pending = null;
          state.operationResult = {...rejected, request_id: original.request_id, client_correlated_rejection: true};
          persist();
        } else {
          if (state.pending) state.operationResult = {...original, status: 'unknown', no_operation: false, recovery_available: false};
          throw error;
        }
      }
    });
  }
  async function save(eventSet) {
    return work(async () => {
      if (state.pending) throw Error('Read or recover the original unfinished operation before saving again.');
      if (state.recoveryBlocked) throw Error('Select and read the original interrupted operation before saving again.');
      if (state.capabilities?.save_available !== true) throw Error('Event input is not available for this assessment. Read the missing requirements.');
      if (!state.selection.freezeToken) throw Error('Select the frozen analysis for these work events.');
      const id = newId();
      if (!validId(id)) throw Error('A valid operation reference could not be created.');
      const original = {request_id: id, freeze_token: state.selection.freezeToken};
      state.pending = original;
      // Store the reference before POST. Failure to retain it prevents submission.
      persist();
      try {
        const value = await request(`${endpoint}/events`, {method: 'POST', body: {
          schema_version: 'mas-lcc-project-events-save/2.0',
          ...original,
          expected_revision_token: state.selection.eventRevisionToken || null,
          economic_profile_token: state.selection.profileToken || null,
          event_set: eventSet,
        }});
        acceptOperation(value, original);
        if (!state.pending) await read();
      } catch (error) {
        if (state.pending) state.operationResult = {
          ...original, status: 'unknown', no_operation: false, recovery_available: false,
        };
        throw error;
      }
    });
  }
  async function recover() {
    return work(async () => {
      const original = state.pending;
      if (!original || state.operationResult?.recovery_available !== true) {
        throw Error('Read the original operation before requesting recovery.');
      }
      const value = await request(`${endpoint}/recover`, {method: 'POST', body: {
        schema_version: 'mas-lcc-operation-recover/1.0', request_id: original.request_id,
      }});
      acceptOperation(value, original);
      if (!state.pending) await read();
    });
  }
  function selectOperation(requestId) {
    const row = state.operations.find(item => item.request_id === requestId);
    if (!row || !validId(row.request_id) || typeof row.freeze_token !== 'string') {
      throw Error('Select an operation returned by the original service.');
    }
    if (state.pending && state.pending.request_id !== row.request_id) {
      throw Error('Resolve the selected unfinished operation before switching to another.');
    }
    state.pending = {request_id: row.request_id, freeze_token: row.freeze_token};
    state.recoveryBlocked = false;
    state.operationResult = row; persist(); emit();
  }
  return {
    state, selectFreeze, selectProfile, selectOperation, save, recover,
    selectStandardScenario, selectStandardBaseline, selectStandardResult, runStandardSensitivity,
    refresh: () => work(read),
    currentResult: () => selectCurrentCostResult(state.results, state.selection),
    destroy() { state.closed = true; },
  };
}

return {selectCurrentCostResult, createLifecycleController};
})();
const {editableEventSet, prepareEditableEventSet, mountLifecycle} = (() => {

const kinds = [
  ['initial_installation', 'Initial construction'],
  ['replacement', 'Replacement work'],
  ['maintenance', 'Maintenance work'],
  ['terminal', 'End-of-study removal'],
];
const operations = {
  installation: 'Installation', maintenance: 'Maintenance',
  scaffold_setup: 'Scaffold erection', scaffold_rental: 'Scaffold rental',
  scaffold_dismantling: 'Scaffold dismantling', demolition: 'Demolition', disposal: 'Disposal',
  scaffold_alteration: 'Scaffold alteration', scaffold_additional_service: 'Additional scaffold service',
};
const clone = value => JSON.parse(JSON.stringify(value));
const decimal = value => /^(0|[1-9]\d*)(\.\d+)?$/.test(value);

function editableEventSet(value) {
  if (value?.schema_version && value.schema_version !== 'mas-lcc-relative-project-event-set/2.0') return clone(value);
  return {
    schema_version: value?.schema_version ?? 'mas-lcc-relative-project-event-set/2.0',
    time_basis: value?.time_basis ?? 'relative_study_years', origin: value?.origin ?? 'initial_installation',
    study_period_years: value?.study_period_years ?? 50, assessment_scope: value?.assessment_scope ?? 'new_design',
    events: Array.isArray(value?.events) ? value.events.map(event => ({
      event_id: event.event_id, project_fields: clone(event.project_fields),
    })) : [],
  };
}

function prepareEditableEventSet(value) {
  const result = editableEventSet(value);
  if (result.schema_version !== 'mas-lcc-relative-project-event-set/2.0') {
    throw Error('Calendar-based saved inputs remain historical records. Select a new frozen analysis for relative study years.');
  }
  if (result.time_basis !== 'relative_study_years' || result.origin !== 'initial_installation' ||
      result.study_period_years !== 50 || result.assessment_scope !== 'new_design') {
    throw Error('Use the Owner’s relative study years 0–50 for a new-design assessment.');
  }
  for (const event of result.events) {
    const p = event.project_fields;
    if (!kinds.some(([kind]) => kind === p.kind)) throw Error('Choose the type of every work event.');
    if (p.occurrence_date != null || p.payment_date != null || (p.services ?? []).some(line => line.payment_date != null)) {
      throw Error('Calendar dates remain in their historical records; they are not converted into relative study years.');
    }
    if (!p.object_tokens?.length) throw Error('Select the objects served by every work event.');
    for (const line of p.services ?? []) {
      if (!line.service_token || !line.operations?.length || !line.object_tokens?.length) {
        throw Error('Each service needs a qualified service and its covered objects.');
      }
    }
    if (p.notes === '') delete p.notes;
    const scaffold = p.scaffolding;
    if (!['initial_installation','replacement'].includes(p.kind)) {
      if (scaffold != null) throw Error('Historical scaffolding assumptions require a new two-phase revision.');
      delete p.scaffolding; continue;
    }
    if (!scaffold) continue;
    for (const key of ['work_zone', 'system_token', 'load_class', 'width_m',
      'coverage_geometry_token', 'duration_weeks', 'sharing_basis']) {
      if (scaffold[key] === '') delete scaffold[key];
    }
    if (!scaffold.served_object_tokens?.length) delete scaffold.served_object_tokens;
    if (scaffold.allocation) {
      if (!scaffold.allocation.rationale?.trim()) throw Error('Explain the selected allocation basis.');
      if (scaffold.allocation.method === 'explicit_weights') {
        scaffold.allocation.weights = (scaffold.allocation.weights ?? [])
          .filter(row => scaffold.served_object_tokens?.includes(row.object_token));
      }
    }
  }
  return result;
}

function mountLifecycle(document, window) {
  const host = document.getElementById('lcc-work-events');
  if (!host) return null;
  const uid = () => window.crypto.randomUUID();
  const el = (tag, text, parent, className) => {
    const node = document.createElement(tag);
    if (text !== undefined) node.textContent = text;
    if (className) node.className = className;
    parent?.appendChild(node);
    return node;
  };
  const button = (text, parent, action, className) => {
    const node = el('button', text, parent, className); node.type = 'button';
    node.addEventListener('click', action); return node;
  };
  const field = (parent, text, value, change, {type = 'text', required = false, hint = ''} = {}) => {
    const label = el('label', text, parent);
    const input = el('input', undefined, label);
    input.type = type; input.value = value ?? ''; input.required = required;
    if (type === 'text') input.maxLength = 256;
    input.addEventListener('input', () => { change(input.value); dirty = true; controls(); });
    if (hint) el('small', hint, label, 'subtle');
    return input;
  };
  const choose = (parent, text, rows, value, change) => {
    const label = el('label', text, parent);
    const select = el('select', undefined, label);
    const empty = el('option', 'Choose…', select); empty.value = '';
    for (const row of rows) {
      const option = el('option', row.label, select); option.value = row.token;
      option.disabled = row.selectable === false;
    }
    select.value = value ?? '';
    select.addEventListener('change', () => change(select.value));
    return select;
  };
  const optionsFrom = rows => rows.map(([token, label]) => ({token, label}));
  const checks = (parent, title, rows, selected, change) => {
    const group = el('fieldset', undefined, parent, 'lcc-object-options');
    el('legend', title, group);
    if (!rows.length) el('p', 'No objects are available in this frozen scope.', group, 'subtle');
    for (const row of rows) {
      const label = el('label', undefined, group);
      const input = el('input', undefined, label); input.type = 'checkbox';
      input.checked = selected.includes(row.token);
      el('span', row.label, label);
      input.addEventListener('change', () => {
        const values = new Set(selected);
        if (input.checked) values.add(row.token); else values.delete(row.token);
        selected = [...values]; change(selected); dirty = true; controls();
      });
    }
  };
  let draft = editableEventSet(null), dirty = false, loadedFreeze = '';
  const heading = el('div', undefined, host, 'section-heading');
  el('h2', 'Lifecycle work events', heading);
  const badge = el('span', 'Not read', heading, 'badge');
  el('p', 'Describe each actual work package separately within relative study years 0–50. Initial installation is year 0; replacement timing comes from the accepted service-life schedule; end-of-study work is year 50. No calendar construction year or valuation date is required.', host);
  const selectors = el('div', undefined, host, 'lcc-event-fields');
  const freezeArea = el('div', undefined, selectors), profileArea = el('div', undefined, selectors);
  const help = el('p', undefined, host, 'subtle');
  const missing = el('ul', undefined, host, 'lcc-missing');
  const history = el('div', undefined, host, 'package-history');
  const form = el('form', undefined, host); form.noValidate = false;
  const events = el('div', undefined, form, 'lcc-event-list');
  const actions = el('div', undefined, form, 'actions');
  const add = button('Add work event', actions, () => {
    draft.events.push({event_id: uid(), project_fields: {
      kind: '', occurrence_date: null, payment_date: null, study_year: null, object_tokens: [],
      schedule_event_token: null, services: [],
    }});
    dirty = true; renderEvents(); controls();
  });
  const save = el('button', 'Save work events', actions, 'primary'); save.type = 'submit';
  const refresh = button('Read saved inputs and results', actions, () => void controller.refresh());
  const recover = button('Recover original save', actions, () => void controller.recover());
  const message = el('p', 'Reading lifecycle input availability…', host); message.setAttribute('role', 'status');
  const next = el('a', 'Continue the selected analysis in the analysis workspace', host, 'button');
  next.href = '/model';
  el('p', 'Saving inputs does not calculate. The ECO role uses the accepted event revision and economic scenario when the analysis proceeds. Changed frozen assumptions require a newly accepted version.', host, 'subtle');
  const result = el('section', undefined, host);
  const reference = el('details', undefined, host);
  el('summary', 'Saved assessment reference', reference);
  const referenceText = el('dl', undefined, reference);
  const request = async (path, {method = 'GET', body} = {}) => {
    const response = await window.fetch(`/api/${path}`, {
      method, headers: {'Accept': 'application/json', ...(body === undefined ? {} : {'Content-Type': 'application/json'})},
      ...(body === undefined ? {} : {body: JSON.stringify(body)}),
      cache: 'no-store', redirect: 'error', mode: 'same-origin', credentials: 'same-origin',
    });
    if (!response.headers.get('content-type')?.includes('application/json')) throw Error('The lifecycle service response could not be read. Check the original operation before saving again.');
    const value = await response.json();
    // A typed rejection/unknown retains the original operation identity.
    if (!response.ok && !value?.request_id) {
      const error = Error(value?.message ?? (response.status === 409 ?
        'These inputs changed or require a new frozen version. Read the current inputs before continuing.' :
        'The lifecycle service is unavailable. Your entries remain in this page.'));
      error.ownerResponse = value; throw error;
    }
    return value;
  };
  let sensitivity = null;
  const controller = createLifecycleController({
    request, storage: window.sessionStorage, newId: uid,
    onChange: () => { renderSelection(); controls(); renderResult(); sensitivity?.render(); },
  });
  sensitivity = mountStandardSensitivity(document, window, controller);
  function chosenFreeze() {
    return controller.state.capabilities?.freeze_options.find(row => row.token === controller.state.selection.freezeToken);
  }
  function edit() { dirty = true; controls(); }
  function controls() {
    const state = controller.state;
    const enabled = state.capabilities?.save_available === true && !!chosenFreeze() && draft.schema_version === 'mas-lcc-relative-project-event-set/2.0';
    add.disabled = state.busy || !enabled;
    save.disabled = state.busy || !enabled || !!state.pending || state.recoveryBlocked || !dirty;
    refresh.disabled = state.busy;
    recover.hidden = !state.pending;
    recover.disabled = state.busy || state.operationResult?.recovery_available !== true;
    for (const input of events.querySelectorAll('input,select,textarea,button')) input.disabled = state.busy || !enabled;
    badge.textContent = state.pending ? 'Save outcome unconfirmed' : dirty ? 'Unsaved work events' : state.capabilities?.save_available ? 'Available' : 'Inputs needed';
    message.dataset.error = String(!!state.error);
    message.textContent = state.error ?? (state.pending ?
      'The original operation is retained. Read its status or recover it; do not submit another copy.' :
      draft.schema_version !== 'mas-lcc-relative-project-event-set/2.0' ? 'These calendar-based saved inputs are retained as history. Select a new frozen analysis to enter relative study-year work events.' :
      dirty ? 'Save these work events for the selected frozen analysis.' :
        'Saved inputs and results are read without starting a calculation.');
    form.setAttribute('aria-busy', String(state.busy));
  }
  function renderSelection() {
    const state = controller.state, cap = state.capabilities;
    freezeArea.replaceChildren(); profileArea.replaceChildren(); missing.replaceChildren(); history.replaceChildren();
    const freezeSelect = choose(freezeArea, 'Accepted frozen analysis', cap?.freeze_options ?? [], state.selection.freezeToken, token => {
      if (dirty) { message.textContent = 'Save your current changes before switching the frozen analysis.'; freezeSelect.value = state.selection.freezeToken; return; }
      try {
        const value = controller.selectFreeze(token);
        draft = editableEventSet(value); loadedFreeze = token; dirty = false; renderEvents(); controls();
      } catch (error) { freezeSelect.value = state.selection.freezeToken; message.textContent = error.message; }
    });
    freezeSelect.disabled = state.busy;
    const profileSelect = choose(profileArea, 'Economic scenario', cap?.profile_options ?? [], state.selection.profileToken, token => {
      try { controller.selectProfile(token); dirty = true; controls(); } catch (error) { message.textContent = error.message; }
    });
    profileSelect.disabled = state.busy;
    help.textContent = 'Choose an explicitly provided scenario, then save to adopt it for this analysis. No growth, discount, duration or price-base assumptions are filled automatically. An unselected scenario remains a missing input.';
    for (const item of cap?.missing_requirements ?? []) el('li', item.message ?? item.label ?? 'A qualified input is missing.', missing);
    history.hidden = !state.operations.length;
    if (state.operations.length) {
      const select = choose(history, 'Existing save operations',
        state.operations.map((row, i) => ({token: row.request_id, label: row.label ?? `Work-event save ${i + 1} · ${row.status}`})),
        state.pending?.request_id ?? '', token => {
          try { controller.selectOperation(token); void controller.refresh(); } catch (error) { message.textContent = error.message; }
        });
      select.disabled = state.busy;
    }
    if (!dirty && loadedFreeze && loadedFreeze === state.selection.freezeToken) {
      const matching = state.eventSets.filter(row => row.freeze_token === loadedFreeze &&
        row.event_revision_token === state.selection.eventRevisionToken && row.original_store_persisted);
      if (matching.length === 1) { draft = editableEventSet(matching[0].event_set); renderEvents(); }
    }
  }
  function renderResult() {
    const value = controller.currentResult();
    renderCostSummary(result, value?.cost_summary, value?.economic_profile, value?.primary_maintenance, value?.regionalization, value?.final_lcc_qualification, value?.monetary_scope);
    referenceText.replaceChildren(); reference.hidden = !value;
    if (value) for (const [label, text] of [['Method', value.method]]) {
      el('dt', label, referenceText); el('dd', text ?? 'Not recorded', referenceText);
    }
  }
  function renderEvents() {
    events.replaceChildren();
    if (draft.schema_version !== 'mas-lcc-relative-project-event-set/2.0') {
      el('p', 'Historical calendar-based work events · read only. Original dates and inputs are preserved.', events, 'subtle');
      el('pre', JSON.stringify(presentationEvidence(draft), null, 2), events);
      controls(); return;
    }
    if (!draft.events.length) el('p', 'No work events are entered for this frozen analysis.', events, 'subtle');
    const freeze = chosenFreeze(), objects = freeze?.objects ?? [];
    for (const [index, event] of draft.events.entries()) {
      const p = event.project_fields;
      const article = el('section', undefined, events, 'lcc-event');
      const title = el('div', undefined, article, 'section-heading');
      el('h3', `Work event ${index + 1}`, title);
      const remove = button('Remove from draft', title, () => { draft.events.splice(index, 1); edit(); renderEvents(); });
      remove.title = 'Changes only this unsaved draft; saved history is retained.';
      const grid = el('div', undefined, article, 'lcc-event-fields');
      choose(grid, 'Work type', optionsFrom(kinds), p.kind, value => { p.kind = value; p.schedule_event_token = null; p.study_year = null; edit(); renderEvents(); });
      const scheduled = (freeze?.schedule_events ?? []).filter(row => row.event_kind === p.kind);
      choose(grid, 'Related lifecycle event', scheduled, p.schedule_event_token, value => { p.schedule_event_token = value || null; edit(); });
      el('p', p.kind === 'initial_installation' ? 'Study year 0 · resolved by the original Owner.' :
        p.kind === 'terminal' ? 'Study year 50 · resolved by the original Owner.' :
        p.kind === 'replacement' ? 'Study year is resolved from the selected original lifecycle event.' :
        'Select the maintenance study year supplied by the original Owner.', grid, 'subtle');
      if (p.kind === 'maintenance') {
        const years = (controller.state.capabilities?.study_year_options ?? []).filter(row =>
          typeof row?.study_year === 'string' && /^(?:[1-9]|[1-4][0-9]|50)$/.test(row.study_year));
        const select = choose(grid, 'Maintenance study year', years.map(row => ({token: row.study_year, label: row.label})),
          p.study_year, value => { p.study_year = value || null; edit(); });
        select.required = true;
        if (!years.length) el('p', 'Maintenance study-year choices are unavailable from the original Owner. No year is supplied automatically.', grid, 'subtle');
      }
      checks(article, 'Objects served by this work event', objects, p.object_tokens, value => { p.object_tokens = value; });
      const serviceArea = el('div', undefined, article);
      el('h4', 'Service quantities', serviceArea);
      el('p', 'Enter each quoted service once. Erection, rental and dismantling keep separate quantities; material replacement area is not automatically scaffolding area.', serviceArea, 'subtle');
      for (const [lineIndex, line] of p.services.entries()) renderService(serviceArea, line, p, lineIndex, objects);
      button('Add service', serviceArea, () => {
        p.services.push({line_id: uid(), service_token: '', purpose: 'main_lcc', operations: [], object_tokens: [], quantity: null});
        edit(); renderEvents();
      });
      renderScaffolding(article, p, freeze, objects);
      field(article, 'Work description or remaining questions', p.notes, value => {
        if (value.trim()) p.notes = value; else delete p.notes;
      });
    }
    controls();
  }
  function renderService(parent, line, event, index, objects) {
    const panel = el('fieldset', undefined, parent, 'lcc-service-line');
    el('legend', `Service ${index + 1}`, panel);
    const list = controller.state.capabilities?.service_options ?? [];
    const selected = list.find(row => row.token === line.service_token);
    choose(panel, 'Qualified service', list, line.service_token, token => {
      const service = list.find(row => row.token === token);
      line.service_token = token;
      line.operations = Array.isArray(service?.operations) ? [...service.operations] : [];
      line.quantity = null;
      if (event.condition_inputs) delete event.condition_inputs[line.line_id];
      edit(); renderEvents();
    });
    el('p', selected ? `Covers: ${line.operations.map(key => operations[key] ?? 'Unspecified').join(', ')}. Source unit: ${unitLabel(selected.native_unit ?? 'not recorded')}.` :
      'Select a service offered for this frozen scope. Missing applicability is reported by the original service.', panel, 'subtle');
    const unit = selected?.quantity_unit ?? null;
    const quantity = field(panel, unit ? `Billing quantity · ${unitLabel(unit)}` : 'Billing quantity · unit unavailable',
      line.quantity?.value, value => {
        line.quantity = value.trim() && unit ? {value: value.trim(), unit} : null;
      }, {hint: 'Leave an unknown quantity blank. Zero is a separate, explicit quantity.'});
    quantity.inputMode = 'decimal';
    quantity.addEventListener('input', () => quantity.setCustomValidity(quantity.value && !decimal(quantity.value) ? 'Enter a non-negative decimal quantity without a unit.' : ''));
    el('p', 'Payment follows the Owner’s relative study-year convention. Quotation year and month remain source annotations; no calendar date is entered or inferred here.', panel, 'subtle');
    const conditions = selected?.required_conditions ?? [];
    if (conditions.length) {
      const conditionArea = el('fieldset', undefined, panel);
      el('legend', 'Source conditions for this service', conditionArea);
      el('p', 'Every listed condition applies. Unknown conditions remain missing inputs; a project declaration is accepted only where this service permits it.', conditionArea, 'subtle');
      for (const [conditionIndex, condition] of conditions.entries()) {
        const title = condition.label ?? `Service condition ${conditionIndex + 1}`;
        const comparison = {equals: 'Required value', at_most: 'Maximum', at_least: 'Minimum'}[condition.operator] ?? 'Source condition';
        el('p', `${title} · ${comparison}: ${condition.expected?.value ?? 'not supplied'} ${unitLabel(condition.expected?.unit)}`, conditionArea, 'subtle');
        if (!condition.allowed_evidence_bases?.includes('explicit_project_declaration')) {
          el('p', 'The original assessment requires model measurements or reviewed project evidence for this condition.', conditionArea, 'subtle');
          continue;
        }
        const input = event.condition_inputs?.[line.line_id]?.[condition.condition_id];
        const set = value => {
          event.condition_inputs ??= {};
          event.condition_inputs[line.line_id] ??= {};
          event.condition_inputs[line.line_id][condition.condition_id] = {
            value, unit: condition.expected?.unit ?? null,
          };
        };
        if (typeof condition.expected?.value === 'boolean') {
          choose(conditionArea, `${title} · project declaration`,
            optionsFrom([['true', 'Yes'], ['false', 'No']]),
            input?.value === true ? 'true' : input?.value === false ? 'false' : '',
            value => { set(value === 'true' ? true : value === 'false' ? false : null); edit(); });
        } else {
          field(conditionArea, `${title} · ${unitLabel(condition.expected?.unit ?? 'source value')}`,
            input?.value, value => set(value.trim() || null),
            {hint: 'Leave unknown values blank. A declaration does not replace the source applicability check.'});
        }
      }
    }
    choose(panel, 'Assessment use', optionsFrom([['main_lcc', 'Main lifecycle cost'], ['maintenance_sensitivity', 'Maintenance sensitivity only']]),
      line.purpose, value => { line.purpose = value; edit(); });
    checks(panel, 'Objects covered by this service', objects, line.object_tokens, value => { line.object_tokens = value; });
    button('Use the selected event objects', panel, () => { line.object_tokens = [...event.object_tokens]; edit(); renderEvents(); });
    button('Remove service from draft', panel, () => {
      event.services.splice(index, 1);
      if (event.condition_inputs) delete event.condition_inputs[line.line_id];
      edit(); renderEvents();
    });
  }
  function renderScaffolding(parent, event, freeze, objects) {
    if (!['initial_installation','replacement'].includes(event.kind)) return;
    const section = el('fieldset', undefined, parent);
    el('legend', 'Scaffolding for this work event', section);
    choose(section, 'Is scaffolding access required?', optionsFrom([['required', 'Required'], ['not_required', 'Not required for this event']]),
      event.scaffolding == null ? '' : event.scaffolding.access_required ? 'required' : 'not_required', value => {
        event.scaffolding = value === 'required' ? {access_required: true, setup_token: uid()} :
          value === 'not_required' ? {access_required: false} : null;
        edit(); renderEvents();
      });
    const scaffold = event.scaffolding;
    if (!scaffold?.access_required) {
      el('p', scaffold ? 'The assessment still checks the basis for no access. Demolition and disposal services remain separate.' :
        'Unknown access needs remain an input request.', section, 'subtle');
      return;
    }
    const grid = el('div', undefined, section, 'lcc-event-fields');
    field(grid, 'Work zone', scaffold.work_zone, value => { scaffold.work_zone = value; });
    choose(grid, 'Scaffolding system', controller.state.capabilities?.scaffold_system_options ?? [], scaffold.system_token, token => {
      const system = controller.state.capabilities.scaffold_system_options.find(row => row.token === token);
      scaffold.system_token = token;
      if (system?.load_class) scaffold.load_class = system.load_class; else delete scaffold.load_class;
      if (system?.width_m) scaffold.width_m = system.width_m; else delete scaffold.width_m;
      edit(); renderEvents();
    });
    choose(grid, 'Coverage geometry and measurement basis', freeze?.coverage_options ?? [], scaffold.coverage_geometry_token,
      value => { scaffold.coverage_geometry_token = value; edit(); });
    const weeks = field(grid, 'Rental duration · whole weeks', scaffold.duration_weeks, value => { scaffold.duration_weeks = value; },
      {hint: 'Zero rental weeks do not automatically remove erection or dismantling costs.'});
    weeks.inputMode = 'numeric';
    weeks.addEventListener('input', () => weeks.setCustomValidity(weeks.value && !/^(0|[1-9]\d*)$/.test(weeks.value) ? 'Enter a whole number of weeks, including zero.' : ''));
    checks(section, 'Objects served by this physical scaffold setup', objects, scaffold.served_object_tokens ?? [],
      value => { scaffold.served_object_tokens = value; });
    field(section, 'Basis for sharing one continuous setup', scaffold.sharing_basis, value => { scaffold.sharing_basis = value; },
      {hint: 'Separate actual setups and work in different years are separate work packages.'});
    const allocation = scaffold.allocation ?? {};
    choose(section, 'Allocate the work-package amount', optionsFrom([
      ['service_area', 'By qualified non-overlapping served areas'],
      ['explicit_weights', 'By documented project weights'],
      ['unallocated', 'Keep the whole package unallocated'],
    ]), allocation.method, value => {
      scaffold.allocation = {method: value, rationale: allocation.rationale ?? ''}; edit(); renderEvents();
    });
    if (scaffold.allocation) {
      field(section, 'Allocation basis', scaffold.allocation.rationale, value => { scaffold.allocation.rationale = value; });
      if (scaffold.allocation.method === 'explicit_weights') {
        scaffold.allocation.weights ??= [];
        for (const token of scaffold.served_object_tokens ?? []) {
          const object = objects.find(row => row.token === token);
          const prior = scaffold.allocation.weights.find(row => row.object_token === token);
          field(section, `${object?.label ?? 'Selected object'} · share between 0 and 1`, prior?.weight, value => {
            scaffold.allocation.weights = scaffold.allocation.weights.filter(row => row.object_token !== token);
            if (value.trim()) scaffold.allocation.weights.push({object_token: token, weight: value.trim()});
          });
        }
      } else if (scaffold.allocation.method === 'service_area') {
        el('p', 'The Owner checks the frozen served-area partition, identical work conditions and complete, non-overlapping coverage. Billing area is kept separately. Missing evidence leaves the package unallocated.', section, 'subtle');
      }
    }
  }
  form.addEventListener('submit', async event => {
    event.preventDefault();
    if (!form.reportValidity()) return;
    let prepared;
    try { prepared = prepareEditableEventSet(draft); }
    catch (error) { message.textContent = error.message; return; }
    const revision = JSON.stringify(draft);
    await controller.save(prepared);
    if (!controller.state.pending && controller.state.operationResult?.status !== 'rejected' &&
        controller.state.operationResult?.original_store_persisted === true && JSON.stringify(draft) === revision) {
      dirty = false; await controller.refresh();
    }
    controls();
  });
  void controller.refresh();
  return {controller, getDraft: () => clone(draft), destroy: () => controller.destroy()};
}

return {editableEventSet, prepareEditableEventSet, mountLifecycle};
})();

export {costLabels, moneyText, renderCostSummary, selectRunLifecycleResult, selectRecordedPartialLifecycleResult, selectCurrentCostResult, createLifecycleController, editableEventSet, prepareEditableEventSet, mountLifecycle};
if (typeof document !== 'undefined' && document.getElementById('lcc-work-events')) mountLifecycle(document, window);

// One selected research hypothesis, explicitly submitted through the same
// original lifecycle controller. No rates or project facts are sent by Web.
export function sensitivityBindingMatches(value, expected) {
  return !!value && value.scenario_id === expected.scenario_id &&
    value.scenario_version === expected.scenario_version &&
    value.baseline_result_ref?.result_id === expected.baseline_result_id &&
    value.baseline_result_ref?.sha256 === expected.baseline_result_sha256 &&
    value.project_facts_changed === false && value.ENV_calculation_called === false;
}

export function standardSensitivityCommand(state, requestId) {
  const cap = state.capabilities?.standard_sensitivity, selected = state.standardSelection;
  if (state.standardReadConfirmed !== true || cap?.execution_available !== true ||
      state.capabilities?.fixture_only === true || cap.fixture_only === true) {
    throw Error('Standard sensitivity is unavailable. Read the original Owner qualification requirements.');
  }
  const profiles = (Array.isArray(cap.profiles) ? cap.profiles : []).filter(row =>
    row.scenario_id === selected.scenarioId && row.scenario_version === selected.scenarioVersion);
  const profile = profiles.length === 1 ? profiles[0] : null;
  const baselines = (cap.baseline_options ?? []).filter(row => row.result_id === selected.baselineResultId &&
    row.result_sha256 === selected.baselineResultSha256);
  if (profile?.available !== true || profile.fixture_only === true || baselines.length !== 1 ||
      typeof profile.scenario_id !== 'string' || !profile.scenario_id ||
      typeof profile.scenario_version !== 'string' || !profile.scenario_version || baselines[0].fixture_only === true ||
      !/^[0-9a-f]{64}$/.test(baselines[0].result_sha256 ?? '') ||
      typeof baselines[0].freeze_token !== 'string' || !baselines[0].freeze_token ||
      baselines[0].status !== 'calculated') {
    throw Error('Choose an available versioned scenario and an exact saved baseline offered by the original Owner.');
  }
  if (typeof requestId !== 'string' || !/^[A-Za-z0-9_:-]{1,200}$/.test(requestId) ||
      ['capabilities', 'events', 'calculate', 'recover', 'results', 'operations'].includes(requestId)) {
    throw Error('An original operation reference could not be created.');
  }
  return {schema_version: 'mas-standard-sensitivity-execute/1.0', request_id: requestId,
    scenario_id: profile.scenario_id, scenario_version: profile.scenario_version,
    baseline_result_id: baselines[0].result_id, baseline_result_sha256: baselines[0].result_sha256};
}

export function savedSensitivityResult(rows, resultId) {
  const matches = (Array.isArray(rows) ? rows : []).filter(row => row?.result_id === resultId &&
    row.original_store_persisted === true && row.fixture_only !== true && row.standard_sensitivity?.fixture_only !== true && typeof row.result_id === 'string' &&
    /^[0-9a-f]{64}$/.test(row.result_sha256 ?? '') &&
    typeof row.standard_sensitivity?.scenario_id === 'string' &&
    typeof row.standard_sensitivity?.scenario_version === 'string' &&
    typeof row.standard_sensitivity?.baseline_result_ref?.result_id === 'string' &&
    /^[0-9a-f]{64}$/.test(row.standard_sensitivity?.baseline_result_ref?.sha256 ?? '') &&
    row.standard_sensitivity.project_facts_changed === false &&
    row.standard_sensitivity.ENV_calculation_called === false);
  return matches.length === 1 ? matches[0] : null;
}

export function mountStandardSensitivity(document, window, controller) {
  const host = document.getElementById('standard-sensitivity');
  if (!host) return null;
  const el = (tag, text, parent, className) => {
    const node = document.createElement(tag);
    if (text !== undefined) node.textContent = englishText(text, 'Original information remains in the referenced record.');
    if (className) node.className = className;
    parent?.appendChild(node); return node;
  };
  const heading = el('div', undefined, host, 'section-heading');
  const title = el('h2', 'Standard sensitivity scenarios', heading); title.id = 'standard-sensitivity-title';
  host.setAttribute('aria-labelledby', title.id);
  const badge = el('span', 'Not read', heading, 'badge');
  el('p', 'Choose one versioned research scenario and an original saved baseline. No sensitivity values need to be entered. Selecting, viewing and refreshing do not calculate.', host);
  el('p', 'The successor primary LCC method uses 0.1% annual inspection and maintenance on a qualified fixed base B0: in-scope year-zero net material supply-and-installation service costs plus construction-phase scaffolding, counted once. Later replacement and terminal-demolition scaffolding remain separate event costs and do not increase B0. This is a DGNB-informed research adaptation. The historical real 3% maintenance sensitivity retains its original purpose and records.', host, 'subtle');
  const selectors = el('div', undefined, host, 'lcc-event-fields');
  const scenarioLabel = el('label', 'Standard research scenario', selectors);
  const scenario = el('select', undefined, scenarioLabel); scenario.id = 'standard-scenario';
  scenarioLabel.htmlFor = scenario.id;
  const baselineLabel = el('label', 'Original saved baseline', selectors);
  const baseline = el('select', undefined, baselineLabel); baseline.id = 'standard-baseline';
  baselineLabel.htmlFor = baseline.id;
  const assumptions = el('dl', undefined, host, 'package-status'); assumptions.id = 'standard-assumptions';
  const sources = el('div', undefined, host);
  const missing = el('ul', undefined, host, 'lcc-missing'); missing.id = 'standard-missing';
  const actions = el('div', undefined, host, 'actions');
  const run = el('button', 'Run selected scenario and save result', actions, 'primary');
  run.id = 'standard-run'; run.type = 'button';
  const refresh = el('button', 'Read saved results', actions); refresh.id = 'standard-refresh'; refresh.type = 'button';
  const message = el('p', 'Reading standard-scenario availability…', host);
  message.id = 'standard-message'; message.setAttribute('role', 'status'); message.setAttribute('aria-live', 'polite');
  el('p', 'The original Owner checks qualification, calculates only the explicitly selected scenario and saves its result in the original Store. An interrupted request must be read or explicitly recovered through the existing lifecycle operation controls. No batch or automatic resubmission is started.', host, 'subtle');
  const savedLabel = el('label', 'Saved standard-scenario result', host);
  const saved = el('select', undefined, savedLabel); saved.id = 'standard-saved-result';
  savedLabel.htmlFor = saved.id;
  const result = el('div', undefined, host); result.id = 'standard-result';
  const details = el('details', undefined, host); el('summary', 'Original scenario, source and result references', details);
  const trace = el('pre', 'No saved standard-scenario result read.', details);
  function options(select, rows, value, label) {
    select.replaceChildren(); const empty = el('option', label, select); empty.value = '';
    for (const row of rows) { const option = el('option', row.label, select); option.value = row.token; }
    select.value = value;
  }
  const issueText = item => {
    if (typeof item?.message === 'string') return item.message;
    const key = typeof item === 'string' ? item : item?.field ?? item?.code;
    return ({method_use_ref: 'The successor main-maintenance method needs its owning use qualification.',
      economic_profile_qualification_ref: 'This exact economic scenario and version need Owner qualification.',
      eligible_basis_qualification_ref: 'The fixed initial installation and construction-scaffolding cost base needs qualification.',
      same_original_owner_session_ref: 'The original Owner session must be bound.',
      accepted_baseline_result_ref: 'An accepted original saved baseline must be bound.',
      'LCC.primary_maintenance.standard_profiles': 'This standard scenario needs its owning method, profile and eligible cost-basis qualification.',
      'LCC.standard_sensitivity.baseline': 'A complete original saved primary LCC baseline is required.'})[key] ??
      'An original Owner input or qualification is missing. Its exact reference is retained below.';
  };
  const hypothesisText = value => ({
    nominal: 'Nominal rates', year_end: 'End of each payment year',
    attributable_in_scope_KG300_year0_net_cost: 'Attributable in-scope KG300 net cost at year zero',
    fixed_initial_material_installation_plus_construction_scaffolding_net: 'Fixed initial material installation and construction-scaffolding net cost base · B0',
    qualified_year0_cost_basis: 'Qualified cost basis at year zero', valuation_date: 'Valuation date',
    relative_study_years: 'Relative study years 0–50', initial_installation: 'Relative study year 0 · initial installation',
  })[value] ?? value ?? 'Not recorded by the original Owner';
  function render() {
    const state = controller.state, cap = state.capabilities?.standard_sensitivity;
    const profiles = Array.isArray(cap?.profiles) ? cap.profiles : [];
    const baselines = Array.isArray(cap?.baseline_options) ? cap.baseline_options : [];
    const selected = state.standardSelection;
    const profile = profiles.find(row => row.scenario_id === selected.scenarioId && row.scenario_version === selected.scenarioVersion);
    options(scenario, profiles.map(row => ({token: JSON.stringify([row.scenario_id, row.scenario_version]),
      label: `${row.label ?? row.scenario_id} · version ${row.scenario_version}${row.available === false ? ' · unavailable' : ''}`})),
      profile ? JSON.stringify([profile.scenario_id, profile.scenario_version]) : '', 'Choose a standard scenario');
    options(baseline, baselines.map(row => ({token: row.result_id,
      label: `${row.label ?? row.result_id}${row.status === 'calculated' ? '' : ' · incomplete baseline'}`})),
      selected.baselineResultId, 'Choose an original saved baseline');
    assumptions.replaceChildren(); sources.replaceChildren(); missing.replaceChildren();
    if (profile) {
      for (const [label, value] of [
        ['Scenario version', profile.scenario_version], ['Rate basis', profile.rate_basis],
        ['Annual growth rate · decimal per year', profile.annual_growth_rate_lexeme],
        ['Annual discount rate · decimal per year', profile.annual_discount_rate_lexeme],
        ['Annual maintenance fraction · per year', profile.annual_maintenance_fraction_lexeme],
        ['Study period · years', profile.study_period_years], ['Currency / tax basis', profile.currency && profile.tax_basis ? `${profile.currency} / ${profile.tax_basis}` : null],
        ['Payment timing', profile.payment_timing], ['Eligible cost basis', profile.eligible_basis],
        ['Growth time origin', profile.growth_time_origin], ['Discount time origin', profile.discount_time_origin],
      ]) { el('dt', label, assumptions); el('dd', hypothesisText(value), assumptions); }
      el('p', 'These values are scenario hypotheses. They do not overwrite project facts, quantities, dates or historical results.', sources, 'subtle');
      if (typeof profile.Mittel_definition === 'string') el('p', `Mittel-based estimate: ${profile.Mittel_definition}`, sources, 'subtle');
      for (const source of Array.isArray(profile.source_evidence) ? profile.source_evidence : []) {
        el('p', [source.name ?? source.source_id, source.locator, source.use].filter(Boolean).join(' · '), sources, 'subtle');
      }
    } else el('p', 'Select a standard scenario to read its assumptions, units, source scope and version.', sources, 'subtle');
    const operation = state.operationResult;
    const requirements = [...(cap?.missing_requirements ?? []), ...(profile?.missing_requirements ?? []),
      ...(operation?.missing_requirements ?? [])];
    for (const item of requirements) el('li', issueText(item), missing);
    let commandAvailable = false;
    try { standardSensitivityCommand(state, 'preview'); commandAvailable = true; } catch {}
    run.disabled = state.busy || !!state.pending || state.recoveryBlocked || !commandAvailable;
    scenario.disabled = baseline.disabled = state.busy || !!state.pending;
    refresh.disabled = state.busy;
    badge.textContent = state.pending?.standard_sensitivity ? 'Outcome pending or unconfirmed' :
      !state.standardReadConfirmed ? 'Read unconfirmed' : cap?.execution_available === true ? 'Explicit action available' : 'Unavailable';
    const standardOperation = operation?.standard_sensitivity || operation?.client_correlated_rejection;
    message.textContent = state.error ?? (standardOperation && operation.status === 'rejected' ?
      'The original Owner rejected this scenario request. Read the missing requirements; no result is presented as calculated.' :
      state.pending?.standard_sensitivity ? 'The original request is retained. Read its status; no duplicate calculation is submitted automatically.' :
      standardOperation && ['saved', 'completed'].includes(operation.status) ?
        'The Owner confirmed a saved result. Its scenario and assessment are shown below.' :
      cap?.execution_available === true ? 'Selecting is read only. Run the selected scenario explicitly to request calculation and original Store persistence.' :
        'Standard sensitivity is unavailable until the original Owner supplies the required inputs and qualification. No values are assumed.');
    message.dataset.error = String(!!state.error || cap?.execution_available !== true);
    const rows = state.results.filter(row => savedSensitivityResult(state.results, row?.result_id));
    options(saved, rows.map(row => ({token: row.result_id,
      label: `${row.standard_sensitivity.scenario_id} · v${row.standard_sensitivity.scenario_version}`})),
      state.standardResultId, 'Choose a saved scenario result');
    saved.disabled = state.busy;
    const original = savedSensitivityResult(state.results, state.standardResultId);
    result.replaceChildren();
    if (!original) {
      el('p', 'No original saved standard-scenario result is selected. Unavailable values are not zero; browser state is not a saved result.', result, 'subtle');
    } else {
      const sensitivity = original.standard_sensitivity;
      el('h3', 'Original saved scenario result', result);
      const same = sensitivityBindingMatches(sensitivity, {scenario_id: selected.scenarioId,
        scenario_version: selected.scenarioVersion, baseline_result_id: selected.baselineResultId,
        baseline_result_sha256: selected.baselineResultSha256});
      el('p', same ? 'This saved record matches the selected scenario and baseline.' :
        'This saved record retains a different scenario or baseline. Current selections do not recalculate or rebind it.', result, 'subtle');
      el('p', `Saved scenario: ${sensitivity.scenario_id} · version ${sensitivity.scenario_version}. The original assessment retains its baseline and result references.`, result, 'subtle');
      const changed = sensitivity.changed_assumptions;
      const hypotheses = el('dl', undefined, result, 'package-status');
      for (const [key, label] of [
        ['annual_growth_rate_lexeme', 'Saved annual growth rate · decimal per year'],
        ['annual_discount_rate_lexeme', 'Saved annual discount rate · decimal per year'],
        ['annual_maintenance_fraction_lexeme', 'Saved annual maintenance fraction · per year'],
      ]) { el('dt', label, hypotheses); el('dd', changed?.[key] ?? 'Not recorded by the original Owner', hypotheses); }
      el('p', 'These are the hypotheses recorded with this result. Project facts remain unchanged.', result, 'subtle');
      const compare = sensitivity.comparison;
      const regionalComparison = finalRegionalTotal(original.cost_summary, original.regionalization, original.final_lcc_qualification);
      const dl = el('dl', undefined, result, 'package-status');
      for (const [label, amount] of [[regionalComparison ? 'Baseline final LCC · regionalized present value' : 'Recorded baseline amount · original basis', compare?.baseline_LCC],
        [regionalComparison ? 'Scenario final LCC · regionalized present value' : 'Recorded scenario amount · original basis', compare?.scenario_LCC], ['Difference · Owner-reported', compare?.difference]]) {
        el('dt', label, dl); el('dd', compare?.unit === 'EUR' ? moneyText(amount, compare.unit) : 'Unavailable', dl);
      }
      el('p', 'The comparison uses only Owner-reported saved amounts. No difference or total is calculated in this page. Partial or missing scopes remain explicit in the original assessment.', result, 'subtle');
      if (!regionalComparison) el('p', 'This recorded comparison does not establish current regionalized LCC or budget eligibility. Its original basis and missing qualification remain visible below.', result, 'subtle');
      el('p', ['reused', 'original_result_refs_retained'].includes(sensitivity.ENV_reuse?.status) &&
        Array.isArray(sensitivity.ENV_reuse.result_refs) && sensitivity.ENV_reuse.result_refs.length ?
        'Original ENV result references were retained. This scenario did not calculate ENV; each referenced result keeps its original scientific scope.' :
        'ENV reuse is not confirmed for this saved scenario. No new ENV value is inferred.', result, 'subtle');
      el('p', sensitivity.claim_ceiling === 'finite_scenario_comparison_not_probability_global_optimum_or_recommendation' ?
        'Conclusion boundary: a finite scenario comparison for early design. It does not establish probability, a global optimum or a recommendation.' :
        'The original conclusion boundary must be read in the saved references before interpreting this result.', result, 'subtle');
      if (original.cost_summary) { const summary = el('section', undefined, result); renderCostSummary(summary, original.cost_summary, original.economic_profile, original.primary_maintenance, original.regionalization, original.final_lcc_qualification, original.monetary_scope); }
    }
    trace.textContent = JSON.stringify(presentationEvidence({catalogue_status: cap?.status,
      catalogue_reason: cap?.reason, missing_requirements: requirements, selected_profile: profile ?? null,
      selected_baseline: baselines.find(row => row.result_id === selected.baselineResultId) ?? null,
      operation: standardOperation ? operation : null, original_saved_result: original ?? null}), null, 2);
    host.setAttribute('aria-busy', String(state.busy));
  }
  scenario.addEventListener('change', () => {
    const row = controller.state.capabilities?.standard_sensitivity?.profiles?.find(item => JSON.stringify([item.scenario_id, item.scenario_version]) === scenario.value);
    if (row) controller.selectStandardScenario(row.scenario_id, row.scenario_version);
    else controller.selectStandardScenario('', '');
  });
  baseline.addEventListener('change', () => controller.selectStandardBaseline(baseline.value));
  saved.addEventListener('change', () => controller.selectStandardResult(saved.value));
  run.addEventListener('click', () => void controller.runStandardSensitivity());
  refresh.addEventListener('click', () => void controller.refresh());
  render(); return {render};
}
