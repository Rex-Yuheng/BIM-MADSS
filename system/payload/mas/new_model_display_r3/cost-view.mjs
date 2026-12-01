import {uiText, evidenceJson, englishDom} from './agent-run-model.mjs';
// Presentation only. Fees, quantities, event grouping and discounting remain
// the owning tool's original values; this module performs no cost arithmetic.
import {fixed2} from './format-result.mjs';
const SCHEMA='mas-current-design-eco-owner-return/0.1-source';
const THICKNESS_SCHEMA='mas-current-design-thickness-applicability/0.1-source';
const hash=value=>typeof value==='string'&&/^[a-f0-9]{64}$/.test(value);
const stable=value=>value&&typeof value==='object'?(Array.isArray(value)?'['+value.map(stable).join(',')+']':'{'+Object.keys(value).sort().map(key=>JSON.stringify(key)+':'+stable(value[key])).join(',')+'}'):JSON.stringify(value);
const same=(a,b)=>stable(a)===stable(b);
const currentPin=wall=>wall?.state?.owner_pin?.sha256;
const decimal=value=>typeof value==='string'&&/^-?(?:0|[1-9][0-9]*)(?:\.[0-9]+)?(?:[eE][+-]?[0-9]+)?$/.test(value)&&Number.isFinite(Number(value));
const zero=value=>decimal(value)&&Number(value)===0;
const phases={installation:'Initial installation',replacement:'Replacement'};
const operationNames={initial_installation:'Initial installation service',erection:'Scaffold erection',rental:'Scaffold weekly rental',scaffold_dismantling:'Scaffold dismantling',demolition:'Whole-wall demolition',disposal:'Disposal'};
const statusNames={calculated:'Calculated',not_required:'Service not required',included_in_other_service:'Included in another service',partial:'Some scopes available',unavailable:'Unavailable',invalid:'Input validation failed',owner_qualified_scoped_cost_evaluated:'Scoped cost evaluated'};

