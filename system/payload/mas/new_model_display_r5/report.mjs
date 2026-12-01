import {assessmentRoster, fixedTwoDisplay, COMPONENT_LABELS, shown, statusLabel, unitLabel} from './assessment-view.mjs';
import {scenarioCanonical} from './project-scenario.mjs';
import {mountReportOverview,renderComparison} from './report-visuals.mjs';

const readOptions = {cache: 'no-store', credentials: 'same-origin', redirect: 'error'};
const runIdentity = /^mas-optimization-run:sha256:[a-f0-9]{64}$/;
const reportSchema = 'mas-saved-component-report/1.0';

export function reportRunMatches(run, view, instanceId) {
  const ref = view?.accepted_model_ref;
  return Boolean(ref?.input_sha256 && instanceId && runIdentity.test(run?.run_id ?? '')
    && run.fixture_only === false && run.component_instance_id === instanceId
    && scenarioCanonical(run.original_command?.accepted_model_ref) === scenarioCanonical(ref));
}

export function reportScenarioMatches(scenario, component) {
  const baseline = scenario?.baseline_result_ref;
  if (component?.metrics?.ECO?.total?.status !== 'available' || !baseline?.result_id
      || !/^[a-f0-9]{64}$/.test(baseline.sha256 ?? '')) return false;
  return [component?.saved_domain_results?.ECO, component?.lifecycle_eco?.result_ref].some(ref =>
    ref?.result_id === baseline.result_id && (ref.result_sha256 ?? ref.sha256) === baseline.sha256);
}

function amountLabel(amount) {
  if (!amount?.display_value || amount.display_value === 'Unknown') return 'Unknown';
  return [fixedTwoDisplay(amount.display_value), unitLabel(amount.unit)].filter(Boolean).join(' ');
}

function gapLabel(code, slots) {
  const [reason, first, second, third] = code.split(':');
  if (reason === 'LCC_QUALIFIED_SERVICE_MISSING') {
    const slot = slots.find(item => item.slot_id === second)?.display_name ?? second;
    return `${first === 'terminal' ? 'End of life' : 'Replacement'} · ${slot} · ${third}`;
  }
  if (reason === 'LCC_REQUIRED_COST_INPUT_MISSING') return `Missing cost input · ${first}`;
  return code.replaceAll('_',' ').replaceAll(':',' · ').toLowerCase();
}

function basisRates(definition) {
  const rates = [
    ['annual_growth_rate_lexeme', 'price growth'],
    ['annual_discount_rate_lexeme', 'discount'],
    ['annual_maintenance_fraction_lexeme', 'maintenance'],
  ];
  return rates.flatMap(([field, label]) => {
    const rate = definition?.[field];
    return rate == null ? [] : [`${label} ${new Intl.NumberFormat('en', {
      style: 'percent', maximumFractionDigits: 4,
    }).format(Number(rate))}/year`];
  }).join(', ');
}

