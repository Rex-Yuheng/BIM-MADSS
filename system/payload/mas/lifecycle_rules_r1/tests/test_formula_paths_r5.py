"""Affected R5 interfaces only; synthetic facts never establish admission."""
import copy
from dataclasses import replace
import hashlib
import json
from pathlib import Path
import sys
import unittest
from lifecycle_rules_r1.borrowed import BorrowedFunction, OwnerCore
from lifecycle_rules_r1.contracts import digest
from lifecycle_rules_r1.formula_paths_r5 import execute_formula_r5, _trace_data
from lifecycle_rules_r1.registry import FormulaRequest, execute_formula
from lifecycle_rules_r1.tests.fixture_inputs import (REF, _fixture_plan, _fixture_factors,
 _fixture_fact, _fixture_D_absent, _fixture_env_core, _fixture_cost_core,
 _fixture_service, _fixture_refresh_profile)

def request(key, arguments, unit, plan=None):
    return FormulaRequest(key,arguments,(REF,),(REF,),unit,
        {"state":"applicable","source_refs":[REF]},
        None if plan is None else plan["context"]["method_id"],
        None if plan is None else plan["event_set_sha256"])

def rental(plan, key):
    billing={"kind":"native_weeks","source_refs":[REF]} if key=="C08" else {
        "kind":"additional_periods","included_weeks_lexeme":"4","period_weeks_lexeme":"3",
        "rounding":"per_started_period" if key=="C09" else "pro_rata","source_refs":[REF]}
    row=_fixture_service(plan,category="access",purpose="interim_access",price="3",
        operation="rental",billing=billing,weeks="8")
    row["source_profile"].update(billing=copy.deepcopy(billing),native_unit="m²Wo" if key=="C08" else "m2_period")
    return _fixture_refresh_profile(row)

