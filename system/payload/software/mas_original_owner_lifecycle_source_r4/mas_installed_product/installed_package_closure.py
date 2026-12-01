"""Finite local-package Source proposal; parsing/Origin checks issue no grants.

Immutable Source/evidence selections are independent of local actor, installer,
Reader, review/admission, method and unit qualification. No directory scan, Root
runtime, arbitrary plugin callback, Store, clock, default package or latest alias.
"""
from __future__ import annotations

import ast
import builtins
import contextlib
import dataclasses
import hashlib
import importlib.machinery
import importlib.util
from importlib._bootstrap_external import _NamespacePath
import json
import ntpath
import re
import struct
import sys
from decimal import Decimal
from types import CodeType, FunctionType, MappingProxyType, MemberDescriptorType, ModuleType

from .installed_original_file_custody import (
    FixedLocalRoots, InstalledFileCustody, safe_relative_path)

SCHEMA_ID = "mas-local-package-closure/0.1-source-proposed"
QUALIFICATION = "SOURCE_PROPOSED_LOCAL_DATA_NO_QUALIFICATION"
NO_GRANTS = MappingProxyType({
    "installation_qualification_created": False,
    "actor_qualification_created": False,
    "runtime_qualification_created": False,
    "reader_qualification_created": False,
    "scientific_ready": False, "release_admitted": False,
    "new_machine_input_allowed": False, "current_activation": False,
    "production_consumption_allowed": False})
_FIELDS = frozenset(("schema_version", "closure_id", "closure_kind", "package_id",
                     "package_version", "mode_id", "profile", "manifest_relative_path",
                     "member_count", "members", "schema_refs", "provenance",
                     "permitted_use", "qualification", "no_grants"))
_MEMBER_FIELDS = frozenset(("member_id", "relative_path", "classification",
                            "record_id", "version", "schema_id", "schema_version",
                            "bytes", "sha256", "mode_id", "source_export_ids"))
_SCHEMA_FIELDS = frozenset(("member_id", "schema_id", "schema_version", "sha256"))
_REF_FIELDS = frozenset(("path", "bytes", "sha256"))
_PROVENANCE_FIELDS = frozenset(("source_owner", "source_commit", "source_tree",
                               "origin_manifest_sha256"))
_PHYSICAL_FIELDS = frozenset(("member_id", "classification", "root_id",
                              "relative_path", "physical_pin"))
_HEX64 = re.compile(r"^[0-9a-f]{64}$")
_HEX40 = re.compile(r"^[0-9a-f]{40}$")
_IDENTIFIER = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,127}$")
_PACKAGE_CATALOG = frozenset(("mas_installed_product/__init__.py",
    "mas_installed_product/backend/__init__.py", "mas_installed_product/core/__init__.py",
    "mas_installed_product/backend/seven_v1_3/__init__.py",
    "mas_source_c_static_consumer/__init__.py",
    "mas_source_c_static_consumer/root_source_family_copy_r1/docs/framework/control_state/__init__.py"))
_CATALOG = {
    "mas_installed_product/local_original_store_readonly_inventory.py": (
        "mas_installed_product.local_original_store_readonly_inventory",
        ("read_original_existing_store_full_inventory_source_v1",)),
    "mas_installed_product/local_offline_protocol_codec_source_proposed.py": (
        "mas_installed_product.local_offline_protocol_codec_source_proposed",
        ("ProposedProtocolRefusal", "ProposedProtocolUnavailable",
         "inspect_proposed_protocol_data", "inspect_proposed_issuer_binding_data",
         "inspect_proposed_policy_data", "inspect_original_statement_proof_join",
         "verify_ed25519_message_mechanism_fixture",
         "verify_original_statement_signature_source_proposed")),
    "mas_installed_product/local_offline_trust_provisioner_source_proposed.py": (
        "mas_installed_product.local_offline_trust_provisioner_source_proposed",
        ("OriginalOfflineTrustCandidate", "prepare_original_offline_trust_candidate_v1",
         "replay_original_offline_trust_candidate_v1", "inspect_original_role_policy_v1",
         "inspect_original_operation_policy_v1", "authenticate_original_statement_candidate_v1",
         "candidate_interface_status_v1", "OriginalProtectedCredentialCustody",
         "provision_original_local_anchor_v1", "assert_original_anchor_custody_v1",
         "assert_original_protected_statement_v1", "assert_original_protected_validity_v1",
         "assert_original_protected_operation_v1", "emit_original_offline_acceptance_v1",
         "form_original_statement_proof_envelope_source_data_v1", "protected_custody_failure",
         "borrow_original_pre_anchor_credential_custody_v1",
         "assert_original_pre_anchor_custody_v1")),
    "mas_installed_product/local_original_credential_custodian.py": (
        "mas_installed_product.local_original_credential_custodian",
        ("OriginalLocalCredentialCustodian", "retain_original_credential_custodian_v1",
         "original_custodian_failure_custody",
         "inspect_original_independent_custodian_intake_source_data_v1")),
    # Exact independently authored receiver/producer Source selections are
    # mechanical rows only; actual independent acceptance remains external.
    "mas_installed_product/local_original_independent_custodian_intake.py": (
        "mas_installed_product.local_original_independent_custodian_intake",
        ("OriginalAcceptedCredentialCustodianInput",
         "_accept_from_original_producer_v1",
         "original_independent_intake_failure_custody", "_source", "_invoke",
         "_assert_supported_receiver_helper_route_v2")),
    "mas_installed_product/local_original_independent_custodian_input_producer.py": (
        "mas_installed_product.local_original_independent_custodian_input_producer",
        ("produce_original_accepted_credential_custodian_input_v1",
         "original_accepted_input_producer_failure_custody",
         "_assert_original_accepted_input_v1", "_assert_original_selection_v1",
         "_assert_original_snapshot_v1", "_original_key_epoch_v1",
         "_assert_original_intent_v1", "_replay_original_inputs_v1",
         "_assert_original_pre_anchor_inputs_v1", "_root_code")),
    "mas_installed_product/__init__.py": ("mas_installed_product", ()),
    "mas_installed_product/backend/__init__.py": ("mas_installed_product.backend", ()),
    "mas_installed_product/core/__init__.py": ("mas_installed_product.core", ()),
    "mas_installed_product/installed_original_file_custody.py": (
        "mas_installed_product.installed_original_file_custody",
        ("InstalledCustodyRefusal", "FixedLocalRoots", "InstalledFileCustody",
         "safe_relative_path", "failure_custody")),
    "mas_installed_product/installed_package_closure.py": (
        "mas_installed_product.installed_package_closure",
        ("LocalClosureRefusal", "ParsedLocalClosure", "LocalClosureCustody",
         "inspect_local_manifest", "hold_local_closure",
         "original_local_closure_hold_failure_custody_v1",
         "assert_installed_source_exports")),
    "mas_installed_product/local_application_authentication_r2.py": (
        "mas_installed_product.local_application_authentication_r2",
        ("LocalApplicationQualificationUnavailable",
         "validate_local_application_scope_v1", "validate_local_application_cleanup_v1",
         "validate_local_scientific_eligibility_v1", "validate_local_cold_recovery_v1",
         "qualification_failure_custody",
         "read_local_scientific_method_producer_acceptance_v1")),
    "mas_installed_product/local_original_phase_inputs.py": (
        "mas_installed_product.local_original_phase_inputs",
        ("LocalOriginalInputRefusal", "LocalInputDataObservation",
         "inspect_local_input_association_source_data",
         "local_bind_first_wall_input_association_v1",
         "local_get_first_wall_business_tuple_v1",
         "local_get_first_wall_scientific_evidence_v1",
         "local_get_first_wall_scientific_selection_v1",
         "inspect_local_original_quantity_binding_source_data",
         "local_get_first_wall_original_quantity_bindings_v1",
         "LocalColdRecoveryDataObservation", "inspect_local_cold_recovery_source_data",
         "local_bind_read_only_cold_recovery_v1")),
    "mas_installed_product/local_original_phase_boundary.py": (
        "mas_installed_product.local_original_phase_boundary",
        ("hold_local_first_wall_effect_boundary_v1",)),
    "mas_installed_product/local_entry.py": (
        "mas_installed_product.local_entry",
        ("LocalInstallationRefusal", "LocalInstallationQualificationUnavailable",
         "LocalPhaseState", "LocalInstallationScope", "LocalOwnerLease",
         "create_local_installation_scope_v1",
         "verify_local_installation_actor_binding_v1", "verify_local_cleanup_binding_v1",
         "verify_local_scientific_binding_v1",
         "read_local_scientific_method_producer_binding_v1", "verify_local_cold_recovery_binding_v1",
         "plan_local_cold_read_head_data", "local_failure_custody",
         "IndependentLocalInstallationTrustAnchor", "create_local_installed_store_scope_v1",
         "get_current_local_installation_scope_v1",
         "retain_local_partial_store_before_resources_v1",
         "retain_local_completed_store_namespace_v1", "acquire_local_first_wall_store_bridge_v1",
         "inspect_local_p0_delegation_source_data_v1",
         "_provision_original_p0_anchor_from_custody_v1", "assert_original_closed_existing_store_checkpoint_v1", "original_closed_existing_store_inventory_function_v1", "assert_original_existing_store_live_binding_v1")),
    "mas_installed_product/backend/application.py": (
        "mas_installed_product.backend.application",
        ("Store", "_FirstWallOperation", "_FirstWallStoreBridge", "acquire_original_first_wall_store_bridge", "assert_original_live_store_continuity_binding_v1")),
    "mas_installed_product/backend/reviewed_material_store.py": (
        "mas_installed_product.backend.reviewed_material_store",
        ("ReviewedMaterialStore", "namespace")),
    "mas_installed_product/backend/first_wall_producer.py": (
        "mas_installed_product.backend.first_wall_producer",
        ("CurrentR3ProducerRefusal", "CurrentR3ProducerUnavailable",
         "inspect_current_r3_method_requirements_source", "produce_baseline_source_mechanism",
         "produce_baseline_qualified", "producer_failure_custody")),
    "mas_installed_product/backend/selected_env_calculation.py": (
        "mas_installed_product.backend.selected_env_calculation",
        ("reconcile_quantity", "calculate_indicator_impact", "EnvNumericRefusal",
         "calculate_native_volume_intensity_impact")),
    "mas_installed_product/backend/mode_release_custody.py": (
        "mas_installed_product.backend.mode_release_custody",
        ("validate_transport_envelope",)),
    "mas_installed_product/backend/first_wall_request_candidate.py": (
        "mas_installed_product.backend.first_wall_request_candidate",
        ("parse_raw", "canonical", "validate_scope_source", "validate_first_wall_owner_request_source", "validate_first_wall_result_read_request_source", "validate_first_wall_persisted_result_read_packet_source")),
    "mas_installed_product/backend/first_wall_scientific_packet_consumer.py": (
        "mas_installed_product.backend.first_wall_scientific_packet_consumer",
        ("CurrentR3ScientificIntakeRefusal", "CurrentR3ScientificIntakeUnavailable",
         "consume_first_wall_scientific_packet", "replay_first_wall_scientific_packet_source",
         "scientific_intake_failure_custody")),
    "mas_installed_product/backend/material_scientific_reader.py": (
        "mas_installed_product.backend.material_scientific_reader",
        ("MaterialScientificReaderRefusal", "MaterialScientificSelectionObservation",
         "inspect_material_scientific_projection_source_proposed")),
    "mas_installed_product/backend/scientific_intake.py": (
        "mas_installed_product.backend.scientific_intake",
        ("ScientificIntakeRefusal", "ScientificIntakeUnavailable", "ScientificIntakeObservation",
         "inspect_first_wall_scientific_intake_source_proposed",
         "consume_first_wall_scientific_packet", "required_production_seams",
         "inspect_first_wall_reference_area_use_source_proposed")),
    "mas_installed_product/backend/scientific_path_token_mapper.py": (
        "mas_installed_product.backend.scientific_path_token_mapper",
        ("ScientificPathMappingRefusal", "map_scientific_path_token_source_proposed",
         "map_scientific_scope_source_proposed", "inspect_path_mapping_source_proposal")),
    "mas_installed_product/backend/env_r3_quantity_adapter.py": (
        "mas_installed_product.backend.env_r3_quantity_adapter",
        ("R3QuantityAdapterRefusal", "adapt_r3_quantity_reconciliation_source_proposed")),
    "mas_installed_product/backend/first_wall_application.py": (
        "mas_installed_product.backend.first_wall_application",
        ("OriginalFirstWallApplicationCandidate", "FirstWallApplicationUnavailable", "FirstWallLocalInputRefusal", "bootstrap_original_first_wall_application")),
    "mas_installed_product/backend/first_wall_original_binding.py": (
        "mas_installed_product.backend.first_wall_original_binding",
        ("_OriginalFirstWallBinding", "_construct_original_first_wall_binding")),
    "mas_installed_product/backend/first_wall_owner_branch_body.py": (
        "mas_installed_product.backend.first_wall_owner_branch_body",
        ("FirstWallOwnerPortUnbound", "_FirstWallOwnerBranchBody", "_construct_first_wall_body_after_held_prelaunch")),
    "mas_installed_product/local_owning_acceptance_verifier.py": (
        "mas_installed_product.local_owning_acceptance_verifier",
        ("LocalAcceptanceRefusal", "LocalAcceptanceUnavailable",
         "LocalOfflineTrustBinding", "LocalPreStoreVerification",
         "OriginalExistingStoreContinuityVerification",
         "verify_original_existing_store_continuity_v1",
         "bind_local_offline_trust_from_bootstrap_v1", "verify_pre_store_installation_actor_v1",
         "verify_local_installation_actor_acceptance_v1", "verify_local_cleanup_acceptance_v1",
         "verify_local_scientific_acceptance_v1", "verify_local_cold_recovery_acceptance_v1",
         "qualification_failure_custody", "inspect_local_offline_acceptance_source_data",
         "read_local_scientific_method_producer_acceptance_v1",
         "inspect_original_scientific_method_producer_transport_source_data")),
    "mas_installed_product/local_original_store_continuity.py": (
        "mas_installed_product.local_original_store_continuity",
        ("OriginalStoreContinuityRefusal", "OriginalStoreContinuityUnavailable",
         "OriginalStoreContinuityBorrow", "prepare_original_store_continuity_v1",
         "adopt_original_store_continuity_v1", "original_store_continuity_failure_v1")), "mas_installed_product/local_original_store_checkpoint.py": ("mas_installed_product.local_original_store_checkpoint", ("OriginalStoreCheckpointUnavailable", "OriginalStoreCheckpointRefusal", "parse_original_store_checkpoint_continuity_source_v1", "original_store_checkpoint_dependency_refs_source_v1", "original_store_migration_dependency_refs_source_v1", "parse_original_store_migration_action_source_v1", "original_store_checkpoint_dependency_refs_new_binding_origin_source_v1", "parse_original_store_checkpoint_continuity_new_binding_origin_source_v1")),
    "mas_installed_product/first_wall_method_producer_inner_validator.py": (
        "mas_installed_product.first_wall_method_producer_inner_validator",
        ("FirstWallInnerDataRefusal", "FirstWallInnerDataUnavailable",
         "validate_first_wall_method_producer_inner_source_v2")),
    "mas_source_c_static_consumer/__init__.py": ("mas_source_c_static_consumer", ()),
    "mas_source_c_static_consumer/source_c_static_material_source_profile_selection.py": (
        "mas_source_c_static_consumer.source_c_static_material_source_profile_selection",
        ("SourceCStaticRefusal", "SourceCStaticUnavailable", "LocalSourceCFamilyFiles",
         "SourceCStaticProfile", "hold_source_c_local_files", "select_source_c_static_profile",
         "construct_source_c_independent_expected_context", "source_c_failure_custody")),
    "mas_source_c_static_consumer/source_c_static_material_release_adapter.py": (
        "mas_source_c_static_consumer.source_c_static_material_release_adapter",
        ("verify_source_c_static_package", "source_c_static_verification_failure")),
    "mas_source_c_static_consumer/root_source_family_copy_r1/docs/framework/verify_formal_static_material_release.py": (
        "docs.framework.verify_formal_static_material_release",
        ("StaticReleaseError", "ExpectedContext", "verify_package")),
    "mas_source_c_static_consumer/root_source_family_copy_r1/docs/framework/control_state/canonical.py": (
        "docs.framework.control_state.canonical",
        ("canonical_json_bytes", "sha256_bytes", "bytes_identity", "file_identity",
         "load_exact_json", "load_exact_json_bytes", "require_exact_keys", "verify_identity")),
    "mas_source_c_static_consumer/root_source_family_copy_r1/docs/framework/control_state/__init__.py": (
        "docs.framework.control_state",
        ("canonical_json_bytes", "file_identity", "sha256_bytes")),
    "mas_installed_product/backend/seven_v1_3/__init__.py": (
        "mas_installed_product.backend.seven_v1_3", ()),
    "mas_installed_product/backend/path_a.py": (
        "mas_installed_product.backend.path_a", ("encode", "digest", "identity", "sha", "keys", "require", "MODES", "METHOD", "load", "CEILING", "MATERIAL_SLOTS", "COMPONENT_TYPES")),
    "mas_installed_product/backend/assessment_receipt_chain.py": (
        "mas_installed_product.backend.assessment_receipt_chain", ("decode", "sha")),
    "mas_installed_product/backend/candidate_semantics.py": (
        "mas_installed_product.backend.candidate_semantics", ("selected_successor", "STATE", "EXPECTED")),
    "mas_installed_product/backend/path_a_assessment_store.py": (
        "mas_installed_product.backend.path_a_assessment_store", ("AssessmentStore",)),
    "mas_installed_product/backend/production_custody.py": (
        "mas_installed_product.backend.production_custody", ("ProductionCustodyPolicy",)),
    "mas_installed_product/core/area_fixed_spec.py": (
        "mas_installed_product.core.area_fixed_spec", ("canonical", "digest", "need", "closed", "number", "render", "text")),
    "mas_installed_product/backend/seven_v1_3/store.py": (
        "mas_installed_product.backend.seven_v1_3.store", ("attach_existing", "namespace", "SevenMaterialStore")),
    "mas_installed_product/backend/seven_v1_3/preimage.py": (
        "mas_installed_product.backend.seven_v1_3.preimage", ("parse_strict",)),
    "mas_installed_product/backend/first_wall_scientific_input_candidate.py": (
        "mas_installed_product.backend.first_wall_scientific_input_candidate", ("validate_scientific_input_raw", "source_input_requirements")),
    "mas_installed_product/backend/col_adopted_report.py": (
        "mas_installed_product.backend.col_adopted_report", ("pointer",)),
    "mas_installed_product/core/path_b_event_allocation.py": (
        "mas_installed_product.core.path_b_event_allocation", ("allocate",)),
    "mas_installed_product/backend/candidate_semantics_core.py": (
        "mas_installed_product.backend.candidate_semantics_core", ("SELECTED_CANDIDATE", "EXPECTED_CANDIDATE_MEMBERS", "validate_candidate_bundle")),
    "mas_installed_product/core/foundation_flooring_successor.py": (
        "mas_installed_product.core.foundation_flooring_successor", ("prepare_catalogue", "validate_binding")),
    "mas_installed_product/backend/path_a_assessment.py": (
        "mas_installed_product.backend.path_a_assessment", ("canonical", "digest", "load", "require", "scope", "sha", "validate_predecessor")),
    "mas_installed_product/installed_source_loader.py": (
        "mas_installed_product.installed_source_loader",
        ("LocalSourceLoadRefusal", "LocalSourceLoadUnavailable", "InstalledSourceLoader",
         "inspect_fixed_source_selection_v1", "loader_failure_custody",
         "prepare_original_finite_source_peer_capsule_v1", "replay_original_finite_source_peer_local_v1",
         "original_finite_source_peer_rows_v1", "original_finite_source_peer_status_v1",
         "require_original_finite_source_peer_join_v1")),
}

