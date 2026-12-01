"""Source candidate: exact owner freeze plus one current R13 capture.

The original owner supplies every number and qualification. This module only
joins immutable display inputs, masks affected views and creates preview copies.
No capture, Store, calculation, admission or automatic Host action is performed.
"""
from contextlib import contextmanager, ExitStack
import builtins
import copy
import hashlib
import json
import math
import os
from pathlib import Path
import re
import stat
import types

ROLES = ("COMPONENT", "CORE", "EXTF", "INSL", "INTF")
SLOT_ROLES = ROLES[1:]
CAPTURE_ORDER = ("EXTF", "INSL", "CORE", "INTF")
GREY = "#8a8a8a"
PALETTE = ("#8fbd51", "#f2e529", "#c95750")
RUNTIME = ".bounded/mas_product_integrated_closure_r1/product_runtime_r1/"
SOURCE_RELATIVE = RUNTIME + "dynamo/whole_wall_five_views_r1/current_capture_five_views_r1.py"
CAPTURE_DIRECTORY = RUNTIME + "dynamo/user_selected_wall_r13/outputs/"
CONFIG_SCHEMA = "mas-current-capture-frozen-five-views-config/1.0-source"
QUALIFIED_SCOPE = "current_exact_frozen_selected_component_slots_qualified_numerical_projection"
FIXED_SOURCES = {
    "component_view_source": {"relative_path": RUNTIME + "mas/path_b_start_freeze_r1/component_view_r2.py", "bytes": 17262,
        "sha256": "fd6d273683d302f2dfb6f30b3bb42e6999af80f42d3b9300233822e1a93fa9cc"},
    "dimension_source": {"relative_path": RUNTIME + "mas/material_dimension_identity_r1.py", "bytes": 19004,
        "sha256": "242ed5e628b432ac82f97482ce61adcc113b800d182f3cdf7ddfce62b141320f"},
    "thickness_source": {"relative_path": RUNTIME + "mas/thickness_applicability.py", "bytes": 11049,
        "sha256": "2992da86c40b60fc70c82cb861da85a5b19689b961c23797d0b343d3eb7107af"},
    "layout_source": {"relative_path": RUNTIME + "dynamo/whole_wall_five_views_r1/whole_wall_five_display_r7.py", "bytes": 32282,
        "sha256": "b13b8503d48500a90dceb59aaa686a5ae942ff0b9f3d5e631b7132bd64db1f1a"}}
SCOPE_KEYS = ("mode_id", "case_id", "component_id", "mode_session_id", "path_id")
CONFIG_KEYS = {"schema_version", "freeze_binding", "scope", "component_instance_id", "capture_snapshot_identity",
    "slot_library_identities", "numeric_projection_sha256", "sources", "consumer_source_pin"}


def _ref(value):
    need(type(value) is dict and set(value) == {"relative_path", "bytes", "sha256"}, "CURRENT_DISPLAY_EXACT_REF_REQUIRED")
    path = value["relative_path"]
    need(type(path) is str and path and "\\" not in path and not path.startswith("/") and ":" not in path
         and all(part not in ("", ".", "..") for part in path.split("/"))
         and type(value["bytes"]) is int and value["bytes"] > 0 and type(value["sha256"]) is str
         and re.fullmatch(r"[0-9a-f]{64}", value["sha256"]), "CURRENT_DISPLAY_INVALID_REF")
    return value


def validate_config(config):
    if type(config) is dict and config.get("schema_version") == EIGHT_CONFIG_SCHEMA:
        return _validate_eight_config(config)
    need(type(config) is dict and set(config) == CONFIG_KEYS and config["schema_version"] == CONFIG_SCHEMA,
         "CURRENT_DISPLAY_CONFIG_PENDING_OR_SCHEMA_MISMATCH")
    binding, scope, sources = config["freeze_binding"], config["scope"], config["sources"]
    need(type(binding) is dict and set(binding) == {"freeze_id", "input_sha256", "saved_record_sha256"}
         and all(type(v) is str and re.fullmatch(r"[a-f0-9]{64}", v) for v in binding.values())
         and binding["freeze_id"] == binding["input_sha256"], "CURRENT_DISPLAY_FREEZE_TRIPLE_PENDING")
    need(type(scope) is dict and set(scope) == set(SCOPE_KEYS) and all(type(v) is str and v for v in scope.values())
         and scope["mode_id"] == "material_mode" and scope["path_id"] == "Path_B", "CURRENT_DISPLAY_EXACT_SCOPE_REQUIRED")
    need(type(config["component_instance_id"]) is str and config["component_instance_id"], "CURRENT_DISPLAY_INSTANCE_PENDING")
    need(type(config["numeric_projection_sha256"]) is str and re.fullmatch(r"[a-f0-9]{64}", config["numeric_projection_sha256"]),
         "CURRENT_DISPLAY_NUMERIC_PROJECTION_PENDING")
    need(type(config["capture_snapshot_identity"]) is dict and config["capture_snapshot_identity"], "CURRENT_DISPLAY_SNAPSHOT_PENDING")
    libraries = config["slot_library_identities"]
    need(type(libraries) is dict and set(libraries) == set(SLOT_ROLES) and all(type(v) is dict for v in libraries.values()),
         "CURRENT_DISPLAY_FOUR_LIBRARY_IDENTITIES_PENDING")
    need(type(sources) is dict and set(sources) == set(FIXED_SOURCES) | {"freeze_read", "capture", "registered_dimensions"},
         "CURRENT_DISPLAY_EXACT_SOURCES_REQUIRED")
    for name, expected in FIXED_SOURCES.items():
        need(_ref(sources[name]) == expected, "CURRENT_DISPLAY_FIXED_SOURCE_PIN_MISMATCH")
    owner_ref, capture_ref = _ref(sources["freeze_read"]), _ref(sources["capture"])
    need(owner_ref["relative_path"].startswith(RUNTIME + "mas/path_b_start_freeze_r1/")
         and owner_ref["relative_path"].endswith(".json"), "CURRENT_DISPLAY_OWNER_READ_ORIGIN")
    need(capture_ref["relative_path"].startswith(CAPTURE_DIRECTORY) and capture_ref["relative_path"].endswith(".json")
         and "/" not in capture_ref["relative_path"][len(CAPTURE_DIRECTORY):], "CURRENT_DISPLAY_R13_CAPTURE_ORIGIN")
    dims = sources["registered_dimensions"]
    need(type(dims) is dict and set(dims) == set(SLOT_ROLES), "CURRENT_DISPLAY_EXACT_DIMENSION_INPUTS_REQUIRED")
    for value in dims.values():
        if value is not None:
            ref = _ref(value)
            need((ref["relative_path"].startswith(RUNTIME) or
                  ref["relative_path"].startswith("authority/construction_release_projections/material_mode/"))
                 and ref["relative_path"].endswith(".json"),
                 "CURRENT_DISPLAY_REGISTERED_DIMENSION_SOURCE_ORIGIN")
    need(_ref(config["consumer_source_pin"])["relative_path"] == SOURCE_RELATIVE, "CURRENT_DISPLAY_SOURCE_ORIGIN")
    return config


