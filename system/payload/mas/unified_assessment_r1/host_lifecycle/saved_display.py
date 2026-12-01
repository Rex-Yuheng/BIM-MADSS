"""Read-only saved Owner projection and scientific numeric Dynamo preview."""
import copy
import hashlib
import json
import math
import re
from urllib.request import urlopen
from .native_guard import need

GREY = "#8a8a8a"
# Same saved-publication bound as production_owner_bridge_r1.owner_port.MAX_BYTES.
SAVED_PUBLICATION_MAX_BYTES = 32 * 1024 * 1024
def _read(url, limit):
    with urlopen(url, timeout=15) as response:
        raw = response.read(limit+1)
    need(len(raw)<=limit,"SAVED_DISPLAY_RESPONSE_BOUNDED")
    return raw


def display_metric(metric,domain):
    """Do not present a legacy initial fee as a lifecycle total or range."""
    if domain!="ECO" or not metric:
        return metric
    if metric.get("cost_scope")=="scoped_lcc_without_repair" and metric.get("study_period_years")==50 and metric.get("value_basis")=="present_value":
        return metric
    if not any((value or {}).get("status")=="available" for value in (metric,metric.get("total"),metric.get("intensity"),metric.get("known_subtotal"))):
        return metric
    unavailable={"status":"unknown","value_lexeme":None,"display_value":"Unknown","unit":metric.get("unit"),
        "reason_codes":["FULL_LCC_OWNER_METRIC_SCOPE_REQUIRED"]}
    return {**metric,**unavailable,"total":{**unavailable,"unit":(metric.get("total") or {}).get("unit")},
        "intensity":{**unavailable,"unit":(metric.get("intensity") or {}).get("unit")},"known_subtotal":None}


def _saved_label(obj, metric, domain, role, instance_id=None):
    return {'domain':domain,'role':role,'instance_id':instance_id or obj.get('instance_id'),
        'slot_id':obj.get('slot_id'),'material_id':obj.get('material_id'),'display_name':obj.get('display_name'),
        **{key:copy.deepcopy(metric.get(key)) for key in
            ('display_value','unit','display_unit','status','known_subtotal','coverage','range','result_refs',
             'scope_label','coverage_status','included_instance_count','accepted_instance_count','total','display_basis')
             if key!='range' or domain=='ENV'},
        'thickness':copy.deepcopy(obj.get('thickness')),'reason_codes':copy.deepcopy(metric.get('reason_codes',[])),
        'installation_service':copy.deepcopy(obj.get('installation_service')),
        'lifecycle_eco_coverage':copy.deepcopy(obj.get('lifecycle_eco_coverage'))}


def _saved_metric(obj, domain):
    value=(obj.get('metrics') or {}).get(domain)
    return display_metric(value,domain) if type(value) is dict else {
        'status':'unavailable','display_value':None,'reason_codes':['NO_SAVED_DOMAIN_RESULT_FOR_ACCEPTED_OBJECT']}


def _saved_cost_ledger(view, obj, level):
    ledger=obj.get('lifecycle_eco') or {}
    attribution=ledger.get('cost_attribution') or {}
    exact=(attribution.get('schema_version')=='mas-eco-cost-attribution/1.0' and attribution.get('level')==level
           and (attribution.get('component_and_project_disjoint') is True if level=='building'
                else attribution.get('component_own_lifecycle') is True and attribution.get('project_shared_included') is False))
    legacy=(view.get('current_model') or {}).get('status')!='accepted' and not attribution
    if ledger.get('cost_scope')=='scoped_lcc_without_repair' and ledger.get('study_period_years')==50 and ledger.get('value_basis')=='present_value' and (exact or legacy):
        return ledger
    return None


def _saved_cost_metric(view, obj, level):
    metric=_saved_metric(obj,'ECO')
    unit,display_unit,field=('EUR','€','total') if level=='building' else ('EUR/m2 BE','€/m² BE','intensity')
    numbers=[metric,*(metric.get(key) or {} for key in ('total','intensity','known_subtotal'))]
    if obj.get('lifecycle_eco') and _saved_cost_ledger(view,obj,level) is None and any(row.get('status')=='available' for row in numbers):
        metric={'reason_codes':['SAVED_LCC_ATTRIBUTION_SCOPE_UNAVAILABLE']}
    amount=metric.get(field) or metric
    total=metric.get('total') or {}
    subtotal=metric.get('known_subtotal') or {}
    basis=field
    if amount.get('status')!='available' or amount.get('unit')!=unit:
        if total.get('status')=='available' and total.get('unit')=='EUR':
            amount,unit,display_unit,basis=total,'EUR','€','total'
        elif subtotal.get('status')=='available' and subtotal.get('unit')=='EUR':
            amount,unit,display_unit,basis=subtotal,'EUR','€','known_subtotal'
    return {**metric,'status':amount.get('status','unknown') if amount.get('unit')==unit else 'unknown',
            'display_value':amount.get('display_value') if amount.get('unit')==unit else 'Unknown',
            'unit':unit,'display_unit':display_unit,'display_basis':basis,'total':total if total.get('unit')=='EUR' else None,
            'known_subtotal':subtotal if subtotal.get('unit')=='EUR' else None}


def _saved_component_view(row):
    value = {key:copy.deepcopy(row.get(key)) for key in
            ('instance_id','component_id','display_name','context_binding','identity_binding','metrics','slots','reason_codes','assessment_capability')}
    if row.get('not_applicable_slot_ids'):
        value['not_applicable_slot_ids'] = list(row['not_applicable_slot_ids'])
    return value


def _saved_slot_details(scene, instance):
    # Details retain the same Owner values; they never duplicate scene geometry.
    for slot in instance.get('slots',[]):
        scene['labels'].append(_saved_label(slot,_saved_metric(slot,'ENV'),'ENV','SLOT',instance['instance_id']))
    if instance.get('not_applicable_slot_ids'):
        scene['not_applicable_slot_ids']=list(instance['not_applicable_slot_ids'])
    scene['detail_instance_id']=instance['instance_id']


def saved_scene(view, instance, geometry, renderer=None, colour=None):
    need(instance.get('context_binding',{}).get('snapshot_id',view.get('snapshot_id'))==geometry.get('snapshot_id')
        and geometry.get('document_id')==instance.get('identity_binding',{}).get('document_id'),
        'SAVED_DISPLAY_GEOMETRY_SNAPSHOT_DOCUMENT_REQUIRED')
    triangles=geometry.get('triangles') or geometry.get('whole_wall_triangles')
    need(type(triangles) is list and triangles,'SAVED_DISPLAY_ACTUAL_NATIVE_TRIANGLES_REQUIRED')
    normalized=[]
    for row in triangles:
        points=row.get('points_native_lexemes',row.get('vertices_native_lexemes')) if type(row) is dict else row
        normalized.append({'points_native_lexemes':copy.deepcopy(points)})
    scene=saved_building_scene(view,[instance],{instance['instance_id']:{**geometry,'triangles':normalized}})
    scene['labels']=[row for row in scene['labels'] if row['role'] not in ('BUILDING','SELECTION')]
    scene['lifecycle_eco']=copy.deepcopy(_saved_cost_ledger(view,instance,'component'))
    scene['ECO_label']='Attributable LCC'
    scene['SOC']=copy.deepcopy(instance.get('SOC') or instance.get('soc'))
    scene['inspection']={'mode':'selected_component','instance_id':instance['instance_id']}
    _saved_slot_details(scene,instance)
    return scene


