"""Only synthetic wire/native mechanisms; no genuine admission or Store fixture.

The positive dictionaries are unissued test records. They never construct the
production ports; the real factory must reject all callback/Owner substitutes.
All temporary files are intentionally retained after the tests.
"""
import copy
import hashlib
from pathlib import Path
import os
from types import SimpleNamespace
import tempfile
import unittest
import uuid
from unittest.mock import patch

from material_pipeline_r1.contracts import FileRef
from material_pipeline_r1.contracts_v3 import ProvenancePin, Selector, ValueOrigin
from material_pipeline_r1.custody import NativeOrigin, fingerprint, native_path
from material_pipeline_r1.resources import SharedResourceBroker
from material_pipeline_r1.intake_contracts_v3 import CurrentRoleBinding, PayloadCopyGrant
from . import grain_intake_ports_v3 as ports

FIXTURE_ROOTS = []


def ref(name, raw=b"unissued test bytes"):
    return FileRef.from_bytes(name, raw)


def row():
    return {"schema_version": "mas-original-grain-intake-owner-binding/3.0",
        "purpose": "static_transport_only", "fixture_only": False, "scientific_execution": False,
        "owner_scope": {"mode_id": "material_mode", "path_id": "Path_A", "case_id": "fixture-case"},
        "component_instance_id": "fixture-instance", "selection_ref": ref("selection.json").record(),
        "original_command_ref": ref("command.json").record(),
        "original_store_port": {"module": "material_pipeline_integration_r1.intake_operations",
            "symbol": "OriginalStoreMaterialIntakeOperations", "source_ref": ref("port.py").record()},
        "identity": {"schema_version": "mas-generic-material-intake-command/3.0",
            "profile": ports.AUTHORITY_VERSION, "mode_id": "material_mode", "request_id": "fixture-request",
            "command_sha256": hashlib.sha256(b"UNISSUED MACHINE BYTES").hexdigest()}}


def binding():
    return SimpleNamespace(binding_ref=ref("binding.json"), collection_id="fixture-collection",
        allowed_actions=("read", "intake", "recover"), maximum_promotions=1)


def current_binding():
    return {"generation": 1, "state_id": "fixture-state-only"}


def registry():
    principals = [("construction_options_library", "col_fixture", "domain_control", "fixture-col-actor"),
                  ("multi_agent_system", "mas_fixture", "domain_control", "fixture-mas-actor"),
                  ("structure_control_plane", "root_fixture", "root_control", "fixture-root-actor")]
    return {"source_state_id": "fixture-state-only", "payload": {
        "sessions": [{"workspace_id": workspace, "session_id": session, "role": role,
            "task_id": actor, "status": "current"} for workspace, session, role, actor in principals],
        "owner_bindings": {"canonical_workspaces": [{"workspace_id": workspace,
            "canonical_writer_thread_id": actor, "workspace_kind": "canonical"}
            for workspace, _, _, actor in principals]}}}


def role_and_record(role_id):
    role = CurrentRoleBinding(role_id, "UNISSUED TEST DUTY " + role_id, ref("credentials/" + role_id + ".json"))
    index = 0 if role_id.startswith("construction_") else 1 if role_id.startswith("mas_") else 2
    session = registry()["payload"]["sessions"][index]
    snapshot = ref("registry_snapshot.json")
    record = {"schema_version": "mas-material-grain-task-credential/3.0",
        "issuer": {"owner": "structure_control_plane", "role": "Root", "thread_id": "fixture-root-actor"},
        "task_id": ports.TASK_ID, "role_id": role_id, "responsibility": role.responsibility,
        "purpose": "static_transport_only", "mode_id": "material_mode", "current_binding": current_binding(),
        "source_state_id": "fixture-state-only", "actor": {"thread_id": session["task_id"],
            "session_id": session["session_id"], "session_role": session["role"], "workspace_id": session["workspace_id"]},
        "registry_snapshot_ref": snapshot.record(),
        "registry_original_ref": {"path": "opaque original registry locator not opened", "bytes": snapshot.bytes, "sha256": snapshot.sha256},
        "registry_session_pointer": "/payload/sessions/" + str(index),
        "registry_workspace_owner_pointer": "/payload/owner_bindings/canonical_workspaces/" + str(index),
        "scope": {"owner_scope": row()["owner_scope"], "component_instance_id": "fixture-instance",
            "binding_ref": binding().binding_ref.record(), "collection_id": "fixture-collection",
            "command_sha256": row()["identity"]["command_sha256"],
            "allowed_actions": ["read", "intake", "recover"], "maximum_promotions": 1},
        "owner_evidence_refs": [ref("owner_evidence.json").record()], "fixture_only": False,
        "scientific_execution": False, "runtime_scientific_admission_created": False}
    return role, record


