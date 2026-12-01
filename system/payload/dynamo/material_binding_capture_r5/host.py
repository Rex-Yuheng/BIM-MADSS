"""Deferred native Revit adapter. Importing this file never accesses the Host."""
import copy
import json
from datetime import datetime, timezone

from .contracts import (BindingError, FUNCTIONS, ORDER, SCHEMA_GUID, SCHEMA_NAME, SLOTS,
                        STORAGE_CONTRACT, canonical, digest, need, slot_instance_id)

# Project semantics are stable. These are the actual 26.5 SDK enum names and
# underlying values, independently read from the installed RevitAPI metadata.
PROJECT_TO_NATIVE_FUNCTION = {"Finish1": "Finish1", "ThermalAirLayer": "Insulation",
                              "Structure": "Structure", "Finish2": "Finish2"}
SDK_FUNCTION_VALUES = {"None": 0, "Structure": 1, "Substrate": 2, "Insulation": 3,
                       "Finish1": 4, "Finish2": 5, "Membrane": 100, "StructuralDeck": 200}
FUNCTION_MAPPING_ID = "mas-project-function-to-revit-2026-material-function/1.0"

# Bound only by the exact-pinned SourceSession. The graph accepts no assembly
# path, CLR type, library root or qualification boolean from its caller.
_native_storage_loader = None


def _api():
    import clr
    clr.AddReference("RevitAPI")
    clr.AddReference("RevitServices")
    import Autodesk.Revit.DB as DB
    from Autodesk.Revit.DB.ExtensibleStorage import AccessLevel, Entity, Schema, SchemaBuilder
    from RevitServices.Persistence import DocumentManager
    from System import Guid, String, Convert
    from System.Collections.Generic import List
    need(callable(_native_storage_loader), "FIXED_NATIVE_STORAGE_SOURCE_SESSION_REQUIRED")
    storage, storage_receipt = _native_storage_loader(clr)
    return clr, DB, DocumentManager.Instance, Guid, String, List, AccessLevel, Entity, Schema, SchemaBuilder, Convert, storage, storage_receipt




