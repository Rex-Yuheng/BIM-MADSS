"""Fixed version-bound repeated-use admission and original-owner decisions.

No policy is shipped active. Installation must supply an independently accepted
Root clean-Source delivery at the fixed expected path. Every later native
capture/request is inspected by the genuine owner, not manually registered by
hash in Root and not qualified by an HTTP caller declaration.
"""
from contextlib import ExitStack
import copy
from pathlib import Path
import threading

from eco_service_owner_r7.authority import Authority, ROOT_THREAD
from eco_service_intake_candidate.file_custody import HeldFiles, relative
from .inputs import WORKSPACE, PREFIX, NO_EFFECTS, canonical, document, pin, need, _fixture_markers
from .archive import _Archive, DATA_PREFIXES

EXPECTED = PREFIX + "mas/new_model_execution_candidate_r1/root_binding/current_design_owner_use_expected_binding.json"
ISSUER = {"owner": "structure_control_plane", "role": "Root", "thread_id": ROOT_THREAD}


def _compatibility_record(request, policy):
    """Existing validator grammar; separate machine receipt states its origin."""
    token = pin(canonical(request))["sha256"]
    return {"schema_version": "mas-unified-env-local-assessment-acceptance/1.1-source-candidate",
        "acceptance_id": "MAS_PARAMETERIZED_CURRENT_DESIGN_" + token, "decision": "accepted",
        **{key: copy.deepcopy(policy[key]) for key in ("current_binding", "ordinary_entry_package", "original_store")},
        "request_sha256": token, **{key: copy.deepcopy(request[key]) for key in (
            "method_binding", "source_manifest_sha256", "object_terminal_coverage")},
        "owner_acceptance_refs": [{key: row[key] for key in ("record_id", "bytes", "sha256")}
                                  for row in request["evidence_bindings"]],
        "retained_input_refs": [
            {"role": "original_input", "record_id": "original_input", "sha256": request["original_input_sha256"],
             "bytes": policy["_current_sizes"]["original_input"]},
            {"role": "supplement", "record_id": "supplement", "sha256": request["supplement_sha256"],
             "bytes": policy["_current_sizes"]["supplement"]}, *copy.deepcopy(request["evidence_bindings"])],
        "claim_scope": {"assessment_grain": "per_instance_wall_material_aggregate", "whole_wall_sum": False,
            "area_normalization": False, "ranking": False, "quantity_and_identity_pointers_reviewed": True,
            "supplement_new_use_reviewed": True}}


