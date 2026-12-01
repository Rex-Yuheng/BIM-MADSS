"""Closed original Store DATA grammar. SOURCE_PROPOSED; no qualification/effects.

This module parses owner-supplied original bytes. It never opens files/SQLite,
constructs a Store, authenticates a signature, chooses identity/namespace/head,
or turns this derived view into a credential. The original PRE_STORE/BOOTSTRAPS
chain and independently authenticated role statements must qualify its use.
"""
import hashlib
import json
import types

# Public exports are declared once in the final literal below.
# Original function/class source positions remain unchanged.
# SOURCE_PROPOSED; this export declaration supplies no qualification.

class OriginalStoreCheckpointUnavailable(RuntimeError):
    def __init__(self, code):
        self.code = code
        super().__init__(code)

class OriginalStoreCheckpointRefusal(ValueError):
    def __init__(self, code):
        self.code = code
        super().__init__(code)

def _need(ok, code):
    if not ok:
        raise OriginalStoreCheckpointRefusal(code)

def _text(value, code):
    _need(type(value) is str and bool(value), code)
    return value

def _closed(value, fields, code):
    _need(type(value) is dict and all(type(key) is str for key in value)
          and set(value) == set(fields), code)
    return value

def _sha(value, code):
    _need(type(value) is str and len(value) == 64
          and all(char in "0123456789abcdef" for char in value), code)
    return value

def _ref(value):
    _closed(value, ("member_id", "bytes", "sha256"), "CHECKPOINT_MEMBER_REF_CLOSED3")
    _text(value["member_id"], "CHECKPOINT_MEMBER_ID")
    _need(type(value["bytes"]) is int and value["bytes"] >= 0, "CHECKPOINT_MEMBER_BYTES")
    _sha(value["sha256"], "CHECKPOINT_MEMBER_SHA256")
    return value

def _pairs(rows):
    result = {}
    for key, value in rows:
        _need(type(key) is str and key not in result, "CHECKPOINT_DUPLICATE_JSON_KEY")
        result[key] = value
    return result

def _decode(raw):
    if raw is None:
        raise OriginalStoreCheckpointUnavailable("CHECKPOINT_ORIGINAL_RAW_NOT_DELIVERED")
    _need(type(raw) is bytes and bool(raw), "CHECKPOINT_ORIGINAL_BYTES")
    result = json.loads(raw.decode("utf-8"), object_pairs_hook=_pairs,
        parse_constant=lambda _: (_ for _ in ()).throw(
            OriginalStoreCheckpointRefusal("CHECKPOINT_NONFINITE_JSON")))
    _need(type(result) is dict, "CHECKPOINT_JSON_OBJECT")
    return result

def _scope(value):
    _closed(value, ("case_id", "mode_session_id", "component_id", "mode_id", "path_id"),
            "CHECKPOINT_SCOPE5")
    _need(all(type(item) is str and item for item in value.values())
          and value["mode_id"] == "material_mode" and value["path_id"] == "Path_A",
          "CHECKPOINT_SCOPE5_PRIMITIVES")

def _persistent(value):
    _closed(value, ("store_id", "namespace_id", "identity_binding_ref"),
            "CHECKPOINT_PERSISTENT_STORE3")
    _text(value["store_id"], "CHECKPOINT_STORE_ID")
    _text(value["namespace_id"], "CHECKPOINT_NAMESPACE_ID")
    _ref(value["identity_binding_ref"])

def _freeze(value):
    if type(value) is dict:
        return types.MappingProxyType({key: _freeze(item) for key, item in value.items()})
    if type(value) is list:
        return tuple(_freeze(item) for item in value)
    return value

def original_store_checkpoint_dependency_refs_source_v1(original_continuity_raw):
    """Primitive closure only; no lookup, callback, or independent acceptance."""
    document = _decode(original_continuity_raw)
    _closed(document, ("schema_version", "continuity_id", "owner", "checkpoint_ref",
        "persistent_store", "scope5", "identity_ref", "inventory_ref",
        "namespace_binding_ref", "source_refs", "permitted_operations",
        "unique_closer", "recovery_plan_ref"), "CONTINUITY_DOCUMENT_CLOSED13")
    _need(document["schema_version"] == "mas-original-existing-store-continuity/0.1-source-proposed"
          and document["owner"] == "multi_agent_system", "CONTINUITY_SCHEMA_OWNER")
    _text(document["continuity_id"], "CONTINUITY_ID")
    _scope(document["scope5"])
    _persistent(document["persistent_store"])
    _closed(document["source_refs"], ("entry", "application", "verifier", "checkpoint_parser",
        "readonly_inventory", "production_custody", "reviewed_material_store"),
        "CONTINUITY_EXACT_SEVEN_SOURCE_REFS")
    _need(type(document["permitted_operations"]) is list
          and all(type(item) is str and item for item in document["permitted_operations"])
          and len(set(document["permitted_operations"])) == len(document["permitted_operations"]),
          "CONTINUITY_PRIMITIVE_UNIQUE_OPERATIONS")
    _need(document["unique_closer"] ==
          "mas_installed_product.local_entry.LocalInstallationScope.close_original_store_once",
          "CONTINUITY_ORIGINAL_UNIQUE_CLOSER")
    refs = [_ref(document[name]) for name in
        ("checkpoint_ref", "identity_ref", "inventory_ref", "namespace_binding_ref")]
    refs += [_ref(document["persistent_store"]["identity_binding_ref"])]
    refs += [_ref(value) for value in document["source_refs"].values()]
    if document["recovery_plan_ref"] is not None:
        refs.append(_ref(document["recovery_plan_ref"]))
    return tuple(_freeze(ref) for ref in refs)

