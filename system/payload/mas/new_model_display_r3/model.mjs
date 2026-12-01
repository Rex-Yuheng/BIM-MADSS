import {uiText, identityLabel, materialLabel, evidenceJson, englishDom, preservePresentation} from './agent-run-model.mjs';
import {bindEcoObservation,unavailableCostRead,buildEligibleEcoCommand,ecoKey,renderCostView,readEcoResponse,displayDecimal,displayQuantity,displayThickness,bindThicknessApplicability,bindStateThicknessApplicability,unconfirmedThicknessRead,environmentalBindingImpacts,materialBindingImpacts,renderThicknessApplicability,ecoEligibilityNotice} from './cost-view.mjs';
import {mountProjectAssessmentView} from './project-assessment-view.mjs';
import {mountAutonomousRunView} from './autonomous-run-view.mjs';

const $=id=>document.getElementById(id);
const labels={COMPONENT:'Whole external wall',CORE:'Loadbearing structure',EXTF:'Exterior finish',INSL:'Insulation',INTF:'Interior finish'};
const roles=Object.keys(labels);
const element=(tag,text,cls)=>{const node=document.createElement(tag);if(text!==undefined)node.textContent=uiText(text);if(cls)node.className=cls;return node;};
const number=displayDecimal;
const statusText=value=>({complete:'Complete result',partial:'Partly available',eligible_complete:'Complete result',prepared:'Captured; calculation pending',prepared_not_executed:'Captured; calculation pending',unavailable:'Unavailable'}[value]??value??'Waiting for capture');
const short=value=>typeof value==='string'?value.slice(0,12)+'…':'Not supplied';
let collection=null,selectedId=null,busy=false,readConfirmed=false,lastCommand=null,workspace=null;let collectionReadSequence=0;
const costObservations=new Map();let costReadSequence=0,lastCostCommand=null;

const wallList=state=>Array.isArray(state?.walls)?state.walls:[];
export function selectedWall(state,id){return wallList(state).find(row=>row.wall_unique_id===id)??null;}
export function compareRows(state){return roles.map(role=>({role,walls:wallList(state).map(wall=>({wall_unique_id:wall.wall_unique_id,panel:wall.state?.display?.panels?.find(panel=>panel.role===role)??null}))}));}
export function buildCommand(operation,wall,requestId){
 if(!wall||!(/^[A-Za-z0-9_.:-]{1,160}$/).test(wall.wall_unique_id??'')||!['execute','freeze'].includes(operation))return null;
 const state=wall.state??{},hash=operation==='execute'?state.preparation?.preparation_sha256:state.current_design&&state.owner_pin?.sha256;
 if(typeof hash!=='string'||!/^[a-f0-9]{64}$/.test(hash)||state.status==='unavailable'&&!(operation==='freeze'&&state.current_design&&state.current_design_qualification?.existing_ENV_result_retained===true))return null;
 return {request_id:requestId,wall_unique_id:wall.wall_unique_id,[operation==='execute'?'expected_preparation_sha256':'expected_current_design_result_sha256']:hash};
}
export function buildQualifiedCurrentCommand(operation,wall,requestId,thicknessView){
 if(operation==='execute'&&(environmentalBindingImpacts(thicknessView).length||thicknessView?.status==='bound'&&thicknessView.decision.eligibility.independent_env_eligible!==true))return null;
 return buildCommand(operation,wall,requestId);
}
function wallThicknessView(wall){const stateView=bindStateThicknessApplicability(wall);if(stateView.status==='bound')return readConfirmed?stateView:unconfirmedThicknessRead(stateView);const observation=costObservations.get(wall?.wall_unique_id),view=bindThicknessApplicability(wall,observation?.packet);return observation?.readError?unconfirmedThicknessRead(view):view;}
export function commandNotice(operation,status,result){
 if(status>=200&&status<300&&(status===202||result?.status==='pending'))return {text:'This object request is still processing. Published results are read without resubmitting the request.',error:false};
 if(status>=200&&status<300)return {text:operation==='execute'?'The selected-object calculation returned. Its original result state is shown below.':'The selected-object Path B freeze returned. Other objects and previous freezes remain separate.',error:false};
 return {text:'This operation has not completed: '+(result?.detail??result?.reason??'Review the current original state.'),error:true};
}
function wallName(wall){const state=wall?.state??{},native=state.preparation?.native_binding;return identityLabel(native?.wall_type?.name??state.display?.wall?.name??native?.wall?.name,wall?.wall_unique_id);}
function notice(text,error=false){$('notice').textContent=uiText(text);$('notice').className='notice'+(error?' error':'');}
function ratio(marker){if(marker?.layout_anchor==='degenerate_point_center')return .5;const value=marker?.position_ratio;if(!value)return null;const n=Number(value.numerator),d=Number(value.denominator);return Number.isFinite(n)&&Number.isFinite(d)&&d>0?n/d:null;}