// Reuse the existing exact HALF_UP display formatter. Group its decimal text
// for German readers without converting the original lexeme to a JS Number.
export function displayDecimal(value,missing='—'){
 const lexeme=typeof value==='number'?String(value):value;
 if(!decimal(lexeme))return missing;
 const [whole,fraction]=fixed2(lexeme).split('.');
 return whole.replace(/\B(?=(\d{3})+(?!\d))/g,'.')+','+fraction;
}
// Quantities share the exact display rounding. A real nonzero quantity below
// the display resolution is explicitly bounded rather than displayed as zero.
// The exponent shift changes display units only; it never feeds owner inputs.
export function displayQuantity(value,unit='Unit not supplied',{compact=false}={}){
 const lexeme=typeof value==='number'?String(value):value;
 if(!decimal(lexeme))return 'Quantity unavailable';
 if(unit==='m')return displayThickness(lexeme);
 const shownUnit=({m2:'m²',m3:'m³'})[unit]??unit;
 const nonzero=/[1-9]/.test(lexeme.split(/[eE]/)[0]);
 if(fixed2(lexeme)==='0.00'&&nonzero)return (lexeme.startsWith('-')?'> -0,01':'< 0,01')+' '+shownUnit;
 let text=displayDecimal(lexeme);
 if(compact)text=text.replace(/,00$/,'').replace(/(,\d)0$/,'$1');
 return text+' '+shownUnit;
}
export function money(value,unit='EUR'){
 if(!decimal(value))return 'Unavailable';
 return displayDecimal(value)+' '+unit;
}
export function ecoKey(wall){return stable({wall:wall?.wall_unique_id,component:wall?.component_id,capture:wall?.state?.capture_pin,prepared:wall?.state?.preparation?.preparation_sha256,result:currentPin(wall)});}
export function buildEcoCommand(wall,requestId){
 const prepared=wall?.state?.preparation?.preparation_sha256,result=currentPin(wall);
 if(!/^[A-Za-z0-9_.:-]{1,160}$/.test(wall?.wall_unique_id??'')||!wall.state?.current_design||wall.state.status==='unavailable'||!hash(prepared)||!hash(result))return null;
 return {request_id:requestId,wall_unique_id:wall.wall_unique_id,expected_preparation_sha256:prepared,expected_current_design_result_sha256:result};
}
// The owner publishes one deterministic thickness decision. The page binds
// and projects that decision; it does not infer a product range or a price.
const thicknessDomains=['material_specification','environmental','installed_cost'];
const thicknessEligibility=['independent_env_eligible','installed_cost_eligible','joint_env_eco_eligible','optimization_thickness_eligible'];
const thicknessKinds=['fixed','range','not_thickness_limited','reference_only','unknown'];
const assessedSlots=decision=>decision?.slots?.filter(slot=>slot.assessment_status==='assessed')??[];
function unboundThickness(reason,packet=null,status='unavailable'){return {status,reason,packet,decision:null,bindings_match:false,read_starts_calculation:false};}
function bindThickness(wall,packet,fixture,source='eco'){
 const decision=packet?.material_thickness_applicability;
 if(!wall||!decision)return unboundThickness('CURRENT_DESIGN_THICKNESS_NOT_OBSERVED',decision??null);
 if(source==='eco'&&(packet.schema_version!==SCHEMA||packet.fixture_only!==fixture)||decision.schema_version!==THICKNESS_SCHEMA||decision.fixture_only!==fixture)return unboundThickness('CURRENT_DESIGN_THICKNESS_SCHEMA_OR_MODE_REQUIRED',decision);
 const effects=decision.read_effects;
 if(effects?.read_only!==true||effects.request_triggers_owner_read!==false||!['ECO_called','ENV_called','Store_called','Host_called','LLM_called'].every(key=>effects[key]===false))return unboundThickness('CURRENT_DESIGN_THICKNESS_READ_ONLY_CACHE_REQUIRED',decision);
 const state=wall.state;
 if(decision.wall_unique_id!==wall.wall_unique_id||!state?.capture_pin||!hash(state.preparation?.preparation_sha256)||!same(decision.capture_pin,state.capture_pin)||decision.preparation_sha256!==state.preparation.preparation_sha256||decision.current_design_result_sha256!==(currentPin(wall)??null))return unboundThickness('CURRENT_DESIGN_THICKNESS_INPUT_CHANGED',decision,'stale');
 if(!Array.isArray(decision.slots)||!decision.slots.length||!thicknessEligibility.every(key=>typeof decision.eligibility?.[key]==='boolean'))return unboundThickness('CURRENT_DESIGN_THICKNESS_DECISION_REQUIRED',decision);
 const selected=state.current_design?.selected_slots??state.preparation?.selected_slots??[];
 const identities=slots=>slots.map(slot=>stable({role:slot.role,member_record_id:slot.member_record_id??null,slot_instance_id:slot.slot_instance_id??null})).sort();
 if(!same(identities(selected),identities(decision.slots)))return unboundThickness('CURRENT_DESIGN_THICKNESS_SLOT_BINDING_CHANGED',decision,'stale');
 for(const slot of decision.slots){
  const result=slot.decision,observed=selected.find(row=>row.role===slot.role&&row.member_record_id===slot.member_record_id&&row.slot_instance_id===slot.slot_instance_id);
  if(slot.assessment_status==='not_assessed_here'){
   if(result!==null||slot.current_thickness_m_lexeme!==observed?.project_quantity?.thickness_m_lexeme||decision.scope?.unassessed_slots_policy!=='reuse_existing_owner_qualification')return unboundThickness('CURRENT_DESIGN_THICKNESS_DECISION_REQUIRED',decision);
   continue;
  }
  if(slot.assessment_status!=='assessed')return unboundThickness('CURRENT_DESIGN_THICKNESS_DECISION_REQUIRED',decision);
  if(result?.schema_version!=='mas-thickness-applicability/0.1-source'||result.current_thickness?.unit!=='m'||result.current_thickness.value_lexeme!==observed?.project_quantity?.thickness_m_lexeme||!decimal(result.current_thickness.value_lexeme)||!thicknessDomains.every(key=>['applicable','mismatch','evidence_missing'].includes(result[key]?.status)&&thicknessKinds.includes(result[key]?.kind)&&result[key].applicable===(result[key].status==='applicable'))||!thicknessEligibility.every(key=>typeof result.eligibility?.[key]==='boolean'))return unboundThickness('CURRENT_DESIGN_THICKNESS_DECISION_REQUIRED',decision);
  if(result.eligibility.joint_env_eco_eligible&& !thicknessDomains.every(key=>result[key].applicable)||result.eligibility.optimization_thickness_eligible&& !thicknessDomains.every(key=>result[key].applicable)||result.eligibility.independent_env_eligible&&(!result.environmental.applicable||result.material_specification.status==='mismatch')||result.eligibility.installed_cost_eligible&&(!result.installed_cost.applicable||result.material_specification.status==='mismatch'))return unboundThickness('CURRENT_DESIGN_THICKNESS_DECISION_REQUIRED',decision);
 }
 const assessed=assessedSlots(decision);
 if(!assessed.length||!same([...new Set(assessed.map(slot=>slot.role))].sort(),[...(decision.scope?.assessed_roles??[])].sort())||!thicknessEligibility.every(key=>decision.eligibility[key]===assessed.every(slot=>slot.decision.eligibility[key])))return unboundThickness('CURRENT_DESIGN_THICKNESS_DECISION_REQUIRED',decision);
 return {status:'bound',reason:null,packet:decision,decision,bindings_match:true,read_starts_calculation:false};
}
export function bindThicknessApplicability(wall,packet){return bindThickness(wall,packet,false);}
export function bindThicknessApplicabilityFixture(wall,packet){return bindThickness(wall,packet,true);}
export function bindStateThicknessApplicability(wall){return bindThickness(wall,wall?.state,false,'state');}
export function bindStateThicknessApplicabilityFixture(wall){return bindThickness(wall,wall?.state,true,'state');}
export function unconfirmedThicknessRead(view){
 if(view?.status==='bound'&&assessedSlots(view.decision).some(slot=>thicknessDomains.some(key=>slot.decision[key].status==='mismatch')))return {...view,status:'read_unconfirmed',reason:'CURRENT_DESIGN_THICKNESS_READ_NOT_CONFIRMED'};
 return unboundThickness('CURRENT_DESIGN_THICKNESS_READ_NOT_CONFIRMED',view?.packet??null);
}
export function thicknessOperationEligibility(view,key){
 if(view?.status!=='bound'||!thicknessEligibility.includes(key))return 'unknown';
 if(view.decision.eligibility[key]===true)return 'eligible';
 const domains=key==='independent_env_eligible'?['material_specification','environmental']:key==='installed_cost_eligible'?['material_specification','installed_cost']:thicknessDomains;
 return assessedSlots(view.decision).some(slot=>domains.some(domain=>slot.decision[domain].status==='mismatch'))?'blocked':'unknown';
}
export function buildEligibleEcoCommand(wall,requestId,thicknessView){
 return thicknessOperationEligibility(thicknessView,'installed_cost_eligible')==='eligible'?buildEcoCommand(wall,requestId):null;
}
export function thicknessReasonText(reason){
 const known={MATERIAL_THICKNESS_SPECIFICATION_MISMATCH:'Actual thickness does not match the bound material specification.',ENVIRONMENTAL_THICKNESS_APPLICABILITY_MISMATCH:'Actual thickness is outside the supported ENV source use.',ENV_SOURCE_APPLICATION_THICKNESS_MISMATCH:'Actual thickness is outside the reviewed ENV application conditions. Bind source-use qualification for this actual thickness.',INSTALLED_COST_THICKNESS_MISMATCH:'Actual thickness does not match the installation quotation applicability.',MATERIAL_THICKNESS_SPECIFICATION_EVIDENCE_MISSING:'The source does not establish the formal material thickness applicability.',ENVIRONMENTAL_THICKNESS_APPLICABILITY_EVIDENCE_MISSING:'ENV thickness applicability evidence is incomplete.',INSTALLED_COST_THICKNESS_APPLICABILITY_EVIDENCE_MISSING:'A matching quotation for this product and actual thickness is incomplete.',CURRENT_DESIGN_THICKNESS_NOT_OBSERVED:'No thickness decision for these current inputs. Constraint compliance is not inferred.',CURRENT_DESIGN_THICKNESS_INPUT_CHANGED:'The thickness decision belongs to previous inputs. Current eligibility is unconfirmed.',CURRENT_DESIGN_THICKNESS_SLOT_BINDING_CHANGED:'The thickness decision material identity differs from this object slot.',CURRENT_DESIGN_THICKNESS_SCHEMA_OR_MODE_REQUIRED:'Thickness-decision source format or mode is unconfirmed.',CURRENT_DESIGN_THICKNESS_READ_ONLY_CACHE_REQUIRED:'The thickness decision is not confirmed as a read-only published record.',CURRENT_DESIGN_THICKNESS_DECISION_REQUIRED:'The current thickness decision is incomplete; unknown fields cannot become passed checks.'};
 if(known[reason])return known[reason];
 if(reason==='CURRENT_DESIGN_THICKNESS_READ_NOT_CONFIRMED')return 'Thickness read unconfirmed. A previous mismatch for the same inputs remains visible; no execution eligibility is added.';
 if(typeof reason==='string'&&reason.includes('REFERENCE_ONLY'))return 'The source gives reference thickness only, not a valid product or quotation range.';
 if(typeof reason==='string'&&reason.includes('PRICE')&&reason.includes('MODEL'))return 'The source gives no pricing model for this thickness. Do not extrapolate quotation prices by thickness.';
 if(typeof reason==='string'&&reason.endsWith('_EVIDENCE_MISSING'))return 'Thickness applicability evidence is incomplete for this scope.';
 return typeof reason==='string'?reason:'Thickness applicability evidence is incomplete.';
}
function unavailable(reason,packet=null,status='unavailable'){return {status,reason,eco:null,packet,bindings_match:false,read_starts_calculation:false,cross_wall_sum_performed:false};}
function bind(wall,packet,fixture){
 if(!wall)return unavailable('CURRENT_DESIGN_ECO_SELECTED_WALL_REQUIRED',packet);
 if(!packet)return unavailable('CURRENT_DESIGN_ECO_NOT_OBSERVED');
 if(packet.schema_version!==SCHEMA)return unavailable('CURRENT_DESIGN_ECO_OWNER_SCHEMA_REQUIRED',packet);
 if(packet.fixture_only!==fixture)return unavailable('CURRENT_DESIGN_ECO_FIXTURE_MODE_MISMATCH',packet);
 const effects=packet.read_effects;
 if(!effects||effects.read_only!==true||effects.request_triggers_owner_read!==false||!['ECO_called','ENV_called','Store_called','Host_called','LLM_called'].every(key=>effects[key]===false))return unavailable('CURRENT_DESIGN_ECO_READ_ONLY_CACHE_REQUIRED',packet);
 if(packet.wall_unique_id!==wall.wall_unique_id)return unavailable('CURRENT_DESIGN_ECO_WALL_CHANGED',packet,'stale');
 const eco=packet.eco,scopes=eco?.scope_results??{};
 const hasAmounts=eco?.ECO_value!==null&&eco?.ECO_value!==undefined||eco?.ECO_NPV_value!==null&&eco?.ECO_NPV_value!==undefined||Object.values(scopes).some(scope=>scope?.calculated===true||scope?.value_lexeme!==null&&scope?.value_lexeme!==undefined);
 // Missing-use/cache observations have no numeric claim and may lack pins.
 if(packet.status==='unavailable'&&!hasAmounts)return unavailable(packet.reason??eco?.blocking_reasons?.join(' · ')??'CURRENT_DESIGN_ECO_NOT_AVAILABLE',packet);
 const expected=wall.state,prepared=expected?.preparation?.preparation_sha256;
 if(!expected?.current_design||!hash(prepared)||!hash(currentPin(wall))||packet.component_id!==wall.component_id||!same(packet.owner_scope,wall.owner_scope)||!same(packet.capture_pin,expected.capture_pin)||packet.preparation_sha256!==prepared||packet.current_design_result_sha256!==currentPin(wall))return unavailable('CURRENT_DESIGN_ECO_CAPTURE_PREPARATION_OR_RESULT_CHANGED',packet,'stale');
 if(!eco||typeof eco!=='object'||packet.status==='stale'||packet.stale===true)return unavailable(packet.reason??'CURRENT_DESIGN_ECO_STALE_OR_MISSING',packet,'stale');
 return {status:packet.status,reason:packet.reason,eco,packet,bindings_match:true,fixture_only:fixture,read_starts_calculation:false,cross_wall_sum_performed:false};
}
export function bindEcoObservation(wall,packet){return bind(wall,packet,false);}
export function bindEcoObservationFixture(wall,packet){return bind(wall,packet,true);}
export function unavailableCostRead(packet=null){return unavailable('CURRENT_DESIGN_ECO_READ_NOT_CONFIRMED',packet);}

