"""Fixed Root-selected new request catalog, reusing the original owning records.

The local expected metadata is installed by the existing control-plane intake,
never supplied on HTTP. Its catalog retains the original selected-use record,
Root registration, ordered input archive and software vector for every request.
"""
from contextlib import ExitStack
import copy
from pathlib import Path

from eco_service_owner_r7.authority import Authority, ROOT_THREAD
from eco_service_intake_candidate.file_custody import HeldFiles, relative
from .inputs import NewModelInputError, NO_EFFECTS, WORKSPACE, PREFIX, need, pin, document, canonical

ROOT_BINDING = PREFIX + "mas/new_model_execution_candidate_r1/root_binding/"
EXPECTED = ROOT_BINDING + "current_design_owner_use_expected_binding.json"
COMMON_READ_EXPECTED = ROOT_BINDING + "common_base_read_expected_binding.json"
ROUTE = {"module": "new_model_execution_candidate_r1.coordinator",
    "start_export": "start_current_design_on_original_entry", "producer_export": "produce_unified_env_owner_result_v1",
    "owning_inspector": "inspect_current_design_owner_acceptance"}
G28 = {"generation": 28, "state_id": "state-sha256:991482a20c419dab5ec7e4c74a07d1812366431b9b502dda201784729797f938",
    "pointer_ref": {"id": "current_state_pointer.json", "bytes": 640, "sha256": "2516abb6338798a49fd00414c4faad4c9203445054daea23c5f03917789cc6a5"},
    "intake_ref": {"id": "ACTUAL_RETURN.json", "bytes": 259797, "sha256": "ba03bbb39b8ece523448c5932d03892ee8d189a6e0d007848d6d2c9a9637c282"}}

# Current runtime routing is independent of the exact G28 scientific history.
CURRENT_RUNTIME_BINDING = {"generation": 29, "state_id": "state-sha256:15aa4ff9ba9b8db4efe45bcbfd7697d84eb3049fc2886cca70b59211ffc0da8e",
    "pointer_ref": {"id": "current_state_pointer.json", "bytes": 640, "sha256": "1f185d62b1d5c5db2e39aefd3188d6baa752a63a4f0b8f58832f0a8fe095d8f0"},
    "intake_ref": {"id": "CANONICAL_ACTIVATION_COMPLETE.json", "bytes": 58498, "sha256": "d64ee2320fd46bfda43af2cd2fa21c3e18987b73b33b34972cdaa04c4e94bc40"}}


def _ref(value):
    need(type(value) is dict and set(value) == {"relative_path", "bytes", "sha256"}, "CURRENT_DESIGN_EXACT_LOCAL_REF_REQUIRED")
    relative(value["relative_path"])
    need(type(value["bytes"]) is int and value["bytes"] > 0 and type(value["sha256"]) is str
         and len(value["sha256"]) == 64 and all(char in "0123456789abcdef" for char in value["sha256"]), "CURRENT_DESIGN_ORIGINAL_PIN_REQUIRED")
    return value


def _load_current_source_authority():
    # Direct/fixture callers without an active normal-entry module keep the
    # exact original path; do not import a runtime or create a Source scope.
    from sys import modules
    bridge = modules.get("normal_entry_pool_bridge_r1")
    if bridge is None:
        return Authority().load()
    return bridge.load_authority_with_selected_source_inputs(Authority)


