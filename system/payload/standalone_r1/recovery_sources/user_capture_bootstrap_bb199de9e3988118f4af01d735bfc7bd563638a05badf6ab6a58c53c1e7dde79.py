"""Manual Revit edit -> current selected-wall capture -> standard Owner A.

No GUI/model edits. The actual current in-memory Python caller is independently
held and replayed; the active disk graph is provenance, not its Python Code.
"""
import hashlib
import os
from pathlib import Path
import stat
import sys
import types

RUNTIME = ".bounded/mas_product_integrated_closure_r1/product_runtime_r1"
HERE = '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/dynamo/user_selected_wall_r13/'
MATERIAL_ENTRY = {"relative_path": RUNTIME + "/dynamo/material_binding_capture_r5/bootstrap.py", "bytes": 14125,
    "sha256": "1f2e0c91aa9576982fd684cbef7de1c9d9ffcadf987216b3177cd3db5ef8e340"}
CODE_PINS = {'contracts': {'relative_path': '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/dynamo/material_library_client_r1/contracts.py', 'bytes': 19106, 'sha256': '831f0a7e897e132197e23e0a57182ba24eb2462e0e1addd9f35179022d15ab34'}, 'installation_instance': {'relative_path': '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/standalone_r1/installation_instance.py', 'bytes': 10720, 'sha256': 'e799fc1c767781e211fdde18118b25b45ae11da30633fcf8268a0914e930e65e'}, 'installed_release_artifact': {'relative_path': '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/standalone_runtime_r1/installed_release_artifact.py', 'bytes': 7034, 'sha256': 'd9d2665b6ce697bab97ae80b8dbbc2e01f7b7ec61549a4452042448201fed8e5'}, 'process_identity': {'relative_path': '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/standalone_r1/process_identity.py', 'bytes': 24874, 'sha256': 'b2939eea98292eef012d5b0eb274b0229dcf1550dbf72ff58f0deeca0d0d52b6'}, 'project_clients': {'relative_path': '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/standalone_r1/project_clients.py', 'bytes': 19455, 'sha256': 'a0d39c3fc64ff4a809869ef6144fa47e5b54b44a5a760b8fddddbac392a733bc'}, 'standalone_core': {'relative_path': '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/standalone_r1/standalone_core.py', 'bytes': 45163, 'sha256': '913d28eba8ff024201f1c5a85c00760474866431843c4abdd9232a2ee70282a9'}, 'runtime_environment': {'relative_path': '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/standalone_runtime_r1/runtime_environment.py', 'bytes': 18010, 'sha256': '80a6a5438e8778b010feae2326a7fbc053219fca316a8c8b2048ab5064bbdebf'}, 'project_client_connection': {'relative_path': '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/standalone_r1/project_client_connection.py', 'bytes': 15735, 'sha256': 'f41f815392b8ce678d86b9eedf3b840fbc5db5a5dddf7f8987047af68eeaaba4'}, 'project_lifecycle': {'relative_path': '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/dynamo/material_library_client_r5/project_lifecycle.py', 'bytes': 17776, 'sha256': '19251727b535a8535db274fa6f38b00317478c6048cc787ee28c28ab12e7f60f'}, 'host_adapter': {'relative_path': '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/dynamo/material_library_client_r1/host_adapter.py', 'bytes': 10949, 'sha256': '372b6ea75f07d86187cf8f306769d56bf10c15eaa5066907456480e73ea58550'}, 'bridge_client': {'relative_path': '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/dynamo/material_library_client_r1/bridge_client.py', 'bytes': 16121, 'sha256': 'dad2b2b5a5dc028703e545ad476f060237d7b2b8e2b9546072dc9c3e2f829bae'}, 'feedback': {'bytes': 6222, 'sha256': 'a3f476d054211f2acd8e6866256448f1c5b870a0983e61af99a3c58022e7e18a', 'relative_path': '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/dynamo/user_selected_wall_r13/feedback.py'}, 'thickness_projection': {'relative_path': '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/dynamo/material_library_client_r2/applicability_projection.py', 'bytes': 10759, 'sha256': '39c133554db6c5e63e273a2f5bfa4f133eb4e7b49d130ae58df6615d186f1aa6'}, 'applicability_projection': {'relative_path': '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/dynamo/material_library_client_r4/applicability_projection.py', 'bytes': 13689, 'sha256': '18eceadf8a4967d835a203cd9456560f1a57e3b08578bd3ee2d7ddad5e737743'}, 'bridge_cli': {'relative_path': '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/dynamo/material_library_read_bridge_r3/bridge_cli.py', 'bytes': 12685, 'sha256': "3f2c76cc6e5b1b507ae8cd66d3d4acaf9b7afd56179e38ef763b243ce8f4f36c"}}
READ_LOCK_PIN = {'relative_path': '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/dynamo/material_library_read_bridge_r3/READ_SOURCE_LOCK_R3.json', 'bytes': 16659, 'sha256': "a7c621bbc30dfc386d8eac9c1c4f3d3c33f60ce61777138c019a5b173584b532"}
FEEDBACK_PINS = {'component_colour': {'relative_path': '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/mas/component_heatmap.py', 'bytes': 8344, 'sha256': '6f22096e678d647c0f9745df13425ccc545192610818fafbfc25bf7544eb3c57'}, 'contracts': {'relative_path': '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/dynamo/current_design_feedback_r1/contracts.py', 'bytes': 16644, 'sha256': '08b3f09e549ac665c114ffc8fb91716ccae19ca976c9878ab583ba4327a301a2'}, 'cycle': {'relative_path': '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/dynamo/user_selected_wall_r13/cycle.py', 'bytes': 22144, 'sha256': "f7de5679978454c224cdd7857fe5d8c0d526a8c81fb6da01fa4418d96db97610"}, 'renderer': {'relative_path': '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/dynamo/current_design_feedback_r1/renderer.py', 'bytes': 7610, 'sha256': '9f447c8f9bf3e57df90fd575312c8f903e3b0d249c13bb6c44acfc189b25e11e'}, 'projection': {'relative_path': '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/mas/new_model_display_r1/projection.py', 'bytes': 12162, 'sha256': '53c9d21b7377b087c2403b7dc24d40c2995d30637ece699c3d5aa0f875fad1a9'}, 'display_contracts': {'relative_path': '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/dynamo/material_library_client_r4/feedback_contracts.py', 'bytes': 19272, 'sha256': '0ebcf45a7d194db6fc6d70ded49001ec87054130e2e17a9126c4de2a3740f39d'}, 'thickness': {'relative_path': '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/mas/thickness_applicability.py', 'bytes': 11049, 'sha256': '2992da86c40b60fc70c82cb861da85a5b19689b961c23797d0b343d3eb7107af'}, 'dimension': {'relative_path': '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/mas/material_dimension_identity_r1.py', 'bytes': 19004, 'sha256': "242ed5e628b432ac82f97482ce61adcc113b800d182f3cdf7ddfce62b141320f"}, 'range_builder': {'relative_path': '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/mas/env_candidate_ranges_r1/builder.py', 'bytes': 41421, 'sha256': '44dfc4c8828abfd3e9589e220591eb68f73268ddb246c6128479d96ff17f8606'}, 'component_ranges': {'relative_path': '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/mas/component_display_ranges.py', 'bytes': 7229, 'sha256': "736d997fde97a5c2a634a7bdd5c3e868f865b12baa4c8a18672c1a6f08d04b8c"}}


def need(value, reason):
    if not value:
        raise ValueError(reason)


def signature(value):
    return value.st_dev, value.st_ino, value.st_nlink, value.st_size, value.st_mtime_ns


def plain_file(path):
    for part in (path, *path.parents):
        state = part.lstat()
        need(not part.is_symlink() and not getattr(state, "st_file_attributes", 0) & 0x400, "MANUAL_CAPTURE_SOURCE_REPARSE_REFUSED")
    state = path.lstat()
    need(stat.S_ISREG(state.st_mode) and state.st_nlink == 1, "MANUAL_CAPTURE_SOURCE_SINGLE_HARDLINK_REQUIRED")
    return state


CURRENT_SELECTOR = RUNTIME + "/mas/project_demo_context_r1/root_binding/current_context_expected_binding.json"
SHARED_BUILD_PIN = {'relative_path': '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/standalone_runtime_r1/normal_entry_pool_bridge_r1.py', 'bytes': 52714, 'sha256': "df8dd1b0573f13cb6e6cf0e20d60b5dcf5bf716499a5b83c88da393e244c8fc5"}


def _client_build_api(reader):
    import ast
    import json
    import re
    import uuid
    raw = reader.read(SHARED_BUILD_PIN)
    syntax = ast.parse(raw, filename=SHARED_BUILD_PIN["relative_path"])
    declarations = [node for node in syntax.body if isinstance(node, ast.Assign)
                    and any(isinstance(target, ast.Name) and target.id == "CLIENT_BUILD_API_EXPORTS"
                            for target in node.targets)]
    need(len(declarations) == 1, "CLIENT_SELECTED_BUILD_SHARED_API_REQUIRED")
    exports = ast.literal_eval(declarations[0].value)
    need(exports == ("_loaded_code_shape", "_source_literal", "_verify_loaded_source", "_client_pin_raw",
                     "selected_client_build_from_selector", "verify_client_module_sources"),
         "CLIENT_SELECTED_BUILD_SHARED_API_VERSION_REQUIRED")
    nodes = [node for node in syntax.body if
             isinstance(node, ast.ImportFrom) and node.module == "__future__" or
             isinstance(node, ast.FunctionDef) and node.name in exports]
    need({node.name for node in nodes if isinstance(node, ast.FunctionDef)} == set(exports),
         "CLIENT_SELECTED_BUILD_SHARED_API_REQUIRED")
    module = types.ModuleType("_mas_client_build_api_" + uuid.uuid4().hex)
    module.__file__ = SHARED_BUILD_PIN["relative_path"]
    module.__dict__.update({"ast": ast, "types": types, "re": re, "hashlib": hashlib, "json": json,
                           "require": need, "RUNTIME_RELATIVE": RUNTIME, "CLIENT_BUILD_API_EXPORTS": exports})
    need(module.__name__ not in sys.modules, "CLIENT_SESSION_NAMESPACE_ALREADY_OWNED")
    sys.modules[module.__name__] = module
    try:
        exec(compile(ast.Module(body=nodes, type_ignores=[]), SHARED_BUILD_PIN["relative_path"],
                     "exec", dont_inherit=True), module.__dict__)
        # Compile the retained module without executing its imports or entry.
        # CPython can encode global attribute calls differently when import
        # declarations are absent from a partial AST. Bind the original full
        # Source Code objects to these six newly created pure functions only.
        full_codes = {value.co_name: value for value in compile(syntax, SHARED_BUILD_PIN["relative_path"],
                      "exec", dont_inherit=True).co_consts if isinstance(value, types.CodeType)}
        for name in exports:
            need(name in full_codes and not full_codes[name].co_freevars,
                 "CLIENT_SHARED_ORIGINAL_CODE_DEFINITION_REQUIRED")
            module.__dict__[name].__code__ = full_codes[name]
    except BaseException:
        if sys.modules.get(module.__name__) is module:
            sys.modules.pop(module.__name__)
        raise
    return {name: module.__dict__[name] for name in exports}, module, raw