class ParameterizedNewModelAdmission:
    def __init__(self):
        self.stack, self.held, self.raw = ExitStack(), [], {}
        self.authority = self.common_read = self.archive = None
        self.expected = self.delivery = self.policy = self.catalog = None
        self.thread = threading.get_ident()
        self._selected = {}
        self.input_refs = {}

    def read(self, ref):
        from .admission import _ref
        ref = _ref(ref)
        name = ref["relative_path"]
        if name not in self.raw:
            # Only inputs named by the validated owning policy use the original
            # business reader. Code and authority metadata keep artifact routing.
            if self.input_refs.get(name) == ref:
                path = WORKSPACE / relative(name)
                held = self.stack.enter_context(HeldFiles(path.parent, [path.name]))
                raw = held.raw[path.name]
            else:
                held = self.stack.enter_context(HeldFiles(WORKSPACE, [name]))
                raw = held.raw[name]
            self.held.append(held)
            self.raw[name] = raw
        raw = self.raw[name]
        need(pin(raw) == {key: ref[key] for key in ("bytes", "sha256")}, "PARAMETERIZED_POLICY_RETAINED_PIN_DRIFT:" + name)
        return raw

    def load(self):
        from .admission import CURRENT_RUNTIME_BINDING, ROUTE, load_common_base_read_binding
        need(self.policy is None, "CURRENT_DESIGN_ADMISSION_ALREADY_LOADED")
        need((WORKSPACE / EXPECTED).is_file(), "CURRENT_DESIGN_PARAMETERIZED_OWNER_USE_NOT_BOUND")
        held = self.stack.enter_context(HeldFiles(WORKSPACE, [EXPECTED]))
        self.held.append(held)
        self.expected = document(held.raw[EXPECTED])
        need(set(self.expected) == {"schema_version", "status", "root_commit", "root_tree", "delivery_ref"}
             and self.expected["schema_version"] == "mas-accepted-parameterized-root-delivery/0.1-source"
             and self.expected["status"] == "accepted_independent_native_source", "PARAMETERIZED_NATIVE_INTAKE_REQUIRED")
        self.delivery = document(self.read(self.expected["delivery_ref"]))
        need(self.delivery.get("schema_version") == "structure-mas-parameterized-current-design-delivery/1.0"
             and self.delivery.get("issuer") == ISSUER and self.delivery.get("current_binding") == CURRENT_RUNTIME_BINDING,
             "PARAMETERIZED_ORIGINAL_ROOT_DELIVERY_REQUIRED")
        root_source = self.delivery["root_source"]
        need(root_source["commit"] == self.expected["root_commit"] and root_source["tree"] == self.expected["root_tree"],
             "PARAMETERIZED_ACCEPTED_ROOT_COMMIT_TREE_JOIN")
        # Reuse genuine R5 custody and its exact clean-Git projection verifier.
        # A schema/issuer/current flag by itself cannot qualify this capability.
        self.authority = Authority().load()
        self.authority._projection(root_source)
        source_pins = {(row["installed_relative_to_workspace"], row["bytes"], row["sha256"])
                       for row in root_source["members"]}
        for key in ("policy_ref", "nonrevocation_ref", "runtime_vector_ref", "continuity_ref", "boundary_supplement_ref"):
            ref = self.delivery[key]
            need((ref["relative_path"], ref["bytes"], ref["sha256"]) in source_pins,
                 "PARAMETERIZED_AUTHORITY_NOT_IN_ACCEPTED_CLEAN_SOURCE:" + key)
            self.read(ref)
        self.policy = document(self.read(self.delivery["policy_ref"]))
        _fixture_markers(self.policy)
        need(self.policy.get("schema_version") == "structure-mas-parameterized-current-design-policy/1.0"
             and self.policy.get("issuer") == ISSUER and self.policy.get("decision") == "accepted_bounded_repeat_use"
             and self.policy.get("current_binding") == CURRENT_RUNTIME_BINDING and self.policy.get("route") == ROUTE
             and self.policy.get("archive_prefixes") == DATA_PREFIXES,
             "PARAMETERIZED_ACTIVE_BOUNDED_OWNER_POLICY_REQUIRED")
        self.catalog = self.policy  # Same original validator's package/Store DTO.
        nonrevocation = document(self.read(self.delivery["nonrevocation_ref"]))
        need(nonrevocation.get("schema_version") == "structure-mas-parameterized-current-design-nonrevocation/1.0"
             and nonrevocation.get("issuer") == ISSUER and nonrevocation.get("status") == "active_nonrevoked"
             and nonrevocation.get("policy_ref") == self.delivery["policy_ref"]
             and nonrevocation.get("current_binding") == CURRENT_RUNTIME_BINDING, "PARAMETERIZED_CURRENT_NONREVOCATION_REQUIRED")
        vector = document(self.read(self.delivery["runtime_vector_ref"]))
        need(vector.get("fixture_only") is False and type(vector.get("files")) is list and vector["files"],
             "PARAMETERIZED_FINITE_RUNTIME_SOURCE_REQUIRED")
        for ref in vector["files"]:
            self.read(ref)
        required = {PREFIX + "mas/new_model_execution_candidate_r1/" + key for key in
                    ("policy.py", "archive.py", "guard.py", "inputs.py", "owning_integration.py", "coordinator.py", "runner.py")}
        need(required.issubset({ref["relative_path"] for ref in vector["files"]}), "PARAMETERIZED_EXECUTABLE_VECTOR_INCOMPLETE")
        from .common_source import MEMBERS
        need(self.policy["allowed_member_record_ids"] == list(MEMBERS) and self.policy["study_period_years"] == 50,
             "PARAMETERIZED_FINITE_SOURCE_OR_METHOD_BOUNDARY")
        from env_candidate_execution_seam.owner_source_successor_r2.adapter import request_preparation as original_requests
        from .inputs import _read
        project = document(_read(original_requests.SCOPE_PIN))["local_project_scope"]
        need(self.policy["original_store"] == project and self.policy["method_binding"] == {
            **{key: document(_read(original_requests.METHOD_PIN))[key] for key in ("method_id", "method_version", "method_sha256")},
            "acceptance_record_sha256": original_requests.METHOD_PIN["sha256"]}, "PARAMETERIZED_ORIGINAL_STORE_OR_METHOD_CHANGED")
        continuity = document(self.read(self.delivery["continuity_ref"]))
        need(continuity.get("issuer") == ISSUER and continuity.get("decision") == "accepted_same_original_project_scope"
             and continuity.get("original_store") == project, "NEW_NATIVE_LOGICAL_SCOPE_NOT_ACCEPTED")
        for ref in self.policy["capture_source_refs"]:
            self.read(ref)
        for ref in [*self.policy["scientific_source_refs"],
                    self.policy["project_context_ref"], continuity["first_import_storage_ref"]]:
            from .admission import _ref
            ref = _ref(ref)
            self.input_refs[ref["relative_path"]] = ref
            self.read(ref)
        self.common_read = load_common_base_read_binding()
        need(self.policy["common_base_binding"] == self.common_read.receipt()["base_binding"], "PARAMETERIZED_COMMON_BASE_BINDING_CHANGED")
        self.archive = _Archive(WORKSPACE)
        self.replay()
        return self

    def replay(self):
        need(self.policy is not None and self.authority is not None and self.common_read is not None,
             "CURRENT_DESIGN_PARAMETERIZED_OWNER_USE_NOT_BOUND")
        self.authority.replay()
        self.common_read.replay()
        for held in self.held:
            held.replay()
        if self.archive is not None:
            self.archive.replay()

    def augment_source_inputs(self, prepared, blobs):
        """Fixed MAS-owned original method/source-use attachments, never prices."""
        self.replay()
        refs = [self.delivery["policy_ref"], self.delivery["boundary_supplement_ref"], *self.policy["scientific_source_refs"]]
        origins = document(self.read(self.delivery["boundary_supplement_ref"]))["static_source_uses"]
        for candidate in prepared["candidates"]:
            if candidate["member_record_id"] in origins:
                candidate["static_source_identity"] = copy.deepcopy(origins[candidate["member_record_id"]]["source_identity"])
            for ref in refs:
                raw = self.read(ref)
                name = "owner_static:" + ref["sha256"]
                candidate["common_member_pins"][name] = copy.deepcopy(ref)
                blobs[ref["sha256"]] = raw
        # The preparation hash includes all actual attachments, not a later
        # common-base label attached to a previously executed old request.
        prepared.pop("preparation_sha256", None)
        prepared["preparation_sha256"] = pin(canonical(prepared))["sha256"]
        return prepared, blobs

    def assert_preparation(self, prepared, requests):
        self.replay()
        need(prepared.get("fixture_only") is False and requests.get("fixture_only") is False, "CURRENT_DESIGN_FIXTURE_PROMOTION_FORBIDDEN")
        need(prepared["owner_scope"] == self.policy["original_store"]["scope"]
             and prepared["base_binding"] == self.policy["common_base_binding"]
             and {key: prepared["project_context_pin"][key] for key in ("relative_path", "bytes", "sha256")} == self.policy["project_context_ref"],
             "CURRENT_DESIGN_FIXED_SCOPE_BASE_OR_CONTEXT_CHANGED")
        continuity = document(self.read(self.delivery["continuity_ref"]))
        actual = prepared["native_binding"]
        association = continuity["native_association"]
        normalize = lambda value: str(value).replace("\\", "/").casefold()
        need(normalize(actual["document"]["path"]) == normalize(association["document_path"])
             and actual["document"]["unique_id"] == association["project_information_unique_id"]
             and actual["wall"]["unique_id"] == association["wall_unique_id"], "CURRENT_DESIGN_NATIVE_SCOPE_ASSOCIATION_CHANGED")
        need(requests["preparation_sha256"] == prepared["preparation_sha256"] and
             [row["member_record_id"] for row in requests["requests"]] == self.policy["allowed_member_record_ids"],
             "CURRENT_DESIGN_EXACT_REQUEST_SET_REQUIRED")
        for candidate in prepared["candidates"]:
            rule = self.policy["source_use_rules"][candidate["member_record_id"]]
            need(candidate["source_ref"] == rule["source_ref"] and candidate["context"]["study_period_years"] == 50
                 and candidate["source_conditions"] == rule["retained_conditions"]
                 and candidate["input_object"]["replacement_schedule"]["service_life"] == rule["service_life"],
                 "CURRENT_DESIGN_SOURCE_FUNCTIONAL_OR_RSL_USE_CHANGED:" + candidate["member_record_id"])
        return True

    def admit_preparation(self, *, entry, normal_loader, prepared, requests, capture_raw):
        """Private original-owner call before claim; no scientific evaluator."""
        from env_candidate_execution_seam.owner_source_successor_r2.adapter import api as original_api
        from .inputs import prepare_current_design_source
        from .requests import prepare_owner_requests_source
        original_api._borrow_original_entry(entry, normal_loader)
        need(threading.get_ident() == self.thread, "CURRENT_DESIGN_ORIGINAL_OWNER_THREAD_REQUIRED")
        self.assert_preparation(prepared, requests)
        need(pin(capture_raw) == prepared["capture_pin"], "CURRENT_DESIGN_CAPTURE_RAW_JOIN")
        capture = document(capture_raw)
        for ref in self.policy["capture_source_refs"]:
            need(any({key: item.get(key) for key in ("bytes", "sha256")} == {key: ref[key] for key in ("bytes", "sha256")}
                 for item in capture["source_refs"]), "CURRENT_DESIGN_COLLECTOR_SOURCE_NOT_BOUND")
        # Independent owning reconstruction uses the fixed common provider,
        # actual capture and exact native quantities, not caller-prepared DTOs.
        repeated, blobs = prepare_current_design_source(capture_raw=capture_raw)
        repeated, blobs = self.augment_source_inputs(repeated, blobs)
        repeated_requests = prepare_owner_requests_source(repeated, blobs)
        need(repeated == prepared and repeated_requests == requests, "CURRENT_DESIGN_INDEPENDENT_OWNER_INPUT_REPLAY")
        with entry.mutex:
            entry._same_original_store()
            for row in repeated_requests["requests"]:
                if row["Source62_preparation_passed"] is not True:
                    continue  # A local source/use gap does not reject others.
                from .owning_integration import inspect_parameterized_source_use
                facts = inspect_parameterized_source_use(normal_loader=normal_loader, admission=self, row=row)
                inputs = row["scientific_inputs"]
                record = self._record(inputs)
                decision = {"schema_version": "mas-parameterized-current-design-owner-decision/0.1-source",
                    "decision": "accepted_exact_request_under_registered_policy", "decision_kind": "machine_owner_applicability_inspection",
                    "human_signature_created": False, "Root_signature_created": False, "fixture_only": False,
                    "policy_ref": self.delivery["policy_ref"], "capture_pin": prepared["capture_pin"],
                    "snapshot_id": prepared["snapshot_id"], "preparation_sha256": prepared["preparation_sha256"],
                    "request_sha256": row["request_sha256"], "original_store": copy.deepcopy(entry.project),
                    "common_base_binding": prepared["base_binding"], "source_use_inspection": facts,
                    "five_fields": {key: pin(inputs[key]) for key in ("request_raw", "original_input_raw", "supplement_raw")},
                    "ordered_retained_input_refs": record["retained_input_refs"]}
                for raw in (capture_raw, canonical(prepared), inputs["request_raw"], inputs["original_input_raw"], inputs["supplement_raw"],
                            *(raw for _, raw in inputs["evidence_items"]), canonical(record), canonical(decision)):
                    self.archive.put(raw)
                self._selected[row["request_sha256"]] = (record, self.archive.put(canonical(decision)))
            self.replay()

    def _record(self, inputs):
        policy = {**self.policy, "_current_sizes": {"original_input": len(inputs["original_input_raw"]), "supplement": len(inputs["supplement_raw"])}}
        request = document(inputs["request_raw"])
        need(inputs["request_raw"] == canonical(request), "CURRENT_DESIGN_CANONICAL_REQUEST_REQUIRED")
        return _compatibility_record(request, policy)

    def restore(self, request_raw):
        self.replay()
        self.archive.read({"relative_path": DATA_PREFIXES["objects"] + pin(request_raw)["sha256"] + ".json", **pin(request_raw)})
        request = document(request_raw)
        def by_hash(token, length=None):
            name = DATA_PREFIXES["objects"] + token + ".json"
            if length is None:
                path = WORKSPACE / relative(name)
                with HeldFiles(path.parent, [path.name]) as held:
                    raw = held.raw[path.name]
                    need(pin(raw)["sha256"] == token, "RESTART_RAW_HASH_DRIFT")
                    length = len(raw)
            return self.archive.read({"relative_path": name, "bytes": length, "sha256": token})
        return {"request_raw": request_raw, "original_input_raw": by_hash(request["original_input_sha256"]),
            "supplement_raw": by_hash(request["supplement_sha256"]),
            "evidence_items": tuple((ref["record_id"], by_hash(ref["sha256"], ref["bytes"])) for ref in request["evidence_bindings"]),
            "item_roles": tuple((ref["record_id"], ref["role"]) for ref in request["evidence_bindings"])}

    def selection(self, request_raw):
        inputs = self.restore(request_raw)
        record = self._record(inputs)
        raw = canonical(record)
        ref = {"relative_path": DATA_PREFIXES["objects"] + pin(raw)["sha256"] + ".json", **pin(raw)}
        self.archive.read(ref)  # Missing prior independent owner decision fails.
        return {"owner_selected_acceptance_ref": ref, "record": record,
            "request_ref": {"relative_path": DATA_PREFIXES["objects"] + pin(request_raw)["sha256"] + ".json", **pin(request_raw)}}

    def retained(self, ref):
        return self.archive.read({"relative_path": DATA_PREFIXES["objects"] + ref["sha256"] + ".json",
                                  **{key: ref[key] for key in ("bytes", "sha256")}})

    def receipt(self):
        self.replay()
        return {"status": "accepted_bounded_repeat_use", "policy_id": self.policy["policy_id"],
            "policy_ref": copy.deepcopy(self.delivery["policy_ref"]), "nonrevocation_ref": copy.deepcopy(self.delivery["nonrevocation_ref"]),
            "runtime_vector_ref": copy.deepcopy(self.delivery["runtime_vector_ref"]), "archive_prefixes": DATA_PREFIXES,
            "ordinary_archive_file_writes": self.archive.writes, "Root_per_capture_registration_required": False,
            "effects": dict(NO_EFFECTS)}

    def close(self):
        if self.archive is not None:
            self.archive.close()
        self.stack.close()
        if self.common_read is not None:
            self.common_read.close()
        if self.authority is not None:
            self.authority.close()