def _measurement(value):
    # Original inputs.py::_measurement, unchanged; no unit conversion or tolerance.
    need(value["status"] == "available" and type(value["native_lexeme"]) is str
         and type(value["si"]["lexeme"]) is str, "ORIGINAL_QUANTITY_LEXEMES_REQUIRED")
    return {"status": value["status"], "api_origin": value["api_origin"],
        "native_lexeme": value["native_lexeme"], "native_binary64_hex": value["native_binary64_hex"],
        "native_unit_basis": value["native_unit_basis"], "parameter_source": copy.deepcopy(value["parameter_source"]),
        "si": {key: value["si"][key] for key in ("lexeme", "unit", "binary64_hex", "method",
                                                       "one_internal_unit_in_si", "destination_type_id")}}


def _triangles(geometry, origin):
    need(type(geometry) is dict and geometry.get("status") == "available" and geometry.get("old_geometry_reused") is False
         and geometry.get("unit") == "Revit_internal_length" and geometry.get("api_origin") == origin,
         "CURRENT_DISPLAY_CURRENT_NATIVE_GEOMETRY_REQUIRED")
    rows = geometry.get("triangles")
    need(type(rows) is list and rows, "CURRENT_DISPLAY_CURRENT_TRIANGLES_REQUIRED")
    output = []
    for index, row in enumerate(rows):
        points = row.get("points_native_lexemes") if type(row) is dict else None
        need(type(points) is list and len(points) == 3 and all(type(point) is list and len(point) == 3
             and all(type(v) is str and len(v) < 1024 and math.isfinite(float(v)) for v in point) for point in points),
             "CURRENT_DISPLAY_NATIVE_TRIANGLE_REQUIRED")
        output.append({"display_part_index": 0, "face_ordinal": index, "coordinate_unit": "Revit_internal_length",
            "points_native_lexemes": copy.deepcopy(points), "face_quantity": None, "face_impact": None})
    return output


def _capture_values(capture, config, actual):
    need(type(capture) is dict and capture.get("schema_version") == "mas-bound-wall-native-capture/1.0-source"
         and capture.get("status") == "OBSERVED_NOT_ADMITTED", "CURRENT_DISPLAY_NATIVE_CAPTURE_REQUIRED")
    observed, identity = capture["observation"], capture["snapshot_identity"]
    semantic = copy.deepcopy(observed)
    semantic.pop("observed_at_utc", None)
    digest = _object_hash(observed)
    need(identity == config["capture_snapshot_identity"] and identity.get("kind") == "new_bound_wall_native_observation"
         and identity.get("observation_payload_sha256") == digest and identity.get("semantic_observation_sha256") == _object_hash(semantic)
         and identity.get("snapshot_id") == "bound-wall-observation-sha256:" + digest
         and identity.get("full_model_snapshot") is False and identity.get("saved_rvt_bytes_hash") is None,
         "CURRENT_DISPLAY_CAPTURE_SNAPSHOT_HASH_MISMATCH")
    effects = capture.get("effects", {})
    need(all(effects.get(k) is False for k in ("RVT_saved", "Store_called", "ENV_called", "ECO_called", "StartB_called",
         "Agent_called", "LLM_called", "old_quantity_reused")) and type(effects.get("model_writes")) is int
         and effects["model_writes"] == 0, "CURRENT_DISPLAY_READ_ONLY_CAPTURE_REQUIRED")
    need(observed["state_before"] == observed["state_after"] and observed["state_after"]["is_modifiable"] is False
         and observed["host"]["application_version"] == "2026", "CURRENT_DISPLAY_STABLE_NATIVE_CAPTURE_REQUIRED")
    snapshot = actual["snapshot"]
    need(snapshot.get("pin") == config["sources"]["capture"] and snapshot.get("snapshot_id") == identity["snapshot_id"]
         and snapshot.get("observation_payload_sha256") == digest and snapshot.get("observed_at_utc") == observed["observed_at_utc"]
         and actual["observed_at_utc"] == observed["observed_at_utc"] and snapshot.get("live_observation") is False,
         "CURRENT_DISPLAY_FREEZE_CAPTURE_JOIN_MISMATCH")
    native_identity = {"document_id": observed["document"]["unique_id"],
        "document_version_guid": observed["state_after"]["state"]["document_version_guid"],
        "wall_id": observed["wall"]["unique_id"], "wall_version_guid": observed["wall"]["version_guid"]}
    need(snapshot.get("native_document_identity") == native_identity
         and observed["native_association"]["observed_component_scope_id"] == config["component_instance_id"],
         "CURRENT_DISPLAY_NATIVE_INSTANCE_VERSION_MISMATCH")
    bound = observed["slot_bindings"]
    need(type(bound) is list and tuple(row.get("role") for row in bound) == CAPTURE_ORDER
         and len({row["material"]["unique_id"] for row in bound}) == 4
         and len({row["current_slot_instance_id"] for row in bound}) == 4
         and all(row["library_identity"].get("mode_id") == "material_mode" for row in bound),
         "CURRENT_DISPLAY_FOUR_DISTINCT_BOUND_MATERIALS_REQUIRED")
    whole = _triangles(observed["whole_wall_geometry"], "wall.get_Geometry(Fine).Solid.Faces.Triangulate")
    exterior = _triangles(observed["exterior_preview_geometry"], "HostObjectUtils.GetSideFaces(Exterior).Face.Triangulate")
    return observed, {row["role"]: row for row in bound}, whole, exterior


