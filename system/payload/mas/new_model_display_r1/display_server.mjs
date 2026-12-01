// New current-design view on the existing read-only project display server.
import {resolve,dirname,parse} from 'node:path';
import {fileURLToPath} from 'node:url';
import {lstat,open} from 'node:fs/promises';
import {request} from 'node:http';
import {startStandaloneDisplay} from '../../standalone_r1/display_server.mjs';
import {parseRuntimeArguments} from '../../runtime-server.mjs';
import {installNormalDisplayStop} from '../../standalone_web_close_r2/normal_display_close.mjs';

const signature=s=>[s.dev,s.ino,s.size,s.mtimeNs,s.ctimeNs,s.nlink].join('|');
const assetRows=[['/model','model.html','text/html; charset=utf-8'],['/model.css','model.css','text/css; charset=utf-8'],['/model.mjs','model.mjs','text/javascript; charset=utf-8']];
const apiRoutes=new Map([['/api/current-design','GET'],['/api/current-design/capture','POST'],['/api/current-design/execute','POST'],['/api/current-design/freeze','POST']]);
const LIMIT=16*1024*1024;

function fail(res,status,detail){if(res.headersSent){res.destroy();return;}const raw=Buffer.from(JSON.stringify({status:'unavailable',detail}));res.writeHead(status,{'Content-Type':'application/json; charset=utf-8','Content-Length':raw.length,'Cache-Control':'no-store'});res.end(raw);}

async function holdAssets(){
 const handles=[],states=[],assets=new Map();
 const noReparse=async path=>{for(let item=resolve(path);;item=dirname(item)){if((await lstat(item,{bigint:true})).isSymbolicLink())throw Error('CURRENT_VIEW_SOURCE_REPARSE_REFUSED');if(item===parse(item).root)break;}};
 const close=async()=>{const results=await Promise.allSettled(handles.splice(0).map(handle=>handle.close()));if(results.some(r=>r.status==='rejected'))throw Error('CURRENT_VIEW_SOURCE_CLOSE_FAILED');};
 const replay=async(path,handle,expected,raw)=>{await noReparse(path);const before=await handle.stat({bigint:true}),named=await lstat(path,{bigint:true});if(!named.isFile()||named.nlink!==1n||signature(before)!==expected||signature(named)!==expected)throw Error('CURRENT_VIEW_SOURCE_CHANGED');const bytes=Buffer.alloc(raw.length);let offset=0;while(offset<bytes.length){const next=await handle.read(bytes,offset,bytes.length-offset,offset);if(!next.bytesRead)throw Error('CURRENT_VIEW_SOURCE_EARLY_EOF');offset+=next.bytesRead;}const eof=await handle.read(Buffer.alloc(1),0,1,offset);if(eof.bytesRead||!bytes.equals(raw)||signature(await handle.stat({bigint:true}))!==expected||signature(await lstat(path,{bigint:true}))!==expected)throw Error('CURRENT_VIEW_SOURCE_CHANGED');await noReparse(path);};
 try{for(const [route,name,type] of assetRows){const path=fileURLToPath(new URL(name,import.meta.url));await noReparse(path);const handle=await open(path,'r');handles.push(handle);const before=await handle.stat({bigint:true}),raw=await handle.readFile();if(!before.isFile()||before.nlink!==1n)throw Error('CURRENT_VIEW_SINGLE_LINK_REQUIRED');await replay(path,handle,signature(before),raw);states.push([path,handle,signature(before),raw]);assets.set(route,{raw,type});}return {assets,close,replay:async()=>{for(const state of states)await replay(...state);}};}catch(error){await close();throw error;}
}

