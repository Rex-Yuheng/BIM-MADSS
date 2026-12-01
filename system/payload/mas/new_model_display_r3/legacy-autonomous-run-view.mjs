// Explicit user command for the registered seven-role bridge. All assessment,
// admission and Store decisions remain at the current Root and original Owner.
export const AUTONOMOUS_RUN_ENDPOINT='/api/project-assessment/autonomous-run';
export const AUTONOMOUS_RUN_SCHEMA='mas-project-assessment-autonomous-run/0.1-source-candidate';
export const AUTONOMOUS_RUN_BODY_LIMIT=2048;
const uidPattern=/^[A-Za-z0-9_.:-]{1,160}$/;
const identityErrors=new Set(['EXACT_INSTANCE_IDENTITY_INCOMPLETE','DUPLICATE_INSTANCE_IDENTITY','EXACT_INSTANCE_BOUNDS_NOT_BOUND','INSTANCE_CONTEXT_BINDING_MISMATCH','OBSERVED_COMPONENT_SCOPE_BINDING_MISMATCH']);
const strings=value=>Array.isArray(value)?value.filter(row=>typeof row==='string'):typeof value==='string'?[value]:[];
const text=value=>typeof value==='string'&&value.length?value:'未提供';
const rows=value=>Array.isArray(value)?value:[];
const status=value=>({active:'Root 已激活',ok:'已返回',complete:'已完成',partial:'部分可用',unavailable:'不可用',blocked:'受影响依赖已阻断',disabled:'已停用，仅接口',not_executed:'未执行',registered_not_requested:'已注册，本次未调用',unconfirmed:'请求结果未确认',running:'等待 Owner 返回',available:'可用',reused:'复用原结果',reused_original_owner_result:'复用原 Owner 结果',original_owner_returned:'原 Owner 已返回',executed:'Owner 已执行',skipped:'未执行'}[value]??text(value));
const flag=value=>value===true?'是':value===false?'否':'未观察';
const count=value=>Number.isSafeInteger(value)&&value>=0?String(value):'未观察';

