"""Qualify only Root-pinned current-wall plans and original parameter records.

The business caller's declarations are hash-bound for replay, but cannot supply
prices, source bindings, rate permissions, owner identities or evidence roots.
Ordinary C0 parameter files are deterministic owner outputs, not Store results.
"""
from __future__ import annotations

import copy
from types import MappingProxyType

from eco_service_intake_candidate.contracts import canonical, need, sha, strict
from .authority import (PACKAGE, REGISTRATION, NONREVOCATION, WORKSPACE, _pin, _write_once)


CONTEXT_FIELDS = ("project_id", "snapshot_id", "scope_id", "assessment_context_sha256", "price_date_or_year")
# Keep the owner-owned DATA namespace short enough for the unchanged Windows
# maintenance consumer. The full Root/freeze/binding identities are hash-bound.
PARAMETERS = ".bounded/eco_service_owner_r7_parameters/"
CORRECTION_DEFINITION = PACKAGE.rsplit("/", 2)[0] + "/eco_execution_r7/ROOT_ECO_PROJECT_EVENT_CORRECTION_R5_DEFINITION.json"
CORRECTION_DEFINITION_PIN = {"relative_path": CORRECTION_DEFINITION, "bytes": 9164,
    "sha256": "5fae9823999904cc82ef97afe944b718f9fff8bab0d00a633ffe0bf886776bef"}


def _relative_pin(pin):
    need(type(pin) is dict, "EXACT_OWNER_PARAMETER_PIN_REQUIRED")
    if set(pin) == {"path", "bytes", "sha256"}:
        return {"relative_path": pin["path"], "bytes": pin["bytes"], "sha256": pin["sha256"]}
    need(set(pin) == {"relative_path", "bytes", "sha256"}, "EXACT_OWNER_PARAMETER_PIN_REQUIRED")
    return copy.deepcopy(pin)


def _authority_pin(authority, pin):
    pin = _relative_pin(pin)
    return {"path": pin["relative_path"], "bytes": pin["bytes"], "sha256": pin["sha256"]}


def _local_pin(authority, pin):
    pin = _authority_pin(authority, pin)
    return {"relative_path": authority.resolve_pin(pin), "bytes": pin["bytes"], "sha256": pin["sha256"]}


def _normalize_pins(authority, value):
    if type(value) is dict:
        if set(value) in ({"relative_path", "bytes", "sha256"}, {"path", "bytes", "sha256"}):
            return _local_pin(authority, value)
        return {key: _normalize_pins(authority, item) for key, item in value.items()}
    if type(value) is list:
        return [_normalize_pins(authority, item) for item in value]
    return copy.deepcopy(value)


def _walk_pins(value):
    if type(value) is dict:
        if set(value) in ({"relative_path", "bytes", "sha256"}, {"path", "bytes", "sha256"}):
            yield value
        else:
            for item in value.values():
                yield from _walk_pins(item)
    elif type(value) in (list, tuple):
        for item in value:
            yield from _walk_pins(item)


def _read_records(authority, value):
    records, pins = {}, []
    for pin in _walk_pins(value):
        pin = _relative_pin(pin)
        name = authority.resolve_pin(_authority_pin(authority, pin))
        raw = authority.read(name, pin)
        if name.casefold().endswith(".json"):
            records[pin["relative_path"]] = strict(raw, "original_owner_bound_parameter_source")
        pins.append({"relative_path": name, **_pin(raw)})
    return records, pins


def _fixed_project(owner, project_context=None):
    authority = owner.authority
    scope = authority.registration["project_scope"]
    original_context = authority.record_pin(scope["project_context_ref"])
    actual_context = original_context.get("context", original_context)
    need(type(actual_context) is dict, "ROOT_ORIGINAL_PROJECT_CONTEXT_REQUIRED")
    context_id = "project-context-sha256:" + sha(canonical(actual_context))
    need(original_context.get("context_id", context_id) == context_id, "ROOT_ORIGINAL_PROJECT_CONTEXT_HASH_MISMATCH")
    if project_context is not None:
        need(project_context == actual_context, "ROOT_EXACT_CURRENT_PROJECT_CONTEXT_MISMATCH")
    for phase, weeks in (("installation", 4), ("replacement", 2), ("demolition", 0)):
        need(type(actual_context.get("scaffold_" + phase + "_weeks")) is int and actual_context["scaffold_" + phase + "_weeks"] == weeks,
             "ROOT_EXACT_PHASE_WEEKS_MISMATCH", phase)
    quantity = authority.record_pin(scope["quantity_binding_ref"])
    need(quantity.get("freeze_id") == scope["freeze_id"] and quantity.get("input_sha256") == scope["input_sha256"] and
         quantity.get("saved_record_sha256") == scope["saved_record_sha256"], "ROOT_CURRENT_QUANTITY_FREEZE_IDENTITY_MISMATCH")
    bound_context = quantity.get("project_context", {})
    need(bound_context.get("context") == actual_context and bound_context.get("context_id") == context_id,
         "ROOT_QUANTITY_PROJECT_CONTEXT_MISMATCH")
    rows = quantity.get("rows")
    need(type(rows) is list and len(rows) == 4 and {row.get("role") for row in rows} == {"CORE", "EXTF", "INSL", "INTF"}, "ROOT_EXACT_FOUR_NATIVE_MATERIAL_QUANTITIES_REQUIRED")
    need(all(type(row.get("checks")) is dict and bool(row["checks"]) and all(value is True for value in row["checks"].values()) for row in rows),
         "ROOT_CURRENT_NATIVE_QUANTITY_CROSSBINDING_FAILED")
    return actual_context, quantity


