"""Prepare fixed actual Path B inputs, retaining every local evidence handle.

This module reads only the explicitly selected MAS-local evidence. It does not
open Store, execute ENV, inspect Revit, select a latest release, or grant use.
"""
from __future__ import annotations

import copy
import ctypes
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import stat

SCHEMA = "mas-path-b-actual-input-freeze/1.0"
INPUT_SCHEMA = "mas-path-b-actual-inputs/1.0"
RUNTIME_RELATIVE = ".bounded/mas_product_integrated_closure_r1/product_runtime_r1"
ROLES = ("CORE", "EXTF", "INSL", "INTF")
PIN_FIELDS = {"relative_path", "bytes", "sha256"}


def fixed_pin(relative_path, size, digest):
    return {"relative_path": relative_path, "bytes": size, "sha256": digest}


CAPTURE_PIN = fixed_pin(RUNTIME_RELATIVE + "/dynamo/Current_Wall_Native_Capture_R1.json", 14996,
    "a27c6130634ba4b2b2d94551ca0eedc69d0decfa6e510483c12ba6cd2e85c4f8")
RANGES_PIN = fixed_pin(RUNTIME_RELATIVE + "/mas/env_candidate_ranges_r1/actual-owner-candidate-ranges-r7.json", 397999,
    "ca938866261e830c4738dfd0b1eb8d87f244ac04c5b1388c25b85191f427c83f")
PROJECT_CONTEXT_RELATIVE_PATH = RUNTIME_RELATIVE + "/business_state_r1/project-context.json"
# Original preparation provenance only. Editable MAS project input is captured
# afresh by read_project_context(), never required to retain this old hash.
PROJECT_PIN = fixed_pin(PROJECT_CONTEXT_RELATIVE_PATH, 1259,
    "ee8b597a6b4343f94504873a0c286dc7b5ad60ec76527eb60b457e1420a01f4c")
HUMAN_PIN = fixed_pin(".bounded/fw_scoped_lifecycle_candidate_r1/FIRST_WALL_HUMAN_LIFECYCLE_CONTEXT_R1.json", 1854,
    "e25166c12413eb7ad13caf1ce3c6e9e3bae596a45606590c7407795d615f5f99")
_RELEASES = {
    "CORE": (".bounded/fw_core_profile_mapping_r1/registered_static_intake_r1/material_mode/"
        "COL-MATERIAL-1.0.0-CORE-COMMON-ENV-STATIC-RELEASE-20261009-R1",
        "ROOT_CORE_REGISTERED_STATIC_LOCAL_TRANSPORT_MANIFEST_R1.json", 6957,
        "6887a98a1af975ce4d8ba13bca98640337835edf0c616e50b6452ce650658b39"),
    "INSL": (".bounded/fw_insl_profile_mapping_r1/registered_static_intake_r1/material_mode/"
        "COL-MATERIAL-1.0.0-INSL-COMMON-ENV-STATIC-RELEASE-20261009-R1",
        "ROOT_INSL_REGISTERED_STATIC_LOCAL_TRANSPORT_MANIFEST_R1.json", 6957,
        "bb91992ae7fdfb8ff508ea486e103237ba33d1ec0690bf9f0edf3cd284b0c8e7"),
    "INTF": (".bounded/fw_plaster_profile_mapping_r1/registered_static_intake_r1/material_mode/"
        "COL-MATERIAL-1.0.0-TWO-PLASTER-COMMON-ENV-STATIC-RELEASE-20261009-R2",
        "ROOT_TWO_PLASTER_REGISTERED_STATIC_LOCAL_TRANSPORT_MANIFEST_R1.json", 9245,
        "a28f8135cf1b95d96f5a0e2246bd56dd2ad43df3021f95856360895f2845428d"),
    "FOUR": (".bounded/fw_four_candidate_static_intake_r1/material_mode/"
        "COL-MATERIAL-1.0.0-FOUR-CANDIDATE-COMMON-ENV-STATIC-RELEASE-20261009-R1",
        "ROOT_FOUR_REGISTERED_STATIC_LOCAL_TRANSPORT_MANIFEST_R1.json", 14846,
        "6885beea8fdc18ea3714d1a2312fa096f54058bb5d94a9549e29658e6d23f61c"),
}
_EXTF_PROFILE_PIN = fixed_pin(RUNTIME_RELATIVE + "/extf45_owner_successor/mas_installed_product/"
    "backend/unified_env_inputs/59c937a0c9619e1eb429ab541ec0242d0eb56cd8783f66ac51f7770c945a4dad.json",
    60719, "59c937a0c9619e1eb429ab541ec0242d0eb56cd8783f66ac51f7770c945a4dad")