# Only this independently selected receiving class has the new phase1 ABI.
# The whole held class Source guard still proves every method's original code.
_FIXED_RECEIVER_PRE_ANCHOR_METHODS = {
    "mas_installed_product.local_original_independent_custodian_intake": (
        "OriginalAcceptedCredentialCustodianInput",
        "assert_original_pre_anchor_inputs_v1",
        ("original_mas_custody", "independent_selection_ref",
         "independent_selection_raw", "original_pre_anchor_inputs")),
}

_FIXED_MUTABLE_STATE_NAMES = {
    "mas_installed_product.local_original_store_readonly_inventory": (),
    "mas_installed_product.installed_original_file_custody": ("_FAILURES", "_NATIVE_BINDINGS_V1"),
    "mas_installed_product.installed_package_closure": ("_BINDINGS", "_HOLD_FAILURES"),
    "mas_installed_product.local_application_authentication_r2": ("_FAILURES",),
    "mas_installed_product.local_original_phase_inputs": ("_ASSOCIATIONS", "_ASSOCIATION_HISTORY"),
    "mas_installed_product.local_original_phase_boundary": ("_BOUNDARIES",),
    "mas_installed_product.local_entry": ("_SCOPES", "_LEASES", "_FAILURES", "_BOOTSTRAPS", "_INSTALLED", "_P0_ANCHORS"),
    "mas_installed_product.local_offline_protocol_codec_source_proposed": (),
    "mas_installed_product.local_offline_trust_provisioner_source_proposed": ("_PROTECTED", "_CUSTODY_FAILURES"),
    "mas_installed_product.local_original_credential_custodian": ("_CUSTODIANS", "_CUSTODIAN_FAILURES"),
    "mas_installed_product.local_original_independent_custodian_intake": ("_INPUTS", "_INTAKE_FAILURES"),
    "mas_installed_product.local_original_independent_custodian_input_producer": ("_ACCEPTED", "_PRODUCER_FAILURES"),
    "mas_installed_product": (),
    "mas_installed_product.backend": (),
    "mas_installed_product.core": (),
    "mas_installed_product.backend.application": (),
    "mas_installed_product.backend.reviewed_material_store": (),
    "mas_installed_product.backend.first_wall_producer": ("_FAILURES",),
    "mas_installed_product.backend.selected_env_calculation": (),
    "mas_installed_product.backend.mode_release_custody": (),
    "mas_installed_product.backend.first_wall_request_candidate": (),
    "mas_installed_product.backend.first_wall_scientific_packet_consumer": ("_FAILURES",),
    "mas_installed_product.backend.material_scientific_reader": (),
    "mas_installed_product.backend.scientific_intake": (),
    "mas_installed_product.backend.scientific_path_token_mapper": (),
    "mas_installed_product.backend.env_r3_quantity_adapter": (),
    "mas_installed_product.backend.first_wall_application": (),
    "mas_installed_product.backend.first_wall_original_binding": ("_BINDINGS",),
    "mas_installed_product.backend.first_wall_owner_branch_body": (),
    "mas_installed_product.local_owning_acceptance_verifier": (
        "_TRUSTS", "_PRE_STORE", "_SCOPE_BINDINGS", "_FAILURES", "_EXISTING"),
    "mas_installed_product.local_original_store_continuity": ("_BORROWS", "_FAILURES"), "mas_installed_product.local_original_store_checkpoint": (),
    "mas_installed_product.first_wall_method_producer_inner_validator": (),
    "mas_source_c_static_consumer": (),
    "mas_source_c_static_consumer.source_c_static_material_source_profile_selection": (
        "_HOLDS", "_SELECTIONS", "_EXPECTATIONS", "_FAILURES"),
    "mas_source_c_static_consumer.source_c_static_material_release_adapter": ("_FAILURES",),
    "docs.framework.verify_formal_static_material_release": (),
    "docs.framework.control_state.canonical": (),
    "docs.framework.control_state": (),
    "mas_installed_product.backend.seven_v1_3": (),
    "mas_installed_product.backend.path_a": (),
    "mas_installed_product.backend.assessment_receipt_chain": (),
    "mas_installed_product.backend.candidate_semantics": (),
    "mas_installed_product.backend.path_a_assessment_store": (),
    "mas_installed_product.backend.production_custody": (),
    "mas_installed_product.core.area_fixed_spec": (),
    "mas_installed_product.backend.seven_v1_3.store": (),
    "mas_installed_product.backend.seven_v1_3.preimage": (),
    "mas_installed_product.backend.first_wall_scientific_input_candidate": (),
    "mas_installed_product.backend.col_adopted_report": (),
    "mas_installed_product.core.path_b_event_allocation": (),
    "mas_installed_product.backend.candidate_semantics_core": (),
    "mas_installed_product.core.foundation_flooring_successor": (),
    "mas_installed_product.backend.path_a_assessment": (),
    "mas_installed_product.installed_source_loader": ("_FAILURES", "_FINITE_SOURCE_PEER_CAPSULES"),
}
_FIXED_DATA_EXPORTS = {
    "mas_installed_product.backend.path_a": (
        "MATERIAL_SLOTS", "COMPONENT_TYPES", "MODES", "METHOD", "CEILING"),
    "mas_installed_product.backend.candidate_semantics_core": (
        "SELECTED_CANDIDATE", "EXPECTED_CANDIDATE_MEMBERS"),
    "mas_installed_product.backend.candidate_semantics": ("STATE", "EXPECTED"),
}
_FIXED_DATACLASS_CLASSES = {
    "mas_installed_product.local_original_phase_inputs": (
        "LocalInputDataObservation", "_LocalAssociation", "LocalColdRecoveryDataObservation"),
    "mas_installed_product.local_original_phase_boundary": ("_BoundaryState",),
    "mas_installed_product.backend.mode_release_custody": ("ValidatedModeReleaseEnvelope",),
    "mas_installed_product.backend.production_custody": ("ProductionCustodyPolicy",),
    "mas_installed_product.backend.material_scientific_reader": (
        "MaterialScientificSelectionObservation",),
    "mas_installed_product.backend.scientific_intake": ("ScientificIntakeObservation",),
    "docs.framework.verify_formal_static_material_release": ("ExpectedContext",),
}
# These parents have no initializer Source in this fixed SourceC family.
# They must be genuine PEP420 namespaces beside the retained control_state Source.
_FIXED_NAMESPACE_PACKAGES = {
    "docs": ("docs.framework.control_state", 3),
    "docs.framework": ("docs.framework.control_state", 2),
}
_FIXED_FUNCTION_REEXPORTS = {
    "docs.framework.control_state": (
        ("canonical_json_bytes", "canonical_json_bytes"),
        ("file_identity", "file_identity"), ("sha256_bytes", "sha256_bytes")),
}
LOCAL_MUTABLE_STATE_NAMES = ("_BINDINGS", "_HOLD_FAILURES")
_BINDINGS = {}
_HOLD_FAILURES = {}

class LocalClosureRefusal(ValueError):
    def __init__(self, code):
        self.code = code
        super().__init__(code)

def _require(condition, code):
    if not condition:
        raise LocalClosureRefusal(code)

def _id(value):
    _require(type(value) is str and _IDENTIFIER.fullmatch(value),
             "LOCAL_CLOSURE_EXPLICIT_ID_REQUIRED")
    return value

def _schema_identifier(value):
    _require(type(value) is str and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.:/#-]*", value),
             "LOCAL_SCHEMA_IDENTIFIER_REQUIRED")
    return value

def _ref(value):
    _require(type(value) is dict and set(value) == _REF_FIELDS and
             type(value["path"]) is str and value["path"] and
             type(value["bytes"]) is int and value["bytes"] >= 0 and
             type(value["sha256"]) is str and _HEX64.fullmatch(value["sha256"]),
             "LOCAL_CLOSURE_RAW_REFERENCE_REQUIRED")
    return MappingProxyType(dict(value))

def _pairs(pairs):
    out = {}
    for key, value in pairs:
        _require(key not in out, "LOCAL_CLOSURE_DUPLICATE_JSON_KEY")
        out[key] = value
    return out

def _constant_refusal(token):
    raise LocalClosureRefusal("LOCAL_CLOSURE_NONFINITE_JSON_REFUSED")

def _decode(raw):
    _require(type(raw) is bytes, "LOCAL_CLOSURE_ORIGINAL_BYTES_REQUIRED")
    return json.loads(raw.decode("utf-8"), object_pairs_hook=_pairs,
                      parse_float=Decimal, parse_constant=_constant_refusal)

def _freeze(value):
    if type(value) is dict:
        return MappingProxyType({key: _freeze(item) for key, item in value.items()})
    if type(value) is list:
        return tuple(_freeze(item) for item in value)
    _require(type(value) in (str, int, bool, type(None)),
             "LOCAL_CLOSURE_METADATA_SCALAR_REQUIRED")
    return value

def _thaw(value):
    if type(value) is MappingProxyType:
        return {key: _thaw(item) for key, item in value.items()}
    if type(value) is tuple:
        return [_thaw(item) for item in value]
    return value

