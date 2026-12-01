"""Read explicit native scope, geometry, material facts and facades; never write BIM or run science."""
import hashlib
import json
import math
from copy import deepcopy

from .contracts import FACADE_METHOD_STATEMENTS, LEVEL_FACADE_METHOD, facade_level_span, facade_spans_overlap, facade_work_envelope

SCHEMA = 'mas-canonical-building-facade-native-capture/1.0'


class UnsupportedFacade(ValueError):
    pass


def require(ok, reason):
    if not ok:
        raise UnsupportedFacade(reason)


def _xyz(point):
    return (float(point.X), float(point.Y), float(point.Z))


def _straight_sides(loop, noise):
    edges = [(_xyz(curve.GetEndPoint(0)), _xyz(curve.GetEndPoint(1)), float(curve.Length)) for curve in loop]
    if len(edges) == 4:
        return [(start, end, length, 1) for start, end, length in edges]
    if any(length <= noise or math.dist(end, edges[(index + 1) % len(edges)][0]) > noise
           for index, (_, end, length) in enumerate(edges)):
        return []

    def follows(side, edge):
        start, _, _, direction, _ = side
        first, last, _ = edge
        advance = tuple(b - a for a, b in zip(first, last))
        if math.fsum(a * b for a, b in zip(direction, advance)) <= noise:
            return False
        for point in (first, last):
            offset = tuple(a - b for a, b in zip(point, start))
            along = math.fsum(a * b for a, b in zip(direction, offset))
            if math.hypot(*(a - along * b for a, b in zip(offset, direction))) > noise:
                return False
        return True

    sides = []
    for edge in edges:
        start, end, length = edge
        if sides and follows(sides[-1], edge):
            origin, _, _, direction, count = sides[-1]
            sides[-1] = origin, end, math.dist(origin, end), direction, count + 1
        else:
            distance = math.dist(start, end)
            if distance <= noise:
                return []
            direction = tuple((b - a) / distance for a, b in zip(start, end))
            sides.append((start, end, length, direction, 1))
    if len(sides) == 5:
        # Revit can start the loop partway through a side.
        start, _, _, direction, count = sides[-1]
        first, end, length, _, first_count = sides[0]
        if follows(sides[-1], (first, end, length)):
            sides[0] = start, end, math.dist(start, end), direction, count + first_count
            sides.pop()
    return [(start, end, length, count) for start, end, length, _, count in sides]


def _rectangle(face, api):
    loops = [list(loop) for loop in face.GetEdgesAsCurveLoops()]
    require(loops, 'EXTERIOR_NATIVE_FACE_BOUNDARY_NOT_AVAILABLE')
    points = [_xyz(curve.GetEndPoint(0)) for loop in loops for curve in loop]
    noise = 8 * max(math.ulp(abs(value)) for point in points for value in point)
    require(abs(float(face.FaceNormal.Z)) <= 8 * math.ulp(1.0), 'SLANTED_EXTERIOR_FACE_UNSUPPORTED')
    candidates = []
    for loop in loops:
        if len(loop) < 4 or not all(isinstance(curve, api.Line) for curve in loop):
            continue
        sides = _straight_sides(loop, noise)
        if len(sides) != 4:
            continue
        horizontal, vertical = [], []
        for side in sides:
            a, b = side[:2]
            if abs(a[2] - b[2]) <= noise:
                horizontal.append(side)
            elif abs(a[0] - b[0]) <= noise and abs(a[1] - b[1]) <= noise:
                vertical.append(side)
        if len(horizontal) != 2 or len(vertical) != 2:
            continue
        length, height = horizontal[0][2], vertical[0][2]
        if length <= 0 or height <= 0 or abs(length - horizontal[1][2]) > noise or abs(height - vertical[1][2]) > noise:
            continue
        origin, end = horizontal[0][:2]
        basis = ((end[0] - origin[0]) / length, (end[1] - origin[1]) / length)
        projected = [((p[0] - origin[0]) * basis[0] + (p[1] - origin[1]) * basis[1], p[2]) for p in points]
        own = [side[0] for side in sides]
        lower, upper = min(p[2] for p in own), max(p[2] for p in own)
        if all(-noise <= u <= length + noise and lower - noise <= z <= upper + noise for u, z in projected):
            candidates.append((length, height, origin, basis, lower, upper, noise,
                tuple(side[3] for side in horizontal), tuple(side[3] for side in vertical)))
    require(len(candidates) == 1, 'EXTERIOR_FACE_NOT_ONE_UNAMBIGUOUS_RECTANGULAR_OUTER_LOOP')
    return candidates[0]


def _wall_level_constraints(doc, wall, api):
    def parameter(name, storage):
        identifier = getattr(api.BuiltInParameter, name, None)
        item = wall.get_Parameter(identifier) if identifier is not None else None
        require(item is not None and item.HasValue and item.StorageType == storage,
                'FACADE_LEVEL_NATIVE_PARAMETER_UNAVAILABLE:' + name)
        return item

    def read_double(name):
        return float(parameter(name, api.StorageType.Double).AsDouble())

    def level(constraint, offset):
        identifier = parameter(constraint, api.StorageType.ElementId).AsElementId()
        element = doc.GetElement(identifier)
        require(isinstance(element, api.Level) and element.Document.Equals(doc) and element.Id.Equals(identifier),
                'FACADE_LEVEL_SAME_DOCUMENT_LEVEL_REQUIRED:' + constraint)
        return {'element_id': int(identifier.Value), 'unique_id': str(element.UniqueId),
            'version_guid': str(element.VersionGuid).lower(),
            'project_elevation_internal_ft': float(element.ProjectElevation), 'offset_internal_ft': read_double(offset)}

    return {'base': level('WALL_BASE_CONSTRAINT', 'WALL_BASE_OFFSET'),
        'top': level('WALL_HEIGHT_TYPE', 'WALL_TOP_OFFSET'),
        'location_z_internal_ft': [float(wall.Location.Curve.GetEndPoint(i).Z) for i in (0, 1)],
        'attached_at_base': parameter('WALL_BOTTOM_IS_ATTACHED', api.StorageType.Integer).AsInteger() != 0,
        'attached_at_top': parameter('WALL_TOP_IS_ATTACHED', api.StorageType.Integer).AsInteger() != 0,
        'base_extension_internal_ft': read_double('WALL_BOTTOM_EXTENSION_DIST_PARAM'),
        'top_extension_internal_ft': read_double('WALL_TOP_EXTENSION_DIST_PARAM'),
        'profile_sketch_id': int(wall.SketchId.Value)}


