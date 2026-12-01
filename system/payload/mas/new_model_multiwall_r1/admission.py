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
from .capture_source_binding import _load_capture_source_binding, _assert_current_capture_sources
from path_b_start_freeze_r1.inputs import retained_project_context_refs, validate_prepared_project_context

EXPECTED = PREFIX + "mas/new_model_multiwall_r1/root_binding/current_design_owner_use_expected_binding.json"
ROUTE = {"module": "new_model_multiwall_r1.coordinator",
    "start_export": "start_current_design_on_original_entry", "producer_export": "produce_unified_env_owner_result_v1",
    "owning_inspector": "inspect_current_design_owner_acceptance"}
ISSUER = {"owner": "structure_control_plane", "role": "Root", "thread_id": ROOT_THREAD}


def _compatibility_record(request, policy, project):
    """Existing validator grammar; separate machine receipt states its origin."""
    token = pin(canonical(request))["sha256"]
    return {"schema_version": "mas-unified-env-local-assessment-acceptance/1.1-source-candidate",
        "acceptance_id": "MAS_PARAMETERIZED_CURRENT_DESIGN_" + token, "decision": "accepted",
        **{key: copy.deepcopy(policy[key]) for key in ("current_binding", "ordinary_entry_package")},
        "original_store": copy.deepcopy(project),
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


class MultiWallAdmission:
    def __init__(self):
        self.stack, self.held, self.raw = ExitStack(), [], {}
        self.authority = self.common_read = self.archive = None
        self.expected = self.delivery = self.policy = self.catalog = None
        self.capture_source_binding = self.capture_source_binding_ref = None
        self.scientific_attachment_ref = None
        # The exact owning route may populate explicit already admitted domain
        # DTOs. Missing parameters stay unknown; this Source adds no resolver or
        # delivery grammar and does not infer semantics from native mapping.
        self.thickness_inputs_by_member = {}
        self.dimension_inputs_by_member = {}
        self._thickness_candidates_by_request = {}
        self.thread = threading.get_ident()
        self._selected, self._projects, self._associations = {}, {}, {}
        self.input_refs = {}

    def read(self, ref):
        from new_model_execution_candidate_r1.admission import _ref
        ref = _ref(ref)
        name = ref["relative_path"]
        if name not in self.raw:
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
        from new_model_execution_candidate_r1.admission import CURRENT_RUNTIME_BINDING, load_common_base_read_binding, _load_current_source_authority
        need(self.policy is None, "CURRENT_DESIGN_ADMISSION_ALREADY_LOADED")
        need((WORKSPACE / EXPECTED).is_file(), "CURRENT_DESIGN_PARAMETERIZED_OWNER_USE_NOT_BOUND")
        held = self.stack.enter_context(HeldFiles(WORKSPACE, [EXPECTED]))
        self.held.append(held)
        self.expected = document(held.raw[EXPECTED])
        need(set(self.expected) == {"schema_version", "status", "root_commit", "root_tree", "delivery_ref"}
             and self.expected["schema_version"] == "mas-accepted-parameterized-root-delivery/0.1-source"
             and self.expected["status"] == "accepted_independent_native_source", "PARAMETERIZED_NATIVE_INTAKE_REQUIRED")
        self.delivery = document(self.read(self.expected["delivery_ref"]))
        need(self.delivery.get("schema_version") == "structure-mas-parameterized-multiwall-delivery/1.0"
             and self.delivery.get("issuer") == ISSUER and self.delivery.get("current_binding") == CURRENT_RUNTIME_BINDING,
             "PARAMETERIZED_ORIGINAL_ROOT_DELIVERY_REQUIRED")
        root_source = self.delivery["root_source"]
        need(root_source["commit"] == self.expected["root_commit"] and root_source["tree"] == self.expected["root_tree"],
             "PARAMETERIZED_ACCEPTED_ROOT_COMMIT_TREE_JOIN")
        # Reuse genuine R5 custody and its exact clean-Git projection verifier.
        # A schema/issuer/current flag by itself cannot qualify this capability.
        self.authority = _load_current_source_authority()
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
        need(self.policy.get("schema_version") == "structure-mas-parameterized-multiwall-policy/1.1"
             and self.policy.get("issuer") == ISSUER and self.policy.get("decision") == "accepted_bounded_repeat_use"
             and self.policy.get("current_binding") == CURRENT_RUNTIME_BINDING and self.policy.get("route") == ROUTE
             and self.policy.get("archive_prefixes") == DATA_PREFIXES,
             "PARAMETERIZED_ACTIVE_BOUNDED_OWNER_POLICY_REQUIRED")
        self.catalog = self.policy  # Same original validator's package/Store DTO.
        nonrevocation = document(self.read(self.delivery["nonrevocation_ref"]))
        need(nonrevocation.get("schema_version") == "structure-mas-parameterized-multiwall-nonrevocation/1.0"
             and nonrevocation.get("issuer") == ISSUER and nonrevocation.get("status") == "active_nonrevoked"
             and nonrevocation.get("policy_ref") == self.delivery["policy_ref"]
             and nonrevocation.get("current_binding") == CURRENT_RUNTIME_BINDING, "PARAMETERIZED_CURRENT_NONREVOCATION_REQUIRED")
        vector = document(self.read(self.delivery["runtime_vector_ref"]))
        need(vector.get("fixture_only") is False and type(vector.get("files")) is list and vector["files"],
             "PARAMETERIZED_FINITE_RUNTIME_SOURCE_REQUIRED")
        for ref in vector["files"]:
            self.read(ref)
        required = {PREFIX + "mas/new_model_multiwall_r1/" + key for key in
                    ("admission.py", "capture_source_binding.py", "capture_source_binding.schema.json", "scope.py", "entry.py", "archive.py", "guard.py", "inputs.py", "requests.py", "request_preparation.py", "owning_integration.py", "coordinator.py", "owner.py", "service.py", "transport.py", "runner.py")}
        need(required.issubset({ref["relative_path"] for ref in vector["files"]}), "PARAMETERIZED_EXECUTABLE_VECTOR_INCOMPLETE")
        from new_model_execution_candidate_r1.common_source import MEMBERS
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
        from .scope import validate_rule, normalized_path
        rule = validate_rule(self.policy["multiwall_scope"], project)
        first = rule["preserved_first_wall"]
        need(first["continuity_ref"] == self.delivery["continuity_ref"], "MULTIWALL_FIRST_CONTINUITY_PIN_CHANGED")
        native = continuity["native_association"]
        need(normalized_path(rule["document_path"]) == normalized_path(native["document_path"])
             and rule["project_information_unique_id"] == native["project_information_unique_id"]
             and first["wall_unique_id"] == native["wall_unique_id"], "MULTIWALL_FIRST_NATIVE_ASSOCIATION_CHANGED")
        self._projects[project["scope"]["component_id"]] = copy.deepcopy(project)
        # Assessment/archive method and original collector facts retain their
        # accepted scope; the current Root delivery
        # binds the actual collector and narrowly retained original aliases.
        self.capture_source_binding, self.capture_source_binding_ref = _load_capture_source_binding(
            self, source_projection=root_source, nonrevocation=nonrevocation, runtime_vector=vector)
        input_refs = [*self.policy["scientific_source_refs"],
                      *retained_project_context_refs(self.policy), continuity["first_import_storage_ref"]]
        boundary = document(self.read(self.delivery["boundary_supplement_ref"]))
        thickness = boundary.get("owner_thickness_applicability")
        if thickness is not None:
            input_refs.extend(thickness[key] for key in ("owner_facts_ref", "root_observation_ref"))
        for ref in input_refs:
            from new_model_execution_candidate_r1.admission import _ref
            ref = _ref(ref)
            self.input_refs[ref["relative_path"]] = ref
            self.read(ref)
        self.common_read = load_common_base_read_binding()
        need(self.policy["common_base_binding"] == self.common_read.receipt()["base_binding"], "PARAMETERIZED_COMMON_BASE_BINDING_CHANGED")
        from .thickness_inputs import load_owner_thickness_inputs, load_scientific_attachment_ref
        self.scientific_attachment_ref = load_scientific_attachment_ref(self)
        self.thickness_inputs_by_member = load_owner_thickness_inputs(self)
        from .dimension_binding import load_owner_dimension_inputs
        self.dimension_inputs_by_member = load_owner_dimension_inputs(self)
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

    def register_project(self, prepared):
        self.replay()
        from .scope import capture_read_use, project_for_observation, project_raw
        use = {"workflow_path": "Path_A", "task_id": "ENV", "scenario_id": prepared["project_context_id"],
               "use_scope_id": "new_model_current_design_native_volume_50y"}
        capture_use = capture_read_use(base_binding=self.policy["common_base_binding"],
            consumer_use=use, read_receipt=self.common_read.receipt())
        project, association = project_for_observation(observation=prepared["native_binding"],
            original_project=self.policy["original_store"], rule=self.policy["multiwall_scope"],
            base_binding=self.policy["common_base_binding"], consumer_use=capture_use)
        need(prepared["scientific_component_association"] == association
             and prepared["project_scope_raw_utf8"].encode("utf-8") == project_raw(project)
             and prepared["project_scope_pin"] == pin(project_raw(project)), "MULTIWALL_PROJECT_BYTES_OR_ASSOCIATION_DRIFT")
        component = project["scope"]["component_id"]
        need(component in self._projects or len(self._projects) < 3, "MULTIWALL_FOURTH_COMPONENT_FORBIDDEN")
        for key, existing in self._associations.items():
            need(key == component or existing["wall_type_unique_id"] != association["wall_type_unique_id"],
                 "MULTIWALL_INDEPENDENT_WALL_TYPES_REQUIRED")
        need(component not in self._projects or self._projects[component] == project, "MULTIWALL_COMPONENT_PROJECT_CONFLICT")
        self._projects[component], self._associations[component] = copy.deepcopy(project), copy.deepcopy(association)
        return project

    def project_for_preparation(self, prepared):
        return self.register_project(prepared)

    def project_for_scope(self, scope):
        self.replay()
        project = self._projects.get(scope.get("component_id"))
        need(project is not None and project["scope"] == scope, "MULTIWALL_SCOPE_NOT_REPLAYED_FROM_NATIVE_CAPTURE")
        return copy.deepcopy(project)

    def augment_source_inputs(self, prepared, blobs):
        """Fixed MAS-owned original method/source-use attachments, never prices."""
        self.replay()
        # New thickness qualification is held separately. Root may explicitly
        # carry forward the identical original scientific attachment, preserving
        # the exact preparation/request/result/archive hashes on cold restore.
        attachment_ref = self.scientific_attachment_ref or self.delivery["boundary_supplement_ref"]
        refs = [self.delivery["policy_ref"], attachment_ref, *self.policy["scientific_source_refs"]]
        origins = document(self.read(attachment_ref))["static_source_uses"]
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
        from normal_entry_pool_bridge_r1 import protected_admission_replay
        with protected_admission_replay():
            self.replay()
            need(prepared.get("fixture_only") is False and requests.get("fixture_only") is False, "CURRENT_DESIGN_FIXTURE_PROMOTION_FORBIDDEN")
            project = self.project_for_preparation(prepared)
            need(prepared["owner_scope"] == project["scope"]
                 and prepared["base_binding"] == self.policy["common_base_binding"]
                 and validate_prepared_project_context(prepared, self.policy,
                     reason="CURRENT_DESIGN_FIXED_SCOPE_BASE_OR_CONTEXT_CHANGED"),
                 "CURRENT_DESIGN_FIXED_SCOPE_BASE_OR_CONTEXT_CHANGED")
            need(requests["preparation_sha256"] == prepared["preparation_sha256"] and
                 [row["member_record_id"] for row in requests["requests"]] == self.policy["allowed_member_record_ids"],
                 "CURRENT_DESIGN_EXACT_REQUEST_SET_REQUIRED")
            for candidate in prepared["candidates"]:
                need(candidate["instance_identity"]["component_id"] == project["scope"]["component_id"]
                     and candidate["instance_identity"]["element_id"] == prepared["native_binding"]["wall"]["unique_id"],
                     "MULTIWALL_CANDIDATE_FOREIGN_COMPONENT_OR_WALL")
                rule = self.policy["source_use_rules"][candidate["member_record_id"]]
                need(candidate["source_ref"] == rule["source_ref"] and candidate["context"]["study_period_years"] == 50
                     and candidate["source_conditions"] == rule["retained_conditions"]
                     and candidate["input_object"]["replacement_schedule"]["service_life"] == rule["service_life"],
                     "CURRENT_DESIGN_SOURCE_FUNCTIONAL_OR_RSL_USE_CHANGED:" + candidate["member_record_id"])
            return True

    def admit_preparation(self, *, entry, normal_loader, prepared, requests, capture_raw):
        """Private original-owner call before claim; no scientific evaluator."""
        from env_candidate_execution_seam.owner_source_successor_r2.adapter import api as original_api
        from .inputs import _prepare_on_held_admission
        from .requests import prepare_owner_requests_source
        original_api._borrow_original_entry(entry, normal_loader)
        need(threading.get_ident() == self.thread, "CURRENT_DESIGN_ORIGINAL_OWNER_THREAD_REQUIRED")
        self.assert_preparation(prepared, requests)
        need(pin(capture_raw) == prepared["capture_pin"], "CURRENT_DESIGN_CAPTURE_RAW_JOIN")
        capture = document(capture_raw)
        _assert_current_capture_sources(capture, self.capture_source_binding, capture_pin=pin(capture_raw),
            preparation_sha256=prepared["preparation_sha256"])
        # Independent owning reconstruction uses the fixed common provider,
        # actual capture and exact native quantities, not caller-prepared DTOs.
        repeated, blobs = _prepare_on_held_admission(capture_raw=capture_raw, admission=self)
        repeated, blobs = self.augment_source_inputs(repeated, blobs)
        repeated_requests = prepare_owner_requests_source(repeated, blobs,
            owner_thickness_inputs_by_member=self.thickness_inputs_by_member,
            owner_dimension_inputs_by_member=self.dimension_inputs_by_member)
        need(repeated == prepared and repeated_requests == requests, "CURRENT_DESIGN_INDEPENDENT_OWNER_INPUT_REPLAY")
        # Exact capture/request replay remains global. Applicability is
        # inspected per member before its own archive or acceptance below.
        need(entry.project == self.project_for_preparation(prepared), "MULTIWALL_ENTRY_PROJECT_MISMATCH")
        with entry.mutex:
            entry._same_original_store()
            for row in repeated_requests["requests"]:
                from .dimension_binding import evaluate_candidate_dimension, dimension_refusal
                if dimension_refusal(evaluate_candidate_dimension(row["normalized_candidate"], self.dimension_inputs_by_member)) is not None:
                    continue  # No current or reference dimension-ineligible input is archived or admitted.
                from .thickness_binding import evaluate_candidate_thickness, env_thickness_refusal
                thickness = evaluate_candidate_thickness(candidate=row["normalized_candidate"],
                    owner_inputs_by_member=self.thickness_inputs_by_member)
                if env_thickness_refusal(thickness) is not None:
                    continue  # No archive/owner admission for this dependent input.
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
                self._thickness_candidates_by_request[row["request_sha256"]] = copy.deepcopy(row["normalized_candidate"])
            self.replay()

    def assert_thickness_for_owner_start(self, scientific_inputs):
        """A direct coordinator caller still needs the owner's native join.

        Historical read/restore remains unchanged. Only an execution start
        requires the exact native candidate prepared on this owner instance.
        """
        from .thickness_binding import evaluate_candidate_thickness, env_thickness_refusal
        self.replay()
        token = pin(scientific_inputs["request_raw"])["sha256"]
        candidate = self._thickness_candidates_by_request.get(token)
        need(candidate is not None, "CURRENT_DESIGN_ENV_NATIVE_THICKNESS_BINDING_NOT_PREPARED")
        decision = evaluate_candidate_thickness(candidate=candidate,
            owner_inputs_by_member=self.thickness_inputs_by_member)
        refusal = env_thickness_refusal(decision)
        need(refusal is None, refusal["reason"] if refusal is not None else "CURRENT_DESIGN_ENV_THICKNESS_APPLICABILITY_PENDING")
        return decision

    def _record(self, inputs):
        policy = {**self.policy, "_current_sizes": {"original_input": len(inputs["original_input_raw"]), "supplement": len(inputs["supplement_raw"])}}
        request = document(inputs["request_raw"])
        need(inputs["request_raw"] == canonical(request), "CURRENT_DESIGN_CANONICAL_REQUEST_REQUIRED")
        return _compatibility_record(request, policy, self.project_for_scope(request["scope"]))

    def restore(self, request_raw):
        self.replay()
        self.archive.read({"relative_path": DATA_PREFIXES["objects"] + pin(request_raw)["sha256"] + ".json", **pin(request_raw)})
        request = document(request_raw)
        def by_hash_ref(token, length=None):
            name = DATA_PREFIXES["objects"] + token + ".json"
            if length is None:
                path = WORKSPACE / relative(name)
                with HeldFiles(path.parent, [path.name]) as held:
                    raw = held.raw[path.name]
                    need(pin(raw)["sha256"] == token, "RESTART_RAW_HASH_DRIFT")
                    length = len(raw)
            return {"relative_path": name, "bytes": length, "sha256": token}
        refs = [by_hash_ref(request["original_input_sha256"]), by_hash_ref(request["supplement_sha256"]),
                *[by_hash_ref(ref["sha256"], ref["bytes"]) for ref in request["evidence_bindings"]]]
        raws = self.archive.read_many(refs)
        return {"request_raw": request_raw, "original_input_raw": raws[0], "supplement_raw": raws[1],
            "evidence_items": tuple((ref["record_id"], raw) for ref, raw in zip(request["evidence_bindings"], raws[2:])),
            "item_roles": tuple((ref["record_id"], ref["role"]) for ref in request["evidence_bindings"])}
    def selection(self, request_raw):
        return self._selection_from_restored(self.restore(request_raw))

    def _selection_from_restored(self, inputs):
        request_raw = inputs["request_raw"]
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
            "capture_source_binding_ref": copy.deepcopy(self.capture_source_binding_ref),
            "historical_capture_source_use": "read_original_accepted_publication",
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


# Fixed alias for the reused runner/coordinator grammar.
NewModelAdmission = MultiWallAdmission
