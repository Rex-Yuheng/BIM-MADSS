"""Pure display projection over four exact original and four new owner results.

The public reader accepts the finite runner delivery pins, never supplied values
or qualification flags. It retains each original file/descriptor/native handle
until the complete projection and a second byte/identity replay finish. There is
no Store connection, ENV evaluator, owner entry, HTTP, Host or packet write here.
"""
from __future__ import annotations

import copy
import ctypes
from decimal import Decimal, localcontext
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import stat
from typing import Any

from component_heatmap import GREY, PALETTE, map_component_colour

HERE = Path(__file__).resolve().parent
MAS = HERE.parent
RUNTIME = MAS.parent
WORKSPACE = RUNTIME.parent.parent.parent
SUCCESSOR = MAS / "env_candidate_execution_seam/owner_source_successor_r2"
READBACK_ROOT = MAS / "env_candidate_owner_runner_r2/actual_readbacks_r2"
SCHEMA = "mas-env-candidate-range-display-projection/1.0-source"
MEMBERS = ("M-EW-CORE-002", "M-EW-INSL-002", "M-EW-INSL-003", "M-EW-INSL-004")
ROLES = ("CORE", "EXTF", "INSL", "INTF")
REFERENCE_FIELDS = frozenset(("preparation_id", "input_sha256", "result_id", "result_sha256", "ENV_result_sha256", "mode_id"))
READ_FLAGS = ("ENV_called", "preparation_created", "job_created", "result_sealed")
EFFECTS = {key: False for key in ("ENV_called", "ECO_called", "Store_opened", "Store_written", "Host_called", "Start_B_started", "formal_search_started", "packet_written")}
SOURCE_SHA = "9ba2035761ab7c712acbc912fe6e8acada34679b40a9bf800a6c9d497d12d7f7"
SOURCE_COMMIT = "aef1849301f8b55be191f28a1d893a55f1c7d77f"
SOURCE_TREE = "bf334b69c696a83cc058e962060385bfcc6b26a9"
INDEX_SHA = "80296eef18f4630d6d4d3a514187bd24e73173dbcd0c4079dbd073388de7f929"
PIN_FIELDS = frozenset(("relative_path", "bytes", "sha256"))
G28 = {"generation": 28, "state_id": "state-sha256:991482a20c419dab5ec7e4c74a07d1812366431b9b502dda201784729797f938",
       "pointer_ref": {"id": "current_state_pointer.json", "bytes": 640, "sha256": "2516abb6338798a49fd00414c4faad4c9203445054daea23c5f03917789cc6a5"},
       "intake_ref": {"id": "ACTUAL_RETURN.json", "bytes": 259797, "sha256": "ba03bbb39b8ece523448c5932d03892ee8d189a6e0d007848d6d2c9a9637c282"}}


class Unavailable(ValueError):
    def __init__(self, code, member=None):
        self.code, self.member = code, member
        super().__init__(code)


class Number(str):
    """Original number lexeme. No binary float enters range arithmetic."""


def need(condition, code, member=None):
    if not condition:
        raise Unavailable(code, member)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def document(raw):
    def pairs(items):
        out = {}
        for key, value in items:
            need(key not in out, "DUPLICATE_JSON_KEY")
            out[key] = value
        return out
    def bad(_):
        raise Unavailable("NONFINITE_JSON_NUMBER")
    try:
        return json.loads(raw.decode("utf-8"), object_pairs_hook=pairs,
                          parse_float=Number, parse_int=int, parse_constant=bad)
    except (ValueError, UnicodeError) as error:
        if isinstance(error, Unavailable):
            raise
        raise Unavailable("INVALID_UTF8_JSON") from error


def canonical(value):
    if isinstance(value, Number):
        return str(value)
    if type(value) is list:
        return "[" + ",".join(canonical(item) for item in value) + "]"
    if type(value) is dict:
        return "{" + ",".join(canonical(key) + ":" + canonical(value[key]) for key in sorted(value)) + "}"
    return json.dumps(value, ensure_ascii=False, allow_nan=False, separators=(",", ":"))


def encoded(value):
    return canonical(value).encode("utf-8")


def pin(path, size, digest):
    return {"relative_path": path.relative_to(WORKSPACE).as_posix(), "bytes": size, "sha256": digest}


PACKET_PIN = pin(RUNTIME / "dynamo/numeric_heatmap_paper_palette_r1/numeric-packet-paper_final_r1.json", 462901,
                 "f3107fa96dd4254c1926a8949312afc47503a410719ca0838315ec509da3def3")
INDEX_PIN = pin(SUCCESSOR / "requests_r2/REQUEST_BUNDLE_INDEX_R2.json", 8791, INDEX_SHA)
CHECK_PIN = pin(SUCCESSOR / "REQUEST_PREPARATION_CHECK_R2.json", 7095,
                "71150c015bb6b6077bc2398642580af15bf719d9b82517b18081ad4a9096df95")
SOURCE_PIN = pin(WORKSPACE / ".bounded/mas_env_candidates_owner_source_r2/UNIFIED_ENV_ENTRY_SUCCESSOR_CLOSURE_SOURCE_CANDIDATE_R1.json", 46690, SOURCE_SHA)
OWNER_CATALOG_PIN = pin(SUCCESSOR / "owner_binding/sealed_r1/selector_catalog.json", 50647,
    "1105eae44b659864390b5d1bc9d1e3121e9cba71c11abb08a61d3737632ac478")
