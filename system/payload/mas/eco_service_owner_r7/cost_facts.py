"""Exact inline installed-service facts qualification at the owning boundary.

Old ENV payloads and external dossiers are never cost inputs. The new family is
opened only after its exact Root-owned schema/review/release binding is present.
"""
from __future__ import annotations

from datetime import datetime, timedelta
from jsonschema import Draft202012Validator, SchemaError
from eco_service_intake_candidate.contracts import canonical, need, sha, strict
from eco_service_intake_candidate.file_custody import exact_tree, no_reparse, relative
from .authority import (PACKAGE, ROOT_BINDING, REGISTRATION, NONREVOCATION,
                        WORKSPACE, Authority, _git_blob, _pin, _write_once)


FAMILY = "material_mode_installed_service_cost_facts"
RELEASE_ID = "COL-ECO-INSTALLED-FOUR-CURRENT-1.0-R1"
SOURCE_BUNDLE = ".bounded/fw_eco_installed_facts_intake_r7/material_mode/" + RELEASE_ID
LOCAL_NAMESPACE = "authority/construction_release_projections/material_mode/" + RELEASE_ID
INTAKE_FILE = "MAS_INSTALLED_FACTS_INTAKE_R7.json"
ADMISSION = ROOT_BINDING + "admission/INSTALLED_FACTS_RELEASE_ADMISSION_R5_R7.json"
ORIGINAL_PROJECT_NAMESPACE = PACKAGE.rsplit("/", 2)[0] + "/"
MEMBER_IDS = frozenset(("M-EW-CORE-001", "M-EW-EXTF-001", "M-EW-INSL-001", "M-EW-INTF-001"))
INTERFACE_SOURCE_PINS = {
    "ROOT_INSTALLED_FACTS_BINDING_R1.schema.json": {"bytes": 7913, "sha256": "df37959229ac245f7cda08f595eb3a0969ff26f141261f4a6ff70e6cf333469e"},
    "INSTALLED_FACTS_INTERFACE_CONTRACT_R1.json": {"bytes": 3499, "sha256": "cc5476fead1627e3c101525e53a351bc5d245948bb49318e08596cc539cb07ad"},
    "COL_INSTALLED_FACTS_NONREVOCATION_FIELD_SHAPE_R7.json": {"bytes": 2632, "sha256": "207c27529d09d159223242a917f9c707eab3347b8fd37873f50b28914be4ec97"},
    "COL_INSTALLED_FACTS_FINAL_OWNER_ACCEPTANCE_FIELD_SHAPE_20261011_R7.json": {"bytes": 7166, "sha256": "8e0af3a249d011a331eecb6d9616058d2632201a926e408a39dca8cc49bb920d"},
}
SLOTS = {"M-EW-CORE-001": ("CORE", "external_wall_core_structure"),
         "M-EW-EXTF-001": ("EXTF", "external_wall_exterior_finish"),
         "M-EW-INSL-001": ("INSL", "external_wall_insulation"),
         "M-EW-INTF-001": ("INTF", "external_wall_interior_finish")}
FACT_POINTERS = {"native_unit": "/facts/native_unit", "amount": "/facts/amount_lexeme",
                 "included_scopes": "/facts/included_scopes", "permitted_use": "/facts/permitted_use",
                 "source_price_context": "/facts/price_date_or_year"}


class CostFactsUnavailable(ValueError):
    pass


def _binding_pin(source_binding):
    binding = source_binding.get("installed_facts_release_binding", source_binding.get("facts_release_binding"))
    if binding is None:
        raise CostFactsUnavailable("INSTALLED_SERVICE_COST_FACTS_NOT_QUALIFIED")
    need(type(binding) is dict and set(binding) in ({"path", "bytes", "sha256"}, {"relative_path", "bytes", "sha256"}), "INSTALLED_FACTS_ROOT_EXACT_BINDING_PIN_REQUIRED")
    binding = _parameter_pin(binding)
    if "installed_facts_release_binding" in source_binding and "facts_release_binding" in source_binding:
        need(binding == _parameter_pin(source_binding["facts_release_binding"]), "INSTALLED_SERVICE_COST_FACTS_BINDING_ALIAS_CONFLICT")
    return binding


def _accepted_root_pin(authority, pin):
    """Read an explicit local copy from the independently accepted Root vector."""
    need(type(pin) is dict and set(pin) == {"path", "bytes", "sha256"}, "INSTALLED_FACTS_ROOT_EXACT_PIN_REQUIRED")
    name = authority.resolve_pin(pin)
    matches = [row for rows in authority.copy_by_source.values() for row in rows
               if row["installed_relative_to_workspace"] == name and
               {key: row[key] for key in ("bytes", "sha256")} == {key: pin[key] for key in ("bytes", "sha256")}]
    need(bool(matches), "INSTALLED_FACTS_PIN_NOT_IN_ACCEPTED_ROOT_DELIVERY", name)
    return authority.read(name, pin)


def _schema(raw, label):
    document = strict(raw, label)
    try:
        Draft202012Validator.check_schema(document)
    except SchemaError as error:
        raise ValueError("INSTALLED_FACTS_SCHEMA_SOURCE_INVALID:" + label) from error
    pending = [document]
    while pending:
        item = pending.pop()
        if type(item) is dict:
            for key in ("$ref", "$dynamicRef"):
                if key in item:
                    need(type(item[key]) is str and item[key].startswith("#"), "INSTALLED_FACTS_EXTERNAL_SCHEMA_REFERENCE_UNBOUND", label)
            pending.extend(item.values())
        elif type(item) is list:
            pending.extend(item)
    return document


def _validate(document, schema, label):
    error = next(Draft202012Validator(schema).iter_errors(document), None)
    need(error is None, "INSTALLED_FACTS_SCHEMA_VALIDATION_FAILED", label)


