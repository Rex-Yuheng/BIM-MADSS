"""Finite Windows native custody for a separately Root-selected local transfer.

No file is opened at import. No deletion, replacement, scan, broker or Store.
Producer FDs remain held. Stage child files are verified and normally closed
before the Windows directory rename; receiver files are newly acquired against
the exact stage native identity and original byte pin. No continuous stage-file
FD custody across directory rename is claimed.
"""
import ctypes
from ctypes import wintypes
import hashlib
import msvcrt
import os
from pathlib import Path
import stat


class NativeCustodyError(RuntimeError):
    pass


def require(condition, reason):
    if not condition:
        raise NativeCustodyError(reason)


def logical(path):
    value = os.fspath(path)
    require(type(value) is str and bool(value) and "\x00" not in value, "NATIVE_PATH_REQUIRED")
    require(not value.startswith(("\\\\?\\", "\\\\.\\")), "LOGICAL_PATH_MUST_NOT_BE_DEVICE_NAMESPACE")
    path = Path(value)
    require(path.is_absolute() and path.drive and str(path.drive).endswith(":"), "LOCAL_ABSOLUTE_DRIVE_PATH_REQUIRED")
    require(".." not in path.parts, "PATH_PARENT_TRAVERSAL_REFUSED")
    return Path(os.path.abspath(path))


def key(path):
    return os.path.normcase(str(logical(path)))


def native(path):
    return "\\\\?\\" + str(logical(path))


def within(path, root):
    path, root = logical(path), logical(root)
    require(path != root and root in path.parents, "PATH_OUTSIDE_EXACT_SELECTED_ROOT")
    return path


def original_stat(info):
    return {"device": info.st_dev, "inode": info.st_ino, "nlink": info.st_nlink,
            "size": info.st_size, "mtime_ns": info.st_mtime_ns}


class _FileTime(ctypes.Structure):
    _fields_ = [("low", wintypes.DWORD), ("high", wintypes.DWORD)]


class _Information(ctypes.Structure):
    _fields_ = [("attributes", wintypes.DWORD), ("created", _FileTime),
                ("accessed", _FileTime), ("written", _FileTime),
                ("volume", wintypes.DWORD), ("size_high", wintypes.DWORD),
                ("size_low", wintypes.DWORD), ("links", wintypes.DWORD),
                ("index_high", wintypes.DWORD), ("index_low", wintypes.DWORD)]


def _api():
    require(os.name == "nt", "WINDOWS_NATIVE_CUSTODY_REQUIRED")
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.CreateFileW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD,
                                  wintypes.LPVOID, wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE]
    kernel.CreateFileW.restype = wintypes.HANDLE
    kernel.GetFileInformationByHandle.argtypes = [wintypes.HANDLE, ctypes.POINTER(_Information)]
    kernel.GetFileInformationByHandle.restype = wintypes.BOOL
    kernel.CloseHandle.argtypes = [wintypes.HANDLE]
    kernel.CloseHandle.restype = wintypes.BOOL
    kernel.MoveFileExW.argtypes = [wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.DWORD]
    kernel.MoveFileExW.restype = wintypes.BOOL
    return kernel


def _open_handle(path, *, directory=False, create=False, share=7):
    # FILE_SHARE_READ|WRITE|DELETE retains the same file across selected rename;
    # each later read still rejects changed original bytes or identity.
    access = 0x80 if directory else (0xC0000000 if create else 0x80000000)
    flags = 0x00200000 | (0x02000000 if directory else 0x08000000)
    handle = _api().CreateFileW(native(path), access, share, None, 1 if create else 3, flags, None)
    if handle == ctypes.c_void_p(-1).value:
        raise ctypes.WinError(ctypes.get_last_error())
    return handle


def _information(handle):
    result = _Information()
    if not _api().GetFileInformationByHandle(handle, ctypes.byref(result)):
        raise ctypes.WinError(ctypes.get_last_error())
    require(not result.attributes & 0x400, "NATIVE_REPARSE_POINT_REFUSED")
    return {"volume_serial": int(result.volume),
            "file_index": int(result.index_high) << 32 | int(result.index_low),
            "nlink": int(result.links), "size": int(result.size_high) << 32 | int(result.size_low),
            "last_write_time": int(result.written.high) << 32 | int(result.written.low),
            "attributes": int(result.attributes)}


def _close_handle(handle):
    if not _api().CloseHandle(handle):
        error = ctypes.WinError(ctypes.get_last_error())
        error.native_close_failed = True
        raise error


def _native_object(info):
    return {name: info[name] for name in ("volume_serial", "file_index", "nlink", "attributes")}


def _named_information(path, *, directory=False):
    handle = _open_handle(path, directory=directory)
    try:
        return _information(handle)
    finally:
        _close_handle(handle)


def no_reparse(path):
    """Only the explicit path and ancestors, never directory enumeration."""
    path = logical(path)
    for ancestor in reversed((path, *path.parents)):
        info = os.lstat(native(ancestor))
        require(not getattr(info, "st_file_attributes", 0) & 0x400, "PATH_REPARSE_POINT_REFUSED")
    return path


