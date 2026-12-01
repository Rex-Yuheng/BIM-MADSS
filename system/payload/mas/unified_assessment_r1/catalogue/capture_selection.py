"""Read actual selection and bind it to explicit original-Owner library choices."""
from copy import deepcopy
import json
from .canonical_capture import digest,required_slots,validate_selected_membership, portable_material_reference, native_source_matches
from .canonical_identity import validate_catalogue

ADAPTERS = {category: 'original_' + category + '_native_v1' for category in
            ('foundation', 'internal_wall', 'floor', 'roof', 'window')}
FLOOR_FUNCTIONS = ('foundation', 'roof', 'floor')
FLOOR_FUNCTION_STALE = 'FLOOR_FUNCTION_STALE_CONFIRM_AGAIN'
NATIVE_FLOORS_CATEGORY_ID = -2000032  # Revit BuiltInCategory.OST_Floors
MODEL_SCOPE_KEYS = ('project_id', 'assessment_session_id', 'catalogue_ref', 'native_document_unique_id')

FACADE_METHOD_STATEMENT='Gross exterior rectangular native face edge length 脳 height; openings are not deducted. Unsupported or ambiguous walls remain Unknown.'


def scientific_adapter(category):
    """Implementation inventory, independently of catalogue slot definitions."""
    return {'external_wall':'original_external_wall_native_v1', **ADAPTERS}.get(category)


def native_capture_capabilities(catalogue):
    categories=[]
    for component in catalogue['main_components']:
        science=scientific_adapter(component)
        compound=component in ('external_wall','internal_wall','floor','roof','foundation')
        categories.append({'component_id':component,
            'geometry_capture':{'status':'implemented','adapter_id':'revit_selected_solid_geometry_v1'},
            'native_material_capture':{'status':'implemented','adapter_id':'revit_native_material_takeoff_v1',
                'conditions':['Category.HasMaterialQuantities; actual non-paint material IDs']},
            'native_quantities':{'status':'implemented','adapter_id':'revit_native_material_takeoff_v1',
                'conditions':['API-reported quantities only; unsupported or unavailable values remain gaps'],
                'reason_codes':[]},
            'compound_layers':{'status':'conditional' if compound else 'not_applicable',
                'adapter_id':'revit_host_compound_structure_v1' if compound else None,
                'reason_codes':[] if compound else ['WINDOW_FRAME_GLAZING_COMPOSITION_NOT_BOUND'],
                'conditions':['Actual HostObjAttributes compound structure; explicit library slot metadata only'] if compound else []},
            'scientific_assessment':{'status':'implemented' if science else 'not_implemented','adapter_id':science,
                'conditions':(['Exact catalogue slots, unambiguous native quantities, selected material version and applicable source Use',
                    'Explicit glazing material, pane thickness and glazing-plane area; no whole-window substitution'] if component=='window' else
                    ['Exact catalogue slots, uniform supported compound structure, actual native quantities and applicable source Use']),
                'reason_codes':[] if science else ['NATIVE_COMPONENT_SCIENTIFIC_ADAPTER_NOT_AVAILABLE']}})
    return {'schema_version':'mas-native-capture-capabilities/1.0',
            'catalogue_ref':deepcopy(catalogue['selected_ref']),'categories':categories}


def need(value,code):
    if not value:raise ValueError(code)


def validate_glazing_groups(rows, groups):
    """A group references native members; it never replaces their billing quantities."""
    need(type(groups) in (list,tuple),'GLAZING_GROUP_LIST_REQUIRED')
    objects={(row.get('identity') or {}).get('unique_id',row.get('instance_id')):row for row in rows}
    seen=set();group_ids=set()
    for group in groups:
        need(type(group) is dict and all(type(group.get(key)) is dict and all(
            type(group[key].get(field)) is str and group[key][field] for field in ('unique_id','version_guid'))
            for key in ('host',)),'GLAZING_GROUP_EXACT_HOST_REQUIRED')
        need('opening_host' in group,'GLAZING_GROUP_EXACT_HOST_REQUIRED')
        parent=group.get('opening_host')
        need((group.get('basis')=='native_declared_curtain_assembly' and parent is None) or
             (group.get('basis')=='native_embedded_curtain_opening' and type(parent) is dict and all(
              type(parent.get(field)) is str and parent[field] for field in ('unique_id','version_guid'))),
             'GLAZING_GROUP_EXACT_HOST_REQUIRED')
        ids=group.get('instance_ids');expected=group.get('expected_instance_ids')
        need(group.get('basis') in ('native_embedded_curtain_opening','native_declared_curtain_assembly') and group.get('component_id')=='window'
             and type(ids) is list and bool(ids) and all(type(uid) is str and uid for uid in ids) and ids==sorted(set(ids))
             and type(expected) is list and all(type(uid) is str and uid for uid in expected) and expected==sorted(set(expected)) and set(ids)<=set(expected)
             and all(uid in objects and objects[uid]['component_id']=='window' for uid in ids),
             'GLAZING_GROUP_EXACT_MEMBERS_REQUIRED')
        need(not seen.intersection(ids),'GLAZING_GROUP_OVERLAPPING_MEMBER')
        need(group.get('group_id')=='glazing:'+group['host']['unique_id']
             and group['group_id'] not in group_ids and group['host']['unique_id'] not in ids
             and (parent is None or parent['unique_id'] not in ids)
             and group.get('status')==('complete' if ids==expected else 'partial'),
             'GLAZING_GROUP_EXACT_HOST_REQUIRED')
        seen.update(ids);group_ids.add(group['group_id'])
    return groups


def scope_inventory_summary(rows, categories, groups=()):
    validate_glazing_groups(rows,groups)
    counts={key:sum(row['component_id']==key for row in rows) for key in categories}
    native_count=sum(counts.values())
    if 'window' in counts:counts['window']-=sum(len(group['instance_ids'])-1 for group in groups)
    return {'category_counts':counts,'scientific_native_count':native_count,
        'assessment_unit_count':sum(counts.values()),'background_count':len(rows)-native_count,
        'partial_glazing_groups':sum(group['status']!='complete' for group in groups)}


