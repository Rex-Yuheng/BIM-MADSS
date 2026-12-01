"""A narrow persistence use of the existing accepted Root/R5 custody seam.

No receipt is installed by runtime calls. The private control-plane acceptance
function mirrors the existing Authority acceptance seam after independent Root
Git readback. It is not exposed through business tools or HTTP.
"""
from __future__ import annotations

from pathlib import Path
from eco_service_profile import _workspace
import os
import re

from jsonschema import Draft202012Validator
from eco_service_owner_r7 import authority as original_authority
from .contracts import (ADMISSION_SCHEMA, DELIVERY_SCHEMA, ACCEPTANCE_SCHEMA,
    READ_OPERATION, SAVE_OPERATION, canonical, document, need, pin, result_identity, sha)

PACKAGE = '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/eco_result_persistence_r1'
DATA = '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/eco_execution_r7/persistence_r1/'
BINDING = DATA + "root_binding/"
ADMISSION = BINDING + "ROOT_ECO_RESULT_PERSISTENCE_ADMISSION_R1.json"
DELIVERY = BINDING + "ROOT_ECO_RESULT_PERSISTENCE_DELIVERY_R1.json"
ACCEPTANCE = BINDING + "ACCEPTED_ROOT_ECO_RESULT_PERSISTENCE_R1.json"
ADMISSION_ID = "ROOT-ECO-RESULT-PERSISTENCE-R5-20261011-R1"
SOURCE_FILES = ("__init__.py", "contracts.py", "owner_store.py", "admission.py",
                "schema/admission.schema.json", "schema/delivery.schema.json", "schema/record.schema.json")
_GIT = re.compile(r"[a-f0-9]{40}\Z")
CURRENT_VERSION = "current798_r1"
CURRENT_ADMISSION_SCHEMA = "structure-exact-eco-result-persistence-admission/1.1"
PROFILE = DATA.rsplit("/eco_execution_r7/", 1)[0] + "/standalone_r1/deployment.json"
HISTORICAL_BINDING = {
    "admission_ref": {"path": ADMISSION, "bytes": 30393,
        "sha256": "8ba7365ade2269bef5145da2995d1db659a91c194578fb97a8dd7345777b0bf7"},
    "delivery_ref": {"path": DELIVERY, "bytes": 7273,
        "sha256": "cbb334e9c13db26e454254a21875f98f4508946cc25c3c5905fa15011e0cecdd"},
    "acceptance_ref": {"path": ACCEPTANCE, "bytes": 1048,
        "sha256": "81498af092b2f849d9e6e8f4477cbe3443eb41f1f2508fe265532867256925b4"}}


def _binding_paths(persistence_version=None):
    need(persistence_version in (None, CURRENT_VERSION), "ECO_PERSISTENCE_EXACT_VERSION_REQUIRED")
    prefix = BINDING if persistence_version is None else BINDING + CURRENT_VERSION + "/"
    return {"admission": prefix + ADMISSION.rsplit("/", 1)[1],
            "delivery": prefix + DELIVERY.rsplit("/", 1)[1],
            "acceptance": prefix + ACCEPTANCE.rsplit("/", 1)[1]}


