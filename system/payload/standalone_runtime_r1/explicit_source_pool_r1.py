"""Explicit same-process Source custody leases; this module grants no authority."""
from __future__ import annotations

from contextlib import ExitStack, contextmanager
from dataclasses import dataclass
import hashlib
import io
import json
import os
from pathlib import Path, PurePosixPath
import re
import stat
import threading
import time
from types import MappingProxyType
import uuid
from startup_diagnostics_r1 import work_call


class SourcePoolRefusal(RuntimeError):
    pass


def require(value, code):
    if not value:
        raise SourcePoolRefusal(code)


def encoded(value):
    return json.dumps(value, ensure_ascii=True, sort_keys=True, separators=(",", ":"))


def native_io_path(value):
    """Select the same absolute file in Win32's extended I/O namespace only.

    Reject traversal before any resolution. Ordinary UNC paths keep their
    original behavior; this adapter adds only the local-drive namespace used by
    the installed runtime. No logical Source ref or native HANDLE is rewritten.
    """
    path = Path(value)
    require(path.is_absolute() and ".." not in path.parts,
            "SOURCE_POOL_ABSOLUTE_NONTRAVERSING_IO_PATH_REQUIRED")
    if os.name != "nt":
        return path
    text = str(path)
    if text.startswith("\\\\?\\"):
        require(len(path.drive) == 6 and path.drive[-2].isalpha() and path.drive[-1] == ":",
                "SOURCE_POOL_LOCAL_NATIVE_NAMESPACE_REQUIRED")
        return path
    if text.startswith("\\\\"):
        require(not text.startswith("\\\\.\\"), "SOURCE_POOL_DEVICE_NAMESPACE_REFUSED")
        return path
    require(len(path.drive) == 2 and path.drive[0].isalpha() and path.drive[1] == ":",
            "SOURCE_POOL_LOCAL_NATIVE_NAMESPACE_REQUIRED")
    return Path("\\\\?\\" + text)


def logical_source_path(value):
    path = native_io_path(value)
    text = str(path)
    return Path(text[4:]) if os.name == "nt" and text.startswith("\\\\?\\") else path


def same_source_path(left, right):
    return os.path.normcase(str(logical_source_path(left))) == os.path.normcase(str(logical_source_path(right)))


@dataclass(frozen=True)
class SourceScope:
    mode_id: str
    current_binding: str
    owner_scope: str
    source_identity: str
    purpose: str
    pid: int
    lifetime_id: str

    @classmethod
    def create(cls, *, mode_id, current_binding, owner_scope, source_identity):
        require(mode_id in ("material_mode", "component_mode"), "SOURCE_POOL_MODE_REQUIRED")
        require(type(current_binding) is dict and bool(current_binding), "SOURCE_POOL_CURRENT_BINDING_REQUIRED")
        require(type(owner_scope) is dict and owner_scope.get("mode_id") == mode_id,
                "SOURCE_POOL_EXACT_OWNER_MODE_REQUIRED")
        require(type(source_identity) is dict and set(source_identity) == {"commit", "tree", "members_sha256"} and
                all(type(source_identity[key]) is str and re.fullmatch("[a-f0-9]{40}", source_identity[key]) for key in ("commit", "tree")) and
                type(source_identity["members_sha256"]) is str and re.fullmatch("[a-f0-9]{64}", source_identity["members_sha256"]),
                "SOURCE_POOL_EXACT_ROOT_SOURCE_IDENTITY_REQUIRED")
        return cls(mode_id, encoded(current_binding), encoded(owner_scope), encoded(source_identity),
                   "retained_immutable_root_source_read", os.getpid(), uuid.uuid4().hex)


@dataclass(frozen=True)
class InstallationSourceScope:
    """Software custody for one actual installation; no project inputs or Mode."""
    installation_id: str
    source_identity: str
    purpose: str
    pid: int
    lifetime_id: str

    @classmethod
    def create(cls, *, installation_id, source_identity):
        require(type(installation_id) is str and str(uuid.UUID(installation_id)) == installation_id
                and uuid.UUID(installation_id).version == 4, "SOURCE_POOL_INSTALLATION_IDENTITY_REQUIRED")
        require(type(source_identity) is dict and set(source_identity) == {"commit", "tree", "members_sha256"}
                and all(type(source_identity[key]) is str and re.fullmatch("[a-f0-9]{40}", source_identity[key]) for key in ("commit", "tree"))
                and type(source_identity["members_sha256"]) is str and re.fullmatch("[a-f0-9]{64}", source_identity["members_sha256"]),
                "SOURCE_POOL_EXACT_ROOT_SOURCE_IDENTITY_REQUIRED")
        return cls(installation_id, encoded(source_identity), "retained_installation_software_source", os.getpid(), uuid.uuid4().hex)


def _build_relative(value):
    require(type(value) is str and bool(value) and "\\" not in value and ":" not in value and
            not PurePosixPath(value).is_absolute() and ".." not in PurePosixPath(value).parts and
            PurePosixPath(value).as_posix() == value and value != ".",
            "SOURCE_POOL_BUILD_EXACT_RELATIVE_PATH_REQUIRED")
    return value