def _physical_document_instance(element,api):
    """A Model category includes definitions; require a native instance or 3D body."""
    def kind(*names):
        classes=tuple(getattr(api,name) for name in names if getattr(api,name,None) is not None)
        return bool(classes) and isinstance(element,classes)
    if element.Category is None or element.Category.CategoryType!=api.CategoryType.Model or element.ViewSpecific:
        return False,None
    if kind('ElementType','View','DatumPlane','CurveElement','Material','Phase','SpatialElement'):
        return False,None
    if kind('Group','RevitLinkInstance','HostObject','FamilyInstance','MEPCurve','DirectShape','ImportInstance'):
        return True,None
    # Other physical native classes remain discoverable without a category/ID
    # allowlist. Curves, symbols and information records do not establish a body.
    options=api.Options()
    def body(geometry):
        if geometry is None:return False
        for item in geometry:
            if isinstance(item,api.Solid) and item.Faces.Size>0:return True
            if isinstance(item,api.Mesh) and item.NumTriangles>0:return True
            if isinstance(item,api.GeometryInstance) and body(item.GetInstanceGeometry()):return True
        return False
    try:
        return body(element.get_Geometry(options)),None
    except Exception as error:
        return False,'NATIVE_PHYSICAL_INSTANCE_GEOMETRY_UNAVAILABLE:'+type(error).__name__
    finally:options.Dispose()


def _model_inventory(document, identifiers, api, backend, *, physical_document_only=False):
    """Expand nested native groups; only exact current-document leaves are assessed."""
    leaves,groups,gaps,root_ids={}, {}, {}, []
    physical={}
    def included(element):
        if not physical_document_only:return True
        key=int(element.Id.Value)
        if key not in physical:physical[key]=_physical_document_instance(element,api)
        accepted,reason=physical[key]
        if reason:gap(element.Id,element,reason)
        return accepted
    def gap(identifier,element,reason):
        row={'element_id':int(identifier.Value),'instance_id':None if element is None else str(element.UniqueId),'reason_code':reason}
        gaps[(row['element_id'],row['instance_id'],reason)]=row
    def visit(identifier,ancestry):
        element=document.GetElement(identifier)
        if element is None:gap(identifier,None,'SELECTED_NATIVE_ELEMENT_NOT_AVAILABLE');return set()
        uid=str(element.UniqueId)
        if not element.Document.Equals(document):gap(identifier,element,'LINKED_DOCUMENT_SELECTION_UNSUPPORTED');return set()
        if isinstance(element,api.RevitLinkInstance):gap(identifier,element,'LINKED_MODEL_SELECTION_UNSUPPORTED');return set()
        if isinstance(element,api.ElementType):gap(identifier,element,'TYPE_ONLY_SELECTION_NOT_ASSESSED');return set()
        if not included(element):return set()
        if isinstance(element,api.Group):
            if uid in ancestry:gap(identifier,element,'NATIVE_GROUP_MEMBERSHIP_CYCLE');return set()
            members=set()
            try:member_ids=list(element.GetMemberIds())
            except Exception as error:
                gap(identifier,element,'NATIVE_GROUP_MEMBERSHIP_UNAVAILABLE:'+type(error).__name__);return set()
            for member in sorted(member_ids,key=lambda value:int(value.Value)):
                members.update(visit(member,ancestry|{uid}))
            groups[uid]={'group_instance_id':uid,'member_instance_ids':sorted(members)}
            if not members:gap(identifier,element,'NATIVE_GROUP_HAS_NO_SUPPORTED_LEAF_INSTANCES')
            return members
        identity=backend.identity(element)
        key=(str(document.ProjectInformation.UniqueId),identity['unique_id'])
        leaves[key]={'identity':identity,
            'native_category':{'id':int(element.Category.Id.Value) if element.Category is not None else None,
                               'name':str(element.Category.Name) if element.Category is not None else ''}}
        return {uid}
    for identifier in sorted({int(value.Value):value for value in identifiers}.values(),key=lambda value:int(value.Value)):
        element=document.GetElement(identifier)
        if element is not None and included(element):root_ids.append(str(element.UniqueId))
        visit(identifier,set())
    return sorted(leaves.values(),key=lambda row:row['identity']['unique_id']),sorted(set(root_ids)),[
        groups[key] for key in sorted(groups)],sorted(gaps.values(),key=lambda row:(row['element_id'],row['reason_code']))


