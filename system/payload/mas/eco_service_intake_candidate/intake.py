"""One engine for current-owner intake/admission/readback and explicit fixtures.

There is no production caller-selected root, raw payload, port setter, admission
boolean, or current override. The fixed existing owner module is the only export
anchor; it must authenticate the exact Structure/Root bridge and its original
custody/review/admission adapter. Export presence is not that authentication.
"""
from __future__ import annotations

from contextlib import contextmanager
from dataclasses import dataclass
import inspect
import os
from pathlib import Path
from types import MappingProxyType
from typing import Protocol
import uuid

from .contracts import (CONTRACT, EPOCH, FAMILY, MODE, PATH, ECO_ROLE, ENVELOPE_PATH, MANIFEST_PATH, INDEX_PATH,
    INTAKE_PATH, PROFILE_SCHEMA_SHA256, PROFILE_SOURCE_PIN, MANIFEST_SCHEMA, INDEX_SCHEMA, canonical, custody, digest, need,
    profile_source, sha, strict, transport_schemas, validate_payload, ECOServiceIntakeError)
from .file_custody import HeldFiles, exact_tree, no_reparse, relative

OWNER_EXPORT = "resolve_current_eco_service_owner"


@dataclass(frozen=True)
class OwnerBinding:
    """Adapter output after ORIGINAL owner authentication, not a user token.

    This is a private integration DTO; constructing it does not authenticate a
    caller. Only the fixed original-owner resolver may supply a production port.
    """
    request: object
    source_directory: Path
    local_root: Path
    fixture_only: bool
    bridge_ref: str
    family: str = FAMILY
    mode_id: str = MODE
    workflow_path: str = PATH
    contract_epoch: str = EPOCH
    profile_schema_sha256: str = PROFILE_SCHEMA_SHA256


class OriginalOwnerAdapter(Protocol):
    """Bridge methods belong to existing owning custody/admission, not a registry.

    verify_current_bridge MUST verify exact current registration, Source/schema
    pins, nonrevocation and original owner/custody before returning OwnerBinding.
    verify_member_review MUST verify original single final review/signature and
    locked source/use scope. A signed-looking JSON field cannot implement this.
    admit_local and require_admission use the existing MAS owner admission seam;
    neither the engine nor a file's presence creates production admission.
    """
    def verify_current_bridge(self, request, candidate_source_refs) -> OwnerBinding: ...
    def verify_member_review(self, binding, descriptor, original_profile_raw): ...
    def admit_local(self, binding, payload, local_path): ...
    def require_admission(self, binding, payload, local_path): ...
    def authenticated_role(self) -> str: ...


def _request(release_id, expected_envelope_sha256, expected_manifest_sha256):
    try:
        custody().validate_release_id(release_id)
    except ValueError as error:
        raise ECOServiceIntakeError("RELEASE_IDENTITY_INVALID") from error
    return MappingProxyType({"release_id": release_id, "expected_envelope_sha256": digest(expected_envelope_sha256),
        "expected_manifest_sha256": digest(expected_manifest_sha256)})


def _source_refs():
    # Explicit finite Source set, never a directory scan or current selector.
    root = Path(__file__).resolve().parent
    names = ("__init__.py", "contracts.py", "file_custody.py", "intake.py", "schema/manifest.schema.json",
        "schema/index.schema.json", "schema/envelope.schema.json")
    originals = ("eco_service_profile.py", "eco_service_profile_r1.schema.json")
    with HeldFiles(root, names) as held, HeldFiles(root.parent, originals) as original:
        code_raw, schema_raw = (original.raw[name] for name in originals)
        need(len(code_raw) == PROFILE_SOURCE_PIN["bytes"] and sha(code_raw) == PROFILE_SOURCE_PIN["sha256"], "EXISTING_PROFILE_SOURCE_PIN_MISMATCH")
        need(sha(schema_raw) == PROFILE_SCHEMA_SHA256 and strict(schema_raw, "existing_profile_schema") == profile_source.eco_service_profile_schema(), "EXISTING_PROFILE_SCHEMA_PIN_MISMATCH")
        for name, schema in transport_schemas().items():
            need(strict(held.raw["schema/" + name + ".schema.json"], "candidate_schema") == schema, "CANDIDATE_SCHEMA_SOURCE_MISMATCH")
        refs = [{"path": str(root / name), "bytes": len(held.raw[name]), "sha256": sha(held.raw[name])} for name in names]
        refs += [{"path": str(root.parent / name), "bytes": len(original.raw[name]), "sha256": sha(original.raw[name])} for name in originals]
        return tuple(refs)


