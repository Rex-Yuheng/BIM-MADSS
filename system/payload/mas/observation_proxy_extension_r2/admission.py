"""Root-qualified observation proxy with exact delivery-selected current policies.

The new fixed MAS acceptance must be issued only after independent readback of
the Root commit/tree and exact delivery blob. Self-declared issuer strings,
caller-selected paths and schema-valid candidate files confer no qualification.
This module reads files only. It opens no Store, HTTP port or business tool.
"""
from __future__ import annotations

from contextlib import ExitStack
from pathlib import Path
import re
import sys

MAS = Path(__file__).resolve().parents[1]
if str(MAS) not in sys.path:
    sys.path.insert(0, str(MAS))


if __name__ == "__main__":
    helper_directory = MAS.parent / "standalone_runtime_r1"
    if str(helper_directory) not in sys.path:
        sys.path.insert(0, str(helper_directory))
    from normal_entry_pool_bridge_r1 import normal_source_custody
    with normal_source_custody(MAS.parent):
        from observation_proxy_extension_r2.admission import _main_with_source_custody
        result = _main_with_source_custody()
    raise SystemExit(result)

from production_owner_bridge_r1.core import (
    NO_EFFECTS, ROOT_THREAD, RUNTIME_RELATIVE, canonical, document, need, pin, workspace)
from production_owner_bridge_r1.retained import RetainedFiles
from project_demo_context_r1.admission import DemoContextAdmission

MAS_THREAD = "01a1231f-1198-7da1-8706-848a8a19423c"
PACKAGE = RUNTIME_RELATIVE + "/mas/observation_proxy_extension_r2"
ACCEPTANCE = PACKAGE + "/root_binding/ACCEPTED_OBSERVATION_PROXY_BINDING_R2.json"
DELIVERY = PACKAGE + "/root_binding/ROOT_OBSERVATION_PROXY_DELIVERY_R2.json"
POLICY = PACKAGE + "/root_binding/ROOT_OBSERVATION_PROXY_POLICY_R4.json"
NONREVOCATION = PACKAGE + "/root_binding/ROOT_OBSERVATION_PROXY_NONREVOCATION_R4.json"
SOURCE_NAMES = (
    "mas/new_model_display_r4/display_server.mjs",
    "mas/observation_proxy_extension_r2/__init__.py",
    "mas/observation_proxy_extension_r2/admission.py",
    "standalone_runtime_r1/services_observation_r2.py",
    "standalone_runtime_r1/mas_independent_observation_r2.py",
    "standalone_runtime_r1/mas_observation_r2.ps1",
)
CONTEXT_REF = {"bytes": 34772, "relative_path": ".bounded/mas_product_integrated_closure_r1/product_runtime_r1/mas/production_owner_bridge_r1/root_binding/material_pipeline_v3_web_routes_20261015_r1/ROOT_DEMO_CONTEXT_SOURCE_PINS_R18.json", "sha256": "b2791dfb00eb732d48decc29e97380034ca99b0772d1f867f6f67b2d86ba975c"}
R3_SOURCE = RUNTIME_RELATIVE + "/mas/new_model_display_r3/display_server.mjs"
ROUTE = {"method": "GET", "path": "/api/project-assessment/observation"}
ISSUER = {"owner": "structure_control_plane", "role": "Root", "thread_id": ROOT_THREAD}
HEX = re.compile(r"[a-f0-9]{64}\Z")
GIT = re.compile(r"[a-f0-9]{40}\Z")


def reference(value, fixed=None):
    need(type(value) is dict and set(value) == {"relative_path", "bytes", "sha256"},
         "OBSERVATION_EXTENSION_CLOSED_REFERENCE_REQUIRED")
    name = value["relative_path"]
    need(type(name) is str and bool(name) and "\\" not in name and ":" not in name and
         not name.startswith("/") and all(part not in ("", ".", "..") for part in name.split("/")) and
         type(value["bytes"]) is int and 0 < value["bytes"] <= 2 * 1024 * 1024 and
         type(value["sha256"]) is str and bool(HEX.fullmatch(value["sha256"])),
         "OBSERVATION_EXTENSION_FIXED_RELATIVE_PIN_REQUIRED")
    need(fixed is None or name == fixed, "OBSERVATION_EXTENSION_FIXED_AUTHORITY_PATH_REQUIRED")
    return value


