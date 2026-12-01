"""Pinned Manual read-only entry for existing selected-wall owner results.

No engineering material reader, capture/execute/freeze command or direct Store.
An absent local API uses the original protected start entry and sole supervisor.
The executed R5 Host/typed C# helper is reused unchanged.
"""
import hashlib
import os
from pathlib import Path
import stat
import sys
import types

RUNTIME = ".bounded/mas_product_integrated_closure_r1/product_runtime_r1"
HERE = '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/dynamo/material_library_client_r5/'
MATERIAL_ENTRY = {"relative_path": RUNTIME + "/dynamo/material_binding_capture_r5/bootstrap.py", "bytes": 14124,
    "sha256": "9d6584b55787488cb490db297539cd626e81d9a764f0fca40d67e25bfc6072e2"}
CODE_PINS = {'contracts': {'relative_path': '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/dynamo/material_library_client_r1/contracts.py', 'bytes': 19106, 'sha256': '831f0a7e897e132197e23e0a57182ba24eb2462e0e1addd9f35179022d15ab34'}, 'installation_instance': {'relative_path': '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/standalone_r1/installation_instance.py', 'bytes': 39665, 'sha256': '972079bf29300f694acbf96eb009ab6f0e19885846566495ea6c15f9f4b0d91b'}, 'installed_release_artifact': {'relative_path': '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/standalone_runtime_r1/installed_release_artifact.py', 'bytes': 8011, 'sha256': 'eb0147675f6166832a67eaaf4c7c8cf2701713d75f193498227609440c509773'}, 'process_identity': {'relative_path': '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/standalone_r1/process_identity.py', 'bytes': 31509, 'sha256': '2cb7c83e586b49f142b1dc4e77dccdb6d63bc9d86ad29fac96f4db7d43c16dac'}, 'project_clients': {'relative_path': '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/standalone_r1/project_clients.py', 'bytes': 48250, 'sha256': 'cf885afefcd8344d121b86f5a094fd20555ea82f7534cc255d42ddf517581a66'}, 'standalone_core': {'relative_path': '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/standalone_r1/standalone_core.py', 'bytes': 96796, 'sha256': 'aeab90e599cd97e2bccbfb9465f7131c2eb9c8284fec2b189d2b1d9dd9b925e5'}, 'runtime_environment': {'relative_path': '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/standalone_runtime_r1/runtime_environment.py', 'bytes': 23914, 'sha256': '9f97f04119ad5f84a40ff733a8c30a61235ef5f8c7d0722ea7fdd7ab1d3629c2'}, 'store_continuity': {'relative_path': '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/standalone_r1/store_continuity.py', 'bytes': 25074, 'sha256': 'ea3e079538279a9414af50aa753ad45c6247e810918e7ba38da65e76b1c8e598'}, 'runtime_state': {'relative_path': '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/standalone_r1/runtime_state.py', 'bytes': 9761, 'sha256': '623fdfe8a157bf1830a3aea1db3d83ef841b3195acfe9ba026a688e3d0e99f56'}, 'project_client_connection': {'relative_path': '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/standalone_r1/project_client_connection.py', 'bytes': 35367, 'sha256': 'ab569b8b5c764c7b2206642bc0143d0ac8abd7a5ba1e6bf6a0b45416dcbb92da'}, 'project_lifecycle': {'relative_path': '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/dynamo/material_library_client_r5/project_lifecycle.py', 'bytes': 23626, 'sha256': '164d088b5d948ab16bf31f1c86ed5d5c2dc5d5e085979e32fc7ed772869b5661'}, 'ui': {'relative_path': '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/dynamo/material_library_client_r5/ui.py', 'bytes': 14693, 'sha256': 'f34cefc3f9f09d9040b8bdbc6c573de396009cf4038b521ba9d52f488053d1fd'}, 'host_adapter': {'relative_path': '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/dynamo/material_library_client_r1/host_adapter.py', 'bytes': 8012, 'sha256': '6022a775c43779e6dc70b893c0679765bceb96b948c04539972f8279a6360ac9'}, 'thickness_projection': {'relative_path': '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/dynamo/material_library_client_r2/applicability_projection.py', 'bytes': 10759, 'sha256': '39c133554db6c5e63e273a2f5bfa4f133eb4e7b49d130ae58df6615d186f1aa6'}, 'applicability_projection': {'relative_path': '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/dynamo/material_library_client_r4/applicability_projection.py', 'bytes': 13689, 'sha256': '18eceadf8a4967d835a203cd9456560f1a57e3b08578bd3ee2d7ddad5e737743'}, 'bridge_client': {'relative_path': '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/dynamo/material_library_client_r2/bridge_client.py', 'bytes': 22556, 'sha256': 'bddc393bc88eee2c7208a5966a5acbf21b0527d918e80471a0033a85eb1d0afa'}, 'feedback': {'relative_path': '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/dynamo/material_library_client_r4/feedback.py', 'bytes': 4153, 'sha256': 'b48d09f28d97bb803ad8b015bba2ee7d2ed520b3e69424c07b957269d00df2fc'}}
FEEDBACK_PINS = {'component_colour': {'relative_path': '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/mas/component_heatmap.py', 'bytes': 8344, 'sha256': '6f22096e678d647c0f9745df13425ccc545192610818fafbfc25bf7544eb3c57'}, 'contracts': {'relative_path': '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/dynamo/material_library_client_r4/feedback_contracts.py', 'bytes': 19272, 'sha256': '0ebcf45a7d194db6fc6d70ded49001ec87054130e2e17a9126c4de2a3740f39d'}, 'renderer': {'relative_path': '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/dynamo/current_design_feedback_r1/renderer.py', 'bytes': 7719, 'sha256': "1f3dde6bb61024169d00d73521edcdefbd9a0df0a81aed7c3ddd16a08cb22e9f"}, 'projection': {'relative_path': '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/mas/new_model_display_r1/projection.py', 'bytes': 12162, 'sha256': '53c9d21b7377b087c2403b7dc24d40c2995d30637ece699c3d5aa0f875fad1a9'}, 'thickness': {'relative_path': '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/mas/thickness_applicability.py', 'bytes': 11715, 'sha256': "cabe0de6d83c4dfe1f364a23ba6d53d8e221cb35dec3deb1da0b98769a88da52"}, 'dimension': {'relative_path': '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/mas/material_dimension_identity_r1.py', 'bytes': 19004, 'sha256': "242ed5e628b432ac82f97482ce61adcc113b800d182f3cdf7ddfce62b141320f"}, 'range_builder': {'relative_path': '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/mas/env_candidate_ranges_r1/builder.py', 'bytes': 41421, 'sha256': "b15d53187740cf656d3d5e840eedfa3f28cfee2bab8fb9068194fa11ae914dc6"}, 'component_ranges': {'relative_path': '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/mas/component_display_ranges.py', 'bytes': 7229, 'sha256': "736d997fde97a5c2a634a7bdd5c3e868f865b12baa4c8a18672c1a6f08d04b8c"}}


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