export function mountResultsReport(document, {loadDetail, fetchReport = fetch, fixture = false}) {

  const $ = id => document.getElementById(id);
  const picker = $('report-component'), search = $('report-search'), readButton = $('report-read-searches');
  const scenarioButton = $('report-read-scenarios');
  const analysis = $('report-analysis'), scenarios = $('report-scenarios'), saved = $('report-source-data');
  const status = $('report-status');
  const node = (tag, content, cls) => {
    const element = document.createElement(tag);
    if (content !== undefined) element.textContent = content;
    if (cls) element.className = cls;
    return element;
  };
  function evidence(container, title, value) {
    const detail = node('details'), pre = node('pre');
    detail.append(node('summary', title), pre);
    detail.addEventListener('toggle', () => {
      if (detail.open && !pre.textContent) pre.textContent = JSON.stringify(value, null, 2);
    });
    container.append(detail);
  }

  let view = null, project = null, binding = '', visible = false, rows = [], selected = '';
  let detail = null, detailKey = '', detailRead = 0, resultsRead = null;
  let directory = null, selectedRun = '', run = null;
  let recordedScenarios = null, scenarioRead = null, scenarioNotice = '';
  let overviewData=null,overviewKey='',overviewRead=null;
  const overviewHost=$('report-overview');
  const overview=mountReportOverview(document,overviewHost,id=>{picker.value=id;picker.dispatchEvent(new Event('change'));});
  function displayScope(){
    $('report-page').classList.toggle('report-building-overview',!selected);
    overviewHost.hidden=Boolean(selected);
    for(const id of ['report-analysis','report-readiness','report-source-data'])$(id).closest('.report-section').hidden=!selected;
    $('report-scenario-details').hidden=!selected;
    if(!selected)$('report-tradeoff-section').hidden=true;
    search.parentElement.hidden=!selected;readButton.hidden=!selected;
  }
  async function readOverview(){
    const key=JSON.stringify([view?.accepted_model_ref,view?.publication_version,rows.map(row=>row.detail_ref?.sha256)]);
    if(key===overviewKey||!view?.accepted_model_ref)return;
    overviewKey=key;overviewRead?.abort();const controller=new AbortController();overviewRead=controller;
    try{
      const response=await fetchReport('/api/assessment/report/overview',{...readOptions,signal:controller.signal});
      if(!response.ok)throw Error('Saved building overview could not be read.');
      const value=await response.json();if(controller.signal.aborted)return;
      if(value.schema_version!=='mas-report-overview/1.0'||value.read_starts_calculation!==false||scenarioCanonical(value.accepted_model_ref)!==scenarioCanonical(view.accepted_model_ref))throw Error('Building overview belongs to a different snapshot.');
      overviewData=value;overview.update(value,(directory?.runs??[]).filter(row=>reportRunMatches(row,view,row.component_instance_id)));
    }catch(error){if(!controller.signal.aborted){overviewKey='';overviewHost.replaceChildren(node('p',error.message,'inline-status'));}}
  }

  function renderSources() {
    saved.replaceChildren();
    const current = detail;
    renderReadiness();
    for (const conflict of current?.input_conflicts ?? []) {
      const section = node('section', undefined, 'report-source-row');
      section.append(node('h3', 'Glazing declaration conflicts with the assigned material'));
      section.append(node('p', `Declaration: ${conflict.declared.permanent_id} · ${conflict.declared.record_version}. Assigned material: ${conflict.bound_material.permanent_id} · ${conflict.bound_material.record_version}.`));
      section.append(node('p', conflict.action));
      saved.append(section);
    }
    if (current?.execution_summary) {
      const section = node('section', undefined, 'report-source-row');
      section.append(node('h3', 'Calculation and coverage'));
      for (const [domain, entry] of Object.entries(current.execution_summary.domains)) {
        section.append(node('p', `${domain}: ${entry.has_saved_result ? 'saved result' : 'no saved result'} · ${entry.complete_total_available ? 'complete total available' : 'complete total unavailable'}`));
      }
      saved.append(section);
    }
    if (current?.agent_collaboration) {
      const activity = node('details');
      activity.append(node('summary', 'Agent decisions and handoffs'));
      const list = node('ul');
      for (const role of current.agent_collaboration.roles) {
        list.append(node('li', `${role.label}: ${statusLabel(role.task_status)} · ${role.decision ?? 'pending'}${role.reason ? ' · ' + role.reason : ''}`));
      }
      activity.append(list);
      evidence(activity, 'Saved decision references', current.agent_collaboration);
      saved.append(activity);
    }
    if (!current || !Object.keys(current.saved_domain_results ?? {}).length && !current.saved_result) {
      saved.append(node('p', 'No saved assessment result for this component.', 'muted'));
      return;
    }
    for (const [domain, title] of [['ENV', '50-year embodied GWP'], ['ECO', '50-year lifecycle cost']]) {
      const metric = current.metrics?.[domain];
      const reportItem = current.explanation?.items?.find(item => item.display_name?.startsWith(domain + ' '));
      const total = metric?.total, subtotal = metric?.known_subtotal;
      const gaps = [...new Set([...(reportItem?.missing_fields ?? []).map(gap => gap.reason ?? gap.field),
        ...(total?.reason_codes ?? []), ...(metric?.reason_codes ?? [])].filter(Boolean))];
      const row = node('section', undefined, 'report-source-row');
      row.append(node('h3', title));
      if (total?.status === 'available') row.append(node('p', `${shown(total)} ${unitLabel(total.unit)}`, 'report-source-number'));
      else if (subtotal?.status === 'available') {
        row.append(node('p', `Known subtotal ${shown(subtotal)} ${unitLabel(subtotal.unit)}`, 'report-source-number'));
        row.append(node('p', 'Complete total unavailable', 'muted'));
      } else row.append(node('p', statusLabel(reportItem?.status ?? metric?.status ?? 'unknown'), 'muted'));
      if (gaps.length) {
        const list = node('ul', undefined, 'report-gaps');
        for (const gap of gaps) {
          const line = node('li', gapLabel(gap, view?.catalogue?.material_slots ?? []));
          line.title = gap;
          list.append(line);
        }
        const details = node('details');
        details.append(node('summary', `${gaps.length} evidence ${gaps.length === 1 ? 'gap' : 'gaps'}`), list);
        row.append(details);
      }
      const sources = reportItem?.source_evidence ?? metric?.source_evidence ?? [];
      const refs = reportItem?.result_refs ?? metric?.result_refs ?? current.saved_domain_results?.[domain];
      if (sources.length || refs) evidence(row, 'Sources and result references', {sources, result_references: refs});
      saved.append(row);
    }
  }

  function renderReadiness() {
    const target=$('report-readiness');target.replaceChildren();
    const organized=detail?.result_organization;
    if(!organized){target.append(node('p','No saved evidence for this component.','muted'));return;}
    const issues=[];
    for(const domain of organized.domains??[]){
      if(domain.status!=='available')issues.push(domain.effect);
      for(const code of domain.gap_codes??[])issues.push(gapLabel(code,view?.catalogue?.material_slots??[]));
    }
    const social=organized.soc_coverage;
    for(const row of social?.dimensions??[]){
      if(!row.source_declaration_count)issues.push(`No ${row.dimension} evidence is available.`);
      if(row.conflicting_declaration_count)issues.push(`${row.dimension}: conflicting declarations require review.`);
    }
    const unique=[...new Set(issues.filter(Boolean))],list=node('ul',undefined,'report-limit-list');
    for(const issue of unique.slice(0,3))list.append(node('li',issue));target.append(list);
    if(unique.length>3){const extra=node('details'),more=node('ul');extra.append(node('summary',`${unique.length-3} further conditions`),more);for(const issue of unique.slice(3))more.append(node('li',issue));target.append(extra);}
    if(!unique.length)target.append(node('p','No blocking evidence gaps are recorded.'));
    evidence(target,'Source facts and applicability',{SOC:detail.SOC,coverage:social,quality:organized.quality,limitations:organized.limitations});
  }

  function renderScenarios() {
    scenarios.replaceChildren();
    scenarioButton.disabled = !selected || Boolean(scenarioRead);
    if (!selected) return;
    const scoped = Boolean(view && project?.project_id === view.project_id
      && project?.assessment_session_id === view.assessment_session_id);
    const profiles = scoped ? project.assessment_scenario_options?.economic_profiles ?? [] : [];
    const adopted=profiles.find(profile=>scenarioCanonical(profile.profile_ref)===scenarioCanonical(project?.assessment_scenario?.economic_profile_ref));
    scenarios.append(node('p',adopted?basisRates(adopted.definition)+' · Net costs':'No saved economic profile.','report-economic-summary'));
    const matching = recordedScenarios?.filter(row => reportScenarioMatches(row, detail)) ?? [];
    if (scenarioNotice) scenarios.append(node('p', scenarioNotice, 'muted'));
    else if (recordedScenarios && !matching.length) scenarios.append(node('p', 'No saved rate comparison matches this component’s lifecycle cost result.', 'muted'));
    for (const row of matching) {
      const group = node('div', undefined, 'report-finding');
      const comparison = row.comparison;
      group.append(node('h3', profiles.find(profile => profile.profile_ref.profile_id === row.scenario_id)?.label ?? row.scenario_id),
        node('p', `Saved baseline ${amountLabel(comparison.baseline_LCC)} · Scenario ${amountLabel(comparison.scenario_LCC)} · Change ${amountLabel(comparison.difference)}`),
        node('p', basisRates(row.assumptions), 'muted'));
      evidence(group, 'Scenario basis and result references', row);
      scenarios.append(group);
    }
  }

  async function readScenarios() {
    if (scenarioButton.disabled) return;
    const controller = new AbortController();
    scenarioRead = controller;
    scenarioNotice = 'Reading saved comparisons…';
    renderScenarios();
    try {
      const response = await fetchReport('/api/material-pipeline/lifecycle-cost/results', {...readOptions, signal: controller.signal});
      if (!response.ok) throw Error(response.status === 404 ?
        'The installed project does not expose saved economic scenario results.' : 'Saved scenario comparisons could not be read.');
      const value = await response.json();
      if (controller.signal.aborted) return;
      if (value.schema_version !== 'mas-lcc-results-read/1.0' || !Array.isArray(value.report_scenarios)) {
        throw Error('Saved scenario comparisons are unavailable in this response.');
      }
      recordedScenarios = value.report_scenarios;
      scenarioNotice = '';
    } catch (error) {
      if (!controller.signal.aborted) { recordedScenarios = null; scenarioNotice = error.message; }
    } finally {
      if (scenarioRead === controller) { scenarioRead = null; if (visible) renderScenarios(); }
    }
  }

  function renderAnalysis() {
    analysis.replaceChildren();const tradeoffHost=$('report-tradeoffs');tradeoffHost.replaceChildren();$('report-tradeoff-section').hidden=true;if(!selected)return;
    const comparison=run?.component_report;
    if(comparison&&run&&comparison.revision===run.revision&&comparison.checkpoint_record_sha256===run.checkpoint_record_sha256
       &&renderComparison(document,analysis,run,{historical:!reportRunMatches(run,view,selected),tradeoffHost})){
      $('report-tradeoff-section').hidden=false;
      evidence(analysis,'Comparison sources',{run_id:run.run_id,checkpoint_record_sha256:run.checkpoint_record_sha256,comparison,records:run.pareto_candidates});return;
    }
    const empty=node('div',undefined,'report-empty'),link=node('button','Open Optimization');link.type='button';link.dataset.page='optimization';
    empty.append(node('p','No comparable alternatives saved for this component.'),link);analysis.append(empty);
    const slots=detail?.slots??[];
    if(slots.length){const composition=node('details'),list=node('ul');composition.append(node('summary','Current material composition'),list);for(const slot of slots)list.append(node('li',`${slot.display_name??slot.slot_id}: ${slot.material_id??'No material bound'}`));analysis.append(composition);}
  }

  function selectComponent(value) {
    const sameComponent = selected === value;
    selected = value;displayScope();
    const row = rows.find(candidate => candidate.instance_id === selected);
    const key = row?.detail_ref?.sha256 ?? '';
    if(sameComponent&&key&&key===detailKey&&detail?.instance_id===row?.instance_id)return;
    if (key !== detailKey || !key && detail?.instance_id !== row?.instance_id) {
      const token = ++detailRead;
      detailKey = key;
      detail = row ?? null;
      if (key) void loadDetail(view, row).then(packet => {
        if (token !== detailRead || !visible) return;
        detail = packet.component;
        renderSources(); renderScenarios();renderAnalysis();
      }, error => {
        if (token === detailRead && visible) status.textContent = error.message;
      });
    }
    renderSources(); renderScenarios();renderAnalysis();
  }

  const savedRuns=()=> (directory?.runs??[]).filter(row=>row.component_instance_id===selected&&runIdentity.test(row.run_id)||row.details_loaded===false&&runIdentity.test(row.run_id));

  function populateSearches() {
    const options = savedRuns();
    const keep = options.some(row => row.run_id === selectedRun);
    if (!keep) { selectedRun = ''; run = null; }
    search.replaceChildren(node('option', 'Choose a saved search'));
    search.firstElementChild.value = '';
    for (const row of options) {
      const order = directory.runs.indexOf(row) + 1;
      const label = row.details_loaded === false ? `Archived search ${order}` : `Search ${String(order).padStart(2, '0')} · ${statusLabel(row.status)}${reportRunMatches(row,view,selected)?'':' · Historical snapshot'}`;
      const option = node('option', label); option.value = row.run_id; search.append(option);
    }
    search.disabled = !options.length || !selected;
    search.value = selectedRun;
    renderAnalysis();
  }

  async function readSearches(requestedRun = selectedRun) {
    if (!visible || !selected || !view?.accepted_model_ref) return;
    resultsRead?.abort();
    const controller = new AbortController();
    resultsRead = controller;
    const read = async url => {
      const response = await fetchReport(url, {...readOptions, signal: controller.signal});
      if (!response.ok) throw Error('The original saved search is unavailable.');
      if (response.status === 202) throw Error('The saved search is being read. Select Read saved searches to check its status.');
      return response.json();
    };
    readButton.disabled = true;
    status.textContent = 'Reading saved search results…';
    try {
      const result = await read('/api/optimization-runs');
      if (controller.signal.aborted) return;
      if (result.read_starts_calculation !== false || !Array.isArray(result.runs)
          || scenarioCanonical(result.capabilities?.accepted_model_ref) !== scenarioCanonical(view.accepted_model_ref)) {
        directory = null; populateSearches();
        status.textContent = 'Saved searches belong to a different model snapshot.';
        return;
      }
      directory = result;if(overviewData)overview.update(overviewData,result.runs.filter(row=>reportRunMatches(row,view,row.component_instance_id)));
      const offered = savedRuns();
      selectedRun = offered.find(row => row.run_id === requestedRun)?.run_id
        ?? offered.find(row => reportRunMatches(row,view,selected))?.run_id ?? '';
      run = null;
      populateSearches();
      if (!selectedRun) { status.textContent = offered.length ? 'Choose an archived search.' : 'No saved search for this component.'; return; }
      const detailRun = await read('/api/optimization-runs/' + encodeURIComponent(selectedRun) + '/report');
      if (controller.signal.aborted) return;
      if (detailRun.schema_version !== 'mas-component-report-view/1.0' || detailRun.read_starts_calculation !== false
          || detailRun.fixture_only!==false || detailRun.component_instance_id!==selected || detailRun.run_id !== selectedRun) {
        status.textContent = 'This saved search belongs to a different component or snapshot.';
        return;
      }
      run = detailRun;
      status.textContent = reportRunMatches(run,view,selected)?'':'Historical search · original frozen snapshot';
      renderAnalysis();
    } catch (error) {
      if (!controller.signal.aborted) status.textContent = error.message;
    } finally {
      if (resultsRead === controller) { resultsRead = null; readButton.disabled = !selected; }
    }
  }

  picker.addEventListener('change', () => {
    resultsRead?.abort(); run = null; selectedRun = '';
    selectComponent(picker.value);if(!picker.value)void readOverview();
    populateSearches();
    void readSearches();
  });
  search.addEventListener('change', () => void readSearches(search.value));
  readButton.addEventListener('click', () => void readSearches());
  scenarioButton.addEventListener('click', () => void readScenarios());

  return {
    show(next, preferred = '') {
      const after = next?.accepted_model_ref ? scenarioCanonical(next.accepted_model_ref) : '';
      const changed = binding !== after;
      const entering = !visible;
      visible = true;
      binding = after;
      if (!after || changed) {
        resultsRead?.abort(); ++detailRead; detailKey = ''; detail = null;
        scenarioRead?.abort(); scenarioRead = null; recordedScenarios = null; scenarioNotice = '';
        directory = null; selectedRun = ''; run = null; selected = '';
        status.textContent = after ? '' : 'Connect a model or open a saved snapshot to view its report.';
      }
      if (view !== next || changed || entering) {
        view = next;
        const nextRows = after ? assessmentRoster(next).scientific : [];
        const rosterChanged = nextRows.length !== rows.length || nextRows.some((row, index) =>
          row.instance_id !== rows[index].instance_id || row.display_name !== rows[index].display_name);
        rows = nextRows;
        if (rosterChanged || changed || entering) {
          picker.replaceChildren(node('option', 'Whole building'));
          picker.firstElementChild.value = '';
          for (const category of new Set(rows.map(row => row.component_id))) {
            const group = node('optgroup');
            group.label = COMPONENT_LABELS[category] ?? category;
            for (const row of rows.filter(item => item.component_id === category)) {
              const option = node('option', row.display_name ?? group.label);
              option.value = row.instance_id; group.append(option);
            }
            picker.append(group);
          }
        }
      }
      const use = [preferred, selected].find(id => rows.some(row => row.instance_id === id))
        ?? '';
      const changedComponent = use !== selected;
      if (changedComponent) { resultsRead?.abort(); selectedRun = ''; run = null; }
      picker.value = use; picker.disabled = !rows.length;
      selectComponent(use);if(!use)void readOverview();
      readButton.disabled = !use || Boolean(resultsRead);
      if (entering || changed || changedComponent) populateSearches();
      if (use && (entering || changed || changedComponent)) void readSearches();
    },
    hide() {
      visible = false; ++detailRead; detailKey = ''; resultsRead?.abort();overviewRead?.abort();overviewKey='';
      if (scenarioRead) { scenarioRead.abort(); scenarioRead = null; scenarioNotice = ''; }
    },
    setProject(value) { project = value; if (visible) renderScenarios(); },
  };
}
