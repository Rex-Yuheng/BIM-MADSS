"""The one locally registered current-freeze use; no Store or service actions.

Construction verifies the fixed local Root materialization and the registered
Source commit. Assessment code is executed only from that retained Source's
original bytes in a private namespace. Later calls replay retained handles and
perform memory-only projection; they make no Git or external Root calls.
"""
from __future__ import annotations

import copy
import hashlib
import importlib.util
import itertools
from pathlib import Path
import subprocess
import sys
import types

from .inputs import RetainedEvidence as _BootstrapEvidence
from .current_frozen_env_owner_r1 import canonical, document, need, sha, FREEZE_ID, SAVED_SHA256, ROLES, MEMBERS


SOURCE_ROOT = ".bounded/mas_current_frozen_env_use_owner_source_r1"
SOURCE_COMMIT = "b212037ab93e675b1385f13f64cdcbaea8daef54"
SOURCE_TREE = "b2e5631286627548cc2accdbee8d0b1208ff92b7"
ROOT_ID = "ROOT_EXACT_CURRENT_FROZEN_FOUR_SLOT_NUMERICAL_CONSUMPTION_REGISTRATION_R1"
_RUNTIME = ".bounded/mas_product_integrated_closure_r1/product_runtime_r1/path_b_start_freeze_r1/"
ROOT_PIN = {"relative_path": _RUNTIME + ROOT_ID + ".json", "bytes": 9691,
            "sha256": "107beb2cf29f96d931ea17f900ec98ac657813e3cec873b9f303850271cb683e"}
MATERIALIZATION_PIN = {"relative_path": _RUNTIME + "ROOT_CURRENT_FROZEN_RETURN_LOCAL_MATERIALIZATION_R1.json",
    "bytes": 1747, "sha256": "669d3e8a515baa9744b9e4c3591ede41152d21bf7a9b7471f2644c58a44ba287"}
ROOT_SOURCE = {"commit": "10d16afbb972eac04fa5a758561187092a1d2447",
    "tree": "408fb39331335c2250bc253b20c1b7dd173229d9", "git_blob": "6b7bd150a5fc31580e38fd530d207dcecc2207fc"}
_INPUTS_PATH = "mas/path_b_start_freeze_r1/inputs.py"
_INPUTS_PIN = {"relative_path": SOURCE_ROOT + "/" + _INPUTS_PATH, "bytes": 28226,
              "sha256": "83fcbc373303afb41c92e303fa6e61a897f2c4307b19eadc286b97ca90bbb9a2"}
_QUALIFICATION_PATH = "MAS_CURRENT_FROZEN_SELECTED_COMPONENT_ENV_QUALIFICATION_SOURCE_R2.json"
_MODULES = ("inputs", "current_frozen_env_owner_r1", "scientific_input_reuse",
            "frozen_numeric_projection_r1", "current_frozen_env_owner_r2", "frozen_numeric_projection_r2")
_INSTANCES = itertools.count()


def _git_hash(kind, raw):
    return hashlib.sha1(kind.encode("ascii") + b" " + str(len(raw)).encode("ascii") + b"\0" + raw).hexdigest()


def _package(name, path):
    need(name not in sys.modules, "REGISTERED_SOURCE_NAMESPACE_ALREADY_PRESENT")
    value = types.ModuleType(name)
    value.__package__ = name
    value.__path__ = [str(path)]
    value.__spec__ = importlib.util.spec_from_loader(name, loader=None, is_package=True)
    sys.modules[name] = value
    if "." in name:
        parent, child = name.rsplit(".", 1)
        setattr(sys.modules[parent], child, value)


def _module(name, path, raw):
    need(name not in sys.modules, "REGISTERED_SOURCE_MODULE_ALREADY_PRESENT")
    value = types.ModuleType(name)
    value.__file__ = str(path)
    value.__package__ = name.rsplit(".", 1)[0]
    value.__spec__ = importlib.util.spec_from_loader(name, loader=None, origin=str(path))
    sys.modules[name] = value
    exec(compile(raw, str(path), "exec"), value.__dict__)
    parent, child = name.rsplit(".", 1)
    setattr(sys.modules[parent], child, value)
    return value


