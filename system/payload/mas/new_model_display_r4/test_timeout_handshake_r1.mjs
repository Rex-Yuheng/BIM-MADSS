// TEST_ONLY: exact proxy/handshake function bodies, with subprocess and HTTP
// replaced by explicit in-memory doubles. No server, socket, timer wait or
// genuine Root qualification is created. Optional argv[2] selects old Source.
import {readFileSync} from 'node:fs';
import {fileURLToPath} from 'node:url';
import {EventEmitter} from 'node:events';
import vm from 'node:vm';
import assert from 'node:assert/strict';

const sourcePath=process.argv[2]??fileURLToPath(new URL('./display_server.mjs',import.meta.url));
const source=readFileSync(sourcePath,'utf8');
const constants=source.match(/^const ENDPOINT=.*;$/m)?.[0];
const qualification=source.match(/^async function qualifySource\(\)\{[\s\S]*?^\}/m)?.[0];
const proxy=source.match(/^function proxyObservation\(req,res\)\{[\s\S]*?^\}/m)?.[0];
const failure=source.match(/^function fail\(res,status,detail\)\{.*$/m)?.[0];
assert(constants&&qualification&&proxy&&failure,'exact function seams required');
const receipt=()=>({status:'qualified_root_bound',fixture_only:false,read_only:true,
  route:{method:'GET',path:'/api/project-assessment/observation'},timeout_ms:60000,
  response_limit_bytes:16*1024*1024,retained_context_unchanged:true,source_files:[]});

function fixture(value,{oversized=false,timeout=false}={}){
 const calls={subprocesses:0,request_options:null,timeout_ms:null,timeout_callback:null};
 const sandbox={URL,Buffer,Error,Promise,fileURLToPath,
  SOURCE_URL:new URL('./display_server.mjs',import.meta.url).href,
  execFile(_path,_args,_options,callback){calls.subprocesses++;queueMicrotask(()=>callback(null,JSON.stringify(value)));},
  request(options,callback){
   calls.request_options=options;
   const upstream=new EventEmitter();
   upstream.setTimeout=(milliseconds,fn)=>{calls.timeout_ms=milliseconds;calls.timeout_callback=fn;};
   upstream.destroy=error=>upstream.emit('error',error);
   upstream.end=()=>queueMicrotask(()=>{
    if(timeout){calls.timeout_callback();return;}
    const response=new EventEmitter();response.headers={'content-type':'application/json'};response.statusCode=200;
    response.destroy=()=>{calls.response_destroyed=true;};callback(response);
    response.emit('data',oversized?Buffer.alloc(16*1024*1024+1):Buffer.from('{"TEST_ONLY":"unchanged body"}'));
    response.emit('end');
   });
   return upstream;
  }};
 vm.createContext(sandbox);
 // Only import.meta's URL binding is substituted; both actual function bodies
 // and the actual timeout/limit constants are otherwise compiled unchanged.
 vm.runInContext(constants+'\n'+failure+'\n'+qualification.replaceAll('import.meta.url','SOURCE_URL')+'\n'+proxy+
  '\nthis.qualify=qualifySource;this.proxy=proxyObservation;',sandbox,{filename:sourcePath});
 return {sandbox,calls};
}

const handshakeOnly=process.argv.includes('--handshake-only');
const checks=[];
async function check(name,fn){
 try{await fn();checks.push({name,status:'PASS'});}
 catch(error){checks.push({name,status:'FAIL',reason:String(error)});}
}
await check('new60s_receipt_is_accepted',async()=>{
 const f=fixture(receipt());const value=await f.sandbox.qualify();assert.equal(value.timeout_ms,60000);assert.equal(f.calls.subprocesses,1);
});
await check('old30s_receipt_is_refused',async()=>{
 const f=fixture({...receipt(),timeout_ms:30000});await assert.rejects(()=>f.sandbox.qualify(),/EXACT_ROOT_SOURCE_QUALIFICATION_REQUIRED/);
});
for(const [name,changed] of [
 ['over16MiB',{response_limit_bytes:16*1024*1024+1}],['POST',{route:{method:'POST',path:'/api/project-assessment/observation'}}],
 ['not_readonly',{read_only:false}],['other_path',{route:{method:'GET',path:'/api/project-assessment/other'}}]
])await check('handshake_refuses_'+name,async()=>{
 const f=fixture({...receipt(),...changed});await assert.rejects(()=>f.sandbox.qualify(),/EXACT_ROOT_SOURCE_QUALIFICATION_REQUIRED/);
});
function response(){
 const res={headersSent:false,status:null,raw:null};
 res.writeHead=(status,headers)=>{res.headersSent=true;res.status=status;res.headers=headers;};
 res.end=raw=>{res.raw=raw;};res.destroy=()=>{res.destroyed=true;};return res;
}
if(!handshakeOnly){
await check('actual_proxy_installs60s_bounded_GET_and_preserves_body',async()=>{
 const f=fixture(receipt());const res=response(),req=new EventEmitter();req.headers={origin:'http://127.0.0.1:43808'};
 await f.sandbox.proxy(req,res);assert.equal(f.calls.timeout_ms,60000);assert.equal(f.calls.request_options.method,'GET');
 assert.equal(f.calls.request_options.hostname,'127.0.0.1');assert.equal(f.calls.request_options.port,44919);
 assert.equal(f.calls.request_options.path,'/api/project-assessment/observation');
 assert.equal(f.calls.request_options.headers.origin,req.headers.origin);assert.equal(res.status,200);
 assert.equal(res.raw.toString(),'{"TEST_ONLY":"unchanged body"}');
});
await check('actual_proxy_still_refuses_response_over16MiB',async()=>{
 const f=fixture(receipt(),{oversized:true});const res=response(),req=new EventEmitter();req.headers={};
 await f.sandbox.proxy(req,res);assert.equal(res.status,503);
 assert.equal(JSON.parse(res.raw).detail,'MULTIWALL_ECO_VIEW_API_RESPONSE_TOO_LARGE');assert.equal(f.calls.response_destroyed,true);
});
await check('actual_proxy_timeout_still_terminates_with_unavailable',async()=>{
 const f=fixture(receipt(),{timeout:true});const res=response(),req=new EventEmitter();req.headers={};
 await f.sandbox.proxy(req,res);assert.equal(f.calls.timeout_ms,60000);assert.equal(res.status,503);
 assert.equal(JSON.parse(res.raw).detail,'MULTIWALL_ECO_VIEW_API_UNAVAILABLE');
});
}
console.log(JSON.stringify({handshake_only:handshakeOnly,schema_version:'mas-observation-timeout-node-fixture/1.0',
 status:checks.every(c=>c.status==='PASS')?'PASS':'FAILURE_PRESERVED',source_path:sourcePath,
 checks,fixture_only:true,actual_subprocesses:0,actual_HTTP_sockets:0,Root_qualification_created:false,
 old_tests_or_science_repeated:0},null,2));
process.exitCode=checks.every(c=>c.status==='PASS')?0:2;