ROOT_DELIVERY_PIN = pin(SUCCESSOR / "owner_binding/ROOT_DELIVERY_PINS_R1.json", 2244,
    "bc13f0edbbc4b66521bdd85f11b5d74c7382f10e500ce0cd5905de38ecbea4b2")
ORIGINAL_PINS = {
    "CORE": {"relative_path": ".bounded/fw_core_owner_execution_r1/actual_execution_readback_r2/original_result_blob.json", "bytes": 274776, "sha256": "1927e54e8b6f0f31189b3217dd5a3c9039e4095ab492bdf1c132cad5e1cdd1b3"},
    "INSL": {"relative_path": ".bounded/fw_insl_owner_execution_r1/actual_execution_readback_r1/original_result_blob.json", "bytes": 321288, "sha256": "0481cd45ce1ef526c54b7a61108d973d3732f028334eb02ffc68806edddfaad0"},
    "INTF": {"relative_path": ".bounded/fw_intf_owner_execution_r1/actual_execution_readback_r1/original_result_blob.json", "bytes": 303720, "sha256": "08b34e0b0026cc3d263825ea94769b828d3d6da245c448e13bf5957c237cdab0"},
    "EXTF": pin(RUNTIME / "extf45_consumer/owner_execution_candidate/actual_readbacks_r1/459bc0b1256ecd16a0b52595f19e3e75a30d2afeb2bd9fb89ffd0cfc9dcb13a2.json", 308160,
                 "459bc0b1256ecd16a0b52595f19e3e75a30d2afeb2bd9fb89ffd0cfc9dcb13a2")}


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
    need(bool(get(wintypes.HANDLE(msvcrt.get_osfhandle(fd)), ctypes.byref(info))), "ORIGINAL_NATIVE_HANDLE_UNAVAILABLE")
    need(info.links == 1 and not info.attributes & 0x400, "ORIGINAL_NATIVE_HANDLE_LINK_OR_REPARSE")
    return (info.volume, (info.index_high << 32) | info.index_low, info.links)


def _signature(value):
    return (value.st_dev, value.st_ino, value.st_nlink, value.st_size, value.st_mtime_ns)


class Custody:
    def __init__(self):
        self.held = {}

    def read(self, ref):
        need(type(ref) is dict and set(ref) == PIN_FIELDS and type(ref["bytes"]) is int and ref["bytes"] > 0
             and type(ref["sha256"]) is str and re.fullmatch(r"[0-9a-f]{64}", ref["sha256"]), "EXACT_ORIGINAL_FILE_PIN_REQUIRED")
        relative = PurePosixPath(ref["relative_path"])
        need(not relative.is_absolute() and ".." not in relative.parts and "\\" not in ref["relative_path"], "PIN_OUTSIDE_FIXED_WORKSPACE")
        path = WORKSPACE.joinpath(*relative.parts)
        if path in self.held:
            oldref, _, raw, _, _ = self.held[path]
            need(ref == oldref, "CONFLICTING_ORIGINAL_FILE_PIN")
            return raw
        need(path.is_file(), "PINNED_ORIGINAL_FILE_NOT_AVAILABLE")
        for part in (path, *path.parents):
            state = part.lstat()
            need(not part.is_symlink() and not (getattr(state, "st_file_attributes", 0) & 0x400), "ORIGINAL_FILE_REPARSE_OR_LINK")
        before = path.lstat()
        need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1, "ORIGINAL_SINGLE_LINK_REGULAR_FILE_REQUIRED")
        stream = path.open("rb")
        try:
            native = _native(stream.fileno())
            held = os.fstat(stream.fileno())
            raw = stream.read()
            need(_signature(before) == _signature(held) == _signature(path.lstat()), "ORIGINAL_DESCRIPTOR_IDENTITY_CHANGED")
            need(len(raw) == ref["bytes"] and sha(raw) == ref["sha256"], "ORIGINAL_FILE_BYTES_OR_SHA_MISMATCH")
            self.held[path] = (copy.deepcopy(ref), stream, raw, _signature(held), native)
            return raw
        except BaseException:
            stream.close()
            raise

    def replay(self):
        for path, (ref, stream, raw, signature, native) in self.held.items():
            need(_signature(path.lstat()) == _signature(os.fstat(stream.fileno())) == signature
                 and _native(stream.fileno()) == native, "RETAINED_ORIGINAL_FILE_DESCRIPTOR_IDENTITY_CHANGED")
            stream.seek(0)
            repeated = stream.read()
            need(repeated == raw and len(repeated) == ref["bytes"] and sha(repeated) == ref["sha256"], "RETAINED_ORIGINAL_BYTES_CHANGED")

    def receipt(self):
        return [{**ref, "single_hardlink": True, "descriptor_and_native_handle_retained_during_projection": True,
                 "device": str(signature[0]), "inode": str(signature[1]), "native_file_identity": [str(v) for v in native]}
                for ref, _, _, signature, native in self.held.values()]

    def close(self):
        for _, stream, _, _, _ in self.held.values():
            stream.close()


def _reference(value):
    need(type(value) is dict and set(value) == REFERENCE_FIELDS and value.get("mode_id") == "material_mode", "EXACT_SIX_FIELD_REFERENCE_REQUIRED")
    need(all(type(value[k]) is str and bool(value[k]) for k in REFERENCE_FIELDS)
         and all(re.fullmatch(r"[0-9a-f]{64}", value[k]) for k in ("input_sha256", "result_sha256", "ENV_result_sha256")), "EXACT_RESULT_REFERENCE_HASH_REQUIRED")
    return value