class ObservationProxyAdmission:
    def __init__(self):
        self.root = workspace()
        need(Path(__file__).resolve() == self.root / PACKAGE / "admission.py",
             "OBSERVATION_EXTENSION_FIXED_INSTALLED_ORIGIN_REQUIRED")
        self.stack, self.held, self.context = ExitStack(), [], None
        self.policy = self.policy_ref = None
        self.nonrevocation_ref = self.retained_context_policy_ref = None
        self.retained_r3_source_ref = None
        self.delivery_held = None
        self.closed = False

    def read(self, ref, fixed=None):
        reference(ref, fixed)
        held = self.stack.enter_context(RetainedFiles(self.root, [ref]))
        self.held.append(held)
        return document(held.raw[ref["relative_path"]])

    def load(self):
        try:
            path = self.root / ACCEPTANCE
            need(path.is_file(), "OBSERVATION_EXTENSION_EXACT_ROOT_ACCEPTANCE_NOT_BOUND")
            raw = path.read_bytes()
            accepted = self.read({"relative_path": ACCEPTANCE, **pin(raw)}, ACCEPTANCE)
            need(set(accepted) == {"schema_version", "status", "accepted_by_thread_id",
                 "root_commit", "root_tree", "delivery_ref"} and
                 accepted["schema_version"] == "mas-observation-proxy-accepted-binding/1.0" and
                 accepted["status"] == "accepted_independent_root_readback" and
                 accepted["accepted_by_thread_id"] == MAS_THREAD and
                 all(type(accepted[key]) is str and GIT.fullmatch(accepted[key]) for key in ("root_commit", "root_tree")),
                 "OBSERVATION_EXTENSION_ORIGINAL_MAS_ROOT_READBACK_REQUIRED")
            delivery = self.read(accepted["delivery_ref"], DELIVERY)
            self.delivery_held = self.held[-1]
            need(set(delivery) == {"schema_version", "issuer", "current_binding", "root_source",
                 "policy_ref", "nonrevocation_ref"} and
                 delivery["schema_version"] == "root-observation-proxy-delivery/1.0" and
                 delivery["issuer"] == ISSUER and
                 type(delivery["root_source"]) is dict and
                 delivery["root_source"].get("commit") == accepted["root_commit"] and
                 delivery["root_source"].get("tree") == accepted["root_tree"],
                 "OBSERVATION_EXTENSION_ACCEPTED_ROOT_DELIVERY_MISMATCH")
            self.context = DemoContextAdmission()
            self.context.load()
            gate = self.context.port.base_gate()
            need(delivery["current_binding"] == gate.admission["current_binding"],
                 "OBSERVATION_EXTENSION_CURRENT_ROOT_BINDING_MISMATCH")
            gate.authority._projection(delivery["root_source"])
            # Trust selection only after the owning Root projection has qualified.
            for key in ("policy_ref", "nonrevocation_ref"):
                ref = reference(delivery[key])
                matches = [row for row in delivery["root_source"]["members"] if
                           row.get("installed_relative_to_workspace") == ref["relative_path"]]
                need(len(matches) == 1 and all(matches[0].get(item) == ref[item] for item in ("bytes", "sha256")),
                     "OBSERVATION_EXTENSION_POLICY_NOT_IN_ACCEPTED_ROOT_SOURCE")
            policy = self.read(delivery["policy_ref"])
            keys = {"schema_version", "issuer", "decision", "fixture_only", "current_binding",
                    "mode_id", "workflow_path", "retained_context_policy_ref", "retained_r3_source_ref",
                    "source_files", "web_entry", "web_arguments", "upstream", "route", "timeout_ms",
                    "response_limit_bytes", "read_only", "effects"}
            need(set(policy) == keys and policy["schema_version"] == "root-observation-proxy-policy/1.0" and
                 policy["issuer"] == ISSUER and policy["decision"] == "accepted_exact_read_only_observation_proxy_extension" and
                 policy["fixture_only"] is False and policy["current_binding"] == delivery["current_binding"] and
                 policy["mode_id"] == "material_mode" and policy["workflow_path"] == "path_a_quick_feedback" and
                 policy["retained_context_policy_ref"] == reference(self.context.policy_ref) and
                 policy["web_entry"] == "mas/new_model_display_r4/display_server.mjs" and
                 policy["web_arguments"] == ["--port", "43808", "--mas-status-port", "44909"] and
                 policy["upstream"] == {"hostname": "127.0.0.1", "port": 44919} and policy["route"] == ROUTE and
                 type(policy["timeout_ms"]) is int and policy["timeout_ms"] == 60000 and
                 type(policy["response_limit_bytes"]) is int and policy["response_limit_bytes"] == 16 * 1024 * 1024 and
                 policy["read_only"] is True and policy["effects"] == NO_EFFECTS,
                 "OBSERVATION_EXTENSION_EXACT_READ_ONLY_POLICY_REQUIRED")
            retained_r3 = reference(policy["retained_r3_source_ref"], R3_SOURCE)
            matches = [row for row in delivery["root_source"]["members"] if
                       row.get("installed_relative_to_workspace") == R3_SOURCE]
            need(len(matches) == 1 and all(matches[0].get(key) == retained_r3[key] for key in ("bytes", "sha256"))
                 and type(matches[0].get("source_path")) is str and bool(matches[0]["source_path"])
                 and type(matches[0].get("git_blob")) is str and GIT.fullmatch(matches[0]["git_blob"]),
                 "OBSERVATION_EXTENSION_R3_NOT_IN_ACCEPTED_ROOT_SOURCE")
            sources = policy["source_files"]
            expected = {RUNTIME_RELATIVE + "/" + name for name in SOURCE_NAMES}
            need(type(sources) is list and len(sources) == len(expected) and
                 {reference(row)["relative_path"] for row in sources} == expected,
                 "OBSERVATION_EXTENSION_EXACT_SIX_SOURCE_FILES_REQUIRED")
            held = self.stack.enter_context(RetainedFiles(self.root, [*sources, retained_r3]))
            self.held.append(held)
            revocation = self.read(delivery["nonrevocation_ref"])
            need(set(revocation) == {"schema_version", "issuer", "status", "current_binding", "policy_ref"} and
                 revocation["schema_version"] == "root-observation-proxy-nonrevocation/1.0" and
                 revocation["issuer"] == ISSUER and revocation["status"] == "active" and
                 revocation["current_binding"] == delivery["current_binding"] and
                 revocation["policy_ref"] == delivery["policy_ref"],
                 "OBSERVATION_EXTENSION_EXACT_ACTIVE_NONREVOCATION_REQUIRED")
            self.policy, self.policy_ref = policy, dict(delivery["policy_ref"])
            self.nonrevocation_ref = dict(delivery["nonrevocation_ref"])
            self.retained_context_policy_ref = dict(self.context.policy_ref)
            self.retained_r3_source_ref = dict(retained_r3)
            self.replay()
            return self
        except BaseException:
            self.close()
            raise

    def replay(self):
        need(not self.closed and self.policy is not None,
             "OBSERVATION_EXTENSION_ROOT_QUALIFICATION_NOT_HELD")
        self.context.replay()
        for held in self.held:
            held.replay()
        selected = document(self.delivery_held.raw[DELIVERY])
        need(self.policy_ref == selected["policy_ref"] and
             self.nonrevocation_ref == selected["nonrevocation_ref"] and
             self.context.policy_ref == self.retained_context_policy_ref == self.policy["retained_context_policy_ref"] and
              self.policy["retained_r3_source_ref"] == self.retained_r3_source_ref and
             self.policy["current_binding"] == self.context.port.base_gate().admission["current_binding"],
             "OBSERVATION_EXTENSION_RETAINED_CONTEXT_OR_BINDING_CHANGED")

    def receipt(self):
        self.replay()
        return {"status": "qualified_root_bound", "fixture_only": False, "read_only": True,
                "route": ROUTE, "timeout_ms": 60000, "response_limit_bytes": 16 * 1024 * 1024,
                "retained_context_unchanged": True, "retained_context_policy_ref": dict(self.retained_context_policy_ref),
                "policy_ref": dict(self.policy_ref), "nonrevocation_ref": dict(self.nonrevocation_ref),
                "source_files": self.policy["source_files"], "effects": NO_EFFECTS}

    def close(self):
        if not self.closed:
            self.closed = True
            try:
                self.stack.close()
            finally:
                if self.context is not None:
                    self.context.close()


def _main_with_source_custody():
    need(len(sys.argv) == 1, "OBSERVATION_EXTENSION_NO_CALLER_SELECTOR_ARGUMENTS")
    from normal_entry_pool_bridge_r1 import protected_admission_replay
    gate = ObservationProxyAdmission()
    try:
        primary = None
        try:
            with protected_admission_replay():
                try:
                    gate.load()
                    receipt = gate.receipt()
                except BaseException as error:
                    primary = error
                    raise
        except BaseException as error:
            if primary is not None and error is not primary:
                raise primary from error
            raise
        print(canonical(receipt).decode("utf-8"))
        return 0
    finally:
        gate.close()


def main():
    from pathlib import Path
    import sys
    runtime = MAS.parent
    helper_directory = runtime / "standalone_runtime_r1"
    if str(helper_directory) not in sys.path:
        sys.path.insert(0, str(helper_directory))
    from normal_entry_pool_bridge_r1 import normal_source_custody
    with normal_source_custody(runtime):
        return _main_with_source_custody()

if __name__ == "__main__":
    raise SystemExit(main())
