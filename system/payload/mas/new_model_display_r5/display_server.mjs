import {validScaffoldEvents} from './scaffold-events.mjs';
// Versioned English project and model presentation around the retained r4 lifetime.
import {resolve,dirname,parse} from 'node:path';
import {fileURLToPath} from 'node:url';
import {lstat,open} from 'node:fs/promises';
import {createHash} from 'node:crypto';
import {execFile} from 'node:child_process';
import {request,createServer,Agent} from 'node:http';
import {installNormalDisplayStop} from '../../standalone_web_close_r2/normal_display_close.mjs';
import {validLifecycleEventScope} from './project-data.mjs';
import {savedSelectionPin} from './assessment-view.mjs';

const SELF=fileURLToPath(import.meta.url),PREFIX='.bounded/mas_product_integrated_closure_r1/product_runtime_r1/';
const ENTRY='mas/new_model_display_r5/display_server.mjs';
const ASSET_MANIFEST='assessment-assets.json';
const signature=s=>[s.dev,s.ino,s.size,s.mtimeNs,s.ctimeNs,s.nlink].join('|');
function fail(req,res,status,detail,evidence={}){if(detail==='WEB_CONTEXT_ASSETS_NORMAL_CLOSE_IN_PROGRESS'){res.shouldKeepAlive=false;evidence={reason:'WEB_SHUTDOWN_IN_PROGRESS',...evidence};}if(res.headersSent){res.destroy();return;}const raw=Buffer.from(JSON.stringify({status:'unavailable',detail,...evidence}));res.writeHead(status,{'Content-Type':'application/json; charset=utf-8','Content-Length':raw.length,'Cache-Control':'no-store','X-Content-Type-Options':'nosniff'});res.end(req.method==='HEAD'?undefined:raw);}

