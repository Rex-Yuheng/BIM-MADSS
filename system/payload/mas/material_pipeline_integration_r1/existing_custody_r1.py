"""Existing immutable receiver registration, not another intake/copy protocol.

The closed command travels through the existing grain queue. This module only
checks metadata and existing native files; the original Store port owns saving.
No package payload is copied, opened or scientifically admitted here.
"""
from __future__ import annotations

from dataclasses import dataclass
from contextlib import contextmanager
import hashlib
from pathlib import Path
import re
import stat

from material_pipeline_r1.contracts import FileRef, document, logical_path, need
from material_pipeline_r1.custody import NativeOrigin, NativeReadLease, fingerprint, native_path, no_reparse
from .journal import canonical

COMMAND_SCHEMA = "mas-existing-custody-store-command/1.0"
ROW_SCHEMA = "mas-original-existing-custody-store-owner-binding/1.0"
BINDING_SCHEMA = "mas-existing-custody-store-input/1.0"
SELECTION_SCHEMA = "mas-existing-custody-store-selection/1.0"
RECORD_SCHEMA = "mas-existing-custody-registration-record/1.0"
ACTIONS = ("register_existing_custody", "recover_existing_custody")
COUNTS = frozenset({"materials", "profiles", "uses", "services", "payload_members", "files_including_manifest"})
REF_FIELDS = ("binding_ref", "package_manifest_ref", "inventory_ref", "receiver_custody_ref")
SAVED_READ_BRIDGE_SCHEMA = "mas-existing-custody-exact-saved-read-bridge/1.0"
ROW_KEYS = frozenset({"schema_version", "purpose", "fixture_only", "scientific_execution", "identity",
    "owner_scope", "component_instance_id", "selection_ref", "original_command_ref", "original_store_port",
    "current_binding", "allowed_actions"})


def ref(value):
    need(type(value) is dict and set(value) == {"path", "bytes", "sha256"},
         "EXISTING_CUSTODY_EXACT_FILE_REF_REQUIRED")
    return FileRef(**value)


def _identifier(value):
    need(type(value) is str and re.fullmatch(r"[A-Za-z0-9_-]{1,128}", value),
         "EXISTING_CUSTODY_EXACT_ID_REQUIRED")
    return value


@dataclass(frozen=True)
class ExistingCustodyRequest:
    schema_version: str
    request_id: str
    collection_id: str
    mode_id: str
    binding_ref: FileRef
    package_manifest_ref: FileRef
    inventory_ref: FileRef
    receiver_custody_ref: FileRef

    @classmethod
    def from_bytes(cls, raw):
        need(type(raw) is bytes and 0 < len(raw) <= 1048576,
             "EXISTING_CUSTODY_BOUNDED_RAW_COMMAND_REQUIRED")
        row = document(raw)
        need(set(row) == set(cls.__dataclass_fields__) and row["schema_version"] == COMMAND_SCHEMA
             and row["mode_id"] == "material_mode", "EXISTING_CUSTODY_CLOSED_MATERIAL_COMMAND_REQUIRED")
        _identifier(row["request_id"])
        _identifier(row["collection_id"])
        return cls(**{key: ref(value) if key in REF_FIELDS else value for key, value in row.items()})

    def identity(self, raw):
        need(ExistingCustodyRequest.from_bytes(raw) == self, "EXISTING_CUSTODY_RAW_COMMAND_CHANGED")
        return {"schema_version": COMMAND_SCHEMA, "request_id": self.request_id,
            "collection_id": self.collection_id, "mode_id": self.mode_id,
            **{key: getattr(self, key).record() for key in REF_FIELDS},
            "command_bytes": len(raw), "command_sha256": hashlib.sha256(raw).hexdigest()}


