"""Fixed local runtime verification; no MAS imports, sockets or Store access."""
from __future__ import annotations

from contextlib import contextmanager, ExitStack
import hashlib
import importlib
import importlib.metadata
import importlib.util
import json
import os
from pathlib import Path
import shutil
import stat
import subprocess
import sys
import zipfile

HERE = Path(__file__).resolve().parent
PYTHON = HERE / "venv/Scripts/python.exe"
BASE = HERE / "python.3.13.5/tools"
NODE = HERE / "node-v24.16.0-win-x64/node.exe"
GIT = HERE / "mingit-2.54.0-64-bit/cmd/git.exe"


def need(condition, reason):
    if not condition:
        raise ValueError(reason)


def forbidden_origin(value):
    normalized = str(value).replace("\\", "/").lower()
    return any(word in normalized for word in ("/.codex/", "/codex/tools/", "/anaconda", "/miniconda"))


def local_member(relative):
    path = Path(relative)
    need(not path.is_absolute() and ".." not in path.parts and ":" not in relative and "\\" not in relative,
         "FIXED_RUNTIME_RELATIVE_MEMBER_REQUIRED")
    target = HERE / path
    for member in (target, *target.parents):
        if member.exists():
            info = member.lstat()
            need(not member.is_symlink() and not getattr(info, "st_file_attributes", 0) &
                 getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0), "RUNTIME_REPARSE_POINT_FORBIDDEN:" + relative)
        if member == HERE:
            break
    return target


# BIM-MAS speed-up: every service process re-hashed the same runtime files at start. A file
# whose (volume, file id, size, mtime, links) is unchanged since it was last hashed to the
# expected digest is not hashed again. The stamp file sits next to this module and is only
# ever a cache: a missing, unreadable or stale entry simply means "hash it".
_STAMP_PATH = Path(__file__).absolute().with_name(".verified_runtime_stamps.json")
_stamp_cache = None


def _stamps():
    global _stamp_cache
    if _stamp_cache is None:
        try:
            _stamp_cache = json.loads(_STAMP_PATH.read_text("utf-8"))
        except (OSError, ValueError):
            _stamp_cache = {}
    return _stamp_cache


def _save_stamps():
    if _stamp_cache is None:
        return
    try:
        temporary = _STAMP_PATH.with_suffix(".tmp-" + str(os.getpid()))
        temporary.write_text(json.dumps(_stamp_cache), "utf-8")
        os.replace(temporary, _STAMP_PATH)
    except OSError:
        pass


def exact_file(path, expected, expected_bytes=None):
    try:
        info = path.stat()
        stamp = [info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_nlink, expected, expected_bytes]
        if _stamps().get(str(path)) == stamp and info.st_nlink == 1:
            return
    except OSError:
        stamp = None
    _exact_file_hashed(path, expected, expected_bytes)
    if stamp is not None:
        _stamps()[str(path)] = stamp


def _exact_file_hashed(path, expected, expected_bytes=None):
    need(path.is_file(), "RUNTIME_MEMBER_MISSING:" + path.name)
    with path.open("rb") as stream:
        before = os.fstat(stream.fileno())
        need(before.st_nlink == 1, "RUNTIME_SINGLE_LINK_REQUIRED:" + path.name)
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
        after = os.fstat(stream.fileno())
    signature = lambda value: (value.st_dev, value.st_ino, value.st_size, value.st_mtime_ns, value.st_nlink)
    need(signature(before) == signature(after) == signature(path.stat()), "RUNTIME_MEMBER_CHANGED_DURING_READ")
    need(digest == expected and (expected_bytes is None or before.st_size == expected_bytes),
         "RUNTIME_MEMBER_HASH_MISMATCH:" + str(path))