_EXTF_MANIFEST_PIN = fixed_pin(RUNTIME_RELATIVE + "/extf45_consumer/formal_inputs/RELEASE_MANIFEST_R1.json", 3290,
    "c00106c55c91cad13b96107d7061aa5017a269f7e58d7c4bd1f35c897d418282")


def need(condition, reason):
    if not condition:
        raise ValueError(reason)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True,
                      separators=(",", ":"), allow_nan=False).encode("utf-8")


TASK_PROJECT_INPUT_BINDING = {"schema_version": "mas-task-bound-project-input/1.0",
    "binding": "canonical_prepared_project_context"}


def task_bound_project_input(policy):
    """A Root-selected input rule, never an HTTP-supplied acceptance flag."""
    if "project_input_binding" not in policy:
        return False
    need(type(policy["project_input_binding"]) is dict and
         policy["project_input_binding"] == TASK_PROJECT_INPUT_BINDING,
         "TASK_PROJECT_INPUT_BINDING_RULE_NOT_SUPPORTED")
    return True


def retained_project_context_refs(policy):
    """The editable API record is input, not a lifetime executable Source."""
    return [] if task_bound_project_input(policy) else [copy.deepcopy(policy["project_context_ref"])]


def validate_prepared_project_context(prepared, policy, *, reason):
    """Verify the original prepared input; do not reread a later current file.

    The producer supplies the exact source pin from the normal project API.
    Its original preparation/archive or Store freeze retains that binding.
    Native/source admission and original Owner publication remain with callers.
    """
    source = prepared.get("project_context_pin")
    need(type(source) is dict and PIN_FIELDS <= set(source), reason)
    if not task_bound_project_input(policy):
        need(pin_only(source) == policy["project_context_ref"], reason)
        return True
    context = prepared.get("project_context")
    from regional_project_context_r1 import current_scaffold_phase_weeks
    if type(context) is dict and set(context) == {"location", "scaffold_installation_weeks", "scaffold_replacement_weeks"}:
        current_scaffold_phase_weeks(context)
    else:
        # Retained scientific preparation replay; never a current cost context.
        phases = ("installation", "replacement", "demolition")
        fields = {"location", "construction_year", *("scaffold_" + phase + "_weeks" for phase in phases)}
        need(type(context) is dict and set(context) == fields and
             type(context["location"]) is str and bool(context["location"].strip()) and
             type(context["construction_year"]) is int and 1 <= context["construction_year"] <= 9999 and
             all(type(context["scaffold_" + phase + "_weeks"]) is int and
                 context["scaffold_" + phase + "_weeks"] >= 0 for phase in phases), reason)
    identity = "project-context-sha256:" + sha(canonical(context))
    need(prepared.get("project_context_id") == identity and source.get("record_id") == identity and
         set(source) == PIN_FIELDS | {"record_id"} and
         source["relative_path"] == policy["project_context_ref"]["relative_path"] == PROJECT_CONTEXT_RELATIVE_PATH and
         type(source["bytes"]) is int and source["bytes"] > 0 and
         type(source["sha256"]) is str and re.fullmatch(r"[0-9a-f]{64}", source["sha256"]), reason)
    return True


class OriginalNumber(str):
    """A result number's original JSON token, for result integrity checks only."""


def original_canonical(value):
    if isinstance(value, OriginalNumber):
        return str(value)
    if type(value) is list:
        return "[" + ",".join(original_canonical(v) for v in value) + "]"
    if type(value) is dict:
        return "{" + ",".join(original_canonical(k) + ":" + original_canonical(value[k])
                               for k in sorted(value)) + "}"
    return json.dumps(value, ensure_ascii=False, allow_nan=False, separators=(",", ":"))