def saved_building_scene(view, instances, geometries):
    """One ENV model in native positions; Owner values and details stay unchanged."""
    shapes,labels=[],[]
    generic_model=(view.get('current_model') or {}).get('status')=='accepted'
    if not generic_model:
        need(any(geometry['triangles'] for geometry in geometries.values()),'SAVED_BUILDING_NATIVE_GEOMETRY_REQUIRED')
    selected={row['instance_id'] for row in instances}
    scope=view.get('scientific_scope') or (view.get('assessment_coverage') or {}).get('next_scientific_scope') or {}
    included=set(scope['instance_ids']) if isinstance(scope.get('instance_ids'),list) else selected
    groups=_glazing_groups(view,selected)
    grouped={uid:group for group in groups for uid in group['instance_ids']}
    labelled=set()
    for instance in instances:
        display=grouped.get(instance['instance_id'],instance)
        geometry=geometries.get(instance['instance_id'])
        metric=_saved_metric(instance,'ENV');bounds=metric.get('range') or {}
        assessed=(instance.get('component_id') is not None and instance.get('assessment_scope')!='geometry_only_excluded_from_assessment'
                  and instance['instance_id'] in included) if generic_model else instance.get('assessment_scope')=='assessed_facade'
        color=bounds.get('color',GREY) if assessed and metric.get('status')=='available' and bounds.get('status')=='available' else GREY
        for triangle in (() if geometry is None else geometry['triangles']):
            triangle_points=triangle['points_native_lexemes']
            need(type(triangle_points) is list and len(triangle_points)==3 and all(type(point) is list and len(point)==3
                and all(math.isfinite(float(value)) for value in point) for point in triangle_points),'SAVED_DISPLAY_NATIVE_TRIANGLE_REQUIRED')
            shapes.append({'kind':'surface','purpose':'saved_building_native_surface','role':'COMPONENT','domain':'ENV',
                'instance_id':instance['instance_id'],'color':color,'alpha':255,
                'points':[[float(value) for value in point] for point in triangle_points]})
        key=display.get('group_id') if display is not instance else instance['instance_id']
        if assessed and key not in labelled:
            labels.append(_saved_label(display,_saved_metric(display,'ENV'),'ENV','COMPONENT',key))
            labels.append(_saved_label(display,_saved_cost_metric(view,display,'component'),'ECO','COMPONENT',key))
            labelled.add(key)
    for domain in ('ENV','ECO'):
        metric=_saved_cost_metric(view,view['building'],'building') if domain=='ECO' else _saved_metric(view['building'],domain)
        role=('BUILDING' if (view.get('selection_summary') or {}).get('kind')=='entire_building' else 'SELECTION') if generic_model else 'BUILDING'
        name=(view.get('selection_summary') or {}).get('label','Selected elements') if generic_model else 'Building · assessed facades'
        if domain=='ENV':
            total=metric.get('total') or {}
            subtotal=metric.get('known_subtotal') or {}
            basis,amount=next(((key,row) for key,row in (('total',total),('known_subtotal',subtotal))
                if row.get('status')=='available' and row.get('unit')=='kgCO2eq'),(None,{}))
            metric={**metric,'status':amount.get('status','unknown'),'display_value':amount.get('display_value','Unknown'),
                'unit':'kgCO2eq','display_unit':amount.get('display_unit','kg CO₂ eq'),'display_basis':basis}
        labels.append(_saved_label({'display_name':name},metric,domain,role))
    intensity=view['building'].get('env_intensity_sum') or {}
    intensity=(copy.deepcopy(intensity) if intensity.get('schema_version')=='mas-element-gwp-intensity-sum/1.0'
        and intensity.get('aggregation_method')=='sum_of_individual_element_intensities' and intensity.get('unit')=='kgCO2eq/m2 BE' else None)
    return {'shapes':shapes,'labels':labels,'selection_summary':copy.deepcopy(view.get('selection_summary')),
        'slot_preview_scope':'One saved ENV model in native positions; material-slot details do not create geometry copies.',
        'legend_scope':"Colors show each object's position within its own functional reference range; no cross-function absolute scale.",
        'lifecycle_eco':copy.deepcopy(_saved_cost_ledger(view,view['building'],'building')),'ENV_label':'GWP, 50 years',
        'ECO_label':'LCC · Selected assessment scope','unknown_glyph':'?','business_values_recomputed':False,
        'component_views':[_saved_component_view(row) for row in instances],
        'opening_views':copy.deepcopy(groups),'env_intensity_sum':intensity,
        'missing_geometry_instance_ids':sorted(row['instance_id'] for row in instances
            if row['instance_id'] not in geometries and (row.get('geometry') or {}).get('status')!='not_applicable'),
        'geometry_coverage':'available' if shapes else 'unavailable',
        'SOC':copy.deepcopy(view['building'].get('SOC') or view['building'].get('soc'))}


def saved_selection_scene(view, instances, geometries, renderer=None, colour=None, detail_instance_id=None):
    scene=saved_building_scene(view,instances,geometries)
    detail=next((row for row in instances if row['instance_id']==detail_instance_id),None)
    if detail is None and len(instances)==1:detail=instances[0]
    if detail is not None:_saved_slot_details(scene,detail)
    return scene


def _same_native_quantity(observed, prepared):
    # Preparation adds mass evidence; only captured fields identify native geometry.
    native = {key:value for key,value in prepared.items() if key != 'mass' or key in observed}
    return native == observed


def _native_slot_binding(instance, slot, document, element, digest):
    """Exact accepted native identities; never infer a layer from its name/width."""
    identity=instance['identity_binding'];observed=instance.get('native_observation') or {}
    need(str(document.ProjectInformation.UniqueId)==identity['document_id'] and
         str(element.UniqueId)==instance['instance_id']==identity['element_unique_id'] and
         str(element.VersionGuid).lower()==identity['version_id'].lower(), 'SLOT_INSPECTION_NATIVE_ELEMENT_CHANGED')
    expected_type=observed.get('wall_type') or observed.get('native_type') or {}
    native_type=document.GetElement(element.GetTypeId())
    need(native_type is not None and expected_type.get('unique_id')==str(native_type.UniqueId) and
         str(expected_type.get('version_guid','')).lower()==str(native_type.VersionGuid).lower(),
         'SLOT_INSPECTION_ACCEPTED_NATIVE_TYPE_VERSION_REQUIRED')
    quantity=slot.get('quantity_binding') or {};material=quantity.get('material') or {}
    layers=[row for row in (observed.get('compound_structure') or {}).get('layers',[])
        if (row.get('material') or {}).get('unique_id')==material.get('unique_id')]
    generic=slot.get('native_slot_binding')
    glazing=generic is not None and instance.get('component_id')=='window'
    need(type(material.get('unique_id')) is str and bool(material['unique_id']) and quantity.get('paint') is False and
         (glazing or len(layers)==1 and quantity.get('native_layer_indices')==[layers[0]['native_index']]),
         'SLOT_INSPECTION_ONE_EXACT_NONPAINT_NATIVE_LAYER_REQUIRED')
    accepted=observed.get('slot_bindings',[])
    bindings=[row for row in accepted if row.get('canonical_slot_id')==slot['slot_id']
        and row.get('current_slot_instance_id')==slot.get('slot_instance_id') and row.get('material')==material
        and row.get('native_layer_index')==(layers[0]['native_index'] if layers else None)]
    exact=len(bindings)==1
    if generic is not None:
        origin=slot.get('native_observation_ref') or {}
        ref=generic.get('accepted_model_ref') or {};scope=ref.get('scope') or {}
        pointer=generic.get('native_pointer','')
        prefix=origin.get('json_pointer','')+'/material_quantities/'
        index=pointer[len(prefix):] if pointer.startswith(prefix) else ''
        rows=observed.get('material_quantities',[])
        exact=(scope.get('native_document_unique_id')==identity['document_id']
            and generic.get('component_instance_id')==instance['instance_id']
            and generic.get('component_category')==instance['component_id']
            and generic.get('material')==material and generic.get('canonical_slot_id')==slot['slot_id']
            and origin.get('accepted_model_ref')==ref and origin.get('sha256')==digest(observed)
            and slot.get('slot_instance_id')=='revit-component-slot-sha256:'+digest(generic)
            and index.isdigit() and int(index)<len(rows) and _same_native_quantity(rows[int(index)],quantity)
            and (not glazing or quantity.get('quantity_scope')=='window_glazing'))
    if accepted==[] and instance.get('component_id')=='external_wall':
        # Thin associations are resolved after capture; use the original slot identity codec.
        layer=layers[0];layer_id=layer.get('native_layer_id')
        expected='revit-slot-sha256:'+digest({'document_unique_id':identity['document_id'],
            'wall_unique_id':instance['instance_id'],'native_layer_id':layer_id,'canonical_slot_id':slot['slot_id']})
        exact=(layer_id is not None and layer.get('material')==material and
            sum(row.get('native_layer_id')==layer_id for row in observed['compound_structure']['layers'])==1
            and slot.get('slot_instance_id')==expected)
    need(exact, 'SLOT_INSPECTION_EXACT_ACCEPTED_SLOT_MATERIAL_REQUIRED')
    native_material=document.GetElement(material['unique_id'])
    need(native_material is not None and str(native_material.UniqueId)==material['unique_id'] and
         str(native_material.VersionGuid).lower()==str(material.get('version_guid','')).lower(),
         'SLOT_INSPECTION_NATIVE_MATERIAL_VERSION_CHANGED')
    return {'element':copy.deepcopy(identity),'native_type':copy.deepcopy(expected_type),
        'native_material':copy.deepcopy(material),'native_layer_index':layers[0]['native_index'] if layers else None,
        'slot_instance_id':slot['slot_instance_id']},native_material


