export function desktopWorkspaceCapability(host,timeoutMs=1500){
 const channel=host?.chrome?.webview;
 if(!channel||typeof channel.postMessage!=='function'||typeof channel.addEventListener!=='function'||typeof channel.removeEventListener!=='function')return Promise.resolve(false);
 return new Promise(resolve=>{
  const requestId=host.crypto.randomUUID().replaceAll('-','');let timer;
  const finish=value=>{channel.removeEventListener('message',receive);host.clearTimeout(timer);resolve(value);};
  const receive=event=>{
   const value=event.data;
   if(!value||typeof value!=='object'||Array.isArray(value)||value.request_id!==requestId||value.host!=='MAS.exe'||value.material_zip_import!==true)return;
   const keys=Object.keys(value).sort().join(',');
   if(value.schema_version==='mas-desktop-ui-capability/1.1'&&keys==='host,installation_id,material_zip_import,request_id,schema_version'
     &&/^[a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12}$/.test(value.installation_id))finish(value);
   else if(value.schema_version==='mas-desktop-ui-capability/1.0'&&keys==='host,material_zip_import,request_id,schema_version')finish(value);
  };
  channel.addEventListener('message',receive);timer=host.setTimeout(()=>finish(false),timeoutMs);
  try{channel.postMessage({schema_version:'mas-desktop-ui-capability-request/1.0',request_id:requestId});}catch{finish(false);}
 });
}

export async function desktopMaterialCapability(host,timeoutMs=1500){return Boolean(await desktopWorkspaceCapability(host,timeoutMs));}

export function desktopOpenProjectChooser(host){
 host.chrome.webview.postMessage({schema_version:'mas-desktop-project-chooser-request/1.0',request_id:host.crypto.randomUUID().replaceAll('-','')});
}

export function desktopLibraryRequest(host,{path,method,body=null}){
 const channel=host.chrome.webview,requestId=host.crypto.randomUUID().replaceAll('-','');
 return new Promise((resolve,reject)=>{
  let timer;
  const finish=(error,value)=>{channel.removeEventListener('message',receive);host.clearTimeout(timer);if(error)reject(error);else resolve(value);};
  const receive=event=>{
   const value=event.data;
   if(value?.schema_version!=='mas-desktop-library-response/1.0'||value.request_id!==requestId)return;
   if(!Number.isInteger(value.status)||value.status<200||value.status>599||!value.body||typeof value.body!=='object'){
    finish(Error('The original desktop library response is invalid.'));return;
   }
   finish(null,new Response(JSON.stringify(value.body),{status:value.status,headers:{'Content-Type':'application/json; charset=utf-8'}}));
  };
  channel.addEventListener('message',receive);
  timer=host.setTimeout(()=>finish(Error('The original library response is unconfirmed.')),120000);
  try{channel.postMessage({schema_version:'mas-desktop-library-request/1.0',request_id:requestId,parameters:{path,method,body}});}catch(error){finish(error);}
 });
}
