// Read projections and closed commands for the authored eight-role successor.
// These checks never grant owner, scientific, release or freeze acceptance.
export const AGENT_RUN_ENDPOINT = '/api/agent-runs';
export const AGENT_RUN_SCHEMA = 'mas-agent-run-state/1.0';
export const AGENT_RUN_COMMAND_SCHEMA = 'mas-agent-run-command/1.0';
export const AGENT_PREPARATION_SCHEMA = 'mas-agent-run-preparation/1.0';
export const AGENT_FREEZE_COMMAND_SCHEMA = 'mas-agent-freeze-command/1.0';
export const AGENT_FREEZE_RESPONSE_SCHEMA = 'mas-agent-freeze-response/1.0';
export const AGENT_RUN_BODY_LIMIT = 65536;
export const ROLE_CATALOGUE = Object.freeze([
  ['project_bim_context', 'Project and BIM context'],
  ['material_component_binding', 'Material and component binding'],
  ['environmental_assessment', 'ENV · Environmental assessment'],
  ['economic_assessment', 'ECO · Cost assessment'],
  ['social_assessment', 'SOC · Independent evidence diagnostics'],
  ['constraint_evidence_quality', 'Constraints and evidence quality'],
  ['optimisation', 'Optimisation · Target interface'],
  ['explanation', 'Explanation and report'],
].map(([role_id, label]) => Object.freeze({role_id, label})));

const hashPattern = /^[a-f0-9]{64}$/;
const idPattern = /^[A-Za-z0-9_.:-]{1,160}$/;
const object = value => value !== null && typeof value === 'object' && !Array.isArray(value);
const rows = value => Array.isArray(value) ? value : [];
const nonempty = value => typeof value === 'string' && value.trim().length > 0;
const exactKeys = (value, required, optional = []) => object(value) && required.every(key => Object.hasOwn(value, key)) && Object.keys(value).every(key => [...required, ...optional].includes(key));
const count = value => Number.isSafeInteger(value) && value >= 0 ? value : null;
export const canonical = value => {
  if (Array.isArray(value)) return '[' + value.map(canonical).join(',') + ']';
  if (object(value)) return '{' + Object.keys(value).sort().map(key => JSON.stringify(key) + ':' + canonical(value[key])).join(',') + '}';
  return JSON.stringify(value);
};
export const copyJson = value => JSON.parse(JSON.stringify(value));