class _FinitePreparedAdmission:
    def __init__(self):
        self.stack, self.held, self.raw = ExitStack(), [], {}
        self.authority = self.catalog = self.expected = self.common_read = None

    def read(self, ref):
        ref = _ref(ref)
        name = ref["relative_path"]
        if name not in self.raw:
            held = self.stack.enter_context(HeldFiles(WORKSPACE, [name]))
            self.held.append(held)
            self.raw[name] = held.raw[name]
        raw = self.raw[name]
        need(pin(raw) == {key: ref[key] for key in ("bytes", "sha256")}, "CURRENT_DESIGN_RETAINED_ARCHIVE_DRIFT:" + name)
        return raw

    def load(self):
        need(self.catalog is None, "CURRENT_DESIGN_ADMISSION_ALREADY_LOADED")
        if not (WORKSPACE / EXPECTED).is_file():
            raise NewModelInputError("CURRENT_DESIGN_PARAMETERIZED_OWNER_USE_NOT_BOUND")
        # Genuine accepted lineage remains necessary; absent new-use metadata
        # is detected before the unrelated original-owner replay or constructor.
        self.authority = _load_current_source_authority()
        self.common_read = load_common_base_read_binding()
        held = self.stack.enter_context(HeldFiles(WORKSPACE, [EXPECTED]))
        self.held.append(held)
        self.expected = document(held.raw[EXPECTED])
        need(type(self.expected) is dict and set(self.expected) == {"schema_version", "status", "catalog_ref", "runtime_vector_ref"}
             and self.expected["schema_version"] == "mas-current-design-fixed-owner-use-expected/0.1-source"
             and self.expected["status"] == "active", "CURRENT_DESIGN_FIXED_EXPECTED_SCHEMA")
        self.catalog = document(self.read(self.expected["catalog_ref"]))
        need(type(self.catalog) is dict and set(self.catalog) == {"schema_version", "status", "current_binding", "ordinary_entry_package",
            "original_store", "source_git", "logical_scope_continuity_ref", "selections"} and
            self.catalog["schema_version"] == "mas-current-design-fixed-owner-use-catalog/0.1-source" and
            self.catalog["status"] == "active" and self.catalog["current_binding"] == G28, "CURRENT_DESIGN_ROOT_CATALOG_SCHEMA_OR_CURRENT_BINDING")
        vector = document(self.read(self.expected["runtime_vector_ref"]))
        need(type(vector) is dict and vector.get("fixture_only") is False and vector.get("source_git") == self.catalog["source_git"]
             and type(vector.get("files")) is list and vector["files"], "CURRENT_DESIGN_EXACT_RUNTIME_VECTOR_REQUIRED")
        for ref in vector["files"]:
            self.read(ref)
        continuity = document(self.read(self.catalog["logical_scope_continuity_ref"]))
        need(continuity.get("issuer") == {"owner": "structure_control_plane", "role": "Root", "thread_id": ROOT_THREAD}
             and continuity.get("decision") == "accepted_same_original_project_scope"
             and continuity.get("original_store") == self.catalog["original_store"], "CURRENT_DESIGN_NEW_DOCUMENT_LOGICAL_SCOPE_NOT_ACCEPTED")
        selections = self.catalog["selections"]
        need(type(selections) is list and selections and len({row["request_ref"]["sha256"] for row in selections}) == len(selections), "CURRENT_DESIGN_FINITE_UNIQUE_REQUEST_SET_REQUIRED")
        for row in selections:
            need(set(row) == {"member_record_id", "request_ref", "owner_selected_acceptance_ref", "root_registration_ref", "retained_input_refs"}, "CURRENT_DESIGN_SELECTION_CLOSED_FIELDS")
            for key in ("request_ref", "owner_selected_acceptance_ref", "root_registration_ref"):
                self.read(row[key])
            for ref in row["retained_input_refs"]:
                need(set(ref) == {"role", "record_id", "relative_path", "bytes", "sha256"}, "CURRENT_DESIGN_ORDERED_ARCHIVE_REF_REQUIRED")
                self.read({key: ref[key] for key in ("relative_path", "bytes", "sha256")})
            from .owning_integration import validate_root_row
            validate_root_row(self, row)
        self.replay()
        return self

    def replay(self):
        need(self.catalog is not None and self.authority is not None, "CURRENT_DESIGN_PARAMETERIZED_OWNER_USE_NOT_BOUND")
        self.authority.replay()
        self.common_read.replay()
        for held in self.held:
            held.replay()

    def assert_preparation(self, prepared, requests):
        self.replay()
        need(prepared.get("fixture_only") is False, "CURRENT_DESIGN_FIXTURE_PROMOTION_FORBIDDEN")
        continuity = document(self.read(self.catalog["logical_scope_continuity_ref"]))
        need(prepared.get("base_binding") == self.common_read.receipt()["base_binding"],
             "CURRENT_DESIGN_COMMON_BASE_NOT_CURRENTLY_ACCEPTED")
        need(prepared["owner_scope"] == self.catalog["original_store"]["scope"] and
             all(slot["material"]["unique_id"] not in continuity.get("forbidden_old_material_ids", [])
                 for slot in prepared["selected_slots"]) and
             any(prepared["capture_pin"] == {key: ref[key] for key in ("bytes", "sha256")}
                 for ref in continuity["accepted_capture_refs"]), "CURRENT_DESIGN_CAPTURE_OR_SCOPE_NOT_REGISTERED")
        for row in requests["requests"]:
            selected = self.selection(row["scientific_inputs"]["request_raw"])
            need(selected["member_record_id"] == row["member_record_id"] and row["Source62_preparation_passed"] is True,
                 "CURRENT_DESIGN_REQUEST_OR_SOURCE62_NOT_ACCEPTED")

    def selection(self, request_raw):
        self.replay()
        matches = [row for row in self.catalog["selections"] if {key: row["request_ref"][key] for key in ("bytes", "sha256")} == pin(request_raw)]
        need(len(matches) == 1, "CURRENT_DESIGN_EXACT_REQUEST_USE_NOT_REGISTERED")
        return matches[0]

    def restore(self, request_raw):
        row = self.selection(request_raw)
        refs = row["retained_input_refs"]
        need(len(refs) >= 3 and [ref["role"] for ref in refs[:2]] == ["original_input", "supplement"], "CURRENT_DESIGN_RESTART_ARCHIVE_ORDER")
        raws = [self.read({key: ref[key] for key in ("relative_path", "bytes", "sha256")}) for ref in refs]
        return {"request_raw": request_raw, "original_input_raw": raws[0], "supplement_raw": raws[1],
            "evidence_items": tuple((ref["record_id"], raw) for ref, raw in zip(refs[2:], raws[2:])),
            "item_roles": tuple((ref["record_id"], ref["role"]) for ref in refs[2:])}

    def retained(self, ref):
        candidates = [item for row in self.catalog["selections"] for item in row["retained_input_refs"]
                      if all(item[key] == ref[key] for key in ("record_id", "bytes", "sha256"))]
        need(candidates, "CURRENT_DESIGN_RETAINED_INPUT_NOT_SELECTED")
        return self.read({key: candidates[0][key] for key in ("relative_path", "bytes", "sha256")})

    def receipt(self):
        return {"status": "accepted_exact_owner_use" if self.catalog else "unavailable", "expected_path": EXPECTED,
            "catalog_ref": copy.deepcopy(self.expected["catalog_ref"]) if self.expected else None,
            "runtime_vector_ref": copy.deepcopy(self.expected["runtime_vector_ref"]) if self.expected else None,
            "selection_count": len(self.catalog["selections"]) if self.catalog else 0, "effects": dict(NO_EFFECTS)}

    def close(self):
        self.stack.close()
        if self.authority is not None:
            self.authority.close()
        if self.common_read is not None:
            self.common_read.close()