CURRENT_SELECTOR = RUNTIME + "/mas/project_demo_context_r1/root_binding/current_context_expected_binding.json"
SHARED_BUILD_PIN = {'relative_path': '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/standalone_runtime_r1/normal_entry_pool_bridge_r1.py', 'bytes': 95141, 'sha256': 'b658adaaad087bb9c926cb8d19fcea9b22b6eb646d28de9b0e331c00c61c0099'}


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


def _retain_client_bootstrap_sources(session, material_module, material_raw):
    context = session.build_context
    loaded = getattr(session.guard, "loaded_bootstrap", None)
    need(type(loaded) is types.ModuleType, "CLIENT_ACTUAL_LOADED_BOOTSTRAP_REQUIRED")
    context.require_selected_ref(session.guard.source_ref)
    for attribute in ("caller_ref", "graph_ref"):
        reference = getattr(session.guard, attribute, None)
        need(type(reference) is dict, "CLIENT_ACTUAL_CALLER_AND_GRAPH_REFS_REQUIRED")
        context.require_selected_ref(reference)
        session.reader.read(reference)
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
        need(Path(os.path.abspath(__file__)).relative_to(self.root).as_posix() == HERE + "bootstrap.py", "CLIENT_ORIGINAL_SOURCE_PATH_REQUIRED")
        self.guard, self.material_stream, self.material_session, self.read_bridge = source_guard, None, None, None
        self.build_context = None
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
            exec(compile(raw, str(path), "exec", dont_inherit=True), module.__dict__)
            self.material_session = module.SourceSession(guard)
            self.reader = self.material_session.reader
            self.reader.read(MATERIAL_ENTRY)
            self.reader.read(source_guard.source_ref)
            self.build_context = _ClientBuildContext(self)
            _retain_client_bootstrap_sources(self, module, raw)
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
            self.reader = self.modules["project_lifecycle"].installed_artifact_reader(self)
            self.material_session.reader = self.reader
            self.replay()
        except BaseException:
            self.close()
            raise

    def replay(self):
        self.guard()
        self.material_session.replay()
        need(self.entry_native == self.material_session.inputs_module._native(self.guard.source_fd), "CLIENT_GRAPH_NATIVE_HANDLE_CHANGED")
        self.build_context.replay()

    def source_refs(self):
        original = self.material_session
        # Includes the old implementation/helper pins without reading its old
        # two-release owner_content DATA. This is Source reuse, not fallback.
        return self.modules["contracts"].unique_pins([self.guard.source_ref, MATERIAL_ENTRY,
            dict(self.build_context.witnesses["original_inputs"]["source_ref"]),
            *CODE_PINS.values(), *FEEDBACK_PINS.values(),
            self.build_context.selector_ref, *[row[0] for row in original.reader.held.values()]])

    def output_directory(self):
        path = Path(__file__).parent / "outputs"
        path.mkdir(exist_ok=True)
        for part in (path, *path.parents):
            state = part.lstat()
            need(not part.is_symlink() and not getattr(state, "st_file_attributes", 0) & 0x400, "CLIENT_OUTPUT_DIRECTORY_REPARSE_REFUSED")
        return path

    def close(self):
        failure = None
        # No R2 stdio bridge exists. Release both retained Source owners even
        # when an inner close reports an error, then report that actual error.
        for name in ("build_context", "material_session", "material_stream"):
            resource = getattr(self, name, None)
            if resource is not None:
                try:
                    resource.close()
                except Exception as error:
                    if failure is None:
                        failure = error
                finally:
                    setattr(self, name, None)
        if failure is not None:
            raise ValueError("CLIENT_READ_ONLY_SOURCE_CLOSE_INCOMPLETE:" + str(failure))