// Keep the same HTTP body for the ordinary view and exact provenance. Parsing
// it for display bindings must not rewrite large file identities in the trace.
export async function readEcoResponse(response){
 const rawPacket=await response.text();return {packet:JSON.parse(rawPacket),rawPacket};
}
export function formatCostTrace(view,ownerPacketRaw=null){
 const metadata={status:view.status,reason:view.reason,bindings_match:view.bindings_match,read_starts_calculation:false,cross_wall_sum_performed:false,presentation_only:true,original_response_retained_separately:typeof ownerPacketRaw==='string',cost_representation:view.packet?.cost_representation??null,combined_cost_status:'unavailable_overlap_unknown'};
 if(ownerPacketRaw!==null){try{if(typeof ownerPacketRaw!=='string'||!same(JSON.parse(ownerPacketRaw),view.packet))throw Error('ECO_TRACE_RESPONSE_MISMATCH');metadata.owner_response_binding_confirmed=true;}catch{return evidenceJson({...metadata,owner_response_binding_confirmed:false,trace_reason:'EXACT_OWNER_RESPONSE_TEXT_NOT_CONFIRMED',owner_observation:null});}}
 return evidenceJson({...metadata,owner_observation:view.packet});
}

export function noAccessPhase(view,phase){
 const scope=view.eco?.scope_results?.scaffolding?.phases?.[phase],events=view.packet?.access_events?.filter(event=>event.phase===phase)??[];
 return !!scope&&scope.status==='not_required'&&scope.calculated===true&&scope.reason==='EXACT_OWNER_ACCESS_NOT_REQUIRED_DECISION'&&zero(scope.amount_real_lexeme??scope.value_lexeme)&&Array.isArray(scope.lines)&&scope.lines.length===0&&events.length>0&&events.every(event=>event.access_required===false&&Array.isArray(event.services)&&event.services.length===0);
}
function amount(scope){return scope?.calculated===true?scope.amount_real_lexeme??scope.value_lexeme:null;}
function npv(scope){return scope?.calculated===true&&(scope.npv_status==='calculated'||scope.value_basis==='maintenance_sensitivity_NPV_at_its_exact_scoped_real_rate')?scope.npv_value_lexeme:null;}
function reasonText(reason){
 const known={CURRENT_DESIGN_ECO_NOT_EXECUTED:'The cost tool has not executed for this object.',CURRENT_DESIGN_ECO_NEW_USE_NOT_BOUND:'The formal cost-use entry is not bound for this object.',CURRENT_DESIGN_ECO_CACHE_IS_FOR_PREVIOUS_CAPTURE:'Cost belongs to an earlier capture. Current cost is unavailable.',CURRENT_DESIGN_ECO_CAPTURE_PREPARATION_OR_RESULT_CHANGED:'Capture, preparation or result changed. Previous cost remains as historical evidence.',CURRENT_DESIGN_ECO_READ_NOT_CONFIRMED:'Current cost read is unconfirmed. Previous observations remain as historical evidence.',NEW_MODEL_REPLACEMENT_EXPENDITURE_SOURCE_NOT_BOUND:'Replacement-expenditure price source is not bound.',EXACT_SCOPED_COST_DISCOUNT_CONTEXT_NOT_BOUND:'No applicable independent discount basis is bound for this scope.',CURRENT_DESIGN_COST_THICKNESS_BLOCKED:'The material specification or quotation mismatches current thickness. This amount is not eligible as current cost; the original record is retained.'};
 if(known[reason])return known[reason];
 if(typeof reason==='string'&&reason.includes('THICKNESS'))return thicknessReasonText(reason);
 if(reason?.startsWith('CURRENT_DESIGN_INSTALLED_SERVICE_SOURCE_NOT_BOUND:'))return 'The selected material installation price is not bound. C0 and dependent maintenance amounts are unavailable.';
 return known[reason]??'Inputs or sources are incomplete for this scope. See its evidence references.';
}
function sourceYear(line){
 const value=Object.hasOwn(line,'source_price_date_or_year')?line.source_price_date_or_year:line.price?.price_date_or_year;
 return typeof value==='string'||typeof value==='number'?String(value):'Source price date unknown';
}
const node=(document,tag,text,cls)=>{const value=document.createElement(tag);if(text!==undefined)value.textContent=uiText(text);if(cls)value.className=cls;return value;};
export function displayThickness(value){
 if(!decimal(value))return 'Actual thickness unknown';
 const [mantissa,exponent='0']=value.split(/[eE]/);
 return displayQuantity(mantissa+'e'+String(Number(exponent)+3),'mm',{compact:true});
}
export function materialBindingImpacts(view){return ['bound','read_unconfirmed'].includes(view?.status)&&view.bindings_match===true?assessedSlots(view.decision).filter(slot=>slot.decision.material_specification.status==='mismatch').map(slot=>slot.role):[];}
export function environmentalBindingImpacts(view){return ['bound','read_unconfirmed'].includes(view?.status)&&view.bindings_match===true?assessedSlots(view.decision).filter(slot=>slot.decision.material_specification.status==='mismatch'||slot.decision.environmental.status==='mismatch').map(slot=>slot.role):[];}
function declaredThickness(value,domain=null){
 if(!value)return 'Unknown; valid thickness range not declared';
 if(value.kind==='fixed'&&decimal(value.fixed_m_lexeme))return (domain==='material_specification'&&(value.basis==='reviewed_application'||value.condition_scope==='selected_physical_specification')?'Reviewed physical specification thickness ':value.basis==='reviewed_application'||value.condition_scope==='source_condition'?'Reviewed source-application thickness ':domain==='installed_cost'?'Quotation thickness ':domain==='environmental'?'Source-use thickness ':'Fixed specification ')+displayThickness(value.fixed_m_lexeme);
 if(value.kind==='range'&&decimal(value.minimum_m_lexeme)&&decimal(value.maximum_m_lexeme))return 'Declared range '+displayThickness(value.minimum_m_lexeme)+' – '+displayThickness(value.maximum_m_lexeme);
 if(value.kind==='not_thickness_limited')return 'Source explicitly declares no thickness restriction';
 if(value.kind==='reference_only')return (decimal(value.reference_m_lexeme)?'Reference thickness '+displayThickness(value.reference_m_lexeme)+'；':'')+'Valid thickness range not declared';
 return (decimal(value.reference_m_lexeme)?'Source reference thickness '+displayThickness(value.reference_m_lexeme)+'；':'')+'Unknown; valid thickness range not declared';
}
function thicknessDomainCell(document,value,domain){
 const cell=node(document,'td',declaredThickness(value,domain));
 cell.append(node(document,'small',({applicable:'Source thickness conditions met',mismatch:'Thickness mismatch',evidence_missing:'Thickness evidence needed'}[value?.status]??'Thickness applicability not observed')));
 for(const reason of value?.reason_codes??[])cell.append(node(document,'small',thicknessReasonText(reason)));
 if(domain==='material_specification'&&value?.condition_scope==='selected_physical_specification')cell.append(node(document,'small','Applies only to the bound material/application specification. No full manufacturer SKU range is inferred.'));
 cell.append(node(document,'small',value?.source_refs?.length?'Original sources and field paths are in the evidence.':'Thickness specification source not supplied.'));
 return cell;
}
export function ecoEligibilityNotice(view){
 const status=thicknessOperationEligibility(view,'installed_cost_eligible');
 if(status==='eligible')return 'Installation-cost thickness conditions are met. Full execution eligibility remains with the current owner binding.';
 if(status==='blocked')return 'Cost action unavailable: specification or quotation mismatches actual thickness. Bind a quotation for this product and actual thickness; do not scale prices linearly.';
 return 'Cost action unavailable: quotation thickness applicability is unconfirmed. Missing evidence or an unexecuted check does not establish a passed constraint.';
}
export function renderThicknessApplicability(view,{document,wall,summary,rows,eligibility,next,trace,review=null,roleLabels={}}){
 const raw=view?.decision,impacted=environmentalBindingImpacts(view),materialImpacted=materialBindingImpacts(view);
 const slots=raw?.slots??(wall?.state?.current_design?.selected_slots??wall?.state?.preparation?.selected_slots??[]).map(slot=>({...slot,decision:null}));
 summary.textContent=raw?(impacted.length?(materialImpacted.length?'Material specification':'ENV source-use conditions')+' mismatch actual thickness. Saved ENV for affected slots and the whole remains historical; it is not a currently eligible material assessment.':raw.eligibility.joint_env_eco_eligible?'Thickness conditions checked. Full scientific qualification and execution remain defined by each original owner record.':'Thickness has mismatches or missing evidence. ENV, ECO and joint-comparison eligibility are reported separately.'):thicknessReasonText(view?.reason);
 if(view?.status==='read_unconfirmed')summary.textContent=thicknessReasonText(view.reason)+' '+summary.textContent;
 summary.className='notice'+(impacted.length?' error':'');
 const tableRows=slots.map(slot=>{const row=node(document,'tr'),name=node(document,'td',roleLabels[slot.role]??slot.role);name.append(node(document,'small',slot.member_record_id??'Permanent ID not supplied'));const current=slot.decision?.current_thickness?.value_lexeme??slot.current_thickness_m_lexeme??slot.project_quantity?.thickness_m_lexeme,thickness=node(document,'td',displayThickness(current));thickness.title=decimal(current)?displayThickness(current)+'; display-unit conversion only; original precision retained in the evidence':'Native thickness not supplied';row.append(name,thickness,...thicknessDomains.map(key=>slot.assessment_status==='not_assessed_here'?node(document,'td','This supplement does not assess this slot. Retain its original owner qualification.'):thicknessDomainCell(document,slot.decision?.[key],key)));return row;});
 if(!tableRows.length){const row=node(document,'tr'),cell=node(document,'td','No published material thickness for this object. Product or quotation ranges are not inferred.');cell.colSpan=5;row.append(cell);tableRows.push(row);}rows.replaceChildren(...tableRows);
 const items=[['Independent ENV','independent_env_eligible','Saved ENV retains its original values, units, scopes and owning records.'],['Installation cost · ECO','installed_cost_eligible','No installation price is borrowed from another object or thickness. Scaffold and whole-wall services retain their independent historical scopes.'],['Joint ENV/ECO comparison and optimisation','joint_env_eco_eligible','Material, ENV and quotation thickness must all apply. Passing thickness does not activate formal search or produce a recommendation.']];
 eligibility.replaceChildren(...items.map(([title,key,note])=>{const card=node(document,'article'),state=thicknessOperationEligibility(view,key);card.dataset.eligibilityKey=key;card.dataset.eligibilityStatus=state;card.append(node(document,'h3',title),node(document,'strong',({eligible:'Thickness conditions met',blocked:'Thickness mismatch · Affected',unknown:'Evidence needed; pass not inferred'}[state])),node(document,'p',note));if(key==='joint_env_eco_eligible')card.append(node(document,'p','Optimisation thickness conditions: '+({eligible:'Met',blocked:'Not met',unknown:'Evidence needed'}[thicknessOperationEligibility(view,'optimization_thickness_eligible')])+'; formal search remains frozen.'));return card;}));
 const requests=raw?.data_quality?.reviews?.flatMap(review=>review.evidence_requests??[])??[];
 const requiredInputs={material_specification:'Bind formal product/application thickness semantics. Fixed dimensions, ranges or unrestricted use must be explicit in the source.',environmental:'Bind independent ENV applicability for this material, native quantities and actual thickness. Reference thickness or a cubic-metre unit alone does not establish applicability.',installed_cost:'Bind an installation quotation for this product and thickness, or an explicit applicable pricing model. No scaling or interpolation is assumed.'};
 const messages=[...new Set(requests.map(request=>requiredInputs[request.domain]??request.required_input).filter(value=>typeof value==='string'&&value))];
 const costMismatch=assessedSlots(raw).filter(slot=>slot.decision.installed_cost.status==='mismatch');
 if(costMismatch.length)messages.unshift(...costMismatch.map(slot=>(roleLabels[slot.role]??slot.role)+': current '+displayThickness(slot.decision.current_thickness.value_lexeme)+', '+declaredThickness(slot.decision.installed_cost,'installed_cost')+'; a matching quotation for this product and actual thickness is needed. Original prices cannot be scaled linearly.'));
 if(materialImpacted.length)messages.unshift('Bind a material specification matching actual thickness. Original ENV files, values and colours remain unchanged; affected displays retain their source scope.');
 else if(impacted.length)messages.unshift('Bind ENV source-use qualification for actual thickness. An application restriction is not necessarily a fixed manufacturer dimension. Original ENV remains in the evidence.');
 next.textContent=messages.length?'Required inputs: '+messages.join(' '):raw?'Thickness conditions create no new price, model edit or full admission.':'Required inputs: Formal material specification, ENV applicability evidence and a matching installation quotation.';
 const constraint=raw?.constraint_decision,dq=raw?.data_quality;
 if(review)review.textContent='Path A deterministic checks; the Constraint role uses the same decision. Technical thickness ConstraintDecision: '+({pass:'This check passed',fail:'Source thickness binding mismatch',unknown:'Evidence still needed'}[constraint?.status]??'Not observed')+' (technical source binding only; not regulatory compliance). Data Quality: '+(typeof dq?.status==='string'?dq.status:raw?'Source gaps and requests recorded separately':'Not observed')+'; expand the evidence for details. These services do not start Agents or LLMs or establish role production qualification.';
 trace.textContent=evidenceJson({status:view?.status,reason:view?.reason,bindings_match:view?.bindings_match??false,claim_ceiling:'technical_source_thickness_binding_only_not_project_compliance_or_runtime_qualification',constraint_decision:constraint??null,data_quality:dq??null,owner_thickness_observation:raw??view?.packet??null});
 return {eco_command_reason:ecoEligibilityNotice(view),material_binding_impacts:impacted};
}
function moneyNode(document,value,unit='EUR'){
 const valueNode=node(document,'span',money(value,unit),'amount');valueNode.title=decimal(value)?'Displayed value '+money(value,unit)+'; original precision retained in the evidence':'Original value not supplied';valueNode.title=uiText(valueNode.title);return valueNode;
}
function linesTable(document,lines){
 const wrap=node(document,'div',undefined,'table-wrap'),table=node(document,'table'),head=node(document,'thead'),hr=node(document,'tr');
 for(const label of ['Service / event year','Native billed quantity','Original Mittel price / unit','Undiscounted event cost','Present value','Original price source'])hr.append(node(document,'th',label));head.append(hr);table.append(head);const body=node(document,'tbody');
 for(const line of lines??[]){const row=node(document,'tr'),ops=line.operations?.map(operation=>operationNames[operation]??operation).join(' and '),name=operationNames[line.operation]??ops??'Original service';row.append(node(document,'td',name+(line.slot_id?' · '+line.slot_id:'')+' · Year '+(line.event_year??'Unknown')+''));
  const quantity=line.billed_native_quantity??line.quantity??line.native_quantity,q=node(document,'td',displayQuantity(quantity?.value_lexeme,quantity?.unit??'Unit not supplied'));q.title=quantity?.value_lexeme!==null&&quantity?.value_lexeme!==undefined?displayQuantity(quantity.value_lexeme,quantity.unit??'Unit not supplied')+'; original precision retained in the evidence':'Quantity unavailable';if(line.billing_multiplier_lexeme!==undefined)q.append(node(document,'small','Billing multiplier '+displayDecimal(line.billing_multiplier_lexeme)));row.append(q);
  const price=node(document,'td'),field=line.price?.amount_field??line.source_amount_field,net=line.price?.net_basis==='net'||line.source_price_context?.net_or_gross==='net'||line.source_price_context?.tax_basis==='net_excluding_MwSt';price.append(moneyNode(document,line.price?.value_lexeme??line.source_price_lexeme,line.price?.unit??(line.source_native_unit?'EUR/'+line.source_native_unit:'Unit not supplied')));if(field)price.append(node(document,'small',field+' · '+(net?'Net price':'Tax basis in original source')));row.append(price);
  const fee=node(document,'td');fee.append(moneyNode(document,line.amount_real_lexeme??line.value_lexeme??line.amount_lexeme,line.unit??'EUR'));row.append(fee);const present=node(document,'td');present.append(moneyNode(document,line.present_value_lexeme,line.unit??'EUR'));row.append(present);
  const source=node(document,'td',(line.source_position??line.cost_service_id??line.service_line_id??'Original position not supplied')+' · '+sourceYear(line),'cost-source');if(line.source_price_index_update_applied===false)source.append(node(document,'small','Original price; no index update'));row.append(source);body.append(row);
 }table.append(body);wrap.append(table);return wrap;
}
function scopeHeader(document,title,scope){
 const article=node(document,'article',undefined,'cost-scope'),header=node(document,'header');header.append(node(document,'h3',title),node(document,'p',(statusNames[scope?.status]??'Unavailable')+(scope?.reason?' · '+reasonText(scope.reason):'')));article.append(header);return article;
}
function basis(document,scope){
 const p=node(document,'p',undefined,'phase-amount');p.append(node(document,'span','Undiscounted event cost: '),moneyNode(document,amount(scope),scope?.unit??'EUR'),node(document,'span',' · Present value: '),moneyNode(document,npv(scope),scope?.unit??'EUR'));return p;
}
function renderServiceSources(document,source,packet){
 source.replaceChildren(node(document,'span','Selected source services (source prices; not confirmation of calculated object cost): '));
 for(const [key,title] of [['access_erection','Scaffold erection'],['access_dismantling','Scaffold dismantling'],['access_rental','Scaffold weekly rental']]){
  const value=packet.original_service_positions?.[key],originalClass=typeof value?.position_text==='string'?value.position_text.match(/Lastklasse\s+\d+\s*,?\s*W\d+/i)?.[0]:null;
  const row=node(document,'span',title+' · '+(originalClass??'Original class not supplied')+' · ','cost-service-source');
  row.append(moneyNode(document,value?.Mittel,value?.native_unit?'EUR/'+value.native_unit:'Unit not supplied'),node(document,'span',' · '+(value?.position_id??'Original position not supplied')+' · '+(typeof value?.price_date_or_year==='string'||typeof value?.price_date_or_year==='number'?value.price_date_or_year:'Source price date unknown')));
  row.title=uiText(value?.position_text??'Full service boundary not observed');source.append(row);
 }
 const quantity=packet.scaffold_quantity_binding;
 source.append(node(document,'span',quantity?.area_lexeme!==undefined?'Scaffold billed area for this object: '+displayQuantity(quantity.area_lexeme,quantity.unit??'Unit not supplied')+'; one physical event covers the four slots; each service is counted once.':'Scaffold billed area not supplied for this object.','cost-service-source'));
}
function persistenceText(value){
 if(!value)return 'Session cost; persistence unrecorded.';
 if(value.status==='saved')return value.idempotent_replay===true?'Original saved Store record read back. This read performs no write.':'Original Store persistence confirmed; record identity and original bytes are referenced in the evidence.';
 if(value.status==='restored')return 'Original object cost restored from the same Store. Original bytes and bindings are referenced in the evidence.';
 if(value.status==='stale')return 'The saved record belongs to other inputs; it does not establish current cost persistence.';
 return 'Object cost persistence in the Store is unconfirmed. Browser cache does not establish a saved result.';
}

