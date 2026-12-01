import {mountWorkbenchProgress} from './workbench-progress.mjs';
import {savedMetricStatus} from './assessment-view.mjs';
import {mountComponentOptimizer} from './external-wall-example.mjs';
import {COMPONENT_LABELS,SINGULAR_LABELS,colour,readAssessmentModel,readAssessmentDetail,createAssessmentDetailSelection,retainModelSelection,modelIdentity,displayState,modelAnalysisOutcomeMatches,currentAnalysisContext,interruptedModelAnalysis,retainedAnalysisUnknown,analysisCommandsOverlap,nativeCapability,acceptedSelection,analysisScopeLabel,nextScientificScopeLabel,statusLabel,shown,unitLabel,markerPercent,currentScope,actionDescriptor,displayMetric,lifecycleCostPresentation,completedPublishedAnalysis,thicknessLabel,fixedTwoDisplay,sourceEvidenceLabel,bindAnalysisContinuation,analysisOperation,recoverOriginalReferenceAnalysis,analysisProxyRefusalMatches,renderModelRunDetails} from './assessment-view.mjs';
import {connectProjectClient,nativeModelChangeMatchesView,nativeCaptureCoversChange,currentNativeModel,runningAcceptedSnapshot,savedSnapshotReadNotice,savedSnapshotSelected,selectedDesktopNativeConnection} from './project-client-lifecycle.mjs';
import {savedSelectionPin,renderModelGwpLegend} from './assessment-view.mjs';
import {mountDesktopNative,mountProjectData} from './project-data.mjs';
import {facadeModelObject} from './scaffold-events.mjs';
import {mountMaterialLibrary} from './material-library.mjs';
import {mountProjectScenario} from './project-scenario.mjs';
import {mountResultsReport} from './report.mjs';
import {mountReportAnalysis} from './report-analysis.mjs';
import {createGeometryCache} from './geometry-cache.mjs';
import {desktopLibraryRequest,desktopOpenProjectChooser,desktopWorkspaceCapability} from './desktop-channel.mjs';
import {assessmentRoster,buildingGwpPresentation,currentModelStop,releaseOnlyModelAnalysisMatches,failedModelAnalysis,preDispatchModelFailureMatches} from './assessment-view.mjs';
import {componentResultMetric,mountComponentResults,createAssessmentReadQueue,lifecycleAmount} from './assessment-view.mjs';