// English presentation only. None of these functions changes an input,
// receipt, command, operation ID, result reference or scientific fingerprint.
const sourceScript = /[\u3400-\u9fff]/;
const englishTerms = Object.freeze({
  '未观察':'Not observed','待处理':'Pending','运行中':'Running','等待证据或 Owner':'Waiting for evidence or the owner',
  '任务已结束':'Task finished','已取消':'Cancelled','失败':'Failed','不可用':'Unavailable','可用':'Available',
  '部分可用':'Partly available','本范围不适用':'Not applicable to this scope','对当前输入已过期':'Stale for current inputs',
  '已停用':'Disabled','复用原结果':'Original result reused','待补证据':'Evidence needed','等待依赖':'Waiting for dependencies',
  '中断待核对':'Interrupted; reconciliation needed','已核对未启动':'Confirmed not started','已记录调用意图':'Invocation intent recorded',
  '调用结果未知':'Operation outcome unknown','原 ID 未提供':'Original ID not supplied','字段未提供':'Field not supplied',
  '所属角色未提供':'Owning role not supplied','未报告':'Not reported','未提供':'Not supplied',
  '基础':'Foundation','外墙':'External wall','内墙':'Internal wall','楼板':'Floor','屋面':'Roof','窗':'Window',
  '承重／结构层':'Loadbearing structure','承重结构':'Loadbearing structure','保温层':'Insulation',
  '防水与保护层':'Waterproofing and protection','内饰面':'Interior finish','外饰面':'Exterior finish',
  'A 侧饰面':'Side A finish','B 侧饰面':'Side B finish','上表面饰面':'Upper finish','底面饰面':'Underside finish',
  '找平与荷载分布层':'Screed and load distribution','防水与覆盖层':'Weatherproofing and covering','玻璃':'Glazing',
  '完整外墙':'Whole external wall','费用':'Cost','生命周期 GWP':'Life-cycle GWP','生命周期成本':'Life-cycle cost',
  '模型实际厚度':'Actual model thickness','单位未提供':'Unit not supplied','数量不可用':'Quantity unavailable',
  '未知':'Unknown','未声明':'Not declared','不适用':'Not applicable','已观察':'Observed','未评估':'Not assessed',
  '原保存结果':'Original saved result','原保存值':'Original saved value','原数':'Original value',
  '净价':'Net price','整墙拆除':'Whole-wall demolition','处置':'Disposal','初始安装服务':'Initial installation service',
  '脚手架搭设':'Scaffold erection','脚手架周租':'Scaffold weekly rental','脚手架自身拆卸':'Scaffold dismantling',
  '安装阶段的脚手架':'Scaffolding during installation','替换阶段的脚手架':'Scaffolding during replacement',
  '外墙终期拆除阶段的脚手架':'Scaffolding during terminal wall demolition','已计算':'Calculated',
  '不需要本项服务':'Service not required','已包含在其他服务':'Included in another service','部分范围可用':'Some scopes available',
  '输入未通过':'Input validation failed','本范围费用已计算':'Cost calculated for this scope',
  '材料规格与Revit尺寸不一致，请更换尺寸匹配的材料':'The registered material specification does not match the Revit dimensions. Choose a material with matching dimensions.',
});
export function uiText(value, fallback='Source text retained in the referenced original record.') {
  if (value === null || value === undefined) return 'Not observed';
  const text = String(value);
  if (!sourceScript.test(text)) return text;
  if (Object.hasOwn(englishTerms, text)) return englishTerms[text];
  let translated = text;
  for (const phrase of Object.keys(englishTerms).sort((a,b)=>b.length-a.length)) translated = translated.split(phrase).join(englishTerms[phrase]);
  return sourceScript.test(translated) ? fallback : translated.replaceAll('：', ': ').replaceAll('；', '; ').replaceAll('。', '. ').replaceAll('、', ', ');
}
export function identityLabel(value, identity, kind='Object') {
  return typeof value === 'string' && value.trim() && !sourceScript.test(value) && !(kind==='Material'&&value===identity)
    ? value : kind + ' ' + (typeof identity === 'string' && identity ? kind==='Material'?identity:identity.slice(0,32) : '(identity not supplied)');
}
export function materialLabel(identity) {
  const id = identity?.permanent_object_id ?? identity?.member_record_id ?? identity?.record_id;
  return 'Material ' + (typeof id === 'string' && id ? id : '(identity not supplied)');
}
export function presentationEvidence(value, depth=0) {
  if (typeof value === 'string') return uiText(value).slice(0,2048);
  if (value === null || typeof value !== 'object') return value;
  if (depth > 7) return {original_record_retained:true,detail:'Open the exact referenced source record for further detail.'};
  if (Array.isArray(value)) return value.slice(0,32).map(item=>presentationEvidence(item,depth+1)).concat(value.length>32?[{additional_original_items:value.length-32}]:[]);
  const output={}; let index=0;
  for (const [key,item] of Object.entries(value).slice(0,64)) output[sourceScript.test(key)?'original_source_field_'+(++index):key]=presentationEvidence(item,depth+1);
  if(Object.keys(value).length>64)output.additional_original_fields=Object.keys(value).length-64;
  return output;
}
export const evidenceJson = value => JSON.stringify(presentationEvidence(value),null,2);
// Human technical evidence only. Keep source numeric tokens outside Number;
// the ordinary parsed DTO and all command/canonical serializers stay unchanged.
export function sourceEvidenceJson(raw, project=value=>value) {
  if(typeof raw!=='string')throw TypeError('ORIGINAL_EVIDENCE_JSON_TEXT_REQUIRED');
  JSON.parse(raw); // Validate the original grammar before masking any tokens.
  const tokens=/"(?:\\[\s\S]|[^"\\])*"|-?(?:0|[1-9][0-9]*)(?:\.[0-9]+)?(?:[eE][+-]?[0-9]+)?/g;
  const strings=Array.from(raw.matchAll(tokens),match=>match[0]).filter(token=>token.startsWith('"')).map(token=>JSON.parse(token));
  let prefix='\u0000mas:original-number:';
  while(strings.some(value=>value.includes(prefix)))prefix+=':';
  const numbers=[];
  const masked=raw.replace(tokens,token=>{
    if(token.startsWith('"'))return token;
    const index=numbers.push(token)-1;
    return JSON.stringify(prefix+index);
  });
  const projected=presentationEvidence(project(JSON.parse(masked)));
  return JSON.stringify(projected,null,2).replace(/"(?:\\[\s\S]|[^"\\])*"/g,token=>{
    const value=JSON.parse(token);
    if(!value.startsWith(prefix))return token;
    const index=value.slice(prefix.length);
    return /^(?:0|[1-9][0-9]*)$/.test(index)&&Object.hasOwn(numbers,index)?numbers[index]:token;
  });
}
export function englishDom(root) {
  if(!root)return;
  if(root.nodeType===3){root.nodeValue=uiText(root.nodeValue);return;}
  if(Object.hasOwn(root,'_text'))root._text=uiText(root._text);
  for(const attribute of ['title','aria-label','aria-description','placeholder']) {
    const value=root.getAttribute?.(attribute)??root.attributes?.[attribute];
    if(typeof value==='string'&&sourceScript.test(value))root.setAttribute?.(attribute,uiText(value));
  }
  for(const child of Array.from(root.childNodes??root.children??[]))englishDom(child);
}
export function preservePresentation(doc,root,render) {
  const active=doc.activeElement,activeId=active?.id,selectionStart=active?.selectionStart,selectionEnd=active?.selectionEnd;
  const path=[];let anchor=active;
  while(anchor&&!anchor.id&&anchor!==root){const parent=anchor.parentNode;if(!parent)break;path.unshift(Array.from(parent.childNodes??parent.children??[]).indexOf(anchor));anchor=parent;}
  const anchorId=anchor?.id,scroll=doc.scrollingElement,scrollTop=scroll?.scrollTop,scrollLeft=scroll?.scrollLeft;
  const snapshot=new Map(),drafts=new Map();
  const visit=node=>{if(node?.tagName==='DETAILS'&&node.id)snapshot.set(node.id,node.open);if(['INPUT','TEXTAREA'].includes(node?.tagName)&&node.id)drafts.set(node.id,{value:node.value,checked:node.checked});for(const child of Array.from(node?.children??[]))visit(child);};
  visit(root); const result=render();
  for(const [id,open] of snapshot){const detail=doc.getElementById(id);if(detail)detail.open=open;}
  for(const [id,draft] of drafts){const field=doc.getElementById(id);if(field){field.value=draft.value;if(typeof draft.checked==='boolean')field.checked=draft.checked;}}
  if(active?.isConnected===false){let replacement=activeId?doc.getElementById(activeId):anchorId?doc.getElementById(anchorId):null;if(!activeId)for(const index of path)replacement=(replacement?.childNodes??replacement?.children??[])[index];replacement?.focus?.({preventScroll:true});if(Number.isInteger(selectionStart))replacement?.setSelectionRange?.(selectionStart,selectionEnd);}
  if(scroll&&Number.isFinite(scrollTop)){scroll.scrollTop=scrollTop;scroll.scrollLeft=scrollLeft;}
  englishDom(root);return result;
}
export function acceptanceView(role={}) {
  const adopted = Array.isArray(role.adopted_result_refs) ? role.adopted_result_refs : Array.isArray(role.accepted_result_refs) ? role.accepted_result_refs : null;
  const receipt=role.dispatch?.receipt??role.dispatch?.result??role.dispatch?.outcome??role;
  const operation=receipt.operation_outcome??role.operation_outcome;
  return {accepted_refs:adopted??[],acceptance_recorded:adopted!==null,
    eligibility:role.eligibility?.status??'unrecorded',operation_outcome:['settled','unknown'].includes(operation)?operation:'unrecorded',
    persistence:receipt.persistence??role.persistence??null,owner_receipt:receipt.owner_receipt??role.owner_receipt??null,
    historical_refs:rows(role.result_refs),side_effects:receipt.side_effects??role.side_effects??null,
    result_acceptance:receipt.result_acceptance??role.result_acceptance??null,saved_native_binding:receipt.saved_native_binding??role.saved_native_binding??null,
    observation:{operation_outcome:role.operation_outcome??'unrecorded',persistence:role.persistence??null,result_acceptance:role.result_acceptance??null,side_effects:role.side_effects??null,owner_receipt:role.owner_receipt??null}};
}
export function acceptedValues(role={}) {
  const acceptance=acceptanceView(role),output=[],receipt=role.owner_receipt??acceptance.owner_receipt;
  if(!receipt)return output;
  for(const ref of acceptance.accepted_refs){
    const pin=receipt.original_eco_result_pin;
    if(typeof ref?.json_pointer!=='string'||!ref.json_pointer.startsWith('/')||!hashPattern.test(pin?.sha256??'')||pin.sha256!==(ref.sha256??ref.result_sha256)||pin.bytes!==ref.bytes)continue;
    let parent=receipt,value=receipt;const parts=ref.json_pointer.slice(1).split('/').map(part=>part.replaceAll('~1','/').replaceAll('~0','~'));
    for(const part of parts){parent=value;value=value&&typeof value==='object'&&Object.hasOwn(value,part)?value[part]:undefined;}
    const unit=parent?.unit??role.result_acceptance?.scopes?.find(scope=>scope.scope_name===ref.scope_name&&scope.indicator===ref.indicator)?.unit??acceptance.result_acceptance?.scopes?.find(scope=>scope.scope_name===ref.scope_name&&scope.indicator===ref.indicator)?.unit;
    if(typeof value==='string'&&/^-?(?:0|[1-9]\d*)(?:\.\d+)?(?:[eE][+-]?\d+)?$/.test(value)&&typeof unit==='string'&&unit)output.push({value_lexeme:value,unit,indicator:ref.indicator,scope_name:ref.scope_name,reference:ref});
  }
  return output;
}
export function wholeDisplayView(state) {
  const ref=state?.whole_display_ref,decimal=value=>typeof value==='string'&&/^-?(?:0|[1-9]\d*)(?:\.\d+)?(?:[eE][+-]?\d+)?$/.test(value);
  const adopted=rows(state?.adopted_result_refs),required=rows(ref?.required_contribution_refs),pin=ref?.owner_package_pin;
  if(!ref||!object(state?.command?.freeze_ref)||!Array.isArray(ref.instance_refs)||!ref.instance_refs.length||ref.kind!=='original_owner_whole_display'||ref.representation_only!==true||ref.scientific_whole_result!==false||ref.new_scientific_result_issued!==false||!decimal(ref.value_lexeme)||typeof ref.unit!=='string'||!ref.unit||!hashPattern.test(pin?.sha256??'')||!Number.isSafeInteger(pin.bytes)||pin.bytes<=0||ref.sha256!==pin.sha256||ref.bytes!==pin.bytes||ref.json_pointer!=='/candidate_ranges/component'||!hashPattern.test(ref.preparation_sha256??'')||!nonempty(ref.snapshot_id)||!object(ref.context_binding)||canonical(ref.freeze_ref)!==canonical(state?.command?.freeze_ref)||canonical(ref.instance_refs)!==canonical(state?.command?.instance_refs)||required.length!==4||!required.every(item=>adopted.some(current=>canonical(current)===canonical(item))))return {status:'unavailable',reference:null,value_lexeme:null,range:null};
  const scoped=ref.current_scoped_display,component=scoped?.component_view;
  const range=scoped?.representation_only===true&&scoped.scientific_comparability_granted===false&&canonical(scoped.owner_package_pin)===canonical(pin)&&hashPattern.test(scoped.envelope_sha256??'')&&hashPattern.test(scoped.candidate_pool_hash??'')&&component?.status==='available'&&component.V===ref.value_lexeme&&[component.L,component.H].every(decimal)?{...component,candidate_pool_hash:scoped.candidate_pool_hash}:null;
  return {status:'available',reference:ref,value_lexeme:ref.value_lexeme,unit:ref.unit,range,fixture_only:ref.fixture_only===true||state.fixture_only===true};
}
const same = (left, right) => canonical(left) === canonical(right);
const forbiddenGrant = value => {
  if (Array.isArray(value)) return value.some(forbiddenGrant);
  if (!object(value)) return false;
  return Object.entries(value).some(([key, item]) => /^(?:accepted|accepted_by_owner|owner_qualified|scientificReady|scientific_ready|release_admitted|runtime_authorized|fixture_only)$/.test(key) || forbiddenGrant(item));
};
const jsonSafe = (value, depth = 0) => depth <= 24 && (value === null || typeof value === 'string' || typeof value === 'boolean' || typeof value === 'number' && Number.isFinite(value) || Array.isArray(value) && value.every(item => jsonSafe(item, depth + 1)) || object(value) && Object.values(value).every(item => jsonSafe(item, depth + 1)));
const requireValue = (condition, reason) => { if (!condition) throw Error(reason); };