class RegisteredCurrentUse:
    """Keep registered original Source and static evidence alive until close().

    The caller supplies normal owner-read reports at project(), then executes
    any returned attachment proposal on its existing sole original owner. No
    caller authentication boolean, alternative Source or Root pin is accepted.
    """
    def __init__(self, workspace):
        self.workspace = Path(workspace)
        need(self.workspace.is_absolute(), "ABSOLUTE_LOCAL_WORKSPACE_REQUIRED")
        self._closed, self._projected = False, False
        self._last_projection = None
        self._evidence = None
        self._source = self.workspace / SOURCE_ROOT
        self._namespace = "_mas_registered_current_use_" + SOURCE_COMMIT + "_" + str(next(_INSTANCES))
        _package(self._namespace, self._source)
        _package(self._namespace + ".mas", self._source / "mas")
        self._family = self._namespace + ".mas.path_b_start_freeze_r1"
        _package(self._family, self._source / "mas/path_b_start_freeze_r1")
        # Bootstrap only the pinned original Source reader. The assessment
        # modules below never import their mutable runtime counterparts.
        bootstrap = _BootstrapEvidence(self.workspace)
        try:
            input_raw = bootstrap.read(_INPUTS_PIN)
            original_inputs = _module(self._family + ".inputs", self._source / _INPUTS_PATH, input_raw)
            self._evidence = original_inputs.RetainedEvidence(self.workspace)
            self._evidence.read(_INPUTS_PIN)
            bootstrap.replay()
        except BaseException:
            if self._evidence is not None:
                self._evidence.close()
            raise
        finally:
            bootstrap.close()
        try:
            self._load_static_registration()
        except BaseException:
            self.close()
            raise

    def _load_static_registration(self):
        self._root_raw = self._evidence.read(ROOT_PIN)
        root = document(self._root_raw)
        self._materialization_raw = self._evidence.read(MATERIALIZATION_PIN)
        installation = document(self._materialization_raw)
        need(installation["schema_version"] == "mas-exact-current-frozen-Root-return-local-materialization/1.0" and
             installation["local_member_pin"] == ROOT_PIN and installation["registration_id"] == ROOT_ID and
             installation["producer_domain"] == "structure_control_plane" and
             installation["installed_static_bytes_only"] is True and
             installation["runtime_requires_external_Root_source"] is False and
             all(installation[key] is False for key in ("Store_called", "ENV_called", "Host_called", "authority_activated")),
             "EXACT_INSTALLED_ROOT_SOURCE_MATERIALIZATION_REQUIRED")
        producer = installation["producer_source"]
        need(all(producer[key] == value for key, value in ROOT_SOURCE.items()) and
             producer["member_path"] == ROOT_ID + ".json" and producer["bytes"] == ROOT_PIN["bytes"] and
             producer["sha256"] == ROOT_PIN["sha256"] and _git_hash("blob", self._root_raw) == ROOT_SOURCE["git_blob"] and
             root["issuer"] == installation["Root_issuer"] and root["registration_id"] == ROOT_ID,
             "EXACT_ORIGINAL_ROOT_COMMIT_BLOB_BYTES_PIN_REQUIRED")
        need(root["execution_authorized"] is False and root["new_ENV_execution"] is False and
             root["permitted_follow_through"] == "MAS sole original owning seam may append the exact eight immutable result refs and publish the same qualified frozen numeric projection to both clients",
             "EXACT_REGISTERED_READ_AND_APPEND_FOLLOW_THROUGH_REQUIRED")
        subject = root["subject"]
        self._source_git = {"repository_id": "multi-agent-system", "commit": SOURCE_COMMIT, "tree": SOURCE_TREE}
        need(subject["source_git"] == self._source_git and len(subject["source_members"]) == 11,
             "EXACT_REGISTERED_ELEVEN_MEMBER_SOURCE_REQUIRED")
        self._source_members = copy.deepcopy(subject["source_members"])
        self._source_raw = {}
        for member in self._source_members:
            need(set(member) == {"relative_path", "bytes", "sha256", "git_blob"} and
                 member["relative_path"] not in self._source_raw, "CLOSED_UNIQUE_REGISTERED_SOURCE_MEMBER_REQUIRED")
            local_pin = {"relative_path": SOURCE_ROOT + "/" + member["relative_path"],
                         "bytes": member["bytes"], "sha256": member["sha256"]}
            raw = self._evidence.read(local_pin)
            need(_git_hash("blob", raw) == member["git_blob"], "REGISTERED_SOURCE_GIT_BLOB_MISMATCH")
            self._source_raw[member["relative_path"]] = raw
        # These are the only subprocesses. They run before the owning guard.
        prefix = ["git", "--no-optional-locks", "-C", str(self._source)]
        commit = subprocess.run(prefix + ["cat-file", "commit", SOURCE_COMMIT], check=True,
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE).stdout
        need(_git_hash("commit", commit) == SOURCE_COMMIT and
             commit.splitlines()[0] == ("tree " + SOURCE_TREE).encode("ascii"), "REGISTERED_SOURCE_COMMIT_TREE_MISMATCH")
        entries = subprocess.run(prefix + ["ls-tree", "-r", "-z", SOURCE_COMMIT], check=True,
                                 stdout=subprocess.PIPE, stderr=subprocess.PIPE).stdout
        actual_members = []
        for entry in entries.rstrip(b"\0").split(b"\0"):
            header, path = entry.split(b"\t", 1)
            mode, kind, blob = header.split(b" ")
            need(mode == b"100644" and kind == b"blob", "REGISTERED_SOURCE_REGULAR_BLOBS_REQUIRED")
            actual_members.append((path.decode("utf-8"), blob.decode("ascii")))
        need(actual_members == [(m["relative_path"], m["git_blob"]) for m in self._source_members],
             "EXACT_REGISTERED_SOURCE_GIT_MEMBER_SET_REQUIRED")
        for name in _MODULES[1:]:
            path = "mas/path_b_start_freeze_r1/" + name + ".py"
            _module(self._family + "." + name, self._source / path, self._source_raw[path])
        self._adapter = sys.modules[self._family + ".frozen_numeric_projection_r2"]
        self._qualification_raw = self._source_raw[_QUALIFICATION_PATH]
        qualification = document(self._qualification_raw)
        self._qualification_pin = copy.deepcopy(subject["qualification_reference"])
        need(len(self._qualification_raw) == self._qualification_pin["bytes"] and
             sha(self._qualification_raw) == self._qualification_pin["sha256"], "REGISTERED_QUALIFICATION_BODY_PIN_MISMATCH")
        self._qualification_record = {"reference": self._qualification_pin, "raw": self._qualification_raw}
        self._records = {name: {"reference": copy.deepcopy(pin), "raw": self._evidence.read(pin)}
                         for name, pin in qualification["evidence"].items()}
        self._root_pin = {"record_id": ROOT_ID, "bytes": ROOT_PIN["bytes"], "sha256": ROOT_PIN["sha256"]}
        self._root_record = {"reference": self._root_pin, "raw": self._root_raw}
        expectation = self._adapter.registration_expectation(qualification_record=self._qualification_record,
            evidence_records=self._records, source_git=self._source_git, source_members=self._source_members)
        self._adapter._registration(self._root_record, self._root_pin, expectation, False)
        self._binding = copy.deepcopy(qualification["binding"])
        need(self._binding["freeze_id"] == self._binding["input_sha256"] == FREEZE_ID and
             self._binding["saved_record_sha256"] == SAVED_SHA256, "EXACT_CURRENT_FROZEN_REGISTERED_TRIPLE_REQUIRED")
        self._root_source = copy.deepcopy(producer)
        self._expected_subject = copy.deepcopy(expectation["subject"])
        self.replay()

    def replay(self):
        """Replay original path/FD/native identity and bytes; never run Git."""
        need(not self._closed, "REGISTERED_CURRENT_USE_CLOSED")
        self._evidence.replay()

    def project(self, saved, *, owner_reports):
        """Use the caller's actual normal owner reads; preserve every input."""
        self._projected = False
        self.replay()
        need(type(saved) is dict, "ORIGINAL_OWNER_SAVED_FREEZE_READ_REQUIRED")
        reports = tuple(owner_reports)
        before = copy.deepcopy((saved, reports))
        packet = copy.deepcopy(saved)
        raw = packet.get("original_saved_raw")
        if "original_saved_raw_utf8" not in packet:
            need(type(raw) is bytes, "ORIGINAL_SAVED_RECORD_BYTES_REQUIRED")
            packet["original_saved_raw_utf8"] = raw.decode("utf-8")
        elif raw is not None:
            need(type(raw) is bytes and raw == packet["original_saved_raw_utf8"].encode("utf-8"),
                 "ORIGINAL_SAVED_RECORD_REPRESENTATIONS_MISMATCH")
        need(all(packet.get(key) == self._binding[key] for key in ("freeze_id", "input_sha256", "saved_record_sha256")) and
             packet.get("owner_acceptance", {}).get("owner_scope") == self._binding["original_store"]["scope"],
             "EXACT_REGISTERED_ORIGINAL_OWNER_FREEZE_REQUIRED")
        packet_before = copy.deepcopy(packet)
        result = self._adapter.project_current_frozen_owner_qualification(packet, owner_reports=reports,
            qualification_record=self._qualification_record, evidence_records=self._records,
            source_git=self._source_git, source_members=self._source_members,
            root_registration_record=self._root_record, root_registration_expected_pin=self._root_pin)
        need((saved, reports) == before and packet == packet_before, "REGISTERED_PROJECTION_MUTATED_INPUT")
        self.replay()
        need(result["status"] == "eligible_complete" and result["current_values_complete"] is True and
             result["candidate_bounds_complete"] is True and result["component"]["status"] == "eligible_complete" and
             tuple(s["role"] for s in result["slots"]) == ROLES and
             all(s["status"] == "eligible_complete" and s["pool_complete"] for s in result["slots"]) and
             tuple(member["member_record_id"] for slot in result["slots"] for member in slot["pool_members"]) == MEMBERS,
             "REGISTERED_CURRENT_USE_PROJECTION_UNAVAILABLE:" + "|".join(d["reason"] for d in result["diagnostics"]))
        need(all(result["effects"].get(key) is False for key in
             ("Store_called", "Store_written", "ENV_called", "Host_called", "Start_B_started", "formal_search_enabled")),
             "REGISTERED_CURRENT_USE_MUST_REMAIN_READ_ONLY")
        self._last_projection = copy.deepcopy(result)
        self._projected = True
        return result

    def attachment_request_raw(self):
        """Propose the exact eight immutable links; execute no persistence."""
        self.replay()
        need(self._projected, "COMPLETE_REGISTERED_OWNER_PROJECTION_REQUIRED_BEFORE_ATTACHMENT")
        refs = []
        for slot in self._last_projection["slots"]:
            for member in slot["pool_members"]:
                refs.append({"role": slot["role"], "slot_instance_id": slot["slot_instance_id"],
                    "member_record_id": member["member_record_id"], "freeze_id": FREEZE_ID,
                    "input_sha256": FREEZE_ID, "saved_record_sha256": SAVED_SHA256,
                    "original_result_reference": copy.deepcopy(member["reference"]),
                    "qualification_reference": copy.deepcopy(self._qualification_pin),
                    "root_registration_reference": copy.deepcopy(self._root_pin)})
        need(tuple(row["member_record_id"] for row in refs) == MEMBERS, "EXACT_EIGHT_REGISTERED_LINKS_REQUIRED")
        return canonical({"schema_version": "mas-path-b-result-references/1.0",
            "request_id": "registered-current-use-" + FREEZE_ID + "-" + ROOT_PIN["sha256"],
            "freeze_id": FREEZE_ID, "input_sha256": FREEZE_ID, "result_references": refs})

    def receipt(self):
        self.replay()
        return {"schema_version": "mas-registered-current-frozen-use-custody/1.0",
            "local_static_only": True, "external_Root_source_read_at_runtime": False,
            "Root_origin_basis": "exact_parent_verified_original_Root_source_local_materialization",
            "original_Root_source": copy.deepcopy(self._root_source),
            "local_Root_return_pin": copy.deepcopy(ROOT_PIN), "local_materialization_pin": copy.deepcopy(MATERIALIZATION_PIN),
            "root_registration_reference": copy.deepcopy(self._root_pin),
            "qualification_reference": copy.deepcopy(self._qualification_pin),
            "source_git": copy.deepcopy(self._source_git), "source_members": copy.deepcopy(self._source_members),
            "source_namespace": self._namespace, "assessment_modules_from_registered_original_Source": True,
            "expected_registered_subject": copy.deepcopy(self._expected_subject), "freeze_binding": copy.deepcopy(self._binding),
            "custody": self._evidence.receipt(), "complete_owner_projection_observed": self._projected,
            "last_projection_sha256": None if self._last_projection is None else self._last_projection["projection_sha256"],
            "effects": {"Store_called": False, "Store_written": False, "ENV_called": False,
                "Host_called": False, "authority_activated": False, "formal_search_enabled": False}}

    def close(self):
        if not self._closed:
            if self._evidence is not None:
                self._evidence.close()
            self._closed = True

    def __enter__(self):
        self.replay()
        return self

    def __exit__(self, *_):
        self.close()


__all__ = ["RegisteredCurrentUse"]
