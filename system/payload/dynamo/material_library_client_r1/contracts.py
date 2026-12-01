"""Selected-wall engineering client contracts. No Host, Store or assessment.

Only the private stdio bridge constructs a normal catalog from retained
common_base_read_r2 views. A catalog is a view of an admitted package, never an
admission supplied by a Dynamo caller. Native observations remain separate.
"""
import copy
import hashlib
import json
import math
import re
import uuid

CATALOG = "mas-revit-admitted-common-material-catalog/1.0-source"
CONTENT = "mas-revit-admitted-common-material-content/1.0-source"
ASSOCIATION = "mas-observed-wall-association/1.0-source"
BRIDGE = "mas-revit-common-material-stdio/1.0-source"
ORDER = ("EXTF", "INSL", "CORE", "INTF")
SLOTS = {"CORE": "external_wall_core_structure", "EXTF": "external_wall_exterior_finish",
         "INSL": "external_wall_insulation", "INTF": "external_wall_interior_finish"}
FUNCTIONS = {"EXTF": "Finish1", "INSL": "ThermalAirLayer", "CORE": "Structure", "INTF": "Finish2"}
CONSUMER_USE = {"workflow_path": "Path_A", "task_id": "REVIT_MATERIAL_BINDING",
    "scenario_id": "local_selected_wall_engineering_reference_import",
    "use_scope_id": "material_mode_common_base_reference_binding"}
DESIGN_BASIS = "project_comparison_design_not_library_product_assertion"
NO_EFFECTS = {"model_writes": 0, "RVT_saved": False, "Store_called": False,
              "ENV_called": False, "ECO_called": False, "StartB_called": False,
              "Agent_called": False, "LLM_called": False}


class ClientError(ValueError):
    def __init__(self, reason, *, effects=None):
        super().__init__(reason)
        self.reason = reason
        self.effects = effects


def need(condition, reason):
    if not condition:
        raise ClientError(reason)


def canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True,
        separators=(",", ":"), allow_nan=False).encode("utf-8")


def digest(value):
    return hashlib.sha256(canonical(value)).hexdigest()


def strict(raw):
    def pairs(items):
        result = {}
        for key, value in items:
            need(key not in result, "CLIENT_DUPLICATE_JSON_KEY")
            result[key] = value
        return result
    value = json.loads(raw.decode("utf-8"), object_pairs_hook=pairs,
        parse_constant=lambda _: (_ for _ in ()).throw(ClientError("CLIENT_NONFINITE_JSON")))
    canonical(value)
    return value


def exact_pin(value):
    need(type(value) is dict and set(value) == {"relative_path", "bytes", "sha256"}, "CLIENT_EXACT_LOCAL_PIN_REQUIRED")
    name = value["relative_path"]
    need(type(name) is str and name and not name.startswith("/") and ":" not in name
         and "\\" not in name and all(part not in ("", ".", "..") for part in name.split("/")), "CLIENT_LOCAL_RELATIVE_PIN_REQUIRED")
    need(type(value["bytes"]) is int and value["bytes"] > 0 and type(value["sha256"]) is str
         and re.fullmatch(r"[0-9a-f]{64}", value["sha256"]), "CLIENT_ORIGINAL_PIN_REQUIRED")
    return value


def native_uid(value):
    need(type(value) is str and re.fullmatch(r"[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}-[0-9a-f]{8}", value), "CLIENT_ACTUAL_NATIVE_UID_REQUIRED")
    return value


def target_of(before):
    need(before.get("wall_kind") == "Basic" and before.get("is_read_only") is False
         and before.get("is_modifiable") is False, "CLIENT_SELECTED_EDITABLE_BASIC_WALL_REQUIRED")
    return {"document_unique_id": native_uid(before["document"]["unique_id"]),
            "wall_unique_id": native_uid(before["wall"]["unique_id"])}


