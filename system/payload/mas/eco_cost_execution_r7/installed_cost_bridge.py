"""Pure initial-installed-cost records for the fixed original ECO owner.

The private entry accepts only owner-resolved records, after the owner has
checked its registered current freeze, admitted exact material sources and
signed use. It does no I/O and creates no qualification, review or admission.
The owner must write and re-read the returned exact bytes under its fixed
parameter directory before giving their pins to the existing R2 consumer.

The public Source fixture entry cannot return a production installed basis.
No installation price, quantity, tax basis, price year or rate is defaulted.
"""
from __future__ import annotations

import copy
from fractions import Fraction
import hashlib
from typing import Any

import eco_maintenance_preparation as preparation
from eco_service_intake_candidate.file_custody import relative
from eco_service_owner_r7.authority import REGISTRATION_ID
from . import calculations as calc


SCHEMA_VERSION = "mas-eco-initial-installed-parameter-bridge/0.1-source"
_CONTEXT_FIELDS = ("project_id", "snapshot_id", "scope_id", "assessment_context_sha256", "price_date_or_year")
_COVERAGE_FIELDS = ("cost_service_id", "coverage_scope_ids", "operation", "event_year", "included_scopes", "unknown_scopes")
_NON_INITIAL = {"demolition", "removal", "disposal", "replacement", "repair", "maintenance"}
_PRICE_CONTEXT_ROLE = "assessment_scenario_context_only"
_ORIGINAL_PRICE_BASIS = {"price_date_or_year_role": _PRICE_CONTEXT_ROLE,
    "source_price_basis": "original_net_Mittel_no_index_update",
    "source_price_index_update_applied": False, "scenario_year_source_price_claim": False}
_LEGACY_POINTER_KEYS = {"native_unit", "amount", "included_scopes", "permitted_use"}
_INLINE_FACTS_POINTERS = {"native_unit": "/facts/native_unit", "amount": "/facts/amount_lexeme",
    "included_scopes": "/facts/included_scopes", "permitted_use": "/facts/permitted_use",
    "source_price_context": "/facts/price_date_or_year"}


def _pointer(value, pointer):
    calc.need(type(pointer) is str and pointer.startswith("/"), "EXACT_ORIGINAL_FIELD_POINTER_REQUIRED")
    result = value
    try:
        for token in pointer[1:].split("/"):
            token = token.replace("~1", "/").replace("~0", "~")
            result = result[int(token)] if type(result) is list else result[token]
    except (KeyError, IndexError, TypeError, ValueError) as error:
        raise calc.CostInputError("EXACT_ORIGINAL_FIELD_POINTER_NOT_FOUND") from error
    return result


def _pin(value):
    calc.need(preparation._pin_valid(value), "EXACT_ORIGINAL_EVIDENCE_PIN_REQUIRED")
    relative(value["relative_path"])
    return {key: copy.deepcopy(value[key]) for key in ("relative_path", "bytes", "sha256")}


def _context(value):
    calc.need(type(value) is dict and all(calc.text(value.get(key)) for key in _CONTEXT_FIELDS),
              "EXACT_CURRENT_PROJECT_CONTEXT_REQUIRED")
    result = {key: value[key] for key in _CONTEXT_FIELDS}
    calc.need(not preparation._identity_problems(result, result, "installed_cost_basis"),
              "EXACT_CURRENT_PROJECT_CONTEXT_REQUIRED")
    return result


def _record(source_records, pin, *, fixture, accepted_root_rate_source=False):
    pin = _pin(pin)
    calc.need(type(source_records) is dict and pin["relative_path"] in source_records,
              "OWNER_HELD_ORIGINAL_RECORD_REQUIRED")
    record = source_records[pin["relative_path"]]
    root_rate_record = (accepted_root_rate_source and not fixture and type(record) is dict and
        "fixture_only" not in record and
        record.get("schema_version") == "structure-exact-eco-service-registration/1.0" and
        record.get("registration_id") == REGISTRATION_ID and
        record.get("issued_by") == {"role": "structure_control", "thread_id": "01a1231f-0068-7a00-b17e-4a00e7dd78ff"})
    calc.need(type(record) is dict and (record.get("fixture_only") is fixture or root_rate_record),
              "INITIAL_COST_FIXTURE_PROMOTION_FORBIDDEN")
    return record