def _resolve_current_owner(request) -> OriginalOwnerAdapter:
    """Fixed legitimate owner anchor; no alternate/legacy resolver or setter.

    The future export must itself be part of an exact qualified owner bridge.
    Its returned adapter authenticates that bridge again against candidate pins.
    Source-only callers cannot install an adapter via this public API.
    """
    resolver = getattr(profile_source, OWNER_EXPORT, None)
    need(resolver is not None, "CURRENT_ECO_SERVICE_PROFILE_NOT_BOUND")
    need(inspect.isfunction(resolver) and resolver.__globals__ is vars(profile_source), "OWNER_RESOLVER_ORIGIN_INVALID")
    return resolver(request=request, family=FAMILY, consumer_contract=CONTRACT,
                    candidate_source_refs=_source_refs())


def _check_binding(owner, request):
    need(all(callable(getattr(owner, name, None)) for name in ("verify_current_bridge", "verify_member_review",
        "admit_local", "require_admission", "authenticated_role")), "ORIGINAL_OWNER_ADAPTER_REQUIRED")
    binding = owner.verify_current_bridge(request, _source_refs())
    need(type(binding) is OwnerBinding, "ORIGINAL_OWNER_BINDING_REQUIRED")
    need(dict(binding.request) == dict(request), "OWNER_REQUEST_BINDING_MISMATCH")
    need(binding.family == FAMILY and binding.mode_id == MODE and binding.workflow_path == PATH
         and binding.contract_epoch == EPOCH and binding.profile_schema_sha256 == PROFILE_SCHEMA_SHA256, "OWNER_FAMILY_SCHEMA_BINDING_MISMATCH")
    need(type(binding.fixture_only) is bool, "OWNER_FIXTURE_STATE_INVALID")
    need(type(binding.bridge_ref) is str and bool(binding.bridge_ref), "OWNER_BRIDGE_REFERENCE_REQUIRED")
    need(binding.fixture_only or binding.local_root == profile_source._workspace(), "PRODUCTION_FIXED_NAMESPACE_REQUIRED")
    no_reparse(binding.source_directory)
    no_reparse(binding.local_root)
    return binding


def _target(binding):
    target = custody().mode_namespace_path(binding.local_root, mode_id=MODE, release_id=binding.request["release_id"])
    return no_reparse(target)


@contextmanager
def _payload_handles(root, request, *, fixture_only, with_intake=False):
    """Control/index/member descriptors all remain held during the owner call."""
    with HeldFiles(root, (ENVELOPE_PATH, MANIFEST_PATH, INDEX_PATH)) as controls:
        index = strict(controls.raw[INDEX_PATH], "source_index")
        rows = index.get("members")
        need(type(rows) is list and rows, "MEMBER_SET_MISMATCH")
        need(all(type(row) is dict and type(row.get("path")) is str for row in rows), "TRANSPORT_SCHEMA_INVALID")
        names = [str(relative(row["path"])) for row in rows]
        need(len({name.casefold() for name in names}) == len(names), "DUPLICATE_MEMBER_PATH")
        extra = [INTAKE_PATH] if with_intake else []
        exact_tree(root, [ENVELOPE_PATH, MANIFEST_PATH, INDEX_PATH, *names, *extra])
        with HeldFiles(root, [*names, *extra]) as members:
            files = {**controls.raw, **{name: members.raw[name] for name in names}}
            payload = validate_payload(files, request, fixture_only=fixture_only)
            if with_intake:
                need(members.raw[INTAKE_PATH] == _intake_bytes(request, payload, fixture_only), "LOCAL_INTAKE_BINDING_MISMATCH")
            yield payload, files, controls.observations() + members.observations()


def _intake_bytes(request, payload, fixture_only):
    return canonical({"schema_version": CONTRACT, "family": FAMILY, "mode_id": MODE, "workflow_path": PATH,
        **dict(request), "bundle_sha256": payload["bundle_sha256"], "fixture_only": fixture_only,
        "local_release_admitted": False, "accepted_scientific_input": False, "runtime_execution_authorized": False})


def _verify_reviews(owner, binding, payload, files):
    for descriptor in payload["index"]["members"]:
        owner.verify_member_review(binding, descriptor, files[descriptor["path"]])


def _summary(binding, payload, *, status, path, admitted=False):
    return {"status": status, "family": FAMILY, "mode_id": MODE, "workflow_path": PATH,
        **dict(binding.request), "bundle_sha256": payload["bundle_sha256"],
        "member_set_sha256": payload["envelope"]["member_set_sha256"], "member_count": len(payload["profiles"]),
        "local_release_path": str(path), "owner_bridge_ref": binding.bridge_ref,
        "fixture_only": binding.fixture_only, "fixture_local_admitted": admitted and binding.fixture_only,
        "local_release_admitted": admitted and not binding.fixture_only,
        "current_bound": not binding.fixture_only, "accepted_scientific_input": False,
        "runtime_execution_authorized": False, "ECO_calculated": False, "formal_search_runtime_enabled": False}


