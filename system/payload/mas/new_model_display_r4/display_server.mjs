// Add one bounded, read-only observation proxy to the unchanged r3 handler.
import {resolve,dirname,parse} from 'node:path';
import {fileURLToPath} from 'node:url';
import {lstat,open} from 'node:fs/promises';
import {createHash} from 'node:crypto';
import {execFile} from 'node:child_process';
import {request} from 'node:http';
import {startMultiwallEcoDisplay} from '../new_model_display_r3/display_server.mjs';
import {projectAssessmentReadRoute} from '../new_model_display_r3/project-assessment-view.mjs';
import {parseRuntimeArguments} from '../../runtime-server.mjs';
import {installNormalDisplayStop} from '../../standalone_web_close_r2/normal_display_close.mjs';

const SELF=fileURLToPath(import.meta.url);
const SELF_RELATIVE='.bounded/mas_product_integrated_closure_r1/product_runtime_r1/mas/new_model_display_r4/display_server.mjs';
const ENDPOINT='/api/project-assessment/observation',LIMIT=16*1024*1024,TIMEOUT=60000;
const signature=s=>[s.dev,s.ino,s.size,s.mtimeNs,s.ctimeNs,s.nlink].join('|');
function fail(res,status,detail){if(res.headersSent){res.destroy();return;}const raw=Buffer.from(JSON.stringify({status:'unavailable',detail}));res.writeHead(status,{'Content-Type':'application/json; charset=utf-8','Content-Length':raw.length,'Cache-Control':'no-store'});res.end(raw);}

async function qualifySource(){
 const python=fileURLToPath(new URL('../../standalone_runtime_r1/venv/Scripts/python.exe',import.meta.url));
 const gate=fileURLToPath(new URL('../observation_proxy_extension_r2/admission.py',import.meta.url));
 const raw=await new Promise((accept,reject)=>execFile(python,['-I','-B','-X','utf8',gate],{windowsHide:true,timeout:120000,maxBuffer:65536,encoding:'utf8'},(error,stdout)=>error?reject(error):accept(stdout)));
 const value=JSON.parse(raw);
 if(value.status!=='qualified_root_bound'||value.fixture_only!==false||value.read_only!==true||
    value.route?.method!=='GET'||value.route?.path!==ENDPOINT||value.timeout_ms!==TIMEOUT||
    value.response_limit_bytes!==LIMIT||value.retained_context_unchanged!==true||
    !Array.isArray(value.source_files))throw Error('OBSERVATION_EXTENSION_EXACT_ROOT_SOURCE_QUALIFICATION_REQUIRED');
 return value;
}

async function holdSelf(receipt){
 const reference=receipt.source_files.filter(row=>row.relative_path===SELF_RELATIVE);
 if(reference.length!==1)throw Error('OBSERVATION_EXTENSION_SELF_NOT_ROOT_BOUND');
 const expected=reference[0],noReparse=async()=>{for(let item=resolve(SELF);;item=dirname(item)){if((await lstat(item,{bigint:true})).isSymbolicLink())throw Error('OBSERVATION_EXTENSION_SOURCE_REPARSE_REFUSED');if(item===parse(item).root)break;}};
 await noReparse();const handle=await open(SELF,'r');let closed=false;
 const close=async()=>{if(!closed){closed=true;await handle.close();}};
 try{
  const before=await handle.stat({bigint:true}),raw=await handle.readFile(),stamp=signature(before);
  if(!before.isFile()||before.nlink!==1n||raw.length!==expected.bytes||createHash('sha256').update(raw).digest('hex')!==expected.sha256)throw Error('OBSERVATION_EXTENSION_ROOT_SOURCE_PIN_DRIFT');
  const replay=async()=>{await noReparse();const held=await handle.stat({bigint:true}),named=await lstat(SELF,{bigint:true});if(!named.isFile()||named.nlink!==1n||signature(held)!==stamp||signature(named)!==stamp)throw Error('OBSERVATION_EXTENSION_SOURCE_CUSTODY_CHANGED');const bytes=Buffer.alloc(raw.length);let offset=0;while(offset<bytes.length){const next=await handle.read(bytes,offset,bytes.length-offset,offset);if(!next.bytesRead)throw Error('OBSERVATION_EXTENSION_SOURCE_EARLY_EOF');offset+=next.bytesRead;}if((await handle.read(Buffer.alloc(1),0,1,offset)).bytesRead||!bytes.equals(raw)||signature(await handle.stat({bigint:true}))!==stamp||signature(await lstat(SELF,{bigint:true}))!==stamp)throw Error('OBSERVATION_EXTENSION_SOURCE_CUSTODY_CHANGED');await noReparse();};
  await replay();return {replay,close};
 }catch(error){await close();throw error;}
}

