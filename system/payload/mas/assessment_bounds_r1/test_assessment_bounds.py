"""Synthetic behavior differences; no real assessment, files, Store or Host."""
import copy
import hashlib
import unittest

from assessment_bounds import (canonical, retained_catalogue, project_assessment_bounds,
    project_assessment_bounds_fixture, prepare_optimization_interface, quantity_chain_fixture,
    OWNERS, GREY)


def pin(label):
    return {"result_id": "VERIFY_SYNTHETIC_" + label,
            "result_sha256": hashlib.sha256(label.encode()).hexdigest()}


def reference(label):
    return {"path": "VERIFY_SYNTHETIC/" + label, "bytes": 10,
            "sha256": hashlib.sha256(label.encode()).hexdigest()}


def option(slot, name):
    return {"authority_namespace_id": "VERIFY_SYNTHETIC", "permanent_object_id": slot + name,
            "option_version": "1.0"}


def context(suffix="A"):
    return {"project_id": "VERIFY_SYNTHETIC_PROJECT", "case_id": "VERIFY_SYNTHETIC_CASE",
            "scenario_id": "VERIFY_SYNTHETIC_SCENARIO", **{
                key: hashlib.sha256((key+suffix).encode()).hexdigest() for key in
                ("project_snapshot_sha256", "bim_snapshot_sha256", "assessment_context_sha256")}}


def fixture():
    catalog = retained_catalogue()
    ctx = context()
    q = {"fixture_only": True, **{key: [] for key in ("result_refs", "pool_refs", "combination_refs",
        "additive_scope_refs", "service_boundary_refs", "shared_service_scope_refs",
        "slot_declaration_refs", "source_refs", "denominator_refs")}}
    schedule, boundary = reference("schedule"), reference("boundary")
    q["service_boundary_refs"].append(boundary)
    slots = []
    ids = [r["slot_id"] for r in catalog["material_slots"] if r["main_component_id"] == "external_wall"]
    for index, sid in enumerate(ids):
        source_ref = {"file": reference(sid), "json_pointer": "/thickness"}
        thickness = {"kind": "fixed", "unit": "m", "fixed_m_lexeme": "0.16", "source_refs": [source_ref]}
        price = {**thickness, "price_rule": {"kind": "use_original_quote", "source_refs": [source_ref]}}
        pool_ref = reference("pool"+sid)
        q["pool_refs"].append(pool_ref)
        slot = {"slot_id": sid, "slot_instance_id": "VERIFY_SYNTHETIC_"+sid,
                "option_identity": option(sid, "A"), "quantity_binding": {
                    "area_m2_lexeme": "12", "thickness_m_lexeme": "0.16"},
                "context_binding": ctx, "thickness_source_binding": {
                    "material_specification": thickness, "environmental_applicability": thickness,
                    "installed_cost_applicability": price}, "owner_results": {}}
        for domain in OWNERS:
            candidates = []
            for name, n in (("A", 10+index), ("B", 20+index)):
                r = {"status": "available", "owner_id": OWNERS[domain], "mode_id": "material_mode",
                     "context_binding": ctx, "result_ref": pin(domain+sid+name),
                     "option_identity": option(sid, name), "value_lexeme": str(n),
                     "unit": "kgCO2eq" if domain == "ENV" else "EUR", "study_period_years": "50",
                     "module_scope": ["A1-A3", "B4", "C3", "C4"] if domain == "ENV" else ["installed", "maintenance", "replacement"],
                     "replacement_schedule_ref": schedule, "fixture_only": True, "thickness_eligible": True,
                     "module_D": {"status": "declared", "signed_value_lexeme": "-9", "unit": "kgCO2eq"}}
                if domain == "ECO":
                    r.update(cost_scope="slot_only_excludes_shared_services", shared_service_event_ids=[],
                             service_boundary_binding=boundary)
                q["result_refs"].append(r["result_ref"])
                candidates.append(r)
            slot["owner_results"][domain] = {**copy.deepcopy(candidates[0]), "candidate_values": candidates,
                "candidate_pool": {"status": "complete_verified_pool", "pool_ref": pool_ref,
                    "option_keys": [canonical(c["option_identity"]).decode() for c in candidates]}}
        slots.append(slot)
    declaration, combination, add_env, add_eco, shared = [reference(n) for n in
        ("declarations", "legal-combination", "additive-env", "additive-eco", "shared-scope")]
    for name, ref in (("slot_declaration_refs", declaration), ("combination_refs", combination),
                      ("additive_scope_refs", add_env), ("additive_scope_refs", add_eco),
                      ("shared_service_scope_refs", shared)):
        q[name].append(ref)
    instance = {"component_id": "external_wall", "group_id": "VERIFY_SYNTHETIC_GROUP_A",
        "instance_id": "VERIFY_SYNTHETIC_INSTANCE_A", "context_binding": ctx,
        "identity_binding": {"document_id": "VERIFY_SYNTHETIC_DOCUMENT", "element_unique_id": "VERIFY_SYNTHETIC_UID_A",
            "element_type_id": "VERIFY_SYNTHETIC_TYPE", "design_option_id": "VERIFY_SYNTHETIC_DESIGN_A",
            "design_variant_id": "VERIFY_SYNTHETIC_VARIANT_A", "version_id": "VERIFY_SYNTHETIC_VERSION_A"},
        "slot_results": slots, "slot_declarations": [{"slot_id": sid, "state": "used"} for sid in ids],
        "slot_declaration_ref": declaration, "combination_binding": {
            "status": "complete_verified_legal_set", "kind": "cartesian_product_verified",
            "combination_ref": combination, "slot_pool_refs": {
                s["slot_id"]: s["owner_results"]["ENV"]["candidate_pool"]["pool_ref"] for s in slots}},
        "additive_scope": {d: {"status": "complete_qualified", "scope_ref": r}
            for d, r in (("ENV", add_env), ("ECO", add_eco))},
        "shared_services_binding": {"status": "not_applicable_qualified", "scope_ref": shared},
        "shared_events": []}
    observation = {"schema_version": "mas-seven-role-owner-observation/0.1-source-candidate",
        "mode_id": "material_mode", "workflow_path": "Path_A", "context_binding": ctx,
        "fixture_only": True, "component_instances": [instance]}
    return observation, q