class _ClientBuildContext:
    """One fixed-selector handle and independent in-memory client namespace."""
    def __init__(self, owner):
        import copy
        import uuid
        self.owner, self.stream, self.closed = owner, None, False
        self.modules, self.witnesses, self.registered = {}, {}, {}
        try:
            self.api, shared_module, shared_raw = _client_build_api(owner.reader)
            self.registered[shared_module.__name__] = shared_module
            self.path = owner.root / CURRENT_SELECTOR
            self.signature = signature(plain_file(self.path))
            self.stream = self.path.open("rb")
            self.raw = self.stream.read()
            self.native = owner.material_session.inputs_module._native(self.stream.fileno())
            need(self.signature == signature(os.fstat(self.stream.fileno())) == signature(self.path.lstat()),
                 "CLIENT_SELECTED_BUILD_SELECTOR_CHANGED_DURING_READ")
            self.selector_ref = {"relative_path": CURRENT_SELECTOR, "bytes": len(self.raw),
                                 "sha256": hashlib.sha256(self.raw).hexdigest()}
            self.selection = self.api["selected_client_build_from_selector"](self.raw, owner.reader.read)
            need(self.selection["refs"].get(SHARED_BUILD_PIN["relative_path"]) == SHARED_BUILD_PIN,
                 "CLIENT_SHARED_API_NOT_IN_SELECTED_BUILD")
            self.build_identity = copy.deepcopy(self.selection["build_identity"])
            self.namespace = "_mas_client_build_" + self.build_identity["members_sha256"][:16] + "_" + uuid.uuid4().hex
            self.retain("shared_build_api", shared_module, SHARED_BUILD_PIN, shared_raw)
            self.replay()
        except BaseException:
            self.close(validate=False)
            raise

    def retain(self, name, module, reference, raw, *, registered=False):
        import copy
        need(not self.closed and name not in self.modules, "CLIENT_LOADED_MODULE_WITNESS_CONFLICT")
        self.modules[name] = module
        self.witnesses[name] = {"module": module, "source_ref": dict(reference), "raw": raw,
                                "build_identity": copy.deepcopy(self.build_identity)}
        if registered:
            need(sys.modules.get(module.__name__) is module, "CLIENT_SESSION_MODULE_REGISTRY_CHANGED")
            self.registered[module.__name__] = module

    def register(self, module):
        need(not self.closed and module.__name__ not in sys.modules, "CLIENT_SESSION_NAMESPACE_ALREADY_OWNED")
        sys.modules[module.__name__] = module
        self.registered[module.__name__] = module

    def require_selected_ref(self, reference):
        need(type(reference) is dict and set(reference) == {"relative_path", "bytes", "sha256"}
             and self.selection["refs"].get(reference["relative_path"]) == reference,
             "CLIENT_OWN_SOURCE_NOT_IN_SELECTED_BUILD")

    def replay(self):
        need(not self.closed, "CLIENT_SELECTED_BUILD_CONTEXT_CLOSED")
        self.owner.guard()
        self.owner.reader.replay()
        need(self.signature == signature(os.fstat(self.stream.fileno())) == signature(self.path.lstat())
             and self.native == self.owner.material_session.inputs_module._native(self.stream.fileno()),
             "CLIENT_SELECTED_BUILD_SELECTOR_NATIVE_IDENTITY_CHANGED")
        self.stream.seek(0)
        need(self.stream.read() == self.raw, "CLIENT_SELECTED_BUILD_SELECTOR_BYTES_CHANGED")
        for name, module in self.registered.items():
            need(sys.modules.get(name) is module, "CLIENT_SESSION_MODULE_REGISTRY_CHANGED:" + name)
        self.api["verify_client_module_sources"](self.modules, self.witnesses, self.build_identity,
                                                 selected_refs=self.selection["refs"])

    def provenance(self):
        import copy
        return {"schema_version": "mas-client-selected-build-provenance/1.0",
                "build_identity": copy.deepcopy(self.build_identity),
                "context_identity": copy.deepcopy(self.selection["context_identity"]),
                "selector_ref": dict(self.selector_ref), "shared_bridge_ref": dict(SHARED_BUILD_PIN),
                "client_Source_only_not_result_calculation_build": True}

    def close(self, *, validate=True):
        if self.closed:
            return
        try:
            if validate:
                self.replay()
        finally:
            if self.stream is not None:
                self.stream.close()
            for name, module in self.registered.items():
                if sys.modules.get(name) is module:
                    sys.modules.pop(name)
            self.closed = True


def _active_graph_values(reference, raw, execution_context):
    """One exact active workspace Data artifact, never a selected Code source."""
    import json
    need(type(reference) is dict and set(reference) == {"relative_path", "bytes", "sha256"}
         and reference["relative_path"] == ACTIVE_GRAPH_RELATIVE
         and type(reference["bytes"]) is int and reference["bytes"] > 0
         and type(raw) is bytes and len(raw) == reference["bytes"]
         and hashlib.sha256(raw).hexdigest() == reference["sha256"],
         "CLIENT_EXACT_ACTIVE_GRAPH_DATA_REF_REQUIRED")
    need(type(execution_context) is dict and execution_context.get("active_workspace_disk_artifact_ref") == reference
         and execution_context.get("workspace_guid", "").replace("-", "").lower() == ENTRY_GUID.replace("-", "")
         and execution_context.get("python_node_guid", "").replace("-", "").lower() == NODE_GUID
         and execution_context.get("fixed_graph_structure_sha256") == ACTIVE_GRAPH_PROFILE_SHA256,
         "CLIENT_ACTIVE_GRAPH_REGISTERED_EXECUTION_IDENTITY_REQUIRED")
    def pairs(items):
        result = {}
        for key, value in items:
            need(key not in result, "CLIENT_ACTIVE_GRAPH_DUPLICATE_FIELD")
            result[key] = value
        return result
    graph = json.loads(raw, object_pairs_hook=pairs)
    nodes = [row for row in graph["Nodes"] if row.get("Id") == NODE_GUID]
    need(graph["Uuid"] == ENTRY_GUID and graph["View"]["Dynamo"]["RunType"] == "Manual" and len(nodes) == 1
         and nodes[0].get("Engine") == "CPython3" and type(execution_context.get("actual_node_code_utf8")) is str
         and nodes[0].get("Code") == execution_context["actual_node_code_utf8"],
         "CLIENT_ACTIVE_GRAPH_DATA_SCRIPT_OR_MANUAL_IDENTITY_CHANGED")
    return dict(reference)


def _retain_client_bootstrap_sources(session, material_module, material_raw):
    context = session.build_context
    loaded = getattr(session.guard, "loaded_bootstrap", None)
    need(type(loaded) is types.ModuleType, "CLIENT_ACTUAL_LOADED_BOOTSTRAP_REQUIRED")
    context.require_selected_ref(session.guard.source_ref)
    reference = getattr(session.guard, "caller_ref", None)
    need(type(reference) is dict, "CLIENT_ACTUAL_CALLER_AND_GRAPH_REFS_REQUIRED")
    context.require_selected_ref(reference)
    session.reader.read(reference)
    session.guard()
    session.active_graph_ref = _active_graph_values(getattr(session.guard, "graph_ref", None),
        getattr(session.guard, "graph_artifact_raw", None), getattr(session.guard, "execution_context", None))
    graph_fd = getattr(session.guard, "graph_artifact_fd", None)
    need(type(graph_fd) is int and graph_fd >= 0, "CLIENT_ACTIVE_GRAPH_RETAINED_DESCRIPTOR_REQUIRED")
    info = os.fstat(graph_fd)
    need(stat.S_ISREG(info.st_mode) and info.st_nlink == 1 and info.st_size == session.active_graph_ref["bytes"],
         "CLIENT_ACTIVE_GRAPH_RETAINED_FILE_REQUIRED")
    session.active_graph_native = session.material_session.inputs_module._native(graph_fd)
    session.guard()
    context.retain("client_bootstrap", loaded, session.guard.source_ref,
                   session.reader.read(session.guard.source_ref))
    context.retain("material_bootstrap", material_module, MATERIAL_ENTRY, material_raw)
    original = session.material_session
    input_ref = dict(material_module.INPUTS_PIN)
    context.retain("original_inputs", original.inputs_module, input_ref, session.reader.read(input_ref))
    for name, module in original.modules.items():
        reference = material_module.CODE_PINS[name]
        context.retain("original_material_" + name, module, reference, session.reader.read(reference))


class SourceSession:
    def __init__(self, source_guard):
        self.root = Path(os.path.abspath(__file__)).parents[5]
        need(Path(os.path.abspath(__file__)).relative_to(self.root).as_posix() == HERE + "bootstrap.py", "MANUAL_CAPTURE_ORIGINAL_SOURCE_PATH_REQUIRED")
        self.guard, self.material_stream, self.material_session, self.read_bridge = source_guard, None, None, None
        self.build_context = None
        self._normal_closed, self._source_closed, self._capture_pending = False, False, None
        self._bridge_exit_code, self._bridge_failure_reason = None, None
        try:
            source_guard()
            need(type(getattr(source_guard, "source_fd", None)) is int and
                 getattr(source_guard, "source_ref", {}).get("relative_path") == HERE + "bootstrap.py", "MANUAL_CAPTURE_GRAPH_RETAINED_SOURCE_REQUIRED")
            path = self.root / MATERIAL_ENTRY["relative_path"]
            before = plain_file(path)
            self.material_stream = path.open("rb")
            raw = self.material_stream.read()
            need(len(raw) == MATERIAL_ENTRY["bytes"] and hashlib.sha256(raw).hexdigest() == MATERIAL_ENTRY["sha256"] and
                 signature(before) == signature(os.fstat(self.material_stream.fileno())) == signature(path.lstat()), "MANUAL_CAPTURE_EXECUTED_R5_LOADER_PIN_REQUIRED")
            def guard():
                source_guard()
                need(signature(before) == signature(os.fstat(self.material_stream.fileno())) == signature(path.lstat()), "MANUAL_CAPTURE_RETAINED_R5_LOADER_CHANGED")
            guard.source_fd = self.material_stream.fileno()
            module = types.ModuleType("_mas_selected_wall_original_r5")
            module.__file__ = str(path)
            exec(compile(raw, str(path), "exec", dont_inherit=True), module.__dict__)
            self.material_session = module.SourceSession(guard)
            self.reader = self.material_session.reader
            self.reader.read(MATERIAL_ENTRY)
            self.reader.read(source_guard.source_ref)
            self.build_context = _ClientBuildContext(self)
            _retain_client_bootstrap_sources(self, module, raw)
            caller_ref = getattr(source_guard, "caller_ref", None)
            need(type(caller_ref) is dict and caller_ref.get("relative_path") == HERE + "node_caller.py"
                 and type(getattr(source_guard, "caller_source_fd", None)) is int,
                 "MANUAL_CAPTURE_ACTUAL_RETAINED_NODE_CALLER_REQUIRED")
            self.reader.read(caller_ref)
            self.caller_native = self.material_session.inputs_module._native(source_guard.caller_source_fd)
            self.entry_native = self.material_session.inputs_module._native(source_guard.source_fd)
            self.code_pins = CODE_PINS
            package_name = self.build_context.namespace
            package = types.ModuleType(package_name)
            package.__path__ = [str(Path(__file__).parent)]
            self.build_context.register(package)
            self.modules = {}
            for name, pin in CODE_PINS.items():
                raw = self.reader.read(pin)
                if name == "bridge_cli":
                    continue  # ordinary fixed Python process, never Dynamo exec
                loaded = types.ModuleType(package_name + "." + name)
                loaded.__file__, loaded.__package__ = str(self.root / pin["relative_path"]), package_name
                self.build_context.register(loaded)
                exec(compile(raw, loaded.__file__, "exec", dont_inherit=True), loaded.__dict__)
                self.modules[name] = loaded
                self.build_context.retain("client_" + name, loaded, pin, raw, registered=True)
            self.reader.read(READ_LOCK_PIN)
            self.legacy_contracts = self.material_session.modules["contracts"]
            feedback_name = package_name + "_feedback"
            feedback_package = types.ModuleType(feedback_name)
            feedback_package.__path__ = [str(self.root / RUNTIME / "dynamo/current_design_feedback_r1")]
            self.build_context.register(feedback_package)
            self.feedback_modules = {}
            for name, pin in FEEDBACK_PINS.items():
                loaded = types.ModuleType(feedback_name + "." + name)
                loaded.__file__, loaded.__package__ = str(self.root / pin["relative_path"]), feedback_name
                self.build_context.register(loaded)
                # The pure original projection imports the already-held
                # colour module by its public name. Bind that exact Source for
                # this import only; no qualification or Host module is replaced.
                aliases = {}
                if name in ("projection", "range_builder", "component_ranges"):
                    aliases["component_heatmap"] = self.feedback_modules["component_colour"]
                if name == "dimension":
                    aliases["thickness_applicability"] = self.feedback_modules["thickness"]
                previous = {key: sys.modules.get(key) for key in aliases}
                for key, held_module in aliases.items():
                    sys.modules[key] = held_module
                try:
                    raw = self.reader.read(pin)
                    exec(compile(raw, loaded.__file__, "exec", dont_inherit=True), loaded.__dict__)
                finally:
                    for key, old_module in previous.items():
                        if old_module is None:
                            sys.modules.pop(key, None)
                        else:
                            sys.modules[key] = old_module
                self.feedback_modules[name] = loaded
                self.build_context.retain("feedback_" + name, loaded, pin, raw, registered=True)
            self.feedback_modules["applicability_projection"] = self.modules["applicability_projection"]
            self.reader = self.modules["project_lifecycle"].installed_artifact_reader(self)
            self.material_session.reader = self.reader
            self.replay()
            self.project_connection = self.modules["project_lifecycle"].connect_registered_workspace(self, _invocation_state())
            self.project_connection.connection.wait_connected()
        except BaseException:
            self.close()
            raise

    def replay(self):
        self.guard()
        self.material_session.replay()
        need(self.entry_native == self.material_session.inputs_module._native(self.guard.source_fd), "MANUAL_CAPTURE_GRAPH_NATIVE_HANDLE_CHANGED")
        need(self.caller_native == self.material_session.inputs_module._native(self.guard.caller_source_fd),
             "MANUAL_CAPTURE_NODE_CALLER_NATIVE_HANDLE_CHANGED")
        need(self.active_graph_native == self.material_session.inputs_module._native(self.guard.graph_artifact_fd),
             "MANUAL_CAPTURE_ACTIVE_GRAPH_NATIVE_HANDLE_CHANGED")
        self.build_context.replay()

    def source_refs(self):
        original = self.material_session
        # Includes the old implementation/helper pins without reading its old
        # two-release owner_content DATA. This is Source reuse, not fallback.
        return self.modules["contracts"].unique_pins([self.guard.source_ref, MATERIAL_ENTRY,
            dict(self.build_context.witnesses["original_inputs"]["source_ref"]),
            *CODE_PINS.values(), READ_LOCK_PIN, *FEEDBACK_PINS.values(),
            self.build_context.selector_ref, *[row[0] for row in original.reader.held.values()]])

    def output_directory(self):
        path = Path(__file__).parent / "outputs"
        path.mkdir(exist_ok=True)
        for part in (path, *path.parents):
            state = part.lstat()
            need(not part.is_symlink() and not getattr(state, "st_file_attributes", 0) & 0x400, "MANUAL_CAPTURE_OUTPUT_DIRECTORY_REPARSE_REFUSED")
        return path

    def close(self):
        # Keep the complete protected SourceSession if original child close is
        # unknown; its guard depends on all of these retained inputs.
        if self._source_closed:
            return {"normal_read_session_closed": self._normal_closed,
                    "source_custody_closed": True, "original_exit_code": self._bridge_exit_code}
        if self.read_bridge is not None:
            bridge = self.read_bridge
            try:
                proof = bridge.close()
                need(proof.get("normal_read_session_closed") is True or
                     (bridge.closed and bridge.process.poll() is not None),
                     "MANUAL_CAPTURE_ORIGINAL_READ_BRIDGE_CLOSE_STILL_UNKNOWN")
            except Exception as error:
                # Terminal failure is different from a still-running unknown.
                # Only the original observed Popen and released reader/client
                # resources permit Source release; never claim a normal exit.
                if not (bridge.closed and bridge.process.poll() is not None):
                    raise
                self._bridge_failure_reason = str(error)
            self._bridge_exit_code = bridge.process.poll()
            if self._bridge_exit_code != 0 and self._bridge_failure_reason is None:
                self._bridge_failure_reason = "MANUAL_CAPTURE_ORIGINAL_READ_BRIDGE_TERMINAL_NONZERO:" + str(self._bridge_exit_code)
            self.read_bridge = None
        failures = []
        for name in ("build_context", "material_session", "material_stream"):
            value = getattr(self, name, None)
            if value is not None:
                try:
                    value.close()
                    setattr(self, name, None)
                except Exception as error:
                    failures.append(name + ":" + str(error))
        need(not failures, "MANUAL_CAPTURE_NORMAL_CLOSE_INCOMPLETE:" + ";".join(failures))
        self._source_closed = True
        self._normal_closed = self._bridge_exit_code in (None, 0)
        if self._bridge_failure_reason is not None:
            raise ValueError(self._bridge_failure_reason)
        return {"normal_read_session_closed": self._normal_closed,
                "source_custody_closed": True, "original_exit_code": self._bridge_exit_code}