def _profile_binding(config):
    need(type(config) is dict and config.get("schema_version") in ("mas-standalone-fixed-deployment/1.0",
                                                               "mas-standalone-fixed-deployment/1.1")
         and config.get("fixture_only") is False, "ECO_PERSISTENCE_EXACT_PROFILE_REQUIRED")
    binding = config.get("owner_cold_start_binding")
    if binding is None:
        need(config["schema_version"] == "mas-standalone-fixed-deployment/1.0", "ECO_PERSISTENCE_EXACT_PROFILE_BINDING_REQUIRED")
        return None
    fields = {"schema_version", "admission_id", "consumer_source_commit", "owner_module",
              "restart_policy", "initial_prior_owner_constructors"}
    current = binding.get("schema_version") == "mas-standalone-root-persistence-profile/1.1" if type(binding) is dict else False
    need(type(binding) is dict and set(binding) == fields | ({"persistence_version"} if current else set())
         and binding["schema_version"] in ("mas-standalone-root-persistence-profile/1.0",
                                            "mas-standalone-root-persistence-profile/1.1")
         and config["schema_version"] == ("mas-standalone-fixed-deployment/1.1" if current else
                                         "mas-standalone-fixed-deployment/1.0")
         and binding["admission_id"] == ADMISSION_ID
         and type(binding["consumer_source_commit"]) is str and bool(_GIT.fullmatch(binding["consumer_source_commit"]))
         and binding["owner_module"] == "path_b_start_freeze_r1.runner_persistence_r1"
         and binding["restart_policy"] == "same_original_store_normal_close_existing_only"
         and type(binding["initial_prior_owner_constructors"]) is int and binding["initial_prior_owner_constructors"] == 9,
         "ECO_PERSISTENCE_EXACT_PROFILE_BINDING_REQUIRED")
    if current:
        need(binding["persistence_version"] == CURRENT_VERSION, "ECO_PERSISTENCE_EXACT_VERSION_REQUIRED")
    return CURRENT_VERSION if current else None


def _configured_version(authority):
    try:
        raw = authority.read(PROFILE)
    except FileNotFoundError:
        return None
    return _profile_binding(document(raw))


def restored_binding_values(receipt, admission_pin):
    obs = receipt["observation"]
    return {"admission_ref": ADMISSION_ID + ":sha256:" + admission_pin["sha256"],
            "root_registration_ref": receipt["base_registration_ref"],
            "source_refs": [obs[key] for key in ("result_ref", "project_context_ref", "freeze_read_ref",
                                                "dispatch_record_ref", "final_delivery_ref")]
                           + [admission_pin, receipt["base_registration_ref"], receipt["base_nonrevocation_ref"]]}


def validate_historical_binding(current, historical):
    need(current.get("schema_version") == CURRENT_ADMISSION_SCHEMA
         and historical.get("schema_version") == ADMISSION_SCHEMA
         and current.get("historical_binding") == HISTORICAL_BINDING
         and set(current) == set(historical) | {"historical_binding"}, "ECO_PERSISTENCE_HISTORICAL_BINDING_REQUIRED")
    need(all(current[key] == historical[key] for key in historical if key not in ("schema_version", "consumer"))
         and {key: value for key, value in current["consumer"].items() if key != "source"}
             == {key: value for key, value in historical["consumer"].items() if key != "source"},
         "ECO_PERSISTENCE_HISTORICAL_SCOPE_MISMATCH")
    before, after = historical["consumer"]["source"]["members"], current["consumer"]["source"]["members"]
    def scope(rows):
        return [(row["source_path"], row["installed_relative_to_workspace"]) for row in rows]
    need(len(before) == len(after) == 63 and scope(before) == scope(after)
         and len(set(scope(before))) == 63, "ECO_PERSISTENCE_HISTORICAL_SOURCE_SCOPE_MISMATCH")