def observed_scope_id(document_uid, wall_uid):
    return "observed-wall-sha256:" + digest({"mode_id": "material_mode",
        "document_unique_id": native_uid(document_uid), "wall_unique_id": native_uid(wall_uid)})


def alias_release_matches(native, retained):
    """Old locator text is metadata; only Root-held identical source bytes join.

    Never dereference native source paths. Original release identity and all
    three original byte/hash pins must agree with the normal common reader.
    """
    if type(native) is not dict or type(retained) is not dict:
        return False
    if any(native.get(key) != retained.get(key) for key in
           ("release_id", "release_version", "producer_domain", "producer_commit")):
        return False
    for key in ("manifest", "member", "source_profile"):
        try:
            exact_pin(native[key])
            exact_pin(retained[key])
        except (ClientError, KeyError, TypeError):
            return False
        if any(native[key][name] != retained[key][name] for name in ("bytes", "sha256")):
            return False
    return True


def unique_pins(rows):
    result = {}
    for row in rows:
        exact_pin(row)
        key = row["relative_path"]
        need(key not in result or result[key] == row, "CLIENT_SOURCE_PATH_PIN_CONFLICT")
        result[key] = copy.deepcopy(row)
    return [result[key] for key in sorted(result)]


def validate_catalog(catalog, *, fixture=False):
    need(type(catalog) is dict and catalog.get("schema_version") == CATALOG, "CLIENT_NORMAL_CATALOG_REQUIRED")
    need(catalog.get("fixture_only") is fixture and catalog.get("status") ==
         ("fixture_catalog_not_admitted" if fixture else "accepted_scoped_source_read"), "CLIENT_UNADMITTED_CATALOG_REFUSED")
    base = catalog["base_binding"]
    need(base["mode_id"] == "material_mode" and base["package_family"] == "material_mode_common_base_source_package"
         and base["producer_domain"] == "construction_options_library" and
         all(type(base[key]) is str and base[key] and base[key] != "latest" for key in
             ("package_id", "package_version", "release_id", "database_version"))
         and re.fullmatch(r"[0-9a-f]{40}", base["producer_commit"]), "CLIENT_EXPLICIT_ADMITTED_MATERIAL_PACKAGE_REQUIRED")
    need(catalog["base_identity_sha256"] == digest(base) and catalog["consumer_use"] == CONSUMER_USE,
         "CLIENT_PACKAGE_HASH_OR_ENGINEERING_READ_USE_MISMATCH")
    namespace = "authority/construction_release_projections/material_mode/" + base["release_id"] + "/"
    need(base["namespace_relative_path"] + "/" == namespace, "CLIENT_EXACT_COMMON_MODE_NAMESPACE_REQUIRED")
    rows = catalog["rows"]
    need(type(rows) is list and rows and len({row["member_record_id"] for row in rows}) == len(rows), "CLIENT_UNIQUE_RETAINED_MEMBERS_REQUIRED")
    tuples = []
    for row in rows:
        role = row["role"]
        identity = row["library_identity"]
        need(role in ORDER and row["canonical_slot_id"] == SLOTS[role] and
             identity["mode_id"] == "material_mode" and identity["permanent_object_id"] == row["member_record_id"]
             and all(type(value) is str and value for value in identity.values()), "CLIENT_MEMBER_PERMANENT_TUPLE_OR_SLOT_MISMATCH")
        tuples.append(canonical(identity))
        need(row["common_base_identity_sha256"] == catalog["base_identity_sha256"], "CLIENT_MEMBER_PACKAGE_VERSION_OR_HASH_MISMATCH")
        for key in ("manifest", "member", "source_profile"):
            pin = exact_pin(row["release_binding"][key])
            need(pin["relative_path"].startswith(namespace), "CLIENT_SOURCE_MUST_BE_HELD_COMMON_PACKAGE_ALIAS")
        need(row["release_binding"]["producer_domain"] == "construction_options_library" and
             re.fullmatch(r"[0-9a-f]{40}", row["release_binding"]["producer_commit"]), "CLIENT_EXACT_ORIGINAL_COL_RELEASE_REQUIRED")
        need(exact_pin(row["common_member_ref"])["relative_path"].startswith(namespace), "CLIENT_COMMON_WRAPPER_MEMBER_REQUIRED")
    need(set(row["role"] for row in rows) == set(ORDER) and len(tuples) == len(set(tuples)), "CLIENT_FOUR_SLOT_CATALOG_OR_TUPLE_CONFLICT")
    for ref in catalog["source_refs"]:
        exact_pin(ref)
    need(catalog["catalog_sha256"] == digest({key: value for key, value in catalog.items() if key != "catalog_sha256"}), "CLIENT_CATALOG_BYTES_HASH_MISMATCH")
    return catalog