def _wall(doc, wall, api, document_id, method=None):
    require(isinstance(wall, api.Wall) and wall.Document.Equals(doc), 'SELECTED_FACADE_MUST_BE_WALL_IN_EXACT_DOCUMENT')
    require(wall.Location is not None and hasattr(wall.Location, 'Curve'), 'NATIVE_FACADE_LOCATION_CURVE_UNAVAILABLE')
    require(isinstance(wall.Location.Curve, api.Line), 'CURVED_FACADE_WALL_UNSUPPORTED')
    for name in ('WALL_TOP_IS_ATTACHED', 'WALL_BOTTOM_IS_ATTACHED'):
        parameter_id = getattr(api.BuiltInParameter, name, None)
        require(parameter_id is not None, 'SDK_ATTACHED_WALL_CHECK_API_UNAVAILABLE:' + name)
        parameter = wall.get_Parameter(parameter_id)
        require(parameter is not None, 'NATIVE_ATTACHED_WALL_STATE_UNAVAILABLE:' + name)
        require(parameter.AsInteger() == 0, 'ATTACHED_FACADE_WALL_UNSUPPORTED:' + name)
    refs = list(api.HostObjectUtils.GetSideFaces(wall, api.ShellLayerType.Exterior))
    require(len(refs) == 1, 'EXTERIOR_SIDE_FACE_REFERENCE_NOT_UNIQUE')
    face = wall.GetGeometryObjectFromReference(refs[0])
    require(isinstance(face, api.PlanarFace), 'NONPLANAR_EXTERIOR_FACADE_UNSUPPORTED')
    stable = refs[0].ConvertToStableRepresentation(doc)
    if method in FACADE_METHOD_STATEMENTS:
        loops = [list(loop) for loop in face.GetEdgesAsCurveLoops()]
        require(all(isinstance(curve, api.Line) for loop in loops for curve in loop),
                'FACADE_ENVELOPE_LINEAR_NATIVE_BOUNDARIES_REQUIRED')
        normal = list(_xyz(face.FaceNormal))
        endpoints = [[[list(_xyz(curve.GetEndPoint(i))) for i in (0, 1)] for curve in loop] for loop in loops]
        try:
            geometry, outer = facade_work_envelope(normal, endpoints)
        except ValueError as error:
            raise UnsupportedFacade(str(error)) from error
        measurement = {'facade_measurement_method': method,
            'api': 'HostObjectUtils.GetSideFaces/PlanarFace.GetEdgesAsCurveLoops/Curve.GetEndPoint',
            'geometry_reference': stable, 'native_face_normal': normal, 'native_line_loops_internal_ft': endpoints,
            'outer_loop_index': outer, 'opening_treatment': 'gross_work_envelope_including_openings_and_edge_recesses',
            'unit_conversion': 'UnitUtils.ConvertFromInternalUnits(UnitTypeId.Meters)',
            'numeric_noise_internal_ft_lexeme': repr(geometry[6]), 'nominal_design_tolerance_added': False}
    else:
        rectangle = _rectangle(face, api)
        geometry = rectangle[:7]
        horizontal_counts, vertical_counts = rectangle[7:]
        measurement = {'api': 'HostObjectUtils.GetSideFaces/PlanarFace.GetEdgesAsCurveLoops/Line.Length',
            'geometry_reference': stable, 'length_basis': 'native_exterior_rectangular_face_horizontal_edge',
            'height_basis': 'native_exterior_rectangular_face_vertical_edge',
            'unit_conversion': 'UnitUtils.ConvertFromInternalUnits(UnitTypeId.Meters)',
            'opening_treatment': 'gross_outer_rectangle_openings_not_deducted',
            'numeric_noise_internal_ft_lexeme': repr(geometry[6]), 'nominal_design_tolerance_added': False}
        if max(*horizontal_counts, *vertical_counts) > 1:
            measurement.update(api='HostObjectUtils.GetSideFaces/PlanarFace.GetEdgesAsCurveLoops/Curve.GetEndPoint/Line.Length',
                horizontal_side_line_counts=list(horizontal_counts), vertical_side_line_counts=list(vertical_counts))
            if max(horizontal_counts) > 1:
                measurement['length_basis'] = 'native_exterior_rectangular_face_horizontal_side_from_collinear_lines'
            if max(vertical_counts) > 1:
                measurement['height_basis'] = 'native_exterior_rectangular_face_vertical_side_from_collinear_lines'
    length, height = geometry[:2]
    if method == LEVEL_FACADE_METHOD:
        constraints = _wall_level_constraints(doc, wall, api)
        try:
            height, base, top = facade_level_span(constraints, geometry)
        except ValueError as error:
            raise UnsupportedFacade(str(error)) from error
        measurement.update(native_wall_level_constraints=constraints,
                           visible_z_internal_ft=list(geometry[4:6]), nominal_z_internal_ft=[base, top])
        geometry = (length, height, geometry[2], geometry[3], base, top, geometry[6])
    identity = {'document_unique_id': document_id, 'element_unique_id': str(wall.UniqueId),
        'element_id': int(wall.Id.Value), 'version_guid': str(wall.VersionGuid), 'exterior_face_reference': stable}
    def scalar(value):
        converted = float(api.UnitUtils.ConvertFromInternalUnits(value, api.UnitTypeId.Meters))
        require(math.isfinite(converted) and converted > 0, 'FINITE_POSITIVE_NATIVE_FACADE_LENGTH_REQUIRED')
        return {'value_lexeme': repr(converted), 'unit': 'm', 'native_value_lexeme': repr(value), 'native_unit': 'ft'}
    return {'facade_id': 'native-exterior-face:' + str(wall.UniqueId) + ':' + stable, 'status': 'available',
        'native_identity_refs': [identity], 'length': scalar(length), 'height': scalar(height),
        'native_measurement_refs': [measurement],
        'reason_codes': []}, geometry


def collect_building_facades(doc, walls, api, scope, identity_reader, scope_confirmation, *, display_objects=None):
    """Called once from explicit native capture after English scope confirmation."""
    require(scope_confirmation.get('confirmed_complete_facade_wall_selection') is True,
        'EXPLICIT_COMPLETE_FACADE_WALL_SELECTION_CONFIRMATION_REQUIRED')
    method = scope_confirmation.get('facade_measurement_method')
    if 'facade_measurement_method' in scope_confirmation:
        require(type(method) is str and method in FACADE_METHOD_STATEMENTS
                and scope_confirmation.get('method_basis') == FACADE_METHOD_STATEMENTS[method]
                and 'assessment_scope_adoption' not in scope_confirmation, 'FACADE_EXPLICIT_MEASUREMENT_METHOD_REQUIRED')
    before = identity_reader(doc);selected = list(walls)
    require(len(selected) <= 64, 'ORIGINAL_HOST_EXPECTATION_OBJECT_BUDGET_EXCEEDED')
    ids = [str(wall.UniqueId) for wall in selected]
    require(selected and len(ids) == len(set(ids)) and sorted(ids) == sorted(scope_confirmation['selected_wall_unique_ids']),
        'EXACT_CONFIRMED_SELECTED_FACADE_WALL_INVENTORY_REQUIRED')
    require(before['unique_id'] == scope['native_document_unique_id'], 'BUILDING_FACADE_DOCUMENT_SCOPE_MISMATCH')
    rows, rectangles = [], []
    for wall in selected:
        try:
            row, rectangle = _wall(doc, wall, api, before['unique_id'], method)
            rectangles.append((len(rows), rectangle))
        except UnsupportedFacade as error:
            row = {'facade_id': 'native-wall:' + str(wall.UniqueId), 'status': 'unknown',
                'native_identity_refs': [{'document_unique_id': before['unique_id'], 'element_unique_id': str(wall.UniqueId),
                    'version_guid': str(wall.VersionGuid)}],
                'length': None, 'height': None, 'native_measurement_refs': [], 'reason_codes': [str(error)]}
        rows.append(row)
    # Distinct coplanar face patches may partition a facade; overlapping patches
    # cannot establish a nonduplicated building quantity.
    for i, (index, one) in enumerate(rectangles):
        for other_index, two in rectangles[i + 1:]:
            if facade_spans_overlap(one, two):
                for target in (index, other_index):
                    rows[target].update(status='unknown', length=None, height=None,
                        reason_codes=['OVERLAPPING_SELECTED_EXTERIOR_FACE_PATCHES_UNSUPPORTED'])
                    if method in FACADE_METHOD_STATEMENTS:
                        rows[target]['native_measurement_refs'] = []
    after = identity_reader(doc)
    require(before == after, 'DOCUMENT_CHANGED_DURING_BUILDING_FACADE_READ')
    observation = {'document_before': before, 'document_after': after, 'facades': rows,
        'scope_completeness': 'complete_declared_building_facades' if all(row['status']=='available' for row in rows)
            else 'incomplete_native_facade_measurement', 'declared_facade_inventory': [row['facade_id'] for row in rows]}
    if display_objects is not None:
        observation['display_objects']=deepcopy(display_objects)
    raw = json.dumps(observation, ensure_ascii=False, sort_keys=True, separators=(',', ':'), allow_nan=False).encode('utf-8')
    sha = hashlib.sha256(raw).hexdigest()
    intent = json.dumps({'assessment_scope': scope, 'observation': observation, 'scope_confirmation': scope_confirmation},
        ensure_ascii=False, sort_keys=True, separators=(',', ':'), allow_nan=False).encode('utf-8')
    request_sha = hashlib.sha256(intent).hexdigest()
    return {'schema_version': SCHEMA, 'request_id': 'canonical-building-facade-capture-' + request_sha,
        'assessment_scope': deepcopy(scope), 'observation': observation, 'scope_confirmation': deepcopy(scope_confirmation),
        'snapshot_identity': {'semantic_observation_sha256': sha}}


