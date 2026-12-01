// Project intake and ordinary business-tool status. The API owns all admission,
// snapshot and result decisions; this view never calculates or sums ENV values.
// Fetch/FormData follow MDN and the official mdn/dom-examples Fetch patterns:
// https://developer.mozilla.org/en-US/docs/Web/API/Fetch_API/Using_Fetch
// https://developer.mozilla.org/en-US/docs/Web/API/XMLHttpRequest_API/Using_FormData_Objects
// https://github.com/mdn/dom-examples/tree/main/fetch
import {fixed2} from '../format-result.mjs';

// Exact state names only, projected from locked FACTS_R1.json (7673 bytes,
// sha256 be8ee8cfba86f6d849841e0b6dd6bf175a01c733ad55c8d42457849d46583534).
// This catalogue supplies choices, never factor values, mapping or admission.
const regionalStateNames = Object.freeze(["Baden-Württemberg", "Bayern", "Berlin", "Brandenburg", "Bremen", "Hamburg", "Hessen", "Mecklenburg-Vorpommern", "Niedersachsen", "Nordrhein-Westfalen", "Rheinland-Pfalz", "Saarland", "Sachsen", "Sachsen-Anhalt", "Schleswig-Holstein", "Thüringen"]);
const isRegionalState = value => typeof value === 'string' && regionalStateNames.includes(value);
const regionalIdentityKeys = ['mode', 'project_id', 'session_id', 'context_revision', 'workflow_path'];
const savedRegionalSelection = value => {
  const selection = value?.revision?.regional_price_request?.selection;
  return selection && typeof selection === 'object' && !Array.isArray(selection)
    && Object.keys(selection).length === 2 && isRegionalState(selection.state_name)
    && selection.coarse_state_estimate_explicitly_selected === true
    ? {state_name: selection.state_name, coarse_state_estimate_explicitly_selected: true} : null;
};

const roleLabels = {
  project_bim_context: '项目与 BIM 情境',
  material_component_binding: '材料与构件绑定',
  environmental_assessment: '环境评估',
  economic_assessment: '成本评估',
  constraint_evidence_quality: '约束与证据质量',
  optimisation: '优化',
  explanation: '解释与报告',
};
const materialLabels = {CORE: '承重层', EXTF: '外饰面', INSL: '保温层', INTF: '内饰面'};
const toolLabels = {
  read_current_wall_capture: '墙体观察', read_accepted_owner_reports: '原报告读取',
  verify_shared_display: '显示与原值核对', diagnose_business_quality: '证据缺口诊断',
  build_display_references: '结果追溯',
  prepare_eco_project_inputs: '成本项目输入检查',
  execute_eco_project: '项目成本计算', ECO_calculation: '成本分项计算',
  current_wall: '墙体观察', project_context: '项目情境', original_ENV_reports: '原环境报告',
  material_evidence_binding: '材料证据绑定', display_identity: '共享显示核对', ENV_read_reuse: '原环境结果复用边界',
  ECO_inputs: '成本输入', constraint_diagnostics: '约束检查', SOC_source_collection: '社会指标来源收集',
  quality_diagnostics: '证据质量检查', optimisation_boundary: '形式搜索边界', component_heatmap: '整体构件热力图',
  report_references: '报告追溯',
};
const stateLabels = {
  ok: '已完成', ready: '就绪', registered: '已注册', pending: '待补充',
  partial: '部分可用', unavailable: '不可用', blocked: '待前置条件', disabled: '关闭',
  not_run: '未运行', unknown: '尚未观察', configured: '已配置', configured_no_run: '已配置 · 未运行',
  configured_not_run: '已配置 · 未运行', api_ready_no_run: 'API 就绪 · 未调用',
  available: '可用', accepted: '已接收', uploaded: '已上传',
  prepared_not_run: '接口已准备 · 未调用', running: '运行中',
  pending_formal_release: '待正式发行', prepared_not_admitted: '已准备 · 未准入',
  candidate_tested_unbound: '候选已测 · 未绑定', pending_bindings: '待精确绑定',
  calculated: '已计算', completed: '已完成', not_required: '本事件无需使用',
  eligible_complete: '完整适用', completed_with_unavailable_scopes: '已返回 · 部分范围不可用',
  owner_qualified_scoped_cost_evaluated: '已计算所绑定范围', included_in_other_service: '已由其他服务覆盖',
  fixture_evaluated_not_a_project_result: '机制测试输出', invalid: '输入未通过核对',
  not_requested: '尚未请求执行',
  stale: '原情境观察 · 当前不可用',
  invoked: '已调用', registered_not_run: '已注册 · 未调用', current_binding_verified: '当前绑定已核验',
};
const reasonLabels = {
  ORIGINAL_RESULT_SNAPSHOTS_REMAIN_DISTINCT: '各材料结果保留不同原始快照，尚未形成同一当前墙体结果。',
  NO_ADMITTED_COMPARABLE_CANDIDATE_ENDPOINTS: '尚无已接纳、同口径的完整候选上下界。',
  NO_ACCEPTED_COMPLETE_COMPONENT_RESULT: '尚无已接受的完整构件累计结果。',
  NO_COMMON_FOUR_SLOT_ADDITIVE_SCOPE_AND_COMPLETE_CANDIDATE_ENDPOINTS: '四槽加和范围与完整候选上下界尚未同时成立。',
  NO_CURRENT_SCOPED_ECO_INPUT_AND_RESULT: '当前项目的成本输入与结果尚未齐备。',
  PROJECT_CONTEXT_REQUIRED: '请先填写并保存项目参数。',
  CURRENT_SNAPSHOT_NOT_COMMON: '材料结果尚未绑定同一当前快照。',
  COMPLETE_CANDIDATE_RANGE_REQUIRED: '完整同口径候选范围尚未齐备。',
  COMPONENT_RESULT_NOT_ACCEPTED: '整体构件结果尚未接受。',
  ORIGINAL_MATERIAL_RESULT_SNAPSHOTS_REMAIN_DISTINCT: '各材料结果保留不同原始快照，尚未形成同一当前墙体结果。',
  NO_ACCEPTED_COMPLETE_ADDITIVE_COMPONENT_RESULT_SCOPE: '完整四槽加和的构件结果范围尚未接受。',
  NO_COMPLETE_COMPARABLE_CANDIDATE_LH: '完整同口径候选上下界尚未齐备。',
  EXPLICIT_PROJECT_CONTEXT_INCOMPLETE: '项目参数仍有缺项。',
  ORIGINAL_MATERIAL_BINDING_UNAVAILABLE: '原材料身份与证据绑定暂不可用。',
  SHARED_DISPLAY_IDENTITY_UNAVAILABLE: '共享显示身份暂不可用。',
  COMPLETE_CURRENT_COMPONENT_OWNER_RESULT_UNAVAILABLE: '完整当前构件的原 owner 结果尚不可用。',
  COMPLETE_COMPONENT_CANDIDATE_BOUNDS_UNAVAILABLE: '完整构件候选上下界尚不可用。',
  COMMON_CONTEXT_SNAPSHOT_AND_ADDITIVE_SCOPE_NOT_CLOSED: '同一情境、快照与完整加和范围尚未闭合。',
  ACTUAL_WALL_IDENTITY_UNAVAILABLE: '本次状态尚未绑定实际墙体身份。',
  PROJECT_CONTEXT_REQUIRED_BEFORE_NEW_ANALYSIS: '请先保存项目参数，再运行工作流。',
  PROJECT_CONTEXT_REQUIRED_BEFORE_FILE_ANALYSIS: '请先保存项目参数，再上传资料。',
  ONLY_PDF_AND_IFC_SUPPORTED: '请选择 PDF 或 IFC 项目资料。',
  FILE_CONTENT_DOES_NOT_MATCH_FORMAT: '文件内容与 PDF / IFC 格式不匹配，请核对原文件。',
  EXACT_ELIGIBLE_INSTALLED_C0_BINDING_REQUIRED: '尚未提供精确适用安装成本 C0。',
  EXACT_PROJECT_REAL_DISCOUNT_CONTEXT_REQUIRED: '当前项目合格实质折现率 r 尚未定位，待精确上下文。',
  EXACT_ELIGIBLE_INSTALLED_C0_BINDING_NOT_SUPPLIED_TO_PREPARATION: '尚未提供精确适用安装成本 C0。',
  EXACT_PROJECT_REAL_DISCOUNT_CONTEXT_NOT_SUPPLIED_TO_PREPARATION: '当前项目合格实质折现率 r 尚未定位，待精确上下文。',
  OWNING_MAINTENANCE_CONSUMER_WITH_EXACT_PROJECT_RATE_NOT_BOUND: '维护计算入口尚未绑定本项目的精确 C0 与 r。',
  CURRENT_PROJECT_ELIGIBLE_INSTALLED_C0_NOT_BOUND: '适用安装成本 C0 尚未精确绑定。',
  CURRENT_PROJECT_REAL_DISCOUNT_CONTEXT_NOT_BOUND: '当前项目合格实质折现率 r 尚未定位，待精确上下文。',
  SCAFFOLD_ACCESS_EVENT_BINDING_REQUIRED: '脚手架作业事件与使用需求尚未精确绑定；周数不能代替搭拆或租赁计价依据。',
  EXACT_OWNER_ACCESS_NOT_REQUIRED_DECISION: '已取得本阶段不使用脚手架的精确 owner 决定。',
  ECO_CALCULATION_NOT_RUN: '成本入口尚未调用。',
  ECO_PROJECT_CALCULATION_NOT_RUN: '成本入口尚未调用。',
  EXACT_ECO_PROJECT_BINDING_REQUIRED: '本项目成本所需的正式服务、数量与事件绑定尚未齐备。',
  ECO_SERVICE_RELEASE_NOT_ADMITTED: '所需成本服务尚无已准入的正式发行成员。',
  ECO_EXECUTION_NOT_REQUESTED: '成本入口尚未请求执行；刷新不会启动费用计算。',
  EXPLICIT_PROJECT_CONTEXT_REQUIRED: '实际项目参数尚未齐备。',
  ECO_REGISTERED_TOOL_UNAVAILABLE: '注册成本工具当前未返回可用结果。',
  ECO_RESULT_CONTEXT_CHANGED: '项目参数已改变；此前费用观察保留原情境，当前金额不可用。',
  EXACT_SCOPED_COST_DISCOUNT_CONTEXT_NOT_BOUND: '本成本范围尚未绑定适用的实质折现率；维护的 3% 仅用于维护敏感性。',
  ROOT_ECO_SERVICE_DELIVERY_NOT_BOUND: '当前 Root 的成本服务交付尚未绑定。',
};
const describeState = value => stateLabels[value] ?? (typeof value === 'string' ? value : '尚未观察');
const describeReason = value => {
  const reason = typeof value === 'string' ? value : value?.message ?? value?.reason ?? value?.code;
  return reasonLabels[reason] ?? reason ?? '尚未提供具体原因。';
};
const decimal = value => {
  if (typeof value !== 'string') return null;
  try { return fixed2(value); } catch { return null; }
};
const isHex = value => typeof value === 'string' && /^#[0-9a-f]{6}$/i.test(value);

