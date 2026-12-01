// Presentation only: observes the original task and never submits work.
export function mountWorkbenchProgress(host, {document, now = () => Date.now() / 1000}) {
 const make=(tag,text,cls)=>{const n=document.createElement(tag);if(text!=null)n.textContent=text;if(cls)n.className=cls;return n;};
 const disclosure=make('details',null,'run-progress card'),summary=make('summary'),dot=make('span',null,'run-state-dot status-dot'),title=make('strong'),counts=make('span',null,'run-counts'),connection=make('span',null,'run-connection');
 const bar=make('progress',null,'run-overall-progress'),body=make('div',null,'run-progress-body'),detail=make('p',null,'run-progress-detail'),reason=make('p',null,'reason-text'),phases=make('div',null,'run-phase-list row-deck row-cards');
 const otherStages=make('details'),stageList=make('div',null,'run-phase-list');
 otherStages.append(make('summary','Processing details'),stageList);otherStages.hidden=true;
 summary.append(dot,title,counts,connection,bar);body.append(detail,reason,phases,otherStages);disclosure.append(summary,body);host.append(disclosure);
 dot.setAttribute('aria-hidden','true');
 disclosure.setAttribute('aria-label','Current analysis progress');title.setAttribute('role','status');bar.setAttribute('aria-label','Objects processed; result preparation and saving may continue');
 let previousKey=null,previousStatus=null,phaseSignature=null;
 const complete=new Set(['Completed','Completed with gaps']),attention=new Set(['Failed','Waiting for input','Outcome unknown']);
 function update(run,{connectionState='connecting',pending=false,snapshotMatches=true,instanceName='',modelReady=false,savedSnapshot=false}={}) {
  const key=run?JSON.stringify([run.scope,run.request_id,run.accepted_model_ref?.input_sha256]):pending?'pending':null;
  const status=run?.status??'Ready',active=status==='Running',paused=status==='Paused',done=complete.has(status),stopped=['Stopped','Ended'].includes(status);
  const stale=(active||paused)&&connectionState!=='connected';
  if(key!==previousKey||status!==previousStatus){if(attention.has(status))disclosure.open=true;else if(key!==previousKey)disclosure.open=false;previousKey=key;previousStatus=status;}
  disclosure.dataset.state=attention.has(status)?'attention':stale?'stale':active?'active':done?'complete':'idle';
  dot.dataset.state=attention.has(status)?'attention':stale?'paused':active?'active':done?'complete':stopped||paused?'paused':'idle';
  const observedTitle=run?.stop_requested===true?'Ending…':run?.pause_requested===true?'Pausing…':active?run.stage??status:status;
  title.textContent=run?(stale?`Last observed: ${observedTitle}`:observedTitle):pending?'Observing original request':modelReady?'Ready':connectionState==='connected'?'No model connected':'Connecting to current project';
  const processed=run?.processed,total=run?.total,known=Number.isInteger(total)&&total>0&&Number.isInteger(processed)&&processed>=0&&processed<=total;
  const recorded=run?.phases??{};
  const domains=[['ECO',recorded.ECO??recorded.LCC],['ENV',recorded.ENV],['SOC',recorded.SOC]];
  // SOC reports evidence coverage. The Owner publishes saved-ledger counts for ECO and ENV.
  const savedDomains=domains.filter(([name,phase])=>name!=='SOC'&&Number.isInteger(phase?.saved)).map(([name,phase])=>`${name} ${phase.saved} saved`);
  counts.textContent=run?[known?`${processed} / ${total} objects processed`:Number.isInteger(processed)?`${processed} objects processed`:'',...savedDomains,`${run.missing??0} with gaps`,run.failed?`${run.failed} failed`:null].filter(Boolean).join(' · '):pending?'Waiting for task status':modelReady?'Model loaded':'No analysis started';
  connection.textContent=run?.saved_summary||savedSnapshot?'Saved':connectionState==='connected'?'Live':`Connection ${connectionState}`;
  connection.dataset.state=connectionState;
  if(known){bar.max=total;bar.value=processed;}else{bar.removeAttribute('value');bar.removeAttribute('max');}
  bar.hidden=done||stopped&&processed===total||!known&&(!active||stale);
  const elapsed=Number.isFinite(run?.started_utc)?Math.max(0,Math.round((done||attention.has(status)||stopped||paused||stale?run.last_progress_utc??run.started_utc:now())-run.started_utc)):null;
  const since=Number.isFinite(run?.last_progress_utc)?Math.max(0,Math.round(now()-run.last_progress_utc)):null;
  const reference=run?.phases?.['Reference ranges'],rangeDone=reference?.processed??reference?.completed;
  const remaining=run?.remaining??(known?total-processed:null);
  const referencePending=run?.reference_pending??(Number.isSafeInteger(reference?.total)&&Number.isSafeInteger(rangeDone)?reference.total-rangeDone:null);
  detail.textContent=[!snapshotMatches?'Task snapshot differs from the displayed model':null,stale?'Current task status unavailable; saved results are retained':null,instanceName,elapsed==null?null:`${elapsed} s ${stale?'at last update':'elapsed'}`,active&&since!=null?`Last progress ${since} s ago`:null,known&&processed===total&&active&&!stale?'Objects processed; waiting for task completion':null,
   stopped&&remaining>0?`${remaining} objects remain unprocessed`:null,
   stopped&&referencePending>0?`${referencePending} reference ranges remain unprocessed`:null].filter(Boolean).join(' · ');
  detail.hidden=!detail.textContent;reason.textContent=run?.reason??'';reason.hidden=!reason.textContent;
  const signature=JSON.stringify([key,run?.phases??{},stale]);
  if(signature!==phaseSignature){
   phaseSignature=signature;phases.replaceChildren();stageList.replaceChildren();
   function addPhase(target,name,phase,tracksSaved){
    const phaseStatus=stale&&phase.status==='Running'?'Last observed: Running':phase.status;
    const row=make('div',null,'run-phase'),label=make('strong',name),state=make('span',phaseStatus,'phase-status'),track=make('progress'),text=make('small');
    const value=phase.processed??phase.completed??0,valid=Number.isInteger(phase.total)&&phase.total>0&&Number.isInteger(value)&&value>=0&&value<=phase.total;
    track.setAttribute('aria-label',`${name}: ${phaseStatus}`);if(valid){track.max=phase.total;track.value=value;}else track.hidden=phase.status!=='Running'||stale;
    text.textContent=[valid?`${value}/${phase.total} processed`:`${value} processed`,tracksSaved&&Number.isInteger(phase.saved)?`${phase.saved} saved`:null,phase.reused?`${phase.reused} reused`:null,phase.missing?`${phase.missing} with gaps`:null,phase.failed?`${phase.failed} failed`:null].filter(Boolean).join(' · ');
    row.append(label,state,track,text);target.append(row);
   }
   for(const [name,phase] of domains)if(phase)addPhase(phases,name,phase,name!=='SOC');
   for(const [name,phase] of Object.entries(recorded)){
    if(!['ECO','LCC','ENV','SOC'].includes(name)){
     addPhase(stageList,name,phase,false);
     if(attention.has(phase.status))otherStages.open=true;
    }
   }
   otherStages.hidden=!stageList.children.length;
   if(!phases.children.length)phases.append(make('p',run?.saved_summary?'Restored result. Stage history is available in Run details.':stopped?'The original task has stopped.':'Waiting for domain progress.','muted'));
  }
 }
 return {update,element:disclosure};
}
