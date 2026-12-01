"""Concrete read-profile ports over the original governed grain reader.

No Owner, Store, broker or authority is constructed here. Technical Source
mapping and reviewed ENV domain use have independent exact Root selections.
"""
from __future__ import annotations
from contextlib import contextmanager
from dataclasses import asdict
from copy import deepcopy

from material_pipeline_r1.contracts import FileRef, digest, document
from material_pipeline_r1.contracts_v3 import (CompactIndex, IndexEntry, ReviewCoverage, DomainView,
    ValueOrigin, ProvenancePin, PROFILE, SCOPE)
from material_numeric_mapper_r1.mapper import (NumericMapperCandidate, ROLES,
    validate_technical_domain_use)

_KEY = object()


class ReadPortRefusal(ValueError):
    def __init__(self, code):
        self.code = code
        super().__init__(code)


def need(value, code):
    if not value:
        raise ReadPortRefusal(code)


def require_read_profile(selection):
    from material_pipeline_r1.reader_v3 import AcceptedGrainSelection
    from material_pipeline_r1.contracts_v3 import PROFILE, SCOPE
    need(type(selection) is AcceptedGrainSelection and selection.profile == PROFILE
         and selection.scope_id == SCOPE, "READ_PROFILE_SELECTION_REQUIRED")
    return selection


class RootGrainReadAuthority:
    """Implements the existing reader protocol, never the transaction profile."""
    interface_version = PROFILE

    def __init__(self, context, *, _key=None):
        need(_key is _KEY, "GENUINE_READ_PORT_FACTORY_REQUIRED")
        self._context = context
        self.fixture_only = context.fixture_only

    def assert_current(self, selection):
        s = require_read_profile(selection)
        need(s is self._context.selection and s.fingerprint() == self._context.selection_fingerprint,
             "EXACT_READ_PROFILE_SELECTION_CHANGED")
        self._context.guard()

    def verify_adopted_index(self, selection, index):
        self.assert_current(selection)
        need("read_view" in self._context.allowed_actions, "SCIENTIFIC_DOMAIN_READ_NOT_GRANTED")
        need(type(index) is CompactIndex, "STANDARD_V3_COMPACT_INDEX_REQUIRED")
        expected = CompactIndex.from_bytes(self._context.read("metadata", selection.index_ref))
        need(index == expected and index.mode_id == "material_mode" and index.source_adoption_state == "adopted"
             and index.adopted_selection_ref == selection.adopted_selection_ref,
             "EXACT_ISSUED_INDEX_AND_ADOPTION_REQUIRED")
        need(index.data_origin == ("synthetic_fixture" if self.fixture_only else "real_issued_source"),
             "TECHNICAL_OR_UNSIGNED_SOURCE_IS_NOT_AN_ADOPTED_INDEX")
        adopted = self._context.metadata(selection.adopted_selection_ref)
        need(adopted == {"schema_version": "mas-original-grain-reader-adoption/3.0", "profile": PROFILE,
            "scope_id": SCOPE, "source_batch_ref": asdict(index.source_batch_ref),
            "source_request_ref": asdict(index.source_request_ref), "source_interface_id": index.source_interface_id,
            "source_interface_version": index.source_interface_version,
            "permitted_entry_ids": list(selection.permitted_entry_ids),
            "current_binding": self._context.current_binding, "fixture_only": self.fixture_only,
            "scientific_ready": False}, "EXACT_INDEPENDENT_READ_ADOPTION_REQUIRED")
        need(set(selection.permitted_entry_ids).issubset({e.entry_id for e in index.entries}),
             "READ_ENTRY_OUTSIDE_ADOPTED_INDEX")
        self._context.verified_index = index

    def verify_value_origin(self, selection, origin):
        self.assert_current(selection)
        need(type(origin) is ValueOrigin and origin in selection.allowed_value_origins,
             "EXACT_STANDARD_VALUE_ORIGIN_GRANT_REQUIRED")
        # Origin includes namespace, file, RFC6901 pointer and the independent
        # original binding ref. A matching hash/path alone is never a grant.
        self._context.verify_origin(origin)

    def map_source_fields(self):
        """Current explicitly authorized source reads, no scientific read_view."""
        self.assert_current(self._context.selection)
        need("technical_source_map" in self._context.allowed_actions, "TECHNICAL_SOURCE_READ_NOT_GRANTED")
        with self._context.borrow_inputs() as (manifest_raw, manifest_ref, artifacts, c_original):
            mapper = NumericMapperCandidate.from_preparation_manifest(manifest_raw,
                expected_manifest=manifest_ref, fixture_contract=self.fixture_only)
            mapped = mapper.map_source(artifacts)
        self.assert_current(self._context.selection)
        return {"schema_version": "mas-original-owner-technical-source-read/1.0", "mapped": mapped,
            "C_source_contribution_ref": deepcopy(c_original), "mapper_input_role_count": len(ROLES),
            "original_C_contribution_is_a_separate_role": True, "origin_permission_verified": False,
            "scientific_ready": False, "runtime_admission_created": False, "new_signature_created": False,
            "project_quantity": None, "project_ENV": None, "project_C0": None, "schedule": None,
            "fixture_only": self.fixture_only}