def _load_historical_binding(authority, receipt):
    need(receipt.get("historical_binding") == HISTORICAL_BINDING, "ECO_PERSISTENCE_HISTORICAL_BINDING_REQUIRED")
    raws = {key: authority.read(ref["path"], ref) for key, ref in HISTORICAL_BINDING.items()}
    historical, delivery, accepted = (document(raws[key]) for key in ("admission_ref", "delivery_ref", "acceptance_ref"))
    _schema(authority, "admission", historical)
    _schema(authority, "delivery", delivery)
    need(type(accepted) is dict and set(accepted) == {"schema_version", "accepted_by_thread_id", "root_commit",
         "root_tree", "delivery_pin", "admission_pin", "base_registration_pin"}
         and accepted["schema_version"] == ACCEPTANCE_SCHEMA and accepted["accepted_by_thread_id"] == original_authority.MAS_THREAD
         and accepted["root_commit"] == delivery["root_source"]["commit"]
         and accepted["root_tree"] == delivery["root_source"]["tree"]
         and accepted["delivery_pin"] == HISTORICAL_BINDING["delivery_ref"]
         and accepted["admission_pin"] == delivery["admission_pin"] == HISTORICAL_BINDING["admission_ref"]
         and accepted["base_registration_pin"] == historical["base_registration_ref"],
         "ECO_PERSISTENCE_HISTORICAL_ACCEPTANCE_MISMATCH")
    rows = [row for row in delivery["root_source"]["members"]
            if row["installed_relative_to_workspace"] == ADMISSION]
    copies = [row for row in delivery["copy_vector"] if row["installed_relative_to_workspace"] == ADMISSION]
    need(len(rows) == len(copies) == 1 and rows[0] == copies[0]
         and {key: rows[0][key] for key in ("bytes", "sha256")} == pin(raws["admission_ref"])
         and rows[0]["git_blob"] == original_authority._git_blob(raws["admission_ref"]),
         "ECO_PERSISTENCE_HISTORICAL_MEMBERSHIP_MISMATCH")
    validate_historical_binding(receipt, historical)
    # The accepted old source tuple is provenance. Never project it over the
    # current installed Code or replay its old deployment/copy vector.
    return {"receipt": historical, "admission_pin": dict(HISTORICAL_BINDING["admission_ref"])}


def _validate_current_profile(authority, admission, delivery):
    config = document(authority.read(PROFILE))
    need(_profile_binding(config) == CURRENT_VERSION, "ECO_PERSISTENCE_CURRENT_PROFILE_REQUIRED")
    binding, obs, owner = config["owner_cold_start_binding"], admission["observation"], admission["owner_store_identity"]
    expected = [{"relative_path": row["installed_relative_to_workspace"], "bytes": row["bytes"], "sha256": row["sha256"]}
                for row in admission["consumer"]["source"]["members"]]
    need(binding["consumer_source_commit"] == admission["consumer"]["source"]["commit"]
         and config["source_pins"] == sorted(expected, key=lambda row: row["relative_path"]),
         "ECO_PERSISTENCE_CURRENT_PROFILE_SOURCE_MISMATCH")
    copies = [row for row in delivery["copy_vector"] if row["installed_relative_to_workspace"] == PROFILE]
    rows = [row for row in delivery["root_source"]["members"] if row["installed_relative_to_workspace"] == PROFILE]
    need(len(rows) == len(copies) == 1 and rows[0] == copies[0]
         and {key: rows[0][key] for key in ("bytes", "sha256")} == pin(authority.read(PROFILE)),
         "ECO_PERSISTENCE_CURRENT_PROFILE_NOT_ROOT_MEMBER")
    stored = config["original_store"]
    expected_path = os.path.normcase(os.path.abspath(_workspace() / original_authority.relative(stored["relative_path"])))
    actual_path = os.path.normcase(os.path.abspath(owner["database_path"]))
    need(config["freeze"]["freeze_id"] == obs["freeze_id"]
         and config["freeze"]["saved_record_sha256"] == obs["saved_freeze_record_sha256"]
         and config["project_context"]["context_id"] == obs["project_context_id"]
         and expected_path == actual_path and stored["device"] == owner["device"] and stored["inode"] == owner["inode"]
         and stored["scope"] == owner["owner_scope"] and stored["project_id"] == owner["project_id"],
         "ECO_PERSISTENCE_CURRENT_PROFILE_SCOPE_MISMATCH")


class PersistenceNotBound(ValueError):
    """Typed missing scoped authority; no transaction has been entered."""


def source_refs(authority):
    refs = []
    for name in SOURCE_FILES:
        path = PACKAGE + "/" + name
        raw = authority.read(path)
        refs.append({"path": path, **pin(raw)})
    path = Path(__file__).resolve().parents[1].relative_to(_workspace()).as_posix() + "/path_b_start_freeze_r1/owner_store.py"
    refs.append({"path": path, **pin(authority.read(path))})
    return refs


