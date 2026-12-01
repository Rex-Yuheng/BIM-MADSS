"""Read exact accepted Root issuance under retained native file custody.

The finite Source is sealed before Root issues registration. Its later authority
data is accepted by the MAS control plane at fixed paths; ordinary runtime
callers cannot select a receipt, Root, Source, role, path or qualification flag.
"""
from __future__ import annotations

from contextlib import ExitStack
import hashlib
import json
import os
from pathlib import Path
from eco_service_profile import _workspace
import re
import uuid

from jsonschema import Draft202012Validator
from eco_service_intake_candidate.file_custody import HeldFiles, no_reparse, relative
from eco_service_intake_candidate.contracts import canonical, need, sha, strict


PACKAGE = '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/eco_service_owner_r7'
ROOT_BINDING = PACKAGE + "/root_binding/"
REGISTRATION = ROOT_BINDING + "ROOT_ECO_SERVICE_REGISTRATION_R5.json"
NONREVOCATION = ROOT_BINDING + "ROOT_ECO_SERVICE_NONREVOCATION_R5.json"
DELIVERY = ROOT_BINDING + "ROOT_ECO_SERVICE_BINDING_DELIVERY_R5.json"
ACCEPTANCE = ROOT_BINDING + "ACCEPTED_ROOT_DELIVERY_R5.json"
ADMISSION = ROOT_BINDING + "admission/RELEASE_ADMISSION_R5.json"
ROOT_THREAD = "01a1231f-0068-7a00-b17e-4a00e7dd78ff"
MAS_THREAD = "01a1231f-1198-7da1-8706-848a8a19423c"
RELEASE_ID = "COL-ECO-SERVICE-EW-FUNCTIONAL-1.1.1-R6"
SOURCE_BUNDLE = ".bounded/fw_eco_service_intake_r1/material_mode/" + RELEASE_ID
LOCAL_NAMESPACE = "authority/construction_release_projections/material_mode/" + RELEASE_ID
REGISTRATION_ID = "ROOT-ECO-SERVICE-FROZEN-WALL-FUNCTIONAL-20261011-R5"
PROFILE_SCHEMA_SHA256 = "04414ce17e40efaca37d0070e0d29b4b0dc9a53907ecfcf9d30990955559e606"
SCHEMA_PINS = {
    "ROOT_ECO_SERVICE_REGISTRATION_R5.schema.json": {
        "bytes": 11487, "sha256": "bf574f1e887f2accf7f95e2c553807cf47d05e9457aa0049d5446e74deb81604"},
    "ROOT_ECO_SERVICE_NONREVOCATION_R5.schema.json": {
        "bytes": 1785, "sha256": "0c07cf433270f8c749f3299caac845946b03a3909758323acc155f9c9c6dd3ff"},
    "ROOT_ECO_SERVICE_BINDING_DELIVERY_R5.schema.json": {
        "bytes": 2196, "sha256": "30e4b9da1e1a1fc3327d46cec033547b608f0cc216ea06893d601ee74a54dd36"},
}
_HEX = re.compile(r"[a-f0-9]{64}\Z")
_GIT = re.compile(r"[a-f0-9]{40}\Z")


def _pin(raw):
    return {"bytes": len(raw), "sha256": sha(raw)}


def _git_blob(raw):
    return hashlib.sha1(b"blob " + str(len(raw)).encode("ascii") + b"\0" + raw).hexdigest()


def _write_once(name, raw, *, trace=None):
    """Exclusive immutable data placement. Failed staging is never removed."""
    path = no_reparse(_workspace() / relative(name))
    no_reparse(path.parent)
    path.parent.mkdir(parents=True, exist_ok=True)
    no_reparse(path.parent)
    if path.exists():
        with HeldFiles(_workspace(), [name]) as held:
            need(held.raw[name] == raw, "IMMUTABLE_OWNER_DATA_CONFLICT")
        return False
    need(os.name == "nt", "WINDOWS_EXCLUSIVE_OWNER_RECORD_INSTALL_REQUIRED")
    stage = no_reparse(path.parent / (".s-" + uuid.uuid4().hex))
    need(_workspace() in stage.parents and _workspace() in path.parents and stage.parent == path.parent, "OWNER_RECORD_PLACEMENT_OUTSIDE_WORKSPACE")
    with stage.open("xb") as stream:
        stream.write(raw)
        if trace is not None:
            trace["ordinary_parameter_file_writes"] = trace.get("ordinary_parameter_file_writes", 0) + 1
        stream.flush()
        os.fsync(stream.fileno())
    with HeldFiles(stage.parent, [stage.name]) as held:
        need(held.raw[stage.name] == raw, "OWNER_STAGED_DATA_READBACK_MISMATCH")
    # Windows rename is atomic and refuses an existing destination. A race or
    # failed stage is retained for recovery; no cleanup/deletion API is used.
    need(not path.exists(), "IMMUTABLE_OWNER_DATA_CONFLICT")
    os.rename(stage, path)
    with HeldFiles(_workspace(), [name]) as held:
        need(held.raw[name] == raw, "OWNER_DATA_READBACK_MISMATCH")
    return True


