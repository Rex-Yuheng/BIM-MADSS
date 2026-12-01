import {COMPONENT_LABELS,unitLabel,fixedTwoDisplay} from './assessment-view.mjs';
const node=(doc,tag,text,cls)=>{const e=doc.createElement(tag);if(text!==undefined)e.textContent=text;if(cls)e.className=cls;return e;};
const label=amount=>amount?.status==='available'||amount?.display_value&&amount.display_value!=='Unknown'?`${fixedTwoDisplay(amount.display_value)} ${unitLabel(amount.unit)}`:'—';
const categoryColors={foundation:'#F2BA4B',external_wall:'#1DB8A5',internal_wall:'#ED78A6',floor:'#4B87FF',roof:'#A27AF0',window:'#56C5EB',scaffolding:'#67758B'};
const numberText=value=>value==null?'—':Number(value).toLocaleString('en',{minimumFractionDigits:2,maximumFractionDigits:2});

function drawContributionRing(document,rows,total,select){
 const svg=(tag,attrs)=>{const e=document.createElementNS('http://www.w3.org/2000/svg',tag);for(const [k,v] of Object.entries(attrs))e.setAttribute(k,String(v));return e;};
 const figure=node(document,'div',undefined,'share-figure');
 const ring=svg('svg',{viewBox:'0 0 460 264',class:'share-ring',role:'group','aria-label':'Contribution shares'});
 const labels=node(document,'ul',undefined,'share-labels');
 const denominator=Number(total.value_lexeme),centerX=230,centerY=132;
 const point=(radius,angle)=>[centerX+radius*Math.cos(angle),centerY+radius*Math.sin(angle)];
 let angle=-Math.PI*0.62;
 const slices=rows.map(row=>{
  const fraction=Number(row.amount.value_lexeme)/denominator,next=angle+2*Math.PI*fraction,mid=(angle+next)/2;
  const percentage=numberText(fraction*100)+'%',color=categoryColors[row.category]??categoryColors.scaffolding;
  const xy=(radius,a)=>point(radius,a).join(' ');
  // Two half-arcs also draw a single category covering the entire ring.
  const path=svg('path',{d:`M${xy(88,angle)} A88 88 0 0 1 ${xy(88,mid)} A88 88 0 0 1 ${xy(88,next)} L${xy(67,next)} A67 67 0 0 0 ${xy(67,mid)} A67 67 0 0 0 ${xy(67,angle)} Z`,fill:color,tabindex:0,role:'button','aria-label':row.name+' · '+percentage});
  path.onclick=()=>select(row);
  path.onkeydown=event=>{if(['Enter',' '].includes(event.key)){event.preventDefault();event.currentTarget.onclick();}};
  ring.append(path);
  const line=node(document,'li'),name=node(document,'span',row.name,'share-label-name'),dot=node(document,'i');
  dot.style.background=color;dot.setAttribute('aria-hidden','true');
  name.prepend(dot);line.append(name,node(document,'strong',percentage));labels.append(line);
  angle=next;
  return {name:row.name,color,percentage,start:point(90,mid),elbow:point(100,mid)};
 });
 for(const side of [-1,1]){
  const items=slices.filter(slice=>(slice.start[0]<centerX?-1:1)===side);
  items.sort((a,b)=>a.start[1]-b.start[1]);
  items.forEach((slice,index)=>{
   const x=centerX+side*136,y=items.length===1?slice.elbow[1]:44+index*176/(items.length-1);
   const name=svg('text',{x:x+side*9,y:y-3,'text-anchor':side===1?'start':'end',class:'share-name'});
   const percent=svg('text',{x:x+side*9,y:y+13,'text-anchor':side===1?'start':'end',class:'share-percent'});
   name.textContent=slice.name;percent.textContent=slice.percentage;
   const leader=svg('g',{class:'share-leader','aria-hidden':'true'});
   leader.append(svg('polyline',{points:[slice.start,slice.elbow,[x-side*12,y],[x,y]].map(p=>p.join(',')).join(' ')}),svg('circle',{cx:x,cy:y,r:3.2,fill:slice.color}),name,percent);
   ring.append(leader);
  });
 }
 const amount=svg('text',{x:centerX,y:135,'text-anchor':'middle'}),unit=svg('text',{x:centerX,y:152,'text-anchor':'middle',class:'share-unit'});
 amount.textContent=numberText(denominator);unit.textContent=unitLabel(total.unit);ring.append(amount,unit);
 figure.append(ring,labels);return figure;
}

