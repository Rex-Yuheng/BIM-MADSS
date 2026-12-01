"""Economic owner's fixed service admission and readonly project qualification.

Only the original eco_service_profile anchor constructs this adapter. Root
acceptance, Source custody, exact review subjects and local admission are replayed
for each use. Nothing in this module opens or constructs the scientific Store.
"""
from __future__ import annotations

import copy
from pathlib import Path
from types import MappingProxyType

from eco_service_intake_candidate import intake
from eco_service_intake_candidate.contracts import canonical, need, sha, strict, validate_payload
from .authority import (ADMISSION, LOCAL_NAMESPACE, SOURCE_BUNDLE, WORKSPACE, Authority,
                        REGISTRATION, NONREVOCATION, DELIVERY, _pin, _write_once)


_COST = "mas-eco-project-scoped-cost-consumer/0.1-source-candidate"
_MAINTENANCE = "mas-eco-maintenance-consumer/0.2-source-candidate"


def _request_kind(request):
    value = dict(request)
    if set(value) == {"release_id", "expected_envelope_sha256", "expected_manifest_sha256"}:
        return "service"
    if set(value) == {"consumer_contract", "operation", "project_context_sha256", "project_inputs_sha256"}:
        need(value["consumer_contract"] == _COST and value["operation"] == "execute_scoped_wall_cost_plan", "ECO_OWNER_REQUEST_UNSUPPORTED")
        for key in ("project_context_sha256", "project_inputs_sha256"):
            intake.digest(value[key])
        return "project"
    if set(value) == {"consumer_contract", "operation", "method_profile_id", "claim_hashes"}:
        need(value["consumer_contract"] == _MAINTENANCE and value["operation"] == "consume_exact_project_maintenance" and
             value["method_profile_id"] == "PATH-B-MAINT-DE-BNB-KG300-0P1-50Y/1.0", "ECO_OWNER_REQUEST_UNSUPPORTED")
        need(type(value["claim_hashes"]) is dict and bool(value["claim_hashes"]), "EXACT_MAINTENANCE_CLAIMS_REQUIRED")
        for digest in value["claim_hashes"].values():
            intake.digest(digest)
        return "maintenance"
    raise ValueError("ECO_OWNER_REQUEST_UNSUPPORTED")