class ParsedLocalClosure:
    __slots__ = ("_raw", "_reference", "_data", "_members")
    def __init__(self, raw, reference, data):
        object.__setattr__(self, "_raw", raw)
        object.__setattr__(self, "_reference", reference)
        object.__setattr__(self, "_data", _freeze(data))
        object.__setattr__(self, "_members", MappingProxyType({
            row["member_id"]: _freeze(row) for row in data["members"]}))
    def __setattr__(self, name, value):
        raise LocalClosureRefusal("LOCAL_PARSED_CLOSURE_IMMUTABLE")
    @property
    def raw(self):
        return self._raw
    @property
    def reference(self):
        return self._reference
    @property
    def data(self):
        return self._data
    def member(self, member_id):
        _require(member_id in self._members, "LOCAL_CLOSURE_MEMBER_NOT_SELECTED")
        return self._members[member_id]

def inspect_local_manifest(raw, *, manifest_ref, roots):
    """Validate original envelope Source/DATA only; never local admission."""
    _require(type(roots) is FixedLocalRoots, "LOCAL_CLOSURE_FIXED_ROOTS_REQUIRED")
    reference = _ref(manifest_ref)
    _require(type(raw) is bytes, "LOCAL_CLOSURE_ORIGINAL_BYTES_REQUIRED")
    _require(len(raw) == reference["bytes"] and
             hashlib.sha256(raw).hexdigest() == reference["sha256"],
             "LOCAL_CLOSURE_ORIGINAL_MANIFEST_PIN")
    data = _decode(raw)
    _require(type(data) is dict and set(data) == _FIELDS and
             data["schema_version"] == SCHEMA_ID,
             "LOCAL_CLOSURE_EXACT_SCHEMA_REQUIRED")
    for key in ("closure_id", "package_id", "package_version"):
        _id(data[key])
    kind, mode = data["closure_kind"], data["mode_id"]
    _require(kind in ("installed_application", "static_evidence_package"),
             "LOCAL_CLOSURE_KIND_REQUIRED")
    _require(type(data["profile"]) is dict and set(data["profile"]) == {"id", "version"},
             "LOCAL_CLOSURE_PROFILE_CLOSED_FIELDS")
    expected_profile = ("mas-local-installed-source" if kind == "installed_application"
                        else "mas-local-static-envelope")
    _require(data["profile"] == {"id": expected_profile, "version": "0.1-source-proposed"},
             "LOCAL_CLOSURE_EXPLICIT_SUPPORTED_PROFILE_REQUIRED")
    if kind == "installed_application":
        _require(mode is None and data["permitted_use"] == "source_engineering_only",
                 "LOCAL_INSTALLED_SOURCE_MODE_OR_USE")
        root = roots.installation_pin
        prefix = ()
    else:
        _require(mode in ("material_mode", "component_mode") and
                 data["permitted_use"] in ("evidence_data_readonly", "legacy_sealed_readonly"),
                 "LOCAL_STATIC_MODE_OR_USE")
        root = roots.inbox_pin
        prefix = (mode, data["package_id"], data["package_version"])
    relative = safe_relative_path(data["manifest_relative_path"])
    expected_path = ntpath.join(root["path"], *prefix, *relative)
    _require(ntpath.normcase(ntpath.normpath(reference["path"])) ==
             ntpath.normcase(ntpath.normpath(expected_path)),
             "LOCAL_MANIFEST_ROOT_NAMESPACE_JOIN")
    _require(data["qualification"] == QUALIFICATION and
             type(data["no_grants"]) is dict and set(data["no_grants"]) == set(NO_GRANTS)
             and all(data["no_grants"][key] is False for key in NO_GRANTS),
             "LOCAL_CLOSURE_NO_GRANTS_REQUIRED")
    provenance = data["provenance"]
    _require(type(provenance) is dict and set(provenance) == _PROVENANCE_FIELDS,
             "LOCAL_CLOSURE_PROVENANCE_CLOSED_FIELDS")
    _id(provenance["source_owner"])
    for key in ("source_commit", "source_tree"):
        _require(provenance[key] is None or type(provenance[key]) is str and
                 _HEX40.fullmatch(provenance[key]), "LOCAL_CLOSURE_PROVENANCE_GIT_PIN")
    _require(provenance["origin_manifest_sha256"] is None or
             type(provenance["origin_manifest_sha256"]) is str and
             _HEX64.fullmatch(provenance["origin_manifest_sha256"]),
             "LOCAL_CLOSURE_PROVENANCE_RAW_PIN")
    members = data["members"]
    _require(type(members) is list and members and
             type(data["member_count"]) is int and data["member_count"] == len(members),
             "LOCAL_CLOSURE_ACTUAL_MEMBER_COUNT")
    ids, paths = set(), set()
    for row in members:
        _require(type(row) is dict and set(row) == _MEMBER_FIELDS,
                 "LOCAL_CLOSURE_MEMBER_CLOSED_FIELDS")
        member_id = _id(row["member_id"])
        _require(member_id != "@manifest", "LOCAL_MANIFEST_RESERVED_ID")
        safe_relative_path(row["relative_path"])
        folded = row["relative_path"].casefold()
        _require(member_id not in ids and folded not in paths and
                 folded != data["manifest_relative_path"].casefold(),
                 "LOCAL_CLOSURE_MEMBER_DUPLICATE")
        ids.add(member_id)
        paths.add(folded)
        for key in ("record_id", "version", "schema_version"):
            _id(row[key])
        _schema_identifier(row["schema_id"])
        _require(type(row["bytes"]) is int and row["bytes"] >= 0 and
                 type(row["sha256"]) is str and _HEX64.fullmatch(row["sha256"]),
                 "LOCAL_CLOSURE_MEMBER_RAW_PIN")
        _require(type(row["source_export_ids"]) is list and
                 all(type(name) is str and name.isidentifier()
                     for name in row["source_export_ids"]) and
                 len(set(row["source_export_ids"])) == len(row["source_export_ids"]),
                 "LOCAL_CLOSURE_SOURCE_EXPORT_IDS_REQUIRED")
        if kind == "static_evidence_package":
            _require(row["classification"] == "static_evidence" and
                     row["mode_id"] == mode and row["source_export_ids"] == [],
                     "LOCAL_STATIC_MEMBER_MODE_CLASS")
        else:
            _require(row["classification"] in ("installed_source", "installed_runtime_data")
                     and row["mode_id"] is None, "LOCAL_INSTALLED_MEMBER_MODE_CLASS")
            if row["classification"] == "installed_source":
                _require(row["bytes"] > 0, "LOCAL_INSTALLED_SOURCE_NOT_EMPTY")
                if row["relative_path"] in _CATALOG:
                    _require(tuple(row["source_export_ids"]) ==
                             _CATALOG[row["relative_path"]][1],
                             "LOCAL_FIXED_SOURCE_EXPORT_DECLARATION")
                else:
                    # Other actual Source can be held as inert bytes. It cannot
                    # gain an executable export through manifest declarations.
                    _require(row["source_export_ids"] == [],
                             "LOCAL_SOURCE_EXPORT_DECLARATION_NOT_DELIVERED")
            else:
                _require(row["source_export_ids"] == [] and
                         row["relative_path"] not in _CATALOG and
                         ntpath.basename(row["relative_path"]) not in {
                             ntpath.basename(path) for path in _CATALOG
                             if path not in _PACKAGE_CATALOG},
                         "LOCAL_SOURCE_CLASSIFICATION_PRECEDENCE")
    refs = data["schema_refs"]
    _require(type(refs) is list, "LOCAL_SCHEMA_REFERENCES_REQUIRED")
    by_id = {row["member_id"]: row for row in members}
    seen_schema = set()
    for ref in refs:
        _require(type(ref) is dict and set(ref) == _SCHEMA_FIELDS and
                 ref["member_id"] in by_id and ref["member_id"] not in seen_schema,
                 "LOCAL_SCHEMA_MEMBER_REFERENCE_JOIN")
        row = by_id[ref["member_id"]]
        _require(all(ref[key] == row[key] for key in _SCHEMA_FIELDS),
                 "LOCAL_SCHEMA_ID_VERSION_ORIGINAL_HASH_JOIN")
        seen_schema.add(ref["member_id"])
    return ParsedLocalClosure(raw, reference, data)

class LocalClosureCustody:
    """Borrowed parsed manifest + same finite physical owner; no new Store."""
    __slots__ = ("parsed", "physical", "_physical_ids")
    def __init__(self, parsed, physical):
        _require(type(parsed) is ParsedLocalClosure and type(physical) is InstalledFileCustody,
                 "LOCAL_CLOSURE_ACTUAL_OBJECTS_REQUIRED")
        self.parsed, self.physical = parsed, physical
        self._physical_ids = tuple(row["member_id"] for row in parsed.data["members"])
    def replay(self):
        rows = self.physical.replay()
        _require(self.physical.member_raw("@manifest") == self.parsed.raw,
                 "LOCAL_MANIFEST_RETAINED_RAW_JOIN")
        for member_id in self._physical_ids:
            selected, raw = self.parsed.member(member_id), self.physical.member_raw(member_id)
            _require(len(raw) == selected["bytes"] and
                     hashlib.sha256(raw).hexdigest() == selected["sha256"],
                     "LOCAL_MEMBER_RETAINED_RAW_JOIN")
        return rows
    def member_raw(self, member_id):
        self.parsed.member(member_id)
        return self.physical.member_raw(member_id)
    def member_selection(self, member_id):
        self.parsed.member(member_id)
        return self.physical.member_selection(member_id)
    def original_runtime_selections_v1(self):
        """Borrow only the finite original runtime rows held by this physical owner."""
        _require(type(self) is LocalClosureCustody and type(self.physical) is InstalledFileCustody,
                 "LOCAL_RUNTIME_ORIGINAL_CLOSURE_PHYSICAL_OWNER_REQUIRED")
        return InstalledFileCustody.original_runtime_selections_v1(self.physical)
    def original_runtime_raw_v1(self, member_id):
        _require(type(self) is LocalClosureCustody and type(self.physical) is InstalledFileCustody,
                 "LOCAL_RUNTIME_ORIGINAL_CLOSURE_PHYSICAL_OWNER_REQUIRED")
        return InstalledFileCustody.original_runtime_raw_v1(self.physical, member_id)
    def close(self, original_first_cause=None):
        return self.physical.close(original_first_cause)

def hold_local_closure(parsed, *, roots, physical_rows, ancestor_rows,
                       external_runtime_evidence=None, external_runtime_rows=(),
                       external_runtime_ancestor_rows=()):
    """Open exactly manifest+declared members after all pure input joins."""
    # Only actual local objects and entered/returned facts are retained.
    # The owning F still authenticates this Source and its original top-Code.
    physical, custody = None, None
    physical_constructor_entered = physical_constructor_returned = False
    open_entered = open_returned = replay_entered = replay_returned = False
    registry = _HOLD_FAILURES
    producer = hold_local_closure
    producer_code = sys._getframe().f_code
    physical_class, custody_class = InstalledFileCustody, LocalClosureCustody
    try:
        _require(type(registry) is dict and type(producer) is FunctionType and
                 producer.__code__ is producer_code and producer.__globals__ is globals(),
                 "LOCAL_HOLD_ORIGINAL_PRODUCER_REQUIRED")
        _require(type(parsed) is ParsedLocalClosure and type(roots) is FixedLocalRoots and
                 type(physical_rows) in (list, tuple), "LOCAL_CLOSURE_HOLD_INPUTS_REQUIRED")
        expected_ids = {"@manifest"} | {r["member_id"] for r in parsed.data["members"]}
        _require(len(physical_rows) == len(expected_ids) and
                 {r["member_id"] for r in physical_rows} == expected_ids,
                 "LOCAL_CLOSURE_PHYSICAL_EXACT_SET")
        data = parsed.data
        static = data["closure_kind"] == "static_evidence_package"
        root_id = "inbox" if static else "installation"
        prefix = (data["mode_id"], data["package_id"], data["package_version"]) if static else ()
        members = {r["member_id"]: r for r in data["members"]}
        for row in physical_rows:
            _require(type(row) is dict and set(row) == _PHYSICAL_FIELDS,
                     "LOCAL_CLOSURE_PHYSICAL_ROW_CLOSED_FIELDS")
            member_id = row["member_id"]
            selected = members.get(member_id)
            relative = data["manifest_relative_path"] if member_id == "@manifest" else selected["relative_path"]
            wanted = "/".join(prefix + tuple(relative.split("/")))
            classification = ("static_evidence" if static else "installed_runtime_data") if member_id == "@manifest" else selected["classification"]
            _require(row["root_id"] == root_id and row["relative_path"] == wanted and
                     row["classification"] == classification,
                     "LOCAL_CLOSURE_PHYSICAL_NAMESPACE_CLASS_JOIN")
            pin = row["physical_pin"]
            reference = parsed.reference if member_id == "@manifest" else selected
            _require(type(pin) is dict and pin["bytes"] == reference["bytes"] and
                     pin["sha256"] == reference["sha256"],
                     "LOCAL_CLOSURE_PHYSICAL_CONTENT_PIN_JOIN")
        physical_constructor_entered = True
        physical = InstalledFileCustody(roots, manifest_ref=dict(parsed.reference),
                                       member_rows=physical_rows, ancestor_rows=ancestor_rows,
                                       external_runtime_evidence=external_runtime_evidence,
                                       external_runtime_rows=external_runtime_rows,
                                       external_runtime_ancestor_rows=external_runtime_ancestor_rows)
        physical_constructor_returned = True
        open_entered = True
        physical.open_once()
        open_returned = True
        custody = LocalClosureCustody(parsed, physical)
        replay_entered = True
        custody.replay()
        replay_returned = True
        return custody
    except BaseException as error:
        # Bare raise keeps the original first cause. No cleanup is fabricated.
        try:
            registry[id(error)] = _OriginalLocalClosureHoldFailure(error, physical, custody,
                registry, producer, producer_code, globals(), physical_class, custody_class,
                physical_constructor_entered, physical_constructor_returned,
                open_entered, open_returned, replay_entered, replay_returned)
        except BaseException:
            # Retain the actual recording failure as exception context without
            # replacing the first error or its existing explicit cause. A missing
            # authentic sidecar remains unknown to the caller, never a new owner.
            raise error
        raise