def _validate_saved_native_inputs(instance,document):
    """Reject old type/material numeric scenes even if an instance GUID is unchanged."""
    observed=instance.get('native_observation') or instance.get('native_validation') or {};identity=instance['identity_binding']
    element=document.GetElement(instance['instance_id'])
    need(element is not None and str(document.ProjectInformation.UniqueId)==identity['document_id'] and
         str(element.UniqueId)==identity['element_unique_id'] and
         str(element.VersionGuid).lower()==identity['version_id'].lower(),'SAVED_NATIVE_ELEMENT_CHANGED_RECAPTURE_REQUIRED')
    expected_type=observed.get('wall_type') or observed.get('native_type')
    if expected_type is not None:
        native_type=document.GetElement(element.GetTypeId())
        need(native_type is not None and str(native_type.UniqueId)==expected_type.get('unique_id') and
             str(native_type.VersionGuid).lower()==str(expected_type.get('version_guid','')).lower(),
             'SAVED_NATIVE_TYPE_CHANGED_RECAPTURE_REQUIRED')
    materials=[row.get('material') for row in observed.get('slot_bindings',[])]
    materials += [row.get('material') for row in (observed.get('compound_structure') or {}).get('layers',[])]
    materials += [row.get('material') for row in observed.get('material_quantities',[])]
    native_materials={}
    for expected in materials:
        if expected is None:continue
        uid=expected['unique_id']
        if uid not in native_materials:native_materials[uid]=document.GetElement(uid)
        material=native_materials[uid]
        need(material is not None and str(material.UniqueId)==expected['unique_id'] and
             str(material.VersionGuid).lower()==str(expected.get('version_guid','')).lower(),
             'SAVED_NATIVE_MATERIAL_CHANGED_RECAPTURE_REQUIRED')


def _native_layer_partition(instance,document,element,api,binding,geometry,triangulate):
    """Transient actual-solid partition for one fixed parallel native layer; display only."""
    native_type=document.GetElement(element.GetTypeId())
    need(native_type.Kind==api.WallKind.Basic,'SLOT_LAYER_DISPLAY_BASIC_WALL_REQUIRED')
    curve=getattr(element.Location,'Curve',None)
    need(isinstance(curve,api.Line) and abs(curve.Direction.Z)<=math.sin(document.Application.AngleTolerance),
         'SLOT_LAYER_DISPLAY_STRAIGHT_HORIZONTAL_LOCATION_REQUIRED')
    compound=native_type.GetCompoundStructure();need(compound is not None,'SLOT_LAYER_DISPLAY_COMPOUND_REQUIRED')
    planes=[];cuts=[];side_faces=[]
    try:
        need(compound.IsVerticallyHomogeneous() and compound.VariableLayerIndex<0,
             'SLOT_LAYER_DISPLAY_FIXED_PARALLEL_LAYERS_REQUIRED')
        need(compound.EndCap in (getattr(api.EndCapCondition,'None'),api.EndCapCondition.NoEndCap)
             and compound.OpeningWrapping==getattr(api.OpeningWrappingCondition,'None'),
             'SLOT_LAYER_DISPLAY_WRAPPING_UNSUPPORTED')
        for kind in (api.WallSweepType.Sweep,api.WallSweepType.Reveal):
            sweeps=list(compound.GetWallSweepsInfo(kind))
            try:need(not sweeps,'SLOT_LAYER_DISPLAY_SWEEPS_OR_REVEALS_UNSUPPORTED')
            finally:
                for sweep in sweeps:sweep.Dispose()
        observed=instance['native_observation']['compound_structure']['layers'];widths=[];material_ids=[]
        native_layers=list(compound.GetLayers())
        try:
            need(len(native_layers)==len(observed),'SLOT_LAYER_DISPLAY_ACCEPTED_LAYER_INVENTORY_CHANGED')
            for index,layer in enumerate(native_layers):
                width=float(layer.Width);row=observed[index];material_id=int(layer.MaterialId.Value)
                need(math.isfinite(width) and width>0,'SLOT_LAYER_DISPLAY_ZERO_OR_MEMBRANE_WIDTH_UNSUPPORTED')
                need(row['native_index']==index and row['native_layer_id']==int(layer.LayerId)
                     and row['material']['element_id']==material_id
                     and float(row['width']['native_lexeme']).hex()==width.hex(),
                     'SLOT_LAYER_DISPLAY_ACCEPTED_LAYER_CHANGED')
                widths.append(width);material_ids.append(material_id)
            need(len(set(material_ids))==len(material_ids),'SLOT_LAYER_DISPLAY_DUPLICATE_LAYER_MATERIAL_UNSUPPORTED')
        finally:
            for layer in native_layers:layer.Dispose()
        sides={}
        for label,kind in (('exterior',api.ShellLayerType.Exterior),('interior',api.ShellLayerType.Interior)):
            references=list(api.HostObjectUtils.GetSideFaces(element,kind))
            need(0<len(references)<=16,'SLOT_LAYER_DISPLAY_UNAMBIGUOUS_SIDE_FACES_REQUIRED')
            faces=[element.GetGeometryObjectFromReference(ref) for ref in references];side_faces.extend(faces)
            need(all(isinstance(face,api.PlanarFace) for face in faces),'SLOT_LAYER_DISPLAY_PLANAR_SIDE_FACES_REQUIRED')
            sides[label]=(faces,[str(ref.ConvertToStableRepresentation(document)) for ref in references])
        exterior=sides['exterior'][0][0];normal=exterior.FaceNormal.Normalize();origin=exterior.Origin
        need(abs(normal.Z)<=math.sin(document.Application.AngleTolerance)
             and abs(normal.DotProduct(curve.Direction))<=math.sin(document.Application.AngleTolerance),
             'SLOT_LAYER_DISPLAY_VERTICAL_PARALLEL_WALL_REQUIRED')
        inward=normal.Negate();total=sum(widths);vertex_tolerance=float(document.Application.VertexTolerance)
        need(math.isfinite(vertex_tolerance) and vertex_tolerance>0,'SLOT_LAYER_DISPLAY_NATIVE_VERTEX_TOLERANCE_REQUIRED')
        for label in ('exterior','interior'):
            expected=origin if label=='exterior' else origin.Add(inward.Multiply(total))
            expected_normal=normal if label=='exterior' else inward
            for face in sides[label][0]:
                face_normal=face.FaceNormal.Normalize()
                need(face_normal.IsAlmostEqualTo(expected_normal),'SLOT_LAYER_DISPLAY_SIDE_NORMALS_NOT_PARALLEL')
                # Compare coincident points only; tolerance never sets a layer width.
                projected=expected.Subtract(face_normal.Multiply(expected.Subtract(face.Origin).DotProduct(face_normal)))
                need(expected.DistanceTo(projected)<=vertex_tolerance,'SLOT_LAYER_DISPLAY_NATIVE_TOTAL_BOUNDARIES_CHANGED')
        items=list(geometry)
        need(not any(isinstance(item,api.GeometryInstance) for item in items),'SLOT_LAYER_DISPLAY_DIRECT_WALL_SOLID_REQUIRED')
        solids=[item for item in items if isinstance(item,api.Solid) and item.Volume>0]
        need(len(solids)==1,'SLOT_LAYER_DISPLAY_ONE_ACTUAL_WALL_SOLID_REQUIRED')
        index=binding['native_layer_index'];start=sum(widths[:index]);end=start+widths[index]
        lower=api.Plane.CreateByNormalAndOrigin(inward,origin.Add(inward.Multiply(start)));planes.append(lower)
        upper=api.Plane.CreateByNormalAndOrigin(normal,origin.Add(inward.Multiply(end)));planes.append(upper)
        first=api.BooleanOperationsUtils.CutWithHalfSpace(solids[0],lower);cuts.append(first)
        second=api.BooleanOperationsUtils.CutWithHalfSpace(first,upper);cuts.append(second)
        need(second is not None and second.Volume>0,'SLOT_LAYER_DISPLAY_EMPTY_NATIVE_PARTITION')
        for face in second.Faces:triangulate(face,api.Transform.Identity)
        return {'schema_version':'mas-native-layer-display-partition/1.0',
            'method':'actual_wall_solid_native_parallel_layer_halfspace_partition',
            'native_layer_index':index,'native_layer_id':observed[index]['native_layer_id'],
            'native_layer_widths_internal_lexemes':[format(value,'.17g') for value in widths],
            'start_offset_internal_lexeme':format(start,'.17g'),'end_offset_internal_lexeme':format(end,'.17g'),
            'exterior_native_face_references':sides['exterior'][1],'interior_native_face_references':sides['interior'][1],
            'material_quantity_or_observed_internal_face_claimed':False,
            'joined_end_material_cleanup':'not_observed_nominal_layer_partition_only'}
    finally:
        for item in reversed(cuts):
            if item is not None:item.Dispose()
        for plane in planes:plane.Dispose()
        for face in side_faces:
            if face is not None:face.Dispose()
        compound.Dispose()


