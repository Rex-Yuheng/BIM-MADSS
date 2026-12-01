"""Fixed Python 3.13 JSON-stdio reader. No listener, owner, Store or Host.

Normal positive reads call common_base_read_r2.read_member. There is no fixture
API, path/root option, latest selector or caller-supplied qualification here.
"""
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import stat
import sys

RUNTIME = ".bounded/mas_product_integrated_closure_r1/product_runtime_r1"
HERE = RUNTIME + "/dynamo/material_library_client_r1/"
PRIMITIVE = {"relative_path": RUNTIME + "/mas/path_b_start_freeze_r1/inputs.py", "bytes": 28226,
    "sha256": "83fcbc373303afb41c92e303fa6e61a897f2c4307b19eadc286b97ca90bbb9a2"}
SOURCE_LOCK = {'relative_path': '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/dynamo/material_library_client_r1/READ_SOURCE_LOCK_R1.json', 'bytes': 13051, 'sha256': '7d9ff5063cf176aeca9e5ec180aff4b09e7b03e24d199f0076b23f09a73eef68'}
CORE_PIN = {'relative_path': '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/dynamo/material_library_client_r1/contracts.py', 'bytes': 19106, 'sha256': '831f0a7e897e132197e23e0a57182ba24eb2462e0e1addd9f35179022d15ab34'}


def need(value, reason):
    if not value:
        raise ValueError(reason)


def _stat(value):
    return value.st_dev, value.st_ino, value.st_nlink, value.st_size, value.st_mtime_ns


def _entry_file(root, expected_sha):
    path = Path(os.path.abspath(__file__))
    need(path.relative_to(root).as_posix() == HERE + "bridge_cli.py", "CLIENT_FIXED_STDIO_SOURCE_PATH_REQUIRED")
    for part in (path, *path.parents):
        value = part.lstat()
        need(not part.is_symlink() and not getattr(value, "st_file_attributes", 0) & 0x400,
             "CLIENT_STDIO_SOURCE_REPARSE_REFUSED")
    before = path.lstat()
    need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1, "CLIENT_STDIO_SOURCE_SINGLE_HARDLINK_REQUIRED")
    stream = path.open("rb")
    raw = stream.read()
    need(hashlib.sha256(raw).hexdigest() == expected_sha and
         _stat(before) == _stat(os.fstat(stream.fileno())) == _stat(path.lstat()), "CLIENT_STDIO_EXECUTED_SOURCE_PIN_MISMATCH")
    return stream, path, _stat(before)


class NormalReadSession:
    def __init__(self, reader, core, source_replay):
        self.reader, self.core, self.source_replay = reader, core, source_replay
        self.gate, self.views, self.catalog = None, [], None

    def describe(self):
        if self.gate is None:
            # This is exactly the existing Root scoped-read seam, not a new
            # engineering/Host authority or a scientific execution permission.
            from new_model_execution_candidate_r1.admission import load_common_base_read_binding
            self.gate = load_common_base_read_binding()
        self.gate.replay()
        receipt = self.gate.receipt()
        self.core.need(self.core.CONSUMER_USE in receipt["allowed_consumer_uses"],
            "COMMON_BASE_ENGINEERING_READ_USE_NOT_ADMITTED")
        self.source_replay()
        base = receipt["base_binding"]
        return {"base_binding": base, "base_identity_sha256": self.core.digest(base),
            "allowed_member_record_ids": receipt["allowed_member_record_ids"],
            "consumer_use": self.core.CONSUMER_USE,
            "read_admission_refs": {key: receipt[key] for key in ("root_read_admission_ref", "runtime_vector_ref")}}

    def open(self, package_id, expected_base_sha256):
        descriptor = self.describe()
        self.core.need(package_id == descriptor["base_binding"]["package_id"] and
            expected_base_sha256 == descriptor["base_identity_sha256"], "CLIENT_SELECTED_PACKAGE_NOT_EXACT_ADMITTED_BINDING")
        if self.catalog is None:
            from common_base_read_r2 import read_member
            try:
                for member_id in descriptor["allowed_member_record_ids"]:
                    view = read_member(member_id, ("identity", "physical", "environment"), self.core.CONSUMER_USE)
                    self.views.append(view)
                self.catalog = self.core.catalog_from_retained(self.views)
            except BaseException:
                for view in reversed(self.views):
                    view.close()
                self.views = []
                raise
        self.replay(self.catalog["catalog_sha256"])
        return self.catalog

    def replay(self, expected_catalog_sha256):
        self.core.need(self.catalog is not None and expected_catalog_sha256 == self.catalog["catalog_sha256"],
            "CLIENT_EXPECTED_RETAINED_CATALOG_HASH_REQUIRED")
        self.gate.replay()
        for view in self.views:
            view.replay()
        self.source_replay()
        return {"catalog_sha256": self.catalog["catalog_sha256"], "retained_original_handles_replayed": True}

    def close(self):
        for view in reversed(self.views):
            view.close()
        self.views = []
        if self.gate is not None:
            self.gate.close()
            self.gate = None


