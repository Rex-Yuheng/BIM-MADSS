"""Original-owner content-addressed data archive; no Store or release writer.

Normal roots are fixed in the registered policy. Fixture roots are explicit,
repository-external and never selected by a normal HTTP request. Failed files
are retained; this module has no deletion, rename or replacement operation.
"""
from contextlib import ExitStack
import copy
import os
from pathlib import Path
import threading

from eco_service_intake_candidate.file_custody import HeldFiles, no_reparse, relative
from .inputs import WORKSPACE, PREFIX, canonical, document, pin, need

DATA_PREFIX = PREFIX + "current_design_data_r1/"
DATA_PREFIXES = {"objects": DATA_PREFIX + "objects/"}


def _json_record_if_declared(raw):
    """Keep admitted opaque evidence bytes; strictly parse JSON object records.

    The original source-use evidence includes a Markdown contract. Content
    addressing does not change that evidence into JSON or confer qualification.
    A record which declares JSON object/array syntax must still parse exactly.
    """
    pin(raw)
    return document(raw) if raw.lstrip().startswith((b"{", b"[")) else None


class _Archive:
    def __init__(self, root, *, fixture=False):
        root = no_reparse(Path(root))
        # Sandboxed external Temp paths can exceed MAX_PATH when the exact
        # repository-relative data sink is exercised. Preserve that same sink
        # under an explicit native long-path spelling; do not shorten/grant it.
        if fixture and os.name == "nt" and not str(root).startswith("\\\\?\\"):
            root = Path("\\\\?\\" + str(root))
        self.root, self.fixture = no_reparse(root), fixture
        self.thread = threading.get_ident()
        self.stack, self.held, self.raws = ExitStack(), [], {}
        self._raw_pins = {}
        self.writes = 0

    def _name(self, kind, token):
        need(kind in DATA_PREFIXES and type(token) is str and len(token) == 64
             and all(c in "0123456789abcdef" for c in token), "BOUNDED_ARCHIVE_ID_REQUIRED")
        return DATA_PREFIXES[kind] + token + ".json"

    def read(self, ref):
        raw = self._read_retained(ref)
        self.replay()
        return raw

    def read_many(self, refs):
        """One ordered Source-only read; no value escapes before native replay."""
        need(type(refs) in (list, tuple), "EXACT_ORDERED_ARCHIVE_REFS_REQUIRED")
        self.replay()
        try:
            values = [self._read_retained(ref) for ref in refs]
        except BaseException as primary:
            try:
                self.replay()
            except BaseException as cleanup:
                raise primary from cleanup
            raise
        self.replay()
        return values

    def _read_retained(self, ref):
        need(type(ref) is dict and set(ref) == {"relative_path", "bytes", "sha256"}, "EXACT_ARCHIVE_REF_REQUIRED")
        name = relative(ref["relative_path"]).as_posix()
        need(Path(name).parent.as_posix() + "/" == DATA_PREFIXES["objects"]
             and Path(name).name == ref["sha256"] + ".json", "ARCHIVE_REF_OUTSIDE_FIXED_CONTENT_PREFIX")
        if name not in self.raws:
            target = self.root / name
            held = self.stack.enter_context(HeldFiles(target.parent, [target.name]))
            self.held.append(held)
            self.raws[name] = held.raw[target.name]
        raw = self.raws[name]
        verified = self._raw_pins.get(name)
        if verified is None or verified[0] is not raw:
            verified = raw, pin(raw)
            self._raw_pins[name] = verified
        need(verified[1] == {key: ref[key] for key in ("bytes", "sha256")}, "ARCHIVE_RAW_PIN_DRIFT")
        return raw

    def put(self, raw, *, kind="objects", token=None):
        need(threading.get_ident() == self.thread, "ARCHIVE_ORIGINAL_OWNER_THREAD_REQUIRED")
        value = _json_record_if_declared(raw)
        need(self.fixture or type(value) is not dict or value.get("fixture_only") is not True,
             "FIXTURE_CANNOT_ENTER_NORMAL_ARCHIVE")
        p = pin(raw)
        name = self._name(kind, p["sha256"] if token is None else token)
        if kind == "objects":
            need(token is None or token == p["sha256"], "CONTENT_ADDRESSED_ARCHIVE_REQUIRED")
        ref = {"relative_path": name, **p}
        target = no_reparse(self.root / relative(name))
        if target.exists():
            need(self.read(ref) == raw, "IMMUTABLE_ARCHIVE_BYTES_CONFLICT")
            return ref
        no_reparse(target.parent)
        if self.fixture:
            target.parent.mkdir(parents=True, exist_ok=True)
            permit = None
        else:
            from .guard import permit_archive_output
            permit = permit_archive_output(target, raw)
            permit.__enter__()
            target.parent.mkdir(parents=True, exist_ok=True)
        try:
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

    def request(self, request_sha256):
        name = self._name("objects", request_sha256)
        target = no_reparse(self.root / name)
        need(target.is_file(), "CURRENT_DESIGN_REQUEST_ARCHIVE_NOT_FOUND")
        with HeldFiles(target.parent, [target.name]) as held:
            raw = held.raw[target.name]
            ref = {"relative_path": name, **pin(raw)}
        record = document(self.read(ref))
        need(record.get("schema_version") == "mas-unified-env-request/1.1-source-candidate",
             "REQUEST_ARCHIVE_IDENTITY_REQUIRED")
        return ref, record

    def current(self, policy_sha256):
        """Unique predecessor-chain head, never file-mtime or latest inference.

        This inspects only MAS-owned append-only data, never a source/release
        directory. The original owner must separately replay result admission.
        """
        folder = no_reparse(self.root / DATA_PREFIXES["objects"])
        if not folder.exists():
            return None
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
                need(pin(raw)["sha256"] == name[:-5], "ARCHIVE_CONTENT_ADDRESSED_BYTES_DRIFT")
            record = _json_record_if_declared(raw)
            if type(record) is dict and record.get("schema_version") == "mas-current-design-immutable-publication/0.1-source" and record.get("policy_sha256") == policy_sha256:
                need(record.get("fixture_only") is self.fixture, "PUBLICATION_FIXTURE_PROMOTION_FORBIDDEN")
                ref = {"relative_path": rel, **pin(raw)}
                self.read(ref)
                publications[ref["sha256"]] = (ref, record)
        if not publications:
            return None
        roots, predecessors = [], set()
        for token, (_, record) in publications.items():
            previous = record.get("previous_publication_ref")
            if previous is None:
                need(record.get("predecessor_kind") == "BASELINE", "PUBLICATION_BASELINE_REQUIRED")
                roots.append(token)
            else:
                need(previous["sha256"] in publications and publications[previous["sha256"]][0] == previous,
                     "PUBLICATION_PREDECESSOR_MISSING_OR_CHANGED")
                predecessors.add(previous["sha256"])
        heads = set(publications) - predecessors
        need(len(roots) == len(heads) == 1, "PUBLICATION_CHAIN_FORK_OR_AMBIGUITY")
        cursor, seen = next(iter(heads)), set()
        while cursor not in seen:
            seen.add(cursor)
            previous = publications[cursor][1].get("previous_publication_ref")
            if previous is None:
                break
            cursor = previous["sha256"]
        need(len(seen) == len(publications) and cursor == roots[0], "PUBLICATION_CHAIN_CYCLE_OR_DISCONTINUITY")
        return publications[next(iter(heads))]

    def publish(self, publication, *, expected_previous_ref):
        previous = self.current(publication["policy_sha256"])
        need((previous[0] if previous else None) == expected_previous_ref, "CURRENT_PUBLICATION_PREDECESSOR_CONFLICT")
        need(publication.get("previous_publication_ref") == expected_previous_ref and
             publication.get("predecessor_kind") == ("accepted_owner_publication" if previous else "BASELINE"),
             "CURRENT_PUBLICATION_EXPLICIT_PREDECESSOR_REQUIRED")
        return self.put(canonical(publication))

    def replay(self):
        for held in self.held:
            held.replay()

    def close(self):
        self.stack.close()


def archive_source_fixture(*, fixture_root):
    root = no_reparse(Path(fixture_root))
    marker = document((root / "FIXTURE_BOUNDARY.json").read_bytes())
    need(root.is_absolute() and root.is_dir() and not root.is_relative_to(WORKSPACE)
         and marker.get("fixture_only") is True and marker.get("fixture_id") == root.name,
         "EXPLICIT_EXTERNAL_ARCHIVE_FIXTURE_REQUIRED")
    return _Archive(root, fixture=True)