def _plan(owner):
    authority = owner.authority
    pin = authority.registration["project_scope"]["C0_source_binding_ref"]
    if pin is not None:
        record = authority.record_pin(pin)
        plan = record.get("project_cost_inputs")
        # A C0-only binding can still qualify its own initial amount. Other
        # missing scopes remain unavailable at the shared calculation engine.
        if plan is None:
            plan = {"context": {key: record.get(key) for key in CONTEXT_FIELDS}, "service_bindings": {},
                    "scaffolding": None, "whole_wall_demolition": None, "replacement": None}
        need(type(plan) is dict, "ROOT_PROJECT_COST_PLAN_SHAPE_INVALID")
        return pin, record, plan
    candidates = []
    for reference in authority.registration["review"]["external_custody"]:
        if not authority.resolve_pin(reference).casefold().endswith(".json"):
            continue
        value = authority.record_pin(reference)
        if value.get("schema_version") == "mas-eco-project-owner-binding/1.0":
            candidates.append((reference, value, value.get("project_cost_inputs")))
    need(len(candidates) == 1 and type(candidates[0][2]) is dict, "ROOT_SCOPED_PROJECT_COST_PLAN_NOT_BOUND")
    return candidates[0]


def _correction_source_raw(authority, pin):
    """Read one exact R5 input from both the Root binding and its finite Source."""
    pin = _authority_pin(authority, pin)
    original = authority.read_pin(pin)
    matches = [row for row in authority.source_by_installed.values()
               if {key: row[key] for key in ("bytes", "sha256")} == _pin(original)]
    need(bool(matches), "ROOT_PROJECT_CORRECTION_SOURCE_NOT_REGISTERED")
    # Paths are selected only from the accepted finite vector, never the caller.
    row = sorted(matches, key=lambda item: item["installed_relative_to_workspace"])[0]
    authority.assert_source_refs(({"path": row["installed_relative_to_workspace"], **_pin(original)},))
    return original