def parse_material_intake_request(raw):
    """A closed variant on the old route; v2/v3 parsing is otherwise unchanged."""
    if document(raw).get("schema_version") == COMMAND_SCHEMA:
        return ExistingCustodyRequest.from_bytes(raw)
    from material_pipeline_r1.intake_contracts_v3 import IntakeRequestV3
    return IntakeRequestV3.from_bytes(raw)


def selected_row(policy, request_id, scope, *, fixture_only=False):
    need(type(policy) is dict and type(scope) is dict and scope.get("mode_id") == "material_mode"
         and policy.get("material_grain_intake_runtime_enabled") is True
         and policy.get("formal_search_enabled") is False and policy.get("LLM_execution") is False,
         "EXISTING_CUSTODY_CURRENT_METADATA_ONLY_SCOPE_REQUIRED")
    rows = policy.get("accepted_material_intakes", [])
    need(type(rows) is list, "EXISTING_CUSTODY_CURRENT_ROOT_ROW_REQUIRED")
    rows = [row for row in rows if type(row) is dict and type(row.get("identity")) is dict
            and row["identity"].get("request_id") == request_id and row.get("owner_scope") == scope]
    need(len(rows) == 1, "EXISTING_CUSTODY_CURRENT_ROOT_ROW_UNBOUND")
    row = rows[0]
    bridge = "exact_saved_read_bridge_ref" in row
    need(set(row) == ROW_KEYS | ({"exact_saved_read_bridge_ref"} if bridge else set())
         and row["schema_version"] == ROW_SCHEMA
         and row["purpose"] == "static_transport_only" and row["fixture_only"] is fixture_only
         and row["scientific_execution"] is False and row["current_binding"] == policy.get("current_binding")
         and row["allowed_actions"] == ([ACTIONS[1]] if bridge else list(ACTIONS))
         and row["identity"].get("schema_version") == COMMAND_SCHEMA
         and row["identity"].get("mode_id") == "material_mode"
         and type(row["component_instance_id"]) is str and row["component_instance_id"],
         "EXISTING_CUSTODY_EXACT_CURRENT_ROOT_BINDING_REQUIRED")
    ref(row["selection_ref"])
    command = ref(row["original_command_ref"])
    need(command.bytes == row["identity"].get("command_bytes")
         and command.sha256 == row["identity"].get("command_sha256"), "EXISTING_CUSTODY_ORIGINAL_COMMAND_PIN_CHANGED")
    if bridge:
        ref(row["exact_saved_read_bridge_ref"])
    return document(canonical(row))


