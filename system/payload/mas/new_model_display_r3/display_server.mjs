// Authored eight-role routing successor. Legacy routes retain their original parser and body limit.
// Add per-wall ECO assets/routes to the existing display server. The original
// frozen report, multiwall views and owner/API/Store lifetimes remain unchanged.
import {resolve,dirname,parse} from 'node:path';
import {fileURLToPath} from 'node:url';
import {lstat,open} from 'node:fs/promises';
import {request} from 'node:http';
import {startMultiwallDisplay} from '../new_model_display_r2/display_server.mjs';
import {parseRuntimeArguments} from '../../runtime-server.mjs';
import {installNormalDisplayStop} from '../../standalone_web_close_r2/normal_display_close.mjs';
import {projectAssessmentReadRoute} from './project-assessment-view.mjs';
import {autonomousRunProxyRoute,autonomousRunRequestGuard,parseAutonomousRunBody} from './legacy-autonomous-run-view.mjs';
import {agentRunProxyRoute,agentRunRequestGuard,parseAgentRunBody,AGENT_RUN_BODY_LIMIT} from './agent-run-model.mjs';
import {proxyAgentRunRequest} from './agent-run-http-proxy.mjs';
import {proxyBusinessRequest,materialPipelineProxyMethods} from '../../consumer_assets_r1/business-http-adapter.mjs';

