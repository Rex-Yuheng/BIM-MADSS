"""Finite worker-local mechanical permits inside the original audit guard.

No audit hook, Owner, queue or authority is installed here.  The existing guard
calls allows_event; without an active exact permit it returns False unchanged.
"""
from contextlib import contextmanager
import hashlib
import os
from pathlib import Path
import stat
import threading

_LOCAL = threading.local()


@contextmanager
def owned_window(permit):
    from .portable_owner_binding_r1 import PortableMechanicalPermit, need
    need(type(permit) is PortableMechanicalPermit and permit._active,
         "PORTABLE_EXACT_MECHANICAL_PERMIT_REQUIRED")
    need(getattr(_LOCAL, "permit", None) is None, "PORTABLE_NESTED_IO_WINDOW_REFUSED")
    _LOCAL.permit = permit
    try:
        yield
    finally:
        _LOCAL.permit = None


def _checked_rename(permit, source, target):
    from .portable_owner_binding_r1 import guarded, fingerprint, need
    expected_target, expected_bytes, expected_sha = permit._renames[source]
    need(target == expected_target and source not in permit._renamed and not os.path.lexists(target),
         "PORTABLE_EXACT_CREATE_ONLY_FREEZE_RENAME_REQUIRED")
    path = guarded(source)
    before = path.stat()
    need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1, "PORTABLE_FREEZE_PARTIAL_SINGLE_LINK_REQUIRED")
    digest, count = hashlib.sha256(), 0
    with path.open("rb") as stream:
        descriptor = os.fstat(stream.fileno())
        need(fingerprint(before) == fingerprint(descriptor), "PORTABLE_PARTIAL_NATIVE_DRIFT")
        while True:
            raw = stream.read(min(64 * 1024, max(1, permit._binding.selected["limits"]["raw_reservation_bytes"] // 4)))
            if not raw:
                break
            count += len(raw)
            need(count <= expected_bytes, "PORTABLE_PARTIAL_LENGTH_CHANGED")
            digest.update(raw)
        need(fingerprint(before) == fingerprint(os.fstat(stream.fileno())) == fingerprint(guarded(path).stat()),
             "PORTABLE_PARTIAL_NATIVE_DRIFT")
    need((count, digest.hexdigest()) == (expected_bytes, expected_sha), "PORTABLE_PARTIAL_ORIGINAL_PIN_CHANGED")
    guarded(target, missing=True)
    permit._renamed.add(source)


def allows_event(event, args):
    """True only for one already Root-authorized exact mechanical filesystem event."""
    permit = getattr(_LOCAL, "permit", None)
    if permit is None:
        return False
    from .portable_owner_binding_r1 import guarded, native, need
    if event not in ("open", "os.mkdir", "os.rename"):
        return False
    if event == "open":
        if not args or not isinstance(args[0], (str, bytes, os.PathLike)):
            return False
        mode, flags = args[1], args[2] if len(args) > 2 and type(args[2]) is int else 0
        writing = (type(mode) is str and any(c in mode for c in "wax+")) or flags & (os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND)
        if not writing:
            return False
    permit._mechanical_replay()  # Captured native scope only; no Owner/Store call.
    if event == "os.mkdir":
        path = native(os.fsdecode(args[0]))
        need(path in permit._directories and all(fd in (None, -1) for fd in args[2:]),
             "PORTABLE_UNDECLARED_DIRECTORY_REFUSED")
        guarded(path, missing=True)
        return True
    if event == "os.rename":
        need(len(args) >= 2 and all(fd in (None, -1) for fd in args[2:]), "PORTABLE_RENAME_DIRFD_REFUSED")
        source, target = native(os.fsdecode(args[0])), native(os.fsdecode(args[1]))
        need(source in permit._renames, "PORTABLE_UNDECLARED_RENAME_REFUSED")
        _checked_rename(permit, source, target)
        return True
    path = native(os.fsdecode(args[0]))
    need(path in permit._outputs and path not in permit._opened and not os.path.lexists(path),
         "PORTABLE_UNDECLARED_OR_REPEATED_OUTPUT_REFUSED")
    allow_rw = permit._outputs[path]
    need(mode in (("x", "x+") if allow_rw else ("x",))
         and flags & (os.O_CREAT | os.O_EXCL) == (os.O_CREAT | os.O_EXCL)
         and bool(flags & os.O_RDWR) is allow_rw
         and not flags & (os.O_TRUNC | os.O_APPEND | getattr(os, "O_TEMPORARY", 0)),
         "PORTABLE_EXCLUSIVE_OUTPUT_MODE_REQUIRED")
    guarded(path, missing=True)
    permit._opened.add(path)
    return True