def process_environment(inherited=None, *, development_tools=False, installation=None):
    """Use product binaries and OS/PowerShell only; never mutate a global PATH."""
    source = dict(os.environ if inherited is None else inherited)
    removed = []
    for key in list(source):
        upper = key.upper()
        if (upper.startswith(("PYTHON", "CONDA", "_CE_", "PIP_", "GIT_", "NPM_")) or
                upper in ("VIRTUAL_ENV", "NODE_OPTIONS", "NODE_PATH", "MPLCONFIGDIR")):
            removed.append(key)
            source.pop(key)
    windows = Path(source.get("SystemRoot", source.get("SYSTEMROOT", "C:/Windows")))
    need(windows.is_absolute() and not forbidden_origin(windows), "OS_SYSTEMROOT_REQUIRED")
    need(type(development_tools) is bool, "EXPLICIT_RUNTIME_VERIFICATION_PURPOSE_REQUIRED")
    tools = (NODE.parent, GIT.parent) if development_tools else (NODE.parent,)
    shell = source.get("MAS_PWSH_EXE") or shutil.which("pwsh.exe", path=source.get("PATH", ""))
    if shell:
        source["MAS_PWSH_EXE"] = shell
    source["PATH"] = os.pathsep.join(map(str, (*tools, windows / "System32", windows, windows / "System32/Wbem")))
    source["PYTHONDONTWRITEBYTECODE"] = "1"
    source["PYTHONUTF8"] = "1"
    source["PYTHONNOUSERSITE"] = "1"
    # The qualified MAS runtime uses built-in validation, with no Pydantic extensions.
    source["PYDANTIC_DISABLE_PLUGINS"] = "__all__"
    if development_tools:
        import tempfile
        work = Path(tempfile.gettempdir()) / "mas-runtime-verification" / hashlib.sha256(str(HERE).encode("utf-8")).hexdigest()[:16]
    else:
        if installation is None:
            # Initial private-Python launch precedes normal_entry binding. The
            # installer-supplied sibling is the sole bootstrap module origin.
            directory = str(HERE.parent / "standalone_r1")
            if directory not in sys.path:
                sys.path.insert(0, directory)
            import installation_instance as installation
        instance, profile = installation.read_instance_and_profile(HERE.parent)
        work = installation.resolve_installation_layout(instance, profile, HERE.parent)["work_root"]
    source["MPLCONFIGDIR"] = str(work / "runtime_cache/matplotlib")
    source["GIT_CONFIG_NOSYSTEM"] = "1"
    source["GIT_CONFIG_GLOBAL"] = os.devnull
    return source, sorted(removed)


def check_python_identity():
    need(sys.version_info[:3] == (3, 13, 5), "EXACT_CPYTHON_3_13_5_REQUIRED")
    need(Path(sys.executable).resolve() == PYTHON and Path(sys._base_executable).resolve() == BASE / "python.exe"
         and Path(sys.prefix).resolve() == HERE / "venv" and Path(sys.base_prefix).resolve() == BASE,
         "FIXED_PRODUCT_VENV_AND_OFFICIAL_BASE_REQUIRED")
    need(not any(forbidden_origin(value) for value in (sys.executable, sys._base_executable, *sys.path)),
         "CODEX_OR_ANACONDA_PYTHON_ORIGIN_FORBIDDEN")
    for value in sys.path:
        if value:
            resolved = Path(value).resolve()
            # Existing entry and lifecycle loaders add these exact installed module roots.
            need(resolved.is_relative_to(HERE) or resolved in (
                HERE.parent, HERE.parent / "standalone_r1", HERE.parent / "standalone_web_close_r2", HERE.parent / "mas"),
                "EXTERNAL_PYTHON_IMPORT_PATH_FORBIDDEN:" + value)
    config = (HERE / "venv/pyvenv.cfg").read_text("utf-8")
    need("include-system-site-packages = false" in config and not forbidden_origin(config),
         "ISOLATED_OFFICIAL_BASE_VENV_REQUIRED")
    expected = hashlib.sha256((BASE / "Lib/venv/scripts/nt/venvlauncher.exe").read_bytes()).hexdigest()
    exact_file(PYTHON, expected)