class HeldDirectory:
    def __init__(self, path, expected=None, *, allow_selected_rename=False):
        self.path = no_reparse(path)
        # Existing source/Mode/receiver ancestors cannot be renamed out from
        # under a checked namespace. Only the selected stage subtree needs
        # delete sharing for its one later directory promotion.
        self.handle = _open_handle(self.path, directory=True, share=7 if allow_selected_rename else 3)
        self.closed = False
        try:
            info = os.stat(native(self.path))
            require(stat.S_ISDIR(info.st_mode), "SELECTED_DIRECTORY_REQUIRED")
            self.identity = original_stat(info)
            self.native_identity = _information(self.handle)
            require(self.native_identity["attributes"] & 0x10, "NATIVE_DIRECTORY_REQUIRED")
            if expected is not None:
                require(self.identity == expected["identity"] and self.native_identity == expected["native_identity"],
                        "ROOT_SELECTED_DIRECTORY_IDENTITY_CHANGED")
            self.replay()
        except BaseException:
            self.close()
            raise

    def replay(self):
        require(not self.closed, "CLOSED_DIRECTORY_CUSTODY_CANNOT_REVIVE")
        no_reparse(self.path)
        info = original_stat(os.stat(native(self.path)))
        require((info["device"], info["inode"]) == (self.identity["device"], self.identity["inode"]),
                "DIRECTORY_PHYSICAL_IDENTITY_CHANGED")
        require(_native_object(_information(self.handle)) == _native_object(self.native_identity), "RETAINED_DIRECTORY_CHANGED")
        require(_native_object(_named_information(self.path, directory=True)) == _native_object(self.native_identity),
                "NAMED_DIRECTORY_DIFFERENT_FROM_RETAINED_HANDLE")

    def rebind_after_selected_rename(self, path):
        self.path = logical(path)
        self.replay()

    def receipt(self):
        self.replay()
        return {"path": self.path.as_posix(), "identity": original_stat(os.stat(native(self.path))),
                "native_identity": _information(self.handle)}

    def close(self):
        if not self.closed:
            self.closed = True
            _close_handle(self.handle)


