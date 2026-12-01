"""Root-installed exact context use; no caller grant or arbitrary release root."""
from __future__ import annotations
import copy
import hashlib
from pathlib import Path, PurePosixPath
import re
from production_owner_bridge_r1.core import ROOT_THREAD, RUNTIME_RELATIVE, workspace
from production_owner_bridge_r1.owner_port import NormalOwnerPort
from production_owner_bridge_r1.retained import RetainedFiles
from .contracts import canonical, document, need, sha

TRANSITION_SCHEMA = "mas-demo-context-exact-g28-g29-saved-record-transition/1.0"
TRANSITION_FIELDS = frozenset(("schema_version", "issuer", "decision", "purpose", "fixture_only",
    "project_id", "owner_scope", "original_store", "mode_id", "workflow_path",
    "historical_policy_ref", "historical_binding", "current_binding", "record_predicate", "effects"))
RECORD_PREDICATE_FIELDS = frozenset(("record_policy_ref", "context_id", "context_revision_id",
    "context_revision_hash", "revision_identity", "owner_store_identity", "fixture_only"))
TRANSITION_EFFECTS = {"Store_written": False, "new_Store_constructors": 0, "new_connections": 0,
    "result_rebinding": False, "ENV_called": False, "ECO_called": False, "Host_called": False,
    "LLM_called": False, "formal_solver_called": False, "regional_factor_applied": False,
    "year_price_index_applied": False}
SOFTWARE_SELECTOR = "exact_saved_software_policy_compatibility_ref"
LINEAGE_SELECTOR = "exact_saved_software_lineage_extension_refs"
IMPLEMENTATION_SELECTOR = "implementation_policy_compatibility_ref"
RECORD_SOFTWARE_SELECTOR = "exact_saved_record_software_successor_ref"
RECORD_SOFTWARE_SCHEMA = "mas-demo-context-exact-saved-record-software-successor-compatibility/1.0"
RECORD_SOFTWARE_FIELDS = frozenset(("schema_version", "issuer", "decision", "purpose", "fixture_only",
    "saved_literal_policy_ref", "saved_policy_archive_ref", "current_policy_invariant_keys",
    "current_policy_invariant_values", "current_binding", "project_id", "owner_scope", "original_store",
    "mode_id", "workflow_path", "record_predicate", "original_record_content", "allowed_operations", "effects"))
SOFTWARE_POLICY_FIELDS = frozenset(("additional_Store_constructor_or_connection", "allowed_operations",
    "boundary_review_ref", "claim_ceiling", "compatible_saved_record_policy_refs", "construction_year_required",
    "context_revision_origin", "current_binding", "decision", "exact_saved_record_binding_transition_ref",
    "fixture_only", "issuer", "mode_id", "old_scientific_context_or_result_rebinding", "original_store",
    "owner_scope", "price_index_required", "project_id", "regional_release_binding", "schema_version",
    "source_qualification_ref", "workflow_path"))
SOFTWARE_ARCHIVE = "DEMO_SAVED_G29_POLICY_ORIGINAL_d5bc.json"
SOFTWARE_ADDENDUM = "ROOT_EXACT_SAVED_COMPATIBILITY_SINGLE_FORWARDING_MEMBER_ADDITION_R1.json"


def _validated_record_software_selector_keys(admission):
    if RECORD_SOFTWARE_SELECTOR not in admission.policy:
        return set()
    admission._replay_saved_record_software_successor(
        document(admission.held.raw[admission.policy_ref["relative_path"]]))
    return {RECORD_SOFTWARE_SELECTOR}


