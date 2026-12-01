"""Independent service-family transport proposal using existing custody rules."""
from __future__ import annotations

import hashlib
import json
import re
from typing import Any

import eco_service_profile as profile_source
from jsonschema import Draft202012Validator

FAMILY = "material_mode_eco_service_profile"
CONTRACT = "mas-eco-service-full-payload-intake/1.0-source-candidate"
MANIFEST_SCHEMA = "construction-eco-service-release-manifest/1.0-source-candidate"
INDEX_SCHEMA = "construction-eco-service-member-index/1.0-source-candidate"
EPOCH = "mas-framework-contract-epoch/1.0"
MODE = "material_mode"
PATH = "path_b"
ECO_ROLE = "economic_performance_screening_agent"
ENVELOPE_PATH = "transport_envelope.json"
MANIFEST_PATH = "release_manifest.json"
INDEX_PATH = "service_member_index.json"
INTAKE_PATH = "_mas_service_intake.json"
SUBJECT_ID = re.compile(r"ECO-SERVICE-[A-Za-z0-9][A-Za-z0-9._-]*\Z")
HEX = re.compile(r"[a-f0-9]{64}\Z")
PROFILE_SOURCE_PIN = {'bytes': 28001, 'sha256': '0c1a6a536403a693e48ec133741d60b0ec760f8a455f83639180f43d8680ab4e'}
PROFILE_SCHEMA_SHA256 = "04414ce17e40efaca37d0070e0d29b4b0dc9a53907ecfcf9d30990955559e606"


class ECOServiceIntakeError(ValueError):
    def __init__(self, reason_code: str, detail: str | None = None):
        self.reason_code = self.code = reason_code
        self.detail = detail
        super().__init__(reason_code if detail is None else reason_code + ":" + detail)


def need(value, code, detail=None):
    if not value:
        raise ECOServiceIntakeError(code, detail)


def canonical(value: Any) -> bytes:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, allow_nan=False,
                      separators=(",", ":")).encode("utf-8")


