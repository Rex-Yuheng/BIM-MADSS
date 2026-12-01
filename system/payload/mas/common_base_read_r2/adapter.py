"""Retained same-Mode reads using the one exact Root wrapper Source schema.

The fixed owning static-read intake selects the local package. Old relative
paths in copied original records are semantic aliases only: resolve them by an
unambiguous original byte/hash pin inside manifest.files, never outside it.
"""
from __future__ import annotations

import copy
from pathlib import Path
from eco_service_profile import _workspace

from eco_service_intake_candidate.file_custody import relative, no_reparse
from .contracts import (ENV_KEYS, FACET_NAMES, IDENTITY_KEYS, NO_EFFECTS, VIEW,
    binding_schema, canonical, index_schema, manifest_schema, member_schema,
    need, pin, strict, validate, validate_fields, validate_use)

FIXTURE_CLASS = "VERIFY_SYNTHETIC_NOT_ADMITTED"


def _pointer(value, pointer):
    if pointer == "":
        return True, value
    for token in pointer.split("/")[1:]:
        token = token.replace("~1", "/").replace("~0", "~")
        if type(value) is dict and token in value:
            value = value[token]
        elif (type(value) is list and token.isdigit() and
              (token == "0" or not token.startswith("0")) and int(token) < len(value)):
            value = value[int(token)]
        else:
            return False, None
    return True, value


def _normal_content(value):
    if type(value) is dict:
        for key, item in value.items():
            if key in {"fixture_only", "synthetic_fixture", "test_only", "is_fixture"}:
                need(item is False, "COMMON_BASE_FIXTURE_NOT_NORMAL_INPUT")
            _normal_content(item)
    elif type(value) is list:
        for item in value:
            _normal_content(item)


