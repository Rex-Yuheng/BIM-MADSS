"""Independent Material Mode ECO service profile and fixed original owner seam.

This Source defines review/release bindings, not an adopted Construction schema.
Whole-wall services have their own subject identity, never a material slot or a
Component Mode option. The existing pinned transport validator is reused without
changing its supported schema families. Normal service consumption requires the
separately accepted exact Root registration, nonrevocation, Source and admission.
Only source-declared periods belong here; project durations belong to MAS inputs.
"""
from __future__ import annotations

import copy
import hashlib
import json
import os
from pathlib import Path
import re
import sys
from types import ModuleType
from typing import Any, Mapping


PROFILE_SCHEMA = "mas-material-mode-eco-service-profile/1.1-source-candidate"
SCHEMA_FILE = "eco_service_profile_r1.schema.json"
ENVELOPE_SCHEMA = "construction-mode-release-envelope/1.0"
NAMESPACE_CONTRACT = "structure-mode-release-namespace-1.2.0"
MODE = "material_mode"
PATH = "path_b"
_CUSTODY_PATH = Path(__file__).resolve().parent.parent / (
    "retained_read_use_source_custody_r1/mas_installed_product/backend/mode_release_custody.py")
_CUSTODY_BYTES = 14245
_CUSTODY_SHA = "8df2065b6de88410af1f88a85ab1ef5202a8adb1ce777cccbb26f200e93801d6"
_SHA = re.compile(r"[a-f0-9]{64}\Z")
_SERVICE_ID = re.compile(r"ECO-SERVICE-[A-Za-z0-9][A-Za-z0-9._-]*\Z")


class ECOServiceProfileError(ValueError):
    def __init__(self, code: str):
        self.code = self.reason_code = code
        super().__init__(code)


def _need(condition: bool, code: str) -> None:
    if not condition:
        raise ECOServiceProfileError(code)


def _object(properties: dict, required=None) -> dict:
    return {"type": "object", "properties": properties,
            "required": list(properties if required is None else required), "additionalProperties": False}