export function mountBusinessPanel({root, apiBase = ''}) {
  if (!root?.ownerDocument) throw new TypeError('A business panel root element is required.');
  const document = root.ownerDocument, window = document.defaultView;
  const base = new URL(apiBase || '/', window.location.href);
  if (base.origin !== window.location.origin || base.search || base.hash || base.username || base.password) {
    throw new TypeError('The business API must use this page’s origin.');
  }
  const endpoint = name => new URL(base.pathname.replace(/\/$/, '') + '/api/' + name, base.origin).href;
  const state = {context: null, status: null, dirty: false, busy: null, destroyed: false};
  const controllers = new Set();
  root.classList.add('business-panel');
  root.setAttribute('aria-label', '项目入口与分析准备');
  root.replaceChildren();

  function node(tag, text = '', parent = root, className = '') {
    const element = document.createElement(tag);
    element.textContent = text;
    if (className) element.className = className;
    parent.append(element);
    return element;
  }
  function button(text, parent, primary = false) {
    const element = node('button', text, parent, primary ? 'business-primary' : '');
    element.type = 'button';
    return element;
  }
  function message(element, text, status = '') {
    if (state.destroyed) return;
    element.textContent = text;
    element.dataset.state = status;
  }
  function chip(parent, text, status) {
    const element = node('span', text, parent, 'business-chip');
    element.dataset.state = status ?? 'unknown';
    return element;
  }
  function trace(parent, title, value) {
    const details = node('details', '', parent);
    node('summary', title, details);
    node('pre', JSON.stringify(value, null, 2), details, 'business-trace');
    return details;
  }
  const internalPath = value => typeof value === 'string' && !/^https?:\/\//i.test(value)
    && (/[\\/]/.test(value) || /^[a-z]:/i.test(value));

  const intake = node('section', '', root, 'business-context-card');
  node('span', 'PROJECT INTAKE / LPH 1–3', intake, 'business-eyebrow');
  const intakeHeading = node('div', '', intake, 'business-section-heading');
  const intakeCopy = node('div', '', intakeHeading);
  node('h2', '先建立项目情境', intakeCopy);
  node('p', '保存实际项目参数，再查看分析准备状态。已有报告保留其原始用途与快照。', intakeCopy);
  const contextBadge = chip(intakeHeading, '尚未读取项目参数', 'unknown');
  const contextForm = node('form', '', intake, 'business-context-form');
  const inputs = {};
  const phaseFields = ['scaffold_installation_weeks', 'scaffold_replacement_weeks', 'scaffold_demolition_weeks'];
  for (const [name, label, type, placeholder] of [
    ['location', '项目位置', 'text', '填写城市或项目位置'],
  ]) {
    const field = node('label', '', contextForm, 'business-field');
    node('span', label + ' · 必填', field);
    const input = node('input', '', field);
    Object.assign(input, {name, type, placeholder, required: true});
    if (type === 'number') {
      input.min = '1'; input.step = '1'; input.inputMode = 'numeric';
    }
    inputs[name] = input;
  }
  const scaffoldFields = node('fieldset', '', contextForm, 'business-scaffold-fields');
  node('legend', '脚手架使用周期', scaffoldFields);
  for (const [index, label] of ['安装阶段脚手架周数', '替换阶段脚手架周数', '外墙拆除阶段脚手架周数'].entries()) {
    const field = node('label', '', scaffoldFields, 'business-field');
    node('span', label + ' · 周', field);
    const input = node('input', '', field);
    Object.assign(input, {name: phaseFields[index], type: 'number', min: '0', step: '1',
      inputMode: 'numeric', placeholder: '非负整数，可填 0', required: true});
    inputs[phaseFields[index]] = input;
  }
  const legacyScaffoldNote = node('p', '', scaffoldFields, 'business-scaffold-note');
  const scaffoldHelp = node('p', '本项目入口：0 表示本阶段不使用脚手架；正数为使用周数。三个阶段分别填写整数周，费用以本次精确事件绑定和正式服务单价为准。', scaffoldFields, 'business-scaffold-note');
  scaffoldHelp.id = 'business-scaffold-help';
  for (const name of phaseFields) inputs[name].setAttribute('aria-describedby', scaffoldHelp.id);
  const regionalFields = node('fieldset', '', contextForm, 'business-regional-fields');
  node('legend', '地区价格来源 · 可选州级估计', regionalFields);
  const regionalLabel = node('label', '', regionalFields, 'business-field');
  node('span', '主动选择州名 · 可选', regionalLabel);
  const regionalState = node('select', '', regionalLabel);
  regionalState.name = 'regional_price_state_name';
  const blankState = node('option', '暂不选择州级估计', regionalState);
  blankState.value = '';
  for (const name of regionalStateNames) {
    const option = node('option', name, regionalState);
    option.value = name;
  }
  regionalState.value = '';
  const regionalConfirmLabel = node('label', '', regionalFields, 'business-field');
  const regionalConfirm = node('input', '', regionalConfirmLabel);
  Object.assign(regionalConfirm, {type: 'checkbox', name: 'coarse_state_estimate_explicitly_selected', checked: false});
  node('span', '我主动选择州级粗略估计，并确认这不代表城市或邮编级匹配。', regionalConfirmLabel);
  const regionalHelp = node('p', '此项可选。不根据项目位置推断州名；选择州名后需明确确认，换州后需重新确认。仅查询来源系数，价格适用资格独立判断。', regionalFields, 'business-scaffold-note');
  regionalHelp.id = 'business-regional-help';
  regionalState.setAttribute('aria-describedby', regionalHelp.id);
  regionalConfirm.setAttribute('aria-describedby', regionalHelp.id);
  const regionalBody = node('div', '', regionalFields, 'business-regional-observation');
  regionalBody.setAttribute('role', 'status');
  regionalBody.setAttribute('aria-live', 'polite');
  const saveActions = node('div', '', contextForm, 'business-form-actions');
  const saveButton = button('保存项目参数', saveActions, true);
  saveButton.type = 'submit';
  node('p', '位置和各阶段周数使用你的输入，不自动填入默认值。本轮 Demo 不输入建造年份，年份价格指数留作后续扩展。', saveActions);
  node('p', '地区系数由正常来源 lookup 返回；未准入不默认取 1。仅查到系数不代表价格调整。本轮不执行年份价格指数或价格期归一化。', intake, 'business-scaffold-note');
  const contextMessage = node('p', '', intake, 'business-message');
  contextMessage.setAttribute('role', 'status');
  contextMessage.setAttribute('aria-live', 'polite');

  const upload = node('section', '', intake, 'business-upload');
  node('h3', '项目资料 · PDF / IFC', upload);
  node('p', '上传项目说明或模型资料。文件接收、解析与可用于分析是分别记录的状态。', upload);
  const uploadForm = node('form', '', upload, 'business-upload-form');
  const fileInput = node('input', '', uploadForm, 'business-file-input');
  Object.assign(fileInput, {type: 'file', name: 'files', multiple: true, accept: '.pdf,.ifc,application/pdf'});
  fileInput.setAttribute('aria-label', '选择 PDF 或 IFC 项目资料');
  const uploadButton = button('上传资料', uploadForm);
  uploadButton.type = 'submit';
  const fileList = node('ul', '', upload, 'business-files');
  const uploadMessage = node('p', '', upload, 'business-message');
  uploadMessage.setAttribute('role', 'status');
  uploadMessage.setAttribute('aria-live', 'polite');
  const ifcComparison = node('details', '', upload, 'business-ifc-comparison');
  node('summary', 'IFC 基准与材料方案对比', ifcComparison);
  const comparisonBody = node('div', '', ifcComparison);

  const workflow = node('section', '', root, 'business-workflow');
  const workflowHeading = node('div', '', workflow, 'business-section-heading');
  const workflowCopy = node('div', '', workflowHeading);
  node('h2', '模型入口与原已保存工作流', workflowCopy);
  node('p', '以下职责及费用状态是原已保存工作流观察；当前统一 DAG 状态在模型页显示。', workflowCopy);
  const workflowNote = node('p', '先保存上方项目情境，再进入模型选择实际构件。', workflowCopy);
  const observationNote = node('small', '尚未取得原已保存工作流观察。', workflowCopy);
  const refreshButton = button('刷新状态', workflowHeading);
  const runActions = node('div', '', workflow, 'business-run-actions');
  const runButton = button('进入模型 · 运行七个 Agent', runActions, true);
  node('p', '进入模型后精确选择构件 UID，再运行七个 Agent。此按钮只打开模型页；LLM 与形式搜索保持未运行。', runActions);
  const runMessage = node('p', '', workflow, 'business-message');
  runMessage.setAttribute('role', 'status');
  runMessage.setAttribute('aria-live', 'polite');
  const dispatchNote = node('p', '原已保存工作流的职责、调用和返回状态分别显示。当前统一 DAG 状态请进入模型页查看。', workflow, 'business-dispatch-note');
  const roleGrid = node('div', '', workflow, 'business-role-grid');
  roleGrid.setAttribute('aria-label', '原已保存工作流的七角色接入状态');
  const ecoPreparation = node('details', '', workflow, 'business-design-references');
  ecoPreparation.open = true;
  const ecoSummary = node('summary', 'ECO 功能试验准备 · 金额不可用', ecoPreparation);
  const ecoBody = node('div', '', ecoPreparation);

  const wholeWall = node('section', '', root, 'business-workflow business-whole-wall');
  const fiveViewsHost = node('div', '', wholeWall, 'business-five-view-host');
  fiveViewsHost.setAttribute('aria-label', '完整外墙与四材料槽位的共享热力图');
  const previousWall = node('details', '', wholeWall, 'business-wall-history');
  node('summary', '既有构件状态与早期外表面预览记录', previousWall);
  const hostPreview = node('aside', '', previousWall, 'business-design-references');
  const wallBody = node('div', '', previousWall);
  const componentRanges = node('section', '', wholeWall, 'business-component-ranges');
  const designReferences = node('aside', '', previousWall, 'business-design-references');

  const split = node('div', '', root, 'business-split');
  const foundation = node('section', '', split, 'business-capabilities');
  node('h3', '基本能力', foundation);
  node('p', '运行环境、项目入口与已接入的确定性代码。', foundation);
  const foundationList = node('ul', '', foundation, 'business-capability-list');
  const foundationHistory = node('details', '', foundation, 'business-foundation-history');
  foundationHistory.hidden = true;
  node('summary', '历史 ECO 准备观察 · 原记录', foundationHistory);
  const foundationHistoryList = node('ul', '', foundationHistory, 'business-capability-list');
  node('p', '架构：模块化单体中的七个职责组，复用普通 Python 函数；依赖调度连接薄 HTTP 接口、原报告和展示适配器。', foundation);
  const extensions = node('section', '', split, 'business-capabilities');
  node('h3', '扩展准备', extensions);
  node('p', '配置与实际调用分别显示。LLM 与 NSGA-II 保持未运行；工具调用不启动两者。', extensions);
  const extensionList = node('ul', '', extensions, 'business-capability-list');

  const history = node('details', '', root, 'business-history');
  node('summary', '已有结果 · 原报告与来源', history);
  node('p', '这里展示已存在的材料报告，并保留原始用途与快照。当前成本由独立入口返回，项目参数不会把原材料报告改绑为新结果。', history);
  const resultGrid = node('div', '', history, 'business-results');
  const historyMessage = node('p', '尚未读取已有结果状态。', history);
  const gaps = node('section', '', history, 'business-gaps');
  node('h3', '范围与缺口', gaps);
  const gapList = node('ul', '', gaps);
  const audit = node('details', '', history, 'business-audit');
  node('summary', '展开接口返回与追溯字段', audit);
  const auditBody = node('pre', '', audit, 'business-trace');
  node('footer', '德国早期建筑设计 · HOAI LPH 1–3。结论保持在证据支持的范围、身份与快照内。');

  const completeContext = () => state.context?.complete === true && !state.dirty;
  const modelEntryReady = () => completeContext() && state.context?.original_store_persisted === true
    && state.context?.fixture_only !== true;
  function updateControls() {
    const busy = state.busy !== null;
    saveButton.disabled = busy;
    regionalState.disabled = busy;
    regionalConfirm.disabled = busy || !isRegionalState(regionalState.value);
    uploadButton.disabled = busy || !completeContext() || !fileInput.files?.length;
    fileInput.disabled = busy || !completeContext();
    runButton.disabled = busy || !modelEntryReady();
    refreshButton.disabled = busy;
    root.setAttribute('aria-busy', String(busy));
    const complete = completeContext();
    contextBadge.textContent = state.dirty ? '修改待保存' : modelEntryReady() ? '项目参数已保存' : complete ? '项目草稿待保存' : '项目参数待补充';
    contextBadge.dataset.state = modelEntryReady() ? 'ready' : 'pending';
    workflowNote.textContent = modelEntryReady()
      ? '项目情境已保存。进入模型精确选择构件 UID，再查看和运行当前统一 DAG。'
      : state.dirty ? '参数已修改。保存后再进入模型。' : '请先保存项目情境，再进入模型选择实际构件。';
    root.dispatchEvent(new window.CustomEvent('mas:project-context-state', {
      bubbles: true, detail: {complete, dirty: state.dirty, contextId: state.context?.context_id ?? null},
    }));
  }

  function renderFiles(files) {
    fileList.replaceChildren();
    for (const file of Array.isArray(files) ? files : []) {
      const item = node('li', '', fileList);
      node('span', file.filename ?? '未命名资料', item);
      node('small', (file.kind ?? '资料') + ' · ' + describeState(file.status), item);
      if (file.analysis) trace(item, '解析状态与来源', {file_id: file.file_id, analysis: file.analysis, sha256: file.sha256, bytes: file.bytes});
    }
  }

  function renderRegionalRevision(value, {draft = false} = {}) {
    regionalBody.replaceChildren();
    if (draft) {
      chip(regionalBody, '修改待保存', 'pending');
      node('p', '项目参数或地区选择已修改；保存后读取当前选择的地区来源。', regionalBody, 'business-regional-factor-value');
      node('small', '本视图未应用地区系数，也未更新原服务价格。', regionalBody);
      return;
    }
    const revision = value?.revision, selection = savedRegionalSelection(value);
    const factor = revision?.regional_price_factor;
    const originalSelection = revision?.regional_price_request?.selection;
    if (!selection) {
      chip(regionalBody, '尚未选择州级估计', 'not_requested');
      node('p', originalSelection == null ? '未选择地区系数。' : '保存的州名或明确确认记录不可用，请重新选择并确认。', regionalBody, 'business-regional-factor-value');
      node('small', '没有地区系数时不默认取 1；不根据项目位置、城市或邮编补选。', regionalBody);
      if (factor || originalSelection != null) trace(regionalBody, '原地区记录与未选用原因', {selection: originalSelection, regional_price_factor: factor});
      return;
    }
    node('p', '已保存州级估计选择：' + selection.state_name, regionalBody);
    const identity = revision?.identity, request = revision?.regional_price_request;
    const identityMatches = identity && regionalIdentityKeys.every(key => typeof identity[key] === 'string'
      && identity[key] && request?.[key] === identity[key] && factor?.bound_context?.[key] === identity[key]);
    const selectionMatches = factor?.source_region_name === selection.state_name
      && factor?.granularity_selection?.state_name === selection.state_name
      && factor?.granularity_selection?.coarse_state_estimate_explicitly_selected === true;
    const revisionMatches = typeof revision?.project_context_revision_id === 'string'
      && value.context_revision_id === revision.project_context_revision_id;
    const typedLookup = factor?.schema_version === 'mas-local-regional-price-factor-lookup/0.1-source'
      && factor.lookup_scope === 'explicit_human_selected_state_estimate';
    const lookupAvailable = typedLookup && factor.status === 'available' && factor.fixture_only === false
      && identityMatches && selectionMatches && revisionMatches
      && factor.factor_applied === false && factor.application_eligibility?.factor_applied === false
      && typeof factor.factor_decimal_string === 'string' && /^\d+(?:\.\d+)?$/.test(factor.factor_decimal_string);
    chip(regionalBody, lookupAvailable ? '州级系数已查询 · 未应用' : '地区系数不可用', lookupAvailable ? 'available' : 'unavailable');
    node('p', lookupAvailable ? '原州级系数：' + factor.factor_decimal_string + '（仅查询，尚未应用）'
      : '地区系数不可用；没有可展示的当前合格 lookup 值。', regionalBody, 'business-regional-factor-value');
    if (!lookupAvailable) {
      const explanations = {
        library_not_admitted: '地区库尚未取得本项目精确准入。',
        location_unavailable: '所选州名未返回可用来源记录。',
        location_ambiguous: '所选州名对应多个来源记录，暂不可用。',
        context_binding_mismatch: '地区记录与当前项目情境绑定不一致。',
        unapproved_granularity_fallback: '州级粗略估计尚未明确确认。',
        database_identity_or_hash_mismatch: '地区来源身份或原始字节核验未通过。',
      };
      const reason = factor?.fixture_only === true ? '返回的是机制测试数据，不能作为当前项目地区系数。'
        : factor?.status === 'available' ? '返回记录的情境、选择或未应用状态与当前保存记录不一致。'
        : explanations[factor?.reason_code] ?? '本轮未返回可用的正常地区 lookup。';
      node('small', reason, regionalBody);
    }
    if (lookupAvailable) {
      const source = [factor.provider, factor.edition_year == null ? null : String(factor.edition_year) + ' 版',
        factor.series_as_of_month == null ? null : '来源系列 ' + factor.series_as_of_month]
        .filter(part => typeof part === 'string' && part.length).join(' · ');
      node('p', 'lookup 来源：' + (source || '尚未提供来源说明'), regionalBody);
      node('small', '来源原文：' + (factor.source_literal ?? '未提供') + '；原文定位：'
        + (factor.source_row_locator ?? '未提供') + '；印刷页：' + (factor.source_printed_page ?? '未提供'), regionalBody);
      node('small', '城市或邮编级映射未建立；这里保留你主动选择的州级估计。', regionalBody);
    }
    const notApplied = factor?.factor_applied === false && factor?.application_eligibility?.factor_applied === false;
    node('p', notApplied ? '地区系数未应用。原服务价格保持原计价口径；价格适用资格独立判断。'
      : '价格应用状态尚未核实；本视图不进行价格调整。', regionalBody);
    node('small', factor?.application_eligibility?.status === 'not_evaluated'
      ? '价格适用资格：尚未评估。lookup 不代表可用于价格调整。'
      : '价格适用资格以原 owner 返回字段为准。', regionalBody);
    trace(regionalBody, '地区 lookup 来源与资格追溯', {context_revision_id: value.context_revision_id,
      identity: revision?.identity, selection, regional_price_factor: factor});
  }

  function applyContext(value, {fill = false} = {}) {
    if (!value || typeof value !== 'object') throw new TypeError('项目参数接口未返回有效对象。');
    state.context = value;
    legacyScaffoldNote.textContent = value.legacy_scaffold_weeks == null ? ''
      : '此前统一周期为 ' + value.legacy_scaffold_weeks + ' 周；请分别填写三个阶段，不自动复制旧值。';
    legacyScaffoldNote.hidden = value.legacy_scaffold_weeks == null;
    designReferences.replaceChildren();
    for (const file of value.heatmap_design_references ?? []) {
      node('p', '热力图设计参考 · ' + file.filename, designReferences);
      node('small', '用于参考图例与着色设计。独立于项目资料和评价输入。', designReferences);
    }
    if (fill && !state.dirty) {
      const context = value.context ?? {};
      for (const [name, input] of Object.entries(inputs)) input.value = context[name] ?? '';
      const selection = savedRegionalSelection(value);
      regionalState.value = selection?.state_name ?? '';
      regionalConfirm.checked = selection !== null;
    }
    renderRegionalRevision(value, {draft: state.dirty});
    renderFiles(value.files);
    updateControls();
  }

  function renderCapabilities(items, parent) {
    parent.replaceChildren();
    if (!Array.isArray(items) || !items.length) {
      node('li', '尚未取得接入状态。', parent);
      return;
    }
    for (const item of items) {
      const row = node('li', '', parent), text = node('span', '', row);
      node('span', item.name ?? '未命名项', text);
      if (item.detail) node('small', ' ' + item.detail, text);
      chip(row, describeState(item.status), item.status);
    }
  }

  function renderFoundation(value, calculation) {
    const items = Array.isArray(value.foundation) ? value.foundation : [];
    const known = calculation && ['mas-eco-project-cost-execution/0.1-source', 'mas-eco-dispatch-state/1.0'].includes(calculation.schema_version);
    foundationHistoryList.replaceChildren();
    if (!known) {
      foundationHistory.hidden = true;
      renderCapabilities(items, foundationList);
      return;
    }
    const historicalIds = new Set(['ECO_source_preparation', 'ECO_native_quantity_preparation',
      'ECO_service_interface_preparation', 'ECO_maintenance_preparation']);
    const historical = items.filter(item => historicalIds.has(item.capability_id));
    foundationHistory.hidden = historical.length === 0;
    if (historical.length) renderCapabilities(historical, foundationHistoryList);
    const current = calculation.context_matches_current !== false && calculation.fixture_only !== true
      && calculation.status !== 'fixture_evaluated_not_a_project_result';
    const invoked = calculation.registered_tool_invoked ?? calculation.registered_execution?.registered_tool_invoked;
    const owner = current && calculation.consumer_attempts?.project_cost_owner?.current_owner_binding_verified === true;
    const project = current && calculation.current_project_binding_verified === true;
    const reason = describeReason(calculation.reason ?? calculation.blocking_reasons?.[0]
      ?? '本轮尚未返回适用输入与绑定。');
    const resolved = current ? Object.entries(calculation.service_resolution ?? {}) : [];
    const admitted = resolved.filter(([, member]) => member.status === 'admitted_original_profile_resolved');
    const scopes = current ? calculation.scope_results ?? {} : {};
    const scoped = [['scaffolding', '脚手架'], ['whole_wall_demolition', '整墙拆除处置'],
      ['initial_installation', '安装 C0'], ['replacement', '替换'], ['maintenance', '维护敏感性']]
      .filter(([key]) => scopes[key]?.calculated === true).map(([, name]) => name);
    const total = current && calculation.ECO_calculated === true && decimal(calculation.ECO_value_lexeme ?? calculation.ECO_value) !== null;
    const rows = [
      {name: 'ECO 注册计算工具', status: invoked === true ? 'invoked' : 'registered_not_run',
        detail: invoked === true ? '已调用正常成本入口；各分项保留实际返回状态。' : '尚未观察到成本工具调用；刷新只读取最近状态。'},
      {name: 'ECO 当前 owner 与项目绑定', status: owner && project ? 'current_binding_verified' : owner || project ? 'partial' : 'unavailable',
        detail: (owner ? '当前 owner 已核验；' : '当前 owner 核验尚未成立；')
          + (project ? '本次项目绑定已核验。各服务与费用仍分别判定。' : '本次项目绑定尚未成立。' + reason)},
      {name: 'ECO 正式服务成员读取', status: admitted.length ? admitted.length === resolved.length ? 'available' : 'partial' : 'unavailable',
        detail: admitted.length ? '已读取本轮准入成员：' + admitted.map(([key]) => key).join('、') + '。未读取成员保留各自缺口。'
          : '本轮尚未返回已读取的准入服务成员。' + reason},
      {name: 'ECO 本轮费用', status: total ? 'calculated' : scoped.length ? 'partial' : 'unavailable',
        detail: total ? calculation.ECO_value_basis === 'undiscounted_selected_wall_service_cashflows'
          ? '已返回完整同口径未折现事件费用总计；维护敏感性与现值分别报告。'
          : '已返回本轮费用总计；原值、来源与计价口径见成本分项。'
          : scoped.length ? '已计算分项：' + scoped.join('、') + '；其他范围与总计保留实际缺口，不扩大分项结论。'
          : '本轮金额不可用。' + reason},
    ];
    renderCapabilities([...items.filter(item => !String(item.capability_id ?? '').startsWith('ECO_')), ...rows], foundationList);
  }

  function renderInstalledSourceYears(scopes, parent) {
    const direct = scopes.initial_installation?.lines;
    const maintenanceLines = scopes.maintenance?.consumer_result?.C0?.binding?.cost_lines;
    const lines = Array.isArray(direct) && direct.length ? direct : Array.isArray(maintenanceLines) ? maintenanceLines : [];
    const section = node('section', '', parent, 'business-eco-line');
    node('h4', '安装 C0 · 原服务价格年份', section);
    node('small', '原服务价格日期保留为来源字段。本轮 Demo 仅处理地区适用性，不执行年份指数更新或价格期归一化。', section);
    if (!lines.length) node('p', '源价格年不可用：本轮未返回适用安装 C0 的原服务分项。', section);
    for (const line of lines) {
      const rawYear = line.source_price_date_or_year;
      const known = line.source_price_year_status === 'known'
        && ((typeof rawYear === 'string' && rawYear.length > 0) || Number.isSafeInteger(rawYear));
      const sourceName = line.source_position ?? line.position_id ?? line.service_line_id ?? line.line_id;
      const name = sourceName && !internalPath(sourceName) ? sourceName : '安装服务分项';
      node('p', name + ' · 源价格年：' + (known ? rawYear : '未知'), section);
      if (!known) node('small', line.source_price_year_reason ? describeReason(line.source_price_year_reason)
        : '原分项未返回可用的源价格年份。', section);
      node('small', line.source_price_index_update_applied === false ? '未进行价格指数更新。'
        : line.source_price_index_update_applied === true ? '价格指数更新状态：已应用，依据见原字段。'
        : '价格指数更新状态尚未提供。', section);
      trace(section, '原价格上下文与年份字段', {source_position: name,
        source_price_context: line.source_price_context, source_price_date_or_year: rawYear,
        source_price_year_status: line.source_price_year_status, source_price_year_reason: line.source_price_year_reason,
        price_date_or_year: line.price_date_or_year, price_date_or_year_role: line.price_date_or_year_role,
        source_price_index_update_applied: line.source_price_index_update_applied,
        scenario_year_source_price_claim: line.scenario_year_source_price_claim});
    }
  }

  function renderRoles(value) {
    const summary = value.dispatch_summary ?? value.last_run?.dispatch_summary;
    const calculation = value.eco_calculation ?? value.last_run?.outputs?.ECO_calculation;
    const scopes = calculation?.scope_results ?? {};
    const currentCostObservation = calculation
      && ['mas-eco-project-cost-execution/0.1-source', 'mas-eco-dispatch-state/1.0'].includes(calculation.schema_version)
      && calculation.fixture_only !== true && calculation.fixture_entry_invoked !== true
      && !['fixture_evaluated_not_a_project_result', 'stale', 'not_requested'].includes(calculation.status)
      && calculation.context_matches_current !== false
      && (calculation.registered_tool_invoked ?? calculation.registered_execution?.registered_tool_invoked) === true;
    const currentCostBinding = currentCostObservation
      && calculation.schema_version === 'mas-eco-project-cost-execution/0.1-source'
      && ['partial', 'owner_qualified_scoped_cost_evaluated'].includes(calculation.status)
      && calculation.current_project_binding_verified === true
      && calculation.consumer_attempts?.project_cost_owner?.current_owner_binding_verified === true;
    const currentInputScopes = [['initial_installation', '安装 C0'], ['scaffolding', '脚手架'],
      ['whole_wall_demolition', '整墙拆除处置']];
    const verifiedInputScopes = currentCostBinding
      ? currentInputScopes.filter(([key]) => scopes[key]?.calculated === true) : [];
    const count = key => Number.isSafeInteger(summary?.[key]) && summary[key] >= 0 ? String(summary[key]) : '尚未观察';
    dispatchNote.textContent = summary
      ? '原已保存工作流 · 职责组 ' + count('logical_role_count') + ' · 注册 tool ' + count('registered_tool_count')
        + ' · 最近工作流任务 ' + count('task_count') + ' · 实际 tool 调用 ' + count('registered_tool_invocations')
        + ' · 普通 Python 能力调用 ' + count('python_capability_invocations') + '。这些是原观察；当前统一 DAG 状态在模型页。'
      : '原已保存工作流尚未取得调用计数；当前统一 DAG 状态请进入模型页查看。';
    roleGrid.replaceChildren();
    if (!Array.isArray(value.roles) || !value.roles.length) node('p', '尚未取得角色注册与任务状态。', roleGrid);
    const registry = Array.isArray(value.tool_registry) ? value.tool_registry : value.tool_registry?.tools ?? [];
    for (const role of Array.isArray(value.roles) ? value.roles : []) {
      const card = node('article', '', roleGrid, 'business-role');
      card.dataset.role = role.role_id ?? '';
      node('h3', role.label ?? roleLabels[role.role_id] ?? role.role_id ?? '未命名职责', card);
      const currentInputs = role.role_id === 'economic_assessment' && verifiedInputScopes.length > 0;
      const roleState = currentInputs ? verifiedInputScopes.length === currentInputScopes.length
        && scopes.replacement?.calculated === true && scopes.maintenance?.calculated === true
          ? 'current_binding_verified' : 'partial'
        : role.role_id === 'economic_assessment' && currentCostObservation ? calculation.status : role.status;
      chip(card, describeState(roleState), roleState);
      if (role.role_id === 'project_bim_context') node('p', '场地位置已输入；正式气候数据尚未接入。', card);
      const tasks = Array.isArray(role.tools) ? role.tools : [];
      for (const task of tasks) {
        const name = typeof task === 'string' ? task : task.capability ?? task.tool ?? task.tool_name ?? task.name;
        const row = node('p', toolLabels[name] ?? name ?? '工具', card);
        if (typeof task === 'object') {
          row.dataset.task = name ?? '';
          row.dataset.callState = task.registered_tool_invoked === true ? 'invoked' : 'not_observed';
          const route = task.dispatch_route === 'registered_business_tool'
            ? '注册 tool ' + (toolLabels[task.tool_name] ?? task.tool_name ?? '') + ' · '
              + (task.registered_tool_invoked === true ? '已调用' : '未观察到调用')
            : task.dispatch_route === 'exact_role_checked_ordinary_python_capability' ? '普通 Python 能力' : '调用路径尚未提供';
          if (currentInputs && name === 'ECO_inputs') {
            row.dataset.inputBinding = 'current_binding_verified';
            node('small', route + ' · 原准备返回见折叠追溯', row);
            node('small', (verifiedInputScopes.length === currentInputScopes.length
              ? '本次已核验成本输入：' : '本次成本输入部分核验：')
              + verifiedInputScopes.map(([, label]) => label).join('、') + '。', row);
            node('small', '当前计算入口 execute_eco_project 已调用；上述范围的当前项目与 owner 绑定已核验。', row);
            for (const [key, label] of [...currentInputScopes, ['replacement', '替换费用'], ['maintenance', '维护敏感性']]) {
              const scope = scopes[key];
              const calculated = scope?.calculated === true;
              node('small', label + '：' + (calculated ? '已计算' : describeState(scope?.status ?? 'unavailable'))
                + (!calculated && scope?.reason ? ' · ' + describeReason(scope.reason) : ''), row);
            }
            if (calculation.ECO_calculated !== true) node('small', '总价不可用；已核验分项不代表全部成本服务齐备。', row);
            trace(card, '原成本输入准备返回（仅追溯）', {task,
              output: value.last_run?.outputs?.ECO_inputs ?? value.eco_preparation});
            continue;
          }
          if (role.role_id === 'economic_assessment' && currentCostObservation && name === 'ECO_inputs') {
            row.dataset.currentInputStatus = calculation.status ?? 'unavailable';
            node('small', route + ' · 原准备返回见折叠追溯', row);
            node('small', '本轮成本工具 execute_eco_project 已调用 · 返回 ' + describeState(calculation.status), row);
            const reasons = [...new Set([calculation.reason,
              ...(Array.isArray(calculation.blocking_reasons) ? calculation.blocking_reasons : [])].filter(Boolean))];
            for (const reason of reasons) node('small', describeReason(reason), row);
            if (!reasons.length) node('small', '本轮尚未返回可核验的成本输入；各分项保持实际状态。', row);
            node('small', calculation.consumer_attempts?.project_cost_owner?.current_owner_binding_verified === true
              ? '当前 owner 绑定已核验。' : '当前 owner 绑定尚未核验。', row);
            node('small', calculation.current_project_binding_verified === true
              ? '当前项目绑定已核验；服务与费用范围分别判定。' : '当前项目绑定尚未核验。', row);
            trace(card, '原成本输入准备返回（仅追溯）', {task,
              output: value.last_run?.outputs?.ECO_inputs ?? value.eco_preparation});
            continue;
          }
          node('small', route + ' · 返回 ' + describeState(task.status), row);
          if (task.reason) node('small', describeReason(task.reason), row);
        } else node('small', '注册信息 · 本次调用尚未观察', row);
      }
      const registered = registry.filter(tool => tool.role_id === role.role_id);
      if (registered.length) {
        const details = node('details', '', card);
        node('summary', '已注册 ' + registered.length + ' 个 tool', details);
        for (const tool of registered) node('p', toolLabels[tool.tool_name] ?? tool.tool_name ?? '未命名工具', details);
      }
      if (!tasks.length) node('p', '本次尚无任务调用观察。', card);
    }
  }

  function renderEcoPersistence(persistence, parent) {
    const panel = node('section', '', parent, 'business-eco-persistence');
    panel.setAttribute('aria-label', '原 Store 保存与恢复状态');
    const descriptions = {
      not_saved: ['尚未保存', '当前会话结果，尚未保存至原 Store。'],
      saved: ['已保存', '原 Store 已保存费用观察。'],
      restored: ['已恢复', '已从原 Store 恢复费用观察。'],
      unavailable: ['不可用', '原 Store 保存／恢复状态当前不可用。'],
      stale: ['原情境记录', '原 Store 记录与当前项目情境不一致，不能作为当前保存／恢复证据。'],
    };
    const status = Object.hasOwn(descriptions, persistence?.status ?? '') ? persistence.status : 'unknown';
    panel.dataset.persistenceState = status;
    const heading = node('div', '', panel, 'business-eco-persistence-heading');
    node('h4', '原 Store 保存／恢复', heading);
    chip(heading, descriptions[status]?.[0] ?? '未确认', status);
    node('p', descriptions[status]?.[1] ?? '当前会话结果，持久化状态未确认。', panel);
    if (persistence?.reason && ['not_saved', 'unavailable', 'stale'].includes(status)) {
      const reason = describeReason(persistence.reason);
      node('small', internalPath(reason) ? '具体原因见保存／恢复追溯。' : reason, panel);
    }
    if (typeof persistence?.observed_at === 'string' && !internalPath(persistence.observed_at))
      node('small', '保存状态观察：' + persistence.observed_at, panel);
    if (persistence?.read_only === true) node('small', '只读原 Store 观察。', panel);
    node('small', '网页与项目输入缓存不代表原 Store 已保存；保存／恢复不改变费用分项及适用范围。', panel);
    node('small', '关闭 Codex 后冷启动：尚未经实测。', panel);
    if (persistence && typeof persistence === 'object') trace(panel, '原 Store 保存／恢复证据', persistence);
  }

  function renderEcoCosts(calculation, projectPreparation) {
    const panel = node('section', '', ecoBody, 'business-eco-costs');
    panel.setAttribute('aria-label', 'ECO 分项成本与适用范围');
    panel.dataset.state = calculation.status ?? 'unavailable';
    const knownContract = ['mas-eco-project-cost-execution/0.1-source', 'mas-eco-dispatch-state/1.0'].includes(calculation.schema_version);
    const projectOutput = calculation.schema_version === 'mas-eco-project-cost-execution/0.1-source'
      && calculation.fixture_only !== true && calculation.status !== 'fixture_evaluated_not_a_project_result';
    const total = projectOutput && calculation.ECO_calculated === true
      ? decimal(calculation.ECO_value_lexeme ?? calculation.ECO_value) : null;
    const undiscountedTotal = calculation.ECO_value_basis === 'undiscounted_selected_wall_service_cashflows';
    const totalTitle = undiscountedTotal ? 'ECO 未折现事件费用总计' : 'ECO 费用结果';
    node('h3', total === null ? 'ECO 分项成本 · 总价不可用' : totalTitle, panel);
    const invoked = calculation.registered_tool_invoked ?? calculation.registered_execution?.registered_tool_invoked;
    const tool = calculation.tool_name ?? calculation.registered_execution?.tool ?? 'execute_eco_project';
    node('p', invoked === true
      ? '最近成本 tool：' + tool + ' · 已调用 · 返回 ' + describeState(calculation.status)
      : calculation.execution_requested === true ? '成本执行已请求；本次尚未观察到注册 tool 调用。'
      : '本次尚未观察到成本入口调用。刷新仅显示最近返回状态。', panel, 'business-eco-execution');
    if (typeof calculation.observed_at === 'string') node('small', '最近费用观察：' + calculation.observed_at, panel);
    if (calculation.context_matches_current === false) node('p', describeReason('ECO_RESULT_CONTEXT_CHANGED'), panel);
    renderEcoPersistence(calculation.persistence, panel);
    node('strong', total === null ? '总价不可用' : (undiscountedTotal ? '未折现事件费用总计：' : '') + total + ' ' + (calculation.unit ?? 'EUR'), panel, 'business-eco-total');
    node('p', total === null
      ? '分项按各自输入与绑定返回；可用的局部金额单独显示，未具备依据的金额保留不可用。'
      : undiscountedTotal ? '总计沿用成本入口返回的完整同口径未折现事件费用。维护敏感性独立报告；现值另列。'
      : '费用沿用成本入口返回的原值、适用范围与来源；各分项及其计价依据见下方。', panel);
    if (Object.hasOwn(calculation, 'ECO_NPV_value')) {
      const npvTotal = projectOutput && calculation.ECO_calculated === true ? decimal(calculation.ECO_NPV_value) : null;
      node('p', '费用现值合计：' + (npvTotal === null ? '不可用' : npvTotal + ' ' + (calculation.unit ?? 'EUR')), panel);
    }
    if (calculation.status === 'fixture_evaluated_not_a_project_result' || calculation.fixture_only === true)
      node('p', '本次为机制测试输出，不能显示为实际项目费用。', panel);
    else if (!knownContract) node('p', '成本返回版本未通过核对，金额保持不可用。', panel);
    const reasons = calculation.blocking_reasons ?? (calculation.reason ? [calculation.reason] : []);
    if (Array.isArray(reasons) && reasons.length) {
      const list = node('ul', '', panel, 'business-eco-reasons');
      for (const reason of reasons) node('li', describeReason(reason), list);
    }
    const project = valueProjectContext(projectPreparation);
    const scopes = calculation.scope_results ?? {};
    const grid = node('div', '', panel, 'business-eco-grid');
    function currencyRow(parent, label, formatted, unit = 'EUR') {
      const row = node('p', label + '：' + (formatted === null ? '不可用' : formatted + ' ' + (unit ?? 'EUR')), parent, 'business-eco-amount');
      row.dataset.available = String(formatted !== null);
    }
    function amount(value, parent, {label = '费用', maintenance = false} = {}) {
      const available = (value?.calculated === true || value?.status === 'calculated') && projectOutput;
      if (value && (Object.hasOwn(value, 'amount_real_lexeme') || Object.hasOwn(value, 'npv_value_lexeme'))) {
        const eventAmount = available ? decimal(value.amount_real_lexeme) : null;
        const npv = available ? decimal(value.npv_value_lexeme) : null;
        if (!maintenance) currencyRow(parent, '未折现事件费用', eventAmount, value.unit);
        currencyRow(parent, maintenance ? '维护现值' : '现值', npv, value.unit);
        if (eventAmount !== null && npv === null) node('small', value.npv_reason ? describeReason(value.npv_reason)
          : '本范围现值尚不可用；维护折现率仅用于维护敏感性。', parent);
        return npv ?? eventAmount;
      }
      const formatted = available ? decimal(value?.value_lexeme) : null;
      currencyRow(parent, label, formatted, value?.unit);
      return formatted;
    }
    function sourceNames(refs) {
      return (Array.isArray(refs) ? refs : []).map((ref, index) => {
        const name = typeof ref === 'string' ? ref : ref && typeof ref === 'object'
          ? ref.label ?? ref.name ?? ref.source_position ?? ref.position_id ?? ref.record_id ?? ref.member_record_id : null;
        return typeof name === 'string' && name && !internalPath(name) ? name : '原来源引用 ' + (index + 1);
      });
    }
    function lines(value, parent, {scaffolding = false} = {}) {
      for (const line of Array.isArray(value?.lines) ? value.lines : []) {
        const item = node('div', '', parent, 'business-eco-line');
        const scaffoldOperations = {erection: '脚手架自身搭设', scaffold_dismantling: '脚手架自身拆架', rental: '脚手架周租'};
        node('h4', scaffolding && scaffoldOperations[line.operation] ? scaffoldOperations[line.operation]
          : line.service_line_id && !internalPath(line.service_line_id) ? line.service_line_id : '服务分项', item);
        const quantity = projectOutput ? decimal(line.quantity?.value_lexeme) : null;
        const price = projectOutput ? decimal(line.price?.value_lexeme) : null;
        node('p', '工程量：' + (quantity === null ? '不可用' : quantity + ' ' + (line.quantity?.unit ?? '单位未提供')), item);
        node('p', '原服务单价：' + (price === null ? '不可用' : price + ' ' + (line.price?.unit ?? '单位未提供'))
          + (line.price?.amount_field ? ' · ' + line.price.amount_field : ''), item);
        const calculated = line.calculated !== false && (value?.calculated === true || value?.status === 'calculated') && projectOutput;
        const eventBasis = Object.hasOwn(line, 'amount_real_lexeme') || Object.hasOwn(line, 'present_value_lexeme') || Object.hasOwn(line, 'npv_value_lexeme');
        const lineValue = calculated ? decimal(Object.hasOwn(line, 'amount_real_lexeme') ? line.amount_real_lexeme : line.value_lexeme) : null;
        node('p', (eventBasis ? '未折现事件费用：' : '分项金额：') + (lineValue === null ? '不可用' : lineValue + ' ' + (line.unit ?? 'EUR')), item);
        if (eventBasis) {
          const npv = calculated ? decimal(Object.hasOwn(line, 'npv_value_lexeme') ? line.npv_value_lexeme : line.present_value_lexeme) : null;
          node('p', '分项现值：' + (npv === null ? '不可用' : npv + ' ' + (line.unit ?? 'EUR')), item);
        }
        if (line.event_year !== undefined && line.event_year !== null) node('small', '事件年：' + line.event_year, item);
        if (line.charge_basis) node('small', '计价依据：' + (typeof line.charge_basis === 'string' ? line.charge_basis : '见原计价字段'), item);
        const sources = sourceNames(line.source_refs);
        node('small', '来源：' + (sources.length ? sources.join('；') : '尚未返回可用来源引用'), item);
        if (line.reason) node('small', describeReason(line.reason), item);
      }
    }
    for (const [scopeId, title] of [['scaffolding', '脚手架 · 分阶段'], ['whole_wall_demolition', '整墙拆除与处置'], ['maintenance', '维护 · 独立敏感性']]) {
      const scope = scopes[scopeId] ?? {status: 'unavailable', reason: '本次尚未返回此成本范围。'};
      const card = node('article', '', grid, 'business-eco-scope');
      card.dataset.scope = scopeId;
      node('h3', title, card);chip(card, describeState(scope.status), scope.status);
      amount(scope, card, {maintenance: scopeId === 'maintenance'});
      if (scope.reason) node('p', describeReason(scope.reason), card);
      if (scopeId === 'scaffolding') {
        for (const [phaseId, title, field] of [['installation', '安装', 'scaffold_installation_weeks'],
          ['replacement', '替换', 'scaffold_replacement_weeks'], ['demolition', '拆除', 'scaffold_demolition_weeks']]) {
          const phase = scope.phases?.[phaseId] ?? {};
          const weeks = Number.isSafeInteger(phase.weeks) && phase.weeks >= 0 ? phase.weeks : project[field];
          const box = node('section', '', card, 'business-eco-phase');
          box.dataset.phase = phaseId;
          node('h4', title + ' ' + (Number.isSafeInteger(weeks) && weeks >= 0 ? weeks : '待填写') + ' 周 · '
            + (phaseId === 'demolition' ? '外墙拆除阶段的脚手架' : title + '阶段的脚手架'), box);
          const zeroAmounts = [phase.amount_real_lexeme, phase.value_lexeme].filter(value => value != null);
          const notRequired = projectOutput && phase.calculated === true && phase.status === 'not_required'
            && phase.reason === 'EXACT_OWNER_ACCESS_NOT_REQUIRED_DECISION' && phase.access_required !== true
            && zeroAmounts.length > 0 && zeroAmounts.every(value => typeof value === 'string' && /^[+-]?0+(?:\.0+)?$/.test(value))
            && (!Array.isArray(phase.lines) || phase.lines.length === 0);
          if (notRequired) {
            node('p', '不使用脚手架 · ' + decimal(zeroAmounts[0]) + ' ' + (phase.unit ?? 'EUR'), box, 'business-eco-amount');
          } else if (phase.status === 'not_required') {
            currencyRow(box, '费用', null, phase.unit);
            node('small', '本阶段不使用脚手架的精确决定与原零金额尚未同时核验。', box);
          } else amount(phase, box);
          if (phase.reason ?? scope.reason) node('p', describeReason(phase.reason ?? scope.reason), box);
          if (!notRequired) lines(phase, box, {scaffolding: true});
          trace(box, '阶段原值、单位与事件来源', phase);
        }
        node('small', '本项目入口：0 表示本阶段不使用脚手架；正数为使用周数。不使用的零费用须有精确事件决定与原零金额，缺少绑定时保持不可用。整墙拆除处置独立计价。', card);
      } else {
        lines(scope, card);
        if (scopeId === 'whole_wall_demolition') node('small', '复合服务与独立保温各自覆盖一次；已包含的处置不再次计价。', card);
        else {
          node('small', '沿用适用安装 C0 × 0.1% / 年，第 1–50 年，并使用精确项目 r；维护与主费用分别报告。拆除处置不作为安装 C0。', card);
          const annual = projectOutput && scope.calculated === true ? decimal(scope.annual_amount_lexeme) : null;
          const npv = projectOutput && scope.calculated === true ? decimal(scope.npv_value_lexeme) : null;
          node('p', '维护年费用：' + (annual === null ? '不可用' : annual + ' EUR/年')
            + ' · 50 年现值：' + (npv === null ? '不可用' : npv + ' EUR'), card);
          if (projectOutput && scope.real_discount_rate_lexeme != null) node('p', '原实质折现率 r：' + scope.real_discount_rate_lexeme, card);
          renderInstalledSourceYears(projectOutput ? scopes : {}, card);
        }
      }
      const sources = sourceNames(scope.source_refs);
      node('p', '来源：' + (sources.length ? sources.join('；') : '本范围尚未返回可用来源引用'), card, 'business-eco-source');
      trace(card, '原成本结果、精度与来源', scope);
    }
    trace(panel, 'ECO 原返回与执行范围', calculation);
    return total;
  }

  function valueProjectContext(projectPreparation) {
    return state.context?.context ?? projectPreparation?.functional_trial_preparation?.project_context ?? {};
  }

  function renderWall(component) {
    wallBody.replaceChildren();
    const range = component?.range;
    const low = range?.low_lexeme ?? range?.low, mid = range?.midpoint_lexeme ?? range?.mid, high = range?.high_lexeme ?? range?.high;
    const value = decimal(component?.value_lexeme ?? component?.value);
    const displaySummary = component?.display_summary;
    const displayValue = decimal(displaySummary?.value_lexeme);
    const partial = displaySummary?.status === 'partial' && displaySummary.original_four_material_values_summed === true
      && displaySummary.complete_current_wall_result === false && displayValue !== null;
    const ticks = [low, mid, high].map(decimal);
    const available = component?.state === 'available' && value !== null && ticks.every(tick => tick !== null);
    const tile = node('article', '', wallBody, 'business-wall-tile');
    tile.dataset.state = available ? 'available' : partial ? 'partial' : 'unavailable';
    node('span', available ? '完整构件结果' : partial ? '四项原值展示合计' : '整体数值待齐备', tile, 'business-wall-state');
    node('strong', available ? value : partial ? displayValue : '未计算', tile);
    node('small', component?.unit ?? 'kgCO2eq', tile);
    if (partial) node('p', '保留四项原结果各自的上下文与引用；这是展示合计，完整同口径候选上下界仍待齐备。', tile);
    if (available) {
      const palette = Array.isArray(component.palette) && component.palette.length === 3 && component.palette.every(isHex)
        ? component.palette : ['#8fbd51', '#f2e529', '#c95750'];
      const scale = node('div', '', wallBody, 'business-wall-scale');
      const bar = node('div', '', scale, 'business-wall-gradient');
      bar.style.background = `linear-gradient(90deg,${palette[0]},${palette[1]} 50%,${palette[2]})`;
      bar.setAttribute('aria-label', '完整候选范围：绿色低值、黄色中点、红色高值');
      const labels = node('div', '', scale, 'business-wall-ticks');
      for (const tick of ticks) node('span', tick + ' ' + component.unit, labels);
    } else {
      const suppliedReasons = partial ? displaySummary.reasons : component?.reasons;
      const reasons = Array.isArray(suppliedReasons) && suppliedReasons.length ? suppliedReasons : [
        component?.state === 'available' ? '整体结果返回缺少原值或完整范围，暂无法绘制。' : '尚未取得完整构件结果与同口径候选范围。',
      ];
      const list = node('ul', '', wallBody, 'business-wall-reasons');
      for (const reason of reasons) node('li', describeReason(reason), list);
    }
    if (component) trace(wallBody, '整体构件范围与来源', component);
  }

  function existingRows(status) {
    if (Array.isArray(status.existing_results)) return status.existing_results;
    const results = status.last_run?.results ?? status.last_run?.run?.results;
    if (!Array.isArray(results)) return [];
    const display = results.find(row => row.tool === 'verify_shared_display' && row.status === 'ok');
    return display?.output?.rows ?? [];
  }

  function renderComparison(value) {
    comparisonBody.replaceChildren();
    if (!value || value.status === 'pending') {
      node('p', '需同模型基准与材料方案 IFC。上传后的对比保留各自原文件来源。', comparisonBody);
      return;
    }
    const labels = {
      compared: '已完成同模型材料对比', identity_mismatch: '模型身份不匹配，暂不能比较材料方案。',
      geometry_mismatch_or_unavailable: '几何不同或不可读取，暂不能确认同模型材料变化。',
      material_evidence_incomplete: '材料声明不齐，暂不能完成材料方案比较。',
      unavailable: 'IFC 对比状态暂不可用。',
    };
    node('p', labels[value.status] ?? describeState(value.status), comparisonBody);
    if (value.status === 'compared' && value.same_model_identity_and_geometry_observed === true) {
      const changed = Array.isArray(value.material_change_global_ids) ? value.material_change_global_ids : [];
      node('p', changed.length ? '观察到 ' + changed.length + ' 个构件的材料声明变化：' : '未观察到构件材料声明变化。', comparisonBody);
      if (changed.length) {
        const identifiers = node('ul', '', comparisonBody);
        for (const globalId of changed) node('li', String(globalId), identifiers);
      }
    }
    node('small', '对比限于 IFC 声明的身份、几何与材料；环境结果与数量绑定仍需各自证据。', comparisonBody);
    trace(comparisonBody, '基准与方案原来源', {
      baseline_source: value.baseline_source, alternative_source: value.alternative_source,
      status: value.status, reasons: value.reasons ?? (value.reason ? [value.reason] : []),
    });
  }

  function applyStatus(value) {
    if (!value || typeof value !== 'object') throw new TypeError('业务接口未返回有效对象。');
    state.status = value;
    if (value.context?.schema_version === 'mas-project-context-demo/1.0') applyContext(value.context, {fill: !state.dirty});
    renderRoles(value);
    ecoBody.replaceChildren();
    const eco = value.eco_preparation, preparation = eco?.source_preparation;
    const projectPreparation = eco?.project_input_preparation;
    const functional = projectPreparation?.functional_trial_preparation;
    const maintenance = projectPreparation?.maintenance_preparation;
    const consumerAdapter = maintenance?.consumer_adapter;
    const explicitParameters = consumerAdapter?.consumer_binding?.exact_project_rate_argument_available === true
      && consumerAdapter.consumer_binding.installed_C0_argument_available === true;
    const serviceInterface = projectPreparation?.service_interface_preparation;
    const quantitiesPrepared = functional?.status === 'FUNCTIONAL_TEST_QUANTITIES_PREPARED_NOT_ADMITTED';
    if (projectPreparation) {
      ecoSummary.textContent = quantitiesPrepared ? 'R6 实际量已准备 · 金额不可用' : 'ECO 输入准备 · 金额不可用';
      node('p', '此处保留实际量、计价边界与接口准备观察。当前费用是否可用，以成本入口返回的分项状态、服务发行与项目绑定为准。', ecoBody);
      if (quantitiesPrepared) {
        const quantities = node('ul', '', ecoBody);
        for (const service of functional.services ?? []) {
          const amount = decimal(service.native_quantity?.value_lexeme) ?? '待原始数量';
          const unit = service.native_quantity?.unit === 'm3' ? 'm³' : service.native_quantity?.unit === 'm2' ? 'm²' : (service.native_quantity?.unit ?? '单位待绑定');
          const slots = (service.covered_slots ?? []).join(' / ');
          node('li', (service.source_position ?? '服务身份待绑定') + ' · ' + slots + '：' + amount + ' ' + unit
            + (service.applicability === 'experimental_cost_proxy' ? ' · 复合拆除与自有处置的试验价格代理' : ' · 保温拆除与其自有处置'), quantities);
        }
        const scaffold = functional.scaffold ?? {};
        node('p', '单面脚手架计量：立面长度 ' + (decimal(scaffold.facade_length_m?.value_lexeme) ?? '待绑定')
          + ' m × 预计塔架高度 ' + (decimal(scaffold.estimated_tower_height_m?.value_lexeme) ?? '待绑定')
          + ' m = ' + (decimal(scaffold.scaffold_area_m2?.value_lexeme) ?? '待绑定')
          + ' m²。实际量已准备，待本次数量用途与冻结绑定。', ecoBody);
        const project = functional.project_context ?? value.context?.context ?? {};
        node('p', '本项目脚手架周期：安装 ' + (project.scaffold_installation_weeks ?? '待填写')
          + ' 周 · 替换 ' + (project.scaffold_replacement_weeks ?? '待填写')
          + ' 周 · 拆除 ' + (project.scaffold_demolition_weeks ?? '待填写')
          + ' 周。本项目入口的 0 表示本阶段不使用脚手架，费用以精确事件决定为准；整墙拆除处置独立计价。', ecoBody);
        node('p', '覆盖去重：CORE / EXTF / INTF 由复合服务覆盖，INSL 单独覆盖；各自拆除与处置只计一次。', ecoBody);
        const exclusions = node('ul', '', ecoBody);
        const exclusionLabels = {WDVS_removal: 'WDVS 整包拆除', separate_exterior_render_removal: '外抹灰另列拆除',
          separate_interior_plaster_removal: '内抹灰另列拆除', additional_disposal_for_already_covered_waste: '已覆盖废物的再次处置'};
        for (const excluded of functional.excluded_services ?? []) {
          if (excluded.status === 'excluded_overlap') node('li', '排除重复计价：' + (exclusionLabels[excluded.service_kind] ?? excluded.service_kind)
            + (excluded.source_position ? '（' + excluded.source_position + '）' : ''), exclusions);
        }
        trace(ecoBody, 'R6 实际量、原始精度与覆盖边界', functional);
      } else {
        node('p', '实际量准备暂不可用：' + describeReason(functional?.reason ?? '本次未返回数量准备。'), ecoBody);
      }
      node('p', '本次待绑定的场景和参数：', ecoBody);
      const bindingGaps = node('ul', '', ecoBody);
      if (quantitiesPrepared) node('li', '脚手架采用计划功能试验场景（planned_experimental）：待绑定本单墙 / work-zone、所选 W09、兼容系统，以及既有合格 schedule 的事件年和连续区间。服务包含期、额外租期及运输范围待正式成员绑定。', bindingGaps);
      if (maintenance?.formula?.status === 'located_existing_method') {
        node('p', '维护沿用既有公式：适用安装 C0 × 0.1% / 年，第 1–50 年，单独报告维护敏感性。', ecoBody);
        const installedBasis = explicitParameters ? consumerAdapter.C0 : maintenance.C0;
        const discountContext = explicitParameters ? consumerAdapter.discount_context : maintenance.discount_context;
        node('li', 'C0：' + (installedBasis?.status === 'prepared_unverified_binding'
          ? '安装基准声明已填，待精确 owner 核对。' : describeReason(installedBasis?.reason))
          + ' 相关未发行价格待正式发行；拆除和处置不计作适用安装 C0。', bindingGaps);
        node('li', 'r：' + (discountContext?.status === 'prepared_unverified_binding'
          ? '既有实质折现率声明已填，待精确 owner 核对。' : describeReason(discountContext?.reason))
          + ' 沿用既有上下文，不新增费率或用历史值回退。', bindingGaps);
        node('li', explicitParameters
          ? '显式 C0/r 参数接口已接入，等待确切项目 C0/r 与 owner 绑定；维护金额未计算。'
          : '本次显式 C0/r 参数接口状态未返回；确切项目参数与维护金额仍不可用。', bindingGaps);
        if (maintenance.normal_consumer_source_candidate?.status === 'source_candidate_not_activated') {
          node('li', '正常维护入口已实现并完成针对性机制检查；等待合格项目参数与原 owner 绑定后执行。', bindingGaps);
        }
      } else {
        node('p', '维护输入准备暂不可用：' + describeReason(maintenance?.reason), ecoBody);
      }
      const mechanisms = serviceInterface?.implemented_mechanisms;
      if (mechanisms?.complete_payload === true && serviceInterface.current_bound === false) {
        node('p', '独立 ECO 服务接口：完整载荷接收、原子保存、原字节回读、重放与角色隔离已通过机制测试；当前 owner 尚未绑定。正向测试使用 synthetic fixture，不构成真实服务准入。', ecoBody);
        node('p', '实际费用入口逐项检查正式服务成员、当前 owner 桥接、本地准入与精确项目绑定；缺口由本轮返回状态说明。', ecoBody);
      } else {
        node('p', '服务接口准备暂不可用：' + describeReason(serviceInterface?.reason), ecoBody);
      }
      if (projectPreparation.validation) node('p', '项目输入格式：'
        + (projectPreparation.validation.valid ? '已填内容格式有效' : '已填内容需要修正')
        + '。格式检查、实际量准备和接口机制测试均不产生费用或科学准入。', ecoBody);
      trace(ecoBody, '本次维护与服务接口准备状态', {maintenance, serviceInterface});
    } else {
      ecoSummary.textContent = 'ECO 输入准备暂不可达 · 金额不可用';
      node('p', '本次未取得已注册的项目输入准备输出。其他独立读取可继续。', ecoBody);
    }
    if (preparation) {
      trace(ecoBody, '历史 R2 来源准备与原情境（仅追溯）', {
        source_preparation: preparation, historical_dependencies: eco.remaining_dependencies,
      });
    }
    if (value.current_wall_eco_observation?.status === 'observed_candidate_not_admitted') {
      trace(ecoBody, '原 Revit 原生观察（R6 数量准备的输入）', value.current_wall_eco_observation);
    }
    const calculation = value.eco_calculation ?? value.last_run?.outputs?.ECO_calculation;
    if (calculation && typeof calculation === 'object') {
      const preparationNodes = [...ecoBody.children];
      ecoBody.replaceChildren();
      const total = renderEcoCosts(calculation, projectPreparation);
      ecoSummary.textContent = total === null ? 'ECO 分项成本 · 总价不可用'
        : (calculation.ECO_value_basis === 'undiscounted_selected_wall_service_cashflows' ? 'ECO 未折现事件费用总计 · ' : 'ECO 费用结果 · ')
          + total + ' ' + (calculation.unit ?? 'EUR');
      const retainedPreparation = node('details', '', ecoBody, 'business-eco-preparation');
      node('summary', '已复用的实际量、方法与接口准备', retainedPreparation);
      for (const item of preparationNodes) retainedPreparation.append(item);
    }
    renderFoundation(value, calculation);
    renderCapabilities(value.extensions, extensionList);
    renderComparison(value.ifc_comparison);
    const lastRun = value.last_run;
    observationNote.textContent = lastRun
      ? '原已保存工作流观察：' + (lastRun.observed_at ?? '时间未提供') + ' · ' + (Array.isArray(lastRun.capabilities) ? lastRun.capabilities.length + ' 项任务状态' : describeState(lastRun.status))
      : '尚未取得原已保存工作流观察；当前统一 DAG 状态在模型页。';
    renderWall({...value.component_heatmap, display_summary: value.component_display_summary});
    componentRanges.replaceChildren();
    node('h3', '六大构件 · 统一数值与范围', componentRanges);
    node('p', '按各构件自己的材料槽计算：当前值 V、各槽包最小值之和 L、最大值之和 H。未读取的构件不填零。', componentRanges);
    node('small', '单位 kgCO₂eq · 50 年。完整边界齐备后，按同一绿色—黄色—红色色带定位。', componentRanges);
    const table = node('table', '', componentRanges);
    const head = node('tr', '', node('thead', '', table));
    for (const title of ['构件', '当前 V', '下限 L', '上限 H', '范围状态']) node('th', title, head);
    const tbody = node('tbody', '', table);
    for (const component of value.component_ranges?.components ?? []) {
      const tr = node('tr', '', tbody);
      for (const text of [component.label, component.V === null ? '—' : fixed2(component.V),
        component.L === null ? '—' : fixed2(component.L), component.H === null ? '—' : fixed2(component.H),
        component.candidate_bounds_complete ? '齐全' : component.current_values_complete ? '候选结果待齐备' : component.slots?.length ? '已冻结 '+component.slots.length+' 槽 · 待结果' : '尚未读取材料槽']) node('td', text, tr);
    }
    hostPreview.replaceChildren();
    if (value.component_host_preview?.status === 'observed') {
      node('p', 'Revit / Dynamo 实测：灰态外表面预览已运行，另存后的图也已运行通过。完整构件数值仍待齐备。', hostPreview);
      trace(hostPreview, '展开实际 Host 观察与保存验证', value.component_host_preview);
    } else {
      node('small', '当前未取得可核对的整体预览 Host 观察。', hostPreview);
    }
    resultGrid.replaceChildren();
    const rows = existingRows(value);
    historyMessage.hidden = rows.length > 0;
    historyMessage.textContent = '本次状态未提供可展示的原报告，原只读结果区仍按其固定来源单独核验。';
    for (const row of rows) {
      const card = node('article', '', resultGrid, 'business-result');
      node('h3', materialLabels[row.role] ?? row.role ?? '原报告', card);
      const formatted = decimal(row.value_lexeme);
      node('strong', formatted ?? '不可用', card);
      node('small', row.unit ?? '单位未提供', card);
      node('p', '原已接受材料结果 · 保留原快照', card);
      trace(card, '原值、引用与使用范围', {
        value_lexeme: row.value_lexeme, reference: row.reference, module_scope: row.module_scope,
        basis: row.basis, context: row.context, snapshot: row.snapshot, scope: row.scope,
        original_result: row.original_result, original_read_report: row.original_read_report, source: row.source,
      });
    }
    gapList.replaceChildren();
    const reasons = value.component_heatmap?.reasons ?? [];
    for (const reason of reasons) node('li', describeReason(reason), gapList);
    if (!reasons.length) node('li', '各项适用范围、缺失项与证据来源以原报告和本次返回状态为准。', gapList);
    auditBody.textContent = JSON.stringify(value, null, 2);
    updateControls();
  }

  function statusUnavailable(reason) {
    state.status = null;
    observationNote.textContent = '原已保存工作流观察暂不可达；当前统一 DAG 状态在模型页。';
    dispatchNote.textContent = '原工作流调用观察暂不可达，先前计数已清除；当前统一 DAG 状态在模型页。';
    roleGrid.replaceChildren();
    ecoSummary.textContent = 'ECO 输入准备暂不可达 · 金额不可用';
    ecoBody.replaceChildren();
    node('p', '业务状态暂不可达，先前观察已清除。', roleGrid);
    renderCapabilities([], foundationList);
    foundationHistory.hidden = true;
    foundationHistoryList.replaceChildren();
    renderCapabilities([], extensionList);
    renderComparison({status: 'unavailable'});
    renderWall({state: 'unavailable', reasons: [reason]});
    resultGrid.replaceChildren();
    historyMessage.hidden = false;
    historyMessage.textContent = '本区未取得当前可读报告状态。原结果区仍按各自固定来源单独核验。';
    auditBody.textContent = JSON.stringify({status: 'unavailable', reason}, null, 2);
  }

  async function request(name, {method = 'GET', body} = {}) {
    const controller = new window.AbortController();
    controllers.add(controller);
    const headers = {Accept: 'application/json'};
    // FormData supplies its own multipart boundary. Setting Content-Type here
    // would break the browser's standard file upload encoding.
    if (body !== undefined && !(body instanceof window.FormData)) headers['Content-Type'] = 'application/json';
    try {
      const response = await window.fetch(endpoint(name), {
        method, body: body === undefined || body instanceof window.FormData ? body : JSON.stringify(body),
        headers, mode: 'same-origin', credentials: 'same-origin', cache: 'no-store', redirect: 'error', signal: controller.signal,
      });
      const contentType = response.headers.get('content-type') ?? '';
      if (!contentType.includes('application/json')) throw new Error('本地接口未返回 JSON 状态。');
      const value = await response.json();
      if (!response.ok) {
        const detail = value.message ?? value.reason ?? value.detail;
        const text = Array.isArray(detail)
          ? detail.map(item => (item.loc?.at(-1) ?? '输入') + '：' + (item.msg ?? '字段无效')).join('；')
          : describeReason(detail);
        throw new Error(text || '本地接口暂不可用。');
      }
      if (state.destroyed) throw new window.DOMException('Panel closed', 'AbortError');
      return value;
    } finally { controllers.delete(controller); }
  }

  async function refresh() {
    if (state.busy || state.destroyed) return;
    state.busy = 'refresh'; updateControls();
    message(runMessage, '正在读取已保存项目与原工作流观察…', 'loading');
    try {
      const results = await Promise.allSettled([request('project-context-demo'), request('business-status')]);
      if (results[0].status === 'fulfilled') applyContext(results[0].value, {fill: true});
      else state.context = null;
      if (results[1].status === 'fulfilled') applyStatus(results[1].value);
      else statusUnavailable(results[1].reason.message);
      const failures = results.filter(row => row.status === 'rejected');
      message(runMessage, failures.length ? failures.map(row => row.reason.message).join(' ') : '原已保存状态已更新。刷新不运行当前统一 DAG。', failures.length ? 'error' : '');
    } catch (error) {
      statusUnavailable(error.message);
      message(runMessage, error.message, 'error');
    } finally { state.busy = null; if (!state.destroyed) updateControls(); }
  }

  regionalState.addEventListener('change', () => {
    regionalConfirm.checked = false;
    state.dirty = true;
    renderRegionalRevision(state.context, {draft: true});
    message(contextMessage, '地区选择已修改；选择州名后请明确确认，或清空州名保存。');
    updateControls();
  });
  regionalConfirm.addEventListener('change', () => {
    state.dirty = true;
    renderRegionalRevision(state.context, {draft: true});
    message(contextMessage, '地区选择已修改，请保存后继续。');
    updateControls();
  });
  contextForm.addEventListener('input', () => {
    renderRegionalRevision(state.context, {draft: true});
    state.dirty = true;
    message(contextMessage, '项目参数已修改，请保存后继续。');
    updateControls();
  });
  contextForm.addEventListener('submit', async event => {
    event.preventDefault();
    if (state.busy || !contextForm.reportValidity()) return;
    const context = {location: inputs.location.value.trim()};
    for (const name of phaseFields) context[name] = Number(inputs[name].value);
    if (!context.location || phaseFields.some(name => inputs[name].value === '' || !Number.isSafeInteger(context[name]) || context[name] < 0)) {
      message(contextMessage, '请填写项目位置与三个非负整数周数。', 'error'); return;
    }
    if (regionalState.value !== '' && (!isRegionalState(regionalState.value) || regionalConfirm.checked !== true)) {
      message(contextMessage, '请选择有效州名，并明确确认州级粗略估计；也可清空州名后保存。', 'error'); return;
    }
    context.regional_price_selection = regionalState.value === '' ? null : {
      state_name: regionalState.value, coarse_state_estimate_explicitly_selected: true,
    };
    state.busy = 'save'; updateControls(); message(contextMessage, '正在保存项目参数…', 'loading');
    try {
      const value = await request('project-context-demo', {method: 'POST', body: context});
      state.dirty = false; applyContext(value, {fill: true});
      message(contextMessage, value.complete ? '项目参数已保存。可继续上传资料，或进入模型选择构件后运行七个 Agent。' : '项目参数仍有缺项，请按接口返回状态补充。', value.complete ? '' : 'error');
      applyStatus(await request('business-status'));
    } catch (error) { message(contextMessage, error.message, 'error'); }
    finally { state.busy = null; if (!state.destroyed) updateControls(); }
  });
  fileInput.addEventListener('change', updateControls);
  uploadForm.addEventListener('submit', async event => {
    event.preventDefault();
    if (state.busy || !completeContext() || !fileInput.files?.length) return;
    const files = [...fileInput.files];
    if (files.some(file => !/\.(pdf|ifc)$/i.test(file.name))) {
      message(uploadMessage, '请选择 PDF 或 IFC 文件。', 'error'); return;
    }
    const form = new window.FormData();
    for (const file of files) form.append('files', file, file.name);
    state.busy = 'upload'; updateControls(); message(uploadMessage, '正在上传项目资料…', 'loading');
    try {
      const value = await request('project-files', {method: 'POST', body: form});
      renderFiles(value.files);
      renderComparison(value.comparison);
      message(uploadMessage, value.status === 'partial' ? '资料已部分接收，请查看各文件的具体状态。' : '资料已接收。解析与分析适用性见各文件状态。');
      fileInput.value = '';
      applyContext(await request('project-context-demo'));
      applyStatus(await request('business-status'));
    } catch (error) { message(uploadMessage, error.message, 'error'); }
    finally { state.busy = null; if (!state.destroyed) updateControls(); }
  });
  runButton.addEventListener('click', () => {
    if (state.busy || state.destroyed || !modelEntryReady()) return;
    // This entry only navigates. Exact UID selection and autonomous dispatch
    // belong to the model page; no wall or snapshot is chosen here.
    message(runMessage, '正在进入模型。请精确选择构件 UID，再运行七个 Agent。');
    window.location.assign(new URL('/model', window.location.href).href);
  });
  refreshButton.addEventListener('click', () => void refresh());
  renderWall(null); renderComparison(null); renderRegionalRevision(null); updateControls();
  const ready = refresh();
  return {ready, refresh, destroy() {
    state.destroyed = true;
    for (const controller of controllers) controller.abort();
    controllers.clear();
    root.replaceChildren();
  }};
}