def inspect_model_selection(session, *, catalogue, scope_kind='selected_elements', inventory_source='selection',
                            accepted_roots=None):
    session.replay();validate_catalogue(catalogue)
    need(scope_kind in ('selected_elements','entire_building'),'EXPLICIT_MODEL_SCOPE_REQUIRED')
    need(inventory_source == 'selection' or (scope_kind, inventory_source) in (
        ('selected_elements', 'document_exterior_walls'), ('entire_building', 'document_inventory')),
        'EXPLICIT_BUILDING_INVENTORY_CHOICE_REQUIRED')
    host=session.modules['host'];_,api,manager,*_=host._api()
    document=manager.CurrentDBDocument;ui=manager.CurrentUIApplication.ActiveUIDocument
    need(document is not None and ui is not None and ui.Document.Equals(document),'ACTIVE_PROJECT_DOCUMENT_REQUIRED')
    if accepted_roots is not None:
        need(inventory_source=='selection' and isinstance(accepted_roots,list) and accepted_roots and
             all(isinstance(uid,str) and uid for uid in accepted_roots) and accepted_roots==sorted(set(accepted_roots)),
             'EXACT_ACCEPTED_SELECTION_ROOTS_REQUIRED')
        identifiers=[]
        for uid in accepted_roots:
            element=document.GetElement(uid)
            if element is not None:identifiers.append(element.Id)
    elif inventory_source=='selection':identifiers=list(ui.Selection.GetElementIds())
    elif inventory_source=='document_exterior_walls':
        identifiers=[wall.Id for wall in _document_facade_walls(document,api,session.modules['building_facade_capture'],catalogue)]
    else:
        collector=api.FilteredElementCollector(document).WhereElementIsNotElementType()
        try:
            identifiers=[element.Id for element in collector if element.Category is not None
                and element.Category.CategoryType==api.CategoryType.Model and not element.ViewSpecific]
        finally:collector.Dispose()
    backend=host.RevitBackend.for_current_document()
    rows,roots,groups,gaps=_model_inventory(document,identifiers,api,backend,
        physical_document_only=inventory_source=='document_inventory')
    selection={'document':_facade_document_identity(document,api),'objects':rows,
        'scope_kind':scope_kind,'inventory_source':inventory_source,'original_selected_ids':roots,
        'expanded_groups':groups,'selection_gaps':gaps,
        'group_versions':[{'instance_id':row['group_instance_id'],'version_id':str(document.GetElement(row['group_instance_id']).VersionGuid)} for row in groups]}
    counts={key:0 for key in catalogue['main_components']};unclassified=0
    collector=session.modules['building_facade_capture']
    for row in rows:
        element=document.GetElement(row['identity']['unique_id'])
        category=collector.model_component(element,api,catalogue)
        if category is None and collector._declared_panel_host(element,api,backend) is not None:
            category='window'
        row['component_id']=category
        row['display_name']=collector.model_display_name(element,api,row['identity'])
        if category=='floor':
            native_type=collector.floor_function_type(element,api)
            if native_type is not None:row['floor_function_type']=native_type
            row['material_slot_function']=collector.material_slot_function(element,api,backend,catalogue)
        if category in counts:counts[category]+=1
        else:unclassified+=1
    selection['glazing_groups']=collector.native_glazing_groups(document,rows,api,backend)
    summary=scope_inventory_summary(rows,catalogue['main_components'],selection['glazing_groups'])
    status='selection_required' if not rows else 'available'
    session.replay()
    return {'status':status,'selection':selection,'native_state_sha256':digest(selection),
        **summary,'unclassified_count':unclassified,'object_count':len(rows)}


def model_scope(selection, owner_scope, catalogue):
    scope={key:deepcopy(owner_scope[key]) for key in MODEL_SCOPE_KEYS[:-1]}
    need(scope['catalogue_ref']==catalogue['selected_ref'],'MODEL_CAPTURE_SELECTED_CATALOGUE_REQUIRED')
    scope['native_document_unique_id']=selection['selection']['document']['unique_id']
    need(owner_scope.get('native_document_unique_id') in (None,scope['native_document_unique_id']),
         'MODEL_CAPTURE_OWNER_DOCUMENT_SCOPE_MISMATCH')
    return scope


def accepted_floor_functions(accepted, scope):
    if accepted and all(accepted['scope'].get(key)==scope[key] for key in MODEL_SCOPE_KEYS):
        return accepted.get('floor_function_bindings', {})
    return {}


def floor_function_choice(scope, row, component, catalogue):
    need(component in FLOOR_FUNCTIONS and component in catalogue['main_components'], 'FLOOR_FUNCTION_NOT_IN_SELECTED_CATALOGUE')
    need(row.get('floor_function_type') is not None, 'FLOOR_FUNCTION_REQUIRES_NATIVE_FLOOR_AND_TYPE')
    return {'scope':deepcopy(scope), 'instance':{key:row['identity'][key] for key in ('unique_id','version_guid')},
        'native_type':deepcopy(row['floor_function_type']), 'component_id':component,
        'confirmation':'explicit_native_preview'}


def apply_floor_functions(selection, *, owner_scope, catalogue, accepted_model, function_choices):
    scope=model_scope(selection,owner_scope,catalogue)
    previous=accepted_floor_functions(accepted_model,scope)
    preview=deepcopy(selection);rows=preview['selection']['objects']
    need(set(function_choices)<={row['identity']['unique_id'] for row in rows}, 'FLOOR_FUNCTION_OUTSIDE_DISPLAYED_PREVIEW')
    counts={key:0 for key in catalogue['main_components']}
    for row in rows:
        uid=row['identity']['unique_id'];proposed=function_choices.get(uid);saved=previous.get(uid)
        if proposed is not None:
            need(proposed==floor_function_choice(scope,row,proposed.get('component_id'),catalogue),
                 'FLOOR_FUNCTION_CHOICE_CHANGED_REFRESH_PREVIEW')
        binding=proposed or saved
        if binding is not None:
            native_type=row.get('floor_function_type')
            if (native_type is None or binding['native_type']!=native_type
                    or binding['instance']['version_guid']!=row['identity']['version_guid']):
                binding=None
            row['floor_function']={'binding':deepcopy(binding),'native_type':deepcopy(native_type)}
            row['component_id']=None if binding is None else binding['component_id']
        if row['component_id'] in counts:counts[row['component_id']]+=1
    preview.update(scope_inventory_summary(rows,catalogue['main_components'],preview['selection'].get('glazing_groups',[])))
    preview['unclassified_count']=len(rows)-sum(counts.values())
    preview['native_state_sha256']=digest(preview['selection'])
    return preview