class _OriginalEconomicOwner:
    def __init__(self, *, request, family, consumer_contract, candidate_source_refs):
        need(family == intake.FAMILY and consumer_contract == intake.CONTRACT, "ORIGINAL_ECO_OWNER_FAMILY_CONTRACT_REQUIRED")
        self.request = MappingProxyType(copy.deepcopy(dict(request)))
        self.kind = _request_kind(self.request)
        self.authority = Authority().load()
        self.authority.assert_source_refs(candidate_source_refs)
        self._validate_request(self.request)
        self.last_project_inputs = None

    def close(self):
        self.authority.close()

    def _permission(self, operation):
        need(operation in self.authority.registration["project_scope"]["permitted_operations"], "ROOT_SCOPED_ECO_OPERATION_NOT_PERMITTED", operation)

    def _validate_request(self, request):
        need(dict(request) == dict(self.request), "ORIGINAL_ECO_OWNER_REQUEST_IDENTITY_MISMATCH")
        if self.kind == "service":
            release = self.authority.registration["release"]
            need(request["release_id"] == release["release_id"] and
                 request["expected_envelope_sha256"] == self.authority.release_files["transport_envelope.json"]["sha256"] and
                 request["expected_manifest_sha256"] == self.authority.release_files["release_manifest.json"]["sha256"], "ROOT_EXACT_SERVICE_RELEASE_REQUEST_MISMATCH")
        elif self.kind == "project":
            self._permission("execute_eco_project")
        else:
            self._permission("consume_maintenance_sensitivity")

    def verify_current_bridge(self, request, candidate_source_refs):
        self._validate_request(request)
        self.authority.assert_source_refs(candidate_source_refs)
        self.authority.replay()
        return intake.OwnerBinding(request=request, source_directory=WORKSPACE / SOURCE_BUNDLE,
            local_root=WORKSPACE, fixture_only=False,
            bridge_ref=self.authority.registration["registration_id"] + ":sha256:" + sha(self.authority.read(REGISTRATION)))

    def _binding(self, binding):
        need(type(binding) is intake.OwnerBinding and binding.fixture_only is False and binding.local_root == WORKSPACE and
             binding.source_directory == WORKSPACE / SOURCE_BUNDLE and dict(binding.request) == dict(self.request), "EXACT_ORIGINAL_ECO_OWNER_BINDING_REQUIRED")
        self._validate_request(binding.request)

    def authenticated_role(self):
        self.authority.replay()
        return self.authority.registration["consumer"]["owner"]["economic_role"]

    def verify_member_review(self, binding, descriptor, original_profile_raw):
        self._binding(binding)
        pin = self.authority.release_files.get(descriptor.get("path"))
        need(pin is not None and _pin(original_profile_raw) == {key: pin[key] for key in ("bytes", "sha256")} and
             _pin(original_profile_raw) == {key: descriptor[key] for key in ("bytes", "sha256")}, "ROOT_SERVICE_MEMBER_ORIGINAL_PIN_MISMATCH")
        profile = strict(original_profile_raw, "original_reviewed_service_profile")
        subject = profile.get("subject")
        accepted = self.authority.registration["review"]["subjects"]
        need(type(subject) is dict and len([row for row in accepted if row == subject]) == 1, "ROOT_SINGLE_FINAL_REVIEW_SUBJECT_MISMATCH")
        review = profile.get("review_binding", {})
        signature = self.authority.registration["review"]["final_scoped_signature"]
        declared = review.get("signature_ref")
        need(type(declared) is dict and {key: declared.get(key) for key in ("bytes", "sha256")} ==
             {key: signature[key] for key in ("bytes", "sha256")}, "ORIGINAL_SCOPED_FINAL_SIGNATURE_PIN_MISMATCH")
        # The actual original signature and non-author QA were issued by the
        # registered owner and pinned by independently accepted Root issuance.
        # Merely setting review.state='signed' in an arbitrary file cannot pass.
        self.authority.read_pin(signature)
        self.authority.read_pin(self.authority.registration["review"]["non_author_QA"])
        self.authority.replay()

    def _payload(self, payload, local_path):
        need(Path(local_path) == WORKSPACE / LOCAL_NAMESPACE, "ORIGINAL_SERVICE_ADMISSION_NAMESPACE_REQUIRED")
        release = self.authority.registration["release"]
        need(payload["bundle_sha256"] == release["bundle_sha256"] and payload["envelope"]["producer_commit"] == release["producer_commit"], "ROOT_RELEASE_ADMISSION_PAYLOAD_MISMATCH")
        need({row["id"] for row in self.authority.registration["review"]["subjects"]} == set(payload["profiles"]), "ROOT_REVIEW_RELEASE_MEMBER_SET_MISMATCH")

    def _admission_bytes(self, payload):
        registration = self.authority.registration
        return canonical({"schema_version": "mas-original-owner-scoped-eco-service-admission/1.0",
            "registration_id": registration["registration_id"], "release_id": registration["release"]["release_id"],
            "family": intake.FAMILY, "mode_id": intake.MODE, "workflow_path": intake.PATH,
            "local_namespace": LOCAL_NAMESPACE, "bundle_sha256": payload["bundle_sha256"],
            "manifest_sha256": self.authority.release_files["release_manifest.json"]["sha256"],
            "envelope_sha256": self.authority.release_files["transport_envelope.json"]["sha256"],
            "original_owner": registration["consumer"]["owner"],
            "Root_registration_sha256": sha(self.authority.read(REGISTRATION)),
            "Root_nonrevocation_sha256": sha(self.authority.read(NONREVOCATION)),
            "Root_delivery_sha256": sha(self.authority.read(DELIVERY)),
            "consumer_source_commit": registration["consumer"]["source"]["commit"],
            "scientific_ready": False, "formal_candidate_admitted": False, "Store_written": False,
            "permission_boundary": "exact_service_evidence_only_not_an_objective_or_building_assessment"})

    def admit_local(self, binding, payload, local_path):
        self._binding(binding)
        self._permission("complete_local_service_intake")
        self._payload(payload, local_path)
        self.authority.replay()
        raw = self._admission_bytes(payload)
        _write_once(ADMISSION, raw)
        self.authority.read(ADMISSION, _pin(raw))
        self.authority.replay()
        return ADMISSION + "#sha256=" + sha(raw)

    def require_admission(self, binding, payload, local_path):
        self._binding(binding)
        self._permission("exact_admitted_service_resolution")
        self._payload(payload, local_path)
        expected = self._admission_bytes(payload)
        try:
            actual = self.authority.read(ADMISSION, _pin(expected))
        except OSError as error:
            raise ValueError("ORIGINAL_LOCAL_ECO_SERVICE_ADMISSION_NOT_BOUND") from error
        need(actual == expected, "ORIGINAL_LOCAL_ECO_SERVICE_ADMISSION_MISMATCH")
        self.authority.replay()
        return ADMISSION + "#sha256=" + sha(actual)

    def _admitted_payload(self, binding):
        """Read exact local members, retain original handles beyond qualification."""
        request = intake._request(self.authority.registration["release"]["release_id"],
            self.authority.release_files["transport_envelope.json"]["sha256"],
            self.authority.release_files["release_manifest.json"]["sha256"])
        target = WORKSPACE / LOCAL_NAMESPACE
        with intake._payload_handles(target, request, fixture_only=False, with_intake=True) as (payload, files, _):
            for name, raw in files.items():
                need(self.authority.read(LOCAL_NAMESPACE + "/" + name) == raw, "LOCAL_ADMITTED_ORIGINAL_BYTES_MISMATCH")
            for descriptor in payload["index"]["members"]:
                self.verify_member_review(binding, descriptor, files[descriptor["path"]])
            reference = self.require_admission(binding, payload, target)
        self.authority.replay()
        return payload, reference

    def qualify_eco_project_inputs(self, binding, *, request, candidate_source_refs, project_context, project_inputs):
        self._binding(binding)
        self._permission("execute_eco_project")
        self.authority.assert_source_refs(candidate_source_refs)
        from .project_inputs import qualify_project
        return qualify_project(self, binding, request=request, candidate_source_refs=candidate_source_refs,
                               project_context=project_context, project_inputs=project_inputs)

    def qualify_maintenance_inputs(self, binding, *, request, candidate_source_refs, context, installed_cost_basis, discount_context):
        self._binding(binding)
        self._permission("consume_maintenance_sensitivity")
        self.authority.assert_source_refs(candidate_source_refs)
        from .project_inputs import qualify_maintenance
        return qualify_maintenance(self, binding, request=request, candidate_source_refs=candidate_source_refs,
                                   context=context, installed_cost_basis=installed_cost_basis, discount_context=discount_context)


def _resolve_original_owner(*, request, family, consumer_contract, candidate_source_refs):
    return _OriginalEconomicOwner(request=request, family=family, consumer_contract=consumer_contract,
                                  candidate_source_refs=candidate_source_refs)