def eco_service_profile_schema() -> dict[str, Any]:
    """Fresh Draft 2020-12 proposal; formal owner adoption is a separate event."""
    text = {"type": "string", "minLength": 1}
    nullable_text = {"type": ["string", "null"], "minLength": 1}
    digest = {"type": "string", "pattern": r"^[a-f0-9]{64}$"}
    nullable_digest = {"type": ["string", "null"], "pattern": r"^[a-f0-9]{64}$"}
    decimal = {"type": "string", "pattern": r"^-?(0|[1-9][0-9]*)(\.[0-9]+)?$"}
    nullable_decimal = {"type": ["string", "null"], "pattern": decimal["pattern"]}
    texts = {"type": "array", "items": text, "uniqueItems": True}
    pin = _object({"path": text, "bytes": {"type": "integer", "minimum": 1}, "sha256": digest})
    pin_ref = {"$ref": "#/$defs/pin"}
    nullable_pin = {"anyOf": [pin_ref, {"type": "null"}]}
    pins = {"type": "array", "items": pin_ref}
    binding = _object({"schema_version": {"const": PROFILE_SCHEMA}, "profile_id": text,
                       "profile_version": text, "mode_id": {"const": MODE}, "workflow_path": {"const": PATH},
                       "subject_id": {"type": "string", "pattern": r"^ECO-SERVICE-[A-Za-z0-9][A-Za-z0-9._-]*$"},
                       "subject_version": text, "content_sha256": digest})
    price = _object({
        "position_id": text, "position_text": text, "operation_scope": text,
        "Mittel": decimal, "native_unit": text, "currency": {"const": "EUR"},
        "net_basis": {"const": "net"}, "VAT_included": {"const": False},
        "VAT_rate_percent": nullable_decimal, "price_date_or_year": text, "region": text,
        "installed_service_boundary": text, "included_scopes": texts,
        "excluded_scopes": texts, "unknown_scopes": texts, "source_pins": {**pins, "minItems": 1},
        "source_id": text, "source_type": text, "source_reference": text,
        "trace_fields": {"type": "object", "additionalProperties": {"type": ["string", "null"]}},
    }, required=["position_id", "position_text", "operation_scope", "Mittel", "native_unit", "currency",
        "net_basis", "VAT_included", "VAT_rate_percent", "price_date_or_year", "region",
        "installed_service_boundary", "included_scopes", "excluded_scopes", "unknown_scopes",
        "source_pins", "source_id", "source_type", "source_reference"])
    period = _object({"value": nullable_decimal, "unit": nullable_text, "source_reference": nullable_pin})
    cycle = _object({
        "status": {"enum": ["not_applicable", "unavailable", "source_supported",
                            "project_assumption_only", "defined_by_referenced_rule"]},
        "source_cycle": period, "project_assumption_cycle": period,
        "assumption_reason": nullable_text,
        "replacement_lifetime_used_as_maintenance_cycle": {"const": False},
    })
    cycle["allOf"] = [{
        "if": {"properties": {"status": {"const": "source_supported"}}},
        "then": {"properties": {"source_cycle": {"properties": {
            "value": decimal, "unit": text, "source_reference": pin_ref}}}},
    }, {
        "if": {"properties": {"status": {"const": "project_assumption_only"}}},
        "then": {"properties": {"project_assumption_cycle": {"properties": {
            "value": decimal, "unit": text}}, "assumption_reason": text}},
    }]
    maintenance_parameter = _object({
        "name": text, "value_as_declared": nullable_decimal, "unit": nullable_text,
        "origin": {"enum": ["source_rule", "project_assumption", "unresolved"]},
        "source_reference": nullable_pin, "assumption_reason": nullable_text,
    })
    maintenance_parameter["allOf"] = [{
        "if": {"properties": {"origin": {"const": "source_rule"}}},
        "then": {"properties": {"value_as_declared": decimal, "source_reference": pin_ref}},
    }, {
        "if": {"properties": {"origin": {"const": "project_assumption"}}},
        "then": {"properties": {"value_as_declared": decimal, "assumption_reason": text}},
    }]
    maintenance_rule = _object({
        "basis": {"enum": ["unavailable", "native_price_position", "referenced_existing_ratio_or_formula_rule"]},
        "rule_id": nullable_text, "version": nullable_text, "rule_reference": nullable_pin,
        "formula_text_as_declared": nullable_text,
        "parameters": {"type": "array", "items": maintenance_parameter},
        "original_approval_coverage": _object({
            "receipt_refs": pins, "declared_subject_id": nullable_text,
            "declared_version": nullable_text, "declared_content_sha256": nullable_digest,
            "covered_fields": texts, "scope_limits": texts,
            "verification_status": {"const": "not_verified_by_this_source"},
        }),
        "formula_execution_performed": {"const": False},
    })
    maintenance_rule["allOf"] = [{
        "if": {"properties": {"basis": {"const": "referenced_existing_ratio_or_formula_rule"}}},
        "then": {"properties": {"rule_id": text, "version": text, "rule_reference": pin_ref}},
    }]
    maintenance_rule["$comment"] = ("An existing approved ratio/formula may be referenced directly within "
        "its original covered scope. No independent SIRADOS maintenance position or new cycle is required "
        "for that route. References and declarations are not verified/admitted by this Source.")
    scaffold_draft = _object({
        "status": {"const": "pending_user_rule_review"}, "adopted": {"const": False},
        "prior_rule_reference": nullable_pin,
        "proposed_operation_scope": texts, "proposed_event_scope": texts,
        "proposed_sharing_scope": texts, "proposed_allocation_scope": texts,
        "source_included_period": period, "source_additional_period": period,
        "execute_rule": {"const": False},
    })
    shared = _object({
        "status": {"enum": ["not_applicable", "draft_pending_user_rule_review"]},
        "physical_service_identity_reference": nullable_text,
        "proposed_event_scope_reference": nullable_pin,
        "proposed_sharing_rule_reference": nullable_pin,
        "proposed_allocation_rule_reference": nullable_pin,
        "proposed_allocation_basis": nullable_text,
        "rule_adopted": {"const": False}, "allocation_performed": {"const": False},
    })
    whole_wall = _object({
        "applies": {"type": "boolean"},
        "coverage_kind": {"enum": ["not_applicable", "complete_composite", "nonoverlapping_itemized", "unresolved"]},
        "physical_part_scope_ids": texts, "coverage_evidence_refs": pins,
        "independent_service_subject": {"const": True},
        "material_permanent_identity_reused": {"const": False},
        "component_mode_option_created": {"const": False},
        "triggered_by_single_material_replacement": {"const": False},
    })
    whole_wall["allOf"] = [{
        "if": {"properties": {"coverage_kind": {"enum": ["complete_composite", "nonoverlapping_itemized"]}}},
        "then": {"properties": {"physical_part_scope_ids": {**texts, "minItems": 1},
            "coverage_evidence_refs": {**pins, "minItems": 1}}},
    }]
    overlap = _object({
        "with_subject_id": text, "scope_ids": {**texts, "minItems": 1},
        "status": {"enum": ["unresolved", "disjoint_supported", "already_included_do_not_add"]},
        "evidence_refs": pins,
    })
    overlap["allOf"] = [{
        "if": {"properties": {"status": {"const": "disjoint_supported"}}},
        "then": {"properties": {"evidence_refs": {**pins, "minItems": 1}}},
    }]
    content = _object({
        "service_type": {"enum": ["scaffolding", "whole_wall_demolition", "disposal", "maintenance"]},
        "description": text,
        "operation_scope": texts, "event_scope": texts,
        "included_scopes": texts, "excluded_scopes": texts, "unknown_scopes": texts,
        "overlap_scopes": {"type": "array", "items": overlap},
        "positions": {"type": "array", "items": price},
        "quantity_measurement_rule_reference": nullable_pin,
        "whole_wall": whole_wall, "shared_service": shared, "maintenance_cycle": cycle,
        "maintenance_rule": {"anyOf": [maintenance_rule, {"type": "null"}]},
        "scaffolding_rule_draft": {"anyOf": [scaffold_draft, {"type": "null"}]},
        "permitted_use": {**texts, "minItems": 1}, "warnings": texts,
    })
    content["allOf"] = [{
        "if": {"properties": {"service_type": {"const": "scaffolding"}}},
        "then": {"properties": {"scaffolding_rule_draft": scaffold_draft,
            "shared_service": {"properties": {"status": {"const": "draft_pending_user_rule_review"}}}}},
        "else": {"properties": {"scaffolding_rule_draft": {"type": "null"}}},
    }, {
        "if": {"properties": {"service_type": {"enum": ["whole_wall_demolition", "disposal"]}}},
        "then": {"properties": {"whole_wall": {"properties": {"applies": {"const": True}}}}},
    }, {
        "if": {"properties": {"service_type": {"const": "maintenance"}}},
        "then": {"properties": {"maintenance_rule": maintenance_rule},
            "allOf": [{"if": {"properties": {"maintenance_rule": {"properties": {
                "basis": {"const": "native_price_position"}}}}},
                "then": {"properties": {"positions": {"minItems": 1}}}}]},
        "else": {"properties": {"maintenance_rule": {"type": "null"}, "positions": {"minItems": 1},
                                 "maintenance_cycle": {"properties": {"status": {"const": "not_applicable"}}}}},
    }, {
        "if": {"properties": {"maintenance_cycle": {"properties": {"status": {"const": "defined_by_referenced_rule"}}}}},
        "then": {"properties": {"service_type": {"const": "maintenance"},
            "maintenance_rule": {"type": "object", "properties": {
                "basis": {"const": "referenced_existing_ratio_or_formula_rule"}}}}},
    }]
    review = _object({
        "state": {"enum": ["unsigned", "signed", "rejected"]}, "binding": binding,
        "source_conversion": _object({"status": {"enum": ["pending", "passed", "failed"]}, "evidence_refs": pins}),
        "official_environment": _object({"status": {"enum": ["pending", "not_applicable"]},
                                         "scope_reason": nullable_text, "evidence_refs": pins}),
        "reviewed_fields": texts, "final_decision": {"enum": [None, "accepted", "rejected"]},
        "reviewer_identity": nullable_text, "review_time": nullable_text, "signature_ref": nullable_pin,
    })
    review["allOf"] = [{
        "if": {"properties": {"state": {"const": "signed"}}},
        "then": {"properties": {"final_decision": {"const": "accepted"}, "reviewer_identity": text,
            "review_time": text, "signature_ref": pin_ref, "reviewed_fields": {**texts, "minItems": 1},
            "source_conversion": {"properties": {"status": {"const": "passed"}, "evidence_refs": {**pins, "minItems": 1}}},
            "official_environment": {"properties": {"status": {"const": "not_applicable"}, "scope_reason": text}}}},
    }]
    release = _object({
        "state": {"enum": ["unissued", "issued"]},
        "release_id": nullable_text, "member_record_id": nullable_text,
        "producer_domain": {"const": "construction_options_library"},
        "producer_commit": {"type": ["string", "null"], "pattern": r"^[a-f0-9]{40}$"},
        "member_path": nullable_text, "transport_envelope_schema": {"const": ENVELOPE_SCHEMA},
        "namespace_contract_id": {"const": NAMESPACE_CONTRACT},
    })
    release["allOf"] = [{
        "if": {"properties": {"state": {"const": "issued"}}},
        "then": {"properties": {"release_id": text, "member_record_id": text,
            "producer_commit": {"type": "string", "pattern": r"^[a-f0-9]{40}$"}, "member_path": text}},
    }]
    release["$comment"] = ("Release membership is a proposed binding, not proof of issuance. "
        "The complete member byte hash and manifest byte hash belong to the external immutable "
        "transport envelope/index and consumer request; embedding them here would create circular hashes.")
    body = _object({
        "schema_version": {"const": PROFILE_SCHEMA}, "mode_id": {"const": MODE},
        "workflow_path": {"const": PATH}, "profile_id": text, "profile_version": text,
        "subject": _object({"kind": {"const": "eco_service_object"},
            "id": binding["properties"]["subject_id"], "version": text, "content_sha256": digest}),
        "content": content, "review_binding": review, "release_binding": release,
        "fixture_only": {"type": "boolean"},
        "formal_readiness_claimed": {"const": False},
    })
    return {"$schema": "https://json-schema.org/draft/2020-12/schema",
        "$id": "urn:mas:proposed:material-mode:eco-service-profile:1.1",
        "$comment": "Source candidate only: not adopted, activated, issued or admitted. Scaffolding rules await user review.",
        "title": "Proposed independent ECO service subject, review and immutable-release binding",
        **body, "$defs": {"pin": pin}}