def prepare_model_capture(session, *, selection, owner_scope, catalogue, acceptance_intent, confirmed_building=False,
                          facade_publication=None, accepted_model=None, function_choices=None, accepted_roots=None):
    state=selection['selection']
    def inspect():
        preview=inspect_model_selection(session,catalogue=catalogue,scope_kind=state['scope_kind'],
            inventory_source=state['inventory_source'],**({'accepted_roots':accepted_roots} if accepted_roots is not None else {}))
        return apply_floor_functions(preview,owner_scope=owner_scope,catalogue=catalogue,
            accepted_model=accepted_model,function_choices=function_choices or {})
    current=inspect()
    need(selection==current,'MODEL_SELECTION_CHANGED_REFRESH_PREVIEW')
    need(current['status']=='available','SELECT_MODEL_OBJECTS_WITHIN_HOST_CAPTURE_BUDGET')
    need(state['scope_kind']!='entire_building' or confirmed_building is True,'EXPLICIT_DISPLAYED_BUILDING_INVENTORY_CONFIRMATION_REQUIRED')
    host=session.modules['host'];_,api,manager,*_=host._api()
    document=manager.CurrentDBDocument
    backend=host.RevitBackend.for_current_document()
    selected=[document.GetElement(row['identity']['unique_id']) for row in current['selection']['objects']]
    scope=model_scope(current,owner_scope,catalogue)
    selection_scope={'schema_version':'mas-native-selection-scope/1.0','kind':state['scope_kind'],
        'inventory_source':state['inventory_source'],
        'confirmation':'explicit_selected_inventory' if state['scope_kind']=='selected_elements' else 'explicit_building_inventory',
        'instance_ids':sorted(row['identity']['unique_id'] for row in state['objects']),
        'original_selected_ids':deepcopy(state['original_selected_ids'] if accepted_roots is None else accepted_roots),
        'expanded_groups':deepcopy(state['expanded_groups'])}
    if state.get('glazing_groups'):selection_scope['glazing_groups']=deepcopy(state['glazing_groups'])
    refresh=prepare_confirmed_facade_refresh(session,document,api,scope,facade_publication,catalogue=catalogue)
    collect=session.modules['building_facade_capture'].collect_model_capture
    capabilities=native_capture_capabilities(catalogue)
    functions={row['identity']['unique_id']:row['floor_function'] for row in state['objects'] if 'floor_function' in row}
    packets=[collect(document,selected[start:start+64],api,backend,scope,catalogue,
        lambda doc:_facade_document_identity(doc,api),acceptance_intent,capabilities,
        **({'floor_functions':functions} if functions else {}))
        for start in range(0,len(selected),64)]
    packet=merge_model_capture_batches(packets,selection_scope=selection_scope,
        selection_gaps=state['selection_gaps'],confirmed_facade_refresh=refresh)
    session.replay()
    need(inspect()==current,'MODEL_SELECTION_CHANGED_DURING_CAPTURE')
    return packet


def merge_model_capture_batches(packets, *, selection_scope, selection_gaps, confirmed_facade_refresh):
    """One immutable model; each native geometry read keeps the original 64-object budget."""
    need(bool(packets),'MODEL_CAPTURE_BATCHES_REQUIRED')
    packet=deepcopy(packets[0]);observation=packet['observation'];objects=[]
    for part in packets:
        need(part['schema_version']=='mas-canonical-model-native-capture/1.0'
            and all(part[key]==packet[key] for key in ('assessment_scope','catalogue_ref','acceptance_intent','status'))
            and part['observation']['document_before']==part['observation']['document_after']==observation['document_before']
            and 0<len(part['observation']['objects'])<=64,'MODEL_CAPTURE_BATCH_SCOPE_OR_DOCUMENT_CHANGED')
        objects.extend(deepcopy(part['observation']['objects']))
    ids=[row['instance_id'] for row in objects]
    need(len(ids)==len(set(ids)) and sorted(ids)==selection_scope['instance_ids'],'MODEL_CAPTURE_BATCH_INVENTORY_MISMATCH')
    observation['objects']=sorted(objects,key=lambda row:row['instance_id'])
    observation['selection_scope']=deepcopy(selection_scope)
    if selection_gaps:observation['selection_gaps']=deepcopy(selection_gaps)
    if confirmed_facade_refresh is not None:
        facade=(confirmed_facade_refresh.get('packet') or {}).get('observation')
        need(facade is None or facade['document_before']==facade['document_after']==observation['document_before'],
            'MODEL_FACADE_DEPENDENCY_DOCUMENT_CHANGED')
        observation['confirmed_facade_refresh']=deepcopy(confirmed_facade_refresh)
    sha=digest(observation)
    packet['snapshot_identity']={'snapshot_id':'canonical-model-observation-sha256:'+sha,
        'semantic_observation_sha256':sha,'full_model_snapshot':False}
    packet['request_id']='canonical-model-capture-'+digest({'assessment_scope':packet['assessment_scope'],
        'catalogue_ref':packet['catalogue_ref'],'semantic_observation_sha256':sha,'acceptance_intent':packet['acceptance_intent']})
    if len(packets)>1:packet['schema_version']='mas-canonical-model-native-capture/1.1'
    return packet


def merge_native_expectations(expectations):
    """Join bounded exact inventories; a version change or overlap invalidates the whole read."""
    need(bool(expectations),'MODEL_HOST_BATCHES_REQUIRED')
    result=deepcopy(expectations[0]);objects=[]
    common={k:v for k,v in result['native'].items() if k!='objects'}
    for value in expectations:
        need(set(value)=={'workspace_guid','native'} and value['workspace_guid']==result['workspace_guid']
            and {k:v for k,v in value['native'].items() if k!='objects'}==common
            and type(value['native']['objects']) is list and 0<len(value['native']['objects'])<=64,
            'MODEL_HOST_BATCH_DOCUMENT_OR_WORKSPACE_CHANGED')
        objects.extend(deepcopy(value['native']['objects']))
    need(len({row['unique_id'] for row in objects})==len(objects),'MODEL_HOST_BATCH_DUPLICATE_INSTANCE')
    result['native']['objects']=sorted(objects,key=lambda row:row['unique_id'])
    return result


def partition_host_expectation(binding, expectation, *, project_client_tokens=None):
    """Fit the Owner request and, on the live path, its original project-client relay."""
    objects=expectation['native']['objects'];parts=[];current=[]
    def part(rows):return {**expectation,'native':{**expectation['native'],'objects':rows}}
    def size(command):
        return len(json.dumps(command,ensure_ascii=False,sort_keys=True,separators=(',',':'),
            allow_nan=False).encode('utf-8'))
    def fits(rows):
        value=part(rows)
        return (size({'binding':binding,'host_expectation':value})<=16384
            and (project_client_tokens is None or
                size({**project_client_tokens,'host_expectation':value})<=4096))
    for row in objects:
        if current and (len(current)==64 or not fits(current+[row])):
            parts.append(deepcopy(part(current)));current=[]
        if not current:
            need(fits([row]),'UNIFIED_HOST_BINDING_SINGLE_OBJECT_EXCEEDS_BUDGET')
        current.append(row)
    if current:parts.append(deepcopy(part(current)))
    need(bool(parts),'MODEL_HOST_BATCHES_REQUIRED')
    return parts