// Retain live controls, focused rows and chart nodes when only saved amounts change.
function patchChildren(target,source){
 for(let i=0;i<source.childNodes.length;i++){
  const next=source.childNodes[i];let current=target.childNodes[i];
  if(!current||current.nodeType!==next.nodeType||current.nodeName!==next.nodeName||current.dataset?.key!==next.dataset?.key){
   const matching=next.dataset?.key&&[...target.childNodes].slice(i+1).find(x=>x.nodeName===next.nodeName&&x.dataset?.key===next.dataset.key);
   if(matching){target.insertBefore(matching,current??null);current=matching;}
   else {const inserted=next.cloneNode(true);target.insertBefore(inserted,current??null);current=inserted;}
  }
  if(next.nodeType===3){if(current.nodeValue!==next.nodeValue)current.nodeValue=next.nodeValue;continue;}
  for(const attr of [...current.attributes])if(!next.hasAttribute(attr.name))current.removeAttribute(attr.name);
  for(const attr of next.attributes)if(current.getAttribute(attr.name)!==attr.value)current.setAttribute(attr.name,attr.value);
  current.onclick=next.onclick;current.onchange=next.onchange;current.onkeydown=next.onkeydown;
  if('disabled' in next)current.disabled=next.disabled;
  patchChildren(current,next);
  if('value' in next&&current.value!==next.value)current.value=next.value;
 }
 while(target.childNodes.length>source.childNodes.length)target.lastChild.remove();
}