def _value(metric):
    need(type(metric) is dict and metric.get("status") == "available" and metric.get("unit") == "kgCO2eq", "OWNER_CUMULATIVE_VALUE_UNAVAILABLE_OR_UNIT_MISMATCH")
    value = metric.get("value")
    need((type(value) is str or isinstance(value, Number) or type(value) is int)
         and re.fullmatch(r"-?(0|[1-9][0-9]*)(?:\.[0-9]+)?(?:[eE][+-]?[0-9]+)?", str(value)), "OWNER_ORIGINAL_FINITE_VALUE_LEXEME_REQUIRED")
    number = Decimal(str(value))
    need(number.is_finite() and len(number.as_tuple().digits) <= 10000 and abs(number.as_tuple().exponent) <= 10000,
         "OWNER_VALUE_DECIMAL_BOUND")
    return str(value)


def _sealed(raw, reference):
    reference = _reference(reference)
    need(sha(raw) == reference["result_sha256"], "SEALED_ORIGINAL_RESULT_SHA_MISMATCH")
    result = document(raw)
    need(type(result) is dict and result.get("sealed") is True and result.get("formal_consumption_allowed") is False
         and result.get("result_id") == reference["result_id"] and result.get("input_sha256") == reference["input_sha256"], "SEALED_ORIGINAL_RESULT_REFERENCE_JOIN")
    facts = result.get("facts", {})
    env = facts.get("ENV_result", {})
    need(facts.get("ENV_result_sha256") == reference["ENV_result_sha256"] == sha(encoded(env))
         and facts.get("whole_wall_sum") is False and facts.get("formal_consumption_allowed") is False
         and env.get("whole_wall_claim") is False and env.get("whole_wall_sum") is None
         and env.get("object_count") == 1 and type(env.get("objects")) is list and len(env["objects"]) == 1,
         "SEALED_ENV_HASH_GRAIN_OR_CLAIM_MISMATCH")
    obj = env["objects"][0]
    need(obj.get("whole_wall_claim") is False and obj.get("whole_wall_sum") is None
         and obj.get("module_D", {}).get("included_in_cumulative") is False, "MODULE_D_OR_WHOLE_WALL_BOUNDARY_MISMATCH")
    _value(obj.get("cumulative_excluding_D"))
    return result, facts, obj


def _fixed_inputs(reader):
    # All dynamic paths below are selected by these compiled original-byte pins.
    packet = document(reader.read(PACKET_PIN))
    rows = copy.deepcopy(packet["numeric_heatmap"]["rows"])
    need([row.get("role") for row in rows] == list(ROLES), "EXACT_FOUR_ORIGINAL_NUMERIC_ROWS_REQUIRED")
    originals = {}
    for row in rows:
        role = row["role"]
        raw = reader.read(ORIGINAL_PINS[role])
        result, facts, obj = _sealed(raw, row["reference"])
        need(_value(obj["cumulative_excluding_D"]) == row["value_lexeme"] and row["unit"] == "kgCO2eq", "ORIGINAL_NUMERIC_ROW_RESULT_VALUE_MISMATCH")
        need(obj.get("identity") == row.get("identity", row.get("native_identity"))
             and facts["snapshot_binding"] == row["context"]["snapshot_binding"], "ORIGINAL_NUMERIC_ROW_IDENTITY_OR_SNAPSHOT_MISMATCH")
        originals[role] = {"member_record_id": "M-EW-" + role + "-001", "reference": copy.deepcopy(row["reference"]),
            "value_lexeme": row["value_lexeme"], "unit": "kgCO2eq", "context": copy.deepcopy(row["context"]),
            "module_D": copy.deepcopy(obj["module_D"]), "provenance": {"kind": "unchanged_sealed_original_result",
                "original_result_pin": copy.deepcopy(ORIGINAL_PINS[role]), "original_packet_pin": copy.deepcopy(PACKET_PIN),
                "current_snapshot_rebound": False, "original_input_context": copy.deepcopy(obj["input_context"]),
                "original_quantity_reconciliation": copy.deepcopy(obj["input_object"]["quantity_reconciliation"])}}
    return rows, originals