def _validate_project_correction(owner, source_pin, source_binding):
    """Accept only the exact event correction; unchanged inputs keep their gates.

    The original review covers source evidence. This separate MAS scenario
    correction creates no human signature and never changes the fee formula.
    """
    authority = owner.authority
    scope = authority.registration["project_scope"]
    root_pin = scope.get("project_input_correction_ref")
    need(type(root_pin) is dict, "ROOT_PROJECT_INPUT_CORRECTION_NOT_BOUND")
    try:
        correction_raw = _correction_source_raw(authority, root_pin)
    except OSError as error:
        raise ValueError("ROOT_PROJECT_INPUT_CORRECTION_NOT_BOUND") from error
    correction = strict(correction_raw, "Root_exact_project_event_correction")
    declared_pin = _relative_pin(source_binding.get("project_input_correction_ref"))
    need(_pin(correction_raw) == {key: declared_pin[key] for key in ("bytes", "sha256")} and
         _correction_source_raw(authority, declared_pin) == correction_raw,
         "ROOT_PROJECT_CORRECTION_WRAPPER_REFERENCE_MISMATCH")
    need(canonical(strict(_correction_source_raw(authority, source_pin), "Root_exact_corrected_wrapper")) == canonical(source_binding),
         "ROOT_PROJECT_CORRECTED_WRAPPER_BINDING_MISMATCH")
    need(_relative_pin(correction.get("root_definition_ref")) == CORRECTION_DEFINITION_PIN,
         "ROOT_PROJECT_CORRECTION_DEFINITION_PIN_MISMATCH")
    definition = strict(_correction_source_raw(authority, CORRECTION_DEFINITION_PIN), "Root_R5_event_scope_definition")
    need(correction.get("schema_version") == definition["project_input_correction_contract"]["schema_version"] and
         correction.get("correction_id") == definition["project_input_correction_contract"]["correction_id"] and
         correction.get("producer") == definition["project_input_correction_contract"]["producer"] and
         correction.get("fixture_only") is False and correction.get("source_only") is True and
         correction.get("scientific_ready") is False,
         "ROOT_PROJECT_CORRECTION_IDENTITY_OR_BOUNDARY_MISMATCH")
    need(correction.get("direct_user_defect_evidence") == definition["direct_user_defect_evidence"] and
         correction.get("review_boundary") == definition["project_input_correction_contract"]["review_boundary"] and
         correction.get("unchanged_scientific_inputs") == definition["unchanged_scientific_inputs"],
         "ROOT_PROJECT_CORRECTION_REVIEW_BOUNDARY_MISMATCH")
    effects = correction.get("effects")
    required_effects = {"ECO_called", "ENV_called", "Host_called", "LLM_called", "Start_B_started", "Store_called", "Store_written",
        "admission_created", "authority_activated", "cost_math_evaluated", "formal_search_enabled", "new_human_signature_created",
        "new_scientific_review_created", "review_decision_created", "runtime_result_created"}
    need(type(effects) is dict and set(effects) == required_effects and all(value is False for value in effects.values()),
         "ROOT_PROJECT_CORRECTION_CANNOT_CLAIM_RUNTIME_OR_REVIEW_EFFECTS")
    previous_pin = _relative_pin(correction.get("previous_wrapper_ref"))
    need(_relative_pin(source_binding.get("previous_wrapper_ref")) == previous_pin,
         "ROOT_PROJECT_CORRECTION_PREDECESSOR_PIN_MISMATCH")
    previous = strict(_correction_source_raw(authority, previous_pin), "Root_exact_predecessor_project_wrapper")
    context_pin = _relative_pin(correction.get("project_context_ref"))
    need(_correction_source_raw(authority, context_pin) == authority.read_pin(scope["project_context_ref"]),
         "ROOT_PROJECT_CORRECTION_CONTEXT_PIN_MISMATCH")
    need(correction.get("context") == previous.get("project_cost_inputs", {}).get("context") and
         all(correction["context"].get(key) == previous.get(key) for key in CONTEXT_FIELDS) and
         correction.get("current_freeze_binding") == {key: scope[key] for key in
             ("freeze_id", "input_sha256", "saved_record_sha256", "projection_sha256")},
         "ROOT_PROJECT_CORRECTION_CONTEXT_OR_FREEZE_MISMATCH")
    for key in ("current_freeze_ref", "quantity_binding_ref", "quantity_crossbinding_ref", "reviewed_basis_ref"):
        need(_relative_pin(correction.get(key)) == _relative_pin(previous.get(key)),
             "ROOT_PROJECT_CORRECTION_UNCHANGED_INPUT_PIN_MISMATCH", key)
    need(_relative_pin(correction.get("original_delta_ref")) in [_relative_pin(pin) for pin in previous.get("source_refs", [])],
         "ROOT_PROJECT_CORRECTION_ORIGINAL_DELTA_NOT_BOUND")
    flags = {"installation": True, "replacement": True, "demolition": False}
    weeks = {"installation": 4, "replacement": 2, "demolition": 0}
    need(scope.get("phase_access_required") == {"installation": True, "replacement": True, "terminal": False} and
         scope.get("phase_weeks_semantics") == "this_project_zero_means_no_scaffold_use_positive_means_use" and
         correction.get("phase_access_required") == flags and
         all(type(value) is bool for value in correction["phase_access_required"].values()) and
         correction.get("phase_weeks") == weeks and all(type(value) is int for value in correction["phase_weeks"].values()) and
         correction.get("demolition_event_services") == [], "ROOT_PROJECT_CORRECTION_PHASE_DECISION_MISMATCH")
    decision = correction.get("engineering_decision", {})
    need(decision.get("kind") == "MAS_project_scenario_correction_not_human_signature" and
         decision.get("prior_forced_demolition_access_assumption_superseded_for_this_project_only") is True and
         decision.get("unknown_missing_or_unreviewed_access_must_not_be_zero") is True and
         all(decision.get(key) == definition["resolved_project_semantics"][key] for key in
             ("input_meaning", "generic_service_API", "demolition_zero_reason")),
         "ROOT_PROJECT_CORRECTION_ENGINEERING_DECISION_REQUIRED")
    pointers = ["/" + name + "/scaffolding/events/2/" + field
                for name in ("project_cost_inputs", "prepared_scope_inputs") for field in ("access_required", "services")]
    need(correction.get("changed_plan_pointers") == pointers, "ROOT_PROJECT_CORRECTION_POINTER_SCOPE_MISMATCH")
    original_events = previous.get("project_cost_inputs", {}).get("scaffolding", {}).get("events")
    need(type(original_events) is list and len(original_events) == 3, "ROOT_PROJECT_CORRECTION_ORIGINAL_THREE_EVENTS_REQUIRED")
    binding_fields = ("phase", "event_year", "physical_event_id", "access_package_id", "interval")
    need(correction.get("phase_event_bindings") == [{key: event[key] for key in binding_fields} for event in original_events],
         "ROOT_PROJECT_CORRECTION_ORIGINAL_EVENT_IDENTITY_MISMATCH")
    expected = copy.deepcopy(previous)
    for name in ("project_cost_inputs", "prepared_scope_inputs"):
        events = source_binding.get(name, {}).get("scaffolding", {}).get("events")
        need(type(events) is list and len(events) == 3 and [event.get("phase") for event in events] == list(flags) and
             [event.get("event_year") for event in events] == [0, 45, 50] and
             all(type(event.get("access_required")) is bool and event["access_required"] is flags[event["phase"]] for event in events),
             "ROOT_PROJECT_CORRECTION_PHASE_DECISION_MISMATCH")
        terminal = expected[name]["scaffolding"]["events"][2]
        terminal.update(access_required=False, services=[])
        terminal["source_refs"].append(copy.deepcopy(declared_pin))
    expected.update(project_input_correction_ref=copy.deepcopy(declared_pin), previous_wrapper_ref=copy.deepcopy(previous_pin))
    expected["source_refs"].extend([copy.deepcopy(declared_pin), copy.deepcopy(previous_pin)])
    expected["project_cost_inputs"]["source_refs"].extend([copy.deepcopy(declared_pin), copy.deepcopy(previous_pin)])
    # Canonical bytes preserve JSON types as well as every source value. Thus
    # bool/int substitutions and any unrelated price/geometry edit fail too.
    need(canonical(source_binding) == canonical(expected), "ROOT_PROJECT_CORRECTION_WRAPPER_DRIFT")
    authority.replay()
    return {"project_input_correction_ref": declared_pin, "previous_wrapper_ref": previous_pin,
            "phase_access_required": flags, "correction_verified": True}