def _unique_pins(pins):
    result, found = [], {}
    for value in pins:
        value = _pin(value)
        previous = found.get(value["relative_path"])
        calc.need(previous is None or previous == value, "ORIGINAL_EVIDENCE_PATH_PIN_CONFLICT")
        if previous is None:
            found[value["relative_path"]] = value
            result.append(value)
    return result


def _source_year_status(source_context):
    """Describe original metadata without supplying a source year or index."""
    value = source_context.get("price_date_or_year")
    unknown = value is None
    if type(value) is str:
        calc.need(calc.text(value), "ORIGINAL_SOURCE_PRICE_YEAR_METADATA_INVALID")
        unknown = value.strip().lower() in {"unknown", "not_declared", "unavailable"}
    elif type(value) is int:
        calc.need(1 <= value <= 9999, "ORIGINAL_SOURCE_PRICE_YEAR_METADATA_INVALID")
    elif type(value) is dict:
        calc.need(value.get("status") in {"unknown", "not_declared", "unavailable"} and
                  all(value.get(key) is None for key in ("value", "value_lexeme", "year")),
                  "ORIGINAL_SOURCE_PRICE_YEAR_METADATA_INVALID")
        unknown = True
    else:
        calc.need(value is None, "ORIGINAL_SOURCE_PRICE_YEAR_METADATA_INVALID")
    return ("unknown", "SOURCE_PRICE_YEAR_NOT_DECLARED") if unknown else ("known", None)


def _original_mittel_projection(original, pointers, member, *, fixture):
    """A projected field is accepted only in the exact owner-qualified family."""
    if pointers["amount"].rsplit("/", 1)[-1].replace("~1", "/").replace("~0", "~") == "Mittel":
        calc.need(set(pointers) == _LEGACY_POINTER_KEYS, "EXACT_MEMBER_FIELD_POINTERS_REQUIRED")
        return False
    calc.need(original.get("schema_version") == "col-material-mode-installed-service-cost-facts/1.0-source-candidate",
              "SIRADOS_INSTALLED_C0_REQUIRES_MITTEL")
    facts, release = original.get("facts", {}), original.get("release_binding", {})
    calc.need(original.get("schema_version") == "col-material-mode-installed-service-cost-facts/1.0-source-candidate" and
              original.get("family") == "material_mode_installed_service_cost_facts" and
              original.get("mode_id") == "material_mode" and original.get("workflow_path") == "path_b" and
              original.get("member_record_id") == member.get("member_record_id") and
              pointers == original.get("source_field_pointers") == _INLINE_FACTS_POINTERS and
              facts.get("source_type") == "SIRADOS" and facts.get("amount_field") == "Mittel" and
              facts.get("amount_origin") == "original_full_installed_service_Mittel_no_EP_reconstruction" and
              facts.get("native_unit") == "m2" and facts.get("currency") == "EUR" and
              facts.get("tax_basis") == "net_excluding_MwSt" and
              original.get("runtime_external_dossier_dereference_allowed") is False and
              original.get("raw_whole_record_transfer_to_MAS") is False,
              "EXACT_INLINE_ORIGINAL_MITTEL_PROJECTION_REQUIRED")
    commit = release.get("producer_commit")
    calc.need(fixture or (release.get("state") == "issued" and
              release.get("release_id") == member.get("release_id") and
              type(commit) is str and len(commit) == 40 and all(char in "0123456789abcdef" for char in commit) and
              commit == member.get("producer_commit")), "UNISSUED_INLINE_COST_FACTS_NOT_CONSUMABLE")
    return True


def _encode_records(records):
    raw = {path: calc.canonical(record) for path, record in records.items()}
    pins = {path: {"relative_path": path, "bytes": len(value),
                   "sha256": hashlib.sha256(value).hexdigest()} for path, value in raw.items()}
    return raw, pins


