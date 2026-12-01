"""Root-bound INSL source predicates through existing retained read custody.

No resolver is introduced: only the already admitted boundary_supplement_ref
names the table and its exact local evidence refs. Paths inside original COL or
Root receipts are trace text; they are never opened or converted to locators.
"""
from __future__ import annotations

import copy
from decimal import Decimal

from new_model_eco_execution_r1.applicability import (THICKNESS_RULE, THICKNESS_SCOPE_MEMBERS,
    source_reference)
from .inputs import document, need, pin


def _same_pin(left, right):
    return {key: left[key] for key in ("bytes", "sha256")} == {key: right[key] for key in ("bytes", "sha256")}


def load_scientific_attachment_ref(admission):
    """Only an explicit Root carry-forward may preserve prior hashed inputs."""
    current_ref = admission.delivery["boundary_supplement_ref"]
    current = document(admission.read(current_ref))
    original_ref = current.get("scientific_attachment_ref")
    if original_ref is None:
        return copy.deepcopy(current_ref)  # Existing pre-supplement behavior.
    original = document(admission.read(original_ref))
    scientific = {key: value for key, value in current.items()
        if key not in {"owner_thickness_applicability", "scientific_attachment_ref"}}
    need("owner_thickness_applicability" not in original and "scientific_attachment_ref" not in original
        and original == scientific, "THICKNESS_SCIENTIFIC_ATTACHMENT_CARRY_FORWARD_CHANGED")
    return copy.deepcopy(original_ref)