export function assetRoute(rawUrl,assets){
 if(typeof rawUrl!=='string')return null;
 const path=rawUrl.split(/[?#]/)[0],asset=assets.find(row=>row[0]===path);
 if(!asset)return null;
 if(rawUrl!==path)throw Error('WEB_CONTEXT_ASSETS_CLOSED_ROUTE_REQUIRED');
 return asset;
}

export function assessmentReadRoute(rawUrl,apiRoutes){
 if(typeof rawUrl!=='string')return null;
 const path=rawUrl.split(/[?#]/)[0],route=apiRoutes.find(row=>row.path===path)??apiRoutes.find(row=>{
  if(!row.path_prefix||!path.startsWith(row.path_prefix)||!path.endsWith(row.path_suffix))return false;
  const identity=path.slice(row.path_prefix.length,row.path_suffix?-row.path_suffix.length:undefined);
  return row.identity==='sha256'?/^[a-f0-9]{64}$/.test(identity):row.identity==='optimization_run_id'?/^mas-optimization-run%3Asha256%3A[a-f0-9]{64}(?:\/report|\/progress\/(?:0|[1-9][0-9]{0,8})\/(?:0|[1-9][0-9]{0,8}))?$/.test(identity):row.identity==='request_id'&&/^[-A-Za-z0-9_]{1,96}$/.test(identity);
 });
 if(!route)return null;
 if(path==='/api/assessment'&&/^\/api\/assessment\?since=[a-f0-9]{64}(?:&compact=1)?$/.test(rawUrl))
  return {...route,upstream_path:rawUrl};
 if(rawUrl!==path)throw Error('UNIFIED_ASSESSMENT_CLOSED_READ_ROUTE_REQUIRED');
 return route.path_prefix?{...route,upstream_path:path}:route;
}
// Only connection custody and runtime health remain inherited by the current 21-slot entry.
export function inheritedLifecycleMethods(rawUrl){
 if(rawUrl==='/runtime-status.json'||rawUrl==='/mas-runtime-status.json')return ['GET','HEAD'];
 if(rawUrl==='/api/project-clients/binding')return ['GET'];
 if(rawUrl==='/api/project-clients/attach'||rawUrl==='/api/project-clients/detach')return ['POST'];
 if(rawUrl==='/api/project-clients/native-action')return ['GET','POST'];
 if(typeof rawUrl==='string'&&/^\/api\/project-clients\/native-action\?connection_id=[0-9a-f]{32}&command_id=[0-9a-f]{32}$/.test(rawUrl))return ['GET'];
 const observation=typeof rawUrl==='string'&&/^\/api\/project-clients\/observe\?client_id=[0-9a-f]{32}&connection_id=[0-9a-f]{32}&supervisor_session_id=[0-9a-f]{32}(?:&after_progress_revision=(-1|0|[1-9][0-9]{0,15})&after_model_revision=(0|[1-9][0-9]{0,15}))?$/.exec(rawUrl);
 return observation&&(observation[1]===undefined||Number.isSafeInteger(Number(observation[1]))&&Number.isSafeInteger(Number(observation[2])))?['GET']:null;
}

export function webTransportCloseTimeout(env=process.env){
 const raw=env.MAS_WEB_TRANSPORT_CLOSE_TIMEOUT_MS;
 if(raw===undefined)return 15000;
 if(typeof raw!=='string'||!/^[1-9][0-9]*$/.test(raw)||!Number.isSafeInteger(Number(raw))||Number(raw)>2147483647)throw Error('WEB_TRANSPORT_CLOSE_TIMEOUT_REQUIRED');
 return Number(raw);
}
// Called only after the existing exact body guard has accepted the command.
export function semanticReadCommand(route,command){
 if(route.command_schema==='mas-thermal-command/1.0')return true;
 if(route.command_schema==='mas-live-revit-writeback/1.0')return ['candidates','check','verify','records'].includes(String(route.upstream_path).split('/').pop());
 if(route.command_schema==='mas-agent-report-read/1.0')return true;
 if(route.command_schema==='mas-agent-report-operation/1.0')return command.action==='read';
 if(route.command_schema==='mas-material-library-control/1.0')return true;
 if(['mas-select-saved-assessment-snapshot/1.0','mas-read-saved-role-history/1.0','mas-preview-run-history-clear/1.0'].includes(command.schema_version))return true;
 if(['mas-component-optimization-command/1.0','mas-external-wall-example-command/1.1'].includes(route.command_schema))
  return command.schema_version==='mas-original-optimization-control-read/1.0'
   ||route.command_schema==='mas-component-optimization-command/1.0'&&command.schema_version==='mas-component-optimization-start-read/1.0';
 return command.schema_version==='mas-shared-library-command/1.2'&&command.action==='inspect'
  ||['mas-canonical-assessment-operation-read/1.0','mas-shared-library-operation-read/1.0','mas-shared-library-operation-read/1.2','mas-project-assessment-scenario-operation/1.0'].includes(route.command_schema)&&command.action==='read';
}

// Reuse the original API and Owner. This transport creates no Store or lifespan.
function proxyAssessment(req,res,route,body=null){
 return new Promise(resolve=>{
  let settled=false,upstream,response;
  const observation=body===null&&route.observation_stream,readOnly=body===null||route.readOnly===true,streaming=body===req;
  const done=()=>{if(!settled){settled=true;route.transports.delete(transport);res.off('close',browserClosed);route.onTransportDone(transport);resolve();}};
  const closeTransport=(shutdown=false)=>{
   if(settled)return;done();
   if(observation)response?.unpipe(res);
   if(!res.destroyed&&!res.writableEnded){
    res.shouldKeepAlive=false;
    if(shutdown&&observation&&res.headersSent){res.end('event: shutdown\ndata: {"reason":"WEB_SHUTDOWN_IN_PROGRESS"}\n\n');}
    else if(shutdown&&!res.headersSent){res.setHeader('Connection','close');fail(req,res,503,readOnly?'WEB_CONTEXT_ASSETS_NORMAL_CLOSE_IN_PROGRESS':'WEB_COMMAND_RESPONSE_UNKNOWN',{reason:'WEB_SHUTDOWN_IN_PROGRESS',...(readOnly?{}:{upstream_forwarded:Boolean(upstream),transport_outcome:upstream?'response_unconfirmed':'not_forwarded',owner_business_outcome_assigned:false,retry_authorized:false})});}
    else res.end();
   }
   if(streaming)req.unpipe(upstream);response?.destroy();upstream?.destroy();
  };
  const transport={readOnly,identity:route.commandIdentity??{operation:route.upstream_path,request_id:null},responseHeadersReceived:false,responseComplete:false,httpStatus:null,close:()=>closeTransport(true)},browserClosed=()=>closeTransport();
  route.transports.add(transport);
  // A browser owns this observation connection, never the original shared operation.
  if(readOnly)res.once('close',browserClosed);
  if(route.isClosing()||readOnly&&(res.destroyed||res.writableEnded)){closeTransport(route.isClosing());return;}
  // No original command can be submitted from an already-aborted incomplete body.
  // A complete IncomingMessage may be destroyed after ordinary EOF.
  if(streaming&&!req.complete&&(req.aborted||req.destroyed)){if(!res.destroyed&&!res.writableEnded)fail(req,res,422,'UNIFIED_PROJECT_FILE_BODY_INCOMPLETE');done();return;}
  upstream=request({agent:route.agent,hostname:route.upstream.hostname,port:route.upstream.port,path:route.upstream_path,method:body===null?'GET':'POST',headers:{Accept:observation?'text/event-stream':'application/json',...(body===null?{}:{'Content-Type':streaming?req.headers['content-type']:'application/json','Content-Length':streaming?req.headers['content-length']:body.length})}},incoming=>{
   response=incoming;transport.responseHeadersReceived=true;transport.httpStatus=response.statusCode;
   if(readOnly&&(settled||route.isClosing()||res.destroyed||res.writableEnded)){response.destroy();closeTransport(route.isClosing());return;}
   if(observation&&response.statusCode===200){
    if(!response.headers['content-type']?.startsWith('text/event-stream')){response.destroy();fail(req,res,503,'PROJECT_CLIENT_EVENT_STREAM_REQUIRED');done();return;}
    res.writeHead(200,{'Content-Type':'text/event-stream','Cache-Control':'no-store','X-Content-Type-Options':'nosniff'});
    response.on('error',browserClosed);response.on('end',browserClosed);response.pipe(res);return;
   }
   const chunks=[];let size=0,failed=false;
   response.on('data',chunk=>{size+=chunk.length;if(size>(route.response_limit_bytes??16*1024*1024)){failed=true;if(!res.destroyed&&!res.writableEnded)fail(req,res,502,'UNIFIED_ASSESSMENT_RESPONSE_LIMIT');done();upstream.destroy(Error('UNIFIED_ASSESSMENT_RESPONSE_LIMIT'));}else chunks.push(chunk);});
   response.on('error',()=>{if(settled)return;if(!res.destroyed&&!res.writableEnded)fail(req,res,503,'UNIFIED_ASSESSMENT_RESPONSE_INCOMPLETE');done();});
   response.on('end',()=>{if(failed){done();return;}if(!response.headers['content-type']?.startsWith('application/json')){if(!res.destroyed&&!res.writableEnded)fail(req,res,503,'UNIFIED_ASSESSMENT_API_JSON_REQUIRED');done();return;}transport.responseComplete=true;const raw=Buffer.concat(chunks);if(!res.destroyed&&!res.writableEnded){if(route.isClosing())res.shouldKeepAlive=false;res.writeHead(response.statusCode??503,{'Content-Type':'application/json; charset=utf-8','Content-Length':raw.length,'Cache-Control':'no-store','X-Content-Type-Options':'nosniff'});res.end(req.method==='HEAD'?undefined:raw);}done();});
  });
  upstream.on('error',()=>{if(settled)return;if(!res.destroyed&&!res.writableEnded)fail(req,res,503,'UNIFIED_ASSESSMENT_API_UNAVAILABLE');done();});
  if(streaming){let complete=false,size=0;req.on('data',chunk=>{size+=chunk.length;if(size>route.max_body_bytes){if(!res.destroyed&&!res.writableEnded)fail(req,res,413,'UNIFIED_PROJECT_FILE_BODY_LIMIT');upstream.destroy(Error('UNIFIED_PROJECT_FILE_BODY_LIMIT'));}});req.on('end',()=>{complete=true;});req.on('aborted',()=>{if(!complete)upstream.destroy(Error('UNIFIED_PROJECT_FILE_BODY_INCOMPLETE'));});req.on('error',error=>{if(!complete)upstream.destroy(error);});req.pipe(upstream);}else upstream.end(body??undefined);
 });
}
export function contextCommandBody(raw,route){
 const value=JSON.parse(new TextDecoder('utf-8',{fatal:true}).decode(raw)),fields=['schema_version','request_id','expected_revision_id','context'];
 if(['mas-clear-run-history/2.0','mas-preview-run-history-clear/1.0'].includes(value?.schema_version)){
  const preview=value.schema_version==='mas-preview-run-history-clear/1.0',chosen=value.retire_assessment;
  if(route.command_schema!=='mas-project-context-save/9.0'||
    ![value.project_id,value.assessment_session_id].every(id=>typeof id==='string'&&/^[A-Za-z0-9_.:-]{1,200}$/.test(id))||
    Object.keys(value).sort().join(',')!==(preview?'assessment_session_id,project_id,schema_version':'assessment_session_id,project_id,request_id,retire_assessment,schema_version,scope')||
    !preview&&(value.scope!=='all_projects'||typeof value.request_id!=='string'||!/^[a-f0-9]{32}$/.test(value.request_id)||
     chosen!==null&&(!chosen||Object.keys(chosen).sort().join(',')!=='command_sha256,operation_key,request_id'||
     typeof chosen.request_id!=='string'||!chosen.request_id||![chosen.command_sha256,chosen.operation_key].every(v=>typeof v==='string'&&/^[a-f0-9]{64}$/.test(v)))))
   throw Error('EXACT_RUN_HISTORY_CLEAR_COMMAND_REQUIRED');
  return value;
 }
 if(value?.schema_version==='mas-clear-visible-run-history/1.0'){
  if(route.command_schema!=='mas-project-context-save/9.0'||value.scope!=='all_projects'||
    Object.keys(value).sort().join(',')!=='schema_version,scope')throw Error('EXACT_CLEAR_VISIBLE_HISTORY_COMMAND_REQUIRED');
  return value;
 }
 if(value?.schema_version==='mas-read-saved-role-history/1.0'){
  const ref=value.agent_run_ref,model=value.accepted_model_ref,sha=/^[a-f0-9]{64}$/;
  if(route.command_schema!=='mas-project-context-save/9.0'||Object.keys(value).sort().join(',')!=='accepted_model_ref,agent_run_ref,instance_id,schema_version'||
   !model||!savedSelectionPin({accepted_model_ref:model,model_head_sha256:model.input_sha256})||
   typeof value.instance_id!=='string'||!value.instance_id||!ref||
   Object.keys(ref).sort().join(',')!=='command_sha256,revision,run_id,schema_version,state_sha256'||
   ref.schema_version!=='mas-canonical-path-b-workflow-reference/1.0'||!/^mas-agent-run:sha256:[a-f0-9]{64}$/.test(ref.run_id)||
   !sha.test(ref.command_sha256)||!sha.test(ref.state_sha256)||!Number.isSafeInteger(ref.revision)||ref.revision<0)
   throw Error('EXACT_CURRENT_ROLE_DISPLAY_REQUIRED');
  return value;
 }
 if(value?.schema_version==='mas-select-saved-assessment-snapshot/1.0'){
  if(route.command_schema!=='mas-project-context-save/9.0'
    ||!['saved_snapshot,schema_version','read_request_id,saved_snapshot,schema_version'].includes(Object.keys(value).sort().join(','))
    ||Object.hasOwn(value,'read_request_id')&&(typeof value.read_request_id!=='string'||!(/^[a-f0-9]{32}$/).test(value.read_request_id))
    ||!savedSelectionPin(value.saved_snapshot))throw Error('EXACT_SAVED_ASSESSMENT_SELECTION_REQUIRED');
  return value;
 }
 const context=value?.context,sourceOnly=value?.schema_version==='mas-project-context-save/8.0',legacy=value?.schema_version==='mas-project-context-save/3.0',previous=value?.schema_version==='mas-project-context-save/4.0',scaffold=value?.schema_version==='mas-project-context-save/5.0',eventOnly=value?.schema_version==='mas-project-context-save/6.0',recipeOnly=value?.schema_version==='mas-project-context-save/7.0',weeks=['scaffold_installation_weeks','scaffold_replacement_weeks'],keys=legacy?['location_id',...weeks]:previous?weeks:scaffold?[...weeks,'selected_scaffold_kit_ref']:eventOnly?[...weeks,'selected_scaffold_kit_ref','lifecycle_event_scope']:[...weeks,'selected_scaffold_kit_ref','lifecycle_event_scope','reference_recipe_estimate',...(recipeOnly?[]:['source_preparation_choices']),...(value?.schema_version==='mas-project-context-save/9.0'?['scaffold_replacement_events']:[])];
 const ref=context?.selected_scaffold_kit_ref,refKeys=['producer_domain','source_schema_version','permanent_id','record_version','sha256'];
 if(route.command_schema!=='mas-project-context-save/9.0'||!value||Array.isArray(value)||Object.keys(value).length!==fields.length||Object.keys(value).some(key=>!fields.includes(key))||(!legacy&&!previous&&!scaffold&&!eventOnly&&!recipeOnly&&!sourceOnly&&value.schema_version!==route.command_schema)||typeof value.request_id!=='string'||!/^[-a-zA-Z0-9_]{1,96}$/.test(value.request_id)||(value.expected_revision_id!==null&&typeof value.expected_revision_id!=='string')||!context||Array.isArray(context)||Object.keys(context).length!==keys.length||Object.keys(context).some(key=>!keys.includes(key))||(legacy&&(typeof context.location_id!=='string'||!context.location_id))||weeks.some(key=>!Number.isSafeInteger(context[key])||context[key]<0)||(!legacy&&!previous&&ref!==null&&(!ref||Array.isArray(ref)||Object.keys(ref).length!==refKeys.length||refKeys.some(key=>typeof ref[key]!=='string'||!ref[key])||!/^[a-f0-9]{64}$/.test(ref.sha256))))throw Error('UNIFIED_PROJECT_CONTEXT_CLOSED_COMMAND_REQUIRED');
 if(!legacy&&!previous&&!scaffold&&!eventOnly&&typeof context.reference_recipe_estimate!=='boolean')throw Error('EXPLICIT_RECIPE_ESTIMATE_BOOLEAN_REQUIRED');
 if(!legacy&&!previous&&!scaffold&&!eventOnly&&!recipeOnly&&!Array.isArray(context.source_preparation_choices))throw Error('PROJECT_SOURCE_CHOICES_ARRAY_REQUIRED');
 if(value.schema_version==='mas-project-context-save/9.0'&&!validScaffoldEvents(context.scaffold_replacement_events))throw Error('SCAFFOLD_EVENT_SELECTION_INVALID');
 // Legacy commands reach only the Owner's exact saved-operation readback; they cannot append a revision.
 const extent=context.lifecycle_event_scope;
 if(!legacy&&!previous&&!scaffold&&!validLifecycleEventScope(extent))throw Error('UNIFIED_PROJECT_CONTEXT_CLOSED_EVENT_SCOPE_REQUIRED');
 return value;
}

export function analyzeCommandBody(raw,route,{readOperation=false}={}){
 const value=JSON.parse(new TextDecoder('utf-8',{fatal:true}).decode(raw));
 const hasGeneration=!!value&&Object.hasOwn(value,'operation_generation_sha256');
 if(hasGeneration&&(!['Path_A','Path_B'].includes(value.path_id)||Object.hasOwn(value,'reference_method')||typeof value.operation_generation_sha256!=='string'||!/^[a-f0-9]{64}$/.test(value.operation_generation_sha256)))throw Error('EXACT_ASSESSMENT_OPERATION_GENERATION_REQUIRED');
 const generation=hasGeneration?{operation_generation_sha256:value.operation_generation_sha256}:{};
 if(value?.schema_version==='mas-canonical-model-analyze/1.0'){
  const policy=Object.hasOwn(value,'execution_policy')?{execution_policy:value.execution_policy}:{};
  if(policy.execution_policy!==undefined&&policy.execution_policy!=='mas-actual-first-model-analysis/1.0')throw Error('SUPPORTED_MODEL_EXECUTION_POLICY_REQUIRED');
  const canonical=value=>JSON.stringify(value,(_key,item)=>item&&typeof item==='object'&&!Array.isArray(item)?Object.fromEntries(Object.keys(item).sort().map(key=>[key,item[key]])):item);
  const sha=createHash('sha256').update(canonical({accepted_model_ref:value.accepted_model_ref,input_context_sha256:value.input_context_sha256,...generation,...policy})).digest('hex');
  if(route.command_schema!=='mas-canonical-assessment-analyze/1.0'||Object.keys(value).sort().join(',')!==['accepted_model_ref','input_context_sha256','path_id','request_id','schema_version',...Object.keys(generation),...Object.keys(policy)].sort().join(',')||!['Path_A','Path_B'].includes(value.path_id)||value.request_id!=='canonical-model-analyze:'+value.path_id+':'+sha)throw Error('CANONICAL_MODEL_ANALYZE_CLOSED_COMMAND_REQUIRED');
  return value;
 }
 const keys=['schema_version','request_id','scope','preparation_id','input_sha256','path_id',...Object.keys(generation)];
 const reference=value&&Object.hasOwn(value,'reference_method'),method=readOperation&&['gwp-environment-uuid-at-model-layer-thickness/1.0','gwp-environment-uuid-at-model-layer-thickness/1.1','gwp-environment-uuid-at-model-layer-thickness/1.2','gwp-environment-uuid-at-model-layer-thickness/1.3','gwp-environment-uuid-at-model-layer-thickness/1.4'].includes(value?.reference_method)?value.reference_method:'gwp-environment-uuid-at-model-layer-thickness/1.5';
 const bound=reference&&Object.hasOwn(value,'reference_dependency_sha256');if(reference)keys.push('reference_method');if(bound)keys.push('reference_dependency_sha256');
 const request=reference?'canonical-gwp-reference:'+value.path_id+':'+method+':'+value.input_sha256+(bound?':'+value.reference_dependency_sha256:''):'canonical-assessment-analyze:'+value?.path_id+':'+value?.input_sha256+(hasGeneration?':generation:'+value.operation_generation_sha256:'');
 const scope=value?.scope,fields=['schema_version','project_id','assessment_session_id','catalogue_ref','snapshot_id','native_document_unique_id','component_instance_id','component_category'];
 if(!value||Array.isArray(value)||Object.keys(value).length!==keys.length||Object.keys(value).some(key=>!keys.includes(key))||value.schema_version!==route.command_schema||(reference&&(value.reference_method!==method||(!bound&&(!readOperation||!['gwp-environment-uuid-at-model-layer-thickness/1.0','gwp-environment-uuid-at-model-layer-thickness/1.1'].includes(value.reference_method)))||(bound&&(typeof value.reference_dependency_sha256!=='string'||!/^[a-f0-9]{64}$/.test(value.reference_dependency_sha256)))))||!/^[a-f0-9]{64}$/.test(value.input_sha256??'')||!['Path_A','Path_B'].includes(value.path_id)||value.request_id!==request||value.preparation_id!=='canonical-assessment-preparation:'+value.input_sha256||!scope||Array.isArray(scope)||Object.keys(scope).length!==fields.length||Object.keys(scope).some(key=>!fields.includes(key))||scope.schema_version!=='mas-canonical-assessment-scope/1.0'||!scope.catalogue_ref||typeof scope.catalogue_ref!=='object'||Array.isArray(scope.catalogue_ref)||fields.filter(key=>!['schema_version','catalogue_ref'].includes(key)).some(key=>typeof scope[key]!=='string'||!scope[key]))throw Error('CANONICAL_ANALYZE_CLOSED_COMMAND_REQUIRED');
 return value;
}
export function analysisOperationBody(raw){
 const value=JSON.parse(new TextDecoder('utf-8',{fatal:true}).decode(raw));
 const action=value?.action,controlled=['pause','resume','end'].includes(action);
 const standard='action,command,expected_owner_pid,expected_owner_session_id,operation';
 const keys=controlled?['action,command,control_revision,expected_owner_pid,expected_owner_session_id,operation']:[standard,standard+',original_owner_origin'];
 if(!value||Array.isArray(value)||!keys.includes(Object.keys(value).sort().join(','))||!Number.isSafeInteger(value.expected_owner_pid)||value.expected_owner_pid<=0||!/^[a-f0-9]{32}$/.test(value.expected_owner_session_id??'')||value.operation!=='unified_assessment_analyze'||!['read','release','stop','pause','resume','end'].includes(action))throw Error('EXACT_ORIGINAL_ANALYSIS_READ_REQUIRED');
 const origin=value.original_owner_origin;
 if(controlled&&(!Number.isSafeInteger(value.control_revision)||value.control_revision<0))throw Error('EXACT_CURRENT_MODEL_CONTROL_REVISION_REQUIRED');
 if((controlled||action==='stop')&&(Object.hasOwn(value,'original_owner_origin')||value.command?.schema_version!=='mas-canonical-model-analyze/1.0'))throw Error('EXACT_CURRENT_MODEL_STOP_REQUIRED');
 if(Object.hasOwn(value,'original_owner_origin')&&(!origin||Array.isArray(origin)||Object.keys(origin).sort().join(',')!=='owner_pid,transport_instance_id'||!Number.isSafeInteger(origin.owner_pid)||origin.owner_pid<=0||!/^[a-f0-9]{32}$/.test(origin.transport_instance_id??'')))throw Error('EXACT_ORIGINAL_ANALYSIS_OWNER_ORIGIN_REQUIRED');
 analyzeCommandBody(Buffer.from(JSON.stringify(value.command)),{command_schema:'mas-canonical-assessment-analyze/1.0'},{readOperation:true});
 return value;
}
export function packageCommandBody(raw,route){
 const value=JSON.parse(new TextDecoder('utf-8',{fatal:true}).decode(raw));
 const upload=route.command_schema.startsWith('mas-user-data-package-upload/'),prefix=`mas-user-data-package-${upload?'upload':'recovery'}`;
 const shared=value?.schema_version===`${prefix}/1.2`,fields=['schema_version','request_id',...(shared?[]:['project_id','assessment_session_id']),...(upload?['filename','package_base64',...(shared?['package_kind']:[])]:[])];
 if(!value||Array.isArray(value)||Object.keys(value).length!==fields.length||Object.keys(value).some(key=>!fields.includes(key))||!shared&&value.schema_version!==`${prefix}/1.1`||!/^[-A-Za-z0-9_]{1,96}$/.test(value.request_id??'')||!shared&&['project_id','assessment_session_id'].some(key=>typeof value[key]!=='string'||!value[key]))throw Error('MATERIAL_PACKAGE_CLOSED_ORIGINAL_COMMAND_REQUIRED');
 if(shared&&upload&&!['materials','removal_disposal','scaffolding'].includes(value.package_kind))throw Error('PACKAGE_KIND_REQUIRED');
 if(upload&&(typeof value.filename!=='string'||!value.filename.toLowerCase().endsWith('.zip')||/[\\/\x00-\x1f]/.test(value.filename)||typeof value.package_base64!=='string'||!value.package_base64.length||value.package_base64.length%4||!/^[A-Za-z0-9+/]+={0,2}$/.test(value.package_base64)))throw Error('MATERIAL_PACKAGE_CLOSED_ZIP_BODY_REQUIRED');
 return value;
}

export function libraryManagementBody(raw,route){
 const value=JSON.parse(new TextDecoder('utf-8',{fatal:true}).decode(raw));
 let command=value;
 if(route.command_schema.startsWith('mas-shared-library-operation-read/')){
  const shared=value?.schema_version==='mas-shared-library-operation-read/1.2';
  if(shared){if(Object.keys(value).sort().join(',')!=='action,command,schema_version'||value.action!=='read'||!['mas-shared-library-command/1.2','mas-shared-library-command/1.3'].includes(value.command?.schema_version))throw Error('EXACT_SHARED_LIBRARY_OPERATION_READ_REQUIRED');}
  else if(!value||Array.isArray(value)||Object.keys(value).sort().join(',')!=='action,command,expected_owner_pid,expected_owner_session_id,operation'||!Number.isSafeInteger(value.expected_owner_pid)||value.expected_owner_pid<=0||!/^[a-f0-9]{32}$/.test(value.expected_owner_session_id??'')||value.operation!=='pipeline_library_manage'||!['read','release'].includes(value.action)||value.command?.schema_version!=='mas-shared-library-command/1.0')throw Error('EXACT_ORIGINAL_LIBRARY_OPERATION_READ_REQUIRED');
  command=value.command;
 }
 const presentation=command?.schema_version==='mas-shared-library-command/1.3',shared=presentation||command?.schema_version==='mas-shared-library-command/1.2';
 const fields=['schema_version','request_id','action','release_ref',...(presentation?['display_name']:[]),...(shared?[]:['project_id','assessment_session_id','expected_project_library_binding_ref'])];
 const release=command?.release_ref,binding=command?.expected_project_library_binding_ref;
 if(!command||Array.isArray(command)||Object.keys(command).length!==fields.length||Object.keys(command).some(key=>!fields.includes(key))||!/^[-A-Za-z0-9_]{1,96}$/.test(command.request_id??'')||!release||Array.isArray(release)||Object.keys(release).sort().join(',')!=='archive_sha256,manifest_sha256,package_id,package_version,producer_domain'||Object.values(release).some(value=>typeof value!=='string'||!value)||!['archive_sha256','manifest_sha256'].every(key=>/^[a-f0-9]{64}$/.test(release[key])))throw Error('SHARED_LIBRARY_CLOSED_ORIGINAL_COMMAND_REQUIRED');
 if(presentation&&(command.action!=='set_display_name'||typeof command.display_name!=='string'||!/^MAS_(Materials|Removal_Disposal|Scaffolding)_V[A-Za-z0-9][A-Za-z0-9._-]{0,40}$/.test(command.display_name)||command.display_name.endsWith('.zip')))throw Error('SHARED_LIBRARY_DISPLAY_NAME_REQUIRED');
 if(shared){if(!(presentation?['set_display_name']:['inspect','retire','restore']).includes(command.action))throw Error('SHARED_LIBRARY_GLOBAL_ACTION_REQUIRED');}
 else if(command.schema_version!=='mas-shared-library-command/1.0'||['project_id','assessment_session_id'].some(key=>typeof command[key]!=='string'||!command[key])||!['use_existing','remove_from_project','clear_cache','retire','restore'].includes(command.action)||!binding||Array.isArray(binding)||binding.schema_version!=='mas-project-library-binding-ref/1.0'||binding.project_id!==command.project_id)throw Error('SHARED_LIBRARY_CLOSED_PROJECT_COMMAND_REQUIRED');
 return value;
}

// BIM-MAS Live Link: closed body for the MAS -> Revit open/new commands.
export function liveRevitCommandBody(raw){
 const value=JSON.parse(new TextDecoder('utf-8',{fatal:true}).decode(raw)),keys=Object.keys(value??{}).sort().join(',');
 // Show in Revit: element unique ids only (select and zoom, no model change).
 if(value&&!Array.isArray(value)&&value.schema_version==='mas-live-revit-command/1.0'&&['schema_version,unique_id','schema_version,unique_ids'].includes(keys)){
  const ids=keys.endsWith('unique_ids')?value.unique_ids:[value.unique_id];
  if(!Array.isArray(ids)||!ids.length||ids.length>200||ids.some(id=>typeof id!=='string'||!id||id.length>128))throw Error('LIVE_LINK_CLOSED_COMMAND_REQUIRED');
  return value;
 }
 if(!value||Array.isArray(value)||value.schema_version!=='mas-live-revit-command/1.0'||!['path,schema_version','path,schema_version,template'].includes(keys)||typeof value.path!=='string'||!value.path||value.path.length>1024||(value.template!==undefined&&value.template!==null&&(typeof value.template!=='string'||value.template.length>1024)))throw Error('LIVE_LINK_CLOSED_COMMAND_REQUIRED');
 return value;
}
// >>> BIM-MAS thermal U value (V2.1 experimental)
// Closed read-only body: components named by the browser, each with its sub-component rows.
export function thermalCommandBody(raw){
 const value=JSON.parse(new TextDecoder('utf-8',{fatal:true}).decode(raw));
 if(!value||typeof value!=='object'||Array.isArray(value)||value.schema_version!=='mas-thermal-command/1.0'||!['components,preset,schema_version,u_max_W_m2K','components,preset,schema_version,u_max_W_m2K,value_scenario'].includes(Object.keys(value).sort().join(','))||!(value.value_scenario===undefined||['conservative','favourable','original_only'].includes(value.value_scenario)))throw Error('THERMAL_CLOSED_COMMAND_REQUIRED');
 if(!['geg_anlage_7','geg_anlage_1_reference','custom'].includes(value.preset)||!(value.u_max_W_m2K===null||typeof value.u_max_W_m2K==='string'&&/^[0-9]{1,3}(\.[0-9]{1,12})?$/.test(value.u_max_W_m2K)))throw Error('THERMAL_CLOSED_COMMAND_REQUIRED');
 if(!Array.isArray(value.components)||!value.components.length||value.components.length>400)throw Error('THERMAL_CLOSED_COMMAND_REQUIRED');
 for(const row of value.components){
  if(!row||typeof row!=='object'||Array.isArray(row)||Object.keys(row).sort().join(',')!=='boundary,category,id,layers'||typeof row.id!=='string'||!row.id||row.id.length>200||!/^[a-z_]{1,32}$/.test(row.category??'')||!(row.boundary===null||['exterior_air','ground','unheated_space','heated_space'].includes(row.boundary))||!Array.isArray(row.layers)||!row.layers.length||row.layers.length>32)throw Error('THERMAL_CLOSED_COMMAND_REQUIRED');
  for(const layer of row.layers)if(!layer||typeof layer!=='object'||Array.isArray(layer)||Object.keys(layer).some(k=>!['canonical_slot_id','material_identity','registered_thickness_mm'].includes(k))||typeof layer.canonical_slot_id!=='string'||!layer.material_identity||typeof layer.material_identity!=='object'||Array.isArray(layer.material_identity)||!(layer.registered_thickness_mm==null||typeof layer.registered_thickness_mm==='string'))throw Error('THERMAL_CLOSED_COMMAND_REQUIRED');
 }
 return value;
}
// <<< BIM-MAS thermal U value
// >>> BIM-MAS optimization write-back (merge_writeback.py)
// BIM-MAS optimization write-back: closed bodies only (a search, a candidate, the checked plan or a record id).
export function liveWritebackCommandBody(raw,route){
 const value=JSON.parse(new TextDecoder('utf-8',{fatal:true}).decode(raw)),action=String(route?.upstream_path??'').split('/').pop();
 const fields={candidates:['run_id','schema_version'],records:['run_id','schema_version'],check:['candidate_key','run_id','schema_version'],apply:['candidate_key','plan_sha256','run_id','schema_version'],verify:['candidate_key','plan_sha256','run_id','schema_version'],restore:['schema_version','writeback_id']}[action];
 if(!fields||!value||typeof value!=='object'||Array.isArray(value)||value.schema_version!=='mas-live-revit-writeback/1.0'||Object.keys(value).sort().join(',')!==fields.join(','))throw Error('WRITEBACK_CLOSED_COMMAND_REQUIRED');
 if('run_id' in value&&!/^mas-optimization-run:sha256:[0-9a-f]{64}$/.test(value.run_id??''))throw Error('WRITEBACK_EXACT_RUN_REQUIRED');
 if('candidate_key' in value&&!/^[0-9a-f]{64}$/.test(value.candidate_key??''))throw Error('WRITEBACK_EXACT_CANDIDATE_REQUIRED');
 if('plan_sha256' in value&&!/^[0-9a-f]{64}$/.test(value.plan_sha256??''))throw Error('WRITEBACK_CHECKED_PLAN_REQUIRED');
 if('writeback_id' in value&&!/^mas-writeback:sha256:[0-9a-f]{64}$/.test(value.writeback_id??''))throw Error('WRITEBACK_EXACT_RECORD_ID_REQUIRED');
 return value;
}
// <<< BIM-MAS optimization write-back
export function libraryCommandBody(raw){
 const value=JSON.parse(new TextDecoder('utf-8',{fatal:true}).decode(raw)),fields=['action','request_id','transport_instance_id','assessment_scope','library_query',...(value?.action==='continue'?['consumption_id']:[])];
 const scope=value?.assessment_scope,query=value?.library_query;
 if(!value||Array.isArray(value)||Object.keys(value).length!==fields.length||Object.keys(value).some(key=>!fields.includes(key))||!['submit','continue','release'].includes(value.action)||!/^canonical-binding-read-[a-f0-9]{64}$/.test(value.request_id??'')||typeof value.transport_instance_id!=='string'||!value.transport_instance_id||!scope||Array.isArray(scope)||Object.keys(scope).sort().join(',')!=='assessment_session_id,catalogue_ref,project_id'||typeof scope.project_id!=='string'||!scope.project_id||typeof scope.assessment_session_id!=='string'||!scope.assessment_session_id||!scope.catalogue_ref||typeof scope.catalogue_ref!=='object'||Array.isArray(scope.catalogue_ref)||!query||Array.isArray(query))throw Error('MATERIAL_LIBRARY_CLOSED_READ_COMMAND_REQUIRED');
 if(value.action==='continue'&&!/^[a-f0-9]{32}$/.test(value.consumption_id??''))throw Error('MATERIAL_LIBRARY_ORIGINAL_CONSUMPTION_REQUIRED');
 if(query.schema_version==='mas-material-library-releases-query/1.0'){if(Object.keys(query).length!==1)throw Error('MATERIAL_LIBRARY_CLOSED_RELEASE_QUERY_REQUIRED');}
 else if(query.schema_version==='mas-material-library-release-query/1.0'){
  if(Object.keys(query).sort().join(',')!=='package_ref,schema_version'||!query.package_ref||Array.isArray(query.package_ref)||Object.keys(query.package_ref).sort().join(',')!=='package_id,package_version,producer_domain'||Object.values(query.package_ref).some(value=>typeof value!=='string'||!value))throw Error('MATERIAL_LIBRARY_EXACT_RELEASE_QUERY_REQUIRED');
 }
 else if(query.schema_version==='mas-material-library-migration-query/1.0'){
  if(Object.keys(query).sort().join(',')!=='package_ref,schema_version,source_materials'||!query.package_ref||Object.keys(query.package_ref).sort().join(',')!=='package_id,package_version,producer_domain'||!Array.isArray(query.source_materials)||!query.source_materials.length||query.source_materials.length>64||query.source_materials.some(row=>!row||Object.keys(row).sort().join(',')!=='canonical_slot_id,library_identity,source_profile_id,use_id'||!row.library_identity||Object.keys(row.library_identity).sort().join(',')!=='authority_namespace_id,database_version,permanent_object_id'||Object.values(row.library_identity).some(value=>typeof value!=='string'||!value)||['canonical_slot_id','source_profile_id','use_id'].some(key=>typeof row[key]!=='string'||!row[key])))throw Error('MATERIAL_LIBRARY_EXACT_IMPORTED_MIGRATION_QUERY_REQUIRED');
 }
 else if(query.schema_version!=='mas-material-library-query/1.0'||Object.keys(query).sort().join(',')!=='canonical_slot_id,package_ref,schema_version'||typeof query.canonical_slot_id!=='string'||!query.canonical_slot_id||!query.package_ref||Object.keys(query.package_ref).sort().join(',')!=='package_id,package_version,producer_domain')throw Error('MATERIAL_LIBRARY_EXACT_RELEASE_SLOT_QUERY_REQUIRED');
 return value;
}
export function scenarioCommandBody(raw,route){
 const value=JSON.parse(new TextDecoder('utf-8',{fatal:true}).decode(raw));
 const selection=route.command_schema==='mas-project-assessment-scenario-selection/1.0'?value:value?.command;
 const fields=['schema_version','project_id','assessment_session_id','request_id','method_ref','economic_profile_ref'];
 if(!selection||Array.isArray(selection)||Object.keys(selection).sort().join(',')!==fields.sort().join(',')||selection.schema_version!=='mas-project-assessment-scenario-selection/1.0'||typeof selection.project_id!=='string'||!selection.project_id||typeof selection.assessment_session_id!=='string'||!selection.assessment_session_id||!/^[a-f0-9]{32}$/.test(selection.request_id??'')||!selection.method_ref||typeof selection.method_ref!=='object'||Array.isArray(selection.method_ref)||!(selection.economic_profile_ref===null||selection.economic_profile_ref&&typeof selection.economic_profile_ref==='object'&&!Array.isArray(selection.economic_profile_ref)))throw Error('PROJECT_SCENARIO_CLOSED_SELECTION_REQUIRED');
 if(selection!==value&&(Object.keys(value).sort().join(',')!=='action,command,expected_owner_pid,expected_owner_session_id,operation'||!Number.isSafeInteger(value.expected_owner_pid)||value.expected_owner_pid<=0||!/^[a-f0-9]{32}$/.test(value.expected_owner_session_id??'')||value.operation!=='unified_assessment_capture'||!['read','release'].includes(value.action)))throw Error('PROJECT_SCENARIO_ORIGINAL_READ_REQUIRED');
 return value;
}
export function reportCommandBody(raw,route){
 const value=JSON.parse(new TextDecoder('utf-8',{fatal:true}).decode(raw));
 const read=route.command_schema==='mas-agent-report-operation/1.0',command=read?value?.command:value;
 const object=x=>x!==null&&typeof x==='object'&&!Array.isArray(x);
 const hash=x=>typeof x==='string'&&/^[a-f0-9]{64}$/.test(x);
 const keys=(x,names)=>object(x)&&Object.keys(x).sort().join(',')===names.sort().join(',');
 const unified=command?.schema_version==='mas-agent-decision-task/1.0';
 if(!keys(command,['schema_version','request_id','source_input_ref','scenario_refs','search_ref',...(unified?['search_command']:[])])
  ||!unified&&command.schema_version!=='mas-agent-report-task/1.0'||typeof command.request_id!=='string'||!command.request_id.length||command.request_id.length>200
  ||!keys(command.source_input_ref,['preparation_id','scope','input_sha256'])||typeof command.source_input_ref.preparation_id!=='string'
  ||!command.source_input_ref.preparation_id||!object(command.source_input_ref.scope)||!hash(command.source_input_ref.input_sha256)
  ||!Array.isArray(command.scenario_refs)||!unified&&!command.scenario_refs.length||command.scenario_refs.length>16
  ||command.scenario_refs.some(ref=>!keys(ref,['profile_id','profile_version','definition_sha256'])||!ref.profile_id||!ref.profile_version||!hash(ref.definition_sha256))
  ||new Set(command.scenario_refs.map(ref=>JSON.stringify([ref.profile_id,ref.profile_version,ref.definition_sha256]))).size!==command.scenario_refs.length
  ||command.search_ref!==null&&(!keys(command.search_ref,['run_id','revision','checkpoint_record_sha256'])
    ||!/^mas-optimization-run:sha256:[a-f0-9]{64}$/.test(command.search_ref.run_id)||!Number.isSafeInteger(command.search_ref.revision)
    ||command.search_ref.revision<0||!hash(command.search_ref.checkpoint_record_sha256)))throw Error('REPORT_CLOSED_TASK_REQUIRED');
 if(unified){
  if(command.search_ref!==null)throw Error('DECISION_TASK_NEW_SEARCH_ONLY');
  if(command.search_command!==null){
   const search=externalWallExampleCommandBody(Buffer.from(JSON.stringify(command.search_command)),'mas-component-optimization-command/1.0');
   if(search.action!=='start'||search.component_instance_id!==command.source_input_ref.scope.component_instance_id
    ||search.component_category!==command.source_input_ref.scope.component_category)throw Error('DECISION_TASK_COMPONENT_SCOPE_CHANGED');
  }
 }
 if(read&&(!keys(value,['expected_owner_pid','expected_owner_session_id','operation','command','action'])
  ||!Number.isSafeInteger(value.expected_owner_pid)||value.expected_owner_pid<=0||!/^[a-f0-9]{32}$/.test(value.expected_owner_session_id??'')
  ||value.operation!=='unified_assessment_report'||!['read','release'].includes(value.action)))throw Error('REPORT_EXACT_ORIGINAL_OPERATION_REQUIRED');
 return value;
}
export function externalWallExampleCommandBody(raw, schema='mas-external-wall-example-command/1.1'){
 const submitted=JSON.parse(new TextDecoder('utf-8',{fatal:true}).decode(raw));
 const component=schema==='mas-component-optimization-command/1.0';
 const read=component&&submitted?.schema_version==='mas-component-optimization-start-read/1.0';
 const controlRead=submitted?.schema_version==='mas-original-optimization-control-read/1.0';
 if(read&&(Object.keys(submitted).sort().join(',')!=='command,request_id,schema_version'||typeof submitted.request_id!=='string'||!/^[a-f0-9-]{36}$/.test(submitted.request_id)||submitted.command?.action!=='start'))throw Error('OPTIMIZATION_EXACT_START_READ_REQUIRED');
 if(controlRead&&(Object.keys(submitted).sort().join(',')!=='command,schema_version'||!['resume','recover'].includes(submitted.command?.action)))throw Error('OPTIMIZATION_EXACT_CONTROL_READ_REQUIRED');
 const value=read||controlRead?submitted.command:submitted,start=value?.action==='start';
 const fixed=component&&value?.schema_version==='mas-component-optimization-command/1.1'&&start;
 const validScope=component
  ? [schema,'mas-component-optimization-command/1.1'].includes(value?.schema_version) && value.execution_scope==='component' && /^[a-z][a-z0-9_]*$/.test(value.component_category??'') && typeof value.component_category==='string'
  : ['mas-external-wall-example-command/1.0','mas-external-wall-example-command/1.1'].includes(value?.schema_version) && value.execution_scope==='external_wall_example' && value.component_category==='external_wall';
 const editable=component||value?.schema_version==='mas-external-wall-example-command/1.1';
 const fields=['schema_version','execution_scope','component_category','thickness_policy','request_id','action',...(start?['accepted_model_ref','component_instance_id','minimum_total_mm',...(editable?['maximum_total_mm']:[])]:['run_id'])];
 if(fixed)fields.push('fixed_slot_ids');
 if(component&&start&&Object.prototype.hasOwnProperty.call(value??{},'thermal_limit')){const t=value.thermal_limit;if(!t||typeof t!=='object'||Array.isArray(t)||!['boundary,preset,schema_version,u_max_W_m2K','boundary,preset,schema_version,u_max_W_m2K,value_scenario'].includes(Object.keys(t).sort().join(','))||!(t.value_scenario===undefined||['conservative','favourable','original_only'].includes(t.value_scenario))||t.schema_version!=='mas-thermal-limit/1.0'||!['geg_anlage_7','geg_anlage_1_reference','custom'].includes(t.preset)||!['exterior_air','ground','unheated_space','heated_space'].includes(t.boundary)||typeof t.u_max_W_m2K!=='string'||!/^[0-9]{1,3}(\.[0-9]{1,12})?$/.test(t.u_max_W_m2K)||!(Number(t.u_max_W_m2K)>0))throw Error('OPTIMIZATION_THERMAL_LIMIT_INVALID');fields.push('thermal_limit');} // BIM-MAS thermal U value (V2.1)
 // Optional user evaluation limit (owner request 2026-11-24): an integer 1-5000, default left to the search policy.
 if(component&&start&&Object.prototype.hasOwnProperty.call(value??{},'evaluation_limit')){if(!Number.isInteger(value.evaluation_limit)||value.evaluation_limit<1||value.evaluation_limit>5000)throw Error('OPTIMIZATION_EVALUATION_LIMIT_INVALID');fields.push('evaluation_limit');}
 if(component&&start&&Object.prototype.hasOwnProperty.call(value??{},'seed')){if(!Number.isInteger(value.seed)||value.seed<0||value.seed>2147483647)throw Error('OPTIMIZATION_SEED_INVALID');fields.push('seed');} // robustness test: optional search seed, default 42
 if(component&&start&&Object.prototype.hasOwnProperty.call(value??{},'algorithm')){if(!['nsga2','random'].includes(value.algorithm))throw Error('OPTIMIZATION_ALGORITHM_INVALID');fields.push('algorithm');} // robustness test: random-sampling reference, default NSGA-II
 if(component&&start&&Object.prototype.hasOwnProperty.call(value??{},'generations')){if(!Number.isInteger(value.generations)||value.generations<1||value.generations>100)throw Error('OPTIMIZATION_GENERATIONS_INVALID');fields.push('generations');} // search method set-up: NSGA-II generations
 if(!validScope||Object.keys(value).length!==fields.length||Object.keys(value).some(key=>!fields.includes(key))||value.thickness_policy!=='component_total_thickness_interval_qualified_slot_choices'||typeof value.request_id!=='string'||!value.request_id||value.request_id.length>200||!['start','pause','cancel','resume','recover'].includes(value.action))throw Error('EXACT_COMPONENT_OPTIMIZATION_ACTION_REQUIRED');
 if(start){
  if(fixed&&(!Array.isArray(value.fixed_slot_ids)||!value.fixed_slot_ids.length||value.fixed_slot_ids.length>128||value.fixed_slot_ids.some((slot,i)=>typeof slot!=='string'||!/^[a-z][a-z0-9_]{0,127}$/.test(slot)||i>0&&slot<=value.fixed_slot_ids[i-1])))throw Error('OPTIMIZATION_EXACT_FIXED_SUB_COMPONENTS_REQUIRED');
  const ref=value.accepted_model_ref;
  if(typeof value.component_instance_id!=='string'||!value.component_instance_id||!['string','number'].includes(typeof value.minimum_total_mm)||String(value.minimum_total_mm).trim()===''||!Number.isFinite(Number(value.minimum_total_mm))||Number(value.minimum_total_mm)<0||!ref||Array.isArray(ref)||Object.keys(ref).sort().join(',')!=='input_sha256,preparation_id,scope'||typeof ref.preparation_id!=='string'||!ref.preparation_id||!/^[a-f0-9]{64}$/.test(ref.input_sha256??'')||!ref.scope||typeof ref.scope!=='object'||Array.isArray(ref.scope))throw Error('EXACT_EXAMPLE_COMPONENT_AND_REFERENCE_REQUIRED');
  if(editable&&(!['string','number'].includes(typeof value.maximum_total_mm)||String(value.maximum_total_mm).trim()===''||!Number.isFinite(Number(value.maximum_total_mm))||Number(value.maximum_total_mm)<Number(value.minimum_total_mm)))throw Error('OPTIMIZATION_THICKNESS_INTERVAL_INVALID');
 }else if(!/^mas-optimization-run:sha256:[a-f0-9]{64}$/.test(value.run_id??''))throw Error('EXACT_EXAMPLE_RUN_REQUIRED');
 return submitted;
}
function proxyApiRequest(req,res,route){
 if(req.method!=='POST')return proxyAssessment(req,res,route);
 const length=req.headers['content-length'];
 if(route.body_kind==='multipart/form-data'){
  if(!/^multipart\/form-data;\s*boundary=(?:"[^"\r\n]{1,200}"|[^;\s\r\n]{1,200})$/i.test(req.headers['content-type']??'')||req.headers['transfer-encoding']||!/^\d+$/.test(length??'')||Number(length)<1||Number(length)>route.max_body_bytes){fail(req,res,422,'UNIFIED_PROJECT_FILE_BOUNDED_MULTIPART_REQUIRED');return Promise.resolve();}
  return proxyAssessment(req,res,route,req);
 }
 if(!route.command_schema||req.headers['content-type']?.split(';')[0].trim()!=='application/json'||req.headers['transfer-encoding']||!/^\d+$/.test(length??'')||Number(length)<1||Number(length)>route.max_body_bytes){fail(req,res,422,'UNIFIED_PROJECT_CONTEXT_BOUNDED_JSON_REQUIRED');return Promise.resolve();}
 return new Promise(resolve=>{const chunks=[];let size=0,failed=false,forwarded=false;
  req.on('data',chunk=>{size+=chunk.length;if(size>route.max_body_bytes){failed=true;fail(req,res,413,'UNIFIED_PROJECT_CONTEXT_BODY_LIMIT');}else chunks.push(chunk);});
  req.on('error',()=>{if(!forwarded){if(!res.destroyed&&!res.writableEnded)fail(req,res,422,'UNIFIED_PROJECT_CONTEXT_REQUEST_INCOMPLETE');resolve();}});
  req.on('aborted',()=>{if(!forwarded)resolve();});
  req.on('end',()=>{if(failed||res.writableEnded){resolve();return;}if(size!==Number(length)){fail(req,res,422,'UNIFIED_PROJECT_CONTEXT_LENGTH_MISMATCH');resolve();return;}const raw=Buffer.concat(chunks);let command;try{if(route.command_schema==='mas-canonical-assessment-analyze/1.0')command=analyzeCommandBody(raw,route);else if(['mas-external-wall-example-command/1.1','mas-component-optimization-command/1.0'].includes(route.command_schema))command=externalWallExampleCommandBody(raw,route.command_schema);else if(route.command_schema==='mas-canonical-assessment-operation-read/1.0')command=analysisOperationBody(raw);else if(route.command_schema.startsWith('mas-shared-library-'))command=libraryManagementBody(raw,route);else if(route.command_schema.startsWith('mas-user-data-package-'))command=packageCommandBody(raw,route);else if(route.command_schema==='mas-material-library-control/1.0')command=libraryCommandBody(raw);else if(route.command_schema==='mas-live-revit-command/1.0')command=liveRevitCommandBody(raw);else if(route.command_schema==='mas-live-revit-writeback/1.0')command=liveWritebackCommandBody(raw,route);else if(route.command_schema==='mas-thermal-command/1.0')command=thermalCommandBody(raw);else if(route.command_schema.startsWith('mas-project-assessment-scenario-'))command=scenarioCommandBody(raw,route);else if(route.command_schema.startsWith('mas-agent-report-'))command=reportCommandBody(raw,route);else command=contextCommandBody(raw,route);}catch{const analysis=['mas-canonical-assessment-analyze/1.0','mas-canonical-assessment-operation-read/1.0'].includes(route.command_schema);fail(req,res,422,'UNIFIED_ASSESSMENT_CLOSED_COMMAND_REQUIRED',analysis?{schema_version:'mas-display-analysis-command-refusal/1.0',status:'refused',phase:'before_upstream_forward',upstream_forwarded:false,request_body_sha256:createHash('sha256').update(raw).digest('hex')}:{});resolve();return;}forwarded=true;proxyAssessment(req,res,{...route,readOnly:semanticReadCommand(route,command),commandIdentity:{operation:route.command_schema,request_id:command.request_id??command.command?.request_id??null}},raw).then(resolve);});
 });
}

async function qualifySource(){
 const python=fileURLToPath(new URL('../../standalone_runtime_r1/venv/Scripts/python.exe',import.meta.url));
 const gate=fileURLToPath(new URL('../web_context_assets_extension_r1/admission.py',import.meta.url));
 const raw=await new Promise((accept,reject)=>execFile(python,['-I','-B','-X','utf8',gate],{windowsHide:true,timeout:120000,maxBuffer:65536,encoding:'utf8'},(error,stdout)=>error?reject(error):accept(stdout)));
 const value=JSON.parse(raw);
 if(value.status!=='qualified_root_bound'||value.fixture_only!==false||value.read_only!==true||value.web_entry!==ENTRY||value.retained_context_unchanged!==true||value.inherited_r4_unchanged!==true||!Array.isArray(value.source_files)||!Array.isArray(value.asset_routes)||!Array.isArray(value.api_routes)||value.asset_manifest_ref?.relative_path!==PREFIX+'mas/new_model_display_r5/'+ASSET_MANIFEST)throw Error('WEB_CONTEXT_ASSETS_EXACT_ROOT_QUALIFICATION_REQUIRED');
 return value;
}
async function holdAssets(receipt){
 const handles=[],states=[],assets=new Map(),members=new Map(),memberStates=new Map(),routeStates=new Map();let closed=false;
 const noReparse=async path=>{for(let item=resolve(path);;item=dirname(item)){if((await lstat(item,{bigint:true})).isSymbolicLink())throw Error('WEB_CONTEXT_ASSETS_SOURCE_REPARSE_REFUSED');if(item===parse(item).root)break;}};
 const close=async()=>{if(closed)return;closed=true;const results=await Promise.allSettled(handles.map(handle=>handle.close()));if(results.some(row=>row.status==='rejected'))throw Error('WEB_CONTEXT_ASSETS_SOURCE_CLOSE_FAILED');};
 // BIM-MAS speed-up: after the first full proof (bytes, EOF, reparse walk), a request only re-checks that the held handle and the named path still carry the same file signature; any change falls back to the full original proof.
 const verified=new Set();
 const replayOne=async(path,handle,stamp,raw)=>{if(verified.has(path)){const named=await lstat(path,{bigint:true}),held=await handle.stat({bigint:true});if(named.isFile()&&named.nlink===1n&&signature(named)===stamp&&signature(held)===stamp)return;verified.delete(path);}await fullReplayOne(path,handle,stamp,raw);verified.add(path);};
 const fullReplayOne=async(path,handle,stamp,raw)=>{await noReparse(path);const named=await lstat(path,{bigint:true}),held=await handle.stat({bigint:true});if(!named.isFile()||named.nlink!==1n||signature(named)!==stamp||signature(held)!==stamp)throw Error('WEB_CONTEXT_ASSETS_SOURCE_CUSTODY_CHANGED');const bytes=Buffer.alloc(raw.length);let offset=0;while(offset<bytes.length){const next=await handle.read(bytes,offset,bytes.length-offset,offset);if(!next.bytesRead)throw Error('WEB_CONTEXT_ASSETS_SOURCE_EARLY_EOF');offset+=next.bytesRead;}if((await handle.read(Buffer.alloc(1),0,1,offset)).bytesRead||!bytes.equals(raw)||signature(await handle.stat({bigint:true}))!==stamp||signature(await lstat(path,{bigint:true}))!==stamp)throw Error('WEB_CONTEXT_ASSETS_SOURCE_CUSTODY_CHANGED');await noReparse(path);};
 try{
  const routes=receipt.asset_routes.map(row=>[row.path,row.source.slice('mas/new_model_display_r5/'.length),row.content_type]);
  for(const [route,name,type] of [[null,'display_server.mjs',null],[null,ASSET_MANIFEST,null],...routes]){
   const relative=PREFIX+'mas/new_model_display_r5/'+name,references=receipt.source_files.filter(row=>row.relative_path===relative);
   if(references.length!==1)throw Error('WEB_CONTEXT_ASSETS_EXACT_ASSET_SOURCE_PIN_REQUIRED');
   if(members.has(name)){if(route){assets.set(route,{raw:members.get(name),type});routeStates.set(route,memberStates.get(name));}continue;}
   const expected=references[0],path=fileURLToPath(new URL(name,import.meta.url));await noReparse(path);
   const handle=await open(path,'r');handles.push(handle);const before=await handle.stat({bigint:true}),raw=await handle.readFile();
   if(!before.isFile()||before.nlink!==1n||raw.length!==expected.bytes||createHash('sha256').update(raw).digest('hex')!==expected.sha256)throw Error('WEB_CONTEXT_ASSETS_ROOT_SOURCE_PIN_DRIFT');
   const state=[path,handle,signature(before),raw];await replayOne(...state);states.push(state);members.set(name,raw);memberStates.set(name,state);if(route){assets.set(route,{raw,type});routeStates.set(route,state);}
  }
  // API requests consume server/manifest custody; asset requests also verify their own bytes.
  // Undefined retains the complete replay for existing lifecycle callers.
  return {assets,routes,close,replay:async route=>{if(closed)throw Error('WEB_CONTEXT_ASSETS_SOURCE_CLOSED');if(route!==undefined&&route!==null&&!routeStates.has(route))throw Error('WEB_CONTEXT_ASSETS_SELECTED_ROUTE_REQUIRED');const selected=route===undefined?states:[...states.slice(0,2),...(route===null?[]:[routeStates.get(route)])];for(const row of new Set(selected))await replayOne(...row);}};
 }catch(error){await close();throw error;}
}
export async function startContextAssetsDisplay(options={}){
 if(!options||options.port!==43808||options.masStatusPort!==44909||Object.keys(options).some(key=>!['port','masStatusPort'].includes(key)))throw Error('WEB_CONTEXT_ASSETS_EXACT_WEB_ARGUMENTS_REQUIRED');
 const deadlineMs=webTransportCloseTimeout(),receipt=await qualifySource(),source=await holdAssets(receipt),agent=new Agent({keepAlive:true}),statusController=new AbortController();let runtime;
 try{
  const pending=new Set(),transports=new Set(),sockets=new Set();let closing=false,close,closeReport;
  const onTransportDone=transport=>{
   if(!closeReport||transport.readOnly)return;
   if(closeReport.protected_transport_results.length>=32){closeReport.protected_transport_results_omitted++;return;}
   closeReport.protected_transport_results.push({...transport.identity,transport_evidence:transport.responseComplete?'complete_original_response_received':transport.responseHeadersReceived?'response_incomplete':'acceptance_unconfirmed',http_status:transport.httpStatus,owner_business_outcome_assigned:false});
  };
  const server=createServer((req,res)=>{
   let route,assessment;try{route=assetRoute(req.url,source.routes);assessment=assessmentReadRoute(req.url,receipt.api_routes);}catch(error){fail(req,res,422,error.message);return;}
   if(!route&&!assessment){
    const methods=inheritedLifecycleMethods(req.url);
    if(!methods){fail(req,res,404,'UNIFIED21_SELECTED_ROUTE_REQUIRED');return;}
    if(!methods.includes(req.method)){fail(req,res,405,'WEB_CONTEXT_ASSETS_METHOD_REFUSED');return;}
    const address=server.address();
    if(closing||address===null){fail(req,res,503,'WEB_CONTEXT_ASSETS_NORMAL_CLOSE_IN_PROGRESS',{reason:'WEB_SHUTDOWN_IN_PROGRESS'});return;}
    const expected='127.0.0.1:'+address.port;
    if(req.headers.host!==expected||req.headers.origin&&req.headers.origin!=='http://'+expected){fail(req,res,403,'WEB_CONTEXT_ASSETS_EXACT_LOCAL_ORIGIN_REQUIRED');return;}
    const task=source.replay(null).then(async()=>{
     if(closing||res.destroyed||res.writableEnded){if(!res.destroyed&&!res.writableEnded)fail(req,res,503,'WEB_CONTEXT_ASSETS_NORMAL_CLOSE_IN_PROGRESS',{reason:'WEB_SHUTDOWN_IN_PROGRESS'});return;}
     if(req.url==='/runtime-status.json'){
      const raw=Buffer.from(JSON.stringify({schema_version:'mas-local-display-runtime/1.0',state:'ready',operation:'read_only_original_saved_assessment',ENV_executed:false,Store_written:false,Host_called:false,Start_B_started:false,fixture_only:false,legacy_delivery_started:false}));
      res.writeHead(200,{'Content-Type':'application/json','Content-Length':raw.length,'Cache-Control':'no-store','X-Content-Type-Options':'nosniff'});res.end(req.method==='HEAD'?undefined:raw);
     }else if(req.url==='/mas-runtime-status.json'){
      const raw=await readMasRuntimeStatus(options.masStatusPort,{agent,signal:statusController.signal});
      res.writeHead(200,{'Content-Type':'application/json','Content-Length':raw.length,'Cache-Control':'no-store','X-Content-Type-Options':'nosniff'});res.end(req.method==='HEAD'?undefined:raw);
     }else{
      const nativeAction=req.url.startsWith('/api/project-clients/native-action');
      const bodyLimit=nativeAction?65536:16384;
      const clientRoute={upstream:assessmentReadRoute('/api/assessment',receipt.api_routes).upstream,upstream_path:req.url,max_body_bytes:bodyLimit,response_limit_bytes:nativeAction?524288:262144,observation_stream:req.url.startsWith('/api/project-clients/observe?'),transports,agent,onTransportDone,isClosing:()=>closing};
      if(req.method==='POST'){
       const length=req.headers['content-length'];
       if(req.headers['transfer-encoding']||!/^\d+$/.test(length??'')||Number(length)<1||Number(length)>bodyLimit||req.headers['content-type']?.split(';')[0].trim()!=='application/json'){fail(req,res,422,'PROJECT_CLIENT_BOUNDED_ORIGINAL_COMMAND_REQUIRED');return;}
       await proxyAssessment(req,res,clientRoute,req);
      }else await proxyAssessment(req,res,clientRoute);
     }
    }).catch(error=>fail(req,res,503,error.message??'WEB_CONTEXT_ASSETS_SOURCE_CUSTODY_UNAVAILABLE'));
    pending.add(task);task.finally(()=>pending.delete(task));return;
   }
   const address=server.address();if(closing||address===null){fail(req,res,503,'WEB_CONTEXT_ASSETS_NORMAL_CLOSE_IN_PROGRESS',{reason:'WEB_SHUTDOWN_IN_PROGRESS'});return;}
   const expected='127.0.0.1:'+address.port;
   if(req.headers.host!==expected||req.headers.origin&&req.headers.origin!=='http://'+expected){fail(req,res,403,'WEB_CONTEXT_ASSETS_EXACT_LOCAL_ORIGIN_REQUIRED');return;}
   if(!(assessment?assessment.methods:['GET','HEAD']).includes(req.method)){fail(req,res,405,'WEB_CONTEXT_ASSETS_METHOD_REFUSED');return;}
   if(assessment){const task=source.replay(null).then(()=>proxyApiRequest(req,res,{...assessment,transports,agent,onTransportDone,isClosing:()=>closing})).catch(()=>fail(req,res,503,'WEB_CONTEXT_ASSETS_SOURCE_CUSTODY_UNAVAILABLE'));pending.add(task);task.finally(()=>pending.delete(task));return;}
   const asset=source.assets.get(route[0]),task=source.replay(route[0]).then(()=>{if(closing||res.destroyed||res.writableEnded)return;res.writeHead(200,{'Content-Type':asset.type,'Content-Length':asset.raw.length,'Cache-Control':'no-store','X-Content-Type-Options':'nosniff'});res.end(req.method==='HEAD'?undefined:asset.raw);}).catch(()=>fail(req,res,503,'WEB_CONTEXT_ASSETS_SOURCE_CUSTODY_UNAVAILABLE'));
   pending.add(task);task.finally(()=>pending.delete(task));
  });
  server.on('connection',socket=>{sockets.add(socket);socket.once('close',()=>sockets.delete(socket));if(closing)socket.destroy();});
  runtime={server,state:{state:'ready',legacy_delivery_started:false},close:()=>close??=(async()=>{
   closing=true;runtime.state.state='closing';
   const report=closeReport={schema_version:'mas-web-transport-close/1.0',status:'MAS_WEB_TRANSPORT_CLOSED',deadline_ms:deadlineMs,deadline_elapsed:false,read_transports_closed:0,protected_transports_detached:0,incoming_sockets_closed:0,protected_transport_results:[],protected_transport_results_omitted:0,owner_commands_cancelled:0,commands_replayed:0};
   const closed=new Promise((accept,reject)=>{if(!server.listening){accept();return;}server.close(error=>error?reject(error):accept());});
   statusController.abort();for(const transport of transports)if(transport.readOnly){report.read_transports_closed++;transport.close();}
   let timer;
   try{
    await Promise.race([Promise.all([closed,Promise.allSettled(pending)]),new Promise(accept=>{timer=setTimeout(()=>{
     report.deadline_elapsed=true;
     for(const transport of transports){if(transport.readOnly)report.read_transports_closed++;else report.protected_transports_detached++;transport.close();}
     report.incoming_sockets_closed=sockets.size;for(const socket of sockets)socket.destroy();agent.destroy();accept();
    },deadlineMs);})]);
   }finally{clearTimeout(timer);agent.destroy();await source.close();runtime.state.state='closed';runtime.state.transport_close=report;process.stdout.write(JSON.stringify(report)+'\n');}
   return report;
  })()};
  await new Promise((accept,reject)=>{server.once('error',reject);server.listen(options.port,'127.0.0.1',()=>{server.off('error',reject);accept();});});
  runtime.url='http://127.0.0.1:'+server.address().port+'/';
  return runtime;
 }catch(error){agent.destroy();statusController.abort();const cleanup=[];try{if(runtime)await runtime.close();}catch(closeError){cleanup.push(closeError);}try{await source.close();}catch(closeError){cleanup.push(closeError);}if(cleanup.length)throw new AggregateError([error,...cleanup],String(error)+'; normal close also failed',{cause:error});throw error;}
}
export async function main(args=process.argv.slice(2)){
 const qualificationStartedUtc=new Date().toISOString(),qualificationStartedMonotonicNs=process.hrtime.bigint();
 process.stdout.write(JSON.stringify({status:'MAS_WEB_CONTEXT_ASSETS_QUALIFICATION_BEGIN',pid:process.pid,utc:qualificationStartedUtc,monotonic_ns:qualificationStartedMonotonicNs.toString(),timing_scope:'same_web_process_self_report_not_native_birth_or_ready'})+'\n');
 const runtime=await startContextAssetsDisplay(parseRuntimeArguments(args));installNormalDisplayStop(runtime);
 const listeningReportedUtc=new Date().toISOString(),listeningElapsedNs=(process.hrtime.bigint()-qualificationStartedMonotonicNs).toString();
 process.stdout.write(JSON.stringify({status:'MAS_WEB_CONTEXT_ASSETS_DISPLAY_LISTENING',pid:process.pid,url:runtime.url,current_design_url:runtime.url+'model',historical_r4_source_unchanged:true,legacy_delivery_started:false,Store_opened:false,ENV_called:false,ECO_called:false,Start_B_started:false,startup_timing:{qualification_started_utc:qualificationStartedUtc,qualification_started_monotonic_ns:qualificationStartedMonotonicNs.toString(),listening_reported_utc:listeningReportedUtc,listening_elapsed_ns:listeningElapsedNs,timing_scope:'same_web_process_self_report_not_native_birth_or_ready'}})+'\n');return runtime;
}

if(process.argv[1]&&resolve(process.argv[1])===SELF)main().catch(error=>{process.stderr.write(String(error)+'\n');process.exitCode=1;});

const ownerStatusSchema='mas-owner-live-status/1.0';
const ownerStatusPort=port=>port===null||(Number.isSafeInteger(port)&&port>=1&&port<=65535);
export async function readMasRuntimeStatus(masStatusPort,{agent,signal}={}){
 if(masStatusPort===null)throw Error('MAS_OWNER_STATUS_NOT_CONFIGURED');
 if(!ownerStatusPort(masStatusPort))throw Error('MAS_OWNER_STATUS_PORT_REQUIRED');
 let upstream,timer;
 try{
  const raw=await new Promise((accept,reject)=>{
   // Numeric port only; this private HTTP transport never sends an Owner action.
   upstream=request({agent,hostname:'127.0.0.1',port:masStatusPort,path:'/status.json',method:'GET',signal,headers:{Accept:'application/json'}},response=>{
    if(response.statusCode!==200||!response.headers['content-type']?.startsWith('application/json')){response.destroy();reject(Error('MAS_OWNER_STATUS_RESPONSE_INVALID'));return;}
    const chunks=[];let size=0;
    response.on('data',chunk=>{size+=chunk.length;if(size>262144)upstream.destroy(Error('MAS_OWNER_STATUS_SUMMARY_TOO_LARGE'));else chunks.push(chunk);});
    response.on('error',reject);response.on('end',()=>accept(Buffer.concat(chunks)));
   });
   upstream.on('error',reject);timer=setTimeout(()=>upstream.destroy(Error('MAS_OWNER_STATUS_TIMEOUT')),1500);upstream.end();
  });
  const value=JSON.parse(raw.toString('utf8'));
  if(value.schema_version!==ownerStatusSchema||value.diagnostic_only!==true||value.fixture_only===true||value.whole_process_read_only!==false||value.scientific_execution!==false||value.formal_search_enabled!==false||value.request_triggers_owner_read!==false||!Number.isSafeInteger(value.revision)||value.revision<0||!['not_observed','owner_started','observed','owner_closed','unavailable'].includes(value.state))throw Error('MAS_OWNER_STATUS_CONTRACT_INVALID');
  return raw;
 }catch(error){
  if(/^MAS_OWNER_STATUS_/.test(error.message))throw error;
  throw Error(signal?.aborted?'WEB_CONTEXT_ASSETS_NORMAL_CLOSE_IN_PROGRESS':'MAS_OWNER_STATUS_CONNECTION_UNAVAILABLE');
 }finally{clearTimeout(timer);}
}

export function parseRuntimeArguments(args){
 if(args.length!==4||args[0]!=='--port'||args[1]!=='43808'||args[2]!=='--mas-status-port'||args[3]!=='44909')throw Error('WEB_CONTEXT_ASSETS_EXACT_WEB_ARGUMENTS_REQUIRED');
 return {port:43808,masStatusPort:44909};
}