class OriginalENVDomainUsePort:
    """ENV scope validation on standard reader types and borrowed original Entry.

The current independently selected ENV acceptance is mandatory. It is neither
the technical mapper's result nor a boolean callback. Original read_view still
replays both contribution steps, final decision, signature and permitted use.
No legacy G28 request validator is relabelled a generic read permission.
"""
    def __init__(self, context, authority, *, _key=None):
        need(_key is _KEY, "GENUINE_ENV_READ_PORT_FACTORY_REQUIRED")
        self._context, self.authority = context, authority
        self.interface_ref = context.selection.validator_ref
        self.fixture_only = context.fixture_only

    def verify_domain_use(self, selection, entry, coverage, view, original_value):
        self.authority.assert_current(selection)
        need("read_view" in self._context.allowed_actions, "SCIENTIFIC_DOMAIN_READ_NOT_GRANTED")
        need(type(entry) is IndexEntry and type(coverage) is ReviewCoverage and type(view) is DomainView,
             "STANDARD_V3_DOMAIN_TYPES_REQUIRED")
        index = self._context.verified_index
        need(index is not None and entry in index.entries and entry.entry_id in selection.permitted_entry_ids
             and coverage == entry.coverage("ENV", "source_evidence.environment") and view in entry.domain_views
             and (view.domain, view.field_id, view.review_scope_id) == (coverage.domain, coverage.field_id, coverage.scope_id),
             "EXACT_ADOPTED_ENV_ENTRY_SCOPE_AND_VIEW_REQUIRED")
        need(coverage.outcome in ("accepted", "conditional") and coverage.original_scope_status in ("accepted", "conditional")
             and entry.use_origin in view.permitted_use_origins, "ORIGINAL_ENV_REVIEW_AND_USE_REQUIRED")
        acceptance_ref, accepted = self._context.env_acceptance()
        need(type(accepted) is dict, "GENUINE_ENV_DOMAIN_ACCEPTANCE_PENDING")
        self.authority.verify_value_origin(selection, view.value_origin)
        self.authority.verify_value_origin(selection, entry.use_origin)
        # The original use-selector string is read from its exact source origin;
        # it is never replaced by entry_id, slot, path, basename or hash order.
        use = self._context.value(entry.use_origin)
        need(type(use) is dict and type(use.get("use_selector")) is str, "EXACT_ORIGINAL_USE_LITERAL_REQUIRED")
        expected_identity = dict(zip(("authority_namespace_id", "permanent_object_id", "option_version"), entry.identity))
        with self._context.borrow_inputs() as (manifest_raw, manifest_ref, artifacts, c_original):
            mapper = NumericMapperCandidate.from_preparation_manifest(manifest_raw,
                expected_manifest=manifest_ref, fixture_contract=self.fixture_only)
            result = validate_technical_domain_use(mapper, artifacts, origin=view.value_origin.as_source(),
                domain=view.domain, field_id=view.field_id, mode_id=index.mode_id, identity=expected_identity,
                profile_id=entry.profile_id, use_selector=use["use_selector"], value=original_value)
            mapped = result["mapped"]
            expected = {"schema_version": "mas-env-original-grain-domain-acceptance/1.0",
                "domain": "ENV", "field_id": "source_evidence.environment",
                "owner_scope": self._context.owner_scope, "component_instance_id": self._context.component_instance_id,
                "current_binding": self._context.current_binding, "original_ENV_owner": self._context.env_owner_identity,
                "field_contract_ref": self._context.field_contract_ref, "entry_id": entry.entry_id,
                "identity": expected_identity, "database_version": entry.database_version, "profile_id": entry.profile_id,
                "use_origin": entry.use_origin.as_source(), "value_origin": view.value_origin.as_source(),
                "review_coverage_sha256": digest(asdict(coverage)), "limits": list(coverage.limits),
                "C_source_contribution_ref": c_original, "dataset_binding": mapper.manifest["actual_Source4_shape"]["exact_dataset_tuple"],
                "declared_reference_flow": mapped["declared_reference_flow"], "LCIA_method": mapped["LCIA_method"],
                "output_unit": mapped["output_unit"], "view_native_unit": view.native_unit,
                "typed_gaps": [asdict(g) for g in (*entry.gaps, *view.gaps)],
                "scientific_execution": False, "fixture_only": self.fixture_only}
            need(accepted == expected, "GENUINE_ENV_SCOPE_METHOD_UNIT_REVIEW_OR_C_BINDING_CHANGED")
        self.authority.assert_current(selection)
        return {**result, "ENV_acceptance_ref": deepcopy(acceptance_ref),
            "C_source_contribution_ref": deepcopy(c_original), "project_quantity": None,
            "project_ENV": None, "project_C0": None, "schedule": None, "fixture_only": self.fixture_only}