def _canonical(value: Any) -> bytes:
    return json.dumps(value, ensure_ascii=False, allow_nan=False, sort_keys=True,
                      separators=(",", ":")).encode("utf-8")


def inspect_eco_service_profile_candidate(profile: dict) -> dict[str, Any]:
    """Inspect a proposed object; reported signature/release claims stay unverified."""
    base = {"accepted_scientific_input": False, "current_profile_bound": False,
            "signature_verified": False, "local_release_admitted": False,
            "ECO_calculated": False, "Store_called": False, "Host_called": False,
            "scaffolding_business_rule_adopted": False}
    try:
        _need(type(profile) is dict, "ECO_PROFILE_JSON_OBJECT_REQUIRED")
        _canonical(profile)
    except (ECOServiceProfileError, TypeError, ValueError, OverflowError, RecursionError):
        return {**base, "status": "invalid", "shape_valid": False, "errors": ["ECO_PROFILE_JSON_OBJECT_REQUIRED"]}
    try:
        from jsonschema import Draft202012Validator
    except ImportError:
        return {**base, "status": "unavailable", "shape_valid": False, "errors": ["JSONSCHEMA_DEPENDENCY_UNAVAILABLE"]}
    errors = [{"path": "/" + "/".join(str(item) for item in error.absolute_path), "rule": error.validator}
              for error in Draft202012Validator(eco_service_profile_schema()).iter_errors(profile)]
    if errors:
        return {**base, "status": "invalid", "shape_valid": False, "errors": errors}
    subject, review, release = profile["subject"], profile["review_binding"], profile["release_binding"]
    expected = {"schema_version": PROFILE_SCHEMA, "profile_id": profile["profile_id"],
                "profile_version": profile["profile_version"], "mode_id": MODE, "workflow_path": PATH, "subject_id": subject["id"],
                "subject_version": subject["version"], "content_sha256": subject["content_sha256"]}
    calculated = hashlib.sha256(_canonical(profile["content"])).hexdigest()
    if calculated != subject["content_sha256"]:
        errors.append({"path": "/subject/content_sha256", "code": "ECO_PROFILE_CONTENT_HASH_MISMATCH"})
    if review["binding"] != expected:
        errors.append({"path": "/review_binding/binding", "code": "ECO_PROFILE_REVIEW_SUBJECT_BINDING_MISMATCH"})
    if release["member_record_id"] is not None and release["member_record_id"] != subject["id"]:
        errors.append({"path": "/release_binding/member_record_id", "code": "ECO_PROFILE_RELEASE_SUBJECT_BINDING_MISMATCH"})
    if errors:
        return {**base, "status": "invalid", "shape_valid": False, "errors": errors}
    gaps = ["CURRENT_ECO_SERVICE_PROFILE_NOT_BOUND", "ORIGINAL_REVIEW_SIGNATURE_VERIFICATION_REQUIRED",
            "EXACT_MODE_SCOPED_IMMUTABLE_RELEASE_INTAKE_REQUIRED"]
    if review["state"] != "signed":
        gaps.append("ECO_SERVICE_FINAL_SIGNED_REVIEW_MISSING")
    if review["state"] == "rejected" or review["final_decision"] == "rejected":
        gaps.append("ECO_SERVICE_FINAL_REVIEW_REJECTED")
    if release["state"] != "issued":
        gaps.append("ECO_SERVICE_RELEASE_UNISSUED")
    if profile["fixture_only"]:
        gaps.append("ECO_SERVICE_FIXTURE_NOT_SCIENTIFIC_INPUT")
    if profile["content"]["service_type"] == "scaffolding":
        gaps.append("SCAFFOLDING_RULES_PENDING_USER_REVIEW")
    if profile["content"]["unknown_scopes"]:
        gaps.append("ECO_SERVICE_SCOPE_INCOMPLETE")
    for field in ("operation_scope", "event_scope"):
        if not profile["content"][field]:
            gaps.append("ECO_SERVICE_" + field.upper() + "_MISSING")
    if any(row["status"] == "unresolved" for row in profile["content"]["overlap_scopes"]):
        gaps.append("ECO_SERVICE_OVERLAP_UNRESOLVED")
    if profile["content"]["quantity_measurement_rule_reference"] is None:
        gaps.append("ECO_SERVICE_NATIVE_QUANTITY_RULE_MISSING")
    if profile["content"]["whole_wall"]["applies"] and profile["content"]["whole_wall"]["coverage_kind"] in {"unresolved", "not_applicable"}:
        gaps.append("ECO_SERVICE_WHOLE_WALL_COVERAGE_UNRESOLVED")
    if profile["content"]["service_type"] == "maintenance":
        rule = profile["content"]["maintenance_rule"]
        if rule["basis"] == "unavailable":
            gaps.append("ECO_MAINTENANCE_COST_BASIS_UNAVAILABLE")
        if rule["basis"] == "referenced_existing_ratio_or_formula_rule":
            if not rule["original_approval_coverage"]["receipt_refs"]:
                gaps.append("ECO_MAINTENANCE_ORIGINAL_APPROVAL_COVERAGE_UNRESOLVED")
            if any(row["origin"] == "unresolved" for row in rule["parameters"]):
                gaps.append("ECO_MAINTENANCE_RULE_PARAMETER_UNRESOLVED")
        elif profile["content"]["maintenance_cycle"]["status"] != "source_supported":
            gaps.append("ECO_MAINTENANCE_SOURCE_CYCLE_UNAVAILABLE")
    return {**base, "status": "proposed_shape_valid_not_consumable", "shape_valid": True,
            "errors": [], "gaps": gaps, "content_sha256": calculated,
            "proposed_profile": copy.deepcopy(profile)}