def merge_model_host_receipts(receipts):
    need(bool(receipts),'MODEL_HOST_BATCHES_REQUIRED')
    first=receipts[0]
    for receipt in receipts:
        need(receipt.get('schema_version')=='mas-canonical-host-project-binding/1.0'
            and all(receipt.get(key)==first.get(key) for key in ('binding','owner_pid','transport_instance_id'))
            and receipt.get('status') in ('native_bound','project_connected_native_unbound')
            and receipt.get('scientific_input_accepted_by_connection') is False,
            'MODEL_HOST_BATCH_OWNER_OR_BINDING_CHANGED')
        need(len(partition_host_expectation(receipt['binding'],receipt['host_expectation']))==1,
            'MODEL_HOST_BATCH_COMMAND_BUDGET_EXCEEDED')
    if len(receipts)==1:return deepcopy(first)
    return {**{key:deepcopy(first[key]) for key in ('binding','owner_pid','transport_instance_id')},
        'schema_version':'mas-canonical-host-capture-batches/1.0',
        'status':'native_bound' if all(row['status']=='native_bound' for row in receipts) else 'project_connected_native_unbound',
        'scientific_input_accepted_by_connection':False,
        'host_expectation':merge_native_expectations([row['host_expectation'] for row in receipts]),
        'batches':deepcopy(receipts)}


def inspect_current_selection(session,*,catalogue):
    session.replay();host=session.modules['host']
    _,DB,manager,*_=host._api()
    document=manager.CurrentDBDocument;ui=manager.CurrentUIApplication.ActiveUIDocument
    need(document is not None and ui is not None and ui.Document.Equals(document),'ACTIVE_PROJECT_DOCUMENT_REQUIRED')
    selected=list(ui.Selection.GetElementIds())
    need(len(selected)==1,'SELECT_EXACTLY_ONE_COMPONENT_FOR_CAPTURE')
    element=document.GetElement(selected[0])
    if not isinstance(element,DB.Wall) or element.WallType.Kind!=DB.WallKind.Basic:
        return dict(status='unsupported_native_geometry_adapter',component_category=None,model_writes=0,
            reason='Only the registered external-wall capture adapter is available for this selection.')
    target=dict(document_unique_id=str(document.ProjectInformation.UniqueId),wall_unique_id=str(element.UniqueId))
    backend=host.RevitBackend(target);state=backend.inspect();materials=[]
    for layer in state['compound_structure']['layers']:
        material=document.GetElement(layer['material']['unique_id'])
        need(material is not None and isinstance(material,DB.Material),'SELECTED_COMPONENT_MATERIAL_BINDING_UNAVAILABLE')
        payload=backend._get(material)
        need(type(payload) is dict and payload.get('kind')=='material'
             and (portable_material_reference(payload,catalogue) is not None or all(k in payload for k in ('library_identity','release_binding','canonical_slot_id'))),
             'SELECTED_COMPONENT_MATERIAL_NOT_BOUND_TO_ACCEPTED_LIBRARY')
        materials.append(dict(layer=deepcopy(layer),payload=deepcopy(payload)))
    session.replay()
    return inspect_snapshot(dict(target=target,state=state,materials=materials),catalogue=catalogue)


def inspect_snapshot(snapshot,*,catalogue):
    validate_catalogue(catalogue)
    state=snapshot['state'];target=snapshot['target'];materials=snapshot['materials']
    need(target==dict(document_unique_id=state['document']['unique_id'],wall_unique_id=state['wall']['unique_id']),
         'CAPTURE_SELECTION_NATIVE_DOCUMENT_OR_WALL_CHANGED')
    need([m['layer'] for m in materials]==state['compound_structure']['layers'],'CAPTURE_SELECTION_LAYER_INVENTORY_CHANGED')
    roles=[m['payload'].get('canonical_slot_id') for m in materials]
    categories=[category for category in catalogue['main_components']
        if len(roles)==len(set(roles)) and set(roles)==set(required_slots(catalogue,category))]
    need(len(categories)==1,'SELECTED_COMPONENT_EXACT_BOUND_SLOT_INVENTORY_REQUIRED')
    if categories[0]!='external_wall':
        return dict(status='unsupported_native_geometry_adapter',component_category=categories[0],model_writes=0,
            reason='No registered native capture adapter is available for this component category.')
    return dict(status='available',snapshot=deepcopy(snapshot),native_state_sha256=digest(state),component_category='external_wall')


def matching_options(selection,*,library_views,assessment_scope,package_ref):
    need(selection.get('status')=='available','CAPTURE_SELECTION_UNAVAILABLE')
    rows=[]
    for material in selection['snapshot']['materials']:
        payload=material['payload'];slot=payload['canonical_slot_id'];view=library_views[slot]
        need(view.get('schema_version')=='mas-canonical-material-library-read/1.0' and view.get('assessment_scope')==assessment_scope
             and view.get('query')==dict(schema_version='mas-material-library-query/1.0',package_ref=package_ref,canonical_slot_id=slot),
             'CAPTURE_LIBRARY_SCOPE_RELEASE_OR_SLOT_CHANGED')
        options=[]
        for record in view['choices']:
            for choice in record['Use_choices']:
                binding=choice.get('source_binding')
                if (binding is not None and binding['canonical_slot_id']==slot and native_source_matches(payload,binding)):
                    need(binding['qualified_Use_ref']['canonical_slot_id']==slot and record['record_ref']==binding['imported_record_ref']
                         and record['source_profile_id']==binding['source_profile_id'],'CAPTURE_LIBRARY_RECORD_PROFILE_USE_CHANGED')
                    if binding not in options:options.append(deepcopy(binding))
        rows.append(dict(canonical_slot_id=slot,material=deepcopy(material['layer']['material']),
            native_width=deepcopy(material['layer']['width']['si']),options=options,
            status='unique' if len(options)==1 else 'explicit_Use_choice_required' if options else 'unavailable',
            reason=None if options else 'STORED_PHYSICAL_BINDING_HAS_NO_MATCHING_CURRENT_RELEASE_PROFILE_USE'))
    return rows


