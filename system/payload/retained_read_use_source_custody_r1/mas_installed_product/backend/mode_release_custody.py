"""Pure, fail-closed custody validation for Mode-bound Construction releases.

This module owns no Construction evidence and performs no calculation.  It
validates the Structure-owned transport envelope, binds the exact source
manifest/index/member bytes, and derives the canonical local Mode namespace.
Production callers still require a separate Structure registration before any
calculation input can be admitted.
"""

from __future__ import annotations

from copy import deepcopy
from dataclasses import dataclass, field
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
from typing import Any, Mapping, Sequence


ENVELOPE_SCHEMA_VERSION = "construction-mode-release-envelope/1.0"
CONTRACT_ID = "structure-mode-release-namespace-1.2.0"
PRODUCER_DOMAIN = "construction_options_library"
MODE_RELEASE_PARENT = Path("authority") / "construction_release_projections"

_SHA256 = re.compile(r"[0-9a-f]{64}\Z")
_COMMIT = re.compile(r"[0-9a-f]{40}\Z")
_RELEASE_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,191}\Z")
_ENVELOPE_FIELDS = {
    "schema_version",
    "mode_id",
    "release_id",
    "producer_domain",
    "producer_commit",
    "source_manifest_schema_version",
    "source_manifest_path",
    "source_manifest_sha256",
    "source_index_path",
    "source_index_sha256",
    "member_set_sha256",
    "member_count",
    "fixture_only",
    "publication_state",
    "claim_ceiling",
}
_MODE_CONFIG: dict[str, dict[str, Any]] = {
    "material_mode": {
        "member_count": 20,
        "manifest_schema": "mas-material-mode-env-eco-release/1.0",
        "index_schema": "mas-material-mode-env-eco-member-index/1.0",
        "member_schema": "mas-material-mode-env-eco-member/1.0",
        "index_path": "member_index.json",
        "manifest_index_path_field": "member_index_path",
        "manifest_index_sha_field": "member_index_sha256",
    },
    "component_mode": {
        "member_count": 6,
        "manifest_schema": "mas-component-mode-revit-demo-release/1.1",
        "index_schema": "mas-component-mode-revit-demo-index/1.1",
        "member_schema": "mas-component-mode-complete-option-member/1.1",
        "index_path": "index.json",
        "manifest_index_path_field": "index_path",
        "manifest_index_sha_field": "index_sha256",
    },
}


class ModeReleaseCustodyRefusal(ValueError):
    """Fail-closed refusal carrying a stable machine-readable reason code."""

    def __init__(self, reason_code: str, detail: str | None = None):
        super().__init__(reason_code if detail is None else f"{reason_code}:{detail}")
        self.reason_code = reason_code
        self.detail = detail


def _fail(reason_code: str, detail: str | None = None) -> None:
    raise ModeReleaseCustodyRefusal(reason_code, detail)