INVOCATION_NODE_ID = '1a68b58dfc3f44ee926b1d6ed56a784c'

# This source fragment is embedded in the new R4 bootstrap only.
def _invocation_claim(source_guard, invocation):
    import math
    import threading
    need(type(invocation) is dict and set(invocation) == {'graph_relative', 'node_id', 'nonce'}, 'CLIENT_EXPLICIT_INVOCATION_STAMP_REQUIRED')
    need(invocation['node_id'] == INVOCATION_NODE_ID, 'CLIENT_EXACT_INVOCATION_NODE_REQUIRED')
    nonce = invocation['nonce']
    need(type(nonce) in (int, float) and (type(nonce) is int or math.isfinite(nonce))
         and nonce >= 0 and int(nonce) == nonce, 'CLIENT_INVOCATION_NONCE_NONNEGATIVE_INTEGER_REQUIRED')
    nonce = int(nonce)
    graphs = (RUNTIME + '/dynamo/material_library_client_r5/MAS_Selected_Wall_Result_Client_R5_UNVALIDATED.dyn',)
    need(invocation['graph_relative'] in graphs, 'CLIENT_EXACT_INVOCATION_GRAPH_REQUIRED')
    source_guard()
    reference = source_guard.source_ref
    entry_scope = ('existing-owner-result-read-only-r5', invocation['node_id'],
                   os.path.normcase(str(Path(os.path.abspath(__file__)).parents[5])), invocation['graph_relative'])
    scope = (*entry_scope, reference['relative_path'], reference['bytes'], reference['sha256'])
    name = '_mas_native_result_client_invocations_r5'
    registry = sys.modules.get(name)
    if registry is None:
        candidate = types.ModuleType(name)
        candidate.schema, candidate.lock, candidate.scopes = 'mas-read-client-invocation-memory/0.1', threading.RLock(), {}
        registry = sys.modules.setdefault(name, candidate)
    need(type(registry) is types.ModuleType and getattr(registry, 'schema', None) == 'mas-read-client-invocation-memory/0.1'
         and type(getattr(registry, 'scopes', None)) is dict, 'CLIENT_INVOCATION_REGISTRY_CONFLICT')
    with registry.lock:
        # Changing a bootstrap or selected build cannot make an old nonce unused.
        # Preserve the original record; this lookup performs no Owner/HTTP read.
        related = [record for key, record in registry.scopes.items()
                   if type(key) is tuple and len(key) == 7 and key[:4] == entry_scope]
        for record in related:
            need(type(record) is dict and type(record.get('running')) is bool
                 and (record.get('last_nonce') is None or type(record['last_nonce']) is int),
                 'CLIENT_INVOCATION_REGISTRY_RECORD_CONFLICT')
        running = [record for record in related if record['running']]
        consumed = [record for record in related if record['last_nonce'] is not None and nonce <= record['last_nonce']]
        need(len(running) <= 1, 'CLIENT_INVOCATION_HISTORY_CONFLICT')
        if consumed:
            latest = max(record['last_nonce'] for record in consumed)
            need(sum(record['last_nonce'] == latest for record in consumed) == 1,
                 'CLIENT_INVOCATION_HISTORY_CONFLICT')
        prior = running[0] if running else max(consumed, key=lambda row: row['last_nonce']) if consumed else None
        if prior is not None:
            prior['entry_calls'] += 1
            prior['duplicate_evaluations_suppressed'] += 1
            return registry, prior, nonce, 'running' if running else 'closed' if nonce == prior['last_nonce'] else 'retired'
        record = registry.scopes.setdefault(scope, {'running': False, 'last_nonce': None, 'result': None,
            'entry_calls': 0, 'ui_entry_calls': 0, 'duplicate_evaluations_suppressed': 0,
            'settled_invocations': 0, 'closed_client_invocations': 0,
            'entry_identity': {'role': 'existing-owner-result-read-only-r5', 'node_id': invocation['node_id'],
                'graph_relative': invocation['graph_relative'], 'bootstrap_ref': dict(reference)}})
        record['entry_calls'] += 1
        record['running'] = True
        record['active_nonce'] = nonce
        return registry, record, nonce, 'claimed'