class _OriginalLocalClosureHoldFailure:
    """Private actual-hold failure record; not a credential or owner input."""
    __slots__ = ("state", "registry", "producer", "code", "namespace",
                 "physical_class", "custody_class")
    def __init__(self, error, physical, custody, registry, producer, code, namespace,
                 physical_class, custody_class, physical_constructor_entered,
                 physical_constructor_returned, open_entered, open_returned,
                 replay_entered, replay_returned):
        frame = sys._getframe(1)
        _require(frame.f_globals is globals() and frame.f_code is code and
                 producer is hold_local_closure and producer.__code__ is code and
                 frame.f_locals.get("error") is error and
                 frame.f_locals.get("physical") is physical and
                 frame.f_locals.get("custody") is custody and
                 frame.f_locals.get("registry") is registry and
                 frame.f_locals.get("physical_class") is physical_class and
                 frame.f_locals.get("custody_class") is custody_class,
                 "LOCAL_HOLD_FAILURE_ORIGINAL_FRAME_REQUIRED")
        flags = dict(physical_constructor_entered=physical_constructor_entered,
                     physical_constructor_returned=physical_constructor_returned,
                     open_entered=open_entered, open_returned=open_returned,
                     replay_entered=replay_entered, replay_returned=replay_returned)
        _require(all(type(value) is bool and frame.f_locals.get(name) is value
                     for name, value in flags.items()),
                 "LOCAL_HOLD_FAILURE_ORIGINAL_CALL_FACTS_REQUIRED")
        state = dict(first=error, secondary=(), original_physical=physical,
                     original_custody=custody, **flags)
        for name, value in (("state", MappingProxyType(state)), ("registry", registry),
                            ("producer", producer), ("code", code), ("namespace", namespace),
                            ("physical_class", physical_class), ("custody_class", custody_class)):
            object.__setattr__(self, name, value)
    def __setattr__(self, name, value):
        raise LocalClosureRefusal("LOCAL_HOLD_FAILURE_RECORD_READONLY")


def original_local_closure_hold_failure_custody_v1(original_error):
    """Return fresh closed10 facts for the same original hold exception.

    Constructor not entered means no owner was created here. Entered without
    returned/actual object remains unknown. The caller authenticates this Source5
    function against held top-Code and its original private producer registry.
    Close is exclusively the actual Source4 owner route with its truthful receipt;
    these facts neither close resources nor establish runtime qualification.
    """
    record = _HOLD_FAILURES.get(id(original_error))
    _require(type(record) is _OriginalLocalClosureHoldFailure and
             record.registry is _HOLD_FAILURES and record.namespace is globals() and
             record.producer is hold_local_closure and type(record.producer) is FunctionType
             and record.producer.__code__ is record.code
             and record.producer.__globals__ is record.namespace and
             record.state["first"] is original_error,
             "LOCAL_HOLD_FAILURE_ORIGINAL_RECORD_REQUIRED")
    physical, custody = record.state["original_physical"], record.state["original_custody"]
    _require(record.physical_class is InstalledFileCustody and
             record.custody_class is LocalClosureCustody and
             (physical is None or type(physical) is record.physical_class) and
             (custody is None or type(custody) is record.custody_class
              and custody.physical is physical),
             "LOCAL_HOLD_FAILURE_ORIGINAL_OWNER_DRIFT")
    return dict(record.state)


def _constant_state(value):
    kind = type(value)
    if kind is CodeType:
        return ("code", _code_state(value))
    if kind is float:
        return ("float", struct.pack(">d", value))
    if kind is complex:
        return ("complex", struct.pack(">dd", value.real, value.imag))
    if kind is tuple:
        return ("tuple", tuple(_constant_state(item) for item in value))
    if kind is frozenset:
        return ("frozenset", frozenset(_constant_state(item) for item in value))
    _require(kind in (str, bytes, int, bool, type(None), type(Ellipsis)),
             "LOCAL_SOURCE_CODE_CONSTANT_TYPE")
    return (kind.__name__, value)

def _code_state(code):
    _require(type(code) is CodeType, "LOCAL_ORIGINAL_CODE_OBJECT_REQUIRED")
    fields = ("co_argcount", "co_posonlyargcount", "co_kwonlyargcount", "co_nlocals",
              "co_stacksize", "co_flags", "co_code", "co_names", "co_varnames",
              "co_filename", "co_name", "co_qualname", "co_firstlineno", "co_linetable",
              "co_exceptiontable", "co_freevars", "co_cellvars", "co_lnotab")
    return tuple((name, getattr(code, name)) for name in fields) + (
        ("co_consts", tuple(_constant_state(value) for value in code.co_consts)),)

def _semantic_state(value):
    if type(value) is MappingProxyType:
        return ("mappingproxy", tuple((key, _semantic_state(item)) for key, item in value.items()))
    if type(value) is dict:
        return ("dict", tuple((key, _semantic_state(item)) for key, item in value.items()))
    if type(value) is list:
        return ("list", tuple(_semantic_state(item) for item in value))
    if type(value) is tuple:
        return ("tuple", tuple(_semantic_state(item) for item in value))
    if type(value) in (set, frozenset):
        return (type(value).__name__, frozenset(_semantic_state(item) for item in value))
    if type(value) is FunctionType:
        return ("function", id(value), id(value.__code__), _code_state(value.__code__),
                id(value.__globals__), id(value.__defaults__), id(value.__kwdefaults__))
    if type(value) in (str, bytes, int, bool, type(None), float, complex, CodeType, type(Ellipsis)):
        return _constant_state(value)
    return ("original_object", type(value), id(value))

def _nested_code(code, name):
    rows = [item for item in code.co_consts if type(item) is CodeType and item.co_name == name]
    _require(len(rows) == 1, "LOCAL_DECLARED_SOURCE_CODE_REQUIRED")
    return rows[0]

def _default_value(value, node, function):
    try:
        return ast.literal_eval(value)
    except (ValueError, TypeError):
        # Only the two retained scientific DATA parsers use this exact
        # Source-declared integer default. The earlier global literal replay
        # already joins MAX_RAW_BYTES to the held Source assignment.
        _require(isinstance(value, ast.Name) and value.id == "MAX_RAW_BYTES" and
                 node.name == "_parse" and function.__qualname__ == "_parse" and
                 function.__module__ in (
                    "mas_installed_product.backend.first_wall_scientific_packet_consumer_candidate",
                    "mas_installed_product.backend.first_wall_scientific_input_candidate") and
                 type(function.__globals__.get(value.id)) is int,
                 "LOCAL_NONLITERAL_DEFAULT_REQUIRES_SOURCE_SUCCESSION")
        return function.__globals__[value.id]

def _literal_defaults(node, function):
    expected = []
    for value in node.args.defaults:
        try:
            expected.append(_default_value(value, node, function))
        except (ValueError, TypeError):
            raise LocalClosureRefusal("LOCAL_NONLITERAL_DEFAULT_REQUIRES_SOURCE_SUCCESSION")
    actual = function.__defaults__
    _require(_semantic_state(actual) == _semantic_state(tuple(expected) if expected else None),
             "LOCAL_ORIGINAL_FUNCTION_DEFAULTS")
    expected_kw = {}
    for argument, value in zip(node.args.kwonlyargs, node.args.kw_defaults):
        if value is not None:
            try:
                expected_kw[argument.arg] = _default_value(value, node, function)
            except (ValueError, TypeError):
                raise LocalClosureRefusal("LOCAL_NONLITERAL_DEFAULT_REQUIRES_SOURCE_SUCCESSION")
    _require(_semantic_state(function.__kwdefaults__) ==
             _semantic_state(expected_kw if expected_kw else None),
             "LOCAL_ORIGINAL_FUNCTION_KWDEFAULTS")

def _function(node, actual, expected_code, module_dict, module_name, qualname):
    _require(type(actual) is FunctionType and actual.__globals__ is module_dict and
             actual.__module__ == module_name and actual.__qualname__ == qualname and
             _code_state(actual.__code__) == _code_state(expected_code),
             "LOCAL_ORIGINAL_FUNCTION_CODE_CORRESPONDENCE")
    _literal_defaults(node, actual)
    return actual

def _literal_assignments(nodes, actual_dict, mutable_names=()):
    for node in nodes:
        if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
            try:
                wanted = ast.literal_eval(node.value)
            except (ValueError, TypeError):
                expression = node.value
                if (isinstance(expression, ast.Call) and isinstance(expression.func, ast.Name)
                    and expression.func.id in ("frozenset", "MappingProxyType", "tuple")
                    and len(expression.args) == 1 and not expression.keywords):
                    try:
                        literal = ast.literal_eval(expression.args[0])
                    except (ValueError, TypeError):
                        # Fixed original WALL_SLOTS slice, never eval() or a
                        # source-supplied callable/attribute/default constructor.
                        is_wall = (node.targets[0].id == "WALL_SLOTS" and
                            expression.func.id == "frozenset" and
                            actual_dict.get("__name__") in (
                                "mas_installed_product.backend.first_wall_scientific_packet_consumer_candidate",
                                "mas_installed_product.backend.first_wall_scientific_input_candidate"))
                        if not is_wall:
                            continue
                        slice_node = expression.args[0]
                        _require(isinstance(slice_node, ast.Subscript) and
                            isinstance(slice_node.value, ast.Name) and
                            slice_node.value.id == "CATALOGUE" and
                            isinstance(slice_node.slice, ast.Slice) and
                            isinstance(slice_node.slice.lower, ast.Constant) and
                            slice_node.slice.lower.value == 3 and
                            isinstance(slice_node.slice.upper, ast.Constant) and
                            slice_node.slice.upper.value == 7 and
                            slice_node.slice.step is None,
                            "LOCAL_FIXED_SOURCE_WALL_SLICE_REQUIRED")
                        declarations = [item for item in nodes if
                            isinstance(item, ast.Assign) and len(item.targets) == 1 and
                            isinstance(item.targets[0], ast.Name) and
                            item.targets[0].id == "CATALOGUE"]
                        _require(len(declarations) == 1,
                                 "LOCAL_FIXED_SOURCE_CATALOGUE_DECLARATION")
                        original_catalogue = ast.literal_eval(declarations[0].value)
                        _require(type(original_catalogue) is tuple and
                            _semantic_state(actual_dict.get("CATALOGUE")) ==
                            _semantic_state(original_catalogue),
                            "LOCAL_FIXED_SOURCE_CATALOGUE_LITERAL_JOIN")
                        literal = original_catalogue[3:7]
                    constructor = {"frozenset": frozenset, "MappingProxyType": MappingProxyType,
                                   "tuple": tuple}[expression.func.id]
                    wanted = constructor(literal)
                elif (isinstance(expression, ast.Call) and
                      isinstance(expression.func, ast.Attribute) and
                      isinstance(expression.func.value, ast.Name) and
                      expression.func.value.id == "re" and expression.func.attr == "compile"
                      and len(expression.args) == 1 and not expression.keywords):
                    pattern = ast.literal_eval(expression.args[0])
                    actual = actual_dict.get(node.targets[0].id)
                    _require(type(actual) is re.Pattern and actual.pattern == pattern and
                             actual.flags == re.UNICODE,
                             "LOCAL_SOURCE_LITERAL_REGEX_DRIFT")
                    continue
                else:
                    continue
            name = node.targets[0].id
            if name in mutable_names:
                _require(type(actual_dict.get(name)) in (dict, list, set),
                         "LOCAL_DECLARED_MUTABLE_STATE_OBJECT_REQUIRED")
                continue
            _require(name in actual_dict and
                     _semantic_state(actual_dict[name]) == _semantic_state(wanted),
                     "LOCAL_SOURCE_LITERAL_GLOBAL_DRIFT")

def _held_standard_runtime_raw(custody, filename, missing_code):
    """Unique held SDK file for actual stdlib code correspondence, no path reader."""
    _require(type(custody) is LocalClosureCustody and
             type(custody.physical) is InstalledFileCustody and type(filename) is str,
             "LOCAL_STANDARD_RUNTIME_ORIGINAL_CUSTODY_REQUIRED")
    wanted = ntpath.normcase(ntpath.normpath(filename))
    rows = []
    for member in custody.parsed.data["members"]:
        if member["classification"] != "installed_runtime_data":
            continue
        selection = LocalClosureCustody.member_selection(custody, member["member_id"])
        if ntpath.normcase(ntpath.normpath(selection["physical_pin"]["path"])) == wanted:
            rows.append((member["member_id"],
                         LocalClosureCustody.member_raw(custody, member["member_id"])))
    for selection in LocalClosureCustody.original_runtime_selections_v1(custody):
        if selection["classification"] != "installed_runtime_data":
            continue
        if ntpath.normcase(ntpath.normpath(selection["physical_pin"]["path"])) == wanted:
            rows.append((selection["member_id"],
                         LocalClosureCustody.original_runtime_raw_v1(
                             custody, selection["member_id"])))
    _require(len(rows) == 1 and type(rows[0][1]) is bytes, missing_code)
    return rows[0]

def _dataclass_repr_runtime_source(custody):
    """Authenticate only the standard recursive_repr used by DTO generation."""
    module = sys.modules.get("reprlib")
    _require(type(module) is ModuleType, "LOCAL_DATACLASS_REPR_RUNTIME_MODULE")
    namespace = vars(module)
    spec, loader, filename = (namespace.get("__spec__"), namespace.get("__loader__"),
                              namespace.get("__file__"))
    _require(type(spec) is importlib.machinery.ModuleSpec and
        type(loader) is importlib.machinery.SourceFileLoader and spec.loader is loader and
        spec.name == namespace.get("__name__") == "reprlib" and
        namespace.get("__package__") == "" and spec.has_location is True and
        type(filename) is str and spec.origin == filename and
        spec.submodule_search_locations is None and
        vars(loader).get("name") == "reprlib" and vars(loader).get("path") == filename and
        (namespace.get("__builtins__") is builtins or
         namespace.get("__builtins__") is vars(builtins)),
        "LOCAL_DATACLASS_REPR_RUNTIME_SPEC")
    member_id, raw = _held_standard_runtime_raw(
        custody, filename, "LOCAL_DATACLASS_REPR_RUNTIME_SOURCE_NOT_SELECTED")
    custody.replay()
    tree, expected = ast.parse(raw, filename=filename), compile(
        raw, filename, "exec", dont_inherit=True)
    nodes = [node for node in tree.body if isinstance(node, ast.FunctionDef) and
             node.name == "recursive_repr"]
    _require(len(nodes) == 1 and not nodes[0].decorator_list,
             "LOCAL_DATACLASS_REPR_SOURCE_DECLARATION")
    function = namespace.get("recursive_repr")
    code = _nested_code(expected, "recursive_repr")
    _require(type(function) is FunctionType and function.__globals__ is namespace and
        function.__module__ == "reprlib" and function.__qualname__ == "recursive_repr" and
        _code_state(function.__code__) == _code_state(code) and
        _semantic_state(function.__defaults__) ==
            _semantic_state(tuple(ast.literal_eval(value) for value in nodes[0].args.defaults)) and
        function.__kwdefaults__ is None and vars(function) == {},
        "LOCAL_DATACLASS_REPR_ORIGINAL_FUNCTION")
    thread = sys.modules.get("_thread")
    _require(type(thread) is ModuleType, "LOCAL_DATACLASS_REPR_THREAD_MODULE")
    get_ident = namespace.get("get_ident")
    _require(get_ident is vars(thread).get("get_ident") and
        type(get_ident) is type(pow) and get_ident.__name__ == "get_ident" and
        get_ident.__module__ == "_thread" and get_ident.__self__ is thread,
        "LOCAL_DATACLASS_REPR_BUILTIN_SOURCE_IMPORT")
    return (member_id, module, function,
            _nested_code(_nested_code(code, "decorating_function"), "wrapper"),
            _descriptor_state(function),
            tuple((name, _semantic_state(value)) for name, value in sorted(namespace.items())
                  if not name.startswith("__")))