def _schema(authority, name, value):
    raw = authority.read(PACKAGE + "/schema/" + name + ".schema.json")
    errors = list(Draft202012Validator(document(raw)).iter_errors(value))
    need(not errors, "ECO_PERSISTENCE_ROOT_" + name.upper() + "_SCHEMA_INVALID")


def _load_additional(authority, *, independently_verified=None, persistence_version=None):
    paths = _binding_paths(persistence_version)
    try:
        delivery_raw = authority.read(paths["delivery"])
    except FileNotFoundError as error:
        raise PersistenceNotBound("ROOT_ECO_RESULT_PERSISTENCE_NOT_BOUND") from error
    delivery = document(delivery_raw)
    _schema(authority, "delivery", delivery)
    if independently_verified is None:
        try:
            expected = document(authority.read(paths["acceptance"]))
        except FileNotFoundError as error:
            raise PersistenceNotBound("ROOT_ECO_RESULT_PERSISTENCE_NOT_ACCEPTED") from error
    else:
        expected = independently_verified
    need(type(expected) is dict and set(expected) == {"schema_version", "accepted_by_thread_id",
         "root_commit", "root_tree", "delivery_pin", "admission_pin", "base_registration_pin"} and
         expected["schema_version"] == ACCEPTANCE_SCHEMA and
         expected["accepted_by_thread_id"] == original_authority.MAS_THREAD,
         "ECO_PERSISTENCE_ORIGINAL_MAS_ACCEPTANCE_REQUIRED")
    root_source = delivery["root_source"]
    need(expected["root_commit"] == root_source["commit"] and expected["root_tree"] == root_source["tree"] and
         expected["delivery_pin"] == {"path": paths["delivery"], **pin(delivery_raw)},
         "ECO_PERSISTENCE_INDEPENDENT_ROOT_DELIVERY_PIN_MISMATCH")
    authority._copy_vector(delivery["copy_vector"])
    authority._projection(root_source)
    originals = {row["source_path"]: row for row in root_source["members"]}
    need(len(originals) == len(root_source["members"]), "ECO_PERSISTENCE_ROOT_SOURCE_MEMBER_CONFLICT")
    for row in delivery["copy_vector"]:
        original = originals.get(row["source_path"])
        need(original is not None and all(row[key] == original[key] for key in ("git_blob", "bytes", "sha256")),
             "ECO_PERSISTENCE_COPY_NOT_IN_ROOT_SOURCE")
        raw = authority.read(row["installed_relative_to_workspace"], row)
        need(original_authority._git_blob(raw) == row["git_blob"], "ECO_PERSISTENCE_ROOT_GIT_BLOB_MISMATCH")
    admission_pin = delivery["admission_pin"]
    need(admission_pin == expected["admission_pin"] and authority.resolve_pin(admission_pin) == paths["admission"],
         "ECO_PERSISTENCE_FIXED_ROOT_ADMISSION_PIN_REQUIRED")
    rows = [row for row in root_source["members"] if row["installed_relative_to_workspace"] == paths["admission"]]
    need(len(rows) == 1 and {key: rows[0][key] for key in ("bytes", "sha256")} ==
         {key: admission_pin[key] for key in ("bytes", "sha256")}, "ECO_PERSISTENCE_ADMISSION_NOT_IN_ROOT_SOURCE")
    admission_raw = authority.read(paths["admission"], admission_pin)
    admission = document(admission_raw)
    _schema(authority, "admission", admission)
    need(admission["schema_version"] == (ADMISSION_SCHEMA if persistence_version is None else CURRENT_ADMISSION_SCHEMA),
         "ECO_PERSISTENCE_VERSION_SCHEMA_MISMATCH")
    need(admission["admission_id"] == ADMISSION_ID and admission["issuer"]["thread_id"] == original_authority.ROOT_THREAD and
         admission["consumer"]["thread_id"] == original_authority.MAS_THREAD,
         "ECO_PERSISTENCE_ORIGINAL_ROOT_AND_MAS_REQUIRED")
    registration_pin = {"path": original_authority.REGISTRATION, **pin(authority.read(original_authority.REGISTRATION))}
    need(admission["base_registration_ref"] == registration_pin == expected["base_registration_pin"],
         "ECO_PERSISTENCE_CURRENT_R5_REGISTRATION_REQUIRED")
    need(admission["base_nonrevocation_ref"] == {"path": original_authority.NONREVOCATION,
         **pin(authority.read(original_authority.NONREVOCATION))}, "ECO_PERSISTENCE_CURRENT_R5_NONREVOCATION_REQUIRED")
    scope = authority.registration["project_scope"]
    observation = admission["observation"]
    need(observation["freeze_id"] == scope["freeze_id"] == scope["input_sha256"] and
         observation["saved_freeze_record_sha256"] == scope["saved_record_sha256"],
         "ECO_PERSISTENCE_ROOT_FREEZE_BINDING_MISMATCH")
    authority._projection(admission["consumer"]["source"], consumer=True)
    authority.assert_source_refs(source_refs(authority))
    if persistence_version is not None:
        _validate_current_profile(authority, admission, delivery)
    authority.replay()
    return admission, {"path": paths["admission"], **pin(admission_raw)}