// Same presentation projection as r1; the original native triangle bytes and
// owner-supplied colours are preserved. No ENV or range value is derived here.
export function projectMesh(triangles,width=320,height=210){
 const mesh=(triangles??[]).map(row=>row.points_native_lexemes.map(point=>point.map(Number)));if(!mesh.length)return [];
 const projected=mesh.map(points=>points.map(([x,y,z])=>({u:x*.866-y*.5,v:x*.20+y*.346-z,depth:x*.5+y*.866+z*.1})));
 const all=projected.flat(),umin=Math.min(...all.map(p=>p.u)),umax=Math.max(...all.map(p=>p.u)),vmin=Math.min(...all.map(p=>p.v)),vmax=Math.max(...all.map(p=>p.v));
 const span=Math.max(umax-umin,1e-9),high=Math.max(vmax-vmin,1e-9),scale=Math.min((width-44)/span,(height-34)/high),cx=(umin+umax)/2,cy=(vmin+vmax)/2;
 return projected.map(points=>({points:points.map(p=>[width/2+(p.u-cx)*scale,height/2+(p.v-cy)*scale]),depth:points.reduce((sum,p)=>sum+p.depth,0)/3})).sort((a,b)=>a.depth-b.depth);
}
function scene(row){
 const svg=document.createElementNS('http://www.w3.org/2000/svg','svg');svg.setAttribute('viewBox','0 0 320 210');svg.classList.add('scene');svg.setAttribute('role','img');svg.setAttribute('aria-label',labels[row.role]+'; selected-object captured geometry');
 for(const triangle of projectMesh(row.triangles)){const polygon=document.createElementNS(svg.namespaceURI,'polygon');polygon.setAttribute('points',triangle.points.map(point=>point.join(',')).join(' '));polygon.setAttribute('fill',row.color??'#8a8a8a');polygon.setAttribute('fill-opacity','.9');polygon.setAttribute('stroke','#536c5440');polygon.setAttribute('stroke-width','.45');svg.append(polygon);}
 if(!svg.childNodes.length){const text=document.createElementNS(svg.namespaceURI,'text');text.setAttribute('x','160');text.setAttribute('y','110');text.setAttribute('text-anchor','middle');text.setAttribute('fill','#7c897f');text.setAttribute('font-size','13');text.textContent='No bound geometry for this object';svg.append(text);}return svg;
}
function figure(row,wall,thicknessView){
 const impacted=environmentalBindingImpacts(thicknessView),affected=impacted.includes(row.role)||row.role==='COMPONENT'&&impacted.length;
 const card=element('article',undefined,'heatmap');card.dataset.role=row.role;card.dataset.wallUniqueId=wall?.wall_unique_id??'';card.dataset.currentDesignId=wall?.state?.display?.current_design_id??'';
 const top=element('div',undefined,'heatmap-top'),value=element('div',number(row.value_lexeme),'value');value.title=row.value_lexeme===null||row.value_lexeme===undefined?'No complete value for this object':number(row.value_lexeme)+' kgCO₂eq；'+(affected?'Original saved ENV; historical only; ':'')+'original precision retained in the evidence';value.append(element('small',affected?'kgCO₂eq · Original saved':'kgCO₂eq'));top.append(element('div',labels[row.role],'heatmap-title'),value);card.append(top,scene(affected?{...row,color:'#8a8a8a'}:row));
 const body=element('div',undefined,'heatmap-body'),domain=row.range,degenerate=row.marker?.layout_anchor==='degenerate_point_center',bar=element('div',undefined,'bar'+(affected||!domain?' unavailable':degenerate?' point':''));if(!affected&&degenerate)bar.append(element('span',undefined,'dot'));
 const position=ratio(row.marker);if(!affected&&domain&&position!==null&&position>=0&&position<=1){const mark=element('span',undefined,'marker');mark.style.left=100*position+'%';mark.dataset.ratioNumerator=row.marker?.position_ratio?.numerator??'';mark.dataset.ratioDenominator=row.marker?.position_ratio?.denominator??'';bar.append(mark);}
 const limits=element('div',undefined,'limits');limits.append(element('span',(affected?'Historical L ':'')+number(row.L)),element('span',affected?'Currently not applicable':degenerate?'Single candidate':number(domain?.midpoint_lexeme)),element('span',(affected?'Historical H ':'')+number(row.H)));
 body.append(bar,limits,element('p',affected?'Original saved range is historical; no current-value marker.':!domain?'The result or complete limits are unavailable for this object.':degenerate?'Equal limits; no relative-position percentage.':'▲ Current value; original owner limits for this object.','tile-note'));
 if(affected){card.className+=' evidence-affected';card.dataset.currentMaterialQualification='not_applicable';body.append(element('p',(materialBindingImpacts(thicknessView).length?'Material specification':'ENV source-use conditions')+' mismatch actual thickness. Grey indicates current inapplicability. Original values, ranges and colours remain historical; they do not qualify joint comparison.','binding-impact'));}
 card.append(body);return card;
}
function materialRows(wall){
 const state=wall?.state??{},slots=state.current_design?.selected_slots??state.preparation?.selected_slots??[],bindings=state.display?.native_bindings??[],rows=[];
 for(const slot of slots){const tr=element('tr'),name=element('td',labels[slot.role]??slot.role);name.append(element('small',slot.member_record_id??slot.library_identity?.permanent_object_id??'Permanent ID not supplied'));tr.append(name,element('td',identityLabel(slot.display_material_name??slot.material?.name,slot.library_identity?.permanent_object_id??slot.member_record_id,'Material')));
  const q=slot.project_quantity??{};for(const [key,unit] of [['thickness_m_lexeme','m'],['area_m2_lexeme','m²'],['volume_m3_lexeme','m³']]){const text=key==='thickness_m_lexeme'?displayThickness(q[key]):displayQuantity(q[key],unit),td=element('td',text);td.title=q[key]!==null&&q[key]!==undefined?text+'; original precision retained in the evidence':'Native quantity not supplied';tr.append(td);}
  const reference=bindings.find(row=>row.role===slot.role)?.result_reference,hash=element('td',short(reference?.result_sha256),'hash-short');hash.title=reference?.result_sha256??'No accepted result for this slot';tr.append(hash);rows.push(tr);
 }
 if(!rows.length){const tr=element('tr'),td=element('td','The object capture or formal slot inputs are unavailable.');td.colSpan=6;tr.append(td);rows.push(tr);}$('materials').replaceChildren(...rows);
}
function comparisonRows(state){
 const walls=wallList(state),head=element('tr');head.append(element('th','View'));
 for(const wall of walls){const th=element('th'),button=element('span',wallName(wall));th.setAttribute('aria-current',String(wall.wall_unique_id===selectedId));const hash=element('small','Result envelope hash '+short(wall.state?.owner_pin?.sha256),'hash-short');hash.title=wall.state?.owner_pin?.sha256??'No result envelope for this object';th.append(button,element('small',statusText(wall.state?.status)),hash);head.append(th);}$('comparison-head').replaceChildren(head);
 const rows=compareRows(state).map(({role,walls:entries})=>{const tr=element('tr');tr.append(element('td',labels[role]));for(const {wall_unique_id,panel} of entries){const td=element('td');if(panel?.value_lexeme!==null&&panel?.value_lexeme!==undefined){td.append(element('span',number(panel.value_lexeme),'comparison-value'),element('span','L '+number(panel.L)+' · H '+number(panel.H),'comparison-range'));if(panel.marker?.layout_anchor==='degenerate_point_center')td.append(element('p','Equal limits; no relative percentage.','comparison-note'));const affected=environmentalBindingImpacts(wallThicknessView(selectedWall(state,wall_unique_id)));if(affected.includes(role)||role==='COMPONENT'&&affected.length)td.append(element('p','ENV thickness binding mismatch. Original ENV remains historical; current eligibility is affected.','comparison-note binding-impact'));}else td.append(element('span','Unavailable'),element('small',panel?.reasons?.join(' · ')??'No complete result for this object'));tr.append(td);}return tr;});
 if(!walls.length){const tr=element('tr');tr.append(element('td','Waiting for independently bound object capture and results.'));rows.push(tr);}$('comparison-body').replaceChildren(...rows);
 const same=compareRows(state).filter(({walls:entries})=>entries.length>1&&entries.every(({panel})=>panel?.value_lexeme!==null&&panel?.value_lexeme!==undefined)&&new Set(entries.map(({panel})=>panel.value_lexeme)).size===1).map(row=>labels[row.role]);
 $('comparison').textContent=same.length?`${same.join('、')} have equal original values. Quantities, scopes, result hashes and limits remain independent for each object.`:'Objects are read independently; no cross-object total or ranking is inferred. Values and limits use two decimal places; original precision is retained in the evidence.';
}
function traceRows(state){
 $('wall-trace').replaceChildren(...wallList(state).map(wall=>{const article=element('article',undefined,'wall-evidence'),packet=wall.state?.display;article.append(element('h3',wallName(wall)),element('pre',evidenceJson({wall_unique_id:wall.wall_unique_id,observed_component_scope_id:wall.observed_component_scope_id,observed_scope_note:'Observed association; not scientific admission',component_id:wall.component_id,owner_scope:wall.owner_scope,publication_ref:wall.publication_ref,predecessor_publication_ref:wall.predecessor_publication_ref,owner_response_pin:wall.state?.owner_pin,snapshot_id:packet?.snapshot_id,slot_result_references:packet?.native_bindings,status:wall.state?.status,reason:wall.state?.reason})));return article;}));
}
function buttons(wall){const gate=wallThicknessView(wall),costRead=costObservations.get(wall?.wall_unique_id),costReadConfirmed=!!costRead&&!costRead.readError;$('calculate').disabled=busy||!readConfirmed||!buildQualifiedCurrentCommand('execute',wall,'preview',gate);$('calculate').title=environmentalBindingImpacts(gate).length||gate.status==='bound'&&gate.decision.eligibility.independent_env_eligible!==true?'The current specification or ENV thickness use does not support this calculation. Original saved ENV is retained.':'Request deterministic ENV through the current owner binding. This does not edit Revit.';$('freeze').disabled=busy||!readConfirmed||!buildCommand('freeze',wall,'preview');$('freeze').title='Freeze inputs only. This does not qualify joint ENV/ECO comparison or optimisation.';$('calculate-eco').disabled=busy||!readConfirmed||!costReadConfirmed||!buildEligibleEcoCommand(wall,'preview',gate);$('calculate-eco').title=ecoEligibilityNotice(gate);$('eco-command-reason').textContent=(costReadConfirmed?'':'Current cost read unconfirmed; action unavailable. ')+ecoEligibilityNotice(gate);}
function renderCurrentCost(wall,thicknessView=wallThicknessView(wall)){
 const observation=costObservations.get(wall?.wall_unique_id),view=observation?.readError?unavailableCostRead(observation.packet):bindEcoObservation(wall,observation?.packet);
 renderCostView(view,{document,summary:$('eco-summary'),details:$('eco-details'),trace:$('eco-trace'),source:$('eco-source'),ownerPacketRaw:observation?.rawPacket??null,thicknessView});
 if(lastCostCommand&&wall&&lastCostCommand.wall_unique_id===wall.wall_unique_id){if(lastCostCommand.pending&&(view.packet?.request_id===lastCostCommand.request_id||view.packet?.submitted_request_id===lastCostCommand.request_id))lastCostCommand=null;else $('eco-summary').textContent=uiText(lastCostCommand.text)+' '+$('eco-summary').textContent;}
}

