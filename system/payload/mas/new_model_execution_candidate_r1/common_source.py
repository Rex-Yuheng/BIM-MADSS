"""Thin fixed common-base reader adapter for the unchanged native ENV method.

All assessment-source bytes come from the one bound common namespace. Historical
MAS records supply only MAS context/event templates and a comparison boundary;
their old release reader is never called here or used as a fallback.
"""
from __future__ import annotations

from contextlib import ExitStack
import copy
import json

from .inputs import (LOCATOR, OLD_FREEZE, SOURCE_PROOF, ROLES, _pointer, _read, document,
                     current_project_context, need, pin, _fixture_markers)

MEMBERS = ("M-EW-CORE-001", "M-EW-CORE-002", "M-EW-EXTF-001", "M-EW-INSL-001",
           "M-EW-INSL-002", "M-EW-INSL-003", "M-EW-INSL-004", "M-EW-INTF-001")
REQUESTED_FIELDS = ("identity", "physical", "environment", "service_life")


class _Catalog(dict):
    def __init__(self, values, stack, gate):
        super().__init__(values)
        self._stack = stack
        self._gate, self._closed = gate, False

    def replay(self):
        need(not self._closed, "CURRENT_DESIGN_CATALOG_ALREADY_CLOSED")
        self._gate.replay()

    def __enter__(self):
        return self

    def __exit__(self, kind, error, tb):
        try:
            self.close()
        except BaseException as cleanup:
            if error is not None:
                raise error from cleanup
            raise

    def close(self):
        try:
            self._stack.close()
        finally:
            self._closed = True


def _same_original(actual, expected, reason):
    need({key: actual[key] for key in ("bytes", "sha256")} ==
         {key: expected[key] for key in ("bytes", "sha256")}, reason)