def load_owner_thickness_inputs(admission):
    boundary_ref = admission.delivery["boundary_supplement_ref"]
    boundary = document(admission.read(boundary_ref))
    table = boundary.get("owner_thickness_applicability")
    if table is None:
        return {}  # INSL preparation remains typed pending, other gates remain.
    need(type(table) is dict and set(table) == {"schema_version", "rule_id", "mode", "component_id",
        "canonical_slot_id", "common_base", "entries", "scope_member_ids", "owner_facts_ref",
        "root_observation_ref", "semantics"}, "THICKNESS_EXACT_ROOT_TABLE_REQUIRED")
    need(table["schema_version"] == "structure-owner-thickness-applicability/1.0"
        and table["rule_id"] == THICKNESS_RULE and table["mode"] == "material_mode"
        and table["component_id"] == "external_wall" and table["canonical_slot_id"] == "external_wall_insulation"
        and table["scope_member_ids"] == list(THICKNESS_SCOPE_MEMBERS)
        and set(table["entries"]) == set(THICKNESS_SCOPE_MEMBERS), "THICKNESS_EXACT_INSL_SCOPE_REQUIRED")
    semantics = table["semantics"]
    need(semantics["native_m3_factor_is_variable_thickness_permission"] is False
        and semantics["price_scaling_or_interpolation_permission"] is False
        and semantics["evidenced_material_tolerance_is_invented"] is False
        and semantics["scope_outside_this_rule"] == "no_additional_qualification_granted_prior_gates_remain",
        "THICKNESS_ROOT_SOURCE_OR_PRICE_BOUNDARY_CHANGED")
    base = admission.common_read.receipt()["base_binding"]
    common = table["common_base"]
    need(set(common) == {"release_id", "database_version", "common_base_identity_sha256", "manifest_ref", "index_ref"}
        and common["release_id"] == base["release_id"] and common["database_version"] == base["database_version"]
        and base["mode_id"] == table["mode"], "THICKNESS_ADMITTED_COMMON_BASE_CHANGED")
    namespace = base["namespace_relative_path"] + "/"

    def local_ref(ref):
        need(ref["relative_path"].startswith(namespace), "THICKNESS_OUTSIDE_ADMITTED_RELEASE_NAMESPACE")
        return {"path": ref["relative_path"][len(namespace):], **{key: ref[key] for key in ("bytes", "sha256")}}

    need(local_ref(common["manifest_ref"]) == base["manifest"]
        and local_ref(common["index_ref"]) == base["index"], "THICKNESS_MANIFEST_INDEX_BINDING_CHANGED")
    manifest = document(admission.common_read.read(common["manifest_ref"]))
    index = document(admission.common_read.read(common["index_ref"]))
    need(manifest["release_id"] == index["release_id"] == base["release_id"]
        and manifest["database_version"] == index["database_version"] == base["database_version"],
        "THICKNESS_COMMON_RELEASE_IDENTITY_DRIFT")
    registered = {(row["path"], row["bytes"], row["sha256"]) for row in manifest["files"]}

    def release_document(ref):
        local = local_ref(ref)
        need((local["path"], local["bytes"], local["sha256"]) in registered,
             "THICKNESS_SOURCE_NOT_IN_EXACT_MANIFEST")
        return document(admission.common_read.read(ref))

    facts_raw, observation_raw = admission.read(table["owner_facts_ref"]), admission.read(table["root_observation_ref"])
    facts, observation = document(facts_raw), document(observation_raw)
    need(facts["schema_version"] == "col-insulation-thickness-physical-env-eco-owner-facts/1.0"
        and observation["schema_version"] == "root-col-thickness-owner-facts-observation/1.0"
        and observation["status"] == "PASS_EXACT_EXISTING_COL_FACTS_4_SELECTED_160MM_APPLICATIONS_NO_VARIATION_PREDICATE"
        and _same_pin(observation["owner_receipt"], pin(facts_raw))
        and facts["request_scope"]["mode"] == table["mode"]
        and facts["request_scope"]["release_id"] == base["release_id"]
        and facts["request_scope"]["database_version"] == base["database_version"]
        and facts["formal_release"]["common_base_identity_sha256"] == common["common_base_identity_sha256"]
        and _same_pin(facts["formal_release"]["manifest_ref"], common["manifest_ref"])
        and _same_pin(facts["formal_release"]["index_ref"], common["index_ref"]),
        "THICKNESS_COL_ROOT_EXACT_FACT_JOIN_CHANGED")
    fact_rows = {row["member_record_id"]: (number, row) for number, row in enumerate(facts["material_facts"])}
    observations = {row["material_id"]: (number, row) for number, row in enumerate(observation["material_facts"])}
    need(set(fact_rows) == set(observations) == set(THICKNESS_SCOPE_MEMBERS), "THICKNESS_FINITE_FACT_MEMBERS_CHANGED")
    output = {}
    for member_id in THICKNESS_SCOPE_MEMBERS:
        row = table["entries"][member_id]
        need(set(row) == {"object_identity", "canonical_slot_id", "member_ref", "physical_subject_ref",
            "owner_review_ref", "profile_ref", "physical_thickness_pointer", "review_physical_subject_sha256_pointer",
            "selected_thickness_m_lexeme", "predicate_kind", "allowed_thickness_variants_or_range",
            "reviewed_thickness_variation_predicate", "evidenced_material_tolerance_m",
            "manufacturer_SKU_only_selected_thickness"}, "THICKNESS_CLOSED_ENTRY_REQUIRED")
        need(row["predicate_kind"] == "exact_reviewed_selected_application"
            and row["canonical_slot_id"] == table["canonical_slot_id"]
            and row["physical_thickness_pointer"] == "/physical_fields/Thickness (m)"
            and row["review_physical_subject_sha256_pointer"] == "/subjects/0/physical_specification/physical_subject_sha256"
            and all(row[key] is None for key in ("allowed_thickness_variants_or_range",
                "reviewed_thickness_variation_predicate", "evidenced_material_tolerance_m",
                "manufacturer_SKU_only_selected_thickness")), "THICKNESS_UNSUPPORTED_PREDICATE_OR_RANGE")
        index_rows = [item for item in index["members"] if item["object_identity"] == row["object_identity"]]
        need(len(index_rows) == 1 and index_rows[0]["canonical_slot_id"] == row["canonical_slot_id"]
            and index_rows[0]["member_ref"] == local_ref(row["member_ref"]), "THICKNESS_INDEX_MEMBER_JOIN_CHANGED")
        member = release_document(row["member_ref"])
        physical, review, profile = (release_document(row[key]) for key in
            ("physical_subject_ref", "owner_review_ref", "profile_ref"))
        need(member["object_identity"] == row["object_identity"] and member["object_identity"]["permanent_object_id"] == member_id
            and member["canonical_slot_id"] == row["canonical_slot_id"] and member["release_id"] == base["release_id"]
            and member["database_version"] == base["database_version"] and member["mode_id"] == table["mode"]
            and local_ref(row["owner_review_ref"]) in member["original_review_refs"]
            and local_ref(row["profile_ref"]) in member["original_profile_refs"], "THICKNESS_MEMBER_SOURCE_IDENTITY_CHANGED")
        thickness_bindings = [item for item in member["facets"]["physical"]["field_bindings"]
                              if item["field_id"] == "Thickness (m)"]
        need(len(thickness_bindings) == 1 and thickness_bindings[0]["value_ref"] == {
            "file": local_ref(row["physical_subject_ref"]), "json_pointer": row["physical_thickness_pointer"]},
            "THICKNESS_PHYSICAL_FIELD_SOURCE_BINDING_CHANGED")
        subject = review["subjects"][0]
        need(review["decision"] == "accepted" and review["mode_id"] == table["mode"]
            and subject["object_identity"] == row["object_identity"]
            and subject["canonical_slot_id"] == row["canonical_slot_id"]
            and subject["physical_specification"]["physical_subject_sha256"] == row["physical_subject_ref"]["sha256"],
            "THICKNESS_ORIGINAL_PHYSICAL_REVIEW_JOIN_CHANGED")
        number, fact = fact_rows[member_id]
        observation_number, observed = observations[member_id]
        selected = row["selected_thickness_m_lexeme"]
        need(type(selected) is str and selected == fact["declared_selected_application"]["thickness_m"]
            == observed["declared_thickness_m"]
            and Decimal(str(physical["physical_fields"]["Thickness (m)"])) == Decimal(selected)
            and Decimal(str(profile["quantity_basis"]["source_physical"]["value"]["Thickness (m)"])) == Decimal(selected)
            and fact["object_identity"] == row["object_identity"]
            and observed["physical_subject_sha256"] == fact["review_bound_physical_subject_sha256"] == row["physical_subject_ref"]["sha256"]
            and observed["owner_review_sha256"] == row["owner_review_ref"]["sha256"]
            and observed["manufacturer_only_160mm"] is None and observed["reviewed_180_or_200mm_predicate"] is None,
            "THICKNESS_SELECTED_SOURCE_FACT_DRIFT")
        for name in ("member_ref", "physical_subject_ref", "owner_review_ref", "profile_ref"):
            need(_same_pin(fact[name], row[name]), "THICKNESS_COL_DECLARED_SOURCE_PIN_CHANGED:" + name)
        refs = [source_reference(row["physical_subject_ref"], row["physical_thickness_pointer"]),
            source_reference(row["owner_review_ref"], row["review_physical_subject_sha256_pointer"]),
            source_reference(row["profile_ref"], "/quantity_basis/source_physical/value/Thickness (m)"),
            source_reference(boundary_ref, "/owner_thickness_applicability/entries/" + member_id),
            source_reference(table["owner_facts_ref"], "/material_facts/" + str(number)),
            source_reference(table["root_observation_ref"], "/material_facts/" + str(observation_number))]
        fixed = {"kind": "fixed", "unit": "m", "fixed_m_lexeme": selected,
            "basis": "reviewed_application", "source_refs": refs}
        output[member_id] = {"material_specification": {**copy.deepcopy(fixed),
            "condition_scope": "selected_physical_specification",
            "reason": "fixed selected reviewed application; manufacturer catalogue range unknown"},
            "environmental_applicability": {**copy.deepcopy(fixed), "condition_scope": "source_condition",
                "reason": "native m3 mapping supplies quantity only; no reviewed thickness variation predicate"}}
    return output
