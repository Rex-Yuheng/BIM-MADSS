"""Fixed SourceC static verifier selection; integrity never grants admission.

This new family does not import the frozen legacy selector/common/review family.
The caller's genuine loader authenticates these MAS Sources/runtime first.
Only local exact copied Root Sources and owner DATA are opened here.
"""
from __future__ import annotations

import ast
import ctypes as ct
import ctypes.wintypes as wt
import dataclasses
import hashlib
from importlib.machinery import ModuleSpec, SourceFileLoader, NamespaceLoader
from importlib._bootstrap_external import _NamespacePath
import ntpath
from pathlib import Path
import struct
import sys
from types import CodeType, FunctionType, MappingProxyType, ModuleType

FAMILY_ID = "mas-local-root-source-c-static/0.1-source-proposed"
SEMANTIC_COMMIT = "b136c5f6b1fd21e32e294f9e8c39506a53024ba5"
SEMANTIC_TREE = "56ec5b81417730116c3d693fc6145b517a3cc1a0"
SCHEMA_PATH = "docs/framework/formal_static_material_release_v1_0.schema.json"
ENVELOPE_SCHEMA_PATH = "docs/framework/construction_mode_release_envelope_v1_1.schema.json"
SOURCE_PINS = (
    ("docs/framework/verify_formal_static_material_release.py", 47328,
     "80eaa661110f89958841e0adbd178f99666b05d0d9b94a2acc4f0304f19629c2"),
    ("docs/framework/control_state/canonical.py", 1846,
     "b4b9efc13246bcd12b61334c6c264d7f3516867af52541fc10f4b9ea11e4de0d"),
    ("docs/framework/control_state/__init__.py", 218,
     "05e9eefca374e7753ee6ea84bdc6e2959bfb03843a596315aa16f7672cce40a2"),
)
SCHEMA_PINS = (
    (SCHEMA_PATH, 110798, "2efd0268d308bfd222884cf98d773a7ab3b4fcb6652290953cdeab4e9ac316f2"),
    (ENVELOPE_SCHEMA_PATH, 282, "40fdc4e2378e044116f5304a550d684b4925225bf2ae2d45a5d57474aaf57a48"),
)
OWNER_PINS = (
    ("owner_handoff/ROOT_SEVEN_STATIC_SOURCE_FAMILY_AND_INDEPENDENT_EXPECTATIONS_HANDOFF_R1.json",
     6763, "9fd340da8b336c1919208235d12b50b9d97c1046bb191e27130281c8b25c63ff"),
    ("owner_handoff/ROOT_SEVEN_STATIC_INDEPENDENT_EXPECTED_CONTEXT_DATA_R1.json",
     2242, "f2be638fa6e09c5002c670d2482d3616fa8070a2f5fa13d18d2078eb85ff5716"),
)
MODULE_SOURCE_PATHS = (
    ("verifier", "docs.framework.verify_formal_static_material_release", SOURCE_PINS[0][0]),
    ("canonical", "docs.framework.control_state.canonical", SOURCE_PINS[1][0]),
    ("control_state", "docs.framework.control_state", SOURCE_PINS[2][0]),
)
EXPECTED_FIELDS = ("issuer", "registration", "nonrevocation", "catalogue",
    "source_payloads", "producer_commit", "custody_commit", "registry_id",
    "registry_sequence", "as_of_state_id")
LOCAL_MUTABLE_STATE_NAMES = ("_HOLDS", "_SELECTIONS", "_EXPECTATIONS", "_FAILURES")
_HOLDS, _SELECTIONS, _EXPECTATIONS, _FAILURES = {}, {}, {}, {}


class SourceCStaticRefusal(ValueError):
    def __init__(self, code):
        self.code = code
        super().__init__("source_c_static:" + code)


class SourceCStaticUnavailable(RuntimeError):
    def __init__(self, code):
        self.code = code
        super().__init__(code)


def require(condition, code):
    if not condition:
        raise SourceCStaticRefusal(code)


def _exception(value):
    return any(base is BaseException for base in
               type.__getattribute__(type(value), "__mro__"))


def _keep(state, error):
    require(_exception(error), "ORIGINAL_EXCEPTION_REQUIRED")
    if state["first"] is None:
        state["first"] = error
    elif error is not state["first"] and all(error is not old for old in state["secondary"]):
        state["secondary"].append(error)


