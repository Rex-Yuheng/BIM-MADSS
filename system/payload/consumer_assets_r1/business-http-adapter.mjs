// Standard Node HTTP adapter; closed routes, no direct Store access.
// The explicit Start B route forwards input persistence to the sole owner.
// https://nodejs.org/api/http.html — https://github.com/nodejs/node
import {request} from 'node:http';
import {Transform} from 'node:stream';
import {lstat} from 'node:fs/promises';
import {fileURLToPath} from 'node:url';
import {retainedFiles} from '../../web/package/lifecycle-candidate-flow-r3/retained-files.mjs';

const ROUTES = new Map([
 ['/api/project-context', ['GET','POST']], ['/api/business-status', ['GET']],
 ['/api/project-context-demo', ['GET','POST']],
 ['/api/project-location-options', ['GET']],
 ['/api/component-heatmap-ranges', ['GET']],
 ['/api/path-b/current-freeze', ['GET']], ['/api/path-b/start', ['POST']],
 ['/api/business-run', ['POST']], ['/api/project-files', ['POST']],
 ['/api/eco-input-schema', ['GET']], ['/api/standard-interfaces', ['GET']],
 ['/api/explanation/prepare', ['POST']], ['/api/openapi.json', ['GET']],
 ['/api/project-files/metadata', ['PATCH']],
 ['/api/eco-project-input-schema', ['GET']], ['/api/eco-project-inputs', ['GET']],
 ['/api/eco-project-inputs/validate', ['POST']],
 ['/api/eco/status', ['GET']],
 ['/api/project-clients/binding', ['GET']], ['/api/project-clients/attach', ['POST']],
 ['/api/project-clients/detach', ['POST']],
]);
const signature = s => [s.dev,s.ino,s.size,s.mtimeNs,s.ctimeNs,s.nlink].join('|');