def _slot_values(slot, bound, observed, config, registered, dimension_consumer):
    role, reasons = slot["role"], []
    material, uid = bound["material"], bound["material"]["unique_id"]
    if (slot["slot_instance_id"] != bound["current_slot_instance_id"] or slot["canonical_slot_id"] != bound["canonical_slot_id"]
            or config["slot_library_identities"][role] != bound["library_identity"]):
        reasons.append("CURRENT_DISPLAY_SLOT_OR_LIBRARY_VERSION_MISMATCH")
    identity = slot["material_identity"]
    expected = {"document_id": observed["document"]["unique_id"], "element_id": observed["wall"]["unique_id"],
        "material_id": uid, "permanent_material_id": bound["library_identity"]["permanent_object_id"],
        "native_material_element_id": material["element_id"], "material_version_guid": material["version_guid"]}
    if any(identity.get(k) != v for k, v in expected.items()):
        reasons.append("CURRENT_DISPLAY_MATERIAL_PERMANENT_ID_OR_VERSION_MISMATCH")
    quantities = [row for row in observed["nonpaint_material_quantities"]["items"] if row["material"]["unique_id"] == uid]
    layers = [row for row in observed["compound_structure"]["layers"] if row["material"]["unique_id"] == uid]
    need(len(quantities) == len(layers) == 1 and quantities[0]["paint"] is False
         and quantities[0]["native_layer_indices"] == [bound["native_layer_index"]]
         and layers[0]["native_index"] == bound["native_layer_index"] and layers[0]["native_layer_id"] == bound["native_layer_id"],
         "CURRENT_DISPLAY_ONE_MATERIAL_PER_NATIVE_LAYER_REQUIRED")
    quantity, layer = quantities[0], layers[0]
    need(quantity["material"] == material and quantity["area"]["si"]["unit"] == "m2" and
         quantity["volume"]["si"]["unit"] == "m3" and layer["width"]["si"]["unit"] == "m",
         "CURRENT_DISPLAY_NATIVE_QUANTITY_IDENTITY_OR_UNIT_MISMATCH")
    widths = [{"native_index": layer["native_index"], "native_layer_id": layer["native_layer_id"], "width": _measurement(layer["width"])}]
    params = slot["effective_parameters"]
    if (slot["source_quantity"] != {"value_lexeme": quantity["volume"]["si"]["lexeme"], "unit": quantity["volume"]["si"]["unit"]}
            or params.get("native_volume") != _measurement(quantity["volume"]) or params.get("native_area") != _measurement(quantity["area"])
            or params.get("layer_widths") != widths or params.get("paint") is not False):
        reasons.append("CURRENT_DISPLAY_FROZEN_NATIVE_QUANTITY_OR_DIMENSION_MISMATCH")
    decision = dimension_consumer.evaluate_material_dimension(library_identity=bound["library_identity"],
        canonical_slot_id=bound["canonical_slot_id"], component_instance_id=config["component_instance_id"],
        slot_instance_id=bound["current_slot_instance_id"], actual_thickness={"value_lexeme": layer["width"]["si"]["lexeme"], "unit": "m"},
        registered_input=registered)
    if decision.get("status") != "match" or decision.get("dimension_eligible") is not True:
        reasons.append(decision.get("reason_code") or "CURRENT_DISPLAY_REGISTERED_DIMENSION_UNAVAILABLE")
    return reasons, decision


def project_current_frozen_five_views(*, freeze_read, capture, config, registered_dimensions, component_consumer, dimension_consumer,
                                    eight_agent_consumer=None):
    """Pure join. Values/endpoints come only from the original saved owner packet."""
    if type(config) is dict and config.get("schema_version") == EIGHT_CONFIG_SCHEMA:
        return project_eight_agent_frozen_five_views(owner_read=freeze_read, capture=capture, config=config,
            registered_dimensions=registered_dimensions, owner_consumer=eight_agent_consumer, dimension_consumer=dimension_consumer)
    validate_config(config)
    component_consumer.validate_saved_freeze_read(freeze_read)
    actual = freeze_read["actual_inputs"]
    need({k: freeze_read[k] for k in config["freeze_binding"]} == config["freeze_binding"]
         and {k: actual[k] for k in SCOPE_KEYS} == config["scope"], "CURRENT_DISPLAY_EXACT_FREEZE_SCOPE_MISMATCH")
    numeric = freeze_read.get("numeric_projection")
    need(type(numeric) is dict and numeric.get("qualified_projection_scope") == QUALIFIED_SCOPE
         and numeric.get("projection_sha256") == config["numeric_projection_sha256"]
         and _object_hash({k: v for k, v in numeric.items() if k != "projection_sha256"}) == numeric["projection_sha256"],
         "CURRENT_DISPLAY_OWNER_QUALIFIED_PROJECTION_REQUIRED")
    need(freeze_read.get("component") == numeric.get("component"), "CURRENT_DISPLAY_OWNER_COMPONENT_PROJECTION_MISMATCH")
    need(type(registered_dimensions) is dict and set(registered_dimensions) == set(SLOT_ROLES),
         "CURRENT_DISPLAY_FOUR_DIMENSION_DOCUMENTS_REQUIRED")
    observed, bound, whole, exterior = _capture_values(capture, config, actual)
    slots, decisions, invalid = {row["role"]: row for row in actual["slots"]}, {}, {}
    for role in SLOT_ROLES:
        reasons, decision = _slot_values(slots[role], bound[role], observed, config, registered_dimensions[role], dimension_consumer)
        decisions[role], invalid[role] = decision, reasons
    slot_numbers = {role: component_consumer.project_owner_slot(freeze_read, slots[role]) for role in SLOT_ROLES}
    for role, row in slot_numbers.items():
        if row.get("status") != "eligible_complete":
            invalid[role] = invalid[role] + row.get("reasons", []) + ["CURRENT_DISPLAY_EXACT_OWNER_SLOT_UNAVAILABLE"]
    panels = []
    for role in ROLES:
        slot = slots.get(role)
        numeric_row = component_consumer.project_owner_component(freeze_read) if role == "COMPONENT" else slot_numbers[role]
        reasons = ["CURRENT_DISPLAY_DEPENDENT_SLOT_NOT_MATCHED:" + name for name in SLOT_ROLES if invalid[name]] if role == "COMPONENT" else invalid[role]
        if reasons:
            numeric_row = component_consumer.unavailable_numeric(reasons)
        triangles = copy.deepcopy(whole if role == "COMPONENT" else exterior)
        for row in triangles:
            row["display_color"] = numeric_row["color"]
        panels.append({"role": role, **numeric_row, "freeze_id": freeze_read["freeze_id"], "input_sha256": freeze_read["input_sha256"],
            "frozen_input": copy.deepcopy(slot), "dimension_binding": copy.deepcopy(decisions.get(role)),
            "geometry_status": "current_R13_capture", "geometry_scope": "complete_current_wall_solid" if role == "COMPONENT" else
                "same_current_exterior_geometry_representative_copy_not_native_per_layer_solid",
            "geometry_pin": copy.deepcopy(config["sources"]["capture"]),
            "geometry_pointer": "/observation/whole_wall_geometry" if role == "COMPONENT" else "/observation/exterior_preview_geometry",
            "triangles": triangles,
            "geometry_current_capture_rebound": True, "face_impact_allocation_performed": False})
    return {"schema_version": "mas-current-capture-frozen-five-views/1.0-source", "status": "source_projection_only",
        "fixture_only": freeze_read["fixture_only"], "view_order": list(ROLES), "panels": panels,
        **copy.deepcopy(config["freeze_binding"]), "observed_at_utc": actual["observed_at_utc"], "actual_inputs": copy.deepcopy(actual),
        "owner_acceptance": copy.deepcopy(freeze_read["owner_acceptance"]), "owner_component": copy.deepcopy(freeze_read.get("component")),
        "owner_result_references": copy.deepcopy(freeze_read.get("result_references")), "native_observation": copy.deepcopy(observed),
        "capture_snapshot_identity": copy.deepcopy(capture["snapshot_identity"]), "geometry_source": copy.deepcopy(config["sources"]["capture"]),
        "unit": "kgCO2eq", "study_period_years": "50", "palette": list(PALETTE), "grey": GREY,
        "secondary_data_package_values_used": False, "partial_sum_performed": False, "new_scientific_result_issued": False,
        "effects": copy.deepcopy(component_consumer.EFFECTS)}