class RetainedMember:
    def __init__(self, gate, member_record_id, requested_fields, consumer_use, *, fixture=False):
        self.gate, self.fixture = gate, fixture
        self.raws, self.pins, self.record = {}, {}, None
        self.base_binding, self.use_refs = None, None
        self.member_record_id = member_record_id
        self.requested_fields = validate_fields(requested_fields)
        self.consumer_use = validate_use(consumer_use)
        self.closed = False
        self.artifacts, self.parsed = {}, {}

    def _local(self, ref):
        relative(ref["path"])
        return {"relative_path": self.base_binding["namespace_relative_path"] + "/" + ref["path"],
                **{name: ref[name] for name in ("bytes", "sha256")}}

    def _inventory_ref(self, ref):
        relative(ref["path"])
        need(self.artifacts.get(ref["path"]) == ref, "COMMON_BASE_REF_NOT_IN_MANIFEST")
        return ref

    def _read(self, key, ref):
        local = self._local(ref)
        raw = self.gate.read(local)
        need(pin(raw) == {name: ref[name] for name in ("bytes", "sha256")},
             "COMMON_BASE_ORIGINAL_ARTIFACT_BYTES_DRIFT")
        # The qualified original gate above remains mandatory. A registered
        # identical byte alias only changes the retained transport origin.
        if not self.fixture:
            identity_record = strict(raw) if key == "member" else self.record
            if type(identity_record) is dict and type(identity_record.get("object_identity")) is dict:
                from material_pipeline_integration_r1.registered_source_aliases_r1 import registered_source_alias
                identity = identity_record["object_identity"]
                alias = registered_source_alias(mode_id=self.base_binding["mode_id"],
                    source_package={"producer_domain": self.base_binding["producer_domain"],
                        "id": self.base_binding["package_id"], "version": self.base_binding["package_version"]},
                    source_schema_version=identity_record["schema_version"],
                    permanent_id=identity["permanent_object_id"], record_version=identity["option_version"], original_raw=raw)
                raw = alias["raw"]
                if not hasattr(self, "registered_source_refs"):
                    self.registered_source_refs = {}
                self.registered_source_refs[key] = {"import_used": alias["import_used"],
                    "registered_source_refs": alias["registered_source_refs"]}
        if ref["path"] not in self.parsed:
            value = strict(raw)
            if not self.fixture:
                _normal_content(value)
            self.parsed[ref["path"]] = value
        self.raws[key], self.pins[key] = raw, local
        return self.parsed[ref["path"]]

    def _read_ref(self, ref):
        self._inventory_ref(ref)
        return self._read("artifact:" + ref["path"], ref)

    def _original_alias(self, old_ref):
        # Path is intentionally not dereferenced: original relative names may
        # be different from the content-addressed copied common-base artifact.
        relative(old_ref["path"])
        matches = [ref for ref in self.artifacts.values() if all(
            ref[key] == old_ref[key] for key in ("bytes", "sha256"))]
        need(len(matches) == 1, "COMMON_BASE_ORIGINAL_ALIAS_MISSING_OR_AMBIGUOUS")
        return matches[0]

    def _value_ref(self, ref):
        value = self._read_ref(ref["file"])
        found, selected = _pointer(value, ref["json_pointer"])
        need(found, "COMMON_BASE_USED_VALUE_OR_USE_POINTER_MISSING")
        return {"value": copy.deepcopy(selected),
            "source_ref": self._local(ref["file"]), "json_pointer": ref["json_pointer"]}

    def load(self):
        admission = self.gate.receipt()
        self.base_binding = copy.deepcopy(admission["base_binding"])
        base = validate(self.base_binding, binding_schema(), "COMMON_BASE_FIXED_BINDING_SCHEMA")
        namespace = relative(base["namespace_relative_path"])
        relative(base["release_id"])
        need("/" not in base["release_id"] and namespace.as_posix() ==
             "authority/construction_release_projections/" + base["mode_id"] + "/" + base["release_id"],
             "COMMON_BASE_EXACT_MODE_LOCAL_RELEASE_NAMESPACE_REQUIRED")
        need(type(self.member_record_id) is str and self.member_record_id in
             admission["allowed_member_record_ids"], "COMMON_BASE_MEMBER_OUTSIDE_SCOPED_READ")
        need(self.consumer_use in admission["allowed_consumer_uses"],
             "COMMON_BASE_USE_OUTSIDE_SCOPED_READ")
        need(base["manifest"]["path"] == "release_manifest.json" and
             base["index"]["path"] == "material_index.json", "COMMON_BASE_FIXED_NORMAL_CONTROLS_REQUIRED")
        manifest = self._read("manifest", base["manifest"])
        validate(manifest, manifest_schema(), "COMMON_BASE_MANIFEST_SCHEMA")
        need(all(manifest[key] == base[key] for key in IDENTITY_KEYS) and
             manifest["producer_domain"] == base["producer_domain"],
             "COMMON_BASE_MANIFEST_OR_MODE_IDENTITY_MISMATCH")
        need(manifest["index_ref"] == base["index"], "COMMON_BASE_EXACT_INDEX_BINDING_REQUIRED")
        self.artifacts = {row["path"]: row for row in manifest["files"]}
        need(len(self.artifacts) == len(manifest["files"]), "COMMON_BASE_DUPLICATE_ARTIFACT_PATH")
        for name in self.artifacts:
            relative(name)
        need(base["manifest"]["path"] not in self.artifacts,
             "COMMON_BASE_MANIFEST_SELF_HASH_CYCLE_FORBIDDEN")
        self._inventory_ref(base["index"])
        for ref in manifest["original_release_refs"] + manifest["nonrevocation_refs"]:
            self._inventory_ref(ref)
        index = self._read("index", base["index"])
        validate(index, index_schema(), "COMMON_BASE_INDEX_SCHEMA")
        need(all(index[key] == base[key] for key in IDENTITY_KEYS),
             "COMMON_BASE_INDEX_OR_MODE_IDENTITY_MISMATCH")
        rows = index["members"]
        tuples = [canonical(row["object_identity"]) for row in rows]
        need(len(set(tuples)) == len(tuples), "COMMON_BASE_DUPLICATE_PERMANENT_TUPLE")
        selected = [row for row in rows if
                    row["object_identity"]["permanent_object_id"] == self.member_record_id]
        need(len(selected) == 1, "COMMON_BASE_EXACT_MEMBER_MEMBERSHIP_REQUIRED")
        selected = selected[0]
        member_ref = self._inventory_ref(selected["member_ref"])
        member = self._read("member", member_ref)
        validate(member, member_schema(), "COMMON_BASE_MEMBER_SCHEMA")
        need(all(member[key] == base[key] for key in IDENTITY_KEYS) and
             member["object_identity"] == selected["object_identity"] and
             member["canonical_slot_id"] == selected["canonical_slot_id"],
             "COMMON_BASE_PERMANENT_MEMBER_SLOT_OR_MODE_IDENTITY_MISMATCH")
        for key in ("original_release_refs", "original_member_refs", "original_profile_refs",
                    "original_review_refs"):
            for ref in member[key]:
                self._inventory_ref(ref)
        fields = {}
        for field in self.requested_fields:
            if field == "identity":
                fields[field] = {"status": "source_field_observed",
                    "value": copy.deepcopy(member["object_identity"]),
                    "source_ref": copy.deepcopy(self.pins["member"]),
                    "json_pointer": "/object_identity", "reason": None}
                continue
            facet = member["facets"][FACET_NAMES[field]]
            if facet["state"] != "available":
                fields[field] = {"status": facet["state"], "reason": facet["reason"],
                                 "value": None, "field_bindings": []}
                continue
            bindings = {}
            for binding in facet["field_bindings"]:
                field_id = binding["field_id"]
                need(field_id not in bindings, "COMMON_BASE_DUPLICATE_FACET_FIELD_ID")
                observed = self._value_ref(binding["value_ref"])
                uses = [self._value_ref(ref) for ref in binding["permitted_use_refs"]]
                limits = [self._value_ref(ref) for ref in binding.get("applicability_limit_refs", [])]
                bindings[field_id] = {**observed, "permitted_use_refs": uses,
                                     "applicability_limit_refs": limits}
            fields[field] = {"status": "source_field_observed", "reason": facet["reason"],
                "value": {key: copy.deepcopy(row["value"]) for key, row in bindings.items()},
                "field_bindings": bindings}
        semantic = self._environment_aliases(member) if "environment" in self.requested_fields else {}
        self.use_refs = {key: copy.deepcopy(admission[key]) for key in
                         ("root_read_admission_ref", "runtime_vector_ref")}
        self.record = {"schema_version": VIEW,
            "status": "fixture_field_view_non_evidence" if self.fixture else "accepted_scoped_source_read",
            "fixture_only": self.fixture, "member_record_id": self.member_record_id,
            "object_identity": copy.deepcopy(member["object_identity"]),
            "database_version": member["database_version"],
            "canonical_slot_id": member["canonical_slot_id"],
            "source_semantics": semantic,
            "semantic_aliases": {key: copy.deepcopy(self.pins[key]) for key in ENV_KEYS
                                 if key in self.pins},
            "source_review_refs": [self._local(ref) for ref in member["original_review_refs"]],
            "base_binding": copy.deepcopy(base), "base_identity_sha256": pin(canonical(base))["sha256"],
            "consumer_use": copy.deepcopy(self.consumer_use), "fields": fields,
            "fractional_source_numbers": "original_json_lexeme_strings",
            "use_refs": copy.deepcopy(self.use_refs), "scientific_ready": False,
            "calculation_use_admission_created": False, "effects": dict(NO_EFFECTS)}
        self.replay()
        return self

    def _environment_aliases(self, member):
        originals = [(ref, self._read_ref(ref)) for ref in member["original_member_refs"]]
        selected = [(ref, value) for ref, value in originals
                    if value.get("object_identity") == member["object_identity"] and
                    value.get("canonical_slot_id") == member["canonical_slot_id"] and
                    value.get("mode_id") == member["mode_id"] and
                    type(value.get("source_payload")) is dict]
        need(len(selected) == 1, "COMMON_BASE_EXACT_ORIGINAL_ENV_MEMBER_REQUIRED")
        source_member_ref, original = selected[0]
        self._read("source_member", source_member_ref)
        release_id = original["release_id"]
        manifests = [(ref, self._read_ref(ref)) for ref in member["original_release_refs"]]
        selected = [(ref, value) for ref, value in manifests
                    if value.get("release_id") == release_id and type(value.get("member_index")) is dict]
        need(len(selected) == 1, "COMMON_BASE_EXACT_ORIGINAL_ENV_MANIFEST_REQUIRED")
        manifest_ref, source_manifest = selected[0]
        self._read("source_manifest", manifest_ref)
        index_ref = self._original_alias(source_manifest["member_index"])
        self._read("source_index", index_ref)
        payload_ref = self._original_alias(original["source_payload"])
        payload = self._read("source_payload", payload_ref)
        need(payload.get("object_identity") == member["object_identity"] and
             payload.get("canonical_slot_id") == member["canonical_slot_id"] and
             payload.get("mode_id") == member["mode_id"],
             "COMMON_BASE_ORIGINAL_ENV_PAYLOAD_IDENTITY_DRIFT")
        profile_ref = self._original_alias(payload["environment"]["source_profile"])
        need(profile_ref in member["original_profile_refs"],
             "COMMON_BASE_ENV_PROFILE_NOT_IN_MEMBER_REFS")
        profile = self._read("source_profile", profile_ref)
        need(profile.get("identity", {}).get("permanent_id") == self.member_record_id,
             "COMMON_BASE_ORIGINAL_ENV_PROFILE_IDENTITY_DRIFT")
        for ref in member["original_review_refs"]:
            self._read("source_review:" + ref["path"], ref)
        return {"release_id": release_id, "release_version": source_manifest["release_subject_version"],
            "producer_domain": source_manifest["producer_domain"],
            "producer_commit": source_manifest["producer_commit"],
            "member_record_id": self.member_record_id,
            "member_sha256": self.pins["source_member"]["sha256"]}

    def replay(self):
        need(not self.closed, "COMMON_BASE_RETAINED_VIEW_ALREADY_CLOSED")
        self.gate.replay()

    def receipt(self):
        self.replay()
        return copy.deepcopy(self.record)

    def close(self):
        if not self.closed:
            try:
                self.gate.close()
            finally:
                self.closed = True

    def __enter__(self):
        self.replay()
        return self

    def __exit__(self, kind, error, tb):
        try:
            if error is None:
                self.replay()
        finally:
            self.close()