def _context_identity(context, quantity, scope):
    need(type(context) is dict and all(type(context.get(key)) is str and bool(context[key]) for key in CONTEXT_FIELDS), "ROOT_ASSESSMENT_CONTEXT_IDENTITY_REQUIRED")
    identities = [row["material_identity"] for row in quantity["rows"]]
    need(all(row["document_id"] == context["project_id"] and row["element_id"] == context["scope_id"] for row in identities), "ROOT_ASSESSMENT_NATIVE_WALL_IDENTITY_MISMATCH")
    need(context["snapshot_id"] in (scope["freeze_id"], "freeze-sha256:" + scope["freeze_id"], quantity.get("ECO_snapshot_id")), "ROOT_ASSESSMENT_CURRENT_FREEZE_NOT_BOUND")
    intake_hash = context["assessment_context_sha256"]
    need(len(intake_hash) == 64 and all(c in "0123456789abcdef" for c in intake_hash), "ROOT_ASSESSMENT_CONTEXT_SHA_REQUIRED")


def _validate_services(owner, inputs, payload, quantity):
    """Source references and native quantities are checked before owning math."""
    from eco_cost_execution_r7 import calculations as calc
    services = inputs.get("service_bindings")
    need(type(services) is dict, "EXACT_REGISTERED_SERVICE_BINDINGS_REQUIRED")
    descriptors = {row["member_record_id"]: row for row in payload["index"]["members"]}
    for service in services.values():
        need(type(service) is dict, "EXACT_REGISTERED_SERVICE_BINDING_REQUIRED")
        ref = service.get("profile_ref", {})
        descriptor = descriptors.get(ref.get("member_record_id"))
        need(descriptor is not None and ref == {"release_id": owner.authority.registration["release"]["release_id"],
             "expected_envelope_sha256": owner.authority.release_files["transport_envelope.json"]["sha256"],
             "expected_manifest_sha256": owner.authority.release_files["release_manifest.json"]["sha256"],
             "member_record_id": descriptor["member_record_id"], "expected_profile_sha256": descriptor["sha256"]}, "ROOT_EXACT_ADMITTED_SERVICE_BINDING_MISMATCH")
        profile = payload["profiles"][descriptor["member_record_id"]]
        positions = [row for row in profile["content"]["positions"] if row["position_id"] == service.get("position_id")]
        need(len(positions) == 1 and positions[0]["native_unit"] == service.get("source_native_unit"), "ROOT_EXACT_ORIGINAL_SERVICE_POSITION_UNIT_MISMATCH")
    rows = {row["role"]: row for row in quantity["rows"]}
    scaffold = inputs.get("scaffolding")
    if scaffold is not None:
        events = scaffold.get("events") if type(scaffold) is dict else None
        need(type(events) is list and len(events) == 3 and {event.get("phase") for event in events} == {"installation", "replacement", "demolition"}, "ROOT_EXACT_ACCESS_EVENT_PLAN_REQUIRED")
        geometry = inputs.get("scaffold_quantity_binding")
        need(type(geometry) is dict and type(geometry.get("area_ref")) is dict and type(geometry.get("area_pointer")) is str,
             "ROOT_ORIGINAL_SCAFFOLD_AREA_DERIVATION_REQUIRED")
        from eco_maintenance_consumer_r1.adapter import _pointer
        original = owner.authority.record_pin(_authority_pin(owner.authority, geometry["area_ref"]))
        area = _pointer(original, geometry["area_pointer"])
        need(type(area) is str and area == geometry.get("area_lexeme"), "ROOT_ORIGINAL_SCAFFOLD_AREA_LITERAL_MISMATCH")
        calc.decimal(area)
        years = {"installation": 0, "replacement": 45, "demolition": 50}
        durations = {"installation": 4, "replacement": 2, "demolition": 0}
        for event in events:
            phase = event["phase"]
            interval = event.get("interval", {})
            need(event.get("event_year") == years[phase] and interval.get("basis") == "phase_relative_weeks" and
                 calc.decimal(interval.get("end_lexeme")) - calc.decimal(interval.get("start_lexeme")) == durations[phase], "ROOT_EXACT_ACCESS_EVENT_PHASE_INTERVAL_MISMATCH")
            for service in event.get("services", []):
                need(service.get("quantity", {}).get("value_lexeme") == area and service["quantity"].get("unit") == "m2", "ROOT_NATIVE_SCAFFOLD_FACADE_AREA_MISMATCH")
            if phase == "replacement":
                _check_schedule(owner, event)
    demolition = inputs.get("whole_wall_demolition")
    if demolition is not None:
        need(type(demolition) is dict and type(demolition.get("events")) is list, "ROOT_WHOLE_WALL_EVENT_PLAN_REQUIRED")
        expected = {"whole_composite": (calc.lexeme(sum((calc.decimal(rows[slot]["native_volume"]["si_lexeme"]) for slot in ("CORE", "EXTF", "INTF")), calc.Fraction(0))), "m3"),
                    "insulation_only": (rows["INSL"]["native_area"]["si_lexeme"], "m2")}
        for event in demolition["events"]:
            need(event.get("event_year") == 50 and event.get("trigger") == "explicit_whole_wall_demolition", "ROOT_EXPLICIT_TERMINAL_WHOLE_WALL_EVENT_REQUIRED")
            for service in event.get("services", []):
                key = service.get("profile_key")
                need(key in expected, "ROOT_WHOLE_WALL_SERVICE_BOUNDARY_UNSUPPORTED")
                value, unit = expected[key]
                need(service.get("quantity", {}).get("value_lexeme") == value and service["quantity"].get("unit") == unit, "ROOT_CURRENT_WHOLE_WALL_NATIVE_QUANTITY_MISMATCH")
    replacement = inputs.get("replacement")
    if replacement is not None:
        need(type(replacement) is dict and type(replacement.get("events")) is list, "ROOT_REPLACEMENT_EVENT_PLAN_REQUIRED")
        for event in replacement["events"]:
            _check_schedule(owner, event)


