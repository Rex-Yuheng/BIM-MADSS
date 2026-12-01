// Presentation only. The Owner projection supplies amounts, range positions and colours.
export const SCHEMA='mas-assessment-view/1.0';
export const COMPONENT_LABELS={foundation:'Foundation',external_wall:'External walls',internal_wall:'Internal walls',floor:'Floors',roof:'Roofs',window:'Windows'};
export const SINGULAR_LABELS={foundation:'Foundation',external_wall:'External wall',internal_wall:'Internal wall',floor:'Floor',roof:'Roof',window:'Window'};
export const STATUS_LABELS={available:'Available',unknown:'Unknown',unavailable:'Unavailable',partial:'Known subtotal',pending_evidence:'Evidence required',not_applicable:'Not applicable',not_declared:'Not declared',not_used:'Not used',explicitly_absent:'Explicitly absent',stale:'Historical',equal:'Equal range',not_assessed:'Not assessed',material_mismatch:'Material mismatch',geometry_missing:'Geometry missing',numeric_missing:'No numeric result',comparison_range_missing:'Value available · range unavailable',blocked:'Affected scope blocked'};
const object=value=>value!==null&&typeof value==='object'&&!Array.isArray(value);
export function savedSelectionPin(locator){
 if(!object(locator))return null;
 const model=Object.keys(locator).sort().join(',')==='accepted_model_ref,model_head_sha256';
 const historical=Object.keys(locator).sort().join(',')==='assessment_head_sha256,scientific_input_ref';
 if(!model&&!historical)return null;
 const ref=model?locator.accepted_model_ref:locator.scientific_input_ref,head=model?locator.model_head_sha256:locator.assessment_head_sha256;
 const prefix=model?'accepted-model-snapshot:':'canonical-assessment-preparation:';
 return /^[a-f0-9]{64}$/.test(head??'')&&object(ref)&&Object.keys(ref).sort().join(',')==='input_sha256,preparation_id,scope'
  &&object(ref.scope)&&/^[a-f0-9]{64}$/.test(ref.input_sha256??'')&&ref.preparation_id===prefix+ref.input_sha256?ref:null;
}
export function validateView(view,{requireCurrentModel=false}={}){
 if(!object(view)||view.schema_version!==SCHEMA)throw Error('The assessment response uses an unsupported contract.');
 const cat=view.catalogue,components=cat?.main_components,slots=cat?.material_slots;
 if(!Array.isArray(components)||!components.length||new Set(components).size!==components.length||!Array.isArray(slots)||!slots.length||new Set(slots.map(s=>s.slot_id)).size!==slots.length||slots.some(slot=>!components.includes(slot.main_component_id)))throw Error('The selected material catalogue is required.');
 for(const id of components)if(!slots.some(slot=>slot.main_component_id===id))throw Error('The selected catalogue component coverage is invalid.');
 const current=view.current_model;
 if(view.status==='no_model'){
  if(current!==null||view.accepted_model_ref!==null||view.fixture_only!==false||view.read_starts_calculation!==false
   ||typeof view.project_id!=='string'||!view.project_id||typeof view.assessment_session_id!=='string'||!view.assessment_session_id
   ||!Array.isArray(view.component_instances)||view.component_instances.length||!Array.isArray(view.groups)||view.groups.length
   ||!object(view.actions)||Object.keys(view.actions).length)throw Error('The empty project binding is invalid.');
  if(view.saved_snapshot!==undefined){
   const ref=savedSelectionPin(view.saved_snapshot),scope=ref?.scope;
   if(!ref||scope.project_id!==view.project_id||scope.assessment_session_id!==view.assessment_session_id
    ||analysisCanonical(scope.catalogue_ref)!==analysisCanonical(cat.selected_ref))throw Error('The saved snapshot selection belongs to another project.');
  }
  return view;
 }
 const historical=savedSelectionPin(view.historical_assessment);
 if(view.historical_assessment!==undefined&&(!historical||!view.historical_assessment.scientific_input_ref
   ||view.input_sha256!==historical.input_sha256||historical.scope.project_id!==view.project_id
   ||historical.scope.assessment_session_id!==view.assessment_session_id||historical.scope.snapshot_id!==view.snapshot_id
   ||analysisCanonical(historical.scope.catalogue_ref)!==analysisCanonical(cat.selected_ref)
   ||!object(view.actions)||Object.keys(view.actions).length||view.read_starts_calculation!==false))throw Error('The historical assessment does not match its saved scope.');
 if(requireCurrentModel&&!current&&!historical)throw Error('No accepted current model has been published. Historical assessments remain separate.');
 if(current){
  const scope=current.scope,ref=current.ref;
  if(current.status!=='accepted'||!object(scope)||!object(ref)||analysisCanonical(ref.scope)!==analysisCanonical(scope)||analysisCanonical(ref)!==analysisCanonical(view.accepted_model_ref)||!/^[a-f0-9]{64}$/.test(ref.input_sha256??'')||typeof ref.preparation_id!=='string'||['project_id','assessment_session_id','snapshot_id','native_document_unique_id'].some(key=>!scope[key]||scope[key]!==view[key])||analysisCanonical(scope.catalogue_ref)!==analysisCanonical(cat.selected_ref))throw Error('The accepted current-model binding is invalid.');
 }
 if(!Array.isArray(view.component_instances)||!Array.isArray(view.groups))throw Error('The assessment object inventory is unavailable.');
 const ids=new Set();
 for(const row of view.component_instances){
  if(!(row.component_id===null||components.includes(row.component_id))||typeof row.instance_id!=='string'||ids.has(row.instance_id)||!Array.isArray(row.slots))throw Error('The assessment object identity is invalid.');
  if(current&&(row.context_binding?.snapshot_id!==view.snapshot_id||row.identity_binding?.document_id!==view.native_document_unique_id||row.identity_binding?.element_unique_id!==row.instance_id||analysisCanonical(row.model_binding?.accepted_model_ref)!==analysisCanonical(current.ref)))throw Error('An object does not belong to the accepted current model.');
  ids.add(row.instance_id);
  if(new Set(row.slots.map(s=>s.slot_id)).size!==row.slots.length||row.slots.some(s=>!slots.some(c=>c.main_component_id===row.component_id&&c.slot_id===s.slot_id)))throw Error('An object contains an unregistered or duplicated Sub-Component.');
 }
 const summary=view.selection_summary;
 if(summary&&(!['selected_elements','entire_building'].includes(summary.kind)||summary.object_count!==ids.size||analysisCanonical(summary.instance_ids)!==analysisCanonical([...ids].sort())||summary.kind!==(view.selection_scope?.kind??'selected_elements')))throw Error('The saved selection summary does not match the accepted object inventory.');
 return view;
}
export function acceptedSelection(view){
 return view?.selection_summary??{kind:'selected_elements',label:'Selected elements',object_count:view?.component_instances?.length??0,
  instance_ids:(view?.component_instances??[]).map(row=>row.instance_id).sort(),category_counts:null,gaps:[],legacy_scope:true};
}
export function analysisScopeLabel(view){const scope=acceptedSelection(view),gaps=scope.gaps?.length??0;return `${scope.label} · ${scope.object_count} accepted object${scope.object_count===1?'':'s'}`+(gaps?` · ${gaps} capture gap${gaps===1?'':'s'}`:'');}
export function nextScientificScopeLabel(view,action){
 const scope=view?.assessment_coverage?.next_scientific_scope,body=action?.body,model=view?.accepted_model_ref;
 if(scope?.schema_version!=='mas-canonical-model-scientific-scope/1.0'||!model||view.current_model?.status!=='accepted'
    ||acceptedSelection(view).kind!=='entire_building'||body?.schema_version!=='mas-canonical-model-analyze/1.0'
    ||analysisCanonical(body.accepted_model_ref)!==analysisCanonical(model)
    ||analysisCanonical(scope.catalogue_ref)!==analysisCanonical(view.catalogue.selected_ref)
    ||!Array.isArray(scope.instance_ids)||!Array.isArray(scope.background_instance_ids)||!object(scope.categories))return null;
 const accepted=new Map(view.component_instances.map(row=>[row.instance_id,row.component_id])),remaining=new Set(accepted.keys());
 if(![...scope.instance_ids,...scope.background_instance_ids].every(id=>remaining.delete(id))||remaining.size)return null;
 const categories=view.catalogue.main_components,scientific=new Set(scope.instance_ids);
 if(Object.keys(scope.categories).length!==categories.length)return null;
 for(const category of categories){
  const row=scope.categories[category],slots=view.catalogue.material_slots.filter(slot=>slot.main_component_id===category).map(slot=>slot.slot_id);
  if(!Array.isArray(row?.instance_ids)||analysisCanonical(row.slot_ids)!==analysisCanonical(slots)
     ||!row.instance_ids.every(id=>accepted.get(id)===category&&scientific.delete(id)))return null;
 }
 if(scientific.size)return null;
 const count=scope.instance_ids.length,background=scope.background_instance_ids.length;
 return `Next run · ${count} scientific component${count===1?'':'s'} · ${background} background object${background===1?'':'s'} · ${view.catalogue.material_slots.length} Sub-Components`;
}
export function displayMetric(metric,domain){
 if(domain!=='ECO'||!metric)return metric;
 if(metric.cost_scope==='scoped_lcc_without_repair'&&metric.study_period_years===50&&metric.value_basis==='present_value')return metric;
 if(![metric,metric.total,metric.intensity,metric.known_subtotal,metric.range].some(value=>value?.status==='available'))return metric;
 const unavailable={status:'unknown',value_lexeme:null,display_value:'Unknown',unit:metric.unit,reason_codes:['FULL_LCC_OWNER_METRIC_SCOPE_REQUIRED']};
 return {...metric,...unavailable,total:{...unavailable,unit:metric.total?.unit},intensity:{...unavailable,unit:metric.intensity?.unit},known_subtotal:undefined,range:{status:'unknown',color:'#8a8a8a',marker:null}};
}
export function lifecycleCostPresentation(view,scope,buildingSelected){
 if(scope?.slot)return {level:'slot'};
 const level=buildingSelected?'building':'component',selected=buildingSelected?view?.building:scope?.instance??scope?.group;
 const source=selected?.lifecycle_eco,attribution=source?.cost_attribution;
 const exact=attribution?.schema_version==='mas-eco-cost-attribution/1.0'&&attribution.level===level
  &&(level==='building'?attribution.component_and_project_disjoint===true:
     attribution.component_own_lifecycle===true&&attribution.project_shared_included===false);
 const ledger=source?.cost_scope==='scoped_lcc_without_repair'&&source.study_period_years===50
  &&source.value_basis==='present_value'&&(exact||!view?.current_model&&!attribution)?source:null;
 const projected=displayMetric(selected?.metrics?.ECO,'ECO');
 const hasAmount=[projected,projected?.total,projected?.intensity,projected?.known_subtotal].some(value=>value?.status==='available');
 const metric=source&&!ledger&&hasAmount?null:projected;
 const total=[metric?.total,metric].find(value=>value?.status==='available'&&value.unit==='EUR');
 const subtotal=metric?.known_subtotal;
 const primary=total??(subtotal?.status==='available'&&subtotal.unit==='EUR'?subtotal:null);
 const intensity=level==='component'
  ?[metric?.intensity,metric].find(value=>value?.status==='available'&&value.unit==='EUR/m2 BE')??null
  :null;
 return {level,ledger,metric,primary,intensity,unit:'EUR',complete:Boolean(total)};
}

