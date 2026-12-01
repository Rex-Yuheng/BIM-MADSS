"""One injected broker and one exact shared core; no admission, Store or pool.

The mechanical fixture APIs are explicit. Production delegates only to the
concrete original-Owner binding; that binding must receive an exact current
Root selection/custody wire. A callback or valid package cannot replace it.
"""
from contextlib import ExitStack, nullcontext
from concurrent.futures import Future
from dataclasses import dataclass
import copy
import hashlib
import importlib
import os
from pathlib import Path
import re
import stat
import threading

from material_pipeline_r1.resources import SharedResourceBroker, ResourceUnavailable
from .shared_core import portable_package as core

CORE_PIN = (28506, "6c4d7dc4bd47af5f9c582a755150df36204cd75a43b3f6f12348f8cda1b7afce")
_CORE_KEY, _FIXTURE_KEY, _OWNER_KEY = object(), object(), object()


class PortableUnavailable(ValueError):
    def __init__(self, code, *, retained_paths=()):
        self.code, self.retained_paths = code, tuple(str(path) for path in retained_paths)
        super().__init__(code)


def _need(value, code):
    if not value:
        raise PortableUnavailable(code)


def _native(path):
    text = os.path.abspath(path)
    if os.name == "nt" and not text.startswith("\\\\?\\"):
        text = "\\\\?\\UNC\\" + text[2:] if text.startswith("\\\\") else "\\\\?\\" + text
    return Path(text)


def _guard(path, *, missing=False):
    path = _native(path)
    for part in (*reversed(path.parents), path):
        try:
            info = part.lstat()
        except FileNotFoundError:
            _need(missing, "PORTABLE_OWNED_PATH_MISSING")
            continue
        _need(not stat.S_ISLNK(info.st_mode) and not getattr(info, "st_file_attributes", 0) & 0x400,
              "PORTABLE_REPARSE_REFUSED")
    return path


def _identity(info):
    return info.st_dev, info.st_ino, info.st_nlink, info.st_size, info.st_mtime_ns


def _broker(value):
    _need(type(value) is SharedResourceBroker, "PORTABLE_ORIGINAL_SHARED_BROKER_REQUIRED")
    limits = value.limits
    _need(limits.workers <= 2 and limits.queue <= 4 and limits.writers == 1
          and limits.raw_cache_bytes <= 64 * 1024**2, "PORTABLE_EXISTING_BUDGET_REQUIRED")
    return value


@dataclass(frozen=True)
class ExactPackageSelection:
    """Mechanical parameters only. This record grants no original Owner rights."""
    scope_id: str
    manifest_bytes: int
    manifest_sha256: str
    catalogue_bytes: int
    catalogue_sha256: str
    manifest_limit_bytes: int
    member_limit_bytes: int
    total_limit_bytes: int
    member_limit_count: int
    retained_spool_limit_bytes: int
    fixture_only: bool

    def __post_init__(self):
        _need(type(self.scope_id) is str and bool(self.scope_id) and type(self.fixture_only) is bool,
              "PORTABLE_EXPLICIT_SCOPE_REQUIRED")
        for name in ("manifest_bytes", "catalogue_bytes", "manifest_limit_bytes", "member_limit_bytes",
                     "total_limit_bytes", "member_limit_count", "retained_spool_limit_bytes"):
            _need(type(getattr(self, name)) is int and getattr(self, name) > 0, "PORTABLE_EXPLICIT_POSITIVE_LIMIT_REQUIRED")
        for token in (self.manifest_sha256, self.catalogue_sha256):
            _need(type(token) is str and re.fullmatch(r"[0-9a-f]{64}", token), "PORTABLE_EXACT_SELECTED_PIN_REQUIRED")

    @property
    def manifest_pin(self):
        return {"bytes": self.manifest_bytes, "sha256": self.manifest_sha256}

    @property
    def catalogue_pin(self):
        return {"bytes": self.catalogue_bytes, "sha256": self.catalogue_sha256}