def collect_display_geometry(doc, selected, api, backend):
    """Reuse the original native solid reader; context carries no quantities/results."""
    rows=[]
    for selection in selected:
        element=doc.GetElement(selection['unique_id'])
        require(element is not None and element.Document.Equals(doc), 'NATIVE_DISPLAY_CONTEXT_DOCUMENT_REQUIRED')
        identity=backend.identity(element)
        options=api.Options();geometry=None;triangles=[]
        try:
            options.ComputeReferences=True;options.IncludeNonVisibleObjects=False;options.DetailLevel=api.ViewDetailLevel.Fine
            geometry=element.get_Geometry(options)
            require(geometry is not None, 'NATIVE_DISPLAY_SOLID_UNAVAILABLE')
            backend._mesh(geometry,api.Transform.Identity,triangles)
        finally:
            if geometry is not None:geometry.Dispose()
            options.Dispose()
        require(identity==backend.identity(element), 'NATIVE_DISPLAY_CONTEXT_CHANGED_DURING_READ')
        require(triangles, 'NATIVE_DISPLAY_SOLID_TRIANGLES_UNAVAILABLE')
        rows.append({'instance_id':identity['unique_id'],'component_id':selection['component_id'],
            'display_name':identity['name'],'assessment_scope':'assessed_facade' if selection['assessed'] else 'geometry_only_excluded_from_assessment',
            'identity_binding':{'document_id':str(doc.ProjectInformation.UniqueId),'element_unique_id':identity['unique_id'],
                'element_id':identity['element_id'],'version_id':identity['version_guid']},
            'native_category':{'id':int(element.Category.Id.Value),'name':str(element.Category.Name)},
            'geometry':{'status':'available','unit':'Revit_internal_length',
                'api_origin':'element.get_Geometry(Fine).Solid.Faces.Triangulate',
                'triangles':[{'points_native_lexemes':[[point[axis]['native_lexeme'] for axis in ('x','y','z')] for point in triangle]} for triangle in triangles]}})
    return rows


def model_component(element, api, catalogue):
    """Classify native categories, without inferring material or performance."""
    category = int(element.Category.Id.Value) if element.Category is not None else None
    builtins = api.BuiltInCategory
    pairs = (('OST_StructuralFoundation', 'foundation'), ('OST_Floors', 'floor'),
             ('OST_Roofs', 'roof'), ('OST_Windows', 'window'))
    component = next((name for native, name in pairs
                      if category == int(getattr(builtins, native))), None)
    if isinstance(element, api.Wall):
        # Curtain hosts are assemblies, not uniform four-slot material walls.
        # Their declared glazing panels have a separate native adapter below.
        if element.WallType.Kind != api.WallKind.Basic:
            return None
        function = element.WallType.Function
        if function == api.WallFunction.Exterior:
            component = 'external_wall'
        elif function == api.WallFunction.Interior:
            component = 'internal_wall'
    return component if component in catalogue['main_components'] else None


def model_display_name(element, api, identity):
    """Use the user's native instance Mark for labels only, never identity."""
    parameter = element.get_Parameter(api.BuiltInParameter.ALL_MODEL_MARK)
    if parameter is not None and parameter.HasValue and parameter.StorageType == api.StorageType.String:
        value = parameter.AsString()
        if isinstance(value, str) and value.strip():
            return value.strip()
    return identity['name']


def floor_function_type(element, api):
    if not (isinstance(element, api.Floor) and element.Category is not None
            and int(element.Category.Id.Value) == int(api.BuiltInCategory.OST_Floors)):
        return None
    native_type = element.Document.GetElement(element.GetTypeId())
    if not isinstance(native_type, api.FloorType) or not native_type.Document.Equals(element.Document):
        return None
    return {'unique_id': str(native_type.UniqueId), 'version_guid': str(native_type.VersionGuid)}


def material_slot_function(element, api, backend, catalogue):
    """Suggest from exact layer slot declarations; adoption remains an explicit preview action."""
    native_type=element.Document.GetElement(element.GetTypeId())
    if not isinstance(native_type,api.HostObjAttributes):return None
    structure=native_type.GetCompoundStructure()
    if structure is None:return None
    try:
        slots=[]
        for layer in structure.GetLayers():
            material=element.Document.GetElement(layer.MaterialId)
            payload=backend._get(material) if material is not None else None
            if not isinstance(payload,dict) or payload.get('kind')!='material':return None
            slot=payload.get('canonical_slot_id')
            if not slot:return None
            slots.append(slot)
        matches=[category for category in ('foundation','floor','roof')
            if category in catalogue['main_components'] and slots and set(slots)=={
                row['slot_id'] for row in catalogue['material_slots'] if row['main_component_id']==category}]
        return matches[0] if len(matches)==1 else None
    finally:structure.Dispose()


def native_glazing_groups(document, rows, api, backend):
    """Declared glazing panels group by their native host, never by a name."""
    selected={row['identity']['unique_id'] for row in rows if row['component_id']=='window'}
    if not selected:return []
    hosts={}
    for uid in sorted(selected):
        member=document.GetElement(uid);relation=_declared_panel_host(member,api,backend)
        if relation is not None:hosts[relation['host']['unique_id']]=member.Host
    if not hosts:return []
    by_id={int(host.Id.Value):uid for uid,host in hosts.items()};parents={uid:[] for uid in hosts}
    collector=api.FilteredElementCollector(document).OfClass(api.Wall).WhereElementIsNotElementType()
    try:
        for wall in collector:
            if wall.WallType.Kind!=api.WallKind.Basic:continue
            for identifier in wall.FindInserts(False,False,True,False):
                uid=by_id.get(int(identifier.Value))
                if uid is not None:parents[uid].append(wall)
    finally:collector.Dispose()
    groups=[]
    for uid,host in sorted(hosts.items()):
        # Conflicting embedded parents remain ambiguous; absence does not erase the native host.
        if len(parents[uid])>1:continue
        expected=[]
        for identifier in host.CurtainGrid.GetPanelIds():
            panel=document.GetElement(identifier)
            relation=_declared_panel_host(panel,api,backend) if panel is not None else None
            if relation is not None and relation['host']['unique_id']==uid:expected.append(str(panel.UniqueId))
        expected=sorted(set(expected));members=sorted(selected.intersection(expected))
        if not members:continue
        identity=backend.identity(host);parent=backend.identity(parents[uid][0]) if parents[uid] else None
        groups.append({'group_id':'glazing:'+uid,'component_id':'window',
            'host':{key:identity[key] for key in ('unique_id','version_guid')},
            'opening_host':{key:parent[key] for key in ('unique_id','version_guid')} if parent else None,
            'display_name':model_display_name(host,api,identity),
            'instance_ids':members,'expected_instance_ids':expected,
            'basis':'native_embedded_curtain_opening' if parent else 'native_declared_curtain_assembly','status':'complete' if members==expected else 'partial'})
    return groups