export function componentResultMetric(row,domain,analysis=null){
 const metric=domain==='ECO'?lifecycleCostPresentation({current_model:true},{instance:row},false).metric:row?.metrics?.ENV;
 const unit=domain==='ENV'?'kgCO2eq':'EUR';
 const amount=[metric?.total,metric?.known_subtotal].find(value=>value?.status==='available'&&value.unit===unit)??null;
 const execution=row?.execution_summary?.domains?.[domain]??{};
 const activeStage=domain==='ENV'?'Calculating ENV':'Calculating costs';
 const current=analysis?.status==='Running'&&analysis.instance_id===row?.instance_id&&analysis.domain===domain&&analysis.stage===activeStage;
 const operation=current?'RUNNING':execution.operation_status;
 const coverage=amount&&amount===metric?.total?'Complete':amount?'Partial':null;
 let status=coverage??'Unavailable';
 if(operation==='FAILED')status='Failed';
 else if(operation==='RUNNING')status='Running';
 else if(!amount&&(['NOT_STARTED','QUEUED','PREPARED'].includes(operation)||!operation&&row?.display_state==='not_assessed'
   ||operation==='NOT_RECORDED'&&execution.has_saved_result===false&&execution.reason_codes?.includes('EXPLICIT_ANALYSIS_NOT_EXECUTED')))status='Pending';
 const reason=operation==='OUTCOME_UNKNOWN'?'Operation awaiting recovery':
  execution.reason??metric?.reason??(metric?.reason_codes?.[0]??'').replaceAll('_',' ').toLowerCase();
 return {amount,unit,status,coverage,reason,result_ref:row?.saved_domain_results?.[domain]??null};
}

export function mountComponentResults(document,host,onSelect){
 const node=(tag,text)=>{const el=document.createElement(tag);if(text!==undefined)el.textContent=text;return el;};
 const title=node('h2','Component results'),tools=node('div'),query=node('input'),category=node('select'),status=node('select');
 tools.className='component-results-filters';query.type='search';query.placeholder='Find a component';query.setAttribute('aria-label','Find a component');
 category.setAttribute('aria-label','Component category');status.setAttribute('aria-label','Result status');
 for(const[value,label]of [['','All categories'],...Object.entries(COMPONENT_LABELS)]){const o=node('option',label);o.value=value;category.append(o);}
 for(const value of ['All statuses','Pending','Running','Complete','Partial','Unavailable','Failed']){const o=node('option',value);o.value=value==='All statuses'?'':value;status.append(o);}
 tools.append(query,category,status);
 const table=node('table'),head=node('thead'),header=node('tr'),body=node('tbody'),wrap=node('div');
 table.className='table report-table component-results-table';wrap.className='table-responsive report-table-wrap';
 for(const text of ['Component','Category','GWP · 50 years (kg CO₂ eq)','LCC · 50 years (€)','ENV','ECO']){const th=node('th',text);th.scope='col';header.append(th);}
 head.append(header);table.append(head,body);wrap.append(table);
 const footer=node('div'),previous=node('button','Previous'),next=node('button','Next'),count=node('span'),notice=node('p');
 previous.type=next.type='button';footer.className='report-pagination';footer.append(previous,count,next);
 notice.className='component-results-notice';notice.setAttribute('role','status');notice.setAttribute('aria-live','polite');
 host.append(title,tools,notice,wrap,footer);
 let rows=[],page=0,selected='',binding='',analysis=null,visibleKeys='';
 const cells=new Map();
 function filtered(){const text=query.value.trim().toLowerCase();return rows.filter(row=>(!text||(row.display_name??'').toLowerCase().includes(text))&&(!category.value||row.component_id===category.value)&&(!status.value||['ENV','ECO'].some(d=>componentResultMetric(row,d,analysis).status===status.value)));}
 function render(){
  const shown=filtered();page=Math.min(page,Math.max(0,Math.ceil(shown.length/10)-1));
  const visible=shown.slice(page*10,page*10+10),keys=visible.map(row=>row.instance_id).join('|');
  if(keys!==visibleKeys){
   visibleKeys=keys;body.replaceChildren();cells.clear();
   for(const row of visible){const tr=node('tr'),values=Array.from({length:6},()=>node('td')),button=node('button',row.display_name??'Component');button.type='button';button.onclick=()=>onSelect(row.instance_id);values[0].append(button);tr.append(...values);body.append(tr);
    const statuses=[node('span'),node('span')];statuses.forEach((badge,i)=>{badge.className='result-status';values[i+4].append(badge);});cells.set(row.instance_id,{tr,values,button,statuses});}
  }
  for(const row of visible){const cell=cells.get(row.instance_id);cell.tr.dataset.selected=String(row.instance_id===selected);cell.button.setAttribute('aria-pressed',String(row.instance_id===selected));
   const env=componentResultMetric(row,'ENV',analysis),eco=componentResultMetric(row,'ECO',analysis);
   const values=[COMPONENT_LABELS[row.component_id]??row.component_id,env.amount?fixedTwoDisplay(env.amount.display_value):'—',eco.amount?fixedTwoDisplay(eco.amount.display_value):'—'];
   values.forEach((text,i)=>{if(cell.values[i+1].textContent!==text)cell.values[i+1].textContent=text;});
   for(const [i,value]of [[2,env],[3,eco]])cell.values[i].title=value.amount?(value.coverage==='Partial'?'Known subtotal · incomplete coverage':'Saved total'):(value.reason||value.status);
   for(const [i,value]of [[4,env],[5,eco]]){const badge=cell.statuses[i-4];if(badge.textContent!==value.status)badge.textContent=value.status;cell.values[i].dataset.status=value.status;cell.values[i].title=value.reason||value.status;}
  }
  previous.disabled=page===0;next.disabled=(page+1)*10>=shown.length;
  count.textContent=`${shown.length?page*10+1:0}–${Math.min((page+1)*10,shown.length)} of ${shown.length}`;
  const saved=rows.filter(row=>componentResultMetric(row,'ENV').amount||componentResultMetric(row,'ECO').amount).length;
  const message=`${saved} / ${rows.length} components with saved amounts`;
  if(notice.textContent!==message)notice.textContent=message;
 }
 for(const control of [query,category,status])control.addEventListener(control===query?'input':'change',()=>{page=0;render();});
 previous.onclick=()=>{page--;render();};next.onclick=()=>{page++;render();};
 return {update(view,selectedId='',progress=null){
  const key=JSON.stringify(view?.accepted_model_ref??[view?.project_id,view?.snapshot_id]);
  if(key!==binding){binding=key;page=0;query.value='';category.value='';status.value='';visibleKeys='';body.replaceChildren();cells.clear();}
  rows=assessmentRoster(view).scientific;
  analysis=progress?.accepted_model_ref&&analysisCanonical(progress.accepted_model_ref)===analysisCanonical(view?.accepted_model_ref)?progress:null;
  if(selectedId&&selectedId!==selected){let index=filtered().findIndex(row=>row.instance_id===selectedId);if(index<0){query.value='';category.value='';status.value='';index=rows.findIndex(row=>row.instance_id===selectedId);}if(index>=0)page=Math.floor(index/10);}
  selected=selectedId;render();
 }};
}
export function buildingGwpPresentation(view){
 const building=view?.building,metric=building?.metrics?.ENV;
 const complete=metric?.total?.status==='available'&&metric.total.unit==='kgCO2eq';
 const subtotal=metric?.known_subtotal;
 const primary=complete?metric.total:subtotal?.status==='available'&&subtotal.unit==='kgCO2eq'?subtotal:null;
 const projected=building?.env_intensity_sum;
 const intensitySum=projected?.schema_version==='mas-element-gwp-intensity-sum/1.0'
  &&projected.aggregation_method==='sum_of_individual_element_intensities'?projected:null;
 return {primary,complete,intensitySum,metric};
}
export function assessmentRoster(view){
 const scope=view?.scientific_scope??view?.assessment_coverage?.next_scientific_scope;
 const ids=Array.isArray(scope?.instance_ids)?new Set(scope.instance_ids):null;
 const scientific=[],background=[];
 for(const row of view?.component_instances??[]){
  const included=Boolean(row.component_id)&&row.assessment_scope!=='geometry_only_excluded_from_assessment'
   &&(!ids||ids.has(row.instance_id));
  (included?scientific:background).push(row);
 }
 return {scientific,background};
}
export const statusLabel=value=>STATUS_LABELS[value]??(typeof value==='string'?value.replaceAll('_',' '):'Unknown');
// Owner display strings already carry GWP HALF_UP / ECO HALF_EVEN rounding.
export function fixedTwoDisplay(value){
 if(typeof value!=='string')return 'Unknown';
 const match=/^(-?\d+)(?:\.(\d{1,2}))?$/.exec(value);
 return match?`${Number(match[0])===0?'0':match[1].replace(/\B(?=(\d{3})+(?!\d))/g,',')}.${(match[2]??'').padEnd(2,'0')}`:value;
}
// Native quantities only; Owner-rounded scientific amounts keep fixedTwoDisplay.
export function quantityDisplay(value){
 if(!['string','number'].includes(typeof value)||String(value).trim()===''||!Number.isFinite(Number(value)))return 'Unknown';
 const number=Number(value),fixed=number.toFixed(2).replace(/^-0\.00$/,'0.00');
 return number!==0&&fixed==='0.00'?`${fixed} (rounded)`:fixed;
}
export const shown=value=>value?.status==='available'&&typeof value?.display_value==='string'?fixedTwoDisplay(value.display_value):'Unknown';
export const unitLabel=value=>({'kgCO2eq':'kg CO₂ eq','kgCO2eq/m2 BE':'kg CO₂ eq/m² BE','EUR':'€','EUR/m2 BE':'€/m² BE'})[value]??String(value??'').replace(/m([23])(?=\b|BE|_)/g,(_,power)=>power==='2'?'m²':'m³');
export function lifecycleAmount(row){
 const status=row?.display_status??row?.status;
 const declaredUnit=row?.unit??row?.currency;
 const unit=unitLabel(declaredUnit??'EUR');
 const display=value=>typeof value==='string'&&/^-?\d+(?:\.\d{1,2})?$/.test(value)?fixedTwoDisplay(value):null;
 if(status==='available'&&display(row.display_value)!==null)return {amount:display(row.display_value),unit,label:'Saved cost',state:'complete'};
 const labels={not_required:'Not required',not_applicable:'Not applicable',project_shared_separately:'Shared building cost',
  inseparable_joint_charge:'Included in joint charge',included_in_installation:'Included in installation'};
 if(Object.hasOwn(labels,status))return {amount:null,unit:'',label:labels[status],state:'scope'};
 const nested=row?.known_subtotal;
 const nestedUnit=nested?.unit??declaredUnit??'EUR';
 const compatible=nested?.status==='available'&&(!declaredUnit||nestedUnit===declaredUnit);
 const subtotal=display(row?.known_subtotal_display)??(compatible?display(nested.display_value):null);
 if(subtotal!==null)return {amount:subtotal,unit:unitLabel(declaredUnit??(compatible?nestedUnit:'EUR')),label:'Known subtotal',state:'partial'};
 return {amount:null,unit:'',label:row?'No qualified amount':'Not assessed',state:'missing'};
}
export const colour=value=>value?.status==='available'&&value?.range?.status==='available'&&/^#[0-9a-f]{6}$/i.test(value.range.color??'')?value.range.color:'#8a8a8a';
export function modelIdentity(view){return JSON.stringify([view?.project_id,view?.assessment_session_id,view?.native_document_unique_id,view?.snapshot_id,view?.current_model?.ref?.input_sha256]);}
export function retainModelSelection(previous,next,state){if(modelIdentity(previous)!==modelIdentity(next))Object.assign(state,{component:'building',group:'',instance:'',slot:''});return state;}
export function createAssessmentReadQueue(perform, isApplied){
 let active=null, pending=null, generation=0;
 async function request(version=null){
  if(version!==null&&(isApplied(version)
   ||active?.generation===generation&&active.version===version
   ||pending?.version===version))return;
  if(active){
   if(pending?.version!==null||version===null)pending={version};
   return;
  }
  active={version,generation};
  try{await perform();}
  finally{
   active=null;
   const next=pending;
   pending=null;
   if(next)void request(next.version);
  }
 }
 return {request,reset(){generation++;pending=null;}};
}

