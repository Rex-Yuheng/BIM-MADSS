import {fixedTwoDisplay} from './assessment-view.mjs';
import {mountOptimizationCharts,mergeProgress,terminationSummary} from './optimization-charts.mjs';
export function groupedInputFindings(run){
 const groups=new Map();
 for(const gap of run?.input_gaps??[]){
  const row=typeof gap==='string'?{reason:gap}:gap;
  const reasons=[...new Set([row.reason,...(row.reason_codes??[]),...(row.reasons??[])].filter(Boolean))];
  for(const reason of reasons.length?reasons:[row.message??'INPUT_DETAILS_UNAVAILABLE']){
   const key=JSON.stringify([row.slot_id??row.canonical_slot_id??'',reason]);
   if(!groups.has(key))groups.set(key,{slot:row.display_name??row.slot_id??row.canonical_slot_id??'Input',reason,materials:new Map(),occurrences:0});
   const group=groups.get(key),ref=row.binding?.imported_record_ref??row.imported_record_ref;
   group.occurrences++;
   if(ref?.permanent_id)group.materials.set(JSON.stringify([ref.permanent_id,ref.record_version]),{id:ref.permanent_id,version:ref.record_version});
  }
 }
 return [...groups.values()].map(row=>({...row,materials:[...row.materials.values()]}));
}
export function searchControlAllowed(action,status){
 const terminal=['cancelled','budget_exhausted','proposal_space_exhausted','failed','completed'].includes(status);
 if(!status||terminal)return false;
 if(action==='resume')return ['paused_user','paused_path_a','paused_resource'].includes(status);
 if(action==='recover')return ['paused_owner_disposition','cancel_requested','pause_requested'].includes(status);
 if(action==='pause')return ['queued','running'].includes(status);
 return action==='cancel'&&status!=='cancel_requested';
}
/** Shared component search controls; all facts and alternatives belong to the Owner. */
const canonical=value=>JSON.stringify(value,(_key,item)=>item&&typeof item==='object'&&!Array.isArray(item)?Object.fromEntries(Object.keys(item).sort().map(key=>[key,item[key]])):item);
const fixed=value=>value===null||value===undefined||String(value).trim()===''||!Number.isFinite(Number(value))?'Unknown':fixedTwoDisplay(Number(value).toFixed(2));
export function validThicknessInput(value){
 return /^(?:[0-9]+(?:\.[0-9]{1,2})?|\.[0-9]{1,2})$/.test(value)&&Number.isFinite(Number(value));
}
const pendingKey='mas-external-wall-example-pending/1.0';
export function pendingScopeKey(scope){
 if(typeof scope?.project_id!=='string'||!scope.project_id||typeof scope?.assessment_session_id!=='string'||!scope.assessment_session_id)return null;
 return 'mas-component-optimization-pending/2.0:'+encodeURIComponent(canonical({project_id:scope.project_id,assessment_session_id:scope.assessment_session_id}));
}
export function readScopedPending(storage,scope,runs){
 const key=pendingScopeKey(scope);if(!key)return {key:null,command:null,error:null};
 const raw=storage.getItem(key);
 if(raw!==null){
  try{const command=JSON.parse(raw);commandEndpoint(command);
   if(command.action==='start'&&pendingScopeKey(command.accepted_model_ref?.scope)!==key)throw Error();
   return {key,command,error:null};
  }catch{return {key,command:null,error:'The retained request for this project cannot be read. Keep its saved data; a new search is unavailable.'};}
 }
 // Legacy locators are considered only when their exact project or run is known.
 // An unscoped or damaged old locator cannot lock a different project.
 try{const command=JSON.parse(storage.getItem(pendingKey)??'null');if(!command)return {key,command:null,error:null};
  commandEndpoint(command);
  if(command.action==='start'?pendingScopeKey(command.accepted_model_ref?.scope)===key:runs.some(run=>run.run_id===command.run_id))return {key:pendingKey,command,error:null};
 }catch{}
 return {key,command:null,error:null};
}
const archivedMessage='The original search was retired. Its outcome remains unknown. You can explicitly start a new search after checking the current inputs.';
async function exactArchivedStartRead(original,observation,response,value){
 const alias=value?.archive_ref,scope=original.accepted_model_ref?.scope;
 if(response.status!==410||original.action!=='start'||original.execution_scope!=='component'
  ||observation.command!==original||value?.schema_version!=='mas-material-pipeline-status/1.0'
  ||value.status!=='archived_restore_required'||value.reason!=='ARCHIVED_ORIGINAL_RESTORE_REQUIRED'
  ||value.identity_kind!=='optimization_create'||value.identity!==original.request_id
  ||value.retry_authorized!==false||value.read_starts_calculation!==false
  ||!alias||Object.keys(alias).sort().join(',')!=='group_id,manifest_sha256'
  ||typeof alias.group_id!=='string'||!alias.group_id||!/^[a-f0-9]{64}$/.test(alias.manifest_sha256??'')
  ||typeof scope?.project_id!=='string'||!scope.project_id||typeof scope.assessment_session_id!=='string'
  ||!scope.assessment_session_id||!scope.catalogue_ref||typeof scope.catalogue_ref!=='object'
  ||value.archive_scope!==canonical({project_id:scope.project_id,assessment_session_id:scope.assessment_session_id,catalogue_ref:scope.catalogue_ref}))return false;
 const bytes=await crypto.subtle.digest('SHA-256',new TextEncoder().encode(canonical(observation)));
 return value.original_command_sha256===Array.from(new Uint8Array(bytes),v=>v.toString(16).padStart(2,'0')).join('');
}
export async function exactControlRefusal(command,response,value){
 if(response.status!==422||!['resume','recover'].includes(command.action)
  ||value?.schema_version!=='mas-original-optimization-control-refusal/1.0'||value.status!=='refused'
  ||value.control_operation_recorded!==false||value.request_id!==command.request_id||value.run_id!==command.run_id
  ||!['OPTIMIZATION_FROZEN_MATERIAL_PACKAGE_RETIRED','OPTIMIZATION_FROZEN_MATERIAL_PACKAGE_NOT_SELECTED'].includes(value.reason)
  ||!Number.isSafeInteger(value.checkpoint_revision)||value.checkpoint_revision<0
  ||typeof value.checkpoint_record_sha256!=='string'||!/^[0-9a-f]{64}$/.test(value.checkpoint_record_sha256))return false;
 const bytes=await crypto.subtle.digest('SHA-256',new TextEncoder().encode(canonical(command)));
 return value.original_command_sha256===Array.from(new Uint8Array(bytes),v=>v.toString(16).padStart(2,'0')).join('');
}
function commandEndpoint(command){
 if(['mas-component-optimization-command/1.0','mas-component-optimization-command/1.1'].includes(command?.schema_version)&&command.execution_scope==='component')return '/api/optimization-runs/component';
 if(['mas-external-wall-example-command/1.0','mas-external-wall-example-command/1.1'].includes(command?.schema_version)&&command.execution_scope==='external_wall_example'&&command.component_category==='external_wall')return '/api/optimization-runs/external-wall-example';
 throw Error('This saved command version is unavailable. Keep its original request and read saved searches.');
}
function reasonText(value){return String(value??'Required input not supplied').replaceAll('_',' ').replace(/\s+/g,' ').toLowerCase();}
function searchStatus(status){
 return ({queued:'Queued',running:'Running',pause_requested:'Pausing',paused_user:'Paused',paused_path_a:'Waiting for assessment',
  paused_resource:'Waiting for resources',paused_owner_disposition:'Outcome unconfirmed',cancel_requested:'Ending',
  cancelled:'Ended',budget_exhausted:'Budget reached',proposal_space_exhausted:'Search space complete',
  completed:'Complete',failed:'Failed',saved_not_loaded:'Saved search'})[status]??'Status unavailable';
}
function controlRefusalMessage(value){
 return value.reason==='OPTIMIZATION_FROZEN_MATERIAL_PACKAGE_RETIRED'
  ?'Restore and select the frozen material package before continuing this search.'
  :'Select the frozen material package for this project before continuing this search.';
}
export function mountComponentOptimizer(root,{disabled=false}={}){
 const node=(tag,text,className)=>{const element=document.createElement(tag);if(text!==undefined)element.textContent=text;if(className)element.className=className;return element;};
 root.className='component-optimizer';
 const form=node('form',undefined,'optimizer-setup'),category=node('select'),instance=node('select'),minimum=node('input'),maximum=node('input'),start=node('button','Run search','primary'),refresh=node('button','Refresh','secondary');
 const fixedFields=node('fieldset',undefined,'optimizer-fixed-fields'),fixedChoices=node('div',undefined,'optimizer-fixed-choices');
 const fixedSlots=new Set();
 const status=node('p',undefined,'optimizer-status'),availability=node('div',undefined,'optimizer-availability'),fieldError=node('p',undefined,'optimizer-field-error');
 const pendingPanel=node('div',undefined,'optimizer-pending'),continuePending=node('button','Retry status');
 const resultSection=node('section',undefined,'optimizer-results'),resultHeading=node('div',undefined,'optimizer-result-heading'),resultTitle=node('h2','Search results'),runSelect=node('select'),runBody=node('div'),runPanels=node('div'),runEvidence=node('div',undefined,'optimizer-run-evidence');
 let capabilities=null,runs=[],pending=null,pendingReadError=null,reading=null,readAgain=false,readUnavailable=false,draftKey=null,automaticMinimum=true,selectedRun=null;
 let activePendingKey=null,loadedPendingScope=null;
 const pendingOperations=new Map();
 const currentScope=()=>pendingScopeKey(capabilities?.accepted_model_ref?.scope);
 const busy=()=>pendingOperations.has(currentScope());
 function pendingIdentity(){return {scope:currentScope(),key:activePendingKey,command:pending,identity:canonical(pending)};}
 function visibleRequest(request){return !disposed&&currentScope()===request.scope&&activePendingKey===request.key&&canonical(pending)===request.identity;}
 function sameStoredRequest(request){
  if(!request.key||!request.command)return false;
  try{return canonical(JSON.parse(localStorage.getItem(request.key)))===request.identity;}catch{return false;}
 }
 function clearPending(request=pendingIdentity()){
  if(disposed||!sameStoredRequest(request))return false;
  localStorage.removeItem(request.key);
  if(!visibleRequest(request))return false;
  const inFlight=pendingOperations.get(request.scope);
  if(inFlight?.identity===request.identity&&inFlight.key===request.key)pendingOperations.delete(request.scope);
  pending=null;activePendingKey=request.scope;return true;
 }
 function finishPendingOperation(request){
  if(pendingOperations.get(request.scope)===request)pendingOperations.delete(request.scope);
  if(disposed||currentScope()!==request.scope)return false;
  validate();return true;
 }
 function loadPending(){
  const key=pendingScopeKey(capabilities?.accepted_model_ref?.scope);
  if(key===loadedPendingScope&&(!pending||sameStoredRequest(pendingIdentity())))return;
  loadedPendingScope=key;const saved=readScopedPending(localStorage,capabilities?.accepted_model_ref?.scope,runs);
  activePendingKey=saved.key;pending=saved.command;pendingReadError=saved.error;
 }
 let runPanelKey=null,panels=null;
 const expanded=new Map(),progressByRun=new Map(),requestedHistory=new Set(),requestedDetails=new Set();
 let disposed=false;
 const readAbort=new AbortController();
 const readOptions={cache:'no-store',credentials:'same-origin',redirect:'error',signal:readAbort.signal};
 const chartRoot=node('div'),charts=mountOptimizationCharts(chartRoot,{showState:false});
 let progressReading=null,progressAgain=false,progressToken=0;
 async function readProgress(){
  if(disposed||disabled||!selectedRun)return;
  if(currentRun()?.details_loaded===false&&!requestedHistory.has(selectedRun))return;
  if(progressReading){progressAgain=true;return progressReading;}
  progressReading=(async()=>{
   do{progressAgain=false;
    const runId=selectedRun,scope=canonical(capabilities?.accepted_model_ref),token=progressToken;
    const before=progressByRun.get(runId),offset=before?.points.length??0;
    try{
     const response=await fetch('/api/optimization-runs/'+encodeURIComponent(runId)+'/progress/'+(before?.revision??0)+'/'+offset,readOptions);
     if(!response.ok)throw Error('Live search results could not be read. Saved results remain visible; no search was restarted.');
     const delta=await response.json();
     if(disposed||token!==progressToken||scope!==canonical(capabilities?.accepted_model_ref)||selectedRun!==runId)continue;
     if(delta.run_id!==runId)throw Error('Search progress belongs to another run.');
     if(response.status===202){status.textContent='Loading saved search…';continue;}
     const next=mergeProgress(before,delta);progressByRun.set(runId,next);chartRoot.hidden=false;charts.update(next);validate();
     if(pending&&pending.action!=='start'&&pending.run_id===runId&&next.control_requests?.[pending.request_id]?.action===pending.action){
      if(clearPending()){status.textContent='Original control request saved.';validate();}
     }
    }catch(error){if(!disposed)status.textContent=error.message;}
   }while(!disposed&&progressAgain);
  })();
  try{await progressReading;}finally{progressReading=null;}
 }
 function dispose(){
  if(disposed)return;
  disposed=true;progressToken++;progressAgain=readAgain=false;readAbort.abort();
  window.removeEventListener('pagehide',dispose);
  expanded.clear();progressByRun.clear();requestedHistory.clear();requestedDetails.clear();
  pendingOperations.clear();
  capabilities=null;runs=[];selectedRun=null;panels=null;pending=null;
  // A retained command is a recovery identity, not an active model connection.
  // Leave its durable receipt alone; closing this viewer never cancels the Owner.
  charts.dispose();root.replaceChildren();
 }
 window.addEventListener('pagehide',dispose);
 status.setAttribute('role','status');status.setAttribute('aria-live','polite');status.setAttribute('aria-atomic','true');
 fieldError.setAttribute('aria-live','polite');runSelect.setAttribute('aria-label','Saved component search');
 fieldError.id='component-optimizer-bounds-error';
 category.setAttribute('aria-label','Component category');instance.setAttribute('aria-label','Accepted component instance');
 minimum.type=maximum.type='number';minimum.min=maximum.min='0';minimum.step=maximum.step='0.01';minimum.inputMode=maximum.inputMode='decimal';minimum.value='0.00';
 minimum.setAttribute('aria-label','Minimum total thickness in mm');maximum.setAttribute('aria-label','Maximum total thickness in mm');
 minimum.setAttribute('aria-describedby','component-optimizer-bounds-help component-optimizer-bounds-error');maximum.setAttribute('aria-describedby','component-optimizer-bounds-help component-optimizer-bounds-error');
 const objectFields=node('fieldset',undefined,'optimizer-field-group'),thicknessFields=node('fieldset',undefined,'optimizer-field-group');
 objectFields.append(node('legend','Component'));thicknessFields.append(node('legend','Total thickness · mm'));form.append(objectFields,thicknessFields);
 for(const [input,label]of[[category,'Category'],[instance,'Instance'],[minimum,'Minimum'],[maximum,'Maximum']]){const field=node('label',label,'optimizer-field');field.append(input);(input===category||input===instance?objectFields:thicknessFields).append(field);}
 const actions=node('div',undefined,'optimizer-form-actions');start.type='submit';refresh.type=continuePending.type='button';actions.append(start,refresh);form.append(actions);
 fixedFields.append(node('legend','Keep sub-components fixed'),fixedChoices);fixedFields.hidden=true;form.append(fixedFields);
 const hint=node('p','Enter up to two decimal places. Minimum defaults to the total thickness of the fixed sub-components. Clear it to restore the default. Maximum defaults to model thickness.','optimizer-sr-only');hint.id='component-optimizer-bounds-help';form.append(hint,fieldError);
 pendingPanel.append(node('strong','Original request pending'),continuePending);
 const historyLabel=node('label','Saved search','optimizer-field');historyLabel.append(runSelect);
 resultHeading.append(resultTitle,historyLabel);resultSection.append(resultHeading,runPanels,runBody,runEvidence);
 const setup=node('section',undefined,'optimizer-setup-module workspace-module');
 setup.append(form,availability,status,pendingPanel);root.append(setup,resultSection);
 function selected(){return capabilities?.components?.find(row=>row.component_instance_id===instance.value&&row.component_category===category.value);}
 function setSuggestedMinimum(){
  const total=(selected()?.sub_components??[]).reduce((sum,slot)=>fixedSlots.has(slot.slot_id)?sum+Number(slot.thickness_mm):sum,0);
  minimum.value=total.toFixed(2);
 }
 function currentRun(){return expanded.get(selectedRun)??runs.find(row=>row.run_id===selectedRun);}
 function option(value,text){const element=node('option',text);element.value=value;return element;}
 function missing(row){
  const items=[];
  for(const code of row?.reason_codes??[])items.push(reasonText(code));
  for(const group of groupedInputFindings(row))items.push(`${group.slot.replaceAll('_',' ')}: ${reasonText(group.reason)}${group.materials.length?' · '+group.materials.length+' materials':''}`);
  return [...new Set(items.filter(Boolean))];
 }
 function validate(){
  if(disposed)return;
  const low=minimum.value,high=maximum.value,n=Number(low),m=Number(high),row=selected();
  const validLow=validThicknessInput(low),validHigh=validThicknessInput(high),valid=validLow&&validHigh&&m>=n;
  const controlsDisabled=disabled||busy()||Boolean(pending)||Boolean(pendingReadError);
  const allFixed=fixedSlots.size>0&&fixedSlots.size===row?.sub_components?.length;
  fixedFields.disabled=controlsDisabled||readUnavailable||row?.enabled!==true;
  start.disabled=controlsDisabled||readUnavailable||capabilities?.enabled!==true||row?.enabled!==true||!valid||allFixed;
  const current=currentRun(),progress=progressByRun.get(selectedRun);
  const currentStatus=progress&&progress.revision>=current?.revision?progress.status:current?.status;
  for(const button of panels?.buttons??[])button.disabled=controlsDisabled||!current?.original_command||!searchControlAllowed(button.dataset.action,currentStatus);
  refresh.disabled=Boolean(reading);continuePending.disabled=Boolean(reading)||Boolean(pendingReadError)||!pending;
  fieldError.textContent=allFixed?'Leave at least one sub-component open for optimization.':
   row&&(!validLow||!validHigh)?'Enter nonnegative thickness bounds with up to two decimal places.':
   row&&!valid?'Maximum thickness must be at least the minimum.':'';
  minimum.setAttribute('aria-invalid',String(Boolean(row)&&!validLow));maximum.setAttribute('aria-invalid',String(Boolean(row)&&(!validHigh||validLow&&m<n)));
  pendingPanel.hidden=!pending&&!pendingReadError;
  continuePending.hidden=!pending;
  if(panels){
   const original=pending&&pending.run_id===current?.run_id?pending.action:null;
   const display=original==='cancel'&&currentStatus!=='cancelled'?'cancel_requested':
    original==='pause'&&['queued','running'].includes(currentStatus)?'pause_requested':currentStatus;
   panels.state.dataset.state=display??'unknown';
   const label=searchStatus(display);
   if(panels.stateLabel.textContent!==label)panels.stateLabel.textContent=label;
   panels.stopNote.textContent=display==='cancel_requested'?'Ending after the current candidate is saved.':
    display==='pause_requested'?'Pausing after the current batch is saved.':display==='cancelled'?'Saved candidates are available below.':'';
   panels.stopNote.hidden=!panels.stopNote.textContent;
   panels.retryStatus.hidden=Boolean(pending)||!searchControlAllowed('recover',currentStatus);
   panels.retryStatus.disabled=controlsDisabled||Boolean(reading);
   for(const button of panels.buttons){
    const action=button.dataset.action;
    button.hidden=action==='recover'&&Boolean(pending)||!searchControlAllowed(action,display)&&!(action==='pause'&&display==='pause_requested')
     &&!(action==='cancel'&&display==='cancel_requested');
    if(action==='pause')button.textContent=display==='pause_requested'?'Pausing…':'Pause';
    if(action==='cancel')button.textContent=display==='cancel_requested'?'Ending…':'End';
   }
  }
  if(pendingReadError)status.textContent=pendingReadError;
 }
 function syncDraft(){
  const row=selected(),next=row?canonical({accepted_model_ref:capabilities.accepted_model_ref,component_instance_id:row.component_instance_id}):null;
  if(next!==draftKey){
   draftKey=next;automaticMinimum=true;
   const nativeMaximum=row?.maximum_total_mm;
   maximum.value=nativeMaximum==null||nativeMaximum===''?'':Number(nativeMaximum).toFixed(2);
   fixedSlots.clear();fixedChoices.replaceChildren();setSuggestedMinimum();
   const slots=row?.sub_components??[];fixedFields.hidden=slots.length<2;
   if(slots.length>1)for(const slot of slots){
    const label=node('label',undefined,'form-check optimizer-fixed-choice'),input=node('input');
    input.type='checkbox';input.className='form-check-input';input.value=slot.slot_id;
    input.onchange=()=>{
     if(input.checked)fixedSlots.add(slot.slot_id);else fixedSlots.delete(slot.slot_id);
     if(automaticMinimum)setSuggestedMinimum();
     validate();
    };
    label.append(input,node('span',slot.display_name,'form-check-label'),node('span',`${fixed(slot.thickness_mm)} mm`,'optimizer-fixed-width'));
    fixedChoices.append(label);
   }
  }
  availability.replaceChildren();
  if(capabilities?.policy){const limits=node('details',undefined,'optimizer-search-limits');limits.append(node('summary','Search limits'),node('p',terminationSummary(capabilities.policy)));availability.append(limits);}
  if(row&&row.enabled!==true){availability.append(node('strong','Inputs needed before this instance can run'));const list=node('ul');const gaps=missing(row);for(const text of gaps.length?gaps:['The original service has not confirmed usable inputs for this instance.'])list.append(node('li',text));availability.append(list);const details=node('details');details.append(node('summary','Input evidence'),node('pre',JSON.stringify({reason_codes:row.reason_codes??[],input_gaps:row.input_gaps??[]},null,2)));availability.append(details);}
  if(row?.component_category==='window')availability.append(node('p',row.scientific_scope?.scope_note??'Selected window glazing only; frame and hardware are outside the selected Sub-Component inventory.','optimizer-hint'));
  if(capabilities&&capabilities.enabled!==true){const reasons=missing(capabilities);availability.append(node('p',reasons.length?reasons.join('; '):'Component search is unavailable under the current service. Read saved searches or check the project inputs.','optimizer-hint'));}
  validate();
 }
 function populateInstances(){
  const keep=instance.value;instance.replaceChildren(option('','Choose an accepted instance'));
  const rows=(capabilities?.components??[]).filter(row=>row.component_category===category.value);
  for(const row of rows)instance.append(option(row.component_instance_id,`${row.display_name??'Accepted component'}${row.enabled===true?'':' · inputs needed'}`));
  instance.value=rows.some(row=>row.component_instance_id===keep)?keep:'';
  syncDraft();
  if(category.value&&!rows.length)availability.replaceChildren(node('p','No accepted instances in this category. Capture the required component in the native model before starting a search.','optimizer-hint'));
 }
 function populateCategories(){
  const keep=category.value;category.replaceChildren(option('','Choose a component category'));
  const categories=capabilities?.schema_version==='mas-component-optimization-capabilities/1.0'?capabilities.categories??[]:[];
  for(const row of categories)category.append(option(row.component_category,row.display_name));
  category.value=categories.some(row=>row.component_category===keep)?keep:'';populateInstances();
 }
 function controlCommand(run,action){
  const original=run.original_command;commandEndpoint(original);
  return {schema_version:original.schema_version,execution_scope:original.execution_scope,component_category:original.component_category,thickness_policy:original.thickness_policy,request_id:crypto.randomUUID(),action,run_id:run.run_id};
 }
 function lazyEvidence(parent,label,value){
  const details=node('details',undefined,'optimizer-evidence'),pre=node('pre');let rendered=false;
  details.append(node('summary',label),pre);details.ontoggle=()=>{if(details.open&&!rendered){pre.textContent=JSON.stringify(value,null,2);rendered=true;}};parent.append(details);
 }
 function composition(candidate){
  const list=node('ul',undefined,'optimizer-composition');
  if(Array.isArray(candidate.composition_by_functional_slot)){
   for(const slot of candidate.composition_by_functional_slot){const material=slot.material_identity??{},item=node('li');item.append(node('span',slot.display_name??slot.canonical_slot_id,'optimizer-slot-name'),node('span',`${material.permanent_object_id??'Material identity unavailable'}${material.database_version?' @ '+material.database_version:''}`),node('span',`${fixed(slot.registered_thickness_mm)} mm`,'optimizer-slot-thickness'));list.append(item);}
  }else{
   for(const material of Object.values(candidate.composition??{}))list.append(node('li',`${material.permanent_object_id??'Material identity unavailable'}${material.database_version?' @ '+material.database_version:''}`));
  }
  const count=list.children.length;
  if(!count){list.append(node('li','Composition has not been supplied.'));return list;}
  const disclosure=node('details',undefined,'optimizer-composition-detail');
  disclosure.append(node('summary',`${count} ${count===1?'material':'materials'}`),list);return disclosure;
 }
 async function readDetailed(runId){
  if(disposed)return;
  const scope=canonical(capabilities?.accepted_model_ref);
  try{const response=await fetch('/api/optimization-runs/'+encodeURIComponent(runId),readOptions);if(!response.ok)throw Error('The original saved alternatives are unavailable.');
   const value=await response.json(),current=runs.find(item=>item.run_id===runId);
   if(disposed||scope!==canonical(capabilities?.accepted_model_ref)||selectedRun!==runId)return;
   if(response.status===202){status.textContent='Loading saved search…';return;}
   if(current&&value.run_id===runId&&value.revision>=current.revision){requestedDetails.delete(runId);expanded.set(runId,value);renderRun();}
  }catch(error){if(!disposed)status.textContent=error.message;}
 }
 function renderRunPanels(run){
  const key=run?canonical([capabilities?.accepted_model_ref??null,run.run_id]):null;
  if(key!==runPanelKey){
   runPanelKey=key;runPanels.replaceChildren();runEvidence.replaceChildren();panels=null;
   if(run){
    const controls=node('section',undefined,'optimizer-run-controls card'),buttonGroup=node('div',undefined,'optimizer-control-buttons btn-list');
    const identity=capabilities?.components?.find(row=>row.component_instance_id===run.component_instance_id);
    const heading=node('div',undefined,'optimizer-run-identity');
    heading.append(node('h3',identity?.display_name??'Saved component search'),
     node('span',`Thickness ${fixed(run.thickness_limits_mm?.minimum)}–${fixed(run.thickness_limits_mm?.maximum)} mm`,'optimizer-frozen-bounds'));
    if(run.fixed_sub_components?.length)heading.append(node('p',`Fixed · ${run.fixed_sub_components.map(slot=>slot.display_name).join(' · ')}`,'optimizer-frozen-bounds'));
    const state=node('span',undefined,'status status-lite optimizer-search-state'),stateLabel=node('span'),dot=node('span',undefined,'status-dot');
    const stopNote=node('p',undefined,'optimizer-stop-note');dot.setAttribute('aria-hidden','true');state.setAttribute('role','status');state.append(dot,stateLabel);
    controls.setAttribute('aria-label','Search controls');controls.append(heading,state,buttonGroup,stopNote);
    const retryStatus=node('button','Retry status','btn');retryStatus.type='button';retryStatus.dataset.action='retry-status';
    retryStatus.title='Read the saved checkpoint and batch status';
    retryStatus.onclick=()=>{
     if(!runPanels.contains(retryStatus)||retryStatus.disabled||retryStatus.hidden||currentRun()?.run_id!==run.run_id)return;
     void read();
    };
    const buttons=['pause','resume','cancel','recover'].map(action=>{
     const button=node('button',({pause:'Pause',resume:'Resume',cancel:'End',recover:'Recover batch'})[action],action==='cancel'?'btn btn-outline-danger':action==='resume'?'btn primary':'btn');button.type='button';button.dataset.action=action;
     if(action==='recover')button.title='Reconcile the original batch and save its checkpoint';
     button.onclick=()=>{const current=currentRun();if(!runPanels.contains(button)||button.disabled||current?.run_id!==run.run_id||!current.original_command)return;try{void send(controlCommand(current,action));}catch(error){status.textContent=error.message;}};
     buttonGroup.append(button);return button;
    });
    buttonGroup.insertBefore(retryStatus,buttons.at(-1));
    const findings=node('details',undefined,'optimizer-input-gaps'),summary=node('summary'),list=node('ul'),evidence=node('div');
    findings.append(summary,list);runPanels.append(controls);runEvidence.append(findings,evidence);
    panels={buttons,retryStatus,state,stateLabel,stopNote,findings,summary,list,evidence};
    findings.open=Boolean(run.status==='failed'||run.status==='paused_owner_disposition');
   }
  }
  if(!panels)return;
  const groups=groupedInputFindings(run),reasons=(run?.reason_codes??[]).map(reasonText);
  const blocked=run.status==='failed'||run.status==='paused_owner_disposition';
  const findingsHost=blocked?runPanels:runEvidence;
  if(panels.findings.parentElement!==findingsHost){
   if(blocked)runPanels.append(panels.findings);
   else runEvidence.prepend(panels.findings);
   if(blocked)panels.findings.open=true;
  }
  const count=new Set(groups.flatMap(g=>g.materials.map(m=>JSON.stringify([m.id,m.version])))).size;
  panels.findings.hidden=!groups.length&&!reasons.length;
  const excluded=groups.length&&groups.every(g=>g.reason==='SINGLE_DISCRETE_QUALIFIED_SOURCE_THICKNESS_UNAVAILABLE');
  panels.summary.textContent=count?`${count} materials ${excluded?'excluded from the candidate pool':'with input findings'}`:`Input conditions (${groups.length+reasons.length})`;
  panels.list.replaceChildren(...reasons.map(text=>node('li',text)));
  for(const group of groups){
   const line=node('li'),label=group.slot.replaceAll('_',' '),description=group.reason==='SINGLE_DISCRETE_QUALIFIED_SOURCE_THICKNESS_UNAVAILABLE'?'No qualified discrete thickness':reasonText(group.reason);
   line.append(node('p',`${label}: ${description}${group.materials.length?' · '+group.materials.length+' materials':''}`));
   if(group.materials.length){const detail=node('details'),list=node('ul');detail.append(node('summary','Material IDs and versions'),list);for(const item of group.materials)list.append(node('li',`${item.id} · v${item.version}`));line.append(detail);}
   panels.list.append(line);
  }
  panels.evidence.replaceChildren();lazyEvidence(panels.evidence,'Evidence & evaluated candidates',run);
  validate();
 }
 function renderRun(){
  runBody.replaceChildren();historyLabel.hidden=!runs.length;runSelect.disabled=runs.length<2;
  const run=currentRun();renderRunPanels(run);if(!run){runBody.append(node('div','No saved search. Choose a component and thickness bounds, then run.','optimizer-empty'));return;}
  if(run.details_loaded===false&&!requestedHistory.has(run.run_id)){
   const load=node('button','Load saved search');load.type='button';
   load.onclick=()=>{if(!runBody.contains(load)||selectedRun!==run.run_id)return;requestedHistory.add(run.run_id);renderRun();};
   runBody.append(load);return;
  }
  runBody.append(chartRoot);
  const savedProgress=progressByRun.get(run.run_id);chartRoot.hidden=!savedProgress;if(savedProgress)charts.update(savedProgress);
  void readProgress();
  if((run.component_category??run.original_command?.component_category)==='window')runBody.append(node('p',run.scientific_scope?.scope_note??'Selected window glazing only; frame and hardware are outside the selected Sub-Component inventory.','optimizer-hint'));
  if(!Array.isArray(run.pareto_candidates)){
   const inspect=node('button','Read detailed saved records');inspect.type='button';inspect.onclick=async()=>{
    inspect.disabled=true;requestedDetails.add(run.run_id);
    try{await readDetailed(run.run_id);}finally{inspect.disabled=false;}
   };runBody.append(inspect);
  }else if(!run.pareto_candidates.length){runBody.append(node('div','No saved alternatives.','optimizer-empty'));}
  else{
   const wrap=node('div',undefined,'optimizer-table-region table-responsive'),table=node('table',undefined,'optimizer-candidates table'),caption=node('caption','Saved alternatives','optimizer-sr-only');
   wrap.setAttribute('role','region');wrap.setAttribute('aria-label','Saved component alternatives');wrap.tabIndex=0;table.append(caption);
   const thead=node('thead'),head=node('tr');for(const label of ['Alternative','Composition','Total thickness (mm)','GWP50 (kg CO₂ eq)','Initial net cost (€)']){const th=node('th',label);th.scope='col';head.append(th);}thead.append(head);table.append(thead);const tbody=node('tbody');
   run.pareto_candidates.forEach((candidate,index)=>{
    const row=node('tr'),label=`Alternative ${String(index+1).padStart(2,'0')}`,name=node('th',label);name.scope='row';row.append(name);
    const cell=node('td');cell.dataset.label='Composition';cell.append(composition(candidate));row.append(cell);
    for(const [title,value,unit]of[['Total thickness',candidate.registered_total_thickness_mm,'mm'],['GWP50',candidate.objectives?.[0],'kg CO₂ eq'],['Initial net cost',candidate.objectives?.[1],'€']]){const td=node('td',undefined,'optimizer-number');td.dataset.label=title;td.append(node('span',`${title} (${unit})`,'optimizer-mobile-label'),node('strong',fixed(value)));row.append(td);}
    for(const item of row.children)for(const labelNode of item.children??[])if(labelNode.className==='optimizer-mobile-label')labelNode.setAttribute('aria-hidden','true');tbody.append(row);
   });table.append(tbody);wrap.append(table);runBody.append(wrap);
  }
 }
 function populateRuns(){
  runSelect.replaceChildren();
  for(const [index,run]of runs.entries()){const row=capabilities?.components?.find(item=>item.component_instance_id===run.component_instance_id);runSelect.append(option(run.run_id,`${row?.display_name??'Earlier component'} · Search ${String(index+1).padStart(2,'0')} · ${searchStatus(run.status)}`));}
  if(!runs.some(run=>run.run_id===selectedRun))selectedRun=runs[0]?.run_id??null;runSelect.value=selectedRun??'';renderRun();
 }
 async function read(){
  if(disposed)return;
  if(reading){readAgain=true;return reading;}
  reading=(async()=>{
   do{readAgain=false;
   try{const response=await fetch('/api/optimization-runs',readOptions);if(!response.ok)throw Error('Saved searches could not be read. Try Read saved searches; no new task was started.');const value=await response.json();
    if(disposed)return;
    if(canonical(capabilities?.accepted_model_ref)!==canonical(value.capabilities?.accepted_model_ref)){expanded.clear();progressByRun.clear();requestedHistory.clear();requestedDetails.clear();progressToken++;selectedRun=null;}
    capabilities=value.capabilities;runs=value.runs??[];readUnavailable=false;loadPending();
    for(const run of runs){const cached=expanded.get(run.run_id);if(cached&&cached.revision!==run.revision)expanded.delete(run.run_id);}
    populateCategories();
    if(pending){const saved=runs.find(run=>pending.action==='start'?canonical(run.original_command)===canonical(pending):run.run_id===pending.run_id&&run.control_requests?.[pending.request_id]?.action===pending.action);if(saved&&clearPending()){selectedRun=saved.run_id;status.textContent='Recovered the original saved request.';}}
    populateRuns();
   }catch(error){if(!disposed){readUnavailable=true;status.textContent=error.message;start.disabled=true;}}
   }while(!disposed&&readAgain);
   reading=null;validate();
  })();validate();return reading;
 }
 async function send(command){
  if(disposed||busy()||pending||pendingReadError)return;
  let endpoint;try{endpoint=commandEndpoint(command);}catch(error){status.textContent=error.message;return;}
  const key=currentScope();if(!key)return;
  const request={scope:key,key,command,identity:canonical(command)},body=JSON.stringify(command);
  if(localStorage.getItem(key)!==null){loadedPendingScope=null;loadPending();validate();return;}
  localStorage.setItem(key,body);pending=command;activePendingKey=key;pendingOperations.set(key,request);
  status.textContent=command.action==='cancel'?'Requesting end…':command.action==='pause'?'Requesting pause…':'Waiting for the original search service.';validate();
  try{const response=await fetch(endpoint,{method:'POST',credentials:'same-origin',redirect:'error',headers:{'Content-Type':'application/json'},body}),value=await response.json();
   if(disposed)return;
   const matchesReply=(value.request_id===undefined||value.request_id===command.request_id)
    &&(command.action==='start'?value.original_command===undefined||canonical(value.original_command)===request.identity:value.run_id===command.run_id);
   const accepted=matchesReply&&typeof value.run_id==='string'&&(response.status===200
    ||response.status===202&&value.search_operation_created===true);
   if(accepted){
    if(clearPending(request)){selectedRun=value.run_id??selectedRun;status.textContent='';}
   }else if(command.action==='cancel'&&response.status===202&&matchesReply&&value.request_id===command.request_id){
    if(visibleRequest(request))status.textContent='';
   }else if(await exactControlRefusal(command,response,value)){
    if(clearPending(request))status.textContent=controlRefusalMessage(value);
   }else if(command.action==='start'&&[409,422].includes(response.status)&&value.search_operation_created===false
    &&(value.request_id===undefined||value.request_id===command.request_id)){
    if(clearPending(request))status.textContent=value.reason??value.detail??'The original service refused this request before creation.';
   }else if(visibleRequest(request))status.textContent='The original outcome is pending or unknown. Read saved searches before creating another task.';
  }catch{if(visibleRequest(request))status.textContent='The original reply is unavailable. Read saved searches to recover this same request.';}
  finally{if(finishPendingOperation(request))await read();}
 }
 async function readPendingStart(){
  if(disposed)return;
  const request=pendingIdentity(),original=request.command;
  if(!busy()&&['resume','recover'].includes(original?.action)){
   await read();if(!visibleRequest(request)||busy()||!sameStoredRequest(request))return;
   pendingOperations.set(request.scope,request);validate();
   try{
    const response=await fetch(commandEndpoint(original),{method:'POST',credentials:'same-origin',redirect:'error',
     headers:{'Content-Type':'application/json'},body:JSON.stringify({schema_version:'mas-original-optimization-control-read/1.0',command:original})}),value=await response.json();
    if(disposed)return;
    if(await exactControlRefusal(original,response,value)){
     if(clearPending(request))status.textContent=controlRefusalMessage(value);
    }else if(visibleRequest(request))status.textContent='The original control outcome is still unknown. The request remains retained.';
   }catch{if(visibleRequest(request))status.textContent='The exact original control outcome is unavailable. The request remains retained.';}
   finally{finishPendingOperation(request);}
   return;
  }
  if(busy()||original?.action!=='start'||original.execution_scope!=='component'){await read();await readProgress();return;}
  if(!sameStoredRequest(request))return;
  pendingOperations.set(request.scope,request);status.textContent='Reading the original search request.';validate();
  try{
   const observation={schema_version:'mas-component-optimization-start-read/1.0',request_id:crypto.randomUUID(),command:original};
   const response=await fetch(commandEndpoint(original),{method:'POST',credentials:'same-origin',redirect:'error',headers:{'Content-Type':'application/json'},body:JSON.stringify(observation)}),value=await response.json();
   if(disposed)return;
   if(await exactArchivedStartRead(original,observation,response,value)){
    if(clearPending(request))status.textContent=archivedMessage;
    return;
   }
   const bytes=await crypto.subtle.digest('SHA-256',new TextEncoder().encode(canonical(original))),hash=Array.from(new Uint8Array(bytes),v=>v.toString(16).padStart(2,'0')).join('');
   if(disposed)return;
   if(!response.ok||value.schema_version!=='mas-component-optimization-start-disposition/1.0'||value.request_id!==original.request_id||value.original_command_sha256!==hash||value.read_starts_calculation!==false)throw Error('The exact original search outcome is unavailable. The request remains retained.');
   if(value.search_operation_created===true&&value.status==='accepted'&&typeof value.run_id==='string'){
    if(clearPending(request)){selectedRun=value.run_id;status.textContent='Recovered the original saved request.';await read();}
   }else if(value.search_operation_created===false&&['refused','not_accepted'].includes(value.status)){
    if(clearPending(request))status.textContent=value.status==='not_accepted'?'The original service confirmed that this request did not create a search.':value.reason;
   }else if(visibleRequest(request))status.textContent='The original outcome is still unknown. The request remains retained.';
  }catch(error){if(visibleRequest(request))status.textContent=error.message;}
  finally{finishPendingOperation(request);}
 }
 category.onchange=populateInstances;instance.onchange=syncDraft;runSelect.onchange=()=>{progressToken++;selectedRun=runSelect.value;if(selectedRun)requestedHistory.add(selectedRun);renderRun();};
 minimum.oninput=()=>{automaticMinimum=false;validate();};maximum.oninput=validate;
 minimum.onblur=()=>{
  if(minimum.value||minimum.validity.badInput)return;
  automaticMinimum=true;setSuggestedMinimum();validate();
 };
 refresh.onclick=readPendingStart;continuePending.onclick=readPendingStart;
 // The V30 Set up card carries the user's evaluation limit (default 100).
 // Search method set-up: the one number field is the evaluation budget for random sampling and the number of generations for NSGA-II.
 const limitValue=()=>Number(document.getElementById('opt-limit')?.value);
 const generationMode=()=>window.__masOptAlgorithm!=='random'&&window.__masOptLimitMode==='generations';
 const evaluationLimit=()=>{if(generationMode())return 5000;const v=limitValue();return Number.isInteger(v)&&v>=1&&v<=5000?v:null;};
 const searchGenerations=()=>{if(!generationMode())return null;const v=limitValue();return Number.isInteger(v)&&v>=1&&v<=100?v:null;};
 // V2.1 experimental thermal feature: optional maximum U from the V30 Thermal settings.
 const thermalLimit=()=>{try{return typeof window.__masThermalLimit==='function'?window.__masThermalLimit():null;}catch{return null;}};
 // Robustness test (thesis 2026-11-26): optional search seed and random-sampling reference, set by the test script only (no UI).
 const searchSeed=()=>{const v=window.__masOptSeed;return Number.isInteger(v)&&v>=0&&v<=2147483647?v:null;};
 const searchAlgorithm=()=>window.__masOptAlgorithm==='random'?'random':null;
 form.onsubmit=event=>{event.preventDefault();validate();if(start.disabled)return;
  const locked=[...fixedSlots].sort();
  void send({schema_version:locked.length?'mas-component-optimization-command/1.1':'mas-component-optimization-command/1.0',execution_scope:'component',component_category:category.value,thickness_policy:'component_total_thickness_interval_qualified_slot_choices',request_id:crypto.randomUUID(),action:'start',accepted_model_ref:capabilities.accepted_model_ref,component_instance_id:instance.value,minimum_total_mm:minimum.value,maximum_total_mm:maximum.value,
   ...(locked.length?{fixed_slot_ids:locked}:{}),...(evaluationLimit()?{evaluation_limit:evaluationLimit()}:{}),...(thermalLimit()?{thermal_limit:thermalLimit()}:{}),...(searchSeed()!==null?{seed:searchSeed()}:{}),...(searchAlgorithm()?{algorithm:searchAlgorithm()}:{}),...(searchGenerations()?{generations:searchGenerations()}:{})});};
 if(disabled){status.textContent='This preview cannot start or control a search.';validate();renderRun();}else void read();
 let observedCheckpoint=null;
 async function observe(notice){
  if(disposed||disabled||!notice||typeof notice.checkpoint_record_sha256!=='string')return;
  const checkpoint=canonical([notice.run_id,notice.checkpoint_record_sha256,notice.partial_batch_count??0,notice.completed_count??null]);
  if(checkpoint===observedCheckpoint)return;
  observedCheckpoint=checkpoint;
  const current=runs.find(row=>row.run_id===notice.run_id);
  if(!current||current.details_loaded===false||notice.revision>current.revision)await read();
  if(readUnavailable){observedCheckpoint=null;return;}
  if(selectedRun===notice.run_id&&requestedDetails.has(notice.run_id))await readDetailed(notice.run_id);
  if(selectedRun===notice.run_id)await readProgress();
 }
 return {read,observe,dispose,setConnection(value){if(!disposed)charts.setConnection(value);}};
}
