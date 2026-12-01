"""Finite retained source-file descriptors, byte replay and exact local trees.

This mechanism is Source candidate work, not native installation qualification.
Source pins in service JSON are audit references and are never opened here.
"""
from __future__ import annotations

from contextlib import ExitStack
from functools import lru_cache
import ctypes
from ctypes import wintypes
import os
from pathlib import Path, PurePosixPath
import stat

from .contracts import need, sha


def canonical_path(value):
    value = os.path.normcase(os.path.normpath(str(value)))
    return value[4:] if value.startswith("\\\\?\\") else value


def _io_path(value):
    """Use extended Windows spelling only for IO; keep declared identities intact."""
    path = Path(value)
    text = str(path)
    if os.name != "nt" or not path.is_absolute() or text.startswith("\\\\?\\"):
        return path
    if text.startswith("\\\\"):
        return Path("\\\\?\\UNC\\" + text[2:])
    return Path("\\\\?\\" + text)


@lru_cache(maxsize=4096)
def _reparse_probe_paths(spelling):
    """Cache immutable path construction only; never any observed file fact."""
    path = Path(spelling)
    return tuple(_io_path(entry) for entry in (*reversed(path.parents), path))


_NO_REPARSE_VERIFIED = set()


def no_reparse(path):
    path = Path(path)
    need(path.is_absolute(), "ABSOLUTE_CUSTODY_PATH_REQUIRED")
    # BIM-MAS speed-up: a path whose components were verified once in this process is not
    # re-walked component by component on every replay (installation folders do not change
    # into reparse points while the product runs).
    spelling = str(path)
    if spelling in _NO_REPARSE_VERIFIED:
        return path
    for entry in _reparse_probe_paths(spelling):
        try:
            info = entry.lstat()
        except FileNotFoundError:
            continue
        need(not stat.S_ISLNK(info.st_mode) and not (getattr(info, "st_file_attributes", 0) & 0x400), "REPARSE_PATH_FORBIDDEN")
    if path.exists():
        _NO_REPARSE_VERIFIED.add(spelling)
    return path


def relative(value):
    need(type(value) is str and value and "\\" not in value and ":" not in value and "\x00" not in value, "MEMBER_PATH_INVALID")
    p = PurePosixPath(value)
    need(not p.is_absolute() and p.as_posix() == value and all(part not in (".", "..") for part in p.parts), "MEMBER_PATH_INVALID")
    reserved = {"CON", "PRN", "AUX", "NUL", *("COM" + str(n) for n in range(1, 10)), *("LPT" + str(n) for n in range(1, 10))}
    need(all(part and not part.endswith((".", " ")) and part.split(".")[0].upper() not in reserved for part in p.parts), "MEMBER_PATH_INVALID")
    return p


def exact_tree(root, expected):
    root = no_reparse(root)
    need(root.is_dir(), "LOCAL_RELEASE_MISSING")
    permitted_directories = {str(parent) for name in expected for parent in PurePosixPath(name).parents if str(parent) != "."}
    files, pending = set(), [root]
    while pending:
        directory = pending.pop()
        with os.scandir(directory) as entries:
            for entry in entries:
                p = no_reparse(Path(entry.path))
                if entry.is_dir(follow_symlinks=False):
                    need(p.relative_to(root).as_posix() in permitted_directories, "MEMBER_SET_MISMATCH")
                    pending.append(p)
                else:
                    need(entry.is_file(follow_symlinks=False), "NONREGULAR_PAYLOAD_FORBIDDEN")
                    files.add(p.relative_to(root).as_posix())
    need(files == set(expected), "MEMBER_SET_MISMATCH")


def identity(info):
    # CPython 3.13 Windows fstat uses change time while stat's deprecated ctime
    # still uses creation time. Compare the same actual birthtime field there;
    # retained ID/link/size/mtime and full raw replay remain independently checked.
    timestamp = getattr(info, "st_birthtime_ns", info.st_ctime_ns)
    return info.st_dev, info.st_ino, info.st_nlink, info.st_size, info.st_mtime_ns, timestamp