export function applyAssessmentPublication(previous,payload,{requireCurrentModel=true}={}){
 if(payload?.schema_version!=='mas-assessment-view-delta/1.0')return validateView(payload,{requireCurrentModel});
 const version=previous?.publication_read?.publication_version;
 if(payload.unchanged===true){
  if(!version||payload.from_publication_version!==version||payload.publication_version!==version
    ||analysisCanonical(payload.accepted_model_ref)!==analysisCanonical(previous.accepted_model_ref)
    ||payload.read_starts_calculation!==false||!Array.isArray(payload.component_instances)||payload.component_instances.length)
   throw Error('The unchanged assessment does not match the saved publication.');
  return previous;
 }
 if(typeof version!=='string'||!version||payload.from_publication_version!==version
    ||typeof payload.publication_version!=='string'||!payload.publication_version
    ||analysisCanonical(payload.accepted_model_ref)!==analysisCanonical(previous.accepted_model_ref)
    ||!object(payload.summary)||payload.summary.schema_version!==SCHEMA
    ||payload.summary.publication_read?.publication_version!==payload.publication_version
    ||'component_instances' in payload.summary||'catalogue' in payload.summary
    ||payload.summary.read_starts_calculation!==false
    ||!Array.isArray(payload.component_instances))throw Error('The assessment update does not match the saved publication.');
 let summary=payload.summary;
 if('removed_summary_keys' in payload){
  const removed=payload.removed_summary_keys;
  if(!Array.isArray(removed)||removed.some(key=>typeof key!=='string'||!Object.hasOwn(previous,key)
     ||key==='catalogue'||key==='component_instances'||Object.hasOwn(summary,key))
     ||new Set(removed).size!==removed.length)throw Error('The assessment update contains an invalid summary change.');
  const keys=new Set(['component_instances','catalogue',...removed]);
  summary={...Object.fromEntries(Object.entries(previous).filter(([key])=>!keys.has(key))),...summary};
 }
 if(modelIdentity(summary)!==modelIdentity(previous)
    ||analysisCanonical(summary.accepted_model_ref)!==analysisCanonical(previous.accepted_model_ref))
  throw Error('The assessment update does not match the saved publication.');
 const changed=new Map();
 const known=new Set(previous.component_instances.map(row=>row.instance_id));
 for(const row of payload.component_instances){
  if(!object(row)||!known.has(row.instance_id)||changed.has(row.instance_id))throw Error('The assessment update contains an invalid object identity.');
  changed.set(row.instance_id,row);
 }
 // Summary is authoritative, so removed status fields cannot survive a new publication.
 return validateView({catalogue:previous.catalogue,...summary,
  component_instances:previous.component_instances.map(row=>changed.get(row.instance_id)??row)},{requireCurrentModel});
}
export async function readAssessmentModel(fetchFn=globalThis.fetch,endpoint='/api/assessment',requireCurrentModel=true,previous=null){
 const version=previous?.publication_read?.publication_version;
 const target=endpoint==='/api/assessment'&&typeof version==='string'&&version
  ?endpoint+'?since='+encodeURIComponent(version)+'&compact=1':endpoint;
 const response=await fetchFn(target,{cache:'no-store',credentials:'same-origin',redirect:'error'});
 if(!response.ok){
  const refusal=await response.json().catch(()=>null);
  throw Error(refusal?.detail==='UNIFIED_ASSESSMENT_RESPONSE_LIMIT'
   ?'The saved assessment exceeds the display response limit. The results are preserved; running analysis again will not resolve this display issue.'
   :`The accepted current model is unavailable (HTTP ${response.status}).`);
 }
 return applyAssessmentPublication(previous,await response.json(),{requireCurrentModel});
}
export async function readAssessmentDetail(fetchFn,view,row){
 const ref=row.detail_ref,sha=ref?.sha256;
 const aggregate=ref?.aggregate_kind;
 if(!/^[a-f0-9]{64}$/.test(sha??'')||ref.endpoint!==`/api/assessment/details/${sha}.json`||ref.instance_id!==row.instance_id
    ||!Number.isSafeInteger(ref.bytes)||ref.bytes<1||ref.bytes>32*1024*1024)throw Error('The saved object detail descriptor is invalid.');
 const response=await fetchFn(ref.endpoint,{cache:'no-store',credentials:'same-origin',redirect:'error'});
 if(!response.ok||!response.headers.get('content-type')?.includes('application/json'))throw Error('The original saved object details could not be read.');
 const raw=await response.arrayBuffer();
 if(raw.byteLength!==ref.bytes)throw Error('The saved object detail byte count changed.');
 const digest=[...new Uint8Array(await crypto.subtle.digest('SHA-256',raw))].map(value=>value.toString(16).padStart(2,'0')).join('');
 if(digest!==sha)throw Error('The saved object detail content hash changed.');
 const value=JSON.parse(new TextDecoder('utf-8',{fatal:true}).decode(raw)),detail=value?.component;
 if(aggregate){
  if(!['building','group'].includes(aggregate)||value?.schema_version!=='mas-assessment-aggregate-display-detail/1.0'
    ||value.read_starts_calculation!==false||value.aggregate_kind!==aggregate||value.aggregate_id!==ref.aggregate_id
    ||ref.aggregate_id!==(aggregate==='group'?row.group_id:'building')
    ||analysisCanonical(value.accepted_model_ref)!==analysisCanonical(view.accepted_model_ref)
    ||(aggregate==='group'&&value.aggregate?.group_id!==row.group_id))throw Error('The saved aggregate details belong to another model or scope.');
  return value;
 }
 if(value?.schema_version!=='mas-assessment-component-display-detail/1.0'||value.read_starts_calculation!==false||value.instance_id!==row.instance_id
    ||detail?.instance_id!==row.instance_id||analysisCanonical(detail.identity_binding)!==analysisCanonical(row.identity_binding)
    ||analysisCanonical(detail.model_binding)!==analysisCanonical(row.model_binding)
    ||analysisCanonical(value.accepted_model_ref)!==analysisCanonical(view.accepted_model_ref))throw Error('The saved object details belong to another model or object.');
 return value;
}
export function createAssessmentDetailSelection(fetchFn,onChange){
 let current=null;
 return {get current(){return current;},clear(){current=null;},select(view,row){
  if(!view||!row?.detail_ref){current=null;return null;}
  const key=analysisCanonical([view.accepted_model_ref,row.instance_id,row.detail_ref.sha256]);
  if(current?.key===key)return current;
  const selected={key,sha:row.detail_ref.sha256,promise:readAssessmentDetail(fetchFn,view,row)};
  current=selected;
  const settle=(field,value)=>{if(current===selected){selected[field]=value;onChange();}};
  void selected.promise.then(value=>settle('value',value),error=>settle('error',error.message));
  return selected;
 }};
}
export function displayState(row,domain){
 if(row?.display_state==='material_mismatch')return 'material_mismatch';
 if(row?.display_state==='not_assessed')return 'not_assessed';
 const metric=displayMetric(row?.metrics?.[domain],domain);
 if(metric?.total?.status!=='available'&&metric?.known_subtotal?.status==='available')return 'partial';
 if(metric?.status!=='available'&&metric?.total?.status!=='available')return 'numeric_missing';
 return metric?.range?.status==='available'?'available':'comparison_range_missing';
}
export function nativeCapability(view,componentId){
 const value=view?.native_capture_capabilities;
 if(value?.schema_version!=='mas-native-capture-capabilities/1.0'||analysisCanonical(value.catalogue_ref)!==analysisCanonical(view.catalogue?.selected_ref)||!Array.isArray(value.categories))return null;
 const rows=value.categories.filter(row=>row.component_id===componentId);
 return rows.length===1?rows[0]:null;
}
export function renderModelGwpLegend(legend,bounds,intensity,selected){
 const ticks=legend.querySelectorAll(':scope > div > span');
 const available=bounds?.status==='available',single=available&&(bounds.range_kind==='single_value_no_difference_claim'||bounds.lower_lexeme===bounds.upper_lexeme);
 const title=selected?'50-year GWP · '+unitLabel(intensity?.unit??'kgCO2eq/m2 BE'):'Relative functional-range position';
 legend.firstElementChild.textContent=title;legend.hidden=selected&&!available;legend.dataset.single=String(single);
 const midpoint=available?Number(bounds.lower_lexeme)/2+Number(bounds.upper_lexeme)/2:null;
 const labels=available?(single?['','Reference '+fixedTwoDisplay(bounds.lower_display),'']:
  ['Lower '+fixedTwoDisplay(bounds.lower_display),'Midpoint '+fixedTwoDisplay(midpoint.toFixed(2)),'Upper '+fixedTwoDisplay(bounds.upper_display)]):
  ['Lower','Midpoint','Higher'];
 ticks.forEach((tick,i)=>{tick.textContent=labels[i];});
 const percent=available&&!single&&bounds.position_status==='within_reference_set'?markerPercent(bounds):null;
 legend.toggleAttribute('data-marked',percent!==null);
 if(percent!==null)legend.style.setProperty('--selected-gwp-position',percent+'%');
 legend.setAttribute('aria-label',selected?[title,...labels].filter(Boolean).join(' · '):'Relative position within each component’s own comparable GWP range.');
}
export function markerPercent(range){
 if(range?.status!=='available')return null;
 if(range.lower_lexeme===range.upper_lexeme)return 50;
 const marker=range.marker;
 if(typeof marker?.position_percent==='number'&&Number.isFinite(marker.position_percent)&&marker.position_percent>=0&&marker.position_percent<=100)return marker.position_percent;
 const ratio=marker?.position_ratio;
 if(ratio&&Number.isFinite(Number(ratio.numerator))&&Number.isFinite(Number(ratio.denominator))&&Number(ratio.denominator)>0){const percent=100*Number(ratio.numerator)/Number(ratio.denominator);return percent>=0&&percent<=100?percent:null;}
 return null;
}
export function thicknessLabel(slot){
 const bound=slot?.thickness??slot?.quantity_binding?.thickness,legacy=slot?.quantity_binding?.thickness_m_lexeme;
 if(bound?.display_unit==='mm'&&typeof bound.display_value_mm==='string')return `${fixedTwoDisplay(bound.display_value_mm)} mm`;
 const value=bound?.value_lexeme??bound?.display_value??legacy,unit=bound?.unit??(legacy!==undefined?'m':null);
 const match=/^(-?)(\d+)(?:\.(\d+))?$/.exec(typeof value==='string'?value:typeof value==='number'?String(value):'');
 if(match&&(unit==='m'||unit==='mm')){
  // Shift the source decimal to hundredths of mm; no binary-float conversion.
  const places=unit==='m'?5:2,fraction=(match[3]??'').padEnd(places+1,'0');
  let hundredths=BigInt(match[2])*10n**BigInt(places)+BigInt(fraction.slice(0,places));
  if(fraction[places]>='5')hundredths+=1n;
  return `${match[1]&&hundredths!==0n?'-':''}${hundredths/100n}.${String(hundredths%100n).padStart(2,'0')} mm`;
 }
 return slot?.thickness_display??(bound?.display_value?`${bound.display_value} ${bound.unit}`:'Thickness unknown');
}
export function currentScope(view,state,detail=null){
 const instances=view.component_instances.filter(row=>state.component==='building'||row.component_id===state.component).filter(row=>!state.group||row.group_id===state.group);
 const selected=instances.find(row=>row.instance_id===state.instance)??(!state.group&&state.component!=='building'&&instances.length===1?instances[0]:null);
 const instance=selected&&detail?.instance_id===selected.instance_id
  &&analysisCanonical(detail.model_binding)===analysisCanonical(selected.model_binding)?detail:selected;
 const group=view.groups.find(row=>row.group_id===state.group&&row.component_id===state.component)??null;
 const slot=(instance??group)?.slots?.find(row=>row.slot_id===state.slot)??null;
 const source=(slot??instance??group??(state.component==='building'?view.building:null))?.metrics??{},eco=displayMetric(source.ECO,'ECO');
 return {instances,instance,slot,group,metrics:eco===source.ECO?source:{...source,ECO:eco}};
}
// Reconcile only the exact retained Path A command against the original saved publication.
export function completedPublishedAnalysis(view,pending){
 if(pending?.body?.schema_version==='mas-canonical-model-analyze/1.0')return view?.model_analysis?.operation_outcome!=='unknown'&&view?.model_analysis?.analysis_status!=='OUTCOME_UNKNOWN'&&modelAnalysisOutcomeMatches(view?.model_analysis,pending)&&view.model_analysis.state==='COMPLETED'&&analysisCanonical(view.accepted_model_ref)===analysisCanonical(pending.body.accepted_model_ref)&&actionDescriptor(view,pending.body.path_id==='Path_B'?'analyze_path_b':'analyze')?.body.input_context_sha256===pending.body.input_context_sha256;
 const command=pending?.body,action=actionDescriptor(view,'analyze'),saved=view?.saved_result;
 if(pending?.endpoint!=='/api/assessment/analyze'||!action||pending.endpoint!==action.endpoint||command?.schema_version!=='mas-canonical-assessment-analyze/1.0'||command.path_id!=='Path_A')return false;
 if(view.workflow_path!=='path_a'||view.execution?.path_a?.status!=='completed'||!saved||typeof saved.result_id!=='string'||!saved.result_id||!/^[a-f0-9]{64}$/.test(saved.result_sha256??''))return false;
 if(command.input_sha256!==view.input_sha256||command.scope?.project_id!==view.project_id||command.scope?.assessment_session_id!==view.assessment_session_id||command.scope?.snapshot_id!==view.snapshot_id)return false;
 if(command.reference_method)return command.reference_method===view.gwp_reference_method&&typeof view.gwp_reference_result?.result_id==='string'&&/^[a-f0-9]{64}$/.test(view.gwp_reference_result?.result_sha256??'');
 const canonical=value=>JSON.stringify(value,(_key,item)=>object(item)?Object.fromEntries(Object.keys(item).sort().map(key=>[key,item[key]])):item);
 return canonical(command)===canonical(action.body);
}
export function boundTriangles(instance,snapshotId){
 const g=instance?.geometry;
 if(!g||!snapshotId||g.snapshot_id!==(instance.context_binding?.snapshot_id??snapshotId)||!g.document_id||g.document_id!==instance.identity_binding?.document_id||!/^[a-f0-9]{64}$/i.test(g.sha256??g.geometry_sha256??''))return [];
 if(instance.model_binding){const ref=instance.model_binding.accepted_model_ref,scope=ref.scope;if(g.snapshot_id!==scope.snapshot_id||g.project_id!==scope.project_id||g.assessment_session_id!==scope.assessment_session_id||g.instance_id!==instance.instance_id||analysisCanonical(g.native_identity_binding)!==analysisCanonical(instance.identity_binding)||analysisCanonical(g.accepted_model_ref)!==analysisCanonical(ref))return [];}
 const rows=g.triangles??g.whole_wall_triangles??g.whole_wall_geometry?.triangles;
 if(!Array.isArray(rows))return [];
 const triangles=[];
 const coordinate=value=>(typeof value==='number'&&Number.isFinite(value))||(typeof value==='string'&&/^-?(?:0|[1-9]\d*)(?:\.\d+)?(?:[eE][+-]?\d+)?$/.test(value)&&Number.isFinite(Number(value)));
 for(const row of rows){const points=row?.points_native_lexemes??row?.vertices_native_lexemes??row;if(!Array.isArray(points)||points.length!==3||points.some(p=>!Array.isArray(p)||p.length!==3||p.some(v=>!coordinate(v))))return [];triangles.push(points.map(p=>p.map(Number)));}
 return triangles;
}
export function actionDescriptor(view,key){
 const action=view.actions?.[key];
 if(!action||action.enabled!==true||action.method!=='POST'||typeof action.endpoint!=='string'||!/^\/api\/[a-zA-Z0-9/_-]+$/.test(action.endpoint)||!object(action.body))return null;
 return action;
}

