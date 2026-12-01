"""Reuse exact retained selected-C meaning under current canonical Source facts."""
import copy
from decimal import Decimal
import hashlib
import json
from .migration_plan import exact_history_target


def need(value, code):
    if not value:
        raise ValueError(code)


def bind_current_C_coverage(authority, binding, *, profile):
    authority.replay()
    choices = authority.policy.get("canonical_C_coverage_carryforward", [])
    matches = [row for row in choices if row["imported_record_ref"] == binding["imported_record_ref"]]
    need(len(matches) == 1, "EXACT_CURRENT_C_COVERAGE_CARRYFORWARD_NOT_SELECTED")
    selected = matches[0]
    def read(ref):
        need(ref in authority.policy.get("source_files", []), "C_COVERAGE_ORIGINAL_SOURCE_NOT_HELD")
        raw = authority.sources.raw.get(ref["relative_path"])
        need(type(raw) is bytes and len(raw) == ref["bytes"] and hashlib.sha256(raw).hexdigest() == ref["sha256"],
             "C_COVERAGE_RETAINED_ORIGINAL_BYTES_CHANGED")
        return raw
    result = bind_C_coverage_facts(selected, binding, profile=profile, read=read)
    authority.replay()
    return result


def bind_C_coverage_facts(selected, binding, *, profile, read):
    """Pure exact-fact comparison; the public wrapper owns current authority."""
    need(all(binding["library_identity"].get(key) == value for key, value in selected["canonical_identity"].items())
         and profile["source_profile_id"] == binding["source_profile_id"], "C_COVERAGE_CURRENT_CANONICAL_IDENTITY_MISMATCH")
    history = read(selected["identity_history_ref"])
    need(exact_history_target(selected["legacy_identity"], history, selected["identity_history_ref"]["sha256"]) ==
         selected["canonical_identity"], "C_COVERAGE_EXACT_FORMAL_ID_MAPPING_MISMATCH")
    qualification = json.loads(read(selected["receiving_qualification_ref"]))
    acceptance = json.loads(read(selected["COL_mechanical_receipt_ref"]))
    source_ref = qualification["exact_reviewed_static_scope"]["record_ref"]
    need({key: value for key, value in source_ref.items() if key != "mode_id"} == binding["imported_record_ref"]
         and qualification["material_identity"] == acceptance["material_identity"] == selected["canonical_identity"]
         and acceptance.get("accepted") is True and acceptance["record_ref"] == source_ref
         and binding["source_profile_id"] in acceptance["covered_profile_ids"]
         and binding["qualified_Use_ref"]["use_id"] in acceptance["covered_use_ids"],
         "C_COVERAGE_CURRENT_EXACT_RECEIVING_REVIEW_PROFILE_USE_MISMATCH")
    original = json.loads(read(selected["legacy_profile_ref"]))
    old = original["identity"]
    need(selected["legacy_identity"] == {"mode_id": old["mode"], "authority_namespace_id": old["namespace"],
         "database_version": old["database_version"], "permanent_object_id": old["permanent_id"]},
         "C_COVERAGE_RETAINED_PROFILE_IDENTITY_CHANGED")
    coverage = original
    for token in selected["coverage_pointer"].split("/")[1:]:
        coverage = coverage[token]
    modules = original["common_ENV"]["selected_C_modules"]
    need(modules and len(set(modules)) == len(modules) and set(modules) <= {"C3", "C4"}
         and coverage["process_relationship"] in ("single", "distinct", "overlapping", "mutually_exclusive")
         and type(coverage.get("selection_reason")) is str and bool(coverage["selection_reason"]),
         "C_COVERAGE_EXPLICIT_SELECTED_PROCESS_MEANING_REQUIRED")
    rows = profile["bounded_ENV"]["reviewed_environment_fields"]
    fields = []
    for module in modules:
        choices = [row for row in rows if row.get("label") in (module + " native source factor",
            module + "_locked_precise native source factor") and row.get("value") not in (None, "-")]
        need(len(choices) == 1, "C_COVERAGE_UNIQUE_CURRENT_NATIVE_FIELD_REQUIRED")
        current = choices[0]
        original_factor = original["common_ENV"]["factors"][module]["selected_factor"]
        original_rows = [row["row"] for row in original["common_ENV"]["factors"][module]["source_rows"]
                         if row["index"] == original_factor["source_index"]]
        method = [row for row in rows if row.get("label") == "Method"]
        indicator = [row for row in rows if row.get("label") == "Indicator"]
        need(len(original_rows) == len(method) == len(indicator) == 1 and
             method[0]["value"] == original_rows[0]["Method or source A2 marker"] and
             indicator[0]["value"] == original_rows[0]["Indicator"], "C_COVERAGE_METHOD_OR_INDICATOR_CHANGED")
        need(original_factor["is_project_result"] is False and original_factor["contains_existing_application_mapping"] is False
             and original_factor["unit"] == "kgCO2eq/m3" and "kgCO2eq/m3" in str(current["original_display_format"])
             and Decimal(str(original_factor["value"])) == Decimal(str(current["value"])),
             "C_COVERAGE_NATIVE_FACTOR_OR_UNIT_CHANGED")
        flow = [row for row in rows if row.get("label") == "Declared reference flow"]
        old_flow = original_factor["reference_flow"]
        # The carried plaster fields differ only as "1 m3" / "1m3".
        # Both original literals stay in lineage; no quantity is converted.
        same_flow = len(flow) == 1 and (flow[0]["value"] == old_flow or
            (old_flow.startswith("1 m3 ") and flow[0]["value"] == "1m3 " + old_flow[len("1 m3 "):]))
        need(same_flow, "C_COVERAGE_REFERENCE_FLOW_CHANGED")
        fields.append({"module": module, "canonical_source_label": current["label"],
            "retained_factor_pointer": "/common_ENV/factors/" + module + "/selected_factor",
            "original_reference_flow_display": old_flow, "canonical_reference_flow_display": flow[0]["value"]})
    result = {"process_relationship": coverage["process_relationship"], "selection_reason": coverage["selection_reason"],
              "source_selection_ref": copy.deepcopy(selected["legacy_profile_ref"])}
    return {"selected_C_modules": copy.deepcopy(modules), "C_coverage": result,
        "retained_coverage_binding": {"profile_ref": copy.deepcopy(selected["legacy_profile_ref"]),
            "json_pointer": selected["coverage_pointer"], "source_field_lineage": fields,
            "current_receiving_ref": copy.deepcopy(selected["receiving_qualification_ref"]),
            "current_mechanical_receipt_ref": copy.deepcopy(selected["COL_mechanical_receipt_ref"])}}