export function validateFreezeRef(ref, modeId) {
  requireValue(exactKeys(ref, ['freeze_id', 'sha256', 'record_sha256', 'identity']), 'EXACT_FREEZE_REFERENCE_REQUIRED');
  requireValue(['freeze_id', 'sha256', 'record_sha256'].every(key => hashPattern.test(ref[key] ?? '')), 'EXACT_FREEZE_HASH_REQUIRED');
  requireValue(exactKeys(ref.identity, ['mode_id', 'case_id', 'mode_session_id']) && ref.identity.mode_id === modeId && ['case_id', 'mode_session_id'].every(key => nonempty(ref.identity[key])), 'FREEZE_MODE_CASE_SESSION_MISMATCH');
  return ref;
}

export function buildAgentRunCommand(input, requestId, predecessorRunId = null) {
  requireValue(object(input) && jsonSafe(input) && !forbiddenGrant(input), 'CALLER_QUALIFICATION_FIELDS_REFUSED');
  requireValue(exactKeys(input, ['schema_version', 'mode_id', 'workflow_path', 'freeze_ref', 'instance_refs', 'goals'], ['request_id', 'predecessor_run_id']), 'CLOSED_AGENT_RUN_COMMAND_REQUIRED');
  requireValue(input.schema_version === AGENT_RUN_COMMAND_SCHEMA && input.workflow_path === 'path_b', 'PATH_B_COMMAND_SCHEMA_REQUIRED');
  requireValue(['material_mode', 'component_mode'].includes(input.mode_id), 'EXACT_MODE_REQUIRED');
  requireValue(idPattern.test(requestId ?? ''), 'EXACT_REQUEST_ID_REQUIRED');
  validateFreezeRef(input.freeze_ref, input.mode_id);
  requireValue(Array.isArray(input.instance_refs) && input.instance_refs.length > 0, 'EXACT_INSTANCE_REFS_REQUIRED');
  const identities = new Set();
  for (const ref of input.instance_refs) {
    requireValue(exactKeys(ref, ['component_id', 'instance_id', 'identity_binding']) && nonempty(ref.component_id) && nonempty(ref.instance_id), 'EXACT_INSTANCE_REFERENCE_REQUIRED');
    const identity = ref.identity_binding;
    requireValue(exactKeys(identity, ['document_id', 'element_unique_id', 'element_type_id', 'version_id', 'design_option_id', 'design_variant_id']) && ['document_id', 'element_unique_id', 'element_type_id', 'version_id'].every(key => nonempty(identity[key])) && ['design_option_id', 'design_variant_id'].every(key => identity[key] === null || nonempty(identity[key])) && identity.element_unique_id === ref.instance_id, 'EXACT_INSTANCE_BINDING_INCOMPLETE');
    const identityKey = canonical([ref.component_id, ref.instance_id]);
    requireValue(!identities.has(identityKey), 'DUPLICATE_INSTANCE_IDENTITY');
    identities.add(identityKey);
  }
  requireValue(Array.isArray(input.goals) && input.goals.length > 0 && input.goals.every(nonempty) && new Set(input.goals).size === input.goals.length, 'EXPLICIT_GOALS_REQUIRED');
  if (predecessorRunId !== null) requireValue(idPattern.test(predecessorRunId), 'EXACT_PREDECESSOR_RUN_ID_REQUIRED');
  const command = copyJson({schema_version: AGENT_RUN_COMMAND_SCHEMA, request_id: requestId, mode_id: input.mode_id, workflow_path: 'path_b', freeze_ref: input.freeze_ref, instance_refs: input.instance_refs, goals: input.goals, ...(predecessorRunId !== null ? {predecessor_run_id: predecessorRunId} : {})});
  requireValue(new TextEncoder().encode(JSON.stringify(command)).length <= AGENT_RUN_BODY_LIMIT, 'AGENT_RUN_COMMAND_TOO_LARGE');
  return command;
}