def _dimension_module(raw, path, thickness):
    module = types.ModuleType("mas_current_display_dimension")
    module.__file__ = str(path)
    original_import = builtins.__import__
    def exact_import(name, globals=None, locals=None, fromlist=(), level=0):
        if name == "thickness_applicability" and level == 0:
            return thickness
        return original_import(name, globals, locals, fromlist, level)
    module.__dict__["__builtins__"] = {**vars(builtins), "__import__": exact_import}
    exec(compile(raw, str(path), "exec"), module.__dict__)
    return module


@contextmanager
def retained_plan(config):
    """Original retained-FD guard, explicit Source pins; no Store or directory scan."""
    if type(config) is dict and config.get("schema_version") == EIGHT_CONFIG_SCHEMA:
        with retained_eight_agent_plan(config) as value:
            yield value
        return
    validate_config(config)
    source = Path(os.path.abspath(__file__))
    tail = tuple(SOURCE_RELATIVE.split("/"))
    need(tuple(source.parts[-len(tail):]) == tail, "CURRENT_DISPLAY_FIXED_SOURCE_ORIGIN")
    workspace = source.parents[len(tail)-1]
    with ExitStack() as held:
        held.enter_context(retained(source, config["consumer_source_pin"]))
        raw, loaded = {}, {}
        refs = {name: ref for name, ref in config["sources"].items() if name != "registered_dimensions"}
        refs.update({"dimension_" + role: ref for role, ref in config["sources"]["registered_dimensions"].items() if ref is not None})
        for name, ref in refs.items():
            path = workspace / ref["relative_path"]
            raw[name] = held.enter_context(retained(path, ref))
            if not name.endswith("_source"):
                loaded[name] = _json(raw[name])
        for name in ("component_view_source", "thickness_source", "layout_source"):
            loaded[name] = _module(raw[name], workspace / refs[name]["relative_path"], "mas_current_display_" + name)
        loaded["dimension_source"] = _dimension_module(raw["dimension_source"], workspace / refs["dimension_source"]["relative_path"], loaded["thickness_source"])
        dimensions = {role: loaded.get("dimension_" + role) for role in SLOT_ROLES}
        packet = project_current_frozen_five_views(freeze_read=loaded["freeze_read"], capture=loaded["capture"], config=config,
            registered_dimensions=dimensions, component_consumer=loaded["component_view_source"], dimension_consumer=loaded["dimension_source"])
        yield packet, loaded["layout_source"].preview_layout(packet)


def _native_state(doc, wall, Document):
    version = Document.GetDocumentVersion(doc)
    try:
        return {"document_version_guid": str(version.VersionGUID), "document_number_of_saves": int(version.NumberOfSaves),
            "project_information_version_guid": str(doc.ProjectInformation.VersionGuid), "wall_version_guid": str(wall.VersionGuid),
            "wall_type_version_guid": str(wall.WallType.VersionGuid)}
    finally:
        version.Dispose()


def summary(packet):
    lines = ["OWNER-SAVED PATH B | current complete wall + CORE / EXTF / INSL / INTF",
        "Germany / HOAI LPH 1-3 | 50 years | kgCO2eq", "Freeze: " + packet["freeze_id"],
        "Capture: " + packet["geometry_source"]["sha256"], "Snapshot: " + packet["capture_snapshot_identity"]["snapshot_id"]]
    for row in packet["panels"]:
        lines.append(row["role"] + " | V/L/H=" + " / ".join("unavailable" if row.get(k) is None else row[k] for k in ("V", "L", "H")) + " | " + row["status"])
    lines.extend(["Current complete wall solid; four exterior representative copies, not native per-layer solids",
        "Mismatched slots and whole wall: grey, null, no marker; valid independent slots retained",
        "No partial sum / new result / ENV / ECO / Store / Start B / LLM / model writes / RVT save"])
    return "\n".join(lines)


def need(value, code):
    if not value:
        raise ValueError(code)


def _signature(info):
    return info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_nlink


