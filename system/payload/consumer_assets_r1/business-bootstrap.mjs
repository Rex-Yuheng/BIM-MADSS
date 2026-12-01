import {mountBusinessPanel} from '/consumer-assets-r1/business-panel.mjs';
import {mountComponentWallPreview} from '/component-wall-preview.mjs';
import {sharedFiveHeatmap} from '/numeric-heatmap-client.mjs';
import {mountFrozenInputReferences} from '/frozen-input-reference-view.mjs';
import {fixed2} from '/format-result.mjs';
import {formatWallQuantity} from '/current-wall-reader.mjs';
import {mountFrozenPrimaryHeatmap} from '/frozen-primary-view.mjs';

const root=document.createElement('section');
root.id='project-business-entry';
const header=document.querySelector('header');
document.title='MAS 项目与整体外墙反馈';
const title=header?.querySelector('h1'), intro=header?.querySelector('.intro');
if(title) title.textContent='MAS 项目与外墙反馈';
if(intro) intro.textContent='项目情境 · 七角色工作流 · 整体构件与材料反馈';
if(header) header.after(root); else document.body.prepend(root);
const panel=mountBusinessPanel({root});
const fiveViewsHost=root.querySelector('.business-five-view-host');
const primaryRoot=document.createElement('div');(fiveViewsHost??root).append(primaryRoot);
const primary=mountFrozenPrimaryHeatmap({document,root:primaryRoot,fetch,formatGWP:fixed2});
const freezeActions=document.createElement('div');freezeActions.className='business-freeze-actions';
const freezeButton=document.createElement('button');freezeButton.type='button';
freezeButton.textContent='冻结当前输入（B 开始）';freezeButton.disabled=true;
const freezeNote=document.createElement('p');freezeNote.setAttribute('role','status');
freezeNote.textContent='保存当前四槽材料、原始数量和项目参数；环境值仍按原结果的适用范围显示。';
freezeActions.append(freezeButton,freezeNote);primary.section.querySelector('h2').after(freezeActions);
let completeContext=false,freezeBusy=false;
root.addEventListener('mas:project-context-state',event=>{completeContext=event.detail?.complete===true;freezeButton.disabled=freezeBusy||!completeContext;});
let pendingFreezeRequestId=null;
freezeButton.addEventListener('click',async()=>{
 if(freezeButton.disabled)return;freezeBusy=true;freezeButton.disabled=true;
 pendingFreezeRequestId??='web-start-b-'+crypto.randomUUID();
 freezeNote.textContent='正在保存实际输入…';
 try{
  const response=await fetch('/api/path-b/start',{method:'POST',headers:{'Content-Type':'application/json'},
   cache:'no-store',credentials:'same-origin',redirect:'error',body:JSON.stringify({request_id:pendingFreezeRequestId})});
  const value=await response.json();
  if(response.status===202){freezeNote.textContent='保存请求处理中。再次点击将读取同一请求的结果。';return;}
  if(!response.ok||value.owner_acceptance?.accepted_saved_by_original_owner!==true){if([409,422].includes(response.status))pendingFreezeRequestId=null;throw Error(value.detail??'当前输入未保存。');}
  pendingFreezeRequestId=null;await primary.observe();await panel.refresh();
  freezeNote.textContent='当前输入已保存。未匹配的环境结果与候选上下界保持空值。';
 }catch(error){freezeNote.textContent='保存暂未完成：'+error.message;}
 finally{freezeBusy=false;freezeButton.disabled=!completeContext;}
});
const packageDetails=document.createElement('details');packageDetails.className='retained-data-package-display';
const packageSummary=document.createElement('summary');packageSummary.textContent='数据包展示与追溯 · 原结果及范围';
const packageNote=document.createElement('p');packageNote.textContent='以下保留各材料原结果和数据包范围；它们不代表上方新冻结输入的完整外墙环境结果。';
packageDetails.append(packageSummary,packageNote);(fiveViewsHost??root).append(packageDetails);
if(sharedFiveHeatmap?.section) packageDetails.append(sharedFiveHeatmap.section);
await mountFrozenInputReferences({root:packageDetails,formatValue:fixed2,
 formatQuantity:material=>formatWallQuantity({si:{lexeme:material.quantity_value_lexeme,unit:material.quantity_unit}},'volume')});
mountComponentWallPreview({root:packageDetails});
await Promise.all([panel.ready,primary.ready]);

// Retain original reports and their IDs; make their historical scope explicit.
const details=document.createElement('details'); details.className='retained-material-results';
const summary=document.createElement('summary');
summary.textContent='展开原材料热力图、墙体观察与运行诊断';
details.append(summary); root.after(details);
const retain=()=>{
 for(const selector of ['.runtime-status','.web-overview','.mas-live-status','.current-wall-capture','#status','#content']) {
  const item=document.querySelector(selector);
  if(item&&!details.contains(item)) details.append(item);
 }
};
retain();
const observer=new MutationObserver(retain);
observer.observe(root.parentElement,{childList:true});
const style=document.createElement('style');
style.textContent=`body{max-width:1240px;margin:auto}main{padding:26px 34px 50px}.retained-material-results,.retained-data-package-display{margin:24px 0;border-top:1px solid #dfe6db;padding-top:14px}.retained-material-results>summary,.retained-data-package-display>summary{font-size:15px;font-weight:600;min-height:44px}.business-freeze-actions{display:flex;align-items:center;gap:12px;flex-wrap:wrap;margin:12px 0}.business-freeze-actions p{flex:1;min-width:220px}.component-geometry-preview{margin:16px 0;padding:16px;border:1px solid #dce3d7;border-radius:6px;background:#fafbf8}.component-geometry-preview canvas{display:block;max-width:100%;width:100%;height:220px}.component-geometry-preview figcaption{font-size:12px;line-height:1.6;color:#657369}.component-geometry-preview p{font-size:12px;color:#657369}.business-design-references{margin-top:16px;padding-top:12px;border-top:1px solid #e0e6db}.business-design-references p{margin-bottom:4px}@media(max-width:600px){main{padding:18px 16px 36px}}`;
document.head.append(style);