export function materialPipelineProxyMethods(url) {
 if(typeof url!=='string') return null;
 // The display router and proxy share this exact closed static route table.
 if(ROUTES.has(url))return ROUTES.get(url);
 if(/^\/api\/project-clients\/observe\?(?:client_id=[0-9a-f]{32}&connection_id=[0-9a-f]{32}&supervisor_session_id=[0-9a-f]{32})$/.test(url))return ['GET'];
 if(url==='/api/material-pipeline/lifecycle-cost/events') return ['GET','POST'];
 if(['/api/material-pipeline/lifecycle-cost/capabilities','/api/material-pipeline/lifecycle-cost/results'].includes(url)) return ['GET'];
 const lccOperation=/^\/api\/material-pipeline\/lifecycle-cost\/operations\/([^/?#]+)$/.exec(url);
 if(lccOperation){
  let id;try{id=decodeURIComponent(lccOperation[1]);}catch{return null;}
  return /^[A-Za-z0-9_:-]{1,200}$/.test(id)&&!['capabilities','events','calculate','recover','results','operations'].includes(id)?['GET']:null;
 }
 if(['/api/material-pipeline/lifecycle-cost/calculate','/api/material-pipeline/lifecycle-cost/recover'].includes(url)) return ['POST'];
 if(['/api/material-pipeline/data-packages','/api/material-pipeline/data-packages/recover'].includes(url)) return ['POST'];
 if(url==='/api/material-pipeline/data-packages/capabilities' ||
    /^\/api\/material-pipeline\/data-packages\/[A-Za-z0-9_-]{1,96}$/.test(url)) return ['GET'];
 if(url==='/api/material-pipeline/status' || /^\/api\/material-pipeline\/grain-intakes\/[0-9a-f]{64}$/.test(url) || /^\/api\/material-pipeline\/diagnostics\/[0-9a-f]{64}$/.test(url) ||
    /^\/api\/material-pipeline\/portable-preparations\/[0-9a-f]{64}$/.test(url) ||
    /^\/api\/optimization-runs\/mas-optimization-run%3Asha256%3A[0-9a-f]{64}(?:\/progress\/(?:0|[1-9][0-9]{0,8})\/(?:0|[1-9][0-9]{0,8}))?$/.test(url)) return ['GET'];
 if(['/api/material-pipeline/diagnostics/prepare','/api/material-pipeline/diagnostics/save','/api/material-pipeline/grain-intakes','/api/material-pipeline/grain-intakes/recover','/api/material-pipeline/portable-preparations','/api/material-pipeline/portable-preparations/verify-origin','/api/material-pipeline/portable-preparations/release','/api/optimization-runs'].includes(url)) return ['POST'];
 return null;
}

export async function prepareBusinessAssets(assets) {
 const held=retainedFiles(), signatures=new Map();
 try {
  for(const [route,name,type] of [
   ['/business-panel.mjs','web_paper_palette_r1/business-panel.mjs','text/javascript'],
   ['/consumer-assets-r1/business-panel.mjs','consumer_assets_r1/business-panel.mjs','text/javascript'],
   ['/consumer-assets-r1/business-bootstrap.mjs','consumer_assets_r1/business-bootstrap.mjs','text/javascript'],
   ['/business-panel.css','web_paper_palette_r1/business-panel.css','text/css'],
   ['/business-bootstrap.mjs','business-bootstrap.mjs','text/javascript'],
   ['/component-wall-preview.mjs','component-wall-preview.mjs','text/javascript'],
   ['/frozen-input-reference-view.mjs','frozen-input-reference-view.mjs','text/javascript'],
   ['/frozen-primary-view.mjs','frozen-primary-view.mjs','text/javascript'],
   ['/frozen-primary-client.mjs','web_paper_palette_r1/frozen-primary-client.mjs','text/javascript'],
   [null,'consumer_assets_r1/business-http-adapter.mjs','text/javascript'],
  ]) {
   const path=fileURLToPath(new URL('../'+name,import.meta.url));
   const raw=await held.read(path), state=await lstat(path,{bigint:true});
   signatures.set(path,signature(state));
   if(route) assets.set(route,{raw,type:type+'; charset=utf-8'});
  }
  return {close:()=>held.close(), revalidate:async()=>{
   for(const [path,expected] of signatures) {
    const state=await lstat(path,{bigint:true});
    if(!state.isFile()||state.isSymbolicLink()||state.nlink!==1n||signature(state)!==expected)
     throw Error('BUSINESS_SOURCE_CUSTODY_CHANGED');
   }
  }};
 } catch(error) { await held.close(); throw error; }
}

function fail(res,code,status=503) {
 if(res.headersSent) { res.destroy(); return; }
 const raw=Buffer.from(JSON.stringify({status:'unavailable',detail:code}));
 res.writeHead(status,{'Content-Type':'application/json; charset=utf-8',
  'Content-Length':raw.length,'Cache-Control':'no-store','X-Content-Type-Options':'nosniff'});
 res.end(raw);
}

export function proxyBusinessRequest(req,res) {
 if(!req.url?.startsWith('/api/')) return false;
 const methods=materialPipelineProxyMethods(req.url);
 if(!methods) { fail(res,'UNKNOWN_PROJECT_API_ROUTE',404); return true; }
 if(!methods.includes(req.method)) { fail(res,'PROJECT_API_METHOD_NOT_ALLOWED',405); return true; }
 const observing=req.url.startsWith('/api/project-clients/observe?');
 const headers={accept:observing?'text/event-stream':'application/json'};
 for(const name of ['content-type','content-length','origin']) if(req.headers[name]) headers[name]=req.headers[name];
 const upstream=request({hostname:'127.0.0.1',port:44919,
  path:req.url==='/api/openapi.json'?'/openapi.json':req.url,method:req.method,headers},response=>{
   const returned={'Cache-Control':'no-store','X-Content-Type-Options':'nosniff'};
   for(const name of ['content-type','content-length']) if(response.headers[name]) returned[name]=response.headers[name];
   res.writeHead(response.statusCode,returned);
   response.on('error',()=>fail(res,'PROJECT_API_RESPONSE_UNAVAILABLE'));
   // Finished request bodies do not signal a closed SSE consumer. Observe
   // the response socket too, so closing a tab reaches the API's finally path.
   res.on('close',()=>{if(!res.writableFinished){response.destroy();upstream.destroy();}});
   response.pipe(res);
  });
 upstream.setTimeout(60000,()=>upstream.destroy(Error('PROJECT_API_TIMEOUT')));
 upstream.on('error',error=>fail(res,error.message==='PROJECT_API_TIMEOUT'?error.message:'PROJECT_API_CONNECTION_UNAVAILABLE'));
 res.on('close',()=>{if(!res.writableFinished)upstream.destroy();});
 req.on('aborted',()=>upstream.destroy());
 let bytes=0;
 const limited=new Transform({transform(chunk,encoding,callback){
  bytes+=chunk.length;
  if(bytes>257*1024*1024) callback(Error('PROJECT_REQUEST_TOO_LARGE'));
  else callback(null,chunk);
 }});
 limited.on('error',()=>{ fail(res,'PROJECT_REQUEST_TOO_LARGE',413); upstream.destroy(); });
 req.pipe(limited).pipe(upstream);
 return true;
}