@contextmanager
def retained(path, pin):
    """Original bytes and one hardlink, held through the final consumer read."""
    path = Path(os.path.abspath(path))
    for item in (path, *path.parents):
        info = os.lstat(item)
        need(not stat.S_ISLNK(info.st_mode) and not (getattr(info, "st_file_attributes", 0) &
             getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0)), "FROZEN_DISPLAY_REPARSE_REFUSED")
    before = os.lstat(path)
    need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1, "FROZEN_DISPLAY_SINGLE_LINK_REQUIRED")
    with path.open("rb") as held:
        first, raw = os.fstat(held.fileno()), held.read()
        need(_signature(first) == _signature(before) and len(raw) == pin["bytes"] and
             hashlib.sha256(raw).hexdigest() == pin["sha256"], "FROZEN_DISPLAY_ORIGINAL_BYTE_PIN")
        def guard():
            handle, current = os.fstat(held.fileno()), os.lstat(path)
            need(_signature(first) == _signature(handle) == _signature(current) and
                 first.st_ctime_ns == handle.st_ctime_ns and before.st_ctime_ns == current.st_ctime_ns,
                 "FROZEN_DISPLAY_RETAINED_FILE_CHANGED")
        guard()
        yield raw
        guard()


def _json(raw):
    def pairs(items):
        value = {}
        for key, item in items:
            need(key not in value, "FROZEN_DISPLAY_DUPLICATE_JSON_KEY")
            value[key] = item
        return value
    def nonfinite(_):
        raise ValueError("FROZEN_DISPLAY_NONFINITE_JSON")
    return json.loads(raw.decode("utf-8"), object_pairs_hook=pairs, parse_constant=nonfinite)


def _object_hash(value):
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True,
        separators=(",", ":"), allow_nan=False).encode("utf-8")).hexdigest()


def _module(raw, path, name):
    module = types.ModuleType(name)
    module.__file__ = str(path)
    exec(compile(raw, str(path), "exec"), module.__dict__)
    return module


def legend_presentation(row):
    """Layout-only legend; a degenerate owner range has no numeric ratio."""
    domain, marker = row.get("range"), row.get("marker") or {}
    degenerate = domain is not None and marker.get("layout_anchor") == "degenerate_point_center"
    return {"swatches": [GREY] if domain is None else [] if degenerate else list(PALETTE),
            "degenerate_point": degenerate, "point_color": GREY if degenerate else None,
            "normalized_position": None if degenerate else marker.get("position_ratio")}


def in_dynamo(*, enabled=False, config=None):
    """New Manual-only Source; no implicit authorization and no security click."""
    if enabled is not True:
        return [[], "NOT_STARTED: this new Source has no Host validation", {"status": "NOT_STARTED",
            "Host_called": False, "model_writes": 0, "RVT_saved": False}]
    owned = []
    try:
        with retained_plan(config) as (packet, layout):
            import clr
            clr.AddReference("RevitAPI")
            clr.AddReference("RevitServices")
            from Autodesk.Revit.DB import Document, Wall
            from RevitServices.Persistence import DocumentManager
            doc = DocumentManager.Instance.CurrentDBDocument
            native = packet["native_observation"]
            need(doc is not None and str(doc.ProjectInformation.UniqueId) == native["document"]["unique_id"] and
                 str(doc.Application.VersionNumber) == "2026" and not doc.IsModifiable,
                 "CURRENT_DISPLAY_EXACT_ACTIVE_REVIT_PROJECT")
            wall = doc.GetElement(native["wall"]["unique_id"])
            need(wall is not None and isinstance(wall, Wall) and int(wall.Id.Value) == native["wall"]["element_id"],
                 "CURRENT_DISPLAY_EXACT_ACTIVE_WALL")
            need(_native_state(doc, wall, Document) == native["state_after"]["state"] and
                 bool(doc.IsModified) == native["state_after"]["is_modified"] and
                 bool(doc.IsModifiable) == native["state_after"]["is_modifiable"],
                 "CURRENT_DISPLAY_NATIVE_WALL_CHANGED_SINCE_CAPTURE")
            clr.AddReference("ProtoGeometry")
            clr.AddReference("DSCoreNodes")
            clr.AddReference("GeometryColor")
            from System import Array
            from Autodesk.DesignScript.Geometry import Point, Surface
            from DSCore import Color
            from Modifiers import GeometryColor
            def keep(value):
                owned.append(value)
                return value
            def surface(points, colour, alpha):
                vertices = [keep(Point.ByCoordinates(*point)) for point in points]
                shape = keep(Surface.ByPerimeterPoints(Array[Point](vertices)))
                rgb = [int(colour[index:index+2], 16) for index in (1, 3, 5)]
                return keep(GeometryColor.ByGeometryColor(shape, keep(Color.ByARGB(alpha, *rgb))))
            preview, output_panels, markers = [], [], 0
            for row, placement in zip(packet["panels"], layout["panels"]):
                offset, xyz = placement["preview_offset_native"], []
                for triangle in row["triangles"]:
                    points = [[float(value)+offset[axis] for axis, value in enumerate(point)]
                              for point in triangle["points_native_lexemes"]]
                    xyz.extend(points)
                    preview.append(surface(points, row["color"], 160))
                if xyz:
                    x, y, z = [min(point[axis] for point in xyz) for axis in range(3)]
                    width, height = layout["span"], layout["span"]*.035
                    z -= layout["span"]*.13
                    domain = row.get("range")
                    legend = legend_presentation(row)
                    samples = legend["swatches"]
                    for index, colour in enumerate(samples):
                        left, right = x+width*index/len(samples), x+width*(index+1)/len(samples)
                        preview.append(surface([[left,y,z],[right,y,z],[right,y,z+height],[left,y,z+height]], colour, 255))
                    if legend["degenerate_point"]:
                        # Center is only a layout anchor, never a 50% position.
                        cx, cz, radius = x+width*.5, z+height*.5, layout["span"]*.008
                        preview.append(surface([[cx-radius,y,cz],[cx,y,cz+radius],
                                                [cx+radius,y,cz],[cx,y,cz-radius]], GREY, 255))
                    marker = row.get("marker")
                    if domain is not None and type(marker) is dict and marker.get("shape") == "solid_triangle":
                        ratio = marker.get("position_ratio", domain.get("position_ratio"))
                        point = .5 if marker.get("layout_anchor") == "degenerate_point_center" else \
                            int(ratio["numerator"])/int(ratio["denominator"]) if ratio else None
                        if point is not None and 0 <= point <= 1:
                            mx, size = x+width*point, layout["span"]*.027
                            preview.append(surface([[mx,y,z+height],[mx-size,y,z+height+size*1.6],
                                                    [mx+size,y,z+height+size*1.6]], "#20252b", 255))
                            markers += 1
                output_panels.append({"role":row["role"], "value_lexeme":row["value_lexeme"],
                    "L":row["L"], "H":row["H"], "color":row["color"], "triangle_count":len(row["triangles"]),
                    "preview_offset_native":offset, "geometry_status":row["geometry_status"]})
            return [preview, summary(packet), {"status":"CURRENT_CAPTURE_FROZEN_PREVIEW_CREATED",
                "freeze_id":packet["freeze_id"], "input_sha256":packet["input_sha256"],
                "saved_record_sha256":packet["saved_record_sha256"], "view_count":5, "panels":output_panels,
                "layout":layout, "value_marker_count":markers, "source_projection":packet,
                "current_wall_identity_revalidated":True, "Host_called":True,
                "model_writes":0, "RVT_saved":False, "ENV_called":False, "ECO_called":False,
                "Store_called":False, "Start_B_started":False, "LLM_called":False,
                "formal_search_enabled":False, "scientific_admission_created":False}]
    except Exception as failure:
        for value in reversed(owned):
            try:
                value.Dispose()
            except Exception:
                pass
        return [[], "Current frozen display unavailable: " + str(failure), {"status":"unavailable",
            "reason":str(failure), "clear_stale_heatmap":True, "Host_validation":"pending"}]