@dataclass(frozen=True)
class SelectedRuntimeBuildView:
    """One immutable projection of an already selected Root, never a grant.

    Its caller owns qualification and retained Native custody. Construction has
    no I/O or discovery. Only the existing pool authorizes access to its view in
    a live Source scope; a detached metadata view cannot authorize execution.
    """
    # Explicit slots retain the immutable view on Dynamo CPython before 3.10.
    __slots__ = ("runtime_relative", "source_identity", "context_identity",
                 "refs", "root_members", "_members_by_source")
    runtime_relative: str
    source_identity: object
    context_identity: object
    refs: object
    root_members: tuple
    _members_by_source: object

    @classmethod
    def from_projection(cls, projection, *, runtime_relative, mode_id, current_binding, owner_scope):
        require(mode_id in ("material_mode", "component_mode") and
                type(current_binding) is dict and bool(current_binding) and
                type(owner_scope) is dict and owner_scope.get("mode_id") == mode_id,
                "SOURCE_POOL_BUILD_EXACT_CONTEXT_REQUIRED")
        context = MappingProxyType({"mode_id": mode_id, "current_binding": encoded(current_binding),
                                    "owner_scope": encoded(owner_scope)})
        return cls._from_projection(projection, runtime_relative=runtime_relative, context=context)

    @classmethod
    def from_installation_projection(cls, projection, *, runtime_relative, installation_id, delivered_refs):
        context = MappingProxyType({"scope_kind": "installation_software", "installation_id": installation_id})
        view = cls._from_projection(projection, runtime_relative=runtime_relative, context=context)
        InstallationSourceScope.create(installation_id=installation_id, source_identity=dict(view.source_identity))
        require(type(delivered_refs) is list and bool(delivered_refs), "INSTALLATION_SOFTWARE_DELIVERED_REFS_REQUIRED")
        refs, delivered = {}, set()
        for ref in delivered_refs:
            require(type(ref) is dict and set(ref) == {"relative_path", "bytes", "sha256"}
                    and type(ref["bytes"]) is int and ref["bytes"] >= 0
                    and type(ref["sha256"]) is str and re.fullmatch("[a-f0-9]{64}", ref["sha256"]),
                    "INSTALLATION_SOFTWARE_EXACT_DELIVERED_MEMBER_REQUIRED")
            name = _build_relative(ref["relative_path"])
            require(name not in delivered, "INSTALLATION_SOFTWARE_DUPLICATE_REF")
            delivered.add(name)
            # The release artifact also carries independently locked private
            # runtimes and generated installation/qualification documents.
            # They do not become application Code Source through delivery.
            if name in view.refs:
                exact = view.require_ref(ref)
                refs[name] = MappingProxyType(exact)
        require(set(refs) == set(view.refs), "INSTALLATION_SELECTED_SOURCE_NOT_DELIVERED")
        # Preserve the qualified Source origin/projection, while acquisition is
        # limited to the explicitly delivered software closure, never task data.
        return cls(view.runtime_relative, view.source_identity, context, MappingProxyType(refs), view.root_members, view._members_by_source)

    @classmethod
    def _from_projection(cls, projection, *, runtime_relative, context):
        runtime_relative = _build_relative(runtime_relative)
        require(type(projection) is dict and set(projection) == {"commit", "tree", "members"}
                and all(type(projection[key]) is str and re.fullmatch("[a-f0-9]{40}", projection[key]) for key in ("commit", "tree"))
                and type(projection["members"]) is list and bool(projection["members"]),
                "SOURCE_POOL_EXACT_CURRENT_SOURCE_SELECTION_REQUIRED")
        refs, members, by_source = {}, [], {}
        for row in projection["members"]:
            require(type(row) is dict and set(row) == {"source_path", "installed_relative_to_workspace", "git_blob", "bytes", "sha256"},
                    "SOURCE_POOL_EXACT_ROOT_MEMBER_REQUIRED")
            name = _build_relative(row["installed_relative_to_workspace"])
            source = _build_relative(row["source_path"])
            require(type(row["git_blob"]) is str and re.fullmatch("[a-f0-9]{40}", row["git_blob"]) and
                    type(row["bytes"]) is int and row["bytes"] > 0 and type(row["sha256"]) is str and
                    re.fullmatch("[a-f0-9]{64}", row["sha256"]), "SOURCE_POOL_EXACT_BYTE_PIN_REQUIRED")
            require(name not in refs and source not in by_source, "SOURCE_POOL_BUILD_DUPLICATE_MEMBER")
            refs[name] = MappingProxyType({"relative_path": name, "bytes": row["bytes"], "sha256": row["sha256"]})
            member = MappingProxyType(dict(row))
            members.append(member)
            by_source[source] = member
        identity = MappingProxyType({"commit": projection["commit"], "tree": projection["tree"],
            "members_sha256": work_call("representation_hash", hashlib.sha256,
                encoded(projection["members"]).encode("utf-8")).hexdigest()})
        return cls(runtime_relative, identity, context, MappingProxyType(refs), tuple(members),
                   MappingProxyType(by_source))

    def member_ref(self, installed_relative):
        name = _build_relative(installed_relative)
        require(name in self.refs, "SOURCE_POOL_BUILD_MEMBER_NOT_SELECTED")
        return dict(self.refs[name])

    def runtime_ref(self, runtime_relative):
        return self.member_ref(self.runtime_relative + "/" + _build_relative(runtime_relative))

    def require_ref(self, ref):
        require(type(ref) is dict and set(ref) == {"relative_path", "bytes", "sha256"},
                "SOURCE_POOL_BUILD_EXACT_REF_REQUIRED")
        require(self.member_ref(ref["relative_path"]) == ref, "SOURCE_POOL_BUILD_REF_CHANGED")
        return dict(ref)

    def root_member(self, source_path, required=True):
        member = self._members_by_source.get(_build_relative(source_path))
        require(member is not None or not required, "SOURCE_POOL_BUILD_SOURCE_MEMBER_NOT_SELECTED")
        return None if member is None else dict(member)

    def partition_control(self, control_modules, external_fixed_pins):
        require(type(control_modules) is dict and bool(control_modules) and type(external_fixed_pins) is dict,
                "SOURCE_POOL_BUILD_CONTROL_DECLARATIONS_REQUIRED")
        names = tuple(_build_relative(name) for name in control_modules.values())
        require(len(set(names)) == len(names) and set(external_fixed_pins).issubset(names),
                "SOURCE_POOL_BUILD_CONTROL_ALIAS_OR_FIXED_CHANGED")
        selected, fixed = [], []
        for name in names:
            full = self.runtime_relative + "/" + name
            if name in external_fixed_pins:
                pin = external_fixed_pins[name]
                require(type(pin) is tuple and len(pin) == 2 and type(pin[0]) is int and pin[0] > 0 and
                        type(pin[1]) is str and re.fullmatch("[a-f0-9]{64}", pin[1]),
                        "SOURCE_POOL_BUILD_EXTERNAL_FIXED_PIN_REQUIRED")
                require(full not in self.refs, "SOURCE_POOL_BUILD_SELECTED_FIXED_IDENTITY_OVERLAP")
                fixed.append({"relative_path": full, "bytes": pin[0], "sha256": pin[1]})
            else:
                selected.append(self.member_ref(full))
        return {"selected": tuple(selected), "external_fixed": tuple(fixed)}


class _ReadLockedSource(io.BufferedReader):
    @property
    def name(self):
        return self._source_name


def _open_read_locked_source(path):
    """A real Windows read handle denying write, writable mappings and delete.

    Ordinary rb/os.open descriptors never qualify this path. Share denial is
    retained until this exact stream normally closes; no global setting changes.
    """
    import ctypes
    from ctypes import wintypes
    import msvcrt
    api = ctypes.WinDLL("kernel32", use_last_error=True)
    api.CreateFileW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, ctypes.c_void_p,
                               wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE]
    api.CreateFileW.restype = wintypes.HANDLE
    api.CloseHandle.argtypes = [wintypes.HANDLE]
    api.CloseHandle.restype = wintypes.BOOL
    # GENERIC_READ, FILE_SHARE_READ only, OPEN_EXISTING, OPEN_REPARSE_POINT.
    handle = api.CreateFileW(str(path), 0x80000000, 1, None, 3, 0x00200080, None)
    if handle == wintypes.HANDLE(-1).value:
        raise ctypes.WinError(ctypes.get_last_error())
    fd, raw, transferred = None, None, False
    try:
        fd = msvcrt.open_osfhandle(handle, os.O_RDONLY | os.O_BINARY)
        transferred = True
        raw = io.FileIO(fd, "rb", closefd=True)
        fd = None
        stream = _ReadLockedSource(raw)
        stream._source_name = str(path)
        return stream
    except BaseException:
        if raw is not None:
            raw.close()
        elif fd is not None:
            os.close(fd)
        elif not transferred:
            api.CloseHandle(handle)
        raise