def prepare_capture_plan(selection,*,current_selection,options,selected_uses,assessment_scope,catalogue):
    need(selection.get('status')==current_selection.get('status')=='available'
         and selection['native_state_sha256']==current_selection['native_state_sha256']
         and selection['snapshot']==current_selection['snapshot'],'CAPTURE_SELECTION_CHANGED_READ_AGAIN')
    target=selection['snapshot']['target']
    need(assessment_scope.get('catalogue_ref')==catalogue['selected_ref']
         and assessment_scope.get('native_document_unique_id')==target['document_unique_id'],
         'CAPTURE_CURRENT_PROJECT_CATALOGUE_DOCUMENT_SCOPE_REQUIRED')
    need(set(selected_uses)=={r['canonical_slot_id'] for r in options},'CAPTURE_EXPLICIT_ALL_SLOT_USES_REQUIRED')
    bindings=[]
    for row in options:
        matches=[b for b in row['options'] if b['qualified_Use_ref']['use_id']==selected_uses[row['canonical_slot_id']]]
        need(len(matches)==1,'CAPTURE_EXACT_AVAILABLE_USE_MUST_BE_SELECTED')
        bindings.append(deepcopy(matches[0]))
    validate_selected_membership(bindings,catalogue,'external_wall')
    return dict(assessment_scope=deepcopy(assessment_scope),catalogue_ref=deepcopy(catalogue['selected_ref']),
        component_category='external_wall',target=deepcopy(target),source_bindings=bindings)


def _document_facade_walls(document, api, collector, catalogue):
    """Identify supported physical exterior walls with the whole-model classifier."""
    walls = api.FilteredElementCollector(document).OfClass(api.Wall).WhereElementIsNotElementType()
    try:
        return [wall for wall in walls if not wall.ViewSpecific and
                collector.model_component(wall, api, catalogue) == 'external_wall']
    finally:
        walls.Dispose()


def _facade_selection(session, *, inventory_source='selection', catalogue=None):
    session.replay();host=session.modules['host'];clr,DB,manager,*_=host._api()
    document=manager.CurrentDBDocument;ui=manager.CurrentUIApplication.ActiveUIDocument
    need(document is not None and ui is not None and ui.Document.Equals(document)
         and not document.IsFamilyDocument,'ACTIVE_PROJECT_DOCUMENT_REQUIRED')
    need(str(document.Application.VersionNumber)=='2026' and str(document.Application.VersionBuild)=='26.5.0.55',
         'VERIFIED_REVIT_2026_5_BUILD_REQUIRED')
    need(inventory_source in ('selection','document_inventory'),'BUILDING_FACADE_EXACT_INVENTORY_SOURCE_REQUIRED')
    automatic = inventory_source == 'document_inventory'
    if automatic:
        validate_catalogue(catalogue)
        collector = session.modules['building_facade_capture']
        elements = _document_facade_walls(document,DB,collector,catalogue)
    else:
        elements = [document.GetElement(value) for value in ui.Selection.GetElementIds()]
    walls = [element for element in elements if isinstance(element,DB.Wall)]
    need(walls,'NO_SUPPORTED_EXTERIOR_WALLS_IN_DOCUMENT' if automatic else 'SELECT_BUILDING_FACADE_WALLS_FOR_CAPTURE')
    context=[element for element in elements if not isinstance(element,DB.Wall)]
    need(all(element is not None and element.Document.Equals(document) for element in elements)
         and all(isinstance(element,DB.RoofBase) or (isinstance(element,DB.Floor)
             and int(element.Category.Id.Value)==int(DB.BuiltInCategory.OST_StructuralFoundation)) for element in context),
         'BUILDING_FACADE_SELECTION_REQUIRES_WALLS_AND_OPTIONAL_ROOF_OR_FOUNDATION_CONTEXT')
    name_property=clr.GetClrType(DB.Element).GetProperty('Name')
    rows=[dict(unique_id=str(wall.UniqueId),element_id=int(wall.Id.Value),version_guid=str(wall.VersionGuid),
        name=str(name_property.GetValue(wall))) for wall in walls]
    need(len(rows)==len({row['unique_id'] for row in rows}),'BUILDING_FACADE_SELECTION_DUPLICATE_WALL')
    context_rows=[dict(unique_id=str(element.UniqueId),element_id=int(element.Id.Value),
        version_guid=str(element.VersionGuid),name=str(name_property.GetValue(element)),
        component_id='roof' if isinstance(element,DB.RoofBase) else 'foundation',
        native_category_id=int(element.Category.Id.Value),native_category_name=str(element.Category.Name)) for element in context]
    need(len(elements)<=64,'ORIGINAL_HOST_EXPECTATION_OBJECT_BUDGET_EXCEEDED')
    state=dict(document=_facade_document_identity(document,DB),walls=sorted(rows,key=lambda row:row['unique_id']),
        geometry_only_context=sorted(context_rows,key=lambda row:row['unique_id']))
    if automatic:
        state['inventory_source'] = inventory_source
    session.replay();return document,walls,DB,state


def _facade_document_identity(document,DB):
    version=DB.Document.GetDocumentVersion(document)
    try:
        return dict(unique_id=str(document.ProjectInformation.UniqueId),title=str(document.Title),path=str(document.PathName),
            document_version_guid=str(version.VersionGUID),document_number_of_saves=int(version.NumberOfSaves),
            project_information_version_guid=str(document.ProjectInformation.VersionGuid),is_modified=bool(document.IsModified))
    finally:version.Dispose()


def inspect_building_facade_selection(session, *, inventory_source='selection', catalogue=None):
    return dict(status='available',selection=_facade_selection(session,inventory_source=inventory_source,catalogue=catalogue)[3])