def document(raw, *, result_tokens=False):
    def pairs(items):
        value = {}
        for key, item in items:
            need(key not in value, "DUPLICATE_JSON_KEY:" + key)
            value[key] = item
        return value
    def bad(_):
        raise ValueError("NONFINITE_JSON_TOKEN")
    return json.loads(raw, object_pairs_hook=pairs, parse_constant=bad,
                      parse_float=OriginalNumber if result_tokens else float)


def pin_only(value):
    return {key: value[key] for key in ("relative_path", "bytes", "sha256")}


def missing(reason):
    return {"status": "missing", "value": None, "reason": reason}


def _signature(info):
    return (info.st_dev, info.st_ino, info.st_nlink, info.st_size, info.st_mtime_ns)


def _native(fd):
    if os.name != "nt":
        value = os.fstat(fd)
        return (value.st_dev, value.st_ino, value.st_nlink)
    import msvcrt
    from ctypes import wintypes
    class FileInfo(ctypes.Structure):
        _fields_ = [("attributes", wintypes.DWORD), ("creation", wintypes.FILETIME),
            ("access", wintypes.FILETIME), ("write", wintypes.FILETIME),
            ("volume", wintypes.DWORD), ("size_high", wintypes.DWORD),
            ("size_low", wintypes.DWORD), ("links", wintypes.DWORD),
            ("index_high", wintypes.DWORD), ("index_low", wintypes.DWORD)]
    get = ctypes.WinDLL("kernel32", use_last_error=True).GetFileInformationByHandle
    get.argtypes = (wintypes.HANDLE, ctypes.POINTER(FileInfo))
    get.restype = wintypes.BOOL
    info = FileInfo()
    need(bool(get(wintypes.HANDLE(msvcrt.get_osfhandle(fd)), ctypes.byref(info))), "NATIVE_HANDLE_UNAVAILABLE")
    need(info.links == 1 and not info.attributes & 0x400, "NATIVE_HANDLE_LINK_OR_REPARSE")
    return (info.volume, (info.index_high << 32) | info.index_low, info.links)


