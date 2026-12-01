"""Retain exact dependency bytes and one file handle through a bounded cycle."""
from __future__ import annotations

from contextlib import ExitStack
import os
from pathlib import Path
import stat
import sys

from .core import need, pin


def _native_io_root(root):
    # Keep logical references unchanged; select only the same physical local
    # file through Win32's extended namespace. Validate before normalization.
    path = Path(root)
    need(path.is_absolute() and ".." not in path.parts,
         "OWNER_BRIDGE_ABSOLUTE_NONTRAVERSING_SOURCE_ROOT_REQUIRED")
    if os.name == "nt" and len(path.drive) == 2 and path.drive[0].isalpha() and path.drive[1] == ":":
        return Path("\\\\?\\" + str(path))
    return path


class RetainedFiles:
    def __init__(self, root, references):
        self.root, self.references = Path(root), references
        self._io_root = _native_io_root(root)
        self.raw, self._files = {}, []
        self._source_holder = None

    @staticmethod
    def _identity(value):
        return value.st_dev, value.st_ino, value.st_nlink, value.st_size, value.st_mtime_ns

    def __enter__(self):
        try:
            bridge = sys.modules.get("normal_entry_pool_bridge_r1")
            if bridge is not None:
                self._source_holder = bridge.borrow_retained_source_files(self.root, self.references)
            selected = None if self._source_holder is None else self._source_holder.__enter__()
            for reference in self.references:
                relative = Path(reference["relative_path"])
                need(not relative.is_absolute() and ".." not in relative.parts, "OWNER_BRIDGE_FIXED_RELATIVE_SOURCE_REQUIRED")
                if selected is not None and reference["relative_path"] in selected.raw:
                    name = reference["relative_path"]
                    raw = selected.raw[name]
                    need(pin(raw) == {key: reference[key] for key in ("bytes", "sha256")},
                         "OWNER_BRIDGE_DEPENDENCY_PIN_DRIFT:" + name)
                    self.raw[name] = raw
                    continue
                path = self._io_root / relative
                need(not any(item.is_symlink() or item.is_junction() for item in (path, *path.parents)),
                     "OWNER_BRIDGE_SOURCE_REPARSE_REFUSED")
                before = path.stat()
                stream = path.open("rb")
                self._files.append((path, stream, before, os.fstat(stream.fileno())))
                held = self._files[-1][3]
                need(stat.S_ISREG(held.st_mode) and held.st_nlink == 1, "OWNER_BRIDGE_SINGLE_SOURCE_LINK_REQUIRED")
                raw = stream.read()
                need(pin(raw) == {key: reference[key] for key in ("bytes", "sha256")},
                     "OWNER_BRIDGE_DEPENDENCY_PIN_DRIFT:" + relative.as_posix())
                self.raw[reference["relative_path"]] = raw
            self.replay()
            return self
        except BaseException as primary:
            try:
                self.__exit__(None, None, None)
            except BaseException as cleanup:
                raise primary from cleanup
            raise

    def replay(self):
        if self._source_holder is not None:
            self._source_holder.replay()
        for path, stream, before, held in self._files:
            current, current_held = path.stat(), os.fstat(stream.fileno())
            need(self._identity(before) == self._identity(held) == self._identity(current) == self._identity(current_held)
                 and before.st_ctime_ns == current.st_ctime_ns and held.st_ctime_ns == current_held.st_ctime_ns,
                 "OWNER_BRIDGE_SOURCE_CUSTODY_CHANGED")

    def __exit__(self, kind, error, tb):
        holder, files = self._source_holder, self._files
        self._source_holder, self._files = None, []
        with ExitStack() as closing:
            for _, stream, _, _ in files:
                closing.callback(stream.close)
            if holder is not None:
                closing.callback(holder.__exit__, kind, error, tb)
