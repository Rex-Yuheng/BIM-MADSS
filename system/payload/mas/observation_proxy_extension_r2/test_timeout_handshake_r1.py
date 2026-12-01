"""TEST_ONLY policy handshake. No genuine admission, Root or Owner is loaded.

Only the actual admission load/receipt predicates execute against explicit
in-memory metadata, path and retention doubles. A passing fixture supplies no
production qualification or current selector. No file or network is opened by
the admission under test. OBS_TIMEOUT_TEST_SOURCE may select the retained
unchanged preimage for the targeted RED comparison.
"""
from contextlib import ExitStack
import copy
import hashlib
import importlib.util
import json
import os
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch


SOURCE = Path(os.environ.get("OBS_TIMEOUT_TEST_SOURCE", Path(__file__).with_name("admission.py")))
SPEC = importlib.util.spec_from_file_location("TEST_ONLY_observation_timeout_admission", SOURCE)
admission = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(admission)


def canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()


def native(path):
    return Path("\\\\?\\"+str(path.resolve())) if os.name=="nt" else path


def reference(name, value):
    raw = canonical(value)
    return {"relative_path": name, "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


class Fixture:
    """All authority/custody collaborators here are explicit TEST_ONLY doubles."""
    def __init__(self, timeout=60000, mutate=None):
        binding = {"TEST_ONLY_state": "synthetic_G28_binding_not_activation"}
        self.context = SimpleNamespace(policy_ref=admission.CONTEXT_REF, load=Mock(), replay=Mock(), close=Mock(),
            port=SimpleNamespace(base_gate=lambda: SimpleNamespace(admission={"current_binding": binding},
                authority=SimpleNamespace(_projection=Mock()))))
        self.policy = {"schema_version": "root-observation-proxy-policy/1.0", "issuer": admission.ISSUER,
            "decision": "accepted_exact_read_only_observation_proxy_extension", "fixture_only": False,
            "current_binding": binding, "mode_id": "material_mode", "workflow_path": "path_a_quick_feedback",
            "retained_context_policy_ref": admission.CONTEXT_REF, "retained_r3_source_ref": admission.R3_REF,
            "source_files": [{"relative_path": admission.RUNTIME_RELATIVE + "/" + name,
                "bytes": 1, "sha256": "0" * 64} for name in admission.SOURCE_NAMES],
            "web_entry": "mas/new_model_display_r4/display_server.mjs",
            "web_arguments": ["--port", "43808", "--mas-status-port", "44909"],
            "upstream": {"hostname": "127.0.0.1", "port": 44919}, "route": copy.deepcopy(admission.ROUTE),
            "timeout_ms": timeout, "response_limit_bytes": 16 * 1024 * 1024, "read_only": True,
            "effects": copy.deepcopy(admission.NO_EFFECTS)}
        if mutate is not None:
            mutate(self.policy)
        policy_ref = reference(admission.POLICY, self.policy)
        revocation = {"schema_version": "root-observation-proxy-nonrevocation/1.0", "issuer": admission.ISSUER,
            "status": "active", "current_binding": binding, "policy_ref": policy_ref}
        revocation_ref = reference(admission.NONREVOCATION, revocation)
        delivery = {"schema_version": "root-observation-proxy-delivery/1.0", "issuer": admission.ISSUER,
            "current_binding": binding, "root_source": {"commit": "a" * 40, "tree": "b" * 40,
                "members": [{"installed_relative_to_workspace": ref["relative_path"],
                    "bytes": ref["bytes"], "sha256": ref["sha256"]} for ref in (policy_ref, revocation_ref)]},
            "policy_ref": policy_ref, "nonrevocation_ref": revocation_ref}
        accepted = {"schema_version": "mas-observation-proxy-accepted-binding/1.0",
            "status": "accepted_independent_root_readback", "accepted_by_thread_id": admission.MAS_THREAD,
            "root_commit": "a" * 40, "root_tree": "b" * 40,
            "delivery_ref": reference(admission.DELIVERY, delivery)}
        documents = {admission.ACCEPTANCE: accepted, admission.DELIVERY: delivery,
                     admission.POLICY: self.policy, admission.NONREVOCATION: revocation}
        class FixturePath:
            def __truediv__(self, name):
                assert name == admission.ACCEPTANCE
                return self
            def is_file(self):
                return True
            def read_bytes(self):
                return canonical(accepted)
        self.gate = object.__new__(admission.ObservationProxyAdmission)
        self.gate.root, self.gate.stack = FixturePath(), ExitStack()
        self.gate.held, self.gate.context, self.gate.policy, self.gate.policy_ref = [], None, None, None
        self.gate.closed = False
        def read(ref, fixed=None):
            admission.reference(ref, fixed)
            value = documents[ref["relative_path"]]
            assert reference(ref["relative_path"], value) == ref
            return copy.deepcopy(value)
        self.gate.read = Mock(side_effect=read)
        self.retained = []

    def hold(self, root, refs):
        assert root is self.gate.root
        held = SimpleNamespace(replay=Mock(), closed=False)
        class FixtureRetention:
            def __enter__(self):
                return held
            def __exit__(self, *args):
                held.closed = True
        self.retained.append(held)
        return FixtureRetention()

    def load(self):
        with patch.object(admission, "DemoContextAdmission", return_value=self.context), \
             patch.object(admission, "RetainedFiles", side_effect=self.hold):
            return self.gate.load()


class ObservationTimeoutHandshakeFixtureTests(unittest.TestCase):
    def test_new_60s_policy_and_receipt_agree(self):
        f = Fixture()
        try:
            self.assertIs(f.load(), f.gate)
            receipt = f.gate.receipt()
            self.assertEqual(receipt["timeout_ms"], 60000)
            self.assertEqual(receipt["response_limit_bytes"], 16 * 1024 * 1024)
            self.assertEqual(receipt["route"], {"method": "GET", "path": "/api/project-assessment/observation"})
            self.assertIs(receipt["read_only"], True)
            self.assertEqual(receipt["effects"], admission.NO_EFFECTS)
            self.assertTrue(all(value is False for value in receipt["effects"].values()))
        finally:
            f.gate.close()
        self.assertTrue(all(held.closed for held in f.retained))
        f.context.close.assert_called_once()

    def test_old_30s_policy_is_refused(self):
        f = Fixture(timeout=30000)
        with self.assertRaisesRegex(ValueError, "OBSERVATION_EXTENSION_EXACT_READ_ONLY_POLICY_REQUIRED"):
            f.load()
        self.assertTrue(f.gate.closed)
        f.context.close.assert_called_once()

    def test_limit_route_readonly_Mode_and_false_effects_are_still_strict(self):
        changes = {
            "over16MiB": lambda p: p.update(response_limit_bytes=16 * 1024 * 1024 + 1),
            "POST": lambda p: p.update(route={"method": "POST", "path": "/api/project-assessment/observation"}),
            "write": lambda p: p.update(read_only=False),
            "calculation": lambda p: p["effects"].update(ENV_called=True),
            "crossMode": lambda p: p.update(mode_id="component_mode"),
            "otherUpstream": lambda p: p.update(upstream={"hostname": "127.0.0.1", "port": 54949}),
            "floatTimeout": lambda p: p.update(timeout_ms=60000.0),
            "unboundedTimeout": lambda p: p.update(timeout_ms=60001),
        }
        for name, mutate in changes.items():
            with self.subTest(name=name):
                f = Fixture(mutate=mutate)
                with self.assertRaisesRegex(ValueError, "OBSERVATION_EXTENSION_EXACT_READ_ONLY_POLICY_REQUIRED"):
                    f.load()
                self.assertTrue(f.gate.closed)

    def test_R3_policy_names_leave_R2_delivery_and_acceptance_paths_unchanged(self):
        self.assertTrue(admission.POLICY.endswith("/ROOT_OBSERVATION_PROXY_POLICY_R3.json"))
        self.assertTrue(admission.NONREVOCATION.endswith("/ROOT_OBSERVATION_PROXY_NONREVOCATION_R3.json"))
        self.assertTrue(admission.DELIVERY.endswith("/ROOT_OBSERVATION_PROXY_DELIVERY_R2.json"))
        self.assertTrue(admission.ACCEPTANCE.endswith("/ACCEPTED_OBSERVATION_PROXY_BINDING_R2.json"))


class WebFixture:
    """Only exact Web policy predicates run; all authority/retention is mocked."""
    def __init__(self, web, *, mutate=None, original_ref=None, old_authority_name=None):
        self.web = web
        binding = {"TEST_ONLY_state": "synthetic_G28_binding_not_activation"}
        self.original = SimpleNamespace(policy_ref=copy.deepcopy(original_ref or web.RETAINED_OBSERVATION),
            replay=Mock(), close=Mock(), context=SimpleNamespace(port=SimpleNamespace(base_gate=lambda:
                SimpleNamespace(admission={"current_binding": binding}, authority=SimpleNamespace(_projection=Mock())))))
        self.original.load = Mock(return_value=self.original)
        policy = {"schema_version": "root-web-context-assets-policy/1.0", "issuer": web.ISSUER,
            "decision": "accepted_exact_versioned_web_context_assets", "fixture_only": False,
            "current_binding": binding, "mode_id": "material_mode", "workflow_path": "path_a_quick_feedback",
            "retained_observation_policy_ref": copy.deepcopy(web.RETAINED_OBSERVATION),
            "retained_context_policy_ref": web.CONTEXT_REF, "retained_r4_source_ref": copy.deepcopy(web.RETAINED_R4),
            "source_files": [{"relative_path":web.RUNTIME_RELATIVE+"/"+name,"bytes":1,"sha256":"0"*64}
                             for name in web.SOURCE_NAMES],
            "web_entry":web.ENTRY,"web_arguments":web.ARGUMENTS,"lifecycle_entry":web.CONTROLLER,
            "service_module":web.SERVICE_MODULE,"asset_routes":web.ROUTES,
            "inherited_api_routes":"unchanged_r4_handler","scientific_or_price_inputs_changed":False,
            "read_only":True,"effects":copy.deepcopy(web.NO_EFFECTS)}
        if mutate is not None:
            mutate(policy)
        policy_ref = reference(web.POLICY,policy)
        if old_authority_name=="policy":
            policy_ref["relative_path"]=policy_ref["relative_path"].replace("POLICY_R2.json","POLICY_R1.json")
        revocation = {"schema_version":"root-web-context-assets-nonrevocation/1.0","issuer":web.ISSUER,
            "status":"active","current_binding":binding,"policy_ref":policy_ref}
        revocation_ref = reference(web.NONREVOCATION,revocation)
        if old_authority_name=="nonrevocation":
            revocation_ref["relative_path"]=revocation_ref["relative_path"].replace("NONREVOCATION_R2.json","NONREVOCATION_R1.json")
        delivery = {"schema_version":"root-web-context-assets-delivery/1.0","issuer":web.ISSUER,
            "current_binding":binding,"policy_ref":policy_ref,"nonrevocation_ref":revocation_ref,
            "root_source":{"commit":"a"*40,"tree":"b"*40,"members":[
                {"installed_relative_to_workspace":ref["relative_path"],"bytes":ref["bytes"],"sha256":ref["sha256"]}
                for ref in (policy_ref,revocation_ref)]}}
        accepted = {"schema_version":"mas-web-context-assets-accepted-binding/1.0",
            "status":"accepted_independent_root_readback","accepted_by_thread_id":web.MAS_THREAD,
            "root_commit":"a"*40,"root_tree":"b"*40,"delivery_ref":reference(web.DELIVERY,delivery)}
        documents = {web.ACCEPTANCE:accepted,web.DELIVERY:delivery,
                     policy_ref["relative_path"]:policy,revocation_ref["relative_path"]:revocation}
        class FixturePath:
            def __truediv__(self, name):
                assert name == web.ACCEPTANCE
                return self
            def is_file(self):
                return True
            def read_bytes(self):
                return canonical(accepted)
        self.gate = object.__new__(web.WebContextAssetsAdmission)
        self.gate.root,self.gate.stack,self.gate.held = FixturePath(),ExitStack(),[]
        self.gate.original,self.gate.policy,self.gate.policy_ref,self.gate.closed = None,None,None,False
        self.gate.no_reparse = Mock()
        def read(ref, fixed=None):
            web.reference(ref,fixed)
            value=documents[ref["relative_path"]]
            assert reference(ref["relative_path"],value)==ref
            return copy.deepcopy(value)
        self.gate.read=Mock(side_effect=read)
        self.retained=[]

    def hold(self,root,refs):
        assert root is self.gate.root
        held=SimpleNamespace(replay=Mock(),closed=False)
        class FixtureRetention:
            def __enter__(self):
                return held
            def __exit__(self,*args):
                held.closed=True
        self.retained.append(held)
        return FixtureRetention()

    def load(self):
        with patch.object(self.web,"ObservationProxyAdmission",return_value=self.original), \
             patch.object(self.web,"RetainedFiles",side_effect=self.hold):
            return self.gate.load()


class WebObservation60PairFixtureTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from web_context_assets_extension_r1 import admission as web
        cls.web=web

    def test_source_constants_exactly_join_Root_noncurrent_policy3_and_new_r4(self):
        web=self.web
        policy_path=Path(__file__).parent/"root_binding/ROOT_OBSERVATION_PROXY_POLICY_R3.json"
        try:
            policy_raw=native(policy_path).read_bytes()
        except FileNotFoundError:
            self.skipTest('explicit Root-owned policy3 QA input unavailable')
        expected={"relative_path":web.RUNTIME_RELATIVE+"/mas/observation_proxy_extension_r2/root_binding/ROOT_OBSERVATION_PROXY_POLICY_R3.json",
            "bytes":3675,"sha256":"90decbf1a074375f3fa6aca0ab2c634fc6a948fa91611c0b1370f7dc6909a2df"}
        self.assertEqual(len(policy_raw),expected["bytes"])
        self.assertEqual(hashlib.sha256(policy_raw).hexdigest(),expected["sha256"])
        self.assertEqual(web.RETAINED_OBSERVATION,expected)
        r4_path=Path(__file__).resolve().parents[1]/"new_model_display_r4/display_server.mjs"
        r4_raw=native(r4_path).read_bytes()
        self.assertEqual(web.RETAINED_R4,{"relative_path":web.RUNTIME_RELATIVE+"/mas/new_model_display_r4/display_server.mjs",
            "bytes":len(r4_raw),"sha256":hashlib.sha256(r4_raw).hexdigest()})
        self.assertTrue(web.DELIVERY.endswith("/ROOT_WEB_CONTEXT_ASSETS_DELIVERY_R1.json"))
        self.assertTrue(web.ACCEPTANCE.endswith("/ACCEPTED_WEB_CONTEXT_ASSETS_BINDING_R1.json"))
        self.assertTrue(web.POLICY.endswith("/ROOT_WEB_CONTEXT_ASSETS_POLICY_R2.json"))
        self.assertTrue(web.NONREVOCATION.endswith("/ROOT_WEB_CONTEXT_ASSETS_NONREVOCATION_R2.json"))

    def test_paired_Web_policy_mechanism_accepts_selected_Obs3_and_normal_closes(self):
        f=WebFixture(self.web)
        try:
            self.assertIs(f.load(),f.gate)
            result=f.gate.receipt()
            self.assertEqual(result["retained_observation_policy_ref"],self.web.RETAINED_OBSERVATION)
            self.assertIs(result["read_only"],True)
            self.assertEqual(result["effects"],self.web.NO_EFFECTS)
        finally:
            f.gate.close()
        self.assertTrue(all(held.closed for held in f.retained))
        f.original.close.assert_called_once()

    def test_wrong_Web_retained_policy_path_pin_and_r4_hash_are_refused(self):
        changes={
            "old_Obs2_path":lambda p:p["retained_observation_policy_ref"].update(relative_path=
                self.web.RETAINED_OBSERVATION["relative_path"].replace("POLICY_R3.json","POLICY_R2.json")),
            "wrong_policy_bytes":lambda p:p["retained_observation_policy_ref"].update(bytes=3676),
            "wrong_r4_hash":lambda p:p["retained_r4_source_ref"].update(sha256="0"*64)}
        for name,mutate in changes.items():
            with self.subTest(name=name):
                f=WebFixture(self.web,mutate=mutate)
                with self.assertRaisesRegex(ValueError,"WEB_CONTEXT_ASSETS_EXACT_PRESENTATION_POLICY_REQUIRED"):
                    f.load()
                self.assertTrue(f.gate.closed)

    def test_wrong_original_Obs_receipt_does_not_unlock_Web_policy(self):
        wrong=dict(self.web.RETAINED_OBSERVATION,sha256="0"*64)
        f=WebFixture(self.web,original_ref=wrong)
        with self.assertRaisesRegex(ValueError,"WEB_CONTEXT_ASSETS_RETAINED_OBSERVATION_POLICY_CHANGED"):
            f.load()
        self.assertTrue(f.gate.closed)

    def test_R1_delivery_cannot_reselect_old_Web_policy_or_nonrevocation_R1(self):
        for name in ("policy","nonrevocation"):
            with self.subTest(name=name):
                f=WebFixture(self.web,old_authority_name=name)
                with self.assertRaisesRegex(ValueError,"FIXED_AUTHORITY_PATH_REQUIRED"):
                    f.load()
                self.assertTrue(f.gate.closed)