def _qualify_root_metadata(authority, source_binding):
    """Verify exact Root metadata, without claiming domain fact qualification."""
    pin = _binding_pin(source_binding)
    need(authority.resolve_pin(pin).startswith(ROOT_BINDING), "INSTALLED_FACTS_BINDING_FIXED_ROOT_NAMESPACE_REQUIRED")
    originals = {name: authority.read(PACKAGE + "/authority_schema/" + name, expected)
                 for name, expected in INTERFACE_SOURCE_PINS.items()}
    interface = strict(originals["INSTALLED_FACTS_INTERFACE_CONTRACT_R1.json"], "Root_installed_facts_interface")
    schema = _schema(originals["ROOT_INSTALLED_FACTS_BINDING_R1.schema.json"], "Root_installed_facts_binding_schema")
    binding = strict(_accepted_root_pin(authority, pin), "Root_installed_facts_binding")
    _validate(binding, schema, "Root_binding")
    need(binding["source_bundle_relative_to_workspace"] == SOURCE_BUNDLE == interface["source_bundle_relative_to_workspace"] and
         binding["local_mode_namespace"] == LOCAL_NAMESPACE == interface["local_mode_namespace"], "INSTALLED_FACTS_FIXED_MODE_NAMESPACE_MISMATCH")
    need(frozenset(binding["member_record_ids"]) == MEMBER_IDS == frozenset(interface["member_record_ids"]), "INSTALLED_FACTS_EXACT_FOUR_MEMBER_SET_REQUIRED")
    scope = authority.registration["project_scope"]
    for key in ("freeze_id", "input_sha256", "saved_record_sha256", "projection_sha256"):
        need(binding["project_scope"][key] == scope[key], "INSTALLED_FACTS_CURRENT_PROJECT_SCOPE_MISMATCH", key)
    signature = binding["review"]["scoped_signature"]
    original_signature = authority.registration["review"]["final_scoped_signature"]
    need({key: signature[key] for key in ("bytes", "sha256")} == {key: original_signature[key] for key in ("bytes", "sha256")},
         "INSTALLED_FACTS_ORIGINAL_SCOPED_SIGNATURE_MISMATCH")
    review = binding["review"]
    for reference in (signature, review["non_author_QA"], review["source_owner_acceptance"], *review["external_custody"], binding["nonrevocation_ref"]):
        _accepted_root_pin(authority, reference)
    schemas = {key: _schema(_accepted_root_pin(authority, reference), "COL_" + key)
               for key, reference in binding["schemas"].items()}
    files = binding["files"]
    names = [str(relative(row["path"])).replace("\\", "/") for row in files]
    need(len(names) == 7 and len({name.casefold() for name in names}) == 7, "INSTALLED_FACTS_COMPLETE_SEVEN_FILE_SET_REQUIRED")
    controls = binding["control_paths"]
    need(len(set(controls.values())) == 3 and set(controls.values()) <= set(names), "INSTALLED_FACTS_EXACT_THREE_CONTROL_PATHS_REQUIRED")
    vector = sorted(({"path": row["path"], "bytes": row["bytes"], "sha256": row["sha256"]} for row in files), key=lambda row: row["path"])
    # The interface specifies no trailing LF. Never hash reserialized payloads.
    need(sha(canonical(vector)) == binding["bundle_sha256"], "INSTALLED_FACTS_COMPLETE_BUNDLE_VECTOR_SHA_MISMATCH")
    authority._projection(binding["publication_custody"])
    publication = binding["publication_custody"]["members"]
    raw_files, records = {}, {}
    for name, file_pin in zip(names, files):
        local_pin = {"path": SOURCE_BUNDLE + "/" + name, "bytes": file_pin["bytes"], "sha256": file_pin["sha256"]}
        raw = _accepted_root_pin(authority, local_pin)
        need(any(row["bytes"] == len(raw) and row["sha256"] == sha(raw) and row["git_blob"] == _git_blob(raw) for row in publication),
             "INSTALLED_FACTS_RUNTIME_FILE_NOT_IN_PUBLICATION_SOURCE", name)
        raw_files[name] = raw
        records[name] = strict(raw, "COL_installed_facts_" + name)
    fact_paths = sorted(set(names) - set(controls.values()))
    need(len(fact_paths) == 4, "INSTALLED_FACTS_EXACT_FOUR_PAYLOAD_PATHS_REQUIRED")
    for key, name in controls.items():
        _validate(records[name], schemas[key], key)
    for name in fact_paths:
        _validate(records[name], schemas["fact"], name)
    authority.replay()
    return {"binding_pin": pin, "binding": binding, "raw_files": raw_files, "records": records,
            "schemas": schemas, "fact_paths": fact_paths, "metadata_verified": True,
            "domain_qualified": False, "release_admitted": False}


def _member_set_sha256(rows):
    descriptors = sorted(({"path": row["path"], "sha256": row["sha256"]} for row in rows), key=lambda row: row["path"])
    return sha(canonical(descriptors) + b"\n")