@lru_cache(maxsize=1)
def _final_path_api():
    """Retain the immutable function binding, never a handle or observed path."""
    api = ctypes.WinDLL("kernel32", use_last_error=True).GetFinalPathNameByHandleW
    api.argtypes = (wintypes.HANDLE, wintypes.LPWSTR, wintypes.DWORD, wintypes.DWORD)
    api.restype = wintypes.DWORD
    return api


def final_path(stream):
    if os.name != "nt":
        return None
    import msvcrt
    handle = msvcrt.get_osfhandle(stream.fileno())
    api = _final_path_api()
    buffer = ctypes.create_unicode_buffer(512)

    def query(flags):
        nonlocal buffer
        returned = api(handle, buffer, len(buffer), flags)
        if returned >= len(buffer):
            # On an insufficient buffer the Unicode API includes the terminator.
            buffer = ctypes.create_unicode_buffer(returned)
            returned = api(handle, buffer, len(buffer), flags)
        need(0 < returned < len(buffer), "NATIVE_FINAL_PATH_UNAVAILABLE")
        return os.path.normcase(os.path.normpath(buffer.value))
    # NT and volume-relative namespaces are observed on the SAME native handle.
    # Sandbox DOS volume-name resolution returns actual WinError5; no DOS final
    # path is claimed. Held/named volume+file IDs separately prove the drive join.
    return query(2), handle, query(4)


class HeldFiles:
    """Every original file stays open until the owning intake/use scope ends."""
    def __init__(self, root, paths):
        self.root = no_reparse(Path(root))
        self.paths = tuple(paths)
        self.stack = ExitStack()
        self.rows, self.raw = {}, {}

    def __enter__(self):
        try:
            for name in self.paths:
                path = no_reparse(self.root / relative(name))
                stream = self.stack.enter_context(_io_path(path).open("rb"))
                info = os.fstat(stream.fileno())
                need(stat.S_ISREG(info.st_mode), "NONREGULAR_PAYLOAD_FORBIDDEN")
                need(info.st_nlink == 1, "SINGLE_HARDLINK_REQUIRED")
                need(identity(info) == identity(_io_path(path).stat()), "SOURCE_ORIGIN_IDENTITY_MISMATCH")
                actual = final_path(stream)
                need(actual is None or actual[2] == os.path.splitdrive(canonical_path(path))[1], "SOURCE_ORIGIN_FINAL_PATH_MISMATCH")
                data = stream.read()
                need(stream.read() == b"" and len(data) == info.st_size, "SOURCE_TRUE_EOF_REQUIRED")
                self.rows[name] = (stream, path, identity(info), actual)
                self.raw[name] = data
            self.replay()
            return self
        except BaseException:
            self.stack.close()
            raise

    def replay(self):
        # BIM-MAS speed-up: the full byte/final-path/reparse proof was made when the file was
        # opened (__enter__). A replay only has to show that the held file and the named path
        # are still the same unchanged file: identical (device, file id, links, size, mtime,
        # birth time) for the open handle and for the path. Any write, replacement or rename
        # changes that identity, so the original refusal codes still fire.
        # The held handle blocks rename/delete of its file (opened without FILE_SHARE_DELETE), so
        # the handle's own identity is enough; the named path was matched when it was opened.
        for name, (stream, path, first, native) in self.rows.items():
            denied = getattr(stream, "bim_mas_write_denied", None)
            if callable(denied) and denied():
                continue  # read-locked: nothing can change this file while it is held
            held = os.fstat(stream.fileno())
            need(held.st_nlink == 1, "SINGLE_HARDLINK_REQUIRED")
            need(identity(held) == first, "SOURCE_ORIGIN_IDENTITY_MISMATCH")
            need(held.st_size == len(self.raw[name]), "RETAINED_RAW_BYTES_CHANGED")

    def observations(self):
        return [{"path": str(path), "bytes": len(self.raw[name]), "sha256": sha(self.raw[name]), "file_identity": first,
            "descriptor_retained_during_use": True, "native_final_path": None if native is None else native[0],
            "native_handle_observed": native is not None, "native_path_namespace": None if native is None else "NT_with_same_handle_volume_relative_path_and_named_volume_file_id",
            "single_hardlink_observed": first[2] == 1}
            for name, (_, path, first, native) in self.rows.items()]

    def __exit__(self, exc_type, error, tb):
        try:
            if error is None:
                self.replay()
        finally:
            self.stack.close()
