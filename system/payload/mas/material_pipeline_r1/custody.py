"""Selected original-file leases: exact path, scope, bytes and native identity."""
from __future__ import annotations

from dataclasses import dataclass
import hashlib
import importlib
import os
from pathlib import Path
import stat
import threading

from .contracts import FileRef, need


def native_path(path):
    path = Path(path)
    need(path.is_absolute(), 'EXACT_NATIVE_ABSOLUTE_PATH_REQUIRED')
    text = os.path.normpath(str(path))
    if os.name == 'nt' and not text.startswith('\\\\?\\'):
        text = '\\\\?\\UNC\\' + text[2:] if text.startswith('\\\\') else '\\\\?\\' + text
    return Path(text)


def no_reparse(path):
    path = native_path(path)
    for parent in (path, *path.parents):
        info = parent.lstat()
        need(not stat.S_ISLNK(info.st_mode) and not getattr(info, 'st_file_attributes', 0) & 0x400,
             'NATIVE_REPARSE_PATH_FORBIDDEN')
    return path


def fingerprint(info):
    return info.st_dev, info.st_ino, info.st_nlink, info.st_size, info.st_mtime_ns


@dataclass(frozen=True)
class NativeOrigin:
    namespace: str
    ref: FileRef
    source_origin: Path
    expected_identity: tuple | None = None

    def __post_init__(self):
        need(type(self.namespace) is str and self.namespace and Path(self.source_origin).is_absolute(),
             'EXACT_SCOPED_SOURCE_ORIGIN_REQUIRED')


class NativeReadLease:
    def __init__(self, origin, broker, metrics, *, read_protected=False):
        need(type(read_protected) is bool, 'EXPLICIT_NATIVE_READ_PROTECTION_REQUIRED')
        self.origin, self.broker, self.metrics = origin, broker, metrics
        self.fd, self.handle, self.closed = None, None, False
        self._protected_stream = None
        self._io_lock = threading.RLock()
        self.reservation = broker.file_lease()
        try:
            self.path = no_reparse(origin.source_origin)
            before = self.path.lstat()
            if read_protected:
                # Reuse the qualified process-local Windows primitive, not a
                # second pool. This is the original lease's only FD/HANDLE.
                need(os.name == 'nt', 'NATIVE_READ_PROTECTION_REQUIRES_WINDOWS')
                helper = importlib.import_module('explicit_source_pool_r1')
                expected = Path(__file__).resolve().parents[2] / 'standalone_runtime_r1/explicit_source_pool_r1.py'
                need(Path(helper.__file__).resolve() == expected,
                     'NATIVE_READ_PROTECTION_FIXED_HELPER_ORIGIN_REQUIRED')
                self._protected_stream = helper._open_read_locked_source(self.path)
                need(type(self._protected_stream) is helper._ReadLockedSource,
                     'NATIVE_ORIGINAL_READ_LOCKED_STREAM_REQUIRED')
                self.fd = self._protected_stream.fileno()
            else:
                self.fd = os.open(self.path, os.O_RDONLY | getattr(os, 'O_BINARY', 0))
            self.identity = fingerprint(os.fstat(self.fd))
            if os.name == 'nt':
                import msvcrt
                self.handle = msvcrt.get_osfhandle(self.fd)
            else:
                self.handle = self.fd
            need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and before.st_ino
                 and fingerprint(before) == self.identity and self.handle != -1,
                 'SINGLE_LINK_ORIGINAL_NATIVE_DESCRIPTOR_REQUIRED')
            need(origin.expected_identity is None or self.identity == origin.expected_identity,
                 'ORIGINAL_QUALIFIED_NATIVE_IDENTITY_CHANGED')
            metrics['opens'] += 1
        except BaseException:
            self.close()
            raise

    def _identity(self):
        need(not self.closed, 'NATIVE_READ_LEASE_CLOSED')
        no_reparse(self.path)
        need(fingerprint(self.path.lstat()) == self.identity and fingerprint(os.fstat(self.fd)) == self.identity,
             'ORIGINAL_NATIVE_IDENTITY_CHANGED')
        if os.name == 'nt':
            import msvcrt
            need(msvcrt.get_osfhandle(self.fd) == self.handle, 'ORIGINAL_NATIVE_HANDLE_CHANGED')

    def assert_read_protected(self):
        need(self._protected_stream is not None and not self._protected_stream.closed
             and self._protected_stream.fileno() == self.fd,
             'NATIVE_CONTINUOUS_READ_PROTECTION_REQUIRED')
        self._identity()

    def chunks(self, chunk_size=1024 * 1024):
        need(type(chunk_size) is int and 0 < chunk_size <= 1024 * 1024, 'BOUNDED_STREAM_CHUNK_REQUIRED')
        # Equal-scope Owners may share this exact retained FD. Serialize its
        # seek/read/replay, without replacing its original handle or byte check.
        with self._io_lock:
            self._identity()
            os.lseek(self.fd, 0, os.SEEK_SET)
            total, checksum = 0, hashlib.sha256()
            while True:
                raw = os.read(self.fd, min(chunk_size, self.origin.ref.bytes - total + 1))
                if not raw:
                    break
                total += len(raw)
                need(total <= self.origin.ref.bytes, 'ORIGINAL_MEMBER_LENGTH_CHANGED')
                checksum.update(raw)
                self.metrics['bytes'] += len(raw)
                yield raw
            need((total, checksum.hexdigest()) == (self.origin.ref.bytes, self.origin.ref.sha256),
                 'EXACT_ORIGINAL_BYTES_CHANGED')
            self._identity()
            self.metrics['verified_reads'] += 1

    def read(self):
        return b''.join(self.chunks())

    def replay(self):
        for _ in self.chunks():
            pass

    def close(self):
        with self._io_lock:
            if not self.closed:
                try:
                    if self._protected_stream is not None:
                        self._protected_stream.close()
                        if self.fd is not None:
                            self.metrics['closes'] += 1
                    elif self.fd is not None:
                        os.close(self.fd)
                        self.metrics['closes'] += 1
                finally:
                    self.reservation.close()
                    self.closed = True

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()