def parse_original_store_checkpoint_continuity_source_v1(*,
        original_continuity_raw, original_evidence_items):
    """Return immutable Source DATA retaining the exact input tuple/raw objects."""
    refs = original_store_checkpoint_dependency_refs_source_v1(original_continuity_raw)
    _need(type(original_evidence_items) is tuple, "CHECKPOINT_ORIGINAL_ITEM_TUPLE")
    by_id = {}
    for item in original_evidence_items:
        _need(type(item) is tuple and len(item) == 2 and type(item[0]) is str
              and item[0] and type(item[1]) is bytes and item[0] not in by_id,
              "CHECKPOINT_PRIMITIVE_ORIGINAL_ITEM")
        by_id[item[0]] = item[1]
    def resolve(ref):
        value = dict(ref)
        _ref(value)
        if value["member_id"] not in by_id:
            raise OriginalStoreCheckpointUnavailable("CHECKPOINT_MEMBER_NOT_DELIVERED:" + value["member_id"])
        raw = by_id[value["member_id"]]
        _need(len(raw) == value["bytes"] and hashlib.sha256(raw).hexdigest() == value["sha256"],
              "CHECKPOINT_ORIGINAL_MEMBER_PIN")
        return raw
    for ref in refs:
        resolve(ref)
    continuity = _decode(original_continuity_raw)
    checkpoint_raw = resolve(continuity["checkpoint_ref"])
    identity_raw = resolve(continuity["identity_ref"])
    inventory_raw = resolve(continuity["inventory_ref"])
    namespace_raw = resolve(continuity["namespace_binding_ref"])
    checkpoint, identity = _decode(checkpoint_raw), _decode(identity_raw)
    inventory, namespace = _decode(inventory_raw), _decode(namespace_raw)
    _closed(checkpoint, ("schema_version", "checkpoint_id", "owner", "checkpoint_kind",
        "persistent_store", "identity_ref", "database_ref", "owner_lock_ref", "inventory_ref",
        "namespace_binding_ref", "scope5", "schema_objects", "known_table_snapshots",
        "preserved_unknown_objects", "head_binding", "recovery_plan_ref"),
        "CHECKPOINT_DOCUMENT_CLOSED16")
    _need(checkpoint["schema_version"] == "mas-original-existing-store-checkpoint/0.1-source-proposed"
          and checkpoint["owner"] == "multi_agent_system"
          and checkpoint["checkpoint_kind"] in ("independent_sql_snapshot", "original_custody_head"),
          "CHECKPOINT_SCHEMA_OWNER_KIND")
    _text(checkpoint["checkpoint_id"], "CHECKPOINT_ID")
    _persistent(checkpoint["persistent_store"])
    _scope(checkpoint["scope5"])
    _closed(identity, ("schema", "owner", "root", "store_id", "deployment_id",
        "store_backup_boundary_id", "scope_sha256", "authority_anchor_sha256"),
        "CHECKPOINT_ORIGINAL_DURABLE_IDENTITY8")
    _need(identity["schema"] == "mas-single-store-identity/1.0-candidate"
          and identity["owner"] == "multi_agent_system"
          and all(type(identity[name]) is str and identity[name] for name in
                  ("root", "store_id", "deployment_id", "store_backup_boundary_id")),
          "CHECKPOINT_DURABLE_IDENTITY_PRIMITIVES")
    for name in ("scope_sha256", "authority_anchor_sha256"):
        _sha(identity[name], "CHECKPOINT_IDENTITY_SHA256")
    _closed(namespace, ("schema_version", "owner", "persistent_store", "identity_ref",
        "tables", "association_basis_ref", "permitted_use"), "CHECKPOINT_NAMESPACE_CLOSED7")
    _need(namespace["schema_version"] == "mas-original-reviewed-store-namespace-binding/0.1-source-proposed"
          and namespace["owner"] == "multi_agent_system"
          and namespace["tables"] == ["reviewed_material_preparations", "reviewed_material_jobs",
                                     "reviewed_material_operations"]
          and namespace["permitted_use"] == "same_original_reviewed_material_namespace",
          "CHECKPOINT_ORIGINAL_REVIEWED_NAMESPACE")
    _persistent(namespace["persistent_store"])
    resolve(namespace["association_basis_ref"])
    _closed(inventory, ("schema_version", "database_ref", "owner_lock_ref", "schema_objects",
        "table_inventory", "read_snapshot", "source_ref", "unknown_objects_policy"),
        "CHECKPOINT_INVENTORY_CLOSED8")
    _need(inventory["schema_version"] == "mas-original-store-readonly-inventory/0.1-source-proposed"
          and inventory["unknown_objects_policy"] == "preserve_actual_raw_values_without_business_interpretation",
          "CHECKPOINT_ORIGINAL_INVENTORY_KIND")
    for name in ("database_ref", "owner_lock_ref", "source_ref"):
        resolve(inventory[name])
    _need(continuity["persistent_store"] == checkpoint["persistent_store"] == namespace["persistent_store"]
          and identity["store_id"] == continuity["persistent_store"]["store_id"]
          and continuity["scope5"] == checkpoint["scope5"]
          and continuity["identity_ref"] == checkpoint["identity_ref"] == namespace["identity_ref"]
          == continuity["persistent_store"]["identity_binding_ref"]
          and continuity["inventory_ref"] == checkpoint["inventory_ref"]
          and continuity["namespace_binding_ref"] == checkpoint["namespace_binding_ref"]
          and continuity["recovery_plan_ref"] == checkpoint["recovery_plan_ref"]
          and inventory["database_ref"] == checkpoint["database_ref"]
          and inventory["owner_lock_ref"] == checkpoint["owner_lock_ref"]
          and checkpoint["schema_objects"] == inventory["schema_objects"],
          "CHECKPOINT_EXACT_ORIGINAL_IDENTITY_NAMESPACE_INVENTORY_JOIN")
    _need(type(checkpoint["schema_objects"]) is list and type(inventory["table_inventory"]) is list
          and type(checkpoint["known_table_snapshots"]) is list
          and type(checkpoint["preserved_unknown_objects"]) is list,
          "CHECKPOINT_ACTUAL_INVENTORY_LISTS")
    object_names = []
    for row in checkpoint["schema_objects"]:
        _closed(row, ("type", "name", "tbl_name", "sql_raw_sha256"), "CHECKPOINT_SCHEMA_OBJECT4")
        _need(row["type"] in ("table", "index", "view", "trigger")
              and all(type(row[name]) is str and row[name] for name in ("name", "tbl_name")),
              "CHECKPOINT_SCHEMA_OBJECT_PRIMITIVES")
        if row["sql_raw_sha256"] is not None:
            _sha(row["sql_raw_sha256"], "CHECKPOINT_SCHEMA_SQL_SHA")
        object_names.append((row["type"], row["name"]))
    _need(len(set(object_names)) == len(object_names), "CHECKPOINT_SCHEMA_DUPLICATE_OBJECT")
    actual_tables = []
    for row in inventory["table_inventory"]:
        _closed(row, ("table", "columns", "row_count", "rows_raw_ref"), "CHECKPOINT_TABLE_INVENTORY4")
        _text(row["table"], "CHECKPOINT_TABLE_NAME")
        _need(type(row["columns"]) is list and all(type(name) is str for name in row["columns"])
              and len(set(row["columns"])) == len(row["columns"])
              and type(row["row_count"]) is int and row["row_count"] >= 0,
              "CHECKPOINT_ACTUAL_TABLE_COLUMNS_COUNT")
        rows_document = _decode(resolve(row["rows_raw_ref"]))
        _closed(rows_document, ("table", "columns", "rows"), "CHECKPOINT_TYPED_ROWS_CLOSED3")
        _need(rows_document["table"] == row["table"] and rows_document["columns"] == row["columns"]
              and type(rows_document["rows"]) is list
              and len(rows_document["rows"]) == row["row_count"], "CHECKPOINT_ACTUAL_TYPED_ROWS_COUNT")
        for cells in rows_document["rows"]:
            _need(type(cells) is list and len(cells) == len(row["columns"]),
                  "CHECKPOINT_ACTUAL_TYPED_ROW_WIDTH")
            for cell in cells:
                _need(type(cell) is list and len(cell) == 2 and type(cell[0]) is str
                      and cell[0] in ("null", "integer", "real_ieee754_binary64",
                                      "text_sqlite_decoded_utf8", "blob")
                      and type(cell[1]) is str and len(cell[1]) % 2 == 0
                      and all(char in "0123456789abcdef" for char in cell[1]),
                      "CHECKPOINT_ACTUAL_TYPED_CELL_HEX")
        actual_tables.append(row["table"])
    _need(len(set(actual_tables)) == len(actual_tables)
          and set(actual_tables) == {row["name"] for row in checkpoint["schema_objects"] if row["type"] == "table"},
          "CHECKPOINT_FULL_TABLE_INVENTORY_SET")
    _closed(inventory["read_snapshot"], ("begin_returned", "end_returned", "data_version_before",
        "data_version_after", "schema_version_before", "schema_version_after"), "CHECKPOINT_READ_SNAPSHOT6")
    snap = inventory["read_snapshot"]
    _need(snap["begin_returned"] is True and snap["end_returned"] is True
          and all(type(snap[name]) is int for name in ("data_version_before", "data_version_after",
              "schema_version_before", "schema_version_after"))
          and snap["data_version_before"] == snap["data_version_after"]
          and snap["schema_version_before"] == snap["schema_version_after"],
          "CHECKPOINT_FINITE_SQL_SNAPSHOT_DRIFT")
    if checkpoint["checkpoint_kind"] == "independent_sql_snapshot":
        _need(checkpoint["head_binding"] is None, "CHECKPOINT_EXTERNAL_SNAPSHOT_NOT_SQL_HEAD")
    else:
        head = _closed(checkpoint["head_binding"], ("scope_key", "head_ref", "journal_refs"),
                       "CHECKPOINT_ORIGINAL_SQL_HEAD3")
        _text(head["scope_key"], "CHECKPOINT_ORIGINAL_SCOPE_KEY")
        resolve(head["head_ref"])
        _need(type(head["journal_refs"]) is list and bool(head["journal_refs"]),
              "CHECKPOINT_ORIGINAL_JOURNAL_REF_LIST")
        for ref in head["journal_refs"]:
            resolve(ref)
    for row in checkpoint["known_table_snapshots"]:
        _closed(row, ("table", "columns", "row_count", "rows_raw_ref"), "CHECKPOINT_KNOWN_TABLE4")
        _need(row in inventory["table_inventory"], "CHECKPOINT_KNOWN_TABLE_ACTUAL_JOIN")
    for row in checkpoint["preserved_unknown_objects"]:
        _need(row in checkpoint["schema_objects"], "CHECKPOINT_UNKNOWN_METADATA_ACTUAL_JOIN")
    known_names = [row["table"] for row in checkpoint["known_table_snapshots"]]
    _need(len(set(known_names)) == len(known_names), "CHECKPOINT_DUPLICATE_KNOWN_TABLE")
    unknown_names = [(row["type"], row["name"]) for row in checkpoint["preserved_unknown_objects"]]
    expected_unknown = [row for row in checkpoint["schema_objects"] if row["tbl_name"] not in known_names]
    _need(len(set(unknown_names)) == len(unknown_names) and
          checkpoint["preserved_unknown_objects"] == expected_unknown,
          "CHECKPOINT_COMPLETE_UNKNOWN_OBJECT_PRESERVATION")
    return types.MappingProxyType({"status": "PARSED_ORIGINAL_SOURCE_DATA_NOT_AUTHENTICATED",
        "continuity": _freeze(continuity), "checkpoint": _freeze(checkpoint),
        "identity": _freeze(identity), "inventory": _freeze(inventory),
        "namespace": _freeze(namespace), "original_continuity_raw": original_continuity_raw,
        "original_checkpoint_raw": checkpoint_raw, "original_identity_raw": identity_raw,
        "original_inventory_raw": inventory_raw, "original_namespace_binding_raw": namespace_raw,
        "original_evidence_items": original_evidence_items})