class SelectedSharedCore:
    def __init__(self, *, _key=None):
        _need(_key is _CORE_KEY, "PORTABLE_FIXED_SHARED_CORE_REQUIRED")


def select_shared_core():
    """Select only the vendored exact implementation; no package path import."""
    return SelectedSharedCore(_key=_CORE_KEY)


def _check_core(selected, raw_limit):
    _need(type(selected) is SelectedSharedCore, "PORTABLE_FIXED_SHARED_CORE_REQUIRED")
    expected = Path(__file__).absolute().parent / "shared_core/portable_package.py"
    _need(os.path.normcase(os.path.abspath(core.__file__)) == os.path.normcase(str(expected)),
          "PORTABLE_SHARED_CORE_EXECUTING_ORIGIN_CHANGED")
    path = _guard(expected)
    before = path.stat()
    _need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1, "PORTABLE_SHARED_CORE_SINGLE_LINK_REQUIRED")
    with path.open("rb") as stream:
        descriptor = os.fstat(stream.fileno())
        def observed_pin():
            count, digest = 0, hashlib.sha256()
            while True:
                raw = stream.read(min(64 * 1024, max(1, raw_limit // 4)))
                if not raw:
                    return count, digest.hexdigest()
                count += len(raw)
                digest.update(raw)
        first_pin = observed_pin()
        stream.seek(0)
        _need(observed_pin() == first_pin and _identity(descriptor) == _identity(os.fstat(stream.fileno()))
              == _identity(path.stat()) == _identity(before), "PORTABLE_SHARED_CORE_NATIVE_DRIFT")
    _need(first_pin == CORE_PIN, "PORTABLE_SHARED_CORE_PIN_CHANGED")


def bind_current_owner_portable_adapter(*, original_owner, pipeline_service, selection_ref):
    """Delegate to the selected concrete binding, without inventing a Root row."""
    module = _owner_api()
    binding = module.create_root_portable_owner_binding(original_owner=original_owner,
        pipeline_service=pipeline_service, selection_ref=selection_ref)
    return _production_binding(binding)


def _owner_api():
    name = "material_pipeline_integration_r1.portable_owner_binding_r1"
    try:
        return importlib.import_module(name)
    except ModuleNotFoundError as error:
        if error.name not in {name, "material_pipeline_integration_r1"}:
            raise
        raise PortableUnavailable("PORTABLE_CURRENT_OWNER_SELECTION_AND_NAMESPACE_UNBOUND") from error


def _production_binding(owner_binding, *, shared_broker=None):
    module = _owner_api()
    _need(type(owner_binding) is module.RootPortablePackageOwnerBinding
          and owner_binding.fixture_only is False,
          "PORTABLE_CURRENT_OWNER_SELECTION_AND_NAMESPACE_UNBOUND")
    broker = _broker(owner_binding.shared_broker)
    _need(shared_broker is None or broker is shared_broker, "PORTABLE_SAME_ORIGINAL_BROKER_REQUIRED")
    owner_binding.assert_current()
    return owner_binding


def _permit_window(permit, *, fixture_only):
    if fixture_only:
        _need(permit is None, "PORTABLE_FIXTURE_CANNOT_ACCEPT_PRODUCTION_PERMIT")
        return nullcontext()
    _need(type(permit) is _owner_api().PortableMechanicalPermit,
          "PORTABLE_GENUINE_MECHANICAL_PERMIT_REQUIRED")
    return permit.worker_window()


def _window(broker, amount):
    _broker(broker)
    _need(type(amount) is int and 0 < amount <= broker.limits.raw_cache_bytes,
          "PORTABLE_RAW_RESERVATION_MUST_FIT_EXISTING_BROKER")
    stack = ExitStack()
    try:
        stack.enter_context(broker.raw_bytes(amount))
        stack.enter_context(broker.file_lease())
        stack.enter_context(broker.file_lease())
        return stack
    except BaseException:
        stack.close()
        raise


class PreparedPortable:
    def __init__(self, package, selection, broker, selected_core, raw_bytes, *, owner_binding=None, _key=None):
        _need((_key is _FIXTURE_KEY and selection.fixture_only is True and owner_binding is None)
              or (_key is _OWNER_KEY and selection.fixture_only is False and owner_binding is not None),
              "PORTABLE_EXPLICIT_PREPARATION_KIND_REQUIRED")
        self.fixture_only, self._owner_binding = selection.fixture_only, owner_binding
        self.selection, self.shared_broker, self.selected_core = selection, broker, selected_core
        self.raw_reservation_bytes, self._package = raw_bytes, package
        self._lock, self._active, self._closed, self._sequence = threading.Lock(), 0, False, 0
        self._spool_roots, self._spooled_reserved, self._retained_spools = {}, 0, []
        self._frozen_root = str(package.members.root)
        self._frozen_disk_bytes = package.report["frozen_payload_bytes"]

    def report(self):
        with self._lock:
            _need(not self._closed, "PORTABLE_PREPARATION_RELEASED")
            return copy.deepcopy(self._package.report)


def _prepare(selected_core, selection, input_root, frozen_root, broker, amount, *, fixture_only, owner_binding=None, permit=None):
    _need(type(selection) is ExactPackageSelection and selection.fixture_only is fixture_only,
          "PORTABLE_EXPLICIT_SELECTION_KIND_REQUIRED")
    _broker(broker)
    _need(type(amount) is int and 0 < amount <= broker.limits.raw_cache_bytes,
          "PORTABLE_RAW_RESERVATION_MUST_FIT_EXISTING_BROKER")
    # Root's exact amount remains the upper bound. The core streams to disk;
    # one bounded member/manifest read plus its two copy buffers suffices. Keep
    # this effective window on PreparedPortable for all later origin borrows.
    amount = min(amount, max(selection.manifest_bytes, selection.catalogue_bytes,
                             selection.member_limit_bytes) + 2 * 64 * 1024)
    _need(selection.manifest_bytes <= amount, "PORTABLE_MANIFEST_EXCEEDS_RESERVED_RAW_WINDOW")
    original, frozen = _guard(input_root), _guard(frozen_root, missing=True)
    _need(original.is_dir() and not os.path.lexists(frozen), "PORTABLE_EXPLICIT_NEW_OWNED_FREEZE_REQUIRED")
    try:
        with _window(broker, amount), _permit_window(permit, fixture_only=fixture_only):
            _check_core(selected_core, amount)
            package = core.validate_package(original, selection.manifest_pin, selection.catalogue_pin,
                limits={"manifest_bytes": selection.manifest_limit_bytes, "member_bytes": selection.member_limit_bytes,
                    "total_bytes": selection.total_limit_bytes, "member_count": selection.member_limit_count,
                    "raw_cache_bytes": amount}, frozen_root=frozen)
            _need(package.manifest["fixture_only"] is fixture_only, "PORTABLE_PACKAGE_PREPARATION_KIND_MISMATCH")
            return PreparedPortable(package, selection, broker, selected_core, amount, owner_binding=owner_binding,
                _key=_FIXTURE_KEY if fixture_only else _OWNER_KEY)
    except (PortableUnavailable, ResourceUnavailable):
        raise
    except Exception as error:
        raise PortableUnavailable("PORTABLE_PREPARATION_FAILED:" + str(error), retained_paths=(frozen,)) from error


def submit_portable_prepare(*, selected_core, exact_package_selection, input_root, frozen_root,
                            shared_broker, raw_reservation_bytes, owner_binding=None):
    """Authorize on the original Owner thread, then queue only mechanical work."""
    binding = _production_binding(owner_binding, shared_broker=shared_broker)
    _need(type(exact_package_selection) is ExactPackageSelection and exact_package_selection.fixture_only is False,
          "PORTABLE_PRODUCTION_SELECTION_REQUIRED")
    permit = binding.authorize_prepare(selection=exact_package_selection, input_root=input_root, frozen_root=frozen_root,
        raw_reservation_bytes=raw_reservation_bytes, selected_core_pin={"bytes": CORE_PIN[0], "sha256": CORE_PIN[1]})
    # Validate the exact return class before dispatch, without entering its IO
    # window or invoking any Owner method from the background worker.
    _need(type(permit) is _owner_api().PortableMechanicalPermit, "PORTABLE_GENUINE_MECHANICAL_PERMIT_REQUIRED")
    future = shared_broker.submit_background(_prepare, selected_core, exact_package_selection,
        input_root, frozen_root, shared_broker, raw_reservation_bytes,
        fixture_only=False, owner_binding=binding, permit=permit)
    future._portable_preparation_broker = shared_broker
    return future


def submit_portable_prepare_fixture(*, selected_core, exact_package_selection, input_root, frozen_root,
                                    shared_broker, raw_reservation_bytes):
    """Explicit synthetic mechanism route; never a production fallback."""
    _broker(shared_broker)
    future = shared_broker.submit_background(_prepare, selected_core, exact_package_selection,
        input_root, frozen_root, shared_broker, raw_reservation_bytes, fixture_only=True)
    future._portable_preparation_broker = shared_broker
    return future


class VerifiedOriginBorrow:
    """One retained spool descriptor, exposed only after complete EOF verification.

    Consumer results must not commit dependent use until the callback succeeds.
    Raw chunks are temporary borrows within this same broker reservation; the
    caller must not accumulate them outside its already-owned raw budget.
    """
    def __init__(self, path, stream, expected, amount):
        self._path, self._stream, self._expected, self._amount = path, stream, expected, amount
        self._closed, self._native = False, _identity(os.fstat(stream.fileno()))
        self.bytes, self.sha256 = expected["bytes"], expected["sha256"]
        self.spool_path, self.original_ref = str(path), copy.deepcopy(expected)
        self.complete_core_EOF_verified = True

    def _replay(self):
        _need(not self._closed, "PORTABLE_VERIFIED_BORROW_RELEASED")
        info, descriptor = _guard(self._path).stat(), os.fstat(self._stream.fileno())
        _need(stat.S_ISREG(info.st_mode) and info.st_nlink == 1 and _identity(info) == _identity(descriptor) == self._native,
              "PORTABLE_VERIFIED_SPOOL_NATIVE_DRIFT")

    def _verify_bytes(self):
        self._replay()
        offset, count, digest = self._stream.tell(), 0, hashlib.sha256()
        self._stream.seek(0)
        while True:
            raw = self._stream.read(min(64 * 1024, self._amount))
            if not raw:
                break
            count += len(raw)
            digest.update(raw)
        self._stream.seek(offset)
        _need(count == self.bytes and digest.hexdigest() == self.sha256, "PORTABLE_VERIFIED_SPOOL_BYTES_CHANGED")
        self._replay()

    def read(self, amount):
        _need(type(amount) is int and 0 <= amount <= self._amount, "PORTABLE_BOUNDED_BORROW_READ_REQUIRED")
        self._replay()
        raw = self._stream.read(amount)
        self._replay()
        return raw


def _authorize_origin(prepared, exact_origin, shared_broker, verified_spool_root, owner_binding):
    binding = _production_binding(owner_binding, shared_broker=shared_broker)
    _need(type(prepared) is PreparedPortable and prepared.fixture_only is False
          and prepared.shared_broker is shared_broker and prepared._owner_binding is binding,
          "PORTABLE_SAME_ORIGINAL_OWNER_PREPARATION_REQUIRED")
    origin = copy.deepcopy(exact_origin)
    permit = binding.authorize_origin(prepared=prepared, exact_origin=origin, verified_spool_root=verified_spool_root)
    _need(type(permit) is _owner_api().PortableMechanicalPermit, "PORTABLE_GENUINE_MECHANICAL_PERMIT_REQUIRED")
    return origin, permit


def with_verified_origin(prepared, exact_origin, *, shared_broker, consumer, verified_spool_root=None,
                         owner_binding=None, cancellation=None):
    """Owner-thread synchronous borrow; no worker may re-enter this API."""
    origin, permit = _authorize_origin(prepared, exact_origin, shared_broker, verified_spool_root, owner_binding)
    return _with_verified_origin(prepared, origin, shared_broker=shared_broker, consumer=consumer,
        verified_spool_root=verified_spool_root, cancellation=cancellation, fixture_only=False, permit=permit)


def submit_verified_origin(prepared, exact_origin, *, shared_broker, consumer, verified_spool_root=None,
                           owner_binding=None, cancellation=None):
    """Capture one Owner authorization before using the existing worker queue."""
    origin, permit = _authorize_origin(prepared, exact_origin, shared_broker, verified_spool_root, owner_binding)
    return shared_broker.submit_background(_with_verified_origin, prepared, origin, shared_broker=shared_broker,
        consumer=consumer, verified_spool_root=verified_spool_root, cancellation=cancellation,
        fixture_only=False, permit=permit)


def with_verified_origin_fixture(prepared, exact_origin, *, shared_broker, consumer,
                                 verified_spool_root, cancellation=None):
    return _with_verified_origin(prepared, exact_origin, shared_broker=shared_broker, consumer=consumer,
        verified_spool_root=verified_spool_root, cancellation=cancellation, fixture_only=True)


def _with_verified_origin(prepared, exact_origin, *, shared_broker, consumer,
                          verified_spool_root, cancellation=None, fixture_only, permit=None):
    _broker(shared_broker)
    _need(type(prepared) is PreparedPortable and prepared.fixture_only is fixture_only
          and prepared.shared_broker is shared_broker and callable(consumer), "PORTABLE_SAME_PREPARED_BROKER_AND_KIND_REQUIRED")
    _need(type(exact_origin) is dict and set(exact_origin) == {"namespace", "record_identity", "original_ref"},
          "PORTABLE_EXACT_ORIGIN_REQUIRED")
    amount, path = prepared.raw_reservation_bytes, None
    with prepared._lock:
        _need(not prepared._closed, "PORTABLE_PREPARATION_RELEASED")
        _need(any({key: row[key] for key in exact_origin} == exact_origin for row in prepared._package.locator_entries),
              "PORTABLE_EXACT_ORIGIN_NOT_SELECTED")
        expected = copy.deepcopy(exact_origin["original_ref"])
        _need(type(expected.get("bytes")) is int and expected["bytes"] >= 0
              and type(expected.get("sha256")) is str and re.fullmatch(r"[0-9a-f]{64}", expected["sha256"]),
              "PORTABLE_EXACT_ORIGIN_PIN_REQUIRED")
        _need(prepared._spooled_reserved + expected["bytes"] <= prepared.selection.retained_spool_limit_bytes,
              "PORTABLE_RETAINED_SPOOL_DISK_BUDGET_EXCEEDED")
        prepared._active += 1
        if fixture_only:
            prepared._sequence += 1
        sequence = prepared._sequence
    stream = generator = borrow = None
    charged = False
    try:
        with ExitStack() as cleanup:
            cleanup.enter_context(_window(shared_broker, amount))
            cleanup.enter_context(_permit_window(permit, fixture_only=fixture_only))
            _check_core(prepared.selected_core, amount)
            if cancellation is not None and cancellation.is_set():
                raise PortableUnavailable("PORTABLE_BORROW_CANCELLED_BEFORE_VERIFIED_EXPOSURE")
            root = _guard(verified_spool_root, missing=True)
            if fixture_only:
                path = root / ("origin-%06d-%s.spool" % (sequence, expected["sha256"]))
            else:
                # The Owner reserves a unique exact path before queuing. A
                # worker must never predict another queued borrow's sequence.
                path = _guard(permit.spool_path, missing=True)
                _need(path.parent == root and re.fullmatch(r"origin-[0-9]{6,}-" + expected["sha256"] + r"\.spool", path.name),
                      "PORTABLE_EXACT_AUTHORIZED_SPOOL_PATH_REQUIRED")
            key = os.path.normcase(str(root))
            with prepared._lock:
                if key not in prepared._spool_roots:
                    _need(not os.path.lexists(root), "PORTABLE_NEW_OWNED_SPOOL_ROOT_REQUIRED")
                    root.mkdir(parents=True, exist_ok=False)
                    prepared._spool_roots[key] = _identity(root.stat())[:3]
                _need(_identity(_guard(root).stat())[:3] == prepared._spool_roots[key], "PORTABLE_SPOOL_ROOT_IDENTITY_CHANGED")
                _need(prepared._spooled_reserved + expected["bytes"] <= prepared.selection.retained_spool_limit_bytes,
                      "PORTABLE_RETAINED_SPOOL_DISK_BUDGET_EXCEEDED")
                prepared._spooled_reserved += expected["bytes"]
                charged = True
            stream = cleanup.enter_context(path.open("xb+"))
            count, digest = 0, hashlib.sha256()
            generator = core.stream_origin(prepared._package, exact_origin, min(64 * 1024, max(1, amount // 4)))
            cleanup.callback(generator.close)
            for raw in generator:
                if cancellation is not None and cancellation.is_set():
                    raise PortableUnavailable("PORTABLE_BORROW_CANCELLED_BEFORE_VERIFIED_EXPOSURE", retained_paths=(path,))
                count += len(raw)
                _need(count <= expected["bytes"], "PORTABLE_STREAM_OVERRUN")
                digest.update(raw)
                stream.write(raw)
            # The for-loop must receive actual StopIteration: the exact shared
            # core performs its own final byte/hash check after its last yield.
            _need(count == expected["bytes"] and digest.hexdigest() == expected["sha256"], "PORTABLE_STREAM_FINAL_PIN_MISMATCH")
            stream.flush()
            os.fsync(stream.fileno())
            stream.seek(0)
            borrow = VerifiedOriginBorrow(path, stream, expected, amount)
            cleanup.callback(setattr, borrow, "_closed", True)
            borrow._verify_bytes()
            if cancellation is not None and cancellation.is_set():
                raise PortableUnavailable("PORTABLE_BORROW_CANCELLED_BEFORE_VERIFIED_EXPOSURE", retained_paths=(path,))
            result = consumer(borrow)
            borrow._verify_bytes()
            return result
    finally:
        with prepared._lock:
            prepared._active -= 1
            if charged and stream is None:
                prepared._spooled_reserved -= expected["bytes"]
            if path is not None:
                prepared._retained_spools.append(str(path))


def release_prepared_portable(prepared, *, shared_broker):
    """Settle an existing future and release only adapter metadata/owned borrows.

    No disk evidence is removed; the original composition owns broker lifetime.
    """
    _broker(shared_broker)
    if type(prepared) is Future:
        _need(getattr(prepared, "_portable_preparation_broker", None) is shared_broker,
              "PORTABLE_SAME_PREPARATION_FUTURE_REQUIRED")
        if not prepared.done() and threading.current_thread() in shared_broker._threads:
            raise ResourceUnavailable("PORTABLE_WORKER_CANNOT_WAIT_FOR_OWN_BROKER_PREPARATION")
        try:
            prepared = prepared.result()
        except Exception as error:
            return {"status": "settled_failed", "error": str(error), "retained_paths": getattr(error, "retained_paths", ()),
                    "broker_closed_by_adapter": False, "files_deleted": 0}
    _need(type(prepared) is PreparedPortable and prepared.shared_broker is shared_broker,
          "PORTABLE_SAME_PREPARATION_AND_BROKER_REQUIRED")
    with prepared._lock:
        if prepared._active:
            raise ResourceUnavailable("PORTABLE_ACTIVE_BORROWS_RETAINED")
        prepared._closed = True
        prepared._package = None
        return {"status": "released_metadata_disk_evidence_retained", "frozen_root": prepared._frozen_root,
            "frozen_disk_bytes": prepared._frozen_disk_bytes, "spools_retained": tuple(prepared._retained_spools),
            "retained_spool_reservation_bytes": prepared._spooled_reserved,
            "active_adapter_borrows": prepared._active, "broker_closed_by_adapter": False, "files_deleted": 0,
            "scientific_admission": False, "fixture_only": prepared.fixture_only}