def _qualify_domain_contract(metadata):
    """Replay the independent inline family, never any provenance locator."""
    binding, records, raw = metadata["binding"], metadata["records"], metadata["raw_files"]
    controls = binding["control_paths"]
    index, manifest, envelope = (records[controls[key]] for key in ("index", "manifest", "envelope"))
    for document in (index, manifest, envelope):
        need(all(document.get(key) == expected for key, expected in {
            "family": FAMILY, "mode_id": "material_mode", "workflow_path": "path_b", "release_id": RELEASE_ID,
            "producer_domain": "construction_options_library", "producer_commit": binding["producer_commit"],
            "publication_state": "construction_owner_reviewed_immutable_release", "fixture_only": False,
            "formal_readiness_claimed": False}.items()), "INSTALLED_FACTS_CONTAINER_NOT_EXACT_ISSUED_RELEASE")
    need(manifest.get("member_index_path") == envelope.get("source_index_path") == controls["index"] and
         manifest.get("member_index_sha256") == envelope.get("source_index_sha256") == sha(raw[controls["index"]]) and
         envelope.get("source_manifest_path") == controls["manifest"] and envelope.get("source_manifest_sha256") == sha(raw[controls["manifest"]]) and
         envelope.get("source_manifest_schema_version") == manifest.get("schema_version") and
         envelope.get("namespace_contract_id") == "structure-mode-release-namespace-1.2.0" and
         manifest.get("member_count") == envelope.get("member_count") == 4,
         "INSTALLED_FACTS_COMPLETE_CONTAINER_DAG_MISMATCH")
    descriptors = index.get("members")
    need(type(descriptors) is list and len(descriptors) == 4 and
         {row.get("member_record_id") for row in descriptors} == MEMBER_IDS and
         {row.get("path") for row in descriptors} == set(metadata["fact_paths"]), "INSTALLED_FACTS_EXACT_INDEX_MEMBERS_REQUIRED")
    need(envelope.get("member_set_sha256") == _member_set_sha256(descriptors), "INSTALLED_FACTS_MEMBER_SET_CANONICAL_LF_SHA_MISMATCH")
    by_member = {}
    for descriptor in descriptors:
        name, member_id = descriptor["path"], descriptor["member_record_id"]
        document = records[name]
        need(_pin(raw[name]) == {key: descriptor[key] for key in ("bytes", "sha256")}, "INSTALLED_FACTS_INDEX_ORIGINAL_MEMBER_PIN_MISMATCH")
        role, slot = SLOTS[member_id]
        facts = document.get("facts")
        need(type(facts) is dict and sha(canonical(facts)) == document.get("facts_sha256") == descriptor.get("facts_sha256"), "INSTALLED_FACTS_ORIGINAL_FACTS_CANONICAL_SHA_MISMATCH")
        need(document.get("family") == FAMILY and document.get("mode_id") == "material_mode" and document.get("workflow_path") == "path_b" and
             document.get("schema_version") == manifest.get("member_schema_version") and document.get("member_record_id") == member_id and
             document.get("canonical_slot_id") == descriptor.get("canonical_slot_id") == slot and
             document.get("object_identity") == {"authority_namespace_id": "kit-col-base-v1", "option_version": document.get("database_version"), "permanent_object_id": member_id} and
             document.get("database_version") == "1.0.0" and document.get("fixture_only") is False and
             document.get("formal_readiness_claimed") is False and document.get("runtime_external_dossier_dereference_allowed") is False and
             document.get("raw_whole_record_transfer_to_MAS") is False, "INSTALLED_FACTS_CURRENT_MATERIAL_IDENTITY_OR_SCOPE_MISMATCH")
        release = document.get("release_binding", {})
        need(release == {"state": "issued", "release_id": RELEASE_ID, "producer_domain": "construction_options_library",
             "producer_commit": binding["producer_commit"], "member_path": name, "namespace_contract_id": "structure-mode-release-namespace-1.2.0"},
             "INSTALLED_FACTS_MEMBER_NOT_EXACT_ISSUED_RELEASE")
        need(document.get("source_field_pointers") == FACT_POINTERS and facts.get("source_type") == "SIRADOS" and
             facts.get("amount_field") == "Mittel" and facts.get("amount_origin") == "original_full_installed_service_Mittel_no_EP_reconstruction" and
             facts.get("native_unit") == "m2" and facts.get("currency") == "EUR" and facts.get("tax_basis") == "net_excluding_MwSt" and
             "functional_trial_initial_installation" in facts.get("permitted_use", []) and
             "initial_installed_C0_basis_for_existing_maintenance_sensitivity" in facts.get("permitted_use", []),
             "INSTALLED_FACTS_EXACT_ORIGINAL_MITTEL_FIELD_BOUNDARY_REQUIRED")
        review, provenance = document.get("review_binding", {}), document.get("provenance", {})
        need(review.get("state") == "existing_scoped_human_cost_review_reused_with_new_signed_functional_use" and
             review.get("original_review_decision") == "accepted_with_declared_limits" and review.get("unchanged_cost_fields_verified") is True and
             review.get("whole_record_review_migrated") is False and review.get("technical_fit_claimed") is False and
             {key: review.get("new_functional_use_signature_ref", {}).get(key) for key in ("bytes", "sha256")} ==
             {key: binding["review"]["scoped_signature"][key] for key in ("bytes", "sha256")}, "INSTALLED_FACTS_ORIGINAL_REVIEW_SCOPE_OR_SIGNATURE_MISMATCH")
        pointers = provenance.get("original_review_cost_field_pointers", {})
        material_pointer = provenance.get("original_review_subject_material_pointer")
        need(provenance.get("original_record_cost_pointer") == "/current_installed_service_cost" and
             type(material_pointer) is str and material_pointer.startswith("/materials/") and
             set(pointers) == {"amount", "source_context", "included_scopes", "excluded_scopes", "tax_basis", "unit_format"} and
             all(type(pointer) is str and pointer.startswith(material_pointer + "/reviewed_fields/ECO/") for pointer in pointers.values()),
             "INSTALLED_FACTS_ORIGINAL_REVIEW_COST_POINTER_CHAIN_REQUIRED")
        # Those original source/image/review locators remain metadata. Only the
        # separately Root-pinned owner acceptance closes their original audit.
        by_member[member_id] = {"role": role, "descriptor": descriptor, "record": document}
    return {**metadata, "by_member": by_member, "domain_contract_verified": True}


