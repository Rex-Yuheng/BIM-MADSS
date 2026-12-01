import unittest
from lifecycle_rules_r1.formula_paths_r5 import execute_formula_r5
from lifecycle_rules_r1.borrowed import OwnerCore
from lifecycle_rules_r1.tests.test_formula_paths_r5 import request
from lifecycle_rules_r1.tests.fixture_inputs import REF
class TypedShapeR5Tests(unittest.TestCase):
 def test_missing_access_profiles_and_bad_services_are_typed_not_attributeerror(self):
  for profiles,events in [(None,[{"services":[]}]),({},[None]),({},[{"services":[None]}]),({"x":None},[{"services":[{"profile_key":"x"}]}])]:
   r=execute_formula_r5(request("C07",{"packet":{"events":events},"profiles":profiles,"phase_durations":{}},"EUR"),core=OwnerCore({}))
   self.assertEqual(r["status"],"unavailable");self.assertIsNone(r["value"]);self.assertTrue(r["reason"].startswith("C07_"))
 def test_missing_service_life_in_retained_schedule_is_typed(self):
  original={"formula_id":"T01","input_sha256":REF["sha256"],"event_set_sha256":REF["sha256"],"original_result_refs":[REF],"original_owner_acceptance_refs":[REF],"service_life":None,"schedule":{"status":"complete","events":[]}}
  r=execute_formula_r5(request("T01",{"original":original,"expected_input_sha256":REF["sha256"],"expected_event_sha256":REF["sha256"]},"year"))
  self.assertEqual(r["status"],"unavailable");self.assertIn("SERVICE_LIFE_RECORD",r["reason"])
 def test_access_billing_null_and_nondict_are_typed(self):
  for billing in (None, [], "once", 1):
   with self.subTest(billing=billing):
    r=execute_formula_r5(request("C07",{"packet":{"events":[{"services":[{"profile_key":"x","operation":"erection"}]}]},"profiles":{"x":{"billing":billing}},"phase_durations":{}},"EUR"),core=OwnerCore({}))
    self.assertEqual(r["status"],"unavailable");self.assertIsNone(r["value"])
    self.assertEqual(r["reason"],"C07_EXACT_SOURCE_BILLING_REQUIRED")