# Explicit opt-in Source grammar; old v1 functions above stay byte-for-byte
# in their own implementation. Parsing grants no ownership or write permission.
_ORIGIN_VERSION = "mas-original-existing-store-new-binding-origin/0.1-source-proposed"
_MIGRATION_VERSION = "mas-original-existing-store-migration-action/0.1-source-proposed"
_MIGRATION_DDL = (
    "CREATE TABLE first_wall_custody_heads(scope_key TEXT PRIMARY KEY,raw BLOB NOT NULL,sha TEXT NOT NULL)",
    "CREATE TABLE first_wall_custody_journal(event_id TEXT PRIMARY KEY,scope_key TEXT NOT NULL,kind TEXT NOT NULL,sequence INTEGER,raw BLOB NOT NULL,sha TEXT NOT NULL,UNIQUE(scope_key,kind,sequence))",
)
_MIGRATION_REFS = (
    "database_ref", "owner_lock_ref", "journal_ref", "identity_ref", "binding_origin_ref",
    "namespace_binding_ref", "preimage_api_inventory_ref", "historical_observation_ref",
    "historical_raw_rows_ref", "limited_historical_reception_ref",
    "representation_equivalence_acceptance_ref", "native_owner_contract_ref",
    "runtime_qualification_ref", "actual_write_permission_ref",
)
_ORIGINAL_DB3_PINS = (
    (1634304, "d718c6d9ff7185e736e39c1e513ead41146df8f3ac285ebff861d324168b6c54"),
    (0, "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"),
    (37448, "4e859c65919f07069be03c26c8d3e43759dc0275486e84007be4ba2bcf6aab2d"),
)