class HeldFile:
    def __init__(self, path, pin, expected=None, *, create=False):
        self.path = logical(path)
        no_reparse(self.path.parent)
        self.fd = None
        self.closed = False
        self.pin = dict(pin)
        self.sealed = not create
        # Original files deny other writers/deleters. A new stage file allows
        # the selected directory rename, but still denies another writer.
        handle = _open_handle(self.path, create=create, share=5 if create else 1)
        try:
            flags = os.O_BINARY | (os.O_RDWR if create else os.O_RDONLY)
            self.fd = msvcrt.open_osfhandle(int(handle), flags)
        except BaseException:
            _close_handle(handle)
            raise
        try:
            info = os.fstat(self.fd)
            require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1, "ORDINARY_SINGLE_LINK_FILE_REQUIRED")
            self.identity = original_stat(info)
            self.native_identity = _information(msvcrt.get_osfhandle(self.fd))
            require(self.native_identity["nlink"] == 1 and not self.native_identity["attributes"] & 0x10,
                    "NATIVE_SINGLE_LINK_ORDINARY_FILE_REQUIRED")
            if expected is not None:
                require(self.identity == expected["identity"] and self.native_identity == expected["native_identity"],
                        "ROOT_SELECTED_SOURCE_IDENTITY_CHANGED")
            self.replay(hash_bytes=not create)
        except BaseException:
            self.close()
            raise

    def _identity_replay(self):
        require(not self.closed and self.fd is not None, "CLOSED_FILE_CUSTODY_CANNOT_REVIVE")
        no_reparse(self.path)
        fd = original_stat(os.fstat(self.fd))
        named = original_stat(os.stat(native(self.path)))
        require(fd == named and fd["nlink"] == 1, "NAMED_FILE_DIFFERENT_FROM_RETAINED_FD")
        held_native = _information(msvcrt.get_osfhandle(self.fd))
        require(held_native == _named_information(self.path) and held_native["nlink"] == 1,
                "NAMED_FILE_DIFFERENT_FROM_NATIVE_RETAINED_HANDLE")
        if self.sealed:
            require(fd == self.identity and held_native == self.native_identity, "SEALED_FILE_IDENTITY_CHANGED")
        else:
            require((fd["device"], fd["inode"]) == (self.identity["device"], self.identity["inode"]),
                    "CREATED_FILE_PHYSICAL_IDENTITY_CHANGED")

    def replay(self, *, hash_bytes=True):
        self._identity_replay()
        if hash_bytes:
            require(self.sealed, "UNSEALED_CREATED_FILE_CANNOT_BE_READ_AS_ORIGINAL")
            os.lseek(self.fd, 0, os.SEEK_SET)
            digest, size = hashlib.sha256(), 0
            while True:
                block = os.read(self.fd, 1024 * 1024)
                if not block:
                    break
                size += len(block)
                require(size <= self.pin["bytes"], "ORIGINAL_BYTE_COUNT_EXCEEDED")
                digest.update(block)
            require(size == self.pin["bytes"] and digest.hexdigest() == self.pin["sha256"], "ORIGINAL_EOF_HASH_MISMATCH")
            self._identity_replay()

    def read_metadata(self, maximum_bytes):
        require(self.sealed and self.pin["bytes"] <= maximum_bytes, "BOUNDED_EXACT_METADATA_REQUIRED")
        self._identity_replay()
        os.lseek(self.fd, 0, os.SEEK_SET)
        blocks, digest, size = [], hashlib.sha256(), 0
        while True:
            block = os.read(self.fd, min(1024 * 1024, maximum_bytes + 1 - size))
            if not block:
                break
            size += len(block)
            require(size <= maximum_bytes and size <= self.pin["bytes"], "METADATA_EXCEEDS_EXACT_BOUND")
            digest.update(block)
            blocks.append(block)
        require(size == self.pin["bytes"] and digest.hexdigest() == self.pin["sha256"], "METADATA_TRUE_EOF_HASH_MISMATCH")
        self._identity_replay()
        return b"".join(blocks)

    def copy_into(self, destination):
        require(self.sealed and not destination.sealed, "EXACT_SOURCE_AND_NEW_DESTINATION_REQUIRED")
        self._identity_replay()
        destination._identity_replay()
        require(os.fstat(destination.fd).st_size == 0, "CREATED_DESTINATION_MUST_STILL_BE_EMPTY")
        os.lseek(self.fd, 0, os.SEEK_SET)
        digest, size = hashlib.sha256(), 0
        while True:
            block = os.read(self.fd, 1024 * 1024)
            if not block:
                break
            digest.update(block)
            size += len(block)
            require(size <= self.pin["bytes"], "SOURCE_EXCEEDS_EXACT_SELECTED_BYTES")
            view = memoryview(block)
            while view:
                written = os.write(destination.fd, view)
                require(written > 0, "INCOMPLETE_NATIVE_DESTINATION_WRITE")
                view = view[written:]
        require(size == self.pin["bytes"] and digest.hexdigest() == self.pin["sha256"], "SOURCE_TRUE_EOF_HASH_MISMATCH")
        os.fsync(destination.fd)
        self._identity_replay()
        destination.identity = original_stat(os.fstat(destination.fd))
        destination.native_identity = _information(msvcrt.get_osfhandle(destination.fd))
        destination.sealed = True
        destination.replay()

    def rebind_after_selected_rename(self, path):
        require(self.sealed, "ONLY_SEALED_ORIGINAL_STAGE_FILE_CAN_REBIND")
        self.path = logical(path)
        self.replay()

    def receipt(self):
        self.replay()
        return {"path": self.path.as_posix(), "bytes": self.pin["bytes"], "sha256": self.pin["sha256"],
                "identity": self.identity, "native_identity": self.native_identity,
                "original_bytes_EOF_hash_and_retained_named_replay": True}

    def close(self):
        if not self.closed:
            self.closed = True
            if self.fd is not None:
                try:
                    os.close(self.fd)
                except BaseException as error:
                    error.native_close_failed = True
                    raise
                self.fd = None


def require_absent(path, retained_ancestors):
    """Native OPEN_EXISTING failure2/3 plus retained ancestor replay only."""
    for directory in retained_ancestors:
        directory.replay()
    try:
        handle = _open_handle(path, directory=True)
    except OSError as error:
        require(getattr(error, "winerror", None) in (2, 3), "TARGET_ABSENCE_NOT_ESTABLISHED")
    else:
        try:
            raise NativeCustodyError("EXACT_TARGET_ALREADY_EXISTS_NO_RETRY_OR_OVERWRITE")
        finally:
            _close_handle(handle)
    for directory in retained_ancestors:
        directory.replay()


def make_directory_new(path, retained_ancestors, *, allow_selected_rename=False):
    require_absent(path, retained_ancestors)
    no_reparse(logical(path).parent)
    os.mkdir(native(path))
    return HeldDirectory(path, allow_selected_rename=allow_selected_rename)


def promote_directory_once(stage, receiver, retained_ancestors):
    stage.replay()
    require_absent(receiver, retained_ancestors)
    with_parent = _named_information(logical(receiver).parent, directory=True)
    require(stage.native_identity["volume_serial"] == with_parent["volume_serial"], "SAME_VOLUME_PROMOTION_REQUIRED")
    # Zero flags: neither REPLACE_EXISTING nor COPY_ALLOWED. Existing destination
    # is an error even if it appears after the preceding native absence replay.
    if not _api().MoveFileExW(native(stage.path), native(receiver), 0):
        raise ctypes.WinError(ctypes.get_last_error())
    stage.promoted_to = logical(receiver)
    stage.rebind_after_selected_rename(receiver)