const $=id=>document.getElementById(id);
const state={page:'assessment',component:'building',group:'',instance:'',slot:'',analysisPath:'Path_A'};
const componentResultsHost=document.createElement('section');componentResultsHost.className='component-results panel';
componentResultsHost.setAttribute('aria-label','Individual component results');
$('assessment-page').querySelector('.assessment-grid').after(componentResultsHost);
const componentResults=mountComponentResults(document,componentResultsHost,id=>{
 state.component='building';state.group='';state.instance=id;state.slot='';render();
});
let view=null,model=null,modelPromise=null;
let optimizerHost=null,optimizerController=null,optimizerScopeKey=null;
const geometryCache=createGeometryCache();let modelRevision=0,geometryModel=null,analysisSending=false,pendingAnalysis=null,analysisFlight=null;
let renderedModelKey=null,modelRenderingKey=null;
const pendingAnalysisKey='mas-original-analysis-command/1.0';
function runLocators(){
 const exact=new Set([pendingAnalysisKey,pendingAnalysisKey+':outcome','mas-external-wall-example-pending/1.0','mas.report-analysis.original.v1']);
 return [localStorage,sessionStorage].flatMap((storage,index)=>Array.from({length:storage.length},(_,i)=>storage.key(i))
  .filter(key=>key&&(exact.has(key)||key.startsWith(pendingAnalysisKey+':')||key.startsWith('mas-component-optimization-pending/2.0:')))
  .map(key=>({storage:index,key,value:storage.getItem(key)})));
}
let analysisRecoveryBlocked=false,restoredAnalysisRead=null,pendingObservation=null,retainedAnalysisNotice=null,nextRunScopeNotice=null;
let retainedUnknownAnalyses=[];
let analysisControlFlight=null;
let historyView=false,nativeConnection=null,connectionPanel=null,selectedNativeDocument=null,desktopNative=null;
let explicitlySelectedSnapshot=null;
let selectingSavedSnapshot=false;
let savedSnapshotSelectionPending=false;
let savedSnapshotReadSelection=null,savedSnapshotReadError=null;
let savedSnapshotOffer=null,selectionDescriptor=null;
let modelReadController=null,modelLifetime=new AbortController(),workspacePaused=false;
let expectedPublishedCapture=null;
const capturedIdentity=ref=>modelIdentity({...ref.scope,current_model:{ref}});
const savedSnapshotMode=()=>Boolean(historyView&&desktopNative&&explicitlySelectedSnapshot!==null&&view?.accepted_model_ref?.input_sha256===explicitlySelectedSnapshot);
function selectedNativeConnection(){
 if(!desktopNative)return nativeConnection;
 return selectedDesktopNativeConnection(nativeConnection,selectedNativeDocument);
}
const modelSelected=()=>!workspacePaused&&(!desktopNative||Boolean(selectedNativeDocument)||historyView);
const connectionMode=()=>{
 if(fixture)return 'current';
 if(desktopNative&&!selectedNativeDocument)return 'disconnected';
 if(expectedPublishedCapture!==null&&modelIdentity(view)!==expectedPublishedCapture)return 'publication_pending';
 if(!savedSnapshotMode()&&nativeModelChangeMatchesView(nativeModelChange,view))return 'capture_required';
 return currentNativeModel(selectedNativeConnection(),view);
};
let observedRunningRequest=null;
let historyProject=null,hiddenAssessmentHistory=new Set();
async function loadHistoryVisibility(projectId,signal){
 if(fixture||!projectId||historyProject===projectId)return;
 let descriptor;
 try{
  const response=await fetch('/api/material-pipeline/library',{cache:'no-store',credentials:'same-origin',redirect:'error',signal});
  if(!response.ok)return;
  descriptor=await response.json();
 }catch(error){if(signal.aborted)throw error;return;}
 if(signal.aborted||descriptor.assessment_scope?.project_id!==projectId)return;
 historyProject=projectId;
 hiddenAssessmentHistory=new Set(descriptor.hidden_assessment_history??[]);
}
function historyHidden(requestId){return view?.project_id===historyProject&&hiddenAssessmentHistory.has(requestId);}
let lastHistoryNotice=null;
let pendingClearDisplay=null;
async function onHistoryChanged(notice){
 if(view&&!sameProject(notice.binding))return;
 const key=JSON.stringify([notice.supervisor_session_id,notice.binding,notice.revision]);
 if(lastHistoryNotice===key)return;
 historyProject=null;
 try{
  if(view?.project_id)await loadHistoryVisibility(view.project_id,modelLifetime.signal);
  if(modelSelected())await read();
  lastHistoryNotice=key;
  showProgress();
 }catch(error){if(error.name!=='AbortError')$('live-status').textContent=error.message;}
}
function hasObservedAnalysisSnapshot(){
 if(!modelSelected())return false;
 const run=progressNotice?.analysis;
 if((connectionMode()==='current'||savedSnapshotMode())&&['Running','Paused'].includes(run?.status)&&run.accepted_model_ref?.input_sha256===view?.accepted_model_ref?.input_sha256)
  observedRunningRequest=run.request_id;
 const available=runningAcceptedSnapshot(progressNotice,view,observedRunningRequest,{requireObserved:Boolean(desktopNative)});
 observedRunningRequest=available?progressNotice.analysis.request_id:null;
 return available;
}
function showConnectionBinding(){
 if(fixture)return true;
 const mode=connectionMode(),current=mode==='current',assessment=state.page==='assessment';
 const runningSnapshot=hasObservedAnalysisSnapshot(),visible=current||runningSnapshot;
 if(!connectionPanel){
  connectionPanel=el('section',null,'panel');connectionPanel.id='native-model-connection';
  const text=el('p');text.setAttribute('role','status');const button=el('button');button.type='button';
  button.addEventListener('click',async()=>{
   if(workspacePaused)return;
   const saved=view?.saved_snapshot??(!view&&desktopNative?savedSnapshotOffer:null);
   if(saved&&selectionDescriptor?.alreadyPublished&&saved===savedSnapshotOffer){
    historyView=true;explicitlySelectedSnapshot=savedSelectionPin(saved).input_sha256;clientConnection?.resume();await read();
   }else if(saved){
    const lifetime=modelLifetime;selectingSavedSnapshot=true;button.disabled=true;
    savedSnapshotReadError=null;
    showConnectionBinding();
    const selection={locator:saved,readRequestId:crypto.randomUUID().replaceAll('-','')};
    savedSnapshotReadSelection=selection;
    try{
     const response=await fetch('/api/project-data/context',{method:'POST',cache:'no-store',credentials:'same-origin',redirect:'error',signal:lifetime.signal,
      headers:{'Content-Type':'application/json'},body:JSON.stringify({schema_version:'mas-select-saved-assessment-snapshot/1.0',saved_snapshot:saved,read_request_id:selection.readRequestId})});
     const result=await response.json();
     if(lifetime.signal.aborted)return;
     const pending=response.status===202&&result.status==='pending'&&result.read_request_id===selection.readRequestId
      &&Number.isSafeInteger(result.read_sequence)&&result.read_sequence>0;
     if(!response.ok||(!pending&&(response.status!==200||!savedSnapshotSelected(result,selection))))throw Error(result.reason??'The saved snapshot could not be selected.');
     historyView=true;explicitlySelectedSnapshot=savedSelectionPin(saved).input_sha256;
     clientConnection?.resume();
     savedSnapshotSelectionPending=pending;
     if(pending){selection.readSequence=result.read_sequence;}
     else{savedSnapshotReadSelection=null;await read();void refreshProjectData();}
    }catch(error){if(!lifetime.signal.aborted){savedSnapshotReadSelection=null;savedSnapshotSelectionPending=false;savedSnapshotReadError=error.message;text.textContent=error.message;}return;}
    finally{if(!lifetime.signal.aborted){selectingSavedSnapshot=false;button.disabled=savedSnapshotSelectionPending;if(observeSavedSnapshotRead(progressNotice))void read();}}
   }else if(savedSnapshotMode()&&selectedNativeDocument){
    historyView=false;explicitlySelectedSnapshot=null;await read();
   }else if(desktopNative){
    const ref=view?.accepted_model_ref;
    if(ref){historyView=true;explicitlySelectedSnapshot=ref.input_sha256;}
   }else{historyView=!historyView;explicitlySelectedSnapshot=historyView?view?.accepted_model_ref?.input_sha256:null;}
   render();showProgress();
  });
  if(desktopNative){
   const connect=el('button','Connect Revit model');connect.type='button';connect.addEventListener('click',()=>{showPage('project');$('native-document').focus();});
   connectionPanel.append(text,connect,button);
  }else connectionPanel.append(text,button);
  $('assessment-page').before(connectionPanel);
 }
 connectionPanel.hidden=!(assessment||state.page==='report')||(current&&!historyView);
 connectionPanel.firstChild.textContent=savedSnapshotReadError??(selectingSavedSnapshot?'Reading the selected saved snapshot…':historyView&&(view?.saved_snapshot||!view)?(savedSnapshotSelectionPending?'Reading the selected saved snapshot… The result will appear automatically.':'Reading the selected saved snapshot…'):savedSnapshotMode()?'Saved snapshot · Run uses the accepted geometry and quantities shown here.':historyView?'History · saved model and results.':
  runningSnapshot?'Revit connection unavailable · showing the accepted analysis snapshot.':
   mode==='publication_pending'?'Model saved. Waiting for its current assessment publication.':
   mode==='capture_required'?'Revit model connected. Open Project & Data to preview and sync the model.':
  mode==='ambiguous'?'Multiple Revit documents are connected. Select the intended document in Project & Data.':
  desktopNative?'Select a Revit document in Project & Data, or open the saved snapshot.':
  'No live Revit model connected. Open the current model and run the MAS Dynamo entry to connect.');
 connectionPanel.lastChild.textContent=historyView&&!view?.saved_snapshot?'Return to live connection':desktopNative?'Use saved snapshot':'View saved results';
 connectionPanel.lastChild.disabled=selectingSavedSnapshot||savedSnapshotSelectionPending||!(view?.current_model||view?.saved_snapshot||view?.historical_assessment||savedSnapshotOffer);
 connectionPanel.lastChild.hidden=runningSnapshot&&!historyView||savedSnapshotMode()&&!selectedNativeDocument;
 $('assessment-page').hidden=!assessment||(!visible&&!historyView);
 if(desktopNative){
  const projectOverview=$('project-overview').closest('section');if(projectOverview)projectOverview.hidden=!view?.current_model;
 }
 if(assessment&&!visible&&!historyView){
  $('project-name').textContent='Revit connection';$('snapshot-caption').textContent=mode==='capture_required'?'Current document awaits capture':'Not connected to an accepted current model';
  $('page-title').textContent=assessment?'Assessment':$('page-title').textContent;
  $('live-status').textContent='';
  if(modelRunDetailsHost)modelRunDetailsHost.hidden=true;
 }
  if(historyView)$('snapshot-caption').textContent=(savedSnapshotMode()?'Saved snapshot · ':'History · ')+analysisScopeLabel(view);
 return !assessment||visible||historyView;
}
let earlierAnalysis=null,earlierReadPending=null,earlierReading=false,earlierObservation=null;
let savedProgressSource=null,savedProgressValue=null;
let observedPublication=null,progressNotice=null,connectionState='connecting',recoverScope=null,progressPanel=null;
const publicationReads=createAssessmentReadQueue(readPublication,version=>version===observedPublication);
let publicationRetry=null,publicationRetryDelay=1000;
function sameProject(scope){const target=view??progressNotice?.binding;return Boolean(target&&scope?.project_id===target.project_id&&scope?.assessment_session_id===target.assessment_session_id);}
function savedAnalysisProgress(){
 if(view===savedProgressSource)return savedProgressValue;
 savedProgressSource=view;savedProgressValue=null;
 const saved=view?.model_analysis;
 if(!saved||!['Path_A','Path_B'].includes(saved.path_id)||typeof saved.original_result_ref?.result_id!=='string'
     ||!/^[a-f0-9]{64}$/.test(saved.original_result_ref?.result_sha256??''))return null;
 const action=actionDescriptor(view,saved.path_id==='Path_B'?'analyze_path_b':'analyze');
 const pending=action&&{endpoint:action.endpoint,body:action.body,
     continuation:{original_command_sha256:saved.original_command_sha256}};
 const unknown=saved.operation_outcome==='unknown'||saved.analysis_status==='OUTCOME_UNKNOWN';
 if(!action||!(unknown?modelAnalysisOutcomeMatches(saved,pending):completedPublishedAnalysis(view,pending)))return null;
 const acceptedIds=new Set(view.component_instances.map(row=>row.instance_id));
 const scientificIds=saved.scientific_scope?.instance_ids;
 const ids=Array.isArray(scientificIds)?new Set(scientificIds):acceptedIds;
 const identity={request_id:saved.request_id,scope:saved.accepted_model_ref.scope,accepted_model_ref:saved.accepted_model_ref,saved_summary:true};
 if(unknown)return savedProgressValue={...identity,status:'Outcome unknown',phases:{},
  reason:'This saved partial summary records an unconfirmed role outcome. Original operation status is checked separately; no analysis is resubmitted.'};
 if(saved.analysis_status==='STOPPED'){
  const stopped=saved.stop_observation,finished=stopped?.processed_instance_ids,remaining=stopped?.unprocessed_instance_ids,
   references=stopped?.unprocessed_reference_instance_ids;
  const combined=Array.isArray(finished)&&Array.isArray(remaining)?[...finished,...remaining]:null;
  const exact=combined&&new Set(combined).size===combined.length&&combined.every(id=>ids.has(id)&&acceptedIds.has(id))
   &&(!saved.scientific_scope||combined.length===ids.size);
  const referencePending=exact&&Array.isArray(references)&&new Set(references).size===references.length&&references.every(id=>finished.includes(id));
  const closed=stopped?.reason==='ORIGINAL_MODEL_REQUEST_END_AT_SAFE_BOUNDARY'?'Ended':'Stopped';
  return savedProgressValue={...identity,status:closed,processed:exact?finished.length:null,total:exact?combined.length:null,
   remaining:exact?remaining.length:null,reference_pending:referencePending?references.length:null,phases:{},
   reason:'Saved results are available.'};
 }
 const processed=new Set([...Object.keys(saved.component_outcomes??{}),...Object.keys(saved.reason_codes??{})].filter(id=>ids.has(id)));
 const missing=new Set([...Object.keys(saved.reason_codes??{}),...Object.keys(saved.reference_reason_codes??{})].filter(id=>ids.has(id)));
 return savedProgressValue={...identity,
     status:saved.analysis_status==='COMPLETED'&&!missing.size?'Completed':'Completed with gaps',
     processed:processed.size,total:ids.size,missing:missing.size,phases:{}};
}
function showProgress(){
 if(desktopLibraryOnly)return;
 $('workspace-progress').hidden=state.page!=='assessment'||Boolean(desktopNative&&!modelSelected());
 if(!progressPanel)progressPanel=mountWorkbenchProgress($('workspace-progress'),{document});
 const live=progressNotice?.analysis,connection=selectedNativeConnection(),liveDocument=connection?.state==='connected'?connection.documents?.[0]?.document_unique_id:null;
 const sameSnapshot=live?.accepted_model_ref?.input_sha256===view?.accepted_model_ref?.input_sha256;
 const currentLive=Boolean(view?.current_model)&&sameProject(live?.scope)&&(fixture||savedSnapshotMode()&&sameSnapshot||hasObservedAnalysisSnapshot()||liveDocument&&live.accepted_model_ref?.scope?.native_document_unique_id===liveDocument);
 const candidate=currentLive?live:(connectionMode()==='current'||savedSnapshotMode())&&(!pendingAnalysis||!currentAnalysisContext(view,pendingAnalysis))?savedAnalysisProgress():null;
 const showCandidate=sameProject(candidate?.scope)&&(!historyHidden(candidate?.request_id)
  ||['Running','Paused'].includes(candidate?.status));
 const run=showCandidate?candidate:null;
 updateAnalysisStopControl();
 progressPanel.update(run,{connectionState,pending:Boolean(pendingAnalysis),modelReady:(connectionMode()==='current'||savedSnapshotMode())&&Boolean(view?.current_model),savedSnapshot:savedSnapshotMode(),
  snapshotMatches:!run||!view||run.accepted_model_ref?.input_sha256===view.accepted_model_ref?.input_sha256,
  instanceName:view?.component_instances.find(row=>row.instance_id===run?.instance_id)?.display_name??''});
 // V30 run view: the same observed run, presentation only.
 document.dispatchEvent(new CustomEvent('mas:progress',{detail:{run,connectionState}}));
 const optimizer=progressNotice?.optimization;
 const liveSearch=connectionState==='connected'&&sameProject(progressNotice?.binding)
  &&['queued','running','pause_requested','cancel_requested'].includes(optimizer?.status);
 desktopNative?.setCaptureBlock(currentLive&&['Running','Paused'].includes(live?.status)?'End the current assessment before accepting a new scope.'
  :liveSearch?'End the current search in Optimization before accepting a new scope.':'');
}
let progressClock=null;
function startProgressClock(){if(progressClock===null)progressClock=window.setInterval(()=>{if(modelSelected()&&progressNotice?.analysis?.status==='Running')showProgress();},5000);}
window.addEventListener('pagehide',()=>{if(progressClock!==null)window.clearInterval(progressClock);progressClock=null;});
window.addEventListener('pageshow',startProgressClock);startProgressClock();
function observeSavedSnapshotRead(notice){
 if(selectingSavedSnapshot)return false;
 const outcome=savedSnapshotReadNotice(notice,savedSnapshotReadSelection);
 if(!outcome)return false;
 savedSnapshotReadSelection=null;
 savedSnapshotSelectionPending=false;
 if(outcome.read_status==='selected'){
  savedSnapshotReadError=null;void refreshProjectData();showConnectionBinding();return true;
 }else{
  if(!view){historyView=false;explicitlySelectedSnapshot=null;if(desktopNative&&!selectedNativeDocument)clientConnection?.pause();}
  savedSnapshotReadError=outcome.read_status==='expired'
   ?'Saved snapshot read status is unavailable. Use saved snapshot to try reading it again.'
   :'Saved snapshot read failed: '+outcome.reason;
  showConnectionBinding();
 }
 return false;
}
function onProgress(notice){
 if(workspacePaused)return;
 if(view&&!sameProject(notice.binding))return;
 const connectionIdentity=value=>JSON.stringify(value&&[value.state,value.documents]);
 const previousControl=stopTarget();
 const previousConnection=connectionIdentity(nativeConnection);nativeConnection=notice.native_connection??null;
 const priorAnalysis=progressNotice?.analysis;
 progressNotice=notice;const readSaved=observeSavedSnapshotRead(notice);if(modelSelected())void projectEditor.observeSave(notice);observeOriginalAnalysis();showProgress();
 const activeControl=stopTarget();
 if(previousControl?.status!==activeControl?.status||previousControl?.requested!==activeControl?.requested)analysisControls();
 if(connectionIdentity(nativeConnection)!==previousConnection){if(!desktopNative&&!savedSnapshotMode())historyView=false;if(state.page==='project'||selectedNativeDocument)void desktopNative?.refresh();render();analysisControls();}
 const publication=notice.publication;
 const revision=publication?.publication_version??publication?.publication_sha256;
 if(!selectingSavedSnapshot&&savedSnapshotReadSelection===null){
  if(readSaved)void read();
  else if(modelSelected()&&revision&&(!view||sameProject(publication.scope)))void publicationReads.request(revision);
 }
 const phase=value=>JSON.stringify([value?.accepted_model_ref,value?.status,value?.instance_id,value?.domain,value?.stage]);
 if(state.page==='assessment'&&view&&phase(priorAnalysis)!==phase(notice.analysis))componentResults.update(view,state.instance,notice.analysis);
 observeOptimizer(notice.optimization);
}
let originalReadRevision=null;
function observeOriginalAnalysis(){
 if(!fixture&&connectionMode()!=='current'&&!savedSnapshotMode())return;
 observeEarlierAnalysis();
 if(!pendingAnalysis||analysisSending||!progressNotice)return;
 if(retainedAnalysisUnknown(view,pendingAnalysis,progressNotice)){
  retainedUnknownAnalyses.push(pendingAnalysis);pendingAnalysis=null;restoredAnalysisRead=null;
  analysisControls();showProgress();return;
 }
 const id=pendingAnalysis.body.request_id,ready=progressNotice.operations?.some(row=>row.request_id===id&&row.response_ready===true);
 const restored=restoredAnalysisRead===id;
 const token=id+':'+progressNotice.supervisor_session_id+':'+(ready?progressNotice.notification_revision:'restored');
 if((ready||restored)&&token!==originalReadRevision){originalReadRevision=token;restoredAnalysisRead=null;void submitAnalysis();}
}
const legacyAnalysisLocatorKey=()=>pendingAnalysisKey+':'+view.project_id+':'+view.assessment_session_id;
function analysisLocatorKey(value,legacy=false){
 const body=value.body,scope=body.scope??body.accepted_model_ref.scope;
 return pendingAnalysisKey+':'+scope.project_id+':'+scope.assessment_session_id+':'+JSON.stringify([
     body.accepted_model_ref?.input_sha256??scope.snapshot_id,body.input_context_sha256??body.reference_dependency_sha256??body.input_sha256,
     ...(legacy?[]:[body.path_id,body.reference_method??null]),...(body.operation_generation_sha256?[body.operation_generation_sha256]:[])]);
}
function retainAnalysisLocator(value){const raw=JSON.stringify(value);localStorage.setItem(analysisLocatorKey(value),raw);if(currentAnalysisContext(view,value))sessionStorage.setItem(pendingAnalysisKey,raw);}
function clearAnalysisLocator(value=pendingAnalysis){
 const raw=JSON.stringify(value);
 for(const key of [analysisLocatorKey(value),analysisLocatorKey(value,true)])
  if(localStorage.getItem(key)===raw)localStorage.removeItem(key);
 if(sessionStorage.getItem(pendingAnalysisKey)===raw)sessionStorage.removeItem(pendingAnalysisKey);
}
function reconcilePublishedAnalysis(){
 // Saved scientific output is not proof that its original transport settled.
 // Only the matching Owner release receipt may remove a recovery locator.
 for(const original of [pendingAnalysis,...retainedUnknownAnalyses]){
  if(!completedPublishedAnalysis(view,original))continue;
  if(pendingAnalysis===original)pendingObservation={request_id:original.body.request_id,
   status:view.model_analysis?.analysis_status==='STOPPED'?'closed':'unknown'};
 }
}
function selectedAnalysis(){if(!view)return null;return actionDescriptor(view,state.analysisPath==='Path_B'?'analyze_path_b':'analyze');}
function retainedAnalysisBlocks(action){
 return Boolean(action&&(interruptedModelAnalysis(view,action.body)||retainedUnknownAnalyses.some(row=>analysisCommandsOverlap(row,action))
  ||failedModelAnalysis(view,earlierAnalysis)&&earlierObservation?.status!=='failed_released'&&analysisCommandsOverlap(earlierAnalysis,action)));
}
async function restoreAnalysis(mayPublish=()=>true){
 analysisRecoveryBlocked=true;
 try{
  const actions=[actionDescriptor(view,'analyze'),actionDescriptor(view,'analyze_path_b'),...view.component_instances.map(row=>actionDescriptor(row,'refresh_gwp_reference'))].filter(Boolean);
  const raw=[...new Set([...actions.flatMap(action=>[localStorage.getItem(analysisLocatorKey(action)),localStorage.getItem(analysisLocatorKey(action,true))]),...Array.from({length:localStorage.length},(_,index)=>localStorage.key(index)).filter(key=>key?.startsWith(legacyAnalysisLocatorKey()+':')).map(key=>localStorage.getItem(key)),localStorage.getItem(legacyAnalysisLocatorKey()),sessionStorage.getItem(pendingAnalysisKey)].filter(Boolean))];
  const locators=raw.map(value=>JSON.parse(value)).filter(saved=>['mas-canonical-assessment-analyze/1.0','mas-canonical-model-analyze/1.0'].includes(saved?.body?.schema_version)&&saved.endpoint==='/api/assessment/analyze'&&(saved.body.scope??saved.body.accepted_model_ref?.scope)?.project_id===view.project_id&&(saved.body.scope??saved.body.accepted_model_ref?.scope)?.assessment_session_id===view.assessment_session_id);
  retainedUnknownAnalyses=locators.filter(saved=>retainedAnalysisUnknown(view,saved,progressNotice));
  const current=locators.filter(saved=>!retainedUnknownAnalyses.includes(saved)&&currentAnalysisContext(view,saved));
  if(new Set(current.map(saved=>JSON.stringify(saved))).size>1)throw Error('More than one retained operation matches the current analysis context. Their original identities remain retained.');
  pendingAnalysis=current[0]??null;
  const earlier=locators.find(saved=>!retainedUnknownAnalyses.includes(saved)&&!currentAnalysisContext(view,saved))??null;
  if(earlier?.body.request_id!==earlierAnalysis?.body.request_id){earlierAnalysis=earlier;earlierReadPending=earlier?.body.request_id??null;earlierObservation=null;}
  reconcilePublishedAnalysis();
  if(pendingAnalysis){retainAnalysisLocator(pendingAnalysis);restoredAnalysisRead=pendingAnalysis.body.request_id;}
  else{
   const response=await modelFetch('/api/material-pipeline/library',{cache:'no-store',credentials:'same-origin',redirect:'error'});
   if(!response.ok)throw Error('The original analysis recovery descriptor is unavailable (HTTP '+response.status+').');
   const selected=view,descriptor=await response.json();if(!mayPublish()||view!==selected)return;
   const recovered=await recoverOriginalReferenceAnalysis(selected,descriptor);if(!mayPublish()||view!==selected)return;
   if(recovered){retainAnalysisLocator(recovered);pendingAnalysis=recovered;restoredAnalysisRead=recovered.body.request_id;}
  }
  analysisRecoveryBlocked=false;
 }catch(error){if(mayPublish()){pendingAnalysis=null;analysisRecoveryBlocked=true;$('live-status').textContent=error.message+' Original recovery remains pending; no analysis was sent.';}}
}
async function releaseOriginalAnalysis(original,currentOwner,isCurrent){
 const body=await analysisOperation(original,'release',currentOwner);
 if(!isCurrent())return false;
 const response=await fetch('/api/assessment/analyze/operation',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body),credentials:'same-origin',redirect:'error'});
 if(!response.ok)throw Error(`HTTP ${response.status}`);
 const receipt=await response.json();
 if(receipt.status!=='released'||receipt.request_id!==original.body.request_id)throw Error('Original release receipt did not match.');
 return isCurrent();
}
async function observeEarlierAnalysis(){
 if(!earlierAnalysis||!progressNotice||earlierReading||earlierReadPending!==earlierAnalysis.body.request_id)return;
 const original=earlierAnalysis;earlierReadPending=null;earlierReading=true;
 try{
  const owner=await fetch('/api/material-pipeline/library',{cache:'no-store',credentials:'same-origin',redirect:'error'});
  if(!owner.ok)throw Error('The earlier analysis Owner descriptor is unavailable.');
  const currentOwner=await owner.json(),body=await analysisOperation(original,'read',currentOwner);
  const response=await fetch('/api/assessment/analyze/operation',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body),credentials:'same-origin',redirect:'error'}),result=await response.json();
  if(earlierAnalysis!==original)return;
  if(response.status===200&&await preDispatchModelFailureMatches(result,original)){
   if(await releaseOriginalAnalysis(original,currentOwner,()=>earlierAnalysis===original)){
    clearAnalysisLocator(original);earlierObservation={request_id:original.body.request_id,status:'failed_released'};
   }
   return;
  }
  earlierObservation={request_id:original.body.request_id,status:response.ok&&modelAnalysisOutcomeMatches(result,original)&&result.state==='COMPLETED'&&result.operation_outcome!=='unknown'&&result.analysis_status!=='OUTCOME_UNKNOWN'?'saved':'unknown'};
 }catch{if(earlierAnalysis===original)earlierObservation={request_id:original.body.request_id,status:'unknown'};}
 finally{earlierReading=false;analysisControls();}
}
function analysisControls(){
 $('building-scenario-panel').hidden=desktopLibraryOnly||Boolean(desktopNative&&!modelSelected())||state.page!=='project';$('refresh').hidden=state.page==='optimization';
 $('change-model-scope').hidden=state.page!=='assessment'||!desktopNative;
 $('analyze').hidden=state.page!=='assessment';$('analysis-path-control').hidden=state.page!=='assessment';$('snapshot-caption').hidden=state.page!=='assessment';$('live-status').hidden=state.page!=='assessment';$('refresh').textContent='Refresh';
 const runButton=$('analyze');
 updateAnalysisStopControl();
 if(!view){
  if(nextRunScopeNotice)nextRunScopeNotice.hidden=true;
  runButton.removeAttribute('aria-describedby');
  runButton.disabled=true;$('analysis-path').disabled=true;syncPathButtons();return;
 }
 for(const choice of $('analysis-path').options)choice.disabled=fixture||!actionDescriptor(view,choice.value==='Path_B'?'analyze_path_b':'analyze');
 const activeControl=stopTarget();
 $('analysis-path').value=pendingAnalysis?.body.path_id??state.analysisPath;
 $('analysis-path').disabled=analysisSending||analysisRecoveryBlocked||Boolean(pendingAnalysis||activeControl);
 document.querySelectorAll('[data-reference-refresh]').forEach(button=>button.disabled=fixture||historyView||connectionMode()!=='current'||analysisSending||analysisRecoveryBlocked||Boolean(pendingAnalysis)
  ||retainedUnknownAnalyses.some(row=>row.body.request_id===button.dataset.referenceRefresh));
 const action=selectedAnalysis(),referenceOnly=Boolean(action?.body.reference_method),modelAction=action?.body.schema_version==='mas-canonical-model-analyze/1.0';
 const nativeModelChanged=!pendingAnalysis&&!savedSnapshotMode()&&nativeModelChangeMatchesView(nativeModelChange,view);
 const sourceReady=analysisSourceReady(action);
 const needsProjectSave=action?.start_blocker==='EXACT_SAVED_ORIGINAL_PROJECT_CONTEXT_REQUIRED';
 const preview=needsProjectSave&&!pendingAnalysis?'Save the project settings in Project & Data before running this assessment.':state.page==='assessment'&&sourceReady&&!pendingAnalysis&&!analysisRecoveryBlocked&&!nativeModelChanged&&modelAction&&view.assessment_coverage?.next_scientific_scope
  ?nextScientificScopeLabel(view,action)??'Next scientific scope is unavailable for this accepted model.':'';
 if(preview){
  if(!nextRunScopeNotice){nextRunScopeNotice=el('p',null,'muted');nextRunScopeNotice.id='next-scientific-scope';$('snapshot-caption').after(nextRunScopeNotice);}
  const needsFacadeSync=view.building_quantity_publication?.reason_codes?.includes('BUILDING_FACADE_LEVEL_MEASUREMENTS_NOT_IN_SNAPSHOT');
  nextRunScopeNotice.textContent=needsFacadeSync?`${preview} To include scaffolding, preview the model scope and save a new snapshot.`:preview;nextRunScopeNotice.hidden=false;
  runButton.setAttribute('aria-describedby',nextRunScopeNotice.id);
 }else if(nextRunScopeNotice){nextRunScopeNotice.hidden=true;runButton.removeAttribute('aria-describedby');}
 const retainedBlock=retainedAnalysisBlocks(action);
 $('analyze').disabled=fixture||analysisSending||analysisRecoveryBlocked||nativeModelChanged||!(pendingAnalysis??selectedAnalysis())||(!pendingAnalysis&&!modelAction&&!referenceOnly&&state.analysisPath==='Path_B'&&!scenarioEditor.ready())||(!pendingAnalysis&&!modelAction&&!referenceOnly&&state.analysisPath==='Path_B'&&!projectEditor.savedScenarioReady());
 const ended=view.model_analysis?.request_id===action?.body.request_id&&view.model_analysis?.analysis_status==='STOPPED'
  &&view.model_analysis.stop_observation?.reason==='ORIGINAL_MODEL_REQUEST_END_AT_SAFE_BOUNDARY';
 runButton.disabled=runButton.disabled||Boolean(pendingAnalysis||activeControl)||retainedBlock||!sourceReady||ended||needsProjectSave;
 const earlier=Boolean(earlierAnalysis)&&!historyHidden(earlierAnalysis.body?.request_id),pendingStatus=pendingObservation?.request_id===pendingAnalysis?.body.request_id?pendingObservation?.status:null;
 const failedAction=interruptedModelAnalysis(view,action?.body)&&view.model_analysis.state==='FAILED';
 const runStatus=activeControl?.status??(pendingAnalysis?(pendingStatus==='closed'?'Saved':pendingStatus==='unknown'?'Unconfirmed':connectionState==='connected'?'Running':'Status unavailable'):null);
 runButton.textContent=runStatus??(ended?'Ended':failedAction?'Failed':retainedBlock?'Unconfirmed':referenceOnly?'Update range':'Run');syncPathButtons();
 runButton.title=ended?'Change the scope or inputs to start a new assessment.':pendingAnalysis?'Read the exact original operation.':failedAction?'The Owner must supply a new analysis request for this scope.':retainedBlock?'The original analysis remains retained.':runButton.disabled?'A registered analysis action and qualified frozen scope are required.':preview||'Analyze only the accepted scope: '+analysisScopeLabel(view);
 if(!retainedAnalysisNotice){retainedAnalysisNotice=document.createElement('details');retainedAnalysisNotice.id='retained-analysis-notice';retainedAnalysisNotice.className='retained-analysis-notice';retainedAnalysisNotice.append(el('summary'),el('p'));$('snapshot-caption').after(retainedAnalysisNotice);}
 const activeFailure=view.model_analysis?.state==='FAILED'&&['analyze','analyze_path_b'].some(key=>interruptedModelAnalysis(view,actionDescriptor(view,key)?.body));
 const interrupted=retainedUnknownAnalyses.length>0||!activeFailure&&['analyze','analyze_path_b'].some(key=>interruptedModelAnalysis(view,actionDescriptor(view,key)?.body));
 const earlierStatus=earlierObservation?.status;
 retainedAnalysisNotice.hidden=state.page!=='assessment'||!earlier&&!interrupted&&!activeFailure;
 retainedAnalysisNotice.firstChild.textContent=interrupted?'Original request unconfirmed':activeFailure?'Original analysis failed':earlierStatus==='failed_released'?'Earlier analysis failed':earlierStatus==='saved'?'Earlier result saved':'Earlier request unconfirmed';
 retainedAnalysisNotice.lastChild.textContent=interrupted?'The interrupted analysis remains unconfirmed and its original identity is retained. Saved results and independent actions remain available.':activeFailure?'The Owner recorded a failure for this request. A new Owner-issued request is required to run this scope.':earlierStatus==='failed_released'?'The earlier analysis failed before scientific dispatch. Its original response was released.':earlier?(earlierStatus==='saved'?'The earlier snapshot analysis has a saved result. Its original recovery locator remains retained.':'Earlier analysis outcome unconfirmed. Its original request is retained separately from the current saved results.') :'';
}
function stopTarget(){
 return fixture||!modelSelected()||(desktopNative&&connectionMode()!=='current'&&!savedSnapshotMode()&&observedRunningRequest!==progressNotice?.analysis?.request_id)||state.page!=='assessment'||connectionState!=='connected'||historyView&&!savedSnapshotMode()
  ?null:currentModelStop(view,progressNotice,pendingAnalysis);
}
function sameControl(target,other){
 return Boolean(target&&other&&target.request_id===other.request_id&&target.owner_pid===other.owner_pid
  &&target.owner_session_id===other.owner_session_id&&target.control_revision===other.control_revision);
}
const assessmentButtons={pause:'pause-analysis',resume:'resume-analysis',end:'stop-analysis'};
function retryAnalysisTarget(){
 if(fixture||!view||!modelSelected()||state.page!=='assessment'||stopTarget())return null;
 const target=pendingAnalysis??retainedUnknownAnalyses.find(row=>currentAnalysisContext(view,row));
 if(!target)return null;
 const unknown=pendingObservation?.request_id===target.body.request_id&&pendingObservation.status==='unknown';
 const retryable=['Failed','Outcome unknown'].includes(progressNotice?.analysis?.status);
 return unknown||retryable||retainedUnknownAnalyses.includes(target)?target:null;
}
function updateAnalysisStopControl(){
 const target=stopTarget();
 if(!sameControl(analysisControlFlight,target))analysisControlFlight=null;
 const pending=analysisControlFlight?.control;
 const waiting={pause:target?.pause_requested,resume:false,end:target?.requested};
 const labels={pause:'Pause',resume:'Resume',end:'Stop'};
 const busyLabels={pause:'Pausing…',resume:'Resuming…',end:'Stopping…'};
 for(const [action,id] of Object.entries(assessmentButtons)){
  const button=$(id),allowed=Boolean(target?.controls.includes(action)),transition=waiting[action]||pending===action;
  button.hidden=!allowed&&!transition;
  button.disabled=!allowed||Boolean(pending||transition);
  button.textContent=transition?busyLabels[action]:labels[action];
 }
 const retry=$('retry-analysis');
 retry.hidden=!retryAnalysisTarget();retry.disabled=analysisSending;
 retry.title='Read the original request status';
}
async function requestAnalysisControl(control){
 const target=stopTarget();
 if(!target?.controls.includes(control)||sameControl(analysisControlFlight,target))return;
 const flight={...target,control};analysisControlFlight=flight;updateAnalysisStopControl();
 const stillCurrent=()=>sameControl(stopTarget(),target);
 try{
  const descriptor=await fetch('/api/material-pipeline/library',{cache:'no-store',credentials:'same-origin',redirect:'error'});
  if(!descriptor.ok)throw Error('The current analysis Owner is unavailable.');
  const owner=await descriptor.json();
  if(!stillCurrent())return;
  if(owner.owner_pid!==target.owner_pid||owner.transport_instance_id!==target.owner_session_id)
   throw Error('The original analysis Owner has changed.');
  const original=target.owned??await bindAnalysisContinuation(target.action,owner);
  const legacy=target.control_revision===null;
  const body=await analysisOperation(original,legacy?'stop':control,owner,target.control_revision);
  if(!stillCurrent())return;
  const response=await fetch('/api/assessment/analyze/operation',{method:'POST',headers:{'Content-Type':'application/json'},
   body:JSON.stringify(body),credentials:'same-origin',redirect:'error'});
  const result=await response.json();
  if(!stillCurrent())return;
  const acknowledged=legacy?result.schema_version==='mas-original-model-stop-receipt/1.0'&&result.status==='stop_requested':
   result.schema_version==='mas-original-model-control-receipt/1.0'&&result.status==='accepted'&&result.action===control&&result.control_revision===target.control_revision+1;
  if(response.status!==202||!acknowledged||result.request_id!==target.request_id
    ||result.original_command_sha256!==original.continuation.original_command_sha256)
   throw Error('Check the current assessment status before retrying the control.');
  flight.acknowledged=true;
  $('live-status').textContent=control==='resume'?'Resuming the original assessment.':control==='pause'?
   'Pausing after the current work is saved.':'Ending after the current work is saved.';
 }catch(error){if(stillCurrent())$('live-status').textContent=error.message;}
 finally{
  if(analysisControlFlight===flight&&(!flight.acknowledged||!stillCurrent()))analysisControlFlight=null;
  updateAnalysisStopControl();
 }
}
function analysisSourceReady(action){
 return (!expectedPublishedCapture||modelIdentity(view)===expectedPublishedCapture)
  &&(!historyView&&connectionMode()==='current'||savedSnapshotMode()&&action?.body.schema_version==='mas-canonical-model-analyze/1.0');
}
const params=new URLSearchParams(location.search),fixture=params.get('fixture')==='1';
const endpoint=fixture?'./fixtures/assessment.json':'/api/assessment';
const resultsReport=mountResultsReport(document,{loadDetail:loadObjectDetail,fixture});
const decisionActions=mountReportAnalysis(document,{loadDetail:loadObjectDetail});
let decisionProject=null;
// Retain the existing single-client lifecycle; attachment starts no science.
let nativeModelChange=null,queuedNativeModelChange=null,nativeChangeNotice=null;
function showNativeModelChange(){
 if(nativeModelChangeMatchesView(queuedNativeModelChange,view)){nativeModelChange=queuedNativeModelChange;queuedNativeModelChange=null;}
 const connection=selectedNativeConnection(),row=connection?.state==='connected'?connection.documents?.[0]:null;
 const historical=Boolean(row?.document_unique_id===view?.native_document_unique_id&&row?.capture_required)
  ||nativeModelChangeMatchesView(nativeModelChange,view);
 if(!nativeChangeNotice){nativeChangeNotice=el('p',null,'boundary-note');nativeChangeNotice.id='native-model-change-notice';nativeChangeNotice.setAttribute('role','status');$('snapshot-caption').after(nativeChangeNotice);}
 nativeChangeNotice.hidden=!historical||state.page!=='assessment';
 nativeChangeNotice.textContent=historical?'Revit has changed. Sync the model in Project & Data, then run the assessment to update the affected costs and GWP.':'';
 if(historical&&!$('snapshot-caption').textContent.endsWith(' · historical'))$('snapshot-caption').textContent+=' · historical';
 if(!historical&&$('snapshot-caption').textContent.endsWith(' · historical'))$('snapshot-caption').textContent=$('snapshot-caption').textContent.slice(0,-' · historical'.length);
}
let clientConnection=null;
const desktopCapability=fixture?null:await desktopWorkspaceCapability(window),desktopMaterials=Boolean(desktopCapability);
if(desktopCapability?.installation_id){$('open-project-chooser').hidden=false;$('open-project-chooser').addEventListener('click',()=>desktopOpenProjectChooser(window));}
const desktopLibraryOnly=desktopMaterials&&location.origin==='https://mas.desktop.invalid';
desktopNative=desktopMaterials&&!desktopLibraryOnly?mountDesktopNative(document,{onSelection:documentRef=>{
 if(workspacePaused)return;
 if(pendingClearDisplay&&documentRef?.display_history_ack===pendingClearDisplay){
  pendingClearDisplay=null;
  $('live-status').textContent='Run history cleared. Dynamo confirmed an empty results preview.';
 }
 const changed=selectedNativeDocument?.connection_id!==documentRef?.connection_id||selectedNativeDocument?.document_unique_id!==documentRef?.document_unique_id;
 if(!changed)return;
 releaseModelSelection();selectedNativeDocument=documentRef;
 if(documentRef){nativeConnection={state:'connected',documents:[documentRef]};clientConnection?.resume();void read();}else void readSelectionDescriptor();
 showConnectionBinding();showProgress();analysisControls();
},onCapture:async result=>{
 const ref=result.result?.accepted_model_ref;
 if(result.action==='capture_model'&&result.result?.applies_to_current_model!==false&&ref?.scope?.native_document_unique_id===selectedNativeDocument?.document_unique_id){
  state.component='building';state.group='';state.instance='';state.slot='';
  expectedPublishedCapture=capturedIdentity(ref);projectEditor.renderFacadeQuantity();showConnectionBinding();showProgress();analysisControls();
 }
 await read();await refreshProjectData();
}}):null;
let reusableMaterials=null;
$('materials-nav').hidden=!desktopMaterials;
function materialsBanner(){
 $('desktop-material-actions').hidden=!desktopMaterials||state.page!=='assessment'||reusableMaterials===true;
 $('materials-overview').textContent=reusableMaterials===false?'No reusable material library is available. Import a material ZIP.':'Reading available materials…';
}
const materialLibrary=desktopMaterials?mountMaterialLibrary(document,{getCatalogue:()=>view?.catalogue,onAvailability:value=>{reusableMaterials=value.hasReusableLibrary;materialsBanner();},
 onProjectSelection:async()=>{await refreshProjectData();await read();},desktopRequest:desktopLibraryOnly?value=>desktopLibraryRequest(window,value):null,
 installationId:desktopCapability?.installation_id??null}):null;