def _check_schedule(owner, event):
    from eco_maintenance_consumer_r1.adapter import _pointer
    pin = event.get("replacement_schedule_ref")
    need(type(pin) is dict and type(event.get("replacement_schedule_event_id")) is str and bool(event["replacement_schedule_event_id"]), "ROOT_SHARED_REPLACEMENT_EVENT_REFERENCE_REQUIRED")
    record = owner.authority.record_pin(_authority_pin(owner.authority, pin))
    # The exact shared schedule may have a wrapper; bind the original event via
    # its explicitly named pointer instead of scanning or deriving a new one.
    pointer = event.get("replacement_schedule_event_pointer")
    need(type(pointer) is str, "ROOT_SHARED_REPLACEMENT_EVENT_POINTER_REQUIRED")
    original = _pointer(record, pointer)
    if type(original) is int:
        need(pointer.startswith("/event_years/") and type(record.get("schedule_id")) is str and bool(record["schedule_id"]) and
             event.get("event_year") == original and event["replacement_schedule_event_id"] == record["schedule_id"] + "#event-year=" + str(original),
             "ROOT_SHARED_REPLACEMENT_YEAR_LOCATOR_MISMATCH")
        return
    need(type(original) is dict and event["replacement_schedule_event_id"] in (original.get("event_id"), original.get("id")) and
         event.get("event_year") == original.get("event_year", original.get("year")), "ROOT_SHARED_REPLACEMENT_EVENT_ORIGINAL_BINDING_MISMATCH")


def _parameter_prefix(owner, source_pin):
    """Isolate immutable parameters by the owner's exact accepted Root bytes."""
    authority = owner.authority
    identity = {"Root_registration_sha256": sha(authority.read(REGISTRATION)),
                "freeze_id": authority.registration["project_scope"]["freeze_id"],
                "source_binding_sha256": _relative_pin(source_pin)["sha256"]}
    need(all(type(value) is str and len(value) == 64 and all(character in "0123456789abcdef" for character in value)
             for value in identity.values()), "OWNER_FIXED_PARAMETER_NAMESPACE_IDENTITY_REQUIRED")
    authority.replay()
    return PARAMETERS + sha(canonical(identity))