class FormulaPathsR5Tests(unittest.TestCase):
    def test_quantity_routes_project_original_fields_without_new_math(self):
        calls=[]
        def original(record):
            calls.append(copy.deepcopy(record));return {"reconciliation_status":"reconciled",
                "computed_converted_quantity":{"value":record["converted_quantity"]["value"],"unit":record["converted_quantity"]["unit"]},
                "computed_declared_unit_count":record["declared_unit_count"]}
        core=OwnerCore({"env.reconcile_quantity":BorrowedFunction(original,"synthetic_signature_boundary_only","reconcile_quantity",REF,(REF,))})
        routes={"Q02":("identity","m2"),"Q03":("area_to_volume","m3"),"Q04":("volume_to_mass","kg"),
                "Q05":("area_to_mass","kg"),"Q06":("area_to_volume_to_mass","kg"),"Q07":("length_to_area","m2"),
                "Q08":("count_to_area","m2"),"Q09":("count_to_mass","kg"),"Q10":("identity","dimensionless_declared_flow_count")}
        for key,(route,unit) in routes.items():
            record={"conversion_route":route,"converted_quantity":{"value":"6","unit":"m2" if key=="Q10" else unit},"declared_unit_count":"3"}
            result=execute_formula_r5(request(key,{"record":record},unit),core=core)
            self.assertEqual(result["status"],"mechanism_calculated",result)
            self.assertEqual(result["mechanism_result"]["value_lexeme"],"3" if key=="Q10" else "6")
            self.assertEqual(calls[-1],record)
        bad=execute_formula_r5(request("Q03",{"record":record},"m3"),core=core)
        self.assertEqual(bad["status"],"unavailable");self.assertIn("CONVERSION_ROUTE",bad["reason"])
        self.assertEqual(len(calls),9)

    def test_Q11_Q12_exact_dimension_selection_and_units(self):
        capture={"fixture_only":True,"exact_original_capture_marker":"kept"};calls=[]
        dimensions={"facade_length_m_lexeme":"2.5","area_lexeme":"10","unit":"m2",
          "mesh_used_for_geometry_support_only":True,"material_area_aliased_as_scaffold_area":False}
        def original(value):calls.append(value);return copy.deepcopy(dimensions)
        core=OwnerCore({"eco.scaffold_dimensions":BorrowedFunction(original,"synthetic_original_ABI_boundary","_scaffold_dimensions",REF,(REF,))})
        for key,unit,value in [("Q11","m","2.5"),("Q12","m2","10")]:
            result=execute_formula_r5(request(key,{"capture":capture},unit),core=core)
            self.assertEqual(result["mechanism_result"]["value_lexeme"],value,result)
            self.assertEqual(result["mechanism_result"]["unit"],unit);self.assertIs(calls[-1],capture)
        bad=execute_formula_r5(request("Q11",{"capture":capture},"m2"),core=core)
        self.assertEqual(bad["status"],"unavailable");self.assertIn("OUTPUT_UNIT",bad["reason"])

    def test_missing_dimension_port_is_engineering_binding_not_missing_geometry(self):
        result=execute_formula_r5(request("Q11",{"capture":{}},"m"),core=OwnerCore({}))
        self.assertEqual(result["status"],"unavailable");self.assertIn("FUNCTION_NOT_SUPPLIED:eco.scaffold_dimensions",result["reason"])

    def test_C08_C09_C10_return_EUR_lines_not_period_multipliers(self):
        plan,*_=_fixture_plan();core=_fixture_cost_core()
        for key,value,multiplier in [("C08","24","8"),("C09","6","2"),("C10","4",None)]:
            row=rental(plan,key);before=copy.deepcopy(row)
            result=execute_formula_r5(request(key,{"plan":plan,"service":row},"EUR",plan),core=core)
            self.assertEqual(result["status"],"mechanism_calculated",result)
            line=result["mechanism_result"];self.assertEqual(line["unit"],"EUR");self.assertEqual(line["value_lexeme"],value)
            self.assertEqual(line["purpose"],"interim_access");self.assertTrue(line["billing_multiplier_is_intermediate_not_EUR"])
            if multiplier:self.assertEqual(line["billing_multiplier_lexeme"],multiplier)
            self.assertFalse(line["once_erection_and_dismantling_fees_cancelled"])
            self.assertEqual(row,before)

    def test_rental_source_terms_are_mutually_exclusive_and_source_bound(self):
        plan,*_=_fixture_plan();row=rental(plan,"C08");row["billing"]={"kind":"once"}
        bad=execute_formula_r5(request("C08",{"plan":plan,"service":row},"EUR",plan),core=OwnerCore({}))
        self.assertEqual(bad["status"],"unavailable");self.assertIn("MATCH_ORIGINAL_SOURCE",bad["reason"])
        row=rental(plan,"C10")
        bad=execute_formula_r5(request("C09",{"plan":plan,"service":row},"EUR",plan),core=OwnerCore({}))
        self.assertIn("MUTUALLY_EXCLUSIVE",bad["reason"])

    def test_rental_integer_week_and_event_hash_negative_paths(self):
        plan,*_=_fixture_plan();row=rental(plan,"C08");row["duration_weeks_lexeme"]="1.5"
        bad=execute_formula_r5(request("C08",{"plan":plan,"service":row},"EUR",plan),core=_fixture_cost_core())
        self.assertIn("INTEGER_WEEKS",bad["reason"])
        bad=execute_formula_r5(replace(request("C08",{"plan":plan,"service":rental(plan,"C08")},"EUR",plan),event_set_sha256="0"*64),core=OwnerCore({}))
        self.assertIn("EVENT_BINDING",bad["reason"])

    def test_E03_to_E06_explicit_cohort_projection_and_trace(self):
        plan,*_=_fixture_plan();args={"execution_path":"cohort_accounting","plan":plan,
            "factors":_fixture_factors(plan),"module_D_policy":_fixture_D_absent()}
        for key,value in [("E03","10"),("E04","60"),("E05","20"),("E06","90")]:
            result=execute_formula_r5(request(key,args,"kgCO2eq",plan),core=_fixture_env_core())
            self.assertEqual(result["status"],"mechanism_calculated",result)
            self.assertEqual(result["mechanism_result"]["value_lexeme"],value)
            for field in ["input_sha256","parameter_sha256","use_sha256","event_sha256","result_sha256"]:
                self.assertEqual(len(result["trace"][field]),64)
            self.assertFalse(result["scientific_ready"])

    def test_E08_not_declared_and_signed_D_are_separate_no_zero_default(self):
        plan,*_=_fixture_plan();factors=_fixture_factors(plan);args={"execution_path":"cohort_accounting","plan":plan,"factors":factors,"module_D_policy":_fixture_D_absent()}
        absent=execute_formula_r5(request("E08",args,"kgCO2eq",plan),core=_fixture_env_core())
        self.assertEqual(absent["status"],"not_declared");self.assertIsNone(absent["mechanism_result"]["value_lexeme"])
        cohort=plan["terminal"]["cohorts"][0];purpose="fixture_D_terminal"
        factors[(cohort["material_version"],"D",purpose)]=_fixture_fact("-5","kgCO2eq/reference_flow",purpose,
            module="D",material_version=cohort["material_version"],method_id=plan["context"]["method_id"],indicator="GWP",
            source_field_locator="synthetic/D",method_refs=[REF],review_refs=[REF],nonrevocation_refs=[REF],
            owner_release_id="fixture_not_release",reference_flow={"value_lexeme":"1","unit":"m2"},quantity_route="declared_reference_flow")
        args["module_D_policy"]={"state":"declared","source_refs":[REF],"use_refs":[REF],"occurrence_policy_id":"fixture",
            "occurrences":[{"occurrence_id":"fixture-terminal","stage":"terminal","event_id":"terminal","cohort_id":cohort["cohort_id"],"region_atom_id":cohort["region_atom_id"],"factor_purpose":purpose,"source_refs":[REF]}]}
        signed=execute_formula_r5(request("E08",args,"kgCO2eq",plan),core=_fixture_env_core())
        self.assertEqual(signed["mechanism_result"]["value_lexeme"],"-5")
        self.assertEqual(signed["mechanism_result"]["cohort_ledger"]["G50"]["value_lexeme"],"90")
        self.assertFalse(signed["mechanism_result"]["netted_into_G50"])

    def test_E07_requires_owner_equivalence_and_exact_factor_binding(self):
        plan,*_=_fixture_plan();factors=_fixture_factors(plan);args={"execution_path":"cohort_accounting","plan":plan,"factors":factors,"module_D_policy":_fixture_D_absent()}
        bad=execute_formula_r5(request("E07",args,"kgCO2eq",plan),core=_fixture_env_core())
        self.assertIn("OWNER_EVENT_EQUIVALENCE",bad["reason"])
        proof={"source_refs":[REF],"use_refs":[REF],"original_owner_acceptance_refs":[REF],"event_set_sha256":plan["event_set_sha256"],
            "context_sha256":plan["context_sha256"],"factor_set_sha256":digest([[*key,value] for key,value in sorted(factors.items())])}
        args["equivalence"]=proof;result=execute_formula_r5(request("E07",args,"kgCO2eq",plan),core=_fixture_env_core())
        self.assertEqual(result["status"],"mechanism_calculated",result)
        self.assertFalse(result["mechanism_result"]["shortcut_multiplier_used"])
        proof["factor_set_sha256"]="0"*64;bad=execute_formula_r5(request("E07",args,"kgCO2eq",plan),core=_fixture_env_core())
        self.assertIn("FACTOR_BINDING",bad["reason"])

    def test_cohort_missing_factor_preserves_unrelated_initial_scope(self):
        plan,*_=_fixture_plan();factors=_fixture_factors(plan);factors.pop(("finish-v1","C4","interim_retirement"));args={"execution_path":"cohort_accounting","plan":plan,"factors":factors,"module_D_policy":_fixture_D_absent()}
        initial=execute_formula_r5(request("E03",args,"kgCO2eq",plan),core=_fixture_env_core());replacement=execute_formula_r5(request("E04",args,"kgCO2eq",plan),core=_fixture_env_core())
        self.assertEqual(initial["status"],"mechanism_calculated");self.assertEqual(replacement["status"],"unavailable")
        self.assertIsNone(replacement["mechanism_result"]["value_lexeme"])

    def test_cohort_request_method_and_event_must_match(self):
        plan,*_=_fixture_plan();args={"execution_path":"cohort_accounting","plan":plan,"factors":{},"module_D_policy":_fixture_D_absent()};q=request("E06",args,"kgCO2eq",plan)
        for changed,reason in [(replace(q,event_set_sha256=None),"SHA256"),(replace(q,method_id="other/full"),"METHOD_BINDING"),(replace(q,unit="kg"),"OUTPUT_UNIT")]:
            result=execute_formula_r5(changed,core=OwnerCore({}));self.assertEqual(result["status"],"unavailable");self.assertIn(reason,result["reason"])

    def test_legacy_E06_replay_remains_distinct_no_new_numeric_or_acceptance(self):
        original=_fixture_fact("123","kgCO2eq",formula_id="E06",input_sha256=REF["sha256"],event_set_sha256=REF["sha256"],original_result_refs=[REF],original_owner_acceptance_refs=[REF])
        q=request("E06",{"original":original,"expected_input_sha256":REF["sha256"],"expected_event_sha256":REF["sha256"]},"kgCO2eq")
        r4=execute_formula(q);r5=execute_formula_r5(q)
        self.assertEqual(r5["mechanism_result"],r4["mechanism_result"]);self.assertFalse(r5["owning_acceptance_created"])

    def test_T01_T02_exact_retained_schedule_no_default_empty_or_recompute(self):
        base={"input_sha256":REF["sha256"],"event_set_sha256":REF["sha256"],"original_result_refs":[REF],"original_owner_acceptance_refs":[REF]}
        for key,life,events in [("T01",{"value_kind":"exact_years","exact_years":20},[{"year":20},{"year":40}]),("T02",{"value_kind":"lower_bound_inclusive_years","minimum_years":50},[])]:
            original={**base,"formula_id":key,"service_life":life,"schedule":{"status":"complete","events":events}}
            args={"original":original,"expected_input_sha256":REF["sha256"],"expected_event_sha256":REF["sha256"]}
            result=execute_formula_r5(request(key,args,"year"));self.assertEqual(result["status"],"retained_original_schedule",result);self.assertFalse(result["mechanism_result"]["events_recomputed"])
        original["service_life"]["minimum_years"]=20;bad=execute_formula_r5(request("T02",args,"year"));self.assertIn("APPLICABILITY",bad["reason"])
        for key,reason in [("T01","ORIGINAL_SCHEDULE_RESULT_BINDING"),("T02","ORIGINAL_SCHEDULE_RESULT_BINDING"),("C17","ORIGINAL_MAINTENANCE_BINDING")]:
            result=execute_formula_r5(request(key,{},"EUR" if key=="C17" else "year"));self.assertIn(reason,result["reason"])

    def test_D02_reuses_client_presentation_not_a_fictional_Python_export(self):
        original={"metric":"ENV","display_text":"1.25","input_sha256":REF["sha256"],"rounding_policy":"ENV_HALF_UP_2","original_render_refs":[REF],"original_result_refs":[REF]};args={"original":original,"expected_input_sha256":REF["sha256"]}
        result=execute_formula_r5(request("D02",args,"display_text"));self.assertEqual(result["status"],"retained_client_presentation");self.assertFalse(result["mechanism_result"]["python_formatter_called"])
        original["rounding_policy"]="ECO_HALF_EVEN_2";bad=execute_formula_r5(request("D02",args,"display_text"));self.assertIn("PRESENTATION_POLICY",bad["reason"])

    def test_R4_sources_and_register_retained_and_no_original_ENV_import(self):
        runtime=Path(__file__).resolve().parents[3];task=runtime.parents[4];baseline=json.loads((task/'validation/lifecycle_rules_r1/continuation_51_r1/BASELINE_UNCHANGED_SOURCE_REFS_R1.json').read_bytes())
        for row in baseline["files"]:
            raw=(runtime/row["relative_path"]).read_bytes();self.assertEqual((len(raw),hashlib.sha256(raw).hexdigest()),(row["bytes"],row["sha256"]))
        self.assertNotIn("mas_installed_product.backend.selected_env_calculation",sys.modules)
        with self.assertRaises(ValueError):_trace_data({"__r5_exact_tuple_key_map__":[]})

if __name__=="__main__":unittest.main()