def _effects(*, fixture, count, math_ran):
    return {"ECO_called": math_ran and not fixture, "fixture_arithmetic_ran": math_ran and fixture,
            "ordinary_parameter_file_writes": 0, "parameter_file_write_plan_count": count,
            "Store_constructor_calls": 0, "Store_called": False, "Store_written": False,
            "ENV_called": False, "Host_called": False, "Start_B_started": False,
            "formal_search_enabled": False, "LLM_called": False,
            "authority_activated": False, "release_admitted": False, "new_signature_created": False}


def _build(*, context, source_binding, selected_slots, quantity_binding, source_records,
           discount_context, fixture, trace):
    context = _context(context)
    calc.need(type(source_binding) is dict and source_binding.get("fixture_only") is fixture,
              "INITIAL_COST_FIXTURE_PROMOTION_FORBIDDEN")
    for key in _CONTEXT_FIELDS:
        calc.need(source_binding.get(key) == context[key], "INITIAL_COST_SOURCE_BINDING_CONTEXT_MISMATCH")
    calc.need(calc.text(source_binding.get("basis_id")) and calc.text(source_binding.get("assessment_grain")),
              "INITIAL_INSTALLED_COST_IDENTITY_AND_GRAIN_REQUIRED")
    # This is an owner-chosen relative write destination, never a public caller
    # path. The fixed owner also enforces its registered parameter directory.
    prefix = str(relative(source_binding.get("record_prefix")))
    binding_ref = _pin(source_binding.get("source_binding_ref"))
    review_ref = _pin(source_binding.get("reviewed_basis_ref"))
    quantity_ref = _pin(source_binding.get("quantity_binding_ref"))
    freeze_ref = _pin(source_binding.get("current_freeze_ref"))
    original_quantity = _record(source_records, quantity_ref, fixture=fixture)
    calc.need(type(quantity_binding) is dict and original_quantity == quantity_binding,
              "EXACT_HELD_QUANTITY_BINDING_REQUIRED")
    calc.need(type(selected_slots) is list and len(selected_slots) == 4,
              "EXACT_CURRENT_FOUR_SELECTED_MATERIAL_SLOTS_REQUIRED")
    selected = {}
    for slot in selected_slots:
        calc.need(type(slot) is dict and slot.get("role") in calc.SLOTS and slot["role"] not in selected,
                  "EXACT_CURRENT_FOUR_SELECTED_MATERIAL_SLOTS_REQUIRED")
        identity = slot.get("material_identity")
        calc.need(type(identity) is dict and identity.get("document_id") == context["project_id"] and
                  identity.get("element_id") == context["scope_id"] and
                  all(calc.text(identity.get(key)) for key in ("material_id", "material_version_guid", "permanent_material_id")),
                  "CURRENT_SELECTED_MATERIAL_IDENTITY_AND_VERSION_REQUIRED")
        selected[slot["role"]] = slot
    lines_in = source_binding.get("lines")
    calc.need(type(lines_in) is list and len(lines_in) == 4, "FOUR_ORIGINAL_INITIAL_INSTALLED_SERVICES_REQUIRED")
    by_slot = {}
    for line in lines_in:
        calc.need(type(line) is dict and line.get("slot_id") in selected and line["slot_id"] not in by_slot,
                  "INITIAL_INSTALLED_SLOT_DUPLICATE_OR_MISSING")
        by_slot[line["slot_id"]] = line
    records, lines, source_pins = {}, [], [binding_ref, review_ref, quantity_ref, freeze_ref]
    crossbinding = source_binding.get("quantity_crossbinding_ref")
    if quantity_binding.get("snapshot_id") != context["snapshot_id"]:
        calc.need(crossbinding is not None, "CURRENT_QUANTITY_CROSSBINDING_REFERENCE_REQUIRED")
    if crossbinding is not None:
        source_pins.append(_pin(crossbinding))
    for slot_id in calc.SLOTS:
        supplied, slot = by_slot[slot_id], selected[slot_id]
        calc.need(supplied.get("material_identity") == slot["material_identity"],
                  "INITIAL_INSTALLED_CURRENT_SELECTED_MATERIAL_IDENTITY_MISMATCH")
        source_pin = _pin(supplied.get("source_pin"))
        original = _record(source_records, source_pin, fixture=fixture)
        member = supplied.get("source_member_ref")
        calc.need(type(member) is dict and member.get("member_sha256") == source_pin["sha256"],
                  "EXACT_INSTALLED_MEMBER_ORIGINAL_HASH_REQUIRED")
        pointers = supplied.get("source_field_pointers")
        calc.need(type(pointers) is dict and set(pointers) in (_LEGACY_POINTER_KEYS, set(_INLINE_FACTS_POINTERS)),
                  "EXACT_MEMBER_FIELD_POINTERS_REQUIRED")
        inline_facts = _original_mittel_projection(original, pointers, member, fixture=fixture)
        native_unit = _pointer(original, pointers["native_unit"])
        amount_lexeme = _pointer(original, pointers["amount"])
        included = _pointer(original, pointers["included_scopes"])
        permitted = _pointer(original, pointers["permitted_use"])
        calc.need(native_unit in ("m2", "m3"),
                  "ORIGINAL_INSTALLED_NATIVE_BILLING_UNIT_REQUIRED")
        calc.need(type(included) is list and bool(included) and all(calc.text(item) for item in included) and
                  not _NON_INITIAL.intersection(included), "NON_INSTALLATION_SERVICE_NOT_ELIGIBLE_FOR_MAINTENANCE_C0")
        calc.need(type(permitted) is list and bool(permitted) and all(calc.text(item) for item in permitted),
                  "ORIGINAL_INSTALLED_SERVICE_PERMITTED_USE_REQUIRED")
        price_context = supplied.get("source_price_context")
        calc.need(type(price_context) is dict and price_context.get("currency") == "EUR" and
                  (price_context.get("net_or_gross") == "net" or price_context.get("tax_basis") == "net_excluding_MwSt") and
                  ("net_or_gross" not in price_context or price_context["net_or_gross"] == "net") and
                  ("tax_basis" not in price_context or price_context["tax_basis"] == "net_excluding_MwSt"),
                  "ORIGINAL_NET_PRICE_AND_CURRENCY_BINDING_REQUIRED")
        source_year_status, source_year_reason = _source_year_status(price_context)
        if inline_facts:
            calc.need(_pointer(original, pointers["source_price_context"]) == price_context.get("price_date_or_year"),
                      "ORIGINAL_PRICE_CONTEXT_LITERAL_MISMATCH")
        # Optional original metadata pointers are replayed when the admitted
        # source exposes them. Otherwise the fixed owner authenticates these
        # declarations in the registered immutable C0 source binding.
        metadata_pointers = supplied.get("price_context_field_pointers")
        if metadata_pointers is not None:
            calc.need(type(metadata_pointers) is dict and set(metadata_pointers) == set(price_context),
                      "EXACT_PRICE_CONTEXT_POINTER_SET_REQUIRED")
            for key, pointer in metadata_pointers.items():
                calc.need(_pointer(original, pointer) == price_context[key], "ORIGINAL_PRICE_CONTEXT_LITERAL_MISMATCH")
        quantity = _pointer(quantity_binding, supplied.get("quantity_pointer"))
        calc.need(type(quantity) is dict and set(quantity) == {"value_lexeme", "unit"} and quantity["unit"] == native_unit,
                  "INSTALLED_COST_NATIVE_QUANTITY_UNIT_MISMATCH")
        source_parameter = "native_area" if native_unit == "m2" else "native_volume"
        frozen_native = slot.get("effective_parameters", {}).get(source_parameter, {})
        si = frozen_native.get("si", {})
        calc.need(frozen_native.get("status") == "available" and
                  quantity == {"value_lexeme": si.get("lexeme"), "unit": si.get("unit")},
                  "CURRENT_FROZEN_NATIVE_BILLING_QUANTITY_LITERAL_MISMATCH")
        measurement_path = prefix + "/" + slot_id + "_native_quantity.json"
        records[measurement_path] = {"schema_version": SCHEMA_VERSION, **context, "fixture_only": fixture,
            "slot_id": slot_id, "material_identity": copy.deepcopy(slot["material_identity"]),
            "quantity": copy.deepcopy(quantity), "quantity_grain": "wall_material_aggregate",
            "original_quantity_binding_ref": quantity_ref, "original_quantity_pointer": supplied["quantity_pointer"],
            "current_freeze_ref": freeze_ref, "current_native_parameter": source_parameter,
            "original_native_observation": copy.deepcopy(frozen_native),
            "quantity_crossbinding_ref": copy.deepcopy(crossbinding), "qualification_created": False}
        _, measurement_pins = _encode_records({measurement_path: records[measurement_path]})
        native = {**copy.deepcopy(quantity), "measurement_ref": measurement_pins[measurement_path],
                  "quantity_source_pointer": "/quantity"}
        unknown = supplied.get("unknown_scopes")
        calc.need(type(unknown) is list and all(calc.text(item) for item in unknown),
                  "EXPLICIT_INSTALLED_SERVICE_UNKNOWN_SCOPE_LEDGER_REQUIRED")
        if inline_facts:
            calc.need(original["facts"].get("unknown_scopes") == unknown, "ORIGINAL_INSTALLED_UNKNOWN_SCOPES_MISMATCH")
        price = calc.decimal(amount_lexeme, "ORIGINAL_MITTEL_LEXEME_REQUIRED")
        native_amount = calc.decimal(quantity["value_lexeme"], "NATIVE_QUANTITY_LEXEME_REQUIRED")
        if trace is not None:
            trace["C0_arithmetic_ran"] = True
        amount = price * native_amount
        line = {"slot_id": slot_id, "material_identity": copy.deepcopy(slot["material_identity"]),
            "cost_service_id": supplied.get("cost_service_id"), "operation": "initial_installation", "event_year": 0,
            "amount_lexeme": calc.lexeme(amount),
            "native_quantity": native, "source_native_unit": native_unit, "source_amount_field": "Mittel",
            "source_price_lexeme": amount_lexeme,
            # The legacy common field binds the assessment scenario in R2; it
            # is not a declaration that the original price belongs to that year.
            "price_date_or_year": context["price_date_or_year"], **_ORIGINAL_PRICE_BASIS,
            "source_price_context": copy.deepcopy(price_context),
            "source_price_date_or_year": copy.deepcopy(price_context.get("price_date_or_year")),
            "source_price_year_status": source_year_status, "source_price_year_reason": source_year_reason,
            "price_context_field_pointers": copy.deepcopy(metadata_pointers),
            "source_member_ref": copy.deepcopy(member), "coverage_scope_ids": copy.deepcopy(supplied.get("coverage_scope_ids")),
            "included_scopes": copy.deepcopy(included), "unknown_scopes": copy.deepcopy(unknown),
            "source_pins": [source_pin], "source_permitted_use": copy.deepcopy(permitted),
            "source_field_pointers": copy.deepcopy(pointers),
            "access_cost_handling": "original_Mittel_preserved_no_additional_access_line_in_C0"}
        lines.append(line)
        source_pins.append(source_pin)
    source_pins = _unique_pins(source_pins)
    total = calc.lexeme(sum((calc.decimal(line["amount_lexeme"]) for line in lines), Fraction(0)))
    coverage_path, result_path = prefix + "/installed_coverage.json", prefix + "/installed_cost_result.json"
    records[coverage_path] = {"schema_version": SCHEMA_VERSION, **context, "fixture_only": fixture,
        "source_kind": "deterministic_nonoverlapping_initial_installed_service_coverage",
        "cost_service_coverages": [{key: copy.deepcopy(line[key]) for key in _COVERAGE_FIELDS} for line in lines],
        "source_refs": copy.deepcopy(source_pins), "review_decision_created": False, "qualification_created": False}
    records[result_path] = {"schema_version": SCHEMA_VERSION, **context, "fixture_only": fixture,
        "source_kind": "owning_ECO_initial_installed_parameter_arithmetic", "amount_lexeme": total,
        "currency": "EUR", "cost_lines": copy.deepcopy(lines), "source_refs": copy.deepcopy(source_pins),
        "formula": "sum(original_net_Mittel_per_source_native_unit * current_frozen_native_quantity)",
        "additional_access_lines": 0, "rounding_applied": False, **_ORIGINAL_PRICE_BASIS,
        "Store_persistence": False, "review_decision_created": False, "qualification_created": False}
    raw, pins = _encode_records(records)
    basis = {**context, "fixture_only": fixture, "basis_id": source_binding["basis_id"], "basis_source": "SIRADOS", "amount_lexeme": total,
        **_ORIGINAL_PRICE_BASIS,
        "currency": "EUR", "net_or_gross": "net", "material_only_or_installed": "installed",
        "assessment_grain": source_binding["assessment_grain"], "reviewed_basis_ref": review_ref,
        "initial_cost_result_ref": pins[result_path], "coverage_receipt_ref": pins[coverage_path],
        "amount_source_pointer": "/amount_lexeme", "coverage_source_pointer": "/cost_service_coverages",
        "cost_lines": lines}
    problems = preparation._basis_problems(basis, context) + preparation._basis_missing(basis)
    calc.need(not problems, problems[0]["reason"] if problems else "INITIAL_INSTALLED_COST_BASIS_INVALID")
    # A missing or invalid maintenance context affects its consumer only.
    # This pure C0 bridge neither selects a rate nor makes C0 depend on one.
    return {"schema_version": SCHEMA_VERSION, "fixture_only": fixture,
        "context": context, "installed_cost_basis": basis,
        "installed_cost_evidence": {"basis_sha256": calc.digest(basis), "original_owner_evidence_ref": pins[result_path]},
        "discount_context": copy.deepcopy(discount_context), "cost_discount_context": None,
        "source_refs": source_pins, "evidence_records": records, "evidence_record_bytes": raw,
        "pending_parameter_file_pins": list(pins.values()), "parameter_evidence_written_and_replayed": False,
        "requires_original_owner_qualification": True, "qualification_created": False,
        "effects": _effects(fixture=fixture, count=len(records), math_ran=True)}