def _review_parameter_view(owner, source_pin, context, *, trace=None, write=False):
    """Represent an accepted original review without reissuing its decision.

    The legacy R2 parameter seam requires its parameter JSON records to declare
    fixture_only. The signed COL original predates that parameter convention;
    its absence stays not_declared in this ordinary owner-generated view.
    """
    authority = owner.authority
    signature = _local_pin(authority, authority.registration["review"]["final_scoped_signature"])
    original = authority.record_pin(_authority_pin(authority, signature))
    need(original.get("schema_version") == "col-scoped-human-review-decision/1.0" and
         type(original.get("final_decision")) is dict and bool(original["final_decision"]),
         "ORIGINAL_SCOPED_REVIEW_REPRESENTATION_SHAPE_UNSUPPORTED")
    need("fixture_only" not in original or original["fixture_only"] is False,
         "ORIGINAL_SCOPED_REVIEW_FIXTURE_REFUSED")
    fixture_state = {"state": "not_declared"} if "fixture_only" not in original else {"state": "declared", "value": False}
    view = {"schema_version": "mas-original-scoped-review-parameter-view/1.0", **copy.deepcopy(context),
        "freeze_id": authority.registration["project_scope"]["freeze_id"],
        "fixture_only": False, "representation_only": True,
        "source_kind": "original_owner_representation_of_Root_accepted_scoped_review",
        "original_receipt_refs": [signature], "original_receipt_schema_version": original["schema_version"],
        "original_receipt_fixture_only": fixture_state,
        "original_final_decision": copy.deepcopy(original["final_decision"]),
        "project_binding_ref": _local_pin(authority, source_pin),
        "Root_registration_ref": {"relative_path": REGISTRATION, **_pin(authority.read(REGISTRATION))},
        "Root_nonrevocation_ref": {"relative_path": NONREVOCATION, **_pin(authority.read(NONREVOCATION))},
        "review_decision_created": False, "signature_created": False, "qualification_created": False,
        "permitted_use": ["R2_parameter_review_representation_only"]}
    name = _parameter_prefix(owner, source_pin) + "/scoped_review_parameter_view.json"
    raw = canonical(view)
    authority.replay()
    if write:
        _write_once(name, raw, trace=trace)
    need(authority.read(name, _pin(raw)) == raw, "ORIGINAL_SCOPED_REVIEW_PARAMETER_VIEW_MISMATCH")
    authority.replay()
    return {"relative_path": name, **_pin(raw)}


def _build_c0(owner, source_pin, source_binding, context, trace):
    from eco_cost_execution_r7.installed_cost_bridge import _build_installed_cost_bundle
    from .cost_facts import _require_qualified_inline_facts
    scope = owner.authority.registration["project_scope"]
    qualified_facts = _require_qualified_inline_facts(owner.authority, source_binding)
    source_binding = _normalize_pins(owner.authority, source_binding)
    for line in source_binding["lines"]:
        line["source_pin"] = copy.deepcopy(qualified_facts["admitted_member_pins"][line["slot_id"]])
    original_review = _local_pin(owner.authority, owner.authority.registration["review"]["final_scoped_signature"])
    need(source_binding.get("reviewed_basis_ref") == original_review, "ROOT_INSTALLED_BASIS_ORIGINAL_SCOPED_SIGNATURE_MISMATCH")
    write_start = trace["ordinary_parameter_file_writes"]
    source_binding["reviewed_basis_ref"] = _review_parameter_view(owner, source_pin, context, trace=trace, write=True)
    source_binding["source_binding_ref"] = _local_pin(owner.authority, source_pin)
    source_binding["record_prefix"] = _parameter_prefix(owner, source_pin)
    source_records, _ = _read_records(owner.authority, source_binding)
    freeze_ref = source_binding.get("current_freeze_ref")
    quantity_ref = source_binding.get("quantity_binding_ref")
    need(type(freeze_ref) is dict and type(quantity_ref) is dict, "ROOT_CURRENT_FREEZE_AND_QUANTITY_SOURCE_REFERENCES_REQUIRED")
    freeze = source_records[_relative_pin(freeze_ref)["relative_path"]]
    need(freeze.get("freeze_id") == scope["freeze_id"] and freeze.get("input_sha256") == scope["input_sha256"] and
         freeze.get("saved_record_sha256") == scope["saved_record_sha256"] and freeze.get("fixture_only") is False,
         "ROOT_ORIGINAL_CURRENT_FREEZE_BYTES_IDENTITY_MISMATCH")
    selected = freeze.get("actual_inputs", {}).get("slots")
    quantity = source_records[_relative_pin(quantity_ref)["relative_path"]]
    bundle = _build_installed_cost_bundle(context=context, source_binding=source_binding, selected_slots=selected,
        quantity_binding=quantity, source_records=source_records, discount_context=None, _trace=trace)
    for name, raw in bundle["evidence_record_bytes"].items():
        need(name.startswith(source_binding["record_prefix"] + "/"), "OWNER_FIXED_PARAMETER_NAMESPACE_REQUIRED")
        _write_once(name, raw, trace=trace)
        owner.authority.read(name, _pin(raw))
    bundle["effects"]["ordinary_parameter_file_writes"] = trace["ordinary_parameter_file_writes"] - write_start
    bundle["parameter_evidence_written_and_replayed"] = True
    owner.authority.replay()
    return bundle