class RevitBackend:
    @classmethod
    def for_current_document(cls):
        """Read the current document without requiring a wall selection."""
        backend = cls.__new__(cls)
        backend._initialize_project()
        return backend

    def _initialize_project(self):
        (self.clr, self.DB, manager, self.Guid, self.String, self.List, self.AccessLevel,
         self.Entity, self.Schema, self.SchemaBuilder, self.Convert,
         self.NativeStorage, self.native_storage_receipt) = _api()
        self.doc = manager.CurrentDBDocument
        need(self.doc is not None and not self.doc.IsFamilyDocument, "ACTIVE_PROJECT_DOCUMENT_REQUIRED")
        uidoc = manager.CurrentUIApplication.ActiveUIDocument
        need(uidoc is not None and uidoc.Document.Equals(self.doc), "ACTIVE_DOCUMENT_IDENTITY_REQUIRED")
        need(str(self.doc.Application.VersionNumber) == "2026" and str(self.doc.Application.VersionBuild) == "26.5.0.55", "VERIFIED_REVIT_2026_5_BUILD_REQUIRED")
        self.name_property = self.clr.GetClrType(self.DB.Element).GetProperty("Name")

    def __init__(self, target=None):
        self._initialize_project()
        # A project-specific type is duplicated; other instances of its old type
        # are never edited. Selection is a local locator, never a library ID.
        if target is None:
            selected = list(uidoc.Selection.GetElementIds())
            need(len(selected) == 1, "SELECT_EXACTLY_ONE_NEW_PROJECT_WALL")
            self.wall = self.doc.GetElement(selected[0])
        else:
            need(str(self.doc.ProjectInformation.UniqueId) == target["document_unique_id"], "ACTIVE_NEW_DOCUMENT_MISMATCH")
            self.wall = self.doc.GetElement(target["wall_unique_id"])
        need(self.wall is not None and isinstance(self.wall, self.DB.Wall) and self.wall.Document.Equals(self.doc), "ACTUAL_LOCAL_WALL_REQUIRED")

    def identity(self, element):
        return {"element_id": int(element.Id.Value), "unique_id": str(element.UniqueId),
                "version_guid": str(element.VersionGuid), "name": str(self.name_property.GetValue(element))}

    def _scalar(self, value, destination, label, origin, basis):
        # .17g + float.hex retain exact observed binary64. The API owns SI.
        import math
        raw = float(value)
        need(math.isfinite(raw), "NATIVE_NONFINITE_VALUE")
        si = float(self.DB.UnitUtils.ConvertFromInternalUnits(raw, destination))
        factor = float(self.DB.UnitUtils.ConvertFromInternalUnits(1.0, destination))
        need(math.isfinite(si) and math.isfinite(factor), "NATIVE_SI_CONVERSION_NONFINITE")
        return {"status": "available", "native_value": raw, "native_lexeme": format(raw, ".17g"),
                "native_binary64_hex": raw.hex(), "native_unit_basis": basis, "api_origin": origin,
                "si": {"value": si, "lexeme": format(si, ".17g"), "binary64_hex": si.hex(), "unit": label,
                       "destination_type_id": str(destination.TypeId), "method": "UnitUtils.ConvertFromInternalUnits",
                       "one_internal_unit_in_si": format(factor, ".17g")}}

    def _point(self, point):
        return {axis: self._scalar(getattr(point, axis.upper()), self.DB.UnitTypeId.Meters, "m",
                                  "Revit native XYZ." + axis.upper(), "Revit_internal_length") for axis in ("x", "y", "z")}

    def _parameter(self, key, destination, label, basis):
        parameter = self.wall.get_Parameter(key)
        if parameter is None or not parameter.HasValue or parameter.StorageType != self.DB.StorageType.Double:
            return {"status": "unavailable", "reason": "NATIVE_PARAMETER_DOUBLE_UNAVAILABLE", "builtin_parameter": str(key)}
        result = self._scalar(parameter.AsDouble(), destination, label, "Parameter.AsDouble:" + str(key), basis)
        result["parameter_source"] = {"builtin_parameter": str(key), "parameter_id": int(parameter.Id.Value),
            "name": str(parameter.Definition.Name), "data_type_id": str(parameter.Definition.GetDataType().TypeId)}
        return result

    def _function_observation(self, value):
        # Compare the actual enum members. str(enum) may be only its number in
        # Python.NET, so retain that original string separately from its name.
        for name, code in SDK_FUNCTION_VALUES.items():
            if value == getattr(self.DB.MaterialFunctionAssignment, name):
                actual = int(self.Convert.ToInt32(value))
                need(actual == code, "SDK_FUNCTION_VALUE_CHANGED")
                semantic = next((key for key, native in PROJECT_TO_NATIVE_FUNCTION.items() if native == name), None)
                return {"native_function": str(value), "native_function_name": name,
                    "native_function_value": actual, "semantic_function": semantic,
                    "function_semantic_mapping": {"mapping_id": FUNCTION_MAPPING_ID,
                        "native_enum_type": "Autodesk.Revit.DB.MaterialFunctionAssignment", "native_name": name,
                        "native_value": actual, "project_function": semantic,
                        "status": "mapped_project_layer_function" if semantic else "outside_project_four_layer_function_set"}}
        raise BindingError("SDK_MATERIAL_FUNCTION_ENUM_UNKNOWN")

    def _layer_function(self, semantic):
        need(semantic in PROJECT_TO_NATIVE_FUNCTION, "SDK_PROJECT_FUNCTION_UNSUPPORTED")
        native = getattr(self.DB.MaterialFunctionAssignment, PROJECT_TO_NATIVE_FUNCTION[semantic])
        self._function_observation(native)
        return native

    def _layers(self):
        compound = self.wall.WallType.GetCompoundStructure()
        need(compound is not None, "BASIC_WALL_COMPOUND_STRUCTURE_REQUIRED")
        try:
            rows = []
            for index, layer in enumerate(compound.GetLayers()):
                try:
                    material = self.doc.GetElement(layer.MaterialId)
                    rows.append({"native_index": index, "native_layer_id": int(layer.LayerId), **self._function_observation(layer.Function),
                        "material": self.identity(material) if isinstance(material, self.DB.Material) else {"element_id": int(layer.MaterialId.Value), "unique_id": None},
                        "width": self._scalar(layer.Width, self.DB.UnitTypeId.Meters, "m", "CompoundStructureLayer.Width", "Revit_internal_length")})
                finally:
                    layer.Dispose()
            return {"layers": rows, "layer_count": int(compound.LayerCount), "native_order": "exterior_to_interior",
                    "is_vertically_compound": bool(compound.IsVerticallyCompound), "first_core_layer_index": int(compound.GetFirstCoreLayerIndex()),
                    "last_core_layer_index": int(compound.GetLastCoreLayerIndex())}
        finally:
            compound.Dispose()

    def inspect(self):
        version = self.DB.Document.GetDocumentVersion(self.doc)
        try:
            state = {"document_version_guid": str(version.VersionGUID), "document_number_of_saves": int(version.NumberOfSaves),
                     "project_information_version_guid": str(self.doc.ProjectInformation.VersionGuid),
                     "wall_version_guid": str(self.wall.VersionGuid), "wall_type_version_guid": str(self.wall.WallType.VersionGuid)}
        finally:
            version.Dispose()
        location = self.wall.Location
        curve = getattr(location, "Curve", None)
        curve_points = [self._point(point) for point in curve.Tessellate()] if curve is not None else None
        return {"document": {"unique_id": str(self.doc.ProjectInformation.UniqueId), "title": str(self.doc.Title), "path": str(self.doc.PathName)},
                "wall": self.identity(self.wall), "wall_type": self.identity(self.wall.WallType), "state": state,
                "wall_kind": "Basic" if self.wall.WallType.Kind == self.DB.WallKind.Basic else str(self.wall.WallType.Kind),
                "wall_flipped": bool(self.wall.Flipped), "location_curve_points": curve_points,
                "is_read_only": bool(self.doc.IsReadOnly), "is_modifiable": bool(self.doc.IsModifiable),
                "is_modified": bool(self.doc.IsModified), "compound_structure": self._layers(),
                "wall_area": self._parameter(self.DB.BuiltInParameter.HOST_AREA_COMPUTED, self.DB.UnitTypeId.SquareMeters, "m2", "Revit_internal_area"),
                "wall_volume": self._parameter(self.DB.BuiltInParameter.HOST_VOLUME_COMPUTED, self.DB.UnitTypeId.CubicMeters, "m3", "Revit_internal_volume"),
                "unconnected_height": self._parameter(self.DB.BuiltInParameter.WALL_USER_HEIGHT_PARAM, self.DB.UnitTypeId.Meters, "m", "Revit_internal_length")}

    def _schema(self, create=False):
        if create:
            raise ValueError("NATIVE_MATERIAL_WRITES_RETIRED_USE_REVIT_TRANSFER")
        schema = self.Schema.Lookup(self.Guid(SCHEMA_GUID))
        if schema is not None:
            fields = list(schema.ListFields())
            need(schema.SchemaName == SCHEMA_NAME and len(fields) == 1 and fields[0].FieldName == "Payload"
                 and fields[0].ValueType == self.clr.GetClrType(self.String), "MAS_STORAGE_SCHEMA_CONFLICT")
        return schema

    def _get(self, element):
        schema = self._schema()
        if schema is None:
            return None
        entity = element.GetEntity(schema)
        try:
            if not entity.IsValid():
                return None
            value = json.loads(str(self.NativeStorage.GetPayload(entity)))
            need(value.get("schema_version") == STORAGE_CONTRACT, "MAS_STORAGE_PAYLOAD_VERSION")
            return value
        finally:
            entity.Dispose()

    def _set(self, element, payload):
        raise ValueError("NATIVE_MATERIAL_WRITES_RETIRED_USE_REVIT_TRANSFER")

    def bound_wall(self):
        return self._get(self.wall)

    def transaction(self, name="MAS bind four library materials to selected new wall"):
        raise ValueError("NATIVE_MATERIAL_WRITES_RETIRED_USE_REVIT_TRANSFER")

    def create_material(self, row):
        # Material.Create reports an existing name; it is never adopted by name.
        raise ValueError("NATIVE_MATERIAL_WRITES_RETIRED_USE_REVIT_TRANSFER")

    def create_wall_type(self, design, materials):
        raise ValueError("NATIVE_MATERIAL_WRITES_RETIRED_USE_REVIT_TRANSFER")

    def assign_wall_type(self, wall_type):
        # Wall.WallType is the documented typed get/set API. Python.NET can
        # otherwise bind ChangeTypeId to its static overload and reject the
        # ordinary Wall + ElementId arguments. Do not select a replacement.
        raise ValueError("NATIVE_MATERIAL_WRITES_RETIRED_USE_REVIT_TRANSFER")

    def write_bindings(self, plan, materials, wall_type):
        raise ValueError("NATIVE_MATERIAL_WRITES_RETIRED_USE_REVIT_TRANSFER")

    def regenerate(self):
        self.doc.Regenerate()

    def verify_binding(self, plan):
        wall = self.bound_wall()
        need(wall is not None and wall.get("kind") == "wall" and wall.get("target") == plan["target"]
             and wall.get("plan_sha256") == digest(plan), "WALL_BINDING_MISSING_OR_CHANGED")
        doc = self._get(self.doc.ProjectInformation)
        typed = self._get(self.wall.WallType)
        need(doc is not None and typed is not None and doc["target"] == plan["target"]
             and doc["plan_sha256"] == typed["plan_sha256"] == digest(plan)
             and wall["wall_type_unique_id"] == str(self.wall.WallType.UniqueId), "DOCUMENT_OR_TYPE_BINDING_CHANGED")
        layers = self._layers()["layers"]
        need(len(layers) == len(wall["slots"]) == 4, "NATIVE_FOUR_LAYER_BINDING_REQUIRED")
        sources = {row["role"]: row for row in plan["content"]["materials"]}
        for index, slot in enumerate(wall["slots"]):
            role = ORDER[index]
            material = self.doc.GetElement(slot["material"]["unique_id"])
            need(material is not None and isinstance(material, self.DB.Material), "BOUND_NATIVE_MATERIAL_MISSING")
            binding = self._get(material)
            source = sources[role]
            need(slot["role"] == role and slot["canonical_slot_id"] == SLOTS[role]
                 and binding is not None and binding["library_identity"] == source["library_identity"] == slot["library_identity"]
                 and binding["release_binding"] == source["release_binding"] == slot["release_binding"], "MATERIAL_LIBRARY_OR_RELEASE_BINDING_CHANGED")
            need(layers[index]["material"]["unique_id"] == str(material.UniqueId)
                 and layers[index]["native_layer_id"] == slot["native_layer_id"], "NATIVE_LAYER_MATERIAL_BINDING_CHANGED")
            function = plan["design"]["layers"][index]["function"]
            need(layers[index]["native_function_name"] == PROJECT_TO_NATIVE_FUNCTION[function]
                 and layers[index]["semantic_function"] == function, "NATIVE_LAYER_FUNCTION_BINDING_CHANGED")
            # Width changes are allowed later as user design edits. Capture
            # observes them; no old thickness-derived quantity is substituted.
        return wall

    def _mesh(self, geometry, transform, triangles):
        DB = self.DB
        for item in geometry:
            if isinstance(item, DB.Solid):
                for face in item.Faces:
                    mesh = face.Triangulate()
                    try:
                        for index in range(mesh.NumTriangles):
                            triangle = mesh.get_Triangle(index)
                            triangles.append([self._point(transform.OfPoint(triangle.get_Vertex(vertex))) for vertex in range(3)])
                    finally:
                        mesh.Dispose()
            elif isinstance(item, DB.GeometryInstance):
                nested = item.GetSymbolGeometry()
                try:
                    self._mesh(nested, transform.Multiply(item.Transform), triangles)
                finally:
                    nested.Dispose()

    def capture_observation(self, plan):
        bound = self.verify_binding(plan)
        return self._capture_native_observation(bound["slots"])

    def capture_raw_observation(self):
        """Original native facts without a material/library/Use admission."""
        return self._capture_native_observation([])

    def _capture_native_observation(self, source_slots):
        before = self.inspect()
        need(before["is_modifiable"] is False, "CAPTURE_REQUIRES_NO_OPEN_TRANSACTION")
        rows = before["compound_structure"]["layers"]
        need(bool(self.wall.Category.HasMaterialQuantities), "NATIVE_MATERIAL_QUANTITIES_UNSUPPORTED")
        quantities = []
        for material_id in sorted(list(self.wall.GetMaterialIds(False)), key=lambda element_id: int(element_id.Value)):
            material = self.doc.GetElement(material_id)
            need(material is not None and isinstance(material, self.DB.Material), "ACTUAL_NONPAINT_MATERIAL_REQUIRED")
            quantities.append({"material": self.identity(material), "paint": False, "grain": "wall_material_aggregate",
                "native_layer_indices": [row["native_index"] for row in rows if row["material"]["unique_id"] == str(material.UniqueId)],
                "area": self._scalar(self.wall.GetMaterialArea(material_id, False), self.DB.UnitTypeId.SquareMeters, "m2", "Element.GetMaterialArea(actual non-paint materialId,false)", "Revit_internal_area"),
                "volume": self._scalar(self.wall.GetMaterialVolume(material_id), self.DB.UnitTypeId.CubicMeters, "m3", "Element.GetMaterialVolume(actual materialId)", "Revit_internal_volume")})
        triangles = []
        options = self.DB.Options()
        geometry = None
        try:
            options.ComputeReferences = True
            options.IncludeNonVisibleObjects = False
            options.DetailLevel = self.DB.ViewDetailLevel.Fine
            geometry = self.wall.get_Geometry(options)
            need(geometry is not None, "CURRENT_WALL_GEOMETRY_UNAVAILABLE")
            self._mesh(geometry, self.DB.Transform.Identity, triangles)
        finally:
            if geometry is not None:
                geometry.Dispose()
            options.Dispose()
        need(triangles, "CURRENT_WALL_SOLID_TRIANGLES_UNAVAILABLE")
        exterior = []
        for reference in self.DB.HostObjectUtils.GetSideFaces(self.wall, self.DB.ShellLayerType.Exterior):
            face = self.wall.GetGeometryObjectFromReference(reference)
            mesh = face.Triangulate()
            try:
                exterior.append({"stable_reference": str(reference.ConvertToStableRepresentation(self.doc)),
                    "area": self._scalar(face.Area, self.DB.UnitTypeId.SquareMeters, "m2", "current exterior Face.Area", "Revit_internal_area"),
                    "triangles": [[self._point(mesh.get_Triangle(index).get_Vertex(vertex)) for vertex in range(3)] for index in range(mesh.NumTriangles)]})
            finally:
                mesh.Dispose()
        after = self.inspect()
        need(before == after, "MODEL_CHANGED_DURING_CURRENT_CAPTURE")
        slots = copy.deepcopy(source_slots)
        for slot in slots:
            slot["material"] = self.identity(self.doc.GetElement(slot["material"]["unique_id"]))
        def display_triangles(rows):
            return [{"points_native_lexemes": [[point[axis]["native_lexeme"] for axis in ("x", "y", "z")] for point in triangle]} for triangle in rows]
        whole_display = {"status": "available", "triangles": display_triangles(triangles),
            "unit": "Revit_internal_length", "api_origin": "wall.get_Geometry(Fine).Solid.Faces.Triangulate",
            "old_geometry_reused": False}
        exterior_display = {"status": "available" if exterior else "unavailable",
            "triangles": display_triangles([triangle for face in exterior for triangle in face["triangles"]]),
            "unit": "Revit_internal_length", "api_origin": "HostObjectUtils.GetSideFaces(Exterior).Face.Triangulate",
            "scope": "same current exterior geometry copied for four representative material views; not native per-layer solids",
            "reason": None if exterior else "CURRENT_EXTERIOR_PREVIEW_FACE_UNAVAILABLE", "old_geometry_reused": False}
        def phase_identity(element_id):
            element = self.doc.GetElement(element_id)
            return {"status": "available", **self.identity(element)} if element is not None else {
                "status": "not_declared", "native_element_id": int(element_id.Value), "reason": "NATIVE_PHASE_ID_UNASSIGNED"}
        option = self.wall.DesignOption
        model_scope = {"document_kind": "active_local_project_document", "linked_document": bool(self.doc.IsLinked),
            "link_instance_scope": {"status": "not_applicable", "reason": "CAPTURE_IS_FROM_ACTIVE_LOCAL_DOCUMENT_NOT_LINK_INSTANCE"},
            "created_phase": phase_identity(self.wall.CreatedPhaseId), "demolished_phase": phase_identity(self.wall.DemolishedPhaseId),
            "design_option": {"status": "available", **self.identity(option)} if option is not None else {
                "status": "main_model", "reason": "Element.DesignOption_is_null"},
            "assessment_year_age_horizon": {"status": "unavailable", "reason": "NATIVE_PHASE_DOES_NOT_SUPPLY_ASSESSMENT_SCENARIO"}}
        return {"observed_at_utc": datetime.now(timezone.utc).isoformat(), "document": before["document"],
                "wall": before["wall"], "wall_type": before["wall_type"], "wall_flipped": before["wall_flipped"],
                "host": {"application_version": str(self.doc.Application.VersionNumber), "application_build": str(self.doc.Application.VersionBuild),
                         "engine": "CPython3", "entry": "Dynamo Manual", "native_payload_storage_helper": self.native_storage_receipt},
                "state_before": before, "state_after": after, "compound_structure": before["compound_structure"],
                "model_scope": model_scope,
                "slot_bindings": slots, "nonpaint_material_quantities": {"status": "available", "items": quantities},
                "wall_area": before["wall_area"], "wall_volume": before["wall_volume"],
                "whole_wall_geometry": whole_display, "exterior_preview_geometry": exterior_display,
                "geometry": {"status": "available", "origin": "current wall.get_Geometry(Fine).Solid.Faces.Triangulate",
                    "whole_wall_triangles": triangles, "whole_wall_triangle_count": len(triangles), "current_exterior_faces": exterior,
                    "coordinate_frame": "current Revit document internal origin; native coordinates and API-converted SI retained",
                    "slot_preview_geometry_kind": "same_current_exterior_face_copy_for_four_representative_views_not_native_per_layer_solids",
                    "old_geometry_reused": False}}


def capture_current_wall(doc, wall, bindings):
    """Pure native reread for display comparison; no persistence/model writes.

bindings is the original complete engineering plan {content,target,design}.
This check does not create scientific use, and does not replace release intake.
"""
    backend = RevitBackend(bindings["target"])
    need(backend.doc.Equals(doc) and backend.wall.UniqueId == wall.UniqueId
         and wall.Document.Equals(doc), "DISPLAY_CURRENT_NATIVE_TARGET_MISMATCH")
    return backend.capture_observation(bindings)