def _runtime_consumer_projection(authority, registration):
    directory = ROOT_BINDING + "runtime_source_binding/"
    binding_name = directory + "ROOT_CURRENT_CONSUMER_SOURCE_BINDING_R1.json"
    acceptance_name = directory + "ACCEPTED_CURRENT_CONSUMER_SOURCE_BINDING_R1.json"
    records = {}
    for name in (binding_name, acceptance_name):
        try:
            records[name] = authority.read(name)
        except FileNotFoundError:
            records[name] = None
    if all(raw is None for raw in records.values()):
        # Compatibility is the original strict projection, never an unqualified
        # selection of whatever code happens to be installed.
        return registration["consumer"]["source"]
    need(all(raw is not None for raw in records.values()),
         "CURRENT_CONSUMER_SOURCE_ACCEPTANCE_INCOMPLETE")
    binding = strict(records[binding_name], "current_consumer_source_binding")
    acceptance = strict(records[acceptance_name], "accepted_current_consumer_source")
    need(type(acceptance) is dict and set(acceptance) == {
        "schema_version", "accepted_by_thread_id", "root_commit", "root_tree",
        "binding_pin"}, "CURRENT_CONSUMER_SOURCE_ACCEPTANCE_SCHEMA")
    need(acceptance["schema_version"] == "mas-current-consumer-source-acceptance/1.0"
         and acceptance["accepted_by_thread_id"] == MAS_THREAD,
         "CURRENT_CONSUMER_SOURCE_ORIGINAL_MAS_ACCEPTANCE_REQUIRED")
    need(all(type(acceptance[key]) is str and _GIT.fullmatch(acceptance[key])
             for key in ("root_commit", "root_tree")),
         "CURRENT_CONSUMER_SOURCE_ROOT_IDENTITY_INVALID")
    need(acceptance["binding_pin"] == {
        "path": binding_name, **_pin(records[binding_name])},
        "CURRENT_CONSUMER_SOURCE_ACCEPTED_PIN_MISMATCH")
    need(type(binding) is dict and set(binding) == {
        "schema_version", "status", "issued_by_thread_id", "business_basis",
        "mode_id", "workflow_path", "owner", "original_consumer_source",
        "current_consumer_source", "installation_only_members"},
        "CURRENT_CONSUMER_SOURCE_BINDING_SCHEMA")
    need(binding["schema_version"] == "structure-current-consumer-source-binding/1.0"
         and binding["status"] == "qualified"
         and binding["issued_by_thread_id"] == ROOT_THREAD,
         "CURRENT_CONSUMER_SOURCE_ROOT_QUALIFICATION_REQUIRED")
    need(binding["mode_id"] == registration["family"]["mode_id"] == "material_mode"
         and binding["workflow_path"] == registration["family"]["workflow_path"] == "path_b"
         and binding["owner"] == registration["consumer"]["owner"],
         "CURRENT_CONSUMER_SOURCE_OWNER_MODE_PATH_MISMATCH")
    basis = binding["business_basis"]
    need(type(basis) is dict and set(basis) == {
        "registration_pin", "nonrevocation_pin", "delivery_pin"},
        "CURRENT_CONSUMER_SOURCE_BUSINESS_BASIS_SCHEMA")
    for key, name in (("registration_pin", REGISTRATION),
                      ("nonrevocation_pin", NONREVOCATION),
                      ("delivery_pin", DELIVERY)):
        need(basis[key] == {"path": name, **_pin(authority.read(name))},
             "CURRENT_CONSUMER_SOURCE_BUSINESS_BASIS_MISMATCH", key)
    original = registration["consumer"]["source"]
    need(binding["original_consumer_source"] == {
        "commit": original["commit"], "tree": original["tree"],
        "members_sha256": sha(canonical(original["members"]))},
        "CURRENT_CONSUMER_SOURCE_PREDECESSOR_MISMATCH")
    selected = binding["current_consumer_source"]
    need(type(selected) is dict and set(selected) == {"commit", "tree", "members"}
         and all(type(selected[key]) is str and _GIT.fullmatch(selected[key])
                 for key in ("commit", "tree"))
         and type(selected["members"]) is list and bool(selected["members"]),
         "CURRENT_CONSUMER_SOURCE_PROJECTION_SCHEMA")
    original_by_name = {}
    for row in original["members"]:
        name = str(relative(row["installed_relative_to_workspace"]))
        need(name.casefold() not in original_by_name,
             "CURRENT_CONSUMER_SOURCE_PREDECESSOR_DUPLICATE")
        original_by_name[name.casefold()] = row
    current_by_name = {}
    for row in selected["members"]:
        need(type(row) is dict and set(row) == {
            "source_path", "installed_relative_to_workspace", "git_blob", "bytes", "sha256"},
            "CURRENT_CONSUMER_SOURCE_MEMBER_SCHEMA")
        name = str(relative(row["installed_relative_to_workspace"]))
        relative(row["source_path"])
        need(type(row["bytes"]) is int and row["bytes"] > 0
             and type(row["sha256"]) is str and _HEX.fullmatch(row["sha256"])
             and type(row["git_blob"]) is str and _GIT.fullmatch(row["git_blob"]),
             "CURRENT_CONSUMER_SOURCE_MEMBER_PIN_INVALID")
        need(name.casefold() not in current_by_name,
             "CURRENT_CONSUMER_SOURCE_MEMBER_DUPLICATE")
        need(name.casefold() in original_by_name
             and name == original_by_name[name.casefold()]["installed_relative_to_workspace"],
             "CURRENT_CONSUMER_SOURCE_MEMBER_OUTSIDE_PREDECESSOR")
        current_by_name[name.casefold()] = row
    audit = binding["installation_only_members"]
    need(type(audit) is list, "CURRENT_CONSUMER_SOURCE_AUDIT_PARTITION_SCHEMA")
    runtime_root = PACKAGE.rsplit("/mas/", 1)[0] + "/"
    # This finite set was checked against the actual direct/transitive callers.
    # Every other predecessor member remains runtime-required, including the
    # maintenance implementation, correction data, schemas and embedded inputs.
    allowed_audit = {
        "eco_execution_r7/PROJECT_PLAN_AUTHORING_INTERFACE_R7.md": "development_documentation",
        "eco_execution_r7/accept_root_delivery_r7.py": "installation_acceptance",
        "eco_execution_r7/prepare_current_eco_project_plan_r7.py": "authoring_tool",
        "eco_execution_r7/seal_consumer_source_r7.py": "installation_acceptance",
        "eco_execution_r7/test_project_input_correction_r5.py": "development_test",
        "eco_execution_r7/verify_actual_eco_http_r7.py": "development_test",
        "mas/eco_cost_execution_r7/test_execution.py": "development_test",
        "mas/eco_cost_execution_r7/test_inline_facts_projection_delta.py": "development_test",
        "mas/eco_cost_execution_r7/test_installed_cost_bridge.py": "development_test",
        "mas/eco_cost_execution_r7/test_owner_effects_delta.py": "development_test",
        "mas/eco_cost_execution_r7/test_scaffold_native_week_delta.py": "development_test",
        "mas/eco_cost_execution_r7/test_source_price_year_delta.py": "development_test",
        "mas/test_eco_installed_facts_root_interface_r7.py": "development_test",
        "mas/test_eco_registered_execution_r7.py": "development_test",
        "mas/test_eco_service_owner_r7.py": "development_test",
        "mas/tool_dispatch_r7/OWNER_OPERATING_R7.md": "development_documentation",
        "mas/tool_dispatch_r7/SOURCE_COVERAGE_R7.json": "development_documentation",
        "web-check-eco-cost-r7.mjs": "development_test",
    }
    allowed_audit = {(runtime_root + name).casefold(): reason
                     for name, reason in allowed_audit.items()}
    audit_names = set()
    for item in audit:
        need(type(item) is dict and set(item) == {"original_member", "reason"}
             and item["reason"] in {
                 "installation_acceptance", "development_test",
                 "authoring_tool", "development_documentation"},
             "CURRENT_CONSUMER_SOURCE_AUDIT_CLASSIFICATION_REQUIRED")
        row = item["original_member"]
        need(type(row) is dict and type(row.get("installed_relative_to_workspace")) is str,
             "CURRENT_CONSUMER_SOURCE_AUDIT_MEMBER_SCHEMA")
        name = str(relative(row["installed_relative_to_workspace"])).casefold()
        need(allowed_audit.get(name) == item["reason"],
             "CURRENT_CONSUMER_SOURCE_RUNTIME_MEMBER_CLASSIFIED_AS_AUDIT")
        need(name not in audit_names and name not in current_by_name
             and original_by_name.get(name) == row,
             "CURRENT_CONSUMER_SOURCE_AUDIT_PARTITION_CONFLICT")
        audit_names.add(name)
    need(set(current_by_name) | audit_names == set(original_by_name),
         "CURRENT_CONSUMER_SOURCE_INCOMPLETE_MEMBER_COVERAGE")
    # The owning authority and all code used to validate the transport remain
    # runtime-qualified; an issuance cannot silently classify these as audit.
    required = [PACKAGE + "/" + name for name in (
        "__init__.py", "authority.py", "adapter.py", "project_inputs.py", "cost_facts.py")]
    parent = PACKAGE.rsplit("/", 1)[0]
    required += [parent + "/eco_service_intake_candidate/" + name for name in (
        "__init__.py", "contracts.py", "file_custody.py", "intake.py",
        "schema/manifest.schema.json", "schema/index.schema.json", "schema/envelope.schema.json")]
    required += [parent + "/eco_service_profile.py", parent + "/eco_service_profile_r1.schema.json"]
    need(all(name.casefold() in current_by_name for name in required),
         "CURRENT_CONSUMER_SOURCE_REQUIRED_RUNTIME_MEMBER_MISSING")
    # _projection checks actual current bytes, Git blobs and retained native
    # custody next. No registration field or historical admission is rewritten.
    return selected