def qualify_project(owner, binding, *, request, candidate_source_refs, project_context, project_inputs):
    from eco_cost_execution_r7.adapter import QualifiedProjectCostInputs
    from eco_cost_execution_r7 import calculations as calc
    need(dict(request) == dict(owner.request) and request["project_context_sha256"] == calc.digest(project_context) and
         request["project_inputs_sha256"] == calc.digest(project_inputs), "ROOT_COST_CALLER_DECLARATIONS_HASH_MISMATCH")
    _fixed_project(owner, project_context)
    source_pin, source_binding, plan = _plan(owner)
    _validate_project_correction(owner, source_pin, source_binding)
    plan = _normalize_pins(owner.authority, plan)
    scope = owner.authority.registration["project_scope"]
    _, quantity = _fixed_project(owner)
    context = plan.get("context")
    _context_identity(context, quantity, scope)
    records, refs = _read_records(owner.authority, plan)
    payload, admission_ref = owner._admitted_payload(binding)
    _validate_services(owner, plan, payload, quantity)
    inputs = {key: copy.deepcopy(plan.get(key)) for key in ("context", "service_bindings", "scaffolding", "whole_wall_demolition", "replacement")}
    inputs.update(fixture_only=False, installed_cost_basis=None, installed_cost_evidence=None,
                  discount_context=None, cost_discount_context=None)
    trace = {"C0_arithmetic_ran": False, "ordinary_parameter_file_writes": 0}
    effects = {"ECO_called": False, "ordinary_parameter_file_writes": 0, "private_price_payloads_read": bool(payload["profiles"])}
    try:
        if scope["C0_source_binding_ref"] is not None and type(source_binding.get("lines")) is list:
            from .cost_facts import CostFactsUnavailable
            try:
                bundle = _build_c0(owner, source_pin, source_binding, context, trace)
            except CostFactsUnavailable as error:
                inputs["owning_scope_unavailable_reasons"] = {"initial_installation": str(error), "maintenance": str(error)}
                bundle = None
        else:
            bundle = None
        if bundle is not None:
            for key in ("installed_cost_basis", "installed_cost_evidence"):
                inputs[key] = bundle[key]
            refs.extend(bundle["source_refs"])
            effects.update(ECO_called=bundle["effects"]["ECO_called"], ordinary_parameter_file_writes=bundle["effects"]["ordinary_parameter_file_writes"])
            from eco_cost_execution_r7.installed_cost_bridge import _build_maintenance_rate_projection
            rate_binding = {"fixture_only": False, "context_id": "maintenance-real-rate-context-sha256:" + sha(canonical({"context": context, "Root_registration_sha256": sha(owner.authority.read(REGISTRATION))})),
                "rate_source_ref": {"relative_path": REGISTRATION, **_pin(owner.authority.read(REGISTRATION))},
                "rate_source_pointer": "/project_scope/discount/real_rate_lexeme",
                "review_receipt_ref": copy.deepcopy(bundle["installed_cost_basis"]["reviewed_basis_ref"]),
                "rate_kind": "real", "study_period_years": 50, "permitted_use": ["maintenance_sensitivity"]}
            rate_records, _ = _read_records(owner.authority, rate_binding)
            parameter_prefix = _parameter_prefix(owner, source_pin)
            rate_bundle = _build_maintenance_rate_projection(context=context, rate_binding=rate_binding, source_records=rate_records,
                record_prefix=parameter_prefix)
            for name, raw in rate_bundle["evidence_record_bytes"].items():
                need(name.startswith(parameter_prefix + "/"), "OWNER_FIXED_PARAMETER_NAMESPACE_REQUIRED")
                effects["ordinary_parameter_file_writes"] += int(_write_once(name, raw, trace=trace))
                owner.authority.read(name, _pin(raw))
            inputs["discount_context"] = rate_bundle["discount_context"]
        refs.extend([_local_pin(owner.authority, source_pin), _local_pin(owner.authority, scope["project_context_ref"]), _local_pin(owner.authority, scope["quantity_binding_ref"]),
                     {"relative_path": REGISTRATION, **_pin(owner.authority.read(REGISTRATION))},
                     {"relative_path": NONREVOCATION, **_pin(owner.authority.read(NONREVOCATION))}])
        inputs["source_refs"] = refs
        inputs["owning_cost_execution_effects"] = effects
        owner.authority.replay()
        owner.last_project_inputs = copy.deepcopy(inputs)
        return QualifiedProjectCostInputs(request_sha256=calc.digest(dict(request)), source_refs_sha256=calc.digest(list(candidate_source_refs)),
            inputs_sha256=calc.digest(inputs), inputs=MappingProxyType(inputs), qualification_ref=binding.bridge_ref,
            release_admission_ref=admission_ref, execution_authorization_ref=binding.bridge_ref + "#execute_eco_project_readonly")
    except Exception as error:
        effects["ECO_called"] = effects["ECO_called"] or trace["C0_arithmetic_ran"]
        effects["ordinary_parameter_file_writes"] = trace["ordinary_parameter_file_writes"]
        error.owning_cost_execution_effects = copy.deepcopy(effects)
        raise