def _model_materials(element, backend):
    rows, reasons = [], []
    for identifier in sorted(list(element.GetMaterialIds(False)), key=lambda value: int(value.Value)):
        material = backend.doc.GetElement(identifier)
        if material is None:
            reasons.append('NATIVE_MATERIAL_ID_UNRESOLVED')
            continue
        identity = backend.identity(material)
        payload = backend._get(material)
        if payload is None:
            reasons.append('NATIVE_MATERIAL_LIBRARY_BINDING_NOT_AVAILABLE')
        rows.append({'material': identity, 'physical_binding': deepcopy(payload),
                     'native_billing_or_scientific_Use_selected': False})
    if not rows:reasons.append('NATIVE_MATERIAL_IDS_NOT_AVAILABLE')
    return rows, sorted(set(reasons))


def _raw_wall_observation(element, backend):
    """Reuse all original native facts without source or Use admission."""
    backend.wall = element
    return backend.capture_raw_observation()


def _native_scalar(value, native_unit, unit, unit_id, api):
    value=float(value);converted=float(api.UnitUtils.ConvertFromInternalUnits(value,unit_id))
    require(math.isfinite(value) and math.isfinite(converted) and value>=0,'FINITE_NONNEGATIVE_NATIVE_QUANTITY_REQUIRED')
    return {'native_value_lexeme':repr(value),'native_unit':native_unit,'value_lexeme':repr(converted),'unit':unit,
            'status':'available' if value>0 else 'observed_zero_not_scientifically_usable'}


GLAZING_DECLARATION = 'mas-native-window-glazing-declaration/1.0'
GLAZING_ASSEMBLY_DECLARATION = 'mas-native-window-glazing-declaration/1.1'
GLAZING_PARAMETERS = {
    'schema': ('281ca7b4-33eb-46f4-a65c-a2f1043fc5f3','MAS_Glazing_Declaration','text'),
    'assembly_kind': ('42df48c1-79b3-4ccc-88ed-37f7fd26b5a9','MAS_Glazing_Assembly','text'),
    'permanent_id': ('8406cd09-1c19-49bf-8f5d-555be2e5cbde','MAS_Glazing_Product_ID','text'),
    'record_version': ('99913fa6-8bf7-415a-a894-b2cb2a280c0e','MAS_Glazing_Record_Version','text'),
    'area': ('449c7fd7-3e7d-40cf-ac44-ff919f8c5101','MAS_Glazing_Plane_Area','area'),
    'pane_thickness': ('5cf17308-cb6a-4849-a4d9-cdb1fedaed6b','MAS_Glazing_Pane_Thickness','length')}
GLAZING_ASSEMBLY_PARAMETERS = {
    'glass_material_thickness': ('e4957d37-3cbe-42ee-8146-7b329cd58a91','MAS_Glazing_Glass_Material_Thickness','length'),
    'assembly_thickness': ('86f5d29e-7f41-4b8f-91ea-7abb381fcb86','MAS_Glazing_Assembly_Thickness','length'),
    'build_up_mm': ('b9600349-5eb9-42a5-9472-a747bf6ae718','MAS_Glazing_Build_Up_mm','text')}


glazing_operation_parameter = ('d3ff6d97-30d0-4e4b-a681-8411b62bcc7e','MAS_Glazing_Operation')


def _glazing_operation(element, api, backend):
    """Optional pane operation (fixed / operable) as written in Revit: on the panel, else on its type."""
    try:
        guid=backend.Guid(glazing_operation_parameter[0]);origin='native_instance_parameter'
        parameter=element.get_Parameter(guid)
        if (parameter is None or not parameter.HasValue) and getattr(element,'Symbol',None) is not None:
            parameter=element.Symbol.get_Parameter(guid);origin='native_type_parameter'
        if (parameter is not None and parameter.HasValue and parameter.IsShared
                and str(parameter.GUID).lower()==glazing_operation_parameter[0] and parameter.StorageType==api.StorageType.String
                and parameter.AsString() in ('fixed','operable')):
            return {'value':parameter.AsString(),'shared_parameter_guid':glazing_operation_parameter[0],'display_name':glazing_operation_parameter[1],
                'native_parameter_id':int(parameter.Id.Value),'value_origin':origin}
        return _glazing_operation_default(element,api,backend)
    except Exception:
        return None


def _glazing_operation_default(element, api, backend):
    """Early default (owner 2026-11-24): the single largest declared pane of its window is fixed, others operable."""
    host=getattr(element,'Host',None);grid=getattr(host,'CurtainGrid',None)
    if grid is None:
        return None
    area_guid=backend.Guid(GLAZING_PARAMETERS['area'][0]);areas={}
    for identifier in grid.GetPanelIds():
        panel=element.Document.GetElement(identifier);parameter=None if panel is None else panel.get_Parameter(area_guid)
        if parameter is not None and parameter.HasValue and parameter.StorageType==api.StorageType.Double and parameter.AsDouble()>0:
            areas[str(panel.UniqueId)]=parameter.AsDouble()
    own=areas.get(str(element.UniqueId))
    if own is None:
        return None
    largest=max(areas.values());count=sum(1 for value in areas.values() if abs(value-largest)<=1e-9*max(1.0,largest))
    value='fixed' if count==1 and abs(own-largest)<=1e-9*max(1.0,largest) else 'operable'
    return {'value':value,'value_origin':'early_default_largest_pane_of_window','display_name':glazing_operation_parameter[1],
        'panes_in_window':len(areas)}


# Project facts written in Revit as MAS shared parameters (rules/revit_type_facts.json 1.1):
# instance value first, else the type value; same names and values in Revit, Dynamo and MAS.
mas_type_fact_parameters = (
    ('tile_bedding_system', 'MAS_TileBedding', 'text', ('external_wall', 'internal_wall', 'floor', 'foundation'), {'thin_bed': 'thin_bed', 'thick_bed': 'thick_bed'}),
    ('heated_screed', 'MAS_HeatedScreed', 'yes_no', ('floor', 'foundation'), {1: True, 0: False}))


def _mas_type_facts(element, type_element, component, api):
    facts = {}
    for fact, name, kind, components, values in mas_type_fact_parameters:
        if component not in components:
            continue
        for owner, origin in ((element, 'native_instance_parameter'), (type_element, 'native_type_parameter')):
            if owner is None:
                continue
            try:
                parameter = owner.LookupParameter(name)
            except Exception:
                parameter = None
            if parameter is None or not parameter.HasValue:
                continue
            if kind == 'text' and parameter.StorageType == api.StorageType.String:
                raw = parameter.AsString()
            elif kind == 'yes_no' and parameter.StorageType == api.StorageType.Integer:
                raw = parameter.AsInteger()
            else:
                raw = None
            if raw in values:
                facts[fact] = {'value': values[raw], 'parameter': name, 'value_origin': origin}
            break
    return facts