class PersistenceAdmission:
    """Fixed-file preflight without Store construction, connection or SQL.

    This exact opaque class can be retained by the original main-loop owner.
    Supplying an instance alone proves nothing: load and every replay verify the
    independently accepted original Root bytes and held Source descriptors.
    """
    def __init__(self):
        self.authority = None
        self.receipt = self.admission_pin = None
        self.delivery_path = DELIVERY
        self.historical_binding = None

    def load(self):
        need(self.authority is None, "ECO_PERSISTENCE_ADMISSION_ALREADY_LOADED")
        try:
            self.authority = original_authority.Authority().load()
            version = _configured_version(self.authority)
            self.delivery_path = _binding_paths(version)["delivery"]
            self.receipt, self.admission_pin = _load_additional(self.authority, persistence_version=version)
            if version is not None:
                self.historical_binding = _load_historical_binding(self.authority, self.receipt)
            self.replay()
            return self
        except BaseException:
            self.close()
            raise

    def replay(self):
        need(type(self.authority) is original_authority.Authority and not self.authority.closed and
             self.receipt is not None and self.admission_pin is not None,
             "ECO_PERSISTENCE_ROOT_CUSTODY_CLOSED_OR_UNLOADED")
        need(document(self.authority.read(self.admission_pin["path"], self.admission_pin)) == self.receipt,
             "ECO_PERSISTENCE_ADMISSION_VIEW_CHANGED")
        if self.historical_binding is not None:
            old_pin = HISTORICAL_BINDING["admission_ref"]
            need(self.historical_binding["admission_pin"] == old_pin
                 and document(self.authority.read(old_pin["path"], old_pin)) == self.historical_binding["receipt"],
                 "ECO_PERSISTENCE_HISTORICAL_VIEW_CHANGED")
        self.authority.replay()

    def preflight_original_observation(self):
        """Validate fixed original payload pins before the sole Store opens."""
        self.replay()
        obs = self.receipt["observation"]
        raw = self.authority.read_pin(obs["result_ref"])
        ctx = self.authority.read_pin(obs["project_context_ref"])
        identity = result_identity(raw, ctx, fixture_only=False)
        need(all(identity[key] == obs[key] for key in
                 ("project_context_id", "run_id", "observed_at", "result_status", "claim_ceiling")),
             "ECO_PERSISTENCE_ROOT_ORIGINAL_RESULT_IDENTITY_MISMATCH")
        frozen = document(self.authority.read_pin(obs["freeze_read_ref"]))
        need(frozen.get("freeze_id") == obs["freeze_id"] and frozen.get("input_sha256") == obs["freeze_id"] and
             frozen.get("saved_record_sha256") == obs["saved_freeze_record_sha256"] and
             frozen.get("fixture_only") is False and frozen.get("accepted_saved_by_original_owner") is True,
             "ECO_PERSISTENCE_ORIGINAL_FREEZE_READ_MISMATCH")
        saved_raw = frozen.get("original_saved_raw_utf8", "").encode("utf-8")
        need(sha(saved_raw) == obs["saved_freeze_record_sha256"], "ECO_PERSISTENCE_ORIGINAL_FREEZE_BYTES_MISMATCH")
        dispatch = document(self.authority.read_pin(obs["dispatch_record_ref"]))
        run = dispatch.get("business_status", {}).get("body", {}).get("last_run", {})
        need(run.get("run_id") == obs["run_id"] and run.get("project_context_id") == obs["project_context_id"] and
             run.get("observed_at") == obs["observed_at"], "ECO_PERSISTENCE_ORIGINAL_DISPATCH_RUN_MISMATCH")
        original = dispatch.get("eco_after", {})
        need({key: original.get(key) for key in ("bytes", "sha256")} ==
             {key: obs["result_ref"][key] for key in ("bytes", "sha256")} and original.get("body") == document(raw),
             "ECO_PERSISTENCE_ORIGINAL_HTTP_CAPTURE_MISMATCH")
        expected = original_authority.REGISTRATION_ID + ":sha256:" + self.receipt["base_registration_ref"]["sha256"]
        need(document(raw)["consumer_attempts"]["project_cost_owner"]["qualification_ref"] == expected,
             "ECO_PERSISTENCE_R5_ECONOMIC_OWNER_REFERENCE_MISMATCH")
        self.authority.read_pin(obs["final_delivery_ref"])
        self.replay()
        return {"status": "exact_original_observation_preflight_passed", "result_ref": obs["result_ref"],
                "run_id": obs["run_id"], "project_context_id": obs["project_context_id"],
                "freeze_id": obs["freeze_id"], "Store_constructor_calls": 0, "Store_called": False, "ECO_called": False}

    def close(self):
        if self.authority is not None:
            self.authority.close()