def native_slot_faces(instance,slot,document,element,api,replay,digest):
    """Read exposed native faces or an explicitly derived native-solid layer display partition."""
    replay();binding,material=_native_slot_binding(instance,slot,document,element,digest)
    triangles=[];references=[];omitted=0;derivation=None;partition_error=None
    def triangulate(face,transform):
        triangulated=face.Triangulate()
        try:
            for index in range(triangulated.NumTriangles):
                triangle=triangulated.get_Triangle(index);points=[]
                for vertex in range(3):
                    point=transform.OfPoint(triangle.get_Vertex(vertex))
                    values=[float(point.X),float(point.Y),float(point.Z)]
                    need(all(math.isfinite(value) for value in values),'SLOT_INSPECTION_FINITE_NATIVE_COORDINATES_REQUIRED')
                    points.append([format(value,'.17g') for value in values])
                triangles.append({'points_native_lexemes':points})
                need(len(triangles)<=100000,'SLOT_INSPECTION_NATIVE_FACE_BUDGET_EXCEEDED')
        finally:triangulated.Dispose()
    def mesh(geometry,transform):
        nonlocal omitted
        for item in geometry:
            if isinstance(item,api.Solid):
                for face in item.Faces:
                    if int(face.MaterialElementId.Value)!=int(material.Id.Value):continue
                    if document.IsPainted(element.Id,face):omitted+=1;continue
                    reference=face.Reference
                    need(reference is not None,'SLOT_INSPECTION_NATIVE_FACE_REFERENCE_REQUIRED')
                    stable=str(reference.ConvertToStableRepresentation(document))
                    triangulate(face,transform)
                    references.append(stable)
            elif isinstance(item,api.GeometryInstance):
                nested=item.GetSymbolGeometry()
                try:mesh(nested,transform.Multiply(item.Transform))
                finally:nested.Dispose()
    options=api.Options();geometry=None
    try:
        options.DetailLevel=api.ViewDetailLevel.Fine;options.ComputeReferences=True
        options.IncludeNonVisibleObjects=False
        geometry=element.get_Geometry(options)
        need(geometry is not None,'SLOT_INSPECTION_NATIVE_GEOMETRY_UNAVAILABLE')
        mesh(geometry,api.Transform.Identity)
        if not triangles and omitted==0:
            try:derivation=_native_layer_partition(instance,document,element,api,binding,geometry,triangulate)
            except Exception as error:
                triangles.clear()
                if isinstance(error,ValueError) and str(error).startswith('SLOT_LAYER_DISPLAY_'):partition_error=str(error)
                else:partition_error='SLOT_LAYER_DISPLAY_NATIVE_OPERATION_FAILED:'+type(error).__name__
        elif not triangles:partition_error='SLOT_LAYER_DISPLAY_PAINTED_FACES_NOT_REPLACED'
    finally:
        if geometry is not None:geometry.Dispose()
        options.Dispose()
    replay();after,_=_native_slot_binding(instance,slot,document,element,digest)
    need(binding==after,'SLOT_INSPECTION_NATIVE_BINDING_CHANGED_DURING_READ')
    return {'schema_version':'mas-native-slot-face-observation/1.0',
        'status':'available' if triangles else 'unavailable','triangles':triangles,
        'reason_codes':[] if triangles else ['NO_EXPOSED_NATIVE_FACES_FOR_EXACT_SLOT_MATERIAL']+([partition_error] if partition_error else []),
        'geometry_scope':'derived_native_layer_display_partition' if derivation else 'native_material_boundary_faces_not_layer_solids',
        'derived_display_geometry':derivation is not None,'derivation':derivation,'unit':'Revit_internal_length',
        'api_origin':'BooleanOperationsUtils.CutWithHalfSpace(actual Solid,native layer boundary Planes).Faces.Triangulate' if derivation
            else 'element.get_Geometry(Fine).Solid.Faces.MaterialElementId.Triangulate',
        'instance_id':instance['instance_id'],'slot_id':slot['slot_id'],
        'snapshot_id':instance['context_binding']['snapshot_id'],'binding':binding,
        'native_face_references':sorted(set(references)),'painted_faces_omitted':omitted,
        'model_writes':0,'business_values_recomputed':False}


def saved_slot_scene(view,instance,slot,geometry):
    binding=geometry.get('binding') or {}
    layer_rows=[row for row in (instance.get('native_observation') or {}).get('compound_structure',{}).get('layers',[])
        if row.get('native_index')==binding.get('native_layer_index') and row.get('material')==binding.get('native_material')]
    need(geometry.get('schema_version')=='mas-native-slot-face-observation/1.0' and
         (geometry.get('geometry_scope')=='native_material_boundary_faces_not_layer_solids' or (
             geometry.get('geometry_scope')=='derived_native_layer_display_partition' and geometry.get('derived_display_geometry') is True
             and (geometry.get('derivation') or {}).get('schema_version')=='mas-native-layer-display-partition/1.0'
             and geometry['derivation'].get('method')=='actual_wall_solid_native_parallel_layer_halfspace_partition'
             and geometry['derivation'].get('material_quantity_or_observed_internal_face_claimed') is False
             and (slot.get('quantity_binding') or {}).get('native_layer_indices')==[binding.get('native_layer_index')]
             and len(layer_rows)==1 and geometry['derivation'].get('native_layer_id')==layer_rows[0].get('native_layer_id')
             and geometry['derivation'].get('native_layer_index')==binding.get('native_layer_index'))) and
         geometry.get('instance_id')==instance['instance_id'] and geometry.get('slot_id')==slot['slot_id'] and
         geometry.get('snapshot_id')==instance['context_binding']['snapshot_id'] and
         binding.get('element')==instance['identity_binding'] and binding.get('slot_instance_id')==slot.get('slot_instance_id') and
         binding.get('native_material')==(slot.get('quantity_binding') or {}).get('material') and
         geometry.get('model_writes')==0 and geometry.get('business_values_recomputed') is False,
         'EXACT_NATIVE_SLOT_GEOMETRY_BINDING_REQUIRED')
    metric=_saved_metric(slot,'ENV');bounds=metric.get('range') or {}
    color=bounds.get('color',GREY) if metric.get('status')=='available' and bounds.get('status')=='available' else GREY
    shapes=[{'kind':'surface','purpose':'saved_derived_native_layer_partition' if geometry.get('derived_display_geometry') else 'saved_native_slot_material_face','role':'SLOT','domain':'ENV',
        'instance_id':instance['instance_id'],'slot_id':slot['slot_id'],'color':color,'alpha':255,
        'points':[[float(value) for value in point] for point in triangle['points_native_lexemes']]}
        for triangle in geometry['triangles']]
    component=_saved_component_view({**instance,'slots':[slot]})
    component['model_binding']=copy.deepcopy(instance.get('model_binding'))
    for row in (component,component['slots'][0]):
        row['metrics']={key:value for key,value in (row.get('metrics') or {}).items() if key!='ECO'}
    scene={'shapes':shapes,'labels':[_saved_label(instance,_saved_metric(instance,'ENV'),'ENV','COMPONENT'),
                                   _saved_label(slot,metric,'ENV','SLOT',instance['instance_id'])],
        'slot_preview_scope':'Selected saved slot: '+slot['display_name']+' · '+instance['display_name']+
            (' · Derived native-layer display partition of the actual wall solid; not measured material geometry or quantity. Geometry: '
             if geometry.get('derived_display_geometry') else ' · Native material boundary faces only, not layer solids. Geometry: ')+geometry['status'],
        'legend_scope':"Color uses this slot's own formal functional reference range.",
        'component_views':[component],'business_values_recomputed':False,'detail_instance_id':instance['instance_id'],
        'ECO_label':'Installation service',
        'SOC':copy.deepcopy(slot.get('SOC') or slot.get('soc')),
        'inspection':{'mode':'selected_slot','instance_id':instance['instance_id'],'slot_id':slot['slot_id'],
            'geometry':copy.deepcopy(geometry)}}
    return scene