def qualify_maintenance(owner, binding, *, request, candidate_source_refs, context, installed_cost_basis, discount_context):
    from eco_maintenance_consumer_r2.adapter import _MaintenanceBinding, _request
    _fixed_project(owner)
    source_pin, source_binding, plan = _plan(owner)
    from .cost_facts import _require_qualified_inline_facts
    _require_qualified_inline_facts(owner.authority, source_binding)
    expected_context = plan.get("context")
    need(context == expected_context and type(installed_cost_basis) is dict and type(discount_context) is dict,
         "ROOT_EXACT_CURRENT_MAINTENANCE_CONTEXT_REQUIRED")
    need(dict(request) == dict(_request(context, installed_cost_basis, discount_context)), "ROOT_MAINTENANCE_CLAIM_HASH_MISMATCH")
    scope = owner.authority.registration["project_scope"]
    need(scope["C0_source_binding_ref"] is not None, "ROOT_ELIGIBLE_INSTALLED_C0_NOT_BOUND")
    prefix = _parameter_prefix(owner, source_pin) + "/"
    initial_pin = _relative_pin(installed_cost_basis.get("initial_cost_result_ref"))
    rate_pin = _relative_pin(discount_context.get("context_pin"))
    need(initial_pin["relative_path"] == prefix + "installed_cost_result.json" and rate_pin["relative_path"] == prefix + "maintenance_rate_context.json",
         "ORIGINAL_OWNER_FIXED_C0_AND_RATE_RECORDS_REQUIRED")
    review_view = _review_parameter_view(owner, source_pin, context)
    need(installed_cost_basis.get("reviewed_basis_ref") == review_view and discount_context.get("review_receipt_ref") == review_view,
         "ORIGINAL_SCOPED_REVIEW_PARAMETER_VIEW_REQUIRED")
    initial = owner.authority.record_pin(_authority_pin(owner.authority, initial_pin))
    rate = owner.authority.record_pin(_authority_pin(owner.authority, rate_pin))
    need(initial.get("source_kind") == "owning_ECO_initial_installed_parameter_arithmetic" and initial.get("fixture_only") is False and
         initial.get("cost_lines") == installed_cost_basis.get("cost_lines") and initial.get("amount_lexeme") == installed_cost_basis.get("amount_lexeme"),
         "ORIGINAL_OWNER_INSTALLED_C0_RECORD_BINDING_MISMATCH")
    source_refs = initial.get("source_refs", [])
    need(_local_pin(owner.authority, source_pin) in source_refs and installed_cost_basis.get("basis_id") == source_binding.get("basis_id"), "ROOT_C0_SOURCE_BINDING_ORIGINAL_CHAIN_MISMATCH")
    need(rate.get("fixture_only") is False and rate.get("real_discount_rate_lexeme") == scope["discount"]["real_rate_lexeme"] and
         discount_context.get("real_discount_rate_lexeme") == scope["discount"]["real_rate_lexeme"] and
         rate.get("review_receipt_ref") == review_view and
         rate.get("permitted_use") == discount_context.get("permitted_use") == ["maintenance_sensitivity"], "ROOT_SCOPED_MAINTENANCE_RATE_USE_MISMATCH")
    for record in (initial, rate):
        need(all(record.get(key) == context.get(key) for key in CONTEXT_FIELDS), "ROOT_MAINTENANCE_ORIGINAL_CONTEXT_MISMATCH")
    _read_records(owner.authority, [installed_cost_basis, discount_context])
    _, admission_ref = owner._admitted_payload(binding)
    owner.authority.replay()
    return _MaintenanceBinding(request_sha256=sha(canonical(dict(request))), consumer_source_refs_sha256=sha(canonical(list(candidate_source_refs))),
        bound_claims=MappingProxyType(copy.deepcopy(request["claim_hashes"])), evidence_root=WORKSPACE, fixture_only=False,
        owner_qualification_ref=binding.bridge_ref, release_admission_ref=admission_ref,
        execution_authorization_ref=binding.bridge_ref + "#consume_maintenance_sensitivity_readonly")
