"""User-facing Dynamo entry; only explicit Manual operations access Revit.

The graph retains this exact file. The pre-existing MAS retained-file primitive
and each new implementation file below are also exact-pinned and held through
the operation. No model/Store/LLM access occurs on import or content preflight.
"""
import hashlib
import json
import os
from pathlib import Path
import stat
import sys
import types

RUNTIME_RELATIVE = ".bounded/mas_product_integrated_closure_r1/product_runtime_r1"
INPUTS_PIN = {"relative_path": RUNTIME_RELATIVE + "/mas/path_b_start_freeze_r1/inputs.py", "bytes": 31121,
              "sha256": "91f61fe6366aadad2c1618c2bc2a69ca060386a187a44c93bcbaee5c3b51f5be"}
CODE_PINS = {
    "contracts": {
        "relative_path": ".bounded/mas_product_integrated_closure_r1/product_runtime_r1/dynamo/material_binding_capture_r2/contracts.py",
        "bytes": 14124,
        "sha256": "4b3cbe3deb058325e9759a85a43020911eff49002ef4d6307e41e7351affee0a"
    },
    "owner_content": {
        "relative_path": ".bounded/mas_product_integrated_closure_r1/product_runtime_r1/dynamo/material_binding_capture_r1/owner_content.py",
        "bytes": 5430,
        "sha256": "9f27f5df95677a65d5604b21a2ae7635f6c2cb86c064fefb6d1eb0e002dc5e2e"
    },
    "host": {
        "relative_path": ".bounded/mas_product_integrated_closure_r1/product_runtime_r1/dynamo/material_binding_capture_r5/host.py",
        "bytes": 23186,
        "sha256": "ea69367e934c7ca9d950932b53bfdf89feea73f3a65872d3073f85f88c9aa5c2"
    }
}
ARTIFACT_PINS = {
    "source": {"relative_path": RUNTIME_RELATIVE + "/dynamo/material_binding_capture_r5/native/PayloadString.cs", "bytes": 1135,
        "sha256": "528c39200219123c621d1ac3bcc5e6240ac18fa6e0edd7f0357167b53f6e79d5"},
    "dll": {"relative_path": RUNTIME_RELATIVE + "/dynamo/material_binding_capture_r5/native/MAS.Revit2026.NativePayloadStorage.R5.dll", "bytes": 3072,
        "sha256": "03c95762c7ce2a55b263cd97a85ecac1ccdde0774fbbd21628c19e3a4519d918"},
    "build": {"relative_path": RUNTIME_RELATIVE + "/dynamo/material_binding_capture_r5/native/BUILD_R5.json", "bytes": 3917,
        "sha256": "31880eb8651d70db45e3363aad7e7495044828759a25ef48d96eaa428898993e"},
    "build_script": {"relative_path": RUNTIME_RELATIVE + "/dynamo/material_binding_capture_r5/native/build_helper.ps1", "bytes": 9964,
        "sha256": "93856ce5ac03adee4cf9e57c2919bfe924bb2e55404c2a04b7d663298d187081"}
}
HELPER_FULL_NAME = "MAS.Revit2026.NativePayloadStorage.R5, Version=1.0.0.5, Culture=neutral, PublicKeyToken=null"
HELPER_TYPE_NAME = "MAS.Revit2026.NativePayloadStorage.R5.PayloadString"
HELPER_MVID = "7d7d267e-7ad9-45e6-845b-c1fe7ea717bd"


def _need(ok, reason):
    if not ok:
        raise ValueError(reason)


def _signature(value):
    # Match the existing retained-evidence primitive. On this Windows Python,
    # path stat's ctime is creation time while fstat's ctime is modification
    # time; their native file ID, link count, size and write time still agree.
    return (value.st_dev, value.st_ino, value.st_nlink, value.st_size, value.st_mtime_ns)


def _loaded_helper_identity(assembly, artifact_path):
    """Narrow actual loaded-assembly cache check, independent of SDK calls."""
    location = str(assembly.Location)
    _need(location and Path(location).is_absolute() and
          os.path.normcase(os.path.abspath(location)) == os.path.normcase(os.path.abspath(artifact_path)),
          "NATIVE_HELPER_LOADED_LOCATION_MISMATCH")
    _need(str(assembly.FullName) == HELPER_FULL_NAME, "NATIVE_HELPER_LOADED_FULL_NAME_MISMATCH")
    mvid = str(assembly.ManifestModule.ModuleVersionId).lower()
    _need(mvid == HELPER_MVID, "NATIVE_HELPER_LOADED_MVID_MISMATCH")
    return {"assembly_full_name": str(assembly.FullName), "module_version_id": mvid,
            "loaded_location_matches_fixed_artifact": True, "loaded_identity_verified": True}


