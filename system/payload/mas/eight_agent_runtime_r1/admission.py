"""Exact Root-owned installation and original-Store authority; no self-activation."""
from __future__ import annotations

import copy
import hashlib
import json
import re
from pathlib import Path, PurePosixPath

SOFTWARE_SCOPE_SHA256 = "48e80f0c649fa1615b2a673fc4465020e076e084c6d1b02f0803db18e8ee7800"
SOFTWARE_RUN_ID = "mas-agent-run:sha256:ad7818cc91fd3591f10562ea0f4285396477dd732ef59a29cc889ca4dce44fad"
SOFTWARE_ADDENDUM_SHA256 = "f0cbdc7aef70e880d980063402873417d9ef10dacd4814fe6948276bf5deacbb"
LINEAGE_SELECTOR = "exact_saved_software_lineage_extension_refs"
IMPLEMENTATION_SELECTOR = "implementation_policy_compatibility_ref"


def need(condition, reason):
    if not condition:
        raise ValueError(reason)


def _retained_document(raw, previous, decoder):
    """Reuse parsing of identical bytes; every current custody check still runs."""
    if previous is None or previous[0] is not raw:
        from .task_context import frozen_json
        previous = raw, frozen_json(decoder(raw))
    return previous


class ImplementationPolicyCompatibility:
    """Two finite policy baselines; no record read or execution authority."""
    def __init__(self, admission, root_source, route):
        from production_owner_bridge_r1.core import document, RUNTIME_RELATIVE
        from production_owner_bridge_r1.retained import RetainedFiles
        from .contracts import canonical_json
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
        early = getattr(admission, "_software_implementation_source", None)
        if early is None:
            self.held = RetainedFiles(admission.root, [self.reference])
            self.held.__enter__()
        else:
            need(early.references == [self.reference], "IMPLEMENTATION_POLICY_EARLY_SELECTION_CHANGED")
            self.held = early
            admission._software_implementation_source = None
            self.held.replay()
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
        need(set(admission.policy) - {IMPLEMENTATION_SELECTOR} == set(self.policy)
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
        self._scope_document = _retained_document(self.held.raw[self.reference["relative_path"]],
            getattr(self, "_scope_document", None), document)
        self._policy_document = _retained_document(self.archive.raw[self.archive_ref["relative_path"]],
            getattr(self, "_policy_document", None), document)
        need(self.admission.policy.get(IMPLEMENTATION_SELECTOR) == self.reference
             and self.scope == self._scope_document[1]
             and self.policy == self._policy_document[1],
             "IMPLEMENTATION_POLICY_RETAINED_DECLARATION_CHANGED")

    def close(self):
        for source in (self.current_sources, self.current_history, self.current_contract_source):
            if source is not None:
                source.__exit__(None, None, None)
        if self.archive is not None:
            self.archive.__exit__(None, None, None)
        if self.held is not None:
            self.held.__exit__(None, None, None)


class EightAgentAdmission:
    def __init__(self):
        from production_owner_bridge_r1.core import workspace
        from production_owner_bridge_r1.owner_port import NormalOwnerPort
        self.root = workspace()
        self.port = NormalOwnerPort(mode_id="material_mode", workflow_path="path_b")
        self.capability = object()
        self.policy = self.policy_ref = self.qualification_ref = None
        self.held = self.sources = None
        self.history_sources = None
        self._historical_run_bindings = []
        self.start_read_sources = None
        self._start_disposition_grants = []
        self.software_sources = None
        self._software_implementation_source = None
        self._software_addition_sources = []
        self._software_scope = self._software_predecessor = None
        self._software_header_observations = {}
        self._software_chain_matches = {}
        self.implementation_policy = None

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
        from production_owner_bridge_r1.core import RUNTIME_RELATIVE, ROOT_THREAD
        from production_owner_bridge_r1.retained import RetainedFiles
        installed = self.root / RUNTIME_RELATIVE / "mas/eight_agent_runtime_r1"
        need(Path(__file__).resolve().parent == installed.resolve(), "EIGHT_AGENT_NOT_INSTALLED_AT_BOUND_ORIGIN")
        selector = installed / "root_binding/expected_binding.json"
        need(selector.is_file(), "EIGHT_AGENT_OWNER_BINDING_REQUIRED")
        selected = json.loads(selector.read_bytes())
        need(set(selected) == {"schema_version", "policy_ref", "root_source"}
             and selected["schema_version"] == "mas-eight-agent-expected-binding/1.0",
             "EIGHT_AGENT_EXACT_SELECTOR_REQUIRED")
        gate = self.port.base_gate()
        gate.authority._projection(selected["root_source"])
        ref = selected["policy_ref"]
        need(any(row.get("installed_relative_to_workspace") == ref.get("relative_path")
                 and all(row.get(key) == ref.get(key) for key in ("bytes", "sha256"))
                 for row in selected["root_source"].get("members", [])), "EIGHT_AGENT_POLICY_NOT_ROOT_MEMBER")
        self.held = RetainedFiles(self.root, [ref])
        self.held.__enter__()
        policy = json.loads(self.held.raw[ref["relative_path"]])
        need(policy.get("issuer") == {"owner": "structure_control_plane", "role": "Root", "thread_id": ROOT_THREAD}
             and policy.get("decision") == "accepted_exact_eight_agent_path_b_original_owner_use"
             and policy.get("fixture_only") is False
             and policy.get("current_binding") == gate.admission["current_binding"], "EIGHT_AGENT_CURRENT_ROOT_POLICY_REQUIRED")
        need(policy.get("mode_id") == "material_mode" and policy.get("workflow_path") == "path_b"
             and policy.get("formal_search_enabled") is False and policy.get("LLM_execution") is False,
             "EIGHT_AGENT_MODE_PATH_EXECUTION_BOUNDARY")
        from .roles import ROLE_REGISTRY
        need(policy.get("role_mapping") == {key: list(value.responsibility_ids) for key, value in ROLE_REGISTRY.items()},
             "EIGHT_AGENT_EXACT_EIGHT_ROLE_MAPPING_REQUIRED")
        self.sources = RetainedFiles(self.root, policy["source_files"])
        self.sources.__enter__()
        for name in ("__init__.py", "admission.py", "contracts.py", "roles.py", "coordinator.py", "owner_store.py", "owner_port.py", "outcomes.py", "service.py", "transport.py", "api.py", "runner.py", "api_launcher.py", "freeze_operation_read.py"):
            relative = RUNTIME_RELATIVE + "/mas/eight_agent_runtime_r1/" + name
            need(relative in self.sources.raw, "EIGHT_AGENT_SOURCE_COVERAGE_REQUIRED:" + name)
        self.policy, self.policy_ref, self.qualification_ref = policy, copy.deepcopy(ref), copy.deepcopy(ref)
        self._load_historical_run_bindings(selected["root_source"])
        self._load_start_disposition_grants(selected["root_source"])
        self._load_software_successor(selected["root_source"])
        if IMPLEMENTATION_SELECTOR in self.policy and self.implementation_policy is None:
            self.implementation_policy = ImplementationPolicyCompatibility(self, selected["root_source"], "B")
        self.replay()
        return self

    def replay(self):
        need(self.policy is not None, "EIGHT_AGENT_OWNER_BINDING_REQUIRED")
        self.held.replay()
        self.sources.replay()
        if self.history_sources is not None:
            self.history_sources.replay()
        if self.start_read_sources is not None:
            self.start_read_sources.replay()
        if self.software_sources is not None:
            self.software_sources.replay()
        if getattr(self, "_software_implementation_source", None) is not None:
            self._software_implementation_source.replay()
        for source in getattr(self, "_software_addition_sources", []):
            source.replay()
        if getattr(self, "implementation_policy", None) is not None:
            self.implementation_policy.replay()
        self.port.base_gate().replay()
        self._policy_document = _retained_document(self.held.raw[self.policy_ref["relative_path"]],
            getattr(self, "_policy_document", None), json.loads)
        need(self._policy_document[1] == self.policy
             and self.policy["current_binding"] == self.port.base_gate().admission["current_binding"],
             "EIGHT_AGENT_CURRENT_POLICY_CHANGED")
        need(self._historical_run_bindings == self.policy.get("historical_run_bindings", []),
             "EIGHT_AGENT_HISTORICAL_BINDING_LIST_CHANGED")
        need(self._start_disposition_grants == self.policy.get("pending_start_disposition_reads", []),
             "EIGHT_AGENT_START_READ_GRANT_LIST_CHANGED")

    def _load_start_disposition_grants(self, root_source):
        """Root members name exact saved commands; this grants SELECT only."""
        from production_owner_bridge_r1.core import document
        from production_owner_bridge_r1.retained import RetainedFiles
        from .contracts import validate_command, sha256_json
        rows = self.policy.get("pending_start_disposition_reads", [])
        need(type(rows) is list, "EIGHT_AGENT_START_READ_GRANT_LIST_REQUIRED")
        refs, seen = {}, set()
        for row in rows:
            need(type(row) is dict and set(row) == {"schema_version", "request_id", "run_id",
                 "command_sha256", "command_ref", "owner_scope", "freeze_ref"}
                 and row["schema_version"] == "mas-agent-start-disposition-grant/1.0"
                 and type(row["request_id"]) is str and bool(row["request_id"].strip())
                 and type(row["command_sha256"]) is str and re.fullmatch(r"[0-9a-f]{64}", row["command_sha256"])
                 and row["run_id"] == "mas-agent-run:sha256:" + row["command_sha256"]
                 and row["request_id"] not in seen,
                 "EIGHT_AGENT_EXACT_START_READ_GRANT_REQUIRED")
            seen.add(row["request_id"])
            need(row["owner_scope"] in self.policy.get("owner_scopes", [self.policy["owner_scope"]]),
                 "EIGHT_AGENT_START_READ_OWNER_SCOPE_MISMATCH")
            ref = row["command_ref"]
            need(type(ref) is dict and set(ref) == {"relative_path", "bytes", "sha256"}
                 and type(ref["relative_path"]) is str and ref["relative_path"]
                 and not ref["relative_path"].startswith("/") and ":" not in ref["relative_path"]
                 and "\\" not in ref["relative_path"]
                 and all(part not in {"", ".", ".."} for part in ref["relative_path"].split("/"))
                 and type(ref["bytes"]) is int and ref["bytes"] > 0
                 and type(ref["sha256"]) is str and re.fullmatch(r"[0-9a-f]{64}", ref["sha256"]),
                 "EIGHT_AGENT_EXACT_START_COMMAND_REF_REQUIRED")
            need(any(member.get("installed_relative_to_workspace") == ref["relative_path"]
                     and all(member.get(key) == ref[key] for key in ("bytes", "sha256"))
                     for member in root_source.get("members", [])),
                 "EIGHT_AGENT_START_COMMAND_NOT_ROOT_MEMBER")
            need(ref["relative_path"] not in refs or refs[ref["relative_path"]] == ref,
                 "EIGHT_AGENT_START_COMMAND_REF_CONFLICT")
            refs[ref["relative_path"]] = ref
        if refs:
            self.start_read_sources = RetainedFiles(self.root, list(refs.values()))
            self.start_read_sources.__enter__()
        self._start_disposition_grants = copy.deepcopy(rows)
        for row in rows:
            command = validate_command(document(self.start_read_sources.raw[row["command_ref"]["relative_path"]]))
            need(command["request_id"] == row["request_id"] and sha256_json(command) == row["command_sha256"]
                 and command["freeze_ref"] == row["freeze_ref"] and command["mode_id"] == row["owner_scope"]["mode_id"]
                 and command["freeze_ref"]["identity"] == {key: row["owner_scope"][key]
                     for key in ("mode_id", "case_id", "mode_session_id")},
                 "EIGHT_AGENT_SAVED_START_COMMAND_GRANT_MISMATCH")

    def pending_start_disposition_commands(self):
        from production_owner_bridge_r1.core import document
        self.replay()
        return [{"grant": copy.deepcopy(row), "command": document(
            self.start_read_sources.raw[row["command_ref"]["relative_path"]])}
            for row in self._start_disposition_grants]

    def verify_agent_start_disposition_grant(self, entry, command, capability):
        from .contracts import canonical_json, sha256_json, validate_command
        self.verify_agent_run_store_binding(entry, capability)
        command = validate_command(command)
        matches = [row for row in self.pending_start_disposition_commands()
                   if row["grant"]["request_id"] == command["request_id"]]
        need(len(matches) == 1, "EIGHT_AGENT_START_READ_NOT_EXACTLY_GRANTED")
        saved, grant = matches[0]["command"], matches[0]["grant"]
        need(canonical_json(command) == canonical_json(saved)
             and sha256_json(command) == grant["command_sha256"]
             and entry.project["scope"] == grant["owner_scope"],
             "EIGHT_AGENT_START_READ_COMMAND_OR_SCOPE_MISMATCH")
        return copy.deepcopy(grant)

    def _load_historical_run_bindings(self, root_source):
        """Retain exact old policy bytes as history; never load their old code."""
        from production_owner_bridge_r1.core import ROOT_THREAD, document
        from production_owner_bridge_r1.retained import RetainedFiles
        rows = self.policy.get("historical_run_bindings", [])
        need(type(rows) is list, "EIGHT_AGENT_EXACT_HISTORICAL_BINDING_LIST_REQUIRED")
        allowed = {"create_agent_run", "read_agent_run", "append_agent_run_event", "recover_agent_runs", "cancel_agent_run"}
        references, seen = {}, set()
        for row in rows:
            need(type(row) is dict and set(row) == {"schema_version", "run_id", "command_sha256", "owner_scope",
                 "freeze_ref", "saved_owner_binding", "saved_command_binding", "allowed_operations"}
                 and row["schema_version"] == "mas-agent-run-historical-binding/1.0"
                 and type(row["command_sha256"]) is str and re.fullmatch(r"[0-9a-f]{64}", row["command_sha256"])
                 and row["run_id"] == "mas-agent-run:sha256:" + row["command_sha256"] and row["run_id"] not in seen,
                 "EIGHT_AGENT_EXACT_HISTORICAL_RUN_ID_REQUIRED")
            seen.add(row["run_id"])
            need(row["owner_scope"] in self.policy.get("owner_scopes", [self.policy["owner_scope"]]),
                 "EIGHT_AGENT_HISTORICAL_OWNER_SCOPE_MISMATCH")
            owner, command = row["saved_owner_binding"], row["saved_command_binding"]
            need(type(owner) is dict and set(owner) == {"owner_scope", "policy_ref", "qualification_ref"}
                 and type(command) is dict and set(command) == {*owner, "freeze_ref"}
                 and owner["owner_scope"] == row["owner_scope"]
                 and command == {**owner, "freeze_ref": row["freeze_ref"]}
                 and owner["qualification_ref"] == owner["policy_ref"],
                 "EIGHT_AGENT_EXACT_SAVED_HISTORICAL_BINDINGS_REQUIRED")
            ref = owner["policy_ref"]
            need(type(ref) is dict and set(ref) == {"relative_path", "bytes", "sha256"}
                 and type(ref["relative_path"]) is str and ref["relative_path"]
                 and not ref["relative_path"].startswith("/") and ":" not in ref["relative_path"]
                 and "\\" not in ref["relative_path"]
                 and all(part not in {"", ".", ".."} for part in ref["relative_path"].split("/"))
                 and type(ref["bytes"]) is int and ref["bytes"] > 0
                 and type(ref["sha256"]) is str and re.fullmatch(r"[0-9a-f]{64}", ref["sha256"]),
                 "EIGHT_AGENT_EXACT_HISTORICAL_POLICY_REF_REQUIRED")
            need(any(member.get("installed_relative_to_workspace") == ref["relative_path"]
                     and all(member.get(key) == ref[key] for key in ("bytes", "sha256"))
                     for member in root_source.get("members", [])), "EIGHT_AGENT_HISTORICAL_POLICY_NOT_ROOT_MEMBER")
            key = ref["relative_path"]
            need(key not in references or references[key] == ref, "EIGHT_AGENT_HISTORICAL_POLICY_REF_CONFLICT")
            references[key] = ref
            operations = row["allowed_operations"]
            need(type(operations) is list and operations and all(type(op) is str and op in allowed for op in operations)
                 and len(operations) == len(set(operations)), "EIGHT_AGENT_HISTORICAL_OPERATION_SCOPE_REQUIRED")
            freeze = row["freeze_ref"]
            need(type(freeze) is dict and set(freeze) == {"freeze_id", "sha256", "record_sha256", "identity"}
                 and all(type(freeze[key]) is str and re.fullmatch(r"[0-9a-f]{64}", freeze[key])
                         for key in ("freeze_id", "sha256", "record_sha256"))
                 and freeze["identity"] == {key: row["owner_scope"][key] for key in ("mode_id", "case_id", "mode_session_id")},
                 "EIGHT_AGENT_EXACT_HISTORICAL_FREEZE_REQUIRED")
        if references:
            self.history_sources = RetainedFiles(self.root, list(references.values()))
            self.history_sources.__enter__()
            for row in rows:
                ref = row["saved_owner_binding"]["policy_ref"]
                old = document(self.history_sources.raw[ref["relative_path"]])
                need(old.get("issuer") == {"owner": "structure_control_plane", "role": "Root", "thread_id": ROOT_THREAD}
                     and old.get("decision") == "accepted_exact_eight_agent_path_b_original_owner_use"
                     and old.get("fixture_only") is False and old.get("mode_id") == "material_mode"
                     and old.get("workflow_path") == "path_b" and old.get("formal_search_enabled") is False
                     and old.get("LLM_execution") is False and old.get("original_store") == self.policy["original_store"]
                     and old.get("project_id") == self.policy["project_id"] and old.get("role_mapping") == self.policy["role_mapping"]
                     and row["owner_scope"] in old.get("owner_scopes", [old.get("owner_scope")])
                     and set(row["allowed_operations"]) <= set(old["allowed_operations"]) & set(self.policy["allowed_operations"]),
                     "EIGHT_AGENT_HISTORICAL_POLICY_SCOPE_MISMATCH")
        self._historical_run_bindings = copy.deepcopy(rows)

    def verify_saved_agent_run_binding(self, entry, run_id, command, saved_owner_binding,
                                      saved_command_binding, operation, capability):
        """Authorize this saved binding only under the still-current authority."""
        from .contracts import canonical_json, validate_command
        current = self.verify_agent_run_store_binding(entry, capability)
        command = validate_command(command)
        digest = hashlib.sha256(canonical_json(command).encode("utf-8")).hexdigest()
        implementation = getattr(self, "implementation_policy", None)
        if implementation is not None and saved_owner_binding.get("policy_ref") == implementation.baseline["literal_saved_policy_ref"]:
            implementation.replay()
            literal = implementation.baseline["literal_saved_policy_ref"]
            expected = {**current, "policy_ref": literal, "qualification_ref": literal}
            # The original Store has already validated the current command/freeze.
            need(run_id == "mas-agent-run:sha256:" + digest and saved_owner_binding == expected
                 and saved_command_binding == {**expected, "freeze_ref": command["freeze_ref"]}
                 and operation in set(implementation.policy["allowed_operations"]) & set(self.policy["allowed_operations"]),
                 "EIGHT_AGENT_IMPLEMENTATION_SAVED_BINDING_MISMATCH")
            return {"owner_binding": copy.deepcopy(saved_owner_binding), "command_binding": copy.deepcopy(saved_command_binding)}
        if run_id == SOFTWARE_RUN_ID and self._software_scope is not None:
            return self._verify_software_saved_binding(entry, run_id, command, saved_owner_binding,
                                                      saved_command_binding, operation)
        matches = [row for row in self._historical_run_bindings if row["run_id"] == run_id]
        need(len(matches) == 1, "EIGHT_AGENT_SAVED_RUN_NOT_EXACTLY_QUALIFIED")
        row = matches[0]
        need(row["command_sha256"] == digest and row["owner_scope"] == entry.project["scope"]
             and row["freeze_ref"] == command["freeze_ref"] and row["saved_owner_binding"] == saved_owner_binding
             and row["saved_command_binding"] == saved_command_binding
             and operation in row["allowed_operations"], "EIGHT_AGENT_SAVED_RUN_BINDING_MISMATCH")
        return {"owner_binding": copy.deepcopy(row["saved_owner_binding"]),
                "command_binding": copy.deepcopy(row["saved_command_binding"])}

    def verify_agent_run_store_binding(self, entry, capability):
        need(capability is self.capability, "EIGHT_AGENT_OWNED_CAPABILITY_REQUIRED")
        self.replay()
        project = entry.project
        need(project["scope"] in self.policy.get("owner_scopes", [self.policy["owner_scope"]]) and project["store"] == self.policy["original_store"]
             and project["project_id"] == self.policy["project_id"], "EIGHT_AGENT_ORIGINAL_STORE_SCOPE_MISMATCH")
        need(set(self.policy["allowed_operations"]) == {"create_agent_run", "read_agent_run", "append_agent_run_event", "recover_agent_runs", "cancel_agent_run"},
             "EIGHT_AGENT_OPERATION_SCOPE_MISMATCH")
        return {"owner_scope": copy.deepcopy(project["scope"]), "policy_ref": copy.deepcopy(self.policy_ref),
                "qualification_ref": copy.deepcopy(self.qualification_ref)}

    def verify_agent_run_command(self, command, freeze, capability):
        need(capability is self.capability, "EIGHT_AGENT_OWNED_CAPABILITY_REQUIRED")
        self.replay()
        ref = command["freeze_ref"]
        need(command["mode_id"] == self.policy["mode_id"] and command["workflow_path"] == "path_b", "EIGHT_AGENT_MODE_OR_PATH_MISMATCH")
        need(freeze.get("accepted_saved_by_original_owner") is True and freeze.get("fixture_only") is False
             and freeze.get("freeze_id") == ref["freeze_id"] and freeze.get("input_sha256") == ref["sha256"]
             and freeze.get("saved_record_sha256") == ref["record_sha256"], "EIGHT_AGENT_EXACT_ACCEPTED_FREEZE_REQUIRED")
        actual = freeze["actual_inputs"]
        frozen_scope = {key: actual[key] for key in self.policy["owner_scope"]}
        frozen_scope["path_id"] = "Path_A"
        need(frozen_scope in self.policy.get("owner_scopes", [self.policy["owner_scope"]])
             and ref["identity"] == {key: actual[key] for key in ("mode_id", "case_id", "mode_session_id")},
             "EIGHT_AGENT_FREEZE_SCOPE_MISMATCH")
        need(command["goals"] == ["sustainability_screening"], "EIGHT_AGENT_SUPPORTED_GOAL_REQUIRED")
        need(len(command["instance_refs"]) == 1, "EIGHT_AGENT_FIRST_DELIVERY_SINGLE_FROZEN_INSTANCE_REQUIRED")
        instance = command["instance_refs"][0]
        permitted = {"component_id": instance["component_id"], "instance_id": instance["instance_id"],
                     "document_id": instance["identity_binding"]["document_id"]}
        need(permitted in self.policy["instance_scopes"], "EIGHT_AGENT_INSTANCE_NOT_QUALIFIED")
        need(actual.get("instance_refs") == command["instance_refs"], "EIGHT_AGENT_FREEZE_INSTANCE_MISMATCH")
        if self._software_scope is not None and command == self._software_scope["exact_diagnostic_grant_predicate"]["exact_original_command"]:
            from .freeze_operation_read import freeze_binding
            need(freeze_binding(actual) == self._software_scope["exact_diagnostic_grant_predicate"]["exact_freeze_binding"],
                 "EIGHT_AGENT_EXACT_SOFTWARE_FREEZE_CONTENT_MISMATCH")
        return {"owner_scope": copy.deepcopy(frozen_scope), "policy_ref": copy.deepcopy(self.policy_ref),
                "qualification_ref": copy.deepcopy(self.qualification_ref), "freeze_ref": copy.deepcopy(ref)}

    def _load_software_successor(self, root_source):
        """Exact Root interface and immutable prior software; no saved fact inferred."""
        from production_owner_bridge_r1.core import document, pin
        from production_owner_bridge_r1.retained import RetainedFiles
        from .contracts import canonical_json
        selection = self.policy.get("exact_saved_software_successor")
        extension_refs = self.policy.get(LINEAGE_SELECTOR, [])
        need(type(extension_refs) is list, "EXACT_LINEAGE_EXTENSION_REFS_REQUIRED")
        need(selection is not None or not extension_refs, "EIGHT_AGENT_LINEAGE_REQUIRES_ORIGINAL_INTERFACE")
        if selection is None:
            return
        keys = {"scope_ref", "predecessor_policy_copy_ref", "predecessor_source_manifest_copy_ref", "allowed_member_addendum_ref"}
        need(type(selection) is dict and set(selection) == keys, "EIGHT_AGENT_EXACT_SOFTWARE_SELECTOR_REQUIRED")
        refs = [selection[key] for key in sorted(keys)] + [self.policy["source_manifest_ref"]]
        if extension_refs:
            from production_owner_bridge_r1.core import RUNTIME_RELATIVE
            extension_directory = RUNTIME_RELATIVE + "/mas/eight_agent_runtime_r1/root_binding/owner93_observation_replay_lineage_extension_r1/"
            need(all(type(ref) is dict and type(ref.get("relative_path")) is str
                 and ref["relative_path"].startswith(extension_directory) for ref in extension_refs),
                 "EIGHT_AGENT_LINEAGE_EXTENSION_SCOPE_CHANGED")
            refs.extend(extension_refs)
        need(len({ref["relative_path"] for ref in refs}) == len(refs), "EIGHT_AGENT_LINEAGE_EXTENSION_DUPLICATE_REF")
        members = {row["installed_relative_to_workspace"]: row for row in root_source["members"]}
        for ref in refs:
            need(type(ref) is dict and set(ref) == {"relative_path", "bytes", "sha256"} and
                 ref["relative_path"] in members and all(ref[key] == members[ref["relative_path"]][key]
                     for key in ("bytes", "sha256")), "EIGHT_AGENT_SOFTWARE_SOURCE_NOT_SELECTED")
        need(selection["scope_ref"]["sha256"] == SOFTWARE_SCOPE_SHA256, "EIGHT_AGENT_EXACT_SOFTWARE_ROOT_REQUIRED")
        need(selection["allowed_member_addendum_ref"]["sha256"] == SOFTWARE_ADDENDUM_SHA256,
             "EIGHT_AGENT_EXACT_SOFTWARE_ADDENDUM_REQUIRED")
        held = RetainedFiles(self.root, refs)
        held.__enter__()
        self.software_sources = held
        scope = document(held.raw[selection["scope_ref"]["relative_path"]])
        addendum = document(held.raw[selection["allowed_member_addendum_ref"]["relative_path"]])
        predecessor_raw = held.raw[selection["predecessor_policy_copy_ref"]["relative_path"]]
        predecessor = document(predecessor_raw)
        prior_manifest_raw = held.raw[selection["predecessor_source_manifest_copy_ref"]["relative_path"]]
        current_manifest = document(held.raw[self.policy["source_manifest_ref"]["relative_path"]])
        prior_manifest = document(prior_manifest_raw)
        need(scope.get("schema_version") == "structure-exact-original-agent-run-owner-diagnostic-and-software-successor-scope/1.0"
             and scope.get("decision") == "accepted_original_owner_exact_saved_header_diagnostic_and_software_successor_rule_only"
             and scope.get("run_id") == SOFTWARE_RUN_ID and scope.get("fixture_only") is False,
             "EIGHT_AGENT_SOFTWARE_ROOT_SCOPE_MISMATCH")
        need(pin(predecessor_raw) == {key: scope["actual_predecessor_policy_identity"][key] for key in ("bytes", "sha256")}
             and pin(prior_manifest_raw) == {key: predecessor["source_manifest_ref"][key] for key in ("bytes", "sha256")},
             "EIGHT_AGENT_SOFTWARE_PREDECESSOR_BYTES_MISMATCH")
        fields = scope["accepted_original_policy_invariant_fields"]
        expected = scope["accepted_original_policy_invariant_values"]
        need(set(fields) == set(expected) and hashlib.sha256(canonical_json(expected).encode("utf-8")).hexdigest() ==
             scope["accepted_original_policy_invariant_sha256"], "EIGHT_AGENT_SOFTWARE_INVARIANT_SEAL_MISMATCH")
        need(set(predecessor) == set(fields) | {"source_files", "source_manifest_ref"} and
             set(self.policy) - {IMPLEMENTATION_SELECTOR} == set(predecessor) | {"exact_saved_software_successor"}
                 | ({LINEAGE_SELECTOR} if LINEAGE_SELECTOR in self.policy else set()) and
             {key: predecessor[key] for key in fields} == expected == {key: self.policy[key] for key in fields},
             "EIGHT_AGENT_SOFTWARE_POLICY_INVARIANT_MISMATCH")
        allowed = set(scope["software_lineage"]["allowed_changed_source_paths"])
        need(addendum.get("schema_version") == "structure-exact-interface-allowed-code-member-addendum/1.0" and
             addendum.get("decision") == "accepted_exact_single_frozen_forwarding_Code_member_addition" and
             addendum.get("issuer") == scope.get("issuer") and addendum.get("authorization_ref") == scope.get("authorization_ref") and
             addendum.get("source_state_id") == scope.get("source_state_id") and any(
                 row.get("bytes") == selection["scope_ref"]["bytes"] and row.get("sha256") == SOFTWARE_SCOPE_SHA256
                 for row in addendum.get("parent_interface_refs", [])), "EIGHT_AGENT_SOFTWARE_ADDENDUM_PARENT_MISMATCH")
        extra = addendum["exact_member"]
        need(addendum["apply_rule"]["operation"] == "append_one_exact_target_with_frozen_after_pin_condition" and
             addendum["apply_rule"]["amend_json_pointer"] == "/software_lineage/allowed_changed_source_paths" and
             addendum["apply_rule"]["added_target"] == extra["target"] and
             addendum["apply_rule"]["effective_allowance_requires_exact_frozen_after_pin"] == extra["after"],
             "EIGHT_AGENT_SOFTWARE_ADDENDUM_RULE_MISMATCH")
        current_software = self._current_software_compatibility(root_source, "B")
        forwarding_after = extra["after"] if current_software is None else current_software.current_forwarding_after(selection["allowed_member_addendum_ref"], extra)
        extension_members = {}
        prior_files = {row["relative_path"]: row for row in prior_manifest["files"]}
        current_files = {row["relative_path"]: row for row in current_manifest["files"]}
        for extension_index, extension_ref in enumerate(extension_refs):
            extension = document(held.raw[extension_ref["relative_path"]])
            member, rule = extension["exact_added_Code_member"], extension["apply_rule"]
            name = member["target"]
            current_after, current_blob = ((member["after_ref"], member["after_git_blob"]) if current_software is None else
                current_software.current_extension_after(extension_index, extension_ref, member, rule))
            need(extension.get("schema_version") == "structure-exact-saved-software-lineage-scope-extension/1.0"
                 and extension.get("issuer") == scope["issuer"] and extension.get("authorization_ref") == scope["authorization_ref"]
                 and extension.get("source_state_id") == scope["source_state_id"]
                 and {(row["bytes"], row["sha256"]) for row in extension["original_parent_interface_refs"]}
                     == {(22483, "f6abb93e566e00545594cb5dc9517fec63d2c98ef65660215c294bea35bbf3ee"), (58189, SOFTWARE_SCOPE_SHA256)}
                 and all(extension["existing_forwarding_addendum_ref"][key] == selection["allowed_member_addendum_ref"][key]
                     for key in ("bytes", "sha256")), "EIGHT_AGENT_LINEAGE_EXTENSION_PARENT_CHANGED")
            need(name not in extension_members and name not in allowed | {extra["target"]}, "EIGHT_AGENT_LINEAGE_EXTENSION_TARGET_CONFLICT")
            need(rule["operation"] == "compose_one_exact_Code_member_extension_with_both_original_interfaces_and_existing_forwarding_addendum"
                 and rule["amended_json_pointer"] == "/software_lineage/allowed_changed_source_paths"
                 and rule["added_target"] == name and name in prior_files and name in current_files and name in members
                 and all(prior_files[name][key] == member["before_ref"][key] and current_files[name][key] == current_after[key] and member["after_ref"][key]
                     == rule["effective_allowance_requires_exact_frozen_after_pin"][key] for key in ("bytes", "sha256"))
                 and members[name].get("git_blob") == current_blob, "EIGHT_AGENT_LINEAGE_EXTENSION_PIN_CHANGED")
            extension_members[name] = member
        def check_files(before, after, added=None):
            old = {ref["relative_path"]: ref for ref in before}
            current = {ref["relative_path"]: ref for ref in after}
            need(len(old) == len(before) and len(current) == len(after)
                 and set(current) == set(old) | set(added or {}),
                 "EIGHT_AGENT_SOFTWARE_MEMBER_SET_MISMATCH")
            for name in old:
                if old[name] != current[name]:
                    exact_extra = (name == extra["target"] and
                        all(old[name][key] == extra["before"][key] and current[name][key] == forwarding_after[key]
                            for key in ("bytes", "sha256")))
                    need((name in allowed or exact_extra or name in extension_members or current_software is not None
                         and current_software.current_target_allowed(name)) and name in members and all(current[name][key] == members[name][key]
                         for key in ("bytes", "sha256")), "EIGHT_AGENT_UNQUALIFIED_SOFTWARE_DELTA:" + name)
        check_files(predecessor["source_files"], self.policy["source_files"])
        need(set(prior_manifest) == set(current_manifest) and
             {key: value for key, value in prior_manifest.items() if key != "files"} ==
             {key: value for key, value in current_manifest.items() if key != "files"},
             "EIGHT_AGENT_SOFTWARE_MANIFEST_METADATA_MISMATCH")
        additions = {}
        implementation_ref = self.policy.get(IMPLEMENTATION_SELECTOR)
        if implementation_ref is not None:
            def qualified(ref, raw=None):
                need(type(ref) is dict and set(ref) == {"relative_path", "bytes", "sha256"}
                     and ref["relative_path"] in members
                     and all(ref[key] == members[ref["relative_path"]][key] for key in ("bytes", "sha256")),
                     "EIGHT_AGENT_ADDITION_ROOT_MEMBER_REQUIRED")
                selected = members[ref["relative_path"]]
                need(len(members) == len(root_source["members"])
                     and all(type(root_source.get(key)) is str and re.fullmatch("[0-9a-f]{40}", root_source[key])
                         for key in ("commit", "tree"))
                     and type(selected.get("source_path")) is str and bool(selected["source_path"])
                     and type(selected.get("git_blob")) is str and re.fullmatch("[0-9a-f]{40}", selected["git_blob"])
                     and (raw is None or selected["git_blob"] == hashlib.sha1(
                         b"blob " + str(len(raw)).encode("ascii") + b"\0" + raw).hexdigest()),
                     "EIGHT_AGENT_ADDITION_QUALIFIED_SOURCE_REQUIRED")
            qualified(implementation_ref)
            self._software_implementation_source = RetainedFiles(self.root, [implementation_ref])
            self._software_implementation_source.__enter__()
            implementation_raw = self._software_implementation_source.raw[implementation_ref["relative_path"]]
            qualified(implementation_ref, implementation_raw)
            implementation = document(implementation_raw)
            contract_ref = implementation.get("exact_additive_runtime_membership_scope_ref")
            if contract_ref is not None:
                qualified(contract_ref)
                self._software_addition_sources = []
                contract_source = RetainedFiles(self.root, [contract_ref])
                self._software_addition_sources.append(contract_source)
                contract_source.__enter__()
                contract_raw = contract_source.raw[contract_ref["relative_path"]]
                qualified(contract_ref, contract_raw)
                contract = document(contract_raw)
                binding = contract["current_selected_Root_interface"]
                route = contract["routes"]["B"]
                need(contract.get("schema_version") == "structure-exact-saved-software-additive-runtime-member-scope/1.0"
                     and contract.get("decision") == "accepted_exact_one_transport_helper_addition_for_selected_current_software_only"
                     and contract["issuer"] == scope["issuer"] == binding["issuer"] == implementation["issuer"]
                     and contract["source_state_id"] == scope["source_state_id"] == binding["source_state_id"]
                         == implementation["source_state_id"] == self.policy["current_binding"]["state_id"]
                     and binding["existing_current_policy_selector_field"] == IMPLEMENTATION_SELECTOR
                     and binding["new_field_in_that_selected_Root_interface"] == "exact_additive_runtime_membership_scope_ref"
                     and (implementation["schema_version"] if current_software is None else current_software.current_history_document["schema_version"]) == binding["required_selected_interface_schema_version"]
                     and implementation["decision"] == binding["required_selected_interface_decision"]
                     and contract_ref["relative_path"] == binding["route_contract_install_relative_paths"]["B"]
                     and Path(contract_ref["relative_path"]).parent == Path(implementation_ref["relative_path"]).parent
                     and route["addition_grain"] == "source_manifest.files"
                     and route["policy_source_files_additions"] == []
                     and len(self.policy["source_files"]) == route["policy_source_files_count"]
                     and len(prior_manifest["files"]) == route["original_manifest_member_count"]
                     and len(current_manifest["files"]) == route["expected_current_manifest_member_count"],
                     "EIGHT_AGENT_ADDITION_EXACT_ROOT_ROUTE_REQUIRED")
                for member in route["exact_added_manifest_members"]:
                    name = member["target"]
                    current_member = member
                    if current_software is not None:
                        delta = current_software.current_contract["exact_R33_existing_endpoint_additive_current_role_delta"]
                        composition, role = delta["additive_current_Code_composition"], delta["added_existing_Code_role"]
                        need(composition["schema_version"] == "structure-existing-endpoint-additive-qualified-current-Code-role-composition/1.0"
                             and composition["route"] == "B" and composition["addition_grain"] == route["addition_grain"]
                             and composition["historical_additive_scope_ref"] == contract_ref
                             and composition["historical_member"] == member
                             and composition["target"] == role["target"] == name
                             and composition["current_binding_mode"] == role["mode"] == "qualified_current_Code_at_declared_target_and_role"
                             and composition["role_id"] == role["role_id"]
                             and composition["owner_role"] == role["owner_role"] == "mas_control"
                             and role in current_software.current_contract["current_finite_Source_scope"]["exact24_Code_seed_rows"]
                             and all(composition[key] == route[key] for key in
                                 ("original_manifest_member_count", "expected_current_manifest_member_count", "policy_source_files_count"))
                             and composition["exact_admitted_target_count"] == len(route["exact_added_manifest_members"]) == 1
                             and composition["new_runtime_targets_or_files"] == 0,
                             "CURRENT_SOFTWARE_EXACT_ADDITIVE_CODE_COMPOSITION_REQUIRED")
                        # R10 identity/history stay fixed; this exact Root opt-in
                        # selects the retained current Code at the same role.
                        current_member = current_software.current_members[name]
                    need(member == contract["exact_new_runtime_member"] and name not in additions
                         and name not in prior_files and name not in allowed | {extra["target"]} | set(extension_members)
                         and name in current_files and name in members
                         and all(current_files[name][key] == members[name][key] == current_member[key]
                             for key in ("bytes", "sha256"))
                         and members[name].get("source_path") == current_member["source_path"]
                         and members[name].get("git_blob") == current_member["git_blob"]
                         and all(type(contract["qualified_new_member_source_origin"].get(key)) is str
                             and re.fullmatch("[0-9a-f]{40}", contract["qualified_new_member_source_origin"][key])
                             for key in ("commit", "tree")), "EIGHT_AGENT_ADDITION_EXACT_MEMBER_REQUIRED")
                    additions[name] = {"relative_path": name, **{key: current_member[key] for key in ("bytes", "sha256")}}
                need(len(current_manifest["files"]) == len(prior_manifest["files"]) + len(additions),
                     "EIGHT_AGENT_ADDITION_MEMBER_COUNT_CHANGED")
                added_source = RetainedFiles(self.root, list(additions.values()))
                self._software_addition_sources.append(added_source)
                added_source.__enter__()
                for ref in additions.values():
                    qualified(ref, added_source.raw[ref["relative_path"]])
        check_files(prior_manifest["files"], current_manifest["files"], additions)
        if current_software is not None:
            current_software._replay_current_software()
        self._software_scope, self._software_predecessor = scope, predecessor

    def software_header_predicate(self):
        self.replay()
        return (None if self._software_scope is None else
                copy.deepcopy(self._software_scope["exact_diagnostic_grant_predicate"]))

    def observe_exact_saved_header(self, store, capability):
        """The fixed original Store method supplies the only observed header."""
        from .owner_store import OriginalOwnerRunStore
        predicate = self.software_header_predicate()
        if predicate is None:
            return None
        need(type(store) is OriginalOwnerRunStore and store._authority is self and
             store._capability is capability is self.capability, "EIGHT_AGENT_ORIGINAL_HEADER_READER_REQUIRED")
        self.verify_agent_run_store_binding(store.entry, capability)
        result = OriginalOwnerRunStore._read_exact_saved_header(store, predicate)
        if result.get("status") == "observed":
            self._software_header_observations[result["run_id"]] = copy.deepcopy(result)
        return result

    def _verify_software_saved_binding(self, entry, run_id, command, owner, binding, operation):
        predicate = self._software_scope["exact_diagnostic_grant_predicate"]
        observed = self._software_header_observations.get(run_id)
        need(observed is not None and observed.get("status") == "observed" and
             observed["saved_owner_binding"] == owner and observed["saved_command_binding"] == binding,
             "EIGHT_AGENT_ORIGINAL_SAVED_HEADER_NOT_OBSERVED")
        expected_ref = self._software_scope["actual_predecessor_policy_identity"]
        need(command == predicate["exact_original_command"] and run_id == predicate["run_id"] and
             entry.project["scope"] == predicate["owner_scope"] and
             owner == {"owner_scope": predicate["owner_scope"], "policy_ref": expected_ref, "qualification_ref": expected_ref}
             and binding == {**owner, "freeze_ref": predicate["freeze_ref"]},
             "EIGHT_AGENT_EXACT_SOFTWARE_SAVED_BINDING_MISMATCH")
        permitted = set(self._software_predecessor["allowed_operations"]) & set(self.policy["allowed_operations"])
        need(operation in permitted & {"read_agent_run", "recover_agent_runs", "append_agent_run_event", "cancel_agent_run"},
             "EIGHT_AGENT_SOFTWARE_OPERATION_NOT_PERMITTED")
        return {"owner_binding": copy.deepcopy(owner), "command_binding": copy.deepcopy(binding)}

    def verify_observed_software_header(self, store, run_id, header_pin, capability):
        if self._software_scope is None or run_id != SOFTWARE_RUN_ID:
            return
        from .owner_store import OriginalOwnerRunStore
        need(type(store) is OriginalOwnerRunStore and store._authority is self and
             store._capability is capability is self.capability, "EIGHT_AGENT_ORIGINAL_HEADER_READER_REQUIRED")
        observed = self._software_header_observations.get(run_id)
        need(observed is not None and observed["original_header_pin"] == header_pin,
             "EIGHT_AGENT_OBSERVED_HEADER_BYTES_CHANGED_OR_UNKNOWN")

    def record_software_chain_match(self, store, run_id, header_pin, operation, capability):
        if self._software_scope is None or run_id != SOFTWARE_RUN_ID:
            return
        self.verify_observed_software_header(store, run_id, header_pin, capability)
        observed = self._software_header_observations[run_id]
        self._verify_software_saved_binding(store.entry, run_id,
            self._software_scope["exact_diagnostic_grant_predicate"]["exact_original_command"],
            observed["saved_owner_binding"], observed["saved_command_binding"], operation)
        self._software_chain_matches[run_id] = {"schema_version": "mas-exact-saved-run-software-match/1.0",
            "run_id": run_id, "original_header_pin": copy.deepcopy(header_pin),
            "actual_original_header_observed": True, "original_saved_bindings": copy.deepcopy({
                key: observed[key] for key in ("saved_owner_binding", "saved_command_binding")}),
            "software_binding_matched": True, "revision_event_chain_validated": True,
            "operation": operation, "compatibility_scope_ref": copy.deepcopy(self.policy["exact_saved_software_successor"]["scope_ref"]),
            "current_policy_ref": copy.deepcopy(self.policy_ref), "saved_bindings_returned_unchanged": True,
            "scientific_qualification_created": False, "business_outcome_inferred": False}

    def software_match_provenance(self, run_id):
        return copy.deepcopy(self._software_chain_matches.get(run_id))

    def close(self):
        if getattr(self, "implementation_policy", None) is not None:
            self.implementation_policy.close()
        if getattr(self, "_software_implementation_source", None) is not None:
            self._software_implementation_source.__exit__(None, None, None)
        for source in reversed(getattr(self, "_software_addition_sources", [])):
            source.__exit__(None, None, None)
        if self.software_sources is not None:
            self.software_sources.__exit__(None, None, None)
        if self.start_read_sources is not None:
            self.start_read_sources.__exit__(None, None, None)
        if self.history_sources is not None:
            self.history_sources.__exit__(None, None, None)
        if self.sources is not None:
            self.sources.__exit__(None, None, None)
        if self.held is not None:
            self.held.__exit__(None, None, None)
        self.port.finish()