def _new_binding_origin_join_source_v1(origin, identity, persistent, resolve):
    _closed(origin, ("schema_version", "owner", "binding_kind", "historical_identity_state",
        "original_preimage_refs", "historical_inventory_observation_ref", "new_binding_subject"),
        "NEW_BINDING_ORIGIN_CLOSED7")
    _need(origin["schema_version"] == _ORIGIN_VERSION and
          origin["owner"] == "multi_agent_system" and origin["binding_kind"] ==
          "new_independently_accepted_binding_to_same_existing_store" and
          origin["historical_identity_state"] == "unknown", "NEW_BINDING_ORIGIN_EXPLICIT_NEW")
    subject = _closed(origin["new_binding_subject"], ("owner", "root", "store_id", "namespace_id",
        "deployment_id", "store_backup_boundary_id", "scope_sha256", "authority_anchor_sha256"),
        "NEW_BINDING_SUBJECT_CLOSED8")
    for name in ("owner", "root", "store_id", "namespace_id", "deployment_id",
                 "store_backup_boundary_id"):
        _text(subject[name], "NEW_BINDING_SUBJECT_PRIMITIVE")
    for name in ("scope_sha256", "authority_anchor_sha256"):
        _sha(subject[name], "NEW_BINDING_SUBJECT_SHA")
    _need(all(subject[name] == identity[name] for name in subject if name != "namespace_id")
          and subject["store_id"] == persistent["store_id"]
          and subject["namespace_id"] == persistent["namespace_id"],
          "NEW_BINDING_OWNER_SUPPLIED_SUBJECT_JOIN")
    before = _closed(origin["original_preimage_refs"],
        ("application.sqlite3", "application.sqlite3.owner", "application.sqlite3-journal"),
        "NEW_BINDING_ORIGINAL_THREE_FILE_REFS")
    for name, pin in zip(("application.sqlite3", "application.sqlite3.owner",
                           "application.sqlite3-journal"), _ORIGINAL_DB3_PINS):
        raw = resolve(before[name])
        _need((len(raw), hashlib.sha256(raw).hexdigest()) == pin,
              "NEW_BINDING_EXACT_ORIGINAL_DB3_PREIMAGE")
    resolve(origin["historical_inventory_observation_ref"])
    # No identity/checkpoint/acceptance hash inside origin DATA: no hash cycle,
    # no old-provenance assertion and no internally issued decision/signature.


def original_store_migration_dependency_refs_source_v1(original_action_raw):
    action = _decode(original_action_raw)
    _closed(action, ("schema_version", "owner", "operation", "root", "backup_directory",
        "persistent_store", "scope5", "source_refs", "ddl", "journal_setup",
        "expected_old_tables", "expected_old_rows", "unknown_table_ids",
        "postimage_acceptance_ref") + _MIGRATION_REFS, "MIGRATION_ACTION_CLOSED")
    _need(action["schema_version"] == _MIGRATION_VERSION and
          action["owner"] == "multi_agent_system" and
          action["operation"] == "LOCAL_EXISTING_STORE_RECOVERY", "MIGRATION_ACTION_VERSION_OWNER")
    _scope(action["scope5"])
    _persistent(action["persistent_store"])
    _text(action["root"], "MIGRATION_EXACT_OWNER_ROOT")
    _text(action["backup_directory"], "MIGRATION_EXACT_BACKUP_TARGET")
    _closed(action["source_refs"], ("entry", "application", "verifier", "checkpoint_parser",
        "production_custody", "readonly_inventory"), "MIGRATION_FIXED_SIX_SOURCE_REFS")
    _need(action["ddl"] == list(_MIGRATION_DDL) and
          action["journal_setup"] == "PRAGMA journal_mode=PERSIST" and
          type(action["expected_old_tables"]) is int and action["expected_old_tables"] == 26 and
          type(action["expected_old_rows"]) is int and action["expected_old_rows"] == 45,
          "MIGRATION_EXACT_TWO_DDL_ORIGINAL_PERSIST_26_45")
    _need(type(action["unknown_table_ids"]) is list and len(action["unknown_table_ids"]) == 16
          and all(type(name) is str and name for name in action["unknown_table_ids"])
          and len(set(action["unknown_table_ids"])) == 16, "MIGRATION_16_UNKNOWN_NAMES")
    _need(action["postimage_acceptance_ref"] is None,
          "MIGRATION_POSTIMAGE_NOT_PREDATED_OR_SELF_ISSUED")
    refs = []
    for name in _MIGRATION_REFS:
        if action[name] is None:
            raise OriginalStoreCheckpointUnavailable("MIGRATION_OWNER_INPUT_NOT_DELIVERED:" + name)
        refs.append(_ref(action[name]))
    refs += [_ref(action["persistent_store"]["identity_binding_ref"])]
    refs += [_ref(ref) for ref in action["source_refs"].values()]
    return tuple(_freeze(ref) for ref in refs)