export function sourceEvidenceLabel(metric){
 return Array.isArray(metric?.source_evidence)&&metric.source_evidence.some(row=>row?.evidence_maturity==='user_provided'&&row.formal_review_status==='not_independently_verified'&&row.calculation_scope==='provisional_early_screening')?'Provisional early screening · user-provided data; not independently verified.':null;
}

export function optionalOptimizationGoals(optimization){
 const rows=optimization?.optional_objective_definitions;
 if(!Array.isArray(rows))return null;
 const matching=rows.filter(row=>{const value=row?.definition,ref=row?.definition_ref;return value?.schema_version==='mas-optimization-objective-definition/1.0'&&value.objective_definition_id==='component_gwp50_initial_installed_service_net'&&value.version==='1.0.0'&&value.input_schema_version==='mas-discrete-optimization-input/1.2'&&JSON.stringify(value.objectives)===JSON.stringify(['component_gwp_50y_kgco2e','component_initial_installation_net_eur'])&&JSON.stringify(value.objective_units)===JSON.stringify(['kgCO2eq','EUR'])&&JSON.stringify(value.direction)===JSON.stringify(['min','min'])&&value.ENV_study_period_years===50&&value.ENV_basis==='A1-A3+B4+selected_C_excluding_D'&&value.cost_period==='construction_year_0'&&value.cost_basis==='initial_installed_service_net_sum_unique_native_q_times_Mittel'&&value.assessment_lifecycle_cost_definition_changed===false&&ref?.path==='mas-optimization-objective-definition/component_gwp50_initial_installed_service_net/1.0.0'&&/^[a-f0-9]{64}$/.test(ref.sha256??'');});
 if(matching.length!==1)return null;
 const row=matching[0],selected=optimization.selected_objective_definition_ref;
 return {definition_ref:row.definition_ref,version:row.definition.version,selected:!!selected&&selected.path===row.definition_ref.path&&selected.sha256===row.definition_ref.sha256,historical_selection:!!selected&&(selected.path!==row.definition_ref.path||selected.sha256!==row.definition_ref.sha256),
 objectives:[{key:'component_gwp_50y_kgco2e',label:'Minimize 50-year cumulative GWP',unit:'kg CO₂ eq',tooltip:'Component total: A1–A3 + B4 + the selected applicable C modules. Module D stays separate.'},
 {key:'component_initial_installation_net_eur',label:'Minimize initial installation service cost',unit:'€',tooltip:'Component total: actual qualified billing quantity × net installed-service Mittel, summed once. No additional scaffold or later replacement, maintenance, demolition or disposal costs; inseparable source-service coverage is retained.'}]};
}

