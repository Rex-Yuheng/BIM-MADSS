"""Early read-only pool keeper; the original application later lends it to import.

No project Store or writer is constructed here. Current normal Source custody
selects the fixed pipeline policy; pool configuration alone activates no gate.
"""
from contextlib import ExitStack
import copy
import importlib
import json
from pathlib import Path
import threading
from types import SimpleNamespace

from .batch_contract import document, need, sha
from .owner_lifetime import (BINDING, PROFILE, STATIC_RULE, OriginalNativePoolCustody,
                             GuardedPoolReader, _executing_pool_source, _fixed_native_ports)
from .original_custody import OriginalSourceCustodyFactory, UnavailableSourceCustodyFactory, _pin, _ref


class EarlyPoolLifetime:
    def __init__(self, *, profile, installation):
        from normal_entry_pool_bridge_r1 import (selected_runtime_build_view, installed_software_path,
                                                installation_instance_and_profile, protected_admission_replay)
        from material_pipeline_r1.resources import SharedResourceBroker
        self.profile, self.installation = copy.deepcopy(profile), copy.deepcopy(installation)
        self.current = installation_instance_and_profile
        self.protected = protected_admission_replay
        self.view = selected_runtime_build_view()
        self.thread, self.closed = threading.get_ident(), False
        self.resources, self.readers = ExitStack(), {}
        self.factory, self.activation, self.error = None, None, None
        self.configured = "shared_evidence_pool" in profile
        self.raw, self.held = {}, {}
        self.control_names = set()
        self.counters = {"source_eof_reads": 0, "source_bytes": 0, "source_scope_replays": 0,
                         "control_native_replays": 0}
        self.allowed_controls = set()
        self.root = Path(__file__).resolve().parents[2]
        for _ in Path(self.view.runtime_relative).parts:
            self.root = self.root.parent
        native = importlib.import_module("portable_transfer_native_r1")
        expected_native = self.view.runtime_ref("mas/portable_transfer_native_r1.py")
        need(Path(native.__file__).resolve() == installed_software_path(expected_native).resolve(),
             "SHARED_POOL_ORIGINAL_NATIVE_MODULE_ORIGIN_REQUIRED")
        self.native = native
        self.installed_path = installed_software_path
        selector_ref = self.view.runtime_ref("mas/material_pipeline_integration_r1/root_binding/expected_binding.json")
        try:
            self.broker = SharedResourceBroker()
            self.resources.callback(self.broker.close)
            selector = document(self.read(selector_ref))
            need(set(selector) == {"schema_version", "policy_ref", "root_source"}
                 and selector["schema_version"] == "mas-material-pipeline-expected-binding/1.0",
                 "SHARED_POOL_CURRENT_SOURCE_POLICY_SELECTOR_REQUIRED")
            # Root's scoped policy projection is not the complete software Git
            # tuple. The normal Source gate selects these exact software bytes;
            # original MaterialPipelineAdmission still verifies its projection.
            self.policy_ref = self.view.require_ref(selector["policy_ref"])
            self.policy = document(self.read(self.policy_ref))
            from production_owner_bridge_r1.core import ROOT_THREAD
            need(self.policy.get("schema_version") == "mas-material-pipeline-owner-policy/1.0"
                 and self.policy.get("issuer") == {"owner": "structure_control_plane", "role": "Root", "thread_id": ROOT_THREAD}
                 and self.policy.get("decision") == "accepted_exact_pipeline_original_store_use"
                 and self.policy.get("fixture_only") is False
                 and self.policy.get("current_binding") == json.loads(self.view.context_identity["current_binding"]),
                 "SHARED_POOL_CURRENT_QUALIFIED_OWNER_POLICY_REQUIRED")
            required = {self.view.runtime_ref("mas/shared_evidence_pool_r1/" + name)["relative_path"]
                        for name in ("__init__.py", "batch_contract.py", "shared_pool.py", "equivalence.py", "owner_lifetime.py",
                                     "original_custody.py", "bootstrap.py")}
            required |= {self.view.runtime_ref(name)["relative_path"] for name in
                         ("mas/portable_transfer_native_r1.py", "standalone_r1/standalone_core.py")}
            rows = [ref for ref in self.policy["source_files"] if ref["relative_path"] in required]
            need({ref["relative_path"] for ref in rows} == required, "SHARED_POOL_EXECUTING_SOURCE_COVERAGE_REQUIRED")
            for ref in rows:
                self.read(ref)
            self.sources = SimpleNamespace(raw=self.raw)
            self.authority = SimpleNamespace(policy=self.policy, sources=self.sources, root=self.root, policy_ref=self.policy_ref)
            proxy = SimpleNamespace(pipeline_authority=self.authority)
            _executing_pool_source(proxy)
            self.native, lock_type = _fixed_native_ports(proxy)
            selected = profile["shared_evidence_pool"]
            binding = self.policy.get("shared_evidence_pool")
            need(type(binding) is dict and set(binding) == {"schema_version", "pool_id", "config_ref", "native", ("record_collections" if "record_collections" in binding else "mode_ids"),
                 "allowed_batch_sources", "static_validation_rule"} and binding["schema_version"] == BINDING
                 and binding["static_validation_rule"] == STATIC_RULE, "SHARED_POOL_CURRENT_OWNER_BINDING_REQUIRED")
            need(type(selected) is dict and set(selected) == {"schema_version", "pool_id", "config_ref"}
                 and selected["schema_version"] == PROFILE and selected["pool_id"] == binding["pool_id"]
                 and selected["config_ref"] == binding["config_ref"], "SHARED_POOL_INSTALLER_PROFILE_AND_OWNER_BINDING_CONFLICT")
            self.binding = copy.deepcopy(binding)
            from .owner_lifetime import _batch_families
            _batch_families(binding, fixture=False)
            self.config_raw = self.read(binding["config_ref"])
            self.config = document(self.config_raw)
            capability = self.policy.get("user_data_package_import")
            if "record_collections" in binding:
                from .canonical_material_collection_r1 import validate_collection_binding
                validate_collection_binding(self.config, binding, capability)
            else:
                need(self.config["pool_id"] == binding["pool_id"] and type(binding["mode_ids"]) is list
                     and binding["mode_ids"] and len(set(binding["mode_ids"])) == len(binding["mode_ids"])
                     and set(binding["mode_ids"]) <= {"material_mode", "component_mode"}, "SHARED_POOL_EXACT_MODE_AND_POOL_ID_REQUIRED")
                need(type(capability) is dict and capability.get("enabled") is True
                     and set(binding["mode_ids"]) <= set(capability.get("mode_ids", [])), "SHARED_POOL_ORIGINAL_UPLOAD_CAPABILITY_REQUIRED")
            from .canonical_instance_binding_r1 import resolve_native_binding
            native_binding, self._canonical_instance_replay = resolve_native_binding(binding=binding, profile=selected, config=self.config,
                root=self.root, native=self.native, broker=self.broker, resources=self.resources, installation=installation)
            self.custody = OriginalNativePoolCustody(config=self.config, binding=native_binding, broker=self.broker,
                                                    native=self.native, lock_type=lock_type)
            self.resources.callback(self.custody.close)
            operand = self.policy.get("original_source_custody")
            if operand is not None:
                need(type(operand) is dict and set(operand) == {"schema_version", "routes", "software_qualification_ref", "native_binding_ref"},
                     "ORIGINAL_CARRIER_FACTORY_OWNER_OPERAND_REQUIRED")
                inputs = {key: copy.deepcopy(operand[key]) for key in ("schema_version", "routes")}
                for route in inputs["routes"]:
                    for ref in route.get("original_intake_admission_control_refs", []):
                        self.allowed_controls.add((ref["relative_path"], ref["bytes"], ref["sha256"]))
                profile_ref = installation["configuration_refs"]["deployment"]
                self.profile_ref = copy.deepcopy(profile_ref)
                need(document(self.read(profile_ref)) == profile, "ORIGINAL_CARRIER_PROFILE_SNAPSHOT_CHANGED")
                native_doc = document(self.read(operand["native_binding_ref"]))
                native_value = native_doc.get("native", native_doc.get("shared_evidence_pool", {}).get("native"))
                need(native_value == binding["native"], "ORIGINAL_CARRIER_SELECTED_NATIVE_BINDING_CHANGED")
                evidence = {"software_qualification_ref": copy.deepcopy(operand["software_qualification_ref"]),
                    "native_binding_ref": copy.deepcopy(operand["native_binding_ref"]),
                    "current_owner_policy_ref": copy.deepcopy(self.policy_ref), "profile_ref": copy.deepcopy(profile_ref),
                    "owner_scope": json.loads(self.view.context_identity["owner_scope"])}
                self.factory = OriginalSourceCustodyFactory(lifetime=self, source_read=self.read,
                    source_replay=self.source_replay, inputs=inputs, evidence=evidence)
                self.resources.callback(self.factory.close)
            self.replay("bootstrap")
        except BaseException:
            self.resources.close()
            self.closed = True
            raise

    def source_replay(self):
        need(not self.closed and threading.get_ident() == self.thread, "SHARED_POOL_EARLY_APPLICATION_CLOSED_OR_THREAD_CHANGED")
        with self.protected():
            current = self.current()
            need(current[0] == self.installation and current[1] == self.profile,
                 "SHARED_POOL_CURRENT_INSTALLATION_PROFILE_CHANGED")
            # The original normal Source scope owns software replay. Only the
            # additional exact intake controls need local per-use native replay.
            for name in self.control_names:
                self.held[name].replay(hash_bytes=False)
                self.counters["control_native_replays"] += 1
            self.counters["source_scope_replays"] += 1

    def read(self, ref):
        from normal_entry_pool_bridge_r1 import installed_software_path
        _ref(ref)
        key = (ref["relative_path"], ref["bytes"], ref["sha256"])
        name = ref["relative_path"]
        if name not in self.held:
            if key in self.allowed_controls:
                need(not Path(name).is_absolute() and ".." not in Path(name).parts and ":" not in name,
                     "ORIGINAL_CARRIER_NONTRAVERSING_CONTROL_REF_REQUIRED")
                path = self.root / name
                self.control_names.add(name)
            else:
                path = installed_software_path(ref)
            self.resources.enter_context(self.broker.file_lease())
            held = self.native.HeldFile(path, {"bytes": ref["bytes"], "sha256": ref["sha256"]}, create=False)
            self.resources.callback(held.close)
            self.held[name] = held
            self.raw[name] = _pin(held.read_metadata(ref["bytes"]), ref)
            self.counters["source_eof_reads"] += 1
            self.counters["source_bytes"] += ref["bytes"]
        self.held[name].replay(hash_bytes=False)
        return _pin(self.raw[name], ref)

    def replay(self, action, mode_id=None):
        self.source_replay()
        if getattr(self, "service", None) is not None:
            self.service._serial()
        if mode_id is not None:
            need("mode_ids" in self.binding and mode_id in self.binding["mode_ids"], "HISTORICAL_POOL_MODE_ROUTE_NOT_SELECTED")
        if self._canonical_instance_replay is not None:
            self._canonical_instance_replay()
        self.custody.replay()

    def reader(self, mode_id):
        self.replay("read_shared_evidence", mode_id)
        if mode_id not in self.readers:
            value = GuardedPoolReader(self, mode_id)
            self.resources.callback(value.close)
            self.readers[mode_id] = value
        return self.readers[mode_id]

    def activate(self):
        return self.factory.activate() if self.factory is not None else ExitStack()

    def attach(self, service):
        service._serial()
        need(service.shared_broker is self.broker and service.pipeline_authority.policy_ref == self.policy_ref
             and service.pipeline_authority.policy == self.policy, "SHARED_POOL_EARLY_AND_ORIGINAL_OWNER_BINDING_CONFLICT")
        self.replay("attach_original_importer")
        self.service = service

    def close(self):
        if not self.closed:
            try:
                try:
                    self.source_replay()
                    self.custody.replay()
                    for held in self.held.values():
                        held.replay(hash_bytes=False)
                finally:
                    self.resources.close()
            finally:
                self.closed = True


def prepare_original_pool_lifetime(*, profile, installation):
    if "shared_evidence_pool" not in profile:
        return None
    value = object.__new__(EarlyPoolLifetime)
    try:
        value.__init__(profile=profile, installation=installation)
        return value
    except (ValueError, OSError, RuntimeError, KeyError, TypeError, ImportError) as error:
        # An explicitly unavailable new route cannot disable valid legacy upload
        # startup or silently turn a selected1.1 gate into the old file route.
        from normal_entry_pool_bridge_r1 import protected_admission_replay, installation_instance_and_profile
        from explicit_source_pool_r1 import SourcePoolRefusal
        if isinstance(error, SourcePoolRefusal) or getattr(error, "native_close_failed", False):
            raise
        def guard():
            with protected_admission_replay():
                need(installation_instance_and_profile() == (installation, profile), "SHARED_POOL_CURRENT_INSTALLATION_PROFILE_CHANGED")
        routes = getattr(value, "policy", {}).get("original_source_custody", {}).get("routes", [])
        factory = UnavailableSourceCustodyFactory(routes=routes, guard=guard, reason=str(error))
        return SimpleNamespace(error=str(error), broker=None, factory=factory,
                               activate=factory.activate, close=factory.close)
