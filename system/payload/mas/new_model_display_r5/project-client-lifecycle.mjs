const stableModelNotice=value=>JSON.stringify(value,(_key,item)=>item&&typeof item==='object'&&!Array.isArray(item)?Object.fromEntries(Object.keys(item).sort().map(key=>[key,item[key]])):item);
export function selectedDesktopNativeConnection(connection,selection){
 if(!selection||!connection?.documents?.length)return null;
 const live=connection.documents.find(row=>row.connection_id===selection.connection_id&&row.document_unique_id===selection.document_unique_id);
 return live?{...connection,state:'connected',documents:[live]}:null;
}
export function currentNativeModel(connection,view){
 if(!connection||connection.state==='disconnected')return 'disconnected';
 if(connection.state!=='connected'||!Array.isArray(connection.documents)||connection.documents.length!==1)return 'ambiguous';
 const live=connection.documents[0],saved=view?.current_model?.native_document;
 if(!live||typeof live.document_unique_id!=='string'||!live.document_unique_id||typeof live.document_version_guid!=='string'||!live.document_version_guid||typeof live.document_is_modified!=='boolean')return 'capture_required';
 if(!view?.current_model||!saved||live.capture_required||live.document_unique_id!==view.native_document_unique_id
   ||['document_unique_id','document_version_guid','document_is_modified'].some(key=>live[key]!==saved[key]))return 'capture_required';
 return 'current';
}
export function validModelChangeNotice(value,receipt){
 const fields=['schema_version','binding','supervisor_session_id','source_client_id','notification_revision','native_document_unique_id','native_revision','change_kind','accepted_model_ref_at_change','capture_required','automatic_analysis'];
 return value&&typeof value==='object'&&!Array.isArray(value)&&Object.keys(value).length===fields.length&&fields.every(key=>Object.hasOwn(value,key))&&value.schema_version==='mas-native-model-change-notification/1.0'&&receipt&&value.supervisor_session_id===receipt.supervisor_session_id&&stableModelNotice(value.binding)===stableModelNotice(receipt.binding)&&/^[0-9a-f]{32}$/.test(value.source_client_id??'')&&Number.isSafeInteger(value.notification_revision)&&value.notification_revision>0&&typeof value.native_document_unique_id==='string'&&value.native_document_unique_id.length>0&&value.native_document_unique_id.length<=256&&Number.isSafeInteger(value.native_revision)&&value.native_revision>=0&&((['committed','undo','redo','document_switch'].includes(value.change_kind)&&value.capture_required===true)||(value.change_kind==='capture_covered'&&value.capture_required===false))&&value.automatic_analysis===false&&(value.accepted_model_ref_at_change===null||typeof value.accepted_model_ref_at_change==='object'&&!Array.isArray(value.accepted_model_ref_at_change));
}
export function nativeCaptureCoversChange(ack,change){
 return Boolean(change&&ack?.schema_version==='mas-native-model-change-notification/1.0'&&ack.change_kind==='capture_covered'&&ack.capture_required===false&&ack.automatic_analysis===false&&change.capture_required===true&&ack.source_client_id===change.source_client_id&&ack.native_document_unique_id===change.native_document_unique_id&&stableModelNotice(ack.binding)===stableModelNotice(change.binding)&&stableModelNotice(ack.accepted_model_ref_at_change)===stableModelNotice(change.accepted_model_ref_at_change)&&ack.native_revision>=change.native_revision);
}
// A late saved-view read is observed through the existing Owner notification.
export function savedSnapshotReadNotice(notice, selection) {
 if(!selection||!Array.isArray(notice?.operations))return null;
 const readings=notice.operations.filter(value=>value?.operation==='unified_assessment_select_saved_snapshot'
  &&value.starts_calculation===false);
 const row=readings.find(value=>value.read_request_id===selection.readRequestId);
 if(row){return row.response_ready===true&&row.state==='settled'&&['selected','failed'].includes(row.read_status)?row:null;}
 if(Number.isSafeInteger(selection.readSequence)&&readings.some(value=>Number.isSafeInteger(value.expired_through)
  &&value.expired_through>=selection.readSequence))return {read_status:'expired'};
 return null;
}

export function savedSnapshotSelected(value,selection){
 return Boolean(value?.status==='saved_snapshot_selected'&&value.read_starts_calculation===false
  &&value.read_request_id===selection.readRequestId
  &&stableModelNotice(value.saved_snapshot)===stableModelNotice(selection.locator));
}