// Retain the original Owner before submission, including a lost first response.
const analysisCanonical=value=>JSON.stringify(value,(_key,item)=>object(item)?Object.fromEntries(Object.keys(item).sort().map(key=>[key,item[key]])):item);
export function modelAnalysisOutcomeMatches(result,pending){
 const body=pending?.body;
 return body?.schema_version==='mas-canonical-model-analyze/1.0'&&result?.schema_version==='mas-canonical-model-analysis-result/1.0'&&result.original_store_persisted===true&&result.request_id===body.request_id&&result.input_context_sha256===body.input_context_sha256&&result.original_command_sha256===pending.continuation?.original_command_sha256&&analysisCanonical(result.accepted_model_ref)===analysisCanonical(body.accepted_model_ref);
}
// Transport settlement is separate from the immutable partial analysis outcome.
// The original Owner independently verifies this proof before accepting release.
export function releaseOnlyModelAnalysisMatches(result,pending){
 const proof=result?.release_only_reconciliation,origin=proof?.recovery_origin,held=pending?.continuation;
 const retained=result?.unsettled_workflow_refs,rows=proof?.settled_workflows;
 const known=new Set(['NOT_STARTED','PREPARED','COMPLETED','FAILED','INTERRUPTED']);
 return Boolean(modelAnalysisOutcomeMatches(result,pending)&&result.state==='COMPLETED'
  &&result.analysis_status==='OUTCOME_UNKNOWN'&&result.operation_outcome==='unknown'
  &&proof?.schema_version==='mas-canonical-model-analysis-release-proof/1.0'
  &&proof.release_only===true&&proof.read_only_reconciliation===true&&proof.old_request_replayed===false
  &&proof.original_command_sha256===held.original_command_sha256&&/^[a-f0-9]{64}$/.test(proof.original_response_sha256??'')
  &&Number.isSafeInteger(origin?.owner_pid)&&origin.owner_pid>0&&/^[a-f0-9]{32}$/.test(origin.transport_instance_id??'')
  &&origin.owner_pid===held.expected_owner_pid&&origin.transport_instance_id===held.expected_owner_session_id
  &&Array.isArray(retained)&&retained.length&&Array.isArray(rows)&&rows.length===retained.length
  &&new Set(rows.map(row=>row?.run_id)).size===rows.length
  &&rows.every((row,index)=>row?.instance_id===retained[index]?.instance_id&&row?.run_id===retained[index]?.run_id
    &&Number.isSafeInteger(row.revision)&&row.revision>=0&&known.has(row.assessment_state)
    &&known.has(row.domain_states?.ENV)&&known.has(row.domain_states?.ECO)
    &&Array.isArray(row.operations)&&row.operations.every(op=>typeof op?.operation_id==='string'&&op.operation_id&&known.has(op.state))));
}
export function interruptedModelAnalysis(view,body,commandHash=null){
 const result=view?.model_analysis;
 return body?.schema_version==='mas-canonical-model-analyze/1.0'&&result?.schema_version==='mas-canonical-model-analysis-result/1.0'
  &&['INTERRUPTED','FAILED'].includes(result.state)&&result.request_id===body.request_id&&result.path_id===body.path_id
  &&result.input_context_sha256===body.input_context_sha256&&analysisCanonical(result.accepted_model_ref)===analysisCanonical(body.accepted_model_ref)
  &&/^[a-f0-9]{64}$/.test(result.original_command_sha256??'')&&(commandHash===null||result.original_command_sha256===commandHash);
}
export function failedModelAnalysis(view,pending){
 return view?.model_analysis?.state==='FAILED'&&typeof pending?.continuation?.original_command_sha256==='string'
  &&interruptedModelAnalysis(view,pending.body,pending.continuation.original_command_sha256);
}
export async function preDispatchModelFailureMatches(result,pending){
 const body=pending?.body,held=pending?.continuation,ref=body?.accepted_model_ref;
 const origin=result?.recovery_origin,head=result?.model_head_observation;
 if(!(object(ref?.scope)&&held&&body.schema_version==='mas-canonical-model-analyze/1.0'
  &&result?.schema_version==='mas-canonical-model-analysis-operation-observation/1.0'
  &&result.state==='FAILED'&&result.operation_outcome==='settled'&&result.original_intent_persisted===true
  &&result.failed_before_any_scientific_dispatch===true&&result.scientific_results_claimed===false&&result.analysis_completed===false
  &&Array.isArray(result.scientific_input_refs)&&result.scientific_input_refs.length===0
  &&result.request_id===body.request_id&&result.original_command_sha256===held.original_command_sha256
  &&result.input_context_sha256===body.input_context_sha256&&analysisCanonical(result.accepted_model_ref)===analysisCanonical(ref)
  &&analysisCanonical(result.scope)===analysisCanonical(ref.scope)&&analysisCanonical(head?.accepted_model_ref)===analysisCanonical(ref)
  &&head?.component_input_count===0&&/^[a-f0-9]{64}$/.test(head.value_sha256??'')
  &&result.read_only_reconciliation===true&&result.old_request_replayed===false&&result.original_transport_http_status===503
  &&/^[a-f0-9]{64}$/.test(result.original_transport_response_sha256??'')
  &&origin?.owner_pid===held.expected_owner_pid&&origin?.transport_instance_id===held.expected_owner_session_id))return false;
 const intentHash=await analysisHash({...body,schema_version:'mas-canonical-model-analysis-intent/1.0'});
 const intent=analysisCanonical({preparation_id:'model-analysis-intent:'+intentHash,input_sha256:intentHash,scope:ref.scope});
 return analysisCanonical(result.intent_ref)===intent&&analysisCanonical(head.analysis_intent_ref)===intent;
}
export function retainedAnalysisUnknown(view,pending,notice){
 const body=pending?.body,held=pending?.continuation;
 if(typeof body?.request_id!=='string'||!held||notice?.analysis?.request_id===body.request_id&&['Running','Paused'].includes(notice.analysis.status))return false;
 // A matching current partial summary still needs one original-operation read.
 // Archiving it here would prevent the Owner's read-only settlement check.
 if(failedModelAnalysis(view,pending))return false;
 if(modelAnalysisOutcomeMatches(view?.model_analysis,pending)
  &&view.model_analysis.analysis_status==='OUTCOME_UNKNOWN'&&view.model_analysis.operation_outcome==='unknown'
  &&currentAnalysisContext(view,pending))return false;
 // The stopped summary may be published before the original response becomes readable.
 if(view?.model_analysis?.analysis_status==='STOPPED'&&currentAnalysisContext(view,pending)
  &&completedPublishedAnalysis(view,pending))return false;
 if(interruptedModelAnalysis(view,body,held.original_command_sha256))return true;
 if(modelAnalysisOutcomeMatches(view?.model_analysis,pending)&&view.model_analysis.state==='COMPLETED'
  &&view.model_analysis.path_id===body.path_id&&analysisCanonical(view.accepted_model_ref)===analysisCanonical(body.accepted_model_ref))return true;
 const scope=body.accepted_model_ref?.scope??body.scope;
 return notice?.starts_calculation===false&&scope?.project_id===notice.binding?.project_id
  &&scope?.assessment_session_id===notice.binding?.assessment_session_id
  &&Number.isSafeInteger(notice.owner_pid)&&/^[a-f0-9]{32}$/.test(notice.owner_session_id??'')
  &&Number.isSafeInteger(held.expected_owner_pid)&&/^[a-f0-9]{32}$/.test(held.expected_owner_session_id??'')
  &&(held.expected_owner_pid!==notice.owner_pid||held.expected_owner_session_id!==notice.owner_session_id)
  &&Array.isArray(notice.operations)&&notice.operations.some(row=>row.operation==='unified_assessment_analyze'&&row.request_id===body.request_id
     &&row.state==='unknown'&&row.response_ready===false);
}
export function analysisCommandsOverlap(original,action){
 const prior=original?.body,next=action?.body;
 if(!prior||!next)return false;
 const priorScope=prior.accepted_model_ref?.scope??prior.scope,nextScope=next.accepted_model_ref?.scope??next.scope;
 if(priorScope?.project_id!==nextScope?.project_id||priorScope?.assessment_session_id!==nextScope?.assessment_session_id)return false;
 const {request_id:priorID,operation_generation_sha256:priorGeneration,...priorInput}=prior,{request_id:nextID,operation_generation_sha256:nextGeneration,...nextInput}=next;
 return (typeof priorID==='string'&&priorID===nextID)||analysisCanonical(priorInput)===analysisCanonical(nextInput);
}
export function savedMetricStatus(metric,execution={}){
 const saved=execution.has_saved_result===true||metric?.total?.status==='available'||metric?.known_subtotal?.status==='available';
 const operation=execution.operation_status;
 if(operation==='FAILED')return saved?'Saved data · Latest calculation failed':'Calculation failed';
 if(operation==='RUNNING')return saved?'Saved data · Updating':'Calculating';
 if(operation==='QUEUED'||operation==='PREPARED')return saved?'Saved data · Update pending':'Waiting to calculate';
 if(operation==='OUTCOME_UNKNOWN')return saved?'Saved data · Operation awaiting recovery':'Operation awaiting recovery';
 if(metric?.total?.status==='available')return 'Complete data';
 if(metric?.known_subtotal?.status==='available')return 'Known data · Incomplete coverage';
 if(metric?.status==='available')return 'Saved data';
 if(saved||operation==='COMPLETED')return 'Calculated · No usable total';
 if(operation==='NOT_STARTED')return 'Not calculated';
 return 'No saved data';
}