@dataclass(frozen=True)
class _LockedSnapshot:
    stream: object
    raw: bytes
    reference: tuple
    identity: tuple
    origin: tuple
    descriptor: tuple
    scope: SourceScope


def _locked_descriptor(stream):
    import msvcrt
    descriptor = stream.fileno()
    return descriptor, msvcrt.get_osfhandle(descriptor)


@dataclass(frozen=True)
class _AdmittedHolderDescription:
    rows: object
    raw: object
    paths: tuple
    root: object
    stack: object
    fingerprint: tuple
    bindings: tuple


class SourceLease:
    """One independent cursor and explicit ownership claim over one retained FD."""
    def __init__(self, pool, key, claim):
        self.pool, self.key, self.claim = pool, key, claim
        self.position, self._closed = 0, False

    @property
    def closed(self):
        return self._closed

    @property
    def name(self):
        return str(self.pool.root / self.key)

    @property
    def mode(self):
        return "rb"

    def _entry(self):
        require(not self._closed, "SOURCE_LEASE_ALREADY_RELEASED")
        return self.pool._lease_entry(self.key, self.claim)

    def fileno(self):
        self.pool._admission_access()
        with self.pool.lock:
            return self._entry()["stream"].fileno()

    def bim_mas_write_denied(self):
        """True while this lease reads through a live read-locked handle (FILE_SHARE_READ only):
        the file cannot be written, deleted or renamed, so its verified identity still holds."""
        if self._closed:
            return False
        with self.pool.lock:
            entry = self.pool.entries.get(self.key)
            stream = None if entry is None else entry.get("stream")
            return (type(stream) is _ReadLockedSource and not stream.closed
                    and self.claim in entry.get("claims", ()))

    def tell(self):
        self.pool._admission_access()
        with self.pool.lock:
            self._entry()
            return self.position

    def seek(self, offset, whence=os.SEEK_SET):
        self.pool._admission_access()
        with self.pool.lock:
            entry = self._entry()
            value = offset if whence == os.SEEK_SET else self.position + offset if whence == os.SEEK_CUR else len(entry["raw"]) + offset if whence == os.SEEK_END else -1
            require(type(value) is int and value >= 0, "SOURCE_LEASE_INVALID_SEEK")
            self.position = value
            return value

    def read(self, size=-1):
        self.pool._admission_access()
        with self.pool.lock:
            entry = self._entry()
            if entry.get("read_locked") is not None:
                raw = self.pool._locked_bytes(entry, self.key, replay_claim=self.claim)
                value = work_call("verified_memory_read",
                    lambda: raw[self.position:] if size is None or size < 0 else raw[self.position:self.position + size],
                    work_result_bytes=True)
                self.pool.counts["locked_snapshot_reads"] += 1
            else:
                stream = entry["stream"]
                stream.seek(self.position)
                value = work_call("source_read", stream.read, size, work_result_bytes=True)
            self.position += len(value)
            return value

    def close(self):
        self.pool._admission_access()
        with self.pool.lock:
            if not self._closed:
                try:
                    self.pool._release(self.key, self.claim)
                finally:
                    # Release validates live facts before retirement; failures still close this lease.
                    self._closed = True

    def __enter__(self):
        self._entry()
        return self

    def __exit__(self, *_):
        self.close()


