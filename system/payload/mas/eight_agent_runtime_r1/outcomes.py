"""Interpret original Owner facts without issuing acceptance or doing I/O.

Transport success, a pin, settlement and scientific eligibility are separate.
Only the injected original Owner verifies custody and returns these receipts.
This module never turns missing historical settlement into a successful call.
"""
from __future__ import annotations

import copy
from decimal import Decimal, InvalidOperation
import hashlib
import json


def operation_outcome(value):
    outcome = value.get("operation_outcome") if type(value) is dict else None
    return outcome if outcome in ("settled", "unknown") else "unrecorded"


def frozen_input_compatibility(frozen, current):
    """Compare scientific inputs; publication/read metadata is not an operand.

    This is an equality check after the existing owners qualify their views,
    never a permission to adopt a new capture or change immutable freeze bytes.
    """
    exact = ("mode_id", "case_id", "mode_session_id", "component_id", "instance_refs", "preparation_sha256",
             "snapshot", "scenario", "shared_replacement_schedule")
    changed = [name for name in exact if name not in frozen or name not in current or frozen[name] != current[name]]
    slot_names = ("canonical_slot_id", "current_slot_instance_id", "slot_instance_id", "role", "library_identity",
        "member_record_id", "native_material_unique_id", "native_layer_id", "native_layer_index", "project_quantity",
        "release_binding", "native_stored_release_binding")
    def slots(value):
        return [{name: row[name] for name in slot_names if name in row} for row in value.get("slots", [])]
    if slots(frozen) != slots(current) or not frozen.get("slots") or not current.get("slots"):
        changed.append("slots")
    for name, fields in (("project_context", ("context", "context_id")),
                         ("demo_context", ("context", "context_id", "context_revision_id", "revision"))):
        left, right = frozen.get(name), current.get(name)
        if type(left) is not dict or type(right) is not dict or (
                {key: left[key] for key in fields if key in left} != {key: right[key] for key in fields if key in right}):
            changed.append(name)
    return {"compatible": not changed, "changed_scientific_inputs": changed,
            "successor_freeze_required": bool(changed), "freeze_modified": False}