def _qualify_independent_nonrevocation(authority, metadata):
    filename = "COL_INSTALLED_FACTS_NONREVOCATION_FIELD_SHAPE_R7.json"
    definition = strict(authority.read(PACKAGE + "/authority_schema/" + filename, INTERFACE_SOURCE_PINS[filename]), "COL_nonrevocation_field_shape_Source")
    binding = metadata["binding"]
    record = strict(_accepted_root_pin(authority, binding["nonrevocation_ref"]), "COL_independent_installed_facts_nonrevocation")
    need(set(record) == set(definition["required_fields"]), "INSTALLED_FACTS_INDEPENDENT_NONREVOCATION_FIELD_SET_MISMATCH")
    for key in ("schema_version", "issued_by", "status", "revoked_subject_ids", "not_a_Root_registration_or_Root_nonrevocation", "global_activation"):
        need(type(record[key]) is type(definition["fields"][key]) and record[key] == definition["fields"][key], "INSTALLED_FACTS_INDEPENDENT_NONREVOCATION_OWNER_OR_STATUS_MISMATCH", key)
    need(type(record["record_id"]) is str and bool(record["record_id"]) and type(record["observed_at_utc"]) is str,
         "INSTALLED_FACTS_INDEPENDENT_NONREVOCATION_ORIGINAL_OBSERVATION_REQUIRED")
    try:
        observed = datetime.fromisoformat(record["observed_at_utc"].replace("Z", "+00:00"))
    except ValueError as error:
        raise ValueError("INSTALLED_FACTS_INDEPENDENT_NONREVOCATION_UTC_OBSERVATION_REQUIRED") from error
    need(observed.tzinfo is not None and observed.utcoffset() == timedelta(0), "INSTALLED_FACTS_INDEPENDENT_NONREVOCATION_UTC_OBSERVATION_REQUIRED")
    for key in ("release_id", "family", "mode_id", "workflow_path", "producer_commit", "bundle_sha256"):
        need(record[key] == binding[key], "INSTALLED_FACTS_INDEPENDENT_NONREVOCATION_RELEASE_MISMATCH", key)
    controls = binding["control_paths"]
    envelope = metadata["records"][controls["envelope"]]
    file_pins = record["runtime_exact_file_pins"]
    need(type(file_pins) is list and len(file_pins) == 7 and all(type(row) is dict and set(row) == {"path", "bytes", "sha256"} and
         type(row["path"]) is str and type(row["bytes"]) is int and type(row["sha256"]) is str for row in file_pins),
         "INSTALLED_FACTS_INDEPENDENT_NONREVOCATION_COMPLETE_FILE_BINDING_MISMATCH")
    need(record["manifest_sha256"] == sha(metadata["raw_files"][controls["manifest"]]) and
         record["envelope_sha256"] == sha(metadata["raw_files"][controls["envelope"]]) and
         record["member_set_sha256"] == envelope["member_set_sha256"] and
         sorted(file_pins, key=lambda row: row["path"]) == sorted(binding["files"], key=lambda row: row["path"]) and
         type(record["member_record_ids"]) is list and len(record["member_record_ids"]) == 4 and frozenset(record["member_record_ids"]) == MEMBER_IDS,
         "INSTALLED_FACTS_INDEPENDENT_NONREVOCATION_COMPLETE_FILE_BINDING_MISMATCH")
    authority.replay()
    return record


def _metadata_original_pin(authority, metadata, original):
    """Map a signed original locator to an explicit Root-delivered audit copy.

    An absolute COL locator is never opened. Only bytes/SHA-identical evidence
    already named by the Root binding's finite review custody can be read.
    """
    need(type(original) is dict and all(key in original for key in ("bytes", "sha256")), "INSTALLED_FACTS_ORIGINAL_AUDIT_PIN_REQUIRED")
    binding = metadata["binding"]
    review = binding["review"]
    refs = [review["scoped_signature"], review["non_author_QA"], review["source_owner_acceptance"], *review["external_custody"], binding["nonrevocation_ref"]]
    matches = [ref for ref in refs if {key: ref[key] for key in ("bytes", "sha256")} == {key: original[key] for key in ("bytes", "sha256")}]
    need(bool(matches), "INSTALLED_FACTS_ORIGINAL_AUDIT_NOT_IN_ROOT_REVIEW_CUSTODY")
    reference = sorted(matches, key=lambda ref: authority.resolve_pin(ref))[0]
    raw = _accepted_root_pin(authority, reference)
    if authority.resolve_pin(reference).casefold().endswith(".json"):
        record = strict(raw, "Root_delivered_original_COL_audit")
        need("fixture_only" not in record or record["fixture_only"] is False, "INSTALLED_FACTS_ORIGINAL_AUDIT_FIXTURE_REFUSED")
    return raw


def _nested_pins(value):
    if type(value) is dict:
        if "bytes" in value and "sha256" in value:
            yield value
        else:
            for item in value.values():
                yield from _nested_pins(item)
    elif type(value) is list:
        for item in value:
            yield from _nested_pins(item)


def _must_fix_counts(value):
    if type(value) is dict:
        for key, item in value.items():
            if key.replace("_", "").casefold() in ("mustfix", "mustfixcount"):
                yield len(item) if key == "MustFix" and type(item) is list else item
            else:
                yield from _must_fix_counts(item)
    elif type(value) is list:
        for item in value:
            yield from _must_fix_counts(item)