def capture_source_refs(content):
    return content["source_refs"] + [INPUTS_PIN, *CODE_PINS.values(), *ARTIFACT_PINS.values()]


class SourceSession:
    def __init__(self, source_guard):
        self.source_guard = source_guard
        self.root = Path(os.path.abspath(__file__)).parents[5]
        _need(Path(os.path.abspath(__file__)).relative_to(self.root).as_posix() == RUNTIME_RELATIVE + "/dynamo/material_binding_capture_r5/bootstrap.py", "ORIGINAL_MAS_SOURCE_PATH_REQUIRED")
        self.inputs_stream = None
        self.reader = None
        self.native_helper_observation = None
        try:
            self.source_guard()
            path = self.root / INPUTS_PIN["relative_path"]
            for part in (path, *path.parents):
                state = part.lstat()
                _need(not part.is_symlink() and not getattr(state, "st_file_attributes", 0) & 0x400, "RETAINED_PRIMITIVE_SOURCE_REPARSE")
            before = path.lstat()
            _need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1, "RETAINED_PRIMITIVE_SINGLE_HARDLINK")
            self.inputs_stream = path.open("rb")
            raw = self.inputs_stream.read()
            _need(len(raw) == INPUTS_PIN["bytes"] and hashlib.sha256(raw).hexdigest() == INPUTS_PIN["sha256"]
                  and _signature(before) == _signature(os.fstat(self.inputs_stream.fileno())) == _signature(path.lstat()), "RETAINED_PRIMITIVE_SOURCE_PIN")
            inputs = types.ModuleType("mas_new_model_retained_inputs")
            inputs.__file__ = str(path)
            exec(compile(raw, str(path), "exec"), inputs.__dict__)
            self.inputs_native = inputs._native(self.inputs_stream.fileno())
            _need(type(getattr(source_guard, "source_fd", None)) is int, "GRAPH_RETAINED_BOOTSTRAP_HANDLE_REQUIRED")
            self.bootstrap_native = inputs._native(source_guard.source_fd)
            self.inputs_state, self.inputs_path, self.inputs_module = _signature(before), path, inputs
            self.reader = inputs.RetainedEvidence(self.root)
            # All finite source/artifact original bytes and native handles are
            # held before the first helper assembly load, including direct Get.
            for pin in ARTIFACT_PINS.values():
                self.reader.read(pin)
            build = json.loads(self.reader.read(ARTIFACT_PINS["build"]))
            _need(build["artifact"] == ARTIFACT_PINS["dll"] and build["assembly_full_name"] == HELPER_FULL_NAME
                  and build["module_version_id"] == HELPER_MVID and build["type_name"] == HELPER_TYPE_NAME
                  and build["target_framework"] == ".NETCoreApp,Version=v10.0", "FIXED_NATIVE_HELPER_BUILD_BINDING_REQUIRED")
            package_name = "_mas_material_bind_capture_r5_" + CODE_PINS["contracts"]["sha256"][:16]
            package = types.ModuleType(package_name)
            package.__path__ = [str(Path(__file__).parent)]
            sys.modules[package_name] = package
            self.modules = {}
            for name, pin in CODE_PINS.items():
                module = types.ModuleType(package_name + "." + name)
                module.__file__, module.__package__ = str(self.root / pin["relative_path"]), package_name
                sys.modules[module.__name__] = module
                exec(compile(self.reader.read(pin), module.__file__, "exec"), module.__dict__)
                self.modules[name] = module
            self.modules["host"]._native_storage_loader = self.load_native_storage
            self.replay()
        except BaseException:
            self.close()
            raise

    def load_native_storage(self, clr):
        self.replay()
        path = self.root / ARTIFACT_PINS["dll"]["relative_path"]
        assembly = clr.AddReference(str(path))
        observed = _loaded_helper_identity(assembly, path)
        # A same-named cached Python.NET type must also belong to the exact
        # assembly. Never infer executed Source from the pending file alone.
        from MAS.Revit2026.NativePayloadStorage.R5 import PayloadString
        native_type = clr.GetClrType(PayloadString)
        _need(str(native_type.FullName) == HELPER_TYPE_NAME, "NATIVE_HELPER_LOADED_TYPE_MISMATCH")
        _loaded_helper_identity(native_type.Assembly, path)
        self.replay()
        self.native_helper_observation = {**observed, "type_name": HELPER_TYPE_NAME,
            "loaded_location_relative_path": ARTIFACT_PINS["dll"]["relative_path"],
            "artifact_ref": ARTIFACT_PINS["dll"], "source_ref": ARTIFACT_PINS["source"],
            "build_ref": ARTIFACT_PINS["build"], "artifact_original_bytes_replayed": True,
            "source_and_artifact_native_handles_retained": True,
            "SDK_generic_calls_bound_by_CSharp_compiler": True,
            "storage_schema_or_payload_protocol_changed": False}
        return PayloadString, self.native_helper_observation

    def replay(self):
        self.source_guard()
        _need(self.inputs_state == _signature(os.fstat(self.inputs_stream.fileno())) == _signature(self.inputs_path.lstat())
              and self.inputs_native == self.inputs_module._native(self.inputs_stream.fileno()), "RETAINED_PRIMITIVE_SOURCE_CHANGED")
        _need(self.bootstrap_native == self.inputs_module._native(self.source_guard.source_fd), "GRAPH_BOOTSTRAP_NATIVE_HANDLE_CHANGED")
        self.reader.replay()

    def close(self):
        if self.reader is not None:
            self.reader.close()
            self.reader = None
        if self.inputs_stream is not None:
            self.inputs_stream.close()
            self.inputs_stream = None


