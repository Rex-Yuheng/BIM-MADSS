"""Pinned Manual entry for ordinary selected-wall library/Path A workflow.

No JSON textbox, fixed target UID, online coordinator, transient Codex file,
new owner or Store. The executed R5 Host/typed C# helper is reused unchanged.
"""
import hashlib
import os
from pathlib import Path
import stat
import sys
import types

RUNTIME = ".bounded/mas_product_integrated_closure_r1/product_runtime_r1"
HERE = RUNTIME + "/dynamo/material_library_client_r1/"
MATERIAL_ENTRY = {"relative_path": RUNTIME + "/dynamo/material_binding_capture_r5/bootstrap.py", "bytes": 14124,
    "sha256": "9d6584b55787488cb490db297539cd626e81d9a764f0fca40d67e25bfc6072e2"}
CODE_PINS = {'contracts': {'relative_path': '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/dynamo/material_library_client_r1/contracts.py', 'bytes': 19106, 'sha256': '831f0a7e897e132197e23e0a57182ba24eb2462e0e1addd9f35179022d15ab34'}, 'host_adapter': {'relative_path': '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/dynamo/material_library_client_r1/host_adapter.py', 'bytes': 8012, 'sha256': "6022a775c43779e6dc70b893c0679765bceb96b948c04539972f8279a6360ac9"}, 'bridge_client': {'relative_path': '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/dynamo/material_library_client_r1/bridge_client.py', 'bytes': 16121, 'sha256': "1d62bd52b6eae1d7a615106083a146eb04da70695373298fd465817f24c7d54e"}, 'feedback': {'relative_path': '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/dynamo/material_library_client_r1/feedback.py', 'bytes': 5996, 'sha256': '7b3ca1909d7cb1eee1c6cc42cac82840ff88da95d34c37bf44d0095ffa01caf8'}, 'ui': {'relative_path': '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/dynamo/material_library_client_r1/ui.py', 'bytes': 21917, 'sha256': 'a4843b3f0137f8e21172591f1222b768b84abbd03217d910a64b4923a374999f'}, 'bridge_cli': {'relative_path': '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/dynamo/material_library_client_r1/bridge_cli.py', 'bytes': 10013, 'sha256': '62fbd16814b2ce3690aa8325b372525384ee07b79b41fe16ec42800cc8186e70'}}
READ_LOCK_PIN = {'relative_path': '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/dynamo/material_library_client_r1/READ_SOURCE_LOCK_R1.json', 'bytes': 13051, 'sha256': '7d9ff5063cf176aeca9e5ec180aff4b09e7b03e24d199f0076b23f09a73eef68'}
FEEDBACK_PINS = {'component_colour': {'relative_path': '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/mas/component_heatmap.py', 'bytes': 8344, 'sha256': '6f22096e678d647c0f9745df13425ccc545192610818fafbfc25bf7544eb3c57'}, 'contracts': {'relative_path': '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/dynamo/current_design_feedback_r1/contracts.py', 'bytes': 16644, 'sha256': '08b3f09e549ac665c114ffc8fb91716ccae19ca976c9878ab583ba4327a301a2'}, 'cycle': {'relative_path': '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/dynamo/current_design_feedback_r1/cycle.py', 'bytes': 9405, 'sha256': '249f2ecd5e6f7f718103a894df68ac5d6a412c4dc8374ba2424d2bc3e1e7cd65'}, 'renderer': {'relative_path': '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/dynamo/current_design_feedback_r1/renderer.py', 'bytes': 7719, 'sha256': "1f3dde6bb61024169d00d73521edcdefbd9a0df0a81aed7c3ddd16a08cb22e9f"}, 'projection': {'relative_path': '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/mas/new_model_display_r1/projection.py', 'bytes': 12162, 'sha256': '53c9d21b7377b087c2403b7dc24d40c2995d30637ece699c3d5aa0f875fad1a9'}}


