// Three-wall assets on the SAME existing display server. Original /, status,
// proxy, custody, API and normal-stdin lifetime remain owned by r1.
import {resolve,dirname,parse} from 'node:path';
import {fileURLToPath} from 'node:url';
import {lstat,open} from 'node:fs/promises';
import {request} from 'node:http';
import {startCurrentDesignDisplay} from '../new_model_display_r1/display_server.mjs';
import {parseRuntimeArguments} from '../../runtime-server.mjs';
import {installNormalDisplayStop} from '../../standalone_web_close_r2/normal_display_close.mjs';

const signature=s=>[s.dev,s.ino,s.size,s.mtimeNs,s.ctimeNs,s.nlink].join('|');
const assetRows=[['/model','model.html','text/html; charset=utf-8'],['/model.css','model.css','text/css; charset=utf-8'],['/model.mjs','model.mjs','text/javascript; charset=utf-8'],['/model-base.css','../new_model_display_r1/model.css','text/css; charset=utf-8']];
function fail(res,status,detail){if(res.headersSent){res.destroy();return;}const raw=Buffer.from(JSON.stringify({status:'unavailable',detail}));res.writeHead(status,{'Content-Type':'application/json; charset=utf-8','Content-Length':raw.length,'Cache-Control':'no-store'});res.end(raw);}
async function holdAssets(){
 const handles=[],states=[],assets=new Map();
 const noReparse=async path=>{for(let item=resolve(path);;item=dirname(item)){if((await lstat(item,{bigint:true})).isSymbolicLink())throw Error('MULTIWALL_VIEW_SOURCE_REPARSE_REFUSED');if(item===parse(item).root)break;}};
 const close=async()=>{const results=await Promise.allSettled(handles.splice(0).map(handle=>handle.close()));if(results.some(row=>row.status==='rejected'))throw Error('MULTIWALL_VIEW_SOURCE_CLOSE_FAILED');};
 const replay=async(path,handle,expected,raw)=>{await noReparse(path);const before=await handle.stat({bigint:true}),named=await lstat(path,{bigint:true});if(!named.isFile()||named.nlink!==1n||signature(before)!==expected||signature(named)!==expected)throw Error('MULTIWALL_VIEW_SOURCE_CHANGED');const bytes=Buffer.alloc(raw.length);let offset=0;while(offset<bytes.length){const next=await handle.read(bytes,offset,bytes.length-offset,offset);if(!next.bytesRead)throw Error('MULTIWALL_VIEW_SOURCE_EARLY_EOF');offset+=next.bytesRead;}if((await handle.read(Buffer.alloc(1),0,1,offset)).bytesRead||!bytes.equals(raw)||signature(await handle.stat({bigint:true}))!==expected||signature(await lstat(path,{bigint:true}))!==expected)throw Error('MULTIWALL_VIEW_SOURCE_CHANGED');await noReparse(path);};
 try{for(const [route,name,type] of assetRows){const path=fileURLToPath(new URL(name,import.meta.url));await noReparse(path);const handle=await open(path,'r');handles.push(handle);const before=await handle.stat({bigint:true}),raw=await handle.readFile();if(!before.isFile()||before.nlink!==1n)throw Error('MULTIWALL_VIEW_SINGLE_LINK_REQUIRED');await replay(path,handle,signature(before),raw);states.push([path,handle,signature(before),raw]);assets.set(route,{raw,type});}return {assets,close,replay:async()=>{for(const row of states)await replay(...row);}};}catch(error){await close();throw error;}
}
export function readProxyPath(rawUrl){
 const path=rawUrl.split('?')[0];if(!['/api/current-design','/api/current-design/collection'].includes(path))return null;
 const parsed=new URL(rawUrl,'http://127.0.0.1:43808');if(parsed.hash)throw Error('MULTIWALL_VIEW_CLOSED_READ_QUERY_REQUIRED');
 if(!parsed.search)return path;
 const entries=[...parsed.searchParams];if(path!=='/api/current-design'||parsed.search.slice(1).split('&').length!==1||entries.length!==1||entries[0][0]!=='wall_unique_id'||!/^[A-Za-z0-9_.:-]{1,160}$/.test(entries[0][1]))throw Error('MULTIWALL_VIEW_CLOSED_READ_QUERY_REQUIRED');
 return path+'?wall_unique_id='+encodeURIComponent(entries[0][1]);
}
function readProxy(req,res,path){
 if(req.method!=='GET'){fail(res,405,'MULTIWALL_VIEW_COLLECTION_READ_ONLY');return;}
 const upstream=request({hostname:'127.0.0.1',port:44919,path,method:'GET',headers:{accept:'application/json',...(req.headers.origin?{origin:req.headers.origin}:{})}},response=>{const headers={'Cache-Control':'no-store','X-Content-Type-Options':'nosniff'};for(const name of ['content-type','content-length'])if(response.headers[name])headers[name]=response.headers[name];res.writeHead(response.statusCode,headers);response.on('error',()=>fail(res,503,'MULTIWALL_VIEW_API_RESPONSE_UNAVAILABLE'));response.pipe(res);});
 upstream.setTimeout(5000,()=>upstream.destroy(Error('MULTIWALL_VIEW_API_TIMEOUT')));upstream.on('error',()=>fail(res,503,'MULTIWALL_VIEW_API_UNAVAILABLE'));req.on('aborted',()=>upstream.destroy());upstream.end();
}
export async function startMultiwallDisplay(options={}){
 const assets=await holdAssets();let runtime;
 try{runtime=await startCurrentDesignDisplay(options);const handlers=runtime.server.listeners('request');if(handlers.length!==1)throw Error('MULTIWALL_VIEW_ORIGINAL_HANDLER_REQUIRED');const original=handlers[0],pending=new Set();let closing=false;
  runtime.server.removeListener('request',original);runtime.server.on('request',(req,res)=>{let readPath;try{readPath=readProxyPath(req.url);}catch{fail(res,422,'MULTIWALL_VIEW_CLOSED_READ_QUERY_REQUIRED');return;}const asset=assets.assets.get(req.url);if(!asset&&!readPath){original(req,res);return;}const expected='127.0.0.1:'+runtime.server.address().port;if(req.headers.host!==expected||req.headers.origin&&req.headers.origin!=='http://'+expected){fail(res,403,'MULTIWALL_VIEW_EXACT_LOCAL_ORIGIN_REQUIRED');return;}if(closing){fail(res,503,'MULTIWALL_VIEW_NORMAL_CLOSE_IN_PROGRESS');return;}if(readPath){readProxy(req,res,readPath);return;}if(!['GET','HEAD'].includes(req.method)){fail(res,405,'MULTIWALL_VIEW_ASSET_METHOD_REFUSED');return;}const task=assets.replay().then(()=>{res.writeHead(200,{'Content-Type':asset.type,'Content-Length':asset.raw.length,'Cache-Control':'no-store','X-Content-Type-Options':'nosniff'});res.end(req.method==='HEAD'?undefined:asset.raw);}).catch(()=>fail(res,503,'MULTIWALL_VIEW_SOURCE_CUSTODY_UNAVAILABLE'));pending.add(task);task.finally(()=>pending.delete(task));});
  const originalClose=runtime.close;let close;runtime.close=()=>close??=(async()=>{closing=true;await originalClose();await Promise.allSettled(pending);await assets.close();})();return runtime;
 }catch(error){if(runtime)await runtime.close();await assets.close();throw error;}
}
export async function main(args=process.argv.slice(2)){
 const runtime=await startMultiwallDisplay(parseRuntimeArguments(args));installNormalDisplayStop(runtime);process.stdout.write(JSON.stringify({status:'MAS_MULTIWALL_DISPLAY_LISTENING',pid:process.pid,url:runtime.url,current_design_url:runtime.url+'model',Store_opened:false,ENV_called:false,ECO_called:false,Start_B_started:false})+'\n');return runtime;
}
if(process.argv[1]&&resolve(process.argv[1])===fileURLToPath(import.meta.url))main().catch(error=>{process.stderr.write(String(error)+'\n');process.exitCode=1;});