export function mountReportOverview(document,host,onSelect){
 let data=null,domain='ENV',category='',page=0,counts=new Map(),lastSignature='',snapshot='',order=new Map();
 const n=(tag,text,cls)=>node(document,tag,text,cls);
 function render(){
  if(!data)return;const liveHost=host;host=document.createElement('div');
  const grid=n('div',undefined,'report-overview-grid'),contributions=n('section',undefined,'report-section'),coverage=n('section',undefined,'report-section');
  const toolbar=n('div',undefined,'report-toolbar'),metric=n('select');metric.setAttribute('aria-label','Contribution metric');
  for(const[id,text]of [['ENV','Known GWP'],['ECO','Known LCC']]){const o=n('option',text);o.value=id;metric.append(o);}metric.value=domain;metric.onchange=event=>{domain=event.currentTarget.value;render();};
  const title=n('div',undefined,'report-chart-heading');title.append(n('h2','Main contributions'),n('p',domain==='ENV'?'50-year GWP':'50-year LCC','report-chart-unit'));
  toolbar.append(title,metric);contributions.append(toolbar);
  const bars=data.contributions.map(row=>({name:COMPONENT_LABELS[row.component_id]??row.component_id,amount:row.amounts[domain],category:row.component_id,costParts:row.cost_parts}));
  const share=n('section',undefined,'report-section report-share'),sharedDetails=n('details');
  sharedDetails.append(n('summary','Scaffolding'));
  if(domain==='ECO'){
   const shared=data.shared_costs?.items??[],seen=new Set();
   for(const item of shared){
    const key=JSON.stringify(item.result_ref);if(seen.has(key))continue;seen.add(key);
    bars.push({name:item.scaffolding_basis?'Scaffolding':item.label??'Shared costs',amount:item.report_amount??(item.present_value?.status==='available'?item.present_value:item.known_subtotal),scaffoldOnly:Boolean(item.scaffolding_basis)});
    if(item.scaffolding_basis)for(const entry of item.lifecycle_eco?.categories??[]){
     if(entry.present_value!=null&&entry.status!=='not_required')sharedDetails.append(n('p',entry.category.replaceAll('_',' ')+' · €'+numberText(entry.present_value)));
    }
   }
  }
  const numbers=bars.filter(x=>x.amount?.status==='available').map(x=>Number(x.amount.value_lexeme));
  const low=Math.min(0,...numbers),high=Math.max(0,...numbers),span=high-low||1,zero=-low/span*100;
  for(const row of bars){
   const line=n('div',undefined,'report-bar-row'),name=n(row.category?'button':'span',row.name);if(row.category){name.type='button';name.onclick=()=>{category=row.category;page=0;render();};}
   const track=n('div',undefined,'report-bar-track'),axis=n('span',undefined,'report-bar-zero'),note=n('small','','report-cost-includes');axis.style.left=zero+'%';track.append(axis);
   if(row.amount?.status==='available'){
    const value=Number(row.amount.value_lexeme),scaffold=domain==='ECO'?Number(row.costParts?.scaffolding?.value_lexeme??0):0;
    const parts=domain==='ECO'&&value>=0&&scaffold>=0&&scaffold<=value?[[value-scaffold,'component'],[scaffold,'scaffold']]:[[value,row.scaffoldOnly?'scaffold':'component']];
    let offset=zero;
    for(const [part,kind] of parts){if(!part)continue;const bar=n('span',undefined,'report-bar');bar.style.left=(part<0?(part-low)/span*100:offset)+'%';bar.style.width=Math.abs(part)/span*100+'%';bar.dataset.negative=String(part<0);bar.dataset.cost=domain==='ECO'?(row.scaffoldOnly?'scaffold':kind):'gwp';track.append(bar);offset+=Math.abs(part)/span*100;}
    track.setAttribute('aria-label',label(row.amount));
    if(domain==='ECO'&&scaffold>0)note.textContent='Includes '+numberText(scaffold)+' € scaffolding';
   }
   else track.setAttribute('aria-label','No known amount');
   line.append(name,track,n('span',row.amount?.status==='available'?fixedTwoDisplay(row.amount.display_value)+(domain==='ECO'?' €':' kg CO₂ eq'):'—','report-bar-value'),note);contributions.append(line);
  }
  if(bars.some(row=>row.amount?.status!=='available'))contributions.append(n('p','— No saved amount','report-chart-note'));
  if(domain==='ECO'){const legend=n('div',undefined,'report-cost-legend');for(const [kind,text]of [['component','Component cost'],['scaffold','Scaffolding']]){const entry=n('span'),swatch=n('i');swatch.dataset.cost=kind;entry.append(swatch,document.createTextNode(text));legend.append(entry);}contributions.append(legend);}
  if(domain==='ECO'&&sharedDetails.children.length>1)contributions.append(sharedDetails);
  share.append(n('h2',domain==='ENV'?'Share of known GWP':'Share of known LCC'));
  const count=data.components.length;
  share.append(n('p',`${count} ${count===1?'component':'components'}`,'report-chart-unit share-scope'));
  const total=data.known_totals?.[domain],den=Number(total?.value_lexeme),sum=numbers.reduce((a,b)=>a+b,0);
  if(!numbers.length||total?.status!=='available')share.append(n('p','Waiting for saved totals.'));
  else if(numbers.some(v=>v<0))share.append(n('p','Signed contributions are shown in the bars.'));
  else if(!den&&!sum)share.append(n('p','Known total is zero.'));
  else if(!(den>0)||Math.abs(sum-den)>Math.max(1,Math.abs(den))*1e-12)share.append(n('p','Waiting for contributions to reconcile with the saved total.'));
  else {
   const slices=bars.filter(b=>b.amount?.status==='available'&&Number(b.amount.value_lexeme)>0);
   share.append(drawContributionRing(document,slices,total,row=>{
    if(row.category){category=row.category;page=0;render();}
    else if(sharedDetails.children.length>1){const details=liveHost.querySelector('.report-overview-grid details');details.open=true;details.querySelector('summary').focus();}
   }));
  }
  coverage.append(n('h2','Data coverage'));
  const matrix=n('table',undefined,'report-coverage-matrix'),coverageHead=n('thead'),coverageHeading=n('tr');
  for(const text of ['Components','ENV','ECO']){const cell=n('th',text);cell.scope='col';coverageHeading.append(cell);}coverageHead.append(coverageHeading);matrix.append(coverageHead);
  const coverageBody=n('tbody');
  for(const key of ['complete','partial','unassessed','unavailable']){const row=n('tr'),label=n('th',key==='unassessed'?'Not assessed':key[0].toUpperCase()+key.slice(1));label.scope='row';row.append(label);for(const d of ['ENV','ECO'])row.append(n('td',String(data.coverage[d][key]??0)));coverageBody.append(row);}matrix.append(coverageBody);coverage.append(matrix);
  coverage.append(n('h3','Social evidence'));
  coverage.append(n('p','Declarations / covered components','report-chart-unit'));
  for(const dimension of data.soc_coverage?.dimensions??[]){const row=n('div',undefined,'report-coverage-row');row.append(n('span',dimension.dimension[0].toUpperCase()+dimension.dimension.slice(1)),n('span',`${dimension.source_declaration_count} / ${dimension.covered_instance_count}`));coverage.append(row);}
  grid.dataset.key='overview';grid.append(contributions,share,coverage);host.append(grid);
  if(['RUNNING','QUEUED'].includes(data.analysis_state)){const status=n('p','Calculation in progress · saved results update as components finish.','inline-status');status.dataset.key='progress';host.prepend(status);}
  const section=n('section',undefined,'report-section'),filters=n('div',undefined,'report-toolbar'),select=n('select');select.setAttribute('aria-label','Filter component category');
  for(const[id,text]of [['','All categories'],...Object.entries(COMPONENT_LABELS).filter(([id])=>data.contributions.some(x=>x.component_id===id))]){const o=n('option',text);o.value=id;select.append(o);}select.value=category;select.onchange=event=>{category=event.currentTarget.value;page=0;render();};filters.append(n('h2','Components'),select);section.append(filters);
  const rows=data.components.filter(x=>!category||x.component_id===category).slice().sort((a,b)=>order.get(a.instance_id)-order.get(b.instance_id));
  page=Math.min(page,Math.max(0,Math.ceil(rows.length/10)-1));
  const table=n('table',undefined,'report-table'),head=n('thead'),heading=n('tr');
  for(const title of ['Component','Known GWP (kg CO₂ eq)','Known LCC (€)','Coverage','Comparable alternatives'])heading.append(n('th',title));head.append(heading);table.append(head);
  const body=n('tbody');for(const row of rows.slice(page*10,page*10+10)){
   const tr=n('tr'),name=n('td'),button=n('button',row.display_name);tr.dataset.key=row.instance_id;button.type='button';button.onclick=()=>onSelect(row.instance_id);name.append(button);
   tr.append(name,n('td',row.amounts.ENV.display_value==='Unknown'?'—':fixedTwoDisplay(row.amounts.ENV.display_value)),n('td',row.amounts.ECO.display_value==='Unknown'?'—':fixedTwoDisplay(row.amounts.ECO.display_value)),n('td',`ENV ${row.coverage.ENV} / ECO ${row.coverage.ECO}`),n('td',counts.has(row.instance_id)?String(counts.get(row.instance_id)):'—'));body.append(tr);
  }table.append(body);const wrap=n('div',undefined,'report-table-wrap');wrap.append(table);section.append(wrap);
  const pagination=n('div',undefined,'report-pagination'),prev=n('button','Previous'),next=n('button','Next');prev.type=next.type='button';prev.disabled=page===0;next.disabled=(page+1)*10>=rows.length;prev.onclick=()=>{page--;render();};next.onclick=()=>{page++;render();};pagination.append(prev,n('span',`${rows.length? page*10+1:0}–${Math.min((page+1)*10,rows.length)} of ${rows.length}`),next);section.append(pagination);section.dataset.key='components';host.append(section);
  const draft=host;host=liveHost;patchChildren(host,draft);
 }
 return {update(value){
  const {source_projection_ref,...visible}=value,signature=JSON.stringify(visible);
  if(signature===lastSignature)return;
  lastSignature=signature;data=value;
  const binding=JSON.stringify(value.accepted_model_ref??value.scope??null);
  if(binding!==snapshot){snapshot=binding;order=new Map();page=0;category='';}
  if(!order.size){const sorted=value.components.slice().sort((a,b)=>{
   const x=a.amounts.ENV,y=b.amounts.ENV;if(x.status!==y.status)return x.status==='available'?-1:1;
   return Number(y.value_lexeme??0)-Number(x.value_lexeme??0)||a.display_name.localeCompare(b.display_name);
  });for(const row of sorted)order.set(row.instance_id,order.size);}
  for(const row of value.components)if(!order.has(row.instance_id))order.set(row.instance_id,order.size);
  counts=new Map(value.components.filter(row=>Number.isInteger(row.alternative_count)).map(row=>[row.instance_id,row.alternative_count]));
  const active=document.activeElement,focusLabel=host.contains(active)?active.getAttribute('aria-label'):null;
  const scroll=document.scrollingElement,top=scroll?.scrollTop;
  render();
  if(focusLabel){const target=[...host.querySelectorAll('[aria-label]')].find(node=>node.getAttribute('aria-label')===focusLabel);target?.focus({preventScroll:true});}
  if(scroll&&Number.isFinite(top))scroll.scrollTop=top;
 }};
}