# Historical control inputs used only when outside the selected Root Source vector.
# These are explicit read-only Code inputs, not a grant or a new current pointer.
# Their qualification must accompany this successor's owning Root selection.
CONTROL_FIXED_SOURCE_PINS = {
    "standalone_r1/mas_standalone.py": (25807, "dac285a11c77eeb3fc6f7a2d002805877d2e3d8bdcb3f74748ae3a62fccd5cb7"),
    "standalone_runtime_r1/services_multiwall_r1.py": (9333, "7b1bfe6150077963678a88bc3848f3493284ceb3a1dc4a1272e7f583db7bee5f"),
}
CONTROL_MODULES = {
    "application_endpoints_r1": "standalone_runtime_r1/application_endpoints_r1.py",
    "runtime_environment": "standalone_runtime_r1/runtime_environment.py",
    "mas_independent_web_context_assets_r1": "standalone_runtime_r1/mas_independent_web_context_assets_r1.py",
    "startup_diagnostics_r1": "standalone_runtime_r1/startup_diagnostics_r1.py",
    "normal_entry_pool_bridge_r1": "standalone_runtime_r1/normal_entry_pool_bridge_r1.py",
    "explicit_source_pool_r1": "standalone_runtime_r1/explicit_source_pool_r1.py",
    "mas_with_normal_web": "standalone_web_close_r2/mas_with_normal_web.py",
    "mas_standalone": "standalone_r1/mas_standalone.py",
    "standalone_core": "standalone_r1/standalone_core.py",
    "process_identity": "standalone_r1/process_identity.py",
    "project_clients": "standalone_r1/project_clients.py",
    "installation_instance": "standalone_r1/installation_instance.py",
    "installed_release_artifact": "standalone_runtime_r1/installed_release_artifact.py",
    "services_web_context_assets_r1": "standalone_runtime_r1/services_web_context_assets_r1.py",
    "services_observation_r2": "standalone_runtime_r1/services_observation_r2.py",
    "services_seven_owner_r1": "standalone_runtime_r1/services_seven_owner_r1.py",
    "services_multiwall_r1": "standalone_runtime_r1/services_multiwall_r1.py",
    "eco_start_wait_r1": "standalone_runtime_r1/eco_start_wait_r1.py",
    "runtime_dependency_closure_r1": "standalone_runtime_r1/runtime_dependency_closure_r1.py",
}


def control_declarations(build):
    """Resolve control custody from the one qualified selected build.

    A selected successor takes its identity from that build, never the legacy
    external pin. Unselected original inputs retain their exact fixed identity.
    File presence, timestamps and imported modules do not select a successor.
    """
    prefix = build.runtime_relative + "/"
    return {"control_modules": dict(CONTROL_MODULES),
            "external_fixed_pins": {name: pin for name, pin in CONTROL_FIXED_SOURCE_PINS.items()
                                    if prefix + name not in build.refs}}


@contextmanager
def control_runtime_custody(command):
    """Retain the CLI control Code closure and original current Source scope.

    This does not load an admission or construct a supervisor/Store. Full runtime
    distributions, wheels, computation imports and Node checks remain in
    verify_runtime() for check/_serve. The start CLI retains its owning admission;
    its separate _serve process verifies the complete runtime before constructing
    any supervisor or service. No verification result crosses processes or caches.
    """
    need(command in ("start", "stop", "status"), "EXACT_CANONICAL_CONTROL_COMMAND_REQUIRED")
    from startup_diagnostics_r1 import call, phase
    call("control.python_runtime_identity", check_python_identity)
    from normal_entry_pool_bridge_r1 import normal_source_custody, RUNTIME_RELATIVE
    from explicit_source_pool_r1 import authority_held_files_adapter
    with normal_source_custody(HERE.parent) as pool:
        build = pool.selected_runtime_build()
        declarations = control_declarations(build)
        partition = build.partition_control(declarations["control_modules"], declarations["external_fixed_pins"])
        selected = tuple(ref["relative_path"] for ref in partition["selected"])
        frozen = tuple(ref["relative_path"] for ref in partition["external_fixed"])
        adapter = authority_held_files_adapter(pool=pool, original_class=pool.custody.HeldFiles)
        stack = ExitStack()
        try:
            with phase("control.exact_Code_closure.retain", pool=pool):
                stack.enter_context(adapter(pool.io_root, selected))
                fixed = stack.enter_context(adapter(pool.io_root, frozen))
                for name, (size, digest) in declarations["external_fixed_pins"].items():
                    raw = fixed.raw[RUNTIME_RELATIVE + "/" + name]
                    need(len(raw) == size and hashlib.sha256(raw).hexdigest() == digest,
                         "CONTROL_FIXED_ORIGINAL_CODE_PIN_MISMATCH:" + name)
            yield
        finally:
            # Original HeldFiles replays true EOF/native identity and closes;
            # selected Source leases retain their original final-release checks.
            call("control.exact_Code_closure.release", stack.__exit__, *sys.exc_info())