def _read_saved_detail(endpoint, assessment, instance):
    ref = instance.get('detail_ref')
    if ref is None:
        return instance
    sha = ref.get('sha256', '')
    need(re.fullmatch(r'[0-9a-f]{64}', sha) is not None
         and ref.get('endpoint') == '/api/assessment/details/' + sha + '.json'
         and ref.get('instance_id') == instance['instance_id']
         and type(ref.get('bytes')) is int and 0 < ref['bytes'] <= SAVED_PUBLICATION_MAX_BYTES,
         'SAVED_DISPLAY_EXACT_DETAIL_DESCRIPTOR_REQUIRED')
    raw = _read(endpoint + '/assessment/details/' + sha + '.json', SAVED_PUBLICATION_MAX_BYTES)
    need(len(raw) == ref['bytes'] and hashlib.sha256(raw).hexdigest() == sha, 'SAVED_DISPLAY_DETAIL_EXACT_BYTES_REQUIRED')
    value = json.loads(raw.decode('utf-8'))
    need(type(value) is dict, 'SAVED_DISPLAY_DETAIL_CURRENT_OBJECT_REQUIRED')
    component = value.get('component') or {}
    need(type(component) is dict and value.get('schema_version') == 'mas-assessment-component-display-detail/1.0'
         and value.get('accepted_model_ref') == assessment['accepted_model_ref']
         and value.get('read_starts_calculation') is False
         and value.get('instance_id') == component.get('instance_id') == instance['instance_id']
         and component.get('identity_binding') == instance['identity_binding']
         and component.get('model_binding') == instance['model_binding'], 'SAVED_DISPLAY_DETAIL_CURRENT_OBJECT_REQUIRED')
    return component


def _saved_native_validation(instance, groups, endpoint, value, details):
    if instance.get('component_id')!='window':
        return instance
    uid=instance['instance_id']
    metrics=(_saved_metric(instance,'ENV'),_saved_metric(groups.get(uid,{}),'ENV'))
    if not any((amount or {}).get('status')=='available'
            for metric in metrics
            for amount in (metric,metric.get('total'),metric.get('intensity'),metric.get('known_subtotal'))):
        return instance
    observed=instance.get('native_observation') or instance.get('native_validation') or {}
    if 'material_quantities' not in observed:
        if uid not in details:
            details[uid]=_read_saved_detail(endpoint,value,instance)
        instance=details[uid]
        observed=instance.get('native_observation') or instance.get('native_validation') or {}
    need(any(row.get('material') for row in observed.get('material_quantities',[])),
         'SAVED_NATIVE_GLAZING_MATERIAL_EVIDENCE_REQUIRED')
    return instance


def _glazing_groups(view, instance_ids):
    return [row for row in view.get('groups',[])
        if row.get('basis') in ('native_embedded_curtain_opening','native_declared_curtain_assembly')
        and set(row['instance_ids'])<=instance_ids]


