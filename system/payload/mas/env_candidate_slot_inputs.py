"""Prepare real selected-package ENV inputs without calling ENV or a Store.

Exact local static members and retained native source rows are replayed into
the installed SharedENV input shape. Preparation is neither owner admission
nor a result. No sibling path present in a source trace is dereferenced.
"""
from __future__ import annotations

import builtins
import copy
from decimal import Decimal
import hashlib
import importlib.util
import json
from pathlib import Path
from eco_service_profile import _workspace
import sys
import types
from typing import Any

import eco_functional_quantities as native_quantities


_RUNTIME = Path(__file__).resolve().parents[1]
_RELEASE_ID = "COL-MATERIAL-1.0.0-FOUR-CANDIDATE-COMMON-ENV-STATIC-RELEASE-20261009-R1"
_RELEASE = Path(".bounded/fw_four_candidate_static_intake_r1/material_mode") / _RELEASE_ID
_INVENTORY = {"relative_path": (_RELEASE / "ROOT_FOUR_REGISTERED_STATIC_LOCAL_TRANSPORT_MANIFEST_R1.json").as_posix(),
              "bytes": 14846, "sha256": "6885beea8fdc18ea3714d1a2312fa096f54058bb5d94a9549e29658e6d23f61c"}
_FACTS = {
    "CORE": {"relative_path": ".bounded/fw_project_pool_selected_work_r2/CORE_SELECTION_FACTS_REPLAY_R2.json",
             "bytes": 52514, "sha256": "57c438da321001f5085a333db10c1fed795d5bd8f7daa1eab4773f5e6c3b2295"},
    "INSL": {"relative_path": ".bounded/fw_project_pool_selected_work_r2/INSL_SELECTION_FACTS_REPLAY_R2.json",
             "bytes": 65182, "sha256": "fa6872d4da0ff4b276cdfa875e183da469466d0f30c969bcdbab0ca1d65d9b6a"},
}
_MEMBERS = (("CORE", "M-EW-CORE-002", ["C3", "C4"]),
            ("INSL", "M-EW-INSL-002", ["C3", "C4"]),
            ("INSL", "M-EW-INSL-003", ["C3"]),
            ("INSL", "M-EW-INSL-004", ["C3"]))
_HELPER_DIRECTORY = _RUNTIME / "extf45_owner_successor/mas_installed_product/backend"
_HELPERS = ("selected_env_calculation", "shared_env_evaluator_candidate", "env_r3_quantity_adapter",
            "native_volume_source_adapter_r2", "unified_native_source_assembler_candidate")
# Software-only, finite installer input. The authoring generator reads this
# literal without importing a consumer or adding any scientific/business JSON.
SOFTWARE_REFS = (
    {"relative_path": ".bounded/mas_product_integrated_closure_r1/product_runtime_r1/extf45_owner_successor/mas_installed_product/backend/selected_env_calculation.py",
     "bytes": 16917, "sha256": "b5ad6c575411c335ab370c4241ea772dc399987d0b38e4a79ce4918c1ffc2e59"},
    {"relative_path": ".bounded/mas_product_integrated_closure_r1/product_runtime_r1/extf45_owner_successor/mas_installed_product/backend/shared_env_evaluator_candidate.py",
     "bytes": 30987, "sha256": "87ddfbd5185b3024319b60ffc729672ef25e305b3aef12477bcb5f6012a922e4"},
    {"relative_path": ".bounded/mas_product_integrated_closure_r1/product_runtime_r1/extf45_owner_successor/mas_installed_product/backend/env_r3_quantity_adapter.py",
     "bytes": 16128, "sha256": "d60d3747064718896e034221fcac62b5cf4bee1b950ee383453ec73d15921db1"},
    {"relative_path": ".bounded/mas_product_integrated_closure_r1/product_runtime_r1/extf45_owner_successor/mas_installed_product/backend/native_volume_source_adapter_r2.py",
     "bytes": 11154, "sha256": "a8d9de1714a153a7c5b41e5d3f39fbede12a33da169b28be84434c77818c34fb"},
    {"relative_path": ".bounded/mas_product_integrated_closure_r1/product_runtime_r1/extf45_owner_successor/mas_installed_product/backend/unified_native_source_assembler_candidate.py",
     "bytes": 10118, "sha256": "242339572b06b7f0162bb16149091907bfbb888ced2c28e22f87ac895e654ef4"},
    {"relative_path": "bim_agent_prototype/adapters/replacement_schedule_adapter/implementation.py",
     "bytes": 11049, "sha256": "1a8b2d7ac776ad5ad6b708aee78e0cbc8c396a5bf3e877de8f9c4d8e7598a5d5"},
    {"relative_path": "bim_agent_prototype/mas_v1_1/contracts.py", "bytes": 25640,
     "sha256": "cf4790206fb4ccea57356b0bdbd78736604f39a00076376b8a1abac63a0f16ce"},
    {"relative_path": ".bounded/mas_product_integrated_closure_r1/product_runtime_r1/mas/eco_functional_quantities.py",
     "bytes": 29817, "sha256": "6e3d07d350ae596a8fe5f5c28ee5c06285fc1f9929dd6153ee49947d40db6d1e"},
)
_SCHEDULE_ADAPTER, _CONTRACTS, _NATIVE_HELPER = SOFTWARE_REFS[5:]
_NO_GRANTS = {"scientific_ready": False, "release_admitted": False, "current_activation": False,
              "production_consumption_allowed": False, "formal_search_runtime_enabled": False,
              "observation_admitted": False, "owner_execution_qualified": False}