def prepare_building_facade_capture(session,*,selection,owner_scope,scope_template,catalogue,confirmed_complete,
                                    independent_selected_wall=False,facade_measurement_method=None):
    need(confirmed_complete is True,'EXPLICIT_COMPLETE_FACADE_WALL_SELECTION_CONFIRMATION_REQUIRED')
    need(type(scope_template) is dict and set(scope_template)=={'project_id','assessment_session_id','scenario_id','method_id'}
         and all(type(value) is str and value for value in scope_template.values()),'SELECTED_BUILDING_FACADE_CAPTURE_SCOPE_UNAVAILABLE')
    need(owner_scope.get('catalogue_ref')==catalogue['selected_ref']
         and all(owner_scope.get(key)==scope_template[key] for key in ('project_id','assessment_session_id')),
         'BUILDING_FACADE_CURRENT_PROJECT_SESSION_CATALOGUE_MISMATCH')
    inventory_source = selection['selection'].get('inventory_source','selection')
    need(not independent_selected_wall or inventory_source == 'selection', 'INDEPENDENT_FACADE_SCOPE_REQUIRES_EXPLICIT_SELECTION')
    document,walls,DB,current=_facade_selection(session,inventory_source=inventory_source,catalogue=catalogue)
    need(selection==dict(status='available',selection=current),'BUILDING_FACADE_SELECTION_CHANGED_READ_AGAIN')
    document_id=current['document']['unique_id'];ids=sorted(row['unique_id'] for row in current['walls'])
    need(owner_scope.get('native_document_unique_id') in (None,document_id),'BUILDING_FACADE_DOCUMENT_SCOPE_MISMATCH')
    identity=dict(native_document_unique_id=document_id,selected_wall_unique_ids=ids)
    scope={**deepcopy(scope_template),'native_document_unique_id':document_id,
        'building_scope_id':'confirmed-facade-selection:'+digest(identity)}
    confirmation=dict(confirmed_complete_facade_wall_selection=True,selected_wall_unique_ids=ids,
        identity_kind='confirmed_native_facade_selection_scope',
        statement='The selected walls form the complete building facade scope for this assessment.',
        method_basis=FACADE_METHOD_STATEMENT)
    if inventory_source == 'document_inventory':
        confirmation['facade_inventory_source'] = inventory_source
        confirmation['statement'] = 'The confirmed Revit exterior-wall inventory defines the facade scope for this assessment.'
    if facade_measurement_method is not None:
        contracts = session.modules['contracts']
        need(type(facade_measurement_method) is str and facade_measurement_method in contracts.FACADE_METHOD_STATEMENTS
             and not independent_selected_wall,
             'EXPLICIT_BUILDING_FACADE_MEASUREMENT_METHOD_REQUIRED')
        confirmation.update(facade_measurement_method=facade_measurement_method,
                            method_basis=contracts.FACADE_METHOD_STATEMENTS[facade_measurement_method])
    if independent_selected_wall:
        need(len(ids)==1,'INDEPENDENT_WALL_SCOPE_REQUIRES_ONE_EXACT_SELECTED_WALL')
        confirmation['assessment_scope_adoption']={
            'schema_version':'mas-single-selected-wall-assessment-scope/1.0',
            'scope_kind':'independent_selected_wall_test',
            'native_document_unique_id':document_id,'component_instance_id':ids[0],
            'other_components_excluded':True,
            'installation_scaffold_cost_boundary':'excluded_by_explicit_project_assumption'}
        confirmation['statement']='This one selected wall is the complete independent test scope; all other walls are excluded.'
    contexts=current['geometry_only_context']
    if contexts:
        confirmation['geometry_only_context_unique_ids']=[row['unique_id'] for row in contexts]
        confirmation['context_assessment_scope']='geometry_only_excluded_from_assessment'
    backend=session.modules['host'].RevitBackend(dict(document_unique_id=document_id,wall_unique_id=ids[0]))
    display=[dict(unique_id=str(wall.UniqueId),component_id='external_wall',assessed=True) for wall in walls]
    display.extend(dict(unique_id=row['unique_id'],component_id=row['component_id'],assessed=False) for row in contexts)
    packet=session.modules['building_facade_capture'].collect_building_facades(document,walls,DB,scope,
        lambda doc:_facade_document_identity(doc,DB),confirmation,
        display_objects=session.modules['building_facade_capture'].collect_display_geometry(document,display,DB,backend))
    if facade_measurement_method == session.modules['contracts'].LEVEL_FACADE_METHOD:
        level_count = len(facade_level_dependencies(packet['observation']['facades']))
        need(len(walls) + len(contexts) + level_count <= 64, 'FACADE_LEVEL_NATIVE_HOST_INVENTORY_EXCEEDS_BOUND')
    session.replay();return packet


def prepare_confirmed_facade_refresh(session, document, api, scope, publication, *, catalogue=None):
    """Explicit Run refreshes the adopted facade set, never the analysis selection."""
    if not publication or not publication.get('native_capture_ref'):
        return None
    original_scope=publication['scope']
    if any(original_scope.get(key)!=scope.get(key) for key in
            ('project_id','assessment_session_id','native_document_unique_id')):
        return None
    ids=sorted(row['unique_id'] for row in publication.get('native_facade_inventory',[]))
    need(ids and len(ids)==len(set(ids)), 'CONFIRMED_FACADE_UNIQUE_INVENTORY_REQUIRED')
    base={'source_native_capture_ref':deepcopy(publication['native_capture_ref'])}
    if publication.get('facade_inventory_source') == 'document_inventory':
        collector = session.modules['building_facade_capture']
        walls = _document_facade_walls(document,api,collector,catalogue)
        if sorted(str(wall.UniqueId) for wall in walls) != ids:
            return {**base,'status':'unavailable','reason_codes':['FACADE_DOCUMENT_INVENTORY_CHANGED_REVIEW_AGAIN']}
    else:
        walls = [document.GetElement(uid) for uid in ids]
    if any(wall is None or not isinstance(wall,api.Wall) or not wall.Document.Equals(document) for wall in walls):
        return {**base,'status':'unavailable','reason_codes':['CONFIRMED_FACADE_MEMBER_MISSING_OR_UNSUPPORTED']}
    confirmation={'confirmed_complete_facade_wall_selection':True,'selected_wall_unique_ids':ids}
    if publication.get('facade_inventory_source') == 'document_inventory':
        confirmation['facade_inventory_source'] = 'document_inventory'
    if 'facade_measurement_method' in publication:
        contracts = session.modules['contracts']
        method = publication['facade_measurement_method']
        need(type(method) is str and method in contracts.FACADE_METHOD_STATEMENTS,
             'CONFIRMED_BUILDING_FACADE_MEASUREMENT_METHOD_REQUIRED')
        confirmation.update(facade_measurement_method=method, method_basis=contracts.FACADE_METHOD_STATEMENTS[method])
    packet=session.modules['building_facade_capture'].collect_building_facades(
        document,walls,api,deepcopy(original_scope),lambda doc:_facade_document_identity(doc,api),confirmation)
    return {**base,'status':'observed','packet':packet}