def source_c_failure_custody(original_error):
    require(_exception(original_error), "ORIGINAL_EXCEPTION_REQUIRED")
    row = _FAILURES.get(id(original_error))
    if row is None or row[0] is not original_error:
        return None
    return {"first": row[0], "secondary": row[1]}


def _closed(value, keys, code):
    require(type(value) in (dict, MappingProxyType), code)
    require(all(type(key) is str for key in value), code)
    require(set(value) == set(keys), code)


def _path(value):
    require(type(value) is str and bool(value) and ntpath.isabs(value),
            "LOCAL_ABSOLUTE_PATH_REQUIRED")
    return ntpath.normcase(ntpath.normpath(value.replace("/", "\\")))


def _extended(path):
    return "\\\\?\\" + path.replace("/", "\\")


def _raw_pin(raw, row):
    require(type(raw) is bytes and len(raw) == row[1] and
            hashlib.sha256(raw).hexdigest() == row[2], "EXACT_SELECTED_RAW_PIN_REQUIRED")


class _Native:
    def __init__(self):
        self.dll, self.api, self.closed, self.close_returned = None, {}, False, False
        self.dll = ct.WinDLL("kernel32.dll", use_last_error=True, winmode=0x00000800)
        free = self.dll.FreeLibrary
        free.argtypes, free.restype = (wt.HMODULE,), wt.BOOL
        self.api["FreeLibrary"] = free
        try:
            class FileId128(ct.Structure):
                _fields_ = [("Identifier", ct.c_ubyte * 16)]
            class FileIdInfo(ct.Structure):
                _fields_ = [("VolumeSerialNumber", ct.c_ulonglong), ("FileId", FileId128)]
            class HandleInfo(ct.Structure):
                _fields_ = [("attributes", wt.DWORD), ("creation", wt.FILETIME),
                    ("access", wt.FILETIME), ("write", wt.FILETIME),
                    ("volume", wt.DWORD), ("size_high", wt.DWORD), ("size_low", wt.DWORD),
                    ("links", wt.DWORD), ("index_high", wt.DWORD), ("index_low", wt.DWORD)]
            self.FileIdInfo, self.HandleInfo = FileIdInfo, HandleInfo
            table = (
                ("CreateFileW", (wt.LPCWSTR, wt.DWORD, wt.DWORD, wt.LPVOID,
                    wt.DWORD, wt.DWORD, wt.HANDLE), wt.HANDLE),
                ("GetFileInformationByHandle", (wt.HANDLE, ct.POINTER(HandleInfo)), wt.BOOL),
                ("GetFileInformationByHandleEx", (wt.HANDLE, ct.c_int, wt.LPVOID, wt.DWORD), wt.BOOL),
                ("GetFinalPathNameByHandleW", (wt.HANDLE, wt.LPWSTR, wt.DWORD, wt.DWORD), wt.DWORD),
                ("GetFileType", (wt.HANDLE,), wt.DWORD),
                ("SetFilePointerEx", (wt.HANDLE, ct.c_longlong, ct.POINTER(ct.c_longlong), wt.DWORD), wt.BOOL),
                ("ReadFile", (wt.HANDLE, wt.LPVOID, wt.DWORD, ct.POINTER(wt.DWORD), wt.LPVOID), wt.BOOL),
                ("CloseHandle", (wt.HANDLE,), wt.BOOL),
                ("GetModuleFileNameW", (wt.HMODULE, wt.LPWSTR, wt.DWORD), wt.DWORD),
            )
            for name, arguments, returned in table:
                fn = getattr(self.dll, name)
                fn.argtypes, fn.restype = arguments, returned
                self.api[name] = fn
            buffer = ct.create_unicode_buffer(32768)
            count = self.api["GetModuleFileNameW"](self.dll._handle, buffer, len(buffer))
            if not count:
                raise ct.WinError(ct.get_last_error())
            require(count < len(buffer), "NATIVE_ORIGIN_TRUNCATED")
            self.origin = buffer.value
        except BaseException as first:
            try:
                self.close()
            except BaseException as secondary:
                _FAILURES[id(first)] = (first, (secondary,))
            raise

    def close(self):
        require(not self.closed, "NATIVE_CLOSE_ONCE")
        self.closed = True
        if not self.api["FreeLibrary"](self.dll._handle):
            raise ct.WinError(ct.get_last_error())
        self.close_returned = True

    def observe(self, row):
        require(not row["close_attempted"], "ORIGINAL_HANDLE_ALREADY_CLOSED")
        info, identity = self.HandleInfo(), self.FileIdInfo()
        api, handle = self.api, row["handle"]
        if not api["GetFileInformationByHandle"](handle, ct.byref(info)):
            raise ct.WinError(ct.get_last_error())
        if not api["GetFileInformationByHandleEx"](handle, 18, ct.byref(identity), ct.sizeof(identity)):
            raise ct.WinError(ct.get_last_error())
        require(api["GetFileType"](handle) == 1, "DISK_HANDLE_REQUIRED")
        needed = api["GetFinalPathNameByHandleW"](handle, None, 0, 0)
        if not needed:
            raise ct.WinError(ct.get_last_error())
        buffer = ct.create_unicode_buffer(needed + 1)
        got = api["GetFinalPathNameByHandleW"](handle, buffer, len(buffer), 0)
        if not got:
            raise ct.WinError(ct.get_last_error())
        require(got < len(buffer), "FINAL_DOS_PATH_TRUNCATED")
        require(buffer.value == _extended(row["path"]), "ORIGINAL_FINAL_DOS_PATH_REQUIRED")
        attributes = int(info.attributes)
        require(not (attributes & 0x400) and bool(attributes & 0x10) is row["directory"],
                "ORIGINAL_NONREPARSE_TYPE_REQUIRED")
        if not row["directory"]:
            require(info.links == 1 and ((info.size_high << 32) | info.size_low) == row["pin"][1],
                    "ORIGINAL_SOURCE1_SIZE_REQUIRED")
        return (int(identity.VolumeSerialNumber), bytes(identity.FileId.Identifier).hex(),
            attributes, int(info.links), (info.size_high << 32) | info.size_low,
            (int(info.creation.dwHighDateTime), int(info.creation.dwLowDateTime)),
            (int(info.write.dwHighDateTime), int(info.write.dwLowDateTime)), buffer.value)

    def open(self, state, path, directory=False, pin=None):
        handle = self.api["CreateFileW"](_extended(path), 0x80 if directory else 0x80000000,
            1, None, 3, 0x02200000 if directory else 0x00200000, None)
        if handle == ct.c_void_p(-1).value or handle is None:
            raise ct.WinError(ct.get_last_error())
        row = {"path": path, "directory": directory, "pin": pin, "handle": handle,
            "before": None, "raw": None, "EOF_count": 0, "close_attempted": False,
            "close_returned": False}
        state["rows"].append(row)  # Immediate original handle retention.
        row["before"] = self.observe(row)
        return row

    def read(self, row):
        before = self.observe(row)
        offset = ct.c_longlong()
        if not self.api["SetFilePointerEx"](row["handle"], 0, ct.byref(offset), 0):
            raise ct.WinError(ct.get_last_error())
        require(offset.value == 0, "ORIGINAL_HANDLE_REWIND_REQUIRED")
        chunks, remaining = [], row["pin"][1]
        while remaining:
            requested = min(65536, remaining)
            buffer, count = ct.create_string_buffer(requested), wt.DWORD()
            if not self.api["ReadFile"](row["handle"], buffer, requested, ct.byref(count), None):
                raise ct.WinError(ct.get_last_error())
            require(0 < count.value <= requested, "ORIGINAL_PREMATURE_EOF")
            chunks.append(buffer.raw[:count.value])
            remaining -= count.value
        extra, count = ct.create_string_buffer(1), wt.DWORD()
        if not self.api["ReadFile"](row["handle"], extra, 1, ct.byref(count), None):
            raise ct.WinError(ct.get_last_error())
        require(count.value == 0, "ORIGINAL_TRUE_EOF_REQUIRED")
        raw = b"".join(chunks)
        _raw_pin(raw, row["pin"])
        require(self.observe(row) == before == row["before"], "ORIGINAL_PHYSICAL_DRIFT")
        if row["raw"] is not None:
            require(raw == row["raw"], "ORIGINAL_RAW_REPLAY_DRIFT")
        row["EOF_count"] += 1
        return raw