def parse_original_store_migration_action_source_v1(*, original_action_raw, original_evidence_items):
    refs = original_store_migration_dependency_refs_source_v1(original_action_raw)
    _need(type(original_evidence_items) is tuple, "MIGRATION_ORIGINAL_EVIDENCE_TUPLE")
    held = {}
    for item in original_evidence_items:
        _need(type(item) is tuple and len(item) == 2 and type(item[0]) is str
              and item[0] and type(item[1]) is bytes and item[0] not in held,
              "MIGRATION_ORIGINAL_EVIDENCE_ITEM")
        held[item[0]] = item[1]

    def resolve(ref):
        value = dict(ref)
        _ref(value)
        if value["member_id"] not in held:
            raise OriginalStoreCheckpointUnavailable("MIGRATION_ORIGINAL_MEMBER_MISSING:" + value["member_id"])
        raw = held[value["member_id"]]
        _need((len(raw), hashlib.sha256(raw).hexdigest()) ==
              (value["bytes"], value["sha256"]), "MIGRATION_ORIGINAL_RAW_PIN")
        return raw

    for ref in refs:
        resolve(ref)
    action = _decode(original_action_raw)
    identity_raw, origin_raw, namespace_raw = (
        resolve(action["identity_ref"]), resolve(action["binding_origin_ref"]),
        resolve(action["namespace_binding_ref"]))
    identity, origin, namespace = _decode(identity_raw), _decode(origin_raw), _decode(namespace_raw)
    _closed(identity, ("schema", "owner", "root", "store_id", "deployment_id",
        "store_backup_boundary_id", "scope_sha256", "authority_anchor_sha256",
        "binding_origin_ref"), "MIGRATION_NEW_IDENTITY_CLOSED9")
    _need(identity["schema"] == "mas-single-store-identity/1.1-new-binding-origin-source-proposed"
          and identity["binding_origin_ref"] == action["binding_origin_ref"]
          and identity["root"] == action["root"] and identity["owner"] == "multi_agent_system",
          "MIGRATION_OWNER_NEW_IDENTITY_ORIGIN_ROOT")
    _new_binding_origin_join_source_v1(origin, identity, action["persistent_store"], resolve)
    _closed(namespace, ("schema_version", "owner", "persistent_store", "identity_ref",
        "tables", "association_basis_ref", "permitted_use"), "MIGRATION_NAMESPACE_CLOSED7")
    _need(namespace["schema_version"] == "mas-original-reviewed-store-namespace-binding/0.1-source-proposed"
          and namespace["owner"] == "multi_agent_system"
          and namespace["persistent_store"] == action["persistent_store"]
          and namespace["identity_ref"] == action["identity_ref"]
          and namespace["association_basis_ref"] == action["binding_origin_ref"]
          and namespace["tables"] == ["reviewed_material_preparations", "reviewed_material_jobs",
                                     "reviewed_material_operations"]
          and namespace["permitted_use"] == "same_original_reviewed_material_namespace",
          "MIGRATION_NEW_NAMESPACE_EXACT_ORIGIN_ASSOCIATION")
    _need(action["persistent_store"]["identity_binding_ref"] == action["identity_ref"],
          "MIGRATION_PERSISTENT_NEW_IDENTITY_JOIN")
    original_files = []
    for name, field, pin in zip(("application.sqlite3", "application.sqlite3.owner",
                                 "application.sqlite3-journal"),
                                ("database_ref", "owner_lock_ref", "journal_ref"), _ORIGINAL_DB3_PINS):
        _need(origin["original_preimage_refs"][name] == action[field],
              "MIGRATION_ORIGIN_PREIMAGE_MEMBER_JOIN")
        raw = resolve(action[field])
        _need((len(raw), hashlib.sha256(raw).hexdigest()) == pin, "MIGRATION_FIXED_DB3_PREIMAGE")
        original_files.append((name, raw))
    inventory = _decode(resolve(action["preimage_api_inventory_ref"]))
    _closed(inventory, ("schema_version", "database_ref", "owner_lock_ref", "schema_objects",
        "table_inventory", "read_snapshot", "source_ref", "unknown_objects_policy"),
        "MIGRATION_PREIMAGE_INVENTORY_CLOSED8")
    _need(inventory["schema_version"] == "mas-original-store-readonly-inventory/0.1-source-proposed"
          and inventory["database_ref"] == action["database_ref"]
          and inventory["owner_lock_ref"] == action["owner_lock_ref"]
          and inventory["unknown_objects_policy"] ==
            "preserve_actual_raw_values_without_business_interpretation",
          "MIGRATION_OWNER_SCOPED_PREIMAGE_REPRESENTATION")
    # Owner-supplied expected API schema retains exact SQL text here, in a raw
    # evidence document referenced by source_ref. It is a representation proposal,
    # not a assertion that this Source called the API a second time.
    schema_document = _decode(resolve(inventory["source_ref"]))
    _closed(schema_document, ("schema_rows",), "MIGRATION_EXPECTED_SCHEMA_ROWS_DOCUMENT")
    _need(type(schema_document["schema_rows"]) is list and len(schema_document["schema_rows"]) == 60,
          "MIGRATION_EXPECTED_ALL_60_SCHEMA_OBJECTS")
    schema_rows = []
    for row in schema_document["schema_rows"]:
        _need(type(row) is list and len(row) == 4 and
              all(type(row[index]) is str for index in (0, 1, 2)) and
              (row[3] is None or type(row[3]) is str), "MIGRATION_EXPECTED_API_SCHEMA_PRIMITIVES")
        schema_rows.append(tuple(row))
    _need(len({(row[0], row[1]) for row in schema_rows}) == 60
          and schema_rows == sorted(schema_rows, key=lambda row: (row[0], row[1])),
          "MIGRATION_EXPECTED_DISTINCT_ORDERED_SCHEMA")
    expected_schema = [{"type": kind, "name": name, "tbl_name": table,
                        "sql_raw_sha256": None if sql is None else
                        hashlib.sha256(sql.encode("utf-8", errors="strict")).hexdigest()}
                       for kind, name, table, sql in schema_rows]
    _need(inventory["schema_objects"] == expected_schema, "MIGRATION_SCHEMA_RAW_SHA_JOIN")
    expected_tables, names = [], []
    for table in inventory["table_inventory"]:
        _closed(table, ("table", "columns", "row_count", "rows_raw_ref"), "MIGRATION_EXPECTED_TABLE4")
        document = _decode(resolve(table["rows_raw_ref"]))
        _closed(document, ("table", "columns", "table_info", "rows"), "MIGRATION_EXPECTED_TABLE_ROWS4")
        _need(type(table["table"]) is str and type(table["columns"]) is list
              and all(type(name) is str for name in table["columns"]) and
              len(set(table["columns"])) == len(table["columns"])
              and type(table["row_count"]) is int and table["row_count"] >= 0
              and document["table"] == table["table"] and document["columns"] == table["columns"]
              and type(document["rows"]) is list and len(document["rows"]) == table["row_count"]
              and type(document["table_info"]) is list
              and len(document["table_info"]) == len(table["columns"]),
              "MIGRATION_EXPECTED_FULL_TABLE_COLUMN_ROWS_JOIN")
        info = []
        for index, col in enumerate(document["table_info"]):
            _need(type(col) is list and len(col) == 6 and type(col[0]) is int and col[0] == index
                  and type(col[1]) is str and col[1] == table["columns"][index]
                  and type(col[2]) is str and type(col[3]) is int and col[3] in (0, 1)
                  and (col[4] is None or type(col[4]) is str)
                  and type(col[5]) is int and col[5] >= 0, "MIGRATION_EXPECTED_TABLE_INFO")
            info.append(tuple(col))
        rows = []
        for cells in document["rows"]:
            _need(type(cells) is list and len(cells) == len(info), "MIGRATION_EXPECTED_ROW_WIDTH")
            typed = []
            for cell in cells:
                _need(type(cell) is list and len(cell) == 2 and type(cell[0]) is str
                      and cell[0] in ("integer", "text_sqlite_decoded_utf8", "blob")
                      and type(cell[1]) is str and len(cell[1]) % 2 == 0
                      and all(char in "0123456789abcdef" for char in cell[1]),
                      "MIGRATION_FINITE_EXPECTED_THREE_CELL_CLASSES")
                typed.append((cell[0], bytes.fromhex(cell[1])))
            rows.append(tuple(typed))
        expected_tables.append((table["table"], tuple(info), tuple(rows)))
        names.append(table["table"])
    def key(row):
        pieces = []
        for kind, raw in row:
            text = kind.encode("ascii")
            pieces += [len(text).to_bytes(4, "big"), text, len(raw).to_bytes(8, "big"), raw]
        return b"".join(pieces)
    _need(all(tuple(sorted(table[2], key=key)) == table[2] for table in expected_tables),
          "MIGRATION_EXPECTED_CANONICAL_MULTISET_ORDER_DUPLICATES_PRESERVED")
    _need(len(names) == 26 and len(set(names)) == 26 and names == sorted(names)
          and set(names) == {row[1] for row in schema_rows if row[0] == "table"}
          and set(action["unknown_table_ids"]) <= set(names)
          and sum(len(row[2]) for row in expected_tables) == 45,
          "MIGRATION_EXPECTED_ALL_26_TABLES_45_ROWS_16_UNKNOWN")
    return types.MappingProxyType({"status": "PARSED_MIGRATION_SOURCE_DATA_NOT_AUTHENTICATED",
        "action": _freeze(action), "identity": _freeze(identity), "binding_origin": _freeze(origin),
        "namespace": _freeze(namespace), "expected_preimage_api": (tuple(schema_rows), tuple(expected_tables)),
        "original_preimage_files": tuple(original_files), "original_action_raw": original_action_raw,
        "original_identity_raw": identity_raw, "original_binding_origin_raw": origin_raw,
        "original_namespace_raw": namespace_raw, "original_evidence_items": original_evidence_items})

