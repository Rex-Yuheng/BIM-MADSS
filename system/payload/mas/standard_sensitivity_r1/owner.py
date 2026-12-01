"""Methods composed into the existing serial LifecycleCostOwner, not an Owner.

All persistence, intent recovery and native admission remain on that same
controller and its OriginalStoreLCCOperations port. GET serves published bytes.
"""
from __future__ import annotations

import copy
import hashlib
from pathlib import Path

from .contracts import METHOD, FIXED_METHOD, FIXED_BASIS, REGIONAL_METHOD, RELATIVE_METHOD, digest, need
from .fixed_initial import plan_fixed_initial
from .maintenance import plan_primary_maintenance
from .profiles import list_standard_profiles, resolve_standard_profile
from .primary_lcc import RESULT_METHOD, FIXED_RESULT_METHOD, evaluate_primary_lcc, evaluate_standard_scenario
from .regional import (RESULT_METHOD as REGIONAL_RESULT_METHOD, RELATIVE_RESULT_METHOD, qualify_factor, validate_operands,
    result_qualification, result_region_view, qualify_source_price_scope, validate_source_price_operands,
    source_price_report, qualify_owner_source_price_scope)


def _domain(ref):
    return {"record_id": ref["relative_path"], "bytes": ref["bytes"], "sha256": ref["sha256"]}