export function autonomousRunProxyRoute(rawUrl){
 if(typeof rawUrl!=='string'||rawUrl.split(/[?#]/)[0]!==AUTONOMOUS_RUN_ENDPOINT)return null;
 if(rawUrl!==AUTONOMOUS_RUN_ENDPOINT)throw Error('AUTONOMOUS_RUN_CLOSED_ROUTE_REQUIRED');
 return {method:'POST',path:AUTONOMOUS_RUN_ENDPOINT,autonomousRun:true};
}
export function autonomousRunRequestGuard(request,expectedHost){
 if(request.method!=='POST')return {status:405,reason:'AUTONOMOUS_RUN_POST_REQUIRED'};
 const headers=request.headers??{};
 if(!/^127\.0\.0\.1:[1-9]\d{0,4}$/.test(expectedHost??'')||headers.host!==expectedHost||headers.origin!=='http://'+expectedHost)return {status:403,reason:'AUTONOMOUS_RUN_EXACT_LOCAL_SAME_ORIGIN_REQUIRED'};
 const length=headers['content-length'];
 if(headers['content-type']?.split(';')[0].trim()!=='application/json'||headers['transfer-encoding']||! /^[1-9]\d{0,3}$/.test(length??'')||Number(length)>AUTONOMOUS_RUN_BODY_LIMIT)return {status:422,reason:'AUTONOMOUS_RUN_BOUNDED_JSON_COMMAND_REQUIRED'};
 return null;
}
export function parseAutonomousRunBody(raw){
 if(typeof raw!=='string'||new TextEncoder().encode(raw).length>AUTONOMOUS_RUN_BODY_LIMIT)throw Error('AUTONOMOUS_RUN_COMMAND_TOO_LARGE');
 // The command has two literal ASCII fields. Closed grammar also rejects
 // duplicate keys, escaped/encoded identities and caller-supplied gate fields.
 const mode='"mode_id"\\s*:\\s*"material_mode"',uid='"wall_unique_id"\\s*:\\s*"[A-Za-z0-9_.:-]{1,160}"';
 if(!new RegExp('^\\s*\\{\\s*(?:'+mode+'\\s*,\\s*'+uid+'|'+uid+'\\s*,\\s*'+mode+')\\s*\\}\\s*$').test(raw))throw Error('AUTONOMOUS_RUN_EXACT_TWO_FIELD_COMMAND_REQUIRED');
 return JSON.parse(raw);
}

export function autonomousRunGate(view,current,{busy=false,reading=false}={}){
 if(busy)return {allowed:false,reason:'AUTONOMOUS_RUN_IN_PROGRESS'};
 if(reading)return {allowed:false,reason:'MODEL_OBSERVATION_READ_PENDING'};
 if(view?.raw?.fixture_only===true||view?.raw?.observation?.fixture_only===true||view?.raw?.bounds?.fixture_only===true)return {allowed:false,reason:'FIXTURE_OBSERVATION_CANNOT_AUTHORIZE_EXECUTION'};
 if(view?.source_binding_status?.status!=='active'||view.source_binding_status.production_bridge_bound!==true)return {allowed:false,reason:view?.source_binding_status?.reason??'CURRENT_SEVEN_ROLE_OWNER_BRIDGE_NOT_ROOT_ACTIVE'};
 if(!current||!rows(view.instances).includes(current))return {allowed:false,reason:'EXACT_SELECTED_INSTANCE_NOT_AVAILABLE'};
 const identity=current.identity_binding??{},uid=identity.element_unique_id;
 if(current.component_id!=='external_wall')return {allowed:false,reason:'CURRENT_AUTONOMOUS_OWNER_ROUTE_REQUIRES_OBSERVED_WALL'};
 if(!uidPattern.test(uid??'')||current.instance_id!==uid||typeof identity.document_id!=='string'||!identity.document_id.length||current.raw_bounds?.identity_status!=='bound'||strings(current.reason_codes).some(reason=>identityErrors.has(reason)))return {allowed:false,reason:'EXACT_SELECTED_INSTANCE_IDENTITY_NOT_BOUND'};
 if(rows(view.instances).filter(row=>row.identity_binding?.element_unique_id===uid).length!==1)return {allowed:false,reason:'SELECTED_UID_HAS_MULTIPLE_OBSERVED_VERSIONS'};
 // A scientific gap (for example INSL thickness) is a dependency diagnosis,
 // not a reason to erase this exact wall identity or suppress other roles.
 return {allowed:true,reason:null,command:{mode_id:'material_mode',wall_unique_id:uid}};
}
export function autonomousRunResult(packet,wallUniqueId,httpStatus=200){
 if(packet?.schema_version!==AUTONOMOUS_RUN_SCHEMA)return {status:'unconfirmed',reason:'AUTONOMOUS_RUN_RESPONSE_SCHEMA_NOT_BOUND',server_reason:typeof(packet?.detail??packet?.reason)==='string'?(packet.detail??packet.reason):null,wall_unique_id:wallUniqueId,http_status:httpStatus,raw:packet};
 if(packet.fixture_only!==false)return {status:'unconfirmed',reason:'AUTONOMOUS_RUN_NORMAL_RESPONSE_REQUIRED',wall_unique_id:wallUniqueId,http_status:httpStatus,raw:packet};
 if(packet.wall_unique_id!==wallUniqueId)return {status:'unconfirmed',reason:'AUTONOMOUS_RUN_RESPONSE_INSTANCE_MISMATCH',wall_unique_id:wallUniqueId,http_status:httpStatus,raw:packet};
 return {status:packet.execution?.status??'unavailable',reason:packet.execution?.reason??packet.reason??null,wall_unique_id:wallUniqueId,http_status:httpStatus,packet,raw:packet};
}
const element=(doc,tag,value,className)=>{const node=doc.createElement(tag);if(value!==undefined)node.textContent=value;if(className)node.className=className;return node;};
function tableRows(doc,container,data,columns,empty){
 const rendered=data.map(row=>{const tr=element(doc,'tr');for(const column of columns)tr.append(element(doc,'td',column(row)));return tr;});
 if(!rendered.length){const tr=element(doc,'tr'),td=element(doc,'td',empty);td.setAttribute('colspan',String(columns.length));tr.append(td);rendered.push(tr);}
 container.replaceChildren(...rendered);
}
export function renderAutonomousRunView({document:doc,view,current,busy=false,reading=false,result=null,refreshStatus=null}){
 const $=id=>doc.getElementById(id),gate=autonomousRunGate(view,current,{busy,reading}),uid=current?.identity_binding?.element_unique_id;
 $('autonomous-run').disabled=!gate.allowed;$('autonomous-run').textContent=busy?'等待七个 Agent 返回…':'运行七个 Agent';
 $('autonomous-run-target').textContent=uid?'当前所选元素 UID：'+uid:'尚无可运行的实际实例。';
 $('autonomous-run-reason').textContent=gate.allowed?'明确运行所选实例的七角色依赖调度；各 Owner 再核对当前资格。材料缺项仅阻断依赖该项的任务。':'运行停用：'+gate.reason+'。';
 $('autonomous-run-reason').dataset.state=gate.allowed?'available':'unavailable';
 const output=$('autonomous-run-output');output.hidden=!result;
 if(!result)return gate;
 const packet=result.packet,cycle=packet?.run_cycle,execution=packet?.execution;
 const resultUid=result.wall_unique_id;
 $('autonomous-run-result-target').textContent='本次请求 UID：'+resultUid+(uid&&uid!==resultUid?'；当前已选择另一实例，本次回执仍属于上述 UID。':'');
 $('autonomous-run-status').textContent='Owner 费用执行：'+status(result.status)+'；七角色依赖调度：'+status(cycle?.status)+(result.reason?' · '+result.reason:'')+(result.server_reason?' · '+result.server_reason:'')+(result.http_status!==undefined?' · HTTP '+result.http_status:'')+(refreshStatus?' · '+refreshStatus:'');
 const summary=cycle?.dispatch_summary??{};
 $('autonomous-run-summary').textContent=packet?'Owner POST 尝试：'+flag(execution?.owner_post_attempted)+'；避免重复计算：'+flag(execution?.duplicate_calculation_prevented)+'。逻辑角色 '+count(summary.logical_role_count)+' / 语义职责 '+count(summary.semantic_responsibility_count)+' / 注册工具 '+count(summary.registered_tool_count)+' / 本次工具调用 '+count(summary.registered_tool_invocations)+'；LLM 调用 '+count(summary.LLM_count)+'。这些计数来自本次回执。':'尚无可绑定的执行回执；不能确认 Owner 是否完成，本页不会自动再次提交。';
 tableRows(doc,$('autonomous-role-rows'),rows(packet?.role_statuses),[row=>text(row.role_id),row=>status(row.status),row=>strings(row.responsibility_ids).join(' · ')||'未提供',row=>strings(row.capability_ids).join(' · ')||'未提供',row=>strings(row.reasons??row.reason).join(' · ')||'未报告阻断原因'],'角色执行状态未观察。');
 tableRows(doc,$('autonomous-tool-rows'),rows(packet?.tool_registry?.tools),[row=>text(row.tool_name),row=>text(row.role_id),row=>status(row.status),row=>strings(row.reason).join(' · ')||'未报告阻断原因'],'工具执行状态未观察。');
 const capabilities=rows(cycle?.capabilities),graph=cycle?.dependency_graph&&typeof cycle.dependency_graph==='object'&&!Array.isArray(cycle.dependency_graph)?cycle.dependency_graph:{},names=[...new Set([...Object.keys(graph),...capabilities.map(row=>row.capability).filter(value=>typeof value==='string')])];
 tableRows(doc,$('autonomous-dag-rows'),names.map(name=>({name,nodes:capabilities.filter(row=>row.capability===name)})),[row=>row.name,row=>Array.isArray(graph[row.name])?graph[row.name].join('、')||'无前置依赖':'依赖未观察',row=>row.nodes.length===1?status(row.nodes[0].status):row.nodes.length?'重复节点，未绑定':'状态未观察',row=>row.nodes.length===1?'操作 '+flag(row.nodes[0].operation_invoked)+' / 注册工具 '+flag(row.nodes[0].registered_tool_invoked):'未观察',row=>row.nodes.length===1?strings(row.nodes[0].reason).join(' · ')||'未报告阻断原因':'节点结果未唯一绑定'],'依赖图结果未观察。');
 $('autonomous-run-batches').textContent='可调度批次（Owner 原顺序）：'+(Array.isArray(cycle?.ready_batches)?JSON.stringify(cycle.ready_batches):'未观察');
 $('autonomous-run-trace').textContent=JSON.stringify({request:{mode_id:'material_mode',wall_unique_id:resultUid},result_status:result.status,reason:result.reason,server_reason:result.server_reason,http_status:result.http_status,refresh_status:refreshStatus,owner_response:result.raw??null},null,2);
 return gate;
}
export function mountAutonomousRunView({document:doc,fetch:fetcher,workspace}){
 if(!workspace||!doc.getElementById('autonomous-run'))return null;
 let view=workspace.getView(),current=workspace.getCurrent(),reading=workspace.isReading?.()??false,busy=false,result=null,refreshStatus=null;
 const render=()=>renderAutonomousRunView({document:doc,view,current,reading,busy,result,refreshStatus});
 const update=(nextView,nextCurrent,state={})=>{view=nextView;current=nextCurrent;reading=state.reading??false;render();};
 const run=async()=>{
  // Read current controller state again at the click boundary. No DOM-supplied
  // UID, hash, context, role, target list or qualification enters the command.
  view=workspace.getView();current=workspace.getCurrent();reading=workspace.isReading?.()??false;
  const gate=autonomousRunGate(view,current,{busy,reading});if(!gate.allowed){render();return null;}
  const command=gate.command;busy=true;refreshStatus=null;result={status:'running',wall_unique_id:command.wall_unique_id};render();
  try{const response=await fetcher(AUTONOMOUS_RUN_ENDPOINT,{method:'POST',cache:'no-store',headers:{Accept:'application/json','Content-Type':'application/json'},body:JSON.stringify(command)});const packet=await response.json();result=autonomousRunResult(packet,command.wall_unique_id,response.status);}
  catch{result={status:'unconfirmed',reason:'AUTONOMOUS_RUN_RESPONSE_UNCONFIRMED',wall_unique_id:command.wall_unique_id};}
  render();
  try{await workspace.read();refreshStatus='已请求只读刷新，当前观察状态见模型证据';}
  catch{refreshStatus='只读刷新未确认，请用刷新按钮核对原 Owner 状态';}
  finally{busy=false;view=workspace.getView();current=workspace.getCurrent();reading=workspace.isReading?.()??false;render();}
  return result;
 };
 doc.getElementById('autonomous-run').addEventListener('click',()=>void run());render();
 return {run,update,getResult:()=>result};
}