def _workspace() -> Path:
    """Resolve only when the explicit legacy entry needs the installed data root."""
    from installation_instance import read_instance_and_profile, resolve_installation_layout
    runtime = Path(__file__).resolve().parent.parent
    record, profile = read_instance_and_profile(runtime)
    return resolve_installation_layout(record, profile, runtime)["data_root"]


def _existing_custody() -> ModuleType:
    """Load only the exact existing stdlib-only transport module, with held bytes."""
    path = Path(os.path.abspath(_CUSTODY_PATH))
    _need(not any(parent.is_symlink() or parent.is_junction() for parent in (path, *path.parents)),
          "ECO_EXISTING_TRANSPORT_SOURCE_REPARSE")
    try:
        with path.open("rb") as stream:
            original = os.fstat(stream.fileno())
            _need(original.st_nlink == 1, "ECO_EXISTING_TRANSPORT_SOURCE_SINGLE_LINK_REQUIRED")
            raw = stream.read()
            _need(stream.read() == b"" and len(raw) == _CUSTODY_BYTES
                  and hashlib.sha256(raw).hexdigest() == _CUSTODY_SHA, "ECO_EXISTING_TRANSPORT_SOURCE_PIN_MISMATCH")
            name = "_mas_eco_pinned_transport_" + _CUSTODY_SHA
            module = ModuleType(name)
            module.__file__ = str(path)
            sys.modules[name] = module
            exec(compile(raw, str(path), "exec"), module.__dict__)
            stream.seek(0)
            _need(stream.read() == raw and stream.read() == b"", "ECO_EXISTING_TRANSPORT_SOURCE_REPLAY_MISMATCH")
            held, named = os.fstat(stream.fileno()), path.stat()
            signature = lambda item: (item.st_dev, item.st_ino, item.st_nlink, item.st_size, item.st_mtime_ns)
            _need(signature(original) == signature(held) == signature(named), "ECO_EXISTING_TRANSPORT_SOURCE_CHANGED")
            return module
    except OSError as error:
        raise ECOServiceProfileError("ECO_EXISTING_TRANSPORT_SOURCE_UNAVAILABLE") from error