class RetainedEvidence:
    """No resolve(): native sandbox paths may already be translated by the host."""
    def __init__(self, workspace=None):
        self.workspace = Path(os.getcwd()) if workspace is None else Path(workspace)
        need(self.workspace.is_absolute(), "ABSOLUTE_LOCAL_WORKSPACE_REQUIRED")
        self.held = {}
        self.closed = False

    def read(self, reference):
        need(not self.closed, "RETAINED_EVIDENCE_CLOSED")
        pin = pin_only(reference)
        name = pin["relative_path"]
        relative = PurePosixPath(name)
        need(type(name) is str and not relative.is_absolute() and name == relative.as_posix()
             and ".." not in relative.parts and "\\" not in name and ":" not in name,
             "LOCAL_EXACT_RELATIVE_PIN_REQUIRED")
        need(type(pin["bytes"]) is int and pin["bytes"] > 0
             and type(pin["sha256"]) is str and re.fullmatch(r"[0-9a-f]{64}", pin["sha256"]),
             "EXACT_BYTES_SHA_PIN_REQUIRED")
        path = self.workspace.joinpath(*relative.parts)
        if name in self.held:
            old, _, raw, _, _ = self.held[name]
            need(old == pin, "CONFLICTING_SOURCE_PIN:" + name)
            self.replay()
            return raw
        for part in (path, *path.parents):
            state = part.lstat()
            need(not part.is_symlink() and not getattr(state, "st_file_attributes", 0) & 0x400,
                 "SOURCE_REPARSE_REFUSED:" + name)
        before = path.lstat()
        need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1, "SINGLE_HARDLINK_REQUIRED:" + name)
        stream = path.open("rb")
        try:
            held = os.fstat(stream.fileno())
            native = _native(stream.fileno())
            raw = stream.read()
            need(_signature(before) == _signature(held) == _signature(path.lstat()), "SOURCE_CHANGED_DURING_READ:" + name)
            need(len(raw) == pin["bytes"] and sha(raw) == pin["sha256"], "SOURCE_PIN_MISMATCH:" + name)
            self.held[name] = (pin, stream, raw, _signature(held), native)
            return raw
        except BaseException:
            stream.close()
            raise

    def read_project_context(self):
        """Capture the one editable MAS-owned input through its original handle.

        Each preparation gets its own bytes/hash pin. The existing held capture
        is immutable for that preparation; an intervening edit fails its replay.
        This is not Construction release intake or an arbitrary-path reader.
        """
        need(not self.closed, "RETAINED_EVIDENCE_CLOSED")
        name = PROJECT_CONTEXT_RELATIVE_PATH
        if name in self.held:
            self.replay()
            pin, _, raw, _, _ = self.held[name]
            return raw, copy.deepcopy(pin)
        path = self.workspace.joinpath(*PurePosixPath(name).parts)
        for part in (path, *path.parents):
            state = part.lstat()
            need(not part.is_symlink() and not getattr(state, "st_file_attributes", 0) & 0x400,
                 "SOURCE_REPARSE_REFUSED:" + name)
        before = path.lstat()
        need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1,
             "SINGLE_HARDLINK_REQUIRED:" + name)
        stream = path.open("rb")
        try:
            held = os.fstat(stream.fileno())
            native = _native(stream.fileno())
            raw = stream.read()
            need(_signature(before) == _signature(held) == _signature(path.lstat()),
                 "SOURCE_CHANGED_DURING_READ:" + name)
            need(bool(raw) and len(raw) == held.st_size and stream.read() == b"",
                 "PROJECT_CONTEXT_COMPLETE_ORIGINAL_BYTES_REQUIRED")
            pin = fixed_pin(name, len(raw), sha(raw))
            self.held[name] = (pin, stream, raw, _signature(held), native)
            return raw, copy.deepcopy(pin)
        except BaseException:
            stream.close()
            raise

    def replay(self):
        need(not self.closed, "RETAINED_EVIDENCE_CLOSED")
        for name, (pin, stream, raw, signature, native) in self.held.items():
            path = self.workspace / name
            need(_signature(path.lstat()) == _signature(os.fstat(stream.fileno())) == signature
                 and _native(stream.fileno()) == native, "RETAINED_SOURCE_IDENTITY_CHANGED:" + name)
            stream.seek(0)
            replay = stream.read()
            need(replay == raw and len(replay) == pin["bytes"] and sha(replay) == pin["sha256"],
                 "RETAINED_SOURCE_BYTES_CHANGED:" + name)

    def receipt(self):
        self.replay()
        return [{**pin, "single_hardlink": True, "descriptor_retained": True,
                 "native_handle_retained": True, "device": str(sig[0]), "inode": str(sig[1]),
                 "native_file_identity": [str(v) for v in native]}
                for pin, _, _, sig, native in self.held.values()]

    def close(self):
        for _, stream, _, _, _ in self.held.values():
            stream.close()
        self.closed = True


def _member_pin(base, ref):
    name = ref["path"]
    relative = PurePosixPath(name)
    need(not relative.is_absolute() and ".." not in relative.parts and ":" not in name and "\\" not in name,
         "RELEASE_MEMBER_PATH_REFUSED")
    return fixed_pin(base + "/" + name, ref["bytes"], ref["sha256"])


def _one(rows, predicate, reason):
    selected = [row for row in rows if predicate(row)]
    need(len(selected) == 1, reason)
    return selected[0]