def validate_saved_read_bridge(value, *, row, current_qualification_ref, expected_input_binding,
                              fixture_only=False):
    """One explicit saved-read match; the old twelve-key snapshot grants nothing."""
    from .journal import require_hash
    need(type(row) is dict and "exact_saved_read_bridge_ref" in row
         and row.get("allowed_actions") == [ACTIONS[1]], "EXISTING_CUSTODY_EXPLICIT_RECOVER_ONLY_BRIDGE_REQUIRED")
    need(type(value) is dict and set(value) == {"schema_version", "bridge_id", "purpose", "current_binding",
         "source_qualification_ref", "owner_scope", "component_instance_id", "expected_input_binding_ref",
         "original_command_ref", "record_id", "revision", "saved_envelope_sha256", "fixture_only"}
         and value["schema_version"] == SAVED_READ_BRIDGE_SCHEMA
         and value["purpose"] == "read_exact_original_saved_existing_custody"
         and value["fixture_only"] is fixture_only
         and type(value["current_binding"]) is dict and bool(value["current_binding"])
         and value["current_binding"] == row["current_binding"]
         and value["owner_scope"] == row["owner_scope"]
         and value["component_instance_id"] == row["component_instance_id"]
         and value["original_command_ref"] == row["original_command_ref"]
         and type(value["revision"]) is int and value["revision"] == 0,
         "EXISTING_CUSTODY_EXACT_SAVED_READ_BRIDGE_CHANGED")
    _identifier(value["bridge_id"])
    require_hash(value["saved_envelope_sha256"])
    need(type(value["record_id"]) is str and re.fullmatch(
         r"mas-existing-custody-registration:sha256:[0-9a-f]{64}", value["record_id"]),
         "EXISTING_CUSTODY_EXACT_SAVED_READ_RECORD_ID_REQUIRED")
    ref(value["expected_input_binding_ref"])
    ref(value["original_command_ref"])
    need(ref(value["source_qualification_ref"]) == ref(current_qualification_ref),
         "EXISTING_CUSTODY_SAVED_READ_CURRENT_SOURCE_QUALIFICATION_CHANGED")
    need(type(expected_input_binding) is dict and set(expected_input_binding) == ROW_KEYS,
         "EXISTING_CUSTODY_EXACT_ORIGINAL_TWELVE_FIELD_BINDING_REQUIRED")
    # Validate only the retained snapshot's original wire shape. This synthetic
    # validation context is never returned as current authority or a write grant.
    old = selected_row({"accepted_material_intakes": [expected_input_binding],
        "current_binding": expected_input_binding["current_binding"],
        "material_grain_intake_runtime_enabled": True, "formal_search_enabled": False,
        "LLM_execution": False}, row["identity"]["request_id"], row["owner_scope"], fixture_only=fixture_only)
    stable = ("schema_version", "purpose", "fixture_only", "scientific_execution", "identity", "owner_scope",
              "component_instance_id", "original_command_ref")
    need(all(old[key] == row[key] for key in stable), "EXISTING_CUSTODY_SAVED_READ_IDENTITY_OR_SCOPE_CHANGED")
    descriptor = old["original_store_port"]
    need(type(descriptor) is dict and set(descriptor) == {"module", "symbol", "source_ref"}
         and descriptor["module"] == "material_pipeline_integration_r1.intake_operations"
         and descriptor["symbol"] == "OriginalStoreMaterialIntakeOperations",
         "EXISTING_CUSTODY_SAVED_READ_ORIGINAL_PORT_CHANGED")
    ref(descriptor["source_ref"])
    return document(canonical(value))


def validate_binding(value, request, *, fixture_only=False):
    need(type(value) is dict and set(value) == {"schema_version", "purpose", "mode_id", "request_id",
         "collection_id", "package_id", "receiver_relative_path", "package_manifest_ref", "inventory_ref",
         "receiver_custody_ref", "original_store_binding_ref", "expected_counts", "allowed_actions",
         "maximum_promotions", "scientific_admission", "fixture_only"}
         and value["schema_version"] == BINDING_SCHEMA and value["purpose"] == "persist_existing_static_evidence"
         and value["mode_id"] == request.mode_id == "material_mode" and value["request_id"] == request.request_id
         and value["collection_id"] == request.collection_id and value["fixture_only"] is fixture_only
         and value["scientific_admission"] is False and value["allowed_actions"] == list(ACTIONS)
         and type(value["maximum_promotions"]) is int and value["maximum_promotions"] == 0,
         "EXISTING_CUSTODY_EXACT_INPUT_BINDING_REQUIRED")
    _identifier(value["package_id"])
    relative = logical_path(value["receiver_relative_path"])
    need(relative.startswith("authority/construction_release_projections/material_mode/")
         and len(relative.split("/")) > 3, "EXISTING_CUSTODY_MATERIAL_RECEIVER_NAMESPACE_REQUIRED")
    for key in REF_FIELDS[1:]:
        need(ref(value[key]) == getattr(request, key), "EXISTING_CUSTODY_COMMAND_REFERENCE_CHANGED:" + key)
    need(request.package_manifest_ref.path == relative + "/package.json"
         and request.inventory_ref.path == relative + "/indexes/material_service_inventory.json",
         "EXISTING_CUSTODY_EXACT_MANIFEST_AND_INVENTORY_PATH_REQUIRED")
    ref(value["original_store_binding_ref"])
    counts = value["expected_counts"]
    need(type(counts) is dict and set(counts) == COUNTS
         and all(type(number) is int and number > 0 for number in counts.values())
         and counts["files_including_manifest"] == counts["payload_members"] + 1,
         "EXISTING_CUSTODY_EXACT_DECLARED_COUNTS_REQUIRED")
    return document(canonical(value))