class RootPersistenceQualification:
    """Fixed current Root gate retained for one original-owner use."""
    def __init__(self, entry, cmd, *, operation, admission=None):
        self.entry, self.command, self.operation = entry, dict(cmd), operation
        self.authority = None
        self.result_raw = self.context_raw = None
        self._admission = admission
        self._owned_admission = admission is None

    def __enter__(self):
        try:
            if self._admission is None:
                self._admission = PersistenceAdmission().load()
            need(type(self._admission) is PersistenceAdmission, "ECO_PERSISTENCE_FIXED_ADMISSION_CLASS_REQUIRED")
            self._admission.replay()
            self.authority = self._admission.authority
            self.receipt, self.admission_pin = self._admission.receipt, self._admission.admission_pin
            need(self.operation in self.receipt["permitted_operations"], "ECO_PERSISTENCE_OPERATION_NOT_PERMITTED")
            need(self.entry._identity() == self.receipt["owner_store_identity"], "ECO_PERSISTENCE_ORIGINAL_STORE_SCOPE_MISMATCH")
            obs = self.receipt["observation"]
            need(self.command["expected_freeze_id"] == obs["freeze_id"] and
                 self.command["expected_result_sha256"] == obs["result_ref"]["sha256"],
                 "ECO_PERSISTENCE_SCOPED_COMMAND_MISMATCH")
            values = restored_binding_values(self.receipt, self.admission_pin)
            self.admission_ref, self.root_registration_ref, self.source_refs = (values[key] for key in
                ("admission_ref", "root_registration_ref", "source_refs"))
            if self.operation == SAVE_OPERATION:
                self._admission.preflight_original_observation()
                self.result_raw = self.authority.read_pin(obs["result_ref"])
                self.context_raw = self.authority.read_pin(obs["project_context_ref"])
                frozen = document(self.authority.read_pin(obs["freeze_read_ref"]))
                need(frozen.get("freeze_id") == obs["freeze_id"] and frozen.get("input_sha256") == obs["freeze_id"] and
                     frozen.get("saved_record_sha256") == obs["saved_freeze_record_sha256"] and
                     frozen.get("fixture_only") is False and frozen.get("accepted_saved_by_original_owner") is True,
                     "ECO_PERSISTENCE_ORIGINAL_FREEZE_READ_MISMATCH")
                self._frozen_original_raw = frozen.get("original_saved_raw_utf8", "").encode("utf-8")
                need(sha(self._frozen_original_raw) == obs["saved_freeze_record_sha256"],
                     "ECO_PERSISTENCE_ORIGINAL_FREEZE_BYTES_MISMATCH")
                dispatch = document(self.authority.read_pin(obs["dispatch_record_ref"]))
                run = dispatch.get("business_status", {}).get("body", {}).get("last_run", {})
                need(run.get("run_id") == obs["run_id"] and run.get("project_context_id") == obs["project_context_id"] and
                     run.get("observed_at") == obs["observed_at"], "ECO_PERSISTENCE_ORIGINAL_DISPATCH_RUN_MISMATCH")
                original = dispatch.get("eco_after", {})
                need({key: original.get(key) for key in ("bytes", "sha256")} ==
                     {key: obs["result_ref"][key] for key in ("bytes", "sha256")} and
                     original.get("body") == document(self.result_raw), "ECO_PERSISTENCE_ORIGINAL_HTTP_CAPTURE_MISMATCH")
                self.authority.read_pin(obs["final_delivery_ref"])
            self.replay()
            return self
        except BaseException:
            self.close()
            raise

    def __exit__(self, *_):
        self.close()

    def close(self):
        if self._owned_admission and self._admission is not None:
            self._admission.close()

    def replay(self):
        need(self._admission is not None, "ECO_PERSISTENCE_ROOT_CUSTODY_CLOSED")
        self._admission.replay()

    def _identity(self, identity):
        obs = self.receipt["observation"]
        need(all(identity[key] == obs[key] for key in ("project_context_id", "run_id", "observed_at", "result_status", "claim_ceiling")),
             "ECO_PERSISTENCE_ROOT_ORIGINAL_RESULT_IDENTITY_MISMATCH")

    def validate(self, entry, cmd, identity, frozen_raw):
        need(entry is self.entry and dict(cmd) == self.command, "ECO_PERSISTENCE_QUALIFIED_OWNER_COMMAND_MISMATCH")
        self._identity(identity)
        need(frozen_raw == self._frozen_original_raw and sha(frozen_raw) == self.receipt["observation"]["saved_freeze_record_sha256"],
             "ECO_PERSISTENCE_ORIGINAL_STORED_FREEZE_MISMATCH")
        # Retain the original R5 economic owner's exact qualification reference.
        result = document(self.result_raw)
        expected = original_authority.REGISTRATION_ID + ":sha256:" + self.receipt["base_registration_ref"]["sha256"]
        need(result["consumer_attempts"]["project_cost_owner"]["qualification_ref"] == expected,
             "ECO_PERSISTENCE_R5_ECONOMIC_OWNER_REFERENCE_MISMATCH")
        self.replay()

    def validate_restored(self, entry, record, result_raw, context_raw):
        values = restored_binding_values(self.receipt, self.admission_pin)
        if record["persistence_qualification_ref"] != values["admission_ref"]:
            historical = self._admission.historical_binding
            need(historical is not None, "ECO_PERSISTENCE_RESTORED_ROOT_BINDING_MISMATCH")
            need(historical["admission_pin"] == HISTORICAL_BINDING["admission_ref"],
                 "ECO_PERSISTENCE_RESTORED_ROOT_BINDING_MISMATCH")
            validate_historical_binding(self.receipt, historical["receipt"])
            values = restored_binding_values(historical["receipt"], historical["admission_pin"])
        need(entry is self.entry and record["persistence_qualification_ref"] == values["admission_ref"] and
             record["root_registration_ref"] == values["root_registration_ref"] and record["source_refs"] == values["source_refs"],
             "ECO_PERSISTENCE_RESTORED_ROOT_BINDING_MISMATCH")
        obs = self.receipt["observation"]
        need(record.get("owner_store_identity") == self.receipt["owner_store_identity"]
             and record.get("freeze_id") == obs["freeze_id"]
             and record.get("result_id") == obs["result_ref"]["sha256"],
             "ECO_PERSISTENCE_RESTORED_SCOPE_MISMATCH")
        need(pin(result_raw) == {key: obs["result_ref"][key] for key in ("bytes", "sha256")} and
             pin(context_raw) == {key: obs["project_context_ref"][key] for key in ("bytes", "sha256")} and
             record["saved_freeze_record_sha256"] == obs["saved_freeze_record_sha256"],
             "ECO_PERSISTENCE_RESTORED_ORIGINAL_BYTES_MISMATCH")
        self._identity(result_identity(result_raw, context_raw, fixture_only=False))

    def validate_existing_record(self, entry, saved, candidate, result_raw, context_raw):
        """Authorize reuse of original immutable bytes, never a record rewrite."""
        self.validate_restored(entry, saved, result_raw, context_raw)
        current = restored_binding_values(self.receipt, self.admission_pin)
        need(candidate["persistence_qualification_ref"] == current["admission_ref"]
             and candidate["source_refs"] == current["source_refs"]
             and candidate["root_registration_ref"] == current["root_registration_ref"],
             "ECO_PERSISTENCE_CURRENT_RECORD_BINDING_MISMATCH")
        excluded = {"originating_command_raw_base64", "persistence_qualification_ref", "source_refs", "root_registration_ref"}
        need({key: value for key, value in saved.items() if key not in excluded}
             == {key: value for key, value in candidate.items() if key not in excluded},
             "ECO_PERSISTENCE_IMMUTABLE_RESULT_CONFLICT")
        self.replay()


