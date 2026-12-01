const $=id=>document.getElementById(id);
const labels={COMPONENT:'完整外墙',CORE:'承重／结构层',EXTF:'外饰面',INSL:'保温层',INTF:'内饰面'};
const roles=Object.keys(labels);
const element=(tag,text,cls)=>{const node=document.createElement(tag);if(text!==undefined)node.textContent=text;if(cls)node.className=cls;return node;};
const number=value=>value===null||value===undefined?'—':new Intl.NumberFormat('de-DE',{maximumFractionDigits:2,minimumFractionDigits:2}).format(Number(value));
const statusText=value=>({complete:'结果完整',partial:'部分结果可用',eligible_complete:'结果完整',prepared:'已采集，待计算',prepared_not_executed:'已采集，待计算',unavailable:'暂不可用'}[value]??value??'等待采集');
const short=value=>typeof value==='string'?value.slice(0,12)+'…':'未提供';
let collection=null,selectedId=null,busy=false,readConfirmed=false,lastCommand=null;

const wallList=state=>Array.isArray(state?.walls)?state.walls:[];
export function selectedWall(state,id){return wallList(state).find(row=>row.wall_unique_id===id)??null;}
export function compareRows(state){return roles.map(role=>({role,walls:wallList(state).map(wall=>({wall_unique_id:wall.wall_unique_id,panel:wall.state?.display?.panels?.find(panel=>panel.role===role)??null}))}));}
export function buildCommand(operation,wall,requestId){
 if(!wall||!(/^[A-Za-z0-9_.:-]{1,160}$/).test(wall.wall_unique_id??'')||!['execute','freeze'].includes(operation))return null;
 const state=wall.state??{},hash=operation==='execute'?state.preparation?.preparation_sha256:state.current_design&&state.owner_pin?.sha256;
 if(typeof hash!=='string'||!/^[a-f0-9]{64}$/.test(hash)||state.status==='unavailable')return null;
 return {request_id:requestId,wall_unique_id:wall.wall_unique_id,[operation==='execute'?'expected_preparation_sha256':'expected_current_design_result_sha256']:hash};
}
export function commandNotice(operation,status,result){
 if(status>=200&&status<300&&(status===202||result?.status==='pending'))return {text:'所选墙请求仍在处理中；本页继续只读查看已发布结果，不会重复提交。',error:false};
 if(status>=200&&status<300)return {text:operation==='execute'?'所选墙计算已返回；下方显示本次原始结果状态。':'所选墙 Path B 输入冻结已返回；其他墙和旧冻结记录保留。',error:false};
 return {text:'本次操作尚未完成；'+(result?.detail??result?.reason??'请查看当前原始状态。'),error:true};
}
function wallName(wall){const state=wall?.state??{},native=state.preparation?.native_binding;return native?.wall_type?.name??state.display?.wall?.name??native?.wall?.name??wall?.wall_unique_id??'等待墙体';}
function notice(text,error=false){$('notice').textContent=text;$('notice').className='notice'+(error?' error':'');}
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
 const svg=document.createElementNS('http://www.w3.org/2000/svg','svg');svg.setAttribute('viewBox','0 0 320 210');svg.classList.add('scene');svg.setAttribute('role','img');svg.setAttribute('aria-label',labels[row.role]+'，所选墙采集几何');
 for(const triangle of projectMesh(row.triangles)){const polygon=document.createElementNS(svg.namespaceURI,'polygon');polygon.setAttribute('points',triangle.points.map(point=>point.join(',')).join(' '));polygon.setAttribute('fill',row.color??'#8a8a8a');polygon.setAttribute('fill-opacity','.9');polygon.setAttribute('stroke','#536c5440');polygon.setAttribute('stroke-width','.45');svg.append(polygon);}
 if(!svg.childNodes.length){const text=document.createElementNS(svg.namespaceURI,'text');text.setAttribute('x','160');text.setAttribute('y','110');text.setAttribute('text-anchor','middle');text.setAttribute('fill','#7c897f');text.setAttribute('font-size','13');text.textContent='本墙尚无可显示几何';svg.append(text);}return svg;
}
function figure(row,wall){
 const card=element('article',undefined,'heatmap');card.dataset.role=row.role;card.dataset.wallUniqueId=wall?.wall_unique_id??'';card.dataset.currentDesignId=wall?.state?.display?.current_design_id??'';
 const top=element('div',undefined,'heatmap-top'),value=element('div',number(row.value_lexeme),'value');value.title=row.value_lexeme??'本墙暂无完整数值';value.append(element('small','kgCO₂eq'));top.append(element('div',labels[row.role],'heatmap-title'),value);card.append(top,scene(row));
 const body=element('div',undefined,'heatmap-body'),domain=row.range,degenerate=row.marker?.layout_anchor==='degenerate_point_center',bar=element('div',undefined,'bar'+(!domain?' unavailable':degenerate?' point':''));if(degenerate)bar.append(element('span',undefined,'dot'));
 const position=ratio(row.marker);if(domain&&position!==null&&position>=0&&position<=1){const mark=element('span',undefined,'marker');mark.style.left=100*position+'%';mark.dataset.ratioNumerator=row.marker?.position_ratio?.numerator??'';mark.dataset.ratioDenominator=row.marker?.position_ratio?.denominator??'';bar.append(mark);}
 const limits=element('div',undefined,'limits');limits.append(element('span',number(row.L)),element('span',degenerate?'单一候选':number(domain?.midpoint_lexeme)),element('span',number(row.H)));
 body.append(bar,limits,element('p',!domain?'本墙的结果或完整上下限尚未具备。':degenerate?'上下限相同，没有相对位置百分比。':'▲ 本墙当前值；上下限保留本墙原始范围。','tile-note'));card.append(body);return card;
}
function materialRows(wall){
 const state=wall?.state??{},slots=state.current_design?.selected_slots??state.preparation?.selected_slots??[],bindings=state.display?.native_bindings??[],rows=[];
 for(const slot of slots){const tr=element('tr'),name=element('td',labels[slot.role]??slot.role);name.append(element('small',slot.member_record_id??slot.library_identity?.permanent_object_id??'永久编号未提供'));tr.append(name,element('td',slot.display_material_name??slot.material?.name??'材料名称未提供'));
  const q=slot.project_quantity??{};for(const key of ['thickness_m_lexeme','area_m2_lexeme','volume_m3_lexeme']){const td=element('td',number(q[key]));td.title=q[key]??'原生数量尚未提供';tr.append(td);}
  const reference=bindings.find(row=>row.role===slot.role)?.result_reference,hash=element('td',short(reference?.result_sha256),'hash-short');hash.title=reference?.result_sha256??'本槽尚无已接受结果';tr.append(hash);rows.push(tr);
 }
 if(!rows.length){const tr=element('tr'),td=element('td','本墙的采集或正式槽位输入尚未具备。');td.colSpan=6;tr.append(td);rows.push(tr);}$('materials').replaceChildren(...rows);
}
function comparisonRows(state){
 const walls=wallList(state),head=element('tr');head.append(element('th','视图'));
 for(const wall of walls){const th=element('th'),button=element('button',wallName(wall));button.addEventListener('click',()=>chooseWall(wall.wall_unique_id));th.setAttribute('aria-current',String(wall.wall_unique_id===selectedId));const hash=element('small','结果封套 hash '+short(wall.state?.owner_pin?.sha256),'hash-short');hash.title=wall.state?.owner_pin?.sha256??'本墙尚无结果封套';th.append(button,element('small',statusText(wall.state?.status)),hash);head.append(th);}$('comparison-head').replaceChildren(head);
 const rows=compareRows(state).map(({role,walls:entries})=>{const tr=element('tr');tr.append(element('td',labels[role]));for(const {panel} of entries){const td=element('td');if(panel?.value_lexeme!==null&&panel?.value_lexeme!==undefined){td.append(element('span',number(panel.value_lexeme),'comparison-value'),element('span','原值 '+panel.value_lexeme,'comparison-exact'),element('span','L '+panel.L+' · H '+panel.H,'comparison-range'));if(panel.marker?.layout_anchor==='degenerate_point_center')td.append(element('p','范围退化；不显示相对百分比。','comparison-note'));}else td.append(element('span','不可用'),element('small',panel?.reasons?.join(' · ')??'本墙尚无完整结果'));tr.append(td);}return tr;});
 if(!walls.length){const tr=element('tr');tr.append(element('td','等待本次墙体的独立采集和结果。'));rows.push(tr);}$('comparison-body').replaceChildren(...rows);
 const same=compareRows(state).filter(({walls:entries})=>entries.length>1&&entries.every(({panel})=>panel?.value_lexeme!==null&&panel?.value_lexeme!==undefined)&&new Set(entries.map(({panel})=>panel.value_lexeme)).size===1).map(row=>labels[row.role]);
 $('comparison').textContent=same.length?`${same.join('、')}的原值相同；各墙独立数量、scope 与结果 hash 保留。各墙上下限仍各自报告。`:'各墙独立读取，不跨墙求和或推断排序；完整原值和上下限如下。';
}
function traceRows(state){
 $('wall-trace').replaceChildren(...wallList(state).map(wall=>{const article=element('article',undefined,'wall-evidence'),packet=wall.state?.display;article.append(element('h3',wallName(wall)),element('pre',JSON.stringify({wall_unique_id:wall.wall_unique_id,observed_component_scope_id:wall.observed_component_scope_id,observed_scope_note:'观察关联，不等于科学准入',component_id:wall.component_id,owner_scope:wall.owner_scope,publication_ref:wall.publication_ref,predecessor_publication_ref:wall.predecessor_publication_ref,owner_response_pin:wall.state?.owner_pin,snapshot_id:packet?.snapshot_id,slot_result_references:packet?.native_bindings,status:wall.state?.status,reason:wall.state?.reason},null,2)));return article;}));
}
function buttons(wall){$('calculate').disabled=busy||!readConfirmed||!buildCommand('execute',wall,'preview');$('freeze').disabled=busy||!readConfirmed||!buildCommand('freeze',wall,'preview');}