class CredentialAndScopeTests(unittest.TestCase):
    def verify(self, role, record, snapshot=None):
        return ports._credential(record, role, registry() if snapshot is None else snapshot,
                                 row(), binding(), current_binding(), "fixture-root-actor")

    def test_credential_registry_stale_pair_and_invalid_current_state_are_refused(self):
        role, record = role_and_record("mas_original_store_operator")
        stale_registry = registry()
        record["source_state_id"] = stale_registry["source_state_id"] = "same-stale-state"
        with self.subTest(shape="stale_pair_current_binding_unchanged"):
            with self.assertRaisesRegex(ValueError, "GRAIN_ROLE_REGISTRY_STATE_CHANGED"):
                self.verify(role, record, stale_registry)
        for invalid in (None, "fixture-binding-only", {}, {"state_id": None}, {"state_id": ""}, {"state_id": 1}):
            with self.subTest(invalid_current_binding=invalid):
                role, record = role_and_record("mas_original_store_operator")
                record["current_binding"] = invalid
                with self.assertRaisesRegex(ValueError, "GRAIN_CURRENT_BINDING_STATE_REQUIRED"):
                    ports._credential(record, role, registry(), row(), binding(), invalid, "fixture-root-actor")

    def test_five_duties_allow_three_principals_not_five_fake_reviewers(self):
        roles, actors = [], set()
        for role_id in ports.ROLE_DOMAINS:
            role, record = role_and_record(role_id)
            self.assertEqual(self.verify(role, record), (ref("owner_evidence.json"),))
            roles.append(role)
            actors.add(record["actor"]["thread_id"])
        ports._role_set(roles)
        self.assertEqual(len(actors), 3)

    def test_each_current_task_scope_mode_and_flags_is_required(self):
        role, original = role_and_record("mas_original_store_operator")
        changes = [("current_binding", "old"), ("task_id", "other"), ("mode_id", "component_mode"),
                   ("purpose", "science"), ("fixture_only", True), ("scientific_execution", True),
                   ("runtime_scientific_admission_created", True), ("responsibility", "other"),
                   ("source_state_id", "stale"), ("owner_evidence_refs", []),
                   ("scope", {**original["scope"], "maximum_promotions": 0}),
                   ("scope", {**original["scope"], "command_sha256": "f" * 64})]
        for key, value in changes:
            with self.subTest(field=key):
                record = copy.deepcopy(original)
                record[key] = value
                with self.assertRaises(ValueError):
                    self.verify(role, record)

    def test_actual_registry_actor_owner_pointers_are_checked(self):
        role, original = role_and_record("construction_transport_acceptor")
        for key, value in [("thread_id", "fake"), ("session_id", "other"),
                           ("session_role", "root_control"), ("workspace_id", "multi_agent_system")]:
            with self.subTest(actor_field=key):
                record = copy.deepcopy(original)
                record["actor"][key] = value
                with self.assertRaises(ValueError):
                    self.verify(role, record)
        for field in ("registry_session_pointer", "registry_workspace_owner_pointer"):
            record = copy.deepcopy(original)
            record[field] = "/payload/sessions/0" if "owner" in field else "/payload/sessions/1"
            with self.subTest(pointer=field), self.assertRaises(ValueError):
                self.verify(role, record)
        changed = registry()
        changed["payload"]["sessions"][0]["status"] = "retired"
        with self.assertRaises(ValueError):
            self.verify(role, original, changed)
        changed = registry()
        changed["payload"]["owner_bindings"]["canonical_workspaces"][0]["canonical_writer_thread_id"] = "fake"
        with self.assertRaises(ValueError):
            self.verify(role, original, changed)

    def test_missing_or_duplicate_duty_credential_is_not_len_only(self):
        roles = [role_and_record(role_id)[0] for role_id in ports.ROLE_DOMAINS]
        with self.assertRaises(ValueError):
            ports._role_set(roles[:-1])
        changed = roles[:]
        changed[-1] = CurrentRoleBinding(changed[-1].role_id, changed[-1].responsibility, changed[0].ref)
        with self.assertRaises(ValueError):
            ports._role_set(changed)
        with self.assertRaises(ValueError):
            ports._role_set(roles[:-1] + [roles[0]])

    def test_new_runtime_gate_is_independent_from_legacy_formal_flag(self):
        policy = {"formal_search_enabled": False, "LLM_execution": False,
                  "formal_optimization_and_v3_intake_permission": False, "accepted_material_intakes": [row()]}
        with self.assertRaisesRegex(ValueError, "MATERIAL_GRAIN_INTAKE_RUNTIME_NOT_BOUND"):
            ports._row(policy, "fixture-request", row()["owner_scope"])
        policy["material_grain_intake_runtime_enabled"] = True
        self.assertEqual(ports._row(policy, "fixture-request", row()["owner_scope"]), row())
        policy["formal_search_enabled"] = True
        with self.assertRaises(ValueError):
            ports._row(policy, "fixture-request", row()["owner_scope"])

    def test_incomplete_v2_duplicate_and_wrong_owner_rows_are_typed(self):
        policy = {"material_grain_intake_runtime_enabled": True, "formal_search_enabled": False,
                  "LLM_execution": False, "accepted_material_intakes": [row()]}
        for rows in (None, [], [row(), row()], [{**row(), "schema_version": "v2"}],
                     [{key: value for key, value in row().items() if key != "selection_ref"}],
                     [{**row(), "owner_scope": {"mode_id": "component_mode"}}]):
            with self.subTest(rows=rows), self.assertRaises(ValueError):
                ports._row({**policy, "accepted_material_intakes": rows}, "fixture-request", row()["owner_scope"])

    def test_callbacks_or_fixture_owners_cannot_construct_production_ports(self):
        fake = SimpleNamespace(fixture_only=False, assert_current=lambda *_: True)
        for cls in (ports.RootGrainIntakeAuthority, ports.RootGrainTransportValidator):
            with self.subTest(port=cls.__name__), self.assertRaisesRegex(ValueError, "GRAIN_GENUINE_FACTORY_REQUIRED"):
                cls(fake)
        with patch.object(ports._RootCopies, "read", side_effect=AssertionError("MUST_NOT_READ")):
            with self.assertRaisesRegex(ValueError, "GRAIN_GENUINE_EXISTING_OWNER_JOURNAL_CAS_BROKER_REQUIRED"):
                ports.create_root_grain_intake_ports(original_owner=fake, journal=fake, operation_port=fake,
                    shared_broker=fake, request_id="fixture-request")


