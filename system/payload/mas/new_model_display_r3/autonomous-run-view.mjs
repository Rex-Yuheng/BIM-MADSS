import {
  AGENT_RUN_ENDPOINT, AGENT_RUN_COMMAND_SCHEMA, ROLE_CATALOGUE, canonical,
  copyJson, selectedInstance, preparationModel, agentRunGate, agentRunViewModel, commandFingerprint,
  buildAgentRunCommand, buildAgentFreezeCommand, verifyFreezeResponse, verifyFreezeOperation, validateFreezeBinding,
  readRunResponse, agentRunProxyRoute, agentRunRequestGuard, parseAgentRunBody,
  uiText, evidenceJson, englishDom, preservePresentation, acceptanceView, acceptedValues, wholeDisplayView,
} from './agent-run-model.mjs';
import {formatMetricDecimal} from './project-assessment-view.mjs';
import {renderCostSummary, selectRunLifecycleResult, selectRecordedPartialLifecycleResult} from './project.mjs';
export * from './agent-run-model.mjs';

// The old model.mjs import/mount name is retained. The successor still needs
// separately qualified assets/routes; replacing an installed file is not implied.
export const autonomousRunProxyRoute = agentRunProxyRoute;
export const autonomousRunRequestGuard = (request, expectedHost, route = agentRunProxyRoute(request.url)) => agentRunRequestGuard(request, expectedHost, route);
export const parseAutonomousRunBody = (raw, operation) => {
  if (operation === undefined) {
    let value; try { value = JSON.parse(raw); } catch { /* typed parser below */ }
    operation = value?.schema_version === 'mas-agent-freeze-command/1.0' ? 'freeze' : value?.schema_version === AGENT_RUN_COMMAND_SCHEMA ? 'start' : 'resume';
  }
  return parseAgentRunBody(raw, operation);
};

const rows = value => Array.isArray(value) ? value : [];
const text = value => typeof value === 'string' && value.length ? uiText(value) : 'Not observed';
const countText = value => value === null || value === undefined ? 'Not observed' : String(value);
const json = value => evidenceJson(value ?? null);
const compact = value => typeof value === 'string' ? uiText(value) : evidenceJson(value);
const requestNext = row => {
  const originals=rows(row.original_requests),intakes=originals.map(value=>value.qualified_intake_entry).filter(Boolean),actions=originals.map(value=>value.allowed_next_action).filter(Boolean);
  return reasonText(row.reasons)+'. Qualified intake: '+(intakes.length?intakes.map(compact).join(' · '):'Unrecorded')+'. Permitted next action: '+(actions.length?actions.map(compact).join(' · '):'Unavailable; supply the owning evidence first')+'.';
};
const statusText = value => ({
  pending: 'Pending', running: 'Running', waiting: 'Waiting for scoped evidence', completed: 'Task finished',
  complete: 'Task finished', cancelled: 'Cancelled', failed: 'Failed', blocked: 'Affected scope blocked',
  unavailable: 'Unavailable', available: 'Available', partial: 'Partly available', stale: 'Stale for current inputs',
  not_applicable: 'Not applicable', not_observed: 'Not observed', disabled: 'Disabled',
  reused: 'Original result reused', reuse: 'Original result reused', invoke: 'Original owner tool requested',
  request: 'Evidence needed', wait: 'Waiting for dependencies', interrupted: 'Interrupted; reconciliation needed',
  not_started: 'Confirmed not started', intent: 'Invocation intent recorded', unknown: 'Operation outcome unknown',
  unrecorded: 'Unrecorded', settled: 'Settled', eligible: 'Eligible', ineligible: 'Ineligible',
}[value] ?? text(value));
const reasonText = value => rows(value).map(compact).join(' · ') || 'Not reported';
const element = (doc, tag, value, className) => {
  const node = doc.createElement(tag);
  if (value !== undefined) node.textContent = uiText(value);
  if (className) node.className = className;
  return node;
};
const named = (doc, tag, id, value, className) => { const node = element(doc, tag, value, className); node.id = id; return node; };
const button = (doc, id, label, className) => { const node = named(doc, 'button', id, label, className); node.type = 'button'; return node; };
function detailTable(doc, summary, id, headings, open = false) {
  const detail = element(doc, 'details'); detail.open = open;
  detail.id = id + '-detail';
  detail.append(element(doc, 'summary', summary));
  const wrap = element(doc, 'div', undefined, 'table-wrap'), table = element(doc, 'table'), head = element(doc, 'thead'), line = element(doc, 'tr');
  for (const label of headings) { const th = element(doc, 'th', label); th.scope = 'col'; line.append(th); }
  head.append(line); table.append(head, named(doc, 'tbody', id)); wrap.append(table); detail.append(wrap);
  if (id === 'autonomous-role-rows') {
    table.className = 'role-status-table'; table.setAttribute('role', 'table');
    table.setAttribute('aria-label', 'Role tasks and scientific results');
    head.setAttribute('role', 'rowgroup'); line.setAttribute('role', 'row');
    for (const th of line.children) th.setAttribute('role', 'columnheader');
    table.children[1].setAttribute('role', 'rowgroup');
  }
  return detail;
}

export function createAgentRunPanel(doc) {
  const panel = named(doc, 'section', 'eight-agent-run-panel', undefined, 'autonomous-run-panel eight-agent-run-panel');
  panel.setAttribute('aria-labelledby', 'autonomous-run-heading');
  const heading = element(doc, 'div', undefined, 'workspace-subheading'), title = element(doc, 'div');
  title.append(named(doc, 'h2', 'autonomous-run-heading', 'Frozen analysis'), element(doc, 'p', 'Choose one explicit analysis action. A read or reconnect never starts a calculation.', 'workspace-caption'));
  const start = button(doc, 'autonomous-run', 'Freeze inputs and start analysis', 'primary');
  start.disabled = true; start.setAttribute('aria-describedby', 'autonomous-run-target autonomous-run-reason'); heading.append(title, start); panel.append(heading);
  panel.append(named(doc, 'p', 'autonomous-run-target', 'Waiting for an observed object.', 'run-target'));
  const notice = named(doc, 'p', 'autonomous-run-reason', 'Reading the input freeze…', 'workspace-caption'); notice.setAttribute('role', 'status'); notice.setAttribute('aria-live', 'polite'); panel.append(notice);
  const actions = element(doc, 'div', undefined, 'agent-run-actions');
  const adopt = button(doc, 'agent-run-adopt', 'Adopt current inputs'); adopt.hidden = true;
  const resume=button(doc,'agent-run-resume','Resume this run');resume.hidden=true;
  const cancel=button(doc,'agent-run-cancel','Request cancellation');cancel.className='cancel-action';
  actions.append(adopt, button(doc, 'agent-run-refresh', 'Refresh analysis (read only)'), resume, cancel); panel.append(actions);
  const boundary = element(doc, 'div', undefined, 'reserved-interfaces');
  boundary.append(element(doc, 'p', 'Germany · HOAI LPH 1–3 · Early design screening. Frozen scenarios remain separate from the current design.'), element(doc, 'p', 'SOC provides independent evidence diagnostics. Formal optimisation is disabled; no LLM inference runs.'));
  panel.append(boundary);
  const connect = element(doc, 'details', undefined, 'agent-run-connect');connect.id='agent-connect-details'; connect.append(element(doc, 'summary', 'View a saved run'));
  const label = element(doc, 'label', 'Saved run ID '), input = named(doc, 'input', 'agent-run-id'); input.type = 'text'; input.name='saved-run-id';input.spellcheck=false;input.maxLength = 160; input.autocomplete = 'off'; label.append(input); connect.append(label, button(doc, 'agent-run-connect', 'Connect (read only)')); panel.append(connect);
  const output = named(doc, 'section', 'autonomous-run-output', undefined, 'autonomous-run-output');
  output.setAttribute('aria-labelledby', 'autonomous-run-result-heading');
  output.append(named(doc, 'h3', 'autonomous-run-result-heading', 'Viewing frozen analysis'), named(doc, 'p', 'autonomous-run-result-target', '', 'run-target'));
  const runStatus = named(doc, 'p', 'autonomous-run-status', '', 'workspace-notice'); runStatus.setAttribute('role', 'status'); runStatus.setAttribute('aria-live', 'polite'); output.append(runStatus);
  output.append(named(doc, 'p', 'agent-run-history-notice', '', 'workspace-caption'), named(doc,'p','agent-completion-scope','Available outputs are shown. The completion scope for this general screening goal is not specified.','result-limitation'), named(doc,'p','agent-next-step','','result-limitation'),named(doc,'section','agent-whole-display',undefined,'agent-whole-display'), named(doc, 'div', 'agent-assessment-panels', undefined, 'agent-assessment-panels'));
  const runDetails=element(doc,'details');runDetails.id='agent-run-details';runDetails.append(element(doc,'summary','Run details'),named(doc,'p','autonomous-run-summary','','workspace-caption'));
  runDetails.append(detailTable(doc, '8 roles: task, execution and result acceptance', 'autonomous-role-rows', ['Role', 'Task state', 'Scientific result', 'Execution and reuse facts', 'Reason']));
  runDetails.append(detailTable(doc, 'Evidence requests and permitted next actions', 'agent-request-rows', ['Original request', 'Missing information', 'Affected object', 'Owning role', 'Reason and next action']));
  runDetails.append(detailTable(doc, 'Previously viewed frozen runs', 'agent-history-rows', ['Run ID', 'Input freeze', 'Task state', 'Original references']));
  const report=element(doc,'details');report.id='agent-deterministic-report';report.append(element(doc,'summary','Explanation and report · English read view'),named(doc,'p','agent-report-summary','','result-limitation'),named(doc,'pre','agent-report-evidence'));runDetails.append(report);
  const trace = element(doc, 'details');trace.id='agent-technical-evidence';trace.append(element(doc, 'summary', 'Technical evidence'), named(doc,'p','agent-events-status','Run state and events are separate readbacks; they are not an atomic snapshot.','workspace-caption'),detailTable(doc, 'Events for this exact run', 'agent-event-rows', ['Event', 'Role', 'Revision', 'Record']), named(doc, 'pre', 'autonomous-run-trace'));runDetails.append(trace);output.append(runDetails);panel.append(output);
  return panel;
}