def read_member(member_record_id, requested_fields, consumer_use):
    """Fixed normal static-read intake; no caller-selected root or gate."""
    from new_model_execution_candidate_r1.admission import load_common_base_read_binding
    gate = load_common_base_read_binding()
    try:
        return RetainedMember(gate, member_record_id, requested_fields, consumer_use).load()
    except BaseException:
        gate.close()
        raise


def read_member_fixture(member_record_id, requested_fields, consumer_use, *,
                        fixture_root, base_binding, evidence_class):
    """Explicit synthetic-only mechanism in a unique repository-external root."""
    from contextlib import ExitStack
    from eco_service_intake_candidate.file_custody import HeldFiles
    root = no_reparse(Path(fixture_root))
    need(evidence_class == FIXTURE_CLASS and root.is_absolute() and root.is_dir() and
         root.name.startswith("mas_common_base_fixture_") and root != _workspace() and
         _workspace() not in root.parents and root not in _workspace().parents,
         "COMMON_BASE_EXTERNAL_UNIQUE_SYNTHETIC_FIXTURE_REQUIRED")

    class FixtureGate:
        def __init__(self):
            self.stack, self.files, self.raw = ExitStack(), [], {}

        def read(self, ref):
            name = ref["relative_path"]
            if name not in self.raw:
                held = self.stack.enter_context(HeldFiles(root, [name]))
                self.files.append(held)
                self.raw[name] = held.raw[name]
            raw = self.raw[name]
            need(pin(raw) == {key: ref[key] for key in ("bytes", "sha256")},
                 "COMMON_BASE_FIXTURE_SOURCE_BYTES_DRIFT")
            return raw

        def replay(self):
            for held in self.files:
                held.replay()

        def receipt(self):
            return {"base_binding": base_binding, "allowed_member_record_ids": [member_record_id],
                "allowed_consumer_uses": [consumer_use],
                "root_read_admission_ref": {"fixture_only": True},
                "runtime_vector_ref": {"fixture_only": True}}

        def close(self):
            self.stack.close()

    gate = FixtureGate()
    try:
        return RetainedMember(gate, member_record_id, requested_fields, consumer_use, fixture=True).load()
    except BaseException:
        gate.close()
        raise