def _unavailable(reason: str, **extra) -> dict[str, Any]:
    return {"status": "unavailable", "reason": reason, "mode_id": MODE,
            "accepted_scientific_input": False, "current_profile_bound": False,
            "local_release_admitted": False, "ECO_calculated": False,
            "Store_called": False, "Host_called": False, "release_written": False,
            "authority_activated": False, "scaffolding_business_rule_adopted": False, **extra}


def _reason_code(error: Exception, fallback: str) -> str:
    if isinstance(error, ECOServiceProfileError):
        return error.code
    if (type(error).__module__ == "_mas_eco_pinned_transport_" + _CUSTODY_SHA
            and type(error).__name__ == "ModeReleaseCustodyRefusal"):
        code = getattr(error, "reason_code", None)
        if type(code) is str and re.fullmatch(r"[a-z][a-z0-9_]*", code):
            return code
    return fallback


def resolve_current_eco_service_owner(*, request, family, consumer_contract, candidate_source_refs):
    """Original fixed ECO owner export, with no caller-selected port or grant.

    The implementation validates independently accepted Root authority data and
    retains exact original Source/evidence custody before returning a binding.
    Source presence or a schema-valid registration never establishes readiness.
    """
    from eco_service_owner_r7.adapter import _resolve_original_owner
    return _resolve_original_owner(request=request, family=family,
        consumer_contract=consumer_contract, candidate_source_refs=candidate_source_refs)