def read_saved_assessment(session, *, projection_only=False):
    from .adapter import model_native_expectations, native_expectation
    view=session.lifecycle_session
    view.replay()
    endpoint=view.modules["application_endpoints"].current_owner_endpoint(view.deployment_profile)["base_url"]
    value=json.loads(_read(endpoint+"/assessment/display.json",SAVED_PUBLICATION_MAX_BYTES).decode("utf-8"))
    catalogue=json.loads(session.reader.read(view.guard.loaded_bootstrap.CATALOGUE_PIN))
    need(value.get("schema_version")=="mas-assessment-view/1.0" and value.get("read_starts_calculation") is False
         and value.get("project_id")==session.project_connection.connection.expected_binding["project_id"]
         and value.get("catalogue",{}).get("selected_ref")==catalogue["selected_ref"],"SAVED_DISPLAY_EXACT_ORIGINAL_PUBLICATION_REQUIRED")
    model=value.get('current_model') or {}
    if value.get('run_display_status')=='history_cleared':
        return [[],['Run history cleared. Model snapshot retained.'],
                {'status':'RUN_HISTORY_CLEARED','reason':'Run history cleared. Model snapshot retained.',
                 'display_history_revision': value.get('display_history_revision'),
                 'analysis_started':False,'model_writes':0}]
    generic_model=model.get('status')=='accepted'
    if projection_only and not generic_model and not value.get('component_instances'):
        view.replay()
        return [[],[],{'status':'SAVED_SCENE_PENDING','reason':'SAVED_ASSESSMENT_MODEL_NOT_YET_AVAILABLE',
            'model_writes':0,'analysis_started':False}]
    if generic_model:
        model_scope=model['scope'];instances=value.get('component_instances',[])
        need(instances and value.get('accepted_model_ref')==model.get('ref') and
             model_scope['project_id']==value['project_id'],'SAVED_DISPLAY_EXACT_ACCEPTED_MODEL_REQUIRED')
        if projection_only:
            accepted_model_ref=model['ref']
            connection = session.project_connection.connection
            with connection.lock:
                captured_here = connection.confirmed_capture_ref == accepted_model_ref
            if not captured_here:
                ui = view.guard.manager.CurrentUIApplication.ActiveUIDocument
                picked = {str(element.UniqueId) for identifier in ui.Selection.GetElementIds()
                          if (element := ui.Document.GetElement(identifier)) is not None}
                if picked != {row['instance_id'] for row in instances}:
                    return [[], [], {'status':'SAVED_SCENE_PENDING',
                        'reason':'Current Revit selection awaits capture in Project & Data.',
                        'model_writes':0,'analysis_started':False}]
            need(accepted_model_ref.get('scope')==model_scope
                 and model_scope['assessment_session_id']==value.get('assessment_session_id')==
                    session.project_connection.connection.expected_binding['assessment_session_id']
                 and model_scope['snapshot_id']==value.get('snapshot_id')
                 and model_scope['native_document_unique_id']==value.get('native_document_unique_id'),
                 'SAVED_DISPLAY_EXACT_ACCEPTED_MODEL_SCOPE_REQUIRED')
            expected_binding={'accepted_model_ref':accepted_model_ref,'snapshot_id':model_scope['snapshot_id']}
            need(all(row.get('model_binding')==expected_binding for row in instances),
                 'SAVED_DISPLAY_INSTANCE_ACCEPTED_MODEL_CHANGED')
        target={'document_unique_id':model_scope['native_document_unique_id'],
                'element_unique_ids':[row['instance_id'] for row in instances]}
        observed=model_native_expectations(session,target)
    else:
        observed=native_expectation(session)
    selected={row["unique_id"] for row in observed["native"]["objects"]}
    candidates=[row for row in value.get("component_instances",[]) if row.get("component_id")=="external_wall"
        and row.get("identity_binding",{}).get("document_id")==observed["native"]["document_unique_id"]]
    matching=[row for row in candidates if row.get("instance_id") in selected]
    building=value.get('building',{}).get('scope_binding')
    building_view=generic_model or (len(matching)!=1 and building is not None)
    instances=instances if generic_model else value['component_instances'] if building_view else matching if len(matching)==1 else candidates if len(candidates)==1 else []
    need(instances and (building_view or len(instances)==1),"SAVED_DISPLAY_SELECT_ONE_CURRENT_CAPTURED_WALL")
    instance=instances[0]
    if not generic_model:target={"document_unique_id":instance["identity_binding"]["document_id"],"wall_unique_id":instance["instance_id"]}
    if building_view and not generic_model:
        need(building['scope_kind']=='accepted_building_facades_only' and set(value['included_instance_ids'])=={row['instance_id'] for row in candidates},
            'SAVED_DISPLAY_EXACT_ACCEPTED_BUILDING_SCOPE_REQUIRED')
        target={'document_unique_id':building['scope']['native_document_unique_id'],'wall_unique_ids':value['included_instance_ids'],
            'context_unique_ids':building['geometry_only_context_ids']}
    native=observed if generic_model else native_expectation(session,target)
    current={row['unique_id']:row['version_guid'].lower() for row in native['native']['objects']}
    need(all(row['identity_binding']['document_id']==native['native']['document_unique_id'] and
         row['identity_binding'].get('version_id','').lower()==current.get(row['instance_id']) for row in instances),
         "SAVED_DISPLAY_NATIVE_VERSION_CHANGED_RESULT_IS_HISTORICAL")
    details={}
    if generic_model:
        accepted={row['instance_id'] for row in instances}
        groups={uid:group for group in _glazing_groups(value,accepted) for uid in group['instance_ids']}
        native_validation=[_saved_native_validation(row,groups,endpoint,value,details) for row in instances]
        for row in native_validation:_validate_saved_native_inputs(row,view.guard.manager.CurrentDBDocument)
    state=session.lifecycle_original._invocation_state()
    geometries={}
    with state.lock:
        previous=getattr(state,'unified_saved_geometry',{})
        cache=previous if type(previous) is dict else {}
    for row in instances:
        descriptor=row.get('geometry') or {};sha=descriptor.get('sha256','')
        if generic_model and descriptor.get('status')!='available':continue
        snapshot=row.get('context_binding',{}).get('snapshot_id',value['snapshot_id'])
        need(re.fullmatch(r'[0-9a-f]{64}',sha) is not None and descriptor.get('endpoint')=='/api/assessment/geometry/'+sha+'.json'
             and descriptor.get('snapshot_id')==snapshot and descriptor.get('document_id')==target['document_unique_id']
             and type(descriptor.get('bytes')) is int and 0<descriptor['bytes']<=32*1024*1024,'SAVED_DISPLAY_EXACT_GEOMETRY_DESCRIPTOR_REQUIRED')
        key=(snapshot,descriptor['document_id'],sha)
        raw,geometry=cache.get(key,(None,None))
        if raw is None:
            raw=_read(endpoint+'/assessment/geometry/'+sha+'.json',32*1024*1024)
            need(len(raw)==descriptor['bytes'] and hashlib.sha256(raw).hexdigest()==sha,'SAVED_DISPLAY_GEOMETRY_EXACT_BYTES_REQUIRED')
            geometry=json.loads(raw.decode('utf-8'))
            cache[key]=(raw,geometry)
        need(len(raw)==descriptor['bytes'] and geometry.get('snapshot_id')==snapshot
             and geometry.get('document_id')==descriptor['document_id'],'SAVED_DISPLAY_CACHED_GEOMETRY_DESCRIPTOR_CHANGED')
        if generic_model:
            need(descriptor.get('project_id')==model_scope['project_id'] and
                 descriptor.get('assessment_session_id')==model_scope['assessment_session_id'] and
                 descriptor.get('instance_id')==row['instance_id'] and
                 descriptor.get('native_identity_binding')==row['identity_binding'] and
                 all(geometry.get(key)==descriptor[key] for key in
                     ('project_id','assessment_session_id','instance_id','native_identity_binding')),
                 'SAVED_DISPLAY_MODEL_GEOMETRY_IDENTITY_CHANGED')
            if projection_only:
                need(geometry.get('accepted_model_ref')==accepted_model_ref,
                     'SAVED_DISPLAY_GEOMETRY_ACCEPTED_MODEL_CHANGED')
        geometries[row['instance_id']]=geometry
    with state.lock:
        retained={(row['geometry']['snapshot_id'],row['geometry']['document_id'],row['geometry']['sha256'])
            for row in value['component_instances'] if row.get('geometry') and row['geometry'].get('status')=='available'}
        state.unified_saved_geometry={key:item for key,item in cache.items() if key in retained}
    if generic_model and not projection_only and not geometries:
        return ['Accepted model · geometry unavailable',{'assessment':value,'model_writes':0,'analysis_started':False}]
    if generic_model:
        ui=view.guard.manager.CurrentUIApplication.ActiveUIDocument
        picked=[ui.Document.GetElement(identifier) for identifier in ui.Selection.GetElementIds()]
        detail_id=str(picked[0].UniqueId) if len(picked)==1 and picked[0] is not None else None
        inspection=getattr(session,'native_saved_inspection',None) or {'mode':'model','slot_id':None}
        need(set(inspection)=={'mode','slot_id'} and inspection['mode'] in ('model','selected_component','selected_slot'),
            'EXACT_SAVED_INSPECTION_CHOICE_REQUIRED')
        if inspection['mode']!='model':
            selected=[row for row in instances if row['instance_id']==detail_id]
            need(len(selected)==1,'SELECT_ONE_ACCEPTED_CURRENT_COMPONENT_FOR_SAVED_INSPECTION')
            current=details[detail_id] if detail_id in details else _read_saved_detail(endpoint,value,selected[0])
            if inspection['mode']=='selected_slot':
                slots=[row for row in current['slots'] if row['slot_id']==inspection['slot_id']]
                need(len(slots)==1,'SELECT_A_FORMAL_SLOT_OF_THE_SELECTED_COMPONENT')
                from Autodesk.Revit import DB
                geometry=native_slot_faces(current,slots[0],ui.Document,picked[0],DB,view.replay,session.modules['contracts'].digest)
                scene=saved_slot_scene(value,current,slots[0],geometry)
            else:
                need(inspection['slot_id'] is None,'COMPONENT_INSPECTION_HAS_NO_SLOT_ID')
                need(detail_id in geometries,'SAVED_SELECTED_COMPONENT_GEOMETRY_UNAVAILABLE')
                scene=saved_scene(value,current,geometries[detail_id])
                scene['slot_preview_scope']='Selected saved component: '+current['display_name']+' · native geometry at its actual position.'
        else:
            need(inspection['slot_id'] is None,'MODEL_INSPECTION_HAS_NO_SLOT_ID')
            if detail_id is not None:
                instances=[(details[detail_id] if detail_id in details else _read_saved_detail(endpoint,value,row))
                    if row['instance_id']==detail_id else row for row in instances]
            scene=saved_selection_scene(value,instances,geometries,detail_instance_id=detail_id)
        scene['detail_access']='Select one accepted component in Revit and use Manual Run to read its saved component and slot details.'
    elif building_view:
        need((getattr(session,'native_saved_inspection',None) or {}).get('mode','model')=='model',
            'SLOT_INSPECTION_REQUIRES_ACCEPTED_CURRENT_MODEL')
        scene=saved_building_scene(value,instances,geometries)
    else:
        need((getattr(session,'native_saved_inspection',None) or {}).get('mode','model')=='model',
            'SLOT_INSPECTION_REQUIRES_ACCEPTED_CURRENT_MODEL')
        scene=saved_scene(value,instance,geometries[instance['instance_id']])
    view.replay()
    check=model_native_expectations if generic_model else native_expectation
    need(check(session,target)==native,"SAVED_DISPLAY_NATIVE_CHANGED_DURING_READ")
    if generic_model:
        for row in native_validation:_validate_saved_native_inputs(row,view.guard.manager.CurrentDBDocument)
    _inspection_evidence(scene)
    sink=getattr(session,'native_scene_sink',None)
    if projection_only or sink is not None:
        raw=json.dumps(scene,ensure_ascii=False,sort_keys=True,separators=(',',':'),allow_nan=False).encode('utf-8')
        projection={'schema_version':'mas-native-saved-scene/1.0','assessment':value,'scene':scene,
            'scene_sha256':hashlib.sha256(raw).hexdigest(),'lines':_label_lines(scene,value),
            'model_writes':0,'analysis_started':False,'business_values_recomputed':False}
        for row in scene['labels']:
            bounds=row.get('range') or {}
            if row['domain']!='ENV' or not bounds:continue
            projection['lines'].append(str(row['domain'])+' | '+str(row.get('display_name'))+' | Range: '+
                (str(bounds.get('lower_display','Unknown'))+' to '+str(bounds.get('upper_display','Unknown'))+' '+str(row.get('display_unit'))
                if bounds.get('status')=='available' else 'Unknown | '+str(bounds.get('status','unknown'))))
        if sink is not None and not projection_only:
            sink(projection)
        return ['NATIVE_SAVED_SCENE_DISPLAYED',projection['lines'],projection]
    return render_scene(scene,value)