def _dataclass_runtime_source(custody):
    """Verify the actually retained stdlib Source used by local DTO generation.

    This is a dependency correspondence check, not installed-runtime, actor or
    Reader qualification. No file is reopened and no runtime module is executed.
    """
    _require(type(dataclasses) is ModuleType and sys.modules.get("dataclasses") is dataclasses,
             "LOCAL_DATACLASS_ORIGINAL_RUNTIME_MODULE")
    namespace = vars(dataclasses)
    spec, loader, filename = (namespace.get("__spec__"), namespace.get("__loader__"),
                              namespace.get("__file__"))
    _require(type(spec) is importlib.machinery.ModuleSpec and
             type(loader) is importlib.machinery.SourceFileLoader and
             spec.loader is loader and spec.name == "dataclasses" and
             namespace.get("__name__") == "dataclasses" and
             namespace.get("__package__") == "" and spec.has_location is True and
             type(filename) is str and spec.origin == filename and
             spec.submodule_search_locations is None and
             vars(loader).get("name") == "dataclasses" and
             vars(loader).get("path") == filename and
             (namespace.get("__builtins__") is builtins or
              namespace.get("__builtins__") is vars(builtins)),
             "LOCAL_DATACLASS_ORIGINAL_RUNTIME_SPEC")
    member_id, raw = _held_standard_runtime_raw(
        custody, filename, "LOCAL_DATACLASS_RUNTIME_SOURCE_NOT_SELECTED")
    custody.replay()
    expected, tree = (compile(raw, filename, "exec", dont_inherit=True),
                      ast.parse(raw, filename=filename))
    repr_source = _dataclass_repr_runtime_source(custody)
    _require(namespace.get("recursive_repr") is repr_source[2],
             "LOCAL_DATACLASS_REPR_ORIGINAL_IMPORT")
    source_functions, source_classes, source_default_rows = {}, {}, []
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            actual = namespace.get(node.name)
            _require(node.decorator_list == [] and type(actual) is FunctionType and
                     actual.__globals__ is namespace and actual.__module__ == "dataclasses" and
                     actual.__qualname__ == node.name and
                     _code_state(actual.__code__) ==
                         _code_state(_nested_code(expected, node.name)),
                     "LOCAL_DATACLASS_RUNTIME_FUNCTION_SOURCE")
            source_functions[node.name] = _descriptor_state(actual)
            source_default_rows.append((node, actual))
        elif isinstance(node, ast.ClassDef):
            actual = namespace.get(node.name)
            _require(node.decorator_list == [] and type(actual) is type and
                     actual.__module__ == "dataclasses" and actual.__qualname__ == node.name,
                     "LOCAL_DATACLASS_RUNTIME_CLASS_SOURCE")
            class_namespace, class_code = vars(actual), _nested_code(expected, node.name)
            bases = []
            for base in node.bases:
                _require(isinstance(base, ast.Name),
                         "LOCAL_DATACLASS_RUNTIME_CLASS_BASE_SOURCE")
                bases.append(namespace.get(base.id, vars(builtins).get(base.id)))
            _require(actual.__bases__ == tuple(bases or (object,)),
                     "LOCAL_DATACLASS_RUNTIME_CLASS_BASE_SOURCE")
            names = {"__module__", "__doc__"}
            slots = None
            for child in node.body:
                if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    names.add(child.name)
                    method = class_namespace.get(child.name)
                    decorators = [item.id for item in child.decorator_list
                                  if isinstance(item, ast.Name)]
                    fixed_repr = (node.name == "Field" and child.name == "__repr__" and
                        len(child.decorator_list) == 1 and
                        isinstance(child.decorator_list[0], ast.Call) and
                        isinstance(child.decorator_list[0].func, ast.Name) and
                        child.decorator_list[0].func.id == "recursive_repr" and
                        not child.decorator_list[0].args and
                        not child.decorator_list[0].keywords)
                    _require(fixed_repr or
                        (len(decorators) == len(child.decorator_list) and
                         decorators in ([], ["staticmethod"], ["classmethod"])),
                        "LOCAL_DATACLASS_RUNTIME_METHOD_DECORATOR")
                    if fixed_repr:
                        _require(type(method) is FunctionType and
                            method.__globals__ is vars(repr_source[1]) and
                            _code_state(method.__code__) == _code_state(repr_source[3]) and
                            method.__module__ == "dataclasses" and
                            method.__qualname__ == "Field.__repr__" and
                            method.__defaults__ is None and method.__kwdefaults__ is None and
                            set(vars(method)) == {"__wrapped__"} and
                            method.__closure__ is not None,
                            "LOCAL_DATACLASS_FIELD_REPR_ORIGINAL_WRAPPER")
                        cells = dict(zip(method.__code__.co_freevars,
                                         (cell.cell_contents for cell in method.__closure__)))
                        _require(set(cells) == {"fillvalue", "repr_running", "user_function"} and
                            cells["fillvalue"] == repr_source[2].__defaults__[0] and
                            type(cells["repr_running"]) is set and not cells["repr_running"],
                            "LOCAL_DATACLASS_FIELD_REPR_ORIGINAL_CLOSURE")
                        _require(vars(method)["__wrapped__"] is cells["user_function"] and
                            type(cells["user_function"]) is FunctionType and
                            method.__name__ == cells["user_function"].__name__ and
                            method.__annotations__ is cells["user_function"].__annotations__,
                            "LOCAL_DATACLASS_FIELD_REPR_SOURCE_METADATA")
                        method = cells["user_function"]
                    elif decorators:
                        descriptor_type = staticmethod if decorators == ["staticmethod"] else classmethod
                        _require(type(method) is descriptor_type,
                                 "LOCAL_DATACLASS_RUNTIME_METHOD_DESCRIPTOR")
                        method = method.__func__
                    elif node.name == "InitVar" and child.name == "__class_getitem__":
                        # CPython creates this one Source-defined special
                        # method as an implicit classmethod.
                        _require(type(method) is classmethod,
                                 "LOCAL_DATACLASS_RUNTIME_METHOD_DESCRIPTOR")
                        method = method.__func__
                    _require(type(method) is FunctionType and method.__globals__ is namespace and
                             method.__module__ == "dataclasses" and
                             method.__qualname__ == node.name + "." + child.name and
                             _code_state(method.__code__) ==
                                 _code_state(_nested_code(class_code, child.name)),
                             "LOCAL_DATACLASS_RUNTIME_METHOD_SOURCE")
                    source_default_rows.append((child, method))
                elif isinstance(child, ast.Assign):
                    for target in child.targets:
                        _require(isinstance(target, ast.Name),
                                 "LOCAL_DATACLASS_RUNTIME_CLASS_ASSIGNMENT")
                        names.add(target.id)
                        if target.id == "__slots__":
                            slots = ast.literal_eval(child.value)
                        elif node.name == "Field" and target.id == "__class_getitem__":
                            expression = child.value
                            _require(isinstance(expression, ast.Call) and
                                isinstance(expression.func, ast.Name) and
                                expression.func.id == "classmethod" and
                                len(expression.args) == 1 and not expression.keywords and
                                isinstance(expression.args[0], ast.Attribute) and
                                isinstance(expression.args[0].value, ast.Name) and
                                expression.args[0].value.id == "types" and
                                expression.args[0].attr == "GenericAlias" and
                                type(class_namespace.get(target.id)) is classmethod and
                                class_namespace[target.id].__func__ is type(list[int]),
                                "LOCAL_DATACLASS_FIELD_GENERIC_ALIAS_SOURCE")
            for generated in ("__firstlineno__", "__static_attributes__"):
                if generated in class_namespace:
                    _require(generated in class_code.co_names and
                             _constant_state(class_namespace[generated]) in tuple(
                                 _constant_state(value) for value in class_code.co_consts),
                             "LOCAL_DATACLASS_RUNTIME_COMPILER_METADATA")
                    names.add(generated)
            if slots is not None:
                declared_slots = slots if type(slots) in (list, tuple) else (slots,)
                _require(all(type(name) is str for name in declared_slots),
                         "LOCAL_DATACLASS_RUNTIME_SLOT_DECLARATION")
                for slot_name in declared_slots:
                    descriptor = class_namespace.get(slot_name)
                    # Inspect only a real builtin slot descriptor; never read
                    # a replaced property or foreign owner's descriptor first.
                    _require(type(descriptor) is MemberDescriptorType and
                             descriptor.__objclass__ is actual and
                             descriptor.__name__ == slot_name,
                             "LOCAL_DATACLASS_RUNTIME_ORIGINAL_SLOT_DESCRIPTOR")
                names.update(declared_slots)
            else:
                names.update(("__dict__", "__weakref__"))
            for generated in ("__dict__", "__weakref__"):
                if generated not in class_namespace:
                    names.discard(generated)
            _require(set(class_namespace) == names,
                     "LOCAL_DATACLASS_RUNTIME_CLASS_DESCRIPTOR_SET")
            _literal_assignments(node.body, class_namespace)
            source_classes[node.name] = tuple((name, _descriptor_state(value))
                                             for name, value in sorted(class_namespace.items()))
    _require("dataclass" in source_functions and "field" in source_functions and
             all(name in source_classes for name in ("Field", "_DataclassParams", "_MISSING_TYPE")),
             "LOCAL_DATACLASS_RUNTIME_GENERATOR_NOT_DELIVERED")
    # Replay the generator's Source literals and fixed standard sentinels
    # before generation. A current default/global snapshot is not provenance.
    _literal_assignments(tree.body, namespace)
    declarations = {node.targets[0].id: node.value for node in tree.body
        if isinstance(node, ast.Assign) and len(node.targets) == 1 and
        isinstance(node.targets[0], ast.Name)}
    for name in ("MISSING", "KW_ONLY", "_HAS_DEFAULT_FACTORY",
                 "_FIELD", "_FIELD_CLASSVAR", "_FIELD_INITVAR"):
        expression = declarations.get(name)
        if expression is None:
            _require(name != "MISSING", "LOCAL_DATACLASS_RUNTIME_MISSING_SENTINEL_SOURCE")
            continue
        _require(isinstance(expression, ast.Call) and
            isinstance(expression.func, ast.Name) and
            expression.func.id in source_classes and not expression.keywords,
            "LOCAL_DATACLASS_RUNTIME_SENTINEL_DECLARATION")
        source_class = namespace[expression.func.id]
        value = namespace.get(name)
        args = tuple(ast.literal_eval(item) for item in expression.args)
        _require(type(value) is source_class and
                 ((args == () and object.__getattribute__(value, "__dict__") == {}) or
                  (expression.func.id == "_FIELD_BASE" and len(args) == 1 and
                   type(args[0]) is str and
                   object.__getattribute__(value, "__dict__") == {"name": args[0]})),
                 "LOCAL_DATACLASS_RUNTIME_SENTINEL_SOURCE")
    empty_metadata = declarations.get("_EMPTY_METADATA")
    _require(isinstance(empty_metadata, ast.Call) and
        isinstance(empty_metadata.func, ast.Attribute) and
        isinstance(empty_metadata.func.value, ast.Name) and
        empty_metadata.func.value.id == "types" and
        empty_metadata.func.attr == "MappingProxyType" and
        len(empty_metadata.args) == 1 and
        ast.literal_eval(empty_metadata.args[0]) == {} and
        not empty_metadata.keywords and
        type(namespace.get("_EMPTY_METADATA")) is MappingProxyType and
        dict(namespace["_EMPTY_METADATA"]) == {},
        "LOCAL_DATACLASS_RUNTIME_EMPTY_METADATA_SOURCE")

    def source_default(expression):
        if isinstance(expression, ast.Name):
            if expression.id in ("MISSING", "KW_ONLY", "_HAS_DEFAULT_FACTORY",
                                  "_FIELD", "_FIELD_CLASSVAR", "_FIELD_INITVAR"):
                _require(expression.id in declarations,
                         "LOCAL_DATACLASS_RUNTIME_DEFAULT_SOURCE_LIMIT")
                return namespace[expression.id]
            if expression.id in source_functions:
                return namespace[expression.id]
            if expression.id in ("dict", "tuple", "str", "int", "bool", "object"):
                _require(expression.id not in namespace,
                         "LOCAL_DATACLASS_RUNTIME_DEFAULT_BUILTIN_SHADOW")
                return vars(builtins)[expression.id]
            raise LocalClosureRefusal("LOCAL_DATACLASS_RUNTIME_DEFAULT_SOURCE_LIMIT")
        return ast.literal_eval(expression)

    for node, function in source_default_rows:
        defaults = tuple(source_default(value) for value in node.args.defaults)
        kwdefaults = {argument.arg: source_default(value)
            for argument, value in zip(node.args.kwonlyargs, node.args.kw_defaults)
            if value is not None}
        _require(_semantic_state(function.__defaults__) ==
                    _semantic_state(defaults if defaults else None) and
                 _semantic_state(function.__kwdefaults__) ==
                    _semantic_state(kwdefaults if kwdefaults else None),
                 "LOCAL_DATACLASS_RUNTIME_FUNCTION_DEFAULT_SOURCE")
    hash_action = declarations.get("_hash_action")
    _require(isinstance(hash_action, ast.Dict) and
             all(key is not None for key in hash_action.keys),
             "LOCAL_DATACLASS_RUNTIME_HASH_TABLE_DECLARATION")
    expected_hash_action = {ast.literal_eval(key): source_default(value)
                            for key, value in zip(hash_action.keys, hash_action.values)}
    _require(type(namespace.get("_hash_action")) is dict and
             _semantic_state(namespace["_hash_action"]) == _semantic_state(expected_hash_action),
             "LOCAL_DATACLASS_RUNTIME_HASH_TABLE_SOURCE")
    # Retain the complete verified generator state before/after generation.
    # Declared runtime ownership/physical qualification remains the caller's.
    _require(repr_source == _dataclass_repr_runtime_source(custody),
             "LOCAL_DATACLASS_REPR_RUNTIME_DRIFT")
    return (member_id, dataclasses, repr_source,
            tuple(sorted(source_functions.items())),
            tuple(sorted(source_classes.items())),
            tuple((name, _semantic_state(value)) for name, value in sorted(namespace.items())
                  if not name.startswith("__") and name not in source_functions
                  and name not in source_classes))