def _hold_state(value):
    require(type(value) is LocalSourceCFamilyFiles, "ORIGINAL_LOCAL_FILES_REQUIRED")
    row = _HOLDS.get(id(value))
    require(row is not None and row["object"] is value and not row["closed"],
            "REGISTERED_ORIGINAL_LOCAL_FILES_REQUIRED")
    return row


class LocalSourceCFamilyFiles:
    __slots__ = ("__weakref__",)

    def __init__(self):
        raise SourceCStaticUnavailable("USE_FIXED_LOCAL_SOURCE_C_HOLD_FACTORY")

    def raw(self, relative):
        state = _hold_state(self)
        require(type(relative) is str and relative in state["files"], "FIXED_FAMILY_MEMBER_REQUIRED")
        return state["files"][relative]["raw"]

    def replay(self):
        state = _hold_state(self)
        for row in state["rows"]:
            require(state["native"].observe(row) == row["before"], "ORIGINAL_PHYSICAL_DRIFT")
            if not row["directory"]:
                state["native"].read(row)
        return None

    def close(self, original_first_cause=None):
        state = _hold_state(self)
        if original_first_cause is not None:
            _keep(state, original_first_cause)
        try:
            LocalSourceCFamilyFiles.replay(self)
        except BaseException as error:
            _keep(state, error)
        for row in reversed(state["rows"]):
            if not row["close_attempted"]:
                row["close_attempted"] = True
                try:
                    if not state["native"].api["CloseHandle"](row["handle"]):
                        raise ct.WinError(ct.get_last_error())
                    row["close_returned"] = True
                except BaseException as error:
                    _keep(state, error)
        if state["native"] is not None and not state["native"].closed:
            try:
                state["native"].close()
            except BaseException as error:
                _keep(state, error)
        state["closed"] = True
        result = {"original_first_cause": state["first"],
            "original_secondary_causes": tuple(state["secondary"]),
            "all_file_handles_close_returned": all(row["close_returned"] for row in state["rows"]),
            "native_FreeLibrary_returned": state["native"] is not None and state["native"].close_returned,
            "qualification_created": False}
        if state["first"] is not None:
            old = _FAILURES.get(id(state["first"]))
            extra = [] if old is None or old[0] is not state["first"] else list(old[1])
            for error in state["secondary"]:
                if all(error is not item for item in extra):
                    extra.append(error)
            _FAILURES[id(state["first"])] = (state["first"], tuple(extra))
        return result