export function renderCostView(view,{document,summary,details,trace,source,ownerPacketRaw=null,thicknessView=null}){
 summary.textContent=view.eco?'Object cost-tool state: '+(statusNames[view.status]??view.status)+'. Amounts are rounded only for display. Each object remains an independent comparison scenario.':reasonText(view.reason);
 if(thicknessView?.status==='bound'&&thicknessOperationEligibility(thicknessView,'installed_cost_eligible')!=='eligible')summary.textContent+=' '+ecoEligibilityNotice(thicknessView);
 details.replaceChildren();source.textContent='Original scaffold-system source information not observed.';
 trace.textContent=formatCostTrace(view,ownerPacketRaw);
 if(!view.eco){if(view.packet?.original_service_positions)renderServiceSources(document,source,view.packet);details.append(node(document,'p','Current cost unavailable. Historical amounts are not copied and missing fields are not zero.','cost-boundary'));return;}
 const eco=view.eco,originalScopes=eco.scope_results??{},blocked=thicknessOperationEligibility(thicknessView,'installed_cost_eligible')==='blocked',suppressed=scope=>({...scope,status:'unavailable',calculated:false,reason:'CURRENT_DESIGN_COST_THICKNESS_BLOCKED',lines:[],value_lexeme:null,amount_real_lexeme:null,npv_value_lexeme:null,annual_amount_lexeme:null}),scopes=blocked?{...originalScopes,initial_installation:suppressed(originalScopes.initial_installation),replacement:suppressed(originalScopes.replacement),maintenance:suppressed(originalScopes.maintenance)}:originalScopes,cards=node(document,'div',undefined,'cost-summary');
 if(blocked)details.append(node(document,'p','Thickness mismatch affects installation, replacement and dependent maintenance. Their current amounts are unavailable. Scaffold and whole-wall services retain only their own original scopes; the original cost record remains in the evidence.','cost-boundary'));
 renderServiceSources(document,source,view.packet);
 details.append(node(document,'p',persistenceText(view.packet.persistence),'cost-boundary'));
 for(const [title,value,note] of [['Combined installation and access total',null,'Unavailable: overlap between the original installation prices and the separate access estimate is unresolved.'],['Combined present value',null,'Independent service amounts do not establish an additive or full lifecycle total.'],['Maintenance-sensitivity present value',npv(scopes.maintenance),'Independent scope; excluded from the main total.']]){const card=node(document,'article'),strong=node(document,'strong');strong.append(moneyNode(document,typeof value==='number'?String(value):value));card.append(node(document,'h3',title),strong,node(document,'p',note));cards.append(card);}details.append(cards);
 const install=scopes.initial_installation,initial=scopeHeader(document,'Installed-service cost reference · Original complete Mittel (C0)',install);initial.append(basis(document,install));if(install?.lines?.length)initial.append(linesTable(document,install.lines));details.append(initial);
 const scaffold=scopes.scaffolding,access=scopeHeader(document,'Scaffold-service estimate · Reported separately',scaffold);access.append(node(document,'p','One compatible scaffold package serves the wall once per actual event. This estimate is not added to the installation reference while overlap is unknown.'));access.append(basis(document,scaffold));
 for(const [phase,title] of Object.entries(phases)){const part=scaffold?.phases?.[phase],heading=node(document,'h4',title+' · '+(part?.weeks??'Unknown')+' weeks');access.append(heading);if(noAccessPhase(view,phase)){const p=node(document,'p','No scaffold access · ');p.append(moneyNode(document,part.amount_real_lexeme??part.value_lexeme),node(document,'span',' (original event explicitly requires no access)'));access.append(p);}else{access.append(basis(document,part));if(part?.reason)access.append(node(document,'p',reasonText(part.reason)));if(part?.lines?.length)access.append(linesTable(document,part.lines));}}
 details.append(access);
 const demolition=scopes.whole_wall_demolition,terminal=scopeHeader(document,'End-of-life whole-wall demolition and disposal · Independent service',demolition);terminal.append(basis(document,demolition));if(demolition?.lines?.length)terminal.append(linesTable(document,demolition.lines));details.append(terminal);
 const replacement=scopes.replacement,replace=scopeHeader(document,'Replacement expenditure · Independent scope',replacement);replace.append(basis(document,replacement));if(replacement?.lines?.length)replace.append(linesTable(document,replacement.lines));details.append(replace);
 const maintenance=scopes.maintenance,maint=scopeHeader(document,'Maintenance sensitivity · Excluded from the main cost',maintenance),annual=node(document,'p','Annual amount: ');annual.append(moneyNode(document,maintenance?.calculated===true?maintenance.annual_amount_lexeme:null),node(document,'span',' · Maintenance present value: '),moneyNode(document,npv(maintenance)));maint.append(annual);
 const rate=maintenance?.real_discount_rate_lexeme;maint.append(node(document,'p',decimal(rate)?'Original maintenance real discount rate '+new Intl.NumberFormat('de-DE',{style:'percent',maximumFractionDigits:2}).format(Number(rate))+'; applies only to this maintenance sensitivity.':'Maintenance discount basis not supplied.'));details.append(maint);
}
