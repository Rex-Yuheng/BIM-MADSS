"""Fixed standard HTTP client. Never imports or constructs the Store."""
import hashlib
import json
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from .http import canonical, READ_SCHEMA, validate_start_command


def unavailable(reason):
    return {"schema_version": READ_SCHEMA, "status": "unavailable", "reason": reason,
        "freeze_id": None, "input_sha256": None, "saved_record_sha256": None,
        "actual_inputs": None, "result_references": None,
        "component": {"status": "unavailable", "V": None, "L": None, "H": None,
            "value_lexeme": None, "range": None, "reason": reason},
        "effects": {"read_only": True, "ENV_called": False, "Host_called": False,
                    "request_triggers_owner_read": False, "formal_search_enabled": False}}


def validate_current_freeze(raw):
    value = json.loads(raw)
    if value.get("schema_version") != READ_SCHEMA:
        raise ValueError("EXACT_CURRENT_FREEZE_SCHEMA_REQUIRED")
    if value.get("status") == "actual_inputs_frozen":
        original = value["original_saved_raw_utf8"].encode("utf-8")
        saved = json.loads(original)
        inputs_raw = canonical(value["actual_inputs"])
        acceptance = value["owner_acceptance"]
        if (hashlib.sha256(original).hexdigest() != value["saved_record_sha256"]
                or saved["actual_inputs"] != value["actual_inputs"]
                or hashlib.sha256(inputs_raw).hexdigest() != value["input_sha256"]
                or value["freeze_id"] != value["input_sha256"]
                or acceptance.get("accepted_saved_by_original_owner") is not True
                or acceptance.get("fixture_only") is not False
                or value.get("fixture_only") is not False):
            raise ValueError("ORIGINAL_OWNER_CURRENT_FREEZE_INTEGRITY_REQUIRED")
    elif value.get("status") != "unavailable":
        raise ValueError("CURRENT_FREEZE_STATUS_INVALID")
    return value


def owner_http(*, start_command=None):
    if start_command is None:
        req = Request("http://127.0.0.1:44929/current-freeze.json", headers={"Accept": "application/json"})
    else:
        raw = canonical(start_command)
        validate_start_command(raw)
        req = Request("http://127.0.0.1:44929/start", data=raw, method="POST",
            headers={"Content-Type": "application/json", "Accept": "application/json"})
    try:
        with urlopen(req, timeout=50 if start_command else 3) as response:
            status, raw = response.status, response.read(4 * 1024 * 1024 + 1)
            if len(raw) > 4 * 1024 * 1024:
                raise ValueError("CURRENT_FREEZE_PACKET_TOO_LARGE")
            if response.headers.get_content_type() != "application/json":
                raise ValueError("JSON_CURRENT_FREEZE_RESPONSE_REQUIRED")
        if status == 200:
            validate_current_freeze(raw)
        return status, raw
    except HTTPError as error:
        raw = error.read(4 * 1024 * 1024 + 1)
        if len(raw) > 4 * 1024 * 1024:
            raise ValueError("CURRENT_FREEZE_PACKET_TOO_LARGE")
        return error.code, raw
    except (OSError, URLError, ValueError, KeyError, TypeError):
        return 503, canonical(unavailable("CURRENT_ORIGINAL_OWNER_FREEZE_UNAVAILABLE"))


def current_freeze():
    status, raw = owner_http()
    if status != 200:
        return unavailable("CURRENT_ORIGINAL_OWNER_FREEZE_UNAVAILABLE")
    return validate_current_freeze(raw)