export function buildAgentFreezeCommand(input, requestId) {
  requireValue(exactKeys(input, ['schema_version', 'wall_unique_id', 'expected_preparation_sha256', 'expected_input_sha256'], ['request_id']) && !forbiddenGrant(input), 'CLOSED_AGENT_FREEZE_COMMAND_REQUIRED');
  requireValue(input.schema_version === AGENT_FREEZE_COMMAND_SCHEMA && idPattern.test(input.wall_unique_id ?? '') && hashPattern.test(input.expected_preparation_sha256 ?? '') && hashPattern.test(input.expected_input_sha256 ?? '') && idPattern.test(requestId ?? ''), 'EXACT_AGENT_FREEZE_IDENTITY_REQUIRED');
  return {schema_version: AGENT_FREEZE_COMMAND_SCHEMA, wall_unique_id: input.wall_unique_id, expected_preparation_sha256: input.expected_preparation_sha256, expected_input_sha256: input.expected_input_sha256, request_id: requestId};
}

export function commandFingerprint(command) {
  if (!object(command)) return null;
  const {request_id, predecessor_run_id, ...input} = command;
  return canonical(input);
}

export function selectedInstance(view, current) {
  if (view?.raw?.fixture_only === true || view?.raw?.observation?.fixture_only === true || view?.raw?.bounds?.fixture_only === true) return {allowed: false, reason: 'FIXTURE_OBSERVATION_CANNOT_AUTHORIZE_EXECUTION'};
  if (!current || !rows(view?.instances).includes(current)) return {allowed: false, reason: 'EXACT_SELECTED_INSTANCE_NOT_AVAILABLE'};
  const identity = current.identity_binding ?? {}, uid = identity.element_unique_id;
  if (!idPattern.test(uid ?? '') || current.instance_id !== uid || !nonempty(identity.document_id)) return {allowed: false, reason: 'EXACT_SELECTED_INSTANCE_IDENTITY_NOT_BOUND'};
  if (rows(view.instances).filter(row => row.identity_binding?.document_id === identity.document_id && row.identity_binding?.element_unique_id === uid).length !== 1) return {allowed: false, reason: 'SELECTED_UID_HAS_MULTIPLE_OBSERVED_VERSIONS'};
  return {allowed: true, uid, document_id: identity.document_id, component_id: current.component_id};
}