def _request(operation, request_json):
    need(operation in ("capture", "capture_and_A"), "MANUAL_CAPTURE_READONLY_OPERATIONS_ONLY")
    def pairs(rows):
        result = {}
        for key, value in rows:
            need(key not in result, "MANUAL_CAPTURE_DUPLICATE_REQUEST_FIELD")
            result[key] = value
        return result
    import json
    request = json.loads(request_json, object_pairs_hook=pairs,
        parse_constant=lambda value: (_ for _ in ()).throw(ValueError("MANUAL_CAPTURE_NONFINITE_REQUEST")))
    keys = {"target", "package_id", "expected_base_sha256", "output_filename"}
    if operation == "capture_and_A":
        keys.add("request_id")
    need(type(request) is dict and set(request) == keys, "MANUAL_CAPTURE_CLOSED_REQUEST_REQUIRED")
    target = request["target"]
    need(type(target) is dict and set(target) == {"document_unique_id", "wall_unique_id"}
         and all(type(value) is str and bool(value) for value in target.values()), "MANUAL_CAPTURE_EXACT_TARGET_REQUIRED")
    import re
    need(type(request["package_id"]) is str and bool(request["package_id"])
         and type(request["expected_base_sha256"]) is str
         and re.fullmatch(r"[0-9a-f]{64}", request["expected_base_sha256"]), "MANUAL_CAPTURE_EXPLICIT_ADMITTED_PACKAGE_REQUIRED")
    need(type(request["output_filename"]) is str
         and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]*\.json", request["output_filename"])
         and ".." not in request["output_filename"], "MANUAL_CAPTURE_NEW_OUTPUT_FILENAME_REQUIRED")
    if operation == "capture_and_A":
        need(type(request["request_id"]) is str and re.fullmatch(r"[A-Za-z0-9_.:-]{1,160}", request["request_id"]),
             "MANUAL_CAPTURE_EXPLICIT_OWNER_REQUEST_ID_REQUIRED")
    return request


def _capture(session, request):
    """Current selected wall only; the original controller has no edit call here."""
    core = session.modules["contracts"]
    Backend = session.modules["host_adapter"].backend_factory(session.material_session.modules["host"], session.legacy_contracts)
    pending = session._capture_pending
    if pending is None:
        import copy
        pending = {"request": copy.deepcopy(request), "native_before": core.canonical(Backend().inspect()),
                   "descriptor": None, "stage": "describe"}
        session._capture_pending = pending
        session.read_bridge = session.modules["bridge_client"].CommonReadBridge(session.root, session.code_pins["bridge_cli"],
            session.replay, session.output_directory())
    need(pending["request"] == request, "MANUAL_CAPTURE_ORIGINAL_PENDING_REQUEST_CHANGED")
    session.replay()
    need(core.canonical(Backend().inspect()) == pending["native_before"],
         "MANUAL_CAPTURE_NATIVE_SNAPSHOT_CHANGED_WHILE_WAITING")
    bridge = session.read_bridge
    if pending["descriptor"] is None:
        pending["descriptor"] = bridge.describe()
    descriptor = pending["descriptor"]
    pending["stage"] = "open"
    need(descriptor["base_binding"]["package_id"] == request["package_id"]
         and descriptor["base_identity_sha256"] == request["expected_base_sha256"], "MANUAL_CAPTURE_EXPLICIT_PACKAGE_PIN_MISMATCH")
    catalog = bridge.open(descriptor)
    session.replay()
    need(core.canonical(Backend().inspect()) == pending["native_before"],
         "MANUAL_CAPTURE_NATIVE_SNAPSHOT_CHANGED_WHILE_WAITING")
    core.validate_catalog(catalog)
    need({row["member_record_id"] for row in catalog["rows"]} == ALLOWED_MEMBERS,
         "USER_CAPTURE_EXACT_REGISTERED_COMMON8_REQUIRED")
    def source_replay():
        session.replay()
        bridge.replay()
    session._capture_pending = None  # never resume past the pre-capture read-only stage
    observation = Backend().current_selection(catalog)
    before = observation["before"]
    need({"document_unique_id": before["document"]["unique_id"], "wall_unique_id": before["wall"]["unique_id"]}
         == request["target"], "MANUAL_CAPTURE_SELECTED_TARGET_MISMATCH")
    selections = observation["selections"]
    need(set(selections) == set(core.ORDER), "MANUAL_CAPTURE_ALL_FOUR_PERMANENT_BINDINGS_REQUIRED")
    controller = core.SelectedWallController(legacy_contracts=session.legacy_contracts,
        backend_factory=Backend, catalog=catalog, source_guard=source_replay)
    packet = controller.capture(selections)
    need(packet["engineering_plan"]["target"] == request["target"], "MANUAL_CAPTURE_SELECTION_CHANGED_DURING_CAPTURE")
    packet["source_refs"] = core.unique_pins(packet["source_refs"] + session.source_refs())
    raw = core.canonical(packet) + b"\n"
    path = session.output_directory() / request["output_filename"]
    source_replay()
    with path.open("xb") as stream:
        need(stream.write(raw) == len(raw), "MANUAL_CAPTURE_SHORT_WRITE")
        stream.flush()
        os.fsync(stream.fileno())
    reference = {"relative_path": path.relative_to(session.root).as_posix(), "bytes": len(raw),
                 "sha256": hashlib.sha256(raw).hexdigest()}
    session.reader.read_host_capture(reference, provider_ref=session.guard.source_ref)
    def native_replay():
        source_replay()
        selected = Backend().inspect()
        need({"document_unique_id": selected["document"]["unique_id"], "wall_unique_id": selected["wall"]["unique_id"]}
             == request["target"], "MANUAL_CAPTURE_SELECTED_TARGET_CHANGED")
        current = Backend(request["target"]).capture_observation(packet["engineering_plan"])
        import copy
        current["native_association"] = copy.deepcopy(packet["observation"]["native_association"])
        need(session.legacy_contracts.semantic_observation_sha256(current) == packet["snapshot_identity"]["semantic_observation_sha256"],
             "MANUAL_CAPTURE_NATIVE_QUANTITIES_LAYERS_OR_MESH_CHANGED")
    native_replay()
    return packet, raw, reference, source_replay, native_replay


ENTRY_GUID = '773cd294-a612-4fc9-9943-9b2959a489de'
NODE_GUID = 'f9ea680fb3a94489b33eaeeb3f499f29'
ACTIVE_GRAPH_RELATIVE = '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/dynamo/user_selected_wall_r13/graph.dyn'
ACTIVE_GRAPH_PROFILE_SHA256 = '99d4cfb4d07747df83e8da3e89e77121a86acaba7990dca7a995b9d65f0f6dc5'
REGISTERED_DOCUMENT_UID = '8764c510-57b7-44c3-bddf-266d86c26380-0000c160'
REGISTERED_WALL_UIDS = frozenset(['1abe6489-48e2-4da3-afff-9bb25981a79d-00052810', '869ad21e-2ae6-445d-92d4-cb3cf1a0fadf-000526aa', 'f6d1fe28-25cf-4a0f-babd-c92c168639e6-000526fe'])
ALLOWED_MEMBERS = frozenset(['M-EW-CORE-001', 'M-EW-CORE-002', 'M-EW-EXTF-001', 'M-EW-INSL-001', 'M-EW-INSL-002', 'M-EW-INSL-003', 'M-EW-INSL-004', 'M-EW-INTF-001'])

PACKAGE_ID = "COL-MATERIAL-MODE-COMMON-BASE-1.0.0-R1"
BASE_SHA256 = "c52f7651dcc82bbb2f8ae77984908e85399cdd47c7fb1792c0a81c9821740356"


def _invocation_bytes(value):
    import json
    return (json.dumps(value,ensure_ascii=False,sort_keys=True,separators=(",",":"))+"\n").encode("utf-8")


def _invocation_state():
    import threading
    name="_mas_user_capture_invocation_state_r5"
    state=types.ModuleType(name)
    state.lock,state.entries,state.evaluations=threading.RLock(),{},0
    return sys.modules.setdefault(name,state)