def _accept_verified_persistence_delivery(*, expected_delivery_sha256, expected_root_commit, expected_root_tree,
                                        persistence_version=None):
    """Private control-plane acceptance after independent native/Git Root checks.

    Only a normal immutable acceptance file is written. There is no Store use.
    Runtime and HTTP callers have no route to this method or its expected pins.
    """
    from .contracts import digest
    digest(expected_delivery_sha256)
    need(all(type(value) is str and bool(_GIT.fullmatch(value)) for value in
             (expected_root_commit, expected_root_tree)), "ECO_PERSISTENCE_EXACT_ROOT_GIT_IDENTITY_REQUIRED")
    authority = original_authority.Authority()
    try:
        paths = _binding_paths(persistence_version)
        authority.load()
        raw = authority.read(paths["delivery"])
        need(sha(raw) == expected_delivery_sha256, "ECO_PERSISTENCE_INDEPENDENT_ROOT_SHA_MISMATCH")
        delivery = document(raw)
        expected = {"schema_version": ACCEPTANCE_SCHEMA, "accepted_by_thread_id": original_authority.MAS_THREAD,
            "root_commit": expected_root_commit, "root_tree": expected_root_tree,
            "delivery_pin": {"path": paths["delivery"], **pin(raw)}, "admission_pin": delivery["admission_pin"],
            "base_registration_pin": {"path": original_authority.REGISTRATION,
                **pin(authority.read(original_authority.REGISTRATION))}}
        receipt, _ = _load_additional(authority, independently_verified=expected, persistence_version=persistence_version)
        if persistence_version is not None:
            _load_historical_binding(authority, receipt)
        created = original_authority._write_once(paths["acceptance"], canonical(expected))
        authority.replay()
        return {"status": "accepted_exact_root_persistence_delivery" if created else "idempotent_same_root_persistence_delivery",
                "receipt": paths["acceptance"], "Store_called": False, "ordinary_acceptance_file_writes": int(created),
                "ECO_called": False, "scientific_admission_created": False}
    finally:
        authority.close()