def _native_identity(value, *, size=None):
    need(type(value) is list and len(value) == 5 and all(type(item) is int for item in value)
         and value[0] > 0 and value[1] > 0 and value[2] == 1
         and (size is None or value[3] == size), "EXISTING_CUSTODY_ORIGINAL_NATIVE_IDENTITY_REQUIRED")
    return tuple(value)


def metadata_facts(binding, manifest, inventory, custody):
    """Structural joins only, reusing original review and full-byte custody."""
    need(manifest.get("schema_version") == "col-material-portable-package/1.0"
         and manifest.get("mode_id") == "material_mode" and manifest.get("package_id") == binding["package_id"]
         and manifest.get("purpose") == "portable_static_evidence_package"
         and manifest.get("scientific_admission") is False and manifest.get("fixture_only") is binding["fixture_only"]
         and inventory.get("schema_version") == "col-portable-source-inventory/1.0"
         and inventory.get("use_ref_ids_are_transport_locators_not_new_material_UUIDs") is True,
         "EXISTING_CUSTODY_ORIGINAL_PACKAGE_IDENTITY_CHANGED")
    members, materials, services = manifest.get("members"), inventory.get("materials"), inventory.get("services")
    need(type(members) is list and type(materials) is list and type(services) is list,
         "EXISTING_CUSTODY_CLOSED_METADATA_ARRAYS_REQUIRED")
    files = {}
    for item in members:
        selected = ref({key: item[key] for key in ("path", "bytes", "sha256")})
        need(selected.path.casefold() not in files and selected.path != "package.json"
             and item.get("member_id") == "sha256:" + selected.sha256,
             "EXISTING_CUSTODY_DUPLICATE_OR_CHANGED_MEMBER")
        files[selected.path.casefold()] = selected
    inventory_relative = "indexes/material_service_inventory.json"
    need(files.get(inventory_relative) == FileRef(inventory_relative,
         binding["inventory_ref"]["bytes"], binding["inventory_ref"]["sha256"])
         and {"member_id": "sha256:" + binding["inventory_ref"]["sha256"]} in manifest.get("indexes", []),
         "EXISTING_CUSTODY_INVENTORY_MANIFEST_JOIN_CHANGED")
    subjects = manifest.get("declared_scope", {}).get("material_subjects")
    need(type(subjects) is list and len(subjects) == len(materials)
         and len({row["subject_id"] for row in materials}) == len(materials),
         "EXISTING_CUSTODY_EXACT_MATERIAL_IDENTITIES_REQUIRED")
    expected_subjects = {row["subject_id"]: row for row in subjects}
    need(len(expected_subjects) == len(subjects), "EXISTING_CUSTODY_DUPLICATE_SUBJECT")
    profiles, uses = set(), set()
    for item in materials:
        subject = expected_subjects.get(item["subject_id"])
        need(subject is not None and item.get("project_scientific_admission") is False
             and item["identity"] == subject["identity"] and item["release_id"] == subject["release_id"]
             and item["profile_ids"] == subject["profile_ids"]
             and [value["use_ref_id"] for value in item["uses"]] == subject["use_ids"],
             "EXISTING_CUSTODY_MATERIAL_INVENTORY_JOIN_CHANGED")
        profiles.update(item["profile_ids"])
        uses.update(subject["use_ids"])
    subpackages = manifest.get("subpackages")
    need(type(subpackages) is list and len({item["service_id"] for item in services}) == len(services)
         and all(item.get("formal_readiness_claimed") is False for item in services)
         and sum(item.get("kind") == "material_release" for item in subpackages) == len(materials)
         and sum(item.get("kind") == "static_service" for item in subpackages) == len(services)
         and len(subpackages) == len(materials) + len(services),
         "EXISTING_CUSTODY_EXACT_STATIC_SUBPACKAGE_COUNTS_REQUIRED")
    counts = {"materials": len(materials), "profiles": len(profiles), "uses": len(uses),
        "services": len(services), "payload_members": len(files), "files_including_manifest": len(files) + 1}
    need(counts == binding["expected_counts"], "EXISTING_CUSTODY_PACKAGE_COUNTS_CHANGED")
    need(custody.get("schema_version") == "mas-portable-local-receiver-custody/1.0"
         and custody.get("mode_id") == "material_mode" and custody.get("fixture_only") is binding["fixture_only"]
         and custody.get("receiver_relative_to_MAS") == binding["receiver_relative_path"],
         "EXISTING_CUSTODY_ORIGINAL_RECEIVER_BINDING_CHANGED")
    directory_identity = _native_identity(custody.get("receiver_native_identity"))
    manifest_ref = binding["package_manifest_ref"]
    files["package.json"] = FileRef("package.json", manifest_ref["bytes"], manifest_ref["sha256"])
    native = {}
    need(type(custody.get("members")) is list and len(custody["members"]) == len(files),
         "EXISTING_CUSTODY_CLOSED_ORIGINAL_CUSTODY_REQUIRED")
    for item in custody["members"]:
        selected = ref({"path": item["relative_path"], "bytes": item["bytes"], "sha256": item["sha256"]})
        key = selected.path.casefold()
        need(key not in native and files.get(key) == selected, "EXISTING_CUSTODY_MEMBER_PIN_JOIN_CHANGED")
        native[key] = (selected, _native_identity(item["native_identity"], size=selected.bytes))
    need(set(native) == set(files), "EXISTING_CUSTODY_MEMBER_SET_CHANGED")
    limits = {"coverage_kind": manifest["declared_scope"]["coverage_kind"],
        "scenario_scope": manifest["declared_scope"]["scenario_scope"],
        "coverage": manifest["coverage"], "license_and_distribution": manifest["license_and_distribution"],
        "required_project_inputs": manifest["required_project_inputs"],
        "coverage_detail": "retained_original_reference_not_reassessed"}
    return counts, document(canonical(limits)), native, directory_identity