def _declared_panel_host(element, api, backend):
    """A door-category curtain panel is glazing only by explicit instance declaration."""
    categories=[int(getattr(api.BuiltInCategory,name)) for name in ('OST_Doors','OST_CurtainWallPanels')
        if hasattr(api.BuiltInCategory,name)]
    if (element.Category is None or int(element.Category.Id.Value) not in categories
            or not isinstance(element,getattr(api,'FamilyInstance',type(None)))):
        return None
    host=element.Host
    if not isinstance(host,api.Wall) or host.WallType.Kind!=api.WallKind.Curtain or not host.Document.Equals(element.Document):
        return None
    grid=host.CurtainGrid
    if grid is None or int(element.Id.Value) not in {int(value.Value) for value in grid.GetPanelIds()}:
        return None
    guid=GLAZING_PARAMETERS['schema'][0];parameter=element.get_Parameter(backend.Guid(guid))
    if (parameter is None or not parameter.HasValue or not parameter.IsShared
            or str(parameter.GUID).lower()!=guid or parameter.StorageType!=api.StorageType.String
            or parameter.Definition.GetDataType().TypeId!=api.SpecTypeId.String.Text.TypeId
            or str(parameter.Element.UniqueId)!=str(element.UniqueId)
            or parameter.AsString() not in (GLAZING_DECLARATION,GLAZING_ASSEMBLY_DECLARATION)):
        return None
    return {'scope':'declared_glazing_in_native_curtain_panel','host':backend.identity(host),
        'panel':backend.identity(element),'membership_source':'CurtainGrid.GetPanelIds',
        'original_native_category_id':int(element.Category.Id.Value)}


def _declared_window_glazing(element, api, backend, materials, quantities, catalogue, *, panel_host=None):
    """Read explicit glazing quantities; pane material and cavity thickness stay separate.

    These are user-declared, typed native parameters, not an independent geometry
    verification. Unsupported/missing declarations leave the ordinary window visible.
    """
    result={'schema_version':GLAZING_DECLARATION,'status':'pending_evidence',
        'scope':'window_glazing_only','evidence_maturity':'user_declared_native_parameters_not_independently_verified',
        'whole_window_thickness':'not_inferred','whole_window_performance':'not_inferred',
        'diagnostics':['GLAZING_ONLY_SCOPE_WHOLE_WINDOW_PERFORMANCE_NOT_INFERRED'],
        'parameters':{},'reason_codes':[]}
    def missing(code):result['reason_codes'].append(code)
    if [r['slot_id'] for r in catalogue['material_slots'] if r['main_component_id']=='window']!=['window_glazing']:
        missing('DECLARED_GLAZING_SELECTED_CATALOGUE_SCOPE_UNSUPPORTED');return result,{},quantities
    if not isinstance(element,getattr(api,'FamilyInstance',type(None))):
        missing('DECLARED_GLAZING_STANDALONE_WINDOW_INSTANCE_REQUIRED');return result,{},quantities
    if list(element.GetSubComponentIds()):
        missing('DECLARED_GLAZING_NESTED_OR_MULTIPLE_ASSEMBLY_UNSUPPORTED');return result,{},quantities
    values={}
    for key,(guid,name,kind) in {**GLAZING_PARAMETERS,**GLAZING_ASSEMBLY_PARAMETERS}.items():
        if key=='pane_thickness' and values.get('schema')==GLAZING_ASSEMBLY_DECLARATION:
            continue
        if key in GLAZING_ASSEMBLY_PARAMETERS and values.get('schema')!=GLAZING_ASSEMBLY_DECLARATION:
            continue
        try:
            parameter=element.get_Parameter(backend.Guid(guid))
            if parameter is None or not parameter.HasValue:
                missing('GLAZING_DECLARATION_PARAMETER_MISSING:'+key);continue
            expected=(api.SpecTypeId.String.Text if kind=='text' else api.SpecTypeId.Area if kind=='area' else api.SpecTypeId.Length)
            if not parameter.IsShared or str(parameter.GUID).lower()!=guid or parameter.Definition.GetDataType().TypeId!=expected.TypeId:
                missing('GLAZING_DECLARATION_PARAMETER_IDENTITY_OR_SPEC_MISMATCH:'+key);continue
            if str(parameter.Element.UniqueId)!=str(element.UniqueId):
                missing('GLAZING_DECLARATION_INSTANCE_PARAMETER_OWNER_REQUIRED:'+key);continue
            source={'shared_parameter_guid':guid,'display_name':name,
                'actual_spec_type_id':str(parameter.Definition.GetDataType().TypeId),
                'native_parameter_id':int(parameter.Id.Value),'native_owner':backend.identity(element),
                'value_origin':'explicit_user_declared_instance_parameter'}
            if kind=='text':
                if parameter.StorageType!=api.StorageType.String:
                    missing('GLAZING_DECLARATION_PARAMETER_STORAGE_MISMATCH:'+key);continue
                value=parameter.AsString()
                if type(value) is not str or not value or value!=value.strip() or len(value)>256:
                    missing('GLAZING_DECLARATION_TEXT_VALUE_REQUIRED:'+key);continue
                values[key]=value;source['value']=value
            else:
                if parameter.StorageType!=api.StorageType.Double:
                    missing('GLAZING_DECLARATION_PARAMETER_STORAGE_MISMATCH:'+key);continue
                area=kind=='area'
                source.update(_native_scalar(parameter.AsDouble(),'ft2' if area else 'ft','m2' if area else 'm',
                    api.UnitTypeId.SquareMeters if area else api.UnitTypeId.Meters,api))
                if source['status']!='available':
                    missing('GLAZING_DECLARATION_POSITIVE_QUANTITY_REQUIRED:'+key);continue
                values[key]=deepcopy(source)
            result['parameters'][key]=source
        except Exception as error:
            missing('GLAZING_DECLARATION_PARAMETER_UNAVAILABLE:'+key+':'+type(error).__name__)
    if result['reason_codes']:return result,{},quantities
    assembly=values['schema']==GLAZING_ASSEMBLY_DECLARATION
    if values['schema'] not in (GLAZING_DECLARATION,GLAZING_ASSEMBLY_DECLARATION):
        missing('GLAZING_DECLARATION_VERSION_UNSUPPORTED')
    if values['assembly_kind']!=('insulating_glass_unit' if assembly else 'single_material_single_pane'):
        missing('GLAZING_MULTIPANE_OR_MIXED_SYSTEM_NOT_SUPPORTED')
    if assembly and float(values['assembly_thickness']['value_lexeme'])<=float(values['glass_material_thickness']['value_lexeme']):
        missing('GLAZING_IGU_TOTAL_MUST_EXCEED_GLASS_MATERIAL_THICKNESS')
    if assembly:
        try:
            build_up=json.loads(values['build_up_mm'])
        except ValueError:
            build_up=None
        if (type(build_up) is not list or len(build_up) not in (3,5)
                or any(type(v) not in (int,float) or not math.isfinite(v) or v<=0 for v in build_up)):
            missing('GLAZING_IGU_EXPLICIT_PANE_CAVITY_ARRAY_MM_REQUIRED')
        else:
            for key,parts in (('assembly_thickness',build_up),('glass_material_thickness',build_up[::2])):
                actual=float(values[key]['value_lexeme']);expected=math.fsum(parts)/1000
                if abs(actual-expected)>max(0.001*max(abs(actual),abs(expected)),
                        8*max(math.ulp(actual),math.ulp(expected))):
                    missing('GLAZING_IGU_BUILD_UP_AND_THICKNESS_CONFLICT:'+key)
    matches=[];glazing_inventory=[]
    for row in materials:
        carrier=row.get('physical_binding') or {}
        exact=carrier.get('material_record_ref') or {}
        if carrier.get('canonical_slot_id')=='window_glazing':glazing_inventory.append(row)
        if (set(exact)=={'permanent_id','record_version'}
                and exact.get('permanent_id')==values['permanent_id']
                and type(exact.get('record_version')) is str and exact['record_version']
                and exact['record_version']==exact['record_version'].strip()):
            if (set(carrier)!={'schema_version','schema_guid','kind','material_record_ref','canonical_slot_id'}
                    or carrier.get('schema_version')!='mas-revit-library-binding/1.0'
                    or carrier.get('schema_guid')!='0ce0724a-f9c0-49c8-9593-349948735362'
                    or carrier.get('kind')!='material' or carrier.get('canonical_slot_id')!='window_glazing'):
                missing('GLAZING_EXACT_SELECTED_SLOT_CARRIER_REQUIRED')
            else:matches.append(row)
    if len(matches)!=1:missing('GLAZING_EXACT_NATIVE_PRODUCT_ID_VERSION_AMBIGUOUS_OR_MISSING')
    if len(glazing_inventory)!=1:missing('GLAZING_MULTIPLE_OR_MISSING_NATIVE_GLAZING_IDENTITIES')
    if result['reason_codes']:return result,{},quantities
    selected=matches[0];identity=selected['material']
    declaration={'schema_version':values['schema'],'assembly_kind':values['assembly_kind'],
        'material_record_ref':{'permanent_id':values['permanent_id'],'record_version':values['record_version']},
        'material':deepcopy(identity),'native_owner':backend.identity(element),
        'parameters':deepcopy(result['parameters']),'evidence_maturity':result['evidence_maturity']}
    current_ref=selected['physical_binding']['material_record_ref']
    if current_ref!=declaration['material_record_ref']:
        # Quantity parameters stay verbatim. The assigned material owns its current
        # version; downstream preparation still verifies this product's construction.
        declaration.update(schema_version='mas-native-window-glazing-declaration/1.2',
            input_declaration_schema=values['schema'],
            material_binding_basis='current_native_material_assignment',
            declared_material_record_ref=deepcopy(declaration['material_record_ref']),
            material_record_ref=deepcopy(current_ref))
    if assembly:declaration['build_up_mm']=build_up
    if panel_host is not None:declaration['native_curtain_panel_scope']=deepcopy(panel_host)
    operation=_glazing_operation(element,api,backend)
    if operation is not None:declaration['operation']=operation
    declaration['sha256']=hashlib.sha256(json.dumps(declaration,sort_keys=True,ensure_ascii=False,
        separators=(',',':'),allow_nan=False).encode('utf8')).hexdigest()
    area={**deepcopy(values['area']),'scope':'window_glazing','material':deepcopy(identity),
        'basis':'declared_single_pane_native_glazing_plane_area','declaration_ref':deepcopy(declaration)}
    thickness={**deepcopy(values['glass_material_thickness' if assembly else 'pane_thickness']),
        'scope':'window_glazing','material':deepcopy(identity),
        'basis':'declared_igu_sum_of_glass_material_thicknesses' if assembly else 'declared_single_pane_native_glazing_thickness',
        'declaration_ref':deepcopy(declaration)}
    formal={'glazing_reference_area':area,'glazing_glass_material_thickness' if assembly else 'glazing_pane_thickness':thickness}
    if assembly:
        area['basis']='declared_igu_net_finished_glazing_plane_area'
        formal['glazing_assembly_thickness']={**deepcopy(values['assembly_thickness']),
            'scope':'window_glazing','material':deepcopy(identity),'basis':'declared_igu_total_including_cavities',
            'declaration_ref':deepcopy(declaration)}
    scope_basis='explicit_insulating_glass_unit_declaration' if assembly else 'explicit_single_material_single_pane_declaration'
    native_quantities=[]
    for row in quantities:
        if row.get('material')==identity:continue
        native_quantities.append({**deepcopy(row),'quantity_scope':'outside_declared_glazing_scope',
            'scope_basis':scope_basis,'declaration_ref':deepcopy(declaration)})
    for row in materials:
        if row['material']!=identity and not any(q['material']==row['material'] for q in native_quantities):
            native_quantities.append({'material':deepcopy(row['material']),
                'grain':'native_material_inventory_without_takeoff','quantity_scope':'outside_declared_glazing_scope',
                'area':{'status':'not_declared'},'volume':{'status':'not_declared'},
                'scope_basis':scope_basis,'declaration_ref':deepcopy(declaration)})
    native_quantities.append({'material':deepcopy(identity),
        'grain':'window_glazing_assembly_declared_native_parameter' if assembly else 'window_glazing_single_pane_declared_native_parameter',
        'quantity_scope':'window_glazing','paint':False,
        'area':deepcopy(area),'volume':{'status':'not_declared','unit':'m3',
            'reason':'GLAZING_VOLUME_NOT_INFERRED_FROM_AREA_OR_THICKNESS'},
        'declaration_ref':deepcopy(declaration),
        'original_material_takeoff':[deepcopy(row) for row in quantities if row.get('material')==identity],
        'reason_codes':[]})
    result.update(schema_version=declaration['schema_version'],status='available',declaration_ref=declaration,material=deepcopy(identity),
        native_material_exclusions=[deepcopy(row['material']) for row in materials if row['material']!=identity])
    return result,formal,native_quantities