class ReadPorts:
    def __init__(self, context, *, _key=None):
        need(_key is _KEY, "GENUINE_READ_PORT_FACTORY_REQUIRED")
        self.selection = require_read_profile(context.selection)
        self.authority = RootGrainReadAuthority(context, _key=_KEY)
        self.validator = OriginalENVDomainUsePort(context, self.authority, _key=_KEY)
        self.broker = context.broker
        self._context = context

    def create_reader(self):
        """Explicit invocation only, never startup/constructor side effect."""
        self.authority.assert_current(self.selection)
        need(not self._context.fixture_only, "FIXTURE_PORTS_CANNOT_CREATE_PRODUCTION_OWNER")
        need("read_view" in self._context.allowed_actions, "SCIENTIFIC_DOMAIN_READ_NOT_GRANTED")
        from material_pipeline_r1.reader_v3 import create_material_grain_owner
        return create_material_grain_owner(self.selection.canonical_repository_root, selection=self.selection,
            broker=self.broker, authority_port=self.authority, validator_port=self.validator)

    def close(self):
        # Borrowed original broker/Entry/authority remain owned by the service.
        self._context.close()


def fixture_read_ports(context):
    """Isolated protocol fixture only, never a production selection fallback."""
    need(getattr(context, "fixture_only", None) is True and context.selection.fixture_only is True,
         "EXPLICIT_READ_PORT_FIXTURE_REQUIRED")
    return ReadPorts(context, _key=_KEY)


def bind_current_numeric_read_ports(*, pipeline_service, existing_original_entry, original_normal_loader, selection_id):
    from .binding import OriginalReadContext
    context = OriginalReadContext(pipeline_service=pipeline_service, entry=existing_original_entry,
        normal_loader=original_normal_loader, selection_id=selection_id)
    return ReadPorts(context, _key=_KEY)