def hold_source_c_local_files():
    root = Path(__file__).absolute().parent / "root_source_family_copy_r1"
    if not root.is_dir():
        raise SourceCStaticUnavailable("LOCAL_EXACT_SOURCE_C_FAMILY_NOT_DELIVERED")
    value = object.__new__(LocalSourceCFamilyFiles)
    state = {"object": value, "root": root, "native": None, "rows": [], "files": {},
             "closed": False, "first": None, "secondary": []}
    _HOLDS[id(value)] = state
    try:
        state["native"] = _Native()
        paths = [(pin, root / pin[0]) for pin in SOURCE_PINS + SCHEMA_PINS + OWNER_PINS]
        ancestors = {str(parent) for _, path in paths for parent in path.parents}
        for path in sorted(ancestors, key=lambda item: (len(Path(item).parts), item)):
            state["native"].open(state, path, True)
        for pin, path in paths:
            row = state["native"].open(state, str(path), pin=pin)
            row["raw"] = state["native"].read(row)
            state["files"][pin[0]] = row
        LocalSourceCFamilyFiles.replay(value)
        return value
    except BaseException as first:
        result = LocalSourceCFamilyFiles.close(value, first)
        old = _FAILURES.get(id(first))
        extra = [] if old is None or old[0] is not first else list(old[1])
        for error in result["original_secondary_causes"]:
            if all(error is not item for item in extra):
                extra.append(error)
        _FAILURES[id(first)] = (first, tuple(extra))
        raise


_CODE_FIELDS = ("co_argcount", "co_posonlyargcount", "co_kwonlyargcount", "co_nlocals",
    "co_stacksize", "co_flags", "co_code", "co_names", "co_varnames", "co_freevars",
    "co_cellvars", "co_filename", "co_name", "co_qualname", "co_firstlineno",
    "co_linetable", "co_exceptiontable", "co_lnotab")