let scenarioEditor=null;scenarioEditor=mountProjectScenario(document,{onRefresh:read,onStateChange:analysisControls});
let materialProjectReady=false;
const projectEditor=mountProjectData(document,{onRefresh:read,
 facadeObject:facade=>facadeModelObject(view,facade),
 onShowFacade:facade=>{const row=facadeModelObject(view,facade);if(!row)return;state.component='building';state.group='';state.instance=row.instance_id;state.slot='';showPage('assessment');render();},
 onRecord:record=>{
 materialProjectReady=record!==null;
  resultsReport.setProject(record);decisionProject=record;
 void materialLibrary?.setProject(record,{read:!workspacePaused});
 void scenarioEditor.setProject(record);
 },onStateChange:analysisControls,workspaceReady:modelSelected,
 facadePublicationLag:quantity=>{
  const publication=view?.building_quantity_publication;
  if(expectedPublishedCapture!==null||publication?.reason_codes?.includes('BUILDING_FACADE_CONFIRMED_REFRESH_PUBLICATION_PENDING'))return 'pending';
  if(desktopNative&&selectedNativeDocument&&!historyView&&quantity?.status==='available'){
   if(!view)return 'pending';
   if(view.status==='no_model'){
    const attached=selectedNativeConnection()?.documents?.[0];
    if(attached?.capture_required===false)return 'pending';
    return attached?.capture_required===true&&quantity.ref?.scope?.native_document_unique_id===selectedNativeDocument.document_unique_id?'saved':'stale';
   }
   if(view.current_model&&!publication?.building_quantity_ref){
    if(quantity.ref?.scope?.native_document_unique_id===selectedNativeDocument.document_unique_id
      &&publication?.historical_building_quantity_ref?.input_sha256===quantity.ref.input_sha256)return 'sync';
    return 'stale';
   }
  }
  return publication?.building_quantity_ref&&publication.building_quantity_ref.input_sha256!==quantity?.ref?.input_sha256?'pending':null;
 }});