def _qualify_source_owner_acceptance(authority, metadata):
    filename = "COL_INSTALLED_FACTS_FINAL_OWNER_ACCEPTANCE_FIELD_SHAPE_20261011_R7.json"
    definition = strict(authority.read(PACKAGE + "/authority_schema/" + filename, INTERFACE_SOURCE_PINS[filename]), "COL_final_acceptance_field_shape_Source")
    binding = metadata["binding"]
    record = strict(_accepted_root_pin(authority, binding["review"]["source_owner_acceptance"]), "COL_final_installed_facts_owner_acceptance")
    need(set(record) == set(definition["required_final_fields"]), "INSTALLED_FACTS_FINAL_OWNER_ACCEPTANCE_FIELD_SET_MISMATCH")
    for key in ("schema_version", "status", "accepted_by", "source_scientific_review_reopened", "signature_reissued", "formal_readiness_claimed", "fixture_only", "effects"):
        expected = definition["fields"][key]
        need(type(record[key]) is type(expected) and canonical(record[key]) == canonical(expected), "INSTALLED_FACTS_FINAL_OWNER_ACCEPTANCE_ROLE_OR_SCOPE_MISMATCH", key)
    need(type(record["record_id"]) is str and bool(record["record_id"]) and type(record["claim_ceiling"]) is str and bool(record["claim_ceiling"]),
         "INSTALLED_FACTS_FINAL_OWNER_ACCEPTANCE_IDENTITY_REQUIRED")
    try:
        observed = datetime.fromisoformat(record["recorded_at_utc"].replace("Z", "+00:00"))
    except (ValueError, AttributeError) as error:
        raise ValueError("INSTALLED_FACTS_FINAL_OWNER_ACCEPTANCE_UTC_OBSERVATION_REQUIRED") from error
    need(observed.tzinfo is not None and observed.utcoffset() == timedelta(0), "INSTALLED_FACTS_FINAL_OWNER_ACCEPTANCE_UTC_OBSERVATION_REQUIRED")
    for key in ("release_id", "family", "mode_id", "workflow_path", "producer_commit", "project_scope"):
        need(record[key] == binding[key], "INSTALLED_FACTS_FINAL_OWNER_ACCEPTANCE_RELEASE_OR_PROJECT_MISMATCH", key)
    expected_members = [{key: row["record"][key] for key in ("member_record_id", "canonical_slot_id", "object_identity", "database_version", "facts_sha256", "source_field_pointers")}
                        | {"price_date_or_year": row["record"]["facts"]["price_date_or_year"]} for row in metadata["by_member"].values()]
    members = record["exact_members"]
    need(type(members) is list and len(members) == 4 and all(type(row) is dict and type(row.get("member_record_id")) is str for row in members) and
         sorted(members, key=lambda row: row["member_record_id"]) == sorted(expected_members, key=lambda row: row["member_record_id"]),
         "INSTALLED_FACTS_FINAL_OWNER_ACCEPTANCE_EXACT_FACTS_OR_PRICE_CONTEXT_MISMATCH")
    original_signature = record["original_scoped_signature"]
    need(type(original_signature) is dict and {key: original_signature.get(key) for key in ("bytes", "sha256")} ==
         {key: binding["review"]["scoped_signature"][key] for key in ("bytes", "sha256")}, "INSTALLED_FACTS_FINAL_OWNER_ACCEPTANCE_ORIGINAL_SIGNATURE_MISMATCH")
    _metadata_original_pin(authority, metadata, original_signature)
    original_nonrevocation = record["original_owner_nonrevocation"]
    need(type(original_nonrevocation) is dict and {key: original_nonrevocation.get(key) for key in ("bytes", "sha256")} ==
         {key: binding["nonrevocation_ref"][key] for key in ("bytes", "sha256")}, "INSTALLED_FACTS_FINAL_OWNER_ACCEPTANCE_INDEPENDENT_NONREVOCATION_MISMATCH")
    _metadata_original_pin(authority, metadata, original_nonrevocation)
    for key in ("original_issuance_receipt", "exact_Root_scope_acceptance"):
        _metadata_original_pin(authority, metadata, record[key])
    original_review = record["original_cost_review_reused"]
    need(type(original_review) in (dict, list) and bool(original_review), "INSTALLED_FACTS_ORIGINAL_COST_REVIEW_REUSE_CHAIN_REQUIRED")
    review_pins = list(_nested_pins(original_review))
    need(review_pins, "INSTALLED_FACTS_ORIGINAL_COST_REVIEW_REUSE_CHAIN_REQUIRED")
    required_reviews = set()
    for member in metadata["by_member"].values():
        original = member["record"]["provenance"]["original_final_review"]
        matches = [pin for pin in review_pins if {key: pin.get(key) for key in ("bytes", "sha256")} ==
                   {key: original[key] for key in ("bytes", "sha256")}]
        need(bool(matches), "INSTALLED_FACTS_ORIGINAL_FINAL_REVIEW_PIN_NOT_REUSED")
        identity = (original["bytes"], original["sha256"])
        if identity not in required_reviews:
            _metadata_original_pin(authority, metadata, matches[0])
            required_reviews.add(identity)
    # Subject and coverage pins in the COL receipt remain audit context. Only
    # the members' required final review is transferred/replayed locally.
    publication = record["clean_publication"]
    need(type(publication) is dict and set(publication) == set(definition["fields"]["clean_publication"]), "INSTALLED_FACTS_FINAL_OWNER_ACCEPTANCE_PUBLICATION_SHAPE_MISMATCH")
    _metadata_original_pin(authority, metadata, publication["proof_pin"])
    runtime_pins = publication["runtime_exact_file_pins"]
    need(type(runtime_pins) is list and len(runtime_pins) == 7 and
         all(type(row) is dict and set(row) == {"path", "bytes", "sha256"} and type(row["path"]) is str and
             type(row["bytes"]) is int and type(row["sha256"]) is str for row in runtime_pins),
         "INSTALLED_FACTS_FINAL_OWNER_ACCEPTANCE_COMPLETE_PUBLICATION_MISMATCH")
    need(publication["commit"] == binding["publication_custody"]["commit"] and publication["tree"] == binding["publication_custody"]["tree"] and
         publication["runtime_file_count"] == 7 and publication["member_count"] == 4 and
         publication["bundle_sha256"] == binding["bundle_sha256"] and
         publication["manifest_sha256"] == sha(metadata["raw_files"][binding["control_paths"]["manifest"]]) and
         publication["envelope_sha256"] == sha(metadata["raw_files"][binding["control_paths"]["envelope"]]) and
         publication["member_set_sha256"] == metadata["records"][binding["control_paths"]["envelope"]]["member_set_sha256"] and
         sorted(runtime_pins, key=lambda row: row["path"]) == sorted(binding["files"], key=lambda row: row["path"]),
         "INSTALLED_FACTS_FINAL_OWNER_ACCEPTANCE_COMPLETE_PUBLICATION_MISMATCH")
    finite = publication["finite_publication_files"]
    need(type(finite) is list and bool(finite), "INSTALLED_FACTS_FINAL_OWNER_ACCEPTANCE_FINITE_GIT_VECTOR_REQUIRED")
    for member in binding["publication_custody"]["members"]:
        need(any(type(row) is dict and row.get("sha256") == member["sha256"] and row.get("bytes") == member["bytes"] and
             row.get("path", row.get("source_path", row.get("relative_path"))) == member["source_path"] for row in finite),
             "INSTALLED_FACTS_FINAL_OWNER_ACCEPTANCE_PUBLICATION_MEMBER_MISMATCH")
    checks = record["independent_checks"]
    need(type(checks) in (dict, list) and bool(checks), "INSTALLED_FACTS_FINAL_OWNER_ACCEPTANCE_AFFECTED_QA_REQUIRED")
    qa_pins, counts = list(_nested_pins(checks)), list(_must_fix_counts(checks))
    need(bool(qa_pins) and bool(counts) and all(type(count) is int and count == 0 for count in counts),
         "INSTALLED_FACTS_FINAL_OWNER_ACCEPTANCE_ZERO_MUST_FIX_QA_REQUIRED")
    for pin in qa_pins:
        _metadata_original_pin(authority, metadata, pin)
    authority.replay()
    return record