def _constant_state(value):
    kind = type(value)
    if value is None or value is Ellipsis or kind in (bool, int, str, bytes):
        return (kind, value)
    if kind is float:
        return (kind, struct.pack(">d", value))
    if kind is complex:
        return (kind, struct.pack(">dd", value.real, value.imag))
    if kind is tuple:
        return (kind, tuple(_constant_state(child) for child in value))
    if kind is frozenset:
        return (kind, frozenset(_constant_state(child) for child in value))
    if kind is CodeType:
        return (kind, _code_state(value))
    raise SourceCStaticRefusal("SOURCE_CONSTANT_TYPE_UNSUPPORTED")


def _code_state(value):
    require(type(value) is CodeType, "ORIGINAL_CODE_TYPE_REQUIRED")
    return (tuple((name, type(getattr(value, name)), getattr(value, name))
                  for name in _CODE_FIELDS),
            tuple(_constant_state(item) for item in value.co_consts))


def reference_state(value, active=None):
    active = set() if active is None else active
    kind = type(value)
    if value is None or kind in (bool, int, str, bytes):
        return (kind, id(value), value)
    require(id(value) not in active, "CYCLIC_RETAINED_INPUT")
    active.add(id(value))
    try:
        if kind in (dict, MappingProxyType):
            require(all(type(key) is str for key in value), "PRIMITIVE_RETAINED_KEYS_REQUIRED")
            return (kind, id(value), tuple((key, reference_state(item, active)) for key, item in value.items()))
        if kind in (tuple, list):
            return (kind, id(value), tuple(reference_state(item, active) for item in value))
        if kind is FunctionType:
            return (kind, id(value), id(value.__code__), _code_state(value.__code__),
                reference_state(value.__defaults__, active), reference_state(value.__kwdefaults__, active),
                tuple((id(cell.cell_contents), type(cell.cell_contents)) for cell in (value.__closure__ or ())))
        if kind is type:
            return (kind, id(value), tuple((key, reference_state(item, active))
                for key, item in vars(value).items() if type(item) is FunctionType))
        if kind is type(Path()):
            return (kind, id(value), str(value))
        # Explicit imported runtime refs stay opaque; bootstrap authenticates
        # actual dependency origin. This reference capture creates no grant.
        return (kind, id(value))
    finally:
        active.remove(id(value))


def _defined_codes(code):
    found = {}
    for item in code.co_consts:
        if type(item) is CodeType:
            found[item.co_qualname] = item
            found.update(_defined_codes(item))
    return found


def _function(value, module, qualname, expected):
    require(type(value) is FunctionType, "ORIGINAL_SOURCE_FUNCTION_REQUIRED")
    require(type(value.__module__) is str and type(value.__qualname__) is str and
            type(value.__name__) is str, "PRIMITIVE_FUNCTION_METADATA_REQUIRED")
    require(value.__globals__ is vars(module) and value.__module__ == vars(module)["__name__"] and
            value.__qualname__ == qualname and value.__defaults__ is None and
            value.__kwdefaults__ is None and _code_state(value.__code__) == _code_state(expected),
            "ORIGINAL_SOURCE_CODE_REQUIRED")


def _expected_ctor(module, node, path):
    cls = vars(module).get("ExpectedContext")
    require(type(cls) is type and type(type.__getattribute__(cls, "__module__")) is str and
            type.__getattribute__(cls, "__module__") == vars(module)["__name__"],
            "ORIGINAL_EXPECTED_CLASS_REQUIRED")
    fields = vars(cls).get("__dataclass_fields__")
    _closed(fields, EXPECTED_FIELDS, "ACTUAL_EXPECTED_TEN_FIELDS_REQUIRED")
    require(tuple(fields) == EXPECTED_FIELDS and
            all(type(item) is dataclasses.Field and type(item.name) is str and item.name == name
                for name, item in fields.items()) and
            all(name not in vars(cls) for name in EXPECTED_FIELDS) and
            "__getattribute__" not in vars(cls) and "__getattr__" not in vars(cls),
            "ORIGINAL_EXPECTED_PLAIN_DATA_ATTRIBUTES_REQUIRED")
    # Fresh reference class is only a mechanical generated-code comparator,
    # never a returned context, fake Scope, authority or module.
    require(len(node.decorator_list) == 1 and
            ast.dump(node.decorator_list[0], include_attributes=False, show_empty=True) ==
            "Call(func=Name(id='dataclass', ctx=Load()), args=[], keywords=[keyword(arg='frozen', value=Constant(value=True))])",
            "ACTUAL_EXPECTED_DATACLASS_SOURCE_REQUIRED")
    require(vars(module).get("dataclass") is dataclasses.dataclass, "GENUINE_DATACLASS_DEPENDENCY_JOIN")
    tree = ast.Module(body=[ast.ImportFrom(module="__future__",
        names=[ast.alias(name="annotations")], level=0), node], type_ignores=[])
    ast.fix_missing_locations(tree)
    namespace = {"__name__": vars(module)["__name__"], "dataclass": dataclasses.dataclass}
    exec(compile(tree, path, "exec", dont_inherit=True), namespace)
    actual, reference = vars(cls).get("__init__"), vars(namespace["ExpectedContext"]).get("__init__")
    require(type(actual) is FunctionType and type(reference) is FunctionType and
            _code_state(actual.__code__) == _code_state(reference.__code__) and
            actual.__defaults__ is reference.__defaults__ is None and
            actual.__kwdefaults__ is reference.__kwdefaults__ is None and
            len(actual.__closure__ or ()) == len(reference.__closure__ or ()) and
            all(a.cell_contents is b.cell_contents for a, b in
                zip(actual.__closure__ or (), reference.__closure__ or ())),
            "ORIGINAL_GENERATED_EXPECTED_CTOR_REQUIRED")