def _generated_correspondence(value, original_class, expected_class, active=None):
    """Compare generated code, never execute an actual generated constructor."""
    if value is original_class or value is expected_class:
        return ("source_dto_class_reference",)
    if active is None:
        active = set()
    kind = type(value)
    if kind in (FunctionType, dict, list, tuple):
        marker = id(value)
        _require(marker not in active, "LOCAL_DATACLASS_GENERATED_CYCLE")
        active.add(marker)
        try:
            if kind is FunctionType:
                closure = () if value.__closure__ is None else tuple(
                    _generated_correspondence(cell.cell_contents, original_class,
                                              expected_class, active)
                    for cell in value.__closure__)
                return ("generated_function", value.__name__, value.__qualname__,
                        value.__module__, id(value.__globals__), _code_state(value.__code__),
                        _generated_correspondence(value.__defaults__, original_class, expected_class, active),
                        _generated_correspondence(value.__kwdefaults__, original_class, expected_class, active),
                        _generated_correspondence(value.__annotations__, original_class, expected_class, active),
                        _generated_correspondence(vars(value), original_class, expected_class, active),
                        closure)
            if kind is dict:
                _require(all(type(key) is str for key in value),
                         "LOCAL_DATACLASS_GENERATED_METADATA_KEYS")
                return ("dict", tuple((key, _generated_correspondence(item, original_class,
                         expected_class, active)) for key, item in sorted(value.items())))
            return (kind.__name__, tuple(_generated_correspondence(item, original_class,
                                         expected_class, active) for item in value))
        finally:
            active.remove(marker)
    if kind in (set, frozenset):
        return (kind.__name__, frozenset(_generated_correspondence(item,
                    original_class, expected_class, active) for item in value))
    if kind is MappingProxyType:
        _require(value is vars(dataclasses)["_EMPTY_METADATA"],
                 "LOCAL_DATACLASS_SOURCE_EMPTY_METADATA_REQUIRED")
        return ("original_standard_empty_metadata", id(value))
    if kind in (property, staticmethod, classmethod):
        raise LocalClosureRefusal("LOCAL_DATACLASS_UNEXPECTED_GENERATED_DESCRIPTOR")
    return _semantic_state(value)

def _dataclass_generated_from_source(node, actual, class_code, module_dict,
                                     custody, keywords, declared_fields):
    """Reconstruct only eight fixed plain DTO templates, not an installed actor.

    The template is private and never published in sys.modules or returned.
    Only the verified stdlib decorator is called. No actual DTO constructor or
    Source-owned method/default factory executes.
    """
    runtime_before = _dataclass_runtime_source(custody)
    annotations = dict(vars(actual)["__annotations__"])
    prototype_namespace = {"__module__": module_dict["__name__"],
        "__qualname__": node.name, "__annotations__": annotations,
        "__doc__": "Private inert DTO Source correspondence template."}
    source_methods = set()
    for child in node.body:
        if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)):
            descriptor = vars(actual).get(child.name)
            decorators = [item.id for item in child.decorator_list
                          if isinstance(item, ast.Name)]
            _require(len(decorators) == len(child.decorator_list) and
                     decorators in ([], ["staticmethod"], ["classmethod"], ["property"]),
                     "LOCAL_DATACLASS_SOURCE_METHOD_DECLARATION")
            method = descriptor
            if decorators == ["staticmethod"]:
                _require(type(descriptor) is staticmethod, "LOCAL_DATACLASS_SOURCE_METHOD_DESCRIPTOR")
                method = descriptor.__func__
            elif decorators == ["classmethod"]:
                _require(type(descriptor) is classmethod, "LOCAL_DATACLASS_SOURCE_METHOD_DESCRIPTOR")
                method = descriptor.__func__
            elif decorators == ["property"]:
                _require(type(descriptor) is property and descriptor.fset is None and descriptor.fdel is None,
                         "LOCAL_DATACLASS_SOURCE_METHOD_DESCRIPTOR")
                method = descriptor.fget
            _function(child, method, _nested_code(class_code, child.name),
                      module_dict, module_dict["__name__"], node.name + "." + child.name)
            prototype_namespace[child.name] = descriptor
            source_methods.add(child.name)
    for child in declared_fields:
        if child.value is None:
            continue
        if isinstance(child.value, ast.Call):
            # The earlier Source field guard permits only these three fixed
            # field(repr=False) forms, never a factory callable.
            prototype_namespace[child.target.id] = dataclasses.field(repr=False)
        else:
            prototype_namespace[child.target.id] = ast.literal_eval(child.value)
    expected_class = type(node.name, (object,), prototype_namespace)
    expected_class = dataclasses.dataclass(expected_class, **keywords)
    runtime_after = _dataclass_runtime_source(custody)
    _require(runtime_before == runtime_after, "LOCAL_DATACLASS_RUNTIME_GENERATOR_DRIFT")
    expected_namespace, actual_namespace = vars(expected_class), vars(actual)
    # Source annotations without defaults leave no class-level field descriptor.
    # Compare private fresh Source/stdlib correspondence before any DTO attribute
    # use. A property/foreign descriptor must not become a first baseline.
    for child in declared_fields:
        name = child.target.id
        _require((name in actual_namespace) == (name in expected_namespace),
                 "LOCAL_DATACLASS_SOURCE_FIELD_DESCRIPTOR_PRESENCE")
        if name in expected_namespace:
            _require(_generated_correspondence(actual_namespace[name], actual, expected_class) ==
                     _generated_correspondence(expected_namespace[name], actual, expected_class),
                     "LOCAL_DATACLASS_SOURCE_FIELD_DESCRIPTOR_CORRESPONDENCE")
    expected_fields = expected_namespace["__dataclass_fields__"]
    _require(tuple(actual_namespace["__dataclass_fields__"]) == tuple(expected_fields),
             "LOCAL_DATACLASS_GENERATED_FIELD_SET")
    field_slots = vars(dataclasses.Field).get("__slots__")
    parameter_slots = vars(type(expected_namespace["__dataclass_params__"])).get("__slots__")
    _require(type(field_slots) in (tuple, list) and
             type(parameter_slots) in (tuple, list) and
             all(type(name) is str for name in tuple(field_slots) + tuple(parameter_slots)),
             "LOCAL_DATACLASS_RUNTIME_METADATA_SLOT_SOURCE")
    # Compare fresh standard defaults/Source literals, not the observed actual
    # Field options as a reconstructed expectation. No default factory runs.
    for name, expected_field in expected_fields.items():
        actual_field = actual_namespace["__dataclass_fields__"][name]
        _require(type(actual_field) is dataclasses.Field and
                 all(_generated_correspondence(getattr(actual_field, slot), actual, expected_class) ==
                     _generated_correspondence(getattr(expected_field, slot), actual, expected_class)
                     for slot in field_slots),
                 "LOCAL_DATACLASS_GENERATED_FIELD_SOURCE_CORRESPONDENCE")
    actual_parameters = actual_namespace["__dataclass_params__"]
    expected_parameters = expected_namespace["__dataclass_params__"]
    _require(type(actual_parameters) is type(expected_parameters) and
             all(_generated_correspondence(getattr(actual_parameters, slot), actual, expected_class) ==
                 _generated_correspondence(getattr(expected_parameters, slot), actual, expected_class)
                 for slot in parameter_slots),
             "LOCAL_DATACLASS_GENERATED_PARAMETER_SOURCE_CORRESPONDENCE")
    generated_names = {"__init__", "__repr__", "__eq__", "__hash__",
                       "__setattr__", "__delattr__", "__match_args__",
                       "__replace__"} - source_methods
    for name in generated_names:
        _require((name in expected_namespace) == (name in actual_namespace),
                 "LOCAL_DATACLASS_GENERATED_DESCRIPTOR_PRESENCE")
        if name in expected_namespace:
            if name == "__replace__":
                original_replace = vars(dataclasses).get("_replace")
                _require(type(original_replace) is FunctionType and
                         original_replace.__globals__ is vars(dataclasses) and
                         actual_namespace[name] is original_replace and
                         expected_namespace[name] is original_replace,
                         "LOCAL_DATACLASS_ORIGINAL_REPLACE_REFERENCE")
            _require(_generated_correspondence(actual_namespace[name], actual, expected_class) ==
                     _generated_correspondence(expected_namespace[name], actual, expected_class),
                     "LOCAL_DATACLASS_GENERATED_SOURCE_CORRESPONDENCE")
    custody.replay()
    return runtime_before

def _generated_dataclass_state(node, actual, namespace, module_dict,
                               class_code, custody):
    """Retain generated DTO mechanics; do not call them Source-defined code."""
    _require(node.name in _FIXED_DATACLASS_CLASSES.get(module_dict.get("__name__"), ())
             and len(node.decorator_list) == 1,
             "LOCAL_DATACLASS_FIXED_DECORATOR")
    decorator = node.decorator_list[0]
    keywords = {}
    if isinstance(decorator, ast.Call):
        _require(isinstance(decorator.func, ast.Name) and decorator.func.id == "dataclass"
                 and not decorator.args, "LOCAL_DATACLASS_FIXED_DECORATOR")
        for keyword in decorator.keywords:
            _require(keyword.arg is not None, "LOCAL_DATACLASS_DECORATOR_CLOSED")
            keywords[keyword.arg] = ast.literal_eval(keyword.value)
    else:
        _require(isinstance(decorator, ast.Name) and decorator.id == "dataclass",
                 "LOCAL_DATACLASS_FIXED_DECORATOR")
    # Authenticate the standard Field/Params descriptors before observing
    # actual metadata attributes; an added getter must not run first.
    _dataclass_runtime_source(custody)
    _require(module_dict.get("dataclass") is dataclasses.dataclass and
             not keywords.get("slots", False) and not keywords.get("weakref_slot", False),
             "LOCAL_GENUINE_STANDARD_DATACLASS_REQUIRED")
    fields = namespace.get("__dataclass_fields__")
    parameters = namespace.get("__dataclass_params__")
    annotations = namespace.get("__annotations__")
    _require(type(fields) is dict and all(type(key) is str for key in fields) and
             type(annotations) is dict and all(type(key) is str for key in annotations) and
             type(parameters) is vars(dataclasses).get("_DataclassParams"),
             "LOCAL_STANDARD_DATACLASS_METADATA_REQUIRED")
    declared_fields = [child for child in node.body
                       if isinstance(child, ast.AnnAssign) and
                       isinstance(child.target, ast.Name)]
    _require(tuple(fields) == tuple(child.target.id for child in declared_fields) and
             set(namespace.get("__annotations__", {})) == set(fields),
             "LOCAL_DATACLASS_SOURCE_FIELDS_REQUIRED")
    field_rows = []
    for child in declared_fields:
        field = fields[child.target.id]
        _require(type(field) is dataclasses.Field,
                 "LOCAL_DATACLASS_ORIGINAL_FIELD_REQUIRED")
        field_name = field.name
        _require(type(field_name) is str and field_name == child.target.id,
                 "LOCAL_DATACLASS_ORIGINAL_FIELD_REQUIRED")
        annotation = namespace["__annotations__"][child.target.id]
        if type(annotation) is str:
            _require(ast.dump(ast.parse(annotation, mode="eval").body) ==
                     ast.dump(child.annotation), "LOCAL_DATACLASS_SOURCE_ANNOTATION")
        elif isinstance(child.annotation, ast.Name):
            _require(annotation is module_dict.get(child.annotation.id,
                     vars(builtins).get(child.annotation.id)),
                     "LOCAL_DATACLASS_SOURCE_ANNOTATION")
        else:
            raise LocalClosureRefusal("LOCAL_DATACLASS_ANNOTATION_SUCCESSION_REQUIRED")
        _require(field.metadata is vars(dataclasses)["_EMPTY_METADATA"],
                 "LOCAL_DATACLASS_SOURCE_EMPTY_METADATA_REQUIRED")
        if child.value is None:
            _require(field.default is dataclasses.MISSING and
                     field.default_factory is dataclasses.MISSING,
                     "LOCAL_DATACLASS_SOURCE_DEFAULT")
        elif not isinstance(child.value, ast.Call):
            _require(_generated_correspondence(field.default, actual, actual) ==
                     _generated_correspondence(ast.literal_eval(child.value), actual, actual) and
                     field.default_factory is dataclasses.MISSING,
                     "LOCAL_DATACLASS_SOURCE_DEFAULT")
        else:
            # A source-owned default factory must be a standard dataclass.field
            # declaration, never a caller object. Retain its actual reference;
            # this is not independent constructor or factory qualification.
            _require(isinstance(child.value.func, ast.Name) and
                     child.value.func.id == "field" and not child.value.args and
                     module_dict.get("field") is dataclasses.field and
                     module_dict.get("__name__") ==
                        "mas_installed_product.backend.mode_release_custody" and
                     node.name == "ValidatedModeReleaseEnvelope" and
                     child.target.id in ("_envelope_bytes", "_manifest_bytes", "_index_bytes") and
                     len(child.value.keywords) == 1 and
                     child.value.keywords[0].arg == "repr" and
                     ast.literal_eval(child.value.keywords[0].value) is False and
                     field.repr is False and field.default is dataclasses.MISSING and
                     field.default_factory is dataclasses.MISSING,
                     "LOCAL_DATACLASS_FIXED_FIELD_DECLARATION")
        field_rows.append((field.name, id(field), tuple(
            (key, _semantic_state(getattr(field, key)))
            for key in ("type", "default", "default_factory", "init", "repr",
                        "hash", "compare", "metadata", "kw_only"))))
    for name in ("init", "repr", "eq", "order", "unsafe_hash", "frozen"):
        expected = keywords.get(name, {"init": True, "repr": True, "eq": True,
            "order": False, "unsafe_hash": False, "frozen": False}[name])
        _require(type(expected) is bool and getattr(parameters, name) is expected,
                 "LOCAL_DATACLASS_SOURCE_PARAMETERS")
    generator_state = _dataclass_generated_from_source(node, actual, class_code,
        module_dict, custody, keywords, declared_fields)
    return (tuple(field_rows), generator_state, tuple((name, _descriptor_state(value))
        for name, value in sorted(namespace.items())))