export function renderSelected(wall){
 const state=wall?.state??{},packet=state.display,owner=state.current_design,prep=state.preparation;
 $('document').textContent=packet?.document?.title??prep?.native_binding?.document?.title??'等待模型采集';$('wall').textContent=wall?wallName(wall):'—';$('wall').title=wall?.wall_unique_id??'';$('scope').textContent=wall?.component_id??'尚无实际 owner scope';$('state').textContent=statusText(state.status);
 const base=owner?.base_binding??prep?.base_binding;$('base').textContent=base?`同 Mode 材料基础包：${base.package_id??base.release_id} · ${base.package_version??'版本未提供'}`:'本墙材料基础包尚未绑定。';
 const obs=state.owner_observations,observed=value=>typeof value==='number'?String(value):'未观察';$('execution').textContent=`Path A · 确定性计算；本墙执行观察：Agent ${observed(obs?.Agent_calls)} · LLM ${observed(obs?.LLM_calls)}。刷新与切换仅查看已发布结果。`;
 const context=owner?.project_context??prep?.project_context;$('context').textContent=context?`${context.construction_year??'建造年未提供'} · ${context.location??'地点未提供'}。脚手架安装／替换／外墙拆除阶段：${context.scaffold_installation_weeks??'—'}／${context.scaffold_replacement_weeks??'—'}／${context.scaffold_demolition_weeks??'—'} 周；本项目 0 周表示该阶段不使用脚手架。`:'本墙项目情景尚未绑定；数量未知保持不可用。';
 const panels=packet?.panels??roles.map(role=>({role,color:'#8a8a8a',triangles:[],value_lexeme:null}));$('heatmaps').replaceChildren(...panels.map(row=>figure(row,wall)));materialRows(wall);
 const eco=collection?.shared_ECO,localEco=owner?.scope_status?.ECO;
 $('eco-summary').textContent=eco?`项目共享服务费用：${statusText(eco.status)}。${eco.value_lexeme!==null&&eco.value_lexeme!==undefined&&eco.unit?`原值 ${eco.value_lexeme} ${eco.unit}；`:'当前未提供可报告的共享费用金额；'}所选墙费用状态：${localEco?.status?statusText(localEco.status):'未观察'}。完整范围和缺口见下方追溯。`:'本次项目共享服务费用尚未观察；不由环境结果或墙数推算费用。';
 const originals=owner?.results?.filter(row=>row.is_current_member===true).map(row=>({role:row.role,slot_instance_id:row.slot_instance_id,member_record_id:row.member_record_id,snapshot_id:row.snapshot_id,value_lexeme:row.value_lexeme,unit:row.unit,quantity_basis:row.quantity_basis,module_D:row.module_D,original_result_reference:row.original_result_reference}));
 $('provenance').textContent=JSON.stringify({wall_unique_id:wall?.wall_unique_id,component_id:wall?.component_id,owner_scope:wall?.owner_scope,observed_component_scope_id:wall?.observed_component_scope_id,observed_association_is_scientific_admission:false,current_design_id:packet?.current_design_id,snapshot_id:packet?.snapshot_id,capture_pin:state.capture_pin,owner_pin:state.owner_pin,publication_ref:wall?.publication_ref,predecessor_publication_ref:wall?.predecessor_publication_ref,project_context:context,project_context_pin:prep?.project_context_pin,base_binding:base,selected_slots:owner?.selected_slots??prep?.selected_slots,selected_original_results:originals,panels:packet?.panels?.map(({triangles,...row})=>row),scope_status:owner?.scope_status,shared_ECO:eco,owner_observations:obs,reason:state.reason},null,2);buttons(wall);
}
function chooseWall(id){if(!selectedWall(collection,id))return;selectedId=id;$('wall-select').value=id;renderSelected(selectedWall(collection,id));comparisonRows(collection);}
export function renderCollection(state){
 collection=state;const walls=wallList(state);if(!selectedWall(state,selectedId))selectedId=selectedWall(state,state?.default_wall_unique_id)?.wall_unique_id??walls[0]?.wall_unique_id??null;
 const options=walls.map((wall,index)=>{const option=element('option',`${index+1}. ${wallName(wall)} · ${statusText(wall.state?.status)}`);option.value=wall.wall_unique_id;return option;});if(!options.length)options.push(element('option','等待本次墙体采集'));$('wall-select').replaceChildren(...options);$('wall-select').value=selectedId??'';$('wall-select').disabled=!walls.length||busy;
 $('wall-count').textContent=walls.length?`本次 ${walls.length} 堵墙 · 每墙独立 scope、数量和结果。`:'尚无已发布墙体。';renderSelected(selectedWall(state,selectedId));comparisonRows(state);traceRows(state);
 if(lastCommand)notice(lastCommand.text,lastCommand.error);else notice(walls.length?'已读取各墙独立状态。切换和刷新不会调用计算；Path B 需明确触发。':state?.reason??'等待 Revit 选墙、工程绑定和采集。',!walls.length);
}
async function load(){
 try{const response=await fetch('/api/current-design/collection',{cache:'no-store'});const state=await response.json();readConfirmed=response.ok;renderCollection(state);return state;}catch{readConfirmed=false;buttons(selectedWall(collection,selectedId));notice('本地读取暂未确认。页面保留上次读取，操作已停用；不会自动计算或重复提交。',true);return null;}
}
async function command(operation){
 const wall=selectedWall(collection,selectedId);if(busy||!readConfirmed)return;const payload=buildCommand(operation,wall,'web-'+operation+'-'+crypto.randomUUID());if(!payload)return;
 busy=true;lastCommand=null;buttons(wall);$('wall-select').disabled=true;notice(operation==='execute'?'正在提交所选墙的确定性计算…':'正在明确冻结所选墙的当前结果…');
 try{const response=await fetch('/api/current-design/'+operation,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(payload)});const result=await response.json();lastCommand=commandNotice(operation,response.status,result);}catch{lastCommand={text:'本次操作未确认完成；不会自动重复提交。刷新结果以查看真实状态。',error:true};}finally{busy=false;await load();}
}
if(typeof document!=='undefined'){$('wall-select').addEventListener('change',event=>chooseWall(event.target.value));$('refresh').addEventListener('click',()=>{lastCommand=null;void load();});$('calculate').addEventListener('click',()=>void command('execute'));$('freeze').addEventListener('click',()=>void command('freeze'));void load();setInterval(()=>{if(!busy)void load();},5000);}