def _install_pending_manual_refresh(*, workspace, node, current_workspace, same_object, read_manual_action,
                                    manual_mode, mark_modified, source_guard):
    """Reuse the product Manual dirty hint, only for this retained Owner wait."""
    source_guard()
    fixed = read_manual_action(workspace)
    root = Path(source_guard.loaded_bootstrap.__file__).parents[
        len(Path(source_guard.source_ref["relative_path"]).parts) - 1]
    refs = (dict(source_guard.source_ref), dict(source_guard.caller_ref), dict(source_guard.graph_ref))
    state = _invocation_state()
    if not hasattr(state, "pending_manual_refresh"):
        state.pending_manual_refresh = {}
    key = tuple(fixed[name] for name in ("process_id", "process_start_ticks", "workspace_runtime_hash"))
    with state.lock:
        previous = state.pending_manual_refresh.get(key)
        if previous is not None:
            need(same_object(previous["workspace"], workspace) and same_object(previous["node"], node),
                 "USER_CAPTURE_MANUAL_REFRESH_OBJECT_IDENTITY_CONFLICT")
            if previous["refs"] == refs:
                return {"installed": True, "duplicate_handler_added": False, "Run_called": False}
            workspace.EvaluationStarted -= previous["handler"]
            workspace.NodesCleared -= previous["close_handler"]
            workspace.Disposed -= previous["close_handler"]
        record = {"workspace": workspace, "node": node, "refs": refs,
                  "refresh_count": 0, "last_error": None, "last_evaluation_count": None}
        def refresh(sender, event):
            streams = []
            try:
                need(same_object(sender, workspace) and same_object(current_workspace(), workspace) and manual_mode(workspace),
                     "USER_CAPTURE_MANUAL_REFRESH_CURRENT_REGISTERED_WORKSPACE_REQUIRED")
                actual = read_manual_action(workspace)
                need(all(actual[name] == fixed[name] for name in ("process_id", "process_start_ticks", "workspace_runtime_hash")),
                     "USER_CAPTURE_MANUAL_REFRESH_HOST_IDENTITY_CHANGED")
                with state.lock:
                    waiting = [claim for claim in state.entries.values()
                        if claim.get("source_session") is not None and claim["phase"] == "WAITING_FOR_OWNER_PUBLICATION"
                        and claim.get("original_host_pid") == os.getpid()
                        and claim["record"]["execution_context"].get("executed_bootstrap_source_ref") == refs[0]
                        and claim["record"]["execution_context"].get("executed_in_memory_node_code_ref") == refs[1]
                        and claim["record"]["execution_context"].get("active_workspace_disk_artifact_ref") == refs[2]]
                    if not waiting or record["last_evaluation_count"] == actual["evaluation_count"]:
                        return
                need(str(workspace.Guid).replace("-", "").lower() == ENTRY_GUID.replace("-", "") and
                     Path(str(workspace.FileName)) == root / refs[2]["relative_path"] and
                     str(node.GUID).replace("-", "").lower() == NODE_GUID and str(node.EngineName) == "CPython3" and
                     sum(same_object(item, node) for item in workspace.Nodes) == 1,
                     "USER_CAPTURE_MANUAL_REFRESH_ACTUAL_NODE_IDENTITY_CHANGED")
                caller_raw = None
                for index, reference in enumerate(refs):
                    path = root / reference["relative_path"]
                    before = signature(plain_file(path))
                    stream = path.open("rb")
                    streams.append(stream)
                    raw = stream.read()
                    need(before == signature(os.fstat(stream.fileno())) == signature(path.lstat()) and
                         len(raw) == reference["bytes"] and hashlib.sha256(raw).hexdigest() == reference["sha256"],
                         "USER_CAPTURE_MANUAL_REFRESH_EXACT_SOURCE_CHANGED")
                    if index == 1:
                        caller_raw = raw
                need(str(node.Script).encode("utf-8") == caller_raw,
                     "USER_CAPTURE_MANUAL_REFRESH_ACTUAL_SCRIPT_CHANGED")
                mark_modified(True)  # public cache hint only; never Run/RequestRun
                record["last_evaluation_count"] = actual["evaluation_count"]
                record["refresh_count"] += 1
                record["last_error"] = None
            except Exception as error:
                record["last_error"] = str(error)
            finally:
                for stream in reversed(streams):
                    stream.close()
        def closed():
            with state.lock:
                workspace.EvaluationStarted -= refresh
                workspace.NodesCleared -= closed
                workspace.Disposed -= closed
                if state.pending_manual_refresh.get(key) is record:
                    state.pending_manual_refresh.pop(key)
        record["handler"], record["close_handler"] = refresh, closed
        workspace.EvaluationStarted += refresh
        workspace.NodesCleared += closed
        workspace.Disposed += closed
        state.pending_manual_refresh[key] = record
        return {"installed": True, "duplicate_handler_added": False, "Run_called": False}


