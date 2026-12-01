import {uiText, identityLabel, evidenceJson, sourceEvidenceJson, englishDom, preservePresentation} from './agent-run-model.mjs';
// Read-only UI projection. The bounds owner supplies metric values, endpoints,
// colours and markers. This module never calculates an assessment or calls a tool.
export const OBSERVATION_SCHEMA='mas-seven-role-owner-observation/0.1-source-candidate';
export const BOUNDS_SCHEMA='mas-assessment-bounds-view/0.1-source-candidate';
export const OBSERVATION_ENDPOINT='/api/project-assessment/observation';
export function projectAssessmentReadRoute(rawUrl){
 if(typeof rawUrl!=='string'||rawUrl.split(/[?#]/)[0]!==OBSERVATION_ENDPOINT)return null;
 if(rawUrl!==OBSERVATION_ENDPOINT)throw Error('PROJECT_ASSESSMENT_CLOSED_READ_ROUTE_REQUIRED');
 return {method:'GET',path:OBSERVATION_ENDPOINT};
}
export const CATALOG_PIN=Object.freeze({
 path:'mas/assessment_bounds_r1/catalogue/material_mode_catalog.json',
 bytes:6928,sha256:'d4eb9af1dbfd9ca6427f799b51fe2ffdf7d60a28b5f52969deee26d3afc13a1b',
 logical_source:Object.freeze({owner_role:'structure_control',workspace_id:'structure_control_plane',repository_relative_path:'docs/framework/material_mode_catalog.json',bytes:6928,sha256:'d4eb9af1dbfd9ca6427f799b51fe2ffdf7d60a28b5f52969deee26d3afc13a1b'}),
 expected_source_state_id:'state-sha256:15aa4ff9ba9b8db4efe45bcbfd7697d84eb3049fc2886cca70b59211ffc0da8e',
 source_file_status:'successor_prepared_noncurrent_pending_exact_activation',
 authority_state:'exact_G29_source_projection_requires_activation_and_owner_runtime_acceptance',classification_only:true,
 current_owner_receipt:{path:'catalogue/ROOT_G29_CATALOGUE_AND_SOURCE_OWNER_ROUTE_R2.json',bytes:11620,sha256:'d24727789821b3085598f562c2377e921aef9b13f4eb9e2d704fe013a9e148ed'}
});
export const COMPONENT_CATALOG=Object.freeze([
 {id:'foundation',name:'Foundation',slots:[['foundation_loadbearing_structure','Loadbearing structure'],['foundation_insulation','Insulation'],['foundation_flooring','Flooring']]},
 {id:'external_wall',name:'External wall',slots:[['external_wall_interior_finish','Interior finish'],['external_wall_core_structure','Loadbearing structure'],['external_wall_insulation','Insulation'],['external_wall_exterior_finish','Exterior finish']]},
 {id:'internal_wall',name:'Internal wall',slots:[['internal_wall_finish_side_a','Side A finish'],['internal_wall_core_structure','Loadbearing structure'],['internal_wall_finish_side_b','Side B finish']]},
 {id:'floor',name:'Floor',slots:[['floor_upper_finish','Upper finish'],['floor_screed_load_distribution','Screed and load distribution'],['floor_insulation','Insulation'],['floor_loadbearing_structure','Loadbearing structure'],['floor_underside_finish','Underside finish']]},
 {id:'roof',name:'Roof',slots:[['roof_interior_finish','Interior finish'],['roof_loadbearing_structure','Loadbearing structure'],['roof_insulation','Insulation'],['roof_weatherproofing_covering','Weatherproofing and covering']]},
 {id:'window',name:'Window',slots:[['window_glazing','Glazing']]}
].map(row=>Object.freeze({...row,slots:Object.freeze(row.slots.map(([id,name])=>Object.freeze({id,name})))})));
const catalogById=new Map(COMPONENT_CATALOG.map(row=>[row.id,row]));
const slotIds=new Set(COMPONENT_CATALOG.flatMap(row=>row.slots.map(slot=>slot.id)));
const identityFields=['document_id','element_unique_id','element_type_id','design_option_id','design_variant_id','version_id'];
const closedStatuses=new Set(['unavailable','invalid','stale','not_assessed','not_applicable','missing','blocked']);
const decimal=value=>typeof value==='string'&&value.length<=2048&&/^-?(?:0|[1-9]\d*)(?:\.\d+)?(?:[eE][+-]?\d+)?$/.test(value);
const stable=value=>value&&typeof value==='object'?(Array.isArray(value)?'['+value.map(stable).join(',')+']':'{'+Object.keys(value).sort().map(key=>JSON.stringify(key)+':'+stable(value[key])).join(',')+'}'):JSON.stringify(value);
const same=(a,b)=>stable(a)===stable(b);
const reasonList=value=>Array.isArray(value)?value.filter(row=>typeof row==='string'):(typeof value==='string'?[value]:[]);
const unique=rows=>[...new Set(rows)];
const metricUnit=metric=>metric==='ECO'?'EUR':'kgCO₂eq';
const label=value=>({available:'Observed',ok:'Read-only task finished',complete:'Complete',partial:'Partly available',unavailable:'Unavailable',actual_only:'Actual value available; range incomplete',invalid_current:'Current declared constraint not met',not_used:'Explicitly not used',numeric_position_available:'Numeric position available',positioned:'Numeric position available',singleton:'Equal limits',not_assessed:'Not assessed',not_applicable:'Not applicable',not_declared:'Not declared',unknown:'Unknown',declared:'Declared',blocked:'Affected scope unavailable',stale:'Historical result; not current',registered:'Registered',registered_not_requested:'Execution not requested',owner_bound:'Owner bound',bound:'Bound',unbound:'Not bound',interface_only:'Interface only',not_executed:'Not executed',not_observed:'Not observed',prepared_noncurrent:'Source awaiting admission'}[value]??uiText(value??'Not supplied'));
const toolNames={read_current_wall_capture:'Read observed object capture',read_accepted_owner_reports:'Read accepted owner results',verify_shared_display:'Check shared display',diagnose_business_quality:'Diagnose evidence quality',build_display_references:'Build display references',prepare_eco_project_inputs:'Prepare cost inputs',execute_eco_project:'Request original ECO owner tool',assess_material_thickness_applicability:'Check material thickness applicability'};
const textValue=value=>typeof value==='string'&&value.length?uiText(value):'Not supplied';
const hashShort=value=>typeof value==='string'?value.slice(0,12)+'…':'Not supplied';

// Decimal display only: ENV HALF_UP and ECO HALF_EVEN. No rounded value is
// exposed to an input bundle, colour function, comparison or calculation.
export function formatMetricDecimal(value,metric='ENV'){
 if(!decimal(value))return '—';
 const parts=/^(-?)(\d+)(?:\.(\d+))?(?:[eE]([+-]?\d+))?$/.exec(value),exponent=Number(parts[4]??0);
 if(!Number.isSafeInteger(exponent)||Math.abs(exponent)>1000)return '—';
 const digits=parts[2]+(parts[3]??''),shift=exponent-(parts[3]?.length??0)+2;
 let scaled=BigInt(digits);
 if(shift>=0)scaled*=10n**BigInt(shift);
 else{const divisor=10n**BigInt(-shift),quotient=scaled/divisor,remainder=scaled%divisor,twice=remainder*2n;
  scaled=quotient+((twice>divisor||twice===divisor&&(metric!=='ECO'||quotient%2n!==0n))?1n:0n);}
 const sign=parts[1]&&scaled!==0n?'-':'',whole=(scaled/100n).toString().replace(/\B(?=(\d{3})+(?!\d))/g,'.'),fraction=(scaled%100n).toString().padStart(2,'0');
 return sign+whole+','+fraction;
}
export function instanceKey(instance){
 return stable({component_id:instance?.component_id??null,group_id:instance?.group_id??null,instance_id:instance?.instance_id??null,
  identity_binding:Object.fromEntries(identityFields.map(key=>[key,instance?.identity_binding?.[key]??null]))});
}
export function unavailableMetric(reason,unit=null){return {status:'unavailable',actual_lexeme:null,lower_lexeme:null,midpoint_lexeme:null,upper_lexeme:null,color:'#8a8a8a',marker:null,unit,reason_codes:reasonList(reason),result_refs:[],context_binding:null,module_D:null};}
function displayMetric(raw,metric,blockedReason=null){
 if(blockedReason)return {...unavailableMetric(blockedReason,metricUnit(metric)),raw_metric:raw??null};
 if(!raw||typeof raw!=='object')return unavailableMetric('OWNER_METRIC_NOT_OBSERVED',metricUnit(metric));
 const reasons=reasonList(raw.reason_codes??raw.reason),closed=closedStatuses.has(raw.status),hasActual=decimal(raw.actual_lexeme),range=[raw.lower_lexeme,raw.midpoint_lexeme,raw.upper_lexeme].every(decimal);
 return {...raw,status:raw.status??'unavailable',actual_lexeme:!closed&&hasActual?raw.actual_lexeme:null,
  lower_lexeme:!closed&&range?raw.lower_lexeme:null,midpoint_lexeme:!closed&&range?raw.midpoint_lexeme:null,upper_lexeme:!closed&&range?raw.upper_lexeme:null,
  color:!closed&&hasActual&&range&&/^#[a-f0-9]{6}$/i.test(raw.color??'')?raw.color:'#8a8a8a',
  marker:!closed&&hasActual&&range?raw.marker??null:null,unit:raw.unit??metricUnit(metric),reason_codes:reasons,
  raw_metric:raw};
}
function refused(reason,packet=null){return {status:'unavailable',reason,instances:[],raw:packet,geometry:null,tool_registry:null,source_binding_status:null,catalogue:COMPONENT_CATALOG};}
function scopedEnvelope(owner,packet,projection){
 const value=owner.scoped_display_envelope,binding=packet.source_binding_status??packet.observation?.source_binding_status;
 if(!value||value.schema_version!=='mas-qualified-source-value-display-envelope/0.1-source'||value.status!=='available'||value.representation_only!==true||value.scientific_comparability_granted!==false||value.generic_method_and_module_gates_unchanged!==true||binding?.status!=='active'||binding.production_bridge_bound!==true||projection?.constraint_inputs?.known_qualified_current_hard_failure===true)return null;
 const declarations=owner.slot_declarations??[],expected=catalogById.get(owner.component_id)?.slots??[],slots=Object.values(value.slots??{});
 if(owner.component_id!=='external_wall'||value.wall_unique_id!==owner.instance_id||value.wall_unique_id!==owner.identity_binding?.element_unique_id||value.current_design_id!==owner.current_design_id||value.snapshot_id!==owner.context_binding?.snapshot_id||value.preparation_sha256!==owner.preparation_sha256||!same(value.capture_pin,owner.capture_pin)||!same(value.owner_result_pin,owner.owner_result_pin)||!same(value.base_binding,owner.base_binding)||!same(value.slot_declaration_ref,owner.slot_declaration_ref)||value.slot_declaration_ref?.capture_pin?.sha256!==owner.capture_pin?.sha256||value.contract_ref?.sha256!=='37c13ca8379152eb3496c40f589755a6c5c46526c9e3d53227ab3e41baca57ad')return null;
 if(declarations.length!==expected.length||slots.length!==expected.length||new Set(declarations.map(row=>row.slot_id)).size!==expected.length||!expected.every(slot=>declarations.some(row=>row.slot_id===slot.id&&row.state==='used')))return null;
 if(!slots.every(slot=>{const rows=(owner.slot_results??[]).filter(row=>row.slot_id===slot.canonical_slot_id&&row.slot_instance_id===slot.slot_instance_id),dimension=slot.material_dimension_identity;return rows.length===1&&same(rows[0].option_identity,slot.option_identity)&&same(rows[0].material_dimension_identity,dimension)&&(slot.V===null||dimension?.status==='match'&&dimension.dimension_eligible===true&&dimension.result_binding_current===true&&dimension.environmental_use_eligible===true&&dimension.actual_thickness?.value_lexeme===rows[0].quantity_binding?.thickness_m_lexeme&&rows[0].owner_results?.ENV?.status==='available'&&same(slot.current_result_ref,rows[0].owner_results.ENV.result_ref));} ))return null;
 return value;
}
function displayEnvelopeMetric(value,envelope,generic,whole=false){
 const out={status:value?.status??'unavailable',actual_lexeme:value?.V??null,lower_lexeme:value?.L??null,upper_lexeme:value?.H??null,midpoint_lexeme:value?.range?.midpoint_lexeme??null,color:value?.color??'#8a8a8a',marker:value?.marker??null,unit:'kgCO2eq',study_period_years:envelope.study_period_years,assessment_kind:'existing_source_value_display_envelope_not_generic_scientific_comparison',generic_scientific_metric:generic,scientific_comparability_granted:false,source_scopes_by_member:value?.source_scopes_by_member??null,result_refs:value?.source_scopes_by_member?Object.values(value.source_scopes_by_member).map(row=>row.result_reference):Object.values(envelope.slots).flatMap(slot=>Object.values(slot.source_scopes_by_member??{}).map(row=>row.result_reference)),reason_codes:value?.status==='unavailable'?['MATERIAL_DIMENSION_OR_CURRENT_RESULT_UNAVAILABLE']:value?.status==='actual_only'?['COMPLETE_SCOPED_DISPLAY_POOL_REQUIRED']:[],bound_kind:whole?'sum_of_per_slot_extrema_envelope':null,raw_display_envelope:value};
 out.reason_codes=value?.reason_codes??out.reason_codes;out.message=value?.message??null;return displayMetric(out,'ENV');
}
// A current, source-bound physical mismatch remains an actionable diagnostic
// even while the Owner result is missing. It never supplies a numeric value.
function dimensionDisplayMetric(metric,owner,rawSlot=null){
 const reference=owner.slot_declaration_ref;
 if(!reference||!same(reference.capture_pin,owner.capture_pin)||reference.preparation_sha256!==owner.preparation_sha256||owner.identity_binding?.element_unique_id!==owner.instance_id)return metric;
 const records=(rawSlot?[rawSlot]:owner.slot_results??[]).filter(row=>{
  const dimension=row.material_dimension_identity;
  return dimension?.status==='mismatch'&&dimension.dimension_eligible===false&&dimension.reason_code==='MATERIAL_REGISTERED_DIMENSION_MISMATCH'&&dimension.component_instance_id===owner.instance_id&&dimension.canonical_slot_id===row.slot_id&&dimension.slot_instance_id===row.slot_instance_id&&same(dimension.library_identity,row.option_identity)&&dimension.actual_thickness?.unit==='m'&&dimension.actual_thickness.value_lexeme===row.quantity_binding?.thickness_m_lexeme&&dimension.registered_thickness?.unit==='m'&&dimension.registered_thickness.source_refs?.length>0&&(owner.slot_declarations??[]).some(item=>item.state==='used'&&item.slot_id===row.slot_id&&item.slot_instance_id===row.slot_instance_id);
 });
 if(!records.length)return metric;
 return {...metric,status:'unavailable',actual_lexeme:null,lower_lexeme:null,midpoint_lexeme:null,upper_lexeme:null,color:'#8a8a8a',marker:null,
  reason_codes:unique(['MATERIAL_REGISTERED_DIMENSION_MISMATCH',...reasonList(metric.reason_codes)]),
  message:'The registered material specification does not match the Revit dimensions. Choose a material with matching dimensions.',
  generic_scientific_metric:metric.generic_scientific_metric??metric,
  dimension_display_diagnostics:records.map(row=>({slot_id:row.slot_id,slot_instance_id:row.slot_instance_id,source_dimension:row.material_dimension_identity}))};
}
function normalize(packet,fixtureOnly){
 const observation=packet?.observation,bounds=packet?.bounds;
 if(observation?.schema_version!==OBSERVATION_SCHEMA||bounds?.schema_version!==BOUNDS_SCHEMA)return refused('OBSERVATION_OR_BOUNDS_SCHEMA_NOT_BOUND',packet);
 if((packet.fixture_only===true||observation.fixture_only===true||bounds.fixture_only===true)!==fixtureOnly)return refused('FIXTURE_MODE_MISMATCH',packet);
 if(observation.mode_id!==undefined&&observation.mode_id!=='material_mode')return refused('MATERIAL_MODE_VIEW_REQUIRES_OWN_MODE_OBSERVATION',packet);
 if(bounds.mode_id!==undefined&&bounds.mode_id!=='material_mode')return refused('MATERIAL_MODE_BOUNDS_MODE_MISMATCH',packet);
 const owners=Array.isArray(observation.component_instances)?observation.component_instances:[],projections=Array.isArray(bounds.component_instances)?bounds.component_instances:[];
 const ownerCount=new Map(),boundCount=new Map();for(const row of owners)ownerCount.set(instanceKey(row),(ownerCount.get(instanceKey(row))??0)+1);for(const row of projections)boundCount.set(instanceKey(row),(boundCount.get(instanceKey(row))??0)+1);
 const instances=owners.filter(row=>catalogById.has(row.component_id)).map(owner=>{
  const key=instanceKey(owner),projection=projections.find(row=>instanceKey(row)===key),catalogue=catalogById.get(owner.component_id);
  const identityBound=typeof owner.instance_id==='string'&&owner.instance_id.length&&(owner.group_id===null||owner.group_id===undefined||typeof owner.group_id==='string'&&owner.group_id.length)&&typeof owner.identity_binding?.document_id==='string'&&owner.identity_binding.document_id.length&&typeof owner.identity_binding?.element_unique_id==='string'&&owner.identity_binding.element_unique_id.length;
  const instanceContext=owner.context_binding??observation.context_binding??null;
  const blockedReason=!identityBound?'EXACT_INSTANCE_IDENTITY_INCOMPLETE':ownerCount.get(key)!==1||boundCount.get(key)>1?'DUPLICATE_INSTANCE_IDENTITY':!projection?'EXACT_INSTANCE_BOUNDS_NOT_BOUND':!same(instanceContext,projection.context_binding??bounds.context_binding??null)?'INSTANCE_CONTEXT_BINDING_MISMATCH':!same(owner.component_instance_scope_id??null,projection.component_instance_scope_id??null)||!same(owner.observed_component_scope_id??null,projection.observed_component_scope_id??null)?'OBSERVED_COMPONENT_SCOPE_BINDING_MISMATCH':null;
   const envelope=blockedReason?null:scopedEnvelope(owner,packet,projection);
  const rawSlots=Array.isArray(owner.slot_results)?owner.slot_results:[],boundSlots=Array.isArray(projection?.slots)?projection.slots:[];
  const slots=catalogue.slots.map(slot=>{
   const matching=rawSlots.filter(row=>row.slot_id===slot.id),raw=matching.length===1?matching[0]:null;
   const bound=raw?boundSlots.filter(row=>row.slot_id===slot.id&&row.slot_instance_id===raw.slot_instance_id):[];
   const declaration=(Array.isArray(owner.slot_declarations)?owner.slot_declarations:[]).find(row=>row.slot_id===slot.id),absent=declaration?.state==='explicitly_absent';
   const slotReason=blockedReason??(matching.length>1?'AMBIGUOUS_SLOT_INSTANCE':!raw?absent?'BIM_SLOT_EXPLICITLY_ABSENT':'BIM_SLOT_NOT_OBSERVED':bound.length!==1?'EXACT_SLOT_BOUNDS_NOT_BOUND':!same(raw.option_identity,bound[0].option_identity)||!same(raw.quantity_binding,bound[0].quantity_binding)?'SLOT_OPTION_VERSION_OR_QUANTITY_BINDING_MISMATCH':null);
    const metricView=domain=>{const metric=bound[0]?.metrics?.[domain],ownerContext=raw?.owner_results?.[domain]?.context_binding??raw?.context_binding??instanceContext,contextReason=metric?.context_binding!==undefined&&!same(ownerContext,metric.context_binding)?'SLOT_METRIC_CONTEXT_BINDING_MISMATCH':null,result=displayMetric(metric,domain,slotReason??contextReason),scoped=envelope?Object.values(envelope.slots).find(row=>row.canonical_slot_id===slot.id&&row.slot_instance_id===raw?.slot_instance_id):null;if(domain==='ENV'&&scoped&&!slotReason&&!contextReason&&metric?.status!=='available')return dimensionDisplayMetric(displayEnvelopeMetric(scoped,envelope,result),owner,raw);const projected=absent&&!raw&&!blockedReason?{...result,status:'not_used'}:result;return domain==='ENV'?dimensionDisplayMetric(projected,owner,raw):projected;};
   return {id:slot.id,name:slot.name,slot_instance_id:raw?.slot_instance_id??null,raw,
    slot_declaration:declaration??null,metrics:{ENV:metricView('ENV'),ECO:metricView('ECO')},
    diagnostics:bound[0]?.SOC??raw?.owner_results?.SOC??null,source_refs:raw?.source_refs??[],module_D:bound[0]?.module_D??raw?.owner_results?.ENV?.module_D??null};
  });
  return {key,component_id:owner.component_id,group_id:owner.group_id??null,instance_id:owner.instance_id??null,identity_binding:owner.identity_binding??{},name:owner.display_name??owner.name??(catalogue.name+' · '+(owner.instance_id??'Not supplied').slice(-8)),
   status:blockedReason?'unavailable':projection?.status??owner.status??'partial',reason_codes:unique([...reasonList(owner.reason_codes??owner.reason),...(blockedReason?[blockedReason]:[])]),
    metrics:{ENV:dimensionDisplayMetric(envelope&&projection?.component_metrics?.ENV?.status!=='available'?displayEnvelopeMetric(envelope.component_view,envelope,displayMetric(projection?.component_metrics?.ENV,'ENV',blockedReason),true):displayMetric(projection?.component_metrics?.ENV,'ENV',blockedReason),owner),ECO:displayMetric(projection?.component_metrics?.ECO,'ECO',blockedReason)},slots,
   geometry:blockedReason?null:owner.geometry??null,raw_owner:owner,raw_bounds:projection??null};
 });
 return {status:packet.status??observation.status??'partial',reason:packet.reason??null,instances,raw:packet,geometry:observation.geometry??bounds.geometry??null,
  tool_registry:packet.tool_registry??observation.tool_registry??null,source_binding_status:packet.source_binding_status??observation.source_binding_status??null,catalogue:COMPONENT_CATALOG,
  ignored_component_count:owners.filter(row=>!catalogById.has(row.component_id)).length,unrecognized_slot_ids:unique(owners.flatMap(row=>(row.slot_results??[]).map(slot=>slot.slot_id)).filter(id=>!slotIds.has(id)))};
}
export function projectAssessmentView(packet){return normalize(packet,false);}
export function projectAssessmentView_fixture(packet){return normalize(packet,true);}

// Read-local presentation metadata, outside the Owner DTO and assessment view.
const originalObservationText=new WeakMap();
export async function readProjectAssessmentResponse(response){
 const text=await response.text(),packet=JSON.parse(text);
 const view=response.ok?projectAssessmentView(packet):refused('MODEL_OBSERVATION_HTTP_'+response.status,packet);
 originalObservationText.set(view,text);return view;
}
export function projectAssessmentEvidence(view){
 const project=packet=>({classification_reference:CATALOG_PIN,
  source_binding_status:packet?.source_binding_status??packet?.observation?.source_binding_status??view.source_binding_status,
  read_status:view.status,reason:view.reason,ignored_component_count:view.ignored_component_count,
  unrecognized_slot_ids:view.unrecognized_slot_ids,owner_observation_and_bounds:packet});
 const text=originalObservationText.get(view);
 return typeof text==='string'?sourceEvidenceJson(text,project):evidenceJson(project(view.raw));
}

// Only geometry from one exact observed instance is projected. Independent
// captures are not silently presented as one complete simultaneous BIM model.
export function geometryTriangles(instance){
 const geometry=instance?.geometry;
 if(geometry?.document_id&&geometry.document_id!==instance?.identity_binding?.document_id)return [];
 const source=geometry?.triangles??geometry?.whole_wall_triangles??geometry?.whole_wall_geometry?.triangles??[];
 if(!Array.isArray(source))return [];
 return source.map(row=>row.points_native_lexemes??row.vertices_native_lexemes??(Array.isArray(row)?row:null)).filter(points=>Array.isArray(points)&&points.length===3&&points.every(point=>Array.isArray(point)&&point.length===3&&point.every(value=>decimal(String(value))&&Number.isFinite(Number(value)))));
}
export function projectObservedMesh(instance,width=720,height=360){
 const projected=geometryTriangles(instance).map(points=>points.map(point=>{const [x,y,z]=point.map(Number);return {u:x*.866-y*.5,v:x*.20+y*.346-z,depth:x*.5+y*.866+z*.1};}));
 if(!projected.length)return [];
 const points=projected.flat(),umin=Math.min(...points.map(p=>p.u)),umax=Math.max(...points.map(p=>p.u)),vmin=Math.min(...points.map(p=>p.v)),vmax=Math.max(...points.map(p=>p.v));
 const scale=Math.min((width-80)/Math.max(umax-umin,1e-9),(height-60)/Math.max(vmax-vmin,1e-9)),cx=(umin+umax)/2,cy=(vmin+vmax)/2;
 return projected.map(points=>({points:points.map(p=>[width/2+(p.u-cx)*scale,height/2+(p.v-cy)*scale]),depth:points.reduce((sum,p)=>sum+p.depth,0)/3})).sort((a,b)=>a.depth-b.depth);
}
function markerPosition(marker){
 if(marker?.layout_anchor==='degenerate_point_center')return .5;
 const fraction=marker?.position_ratio;if(!fraction||!decimal(String(fraction.numerator))||!decimal(String(fraction.denominator)))return null;
 const n=Number(fraction.numerator),d=Number(fraction.denominator),ratio=n/d;
 return Number.isFinite(ratio)&&d>0&&ratio>=0&&ratio<=1?ratio:null;
}
function node(doc,tag,text,cls){const value=doc.createElement(tag);if(text!==undefined)value.textContent=uiText(text);if(cls)value.className=cls;return value;}
function kv(doc,title,value){const wrap=node(doc,'div');wrap.append(node(doc,'dt',title),node(doc,'dd',textValue(value)));return wrap;}
function nextAction(reasons,hasActual=false){
 const joined=reasons.join(' ');if(/THICKNESS|APPLICATION|NOT_APPLICABLE|MISMATCH/.test(joined))return 'Check this material specification, actual thickness and permitted source use. Historical results retain their original scope.';
 if(/BIM_SLOT|IDENTITY|GEOMETRY|CAPTURE/.test(joined))return 'Complete this object’s identity, slot and geometry binding through the original capture workflow.';
 if(/RANGE|CANDIDATE|BOUND|POOL/.test(joined))return hasActual?'Complete the accepted candidate range and source bindings for this slot. Its existing value is retained independently.':'Bind an accepted owner result for this material, then complete its applicable candidate range.';
 return 'Review the scoped owner request and supply the exact missing evidence through its qualified intake.';
}
function metricCard(doc,title,value,metric){
 const article=node(doc,'article',undefined,'metric-card'),display=formatMetricDecimal(value?.actual_lexeme,metric);article.append(node(doc,'h3',title));
 const amount=node(doc,'p',metric==='ECO'&&!value?.actual_lexeme?'Full LCC unavailable':display,'metric-amount');if(metric!=='ECO'||value?.actual_lexeme)amount.append(node(doc,'small',value?.unit??metricUnit(metric)));article.append(amount,node(doc,'p',label(value?.status),'metric-status'));
 if(metric==='ECO'&&value?.cost_scope==='initial_installed_slot_service_only_not_scoped_lcc')article.append(node(doc,'p','Initial installed service only. Life-cycle cost and NPV are unavailable.','metric-boundary'));
 if(value?.assessment_kind==='existing_source_value_display_envelope_not_generic_scientific_comparison')article.append(node(doc,'p','Original material results define this early-screening display envelope. Their methods and scopes remain separate; this is not a uniform-method comparison or an optimum.','metric-boundary'));
 if(value?.message)article.append(node(doc,'p',uiText(value.message),'metric-reasons'));
 if(metric==='ENV'&&(value?.study_period_years||Array.isArray(value?.module_scope)))article.append(node(doc,'p',[value.study_period_years?'Study period: '+value.study_period_years+' years':null,Array.isArray(value.module_scope)?'Declared modules: '+value.module_scope.join(' / '):null].filter(Boolean).join('; ')+'. Module D is reported separately.','metric-boundary'));
 if(value?.actual_lexeme)amount.title='Original value: '+value.actual_lexeme+' '+(value.unit??metricUnit(metric))+'; display rounding only';
 const bar=node(doc,'div',undefined,'owner-range'+(value?.lower_lexeme===null?' unavailable':''));
 if(value?.lower_lexeme!==null){bar.style.setProperty('--owner-current-color',value.color??'#8a8a8a');if(value.lower_lexeme===value.upper_lexeme){bar.className+=' singleton';bar.style.backgroundColor=value.color??'#8a8a8a';}const position=markerPosition(value.marker);if(position!==null){const mark=node(doc,'span',undefined,'owner-marker');mark.style.left=100*position+'%';mark.setAttribute('aria-label',value.marker?.layout_anchor==='degenerate_point_center'?'Equal limits; no relative percentage':'Position of this object’s actual value');bar.append(mark);}}
 const limits=node(doc,'dl',undefined,'owner-limits');for(const [key,name] of [['lower_lexeme','Lower L'],['midpoint_lexeme','Midpoint'],['upper_lexeme','Upper H']])limits.append(kv(doc,name,formatMetricDecimal(value?.[key],metric)));article.append(bar,limits);
 if(value?.historical_actual_lexeme&&decimal(value.historical_actual_lexeme)){const historical=node(doc,'p','Original saved value: '+formatMetricDecimal(value.historical_actual_lexeme,metric)+' '+(value.unit??metricUnit(metric))+'. Retained for provenance; not a currently eligible result.','metric-historical');historical.title='Original value: '+value.historical_actual_lexeme;article.append(historical);}
 const reasons=reasonList(value?.reason_codes);if(reasons.length)article.append(node(doc,'p',metric==='ECO'?'Cost evidence missing':reasons.join(' · '),'metric-reasons'),node(doc,'p',nextAction(reasons,decimal(value?.actual_lexeme)),'metric-next'));
 if(value?.lower_lexeme!==null&&value?.lower_lexeme===value?.upper_lexeme)article.append(node(doc,'p','Equal limits; no relative-position percentage.','workspace-caption'));
 if(value?.bound_kind==='sum_of_per_slot_extrema_envelope')article.append(node(doc,'p','The limits are a mathematical envelope of slot extrema, not demonstrated buildable combinations. Constraints are reported separately.','workspace-caption'));
 return article;
}
function registryRows(registry){
 if(Array.isArray(registry))return registry;
 if(!registry||typeof registry!=='object')return [];
 const rows=registry.tools??registry.roles??registry.entries??registry.registered_tools;
 return Array.isArray(rows)?rows:Object.entries(registry).filter(([,value])=>value&&typeof value==='object'&&!Array.isArray(value)).map(([id,value])=>({id,...value}));
}
export function renderAssessmentWorkspace(view,selection,{document:doc,onSelect=()=>{},onCategory=()=>{},onSlot=()=>{}}){
 return preservePresentation(doc,doc.getElementById('model-workspace'),()=>{
 const $=id=>doc.getElementById(id),metric=selection.metric==='ECO'?'ECO':'ENV',visible=view.instances.filter(row=>!selection.category||row.component_id===selection.category);
 const current=visible.find(row=>row.key===selection.instanceKey)??visible[0]??null,category=current?catalogById.get(current.component_id):catalogById.get(selection.category),activeSlot=current?.slots.find(row=>row.id===selection.slotId)??null;
 const objectName=current?identityLabel(current.name,current.instance_id):'No observed object';
 $('workspace-coverage').textContent='6 component types / 20 registered slots · '+view.instances.length+' observed objects'+(view.ignored_component_count?' · '+view.ignored_component_count+' unmatched types; see evidence':'');
 const binding=view.source_binding_status;$('workspace-binding').textContent='Classification reference: G29 Flooring Source projection, 6 types / 20 slots; runtime adoption requires owning acceptance. Observation bridge: '+(binding?.status==='active'&&binding.production_bridge_bound===true?'Current Source activated by Root.':binding?'Current Source is not activated; original owner results retain their separate qualification.':'Binding not observed.');
 $('workspace-metric-unit').textContent=metricUnit(metric);$('metric-env').setAttribute('aria-pressed',String(metric==='ENV'));$('metric-eco').setAttribute('aria-pressed',String(metric==='ECO'));
 // Object selection has one visible owner: the labelled observed-object select.
 $('component-categories').replaceChildren();$('component-instances').replaceChildren();$('instance-count').textContent=String(visible.length);
 const scene=node(doc,'div',undefined,'observed-scene'),triangles=projectObservedMesh(current);
 if(triangles.length){const svg=doc.createElementNS('http://www.w3.org/2000/svg','svg');svg.setAttribute('viewBox','0 0 720 360');svg.setAttribute('role','img');svg.setAttribute('aria-label',objectName+'; original captured geometry; '+label(current.metrics[metric].status));
  for(const row of triangles){const polygon=doc.createElementNS(svg.namespaceURI,'polygon');polygon.setAttribute('points',row.points.map(point=>point.join(',')).join(' '));polygon.setAttribute('fill',current.metrics[metric].color);polygon.setAttribute('fill-opacity','.9');polygon.setAttribute('stroke','#404040');polygon.setAttribute('stroke-width','.55');svg.append(polygon);}scene.append(svg);
 }else scene.append(node(doc,'p',current?'No bound geometry is available for this object.':'No observed geometry.','empty-state'));
 $('model-scene').replaceChildren(scene);$('model-scene-heading').textContent='Object heatmap';
 $('model-scene-note').textContent=(view.geometry?.complete_model_available===true&&view.geometry?.full_model_snapshot===true?'The selected object is shown; full coverage remains defined by the original capture record.':'Full-model geometry is unavailable. This view shows only the selected captured object.')+(current?' Missing values, ranges or eligibility remain grey.':'');
 $('selected-instance-heading').textContent=current?category.name+' · '+objectName:category?category.name+' · Registered slots':'Whole object and material slots';$('selected-instance-status').textContent=current?label(current.status):'No observed object';
 $('instance-identity').replaceChildren(...(current?[kv(doc,'Document',current.identity_binding.document_id),kv(doc,'Element UID',current.identity_binding.element_unique_id),kv(doc,'Group / instance',textValue(current.group_id)+' / '+textValue(current.instance_id)),kv(doc,'Design / variant',textValue(current.identity_binding.design_option_id)+' / '+textValue(current.identity_binding.design_variant_id)),kv(doc,'Type / version',textValue(current.identity_binding.element_type_id)+' / '+textValue(current.identity_binding.version_id))]:[]));
 // Original current-design Owner whole results remain independent of new Path B refs.
 const pillars=current?['ENV','ECO'].map(kind=>{const card=metricCard(doc,kind,current.metrics[kind],kind);card.dataset.pillar=kind;return card;}):[];
 const soc=node(doc,'article',undefined,'metric-card soc-pillar');soc.dataset.pillar='SOC';soc.append(node(doc,'h3','SOC'));
 const diagnostics=current?.slots.filter(slot=>slot.diagnostics!==null&&slot.diagnostics!==undefined)??[];
 soc.append(node(doc,'p',diagnostics.length?'Evidence diagnostics':'Unavailable','soc-state'),node(doc,'p',diagnostics.length?diagnostics.length+' material slots have independent diagnostics.':'No bound SOC diagnostics are available.','metric-status'),node(doc,'p','Evidence only. No performance score.','metric-boundary'));
 $('component-metrics').replaceChildren(...pillars,soc);
 const slots=current?.slots??(category?.slots??COMPONENT_CATALOG.flatMap(row=>row.slots)).map(slot=>({id:slot.id,name:slot.name,raw:null,metrics:{ENV:unavailableMetric('BIM_INSTANCE_NOT_OBSERVED',metricUnit('ENV')),ECO:unavailableMetric('BIM_INSTANCE_NOT_OBSERVED',metricUnit('ECO'))}}));
 $('registered-slots').replaceChildren(...slots.map(slot=>{const button=node(doc,'button',undefined,'slot-choice');button.type='button';button.id='slot-'+slot.id;button.disabled=!current;button.setAttribute('aria-pressed',String(activeSlot?.id===slot.id));button.setAttribute('aria-controls','slot-detail');button.dataset.slotId=slot.id;
  const swatch=node(doc,'i',undefined,'metric-swatch');swatch.style.backgroundColor=slot.metrics[metric].color;swatch.setAttribute('aria-hidden','true');const title=node(doc,'span',undefined,'slot-title');title.append(node(doc,'strong',slot.name));button.append(swatch,title,node(doc,'span',formatMetricDecimal(slot.metrics[metric].actual_lexeme,metric),'slot-amount'),node(doc,'small',label(slot.metrics[metric].status),'slot-state'));button.addEventListener('click',()=>onSlot(slot.id));return button;}));
 $('slot-detail').hidden=!activeSlot;
 if(activeSlot){$('slot-detail-heading').textContent=activeSlot.name+' · Slot evidence';const detail=node(doc,'div'),raw=activeSlot.raw,refs=activeSlot.metrics[metric].result_refs??[],identity=node(doc,'dl',undefined,'instance-identity');identity.append(kv(doc,'Registered slot',activeSlot.id),kv(doc,'Material permanent ID',raw?.option_identity?.permanent_object_id),kv(doc,'Material version',raw?.option_identity?.option_version));detail.append(identity,metricCard(doc,'This slot · '+(metric==='ENV'?'Life-cycle GWP':'Cost'),activeSlot.metrics[metric],metric));
  if(metric==='ENV'){const mod=node(doc,'div',undefined,'module-d'),d=activeSlot.module_D??activeSlot.metrics.ENV.module_D,lexeme=d?.value_lexeme??d?.value;mod.append(node(doc,'h4','Module D · Reported separately'),node(doc,'p',(decimal(lexeme)?formatMetricDecimal(lexeme,'ENV')+' '+(d.unit??activeSlot.metrics.ENV.unit)+' · ':'')+(d?label(d.status):'Original declaration not observed')+'. No zero is inferred; D is not netted into the main GWP.'));if(d){const trace=node(doc,'details');trace.id='module-d-'+activeSlot.id;trace.hidden=true;trace.append(node(doc,'summary','Original Module D declaration, scenario and source references'),node(doc,'pre',evidenceJson(d)));mod.append(trace);}detail.append(mod);}
  const evidence=node(doc,'details');evidence.id='slot-evidence-'+activeSlot.id;evidence.hidden=true;evidence.append(node(doc,'summary','Technical evidence · Quantity, result and applicability references'),node(doc,'pre',evidenceJson({slot_id:activeSlot.id,slot_instance_id:activeSlot.slot_instance_id,slot_declaration:activeSlot.slot_declaration,option_identity:raw?.option_identity??null,quantity_binding:raw?.quantity_binding??null,metric:activeSlot.metrics[metric].raw_metric??activeSlot.metrics[metric],result_refs:refs,source_refs:activeSlot.source_refs,thickness_applicability:raw?.thickness_applicability??null,SOC_diagnostics:activeSlot.diagnostics})));detail.append(evidence);$('slot-detail-content').replaceChildren(detail);
 }else $('slot-detail-content').replaceChildren();
 const rows=registryRows(view.tool_registry);$('owner-status-rows').replaceChildren(...(rows.length?rows.map(row=>{const tr=node(doc,'tr'),name=toolNames[row.tool_name]??row.role_name??row.role_id??row.tool_id??row.id??'Unnamed interface',heading=node(doc,'th',name);heading.setAttribute('scope','row');if(row.tool_name)heading.append(node(doc,'small',row.tool_name+' / '+(row.role_id??row.responsibility_id??'Owning role not supplied')));tr.append(heading,node(doc,'td',label(row.registration_status??(row.tool_name&&view.tool_registry.status==='registered'?'registered':row.status))),node(doc,'td',label(row.owner_binding_status??row.binding_status??(row.production_bridge_bound===true?'bound':row.production_bridge_bound===false?'unbound':null))),node(doc,'td',label(row.execution_status??row.observed_status??row.result_status??(row.tool_name?row.status:'not_observed'))));return tr;}):[(()=>{const tr=node(doc,'tr'),td=node(doc,'td','Registry and observed owner execution not bound.');td.colSpan=4;tr.append(td);return tr;})()]));
 const counts=view.tool_registry;$('owner-status-summary').textContent=counts?.logical_role_count!==undefined?'Registry: '+counts.logical_role_count+' roles / '+(counts.semantic_responsibility_count??'unrecorded')+' responsibilities / '+(counts.registered_tool_count??'unrecorded')+' tools. This GET only: tools '+(view.raw?.registered_tools_invoked_by_GET??'unrecorded')+' / Agent '+(view.raw?.Agent_count??'unrecorded')+' / LLM '+(view.raw?.LLM_count??'unrecorded')+'.':'Registry counters are unrecorded.';
 $('workspace-trace').textContent=projectAssessmentEvidence(view);
 if($('overview-limitations'))$('overview-limitations').textContent=current?'Current design: '+objectName+'. '+(reasonList(current.metrics[metric]?.reason_codes).length?nextAction(reasonList(current.metrics[metric].reason_codes),decimal(current.metrics[metric]?.actual_lexeme)):'Read this result within its original owner scope, study period and modules.')+' ENV, ECO and SOC are separate. No overall completion, ranking or recommendation follows from one accepted field.':modelReadUnconfirmed(view)?'The current model read did not return usable evidence. Retry the read or view the original owner results below.':'No object result is observed. Complete the original capture and owner binding for the affected object.';
 englishDom(doc.getElementById('model-workspace'));return {current,metric,activeSlot};
 });
}
export function modelReadUnconfirmed(view){return /^MODEL_OBSERVATION_(?:HTTP_[0-9]+|READ_UNCONFIRMED)$/.test(view?.reason??'');}
export function mountProjectAssessmentView({document:doc,fetch:fetcher,location,history,onView=()=>{},autoRead=true,bindRefresh=true}){
 if(!doc.getElementById('model-workspace'))return null;
 const params=new URLSearchParams(location?.hash?.startsWith('#mas-view?')?location.hash.slice('#mas-view?'.length):location?.search??''),selection={category:null,instanceKey:params.get('instance'),metric:params.get('metric')==='ECO'?'ECO':'ENV',slotId:params.get('slot')};
 let view=refused('MODEL_OBSERVATION_NOT_READ'),sequence=0,lastRender=null,reading=false,requestedInstanceId=null,pendingRead=null;
 const sync=()=>{if(!location||!history)return;const url=new URL(location.href),fragment=new URLSearchParams();for(const [key,value] of [['instance',selection.instanceKey],['metric',selection.metric],['slot',selection.slotId]])if(value)fragment.set(key,value);url.search='';url.hash='mas-view?'+fragment.toString();history.replaceState(null,'',url);};
 const render=()=>{const requested=view.instances.find(row=>row.instance_id===requestedInstanceId);if(requested)selection.instanceKey=requested.key;lastRender=renderAssessmentWorkspace(view,selection,{document:doc,onSlot:id=>{selection.slotId=id;sync();render();}});if(lastRender.current)selection.instanceKey=lastRender.current.key;onView(view,lastRender,{reading});return lastRender;};
 const selectInstance=uid=>{requestedInstanceId=uid;const item=view.instances.find(row=>row.instance_id===uid);if(!item)return false;if(selection.instanceKey===item.key)return true;selection.instanceKey=item.key;selection.slotId=null;sync();render();return true;};
 const chooseMetric=metric=>{selection.metric=metric;sync();render();};doc.getElementById('metric-env').addEventListener('click',()=>chooseMetric('ENV'));doc.getElementById('metric-eco').addEventListener('click',()=>chooseMetric('ECO'));
 const read=()=>{if(pendingRead)return pendingRead;pendingRead=(async()=>{const request=++sequence,notice=doc.getElementById('workspace-notice'),button=doc.getElementById('workspace-refresh');reading=true;button.disabled=true;notice.textContent='Reading published model evidence…';onView(view,lastRender,{reading});
  try{const response=await fetcher(OBSERVATION_ENDPOINT,{method:'GET',cache:'no-store',headers:{Accept:'application/json'}}),next=await readProjectAssessmentResponse(response);if(request!==sequence)return;view=next;render();notice.textContent=view.instances.length?'Read '+view.instances.length+' independent objects. Selection and refresh are read only.':modelReadUnconfirmed(view)?'Current model read unconfirmed. Use Refresh model evidence to retry, or view the original owner results under Current-design services and detailed evidence.':'Model evidence unavailable: '+uiText(view.reason??'No observed objects')+'. Complete the affected original capture or binding.';notice.dataset.state=view.instances.length?'observed':'unavailable';
  }catch{if(request!==sequence)return;view=refused('MODEL_OBSERVATION_READ_UNCONFIRMED');render();notice.textContent='Current model read unconfirmed. Use Refresh model evidence to retry, or view the original owner results under Current-design services and detailed evidence.';notice.dataset.state='unavailable';}
  finally{if(request===sequence){reading=false;button.disabled=false;onView(view,lastRender,{reading});}}
 })().finally(()=>{pendingRead=null;});return pendingRead;};
 if(bindRefresh)doc.getElementById('workspace-refresh').addEventListener('click',()=>void read());render();if(autoRead)void read();return {read,selectInstance,selection,getView:()=>view,getCurrent:()=>lastRender?.current??null,isReading:()=>reading};
}
