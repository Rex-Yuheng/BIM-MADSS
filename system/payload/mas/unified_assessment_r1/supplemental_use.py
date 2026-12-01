"""Exact existing EXTF45 evidence carryforward into one actual native scope.

Original signed Source/profile/review bytes stay unchanged. The current Owner
binds the retained functional-use condition; installation cost is not transferred.
"""
import copy
import json

from .canonical_preparation import need, native_quantity
from .canonical_env_evaluator import digest


def bind_extf45(*, authority, packet, catalogue, read_selected):
    selected = authority.policy.get("canonical_extf45_carryforward")
    if selected is None:
        return None
    selection = json.loads(read_selected(authority, selected["selection_ref"]))
    need(selection.get("schema_version") == "mas-canonical-application-life-carryforward-selection/1.0" and
         selection.get("source_value") == {"nominal_years": 45, "reference": "335.314.25",
             "value_kind": "source_nominal_single_value_not_a_measured_product_lifetime", "measured_product_lifetime": False} and
         selection.get("installation_cost_transferred_to_insulation") is False and
         selection.get("may_fallback_to_50_years") is False, "EXACT_EXTF45_RETAINED_USE_SELECTION_REQUIRED")
    evidence = {}
    for key, original in selection["evidence"].items():
        ref = selected["evidence_refs"][key]
        need(all(ref.get(name) == original[name] for name in ("bytes", "sha256")),
             "EXTF45_RETAINED_ORIGINAL_EVIDENCE_PIN_CHANGED:" + key)
        evidence[key] = json.loads(read_selected(authority, ref))
    supplement = evidence["supplement"]["reviewed_application_scoped_RSL"]
    life = supplement["submitted_content"]["service_life_candidate"]
    need(life["source_numeric_value_years"] == 45 and life["reference"] == "335.314.25" and
         life["minimum_years"] is None and life["measured_actual_product_lifetime_years"] is None and
         supplement["review_id"] == "COL-EXTF-INSULATED-SUBSTRATE-RSL-AFFECTED-FINAL-REVIEW-20261010-R1" and
         type(supplement.get("signature_id")) is str and bool(supplement["signature_id"]),
         "ORIGINAL_EXTF45_SCOPED_SOURCE_REVIEW_MISMATCH")
    observation = packet["observation"]
    finishes = [row for row in observation["slot_bindings"] if row["canonical_slot_id"] == selection["canonical_slot_id"]]
    need(len(finishes) == 1, "CURRENT_EXTF45_NATIVE_SLOT_REQUIRED")
    finish = finishes[0]
    need(all(finish["library_identity"].get(key) == value for key, value in selection["canonical_identity"].items()),
         "EXTF45_EXACT_CANONICAL_IDENTITY_LINEAGE_REQUIRED")
    applicability = authority.policy.get("canonical_use_applicability", {}).get("EW-EXTF-001", {})
    required = selection["required_current_use"]
    need(applicability.get("functional_use") == required["function"] and
         applicability.get("qualified_Use_ref") == finish["qualified_Use_ref"] and
         applicability.get("imported_record_ref") == finish["imported_record_ref"],
         "CURRENT_EXTF45_FUNCTIONAL_USE_NOT_ADOPTED")
    insulations = [row for row in observation["slot_bindings"] if row["canonical_slot_id"] == required["adjacent_slot_id"]]
    need(len(insulations) == 1 and abs(insulations[0]["native_layer_index"] - finish["native_layer_index"]) == 1,
         "CURRENT_EXTF45_ACTUAL_INSULATION_ADJACENCY_REQUIRED")
    quantity = native_quantity(observation, finish)
    return {"source_life_years": 45, "source_reference": "335.314.25", "selection_ref": selected["selection_ref"],
        "retained_evidence_refs": copy.deepcopy(selected["evidence_refs"]), "original_source_life": copy.deepcopy(life),
        "original_review": {key: supplement[key] for key in ("review_id", "signature_id", "scientific_subject_sha256")},
        "retained_limits": copy.deepcopy(selection["retained_limits"]), "current_binding": {
            "document_unique_id": observation["document"]["unique_id"], "wall_unique_id": observation["wall"]["unique_id"],
            "material_unique_id": finish["material"]["unique_id"], "capture_sha256": digest(packet),
            "material_record_version": finish["imported_record_ref"]["record_version"],
            "qualified_quantity_reference": {"sha256": digest(quantity), "grain": quantity["grain"], "unit": "m3"}},
        "installation_cost_transferred_to_insulation": False, "new_review_or_signature_issued": False}