export function currentAnalysisContext(view,pending){
 const body=pending?.body;
 if(body?.schema_version==='mas-canonical-model-analyze/1.0'){
  const current=actionDescriptor(view,body.path_id==='Path_B'?'analyze_path_b':'analyze')?.body;
  return analysisCanonical(body.accepted_model_ref)===analysisCanonical(view.accepted_model_ref)&&body.input_context_sha256===current?.input_context_sha256&&(body.operation_generation_sha256??null)===(current?.operation_generation_sha256??null)&&(body.execution_policy??null)===(current?.execution_policy??null);
 }
 if(body?.reference_method)return (view.component_instances??[]).some(row=>analysisCanonical(row.preparation_ref)===analysisCanonical(Object.fromEntries(['preparation_id','input_sha256','scope'].map(key=>[key,body[key]])))&&actionDescriptor(row,'refresh_gwp_reference')?.body.reference_dependency_sha256===body.reference_dependency_sha256);
 const current=actionDescriptor(view,body?.path_id==='Path_B'?'analyze_path_b':'analyze')?.body;
 return body?.schema_version==='mas-canonical-assessment-analyze/1.0'&&current?.schema_version===body.schema_version
  &&['preparation_id','input_sha256','scope'].every(key=>analysisCanonical(body[key])===analysisCanonical(current[key]))
  &&(body.operation_generation_sha256??null)===(current.operation_generation_sha256??null);
}
async function analysisHash(body){return [...new Uint8Array(await crypto.subtle.digest('SHA-256',new TextEncoder().encode(analysisCanonical(body))))].map(value=>value.toString(16).padStart(2,'0')).join('');}
export async function analysisProxyRefusalMatches(result,serializedBody){
 if(!object(result)||Object.keys(result).sort().join(',')!=='detail,phase,request_body_sha256,schema_version,status,upstream_forwarded'||result.schema_version!=='mas-display-analysis-command-refusal/1.0'||result.status!=='refused'||result.detail!=='UNIFIED_ASSESSMENT_CLOSED_COMMAND_REQUIRED'||result.phase!=='before_upstream_forward'||result.upstream_forwarded!==false||typeof serializedBody!=='string')return false;
 const hash=[...new Uint8Array(await crypto.subtle.digest('SHA-256',new TextEncoder().encode(serializedBody)))].map(value=>value.toString(16).padStart(2,'0')).join('');
 return result.request_body_sha256===hash;
}
export async function bindAnalysisContinuation(action,owner){
 const model=action?.body?.schema_version==='mas-canonical-model-analyze/1.0',scope=model?action.body.accepted_model_ref?.scope:action?.body?.scope,selected=owner?.assessment_scope;
 if(action?.endpoint!=='/api/assessment/analyze'||!['mas-canonical-model-analyze/1.0','mas-canonical-assessment-analyze/1.0'].includes(action.body?.schema_version)||owner?.schema_version!=='mas-canonical-binding-read-owner/1.0'||owner.status!=='available'||!Number.isSafeInteger(owner.owner_pid)||owner.owner_pid<=0||!/^[a-f0-9]{32}$/.test(owner.transport_instance_id??'')||!scope||!selected||['project_id','assessment_session_id','catalogue_ref'].some(key=>analysisCanonical(scope[key])!==analysisCanonical(selected[key])))throw Error('The exact original analysis Owner and project scope are unavailable. Analysis has not been sent.');
 return {endpoint:action.endpoint,body:action.body,continuation:{expected_owner_pid:owner.owner_pid,expected_owner_session_id:owner.transport_instance_id,original_command_sha256:await analysisHash(action.body)}};
}
export async function analysisOperation(pending,action='read',currentOwner=null,controlRevision=null){
 const held=pending?.continuation;
 const controlled=['pause','resume','end'].includes(action),liveControl=controlled||action==='stop';
 if(pending?.endpoint!=='/api/assessment/analyze'||!['mas-canonical-model-analyze/1.0','mas-canonical-assessment-analyze/1.0'].includes(pending.body?.schema_version)||!held||!Number.isSafeInteger(held.expected_owner_pid)||held.expected_owner_pid<=0||!/^[a-f0-9]{32}$/.test(held.expected_owner_session_id??'')||held.original_command_sha256!==await analysisHash(pending.body)||!liveControl&&!['read','release'].includes(action))throw Error('The original analysis continuation identity is unavailable or changed. Refresh saved results; do not submit analysis again.');
 if(liveControl&&(pending.body.schema_version!=='mas-canonical-model-analyze/1.0'||!currentOwner))throw Error('The current model analysis Owner is unavailable.');
 if(controlled&&(!Number.isSafeInteger(controlRevision)||controlRevision<0))throw Error('Read the current task status before sending a control.');
 const result={expected_owner_pid:held.expected_owner_pid,expected_owner_session_id:held.expected_owner_session_id,operation:'unified_assessment_analyze',command:pending.body,action};
 if(controlled)result.control_revision=controlRevision;
 if(currentOwner){
  const current=(await bindAnalysisContinuation(pending,currentOwner)).continuation;
  if(current.expected_owner_pid!==held.expected_owner_pid||current.expected_owner_session_id!==held.expected_owner_session_id){
   if(liveControl)throw Error('The original analysis Owner has changed.');
   result.original_owner_origin={owner_pid:held.expected_owner_pid,transport_instance_id:held.expected_owner_session_id};
   result.expected_owner_pid=current.expected_owner_pid;result.expected_owner_session_id=current.expected_owner_session_id;
  }
 }
 return result;
}