def main():
    need(len(sys.argv) == 4 and sys.argv[1:3] == ["--stdio", "--source-sha"], "CLIENT_FIXED_STDIO_INVOCATION_REQUIRED")
    need(sys.version_info[:2] == (3, 13), "CLIENT_PYTHON_313_REQUIRED")
    root = Path(os.path.abspath(__file__)).parents[5]
    entry, entry_path, entry_state = _entry_file(root, sys.argv[3])
    primitive_stream, reader, session = None, None, None
    try:
        primitive_path = root / PRIMITIVE["relative_path"]
        for part in (primitive_path, *primitive_path.parents):
            value = part.lstat()
            need(not part.is_symlink() and not getattr(value, "st_file_attributes", 0) & 0x400, "CLIENT_READ_PRIMITIVE_REPARSE")
        primitive_stream = primitive_path.open("rb")
        primitive_raw = primitive_stream.read()
        need(len(primitive_raw) == PRIMITIVE["bytes"] and hashlib.sha256(primitive_raw).hexdigest() == PRIMITIVE["sha256"]
             and primitive_path.stat().st_nlink == 1, "CLIENT_READ_PRIMITIVE_PIN_REQUIRED")
        import types
        primitive = types.ModuleType("_mas_client_read_custody")
        primitive.__file__ = str(primitive_path)
        exec(compile(primitive_raw, str(primitive_path), "exec"), primitive.__dict__)
        entry_native = primitive._native(entry.fileno())
        primitive_native = primitive._native(primitive_stream.fileno())
        reader = primitive.RetainedEvidence(root)
        reader.read(PRIMITIVE)
        lock = json.loads(reader.read(SOURCE_LOCK))
        need(lock["schema_version"] == "mas-revit-client-read-source-lock/1.0-source" and
             lock["scope"] == "finite_import_sources_not_release_or_admission", "CLIENT_READ_SOURCE_LOCK_SHAPE")
        for ref in lock["files"]:
            reader.read(ref)
        core = types.ModuleType("_mas_client_read_contracts")
        core.__file__ = str(root / CORE_PIN["relative_path"])
        exec(compile(reader.read(CORE_PIN), core.__file__, "exec"), core.__dict__)

        def replay():
            reader.replay()
            need(entry_state == _stat(os.fstat(entry.fileno())) == _stat(entry_path.lstat())
                 and primitive._native(entry.fileno()) == entry_native
                 and primitive._native(primitive_stream.fileno()) == primitive_native,
                 "CLIENT_STDIO_RETAINED_SOURCE_CHANGED")
        replay()
        # All finite local imports are held before loading the normal reader.
        sys.path.insert(0, str(root / RUNTIME / "mas"))
        session = NormalReadSession(reader, core, replay)
        for line in sys.stdin:
            request_id = None
            closing = False
            try:
                request = core.strict(line.encode("utf-8"))
                need(type(request) is dict and request.get("schema_version") == core.BRIDGE,
                     "CLIENT_CLOSED_STDIO_REQUEST_REQUIRED")
                request_id = request["request_id"]
                need(type(request_id) is str and len(request_id) == 32 and
                     all(char in "0123456789abcdef" for char in request_id), "CLIENT_LOCAL_REQUEST_ID_REQUIRED")
                operation = request["operation"]
                keys = {"schema_version", "request_id", "operation"}
                if operation == "describe":
                    need(set(request) == keys, "CLIENT_DESCRIBE_CLOSED_FIELDS")
                    value = session.describe()
                elif operation == "open":
                    need(set(request) == keys | {"package_id", "expected_base_sha256"}, "CLIENT_OPEN_CLOSED_FIELDS")
                    value = session.open(request["package_id"], request["expected_base_sha256"])
                elif operation == "replay":
                    need(set(request) == keys | {"expected_catalog_sha256"}, "CLIENT_REPLAY_CLOSED_FIELDS")
                    value = session.replay(request["expected_catalog_sha256"])
                elif operation == "close":
                    need(set(request) == keys, "CLIENT_CLOSE_CLOSED_FIELDS")
                    session.close()
                    value, closing = {"normal_read_session_closed": True}, True
                else:
                    raise ValueError("CLIENT_UNSUPPORTED_STDIO_OPERATION")
                response = {"schema_version": core.BRIDGE, "request_id": request_id,
                    "status": "available", "value": value, "effects": dict(core.NO_EFFECTS)}
            except Exception as error:
                response = {"schema_version": core.BRIDGE, "request_id": request_id,
                    "status": "unavailable", "reason": str(error), "effects": dict(core.NO_EFFECTS)}
            sys.stdout.write(core.canonical(response).decode("utf-8") + "\n")
            sys.stdout.flush()
            if closing:
                break
        return 0
    finally:
        if session is not None:
            session.close()
        if reader is not None:
            reader.close()
        if primitive_stream is not None:
            primitive_stream.close()
        entry.close()


if __name__ == "__main__":
    raise SystemExit(main())
