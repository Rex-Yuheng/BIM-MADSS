"""Explicit in-memory read fixture; never opens an Original Store or Owner.

The retained record/policy snapshots are evidence inputs, not fixture grants.
Only this fixture's current-authorize double supplies the proposed Root row.
"""
import copy
import hashlib
import json
import os
from pathlib import Path
import threading
from types import SimpleNamespace
import unittest

from .admission import IntegrationRefusal, MaterialPipelineAdmission, OPERATIONS, need
from .journal import OriginalStoreOptimizationJournal, DIAGNOSTIC_KIND, RUN_KIND, canonical, digest


class ReadDatabaseFixture:
    def __init__(self, scope, record_id, raw):
        self.rows = {(scope, DIAGNOSTIC_KIND, record_id): raw}
        self.reads = []

    def execute(self, sql, parameters):
        if not sql.startswith("SELECT payload FROM records WHERE scope=? AND kind=? AND id=?"):
            raise AssertionError("FIXTURE_REFUSES_ALL_WRITES_AND_OTHER_SQL")
        self.reads.append((sql, parameters))
        raw = self.rows.get(tuple(parameters))
        return SimpleNamespace(fetchone=lambda: None if raw is None else (raw,))


class OriginalOwnerFixture:
    fixture_only = True

    def __init__(self, db):
        self.db = db

    def _transaction(self):
        raise AssertionError("HISTORICAL_READ_MUST_NOT_ENTER_A_WRITER")


class ExistingEntryFixture:
    fixture_only = True

    def __init__(self, project, db):
        self.project = project
        self.db, self.owner, self.mutex = db, OriginalOwnerFixture(db), threading.RLock()
        self.project_scope_raw = canonical(project["scope"])

    def _same_original_store(self):
        need(self.owner.db is self.db, "FIXTURE_ORIGINAL_RESOURCE_CHANGED")


class CurrentAuthorityFixture:
    """No genuine authority: current authorization is an explicit test double."""
    fixture_only = True
    verify_saved_lifecycle_diagnostic_binding = MaterialPipelineAdmission.__dict__.get(
        "verify_saved_lifecycle_diagnostic_binding")

    def __init__(self, current, policy, original_policy, raw):
        self.capability = object()
        self.current, self.policy = current, policy
        self.original = SimpleNamespace(policy=original_policy)
        self.sources = SimpleNamespace(raw=raw)
        self.calls, self.historical_calls = [], 0

    def authorize(self, entry, operation, capability):
        need(capability is self.capability and operation in OPERATIONS,
             "FIXTURE_CURRENT_CAPABILITY_REQUIRED")
        need(threading.current_thread() is threading.main_thread(), "FIXTURE_CURRENT_THREAD_REQUIRED")
        entry._same_original_store()
        need(entry.project["scope"] == self.current["owner_scope"], "FIXTURE_CURRENT_SCOPE_REQUIRED")
        self.calls.append(operation)
        return copy.deepcopy(self.current)


class HistoricalDiagnosticTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root = Path(os.environ["MAS_HISTORICAL_DIAGNOSTIC_FIXTURE_ROOT"])
        cls.config = json.loads((cls.root / "FIXTURE_INPUT_REFS_R1.json").read_bytes())

    def read_fixture(self, key):
        ref = self.config["snapshots"][key]
        raw = (self.root / ref["fixture_relative_path"]).read_bytes()
        self.assertEqual((len(raw), hashlib.sha256(raw).hexdigest()), (ref["bytes"], ref["sha256"]))
        return raw

    def setUp(self):
        self.raw = self.read_fixture("saved_record")
        self.saved = json.loads(self.raw)
        self.proposal = json.loads(self.read_fixture("Root_proposal"))
        self.delta = json.loads(self.read_fixture("binding_delta"))
        self.current = copy.deepcopy(self.delta[
            "current_authorize_owner_binding_from_exact_current_selectors_and_original_code"])
        # Explicit fixture ABI only; genuine production constructor is never called.
        self.current["fixture_only"] = True
        self.policy = json.loads(self.read_fixture("current_pipeline"))
        self.original_policy = json.loads(self.read_fixture("current_eight"))
        self.grant = copy.deepcopy(self.proposal["proposed_row"])
        self.policy["historical_lifecycle_diagnostic_bindings"] = [self.grant]
        old_refs = self.proposal["historical_policy_refs"]
        raw = {old_refs[0]["relative_path"]: self.read_fixture("old_pipeline"),
               old_refs[1]["relative_path"]: self.read_fixture("old_eight")}
        self.policy["source_files"].extend(copy.deepcopy(old_refs))
        self.authority = CurrentAuthorityFixture(self.current, self.policy, self.original_policy, raw)
        scope = canonical(self.current["owner_scope"]).decode("utf-8")
        self.db = ReadDatabaseFixture(scope, self.saved["record_id"], self.raw)
        project = {"scope": copy.deepcopy(self.current["owner_scope"]),
                   "project_id": self.original_policy["project_id"],
                   "store": copy.deepcopy(self.original_policy["original_store"])}
        self.entry = ExistingEntryFixture(project, self.db)
        self.journal = OriginalStoreOptimizationJournal._fixture(existing_original_entry=self.entry,
            authority=self.authority, capability=self.authority.capability)

    def read(self):
        return self.journal.read_lifecycle_diagnostic(self.saved["record_id"])

    def replace_record(self):
        self.raw = canonical(self.saved)
        self.db.rows[(self.journal._scope, DIAGNOSTIC_KIND, self.saved["record_id"])] = self.raw

    def rebind_policy_snapshot(self, key, mutate):
        """Re-pin intentionally invalid metadata to test semantic refusal, not only SHA."""
        old_ref = self.proposal["historical_policy_refs"][0 if key == "old_pipeline" else 1]
        policy = json.loads(self.authority.sources.raw[old_ref["relative_path"]])
        mutate(policy)
        raw = canonical(policy)
        ref = {"relative_path": old_ref["relative_path"], "bytes": len(raw),
               "sha256": hashlib.sha256(raw).hexdigest()}
        self.authority.sources.raw[ref["relative_path"]] = raw
        self.policy["source_files"] = [item for item in self.policy["source_files"]
            if item.get("relative_path") != ref["relative_path"]] + [ref]
        if key == "old_pipeline":
            self.saved["owner_binding"]["policy_ref"] = ref
        else:
            owner = self.saved["owner_binding"]["original_owner_binding"]
            owner["policy_ref"] = owner["qualification_ref"] = ref
            self.rebind_policy_snapshot("old_pipeline", lambda value: value.update(
                original_eight_agent_policy_ref=ref))
        self.grant["saved_owner_binding"] = copy.deepcopy(self.saved["owner_binding"])
        self.replace_record()
        self.grant["record_sha256"] = hashlib.sha256(self.raw).hexdigest()

    def test_exact_old_record_read_after_upgrade_does_not_write(self):
        before = copy.deepcopy(self.db.rows)
        input_before, binding_before = copy.deepcopy(self.policy["accepted_lifecycle_inputs"]), copy.deepcopy(self.current)
        result = self.read()
        self.assertEqual(result, {**self.saved, "record_sha256": self.grant["record_sha256"]})
        self.assertEqual(self.raw, canonical(self.saved))
        self.assertEqual(before, self.db.rows)
        self.assertEqual(input_before, self.policy["accepted_lifecycle_inputs"])
        self.assertEqual(binding_before, self.current)
        self.assertNotEqual(result["owner_binding"], self.current)
        self.assertFalse(result["diagnostic"]["scientific_ready"])
        self.assertTrue(all(op.startswith("SELECT ") for op, _ in self.db.reads))

    def test_current_binding_read_stays_on_unchanged_branch_without_grant(self):
        self.policy["historical_lifecycle_diagnostic_bindings"] = []
        self.saved["owner_binding"] = copy.deepcopy(self.current)
        self.replace_record()
        self.authority.verify_saved_lifecycle_diagnostic_binding = lambda **kw: self.fail("CURRENT_BRANCH_USED_HISTORY")
        self.assertEqual(self.read()["owner_binding"], self.current)

    def test_missing_duplicate_and_widened_root_grant_are_refused(self):
        for changes in ([], [self.grant, copy.deepcopy(self.grant)],
                        [{**self.grant, "allowed_operations": ["read_lifecycle_diagnostic", "save_lifecycle_diagnostic"]}],
                        [{**self.grant, "schema_version": "not-the-selected-schema"}],
                        [{key: value for key, value in self.grant.items() if key != "saved_input_binding_sha256"}]):
            with self.subTest(grant=repr(changes)[:100]):
                self.policy["historical_lifecycle_diagnostic_bindings"] = changes
                with self.assertRaises(IntegrationRefusal): self.read()

    def test_changed_grant_scope_mode_instance_and_hashes_are_refused(self):
        original = copy.deepcopy(self.grant)
        mutations = {"record_sha256": "0" * 64, "input_sha256": "1" * 64,
            "diagnostic_sha256": "2" * 64, "saved_input_binding_sha256": "3" * 64,
            "component_instance_id": "different-instance",
            "owner_scope": {**original["owner_scope"], "mode_id": "component_mode"}}
        for key, value in mutations.items():
            with self.subTest(field=key):
                self.policy["historical_lifecycle_diagnostic_bindings"] = [{**original, key: value}]
                with self.assertRaises(IntegrationRefusal): self.read()

    def test_changed_saved_record_report_input_and_owner_are_refused(self):
        original = copy.deepcopy(self.saved)
        for key in ("record_id", "input_sha256", "diagnostic", "owner_binding", "input_binding"):
            with self.subTest(field=key):
                self.saved = copy.deepcopy(original)
                if key == "diagnostic": self.saved[key]["conclusion_ceiling"] = "tampered"
                elif key == "input_binding": self.saved[key]["component_instance_id"] = "foreign"
                elif key == "owner_binding": self.saved[key]["owner_scope"]["mode_id"] = "component_mode"
                else: self.saved[key] = "changed"
                if key == "record_id":
                    self.db.rows[(self.journal._scope, DIAGNOSTIC_KIND, original["record_id"])] = canonical(self.saved)
                    self.saved["record_id"] = original["record_id"]
                else: self.replace_record()
                with self.assertRaises(IntegrationRefusal): self.read()

    def test_current_input_row_must_still_be_exact(self):
        for field, value in (("component_instance_id", "foreign"),
                             ("owner_core_binding", {"changed": True}),
                             ("input_ref", {"changed": True})):
            with self.subTest(field=field):
                self.policy["accepted_lifecycle_inputs"] = [{**self.saved["input_binding"], field: value}]
                with self.assertRaises(IntegrationRefusal): self.read()

    def test_historical_policies_must_be_retained_declared_and_hash_exact(self):
        key = self.grant["saved_owner_binding"]["policy_ref"]["relative_path"]
        original = self.authority.sources.raw[key]
        self.authority.sources.raw[key] = original + b" "
        with self.assertRaises(IntegrationRefusal): self.read()
        self.authority.sources.raw[key] = original
        self.policy["source_files"] = [row for row in self.policy["source_files"] if row.get("relative_path") != key]
        with self.assertRaises(IntegrationRefusal): self.read()
        self.authority.sources.raw.pop(key)
        with self.assertRaises(IntegrationRefusal): self.read()

    def test_retained_old_eight_policy_cannot_change_scope_mode_store_project_or_roles(self):
        for field, value in (("mode_id", "component_mode"), ("original_store", {"changed": True}),
                             ("project_id", "foreign"), ("role_mapping", {}), ("owner_scopes", [])):
            with self.subTest(field=field):
                self.setUp()
                self.rebind_policy_snapshot("old_eight", lambda old: old.update({field: value}))
                with self.assertRaises(IntegrationRefusal): self.read()

    def test_retained_old_pipeline_issuer_decision_input_and_false_flags_required(self):
        for field, value in (("issuer", {}), ("decision", "not-accepted"),
                             ("accepted_lifecycle_inputs", []), ("fixture_only", True),
                             ("formal_search_enabled", True), ("LLM_execution", True)):
            with self.subTest(field=field):
                self.setUp()
                self.rebind_policy_snapshot("old_pipeline", lambda old: old.update({field: value}))
                with self.assertRaises(IntegrationRefusal): self.read()

    def test_current_capability_thread_and_original_resource_guards_stay_first(self):
        before = len(self.db.reads)
        self.journal.capability = object()
        with self.assertRaises(IntegrationRefusal): self.read()
        self.assertEqual(before, len(self.db.reads))
        self.journal.capability = self.authority.capability
        failures = []
        def foreign():
            try: self.read()
            except IntegrationRefusal as error: failures.append(error.code)
        thread = threading.Thread(target=foreign); thread.start(); thread.join()
        self.assertEqual(failures, ["MATERIAL_PIPELINE_OWNER_MAIN_THREAD_REQUIRED"])
        self.assertEqual(before, len(self.db.reads))
        self.entry.owner.db = object()
        with self.assertRaises(IntegrationRefusal): self.read()
        self.assertEqual(before, len(self.db.reads))

    def test_grant_does_not_relax_optimization_saved_owner_binding(self):
        run_id = "explicit-fixture-old-optimization"
        self.db.rows[(self.journal._scope, RUN_KIND, run_id)] = canonical({
            "owner_binding": self.saved["owner_binding"], "input_sha256": self.saved["input_sha256"]})
        with self.assertRaisesRegex(IntegrationRefusal, "SAVED_OWNER_BINDING_CHANGED"):
            self.journal.read(run_id)

    def test_report_must_remain_nonscientific_even_with_rebound_record_pin(self):
        self.saved["diagnostic"]["scientific_ready"] = True
        self.replace_record()
        self.grant["record_sha256"] = hashlib.sha256(self.raw).hexdigest()
        self.grant["diagnostic_sha256"] = digest(self.saved["diagnostic"])
        self.saved["record_id"] = "mas-lifecycle-diagnostic:sha256:" + digest({
            "input_sha256": self.saved["input_sha256"], "diagnostic": self.saved["diagnostic"]})
        self.grant["record_id"] = self.saved["record_id"]
        self.replace_record()
        self.grant["record_sha256"] = hashlib.sha256(self.raw).hexdigest()
        with self.assertRaises(IntegrationRefusal): self.read()


if __name__ == "__main__":
    unittest.main()