def _product_mass_inputs(element, api, backend):
    """Read an optional project quantity declaration; never create a parameter or estimate mass."""
    guid='2d40517f-c13a-49b3-9226-5e22aed81f40'
    parameter=element.get_Parameter(backend.Guid(guid))
    if parameter is None or not parameter.HasValue:
        return None
    require(parameter.IsShared and str(parameter.GUID).lower()==guid
        and parameter.StorageType==api.StorageType.String
        and parameter.Definition.GetDataType().TypeId==api.SpecTypeId.String.Text.TypeId
        and str(parameter.Element.UniqueId)==str(element.UniqueId),
        'PRODUCT_MASS_EXACT_INSTANCE_TEXT_PARAMETER_REQUIRED')
    text=parameter.AsString()
    require(isinstance(text,str) and len(text.encode('utf8'))<=65536,'PRODUCT_MASS_DECLARATION_RESOURCE_LIMIT')
    def unique(pairs):
        result={}
        for key,value in pairs:
            require(key not in result,'PRODUCT_MASS_DUPLICATE_JSON_FIELD')
            result[key]=value
        return result
    value=json.loads(text,object_pairs_hook=unique,
        parse_constant=lambda _:require(False,'PRODUCT_MASS_NONFINITE_JSON_VALUE'))
    require(type(value) is dict,'PRODUCT_MASS_DECLARATION_OBJECT_REQUIRED')
    return {'value':value,'source_parameter':{'shared_parameter_guid':guid,
        'native_owner':backend.identity(element),'native_parameter_id':int(parameter.Id.Value),
        'actual_spec_type_id':str(parameter.Definition.GetDataType().TypeId),
        'value_origin':'explicit_user_declared_instance_parameter',
        'value_sha256':hashlib.sha256(json.dumps(value,sort_keys=True,ensure_ascii=False,
            separators=(',',':'),allow_nan=False).encode('utf8')).hexdigest()}}


def _wall_structural_usage(element, component, api, backend):
    """Read the API enum, never a localized label or a material/type name."""
    if component not in ('internal_wall', 'external_wall'):
        return None
    fact = {'schema_version': 'mas-native-wall-structural-usage/1.0',
        'status': 'unavailable', 'source_api': 'Autodesk.Revit.DB.Wall.StructuralUsage',
        'native_owner': backend.identity(element)}
    if not isinstance(element, api.Wall):
        return {**fact, 'reason': 'NATIVE_WALL_REQUIRED'}
    try:
        value = int(element.StructuralUsage)
        # Autodesk.Revit.DB.Structure.StructuralWallUsage; no inferred loadbearing Boolean.
        names = {0: 'NonBearing', 1: 'Bearing', 2: 'Shear', 3: 'Combined'}
        if value not in names:
            return {**fact, 'reason': 'NATIVE_STRUCTURAL_USAGE_ENUM_UNSUPPORTED', 'native_value': value}
        return {**fact, 'status': 'available', 'native_value': value, 'value': names[value]}
    except Exception as error:
        return {**fact, 'reason': 'NATIVE_STRUCTURAL_USAGE_UNAVAILABLE', 'error_type': type(error).__name__}


