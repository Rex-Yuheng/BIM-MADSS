// Successful geometry is retained only for the current immutable snapshot and
// current object inventory. Refresh/navigation reuse the exact verified bytes.
export function createGeometryCache(){
 const maxReads=8,entries=new Map(),inflight=new Set();
 let modelKey=null,lifetime=new AbortController();
 const stable=value=>JSON.stringify(value,(_key,item)=>item&&typeof item==='object'&&!Array.isArray(item)?Object.fromEntries(Object.keys(item).sort().map(key=>[key,item[key]])):item);
 const key=ref=>stable(ref);
 function clear(){lifetime.abort();lifetime=new AbortController();entries.clear();modelKey=null;}
 async function load(ref,view,row,signal){
  if(ref.status!=='available'||!/^\/api\/assessment\/geometry\/[a-f0-9]{64}\.json$/.test(ref.endpoint??'')||ref.endpoint!==`/api/assessment/geometry/${ref.sha256}.json`||!Number.isSafeInteger(ref.bytes)||ref.bytes<1||ref.bytes>32*1024*1024)throw Error('The original geometry descriptor is invalid.');
  const response=await fetch(ref.endpoint,{cache:'no-store',credentials:'same-origin',redirect:'error',signal});
  if(!response.ok||!response.headers.get('content-type')?.includes('application/json'))throw Error('The original snapshot geometry could not be read.');
  const raw=await response.arrayBuffer();if(raw.byteLength!==ref.bytes)throw Error('The original geometry byte count changed.');
  const digest=[...new Uint8Array(await crypto.subtle.digest('SHA-256',raw))].map(byte=>byte.toString(16).padStart(2,'0')).join('');
  if(digest!==ref.sha256)throw Error('The original geometry content hash changed.');
  const value=JSON.parse(new TextDecoder('utf-8',{fatal:true}).decode(raw));
  if(!value||Array.isArray(value)||value.snapshot_id!==ref.snapshot_id||value.document_id!==ref.document_id)throw Error('The original geometry snapshot or document binding changed.');
  if(view.current_model&&(value.project_id!==view.project_id||value.assessment_session_id!==view.assessment_session_id||value.instance_id!==row.instance_id||stable(value.native_identity_binding)!==stable(row.identity_binding)||stable(value.accepted_model_ref)!==stable(view.accepted_model_ref)))throw Error('The original geometry model, instance or native version binding changed.');
  return {...value,sha256:ref.sha256};
 }
 async function read(ref,view,row,signal){
  while(inflight.size>=maxReads&&!signal.aborted)await Promise.race(inflight);
  signal.throwIfAborted();
  const pending=load(ref,view,row,signal),finished=pending.then(()=>{},()=>{});
  inflight.add(finished);
  try{return await pending;}finally{inflight.delete(finished);}
 }
 return {async resolve(view,instances,{onProgress,isCurrent=()=>true,selected=null}={}){
  const currentModel=stable([view.project_id,view.assessment_session_id,view.native_document_unique_id,view.snapshot_id,view.accepted_model_ref,view.current_model?.ref?.input_sha256]);
  if(modelKey!==currentModel){clear();modelKey=currentModel;}
  const signal=lifetime.signal,live=()=>!signal.aborted&&isCurrent();
  const current=new Set(view.component_instances.filter(row=>row.geometry?.endpoint).map(row=>key(row.geometry)));
  for(const hash of entries.keys())if(!current.has(hash))entries.delete(hash);
  const queue=[];
  const results=instances.map((row,index)=>{
   const ref=row.geometry;if(!ref?.endpoint)return row;
   if(ref.snapshot_id!==(row.context_binding?.snapshot_id??view.snapshot_id)||ref.document_id!==row.identity_binding?.document_id)return {...row,geometry:null,geometry_error:'The geometry descriptor does not match this object snapshot and document.'};
   if(view.current_model&&(ref.project_id!==view.project_id||ref.assessment_session_id!==view.assessment_session_id||ref.instance_id!==row.instance_id||stable(ref.native_identity_binding)!==stable(row.identity_binding)))return {...row,geometry:null,geometry_error:'The geometry descriptor does not match this model, instance or native version.'};
   const hash=key(ref),cached=entries.get(hash)?.value;
   if(cached)return {...row,geometry:cached};
   queue.push({index,row,ref,hash});return {...row,geometry:null};
  });
  const preferred=queue.findIndex(item=>item.row.instance_id===selected);
  if(preferred>0)queue.unshift(queue.splice(preferred,1)[0]);
  let next=0,remaining=queue.length,dirty=true,scheduled=false;
  const flush=()=>{scheduled=false;if(dirty&&live()){dirty=false;onProgress?.(results.slice(),remaining);}};
  if(onProgress)flush();
  const worker=async()=>{
   while(next<queue.length&&live()){
    const {index,row,ref,hash}=queue[next++];
    let entry=entries.get(hash);
    if(!entry){
     entry={value:null};entries.set(hash,entry);
     entry.promise=read(ref,view,row,signal).then(value=>{entry.value=value;return value;});
    }
    try{results[index]={...row,geometry:await entry.promise};}
    catch(error){if(entries.get(hash)===entry)entries.delete(hash);results[index]={...row,geometry:null,geometry_error:error.message};}
    remaining--;dirty=true;
    if(onProgress&&remaining&&live()&&!scheduled){
     scheduled=true;(globalThis.requestAnimationFrame??queueMicrotask)(flush);
    }
   }
  };
  await Promise.all(Array.from({length:Math.min(maxReads,queue.length)},worker));
  if(onProgress)flush();
  return results;
 },clear};
}