def _inspection_evidence(scene):
    # The existing native evidence expander preserves non-geometric inspection fields.
    coverage={}
    for row in scene['labels']:
        if row.get('role')=='SLOT' and row.get('lifecycle_eco_coverage'):
            coverage[(row['instance_id'],row['slot_id'])]={'instance_id':row['instance_id'],
                'slot_id':row['slot_id'],'coverage':row['lifecycle_eco_coverage']}
    scene.setdefault('inspection',{})['domain_evidence']={
        'slot_cost_coverage':list(coverage.values()),'SOC':scene.get('SOC')}


def _slot_coverage_lines(value):
    if not isinstance(value, dict) or value.get('schema_version') != 'mas-slot-lifecycle-eco-coverage/1.0':
        return ['Lifecycle coverage | Not supplied for this saved slot.']
    labels={'available':'Attributed to this slot','shared':'Shared','included':'Included',
        'not_required':'Not required','not_applicable':'Not applicable','unknown':'Not covered'}
    lines=[]
    cells=[('Service',row.get('category','unknown'),row) for row in value.get('categories',[])]
    cells.extend(('Phase',name,row) for name,row in value.get('phases',{}).items())
    for kind,name,row in cells:
        lines.append('Lifecycle coverage | '+kind+' | '+name.replace('_',' ')+' | '+
            ('Coverage available' if row.get('status')=='available' else labels.get(row.get('status'),'Unknown'))+' | '+'; '.join(row.get('reason_codes',[])))
        for entry in row.get('entries',[]):
            text='Coverage reference | '+str(entry.get('owner_level','unknown'))+' ledger | '+labels.get(entry.get('status'),'Unknown')
            amount=entry.get('present_value') or {}
            if entry.get('status')=='available' and amount.get('status')=='available':
                text+=' | '+str(amount.get('display_value'))+' '+str(amount.get('display_unit',amount.get('unit')))
            if entry.get('event_year') is not None:text+=' | Year '+str(entry['event_year'])
            lines.append(text)
    return lines


def _soc_lines(value):
    rows=value if isinstance(value,list) else (value or {}).get('items',[])
    gaps=(value or {}).get('coverage_gaps',[]) if isinstance(value,dict) else []
    unassessed=(value or {}).get('unassessed_instance_count',0) if isinstance(value,dict) else 0
    lines=[]
    if gaps or unassessed:
        lines.append('SOC coverage | '+str(len(gaps))+' slot coverage gaps | '+str(unassessed)+' unassessed elements')
        codes=sorted({code for gap in gaps for code in gap.get('reason_codes',[])})
        if codes:lines.append('SOC gaps | '+'; '.join(codes))
    if not rows:return lines+['SOC | No source facts supplied for this scope.']
    lines.append('SOC | Source facts only; project and assembly performance are not assessed.')
    for row in rows:
        fact=row.get('fact') or {}
        raw=fact.get('value')
        text=(json.dumps(raw,ensure_ascii=False,sort_keys=True) if isinstance(raw,(dict,list)) else str(raw)) if raw is not None else row.get('message','Unknown')
        lines.append('SOC | '+str(row.get('display_name',fact.get('type','Source fact')))+' | '+
            str(row.get('status','unknown'))+' | '+text+(' '+str(fact['unit']) if fact.get('unit') else ''))
        coverage=row.get('coverage_refs') or []
        if coverage:lines.append('SOC coverage | '+str(len(coverage))+' slot bindings | '+
            str(len({ref['component_instance_id'] for ref in coverage if ref.get('component_instance_id')}))+' elements')
        if row.get('conflicting_declarations'):lines.append('SOC | Conflicting declarations retained.')
    return lines


def _cost_phase_value(amount):
    unit = amount.get('display_unit', amount.get('unit', 'EUR'))
    if amount.get('status') == 'available' and amount.get('display_value') not in (None, 'Unknown'):
        return str(amount['display_value'])+' '+str(unit)
    if amount.get('status') in ('not_required', 'not_applicable'):
        return 'Not required' if amount['status']=='not_required' else 'Not applicable'
    subtotal = amount.get('known_subtotal_display')
    if type(subtotal) is str and re.fullmatch(r'-?\d+(?:\.\d{1,2})?', subtotal):
        return subtotal+' '+str(unit)+' | Known subtotal · incomplete'
    return 'No qualified amount' if amount else 'Not assessed'