def _canonical(value: Any) -> bytes:
    return json.dumps(value, sort_keys=True, ensure_ascii=False, allow_nan=False,
                      separators=(",", ":")).encode("utf-8")


def _pin(raw: bytes, relative_path: str | None = None) -> dict:
    result = {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
    if relative_path is not None:
        result["relative_path"] = relative_path
    return result


def _need(ok: bool, code: str) -> None:
    if not ok:
        raise ValueError(code)


def _read(pin: dict, root: Path | None = None) -> bytes:
    root = _workspace() if root is None else root
    path = root / pin["relative_path"]
    _need(path.resolve().is_relative_to(root.resolve()), "SOURCE_PATH_OUTSIDE_OWN_LOCAL_ROOT")
    raw = path.read_bytes()
    _need(_pin(raw) == {key: pin[key] for key in ("bytes", "sha256")},
          "EXACT_SOURCE_PIN_MISMATCH:" + pin["relative_path"])
    return raw


def _read_software(reference: dict) -> tuple[Path, bytes]:
    """Installed use requires its finite artifact; Source engineering is explicit."""
    bridge = sys.modules.get("normal_entry_pool_bridge_r1")
    _need(bridge is not None, "INSTALLED_SOFTWARE_SOURCE_CUSTODY_REQUIRED")
    path = Path(bridge.installed_software_path(reference))
    raw = path.read_bytes()
    _need(_pin(raw) == {key: reference[key] for key in ("bytes", "sha256")},
          "EXACT_SOURCE_PIN_MISMATCH:" + reference["relative_path"])
    return path, raw


def _load_pure_module(name: str, path: Path, *, raw: bytes, contracts=None):
    if name in sys.modules:
        cached = sys.modules[name]
        _need(Path(getattr(cached, "__file__", "")).resolve() == path.resolve(), "PURE_HELPER_CACHED_ORIGIN_CHANGED:" + name)
        _need(getattr(cached, "_software_pin", None) == _pin(raw), "PURE_HELPER_CACHED_SOURCE_CHANGED:" + name)
        return cached
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    if contracts is not None:
        # The original adapter imports this one absolute contract module. Bind
        # its exact delivered Code locally, without adding a development tree
        # to sys.path or replacing another package's global import identity.
        def declared_import(target, globals=None, locals=None, fromlist=(), level=0):
            if target == "mas_v1_1.contracts" and level == 0:
                return contracts
            return builtins.__import__(target, globals, locals, fromlist, level)
        module.__dict__["__builtins__"] = {**vars(builtins), "__import__": declared_import}
    sys.modules[name] = module
    try:
        exec(compile(raw, str(path), "exec", dont_inherit=True), module.__dict__)
    except BaseException:
        if sys.modules.get(name) is module:
            sys.modules.pop(name)
        raise
    module._software_pin = _pin(raw)
    return module


def _helpers(*, kernel_reference=None) -> tuple[dict, list[dict]]:
    package_name = "_mas_candidate_input_pure_helpers"
    references = SOFTWARE_REFS[:len(_HELPERS)]
    if kernel_reference is not None:
        _need(type(kernel_reference) is dict and set(kernel_reference) == {"relative_path", "bytes", "sha256"},
              "EXACT_CURRENT_ENV_KERNEL_REFERENCE_REQUIRED")
        references = (kernel_reference, *references[1:])
        # Different qualified sources never share a cached Python module identity.
        package_name += "_" + kernel_reference["sha256"]
    pins, sources = [], {}
    for name, reference in zip(_HELPERS, references):
        _need(reference["relative_path"].endswith("/" + name + ".py"), "FINITE_ENV_HELPER_DECLARATION_CHANGED")
        sources[name] = _read_software(reference)
        pins.append(copy.deepcopy(reference))
    if package_name not in sys.modules:
        package = types.ModuleType(package_name)
        package.__path__ = []  # All relative dependencies are the five loaded members below.
        sys.modules[package_name] = package
    package, modules = sys.modules[package_name], {}
    for name, (path, raw) in sources.items():
        modules[name] = _load_pure_module(package_name + "." + name, path, raw=raw)
        setattr(package, name, modules[name])
    path, raw = _read_software(_CONTRACTS)
    contracts = _load_pure_module(package_name + ".contracts", path, raw=raw)
    path, raw = _read_software(_SCHEDULE_ADAPTER)
    modules["replacement_schedule_adapter"] = _load_pure_module(
        "_mas_candidate_input_replacement_adapter", path, raw=raw, contracts=contracts)
    return modules, [*pins, copy.deepcopy(_SCHEDULE_ADAPTER), copy.deepcopy(_CONTRACTS)]


def _registered_file(inventory: dict, category: str, logical_path: str) -> tuple[bytes, dict]:
    matches = [row for row in inventory[category] if row["path"] == logical_path]
    _need(len(matches) == 1, "EXACT_REGISTERED_MEMBER_REQUIRED:" + logical_path)
    row = matches[0]
    expected_relative = category + "/" + logical_path
    _need(row["local_relative_path"] == expected_relative, "REGISTERED_CUSTODY_MAPPING_DRIFT")
    pin = {"relative_path": (_RELEASE / expected_relative).as_posix(),
           "bytes": row["bytes"], "sha256": row["sha256"], "logical_path": logical_path}
    return _read(pin), pin


def _project_context(value: dict | None) -> tuple[dict, dict]:
    if value is None:
        relative = "business_state_r1/project-context.json"
        raw = (_RUNTIME / relative).read_bytes()
        saved = json.loads(raw)
        context = saved["context"]
        expected_id = "project-context-sha256:" + hashlib.sha256(_canonical(context)).hexdigest()
        _need(saved["context_id"] == expected_id, "SAVED_PROJECT_CONTEXT_IDENTITY_DRIFT")
        pin = _pin(raw, '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/' + relative)
        pin["record_id"] = saved["context_id"]
    else:
        _need(type(value) is dict, "PROJECT_CONTEXT_OBJECT_REQUIRED")
        context = copy.deepcopy(value)
        raw = _canonical(context)
        pin = _pin(raw)
        pin["record_id"] = "project-context-sha256:" + pin["sha256"]
        pin["origin"] = "caller_supplied_project_scenario"
    if "study_period_years" in context:
        _need(type(context["study_period_years"]) is int and context["study_period_years"] == 50,
              "EXPLICIT_CURRENT_50_YEAR_PROJECT_PERIOD_REQUIRED")
    return context, pin


def _source_validation(profile: dict, profile_raw: bytes, profile_pin: dict, member_id: str,
                       selected: list, helpers: dict) -> tuple[dict, dict]:
    assembler = helpers["unified_native_source_assembler_candidate"]
    adapter = helpers["native_volume_source_adapter_r2"]
    projected = assembler.profile_guard_expression(profile, profile_pin)
    raw = _canonical(projected)
    pin = _pin(raw)
    result = adapter.validate_native_volume_source_candidate(
        projection_raw=raw, projection_pin=pin, source_profile_raw=profile_raw,
        source_profile_pin=profile_pin, source_record_pin=profile["source_record"],
        expected_material_id=member_id, expected_selected_C_modules=selected)
    if result["status"] == "native_source_fields_validated_not_admitted":
        return result, projected
    # These exact delivered EPS/XPS A1-A3 rows have an empty source Scenario.
    # Preserve it as source truth; only the production row gets this narrowly
    # bounded reconciliation. C/D still use the installed source validator.
    _need(member_id in ("M-EW-INSL-003", "M-EW-INSL-004") and
          result.get("reason") == "SOURCE_IDENTITY_FLOW_OR_SCENARIO_DRIFT:A1-A3:scenario",
          "NATIVE_SOURCE_GUARD_UNAVAILABLE:" + result.get("reason", "unknown"))
    module = profile["common_ENV"]["factors"]["A1-A3"]
    chosen = module["selected_factor"]
    rows = module["source_rows"]
    _need(len(rows) == 1 and rows[0]["json_pointer"] == "/current_environmental_factors/0",
          "EXACT_EMPTY_PRODUCTION_ROW_REQUIRED")
    row = rows[0]["row"]
    source = projected["factors"]["A1-A3"]["factor"]["source"]
    _need(adapter._same_pin(rows[0]["source_file"], profile["source_record"]) and
          row["Material ID"] == member_id and row["Module"] == "A1-A3" and
          row["Scenario"] == chosen["scenario"] == source["scenario"] == "" and
          row["Native unit"] == chosen["unit"] == "kgCO2eq/m3" and
          row["Value state"] == chosen["state"] == "recorded_value" and
          chosen["origin"] == "native_source" and chosen["source_index"] == 0 and
          chosen["value_field"] == "Native factor" and chosen["unit_field"] == "Native unit" and
          chosen["is_project_result"] is False and chosen["contains_existing_application_mapping"] is False and
          adapter._number(row["Native factor"]) == adapter._number(chosen["value"]),
          "EMPTY_PRODUCTION_NATIVE_SELECTION_DRIFT")
    for target, field in (("dataset_uuid", "Dataset UUID"), ("dataset_version", "Dataset version"),
                          ("reference_flow", "Declared reference flow")):
        _need(type(row[field]) is str and bool(row[field]) and chosen[target] == source[target] == row[field],
              "EMPTY_PRODUCTION_SOURCE_IDENTITY_DRIFT:" + field)
    _need(source["indicator"] == row["Indicator"] and
          row["Indicator"] in ("GWP-total", "GWP-total (source field)") and
          type(row["Method or source A2 marker"]) is str and bool(row["Method or source A2 marker"]) and
          source["method_marker"] == row["Method or source A2 marker"], "PRODUCTION_INDICATOR_METHOD_DRIFT")
    production = {"status": "native_source_validated", "value_original_literal": str(row["Native factor"]),
                  "raw_unit": "kgCO2eq/m3", "source_module": "A1-A3", "origin": "native_source",
                  "source_record_module": "A1-A3", "canonical_module_row_pointer": None,
                  "source_ref": copy.deepcopy(source), "source_record_row_pointer": rows[0]["json_pointer"],
                  "factor_arithmetic_performed": False, "empty_production_scenario_preserved": True}
    factors = {"A1-A3": production}
    for module_id in selected:
        factors[module_id] = adapter._factor(module_id, projected, profile, None, profile["source_record"], member_id)
    d = adapter._factor("D", projected, profile, None, profile["source_record"], member_id)
    d.update(event_use_status="unavailable", event_value=None,
             reason="NATIVE_SOURCE_VALIDITY_IS_NOT_D_SCENARIO_OR_EVENT_ALLOCATION")
    return {**result, "status": "native_source_fields_validated_not_admitted", "factors": factors, "D": d,
            "original_adapter_observation": copy.deepcopy(result),
            "validation_source": "exact_pinned_profile_rows_with_empty_A1A3_scenario_preserved",
            "reason": None}, projected


def _schedule(profile: dict, source_ref: dict, context: dict, object_id: str, helpers: dict) -> dict:
    shared = helpers["shared_env_evaluator_candidate"]
    source = profile["service_life"]["value"]
    _need(source["Study period (years)"] == 50 and source["Schedule owner"] == "MAS" and
          source["Source lifetime expression"] == ">=50 years" and source["Exact years"] is None and
          type(source["Minimum years"]) is int and source["Minimum years"] == 50,
          "EXACT_SOURCE_LOWER_BOUND_AND_PERIOD_REQUIRED")
    life = {"value_kind": "lower_bound_inclusive_years", "exact_years": None, "minimum_years": 50,
            "source_expression": source["Source lifetime expression"], "source_ref": copy.deepcopy(source_ref),
            "source_profile_pointer": "/service_life", "source_version": source["BBSR source version"],
            "source_reference": source["BBSR reference"], "source_scope_limits": source["Scope limits"]}
    # Call only the existing path-independent derivation algorithm. No reviewed
    # ServiceLifeEvidenceBinding or fictitious Path B composition is minted.
    algorithm_input = {"schema_version": "construction-ServiceLifeEvidenceBinding/1.1",
        "service_life_value": {"value_kind": life["value_kind"], "source_display_value": ">=50",
                               "unit": "years", "exact_years": None, "minimum_years": 50, "maximum_years": None}}
    years, derivation, _ = helpers["replacement_schedule_adapter"]._derive_service_life_events(algorithm_input, 50)
    _need(years == shared.derive_event_years_candidate(life, 50), "SHARED_REPLACEMENT_ALGORITHM_DRIFT")
    identity = {"object_id": object_id, "context_sha256": context["context_sha256"], "service_life": life,
                "derivation": derivation, "adapter_pin": _SCHEDULE_ADAPTER,
                "algorithm_only_not_review_binding": True}
    evidence_raw = _canonical(identity)
    schedule_id = "MAS_PREPARED_REPLACEMENT_SCHEDULE_" + hashlib.sha256(evidence_raw).hexdigest()
    cohort = object_id + ":INITIAL_COHORT"
    schedule = shared.seal({"schedule_id": schedule_id, "object_id": object_id,
        "context_sha256": context["context_sha256"], "status": "complete", "events": [],
        "initial_cohort_id": cohort, "final_cohort_id": cohort, "service_life": life,
        "source_ref": {"evidence_kind": "mas_replacement_schedule", "record_id": schedule_id, **_pin(evidence_raw)},
        "source_derivation_evidence": identity, "calendar_derivation": derivation,
        "authoring_state": "determinate_actual_source_input_preparation_not_owner_admission",
        "complete_means": "calendar_is_determinate_not_owner_acceptance",
        "shared_consumers": ["environmental_performance_screening_agent:B4", "economic_performance_screening_agent:replacement_expenditure"]},
        "schedule_sha256")
    shared.validate_schedule(schedule, context, object_id)
    return schedule


def _context(template: dict, profile: dict, profile_pin: dict, project_pin: dict, capture_pin: dict, shared) -> dict:
    context = copy.deepcopy(template)
    context.pop("context_sha256")
    context.pop("source_scenario_binding_ref", None)
    context["retained_lifecycle_context_ref"] = copy.deepcopy(template["project_context_ref"])
    context["project_context_id"] = project_pin["record_id"]
    context["project_context_ref"] = {"evidence_kind": "mas_project_context", "record_id": project_pin["record_id"],
                                      "bytes": project_pin["bytes"], "sha256": project_pin["sha256"]}
    context["snapshot_id"] = "sha256:" + capture_pin["sha256"]
    binding = profile["source_LCIA_method_binding"]
    context["method_id"] = binding["source_method_marker"]
    context["source_method_binding"] = {"source_method_label": binding["source_method_marker"],
        "source_indicator_label": binding["source_indicator"], "consumer_indicator_alias": "GWP-total",
        "source_metadata_ref": {**copy.deepcopy(profile_pin), "json_pointer": "/source_LCIA_method_binding"},
        "complete_official_LCIA_method_identity": binding["complete_official_LCIA_method_identity"],
        "MAS_algorithm_id": "selected_env_calculation:native_volume_times_intensity",
        "local_key_role": "source_binding_identity_not_official_method_id_or_palette_partition",
        "cross_product_common_LCIA_identity_established": False, "scientific_comparability_granted": False}
    context["scenario_identity_role"] = "retained_human_lifecycle_scenario_same_slot_same_native_volume_trial"
    context["source_scenario_binding"] = {"state": "exact_selected_source_scenarios_retained_for_preparation",
        "source_profile_pin": copy.deepcopy(profile_pin), "json_pointer": "/common_ENV/factors",
        "new_scenario_choice_made": False, "project_owner_acceptance_created": False}
    context = shared.seal(context, "context_sha256")
    shared.validate_context(context)
    return context


def prepare_env_candidate_slot_inputs(*, project_context: dict | None = None) -> dict[str, Any]:
    """Return deterministic actual inputs for CORE002 and INSL002/003/004.

    No ENV impact/result function, owner endpoint, Store, model or host is called.
    Runtime adapters receive real positive inputs; current qualification is a
    separate explicit record, never inferred from static transport flags.
    """
    helpers, helper_pins = _helpers()
    shared = helpers["shared_env_evaluator_candidate"]
    _read_software(_NATIVE_HELPER)
    inventory = json.loads(_read(_INVENTORY))
    _need(inventory["release_id"] == _RELEASE_ID and inventory["scientific_use_allowed"] is False,
          "EXACT_STATIC_RELEASE_BOUNDARY_REQUIRED")
    manifest_raw, manifest_pin = _registered_file(inventory, "bundle", "RELEASE_MANIFEST_R1.json")
    manifest = json.loads(manifest_raw)
    _need(manifest["calculation_consumption_allowed"] is False, "STATIC_CONSUMPTION_FLAG_CHANGED")
    index_raw, index_pin = _registered_file(inventory, "bundle", "MEMBER_INDEX_R1.json")
    index = json.loads(index_raw)
    facts = {slot: json.loads(_read(pin)) for slot, pin in _FACTS.items()}
    project, project_pin = _project_context(project_context)
    observation_pin = copy.deepcopy(native_quantities.OBSERVATION_PIN)
    observation_raw = _read(observation_pin, _RUNTIME)
    capture = json.loads(observation_raw)
    ledger = {item["slot"]: item for item in native_quantities._native_ledger(capture)}
    candidates = []
    for slot, member_id, selected in _MEMBERS:
        index_rows = [row for row in index["members"] if row["record_id"] == member_id]
        _need(len(index_rows) == 1, "SELECTED_PACKAGE_MEMBER_MISSING:" + member_id)
        index_row = index_rows[0]
        member_raw, member_pin = _registered_file(inventory, "bundle", index_row["member"]["path"])
        member = json.loads(member_raw)
        _need(member["scientific_use_allowed"] is False and member["mode_id"] == "material_mode" and
              member["canonical_slot_id"] == facts[slot]["target_slot"]["canonical_slot_id"],
              "EXACT_MEMBER_SLOT_AND_QUALIFICATION_REQUIRED")
        payload_raw, payload_pin = _registered_file(inventory, "bundle", member["source_payload"]["path"])
        _need(_pin(payload_raw) == {key: member["source_payload"][key] for key in ("bytes", "sha256")},
              "MEMBER_PAYLOAD_PIN_DRIFT")
        payload = json.loads(payload_raw)
        profile_raw, profile_pin = _registered_file(inventory, "external_evidence", payload["environment"]["source_profile"]["path"])
        _need(_pin(profile_raw) == {key: payload["environment"]["source_profile"][key] for key in ("bytes", "sha256")},
              "PAYLOAD_PROFILE_PIN_DRIFT")
        profile = json.loads(profile_raw, parse_float=str)
        _need(profile["identity"]["permanent_id"] == member_id and
              profile["common_ENV"]["selected_C_modules"] == profile["native_volume_consumer_mapping"]["selected_C_modules"] == selected,
              "EXACT_PROFILE_IDENTITY_AND_SELECTED_MODULES_REQUIRED")
        _, projection_pin = _registered_file(inventory, "external_evidence", "evidence/" + member_id + "_NATIVE_VOLUME_INPUT.json")
        _need({key: projection_pin[key] for key in ("bytes", "sha256")} ==
              {key: profile["native_volume_consumer_mapping"]["native_volume_input"][key] for key in ("bytes", "sha256")},
              "RETAINED_NATIVE_PROJECTION_PIN_DRIFT")
        validation, _ = _source_validation(profile, profile_raw, profile_pin, member_id, selected, helpers)
        source_ref = {"release_id": _RELEASE_ID, "member_record_id": member_id, "member_sha256": member_pin["sha256"]}
        local = facts[slot]
        native = ledger[slot]
        volume = native["native_volume_observation"]
        native_quantity = {**copy.deepcopy(volume), "si_lexeme": volume["si"]["lexeme"],
            "material": copy.deepcopy(native["material"]), "quantity_grain": native["quantity_grain"],
            "source_pointer": native["source_pointer"] + "/volume", "capture_pin": copy.deepcopy(observation_pin),
            "per_layer_quantity_allocation": False}
        context = _context(local["included_uses"][0]["use"]["input_context"], profile, profile_pin, project_pin, observation_pin, shared)
        instance = {**copy.deepcopy(local["scope"]), "slot_instance_id": local["target_slot"]["slot_instance_id"],
            "canonical_slot_id": member["canonical_slot_id"], "document_id": capture["observation"]["document"]["unique_id"],
            "element_id": capture["observation"]["wall"]["unique_id"], "material_id": native["material"]["unique_id"],
            "source_capture_sha256": observation_pin["sha256"]}
        identity = {"source_ref": source_ref, "profile_pin": profile_pin, "instance_identity": instance,
                    "native_quantity": native_quantity, "context_sha256": context["context_sha256"]}
        own_use_key = "MAS_PREPARED_SLOT_SCENARIO_" + shared.digest(identity)
        object_id = "MAS_PREPARED_SLOT_OBJECT_" + shared.digest({"own_use_key": own_use_key})
        quantity_evidence = "native-capture:" + observation_pin["sha256"] + "#" + native_quantity["source_pointer"] + "/si/lexeme"
        reconciliation = {"schema_version": "mas-quantity-reconciliation/1.0", "conversion_route": "identity",
            "source_quantity": {"value": volume["si"]["lexeme"], "unit": "m3", "evidence_id": quantity_evidence},
            "converted_quantity": {"value": volume["si"]["lexeme"], "unit": "m3"},
            "declared_reference_flow": {"value": "1", "unit": "m3",
                "evidence_id": "source-profile:" + profile_pin["sha256"] + "#/common_ENV/factors/A1-A3/selected_factor/reference_flow"},
            "declared_unit_count": volume["si"]["lexeme"], "parameters": [], "status": "compatible_for_exact_declared_use"}
        helpers["selected_env_calculation"].reconcile_quantity(reconciliation)
        schedule = _schedule(profile, source_ref, context, object_id, helpers)
        factors = {}
        for module_id in ("A1-A3", "C3", "C4"):
            if module_id not in validation["factors"]:
                selected_factor = profile["common_ENV"]["factors"][module_id]["selected_factor"]
                factors[module_id] = {"status": "not_declared", "value": None,
                    "reason": selected_factor.get("reason", selected_factor["state"]),
                    "source_status": selected_factor["state"], "source_ref": copy.deepcopy(source_ref),
                    "source_profile_pointer": "/common_ENV/factors/" + module_id}
                continue
            validated = validation["factors"][module_id]
            factors[module_id] = {"status": "available", "value": validated["value_original_literal"],
                "unit": "kgCO2eq", "raw_unit": "kgCO2eq/m3", "indicator": "GWP-total", "source_module": module_id,
                "declared_reference_flow": {"value": "1", "unit": "m3"}, "method_id": context["method_id"],
                "scenario_id": context["scenario_id"], "source_ref": copy.deepcopy(source_ref),
                "source_profile_pointer": "/common_ENV/factors/" + module_id,
                "origin": validated["origin"], "factor_conversion_route": "none_native_source", "factor_arithmetic_performed": False,
                "native_source_binding": {"permanent_material_id": member_id, "profile_ref": copy.deepcopy(profile_pin),
                    "source_record_pin": copy.deepcopy(profile["source_record"]), "selected_C_modules": list(selected),
                    "validated_native_factor": copy.deepcopy(validated)}}
        factors["D"] = {"status": "unavailable", "value": None, "source_ref": copy.deepcopy(source_ref),
            "reason": "D_EVENT_MAPPING_OR_APPLICABILITY_UNRESOLVED" if validation["D"].get("value_original_literal") is not None
                      else profile["common_ENV"]["factors"]["D"]["selected_factor"]["state"],
            "raw_selected_source_factor": copy.deepcopy(profile["common_ENV"]["factors"]["D"]["selected_factor"]),
            "summed_or_netted": False, "main_ENV_blocking": False}
        coverage, _ = helpers["unified_native_source_assembler_candidate"].bound_C_coverage_candidate(profile, profile_pin)
        obj = shared.seal({"object_id": object_id, "context_sha256": context["context_sha256"],
            "record_grain": "per_instance_wall_material_aggregate", **{key: instance[key] for key in ("document_id", "element_id", "material_id")},
            "quantity_basis": {**{key: instance[key] for key in ("document_id", "element_id", "material_id")},
                "source_grain": "wall_material_aggregate", "allocation": "not_allocated_to_layers",
                "source_quantity_evidence_id": quantity_evidence}, "quantity_reconciliation": reconciliation,
            "replacement_schedule": schedule, "selected_C_modules": list(selected), "C_coverage": coverage,
            "factors": factors, "native_D_source_trace": validation["D"]}, "object_sha256")
        shared.resolve_C_coverage(obj)
        event_input_scopes = [{"event_id": object_id + ":INITIAL_PRODUCTION", "year": 0,
            "kind": "initial_production_input", "cohort_id": schedule["initial_cohort_id"],
            "source_modules": ["A1-A3"], "native_volume_lexeme": volume["si"]["lexeme"], "quantity_unit": "m3",
            "factor_pointers": ["/input_object/factors/A1-A3"], "impact_value": None},
            {"event_id": object_id + ":MODELED_FINAL_RETIREMENT", "year": 50,
             "kind": "modeled_retirement_of_remaining_product_not_exact_RSL", "cohort_id": schedule["final_cohort_id"],
             "source_modules": list(selected), "native_volume_lexeme": volume["si"]["lexeme"], "quantity_unit": "m3",
             "factor_pointers": ["/input_object/factors/" + module_id for module_id in selected], "impact_value": None}]
        candidates.append({"slot": slot, "member_record_id": member_id, "source_ref": source_ref,
            "own_use_key": own_use_key, "own_use_status": "actual_source_inputs_prepared_not_owner_admitted",
            "object_id": object_id, "object_identity": copy.deepcopy(member["object_identity"]), "instance_identity": instance,
            "source_pins": {"member": member_pin, "source_payload": payload_pin, "source_profile": profile_pin,
                "retained_native_volume_projection": projection_pin, "source_record_trace_only": copy.deepcopy(profile["source_record"])},
            "native_quantity": native_quantity, "context": context, "input_object": obj, "source_validation": validation,
            "event_input_scopes": event_input_scopes,
            "B4_input_scope": {"replacement_events": [], "source_modules": ["A1-A3", *selected],
                "quantity_rule": "full_like_for_like_initial_quantity", "factor_rule": "explicit_same_selected_factors_each_event",
                "event_allocation": "replacement_production_plus_removed_product_selected_C_once_per_replacement",
                "schedule_sha256": schedule["schedule_sha256"], "impact_value": None},
            "D_input_scope": {"raw_selected_source_factor": copy.deepcopy(profile["common_ENV"]["factors"]["D"]["selected_factor"]),
                "included_in_cumulative_GWP": False, "event_value": None,
                "event_use_status": "unavailable", "reason": factors["D"]["reason"], "main_ENV_blocking": False},
            "qualification": copy.deepcopy(_NO_GRANTS), "fixture_only": False, "actual_source_preparation": True,
            "permitted_use": "HOAI_LPH_1_3_same_slot_same_native_volume_early_screening_scenario",
            "limits": {"equal_functional_performance_claimed": False, "functional_thickness_changed": False,
                "density_or_extra_thickness_multiplied": False, "construction_admission_created": False,
                "source_quantity_basis": copy.deepcopy(profile["quantity_basis"]),
                "source_service_life_scope": profile["service_life"]["value"]["Scope limits"],
                "source_decision_perspectives": copy.deepcopy(profile.get("decision_perspectives"))},
            "missing_inputs": [{"path": "/candidates/" + member_id + "/qualified_owner_input_binding",
                "owner": "MAS_owning_ENV_entry", "code": "PREPARED_INPUT_NOT_BOUND_TO_CURRENT_OWNER_ISSUANCE",
                "required_owner_entry_fields": ["request_raw", "original_input_raw", "supplement_raw", "evidence_items", "item_roles"],
                "installed_entry": "LocalProjectBaselineEntry.start_baseline(scientific_inputs)",
                "minimum_action": "Bind this exact context/object/source/native quantity tuple to the owning ENV scientific_inputs envelope and its exact request/owner archive seam; retain static source flags and existing review evidence."}]})
    originals = [{"slot": slot, "member_key": facts[slot]["included_uses"][0]["member_key"],
                  "own_use_key": facts[slot]["included_uses"][0]["own_use_key"],
                  "reference": copy.deepcopy(facts[slot]["included_uses"][0]["use"]["reference"]),
                  "result_recomputed": False, "selection_facts_pin": copy.deepcopy(_FACTS[slot])} for slot in ("CORE", "INSL")]
    result = {"schema_version": "mas-env-candidate-slot-inputs/0.1-source-preparation",
        "status": "four_actual_source_candidate_inputs_prepared", "release_id": _RELEASE_ID,
        "source_inventory_pin": copy.deepcopy(_INVENTORY), "manifest_pin": manifest_pin, "index_pin": index_pin,
        "producer_commit": inventory["producer_commit"], "project_context": project, "project_context_pin": project_pin,
        "native_observation_pin": observation_pin, "helper_source_pins": [*helper_pins, copy.deepcopy(_NATIVE_HELPER)],
        "candidates": candidates, "original_result_refs": originals, "cumulative_GWP_results": None,
        "qualification": copy.deepcopy(_NO_GRANTS), "fixture_only": False, "actual_source_preparation": True,
        "available_package_boundary": {"CORE": ["M-EW-CORE-001", "M-EW-CORE-002"],
                                       "INSL": ["M-EW-INSL-001", "M-EW-INSL-002", "M-EW-INSL-003", "M-EW-INSL-004"],
                                       "missing_or_unselected_pool_members_added": False},
        "effects": {"ENV_called": False, "ENV_impact_calculation_called": False, "Store_constructed": False,
                    "original_results_recomputed": False, "host_called": False, "current_pointer_changed": False}}
    return {**result, "preparation_id": "env-candidate-slot-inputs-sha256:" + shared.digest(result)}
