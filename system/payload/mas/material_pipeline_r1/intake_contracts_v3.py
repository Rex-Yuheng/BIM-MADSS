"""Explicit transport-only v3 contracts; no domain-reader or v2 downgrade.

The source index is retained as a literal JSON document. Null signatures,
source adoption state and typed gaps are evidence, not conversion defaults.
These types supply neither original credentials nor native read permissions.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
import hashlib
from pathlib import Path
import re

from .contracts import FileRef, document, encoded, digest, logical_path, need, pointer
from .contracts_v3 import INDEX_VERSION, ValueOrigin, Selector, ProvenancePin
from .custody import NativeOrigin, native_path

PROFILE = "mas-generic-material-intake-transaction/3.0"
SCOPE = "MAS_GENERIC_MATERIAL_STATIC_INTAKE_R3"
COMMAND_SCHEMA = "mas-generic-material-intake-command/3.0"
BINDING_SCHEMA = "mas-original-grain-intake-binding/3.0"
SELECTION_SCHEMA = "mas-original-grain-intake-selection/3.0"
COLLECTION_SCHEMA = "mas-material-grain-collection/3.0"
MANIFEST_SCHEMA = "mas-material-grain-transport-manifest/3.0"
PROOF_SCHEMA = "mas-material-grain-custody/3.0"
PROOF_KIND = "owner_verified_grain_transport_custody_not_admission"
PROOF_PATH = "custody_proof.json"


def _text(value, code="EXACT_V3_TRANSPORT_IDENTITY_REQUIRED"):
    need(type(value) is str and bool(value.strip()), code)
    return value


def _fields(row, names, code):
    need(type(row) is dict and set(row) == set(names), code)
    return row


def _ref(row):
    _fields(row, ("path", "bytes", "sha256"), "EXACT_V3_TRANSPORT_FILE_REF_REQUIRED")
    return FileRef(**row)


def _json(value):
    return document(encoded(value))


def _single(value):
    logical_path(value)
    need("/" not in value, "EXACT_V3_COLLECTION_ID_SEGMENT_REQUIRED")
    return value


def value_origin(row):
    _fields(row, ("namespace", "selector", "origin_binding_ref"), "EXACT_V3_VALUE_ORIGIN_REQUIRED")
    selected = _fields(row["selector"], ("file", "json_pointer"), "EXACT_V3_VALUE_SELECTOR_REQUIRED")
    opaque = _fields(row["origin_binding_ref"], ("path", "bytes", "sha256"), "EXACT_OPAQUE_ORIGINAL_PIN_REQUIRED")
    return ValueOrigin(row["namespace"], Selector(_ref(selected["file"]), selected["json_pointer"]),
                       ProvenancePin(**opaque))


@dataclass(frozen=True)
class PayloadCopyGrant:
    namespace: str
    source_ref: FileRef
    target_ref: FileRef

    def __post_init__(self):
        _text(self.namespace)
        need(isinstance(self.source_ref, FileRef) and isinstance(self.target_ref, FileRef)
             and (self.source_ref.bytes, self.source_ref.sha256)
             == (self.target_ref.bytes, self.target_ref.sha256), "V3_COPY_MUST_RETAIN_ORIGINAL_BYTES")
        need(self.target_ref.path.casefold() != PROOF_PATH.casefold(), "V3_PROOF_PATH_IS_RESERVED")

    def record(self):
        return asdict(self)

    @classmethod
    def from_record(cls, row):
        _fields(row, ("namespace", "source_ref", "target_ref"), "EXACT_V3_WHOLE_FILE_COPY_GRANT_REQUIRED")
        return cls(row["namespace"], _ref(row["source_ref"]), _ref(row["target_ref"]))


@dataclass(frozen=True)
class CurrentRoleBinding:
    role_id: str
    responsibility: str
    ref: FileRef

    def __post_init__(self):
        _text(self.role_id); _text(self.responsibility)
        need(isinstance(self.ref, FileRef), "EXACT_CURRENT_ROLE_CREDENTIAL_REQUIRED")


@dataclass(frozen=True)
class TransactionBindingV3:
    schema_version: str
    profile: str
    scope_id: str
    mode_id: str
    collection_id: str
    collection_prefix: str
    collection_ref: FileRef
    compact_index_ref: FileRef
    collection_manifest_ref: FileRef
    common_base_owner_return_ref: FileRef
    permitted_entry_ids: tuple[str, ...]
    allowed_actions: tuple[str, ...]
    operation_request_id: str
    maximum_promotions: int
    fixture_only: bool

    def __post_init__(self):
        need(self.schema_version == BINDING_SCHEMA and self.profile == PROFILE
             and self.scope_id == SCOPE and self.mode_id == "material_mode", "EXACT_V3_TRANSACTION_BINDING_REQUIRED")
        _single(self.collection_id)
        need(self.collection_prefix == "authority/construction_release_projections/material_mode/grain_collections/" + self.collection_id,
             "EXACT_V3_MATERIAL_COLLECTION_NAMESPACE_REQUIRED")
        need(type(self.fixture_only) is bool and type(self.maximum_promotions) is int
             and self.maximum_promotions in (0, 1), "EXPLICIT_V3_PROMOTION_AND_DATA_ORIGIN_REQUIRED")
        need(type(self.permitted_entry_ids) is tuple and bool(self.permitted_entry_ids)
             and all(type(x) is str and bool(x) for x in self.permitted_entry_ids)
             and len(set(self.permitted_entry_ids)) == len(self.permitted_entry_ids), "EXACT_V3_PERMITTED_USE_ENTRIES_REQUIRED")
        need(type(self.allowed_actions) is tuple and bool(self.allowed_actions)
             and len(set(self.allowed_actions)) == len(self.allowed_actions)
             and set(self.allowed_actions) <= {"read", "intake", "recover"}, "EXACT_V3_TRANSACTION_ACTIONS_REQUIRED")
        need(type(self.operation_request_id) is str and re.fullmatch(r"[A-Za-z0-9_-]{1,96}", self.operation_request_id),
             "EXACT_V3_ORIGINAL_REQUEST_ID_REQUIRED")
        need("intake" not in self.allowed_actions or self.maximum_promotions == 1,
             "V3_INTAKE_REQUIRES_ONE_EXPLICIT_PROMOTION")
        need(all(isinstance(x, FileRef) for x in (self.collection_ref, self.compact_index_ref,
             self.collection_manifest_ref, self.common_base_owner_return_ref)), "EXACT_V3_TRANSACTION_REFS_REQUIRED")

    def record(self):
        return _json(asdict(self))

    @classmethod
    def from_bytes(cls, raw):
        return cls.from_record(document(raw))

    @classmethod
    def from_record(cls, row):
        _fields(row, cls.__dataclass_fields__, "CLOSED_V3_TRANSACTION_BINDING_REQUIRED")
        result = dict(row)
        for key in ("collection_ref", "compact_index_ref", "collection_manifest_ref", "common_base_owner_return_ref"):
            result[key] = _ref(result[key])
        need(type(result["permitted_entry_ids"]) is list and type(result["allowed_actions"]) is list,
             "EXPLICIT_V3_BINDING_ARRAYS_REQUIRED")
        result["permitted_entry_ids"] = tuple(result["permitted_entry_ids"])
        result["allowed_actions"] = tuple(result["allowed_actions"])
        return cls(**result)


@dataclass(frozen=True)
class IntakeRequestV3:
    schema_version: str
    request_id: str
    profile: str
    mode_id: str
    collection_id: str
    binding_ref: FileRef
    collection_ref: FileRef
    compact_index_ref: FileRef
    collection_manifest_ref: FileRef
    common_base_owner_return_ref: FileRef

    def __post_init__(self):
        need(self.schema_version == COMMAND_SCHEMA and self.profile == PROFILE and self.mode_id == "material_mode",
             "EXACT_V3_INTAKE_COMMAND_REQUIRED_NO_V2_DOWNGRADE")
        need(type(self.request_id) is str and re.fullmatch(r"[A-Za-z0-9_-]{1,96}", self.request_id),
             "EXACT_V3_ORIGINAL_REQUEST_ID_REQUIRED")
        _single(self.collection_id)
        need(all(isinstance(getattr(self, x), FileRef) for x in ("binding_ref", "collection_ref", "compact_index_ref",
             "collection_manifest_ref", "common_base_owner_return_ref")), "EXACT_V3_COMMAND_REFS_REQUIRED")

    def record(self):
        return asdict(self)

    @classmethod
    def from_bytes(cls, raw):
        row = document(raw)
        _fields(row, cls.__dataclass_fields__, "CLOSED_V3_ORIGINAL_COMMAND_REQUIRED")
        row = dict(row)
        for key in ("binding_ref", "collection_ref", "compact_index_ref", "collection_manifest_ref", "common_base_owner_return_ref"):
            row[key] = _ref(row[key])
        return cls(**row)


@dataclass(frozen=True)
class AcceptedGrainIntakeSelection:
    schema_version: str
    binding_ref: FileRef
    canonical_repository_root: Path
    repository_native_identity: tuple
    qualification_ref: FileRef | None
    current_role_bindings: tuple[CurrentRoleBinding, ...]
    validator_ref: FileRef | None
    code_closure_ref: FileRef | None
    adopted_selection_ref: FileRef | None
    origins: tuple[NativeOrigin, ...]
    allowed_value_origins: tuple[ValueOrigin, ...]
    payload_copy_grants: tuple[PayloadCopyGrant, ...]
    fixture_only: bool
    binding: TransactionBindingV3
    selection_ref: FileRef | None = None

    def __post_init__(self):
        need(self.schema_version == SELECTION_SCHEMA and type(self.binding) is TransactionBindingV3
             and type(self.fixture_only) is bool and self.fixture_only is self.binding.fixture_only,
             "EXACT_V3_ORIGINAL_SELECTION_REQUIRED")
        need(isinstance(self.canonical_repository_root, Path) and self.canonical_repository_root.is_absolute()
             and type(self.repository_native_identity) is tuple and len(self.repository_native_identity) == 3,
             "EXACT_V3_ORIGINAL_REPOSITORY_IDENTITY_REQUIRED")
        need(type(self.current_role_bindings) is tuple and all(type(x) is CurrentRoleBinding for x in self.current_role_bindings)
             and len({x.role_id for x in self.current_role_bindings}) == len(self.current_role_bindings),
             "DISTINCT_RESPONSIBILITY_IDS_REQUIRED_NOT_DISTINCT_PEOPLE")
        need(type(self.origins) is tuple and all(isinstance(x, NativeOrigin) for x in self.origins)
             and len({(x.namespace, x.ref) for x in self.origins}) == len(self.origins), "EXACT_UNIQUE_V3_NATIVE_ORIGINS_REQUIRED")
        need(type(self.allowed_value_origins) is tuple and all(type(x) is ValueOrigin for x in self.allowed_value_origins)
             and len(set(self.allowed_value_origins)) == len(self.allowed_value_origins), "EXACT_UNIQUE_V3_VALUE_GRANTS_REQUIRED")
        need(type(self.payload_copy_grants) is tuple and all(type(x) is PayloadCopyGrant for x in self.payload_copy_grants),
             "EXPLICIT_WHOLE_FILE_GRANTS_REQUIRED")
        need(isinstance(self.binding_ref, FileRef) and all(getattr(self, key) is None or isinstance(getattr(self, key), FileRef)
             for key in ("qualification_ref", "validator_ref", "code_closure_ref", "adopted_selection_ref", "selection_ref")),
             "EXACT_V3_SELECTION_CREDENTIAL_REFS_REQUIRED")

    def __getattr__(self, name):
        if name in TransactionBindingV3.__dataclass_fields__:
            return getattr(self.binding, name)
        raise AttributeError(name)

    def record(self):
        return {"schema_version": self.schema_version, "binding_ref": self.binding_ref.record(),
            "canonical_repository_root": str(self.canonical_repository_root),
            "repository_native_identity": list(self.repository_native_identity),
            **{key: None if getattr(self, key) is None else getattr(self, key).record()
               for key in ("qualification_ref", "validator_ref", "code_closure_ref", "adopted_selection_ref")},
            "current_role_bindings": [asdict(x) for x in self.current_role_bindings],
            "origins": [{"namespace": x.namespace, "ref": x.ref.record(), "source_origin": str(x.source_origin),
                         "expected_identity": None if x.expected_identity is None else list(x.expected_identity)} for x in self.origins],
            "allowed_value_origins": [asdict(x) for x in self.allowed_value_origins],
            "payload_copy_grants": [x.record() for x in self.payload_copy_grants], "fixture_only": self.fixture_only}

    def fingerprint(self):
        return digest({"selection": self.record(), "binding": self.binding.record(),
                       "selection_ref": None if self.selection_ref is None else self.selection_ref.record()})

    @classmethod
    def from_records(cls, row, *, binding, selection_ref=None):
        names = set(cls.__dataclass_fields__) - {"binding", "selection_ref"}
        _fields(row, names, "CLOSED_V3_ROOT_SELECTION_REQUIRED")
        result = dict(row)
        need(type(row["repository_native_identity"]) is list and all(type(row[key]) is list for key in
             ("current_role_bindings", "origins", "allowed_value_origins", "payload_copy_grants")),
             "EXPLICIT_V3_ROOT_SELECTION_ARRAYS_REQUIRED")
        for value in row["current_role_bindings"]:
            _fields(value, ("role_id", "responsibility", "ref"), "CLOSED_CURRENT_RESPONSIBILITY_BINDING_REQUIRED")
        for value in row["origins"]:
            _fields(value, ("namespace", "ref", "source_origin", "expected_identity"), "CLOSED_ORIGINAL_NATIVE_ORIGIN_REQUIRED")
            need(value["expected_identity"] is None or (type(value["expected_identity"]) is list
                 and len(value["expected_identity"]) == 5), "EXACT_NATIVE_IDENTITY_OR_TYPED_PENDING_REQUIRED")
        result["binding_ref"] = _ref(row["binding_ref"])
        result["canonical_repository_root"] = Path(row["canonical_repository_root"])
        result["repository_native_identity"] = tuple(row["repository_native_identity"])
        for key in ("qualification_ref", "validator_ref", "code_closure_ref", "adopted_selection_ref"):
            result[key] = None if row[key] is None else _ref(row[key])
        result["current_role_bindings"] = tuple(CurrentRoleBinding(x["role_id"], x["responsibility"], _ref(x["ref"]))
                                                  for x in row["current_role_bindings"])
        result["origins"] = tuple(NativeOrigin(x["namespace"], _ref(x["ref"]), Path(x["source_origin"]),
            None if x["expected_identity"] is None else tuple(x["expected_identity"])) for x in row["origins"])
        result["allowed_value_origins"] = tuple(value_origin(x) for x in row["allowed_value_origins"])
        result["payload_copy_grants"] = tuple(PayloadCopyGrant.from_record(x) for x in row["payload_copy_grants"])
        return cls(**result, binding=binding, selection_ref=selection_ref)


def request_identity(selection, request, raw_command):
    need(type(request) is IntakeRequestV3 and document(raw_command) == request.record(), "EXACT_V3_ORIGINAL_COMMAND_BYTES_REQUIRED")
    need(request.request_id == selection.operation_request_id and request.binding_ref == selection.binding_ref,
         "V3_COMMAND_OUTSIDE_ORIGINAL_SELECTION")
    for key in ("profile", "mode_id", "collection_id", "collection_ref", "compact_index_ref",
                "collection_manifest_ref", "common_base_owner_return_ref"):
        need(getattr(request, key) == getattr(selection.binding, key), "V3_COMMAND_BINDING_CHANGED:" + key)
    return {**request.record(), "command_bytes": len(raw_command), "command_sha256": hashlib.sha256(raw_command).hexdigest()}


def index_value_origins(index):
    """Select known v3 origin fields without coercing any original facts."""
    found = []
    for entry in index["entries"]:
        for key in ("profile_origin", "use_origin", "physical_origin"):
            found.append(value_origin(entry[key]))
        for coverage in entry["review_coverages"]:
            for key in ("scope_origin", "source_conversion", "official_environment", "final_decision", "signature_event"):
                found.append(value_origin(coverage[key]))
        for view in entry["domain_views"]:
            found.append(value_origin(view["value_origin"]))
            for key in ("permitted_use_origins", "applicability_limit_origins"):
                need(type(view[key]) is list, "EXACT_V3_ORIGIN_ARRAY_REQUIRED")
                found.extend(value_origin(x) for x in view[key])
    return tuple(dict.fromkeys(found))


def validate_transport_documents(binding, index, collection, manifest):
    """Pure literal transport checks, separate from scientific/domain validation."""
    need(type(binding) is TransactionBindingV3 and type(index) is dict and index.get("schema_version") == INDEX_VERSION
         and index.get("mode_id") == "material_mode", "EXACT_LITERAL_V3_SOURCE_INDEX_REQUIRED")
    need(index.get("data_origin") == ("synthetic_fixture" if binding.fixture_only else "real_issued_source"),
         "REAL_SOURCE_MUST_NOT_BE_RELABELLED_AS_FIXTURE")
    need(index.get("source_adoption_state") in ("not_adopted", "adopted"), "EXPLICIT_ORIGINAL_SOURCE_ADOPTION_STATE_REQUIRED")
    entries = index.get("entries")
    need(type(entries) is list and bool(entries) and all(type(x) is dict for x in entries), "EXPLICIT_LITERAL_SOURCE_ENTRIES_REQUIRED")
    ids = [x["entry_id"] for x in entries]
    need(all(type(x) is str and bool(x) for x in ids) and len(set(ids)) == len(ids)
         and set(ids) == set(binding.permitted_entry_ids), "EXACT_V3_TRANSPORT_ENTRY_SCOPE_REQUIRED")
    materials, profiles, uses = set(), set(), set()
    for entry in entries:
        identity = entry["identity"]
        need(type(identity) is list and len(identity) == 3 and all(type(x) is str and bool(x) for x in identity),
             "EXACT_ORIGINAL_V3_MATERIAL_IDENTITY_REQUIRED")
        material = (tuple(identity), _text(entry["database_version"]))
        profile = (*material, _text(entry["profile_id"]), digest(entry["profile_origin"]))
        materials.add(material); profiles.add(profile)
        need(entry["path_id"] is None or type(entry["path_id"]) is str, "ORIGINAL_PATH_NULL_OR_LITERAL_REQUIRED")
        uses.add((*material, entry["profile_id"], digest(entry["use_origin"]), entry["path_id"]))
    counts = {"material_count": len(materials), "profile_count": len(profiles), "use_count": len(uses)}
    need(all(type(index.get(key)) is int and index[key] == value for key, value in counts.items()),
         "EXACT_SEPARATE_MATERIAL_PROFILE_USE_COUNTS_REQUIRED")
    _fields(collection, ("schema_version", "collection_id", "mode_id", "purpose", "compact_index_ref",
        "collection_manifest_ref", "common_base_owner_return_ref", "entry_ids", "material_count", "profile_count",
        "use_count", "fixture_only", "scientific_ready", "runtime_admission_created"), "CLOSED_V3_COLLECTION_REQUIRED")
    need(collection["schema_version"] == COLLECTION_SCHEMA and collection["collection_id"] == binding.collection_id
         and collection["mode_id"] == binding.mode_id and collection["purpose"] == "static_transport_only"
         and collection["entry_ids"] == ids and all(collection[key] == value for key, value in counts.items()),
         "V3_COLLECTION_IDENTITY_OR_COUNTS_CHANGED")
    for key in ("compact_index_ref", "collection_manifest_ref", "common_base_owner_return_ref"):
        need(collection[key] == getattr(binding, key).record(), "V3_COLLECTION_REF_CHANGED:" + key)
    _fields(manifest, ("schema_version", "collection_id", "mode_id", "purpose", "compact_index_ref", "entries", "files",
        "allowed_value_origins", "fixture_only", "scientific_ready", "runtime_admission_created"), "CLOSED_V3_TRANSPORT_MANIFEST_REQUIRED")
    need(manifest["schema_version"] == MANIFEST_SCHEMA and manifest["collection_id"] == binding.collection_id
         and manifest["mode_id"] == binding.mode_id and manifest["purpose"] == "static_transport_only"
         and manifest["compact_index_ref"] == binding.compact_index_ref.record(),
         "V3_TRANSPORT_MANIFEST_BINDING_CHANGED")
    for row in (collection, manifest):
        need(row["fixture_only"] is binding.fixture_only and row["scientific_ready"] is False
             and row["runtime_admission_created"] is False, "STATIC_TRANSPORT_NEVER_CREATES_ADMISSION")
    need(type(manifest["entries"]) is list and len(manifest["entries"]) == len(entries), "EXACT_V3_MANIFEST_ENTRIES_REQUIRED")
    for ordinal, row in enumerate(manifest["entries"]):
        _fields(row, ("entry_id", "index_pointer"), "EXACT_V3_MANIFEST_ENTRY_SELECTOR_REQUIRED")
        need(row["entry_id"] == ids[ordinal] and row["index_pointer"] == "/entries/" + str(ordinal)
             and pointer(index, row["index_pointer"]) == entries[ordinal], "ORIGINAL_V3_ENTRY_POINTER_CHANGED")
    need(type(manifest["files"]) is list and bool(manifest["files"]), "EXPLICIT_V3_CLOSED_COPY_MAP_REQUIRED")
    files = tuple(PayloadCopyGrant.from_record(x) for x in manifest["files"])
    targets = [x.target_ref.path.casefold() for x in files]
    sources = [(x.namespace, x.source_ref) for x in files]
    need(len(set(targets)) == len(targets) and len(set(sources)) == len(sources)
         and all(not other.startswith(name + "/") for name in targets for other in targets if name != other),
         "V3_COPY_MAP_HAS_COLLISION_OR_AMBIGUOUS_SOURCE")
    need(type(manifest["allowed_value_origins"]) is list, "EXPLICIT_V3_SELECTOR_GRANTS_REQUIRED")
    allowed = tuple(value_origin(x) for x in manifest["allowed_value_origins"])
    expected_origins = index_value_origins(index)
    need(len(set(allowed)) == len(allowed) and set(allowed) == set(expected_origins),
         "V3_MANIFEST_SELECTOR_SET_CHANGED")
    need(all((x.namespace, x.selector.file) in sources for x in allowed), "V3_VALUE_FILE_OUTSIDE_EXPLICIT_COPY_MAP")
    return {"counts": counts, "files": files, "allowed_value_origins": allowed, "entry_ids": tuple(ids)}


def expected_custody_proof(selection, operation_identity, manifest):
    _fields(operation_identity, (*IntakeRequestV3.__dataclass_fields__, "command_bytes", "command_sha256"),
            "CLOSED_V3_PROOF_MACHINE_IDENTITY_REQUIRED")
    need(type(operation_identity) is dict and operation_identity.get("request_id") == selection.operation_request_id,
         "EXACT_V3_PROOF_OPERATION_REQUIRED")
    for key in ("binding_ref", "collection_ref", "compact_index_ref", "collection_manifest_ref", "common_base_owner_return_ref"):
        expected = selection.binding_ref if key == "binding_ref" else getattr(selection.binding, key)
        need(operation_identity.get(key) == expected.record(), "V3_PROOF_COMMAND_REF_CHANGED:" + key)
    need(operation_identity.get("schema_version") == COMMAND_SCHEMA and operation_identity.get("profile") == PROFILE
         and operation_identity.get("collection_id") == selection.collection_id
         and operation_identity.get("mode_id") == "material_mode"
         and type(operation_identity.get("command_bytes")) is int and operation_identity["command_bytes"] > 0
         and type(operation_identity.get("command_sha256")) is str
         and re.fullmatch(r"[a-f0-9]{64}", operation_identity["command_sha256"]), "EXACT_V3_PROOF_MACHINE_IDENTITY_REQUIRED")
    return {"schema_version": PROOF_SCHEMA, "record_kind": PROOF_KIND,
        "binding_ref": selection.binding_ref.record(), "collection_id": selection.collection_id,
        "collection_ref": selection.collection_ref.record(), "compact_index_ref": selection.compact_index_ref.record(),
        "collection_manifest_ref": selection.collection_manifest_ref.record(),
        "common_base_owner_return_ref": selection.common_base_owner_return_ref.record(),
        "mode_id": "material_mode", "operation_identity": operation_identity,
        "entries": manifest["entries"], "files": manifest["files"], "fixture_only": selection.fixture_only,
        "scientific_ready": False, "runtime_admission_created": False}