def original_store_checkpoint_dependency_refs_new_binding_origin_source_v1(original_continuity_raw):
    """Primitive closure only; no lookup, callback, or independent acceptance."""
    document = _decode(original_continuity_raw)
    _closed(document, ("schema_version", "continuity_id", "owner", "checkpoint_ref",
        "persistent_store", "scope5", "identity_ref", "inventory_ref",
        "namespace_binding_ref", "source_refs", "permitted_operations",
        "unique_closer", "recovery_plan_ref", "binding_origin_ref"), "CONTINUITY_NEW_ORIGIN_DOCUMENT_CLOSED14")
    _need(document["schema_version"] == "mas-original-existing-store-continuity/0.2-new-binding-origin-source-proposed"
          and document["owner"] == "multi_agent_system", "CONTINUITY_SCHEMA_OWNER")
    _text(document["continuity_id"], "CONTINUITY_ID")
    _scope(document["scope5"])
    _persistent(document["persistent_store"])
    _closed(document["source_refs"], ("entry", "application", "verifier", "checkpoint_parser",
        "readonly_inventory", "production_custody", "reviewed_material_store"),
        "CONTINUITY_EXACT_SEVEN_SOURCE_REFS")
    _need(type(document["permitted_operations"]) is list
          and all(type(item) is str and item for item in document["permitted_operations"])
          and len(set(document["permitted_operations"])) == len(document["permitted_operations"]),
          "CONTINUITY_PRIMITIVE_UNIQUE_OPERATIONS")
    _need(document["unique_closer"] ==
          "mas_installed_product.local_entry.LocalInstallationScope.close_original_store_once",
          "CONTINUITY_ORIGINAL_UNIQUE_CLOSER")
    _ref(document["binding_origin_ref"])
    refs = [_ref(document["binding_origin_ref"])]
    refs += [_ref(document[name]) for name in
        ("checkpoint_ref", "identity_ref", "inventory_ref", "namespace_binding_ref")]
    refs += [_ref(document["persistent_store"]["identity_binding_ref"])]
    refs += [_ref(value) for value in document["source_refs"].values()]
    if document["recovery_plan_ref"] is not None:
        refs.append(_ref(document["recovery_plan_ref"]))
    return tuple(_freeze(ref) for ref in refs)