def catalog_from_retained(views):
    """Private normal bridge projection; the only normal catalog constructor."""
    need(views, "CLIENT_EMPTY_SCOPED_READ")
    rows, refs, base = [], [], None
    reverse = {value: key for key, value in SLOTS.items()}
    for held in views:
        record = held.receipt()
        need(record["status"] == "accepted_scoped_source_read" and record["fixture_only"] is False
             and record["consumer_use"] == CONSUMER_USE, "CLIENT_NORMAL_RETAINED_COMMON_VIEW_REQUIRED")
        need(base is None or base == record["base_binding"], "CLIENT_MIXED_COMMON_PACKAGE_REFUSED")
        base = copy.deepcopy(record["base_binding"])
        role = reverse.get(record["canonical_slot_id"])
        need(role is not None, "CLIENT_MEMBER_OUTSIDE_FOUR_WALL_SLOTS")
        semantics = record["source_semantics"]
        original_member = strict(held.raws["source_member"])
        original_manifest = strict(held.raws["source_manifest"])
        # construction-static-material-member/1.0 carries the release tuple;
        # its original database version is declared by that exact manifest,
        # not by a member database_version field or the new common wrapper.
        original_database_version = original_manifest["database_version"]
        need(original_member["object_identity"] == record["object_identity"] and
             original_member["release_id"] == original_manifest["release_id"] == semantics["release_id"] and
             original_member["release_subject_id"] == original_manifest["release_subject_id"] and
             original_member["release_subject_version"] == original_manifest["release_subject_version"] and
             type(original_database_version) is str and bool(original_database_version),
             "CLIENT_ORIGINAL_DATABASE_VERSION_OR_TUPLE_MISMATCH")
        # The new wrapper's database/package version is not a replacement for
        # the original reviewed material database version stored in Revit.
        identity = {"mode_id": "material_mode", **record["object_identity"],
                    "database_version": original_database_version}
        release = {key: semantics[key] for key in ("release_id", "release_version", "producer_domain", "producer_commit")}
        release.update({key: copy.deepcopy(held.pins["source_" + key]) for key in ("manifest", "member", "profile")})
        release["source_profile"] = release.pop("profile")
        rows.append({"role": role, "canonical_slot_id": record["canonical_slot_id"],
            "member_record_id": record["member_record_id"], "library_identity": identity,
            "release_binding": release, "common_member_ref": copy.deepcopy(held.pins["member"]),
            "common_base_identity_sha256": record["base_identity_sha256"],
            "common_database_version": record["database_version"],
            "source_semantics": copy.deepcopy(semantics),
            "field_statuses": {key: field["status"] for key, field in record["fields"].items()}})
        refs.extend(held.pins.values())
        refs.extend(record["use_refs"].values())
    result = {"schema_version": CATALOG, "status": "accepted_scoped_source_read", "fixture_only": False,
        "base_binding": base, "base_identity_sha256": digest(base), "consumer_use": copy.deepcopy(CONSUMER_USE),
        "rows": sorted(rows, key=lambda row: (ORDER.index(row["role"]), row["member_record_id"])),
        "source_refs": unique_pins(refs), "scientific_admission_created": False,
        "effects": dict(NO_EFFECTS)}
    result["catalog_sha256"] = digest(result)
    return validate_catalog(result)