def _parameter_pin(pin):
    need(type(pin) is dict and set(pin) in ({"path", "bytes", "sha256"}, {"relative_path", "bytes", "sha256"}),
         "INSTALLED_FACTS_EXACT_PROJECT_PARAMETER_PIN_REQUIRED")
    name = pin.get("path", pin.get("relative_path"))
    relative(name)
    need(type(pin["bytes"]) is int and pin["bytes"] > 0 and type(pin["sha256"]) is str and
         len(pin["sha256"]) == 64 and all(char in "0123456789abcdef" for char in pin["sha256"]),
         "INSTALLED_FACTS_EXACT_PROJECT_PARAMETER_PIN_REQUIRED")
    return {"path": name, "bytes": pin["bytes"], "sha256": pin["sha256"]}


def _project_parameter_raw(authority, pin):
    """Read a Root-pinned MAS original parameter at its original local path.

    Unlike COL facts/audit copies, MAS-authored quantity/freeze data need not be
    reissued as Root Source. The accepted Root wrapper and scope identify the
    finite original pins; no normal caller supplies this list or a root.
    """
    pin = _parameter_pin(pin)
    wrapper = _registered_wrapper(authority)
    scope = authority.registration["project_scope"]
    allowed = [scope["quantity_binding_ref"], *(wrapper.get(key) for key in
               ("quantity_binding_ref", "current_freeze_ref", "quantity_crossbinding_ref"))]
    need(pin in [_parameter_pin(value) for value in allowed if value is not None], "INSTALLED_FACTS_PROJECT_PARAMETER_NOT_IN_ROOT_WRAPPER")
    name = authority.resolve_pin(pin)
    copies = [row for rows in authority.copy_by_source.values() for row in rows
              if row["installed_relative_to_workspace"] == name and
              {key: row[key] for key in ("bytes", "sha256")} == {key: pin[key] for key in ("bytes", "sha256")}]
    if copies:
        return _accepted_root_pin(authority, pin)
    name = str(relative(name)).replace("\\", "/")
    need(name.startswith(ORIGINAL_PROJECT_NAMESPACE), "INSTALLED_FACTS_PROJECT_PARAMETER_ORIGINAL_NAMESPACE_REQUIRED")
    return authority.read(name, pin)