def consume_eco_service_profile(*, release_id: str, member_record_id: str,
        expected_profile_sha256: str, expected_release_manifest_sha256: str,
        workflow_path: str = PATH) -> dict[str, Any]:
    """Production identity-only entry; no raw/callback/accepted/current overrides.

    No dedicated service schema/member is bound by the current owning contract.
    Consequently this entry never reads licensed payloads or feeds an ECO Agent.
    A future affected owner binding/intake change must be implemented and checked;
    passing a contract name, signed-looking object or boolean cannot enable it.
    """
    try:
        _need(type(workflow_path) is str and workflow_path == PATH, "ECO_SERVICE_PATH_SCOPE_UNSUPPORTED")
        _need(type(member_record_id) is str and bool(_SERVICE_ID.fullmatch(member_record_id)),
              "ECO_INDEPENDENT_SERVICE_MEMBER_ID_REQUIRED")
        _need(type(expected_profile_sha256) is str and bool(_SHA.fullmatch(expected_profile_sha256)),
              "ECO_EXPECTED_PROFILE_SHA256_REQUIRED")
        _need(type(expected_release_manifest_sha256) is str and bool(_SHA.fullmatch(expected_release_manifest_sha256)),
              "ECO_EXPECTED_RELEASE_MANIFEST_SHA256_REQUIRED")
        custody = _existing_custody()
        workspace = _workspace()
        namespace = custody.mode_namespace_path(workspace, mode_id=MODE, release_id=release_id)
        return _unavailable("CURRENT_ECO_SERVICE_PROFILE_NOT_BOUND",
            requested={"release_id": release_id, "member_record_id": member_record_id,
                       "expected_profile_sha256": expected_profile_sha256,
                       "expected_release_manifest_sha256": expected_release_manifest_sha256, "workflow_path": workflow_path},
            exact_namespace=str(namespace.relative_to(workspace)).replace("\\", "/"),
            existing_transport={"schema": ENVELOPE_SCHEMA, "namespace_contract": NAMESPACE_CONTRACT,
                "source_bytes": _CUSTODY_BYTES, "source_sha256": _CUSTODY_SHA,
                "identity_validation_reused": True, "envelope_validated": False},
            payload_read=False, local_intake_attempted=False,
            owner_gaps=["Structure must bind this exact schema/hash and consumer Source/function for independent ECO service subjects.",
                       "Current Material intake is a fixed material-slot family; no service-to-slot or Component Mode alias is permitted.",
                       "COL must supply valid scoped unified final review/signature and immutable Mode-scoped release; unchanged existing approved rule scope may be reused.",
                       "MAS must integrate the owner-bound service member family into existing local admission before consumption.",
                       "Project complete freeze, native service quantities/events and allocation remain separate owning inputs.",
                       "Scaffolding event/sharing/allocation rules remain draft pending user review."])
    except Exception as error:
        return _unavailable(_reason_code(error, "ECO_SERVICE_INTERFACE_UNAVAILABLE"),
                            payload_read=False, local_intake_attempted=False)