export function preparationModel(packet, selection, httpStatus = 200) {
  const refused = reason => ({status: 'unavailable', reason, http_status: httpStatus, raw: packet ?? null, fingerprint: null});
  if (httpStatus < 200 || httpStatus >= 300) return refused(packet?.reason ?? packet?.detail?.reason ?? (typeof packet?.detail === 'string' ? packet.detail : 'AGENT_RUN_PREPARATION_HTTP_' + httpStatus));
  if (packet?.schema_version !== AGENT_PREPARATION_SCHEMA || packet?.fixture_only === true) return refused('AGENT_RUN_PREPARATION_SCHEMA_NOT_BOUND');
  if (!selection?.allowed) return refused(selection?.reason ?? 'EXACT_SELECTED_INSTANCE_NOT_AVAILABLE');
  if (!hashPattern.test(packet.preparation_sha256 ?? '') || !hashPattern.test(packet.input_sha256 ?? '')) return refused('EXACT_PREPARATION_HASH_REQUIRED');
  if (!['available', 'freeze_required'].includes(packet.status)) return refused(packet.reason ?? 'AGENT_RUN_PREPARATION_UNAVAILABLE');
  try {
    const freezeBinding = packet.freeze_binding === undefined ? null : validateFreezeBinding(packet.freeze_binding, selection);
    if (packet.status === 'freeze_required') {
      const command = buildAgentFreezeCommand(packet.freeze_command, 'preparation-preview');
      requireValue(command.wall_unique_id === selection.uid && command.expected_preparation_sha256 === packet.preparation_sha256 && command.expected_input_sha256 === packet.input_sha256, 'FREEZE_PREPARATION_INSTANCE_MISMATCH');
      return {status: 'freeze_required', reason: packet.reason ?? 'ACCEPTED_INPUT_FREEZE_REQUIRED', preparation_sha256: packet.preparation_sha256, input_sha256: packet.input_sha256, freeze_command: copyJson(packet.freeze_command), freeze_binding: freezeBinding, fingerprint: canonical({preparation_sha256: packet.preparation_sha256, input_sha256: packet.input_sha256, freeze_command: packet.freeze_command, selection, ...(freezeBinding ? {freeze_binding: freezeBinding} : {})}), raw: packet, http_status: httpStatus};
    }
    const command = buildAgentRunCommand(packet.command, 'preparation-preview');
    requireValue(command.instance_refs.some(ref => ref.instance_id === selection.uid && ref.component_id === selection.component_id && ref.identity_binding.document_id === selection.document_id), 'PREPARATION_INSTANCE_BINDING_MISMATCH');
    requireValue(command.freeze_ref.freeze_id === packet.input_sha256, 'PREPARATION_FREEZE_INPUT_HASH_MISMATCH');
    if (freezeBinding) requireValue(same(command.freeze_ref.identity, freezeBinding.identity) && same(command.instance_refs, freezeBinding.instance_refs), 'PREPARATION_FREEZE_BINDING_MISMATCH');
    return {status: 'available', reason: null, preparation_sha256: packet.preparation_sha256, input_sha256: packet.input_sha256, command: copyJson(packet.command), freeze_binding: freezeBinding, fingerprint: canonical({preparation_sha256: packet.preparation_sha256, input_sha256: packet.input_sha256, command: commandFingerprint(command), ...(freezeBinding ? {freeze_binding: freezeBinding} : {})}), raw: packet, http_status: httpStatus};
  } catch (error) { return refused(error.message); }
}

export function validateFreezeBinding(binding, selection = null) {
  requireValue(exactKeys(binding, ['identity', 'instance_refs', 'context_sha256']) && hashPattern.test(binding.context_sha256 ?? ''), 'EXACT_FREEZE_CONTEXT_BINDING_REQUIRED');
  const placeholder = '0'.repeat(64), command = buildAgentRunCommand({schema_version: AGENT_RUN_COMMAND_SCHEMA, mode_id: binding.identity?.mode_id, workflow_path: 'path_b', freeze_ref: {freeze_id: placeholder, sha256: placeholder, record_sha256: placeholder, identity: binding.identity}, instance_refs: binding.instance_refs, goals: ['sustainability_screening']}, 'freeze-binding-read');
  if (selection) requireValue(command.instance_refs.length === 1 && command.instance_refs[0].instance_id === selection.uid && command.instance_refs[0].component_id === selection.component_id && command.instance_refs[0].identity_binding.document_id === selection.document_id, 'FREEZE_CONTEXT_INSTANCE_MISMATCH');
  return copyJson(binding);
}

async function canonicalSha256(value) {
  requireValue(typeof globalThis.crypto?.subtle?.digest === 'function', 'FREEZE_OPERATION_HASH_VERIFIER_UNAVAILABLE');
  const digest = await globalThis.crypto.subtle.digest('SHA-256', new TextEncoder().encode(canonical(value)));
  return Array.from(new Uint8Array(digest), byte => byte.toString(16).padStart(2, '0')).join('');
}

export async function verifyFreezeOperation(next, command, expectedBinding, expectedOwnerScope) {
  requireValue(['available', 'freeze_required'].includes(next?.status), next?.reason ?? 'FREEZE_OPERATION_READ_UNCONFIRMED');
  requireValue(next?.preparation_sha256 === command.expected_preparation_sha256 && next?.input_sha256 === command.expected_input_sha256, 'FREEZE_OPERATION_INPUT_CHANGED');
  requireValue(expectedBinding && same(next.freeze_binding, expectedBinding), 'FREEZE_OPERATION_CONTEXT_MISMATCH');
  const read = next.raw?.freeze_operation_read;
  requireValue(read?.status === 'published' && read.read_only === true && Array.isArray(next.raw?.freeze_operation_receipts), read?.reason ?? 'FREEZE_OPERATION_BRIDGE_NOT_PUBLISHED');
  const receipts = next.raw.freeze_operation_receipts.filter(item => item?.request_id === command.request_id);
  requireValue(receipts.length <= 1, 'FREEZE_OPERATION_DUPLICATE_REQUEST_RECEIPT');
  if (receipts.length === 0) return {status: 'pending', request_id: command.request_id};
  const receipt = receipts[0], response = receipt.original_response, pin = receipt.original_response_pin, requestPin = receipt.original_request_pin;
  requireValue(receipt.schema_version === 'mas-agent-freeze-operation-receipt/1.0' && receipt.operation_kind === 'path_b_actual_input_freeze_accept_start' && receipt.operation_outcome === 'settled' && receipt.fixture_only === false && receipt.scientificReady === false, 'FREEZE_OPERATION_RECEIPT_NOT_BOUND');
  requireValue(receipt.command_binding === 'canonical_projection_from_original_path_b_request' && same(receipt.command, command) && receipt.command_sha256 === await canonicalSha256(command), 'FREEZE_OPERATION_COMMAND_MISMATCH');
  requireValue(response?.request_id === command.request_id && response.freeze_id === command.expected_input_sha256 && response.input_sha256 === command.expected_input_sha256 && response.event_path_id === 'Path_B' && idPattern.test(response.saved_request_id ?? ''), 'FREEZE_OPERATION_ORIGINAL_RESPONSE_MISMATCH');
  requireValue(Number.isSafeInteger(requestPin?.bytes) && requestPin.bytes > 0 && hashPattern.test(requestPin.sha256 ?? '') && response.request_sha256 === requestPin.sha256 && pin?.bytes === new TextEncoder().encode(canonical(response)).length && pin.sha256 === await canonicalSha256(response), 'FREEZE_OPERATION_ORIGINAL_BYTES_MISMATCH');
  const acceptance = response.owner_acceptance, scope = acceptance?.owner_scope;
  requireValue(exactKeys(expectedOwnerScope, ['mode_id', 'case_id', 'mode_session_id', 'component_id', 'path_id']) && nonempty(expectedOwnerScope.component_id) && expectedOwnerScope.path_id === 'Path_A' && same({mode_id: expectedOwnerScope.mode_id, case_id: expectedOwnerScope.case_id, mode_session_id: expectedOwnerScope.mode_session_id}, expectedBinding.identity), 'FREEZE_OPERATION_EXACT_OWNER_SCOPE_REQUIRED');
  requireValue(acceptance?.accepted_saved_by_original_owner === true && acceptance.acceptance_kind === 'input_persistence_only' && acceptance.fixture_only === false && acceptance.scientificReady === false && hashPattern.test(acceptance.project_scope_raw_sha256 ?? '') && same(scope, expectedOwnerScope), 'FREEZE_OPERATION_ORIGINAL_OWNER_SCOPE_MISMATCH');
  validateFreezeRef(receipt.freeze_ref, expectedBinding.identity.mode_id);
  requireValue(receipt.freeze_ref.sha256 === command.expected_input_sha256 && receipt.freeze_ref.freeze_id === command.expected_input_sha256 && response.saved_record_sha256 === receipt.freeze_ref.record_sha256 && same(receipt.freeze_ref.identity, expectedBinding.identity) && same(receipt.freeze_binding, expectedBinding), 'FREEZE_OPERATION_SAVED_FREEZE_MISMATCH');
  requireValue(next.status === 'available' && same(next.command.freeze_ref, receipt.freeze_ref) && same(next.command.instance_refs, expectedBinding.instance_refs), 'FREEZE_OPERATION_PREPARATION_READBACK_MISMATCH');
  return {status: 'confirmed', receipt: copyJson(receipt)};
}