def _new_inputs(reader):
    reader.read(SOURCE_PIN)
    index = document(reader.read(INDEX_PIN))
    check = document(reader.read(CHECK_PIN))
    owners = document(reader.read(OWNER_CATALOG_PIN))
    root = document(reader.read(ROOT_DELIVERY_PIN))
    need(index["source_manifest_sha256"] == check["source_manifest_sha256"] == SOURCE_SHA
         and [row["member_record_id"] for row in index["requests"]] == list(MEMBERS)
         and [row["member_record_id"] for row in check["requests"]] == list(MEMBERS)
         and [row["member_record_id"] for row in owners["requests"]] == list(MEMBERS)
         and [row["member_record_id"] for row in root["owner_use_registrations"]] == list(MEMBERS), "FIXED_SOURCE_REQUEST_PACKAGE_JOIN")
    fixed = {}
    for selected, proof, owner_selection, registration_ref in zip(index["requests"], check["requests"],
            owners["requests"], root["owner_use_registrations"]):
        member = selected["member_record_id"]
        material = {}
        refs = {}
        for key in ("candidate", "request_raw", "original_input_raw", "supplement_raw", "project_scope"):
            ref = selected["artifacts"][key]
            path = SUCCESSOR / ref["relative_path"]
            need(path.parent == SUCCESSOR / "requests_r2" / member, "FIXED_REQUEST_MEMBER_ARCHIVE_PATH", member)
            refs[key] = pin(path, ref["bytes"], ref["sha256"])
            material[key] = document(reader.read(refs[key]))
        candidate, request, scope = material["candidate"], material["request_raw"], material["project_scope"]
        need(candidate["member_record_id"] == member and candidate["actual_source_preparation"] is True
             and candidate["fixture_only"] is False and request["source_manifest_sha256"] == SOURCE_SHA
             and request["scope"] == scope["scope"] and request["shared_input_hash"] == proof["shared_input_hash"]
             and refs["request_raw"]["sha256"] == proof["request"]["sha256"] == selected["request_sha256"]
             and candidate["input_object"]["object_sha256"] == proof["object_sha256"] == selected["source62_object_sha256"]
             and candidate["context"]["context_sha256"] == proof["context_sha256"], "FIXED_CANDIDATE_REQUEST_CONTEXT_JOIN", member)
        need(sha(encoded(candidate["input_object"]["quantity_reconciliation"])) == proof["quantity_reconciliation_sha256"], "FIXED_NATIVE_QUANTITY_JOIN", member)
        capture = candidate["native_quantity"]["capture_pin"]
        reader.read(pin(RUNTIME / capture["relative_path"], capture["bytes"], capture["sha256"]))
        for name in ("member", "source_payload", "source_profile", "retained_native_volume_projection"):
            ref = candidate["source_pins"][name]
            reader.read({key: ref[key] for key in PIN_FIELDS})
        owner_artifact = owner_selection["artifacts"]["owner_acceptance"]
        owner_pin = pin(SUCCESSOR / "owner_binding/sealed_r1" / owner_artifact["relative_path"],
                        owner_artifact["bytes"], owner_artifact["sha256"])
        owner = document(reader.read(owner_pin))
        owner_ref = owner_selection["owner_selected_acceptance_ref"]
        root_pin = {key: registration_ref[key] for key in PIN_FIELDS}
        registration = document(reader.read(root_pin))
        ordered = [{"role": "original_input", "record_id": "original_input", "bytes": refs["original_input_raw"]["bytes"], "sha256": refs["original_input_raw"]["sha256"]},
                   {"role": "supplement", "record_id": "supplement", "bytes": refs["supplement_raw"]["bytes"], "sha256": refs["supplement_raw"]["sha256"]}] + request["evidence_bindings"]
        need(owner_ref == {"record_id": owner["acceptance_id"], "bytes": owner_pin["bytes"], "sha256": owner_pin["sha256"]}
             and owner.get("decision") == "accepted" and owner.get("current_binding") == G28
             and owner.get("request_sha256") == selected["request_sha256"]
             and owner.get("source_manifest_sha256") == SOURCE_SHA and owner.get("original_store") == scope
             and owner.get("method_binding") == request["method_binding"]
             and owner.get("retained_input_refs") == ordered and owner.get("object_terminal_coverage") == request["object_terminal_coverage"],
             "FIXED_EXACT_OWNER_USE_REQUEST_BINDING_JOIN", member)
        need(set(registration) == {"schema_version", "registration_id", "decision", "issuer", "current_binding",
                "ordinary_entry_package", "source_git", "owner_selected_acceptance_ref", "request_ref", "original_store",
                "method_binding", "owner_acceptance_refs", "retained_input_refs", "route"}
             and registration["schema_version"] == "structure-mas-unified-env-owning-integration-registration/1.0"
             and registration["decision"] == "registered_for_exact_owner_use"
             and registration["issuer"]["owner"] == "structure_control_plane" and registration["issuer"]["role"] == "Root"
             and registration["current_binding"] == G28 and registration["owner_selected_acceptance_ref"] == owner_ref
             and registration["source_git"] == {"repository_id": "multi-agent-system", "commit": SOURCE_COMMIT, "tree": SOURCE_TREE}
             and registration["request_ref"]["bytes"] == refs["request_raw"]["bytes"]
             and registration["request_ref"]["sha256"] == refs["request_raw"]["sha256"]
             and registration["ordinary_entry_package"] == owner["ordinary_entry_package"]
             and registration["ordinary_entry_package"]["bytes"] == SOURCE_PIN["bytes"]
             and registration["ordinary_entry_package"]["sha256"] == SOURCE_SHA
             and registration["original_store"] == scope and registration["method_binding"] == request["method_binding"]
             and registration["retained_input_refs"] == ordered
             and registration["owner_acceptance_refs"] == owner["owner_acceptance_refs"]
             and registration["route"] == {"module": "mas_installed_product.backend.unified_env_store_coordinator_candidate",
                "owning_inspector": "inspect_unified_env_owner_acceptance_v1", "producer_export": "produce_unified_env_owner_result_v1",
                "start_export": "start_unified_env_on_original_entry_candidate"}, "FIXED_ROOT_REGISTRATION_SOURCE_REQUEST_OWNER_JOIN", member)
        fixed[member] = {"candidate": candidate, "request": request, "scope": scope, "pins": refs, "proof": proof,
                        "owner": owner, "owner_ref": owner_ref, "owner_pin": owner_pin, "root_pin": root_pin}
    return fixed