class ImplementationPolicyCompatibility:
    """Two finite policy baselines; no record read or execution authority."""
    def __init__(self, admission, root_source, route):
        from production_owner_bridge_r1.core import document
        from production_owner_bridge_r1.retained import RetainedFiles
        def canonical_json(value): return canonical(value).decode("utf-8")
        self.admission = admission
        self.held = self.archive = None
        self.current_contract = None
        self.current_contract_source = self.current_history = self.current_sources = None
        admission.implementation_policy = self
        self.reference = copy.deepcopy(admission.policy[IMPLEMENTATION_SELECTOR])
        members = {row["installed_relative_to_workspace"]: row for row in root_source["members"]}
        need(len(members) == len(root_source["members"]), "IMPLEMENTATION_POLICY_DUPLICATE_SOURCE_MEMBER")
        def selected(ref):
            need(type(ref) is dict and set(ref) == {"relative_path", "bytes", "sha256"}
                 and ref["relative_path"] in members and all(ref[key] == members[ref["relative_path"]][key]
                     for key in ("bytes", "sha256")), "IMPLEMENTATION_POLICY_SOURCE_NOT_SELECTED")
        selected(self.reference)
        self.held = RetainedFiles(admission.root, [self.reference])
        self.held.__enter__()
        declaration = self.held.raw[self.reference["relative_path"]]
        selected_source = members[self.reference["relative_path"]]
        need(type(selected_source.get("source_path")) is str and selected_source["source_path"]
             and selected_source.get("git_blob") == hashlib.sha1(
                 b"blob " + str(len(declaration)).encode("ascii") + b"\0" + declaration).hexdigest(),
             "IMPLEMENTATION_POLICY_QUALIFIED_DECLARATION_REQUIRED")
        self.scope = document(declaration)
        need(self.scope["schema_version"] in ("structure-original-owner-implementation-policy-compatibility-interface/1.0", "structure-original-owner-implementation-policy-compatibility-interface/2.0")
             and self.scope["issuer"] == admission.policy["issuer"]
             and self.scope["source_state_id"] == admission.policy["current_binding"]["state_id"],
             "IMPLEMENTATION_POLICY_CURRENT_ROOT_SCOPE_MISMATCH")
        rows = self.scope["policy_compatibility"]["accepted_baselines"]
        need(len(rows) == 2 and {row["route"] for row in rows} == {"B", "Demo"}, "IMPLEMENTATION_POLICY_FINITE_BASELINES_REQUIRED")
        # These are immutable business baselines, not the current software decision.
        fixed = {
            "B": ("mas/production_owner_bridge_r1/root_binding/original67_history_recovery_20261018_r1/ROOT_EIGHT_AGENT_CURRENT_G29_R1037_R1.json",
                  46499, "2eb5409757efa0f1331fee14a4b10375d72d230ce6c41b50e85b8b111ee42b2d",
                  "e867cb43fbbe80ac4a0d2f7c65ebd9dc2180230851e42bcf6d613cd2567df93b"),
            "Demo": ("mas/project_demo_context_r1/root_binding/g29_saved_policy_compatibility_20261023_r1/ROOT_DEMO_CONTEXT_CURRENT_G29_SAVED_COMPATIBILITY_R2.json",
                     46735, "51128624c407ad790679296cc900a0b32069d87d5720a5f52925b30769687c38",
                     "430d081cf4ffdefd2909015a2170ca872aaad670b54d4d3c831b187da1a2690b")}
        archives = {}
        for row in rows:
            path, size, digest, invariant_digest = fixed[row["route"]]
            literal = {"relative_path": str(RUNTIME_RELATIVE).replace("\\", "/") + "/" + path,
                       "bytes": size, "sha256": digest}
            need(row["literal_saved_policy_ref"] == literal and row["invariant_sha256"] == invariant_digest,
                 "IMPLEMENTATION_POLICY_FIXED_BASELINE_CHANGED")
            package, basename = ("eight_agent_runtime_r1", "B") if row["route"] == "B" else ("project_demo_context_r1", "DEMO")
            archive_path = literal["relative_path"].split("/mas/")[0] + "/mas/" + package + "/root_binding/owner97_implementation_policy_compatibility_r1/" + basename + "_ORIGINAL97_POLICY_BASELINE.json"
            need(row["retained_install_copy_relative_path"] == archive_path,
                 "IMPLEMENTATION_POLICY_IMMUTABLE_COPY_REQUIRED")
            ref = {"relative_path": archive_path, "bytes": size, "sha256": digest}
            selected(ref)
            archives[row["route"]] = ref
        self.archive = RetainedFiles(admission.root, list(archives.values()))
        self.archive.__enter__()
        for row in rows:
            archived = document(self.archive.raw[archives[row["route"]]["relative_path"]])
            variable = {"source_files", LINEAGE_SELECTOR} | ({"source_manifest_ref"} if row["route"] == "B" else set())
            fields = set(archived) - variable
            invariant = {key: archived[key] for key in fields}
            need(len(row["invariant_keys"]) == len(fields) and set(row["invariant_keys"]) == fields
                 and set(row["invariant_values"]) == fields
                 and canonical_json(row["invariant_values"]) == canonical_json(invariant)
                 and hashlib.sha256(canonical_json(invariant).encode("utf-8")).hexdigest() == row["invariant_sha256"],
                 "IMPLEMENTATION_POLICY_INVARIANT_CHANGED")
            identities = [ref["relative_path"] for ref in archived["source_files"]]
            need(len(identities) == len(set(identities)) == len(row["source_file_identity_set"])
                 and set(identities) == set(row["source_file_identity_set"]),
                 "IMPLEMENTATION_POLICY_SOURCE_IDENTITY_SET_CHANGED")
            preserved = row["preserve_selected_lineage_refs"]
            preserved = preserved if type(preserved) is list else [preserved]
            need(preserved == archived[LINEAGE_SELECTOR], "IMPLEMENTATION_POLICY_PRESERVED_EXTENSION_CHANGED")
            if row["route"] == route:
                self.baseline, self.archive_ref, self.policy = copy.deepcopy(row), archives[route], archived
        need(Path(self.reference["relative_path"]).parent == Path(self.archive_ref["relative_path"]).parent,
             "IMPLEMENTATION_POLICY_FOREIGN_ROUTE_DECLARATION")
        fields = set(self.policy) - {"source_files", LINEAGE_SELECTOR} - ({"source_manifest_ref"} if route == "B" else set())
        need(set(admission.policy) - {IMPLEMENTATION_SELECTOR} - _validated_record_software_selector_keys(admission) == set(self.policy)
             and canonical_json({key: admission.policy[key] for key in fields})
                 == canonical_json({key: self.policy[key] for key in fields}),
             "IMPLEMENTATION_POLICY_INVARIANT_CHANGED")
        identities = [ref["relative_path"] for ref in admission.policy["source_files"]]
        need(len(identities) == len(set(identities)) == len(self.baseline["source_file_identity_set"])
             and set(identities) == set(self.baseline["source_file_identity_set"]),
             "IMPLEMENTATION_POLICY_SOURCE_IDENTITY_SET_CHANGED")
        baseline_files = {ref["relative_path"]: ref for ref in self.policy["source_files"]}
        for ref in admission.policy["source_files"]:
            if ref == baseline_files[ref["relative_path"]]:
                continue
            selected(ref)
            row = members[ref["relative_path"]]
            need(type(row.get("source_path")) is str and row["source_path"]
                 and type(row.get("git_blob")) is str and re.fullmatch("[0-9a-f]{40}", row["git_blob"]),
                 "IMPLEMENTATION_POLICY_QUALIFIED_SOURCE_REQUIRED")
        literal = self.baseline["literal_saved_policy_ref"]
        preserved = self.baseline["preserve_selected_lineage_refs"]
        preserved = preserved if type(preserved) is list else [preserved]
        directory = literal["relative_path"].split("/mas/")[0] + "/mas/" + (
            "eight_agent_runtime_r1" if route == "B" else "project_demo_context_r1") + "/root_binding/owner93_observation_replay_lineage_extension_r1/"
        def local_refs(refs):
            return [{"relative_path": directory + Path(ref["path"]).name,
                     **{key: ref[key] for key in ("bytes", "sha256")}} for ref in refs]
        required = preserved + local_refs(self.scope["accepted_exact_extension_refs"])
        completion = local_refs(self.scope["separate_completion_mapping_decision"]["exact_two_B_lineage_extension_refs"])
        additional = local_refs(self.scope.get("accepted_additional_B_only_extension_refs", [])) if route == "B" else []
        actual = admission.policy[LINEAGE_SELECTOR]
        need(actual == required + additional or route == "B" and actual == required + completion + additional,
             "IMPLEMENTATION_POLICY_EXACT_EXTENSION_SET_REQUIRED")
        for ref in actual:
            selected(ref)
        if self.scope["schema_version"] == "structure-original-owner-implementation-policy-compatibility-interface/2.0":
            self._load_current_software(root_source, route, selected, canonical_json)
        else:
            # Existing interface loaders validate every allowed delta/extension pin.
            for member in self.scope["performance_Source"]["eight_raw_native_members_verified"]:
                row = members.get(member["installed_target"], {})
                need(all(row.get(key) == member["after"][key] for key in ("bytes", "sha256"))
                     and row.get("git_blob") == member["after_git_blob"], "IMPLEMENTATION_POLICY_FROZEN_PERFORMANCE_CHANGED")

    def _load_current_software(self, root_source, route, selected, canonical_json):
        import json
        from production_owner_bridge_r1.core import document
        from production_owner_bridge_r1.retained import RetainedFiles
        reference = self.scope.get("current_software_binding_contract_ref")
        # The owning selector and selected Source bind this exact contract.
        # Its qualified successor must not be pinned to an old filename or digest.
        selected(reference)
        self.current_contract_source = RetainedFiles(self.admission.root, [reference])
        self.current_contract_source.__enter__()
        contract_raw = self.current_contract_source.raw[reference["relative_path"]]
        contract_member = self._current_member(root_source, reference, contract_raw)
        contract = document(contract_raw)
        need(contract.get("schema_version") == "structure-current-installed-software-binding-interface/2.0"
             and contract.get("issuer") == self.scope["issuer"] == self.admission.policy["issuer"]
             and contract.get("source_state_id") == self.scope["source_state_id"]
             == self.admission.policy["current_binding"]["state_id"]
             and contract.get("status") == "ISSUED_STABLE_QUALIFIED_CURRENT_CODE_TARGET_ROLE_SCOPE_NOT_RUNTIME_ACCEPTANCE",
             "CURRENT_SOFTWARE_ROOT_OWNER_OR_STATE_CHANGED")
        anchors = contract["exact_policy_and_history_anchors"]
        prior = anchors["prior_owning_declaration_refs"][route]
        history_ref = {"relative_path": str(PurePosixPath(self.reference["relative_path"]).parent /
            PurePosixPath(prior["relative_path"]).name), **{key: prior[key] for key in ("bytes", "sha256")}}
        selected(history_ref)
        self.current_history = RetainedFiles(self.admission.root, [history_ref])
        self.current_history.__enter__()
        history_raw = self.current_history.raw[history_ref["relative_path"]]
        self._current_member(root_source, history_ref, history_raw)
        history = document(history_raw)
        unchanged = copy.deepcopy(self.scope)
        unchanged.pop("current_software_binding_contract_ref")
        unchanged["schema_version"] = "structure-original-owner-implementation-policy-compatibility-interface/1.0"
        need(history == unchanged and len(history["performance_Source"]["eight_raw_native_members_verified"]) == 45
             and hashlib.sha256((json.dumps(history["performance_Source"], ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode("utf-8")).hexdigest()
             == anchors["prior_performance_Source_digest"][route], "CURRENT_SOFTWARE_HISTORICAL_DECLARATION_CHANGED")
        originals = anchors["all49_original_selected_extension_bindings"]
        counts = anchors["extension_counts"]
        original_keys = {(row["route"], row["index"]) for row in originals}
        need(type(originals) is list and bool(originals) and type(counts) is dict and bool(counts)
             and set(counts) == set(anchors["prior_owning_declaration_refs"])
             and len(original_keys) == len(originals) == sum(counts.values())
             and all(type(count) is int and count > 0 and
                     sorted(row["index"] for row in originals if row["route"] == owner) == list(range(count))
                     for owner, count in counts.items())
             and all(row["route"] in counts and type(row["index"]) is int for row in originals),
             "CURRENT_SOFTWARE_FINITE_EXTENSION_SCOPE_REQUIRED")
        local = sorted((row for row in originals if row["route"] == route), key=lambda row: row["index"])
        need([row["index"] for row in local] == list(range(anchors["extension_counts"][route]))
             and [row["selected_extension_ref"] for row in local] == self.admission.policy[LINEAGE_SELECTOR],
             "CURRENT_SOFTWARE_ORIGINAL_EXTENSION_ORDER_CHANGED")
        overlays = contract["exact11_current_extension_binding_overrides"]
        unchanged_rows = anchors["unchanged38_keys"]
        unchanged_keys = {(row["route"], row["index"]) for row in unchanged_rows}
        overlay_keys = {(row["route"], row["current_policy_extension_index"]) for row in overlays}
        need(type(overlays) is list and bool(overlays)
             and len(unchanged_keys) == len(unchanged_rows) and unchanged_keys <= original_keys
             and len(overlay_keys) == len(overlays) and overlay_keys == original_keys - unchanged_keys,
             "CURRENT_SOFTWARE_DUPLICATE_OR_MISSING_EXTENSION_OVERRIDE")
        original_map = {(row["route"], row["index"]): row for row in originals}
        for row in overlays:
            original = original_map.get((row["route"], row["current_policy_extension_index"]))
            need(original is not None and original["target"] == row["target"]
                 and original["selected_extension_ref"] == row["original_selected_extension_ref"],
                 "CURRENT_SOFTWARE_UNLISTED_EXTENSION_OVERRIDE")
        scope = contract["current_finite_Source_scope"]
        seeds, readers, carriers = scope["exact24_Code_seed_rows"], scope["essential_reader_successors2"], scope["qualified_reference_carriers14"]
        def declared_targets(rows, *, records=True):
            need(type(rows) is list and bool(rows), "CURRENT_SOFTWARE_DECLARED_TARGET_TABLE_REQUIRED")
            names = []
            for row in rows:
                need(not records or type(row) is dict and type(row.get("mode")) is str and bool(row["mode"]),
                     "CURRENT_SOFTWARE_DECLARED_TARGET_ROLE_REQUIRED")
                name = row.get("target") if records else row
                need(type(name) is str and bool(name) and "\\" not in name and ":" not in name
                     and not PurePosixPath(name).is_absolute() and str(PurePosixPath(name)) == name
                     and all(part not in (".", "..") and not part.endswith((" ", ".")) for part in name.split("/")),
                     "CURRENT_SOFTWARE_DECLARED_RELATIVE_TARGET_REQUIRED")
                names.append(name)
            need(len({name.casefold() for name in names}) == len(names),
                 "CURRENT_SOFTWARE_DUPLICATE_OR_ALIASED_TARGET")
            return names
        groups = [declared_targets(rows) for rows in (seeds, readers, carriers)]
        metadata = declared_targets(scope["existing18_technical_metadata_projection_targets"], records=False)
        owning_data = declared_targets(scope["new_owning_DATA_targets"], records=False)
        all_groups = groups + [metadata, owning_data]
        names = [name for group in all_groups for name in group]
        need(len({name.casefold() for name in names}) == len(names)
             and scope["no_added_Code_target_or_automatic_target_expansion"] is True,
             "CURRENT_SOFTWARE_OVERLAPPING_DECLARED_TARGETS")
        targets = [name for group in groups for name in group]
        allowed = set(targets)
        forwarding = contract["exact2_current_forwarding_binding_overrides"]
        need(type(forwarding) is list and bool(forwarding)
             and len({row["route"] for row in forwarding}) == len(forwarding)
             and {row["route"] for row in forwarding} == set(counts)
             and all(row["target"] in allowed for row in forwarding + overlays),
             "CURRENT_SOFTWARE_FORWARDING_OR_OVERLAY_TARGET_SCOPE_CHANGED")
        overlay_members = [row for row in root_source["members"]
                           if type(row.get("installed_relative_to_workspace")) is str and
                           row["installed_relative_to_workspace"].casefold() in {name.casefold() for name in targets}]
        need(len(overlay_members) == len(targets)
             and {row["installed_relative_to_workspace"] for row in overlay_members} == allowed,
             "CURRENT_SOFTWARE_SELECTED_OVERLAY_TARGET_SET_CHANGED")
        members = {row["installed_relative_to_workspace"]: row for row in root_source["members"]}
        need(all(type(root_source.get(key)) is str and re.fullmatch("[0-9a-f]{40}", root_source[key])
                 for key in ("commit", "tree")), "CURRENT_SOFTWARE_QUALIFIED_SOURCE_IDENTITY_REQUIRED")
        references = []
        self.current_members = {}
        for target in targets:
            member = members.get(target, {})
            ref = {"relative_path": target, **{key: member.get(key) for key in ("bytes", "sha256")}}
            selected(ref)
            references.append(ref)
            self.current_members[target] = copy.deepcopy(member)
        self.current_sources = RetainedFiles(self.admission.root, references)
        self.current_sources.__enter__()
        need(set(self.current_sources.raw) == allowed and set(self.current_members) == allowed,
             "CURRENT_SOFTWARE_RETAINED_OVERLAY_TARGET_SET_CHANGED")
        for row in seeds:
            need(row["mode"] == "qualified_current_Code_at_declared_target_and_role"
                 and row.get("owner_role") == "mas_control"
                 and row.get("role_basis") == "existing_approved_responsibility_at_exact_target"
                 and type(row.get("role_id")) is str and bool(row["role_id"])
                 and row["target"] in self.current_members,
                 "CURRENT_SOFTWARE_DECLARED_CURRENT_CODE_ROLE_REQUIRED")
        for row in carriers:
            need(row["mode"] == "qualified_reference_only_projection_not_fixed_historical_after"
                 and all(dependency in members for update in row["seed_pin_updates"]
                     for dependency in update["dependencies"]), "CURRENT_SOFTWARE_CARRIER_DEPENDENCY_IDENTITY_REQUIRED")
        # Historical AST/graph proof belongs to the original exact Source/install
        # qualification. Runtime consumes that same closed-world native build;
        # it never dereferences retained_baseline_ref developer Source paths.
        self.current_contract, self.current_contract_ref = contract, copy.deepcopy(reference)
        self.current_history_ref, self.current_history_document = history_ref, history
        self.current_root_source, self.current_route = root_source, route
        self.current_source_identity = {key: root_source[key] for key in ("commit", "tree")}
        self._replay_current_software()

    @staticmethod
    def _current_member(root_source, reference, raw):
        members = [row for row in root_source["members"] if row["installed_relative_to_workspace"] == reference["relative_path"]]
        need(len(members) == 1 and all(members[0].get(key) == reference[key] for key in ("bytes", "sha256"))
             and len(raw) == reference["bytes"] and hashlib.sha256(raw).hexdigest() == reference["sha256"]
             and type(members[0].get("source_path")) is str and bool(members[0]["source_path"])
             and members[0].get("git_blob") == hashlib.sha1(b"blob " + str(len(raw)).encode("ascii") + b"\0" + raw).hexdigest(),
             "CURRENT_SOFTWARE_QUALIFIED_NATIVE_MEMBER_CHANGED")
        return members[0]

    def _replay_current_software(self):
        if self.current_contract is None:
            return
        from production_owner_bridge_r1.core import document
        self.current_contract_source.replay()
        self.current_history.replay()
        self.current_sources.replay()
        need(self.current_contract == document(self.current_contract_source.raw[self.current_contract_ref["relative_path"]])
             and self.current_history_document == document(self.current_history.raw[self.current_history_ref["relative_path"]])
             and self.scope.get("current_software_binding_contract_ref") == self.current_contract_ref
             and {key: self.current_root_source.get(key) for key in ("commit", "tree")} == self.current_source_identity,
             "CURRENT_SOFTWARE_RETAINED_CONTRACT_OR_HISTORY_CHANGED")
        for target, member in self.current_members.items():
            actual = self._current_member(self.current_root_source,
                {"relative_path": target, **{key: member[key] for key in ("bytes", "sha256")}}, self.current_sources.raw[target])
            need(actual == member, "CURRENT_SOFTWARE_SELECTED_MEMBER_IDENTITY_CHANGED")

    def current_target_allowed(self, target):
        return target in self.current_members or target in set(
            self.current_contract["current_finite_Source_scope"]["existing18_technical_metadata_projection_targets"]) | set(
            self.current_contract["current_finite_Source_scope"]["new_owning_DATA_targets"])

    def current_forwarding_after(self, reference, member):
        rows = [row for row in self.current_contract["exact2_current_forwarding_binding_overrides"]
                if row["route"] == self.current_route]
        need(len(rows) == 1, "CURRENT_SOFTWARE_EXACT_FORWARDING_ROUTE_REQUIRED")
        row = rows[0]
        selected = self.current_members.get(member["target"], {})
        need(reference == row["original_selected_addendum_ref"] and member["target"] == row["target"]
             and member["before"] == row["original_before"] and member["after"] == row["historical_frozen_after"]
             and row.get("current_binding_mode") == "qualified_current_Code_at_declared_target_and_role"
             and row["target"] in {item["target"] for item in self.current_contract["current_finite_Source_scope"]["exact24_Code_seed_rows"]},
             "CURRENT_SOFTWARE_FORWARDING_BINDING_CHANGED")
        return {key: selected[key] for key in ("bytes", "sha256")}

    def current_extension_after(self, index, reference, member, rule):
        rows = [row for row in self.current_contract["exact11_current_extension_binding_overrides"]
                if row["route"] == self.current_route and row["current_policy_extension_index"] == index]
        if not rows:
            return member["after_ref"], member["after_git_blob"]
        need(len(rows) == 1, "CURRENT_SOFTWARE_DUPLICATE_EXTENSION_OVERRIDE")
        row = rows[0]
        need(reference == row["original_selected_extension_ref"] and member["target"] == row["target"]
             and all(member["before_ref"][key] == row["original_before"][key] for key in ("bytes", "sha256"))
             and all(member["after_ref"][key] == row["historical_frozen_after"][key]
                 == rule["effective_allowance_requires_exact_frozen_after_pin"][key] for key in ("bytes", "sha256"))
             and member["after_git_blob"] == row["historical_frozen_after_git_blob"],
             "CURRENT_SOFTWARE_ORIGINAL_EXTENSION_BINDING_CHANGED")
        selected = self.current_members[row["target"]]
        if row["current_binding_mode"] == "qualified_current_Code_at_declared_target_and_role":
            need(row["target"] in {item["target"] for item in self.current_contract["current_finite_Source_scope"]["exact24_Code_seed_rows"]},
                 "CURRENT_SOFTWARE_EXTENSION_DECLARED_CODE_ROLE_REQUIRED")
        else:
            need(row["current_binding_mode"] == "qualified_reference_only_projection"
                 and row["target"] in {item["target"] for item in self.current_contract["current_finite_Source_scope"]["qualified_reference_carriers14"]},
                 "CURRENT_SOFTWARE_UNLISTED_REFERENCE_CARRIER")
        return {key: selected[key] for key in ("bytes", "sha256")}, selected["git_blob"]

    def replay(self):
        from production_owner_bridge_r1.core import document
        self._replay_current_software()
        self.held.replay()
        self.archive.replay()
        need(self.admission.policy.get(IMPLEMENTATION_SELECTOR) == self.reference
             and self.scope == document(self.held.raw[self.reference["relative_path"]])
             and self.policy == document(self.archive.raw[self.archive_ref["relative_path"]]),
             "IMPLEMENTATION_POLICY_RETAINED_DECLARATION_CHANGED")

    def close(self):
        for source in (self.current_sources, self.current_history, self.current_contract_source):
            if source is not None:
                source.__exit__(None, None, None)
        if self.archive is not None:
            self.archive.__exit__(None, None, None)
        if self.held is not None:
            self.held.__exit__(None, None, None)


class DemoContextAdmission:
    def __init__(self):
        self.root = workspace()
        self.port = NormalOwnerPort(mode_id="material_mode", workflow_path="path_a")
        self.held = None
        self.policy = self.policy_ref = None
        self.compatible_record_source = None
        self.compatible_saved_record_policy_refs = []
        self.saved_record_binding_transition_ref = self.saved_record_binding_transition = None
        self.transition_source = self.transition_policy_source = None
        self.saved_software_policy_compatibility_ref = self.saved_software_policy_compatibility = None
        self.software_source = self.software_archive_source = None
        self.implementation_policy = None
        self.saved_record_software_successor_ref = self.saved_record_software_successor = None
        self.record_software_source = self.record_software_archive_source = None

    def _current_software_compatibility(self, root_source, route):
        from production_owner_bridge_r1.core import document
        from production_owner_bridge_r1.retained import RetainedFiles
        active = getattr(self, "implementation_policy", None)
        if active is not None:
            if active.current_contract is None:
                return None
            active._replay_current_software()
            return active
        reference = self.policy.get(IMPLEMENTATION_SELECTOR)
        if reference is None:
            return None
        members = [row for row in root_source["members"] if row["installed_relative_to_workspace"] == reference.get("relative_path")]
        need(len(members) == 1 and all(members[0].get(key) == reference.get(key) for key in ("bytes", "sha256")),
             "IMPLEMENTATION_POLICY_SOURCE_NOT_SELECTED")
        with RetainedFiles(self.root, [reference]) as held:
            schema = document(held.raw[reference["relative_path"]]).get("schema_version")
        if schema == "structure-original-owner-implementation-policy-compatibility-interface/1.0":
            return None
        need(schema == "structure-original-owner-implementation-policy-compatibility-interface/2.0",
             "IMPLEMENTATION_POLICY_CURRENT_ROOT_SCOPE_MISMATCH")
        return ImplementationPolicyCompatibility(self, root_source, route)

    def load(self):
        path = self.root / RUNTIME_RELATIVE / "mas/project_demo_context_r1/root_binding/current_context_expected_binding.json"
        need(path.is_file(), "CURRENT_DEMO_CONTEXT_ORIGINAL_OWNER_USE_NOT_ROOT_BOUND")
        selected = document(path.read_bytes())
        need(set(selected) == {"schema_version", "status", "policy_ref", "root_source"}
             and selected["schema_version"] == "mas-demo-context-expected-binding/1.0"
             and selected["status"] == "active", "DEMO_CONTEXT_EXACT_ROOT_SELECTOR_REQUIRED")
        self.port.base_gate().authority._projection(selected["root_source"])
        ref = selected["policy_ref"]
        need(any(row.get("installed_relative_to_workspace") == ref.get("relative_path") and
                 all(row.get(key) == ref.get(key) for key in ("bytes", "sha256"))
                 for row in selected["root_source"].get("members", [])),
             "DEMO_CONTEXT_POLICY_NOT_IN_EXACT_ROOT_SOURCE")
        self.held = RetainedFiles(self.root, [selected["policy_ref"]])
        self.held.__enter__()
        policy = document(self.held.raw[selected["policy_ref"]["relative_path"]])
        need(policy.get("issuer") == {"owner": "structure_control_plane", "role": "Root", "thread_id": ROOT_THREAD}
             and policy.get("decision") == "accepted_exact_demo_context_original_owner_use"
             and policy.get("current_binding") == self.port.base_gate().admission["current_binding"],
             "DEMO_CONTEXT_GENUINE_CURRENT_ROOT_POLICY_REQUIRED")
        need(policy.get("mode_id") == "material_mode" and policy.get("workflow_path") == "path_a_quick_feedback"
             and policy.get("construction_year_required") is False and policy.get("price_index_required") is False,
             "DEMO_CONTEXT_MODE_PATH_OR_DEFERRED_INDEX_SCOPE_CHANGED")
        self.source = RetainedFiles(self.root, policy["source_files"])
        self.source.__enter__()
        self.policy, self.policy_ref = policy, selected["policy_ref"]
        self._load_saved_record_policy_compatibility(selected["root_source"])
        self._load_saved_record_binding_transition(selected["root_source"])
        self._load_saved_record_software_successor(selected["root_source"])
        self._load_saved_software_policy_compatibility(selected["root_source"])
        if IMPLEMENTATION_SELECTOR in self.policy and self.implementation_policy is None:
            self.implementation_policy = ImplementationPolicyCompatibility(self, selected["root_source"], "Demo")
        self.replay()
        return self

    def _validate_saved_record_software_successor(self, value, archived, held_policy):
        need(type(value) is dict and set(value) == RECORD_SOFTWARE_FIELDS
             and value["schema_version"] == RECORD_SOFTWARE_SCHEMA
             and value["decision"] == "accepted_exact_saved_context_software_only_policy_successor"
             and value["purpose"] == "restore_existing_original_context_only" and value["fixture_only"] is False
             and canonical(value["effects"]) == canonical(TRANSITION_EFFECTS)
             and value["allowed_operations"] == ["read_demo_project_context"],
             "DEMO_CONTEXT_EXACT_RECORD_SOFTWARE_SUCCESSOR_REQUIRED")
        same = ("issuer", "project_id", "owner_scope", "original_store", "mode_id", "workflow_path", "current_binding")
        need(all(value[key] == self.policy[key] == held_policy[key] for key in same),
             "DEMO_CONTEXT_RECORD_SOFTWARE_CURRENT_SCOPE_CHANGED")
        keys, invariant = value["current_policy_invariant_keys"], value["current_policy_invariant_values"]
        allowed_policy_fields = SOFTWARE_POLICY_FIELDS | {"source_files", SOFTWARE_SELECTOR, LINEAGE_SELECTOR,
                                                        IMPLEMENTATION_SELECTOR, RECORD_SOFTWARE_SELECTOR}
        need(all(type(policy) is dict and SOFTWARE_POLICY_FIELDS <= set(policy) <= allowed_policy_fields
                 for policy in (self.policy, held_policy, archived)),
             "DEMO_CONTEXT_RECORD_SOFTWARE_UNKNOWN_POLICY_FIELD")
        need(type(keys) is list and len(keys) == len(SOFTWARE_POLICY_FIELDS) and set(keys) == SOFTWARE_POLICY_FIELDS
             and type(invariant) is dict and set(invariant) == SOFTWARE_POLICY_FIELDS
             and all(canonical({key: policy[key] for key in keys}) == canonical(invariant)
                     for policy in (self.policy, held_policy, archived)),
             "DEMO_CONTEXT_RECORD_SOFTWARE_POLICY_INVARIANT_CHANGED")
        literal = value["saved_literal_policy_ref"]
        need(type(literal) is dict and set(literal) == {"relative_path", "bytes", "sha256"}
             and literal["relative_path"] == self.policy_ref["relative_path"] and literal != self.policy_ref
             and type(literal["bytes"]) is int and literal["bytes"] > 0
             and type(literal["sha256"]) is str and re.fullmatch(r"[0-9a-f]{64}", literal["sha256"]),
             "DEMO_CONTEXT_RECORD_SOFTWARE_LITERAL_POLICY_REQUIRED")
        predicate = value["record_predicate"]
        need(type(predicate) is dict and set(predicate) == RECORD_PREDICATE_FIELDS
             and predicate["record_policy_ref"] == literal and predicate["fixture_only"] is False,
             "DEMO_CONTEXT_RECORD_SOFTWARE_EXACT_PREDICATE_REQUIRED")
        identity, store = predicate["revision_identity"], predicate["owner_store_identity"]
        need(type(identity) is dict and set(identity) == {"context_revision", "mode", "project_id", "session_id", "workflow_path"}
             and identity["mode"] == value["mode_id"] and identity["project_id"] == value["project_id"]
             and identity["session_id"] == value["owner_scope"]["mode_session_id"]
             and identity["workflow_path"] == value["workflow_path"] and type(store) is dict
             and store["owner_scope"] == value["owner_scope"] and store["project_id"] == value["project_id"]
             and all(store[key] == field for key, field in value["original_store"].items()),
             "DEMO_CONTEXT_RECORD_SOFTWARE_RECORD_SCOPE_CHANGED")
        content = value["original_record_content"]
        need(type(content) is dict and set(content) == {"bytes", "sha256", "hash_basis"}
             and type(content["bytes"]) is int and content["bytes"] > 0
             and type(content["sha256"]) is str and re.fullmatch(r"[0-9a-f]{64}", content["sha256"])
             and content["hash_basis"] == "exact_original_Store_record_payload_bytes",
             "DEMO_CONTEXT_RECORD_SOFTWARE_EXACT_ORIGINAL_BYTES_REQUIRED")

    def _load_saved_record_software_successor(self, root_source):
        ref = self.policy.get(RECORD_SOFTWARE_SELECTOR)
        if ref is None:
            return
        ref = self._transition_source_ref(ref, root_source)
        need(ref != self.policy_ref, "DEMO_CONTEXT_RECORD_SOFTWARE_SEPARATE_SOURCE_REQUIRED")
        self.record_software_source = RetainedFiles(self.root, [ref])
        self.record_software_source.__enter__()
        value = document(self.record_software_source.raw[ref["relative_path"]])
        archive_ref = self._transition_source_ref(value["saved_policy_archive_ref"], root_source)
        need(archive_ref["relative_path"] not in (ref["relative_path"], self.policy_ref["relative_path"])
             and all(archive_ref[key] == value["saved_literal_policy_ref"][key] for key in ("bytes", "sha256")),
             "DEMO_CONTEXT_RECORD_SOFTWARE_ARCHIVE_IDENTITY_CHANGED")
        self.record_software_archive_source = RetainedFiles(self.root, [archive_ref])
        self.record_software_archive_source.__enter__()
        archived = document(self.record_software_archive_source.raw[archive_ref["relative_path"]])
        self._validate_saved_record_software_successor(value, archived, document(self.held.raw[self.policy_ref["relative_path"]]))
        self.saved_record_software_successor_ref = copy.deepcopy(ref)
        self.saved_record_software_successor = value

    def _replay_saved_record_software_successor(self, held_policy):
        value = getattr(self, "saved_record_software_successor", None)
        if value is None:
            need(RECORD_SOFTWARE_SELECTOR not in self.policy and RECORD_SOFTWARE_SELECTOR not in held_policy,
                 "DEMO_CONTEXT_RECORD_SOFTWARE_SELECTOR_CHANGED")
            return
        need(self.policy.get(RECORD_SOFTWARE_SELECTOR) == held_policy.get(RECORD_SOFTWARE_SELECTOR)
             == self.saved_record_software_successor_ref, "DEMO_CONTEXT_RECORD_SOFTWARE_SELECTOR_CHANGED")
        self.record_software_source.replay()
        self.record_software_archive_source.replay()
        current = document(self.record_software_source.raw[self.saved_record_software_successor_ref["relative_path"]])
        need(current == value, "DEMO_CONTEXT_RECORD_SOFTWARE_DECLARATION_CHANGED")
        archived = document(self.record_software_archive_source.raw[value["saved_policy_archive_ref"]["relative_path"]])
        self._validate_saved_record_software_successor(value, archived, held_policy)

    def _load_saved_record_policy_compatibility(self, root_source):
        refs = self.policy.get("compatible_saved_record_policy_refs", [])
        need(type(refs) is list and len(refs) <= 1, "DEMO_CONTEXT_EXACT_SAVED_POLICY_REFS_REQUIRED")
        seen = set()
        for ref in refs:
            need(type(ref) is dict and set(ref) == {"relative_path", "bytes", "sha256"}
                 and type(ref["relative_path"]) is str and type(ref["bytes"]) is int and ref["bytes"] > 0
                 and type(ref["sha256"]) is str and re.fullmatch(r"[0-9a-f]{64}", ref["sha256"]),
                 "DEMO_CONTEXT_EXACT_SAVED_POLICY_REFS_REQUIRED")
            relative = PurePosixPath(ref["relative_path"])
            need(not relative.is_absolute() and ".." not in relative.parts and ":" not in ref["relative_path"]
                 and "\\" not in ref["relative_path"] and ref != self.policy_ref and ref["relative_path"] not in seen,
                 "DEMO_CONTEXT_FIXED_DISTINCT_SAVED_POLICY_REF_REQUIRED")
            seen.add(ref["relative_path"])
            need(any(row.get("installed_relative_to_workspace") == ref["relative_path"] and
                     all(row.get(key) == ref[key] for key in ("bytes", "sha256"))
                     for row in root_source.get("members", [])),
                 "DEMO_CONTEXT_SAVED_POLICY_NOT_IN_CURRENT_ROOT_SOURCE")
        self.compatible_saved_record_policy_refs = copy.deepcopy(refs)
        self.compatible_record_source = RetainedFiles(self.root, copy.deepcopy(refs))
        self.compatible_record_source.__enter__()
        for ref in refs:
            saved = document(self.compatible_record_source.raw[ref["relative_path"]])
            need(saved.get("issuer") == self.policy["issuer"] and
                 saved.get("decision") == "accepted_exact_demo_context_original_owner_use"
                 and saved.get("fixture_only") is False and
                 all(saved.get(key) == self.policy.get(key) for key in
                     ("project_id", "owner_scope", "original_store", "mode_id", "workflow_path", "current_binding")),
                 "DEMO_CONTEXT_SAVED_POLICY_BUSINESS_SCOPE_CHANGED")

    @staticmethod
    def _transition_source_ref(ref, root_source):
        need(type(ref) is dict and set(ref) == {"relative_path", "bytes", "sha256"}
             and type(ref["relative_path"]) is str and type(ref["bytes"]) is int and ref["bytes"] > 0
             and type(ref["sha256"]) is str and re.fullmatch(r"[0-9a-f]{64}", ref["sha256"]),
             "DEMO_CONTEXT_EXACT_TRANSITION_SOURCE_REF_REQUIRED")
        relative = PurePosixPath(ref["relative_path"])
        need(not relative.is_absolute() and ".." not in relative.parts and ":" not in ref["relative_path"]
             and "\\" not in ref["relative_path"], "DEMO_CONTEXT_TRANSITION_RELATIVE_SOURCE_REQUIRED")
        matches = [row for row in root_source.get("members", [])
                   if row.get("installed_relative_to_workspace") == ref["relative_path"]]
        need(len(matches) == 1 and all(matches[0].get(key) == ref[key] for key in ("bytes", "sha256")),
             "DEMO_CONTEXT_TRANSITION_NOT_IN_EXACT_CURRENT_ROOT_SOURCE")
        return copy.deepcopy(ref)

    def _load_saved_record_binding_transition(self, root_source):
        ref = self.policy.get("exact_saved_record_binding_transition_ref")
        if ref is None:
            return  # The original equal-binding/singleton compatibility path is unchanged.
        ref = self._transition_source_ref(ref, root_source)
        need(ref != self.policy_ref and ref not in self.compatible_saved_record_policy_refs,
             "DEMO_CONTEXT_TRANSITION_DISTINCT_SOURCE_REF_REQUIRED")
        self.transition_source = RetainedFiles(self.root, [ref])
        self.transition_source.__enter__()
        transition = document(self.transition_source.raw[ref["relative_path"]])
        need(type(transition) is dict and set(transition) == TRANSITION_FIELDS
             and transition["schema_version"] == TRANSITION_SCHEMA
             and transition["decision"] == "accepted_exact_original_saved_context_binding_transition"
             and transition["purpose"] == "restore_existing_original_context_only"
             and transition["fixture_only"] is False
             and canonical(transition["effects"]) == canonical(TRANSITION_EFFECTS),
             "DEMO_CONTEXT_EXACT_ROOT_RESTORE_TRANSITION_REQUIRED")
        same = ("issuer", "project_id", "owner_scope", "original_store", "mode_id", "workflow_path")
        need(all(transition[key] == self.policy[key] for key in same),
             "DEMO_CONTEXT_TRANSITION_CURRENT_BUSINESS_SCOPE_CHANGED")
        old_ref = self._transition_source_ref(transition["historical_policy_ref"], root_source)
        need(old_ref != ref and old_ref != self.policy_ref
             and old_ref not in self.compatible_saved_record_policy_refs,
             "DEMO_CONTEXT_TRANSITION_HISTORICAL_SOURCE_MUST_BE_SEPARATE")
        self.transition_policy_source = RetainedFiles(self.root, [old_ref])
        self.transition_policy_source.__enter__()
        saved = document(self.transition_policy_source.raw[old_ref["relative_path"]])
        need(saved.get("decision") == "accepted_exact_demo_context_original_owner_use"
             and saved.get("fixture_only") is False and all(saved.get(key) == self.policy[key] for key in same),
             "DEMO_CONTEXT_TRANSITION_HISTORICAL_BUSINESS_SCOPE_CHANGED")
        historical, current = transition["historical_binding"], transition["current_binding"]
        need(type(historical) is dict and type(current) is dict
             and type(historical.get("generation")) is int and historical["generation"] == 28
             and type(current.get("generation")) is int and current["generation"] == 29
             and historical == saved.get("current_binding") and current == self.policy["current_binding"],
             "DEMO_CONTEXT_EXACT_G28_G29_TRANSITION_BINDINGS_REQUIRED")
        predicate = transition["record_predicate"]
        need(type(predicate) is dict and set(predicate) == RECORD_PREDICATE_FIELDS
             and predicate["record_policy_ref"] == old_ref and predicate["fixture_only"] is False
             and type(predicate["context_id"]) is str
             and re.fullmatch(r"project-context-demo-sha256:[0-9a-f]{64}", predicate["context_id"])
             and type(predicate["context_revision_hash"]) is str
             and re.fullmatch(r"[0-9a-f]{64}", predicate["context_revision_hash"])
             and predicate["context_revision_id"] == "project-context:sha256:" + predicate["context_revision_hash"],
             "DEMO_CONTEXT_EXACT_TRANSITION_RECORD_PREDICATE_REQUIRED")
        identity, store = predicate["revision_identity"], predicate["owner_store_identity"]
        need(type(identity) is dict and set(identity) == {"context_revision", "mode", "project_id", "session_id", "workflow_path"}
             and type(identity["context_revision"]) is str
             and re.fullmatch(r"context-input:sha256:[0-9a-f]{64}", identity["context_revision"])
             and identity["mode"] == self.policy["mode_id"] and identity["project_id"] == self.policy["project_id"]
             and identity["session_id"] == self.policy["owner_scope"]["mode_session_id"]
             and identity["workflow_path"] == self.policy["workflow_path"]
             and type(store) is dict and set(store) == {"database_path", "device", "inode", "owner_scope", "project_id", "project_scope_sha256"}
             and all(store[key] == self.policy["original_store"][key] for key in ("database_path", "device", "inode"))
             and store["owner_scope"] == self.policy["owner_scope"] and store["project_id"] == self.policy["project_id"]
             and type(store["project_scope_sha256"]) is str and re.fullmatch(r"[0-9a-f]{64}", store["project_scope_sha256"]),
             "DEMO_CONTEXT_TRANSITION_RECORD_OWNER_SCOPE_CHANGED")
        self.saved_record_binding_transition_ref = ref
        self.saved_record_binding_transition = transition

    def _replay_saved_record_binding_transition(self, held_policy):
        selected = self.policy.get("exact_saved_record_binding_transition_ref")
        need(selected == held_policy.get("exact_saved_record_binding_transition_ref")
             == self.saved_record_binding_transition_ref, "DEMO_CONTEXT_TRANSITION_SELECTION_CHANGED")
        if selected is not None:
            self.transition_source.replay()
            self.transition_policy_source.replay()
            need(self.saved_record_binding_transition == document(self.transition_source.raw[selected["relative_path"]]),
                 "DEMO_CONTEXT_TRANSITION_DECLARATION_CHANGED")

    def _load_saved_software_policy_compatibility(self, root_source):
        reference = self.policy.get(SOFTWARE_SELECTOR)
        extension_refs = self.policy.get(LINEAGE_SELECTOR, [])
        need(type(extension_refs) is list, "EXACT_LINEAGE_EXTENSION_REFS_REQUIRED")
        need(reference is not None or not extension_refs, "DEMO_CONTEXT_LINEAGE_REQUIRES_ORIGINAL_INTERFACE")
        if reference is None:
            return
        reference = self._transition_source_ref(reference, root_source)
        self.software_source = RetainedFiles(self.root, [reference])
        self.software_source.__enter__()
        value = document(self.software_source.raw[reference["relative_path"]])
        need(value.get("schema_version") == "structure-exact-saved-demo-software-policy-compatibility-interface/1.0"
             and value.get("decision") == "accepted_exact_original_G29_saved_demo_context_software_policy_successor"
             and value.get("status") == "QUALIFIED_EXACT_PREDECESSOR_SEMANTICS_AND_BOUNDED_SOFTWARE_LINEAGE_NOT_RUNTIME_ACCEPTED"
             and value.get("issuer") == self.policy["issuer"] and value.get("fixture_only") is False
             and value.get("scientific_or_Store_write_permission_created") is False
             and value.get("source_state_id") == self.policy["current_binding"]["state_id"],
             "DEMO_CONTEXT_EXACT_SOFTWARE_COMPATIBILITY_INTERFACE_REQUIRED")
        directory = PurePosixPath(reference["relative_path"]).parent
        original = value["retained_same_byte_policy_copy_ref"]
        literal = value["saved_literal_policy_ref_unchanged"]
        need(all(original[key] == literal[key] == value["original_archived_policy_ref"][key]
                 for key in ("bytes", "sha256"))
             and literal == value["exact_actual_saved_record_predicate"]["record_policy_ref"],
             "DEMO_CONTEXT_SOFTWARE_PREDECESSOR_IDENTITY_CHANGED")
        archive = {"relative_path": str(directory / SOFTWARE_ARCHIVE),
                   "bytes": original["bytes"], "sha256": original["sha256"]}
        addendum = {"relative_path": str(directory / SOFTWARE_ADDENDUM), "bytes": 6620,
                    "sha256": "f0cbdc7aef70e880d980063402873417d9ef10dacd4814fe6948276bf5deacbb"}
        archive_refs = [archive, addendum]
        extension_directory = RUNTIME_RELATIVE + "/mas/project_demo_context_r1/root_binding/owner93_observation_replay_lineage_extension_r1/"
        for extension_ref in extension_refs:
            self._transition_source_ref(extension_ref, root_source)
            need(extension_ref["relative_path"].startswith(extension_directory), "DEMO_CONTEXT_LINEAGE_EXTENSION_SCOPE_CHANGED")
            archive_refs.append(extension_ref)
        need(len({item["relative_path"] for item in archive_refs}) == len(archive_refs), "DEMO_CONTEXT_LINEAGE_EXTENSION_DUPLICATE_REF")
        for item in archive_refs:
            self._transition_source_ref(item, root_source)
        need(archive["relative_path"] not in (literal["relative_path"], self.policy_ref["relative_path"], reference["relative_path"]),
             "DEMO_CONTEXT_SOFTWARE_ARCHIVE_MUST_BE_DISTINCT")
        self.software_archive_source = RetainedFiles(self.root, archive_refs)
        self.software_archive_source.__enter__()
        predecessor = document(self.software_archive_source.raw[archive["relative_path"]])
        addition = document(self.software_archive_source.raw[addendum["relative_path"]])
        fields = value["accepted_original22_policy_invariant_fields"]
        invariant = value["accepted_original22_policy_invariant_value"]
        need(type(fields) is list and len(fields) == 22 and set(fields) == set(invariant) == SOFTWARE_POLICY_FIELDS
             and sha(canonical(invariant)) == value["accepted_original22_policy_invariant_sha256"]
             and set(predecessor) == SOFTWARE_POLICY_FIELDS | {"source_files"}
             and set(self.policy) - {IMPLEMENTATION_SELECTOR} - _validated_record_software_selector_keys(self) == SOFTWARE_POLICY_FIELDS | {"source_files", SOFTWARE_SELECTOR}
                 | ({LINEAGE_SELECTOR} if LINEAGE_SELECTOR in self.policy else set())
             and canonical({key: predecessor[key] for key in fields}) == canonical(invariant)
             == canonical({key: self.policy[key] for key in fields}),
             "DEMO_CONTEXT_SOFTWARE_POLICY_SEMANTICS_CHANGED")
        need(addition.get("schema_version") == "structure-exact-interface-allowed-code-member-addendum/1.0"
             and addition.get("decision") == "accepted_exact_single_frozen_forwarding_Code_member_addition"
             and addition.get("issuer") == value["issuer"]
             and addition.get("authorization_ref") == value["authorization_ref"]
             and addition.get("source_state_id") == value["source_state_id"]
             and any(all(parent.get(key) == reference[key] for key in ("bytes", "sha256"))
                     for parent in addition.get("parent_interface_refs", [])),
             "DEMO_CONTEXT_SOFTWARE_FORWARDING_ADDENDUM_PARENT_CHANGED")
        rule, member = addition["apply_rule"], addition["exact_member"]
        target = RUNTIME_RELATIVE + "/mas/project_demo_context_r1/owner_store.py"
        need(rule["operation"] == "append_one_exact_target_with_frozen_after_pin_condition"
             and rule["amend_json_pointer"] == "/software_lineage/allowed_changed_source_paths"
             and rule["added_target"] == member["target"] == target
             and rule["effective_allowance_requires_exact_frozen_after_pin"] == member["after"]
             and rule["existing_entries_and_all_other_parent_constraints_unchanged"] is True
             and rule["parent_documents_remain_byte_identical"] is True,
             "DEMO_CONTEXT_SOFTWARE_FORWARDING_SCOPE_CHANGED")
        lineage = value["software_lineage"]
        need(lineage["actual_current_Source_qualification_required"] is True
             and lineage["actual_native_clean_Source_commit_and_member_pins_required"] is True
             and lineage["mechanical_current_Code_pin_refresh_delegated_to_original_MAS"] is True
             and lineage["scientific_fact_formula_method_module_unit_quantity_release_or_grant_changes_allowed"] is False
             and lineage["unknown_or_unqualified_Source_rejected"] is True
             and all(type(root_source.get(key)) is str and re.fullmatch(r"[0-9a-f]{40}", root_source[key])
                     for key in ("commit", "tree")), "DEMO_CONTEXT_QUALIFIED_SOFTWARE_SOURCE_REQUIRED")
        old_files = {row["relative_path"]: row for row in predecessor["source_files"]}
        current_files = {row["relative_path"]: row for row in self.policy["source_files"]}
        need(len(old_files) == len(predecessor["source_files"]) and len(current_files) == len(self.policy["source_files"])
             and set(old_files) == set(current_files), "DEMO_CONTEXT_SOFTWARE_SOURCE_SET_CHANGED")
        allowed = lineage["allowed_changed_source_paths"]
        current_software = self._current_software_compatibility(root_source, "Demo")
        forwarding_after = member["after"] if current_software is None else current_software.current_forwarding_after(addendum, member)
        need(type(allowed) is list and len(set(allowed)) == len(allowed) and target not in allowed
             and {key: old_files[target][key] for key in ("bytes", "sha256")} == member["before"]
             and {key: current_files[target][key] for key in ("bytes", "sha256")} == forwarding_after,
             "DEMO_CONTEXT_SOFTWARE_FORWARDING_PIN_CHANGED")
        extension_members = {}
        extension_current_blobs = {}
        for extension_index, extension_ref in enumerate(extension_refs):
            extension = document(self.software_archive_source.raw[extension_ref["relative_path"]])
            extra, rule = extension["exact_added_Code_member"], extension["apply_rule"]
            name = extra["target"]
            current_after, current_blob = ((extra["after_ref"], extra["after_git_blob"]) if current_software is None else
                current_software.current_extension_after(extension_index, extension_ref, extra, rule))
            need(extension.get("schema_version") == "structure-exact-saved-software-lineage-scope-extension/1.0"
                 and extension.get("issuer") == value["issuer"] and extension.get("authorization_ref") == value["authorization_ref"]
                 and extension.get("source_state_id") == value["source_state_id"]
                 and {(row["bytes"], row["sha256"]) for row in extension["original_parent_interface_refs"]}
                     == {(22483, "f6abb93e566e00545594cb5dc9517fec63d2c98ef65660215c294bea35bbf3ee"),
                         (58189, "48e80f0c649fa1615b2a673fc4465020e076e084c6d1b02f0803db18e8ee7800")}
                 and all(extension["existing_forwarding_addendum_ref"][key] == addendum[key] for key in ("bytes", "sha256")),
                 "DEMO_CONTEXT_LINEAGE_EXTENSION_PARENT_CHANGED")
            need(name not in extension_members and name not in set(allowed) | {target}, "DEMO_CONTEXT_LINEAGE_EXTENSION_TARGET_CONFLICT")
            need(rule["operation"] == "compose_one_exact_Code_member_extension_with_both_original_interfaces_and_existing_forwarding_addendum"
                 and rule["amended_json_pointer"] == "/software_lineage/allowed_changed_source_paths"
                 and rule["added_target"] == name and name in old_files and name in current_files
                 and all(old_files[name][key] == extra["before_ref"][key]
                     and current_files[name][key] == current_after[key] and extra["after_ref"][key]
                     == rule["effective_allowance_requires_exact_frozen_after_pin"][key] for key in ("bytes", "sha256")),
                 "DEMO_CONTEXT_LINEAGE_EXTENSION_PIN_CHANGED")
            extension_members[name] = extra
            extension_current_blobs[name] = current_blob
        for name, selected in current_files.items():
            if selected == old_files[name]:
                continue
            need(name in set(allowed) | {target} | set(extension_members) or current_software is not None
                 and current_software.current_target_allowed(name), "DEMO_CONTEXT_SOFTWARE_SOURCE_CHANGE_NOT_ALLOWED:" + name)
            self._transition_source_ref(selected, root_source)
            source = next(row for row in root_source["members"] if row["installed_relative_to_workspace"] == name)
            need(type(source.get("source_path")) is str and source["source_path"]
                 and type(source.get("git_blob")) is str and re.fullmatch(r"[0-9a-f]{40}", source["git_blob"]),
                 "DEMO_CONTEXT_SOFTWARE_SOURCE_ORIGIN_REQUIRED:" + name)
            if name in extension_members:
                need(source["git_blob"] == extension_current_blobs[name], "DEMO_CONTEXT_LINEAGE_SOURCE_BLOB_CHANGED")
        if current_software is not None:
            current_software._replay_current_software()
        self.saved_software_policy_compatibility_ref = reference
        self.saved_software_policy_compatibility = value
        self.software_predecessor_ref, self.software_predecessor = archive, predecessor

    def _replay_saved_software_policy_compatibility(self, held_policy):
        self._replay_saved_record_software_successor(held_policy)
        selected = self.policy.get(SOFTWARE_SELECTOR)
        need(selected == held_policy.get(SOFTWARE_SELECTOR)
             == getattr(self, "saved_software_policy_compatibility_ref", None),
             "DEMO_CONTEXT_SOFTWARE_COMPATIBILITY_SELECTION_CHANGED")
        if selected is not None:
            self.software_source.replay()
            self.software_archive_source.replay()
            need(canonical(self.policy) == canonical(held_policy)
                 and self.saved_software_policy_compatibility == document(self.software_source.raw[selected["relative_path"]])
                 and self.software_predecessor == document(self.software_archive_source.raw[self.software_predecessor_ref["relative_path"]]),
                 "DEMO_CONTEXT_SOFTWARE_COMPATIBILITY_DECLARATION_CHANGED")

    def replay(self):
        need(self.policy is not None, "CURRENT_DEMO_CONTEXT_ORIGINAL_OWNER_USE_NOT_ROOT_BOUND")
        self.held.replay()
        self.source.replay()
        self.compatible_record_source.replay()
        held_policy = document(self.held.raw[self.policy_ref["relative_path"]])
        need(self.compatible_saved_record_policy_refs == self.policy.get("compatible_saved_record_policy_refs", [])
             == held_policy.get("compatible_saved_record_policy_refs", []),
             "DEMO_CONTEXT_SAVED_POLICY_COMPATIBILITY_DECLARATION_CHANGED")
        self._replay_saved_record_binding_transition(held_policy)
        self._replay_saved_software_policy_compatibility(held_policy)
        if getattr(self, "implementation_policy", None) is not None:
            self.implementation_policy.replay()
        self.port.base_gate().replay()
        need(self.policy["current_binding"] == self.port.base_gate().admission["current_binding"],
             "DEMO_CONTEXT_CURRENT_BINDING_CHANGED")

    def permission(self, operation, project):
        self.replay()
        need(operation in self.policy["allowed_operations"] and project["scope"] == self.policy["owner_scope"]
             and project["store"] == self.policy["original_store"] and project["project_id"] == self.policy["project_id"],
             "DEMO_CONTEXT_ORIGINAL_STORE_SCOPE_OR_OPERATION_NOT_BOUND")

    def restore_qualification(self, record_policy_ref, project, *, saved_record_binding=None, saved_record_content=None):
        # Existing restore/save permission boundaries own current authorization.
        # Only historical-policy custody is additional at this record check.
        self.compatible_record_source.replay()
        current = record_policy_ref == self.policy_ref
        implementation = getattr(self, "implementation_policy", None)
        if not current and implementation is not None and record_policy_ref == implementation.baseline["literal_saved_policy_ref"]:
            self.permission("read_demo_project_context", project)
            implementation.replay()
            need("read_demo_project_context" in set(implementation.policy["allowed_operations"]) & set(self.policy["allowed_operations"]),
                 "DEMO_CONTEXT_IMPLEMENTATION_OPERATION_NOT_PERMITTED")
            return {"current_runtime_policy_ref": copy.deepcopy(self.policy_ref), "historical_policy_compatibility_used": True,
                    "implementation_policy_compatibility_ref": copy.deepcopy(implementation.reference),
                    "saved_literal_policy_ref": copy.deepcopy(record_policy_ref),
                    "archived_predecessor_policy_ref": copy.deepcopy(implementation.archive_ref)}
        software = getattr(self, "saved_software_policy_compatibility", None)
        record_successor = getattr(self, "saved_record_software_successor", None)
        if not current and record_successor is not None and record_policy_ref == record_successor["saved_literal_policy_ref"]:
            self.permission("read_demo_project_context", project)
            need(type(saved_record_binding) is dict and set(saved_record_binding) == RECORD_PREDICATE_FIELDS
                 and canonical(saved_record_binding) == canonical(record_successor["record_predicate"]),
                 "DEMO_CONTEXT_RECORD_SOFTWARE_ACTUAL_RECORD_CHANGED")
            need(type(saved_record_content) is dict
                 and canonical(saved_record_content) == canonical(record_successor["original_record_content"]),
                 "DEMO_CONTEXT_RECORD_SOFTWARE_ORIGINAL_BYTES_CHANGED")
            return {"current_runtime_policy_ref": copy.deepcopy(self.policy_ref), "historical_policy_compatibility_used": True,
                    RECORD_SOFTWARE_SELECTOR: copy.deepcopy(self.saved_record_software_successor_ref),
                    "saved_literal_policy_ref": copy.deepcopy(record_policy_ref),
                    "archived_predecessor_policy_ref": copy.deepcopy(record_successor["saved_policy_archive_ref"])}
        if not current and software is not None and record_policy_ref == software["saved_literal_policy_ref_unchanged"]:
            self._replay_saved_software_policy_compatibility(document(self.held.raw[self.policy_ref["relative_path"]]))
            need(self.policy["current_binding"] == self.port.base_gate().admission["current_binding"]
                 and project["scope"] == self.policy["owner_scope"] and project["store"] == self.policy["original_store"]
                 and project["project_id"] == self.policy["project_id"], "DEMO_CONTEXT_SOFTWARE_LIVE_OWNER_SCOPE_CHANGED")
            need(type(saved_record_binding) is dict and set(saved_record_binding) == RECORD_PREDICATE_FIELDS
                 and canonical(saved_record_binding) == canonical(software["exact_actual_saved_record_predicate"]),
                 "DEMO_CONTEXT_SOFTWARE_EXACT_RECORD_PREDICATE_CHANGED")
            need(type(saved_record_content) is dict
                 and canonical(saved_record_content) == canonical(software["original_record_content"]),
                 "DEMO_CONTEXT_SOFTWARE_ORIGINAL_RECORD_CONTENT_CHANGED")
            return {"current_runtime_policy_ref": copy.deepcopy(self.policy_ref), "historical_policy_compatibility_used": True,
                    SOFTWARE_SELECTOR: copy.deepcopy(self.saved_software_policy_compatibility_ref),
                    "saved_literal_policy_ref": copy.deepcopy(record_policy_ref),
                    "archived_predecessor_policy_ref": copy.deepcopy(self.software_predecessor_ref)}
        if (not current and record_policy_ref not in self.compatible_saved_record_policy_refs
                and saved_record_binding is not None and self.saved_record_binding_transition is not None):
            transition = self.saved_record_binding_transition
            self._replay_saved_record_binding_transition(document(self.held.raw[self.policy_ref["relative_path"]]))
            need(transition["current_binding"] == self.policy["current_binding"]
                 == self.port.base_gate().admission["current_binding"]
                 and project["scope"] == self.policy["owner_scope"]
                 and project["store"] == self.policy["original_store"] and project["project_id"] == self.policy["project_id"],
                 "DEMO_CONTEXT_TRANSITION_LIVE_CURRENT_OR_OWNER_SCOPE_CHANGED")
            need(record_policy_ref == transition["historical_policy_ref"], "DEMO_CONTEXT_TRANSITION_SAVED_POLICY_REF_CHANGED")
            need(type(saved_record_binding) is dict and set(saved_record_binding) == RECORD_PREDICATE_FIELDS,
                 "DEMO_CONTEXT_TRANSITION_ACTUAL_RECORD_METADATA_REQUIRED")
            for field in sorted(RECORD_PREDICATE_FIELDS):
                need(canonical(saved_record_binding[field]) == canonical(transition["record_predicate"][field]),
                     "DEMO_CONTEXT_EXACT_TRANSITION_RECORD_MISMATCH:" + field)
            return {"current_runtime_policy_ref": copy.deepcopy(self.policy_ref),
                    "historical_policy_compatibility_used": True,
                    "exact_saved_record_binding_transition_ref": copy.deepcopy(self.saved_record_binding_transition_ref)}
        need(current or any(record_policy_ref == ref for ref in self.compatible_saved_record_policy_refs),
             "DEMO_CONTEXT_SAVED_RECORD_POLICY_NOT_CURRENT_OR_COMPATIBLE")
        return {"current_runtime_policy_ref": copy.deepcopy(self.policy_ref),
                "historical_policy_compatibility_used": not current}

    def close(self):
        for name in ("record_software_archive_source", "record_software_source"):
            held = getattr(self, name, None)
            if held is not None:
                held.__exit__(None, None, None)
        if getattr(self, "implementation_policy", None) is not None:
            self.implementation_policy.close()
        if getattr(self, "software_archive_source", None) is not None:
            self.software_archive_source.__exit__(None, None, None)
        if getattr(self, "software_source", None) is not None:
            self.software_source.__exit__(None, None, None)
        if self.transition_policy_source is not None:
            self.transition_policy_source.__exit__(None, None, None)
        if self.transition_source is not None:
            self.transition_source.__exit__(None, None, None)
        if self.compatible_record_source is not None:
            self.compatible_record_source.__exit__(None, None, None)
        if getattr(self, "source", None) is not None:
            self.source.__exit__(None, None, None)
        if self.held is not None:
            self.held.__exit__(None, None, None)
        self.port.finish()