export function verifyFreezeResponse(packet, command, httpStatus = 200) {
  requireValue(httpStatus >= 200 && httpStatus < 300 && packet?.schema_version === AGENT_FREEZE_RESPONSE_SCHEMA && ['saved', 'reused'].includes(packet.status), packet?.reason ?? 'AGENT_FREEZE_RESPONSE_UNCONFIRMED');
  requireValue(packet.preparation_sha256 === command.expected_preparation_sha256, 'FREEZE_RESPONSE_PREPARATION_MISMATCH');
  requireValue(packet.input_sha256 === command.expected_input_sha256 && packet.freeze_ref?.freeze_id === command.expected_input_sha256, 'FREEZE_RESPONSE_INPUT_MISMATCH');
  validateFreezeRef(packet.freeze_ref, packet.freeze_ref?.identity?.mode_id);
  return copyJson(packet);
}

export function agentRunGate({selection, preparation, busy = false, reading = false, needsAdoption = false, uncertain = false} = {}) {
  if (busy) return {allowed: false, reason: 'AGENT_RUN_COMMAND_IN_PROGRESS'};
  if (reading) return {allowed: false, reason: 'MODEL_OBSERVATION_READ_PENDING'};
  if (uncertain) return {allowed: false, reason: 'COMMAND_OUTCOME_UNCONFIRMED_READ_EXISTING_RUN'};
  if (!selection?.allowed) return {allowed: false, reason: selection?.reason ?? 'EXACT_SELECTED_INSTANCE_NOT_AVAILABLE'};
  if (!['available', 'freeze_required'].includes(preparation?.status)) return {allowed: false, reason: preparation?.reason ?? 'AGENT_RUN_PREPARATION_NOT_READ'};
  if (needsAdoption) return {allowed: false, reason: 'MODEL_CONTEXT_ADOPTION_REQUIRED'};
  return {allowed: true, reason: null, freeze_required: preparation.status === 'freeze_required'};
}

// The original Owner may publish a start/operation read without a run state.
// This classifies that read only; it never supplies roles, task completion,
// scientific acceptance, queue settlement or permission to repeat a write.
export function readStartDispositionResponse(packet, {runId = null, requestId = null, httpStatus = 200} = {}) {
  const refused = reason => ({status: 'unconfirmed', reason, http_status: httpStatus, raw: packet ?? null});
  const pin = value => exactKeys(value, ['bytes', 'sha256']) && Number.isSafeInteger(value.bytes) && value.bytes > 0 && hashPattern.test(value.sha256 ?? '');
  if (httpStatus !== 200 || packet?.schema_version !== 'mas-agent-start-disposition/1.0' || typeof packet.run_id !== 'string' || !/^mas-agent-run:sha256:[a-f0-9]{64}$/.test(packet.run_id) || typeof packet.request_id !== 'string' || !idPattern.test(packet.request_id) || typeof packet.command_sha256 !== 'string' || !hashPattern.test(packet.command_sha256) || packet.read_only !== true || packet.retry_authorized !== false || packet.fixture_only !== false) return refused('AGENT_START_DISPOSITION_READ_NOT_BOUND');
  if (runId !== null && packet.run_id !== runId) return refused('AGENT_RUN_RESPONSE_ID_MISMATCH');
  if (requestId !== null && packet.request_id !== requestId) return refused('AGENT_START_DISPOSITION_REQUEST_MISMATCH');
  if (Object.hasOwn(packet, 'queue_settlement') && packet.queue_settlement !== 'unrecorded') return refused('AGENT_START_DISPOSITION_READ_NOT_BOUND');
  const completions = packet.operation_completions;
  if (completions !== undefined) {
    if (!Array.isArray(completions) || !completions.length || !completions.every(row => object(row) && ['agent_start', 'agent_resume', 'agent_cancel'].includes(row.operation) && row.run_id === packet.run_id && typeof row.request_id === 'string' && idPattern.test(row.request_id) && typeof row.command_sha256 === 'string' && hashPattern.test(row.command_sha256) && row.fixture_only === false && row.retry_authorized === false && pin(row.original_http_request_pin) && ['queued_or_in_flight', 'completed'].includes(row.phase) && (row.phase !== 'completed' || ['returned', 'failed', 'unknown'].includes(row.outcome)))) return refused('AGENT_START_DISPOSITION_READ_NOT_BOUND');
    const latest = completions.at(-1);
    if (latest.request_id !== packet.request_id || latest.command_sha256 !== packet.command_sha256 || latest.operation === 'agent_start' && packet.run_id !== 'mas-agent-run:sha256:' + packet.command_sha256) return refused('AGENT_START_DISPOSITION_READ_NOT_BOUND');
  } else if (packet.run_id !== 'mas-agent-run:sha256:' + packet.command_sha256) return refused('AGENT_START_DISPOSITION_READ_NOT_BOUND');
  const kind = packet.disposition;
  if (kind === 'unknown') {
    if (packet.status !== 'unknown' || !nonempty(packet.reason)) return refused('AGENT_START_DISPOSITION_READ_NOT_BOUND');
  } else {
    if (packet.status !== 'available' || !exactKeys(packet.command_ref, ['path', 'bytes', 'sha256']) || !nonempty(packet.command_ref.path) || !pin({bytes: packet.command_ref.bytes, sha256: packet.command_ref.sha256}) || !object(packet.owner_binding) || !object(packet.command_binding)) return refused('AGENT_START_DISPOSITION_READ_NOT_BOUND');
    if (kind === 'absent') {
      if (packet.create_operation_present !== false || packet.run_header_present !== false || packet.revision_event_records !== 0 || packet.settlement !== 'no_committed_create_or_run_records_at_this_owner_read') return refused('AGENT_START_DISPOSITION_READ_NOT_BOUND');
    } else if (kind === 'recorded') {
      if (packet.create_operation_present !== true || packet.run_header_present !== true || count(packet.revision) === null || count(packet.revision_event_records) === null || count(packet.event_count) === null || packet.settlement !== 'committed_original_create' || packet.saved_command_sha256 !== packet.command_sha256 || !['original_request_pin', 'original_response_pin', 'original_run_header_pin', 'original_state_record_pin'].every(key => pin(packet[key])) || typeof packet.original_response_utf8 !== 'string') return refused('AGENT_START_DISPOSITION_READ_NOT_BOUND');
    } else return refused('AGENT_START_DISPOSITION_READ_NOT_BOUND');
  }
  return {status: 'start_disposition', disposition: copyJson(packet), http_status: httpStatus, raw: packet};
}