export function renderComparison(document,host,run,{historical=false,tradeoffHost=host}={}){
 const n=(tag,text,cls)=>node(document,tag,text,cls),comparison=run.component_report;
 if(comparison?.status!=='available')return false;
 const points=run.points??[],keys=new Set(run.frontier_candidate_keys??[]),minima=new Set([...comparison.lowest_gwp.candidate_keys,...comparison.lowest_initial_net_cost.candidate_keys]);
 const linkedPoints=new Map(),linkedRows=new Map(),selection=n('p','Select a point to inspect its saved values.','report-selection');
 selection.setAttribute('role','status');selection.setAttribute('aria-live','polite');
 const choose=key=>{
  const point=points.find(row=>row.candidate_key===key);if(!point)return;
  for(const [id,dot]of linkedPoints){dot.dataset.selected=String(id===key);dot.setAttribute('aria-pressed',String(id===key));}
  for(const row of new Set(linkedRows.values()))row.dataset.selected=String(linkedRows.get(key)===row);
  const title=key===comparison.baseline?.candidate_key?'Comparable baseline':comparison.lowest_gwp.candidate_keys.includes(key)?'Lowest GWP':comparison.lowest_initial_net_cost.candidate_keys.includes(key)?'Lowest initial cost':'Selected alternative';
  selection.textContent=`${title} · ${fixedTwoDisplay(point.objectives[0].toFixed(2))} kg CO₂ eq · ${fixedTwoDisplay(point.objectives[1].toFixed(2))} € initial net cost`;
 };
 const baseline=comparison.baseline,all=points.slice();
 if(points.length){
  const svg=(tag,attrs={},text)=>{const e=document.createElementNS('http://www.w3.org/2000/svg',tag);for(const[k,v]of Object.entries(attrs))e.setAttribute(k,String(v));if(text!==undefined)e.textContent=text;return e;};
  const plot=svg('svg',{viewBox:'0 0 760 390',role:'img','aria-label':'Saved alternatives: initial net cost and 50-year GWP',class:'report-scatter'});
  plot.append(svg('title',{},'Cost and carbon trade-off'));
  const ranges=[1,0].map(index=>{const values=all.map(p=>p.objectives[index]),lo=Math.min(...values),hi=Math.max(...values),pad=(hi-lo||Math.max(1,Math.abs(lo)))*.08;return [lo-pad,hi+pad];});
  const x=v=>105+(v-ranges[0][0])/(ranges[0][1]-ranges[0][0])*620,y=v=>330-(v-ranges[1][0])/(ranges[1][1]-ranges[1][0])*285;
  plot.append(svg('path',{d:'M105 35V330H730',class:'axis'}));
  for(let i=0;i<5;i++){const a=ranges[0][0]+(ranges[0][1]-ranges[0][0])*i/4,b=ranges[1][0]+(ranges[1][1]-ranges[1][0])*i/4;plot.append(svg('text',{x:x(a),y:352,'text-anchor':'middle'},a.toLocaleString('en',{maximumFractionDigits:0})),svg('text',{x:96,y:y(b)+4,'text-anchor':'end'},b.toLocaleString('en',{maximumFractionDigits:0})));}
  plot.append(svg('text',{x:420,y:382,'text-anchor':'middle'},'Initial installation net cost (€)'),svg('text',{x:105,y:20},'50-year GWP (kg CO₂ eq)'));
  const priority=point=>baseline.status==='available'&&point.candidate_key===baseline.candidate_key?3:minima.has(point.candidate_key)?2:keys.has(point.candidate_key)?1:0;
  for(const point of points.slice().sort((a,b)=>priority(a)-priority(b))){const isBase=baseline.status==='available'&&point.candidate_key===baseline.candidate_key;
   const dot=svg('circle',{cx:x(point.objectives[1]),cy:y(point.objectives[0]),r:minima.has(point.candidate_key)||isBase?6:3.5,class:isBase?'baseline':minima.has(point.candidate_key)?'minimum':keys.has(point.candidate_key)?'frontier':'candidate',tabindex:priority(point)?0:-1,role:'button','aria-pressed':'false'});
   dot.onclick=()=>choose(point.candidate_key);dot.onkeydown=event=>{if(event.key==='Enter'||event.key===' '){event.preventDefault();choose(point.candidate_key);}};linkedPoints.set(point.candidate_key,dot);
   const text=`${isBase?'Comparable baseline':keys.has(point.candidate_key)?'Pareto alternative':'Evaluated alternative'}: ${fixedTwoDisplay(point.objectives[0].toFixed(2))} kg CO₂ eq; ${fixedTwoDisplay(point.objectives[1].toFixed(2))} euros`;dot.setAttribute('aria-label',text);dot.append(svg('title',{},text));plot.append(dot);}
  tradeoffHost.append(plot,n('p','Grey: evaluated · Green: Pareto · Amber: objective minima'+(baseline.status==='available'?' · Dark: comparable baseline':''),'report-legend'),selection);
 }
 if(historical)host.append(n('p','Historical search · comparisons use its original frozen baseline.','metric-status'));
 const table=n('table',undefined,'report-table'),head=n('tr');for(const title of ['Saved option','GWP (kg CO₂ eq)','Initial net cost (€)','Thickness (mm)','Change from baseline'])head.append(n('th',title));const thead=n('thead');thead.append(head);table.append(thead);
 const body=n('tbody'),actual=comparison.actual_baseline;
 const baselineGwp=baseline.gwp?.display_value??actual?.display_values?.gwp_50y_kgco2eq??'—',baselineCost=baseline.initial_net_cost?.display_value??actual?.display_values?.initial_installed_service_net_eur??'—';
 const base=n('tr');for(const text of ['Existing component',fixedTwoDisplay(baselineGwp),fixedTwoDisplay(baselineCost),actual?.display_values?.thickness_mm??'—',baseline.status==='available'?'Reference':'Not comparable'])base.append(n('td',text));body.append(base);
 if(baseline.status==='available'&&linkedPoints.has(baseline.candidate_key)){linkedRows.set(baseline.candidate_key,base);base.tabIndex=0;base.setAttribute('aria-label','Select comparable baseline');base.onclick=()=>choose(baseline.candidate_key);base.onkeydown=event=>{if(event.key==='Enter'||event.key===' '){event.preventDefault();choose(baseline.candidate_key);}};}
 for(const[type,title]of [['lowest_gwp',comparison.same_minima?'Lowest GWP & initial cost':'Lowest GWP'],...(!comparison.same_minima?[['lowest_initial_net_cost','Lowest initial cost']]:[])]){
  const choice=comparison[type],row=n('tr'),candidates=(run.pareto_candidates??[]).filter(x=>choice.candidate_keys.includes(x.candidate_key)),candidate=candidates.length===1?candidates[0]:null;
  for(const text of [title,fixedTwoDisplay(choice.gwp.display_value),fixedTwoDisplay(choice.initial_net_cost.display_value),candidate?.registered_total_thickness_mm??(choice.candidate_keys.length>1?'Multiple options':'—')])row.append(n('td',String(text)));
  for(const key of choice.candidate_keys)linkedRows.set(key,row);
  if(choice.candidate_keys.length===1){row.tabIndex=0;row.setAttribute('aria-label',`Select ${title.toLowerCase()}`);row.onclick=()=>choose(choice.candidate_keys[0]);row.onkeydown=event=>{if(event.key==='Enter'||event.key===' '){event.preventDefault();choose(choice.candidate_keys[0]);}};}
  const changes=n('td'),delta=choice.change_from_baseline;
  if(delta){changes.append(n('div',`GWP ${label(delta.gwp)}`),n('div',`Cost ${label(delta.initial_net_cost)}`));for(const[key,name]of [['gwp_reduction_percent','GWP'],['initial_net_cost_reduction_percent','Cost']])if(delta[key]?.status==='available')changes.append(n('small',`${name} reduction ${delta[key].display_value}%`));}
  else changes.textContent='Not comparable';row.append(changes);body.append(row);
 }table.append(body);const wrap=n('div',undefined,'report-table-wrap');wrap.append(table);host.append(wrap);
 const schemes=comparison.schemes;
 if(schemes){const t=n('table',undefined,'report-table'),h=n('tr');for(const title of ['Scheme','GWP (kg CO₂ eq)','Initial net cost (€)','Thickness (mm)'])h.append(n('th',title));const th=n('thead');th.append(h);t.append(th);const tb=n('tbody');
  for(const[group,groupTitle]of [['original_thickness','Original layer thicknesses'],['selected_range','Selected thickness range']]){const g=schemes[group];
   if(g?.status!=='available'){const r=n('tr');r.append(n('td',groupTitle+': not available'),n('td','—'),n('td','—'),n('td','—'));tb.append(r);continue;}
   for(const[type,title]of [['lowest_gwp','lowest GWP'],['lowest_initial_net_cost','lowest initial cost'],['compromise','balanced']]){const c=g[type],r=n('tr');for(const text of [groupTitle+' · '+title,fixedTwoDisplay(c.gwp.display_value),fixedTwoDisplay(c.initial_net_cost.display_value),c.registered_total_thickness_mm??'—'])r.append(n('td',String(text)));
    if(linkedPoints.has(c.candidate_key)){r.tabIndex=0;r.onclick=()=>choose(c.candidate_key);r.onkeydown=event=>{if(event.key==='Enter'||event.key===' '){event.preventDefault();choose(c.candidate_key);}};}tb.append(r);}}
  t.append(tb);const w=n('div',undefined,'report-table-wrap');w.append(t);host.append(w,n('p','Balanced: on each group\'s Pareto front, both objectives scaled to 0–1, the option closest to both minima.','metric-status'));}
 if(baseline.status!=='available')host.append(n('p','Existing and candidate quantity methods or coverage are not proven comparable. Improvement percentages are unavailable.','metric-status'));
 if(!comparison.same_minima)tradeoffHost.prepend(n('p',`The lowest-GWP option saves ${label(comparison.gwp_tie_margin)} for ${label(comparison.net_cost_tie_margin)} more initial cost than the lowest-cost option.`,'report-tradeoff-summary'));
 else tradeoffHost.prepend(n('p','One saved option has both the lowest GWP and the lowest initial cost.','report-tradeoff-summary'));
 const changes=comparison.composition_changes??[];
 if(changes.length){const details=n('details'),list=n('ul');details.append(n('summary','Changed materials and thicknesses'),list);for(const change of changes){const fmt=v=>`${v.material_identity.permanent_object_id} v${v.material_identity.database_version}, ${v.registered_thickness_mm} mm`;list.append(n('li',`${change.display_name}: ${fmt(change.from_low_cost)} → ${fmt(change.to_low_gwp)}`));}tradeoffHost.append(details);}
 return true;
}