def _native_component_observation(element, component, api, backend, materials, catalogue, *, panel_host=None):
    """Read API facts; material aggregates never become invented layer quantities."""
    reasons=[];type_element=backend.doc.GetElement(element.GetTypeId())
    compound={'status':'not_available','layers':[]};total_thickness=None
    allowed_slots={row['slot_id'] for row in catalogue['material_slots'] if row['main_component_id']==component}
    material_by_uid={row['material']['unique_id']:row for row in materials}
    if isinstance(type_element,api.HostObjAttributes):
        structure=type_element.GetCompoundStructure()
        if structure is not None:
            try:
                layers=[]
                for index,layer in enumerate(structure.GetLayers()):
                    identifier=layer.MaterialId;material=backend.doc.GetElement(identifier) if int(identifier.Value)>=0 else None
                    identity=None if material is None else backend.identity(material)
                    binding=None if identity is None else material_by_uid.get(identity['unique_id'],{}).get('physical_binding')
                    slot=binding.get('canonical_slot_id') if type(binding) is dict and binding.get('kind')=='material' else None
                    if slot is not None and slot not in allowed_slots:
                        reasons.append('EXPLICIT_LIBRARY_SLOT_OUTSIDE_NATIVE_COMPONENT_CATEGORY');slot=None
                    if slot is None:reasons.append('NATIVE_LAYER_EXPLICIT_LIBRARY_SLOT_UNAVAILABLE')
                    if identity is None:reasons.append('COMPOUND_LAYER_CATEGORY_MATERIAL_UNRESOLVED')
                    layers.append({'native_index':index,'native_layer_id':int(layer.LayerId),
                        'native_function':str(layer.Function),'material_element_id':int(identifier.Value),'material':identity,
                        'width':_native_scalar(layer.Width,'ft','m',api.UnitTypeId.Meters,api),
                        'canonical_slot_id':slot,'slot_binding_basis':'explicit_library_metadata_only',
                        'quantity_attribution':'not_derived_from_layer_width'})
                compound={'status':'available','layer_order':'exterior_to_interior' if isinstance(element,api.Wall) else 'top_to_bottom',
                    'is_vertically_compound':bool(structure.IsVerticallyCompound),
                    'is_vertically_homogeneous':bool(structure.IsVerticallyHomogeneous()),
                    'variable_layer_index':int(structure.VariableLayerIndex),'layers':layers}
                total_thickness={'source_api':'CompoundStructure.GetWidth',
                    **_native_scalar(structure.GetWidth(),'ft','m',api.UnitTypeId.Meters,api)}
                if not structure.IsVerticallyHomogeneous() or structure.VariableLayerIndex>=0:
                    reasons.append('VERTICAL_COMPOUND_SECTION_IS_NOT_UNIFORM_LAYER_QUANTITY')
            finally:structure.Dispose()
    if compound['status']!='available' and component!='window':reasons.append('NATIVE_COMPOUND_STRUCTURE_NOT_AVAILABLE')
    quantities=[]
    if element.Category is not None and element.Category.HasMaterialQuantities:
        for row in materials:
            identifier=backend.doc.GetElement(row['material']['unique_id']).Id
            quantity={'material':deepcopy(row['material']),'grain':'element_material_aggregate','paint':False,
                'native_layer_indices':[layer['native_index'] for layer in compound['layers']
                    if layer.get('material')==row['material']],
                'provenance':'Revit material takeoff; may include native join/sweep approximations; no gross-opening suppression',
                'area':None,'volume':None,'reason_codes':[]}
            for key,native_unit,unit,unit_id,read in (
                ('area','ft2','m2',api.UnitTypeId.SquareMeters,lambda:element.GetMaterialArea(identifier,False)),
                ('volume','ft3','m3',api.UnitTypeId.CubicMeters,lambda:element.GetMaterialVolume(identifier))):
                try:quantity[key]=_native_scalar(read(),native_unit,unit,unit_id,api)
                except Exception as error:quantity['reason_codes'].append('NATIVE_MATERIAL_'+key.upper()+'_UNAVAILABLE:'+type(error).__name__)
            quantities.append(quantity)
    else:reasons.append('NATIVE_CATEGORY_HAS_NO_MATERIAL_TAKEOFF_QUANTITIES')
    formal={} if total_thickness is None else {'actual_total_thickness':total_thickness}
    parameters=[('reference_area','HOST_AREA_COMPUTED','ft2','m2',api.UnitTypeId.SquareMeters)]
    if component=='window':
        parameters.extend([('width','WINDOW_WIDTH','ft','m',api.UnitTypeId.Meters),('height','WINDOW_HEIGHT','ft','m',api.UnitTypeId.Meters)])
        reasons.append('WINDOW_FRAME_GLAZING_COMPOSITION_NOT_BOUND')
    for key,name,native_unit,unit,unit_id in parameters:
        parameter_id=getattr(api.BuiltInParameter,name,None)
        parameter=element.get_Parameter(parameter_id) if parameter_id is not None else None
        if parameter is None and component=='window' and type_element is not None and parameter_id is not None:
            parameter=type_element.get_Parameter(parameter_id)
        if parameter is not None and parameter.HasValue and parameter.StorageType==api.StorageType.Double:
            formal[key]={'source_parameter':name,**_native_scalar(parameter.AsDouble(),native_unit,unit,unit_id,api)}
        else:reasons.append('NATIVE_'+key.upper()+'_PARAMETER_UNAVAILABLE')
    glazing=None
    if component=='window':
        glazing,glazing_formal,quantities=_declared_window_glazing(element,api,backend,materials,quantities,catalogue,panel_host=panel_host)
        formal.update(glazing_formal)
        if glazing['status']=='available':reasons=[r for r in reasons if r!='WINDOW_FRAME_GLAZING_COMPOSITION_NOT_BOUND']
        else:reasons.extend(glazing['reason_codes'])
    result={'schema_version':'mas-native-component-observation/1.0','component_id':component,
        'element':backend.identity(element),'native_type':None if type_element is None else backend.identity(type_element),
        'compound_structure':compound,'material_quantities':quantities,'formal_quantities':formal,
        'native_units_converted_by':'UnitUtils.ConvertFromInternalUnits','scientific_Use_selected':False,
        'reason_codes':sorted(set(reasons))}
    option=element.DesignOption
    result['model_scope']={'design_option':({'status':'main_model'} if option is None else
        {'status':'design_option','identity':backend.identity(option)})}
    if glazing is not None:result['window_glazing_scope']=glazing
    structural_usage = _wall_structural_usage(element, component, api, backend)
    if structural_usage is not None:result['wall_structural_usage'] = structural_usage
    type_facts = _mas_type_facts(element, type_element, component, api)
    if type_facts:result['mas_type_facts'] = type_facts
    try:
        mass_inputs=_product_mass_inputs(element,api,backend)
        if mass_inputs is not None:result['product_mass_inputs']=mass_inputs
    except Exception as error:
        result['product_mass_inputs']={'status':'unavailable','reason':str(error)}
    return result