export function readRunResponse(packet, {runId = null, command = null, minimumRevision = null, httpStatus = 200, requestId = null} = {}) {
  const refused = reason => ({status: 'unconfirmed', reason, http_status: httpStatus, raw: packet ?? null});
  if (httpStatus < 200 || httpStatus >= 300) return refused(packet?.reason ?? packet?.detail?.reason ?? (typeof packet?.detail === 'string' ? packet.detail : 'AGENT_RUN_HTTP_' + httpStatus));
  if (packet?.schema_version === 'mas-agent-start-disposition/1.0') return readStartDispositionResponse(packet, {runId, requestId: requestId ?? command?.request_id ?? null, httpStatus});
  if (packet?.schema_version !== AGENT_RUN_SCHEMA || !idPattern.test(packet?.run_id ?? '') || !Number.isSafeInteger(packet?.revision) || packet.revision < 0 || !object(packet.roles) || Object.keys(packet.roles).length !== ROLE_CATALOGUE.length || !ROLE_CATALOGUE.every(role => Object.hasOwn(packet.roles, role.role_id))) return refused('AGENT_RUN_RESPONSE_SCHEMA_NOT_BOUND');
  if (runId !== null && packet.run_id !== runId) return refused('AGENT_RUN_RESPONSE_ID_MISMATCH');
  try { buildAgentRunCommand(packet.command, packet.command?.request_id, packet.command?.predecessor_run_id ?? null); }
  catch { return refused('AGENT_RUN_RESPONSE_COMMAND_NOT_BOUND'); }
  if (command !== null && !same(packet.command, command)) return refused('AGENT_RUN_RESPONSE_INPUT_MISMATCH');
  if (minimumRevision !== null && packet.revision < minimumRevision) return refused('AGENT_RUN_RESPONSE_REVISION_REGRESSED');
  return {status: 'confirmed', state: copyJson(packet), http_status: httpStatus};
}

// These are presentation groups, never new owner requests. Combine only an
// exact evidence question/scope and preserve every original role contribution.
export function mergeRequests(requests) {
  const groups = new Map();
  rows(requests).forEach((request, index) => {
    if (!object(request)) return;
    const scoped = object(request.identity) && object(request.freeze_ref) && Array.isArray(request.instance_refs) && Array.isArray(request.requested_fields) && nonempty(request.request_type);
    const key = scoped ? 'scope:' + canonical({request_type: request.request_type, requested_fields: [...request.requested_fields].sort((left, right) => canonical(left).localeCompare(canonical(right))), identity: request.identity, freeze_ref: request.freeze_ref, instance_refs: request.instance_refs, status: request.status}) : nonempty(request.request_id) ? 'id:' + request.request_id : 'row:' + index;
    const group = groups.get(key) ?? {key, request_ids: [], request_types: [], fields: [], reasons: [], affected_parts: [], affected_roles: [], input_fingerprints: [], original_requests: []};
    const add = (target, values) => { for (const value of rows(values)) if (!target.some(item => same(item, value))) target.push(copyJson(value)); };
    add(group.request_ids, request.request_id ? [request.request_id] : []);
    add(group.request_types, request.request_type ? [request.request_type] : request.type ? [request.type] : []);
    add(group.fields, request.requested_fields ?? request.fields ?? (request.field ? [request.field] : request.missing_field ? [request.missing_field] : []));
    add(group.reasons, request.reasons ?? (request.reason ? [request.reason] : []));
    add(group.affected_parts, request.affected_parts ?? request.instance_refs ?? []);
    add(group.affected_roles, request.affected_roles ?? (request.role_id ? [request.role_id] : []));
    add(group.input_fingerprints, request.input_fingerprint ? [request.input_fingerprint] : []);
    group.original_requests.push(copyJson(request));
    groups.set(key, group);
  });
  return [...groups.values()];
}