def actual_widths(before):
    layers = before["compound_structure"]["layers"]
    need(len(layers) == 4, "CLIENT_ACTUAL_FOUR_COMPOUND_LAYERS_REQUIRED")
    result = {}
    for index, role in enumerate(ORDER):
        width = layers[index]["width"]
        need(width["status"] == "available" and width["si"]["unit"] == "m", "CLIENT_ACTUAL_NATIVE_LAYER_WIDTH_REQUIRED")
        result[role] = width["si"]["lexeme"]
    return result


def build_plan(catalog, before, selections, widths, *, operation, fixture=False):
    validate_catalog(catalog, fixture=fixture)
    target = target_of(before)
    need(operation in ("bind_current_layers", "import_material_selection", "observe_current_layers"), "CLIENT_EXPLICIT_ENGINEERING_OPERATION_REQUIRED")
    need(type(selections) is dict and set(selections) == set(widths) == set(ORDER), "CLIENT_EXPLICIT_FOUR_SLOT_SELECTION_REQUIRED")
    members = {row["member_record_id"]: row for row in catalog["rows"]}
    selected, layers = [], []
    suffix = uuid.uuid4().hex[:12] if operation == "import_material_selection" else digest(target)[:12]
    for role in ORDER:
        need(selections[role] in members and members[selections[role]]["role"] == role, "CLIENT_SELECTED_MEMBER_OUTSIDE_ADMITTED_SLOT")
        row = members[selections[role]]
        value = widths[role]
        need(type(value) is str, "CLIENT_DESIGN_WIDTH_LEXEME_REQUIRED")
        try:
            number = float(value)
        except (ValueError, OverflowError):
            raise ClientError("CLIENT_FINITE_POSITIVE_WIDTH_REQUIRED")
        need(math.isfinite(number) and number > 0, "CLIENT_FINITE_POSITIVE_WIDTH_REQUIRED")
        selected.append({"role": role, "canonical_slot_id": SLOTS[role],
            "display_name": "MAS_" + re.sub(r"[^A-Za-z0-9_.-]", "_", row["member_record_id"])[:100] + "_" + suffix,
            "library_identity": copy.deepcopy(row["library_identity"]),
            "release_binding": copy.deepcopy(row["release_binding"])})
        layers.append({"role": role, "width_m_lexeme": value, "function": FUNCTIONS[role]})
    if operation != "import_material_selection":
        need(widths == actual_widths(before), "CLIENT_BINDING_MUST_USE_CURRENT_NATIVE_LAYER_WIDTHS")
    content = {"schema_version": CONTENT, "mode_id": "material_mode", "fixture_only": fixture,
        "materials": selected, "source_refs": copy.deepcopy(catalog["source_refs"]),
        "common_base_binding": copy.deepcopy(catalog["base_binding"]),
        "common_base_identity_sha256": catalog["base_identity_sha256"],
        "source_read_use": copy.deepcopy(CONSUMER_USE), "source_read_refs": copy.deepcopy(catalog["source_refs"])}
    return {"content": content, "target": target,
        "design": {"wall_type_display_name": "MAS_Wall_" + suffix, "basis": DESIGN_BASIS, "layers": layers},
        "client_operation": operation,
        "observed_component_scope_id": observed_scope_id(target["document_unique_id"], target["wall_unique_id"])}