def _scientific_use_refs(*, admission, current_refs, read, member_id, consumer_use):
    """Retain original scientific provenance only when current Root says so.

    The normal caller is the already verified, held common-reader gate. Its
    current admission/runtime checks still run; these refs are the historical
    operands embedded in the original scientific context, not current grants.
    Absence of the explicit Root clause preserves prior behavior. No history
    is selected by filename, chronology, a caller flag or a matching number.
    """
    carry = admission.get("scientific_input_provenance_carry_forward")
    if carry is None:
        return copy.deepcopy(current_refs)
    need(type(carry) is dict and set(carry) == {"schema_version", "decision",
        "prior_exact_admission_ref", "allowed_consumer_uses", "preserved_member_record_ids",
        "current_qualification_required", "scientific_requalification_or_new_grants"}
        and carry["schema_version"] == "structure-mas-scientific-input-provenance-carry-forward/1.0"
        and carry["decision"] == "preserve_original_scientific_input_refs"
        and carry["current_qualification_required"] is True
        and carry["scientific_requalification_or_new_grants"] is False,
        "COMMON_BASE_SCIENTIFIC_PROVENANCE_ROOT_CLAUSE_REQUIRED")
    uses = carry["allowed_consumer_uses"]
    need(type(uses) is list and len(uses) == 2 and all(type(use) is dict
        and use.get("workflow_path") in ("Path_A", "Path_B") for use in uses)
        and {use.get("workflow_path") for use in uses} == {"Path_A", "Path_B"}
        and all(set(use) == {"workflow_path", "task_id", "scenario_id", "use_scope_id"}
            and use.get("task_id") == "ENV"
            and use.get("use_scope_id") == "new_model_current_design_native_volume_50y"
            and type(use.get("scenario_id")) is str and bool(use["scenario_id"])
            and use["scenario_id"] == consumer_use.get("scenario_id") for use in uses)
        and consumer_use in uses
        and consumer_use.get("workflow_path") in {"Path_A", "Path_B"} and consumer_use.get("task_id") == "ENV"
        and consumer_use.get("use_scope_id") == "new_model_current_design_native_volume_50y"
        and set(consumer_use) == {"workflow_path", "task_id", "scenario_id", "use_scope_id"}
        and type(consumer_use.get("scenario_id")) is str and bool(consumer_use["scenario_id"])
        and carry["preserved_member_record_ids"] == list(MEMBERS) and member_id in MEMBERS,
        "COMMON_BASE_SCIENTIFIC_PROVENANCE_EXACT_ENV_USE_REQUIRED")
    from .admission import _ref, CURRENT_RUNTIME_BINDING, G28
    need(type(current_refs) is dict and set(current_refs) == {"root_read_admission_ref", "runtime_vector_ref"}
        and current_refs["runtime_vector_ref"] == admission["runtime_vector_ref"],
        "COMMON_BASE_SCIENTIFIC_PROVENANCE_CURRENT_GATE_REQUIRED")
    previous_ref = _ref(carry["prior_exact_admission_ref"])
    need(previous_ref == admission.get("prior_exact_admission_ref")
        and previous_ref != current_refs["root_read_admission_ref"],
        "COMMON_BASE_SCIENTIFIC_PROVENANCE_EXACT_PRIOR_REQUIRED")
    previous_raw = read(previous_ref)
    _same_original(pin(previous_raw), previous_ref, "COMMON_BASE_SCIENTIFIC_PROVENANCE_PRIOR_BYTES_CHANGED")
    previous = document(previous_raw)
    _fixture_markers(previous)
    need(admission.get("fixture_only") is False and previous.get("fixture_only") is False
        and previous.get("schema_version") == admission.get("schema_version")
        == "structure-mas-common-base-scoped-read-admission/1.0"
        and previous.get("issuer") == admission.get("issuer")
        and previous.get("decision") == admission.get("decision") == "accepted_scoped_read_only",
        "COMMON_BASE_SCIENTIFIC_PROVENANCE_PRIOR_ROOT_SCOPE_CHANGED")
    # The held gate must use the exact current control identity. The selected
    # prior admission retains its original scientific evidence identity; it is
    # never a historical runtime grant or an arbitrary epoch transition.
    need(admission.get("current_binding") == CURRENT_RUNTIME_BINDING
        and previous.get("current_binding") == G28,
        "COMMON_BASE_SCIENTIFIC_PROVENANCE_EXACT_CONTROL_BINDINGS_REQUIRED")
    # These are the exact scientific/read boundaries. Software vector, receipt
    # identity/time and additive diagnostic uses may change; none is a new ENV
    # source, quantity, method, applicability or execution authorization.
    for key in ("base_binding", "source_refs", "qualified_producer_ref",
                "source_owner_acceptance", "engineering_reference_use", "scientific_boundary", "no_grants"):
        need(key in admission and previous.get(key) == admission[key],
            "COMMON_BASE_SCIENTIFIC_PROVENANCE_BOUNDARY_CHANGED:" + key)
    need(previous.get("allowed_member_record_ids") == admission.get("allowed_member_record_ids") == list(MEMBERS)
        and type(previous.get("allowed_consumer_uses")) is list
        and type(admission.get("allowed_consumer_uses")) is list
        and consumer_use in previous["allowed_consumer_uses"] and consumer_use in admission["allowed_consumer_uses"]
        and all(use in previous["allowed_consumer_uses"] and use in admission["allowed_consumer_uses"] for use in uses)
        and all(use in admission["allowed_consumer_uses"] for use in previous["allowed_consumer_uses"]),
        "COMMON_BASE_SCIENTIFIC_PROVENANCE_PRIOR_USES_REVOKED_OR_CHANGED")
    vector_ref = _ref(previous["runtime_vector_ref"])
    vector_raw = read(vector_ref)
    _same_original(pin(vector_raw), vector_ref, "COMMON_BASE_SCIENTIFIC_PROVENANCE_PRIOR_VECTOR_BYTES_CHANGED")
    vector = document(vector_raw)
    _fixture_markers(vector)
    need(vector.get("fixture_only") is False and type(vector.get("files")) is list and bool(vector["files"]),
        "COMMON_BASE_SCIENTIFIC_PROVENANCE_PRIOR_VECTOR_REQUIRED")
    # Old software bytes are provenance, never the running runtime requirement.
    # The caller already validated and still replays the current retained gate.
    return {"root_read_admission_ref": copy.deepcopy(previous_ref), "runtime_vector_ref": copy.deepcopy(vector_ref)}