def _new_result(delivery, fixed, reader):
    member = delivery["member_record_id"]
    reference = _reference(delivery.get("reference"))
    request, candidate, scope, proof = (fixed[key] for key in ("request", "candidate", "scope", "proof"))
    need(reference["input_sha256"] == fixed["pins"]["request_raw"]["sha256"]
         and reference["preparation_id"] == "ENV_PREPARATION_" + reference["input_sha256"], "CANDIDATE_EXACT_REQUEST_REFERENCE_JOIN", member)
    files = delivery.get("original_files")
    need(type(files) is list and [item.get("role") for item in files] == ["result", "reference", "path_a", "path_b"], "EXACT_FOUR_ORIGINAL_RESULT_REPORT_FILES_REQUIRED", member)
    raw_files = {}
    for ref in files:
        need(type(ref) is dict and set(ref) == PIN_FIELDS | {"role"}, "CLOSED_ORIGINAL_RESULT_FILE_PIN_REQUIRED", member)
        relative = READBACK_ROOT.relative_to(WORKSPACE).as_posix() + "/" + ref["sha256"] + ".json"
        need(ref["relative_path"] == relative, "RESULT_FILE_OUTSIDE_FIXED_CONTENT_ADDRESSED_RUNNER_ARCHIVE", member)
        raw_files[ref["role"]] = reader.read({key: ref[key] for key in PIN_FIELDS})
    raw = raw_files["result"]
    need(document(raw_files["reference"]) == reference, "FROZEN_ORIGINAL_REFERENCE_MISMATCH", member)
    result, facts, obj = _sealed(raw, reference)
    envelope = facts.get("owner_execution", {})
    need(result.get("scope") == request["scope"] and result.get("local_project_binding") == scope
         and facts.get("request_sha256") == reference["input_sha256"]
         and facts.get("component_id") == scope["scope"]["component_id"]
         and facts.get("shared_ENV_input_sha256") == request["shared_input_hash"], "ORIGINAL_RESULT_STORE_SCOPE_REQUEST_JOIN", member)
    need(envelope.get("schema_version") == "mas-env-owner-execution/1.0-source-candidate"
         and envelope.get("owner") == "ENV" and envelope.get("status") == "owner_executed"
         and envelope.get("current_binding") == G28 and envelope.get("source_manifest_sha256") == SOURCE_SHA
         and envelope.get("scope") == scope["scope"] and envelope.get("method_binding") == request["method_binding"]
         and envelope.get("request_sha256") == envelope.get("input_sha256") == reference["input_sha256"]
         and envelope.get("result_id") == reference["result_id"]
         and envelope.get("job_id", "") + "_RESULT" == reference["result_id"]
         and envelope.get("operation_id") == "ENV_OPERATION_" + reference["input_sha256"]
         and envelope.get("ENV_result_sha256") == reference["ENV_result_sha256"]
         and envelope.get("session_sha256") == facts.get("session_sha256")
         and envelope.get("shared_input_sha256") == request["shared_input_hash"], "GENUINE_OWNER_G28_SOURCE_REQUEST_ENVELOPE_JOIN", member)
    claim = envelope.get("claim_scope", {})
    need(claim.get("assessment_grain") == "per_instance_wall_material_aggregate"
         and claim.get("whole_wall_sum") is False and claim.get("ranking") is False and claim.get("area_normalization") is False,
         "ORIGINAL_OWNER_SCOPE_CEILING_REQUIRED", member)
    need(envelope.get("accepted_record") == fixed["owner_ref"] and claim == fixed["owner"]["claim_scope"],
         "SEALED_RESULT_FIXED_OWNER_USE_OR_CLAIM_JOIN", member)
    need(obj.get("object_id") == candidate["object_id"] and obj.get("object_sha256") == candidate["input_object"]["object_sha256"]
         and obj.get("context_sha256") == candidate["context"]["context_sha256"]
         and obj.get("input_object") == candidate["input_object"] and obj.get("input_context") == candidate["context"]
         and obj.get("quantity_basis") == candidate["input_object"]["quantity_basis"]
         and obj.get("selected_C_modules") == candidate["input_object"]["selected_C_modules"]
         # Source SharedENV line321 defines result coverage from selected C.
         # The input context retains its full four-module ABI (line127); it is
         # not the list of declared/result-included disposal processes.
         and obj.get("included_modules") == ["A1-A3", "B4", *candidate["input_object"]["selected_C_modules"]],
         "EXACT_SOURCE_MEMBER_CONTEXT_NATIVE_QUANTITY_JOIN", member)
    snapshot = facts.get("snapshot_binding", {})
    native = candidate["native_quantity"]
    need(snapshot.get("snapshot_id") == candidate["context"]["snapshot_id"] == "sha256:" + native["capture_pin"]["sha256"]
         and snapshot.get("original_bim_ref", {}).get("sha256") == native["capture_pin"]["sha256"]
         and candidate["input_object"]["quantity_reconciliation"]["converted_quantity"] == {"unit": "m3", "value": native["si_lexeme"]}
         and candidate["context"]["study_period_years"] == 50, "EXACT_NEW_SNAPSHOT_NATIVE_QUANTITY_STUDY_PERIOD_JOIN", member)
    admissions = []
    for path in ("path_a", "path_b"):
        report = document(raw_files[path])
        admission = report.get("read_admission", {})
        accepted = admission.get("current_owner_acceptance", {})
        need(report.get("reference") == reference and report.get("consuming_path") == path
             and all(report.get(flag) is False for flag in READ_FLAGS)
             and report.get("original_result_raw", "").encode("utf-8") == raw
             and report.get("carrier", {}).get("result") == result
             and report.get("carrier", {}).get("result_id") == reference["result_id"]
             and report.get("carrier", {}).get("result_sha256") == reference["result_sha256"], "NORMAL_AB_ORIGINAL_BYTES_REFERENCE_OR_EFFECT_JOIN", member)
        ledger = report.get("original_readback_ledger", {})
        need(ledger.get("input_sha256") == reference["input_sha256"] and ledger.get("result_id") == reference["result_id"]
             and ledger.get("scope5") == scope["scope"]
             and ledger.get("original_parent_raw_pin") == {"bytes": len(raw), "sha256": sha(raw)}, "NORMAL_AB_PARENT_RAW_LEDGER_JOIN", member)
        need(admission.get("status") == "current_accepted"
             and admission.get("reason") == "FIXED_CURRENT_OWNER_EXACT_RESULT_ACCEPTED"
             and admission.get("reference") == reference and admission.get("scope") == scope["scope"]
             and admission.get("owner_execution") == envelope
             and accepted.get("status") == "accepted" and accepted.get("current_binding") == G28
             and accepted.get("original_store") == scope and accepted.get("method_binding") == request["method_binding"]
             and accepted.get("claim_scope") == claim
             and envelope.get("accepted_record") == {"record_id": accepted.get("acceptance_id"), "bytes": accepted.get("record_bytes"), "sha256": accepted.get("record_sha256")},
             "NORMAL_AB_CURRENT_ACCEPTED_G28_OWNER_JOIN", member)
        admissions.append(admission)
    need(admissions[0] == admissions[1], "NORMAL_AB_CURRENT_ADMISSION_MISMATCH", member)
    need(facts.get("owner_acceptance", {}).get("local_project_acceptance") == admissions[0]["current_owner_acceptance"],
         "SEALED_RESULT_NORMAL_AB_OWNER_ACCEPTANCE_JOIN", member)
    return {"member_record_id": member, "reference": copy.deepcopy(reference), "value_lexeme": _value(obj["cumulative_excluding_D"]),
        "unit": "kgCO2eq", "context": copy.deepcopy(candidate["context"]), "module_D": copy.deepcopy(obj["module_D"]),
        "provenance": {"kind": "normal_owner_sealed_original_candidate_result", "original_files": copy.deepcopy(files),
            "request_pin": fixed["pins"]["request_raw"], "source_manifest_pin": copy.deepcopy(SOURCE_PIN),
            "source_commit": SOURCE_COMMIT, "source_tree": SOURCE_TREE, "request_package_index_pin": copy.deepcopy(INDEX_PIN),
            "owner_use_pin": copy.deepcopy(fixed["owner_pin"]), "Root_registration_pin": copy.deepcopy(fixed["root_pin"]),
            "source_pins": copy.deepcopy(candidate["source_pins"]), "native_quantity": copy.deepcopy(native),
            "instance_identity": copy.deepcopy(candidate["instance_identity"]), "object_identity": copy.deepcopy(candidate["object_identity"]),
            "object_sha256": proof["object_sha256"], "context_sha256": proof["context_sha256"],
            "quantity_reconciliation_sha256": proof["quantity_reconciliation_sha256"], "coverage_sha256": proof["coverage_sha256"],
            "selected_C_modules": copy.deepcopy(obj["selected_C_modules"]), "module_totals": copy.deepcopy(obj.get("module_totals")),
            "included_modules": copy.deepcopy(obj["included_modules"]),
            "owner_execution": copy.deepcopy(envelope), "normal_AB_read_admission": copy.deepcopy(admissions),
            "current_snapshot_rebound": False}}


