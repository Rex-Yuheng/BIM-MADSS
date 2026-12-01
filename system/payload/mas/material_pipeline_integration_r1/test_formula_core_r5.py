"""Isolated origin/preparation fixtures; no genuine Owner or numeric invocation.

The real nine selected Source pins are inspected as static CodeType objects.
Synthetic module objects are constructed without exec or calling a formula.
The existing eight-port binder is an explicit fixture stub, not qualification.
"""
import hashlib
import os
from pathlib import Path
import sys
import threading
from types import CodeType, FunctionType, ModuleType, SimpleNamespace
import unittest
from unittest.mock import Mock, patch
import uuid

from . import formula_core_r5 as bridge
from .admission import IntegrationRefusal, MaterialPipelineAdmission
from .journal import canonical, digest
from lifecycle_rules_r1.borrowed import BorrowedFunction, OwnerCore

RUNTIME_RELATIVE = ".bounded/mas_product_integrated_closure_r1/product_runtime_r1"


class Fixture:
    """Explicit fake permission/loader; never an actual original Owner."""
    def __init__(self):
        self.root = Path(os.environ["FORMULA_CORE_FIXTURE_ROOT"]) / uuid.uuid4().hex
        self.root.mkdir(parents=True)
        self.raw, self.modules, self.module_calls = {}, {}, []
        self.scope = {"mode_id": "material_mode", "path_id": "Path_A",
                      "case_id": "fixture", "component_id": "fixture-owner-evaluation"}
        self.key, self.instance = digest("fixture-input"), "fixture-instance"
        self.entry = SimpleNamespace(project={"scope": self.scope})
        self.loader = object()
        self.authority = object.__new__(MaterialPipelineAdmission)
        self.authority.fixture_only = True
        self.authority.root = self.root
        self.authority.capability = object()
        self.authority.sources = SimpleNamespace(raw=self.raw)
        self.authority.original = SimpleNamespace(port=SimpleNamespace(_module=self.module))
        self.authority.authorize = Mock(side_effect=self.authorize)
        self.authority.replay = Mock()
        self.authority.policy = {"accepted_lifecycle_inputs": [{
            "input_sha256": self.key, "owner_scope": self.scope,
            "component_instance_id": self.instance, "owner_core_binding": {"original": "untouched"}}]}
        self.calls = {"numeric": 0, "serial": 0}
        self.base = OwnerCore({key: BorrowedFunction(self.never_numeric, "fixture_base", "never_numeric",
            {"relative_path": "fixture/base.py", "bytes": 1, "sha256": digest("fixture-base")},
            ({"relative_path": "fixture/base-selection.json", "bytes": 1,
              "sha256": digest("fixture-selection")},)) for key in bridge.CORE_KEYS})
        original_runtime = Path(os.environ["FORMULA_CORE_SOURCE_RUNTIME"])
        for module, symbol, size, sha in bridge.EXTRA_PORTS.values():
            if module in self.modules:
                continue
            logical = RUNTIME_RELATIVE + "/mas/" + module.replace(".", "/") + ".py"
            raw = (original_runtime / "mas" / (module.replace(".", "/") + ".py")).read_bytes()
            assert len(raw) == size and hashlib.sha256(raw).hexdigest() == sha
            self.raw[logical] = raw
            target = self.root / logical
            # Preserve the identical fixture target while supporting native
            # Windows paths beyond MAX_PATH; this changes no permission/root.
            native_target = Path("\\\\?\\" + str(target)) if os.name == "nt" else target
            native_target.parent.mkdir(parents=True, exist_ok=True)
            with native_target.open("xb") as stream:
                stream.write(raw)
            loaded = ModuleType(module)
            loaded.__file__ = str(target)
            compiled = compile(raw, str(target), "exec", dont_inherit=True, optimize=sys.flags.optimize)
            for wanted_module, wanted_symbol, _, _ in bridge.EXTRA_PORTS.values():
                if wanted_module == module:
                    code = next(item for item in compiled.co_consts
                                if isinstance(item, CodeType) and item.co_name == wanted_symbol)
                    setattr(loaded, wanted_symbol, FunctionType(code, vars(loaded), wanted_symbol))
            self.modules[module] = loaded
        self.api_ref = self.retained(RUNTIME_RELATIVE + "/mas/lifecycle_rules_r1/formula_paths_r5.py",
                                     b"# Explicit synthetic API Source fixture, not an adopted API.\n")
        self.register_ref = self.retained(RUNTIME_RELATIVE + "/mas/lifecycle_rules_r1/FORMULA_REGISTER_R5.json",
                                          b'{"fixture_only":true}\n')
        selection = self.retained("fixture/original-selection.json", b'{"fixture_only":true}\n')
        ports = [{"key": key, "module": module, "symbol": symbol,
            "source_ref": {"relative_path": RUNTIME_RELATIVE + "/mas/" + module.replace(".", "/") + ".py",
                           "bytes": size, "sha256": sha}, "selection_refs": [selection]}
            for key, (module, symbol, size, sha) in bridge.EXTRA_PORTS.items()]
        self.row = {"schema_version": bridge.BINDING_SCHEMA, "preparation_id": "fixture-origin-A",
            "allowed": True, "method_id": bridge.PREPARATION_METHOD, "input_sha256": self.key,
            "owner_scope": self.scope, "component_instance_id": self.instance,
            "formula_api_ref": self.api_ref, "formula_register_ref": self.register_ref,
            "ports": ports, "scientific_execution": False}
        self.authority.policy["accepted_formula_preparations"] = [self.row]

    def retained(self, name, raw):
        self.raw[name] = raw
        return {"relative_path": name, "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}

    def module(self, name):
        self.module_calls.append(name)
        return self.modules[name]

    def authorize(self, entry, operation, capability):
        assert entry is self.entry and operation == "read_lifecycle_diagnostic"
        assert capability is self.authority.capability
        return {"fixture_only": True}

    def never_numeric(self, *args, **kwargs):
        self.calls["numeric"] += 1
        raise AssertionError("No numeric function may run during preparation")

    def serial(self):
        self.calls["serial"] += 1
        assert threading.current_thread() is threading.main_thread()

    def service(self):
        return SimpleNamespace(pipeline_authority=self.authority, _serial=self.serial,
            original=SimpleNamespace(_wall_owner=SimpleNamespace(_walls={self.instance:
                SimpleNamespace(_entry=self.entry, _loader=self.loader)})),
            _journals={self.key: SimpleNamespace(entry=self.entry)},
            public_pipeline_status={"existing_status": "preserve"},
            public_diagnostics={"old-report": {"original": "unchanged"}})

    def bind(self):
        return bridge.bind_qualified_formula_core(existing_original_entry=self.entry,
            original_normal_loader=self.loader, authority=self.authority,
            capability=self.authority.capability, preparation_id=self.row["preparation_id"])


class FormulaCoreR5Tests(unittest.TestCase):
    def setUp(self):
        self.fixture = Fixture()
        self.runtime_patch = patch.object(bridge, "_runtime_relative", return_value=RUNTIME_RELATIVE)
        self.base_patch = patch.object(bridge, "bind_qualified_owner_core", return_value=self.fixture.base)
        self.runtime_patch.start()
        self.base_binder = self.base_patch.start()
        self.addCleanup(self.runtime_patch.stop)
        self.addCleanup(self.base_patch.stop)

    def test_origin_binds_seventeen_ports_without_invoking_or_changing_frozen_row(self):
        f = self.fixture
        before = canonical(f.authority.policy["accepted_lifecycle_inputs"])
        with patch.object(OwnerCore, "invoke", side_effect=AssertionError("numeric invoke forbidden")):
            core = f.bind()
            for key in (*bridge.CORE_KEYS, *bridge.EXTRA_PORTS):
                self.assertIsInstance(core.port(key), BorrowedFunction)
        self.assertEqual(len(f.module_calls), 9)
        self.assertEqual(f.calls["numeric"], 0)
        self.assertEqual(canonical(f.authority.policy["accepted_lifecycle_inputs"]), before)
        self.base_binder.assert_called_once_with(existing_original_entry=f.entry,
            original_normal_loader=f.loader, authority=f.authority,
            capability=f.authority.capability, input_sha256=f.key)

    def test_no_new_rows_and_cached_none_are_byte_noops(self):
        f = self.fixture
        for rows in (None, []):
            f.authority.policy["accepted_formula_preparations"] = rows
            service = f.service()
            service._serial = Mock(side_effect=AssertionError("legacy replay forbidden"))
            before = canonical(service.public_pipeline_status)
            self.assertIsNone(bridge.prepare_formula_capabilities(service))
            self.assertEqual(canonical(service.public_pipeline_status), before)
            service._serial.assert_not_called()
        self.assertFalse(bridge.append_prepared_capabilities(object(), None))
        self.base_binder.assert_not_called()

    def test_unknown_port_is_closed_before_base_binding(self):
        self.fixture.row["ports"][0]["key"] = "eco.unsupported"
        with self.assertRaisesRegex(IntegrationRefusal, "FIXED_SELECTED_PORT_SET"):
            self.fixture.bind()
        self.base_binder.assert_not_called()

    def test_port_source_and_selection_tampering_are_refused(self):
        f = self.fixture
        for ref in (f.row["ports"][0]["source_ref"], f.row["ports"][0]["selection_refs"][0]):
            original = f.raw[ref["relative_path"]]
            f.raw[ref["relative_path"]] = original + b"tamper"
            with self.assertRaisesRegex(IntegrationRefusal, "SOURCE_NOT_EXACTLY_RETAINED"):
                f.bind()
            f.raw[ref["relative_path"]] = original
        self.base_binder.assert_not_called()

    def test_replaced_code_with_claimed_original_filename_is_refused(self):
        f = self.fixture
        module = f.modules["eco_cost_execution_r7.calculations"]
        compiled = compile("def _source(*args, **kwargs):\n    return None\n", module.__file__,
                           "exec", dont_inherit=True, optimize=sys.flags.optimize)
        code = next(item for item in compiled.co_consts if isinstance(item, CodeType))
        module._source = FunctionType(code, vars(module), "_source")
        with self.assertRaisesRegex(IntegrationRefusal, "SELECTED_FUNCTION_CODE_CHANGED"):
            f.bind()

    def test_wrong_module_origin_is_refused(self):
        self.fixture.modules["component_heatmap"].__file__ += ".foreign"
        with self.assertRaisesRegex(IntegrationRefusal, "ORIGINAL_MODULE_ORIGIN"):
            self.fixture.bind()

    def test_foreign_scope_and_unbound_preparation_are_local_refusals(self):
        f = self.fixture
        f.row["owner_scope"] = {"mode_id": "component_mode"}
        with self.assertRaisesRegex(IntegrationRefusal, "ORIGINAL_OWNER_SCOPE_CHANGED"):
            f.bind()
        f.authority.policy["accepted_formula_preparations"] = []
        with self.assertRaisesRegex(IntegrationRefusal, "EXACT_ROOT_PREPARATION_UNBOUND"):
            f.bind()
        self.base_binder.assert_not_called()

    def test_exact_authority_type_and_fixed_api_register_paths_are_required(self):
        f = self.fixture
        with self.assertRaisesRegex(IntegrationRefusal, "EXACT_ORIGINAL_ADMISSION"):
            bridge.bind_qualified_formula_core(existing_original_entry=f.entry,
                original_normal_loader=f.loader, authority=SimpleNamespace(),
                capability=f.authority.capability, preparation_id=f.row["preparation_id"])
        for value in (None, dict(f.api_ref, relative_path="fixture/other_api.py")):
            f.row["formula_api_ref"] = value
            with self.assertRaisesRegex(IntegrationRefusal, "EXACT_API_REGISTER_PATH"):
                f.bind()
        f.row["formula_api_ref"] = f.api_ref
        f.row["formula_register_ref"] = None
        with self.assertRaisesRegex(IntegrationRefusal, "EXACT_API_REGISTER_PATH"):
            f.bind()
        self.base_binder.assert_not_called()

    def test_prepare_local_failure_preserves_old_diagnostic_and_reports_origin_only(self):
        f = self.fixture
        bad = bridge._detached(f.row)
        bad["preparation_id"] = "fixture-origin-bad"
        bad["ports"][0]["source_ref"]["sha256"] = "0" * 64
        f.authority.policy["accepted_formula_preparations"].append(bad)
        service = f.service()
        before_status, before_report = canonical(service.public_pipeline_status), canonical(service.public_diagnostics)
        with patch.object(OwnerCore, "invoke", side_effect=AssertionError("numeric invoke forbidden")):
            summary = bridge.prepare_formula_capabilities(service)
        self.assertEqual(summary["preparations"][0]["status"], bridge.ORIGIN_ONLY)
        self.assertEqual(len(summary["preparations"][0]["available_ports"]), 17)
        self.assertEqual(summary["preparations"][1]["status"], "typed_unavailable")
        self.assertEqual(summary["unbound_preparation_ids"], ["fixture-origin-bad"])
        for key in ("numeric_calls", "solver_runs", "LLM_calls", "Store_writes"):
            self.assertEqual(summary[key], 0)
        self.assertFalse(summary["scientific_ready"])
        self.assertEqual(canonical(service.public_pipeline_status), before_status)
        self.assertEqual(canonical(service.public_diagnostics), before_report)

    def test_append_only_detaches_cached_json_and_does_not_read_resources(self):
        service = SimpleNamespace(public_pipeline_status={"original": {"keep": True}},
            _serial=Mock(side_effect=AssertionError("serial forbidden")),
            pipeline_authority=Mock(side_effect=AssertionError("authority forbidden")))
        cached = {"status": bridge.ORIGIN_ONLY, "scientific_ready": False,
                  "preparations": [{"fixture": True}]}
        errors = []
        def worker_append():
            try:
                self.assertTrue(bridge.append_prepared_capabilities(service, cached))
            except BaseException as error:
                errors.append(error)
        thread = threading.Thread(target=worker_append)
        thread.start()
        thread.join()
        self.assertEqual(errors, [])
        self.assertEqual(service.public_pipeline_status["original"], {"keep": True})
        cached["preparations"][0]["fixture"] = False
        self.assertTrue(service.public_pipeline_status["formula_preparation_v1"]["preparations"][0]["fixture"])
        service._serial.assert_not_called()

    def test_prepare_rejects_worker_thread_before_original_binding(self):
        errors = []
        def worker_prepare():
            try:
                bridge.prepare_formula_capabilities(self.fixture.service())
            except IntegrationRefusal as error:
                errors.append(error.code)
        thread = threading.Thread(target=worker_prepare)
        thread.start()
        thread.join()
        self.assertEqual(errors, ["FORMULA_R5_ORIGINAL_OWNER_THREAD_REQUIRED"])
        self.base_binder.assert_not_called()