class _CommonBaseReadBinding:
    """Static read admission only; no new assessment request catalog dependency."""
    def __init__(self):
        self.stack, self.held, self.raw, self.expected, self.admission = ExitStack(), [], {}, None, None
        self.authority = None
        self.release_prefix = None
        self._root_projection_fact = None

    def read(self, ref):
        ref = _ref(ref)
        name = ref["relative_path"]
        if name not in self.raw:
            if self.release_prefix is not None and name.startswith(self.release_prefix):
                local = name[len(self.release_prefix):]
                held = self.stack.enter_context(HeldFiles(WORKSPACE / self.release_prefix, [local]))
                raw = held.raw[local]
            else:
                held = self.stack.enter_context(HeldFiles(WORKSPACE, [name]))
                raw = held.raw[name]
            self.held.append(held)
            self.raw[name] = raw
        raw = self.raw[name]
        need(pin(raw) == {key: ref[key] for key in ("bytes", "sha256")}, "COMMON_BASE_READ_PIN_DRIFT:" + name)
        return raw

    def load(self):
        need((WORKSPACE / COMMON_READ_EXPECTED).is_file(), "CURRENT_DESIGN_COMMON_BASE_READ_NOT_BOUND")
        self.authority = _load_current_source_authority()
        held = self.stack.enter_context(HeldFiles(WORKSPACE, [COMMON_READ_EXPECTED]))
        self.held.append(held)
        self.expected = document(held.raw[COMMON_READ_EXPECTED])
        need(set(self.expected) == {"schema_version", "status", "root_read_admission_ref", "runtime_vector_ref", "root_commit", "root_tree", "root_source"}
             and self.expected["schema_version"] == "mas-current-design-common-base-read-expected/0.1-source"
             and self.expected["status"] == "active", "COMMON_BASE_FIXED_EXPECTED_READ_SCHEMA")
        self.admission = document(self.read(self.expected["root_read_admission_ref"]))
        from .inputs import _fixture_markers
        _fixture_markers(self.admission)
        need(self.admission.get("schema_version") == "structure-mas-common-base-scoped-read-admission/1.0"
             and self.admission.get("issuer") == {"owner": "structure_control_plane", "role": "Root", "thread_id": ROOT_THREAD}
             and self.admission.get("decision") == "accepted_scoped_read_only"
             and self.admission.get("current_binding") == CURRENT_RUNTIME_BINDING
             and self.admission.get("runtime_vector_ref") == self.expected["runtime_vector_ref"],
             "COMMON_BASE_ORIGINAL_ROOT_SCOPED_READ_ADMISSION_REQUIRED")
        # Installed acceptance metadata is outside the clean Root projection.
        # Keeping this vector out of its own read-admission avoids a self-hash.
        root_source = self.expected["root_source"]
        need(root_source["commit"] == self.expected["root_commit"] and root_source["tree"] == self.expected["root_tree"],
             "COMMON_BASE_ACCEPTED_ROOT_CLEAN_SOURCE_JOIN")
        self.authority._projection(root_source)
        ref = self.expected["root_read_admission_ref"]
        need(any(row["installed_relative_to_workspace"] == ref["relative_path"] and
                 {key: row[key] for key in ("bytes", "sha256")} == {key: ref[key] for key in ("bytes", "sha256")}
                 for row in root_source["members"]), "COMMON_BASE_READ_ADMISSION_NOT_IN_ACCEPTED_ROOT_SOURCE")
        vector = document(self.read(self.expected["runtime_vector_ref"]))
        need(vector.get("fixture_only") is False and type(vector.get("files")) is list and vector["files"],
             "COMMON_BASE_FINITE_READER_SOURCE_REQUIRED")
        for ref in vector["files"]:
            self.read(ref)
        need(type(self.admission["base_binding"]) is dict and
             self.admission["base_binding"].get("mode_id") == "material_mode",
             "COMMON_BASE_MODE_BINDING_REQUIRED")
        # Construction evidence is retained by its accepted release namespace,
        # independently of the installed software artifact. Callers still check
        # exact manifest membership, member identity, applicability and byte pins.
        self.release_prefix = relative(self.admission["base_binding"]["namespace_relative_path"]).as_posix().rstrip("/") + "/"
        for ref in self.admission["source_refs"]:
            self.read(ref)
        # The current admission may retain two historical metadata operands for
        # scientific input identity. They are not installed software and their
        # old vector members must never become executable dependencies.
        carry = self.admission.get("scientific_input_provenance_carry_forward")
        if carry is not None:
            prior_ref = _ref(carry["prior_exact_admission_ref"])
            need(prior_ref == self.admission.get("prior_exact_admission_ref"),
                 "COMMON_BASE_SCIENTIFIC_PROVENANCE_EXACT_PRIOR_REQUIRED")
            previous = document(self._retain_provenance(prior_ref))
            self._retain_provenance(_ref(previous["runtime_vector_ref"]))
        self.replay()
        self._root_projection_fact = (canonical(root_source), self.authority, tuple(
            (row["installed_relative_to_workspace"], self.authority.raw_by_name[row["installed_relative_to_workspace"]])
            for row in root_source["members"]))
        return self

    def assert_root_projection(self, projection):
        """Reuse only this live gate's exact immutable Source proof."""
        fact = self._root_projection_fact
        need(fact is not None, "CURRENT_DESIGN_COMMON_BASE_READ_NOT_BOUND")
        need(self.authority is fact[1], "COMMON_BASE_ROOT_PROJECTION_AUTHORITY_CHANGED")
        self.replay()
        if canonical(projection) != fact[0] or any(
                self.authority.raw_by_name.get(name) is not raw for name, raw in fact[2]):
            self.authority._projection(projection)

    def _retain_provenance(self, ref):
        name = ref["relative_path"]
        path = WORKSPACE / name
        held = self.stack.enter_context(HeldFiles(path.parent, [path.name]))
        self.held.append(held)
        raw = held.raw[path.name]
        need(pin(raw) == {key: ref[key] for key in ("bytes", "sha256")},
             "COMMON_BASE_READ_PIN_DRIFT:" + name)
        self.raw[name] = raw
        return raw

    def replay(self):
        need(self.admission is not None, "CURRENT_DESIGN_COMMON_BASE_READ_NOT_BOUND")
        self.authority.replay()
        for held in self.held:
            held.replay()

    def receipt(self):
        self.replay()
        return {"status": "accepted_scoped_read_only", "base_binding": copy.deepcopy(self.admission["base_binding"]),
            "allowed_member_record_ids": copy.deepcopy(self.admission["allowed_member_record_ids"]),
            "allowed_consumer_uses": copy.deepcopy(self.admission["allowed_consumer_uses"]),
            "root_read_admission_ref": copy.deepcopy(self.expected["root_read_admission_ref"]),
            "runtime_vector_ref": copy.deepcopy(self.expected["runtime_vector_ref"]), "effects": dict(NO_EFFECTS)}

    def close(self):
        self._root_projection_fact = None
        self.stack.close()
        if self.authority is not None:
            self.authority.close()