class SelectedWallController:
    """Use the actual original full-native preview gate, never a token textbox."""
    def __init__(self, *, legacy_contracts, backend_factory, catalog, source_guard, fixture=False):
        self.legacy = legacy_contracts
        self.backend_factory, self.catalog, self.source_guard = backend_factory, catalog, source_guard
        self.fixture = fixture
        validate_catalog(catalog, fixture=fixture)
        self.preview_result = self.plan = None

    def invalidate(self):
        self.preview_result = self.plan = None

    def preview(self, selections, widths, operation):
        self.invalidate()
        self.source_guard()
        backend = self.backend_factory()
        plan = build_plan(self.catalog, backend.inspect(), selections, widths, operation=operation, fixture=self.fixture)
        backend.check_plan(plan, require_bound=False)
        preview = self.legacy._preview(backend, plan)
        self.source_guard()
        self.plan, self.preview_result = plan, preview
        return copy.deepcopy(preview)

    def apply(self, *, confirmed):
        need(confirmed is True, "CLIENT_EXPLICIT_APPLY_CONFIRMATION_REQUIRED")
        need(self.plan is not None and self.preview_result is not None, "CLIENT_PREVIEW_REQUIRED")
        plan, preview = self.plan, self.preview_result
        self.invalidate()  # each explicit confirmation consumes this UI preview
        backend = self.backend_factory()  # selected wall is resolved anew
        self.source_guard()
        fresh = self.legacy._preview(backend, plan)
        need(fresh["preview_token"] == preview["preview_token"], "PREVIEW_STALE_OR_WRONG_TARGET")
        backend.check_plan(plan, require_bound=False)
        transaction = backend.transaction()
        try:
            need(transaction.start() == "Started", "TRANSACTION_START_FAILED")
            # This private backend marker covers only the transaction started
            # above. Previews/capture still require no open Revit transaction.
            backend._client_owned_transaction_started = True
            effects = backend.apply_reference_plan(plan)
            backend.regenerate()
            binding = backend.verify_binding(plan)
            self.source_guard()
            status = transaction.commit()
            need(status == "Committed", "TRANSACTION_COMMIT_" + status.upper())
        except Exception as error:
            status = transaction.status()
            if status == "Started":
                status = transaction.rollback()
            raise ClientError(str(error), effects={**NO_EFFECTS, "transaction_status": status,
                "model_changes_committed": status == "Committed" if status != "Pending" else None}) from error
        finally:
            backend._client_owned_transaction_started = False
            transaction.dispose()
        return {"status": "REFERENCE_BINDINGS_CONFIRMED_IN_SINGLE_TRANSACTION", "plan_sha256": digest(plan),
            "binding": binding, "effects": {**NO_EFFECTS, **effects, "transaction_status": "Committed",
                "model_changes_committed": True}, "scientific_admission_created": False}

    def capture(self, selections, *, previous_capture_ref=None):
        if previous_capture_ref is not None:
            exact_pin(previous_capture_ref)
        self.source_guard()
        backend = self.backend_factory()
        before = backend.inspect()
        plan = build_plan(self.catalog, before, selections, actual_widths(before),
            operation="observe_current_layers", fixture=self.fixture)
        backend.check_plan(plan, require_bound=True)
        observation = backend.capture_observation(plan)
        target = plan["target"]
        observation["native_association"] = {"schema_version": ASSOCIATION, **target,
            "wall_type_unique_id": observation["wall_type"]["unique_id"],
            "observed_component_scope_id": plan["observed_component_scope_id"],
            "component_scope_kind": "external_wall", "common_base_binding": copy.deepcopy(self.catalog["base_binding"]),
            "common_base_identity_sha256": self.catalog["base_identity_sha256"],
            "source_read_use": copy.deepcopy(CONSUMER_USE),
            "scientific_component_registration": "owning_entry_required",
            "previous_capture_ref": copy.deepcopy(previous_capture_ref)}
        self.source_guard()
        packet = self.legacy.assemble_capture(observation, plan, self.catalog["source_refs"])
        packet["boundaries"]["selected_wall_association"] = "actual_native_wall_and_material_references_not_legacy_document_target"
        return packet