def owner_whole_display_reference(command, frozen, projected):
    """Reference an original Owner display value; never compute a whole result.

    The historical package's candidate bounds are deliberately not copied.
    Current qualified display bounds, when present, retain their own pool.
    """
    try:
        component = projected.get("existing_owner_component_display")
        if type(component) is not dict or component.get("current_values_complete") is not True:
            return None
        instance = command["instance_refs"]
        if len(instance) != 1:
            return None
        wall = instance[0]["instance_id"]
        rows = [row for row in frozen["collection"]["walls"] if row["wall_unique_id"] == wall]
        if len(rows) != 1:
            return None
        transport = rows[0]["transport"]
        raw = transport["owner_raw_utf8"].encode("utf-8")
        package_pin = {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
        owner = _document(raw)
        prepared = transport["preparation"]
        if (transport.get("owner_pin") != package_pin or projected.get("owner_result_pin") != package_pin or
                owner.get("fixture_only") is not False or owner.get("candidate_ranges", {}).get("component") != component or
                owner.get("preparation_sha256") != frozen["preparation_sha256"] or
                owner.get("capture_pin") != prepared["capture_pin"] or
                owner.get("snapshot_id") != frozen["snapshot"]["snapshot_id"] or
                owner.get("owner_scope") != prepared["owner_scope"] or
                owner.get("project_context_id") != prepared["project_context_id"] or
                any(command["freeze_ref"]["identity"].get(key) != prepared["owner_scope"].get(key)
                    for key in ("mode_id", "case_id", "mode_session_id")) or
                component.get("snapshot_id") != owner["snapshot_id"] or
                component.get("component_instance_id") != wall or projected.get("instance_id") != wall or
                component.get("component_id") != instance[0]["component_id"] or
                component.get("new_scientific_result_issued") is not False or
                component.get("partial_sum_performed") is not False or
                component.get("functional_comparability_admission") is not False or
                component.get("common_LCIA_equivalence_claim") is not False or
                not _number(component.get("V")) or component.get("value_lexeme") != component["V"]):
            return None
        scope = component.get("additive_scope") or {}
        required_roles = scope.get("required_slot_roles")
        current = component.get("result_references", {}).get("current")
        if (scope.get("snapshot_id") != owner["snapshot_id"] or
                scope.get("Module_D_netted") is not False or
                scope.get("basis") != "complete_four_slot_new_capture_display_aggregate_A1A3_B4_selected_C_excluding_D" or
                type(required_roles) is not list or set(required_roles) != {"CORE", "INSL", "INTF", "EXTF"} or
                type(current) is not dict or set(current) != set(required_roles) or
                component.get("required_slot_count") != 4 or len(component.get("required_slot_ids", [])) != 4):
            return None
        refs = [current[role] for role in required_roles]
        accepted = [slot["owner_results"]["ENV"].get("result_ref") for slot in projected["slot_results"]
                    if slot["owner_results"]["ENV"].get("status") == "available"]
        if (any(type(ref) is not dict or not ref for ref in refs) or
                not all(ref in accepted for ref in refs) or len({json.dumps(ref, sort_keys=True) for ref in refs}) != 4):
            return None
        envelope = projected.get("scoped_display_envelope") or {}
        view = envelope.get("component_view") or {}
        envelope_bound = (envelope.get("status") == "available" and envelope.get("representation_only") is True and
            envelope.get("scientific_comparability_granted") is False and envelope.get("new_result_issued") is False and
            envelope.get("owner_result_pin") == package_pin and envelope.get("capture_pin") == prepared["capture_pin"] and
            envelope.get("preparation_sha256") == frozen["preparation_sha256"] and
            envelope.get("snapshot_id") == owner["snapshot_id"] and
            envelope.get("wall_unique_id") == wall and view.get("V") == component["V"])
        if scope.get("status") != "complete":
            # A legacy full-package range may be incomplete after an evidenced
            # exclusion. Reuse only the complete qualified applicable display.
            views = envelope.get("slots") or {}
            if (scope.get("status") != "unavailable" or not envelope_bound or
                    view.get("status") != "available" or not all(_number(view.get(key)) for key in ("L", "H")) or
                    set(views) != set(required_roles) or not all(
                        views[role].get("status") == "available" and
                        views[role].get("current_result_ref") == current[role] and
                        views[role].get("Module_D_netted") is False for role in required_roles)):
                return None
        result = {"kind": "original_owner_whole_display", "representation_only": True,
            "scientific_whole_result": False, "new_scientific_result_issued": False,
            **package_pin, "owner_package_pin": package_pin, "json_pointer": "/candidate_ranges/component",
            "instance_refs": copy.deepcopy(instance), "freeze_ref": copy.deepcopy(command["freeze_ref"]),
            "owner_scope": copy.deepcopy(prepared["owner_scope"]), "preparation_sha256": frozen["preparation_sha256"],
            "snapshot_id": owner["snapshot_id"], "context_binding": copy.deepcopy(projected["context_binding"]),
            "required_contribution_refs": copy.deepcopy(refs), "value_lexeme": component["V"],
            "unit": component["unit"], "additive_scope": copy.deepcopy(scope),
            "claim_ceiling": "original_owner_four_slot_display_aggregate_not_generic_scientific_whole_or_comparison",
            "historical_candidate_bounds_used": False}
        if envelope_bound:
            envelope_raw = json.dumps(envelope, sort_keys=True, ensure_ascii=False, allow_nan=False, separators=(",", ":")).encode("utf-8")
            result["current_scoped_display"] = {"representation_only": True, "scientific_comparability_granted": False,
                "owner_package_pin": copy.deepcopy(package_pin), "candidate_pool_hash": envelope.get("candidate_pool_hash"),
                "envelope_sha256": hashlib.sha256(envelope_raw).hexdigest(), "component_view": copy.deepcopy(view)}
        return result
    except (ValueError, TypeError, KeyError, UnicodeError, OverflowError):
        return None


def _document(raw):
    def pairs(items):
        value = {}
        for name, item in items:
            if name in value:
                raise ValueError("OWNER_RECEIPT_DUPLICATE_JSON_KEY")
            value[name] = item
        return value

    def reject(value):
        raise ValueError("OWNER_RECEIPT_NONFINITE_JSON")

    value = json.loads(raw, object_pairs_hook=pairs, parse_constant=reject)
    if type(value) is not dict:
        raise ValueError("OWNER_RECEIPT_JSON_OBJECT_REQUIRED")
    json.dumps(value, allow_nan=False)
    return value


def _number(value):
    try:
        return type(value) is str and bool(value) and Decimal(value).is_finite()
    except InvalidOperation:
        return False


def _confirmed_eco_persistence(value):
    """Replay the exact Owner read DTO; do not accept a caller-shaped pin."""
    stored = value.get("persistence") or {}
    raw = stored.get("original_result_raw_utf8")
    if (stored.get("status") not in ("saved", "restored") or type(raw) is not str or
            stored.get("fixture_only") is not False or not raw):
        return False
    try:
        encoded = raw.encode("utf-8")
        original = _document(encoded)
        sha = hashlib.sha256(encoded).hexdigest()
        if (stored.get("stored_bytes") != len(encoded) or stored.get("result_sha256") != sha or
                stored.get("result_id") != sha or value.get("original_eco_result_pin") !=
                {"bytes": len(encoded), "sha256": sha}):
            return False
        fields = ("schema_version", "mode_id", "path_id", "wall_unique_id", "component_id", "owner_scope",
                  "capture_pin", "preparation_sha256", "current_design_result_sha256", "request_id", "eco",
                  "project_context_id", "base_binding", "owning_use", "fixture_only", "scientific_ready")
        if any(name not in original or value.get(name) != original[name] for name in fields):
            return False
        binding = stored.get("binding") or {}
        policy_ref = (original.get("owning_use") or {}).get("policy_ref")
        if (original.get("fixture_only") is not False or original.get("scientific_ready") is not False or
                original.get("schema_version") != "mas-current-design-eco-owner-return/0.1-source" or
                (original.get("owning_use") or {}).get("status") != "accepted_bounded_repeat_use" or
                (original.get("eco") or {}).get("current_project_binding_verified") is not True or
                stored.get("persistence_qualification_ref") != policy_ref or binding.get("policy_ref") != policy_ref or
                any(binding.get(name) != original[name] for name in
                    ("wall_unique_id", "component_id", "capture_pin", "preparation_sha256", "current_design_result_sha256"))):
            return False
        identity = stored.get("owner_store_identity") or {}
        if (identity.get("owner_scope") != original["owner_scope"] or
                identity.get("owner_scope", {}).get("component_id") != original["component_id"] or
                not all(identity.get(name) is not None for name in ("database_path", "device", "inode")) or
                type(stored.get("saved_record_sha256")) is not str or len(stored["saved_record_sha256"]) != 64):
            return False
        return True
    except (ValueError, KeyError, TypeError, UnicodeError, OverflowError):
        return False


def _scope_current(value, name):
    if value.get("stale") is not False or value.get("status") in ("unavailable", "invalid", "failed"):
        return False
    # A product contradiction differs from an installation-service price
    # application gap. The latter does not invalidate independent ENV or every
    # other cost scope computed by the original owning method.
    overlay = value.get("material_thickness_applicability") or {}
    for row in overlay.get("slots", []):
        decision = row.get("decision") or {}
        if (decision.get("material_specification") or {}).get("status") in ("mismatch", "evidence_missing", "unknown"):
            return False
    qualification = value.get("current_design_qualification") or {}
    if name in ("initial_installation", "maintenance") and (
            "installed_cost_eligible" in qualification.get("eligibility", {}) and
            qualification["eligibility"]["installed_cost_eligible"] is not True):
        return False
    return True


def eco_acceptance(value):
    """Per-scope interpretation of a verified original ECO Owner response.

An explicit settled operation still has no accepted amount without the saved
original bytes. Missing metadata is unrecorded, including historical pins.
"""
    outcome = operation_outcome(value)
    confirmed = _confirmed_eco_persistence(value)
    eligible = outcome == "settled" and confirmed
    scopes, refs = [], []
    eco = value.get("eco") or {}
    result_pin = value.get("original_eco_result_pin") or {}
    for name, scope in eco.get("scope_results", {}).items():
        if type(scope) is not dict:
            continue
        current = _scope_current(value, name)
        calculated = scope.get("calculated") is True and scope.get("status") == "calculated"
        accepted = eligible and current and calculated and _number(scope.get("value_lexeme"))
        reason = (None if accepted else "OPERATION_SETTLEMENT_UNRECORDED" if outcome == "unrecorded" else
                  "ORIGINAL_OPERATION_OUTCOME_UNKNOWN" if outcome == "unknown" else
                  "ORIGINAL_OWNER_PERSISTENCE_NOT_CONFIRMED" if not confirmed else
                  "CURRENT_SCOPE_NOT_ELIGIBLE" if not current else
                  scope.get("reason") or "SCOPED_OWNER_RESULT_UNAVAILABLE")
        row = {"scope_name": name, "indicator": "ECO", "status": "accepted" if accepted else "unrecorded"
               if outcome == "unrecorded" else "not_accepted", "reason": reason,
               "owner_result_status": scope.get("status"), "unit": scope.get("unit", "EUR"),
               "included_in_core_objective": scope.get("included_in_core_objective"),
               "persistence_status": (value.get("persistence") or {}).get("status", "unrecorded")}
        if accepted:
            ref = {"kind": "original_ECO_scoped_result", **copy.deepcopy(result_pin),
                "result_id": (value.get("persistence") or {})["result_id"],
                "mode_id": value["mode_id"], "wall_unique_id": value["wall_unique_id"],
                "scope_name": name, "indicator": "ECO", "json_pointer": "/eco/scope_results/" + name + "/value_lexeme"}
            row["result_ref"] = copy.deepcopy(ref)
            refs.append(ref)
            row["npv_status"] = ("accepted" if scope.get("npv_status") == "calculated" and
                                 _number(scope.get("npv_value_lexeme")) else "unavailable")
        scopes.append(row)
    return {"status": "accepted" if refs else "unrecorded" if outcome == "unrecorded" else "not_accepted",
            "operation_outcome": outcome, "persistence_confirmed": confirmed,
            "scopes": scopes, "accepted_result_refs": refs}


def eco_tool_outcome(value, *, owner_http_status=None, saved_native_binding=None):
    """Same receipt interpretation for invoke, reconciliation and reuse."""
    acceptance = eco_acceptance(value)
    historical_refs = []
    result_pin = value.get("original_eco_result_pin")
    if type(result_pin) is dict:
        historical_refs = [{"kind": "original_ECO_owner_result", **copy.deepcopy(result_pin)}]
    missing = [{"field": "ECO." + row["scope_name"], "scope_name": row["scope_name"],
                "reason": row["reason"], "required_role": "economic_assessment"}
               for row in acceptance["scopes"] if row["status"] != "accepted"]
    nonadditive = (value.get("cost_representation") or {}).get("combined_status") == "unavailable_overlap_unknown"
    if (value.get("eco") or {}).get("ECO_NPV_value") is None or nonadditive:
        missing.append({"field": "ECO.complete_lifecycle_cost", "reason":
            "INSTALLATION_ACCESS_INCLUSION_NOT_QUALIFIED" if nonadditive else
            (value.get("eco") or {}).get("ECO_NPV_reason") or "COMPLETE_LCC_REQUIRES_ALL_OWNING_SCOPE_INPUTS"})
    return {"result_status": "partial" if acceptance["accepted_result_refs"] else "unavailable",
        "result_refs": historical_refs, "accepted_result_refs": copy.deepcopy(acceptance["accepted_result_refs"]),
        "eligibility": {"status": "eligible" if acceptance["accepted_result_refs"] else "unknown",
            "scopes": copy.deepcopy(acceptance["scopes"])},
        "whole_result_refs": [], "result_acceptance": acceptance,
        "operation_outcome": operation_outcome(value), "owner_receipt": copy.deepcopy(value),
        "persistence": copy.deepcopy(value.get("persistence", {"status": "unrecorded"})),
        "side_effects": copy.deepcopy((value.get("eco") or {}).get("effects", {})),
        "saved_native_binding": copy.deepcopy(saved_native_binding or value.get("saved_native_binding")),
        "missing_fields": missing, "reason": value.get("reason"), "owner_http_status": owner_http_status}