function proxy(req,res){
 const method=apiRoutes.get(req.url);if(req.method!==method){fail(res,405,'CURRENT_VIEW_API_METHOD_REFUSED');return;}
 let length=0;const headers={accept:'application/json'};
 if(method==='POST'){const text=req.headers['content-length'];if(req.headers['transfer-encoding']||!text||!/^\d+$/.test(text)||Number(text)<1||Number(text)>LIMIT||req.headers['content-type']?.split(';')[0].trim()!=='application/json'){fail(res,422,'CURRENT_VIEW_BOUNDED_JSON_REQUIRED');return;}length=Number(text);headers['content-type']='application/json';headers['content-length']=text;}
 if(req.headers.origin)headers.origin=req.headers.origin;
 const upstream=request({hostname:'127.0.0.1',port:44919,path:req.url,method,headers},response=>{const returned={'Cache-Control':'no-store','X-Content-Type-Options':'nosniff'};for(const name of ['content-type','content-length'])if(response.headers[name])returned[name]=response.headers[name];res.writeHead(response.statusCode,returned);response.on('error',()=>fail(res,503,'CURRENT_VIEW_API_RESPONSE_UNAVAILABLE'));response.pipe(res);});
 upstream.setTimeout(method==='GET'?5000:185000,()=>upstream.destroy(Error('CURRENT_VIEW_API_TIMEOUT')));upstream.on('error',()=>fail(res,503,'CURRENT_VIEW_API_UNAVAILABLE'));req.on('aborted',()=>upstream.destroy());
 if(method==='GET'){upstream.end();return;}let received=0;req.on('data',chunk=>{received+=chunk.length;if(received>length||received>LIMIT){fail(res,413,'CURRENT_VIEW_CAPTURE_TOO_LARGE');upstream.destroy();}else upstream.write(chunk);});req.on('end',()=>upstream.end());
}

export async function startCurrentDesignDisplay(options={}){
 const assets=await holdAssets();let runtime;
 try{runtime=await startStandaloneDisplay(options);const handlers=runtime.server.listeners('request');if(handlers.length!==1)throw Error('CURRENT_VIEW_ORIGINAL_HANDLER_REQUIRED');const original=handlers[0];runtime.server.removeListener('request',original);runtime.server.on('request',(req,res)=>{const asset=assets.assets.get(req.url);if(!asset&&!apiRoutes.has(req.url)){original(req,res);return;}const expected='127.0.0.1:'+runtime.server.address().port;if(req.headers.host!==expected||req.headers.origin&&req.headers.origin!=='http://'+expected){fail(res,403,'CURRENT_VIEW_EXACT_LOCAL_ORIGIN_REQUIRED');return;}if(apiRoutes.has(req.url)){proxy(req,res);return;}if(!['GET','HEAD'].includes(req.method)){fail(res,405,'CURRENT_VIEW_ASSET_METHOD_REFUSED');return;}assets.replay().then(()=>{res.writeHead(200,{'Content-Type':asset.type,'Content-Length':asset.raw.length,'Cache-Control':'no-store','X-Content-Type-Options':'nosniff'});res.end(req.method==='HEAD'?undefined:asset.raw);}).catch(()=>fail(res,503,'CURRENT_VIEW_SOURCE_CUSTODY_UNAVAILABLE'));});const close=runtime.close;let closing;runtime.close=()=>closing??=(async()=>{await close();await assets.close();})();return runtime;}catch(error){if(runtime)await runtime.close();await assets.close();throw error;}
}

export async function main(args=process.argv.slice(2)){
 const runtime=await startCurrentDesignDisplay(parseRuntimeArguments(args));installNormalDisplayStop(runtime);process.stdout.write(JSON.stringify({status:'MAS_CURRENT_DESIGN_DISPLAY_LISTENING',pid:process.pid,url:runtime.url,current_design_url:runtime.url+'model',Store_opened:false,ENV_called:false,ECO_called:false,Start_B_started:false})+'\n');return runtime;
}

if(process.argv[1]&&resolve(process.argv[1])===fileURLToPath(import.meta.url))main().catch(error=>{process.stderr.write(String(error)+'\n');process.exitCode=1;});
