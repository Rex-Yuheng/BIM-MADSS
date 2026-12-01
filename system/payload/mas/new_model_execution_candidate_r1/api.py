"""Fixed current-design owner client; ordinary callers supply no source roots.

The server's serial original-owner thread performs preparation and qualified
execution. This client never receives an entry, a boolean grant or raw prices.
An absent independently started owner remains typed unavailable.
"""
from __future__ import annotations

from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from .inputs import canonical, document, need
from .transport import OWNER_PORT, READ_ROUTE, unavailable, validate_command

OWNER_BASE = "http://127.0.0.1:" + str(OWNER_PORT)


def _request(path, *, raw=None):
    request = Request(OWNER_BASE + path, data=raw, method="POST" if raw is not None else "GET",
        headers={"Content-Type": "application/json", "Accept": "application/json"})
    try:
        with urlopen(request, timeout=50) as response:
            return document(response.read())
    except HTTPError as error:
        return document(error.read())
    except (URLError, TimeoutError, OSError):
        return document(unavailable("CURRENT_DESIGN_ORIGINAL_OWNER_TRANSPORT_UNAVAILABLE"))


def prepare_current_capture(capture_raw: bytes):
    """Send original fresh-capture bytes to the fixed serial owner."""
    need(type(capture_raw) is bytes, "ORIGINAL_CAPTURE_BYTES_REQUIRED")
    return _request("/current-design/capture", raw=capture_raw)


def execute_current_design(request_id, expected_preparation_sha256):
    raw = canonical({"request_id": request_id, "expected_preparation_sha256": expected_preparation_sha256})
    validate_command("execute", raw)
    return _request("/current-design/execute", raw=raw)


def freeze_current_design(request_id, expected_current_design_result_sha256):
    raw = canonical({"request_id": request_id, "expected_current_design_result_sha256": expected_current_design_result_sha256})
    validate_command("freeze", raw)
    return _request("/current-design/freeze", raw=raw)


def read_current_design():
    """GET immutable published bytes; this route never queues an owner read."""
    return _request(READ_ROUTE)