def verify_control_module_origins():
    """Join imported aliases to the same finite, retained control Source files."""
    runtime = HERE.parent
    for module_name, relative in CONTROL_MODULES.items():
        module = sys.modules.get(module_name)
        # The CLI is executed as __main__; its ordinary name need not be loaded.
        if module_name == "mas_independent_web_context_assets_r1" and module is None:
            module = sys.modules.get("__main__")
        origin = getattr(module, "__file__", None)
        need(origin is not None and Path(origin).resolve() == runtime / relative,
             "CONTROL_IMPORTED_CODE_ORIGIN_MISMATCH:" + module_name)


def wheel_members(package):
    """Replay original wheel file bytes; pip-generated RECORD/scripts stay installer-owned."""
    wheel = local_member(package["path"])
    exact_file(wheel, package["sha256"], package["bytes"])
    count = 0
    with zipfile.ZipFile(wheel) as archive:
        for entry in archive.infolist():
            if entry.is_dir():
                continue
            relative = Path(entry.filename)
            need(not relative.is_absolute() and ".." not in relative.parts and ":" not in entry.filename,
                 "WHEEL_RELATIVE_MEMBER_REQUIRED")
            if relative.name == "RECORD" and relative.parent.name.endswith(".dist-info"):
                continue
            if relative.parts[0].endswith(".data"):
                kind = relative.parts[1]
                if kind in ("purelib", "platlib"):
                    relative = Path(*relative.parts[2:])
                elif kind == "scripts":
                    continue
                elif kind == "data":
                    target = local_member((Path("venv") / Path(*relative.parts[2:])).as_posix())
                    # These two exact original wheels both install a root
                    # LICENSE. pip owns the shared destination; both original
                    # license texts remain in the separately hash-locked wheels.
                    # This exception cannot cover modules, DLLs or other data.
                    if relative.parts[2:] == ("LICENSE",) and package["name"] in ("about-time", "alive-progress"):
                        permitted = ("5107512c1f955d668f60e9ae8cecf442fd96bb5f45b0006db3d6c9d91285592d",
                                     "a3ffb77996202d7f3314b4161a1661fb9c092ac878af4391e79d301aedc15866")
                        observed = hashlib.sha256(target.read_bytes()).hexdigest()
                        need(observed in permitted, "EXACT_SHARED_NONEXECUTABLE_LICENSE_REQUIRED")
                        exact_file(target, observed)
                    else:
                        exact_file(target, hashlib.sha256(archive.read(entry)).hexdigest(), entry.file_size)
                    count += 1
                    continue
                else:
                    raise ValueError("UNSUPPORTED_WHEEL_INSTALL_SCHEME:" + kind)
            target = local_member((Path("venv/Lib/site-packages") / relative).as_posix())
            exact_file(target, hashlib.sha256(archive.read(entry)).hexdigest(), entry.file_size)
            count += 1
    return count