export function nativeModelChangeMatchesView(notice,view){
 const ref=view?.accepted_model_ref??view?.current_model?.ref,scope=notice?.accepted_model_ref_at_change?.scope;
 return Boolean(view&&ref&&scope&&notice.schema_version==='mas-native-model-change-notification/1.0'&&notice.capture_required===true&&notice.automatic_analysis===false&&notice.binding?.project_id===view.project_id&&notice.binding?.assessment_session_id===view.assessment_session_id&&notice.native_document_unique_id===view.native_document_unique_id&&scope.project_id===view.project_id&&scope.assessment_session_id===view.assessment_session_id&&scope.native_document_unique_id===view.native_document_unique_id&&stableModelNotice(notice.accepted_model_ref_at_change)===stableModelNotice(ref));
}

// One observable project-use connection per page. No business operation starts.
export function validProgressNotice(value,receipt){
 return Boolean(value?.schema_version==='mas-project-progress-notification/1.0'&&receipt&&value.supervisor_session_id===receipt.supervisor_session_id&&stableModelNotice(value.binding)===stableModelNotice(receipt.binding)&&Number.isSafeInteger(value.notification_revision)&&value.notification_revision>=0&&Number.isSafeInteger(value.owner_pid)&&value.owner_pid>0&&/^[0-9a-f]{32}$/.test(value.owner_session_id??'')&&value.starts_calculation===false);
}
export function connectProjectClient(window, {clientId = window.crypto.randomUUID().replaceAll('-', ''), onModelChanged=()=>{}, onProgress=()=>{}, onHistoryChanged=()=>{}, onConnection=()=>{}, startPaused=false} = {}) {
 let closed=false, paused=startPaused, shuttingDown=false, stream=null, receipt=null, timer=null, attempt=0, connecting=null, connectingController=null;let noticeSession=null,noticeRevision=0;
 let progressRevision=-1,progressOwner=null;
 const request=async(path,command,signal)=>{
  const response=await window.fetch('/api/project-clients/'+path,{method:command?'POST':'GET',
   headers:command?{'Content-Type':'application/json'}:{},body:command?JSON.stringify(command):undefined,cache:'no-store',signal});
  const value=await response.json();if(value.reason==='WEB_SHUTDOWN_IN_PROGRESS')close(true);
  if(!response.ok)throw Error('PROJECT_CLIENT_CONNECTION_UNAVAILABLE');return value;
 };
 const tokens=value=>({client_id:value.client_id,connection_id:value.connection_id,supervisor_session_id:value.supervisor_session_id});
 const detach=value=>{if(!value)return;window.fetch('/api/project-clients/detach',{method:'POST',headers:{'Content-Type':'application/json'},
  body:JSON.stringify(tokens(value)),keepalive:true,cache:'no-store'}).catch(()=>{});};
 const schedule=()=>{
  if(closed||paused||timer!==null)return;
  const delay=[1000,2000,5000,10000,30000][Math.min(attempt++,4)];
  timer=window.setTimeout(()=>{timer=null;connect();},delay);
 };
 const connect=()=>{
  if(closed||paused)return Promise.resolve();if(stream)return Promise.resolve();if(connecting)return connecting;
  const controller=new window.AbortController();connectingController=controller;
  connecting=(async()=>{
   if(!receipt){
    const binding=await request('binding',undefined,controller.signal);if(closed||paused)return;
    if(binding.status!=='available'||!binding.binding||!binding.supervisor_session_id)throw Error('PROJECT_CLIENT_BINDING_UNAVAILABLE');
    // An attach may already have committed. Observe its receipt so a page
    // closing during that request can still detach this exact connection.
    const attached=await request('attach',{binding:binding.binding,supervisor_session_id:binding.supervisor_session_id,client_id:clientId,client_kind:'web'},window.AbortSignal.timeout(15000));
    if(attached.status!=='attached'||attached.client_id!==clientId||attached.supervisor_session_id!==binding.supervisor_session_id||
       !/^[0-9a-f]{32}$/.test(attached.connection_id)||stableModelNotice(attached.binding)!==stableModelNotice(binding.binding))throw Error('PROJECT_CLIENT_CONNECTION_IDENTITY_MISMATCH');
    if(closed||paused){if(!shuttingDown)detach(attached);return;}
    receipt=attached;if(noticeSession!==attached.supervisor_session_id){noticeSession=attached.supervisor_session_id;noticeRevision=0;progressRevision=-1;progressOwner=null;}
   }
   const attached=receipt;
   const source=new window.EventSource('/api/project-clients/observe?'+new URLSearchParams({...tokens(attached),after_progress_revision:String(progressRevision),after_model_revision:String(noticeRevision)}));
   stream=source;
   source.onopen=()=>{if(stream===source){attempt=0;onConnection('connected');}};
   const lost=()=>{if(stream!==source)return;source.close();stream=null;onConnection('reconnecting');schedule();};
   source.onerror=lost;source.addEventListener('unavailable',lost);
   source.addEventListener('shutdown',()=>{if(stream===source)close(true);});
   source.addEventListener('refused',()=>{if(stream===source)close();});
   source.addEventListener('display_history',event=>{
    if(stream!==source||closed||paused||typeof event.data!=='string'||event.data.length>4096)return;
    let notice;try{notice=JSON.parse(event.data);}catch{return;}
    if(notice.supervisor_session_id!==attached.supervisor_session_id||
       stableModelNotice(notice.binding)!==stableModelNotice(attached.binding)||
       !/^[a-f0-9]{64}$/.test(notice.revision??'')){close();return;}
    onHistoryChanged(notice);
   });
   source.addEventListener('progress',event=>{
    if(stream!==source||closed||paused||typeof event.data!=='string'||new TextEncoder().encode(event.data).byteLength>16384)return;
    let value;try{value=JSON.parse(event.data);}catch{return;}
    if(!validProgressNotice(value,attached)){close();return;}
    const owner=stableModelNotice([value.owner_pid,value.owner_session_id]);
    if(progressOwner!==null&&progressOwner!==owner){close();return;}
    progressOwner=owner;if(value.notification_revision<=progressRevision)return;
    progressRevision=value.notification_revision;onProgress(value);
   });
   source.addEventListener('model_changed',event=>{
    if(stream!==source||closed||paused||typeof event.data!=='string'||(event.data.length>16384||new TextEncoder().encode(event.data).byteLength>16384))return;
    let value;try{value=JSON.parse(event.data);}catch{return;}
    if(!validModelChangeNotice(value,attached)||value.accepted_model_ref_at_change===null||value.notification_revision<=noticeRevision)return;
    noticeRevision=value.notification_revision;onModelChanged(value);
   });
  })().catch(()=>{if(!closed&&!paused){onConnection('reconnecting');schedule();}}).finally(()=>{connecting=null;if(connectingController===controller)connectingController=null;if(!closed&&!paused&&!stream) schedule();});
  return connecting;
 };
 const pagehide=()=>{
  paused=true;if(timer!==null){window.clearTimeout(timer);timer=null;}
  connectingController?.abort();
  if(stream){stream.close();stream=null;}
  onConnection(shuttingDown?'closed':'disconnected');
  const previous=receipt;receipt=null;if(!shuttingDown)detach(previous);
  noticeSession=null;noticeRevision=0;progressRevision=-1;progressOwner=null;
 };
 const resume=()=>{if(!closed){paused=false;return connect();}};
 const pageshow=event=>{if(event.persisted&&!startPaused)resume();};
 const close=(shutdown=false)=>{if(closed)return;closed=true;shuttingDown=shutdown;pagehide();window.removeEventListener('pagehide',pagehide);window.removeEventListener('pageshow',pageshow);};
 window.addEventListener('pagehide',pagehide);window.addEventListener('pageshow',pageshow);
 connect();
 return {connect,resume,pause:pagehide,get state(){return closed?'closed':paused?'paused':stream?'observing':connecting?'connecting':'disconnected';},
  close(){close();}};
}

// A retained running task can display its exact accepted snapshot without
// claiming that the native document is still connected or permitting new work.
export function runningAcceptedSnapshot(notice,view,observedRequestId=null,{requireObserved=false}={}){
 const run=notice?.analysis,ref=view?.accepted_model_ref??view?.current_model?.ref;
 const native=notice?.native_connection;
 if(native?.state==='connected'&&native.documents?.some(row=>row.document_unique_id!==ref?.scope?.native_document_unique_id))return false;
 return Boolean((['Running','Paused'].includes(run?.status)&&(!requireObserved||run.request_id===observedRequestId)||run?.request_id===observedRequestId&&['Completed','Completed with gaps','Failed','Waiting for input','Ended','Stopped','Outcome unknown'].includes(run?.status))&&ref&&run.request_id&&
  notice.binding?.project_id===view?.project_id&&notice.binding?.assessment_session_id===view?.assessment_session_id&&
  run.scope?.project_id===view.project_id&&run.scope?.assessment_session_id===view.assessment_session_id&&
  stableModelNotice(run.accepted_model_ref)===stableModelNotice(ref));
}