export function currentModelStop(view,notice,pending=null){
 const run=notice?.analysis,ref=view?.accepted_model_ref;
 const hasControls=Number.isSafeInteger(run?.control_revision)&&run.control_revision>=0&&Array.isArray(run.available_controls);
 if(!['Running','Paused'].includes(run?.status)||!(hasControls||run.stop_available===true||run.stop_requested===true)||!ref||!run.request_id
   ||analysisCanonical(run.accepted_model_ref)!==analysisCanonical(ref)||!notice.operations?.some(row=>
    row.operation==='unified_assessment_analyze'&&row.request_id===run.request_id&&row.state==='running'&&row.response_ready===false))return null;
 const action=['analyze','analyze_path_b'].map(key=>actionDescriptor(view,key)).find(row=>
  row?.endpoint==='/api/assessment/analyze'&&row.body?.schema_version==='mas-canonical-model-analyze/1.0'
  &&row.body.request_id===run.request_id&&analysisCanonical(row.body.accepted_model_ref)===analysisCanonical(ref));
 if(!action)return null;
 const owned=pending?.body.request_id===run.request_id?pending:null;
 if(owned&&(analysisCanonical(owned.body)!==analysisCanonical(action.body)||owned.continuation?.expected_owner_pid!==notice.owner_pid
  ||owned.continuation?.expected_owner_session_id!==notice.owner_session_id))return null;
 const controls=hasControls?run.available_controls.filter(value=>['pause','resume','end'].includes(value)):run.stop_available===true?['end']:[];
 return {action,owned,request_id:run.request_id,owner_pid:notice.owner_pid,owner_session_id:notice.owner_session_id,
  requested:run.stop_requested===true,pause_requested:run.pause_requested===true,status:run.status,
  control_revision:hasControls?run.control_revision:null,controls};
}

export async function recoverOriginalReferenceAnalysis(view,owner){
 const recovery=owner?.original_analysis_recovery;
 if(recovery?.schema_version!=='mas-original-analysis-recovery-locators/1.0')return null;
 if(!Array.isArray(recovery.operations)||recovery.operations.length>32)throw Error('The original analysis recovery inventory is invalid.');
 const matches=recovery.operations.filter(row=>row?.operation==='unified_assessment_analyze'&&row.command?.schema_version==='mas-canonical-assessment-analyze/1.0'&&typeof row.command.reference_method==='string'&&
  (view.component_instances??[]).some(item=>analysisCanonical(item.preparation_ref)===analysisCanonical(row.scientific_input_ref)&&analysisCanonical(row.scientific_input_ref)===analysisCanonical(Object.fromEntries(['preparation_id','scope','input_sha256'].map(key=>[key,row.command[key]])))));
 if(matches.length>1)throw Error('More than one original reference operation matches this model. Keep the original operation selection; no analysis was sent.');
 if(!matches.length)return null;
 const row=matches[0],origin=row.original_owner_origin;
 const action={endpoint:'/api/assessment/analyze',body:row.command};
 if(!origin||Object.keys(origin).sort().join(',')!=='owner_pid,transport_instance_id'||!Number.isSafeInteger(origin.owner_pid)||origin.owner_pid<=0||!/^[a-f0-9]{32}$/.test(origin.transport_instance_id??'')||row.original_command_sha256!==await analysisHash(row.command))throw Error('The exact retained original reference identity is unavailable.');
 await bindAnalysisContinuation(action,owner);
 return {...action,continuation:{expected_owner_pid:origin.owner_pid,expected_owner_session_id:origin.transport_instance_id,original_command_sha256:row.original_command_sha256}};
}

// Bounded read-only table helpers reused from the installed R3 Run details.
const _rdText=value=>value==null?'Not recorded':String(value);
const _rdElement=(doc,tag,value,className)=>{const node=doc.createElement(tag);if(value!==undefined)node.textContent=_rdText(value);if(className)node.className=className;return node;};
const _rdNamed=(doc,tag,id,value,className)=>{const node=_rdElement(doc,tag,value,className);node.id=id;return node;};
function _rdTable(doc, summary, id, headings, open = false) {
  const detail = _rdElement(doc, 'details'); detail.open = open;
  detail.id = id + '-detail';
  detail.append(_rdElement(doc, 'summary', summary));
  const wrap = _rdElement(doc, 'div', undefined, 'table-wrap'), table = _rdElement(doc, 'table'), head = _rdElement(doc, 'thead'), line = _rdElement(doc, 'tr');
  for (const label of headings) { const th = _rdElement(doc, 'th', label); th.scope = 'col'; line.append(th); }
  head.append(line); table.append(head, _rdNamed(doc, 'tbody', id)); wrap.append(table); detail.append(wrap);
  if (id === 'autonomous-role-rows') {
    table.className = 'role-status-table'; table.setAttribute('role', 'table');
    table.setAttribute('aria-label', 'Role tasks and scientific results');
    head.setAttribute('role', 'rowgroup'); line.setAttribute('role', 'row');
    for (const th of line.children) th.setAttribute('role', 'columnheader');
    table.children[1].setAttribute('role', 'rowgroup');
  }
  return detail;
}

function _rdRows(doc, id, data, columns, empty) {
  const container = doc.getElementById(id); if (!container) return;
  const roleLabels = id === 'autonomous-role-rows' ? ['Role', 'Task state', 'Scientific result', 'Execution and reuse facts', 'Reason'] : null;
  const rendered = data.map(row => {
    const tr = _rdElement(doc, 'tr'); if (roleLabels) tr.setAttribute('role', 'row');
    columns.forEach((column, index) => {
      const td = _rdElement(doc, 'td');
      if (roleLabels) {
        td.setAttribute('role', 'cell');
        const label = _rdElement(doc, 'span', roleLabels[index], 'role-cell-label'); label.setAttribute('aria-hidden', 'true');
        td.append(label, _rdElement(doc, 'span', column(row), 'role-cell-value'));
      } else td.textContent = _rdText(column(row));
      tr.append(td);
    });
    return tr;
  });
  if (!rendered.length) { const tr = _rdElement(doc, 'tr'), td = _rdElement(doc, 'td', empty); td.setAttribute('colspan', String(columns.length)); if (roleLabels) { tr.setAttribute('role', 'row'); td.setAttribute('role', 'cell'); } tr.append(td); rendered.push(tr); }
  container.replaceChildren(...rendered);
}

// Consume only the Owner's saved pair; selecting a run never requests work.
export function modelRoleRuns(view){
 const analysis=view?.model_analysis;
 if(!analysis)return {status:'not_recorded',runs:[],rejected:0};
 const sameModel=analysisCanonical(analysis.accepted_model_ref)===analysisCanonical(view.accepted_model_ref);
 const currentAction=actionDescriptor(view,analysis.path_id==='Path_B'?'analyze_path_b':'analyze');
 const current=sameModel&&analysis.context_status!=='saved_under_previous_project_inputs'&&Boolean(currentAction)&&
  analysis.input_context_sha256===currentAction.body.input_context_sha256;
 if(analysis.path_id==='Path_A')return {status:'path_a',current,runs:[],rejected:0,analysis};
 if(analysis.path_id!=='Path_B'||analysis.schema_version!=='mas-canonical-model-analysis-result/1.0'||(analysis.original_store_persisted!==true&&!['RUNNING','PREPARED'].includes(analysis.state)))
  return {status:'not_recorded',runs:[],rejected:0};
 const saved=Array.isArray(view.saved_role_publications)?view.saved_role_publications.filter(row=>object(row)&&analysisCanonical(row.accepted_model_ref)===analysisCanonical(view.accepted_model_ref)):[];
 const refs=saved.length?saved.map(row=>row.scientific_input_ref):(analysis.scientific_input_refs??[]),runs=[],outcomes=saved.length?saved:(analysis.workflow_outcomes??[]);let rejected=0;
 for(const item of outcomes){
  const pair=item?.agent_run,run=pair?.state,command=run?.command,freeze=command?.freeze_ref;
  const history=pair?.schema_version==='mas-canonical-role-display/1.0'?pair.agent_run_ref:null;
  const exactHistory=history?.schema_version==='mas-canonical-path-b-workflow-reference/1.0'&&
   history.run_id===run?.run_id&&history.revision===run?.revision&&Number.isInteger(history.revision)&&history.revision>=0&&
   /^[a-f0-9]{64}$/.test(history.command_sha256)&&/^[a-f0-9]{64}$/.test(history.state_sha256);
  const inputs=refs.filter(ref=>ref?.scope?.component_instance_id===item.instance_id);
  const ref=inputs.length===1?inputs[0]:null,identity=freeze?.identity,instances=command?.instance_refs;
  const valid=ref&&run?.schema_version==='mas-agent-run-state/1.0'&&typeof run.run_id==='string'&&
   command?.workflow_path==='path_b'&&freeze?.sha256===ref.input_sha256&&freeze?.record_sha256===ref.input_sha256&&
   ['project_id','assessment_session_id','snapshot_id','catalogue_ref'].every(key=>analysisCanonical(identity?.[key])===analysisCanonical(ref.scope[key]))&&
   ['project_id','assessment_session_id','catalogue_ref','native_document_unique_id'].every(key=>analysisCanonical(ref.scope[key])===analysisCanonical(analysis.accepted_model_ref?.scope?.[key]))&&
   Array.isArray(instances)&&instances.length===1&&instances[0].instance_id===item.instance_id&&
   instances[0].identity_binding?.document_id===ref.scope.native_document_unique_id&&
   instances[0].identity_binding?.element_unique_id===item.instance_id&&object(run.roles)&&
   (exactHistory||Array.isArray(pair.events)&&pair.events.every(event=>event?.schema_version==='mas-agent-run-event/1.0'&&event.run_id===run.run_id&&
    Number.isInteger(event.revision)&&event.revision<=run.revision&&(!event.role_id||object(run.roles[event.role_id]))));
  if(!valid){rejected++;continue;}
  if(outcomes.filter(row=>row?.instance_id===item.instance_id).length!==1){rejected++;continue;}
  const instance=sameModel?(view.component_instances??[]).find(row=>row.instance_id===item.instance_id):null;
  if(sameModel&&!instance){rejected++;continue;}
  runs.push({instance_id:item.instance_id,label:instance?.display_name??instance?.name??SINGULAR_LABELS[instances[0].component_id]??'Saved object',
   current,preparation_ref:ref,pair,history:exactHistory?history:null});
 }
 return {status:runs.length?'path_b':'not_recorded',current,runs,rejected,analysis};
}