def _sum(values):
    decimals = [Decimal(value) for value in values]
    with localcontext() as ctx:
        ctx.prec = max(40, sum(len(v.as_tuple().digits) + abs(v.as_tuple().exponent) for v in decimals) + 10)
        return format(sum(decimals, Decimal(0)), "f")


def _current_marker(value, ratio, outside, *, degenerate=False):
    marker = {"shape": "solid_triangle", "marker_value_lexeme": value,
              "position_ratio": ratio, "outside": outside}
    if degenerate:
        marker.update(layout_anchor="degenerate_point_center", normalization_defined=False)
    return marker


def _range(value, candidates):
    low = min(candidates, key=lambda c: Decimal(c["value_lexeme"]))["value_lexeme"]
    high = max(candidates, key=lambda c: Decimal(c["value_lexeme"]))["value_lexeme"]
    colour = map_component_colour(value=value, low=low, high=high)
    state = "single_candidate" if len(candidates) == 1 else colour["state"]
    outside = None
    if colour["state"] == "out_of_range":
        outside = "below" if Decimal(value) < Decimal(low) else "above"
    marker = (_current_marker(value, colour["position_ratio"], outside,
                              degenerate=low == high)
              if colour["state"] in ("mapped", "equal_range") else None)
    return {"status": state, "value_lexeme": value, "low_lexeme": low,
        "midpoint_lexeme": colour["range"]["mid"], "high_lexeme": high, "unit": "kgCO2eq",
        "value": value, "low": low, "mid": colour["range"]["mid"], "high": high,
        "palette": list(PALETTE), "color": colour["color"], "position_ratio": colour["position_ratio"],
        "marker": marker, "outside": outside,
        "clamped": False, "rounded_before_mapping": False, "difference_claim": low != high,
        "minimum_member_record_ids": [c["member_record_id"] for c in candidates if Decimal(c["value_lexeme"]) == Decimal(low)],
        "maximum_member_record_ids": [c["member_record_id"] for c in candidates if Decimal(c["value_lexeme"]) == Decimal(high)],
        "basis": "min_and_max_of_complete_explicit_slot_package_cumulative_excluding_D",
        "formal_candidate_admission": False, "ranking": False, "functional_comparability_admission": False}