EIGHT_CONFIG_SCHEMA = "mas-current-capture-frozen-five-views-config/1.1-source"
EIGHT_OWNER_SCHEMA = "mas-eight-agent-frozen-five-view-read/1.0-source"
# Exact new Owner projection Source ref is supplied by the Source authoring step.
EIGHT_OWNER_SOURCE = {'relative_path': '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/mas/eight_agent_runtime_r1/five_view_read.py', 'bytes': 10829, 'sha256': 'f4aa8486ea546a5965cb3e667aa79ff7face6354342e2efa92d89ea997a1f1e1'}


def _validate_eight_config(config):
    keys = (CONFIG_KEYS - {"numeric_projection_sha256"}) | {"owner_projection_sha256"}
    need(set(config) == keys, "EIGHT_DISPLAY_CONFIG_FIELDS")
    binding, scope = config["freeze_binding"], config["scope"]
    need(type(binding) is dict and set(binding) == {"freeze_id", "input_sha256", "saved_record_sha256"}
         and all(type(v) is str and re.fullmatch("[a-f0-9]{64}", v) for v in binding.values())
         and binding["freeze_id"] == binding["input_sha256"], "EIGHT_DISPLAY_FREEZE_BINDING_REQUIRED")
    need(type(scope) is dict and set(scope) == set(SCOPE_KEYS) and all(type(v) is str and v for v in scope.values())
         and scope["mode_id"] == "material_mode" and scope["path_id"] == "Path_B", "EIGHT_DISPLAY_SCOPE_REQUIRED")
    need(type(config["component_instance_id"]) is str and config["component_instance_id"]
         and type(config["owner_projection_sha256"]) is str and re.fullmatch("[a-f0-9]{64}", config["owner_projection_sha256"])
         and type(config["capture_snapshot_identity"]) is dict, "EIGHT_DISPLAY_BINDING_PENDING")
    need(type(config["slot_library_identities"]) is dict and set(config["slot_library_identities"]) == set(SLOT_ROLES),
         "EIGHT_DISPLAY_LIBRARY_IDENTITIES_REQUIRED")
    sources = config["sources"]
    fixed = {k: v for k, v in FIXED_SOURCES.items() if k != "component_view_source"}
    fixed["eight_agent_view_source"] = EIGHT_OWNER_SOURCE
    need(type(sources) is dict and set(sources) == set(fixed) | {"freeze_read", "capture", "registered_dimensions"},
         "EIGHT_DISPLAY_EXACT_SOURCES_REQUIRED")
    for name, expected in fixed.items():
        need(_ref(sources[name]) == expected, "EIGHT_DISPLAY_FIXED_SOURCE_PIN_MISMATCH")
    owner, capture = _ref(sources["freeze_read"]), _ref(sources["capture"])
    need(owner["relative_path"].startswith(RUNTIME + "mas/eight_agent_runtime_r1/publications/")
         and owner["relative_path"].endswith(".json"), "EIGHT_DISPLAY_OWNER_PUBLICATION_ORIGIN")
    need(capture["relative_path"].startswith(CAPTURE_DIRECTORY) and capture["relative_path"].endswith(".json")
         and "/" not in capture["relative_path"][len(CAPTURE_DIRECTORY):], "CURRENT_DISPLAY_R13_CAPTURE_ORIGIN")
    dimensions = sources["registered_dimensions"]
    need(type(dimensions) is dict and set(dimensions) == set(SLOT_ROLES), "CURRENT_DISPLAY_EXACT_DIMENSION_INPUTS_REQUIRED")
    for value in dimensions.values():
        if value is not None:
            item = _ref(value)
            need((item["relative_path"].startswith(RUNTIME) or item["relative_path"].startswith(
                "authority/construction_release_projections/material_mode/")) and item["relative_path"].endswith(".json"),
                "CURRENT_DISPLAY_REGISTERED_DIMENSION_SOURCE_ORIGIN")
    need(_ref(config["consumer_source_pin"])["relative_path"] == SOURCE_RELATIVE, "CURRENT_DISPLAY_SOURCE_ORIGIN")
    return config