def _source(evidence, catalog_id, member_id):
    if catalog_id == "EXTF":
        manifest_pin = copy.deepcopy(_EXTF_MANIFEST_PIN)
        base = RUNTIME_RELATIVE + "/extf45_consumer/formal_inputs"
        inventory = None
    else:
        root, name, size, digest = _RELEASES[catalog_id]
        inventory = document(evidence.read(fixed_pin(root + "/" + name, size, digest)))
        ref = _one(inventory["bundle"], lambda v: v["path"] == "RELEASE_MANIFEST_R1.json", "EXACT_REGISTERED_MANIFEST_REQUIRED")
        need(ref["local_relative_path"] == "bundle/RELEASE_MANIFEST_R1.json", "REGISTERED_MANIFEST_PATH_DRIFT")
        base = root + "/bundle"
        manifest_pin = _member_pin(base, ref)
    manifest = document(evidence.read(manifest_pin))
    need(manifest["mode_id"] == "material_mode" and manifest["formal_release_issued"] is True
         and manifest["producer_domain"] == "construction_options_library"
         and re.fullmatch(r"[0-9a-f]{40}", manifest["producer_commit"])
         and manifest["calculation_consumption_allowed"] is False, "STATIC_RELEASE_BOUNDARY_REQUIRED")
    if inventory:
        need(inventory["release_id"] == manifest["release_id"]
             and inventory["scientific_use_allowed"] is False, "STATIC_INVENTORY_IDENTITY_DRIFT")
    member_ref = _one(manifest["artifacts"], lambda v: v["path"] == "members/" + member_id + ".json",
                      "EXACT_SELECTED_MEMBER_REQUIRED")
    member_pin = _member_pin(base, member_ref)
    member = document(evidence.read(member_pin))
    need(member["mode_id"] == "material_mode" and member["release_id"] == manifest["release_id"]
         and member["object_identity"]["permanent_object_id"] == member_id
         and member["scientific_use_allowed"] is False, "SOURCE_MEMBER_IDENTITY_DRIFT")
    payload_pin = _member_pin(base, member["source_payload"])
    artifact = _one(manifest["artifacts"], lambda v: v["path"] == member["source_payload"]["path"], "MANIFEST_PAYLOAD_REQUIRED")
    need(payload_pin == _member_pin(base, artifact), "MANIFEST_MEMBER_PAYLOAD_PIN_DRIFT")
    payload = document(evidence.read(payload_pin))
    pref = payload["environment"]["source_profile"]
    if inventory:
        row = _one(inventory["external_evidence"], lambda v: v["path"] == pref["path"], "REGISTERED_PROFILE_REQUIRED")
        need(row["local_relative_path"] == "external_evidence/" + pref["path"], "REGISTERED_PROFILE_PATH_DRIFT")
        profile_pin = _member_pin(root + "/external_evidence", row)
    else:
        profile_pin = copy.deepcopy(_EXTF_PROFILE_PIN)
    need(all(profile_pin[k] == pref[k] for k in ("bytes", "sha256")), "EXACT_PROFILE_PAYLOAD_JOIN_REQUIRED")
    profile = document(evidence.read(profile_pin))
    need(profile["identity"]["mode"] == "material_mode"
         and profile["identity"]["permanent_id"] == member_id, "PROFILE_MATERIAL_IDENTITY_DRIFT")
    source_method = profile.get("source_LCIA_method_binding", {})
    scenarios = [{"module": module, "profile_pin": copy.deepcopy(profile_pin),
        "json_pointer": "/common_ENV/factors/" + module + "/selected_factor/scenario",
        "scenario": factor["selected_factor"].get("scenario"),
        "state": factor["selected_factor"].get("state")}
        for module, factor in profile["common_ENV"]["factors"].items()]
    return {"status": "bound_static_reference_only", "release_id": manifest["release_id"],
        "producer_domain": manifest["producer_domain"], "producer_commit": manifest["producer_commit"],
        "member_record_id": member_id, "member_sha256": member_pin["sha256"],
        "release_manifest_pin": manifest_pin, "member_pin": member_pin, "source_payload_pin": payload_pin,
        "source_profile_pin": profile_pin,
        "source_method_binding": {"source_method_label": source_method.get("source_method_or_A2_marker"),
            "source_indicator_label": source_method.get("indicator"), "source_metadata_pin": profile_pin,
            "json_pointer": "/source_LCIA_method_binding",
            "complete_official_LCIA_identity": copy.deepcopy(source_method.get("complete_LCIA_method_identity",
                missing("COMPLETE_OFFICIAL_LCIA_IDENTITY_NOT_BOUND"))),
            "scientific_comparability_granted": False},
        "selected_C_modules": copy.deepcopy(profile["common_ENV"]["selected_C_modules"]),
        "source_scenario_refs": scenarios, "scientific_use_allowed_by_this_binding": False}, member["canonical_slot_id"]