function proxyObservation(req,res){
 return new Promise(done=>{
  let settled=false;
  const finish=()=>{if(!settled){settled=true;done();}};
  const refuse=(status,detail)=>{if(settled)return;fail(res,status,detail);finish();};
  const upstream=request({hostname:'127.0.0.1',port:44919,path:ENDPOINT,method:'GET',headers:{accept:'application/json',...(req.headers.origin?{origin:req.headers.origin}:{})}},response=>{
   let bytes=0;const parts=[];
   response.on('data',chunk=>{if(settled)return;bytes+=chunk.length;if(bytes>LIMIT){refuse(503,'MULTIWALL_ECO_VIEW_API_RESPONSE_TOO_LARGE');response.destroy();}else parts.push(chunk);});
   response.on('error',()=>refuse(503,'MULTIWALL_ECO_VIEW_API_RESPONSE_UNAVAILABLE'));
   response.on('end',()=>{
    if(settled)return;
    if(!response.headers['content-type']?.startsWith('application/json')){refuse(503,'MULTIWALL_ECO_VIEW_API_JSON_REQUIRED');return;}
    const raw=Buffer.concat(parts);
    res.writeHead(response.statusCode,{'Content-Type':'application/json; charset=utf-8','Content-Length':raw.length,'Cache-Control':'no-store','X-Content-Type-Options':'nosniff'});res.end(raw);finish();
   });
  });
  upstream.setTimeout(TIMEOUT,()=>upstream.destroy(Error('MULTIWALL_ECO_VIEW_API_TIMEOUT')));
  upstream.on('error',()=>refuse(503,'MULTIWALL_ECO_VIEW_API_UNAVAILABLE'));
  req.on('aborted',()=>{finish();upstream.destroy();});
  upstream.end();
 });
}

export async function startObservationDisplay(options={}){
 if(!options||options.port!==43808||options.masStatusPort!==44909||
    Object.keys(options).some(key=>!['port','masStatusPort'].includes(key)))throw Error('OBSERVATION_EXTENSION_EXACT_ROOT_WEB_ARGUMENTS_REQUIRED');
 const receipt=await qualifySource(),source=await holdSelf(receipt);let runtime;
 try{
  runtime=await startMultiwallEcoDisplay(options);
  const handlers=runtime.server.listeners('request');
  if(handlers.length!==1)throw Error('OBSERVATION_EXTENSION_ORIGINAL_HANDLER_REQUIRED');
  const original=handlers[0],pending=new Set();let closing=false;
  runtime.server.removeListener('request',original);
  runtime.server.on('request',(req,res)=>{
   if(closing||runtime.server.address()===null){fail(res,503,'MULTIWALL_ECO_VIEW_NORMAL_CLOSE_IN_PROGRESS');return;}
   let route;try{route=projectAssessmentReadRoute(req.url);}catch{fail(res,422,'MULTIWALL_ECO_VIEW_CLOSED_QUERY_REQUIRED');return;}
   if(!route){original(req,res);return;}
   const expected='127.0.0.1:'+runtime.server.address().port;
   if(req.headers.host!==expected||req.headers.origin&&req.headers.origin!=='http://'+expected){fail(res,403,'MULTIWALL_ECO_VIEW_EXACT_LOCAL_ORIGIN_REQUIRED');return;}
   if(closing){fail(res,503,'MULTIWALL_ECO_VIEW_NORMAL_CLOSE_IN_PROGRESS');return;}
   if(req.method!=='GET'){fail(res,405,'MULTIWALL_ECO_VIEW_METHOD_REFUSED');return;}
   const task=source.replay().then(()=>proxyObservation(req,res)).catch(()=>fail(res,503,'MULTIWALL_ECO_VIEW_SOURCE_CUSTODY_UNAVAILABLE'));
   pending.add(task);task.finally(()=>pending.delete(task));
  });
  const originalClose=runtime.close;let close;
  runtime.close=()=>close??=(async()=>{closing=true;try{await originalClose();await Promise.allSettled(pending);}finally{await source.close();}})();
  return runtime;
 }catch(error){try{if(runtime)await runtime.close();}finally{await source.close();}throw error;}
}

export async function main(args=process.argv.slice(2)){
 const runtime=await startObservationDisplay(parseRuntimeArguments(args));installNormalDisplayStop(runtime);
 process.stdout.write(JSON.stringify({status:'MAS_OBSERVATION_EXTENSION_DISPLAY_LISTENING',pid:process.pid,url:runtime.url,current_design_url:runtime.url+'model',observation_timeout_ms:TIMEOUT,Store_opened:false,ENV_called:false,ECO_called:false,Start_B_started:false})+'\n');return runtime;
}
if(process.argv[1]&&resolve(process.argv[1])===SELF)main().catch(error=>{process.stderr.write(String(error)+'\n');process.exitCode=1;});