def _descriptor_state(value):
    if type(value) is FunctionType:
        closure = () if value.__closure__ is None else tuple(
            (id(cell), _semantic_state(cell.cell_contents)) for cell in value.__closure__)
        return (_semantic_state(value), _semantic_state(value.__defaults__),
                _semantic_state(value.__kwdefaults__), closure)
    if type(value) is property:
        return ("property", id(value), tuple(_descriptor_state(item)
            if item is not None else None for item in (value.fget, value.fset, value.fdel)))
    if type(value) in (staticmethod, classmethod):
        return (type(value).__name__, id(value), _descriptor_state(value.__func__))
    return _semantic_state(value)

def _contextmanager_source_method(node, wrapper, expected_code, module_dict,
                                  module_name, qualname):
    """One fixed Store transaction decorator, never a caller decorator."""
    _require(module_name == "mas_installed_product.backend.application" and
             qualname == "Store._transaction" and
             module_dict.get("contextmanager") is contextlib.contextmanager and
             type(contextlib.contextmanager) is FunctionType and
             type(contextlib) is ModuleType and
             contextlib.contextmanager.__globals__ is vars(contextlib) and
             contextlib.contextmanager.__module__ == "contextlib",
             "LOCAL_FIXED_CONTEXTMANAGER_SOURCE_REQUIRED")
    helper_code = _nested_code(contextlib.contextmanager.__code__, "helper")
    _require(type(wrapper) is FunctionType and
             wrapper.__globals__ is vars(contextlib) and
             wrapper.__module__ == module_name and wrapper.__qualname__ == qualname and
             wrapper.__name__ == node.name and
             _code_state(wrapper.__code__) == _code_state(helper_code) and
             wrapper.__defaults__ is None and wrapper.__kwdefaults__ is None and
             type(wrapper.__closure__) is tuple and len(wrapper.__closure__) == 1 and
             set(vars(wrapper)) == {"__wrapped__"},
             "LOCAL_ORIGINAL_CONTEXTMANAGER_WRAPPER_REQUIRED")
    original = wrapper.__dict__["__wrapped__"]
    _function(node, original, expected_code, module_dict, module_name, qualname)
    _require(wrapper.__closure__[0].cell_contents is original and
             wrapper.__annotations__ is original.__annotations__,
             "LOCAL_ORIGINAL_CONTEXTMANAGER_WRAPPED_REFERENCE")
    return wrapper

def _class(node, actual, expected_code, module_dict, module_name, custody):
    _require(type(actual) is type and actual.__module__ == module_name and
             actual.__qualname__ == node.name,
             "LOCAL_ORIGINAL_CLASS_IDENTITY")
    namespace = vars(actual)
    expected_bases = []
    for base in node.bases:
        _require(isinstance(base, ast.Name), "LOCAL_SOURCE_BASE_DECLARATION_REQUIRED")
        expected_bases.append(module_dict.get(base.id, vars(builtins).get(base.id)))
    _require(actual.__bases__ == tuple(expected_bases or (object,)),
             "LOCAL_ORIGINAL_CLASS_BASES")
    declared = {"__module__", "__doc__"}
    # CPython-generated metadata is distinct from author-defined methods.
    for generated in ("__firstlineno__", "__static_attributes__"):
        if generated in namespace:
            _require(generated in expected_code.co_names and
                     _constant_state(namespace[generated]) in tuple(
                         _constant_state(c) for c in expected_code.co_consts),
                     "LOCAL_COMPILER_GENERATED_CLASS_METADATA")
            declared.add(generated)
    slots = None
    for child in node.body:
        if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)):
            declared.add(child.name)
        elif isinstance(child, ast.Assign):
            for target in child.targets:
                if isinstance(target, ast.Name):
                    declared.add(target.id)
                    if target.id == "__slots__":
                        slots = ast.literal_eval(child.value)
    if slots is None:
        declared.update(("__dict__", "__weakref__"))
    else:
        declared.update(slots if type(slots) in (tuple, list) else (slots,))
    # Inherited dictionary/weakref descriptors are not own descriptors.
    for generated in ("__dict__", "__weakref__"):
        if generated not in namespace:
            declared.discard(generated)
    generated_state = None
    if node.decorator_list:
        generated_state = _generated_dataclass_state(node, actual, namespace, module_dict,
                                                    expected_code, custody)
        declared.update(("__dataclass_fields__", "__dataclass_params__", "__annotations__"))
        declared.update(child.target.id for child in node.body
                        if isinstance(child, ast.AnnAssign) and
                        isinstance(child.target, ast.Name) and child.target.id in namespace)
        generated_names = {"__init__", "__repr__", "__eq__", "__hash__",
                           "__setattr__", "__delattr__", "__match_args__", "__replace__"}
        declared.update(name for name in generated_names if name in namespace)
    _require(set(namespace) == declared, "LOCAL_ORIGINAL_CLASS_DESCRIPTOR_SET")
    _literal_assignments(node.body, namespace)
    for child in node.body:
        if not isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        actual_method = namespace[child.name]
        decorators = [d.id for d in child.decorator_list if isinstance(d, ast.Name)]
        _require(len(decorators) == len(child.decorator_list) and
                 all(d in ("property", "staticmethod", "classmethod", "contextmanager")
                     for d in decorators),
                 "LOCAL_SOURCE_METHOD_DECORATOR_DECLARATION_REQUIRED")
        if decorators == ["contextmanager"]:
            _contextmanager_source_method(child, actual_method,
                _nested_code(expected_code, child.name), module_dict, module_name,
                node.name + "." + child.name)
            continue
        if decorators == ["property"]:
            _require(type(actual_method) is property and actual_method.fset is None and
                     actual_method.fdel is None, "LOCAL_ORIGINAL_PROPERTY_DESCRIPTOR")
            actual_method = actual_method.fget
        elif decorators == ["staticmethod"]:
            _require(type(actual_method) is staticmethod, "LOCAL_ORIGINAL_STATICMETHOD")
            actual_method = actual_method.__func__
        elif decorators == ["classmethod"]:
            _require(type(actual_method) is classmethod, "LOCAL_ORIGINAL_CLASSMETHOD")
            actual_method = actual_method.__func__
        else:
            _require(decorators == [], "LOCAL_SOURCE_COMBINED_DECORATORS_REFUSED")
            if child.name == "__new__":
                # CPython wraps an AST-declared undecorated __new__ in this exact
                # builtin descriptor; unwrap only after its type is authenticated.
                _require(type(actual_method) is staticmethod,
                         "LOCAL_ORIGINAL_IMPLICIT_STATICMETHOD")
                actual_method = actual_method.__func__
        _function(child, actual_method, _nested_code(expected_code, child.name),
                  module_dict, module_name, node.name + "." + child.name)
    fixed_receiver = _FIXED_RECEIVER_PRE_ANCHOR_METHODS.get(module_name)
    if fixed_receiver is not None and node.name == fixed_receiver[0]:
        method = namespace.get(fixed_receiver[1])
        _require(type(method) is FunctionType and method.__globals__ is module_dict,
                 "LOCAL_FIXED_RECEIVER_PRE_ANCHOR_SOURCE_METHOD_REQUIRED")
        code = method.__code__
        _require(code.co_argcount == 1 and code.co_kwonlyargcount == 4 and
                 code.co_varnames[1:5] == fixed_receiver[2],
                 "LOCAL_FIXED_RECEIVER_PRE_ANCHOR_ORIGINAL_ABI_REQUIRED")
    return generated_state or tuple((name, _descriptor_state(value))
                                   for name, value in sorted(namespace.items()))

def _source_member_for_module(custody, module_name):
    rows = tuple(row for row in custody.parsed.data["members"] if
        row["classification"] == "installed_source" and
        row["relative_path"] in _CATALOG and
        _CATALOG[row["relative_path"]][0] == module_name)
    _require(len(rows) == 1, "LOCAL_FIXED_MODULE_MEMBER_NOT_SELECTED")
    return rows[0]

def _component_types_literal(expression):
    # One original path_a generator shape; evaluate only Source literal strings.
    _require(isinstance(expression, ast.Call) and
             isinstance(expression.func, ast.Name) and expression.func.id == "tuple" and
             len(expression.args) == 1 and not expression.keywords and
             isinstance(expression.args[0], ast.GeneratorExp),
             "LOCAL_FIXED_COMPONENT_TYPES_EXPRESSION")
    generator = expression.args[0]
    _require(len(generator.generators) == 1, "LOCAL_FIXED_COMPONENT_TYPES_GENERATOR")
    iterator, element = generator.generators[0], generator.elt
    _require(isinstance(iterator.target, ast.Name) and iterator.target.id == "x" and
             iterator.is_async == 0 and iterator.ifs == [] and
             isinstance(element, ast.BinOp) and isinstance(element.op, ast.Add) and
             isinstance(element.left, ast.BinOp) and isinstance(element.left.op, ast.Add) and
             isinstance(element.left.left, ast.Constant) and
             element.left.left.value == "complete_" and
             isinstance(element.left.right, ast.Name) and element.left.right.id == "x" and
             isinstance(element.right, ast.Constant) and element.right.value == "_option",
             "LOCAL_FIXED_COMPONENT_TYPES_BODY")
    items = ast.literal_eval(iterator.iter)
    _require(type(items) is tuple and all(type(item) is str for item in items),
             "LOCAL_FIXED_COMPONENT_TYPES_LITERAL_ITEMS")
    return tuple("complete_" + item + "_option" for item in items)

def _source_data_exports(tree, namespace, module_name, custody):
    out = {}
    for name in _FIXED_DATA_EXPORTS.get(module_name, ()):
        if module_name == "mas_installed_product.backend.candidate_semantics":
            original_name = {"STATE": "SELECTED_CANDIDATE",
                             "EXPECTED": "EXPECTED_CANDIDATE_MEMBERS"}[name]
            declarations = [node for node in tree.body if
                isinstance(node, ast.ImportFrom) and node.level == 1 and
                node.module == "candidate_semantics_core" and
                any(alias.name == original_name and alias.asname == name
                    for alias in node.names)]
            _require(len(declarations) == 1, "LOCAL_FIXED_DATA_REEXPORT_DECLARATION")
            target_name = "mas_installed_product.backend.candidate_semantics_core"
            target = sys.modules.get(target_name)
            target_row = _source_member_for_module(custody, target_name)
            target_exports = dict(_assert_installed_source_exports(
                custody=custody, member_id=target_row["member_id"], module=target,
                verify_parent=False, verify_children=False))
            _require(original_name in target_exports and
                     namespace.get(name) is target_exports[original_name],
                     "LOCAL_FIXED_DATA_REEXPORT_ORIGINAL_REFERENCE")
        else:
            declarations = [node for node in tree.body if
                isinstance(node, ast.Assign) and len(node.targets) == 1 and
                isinstance(node.targets[0], ast.Name) and node.targets[0].id == name]
            _require(len(declarations) == 1, "LOCAL_FIXED_DATA_SOURCE_DECLARATION")
            expression = declarations[0].value
            wanted = (_component_types_literal(expression) if name == "COMPONENT_TYPES"
                      and module_name == "mas_installed_product.backend.path_a"
                      else ast.literal_eval(expression))
            _require(name in namespace and
                     _semantic_state(namespace[name]) == _semantic_state(wanted),
                     "LOCAL_FIXED_DATA_SOURCE_LITERAL_JOIN")
        out[name] = namespace[name]
    return out

def _source_function_reexports(tree, namespace, module_name, custody):
    """Three original control_state exports, not arbitrary imported callbacks."""
    fixed = _FIXED_FUNCTION_REEXPORTS.get(module_name)
    if fixed is None:
        return {}
    declarations = [node for node in tree.body if isinstance(node, ast.ImportFrom)
                    and node.level == 1 and node.module == "canonical"]
    _require(len(declarations) == 1 and
             tuple((alias.name, alias.asname) for alias in declarations[0].names) ==
             tuple((original, None) for _, original in fixed),
             "LOCAL_FIXED_FUNCTION_REEXPORT_SOURCE_DECLARATION")
    target_name = "docs.framework.control_state.canonical"
    target = sys.modules.get(target_name)
    row = _source_member_for_module(custody, target_name)
    original = dict(_assert_installed_source_exports(custody=custody,
        member_id=row["member_id"], module=target,
        verify_parent=False, verify_children=False))
    out = {}
    for name, original_name in fixed:
        _require(original_name in original and
                 type(original[original_name]) is FunctionType and
                 namespace.get(name) is original[original_name],
                 "LOCAL_FIXED_FUNCTION_REEXPORT_ORIGINAL_REFERENCE")
        out[name] = original[original_name]
    return out

def _package_source_globals(tree, module_name):
    """Original docstring packages plus this one fixed canonical reexport."""
    fixed = _FIXED_FUNCTION_REEXPORTS.get(module_name)
    if fixed is None:
        _require(len(tree.body) == 1 and isinstance(tree.body[0], ast.Expr) and
                 isinstance(tree.body[0].value, ast.Constant) and
                 type(tree.body[0].value.value) is str,
                 "LOCAL_FIXED_PACKAGE_INITIALIZER_BODY")
        return frozenset()
    _require(len(tree.body) == 3 and isinstance(tree.body[0], ast.Expr) and
             isinstance(tree.body[0].value, ast.Constant) and
             type(tree.body[0].value.value) is str and
             isinstance(tree.body[1], ast.ImportFrom) and
             tree.body[1].level == 1 and tree.body[1].module == "canonical" and
             tuple((alias.name, alias.asname) for alias in tree.body[1].names) ==
                 tuple((original, None) for _, original in fixed) and
             isinstance(tree.body[2], ast.Assign) and
             len(tree.body[2].targets) == 1 and
             isinstance(tree.body[2].targets[0], ast.Name) and
             tree.body[2].targets[0].id == "__all__" and
             ast.literal_eval(tree.body[2].value) == [name for name, _ in fixed],
             "LOCAL_FIXED_CANONICAL_PACKAGE_INITIALIZER_BODY")
    return frozenset(name for name, _ in fixed)