def _invocation_trace(record, nonce, *, replayed=False):
    return {'schema_version': 'mas-read-client-invocation-memory/0.1', 'nonce': nonce,
        'entry_identity': record['entry_identity'],
        'entry_calls': record['entry_calls'], 'ui_entry_calls': record['ui_entry_calls'],
        'settled_invocations': record['settled_invocations'], 'closed_client_invocations': record['closed_client_invocations'],
        'duplicate_evaluations_suppressed': record['duplicate_evaluations_suppressed'],
        'running_lease_released': record['running'] is False,
        'replayed_completed_invocation': replayed,
        'new_UI_invocation': not replayed,
        'fresh_native_or_Owner_read': False if replayed else None,
        'nonce_is_authorization': False, 'Source_only_lifecycle_not_Dynamo_Run_counter': True}


def _cached_invocation_output(record, nonce, build_provenance):
    previous = record['result']
    need(previous is not None, 'CLIENT_COMPLETED_INVOCATION_RESULT_REQUIRED')
    original = record.get('result_build_provenance')
    identity = record.get('result_build_identity')
    if (type(identity) is not dict or identity != build_provenance['build_identity']
            or type(original) is not dict or original.get('build_identity') != identity):
        return [[], 'Historical completed invocation | current preview cleared; no Owner read repeated.',
                {'status': 'HISTORICAL_COMPLETED_INVOCATION_NOT_CURRENT_BUILD',
                 'reason': 'CLIENT_CACHED_BUILD_CHANGED_OR_NOT_HELD', 'clear_previous_heatmap': True,
                 'original_client_selected_build': original, 'current_client_selected_build': build_provenance,
                 'original_build_provenance': 'unknown' if original is None else 'retained_original',
                 'Host_called': False, 'HTTP_requests': 0, 'automatic_retry': False,
                 'client_invocation': _invocation_trace(record, nonce, replayed=True)}]
    return [previous[0], previous[1], {**previous[2], 'client_selected_build': original,
            'client_invocation': _invocation_trace(record, nonce, replayed=True)}]