def sha(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def custody():
    # Exact original module loader retains and replays its Source descriptor.
    # Its fixed 20/6-family validator is deliberately NOT broadened or invoked.
    return profile_source._existing_custody()


def strict(raw, label):
    try:
        return custody()._strict_object(raw, label=label)
    except ValueError as error:
        raise ECOServiceIntakeError("STRICT_JSON_INVALID", label) from error


def digest(value):
    need(type(value) is str and bool(HEX.fullmatch(value)), "EXPECTED_SHA256_REQUIRED")
    return value


def object_schema(properties):
    return {"type": "object", "properties": properties, "required": list(properties), "additionalProperties": False}


def transport_schemas():
    text = {"type": "string", "minLength": 1}
    hash_schema = {"type": "string", "pattern": "^[a-f0-9]{64}$"}
    header = {"family": {"const": FAMILY}, "mode_id": {"const": MODE}, "workflow_path": {"const": PATH},
        "contract_epoch": {"const": EPOCH}, "release_id": text,
        "producer_domain": {"const": "construction_options_library"},
        "producer_commit": {"type": "string", "pattern": "^[a-f0-9]{40}$"},
        "profile_schema_version": {"const": profile_source.PROFILE_SCHEMA},
        "fixture_only": {"type": "boolean"}, "formal_readiness_claimed": {"const": False}}
    descriptor = object_schema({"path": text, "sha256": hash_schema, "bytes": {"type": "integer", "minimum": 1},
        "member_record_id": {"type": "string", "pattern": "^ECO-SERVICE-[A-Za-z0-9][A-Za-z0-9._-]*$"},
        "subject_version": text, "profile_id": text, "profile_version": text, "content_sha256": hash_schema,
        "service_type": {"enum": ["scaffolding", "whole_wall_demolition", "disposal", "maintenance"]}})
    manifest = object_schema({**header, "schema_version": {"const": MANIFEST_SCHEMA},
        "member_index_path": {"const": INDEX_PATH}, "member_index_sha256": hash_schema,
        "member_count": {"type": "integer", "minimum": 1}, "claim_ceiling": text})
    index = object_schema({**header, "schema_version": {"const": INDEX_SCHEMA},
        "members": {"type": "array", "minItems": 1, "items": descriptor}})
    envelope = object_schema({"schema_version": {"const": profile_source.ENVELOPE_SCHEMA},
        "mode_id": {"const": MODE}, "release_id": text,
        "producer_domain": header["producer_domain"], "producer_commit": header["producer_commit"],
        "source_manifest_schema_version": {"const": MANIFEST_SCHEMA}, "source_manifest_path": {"const": MANIFEST_PATH},
        "source_manifest_sha256": hash_schema, "source_index_path": {"const": INDEX_PATH}, "source_index_sha256": hash_schema,
        "member_set_sha256": hash_schema, "member_count": {"type": "integer", "minimum": 1},
        "fixture_only": {"type": "boolean"}, "publication_state": {"enum": ["synthetic_control_gate_non_evidence", "construction_owner_reviewed_immutable_release"]},
        "claim_ceiling": text})
    return {name: {"$schema": "https://json-schema.org/draft/2020-12/schema", "$id": "urn:mas:candidate:eco-service:" + name,
        "$comment": "Inactive service family; exact owner adoption is required. Profile schema remains separately owned.", **body}
        for name, body in (("manifest", manifest), ("index", index), ("envelope", envelope))}


def validate_shape(value, schema, code):
    errors = list(Draft202012Validator(schema).iter_errors(value))
    need(not errors, code, None if not errors else "/" + "/".join(map(str, errors[0].absolute_path)))


def reject_project_context(value):
    forbidden = {"project_duration_assumption", "project_duration_weeks", "installation_duration_weeks",
        "replacement_duration_weeks", "demolition_duration_weeks", "installation_weeks", "replacement_weeks", "demolition_weeks",
        "project_discount_rate", "project_discount_context", "project_quantity", "project_quantities", "eligible_installed_c0",
        "installed_c0", "c0", "r", "project_c0", "project_r", "project_real_discount_rate",
        "replacement_schedule", "project_context", "model_occurrence", "project_candidate"}
    normalized = lambda key: re.sub(r"[^a-z0-9]", "", key.casefold())
    forbidden = {normalized(key) for key in forbidden}
    if isinstance(value, dict):
        if type(value.get("name")) is str and normalized(value["name"]) in {"c0", "r"}:
            need(value.get("value_as_declared") is None, "PROJECT_CONTEXT_IN_STATIC_SOURCE", value["name"])
        for key, item in value.items():
            folded = normalized(key)
            need(folded not in forbidden and (not folded.startswith("project") or folded == "projectassumptioncycle"),
                 "PROJECT_CONTEXT_IN_STATIC_SOURCE", key)
            if folded == "projectassumptioncycle":
                need(type(item) is dict and not any(v is not None for v in item.values()), "PROJECT_CONTEXT_IN_STATIC_SOURCE", key)
            if key == "origin":
                need(item != "project_assumption", "PROJECT_CONTEXT_IN_STATIC_SOURCE", key)
            if key == "status":
                need(item != "project_assumption_only", "PROJECT_CONTEXT_IN_STATIC_SOURCE", key)
            reject_project_context(item)
    elif isinstance(value, list):
        for item in value:
            reject_project_context(item)


def validate_profile(raw, descriptor, request, *, fixture_only):
    p = strict(raw, "service_profile")
    reject_project_context(p)
    need(p.get("mode_id") == MODE and p.get("workflow_path") == PATH, "SERVICE_MODE_OR_PATH_MISMATCH")
    subject = p.get("subject", {})
    need(type(subject.get("id")) is str and bool(SUBJECT_ID.fullmatch(subject["id"])), "SERVICE_IDENTITY_INVALID")
    need(p.get("formal_readiness_claimed") is False, "FORMAL_CLAIM_FORBIDDEN")
    need(p.get("fixture_only") is fixture_only, "FIXTURE_STATE_MISMATCH")
    review = p.get("review_binding", {})
    need(review.get("state") == "signed" and review.get("final_decision") == "accepted", "FINAL_REVIEW_REQUIRED")
    validate_shape(p, profile_source.eco_service_profile_schema(), "PROFILE_SCHEMA_INVALID")
    inspected = profile_source.inspect_eco_service_profile_candidate(p)
    need(inspected["shape_valid"], "PROFILE_CONTENT_OR_REVIEW_BINDING_INVALID")
    release = p["release_binding"]
    need(release["state"] == "issued" and release["release_id"] == request["release_id"]
         and release["producer_commit"] == request["producer_commit"]
         and release["member_record_id"] == subject["id"] and release["member_path"] == descriptor["path"], "MEMBER_RELEASE_BINDING_MISMATCH")
    expected = {"member_record_id": subject["id"], "subject_version": subject["version"], "profile_id": p["profile_id"],
        "profile_version": p["profile_version"], "content_sha256": subject["content_sha256"], "service_type": p["content"]["service_type"]}
    need(all(descriptor[key] == value for key, value in expected.items()), "MEMBER_IDENTITY_BINDING_MISMATCH")
    return p


def validate_payload(files, request, *, fixture_only):
    need(sha(files[ENVELOPE_PATH]) == digest(request["expected_envelope_sha256"]), "ENVELOPE_HASH_MISMATCH")
    need(sha(files[MANIFEST_PATH]) == digest(request["expected_manifest_sha256"]), "MANIFEST_HASH_MISMATCH")
    envelope, manifest, index = (strict(files[path], path) for path in (ENVELOPE_PATH, MANIFEST_PATH, INDEX_PATH))
    schemas = transport_schemas()
    for value, schema_name in ((envelope, "envelope"), (manifest, "manifest"), (index, "index")):
        if schema_name != "envelope":
            need(value.get("family") == FAMILY, "SERVICE_FAMILY_MISMATCH")
        need(value.get("mode_id") == MODE, "SERVICE_MODE_OR_PATH_MISMATCH")
        need(value.get("fixture_only") is fixture_only, "FIXTURE_STATE_MISMATCH")
        if schema_name == "index" and type(value.get("members")) is list:
            for row in value["members"]:
                member_id = row.get("member_record_id") if type(row) is dict else None
                need(type(member_id) is str and bool(SUBJECT_ID.fullmatch(member_id)), "SERVICE_IDENTITY_INVALID")
        validate_shape(value, schemas[schema_name], "TRANSPORT_SCHEMA_INVALID")
        need(value["release_id"] == request["release_id"], "RELEASE_IDENTITY_MISMATCH")
        need(value["producer_commit"] == envelope["producer_commit"], "PRODUCER_COMMIT_MISMATCH")
    need(envelope["source_manifest_sha256"] == sha(files[MANIFEST_PATH]), "MANIFEST_HASH_MISMATCH")
    need(envelope["source_index_sha256"] == manifest["member_index_sha256"] == sha(files[INDEX_PATH]), "INDEX_HASH_MISMATCH")
    publication = "synthetic_control_gate_non_evidence" if fixture_only else "construction_owner_reviewed_immutable_release"
    need(envelope["publication_state"] == publication, "PUBLICATION_STATE_MISMATCH")
    descriptors = index["members"]
    need(len(descriptors) == envelope["member_count"] == manifest["member_count"], "MEMBER_COUNT_MISMATCH")
    members = [d["member_record_id"] for d in descriptors]
    need(len(set(members)) == len(members), "DUPLICATE_MEMBER_IDENTITY")
    paths = [d["path"] for d in descriptors]
    need(len({p.casefold() for p in paths}) == len(paths), "DUPLICATE_MEMBER_PATH")
    for d in descriptors:
        need(bool(SUBJECT_ID.fullmatch(d["member_record_id"])), "SERVICE_IDENTITY_INVALID")
        need(d["path"] == "services/" + d["member_record_id"] + ".json", "SERVICE_MEMBER_PATH_INVALID")
    need(set(files) == {ENVELOPE_PATH, MANIFEST_PATH, INDEX_PATH, *paths}, "MEMBER_SET_MISMATCH")
    original_custody = custody()
    need(original_custody.compute_member_set_sha256(descriptors) == envelope["member_set_sha256"], "MEMBER_SET_HASH_MISMATCH")
    full_request = {**request, "producer_commit": envelope["producer_commit"]}
    profiles = {}
    for descriptor in descriptors:
        member_raw = files[descriptor["path"]]
        need(len(member_raw) == descriptor["bytes"] and sha(member_raw) == descriptor["sha256"], "MEMBER_HASH_MISMATCH")
        profiles[descriptor["member_record_id"]] = validate_profile(member_raw, descriptor, full_request, fixture_only=fixture_only)
    bundle_sha = sha(canonical([{ "path": path, "bytes": len(value), "sha256": sha(value)} for path, value in sorted(files.items())]))
    return {"envelope": envelope, "manifest": manifest, "index": index, "profiles": profiles, "bundle_sha256": bundle_sha}
