"""One original objects-only archive, independent per-component publication heads.

Only the dedicated MAS data prefix is inspected. No source/latest directory,
mutable pointer, overwrite, rename, deletion or second Store is introduced.
"""
from __future__ import annotations

import os
import copy
from contextlib import ExitStack
import threading
from pathlib import Path

from eco_service_intake_candidate.file_custody import HeldFiles, no_reparse, relative
from new_model_execution_candidate_r1.archive import _Archive as OriginalArchive, DATA_PREFIXES, _json_record_if_declared
from .inputs import WORKSPACE, canonical, document, need, pin

PUBLICATION_SCHEMA = "mas-current-design-component-publication/0.1-source"


class _ScopedHeads:
    """One original-Owner inventory; no view survives its native close."""
    def __init__(self, archive, policy_sha256):
        self.archive, self.policy_sha256 = archive, policy_sha256
        self.stack, self.active = ExitStack(), False
        self.folder = archive.root / DATA_PREFIXES["objects"]

    @staticmethod
    def _identity(info):
        return info.st_dev, info.st_ino, info.st_nlink, info.st_mode, info.st_mtime_ns

    def _names(self):
        with os.scandir(self.folder) as entries:
            return tuple(sorted(entry.name for entry in entries))

    def __enter__(self):
        need(threading.get_ident() == self.archive.thread, "ARCHIVE_ORIGINAL_OWNER_THREAD_REQUIRED")
        try:
            self.folder = no_reparse(self.folder)
            self.directory = self._identity(self.folder.stat()) if self.folder.exists() else None
            self.names = () if self.directory is None else self._names()
            publications = {}
            for name in self.names:
                need(len(name) == 69 and name.endswith(".json") and all(c in "0123456789abcdef" for c in name[:-5]),
                     "ARCHIVE_UNEXPECTED_MEMBER_NAME")
                held = self.stack.enter_context(HeldFiles(self.folder, [name]))
                raw = held.raw[name]
                raw_pin = pin(raw)
                need(raw_pin["sha256"] == name[:-5], "ARCHIVE_CONTENT_ADDRESSED_BYTES_DRIFT")
                row = _json_record_if_declared(raw)
                if type(row) is dict and row.get("schema_version") == PUBLICATION_SCHEMA and row.get("policy_sha256") == self.policy_sha256:
                    need(row.get("fixture_only") is self.archive.fixture, "PUBLICATION_FIXTURE_PROMOTION_FORBIDDEN")
                    ref = {"relative_path": DATA_PREFIXES["objects"] + name, **raw_pin}
                    self.archive.read(ref)
                    publications[ref["sha256"]] = (ref, row)
            self._heads = component_heads(publications)
            self.active = True
            return self
        except BaseException as primary:
            try:
                self.stack.__exit__(type(primary), primary, primary.__traceback__)
            except BaseException as cleanup:
                raise primary from cleanup
            raise

    def check(self, archive):
        need(self.active and self.archive is archive and threading.get_ident() == archive.thread,
             "ARCHIVE_EXACT_ACTIVE_HEAD_READ_REQUIRED")

    def heads(self):
        self.check(self.archive)
        return copy.deepcopy(self._heads)

    def current(self, component):
        self.check(self.archive)
        return copy.deepcopy(self._heads.get(component))

    def _finish_directory(self):
        folder = no_reparse(self.folder)
        if self.directory is None:
            need(not folder.exists(), "ARCHIVE_DIRECTORY_CHANGED_DURING_HEAD_READ")
            return
        before = self._identity(folder.stat())
        names = self._names()
        after = self._identity(no_reparse(folder).stat())
        need(before == after == self.directory and names == self.names,
             "ARCHIVE_DIRECTORY_OR_MEMBERS_CHANGED_DURING_HEAD_READ")

    def __exit__(self, kind, error, tb):
        self.active = False
        close_error = None
        try:
            self.stack.__exit__(kind, error, tb)
        except BaseException as failure:
            close_error = failure
        if error is not None:
            if close_error is not None:
                raise error from close_error
            return False
        try:
            self._finish_directory()
        except BaseException as final_error:
            if close_error is not None:
                raise close_error from final_error
            raise
        if close_error is not None:
            raise close_error
        return False


def component_heads(publications):
    """Validate every component chain; reject cross-wall predecessors and forks."""
    grouped = {}
    for token, (ref, row) in publications.items():
        need(token == ref["sha256"] and row.get("schema_version") == PUBLICATION_SCHEMA
             and type(row.get("component_id")) is str and bool(row["component_id"])
             and type(row.get("wall_unique_id")) is str and bool(row["wall_unique_id"]), "MULTIWALL_PUBLICATION_IDENTITY_REQUIRED")
        grouped.setdefault(row["component_id"], {})[token] = (ref, row)
    need(len(grouped) <= 3, "MULTIWALL_FOURTH_PUBLICATION_COMPONENT_FORBIDDEN")
    walls, heads = {}, {}
    for component, records in grouped.items():
        roots, predecessors = [], set()
        for token, (_, row) in records.items():
            wall = row["wall_unique_id"]
            need(component not in walls or walls[component] == wall, "MULTIWALL_COMPONENT_WALL_CHANGED")
            walls[component] = wall
            previous = row.get("previous_publication_ref")
            if previous is None:
                need(row.get("predecessor_kind") == "BASELINE", "MULTIWALL_PUBLICATION_BASELINE_REQUIRED")
                roots.append(token)
            else:
                need(previous["sha256"] in records and records[previous["sha256"]][0] == previous,
                     "MULTIWALL_CROSS_COMPONENT_OR_MISSING_PREDECESSOR")
                need(row.get("predecessor_kind") == "accepted_owner_publication", "MULTIWALL_EXPLICIT_PREDECESSOR_KIND_REQUIRED")
                predecessors.add(previous["sha256"])
        current = set(records) - predecessors
        need(len(roots) == len(current) == 1, "MULTIWALL_PUBLICATION_CHAIN_FORK_OR_AMBIGUITY")
        cursor, seen = next(iter(current)), set()
        while cursor not in seen:
            seen.add(cursor)
            previous = records[cursor][1].get("previous_publication_ref")
            if previous is None:
                break
            cursor = previous["sha256"]
        need(len(seen) == len(records) and cursor == roots[0], "MULTIWALL_PUBLICATION_CHAIN_DISCONTINUITY")
        heads[component] = records[next(iter(current))]
    need(len(set(walls.values())) == len(walls), "MULTIWALL_ONE_WALL_CANNOT_HAVE_TWO_COMPONENTS")
    return heads