@contextmanager
def retained_receiver_metadata(*, binding, custody, root, broker, fixture_only=False):
    """Read only two metadata files; metadata-check every declared payload.

    Original per-member SHA facts come from accepted custody. Fresh native
    metadata equality does not purport to hash the payloads again.
    """
    need(binding["fixture_only"] is fixture_only, "EXISTING_CUSTODY_FIXTURE_BOUNDARY_CHANGED")
    root = native_path(root)
    receiver = no_reparse(root / binding["receiver_relative_path"])
    need(receiver.is_relative_to(root) and receiver != root and receiver.is_dir(),
         "EXISTING_CUSTODY_CANONICAL_RECEIVER_REQUIRED")
    directory_identity = _native_identity(custody.get("receiver_native_identity"))
    need(fingerprint(receiver.stat()) == directory_identity, "EXISTING_CUSTODY_RECEIVER_NATIVE_DRIFT")
    rows = custody.get("members", [])
    native_rows = {item["relative_path"]: item for item in rows}
    need(len(native_rows) == len(rows), "EXISTING_CUSTODY_DUPLICATE_NATIVE_MEMBER")
    refs = [ref(binding[key]) for key in ("package_manifest_ref", "inventory_ref")]
    metrics = {"opens": 0, "closes": 0, "bytes": 0, "verified_reads": 0}
    leases = []
    try:
        # One shared budget includes chunks and the joined metadata bytes.
        with broker.raw_bytes(2 * sum(item.bytes for item in refs)):
            raw = []
            for item in refs:
                relative = Path(item.path).relative_to(Path(binding["receiver_relative_path"])).as_posix()
                observed = native_rows.get(relative)
                need(observed is not None and (observed["bytes"], observed["sha256"]) == (item.bytes, item.sha256),
                     "EXISTING_CUSTODY_METADATA_NATIVE_ORIGIN_UNBOUND")
                lease = NativeReadLease(NativeOrigin("existing-custody-metadata", item, root / item.path,
                    _native_identity(observed["native_identity"], size=item.bytes)), broker, metrics)
                leases.append(lease)
                raw.append(lease.read())
            manifest, inventory = (document(value) for value in raw)
            counts, limits, native, expected_directory = metadata_facts(binding, manifest, inventory, custody)

            def native_replay():
                need(fingerprint(no_reparse(receiver).stat()) == expected_directory,
                     "EXISTING_CUSTODY_RECEIVER_NATIVE_DRIFT")
                for item, identity in native.values():
                    path = no_reparse(receiver / item.path)
                    info = path.lstat()
                    need(stat.S_ISREG(info.st_mode) and fingerprint(info) == identity,
                         "EXISTING_CUSTODY_ORIGINAL_MEMBER_NATIVE_DRIFT:" + item.path)

            native_replay()
            for lease in leases:
                lease.replay()
            native_replay()
            yield {"counts": counts, "source_limits": limits,
                "receiver_relative_path": binding["receiver_relative_path"],
                "native_validation": {"fresh_member_metadata_matches": len(native),
                    "fresh_byte_verified_refs": [item.record() for item in refs],
                    "payload_byte_reverification": False, "original_full_byte_custody_ref": binding["receiver_custody_ref"],
                    "directory_native_identity": list(expected_directory)}}
            for lease in leases:
                lease.replay()
            native_replay()
    finally:
        for lease in reversed(leases):
            lease.close()