def _measurement(value):
    need(value["status"] == "available" and type(value["native_lexeme"]) is str
         and type(value["si"]["lexeme"]) is str, "ORIGINAL_QUANTITY_LEXEMES_REQUIRED")
    return {"status": value["status"], "api_origin": value["api_origin"],
        "native_lexeme": value["native_lexeme"], "native_binary64_hex": value["native_binary64_hex"],
        "native_unit_basis": value["native_unit_basis"], "parameter_source": copy.deepcopy(value["parameter_source"]),
        "si": {key: value["si"][key] for key in ("lexeme", "unit", "binary64_hex", "method",
                                                       "one_internal_unit_in_si", "destination_type_id")}}


INPUT_FIELDS = {"schema_version", "mode_id", "case_id", "component_id", "mode_session_id", "path_id",
    "observed_at_utc", "snapshot", "slots", "user_project", "scenario", "component_scope", "missing_fields",
    "formal_search_runtime_enabled"}
SLOT_FIELDS = {"role", "slot_instance_id", "canonical_slot_id", "material_identity", "source_quantity",
    "effective_parameters", "source_binding", "method_binding", "project_use", "selected_package"}


def validate_actual_inputs(value):
    need(type(value) is dict and set(value) == INPUT_FIELDS and value["schema_version"] == INPUT_SCHEMA,
         "CLOSED_ACTUAL_INPUT_SCHEMA_REQUIRED")
    need(value["mode_id"] == "material_mode" and value["path_id"] == "Path_B"
         and value["formal_search_runtime_enabled"] is False, "MODE_PATH_OR_SEARCH_BOUNDARY_MISMATCH")
    need(type(value["slots"]) is list and [v.get("role") for v in value["slots"]] == list(ROLES),
         "EXACT_FOUR_ACTUAL_SLOTS_REQUIRED")
    need(len({row["slot_instance_id"] for row in value["slots"]}) == 4, "UNIQUE_SLOT_IDENTITIES_REQUIRED")
    for slot in value["slots"]:
        need(type(slot) is dict and set(slot) == SLOT_FIELDS, "CLOSED_ACTUAL_SLOT_SCHEMA_REQUIRED")
        q = slot["source_quantity"]
        need(type(q) is dict and set(q) == {"value_lexeme", "unit"}
             and q["unit"] == "m3" and type(q["value_lexeme"]) is str
             and re.fullmatch(r"(?:0|[1-9][0-9]*)(?:\.[0-9]+)?(?:[eE][+-]?[0-9]+)?", q["value_lexeme"]),
             "EXACT_NATIVE_VOLUME_LEXEME_REQUIRED")
    need(value["observed_at_utc"] == value["snapshot"]["observed_at_utc"]
         and value["snapshot"]["selection"] == "selected_last_actual_observation"
         and value["snapshot"]["live_observation"] is False, "BOUNDED_OBSERVATION_REQUIRED")
    canonical(value)
    return value


class PreparedActualInputs:
    def __init__(self, evidence, actual_inputs, request_id=None):
        self.evidence = evidence
        self.actual_inputs = validate_actual_inputs(copy.deepcopy(actual_inputs))
        self.actual_inputs_raw = canonical(self.actual_inputs)
        self.input_sha256 = sha(self.actual_inputs_raw)
        request_id = request_id or "actual-inputs-" + self.input_sha256
        need(type(request_id) is str and re.fullmatch(r"[A-Za-z0-9_.:-]{1,200}", request_id), "REQUEST_ID_REQUIRED")
        self.request = {"schema_version": SCHEMA, "request_id": request_id, "actual_inputs": self.actual_inputs}
        self.request_raw = canonical(self.request)
        self.replay()

    def replay(self):
        self.evidence.replay()
        need(canonical(self.actual_inputs) == self.actual_inputs_raw
             and sha(self.actual_inputs_raw) == self.input_sha256
             and canonical(self.request) == self.request_raw, "PREPARED_INPUT_MUTATED")

    def evidence_receipt(self):
        self.replay()
        return {"schema_version": "mas-path-b-actual-input-preparation/1.0", "input_sha256": self.input_sha256,
            "request_sha256": sha(self.request_raw), "request_id": self.request["request_id"],
            "files": self.evidence.receipt(), "missing_fields": copy.deepcopy(self.actual_inputs["missing_fields"]),
            "effects": {"Host_called": False, "Store_opened": False, "ENV_called": False,
                        "formal_search_enabled": False}, "depends_on_current_Dynamo_safety_prompt": False}

    def close(self):
        self.evidence.close()

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()