class ExplicitSourcePool:
    """Pool only exact immutable Source refs, never qualification/result objects.

    Original consumer current/owner/scope/capability checks remain mandatory.
    Windows exact Source objects use a fresh deny-write/delete handle and real
    initial EOF/SHA. Repeated reads share its existing immutable raw bytes only
    while its native identity, scope and lock ownership remain exact. Each new
    candidate still joins the same named native object; last close rechecks EOF.
    Other platforms retain the original full-read path, without lock claims.
    A slot closes on its last explicit lease; no GC/destructor owns cleanup.
    """
    def __init__(self, *, root, scope, custody, source_refs=None, selected_build=None,
                 artifact_layout=None, runtime_root=None):
        self.root, self.scope, self.custody = logical_source_path(root), scope, custody
        self.io_root = native_io_path(self.root)
        custody.no_reparse(self.io_root)
        self.root_identity = custody.identity(self.io_root.stat())[:3]
        self.lock, self.entries, self.claims = threading.RLock(), {}, {}
        self._replay_window = None
        self._admission_windows, self._claim_generation = {}, 0
        self._admission_invalidation_lock = threading.Lock()
        self.state, self.next_claim = "active", 0
        self._selected_build = selected_build
        self._selected_build_scope = scope
        self.artifact_layout = artifact_layout
        self.runtime_root = None if runtime_root is None else logical_source_path(runtime_root)
        self.runtime_identity = None
        if artifact_layout is not None:
            from installed_release_artifact import InstalledArtifactLayout
            require(type(artifact_layout) is InstalledArtifactLayout and selected_build is not None
                and self.runtime_root is not None
                and dict(artifact_layout.source_origin) == dict(selected_build.source_identity),
                "SOURCE_POOL_INSTALLED_ARTIFACT_SCOPE_CHANGED")
            custody.no_reparse(native_io_path(self.runtime_root))
            self.runtime_identity = custody.identity(native_io_path(self.runtime_root).stat())[:3]
        if selected_build is not None:
            require(type(selected_build) is SelectedRuntimeBuildView and source_refs is None, "SOURCE_POOL_BUILD_SCOPE_CHANGED")
            same_context = (selected_build.context_identity == {"scope_kind": "installation_software", "installation_id": scope.installation_id}) if type(scope) is InstallationSourceScope else (
                type(scope) is SourceScope and "mode_id" in selected_build.context_identity and
                scope.mode_id == selected_build.context_identity["mode_id"] and
                scope.current_binding == selected_build.context_identity["current_binding"] and
                scope.owner_scope == selected_build.context_identity["owner_scope"])
            require(same_context and
                    scope.source_identity == encoded(dict(selected_build.source_identity)),
                    "SOURCE_POOL_BUILD_SCOPE_CHANGED")
            self.refs = selected_build.refs
        else:
            self.refs = {}
            for ref in source_refs:
                require(type(ref) is dict and set(ref) == {"relative_path", "bytes", "sha256"}, "SOURCE_POOL_EXACT_REF_REQUIRED")
                name = custody.relative(ref["relative_path"]).as_posix()
                require(type(ref["bytes"]) is int and ref["bytes"] > 0 and type(ref["sha256"]) is str and
                        re.fullmatch("[a-f0-9]{64}", ref["sha256"]), "SOURCE_POOL_EXACT_BYTE_PIN_REQUIRED")
                require(name not in self.refs, "SOURCE_POOL_DUPLICATE_REF")
                self.refs[name] = dict(ref)
        require(bool(self.refs), "SOURCE_POOL_FINITE_REFS_REQUIRED")
        self.counts = {"fresh_candidates_checked": 0, "duplicate_candidates_closed": 0,
                       "unique_streams_retained": 0, "last_lease_streams_closed": 0,
                       "native_candidate_opens_seen": 0, "lease_hits": 0,
                       "peak_retained_unique_files": 0, "peak_active_leases": 0,
                       "peak_pool_streams_including_candidate": 0, "max_observed_crt_fd": -1,
                       "full_eof_verifications": 0, "full_eof_bytes": 0,
                       "locked_snapshot_reads": 0, "locked_native_identity_replays": 0,
                       "bounded_replay_calls": 0, "bounded_replay_normal_exits": 0,
                       "bounded_replay_snapshot_reads": 0,
                       "read_locked_unique_streams": 0, "admission_windows": 0,
                        "admission_window_normal_exits": 0, "admission_window_invalidations": 0,
                        "admission_validation_reuses": 0, "admission_native_exit_checks": 0,
                        "admission_fact_generation_closures": 0,
                        "admission_segments": 0, "admission_peak_depth": 0,
                        "admission_exit_fact_visits": 0, "admission_peak_facts": 0,
                        "admission_exit_elapsed_ns": 0}

    def selected_runtime_build(self):
        self._check_scope()
        require(type(self._selected_build) is SelectedRuntimeBuildView and self.scope is self._selected_build_scope,
                "SOURCE_POOL_SELECTED_BUILD_NOT_BOUND")
        return self._selected_build

    def _admission_access(self, window=None):
        current_thread = threading.get_ident()
        if window is None:
            window = self._admission_windows.get(current_thread)
        if window is not None:
            require(type(window) is dict and window.get("pool") is self,
                    "SOURCE_POOL_ADMISSION_EXACT_WINDOW_REQUIRED")
            if current_thread != window["thread"]:
                self._invalidate_admission_window(window)
                raise SourcePoolRefusal("SOURCE_POOL_ADMISSION_WINDOW_CROSS_THREAD")

    def _invalidate_admission_window(self, window=None):
        window = window if window is not None else self._admission_windows.get(threading.get_ident())
        # Only a tiny metadata transition uses this lock. It never encloses
        # Native work, the pool RLock, a consumer, a future or a thread wait.
        with self._admission_invalidation_lock:
            if window is not None and window["valid"]:
                window["valid"] = False
                self.counts["admission_window_invalidations"] += 1

    def _claim_change(self):
        # A distinct lease is not a changed identity of every existing holder.
        # Generation mismatch closes that thread's old facts before any reuse.
        self._claim_generation += 1

    def _admission_state(self, window):
        self._admission_access(window)
        require(window is self._admission_windows.get(threading.get_ident()) and window["valid"] and
                window["scope"] is self.scope and os.getpid() == self.scope.pid and self.state == "active" and
                window["root"] is self.root and window["io_root"] is self.io_root,
                "SOURCE_POOL_ADMISSION_WINDOW_INVALIDATED")

    def _sealed_validation_fingerprint(self, held, replay, description):
        require(replay is self.custody.HeldFiles.replay and type(description) is _AdmittedHolderDescription
                and held.rows is description.rows and held.raw is description.raw
                and held.paths is description.paths and held.root is description.root
                and held.stack is description.stack, "SOURCE_POOL_ADMISSION_HOLDER_CHANGED")
        positions = []
        # The description is immutable; leases, claims, entries and HANDLEs are live.
        for name, lease, claim, entry, snapshot, ref, reference in description.bindings:
            require(type(lease) is SourceLease and lease.pool is self and lease.key == name
                    and lease.claim == claim and not lease.closed,
                    "SOURCE_POOL_ADMISSION_EXACT_LEASE_AND_RAW_REQUIRED")
            require(self.entries.get(name) is entry and self.refs.get(name) is ref
                    and tuple(sorted(ref.items())) == reference
                    and self.claims.get(claim) == name and claim in entry["claims"],
                    "SOURCE_POOL_ADMISSION_CLAIM_CHANGED")
            require(entry.get("read_locked") is snapshot and not snapshot.stream.closed
                    and entry["stream"] is snapshot.stream and entry["raw"] is snapshot.raw
                    and entry["identity"] == snapshot.identity and entry["origin"] == snapshot.origin
                    and snapshot.scope is self.scope and _locked_descriptor(snapshot.stream) == snapshot.descriptor,
                    "SOURCE_POOL_ADMISSION_SNAPSHOT_OR_DESCRIPTOR_CHANGED")
            positions.append(lease.position)
        return (id(description), description.fingerprint), tuple(positions)

    def _validation_fingerprint(self, held, replay):
        description = getattr(held, "_source_description", None)
        if description is not None:
            return self._sealed_validation_fingerprint(held, replay, description)
        # Copies only small immutable identity metadata. The already validated
        # bytes are retained by identity, never rehashed, reparsed or reread.
        require(replay is self.custody.HeldFiles.replay and type(held.rows) in (dict, MappingProxyType) and
                type(held.raw) in (dict, MappingProxyType) and type(held.paths) is tuple and
                set(held.rows) == set(held.raw), "SOURCE_POOL_ADMISSION_HOLDER_CHANGED")
        selected, positions = [], []
        for name, row in held.rows.items():
            require(type(name) is str and type(row) is tuple and len(row) == 4,
                    "SOURCE_POOL_ADMISSION_ROW_CHANGED")
            lease, path, first, native = row
            require(type(lease) is SourceLease and lease.pool is self and lease.key == name and
                    not lease.closed and type(held.raw[name]) is bytes and
                    type(first) is tuple and (native is None or type(native) is tuple),
                    "SOURCE_POOL_ADMISSION_EXACT_LEASE_AND_RAW_REQUIRED")
            entry = self.entries.get(name)
            ref = self.refs.get(name)
            require(entry is not None and type(ref) in (dict, MappingProxyType) and
                    set(ref) == {"relative_path", "bytes", "sha256"} and
                    self.claims.get(lease.claim) == name and lease.claim in entry["claims"],
                    "SOURCE_POOL_ADMISSION_CLAIM_CHANGED")
            snapshot = entry.get("read_locked")
            require(type(snapshot) is _LockedSnapshot and type(snapshot.stream) is _ReadLockedSource and
                    not snapshot.stream.closed and entry["stream"] is snapshot.stream and
                    entry["raw"] is snapshot.raw and held.raw[name] is snapshot.raw and
                    entry["identity"] == snapshot.identity and entry["origin"] == snapshot.origin and
                    snapshot.reference == (name, ref["bytes"], ref["sha256"]) and
                    snapshot.scope is self.scope and _locked_descriptor(snapshot.stream) == snapshot.descriptor,
                    "SOURCE_POOL_ADMISSION_SNAPSHOT_OR_DESCRIPTOR_CHANGED")
            require(same_source_path(path, self.physical_path(name)), "SOURCE_POOL_ADMISSION_ROW_ORIGIN_CHANGED")
            selected.append((name, id(row), id(lease), lease.claim, id(path), str(path), first, native,
                id(held.raw[name]), held.raw[name], id(entry), id(ref), tuple(sorted(ref.items())),
                id(snapshot), id(snapshot.stream), snapshot.reference, snapshot.identity, snapshot.origin,
                snapshot.descriptor, lease.claim, self.claims.get(lease.claim), lease.claim in entry["claims"]))
            positions.append(lease.position)
        return ((id(held), id(held.rows), id(held.raw), id(held.paths), tuple(held.paths),
                 id(held.root), str(held.root), id(held.stack), id(replay), tuple(selected)), tuple(positions))

    def _close_admission_facts(self, window, *, require_unchanged, retain_unchanged=False, consumed=None):
        started = time.perf_counter_ns()
        # Always select the original strong descriptor bindings, even if live
        # rows/ref/claims were altered. This method is called under pool.lock.
        checked, exit_error = set(), None
        facts = tuple(window["facts"].values()) if consumed is None else tuple(
            fact for key in consumed if (fact := window["facts"].get(key)) is not None)
        self.counts["admission_exit_fact_visits"] += len(facts)
        try:
            for held, replay, fingerprint, containers, bindings in facts:
                for name, row, entry, snapshot, ref in bindings:
                    if id(entry) in checked:
                        continue
                    checked.add(id(entry))
                    try:
                        require(self._native_identity(snapshot.stream, name) ==
                                (snapshot.identity, snapshot.origin),
                                "SOURCE_POOL_ADMISSION_NATIVE_EXIT_CHANGED")
                        self.counts["admission_native_exit_checks"] += 1
                        require(self.entries.get(name) is entry and entry.get("read_locked") is snapshot,
                                "SOURCE_POOL_ADMISSION_RETAINED_ENTRY_CHANGED")
                    except BaseException as error:
                        self._invalidate_admission_window(window)
                        if exit_error is None:
                            exit_error = error
            try:
                self._check_scope(acquiring=False)
            except BaseException as error:
                self._invalidate_admission_window(window)
                if exit_error is None:
                    exit_error = error
            if exit_error is not None:
                raise exit_error
            if require_unchanged:
                for held, replay, fingerprint, containers, bindings in facts:
                    require(self._validation_fingerprint(held, replay) == fingerprint,
                            "SOURCE_POOL_ADMISSION_VALIDATED_FACT_CHANGED")
        except BaseException:
            self._invalidate_admission_window(window)
            raise
        finally:
            self.counts["admission_exit_elapsed_ns"] += time.perf_counter_ns() - started
            if not retain_unchanged or not window["valid"]:
                window["facts"].clear()
                for frame in window["frames"]:
                    frame.clear()

    def _refresh_admission_generation(self, window):
        if window["generation"] != self._claim_generation:
            had_facts = bool(window["facts"])
            self._close_admission_facts(window, require_unchanged=True)
            self._admission_state(window)
            window["generation"] = self._claim_generation
            if had_facts:
                self.counts["admission_fact_generation_closures"] += 1

    @contextmanager
    def admission_replay_window(self, *, scope=None):
        """One synchronous thread-owned replay; independent threads share no facts.

        Nested segments retain unchanged facts and check their exact replayed
        dependencies before their caller may perform a business effect. Ancestors
        inherit every descendant dependency; the outer exit checks the full union.
        An unchanged sibling dependency is not consumed by entering an unrelated
        segment. Original consumer replay calls are still mandatory. Moving
        an explicit token to another thread is refused. No pool lock survives
        yield. Other lease activity closes stale facts; genuine holder/native
        drift still refuses. A later replay executes the original validator.
        """
        self._admission_access(scope)
        current_thread = threading.get_ident()
        with self.lock:
            window = self._admission_windows.get(current_thread)
            if scope is not None:
                require(scope is window, "SOURCE_POOL_ADMISSION_EXACT_ACTIVE_WINDOW_REQUIRED")
            outer = window is None
            if outer:
                self._check_scope()
                window = {"thread": current_thread, "pool": self, "scope": self.scope,
                    "generation": self._claim_generation, "root": self.root, "io_root": self.io_root,
                    "facts": {}, "frames": [], "valid": True}
                self._admission_windows[current_thread] = window
                self.counts["admission_windows"] += 1
            try:
                self._admission_state(window)
            except BaseException:
                if outer:
                    window["facts"].clear()
                    self._admission_windows.pop(current_thread, None)
                raise
            frame = set()
            window["frames"].append(frame)
            self.counts["admission_segments"] += 1
            self.counts["admission_peak_depth"] = max(self.counts["admission_peak_depth"], len(window["frames"]))
        failed = False
        try:
            yield window
        except BaseException:
            failed = True
            self._invalidate_admission_window(window)
            raise
        finally:
            if not outer:
                # An outer constructor must not postpone an authorization's
                # original native boundary until after its Store consumer acts.
                with self.lock:
                    try:
                        self._close_admission_facts(window, require_unchanged=not failed,
                                                    retain_unchanged=not failed, consumed=frame)
                        if not failed:
                            self._admission_state(window)
                    finally:
                        require(window["frames"][-1] is frame, "SOURCE_POOL_ADMISSION_SEGMENT_ORDER_CHANGED")
                        window["frames"].pop()
            if outer:
                try:
                    with self.lock:
                        self._close_admission_facts(window, require_unchanged=not failed)
                        if not failed:
                            self._admission_state(window)
                            self.counts["admission_window_normal_exits"] += 1
                except BaseException:
                    self._invalidate_admission_window(window)
                    raise
                finally:
                    window["valid"] = False
                    window["facts"].clear()
                    window["frames"].clear()
                    if self._admission_windows.get(current_thread) is window:
                        self._admission_windows.pop(current_thread)

    def _validated_original_replay(self, held, replay):
        self._admission_access()
        window = self._admission_windows.get(threading.get_ident())
        if window is None:
            return self._original_replay(held, replay)
        try:
            with self.lock:
                self._admission_state(window)
                self._refresh_admission_generation(window)
                fingerprint = self._validation_fingerprint(held, replay)
                fact = window["facts"].get(id(held))
                if fact is not None:
                    require(fact[0] is held and fact[1] is replay and fact[2] == fingerprint,
                            "SOURCE_POOL_ADMISSION_VALIDATED_FACT_CHANGED")
                    self.counts["admission_validation_reuses"] += 1
                    for frame in window["frames"]:
                        frame.add(id(held))
                    return work_call("validation_reuse", lambda: None)
                result = self._original_replay(held, replay)
                after = self._validation_fingerprint(held, replay)
                require(fingerprint[0] == after[0], "SOURCE_POOL_ADMISSION_FACT_CHANGED_DURING_VALIDATION")
                self._admission_state(window)
                # Only the exact original validator's None return is a fact.
                if result is None:
                    bindings = tuple((name, row, self.entries[name],
                        self.entries[name]["read_locked"], self.refs[name])
                        for name, row in held.rows.items())
                    window["facts"][id(held)] = (held, replay, after,
                        (held.rows, held.raw, held.paths, held.root, held.stack), bindings)
                    for frame in window["frames"]:
                        frame.add(id(held))
                    self.counts["admission_peak_facts"] = max(self.counts["admission_peak_facts"], len(window["facts"]))
                return result
        except BaseException:
            self._invalidate_admission_window(window)
            raise

    def _check_scope(self, scope=None, *, acquiring=True):
        require(os.getpid() == self.scope.pid, "SOURCE_POOL_PROCESS_CHANGED")
        require(scope is None or scope == self.scope, "SOURCE_POOL_MODE_OWNER_CURRENT_OR_LIFETIME_CHANGED")
        require(self.state == "active" if acquiring else self.state in ("active", "closing"), "SOURCE_POOL_CLOSED_OR_CLOSING")
        # BIM-MAS speed-up: the root folders hold files this pool keeps open; Windows does not
        # let a folder with open files inside be renamed or replaced, so after one successful
        # check per process the folder identities cannot have changed while entries are held.
        if self.__dict__.get("_bim_mas_roots_checked") and self.entries:
            return
        self.custody.no_reparse(self.io_root)
        require(self.custody.identity(self.io_root.stat())[:3] == self.root_identity, "SOURCE_POOL_ROOT_IDENTITY_CHANGED")
        if self.artifact_layout is not None:
            self.custody.no_reparse(native_io_path(self.runtime_root))
            require(self.custody.identity(native_io_path(self.runtime_root).stat())[:3] == self.runtime_identity,
                    "SOURCE_POOL_INSTALLATION_ROOT_IDENTITY_CHANGED")
        self._bim_mas_roots_checked = True

    def physical_path(self, name):
        if self.artifact_layout is None:
            return self.io_root / name
        return native_io_path(self.artifact_layout.physical_path(self.runtime_root, name))

    def eligible(self, root, paths):
        self._check_scope()
        return same_source_path(root, self.root) and bool(paths) and all(name in self.refs for name in paths)

    def _native_identity(self, stream, name):
        path = self.physical_path(name)
        require(isinstance(stream, io.BufferedReader) and stream.readable() and not stream.writable(), "SOURCE_POOL_REAL_READ_ONLY_CANDIDATE_REQUIRED")
        require(same_source_path(stream.name, path), "SOURCE_POOL_CANDIDATE_PATH_CHANGED")
        # BIM-MAS speed-up: once a held handle was fully verified against its named path and
        # native final path, later checks of the same open handle only re-read the handle's own
        # identity (fstat). Windows refuses to rename or delete a file while this handle is open
        # (no FILE_SHARE_DELETE), so the named path cannot have been redirected meanwhile; any
        # in-place change still alters the identity and falls back to the full proof.
        cache = self.__dict__.setdefault("_bim_mas_final_paths", {})
        known = cache.get((id(stream), str(path)))
        if known is not None and len(known) > 2 and known[2] is stream and type(stream) is _ReadLockedSource and not stream.closed:
            # A read-locked source handle (FILE_SHARE_READ only) denies every write, delete and
            # rename for as long as it is open: its verified identity cannot change, so even the
            # fstat is unnecessary.
            return known[1]
        info = os.fstat(stream.fileno())
        identity = self.custody.identity(info)
        known = cache.get((id(stream), str(path)))
        if known is not None and known[0] == identity and stat.S_ISREG(info.st_mode) and info.st_nlink == 1:
            return known[1]
        self.custody.no_reparse(path)
        require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1 and
                identity == self.custody.identity(path.stat()), "SOURCE_POOL_NATIVE_OR_LINK_IDENTITY_CHANGED")
        origin = self.custody.final_path(stream)
        require(origin is None or origin[2] == os.path.splitdrive(self.custody.canonical_path(path))[1], "SOURCE_POOL_NATIVE_ORIGIN_CHANGED")
        result = identity, None if origin is None else (origin[0], origin[2])
        cache[(id(stream), str(path))] = (identity, result, stream)
        return result

    def _probe(self, stream, name):
        ref = self.refs[name]
        identity, origin = self._native_identity(stream, name)
        stream.seek(0)
        raw = work_call("source_read", stream.read, work_result_bytes=True)
        eof = work_call("source_read", stream.read, work_result_bytes=True) == b""
        self.counts["full_eof_bytes"] += len(raw)
        require(eof and len(raw) == ref["bytes"] and work_call("hash", hashlib.sha256, raw, work_input_bytes=len(raw)).hexdigest() == ref["sha256"], "SOURCE_POOL_ORIGINAL_BYTE_PIN_CHANGED")
        require((identity, origin) == self._native_identity(stream, name), "SOURCE_POOL_CHANGED_DURING_FRESH_READ")
        self.counts["full_eof_verifications"] += 1
        stream.seek(0)
        # OS HANDLE integers differ for two opens. Compare only the same native
        # namespaces plus native file identity; each individual handle is stable.
        return raw, identity, origin

    def _replay_claim(self, name, claim, entry):
        window = self._replay_window
        if window is None or claim is None:
            return False
        require(os.getpid() == self.scope.pid and self.scope is window[1] and
                threading.get_ident() == window[0] and self.state in ("active", "closing"),
                "SOURCE_POOL_REPLAY_SCOPE_OR_THREAD_CHANGED")
        selected = window[2].get(claim)
        if selected is None:
            return False
        require(selected[0] == name and selected[1] is entry and self.entries.get(name) is entry and
                selected[2] is entry.get("read_locked") and self.claims.get(claim) == name and
                claim in entry["claims"], "SOURCE_POOL_REPLAY_CLAIM_GENERATION_CHANGED")
        return True

    def _locked_bytes(self, entry, name, *, replay_claim=None):
        snapshot = entry.get("read_locked")
        ref = self.refs[name]
        require(type(snapshot) is _LockedSnapshot and type(snapshot.stream) is _ReadLockedSource and
                not snapshot.stream.closed and entry["stream"] is snapshot.stream and entry["raw"] is snapshot.raw and
                entry["identity"] == snapshot.identity and entry["origin"] == snapshot.origin and
                snapshot.reference == (name, ref["bytes"], ref["sha256"]) and snapshot.scope == self.scope,
                "SOURCE_POOL_LOCKED_SNAPSHOT_CHANGED")
        require(_locked_descriptor(snapshot.stream) == snapshot.descriptor,
                "SOURCE_POOL_LOCKED_NATIVE_HANDLE_CHANGED")
        if self._replay_claim(name, replay_claim, entry):
            self.counts["bounded_replay_snapshot_reads"] += 1
        else:
            require(self._native_identity(snapshot.stream, name) == (snapshot.identity, snapshot.origin),
                    "SOURCE_POOL_LOCKED_NATIVE_IDENTITY_CHANGED")
            self.counts["locked_native_identity_replays"] += 1
        return snapshot.raw

    def _original_replay(self, held, replay):
        # Only the exact unchanged consumer owns this synchronous window. It
        # still runs every original named-path/fstat/final-path/raw/EOF check.
        # No validated fact survives the call; external lease access is unchanged.
        self._admission_access()
        require(replay is self.custody.HeldFiles.replay, "SOURCE_POOL_EXACT_ORIGINAL_REPLAY_REQUIRED")
        with self.lock:
            require(self._replay_window is None, "SOURCE_POOL_REPLAY_WINDOW_ALREADY_ACTIVE")
            self._check_scope(acquiring=False)
            selected = {}
            for name, row in held.rows.items():
                lease = row[0]
                require(type(lease) is SourceLease and lease.pool is self and lease.key == name and not lease.closed,
                        "SOURCE_POOL_REPLAY_EXACT_LIVE_LEASE_REQUIRED")
                entry = self.entries.get(name)
                require(entry is not None and self.claims.get(lease.claim) == name and lease.claim in entry["claims"],
                        "SOURCE_POOL_LIVE_OWNERSHIP_REQUIRED")
                self._locked_bytes(entry, name)
                selected[lease.claim] = (name, entry, entry.get("read_locked"))
            self._replay_window = (threading.get_ident(), self.scope, selected)
            self.counts["bounded_replay_calls"] += 1
            try:
                result = work_call("validation_execution", replay, held)
            finally:
                self._replay_window = None
                self._check_scope(acquiring=False)
                for claim, (name, entry, snapshot) in selected.items():
                    require(self.entries.get(name) is entry and entry.get("read_locked") is snapshot and
                            self.claims.get(claim) == name and claim in entry["claims"],
                            "SOURCE_POOL_REPLAY_CLAIM_GENERATION_CHANGED")
                    self._locked_bytes(entry, name)
            self.counts["bounded_replay_normal_exits"] += 1
            return result

    def acquire_candidate(self, *, candidate, name, scope):
        retained = False
        try:
            self._admission_access()
            with self.lock:
                self.counts["native_candidate_opens_seen"] += 1
                self.counts["max_observed_crt_fd"] = max(self.counts["max_observed_crt_fd"], candidate.fileno())
                self.counts["peak_pool_streams_including_candidate"] = max(
                    self.counts["peak_pool_streams_including_candidate"], len(self.entries) + 1)
                self._check_scope(scope)
                require(name in self.refs, "SOURCE_POOL_REF_NOT_IN_EXACT_ALLOWLIST")
                entry = self.entries.get(name)
                unchanged_locked_entry = entry is not None and entry.get("read_locked") is not None
                if unchanged_locked_entry:
                    self._locked_bytes(entry, name)
                    require(self._native_identity(candidate, name) == (entry["identity"], entry["origin"]),
                            "SOURCE_POOL_FRESH_CANDIDATE_NOT_SAME_ORIGINAL")
                    candidate.close()
                    self.counts["duplicate_candidates_closed"] += 1
                    self.counts["lease_hits"] += 1
                elif entry is None:
                    raw, identity, origin = self._probe(candidate, name)
                    if os.name == "nt":
                        stream = _open_read_locked_source(self.physical_path(name))
                        try:
                            self.counts["peak_pool_streams_including_candidate"] = max(
                                self.counts["peak_pool_streams_including_candidate"], len(self.entries) + 2)
                            self.counts["max_observed_crt_fd"] = max(self.counts["max_observed_crt_fd"], stream.fileno())
                            locked_raw, locked_identity, locked_origin = self._probe(stream, name)
                            require(origin is not None and (identity, origin, raw) == (locked_identity, locked_origin, locked_raw),
                                    "SOURCE_POOL_LOCK_NOT_SAME_ORIGINAL")
                            ref = self.refs[name]
                            snapshot = _LockedSnapshot(stream, locked_raw, (name, ref["bytes"], ref["sha256"]),
                                                       locked_identity, locked_origin, _locked_descriptor(stream), self.scope)
                            entry = {"stream": stream, "raw": locked_raw, "identity": locked_identity,
                                     "origin": locked_origin, "claims": set(), "read_locked": snapshot}
                        except BaseException:
                            stream.close()
                            raise
                        self.counts["read_locked_unique_streams"] += 1
                    else:
                        entry = {"stream": candidate, "raw": raw, "identity": identity, "origin": origin, "claims": set()}
                        retained = True
                    self.entries[name] = entry
                    self.counts["unique_streams_retained"] += 1
                else:
                    raw, identity, origin = self._probe(candidate, name)
                    held_raw, held_identity, held_origin = self._probe(entry["stream"], name)
                    require((identity, origin, raw) == (held_identity, held_origin, held_raw) ==
                            (entry["identity"], entry["origin"], entry["raw"]), "SOURCE_POOL_FRESH_CANDIDATE_NOT_SAME_ORIGINAL")
                    candidate.close()
                    self.counts["duplicate_candidates_closed"] += 1
                    self.counts["lease_hits"] += 1
                self.counts["fresh_candidates_checked"] += 1
                # Adding a verified duplicate claim does not change any existing
                # holder fingerprint. New entries and releases still invalidate.
                if not unchanged_locked_entry:
                    self._claim_change()
                self.next_claim += 1
                claim = self.next_claim
                entry["claims"].add(claim)
                self.claims[claim] = name
                self.counts["peak_retained_unique_files"] = max(self.counts["peak_retained_unique_files"], len(self.entries))
                self.counts["peak_active_leases"] = max(self.counts["peak_active_leases"], len(self.claims))
                return SourceLease(self, name, claim)
        finally:
            if not retained and not candidate.closed:
                candidate.close()

    def _lease_entry(self, name, claim):
        if not self._replay_claim(name, claim, self.entries.get(name)):
            self._check_scope(acquiring=False)
        require(self.claims.get(claim) == name and claim in self.entries[name]["claims"], "SOURCE_POOL_LIVE_OWNERSHIP_REQUIRED")
        return self.entries[name]

    def _retire_claim_facts(self, name, claim):
        # The original release owns this claim and lock. Retired facts can never be reused.
        window = self._admission_windows.get(threading.get_ident())
        if window is None or not window["valid"]:
            return
        affected = tuple((key, fact) for key, fact in window["facts"].items()
            if any(member == name and row[0].claim == claim for member, row, *_ in fact[4]))
        if not affected:
            return
        try:
            self._admission_state(window)
            checked = set()
            for key, (held, replay, fingerprint, containers, bindings) in affected:
                require(self._validation_fingerprint(held, replay) == fingerprint,
                        "SOURCE_POOL_ADMISSION_VALIDATED_FACT_CHANGED")
                for member, row, entry, snapshot, ref in bindings:
                    if id(entry) in checked:
                        continue
                    checked.add(id(entry))
                    require(self._native_identity(snapshot.stream, member) == (snapshot.identity, snapshot.origin),
                            "SOURCE_POOL_ADMISSION_NATIVE_EXIT_CHANGED")
                    self.counts["admission_native_exit_checks"] += 1
                    require(self.entries.get(member) is entry and entry.get("read_locked") is snapshot,
                            "SOURCE_POOL_ADMISSION_RETAINED_ENTRY_CHANGED")
            self._check_scope(acquiring=False)
        except BaseException:
            self._invalidate_admission_window(window)
            raise
        finally:
            for key, fact in affected:
                if window["facts"].get(key) is fact:
                    window["facts"].pop(key)

    def _release(self, name, claim):
        self._admission_access()
        with self.lock:
            # Cleanup authenticates ownership before touching the named path.
            # A failed named-origin check must never strand an owned descriptor.
            require(os.getpid() == self.scope.pid, "SOURCE_POOL_PROCESS_CHANGED")
            entry = self.entries.get(name)
            require(entry is not None and self.claims.get(claim) == name and claim in entry["claims"],
                    "SOURCE_POOL_LIVE_OWNERSHIP_REQUIRED")
            try:
                self._check_scope(acquiring=False)
                self._retire_claim_facts(name, claim)
                if len(entry["claims"]) == 1:
                    if entry.get("read_locked") is not None:
                        self._locked_bytes(entry, name)
                    self._probe(entry["stream"], name)
            finally:
                self._claim_change()
                entry["claims"].remove(claim)
                del self.claims[claim]
                if not entry["claims"]:
                    try:
                        entry["stream"].close()
                    finally:
                        self.counts["last_lease_streams_closed"] += 1
                        del self.entries[name]

    def snapshot(self):
        with self.lock:
            return {"state": self.state, "pid": self.scope.pid, "lifetime_id": self.scope.lifetime_id,
                    "active": self.state == "active", "normalclosed": self.state == "closed" and not self.entries and not self.claims,
                    "live_leases": len(self.claims), "retained_unique_files": len(self.entries),
                    "metrics_scope": "this pool only; unpooled streams and whole-process FD count not observed", **self.counts}

    @property
    def stats(self):
        return self.snapshot()

    def close(self):
        self._admission_access()
        with self.lock:
            self._claim_change()
            if self.state == "closed":
                return self.snapshot()
            self._check_scope(acquiring=False)
            self.state = "closing"
            require(not self.claims and not self.entries, "SOURCE_POOL_LIVE_LEASES_PREVENT_CLOSED_SUCCESS")
            self.state = "closed"
            return self.snapshot()