def validate_eco_service_transport_fixture(*, envelope_raw: bytes, manifest_raw: bytes,
        index_raw: bytes, member_raw_by_path: Mapping[str, bytes], release_id: str) -> dict[str, Any]:
    """Synthetic adapter check only; delegates unchanged envelope/hash gates.

    This does not broaden supported manifest/index/member families. Even a valid
    legacy fixture transport never qualifies an independent ECO service profile.
    """
    try:
        custody = _existing_custody()
        custody.validate_transport_envelope(envelope_bytes=envelope_raw, manifest_bytes=manifest_raw,
            index_bytes=index_raw, member_bytes_by_path=member_raw_by_path,
            expected_mode_id=MODE, expected_release_id=release_id, expected_fixture=True)
        return _unavailable("CURRENT_ECO_SERVICE_PROFILE_NOT_BOUND", fixture_only=True,
                            existing_transport_validated=True, production_transport_validated=False)
    except Exception as error:
        return _unavailable("ECO_EXISTING_TRANSPORT_REFUSED", fixture_only=True,
            existing_reason=_reason_code(error, "ECO_TRANSPORT_INTERFACE_UNAVAILABLE"), existing_transport_validated=False)


__all__ = ["PROFILE_SCHEMA", "SCHEMA_FILE", "ECOServiceProfileError", "eco_service_profile_schema",
           "inspect_eco_service_profile_candidate", "consume_eco_service_profile",
           "validate_eco_service_transport_fixture", "resolve_current_eco_service_owner"]