def prepare_actual_start_inputs(*, workspace=None, request_id=None):
    """Return stable request bytes and held original-byte/descriptor evidence.

    The caller must retain this object until the original owner saves/replays the
    request, then close it. A different request_id leaves input_sha256 unchanged.
    """
    evidence = RetainedEvidence(workspace)
    try:
        capture = document(evidence.read(CAPTURE_PIN))
        ranges = document(evidence.read(RANGES_PIN))
        project_raw, project_pin = evidence.read_project_context()
        saved = document(project_raw)
        human = document(evidence.read(HUMAN_PIN))
        observed = capture["observation"]
        need(capture["status"] == "OBSERVED_NOT_ADMITTED"
             and capture["effects"]["Store_called"] is False and capture["effects"]["ENV_called"] is False
             and capture["snapshot_identity"]["observation_payload_sha256"] == sha(canonical(observed)),
             "ACTUAL_OBSERVATION_INTEGRITY_REQUIRED")
        context = saved["context"]
        need(saved["context_id"] == "project-context-sha256:" + sha(canonical(context)), "PERSISTED_PROJECT_CONTEXT_HASH_DRIFT")
        scope = human["scope"]
        slots = []
        for role in ROLES:
            row_index, row = _one(list(enumerate(ranges["rows"])), lambda pair: pair[1]["role"] == role, "EXACT_R7_ROLE_REQUIRED")
            identity = row["native_identity"]
            need(identity["document_id"] == observed["document"]["unique_id"]
                 and identity["element_id"] == observed["wall"]["unique_id"], "NATIVE_WALL_IDENTITY_DRIFT")
            quantity = _one(observed["nonpaint_material_quantities"]["items"],
                lambda v: v["material"]["unique_id"] == identity["material_id"], "EXACT_NATIVE_MATERIAL_REQUIRED")
            need(quantity["paint"] is False, "NONPAINT_QUANTITY_REQUIRED")
            material_id = quantity["material"]["name"]
            # A name alone is never a mapping. Exact previously bound native IDs
            # above select the retained label; qualification stays explicitly missing.
            source, canonical_slot = _source(evidence, role, material_id)
            package_members = []
            for candidate in row["candidate_package"]["candidates"]:
                member_id = candidate["member_record_id"]
                binding = source if member_id == material_id else _source(evidence, "FOUR", member_id)[0]
                if member_id != material_id:
                    declared = candidate["provenance"]["source_pins"]
                    need(all(binding["source_profile_pin"][k] == declared["source_profile"][k]
                             for k in ("relative_path", "bytes", "sha256")), "R7_SELECTED_PACKAGE_PROFILE_DRIFT")
                package_members.append({"member_record_id": member_id, "source_binding": copy.deepcopy(binding)})
            prior_context = row["context"]["input_context"]
            retained_conditions = copy.deepcopy(prior_context.get("project_use_conditions"))
            widths = [{"native_index": layer["native_index"], "native_layer_id": layer["native_layer_id"],
                       "width": _measurement(layer["width"])}
                      for layer in observed["compound_structure"]["layers"]
                      if layer["material"]["unique_id"] == identity["material_id"]]
            method = copy.deepcopy(row["context"]["computational_method_binding"])
            slots.append({"role": role, "slot_instance_id": row["slot_instance_id"],
                "canonical_slot_id": canonical_slot,
                "material_identity": {"document_id": identity["document_id"], "element_id": identity["element_id"],
                    "material_id": identity["material_id"], "permanent_material_id": material_id,
                    "native_material_element_id": quantity["material"]["element_id"],
                    "material_version_guid": quantity["material"]["version_guid"],
                    "record_grain": "per_instance_wall_material_aggregate"},
                "source_quantity": {"value_lexeme": quantity["volume"]["si"]["lexeme"], "unit": quantity["volume"]["si"]["unit"]},
                "effective_parameters": {"native_volume": _measurement(quantity["volume"]),
                    "native_area": _measurement(quantity["area"]), "layer_widths": widths, "paint": False,
                    "quantity_grain": quantity["grain"], "layer_quantity_allocation": copy.deepcopy(capture["boundaries"]["layer_quantity_allocation"])},
                "source_binding": source, "method_binding": {"status": "retained_method_identity_only", **method},
                "project_use": {"status": "retained_original_conditions_current_snapshot_not_qualified",
                    "retained_conditions": retained_conditions, "source_pin": copy.deepcopy(RANGES_PIN),
                    "json_pointer": "/rows/" + str(row_index) + "/context/input_context",
                    "current_snapshot_qualified": False},
                "selected_package": {"status": "explicit_static_local_package_selected_not_scientific_admission",
                    "members": package_members,
                    "manifest_pins": [binding["source_binding"]["release_manifest_pin"] for binding in package_members]}})
        gaps = [
            ("scenario.current_snapshot_use", "CURRENT_CAPTURE_PROJECT_USE_AND_TERMINAL_SCENARIO_NOT_QUALIFIED"),
            ("snapshot.saved_rvt_bytes_hash", "SAVED_RVT_BYTES_NOT_OBSERVED"),
            ("component_scope.additive_scope", "COMPLETE_COMPONENT_ADDITIVE_SCOPE_NOT_BOUND"),
        ]
        gaps.extend(("slots." + slot["role"] + ".project_use.current_snapshot_qualified",
                     "RETAINED_ORIGINAL_USE_IS_NOT_THIS_SNAPSHOT_QUALIFICATION") for slot in slots)
        actual = {"schema_version": INPUT_SCHEMA, "mode_id": scope["mode_id"], "case_id": scope["case_id"],
            "component_id": scope["component_id"], "mode_session_id": scope["mode_session_id"], "path_id": "Path_B",
            "observed_at_utc": observed["observed_at_utc"],
            "snapshot": {"selection": "selected_last_actual_observation", "pin": copy.deepcopy(CAPTURE_PIN),
                "snapshot_id": capture["snapshot_identity"]["snapshot_id"],
                "observation_payload_sha256": capture["snapshot_identity"]["observation_payload_sha256"],
                "observed_at_utc": observed["observed_at_utc"], "live_observation": False,
                "full_model_snapshot": False, "saved_rvt_bytes_hash": None,
                "native_document_identity": {"document_id": observed["document"]["unique_id"],
                    "document_version_guid": observed["state_after"]["document_version_guid"],
                    "wall_id": observed["wall"]["unique_id"], "wall_version_guid": observed["wall"]["version_guid"]}},
            "slots": slots,
            "user_project": {"context_id": saved["context_id"], "context": copy.deepcopy(context), "source_pin": project_pin},
            "scenario": {"scenario_id": human["record_id"],
                "study_period_years": human["scenario"]["study_period_years"],
                "material_in_service_start_year": human["scenario"]["material_in_service_start_year"],
                "construction_scenario": human["scenario"]["construction_scenario"], "human_context_pin": copy.deepcopy(HUMAN_PIN),
                "current_snapshot_use": missing(gaps[0][1])},
            "component_scope": {"additive_scope": missing(gaps[2][1])},
            "missing_fields": [{"path": path, "status": "missing", "reason": reason,
                "depends_on_current_Dynamo_safety_prompt": False} for path, reason in gaps],
            "formal_search_runtime_enabled": False}
        return PreparedActualInputs(evidence, actual, request_id)
    except BaseException:
        evidence.close()
        raise