class LeaseExitStack(ExitStack):
    def __init__(self, *, pool, root, paths):
        super().__init__()
        self.pool, self.root, self.paths, self.index = pool, Path(root), tuple(paths), 0

    def enter_context(self, candidate):
        try:
            require(self.index < len(self.paths), "SOURCE_POOL_UNDECLARED_STACK_CONTEXT")
            name = self.paths[self.index]
            self.index += 1
            require(same_source_path(candidate.name, self.pool.physical_path(name)), "SOURCE_POOL_STACK_PATH_CHANGED")
            lease = self.pool.acquire_candidate(candidate=candidate, name=name, scope=self.pool.scope)
            self.callback(lease.close)
            return lease
        except BaseException:
            if not candidate.closed:
                candidate.close()
            raise


def authority_held_files_adapter(*, pool, original_class):
    """Adapt physical I/O only; original enter/replay/observations/exit execute."""
    original_replay = original_class.replay
    class AuthoritySourceLeaseFiles(original_class):
        def __setattr__(self, name, value):
            require(not (self.__dict__.get("_source_description") is not None
                         and name in ("rows", "raw", "paths", "root", "stack", "_source_description")),
                    "SOURCE_POOL_ADMITTED_DESCRIPTION_IMMUTABLE")
            super().__setattr__(name, value)

        def __delattr__(self, name):
            require(not (self.__dict__.get("_source_description") is not None
                         and name in ("rows", "raw", "paths", "root", "stack", "_source_description")),
                    "SOURCE_POOL_ADMITTED_DESCRIPTION_IMMUTABLE")
            super().__delattr__(name)

        def _seal_source_description(self):
            if self.__dict__.get("_source_description") is not None:
                return
            # Original construction is complete at its final replay. Copies remove
            # the mutable construction dictionaries, including any borrowed aliases.
            self.rows = MappingProxyType(dict(self.rows))
            self.raw = MappingProxyType(dict(self.raw))
            fingerprint = pool._validation_fingerprint(self, original_replay)[0]
            bindings = tuple((name, row[0], row[0].claim, pool.entries[name],
                pool.entries[name]["read_locked"], pool.refs[name], tuple(sorted(pool.refs[name].items())))
                for name, row in self.rows.items())
            self._source_description = _AdmittedHolderDescription(self.rows, self.raw,
                self.paths, self.root, self.stack, fingerprint, bindings)

        def __init__(self, root, paths):
            super().__init__(native_io_path(root), paths)
            if pool.eligible(self.root, self.paths):
                # Original __init__ made an empty ExitStack, owning no resource.
                self.stack = LeaseExitStack(pool=pool, root=self.root, paths=self.paths)

        def __enter__(self):
            if pool.artifact_layout is None or not same_source_path(self.root, pool.root):
                return super().__enter__()
            try:
                # Original __enter__/replay/exit and Native checks run on each
                # declared local physical object. Only dictionary keys keep the
                # original logical namespace used by untouched owning contracts.
                for name in self.paths:
                    ref = pool.artifact_layout.local_ref(name)
                    path = pool.physical_path(name)
                    held = original_class(path.parent, (path.name,))
                    if name in pool.refs:
                        held.stack = LeaseExitStack(pool=pool, root=pool.root, paths=(name,))
                    current = ExitStack.enter_context(self.stack, held)
                    raw = current.raw[path.name]
                    if name not in pool.refs:
                        require(len(raw) == ref["bytes"] and hashlib.sha256(raw).hexdigest() == ref["sha256"],
                                "INSTALLED_ARTIFACT_ORIGINAL_DEPENDENCY_PIN_CHANGED:" + name)
                    self.rows[name] = current.rows[path.name]
                    self.raw[name] = raw
                self.replay()
                return self
            except BaseException:
                self.stack.close()
                raise

        def replay(self):
            return work_call("validation", self._source_original_replay)

        def _source_original_replay(self):
            if (os.name == "nt" and original_class is getattr(pool.custody, "HeldFiles", None) and type(self.stack) is LeaseExitStack and
                    self.stack.pool is pool):
                self._seal_source_description()
                return pool._validated_original_replay(self, original_replay)
            return work_call("validation_execution", original_replay, self)

        def observations(self):
            rows = super().observations()
            # Only the Win32 I/O prefix is representational. Native origin,
            # descriptor, identity, bytes and hashes are the original values.
            return [{**row, "path": str(logical_source_path(row["path"]))} for row in rows]
    return AuthoritySourceLeaseFiles