class StandardSensitivityOwnerMethods:
    @staticmethod
    def _standard_identity(command):
        return {"scenario_id": command["scenario_id"], "scenario_version": command["scenario_version"],
            "baseline_result_ref": {"result_id": command["baseline_result_id"], "sha256": command["baseline_result_sha256"]}}

    def _assert_standard_source(self):
        if self.service.fixture_only:
            return
        authority = self.service.pipeline_authority
        root = authority.root.resolve()
        for name in ("__init__.py", "contracts.py", "profiles.py", "planning.py", "maintenance.py", "fixed_initial.py", "regional.py", "relative.py", "primary_lcc.py", "owner.py"):
            path = Path(__file__).resolve().parent / name
            need(path.is_relative_to(root), "STANDARD_SENSITIVITY_SOURCE_ORIGIN_REQUIRED")
            relative = path.relative_to(root).as_posix()
            rows = [row for row in authority.policy["source_files"] if row.get("relative_path") == relative]
            raw = authority.sources.raw.get(relative)
            need(len(rows) == 1 and type(raw) is bytes and len(raw) == rows[0]["bytes"] and
                 hashlib.sha256(raw).hexdigest() == rows[0]["sha256"],
                 "STANDARD_SENSITIVITY_EXECUTING_SOURCE_NOT_OWNER_BOUND")

    def _primary_method(self, cap):
        extension = cap.get("primary_maintenance")
        need(type(extension) is dict and extension.get("method_id") in (METHOD, FIXED_METHOD, REGIONAL_METHOD, RELATIVE_METHOD),
             "PRIMARY_MAINTENANCE_NEW_MAIN_METHOD_USE_REQUIRED")
        self._assert_standard_source()
        reference = extension.get("method_use_ref")
        qualified = self._bound_data(reference)
        relative = extension["method_id"] == RELATIVE_METHOD
        regional = extension["method_id"] in (REGIONAL_METHOD, RELATIVE_METHOD)
        fixed = extension["method_id"] in (FIXED_METHOD, REGIONAL_METHOD, RELATIVE_METHOD)
        version = "4.0" if relative else "3.0" if regional else "2.0" if fixed else "1.0"
        decision = "accepted_relative_regional_fixed_initial_install_scaffold_maintenance_main_lcc" if relative else "accepted_regional_fixed_initial_install_scaffold_maintenance_main_lcc" if regional else "accepted_fixed_initial_install_scaffold_maintenance_main_lcc" if fixed else "accepted_primary_kg300_maintenance_main_lcc"
        need(qualified.get("schema_version") == "mas-primary-maintenance-method-qualification/" + version and
             qualified.get("decision") == decision and
             qualified.get("method_id") == extension["method_id"] and qualified.get("purpose") == "main_lcc" and
             qualified.get("annual_fraction_lexeme") == "0.001" and qualified.get("study_period_years") == 50 and
             qualified.get("eligible_basis") == (FIXED_BASIS if fixed else "attributable_in_scope_KG300_year0_net_cost") and
             (not fixed or (qualified.get("fixed_within_frozen_assessment") is True and
                            qualified.get("later_events_reset_base") is False)) and
             (not regional or qualified.get("regional_factor_rule") == "qualified_same_scope_common_positive_factor_at_main_lcc_total_once") and
             qualified.get("numeric_policy") == "exact_fraction_annual_basis_then_original_nominal_decimal60_half_even",
             "PRIMARY_MAINTENANCE_EXACT_NEW_MAIN_METHOD_QUALIFICATION_REQUIRED")
        if relative:
            from .relative import CLOCK
            need(qualified.get("study_clock") == CLOCK and qualified.get("calendar_dates_required") is False and
                 qualified.get("building_price_index_required") is False,
                 "PRIMARY_MAINTENANCE_EXACT_RELATIVE_CLOCK_METHOD_QUALIFICATION_REQUIRED")
        return extension

    def _owned_standard_profile(self, cap, scenario_id, scenario_version):
        extension = self._primary_method(cap)
        definition = resolve_standard_profile(scenario_id, scenario_version)
        rows = [row for row in extension.get("standard_profiles", []) if
            row.get("scenario_id") == scenario_id and row.get("scenario_version") == scenario_version]
        need(len(rows) == 1, "STANDARD_SENSITIVITY_EXACT_OWNED_PROFILE_BINDING_REQUIRED")
        row = rows[0]
        profile = self._bound_data(row["profile_ref"])
        qualified = self._bound_data(row["qualification_ref"])
        fixed = definition["method_id"] in (FIXED_METHOD, REGIONAL_METHOD, RELATIVE_METHOD)
        version = "4.0" if definition["method_id"] == RELATIVE_METHOD else "3.0" if definition["method_id"] == REGIONAL_METHOD else "2.0" if fixed else "1.0"
        need(profile == definition and definition["method_id"] == extension["method_id"] and
             qualified.get("schema_version") == "mas-standard-sensitivity-profile-qualification/" + version and
             qualified.get("decision") == "accepted_exact_standard_profile" and qualified.get("method_id") == definition["method_id"] and
             qualified.get("purpose") == "main_lcc" and qualified.get("profile_sha256") == row["profile_ref"]["sha256"] and
             qualified.get("scenario_id") == scenario_id and qualified.get("scenario_version") == scenario_version,
             "STANDARD_SENSITIVITY_EXACT_ACCEPTED_PROFILE_REQUIRED")
        return definition, copy.deepcopy(row)

    def _primary_inputs(self, cap, selected, economic_profile):
        extension = self._primary_method(cap)
        # Main evaluation selects a versioned profile, never a numeric default.
        choice = extension.get("main_standard_profile")
        need(type(choice) is dict and set(choice) == {"scenario_id", "scenario_version"},
             "PRIMARY_MAINTENANCE_EXPLICIT_MAIN_PROFILE_SELECTION_REQUIRED")
        profile, profile_row = self._owned_standard_profile(cap, **choice)
        need(profile["annual_growth_rate_lexeme"] == economic_profile["profile"]["annual_growth_rate"] and
             profile["annual_discount_rate_lexeme"] == economic_profile["profile"]["annual_discount_rate"],
             "PRIMARY_MAINTENANCE_MAIN_PROFILE_AND_SAVED_ECONOMIC_PROFILE_CONFLICT")
        command = selected["command"]
        if profile["method_id"] in (FIXED_METHOD, REGIONAL_METHOD, RELATIVE_METHOD):
            runtime = self._runtime_scope_inputs(selected) if selected.get("_runtime_event_ref") is not None else None
            return self._fixed_initial_inputs(cap, extension, command, profile, profile_row, economic_profile, runtime=runtime,
                frozen_context=selected.get("_source_price_frozen_context"))
        rows = [row for row in extension.get("basis_bindings", []) if row.get("freeze_ref") == command["freeze_ref"] and
                row.get("instance_refs") == command["instance_refs"]]
        need(len(rows) == 1, "PRIMARY_MAINTENANCE_EXACT_FROZEN_KG300_BASIS_BINDING_REQUIRED")
        row = rows[0]
        basis = self._bound_data(row["basis_ref"])
        qualification = self._bound_data(row["qualification_ref"])
        need(qualification.get("schema_version") == "mas-primary-maintenance-basis-qualification/1.0" and
             qualification.get("decision") == "accepted_exact_KG300_year0_net_basis" and
             qualification.get("method_id") == METHOD and qualification.get("purpose") == "main_lcc" and
             qualification.get("basis_sha256") == row["basis_ref"]["sha256"] and
             qualification.get("freeze_ref") == command["freeze_ref"] and
             qualification.get("instance_refs") == command["instance_refs"] and
             basis.get("freeze_ref") == command["freeze_ref"] and basis.get("instance_refs") == command["instance_refs"],
             "PRIMARY_MAINTENANCE_ACCEPTED_EXACT_FROZEN_BASIS_REQUIRED")
        need(basis.get("valuation_date") == economic_profile["profile"]["valuation_date"],
             "PRIMARY_MAINTENANCE_YEAR0_AND_ECONOMIC_VALUATION_DATE_MISMATCH")
        need(cap.get("required_categories", {}).get("maintenance", {}).get("state") == "required",
             "PRIMARY_MAINTENANCE_MAIN_CATEGORY_REQUIREMENT_MUST_BE_EXPLICIT")
        # Monetary eligibility is evidence, not an inference from Mittel or an
        # installation/scaffold label. Both exact mapping and partition replay.
        for field in ("kg300_attribution_ref", "nonoverlap_coverage_ref"):
            local = basis.get(field)
            need(type(local) is dict and "relative_path" in local,
                 "PRIMARY_MAINTENANCE_ACCEPTED_KG300_ATTRIBUTION_AND_NONOVERLAP_REQUIRED")
            self._bound_data(local)
        plan_basis = copy.deepcopy(basis)
        plan_basis["basis_ref"] = _domain(row["basis_ref"])
        for field in ("kg300_attribution_ref", "nonoverlap_coverage_ref"):
            plan_basis[field] = _domain(basis[field])
        details = []
        for item in row.get("detailed_plans", []):
            data = self._bound_data(item["data_ref"])
            qualified = self._bound_data(item["qualification_ref"])
            need(qualified.get("decision") == "accepted_exact_primary_maintenance_detailed_plan" and
                 qualified.get("method_id") == METHOD and qualified.get("data_sha256") == item["data_ref"]["sha256"] and
                 qualified.get("freeze_ref") == command["freeze_ref"] and
                 qualified.get("instance_refs") == command["instance_refs"],
                 "PRIMARY_MAINTENANCE_DETAILED_PLAN_EXACT_MAIN_USE_REQUIRED")
            details.append({**copy.deepcopy(data), "plan_ref": _domain(item["data_ref"]),
                "qualification_ref": _domain(item["qualification_ref"])})
        plan = plan_primary_maintenance(basis=plan_basis, profile=profile, detailed_plans=details)
        need(plan.get("status") == "prepared_for_original_owner_qualification", plan.get("reason", "PRIMARY_MAINTENANCE_PLAN_UNAVAILABLE"))
        refs = [extension["method_use_ref"], profile_row["profile_ref"], profile_row["qualification_ref"],
            row["basis_ref"], row["qualification_ref"], basis["kg300_attribution_ref"], basis["nonoverlap_coverage_ref"]]
        for item in row.get("detailed_plans", []):
            refs.extend((item["data_ref"], item["qualification_ref"]))
        return {"profile": profile, "profile_binding": profile_row, "plan": plan, "evidence_refs": copy.deepcopy(refs),
            "binding": {"method_use_ref": copy.deepcopy(extension["method_use_ref"]), "profile_binding": profile_row,
                "basis_binding": copy.deepcopy(row), "plan_sha256": plan["plan_sha256"]},
            "ENV_result_refs": copy.deepcopy(row.get("ENV_result_refs", []))}

    def _fixed_initial_inputs(self, cap, extension, command, profile, profile_row, economic_profile, *, runtime=None, frozen_context=None):
        need(cap.get("required_categories", {}).get("maintenance", {}).get("state") == "required",
             "PRIMARY_MAINTENANCE_MAIN_CATEGORY_REQUIREMENT_MUST_BE_EXPLICIT")
        rows = [row for row in extension.get("frozen_scope_bindings", []) if
            row.get("freeze_ref") == command["freeze_ref"] and row.get("instance_refs") == command["instance_refs"]]
        need(len(rows) <= 1, "FIXED_INITIAL_BASE_AMBIGUOUS_FROZEN_SCOPE_BINDING")
        scoped = copy.deepcopy(rows[0]) if rows else {}
        if runtime is not None:
            need(scoped.get("study_clock") in (None, runtime["study_clock"]),
                 "LCC_RUNTIME_AND_HISTORICAL_SCOPE_CLOCK_CONFLICT")
            scoped["study_clock"] = copy.deepcopy(runtime["study_clock"])
        if profile["method_id"] == RELATIVE_METHOD:
            from .relative import CLOCK, validate_clock
            validate_clock(economic_profile["profile"])
            need(scoped.get("study_clock") == CLOCK,
                 "LCC_EXPLICIT_ACTUAL_FROZEN_NEW_DESIGN_CLOCK_BINDING_REQUIRED")
        refs = [extension["method_use_ref"], profile_row["profile_ref"], profile_row["qualification_ref"]]
        inclusions, details = [], []
        for field, target, decision in (("initial_service_coverage_refs", inclusions, "accepted_exact_initial_service_inclusion_coverage"),
                ("detailed_plans", details, "accepted_exact_primary_maintenance_detailed_plan")):
            for item in scoped.get(field, []):
                data = self._bound_data(item["data_ref"])
                qualified = self._bound_data(item["qualification_ref"])
                need(qualified.get("decision") == decision and qualified.get("method_id") == profile["method_id"] and
                     qualified.get("data_sha256") == item["data_ref"]["sha256"] and
                     qualified.get("freeze_ref") == command["freeze_ref"] and
                     qualified.get("instance_refs") == command["instance_refs"],
                     "FIXED_INITIAL_BASE_EXACT_OWNED_COVERAGE_OR_DETAILED_PLAN_REQUIRED")
                refs.extend((item["data_ref"], item["qualification_ref"]))
                if field == "initial_service_coverage_refs":
                    for binding in data["included_service_bindings"]:
                        target.append({**copy.deepcopy(binding), "evidence_refs": [_domain(item["data_ref"]), _domain(item["qualification_ref"])]})
                else:
                    target.append({**copy.deepcopy(data), "plan_ref": _domain(item["data_ref"]),
                        "qualification_ref": _domain(item["qualification_ref"])})
        # No user amount or remembered cost classification supplies B0. The
        # exact original kernel cashflows are available only at evaluation.
        regional, source_price_scope = None, None
        selector = scoped.get("monetary_scope")
        owner_selector = extension.get("monetary_scope")
        if owner_selector is not None:
            need(selector is None and "regional_factor" not in scoped and profile["method_id"] == RELATIVE_METHOD,
                 "LCC_SOURCE_PRICE_SCOPE_REFUSES_REGIONAL_FACTOR")
            from material_pipeline_integration_r1.lcc_contracts_r1 import bound_token
            ft = bound_token("freeze", command["freeze_ref"])
            objects = sorted(key for key, value in self.objects.items() if value.get("freeze_token") == ft)
            need(type(owner_selector) is dict and set(owner_selector) == {"method_id", "method_ref"},
                 "LCC_EXPLICIT_SOURCE_PRICE_MONETARY_SCOPE_SELECTOR_REQUIRED")
            source_price_scope = qualify_owner_source_price_scope(selector=owner_selector,
                method=self._bound_data(owner_selector["method_ref"]), runtime=runtime, command=command,
                scope_object_tokens=objects, study_clock=scoped.get("study_clock"),
                frozen_context=frozen_context, economic_profile=economic_profile["profile"])
            refs.extend((owner_selector["method_ref"], source_price_scope["data_ref"]))
        elif selector is not None:
            need(type(selector) is dict and set(selector) == {"method_id", "method_ref", "data_ref", "qualification_ref"},
                 "LCC_EXPLICIT_SOURCE_PRICE_MONETARY_SCOPE_SELECTOR_REQUIRED")
            need(profile["method_id"] == RELATIVE_METHOD and "regional_factor" not in scoped,
                 "LCC_SOURCE_PRICE_SCOPE_REFUSES_REGIONAL_FACTOR")
            from material_pipeline_integration_r1.lcc_contracts_r1 import bound_token
            ft = bound_token("freeze", command["freeze_ref"])
            objects = sorted(key for key, value in self.objects.items() if value.get("freeze_token") == ft)
            source_price_scope = qualify_source_price_scope(selector=selector,
                method=self._bound_data(selector["method_ref"]), data=self._bound_data(selector["data_ref"]),
                qualification=self._bound_data(selector["qualification_ref"]), command=command,
                scope_object_tokens=objects, study_clock=scoped.get("study_clock"),
                frozen_context=frozen_context, economic_profile=economic_profile["profile"])
            refs.extend(selector[key] for key in ("method_ref", "data_ref", "qualification_ref"))
        elif profile["method_id"] in (REGIONAL_METHOD, RELATIVE_METHOD):
            regional = self._regional_inputs(scoped, command, economic_profile)
            refs.extend((regional["data_ref"], regional["qualification_ref"], *regional["source_refs"]))
        recipe = {"method_id": profile["method_id"], "freeze_ref": copy.deepcopy(command["freeze_ref"]),
            "instance_refs": copy.deepcopy(command["instance_refs"]),
            "valuation_date": economic_profile["profile"]["valuation_date"],
            "inclusion_bindings": inclusions, "detailed_plans": details}
        if profile["method_id"] == RELATIVE_METHOD:
            recipe["study_clock"] = copy.deepcopy(CLOCK)
        return {"profile": profile, "profile_binding": profile_row, "fixed_initial_recipe": recipe, "regional_binding": regional,
            **({"source_price_scope": source_price_scope} if source_price_scope is not None else {}),
            "evidence_refs": copy.deepcopy(refs), "binding": {
                "method_use_ref": copy.deepcopy(extension["method_use_ref"]), "profile_binding": profile_row,
                "frozen_scope_binding": copy.deepcopy(scoped), "recipe_sha256": digest(recipe),
                **({"runtime_input_ref": copy.deepcopy(runtime["record_ref"])} if runtime is not None else {}),
                **({"regional_factor_binding": copy.deepcopy(regional)} if regional is not None else {})},
            "ENV_result_refs": copy.deepcopy(scoped.get("ENV_result_refs", []))}

    def _regional_inputs(self, scoped, command, economic_profile):
        from material_pipeline_integration_r1.lcc_contracts_r1 import bound_token
        item = scoped.get("regional_factor")
        need(type(item) is dict and set(item) == {"data_ref", "qualification_ref"},
             "LCC_QUALIFIED_REGIONAL_FACTOR_BINDING_REQUIRED_NO_DEFAULT")
        data = self._bound_data(item["data_ref"])
        qualified = self._bound_data(item["qualification_ref"])
        ft = bound_token("freeze", command["freeze_ref"])
        objects = sorted(key for key, value in self.objects.items() if value.get("freeze_token") == ft)
        factor = qualify_factor(data=data, qualification=qualified, data_ref=item["data_ref"],
            qualification_ref=item["qualification_ref"], freeze_ref=command["freeze_ref"],
            instance_refs=command["instance_refs"], scope_object_tokens=objects,
            valuation_date=economic_profile["profile"]["valuation_date"],
            study_clock=scoped.get("study_clock") if economic_profile["profile"].get("time_basis") == "relative_study_years" else None)
        for ref in factor["source_refs"]:
            self._bound_data(ref)
        return factor

    def _validate_regional_operands(self, operands, primary):
        if primary.get("source_price_scope") is not None:
            need(primary.get("regional_binding") is None, "LCC_SOURCE_PRICE_SCOPE_REFUSES_REGIONAL_FACTOR")
            return validate_source_price_operands(operands, primary["source_price_scope"], self.services)
        need(primary["profile"]["method_id"] == RELATIVE_METHOD,
             "LCC_CURRENT_REGIONAL_METHOD_REQUIRED_LEGACY_SCOPE_READ_ONLY")
        validate_operands(operands, primary["regional_binding"])

    def _evaluate_primary(self, operands, primary):
        from lcc_service_cashflow_r1.kernel import evaluate_lcc
        if primary["profile"]["method_id"] == RELATIVE_METHOD:
            from .relative import evaluate_relative_lcc
            original = evaluate_relative_lcc(**operands,
                **({"allow_unavailable_services": True, "source_price_reporting": True}
                   if primary.get("source_price_scope") is not None else {}))
        else:
            original = evaluate_lcc(**operands)
        if primary["profile"]["method_id"] in (FIXED_METHOD, REGIONAL_METHOD, RELATIVE_METHOD):
            recipe = primary["fixed_initial_recipe"]
            try:
                plan = plan_fixed_initial(original_result=original, profile=primary["profile"],
                    scope_object_tokens=list(operands["owner_context"]["object_bindings"]),
                    inclusion_bindings=recipe["inclusion_bindings"], detailed_plans=recipe["detailed_plans"])
            except ValueError as error:
                missing_basis = {
                    "FIXED_INITIAL_BASE_QUALIFIED_MATERIAL_INSTALLATION_COST_REQUIRED",
                    "FIXED_INITIAL_BASE_INITIAL_EVENT_COVERAGE_OR_ACCESS_DECISION_UNAVAILABLE",
                    "FIXED_INITIAL_BASE_UNAVAILABLE_OVERLAP_UNKNOWN",
                    "FIXED_INITIAL_BASE_POSSIBLY_BUNDLED_ACCESS_NEEDS_EXACT_COVERAGE_BINDING"}
                if primary.get("source_price_scope") is None or str(error) not in missing_basis:
                    raise
                return self._finish_primary_result(
                    source_price_report(original, primary["source_price_scope"], primary["profile"],
                        maintenance_unavailable=str(error)), primary)
            need(plan["valuation_date"] == recipe["valuation_date"], "FIXED_INITIAL_BASE_ACCEPTED_VALUATION_DATE_MISMATCH")
        else:
            plan = primary["plan"]
        result = evaluate_primary_lcc(original_result=original, profile=primary["profile"],
            plan=plan, evidence_refs=primary["evidence_refs"], regional_binding=primary.get("regional_binding"),
            **({"source_price_scope": primary["source_price_scope"]} if primary.get("source_price_scope") is not None else {}))
        return self._finish_primary_result(result, primary)

    @staticmethod
    def _finish_primary_result(result, primary):
        result["ENV_result_refs"] = copy.deepcopy(primary["ENV_result_refs"])
        # ENV refs are part of the saved result identity, never appended after
        # a supposedly final hash without re-sealing it.
        result.pop("result_id", None); result.pop("result_sha256", None)
        result["result_sha256"] = digest(result)
        prefix = ("mas-lcc-source-price-as-published:sha256:" if primary.get("source_price_scope") is not None else
            "mas-lcc-regional-primary-maintenance:sha256:" if primary["profile"]["method_id"] in (REGIONAL_METHOD, RELATIVE_METHOD) else
            "mas-lcc-primary-maintenance:sha256:")
        result["result_id"] = prefix + result["result_sha256"]
        return result

    def _standard_capabilities(self, cap):
        from material_pipeline_integration_r1.lcc_contracts_r1 import evidence_request, reason
        profiles, missing = [], []
        for definition in list_standard_profiles()["profiles"]:
            gaps = []
            try:
                self._owned_standard_profile(cap, definition["profile_id"], definition["profile_version"])
            except (ValueError, KeyError, TypeError, OSError, RuntimeError) as error:
                gaps = [evidence_request("LCC.primary_maintenance.standard_profiles", reason(error))]
            profiles.append({**copy.deepcopy(definition), "scenario_id": definition["profile_id"],
                "scenario_version": definition["profile_version"], "available": not gaps, "missing_requirements": gaps})
            missing.extend(gaps)
        baselines = []
        for saved in self.results.values():
            result = saved["record"]["payload"]["result"]
            if result.get("method_id") != RELATIVE_RESULT_METHOD or saved["record"]["payload"].get("standard_sensitivity"):
                continue
            qualified = result_qualification(result)
            if not qualified["eligible_for_budget_and_objective"]:
                continue
            try:
                binding = saved["record"]["input_binding"]
                economic = self.profiles[saved["record"]["payload"]["economic_profile_token"]]
                rows = [row for row in cap["primary_maintenance"].get("frozen_scope_bindings", []) if
                    row.get("freeze_ref") == binding["freeze_ref"] and row.get("instance_refs") == binding["instance_refs"]]
                need(len(rows) <= 1, "FIXED_INITIAL_BASE_AMBIGUOUS_FROZEN_SCOPE_BINDING")
                scoped = copy.deepcopy(rows[0]) if rows else {}
                runtime_ref = binding.get("primary_maintenance", {}).get("runtime_input_ref")
                if runtime_ref is not None:
                    runtime = self._port().read_runtime_inputs(runtime_ref, command={**binding,
                        "mode_id": "material_mode", "workflow_path": "path_b"})
                    need(runtime is not None, "LCC_SAVED_BASELINE_RUNTIME_INPUTS_REQUIRED")
                    scoped["study_clock"] = runtime["study_clock"]
                need(self._regional_inputs(scoped, binding, economic) == result["regionalization"]["factor"],
                     "LCC_CURRENT_REGIONAL_BASELINE_BINDING_CHANGED")
            except (ValueError, KeyError, TypeError, RuntimeError) as error:
                missing.append(evidence_request("LCC.regional_factor", reason(error)))
                continue
            baselines.append({"result_id": saved["record_id"], "result_sha256": saved["sha256"],
                "label": "Saved primary LCC — " + saved["record_id"][-12:], "method_id": result["method_id"],
                "freeze_token": saved["record"]["payload"]["freeze_token"],
                "status": result["cost_summary"]["total"]["status"]})
        if not baselines:
            missing.append(evidence_request("LCC.standard_sensitivity.baseline", "STANDARD_SENSITIVITY_SAVED_PRIMARY_MAIN_LCC_BASELINE_REQUIRED"))
        available = any(row["available"] for row in profiles) and any(row["status"] == "calculated" for row in baselines)
        return {"status": "available" if available else "unavailable", "execution_available": available,
            "reason": None if available else "STANDARD_SENSITIVITY_CURRENT_QUALIFIED_BASELINE_OR_USE_UNAVAILABLE",
            "profiles": profiles, "baseline_options": baselines, "missing_requirements": missing,
            "read_only": True, "selection_starts_calculation": False, "advanced_numeric_override": False}

    def _calculate_standard(self, command):
        from material_pipeline_integration_r1.lcc_contracts_r1 import disposition, evidence_request, reason
        from lcc_service_cashflow_r1.arithmetic_from_eco_r7 import decimal, lexeme
        port = self._port()
        self.authorize("execute_lcc", port.journal)
        self._ensure_restored(port)
        self._retain_operation(command, port)
        replay = port.read_operation(command["request_id"], command=command)
        if replay is not None:
            return self._remember_saved(command, replay)
        prior_intent = port.read_operation(command["request_id"], command=command, intent=True)
        if prior_intent is not None:
            value = disposition(command, status="unknown", code="LCC_ORIGINAL_EXECUTION_INTENT_EXISTS_RECOVER_DO_NOT_RECOMPUTE",
                freeze_token=prior_intent["record"]["input_binding"].get("freeze_token"),
                standard_sensitivity=self._standard_identity(command))
            self.operations[command["request_id"]] = value
            return value
        baseline = port.read_record({"record_id": command["baseline_result_id"], "sha256": command["baseline_result_sha256"]})
        need(baseline["record"]["record_type"] == "result" and
             baseline["record"]["owner_scope"] == port.journal.entry.project["scope"],
             "STANDARD_SENSITIVITY_SAME_ORIGINAL_OWNER_BASELINE_REQUIRED")
        payload = baseline["record"]["payload"]
        original = payload["result"]
        need(original.get("method_id") == RELATIVE_RESULT_METHOD and result_qualification(original)["eligible_for_budget_and_objective"] and
             original["cost_summary"]["total"]["status"] == "calculated" and
             not payload.get("standard_sensitivity"), "STANDARD_SENSITIVITY_COMPLETE_PRIMARY_BASELINE_REQUIRED")
        cap, _ = self._refresh_options()
        selected, _ = self._freeze(payload["freeze_token"])
        self._same_entry(port, selected)
        old_binding = baseline["record"]["input_binding"]
        need(old_binding["freeze_ref"] == selected["command"]["freeze_ref"] and
             old_binding["instance_refs"] == selected["command"]["instance_refs"],
             "STANDARD_SENSITIVITY_BASELINE_FROZEN_IDENTITY_CHANGED")
        economic = self.profiles.get(payload["economic_profile_token"])
        need(economic is not None, "STANDARD_SENSITIVITY_BASELINE_ECONOMIC_PROFILE_UNAVAILABLE")
        runtime_ref = old_binding.get("primary_maintenance", {}).get("runtime_input_ref")
        if runtime_ref is not None:
            selected = {**selected, "_runtime_event_ref": copy.deepcopy(runtime_ref)}
        primary = self._primary_inputs(cap, selected, economic)
        need(primary["profile"]["method_id"] == RELATIVE_METHOD and
             original["regionalization"]["factor"] == primary["regional_binding"],
             "STANDARD_SENSITIVITY_SAME_QUALIFIED_REGIONAL_BASELINE_FACTOR_REQUIRED")
        need(old_binding.get("primary_maintenance") == primary["binding"],
             "STANDARD_SENSITIVITY_ACCEPTED_BASELINE_METHOD_OR_BASIS_CHANGED")
        for token, old in old_binding["service_bindings"].items():
            need(self.services.get(token) == old, "STANDARD_SENSITIVITY_BASELINE_SERVICE_BINDING_CHANGED")
            self._service(token)
        profile, row = self._owned_standard_profile(cap, command["scenario_id"], command["scenario_version"])
        binding = {**copy.deepcopy(old_binding), "standard_sensitivity": {
            "scenario_id": command["scenario_id"], "scenario_version": command["scenario_version"],
            "profile_binding": row, "baseline_result_ref": {"record_id": baseline["record_id"], "sha256": baseline["sha256"]}}}
        outstanding = port.unsettled_for_binding(binding)
        if outstanding is not None:
            return disposition(command, status="unknown", code="LCC_MATCHING_ORIGINAL_OPERATION_UNSETTLED_RECOVER_ORIGINAL",
                original_request_id=outstanding, recovery_request_id=outstanding)
        self.pending[command["request_id"]] = {"command": copy.deepcopy(command), "action": "calculate", "input_binding": binding}
        try:
            claimed = self.service.shared_broker.writer_call(port.persist, command=command, record_type="intent",
                input_binding=binding, payload={"status": "original_owner_standard_sensitivity_intent",
                    "original_command": copy.deepcopy(command), "baseline_result_ref": binding["standard_sensitivity"]["baseline_result_ref"]})
            if claimed.get("idempotent_replay"):
                return disposition(command, status="unknown", code="LCC_ORIGINAL_EXECUTION_INTENT_EXISTS_RECOVER_DO_NOT_RECOMPUTE")
            refs = [*primary["evidence_refs"], row["profile_ref"], row["qualification_ref"]]
            result = evaluate_standard_scenario(baseline_result=original,
                baseline_ref=binding["standard_sensitivity"]["baseline_result_ref"], profile=profile, evidence_refs=refs,
                regional_binding=primary["regional_binding"])
            before = original["cost_summary"]["total"]["present_value"]
            after = result["cost_summary"]["total"]["present_value"]
            env = copy.deepcopy(original.get("ENV_result_refs", []))
            metadata = {"scenario_id": command["scenario_id"], "scenario_version": command["scenario_version"],
                "baseline_result_ref": {"result_id": baseline["record_id"], "sha256": baseline["sha256"]},
                "changed_assumptions": {"annual_growth_rate_lexeme": profile["annual_growth_rate_lexeme"],
                    "annual_discount_rate_lexeme": profile["annual_discount_rate_lexeme"],
                    "annual_maintenance_fraction_lexeme": "0.001"},
                "project_facts_changed": False, "ENV_calculation_called": False,
                "ENV_reuse": {"status": "original_result_refs_retained" if env else "unavailable", "result_refs": env,
                    "reason": None if env else "ORIGINAL_ACCEPTED_ENV_RESULT_REFS_NOT_BOUND_NO_RECALCULATION"},
                "comparison": {"baseline_LCC": before, "scenario_LCC": after,
                    "difference": lexeme(decimal(after) - decimal(before)) if before is not None and after is not None else None, "unit": "EUR"},
                "claim_ceiling": "finite_scenario_comparison_not_probability_global_optimum_or_recommendation"}
            result_payload = {"freeze_token": payload["freeze_token"], "event_revision_token": payload["event_revision_token"],
                "economic_profile_token": payload["economic_profile_token"], "result": result,
                "source_resolution_requests": [], "standard_sensitivity": metadata}
            saved = self.service.shared_broker.writer_call(port.persist, command=command, record_type="result",
                input_binding=binding, payload=result_payload)
            return self._remember_saved(command, saved)
        except (ValueError, KeyError, TypeError, OSError, RuntimeError, ArithmeticError) as error:
            value = disposition(command, status="unknown", code=reason(error), no_operation=False,
                freeze_token=payload["freeze_token"], standard_sensitivity=self._standard_identity(command))
            self.operations[command["request_id"]] = value
            return value

    def _restore_standard_operations(self, port):
        """Restore original request identities; a saved intent never recalculates."""
        from material_pipeline_integration_r1.lcc_contracts_r1 import STANDARD_EXECUTE, parse_command, disposition
        for saved in port.records("intent"):
            command = saved["record"]["payload"].get("original_command")
            if type(command) is not dict or command.get("schema_version") != STANDARD_EXECUTE:
                continue
            command = parse_command(command, "calculate")
            actual = port.read_operation(command["request_id"], command=command, intent=True)
            need(actual is not None and actual["record_id"] == saved["record_id"],
                 "STANDARD_SENSITIVITY_ORIGINAL_INTENT_COMMAND_LINK_CHANGED")
            self._retain_operation(command, port)
            final = port.read_operation(command["request_id"], command=command)
            if final is not None:
                self._remember_saved(command, final)
            else:
                binding = saved["record"]["input_binding"]
                self.pending[command["request_id"]] = {"command": command, "action": "calculate", "input_binding": binding}
                self.operations[command["request_id"]] = disposition(command, status="unknown", no_operation=False,
                    code="LCC_ORIGINAL_EXECUTION_INTENT_EXISTS_RECOVER_DO_NOT_RECOMPUTE",
                    freeze_token=binding.get("freeze_token"), standard_sensitivity=self._standard_identity(command))
