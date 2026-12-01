/** Charts consume the original Owner projection. Reading or selecting never runs a search. */
import {fixedTwoDisplay,markerPercent} from './assessment-view.mjs';
const numeric=value=>typeof value==='number'&&Number.isFinite(value);
const fixed=value=>value===null||value===undefined||!Number.isFinite(Number(value))?'Unavailable':fixedTwoDisplay(Number(value).toFixed(2));
const objectivePair=value=>Array.isArray(value)&&value.length===2&&value.every(numeric);
const BE_AXES=['50-year GWP (kg CO₂ eq/m² BE)','Initial installation net cost (€/m² BE)'];
const BE_UNITS=['kg CO₂ eq/m² BE','€/m² BE'];
function axisNumber(value){
 if(value!==0&&(Math.abs(value)<0.01||Math.abs(value)>=1e6))return value.toExponential(1);
 return fixed(value);
}
function bounds(values){
 const minimum=Math.min(...values),maximum=Math.max(...values);
 const padding=(maximum-minimum||Math.abs(minimum)||1)*0.08;
 return [minimum-padding,maximum+padding];
}
export function terminationSummary(budget){
 const limits=[['generations','generations'],['distinct_evaluations','distinct combinations'],['proposal_attempts','proposals']]
  .map(([key,label])=>[budget?.[key]??(key==='distinct_evaluations'?budget?.distinct_combinations:null),label]);
 return limits.every(([value])=>Number.isSafeInteger(value)&&value>0)
  ?`Stops at the first limit: ${limits.map(([value,label])=>`${value.toLocaleString('en')} ${label}`).join(', ')}. Also stops when no further proposals are available.`
  :'Read the saved search to see its stopping limits.';
}
export function savedBaselineDisplay(baseline,field){
 const value=baseline?.display_values?.[field];
 return baseline?.basis==='saved_accepted_model_quantities'&&typeof value==='string'&&/^-?\d+\.\d{2}$/.test(value)?fixedTwoDisplay(value):'Unavailable';
}
export function mergeProgress(previous,delta){
 if(delta?.schema_version!=='mas-optimization-progress/1.0'||!Array.isArray(delta.points))throw Error('Search progress is unavailable.');
 const same=previous?.run_id===delta.run_id&&previous?.input_sha256===delta.input_sha256;
 if(same&&(delta.revision<previous.revision||delta.revision===previous.revision&&delta.partial_batch_count<previous.partial_batch_count))return previous;
 const old=same&&!delta.reset?previous.points:[];
 if(!Number.isSafeInteger(delta.offset)||delta.offset<0||delta.offset>old.length)throw Error('Search progress cursor changed. Read the saved search again.');
 if(delta.offset+delta.points.length!==delta.point_count)throw Error('Search progress cursor does not cover its saved points.');
 const points=new Map(old.map(row=>[row.candidate_key,row]));
 const prior=new Map((same?previous.points:[]).map(row=>[row.candidate_key,row]));
 for(const row of delta.points){
  if(typeof row.candidate_key!=='string'||!objectivePair(row.objectives)||
     row.objectives_per_m2_be!=null&&!objectivePair(row.objectives_per_m2_be))throw Error('A saved search point has invalid objectives.');
  const before=points.get(row.candidate_key)??prior.get(row.candidate_key);
  if(before&&JSON.stringify(before)!==JSON.stringify(row))throw Error('A saved candidate changed under the same identity.');
  points.set(row.candidate_key,row);
 }
 if(points.size!==delta.point_count)throw Error('Saved search point count does not match its cursor.');
 return {...delta,points:[...points.values()]};
}
export function displayState(status){
 if(['running','queued','pause_requested','cancel_requested'].includes(status))return {kind:'active',label:status.replaceAll('_',' ')};
 if(['budget_exhausted','proposal_space_exhausted','completed'].includes(status))return {kind:'complete',label:status==='budget_exhausted'?'Completed · budget reached':status==='proposal_space_exhausted'?'Completed · proposal space exhausted':'Completed'};
 if(status==='failed')return {kind:'failed',label:'Failed'};
 if(status==='cancelled')return {kind:'paused',label:'Ended · saved alternatives'};
 if(!status)return {kind:'idle',label:'Not started'};
 return {kind:'paused',label:status.replaceAll('_',' ')};
}
export function outcomeText(outcome){
 if(!outcome?.reason_code)return '';
 if(outcome.reason_code==='OPTIMIZATION_USER_STOP_AT_CANDIDATE_BOUNDARY'&&outcome.owner_disposition==='failed')return '';
 const descriptions={RAW_BYTE_LIMIT:'Candidate preparation exceeded the memory budget.',OWNER_BATCH_RESPONSE_UNKNOWN:'The original batch response could not be confirmed.'};
 const reason=descriptions[outcome.reason_code]??String(outcome.reason_code).replaceAll('_',' ').toLowerCase();
 if(outcome.owner_disposition==='not_claimed')return `${reason} This batch was not executed. Review the inputs before starting a successor search.`;
 if(outcome.owner_disposition==='unknown')return `${reason} Keep the saved results and read the original outcome; do not submit this batch again.`;
 if(outcome.owner_disposition==='failed')return `${reason} Completed candidate results remain saved; the remaining candidates were not completed.`;
 return reason;
}
export function mountOptimizationCharts(root,{showState=true}={}){
 const node=(tag,text,cls)=>{const n=document.createElement(tag);if(text!==undefined)n.textContent=text;if(cls)n.className=cls;return n;};
 const svgNode=(tag,attrs={},text)=>{const n=document.createElementNS('http://www.w3.org/2000/svg',tag);for(const[k,v]of Object.entries(attrs))n.setAttribute(k,String(v));if(text!==undefined)n.textContent=text;return n;};
 const plot=(label)=>{const svg=svgNode('svg',{viewBox:'0 0 640 328',role:'group','aria-label':label});svg.append(svgNode('title',{},label));return svg;};
 const section=(title)=>{const n=node('section',undefined,'optimizer-chart-panel workspace-module');n.setAttribute('aria-label',title);n.append(node('h3',title));return n;};
 root.className='optimizer-live-charts';
 const status=node('div',undefined,'optimizer-live-status'),lamp=node('span',undefined,'optimizer-state-dot'),stateText=node('strong'),connection=node('span','Connecting','optimizer-hint'),counts=node('p'),outcome=node('p',undefined,'optimizer-status'),budget=node('progress'),budgetText=node('span',undefined,'optimizer-hint');
 status.setAttribute('role','status');status.setAttribute('aria-live','polite');lamp.setAttribute('aria-hidden','true');budget.max=1;budget.setAttribute('aria-label','Evaluation budget used');
 if(showState)status.append(lamp,stateText);
 else status.classList.add('optimizer-budget-strip');
 status.append(connection,counts,outcome,budget,budgetText);
 const plots=node('div',undefined,'optimizer-live-layout row-deck row-cards'),diagnostics=node('div',undefined,'optimizer-diagnostics-layout'),scatter=section('Carbon and initial cost'),comparison=section('Selected alternative'),gwpTrend=section('GWP convergence'),costTrend=section('Installation cost convergence');
 scatter.className+=' optimizer-scatter-panel';comparison.className+=' optimizer-comparison-panel';
 const effectiveness=node('details',undefined,'workspace-module optimizer-chart-panel optimizer-effectiveness-panel');
 effectiveness.append(node('summary','Search effectiveness'));
 const cloud=plot('50-year GWP and initial installation net cost per m² BE'),pointLayer=svgNode('g'),axes=svgNode('g');
 cloud.append(axes,pointLayer);
 const empty=node('p','No search results yet.','optimizer-empty');
 empty.setAttribute('role','status');
 const legend=node('p','● Evaluated   ◆ Pareto   ◉ Objective minimum','optimizer-chart-legend');
 scatter.append(cloud,legend);
 const picker=node('select'),minima=node('div',undefined,'optimizer-objective-minima'),compareBody=node('div',undefined,'optimizer-comparison-body');
 picker.setAttribute('aria-label','Select a completed alternative');comparison.append(picker,minima,compareBody);
 const bars=node('div',undefined,'optimizer-effectiveness'),reasons=node('details'),reasonList=node('ul');reasons.append(node('summary','Rejection reasons'),reasonList);effectiveness.append(bars,reasons);
 const curvePanels=[gwpTrend,costTrend].map(panel=>{const body=node('div',undefined,'optimizer-convergence');panel.append(body);return body;});
 plots.append(scatter,comparison);diagnostics.append(gwpTrend,costTrend);
 plots.hidden=diagnostics.hidden=effectiveness.hidden=true;
 const assemblies=section('Component sections');
 const pair=node('div',undefined,'assembly-pair');
 const sectionTools=node('div',undefined,'assembly-tools'),assembledButton=node('button','Assembled'),explodedButton=node('button','Exploded'),wholeButton=node('button','Whole component');
 const opacityLabel=node('label','Opacity '),opacityInput=node('input');
 opacityInput.type='range';opacityInput.min='20';opacityInput.max='100';opacityInput.step='5';opacityInput.value='65';opacityLabel.append(opacityInput);
 for(const button of [assembledButton,explodedButton,wholeButton])button.type='button';
 sectionTools.append(assembledButton,explodedButton,wholeButton,opacityLabel);
 assemblies.append(sectionTools,pair);assemblies.hidden=true;
 let exploded=false,sectionOpacity=.65,selectedSlot=null,updateSectionDisplay=()=>{};
 assembledButton.onclick=()=>{exploded=false;selectedSlot=null;updateSectionDisplay();};
 explodedButton.onclick=()=>{exploded=true;updateSectionDisplay();};
 wholeButton.onclick=()=>{selectedSlot=null;updateSectionDisplay();};
 opacityInput.oninput=()=>{sectionOpacity=Number(opacityInput.value)/100;updateSectionDisplay();};
 let sectionRevision=0,disposeSections=null,sectionsKey=null;
 function clearSections(){
  sectionRevision++;disposeSections?.();disposeSections=null;pair.replaceChildren();
 }
 root.append(status,empty,plots,assemblies,diagnostics,effectiveness);
 let data=null,selected=null,connectionValue='connecting',plotKey=null,effectivenessKey=null,curveKey=null;const dots=new Map();
 const axis=(group,x,y,text,anchor='start')=>group.append(svgNode('text',{x,y,'text-anchor':anchor},text));
 function comparisonTable(metrics,baselineLabel){
  const table=node('table',undefined,'optimizer-comparison-table table'),header=node('thead'),head=node('tr'),body=node('tbody');
  for(const label of ['Metric','Alternative',baselineLabel]){
   const cell=node('th',label);cell.scope='col';head.append(cell);
  }
  header.append(head);table.append(header,body);
  for(const [label,value,base] of metrics){
   const tr=node('tr'),heading=node('th',label);heading.scope='row';
   tr.append(heading,node('td',value),node('td',base));body.append(tr);
  }
  return table;
 }
 function renderSection(title,layers,order,maximum,metrics){
  const card=node('section',undefined,'assembly-section'),strip=node('div',undefined,'assembly-strip'),list=node('ol');
  card.append(node('h4',title));
  const slots=new Map((layers??[]).map(layer=>[layer.canonical_slot_id,layer]));
  const ordered=order.map(id=>slots.get(id)).filter(Boolean);
  if(ordered.length&&ordered.every(layer=>layer.registered_thickness_mm!=null&&Number(layer.registered_thickness_mm)>=0)&&maximum>0){
   strip.setAttribute('aria-hidden','true');
   for(const layer of ordered){
    const segment=node('span');segment.style.width=(100*Number(layer.registered_thickness_mm)/maximum)+'%';
    segment.title=layer.display_name+' · '+fixed(layer.registered_thickness_mm)+' mm';strip.append(segment);
   }
   card.append(strip);
  }
  for(const layer of ordered){
   const entry=node('li'),material=layer.material_identity??{};
   const choose=node('button',layer.display_name??layer.canonical_slot_id.replaceAll('_',' '),'assembly-layer-select');
   choose.type='button';choose.dataset.slotId=layer.canonical_slot_id;
   choose.onclick=()=>{if(exploded){selectedSlot=layer.canonical_slot_id;updateSectionDisplay();}};
   entry.append(choose,
    node('strong',material.permanent_object_id??'Unrecorded material'),
    node('span',layer.registered_thickness_mm==null?'—':fixed(layer.registered_thickness_mm)+' mm'));
   list.append(entry);
  }
  if(ordered.length)card.append(list);
  else card.append(node('p','Layer geometry unavailable for this saved result.','optimizer-hint'));
  const amounts=node('dl',undefined,'assembly-amounts');
  for(const [label,value,unit] of metrics){const item=node('div');item.append(node('dt',label),node('dd',value==='Unavailable'?'—':value+' '+unit));amounts.append(item);}
  card.append(amounts);return card;
 }
 function renderComparison(){
  const row=data?.points.find(item=>item.candidate_key===selected);compareBody.replaceChildren();comparison.dataset.hasSelection=String(Boolean(row));
  assemblies.hidden=!row;
  if(!row){clearSections();sectionsKey=null;}
  if(!row){compareBody.append(node('p','Choose a candidate to inspect its results.','optimizer-hint'));return;}
  picker.value=selected;
  // Same-basis baseline first (existing design at its Revit layer thickness, area x thickness like every candidate);
  // the saved Revit-measured result is shown only when the search has no same-basis baseline.
  const baseline=data.points.find(item=>item.candidate_key===data.baseline_candidate_key);
  const actual=!baseline&&data.accepted_baseline?.basis==='saved_accepted_model_quantities'?data.accepted_baseline:null;
  const baselineLabel=baseline?'Baseline design':'Saved model';
  const thickness=['Thickness (mm)',fixed(row.registered_total_thickness_mm),
    baseline?fixed(baseline.registered_total_thickness_mm):savedBaselineDisplay(actual,'thickness_mm')];
  const absoluteFields=['gwp_50y_kgco2eq','initial_installed_service_net_eur'];
  const absoluteMetrics=['50-year GWP (kg CO₂ eq)','Initial installation net cost (€)'].map((label,index)=>
    [label,fixed(row.objectives[index]),baseline?fixed(baseline.objectives[index]):savedBaselineDisplay(actual,absoluteFields[index])]);
  const existing=actual?.captured_layers??[],candidate=row.composition_by_functional_slot??[];
  const ordered=[...existing].sort((a,b)=>(a.native_layer_index??Infinity)-(b.native_layer_index??Infinity));
  const order=[...new Set([...ordered,...candidate].map(layer=>layer.canonical_slot_id))];
  const maximum=Math.max(...[existing,candidate].map(layers=>layers.reduce((sum,layer)=>sum+Number(layer.registered_thickness_mm??0),0)));
  const scale=data.gwp_section_scale;
  const palette=[scale?.baseline_color,row.gwp_section_color].map(color=>/^#[0-9a-f]{6}$/i.test(color??'')?color:'#8a8a8a');
  const sectionData=[actual?.section_gwp,row.section_gwp];
  const nextKey=JSON.stringify([data.run_id,data.input_sha256,selected,existing,candidate,data.accepted_baseline_per_m2_be,row.objectives_per_m2_be,scale,palette,sectionData]);
  if(nextKey!==sectionsKey){
   clearSections();sectionsKey=nextKey;
   const revision=sectionRevision;
   const views=[];
   const intensities=[data.accepted_baseline_per_m2_be,row.objectives_per_m2_be];
   for(const [index,layers] of [existing,candidate].entries()){
    const title=index?'Candidate · design section':'Existing · captured section';
    const metrics=['50-year GWP','Initial installation'].map((label,j)=>[label,fixed(intensities[index]?.[j]),BE_UNITS[j]]);
    const card=renderSection(title,layers,order,maximum,metrics);pair.append(card);
    const bySlot=new Map(layers.map(l=>[l.canonical_slot_id,l]));
    const depths=order.map(slot=>Number(bySlot.get(slot)?.registered_thickness_mm));
    if(!depths.length||depths.some(v=>!Number.isFinite(v)||v<=0)||bySlot.size!==layers.length)continue;
    const host=node('div',undefined,'assembly-viewport');card.firstChild.after(host);
    const saved=sectionData[index];
    const layerMetrics=new Map((saved?.slots??[]).map(s=>[s.canonical_slot_id,s.ENV]));
    const safeColor=metric=>metric?.range?.status==='available'&&/^#[0-9a-f]{6}$/i.test(metric.range.color??'')?metric.range.color:'#8a8a8a';
    views.push({host,depths,color:saved?safeColor(saved.component):palette[index],title,slotIds:order,
     layerColors:order.map(id=>safeColor(layerMetrics.get(id)))});
   }
   const axes=['Existing','Candidate'].map((name,index)=>{const axis=node('div',undefined,'gwp-section-key');pair.children[index].append(axis);return axis;});
   updateSectionDisplay=()=>{
    if(selectedSlot&&!order.includes(selectedSlot))selectedSlot=null;
    assembledButton.setAttribute('aria-pressed',String(!exploded));explodedButton.setAttribute('aria-pressed',String(exploded));
    wholeButton.disabled=!exploded||selectedSlot===null;
    for(const button of pair.querySelectorAll('.assembly-layer-select')){
     button.disabled=!exploded;button.setAttribute('aria-pressed',String(exploded&&selectedSlot===button.dataset.slotId));
    }
    for(const [index,name] of ['Existing','Candidate'].entries()){
    const axis=axes[index];axis.replaceChildren();
    const saved=sectionData[index];
    const metric=exploded&&selectedSlot?saved?.slots?.find(s=>s.canonical_slot_id===selectedSlot)?.ENV:saved?.component;
    const bounds=metric?.range??(!saved&&!(exploded&&selectedSlot)?scale:null);
    const intensity=metric?.intensity?.status==='available'?metric.intensity.value_lexeme:!saved&&!(exploded&&selectedSlot)?intensities[index]?.[0]:null;
    const slotLabel=exploded&&selectedSlot?(bySlotName(selectedSlot)):'Whole component';
    axis.append(node('strong',name+' · '+slotLabel),node('span','50-year GWP · '+BE_UNITS[0],'gwp-axis-unit'));
   if(bounds&&(bounds.status==='available'||bounds===scale)){
    const lower=Number(bounds.lower_lexeme),upper=Number(bounds.upper_lexeme);
    const single=lower===upper;
    const track=node('div',undefined,'gwp-key-track'+(single?' single':''));
    const ticks=node('div',undefined,'gwp-key-ticks');
    for(const tick of single?[['Reference',lower]]:[['Lower',lower],['Midpoint',lower/2+upper/2],['Upper',upper]]){
     ticks.append(node('span',tick[0]+' '+fixed(tick[1])));
    }
    const labels=node('div',undefined,'gwp-key-values');
    {
     const status=metric?bounds.position_status:index?row.gwp_position_status:scale.baseline_position;
     const marker=metric?bounds.marker:index?row.gwp_marker:scale.baseline_marker;
     const percent=status==='within_reference_set'?markerPercent({...bounds,status:'available',marker}):null;
     const symbol='│';
     if(percent!==null){
      const mark=node('span',undefined,'gwp-key-mark');mark.dataset.series=String(index);
      mark.style.left=percent+'%';mark.setAttribute('aria-hidden','true');track.append(mark);
     }
     const reason=status==='outside_reference_set'?' · outside range':percent===null?' · position unavailable':'';
     labels.append(node('span',symbol+' '+fixed(intensity)+reason));
    }
    axis.append(track,ticks,labels);
   }else axis.append(node('span',(intensity===null?'':fixed(intensity)+' · ')+'Comparable range unavailable'));
   }
    disposeSections?.update({exploded,opacity:sectionOpacity,selectedSlot});
   };
   const bySlotName=id=>[...existing,...candidate].find(layer=>layer.canonical_slot_id===id)?.display_name??id.replaceAll('_',' ');
   updateSectionDisplay();
   if(views.length){
    import('./model-renderer.mjs').then(({mountLayerSections})=>{
     if(sectionRevision===revision)disposeSections=mountLayerSections(views,{exploded,opacity:sectionOpacity,selectedSlot,
      onSelect:id=>{selectedSlot=id;updateSectionDisplay();}});
    }).catch(()=>{if(sectionRevision===revision)for(const v of views)v.host.replaceWith(node('p','3D unavailable · layer dimensions below.','optimizer-hint'));});
   }
  }
  const intensities=row.objectives_per_m2_be;
  if(objectivePair(intensities)){
   const baseIntensities=baseline?.objectives_per_m2_be??data.accepted_baseline_per_m2_be;
   const perAreaMetrics=BE_AXES.map((label,index)=>[label,fixed(intensities[index]),fixed(baseIntensities?.[index])]);
   compareBody.append(comparisonTable([...perAreaMetrics,thickness],baselineLabel));
   const totals=node('details');
   totals.append(node('summary','Totals and reference area'),
     node('p',`Component BE reference area · ${data.display_reference_area?.value_lexeme} m²`,'optimizer-hint'),
     comparisonTable(absoluteMetrics,baselineLabel));
   compareBody.append(totals);
  }else{
   compareBody.append(comparisonTable([...absoluteMetrics,thickness],baselineLabel));
  }
  const limits=node('details'),limitBody=node('div');limits.append(node('summary','Applicability & calculation scope'),limitBody);
  if(row.calculation_scope==='provisional_early_screening'){
   limitBody.append(node('p','Provisional early-design screening using user-provided source evidence.','optimizer-hint'));
  }
  for(const limit of row.bounded_recipe_limits??[]){
   const facts=['Bounded recipe ENV estimate.'];
   if(limit.common_method_proven===false)facts.push('Common characterization method unproven.');
   if(limit.source_proven_handover===false)facts.push('Terminal handover uses an adopted approximation.');
   if(limit.selected_C_modules?.length)facts.push(`Selected terminal modules ${limit.selected_C_modules.join(' and ')}.`);
   if(limit.coverage_limit)facts.push(limit.coverage_limit);
   limitBody.append(node('p',facts.join(' '),'optimizer-hint'));
  }
  if(row.initial_installation_owner_price_basis==='initial_installed_service_net_sum_unique_native_q_times_qualified_quote'){
   limitBody.append(node('p','Initial net cost includes a project-adopted fixed-recipe service estimate.','optimizer-hint'));
  }
  if(limitBody.children.length)compareBody.append(limits);
  if(!baseline&&!actual){
   const missingBaseline=data.baseline_basis==='accepted_baseline_not_in_frozen_candidate_space'?'The accepted assembly has no complete candidate in this search.':'No eligible saved baseline evaluation.';
   compareBody.append(node('p',missingBaseline,'optimizer-hint'));
  }
  if(Object.keys(data.accepted_baseline_result_refs??{}).length){
   const evidence=node('details'),pre=node('pre',JSON.stringify(data.accepted_baseline_result_refs,null,2));
   evidence.append(node('summary','Accepted assembly assessment references'),pre);compareBody.append(evidence);
  }
  const materials=node('details'),list=node('ul',undefined,'optimizer-composition');materials.append(node('summary','Sub-Component composition'),list);
  for(const slot of row.composition_by_functional_slot??[]){const id=slot.material_identity??{};list.append(node('li',`${slot.display_name??slot.canonical_slot_id}: ${id.permanent_object_id??'Unknown'} @ ${id.database_version??'Unknown'} · ${fixed(slot.registered_thickness_mm)} mm${slot.fixed?' · Fixed':''}`));}
  if(!list.children.length)for(const id of Object.values(row.composition??{}))list.append(node('li',`${id.permanent_object_id??'Unknown'} @ ${id.database_version??'Unknown'}`));
  const evidence=node('details'),pre=node('pre');evidence.append(node('summary','Result references'),pre);evidence.ontoggle=()=>{if(evidence.open&&!pre.textContent)pre.textContent=JSON.stringify(row.original_result_refs,null,2);};compareBody.append(materials,evidence);
 }
 function choose(key){
  selected=key;
  renderComparison();
  for(const[id,dot]of dots)dot.setAttribute('data-selected',String(id===key));
  for(const button of minima.children)button.setAttribute('aria-pressed',String(button.dataset.candidate===key));
 }
 picker.onchange=()=>choose(picker.value);
 function renderScatter(){
  const points=data.points,frontier=new Set(data.frontier_candidate_keys);
  const plotted=data.display_reference_area
   ?points.flatMap((row,index)=>objectivePair(row.objectives_per_m2_be)?[{row,index}]:[])
   :[];
  const lowest=points.reduce((pair,row)=>[
   row.objectives[0]<(pair[0]?.objectives[0]??Infinity)?row:pair[0],
   row.objectives[1]<(pair[1]?.objectives[1]??Infinity)?row:pair[1]
  ],[null,null]);
  const extremes=new Set(lowest.filter(Boolean).map(row=>row.candidate_key));
  const retained=new Set(plotted.map(({row})=>row.candidate_key));
  for(const [key,dot] of dots){
   if(!retained.has(key)){dot.remove();dots.delete(key);}
  }
  axes.replaceChildren();
  if(plotted.length){
   const values=index=>plotted.map(({row})=>row.objectives_per_m2_be[index]);
   const [x0,x1]=bounds(values(1)),[y0,y1]=bounds(values(0));
   const x=value=>78+(value-x0)/(x1-x0)*534;
   const y=value=>268-(value-y0)/(y1-y0)*236;
   for(let tick=0;tick<=4;tick++){
    const xv=x0+(x1-x0)*tick/4,yv=y0+(y1-y0)*tick/4;
    axes.append(svgNode('path',{d:`M78 ${y(yv)}H612`,class:'optimizer-gridline'}));
    axis(axes,x(xv),288,axisNumber(xv),'middle');axis(axes,70,y(yv)+4,axisNumber(yv),'end');
   }
   axes.append(svgNode('path',{d:'M78 32V268H612',class:'optimizer-axis'}));
   axis(axes,345,318,BE_AXES[1],'middle');axis(axes,78,19,BE_AXES[0]);
   for(const {row,index} of plotted){
    const key=row.candidate_key,pareto=frontier.has(key),[gwp,cost]=row.objectives_per_m2_be;
    let dot=dots.get(key);
    if(!dot){
     dot=svgNode('path',{tabindex:0,role:'button'});
     dot.append(svgNode('title'));
     dot.addEventListener('click',()=>choose(key));
     dot.addEventListener('keydown',event=>{
      if(event.key==='Enter'||event.key===' '){event.preventDefault();choose(key);}
     });
     dots.set(key,dot);pointLayer.append(dot);
    }
    const px=x(cost),py=y(gwp);
    const label=`Candidate ${index+1} · ${fixed(gwp)} ${BE_UNITS[0]} · ${fixed(cost)} ${BE_UNITS[1]}`;
    dot.setAttribute('d',pareto?`M${px} ${py-6}l6 6-6 6-6-6Z`:`M${px-4} ${py}a4 4 0 1 0 8 0a4 4 0 1 0-8 0`);
    dot.setAttribute('class','optimizer-point');
    dot.setAttribute('data-pareto',String(pareto));
    dot.setAttribute('data-minimum',String(extremes.has(key)));
    dot.setAttribute('data-selected',String(selected===key));
    dot.setAttribute('aria-label',label+(pareto?' · Pareto':'')+(extremes.has(key)?' · objective minimum':''));
    dot.firstChild.textContent=label;
   }
  }
  scatter.hidden=!plotted.length;
  comparison.hidden=plots.hidden=!points.length;
  plots.classList.toggle('with-chart',Boolean(plotted.length));
  empty.hidden=Boolean(plotted.length);
  empty.textContent=points.length?'BE reference area unavailable for these results. Candidate totals are available below.':
    'No usable objective pairs yet.';
  const keep=selected;
  picker.replaceChildren(node('option','Select an alternative'));
  picker.firstChild.value='';
  points.forEach((row,index)=>{
   const option=node('option',`Candidate ${index+1}${frontier.has(row.candidate_key)?' · Pareto':''}`);
   option.value=row.candidate_key;picker.append(option);
  });
  selected=points.some(row=>row.candidate_key===keep)?keep:null;
  picker.value=selected??'';
  picker.disabled=!points.length;
  minima.replaceChildren();
  if(extremes.size){
   const choices=extremes.size===1?[[lowest[0],'Lowest GWP and initial cost']]:[
    [lowest[0],'Lowest GWP'],[lowest[1],'Lowest initial cost']
   ];
   for(const [row,label] of choices){
    const button=node('button',label,'btn');
    button.type='button';button.dataset.candidate=row.candidate_key;
    button.setAttribute('aria-pressed',String(selected===row.candidate_key));
    button.onclick=()=>choose(row.candidate_key);
    minima.append(button);
   }
  }
 }
 function renderEffectiveness(){
  bars.replaceChildren();
  const c=data.counts??{};
  const total=['completed','execution_failed','in_flight','unresolved','not_executed']
    .reduce((sum,key)=>sum+(c[key]??0),0);
  for(const[key,label]of[['usable','Usable objective pairs'],['input_rejected','Completed with input gaps'],['execution_failed','Failed without an assessment'],['in_flight','In flight'],['unresolved','Outcome unresolved'],['not_executed','Not executed']]){const row=node('div',undefined,'optimizer-count-row'),bar=node('progress');bar.max=Math.max(total,1);bar.value=c[key]??0;bar.setAttribute('aria-label',label);row.append(node('span',label),bar,node('strong',String(c[key]??0)));bars.append(row);}
  const excluded=[c.structural_rejected?`${c.structural_rejected} thickness rejections`:'',c.duplicate_proposals?`${c.duplicate_proposals} duplicate proposals`:''].filter(Boolean);
  if(excluded.length)bars.append(node('p',excluded.join(' · '),'optimizer-hint'));
  reasonList.replaceChildren();for(const[reason,count]of Object.entries(data.reasons))reasonList.append(node('li',`${reason.replaceAll('_',' ').toLowerCase()}: ${count}`));reasons.hidden=!reasonList.children.length;
 }
 function renderCurves(){
  const history=data.display_reference_area?data.convergence.filter(row=>objectivePair(row.best_per_m2_be)):[];
  diagnostics.hidden=!history.length;
  if(!history.length)return;
  for(const [index,panel] of curvePanels.entries()){
   const label=BE_AXES[index],points=history.map(row=>[row.generation,row.best_per_m2_be[index]]);
   const first=points[0][0],last=points.at(-1)[0],[low,high]=bounds(points.map(([,value])=>value));
   const x=generation=>first===last?290:72+434*(generation-first)/(last-first);
   const y=value=>122-91*(value-low)/(high-low);
   const svg=svgNode('svg',{viewBox:'0 0 528 172',role:'img','aria-label':label});
   svg.append(svgNode('title',{},label),svgNode('path',{d:'M72 31V122H506',class:'optimizer-axis'}));
   axis(svg,72,18,BE_UNITS[index]);
   for(const value of [low,(low+high)/2,high]){
    axis(svg,65,y(value)+4,axisNumber(value),'end');
    svg.append(svgNode('path',{d:`M72 ${y(value)}H506`,class:'optimizer-gridline'}));
   }
   const ticks=new Set(Array.from({length:5},(_,tick)=>Math.round(first+(last-first)*tick/4)));
   for(const tick of ticks)axis(svg,x(tick),141,String(tick),'middle');
   axis(svg,289,166,'Completed generation','middle');
   svg.append(svgNode('polyline',{points:points.map(([generation,value])=>`${x(generation)},${y(value)}`).join(' '),class:'optimizer-curve'}));
   const table=node('table',undefined,'optimizer-generation-table table'),head=node('tr');
   head.append(node('th','Generation'),node('th',label));table.append(head);
   for(const [generation,value] of points){
    const caption=`Generation ${generation} · ${fixed(value)} ${BE_UNITS[index]}`;
    const marker=svgNode('circle',{cx:x(generation),cy:y(value),r:3,class:'optimizer-curve-marker'});
    marker.append(svgNode('title',{},caption));svg.append(marker);
    const tr=node('tr');tr.append(node('td',String(generation)),node('td',fixed(value)));table.append(tr);
   }
   const details=node('details');details.append(node('summary','Saved generation values'),table);
   const wasOpen=panel.querySelector('details')?.open;
   details.open=Boolean(wasOpen);panel.replaceChildren(svg,details);
  }
 }
 function renderStatus(){
  const s=displayState(data?.status);lamp.dataset.state=s.kind;stateText.textContent=s.label;connection.textContent=connectionValue==='connected'?'Live updates':data&&s.kind!=='active'?'Saved observation':`Connection ${connectionValue} · last saved observation`;
  const c=data?.counts??{};counts.textContent=data?`Generation ${data.generations_completed} · ${c.completed} completed · ${c.usable} usable`:'Waiting for the selected search';
  outcome.textContent=outcomeText(data?.batch_outcome);outcome.hidden=!outcome.textContent;
  const limit=data?.budget?.distinct_evaluations??data?.budget?.max_distinct_evaluations??data?.budget?.max_distinct_combinations??data?.budget?.distinct_combinations;
  if(numeric(limit)&&limit>0){budget.value=Math.min(1,c.submitted/limit);budgetText.textContent=`Evaluation budget · ${c.submitted} / ${limit.toLocaleString('en')}`;}
  else{budget.removeAttribute('value');budgetText.textContent='Evaluation budget unavailable';}
  budget.hidden=!data||!numeric(limit)||limit<=0;budgetText.hidden=!data;
  if(data?.observation_gaps?.length)connection.textContent+=` · ${data.observation_gaps.length} progress observation issue(s); saved calculation results remain valid`;
 }
 return {update(value){
  if(data?.run_id!==value.run_id||data?.input_sha256!==value.input_sha256){selected=null;plotKey=effectivenessKey=curveKey=null;}
  data=value;
  // Accepted points are immutable; status-only events need no SVG/table rebuild.
  const nextPlot=JSON.stringify([data.points.map(row=>[row.candidate_key,row.original_owner_assessment_sha256,row.gwp_section_color]),
    data.frontier_candidate_keys,data.baseline_candidate_key,data.accepted_baseline,data.display_reference_area,data.gwp_section_scale]);
  const nextEffectiveness=JSON.stringify([data.counts,data.reasons]);
  const nextCurves=JSON.stringify(data.convergence);
  if(nextPlot!==plotKey){renderScatter();renderComparison();plotKey=nextPlot;}
  if(nextEffectiveness!==effectivenessKey){
   renderEffectiveness();effectivenessKey=nextEffectiveness;
   effectiveness.hidden=!data.counts?.proposals&&!data.counts?.submitted;
  }
  if(nextCurves!==curveKey){renderCurves();curveKey=nextCurves;}
  renderStatus();
 },setConnection(value){connectionValue=value;renderStatus();},
 dispose(){clearSections();sectionsKey=null;data=null;selected=null;dots.clear();plotKey=effectivenessKey=curveKey=null;root.replaceChildren();}};
}