def fixed_source_catalog():
    """Only the bound common reader; absent/new unbound base fails locally."""
    try:
        from common_base_read_r2.adapter import RetainedMember
        from .admission import load_common_base_read_binding
    except ImportError as error:
        raise ValueError("CURRENT_DESIGN_COMMON_BASE_READER_NOT_INSTALLED") from error
    stack = ExitStack()
    from normal_entry_pool_bridge_r1 import protected_admission_replay
    from material_pipeline_integration_r1.registered_source_aliases_r1 import registered_source_read_scope
    try:
        with protected_admission_replay(), registered_source_read_scope():
            # One catalog owns one genuine fixed gate. All eight member reads retain
            # their exact source descriptors until this whole catalog closes; do not
            # reopen the complete Root/runtime vector once for every member.
            gate = load_common_base_read_binding()
            stack.callback(gate.close)
            project_context = current_project_context()
            _, context_pin, _ = project_context
            consumer_use = {"workflow_path": "Path_A", "task_id": "ENV", "scenario_id": context_pin["record_id"],
                            "use_scope_id": "new_model_current_design_native_volume_50y"}
            old = document(_read(OLD_FREEZE))["actual_inputs"]
            proof = document(_read(SOURCE_PROOF))
            vectors = {row["member_record_id"]: row for row in proof["members"]}
            slots = {row["role"]: row for row in old["slots"]}
            rows, blobs, base, use_refs, qualification_refs, common_pins = [], {}, None, [], [], []
            for member_id in MEMBERS:
                held = RetainedMember(gate, member_id, REQUESTED_FIELDS, consumer_use).load()
                # These private member views borrow the catalog's gate. Closing the
                # catalog invalidates every view before releasing its one gate.
                stack.callback(setattr, held, "closed", True)
                stack.callback(held.replay)
                held.replay()
                record, raw, pins = held.record, held.raws, held.pins
                _fixture_markers(record)
                need(type(held.base_binding) is dict and held.base_binding.get("mode_id") == "material_mode",
                     "EXACT_MATERIAL_COMMON_BASE_REQUIRED")
                if base is None:
                    base = copy.deepcopy(held.base_binding)
                need(base == held.base_binding, "MIXED_BASES_CANNOT_PREPARE_ONE_DESIGN")
                for name, value in raw.items():
                    need(type(value) is bytes and name in pins, "COMMON_BASE_RETAINED_RAW_AND_PIN_REQUIRED")
                    _same_original(pin(value), pins[name], "COMMON_BASE_RETAINED_BYTES_DRIFT:" + name)
                    blobs[pin(value)["sha256"]] = value
                need(type(held.use_refs) is dict and set(held.use_refs) == {"root_read_admission_ref", "runtime_vector_ref"},
                     "COMMON_BASE_EXACT_OWNER_USE_REFS_REQUIRED")
                for ref in held.use_refs.values():
                    if ref not in qualification_refs:
                        qualification_refs.append(copy.deepcopy(ref))
                scientific_refs = _scientific_use_refs(admission=held.gate.admission,
                    current_refs=held.use_refs, read=held.gate.read, member_id=member_id, consumer_use=consumer_use)
                for ref in scientific_refs.values():
                    if ref not in use_refs:
                        use_refs.append(copy.deepcopy(ref))
                for key in ("manifest", "index", "member"):
                    if pins[key] not in common_pins:
                        common_pins.append(copy.deepcopy(pins[key]))
                # A semantic alias is explicit original evidence, not a new wrapper
                # relabelled as the old COL member/source manifest.
                need(all(key in raw and key in pins for key in
                         ("source_manifest", "source_index", "source_member", "source_profile", "source_payload")),
                     "COMMON_BASE_EXPLICIT_ORIGINAL_SEMANTIC_ALIASES_REQUIRED")
                need(record.get("semantic_aliases") == {key: pins[key] for key in (
                    "source_manifest", "source_index", "source_member", "source_profile", "source_payload")},
                    "COMMON_BASE_ORIGINAL_ALIAS_POINTERS_NOT_EXACT")
                source = vectors[member_id]["scientific_vector"]["source_binding"]
                semantics = record["source_semantics"]
                need(all(semantics[key] == source[key] for key in
                         ("release_id", "producer_domain", "producer_commit", "member_record_id", "member_sha256")),
                     "COMMON_BASE_UNCHANGED_SOURCE_SEMANTICS_DRIFT")
                mapping = {"manifest": "source_manifest", "index": "source_index", "member": "source_member",
                           "source_profile": "source_profile", "source_payload": "source_payload"}
                source_pins = {key: copy.deepcopy(pins[name]) for key, name in mapping.items()}
                source_raws = {key: raw[name] for key, name in mapping.items()}
                for key, original_key in (("manifest", "release_manifest_pin"), ("member", "member_pin"),
                                          ("source_profile", "source_profile_pin"), ("source_payload", "source_payload_pin")):
                    _same_original(source_pins[key], source[original_key], "UNCHANGED_SOURCE_ALIAS_DRIFT:" + key)
                manifest, member = document(source_raws["manifest"]), document(source_raws["member"])
                profile = json.loads(source_raws["source_profile"], parse_float=str)
                need(profile["identity"]["permanent_id"] == member["object_identity"]["permanent_object_id"] == member_id,
                     "COMMON_BASE_ORIGINAL_MEMBER_IDENTITY_DRIFT")
                role = member_id.split("-")[2]
                slot = slots[role]
                template_ref = slot["project_use"]["source_pin"]
                template = _pointer(document(_read(template_ref)), slot["project_use"]["json_pointer"])
                vector = vectors[member_id]["scientific_vector"]
                # Native material bindings retain the underlying formal release
                # identity; the additional actual common-base tuple stays explicit.
                release = {"release_id": source["release_id"], "release_version": manifest["release_subject_version"],
                    "producer_domain": source["producer_domain"], "producer_commit": source["producer_commit"],
                    **{key: copy.deepcopy(source[original_key]) for key, original_key in (
                        ("manifest", "release_manifest_pin"), ("member", "member_pin"), ("source_profile", "source_profile_pin"))}}
                from .inputs import _local_pin
                for key in ("manifest", "member", "source_profile"):
                    release[key] = _local_pin(release[key])
                rows.append({"role": role, "member_record_id": member_id,
                    "selected": member_id == "M-EW-" + role + "-001",
                    "source_ref": {key: source[key] for key in ("release_id", "member_record_id", "member_sha256")},
                    "release_binding": release,
                    "library_identity": {"mode_id": "material_mode", **member["object_identity"], "database_version": manifest["database_version"]},
                    "pins": source_pins, "raws": source_raws, "profile": profile,
                    "registered_source_refs": copy.deepcopy(getattr(held, "registered_source_refs", {})),
                    "base_binding": copy.deepcopy(base), "base_use_refs": copy.deepcopy(list(scientific_refs.values())),
                    "common_member_pins": {key: copy.deepcopy(ref) for key, ref in pins.items()
                        if key in ("manifest", "index", "member") or key.startswith(("artifact:", "source_review:"))},
                    "template_context": copy.deepcopy(template), "retained_template_ref": copy.deepcopy(template_ref),
                    "service_life": copy.deepcopy(vector["service_life"]), "event_rules": copy.deepcopy(vector["event_rules"]),
                    "original_replacement_event_years": copy.deepcopy(vector["replacement_event_years"]),
                    "retained_conditions": copy.deepcopy(slot["project_use"]["retained_conditions"]),
                    "original_old_material_id": slot["material_identity"]["material_id"],
                    "original_quantity_binary64": vectors[member_id]["quantity_consumption"]["original"]["binary64_hex"]})
            # Common manifest is the actual request inventory; not the old two-pack
            # locator. Original profile aliases remain separately replayable.
            inventory = common_pins[0]
            scope = {key: old[key] for key in ("mode_id", "case_id", "component_id", "mode_session_id")}
            scope["path_id"] = "Path_A"
            return _Catalog({"rows": rows, "blobs": blobs, "locator_pin": inventory, "inventory_pin": inventory,
                "scope": scope, "old_inputs": old, "fixture_only": False, "base_binding": base,
                "base_use_refs": use_refs, "current_qualification_refs": qualification_refs,
                "common_source_refs": common_pins, "consumer_use": consumer_use,
                "project_context": project_context}, stack, gate)
    except BaseException:
        stack.close()
        raise