const signature=s=>[s.dev,s.ino,s.size,s.mtimeNs,s.ctimeNs,s.nlink].join('|');
const assetRows=[['/model','model.html','text/html; charset=utf-8'],['/model.css','model.css','text/css; charset=utf-8'],['/model.mjs','model.mjs','text/javascript; charset=utf-8'],['/project-assessment-view.mjs','project-assessment-view.mjs','text/javascript; charset=utf-8'],['/autonomous-run-view.mjs','autonomous-run-view.mjs','text/javascript; charset=utf-8'],['/agent-run-model.mjs','agent-run-model.mjs','text/javascript; charset=utf-8'],['/agent-run-view.css','agent-run-view.css','text/css; charset=utf-8'],[null,'agent-run-http-proxy.mjs',null],[null,'legacy-autonomous-run-view.mjs',null],[null,'display_server.mjs',null],['/cost-view.mjs','cost-view.mjs','text/javascript; charset=utf-8'],['/model-multiwall-base.css','../new_model_display_r2/model.css','text/css; charset=utf-8']];
// Successor business resources are held here so inherited startup pins stay exact.
const consumerAssetRows=[
 ['/consumer-assets-r1/business-bootstrap.mjs','../../consumer_assets_r1/business-bootstrap.mjs','text/javascript; charset=utf-8'],
 ['/consumer-assets-r1/business-panel.mjs','../../consumer_assets_r1/standalone-business-panel.mjs','text/javascript; charset=utf-8'],
 ['/consumer-assets-r1/normal-business-panel.mjs','../../consumer_assets_r1/business-panel.mjs','text/javascript; charset=utf-8'],
 [null,'../../consumer_assets_r1/business-http-adapter.mjs','text/javascript; charset=utf-8'],
];
assetRows.push(...consumerAssetRows);
const LIMIT=16*1024*1024;
function fail(res,status,detail){if(res.headersSent){res.destroy();return;}const raw=Buffer.from(JSON.stringify({status:'unavailable',detail}));res.writeHead(status,{'Content-Type':'application/json; charset=utf-8','Content-Length':raw.length,'Cache-Control':'no-store'});res.end(raw);}
async function holdAssets(){
 const handles=[],states=[],assets=new Map();
 const noReparse=async path=>{for(let item=resolve(path);;item=dirname(item)){if((await lstat(item,{bigint:true})).isSymbolicLink())throw Error('MULTIWALL_ECO_VIEW_SOURCE_REPARSE_REFUSED');if(item===parse(item).root)break;}};
 const close=async()=>{const results=await Promise.allSettled(handles.splice(0).map(handle=>handle.close()));if(results.some(row=>row.status==='rejected'))throw Error('MULTIWALL_ECO_VIEW_SOURCE_CLOSE_FAILED');};
 const replay=async(path,handle,expected,raw)=>{await noReparse(path);const before=await handle.stat({bigint:true}),named=await lstat(path,{bigint:true});if(!named.isFile()||named.nlink!==1n||signature(before)!==expected||signature(named)!==expected)throw Error('MULTIWALL_ECO_VIEW_SOURCE_CHANGED');const bytes=Buffer.alloc(raw.length);let offset=0;while(offset<bytes.length){const next=await handle.read(bytes,offset,bytes.length-offset,offset);if(!next.bytesRead)throw Error('MULTIWALL_ECO_VIEW_SOURCE_EARLY_EOF');offset+=next.bytesRead;}if((await handle.read(Buffer.alloc(1),0,1,offset)).bytesRead||!bytes.equals(raw)||signature(await handle.stat({bigint:true}))!==expected||signature(await lstat(path,{bigint:true}))!==expected)throw Error('MULTIWALL_ECO_VIEW_SOURCE_CHANGED');await noReparse(path);};
 try{for(const [route,name,type] of assetRows){const path=fileURLToPath(new URL(name,import.meta.url));await noReparse(path);const handle=await open(path,'r');handles.push(handle);const before=await handle.stat({bigint:true}),raw=await handle.readFile();if(!before.isFile()||before.nlink!==1n)throw Error('MULTIWALL_ECO_VIEW_SINGLE_LINK_REQUIRED');await replay(path,handle,signature(before),raw);states.push([path,handle,signature(before),raw]);assets.set(route,{raw,type});}return {assets,close,replay:async()=>{for(const row of states)await replay(...row);}};}catch(error){await close();throw error;}
}
// Only explicitly listed consumer APIs use the successor adapter. All other
// requests keep the original handler chain, profile and fixed-source preflight.
export function consumerContextRoute(rawUrl){
 if(materialPipelineProxyMethods(rawUrl))return true;
 const path='/api/project-context-demo';
 if(typeof rawUrl!=='string'||rawUrl.split(/[?#]/)[0]!==path)return false;
 if(rawUrl!==path)throw Error('CONSUMER_DEMO_CONTEXT_CLOSED_ROUTE_REQUIRED');
 return true;
}
export function ecoProxyRoute(rawUrl){
 const path=rawUrl.split('?')[0];if(!['/api/current-design/eco','/api/current-design/eco/execute'].includes(path))return null;
 const parsed=new URL(rawUrl,'http://127.0.0.1:43808');if(parsed.hash)throw Error('MULTIWALL_ECO_VIEW_CLOSED_QUERY_REQUIRED');
 if(path.endsWith('/execute')){if(parsed.search)throw Error('MULTIWALL_ECO_VIEW_CLOSED_QUERY_REQUIRED');return {method:'POST',path};}
 const entries=[...parsed.searchParams];if(parsed.search.slice(1).split('&').length!==1||entries.length!==1||entries[0][0]!=='wall_unique_id'||!/^[A-Za-z0-9_.:-]{1,160}$/.test(entries[0][1]))throw Error('MULTIWALL_ECO_VIEW_CLOSED_QUERY_REQUIRED');
 return {method:'GET',path:path+'?wall_unique_id='+encodeURIComponent(entries[0][1])};
}
function proxy(req,res,route){
 if(req.method!==route.method){fail(res,405,'MULTIWALL_ECO_VIEW_METHOD_REFUSED');return;}
 let size=0;const chunks=[];
 const send=body=>new Promise(done=>{const observation=route.method==='GET'&&route.path==='/api/project-assessment/observation';
  const unavailable=detail=>{if(!res.destroyed&&!res.writableEnded)fail(res,503,detail);done();};
  const upstream=request({hostname:'127.0.0.1',port:44919,path:route.path,method:route.method,headers:{accept:'application/json',...(req.headers.origin?{origin:req.headers.origin}:{}),...(body?{'content-type':'application/json','content-length':body.length}:{})}},response=>{let bytes=0;const parts=[];response.on('data',chunk=>{bytes+=chunk.length;if(bytes>LIMIT){response.destroy();unavailable('MULTIWALL_ECO_VIEW_API_RESPONSE_TOO_LARGE');}else parts.push(chunk);});response.on('error',()=>unavailable('MULTIWALL_ECO_VIEW_API_RESPONSE_UNAVAILABLE'));response.on('end',()=>{if(bytes>LIMIT){done();return;}const raw=Buffer.concat(parts);if(!response.headers['content-type']?.startsWith('application/json')){unavailable('MULTIWALL_ECO_VIEW_API_JSON_REQUIRED');return;}if(!res.destroyed&&!res.writableEnded){res.writeHead(response.statusCode,{'Content-Type':'application/json; charset=utf-8','Content-Length':raw.length,'Cache-Control':'no-store','X-Content-Type-Options':'nosniff'});res.end(raw);}done();});});
  // Preserve this finite original observation through its reply, including a disconnected observer.
  if(!observation)upstream.setTimeout(route.method==='GET'?5000:185000,()=>upstream.destroy(Error('MULTIWALL_ECO_VIEW_API_TIMEOUT')));upstream.on('error',()=>unavailable('MULTIWALL_ECO_VIEW_API_UNAVAILABLE'));req.on('aborted',()=>{if(!observation)upstream.destroy();});upstream.end(body);
 });
 if(route.method==='GET')return send();
 const bodyLimit=route.agentRun?AGENT_RUN_BODY_LIMIT:2048,length=req.headers['content-length'];if(req.headers['content-type']?.split(';')[0].trim()!=='application/json'||req.headers['transfer-encoding']||!/^\d+$/.test(length??'')||Number(length)<1||Number(length)>bodyLimit){fail(res,422,'MULTIWALL_ECO_VIEW_BOUNDED_JSON_COMMAND_REQUIRED');return;}
 req.on('data',chunk=>{size+=chunk.length;if(size>bodyLimit)fail(res,413,'MULTIWALL_ECO_VIEW_COMMAND_TOO_LARGE');else chunks.push(chunk);});req.on('end',()=>{if(size>bodyLimit||res.writableEnded)return;if(size!==Number(length)){fail(res,422,'MULTIWALL_ECO_VIEW_COMMAND_LENGTH_MISMATCH');return;}const body=Buffer.concat(chunks);if(route.agentRun){try{parseAgentRunBody(body.toString('utf8'),route.operation);}catch(error){fail(res,422,error.message);return;}}else if(route.autonomousRun){try{parseAutonomousRunBody(body.toString('utf8'));}catch(error){fail(res,422,error.message);return;}}send(body);});req.on('error',()=>fail(res,422,'MULTIWALL_ECO_VIEW_COMMAND_READ_FAILED'));
}
export async function startMultiwallEcoDisplay(options={}){
 const assets=await holdAssets();assets.assets.set('/business-bootstrap.mjs',assets.assets.get('/consumer-assets-r1/business-bootstrap.mjs'));let runtime;
 try{runtime=await startMultiwallDisplay(options);const handlers=runtime.server.listeners('request');if(handlers.length!==1)throw Error('MULTIWALL_ECO_VIEW_ORIGINAL_HANDLER_REQUIRED');const original=handlers[0],pending=new Set();let closing=false;
  runtime.server.removeListener('request',original);runtime.server.on('request',(req,res)=>{let route,consumerContext;try{consumerContext=consumerContextRoute(req.url);route=agentRunProxyRoute(req.url)??autonomousRunProxyRoute(req.url)??projectAssessmentReadRoute(req.url)??ecoProxyRoute(req.url);}catch{fail(res,422,'MULTIWALL_ECO_VIEW_CLOSED_QUERY_REQUIRED');return;}const asset=assets.assets.get(req.url);if(!asset&&!route&&!consumerContext){original(req,res);return;}const expected='127.0.0.1:'+runtime.server.address().port;if(route?.agentRun){const denied=agentRunRequestGuard(req,expected,route);if(denied){fail(res,denied.status,denied.reason);return;}}else if(route?.autonomousRun){const denied=autonomousRunRequestGuard(req,expected);if(denied){fail(res,denied.status,denied.reason);return;}}if(req.headers.host!==expected||req.headers.origin&&req.headers.origin!=='http://'+expected){fail(res,403,'MULTIWALL_ECO_VIEW_EXACT_LOCAL_ORIGIN_REQUIRED');return;}if(closing){fail(res,503,'MULTIWALL_ECO_VIEW_NORMAL_CLOSE_IN_PROGRESS');return;}if(consumerContext){const task=assets.replay().then(()=>proxyBusinessRequest(req,res)).catch(()=>fail(res,503,'MULTIWALL_ECO_VIEW_SOURCE_CUSTODY_UNAVAILABLE'));pending.add(task);task.finally(()=>pending.delete(task));return;}if(route){if(route.agentRun){const task=assets.replay().then(()=>proxyAgentRunRequest(req,res,route,{expectedHost:expected})).catch(()=>fail(res,503,'MULTIWALL_ECO_VIEW_SOURCE_CUSTODY_UNAVAILABLE'));pending.add(task);task.finally(()=>pending.delete(task));}else if(route.path==='/api/project-assessment/observation'){const task=proxy(req,res,route);if(task){pending.add(task);task.finally(()=>pending.delete(task));}}else proxy(req,res,route);return;}if(!['GET','HEAD'].includes(req.method)){fail(res,405,'MULTIWALL_ECO_VIEW_ASSET_METHOD_REFUSED');return;}const task=assets.replay().then(()=>{res.writeHead(200,{'Content-Type':asset.type,'Content-Length':asset.raw.length,'Cache-Control':'no-store','X-Content-Type-Options':'nosniff'});res.end(req.method==='HEAD'?undefined:asset.raw);}).catch(()=>fail(res,503,'MULTIWALL_ECO_VIEW_SOURCE_CUSTODY_UNAVAILABLE'));pending.add(task);task.finally(()=>pending.delete(task));});
  const originalClose=runtime.close;let close;runtime.close=()=>close??=(async()=>{closing=true;await originalClose();await Promise.allSettled(pending);await assets.close();})();return runtime;
 }catch(error){if(runtime)await runtime.close();await assets.close();throw error;}
}
export async function main(args=process.argv.slice(2)){
 const runtime=await startMultiwallEcoDisplay(parseRuntimeArguments(args));installNormalDisplayStop(runtime);process.stdout.write(JSON.stringify({status:'MAS_MULTIWALL_ECO_DISPLAY_LISTENING',pid:process.pid,url:runtime.url,current_design_url:runtime.url+'model',Store_opened:false,ENV_called:false,ECO_called:false,Start_B_started:false})+'\n');return runtime;
}
if(process.argv[1]&&resolve(process.argv[1])===fileURLToPath(import.meta.url))main().catch(error=>{process.stderr.write(String(error)+'\n');process.exitCode=1;});