def sha256_bytes(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def _reject_json_constant(value: str) -> None:
    _fail("non_finite_json_value_forbidden", value)


def _strict_object(raw: bytes, *, label: str) -> dict[str, Any]:
    if not isinstance(raw, bytes):
        _fail("json_bytes_required", label)

    def pairs_hook(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
        value: dict[str, Any] = {}
        for key, item in pairs:
            if key in value:
                _fail("duplicate_json_key", f"{label}:{key}")
            value[key] = item
        return value

    try:
        value = json.loads(
            raw.decode("utf-8"),
            object_pairs_hook=pairs_hook,
            parse_constant=_reject_json_constant,
        )
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ModeReleaseCustodyRefusal("json_object_invalid", label) from exc
    if not isinstance(value, dict):
        _fail("json_object_required", label)
    return value


def _require_exact_fields(value: Mapping[str, Any], expected: set[str], label: str) -> None:
    actual = set(value)
    if actual != expected:
        missing = sorted(expected - actual)
        extra = sorted(actual - expected)
        _fail("field_set_invalid", f"{label}:missing={missing}:extra={extra}")


def _validate_sha(value: object, label: str) -> str:
    if not isinstance(value, str) or not _SHA256.fullmatch(value):
        _fail("lowercase_sha256_required", label)
    return value


def _validate_commit(value: object) -> str:
    if not isinstance(value, str) or not _COMMIT.fullmatch(value):
        _fail("producer_commit_invalid")
    return value


def validate_mode_id(mode_id: object) -> str:
    if not isinstance(mode_id, str) or mode_id not in _MODE_CONFIG:
        _fail("mode_id_invalid")
    return mode_id


def validate_release_id(release_id: object) -> str:
    if not isinstance(release_id, str) or not _RELEASE_ID.fullmatch(release_id):
        _fail("release_id_invalid")
    if release_id.casefold() == "latest":
        _fail("automatic_latest_forbidden")
    return release_id


def _validate_member_path(value: object) -> str:
    if not isinstance(value, str) or not value:
        _fail("member_path_invalid")
    if "\\" in value or ":" in value or value.startswith("/"):
        _fail("member_path_escape_forbidden", value)
    try:
        value.encode("utf-8", errors="strict")
    except UnicodeEncodeError as exc:
        raise ModeReleaseCustodyRefusal("member_path_utf8_invalid", value) from exc
    parts = PurePosixPath(value).parts
    if not parts or any(part in {"", ".", ".."} for part in parts):
        _fail("member_path_escape_forbidden", value)
    if PurePosixPath(value).as_posix() != value:
        _fail("member_path_not_canonical", value)
    return value


def member_set_preimage(descriptors: Sequence[Mapping[str, Any]]) -> bytes:
    """Return the normative canonical member-set preimage from contract 1.2."""

    if isinstance(descriptors, (str, bytes)) or not isinstance(descriptors, Sequence):
        _fail("member_descriptor_sequence_required")
    canonical: list[dict[str, str]] = []
    seen_paths: set[str] = set()
    for descriptor in descriptors:
        if not isinstance(descriptor, Mapping):
            _fail("member_descriptor_object_required")
        path = _validate_member_path(descriptor.get("path"))
        digest = _validate_sha(descriptor.get("sha256"), f"member:{path}")
        if path in seen_paths:
            _fail("duplicate_member_path", path)
        seen_paths.add(path)
        canonical.append({"path": path, "sha256": digest})
    canonical.sort(key=lambda item: item["path"])
    try:
        serialized = json.dumps(
            canonical,
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
            allow_nan=False,
        )
    except (TypeError, ValueError) as exc:
        raise ModeReleaseCustodyRefusal("member_set_canonicalization_failed") from exc
    return (serialized + "\n").encode("utf-8")


def compute_member_set_sha256(descriptors: Sequence[Mapping[str, Any]]) -> str:
    return sha256_bytes(member_set_preimage(descriptors))


def mode_namespace_path(repository_root: Path, *, mode_id: str, release_id: str) -> Path:
    """Derive one production namespace; callers cannot supply its parent root."""

    mode_id = validate_mode_id(mode_id)
    release_id = validate_release_id(release_id)
    return Path(repository_root) / MODE_RELEASE_PARENT / mode_id / release_id


@dataclass(frozen=True)
class ValidatedModeReleaseEnvelope:
    mode_id: str
    release_id: str
    producer_commit: str
    member_set_sha256: str
    fixture_only: bool
    _envelope_bytes: bytes = field(repr=False)
    _manifest_bytes: bytes = field(repr=False)
    _index_bytes: bytes = field(repr=False)

    @property
    def envelope(self) -> dict[str, Any]:
        return deepcopy(_strict_object(self._envelope_bytes, label="sealed_envelope"))

    @property
    def manifest(self) -> dict[str, Any]:
        return deepcopy(_strict_object(self._manifest_bytes, label="sealed_manifest"))

    @property
    def index(self) -> dict[str, Any]:
        return deepcopy(_strict_object(self._index_bytes, label="sealed_index"))


def validate_transport_envelope(
    *,
    envelope_bytes: bytes,
    manifest_bytes: bytes,
    index_bytes: bytes,
    member_bytes_by_path: Mapping[str, bytes],
    expected_mode_id: str,
    expected_release_id: str,
    expected_fixture: bool,
) -> ValidatedModeReleaseEnvelope:
    """Validate an exact Mode release custody envelope and all bound bytes."""

    expected_mode_id = validate_mode_id(expected_mode_id)
    expected_release_id = validate_release_id(expected_release_id)
    if not isinstance(expected_fixture, bool):
        _fail("fixture_expectation_boolean_required")
    config = _MODE_CONFIG[expected_mode_id]

    envelope = _strict_object(envelope_bytes, label="transport_envelope")
    _require_exact_fields(envelope, _ENVELOPE_FIELDS, "transport_envelope")
    if envelope.get("schema_version") != ENVELOPE_SCHEMA_VERSION:
        _fail("transport_envelope_schema_invalid")
    if envelope.get("mode_id") != expected_mode_id:
        _fail("transport_envelope_mode_mismatch")
    if envelope.get("release_id") != expected_release_id:
        _fail("transport_envelope_release_mismatch")
    if envelope.get("producer_domain") != PRODUCER_DOMAIN:
        _fail("producer_domain_invalid")
    producer_commit = _validate_commit(envelope.get("producer_commit"))
    if envelope.get("source_manifest_schema_version") != config["manifest_schema"]:
        _fail("source_manifest_schema_not_current_for_mode")
    if envelope.get("source_manifest_path") != "release_manifest.json":
        _fail("source_manifest_path_invalid")
    if envelope.get("source_index_path") != config["index_path"]:
        _fail("source_index_path_invalid")
    if envelope.get("member_count") != config["member_count"]:
        _fail("mode_member_count_invalid")
    if envelope.get("fixture_only") is not expected_fixture:
        _fail("fixture_state_mismatch")
    publication = (
        "synthetic_control_gate_non_evidence"
        if expected_fixture
        else "construction_owner_reviewed_immutable_release"
    )
    if envelope.get("publication_state") != publication:
        _fail("publication_state_invalid")
    if not isinstance(envelope.get("claim_ceiling"), str) or not envelope["claim_ceiling"]:
        _fail("claim_ceiling_required")
    if sha256_bytes(manifest_bytes) != _validate_sha(
        envelope.get("source_manifest_sha256"), "source_manifest_sha256"
    ):
        _fail("source_manifest_hash_mismatch")
    if sha256_bytes(index_bytes) != _validate_sha(
        envelope.get("source_index_sha256"), "source_index_sha256"
    ):
        _fail("source_index_hash_mismatch")

    manifest = _strict_object(manifest_bytes, label="source_manifest")
    index = _strict_object(index_bytes, label="source_index")
    if "mode" in manifest or "mode" in index:
        _fail("legacy_mode_field_forbidden")
    if manifest.get("schema_version") != config["manifest_schema"]:
        _fail("source_manifest_schema_mismatch")
    if index.get("schema_version") != config["index_schema"]:
        _fail("source_index_schema_mismatch")
    for label, value in (("manifest", manifest), ("index", index)):
        if value.get("mode_id") != expected_mode_id:
            _fail("source_mode_id_mismatch", label)
        if value.get("release_id") != expected_release_id:
            _fail("source_release_id_mismatch", label)
        if value.get("producer_commit") != producer_commit:
            _fail("source_producer_commit_mismatch", label)
    if manifest.get("producer_domain") != PRODUCER_DOMAIN:
        _fail("source_producer_domain_mismatch")
    if manifest.get(config["manifest_index_path_field"]) != config["index_path"]:
        _fail("source_manifest_index_path_mismatch")
    if manifest.get(config["manifest_index_sha_field"]) != sha256_bytes(index_bytes):
        _fail("source_manifest_index_hash_mismatch")

    descriptors = index.get("members")
    if not isinstance(descriptors, list) or len(descriptors) != config["member_count"]:
        _fail("source_member_descriptor_count_invalid")
    computed_set_sha = compute_member_set_sha256(descriptors)
    expected_set_sha = _validate_sha(envelope.get("member_set_sha256"), "member_set_sha256")
    if computed_set_sha != expected_set_sha:
        _fail("member_set_sha256_mismatch")

    expected_paths = {str(item.get("path")) for item in descriptors}
    if set(member_bytes_by_path) != expected_paths:
        _fail("source_member_set_mismatch")
    for descriptor in descriptors:
        path = _validate_member_path(descriptor.get("path"))
        raw = member_bytes_by_path.get(path)
        if not isinstance(raw, bytes):
            _fail("source_member_bytes_required", path)
        if sha256_bytes(raw) != _validate_sha(descriptor.get("sha256"), f"member:{path}"):
            _fail("source_member_hash_mismatch", path)
        member = _strict_object(raw, label=f"member:{path}")
        if "mode" in member:
            _fail("legacy_mode_field_forbidden", path)
        if member.get("schema_version") != config["member_schema"]:
            _fail("source_member_schema_mismatch", path)
        if member.get("mode_id") != expected_mode_id:
            _fail("source_mode_id_mismatch", path)
        if member.get("release_id") != expected_release_id:
            _fail("source_release_id_mismatch", path)
        if member.get("producer_commit") != producer_commit:
            _fail("source_producer_commit_mismatch", path)

    return ValidatedModeReleaseEnvelope(
        mode_id=expected_mode_id,
        release_id=expected_release_id,
        producer_commit=producer_commit,
        member_set_sha256=computed_set_sha,
        fixture_only=expected_fixture,
        _envelope_bytes=bytes(envelope_bytes),
        _manifest_bytes=bytes(manifest_bytes),
        _index_bytes=bytes(index_bytes),
    )


__all__ = [
    "CONTRACT_ID",
    "ENVELOPE_SCHEMA_VERSION",
    "MODE_RELEASE_PARENT",
    "ModeReleaseCustodyRefusal",
    "ValidatedModeReleaseEnvelope",
    "compute_member_set_sha256",
    "member_set_preimage",
    "mode_namespace_path",
    "sha256_bytes",
    "validate_mode_id",
    "validate_release_id",
    "validate_transport_envelope",
]