def _invocation_ref(path):
    raw=path.read_bytes()
    return {"filename":path.name,"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}


def _nonce_identity(nonce,execution_context):
    need(type(nonce) is int and nonce>=0,"USER_CAPTURE_NONNEGATIVE_INTEGER_NONCE_REQUIRED")
    need(type(execution_context) is dict and execution_context.get("workspace_guid","").replace("-","").lower()==ENTRY_GUID.replace("-","")
         and execution_context.get("python_node_guid","").replace("-","").lower()==NODE_GUID,
         "USER_CAPTURE_REGISTERED_ENTRY_IDENTITY_REQUIRED")
    return {"registered_entry_guid":ENTRY_GUID,"python_node_guid":NODE_GUID,"nonce":nonce}


def _bridge_claim(nonce, execution_context, *, for_settlement=False):
    """Find only a same-interpreter original invocation; never make a claim."""
    identity = _nonce_identity(nonce, execution_context)
    state = sys.modules.get("_mas_user_capture_invocation_state_r5")
    if state is None:
        return None
    with state.lock:
        matches = [claim for claim in state.entries.values() if claim["record"]["identity"] == identity]
        need(len(matches) <= 1, "USER_CAPTURE_AMBIGUOUS_ORIGINAL_INVOCATION")
        if not matches:
            return None
        claim = matches[0]
        if claim.get("source_session") is None:
            return None  # an old .done is never a new waiting instance
        original = claim["record"]["execution_context"]
        keys = ("workspace_guid", "python_node_guid", "active_workspace_disk_artifact_ref",
                "fixed_graph_structure_sha256", "executed_in_memory_node_code_ref", "executed_bootstrap_source_ref")
        if for_settlement:
            # A saved input change may invalidate the original graph guard.
            # Settlement never consumes its old Native/catalog facts and the
            # original bridge still enforces that guard before any RPC.
            keys = ("workspace_guid", "python_node_guid", "fixed_graph_structure_sha256",
                    "executed_in_memory_node_code_ref", "executed_bootstrap_source_ref")
        need(all(original.get(key) == execution_context.get(key) for key in keys),
             "USER_CAPTURE_ORIGINAL_RECOVERY_SCOPE_CHANGED")
        need(claim.get("original_host_pid") == os.getpid(), "USER_CAPTURE_ORIGINAL_HOST_PROCESS_REQUIRED")
        return claim


def _bridge_claim_view(claim):
    session = claim.get("source_session")
    bridge = getattr(session, "read_bridge", None)
    pending = bridge.pending_request() if bridge is not None else None
    owner = claim.get("owner_continuation")
    owner_waiting = type(owner) is dict and claim["phase"] == "WAITING_FOR_OWNER_PUBLICATION"
    trace = owner["cycle"]["trace"] if owner_waiting else {}
    return {"original_invocation_id": claim["invocation_id"], "original_nonce": claim["record"]["identity"]["nonce"],
        "original_request_id": owner["request_id"] if owner_waiting else (None if pending is None else pending["request_id"]),
        "original_read_bridge": pending,
        "same_original_bridge_recovery_available": session is not None,
        "same_original_owner_recovery_available": session is not None and owner_waiting,
        "original_owner_phase": owner["cycle"]["pending"]["phase"] if owner_waiting else None,
        "capture_continuation_available": session is not None and session._capture_pending is not None
            and claim["phase"] == "WAITING_FOR_READ_BRIDGE",
        "new_Popen_or_SourceSession_created": False,
        "capture_POSTs": int(trace.get("capture_prepare_sent") is True),
        "execute_POST_attempts": int(trace.get("execute_sent") is True),
        "Owner_calls": None if owner_waiting else 0,
        "Owner_outcome_inferred_from_acknowledgement": False}


def _attach_invocation_session(source_guard, session):
    claim = source_guard.entry_invocation
    state = _invocation_state()
    with state.lock:
        need(state.entries.get(str(claim["path"].absolute())) is claim and claim["phase"] == "ENTERED"
             and claim.get("source_session") is None, "USER_CAPTURE_ORIGINAL_SESSION_ALREADY_OWNED")
        claim["source_session"], claim["resume_runner"] = session, run_user_capture


def _release_invocation_session(claim, session):
    need(claim.get("source_session") is session and session._source_closed is True,
         "USER_CAPTURE_ORIGINAL_SESSION_SOURCE_CUSTODY_NOT_CLOSED")
    custody = claim.get("caller_source_custody")
    if custody is not None:
        custody.release_after_source_close()
    claim["source_session"] = None
    claim["resume_runner"] = None
    claim.pop("owner_continuation", None)


def recover_user_capture_bridge(*, nonce, execution_context, request_id=None, continue_capture=False, settle=False):
    """Public original-invocation continuation/settlement, never a new bridge."""
    need(type(continue_capture) is bool and type(settle) is bool and not (continue_capture and settle),
         "USER_CAPTURE_ONE_EXPLICIT_RECOVERY_ACTION_REQUIRED")
    claim = _bridge_claim(nonce, execution_context, for_settlement=settle)
    if claim is None or claim.get("source_session") is None:
        return ["ORIGINAL_BRIDGE_NOT_RETAINED", {"status": "ORIGINAL_BRIDGE_NOT_RETAINED",
            "original_nonce": nonce, "old_completion_not_rewritten": True, "new_Popen_or_SourceSession_created": False,
            "capture_POSTs": 0, "Owner_calls": 0, "automatic_retry": False}]
    state = _invocation_state()
    with state.lock:
        view = _bridge_claim_view(claim)
        need(request_id == view["original_request_id"], "USER_CAPTURE_EXACT_ORIGINAL_PENDING_REQUEST_REQUIRED")
        session = claim["source_session"]
        if (continue_capture or settle) and claim["phase"] == "WAITING_FOR_OWNER_PUBLICATION":
            need(type(claim.get("owner_continuation")) is dict and session._capture_pending is None,
                 "USER_CAPTURE_ORIGINAL_OWNER_CONTINUATION_REQUIRED")
            if settle:
                session.guard.resume_settlement_action(execution_context)
            else:
                session.guard.resume_manual_action(execution_context)
            claim["phase"] = "ENTERED"
            # False only settles the original Owner operation by GET. It can
            # never execute a prepared but still-unexecuted capture intention.
            return claim["resume_runner"](nonce=nonce, source_guard=session.guard,
                _resume_claim=claim, _owner_read_only=settle)
        if continue_capture:
            need(claim["phase"] == "WAITING_FOR_READ_BRIDGE" and session._capture_pending is not None,
                 "USER_CAPTURE_ORIGINAL_OPERATION_REQUIRES_SETTLE_ONLY")
            session.guard.resume_manual_action(execution_context)
            claim["phase"] = "ENTERED"
            return claim["resume_runner"](nonce=nonce, source_guard=session.guard, _resume_claim=claim)
        if not settle:
            status = "ORIGINAL_OWNER_WAITING" if view.get("same_original_owner_recovery_available") else "ORIGINAL_READ_BRIDGE_WAITING"
            return [status, {"status": status, **view,
                "automatic_retry": False, "capture_continued": False}]
        session.guard.resume_settlement_action(execution_context)
        errors = []
        original_bridge = session.read_bridge
        try:
            try:
                session.close()
            except Exception as error:
                errors.append(str(error))
                # A known nonzero exit remains failure, but must not leave an
                # ended instance permanently holding Source or blocking nonce.
                need(session._source_closed is True, "USER_CAPTURE_ORIGINAL_CLOSE_STILL_UNKNOWN")
            _release_invocation_session(claim, session)
        except Exception as error:
            errors.append(str(error))
            claim["phase"] = "WAITING_FOR_SOURCE_CLOSE"
            return ["ORIGINAL_READ_BRIDGE_CLOSE_UNKNOWN", {"status": "ORIGINAL_READ_BRIDGE_CLOSE_UNKNOWN",
                **_bridge_claim_view(claim), "closure_errors": errors, "automatic_retry": False,
                "entry_normal_close": {"attempted": True, "completed": False}}]
        claim["phase"] = "ENTERED"
        prior = claim.get("pending_output", {})
        import copy
        result = copy.deepcopy(prior)
        result.update(status="ORIGINAL_READ_BRIDGE_TERMINAL_FAILURE" if not session._normal_closed else
                ("CAPTURE_CANCELLED_BEFORE_OWNER" if session._capture_pending is not None else prior.get("status", "ORIGINAL_SOURCE_CLOSED")),
            original_invocation_id=claim["invocation_id"], original_nonce=nonce,
            original_request_id=request_id, capture_continued=False, recovery_closure_errors=errors,
            entry_normal_close={"attempted": True, "completed": session._normal_closed,
                "source_custody_closed": session._source_closed, "original_exit_code": session._bridge_exit_code,
                "original_EOF_and_Popen_exit_observed": True},
            original_caller_custody_closed=claim.get("caller_source_closed") is True,
            new_Popen_or_SourceSession_created=False, capture_POSTs=0, Owner_calls=0, automatic_retry=False)
        label = "ORIGINAL_READ_BRIDGE_SETTLED | no capture/POST" if session._normal_closed else "ORIGINAL_READ_BRIDGE_TERMINAL_FAILURE | Source closed"
        return [label, result]


def _claim_user_invocation(*,nonce,execution_context,output_directory):
    """Claim by registered entry/node/nonce, before selection/SourceSession.

    Wall changes, disk input saves, repeated evaluations and interpreter resets
    cannot turn the same nonce into another capture or Owner request.
    """
    import datetime
    import json
    import uuid
    identity=_nonce_identity(nonce,execution_context)
    key_hash=hashlib.sha256(_invocation_bytes(identity)).hexdigest()
    directory=Path(output_directory)
    directory.mkdir(exist_ok=True)
    for part in (directory,*directory.parents):
        state=part.lstat()
        need(not part.is_symlink() and not getattr(state,"st_file_attributes",0)&0x400,
             "USER_CAPTURE_INVOCATION_DIRECTORY_REPARSE_REFUSED")
    path=directory/("n-"+key_hash+".json")
    completed=directory/("n-"+key_hash+".done.json")
    state=_invocation_state()
    with state.lock:
        state.evaluations+=1
        active = [item for item in state.entries.values() if item.get("source_session") is not None
            or (item.get("caller_source_custody") is not None and not item["caller_source_custody"].closed)]
        other = [item for item in active if item["record"]["identity"] != identity]
        if other:
            return None, {"status": "ORIGINAL_READ_BRIDGE_PENDING_DIFFERENT_NONCE_REFUSED",
                **_bridge_claim_view(other[0]), "same_original_bridge_recovery_available": False,
                "requested_nonce": nonce, "automatic_retry": False}
        previous=state.entries.get(str(path.absolute()))
        if previous is not None or path.exists() or completed.exists():
            prior_id=None
            if path.exists():
                plain_file(path)
                prior_id=json.loads(path.read_bytes()).get("invocation_id")
            original_build=None
            if completed.exists():
                plain_file(completed)
                original_result=json.loads(completed.read_bytes()).get("result")
                if type(original_result) is dict:
                    original_build=original_result.get("client_selected_build")
            recovery = _bridge_claim_view(previous) if previous is not None and previous.get("source_session") is not None else {}
            return None,{"status":"DUPLICATE_EVALUATION_SUPPRESSED","nonce":nonce,"original_invocation_id":prior_id,
                **recovery,
                "current_interpreter_evaluation_index":state.evaluations,"SourceSession_opened_this_evaluation":False,
                "native_selection_read_this_evaluation":False,"native_capture_called_this_evaluation":False,"Owner_called_this_evaluation":False,
                "prior_completion_present":completed.exists(),"pending_or_unknown_prior_outcome_requires_GET_only_read":not completed.exists(),
                "original_client_selected_build":original_build,"original_build_provenance":"unknown" if original_build is None else "retained_original",
                "current_build_observed_this_evaluation":False,"clear_previous_heatmap":True,
                "next_action":("Repeat Manual Run with this same nonce and unchanged graph for the original operation"
                    if recovery else "Keep this result for reading; choose a new unused nonnegative sequence only for a new explicit capture/A"), "automatic_retry":False}
        record={"schema_version":"mas-reusable-user-capture-invocation/1.0","identity":identity,
            "execution_context":execution_context,"invocation_id":uuid.uuid4().hex,
            "claimed_at_utc":datetime.datetime.now(datetime.timezone.utc).isoformat(),
            "phase":"CLAIMED_BEFORE_SOURCE_SESSION_SELECTION_OR_CAPTURE", "current_interpreter_evaluation_index":state.evaluations,
            "evidence_class":"ENTRY_AND_ACTUAL_SOURCE_BYTES_NOT_SCIENTIFIC_RESULT","permission_or_scientific_admission_created":False}
        raw=_invocation_bytes(record)
        try:
            with path.open("xb") as stream:
                need(stream.write(raw)==len(raw),"USER_CAPTURE_INVOCATION_SHORT_WRITE")
                stream.flush()
                os.fsync(stream.fileno())
        except FileExistsError:
            return None,{"status":"DUPLICATE_EVALUATION_SUPPRESSED","nonce":nonce,"concurrent_atomic_claim_observed":True,
                "SourceSession_opened_this_evaluation":False,"native_selection_read_this_evaluation":False,
                "native_capture_called_this_evaluation":False,"Owner_called_this_evaluation":False,"automatic_retry":False}
        plain_file(path)
        claim={"record":record,"path":path,"completed_path":completed,"raw":raw,"phase":"CLAIMED","invocation_id":record["invocation_id"]}
        claim["original_host_pid"] = os.getpid()
        state.entries[str(path.absolute())]=claim
        return claim,{"invocation_id":claim["invocation_id"],"nonce":nonce,"invocation_artifact":_invocation_ref(path),
            "entry_count_for_nonce":1,"automatic_retry":False}


def _verify_user_invocation(source_guard,nonce):
    claim=getattr(source_guard,"entry_invocation",None)
    need(type(claim) is dict,"USER_CAPTURE_PRECLAIMED_INVOCATION_REQUIRED")
    state=_invocation_state()
    with state.lock:
        need(state.entries.get(str(claim["path"].absolute())) is claim and claim["phase"]=="CLAIMED",
             "USER_CAPTURE_INVOCATION_ALREADY_ENTERED_OR_NOT_OWNED")
        plain_file(claim["path"])
        need(claim["path"].read_bytes()==claim["raw"],"USER_CAPTURE_INVOCATION_ARTIFACT_CHANGED")
        need(claim["record"]["identity"]==_nonce_identity(nonce,source_guard.execution_context)
             and claim["record"]["execution_context"]==source_guard.execution_context,"USER_CAPTURE_INVOCATION_IDENTITY_CHANGED")
        claim["phase"]="ENTERED"
    return {"invocation_id":claim["invocation_id"],"nonce":nonce,"invocation_artifact":_invocation_ref(claim["path"]),
        "entry_count_for_nonce":1,"automatic_retry":False}


def _finish_invocation(claim,result,*,caller_retained_streams_closed):
    import datetime
    state=_invocation_state()
    with state.lock:
        need(state.entries.get(str(claim["path"].absolute())) is claim and claim["phase"] in ("CLAIMED","ENTERED","WAITING_FOR_READ_BRIDGE","WAITING_FOR_SOURCE_CLOSE","WAITING_FOR_OWNER_PUBLICATION"),
             "USER_CAPTURE_INVOCATION_ALREADY_COMPLETED_OR_NOT_OWNED")
        plain_file(claim["path"])
        need(claim["path"].read_bytes()==claim["raw"],"USER_CAPTURE_INVOCATION_ARTIFACT_CHANGED")
        if claim.get("source_session") is not None:
            import copy
            claim["pending_output"] = copy.deepcopy(result)
            return {"status": "PENDING_ORIGINAL_INVOCATION_NOT_COMPLETED", **_bridge_claim_view(claim),
                "caller_retained_source_streams_closed": False, "completion_file_written": False, "automatic_retry": False}
        reservation_close = None
        if claim.get('independent_capture_reservation') is not None:
            status, raw = claim['independent_capture_client'].request('close', {
                'reservation_id': claim['independent_capture_reservation']['reservation_id'], 'cancel': False})
            import json
            reservation_close = json.loads(raw)
            need(status in (200, 202) and reservation_close.get('status') in ('held', 'closed'),
                 'INDEPENDENT_CAPTURE_ORIGINAL_RESERVATION_CLOSE_UNCONFIRMED')
        record={"schema_version":"mas-reusable-user-capture-completion/1.0","invocation_id":claim["invocation_id"],
            "completed_at_utc":datetime.datetime.now(datetime.timezone.utc).isoformat(),"result":result,
            "caller_retained_source_streams_closed":caller_retained_streams_closed,"automatic_retry":False,
            "evidence_class":"ENTRY_DIAGNOSTIC_NOT_INDEPENDENT_SCIENTIFIC_OR_STORE_RECEIPT"}
        raw=_invocation_bytes(record)
        with claim["completed_path"].open("xb") as stream:
            need(stream.write(raw)==len(raw),"USER_CAPTURE_COMPLETION_SHORT_WRITE")
            stream.flush()
            os.fsync(stream.fileno())
        claim["phase"]="COMPLETED"
        return {"invocation_id":claim["invocation_id"],"completion_artifact":_invocation_ref(claim["completed_path"]),
            **({'independent_reservation_close': reservation_close} if reservation_close is not None else {}),
            "caller_retained_source_streams_closed":caller_retained_streams_closed,"entry_normal_close":result.get("entry_normal_close"),"automatic_retry":False}


def _current_registered_target(session):
    Backend=session.modules["host_adapter"].backend_factory(session.material_session.modules["host"],session.legacy_contracts)
    # Original constructor reads actual active doc and exactly one selected
    # typed Wall. It does not inspect mesh/quantities, edit, regenerate or save.
    backend=Backend()
    target={"document_unique_id":str(backend.doc.ProjectInformation.UniqueId),"wall_unique_id":str(backend.wall.UniqueId)}
    need(target["document_unique_id"]==REGISTERED_DOCUMENT_UID and target["wall_unique_id"] in REGISTERED_WALL_UIDS,
         "USER_CAPTURE_OUTSIDE_REGISTERED_PROJECT_THREE_WALL_SCOPE")
    need(not bool(backend.doc.IsModified),"USER_CAPTURE_NORMAL_RVT_SAVE_REQUIRED_BEFORE_CAPTURE")
    session.replay()
    return target


def _request_for_target(nonce,execution_context,target):
    identity=_nonce_identity(nonce,execution_context)
    need(type(target) is dict and set(target)=={"document_unique_id","wall_unique_id"}
         and target["document_unique_id"]==REGISTERED_DOCUMENT_UID and target["wall_unique_id"] in REGISTERED_WALL_UIDS,
         "USER_CAPTURE_OUTSIDE_REGISTERED_PROJECT_THREE_WALL_SCOPE")
    token=hashlib.sha256(_invocation_bytes({"entry":identity,"actual_target":target,"package_id":PACKAGE_ID,"base_sha256":BASE_SHA256})).hexdigest()
    request={"target":target,"package_id":PACKAGE_ID,"expected_base_sha256":BASE_SHA256,
        "output_filename":"cap-"+token+".json","request_id":"user-a-r5:"+token}
    return _request("capture_and_A",_invocation_bytes(request).decode("utf-8"))


def run_user_capture(*,nonce,source_guard,_resume_claim=None,_owner_read_only=False):
    session,operation_result,invocation,request,build_provenance=None,None,None,None,None
    operation_failure=None
    read_bridge_waiting=False
    owner_waiting=False
    normal_close={"SourceSession_opened":False,"attempted":False,"completed":True}
    try:
        if _resume_claim is None:
            invocation=_verify_user_invocation(source_guard,nonce)
            session=SourceSession(source_guard)
            _attach_invocation_session(source_guard,session)
            target=_current_registered_target(session)
            request=_request_for_target(nonce,source_guard.execution_context,target)
            independent = source_guard.entry_invocation.get('independent_capture_reservation')
            if independent is not None:
                need(independent['new_request_id'] == request['request_id']
                     and independent['new_nonce'] == nonce
                     and independent['host_action'] == _product_action_identity(source_guard.execution_context)
                     and independent['source_refs'] == {'bootstrap': source_guard.source_ref,
                         'node': source_guard.caller_ref, 'graph': source_guard.graph_ref},
                     'INDEPENDENT_CAPTURE_NEW_NATIVE_ACTION_OR_SOURCE_CHANGED')
            source_guard.entry_invocation["capture_request"]=request
            source_guard.entry_invocation["entry_receipt"]=invocation
        else:
            need(_resume_claim is source_guard.entry_invocation and _resume_claim["phase"]=="ENTERED"
                 and _resume_claim.get("source_session") is not None,
                 "USER_CAPTURE_ORIGINAL_RESUME_SESSION_REQUIRED")
            session=_resume_claim["source_session"]
            need(session.guard is source_guard and (session._capture_pending is not None
                 or type(_resume_claim.get("owner_continuation")) is dict),
                 "USER_CAPTURE_ORIGINAL_RESUME_GUARD_REQUIRED")
            session.replay()
            invocation=_resume_claim["entry_receipt"]
            request=_resume_claim["capture_request"]
        build_provenance=session.build_context.provenance()
        normal_close["SourceSession_opened"]=True
        claim=source_guard.entry_invocation
        retained=claim.get("owner_continuation")
        if retained is None:
            need(not _owner_read_only,"USER_CAPTURE_READ_ONLY_REQUIRES_ORIGINAL_OWNER_INTENT")
            packet,raw,reference,source_replay,native_replay=_capture(session,request)
            retained={"packet":packet,"raw":raw,"reference":reference,"source_replay":source_replay,
                "native_replay":native_replay,"request_id":request["request_id"],"cycle":None}
            claim["owner_continuation"]=retained
        else:
            need(_resume_claim is claim and retained["request_id"]==request["request_id"],
                 "USER_CAPTURE_SAME_ORIGINAL_OWNER_INTENT_REQUIRED")
            packet,raw,reference=retained["packet"],retained["raw"],retained["reference"]
            source_replay,native_replay=retained["source_replay"],retained["native_replay"]
            source_replay()
            native_replay()
        operation_result={"status":"CURRENT_SELECTED_WALL_CAPTURED_NOT_SCIENTIFIC_ADMISSION","capture_ref":reference,
            "project_client_lifecycle":session.project_connection.view(),
            "snapshot_identity":packet["snapshot_identity"],"actual_collector_source_refs":session.source_refs(),
            "execution_context":source_guard.execution_context,"entry_invocation":invocation,"request":request,
            "model_writes":0,"RVT_saved":False,"direct_Store_calls":0,"automatic_B_freeze":False,"LLM_called":False,"optimization_called":False}
        cycle=session.modules["feedback"].calculate_current(raw,modules=session.feedback_modules,
            source_guard=source_replay,native_guard=native_replay,request_id=request["request_id"],
            resume=retained["cycle"],read_only=_owner_read_only,
            independent_reservation=claim.get("independent_capture_reservation"))
        retained["cycle"]=cycle
        operation_result["owner_cycle"]=cycle
        operation_result["status"]=cycle["status"]
        source_replay()
        native_replay()
        if cycle["status"]=="pending" or cycle.get("transport_continuation_only") is True:
            pending=cycle.get("pending",{})
            need(pending.get("request_id")==request["request_id"]
                 and pending.get("capture_pin")=={"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}
                 and pending.get("snapshot_id")==packet["snapshot_identity"]["snapshot_id"]
                 and pending.get("phase") in ("capture_preparation","owner_execution")
                 and pending.get("mutation_reposted") is False and pending.get("cancellation_sent") is False,
                 "USER_CAPTURE_SAME_ACKNOWLEDGED_OWNER_PENDING_IDENTITY_REQUIRED")
            owner_waiting=True
            claim["phase"]="WAITING_FOR_OWNER_PUBLICATION"
            operation_result.update(_bridge_claim_view(claim))
            operation_result["new_Popen_or_SourceSession_created"]=_resume_claim is None
            operation_result["next_action"]="Repeat Manual Run unchanged; original request only, no capture rePOST"
            output=["WAITING_FOR_ORIGINAL_OWNER | same nonce Manual Run continues",operation_result]
        else:
            output=["CAPTURE_AND_A | "+operation_result["status"],operation_result]
    except Exception as error:
        import traceback
        operation_failure={"error_type":type(error).__name__,"reason":str(error),"traceback":traceback.format_exc()}
        if (str(error).startswith("CLIENT_READ_BRIDGE_RESPONSE_TIMEOUT_PROCESS_NOT_KILLED")
                and session is not None and session._capture_pending is not None
                and session.read_bridge is not None and session.read_bridge.pending_request() is not None):
            read_bridge_waiting=True
            claim=source_guard.entry_invocation
            claim["phase"]="WAITING_FOR_READ_BRIDGE"
            output=["WAITING_FOR_ORIGINAL_READ_BRIDGE | same nonce resumes", {
                "status":"WAITING_FOR_ORIGINAL_READ_BRIDGE_RESPONSE", **_bridge_claim_view(claim),
                "reason":str(error), "operation_failure":operation_failure,
                "entry_invocation":invocation,"request":request,"model_writes":0,"RVT_saved":False,
                "direct_Store_calls":0,"automatic_retry":False,"capture_POSTs":0,"Owner_calls":0}]
        else:
            output=["USER_CAPTURE unavailable: "+str(error),{"status":"unavailable","reason":str(error),"traceback":operation_failure["traceback"],
            "first_rejection_diagnostic":str(error),"operation_failure":operation_failure,
            "operation_returned_before_failure":operation_result,"entry_invocation":invocation,"request":request,
            "execution_context":getattr(source_guard,"execution_context",{}),"model_writes":0,"RVT_saved":False,"direct_Store_calls":0,"automatic_retry":False}]
    finally:
        if session is not None and (read_bridge_waiting or owner_waiting):
            normal_close.update(attempted=False,completed=False,
                deferred_for_original_read_bridge=read_bridge_waiting,deferred_for_original_owner=owner_waiting)
        elif session is not None:
            normal_close["attempted"]=True
            try:
                session.close()
                _release_invocation_session(source_guard.entry_invocation,session)
            except Exception as error:
                if session._source_closed:
                    _release_invocation_session(source_guard.entry_invocation,session)
                else:
                    source_guard.entry_invocation["phase"]="WAITING_FOR_SOURCE_CLOSE"
                import traceback
                closure_failure={"error_type":type(error).__name__,"reason":str(error),"traceback":traceback.format_exc()}
                normal_close.update(completed=False,reason=str(error),source_custody_closed=session._source_closed,original_exit_code=session._bridge_exit_code)
                if operation_failure is not None:
                    output[1]["closure_failure"]=closure_failure
                else:
                    output=["USER_CAPTURE closure unavailable: "+str(error),{"status":"unavailable","reason":"USER_CAPTURE_CLOSE_FAILED:"+str(error),
                        "first_rejection_diagnostic":"USER_CAPTURE_CLOSE_FAILED:"+str(error),"closure_failure":closure_failure,
                        "operation_returned_before_failure":operation_result,"entry_invocation":invocation,"request":request,
                        "execution_context":source_guard.execution_context,"model_writes":0,"RVT_saved":False,"direct_Store_calls":0,"automatic_retry":False}]
    output[1]["entry_normal_close"]=normal_close
    if build_provenance is not None:
        output[1]["client_selected_build"]=build_provenance
    return output


def _product_action_identity(execution_context):
    action = execution_context.get("product_manual_action_identity")
    keys = {"process_id", "process_start_ticks", "workspace_runtime_hash", "evaluation_count"}
    need(type(action) is dict and set(action) == keys and
         all(type(value) is int for value in action.values()) and action["process_id"] > 0 and
         action["process_start_ticks"] > 0 and action["evaluation_count"] >= 0,
         "USER_CAPTURE_ACTUAL_MANUAL_EVALUATION_IDENTITY_REQUIRED")
    return dict(action)


def _product_invocation_records(directory):
    """Inspect only this entry's original once records, never a business database."""
    import json
    import re
    result = []
    for path in directory.glob("n-*.json"):
        if not re.fullmatch(r"n-[0-9a-f]{64}\.json", path.name):
            continue
        plain_file(path)
        record = json.loads(path.read_bytes())
        need(record.get("schema_version") == "mas-reusable-user-capture-invocation/1.0",
             "USER_CAPTURE_ORIGINAL_CLAIM_SCHEMA_REQUIRED")
        identity = record.get("identity", {})
        need(set(identity) == {"registered_entry_guid", "python_node_guid", "nonce"} and
             type(identity["nonce"]) is int and identity["nonce"] >= 0 and
             path.name == "n-" + hashlib.sha256(_invocation_bytes(identity)).hexdigest() + ".json",
             "USER_CAPTURE_ORIGINAL_CLAIM_IDENTITY_FILENAME_MISMATCH")
        # Different historical graph identities remain preserved history.
        if (identity["registered_entry_guid"] != ENTRY_GUID or identity["python_node_guid"] != NODE_GUID):
            continue
        completed_path = path.with_name(path.stem + ".done.json")
        completed = None
        if completed_path.exists():
            plain_file(completed_path)
            completed = json.loads(completed_path.read_bytes())
            need(completed.get("schema_version") == "mas-reusable-user-capture-completion/1.0" and
                 completed.get("invocation_id") == record.get("invocation_id"),
                 "USER_CAPTURE_COMPLETION_ORIGINAL_INVOCATION_REQUIRED")
        result.append({"path": path, "record": record, "completed": completed})
    result.sort(key=lambda row: row["record"]["identity"]["nonce"])
    need(len({row["record"]["identity"]["nonce"] for row in result}) == len(result),
         "USER_CAPTURE_DUPLICATE_NONCE_IDENTITY_REFUSED")
    return result


def _product_prior_terminal(row):
    completed = row["completed"]
    if type(completed) is not dict or completed.get("caller_retained_source_streams_closed") is not True:
        return False
    result = completed.get("result", {})
    if result.get("entry_normal_close", {}).get("completed") is not True:
        return False
    cycle = result.get("owner_cycle")
    if type(cycle) is dict:
        trace = cycle.get("trace", {})
        owner = cycle.get("owner_return")
        if (trace.get("capture_prepare_sent") is True and trace.get("execute_sent") is False and
                trace.get("owner_execution_outcome") == "not_requested" and
                owner is None and cycle.get("owner_pin") is None and
                type(trace.get("request_id")) is str and
                trace["request_id"] == result.get("request", {}).get("request_id")):
            # This closed client invocation never requested calculation. A new
            # explicit Manual action must capture the current Host afresh; the
            # old 202/503 is neither a successful preparation nor an Owner result.
            return True
        return (type(owner) is dict and trace.get("execute_sent") is True and
                trace.get("owner_execution_outcome") not in (None, "not_requested", "unknown_until_original_owner_return") and
                owner.get("request_id") == trace.get("request_id") == result.get("request", {}).get("request_id"))
    # In the original run_user_capture body this explicit null is set only
    # before _capture returns, before calculate_current can call the Owner.
    return ("operation_returned_before_failure" in result and result["operation_returned_before_failure"] is None)


def _product_orphan_requests(session, row):
    """Derive bounded historical identities from a selected Source-only profile."""
    import ast
    instance, deployment = session.modules["installation_instance"].read_instance_and_profile(
        session.root / RUNTIME, expected_source_identity=session.build_context.build_identity)
    need(instance == session.installation_instance, "USER_CAPTURE_RECOVERY_INSTALLATION_CHANGED")
    context = row["record"]["execution_context"]
    profiles = deployment.get("current_design_original_request_recovery_profiles", [])
    need(type(profiles) is list, "USER_CAPTURE_RECOVERY_PROFILE_LIST_REQUIRED")
    matches = [value for value in profiles if type(value) is dict
        and value.get("executed_bootstrap_source_ref") == context.get("executed_bootstrap_source_ref")
        and value.get("executed_node_source_ref") == context.get("executed_in_memory_node_code_ref")]
    need(len(matches) == 1, "USER_CAPTURE_EXACT_HISTORICAL_REQUEST_PROFILE_REQUIRED")
    profile = matches[0]
    need(set(profile) == {"schema_version", "algorithm_id", "executed_bootstrap_source_ref",
        "executed_node_source_ref", "historical_bootstrap_source_ref", "request_scope"}
        and profile["schema_version"] == "mas-user-capture-request-recovery-profile/1.0"
        and profile["algorithm_id"] == "registered-wall-request-sha256/1.0",
        "USER_CAPTURE_SUPPORTED_HISTORICAL_REQUEST_PROFILE_REQUIRED")
    reference = profile["historical_bootstrap_source_ref"]
    executed = profile["executed_bootstrap_source_ref"]
    need(type(reference) is dict and set(reference) == {"relative_path", "bytes", "sha256"}
         and all(reference.get(key) == executed.get(key) for key in ("bytes", "sha256")),
         "USER_CAPTURE_HISTORICAL_SOURCE_PIN_CHANGED")
    historical = ast.parse(session.reader.read(reference))
    current = ast.parse(session.reader.read(session.guard.source_ref))
    functions = {"_invocation_bytes", "_nonce_identity", "_request_for_target"}
    def definitions(tree):
        return {node.name: ast.dump(node, include_attributes=False) for node in tree.body
                if isinstance(node, ast.FunctionDef) and node.name in functions}
    need(definitions(historical) == definitions(current) and set(definitions(historical)) == functions,
         "USER_CAPTURE_HISTORICAL_REQUEST_ALGORITHM_NOT_QUALIFIED")
    names = {"ENTRY_GUID", "NODE_GUID", "REGISTERED_DOCUMENT_UID", "REGISTERED_WALL_UIDS", "PACKAGE_ID", "BASE_SHA256"}
    constants = {}
    for node in historical.body:
        if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name) and node.targets[0].id in names:
            value = node.value
            if node.targets[0].id == "REGISTERED_WALL_UIDS":
                need(isinstance(value, ast.Call) and isinstance(value.func, ast.Name)
                     and value.func.id == "frozenset" and len(value.args) == 1 and not value.keywords,
                     "USER_CAPTURE_HISTORICAL_REGISTERED_TARGETS_REQUIRED")
                value = value.args[0]
            constants[node.targets[0].id] = ast.literal_eval(value)
    need(set(constants) == names and all(type(constants[key]) is str and bool(constants[key]) for key in names - {"REGISTERED_WALL_UIDS"})
         and type(constants["REGISTERED_WALL_UIDS"]) in (tuple, list, set)
         and len(constants["REGISTERED_WALL_UIDS"]) == len(set(constants["REGISTERED_WALL_UIDS"])) > 0
         and all(type(wall) is str and bool(wall) for wall in constants["REGISTERED_WALL_UIDS"]),
         "USER_CAPTURE_HISTORICAL_REQUEST_CONSTANTS_REQUIRED")
    expected_scope = {"mode_id": "material_mode", "path_id": "Path_A",
        "registered_entry_guid": constants["ENTRY_GUID"], "python_node_guid": constants["NODE_GUID"],
        "document_unique_id": constants["REGISTERED_DOCUMENT_UID"],
        "wall_unique_ids": sorted(constants["REGISTERED_WALL_UIDS"]),
        "package_id": constants["PACKAGE_ID"], "base_sha256": constants["BASE_SHA256"]}
    need(profile["request_scope"] == expected_scope, "USER_CAPTURE_HISTORICAL_PROFILE_SCOPE_CHANGED")
    identity = row["record"]["identity"]
    need(set(identity) == {"registered_entry_guid", "python_node_guid", "nonce"}
         and identity["registered_entry_guid"] == constants["ENTRY_GUID"]
         and identity["python_node_guid"] == constants["NODE_GUID"] and type(identity["nonce"]) is int and identity["nonce"] >= 0
         and context.get("workspace_guid", "").replace("-", "").lower() == constants["ENTRY_GUID"].replace("-", "").lower()
         and context.get("python_node_guid", "").replace("-", "").lower() == constants["NODE_GUID"].replace("-", "").lower(),
         "USER_CAPTURE_HISTORICAL_CLAIM_SCOPE_CHANGED")
    result = []
    for wall in sorted(constants["REGISTERED_WALL_UIDS"]):
        target = {"document_unique_id": constants["REGISTERED_DOCUMENT_UID"], "wall_unique_id": wall}
        token = hashlib.sha256(_invocation_bytes({"entry": identity, "actual_target": target,
            "package_id": constants["PACKAGE_ID"], "base_sha256": constants["BASE_SHA256"]})).hexdigest()
        result.append({"target": target, "package_id": constants["PACKAGE_ID"], "expected_base_sha256": constants["BASE_SHA256"],
                       "output_filename": "cap-" + token + ".json", "request_id": "user-a-r5:" + token})
    session.replay()
    return result


def _product_verify_orphan_read(session, row, value, *, requests=None):
    """Accept original Owner-held publication bytes, never a synthetic capture."""
    requests = _product_orphan_requests(session, row) if requests is None else requests
    matches = [request for request in requests if request["request_id"] == value.get("request_id")]
    need(len(matches) == 1 and value.get("schema_version") == "mas-current-design-command-status/1.0"
         and value.get("operation") == "execute" and value.get("mode_id") == "material_mode"
         and value.get("path_id") == "Path_A" and value.get("phase") == value.get("status") == "completed"
         and value.get("retry_authorized") is False and value.get("recovered_from_original_owner_publication") is True,
         "USER_CAPTURE_ORIGINAL_OWNER_PUBLICATION_REQUIRED")
    request = matches[0]
    raw = value.get("recovered_response_utf8")
    need(type(raw) is str, "USER_CAPTURE_ORIGINAL_OWNER_RESPONSE_BYTES_REQUIRED")
    raw = raw.encode("utf-8")
    need(value.get("recovered_response_pin") == {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()},
         "USER_CAPTURE_ORIGINAL_OWNER_RESPONSE_PIN_CHANGED")
    contracts = session.feedback_modules["contracts"]
    response = contracts.document(raw)
    capture_raw = response["capture_raw_utf8"].encode("utf-8")
    capture = contracts.capture_body(capture_raw, fixture=False)
    need(capture["engineering_plan"]["target"] == request["target"], "USER_CAPTURE_ORIGINAL_OWNER_CAPTURE_TARGET_CHANGED")
    prepared = contracts.preparation(response, capture_raw, fixture=False)
    owner, owner_raw = contracts.owner_transport(response, capture_raw, prepared, request["request_id"], fixture=False)
    recovery = value.get("original_publication_inputs")
    need(type(recovery) is dict and recovery == response.get("original_operation_recovery")
         and recovery.get("mode_id") == "material_mode" and recovery.get("path_id") == "Path_A"
         and recovery.get("request_id") == owner["request_id"] == request["request_id"]
         and recovery.get("command") == value.get("command")
         and recovery["command"] == {"request_id": request["request_id"], "wall_unique_id": request["target"]["wall_unique_id"],
                                    "expected_preparation_sha256": prepared["preparation_sha256"]}
         and recovery.get("owner_scope") == owner.get("owner_scope") == prepared.get("owner_scope")
         and recovery.get("project_context_id") == owner.get("project_context_id") == prepared.get("project_context_id"),
         "USER_CAPTURE_ORIGINAL_OWNER_RECOVERY_SCOPE_CHANGED")
    publication_raw = recovery["publication_raw_utf8"].encode("utf-8")
    publication = contracts.document(publication_raw)
    need(publication.get("fixture_only") is False and publication.get("command") == recovery["command"]
         and publication.get("component_id") == recovery.get("component_id")
         and publication.get("wall_unique_id") == request["target"]["wall_unique_id"]
         and publication.get("policy_sha256") == recovery.get("policy_sha256")
         and all(publication.get(key) == recovery.get(key) for key in ("capture_ref", "prepared_ref", "owner_ref")),
         "USER_CAPTURE_ORIGINAL_OWNER_PUBLICATION_RECORD_CHANGED")
    for key, original in (("capture_ref", capture_raw), ("owner_ref", owner_raw), ("publication_ref", publication_raw)):
        reference = recovery[key]
        need(type(reference) is dict and set(reference) == {"relative_path", "bytes", "sha256"}
             and {name: reference[name] for name in ("bytes", "sha256")} ==
                 {"bytes": len(original), "sha256": hashlib.sha256(original).hexdigest()},
             "USER_CAPTURE_ORIGINAL_OWNER_RECOVERY_REFERENCE_CHANGED:" + key)
    session.replay()
    return {"request_id": request["request_id"], "capture_ref": dict(recovery["capture_ref"]),
            "owner_ref": dict(recovery["owner_ref"]), "publication_ref": dict(recovery["publication_ref"]),
            "owner_pin": {"bytes": len(owner_raw), "sha256": hashlib.sha256(owner_raw).hexdigest()},
            "owner_status": owner.get("status"), "recovered_original_owner_publication": True,
            "local_capture_created": False, "claim_or_completion_rewritten": False}


def _product_prior_parts(row):
    completed = row["completed"] or {}
    result = completed.get("result", {})
    operation = result if type(result.get("owner_cycle")) is dict else result.get("operation_returned_before_failure")
    need(type(operation) is dict and type(operation.get("capture_ref")) is dict and
         type(operation.get("request")) is dict,
         "USER_CAPTURE_UNKNOWN_PRIOR_EXACT_REQUEST_AND_CAPTURE_UNAVAILABLE")
    return operation["capture_ref"], operation["request"]


def _product_verify_prior_read(session, row, value):
    if row["completed"] is None:
        return _product_verify_orphan_read(session, row, value)
    capture_ref, request = _product_prior_parts(row)
    raw = session.reader.read_host_capture(capture_ref, provider_ref=session.guard.source_ref)
    contracts = session.feedback_modules["contracts"]
    need(type(value) is dict and type(value.get("preparation")) is dict,
         "USER_CAPTURE_PRIOR_PREPARATION_NOT_OBSERVED")
    prepared = contracts.preparation(value["preparation"], raw, fixture=False)
    owner, owner_raw = contracts.owner_from_read(value, raw, prepared, request["request_id"], fixture=False)
    need(owner.get("request_id") == request["request_id"], "USER_CAPTURE_PRIOR_OWNER_REQUEST_MISMATCH")
    session.replay()
    return {"request_id": request["request_id"], "capture_ref": dict(capture_ref),
            "owner_pin": {"bytes": len(owner_raw), "sha256": hashlib.sha256(owner_raw).hexdigest()},
            "owner_status": owner.get("status")}


def _product_read_or_verify_prior(row, source_guard, *, cached_only=False):
    """GET the original wall; never recapture, re-POST, cancel or retry execute."""
    import json
    session = None
    path = row["path"].with_name(row["path"].stem + ".read.json")
    try:
        session = SourceSession(source_guard)
        if path.exists():
            plain_file(path)
            recovery = json.loads(path.read_bytes())
            need(set(recovery) == {"schema_version", "invocation_id", "response_raw_utf8", "manual_action_identity"} and
                 recovery["schema_version"] == "mas-user-capture-original-operation-readback/1.0" and
                 recovery["invocation_id"] == row["record"]["invocation_id"],
                 "USER_CAPTURE_PRIOR_READBACK_IDENTITY_MISMATCH")
            value = session.feedback_modules["contracts"].document(recovery["response_raw_utf8"].encode("utf-8"))
            verified = _product_verify_prior_read(session, row, value)
            return {"status": "ORIGINAL_OPERATION_TERMINAL_READBACK_VERIFIED", **verified,
                    "readback_ref": _invocation_ref(path), "fresh_nonce_allocated": False,
                    "readback_manual_action_identity": recovery["manual_action_identity"]}
        need(not cached_only, "USER_CAPTURE_PRIOR_TERMINAL_READBACK_REQUIRED")
        if row["completed"] is None:
            requests = _product_orphan_requests(session, row)
            observed = []
            for request in requests:
                transport = session.modules["feedback"].SelectedWallTransport(request["target"]["wall_unique_id"])
                status, raw = transport.send("read_operation", _invocation_bytes({"operation": "execute", "request_id": request["request_id"]}))
                value = session.feedback_modules["contracts"].document(raw)
                need(value.get("schema_version") == "mas-current-design-command-status/1.0"
                     and value.get("operation") == "execute" and value.get("request_id") == request["request_id"]
                     and value.get("mode_id") == "material_mode" and value.get("path_id") == "Path_A"
                     and value.get("retry_authorized") is False, "USER_CAPTURE_EXACT_ORIGINAL_COMMAND_READ_REQUIRED")
                if status == 404:
                    need(value.get("phase") == value.get("status") == "unknown"
                         and value.get("reason") == "CURRENT_DESIGN_NO_RETAINED_COMMAND_IN_THIS_TRANSPORT_LIFETIME",
                         "USER_CAPTURE_ORIGINAL_COMMAND_ABSENCE_REMAINS_UNKNOWN")
                    continue
                need(status == 200, "USER_CAPTURE_PRIOR_COMMAND_READ_HTTP_" + str(status))
                verified = _product_verify_orphan_read(session, row, value, requests=requests)
                observed.append((raw, value, verified))
            need(len(observed) == 1, "USER_CAPTURE_UNIQUE_ORIGINAL_OWNER_TERMINAL_EVIDENCE_REQUIRED")
            raw, value, verified = observed[0]
        else:
            _, request = _product_prior_parts(row)
            transport = session.modules["feedback"].SelectedWallTransport(request["target"]["wall_unique_id"])
            status, raw = transport.send("read")
            need(200 <= status < 300, "USER_CAPTURE_PRIOR_READ_HTTP_" + str(status))
            value = session.feedback_modules["contracts"].document(raw)
            verified = _product_verify_prior_read(session, row, value)
        recovery = {"schema_version": "mas-user-capture-original-operation-readback/1.0",
                    "invocation_id": row["record"]["invocation_id"], "response_raw_utf8": raw.decode("utf-8"),
                    "manual_action_identity": _product_action_identity(source_guard.execution_context)}
        # One recovery record belongs to the original invocation; the original
        # claim and completion bytes remain unchanged.
        encoded = _invocation_bytes(recovery)
        with path.open("xb") as stream:
            need(stream.write(encoded) == len(encoded), "USER_CAPTURE_PRIOR_READBACK_SHORT_WRITE")
            stream.flush()
            os.fsync(stream.fileno())
        return {"status": "ORIGINAL_OPERATION_TERMINAL_OBSERVED_READ_ONLY", **verified,
                "readback_ref": _invocation_ref(path), "fresh_nonce_allocated": False,
                "next_action": "Capture current selection on the next explicit Manual Run.", "mutation_reposted": False}
    except Exception as error:
        return {"status": "ORIGINAL_OPERATION_OUTCOME_UNKNOWN_READ_ONLY", "reason": str(error),
                "original_invocation_id": row["record"].get("invocation_id"),
                "fresh_nonce_allocated": False, "mutation_reposted": False, "automatic_retry": False,
                "clear_previous_heatmap": True}
    finally:
        if session is not None:
            session.close()


def _claim_product_user_invocation(*, first_nonce, execution_context, output_directory, source_guard):
    source_guard()
    _nonce_identity(first_nonce, execution_context)
    action = _product_action_identity(execution_context)
    directory = Path(output_directory)
    directory.mkdir(exist_ok=True)
    for part in (directory, *directory.parents):
        state = part.lstat()
        need(not part.is_symlink() and not getattr(state, "st_file_attributes", 0) & 0x400,
             "USER_CAPTURE_INVOCATION_DIRECTORY_REPARSE_REFUSED")
    state = _invocation_state()
    with state.lock:
        rows = _product_invocation_records(directory)
        matches = [row for row in rows if row["record"].get("execution_context", {}).get("product_manual_action_identity") == action]
        need(len(matches) <= 1, "USER_CAPTURE_MANUAL_ACTION_MULTIPLE_CLAIMS_REFUSED")
        if matches:
            claimed, receipt = _claim_user_invocation(nonce=matches[0]["record"]["identity"]["nonce"],
                execution_context=execution_context, output_directory=directory)
            return claimed, {**receipt, "next_action": "Capture current selection on the next explicit Manual Run after the original operation is terminal."}
        if rows and not _product_prior_terminal(rows[-1]):
            recovery = rows[-1]["path"].with_name(rows[-1]["path"].stem + ".read.json")
            if not recovery.exists():
                return None, _product_read_or_verify_prior(rows[-1], source_guard)
            verified = _product_read_or_verify_prior(rows[-1], source_guard, cached_only=True)
            if verified["status"] != "ORIGINAL_OPERATION_TERMINAL_READBACK_VERIFIED":
                return None, verified
            if verified["readback_manual_action_identity"] == action:
                return None, {**verified, "status": "ORIGINAL_OPERATION_TERMINAL_OBSERVED_READ_ONLY",
                              "next_action": "Capture current selection on the next explicit Manual Run."}
        _nonce_identity(first_nonce, execution_context)
        nonce = max(first_nonce, rows[-1]["record"]["identity"]["nonce"] + 1) if rows else first_nonce
        return _claim_user_invocation(nonce=nonce, execution_context=execution_context, output_directory=directory)


def claim_independent_product_user_invocation(*, first_nonce, execution_context, output_directory, source_guard):
    """Explicit new action only; never called by ordinary product Manual Run.

    Return a separately claimed invocation for the existing retained caller to
    bind and run. The original historical claim is immutable and stays UNKNOWN.
    """
    import json
    source_guard()
    action = _product_action_identity(execution_context)
    directory = Path(output_directory)
    state = _invocation_state()
    session = None
    reservation = None
    client = command = None
    with state.lock:
        rows = _product_invocation_records(directory)
        need(bool(rows) and not _product_prior_terminal(rows[-1]), 'INDEPENDENT_CAPTURE_UNKNOWN_PREDECESSOR_REQUIRED')
        old = rows[-1]
        original_action = _product_action_identity(old['record']['execution_context'])
        # A historical orphan may belong to a closed Host. Only the current
        # retained native guard can identify this new action; history is not a
        # live binding and counters from different workspaces are incomparable.
        need(action == _product_action_identity(source_guard.execution_context)
             and action == getattr(source_guard, 'action', None) and action['process_id'] == os.getpid(),
             'INDEPENDENT_CAPTURE_CURRENT_LIVE_NATIVE_ACTION_REQUIRED')
        same_host_workspace = all(action[key] == original_action[key]
            for key in ('process_id', 'process_start_ticks', 'workspace_runtime_hash'))
        need(not same_host_workspace or action['evaluation_count'] > original_action['evaluation_count'],
             'INDEPENDENT_CAPTURE_ADVANCING_SAME_HOST_ACTION_REQUIRED')
        need(not any(row['record']['execution_context'].get('product_manual_action_identity') == action for row in rows),
             'INDEPENDENT_CAPTURE_MANUAL_ACTION_ALREADY_CONSUMED')
        for claim in state.entries.values():
            custody = claim.get('caller_source_custody')
            need(claim.get('source_session') is None and not claim.get('owner_continuation')
                 and (custody is None or custody.closed), 'INDEPENDENT_CAPTURE_ORIGINAL_NATIVE_WORK_STILL_HELD')
        nonce = max(first_nonce, old['record']['identity']['nonce'] + 1)
        _nonce_identity(nonce, execution_context)
        try:
            session = SourceSession(source_guard)
            excluded = [r['request_id'] for r in _product_orphan_requests(session, old)]
            target = _current_registered_target(session)
            request = _request_for_target(nonce, execution_context, target)
            Backend = session.modules['host_adapter'].backend_factory(session.material_session.modules['host'], session.legacy_contracts)
            backend = Backend()
            version = backend.DB.Document.GetDocumentVersion(backend.doc)
            try:
                version_guid = str(version.VersionGUID).lower()
            finally:
                version.Dispose()
            expectation = {'workspace_guid': execution_context['workspace_guid'].lower(), 'native': {
                'document_unique_id': str(backend.doc.ProjectInformation.UniqueId), 'document_version_guid': version_guid,
                'document_is_modified': bool(backend.doc.IsModified),
                'objects': [{'unique_id': str(backend.wall.UniqueId), 'version_guid': str(backend.wall.VersionGuid).lower()}]}}
            connection = session.project_connection.connection
            with connection.lock:
                binding = dict(connection.expected_binding)
                host = dict(connection.receipt['host_binding'])
            refs = {'bootstrap': source_guard.source_ref, 'node': source_guard.caller_ref, 'graph': source_guard.graph_ref}
            old_ref = {'relative_path': old['path'].relative_to(session.root).as_posix(), **{
                key: _invocation_ref(old['path'])[key] for key in ('bytes', 'sha256')}}
            command = {'schema_version': 'mas-independent-capture-request/1.0',
                'transition_id': 'independent:' + hashlib.sha256(_invocation_bytes({'old': old_ref, 'action': action})).hexdigest(),
                'expected_owner_session_id': host['transport_instance_id'], 'expected_owner_pid': host['owner_pid'],
                'old_invocation_ref': old_ref, 'old_outcome': 'unknown', 'excluded_request_ids': excluded,
                'new_request_id': request['request_id'], 'binding': binding, 'host_expectation': expectation,
                'host_action': action, 'source_refs': refs, 'new_nonce': nonce}
            session.replay()
            client = session.modules['feedback'].IndependentCaptureClient()
            intent = directory / ('i-' + command['transition_id'].split(':', 1)[1] + '.json')
            intent_raw = _invocation_bytes(command)
            if intent.exists():
                plain_file(intent)
                need(intent.read_bytes() == intent_raw, 'INDEPENDENT_CAPTURE_INTENT_CONTENT_CONFLICT')
            else:
                with intent.open('xb') as stream:
                    stream.write(intent_raw)
                    stream.flush()
                    os.fsync(stream.fileno())
            status, response = client.request('reserve', command)
            reservation = json.loads(response)
            need(status == 200 and reservation.get('status') == 'held'
                 and reservation.get('new_request_id') == request['request_id']
                 and all(reservation.get(key) == command[key] for key in ('binding', 'host_expectation', 'host_action', 'source_refs', 'new_nonce', 'old_invocation_ref')),
                 'INDEPENDENT_CAPTURE_ORIGINAL_OWNER_RESERVATION_REFUSED')
            session.close()
            session = None
            source_guard()
            claim, receipt = _claim_user_invocation(nonce=nonce, execution_context=execution_context, output_directory=directory)
            need(claim is not None, 'INDEPENDENT_CAPTURE_NEW_CLAIM_CONFLICT')
            claim['independent_capture_reservation'] = reservation
            claim['independent_capture_client'] = client
            lineage = claim['path'].with_name(claim['path'].stem + '.independent.json')
            with lineage.open('xb') as stream:
                stream.write(_invocation_bytes({'schema_version': 'mas-independent-capture-lineage/1.0',
                    'new_invocation_id': claim['invocation_id'], 'reservation': reservation,
                    'previous_invocation_outcome': 'unknown', 'previous_invocation_is_result_predecessor': False}))
                stream.flush()
                os.fsync(stream.fileno())
            return claim, {**receipt, 'independent_capture_reservation': reservation}
        except BaseException:
            if reservation is None and client is not None and command is not None:
                status, response = client.request('status', {'transition_id': command['transition_id'],
                    'command_sha256': hashlib.sha256(_invocation_bytes(command)).hexdigest()})
                if status == 200:
                    reservation = json.loads(response)
            if reservation is not None and reservation.get('status') == 'held':
                client.request('close', {'reservation_id': reservation['reservation_id'], 'cancel': True})
            raise
        finally:
            if session is not None:
                session.close()


def _install_product_manual_refresh(*, workspace, node, current_workspace, same_object, read_manual_action,
                                    manual_mode, mark_modified, source_guard):
    """Set only this Python cache's execution hint on an explicit Manual run."""
    source_guard()
    fixed = _product_action_identity(source_guard.execution_context)
    root = Path(source_guard.loaded_bootstrap.__file__).parents[
        len(Path(source_guard.source_ref["relative_path"]).parts) - 1]
    refs = (dict(source_guard.source_ref), dict(source_guard.caller_ref), dict(source_guard.graph_ref))
    state = _invocation_state()
    if not hasattr(state, "manual_refresh"):
        state.manual_refresh = {}
    key = tuple(fixed[name] for name in ("process_id", "process_start_ticks", "workspace_runtime_hash"))
    with state.lock:
        previous = state.manual_refresh.get(key)
        if previous is not None:
            need(same_object(previous["workspace"], workspace) and same_object(previous["node"], node),
                 "USER_CAPTURE_MANUAL_REFRESH_OBJECT_IDENTITY_CONFLICT")
            if previous["refs"] == refs:
                return {"installed": True, "duplicate_handler_added": False, "Run_called": False}
            workspace.EvaluationStarted -= previous["handler"]
            workspace.NodesCleared -= previous["close_handler"]
            workspace.Disposed -= previous["close_handler"]
        record = {"workspace": workspace, "node": node, "refs": refs, "refresh_count": 0, "last_error": None}
        def refresh(sender, event):
            streams = []
            try:
                need(same_object(sender, workspace) and same_object(current_workspace(), workspace) and manual_mode(workspace),
                     "USER_CAPTURE_MANUAL_REFRESH_CURRENT_REGISTERED_WORKSPACE_REQUIRED")
                actual = read_manual_action(workspace)
                need(all(actual[name] == fixed[name] for name in ("process_id", "process_start_ticks", "workspace_runtime_hash")),
                     "USER_CAPTURE_MANUAL_REFRESH_HOST_IDENTITY_CHANGED")
                need(str(workspace.Guid).replace("-", "").lower() == ENTRY_GUID.replace("-", "") and
                     Path(str(workspace.FileName)) == root / refs[2]["relative_path"] and
                     str(node.GUID).replace("-", "").lower() == NODE_GUID and str(node.EngineName) == "CPython3" and
                     sum(same_object(item, node) for item in workspace.Nodes) == 1,
                     "USER_CAPTURE_MANUAL_REFRESH_ACTUAL_NODE_IDENTITY_CHANGED")
                caller_raw = None
                for index, reference in enumerate(refs):
                    path = root / reference["relative_path"]
                    before = signature(plain_file(path))
                    stream = path.open("rb")
                    streams.append(stream)
                    raw = stream.read()
                    need(before == signature(os.fstat(stream.fileno())) == signature(path.lstat()) and
                         len(raw) == reference["bytes"] and hashlib.sha256(raw).hexdigest() == reference["sha256"],
                         "USER_CAPTURE_MANUAL_REFRESH_EXACT_SOURCE_CHANGED")
                    if index == 1:
                        caller_raw = raw
                need(str(node.Script).encode("utf-8") == caller_raw,
                     "USER_CAPTURE_MANUAL_REFRESH_ACTUAL_SCRIPT_CHANGED")
                # The public method only sets the dirty/force execution hint.
                # No Run, RequestRun, model edit, HTTP, Owner or Store call.
                mark_modified(True)
                record["refresh_count"] += 1
                record["last_error"] = None
            except Exception as error:
                record["last_error"] = str(error)
            finally:
                for stream in reversed(streams):
                    stream.close()
        def closed():
            with state.lock:
                workspace.EvaluationStarted -= refresh
                workspace.NodesCleared -= closed
                workspace.Disposed -= closed
                if state.manual_refresh.get(key) is record:
                    state.manual_refresh.pop(key)
        record["handler"], record["close_handler"] = refresh, closed
        workspace.EvaluationStarted += refresh
        workspace.NodesCleared += closed
        workspace.Disposed += closed
        state.manual_refresh[key] = record
        return {"installed": True, "duplicate_handler_added": False, "Run_called": False}



def _product_original_live_nonce(execution_context, output_directory, *, for_settlement):
    """Resolve only this product's same-interpreter original held invocation."""
    candidates = []
    for row in _product_invocation_records(Path(output_directory)):
        nonce = row['record']['identity']['nonce']
        claim = _bridge_claim(nonce, execution_context, for_settlement=for_settlement)
        if claim is not None:
            candidates.append(nonce)
    need(len(candidates) <= 1, 'USER_CAPTURE_AMBIGUOUS_ORIGINAL_PRODUCT_INVOCATION')
    return candidates[0] if candidates else None