def _module_source(module, name, relative, state):
    require(type(module) is ModuleType, "GENUINE_SOURCE_MODULE_REQUIRED")
    fields = vars(module)
    require(type(fields.get("__name__")) is str and fields["__name__"] == name and
            sys.modules.get(name) is module, "ACTUAL_CANONICAL_MODULE_REQUIRED")
    spec, loader = fields.get("__spec__"), fields.get("__loader__")
    require(type(spec) is ModuleSpec and type(loader) is SourceFileLoader and spec.loader is loader,
            "GENUINE_SOURCE_FILE_SPEC_REQUIRED")
    path = str(state["root"] / relative)
    require(all(type(value) is str for value in
        (spec.name, spec.origin, loader.name, loader.path, fields.get("__file__"))),
        "PRIMITIVE_MODULE_METADATA_REQUIRED")
    require(spec.name == loader.name == name and
            _path(spec.origin) == _path(loader.path) == _path(fields["__file__"]) == _path(path),
            "ORIGINAL_LOCAL_SOURCE_ORIGIN_REQUIRED")
    raw = state["files"][relative]["raw"]
    compiled = compile(raw, spec.origin, "exec", dont_inherit=True, optimize=sys.flags.optimize)
    expected = _defined_codes(compiled)
    body = ast.parse(raw, spec.origin).body
    for node in body:
        if type(node) in (ast.FunctionDef, ast.AsyncFunctionDef):
            _function(fields.get(node.name), module, node.name, expected[node.name])
        elif type(node) is ast.ClassDef:
            cls = fields.get(node.name)
            require(type(cls) is type and type(type.__getattribute__(cls, "__module__")) is str and
                    type.__getattribute__(cls, "__module__") == name and
                    type(type.__getattribute__(cls, "__qualname__")) is str and
                    type.__getattribute__(cls, "__qualname__") == node.name,
                    "ORIGINAL_SOURCE_CLASS_REQUIRED")
            for member in node.body:
                if type(member) in (ast.FunctionDef, ast.AsyncFunctionDef):
                    qualname = node.name + "." + member.name
                    _function(vars(cls).get(member.name), module, qualname, expected[qualname])
            if node.name == "ExpectedContext":
                _expected_ctor(module, node, spec.origin)


def _parents(modules, state):
    root = state["root"]
    for name, relative in (("docs", "docs"), ("docs.framework", "docs/framework")):
        module = sys.modules.get(name)
        require(type(module) is ModuleType, "GENUINE_LOCAL_NAMESPACE_PARENT_REQUIRED")
        own, spec = vars(module), vars(module).get("__spec__")
        require(type(own.get("__name__")) is str and own["__name__"] == name and
                type(spec) is ModuleSpec and type(spec.name) is str and spec.name == name and
                spec.origin is None and type(own.get("__loader__")) is NamespaceLoader and
                spec.loader is own["__loader__"] and
                type(spec.submodule_search_locations) is _NamespacePath and
                own.get("__path__") is spec.submodule_search_locations and
                all(type(path) is str for path in spec.submodule_search_locations) and
                tuple(_path(path) for path in spec.submodule_search_locations) ==
                (_path(str(root / relative)),),
                "GENUINE_FIXED_NAMESPACE_DIRECTORY_REQUIRED")
    require(vars(sys.modules["docs"]).get("framework") is sys.modules["docs.framework"] and
            vars(sys.modules["docs.framework"]).get("control_state") is modules["control_state"] and
            vars(sys.modules["docs.framework"]).get("verify_formal_static_material_release") is modules["verifier"] and
            vars(modules["control_state"]).get("canonical") is modules["canonical"],
            "ORIGINAL_CANONICAL_PARENT_CHILD_REQUIRED")


