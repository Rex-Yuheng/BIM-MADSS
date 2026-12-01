import {fixedTwoDisplay} from './assessment-view.mjs';
import {scenarioCanonical, scenarioHash} from './project-scenario.mjs';
import {validThicknessInput} from './external-wall-example.mjs';

export async function exactReportResult(value, command) {
  if (value?.schema_version !== 'mas-agent-report-result/1.0'
      || scenarioCanonical(value.command) !== scenarioCanonical(command)
      || value.project_facts_changed !== false
      || (command.schema_version === 'mas-agent-decision-task/1.0'
        ? value.scientific_execution_evidence !== 'original_assessment_and_candidate_domain_receipts'
        : value.ENV_calculation_called !== false)) return false;
  const {result_ref: ref, continuation: _continuation, ...body} = value;
  return ref?.input_sha256 === await scenarioHash(body)
    && scenarioCanonical(ref.scope) === scenarioCanonical(command.source_input_ref.scope);
}

export function mountReportAnalysis(document, {fetchReport = fetch, storage = globalThis.sessionStorage, loadDetail} = {}) {
  const root = document.getElementById('report-execute-scenarios');
  if (!root) return {setContext() {}};
  const node = (tag, text) => { const value = document.createElement(tag); if (text !== undefined) value.textContent = text; return value; };
  const choices = node('fieldset'), legend = node('legend', 'Choose supported scenarios'), controls = node('div');
  const start = node('button', 'Run selected scenarios'), read = node('button', 'Read original analysis');
  const message = node('p'), output = node('div');
  start.type = read.type = 'button'; controls.className = 'report-scenario-actions';
  choices.append(legend); controls.append(start, read); root.append(choices, controls, message, output);
  const taskOptions = node('fieldset'), taskLabel = node('label'), task = node('input'); task.type = 'checkbox';
  taskOptions.append(node('legend', 'Combined component task'));
  taskLabel.append(task, node('span', 'Assess this component and organize its decision evidence')); taskOptions.append(taskLabel);
  const searchLabel = node('label'), searchNew = node('input'); searchNew.type = 'checkbox';
  searchLabel.append(searchNew, node('span', 'Include a new bounded search')); taskOptions.append(searchLabel);
  const low = node('input'), high = node('input');
  for (const [input, text] of [[low, 'Minimum total thickness (mm)'], [high, 'Maximum total thickness (mm)']]) {
    input.type = 'number'; input.min = '0'; input.step = '0.01'; input.inputMode = 'decimal';
    input.setAttribute('aria-describedby', 'assessment-search-bounds-status');
    const label = node('label'); label.append(node('span', text), input); taskOptions.append(label);
  }
  taskOptions.append(node('p', 'Search stops at 100 generations, 5,000 distinct combinations or 20,000 proposals, whichever comes first. Pause, continue and stop remain in Optimization.'));
  const taskHost=document.getElementById('assessment-decision-task')??root;
  const taskStart=node('button','Run component task'),taskRead=node('button','Read original task'),taskMessage=node('p'),taskOutput=node('div');
  taskMessage.id = 'assessment-search-bounds-status'; taskMessage.setAttribute('aria-live', 'polite');
  taskStart.type=taskRead.type='button';taskHost.append(taskOptions,taskStart,taskRead,taskMessage,taskOutput);
  taskLabel.hidden=true;
  const componentLabel=node('label'),component=node('select');componentLabel.append(node('span','Component'),component);root.prepend(componentLabel);
  const searchLabelSaved=node('label'),savedSearch=node('select'),readSearches=node('button','Read saved searches');
  readSearches.type='button';searchLabelSaved.append(node('span','Alternatives to include'),savedSearch);componentLabel.after(searchLabelSaved,readSearches);
  let scenarioRun=null,searchToken=0,searches=[];
  function resetSearch(){++searchToken;scenarioRun=null;searches=[];savedSearch.replaceChildren(node('option','Current component only'));savedSearch.firstElementChild.value='';}
  resetSearch();
  let scenarioDetail=null,scenarioToken=0,rosterKey='',scenarioSnapshot='';
  component.addEventListener('change',async()=>{
    const token=++scenarioToken;scenarioDetail=null;resetSearch();update();
    const row=context.view?.component_instances?.find(x=>x.instance_id===component.value);
    if(!row)return;
    try{const value=loadDetail?await loadDetail(context.view,row):{component:row};if(token===scenarioToken){scenarioDetail=value.component;update();}}
    catch(error){if(token===scenarioToken)message.textContent=error.message;}
  });
  readSearches.addEventListener('click',async()=>{
    const token=++searchToken;
    try{
      const response=await fetchReport('/api/optimization-runs',{cache:'no-store'}),value=await response.json();
      if(token!==searchToken)return;
      if(!response.ok||value.read_starts_calculation!==false)throw Error('Saved searches could not be read.');
      searches=(value.runs??[]).filter(run=>run.fixture_only===false&&run.component_instance_id===component.value&&scenarioCanonical(run.original_command?.accepted_model_ref)===scenarioSnapshot);
      savedSearch.replaceChildren(node('option','Current component only'));savedSearch.firstElementChild.value='';scenarioRun=null;
      for(const run of searches){const option=node('option',run.display_name??`Saved search · generation ${run.generations_completed}`);option.value=run.run_id;savedSearch.append(option);}update();
    }catch(error){if(token===searchToken)message.textContent=error.message;}
  });
  savedSearch.addEventListener('change',async()=>{
    const token=++searchToken;scenarioRun=null;update();if(!savedSearch.value)return;
    const selected=searches.find(run=>run.run_id===savedSearch.value);if(!selected)return;
    try{
      const response=await fetchReport('/api/optimization-runs/'+encodeURIComponent(selected.run_id)+'/report',{cache:'no-store'}),value=await response.json();
      if(token!==searchToken)return;
      const run=value;
      if(!response.ok||value.read_starts_calculation!==false||run?.run_id!==selected.run_id||run.component_instance_id!==component.value||scenarioCanonical(run.original_command?.accepted_model_ref)!==scenarioSnapshot)throw Error('Saved search does not match this component and snapshot.');
      scenarioRun=run;update();
    }catch(error){if(token===searchToken)message.textContent=error.message;}
  });
  let context = {}, binding = '', checks = [], pending = null, busy = false, last = null, retained = false;
  const key = 'mas.report-analysis.original.v1';
  try { pending = JSON.parse(storage.getItem(key) ?? 'null'); } catch { message.textContent = 'The original Report request could not be restored.'; }
  function persist() { if (pending) storage.setItem(key, JSON.stringify(pending)); }
  function update() {
    const validLow = validThicknessInput(low.value), validHigh = validThicknessInput(high.value);
    const reversed = validLow && validHigh && Number(high.value) < Number(low.value);
    const boundsError = !validLow || !validHigh ? 'Enter nonnegative thickness bounds with up to two decimal places.'
      : reversed ? 'Maximum thickness must be at least the minimum.' : '';
    const searchReady = !searchNew.checked || Boolean(context.view?.accepted_model_ref && !boundsError);
    start.disabled=busy||Boolean(pending)||context.fixture||!scenarioDetail?.preparation_ref||Boolean(savedSearch.value&&!scenarioRun)||!checks.some(row=>row.input.checked);
    taskStart.disabled=busy||Boolean(pending)||context.fixture||!context.detail?.preparation_ref||!searchReady;
    read.disabled=taskRead.disabled=busy||!pending&&!last;
    choices.disabled=taskOptions.disabled=busy||Boolean(pending)||context.fixture;
    component.disabled=choices.disabled;
    savedSearch.disabled=choices.disabled;readSearches.disabled=choices.disabled||!scenarioDetail;
    searchNew.disabled=choices.disabled;low.disabled=high.disabled=choices.disabled||!searchNew.checked;
    low.setAttribute('aria-invalid', String(searchNew.checked && !validLow));
    high.setAttribute('aria-invalid', String(searchNew.checked && (!validHigh || reversed)));
    taskMessage.textContent = (searchNew.checked && boundsError) || message.textContent
      || (context.detail?.preparation_ref ? 'Selected component: '+(context.detail.display_name??context.detail.instance_id) : 'Select an assessed component above.');
  }
  for (const input of [task, searchNew]) input.addEventListener('change', update);
  for (const input of [low, high]) input.addEventListener('input', update);
  async function post(path, body) {
    const response = await fetchReport(path, {method: 'POST', headers: {'Content-Type': 'application/json'},
      body: JSON.stringify(body), cache: 'no-store', credentials: 'same-origin', redirect: 'error'});
    const value = await response.json();
    return {response, value};
  }
  async function original(action) {
    const held = pending.continuation;
    return post('/api/assessment/report/operation', {expected_owner_pid: held.expected_owner_pid,
      expected_owner_session_id: held.expected_owner_session_id, operation: 'unified_assessment_report', command: pending.body, action});
  }
  function render(value) {
    output.replaceChildren();taskOutput.replaceChildren();
    if (value.workflow) {
      output.append(node('p', `Task: ${value.phase} · ${value.status.replaceAll('_', ' ')} · ${value.reason}`));
      if (value.workflow.search_ref) output.append(node('p', `Original search: ${value.workflow.search_ref.run_id}. Open Optimization for its generation record and controls.`));
    }
    for (const target of value.targets) {
      const section = node('section'); section.append(node('h3', target.selection_reason.replaceAll('_', ' ')));
      if (target.reason) section.append(node('p', target.reason));
      for (const scenario of target.scenarios ?? []) {
        const comparison = scenario.comparison, response = scenario.response;
        section.append(node('p', `${scenario.profile_ref.profile_id}: ${response.status.replaceAll('_', ' ')}`));
        if (comparison.status === 'available') {
          section.append(node('p', `LCC change: ${fixedTwoDisplay(comparison.change.display_value)} EUR`));
          if (comparison.reduction_percent.status === 'available') section.append(node('p', `LCC reduction: ${comparison.reduction_percent.display_value}%`));
        } else section.append(node('p', response.reason ?? comparison.reason));
      }
      output.append(section);
    }
    output.append(node('p', 'Conclusions apply only to these saved objects and selected scenarios. No overall ranking is assigned.'));
    const evidence = node('details'); evidence.append(node('summary', 'Original analysis and result references'), node('pre', JSON.stringify(value, null, 2))); output.append(evidence);if(value.command?.schema_version==='mas-agent-decision-task/1.0'){taskOutput.append(...Array.from(output.children));}
  }
  async function observe(value) {
    const body = pending?.body ?? last;
    if (!body) return;
    const continuation = value.continuation;
    if (pending && continuation?.operation === 'unified_assessment_report'
        && continuation.request_id === body.request_id && continuation.original_command_sha256 === await scenarioHash(body)) {
      pending.continuation = continuation; persist();
    }
    const complete = await exactReportResult(value, body);
    const refused = value.schema_version === 'mas-agent-report-not-started/1.0' && value.status === 'not_started'
      && value.original_command_sha256 === await scenarioHash(body);
    retained = value.schema_version === 'mas-agent-report-retained/1.0' && value.status === 'retained'
      && value.original_command_sha256 === await scenarioHash(body)
      && scenarioCanonical(value.command) === scenarioCanonical(body)
      && value.read_starts_calculation === false && value.new_request_authorized === false;
    if (retained) {
      message.textContent = 'The saved original task is retained. Runtime recovery continues it after its original domain operations settle.';
      return;
    }
    if (!complete && !refused) { message.textContent = value.reason ?? 'Original analysis has not settled. Read its saved status; do not submit again.'; return; }
    if (complete) render(value);
    if (value.status === 'waiting_for_original_operation') { message.textContent = `${value.phase ?? 'Domain'}: ${value.reason ?? 'original operation unresolved'}. Runtime retains the task; read status without submitting again.`; return; }
    message.textContent = refused ? `Analysis was not started: ${value.reason}` : value.status.replaceAll('_', ' ');
    if (pending?.continuation) {
      try { const {response} = await original('release'); if (!response.ok) throw Error('Original response release unconfirmed'); }
      catch (error) { message.textContent += ` · ${error.message}`; return; }
    }
    last = body; pending = null; storage.removeItem(key);
  }
  async function submit(combined){
    if(combined?taskStart.disabled:start.disabled)return;
    task.checked=combined;
    const selectedDetail=combined?context.detail:scenarioDetail;
    busy = true; update();
    const run = scenarioRun;
    const body = {schema_version: 'mas-agent-report-task/1.0', request_id: crypto.randomUUID(),
      source_input_ref: selectedDetail.preparation_ref,
      scenario_refs: combined?[]:checks.filter(row => row.input.checked).map(row => row.ref),
      search_ref: run?.component_report?.status === 'available' ? {run_id: run.run_id, revision: run.revision,
        checkpoint_record_sha256: run.checkpoint_record_sha256} : null};
    if (task.checked) {
      body.schema_version = 'mas-agent-decision-task/1.0'; body.search_ref = null;
      const scope = body.source_input_ref.scope;
      body.search_command = searchNew.checked ? {schema_version: 'mas-component-optimization-command/1.0',
        execution_scope: 'component', component_category: scope.component_category,
        thickness_policy: 'component_total_thickness_interval_qualified_slot_choices', request_id: crypto.randomUUID(),
        action: 'start', accepted_model_ref: context.view.accepted_model_ref, component_instance_id: scope.component_instance_id,
        minimum_total_mm: low.value, maximum_total_mm: high.value} : null;
    }
    try { pending = {body, continuation: null}; persist(); const {value} = await post('/api/assessment/report', body); await observe(value); }
    catch (error) { message.textContent = `${error.message} · Original request retained; read saved status.`; }
    finally { busy = false; update(); }
  }
  start.addEventListener('click',()=>submit(false));taskStart.addEventListener('click',()=>submit(true));taskRead.addEventListener('click',()=>read.click());
  read.addEventListener('click', async () => {
    if (read.disabled) return;
    busy = true; update();
    try {
      let result = pending?.continuation ? await original('read')
        : await post('/api/assessment/report/read', pending?.body ?? last);
      if (pending?.continuation && result.response.status === 409
          && result.value.reason === 'PROJECT_IDLE_OWNER_IDENTITY_CHANGED') {
        // A new Owner may only read the original frozen task, never replay on page refresh.
        pending.continuation = null; persist();
        result = await post('/api/assessment/report/read', pending.body);
      }
      await observe(result.value);
    }
    catch (error) { message.textContent = error.message; }
    finally { busy = false; update(); }
  });
  return {setContext(value) {
    context = value;
    const snapshot=scenarioCanonical(value.view?.accepted_model_ref);
    if(snapshot!==scenarioSnapshot){scenarioSnapshot=snapshot;scenarioDetail=null;++scenarioToken;component.value='';resetSearch();}
    const roster=(value.view?.component_instances??[]).filter(row=>row.preparation_ref);
    const keys=JSON.stringify(roster.map(row=>[row.instance_id,row.display_name,row.detail_ref?.sha256]));
    if(keys!==rosterKey){rosterKey=keys;const keep=component.value;component.replaceChildren(node('option','Choose a component'));component.firstElementChild.value='';for(const row of roster){const option=node('option',row.display_name??row.instance_id);option.value=row.instance_id;component.append(option);}component.value=roster.some(row=>row.instance_id===keep)?keep:'';if(component.value)component.dispatchEvent(new Event('change'));}

    const next = scenarioCanonical([value.view?.accepted_model_ref, value.project?.assessment_scenario_options?.economic_profiles]);
    if (next !== binding) {
      binding = next; choices.replaceChildren(legend); checks = [];
      for (const row of value.project?.assessment_scenario_options?.economic_profiles ?? []) {
        const label = node('label'), input = node('input'); input.type = 'checkbox';
        input.addEventListener('change', update); label.append(input, node('span', row.label)); choices.append(label);
        checks.push({input, ref: row.profile_ref});
      }
      if (!checks.length) choices.append(node('p', 'No supported economic scenario is available for this project.'));
      if (!pending) {output.replaceChildren();taskOutput.replaceChildren();}
    }
    update();
  }};
}