def view(o, q):
    return project_assessment_bounds_fixture(observation=o, qualification=q)


class BoundsBehavior(unittest.TestCase):
    def test_exact_current_catalogue_all_twenty_equal_and_six_component_types(self):
        c = retained_catalogue()
        self.assertEqual(len(c["material_slots"]), 20)
        self.assertEqual(len(c["complete_options"]), 6)
        self.assertEqual([sum(s["main_component_id"] == k for s in c["material_slots"])
                          for k in c["main_components"]], [3, 4, 3, 5, 4, 1])
        self.assertEqual(c["material_slots"][-1]["slot_id"], "window_glazing")
        self.assertEqual(c["authority_state"], "exact_G28_current_owner_bound_classification_only")
        self.assertFalse(c["current_activation_created"])

    def test_complete_original_sums_and_module_d_stays_separate(self):
        o, q = fixture()
        r = view(o, q)["component_instances"][0]["component_metrics"]["ENV"]
        self.assertEqual((r["actual_lexeme"], r["lower_lexeme"], r["upper_lexeme"]), ("46", "46", "86"))
        self.assertEqual(r["color"], "#8fbd51")
        self.assertFalse(r["module_D_netted"])
        self.assertEqual(len(r["module_D"]["slot_modules"]), 4)

    def test_actual_survives_missing_pool_but_range_and_component_stay_grey(self):
        o, q = fixture()
        o["component_instances"][0]["slot_results"][0]["owner_results"]["ENV"].pop("candidate_pool")
        r = view(o, q)["component_instances"][0]
        slot = r["slots"][0]["metrics"]["ENV"]
        self.assertEqual((slot["status"], slot["actual_lexeme"], slot["color"]), ("actual_only", "10", GREY))
        self.assertIsNone(slot["lower_lexeme"])
        self.assertIsNone(r["component_metrics"]["ENV"]["actual_lexeme"])

    def test_missing_slot_never_fills_zero_or_partial_component_sum(self):
        o, q = fixture()
        o["component_instances"][0]["slot_results"].pop()
        r = view(o, q)["component_instances"][0]["component_metrics"]["ENV"]
        self.assertEqual(r["status"], "unavailable")
        self.assertIsNone(r["actual_lexeme"])
        self.assertFalse(r.get("partial_sum_performed", False))

    def test_explicit_absent_slot_needs_no_material_release(self):
        o, q = fixture()
        i = o["component_instances"][0]
        i["slot_results"].pop()
        i["slot_declarations"][-1]["state"] = "explicitly_absent"
        i["combination_binding"]["slot_pool_refs"].pop(i["slot_declarations"][-1]["slot_id"])
        r = view(o, q)["component_instances"][0]["component_metrics"]["ENV"]
        self.assertEqual(r["actual_lexeme"], "33")

    def test_fixed_160mm_source_blocks_actual_200mm_even_volume_factor(self):
        o, q = fixture()
        slot = o["component_instances"][0]["slot_results"][2]
        slot["quantity_binding"]["thickness_m_lexeme"] = "0.20"
        r = view(o, q)["component_instances"][0]
        for domain in OWNERS:
            m = r["slots"][2]["metrics"][domain]
            self.assertIsNone(m["actual_lexeme"])
            self.assertEqual(m["historical_actual_lexeme"], "12")
            self.assertEqual(m["color"], GREY)
        self.assertIsNone(r["component_metrics"]["ENV"]["actual_lexeme"])

    def test_missing_quote_rule_does_not_scale_price_with_thickness(self):
        o, q = fixture()
        o["component_instances"][0]["slot_results"][0]["thickness_source_binding"]["installed_cost_applicability"].pop("price_rule")
        r = view(o, q)["component_instances"][0]["slots"][0]["metrics"]
        self.assertEqual(r["ENV"]["status"], "available")
        self.assertIsNone(r["ECO"]["actual_lexeme"])

    def test_cross_slot_extrema_not_attainable_still_valid_mathematical_envelope(self):
        o, q = fixture()
        i = o["component_instances"][0]
        actual = {s["slot_id"]: canonical(s["option_identity"]).decode() for s in i["slot_results"]}
        i["combination_binding"].update(kind="explicit_allowed_assignments", allowed_assignments=[actual])
        r = view(o, q)["component_instances"][0]
        self.assertEqual(r["slots"][0]["metrics"]["ENV"]["status"], "available")
        metric = r["component_metrics"]["ENV"]
        self.assertEqual((metric["lower_lexeme"], metric["upper_lexeme"]), ("46", "86"))
        self.assertTrue(metric["attainability_not_claimed"])
        self.assertFalse(metric["combination_binding"]["extreme_assignments_within_declared_set"])

    def test_distinct_slot_input_hash_preserved_with_same_common_assessment_boundary(self):
        o, q = fixture()
        s = o["component_instances"][0]["slot_results"][0]
        new = copy.deepcopy(context())
        new["assessment_context_sha256"] = context("B")["assessment_context_sha256"]
        s["context_binding"] = new
        for d in OWNERS:
            s["owner_results"][d]["context_binding"] = new
            for c in s["owner_results"][d]["candidate_values"]:
                c["context_binding"] = new
        r = view(o, q)["component_instances"][0]
        self.assertEqual(r["slots"][0]["metrics"]["ENV"]["status"], "available")
        self.assertEqual(r["component_metrics"]["ENV"]["actual_lexeme"], "46")
        self.assertEqual(r["component_metrics"]["ENV"]["input_assessment_contexts"][s["slot_id"]], new)

    def test_distinct_candidate_input_hash_not_rewritten_into_current_hash(self):
        o, q = fixture()
        s = o["component_instances"][0]["slot_results"][0]
        row = s["owner_results"]["ENV"]["candidate_values"][1]
        own = copy.deepcopy(context())
        own["assessment_context_sha256"] = context("candidate-B")["assessment_context_sha256"]
        row["context_binding"] = own
        r = view(o, q)["component_instances"][0]
        m = r["slots"][0]["metrics"]["ENV"]
        key = canonical(row["option_identity"]).decode()
        self.assertEqual((m["actual_lexeme"], m["upper_lexeme"]), ("10", "20"))
        self.assertEqual(m["candidate_assessment_contexts"][key], own)
        self.assertNotEqual(m["context_binding"]["assessment_context_sha256"], own["assessment_context_sha256"])
        self.assertIn("no new LCIA equivalence", m["comparison_ceiling"])

    def test_candidate_from_changed_snapshot_cannot_enter_slot_range(self):
        o, q = fixture()
        s = o["component_instances"][0]["slot_results"][0]
        s["owner_results"]["ENV"]["candidate_values"][1]["context_binding"] = context("OTHER_SNAPSHOT")
        r = view(o, q)["component_instances"][0]["slots"][0]["metrics"]["ENV"]
        self.assertEqual((r["status"], r["actual_lexeme"]), ("actual_only", "10"))
        self.assertIsNone(r["upper_lexeme"])
        self.assertIn("CANDIDATE_PROJECT_BOUNDARY_MISMATCH", r["reason_codes"])

    def test_component_envelope_does_not_invent_a_shared_scientific_input_hash(self):
        o, q = fixture()
        o["component_instances"][0]["context_binding"] = copy.deepcopy(context())
        o["component_instances"][0]["context_binding"]["assessment_context_sha256"] = None
        r = view(o, q)["component_instances"][0]["component_metrics"]["ENV"]
        self.assertEqual(r["actual_lexeme"], "46")
        self.assertIsNone(r["context_binding"]["assessment_context_sha256"])
        self.assertEqual(len(r["input_assessment_contexts"]), 4)

    def test_multi_instance_same_class_and_type_remain_separate(self):
        o, q = fixture()
        b = copy.deepcopy(o["component_instances"][0])
        b.update(instance_id="VERIFY_SYNTHETIC_INSTANCE_B", group_id="VERIFY_SYNTHETIC_GROUP_B")
        b["identity_binding"].update(element_unique_id="VERIFY_SYNTHETIC_UID_B", design_variant_id="VERIFY_SYNTHETIC_VARIANT_B")
        o["component_instances"].append(b)
        r = view(o, q)
        self.assertEqual(r["coverage"]["external_wall"]["observed_instance_count"], 2)
        self.assertEqual(len(r["component_instances"]), 2)
        self.assertEqual(r["coverage"]["roof"]["observed_instance_count"], 0)
        self.assertIsNone(r["component_instances"][0]["geometry"])

    def test_duplicate_full_instance_refused(self):
        o, q = fixture()
        o["component_instances"].append(copy.deepcopy(o["component_instances"][0]))
        with self.assertRaisesRegex(ValueError, "DUPLICATE_COMPONENT_INSTANCE_IDENTITY"):
            view(o, q)

    def test_duplicate_slot_and_wrong_class_refused(self):
        o, q = fixture()
        i = o["component_instances"][0]
        i["slot_results"].append(copy.deepcopy(i["slot_results"][0]))
        with self.assertRaisesRegex(ValueError, "DUPLICATE_CANONICAL_SLOT"):
            view(o, q)
        i["slot_results"].pop()
        i["component_id"] = "roof"
        with self.assertRaisesRegex(ValueError, "SLOT_COMPONENT_CATALOGUE_MISMATCH"):
            view(o, q)

    def test_owner_hash_qualification_missing_cannot_be_repaired_by_boolean(self):
        o, q = fixture()
        q["result_refs"] = []
        q["scientific_ready"] = True
        r = view(o, q)
        self.assertIsNone(r["component_instances"][0]["slots"][0]["metrics"]["ENV"]["actual_lexeme"])
        self.assertFalse(r["scientific_ready"])

    def test_mode_isolation_blocks_material_result_in_component_mode(self):
        o, q = fixture()
        o["mode_id"] = "component_mode"
        with self.assertRaisesRegex(ValueError, "COMPONENT_MODE_MATERIAL_SLOT_RESULTS_REFUSED"):
            view(o, q)

    def test_component_envelope_needs_no_new_combination_or_additive_signature(self):
        o, q = fixture()
        i = o["component_instances"][0]
        i.pop("combination_binding")
        i.pop("additive_scope")
        r = view(o, q)["component_instances"][0]["component_metrics"]["ENV"]
        self.assertEqual(r["actual_lexeme"], "46")
        self.assertEqual(r["combination_binding"]["current_constraint_status"], "unknown")
        self.assertEqual(r["bound_kind"], "sum_of_per_slot_extrema_envelope")

    def test_known_constraint_fail_invalidates_actual_not_mathematical_envelope(self):
        o, q = fixture()
        ref = pin("constraint-fail")
        q["constraint_refs"] = [ref]
        o["component_instances"][0]["constraint_result"] = {"owner_id": "constraint_agent",
            "status": "fail", "blocking": True, "result_ref": ref}
        r = view(o, q)["component_instances"][0]["component_metrics"]["ENV"]
        self.assertEqual(r["status"], "invalid_current")
        self.assertIsNone(r["actual_lexeme"])
        self.assertEqual((r["lower_lexeme"], r["upper_lexeme"]), ("46", "86"))
        self.assertEqual(r["color"], GREY)

    def test_known_current_hard_failure_remains_explicit_when_ranges_are_missing(self):
        o, q = fixture()
        i = o["component_instances"][0]
        ref = pin("constraint-fail-with-missing-range")
        q["constraint_refs"] = [ref]
        i["constraint_result"] = {"owner_id": "constraint_agent", "status": "fail", "blocking": True,
                                  "result_ref": ref}
        i["slot_results"][0]["owner_results"]["ENV"].pop("candidate_pool")
        r = view(o, q)["component_instances"][0]
        self.assertEqual(r["component_metrics"]["ENV"]["status"], "invalid_current")
        self.assertEqual(r["component_metrics"]["ENV"]["range_status"], "unavailable")
        self.assertIsNone(r["component_metrics"]["ENV"]["upper_lexeme"])
        self.assertTrue(r["constraint_inputs"]["known_qualified_current_hard_failure"])

    def test_path_a_observed_component_has_no_invented_frozen_group(self):
        o, q = fixture()
        i = o["component_instances"][0]
        i["group_id"] = None
        i["component_instance_scope_id"] = "VERIFY_SYNTHETIC_OBSERVED_SCOPE"
        i["group_status"] = "OBSERVED_COMPONENT_NOT_A_FROZEN_PROJECT_GROUP"
        r = view(o, q)["component_instances"][0]
        self.assertIsNone(r["group_id"])
        self.assertEqual(r["slots"][0]["metrics"]["ENV"]["actual_lexeme"], "10")

    def test_existing_accepted_original_current_use_does_not_require_re_review(self):
        o, q = fixture()
        s = o["component_instances"][0]["slot_results"][0]
        s.pop("thickness_source_binding")
        s["owner_results"]["ENV"]["owner_read_admission"] = {"status": "current_accepted"}
        r = view(o, q)["component_instances"][0]["slots"][0]["metrics"]["ENV"]
        self.assertEqual((r["status"], r["actual_lexeme"]), ("actual_only", "10"))
        self.assertIsNone(r["upper_lexeme"])

    def test_initial_mittel_cost_preserves_own_scope_without_env_assessment_hash(self):
        o, q = fixture()
        s = o["component_instances"][0]["slot_results"][0]
        cost = s["owner_results"]["ECO"]
        cost["context_binding"] = copy.deepcopy(context())
        cost["context_binding"]["assessment_context_sha256"] = None
        cost.update(cost_scope="initial_installed_slot_service_only_not_scoped_lcc", source_amount_field="Mittel",
                    module_scope={"operation": "initial_installation", "event_year": 0})
        r = view(o, q)["component_instances"][0]["slots"][0]["metrics"]["ECO"]
        self.assertEqual((r["actual_lexeme"], r["status"]), ("10", "actual_only"))
        self.assertIsNone(r["context_binding"]["assessment_context_sha256"])
        self.assertEqual(r["cost_scope"], "initial_installed_slot_service_only_not_scoped_lcc")

    def test_existing_accepted_value_cannot_override_explicit_200mm_failure(self):
        o, q = fixture()
        s = o["component_instances"][0]["slot_results"][0]
        s["owner_results"]["ENV"]["owner_read_admission"] = {"status": "current_accepted"}
        s["quantity_binding"]["thickness_m_lexeme"] = "0.20"
        r = view(o, q)["component_instances"][0]["slots"][0]["metrics"]["ENV"]
        self.assertIsNone(r["actual_lexeme"])

    def test_upstream_unavailable_preserves_historical_refs_without_promoting_current(self):
        o, q = fixture()
        row = o["component_instances"][0]["slot_results"][0]["owner_results"]["ENV"]
        history = [copy.deepcopy(row["result_ref"])]
        row.update(status="unavailable", result_ref=None, value_lexeme=None,
                   historical_result_refs=history, reason="OWNER_CURRENT_SCOPE_BLOCKED")
        r = view(o, q)["component_instances"][0]["slots"][0]["metrics"]["ENV"]
        self.assertIsNone(r["actual_lexeme"])
        self.assertEqual(r["historical_result_refs"], history)
        self.assertEqual(r["owner_reason"], "OWNER_CURRENT_SCOPE_BLOCKED")

    def test_component_mode_reads_whole_option_owners_without_material_reconstruction(self):
        o, q = fixture()
        i = o["component_instances"][0]
        source = copy.deepcopy(i["slot_results"][0]["owner_results"]["ENV"])
        applicability = reference("complete-option-applicability")
        q["complete_option_applicability_refs"] = [applicability]
        candidates = source["candidate_values"]
        for row in candidates:
            row.update(mode_id="component_mode", option_type_id="complete_external_wall_option",
                       complete_option_applicability_ref=applicability)
        source.update(mode_id="component_mode", option_type_id="complete_external_wall_option",
                      complete_option_applicability_ref=applicability)
        i.update(slot_results=[], option_type_id="complete_external_wall_option",
                 option_identity=copy.deepcopy(source["option_identity"]), complete_option_results={"ENV": source})
        o["mode_id"] = "component_mode"
        r = view(o, q)["component_instances"][0]
        self.assertEqual(r["slots"], [])
        self.assertEqual((r["component_metrics"]["ENV"]["actual_lexeme"], r["component_metrics"]["ENV"]["upper_lexeme"]), ("10", "20"))
        self.assertFalse(r["component_metrics"]["ENV"]["material_slot_sum_performed"])

    def test_signed_env_values_preserve_original_precision_and_no_zero_fill(self):
        o, q = fixture()
        s = o["component_instances"][0]["slot_results"][0]
        s["owner_results"]["ENV"]["value_lexeme"] = "-10.12345678901234567890123456789"
        s["owner_results"]["ENV"]["candidate_values"][0]["value_lexeme"] = "-10.12345678901234567890123456789"
        r = view(o, q)["component_instances"][0]
        self.assertEqual(r["slots"][0]["metrics"]["ENV"]["actual_lexeme"], "-10.12345678901234567890123456789")
        self.assertEqual(r["component_metrics"]["ENV"]["actual_lexeme"], "25.87654321098765432109876543211")

    def test_each_material_uses_own_shared_env_eco_schedule_not_same_lifetime(self):
        o, q = fixture()
        s = o["component_instances"][0]["slot_results"][0]
        for d in OWNERS:
            s["owner_results"][d]["candidate_values"][1]["replacement_schedule_ref"] = reference("different-material-life")
        r = view(o, q)["component_instances"][0]
        self.assertEqual(r["slots"][0]["metrics"]["ENV"]["status"], "available")
        self.assertEqual(r["component_metrics"]["ENV"]["upper_lexeme"], "86")

    def test_changed_snapshot_blocks_only_dependent_component_sum(self):
        o, q = fixture()
        s = o["component_instances"][0]["slot_results"][0]
        s["context_binding"] = context("B")
        for d in OWNERS:
            s["owner_results"][d]["context_binding"] = context("B")
            for c in s["owner_results"][d]["candidate_values"]:
                c["context_binding"] = context("B")
        r = view(o, q)["component_instances"][0]
        self.assertEqual(r["slots"][0]["metrics"]["ENV"]["status"], "available")
        self.assertIsNone(r["component_metrics"]["ENV"]["actual_lexeme"])

    def test_reference_context_mismatch_is_not_current(self):
        o, q = fixture()
        o["component_instances"][0]["slot_results"][0]["owner_results"]["ENV"]["context_binding"] = context("X")
        r = view(o, q)["component_instances"][0]["slots"][0]["metrics"]["ENV"]
        self.assertIsNone(r["actual_lexeme"])

    def test_candidate_pool_exact_membership_not_visible_subset(self):
        o, q = fixture()
        r = o["component_instances"][0]["slot_results"][0]["owner_results"]["ENV"]
        r["candidate_values"].pop()
        m = view(o, q)["component_instances"][0]["slots"][0]["metrics"]["ENV"]
        self.assertEqual(m["actual_lexeme"], "10")
        self.assertIsNone(m["upper_lexeme"])

    def test_cost_boundary_mismatch_prevents_candidate_bounds(self):
        o, q = fixture()
        o["component_instances"][0]["slot_results"][0]["owner_results"]["ECO"]["candidate_values"][1]["service_boundary_binding"] = reference("other-boundary")
        m = view(o, q)["component_instances"][0]["slots"][0]["metrics"]["ECO"]
        self.assertEqual(m["status"], "actual_only")
        self.assertIsNone(m["lower_lexeme"])

    def test_shared_scaffold_once_demolition_separate_and_conflict_refused(self):
        o, q = fixture()
        i = o["component_instances"][0]
        i["shared_services_binding"]["status"] = "complete_qualified"
        for n, kind in (("scaf", "scaffolding"), ("demo", "whole_wall_demolition")):
            e = {"event_scope_id": "VERIFY_SYNTHETIC_SCOPE", "event_id": n, "service_type": kind,
                 "assessment_grain": "whole_component_service", "group_id": i["group_id"],
                 "instance_id": i["instance_id"], "slot_id": None}
            for name in ("actual", "lower", "upper"):
                r = copy.deepcopy(i["slot_results"][0]["owner_results"]["ECO"]["candidate_values"][0])
                r.update(value_lexeme="5", result_ref=pin(n+name))
                q["result_refs"].append(r["result_ref"])
                e[name] = r
            i["shared_events"].append(e)
        i["shared_events"].append(copy.deepcopy(i["shared_events"][0]))
        r = view(o, q)["component_instances"][0]["component_metrics"]["ECO"]
        self.assertEqual((r["actual_lexeme"], r["shared_event_count"]), ("56", 2))
        i["shared_events"][-1]["actual"]["value_lexeme"] = "7"
        self.assertIn("CONFLICTING_SHARED_SERVICE_EVENT", view(o, q)["component_instances"][0]["component_metrics"]["ECO"]["reason_codes"])

    def test_slot_embedded_shared_cost_refused(self):
        o, q = fixture()
        o["component_instances"][0]["slot_results"][0]["owner_results"]["ECO"]["shared_service_event_ids"] = ["shared"]
        m = view(o, q)["component_instances"][0]["slots"][0]["metrics"]["ECO"]
        self.assertIsNone(m["actual_lexeme"])

    def test_soc_requires_same_mode_real_relevant_source_no_env_score(self):
        o, q = fixture()
        s = o["component_instances"][0]["slot_results"][0]
        self.assertEqual(view(o, q)["component_instances"][0]["slots"][0]["SOC"]["status"], "unavailable")
        ref = reference("social-raw")
        q["source_refs"].append(ref)
        s["social_source_binding"] = {"status": "available", "mode_id": "material_mode", "fields": [{
            "facet": "physical", "field_id": "VERIFY_SYNTHETIC_relevant_field", "value": "source-value",
            "source_ref": ref, "relevance_ref": reference("relevance"), "permitted_use_refs": [reference("use")]}]}
        soc = view(o, q)["component_instances"][0]["slots"][0]["SOC"]
        self.assertEqual(soc["status"], "source_fields_observed")
        self.assertIsNone(soc["aggregate_score"])
        s["social_source_binding"]["fields"][0]["facet"] = "environment"
        self.assertEqual(view(o, q)["component_instances"][0]["slots"][0]["SOC"]["status"], "unavailable")

    def test_fixture_cannot_enter_normal_entry_or_search(self):
        o, q = fixture()
        with self.assertRaisesRegex(ValueError, "SEPARATE_FIXTURE_ENTRY_REQUIRED"):
            project_assessment_bounds(observation=o, qualification=q)
        self.assertTrue(all(v is False for v in view(o, q)["effects"].values()))

    def test_optimization_only_two_minimization_interfaces_no_execution(self):
        o, q = fixture()
        r = prepare_optimization_interface(observation=o, qualification=q)
        self.assertEqual([t["direction"] for t in r["targets"]], ["minimize", "minimize"])
        self.assertEqual(r["status"], "unavailable")
        self.assertFalse(r["formal_search_enabled"])
        self.assertEqual(r["pareto"], [])

    def test_initial_cost_or_slot_result_cannot_be_relabelled_candidate_lcc_objective(self):
        o, q = fixture()
        row = copy.deepcopy(o["component_instances"][0]["slot_results"][0]["owner_results"]["ECO"])
        denominator = reference("denominator")
        q["denominator_refs"].append(denominator)
        row.update(objective_name="life_cycle_cost_eur_m2", unit="EUR/m2", assessment_grain="candidate_total",
                   denominator_binding=denominator, cost_scope="initial_installed_slot_service_only_not_scoped_lcc")
        o["candidate_objectives"] = {"ECO": row}
        r = prepare_optimization_interface(observation=o, qualification=q)
        self.assertIn("ECO:DECLARED_SCOPED_LIFECYCLE_COST_REQUIRED_INITIAL_COST_IS_NOT_LCC", r["reason_codes"])
        row.update(cost_scope="scoped_lcc_without_repair", assessment_grain="wall_material_aggregate")
        r = prepare_optimization_interface(observation=o, qualification=q)
        self.assertIn("ECO:CANDIDATE_TOTAL_OBJECTIVE_ONLY", r["reason_codes"])

    def test_exact_two_owner_objective_refs_remain_nonadmissible_fixture_and_d_separate(self):
        o, q = fixture()
        denominator = reference("denominator")
        q["denominator_refs"].append(denominator)
        rows = {}
        for d in OWNERS:
            row = copy.deepcopy(o["component_instances"][0]["slot_results"][0]["owner_results"][d])
            row.update(assessment_grain="candidate_total", denominator_binding=denominator,
                objective_name="embodied_gwp_kgco2e_m2" if d == "ENV" else "life_cycle_cost_eur_m2",
                unit="kgCO2eq/m2" if d == "ENV" else "EUR/m2", module_D_netted=False)
            if d == "ECO":
                row["cost_scope"] = "scoped_lcc_without_repair"
            rows[d] = row
        o["candidate_objectives"] = rows
        r = prepare_optimization_interface(observation=o, qualification=q)
        self.assertEqual(r["reason_codes"], ["SYNTHETIC_OBJECTIVES_NONADMISSIBLE"])
        self.assertEqual(r["owner_objectives"], {})
        rows["ECO"]["study_period_years"] = "51"
        self.assertIn("SHARED_DECLARED_STUDY_PERIOD_REQUIRED",
                      prepare_optimization_interface(observation=o, qualification=q)["reason_codes"])
        rows["ECO"]["study_period_years"] = "50"
        rows["ENV"]["module_D_netted"] = True
        self.assertIn("ENV:MODULE_D_MUST_REMAIN_SEPARATE_FROM_OBJECTIVE",
                      prepare_optimization_interface(observation=o, qualification=q)["reason_codes"])

    def test_native_volume_and_area_conversion_multiply_thickness_only_once(self):
        base = {"fixture_class": "VERIFY_SYNTHETIC", "source_factor": {"value": "10", "basis": "source_native"},
                "reference_flow": {"value": "1", "unit": "m3"}, "route": "native_to_reference_flow"}
        a = quantity_chain_fixture(**base, native_quantity={"value": "12", "unit": "m2", "basis": "source_native"}, thickness_m="0.2")
        b = quantity_chain_fixture(**base, native_quantity={"value": "2.4", "unit": "m3", "basis": "source_native"})
        self.assertEqual(a["impact_lexeme"], b["impact_lexeme"])
        self.assertEqual(a["impact_lexeme"], "24.0")
        with self.assertRaisesRegex(ValueError, "THICKNESS_WOULD_BE_APPLIED_TWICE"):
            quantity_chain_fixture(**base, native_quantity={"value": "2.4", "unit": "m3", "basis": "source_native"}, thickness_m="0.2")

    def test_source_area_reference_thickness_conversion_keeps_raw_flow(self):
        r = quantity_chain_fixture(fixture_class="VERIFY_SYNTHETIC", native_quantity={"value": "12", "unit": "m2", "basis": "source_native"},
            source_factor={"value": "1.6", "basis": "source_native"}, reference_flow={"value": "1", "unit": "m2"},
            route="area_reference_thickness_to_volume", thickness_m="0.2", reference_thickness_m="0.16")
        self.assertEqual(r["impact_lexeme"], "24.0")
        with self.assertRaisesRegex(ValueError, "FIXTURE_ONLY_QUANTITY_CHAIN"):
            quantity_chain_fixture(fixture_class="production", native_quantity={}, source_factor={}, reference_flow={}, route="x")


if __name__ == "__main__":
    unittest.main(verbosity=2)
