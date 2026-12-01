"""Only C07/C12 newly found outer-scope checks; no old suite."""
import copy
import unittest
from lifecycle_rules_r1.borrowed import BorrowedFunction,OwnerCore
from lifecycle_rules_r1.formula_paths_r5 import execute_formula_r5
from lifecycle_rules_r1.tests.test_formula_paths_r5 import request
from lifecycle_rules_r1.tests.fixture_inputs import REF,_fixture_plan,_fixture_service,_fixture_cost_core
class AdditionalScopesR5Tests(unittest.TestCase):
 def test_C07_only_once_fees_no_rental_and_original_public_ABI(self):
  calls=[]
  def original(packet,profiles,phase_durations,rate_lexeme=None):
   calls.append((copy.deepcopy(packet),rate_lexeme));return {"status":"calculated","unit":"EUR","value_lexeme":"50","fixture_only":True}
  core=OwnerCore({"eco.scaffolding":BorrowedFunction(original,"synthetic_original_public_ABI_boundary","calculate_scaffolding",REF,(REF,))})
  packet={"events":[{"services":[{"operation":"erection","profile_key":"once"}]}]};profiles={"once":{"billing":{"kind":"once"}}};args={"packet":packet,"profiles":profiles,"phase_durations":{"installation":0,"replacement":0,"demolition":0}}
  result=execute_formula_r5(request("C07",args,"EUR"),core=core)
  self.assertEqual(result["mechanism_result"]["value_lexeme"],"50",result);self.assertFalse(result["mechanism_result"]["rental_added"]);self.assertIsNone(calls[0][1])
  packet["events"][0]["services"][0]["operation"]="rental";bad=execute_formula_r5(request("C07",args,"EUR"),core=core)
  self.assertIn("RENTAL_IS_SEPARATE",bad["reason"]);self.assertEqual(len(calls),1)
 def test_C12_validates_physical_purpose_before_original_line(self):
  plan,*_=_fixture_plan();service=_fixture_service(plan,category="limited_removal",purpose="interim_removal",operation="removal")
  result=execute_formula_r5(request("C12",{"plan":plan,"service":service},"EUR",plan),core=_fixture_cost_core())
  self.assertEqual(result["mechanism_result"]["value_lexeme"],"100",result);self.assertTrue(result["mechanism_result"]["purpose_and_region_verified_before_pricing"])
  service["category"]="initial";bad=execute_formula_r5(request("C12",{"plan":plan,"service":service},"EUR",plan),core=OwnerCore({}))
  self.assertIn("REMOVAL_DISPOSAL",bad["reason"])
if __name__=="__main__":unittest.main()
