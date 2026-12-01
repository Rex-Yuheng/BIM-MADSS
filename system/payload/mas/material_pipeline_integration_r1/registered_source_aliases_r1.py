"""Read leases for original domain gates consuming registered identical bytes.

The legacy alias retains its original-reader prerequisite. Exact hash lookup
needs no old source bytes. Neither path constructs an Owner, Store or release,
and neither changes a scientific grant.
"""
from contextlib import contextmanager
from contextvars import ContextVar

from .admission import need

_CURRENT = None
_READ = ContextVar("mas_registered_source_read_lease", default=None)


def bind_original_owner_controller(service):
    global _CURRENT
    service._serial()
    need(service.fixture_only is False, "REGISTERED_SOURCE_GENUINE_OWNER_REQUIRED")
    need(_CURRENT is None or _CURRENT is service.user_data_packages, "REGISTERED_SOURCE_SECOND_OWNER_REFUSED")
    _CURRENT = service.user_data_packages


def unbind_original_owner_controller(service):
    global _CURRENT
    if _CURRENT is service.__dict__.get("user_data_packages"):
        _CURRENT = None


@contextmanager
def registered_source_read_scope():
    existing = _READ.get()
    if existing is not None:
        yield existing[1]
        return
    lease = {}
    token = _READ.set((_CURRENT, lease))
    try:
        yield lease
    finally:
        _READ.reset(token)
        lease.clear()


def registered_source_alias(*, mode_id, source_package, source_schema_version,
                            permanent_id, record_version, original_raw):
    state = _READ.get()
    controller, lease = state if state is not None else (_CURRENT, {})
    if controller is None:
        return {"raw": original_raw, "import_used": False, "registered_source_refs": [], "qualification_created": False}
    controller.service._serial()
    if controller.service.fixture_only:
        need(state is not None and lease.get("explicit_fixture") is True, "REGISTERED_SOURCE_FIXTURE_CANNOT_BE_PRODUCTION")
    port = controller.ports.get(mode_id)
    result = None if port is None else port.resolve_source_alias(source_package=source_package,
        source_schema_version=source_schema_version, permanent_id=permanent_id, record_version=record_version,
        original_raw=original_raw, read_lease=lease)
    return result if result is not None else {"raw": original_raw, "import_used": False,
        "registered_source_refs": [], "qualification_created": False}


def registered_source_member(*, mode_id, source_package, source_schema_version,
                             permanent_id, record_version, member_sha256):
    """Exact transport lookup; no legacy source read and no admission implied."""
    state = _READ.get()
    controller, lease = state if state is not None else (_CURRENT, {})
    need(controller is not None, 'REGISTERED_SOURCE_ORIGINAL_OWNER_UNBOUND')
    controller.service._serial()
    if controller.service.fixture_only:
        need(state is not None and lease.get('explicit_fixture') is True,
             'REGISTERED_SOURCE_FIXTURE_CANNOT_BE_PRODUCTION')
    port = controller.ports.get(mode_id)
    need(port is not None, 'REGISTERED_SOURCE_EXACT_MODE_UNBOUND')
    result = port.resolve_source_member(source_package=source_package,
        source_schema_version=source_schema_version, permanent_id=permanent_id,
        record_version=record_version, member_sha256=member_sha256, read_lease=lease)
    need(result is not None, 'REGISTERED_SOURCE_EXACT_MEMBER_MISSING')
    return result


def shared_pool_read_context(mode_id):
    """The installed application owns this lifetime; absence is explicit legacy."""
    state = _READ.get()
    controller = state[0] if state is not None else _CURRENT
    if controller is None:
        return None
    service = controller.service
    service._serial()
    if service.fixture_only:
        need(state is not None and state[1].get('explicit_fixture') is True,
             'REGISTERED_SOURCE_FIXTURE_CANNOT_BE_PRODUCTION')
    reader = service.shared_evidence_pool_reader(mode_id)
    return None if reader is None else (reader, service.shared_broker)


@contextmanager
def registered_source_read_scope_fixture(controller):
    need(controller.service.fixture_only is True, "REGISTERED_SOURCE_EXPLICIT_FIXTURE_REQUIRED")
    lease = {"explicit_fixture": True}
    token = _READ.set((controller, lease))
    try:
        yield lease
    finally:
        _READ.reset(token)