class Authority:
    """One original-owner use, holding authority, Source and evidence handles."""

    def __init__(self):
        self.stack = ExitStack()
        self.held = []
        self.raw_by_name = {}
        self.copy_by_source = {}
        self.source_by_installed = {}
        self.registration = None
        self.closed = False

    def close(self):
        if not self.closed:
            self.closed = True
            self.stack.close()

    def __del__(self):
        try:
            self.close()
        except Exception:
            # Normal calls replay explicitly. Destructors cannot turn a failed
            # replay into a successful result or terminate a healthy owner.
            pass

    def read(self, name, expected=None):
        name = str(relative(name)).replace("\\", "/")
        if name not in self.raw_by_name:
            held = self.stack.enter_context(HeldFiles(_workspace(), [name]))
            self.held.append(held)
            self.raw_by_name[name] = held.raw[name]
        raw = self.raw_by_name[name]
        if expected is not None:
            need(_pin(raw) == {key: expected[key] for key in ("bytes", "sha256")}, "ROOT_BOUND_ORIGINAL_BYTES_MISMATCH", name)
        return raw

    def resolve_pin(self, pin):
        need(type(pin) is dict and set(pin) == {"path", "bytes", "sha256"}, "EXACT_ROOT_PIN_REQUIRED")
        source = str(relative(pin["path"])).replace("\\", "/")
        rows = self.copy_by_source.get(source)
        if rows is None:
            return source
        for row in rows:
            need({key: row[key] for key in ("bytes", "sha256")} == {key: pin[key] for key in ("bytes", "sha256")},
                 "ROOT_COPY_VECTOR_PIN_MISMATCH", source)
        # Root may deliver one original blob to both an evidence directory and
        # the fixed release inbox. Every copy is verified; evidence use chooses
        # the finite Root binding copy by a deterministic, non-caller rule.
        targets = sorted(row["installed_relative_to_workspace"] for row in rows)
        bound = [target for target in targets if target.startswith(ROOT_BINDING)]
        return (bound or targets)[0]

    def read_pin(self, pin):
        return self.read(self.resolve_pin(pin), pin)

    def record_pin(self, pin):
        return strict(self.read_pin(pin), "Root_bound_evidence")

    def replay(self):
        need(not self.closed, "ROOT_OWNER_CUSTODY_CLOSED")
        for held in self.held:
            held.replay()

    def assert_source_refs(self, refs):
        need(type(refs) in (tuple, list) and bool(refs), "EXACT_CONSUMER_SOURCE_REFERENCES_REQUIRED")
        seen = set()
        for ref in refs:
            need(type(ref) is dict and set(ref) == {"path", "bytes", "sha256"}, "EXACT_CONSUMER_SOURCE_REFERENCE_REQUIRED")
            path = Path(ref["path"])
            if path.is_absolute():
                try:
                    name = path.relative_to(_workspace()).as_posix()
                except ValueError as error:
                    raise ValueError("CONSUMER_SOURCE_OUTSIDE_FIXED_WORKSPACE") from error
            else:
                name = str(relative(ref["path"])).replace("\\", "/")
            need(name not in seen, "DUPLICATE_CONSUMER_SOURCE_REFERENCE")
            seen.add(name)
            accepted = self.source_by_installed.get(name)
            need(accepted is not None, "ROOT_CONSUMER_SOURCE_NOT_REGISTERED", name)
            need({key: accepted[key] for key in ("bytes", "sha256")} == {key: ref[key] for key in ("bytes", "sha256")},
                 "ROOT_CONSUMER_SOURCE_VECTOR_MISMATCH", name)
            self.read(name, accepted)
        self.replay()

    def _copy_vector(self, rows):
        need(type(rows) is list and bool(rows), "ROOT_COPY_VECTOR_REQUIRED")
        destinations = {}
        for row in rows:
            need(type(row) is dict and {"source_path", "installed_relative_to_workspace", "bytes", "sha256"}.issubset(row), "ROOT_COPY_VECTOR_INVALID")
            source = str(relative(row["source_path"])).replace("\\", "/")
            target = str(relative(row["installed_relative_to_workspace"])).replace("\\", "/")
            need(type(row["bytes"]) is int and row["bytes"] > 0 and type(row["sha256"]) is str and bool(_HEX.fullmatch(row["sha256"])), "ROOT_COPY_VECTOR_INVALID")
            normalized = {**row, "source_path": source, "installed_relative_to_workspace": target}
            previous = self.copy_by_source.setdefault(source, [])
            need(all({key: item[key] for key in ("bytes", "sha256", "git_blob")} ==
                     {key: row[key] for key in ("bytes", "sha256", "git_blob")} for item in previous), "ROOT_COPY_VECTOR_SOURCE_CONFLICT")
            need(target.casefold() not in destinations or destinations[target.casefold()] == normalized, "ROOT_COPY_VECTOR_DESTINATION_CONFLICT")
            previous.append(normalized)
            destinations[target.casefold()] = normalized

    def _projection(self, projection, *, consumer=False):
        need(type(projection) is dict and set(projection) == {"commit", "tree", "members"}, "ROOT_CLEAN_SOURCE_PROJECTION_REQUIRED")
        need(all(type(projection[key]) is str and bool(_GIT.fullmatch(projection[key])) for key in ("commit", "tree")), "ROOT_CLEAN_SOURCE_IDENTITY_INVALID")
        need(type(projection["members"]) is list and bool(projection["members"]), "ROOT_CLEAN_SOURCE_MEMBERS_REQUIRED")
        seen = set()
        for row in projection["members"]:
            need(type(row) is dict and set(row) == {"source_path", "installed_relative_to_workspace", "git_blob", "bytes", "sha256"}, "ROOT_SOURCE_MEMBER_INVALID")
            relative(row["source_path"])
            name = str(relative(row["installed_relative_to_workspace"])).replace("\\", "/")
            need(name.casefold() not in seen, "ROOT_SOURCE_MEMBER_PATH_CONFLICT")
            seen.add(name.casefold())
            raw = self.read(name, row)
            need(_git_blob(raw) == row["git_blob"], "ROOT_SOURCE_GIT_BLOB_MISMATCH", name)
            if consumer:
                self.source_by_installed[name] = row

    def load(self, *, verified_delivery=None):
        """Internal bootstrap is used only by the control-plane acceptance action."""
        try:
            delivery_raw = self.read(DELIVERY)
        except OSError as error:
            raise ValueError("ROOT_ECO_SERVICE_DELIVERY_NOT_BOUND") from error
        delivery = strict(delivery_raw, "Root_ECO_delivery")
        filename = "ROOT_ECO_SERVICE_BINDING_DELIVERY_R5.schema.json"
        schema = strict(self.read(PACKAGE + "/authority_schema/" + filename, SCHEMA_PINS[filename]), "Root_delivery_schema")
        errors = list(Draft202012Validator(schema).iter_errors(delivery))
        need(not errors, "ROOT_DELIVERY_SCHEMA_INVALID", None if not errors else "/" + "/".join(map(str, errors[0].absolute_path)))
        self._copy_vector(delivery.get("copy_vector"))
        root_source = delivery.get("root_source")
        if verified_delivery is None:
            try:
                acceptance = strict(self.read(ACCEPTANCE), "MAS_accepted_Root_delivery")
            except OSError as error:
                raise ValueError("ROOT_ECO_SERVICE_ACCEPTANCE_NOT_BOUND") from error
            need(set(acceptance) == {"schema_version", "accepted_by_thread_id", "root_commit", "root_tree", "delivery_pin", "registration_pin", "nonrevocation_pin"}, "ROOT_ACCEPTANCE_RECORD_INVALID")
            need(acceptance["schema_version"] == "mas-exact-root-eco-service-acceptance/1.0" and acceptance["accepted_by_thread_id"] == MAS_THREAD,
                 "ORIGINAL_MAS_OWNER_ACCEPTANCE_REQUIRED")
            expected = acceptance
        else:
            expected = verified_delivery
        need(expected["root_commit"] == root_source["commit"] and expected["root_tree"] == root_source["tree"], "ROOT_DELIVERY_CLEAN_SOURCE_MISMATCH")
        need(expected["delivery_pin"] == {"path": DELIVERY, **_pin(delivery_raw)}, "ROOT_DELIVERY_ACCEPTED_PIN_MISMATCH")
        self._projection(root_source)
        original_members = {row["source_path"]: row for row in root_source["members"]}
        need(len(original_members) == len(root_source["members"]), "ROOT_SOURCE_MEMBER_PATH_CONFLICT")
        for row in delivery["copy_vector"]:
            original = original_members.get(row["source_path"])
            need(original is not None and all(row[key] == original[key] for key in ("git_blob", "bytes", "sha256")), "ROOT_COPY_NOT_IN_CLEAN_SOURCE")
            raw = self.read(row["installed_relative_to_workspace"], row)
            need(_git_blob(raw) == row["git_blob"], "ROOT_COPY_GIT_BLOB_MISMATCH")
        for field, fixed in (("registration_pin", REGISTRATION), ("nonrevocation_pin", NONREVOCATION)):
            pin = delivery.get(field)
            need(pin == expected[field], "ROOT_DELIVERY_ISSUANCE_PIN_MISMATCH")
            need(self.resolve_pin(pin) == fixed, "ROOT_ISSUANCE_FIXED_DESTINATION_REQUIRED")
            self.read(fixed, pin)
            matches = [member for member in root_source["members"] if member["installed_relative_to_workspace"] == fixed]
            need(len(matches) == 1 and _pin(self.read(fixed)) == {key: matches[0][key] for key in ("bytes", "sha256")}, "ROOT_ISSUANCE_NOT_IN_CLEAN_SOURCE")
        registration = strict(self.read(REGISTRATION), "Root_registration")
        nonrevocation = strict(self.read(NONREVOCATION), "Root_nonrevocation")
        for value, filename in ((registration, "ROOT_ECO_SERVICE_REGISTRATION_R5.schema.json"), (nonrevocation, "ROOT_ECO_SERVICE_NONREVOCATION_R5.schema.json")):
            raw = self.read(PACKAGE + "/authority_schema/" + filename, SCHEMA_PINS[filename])
            errors = list(Draft202012Validator(strict(raw, "Root_schema")).iter_errors(value))
            need(not errors, "ROOT_ISSUANCE_SCHEMA_INVALID", None if not errors else "/" + "/".join(map(str, errors[0].absolute_path)))
        self.registration = registration
        self.nonrevocation = nonrevocation
        need(registration["release"]["source_bundle_relative_to_workspace"] == SOURCE_BUNDLE, "ROOT_SERVICE_SOURCE_NAMESPACE_MISMATCH")
        need({key: nonrevocation["registration_pin"][key] for key in ("bytes", "sha256")} ==
             {key: delivery["registration_pin"][key] for key in ("bytes", "sha256")} and
             self.resolve_pin(nonrevocation["registration_pin"]) == REGISTRATION, "ROOT_NONREVOCATION_REGISTRATION_PIN_MISMATCH")
        files = registration["release"]["files"]
        need(len({row["path"].casefold() for row in files}) == len(files), "ROOT_RELEASE_FILE_SET_INVALID")
        self.release_files = {}
        for pin in files:
            path = str(relative(pin["path"])).replace("\\", "/")
            if path.startswith(SOURCE_BUNDLE + "/"):
                path = path[len(SOURCE_BUNDLE) + 1:]
            need(path not in self.release_files, "ROOT_RELEASE_FILE_SET_INVALID")
            self.release_files[path] = pin
        need({"transport_envelope.json", "release_manifest.json", "service_member_index.json"}.issubset(self.release_files), "ROOT_RELEASE_CONTROL_FILES_REQUIRED")
        need(nonrevocation["manifest_sha256"] == self.release_files["release_manifest.json"]["sha256"] and
             nonrevocation["envelope_sha256"] == self.release_files["transport_envelope.json"]["sha256"], "ROOT_NONREVOCATION_RELEASE_PIN_MISMATCH")
        self._projection(_runtime_consumer_projection(self, registration), consumer=True)
        # The executable owner and schema code must itself be in that accepted
        # vector; a schema-valid registration alone never qualifies this owner.
        required_source = [PACKAGE + "/" + name for name in ("__init__.py", "authority.py", "adapter.py", "project_inputs.py", "cost_facts.py")]
        need(all(name in self.source_by_installed for name in required_source), "ORIGINAL_OWNER_SOURCE_NOT_REGISTERED")
        for pin in registration["family"]["schemas"].values():
            self.read_pin(pin)
        need(registration["family"]["schemas"]["profile"]["sha256"] == PROFILE_SCHEMA_SHA256, "ROOT_PROFILE_SCHEMA_CHANGED")
        for key in ("pointer", "snapshot", "activation_receipt"):
            self.read_pin(registration["authority_basis"][key])
        review = registration["review"]
        for pin in [review["final_scoped_signature"], review["non_author_QA"], *review["external_custody"]]:
            self.read_pin(pin)
        self._projection(registration["release"]["publication_custody"])
        self.replay()
        return self