// Upgrade only the old seven-role panel. The heatmap, Path A controls and other
// result DOM are outside this panel and receive no writes from this module.
export function ensureAgentRunPanel(doc) {
  if (doc.head && !doc.getElementById('eight-agent-run-styles')) {
    const style = named(doc, 'link', 'eight-agent-run-styles'); style.rel = 'stylesheet'; style.href = '/agent-run-view.css'; doc.head.append(style);
  }
  if (doc.getElementById('eight-agent-run-panel')) return doc.getElementById('eight-agent-run-panel');
  const oldButton = doc.getElementById('autonomous-run'), oldPanel = oldButton?.closest?.('.autonomous-run-panel');
  if (!oldPanel) return null;
  const newPanel = createAgentRunPanel(doc);
  oldPanel.replaceWith(newPanel);
  return newPanel;
}

function tableRows(doc, id, data, columns, empty) {
  const container = doc.getElementById(id); if (!container) return;
  const roleLabels = id === 'autonomous-role-rows' ? ['Role', 'Task state', 'Scientific result', 'Execution and reuse facts', 'Reason'] : null;
  const rendered = data.map(row => {
    const tr = element(doc, 'tr'); if (roleLabels) tr.setAttribute('role', 'row');
    columns.forEach((column, index) => {
      const td = element(doc, 'td');
      if (roleLabels) {
        td.setAttribute('role', 'cell');
        const label = element(doc, 'span', roleLabels[index], 'role-cell-label'); label.setAttribute('aria-hidden', 'true');
        td.append(label, element(doc, 'span', column(row), 'role-cell-value'));
      } else td.textContent = uiText(column(row));
      tr.append(td);
    });
    return tr;
  });
  if (!rendered.length) { const tr = element(doc, 'tr'), td = element(doc, 'td', empty); td.setAttribute('colspan', String(columns.length)); if (roleLabels) { tr.setAttribute('role', 'row'); td.setAttribute('role', 'cell'); } tr.append(td); rendered.push(tr); }
  container.replaceChildren(...rendered);
}
function provenanceText(role) {
  const raw = role.raw;
  if (!raw) return 'Not observed';
  const facts=[];
  if(raw.dispatch)facts.push('Retained owner operation '+text(raw.dispatch.operation_id)+' · '+statusText(raw.dispatch.status));
  if(raw.reused_from)facts.push('Reused from run '+text(raw.reused_from.run_id)+' / '+text(raw.reused_from.role_id)+'; original references retained');
  else if(raw.decision==='reuse')facts.push('Original owner result reused');
  return facts.length?facts.join('. ')+'.':statusText(raw.decision??'not_observed');
}
function executionFacts(role){
  const acceptance=acceptanceView(role.raw??{});
  return provenanceText(role)+' '+(role.raw?.dispatch?'Recorded dispatch operation: ':'Observed owner operation: ')+statusText(acceptance.operation_outcome)+' · Eligibility: '+statusText(acceptance.eligibility)+'.'+(role.raw?.dispatch&&role.raw?.operation_outcome?' Separate result observation: '+statusText(acceptance.observation.operation_outcome)+' · Persistence: '+statusText(acceptance.observation.persistence?.status??'unrecorded')+'. This does not settle an earlier unknown dispatch.':'');
}