def _native_version_ref(value):
    return type(value) is dict and set(value)=={'unique_id','version_guid'} and all(type(v) is str and v for v in value.values())


def facade_level_dependencies(rows):
    levels = {}
    for row in rows:
        for proof in row['native_measurement_refs']:
            if 'native_wall_level_constraints' not in proof:
                continue
            constraints = proof['native_wall_level_constraints']
            for role in ('base', 'top'):
                level = constraints[role]
                identity = {key: level[key] for key in ('element_id', 'unique_id', 'version_guid', 'project_elevation_internal_ft')}
                uid = identity['unique_id']
                need(uid not in levels or levels[uid] == identity, 'FACADE_LEVEL_DEPENDENCY_CONFLICT')
                levels[uid] = identity
    return [{key: levels[uid][key] for key in ('unique_id', 'version_guid')} for uid in sorted(levels)]


def model_capture_inventory(packet):
    """Join the instance, confirmed facade and Floor type dependencies in Host order."""
    rows=[]
    for obj in packet['observation']['objects']:
        instance={'unique_id':obj['instance_id'],'version_guid':obj['identity_binding']['version_id']}
        rows.append(instance)
        if 'floor_function' not in obj:continue
        function=obj['floor_function']
        need(type(function) is dict and set(function)=={'binding','native_type'}, 'MODEL_FLOOR_FUNCTION_SHAPE_REQUIRED')
        native_type=function['native_type'];binding=function['binding']
        if native_type is not None:
            need(_native_version_ref(native_type) and native_type['unique_id']!=instance['unique_id']
                 and obj.get('native_category',{}).get('id')==NATIVE_FLOORS_CATEGORY_ID,
                 'MODEL_FLOOR_FUNCTION_NATIVE_FLOOR_TYPE_REQUIRED')
            rows.append(native_type)
        if binding is None:
            need(obj.get('component_id') is None and FLOOR_FUNCTION_STALE in obj['reason_codes']
                 and 'native_observation' not in obj, 'MODEL_FLOOR_FUNCTION_STALE_MUST_REMAIN_PENDING')
            continue
        component=obj.get('component_id');scope=packet['assessment_scope']
        need(native_type is not None and component in FLOOR_FUNCTIONS and binding=={
            'scope':scope,'instance':instance,'native_type':native_type,'component_id':component,
            'confirmation':'explicit_native_preview'}, 'MODEL_FLOOR_FUNCTION_EXACT_SCOPE_AND_IDENTITY_REQUIRED')
        observed=obj.get('native_observation')
        if observed is not None:
            need(observed.get('component_id')==component
                 and all((observed.get('native_type') or {}).get(key)==value for key,value in native_type.items())
                 and all((observed.get('element') or {}).get(key)==value for key,value in instance.items()),
                 'MODEL_FLOOR_FUNCTION_OBSERVATION_MISMATCH')
    groups=(packet['observation'].get('selection_scope') or {}).get('glazing_groups',[])
    validate_glazing_groups(packet['observation']['objects'],groups)
    for group in groups:
        for key in ('host','opening_host'):
            identity=group[key]
            if key=='opening_host' and identity is None:continue
            need(_native_version_ref(identity),'GLAZING_GROUP_NATIVE_VERSION_REQUIRED')
            rows.append(deepcopy(identity))
        objects={obj['instance_id']:obj for obj in packet['observation']['objects']}
        for uid in group['instance_ids']:
            relation=objects[uid].get('native_glazing_membership',{})
            need(relation.get('membership_source')=='CurtainGrid.GetPanelIds'
                 and all(relation.get('host',{}).get(key)==value for key,value in group['host'].items())
                 and relation.get('panel',{}).get('unique_id')==uid,
                 'GLAZING_GROUP_CAPTURED_MEMBER_RELATION_REQUIRED')
    refresh=packet['observation'].get('confirmed_facade_refresh')
    if refresh and refresh.get('status')=='observed':
        facades = refresh['packet']['observation']['facades']
        rows.extend({'unique_id':row['native_identity_refs'][0]['element_unique_id'],
                     'version_guid':row['native_identity_refs'][0]['version_guid']}
                     for row in facades)
        rows.extend(facade_level_dependencies(facades))
    indexed={}
    for row in rows:
        need(row['unique_id'] not in indexed or indexed[row['unique_id']]==row,
             'MODEL_NATIVE_DEPENDENCY_VERSION_CONFLICT')
        indexed[row['unique_id']]=row
    return [indexed[key] for key in sorted(indexed)]


def retain_floor_functions(model, previous_model):
    """Carry unselected choices through the original model-head compare-and-swap."""
    scope={key:model['scope'][key] for key in MODEL_SCOPE_KEYS}
    saved=deepcopy(accepted_floor_functions(previous_model,scope))
    for obj in model['objects']:
        uid=obj['instance_id'];function=obj.get('floor_function');prior=saved.get(uid)
        if function is None:
            need(prior is None, 'MODEL_FLOOR_FUNCTION_PREVIOUS_CHOICE_REQUIRED')
        elif function['binding'] is not None:
            saved[uid]=deepcopy(function['binding'])
        else:
            need(prior is not None and (prior['native_type']!=function['native_type']
                 or prior['instance']['version_guid']!=obj['identity_binding']['version_id']),
                 'MODEL_FLOOR_FUNCTION_STALE_PREDECESSOR_REQUIRED')
    if saved:model['floor_function_bindings']=saved