def _joins(modules, state):
    v, c, package = (modules[key] for key in ("verifier", "canonical", "control_state"))
    for name in ("canonical_json_bytes", "sha256_bytes"):
        require(vars(v).get(name) is vars(c).get(name) and vars(package).get(name) is vars(c).get(name),
                "SOURCE_C_CANONICAL_JOIN")
    require(vars(package).get("file_identity") is vars(c).get("file_identity"), "SOURCE_C_PACKAGE_JOIN")
    path = vars(v).get("SCHEMA_PATH")
    require(type(path) is type(Path()) and _path(str(path)) == _path(str(state["root"] / SCHEMA_PATH)),
            "ACTUAL_VERIFIER_ADJACENT_LOCAL_SCHEMA_REQUIRED")
    _parents(modules, state)


def _namespace_state(module):
    require(all(type(key) is str for key in vars(module)), "PRIMITIVE_MODULE_NAMESPACE_KEYS_REQUIRED")
    return tuple((key, reference_state(value)) for key, value in vars(module).items()
                 if not key.startswith("__"))


def _selection(value):
    require(type(value) is SourceCStaticProfile, "EXACT_SOURCE_C_SELECTION_REQUIRED")
    state = _SELECTIONS.get(id(value))
    require(state is not None and state["object"] is value, "REGISTERED_SOURCE_C_SELECTION_REQUIRED")
    return state


class SourceCStaticProfile:
    __slots__ = ("__weakref__",)

    def __init__(self):
        raise SourceCStaticUnavailable("USE_FIXED_SOURCE_C_SELECTION_FACTORY")

    @property
    def verifier(self):
        return _selection(self)["modules"]["verifier"]

    @property
    def schemas(self):
        return _selection(self)["schemas"]

    def assert_retained(self):
        state = _selection(self)
        files = state["files"]
        LocalSourceCFamilyFiles.replay(files)
        own = _hold_state(files)
        _closed(state["modules"], ("verifier", "canonical", "control_state"), "CLOSED_SOURCE_C_MODULES_REQUIRED")
        _closed(state["source_raws"], tuple(row[0] for row in SOURCE_PINS), "CLOSED_SOURCE_C_RAW_INVENTORY_REQUIRED")
        _closed(state["schemas"], tuple(row[0] for row in SCHEMA_PINS), "CLOSED_SOURCE_C_SCHEMA_INVENTORY_REQUIRED")
        for pin in SOURCE_PINS + SCHEMA_PINS:
            raw = state["source_raws"][pin[0]] if pin in SOURCE_PINS else state["schemas"][pin[0]]
            _raw_pin(raw, pin)
            require(raw is own["files"][pin[0]]["raw"], "ORIGINAL_HELD_RAW_OBJECT_REQUIRED")
        for role, name, relative in MODULE_SOURCE_PATHS:
            _module_source(state["modules"][role], name, relative, own)
        _joins(state["modules"], own)
        require(tuple((role, _namespace_state(state["modules"][role])) for role, _, _ in MODULE_SOURCE_PATHS)
                == state["namespace"], "RETAINED_SOURCE_NAMESPACE_DRIFT")
        return None

    def assert_expected(self, expected):
        SourceCStaticProfile.assert_retained(self)
        cls = vars(_selection(self)["modules"]["verifier"])["ExpectedContext"]
        require(type(expected) is cls, "EXACT_ORIGINAL_EXPECTED_CONTEXT_REQUIRED")
        _closed(object.__getattribute__(expected, "__dict__"), EXPECTED_FIELDS,
                "ORIGINAL_EXPECTED_CLOSED_TEN_DATA_ATTRIBUTES_REQUIRED")
        row = _EXPECTATIONS.get(id(expected))
        require(row is not None and row["object"] is expected and row["selection"] is self,
                "INDEPENDENT_OWNER_CONTEXT_FACTORY_REQUIRED")
        require(tuple((name, reference_state(object.__getattribute__(expected, name)))
                for name in EXPECTED_FIELDS) == row["state"], "ORIGINAL_EXPECTED_REFERENCE_OR_VALUE_DRIFT")
        return None