def in_dynamo(*, enabled=False, source_guard=None, invocation=None):
    if enabled is not True:
        return [[], 'NOT_STARTED | Manual / enable explicitly', {'status': 'NOT_STARTED', 'Host_called': False}]
    session, client_result, rendered, token, build_provenance = None, None, None, None, None
    try:
        registry, record, nonce, phase = _invocation_claim(source_guard, invocation)
        if phase in ('running', 'retired'):
            return [[], 'NOT_STARTED | This invocation has already been used.', {'status': 'NOT_STARTED',
                'reason': 'CLIENT_INVOCATION_ALREADY_RUNNING' if phase == 'running' else 'CLIENT_INVOCATION_NONCE_RETIRED',
                'Host_called': False, 'HTTP_requests': 0, 'client_invocation': _invocation_trace(record, nonce, replayed=True)}]
        if phase == 'closed':
            with registry.lock:
                previous = record['result']
            # Revalidate all held Source dependencies without a native/Owner
            # read. No closed Source handle is retained by the invocation cache.
            session = SourceSession(source_guard)
            session.replay()
            build_provenance = session.build_context.provenance()
            session.close()
            session = None
            return _cached_invocation_output(record, nonce, build_provenance)
        token = registry, record, nonce
        session = SourceSession(source_guard)
        build_provenance = session.build_context.provenance()
        with registry.lock:
            record['ui_entry_calls'] += 1
        client_result = session.modules['ui'].open_client(session)
        session.replay()
        if client_result['results']:
            rendered = session.modules['feedback'].render_results(client_result['results'], modules=session.feedback_modules)
            session.replay()
            rendered[2]['client_operation'] = {key: value for key, value in client_result.items() if key != 'results'}
        else:
            rendered = [[], 'Client closed | no current numeric preview requested', client_result]
        session.close()
        session = None
    except Exception as error:
        import traceback
        rendered = [[], 'Selected-wall client unavailable: ' + str(error), {'status': 'unavailable', 'reason': str(error),
            'traceback': traceback.format_exc(), 'clear_previous_heatmap': True,
            'last_failed_effects': getattr(error, 'effects', None), 'client_operation_before_failure': client_result,
            'qualification_not_inferred_from_UID_automation': True}]
    finally:
        if session is not None:
            try:
                session.close()
            except Exception:
                pass
        if token is not None:
            registry, record, nonce = token
            with registry.lock:
                record['running'] = False
                record.pop('active_nonce', None)
                record['settled_invocations'] += 1
                if client_result is not None and client_result.get('status') == 'client_closed':
                    record['closed_client_invocations'] += 1
                record['last_nonce'] = nonce
                record['result'] = rendered
                import copy
                record['result_build_provenance'] = copy.deepcopy(build_provenance)
                record['result_build_identity'] = None if build_provenance is None else copy.deepcopy(build_provenance['build_identity'])
                if rendered is not None:
                    rendered[2] = {**rendered[2], 'client_invocation': _invocation_trace(record, nonce)}
    if rendered is not None and build_provenance is not None:
        rendered[2]['client_selected_build'] = build_provenance
    return rendered