class _Archive(OriginalArchive):
    def scoped_heads(self, policy_sha256):
        return _ScopedHeads(self, policy_sha256)

    def put(self, raw, *, kind="objects", token=None):
        need(threading.get_ident() == self.thread, "ARCHIVE_ORIGINAL_OWNER_THREAD_REQUIRED")
        value = _json_record_if_declared(raw)
        need(self.fixture or type(value) is not dict or value.get("fixture_only") is not True,
             "FIXTURE_CANNOT_ENTER_NORMAL_ARCHIVE")
        p = pin(raw)
        name = self._name(kind, p["sha256"] if token is None else token)
        need(kind == "objects" and (token is None or token == p["sha256"]), "CONTENT_ADDRESSED_ARCHIVE_REQUIRED")
        ref = {"relative_path": name, **p}
        target = no_reparse(self.root / relative(name))
        if target.exists():
            need(self.read(ref) == raw, "IMMUTABLE_ARCHIVE_BYTES_CONFLICT")
            return ref
        no_reparse(target.parent)
        permit = None
        if not self.fixture:
            from .guard import permit_archive_output
            permit = permit_archive_output(target, raw)
            permit.__enter__()
        try:
            target.parent.mkdir(parents=True, exist_ok=True)
            no_reparse(target.parent)
            with target.open("xb") as stream:
                need(os.fstat(stream.fileno()).st_nlink == 1, "ARCHIVE_SINGLE_HARDLINK_REQUIRED")
                stream.write(raw)
                self.writes += 1
                stream.flush()
                os.fsync(stream.fileno())
            need(self.read(ref) == raw, "ARCHIVE_EXCLUSIVE_RAW_READBACK")
            return ref
        finally:
            if permit is not None:
                permit.__exit__(None, None, None)

    def heads(self, policy_sha256):
        folder = no_reparse(self.root / DATA_PREFIXES["objects"])
        if not folder.exists():
            return {}
        publications = {}
        with os.scandir(folder) as entries:
            names = sorted(entry.name for entry in entries)
        for name in names:
            need(len(name) == 69 and name.endswith(".json") and all(c in "0123456789abcdef" for c in name[:-5]),
                 "ARCHIVE_UNEXPECTED_MEMBER_NAME")
            rel = DATA_PREFIXES["objects"] + name
            path = self.root / rel
            with HeldFiles(path.parent, [path.name]) as held:
                raw = held.raw[path.name]
                raw_pin = pin(raw)
                need(raw_pin["sha256"] == name[:-5], "ARCHIVE_CONTENT_ADDRESSED_BYTES_DRIFT")
            row = _json_record_if_declared(raw)
            if type(row) is dict and row.get("schema_version") == PUBLICATION_SCHEMA and row.get("policy_sha256") == policy_sha256:
                need(row.get("fixture_only") is self.fixture, "PUBLICATION_FIXTURE_PROMOTION_FORBIDDEN")
                ref = {"relative_path": rel, **raw_pin}
                self.read(ref)
                publications[ref["sha256"]] = (ref, row)
        return component_heads(publications)

    def current(self, policy_sha256, component_id):
        return self.heads(policy_sha256).get(component_id)

    def publish(self, publication, *, expected_previous_ref):
        previous = self.current(publication["policy_sha256"], publication["component_id"])
        need((previous[0] if previous else None) == expected_previous_ref, "MULTIWALL_PUBLICATION_PREDECESSOR_CONFLICT")
        need(publication.get("previous_publication_ref") == expected_previous_ref
             and publication.get("predecessor_kind") == ("accepted_owner_publication" if previous else "BASELINE"),
             "MULTIWALL_PUBLICATION_EXPLICIT_PREDECESSOR_REQUIRED")
        heads = self.heads(publication["policy_sha256"])
        need(publication["component_id"] in heads or len(heads) < 3, "MULTIWALL_FOURTH_PUBLICATION_COMPONENT_FORBIDDEN")
        for component, (_, row) in heads.items():
            need(component == publication["component_id"] or row["wall_unique_id"] != publication["wall_unique_id"],
                 "MULTIWALL_ONE_WALL_CANNOT_HAVE_TWO_COMPONENTS")
        return self.put(canonical(publication))


def archive_source_fixture(*, fixture_root):
    root = no_reparse(Path(fixture_root))
    marker = document((root / "FIXTURE_BOUNDARY.json").read_bytes())
    need(root.is_absolute() and root.is_dir() and not root.is_relative_to(WORKSPACE)
         and marker.get("fixture_only") is True and marker.get("fixture_id") == root.name,
         "EXPLICIT_EXTERNAL_ARCHIVE_FIXTURE_REQUIRED")
    return _Archive(root, fixture=True)