def _accept_verified_root_delivery(*, expected_delivery_sha256, expected_root_commit, expected_root_tree):
    """Control-plane install action after independent Root commit/blob readback.

    This private action is not exported through Python business tools or HTTP.
    The original MAS control plane supplies the exact Root bytes it independently
    verified. No runtime caller can replace an accepted receipt or choose paths.
    """
    need(type(expected_delivery_sha256) is str and bool(_HEX.fullmatch(expected_delivery_sha256)), "EXACT_ROOT_DELIVERY_SHA_REQUIRED")
    need(all(type(value) is str and bool(_GIT.fullmatch(value)) for value in (expected_root_commit, expected_root_tree)), "EXACT_ROOT_CLEAN_SOURCE_REQUIRED")
    authority = Authority()
    try:
        raw = authority.read(DELIVERY)
        need(sha(raw) == expected_delivery_sha256, "ROOT_DELIVERY_INDEPENDENT_SHA_MISMATCH")
        delivery = strict(raw, "Root_delivery")
        expected = {"schema_version": "mas-exact-root-eco-service-acceptance/1.0", "accepted_by_thread_id": MAS_THREAD,
                    "root_commit": expected_root_commit, "root_tree": expected_root_tree,
                    "delivery_pin": {"path": DELIVERY, **_pin(raw)},
                    "registration_pin": delivery["registration_pin"], "nonrevocation_pin": delivery["nonrevocation_pin"]}
        authority.load(verified_delivery=expected)
        created = _write_once(ACCEPTANCE, canonical(expected))
        authority.replay()
        return {"status": "accepted_exact_root_delivery" if created else "idempotent_same_root_delivery", "receipt": ACCEPTANCE,
                "Root_registration_id": REGISTRATION_ID, "global_activation": False, "Store_called": False, "ECO_called": False}
    finally:
        authority.close()


def __getattr__(name):
    if name == "WORKSPACE":
        return _workspace()
    raise AttributeError(name)