def _eight_capture_values(capture, config, owner):
    need(type(capture) is dict and capture.get("schema_version") == "mas-bound-wall-native-capture/1.0-source"
         and capture.get("status") == "OBSERVED_NOT_ADMITTED", "CURRENT_DISPLAY_NATIVE_CAPTURE_REQUIRED")
    observed, identity = capture["observation"], capture["snapshot_identity"]
    semantic = copy.deepcopy(observed)
    semantic.pop("observed_at_utc", None)
    digest = _object_hash(observed)
    need(identity == config["capture_snapshot_identity"] == owner["snapshot_identity"]
         and identity.get("kind") == "new_bound_wall_native_observation"
         and identity.get("observation_payload_sha256") == digest
         and identity.get("semantic_observation_sha256") == _object_hash(semantic)
         and identity.get("snapshot_id") == "bound-wall-observation-sha256:" + digest
         and identity.get("full_model_snapshot") is False and identity.get("saved_rvt_bytes_hash") is None
         and owner["capture_ref"] == {key: config["sources"]["capture"][key] for key in ("bytes", "sha256")},
         "EIGHT_DISPLAY_FROZEN_CAPTURE_BINDING_MISMATCH")
    effects = capture.get("effects", {})
    need(all(effects.get(k) is False for k in ("RVT_saved", "Store_called", "ENV_called", "ECO_called", "StartB_called",
         "Agent_called", "LLM_called", "old_quantity_reused")) and type(effects.get("model_writes")) is int
         and effects["model_writes"] == 0 and observed["state_before"] == observed["state_after"]
         and observed["state_after"]["is_modifiable"] is False and observed["host"]["application_version"] == "2026",
         "CURRENT_DISPLAY_READ_ONLY_CAPTURE_REQUIRED")
    instance = owner["instance_refs"][0]
    native = instance["identity_binding"]
    need(instance["instance_id"] == config["component_instance_id"] == observed["wall"]["unique_id"]
         and native["element_unique_id"] == instance["instance_id"]
         and native["document_id"] == observed["document"]["unique_id"]
         and native["version_id"] == observed["wall"]["version_guid"]
         and owner["observed_component_scope_id"] == observed["native_association"]["observed_component_scope_id"],
         "EIGHT_DISPLAY_NATIVE_INSTANCE_VERSION_MISMATCH")
    rows = observed["slot_bindings"]
    need(tuple(row.get("role") for row in rows) == CAPTURE_ORDER
         and len({r["material"]["unique_id"] for r in rows}) == 4
         and len({r["current_slot_instance_id"] for r in rows}) == 4, "CURRENT_DISPLAY_FOUR_DISTINCT_BOUND_MATERIALS_REQUIRED")
    return observed, {r["role"]: r for r in rows}, _triangles(observed["whole_wall_geometry"],
        "wall.get_Geometry(Fine).Solid.Faces.Triangulate"), _triangles(observed["exterior_preview_geometry"],
        "HostObjectUtils.GetSideFaces(Exterior).Face.Triangulate")


def _eight_slot_values(slot, bound, observed, config, registered, dimension_consumer):
    reasons = []
    if (slot.get("current_slot_instance_id") != bound["current_slot_instance_id"]
            or slot.get("slot_instance_id") != bound["current_slot_instance_id"]
            or slot.get("canonical_slot_id") != bound["canonical_slot_id"]
            or slot.get("library_identity") != bound["library_identity"]
            or config["slot_library_identities"][slot["role"]] != bound["library_identity"]
            or slot.get("material") != bound["material"]
            or slot.get("native_material_unique_id") != bound["material"]["unique_id"]):
        reasons.append("CURRENT_DISPLAY_SLOT_OR_LIBRARY_VERSION_MISMATCH")
    q = [r for r in observed["nonpaint_material_quantities"]["items"] if r["material"]["unique_id"] == bound["material"]["unique_id"]]
    layers = [r for r in observed["compound_structure"]["layers"] if r["material"]["unique_id"] == bound["material"]["unique_id"]]
    need(len(q) == len(layers) == 1 and q[0]["paint"] is False
         and q[0]["native_layer_indices"] == [bound["native_layer_index"]], "CURRENT_DISPLAY_ONE_MATERIAL_PER_NATIVE_LAYER_REQUIRED")
    layer = layers[0]
    expected = {"area_m2_lexeme": q[0]["area"]["si"]["lexeme"], "volume_m3_lexeme": q[0]["volume"]["si"]["lexeme"],
        "thickness_m_lexeme": layer["width"]["si"]["lexeme"]}
    if (slot.get("project_quantity") != expected or slot.get("native_layer_index") != layer["native_index"]
            or slot.get("native_layer_id") != layer["native_layer_id"]):
        reasons.append("CURRENT_DISPLAY_FROZEN_NATIVE_QUANTITY_OR_DIMENSION_MISMATCH")
    decision = dimension_consumer.evaluate_material_dimension(library_identity=bound["library_identity"],
        canonical_slot_id=bound["canonical_slot_id"], component_instance_id=config["component_instance_id"],
        slot_instance_id=bound["current_slot_instance_id"], actual_thickness={"value_lexeme": expected["thickness_m_lexeme"], "unit": "m"},
        registered_input=registered)
    if decision.get("status") != "match" or decision.get("dimension_eligible") is not True:
        reasons.append(decision.get("reason_code") or "CURRENT_DISPLAY_REGISTERED_DIMENSION_UNAVAILABLE")
    return reasons, decision


def _eight_numeric(value):
    if type(value) is not dict or value.get("status") != "available":
        return _eight_unavailable(["ORIGINAL_OWNER_COMPLETE_SCOPED_RANGE_UNAVAILABLE"])
    from decimal import Decimal
    need(all(type(value.get(k)) is str and Decimal(value[k]).is_finite() for k in ("V", "L", "H"))
         and Decimal(value["L"]) <= Decimal(value["H"]), "EIGHT_DISPLAY_OWNER_RANGE_VALUES")
    domain, marker = value.get("range"), value.get("marker")
    need(type(domain) is dict and domain.get("low_lexeme") == value["L"] and domain.get("high_lexeme") == value["H"]
         and domain.get("value_lexeme") == value["V"] and domain.get("palette") == list(PALETTE)
         and domain.get("rounded_before_mapping") is False and domain.get("clamped") is False
         and domain.get("color") == value.get("color") and marker == domain.get("marker"),
         "EIGHT_DISPLAY_ORIGINAL_OWNER_RANGE_REQUIRED")
    lower, current, upper = (Decimal(value[k]) for k in ("L", "V", "H"))
    if marker is None:
        need(domain.get("status") == "out_of_range" and value.get("color") == GREY
             and ((domain.get("outside") == "below" and current < lower)
                  or (domain.get("outside") == "above" and current > upper)),
             "EIGHT_DISPLAY_ORIGINAL_OWNER_RANGE_REQUIRED")
    else:
        need(type(marker) is dict and marker.get("shape") == "solid_triangle" and domain.get("outside") is None
             and (lower <= current <= upper or (lower == upper and value.get("color") == GREY
                  and domain.get("status") in ("equal_range", "single_candidate"))),
             "EIGHT_DISPLAY_ORIGINAL_OWNER_RANGE_REQUIRED")
    return {"status": "available_owner_representation", **{k: copy.deepcopy(value[k]) for k in ("V", "L", "H", "range", "marker", "color")},
        "outside": copy.deepcopy(domain.get("outside")),
        "value_lexeme": value["V"], "display_value": value["V"], "unit": "kgCO2eq", "study_period_years": "50", "reasons": [],
        "source_reference": copy.deepcopy(value.get("source_reference")), "current_result_ref": copy.deepcopy(value.get("current_result_ref"))}