def _fixed_namespace_parent(custody, module_name):
    """Only SourceC's two actual standard namespaces, never fake Source rows."""
    _require(module_name in _FIXED_NAMESPACE_PACKAGES,
             "LOCAL_FIXED_NAMESPACE_PARENT_NOT_SELECTED")
    anchor_name, ascents = _FIXED_NAMESPACE_PACKAGES[module_name]
    anchor = _source_member_for_module(custody, anchor_name)
    path = custody.member_selection(anchor["member_id"])["physical_pin"]["path"]
    for _ in range(ascents):
        path = ntpath.dirname(path)
    module = sys.modules.get(module_name)
    _require(type(module) is ModuleType, "LOCAL_FIXED_NAMESPACE_MODULE_REQUIRED")
    namespace = vars(module)
    spec, loader = namespace.get("__spec__"), namespace.get("__loader__")
    _require(type(spec) is importlib.machinery.ModuleSpec and
             type(loader) is importlib.machinery.NamespaceLoader and
             spec.loader is loader and type(spec.name) is str and
             type(namespace.get("__name__")) is str and
             type(namespace.get("__package__")) is str and
             spec.name == namespace["__name__"] == namespace["__package__"] == module_name and
             spec.origin is None and spec.has_location is False and
             namespace.get("__file__") is None and
             type(spec.submodule_search_locations) is _NamespacePath and
             namespace.get("__path__") is spec.submodule_search_locations,
             "LOCAL_GENUINE_FIXED_NAMESPACE_SPEC_REQUIRED")
    locations = tuple(spec.submodule_search_locations)
    _require(len(locations) == 1 and type(locations[0]) is str and
             ntpath.normcase(ntpath.normpath(locations[0])) ==
             ntpath.normcase(ntpath.normpath(path)),
             "LOCAL_FIXED_NAMESPACE_ORIGINAL_DIRECTORY_REQUIRED")
    parent_name, _, leaf = module_name.rpartition(".")
    if parent_name:
        parent = _fixed_namespace_parent(custody, parent_name)
        _require(vars(parent).get(leaf) is module,
                 "LOCAL_FIXED_NAMESPACE_CANONICAL_PARENT_REFERENCE")
    allowed = {name.rpartition(".")[2] for name, _ in _CATALOG.values()
               if name.rpartition(".")[0] == module_name}
    allowed.update(name.rpartition(".")[2] for name in _FIXED_NAMESPACE_PACKAGES
                   if name.rpartition(".")[0] == module_name)
    _require(all(type(name) is str for name in namespace),
             "LOCAL_FIXED_NAMESPACE_PRIMITIVE_KEYS_REQUIRED")
    names = tuple(name for name in namespace if not name.startswith("__"))
    _require(all(type(name) is str and name in allowed for name in names),
             "LOCAL_FIXED_NAMESPACE_UNDECLARED_CHILD")
    children = []
    for name in names:
        child_name = module_name + "." + name
        child = namespace[name]
        _require(type(child) is ModuleType and sys.modules.get(child_name) is child,
                 "LOCAL_FIXED_NAMESPACE_ORIGINAL_CHILD")
        children.append((name, child))
    key = (id(custody), ("fixed_namespace", module_name))
    current = (module, spec, loader, namespace["__path__"], locations)
    previous = _BINDINGS.get(key)
    if previous is not None:
        _require(previous[0] is custody and
                 all(left is right for left, right in zip(previous[1][:4], current[:4])) and
                 previous[1][4] == current[4] and
                 all(any(name == current_name and child is current_child
                         for current_name, current_child in children)
                     for name, child in previous[2]),
                 "LOCAL_RETAINED_FIXED_NAMESPACE_DRIFT")
    _BINDINGS[key] = (custody, current, tuple(children))
    custody.replay()
    return module

def _package_child_sources(custody, module_name, namespace, tree):
    # No foreign package global is accepted merely by its object type.
    source_globals = _package_source_globals(tree, module_name)
    children = {}
    for child_name, _ in _CATALOG.values():
        parent, _, leaf = child_name.rpartition(".")
        if parent != module_name or leaf not in namespace:
            continue
        child = namespace[leaf]
        _require(type(child) is ModuleType and sys.modules.get(child_name) is child,
                 "LOCAL_FIXED_PACKAGE_CHILD_REFERENCE")
        row = _source_member_for_module(custody, child_name)
        # Check the child held Source, physical Origin, original code/globals.
        # No recursive parent/child walk and no expected Source execution.
        _assert_installed_source_exports(custody=custody,
            member_id=row["member_id"], module=child,
            verify_parent=False, verify_children=False)
        children[leaf] = child
    _require({name for name in namespace if not name.startswith("__")} ==
             set(children) | source_globals,
             "LOCAL_PACKAGE_UNDECLARED_CHILD_OR_GLOBAL")
    return tuple(sorted(children.items()))

def assert_installed_source_exports(*, custody, member_id, module):
    """Public fixed held-Source guard; no actor, runtime or scientific grant."""
    return _assert_installed_source_exports(custody=custody,
        member_id=member_id, module=module, verify_parent=True, verify_children=True)

def _assert_installed_source_exports(*, custody, member_id, module,
                                    verify_parent, verify_children):
    """Fixed installed Source Origin/code replay only, not actor authentication.

    The independently authenticated installed bootstrap supplies the actual
    fixed module. There is no caller callback or metadata-only qualified flag.
    Unsupported Source exports need an explicit MAS-owned Source successor.
    """
    _require(type(custody) is LocalClosureCustody and type(module) is ModuleType,
             "LOCAL_ORIGINAL_CUSTODY_MODULE_REQUIRED")
    custody.replay()
    selected = custody.parsed.member(member_id)
    _require(selected["classification"] == "installed_source" and
             selected["relative_path"] in _CATALOG,
             "LOCAL_FIXED_SOURCE_EXPORT_NOT_DELIVERED")
    module_name, export_names = _CATALOG[selected["relative_path"]]
    is_package = selected["relative_path"] in _PACKAGE_CATALOG
    physical = custody.member_selection(member_id)["physical_pin"]
    raw = custody.member_raw(member_id)
    namespace = vars(module)
    spec, loader = namespace.get("__spec__"), namespace.get("__loader__")
    _require(type(spec) is importlib.machinery.ModuleSpec and
             type(loader) is importlib.machinery.SourceFileLoader and spec.loader is loader and
             spec.name == module_name and namespace.get("__name__") == module_name and
             sys.modules.get(module_name) is module and
             namespace.get("__package__") == (module_name if is_package else
                                                   module_name.rpartition(".")[0]) and
             type(namespace.get("__file__")) is str and spec.origin == namespace["__file__"] and
             spec.has_location is True and
             (type(spec.submodule_search_locations) is list if is_package else
                  spec.submodule_search_locations is None),
             "LOCAL_INSTALLED_GENUINE_MODULE_SPEC_REQUIRED")
    filename = namespace["__file__"]
    _require(ntpath.normcase(ntpath.normpath(filename)) ==
             ntpath.normcase(ntpath.normpath(physical["path"])) and
             vars(loader).get("name") == module_name and
             vars(loader).get("path") == filename,
             "LOCAL_INSTALLED_SOURCE_PHYSICAL_ORIGIN_JOIN")
    if is_package:
        expected_directory = ntpath.dirname(filename)
        locations = spec.submodule_search_locations
        _require(len(locations) == 1 and type(locations[0]) is str and
                 ntpath.normcase(ntpath.normpath(locations[0])) ==
                 ntpath.normcase(ntpath.normpath(expected_directory)) and
                 namespace.get("__path__") is locations,
                 "LOCAL_INSTALLED_PACKAGE_ORIGINAL_DIRECTORY_REQUIRED")
    parent = module_name.rpartition(".")[0]
    if parent and verify_parent:
        if parent in _FIXED_NAMESPACE_PACKAGES:
            parent_module = _fixed_namespace_parent(custody, parent)
        else:
            parent_row = _source_member_for_module(custody, parent)
            _require(parent_row["relative_path"] in _PACKAGE_CATALOG,
                     "LOCAL_FIXED_PARENT_PACKAGE_NOT_DELIVERED")
            parent_module = sys.modules.get(parent)
            _require(type(parent_module) is ModuleType,
                     "LOCAL_PARENT_PACKAGE_MEMBER_MODULE_REQUIRED")
            _assert_installed_source_exports(custody=custody,
                member_id=parent_row["member_id"], module=parent_module,
                verify_parent=True, verify_children=False)
        _require(vars(parent_module).get(module_name.rpartition(".")[2]) is module,
                 "LOCAL_ORIGINAL_CANONICAL_PARENT_CHILD_REQUIRED")
    actual_builtins = namespace.get("__builtins__")
    _require(actual_builtins is builtins or actual_builtins is vars(builtins),
             "LOCAL_ORIGINAL_BUILTINS_REQUIRED")
    # No expected module executes. Compile-held-raw gives exact original code
    # structure, including filename/flags/line/exception tables and constants.
    expected = compile(raw, filename, "exec", dont_inherit=True)
    tree = ast.parse(raw, filename=filename)
    mutable_nodes = [node for node in tree.body if isinstance(node, ast.Assign) and
                     len(node.targets) == 1 and isinstance(node.targets[0], ast.Name) and
                     node.targets[0].id == "LOCAL_MUTABLE_STATE_NAMES"]
    _require(len(mutable_nodes) <= 1, "LOCAL_MUTABLE_STATE_DECLARATION_DUPLICATE")
    mutable_names = _FIXED_MUTABLE_STATE_NAMES[module_name]
    if mutable_nodes:
        _require(ast.literal_eval(mutable_nodes[0].value) == mutable_names,
                 "LOCAL_MUTABLE_STATE_FIXED_DECLARATION_JOIN")
    _require(type(mutable_names) is tuple and
             all(type(name) is str and name.startswith("_") and name.isidentifier()
                 for name in mutable_names) and len(set(mutable_names)) == len(mutable_names),
             "LOCAL_MUTABLE_STATE_DECLARATION_REQUIRED")
    _literal_assignments(tree.body, namespace, mutable_names)
    if module_name == "mas_source_c_static_consumer.source_c_static_material_source_profile_selection":
        _require(all(type(namespace.get(name)) is dict for name in mutable_names),
                 "LOCAL_FIXED_SOURCE_C_MUTABLE_DICTIONARIES_REQUIRED")
    declared, class_states = {}, {}
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            declared[node.name] = _function(
                node, namespace.get(node.name), _nested_code(expected, node.name),
                namespace, module_name, node.name)
        elif isinstance(node, ast.ClassDef):
            actual = namespace.get(node.name)
            class_states[node.name] = _class(
                node, actual, _nested_code(expected, node.name), namespace, module_name,
                custody)
            declared[node.name] = actual
    declared.update(_source_data_exports(tree, namespace, module_name, custody))
    declared.update(_source_function_reexports(tree, namespace, module_name, custody))
    _require(tuple(selected["source_export_ids"]) == export_names and
             all(name in declared for name in export_names),
             "LOCAL_FIXED_SOURCE_EXPORT_EXACT_DECLARATION")
    imports = {}
    for node in tree.body:
        if isinstance(node, ast.Import):
            for alias in node.names:
                imports[alias.asname or alias.name.split(".")[0]] = namespace.get(
                    alias.asname or alias.name.split(".")[0])
        elif isinstance(node, ast.ImportFrom) and node.module != "__future__":
            for alias in node.names:
                _require(alias.name != "*", "LOCAL_SOURCE_STAR_IMPORT_REFUSED")
                imports[alias.asname or alias.name] = namespace.get(alias.asname or alias.name)
    _require(all(value is not None for value in imports.values()),
             "LOCAL_DECLARED_IMPORT_REFERENCE_MISSING")
    # First baseline is not independent runtime qualification. It is established
    # only after physical raw/Source correspondence and retained thereafter.
    # Validate finite child references separately from the immutable package
    # globals. A real import may add one declared child after a prior guard;
    # it may not remove or replace an already retained child.
    child_rows = (_package_child_sources(custody, module_name, namespace, tree)
                  if is_package and verify_children else ())
    if is_package and not verify_children:
        # Even this acyclic path admits only exact catalog child names.
        allowed = {name.rpartition(".")[2] for name, _ in _CATALOG.values()
                   if name.rpartition(".")[0] == module_name}
        source_globals = _package_source_globals(tree, module_name)
        _require(all(name in allowed or name in source_globals
                     for name in namespace if not name.startswith("__")),
                 "LOCAL_PACKAGE_UNDECLARED_CHILD_OR_GLOBAL")
        child_rows = tuple(sorted((name, namespace[name]) for name in namespace
                                  if not name.startswith("__") and name not in source_globals))
        for leaf, child in child_rows:
            child_name = module_name + "." + leaf
            row = _source_member_for_module(custody, child_name)
            child_dict = vars(child) if type(child) is ModuleType else {}
            child_spec = child_dict.get("__spec__")
            child_loader = child_dict.get("__loader__")
            origin = custody.member_selection(row["member_id"])["physical_pin"]["path"]
            _require(type(child) is ModuleType and sys.modules.get(child_name) is child and
                 type(child_spec) is importlib.machinery.ModuleSpec and
                 type(child_loader) is importlib.machinery.SourceFileLoader and
                 child_spec.loader is child_loader and child_spec.name == child_name and
                 child_dict.get("__name__") == child_name and
                 child_spec.origin == child_dict.get("__file__") and
                 type(child_dict.get("__file__")) is str and
                 ntpath.normcase(ntpath.normpath(child_dict["__file__"])) ==
                    ntpath.normcase(ntpath.normpath(origin)) and
                 vars(child_loader).get("name") == child_name and
                 vars(child_loader).get("path") == child_dict["__file__"],
                 "LOCAL_FIXED_PACKAGE_CHILD_PHYSICAL_ORIGIN")
    child_names = {name for name, _ in child_rows}
    key = (id(custody), member_id)
    current = (module, tuple((name, declared[name]) for name in sorted(declared)),
               tuple(sorted(class_states.items())),
               tuple((name, _semantic_state(value)) for name, value in sorted(imports.items())),
               tuple((name, ("declared_state_object", type(value), id(value))
                             if name in mutable_names else _semantic_state(value))
                     for name, value in namespace.items()
                     if not name.startswith("__") and name not in declared
                     and name not in child_names))
    previous = _BINDINGS.get(key)
    if previous is None:
        _BINDINGS[key] = (custody, current, child_rows)
    else:
        _require(previous[0] is custody and previous[1] == current,
                 "LOCAL_RETAINED_INSTALLED_SOURCE_OR_GLOBAL_DRIFT")
        current_children = dict(child_rows)
        _require(all(name in current_children and current_children[name] is child
                     for name, child in previous[2]),
                 "LOCAL_RETAINED_PACKAGE_CHILD_REMOVED_OR_REBOUND")
        _BINDINGS[key] = (custody, previous[1], child_rows)
    custody.replay()
    return tuple((name, declared[name]) for name in export_names)