def _qualify_current_quantities(authority, metadata, source_binding):
    """Bind original inline identities to each frozen source-native area.

    The older ENV release/source-profile locators are compared as identity
    metadata only. They are never opened or used as installation prices.
    """
    from eco_maintenance_consumer_r1.adapter import _pointer
    scope = authority.registration["project_scope"]
    need(source_binding == _registered_wrapper(authority), "INSTALLED_FACTS_PROJECT_WRAPPER_ORIGINAL_BINDING_MISMATCH")
    current_pin = scope["quantity_binding_ref"]
    quantity_raw = _project_parameter_raw(authority, current_pin)
    quantity = strict(quantity_raw, "Root_current_four_native_quantities")
    need(all(quantity.get(key) == scope[key] for key in ("freeze_id", "input_sha256", "saved_record_sha256")),
         "INSTALLED_FACTS_CURRENT_QUANTITY_FREEZE_MISMATCH")
    rows = quantity.get("rows")
    need(type(rows) is list and len(rows) == 4 and all(type(row) is dict for row in rows) and
         {row.get("role") for row in rows} == {value[0] for value in SLOTS.values()} and
         all(type(row.get("checks")) is dict and row["checks"] and all(value is True for value in row["checks"].values()) for row in rows),
         "INSTALLED_FACTS_CURRENT_FOUR_NATIVE_QUANTITY_CROSSBINDING_REQUIRED")
    cross_pin = _parameter_pin(source_binding.get("quantity_crossbinding_ref"))
    need({key: cross_pin[key] for key in ("bytes", "sha256")} == {key: current_pin[key] for key in ("bytes", "sha256")},
         "INSTALLED_FACTS_CURRENT_QUANTITY_CROSSBINDING_PIN_MISMATCH")
    # Compare original bytes, without assuming the original JSON is canonical.
    need(_project_parameter_raw(authority, cross_pin) == quantity_raw,
         "INSTALLED_FACTS_CURRENT_QUANTITY_CROSSBINDING_PIN_MISMATCH")
    ledger = strict(_project_parameter_raw(authority, source_binding.get("quantity_binding_ref")), "Root_original_ECO_measurement_ledger")
    freeze = strict(_project_parameter_raw(authority, source_binding.get("current_freeze_ref")), "Root_current_frozen_four_slot_inputs")
    need(freeze.get("fixture_only") is False and all(freeze.get(key) == scope[key] for key in ("freeze_id", "input_sha256", "saved_record_sha256")),
         "INSTALLED_FACTS_CURRENT_FROZEN_INPUT_IDENTITY_MISMATCH")
    selected = freeze.get("actual_inputs", {}).get("slots")
    need(type(selected) is list and len(selected) == 4 and all(type(row) is dict for row in selected) and
         {row.get("role") for row in selected} == {row["role"] for row in rows}, "INSTALLED_FACTS_CURRENT_EXACT_FOUR_SELECTED_SLOTS_REQUIRED")
    selected = {row["role"]: row for row in selected}
    rows = {row["role"]: row for row in rows}
    lines = source_binding.get("lines")
    need(type(lines) is list and len(lines) == 4 and all(type(line) is dict for line in lines) and
         {line.get("slot_id") for line in lines} == set(rows), "INSTALLED_FACTS_EXACT_FOUR_PROJECT_LINES_REQUIRED")
    lines = {line["slot_id"]: line for line in lines}
    manifest_sha = sha(metadata["raw_files"][metadata["binding"]["control_paths"]["manifest"]])
    for member_id, member in metadata["by_member"].items():
        role, descriptor, record = member["role"], member["descriptor"], member["record"]
        row, line, facts = rows[role], lines[role], record["facts"]
        need(line.get("material_identity") == row.get("material_identity") == selected[role].get("material_identity") and
             row["material_identity"].get("permanent_material_id") == member_id and
             row.get("existing_reference_locators", {}).get("member_record_id") == member_id,
             "INSTALLED_FACTS_PROJECT_LINE_CURRENT_MATERIAL_IDENTITY_MISMATCH", role)
        old_profile = row["existing_reference_locators"].get("source_profile_pin", {})
        original_profile = record["provenance"].get("current_frozen_source_profile", {})
        need({key: old_profile.get(key) for key in ("bytes", "sha256")} == {key: original_profile.get(key) for key in ("bytes", "sha256")} and
             type(old_profile.get("sha256")) is str, "INSTALLED_FACTS_CURRENT_FROZEN_SOURCE_PROFILE_METADATA_MISMATCH", role)
        expected_ref = {"release_id": RELEASE_ID, "member_record_id": member_id, "mode_id": "material_mode", "workflow_path": "path_b",
            "producer_domain": "construction_options_library", "producer_commit": metadata["binding"]["producer_commit"],
            "release_manifest_sha256": manifest_sha, "member_sha256": descriptor["sha256"]}
        need(line.get("source_member_ref") == expected_ref and line.get("source_field_pointers") == FACT_POINTERS,
             "INSTALLED_FACTS_PROJECT_LINE_EXACT_SOURCE_MEMBER_MISMATCH", role)
        source_pin = _parameter_pin(line.get("source_pin"))
        need({key: source_pin[key] for key in ("bytes", "sha256")} == {key: descriptor[key] for key in ("bytes", "sha256")} and
             _accepted_root_pin(authority, source_pin) == metadata["raw_files"][descriptor["path"]],
             "INSTALLED_FACTS_PROJECT_LINE_ORIGINAL_MEMBER_PIN_MISMATCH", role)
        price_context = line.get("source_price_context")
        required = {key for key in ("currency", "tax_basis", "price_date_or_year") if key in facts}
        allowed = required | ({"tax_basis_origin"} if "tax_basis_origin" in facts else set())
        need(type(price_context) is dict and required <= set(price_context) <= allowed and
             all(price_context[key] == facts[key] for key in price_context),
             "INSTALLED_FACTS_PROJECT_LINE_ORIGINAL_SOURCE_PRICE_CONTEXT_MISMATCH", role)
        need(line.get("unknown_scopes") == facts.get("unknown_scopes"), "INSTALLED_FACTS_PROJECT_LINE_ORIGINAL_UNKNOWN_SCOPES_MISMATCH", role)
        pointer = line.get("quantity_pointer")
        need(pointer == "/measurements/" + role + "/m2/quantity", "INSTALLED_FACTS_PROJECT_LINE_SOURCE_NATIVE_AREA_POINTER_REQUIRED", role)
        measurement = _pointer(ledger, pointer)
        area, frozen_area = row.get("native_area", {}), selected[role].get("effective_parameters", {}).get("native_area", {}).get("si", {})
        need(type(measurement) is dict and measurement.get("unit") == area.get("si_unit") == frozen_area.get("unit") == facts["native_unit"] == "m2" and
             type(measurement.get("value_lexeme")) is str and measurement["value_lexeme"] == area.get("si_lexeme") == frozen_area.get("lexeme"),
             "INSTALLED_FACTS_PROJECT_LINE_CURRENT_NATIVE_AREA_MISMATCH", role)
    authority.replay()
    return {**metadata, "current_quantities_verified": True}


def _qualified_sources(authority, source_binding):
    metadata = _qualify_domain_contract(_qualify_root_metadata(authority, source_binding))
    _qualify_independent_nonrevocation(authority, metadata)
    _qualify_source_owner_acceptance(authority, metadata)
    return _qualify_current_quantities(authority, metadata, source_binding)


def _intake_bytes(metadata):
    binding = metadata["binding"]
    return canonical({"schema_version": "mas-original-owner-installed-facts-intake/1.0", "family": FAMILY,
        "release_id": RELEASE_ID, "mode_id": "material_mode", "workflow_path": "path_b",
        "producer_commit": binding["producer_commit"], "binding_pin": metadata["binding_pin"],
        "bundle_sha256": binding["bundle_sha256"], "files": sorted(binding["files"], key=lambda row: row["path"]),
        "fixture_only": False, "local_release_admitted": False, "accepted_scientific_input": False,
        "runtime_execution_authorized": False})


def _admission_bytes(authority, metadata):
    binding = metadata["binding"]
    return canonical({"schema_version": "mas-original-owner-installed-facts-admission/1.0", "family": FAMILY,
        "release_id": RELEASE_ID, "mode_id": "material_mode", "workflow_path": "path_b", "local_namespace": LOCAL_NAMESPACE,
        "producer_commit": binding["producer_commit"], "binding_pin": metadata["binding_pin"],
        "bundle_sha256": binding["bundle_sha256"], "files": sorted(binding["files"], key=lambda row: row["path"]),
        "original_owner": authority.registration["consumer"]["owner"], "project_scope": binding["project_scope"],
        "Root_registration_pin": {"path": REGISTRATION, **_pin(authority.read(REGISTRATION))},
        "Root_nonrevocation_pin": {"path": NONREVOCATION, **_pin(authority.read(NONREVOCATION))},
        "C0_source_binding_ref": authority.registration["project_scope"]["C0_source_binding_ref"],
        "independent_COL_nonrevocation_ref": binding["nonrevocation_ref"],
        "consumer_source_commit": authority.registration["consumer"]["source"]["commit"],
        "fixture_only": False, "scientific_ready": False, "formal_candidate_admitted": False,
        "project_cost_result_created": False, "Store_written": False,
        "permission_boundary": "exact_inline_initial_installed_facts_for_registered_frozen_four_slot_functional_use"})