def _eight_unavailable(reasons):
    return {"status": "unavailable", "V": None, "L": None, "H": None, "value_lexeme": None, "display_value": None,
        "color": GREY, "range": None, "marker": None, "unit": "kgCO2eq", "study_period_years": "50", "reasons": list(reasons)}


def project_eight_agent_frozen_five_views(*, owner_read, capture, config, registered_dimensions, owner_consumer, dimension_consumer):
    """Actual eight-agent DTO; never an alias to the old saved-freeze schema."""
    _validate_eight_config(config)
    need(owner_consumer is not None, "EIGHT_DISPLAY_OWNER_CONSUMER_REQUIRED")
    owner = owner_consumer.validate_frozen_five_views(owner_read)
    ref = owner["freeze_ref"]
    binding = {"freeze_id": ref["freeze_id"], "input_sha256": ref["sha256"], "saved_record_sha256": ref["record_sha256"]}
    need(binding == config["freeze_binding"] and owner["scope"] == config["scope"]
         and owner["projection_sha256"] == config["owner_projection_sha256"], "EIGHT_DISPLAY_EXACT_FREEZE_SCOPE_MISMATCH")
    need(type(registered_dimensions) is dict and set(registered_dimensions) == set(SLOT_ROLES),
         "CURRENT_DISPLAY_FOUR_DIMENSION_DOCUMENTS_REQUIRED")
    observed, bound, whole, exterior = _eight_capture_values(capture, config, owner)
    slots = {s["role"]: s for s in owner["slots"]}
    invalid, decisions, numbers = {}, {}, {}
    for role in SLOT_ROLES:
        invalid[role], decisions[role] = _eight_slot_values(slots[role], bound[role], observed, config,
            registered_dimensions[role], dimension_consumer)
        numbers[role] = _eight_numeric(owner["slot_views"].get(role))
        if numbers[role]["status"] == "unavailable":
            invalid[role].extend(numbers[role]["reasons"])
    panels = []
    for role in ROLES:
        reasons = ["CURRENT_DISPLAY_DEPENDENT_SLOT_NOT_MATCHED:" + r for r in SLOT_ROLES if invalid[r]] if role == "COMPONENT" else invalid[role]
        number = _eight_numeric(owner.get("component_view")) if role == "COMPONENT" else numbers[role]
        if reasons:
            number = _eight_unavailable(reasons)
        triangles = copy.deepcopy(whole if role == "COMPONENT" else exterior)
        for row in triangles:
            row["display_color"] = number["color"]
        panels.append({"role": role, **number, **copy.deepcopy(binding), "frozen_input": copy.deepcopy(slots.get(role)),
            "dimension_binding": copy.deepcopy(decisions.get(role)), "triangles": triangles,
            "geometry_status": "current_R13_capture", "geometry_scope": "complete_current_wall_solid" if role == "COMPONENT" else
                "same_current_exterior_geometry_representative_copy_not_native_per_layer_solid",
            "geometry_pin": copy.deepcopy(config["sources"]["capture"]), "geometry_pointer": "/observation/whole_wall_geometry" if role == "COMPONENT" else
                "/observation/exterior_preview_geometry", "face_impact_allocation_performed": False})
    return {"schema_version": "mas-current-capture-frozen-five-views/1.1-source", "status": "source_projection_only",
        "fixture_only": owner["fixture_only"], "view_order": list(ROLES), "panels": panels, **binding,
        "observed_at_utc": observed["observed_at_utc"], "native_observation": copy.deepcopy(observed),
        "capture_snapshot_identity": copy.deepcopy(capture["snapshot_identity"]), "geometry_source": copy.deepcopy(config["sources"]["capture"]),
        "original_input_schema": owner["input_schema_version"], "frozen_input_projection": {"scope": copy.deepcopy(owner["scope"]),
            "slots": copy.deepcopy(owner["slots"]), "source_pointers": copy.deepcopy(owner["frozen_source_pointers"])},
        "original_owner_display_reference": copy.deepcopy(owner["whole_display_ref"]),
        "owner_projection_source": copy.deepcopy(config["sources"]["freeze_read"]),
        "representation_only": True, "scientific_whole_result": False, "new_scientific_result_issued": False,
        "partial_sum_performed": False, "secondary_data_package_values_used": False,
        "effects": {"Store_written": False, "ENV_called": False, "ECO_called": False, "Host_called": False}}


@contextmanager
def retained_eight_agent_plan(config):
    _validate_eight_config(config)
    source = Path(os.path.abspath(__file__))
    tail = tuple(SOURCE_RELATIVE.split("/"))
    need(tuple(source.parts[-len(tail):]) == tail, "CURRENT_DISPLAY_FIXED_SOURCE_ORIGIN")
    workspace = source.parents[len(tail)-1]
    with ExitStack() as held:
        held.enter_context(retained(source, config["consumer_source_pin"]))
        refs = {k: v for k, v in config["sources"].items() if k != "registered_dimensions"}
        refs.update({"dimension_" + k: v for k, v in config["sources"]["registered_dimensions"].items() if v is not None})
        raw, loaded = {}, {}
        for name, item in refs.items():
            path = workspace / item["relative_path"]
            raw[name] = held.enter_context(retained(path, item))
            if not name.endswith("_source"):
                loaded[name] = _json(raw[name])
        for name in ("eight_agent_view_source", "thickness_source", "layout_source"):
            loaded[name] = _module(raw[name], workspace / refs[name]["relative_path"], "mas_eight_display_" + name)
        loaded["dimension_source"] = _dimension_module(raw["dimension_source"], workspace / refs["dimension_source"]["relative_path"], loaded["thickness_source"])
        packet = project_eight_agent_frozen_five_views(owner_read=loaded["freeze_read"], capture=loaded["capture"], config=config,
            registered_dimensions={r: loaded.get("dimension_" + r) for r in SLOT_ROLES},
            owner_consumer=loaded["eight_agent_view_source"], dimension_consumer=loaded["dimension_source"])
        yield packet, loaded["layout_source"].preview_layout(packet)