def need(value, reason):
    if not value:
        raise ValueError(reason)


def signature(value):
    return value.st_dev, value.st_ino, value.st_nlink, value.st_size, value.st_mtime_ns


def plain_file(path):
    for part in (path, *path.parents):
        state = part.lstat()
        need(not part.is_symlink() and not getattr(state, "st_file_attributes", 0) & 0x400, "CLIENT_SOURCE_REPARSE_REFUSED")
    state = path.lstat()
    need(stat.S_ISREG(state.st_mode) and state.st_nlink == 1, "CLIENT_SOURCE_SINGLE_HARDLINK_REQUIRED")
    return state


class SourceSession:
    def __init__(self, source_guard):
        self.root = Path(os.path.abspath(__file__)).parents[5]
        need(Path(os.path.abspath(__file__)).relative_to(self.root).as_posix() == HERE + "bootstrap.py", "CLIENT_ORIGINAL_SOURCE_PATH_REQUIRED")
        self.guard, self.material_stream, self.material_session, self.read_bridge = source_guard, None, None, None
        try:
            source_guard()
            need(type(getattr(source_guard, "source_fd", None)) is int and
                 getattr(source_guard, "source_ref", {}).get("relative_path") == HERE + "bootstrap.py", "CLIENT_GRAPH_RETAINED_SOURCE_REQUIRED")
            path = self.root / MATERIAL_ENTRY["relative_path"]
            before = plain_file(path)
            self.material_stream = path.open("rb")
            raw = self.material_stream.read()
            need(len(raw) == MATERIAL_ENTRY["bytes"] and hashlib.sha256(raw).hexdigest() == MATERIAL_ENTRY["sha256"] and
                 signature(before) == signature(os.fstat(self.material_stream.fileno())) == signature(path.lstat()), "CLIENT_EXECUTED_R5_LOADER_PIN_REQUIRED")
            def guard():
                source_guard()
                need(signature(before) == signature(os.fstat(self.material_stream.fileno())) == signature(path.lstat()), "CLIENT_RETAINED_R5_LOADER_CHANGED")
            guard.source_fd = self.material_stream.fileno()
            module = types.ModuleType("_mas_selected_wall_original_r5")
            module.__file__ = str(path)
            exec(compile(raw, str(path), "exec"), module.__dict__)
            self.material_session = module.SourceSession(guard)
            self.reader = self.material_session.reader
            self.reader.read(MATERIAL_ENTRY)
            self.reader.read(source_guard.source_ref)
            self.entry_native = self.material_session.inputs_module._native(source_guard.source_fd)
            self.code_pins = CODE_PINS
            package_name = "_mas_selected_wall_client_" + CODE_PINS["contracts"]["sha256"][:16]
            package = types.ModuleType(package_name)
            package.__path__ = [str(Path(__file__).parent)]
            sys.modules[package_name] = package
            self.modules = {}
            for name, pin in CODE_PINS.items():
                raw = self.reader.read(pin)
                if name == "bridge_cli":
                    continue  # ordinary fixed Python process, never Dynamo exec
                loaded = types.ModuleType(package_name + "." + name)
                loaded.__file__, loaded.__package__ = str(self.root / pin["relative_path"]), package_name
                sys.modules[loaded.__name__] = loaded
                exec(compile(raw, loaded.__file__, "exec"), loaded.__dict__)
                self.modules[name] = loaded
            self.reader.read(READ_LOCK_PIN)
            self.legacy_contracts = self.material_session.modules["contracts"]
            feedback_name = package_name + "_feedback"
            feedback_package = types.ModuleType(feedback_name)
            feedback_package.__path__ = [str(self.root / RUNTIME / "dynamo/current_design_feedback_r1")]
            sys.modules[feedback_name] = feedback_package
            self.feedback_modules = {}
            for name, pin in FEEDBACK_PINS.items():
                loaded = types.ModuleType(feedback_name + "." + name)
                loaded.__file__, loaded.__package__ = str(self.root / pin["relative_path"]), feedback_name
                sys.modules[loaded.__name__] = loaded
                # The pure original projection imports the already-held
                # colour module by its public name. Bind that exact Source for
                # this import only; no qualification or Host module is replaced.
                previous = sys.modules.get("component_heatmap")
                if name == "projection":
                    sys.modules["component_heatmap"] = self.feedback_modules["component_colour"]
                try:
                    exec(compile(self.reader.read(pin), loaded.__file__, "exec"), loaded.__dict__)
                finally:
                    if name == "projection":
                        if previous is None:
                            sys.modules.pop("component_heatmap", None)
                        else:
                            sys.modules["component_heatmap"] = previous
                self.feedback_modules[name] = loaded
            self.replay()
        except BaseException:
            self.close()
            raise

    def replay(self):
        self.guard()
        self.material_session.replay()
        need(self.entry_native == self.material_session.inputs_module._native(self.guard.source_fd), "CLIENT_GRAPH_NATIVE_HANDLE_CHANGED")

    def source_refs(self):
        original = self.material_session
        # Includes the old implementation/helper pins without reading its old
        # two-release owner_content DATA. This is Source reuse, not fallback.
        return self.modules["contracts"].unique_pins([self.guard.source_ref, MATERIAL_ENTRY,
            original.inputs_module.fixed_pin(RUNTIME + "/mas/path_b_start_freeze_r1/inputs.py", 28226,
                "83fcbc373303afb41c92e303fa6e61a897f2c4307b19eadc286b97ca90bbb9a2"),
            *CODE_PINS.values(), READ_LOCK_PIN, *FEEDBACK_PINS.values(),
            *[row[0] for row in original.reader.held.values()]])

    def output_directory(self):
        path = Path(__file__).parent / "outputs"
        path.mkdir(exist_ok=True)
        for part in (path, *path.parents):
            state = part.lstat()
            need(not part.is_symlink() and not getattr(state, "st_file_attributes", 0) & 0x400, "CLIENT_OUTPUT_DIRECTORY_REPARSE_REFUSED")
        return path

    def close(self):
        failure = None
        if self.read_bridge is not None:
            try:
                self.read_bridge.close()
            except Exception as error:
                failure = error
            self.read_bridge = None
        if self.material_session is not None:
            self.material_session.close()
            self.material_session = None
        if self.material_stream is not None:
            self.material_stream.close()
            self.material_stream = None
        if failure is not None:
            raise ValueError("CLIENT_NORMAL_READ_BRIDGE_CLOSE_INCOMPLETE:" + str(failure))


def in_dynamo(*, enabled=False, source_guard=None):
    if enabled is not True:
        return [[], "NOT_STARTED | Manual / bewusst aktivieren", {"status": "NOT_STARTED", "Host_called": False}]
    session, client_result = None, None
    try:
        session = SourceSession(source_guard)
        client_result = session.modules["ui"].open_client(session)
        session.replay()
        if client_result["results"]:
            session.read_bridge.replay()
            rendered = session.modules["feedback"].render_results(client_result["results"], modules=session.feedback_modules)
            session.replay()
            session.read_bridge.replay()
            rendered[2]["client_operation"] = {key: value for key, value in client_result.items() if key != "results"}
        else:
            rendered = [[], "Client geschlossen | keine aktuelle Zahlenvorschau angefordert", client_result]
        session.close()
        session = None
        return rendered
    except Exception as error:
        import traceback
        return [[], "Selected-wall client unavailable: " + str(error), {"status": "unavailable", "reason": str(error),
            "traceback": traceback.format_exc(), "clear_previous_heatmap": True,
            "client_operation_before_failure": client_result, "qualification_not_inferred_from_UID_automation": True}]
    finally:
        if session is not None:
            try:
                session.close()
            except Exception:
                pass  # primary failure already carries the close outcome