def load_common_base_read_binding():
    """Fixed no-Store static intake, independent of new scientific use admission."""
    binding = _CommonBaseReadBinding()
    try:
        return binding.load()
    except BaseException:
        binding.close()
        raise


def unavailable_admission():
    return {"status": "unavailable", "reason": "CURRENT_DESIGN_PARAMETERIZED_OWNER_USE_NOT_BOUND",
        "required_existing_owner_contract_fields": [
            "original_store_and_five_field_project_scope",
            "genuine_normal_loader_source_manifest_and_fixed_coordinator_exports",
            "new_document_wall_slot_material_and_snapshot_capture_origin",
            "unchanged_50_year_method_and_source_use_conditions",
            "eight_member_request_hash_method_binding_object_terminal_coverage",
            "fixed_package_local_retained_input_refs_and_selected_owner_acceptance",
            "current_accepted_result_read_use_for_new_objects",
            "subsequent_same_bound_model_capture_invalidation_and_new_request_use",
            "explicit_Path_B_freeze_with_new_A_result_refs_only",
            "new_ECO_quantity_and_project_use_scope_independent_from_ENV"],
        "effects": dict(NO_EFFECTS), "new_host_permission_gate_created": False}


# Normal execution selects the bounded repeat-use policy. The finite catalog
# above is retained Source history only and is never a normal fallback.
from .policy import ParameterizedNewModelAdmission as NewModelAdmission