def collect_model_capture(doc, selected, api, backend, scope, catalogue, identity_reader, acceptance_intent, capabilities, *, selection_scope=None, selection_gaps=None, confirmed_facade_refresh=None, floor_functions=None):
    """Capture actual selected objects; incomplete metadata does not hide geometry."""
    before = identity_reader(doc)
    require(before['unique_id'] == scope['native_document_unique_id'], 'MODEL_CAPTURE_DOCUMENT_SCOPE_MISMATCH')
    elements = list(selected)
    require(0 < len(elements) <= 64, 'ORIGINAL_HOST_EXPECTATION_OBJECT_BUDGET_EXCEEDED')
    require(all(element is not None for element in elements), 'CURRENT_MODEL_OBJECTS_REQUIRED')
    ids = [str(element.UniqueId) for element in elements]
    require(len(ids) == len(set(ids)), 'EXACT_MODEL_OBJECT_INVENTORY_REQUIRED')
    objects = []
    for element in sorted(elements, key=lambda item: str(item.UniqueId)):
        require(element is not None and element.Document.Equals(doc), 'MODEL_OBJECT_CURRENT_DOCUMENT_REQUIRED')
        identity = backend.identity(element)
        panel_host = None
        function = (floor_functions or {}).get(identity['unique_id'])
        if function is not None:
            require(function['native_type'] == floor_function_type(element, api),
                    'MODEL_SELECTION_CHANGED_DURING_CAPTURE')
            binding = function['binding']
            if binding is not None:
                require(binding['scope'] == scope and binding['instance'] == {
                    key: identity[key] for key in ('unique_id', 'version_guid')},
                    'MODEL_SELECTION_CHANGED_DURING_CAPTURE')
            component = binding['component_id'] if binding is not None else None
            reasons = [] if binding is not None else ['FLOOR_FUNCTION_STALE_CONFIRM_AGAIN']
        else:
            component = model_component(element, api, catalogue)
            panel_host=_declared_panel_host(element,api,backend) if component is None else None
            if panel_host is not None:component='window'
            reasons = [] if component is not None else ['NATIVE_CATEGORY_NOT_MAPPED_TO_SELECTED_CATALOGUE']
        capability=next((row for row in capabilities['categories'] if row['component_id']==component),None)
        if capability is None or capability['scientific_assessment']['status']!='implemented':
            reasons.append('NATIVE_COMPONENT_SCIENTIFIC_ADAPTER_NOT_AVAILABLE')
        geometry, native_observation = None, None
        if (function is None or component is not None) and isinstance(element, api.Wall) and element.WallType.Kind == api.WallKind.Basic:
            try:
                native_observation = _raw_wall_observation(element, backend)
                geometry = deepcopy(native_observation['whole_wall_geometry'])
            except Exception as error:
                reasons.append('NATIVE_COMPONENT_OBSERVATION_UNAVAILABLE:' + type(error).__name__ + ':' + str(error))
        if geometry is None:
            try:
                geometry = collect_display_geometry(doc, [{'unique_id': identity['unique_id'],
                    'component_id': component, 'assessed': False}], api, backend)[0]['geometry']
            except Exception as error:
                reasons.append('NATIVE_GEOMETRY_UNAVAILABLE:' + type(error).__name__ + ':' + str(error))
        materials = []
        if component is not None:
            try:
                materials, missing = _model_materials(element, backend)
                reasons.extend(missing)
            except Exception as error:
                reasons.append('NATIVE_MATERIAL_METADATA_UNAVAILABLE:' + type(error).__name__ + ':' + str(error))
        if component is not None and (native_observation is None or component != 'external_wall'):
            try:
                native_observation=_native_component_observation(element,component,api,backend,materials,catalogue,panel_host=panel_host)
                reasons.extend(native_observation['reason_codes'])
            except Exception as error:
                reasons.append('NATIVE_COMPONENT_FACTS_UNAVAILABLE:'+type(error).__name__+':'+str(error))
        row = {'instance_id': identity['unique_id'], 'component_id': component,
            'display_name': model_display_name(element, api, identity), 'identity_binding': {
                'document_id': before['unique_id'], 'element_unique_id': identity['unique_id'],
                'element_id': identity['element_id'], 'version_id': identity['version_guid']},
            'native_category': {'id': int(element.Category.Id.Value) if element.Category is not None else None,
                'name': str(element.Category.Name) if element.Category is not None else ''},
            'geometry': geometry, 'assessment_scope': ('observed_model_object_not_scientifically_prepared'
                if component is not None else 'geometry_only_excluded_from_assessment'),
            'material_bindings': materials, 'reason_codes': sorted(set(reasons))}
        if native_observation is not None:row['native_observation'] = native_observation
        if panel_host is not None:row['native_glazing_membership']=deepcopy(panel_host)
        if function is not None:
            require(function['native_type'] == floor_function_type(element, api),
                    'MODEL_SELECTION_CHANGED_DURING_CAPTURE')
            row['floor_function'] = deepcopy(function)
        if native_observation is not None and native_observation.get('schema_version')!='mas-native-component-observation/1.0':
            # Optional consumers use generic native facts without changing the
            # original scientific wall observation or its admission semantics.
            try:row['optimization_native_observation']=_native_component_observation(
                element,component,api,backend,materials,catalogue)
            except Exception as error:row['optimization_native_observation']={
                'schema_version':'mas-native-component-observation/1.0','component_id':component,
                'reason_codes':['NATIVE_OPTIONAL_COMPONENT_FACTS_UNAVAILABLE:'+type(error).__name__]}
        require(identity == backend.identity(element), 'MODEL_OBJECT_CHANGED_DURING_READ')
        objects.append(row)
    after = identity_reader(doc)
    require(before == after, 'MODEL_DOCUMENT_CHANGED_DURING_READ')
    observation = {'document_before': before, 'document_after': after, 'objects': objects,
                   'inventory_kind': 'explicit_selected_objects'}
    if selection_scope is not None:
        require(selection_scope['instance_ids']==sorted(ids),'EXACT_PREVIEW_SCOPE_LEAF_INVENTORY_REQUIRED')
        observation['selection_scope']=deepcopy(selection_scope)
    if selection_gaps:observation['selection_gaps']=deepcopy(selection_gaps)
    if confirmed_facade_refresh is not None:
        refresh_observation=(confirmed_facade_refresh.get('packet') or {}).get('observation')
        require(refresh_observation is None or refresh_observation['document_before']==before==refresh_observation['document_after'],
            'MODEL_FACADE_DEPENDENCY_DOCUMENT_CHANGED')
        observation['confirmed_facade_refresh']=deepcopy(confirmed_facade_refresh)
    canonical = lambda value: json.dumps(value, sort_keys=True, ensure_ascii=False,
        separators=(',', ':'), allow_nan=False).encode('utf-8')
    sha = hashlib.sha256(canonical(observation)).hexdigest()
    intent = {'assessment_scope': scope, 'catalogue_ref': catalogue['selected_ref'],
              'semantic_observation_sha256': sha, 'acceptance_intent': acceptance_intent}
    return {'schema_version': 'mas-canonical-model-native-capture/1.0', 'status': 'OBSERVED_NOT_ADMITTED',
        'request_id': 'canonical-model-capture-' + hashlib.sha256(canonical(intent)).hexdigest(),
        'assessment_scope': deepcopy(scope), 'catalogue_ref': deepcopy(catalogue['selected_ref']),
        'acceptance_intent': deepcopy(acceptance_intent),
        'snapshot_identity': {'snapshot_id': 'canonical-model-observation-sha256:' + sha,
            'semantic_observation_sha256': sha, 'full_model_snapshot': False}, 'observation': observation}