def _projection(rows, originals, candidates, error=None):
    complete = error is None
    original_values = [originals[role]["value_lexeme"] for role in ROLES]
    current = _sum(original_values)
    for row in rows:
        role = row["role"]
        members = [copy.deepcopy(originals[role])]
        members.extend(copy.deepcopy(candidates[m]) for m in MEMBERS if m in candidates and m.split("-")[2] == role)
        expected = ["M-EW-" + role + "-001"] + [m for m in MEMBERS if m.split("-")[2] == role]
        row["candidate_package"] = {"member_record_ids": expected, "candidates": members, "complete": complete,
            "scope": "explicit_slot_data_package_early_design_screening", "Module_D_netted": False,
            "formal_candidate_admission": False, "ranking": False, "common_freeze_inferred": False}
        selected = _range(row["value_lexeme"], members) if complete else None
        row["candidate_range"] = {"status": selected["status"] if complete else "unavailable", "range": selected,
            "color": selected["color"] if complete else GREY, "distinct_from_absolute_display": True,
            "reason": None if complete else error.code}
        row["range_provenance"] = {"original_context_preserved": True, "original_result_reference_preserved": True,
            "original_numeric_packet_pin": copy.deepcopy(PACKET_PIN), "new_candidate_contexts": [c["context"] for c in members[1:]],
            "current_snapshot_rebound": False, "common_assessment_freeze_inferred": False,
            "functional_comparability_admission": False}
    if complete:
        low = _sum([row["candidate_range"]["range"]["low_lexeme"] for row in rows])
        high = _sum([row["candidate_range"]["range"]["high_lexeme"] for row in rows])
        wall_range = _range(current, [{"member_record_id": "sum_of_slot_minima", "value_lexeme": low},
                                     {"member_record_id": "sum_of_slot_maxima", "value_lexeme": high}])
        wall_range["basis"] = "L=sum(each_complete_slot_package_minimum);H=sum(each_complete_slot_package_maximum)"
    else:
        wall_range = {"status": "unavailable", "value_lexeme": current, "low_lexeme": None, "midpoint_lexeme": None,
            "high_lexeme": None, "unit": "kgCO2eq", "palette": list(PALETTE), "color": GREY, "marker": None,
            "position_ratio": None, "outside": None, "clamped": False}
    component = {"status": "available" if complete else "unavailable", "role": "COMPONENT", "component_kind": "external_wall",
        "component_id": "140d3db4-baa3-4d3b-8aaa-f389741284e1", "value_lexeme": current, "unit": "kgCO2eq", "range": wall_range,
        "candidate_range": {"status": wall_range["status"], "range": wall_range}, "color": wall_range["color"], "marker": wall_range["marker"],
        "value_basis": "sum_of_four_unchanged_original_current_slot_values", "required_slot_roles": list(ROLES),
        "current_values_complete": True, "candidate_bounds_complete": complete, "partial_bounds_performed": False,
        "scope": "early_design_four_slot_data_package_display_sum_not_new_whole_component_ENV_result",
        "Module_D_netted": False, "original_contexts_preserved": True, "current_snapshot_rebound": False,
        "common_assessment_freeze_inferred": False, "functional_comparability_admission": False,
        "new_scientific_result_issued": False, "formal_candidate_admission": False, "ranking": False}
    return {"schema_version": SCHEMA, "status": "complete" if complete else "unavailable",
        "reason": None if complete else error.code, "affected_member_record_id": None if complete else error.member,
        "original_packet_pin": copy.deepcopy(PACKET_PIN), "new_source_manifest_pin": copy.deepcopy(SOURCE_PIN),
        "new_request_index_pin": copy.deepcopy(INDEX_PIN), "rows": rows, "component": component,
        "module_D": {"separately_reported": True, "summed_or_netted": False,
            "per_candidate": [{"member_record_id": c["member_record_id"], "reference": c["reference"], "module_D": c["module_D"]}
                              for row in rows for c in row["candidate_package"]["candidates"]]},
        "display_scope": "HOAI_LPH_1_3_deterministic_slot_package_screening", "original_contexts_preserved": True,
        "common_assessment_freeze_inferred": False, "scientific_comparability_admission": False,
        "formal_candidate_admission": False, "ranking": False, "recommendation": False, "formal_search_enabled": False,
        "effects": dict(EFFECTS)}