def parse_original_store_checkpoint_continuity_new_binding_origin_source_v1(*,
        original_continuity_raw, original_evidence_items):
    """Return immutable Source DATA retaining the exact input tuple/raw objects."""
    refs = original_store_checkpoint_dependency_refs_new_binding_origin_source_v1(original_continuity_raw)
    _need(type(original_evidence_items) is tuple, "CHECKPOINT_ORIGINAL_ITEM_TUPLE")
    by_id = {}
    for item in original_evidence_items:
        _need(type(item) is tuple and len(item) == 2 and type(item[0]) is str
              and item[0] and type(item[1]) is bytes and item[0] not in by_id,
              "CHECKPOINT_PRIMITIVE_ORIGINAL_ITEM")
        by_id[item[0]] = item[1]
    def resolve(ref):
        value = dict(ref)
        _ref(value)
        if value["member_id"] not in by_id:
            raise OriginalStoreCheckpointUnavailable("CHECKPOINT_MEMBER_NOT_DELIVERED:" + value["member_id"])
        raw = by_id[value["member_id"]]
        _need(len(raw) == value["bytes"] and hashlib.sha256(raw).hexdigest() == value["sha256"],
              "CHECKPOINT_ORIGINAL_MEMBER_PIN")
        return raw
    for ref in refs:
        resolve(ref)
    continuity = _decode(original_continuity_raw)
    checkpoint_raw = resolve(continuity["checkpoint_ref"])
    identity_raw = resolve(continuity["identity_ref"])
    inventory_raw = resolve(continuity["inventory_ref"])
    namespace_raw = resolve(continuity["namespace_binding_ref"])
    checkpoint, identity = _decode(checkpoint_raw), _decode(identity_raw)
    inventory, namespace = _decode(inventory_raw), _decode(namespace_raw)
    _closed(checkpoint, ("schema_version", "checkpoint_id", "owner", "checkpoint_kind",
        "persistent_store", "identity_ref", "database_ref", "owner_lock_ref", "inventory_ref",
        "namespace_binding_ref", "scope5", "schema_objects", "known_table_snapshots",
        "preserved_unknown_objects", "head_binding", "recovery_plan_ref", "binding_origin_ref"),
        "CHECKPOINT_DOCUMENT_CLOSED16")
    _need(checkpoint["schema_version"] == "mas-original-existing-store-checkpoint/0.2-new-binding-origin-source-proposed"
          and checkpoint["owner"] == "multi_agent_system"
          and checkpoint["checkpoint_kind"] in ("independent_sql_snapshot", "original_custody_head"),
          "CHECKPOINT_SCHEMA_OWNER_KIND")
    _text(checkpoint["checkpoint_id"], "CHECKPOINT_ID")
    _persistent(checkpoint["persistent_store"])
    _scope(checkpoint["scope5"])
    _closed(identity, ("schema", "owner", "root", "store_id", "deployment_id",
        "store_backup_boundary_id", "scope_sha256", "authority_anchor_sha256", "binding_origin_ref"),
        "CHECKPOINT_ORIGINAL_DURABLE_IDENTITY8")
    _need(identity["schema"] == "mas-single-store-identity/1.1-new-binding-origin-source-proposed"
          and identity["owner"] == "multi_agent_system"
          and all(type(identity[name]) is str and identity[name] for name in
                  ("root", "store_id", "deployment_id", "store_backup_boundary_id")),
          "CHECKPOINT_DURABLE_IDENTITY_PRIMITIVES")
    for name in ("scope_sha256", "authority_anchor_sha256"):
        _sha(identity[name], "CHECKPOINT_IDENTITY_SHA256")
    _closed(namespace, ("schema_version", "owner", "persistent_store", "identity_ref",
        "tables", "association_basis_ref", "permitted_use"), "CHECKPOINT_NAMESPACE_CLOSED7")
    _need(namespace["schema_version"] == "mas-original-reviewed-store-namespace-binding/0.1-source-proposed"
          and namespace["owner"] == "multi_agent_system"
          and namespace["tables"] == ["reviewed_material_preparations", "reviewed_material_jobs",
                                     "reviewed_material_operations"]
          and namespace["permitted_use"] == "same_original_reviewed_material_namespace",
          "CHECKPOINT_ORIGINAL_REVIEWED_NAMESPACE")
    _persistent(namespace["persistent_store"])
    resolve(namespace["association_basis_ref"])
    _closed(inventory, ("schema_version", "database_ref", "owner_lock_ref", "schema_objects",
        "table_inventory", "read_snapshot", "source_ref", "unknown_objects_policy"),
        "CHECKPOINT_INVENTORY_CLOSED8")
    _need(inventory["schema_version"] == "mas-original-store-readonly-inventory/0.1-source-proposed"
          and inventory["unknown_objects_policy"] == "preserve_actual_raw_values_without_business_interpretation",
          "CHECKPOINT_ORIGINAL_INVENTORY_KIND")
    for name in ("database_ref", "owner_lock_ref", "source_ref"):
        resolve(inventory[name])
    _need(continuity["persistent_store"] == checkpoint["persistent_store"] == namespace["persistent_store"]
          and identity["store_id"] == continuity["persistent_store"]["store_id"]
          and continuity["scope5"] == checkpoint["scope5"]
          and continuity["identity_ref"] == checkpoint["identity_ref"] == namespace["identity_ref"]
          == continuity["persistent_store"]["identity_binding_ref"]
          and continuity["inventory_ref"] == checkpoint["inventory_ref"]
          and continuity["namespace_binding_ref"] == checkpoint["namespace_binding_ref"]
          and continuity["recovery_plan_ref"] == checkpoint["recovery_plan_ref"]
          and inventory["database_ref"] == checkpoint["database_ref"]
          and inventory["owner_lock_ref"] == checkpoint["owner_lock_ref"]
          and checkpoint["schema_objects"] == inventory["schema_objects"],
          "CHECKPOINT_EXACT_ORIGINAL_IDENTITY_NAMESPACE_INVENTORY_JOIN")
    _need(type(checkpoint["schema_objects"]) is list and type(inventory["table_inventory"]) is list
          and type(checkpoint["known_table_snapshots"]) is list
          and type(checkpoint["preserved_unknown_objects"]) is list,
          "CHECKPOINT_ACTUAL_INVENTORY_LISTS")
    object_names = []
    for row in checkpoint["schema_objects"]:
        _closed(row, ("type", "name", "tbl_name", "sql_raw_sha256"), "CHECKPOINT_SCHEMA_OBJECT4")
        _need(row["type"] in ("table", "index", "view", "trigger")
              and all(type(row[name]) is str and row[name] for name in ("name", "tbl_name")),
              "CHECKPOINT_SCHEMA_OBJECT_PRIMITIVES")
        if row["sql_raw_sha256"] is not None:
            _sha(row["sql_raw_sha256"], "CHECKPOINT_SCHEMA_SQL_SHA")
        object_names.append((row["type"], row["name"]))
    _need(len(set(object_names)) == len(object_names), "CHECKPOINT_SCHEMA_DUPLICATE_OBJECT")
    actual_tables = []
    for row in inventory["table_inventory"]:
        _closed(row, ("table", "columns", "row_count", "rows_raw_ref"), "CHECKPOINT_TABLE_INVENTORY4")
        _text(row["table"], "CHECKPOINT_TABLE_NAME")
        _need(type(row["columns"]) is list and all(type(name) is str for name in row["columns"])
              and len(set(row["columns"])) == len(row["columns"])
              and type(row["row_count"]) is int and row["row_count"] >= 0,
              "CHECKPOINT_ACTUAL_TABLE_COLUMNS_COUNT")
        rows_document = _decode(resolve(row["rows_raw_ref"]))
        _closed(rows_document, ("table", "columns", "rows"), "CHECKPOINT_TYPED_ROWS_CLOSED3")
        _need(rows_document["table"] == row["table"] and rows_document["columns"] == row["columns"]
              and type(rows_document["rows"]) is list
              and len(rows_document["rows"]) == row["row_count"], "CHECKPOINT_ACTUAL_TYPED_ROWS_COUNT")
        for cells in rows_document["rows"]:
            _need(type(cells) is list and len(cells) == len(row["columns"]),
                  "CHECKPOINT_ACTUAL_TYPED_ROW_WIDTH")
            for cell in cells:
                _need(type(cell) is list and len(cell) == 2 and type(cell[0]) is str
                      and cell[0] in ("null", "integer", "real_ieee754_binary64",
                                      "text_sqlite_decoded_utf8", "blob")
                      and type(cell[1]) is str and len(cell[1]) % 2 == 0
                      and all(char in "0123456789abcdef" for char in cell[1]),
                      "CHECKPOINT_ACTUAL_TYPED_CELL_HEX")
        actual_tables.append(row["table"])
    _need(len(set(actual_tables)) == len(actual_tables)
          and set(actual_tables) == {row["name"] for row in checkpoint["schema_objects"] if row["type"] == "table"},
          "CHECKPOINT_FULL_TABLE_INVENTORY_SET")
    _closed(inventory["read_snapshot"], ("begin_returned", "end_returned", "data_version_before",
        "data_version_after", "schema_version_before", "schema_version_after"), "CHECKPOINT_READ_SNAPSHOT6")
    snap = inventory["read_snapshot"]
    _need(snap["begin_returned"] is True and snap["end_returned"] is True
          and all(type(snap[name]) is int for name in ("data_version_before", "data_version_after",
              "schema_version_before", "schema_version_after"))
          and snap["data_version_before"] == snap["data_version_after"]
          and snap["schema_version_before"] == snap["schema_version_after"],
          "CHECKPOINT_FINITE_SQL_SNAPSHOT_DRIFT")
    if checkpoint["checkpoint_kind"] == "independent_sql_snapshot":
        _need(checkpoint["head_binding"] is None, "CHECKPOINT_EXTERNAL_SNAPSHOT_NOT_SQL_HEAD")
    else:
        head = _closed(checkpoint["head_binding"], ("scope_key", "head_ref", "journal_refs"),
                       "CHECKPOINT_ORIGINAL_SQL_HEAD3")
        _text(head["scope_key"], "CHECKPOINT_ORIGINAL_SCOPE_KEY")
        resolve(head["head_ref"])
        _need(type(head["journal_refs"]) is list and bool(head["journal_refs"]),
              "CHECKPOINT_ORIGINAL_JOURNAL_REF_LIST")
        for ref in head["journal_refs"]:
            resolve(ref)
    for row in checkpoint["known_table_snapshots"]:
        _closed(row, ("table", "columns", "row_count", "rows_raw_ref"), "CHECKPOINT_KNOWN_TABLE4")
        _need(row in inventory["table_inventory"], "CHECKPOINT_KNOWN_TABLE_ACTUAL_JOIN")
    for row in checkpoint["preserved_unknown_objects"]:
        _need(row in checkpoint["schema_objects"], "CHECKPOINT_UNKNOWN_METADATA_ACTUAL_JOIN")
    known_names = [row["table"] for row in checkpoint["known_table_snapshots"]]
    _need(len(set(known_names)) == len(known_names), "CHECKPOINT_DUPLICATE_KNOWN_TABLE")
    unknown_names = [(row["type"], row["name"]) for row in checkpoint["preserved_unknown_objects"]]
    expected_unknown = [row for row in checkpoint["schema_objects"] if row["tbl_name"] not in known_names]
    _need(len(set(unknown_names)) == len(unknown_names) and
          checkpoint["preserved_unknown_objects"] == expected_unknown,
          "CHECKPOINT_COMPLETE_UNKNOWN_OBJECT_PRESERVATION")
    _need(continuity["binding_origin_ref"] == checkpoint["binding_origin_ref"]
          == identity["binding_origin_ref"] == namespace["association_basis_ref"],
          "CHECKPOINT_EXACT_NEW_BINDING_ORIGIN_JOIN")
    origin_raw = resolve(continuity["binding_origin_ref"])
    origin = _decode(origin_raw)
    _new_binding_origin_join_source_v1(origin, identity, continuity["persistent_store"], resolve)
    return types.MappingProxyType({"status": "PARSED_ORIGINAL_SOURCE_DATA_NOT_AUTHENTICATED",
        "binding_origin": _freeze(origin), "original_binding_origin_raw": origin_raw,
        "continuity": _freeze(continuity), "checkpoint": _freeze(checkpoint),
        "identity": _freeze(identity), "inventory": _freeze(inventory),
        "namespace": _freeze(namespace), "original_continuity_raw": original_continuity_raw,
        "original_checkpoint_raw": checkpoint_raw, "original_identity_raw": identity_raw,
        "original_inventory_raw": inventory_raw, "original_namespace_binding_raw": namespace_raw,
        "original_evidence_items": original_evidence_items})
__all__ = ("OriginalStoreCheckpointUnavailable", "OriginalStoreCheckpointRefusal", "parse_original_store_checkpoint_continuity_source_v1", "original_store_checkpoint_dependency_refs_source_v1",
    "original_store_migration_dependency_refs_source_v1",
    "parse_original_store_migration_action_source_v1",
    "original_store_checkpoint_dependency_refs_new_binding_origin_source_v1",
    "parse_original_store_checkpoint_continuity_new_binding_origin_source_v1",
)