def _label_lines(scene,view):
    inspection=scene.get('inspection') or {};slot_view=inspection.get('mode')=='selected_slot'
    component_view=inspection.get('mode')=='selected_component'
    lines=["SAVED CURRENT ASSESSMENT | ENV 50 years / "+scene.get('ECO_label','LCC · Selected assessment scope'),
        "Snapshot: "+str(view["snapshot_id"]),scene["slot_preview_scope"]]
    geometry=inspection.get('geometry') or {}
    if inspection.get('mode')=='selected_slot':
        codes=geometry.get('reason_codes') or []
        lines.append('Slot geometry | '+str(inspection.get('slot_id'))+' | '+str(geometry.get('status','unavailable'))+
            (' | '+'; '.join(codes) if codes else ''))
    if scene.get('legend_scope'):lines.append(scene['legend_scope'])
    missing_geometry=scene.get('missing_geometry_instance_ids') or []
    if missing_geometry:
        lines.append('Saved geometry unavailable for '+str(len(missing_geometry))+' accepted elements.')
    elif scene.get('geometry_coverage')=='unavailable':
        lines.append('No native geometry is available for this accepted scope.')
    lines += [('Attributable LCC' if row['domain']=='ECO' and row['role']=='COMPONENT' else
        'LCC · Selected assessment scope' if row['domain']=='ECO' else row['domain'])+" | "+str(row["display_name"])+" | "+
        ('Known subtotal: ' if row.get('display_basis')=='known_subtotal' else '')+str(row["display_value"])+" "+str(row["display_unit"])+
        (" | Thickness: "+str(row["thickness"].get("display_value_mm",row["thickness"]["display_value"]))+" "+
            str(row["thickness"].get("display_unit") if "display_value_mm" in row["thickness"] else row["thickness"].get("unit")) if row.get("thickness") else "")+
        (' | '+str(row['coverage_status'])+' scope: '+str(row.get('included_instance_count'))+' of '+str(row.get('accepted_instance_count'))+' accepted elements'
            if row.get('coverage_status') else '')+" | "+"; ".join(row["reason_codes"]) for row in scene["labels"]]
    for row in scene["labels"]:
        reference=(row.get('range') or {}).get('reference_coverage') or {}
        if reference.get('policy')=='qualified_comparable_reference_set_with_explicit_exclusions':
            title=('Partial reference set' if reference.get('coverage_status')=='partial' else 'No qualified reference range'
                if reference.get('coverage_status')=='unavailable' else 'Qualified reference set')
            if 'reference_candidate_count' in reference:
                title+=': '+str(reference['qualified_reference_candidate_count'])+'/'+str(reference['reference_candidate_count'])+' whole reference candidates; '+str(reference['qualified_use_count'])+'/'+str(reference['use_variant_count'])+' Uses'
            elif 'qualified_uuid_count' in reference:
                title+=': '+str(reference['qualified_uuid_count'])+'/'+str(reference['uuid_count'])+' UUIDs; '+str(reference['qualified_use_count'])+'/'+str(reference['use_variant_count'])+' Uses'
            elif 'numeric_slot_count' in reference:
                title+=': '+str(reference['numeric_slot_count'])+'/'+str(reference['required_slot_count'])+' slot ranges'
            lines.append(row['domain']+' | '+str(row['display_name'])+' | '+title)
            if (reference.get('comparison_basis') or {}).get('classification')=='provisional_early_design_comparison' or any(
                    (slot.get('comparison_basis') or {}).get('classification')=='provisional_early_design_comparison'
                    for slot in reference.get('slots',[])):
                lines.append(row['domain']+' | '+str(row['display_name'])+
                    ' | Provisional comparison: adopted whole-recipe model; source methods are not proven equivalent.')
            if reference.get('precision_interval_uuid_count',0)>0 or any(slot.get('precision_interval_uuid_count',0)>0 for slot in reference.get('slots',[])):
                lines.append(row['domain']+' | '+str(row['display_name'])+' | Source precision interval: original factors within '+
                    str((reference.get('source_precision_policy') or {}).get('display_relative_limit','the declared limit'))+'.')
        if (row.get('range') or {}).get('position_status')=='outside_reference_set':
            lines.append(row['domain']+' | '+str(row['display_name'])+' | Actual outside qualified reference set; no position or colour claim.')
        subtotal=row.get("known_subtotal") or {}
        total=row.get('total') or {}
        if row['domain']=='ECO' and row['role']=='COMPONENT' and total.get('status')=='available' and row.get('display_basis')!='total':
            lines.append('Attributable LCC | '+str(row['display_name'])+' | Attributable total: '+str(total['display_value'])+' €')
        if subtotal.get("status")=="available" and total.get("status")!="available" and row.get("status")!="available":
            lines.append(row["domain"]+" | "+str(row["display_name"])+" | Known subtotal: "+str(subtotal.get("display_value"))+" "+str(subtotal.get("display_unit",subtotal.get("unit"))))
        service=row.get('installation_service')
        if service and service.get('research_estimate') and (not slot_view or row.get('slot_id')==inspection['slot_id']):
            lines.append('Installation service | Fixed-recipe cost estimate; formwork and undeclared services are separate.')
        if row.get('role')=='SLOT' and (not slot_view or row.get('slot_id')==inspection['slot_id']) and type(service) is dict and service.get('schema_version')=='mas-slot-installation-service-view/1.0' and service.get('attribution_level')=='material_slot' and service.get('event_kind')=='initial_installation':
            for key,title in (('net_unit_price','Net installation service unit price'),('billing_quantity','Actual billing quantity'),
                    ('initial_amount','Initial installation service amount'),('initial_intensity','Initial installation service intensity')):
                fact=service.get(key) or {}
                lines.append('Installation service | '+str(row.get('display_name'))+' | '+title+' | '+
                    (str(fact.get('display_value'))+' '+str(fact.get('display_unit',fact.get('unit'))) if fact.get('status')=='available' else 'Unknown'))
    absent = set(scene.get('not_applicable_slot_ids', ()))
    for definition in (view.get('catalogue') or {}).get('material_slots', ()):
        if definition['slot_id'] in absent:
            lines.append(definition['display_name']+' | Not applicable · No layer installed')
    intensity=scene.get('env_intensity_sum')
    if intensity is not None:
        label=intensity.get('scope_label','Sum of element GWP intensities')
        prefix='Known subtotal: ' if intensity.get('coverage_status')=='partial' else ''
        lines.append('ENV detail | '+label+' | '+prefix+str(intensity.get('display_value','Unknown'))+' '+
            str(intensity.get('display_unit','kg CO₂ eq/m² BE')))
    lines.extend(_soc_lines(scene.get('SOC')))
    if slot_view:
        lines.append('Slot cost scope | Installation service is the primary value; lifecycle coverage does not create a slot LCC total.')
        selected=next((row for row in scene['labels'] if row.get('role')=='SLOT' and row.get('slot_id')==inspection['slot_id']),{})
        lines.extend(_slot_coverage_lines(selected.get('lifecycle_eco_coverage')))
        return lines
    ledger=scene.get("lifecycle_eco") or {}
    if component_view:
        lines.append('Shared building work packages | Refer to the separate building scope. This component has no allocation from those packages.')
    else:
        scope=scene.get('selection_summary') or {}
        cost=next((row for row in scene['labels'] if row['domain']=='ECO' and row['role'] in ('BUILDING','SELECTION')),{})
        coverage=('Complete saved cost coverage' if cost.get('status')=='available' else 'Partial cost coverage'
                  if (cost.get('known_subtotal') or {}).get('status')=='available' else 'Cost coverage unavailable')
        count=scope.get('object_count')
        lines.append('LCC coverage | '+coverage+(f' | {count} accepted objects' if type(count) is int else ''))
    for package in ledger.get("shared_building_work_packages",[]):
        kit=package.get('selected_scaffold_kit_ref') or {}
        title=package.get('label') or ('Scaffolding '+str(kit.get('permanent_id')) if kit else 'Building work package')
        text="Shared building work package | "+title+" | "+str(package.get('status','unknown'))+" | Component allocation: "+str(package.get('component_allocation','unknown'))
        amount=package.get('present_value') or {};subtotal=package.get('known_subtotal') or {}
        if component_view:
            reference=package.get('building_work_package_result_ref') or package.get('result_ref') or {}
            if reference.get('result_id'):text+=" | Saved reference: "+str(reference['result_id'])
        elif amount.get('status')=='available':text+=" | "+str(amount.get('display_value'))+" "+str(amount.get('display_unit',amount.get('unit')))
        elif subtotal.get('status')=='available':text+=" | Known subtotal: "+str(subtotal.get('display_value'))+" "+str(subtotal.get('display_unit',subtotal.get('unit')))
        lines.append(text)
    for phase in ("Construction","Replacement","Maintenance","End_of_life"):
        amount=(ledger.get("phases") or {}).get(phase) or {}
        lines.append("LCC phase view | "+phase.replace("_"," ")+" | "+_cost_phase_value(amount))
        if amount.get('reason_codes'):
            lines.append("LCC phase evidence | "+phase.replace("_"," ")+" | "+"; ".join(amount['reason_codes']))
    for category in ledger.get("categories",[]):
        name="Demolition & disposal (inseparable bucket)" if category["category"]=="combined_demolition_disposal" else category["category"].replace("_"," ")
        lines.append("LCC fee coverage | "+name+" | "+str(category.get("status","unknown"))+" | "+"; ".join(str(value) for value in category.get("missing_inputs",[])))
    lines.append("The four phases are views of the same six-category cashflow ledger; initial installation is one fee.")
    return lines


def render_projection(projection):
    """Actual Manual execution renders the same saved native projection."""
    need(type(projection) is dict and projection.get('schema_version')=='mas-native-saved-scene/1.0'
        and projection.get('model_writes')==0 and projection.get('analysis_started') is False
        and projection.get('business_values_recomputed') is False,'ORIGINAL_SAVED_SCENE_PROJECTION_REQUIRED')
    raw=json.dumps(projection['scene'],ensure_ascii=False,sort_keys=True,separators=(',',':'),allow_nan=False).encode('utf-8')
    need(hashlib.sha256(raw).hexdigest()==projection.get('scene_sha256'),'SAVED_NATIVE_SCENE_HASH_MISMATCH')
    returned=render_scene(projection['scene'],projection['assessment'])
    returned[1]=copy.deepcopy(projection['lines'])
    returned[2]['scene_sha256']=projection['scene_sha256']
    if projection.get('display_read_status')=='retained_saved_snapshot':
        returned[1][0]='SAVED SNAPSHOT RETAINED | Current native revalidation unavailable; no capture or calculation started.'
        returned[2]['native_read_error']=copy.deepcopy(projection.get('native_read_error'))
        returned[2]['display_read_status']='retained_saved_snapshot'
    return returned


def render_scene(scene,view):
    import clr
    clr.AddReference("ProtoGeometry");clr.AddReference("DSCoreNodes");clr.AddReference("GeometryColor")
    from System import Array
    from Autodesk.DesignScript.Geometry import Point,Surface
    from DSCore import Color
    from Modifiers import GeometryColor
    owned,preview=[],[]
    def keep(item):
        owned.append(item);return item
    try:
        for item in scene["shapes"]:
            rgb=[int(item["color"][i:i+2],16) for i in (1,3,5)]
            shape=keep(Point.ByCoordinates(*item["point"])) if item["kind"]=="point" else keep(Surface.ByPerimeterPoints(Array[Point]([keep(Point.ByCoordinates(*p)) for p in item["points"]])))
            preview.append(keep(GeometryColor.ByGeometryColor(shape,keep(Color.ByARGB(item["alpha"],*rgb)))))
        lines=_label_lines(scene,view)
        return [preview,lines,{"assessment":view,"display":{k:v for k,v in scene.items() if k!="shapes"},"model_writes":0,"analysis_started":False,"Dynamo_preview_created":True}]
    except BaseException as first:
        failures=[]
        for item in reversed(owned):
            try:
                item.Dispose()
            except BaseException as cleanup:
                failures.append(cleanup)
        if failures:
            raise BaseExceptionGroup("Saved preview creation and cleanup failed",[first,*failures])
        raise