def _local_payload(authority, metadata):
    expected = {**metadata["raw_files"], INTAKE_FILE: _intake_bytes(metadata)}
    target = no_reparse(WORKSPACE / relative(LOCAL_NAMESPACE))
    need(target.is_dir(), "INSTALLED_SERVICE_COST_FACTS_LOCAL_INTAKE_NOT_BOUND")
    try:
        exact_tree(target, expected)
        for name, raw in expected.items():
            need(authority.read(LOCAL_NAMESPACE + "/" + name, _pin(raw)) == raw, "INSTALLED_FACTS_LOCAL_ORIGINAL_BYTES_MISMATCH", name)
    except OSError as error:
        raise ValueError("INSTALLED_SERVICE_COST_FACTS_LOCAL_INTAKE_NOT_BOUND") from error
    authority.replay()
    return {**metadata, "domain_qualified": True, "admitted_member_pins": {
        row["role"]: {"relative_path": LOCAL_NAMESPACE + "/" + row["descriptor"]["path"],
                      "bytes": row["descriptor"]["bytes"], "sha256": row["descriptor"]["sha256"]}
        for row in metadata["by_member"].values()}}


def _registered_wrapper(authority):
    pin = authority.registration["project_scope"]["C0_source_binding_ref"]
    need(pin is not None, "INSTALLED_SERVICE_COST_FACTS_PROJECT_SOURCE_BINDING_NOT_BOUND")
    return strict(_accepted_root_pin(authority, pin), "Root_exact_MAS_installed_cost_plan")


def _normal_intake(operation):
    """The original fixed owner selects every input; normal callers select none."""
    from eco_service_intake_candidate.intake import _atomic_materialize
    authority = Authority()
    try:
        authority.load()
        need("complete_local_service_intake" in authority.registration["project_scope"]["permitted_operations"],
             "INSTALLED_FACTS_LOCAL_INTAKE_OPERATION_NOT_PERMITTED")
        metadata = _qualified_sources(authority, _registered_wrapper(authority))
        if operation == "materialize":
            expected = {**metadata["raw_files"], INTAKE_FILE: _intake_bytes(metadata)}
            authority.replay()
            status = _atomic_materialize(no_reparse(WORKSPACE / relative(LOCAL_NAMESPACE)), expected)
            _local_payload(authority, metadata)
            admitted = False
            transport_writes, admission_writes = (8 if status == "materialized_not_admitted" else 0), 0
        else:
            need(operation == "admit", "INSTALLED_FACTS_INTAKE_OPERATION_INVALID")
            metadata = _local_payload(authority, metadata)
            expected = _admission_bytes(authority, metadata)
            authority.replay()
            created = _write_once(ADMISSION, expected)
            need(authority.read(ADMISSION, _pin(expected)) == expected, "INSTALLED_FACTS_LOCAL_ADMISSION_BINDING_MISMATCH")
            status, admitted = ("owner_admitted_inline_facts" if created else "idempotent_same_owner_admission"), True
            transport_writes, admission_writes = 0, int(created)
        authority.replay()
        return {"status": status, "family": FAMILY, "release_id": RELEASE_ID, "mode_id": "material_mode", "workflow_path": "path_b",
            "bundle_sha256": metadata["binding"]["bundle_sha256"], "member_count": 4, "local_namespace": LOCAL_NAMESPACE,
            "local_release_admitted": admitted, "admission_ref": ADMISSION if admitted else None,
            "transport_file_writes": transport_writes, "owner_admission_record_writes": admission_writes,
            "fixture_only": False, "scientific_ready": False, "formal_candidate_admitted": False,
            "ECO_called": False, "Store_called": False, "Store_written": False, "ENV_called": False, "Host_called": False,
            "claim_ceiling": "exact_inline_cost_evidence_only_not_a_project_result_or_professional_fit_claim"}
    finally:
        authority.close()


def materialize_installed_facts_release():
    return _normal_intake("materialize")


def admit_installed_facts_release():
    return _normal_intake("admit")


def _require_qualified_inline_facts(authority, source_binding):
    try:
        metadata = _local_payload(authority, _qualified_sources(authority, source_binding))
        expected = _admission_bytes(authority, metadata)
        try:
            actual = authority.read(ADMISSION, _pin(expected))
        except OSError as error:
            raise ValueError("INSTALLED_SERVICE_COST_FACTS_LOCAL_ADMISSION_NOT_BOUND") from error
        need(actual == expected, "INSTALLED_FACTS_LOCAL_ADMISSION_BINDING_MISMATCH")
        authority.replay()
        from material_pipeline_integration_r1.registered_source_aliases_r1 import registered_source_read_scope, registered_source_alias
        registered_refs = {}
        with registered_source_read_scope():
            control = metadata["binding"]["control_paths"]["manifest"]
            revision = "sha256:" + sha(metadata["raw_files"][control])
            for member_id, selected in metadata["by_member"].items():
                path = selected["descriptor"]["path"]
                original = selected["record"]
                alias = registered_source_alias(mode_id=original["mode_id"],
                    source_package={"producer_domain": "construction_options_library", "id": RELEASE_ID, "version": revision},
                    source_schema_version=original["schema_version"], permanent_id=member_id,
                    record_version=original["object_identity"]["option_version"], original_raw=metadata["raw_files"][path])
                metadata["raw_files"][path] = alias["raw"]
                # Reparse the actual registered bytes after the original gate;
                # values, units, versions and all original refs are identical.
                selected["record"] = strict(alias["raw"], "registered_exact_installed_facts")
                registered_refs[member_id] = {"import_used": alias["import_used"],
                    "registered_source_refs": alias["registered_source_refs"]}
        metadata["registered_source_refs"] = registered_refs
        return {**metadata, "release_admitted": True, "admission_ref": ADMISSION}
    except (KeyError, TypeError) as error:
        raise CostFactsUnavailable("INSTALLED_SERVICE_COST_FACTS_RECORD_SHAPE_INVALID") from error
    except (ValueError, OSError) as error:
        raise CostFactsUnavailable(str(error)) from error