def _atomic_materialize(target, expected):
    if target.exists():
        try:
            exact_tree(target, expected)
            with HeldFiles(target, expected) as existing:
                need(existing.raw == expected, "IMMUTABLE_RELEASE_CONFLICT")
        except (OSError, ECOServiceIntakeError) as error:
            raise ECOServiceIntakeError("IMMUTABLE_RELEASE_CONFLICT") from error
        return "idempotent_same_id_same_bytes"
    no_reparse(target.parent)
    target.parent.mkdir(parents=True, exist_ok=True)
    no_reparse(target.parent)
    stage = target.parent / (".stage-eco-service-" + uuid.uuid4().hex)
    stage.mkdir(exist_ok=False)
    # Failed staging is retained for recovery. No cleanup/deletion APIs exist.
    try:
        for name, data in expected.items():
            path = no_reparse(stage / relative(name))
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open("xb") as stream:
                stream.write(data)
                stream.flush()
                os.fsync(stream.fileno())
        exact_tree(stage, expected)
        with HeldFiles(stage, expected) as staged:
            need(staged.raw == expected, "STAGING_REPLAY_FAILED")
        need(not target.exists(), "IMMUTABLE_RELEASE_CONFLICT")
        # Same-parent/same-filesystem directory rename. On target Windows rename
        # fails if an ID appeared concurrently; it never replaces that release.
        os.rename(stage, target)
        with HeldFiles(target, expected) as readback:
            need(readback.raw == expected, "ATOMIC_PLACEMENT_READBACK_FAILED")
    except BaseException as error:
        if isinstance(error, ECOServiceIntakeError):
            raise
        raise ECOServiceIntakeError("ATOMIC_PLACEMENT_FAILED_RETAINED_STAGE", str(stage)) from error
    return "materialized_not_admitted"


def _engine(owner, operation, request, *, member_record_id=None, expected_profile_sha256=None):
    """Complete common path; fixtures replace ONLY the original-owner seam."""
    binding = _check_binding(owner, request)
    target = _target(binding)
    if operation == "materialize":
        with _payload_handles(binding.source_directory, request, fixture_only=binding.fixture_only) as (payload, files, observations):
            _verify_reviews(owner, binding, payload, files)
            expected = {**files, INTAKE_PATH: _intake_bytes(request, payload, binding.fixture_only)}
            status = _atomic_materialize(target, expected)
            return {**_summary(binding, payload, status=status, path=target), "source_custody": observations}
    need(operation in ("admit", "resolve"), "OPERATION_INVALID")
    if operation == "resolve":
        # Full source prices belong only to the authenticated economic owner.
        need(owner.authenticated_role() == ECO_ROLE, "ROLE_SCOPE_FORBIDDEN")
        digest(expected_profile_sha256)
    with _payload_handles(target, request, fixture_only=binding.fixture_only, with_intake=True) as (payload, files, observations):
        _verify_reviews(owner, binding, payload, files)
        if operation == "admit":
            admission_ref = owner.admit_local(binding, payload, target)
            need(type(admission_ref) is str and admission_ref, "ORIGINAL_LOCAL_ADMISSION_REFERENCE_REQUIRED")
            owner.require_admission(binding, payload, target)
            return {**_summary(binding, payload, status="fixture_admitted_non_evidence" if binding.fixture_only else "owner_admitted_source_no_runtime_authorization",
                path=target, admitted=True), "admission_ref": admission_ref, "local_readback_custody": observations}
        admission_ref = owner.require_admission(binding, payload, target)
        need(type(admission_ref) is str and admission_ref, "ORIGINAL_LOCAL_ADMISSION_REFERENCE_REQUIRED")
        rows = [row for row in payload["index"]["members"] if row["member_record_id"] == member_record_id]
        need(len(rows) == 1, "MEMBER_NOT_IN_RELEASE")
        descriptor = rows[0]
        need(descriptor["sha256"] == expected_profile_sha256, "REQUEST_MEMBER_HASH_MISMATCH")
        profile_raw = files[descriptor["path"]]
        return {**_summary(binding, payload, status="fixture_payload_resolved_non_evidence" if binding.fixture_only else "admitted_payload_resolved_no_runtime_authorization",
            path=target, admitted=True), "member_record_id": member_record_id,
            "profile_sha256": sha(profile_raw), "profile_raw": profile_raw, "profile": strict(profile_raw, "returned_profile"),
            "admission_ref": admission_ref, "local_readback_custody": observations}