def _build(deliveries, reader):
    rows, originals = _fixed_inputs(reader)
    candidates = {}
    error = None
    try:
        need(deliveries is not None, "EXACT_FOUR_NEW_OWNER_DELIVERIES_NOT_PROVIDED")
        need(type(deliveries) in (list, tuple) and len(deliveries) == 4
             and all(type(item) is dict for item in deliveries)
             and [item.get("member_record_id") for item in deliveries] == list(MEMBERS), "EXACT_ORDERED_FOUR_NEW_MEMBERS_REQUIRED")
        fixed = _new_inputs(reader)
        for delivery in deliveries:
            member = delivery["member_record_id"]
            candidates[member] = _new_result(delivery, fixed[member], reader)
    except Unavailable as problem:
        error = problem
        # Never project an accepted prefix as a partially completed package.
        candidates = {}
    except (KeyError, TypeError, OSError) as problem:
        error = Unavailable("MALFORMED_OR_UNAVAILABLE_EXACT_CANDIDATE_DEPENDENCY:" + type(problem).__name__)
        candidates = {}
    return _projection(rows, originals, candidates, error)


def _finish(output, fixture, custody):
    output["fixture_only"] = fixture
    output["evidence_class"] = "VERIFY_SYNTHETIC_NOT_ADMITTED" if fixture else "READ_ONLY_ORIGINAL_OWNER_RESULT_DISPLAY"
    output["actual_owner_results_consumed"] = output["status"] == "complete" and not fixture
    output["custody"] = custody
    # Source hashes above replay original numeric tokens. The display transport
    # returns standard JSON types, with opaque integers beyond JS's safe range
    # carried as exact decimal strings. They are identifiers, never quantities.
    def transport(value, *, preserve_original_types=False):
        if isinstance(value, Number):
            parsed = json.loads(str(value))
            if type(parsed) is float and parsed.is_integer():
                parsed = int(parsed)
            return transport(parsed, preserve_original_types=preserve_original_types)
        if type(value) is int and abs(value) > 9007199254740991 and not preserve_original_types:
            return str(value)
        if type(value) is dict:
            return {key: transport(item, preserve_original_types=preserve_original_types) for key, item in value.items()}
        if type(value) is list:
            return [transport(item, preserve_original_types=preserve_original_types) for item in value]
        return value
    preserved_rows = []
    for row in output.get("rows", []):
        preserved_rows.append({key: transport(value, preserve_original_types=key not in
            ("candidate_range", "candidate_package", "range_provenance")) for key, value in row.items()})
    output = transport(output)
    output["rows"] = preserved_rows
    output["projection_sha256"] = sha(json.dumps(output, sort_keys=True, ensure_ascii=False,
        allow_nan=False, separators=(",", ":")).encode("utf-8"))
    return output


def build_env_candidate_ranges(*, candidate_deliveries=None) -> dict[str, Any]:
    """Consume the four runner delivery rows; return complete ranges or null.

    Each delivery supplies member_record_id, the closed original six-field
    reference, and ordered original_files (result/reference/path_a/path_b).
    Other runner observations cannot authorise a result or supply its value.
    The supplied paths must be the exact hash.json files in actual_readbacks_r2.
    """
    held = Custody()
    try:
        output = _build(copy.deepcopy(candidate_deliveries), held)
        held.replay()
        return _finish(output, False, {"status": "replayed", "files": held.receipt(),
            "descriptors_released_after_projection": True, "Store_file_opened": False})
    except Unavailable as error:
        # A changed original current result also makes V unknown, never zero.
        return _finish({"schema_version": SCHEMA, "status": "unavailable", "reason": error.code,
            "affected_member_record_id": error.member, "original_packet_pin": copy.deepcopy(PACKET_PIN), "rows": [],
            "component": {"status": "unavailable", "value_lexeme": None, "unit": "kgCO2eq",
                "range": {"low_lexeme": None, "midpoint_lexeme": None, "high_lexeme": None}},
            "effects": dict(EFFECTS), "formal_candidate_admission": False, "ranking": False}, False,
            {"status": "unavailable", "files": [], "Store_file_opened": False})
    finally:
        held.close()


def build_env_candidate_ranges_fixture(*, candidate_deliveries, original_file_bytes) -> dict[str, Any]:
    """Explicit in-memory mechanism test; cannot yield an actual result claim.

    Real fixed Source/request/current inputs remain pinned. Only candidate
    original result/report bytes are supplied by this test-only byte map.
    """
    need(type(original_file_bytes) is dict and all(type(k) is str and type(v) is bytes for k, v in original_file_bytes.items()), "EXPLICIT_SYNTHETIC_ORIGINAL_BYTE_MAP_REQUIRED")
    held = Custody()
    class FixtureReader:
        def read(self, ref):
            path = ref["relative_path"]
            if path in original_file_bytes:
                raw = original_file_bytes[path]
                need(ref["bytes"] == len(raw) and ref["sha256"] == sha(raw), "SYNTHETIC_FILE_BYTES_OR_SHA_MISMATCH")
                return raw
            need(not path.startswith(READBACK_ROOT.relative_to(WORKSPACE).as_posix() + "/"), "SYNTHETIC_CANDIDATE_FILE_NOT_PROVIDED")
            return held.read(ref)
    try:
        output = _build(copy.deepcopy(candidate_deliveries), FixtureReader())
        held.replay()
        return _finish(output, True, {"status": "fixture_original_bytes_in_memory_only",
            "actual_fixed_input_files_replayed": held.receipt(), "actual_candidate_file_custody_claimed": False,
            "Store_file_opened": False})
    finally:
        held.close()