def _build_installed_cost_bundle(*, context: dict, source_binding: dict, selected_slots: list,
        quantity_binding: dict, source_records: dict, discount_context: dict | None = None,
        _trace: dict | None = None) -> dict[str, Any]:
    """Fixed-owner-only pure engine; a returned dict is not a qualification.

    source_records must be the JSON objects decoded from the owner's retained,
    original-byte-verified admitted records. The owner supplies no raw public
    prices, fixture promotion, arbitrary write root or caller grant to this API.
    """
    return _build(context=context, source_binding=source_binding, selected_slots=selected_slots,
        quantity_binding=quantity_binding, source_records=source_records,
        discount_context=discount_context, fixture=False, trace=_trace)


def build_installed_cost_source_fixture(*, context: dict, source_binding: dict, selected_slots: list,
        quantity_binding: dict, source_records: dict, discount_context: dict | None = None) -> dict[str, Any]:
    """Synthetic arithmetic only; production fields remain unavailable."""
    result = _build(context=context, source_binding=source_binding, selected_slots=selected_slots,
        quantity_binding=quantity_binding, source_records=source_records,
        discount_context=discount_context, fixture=True, trace=None)
    return {"schema_version": SCHEMA_VERSION, "fixture_only": True,
        "status": "source_fixture_calculated_not_project_cost_or_qualification",
        "installed_cost_basis": None, "installed_cost_evidence": None, "discount_context": None,
        "cost_discount_context": None, "fixture_bundle": result, "effects": result["effects"],
        "scientific_ready": False, "project_result_emitted": False}


