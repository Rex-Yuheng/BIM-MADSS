// Explicit project adoption; method/profile options and outcomes belong to Owner.
const object=value=>value!==null&&typeof value==='object'&&!Array.isArray(value);
export const scenarioCanonical=value=>JSON.stringify(value,(_key,item)=>object(item)?Object.fromEntries(Object.entries(item).sort(([a],[b])=>a<b?-1:a>b?1:0)):item);
export async function scenarioHash(body){return [...new Uint8Array(await crypto.subtle.digest('SHA-256',new TextEncoder().encode(scenarioCanonical(body))))].map(value=>value.toString(16).padStart(2,'0')).join('');}
export function scenarioCommand(scope,methodRef,economicProfileRef,requestId){
 if(!scope?.project_id||!scope?.assessment_session_id||!object(methodRef)||!(economicProfileRef===null||object(economicProfileRef))||!/^[a-f0-9]{32}$/.test(requestId))throw Error('Read the original project and choose a declared assessment method.');
 return {schema_version:'mas-project-assessment-scenario-selection/1.0',project_id:scope.project_id,assessment_session_id:scope.assessment_session_id,request_id:requestId,method_ref:methodRef,economic_profile_ref:economicProfileRef};
}
export async function exactScenarioOutcome(value,body){
 return value?.original_store_persisted===true&&object(value.adoption_ref)&&value.request_id===body.request_id&&value.scope?.project_id===body.project_id&&value.scope?.assessment_session_id===body.assessment_session_id&&value.original_command_sha256===await scenarioHash(body);
}
export async function exactScenarioRefusal(value,body){
 return value?.schema_version==='mas-project-assessment-scenario-adoption-result/1.0'&&value.status==='not_saved'&&value.operation_outcome==='settled'&&value.original_store_persisted===false&&value.no_operation?.phase==='before_original_prepare'&&value.no_operation.Store_written===false&&value.no_operation.original_request_known===false&&value.request_id===body.request_id&&value.scope?.project_id===body.project_id&&value.scope?.assessment_session_id===body.assessment_session_id&&value.original_command_sha256===await scenarioHash(body);
}
export function percentToRate(value){
 if(typeof value!=='string'||!/^-?(?:0|[1-9][0-9]{0,7})(?:\.[0-9]{1,4})?$/.test(value))throw Error('Enter a percentage with at most four decimal places.');
 const negative=value.startsWith('-'),[whole,fraction='']=value.replace(/^-/, '').split('.');
 let units=BigInt(whole)*10000n+BigInt(fraction.padEnd(4,'0'));if(negative)units=-units;
 if(units<=-1000000n)throw Error('Rates must be greater than −100%.');
 const magnitude=units<0n?-units:units,tail=String(magnitude%1000000n).padStart(6,'0').replace(/0+$/,'');
 return (units<0n?'-':'')+String(magnitude/1000000n)+(tail?'.'+tail:'');
}
export function rateSelection(growthPercent,discountPercent){return {schema_version:'mas-project-economic-rates/1.0',annual_growth_rate:percentToRate(growthPercent),annual_discount_rate:percentToRate(discountPercent)};}
export function mountProjectScenario(document,{onRefresh,onStateChange=()=>{}}){
 const $=id=>document.getElementById(id),form=$('assessment-scenario-form');
 let record=null,options=null,pending=null,continuation=null,busy=false,dirty=false;
 let selectionRevision=0;
 const key=scope=>'mas.project-scenario.pending.v1:'+JSON.stringify([scope.project_id,scope.assessment_session_id]);
 const method=()=>options?.ENV_methods?.length===1?options.ENV_methods[0].method_ref:null;
 const rates=()=>rateSelection($('assessment-growth-rate').value,$('assessment-discount-rate').value);
 function currentRates(value){
  const ref=value?.economic_profile_ref;
  if(ref?.schema_version==='mas-project-economic-rates/1.0')return ref;
  const profile=value?.economic_profile??options?.economic_profiles?.find(row=>scenarioCanonical(row.profile_ref)===scenarioCanonical(ref))?.definition;
  return profile?{schema_version:'mas-project-economic-rates/1.0',annual_growth_rate:profile.annual_growth_rate??profile.annual_growth_rate_lexeme,annual_discount_rate:profile.annual_discount_rate??profile.annual_discount_rate_lexeme}:null;
 }
 function ready(){const current=record?.assessment_scenario;try{return current?.original_store_persisted===true&&!pending&&!busy&&scenarioCanonical(method())===scenarioCanonical(current.method_ref)&&scenarioCanonical(rates())===scenarioCanonical(currentRates(current));}catch{return false;}}
 function controls(){const bound=Boolean(record?.project_id&&record?.assessment_session_id);for(const id of ['assessment-growth-rate','assessment-discount-rate'])$(id).disabled=!bound||busy||Boolean(pending);$('save-assessment-scenario').disabled=!bound||busy||Boolean(pending)||!method();$('read-assessment-scenario').disabled=busy||!bound;form.setAttribute('aria-busy',String(busy));onStateChange();}
 function persist(){sessionStorage.setItem(key(pending),JSON.stringify({body:pending,continuation}));}
 async function originalRead(action){
  const command={expected_owner_pid:continuation.expected_owner_pid,expected_owner_session_id:continuation.expected_owner_session_id,operation:'unified_assessment_capture',command:pending,action};
  const response=await fetch('/api/assessment/scenario/operation',{method:'POST',headers:{Accept:'application/json','Content-Type':'application/json'},body:JSON.stringify(command),cache:'no-store',credentials:'same-origin',redirect:'error'});const value=await response.json();if(!response.ok&&response.status!==202&&!(action==='read'&&await exactScenarioRefusal(value,pending)))throw Error(value.reason??value.message??`Original operation read returned HTTP ${response.status}.`);return value;
 }
 async function observe(value){
  const original=pending;
  const saved=original&&await exactScenarioOutcome(value,original),refused=original&&await exactScenarioRefusal(value,original);
  if(pending!==original)return;
  if(saved||refused){sessionStorage.setItem(key(original)+':outcome',JSON.stringify(value));let cleanup='';if(continuation){try{await originalRead('release');}catch(error){cleanup=' Retained response cleanup is unconfirmed: '+error.message;}}if(pending!==original)return;sessionStorage.removeItem(key(original));pending=null;continuation=null;$('assessment-scenario-status').textContent=(saved?'The original project assessment scenario is saved. No calculation was started.':'The original Save was refused before Store preparation: '+value.reason)+cleanup;}
 }
 async function setProject(value){
  const revision=++selectionRevision;
  const changed=record?.project_id!==value?.project_id||record?.assessment_session_id!==value?.assessment_session_id;record=value;options=value?.assessment_scenario_options;
  if(changed){pending=null;continuation=null;dirty=false;busy=false;if(value)try{const saved=JSON.parse(sessionStorage.getItem(key(value))??'null');if(saved?.body?.schema_version==='mas-project-assessment-scenario-selection/1.0'&&saved.body.project_id===value.project_id&&saved.body.assessment_session_id===value.assessment_session_id){pending=saved.body;continuation=saved.continuation??null;}}catch{$('assessment-scenario-status').textContent='The tab could not restore its original scenario request.';}}
  await observe(value?.assessment_scenario);
  if(revision!==selectionRevision)return;
  const current=pending??value?.assessment_scenario;
  if(!dirty||pending){
  $('assessment-method').textContent=options?.ENV_methods?.length===1?options.ENV_methods[0].label+' · '+options.ENV_methods[0].study_period_years+' years':'The current product method is unavailable.';
  const selectedRates=currentRates(current)??options?.project_rate_selection??{annual_growth_rate:'0.03',annual_discount_rate:'0.03'};
  $('assessment-growth-rate').value=String(Number((Number(selectedRates.annual_growth_rate)*100).toFixed(4)));
  $('assessment-discount-rate').value=String(Number((Number(selectedRates.annual_discount_rate)*100).toFixed(4)));
  }
  if(pending)$('assessment-scenario-status').textContent='The original scenario Save is unconfirmed. Read its saved outcome; a new request will not be created.';
  else $('assessment-scenario-status').textContent=value?.assessment_scenario?.original_store_persisted===true
   ?value.assessment_scenario.economic_profile_ref?'Economic assumptions saved. Run assessment explicitly to calculate with these rates.':'Assessment method saved. No economic profile selected.'
   :'Choose and save an economic profile for LCC. GWP uses the displayed 50-year method.';
  $('assessment-scenario-evidence').textContent=JSON.stringify(value?.assessment_scenario??options??{status:'unavailable'},null,2);controls();
 }
 form.addEventListener('submit',async event=>{
  event.preventDefault();if($('save-assessment-scenario').disabled||!form.reportValidity())return;busy=true;controls();
  const revision=selectionRevision;
  try{
   const body=scenarioCommand(record,method(),rates(),crypto.randomUUID().replaceAll('-',''));
   pending=body;continuation=null;dirty=false;persist();
   const response=await fetch('/api/assessment/scenario',{method:'POST',headers:{Accept:'application/json','Content-Type':'application/json'},body:JSON.stringify(body),cache:'no-store',credentials:'same-origin',redirect:'error'});
   const value=await response.json();if(revision!==selectionRevision)return;
   if(response.status===202&&value.continuation?.request_id===body.request_id&&value.continuation.original_command_sha256===await scenarioHash(body)&&revision===selectionRevision){continuation=value.continuation;persist();}
   if(revision!==selectionRevision)return;$('assessment-scenario-evidence').textContent=JSON.stringify(value,null,2);
   if(!response.ok&&response.status!==202&&!await exactScenarioRefusal(value,body))throw Error(value.reason??value.message??`Original scenario service returned HTTP ${response.status}.`);
   await observe(value);if(revision===selectionRevision)await onRefresh();
  }catch(error){if(revision===selectionRevision)$('assessment-scenario-status').textContent=error.message+(pending?' The original request remains retained; read its saved outcome.':'');}
  finally{if(revision===selectionRevision){busy=false;controls();}}
 });
 for(const id of ['assessment-growth-rate','assessment-discount-rate'])$(id).addEventListener('input',()=>{dirty=true;$('assessment-scenario-status').textContent='Unsaved economic assumptions. Save, then run assessment explicitly.';controls();});
 $('read-assessment-scenario').addEventListener('click',async()=>{
  if(busy||!record)return;busy=true;controls();const revision=selectionRevision;
  try{if(pending&&continuation){const value=await originalRead('read');if(revision!==selectionRevision)return;await observe(value);}if(revision===selectionRevision)await onRefresh();}
  catch(error){if(revision===selectionRevision)$('assessment-scenario-status').textContent=error.message+' The original scenario request remains retained.';}
  finally{if(revision===selectionRevision){busy=false;controls();}}
 });
 controls();return {setProject,ready};
}