def materialize_service_release(*, release_id, expected_envelope_sha256, expected_manifest_sha256):
    request = _request(release_id, expected_envelope_sha256, expected_manifest_sha256)
    return _engine(_resolve_current_owner(request), "materialize", request)


def admit_service_release(*, release_id, expected_envelope_sha256, expected_manifest_sha256):
    request = _request(release_id, expected_envelope_sha256, expected_manifest_sha256)
    return _engine(_resolve_current_owner(request), "admit", request)


def resolve_service_profile(*, release_id, expected_envelope_sha256, expected_manifest_sha256, member_record_id, expected_profile_sha256):
    request = _request(release_id, expected_envelope_sha256, expected_manifest_sha256)
    resolved = _engine(_resolve_current_owner(request), "resolve", request,
        member_record_id=member_record_id, expected_profile_sha256=expected_profile_sha256)
    # Only after the original admitted resolver, reuse registered identical
    # source bytes. This creates neither release admission nor project use.
    from material_pipeline_integration_r1.registered_source_aliases_r1 import registered_source_alias
    profile = resolved["profile"]
    alias = registered_source_alias(mode_id=resolved["mode_id"],
        source_package={"producer_domain": "construction_options_library", "id": release_id,
            "version": "sha256:" + expected_manifest_sha256},
        source_schema_version=profile["schema_version"], permanent_id=profile["profile_id"],
        record_version=profile["profile_version"], original_raw=resolved["profile_raw"])
    resolved.update(profile_raw=alias["raw"], import_used=alias["import_used"],
        registered_source_refs=alias["registered_source_refs"])
    return resolved


def _fixture_root(value):
    root = no_reparse(Path(value))
    workspace = profile_source._workspace()
    need(root != workspace and workspace not in root.parents and root not in workspace.parents
         and root.name.startswith("mas_eco_service_external_fixture_"), "FIXTURE_ROOT_MUST_BE_EXTERNAL_UNIQUE")
    need(root.is_dir(), "FIXTURE_ROOT_MUST_BE_EXTERNAL_UNIQUE")
    # Native Windows long-path spelling changes no authority/root selection.
    # The authorized visualization parent can make complete payload paths >260.
    if os.name == "nt" and not str(root).startswith("\\\\?\\"):
        root = Path("\\\\?\\" + str(root))
    return root


def _write_once(path, raw):
    no_reparse(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        with HeldFiles(path.parent, [path.name]) as held:
            need(held.raw[path.name] == raw, "IMMUTABLE_FIXTURE_SOURCE_CONFLICT")
        return
    with path.open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())


class _FixtureOwner:
    """Synthetic owner port ONLY; does not verify a real signature or authority."""
    def __init__(self, root, request, *, files=None, role_id=ECO_ROLE):
        self.root, self.request, self.role_id = _fixture_root(root), request, role_id
        self.source = self.root / "_fixture_sources" / request["release_id"] / request["expected_envelope_sha256"]
        if files is not None:
            for name, value in files.items():
                need(type(value) is bytes, "PAYLOAD_BYTES_REQUIRED")
                _write_once(self.source / relative(name), value)

    def verify_current_bridge(self, request, candidate_source_refs):
        need(dict(request) == dict(self.request) and len(candidate_source_refs) == 9, "OWNER_REQUEST_BINDING_MISMATCH")
        return OwnerBinding(request, self.source, self.root, True, "_fixture/SYNTHETIC-owner-bridge-NON-EVIDENCE")

    def verify_member_review(self, binding, descriptor, original_profile_raw):
        p = strict(original_profile_raw, "synthetic_review")
        need(binding.fixture_only and p["fixture_only"] is True, "FIXTURE_PROMOTION_FORBIDDEN")
        need(p["review_binding"]["reviewer_identity"].startswith("SYNTHETIC"), "FIXTURE_REVIEW_MARKER_REQUIRED")
        # Actual review authentication belongs to the original production owner.

    def _admission(self, binding, payload):
        return canonical({"schema_version": CONTRACT + "-fixture-admission", "fixture_only": True,
            "family": FAMILY, "mode_id": MODE, **dict(binding.request), "bundle_sha256": payload["bundle_sha256"],
            "current_bound": False, "accepted_scientific_input": False, "runtime_execution_authorized": False})

    def _admission_path(self):
        return self.root / "_fixture_admissions" / MODE / (self.request["release_id"] + ".json")

    def admit_local(self, binding, payload, local_path):
        need(local_path == _target(binding), "LOCAL_ADMISSION_NAMESPACE_MISMATCH")
        _write_once(self._admission_path(), self._admission(binding, payload))
        return str(self._admission_path())

    def require_admission(self, binding, payload, local_path):
        path = no_reparse(self._admission_path())
        need(path.is_file(), "LOCAL_RELEASE_NOT_ADMITTED")
        with HeldFiles(path.parent, [path.name]) as held:
            need(held.raw[path.name] == self._admission(binding, payload), "LOCAL_ADMISSION_BINDING_MISMATCH")
        return str(path)

    def authenticated_role(self):
        return self.role_id