class NativeCopyMechanismTests(unittest.TestCase):
    def setUp(self):
        fixture_parent = os.environ.get("MAS_GRAIN_TEST_FIXTURE_PARENT")
        if fixture_parent:
            self.root = native_path(Path(fixture_parent) / ("mas_material_pipeline_fixture_" + uuid.uuid4().hex))
            self.root.mkdir()
        else:
            self.root = native_path(tempfile.mkdtemp(prefix="mas_material_pipeline_fixture_"))
        FIXTURE_ROOTS.append(str(self.root))
        self.broker = SharedResourceBroker()

    def tearDown(self):
        self.broker.close()

    def source(self, relative="received/source.json", raw=b"original fixture bytes"):
        path = self.root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("xb") as stream:
            stream.write(raw)
        return path, ref("producer/source.json", raw)

    def test_root_copy_exact_path_required_equal_hash_not_a_resolver(self):
        path, logical = self.source()
        good = ref("received/source.json", path.read_bytes())
        projection = {"members": [{"installed_relative_to_workspace": good.path,
                                   "bytes": good.bytes, "sha256": good.sha256}]}
        held = ports._HeldBytes(self.broker)
        try:
            copies = ports._RootCopies(self.root, projection, held)
            self.assertEqual(copies.read(good), path.read_bytes())
            with self.assertRaisesRegex(ValueError, "GRAIN_ROOT_COPY_REF_NOT_EXACTLY_BOUND"):
                copies.read(logical)
        finally:
            held.close()
        self.assertEqual(self.broker.snapshot()["used"]["file_leases"], 0)
        self.assertEqual(self.broker.snapshot()["used"]["raw_cache_bytes"], 0)

    def test_retained_copy_replays_hash_even_with_same_size_and_mtime(self):
        path, _ = self.source(raw=b"AAAA")
        logical = ref("received/source.json", b"AAAA")
        held = ports._HeldBytes(self.broker)
        try:
            held.read(NativeOrigin("Root-test-copy", logical, path))
            before = path.stat()
            with path.open("wb") as stream:
                stream.write(b"BBBB")
            os.utime(path, ns=(before.st_atime_ns, before.st_mtime_ns))
            with self.assertRaises(ValueError):
                held.replay()
        finally:
            held.close()
        self.assertEqual(held.metrics["opens"], held.metrics["closes"])
        self.assertTrue(held.closed)

    def test_receiver_native_identity_and_explicit_copy_vector_not_producer(self):
        path, logical = self.source()
        origin = NativeOrigin("original-namespace", logical, path, fingerprint(path.stat()))
        origins = {(origin.namespace, origin.ref): origin}
        vector = {"members": [{"installed_relative_to_workspace": "received/source.json",
                               "bytes": logical.bytes, "sha256": logical.sha256}]}
        ports._receiver_origins(origins, self.root, vector)
        with self.assertRaisesRegex(ValueError, "GRAIN_EXPLICIT_RECEIVER_COPY_VECTOR_BINDING_REQUIRED"):
            ports._receiver_origins(origins, self.root, {"members": [{**vector["members"][0],
                "installed_relative_to_workspace": "different/receiver.json"}]})
        outside = NativeOrigin(origin.namespace, logical, self.root.parent / "not_received.json", origin.expected_identity)
        with self.assertRaisesRegex(ValueError, "GRAIN_RECEIVER_MUST_BE_INSIDE_CANONICAL_MAS_ROOT"):
            ports._receiver_origins({(outside.namespace, outside.ref): outside}, self.root, vector)

    def test_missing_native_or_wholefile_copy_grant_is_typed(self):
        path, logical = self.source()
        native = NativeOrigin("ns", logical, path, fingerprint(path.stat()))
        value = ValueOrigin("ns", Selector(logical, "/original_field"), ProvenancePin("opaque", 1, "a" * 64))
        grant = PayloadCopyGrant("ns", logical, ref("files/original.json", path.read_bytes()))
        selection = SimpleNamespace(origins=(native,), payload_copy_grants=(grant,), allowed_value_origins=(value,))
        manifest = {"files": [grant.record()], "allowed_value_origins": [{"namespace": "ns",
            "selector": {"file": logical.record(), "json_pointer": "/original_field"},
            "origin_binding_ref": {"path": "opaque", "bytes": 1, "sha256": "a" * 64}}]}
        self.assertEqual(ports._check_origin_graph(selection, manifest), {("ns", logical): native})
        for changed in (SimpleNamespace(origins=(), payload_copy_grants=(grant,), allowed_value_origins=(value,)),
                        SimpleNamespace(origins=(native,), payload_copy_grants=(), allowed_value_origins=(value,)),
                        SimpleNamespace(origins=(NativeOrigin("ns", logical, path),), payload_copy_grants=(grant,), allowed_value_origins=(value,))):
            with self.subTest(selection=changed), self.assertRaises(ValueError):
                ports._check_origin_graph(changed, manifest)

    def test_closed_target_checks_only_declared_parents_and_rejects_extra(self):
        target = self.root / "target"
        (target / "files").mkdir(parents=True)
        with (target / "custody_proof.json").open("xb") as stream:
            stream.write(b"unissued fixture proof")
        with (target / "files/a.json").open("xb") as stream:
            stream.write(b"a")
        files = (ref("files/a.json", b"a"),)
        ports._closed_target(target, files)
        with (target / "files/unlisted.json").open("xb") as stream:
            stream.write(b"extra")
        with self.assertRaisesRegex(ValueError, "GRAIN_UNDECLARED_TARGET_FILE"):
            ports._closed_target(target, files)


if __name__ == "__main__":
    unittest.main()