export function renderSelected(wall){
 const state=wall?.state??{},packet=state.display,owner=state.current_design,prep=state.preparation,thicknessView=wallThicknessView(wall),impacted=environmentalBindingImpacts(thicknessView);
 $('document').textContent=identityLabel(packet?.document?.title??prep?.native_binding?.document?.title,packet?.document?.unique_id??prep?.native_binding?.document?.unique_id,'Model');$('wall').textContent=wall?wallName(wall):'—';$('wall').title=wall?.wall_unique_id??'';$('scope').textContent=wall?.component_id??'No owner scope bound';$('state').textContent=statusText(state.status);
 const base=owner?.base_binding??prep?.base_binding;$('base').textContent=base?`Same-mode material package: ${base.package_id??base.release_id} · ${base.package_version??'Version not supplied'}`:'No material package bound for this object.';
 const obs=state.owner_observations,observed=value=>typeof value==='number'?String(value):'Not observed';$('execution').textContent=`Path A · Deterministic calculation and qualification checks. Observed calls: Agent ${observed(obs?.Agent_calls)} · LLM ${observed(obs?.LLM_calls)}. Refresh and selection read published results only.`;
 const context=owner?.project_context??prep?.project_context;$('context').textContent=context?`${uiText(context.location??'Location not supplied')}. Original scaffold installation / replacement / demolition: ${context.scaffold_installation_weeks??'—'} / ${context.scaffold_replacement_weeks??'—'} / ${context.scaffold_demolition_weeks??'—'} weeks. Zero weeks means no access in that phase. Regional references and price normalisation remain separate.`:'Project scenario not bound. Unknown quantities remain unavailable.';
 renderThicknessApplicability(thicknessView,{document,wall,summary:$('thickness-summary'),rows:$('thickness-rows'),eligibility:$('thickness-eligibility'),next:$('thickness-next'),trace:$('thickness-trace'),review:$('thickness-roles'),roleLabels:labels});
 $('state').textContent=impacted.length?'Original saved result · Current ENV thickness eligibility not applicable':statusText(state.status)+(thicknessView.status!=='bound'?' · Thickness eligibility unconfirmed':thicknessView.decision.eligibility.joint_env_eco_eligible!==true?' · Joint thickness eligibility incomplete':'');
 const panels=packet?.panels??roles.map(role=>({role,color:'#8a8a8a',triangles:[],value_lexeme:null}));$('heatmaps').replaceChildren(...panels.map(row=>figure(row,wall,thicknessView)));materialRows(wall);
 renderCurrentCost(wall,thicknessView);
 const originals=owner?.results?.filter(row=>row.is_current_member===true).map(row=>({role:row.role,slot_instance_id:row.slot_instance_id,member_record_id:row.member_record_id,snapshot_id:row.snapshot_id,value_lexeme:row.value_lexeme,unit:row.unit,quantity_basis:row.quantity_basis,module_D:row.module_D,original_result_reference:row.original_result_reference}));
 $('provenance').textContent=evidenceJson({wall_unique_id:wall?.wall_unique_id,component_id:wall?.component_id,owner_scope:wall?.owner_scope,observed_component_scope_id:wall?.observed_component_scope_id,observed_association_is_scientific_admission:false,current_design_id:packet?.current_design_id,snapshot_id:packet?.snapshot_id,capture_pin:state.capture_pin,owner_pin:state.owner_pin,publication_ref:wall?.publication_ref,predecessor_publication_ref:wall?.predecessor_publication_ref,project_context:context,project_context_pin:prep?.project_context_pin,base_binding:base,selected_slots:owner?.selected_slots??prep?.selected_slots,selected_original_results:originals,panels:packet?.panels?.map(({triangles,...row})=>row),scope_status_at_ENV_owner_return:owner?.scope_status,original_current_design:owner,original_preparation:prep,material_thickness_applicability:thicknessView.decision,collection_ECO_placeholder_at_read:collection?.shared_ECO,owner_observations:obs,reason:state.reason});buttons(wall);englishDom($('outer-wall'));
}
function syncObjectSelector(){
 const observed=workspace?.getView()?.instances??[],objects=new Map(observed.map(row=>[row.instance_id,{id:row.instance_id,name:identityLabel(row.name,row.instance_id),status:uiText(row.status)}]));
 for(const wall of wallList(collection))if(!objects.has(wall.wall_unique_id))objects.set(wall.wall_unique_id,{id:wall.wall_unique_id,name:wallName(wall),status:statusText(wall.state?.status)});
 const options=[...objects.values()].map((row,index)=>{const option=element('option',(index+1)+'. '+row.name+' · '+row.status);option.value=row.id;return option;});if(!options.length)options.push(element('option','Waiting for observed objects'));
 $('wall-select').replaceChildren(...options);$('wall-select').value=selectedId??'';$('wall-select').disabled=!objects.size||busy;
}
function chooseWall(id){if(!selectedWall(collection,id)&&!workspace?.getView()?.instances.some(row=>row.instance_id===id))return;selectedId=id;workspace?.selectInstance(id);syncObjectSelector();renderSelected(selectedWall(collection,id));comparisonRows(collection);void loadCost();}
export function renderCollection(state){
 collection=state;const walls=wallList(state);if(!selectedId)selectedId=workspace?.getCurrent()?.instance_id??selectedWall(state,state?.default_wall_unique_id)?.wall_unique_id??walls[0]?.wall_unique_id??null;workspace?.selectInstance(selectedId);
 syncObjectSelector();
 $('wall-count').textContent=walls.length?`This read: ${walls.length} objects · independent scopes, quantities and results.`:'No published objects.';renderSelected(selectedWall(state,selectedId));comparisonRows(state);traceRows(state);
 if(lastCommand)notice(lastCommand.text,lastCommand.error);else notice(walls.length?'Independent object states read. Selection and refresh are read only. Path B requires an explicit action.':state?.reason??'Waiting for Revit object selection, project binding and capture.',!walls.length);
}
async function load(){
 const sequence=++collectionReadSequence;
 try{const response=await fetch('/api/current-design/collection',{cache:'no-store'});const state=await response.json();if(sequence!==collectionReadSequence)return null;readConfirmed=response.ok;renderCollection(state);await loadCost();return state;}catch{if(sequence!==collectionReadSequence)return null;readConfirmed=false;costReadSequence++;const previous=costObservations.get(selectedId);costObservations.set(selectedId,{packet:previous?.packet??null,rawPacket:previous?.rawPacket??null,readError:true});renderSelected(selectedWall(collection,selectedId));comparisonRows(collection);notice('Local read unconfirmed. The previous read remains visible; actions are unavailable. No calculation or resubmission occurs automatically.',true);return null;}
}
async function loadCost(){
 const wall=selectedWall(collection,selectedId);if(!wall){renderCurrentCost(null);return;}
 const sequence=++costReadSequence,key=ecoKey(wall),id=wall.wall_unique_id;
 try{const response=await fetch('/api/current-design/eco?wall_unique_id='+encodeURIComponent(id),{cache:'no-store'}),{packet,rawPacket}=await readEcoResponse(response);if(sequence!==costReadSequence||selectedId!==id||ecoKey(selectedWall(collection,id))!==key)return;costObservations.set(id,{packet,rawPacket,readError:!response.ok});renderSelected(selectedWall(collection,id));comparisonRows(collection);}
 catch{if(sequence!==costReadSequence||selectedId!==id||ecoKey(selectedWall(collection,id))!==key)return;const previous=costObservations.get(id);costObservations.set(id,{packet:previous?.packet??null,rawPacket:previous?.rawPacket??null,readError:true});renderSelected(selectedWall(collection,id));comparisonRows(collection);}
}
async function ecoCommand(){
 const wall=selectedWall(collection,selectedId),costRead=costObservations.get(wall?.wall_unique_id);if(busy||!readConfirmed||!costRead||costRead.readError)return;const payload=buildEligibleEcoCommand(wall,'web-eco-'+crypto.randomUUID(),wallThicknessView(wall));if(!payload)return;
 busy=true;buttons(wall);$('wall-select').disabled=true;lastCostCommand={wall_unique_id:wall.wall_unique_id,request_id:payload.request_id,pending:true,text:'Current-object ECO explicitly requested; waiting for the owner.'};renderCurrentCost(wall);
 try{const response=await fetch('/api/current-design/eco/execute',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(payload)}),result=await response.json();lastCostCommand={wall_unique_id:wall.wall_unique_id,request_id:payload.request_id,pending:response.status===202,text:response.status===202?'Current-object ECO request is processing; it is not resubmitted automatically.':response.ok?'The ECO tool returned. Each scope follows its actual readback.':'Cost request incomplete: '+(result.detail??result.reason??'See the scoped evidence for the missing item.')};}
 catch{lastCostCommand={wall_unique_id:wall.wall_unique_id,request_id:payload.request_id,pending:false,text:'Cost request completion is unconfirmed. It is not resubmitted automatically.'};}finally{busy=false;await load();}
}
async function command(operation){
 const wall=selectedWall(collection,selectedId);if(busy||!readConfirmed)return;const payload=buildQualifiedCurrentCommand(operation,wall,'web-'+operation+'-'+crypto.randomUUID(),wallThicknessView(wall));if(!payload)return;
 busy=true;lastCommand=null;buttons(wall);$('wall-select').disabled=true;notice(operation==='execute'?'Submitting the selected-object deterministic calculation…':'Explicitly freezing the selected-object inputs…');
 try{const response=await fetch('/api/current-design/'+operation,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(payload)});const result=await response.json();lastCommand=commandNotice(operation,response.status,result);}catch{lastCommand={text:'Operation completion is unconfirmed. Refresh to read its actual state; the write is not resubmitted automatically.',error:true};}finally{busy=false;await load();}
}
if(typeof document!=='undefined'){let autonomous=null;workspace=mountProjectAssessmentView({document,fetch:globalThis.fetch.bind(globalThis),location:globalThis.location,history:globalThis.history,onView:(view,rendered,state)=>{autonomous?.update(view,rendered?.current??null,state);const id=rendered?.current?.instance_id;if(id&&id!==selectedId){selectedId=id;renderSelected(selectedWall(collection,id));void loadCost();}syncObjectSelector();}});autonomous=mountAutonomousRunView({document,fetch:globalThis.fetch.bind(globalThis),workspace});$('wall-select').addEventListener('change',event=>chooseWall(event.target.value));$('refresh').addEventListener('click',()=>{lastCommand=null;lastCostCommand=null;void load();});$('calculate').addEventListener('click',()=>void command('execute'));$('freeze').addEventListener('click',()=>void command('freeze'));$('calculate-eco').addEventListener('click',()=>void ecoCommand());void load();setInterval(()=>{if(!busy)void load();},5000);}