def select_source_c_static_profile(*, original_local_files, modules, source_raws, schemas):
    own = _hold_state(original_local_files)
    _closed(modules, ("verifier", "canonical", "control_state"), "CLOSED_SOURCE_C_MODULES_REQUIRED")
    _closed(source_raws, tuple(row[0] for row in SOURCE_PINS), "CLOSED_SOURCE_C_RAW_INVENTORY_REQUIRED")
    _closed(schemas, tuple(row[0] for row in SCHEMA_PINS), "CLOSED_SOURCE_C_SCHEMA_INVENTORY_REQUIRED")
    LocalSourceCFamilyFiles.replay(original_local_files)
    for pin in SOURCE_PINS + SCHEMA_PINS:
        raw = source_raws[pin[0]] if pin in SOURCE_PINS else schemas[pin[0]]
        _raw_pin(raw, pin)
        require(raw is own["files"][pin[0]]["raw"], "ORIGINAL_HELD_RAW_OBJECT_REQUIRED")
    for role, name, relative in MODULE_SOURCE_PATHS:
        _module_source(modules[role], name, relative, own)
    _joins(modules, own)
    result = object.__new__(SourceCStaticProfile)
    _SELECTIONS[id(result)] = {"object": result, "files": original_local_files,
        "modules": modules, "source_raws": source_raws, "schemas": schemas,
        "namespace": tuple((role, _namespace_state(modules[role])) for role, _, _ in MODULE_SOURCE_PATHS)}
    SourceCStaticProfile.assert_retained(result)
    return result


def construct_source_c_independent_expected_context(*, selection):
    SourceCStaticProfile.assert_retained(selection)
    state = _selection(selection)
    files = state["files"]
    verifier = state["modules"]["verifier"]
    handoff_raw = LocalSourceCFamilyFiles.raw(files, OWNER_PINS[0][0])
    expected_raw = LocalSourceCFamilyFiles.raw(files, OWNER_PINS[1][0])
    _raw_pin(handoff_raw, OWNER_PINS[0])
    _raw_pin(expected_raw, OWNER_PINS[1])
    # Both exact pins were independently supplied by Root; parsing them alone
    # is only engineering context construction, not authority authentication.
    handoff = verifier.strict_json(handoff_raw)
    require(handoff["semantic_source"] == {"commit": SEMANTIC_COMMIT, "tree": SEMANTIC_TREE} and
            handoff["expected_context"]["bytes"] == OWNER_PINS[1][1] and
            handoff["expected_context"]["sha256"] == OWNER_PINS[1][2],
            "INDEPENDENT_OWNER_HANDOFF_JOIN")
    data = verifier.strict_json(expected_raw)
    _closed(data, EXPECTED_FIELDS, "EXACT_INDEPENDENT_TEN_FIELDS_REQUIRED")
    require(type(data["source_payloads"]) is list and
            all(type(item) is dict for item in data["source_payloads"]),
            "ACTUAL_EXPECTED_SOURCE_PAYLOAD_REF_LIST_REQUIRED")
    data["source_payloads"] = tuple(data["source_payloads"])
    context = verifier.ExpectedContext(**data)
    SourceCStaticProfile.assert_retained(selection)
    _EXPECTATIONS[id(context)] = {"object": context, "selection": selection,
        "raw": expected_raw, "handoff_raw": handoff_raw,
        "state": tuple((name, reference_state(object.__getattribute__(context, name)))
                      for name in EXPECTED_FIELDS)}
    SourceCStaticProfile.assert_expected(selection, context)
    return context


__all__ = ["SourceCStaticRefusal", "SourceCStaticUnavailable", "LocalSourceCFamilyFiles",
    "SourceCStaticProfile", "hold_source_c_local_files", "select_source_c_static_profile",
    "construct_source_c_independent_expected_context", "source_c_failure_custody"]