def _build_rate(*, context, rate_binding, source_records, record_prefix, fixture):
    """Wrap an already signed, owner-verified rate at the current context."""
    context = _context(context)
    calc.need(type(rate_binding) is dict and rate_binding.get("fixture_only") is fixture,
              "MAINTENANCE_RATE_FIXTURE_PROMOTION_FORBIDDEN")
    source_ref = _pin(rate_binding.get("rate_source_ref"))
    review_ref = _pin(rate_binding.get("review_receipt_ref"))
    original = _record(source_records, source_ref, fixture=fixture, accepted_root_rate_source=True)
    source_pointer = rate_binding.get("rate_source_pointer")
    rate = _pointer(original, source_pointer)
    calc._rate(rate)  # Validate the original lexeme; never select or round it.
    calc.need(calc.text(rate_binding.get("context_id")) and rate_binding.get("rate_kind") == "real" and
              type(rate_binding.get("study_period_years")) is int and rate_binding["study_period_years"] == 50 and
              rate_binding.get("permitted_use") == ["maintenance_sensitivity"],
              "EXACT_SIGNED_MAINTENANCE_ONLY_REAL_50_YEAR_RATE_BINDING_REQUIRED")
    # The current owner has authenticated the signed use/period and its original
    # field bindings. Recheck available original scope pointers, without assuming
    # a source receipt has the project's five context fields.
    use_pointers = rate_binding.get("scope_field_pointers")
    if use_pointers is not None:
        calc.need(type(use_pointers) is dict and set(use_pointers) == {"rate_kind", "study_period_years", "permitted_use"},
                  "EXACT_SIGNED_RATE_SCOPE_POINTERS_REQUIRED")
        for key, pointer in use_pointers.items():
            calc.need(_pointer(original, pointer) == rate_binding[key], "SIGNED_RATE_SCOPE_LITERAL_MISMATCH")
    path = str(relative(record_prefix)) + "/maintenance_rate_context.json"
    record = {"schema_version": SCHEMA_VERSION, **context, "fixture_only": fixture,
        "source_kind": "current_project_context_projection_of_exact_signed_maintenance_rate",
        "context_id": rate_binding["context_id"], "real_discount_rate_lexeme": rate,
        "rate_kind": "real", "study_period_years": 50, "permitted_use": ["maintenance_sensitivity"],
        "rate_source_ref": source_ref, "rate_source_pointer": source_pointer,
        "review_receipt_ref": review_ref, "source_refs": _unique_pins([source_ref, review_ref]),
        "new_rate_selected": False, "review_decision_created": False, "qualification_created": False}
    records = {path: record}
    raw, pins = _encode_records(records)
    rate_context = {**context, "fixture_only": fixture, "context_id": rate_binding["context_id"], "real_discount_rate_lexeme": rate,
        "rate_kind": "real", "study_period_years": 50, "permitted_use": ["maintenance_sensitivity"],
        "context_pin": pins[path], "review_receipt_ref": review_ref,
        "rate_source_pointer": "/real_discount_rate_lexeme",
        "original_signed_rate_pointer": source_pointer}
    problems = preparation._rate_problems(rate_context, context) + preparation._rate_missing(rate_context)
    calc.need(not problems, problems[0]["reason"] if problems else "EXACT_PROJECT_MAINTENANCE_RATE_REQUIRED")
    return {"schema_version": SCHEMA_VERSION, "fixture_only": fixture, "context": context,
        "discount_context": rate_context, "cost_discount_context": None,
        "source_refs": record["source_refs"], "evidence_records": records, "evidence_record_bytes": raw,
        "pending_parameter_file_pins": list(pins.values()), "parameter_evidence_written_and_replayed": False,
        "requires_original_owner_qualification": True, "qualification_created": False,
        "effects": _effects(fixture=fixture, count=1, math_ran=False)}


def _build_maintenance_rate_projection(*, context: dict, rate_binding: dict,
        source_records: dict, record_prefix: str) -> dict[str, Any]:
    """Fixed-owner-only current-context projection of an exact signed rate."""
    return _build_rate(context=context, rate_binding=rate_binding, source_records=source_records,
        record_prefix=record_prefix, fixture=False)


def build_maintenance_rate_source_fixture(*, context: dict, rate_binding: dict,
        source_records: dict, record_prefix: str) -> dict[str, Any]:
    """Synthetic rate records only; no project discount context is emitted."""
    result = _build_rate(context=context, rate_binding=rate_binding, source_records=source_records,
        record_prefix=record_prefix, fixture=True)
    return {"schema_version": SCHEMA_VERSION, "fixture_only": True,
        "status": "source_fixture_rate_projection_not_project_context_or_qualification",
        "discount_context": None, "cost_discount_context": None, "fixture_bundle": result,
        "effects": result["effects"], "scientific_ready": False, "project_result_emitted": False}
