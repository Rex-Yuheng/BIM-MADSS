// Standard Node HTTP adapter; closed routes, no direct Store access.
// The explicit Start B route forwards input persistence to the sole owner.
// https://nodejs.org/api/http.html — https://github.com/nodejs/node
import {request} from 'node:http';
import {Transform} from 'node:stream';
import {lstat} from 'node:fs/promises';
import {fileURLToPath} from 'node:url';
import {retainedFiles} from '../web/package/lifecycle-candidate-flow-r3/retained-files.mjs';

const ROUTES = new Map([
 ['/api/project-context', ['GET','POST']], ['/api/business-status', ['GET']],
 ['/api/component-heatmap-ranges', ['GET']],
 ['/api/path-b/current-freeze', ['GET']], ['/api/path-b/start', ['POST']],
 ['/api/business-run', ['POST']], ['/api/project-files', ['POST']],
 ['/api/eco-input-schema', ['GET']], ['/api/standard-interfaces', ['GET']],
 ['/api/explanation/prepare', ['POST']], ['/api/openapi.json', ['GET']],
 ['/api/project-files/metadata', ['PATCH']],
 ['/api/eco-project-input-schema', ['GET']], ['/api/eco-project-inputs', ['GET']],
 ['/api/eco-project-inputs/validate', ['POST']],
 ['/api/eco/status', ['GET']],
]);
const signature = s => [s.dev,s.ino,s.size,s.mtimeNs,s.ctimeNs,s.nlink].join('|');

export async function prepareBusinessAssets(assets) {
 const held=retainedFiles(), signatures=new Map();
 try {
  for(const [route,name,type] of [
   ['/business-panel.mjs','web_paper_palette_r1/business-panel.mjs','text/javascript'],
   ['/business-panel.css','web_paper_palette_r1/business-panel.css','text/css'],
   ['/business-bootstrap.mjs','business-bootstrap.mjs','text/javascript'],
   ['/component-wall-preview.mjs','component-wall-preview.mjs','text/javascript'],
   ['/frozen-input-reference-view.mjs','frozen-input-reference-view.mjs','text/javascript'],
   ['/frozen-primary-view.mjs','frozen-primary-view.mjs','text/javascript'],
   ['/frozen-primary-client.mjs','web_paper_palette_r1/frozen-primary-client.mjs','text/javascript'],
   [null,'business-http-adapter.mjs','text/javascript'],
  ]) {
   const path=fileURLToPath(new URL('./'+name,import.meta.url));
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
 const methods=ROUTES.get(req.url);
 if(!methods) { fail(res,'UNKNOWN_PROJECT_API_ROUTE',404); return true; }
 if(!methods.includes(req.method)) { fail(res,'PROJECT_API_METHOD_NOT_ALLOWED',405); return true; }
 const headers={accept:'application/json'};
 for(const name of ['content-type','content-length','origin']) if(req.headers[name]) headers[name]=req.headers[name];
 const upstream=request({hostname:'127.0.0.1',port:44919,
  path:req.url==='/api/openapi.json'?'/openapi.json':req.url,method:req.method,headers},response=>{
   const returned={'Cache-Control':'no-store','X-Content-Type-Options':'nosniff'};
   for(const name of ['content-type','content-length']) if(response.headers[name]) returned[name]=response.headers[name];
   res.writeHead(response.statusCode,returned);
   response.on('error',()=>fail(res,'PROJECT_API_RESPONSE_UNAVAILABLE'));
   response.pipe(res);
  });
 upstream.setTimeout(60000,()=>upstream.destroy(Error('PROJECT_API_TIMEOUT')));
 upstream.on('error',error=>fail(res,error.message==='PROJECT_API_TIMEOUT'?error.message:'PROJECT_API_CONNECTION_UNAVAILABLE'));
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