def verify_receiver_metadata(**kwargs):
    with retained_receiver_metadata(**kwargs) as facts:
        return facts


def registration_record(*, identity, binding, facts, fixture_only):
    need(type(fixture_only) is bool and binding["fixture_only"] is fixture_only
         and facts["counts"] == binding["expected_counts"]
         and facts["receiver_relative_path"] == binding["receiver_relative_path"],
         "EXISTING_CUSTODY_VERIFIED_FACTS_REQUIRED")
    return {"schema_version": RECORD_SCHEMA, "identity": identity,
        "state": "registered_existing_custody", "package_id": binding["package_id"],
        "receiver_relative_path": binding["receiver_relative_path"],
        **{key: binding[key] for key in ("package_manifest_ref", "inventory_ref", "receiver_custody_ref")},
        **facts, "copy_count": 0, "promotions": 0, "scientific_ready": False,
        "scientific_admission": False, "runtime_admission_created": False, "fixture_only": fixture_only}


def validate_registration(record, identity, *, fixture_only):
    need(type(record) is dict and set(record) == {"schema_version", "identity", "state", "package_id",
         "receiver_relative_path", "package_manifest_ref", "inventory_ref", "receiver_custody_ref", "counts",
         "source_limits", "native_validation", "copy_count", "promotions", "scientific_ready",
         "scientific_admission", "runtime_admission_created", "fixture_only"}
         and record["schema_version"] == RECORD_SCHEMA and record["identity"] == identity
         and record["state"] == "registered_existing_custody" and record["fixture_only"] is fixture_only
         and type(record["copy_count"]) is int and record["copy_count"] == 0
         and type(record["promotions"]) is int and record["promotions"] == 0
         and record["scientific_ready"] is False and record["scientific_admission"] is False
         and record["runtime_admission_created"] is False,
         "EXISTING_CUSTODY_TRUTHFUL_ZERO_COPY_RECORD_REQUIRED")
    for key in REF_FIELDS[1:]:
        need(record[key] == identity[key], "EXISTING_CUSTODY_SAVED_SOURCE_REF_CHANGED")
    return document(canonical(record))