if(materialLibrary)void materialLibrary.setProject(null);
function refreshProjectData(){
 if(desktopLibraryOnly)return materialLibrary.setProject(null);
 if(workspacePaused||desktopNative&&!modelSelected())return Promise.resolve();
 return projectEditor.refresh();
}
async function readSelectionDescriptor(){
 if(!desktopNative||workspacePaused||modelSelected())return;
 projectEditor.update({message:'Connect and select a Revit document, or choose Use saved snapshot on Assessment when available.'});
 const lifetime=modelLifetime;
 savedSnapshotReadError=null;
 try{
  const response=await fetch('/api/material-pipeline/library',{cache:'no-store',credentials:'same-origin',redirect:'error',signal:lifetime.signal});
  if(!response.ok)throw Error('The saved snapshot selector is unavailable.');
  const descriptor=await response.json();
  if(lifetime.signal.aborted||modelSelected())return;
  const accepted=descriptor.accepted_model;
  const locator=descriptor.saved_snapshot??(accepted?{accepted_model_ref:accepted.accepted_model_ref,model_head_sha256:accepted.model_head_sha256}:null);
  const pin=savedSelectionPin(locator),scope=descriptor.assessment_scope;
  if(pin&&descriptor.status==='available'&&['project_id','assessment_session_id'].every(key=>pin.scope[key]===scope?.[key])){
   savedSnapshotOffer=locator;selectionDescriptor={alreadyPublished:descriptor.saved_snapshot==null};
  }else{savedSnapshotOffer=null;selectionDescriptor=null;}
 }catch(error){if(lifetime.signal.aborted)return;savedSnapshotReadError=error.message;}
 showConnectionBinding();
}
const el=(tag,text,className)=>{const node=document.createElement(tag);if(text!==undefined&&text!==null)node.textContent=text;if(className)node.className=className;return node;};
const option=(value,text)=>{const node=el('option',text);node.value=value;return node;};
const humanReason=code=>({INSTALLATION_SERVICE_NOT_PROJECTED:'Installation service data is unavailable for this Sub-Component. Independent GWP and supported component costs remain separate.',CURRENT_MODEL_NOT_ASSESSED:'This object has not been assessed.',CURRENT_MODEL_MATERIAL_BINDING_NOT_AVAILABLE:'No registered material binding is available for this Sub-Component.',NATIVE_GEOMETRY_NOT_AVAILABLE:'No native geometry was captured for this object.',MATERIAL_REGISTERED_DIMENSION_MISMATCH:'The registered material dimensions do not match the current native element.',CURRENT_MODEL_COMPONENT_NATIVE_VERSION_MISMATCH:'The saved assessment belongs to an older native state.',CURRENT_MODEL_COMPONENT_DOCUMENT_MISMATCH:'The saved assessment belongs to another document.',CURRENT_MODEL_COMPONENT_PREPARATION_SNAPSHOT_MISMATCH:'The saved assessment does not match the accepted object input.',OPTIONAL_NATIVE_LAYER_PRESENCE_UNRESOLVED:'The capture does not establish whether this optional layer is installed.',FORMAL_COMPONENT_REFERENCE_AREA_UNAVAILABLE:'The formal component reference area is not bound. Supported totals remain available.',EXACT_SELECTED_CATALOGUE_FROZEN_SCOPE_REQUIRED_PREDECESSOR_NOT_RELABELLED:'A frozen assessment using the selected Sub-Component catalogue is required. Previous results remain in history.',PRIMARY_OWNER_METRIC_SCOPE_REQUIRED:'The owning result does not cover this metric.',FULL_LCC_OWNER_METRIC_SCOPE_REQUIRED:'A qualified 50-year life-cycle cost result is required. Initial installation alone does not cover LCC.',COMPLETE_BUILDING_ADDITIVE_SCOPE_REQUIRED:'The building contribution scope is incomplete.',QUALIFIED_CASHFLOW_VIEW_UNAVAILABLE:'A qualified cashflow view has not been supplied.'})[code]??code?.replaceAll('_',' ').toLowerCase();
function reasons(parent,codes){const unique=[...new Set(codes??[])];for(const code of unique.slice(0,1))parent.append(el('p',humanReason(code),'reason-text'));}
function labelledValue(parent,label,value){parent.append(el('dt',label),el('dd',value??'Not bound'));}
function referenceCoverage(parent,value){
 const coverage=value?.reference_coverage;if(coverage?.policy!=='qualified_comparable_reference_set_with_explicit_exclusions')return;
 const partial=coverage.coverage_status==='partial',title=partial?'Qualified reference set · Partial coverage':coverage.coverage_status==='unavailable'?'No qualified reference range':'Qualified reference set';
 const counts=Number.isInteger(coverage.reference_candidate_count)?`${coverage.qualified_reference_candidate_count}/${coverage.reference_candidate_count} whole reference candidates · ${coverage.qualified_use_count}/${coverage.use_variant_count} Uses`:Number.isInteger(coverage.qualified_uuid_count)?`${coverage.qualified_uuid_count}/${coverage.uuid_count} UUIDs · ${coverage.qualified_use_count}/${coverage.use_variant_count} Uses`:Number.isInteger(coverage.numeric_slot_count)?`${coverage.numeric_slot_count}/${coverage.required_slot_count} Sub-Component ranges`:null;
 parent.append(el('p',counts?`${title} · ${counts}`:title,'boundary-note'));
 const provisional=coverage.comparison_basis?.classification==='provisional_early_design_comparison'||coverage.slots?.some(slot=>slot.comparison_basis?.classification==='provisional_early_design_comparison');
 if(provisional)parent.append(el('p','Provisional comparison · adopted whole-recipe model; source methods are not proven equivalent.','boundary-note'));
 const precision=coverage.precision_interval_uuid_count>0||coverage.slots?.some(slot=>slot.precision_interval_uuid_count>0);
 if(precision)parent.append(el('p',`Source precision interval · original factor variants within ${coverage.source_precision_policy?.display_relative_limit??'the declared limit'}.`,'boundary-note'));
 if(value.position_status==='outside_reference_set')parent.append(el('p','Actual outside the qualified reference set; no comparative position.','reason-text'));
 if(partial||precision||provisional){const details=el('details');details.append(el('summary','Reference exclusions & source provenance'),el('pre',JSON.stringify(coverage,null,2)));parent.append(details);}
}
function rangeDiagnostics(parent,value){
 referenceCoverage(parent,value);
 if(value?.status==='available')return;
 const gaps=value?.dependent_gaps??[],codes=[...new Set(value?.reason_codes??[])];
 if(!gaps.length&&!codes.length)return;
 const details=el('details');details.append(el('summary','Saved reasons for the unavailable range'));
 if(gaps.length){for(const gap of gaps){const name=view?.catalogue?.material_slots?.find(slot=>slot.slot_id===gap.slot_id)?.display_name??gap.slot_id;for(const code of [...new Set(gap.reason_codes??[])])details.append(el('p',`${name}: ${humanReason(code)}`,'reason-text'));}}
 else for(const code of codes)details.append(el('p',humanReason(code),'reason-text'));
 parent.append(details);
}
function range(parent,metric,referenceAction=null,{compact=false}={}){
 const value=metric?.range,available=value?.status==='available',equal=available&&value.lower_lexeme===value.upper_lexeme;
 if(compact&&!available){
  if(value?.dependent_gaps?.length||value?.reason_codes?.length)rangeDiagnostics(parent,value);
  return;
 }
 const wrap=el('div',null,'range-block'),track=el('div',null,'range-track'+(!available?' unknown':equal?' equal':''));
 if(equal&&/^#[0-9a-f]{6}$/i.test(value.color??''))track.style.setProperty('--range-point-color',value.color);
 const position=equal?null:markerPercent(value);if(position!==null){const mark=el('span',null,'marker');mark.style.left=`${position}%`;track.append(mark);}
 const labels=el('div',null,'range-labels');
 if(equal){
  track.setAttribute('aria-hidden','true');
  labels.append(el('span',`Single comparable value · ${fixedTwoDisplay(value.lower_display)}`));
 }else{
  track.setAttribute('role','img');
  track.setAttribute('aria-label',available?`Comparable candidate range, lower ${fixedTwoDisplay(value.lower_display)}, upper ${fixedTwoDisplay(value.upper_display)}`:'Comparable candidate range unavailable');
  labels.append(el('span',available?`Lower ${fixedTwoDisplay(value.lower_display)}`:'Lower unknown'),el('span',available?`Upper ${fixedTwoDisplay(value.upper_display)}`:'Upper unknown'));
 }
 if(!available&&metric?.status==='available')wrap.append(el('p','Value available; comparable candidate range unavailable.','reason-text'));
 rangeDiagnostics(wrap,value);
 wrap.append(track,labels,el('p',value?.position_status==='outside_reference_set'?'Actual outside qualified reference set; no comparative position.':equal?'Equal limits; no comparative percentage.':available?'Position within the owning comparable candidate range.':'A missing range does not imply equal candidates.','sr-only'));parent.append(wrap);
 if(!compact&&(value?.reference_label||referenceAction)){
  const details=el('details'),summary=el('summary',value?.reference_label??'Reference range at model layer thickness');details.append(summary);
  if(Number.isInteger(value?.environment_uuid_count))details.append(el('p',`${value.environment_uuid_count} source UUIDs; fixed recipes are compared as whole candidates.`));
  for(const item of value?.slot_references??[value??{}]){
   const endpoint=(ref,uuid)=>ref?.reference_kind==='fixed_recipe'?`Whole recipe ${ref.recipe_id} · ${ref.recipe_version}`:ref?.dataset_uuid??uuid??'Unknown';
   if(item.lower_reference||item.upper_reference||item.lower_uuid||item.upper_uuid)details.append(el('p',`${item.slot_id?item.slot_id.replaceAll('_',' ')+' · ':''}Lower: ${endpoint(item.lower_reference,item.lower_uuid)} · Upper: ${endpoint(item.upper_reference,item.upper_uuid)}`));
  }
  if(referenceAction){const update=el('button','Update GWP reference range','secondary');update.type='button';update.dataset.referenceRefresh=referenceAction.body.request_id;update.disabled=fixture||historyView||connectionMode()!=='current'||analysisSending||analysisRecoveryBlocked||Boolean(pendingAnalysis)||retainedAnalysisBlocks(referenceAction);update.addEventListener('click',()=>void submitAnalysis(referenceAction));details.append(update);}
  wrap.append(details);
 }
}
function installationService(slot){const service=slot?.installation_service;return service?.schema_version==='mas-slot-installation-service-view/1.0'&&service.attribution_level==='material_slot'&&service.event_kind==='initial_installation'?service:null;}
function boundedRecipeNote(parent,metric){
 const scope=metric?.bounded_recipe;
 if(scope?.common_method_proven===false&&scope.source_proven_handover===false&&scope.selected_C_modules?.join() === 'C3'){
  parent.append(el('p','Includes an adopted early-design recipe with C3-only terminal coverage. Cross-source method equivalence and terminal handover remain unproven.','boundary-note'));
 }
}
function coverageList(values,kind){
 const labels=kind==='ENV'?[['A1–A3','Product stage'],['B4','Replacement'],['C3','Waste processing'],['C4','Disposal']]:[['initial_installation','Initial installation'],['replacement_installation','Replacement installation'],['maintenance','Maintenance'],['scaffolding','Scaffolding'],['demolition','Removal'],['disposal','Disposal']];
 const list=el('dl',null,'metric-coverage');
 const states={available:'Covered',partial:'Partial',shared:'Shared',joint:'Joint charge',joint_partial:'Joint · partial',included:'Included',not_required:'Not required',not_applicable:'Not applicable',missing:'Missing',unknown:'Unknown'};
 for(const[key,label]of labels){
  if(kind==='ECO'&&key==='disposal')continue;
  const item=el('div'),status=values?.[key==='A1–A3'?'A1-A3':key]??'unknown';
  if(kind==='ECO'&&key==='demolition'){
   const disposal=values?.disposal??'unknown';
   const caption=value=>states[value]??statusLabel(value);
   item.append(el('dt','Removal & Disposal'),el('dd',status!==disposal
    ?`Removal · ${caption(status)} / Disposal · ${caption(disposal)}`
    :status==='unknown'?'Coverage unconfirmed':caption(status)));
  }else item.append(el('dt',kind==='ENV'?key+' · '+label:label),el('dd',states[status]??statusLabel(status)));
  item.dataset.coverage=status;list.append(item);
 }
 return list;
}
function costCoverage(ledger,projected){
 const result={};for(const row of ledger?.categories??[])result[row.category]=row.display_status??row.status;
 Object.assign(result,projected??{});
 if(ledger?.shared_building_work_packages?.length)result.scaffolding='shared';
 const joint=ledger?.combined_demolition_disposal;
 if(joint?.independently_separable===false&&joint?.cashflow_ids?.length)for(const key of ['demolition','disposal'])if(result[key]!=='available'&&result[key]!=='not_required')result[key]=joint.display_status==='available'?'joint':'joint_partial';
 return result;
}
function metricNumber(card,amount,unit){const row=el('div',null,'metric-amount');row.append(el('div',shown(amount),'metric-number'),el('span',unitLabel(unit??amount?.unit),'metric-unit'));card.append(row);}
function buildingEnvCard(){
 const {primary,complete,intensitySum:sum,metric}=buildingGwpPresentation(view);
 const card=el('article',null,'metric-card'),heading=el('div',null,'metric-label');heading.append(el('h2','GWP · 50 years'),el('span','ENV','metric-tag'));card.append(heading);
 card.title='Absolute GWP over the accepted assessment scope: A1–A3, B4 and selected C modules.';
 if(primary)metricNumber(card,primary);
 card.append(el('p',savedMetricStatus(metric,view?.building?.execution_summary?.domains?.ENV),'metric-status'),coverageList(metric?.module_coverage,'ENV'));
 if(metric?.bounded_recipe)card.title+=' Early-design estimate; see Report for applicability.';
 if(!sum)return card;
 const details=el('details'),summary=el('summary','Sum of element GWP intensities');details.append(summary);
 details.append(el('p',`${shown(sum)} ${unitLabel(sum.unit??'kgCO2eq/m2 BE')}`));
 const counts=Number.isInteger(sum?.included_instance_count)&&Number.isInteger(sum?.accepted_instance_count)?`${sum.included_instance_count} of ${sum.accepted_instance_count} accepted elements`:null;
 if(counts)details.append(el('p',counts));
 const evidence=el('details'),pre=el('pre'),selectedView=view,row=view.building;evidence.append(el('summary','Coverage and reference-area details'),pre);lazyAggregateEvidence(evidence,pre,selectedView,row,value=>value.env_intensity_sum);details.append(evidence);
 card.append(details);return card;
}
function installationCard(slot){
 const service=installationService(slot),card=el('article',null,'metric-card'),heading=el('div',null,'metric-label');heading.append(el('h2','Installation service'),el('span','ECO','metric-tag'));card.append(heading);
 if(service?.initial_amount?.status==='available')card.append(el('div',shown(service.initial_amount),'metric-number'),el('p',unitLabel(service.initial_amount.unit),'metric-unit'));
 card.append(el('p',service?.initial_amount?.status==='available'?'Initial installation covered · lifecycle coverage in Costs':'No saved installation service amount','boundary-note'));
 const values=el('dl');for(const [label,key] of [['Net unit price','net_unit_price'],['Actual billing quantity','billing_quantity'],['Formal area indicator','initial_intensity']]){const amount=service?.[key];if(amount?.status==='available')labelledValue(values,label,shown(amount)+' '+unitLabel(amount.unit));}if(values.children.length)card.append(values);
 if(service?.research_estimate)card.append(el('p','Fixed-recipe cost estimate · selected registered composition; formwork and undeclared services are separate.','boundary-note'));
 const loading=selectedDetailMessage();if(!service&&loading)card.append(el('p',loading,'boundary-note'));else reasons(card,service?.reason_codes??['INSTALLATION_SERVICE_NOT_PROJECTED']);if(service?.source_refs||service?.result_refs){const details=el('details');details.append(el('summary','Installation service details'),el('pre',JSON.stringify({source_refs:service.source_refs,result_refs:service.result_refs},null,2)));card.append(details);}return card;
}
function costBreakdownControls(){const category=$('cost-breakdown-view').value==='category';$('lcc-phases').hidden=category;$('lcc-category-view').hidden=!category;}
function categoryOverview(scope){
 const card=el('section',null,'panel object-overview');
 const ids=new Set(assessmentRoster(view).scientific.map(row=>row.instance_id)),rows=scope.instances.filter(row=>ids.has(row.instance_id));
 card.append(el('h2',`${rows.length} ${COMPONENT_LABELS[state.component].toLowerCase()}`),el('p','Select an object to inspect its assessment.'));
 const list=el('div',null,'object-result-list');
 for(const row of rows){
  const item=el('article',null,'object-result'),button=el('button',row.display_name??'Object');button.type='button';button.dataset.instance=row.instance_id;
  const values=el('dl');
  const env=componentResultMetric(row,'ENV'),cost=lifecycleCostPresentation(view,{instance:row},false);
  if(env.amount)labelledValue(values,env.coverage==='Partial'?'Known GWP · 50 years':'GWP · 50 years',shown(env.amount)+' '+unitLabel(env.unit));
  if(cost.primary)labelledValue(values,cost.complete?'Attributable LCC':'Known attributable LCC',shown(cost.primary)+' '+unitLabel(cost.unit));
  if(!values.children.length)labelledValue(values,'Coverage','No saved amounts');
  item.append(button,values);list.append(item);
 }
 card.append(list);return card;
}
function lccCard(scope,building){
 const cost=lifecycleCostPresentation(view,scope,building),{ledger,metric,primary,intensity}=cost;
 const card=el('article',null,'metric-card'),heading=el('div',null,'metric-label');
 heading.append(el('h2',building?'LCC · 50 years':'Attributable LCC'),el('span','ECO','metric-tag'));
 card.append(heading);
 if(primary||intensity)metricNumber(card,primary??intensity,(primary??intensity).unit);
 card.append(el('p',savedMetricStatus(metric,(building?view?.building:scope.instance??scope.group)?.execution_summary?.domains?.ECO),'metric-status'),coverageList(costCoverage(ledger,(building?view?.building:scope.instance??scope.group)?.cost_coverage),'ECO'));
 if(primary&&intensity){
  const reference=el('div',null,'metric-total');
  reference.append(el('span','Cost per m² BE'),el('strong',`${shown(intensity)} ${unitLabel(intensity.unit)}`));
  card.append(reference);
 }
 return card;
}
function environmentCard(metric,building,referenceAction=null,execution){
 if(building)return buildingEnvCard();
 const card=el('article',null,'metric-card'),heading=el('div',null,'metric-label');
 card.title='50-year GWP: A1–A3 + B4 + selected C modules. Module D remains separate.';
 heading.append(el('h2','GWP · 50 years'),el('span','ENV','metric-tag'));
 const primary=metric?.status==='available'?metric:metric?.total?.status==='available'?metric.total:metric?.known_subtotal?.status==='available'?metric.known_subtotal:metric;
 card.append(heading);metricNumber(card,primary,primary?.unit??'kgCO2eq/m2 BE');card.append(coverageList(metric?.module_coverage,'ENV'));
 card.append(el('p',savedMetricStatus(metric,execution),'metric-status'));
 const evidenceLabel=sourceEvidenceLabel(metric);if(evidenceLabel)card.title+=' '+evidenceLabel;
 if(metric?.total?.status==='available'&&primary!==metric.total){const total=el('div',null,'metric-total');total.append(el('span','Supported total'),el('strong',`${shown(metric.total)} ${unitLabel(metric.total.unit)}`));card.append(total);}
 const codes=metric?.reason_codes?.length?metric.reason_codes:metric?.status==='available'?[]:['CURRENT_SCOPED_OWNER_RESULT_NOT_SUPPLIED'];
 const details=el('details',null,'metric-details');details.append(el('summary','Result details'));
 details.append(el('p','A1–A3 uses the source-declared product-stage factor. Site transport (A4) and construction (A5) are outside this result.','muted'));
 if(metric?.status==='available'||metric?.range?.status==='available')range(details,metric,referenceAction);
 reasons(details,codes);card.append(details);
 if(['FAILED','OUTCOME_UNKNOWN'].includes(execution?.operation_status))reasons(card,execution.reason_codes??codes);
 const d=metric?.module_D;
 if(d?.status==='available'){
  const isReference=d.value_basis==='source_native_factor_not_event_total',flow=d.declared_reference_flow;
  const basis=isReference&&flow?` per ${flow.value} ${({'m2':'m²','m3':'m³'})[flow.unit]??flow.unit}`:'';
  card.append(el('p',`${isReference?'Module D · source reference':'Module D · event total'} ${shown(d)} ${unitLabel(d.unit)}${basis}`,'reason-text'));
 }
 return card;
}
function scopeStatus(scope){
 if(!scope.instance&&!scope.slot&&!scope.group)return statusLabel(view.assessment_status??view.status);
 const cost=scope.slot?installationService(scope.slot)?.initial_amount:scope.metrics.ECO,costStatus=cost?.status!=='available'&&cost?.total?.status!=='available'&&cost?.known_subtotal?.status==='available'?'Known subtotal':statusLabel(cost?.status);
 return `GWP: ${statusLabel(scope.metrics.ENV?.status)} · ${scope.slot?'Installation service':'Attributable LCC'}: ${costStatus}`;
}
function selectedTitle(scope){if(scope.slot)return view.catalogue.material_slots.find(s=>s.slot_id===scope.slot.slot_id)?.display_name??'Sub-Component';if(scope.instance)return scope.instance.display_name??scope.group?.display_name??SINGULAR_LABELS[state.component]??'Object';if(scope.group)return scope.group.display_name??'Component group';return state.component==='building'?(view.building?.display_name??'Building'):COMPONENT_LABELS[state.component];}
const objectOptionState=new WeakMap();
function physicalDisplayRows(instances){
 return instances.filter(row=>!row.geometry?.reason_codes?.includes('NATIVE_SPATIAL_CONTEXT_EXCLUDED_FROM_PHYSICAL_DISPLAY'));
}
function setObjectOptions(select,instances){
 const context='native_context',groups=new Map([...view.catalogue.main_components,context].map(id=>[id,[]]));
 const ids=new Set(instances.map(row=>row.instance_id)),openings=state.group?[]:view.groups.filter(group=>['native_embedded_curtain_opening','native_declared_curtain_assembly'].includes(group.basis)&&group.instance_ids.every(id=>ids.has(id)));
 const members=new Set(openings.flatMap(group=>group.instance_ids));
 instances=[...instances.filter(row=>!members.has(row.instance_id)),...openings.map(group=>({...group,instance_id:group.group_id}))];
 for(const row of physicalDisplayRows(instances).filter(row=>row.component_id)){
  const key=row.display_group??row.component_id??context;
  (groups.get(key)??groups.get(context)).push(row);
 }
 const inventory=[];
 for(const [id,rows] of groups){
  if(!rows.length)continue;
  rows.sort((a,b)=>(id===context?(a.native_category_display_name??'').localeCompare(b.native_category_display_name??'','en'):0)
      ||(a.display_ordinal??0)-(b.display_ordinal??0)||a.instance_id.localeCompare(b.instance_id,'en'));
  inventory.push([COMPONENT_LABELS[id]??'Other native context',rows.map(row=>[row.instance_id,row.display_name??'Physical object'])]);
 }
 const signature=JSON.stringify(inventory),previous=objectOptionState.get(select),changed=previous?.signature!==signature;
 if(changed){
  const nodes=inventory.map(([label,rows])=>{const group=el('optgroup');group.label=label;group.append(...rows.map(([id,name])=>option(id,name)));return group;});
  select.replaceChildren(option('','All objects'),...nodes);
 }
 if((changed||previous?.instance!==state.instance)&&select.value!==state.instance)select.value=state.instance;
 if(changed||previous?.instance!==state.instance)objectOptionState.set(select,{signature,instance:state.instance});
 select.disabled=inventory.length===0;
}
function setScopeControls(scope){
 const groups=view.groups.filter(g=>g.component_id===state.component),groupSelect=$('group-select'),objectSelect=$('object-select');
 groupSelect.replaceChildren(option('','All groups'),...groups.map(g=>option(g.group_id,g.display_name??'Group')));groupSelect.value=state.group;groupSelect.disabled=state.component==='building'||groups.length===0;
 const scientificIds=new Set(assessmentRoster(view).scientific.map(row=>row.instance_id));
 setObjectOptions(objectSelect,scope.instances.filter(row=>scientificIds.has(row.instance_id)));
 $('scope-note').textContent=state.component==='building'?(view.building?.scope_description??analysisScopeLabel(view)+'. Inspection keeps the saved Run/Analyze scope.'):'Inspection keeps the saved Run/Analyze scope. Intensities use this component’s formal reference area.';
}
function renderCatalogue(scope){
 $('slots').replaceChildren();$('slots').classList.remove('four-slots');const previous=document.getElementById('slot-source-evidence');if(previous)previous.hidden=true;
 if(state.component==='building'&&!scope.instance){
  $('slots-title').textContent='Component categories';$('slots-note').textContent='';$('slot-count').textContent=`${view.catalogue.material_slots.length} Sub-Components`;
  for(const id of view.catalogue.main_components){const registered=view.catalogue.material_slots.filter(s=>s.main_component_id===id),count=acceptedSelection(view).assessment_inventory?.category_counts?.[id]??acceptedSelection(view).category_counts?.[id]??view.component_instances.filter(s=>s.component_id===id).length,card=el('button',null,'component-overview');card.type='button';card.dataset.openComponent=id;card.append(el('h3',COMPONENT_LABELS[id]),el('small',`${count} object${count===1?'':'s'}`));card.title=registered.map(s=>s.display_name).join(' / ');$('slots').append(card);}
  return;
 }
 const category=scope.instance?.component_id??state.component,slots=view.catalogue.material_slots.filter(s=>s.main_component_id===category);
 const absent=new Set(scope.instance?.not_applicable_slot_ids??[]);
 $('slots-title').textContent=`${selectedTitle(scope)} · Sub-components`;$('slots-note').textContent=(scope.instance??scope.group)?'':'Select an object to inspect its materials and thicknesses.';$('slot-count').textContent=`${slots.length} Sub-components`;
 $('slots').classList.toggle('four-slots',slots.length===4);
 const labels=slots.map(slot=>sourceEvidenceLabel(displayMetric((scope.instance??scope.group)?.slots?.find(row=>row.slot_id===slot.slot_id)?.metrics?.ENV,'ENV'))),sharedEvidence=labels.length&&labels.every(label=>label&&label===labels[0])?labels[0]:null;
 if(sharedEvidence){const note=previous??el('details',null,'muted');note.id='slot-source-evidence';note.hidden=false;note.replaceChildren(el('summary','Source & applicability'),el('p',sharedEvidence));if(!previous)$('slots').before(note);}
 for(const slot of slots){const actual=(scope.instance??scope.group)?.slots?.find(s=>s.slot_id===slot.slot_id),card=el('button',null,'slot-card');card.type='button';card.dataset.slot=slot.slot_id;card.setAttribute('aria-pressed',String(state.slot===slot.slot_id));
  if(absent.has(slot.slot_id)){
   const unavailable=el('div',null,'slot-card');
   const identity=el('div',null,'slot-identity');
   identity.append(el('h3',slot.display_name),el('p','Not applicable · No layer installed','slot-meta'));
   unavailable.append(identity);$('slots').append(unavailable);continue;
  }
  const materialId=actual?.material_id;
  const identity=el('div',null,'slot-identity');
  identity.append(el('h3',slot.display_name));
  const thicknessText=thicknessLabel(actual);
  identity.append(el('p',[materialId??((scope.instance??scope.group)?'No material bound':null),actual?thicknessText:null].filter(Boolean).join(' · '),'slot-meta'));
  if(actual?.captured_material_record_ref)identity.append(el('p',`Captured version ${actual.captured_material_record_ref.record_version} · not assessed`,'slot-meta'));
  if(actual?.metrics?.ENV?.bounded_recipe)identity.append(el('small','Early-design estimate','muted'));
  card.append(identity);
  for(const domain of ['ENV','ECO']){if(domain==='ECO'){const service=installationService(actual),amount=service?.initial_intensity?.status==='available'?service.initial_intensity:service?.initial_amount,row=el('div',null,'slot-metric');row.append(el('span','Installation service'),el('strong',shown(amount)),el('span',unitLabel(amount?.unit??'EUR'),'range-caption'));card.append(row);continue;}const metric=displayMetric(actual?.metrics?.[domain],domain),row=el('div',null,'slot-metric');row.append(el('span',domain==='ENV'?'GWP · 50 years':'Installation service'),el('strong',shown(metric)));row.append(el('span',unitLabel(metric?.unit??(domain==='ENV'?'kgCO2eq/m2 BE':'EUR/m2 BE')),'range-caption'));range(row,metric,null,{compact:true});const evidenceLabel=sourceEvidenceLabel(metric);if(evidenceLabel&&evidenceLabel!==sharedEvidence)row.title=evidenceLabel;card.append(row);}
  $('slots').append(card);
 }
 if(scope.instance&&!slots.length){$('slots').append(el('p','This native object has no assessment category in the selected catalogue. Its geometry remains visible.','muted'));for(const row of scope.instance.material_bindings??[]){const id=row.physical_binding?.library_identity?.permanent_object_id;if(id)$('slots').append(el('p','Recorded material: '+id));}}
}
function renderSlotCostCoverage(slot){
 const source=slot.lifecycle_eco_coverage,valid=source?.schema_version==='mas-slot-lifecycle-eco-coverage/1.0';
 $('lcc-title').textContent='Sub-component costs';
 $('lcc-scope-boundary').textContent='Installation amount and service coverage at this layer.';
 $('lcc-phases').replaceChildren();$('lcc-coverage').replaceChildren();
 const service=installationService(slot);
 const primary=$('lcc-slot-installation');
 primary.hidden=false;
 primary.replaceChildren(el('h3','Initial installation'));
 appendCostAmount(primary,service?.initial_amount);
 const measures=el('dl',null,'slot-installation-measures');
 for(const [label,amount] of [['Billing quantity',service?.billing_quantity],
   ['Net unit price',service?.net_unit_price],['Cost per m² BE',service?.initial_intensity]]){
  if(amount?.status==='available')labelledValue(measures,label,`${shown(amount)} ${unitLabel(amount.unit)}`);
 }
 if(measures.children.length)primary.append(measures);
 appendCostGaps(primary,service?.reason_codes);
 if(!valid){
  const message=selectedDetailMessage()??'Lifecycle coverage was not supplied for this saved Sub-Component.';
  for(const id of ['lcc-phases','lcc-coverage'])$(id).append(el('p',message,'boundary-note'));
  costBreakdownControls();return;
 }
 const labels={initial_installation:'Initial installation',replacement_installation:'Replacement installation',maintenance:'Maintenance',scaffolding:'Scaffolding',demolition:'Demolition',disposal:'Disposal'};
 const statuses={available:'Attributed to this layer',shared:'Shared building service',included:'Included in a component charge',not_required:'Not required',not_applicable:'Not applicable',unknown:'Coverage gap'};
 const cell=(title,value)=>{
  const row=el('li');row.append(el('strong',title),el('span',value?.status==='available'?'Coverage available':statuses[value?.status]??'Evidence needed','cost-row-status'));
  appendCostGaps(row,value?.reason_codes);
  if(value?.entries?.length){
   const details=el('details');details.append(el('summary','Coverage & ownership'));
   for(const entry of value.entries){
    const item=el('div',null,'boundary-note'),amount=entry.present_value;
    item.append(el('p',[statuses[entry.status]??statusLabel(entry.status),entry.owner_level?`${entry.owner_level} ledger`:null,entry.event_kind?.replaceAll('_',' '),entry.event_year!=null?`Year ${entry.event_year}`:null].filter(Boolean).join(' · ')));
    if(entry.status==='available'&&amount?.status==='available')item.append(el('strong',`${shown(amount)} ${unitLabel(amount.unit??'EUR')}`));
    appendCostGaps(item,entry.reason_codes);
    const evidence=el('details'),pre=el('pre');evidence.append(el('summary','Saved references'),pre);
    evidence.ontoggle=()=>{if(evidence.open&&!pre.textContent)pre.textContent=JSON.stringify(entry,null,2);};item.append(evidence);details.append(item);
   }
   row.append(details);
  }
  return row;
 };
 const categories=el('ul');for(const [key,title] of Object.entries(labels))categories.append(cell(title,source.categories?.find(row=>row.category===key)));
 $('lcc-coverage').append(categories);
 for(const [key,title] of [['Construction','Construction'],['Replacement','Replacement'],['Maintenance','Maintenance'],['End_of_life','End of life']]){
  const section=el('section',null,'phase'),list=el('ul');list.append(cell(title,source.phases?.[key]));section.append(list);$('lcc-phases').append(section);
 }
 costBreakdownControls();
}
const COST_PHASES=[['Construction','Construction'],['Replacement','Replacement'],['Maintenance','Maintenance'],['End_of_life','End of life']];
function slotName(id){return view?.catalogue?.material_slots?.find(slot=>slot.slot_id===id)?.display_name??id.replaceAll('_',' ');}
function costGapText(code,matched=false){
 const [kind,...fields]=code.split(':');
 if(kind==='LCC_CURRENT_SERVICE_CORRESPONDENCE_IDENTITY_UNBOUND'&&fields.length===1)
  return 'The selected package has a rule for '+slotName(fields[0])+'. Its material identity and version are not bound to that rule.';
 if(kind==='LCC_CURRENT_SERVICE_CORRESPONDENCE_CONTENT_MISMATCH'&&fields.length===1)
  return 'The saved material record for '+slotName(fields[0])+' differs from the record covered by this rule.';
 if(kind==='LCC_QUALIFIED_SERVICE_MISSING'&&fields.length===3)
  return (fields[0]==='terminal'?'End of life':'Replacement')+' · '+slotName(fields[1])+' needs a qualified '+fields[2]+' service.';
 if(kind==='LCC_UPLOAD_CONDITION_NOT_BOUND'&&fields.length>=2)
  return 'SIRADOS '+fields[0]+' · project evidence needed for '+fields.slice(1).join(':').replaceAll('_',' ')+'.';
 if(kind==='LCC_INCOMPLETE_EVENT_OPERATION_COVERAGE'&&fields.length===2)
  return (fields[0]==='installation'?'Installation':fields[0]==='demolition'?'Demolition':fields[0]==='disposal'?'Disposal':fields[0].replaceAll('_',' '))+' coverage is missing for '+slotName(fields[1])+'.';
 if(kind==='LCC_RULE_ACTUAL_CONDITION_NOT_BOUND'||kind==='LCC_RULE_ORIGINAL_USE_CONDITION_NOT_BOUND')
  return 'A service rule exists. Confirm '+(fields[0]?.replaceAll('_',' ')||'its required site condition')+' for its stated scope.';
 if(kind==='LCC_RULE_EXACT_NATIVE_MEASUREMENT_REQUIRED')
  return 'The service requires a verified '+(fields[0]?.replaceAll('_',' ')||'quantity')+'.';
 if(kind==='LCC_CORRELATED_EXPLICIT_PROJECT_SERVICE_SELECTION_REQUIRED')
  return 'Select the applicable service and site conditions in Project & Data.';
 if(kind==='BUILDING_FACADE_REPLACEMENT_EVENT_COVERAGE_NOT_BOUND')
  return matched?'Replacement is covered by the separately saved building package.':'The building package needs a bound facade replacement schedule.';
 return sharedLedgerReason(code,matched);
}
function appendCostGaps(parent,codes,matched=false){
 const gaps=[...new Set((codes??[]).filter(code=>typeof code==='string').map(code=>costGapText(code,matched)))];
 if(!gaps.length)return;
 const details=el('details',null,'cost-gap-details'),list=el('ul');
 details.append(el('summary',gaps.length===1?'View reason':gaps.length+' coverage gaps'),list);
 for(const gap of gaps)list.append(el('li',gap));
 parent.append(details);
}
function appendCostAmount(parent,row){
 const value=lifecycleAmount(row);
 if(value.amount!==null){
  const amount=el('div',null,'cost-value');
 const formatted=fixedTwoDisplay(value.amount);
  amount.append(el('small',value.unit),el('strong',formatted));parent.append(amount);
 }
 const label=el('span',value.label,'cost-row-status');label.dataset.state=value.state;parent.append(label);
}
function appendServiceCoverage(parent,source){
 const applied=source?.service_event_coverage??[],blocked=source?.service_event_coverage_missing??[];
 if(!applied.length&&!blocked.length)return;
 const details=el('details',null,'cost-gap-details'),list=el('ul');
 details.append(el('summary','Saved removal & disposal service decisions'),list);
 for(const entry of [...applied,...blocked]){
  const names=(entry.covered_slots??entry.object_tokens??[]).map(slotName).join(', ');
  const phase=entry.event_kind==='terminal'?'End of life':entry.event_kind==='replacement'?'Replacement':'Event';
  const item=el('li');item.append(el('strong',phase+' · '+names),
   el('p',entry.service_id?'Applied · '+entry.service_id+(entry.joint_charge_once?' · charged once':''):
    'Service conditions or measurements unresolved'));
  appendCostGaps(item,entry.reason_codes);
  list.append(item);
 }
 parent.append(details);
}
function renderLifecycleCosts(scope){
 const building=state.component==='building'&&!scope.instance&&!scope.group&&!scope.slot;
 const {ledger:source}=lifecycleCostPresentation(view,scope,building);
 const shared=view.building?.shared_work_package_display;
 const sharedHost=$('project-shared-cost-content');
 $('lifecycle-cost-panel').hidden=false;$('project-shared-costs').hidden=true;
 sharedHost.replaceChildren();
 $('lcc-slot-installation').hidden=!scope.slot;
 if(scope.slot){renderSlotCostCoverage(scope.slot);return;}
 $('lcc-title').textContent=building?(acceptedSelection(view).kind==='entire_building'?'Whole-building costs':'Selected scope costs'):'Component costs · '+selectedTitle(scope);
 $('lcc-scope-boundary').textContent=building?'50-year present value · saved phase and service views':'50-year present value · costs attributed to this scope';
 const loading=selectedDetailMessage();
 if(scope.instance?.detail_ref&&loading){
  $('lcc-phases').replaceChildren(el('p',loading,'boundary-note'));$('lcc-coverage').replaceChildren(el('p',loading,'boundary-note'));return;
 }
 $('lcc-phases').replaceChildren();
 const coverage=$('lcc-coverage'),categories=source?.categories??[];
 coverage.replaceChildren();
 const labels={initial_installation:'Initial installation',replacement_installation:'Replacement installation',maintenance:'Maintenance',scaffolding:'Scaffolding',demolition:'Removal',disposal:'Disposal'};
 const list=el('ul');
 for(const key of ['initial_installation','replacement_installation','maintenance','scaffolding']){
  const category=categories.find(row=>row.category===key),row=el('li');
  row.append(el('strong',labels[key]));appendCostAmount(row,category);
  list.append(row);
 }
 const joint=source?.combined_demolition_disposal;
 const removal=el('li');removal.append(el('strong','Removal & Disposal'));
 const separate=categories.filter(row=>['demolition','disposal'].includes(row.category)&&lifecycleAmount(row).amount!==null);
 if(joint&&lifecycleAmount(joint).amount!==null){
  if(separate.length)removal.append(el('small','Joint charge','cost-part-label'));
  appendCostAmount(removal,joint);
 }
 for(const part of separate){
  removal.append(el('small',labels[part.category],'cost-part-label'));appendCostAmount(removal,part);
 }
 if(!separate.length&&(!joint||lifecycleAmount(joint).amount===null))appendCostAmount(removal,joint);
 list.append(removal);coverage.append(list);
 for(const [key,label] of COST_PHASES){
  const phase=source?.phases?.[key],section=el('div',null,'phase card');
  section.append(el('h3',label));appendCostAmount(section,phase);
  const owned=new Set(phase?.cashflow_ids??[]),seen=new Set();
  for(const item of ['Construction','Replacement'].includes(key)?shared?.items??[]:[]){
   const part=item.phases?.[key],ids=part?.cashflow_ids??[],amount=lifecycleAmount(part);
   const includedByLedger=building&&!owned.size&&source?.cost_attribution?.component_and_project_disjoint===true
    &&source.shared_building_work_packages?.some(row=>sameSharedResult(row.result_ref,item.result_ref));
   if(!item.scaffolding_basis||!ids.length||!(ids.every(id=>owned.has(id))||includedByLedger)||ids.some(id=>seen.has(id))||amount.amount===null)continue;
   ids.forEach(id=>seen.add(id));section.append(el('small','Includes '+fixedTwoDisplay(amount.amount)+' € scaffolding','cost-includes'));
  }
  $('lcc-phases').append(section);
 }
 costBreakdownControls();
}
function sameSharedResult(a,b){return !!a&&!!b&&a.result_id===b.result_id&&a.result_sha256===b.result_sha256&&JSON.stringify(a.scope??null)===JSON.stringify(b.scope??null);}
function currentSharedCoverageResolved(ledger){
 const refs=view?.building?.shared_work_package_display?.resolved_historical_construction_result_refs??[];
 const rows=(ledger?.shared_building_work_packages??[]).filter(item=>item.reason_codes?.includes('BUILDING_FACADE_REPLACEMENT_EVENT_COVERAGE_NOT_BOUND'));
 return rows.length>0&&rows.every(item=>refs.some(ref=>sameSharedResult(ref,item.building_work_package_result_ref)));
}
function sharedLedgerReason(code,matched){return code==='BUILDING_FACADE_REPLACEMENT_EVENT_COVERAGE_NOT_BOUND'&&matched?'Historical component-ledger condition: replacement coverage is resolved in the separately saved current building package. Component allocation remains unavailable.':humanReason(code);}
function renderSharedBuildingCosts(parent,shared,referencesOnly=false){
 if(!shared)return;
 const section=el('section',null,'shared-package-summary');
 section.append(el('p',referencesOnly?'Scaffolding is charged once in the building ledger.':'Saved scaffolding costs are reported as building-level present values.','muted'));
 if(!shared.items?.length){
  const sync=shared.reason_codes?.some(code=>code.endsWith('BUILDING_FACADE_LEVEL_EVIDENCE_CHANGED_SYNC_MODEL_REQUIRED')
   ||code.endsWith('BUILDING_FACADE_LEVEL_MEASUREMENTS_NOT_IN_SNAPSHOT'));
  section.append(el('p',sync?'Scaffolding needs a model snapshot with the confirmed facade measurements. Preview the model scope and save the snapshot.':'No saved building package.','cost-row-status'));
  appendCostGaps(section,shared.reason_codes);
 }
 for(const item of shared.items??[]){
  const row=el('div',null,'shared-package-entry'),basis=item.scaffolding_basis;
  row.append(el('h4',item.label));
  if(!referencesOnly){
   appendCostAmount(row,{...item.present_value,known_subtotal:item.known_subtotal});
  }
  if(basis){
   const weeks=basis.rental_weeks??{};
   const parts=[basis.kit_id,basis.facade_area?.status==='available'?shown(basis.facade_area)+' m² façade':null,
    weeks.initial_installation?.length?'Construction '+weeks.initial_installation.join(' / ')+' weeks':null,
    weeks.replacement?.length?'Replacement '+weeks.replacement.join(' / ')+' weeks':null];
   if(parts.some(Boolean))row.append(el('p',parts.filter(Boolean).join(' · '),'muted'));
  }
  if(!referencesOnly){
   const phases=el('div',null,'shared-package-phases');
   for(const [key,label] of COST_PHASES.filter(([key])=>key!=='Maintenance')){
    const card=el('div',null,'phase card');card.append(el('h5',label));appendCostAmount(card,item.phases?.[key]);phases.append(card);
   }
   row.append(phases);
  }
  appendCostGaps(row,item.reason_codes);
  const evidence=el('details'),pre=el('pre');evidence.append(el('summary','Scaffolding method & evidence'),
   el('p','Each covered event uses the confirmed façade area × (setup rate + weekly rental rate × weeks + dismantling rate). The saved cashflows apply the project rates at the event year.'),
   el('p','Construction and declared replacement events can use the package. End-of-life scaffold rental is outside this scope.'),pre);
  evidence.ontoggle=()=>{if(evidence.open&&!pre.textContent)pre.textContent=JSON.stringify({result_ref:item.result_ref,scope:item.scope,replacement_coverage:item.replacement_coverage,kit_record_version:basis?.kit_record_version},null,2);};
  row.append(evidence);section.append(row);
 }
 parent.append(section);
}
function diagnosticRows(value){return Array.isArray(value)?value:value?.items??value?.diagnostics??[];}
function renderDiagnostics(target,value,empty){
 target.replaceChildren();const rows=diagnosticRows(value);
 const gaps=value?.coverage_gaps??[],unassessed=value?.unassessed_instance_count??0;
 const showGaps=()=>{
  if(!gaps.length&&!unassessed)return;
  const details=el('details',null,'cost-gap-details'),pre=el('pre');
  details.append(el('summary',`Coverage · ${gaps.length} slot gaps · ${unassessed} unassessed elements`));
  reasons(details,[...new Set(gaps.flatMap(row=>row.reason_codes??[]))]);
  if(gaps.length){details.append(pre);details.ontoggle=()=>{if(details.open&&!pre.textContent)pre.textContent=JSON.stringify(gaps,null,2);};}
  target.append(details);
 };
 if(!rows.length){target.append(el('p',value?.message??empty,'empty-note'));showGaps();return;}
 const isQuality=target.id==='quality-content',passed=isQuality?rows.filter(row=>row.status==='pass'):[],active=isQuality?rows.filter(row=>row.status!=='pass'):rows;
 const append=(parent,row)=>{
  const entry=el('article',null,'diagnostic-row'),head=el('div',null,'diagnostic-heading');
  head.append(el('strong',row.display_name??row.name??row.kind??'Diagnostic'),el('span',statusLabel(row.status),'diagnostic-status'));entry.append(head);
  if(row.slot_id)entry.append(el('small',view.catalogue.material_slots.find(slot=>slot.slot_id===row.slot_id)?.display_name??row.slot_id,'muted'));
  if(row.fact){
   const fact=row.fact,value=fact.value;
   if(value!==null&&value!==undefined)entry.append(el('p',`${typeof value==='object'?JSON.stringify(value):String(value)}${fact.unit?' '+unitLabel(fact.unit):''}`,'diagnostic-value'));
   const refs=row.coverage_refs??[],count=new Set(refs.map(ref=>ref.component_instance_id).filter(Boolean)).size;
   if(refs.length)entry.append(el('small',`${refs.length} slot bindings · ${count} elements`,'muted'));
   if(row.conflicting_declarations)entry.append(el('p','Conflicting declarations retained.','reason-text'));
   const details=el('details'),pre=el('pre');details.append(el('summary','Source & applicability'),pre);
   details.ontoggle=()=>{if(details.open&&!pre.textContent)pre.textContent=JSON.stringify({fact,coverage_refs:refs,source_evidence:row.source_evidence},null,2);};
   entry.append(details);
  }
  // The original message is evidence, not a field from which to infer a score or next step.
  if(row.message&&!row.fact){
   // Legacy producer concatenates the exact source value and scope note with this delimiter.
   // Preserve both and all source references; this is presentation, never a numeric parser.
   const delimiter=' — ',isFact=row.scope==='material_source_fact_not_project_or_assembly_performance';
   if(isFact&&row.message.includes(delimiter))entry.append(el('p',row.message.slice(0,row.message.indexOf(delimiter)),'diagnostic-value'));
   else if(!isFact)entry.append(el('p',row.message,'diagnostic-message'));
   const detail=el('details');detail.append(el('summary','Source & applicability'),el('p',row.message));
   if(row.source_evidence?.length){const sources=el('pre');detail.ontoggle=()=>{if(detail.open&&!sources.textContent)sources.textContent=JSON.stringify(row.source_evidence,null,2);};detail.append(sources);}
   entry.append(detail);
  }
  parent.append(entry);
 };
 for(const row of active)append(target,row);
 showGaps();
 if(passed.length){const group=el('details',null,'passed-checks');group.append(el('summary',`${passed.length} passed checks`));for(const row of passed)append(group,row);target.append(group);}
 if(rows.some(row=>row.scope==='material_source_fact_not_project_or_assembly_performance'))target.append(el('p','Source facts only; project and assembly performance are not assessed.','boundary-note'));
}
function renderScopeSummaries(selected,loading){
 const host=$('scope-summaries');host.replaceChildren();
 const card=el('article',null,'metric-card soc-coverage-card'),heading=el('div',null,'metric-label');
 heading.append(el('h2','Source data coverage'),el('span','SOC','metric-tag'));card.append(heading);
 const coverage=selected?.result_organization?.soc_coverage;
 if(loading||!coverage||coverage.status==='not_assessed')card.append(el('p',loading??'Source coverage has not been assessed.','boundary-note'));
 else{
  card.append(el('p','Declarations / covered components','soc-count-heading'));
  const list=el('dl',null,'soc-coverage-counts');
  for(const row of coverage.dimensions??[]){const label={thermal:'Thermal',fire:'Fire',acoustic:'Acoustic'}[row.dimension];
   list.append(el('dt',label),el('dd',`${row.source_declaration_count} / ${row.covered_instance_count}`));
  }
  card.append(list);card.title='Source evidence coverage, not a whole-assembly performance assessment.';
 }
 const sources=el('button','Inspect source values');sources.type='button';sources.dataset.detailTab='soc';card.append(sources);host.append(card);
 const button=el('button','Open analysis & evidence in Report','scope-summary');button.type='button';
 if(state.instance)button.dataset.openReport=state.instance;else button.dataset.page='report';host.append(button);
}
function selectDetail(key,focus=false){
 for(const button of document.querySelectorAll('[role="tab"][data-detail-tab]')){const selected=button.dataset.detailTab===key;button.setAttribute('aria-selected',String(selected));button.tabIndex=selected?0:-1;$('detail-'+button.dataset.detailTab).hidden=!selected;if(selected&&focus)button.focus();}
}
function syncPathButtons(){for(const button of document.querySelectorAll('[data-path]')){button.disabled=$('analysis-path').disabled||Array.from($('analysis-path').options).find(option=>option.value===button.dataset.path)?.disabled;button.setAttribute('aria-pressed',String(button.dataset.path===$('analysis-path').value));}}
function renderDetails(scope){
 const selected=scope.slot??scope.instance??scope.group??view.building,loading=selectedDetailMessage();renderScopeSummaries(selected,loading);
 renderDiagnostics($('soc-content'),selected?.SOC??selected?.soc,loading??'No SOC findings for this scope.');
 const details=el('dl');labelledValue(details,'Selected scope',selectedTitle(scope));labelledValue(details,'Snapshot',view.snapshot_id);labelledValue(details,'Result identity',selected?.result_id??'See owning result references');
 if(scope.instance?.native_category_display_name)labelledValue(details,'Native category',scope.instance.native_category_display_name);
 const evidence={catalogue:view.catalogue.selected_ref,snapshot_id:view.snapshot_id,assessment_session_id:view.assessment_session_id,selection_scope:view.selection_scope,selection_summary:view.selection_summary,assessment_coverage:view.assessment_coverage,selected_identity:scope.instance?.identity_binding,source_display_name:scope.instance?.source_display_name,native_category:scope.instance?.native_category,native_observation:scope.instance?.native_observation,ENV:scope.metrics.ENV,ECO:scope.metrics.ECO,lifecycle_eco:selected?.lifecycle_eco,lifecycle_eco_coverage:selected?.lifecycle_eco_coverage,SOC:selected?.SOC??selected?.soc,explanation:selected?.explanation,constraints_evidence:selected?.constraints_evidence??selected?.quality,native_capture_capabilities:view.native_capture_capabilities,execution:historyHidden(view.model_analysis?.request_id)?undefined:view.execution,history:historyHidden(view.model_analysis?.request_id)?{model_refs:view.history?.model_refs}:view.history,pending_original_analysis:pendingAnalysis};
 const pre=el('pre'),disclosure=$('evidence-content').closest('details');let rendered=false;
 // Capture this rendered scope; a failed later read must not retarget its evidence.
 const selectedView=view;
 disclosure.ontoggle=()=>{if(disclosure.open&&!rendered){pre.textContent=JSON.stringify(evidence,null,2);rendered=true;
  if(selected?.detail_ref?.aggregate_kind)void loadObjectDetail(selectedView,selected).then(packet=>{
   if(pre.isConnected)pre.textContent=JSON.stringify({...evidence,aggregate:packet.aggregate},null,2);
  },error=>{if(pre.isConnected)pre.textContent+='\n'+error.message;});}};
 disclosure.ontoggle();
 $('evidence-content').replaceChildren(details,pre);
 const historicalModels=(view.history?.model_refs??[]).filter(ref=>ref.input_sha256!==view.accepted_model_ref?.input_sha256);
 const sync=view.history?.current_snapshot_sync;
 $('model-history').textContent=sync?.predecessor_retirement==='pending'?'The previous snapshot is awaiting retirement.':
  sync?.predecessor_retirement==='retired'?'The previous snapshot was retired after this sync.':
  sync?'The current snapshot is saved.':`${historicalModels.length} earlier model snapshots retained.`;
 const overview=el('dl',null,'key-values');for(const [label,value] of [[connectionMode()==='current'?'Native model':'Saved model (history)',view.snapshot_display_name??'Saved model'],['Accepted scope',analysisScopeLabel(view)]])labelledValue(overview,label,value);$('project-overview').replaceChildren(...overview.children);
 const project=el('dl');for(const [label,value] of [['Project',view.project_name??'Current project'],['Model',connectionMode()==='current'?'Accepted current model':'Saved model (history)'],['Catalogue',`${view.catalogue.material_slots.length} Sub-Components`],['Environment','50-year GWP; A1–A3, B4 and selected C'],['Economics','50-year LCC; six fee categories, four phase views'],['Reference area','Building Element; formal component reference area']])labelledValue(project,label,value);const adapters=el('div');adapters.append(el('h3','Native adapters'),el('p','Native geometry, material and API quantity observations are separate from scientific qualification. Reader capability does not guarantee every object has usable data.','muted'));for(const id of view.catalogue.main_components){const capability=nativeCapability(view,id),label=status=>status==='implemented'?'Available':status==='not_implemented'?'Unavailable':status==='conditional'?'Conditional':status==='not_applicable'?'Not applicable':'Unknown';adapters.append(el('p',`${COMPONENT_LABELS[id]??'Category'} · geometry reader ${label(capability?.geometry_capture?.status)} · native materials ${label(capability?.native_material_capture?.status)} · API quantities ${label(capability?.native_quantities?.status)} · compound layers ${label(capability?.compound_layers?.status)} · scientific adapter ${label(capability?.scientific_assessment?.status)}`));}$('project-content').replaceChildren(project,adapters);projectEditor.update(view.project_data);
 mountSavedOptimizer();
}
function mountSavedOptimizer(){
 if(state.page!=='optimization')return;
 if(!view||!modelSelected()){if(desktopNative)$('optimization-content').replaceChildren(el('p','Connect a Revit model or open a saved snapshot to view optimization.','empty-note'));return;}
 const scopeKey=JSON.stringify([view.project_id,view.assessment_session_id,view.accepted_model_ref??null]),target=$('optimization-content');
 if(!optimizerHost){optimizerHost=el('div');optimizerScopeKey=scopeKey;optimizerController=mountComponentOptimizer(optimizerHost,{disabled:fixture});}
 else if(scopeKey!==optimizerScopeKey){
  optimizerScopeKey=scopeKey;optimizerHost.inert=true;
  void optimizerController.read().finally(()=>{if(optimizerScopeKey===scopeKey)optimizerHost.inert=false;});
 }
 if(target.firstElementChild!==optimizerHost)target.replaceChildren(optimizerHost);
 optimizerController.setConnection(connectionState);
}
function observeOptimizer(notice){
 if(modelSelected()&&state.page==='optimization'&&!optimizerHost?.inert)void optimizerController?.observe?.(notice)?.catch(error=>{if(modelSelected()&&state.page==='optimization')$('live-status').textContent=error.message;});
}
function renderModelSwatch(rows,scope){
 const row=scope.slot??rows.find(item=>item.instance_id===state.instance)??scope.group,swatch=$('model-selected-color');
 const env=row?.metrics?.ENV,bounds=env?.range,intensity=env?.intensity;
 renderModelGwpLegend(document.querySelector('.component-range-legend'),bounds,intensity,Boolean(row));
 const available=bounds?.status==='available';
 swatch.hidden=!row;if(!row)return;
 const color=colour(env);$('model-selected-swatch').style.backgroundColor=color;
 const parts=[row.display_name??'Selected object'];
 if(intensity?.status==='available')parts.push(fixedTwoDisplay(intensity.display_value)+' '+unitLabel(intensity.unit));
 if(available&&bounds.position_status==='outside_reference_set')parts.push('Outside reference range');
 if(!available)parts.push(intensity?.status==='available'?'Comparable range unavailable':statusLabel(displayState(row,'ENV')));
 $('model-selected-label').textContent=parts.join(' · ');swatch.setAttribute('aria-label',parts.join(' · '));
}
function renderObjectLists(rows,renderView){
 const assessmentIds=new Set(assessmentRoster(renderView).scientific.map(row=>row.instance_id));
 const scientific=rows.filter(row=>assessmentIds.has(row.instance_id)),background=rows.filter(row=>!assessmentIds.has(row.instance_id));
 const render=(root,items,includeResult)=>{
  const previous=root.querySelector('button:focus')?.dataset.instance;
  const scroll=root.scrollTop;
  root.replaceChildren(...items.map(row=>{
   const item=el('div',null,'object-row'),button=el('button',row.display_name??'Object');
   button.type='button';button.dataset.instance=row.instance_id;button.setAttribute('aria-pressed',String(state.instance===row.instance_id));
   item.append(button);
   if(includeResult)item.append(el('span',(row.geometry?.status==='available'?'':statusLabel('geometry_missing')+' · ')+statusLabel(displayState(row,'ENV')),'object-state'));
   return item;
  }));
  if(previous)Array.from(root.querySelectorAll('button')).find(button=>button.dataset.instance===previous)?.focus({preventScroll:true});
  root.scrollTop=scroll;
 };
 if($('objects').parentElement.open)render($('objects'),scientific,true);
 if($('background-objects').parentElement.open)render($('background-objects'),background,false);
 $('object-count').textContent=`(${scientific.length})`;
 renderThicknessCheck(scientific);
 $('background-count').textContent=`(${background.length})`;
 $('background-objects').parentElement.hidden=!background.length;
}
// Registered material thickness vs Revit layer width (owner rule 2026-11-23): list every mismatch by
// component, sub-component and permanent ID so the model or the material choice can be corrected.
function renderThicknessCheck(rows){
 const host=$('thickness-check');if(!host)return;
 const mm=w=>w?.unit==='m'?(Number(w.lexeme)*1000).toFixed(1).replace(/\.0$/,''):null;
 const spec=s=>s?(s.minimum_value_mm!=null?(s.maximum_value_mm!=null?`${s.minimum_value_mm}–${s.maximum_value_mm}`:`≥ ${s.minimum_value_mm}`):s.value!=null?`${s.value}`:null):null;
 const items=[];for(const row of rows)for(const slot of row.slots??[]){const check=slot.thickness_check;if(check?.status!=='mismatch')continue;
  items.push(`${row.display_name} → ${slot.display_name} → ${slot.material_id??'?'}: material ${spec(check.registered_source_thickness)??'?'} mm, Revit ${mm(check.actual_native_width)??'?'} mm`);}
 host.hidden=!items.length;if(!items.length)return;
 const list=document.createElement('ul');for(const text of items){const li=document.createElement('li');li.textContent=text;list.append(li);}
 const summary=document.createElement('summary');summary.textContent=`Thickness mismatch: ${items.length} layer${items.length===1?'':'s'} — check the Revit layer or change the permanent ID`;
 host.replaceChildren(summary,list);
}

function modelRows(scope){
 const rows=physicalDisplayRows(scope.instances);
 if(!scope.slot)return rows;
 return rows.map(row=>{
  const showSlot=row.instance_id===scope.instance?.instance_id||scope.group?.instance_ids.includes(row.instance_id);
  return showSlot?{...row,metrics:scope.slot.metrics,display_state:scope.slot.display_state}:row;
 });
}
async function renderModel(scope){
 if(document.documentElement.dataset.v30)return; // v30 draws the model itself
 const renderView=view;
 const rows=modelRows(scope),modelKey=modelIdentity(renderView),changing=geometryModel!==modelKey;
 renderModelSwatch(rows,scope);
 const paintKey=JSON.stringify([modelKey,state.component,state.group,state.instance,state.slot,rows.map(row=>[
  row.instance_id,row.geometry?.status,row.geometry?.sha256??row.geometry?.geometry_sha256,
  row.identity_binding,row.display_name,colour(row.metrics?.ENV),displayState(row,'ENV')])]);
 if(renderedModelKey===paintKey||modelRenderingKey===paintKey)return;
 const revision=++modelRevision;
 renderedModelKey=null;modelRenderingKey=paintKey;
 const isCurrent=()=>revision===modelRevision&&modelIdentity(view)===modelKey&&state.page==='assessment';
 renderObjectLists(rows,renderView);
 const bound=rows.filter(row=>row.geometry?.snapshot_id===renderView.snapshot_id).length;
 if(changing){geometryModel=modelKey;geometryCache.clear();model?.update(renderView,[],null);}
 if(!bound){
  if(!changing)model?.update(renderView,[],null);
  $('model-opacity').disabled=true;document.querySelectorAll('[data-model]').forEach(button=>button.disabled=true);
  $('geometry-status').textContent='No geometry is bound to this snapshot. Use the object list and numeric results.';
  renderedModelKey=paintKey;modelRenderingKey=null;return;
 }
 if(changing||!model){
  const loading=el('div',null,'model-empty');loading.append(el('h3','Loading saved geometry'),el('p',`Reading ${bound} saved object geometr${bound===1?'y':'ies'} for this snapshot. The object list and saved results are available now.`));
  $('model-scene').replaceChildren(loading);$('geometry-status').textContent=`Loading ${bound} snapshot-bound objects…`;
  $('model-opacity').disabled=true;document.querySelectorAll('[data-model]').forEach(button=>button.disabled=true);
 }
 if(!modelPromise){
  const loading=import('./model-renderer.mjs').then(({createModelRenderer})=>{
   if(modelPromise!==loading||!view||view.status==='no_model')return null;
   model=createModelRenderer($('model-scene'),{onSelect:id=>{state.component='building';state.group='';state.instance=id;state.slot='';render();},onStatus:(text,visibility)=>{$('geometry-status').textContent=text;if(visibility)$('model-opacity-note').textContent=visibility.isolated?'Selected object isolated. Restore context shows all objects and clears the selection.':visibility.selected?'Selected object: opaque original GWP color. Other visible objects: faded context. Restore context clears the selection.':'Transparent surfaces use the selected global opacity; the legend stays solid.';}});
   model?.setOpacity(Number($('model-opacity').value));return model;
  }).catch(()=>{if(modelPromise===loading)$('geometry-status').textContent='The local model renderer could not be loaded. Use the accessible object list and numeric results.';return null;});
  modelPromise=loading;
 }
 const active=await modelPromise;
 if(!active||!isCurrent()){if(revision===modelRevision)modelRenderingKey=null;return;}
 await geometryCache.resolve(renderView,rows,{isCurrent,selected:state.instance,onProgress:(batch,remaining)=>{
  if(!isCurrent()||remaining===bound&&batch.every(row=>!row.geometry))return;
  const count=active.update(renderView,batch,state.instance,{complete:remaining===0});
  $('model-opacity').disabled=count===0;
  document.querySelectorAll('[data-model]').forEach(button=>button.disabled=count===0||(button.dataset.model==='isolate'&&!state.instance));
  if(remaining)$('geometry-status').textContent=`${count} snapshot-bound objects loaded · ${remaining} geometry reads remaining.`;
  else{
   const gap=batch.find(row=>row.geometry_error);
   if(gap)$('geometry-status').textContent=gap.geometry_error+' Use the accessible object list and independent numeric results.';
   if(!count)$('model-scene').replaceChildren(el('div','No saved geometry could be displayed for this scope. Use the object list and numeric results.','model-empty'));
  }
 }});
 if(isCurrent())renderedModelKey=paintKey;
 if(revision===modelRevision)modelRenderingKey=null;
}
let modelRunDetailsHost=null;
const modelFetch=(url,options)=>fetch(url,{...options,signal:modelLifetime.signal});
const selectedDetails=createAssessmentDetailSelection(modelFetch,()=>render());
function selectedDetailMessage(){
 const detail=selectedDetails.current;
 return detail?.error??(detail&&!detail.value?'Reading the selected object’s saved details…':null);
}
function loadObjectDetail(selectedView,row){
 if(selectedDetails.current?.sha===row.detail_ref.sha256)return selectedDetails.current.promise;
 return readAssessmentDetail(modelFetch,selectedView,row);
}
function lazyAggregateEvidence(disclosure,pre,selectedView,row,select){
 let requested=false;
 disclosure.ontoggle=()=>{if(!disclosure.open||requested)return;requested=true;
  if(!row?.detail_ref?.aggregate_kind){pre.textContent=JSON.stringify(select(row),null,2);return;}
  pre.textContent='Reading saved evidence…';
  void loadObjectDetail(selectedView,row).then(packet=>{if(pre.isConnected)pre.textContent=JSON.stringify(select(packet.aggregate),null,2);},
   error=>{if(pre.isConnected)pre.textContent=error.message;});
 };
}
function readSelectedDetail(scope){
 const detail=selectedDetails.select(view,state.page==='assessment'?(scope.instance??scope.group):null);
 if(!detail?.value)return scope;
 if(detail.value.aggregate_kind==='group')return currentScope({...view,groups:view.groups.map(row=>row.group_id===detail.value.aggregate_id?detail.value.aggregate:row)},state);
 return currentScope(view,state,detail.value.component);
}
function renderCurrentRunDetails(){
 if(!modelRunDetailsHost){modelRunDetailsHost=el('section');modelRunDetailsHost.id='current-model-run-details';$('evidence-content').closest('details').before(modelRunDetailsHost);}
 modelRunDetailsHost.hidden=state.page!=='assessment'||historyHidden(view?.model_analysis?.request_id);
 if(modelRunDetailsHost.hidden){modelRunDetailsHost.replaceChildren();return;}
 renderModelRunDetails(document,modelRunDetailsHost,view,{preferredInstanceId:state.instance||null,loadDetail:loadObjectDetail});
}
function render(){
 if(!view){if(state.page==='report')resultsReport.show(null);showConnectionBinding();return;}
 if(!showConnectionBinding()){analysisControls();return;}
 if(view.status==='no_model'){renderEmptyProject();return;}
 if(state.page==='assessment')componentResults.update(view,state.instance,progressNotice?.analysis);
 const decisionScope=readSelectedDetail(currentScope(view,state));decisionActions.setContext({detail:decisionScope.instance??null,project:decisionProject,view,fixture});
 if(state.page==='report'){
  $('page-title').textContent='Report';
  $('project-name').textContent=view.project_name??'Project report';
  $('snapshot-caption').textContent=historyView?'Saved snapshot · Result organization and presentation':'Result organization and presentation';
  $('live-status').textContent='';
  resultsReport.show(view);analysisControls();showNativeModelChange();return;
 }
 const scope=readSelectedDetail(currentScope(view,state));
 if(scope.instance)state.instance=scope.instance.instance_id;
 else if(state.instance){state.instance='';state.slot='';}
 $('page-title').textContent=state.page==='project'?'Project & Data':state.page==='materials'?'Materials':state.page==='optimization'?'Component alternatives':state.component==='building'?acceptedSelection(view).label+' assessment':`${COMPONENT_LABELS[state.component]} assessment`;
 $('project-name').textContent=view.project_name??'Project assessment';
 $('snapshot-caption').textContent=analysisScopeLabel(view)+(acceptedSelection(view).legacy_scope?' · historical selection':'');
 $('live-status').textContent=selectedDetailMessage()??'';
 const overview=state.component!=='building'&&!scope.instance&&!scope.group;
 const background=Boolean(scope.instance&&assessmentRoster(view).background.some(row=>row.instance_id===scope.instance.instance_id));
 if(background){const card=el('article',null,'metric-card');card.append(el('h2',selectedTitle(scope)),el('p','Background geometry · outside the assessment scope','boundary-note'));$('primary-metrics').replaceChildren(card);}
 else if(overview)$('primary-metrics').replaceChildren(categoryOverview(scope));
 else $('primary-metrics').replaceChildren(environmentCard(scope.metrics.ENV,state.component==='building'&&!scope.instance&&!scope.group&&!scope.slot,scope.instance?actionDescriptor(scope.instance,'refresh_gwp_reference'):null,scope.instance?.execution_summary?.domains?.ENV),scope.slot?installationCard(scope.slot):lccCard(scope,state.component==='building'&&!scope.instance&&!scope.group));
 document.querySelectorAll('[data-component]').forEach(b=>b.setAttribute('aria-current',b.dataset.component===state.component?'page':'false'));
 $('model-title').textContent=state.component==='building'?acceptedSelection(view).label+' model':`${COMPONENT_LABELS[state.component]} model`;
 $('model-caption').textContent=scope.slot?'Selected Sub-Component · 50-year GWP':'Select an object to inspect its results';
 $('model-opacity-note').textContent=scope.instance?'Selected object: opaque original GWP color.':'Transparent surfaces use the selected global opacity; the legend stays solid.';
 setScopeControls(scope);renderCatalogue(scope);renderLifecycleCosts(scope);renderDetails(scope);renderCurrentRunDetails();if(state.page==='assessment')void renderModel(scope);
 $('detail-materials').closest('.assessment-details').hidden=background;
 $('slots').closest('section').hidden=overview||background;
 $('lifecycle-cost-panel').hidden=overview||background;
 analysisControls();showNativeModelChange();
 showConnectionBinding();
}
function releaseModelSelection(){
 if(publicationRetry!==null){clearTimeout(publicationRetry);publicationRetry=null;}publicationRetryDelay=1000;
 modelLifetime.abort();modelLifetime=new AbortController();modelReadController?.abort();publicationReads.reset();
 selectedNativeDocument=null;nativeModelChange=null;queuedNativeModelChange=null;observedRunningRequest=null;
 expectedPublishedCapture=null;
 historyView=false;explicitlySelectedSnapshot=null;selectingSavedSnapshot=false;savedSnapshotSelectionPending=false;
 savedSnapshotReadSelection=null;savedSnapshotReadError=null;savedSnapshotOffer=null;selectionDescriptor=null;
 view=null;pendingAnalysis=null;analysisFlight=null;analysisSending=false;analysisRecoveryBlocked=true;
 restoredAnalysisRead=null;pendingObservation=null;earlierAnalysis=null;earlierObservation=null;earlierReadPending=null;
 retainedUnknownAnalyses=[];analysisControlFlight=null;originalReadRevision=null;recoverScope=null;observedPublication=null;
 savedProgressSource=null;savedProgressValue=null;
 if(desktopNative){nativeConnection=null;progressNotice=null;clientConnection?.pause();connectionState='connecting';}
 state.component='building';state.group='';state.instance='';state.slot='';state.analysisPath='Path_A';
 optimizerController?.dispose?.();optimizerController?.setConnection?.('disconnected');optimizerHost=null;optimizerController=null;optimizerScopeKey=null;
 $('optimization-content').replaceChildren();renderEmptyProject();
 projectEditor.release?.();
}
function renderEmptyProject(){
 selectedDetails.clear();
 objectOptionState.delete($('object-select'));
 ++modelRevision;geometryModel=renderedModelKey=modelRenderingKey=null;geometryCache.clear();model?.dispose();model=null;modelPromise=null;
 $('project-name').textContent=view?.project_name??'Current project';
 $('snapshot-caption').textContent='No model connected';
 $('live-status').textContent='Connect your Revit model through Dynamo. Choose a library in Materials.';
 $('model-title').textContent='No model connected';$('model-caption').textContent='';
 $('model-scene').replaceChildren(el('div','Connect a model to display its geometry.','model-empty'));
 $('primary-metrics').replaceChildren(el('p','No assessment yet.','empty-note'));
 $('slots').replaceChildren(el('p','Material layers appear after model capture.','empty-note'));
 $('slots').closest('section').hidden=false;$('lifecycle-cost-panel').hidden=true;
 $('objects').replaceChildren();$('object-count').textContent='(0)';
 $('background-objects').replaceChildren();$('background-objects').parentElement.hidden=true;
 $('evidence-content').replaceChildren();
 $('scope-summaries').replaceChildren();$('model-opacity-note').textContent='';
 for(const id of ['soc-content'])$(id).replaceChildren(el('p','No assessment yet.','empty-note'));
 if(state.page==='report')resultsReport.show(null);
 document.querySelectorAll('[data-model]').forEach(button=>button.disabled=true);
 $('component-nav').replaceChildren();
 for(const id of ['group-select','object-select']){$(id).replaceChildren();$(id).disabled=true;}
 $('project-overview').replaceChildren();$('project-content').replaceChildren();
 $('model-history').textContent='No accepted model in this project.';
 mountSavedOptimizer();
 if(modelRunDetailsHost)renderModelRunDetails(document,modelRunDetailsHost,null);
 analysisControls();materialsBanner();
}
function read(){return publicationReads.request();}
async function readPublication(){
 if(desktopLibraryOnly||!modelSelected())return;
 $('refresh').disabled=true;
 const controller=new AbortController();modelReadController=controller;
 const selectedMode=[historyView,explicitlySelectedSnapshot,expectedPublishedCapture];
 const mayPublish=()=>!controller.signal.aborted&&modelSelected()
  &&historyView===selectedMode[0]&&explicitlySelectedSnapshot===selectedMode[1]
  &&(expectedPublishedCapture===selectedMode[2]||expectedPublishedCapture===null);
 const previous=view;
 try{const next=await readAssessmentModel((url,options)=>fetch(url,{...options,signal:controller.signal}),endpoint,!fixture,fixture?null:previous);if(!mayPublish())return;
  if(fixture!==Boolean(next.fixture_only))throw Error('The fixture and project response boundaries do not match.');
  const pin=next.accepted_model_ref??savedSelectionPin(next.historical_assessment??next.saved_snapshot);
  if(desktopNative&&(historyView?pin?.input_sha256!==explicitlySelectedSnapshot:next.current_model&&pin.scope.native_document_unique_id!==selectedNativeDocument?.document_unique_id)){
   if(historyView){
    if(view)return;
    historyView=false;explicitlySelectedSnapshot=null;if(!selectedNativeDocument)clientConnection?.pause();savedSnapshotReadError='The selected saved snapshot is no longer current.';
   }else if(view){
    const documentRef=selectedNativeDocument,knownConnection=nativeConnection;
    releaseModelSelection();selectedNativeDocument=documentRef;nativeConnection=knownConnection;clientConnection?.resume();
   }
   showConnectionBinding();analysisControls();return;
  }
  await loadHistoryVisibility(next.project_id,controller.signal);
  if(!mayPublish())return;
  retainModelSelection(previous,next,state);if(!next.saved_snapshot&&!savedSnapshotReadSelection)savedSnapshotSelectionPending=false;
   if(expectedPublishedCapture===modelIdentity(next))expectedPublishedCapture=null;
  view=next;analysisSending=Boolean(analysisFlight&&currentAnalysisContext(view,analysisFlight));analysisRecoveryBlocked=true;
  document.dispatchEvent(new CustomEvent('mas:view',{detail:next}));
  if(desktopNative&&next!==previous)projectEditor.renderFacadeQuantity();
  if(view.status==='no_model'){pendingAnalysis=null;retainedUnknownAnalyses=[];pendingObservation=null;retainedAnalysisNotice=null;earlierAnalysis=null;earlierObservation=null;earlierReadPending=null;analysisRecoveryBlocked=false;recoverScope=null;if(next!==previous){render();if(desktopNative)void refreshProjectData();}showProgress();return;}
  if(!previous||modelIdentity(previous)!==modelIdentity(next)){
   const nav=$('component-nav');
   nav.replaceChildren();
   for(const [id,label] of [['building',acceptedSelection(view).label],...view.catalogue.main_components.map(id=>[id,COMPONENT_LABELS[id]])]){
    const button=el('button',label);button.type='button';button.dataset.component=id;nav.append(button);
   }
  }
  if(next!==previous)render();
  const scopeKey=JSON.stringify([view.project_id,view.assessment_session_id,view.accepted_model_ref?.input_sha256,
      actionDescriptor(view,'analyze')?.body.input_context_sha256,actionDescriptor(view,'analyze_path_b')?.body.input_context_sha256,actionDescriptor(view,'analyze_path_b')?.body.operation_generation_sha256]);
  const contextChanged=recoverScope!==scopeKey;
  if(recoverScope!==scopeKey){pendingAnalysis=null;await restoreAnalysis(mayPublish);if(!mayPublish())return;if(!analysisRecoveryBlocked)recoverScope=scopeKey;}else analysisRecoveryBlocked=false;
  reconcilePublishedAnalysis();
  analysisControls();showProgress();observeOriginalAnalysis();liveAutoAnalysis(previous,next);
  if(next.publication_read?.publication_version)observedPublication=next.publication_read.publication_version;
  publicationRetryDelay=1000;if(publicationRetry!==null){clearTimeout(publicationRetry);publicationRetry=null;}
  if(desktopNative&&contextChanged)void refreshProjectData();
  observeOptimizer(progressNotice?.optimization);
 }catch(error){
  if(!mayPublish())return;
  observedPublication=null;
  if(publicationRetry===null&&!workspacePaused){publicationRetry=setTimeout(()=>{publicationRetry=null;if(modelSelected()&&!workspacePaused)void read();},publicationRetryDelay);publicationRetryDelay=Math.min(publicationRetryDelay*2,10000);}
  if(view){analysisRecoveryBlocked=true;$('live-status').textContent='Connection unavailable. Showing the last saved model and results; current state is unconfirmed. '+error.message;analysisControls();return;}
  view=null;selectedDetails.clear();if(modelRunDetailsHost)renderModelRunDetails(document,modelRunDetailsHost,null);++modelRevision;geometryModel=renderedModelKey=modelRenderingKey=null;geometryCache.clear();model?.dispose();model=null;modelPromise=null;
  $('live-status').textContent=error.message;$('analyze').disabled=true;
  $('primary-metrics').replaceChildren(environmentCard(null,true),lccCard(null,true));
  $('slots').replaceChildren(el('p','Read an accepted current model. Assessment results may still be unavailable.','muted'));
  $('objects').replaceChildren();$('object-count').textContent='(0)';
  $('lcc-phases').replaceChildren(el('p','Current cashflow views are unavailable.','boundary-note'));$('lcc-coverage').replaceChildren();
  for(const id of ['soc-content','project-content','optimization-content'])$(id).replaceChildren(el('p','The current assessment response is unavailable. Refresh before using this scope.','empty-note'));
  if(state.page==='report')resultsReport.show(null);
  if(!$('historical-read-warning')){const warning=el('p','Any references below belong to the previous successful read and are historical.','reason-text');warning.id='historical-read-warning';$('evidence-content').prepend(warning);}
  const empty=el('div','The accepted current model is unavailable. Historical result geometry is not substituted.','model-empty');$('model-scene').replaceChildren(empty);
  document.querySelectorAll('[data-model]').forEach(button=>button.disabled=true);
  $('snapshot-caption').textContent='Current assessment unavailable';
  projectEditor.update({status:'unavailable',message:'The current project-data response is unavailable. Refresh before saving or uploading.'});
 }
 finally{if(modelReadController===controller)modelReadController=null;$('refresh').disabled=false;if(!workspacePaused)showNativeModelChange();}
}
function showPage(page,reportInstance=''){
 if(desktopLibraryOnly&&page!=='project')page='materials';
 const pages=['assessment','optimization','report','project','materials'];
 if(!pages.includes(page)||page==='materials'&&!desktopMaterials)return;
 if(page!=='assessment'&&modelRenderingKey!==null){++modelRevision;modelRenderingKey=null;}
 if(!reportInstance&&state.page==='assessment')reportInstance=state.instance;
 state.page=page;if(page!=='assessment')selectedDetails.clear();for(const id of pages)$(`${id}-page`).hidden=page!==id;
 document.querySelectorAll('[data-page]').forEach(button=>button.setAttribute('aria-current',button.dataset.page===page?'page':'false'));
 $('page-title').textContent=page==='report'?'Report':page==='materials'?'Materials':page==='project'?'Project & Data':page==='optimization'?'Component alternatives':state.component==='building'?acceptedSelection(view).label+' assessment':`${COMPONENT_LABELS[state.component]} assessment`;
 if(desktopLibraryOnly){$('project-name').textContent='Shared library';$('snapshot-caption').textContent='No project selected';}
 $('clear-run-history').hidden=page!=='assessment'||fixture||desktopLibraryOnly;
 $('analyze').hidden=$('analysis-path-control').hidden=page!=='assessment';$('live-status').hidden=page==='materials';$('refresh').textContent='Refresh';
 showNativeModelChange();showProgress();
 if(!document.documentElement.dataset.v30&&location.hash!=='#'+page)window.history?.replaceState(null,'','#'+page);materialsBanner();analysisControls();if(page==='assessment'&&view)render();
 showConnectionBinding();
 if(page==='report'){
  $('live-status').textContent='';
  $('snapshot-caption').textContent=historyView?'Saved snapshot · Result organization and presentation':'Result organization and presentation';
  resultsReport.show(modelSelected()?view:null,reportInstance);
 }else resultsReport.hide();
 if(page==='optimization')mountSavedOptimizer();
 if(page==='materials'){
  if(!materialProjectReady)void refreshProjectData();
 }else if(page==='project'||page!=='report'&&state.analysisPath==='Path_B')void refreshProjectData();
 if(page==='project')void desktopNative?.refresh();
}
$('change-model-scope').addEventListener('click',()=>{
 showPage('project');
 $('native-sync-title').focus();
});
$('open-materials-import').addEventListener('click',()=>{if(!desktopMaterials)return;showPage('materials');if(!$('choose-material-package').disabled)$('material-package').click();});
$('cost-breakdown-view').addEventListener('change',costBreakdownControls);
for(const id of ['objects','background-objects'])$(id).parentElement.addEventListener('toggle',()=>{
 if(view?.status==='available'&&$(id).parentElement.open)renderObjectLists(modelRows(currentScope(view,state)),view);
});
window.addEventListener('hashchange',()=>{if(!document.documentElement.dataset.v30)showPage(location.hash.slice(1));});
document.addEventListener('click',event=>{const button=event.target.closest('button');if(!button)return;
 if(button.dataset.openReport){showPage('report',button.dataset.openReport);return;}
 if(button.dataset.page){showPage(button.dataset.page);return;}
 if(button.dataset.detailTab){selectDetail(button.dataset.detailTab);return;}
 if(button.dataset.path){$('analysis-path').value=button.dataset.path;$('analysis-path').dispatchEvent(new Event('change'));return;}
 if(button.classList.contains('navigation-toggle')){const open=button.getAttribute('aria-expanded')!=='true';button.setAttribute('aria-expanded',String(open));document.querySelector('.app-header').classList.toggle('navigation-open',open);return;}
 if(!view)return;
 if(button.dataset.component||button.dataset.openComponent){state.component=button.dataset.component??button.dataset.openComponent;state.group='';state.instance='';state.slot='';render();return;}
 if(button.dataset.instance){const row=view.component_instances.find(i=>i.instance_id===button.dataset.instance);if(!row)return;state.instance=row.instance_id;state.slot='';render();return;}
 if(button.dataset.slot){state.slot=state.slot===button.dataset.slot?'':button.dataset.slot;render();return;}
 if(button.dataset.model){model?.command(button.dataset.model);if(button.dataset.model==='restore'){state.instance='';state.slot='';render();}}
});
document.querySelector('.detail-tabs').addEventListener('keydown',event=>{
 const tabs=Array.from(document.querySelectorAll('[role="tab"][data-detail-tab]')),index=tabs.indexOf(event.target);if(index<0)return;
 const next=event.key==='ArrowRight'?(index+1)%tabs.length:event.key==='ArrowLeft'?(index+tabs.length-1)%tabs.length:event.key==='Home'?0:event.key==='End'?tabs.length-1:null;
 if(next!==null){event.preventDefault();selectDetail(tabs[next].dataset.detailTab,true);}
});
$('model-opacity').addEventListener('change',event=>model?.setOpacity(Number(event.target.value)));
$('group-select').addEventListener('change',event=>{state.group=event.target.value;state.instance='';state.slot='';render();});
$('object-select').addEventListener('change',event=>{const group=view.groups.find(row=>row.group_id===event.target.value);if(group){state.component=group.component_id;state.group=group.group_id;state.instance='';}else{state.instance=event.target.value;}state.slot='';render();});
$('refresh').addEventListener('click',async()=>{if(modelSelected())await read();else await readSelectionDescriptor();if(['project','assessment','materials'].includes(state.page))await refreshProjectData();});
$('clear-run-history').addEventListener('click',async event=>{
 const button=event.currentTarget;
 if(button.disabled||fixture||desktopLibraryOnly||state.page!=='assessment')return;
  if(!view?.project_id||!view.assessment_session_id)return;
  if(!window.confirm('Clear completed assessment and optimization results for all projects? Model snapshots, settings and libraries are kept.'))return;
 button.disabled=true;
 try{
   const key='mas:clear-run-history:'+view.project_id+':'+view.assessment_session_id;
   const existing=sessionStorage.getItem(key);
   const requestId=existing??crypto.randomUUID().replaceAll('-','');
   const project={project_id:view.project_id,assessment_session_id:view.assessment_session_id};
   let chosen=null;
   if(existing){chosen=JSON.parse(sessionStorage.getItem(key+':selected')??'null');}
   else{
    const preview=await fetch('/api/project-data/context',{method:'POST',credentials:'same-origin',redirect:'error',
     headers:{'Content-Type':'application/json'},body:JSON.stringify({schema_version:'mas-preview-run-history-clear/1.0',...project})});
    const body=await preview.json();
    if(!preview.ok||body.status!=='preview'||!Array.isArray(body.assessments))throw Error('Could not verify unresolved assessment requests.');
    if(body.assessments.length){
     const index=window.prompt('Optional: enter the number of one unresolved assessment to retire. Leave blank to keep all unresolved requests. Cancel stops clearance.\n'+
      body.assessments.map((row,i)=>(i+1)+'. '+row.request_id).join('\n'),'');
     if(index===null)return;
     if(index.trim()){
      const i=Number(index.trim())-1;
      if(!Number.isInteger(i)||i<0||i>=body.assessments.length)throw Error('Select a listed request.');
      chosen=body.assessments[i];
     }
    }
    sessionStorage.setItem(key+':selected',JSON.stringify(chosen));
   }
   const values=runLocators();
   // Save only hashes so a lost response can be retried without dropping newer commands.
   const identities=await Promise.all(values.map(async row=>({storage:row.storage,key:row.key,
    hash:Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',new TextEncoder().encode(row.value))),b=>b.toString(16).padStart(2,'0')).join('')})));
   if(!existing)sessionStorage.setItem(key+':locators',JSON.stringify(identities));
   sessionStorage.setItem(key,requestId);
  const response=await fetch('/api/project-data/context',{method:'POST',credentials:'same-origin',redirect:'error',
    headers:{'Content-Type':'application/json'},body:JSON.stringify({schema_version:'mas-clear-run-history/2.0',
     ...project,request_id:requestId,scope:'all_projects',retire_assessment:chosen})});
  const result=await response.json();
   if(response.status===202)throw Error('Clear request pending. Check this request again.');
   if(response.status===409&&result.clear_not_started===true&&result.request_id===requestId){
    sessionStorage.removeItem(key+':selected');
    sessionStorage.removeItem(key+':locators');
    sessionStorage.removeItem(key);
   }
   if(!response.ok||result.status!=='cleared'||result.receipt?.request_id!==requestId||
      result.receipt.original_store_persisted!==true||!(/^[a-f0-9]{64}$/).test(result.receipt.command_sha256))throw Error(result.reason??'Run history clearance is unconfirmed.');
   const originals=JSON.parse(sessionStorage.getItem(key+':locators')??'[]');
   const retired=new Set();
   for(const [index,row] of values.entries()){
    const storage=[localStorage,sessionStorage][row.storage];
    if(originals.some(entry=>entry.storage===row.storage&&entry.key===row.key&&entry.hash===identities[index].hash)
       &&storage.getItem(row.key)===row.value){storage.removeItem(row.key);retired.add(row.value);}
   }
   if(pendingAnalysis&&retired.has(JSON.stringify(pendingAnalysis)))pendingAnalysis=null;
   retainedUnknownAnalyses=retainedUnknownAnalyses.filter(run=>!retired.has(JSON.stringify(run)));
   sessionStorage.removeItem(key+':locators');
   sessionStorage.removeItem(key+':selected');
   sessionStorage.removeItem(key);
  historyProject=null;
  if(view?.project_id)await loadHistoryVisibility(view.project_id,modelLifetime.signal);
  if(modelSelected())await read();
  showProgress();
   pendingClearDisplay=result.receipt.command_sha256;
   $('live-status').textContent='Run history cleared in MAS. Model snapshots retained. Waiting for Dynamo to confirm.';
   void desktopNative?.refresh();
 }catch(error){$('live-status').textContent=error.message;}
 finally{button.disabled=false;}
});
$('analysis-path').addEventListener('change',event=>{state.analysisPath=event.target.value;analysisControls();if(state.analysisPath==='Path_B')void refreshProjectData();});
// BIM-MAS Live Link: when a Revit edit has been captured automatically (a new accepted model),
// start the analysis at once. Unchanged components reuse their saved results, so only the
// edited components are recalculated. Turn off with localStorage 'mas.live-link.auto-analysis'='off'.
let liveAnalyzedModel=null;
function liveAutoAnalysis(previous,next){
 let enabled=true;try{enabled=localStorage.getItem('mas.live-link.auto-analysis')!=='off';}catch{}
 if(!enabled||!desktopNative||!previous||analysisSending||pendingAnalysis)return;
 const before=previous.accepted_model_ref?.input_sha256,after=next.accepted_model_ref?.input_sha256;
 if(!after||after===before||liveAnalyzedModel===after)return;
 const action=actionDescriptor(next,'analyze');
 if(!action||!analysisSourceReady(action)||analysisRecoveryBlocked||retainedAnalysisBlocks(action))return;
 liveAnalyzedModel=after;$('live-status').textContent='Revit change captured. Analysing the changed model…';
 void submitAnalysis(action);
}async function submitAnalysis(suppliedAction=null){
 const continuing=Boolean(pendingAnalysis),action=pendingAnalysis??suppliedAction??selectedAnalysis();if(!action||fixture||analysisSending)return;
 if(!continuing&&(!analysisSourceReady(action)||analysisRecoveryBlocked||retainedAnalysisBlocks(action)))return;
 const flight=action;let original=continuing?action:null;analysisFlight=flight;
 const current=()=>analysisFlight===flight&&currentAnalysisContext(view,original??action);
 const clearOriginal=()=>{clearAnalysisLocator(original);if(pendingAnalysis===original)pendingAnalysis=null;};
 analysisSending=true;analysisControls();
 try{
  const owner=await fetch('/api/material-pipeline/library',{cache:'no-store',credentials:'same-origin',redirect:'error'});
  if(!owner.ok)throw Error('The original analysis Owner is unavailable. Analysis has not been sent.');
  const currentOwner=await owner.json();
  if(!continuing){
   original=await bindAnalysisContinuation(action,currentOwner);
   if(!current()||!analysisSourceReady(action))return;
   retainAnalysisLocator(original);pendingAnalysis=original;
  }
  const body=continuing?await analysisOperation(original,'read',currentOwner):original.body;
  if(!current())return;
  $('live-status').textContent=continuing?'Reading the original analysis outcome…':'Analysis requested. Waiting for the original operation response…';
  const serializedBody=JSON.stringify(body);
  const response=await fetch(continuing?'/api/assessment/analyze/operation':action.endpoint,{method:'POST',headers:{'Content-Type':'application/json'},body:serializedBody,credentials:'same-origin',redirect:'error'});
  const result=await response.json();
  if(!current())return;
  if(!response.ok){
   if(continuing&&response.status===404&&result.status==='unknown'&&result.request_id===original.body.request_id
       &&result.reason==='ORIGINAL_OPERATION_NOT_RETAINED_DO_NOT_RESUBMIT'&&result.retry_authorized===false){
    pendingObservation={request_id:result.request_id,status:'unknown'};
    $('live-status').textContent='The original analysis outcome is unconfirmed. Its exact request remains retained; current saved results are available.';return;
   }
   if(await analysisProxyRefusalMatches(result,serializedBody)){
    if(!current())return;
    if(!continuing){sessionStorage.setItem(pendingAnalysisKey+':outcome',JSON.stringify({command:original,result}));clearOriginal();}
    $('live-status').textContent=continuing?'The display refused the original outcome read before forwarding it. The original analysis remains retained.':'Analysis was not sent: the display refused the command before forwarding it (UNIFIED_ASSESSMENT_CLOSED_COMMAND_REQUIRED).';return;
   }
   throw Error(`The original analysis request returned HTTP ${response.status}${result?.detail?': '+result.detail:''}.`);
  }
  const modelOutcome=modelAnalysisOutcomeMatches(result,original);
  const releaseOnly=releaseOnlyModelAnalysisMatches(result,original);
  const preDispatchObservation=result.schema_version==='mas-canonical-model-analysis-operation-observation/1.0';
  const failedBeforeDispatch=preDispatchObservation&&continuing&&response.status===200&&await preDispatchModelFailureMatches(result,original);
  if(!current())return;
  if(modelOutcome&&!releaseOnly&&(result.operation_outcome==='unknown'||result.analysis_status==='OUTCOME_UNKNOWN')){
   pendingObservation={request_id:original.body.request_id,status:'unknown'};await read();
   if(current())$('live-status').textContent='An original role operation has an unconfirmed outcome. Saved partial results remain available; the request is retained and will not be resubmitted.';
   return;
  }
  const terminal=response.status!==202&&(failedBeforeDispatch||(modelOutcome&&['COMPLETED','FAILED'].includes(result.state))||(result.schema_version==='mas-canonical-path-b-result/1.0'&&result.operation_outcome==='settled'&&result.agent_run)||(result.state==='COMPLETED'&&result.sealed_result)||(!preDispatchObservation&&result.state==='FAILED'));
  let cleanup='',releasedOriginal=false;
  if(terminal){
   // The original Store owns full results; the tab retains only recovery identity.
   const resultBytes=new TextEncoder().encode(JSON.stringify(result));
   const resultHash=[...new Uint8Array(await crypto.subtle.digest('SHA-256',resultBytes))].map(value=>value.toString(16).padStart(2,'0')).join('');
   if(!current())return;
   sessionStorage.setItem(pendingAnalysisKey+':outcome',JSON.stringify({command:original,result:{schema_version:result.schema_version,state:result.state,analysis_status:result.analysis_status,operation_outcome:result.operation_outcome},serialized_result_sha256:resultHash,serialized_result_bytes:resultBytes.byteLength}));
   try{releasedOriginal=await releaseOriginalAnalysis(original,currentOwner,current);}catch(error){cleanup=' Retained-response cleanup is unconfirmed: '+error.message;}
  }
  if(!current())return;
  if(releaseOnly){if(releasedOriginal)clearOriginal();await read();if(current())$('live-status').textContent=releasedOriginal?'The original operation is settled. Its saved assessment remains partial; no analysis was restarted.':'Original operation evidence is available, but release is unconfirmed. The saved assessment remains partial.';}
  else if(response.status!==202&&modelOutcome&&result.state==='COMPLETED'){if(releasedOriginal)clearOriginal();await read();if(current())$('live-status').textContent=result.analysis_status==='COMPLETED'?'Saved assessment results have been refreshed.':result.analysis_status==='STOPPED'?'Analysis stopped at a safe boundary. Saved results remain available.':'The original assessment is settled. Independent results and remaining evidence gaps are shown.';}
  else if(response.status!==202&&result.schema_version==='mas-canonical-path-b-result/1.0'&&result.operation_outcome==='settled'&&result.agent_run){if(releasedOriginal)clearOriginal();await read();if(current())$('live-status').textContent=`The original Path B operation reports ${result.state}. Saved results and evidence have been refreshed.`;}
  else if(response.status!==202&&result.state==='COMPLETED'&&result.sealed_result){if(releasedOriginal)clearOriginal();await read();if(current())$('live-status').textContent='The original operation completed. Saved results have been refreshed.';}
  else if(terminal&&result.state==='FAILED'){if(releasedOriginal)clearOriginal();$('live-status').textContent=failedBeforeDispatch?'The original analysis failed before scientific dispatch. Its failure is retained by the Owner.':'The original operation reports Failed. Its evidence and failure remain with the original Owner.';}
  else if(preDispatchObservation&&result.state==='FAILED'){
   pendingObservation={request_id:original.body.request_id,status:'unknown'};
   $('live-status').textContent='The original failure could not be confirmed. Its exact request remains retained.';
  }
  else if(completedPublishedAnalysis(view,original))$('live-status').textContent='The saved assessment is settled. Independent results and remaining evidence gaps are shown.';
  else $('live-status').textContent='Running. Progress and saved results update automatically; you can inspect existing results or close this window.';
  if(terminal&&!releasedOriginal&&current())pendingObservation={request_id:original.body.request_id,status:'unknown'};
  if(cleanup&&current())$('live-status').textContent+=cleanup;
 }catch(error){if(current()){
  if(pendingAnalysis===original&&original)pendingObservation={request_id:original.body.request_id,status:'unknown'};
  $('live-status').textContent=`${error.message} The original request is retained. Observation will reconnect; no analysis is resubmitted.`;
 }}
 finally{if(analysisFlight===flight){analysisFlight=null;analysisSending=false;analysisControls();observeOriginalAnalysis();}}
}
$('analyze').addEventListener('click',()=>void submitAnalysis());
for(const [action,id] of Object.entries(assessmentButtons))$(id).addEventListener('click',()=>void requestAnalysisControl(action));
$('retry-analysis').addEventListener('click',()=>{
 const target=retryAnalysisTarget();if(!target||analysisSending)return;
 pendingAnalysis=target;retainedUnknownAnalyses=retainedUnknownAnalyses.filter(row=>row!==target);
 void submitAnalysis();
});
window.addEventListener('pagehide',event=>{
 if(!desktopNative){if(!event.persisted)model?.dispose();return;}
 workspacePaused=true;progressNotice=null;nativeConnection=null;releaseModelSelection();
});
window.addEventListener('pageshow',event=>{if(desktopNative&&event.persisted){workspacePaused=false;showConnectionBinding();void readSelectionDescriptor();}});
$('fixture-notice').hidden=!fixture;
materialsBanner();costBreakdownControls();if(!document.documentElement.dataset.v30&&(location.hash||desktopLibraryOnly))showPage(location.hash.slice(1)||'materials');
if(desktopLibraryOnly){$('project-data-status').textContent='Open or create a project to bind a model.';
 for(const button of document.querySelectorAll('[data-page="assessment"],[data-page="optimization"],[data-page="report"]'))button.disabled=true;
}
if(!fixture&&!desktopLibraryOnly)clientConnection=connectProjectClient(window,{startPaused:Boolean(desktopNative),onProgress,onHistoryChanged,onConnection:value=>{connectionState=value;if(workspacePaused)return;if(value!=='connected'){nativeConnection=null;render();analysisControls();}if(state.page==='optimization')optimizerController?.setConnection?.(value);showProgress();if(value==='connected'&&progressNotice?.publication&&observedPublication===null)onProgress(progressNotice);},onModelChanged:notice=>{if(!modelSelected())return;if(notice.capture_required){queuedNativeModelChange=notice;}else{if(nativeCaptureCoversChange(notice,queuedNativeModelChange))queuedNativeModelChange=null;if(nativeCaptureCoversChange(notice,nativeModelChange))nativeModelChange=null;}showNativeModelChange();render();analysisControls();}});
if(desktopNative){renderEmptyProject();showConnectionBinding();showProgress();void readSelectionDescriptor();}else if(!desktopLibraryOnly)void read();
if(!fixture&&!desktopNative)void refreshProjectData();