export function renderAutonomousRunView({document:doc,view,current,preparation=null,state=null,busy=false,reading=false,needsAdoption=false,uncertain=false,history=[],events=[],error=null,lastAction=null,adoptionCount=0,pendingOperation=null,primaryAction=null,focusedActionChanged=false,eventReadStatus=null,startDispositionRead=null}) {
  const $=id=>doc.getElementById(id),selection=selectedInstance(view,current);
  const gate=agentRunGate({selection,preparation,busy,reading,needsAdoption,uncertain});
  const model=agentRunViewModel(state,{preparation,history,events,error,needsAdoption});
  const pendingStart=pendingOperation?.operation==='start'&&pendingOperation.owner_202_run_id===true?pendingOperation:null;
  const pendingFreeze=pendingOperation?.operation==='freeze'?pendingOperation:null;
  const cancellationRequested=pendingOperation?.operation==='cancel'&&pendingOperation.owner_202_action===true;
  const disposition=startDispositionRead?.disposition??null;
  const dispositionNotice=disposition?'Original start disposition: '+disposition.disposition+'. '+(disposition.disposition==='absent'?'No committed create/run records were reported at that original read.':disposition.disposition==='recorded'?'Original committed creation was reported.':'The original operation/publication outcome remains unknown.')+' A published run state, task completion and scientific acceptance are not confirmed by this read. Automatic reading is paused; Refresh reads the same ID without repeating Start.':null;
  const action=primaryAction??{kind:'start',label:preparation?.status==='available'?'Start from frozen inputs':'Freeze inputs and start analysis',allowed:gate.allowed};
  $('autonomous-run').disabled=doc.activeElement===$('autonomous-run')?false:busy||reading||!action.allowed;
  $('autonomous-run').setAttribute('aria-disabled',String(focusedActionChanged||busy||reading||!action.allowed));
  $('autonomous-run').textContent=action.label;
  $('autonomous-run').dataset.actionKind=action.kind;
  $('autonomous-run-target').textContent=selection.allowed?'Selected object: '+selection.uid+(preparation?.status==='available'?' · Current input freeze: '+preparation.command.freeze_ref.freeze_id:''):'No observed object is currently bound.';
  const reason=focusedActionChanged?'The focused action no longer matches the viewed inputs. Move focus and review its target before continuing.':error?'Operation not confirmed: '+text(error.reason)+(error.http_status?' · HTTP '+error.http_status:'')+'. Review the affected binding; no write is repeated automatically.':dispositionNotice??(cancellationRequested?'Cancellation requested. Waiting for the owner’s persisted cancelled revision.':pendingFreeze?'Reading the same freeze request '+text(pendingFreeze.request_id)+'. Waiting for its original persisted operation; Freeze will not be submitted again.':pendingStart?'Processing run '+pendingStart.run_id+'. Reading this same ID; Start will not be submitted again.':needsAdoption?'Current model or context changed. Adopt current inputs to prepare a successor; the previous freeze stays unchanged.':action.reason??(gate.allowed?'The original owner checks execution qualification for these exact inputs.':'Analysis is currently unavailable: '+gate.reason+'.'));
  $('autonomous-run-reason').textContent=reason;
  $('autonomous-run-reason').dataset.state=error?'unavailable':pendingFreeze||pendingStart||cancellationRequested?'pending':action.allowed?'available':'unavailable';
  $('agent-run-adopt').hidden=!needsAdoption;$('agent-run-adopt').disabled=busy||reading||!preparation?.fingerprint;
  $('agent-run-refresh').disabled=busy||reading;$('agent-run-resume').hidden=true;
  $('agent-run-resume').disabled=busy||uncertain||!model.can_resume;
  $('agent-run-cancel').disabled=pendingFreeze?!!pendingFreeze.read_stopped_reason:busy||uncertain||!model.can_cancel;
  $('agent-run-cancel').textContent=pendingFreeze?'Stop waiting for freeze':cancellationRequested?'Cancellation requested':'Request cancellation';
  $('agent-run-connect').disabled=busy;
  $('autonomous-run-output').hidden=!state&&!error&&!pendingStart&&!pendingFreeze&&!disposition;
  const viewed=state?.command?.instance_refs?.[0],sameObject=viewed?.instance_id===selection.uid&&viewed?.identity_binding?.document_id===selection.document_id;
  $('autonomous-run-result-target').textContent=disposition?'Original start read for run: '+disposition.run_id+' · Request: '+disposition.request_id:pendingFreeze?'Input freeze request: '+text(pendingFreeze.request_id)+' · No new run has been confirmed.':pendingStart?'Processing run: '+pendingStart.run_id:state?'Object: '+viewed.instance_id+' · Frozen input: '+state.command.freeze_ref.freeze_id+' · Run: '+state.run_id+' · Revision: '+state.revision:'No confirmed run ID. An unknown write is never resubmitted automatically.';
  $('autonomous-run-status').textContent=dispositionNotice??(pendingFreeze?pendingFreeze.read_stopped_reason?'Freeze handoff stopped. The original request is retained for read-only reconciliation.':'Waiting for the original input freeze operation. No new analysis result is available.':cancellationRequested?'Cancellation requested; not yet confirmed cancelled.':pendingStart?pendingStart.read_stopped_reason?'Automatic reading stopped. The same run ID is retained; review the error above.':'Processing. Waiting for publication of this same run.':state?'Task: '+statusText(model.task_status)+'. Task completion, operation settlement and scientific acceptance are separate.':'Run receipt not confirmed.');
  $('autonomous-run-summary').textContent='Registered roles '+model.registered_role_count+' / participating '+countText(model.participating_role_count)+'; tool intents '+countText(model.tool_dispatch_intents)+' / confirmed attempts '+countText(model.tool_call_count)+' / returned receipts '+countText(model.tool_return_receipts)+'; LLM calls '+countText(model.llm_call_count)+'.';
  $('agent-run-history-notice').textContent=model.historical_read_only?'Viewing a saved analysis (read only). This view does not restore the current Revit model; continuation and cancellation are unavailable.':disposition&&state?'The cards below retain the previously viewed frozen run. This start-disposition read does not replace that run state.':(pendingStart||pendingFreeze)&&state?'The cards below retain the previously viewed frozen run. They are not the result of the new pending operation.':state&&!selection.allowed?'Current object binding is unavailable. These results retain their original frozen object and inputs.':state&&!sameObject?'Viewing a frozen analysis for a different object. The current Revit/object selection does not rebind these results.':model.stale_for_current_input?'Viewing the original frozen scenario. Current design results and later context are separate and are not combined.':'Frozen analysis and current-design results have separate source and scenario bindings.';
  if($('agent-completion-scope'))$('agent-completion-scope').textContent=Array.isArray(state?.requested_outputs)?'Requested outputs: '+state.requested_outputs.map(text).join(', ')+'.':'Available outputs are shown. The completion scope for sustainability screening is not specified; ENV alone does not establish overall completion.';
  if($('agent-next-step'))$('agent-next-step').textContent=model.requests.length?'Scoped evidence is still needed. Each request retains its original identity; use only its supplied qualified intake and next action. A missing intake is not replaced by a retry.':'No open request was observed. This does not prove all requested scientific outputs are accepted.';
  if($('agent-whole-display')){
    const whole=wholeDisplayView(state),section=$('agent-whole-display');section.replaceChildren(element(doc,'h4','Whole object · Original owner display'));
    const amount=element(doc,'p',whole.status==='available'?formatMetricDecimal(whole.value_lexeme,'ENV')+' '+whole.unit:'Unavailable','accepted-scope-amount');if(whole.value_lexeme)amount.title='Original value: '+whole.value_lexeme+' '+whole.unit;section.append(amount);
    section.append(element(doc,'p',whole.status==='available'?(whole.fixture_only?'Fixture presentation; not production evidence. ':'')+'Original owner display bound to this exact object, freeze and currently accepted contributions. Representation only; no new scientific whole result is issued.':'No applicable owner whole-display reference for this frozen run. Slot values are not summed and current-design results are not borrowed.','result-limitation'));
    if(whole.range){
      const bar=element(doc,'div',undefined,'owner-range'),color=whole.range.color;if(/^#[a-f0-9]{6}$/i.test(color??''))bar.style.setProperty('--owner-current-color',color);
      if(whole.range.L===whole.range.H&&color)bar.style.backgroundColor=color;
      const fraction=whole.range.marker?.position_ratio,n=Number(fraction?.numerator),d=Number(fraction?.denominator),position=whole.range.marker?.layout_anchor==='degenerate_point_center'?0.5:Number.isFinite(n)&&Number.isFinite(d)&&d>0?n/d:null;
      if(position!==null&&position>=0&&position<=1){const marker=element(doc,'span',undefined,'owner-marker');marker.style.left=100*position+'%';marker.setAttribute('aria-label',whole.range.L===whole.range.H?'Equal limits; no relative percentage':'Original owner numeric position');bar.append(marker);}section.append(bar);
      section.append(element(doc,'p','Current scoped display limits: L '+formatMetricDecimal(whole.range.L,'ENV')+' · H '+formatMetricDecimal(whole.range.H,'ENV')+'. Original scoped pool: '+whole.range.candidate_pool_hash+'. These limits are a display envelope, not demonstrated buildable combinations.','workspace-caption'));
    }
    if(whole.reference){const details=element(doc,'details');details.id='agent-whole-display-evidence';details.append(element(doc,'summary','Technical evidence · Original whole display'),element(doc,'pre',json(whole.reference)));section.append(details);}
  }
  const cards=(state?model.panels:[]).map(role=>{
    const acceptance=acceptanceView(role.raw??{}),card=element(doc,'article',undefined,'agent-assessment-panel');card.dataset.state=role.result_status;
    card.append(element(doc,'h4',role.label),element(doc,'p',acceptance.acceptance_recorded?acceptance.accepted_refs.length?'Accepted scopes available':'No currently accepted result scope':'Acceptance unrecorded for this historical run'),element(doc,'p','Current accepted references: '+acceptance.accepted_refs.length+' · Acceptance record: '+(acceptance.acceptance_recorded?'Recorded':'Unrecorded'),'result-limitation'));
    if(role.task_status==='waiting')card.append(element(doc,'p','Further scoped evidence is needed for this domain. Available accepted scopes retain their own references.','result-limitation'));
    if(role.raw?.dispatch&&acceptance.operation_outcome==='unknown'&&acceptance.accepted_refs.length)card.append(element(doc,'p','The current result was observed independently. An earlier dispatch outcome remains unknown; see Run details.','result-limitation'));
    for(const value of acceptedValues(role.raw??{})){const amount=element(doc,'p',formatMetricDecimal(value.value_lexeme,value.indicator)+' '+value.unit,'accepted-scope-amount');amount.title='Original value: '+value.value_lexeme+' '+value.unit;card.append(element(doc,'p','Accepted scope: '+text(value.scope_name??value.reference.json_pointer),'workspace-caption'),amount);}
    if(role.role_id==='economic_assessment'){
      const acceptedLcc=selectRunLifecycleResult(state,acceptance.accepted_refs);
      const lcc=acceptedLcc??selectRecordedPartialLifecycleResult(state,role.raw);
      if(lcc){
        const section=element(doc,'section',undefined,'agent-lcc-result');
        if(!acceptedLcc)section.append(element(doc,'p','Recorded partial lifecycle costs. A complete accepted lifecycle total is unavailable.','result-limitation'));
        renderCostSummary(section,lcc.cost_summary,lcc.economic_profile,lcc.primary_maintenance,lcc.regionalization,lcc.final_lcc_qualification);
        section.append(element(doc,'p','This cost view belongs to the displayed frozen analysis. Current model changes do not rebind it.','result-limitation'));
        const reference=element(doc,'details');reference.append(element(doc,'summary','Saved lifecycle cost reference'),
          element(doc,'pre',json({result_id:lcc.result_id,result_sha256:lcc.result_sha256,freeze_ref:lcc.freeze_ref,
            event_revision_token:lcc.event_revision_token,economic_profile_token:lcc.economic_profile_token})));
        section.append(reference);card.append(section);
      }
    }
    card.append(element(doc,'p','Reason: '+reasonText(role.reasons),'workspace-caption'));
    const refs=element(doc,'details');refs.id='agent-'+role.role_id+'-evidence';refs.append(element(doc,'summary','Technical evidence for this role'),element(doc,'pre',json({accepted_result_refs:acceptance.accepted_refs,historical_returned_refs:acceptance.historical_refs,recorded_operation_outcome:acceptance.operation_outcome,recorded_operation_persistence:acceptance.persistence,owner_receipt:acceptance.owner_receipt,result_acceptance:acceptance.result_acceptance,side_effects:acceptance.side_effects,saved_native_binding:acceptance.saved_native_binding,separate_result_observation:acceptance.observation,input_refs:role.input_refs,raw_role:role.raw})));card.append(refs);
    if(role.role_id==='social_assessment')card.append(element(doc,'p','Independent evidence diagnostics; no SOC performance score or optimisation penalty.','workspace-caption'));
    return card;
  });$('agent-assessment-panels').replaceChildren(...cards);
  tableRows(doc,'autonomous-role-rows',model.roles,[row=>row.label,row=>row.role_id==='optimisation'?'Disabled target interface':statusText(row.task_status),row=>statusText(row.result_status),executionFacts,row=>reasonText(row.reasons)],'No role receipt has been read.');
  tableRows(doc,'agent-request-rows',model.requests,[row=>row.request_ids.join(', ')||'Original ID not supplied',row=>[...row.request_types,...row.fields.map(compact)].join(' · ')||'Missing field not specified',row=>row.affected_parts.map(compact).join(' · ')||'See the original scoped request',row=>row.affected_roles.join(', ')||'Owning role not supplied',requestNext],'No open request was observed; this is not a completeness claim.');
  tableRows(doc,'agent-event-rows',model.events,[row=>text(row.event_type),row=>text(row.role_id),row=>countText(row.revision),row=>compact(row.details??row)],'No events have been read for this run.');
  tableRows(doc,'agent-history-rows',model.history,[row=>text(row.run_id),row=>text(row.command?.freeze_ref?.freeze_id),row=>statusText(row.task_status),row=>compact(row.adopted_result_refs??[])],'No previously viewed run.');
  if($('agent-events-status'))$('agent-events-status').textContent='Events: '+text(eventReadStatus?.status??'Not read')+' for '+text(eventReadStatus?.run_id??state?.run_id)+'. State and events are independent reads, not an atomic revision snapshot.';
  if($('agent-report-summary'))$('agent-report-summary').textContent='Frozen analysis '+text(state?.run_id)+'. '+model.panels.map(role=>role.label+' original owner-reported state: '+statusText(role.result_status)+'; '+acceptanceView(role.raw??{}).accepted_refs.length+' current accepted references').join('. ')+'. Whole-object accepted references: '+rows(state?.whole_result_refs).length+'. This read view does not combine scenarios, infer an unavailable total, rank options or establish overall completion. LLM inference is disabled.';
  if($('agent-report-evidence'))$('agent-report-evidence').textContent=json({presentation_only:true,run_id:state?.run_id??null,freeze_ref:state?.command?.freeze_ref??null,version_bindings:state?.version_bindings??null,current_explanation_refs:state?.explanation_result_refs??null,current_adopted_refs:state?.adopted_result_refs??null,owner_issued_scientific_whole_refs:state?.whole_result_refs??null,separate_original_owner_whole_display:wholeDisplayView(state).reference,explanation_acceptance:acceptanceView(state?.roles?.explanation??{}),original_explanation_returned_refs:state?.roles?.explanation?.result_refs??[],source_language_narrative:'English mapping only; immutable original records remain unchanged.'});
  $('autonomous-run-trace').textContent=json({viewed_object:viewed??null,viewed_freeze:state?.command?.freeze_ref??null,version_bindings:state?.version_bindings??null,state_revision:state?.revision??null,event_read:eventReadStatus,current_adopted_refs:state?.adopted_result_refs??null,whole_result_refs:state?.whole_result_refs??null,explanation_result_refs:state?.explanation_result_refs??null,original_requests:state?.requests??[],prior_frozen_runs:history.map(run=>({run_id:run.run_id,command:run.command,revision:run.revision})),read_events:events,original_start_disposition:disposition,operation_error:error,last_explicit_action:lastAction,pending_browser_hint:pendingOperation,browser_hint_is_owner_acceptance:false,local_input_adoption_count:adoptionCount});
  englishDom(doc.getElementById('eight-agent-run-panel'));
  return {gate,model};
}

export function createAgentRunWorkspaceAdapter({workspace, fetch: fetcher}) {
  let view = workspace.getView(), current = workspace.getCurrent(), preparation = null, sequence = 0;
  const update = (nextView, nextCurrent) => { view = nextView; current = nextCurrent; };
  const read = async () => {
    const selection = selectedInstance(view, current), request = ++sequence;
    if (!selection.allowed) { preparation = {status: 'unavailable', reason: selection.reason, fingerprint: null}; return preparation; }
    let next;
    try {
      const response = await fetcher(AGENT_RUN_ENDPOINT + '/preparation?wall_unique_id=' + encodeURIComponent(selection.uid), {method: 'GET', cache: 'no-store', headers: {Accept: 'application/json'}});
      next = preparationModel(await response.json(), selection, response.status);
    } catch { next = {status: 'unavailable', reason: 'AGENT_RUN_PREPARATION_READ_UNCONFIRMED', fingerprint: null}; }
    if (request !== sequence || !sameSelection(selection, selectedInstance(view, current))) return {status: 'unavailable', reason: 'PREPARATION_READ_SUPERSEDED', fingerprint: null};
    preparation = next; return next;
  };
  return {read, update, getAgentRunInput: () => preparation?.status === 'available' ? copyJson(preparation.command) : null, getPreparation: () => preparation, invalidatePendingRead: () => { sequence += 1; }};
}
const sameSelection = (left, right) => canonical(left) === canonical(right);
// A settled evidence wait changes only after an explicit input/owner event.
// Keep observing an original in-flight operation, never manufacture a retry.
const activeTask = state => ['pending', 'running'].includes(state?.task_status) ||
  state?.operation_completions?.some(item => item.phase === 'queued_or_in_flight') === true;
const defaultRequestId = () => {
  if (typeof globalThis.crypto?.randomUUID !== 'function') throw Error('SECURE_REQUEST_ID_GENERATOR_UNAVAILABLE');
  return globalThis.crypto.randomUUID();
};
const defaultStorage = () => { try { return globalThis.sessionStorage ?? null; } catch { return null; } };
const writeUncertain = response => {
  const reason = response.packet?.reason ?? response.packet?.detail?.reason ?? response.packet?.detail;
  const refusedBeforeStart = new Set(['QUALIFIED_AGENT_RUN_OWNER_BINDING_REQUIRED', 'OWNER_BINDING_REQUIRED', 'EIGHT_AGENT_OWNER_BINDING_REQUIRED', 'EIGHT_AGENT_CURRENT_ROOT_BINDING_REQUIRED', 'EIGHT_AGENT_BINDING_UNAVAILABLE']);
  return response.http_status >= 200 && response.http_status < 300 || response.http_status >= 500 && response.packet?.write_outcome !== 'not_started' && !refusedBeforeStart.has(reason);
};

export function mountAutonomousRunView({document: doc, fetch: fetcher = globalThis.fetch, workspace, requestId = defaultRequestId, storage = defaultStorage(), runId = null, pollIntervalMs = 5000, setInterval: schedule = globalThis.setInterval, clearInterval: unschedule = globalThis.clearInterval} = {}) {
  if (!workspace || !ensureAgentRunPanel(doc)) return null;
  let view = workspace.getView(), current = workspace.getCurrent(), reading = workspace.isReading?.() ?? false;
  const adapter = createAgentRunWorkspaceAdapter({workspace, fetch: fetcher});
  let preparation = null, state = null, events = [], busy = false, preparationReading = false, needsAdoption = false, adoptedFingerprint = null, uncertain = false, error = null, lastAction = null, adoptionCount = 0, disposed = false, readSequence = 0, awaitingWriteResponse = false, pendingOperation = null, pendingStorageKey = null;
  let timer = null, pollingRead = false, settledPendingStartId = null;
  let startDispositionRead = null, dispositionReadPaused = false;
  // Only this in-memory object can hand off a pending freeze. Storage, read,
  // reconnect, reload and selection never create or revive this intent.
  let freezeIntent = null;
  const histories = new Map(), eventCache = new Map(), eventReads = new Map(), listeners = [], explicitlyAdopted = new Set();
  let focusedPrimary = null, presentedPrimary = null;
  const viewIdentity = () => canonical({mode:view?.raw?.observation?.mode_id??preparation?.command?.mode_id,component_id:current?.component_id??null,owner_scope_id:current?.raw_owner?.component_instance_scope_id??null,selection:current?.identity_binding??null});
  const primaryDescriptor = () => {
    const gate=agentRunGate({selection:selectedInstance(view,current),preparation,busy,reading:reading||preparationReading,needsAdoption,uncertain});
    const sameFrozen=state&&preparation?.command&&commandFingerprint(state.command)===commandFingerprint(preparation.command);
    const resumable=sameFrozen&&agentRunViewModel(state).can_resume&&!needsAdoption;
    const continuation=state?.continuation_ready===true||rows(state?.requests).some(request=>request.qualified_intake_entry&&request.allowed_next_action==='resume');
    const kind=resumable?'resume':'start',label=resumable?'Resume this run':preparation?.status==='available'?'Start from frozen inputs':'Freeze inputs and start analysis';
    return {kind,label,allowed:gate.allowed&&(!resumable||continuation),reason:resumable&&!continuation?'Matching accepted evidence or a qualified continuation entry is needed before this run can advance.':null,key:canonical({kind,run_id:resumable?state.run_id:null,input:preparation?.fingerprint??null})};
  };
  const render = () => {
    if (disposed) return null;
    const next=primaryDescriptor(),focusedActionChanged=!!(focusedPrimary&&doc.activeElement===doc.getElementById('autonomous-run')&&focusedPrimary.key!==next.key);
    presentedPrimary=focusedActionChanged?focusedPrimary:next;
    const result = preservePresentation(doc,doc.getElementById('eight-agent-run-panel'),()=>renderAutonomousRunView({document: doc, view, current, preparation, state, busy, reading: reading || preparationReading, needsAdoption, uncertain, history: [...histories.values()], events, error, lastAction, adoptionCount, pendingOperation,primaryAction:presentedPrimary,focusedActionChanged,eventReadStatus:eventReads.get(state?.run_id??startDispositionRead?.disposition.run_id)??null,startDispositionRead}));
    syncPolling(); return result;
  };
  const sync = () => { view = workspace.getView(); current = workspace.getCurrent(); reading = workspace.isReading?.() ?? false; adapter.update(view, current); };
  const observePreparation = next => {
    preparation = next;
    if (next.fingerprint) { if (adoptedFingerprint === null) adoptedFingerprint = next.fingerprint; needsAdoption = adoptedFingerprint !== next.fingerprint; }
  };
  const readPreparation = async () => {
    preparationReading = true; render();
    try { const next = await adapter.read(); if (!disposed && next.reason !== 'PREPARATION_READ_SUPERSEDED') observePreparation(next); return next; }
    finally { preparationReading = false; render(); }
  };
  const storedKey = () => {
    const mode = preparation?.command?.mode_id ?? view?.raw?.observation?.mode_id;
    return ['material_mode', 'component_mode'].includes(mode) && current ? 'mas-eight-agent-run:' + mode + ':' + text(current.identity_binding?.document_id) + ':' + text(current.instance_id) : null;
  };
  const remember = () => { try { const key = storedKey(); if (storage && key && state) storage.setItem(key, state.run_id); } catch { /* Storage is only a reconnect convenience. */ } };
  const savePending = () => { try { if (storage && pendingStorageKey) storage.setItem(pendingStorageKey, JSON.stringify(pendingOperation)); } catch { /* A browser hint grants no execution or Owner persistence. */ } };
  const clearPending = () => { try { if (storage && pendingStorageKey) storage.setItem(pendingStorageKey, 'null'); } catch { /* Owner state remains controlling. */ } pendingOperation = null; pendingStorageKey = null; };
  const pendingStartTarget = () => {
    const marker = pendingOperation;
    const start=marker?.operation==='start',action=['cancel','resume'].includes(marker?.operation);
    const fingerprint=start?marker?.command_fingerprint:marker?.state_command_fingerprint;
    if ((!start&&!action) || (start?marker.owner_202_run_id!==true:marker.owner_202_action!==true) || !/^mas-agent-run:sha256:[0-9a-f]{64}$/.test(marker.run_id ?? '') || typeof fingerprint !== 'string') return null;
    try {
      const original = JSON.parse(fingerprint), command = buildAgentRunCommand(original, start?marker.request_id:original.request_id, original.predecessor_run_id ?? null);
      const selection = selectedInstance(view, current), mode = preparation?.command?.mode_id ?? view?.raw?.observation?.mode_id;
      if (canonical(command) !== fingerprint || !selection.allowed || mode && command.mode_id !== mode || !command.instance_refs.some(ref => ref.instance_id === selection.uid && ref.component_id === selection.component_id && ref.identity_binding.document_id === selection.document_id)) return null;
      return {run_id: marker.run_id, command};
    } catch { return null; }
  };
  const pendingFreezeTarget = ({requireOwner202=true} = {}) => {
    const marker = pendingOperation;
    if (marker?.operation !== 'freeze' || requireOwner202 && marker.owner_202_freeze !== true || typeof marker.command_fingerprint !== 'string') return null;
    try {
      const command = buildAgentFreezeCommand(JSON.parse(marker.command_fingerprint), marker.request_id), selection = selectedInstance(view, current);
      const binding = validateFreezeBinding(marker.freeze_binding, selection);
      if (canonical(command) !== marker.command_fingerprint || marker.view_fingerprint !== viewIdentity() || command.wall_unique_id !== selection.uid || !['document_id', 'element_unique_id', 'element_type_id', 'version_id', 'design_option_id', 'design_variant_id'].every(key => binding.instance_refs[0].identity_binding[key] === current.identity_binding?.[key])) return null;
      return {command, binding, marker};
    } catch { return null; }
  };
  const stopPendingRead = failure => {
    freezeIntent = null;
    if (pendingOperation) { pendingOperation.read_stopped_reason = failure.reason; savePending(); }
    error = failure;
  };
  const loadPending = () => {
    if (pendingOperation) return;
    try { const key = storedKey(); if (storage && key) { const marker = JSON.parse(storage.getItem(key + ':pending') ?? 'null'); if (marker && ['start', 'freeze', 'resume', 'cancel'].includes(marker.operation) && typeof marker.request_id === 'string') { pendingOperation = marker; pendingStorageKey = key + ':pending'; uncertain = true; lastAction = {path: marker.path, pending_lookup: marker}; if (marker.read_stopped_reason) error = {reason: marker.read_stopped_reason}; else if ((marker.owner_202_run_id===true||marker.owner_202_action===true) && !pendingStartTarget()) stopPendingRead({reason: 'AGENT_RUN_PENDING_BROWSER_HINT_INVALID'}); } } } catch { /* Unusable browser hints never authorize a command. */ }
  };
  const retainState = next => {
    if (state && state.run_id !== next.run_id) histories.set(state.run_id, copyJson(state));
    state = next; events=copyJson(eventCache.get(next.run_id)??[]); remember();
  };
  const readRun = async (id = null, expectedCommand = null) => {
    const pending = pendingStartTarget();
    id ??= pending?.run_id ?? state?.run_id;
    expectedCommand = pending?.run_id === id ? pending.command : expectedCommand ?? (state?.run_id === id ? state.command : null);
    const pendingRead = pending?.run_id === id;
    if (!/^[A-Za-z0-9_.:-]{1,160}$/.test(id ?? '')) { error = {reason: 'EXACT_RUN_ID_REQUIRED'}; render(); return null; }
    const sequence = ++readSequence, selectedView=viewIdentity(), minimumRevision = state?.run_id === id ? state.revision : null;
    const reads = await Promise.allSettled([
      fetcher(AGENT_RUN_ENDPOINT + '/' + id, {method: 'GET', cache: 'no-store', headers: {Accept: 'application/json'}}).then(async response => readRunResponse(await response.json(), {runId: id, command: expectedCommand, minimumRevision, httpStatus: response.status, requestId: pendingRead ? pendingOperation.request_id : null})),
      fetcher(AGENT_RUN_ENDPOINT + '/' + id + '/events', {method: 'GET', cache: 'no-store', headers: {Accept: 'application/json'}}).then(async response => ({ok: response.ok, packet: await response.json(), status: response.status})),
    ]);
    if (disposed || sequence !== readSequence || selectedView!==viewIdentity()) return null;
    const stateRead = reads[0], eventRead = reads[1];
    if (stateRead.status === 'fulfilled' && stateRead.value.status === 'confirmed') {
      startDispositionRead = null; dispositionReadPaused = false;
      const next = stateRead.value.state;
      if(pendingRead&&pendingOperation?.operation==='cancel'&&next.task_status==='cancelled'&&next.revision<=(pendingOperation.minimum_revision??-1)){stopPendingRead({reason:'AGENT_RUN_CANCEL_REVISION_NOT_ADVANCED',run_id:id});render();return null;}
      const expectedMode = preparation?.command?.mode_id;
      if (expectedMode && next.command.mode_id !== expectedMode) { const failure = {reason: 'RUN_MODE_DOES_NOT_MATCH_CURRENT_WORKSPACE'}; if (pendingRead) stopPendingRead(failure); else error = failure; render(); return null; }
      retainState(next); error = null;
      const resolved = !pendingOperation || pendingOperation.operation === 'start' && next.command.request_id === pendingOperation.request_id && canonical(next.command) === pendingOperation.command_fingerprint && (pendingOperation.owner_202_run_id !== true || next.run_id === pendingOperation.run_id) || pendingOperation.operation === 'cancel' && next.run_id === pendingOperation.run_id && next.task_status === 'cancelled' && next.revision>(pendingOperation.minimum_revision??-1) || pendingOperation.operation === 'resume' && next.run_id === pendingOperation.run_id && !Object.values(next.roles).some(role => ['intent', 'unknown'].includes(role.dispatch?.status));
      if (resolved) { if (pendingRead&&pendingOperation?.operation==='start') settledPendingStartId = next.run_id; uncertain = false; clearPending(); }
      if (adoptedFingerprint === null && preparation?.fingerprint) adoptedFingerprint = preparation.fingerprint;
      const differs = preparation?.status === 'freeze_required' || preparation?.status === 'available' && commandFingerprint(next.command) !== commandFingerprint(preparation.command);
      if (differs && preparation?.fingerprint && !explicitlyAdopted.has(preparation.fingerprint)) needsAdoption = true;
      const predecessor = next.command.predecessor_run_id;
      if (predecessor && !histories.has(predecessor) && /^[A-Za-z0-9_.:-]{1,160}$/.test(predecessor)) {
        try {
          const previousResponse = await fetcher(AGENT_RUN_ENDPOINT + '/' + predecessor, {method: 'GET', cache: 'no-store', headers: {Accept: 'application/json'}});
          const previous = readRunResponse(await previousResponse.json(), {runId: predecessor, httpStatus: previousResponse.status});
          if (!disposed && sequence === readSequence && previous.status === 'confirmed' && canonical(previous.state.command.freeze_ref.identity) === canonical(next.command.freeze_ref.identity)) histories.set(predecessor, previous.state);
        } catch { /* The current and already read historical states remain intact. */ }
      }
    } else if (stateRead.status === 'fulfilled' && stateRead.value.status === 'start_disposition') {
      startDispositionRead = stateRead.value; dispositionReadPaused = true; error = null; uncertain = true;
      if (pendingRead) { pendingOperation.read_stopped_reason = 'AGENT_START_DISPOSITION_REQUIRES_EXPLICIT_READ'; savePending(); }
    } else {
      startDispositionRead = null;
      const failure = stateRead.status === 'fulfilled' ? stateRead.value : {reason: 'AGENT_RUN_READ_UNCONFIRMED'};
      if (pendingRead) {
        const status = failure.http_status, packet = failure.raw;
        const samePending = status === 202 && packet?.status === 'pending' && packet.request_id === pendingOperation?.request_id && packet.run_id === id;
        const transient = stateRead.status === 'rejected' || [404, 408, 425, 429].includes(status) || status >= 500 || samePending;
        if (transient) error = null;
        else stopPendingRead(status === 202 && packet?.status === 'pending' ? {reason: 'AGENT_RUN_PENDING_READ_IDENTITY_MISMATCH', http_status: status, raw: packet} : failure);
      } else error = failure;
    }
    if(disposed||sequence!==readSequence||selectedView!==viewIdentity())return null;
    if (eventRead.status === 'fulfilled' && eventRead.value.ok) {
      const packet = eventRead.value.packet, eventRows = Array.isArray(packet) ? packet : packet?.run_id === id ? packet.events : null;
      if (Array.isArray(eventRows)&&eventRows.every(row=>row&&(!Object.hasOwn(row,'run_id')||row.run_id===id))) {eventCache.set(id,copyJson(eventRows));eventReads.set(id,{run_id:id,status:'Read',state_revision:state?.run_id===id?state.revision:null,event_revisions:eventRows.map(row=>row.revision).filter(Number.isSafeInteger)});if(state?.run_id===id)events=copyJson(eventRows);}
      else eventReads.set(id,{run_id:id,status:'Unconfirmed event response'});
    } else {
      eventReads.set(id,{run_id:id,status:eventCache.has(id)?'Previous events for this same run; latest read unconfirmed':'Event read unavailable'});
      if(state?.run_id===id)events=copyJson(eventCache.get(id)??[]);
    }
    render(); return stateRead.status === 'fulfilled' ? stateRead.value : null;
  };
  const post = async (path, command) => {
    lastAction = {path, command: copyJson(command)};
    settledPendingStartId = null;
    pendingOperation = {path, operation: path === AGENT_RUN_ENDPOINT ? 'start' : path.endsWith('/freeze') ? 'freeze' : path.endsWith('/resume') ? 'resume' : 'cancel', request_id: command.request_id, run_id: path === AGENT_RUN_ENDPOINT || path.endsWith('/freeze') ? null : state?.run_id ?? null, command_fingerprint: path === AGENT_RUN_ENDPOINT || path.endsWith('/freeze') ? canonical(command) : null,state_command_fingerprint:state?canonical(state.command):null,minimum_revision:state?.revision??null, expected_input_sha256: command.expected_input_sha256 ?? null, expected_preparation_sha256: command.expected_preparation_sha256 ?? null, ...(path.endsWith('/freeze') ? {freeze_binding:copyJson(freezeIntent?.binding??null),view_fingerprint:viewIdentity()} : {})};
    try { const key = storedKey(); pendingStorageKey = key ? key + ':pending' : null; if (storage && pendingStorageKey) storage.setItem(pendingStorageKey, JSON.stringify(pendingOperation)); } catch { /* Browser hints are not persistence qualification. */ }
    const originalView=viewIdentity(),marker=pendingOperation,markerKey=pendingStorageKey;
    const retainMarker=()=>{try{if(storage&&markerKey)storage.setItem(markerKey,JSON.stringify(marker));}catch{/* Original owner receipt remains controlling. */}};
    awaitingWriteResponse = true;
    const response = await fetcher(path, {method: 'POST', cache: 'no-store', headers: {Accept: 'application/json', 'Content-Type': 'application/json'}, body: JSON.stringify(command)});
    const packet = await response.json(); awaitingWriteResponse = false;
    const superseded_view=disposed||originalView!==viewIdentity();
    if (marker.operation === 'freeze' && response.status === 202 && packet?.status === 'pending') {
      if (packet.request_id !== command.request_id || packet.run_id !== null || packet.reason !== 'EIGHT_AGENT_OPERATION_IN_FLIGHT_DO_NOT_RESUBMIT') return {packet,http_status:202,superseded_view,pending_error:'AGENT_FREEZE_PENDING_REQUEST_MISMATCH'};
      marker.owner_202_freeze = true; retainMarker();
      return {packet,http_status:202,superseded_view,pending_freeze:true};
    }
    if (path === AGENT_RUN_ENDPOINT && response.status === 202 && packet?.status === 'pending') {
      if (packet.request_id !== command.request_id) return {packet, http_status: response.status, superseded_view,pending_error: 'AGENT_RUN_PENDING_REQUEST_MISMATCH'};
      if (!/^mas-agent-run:sha256:[0-9a-f]{64}$/.test(packet.run_id ?? '')) return {packet, http_status: response.status, superseded_view,pending_error: 'AGENT_RUN_PENDING_EXACT_ID_REQUIRED'};
      marker.run_id = packet.run_id; marker.owner_202_run_id = true; retainMarker();
      return {packet, http_status: response.status, pending_start: true,superseded_view};
    }
    if (['cancel','resume'].includes(marker.operation)&&response.status===202&&packet?.status==='pending') {
      if(packet.request_id!==command.request_id||packet.run_id!==marker.run_id)return {packet,http_status:202,superseded_view,pending_error:'AGENT_RUN_ACTION_PENDING_IDENTITY_MISMATCH'};
      marker.owner_202_action=true;retainMarker();return {packet,http_status:202,pending_action:true,superseded_view};
    }
    return {packet, http_status: response.status,superseded_view};
  };
  const submitFrozenStart = async (expectedPreparation, originalView) => {
    sync();
    if (disposed || originalView !== viewIdentity() || reading || !selectedInstance(view, current).allowed || preparation?.fingerprint !== expectedPreparation.fingerprint) { error = {reason:'SELECTED_INSTANCE_CHANGED_BEFORE_START'}; needsAdoption = true; return null; }
    const input = adapter.getAgentRunInput();
    if (commandFingerprint(input) !== commandFingerprint(expectedPreparation.command)) { error = {reason:'FROZEN_INPUT_CHANGED_BEFORE_START'}; needsAdoption = true; return null; }
    const predecessor = state && canonical(state.command.freeze_ref.identity) === canonical(input?.freeze_ref?.identity) ? state.run_id : null;
    const command = buildAgentRunCommand(input, requestId(), predecessor);
    const response = await post(AGENT_RUN_ENDPOINT, command);
    if(response.superseded_view)return {status:'view_changed',run_id:response.packet?.run_id??null};
    if (response.pending_start) { uncertain = true; error = null; return {status: 'pending', run_id: response.packet.run_id, request_id: command.request_id}; }
    if (response.pending_error) { uncertain = true; error = {reason: response.pending_error, http_status: response.http_status, raw: response.packet}; return error; }
    const result = readRunResponse(response.packet, {command, httpStatus: response.http_status});
    if (result.status !== 'confirmed') { error = result; uncertain = writeUncertain(response); if (!uncertain) clearPending(); return result; }
    retainState(result.state); events = []; uncertain = false; error = null; clearPending(); explicitlyAdopted.add(preparation.fingerprint);
    await readRun(state.run_id, command); return result;
  };
  const readPendingFreeze = async ({continueIntent = false, next = null} = {}) => {
    let target = pendingFreezeTarget({requireOwner202:continueIntent});
    const intent = freezeIntent;
    // Old browser hints omitted the original preparation and command. Only a
    // read may reconcile their exact request/input against a genuine published
    // operation. Its canonical command comes from the Owner, never from a new
    // guessed write. Such a hint cannot acquire an automatic handoff intent.
    if (!target && !continueIntent && next && pendingOperation?.operation === 'freeze' && pendingOperation.path === AGENT_RUN_ENDPOINT + '/freeze') {
      const marker=pendingOperation, receipts=rows(next.raw?.freeze_operation_receipts).filter(item=>item?.request_id===marker.request_id);
      if (receipts.length === 1 && receipts[0].command?.expected_input_sha256 === marker.expected_input_sha256 && receipts[0].command?.wall_unique_id === selectedInstance(view,current).uid) {
        try { target={command:buildAgentFreezeCommand(receipts[0].command,marker.request_id),binding:validateFreezeBinding(next.freeze_binding,selectedInstance(view,current)),marker}; }
        catch { /* Missing or mismatched Owner binding remains unconfirmed. */ }
      }
    }
    if (!target) { if (pendingOperation?.operation === 'freeze') stopPendingRead({reason:'AGENT_FREEZE_PENDING_BINDING_UNCONFIRMED'}); render(); return null; }
    const originalView = viewIdentity();
    try {
      next ??= await readPreparation();
      if (disposed || pendingOperation !== target.marker || originalView !== viewIdentity()) return null;
      const ownerScope = {...target.binding.identity, component_id:current?.raw_owner?.component_instance_scope_id, path_id:'Path_A'};
      const result = await verifyFreezeOperation(next, target.command, target.binding, ownerScope);
      if (disposed || pendingOperation !== target.marker || originalView !== viewIdentity()) return null;
      if (result.status !== 'confirmed') { error = null; render(); return result; }
      const mayHandoff = continueIntent && intent !== null && freezeIntent === intent && intent.request_id === target.command.request_id && intent.view_fingerprint === originalView && !intent.start_submitted && !target.marker.read_stopped_reason;
      // Exact original operation proof may settle a read-only browser hint,
      // but only the still-live explicit intent can submit the following Start.
      freezeIntent = null; clearPending(); uncertain = false; error = null;
      adoptedFingerprint = next.fingerprint; needsAdoption = false; explicitlyAdopted.add(next.fingerprint);
      if (!mayHandoff) { render(); return {status:'confirmed_read_only'}; }
      intent.start_submitted = true; busy = true; render();
      try { return await submitFrozenStart(next, originalView); }
      finally { busy = false; render(); }
    } catch (failure) {
      if (!disposed && pendingOperation === target.marker && originalView === viewIdentity()) { needsAdoption = true; stopPendingRead({reason:failure.message??'FREEZE_OPERATION_READ_UNCONFIRMED'}); render(); }
      return null;
    }
  };
  const start = async () => {
    sync();
    if (!agentRunGate({selection: selectedInstance(view, current), preparation, busy, reading: reading || preparationReading, needsAdoption, uncertain}).allowed) return null;
    const originalView=viewIdentity();
    busy = true; error = null; render();
    try {
      const before = adoptedFingerprint, fresh = await readPreparation();
      if(disposed||originalView!==viewIdentity())return {status:'view_changed'};
      if (!['available', 'freeze_required'].includes(fresh.status) || fresh.fingerprint !== before) { if (fresh.fingerprint) needsAdoption = true; error = {reason: fresh.reason ?? 'MODEL_CONTEXT_ADOPTION_REQUIRED'}; return null; }
      if (fresh.status === 'freeze_required') {
        const freezeCommand = buildAgentFreezeCommand(fresh.freeze_command, requestId());
        freezeIntent = {request_id:freezeCommand.request_id,view_fingerprint:originalView,binding:copyJson(fresh.freeze_binding??null),source_fingerprint:fresh.fingerprint,start_submitted:false};
        const frozen = await post(AGENT_RUN_ENDPOINT + '/freeze', freezeCommand);
        if(frozen.superseded_view)return {status:'view_changed',operation:'freeze'};
        if (frozen.pending_freeze) {
          uncertain = true;
          if (!freezeIntent || pendingOperation?.read_stopped_reason) return {status:'handoff_stopped',operation:'freeze'};
          if (!pendingFreezeTarget()) { stopPendingRead({reason:'AGENT_FREEZE_PENDING_BINDING_UNCONFIRMED'}); return null; }
          error = null; return {status:'pending',operation:'freeze',request_id:freezeCommand.request_id};
        }
        if (frozen.pending_error) { uncertain = true; stopPendingRead({reason:frozen.pending_error,http_status:frozen.http_status}); return null; }
        let freezeReceipt;
        try { freezeReceipt = verifyFreezeResponse(frozen.packet, freezeCommand, frozen.http_status); }
        catch (failure) { freezeIntent = null; error = {reason: failure.message, http_status: frozen.http_status, raw: frozen.packet}; uncertain = writeUncertain(frozen); if (!uncertain) clearPending(); return null; }
        if (!freezeIntent) return {status:'handoff_stopped',operation:'freeze'};
        freezeIntent = null;
        clearPending();
        sync();
        const next = await adapter.read(); observePreparation(next);
        if(disposed||originalView!==viewIdentity())return {status:'view_changed',operation:'freeze'};
        if (next.status !== 'available' || next.preparation_sha256 !== freezeCommand.expected_preparation_sha256 || next.input_sha256 !== freezeCommand.expected_input_sha256 || canonical(next.command.freeze_ref) !== canonical(freezeReceipt.freeze_ref) || fresh.freeze_binding && canonical(next.freeze_binding) !== canonical(fresh.freeze_binding)) {
          needsAdoption = true; error = {reason: 'FROZEN_INPUT_CHANGED_BEFORE_START'}; return null;
        }
        // The freeze transition belongs to this one explicit start intent. A
        // changed source preparation above still requires a separate adoption.
        adoptedFingerprint = next.fingerprint; needsAdoption = false; explicitlyAdopted.add(next.fingerprint);
      }
      return await submitFrozenStart(preparation, originalView);
    } catch (failure) { freezeIntent = null; if(!disposed&&originalView===viewIdentity()){error = {reason: failure.message ?? 'AGENT_RUN_COMMAND_RESPONSE_UNCONFIRMED'}; uncertain = awaitingWriteResponse;}return null; }
    finally { busy = false; render(); }
  };
  const action = async operation => {
    const model = agentRunViewModel(state);
    if (busy || uncertain || !state || (operation === 'resume' ? !model.can_resume : !model.can_cancel)) return null;
    const originalView=viewIdentity();
    busy = true; error = null; render();
    try {
      const response = await post(AGENT_RUN_ENDPOINT + '/' + state.run_id + '/' + operation, {request_id: requestId()});
      if(response.superseded_view)return {status:'view_changed',operation};
      if(response.pending_action){uncertain=true;error=null;return {status:'pending',operation,run_id:pendingOperation.run_id};}
      if(response.pending_error){uncertain=true;error={reason:response.pending_error,http_status:202};return error;}
      const result = readRunResponse(response.packet, {runId: state.run_id, command: state.command, minimumRevision: state.revision, httpStatus: response.http_status});
      if (result.status === 'confirmed') { retainState(result.state); uncertain = false; error = null; clearPending(); await readRun(); }
      else { error = result; uncertain = writeUncertain(response); if (!uncertain) clearPending(); }
      return result;
    } catch { if(!disposed&&originalView===viewIdentity()){error = {reason: 'AGENT_RUN_ACTION_RESPONSE_UNCONFIRMED'}; uncertain = awaitingWriteResponse;}return null; }
    finally { busy = false; render(); }
  };
  const adopt = () => {
    if (busy || reading || preparationReading || !preparation?.fingerprint) return false;
    if (pendingOperation?.operation === 'freeze') freezeIntent=null;
    adoptedFingerprint = preparation.fingerprint; explicitlyAdopted.add(preparation.fingerprint); needsAdoption = false; adoptionCount += 1; error = null; render(); return true;
  };
  const read = async ({explicit = false} = {}) => {
    freezeIntent = null; // An explicit read never continues a business intent.
    sync(); await readPreparation(); loadPending();
    if (pendingOperation?.operation === 'freeze') { await readPendingFreeze({next:preparation}); render(); return state; }
    const pending = pendingStartTarget(), pendingStart = pendingOperation?.operation === 'start';
    let id = pending?.run_id ?? (pendingStart ? null : startDispositionRead?.disposition.run_id ?? state?.run_id ?? runId);
    if (!id && !pendingStart) { try { const key = storedKey(); if (storage && key) id = storage.getItem(key); } catch { /* Read remains available without browser storage. */ } }
    if (id && (explicit || !pendingOperation?.read_stopped_reason)) await readRun(id, pending?.command ?? null); render(); return state;
  };
  const update = (nextView, nextCurrent, options = {}) => {
    const previous = viewIdentity(), wasReading = reading;
    view = nextView; current = nextCurrent; reading = options.reading ?? false; adapter.update(view, current);
    if(previous!==viewIdentity()){freezeIntent=null;readSequence+=1;pendingOperation=null;pendingStorageKey=null;uncertain=false;error=null;startDispositionRead=null;dispositionReadPaused=false;}
    render();
    if (!busy && !reading && (wasReading || previous !== viewIdentity() || preparation === null)) void readPreparation();
  };
  const connect = async id => { if (busy) return null; freezeIntent=null; return readRun(id, null); };
  const cancel = async () => {
    if (pendingOperation?.operation === 'freeze') { stopPendingRead({reason:'AGENT_FREEZE_LOCAL_WAIT_CANCELLED'}); uncertain=true; render(); return {status:'local_wait_cancelled',owner_operation_cancelled:false}; }
    return action('cancel');
  };
  function syncPolling() {
    const pending = pendingStartTarget();
    const freeze = pendingFreezeTarget();
    const shouldPoll = !disposed && !dispositionReadPaused && !pendingOperation?.read_stopped_reason && (freeze !== null || pending !== null || !pendingOperation && activeTask(state) && state.run_id !== settledPendingStartId);
    if (!shouldPoll && timer !== null) { if (typeof unschedule === 'function') unschedule(timer); timer = null; }
    if (shouldPoll && timer === null && typeof schedule === 'function' && pollIntervalMs > 0) {
      timer = schedule(async () => {
        if (busy || disposed || pollingRead) return;
        pollingRead = true;
        try { const target = pendingStartTarget(); if (pendingFreezeTarget() && !pendingOperation?.read_stopped_reason) await readPendingFreeze({continueIntent:true}); else if (target && !pendingOperation?.read_stopped_reason) await readRun(target.run_id, target.command); else if (!pendingOperation && activeTask(state) && state.run_id !== settledPendingStartId) await readRun(); }
        finally { pollingRead = false; }
      }, pollIntervalMs);
      timer?.unref?.();
    }
  }
  const bind = (id, callback,type='click') => { const node = doc.getElementById(id); const handler = () => void callback(); node.addEventListener(type, handler); listeners.push([node,type,handler]); };
  bind('autonomous-run',()=>{const next=primaryDescriptor();if(focusedPrimary&&focusedPrimary.key!==next.key){render();return null;}return next.allowed?(next.kind==='resume'?action('resume'):start()):null;});
  bind('autonomous-run',()=>{focusedPrimary=presentedPrimary;},'focus');bind('autonomous-run',()=>{focusedPrimary=null;render();},'blur');
  bind('agent-run-adopt', adopt); bind('agent-run-refresh', () => read({explicit:true})); bind('agent-run-resume', () => action('resume')); bind('agent-run-cancel', cancel); bind('agent-run-connect', () => connect(doc.getElementById('agent-run-id').value));
  render();
  const ready = read();
  return {start, run: start, read:()=>read({explicit:true}), connect, adopt, resume: () => action('resume'), cancel, update, ready, getState: () => state, getResult: () => state, getPreparation: () => preparation, getAgentRunInput: adapter.getAgentRunInput, getHistory: () => [...histories.values()],getEvents:()=>copyJson(events), dispose: () => { freezeIntent=null; disposed = true; readSequence += 1; adapter.invalidatePendingRead(); if (timer !== null && typeof unschedule === 'function') unschedule(timer); for (const [node,type,handler] of listeners) node.removeEventListener(type, handler); }};
}