const roleResultRefs = role => rows(role?.result_refs);
export function agentRunViewModel(state = null, {preparation = null, history = [], events = [], error = null, needsAdoption = false} = {}) {
  const roles = ROLE_CATALOGUE.map(registration => {
    const role = state?.roles?.[registration.role_id];
    return {...registration, task_status: role?.task_status ?? 'not_observed', result_status: role?.result_status ?? 'not_observed', reasons: rows(role?.reasons ?? role?.reason_codes ?? (role?.reason ? [role.reason] : [])), result_refs: roleResultRefs(role), provenance: role ? {decision: role.decision ?? null, reused_from: role.reused_from ?? null, dispatch: role.dispatch ?? null} : null, input_refs: rows(role?.input_refs), raw: role ?? null};
  });
  const metrics = state?.metrics ?? {};
  const participating = Array.isArray(metrics.participating_role_ids) && new Set(metrics.participating_role_ids).size === metrics.participating_role_ids.length && metrics.participating_role_ids.every(id => ROLE_CATALOGUE.some(role => role.role_id === id)) ? metrics.participating_role_ids.length : null;
  const changed = state !== null && (preparation?.status === 'available' && commandFingerprint(state.command) !== commandFingerprint(preparation.command) || preparation?.status === 'freeze_required');
  return {
    historical_read_only: state?.historical_read_only === true,
    registered_role_count: ROLE_CATALOGUE.length,
    participating_role_count: participating,
    tool_dispatch_intents: count(metrics.tool_dispatch_intents),
    tool_call_count: count(metrics.tool_call_attempts_confirmed),
    tool_return_receipts: count(metrics.tool_return_receipts),
    result_reuses: count(metrics.result_reuses),
    llm_call_count: count(metrics.LLM_calls),
    roles, panels: ['environmental_assessment', 'economic_assessment', 'social_assessment'].map(id => roles.find(role => role.role_id === id)),
    task_status: state?.task_status ?? 'not_observed', run_id: state?.run_id ?? null, revision: state?.revision ?? null,
    requests: mergeRequests(rows(state?.requests).filter(request => request?.status === undefined || request?.status === 'open')), result_refs: rows(state?.result_refs), events: rows(events), history: rows(history), error,
    stale_for_current_input: !!(changed || needsAdoption),
    optimization_disabled: true, llm_interface_only: true,
    can_resume: !!state && state.historical_read_only !== true && ['waiting', 'blocked', 'failed', 'interrupted'].includes(state.task_status),
    can_cancel: !!state && state.historical_read_only !== true && ['pending', 'running', 'waiting', 'blocked'].includes(state.task_status),
    raw: state,
  };
}

export function agentRunProxyRoute(rawUrl) {
  if (typeof rawUrl !== 'string') return null;
  const base = rawUrl.split(/[?#]/)[0];
  if (base !== AGENT_RUN_ENDPOINT && !base.startsWith(AGENT_RUN_ENDPOINT + '/')) return null;
  if (base === AGENT_RUN_ENDPOINT + '/preparation') {
    const match = /^\/api\/agent-runs\/preparation\?wall_unique_id=([^&#]+)$/.exec(rawUrl);
    requireValue(match !== null, 'AGENT_RUN_PREPARATION_CLOSED_QUERY_REQUIRED');
    let uid; try { uid = decodeURIComponent(match[1]); } catch { throw Error('AGENT_RUN_PREPARATION_CLOSED_QUERY_REQUIRED'); }
    requireValue(idPattern.test(uid) && encodeURIComponent(uid) === match[1], 'AGENT_RUN_PREPARATION_CLOSED_QUERY_REQUIRED');
    return {method: 'GET', path: rawUrl, operation: 'preparation', agentRun: true};
  }
  requireValue(rawUrl === base, 'AGENT_RUN_CLOSED_ROUTE_REQUIRED');
  if (base === AGENT_RUN_ENDPOINT) return {method: 'POST', path: base, operation: 'start', agentRun: true, autonomousRun: true};
  if (base === AGENT_RUN_ENDPOINT + '/freeze') return {method: 'POST', path: base, operation: 'freeze', agentRun: true, autonomousRun: true};
  const match = /^\/api\/agent-runs\/([A-Za-z0-9_.:-]{1,160})(?:\/(events|resume|cancel))?$/.exec(base);
  requireValue(match !== null && !['preparation', 'freeze', '.', '..'].includes(match[1]), 'AGENT_RUN_CLOSED_ROUTE_REQUIRED');
  const operation = match[2] ?? 'read', method = ['resume', 'cancel'].includes(operation) ? 'POST' : 'GET';
  return {method, path: base, operation, run_id: match[1], agentRun: true, ...(method === 'POST' ? {autonomousRun: true} : {})};
}

export function agentRunRequestGuard(request, expectedHost, route) {
  if (request.method !== route?.method) return {status: 405, reason: 'AGENT_RUN_METHOD_REFUSED'};
  const headers = request.headers ?? {}, match = /^127\.0\.0\.1:([1-9]\d{0,4})$/.exec(expectedHost ?? '');
  if (!match || Number(match[1]) > 65535 || headers.host !== expectedHost || (request.method === 'POST' ? headers.origin !== 'http://' + expectedHost : headers.origin && headers.origin !== 'http://' + expectedHost)) return {status: 403, reason: 'AGENT_RUN_EXACT_LOCAL_SAME_ORIGIN_REQUIRED'};
  if (request.method === 'GET') return null;
  const length = headers['content-length'];
  if (headers['content-type']?.split(';')[0].trim() !== 'application/json' || headers['transfer-encoding'] || !/^[1-9]\d{0,5}$/.test(length ?? '') || Number(length) > AGENT_RUN_BODY_LIMIT) return {status: 422, reason: 'AGENT_RUN_BOUNDED_JSON_COMMAND_REQUIRED'};
  return null;
}

export function parseAgentRunBody(raw, operation = 'start') {
  requireValue(typeof raw === 'string' && new TextEncoder().encode(raw).length <= AGENT_RUN_BODY_LIMIT, 'AGENT_RUN_COMMAND_TOO_LARGE');
  let value; try { value = JSON.parse(raw); } catch { throw Error('AGENT_RUN_JSON_REQUIRED'); }
  if (operation === 'freeze') return buildAgentFreezeCommand(value, value?.request_id);
  if (['resume', 'cancel'].includes(operation)) {
    requireValue(exactKeys(value, ['request_id']) && idPattern.test(value.request_id ?? ''), 'CLOSED_AGENT_RUN_ACTION_REQUIRED');
    return value;
  }
  requireValue(operation === 'start', 'AGENT_RUN_READ_BODY_REFUSED');
  return buildAgentRunCommand(value, value?.request_id, value?.predecessor_run_id ?? null);
}
