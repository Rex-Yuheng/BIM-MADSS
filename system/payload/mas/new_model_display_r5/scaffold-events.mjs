export function validScaffoldEvents(events){
 if(!Array.isArray(events))return false;
 const ids=new Set(),occupied=new Set();
 for(const e of events){
  if(!e||Array.isArray(e)||Object.keys(e).sort().join(',')!=='component_category,description,enabled,event_id,facade_ids,weeks,year'
   ||typeof e.event_id!=='string'||!/^[A-Za-z0-9_.:-]{1,160}$/.test(e.event_id)||ids.has(e.event_id)
   ||!Number.isSafeInteger(e.year)||e.year<1||e.year>49||!['external_wall','window','roof'].includes(e.component_category)
   ||typeof e.description!=='string'||!e.description.trim()||e.description.length>256
   ||!Number.isSafeInteger(e.weeks)||e.weeks<0||typeof e.enabled!=='boolean'
   ||!Array.isArray(e.facade_ids)||!e.facade_ids.length||e.facade_ids.some(id=>typeof id!=='string'||!id)
   ||new Set(e.facade_ids).size!==e.facade_ids.length)return false;
  ids.add(e.event_id);
  if(e.enabled&&e.weeks>0)for(const facade of e.facade_ids){
   const key=JSON.stringify([e.year,facade]);if(occupied.has(key))return false;occupied.add(key);
  }
 }
 return true;
}

export function facadeModelObject(view,facade){
 const refs=facade?.native_identity_refs;
 if(!view||!Array.isArray(refs)||refs.length!==1)return null;
 const identity=refs[0];
 if(identity.document_unique_id!==view.native_document_unique_id)return null;
 const matches=(view.component_instances??[]).filter(row=>row.instance_id===identity.element_unique_id
  &&row.identity_binding?.document_id===identity.document_unique_id
  &&row.identity_binding?.element_unique_id===identity.element_unique_id
  &&row.identity_binding?.version_id===identity.version_guid);
 return matches.length===1?matches[0]:null;
}

export function mountScaffoldEvents(document,host,onChange,{facadeObject=()=>null,onShowFacade=()=>{}}={}){
 let events=[],facades=[],disabled=true;
 const n=(tag,text,cls)=>{const e=document.createElement(tag);if(text!=null)e.textContent=text;if(cls)e.className=cls;return e;};
 function changed(){onChange();}
 function render(){
  host.replaceChildren();
  const head=n('div',null,'scaffold-event-toolbar'),add=n('button','+ Add event');add.type='button';add.disabled=disabled||!facades.length;
  head.append(n('h3','Replacement events'),add);host.append(head);
  add.onclick=()=>{events.push({event_id:crypto.randomUUID(),year:45,component_category:'external_wall',description:'Exterior render replacement',facade_ids:facades.map(f=>f.facade_id),weeks:2,enabled:true});render();changed();};
  if(!events.length)host.append(n('p','No replacement scaffolding.','muted'));
  for(const [index,e] of events.entries()){
   const card=n('section',null,'scaffold-event'),bar=n('div',null,'scaffold-event-toolbar'),label=n('label'),enabled=n('input'),remove=n('button','Delete');
   enabled.type='checkbox';enabled.checked=e.enabled;enabled.disabled=disabled;enabled.onchange=()=>{e.enabled=enabled.checked;changed();};
   label.append(enabled,document.createTextNode('Event '+String(index+1).padStart(2,'0')));
   remove.type='button';remove.disabled=disabled;remove.className='scaffold-event-delete';remove.onclick=()=>{events.splice(index,1);render();changed();};bar.append(label,remove);card.append(bar);
   const fields=n('div',null,'scaffold-event-fields');
   for(const [key,title] of [['year','Year'],['component_category','Cost category'],['weeks','Weeks'],['description','Work description']]){
    const field=n('label',title),input=n(key==='component_category'?'select':'input');field.className='event-field-'+key;
    if(key==='component_category')for(const [value,text]of [['external_wall','External walls'],['window','Windows'],['roof','Roofs']]){const o=n('option',text);o.value=value;input.append(o);}
    else if(key==='year'||key==='weeks'){input.type='number';input.min=key==='year'?'1':'0';if(key==='year')input.max='49';input.step='1';input.required=true;}
    else {input.type='text';input.maxLength=256;input.required=true;}
    input.value=e[key];input.disabled=disabled;
    input.oninput=()=>{e[key]=key==='year'||key==='weeks'?(input.value===''?null:Number(input.value)):input.value;changed();};field.append(input);fields.append(field);
   }
   card.append(fields);
   const choices=n('fieldset',null,'scaffold-facade-options');choices.append(n('legend','Selected facades'));
   const available=new Map(facades.map(f=>[f.facade_id,f]));
   for(const id of e.facade_ids)if(!available.has(id))available.set(id,{facade_id:id,missing:true});
   for(const [i,f]of [...available.values()].entries()){
    const choice=n('label'),box=n('input');box.type='checkbox';box.checked=e.facade_ids.includes(f.facade_id);box.disabled=disabled;
    box.onchange=()=>{e.facade_ids=box.checked?[...e.facade_ids,f.facade_id]:e.facade_ids.filter(id=>id!==f.facade_id);changed();};
    const object=f.missing?null:facadeObject(f);
    const text=f.missing?'Unavailable facade':object?.display_name??f.display_name??`Facade ${i+1}`;
    choice.title=f.facade_id;
    choice.append(box,document.createTextNode(text+(f.area_lexeme!=null?' · '+Number(f.area_lexeme).toLocaleString('en',{maximumFractionDigits:2})+' m²':'')));choices.append(choice);
    if(object){const show=n('button','Show in model');show.type='button';show.className='scaffold-facade-show';show.onclick=()=>onShowFacade(f);choices.append(show);}
   }
   card.append(choices);host.append(card);
  }
 }
 return {
  read(){return structuredClone(events);},
  update(value,options,{reset=false,locked=false,initial=false}={}){
   facades=options??[];disabled=locked;
   if(reset){events=structuredClone(value??[]);if(value==null&&initial&&facades.length)events=[{event_id:crypto.randomUUID(),year:45,component_category:'external_wall',description:'Exterior render replacement',facade_ids:facades.map(f=>f.facade_id),weeks:2,enabled:true}];render();}
   else for(const input of host.querySelectorAll('input,select,button'))input.disabled=locked||(input.textContent==='+ Add event'&&!facades.length);
  },
  clear(){events=[];facades=[];disabled=true;render();}
 };
}