const deferredRoleDetails=new WeakMap();
export async function readSavedRoleHistory(fetchFn,acceptedModelRef,instanceId,reference){
 const response=await fetchFn('/api/project-data/context',{method:'POST',cache:'no-store',credentials:'same-origin',redirect:'error',
  headers:{'Content-Type':'application/json'},body:JSON.stringify({schema_version:'mas-read-saved-role-history/1.0',
   accepted_model_ref:acceptedModelRef,instance_id:instanceId,agent_run_ref:reference})});
 const value=await response.json(),events=value?.events;
 if(!response.ok||value.status!=='saved_role_history'||value.read_starts_calculation!==false||
    analysisCanonical(value.agent_run_ref)!==analysisCanonical(reference)||!Array.isArray(events)||
    events.length!==reference.revision+1||!events.every((event,index)=>event?.schema_version==='mas-agent-run-event/1.0'&&
      event.run_id===reference.run_id&&event.revision===index))
  throw Error('The exact saved role history could not be read.');
 return events;
}
export function renderModelRunDetails(doc,container,view,{preferredInstanceId=null,loadDetail=readAssessmentDetail.bind(null,globalThis.fetch)}={}){
 const selected=preferredInstanceId??container.dataset.runInstance??null;
 const deferred=view?.publication_read?.component_details_separate===true&&view.model_analysis?.path_id==='Path_B';
 const roleIds=new Set(deferred?[...(view.saved_role_publications??[]).filter(row=>analysisCanonical(row.accepted_model_ref)===analysisCanonical(view.accepted_model_ref)),
  ...(view.model_analysis.workflow_outcomes??[]).filter(row=>row.agent_run_detail_separate===true)].map(row=>row.instance_id):[]);
 const deferredRows=deferred?view.component_instances.filter(row=>row.detail_ref&&roleIds.has(row.instance_id)):[];
 const target=deferredRows.find(row=>row.instance_id===selected)??deferredRows[0];
 const previous=deferredRoleDetails.get(container),held=target&&previous?.sha===target.detail_ref.sha256?previous:null;
 if(!held)deferredRoleDetails.delete(container);
 const value=held?.value;
 const projection=modelRoleRuns(value?{...view,saved_role_publications:value.saved_role_publications,
  model_analysis:{...view.model_analysis,workflow_outcomes:value.workflow_outcomes}}:view);
 const wasOpen=container.firstElementChild?.open===true;
 const root=_rdElement(doc,'details');root.open=wasOpen;root.id='model-role-run-details';
 root.append(_rdElement(doc,'summary','Run details · saved MAS execution'));container.replaceChildren(root);
 const note=text=>root.append(_rdElement(doc,'p',text,'workspace-caption'));
 if(projection.status==='path_a'){
  note((projection.current?'Current saved analysis':'Historical saved analysis')+' · Path A · Agent 0. No MAS role decisions or role events are produced by this deterministic path.');return;
 }
 if(view?.execution_diagnostics?.some(row=>row.status==='technical_failure'))note('The original analysis retains a technical publication failure. Saved role records are shown separately; its consumed response is unchanged.');
 if(target){
  const chooser=_rdElement(doc,'label','Object run '),select=_rdElement(doc,'select');select.setAttribute('aria-label','Saved MAS object run');
  for(const row of deferredRows){const option=_rdElement(doc,'option',row.display_name??row.instance_id);option.value=row.instance_id;select.append(option);}
  chooser.append(select);root.append(chooser);select.value=target.instance_id;container.dataset.runInstance=target.instance_id;
  const rerender=id=>renderModelRunDetails(doc,container,view,{preferredInstanceId:id,loadDetail});
  select.addEventListener('change',()=>rerender(select.value));
  if(!value){
   note(held?.error??'Open this section to read the selected object’s saved role evidence.');
   const refresh=()=>{if(container.firstElementChild===root)rerender(target.instance_id);};
   if(held)held.refresh=refresh;
   const load=()=>{
    if(!root.open||deferredRoleDetails.get(container)?.sha===target.detail_ref.sha256)return;
    const request={sha:target.detail_ref.sha256,refresh};deferredRoleDetails.set(container,request);
    const settle=(key,result)=>{
     if(deferredRoleDetails.get(container)!==request)return;
     request[key]=result;
     request.refresh();
    };
    void loadDetail(view,target).then(result=>settle('value',result),error=>settle('error',error.message));
   };
   root.addEventListener('toggle',load);load();return;
  }
 }
 if(!projection.runs.length){if(view?.role_publication_status?.some(row=>row.status==='technical_failure'))note('The original saved role publication could not be read under its exact binding. This is a technical publication failure, not missing material evidence.');note('No saved MAS role-event publication is available for this model. Selecting or refreshing this view does not start a run.');return;}
 note(projection.current?'Current accepted model · saved project inputs.':'Historical run · earlier model or project inputs. Current geometry and values are not replaced.');
 if(projection.analysis.original_store_persisted!==true)note('Model analysis is in progress. Saved role revisions and independent results can be shown; completion is not yet confirmed.');
 note('MAS role decisions and handoffs use the original Owner results. LLM inference and formal search are disabled.');
 if(projection.rejected)note('Some saved run entries could not be joined to their exact instance and frozen input. Their events are not shown.');
 const run=projection.runs.find(row=>row.instance_id===selected)??projection.runs[0];
 if(!target){
  const chooser=_rdElement(doc,'label','Object run '),select=_rdElement(doc,'select');select.setAttribute('aria-label','Saved MAS object run');
  projection.runs.forEach((item,index)=>{const option=_rdElement(doc,'option',item.label+' · '+(index+1));option.value=item.instance_id;select.append(option);});chooser.append(select);root.append(chooser);
  select.value=run.instance_id;container.dataset.runInstance=run.instance_id;
  select.addEventListener('change',()=>renderModelRunDetails(doc,container,view,{preferredInstanceId:select.value}));
 }
 note('Object: '+run.label+' · Frozen scientific input · '+(run.current?'current referenced inputs':'historical referenced inputs')+'.');
 const reuse=view.component_instances?.find(row=>row.instance_id===run.instance_id)?.scientific_reuse;
 if(reuse)note('Scientific reuse · ENV: '+(reuse.ENV_whole_result_reused?'saved whole result':reuse.ENV_slots_reused+' / '+reuse.ENV_slots_total+' saved Sub-Components')+
  ' · LCC: '+(reuse.ECO_whole_result_reused?'saved whole result':'see saved cost execution')+'. Agent task reuse is a separate count.');
 const reasonLabels={CURRENT_ORIGINAL_OWNER_RESULT:'Saved original Owner result reused',MATCHING_CURRENT_DEPENDENCIES:'Matching current dependencies reused',
  MATCHING_PREDECESSOR_DEPENDENCIES:'Matching predecessor dependencies reused',SCOPED_EVIDENCE_OR_REVIEW_MISSING:'Scoped evidence is still needed',
  FORMAL_SOLVER_AND_LLM_DISABLED:'Formal search and LLM inference are disabled',EXACT_ROLE_INPUTS_READY:'Exact owning inputs are ready'};
 const human=value=>reasonLabels[value]??_rdText(value).replace(/\b[0-9a-f]{64}\b/gi,'[exact reference in Evidence]').replaceAll('_',' ').replaceAll(':',' · ');
 const roles=Object.entries(run.pair.state.roles).map(([id,row])=>({id,...row}));
 root.append(_rdTable(doc,'Role decisions and dependent handoffs','model-role-rows',['Role','Decision','Result','Dependencies','Reason'],true));
 _rdRows(doc,'model-role-rows',roles,[row=>human(row.id),row=>human(row.decision),row=>human(row.result_status),
  row=>Object.keys(row.dependencies??{}).map(human).join(', ')||'No explicit dependency recorded',row=>human(row.reason)],'No role decision is recorded.');
 const renderEvents=events=>{
  root.append(_rdTable(doc,'Recorded execution events','model-role-event-rows',['Event','Role','Decision','Reason']));
  _rdRows(doc,'model-role-event-rows',events,[row=>human(row.event_type),row=>row.role_id?human(row.role_id):'Run coordinator',
   row=>row.details?.decision?human(row.details.decision):'Recorded transition',row=>row.details?.reason?human(row.details.reason):'See exact saved event evidence'],
   'No event is recorded for this exact run.');
 };
 if(run.history){
  const button=_rdElement(doc,'button','Read recorded execution events');button.type='button';root.append(button);
  button.addEventListener('click',async()=>{
   button.disabled=true;
   try{
    const events=await readSavedRoleHistory(globalThis.fetch,projection.analysis.accepted_model_ref,run.instance_id,run.history);
    if(container.firstElementChild!==root)return;
    button.remove();renderEvents(events);
   }catch(error){if(container.firstElementChild===root){note(error.message);button.disabled=false;}}
  });
 }else renderEvents(run.pair.events);
 const evidence=_rdElement(doc,'details'),heading=_rdElement(doc,'summary','Technical evidence · exact original references');evidence.append(heading);
 evidence.addEventListener('toggle',()=>{
  evidence.replaceChildren(heading);
  if(evidence.open)evidence.append(_rdElement(doc,'pre',JSON.stringify({read_only:true,current:run.current,accepted_model_ref:projection.analysis.accepted_model_ref,
   input_context_sha256:projection.analysis.input_context_sha256,instance_id:run.instance_id,preparation_ref:run.preparation_ref,
   freeze_ref:run.pair.state.command.freeze_ref,state:run.pair.state,
   ...(run.history?{agent_run_ref:run.history}:{events:run.pair.events})},null,2)));
 });root.append(evidence);
}