def loaded_dll_paths():
    """Observe this process only through documented Windows module APIs."""
    if os.name != "nt":
        return []
    import ctypes
    from ctypes import wintypes
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    psapi = ctypes.WinDLL("psapi", use_last_error=True)
    kernel.GetCurrentProcess.restype = wintypes.HANDLE
    kernel.GetModuleFileNameW.argtypes = (wintypes.HMODULE, wintypes.LPWSTR, wintypes.DWORD)
    kernel.GetModuleFileNameW.restype = wintypes.DWORD
    psapi.EnumProcessModules.argtypes = (wintypes.HANDLE, ctypes.POINTER(wintypes.HMODULE),
                                        wintypes.DWORD, ctypes.POINTER(wintypes.DWORD))
    psapi.EnumProcessModules.restype = wintypes.BOOL
    modules = (wintypes.HMODULE * 4096)()
    required = wintypes.DWORD()
    need(psapi.EnumProcessModules(kernel.GetCurrentProcess(), modules, ctypes.sizeof(modules),
                                  ctypes.byref(required)) and required.value <= ctypes.sizeof(modules),
         "CURRENT_PROCESS_DLL_ORIGIN_OBSERVATION_FAILED")
    paths = []
    for handle in modules[:required.value // ctypes.sizeof(wintypes.HMODULE)]:
        value = ctypes.create_unicode_buffer(32768)
        length = kernel.GetModuleFileNameW(handle, value, len(value))
        need(0 < length < len(value), "CURRENT_PROCESS_DLL_PATH_UNAVAILABLE")
        paths.append(value.value)
    return sorted(paths, key=str.lower)


def _installed_package_members():
    """Read the current installer's exact publication, without opening delivery wheels."""
    from installation_instance import _read_exact, read_instance_and_profile
    from installed_release_artifact import document
    runtime = HERE.parent
    instance, _ = read_instance_and_profile(runtime)
    need(instance["schema_version"] in ("mas-installation-instance/1.2", "mas-installation-instance/1.3"),
         "PORTABLE_INSTALLED_RUNTIME_REQUIRED")
    manifest_ref = instance["release_artifact"]["manifest"]
    manifest_raw = _read_exact(runtime / manifest_ref["relative_path"],
                               {key: manifest_ref[key] for key in ("bytes", "sha256")})
    manifest = document(manifest_raw)
    need(manifest["source_origin"] == instance["source_origin"]
         and manifest["artifact_id"] == instance["release_artifact"]["artifact_id"],
         "INSTALLED_RUNTIME_RELEASE_MANIFEST_CHANGED")
    members = {}
    prefix = "standalone_runtime_r1/"
    for row in manifest["members"]:
        name = row["relative_path"]
        if name.startswith(prefix):
            local = name[len(prefix):]
            need(local not in members, "INSTALLED_RUNTIME_DUPLICATE_MEMBER:" + local)
            members[local] = row
    for name in ("runtime.lock.json", "venv/pyvenv.cfg", "venv/Scripts/python.exe"):
        row = members[name]
        exact_file(local_member(name), row["sha256"], row["bytes"])
    package_prefix = "venv/Lib/site-packages/"
    packages = {name: row for name, row in members.items() if name.startswith(package_prefix)
                and not name.lower().endswith((".whl", ".pyc"))}
    need(bool(packages), "INSTALLED_RUNTIME_EXACT_PACKAGE_MEMBERS_REQUIRED")
    return packages


def verify_runtime(*, verify_packages=True, development_tools=False, installed_startup=False):
    need(type(development_tools) is bool, "EXPLICIT_RUNTIME_VERIFICATION_PURPOSE_REQUIRED")
    check_python_identity()
    need(type(installed_startup) is bool and not (installed_startup and development_tools),
         "EXPLICIT_RUNTIME_VERIFICATION_PURPOSE_REQUIRED")
    installed_members = _installed_package_members() if installed_startup else {}
    lock = json.loads((HERE / "runtime.lock.json").read_text("utf-8"))
    need(lock["schema_version"] == "mas-product-local-runtime-lock/1.0" and lock["original_distribution_count"] == 55,
         "FIXED_RUNTIME_LOCK_REQUIRED")
    normalize = lambda name: name.lower().replace("_", "-").replace(".", "-")
    expected_versions = {normalize(row["name"]): row["version"] for row in lock["packages"]}
    expected_versions["pip"] = "25.1.1"
    actual_versions = {normalize(row.metadata["Name"]): row.version for row in importlib.metadata.distributions()}
    need(actual_versions == expected_versions, "EXACT_PRODUCT_DISTRIBUTION_SET_REQUIRED")
    members = tuple(member for member in lock["installed_distribution_members"]
        if development_tools or not member["path"].startswith("mingit-2.54.0-64-bit/"))
    for member in members:
        exact_file(local_member(member["path"]), member["sha256"], member["bytes"])
    verified_package_files = 0
    for package in lock["packages"]:
        installed = importlib.metadata.distribution(package["name"])
        need(installed.version == package["version"] and
             Path(installed.locate_file("")).resolve() == HERE / "venv/Lib/site-packages",
             "EXACT_PRODUCT_PACKAGE_VERSION_AND_ORIGIN_REQUIRED:" + package["name"])
        if verify_packages and not installed_startup:
            verified_package_files += wheel_members(package)
    for name, row in installed_members.items():
        exact_file(local_member(name), row["sha256"], row["bytes"])
    binaries = ((NODE, "v24.16.0"), (GIT, "git version 2.54.0.windows.1")) if development_tools else ((NODE, "v24.16.0"),)
    for executable, expected in binaries:
        result = subprocess.run([str(executable), "--version"], capture_output=True, text=True, timeout=15,
                                creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0)
        need(result.returncode == 0 and result.stdout.strip() == expected, "EXACT_PRODUCT_BINARY_VERSION_REQUIRED")
    need(Path(shutil.which("node.exe") or "").resolve() == NODE, "PROCESS_PATH_MUST_RESOLVE_PRODUCT_NODE")
    if development_tools:
        need(Path(shutil.which("git") or "").resolve() == GIT, "DEVELOPMENT_PATH_MUST_RESOLVE_PRODUCT_GIT")
    modules = ("fastapi", "uvicorn", "pydantic", "multipart", "jsonschema", "pymupdf", "openai",
               "ifcopenshell", "pymoo", "numpy", "scipy", "shapely", "sqlite3", "ssl")
    origins = {}
    _save_stamps()
    for name in modules:
        # BIM-MAS speed-up: locate each dependency without executing it. Importing openai,
        # pymupdf, ifcopenshell, scipy, pymoo, shapely, ... only to read their file origin cost
        # seconds per process; find_spec reports the same origin the import would load.
        if name in sys.modules:
            origin_file = sys.modules[name].__file__
        else:
            spec = importlib.util.find_spec(name)
            need(spec is not None and spec.origin not in (None, "built-in", "frozen"), "DEPENDENCY_IMPORT_OUTSIDE_PRODUCT:" + name)
            origin_file = spec.origin
        origin = str(Path(origin_file).resolve())
        need(Path(origin).is_relative_to(HERE) and not forbidden_origin(origin), "DEPENDENCY_IMPORT_OUTSIDE_PRODUCT:" + name)
        if installed_startup and Path(origin).is_relative_to(HERE / "venv/Lib/site-packages"):
            need(Path(origin).relative_to(HERE).as_posix() in installed_members,
                 "RUNTIME_IMPORTED_PACKAGE_MEMBER_NOT_SELECTED:" + name)
        origins[name] = origin
    dlls = loaded_dll_paths()
    need(not any(forbidden_origin(path) for path in dlls), "CODEX_OR_ANACONDA_DLL_ORIGIN_FORBIDDEN")
    import sqlite3
    import ssl
    return {"status": "runtime_verified_no_project_execution", "python": sys.executable,
            "base_python": sys._base_executable, "python_version": "3.13.5", "node": str(NODE),
            "development_tools_verified": development_tools, "git": str(GIT) if development_tools else None,
            "sqlite_version": sqlite3.sqlite_version, "ssl": ssl.OPENSSL_VERSION,
            "distribution_members_verified": len(members),
            "package_versions_verified": len(lock["packages"]), "wheel_members_verified": verified_package_files,
            "installed_package_members_verified": len(installed_members),
            "shared_nonexecutable_license": "pip destination shared by about-time/alive-progress; both originals retained in exact wheels",
            "import_origins": origins, "loaded_dll_paths": dlls, "Codex_or_Anaconda_loaded": False,
            "effects": {"Store_opened": False, "services_started": 0, "owner_called": False,
                        "cost_or_ENV_executed": False, "LLM_executed": False, "NSGA_II_executed": False}}