def prepare_content(*, source_guard):
    """Actual fixed local source preflight only; zero Host/Store/calculation."""
    session = SourceSession(source_guard)
    try:
        content = session.modules["owner_content"].load_content(session.reader)
        session.replay()
        return content
    finally:
        session.close()


def run(*, operation, request_json, source_guard):
    if operation == "not_started":
        return ["NOT_STARTED | select an operation and use Manual Run", {"status": "NOT_STARTED"}]
    session = None
    last_effects = None
    try:
        _need(operation in ("inspect", "preview", "apply", "capture"), "EXPLICIT_SUPPORTED_OPERATION_REQUIRED")
        request = json.loads(request_json)
        _need(type(request) is dict, "REQUEST_JSON_OBJECT_REQUIRED")
        session = SourceSession(source_guard)
        contracts = session.modules["contracts"]
        host = session.modules["host"]
        if operation == "inspect":
            _need(not request, "INSPECT_ACCEPTS_CURRENT_SELECTION_ONLY")
            result = {"status": "CURRENT_SELECTION_OBSERVED_NOT_ADMITTED", "observation": host.RevitBackend().inspect(),
                      "effects": {"model_writes": 0, "RVT_saved": False, "Store_called": False, "ENV_called": False, "ECO_called": False}}
        else:
            expected = {"target", "design"}
            if operation == "apply":
                expected.add("preview_token")
            if operation == "capture":
                expected.add("output_filename")
            _need(set(request) == expected, "EXACT_OPERATION_REQUEST_KEYS")
            content = session.modules["owner_content"].load_content(session.reader)
            plan = contracts.build_plan(content, {key: request[key] for key in ("target", "design")})
            backend = host.RevitBackend(plan["target"])
            if operation == "preview":
                result = contracts._preview(backend, plan)
            elif operation == "apply":
                result = contracts._apply(backend, plan, request["preview_token"], session.replay)
                last_effects = {key: result[key] for key in ("model_changes_committed", "materials_created", "wall_types_created", "model_writes", "RVT_saved") if key in result}
                last_effects.update(Store_called=False, ENV_called=False, ECO_called=False)
            else:
                observation = backend.capture_observation(plan)
                refs = capture_source_refs(content)
                packet = contracts.assemble_capture(observation, plan, refs)
                name = request["output_filename"]
                import re
                _need(type(name) is str and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]*\.json", name) and ".." not in name, "NEW_CAPTURE_FILENAME_ONLY")
                session.replay()
                directory = Path(__file__).parent / "outputs"
                directory.mkdir(exist_ok=True)
                _need(not directory.is_symlink() and not getattr(directory.lstat(), "st_file_attributes", 0) & 0x400, "CAPTURE_OUTPUT_DIRECTORY_REPARSE_REFUSED")
                path = directory / name
                raw = contracts.canonical(packet) + b"\n"
                with path.open("xb") as stream:
                    _need(stream.write(raw) == len(raw), "CAPTURE_SHORT_WRITE")
                    stream.flush()
                    os.fsync(stream.fileno())
                result = {"status": packet["status"], "capture_ref": {"relative_path": path.relative_to(session.root).as_posix(),
                    "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}, "snapshot_identity": packet["snapshot_identity"],
                    "document_unique_id": plan["target"]["document_unique_id"], "wall_unique_id": plan["target"]["wall_unique_id"],
                    "effects": {**packet["effects"], "ordinary_capture_file_writes": 1}}
                last_effects = result["effects"]
        result["native_payload_storage_helper"] = session.native_helper_observation
        session.replay()
        return [operation.upper() + " | " + result["status"], result]
    except Exception as error:
        import traceback
        return [operation.upper() + " unavailable: " + str(error), {"status": "unavailable", "reason": str(error),
                "error_traceback": traceback.format_exc(), "effects": getattr(error, "effects", None) or last_effects,
                "native_payload_storage_helper": session.native_helper_observation if session else None,
                "old_capture_reused": False}]
    finally:
        if session is not None:
            session.close()