def materialize_service_release_fixture(*, fixture_root, release_id, expected_envelope_sha256, expected_manifest_sha256,
        envelope_raw, manifest_raw, index_raw, member_raw_by_path):
    request = _request(release_id, expected_envelope_sha256, expected_manifest_sha256)
    need(type(member_raw_by_path) is dict, "MEMBER_BYTES_MAPPING_REQUIRED")
    files = {ENVELOPE_PATH: envelope_raw, MANIFEST_PATH: manifest_raw, INDEX_PATH: index_raw, **member_raw_by_path}
    need(not ({ENVELOPE_PATH, MANIFEST_PATH, INDEX_PATH, INTAKE_PATH} & set(member_raw_by_path)), "MEMBER_SET_MISMATCH")
    owner = _FixtureOwner(fixture_root, request, files=files)
    return _engine(owner, "materialize", request)


def admit_service_release_fixture(*, fixture_root, release_id, expected_envelope_sha256, expected_manifest_sha256):
    request = _request(release_id, expected_envelope_sha256, expected_manifest_sha256)
    return _engine(_FixtureOwner(fixture_root, request), "admit", request)


def resolve_service_profile_fixture(*, fixture_root, release_id, expected_envelope_sha256, expected_manifest_sha256,
        member_record_id, expected_profile_sha256, role_id=ECO_ROLE):
    request = _request(release_id, expected_envelope_sha256, expected_manifest_sha256)
    return _engine(_FixtureOwner(fixture_root, request, role_id=role_id), "resolve", request,
        member_record_id=member_record_id, expected_profile_sha256=expected_profile_sha256)


def candidate_interface_status():
    """Pure declaration, no scans/registry mutation/test-presence qualification."""
    return {"schema_version": CONTRACT, "family": FAMILY, "mode_id": MODE, "workflow_path": PATH,
        "manifest_schema_version": MANIFEST_SCHEMA, "index_schema_version": INDEX_SCHEMA,
        "profile_schema_version": profile_source.PROFILE_SCHEMA, "profile_schema_sha256": PROFILE_SCHEMA_SHA256,
        "transport_envelope_schema": profile_source.ENVELOPE_SCHEMA, "namespace_contract_id": profile_source.NAMESPACE_CONTRACT,
        "status": "SOURCE_CANDIDATE_COMPLETE_MECHANISM_CURRENT_OWNER_UNBOUND",
        "implemented_mechanisms": {"complete_payload": True, "atomic_staging_readback": True,
            "same_id_same_bytes_idempotent": True, "changed_bytes_conflict": True,
            "exact_admitted_local_resolver": True, "role_isolation": True, "mode_isolation": True,
            "retained_source_descriptor_and_single_hardlink": True, "shared_owner_engine": True},
        "current_bound": False, "actual_local_release_admitted": False, "runtime_execution_authorized": False,
        "scientific_ready": False, "actual_ECO_result_created": False,
        "owner_resolver_anchor": "eco_service_profile.py::" + OWNER_EXPORT,
        "bridge_prerequisites": [
            "Structure/Root exact independent service-family/schema/hash/consumer-source qualification; fixed 20 material slots and Component identity unchanged.",
            "Owner-owned fixed anchor export authenticating current original owner, exact bridge, Source pins, nonrevocation and role; export presence alone cannot qualify it.",
            "COL exact subjects/versions/content/source pins with one scoped unified final review/signature and complete immutable index->manifest->envelope hash DAG.",
            "Original owner adapter's retained release origin and lawful source-payload read, including exact declared member set; no sibling mutable/raw source reads.",
            "Original MAS admission adapter binds complete local readback and exact release/member hashes; no Source status or fixture promotion.",
            "Separately qualified MAS native quantities/context/coverage/events/C0/r and separately authorized owning ECO execution; no result from intake."],
        "claim_ceiling": "Authored full-payload mechanism; synthetic positive paths are non-evidence and create no current binding, formal admission or production qualification."}
